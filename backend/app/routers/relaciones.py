"""RF-04.06: consolidación E4; requiere servicios definitivos compartidos."""

import re
from contextlib import contextmanager

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased, lazyload

from app.database import get_db
from app.models_evidencias import Etiqueta, Evidencia, EvidenciaEtiqueta, RelacionEvidencia, TipoEntidad
from app.services.evidencias_respuestas import ok
from app.routers.evidencias import obtener_evidencia
from app.schemas_evidencias import EtiquetaAsignar, Motivo, RelacionCrear
from app.services.evidencias_seguridad import (
    UsuarioActual,
    obtener_usuario_actual,
    verificar_escritura,
    verificar_lectura,
)
from app.services.evidencias_custodia import registrar_bitacora, registrar_movimiento
from app.services.evidencias_serializacion import relacion_a_dict
from app.services.evidencias_validacion import limpiar_texto, validar_tipo_relacion

# La dependencia compartida autentica antes de restringir rutas delegadas.
router = APIRouter(
    prefix="/api/v1/capturista", tags=["Capturista: relaciones y etiquetas"],
)

TIPOS_RELACION_SUGERIDOS = [
    "USA_CORREO",
    "USA_TELEFONO",
    "USA_ALIAS",
    "TIENE_PERFIL",
    "REGISTRO_DOMINIO",
    "RESUELVE_A_IP",
    "PERTENECE_A",
    "UBICADO_EN",
    "PROPIETARIO_DE",
    "APARECE_EN",
    "ASOCIADO_CON",
]
_NOMBRE_ETIQUETA = re.compile(r"^[a-z0-9áéíóúüñ][a-z0-9áéíóúüñ _\-]{1,39}$")


def _rol_directo(usuario: UsuarioActual) -> None:
    """Solo roles humanos autorizados; la identidad definitiva es compartida."""
    if usuario.servicio is not None or usuario.rol not in {"ADMINISTRADOR", "CAPTURISTA"}:
        raise HTTPException(403, "Rol sin permiso para esta operación")


def _bloquear_evidencias(db: Session, *ids: int) -> dict[int, Evidencia]:
    """Orden estable: autorización caso/asignación antes de evidencias por ID.

    El bloqueo de autorización depende del servicio compartido; estas filas
    se mantienen bloqueadas hasta commit/rollback de la misma sesión.
    """
    filas = (
        db.query(Evidencia)
        .options(lazyload("*"))
        .filter(Evidencia.id_evidencia.in_(set(ids)))
        .order_by(Evidencia.id_evidencia)
        .populate_existing()
        .with_for_update(of=Evidencia)
        .all()
    )
    resultado = {e.id_evidencia: e for e in filas}
    if len(resultado) != len(set(ids)):
        raise HTTPException(404, "Evidencia no encontrada")
    return resultado


def _activa(evidencia: Evidencia) -> None:
    if not evidencia.activo:
        raise HTTPException(409, "La evidencia está dada de baja")


def _motivo_valido(valor: str) -> str:
    motivo = limpiar_texto(valor, 500) or ""
    if len(motivo) < 5:
        raise HTTPException(422, "Motivo: mínimo 5 caracteres después de limpiar")
    return motivo


def _duplicado_conocido(exc: IntegrityError) -> bool:
    """Solo traducir restricciones de unicidad propias, nunca otros fallos."""
    orig = exc.orig
    codigo = getattr(orig, "sqlstate", None) or getattr(orig, "pgcode", None)
    nombre = getattr(getattr(orig, "diag", None), "constraint_name", None)
    if codigo == "23505":
        return nombre in {
            "uk_rel_activa",
            "cap_etiquetas_nombre_key",
            "cap_evidencias_etiquetas_pkey",
        }
    # Compatibilidad con las pruebas SQLite; no equivale a comprobar PostgreSQL.
    if getattr(orig, "sqlite_errorname", "") in {
        "SQLITE_CONSTRAINT_UNIQUE", "SQLITE_CONSTRAINT_PRIMARYKEY"
    }:
        texto = str(orig)
        return (
            "uk_rel_activa" in texto
            or "cap_etiquetas.nombre" in texto
            or (
                "cap_evidencias_etiquetas.id_evidencia" in texto
                and "cap_evidencias_etiquetas.id_etiqueta" in texto
            )
        )
    return False


@contextmanager
def _mutacion(db: Session):
    """Confirmar cambio, custodia y auditoría juntos o revertir todos."""
    try:
        yield
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if _duplicado_conocido(exc):
            raise HTTPException(409, "Conflicto de relación o etiqueta; actualice e intente de nuevo") from exc
        raise
    except Exception:
        db.rollback()
        raise


@router.get("/tipos-relacion")
def listar_tipos_relacion(usuario: UsuarioActual = Depends(obtener_usuario_actual)):
    _rol_directo(usuario)
    return ok(TIPOS_RELACION_SUGERIDOS)


@router.post(
    "/evidencias/{id_evidencia}/relaciones", status_code=status.HTTP_201_CREATED
)
def relacionar_evidencias(
    id_evidencia: int,
    payload: RelacionCrear,
    db: Session = Depends(get_db),
    usuario: UsuarioActual = Depends(obtener_usuario_actual),
):
    _rol_directo(usuario)
    origen = obtener_evidencia(db, id_evidencia)
    verificar_escritura(db, usuario, origen.id_caso)
    if id_evidencia == payload.id_evidencia_destino:
        raise HTTPException(422, "Una evidencia no puede relacionarse consigo misma")
    destino = obtener_evidencia(db, payload.id_evidencia_destino)
    if destino.id_caso != origen.id_caso:
        raise HTTPException(422, "Solo se relacionan evidencias del mismo caso")
    filas = _bloquear_evidencias(db, id_evidencia, payload.id_evidencia_destino)
    origen, destino = filas[id_evidencia], filas[payload.id_evidencia_destino]
    verificar_escritura(db, usuario, origen.id_caso)
    if destino.id_caso != origen.id_caso:
        raise HTTPException(422, "Solo se relacionan evidencias del mismo caso")
    _activa(origen)
    _activa(destino)

    tipo_relacion = validar_tipo_relacion(payload.tipo_relacion)
    existente = (
        db.query(RelacionEvidencia)
        .filter(
            RelacionEvidencia.activo.is_(True),
            RelacionEvidencia.tipo_relacion == tipo_relacion,
            or_(
                (RelacionEvidencia.id_evidencia_origen == origen.id_evidencia)
                & (RelacionEvidencia.id_evidencia_destino == destino.id_evidencia),
                (RelacionEvidencia.id_evidencia_origen == destino.id_evidencia)
                & (RelacionEvidencia.id_evidencia_destino == origen.id_evidencia),
            ),
        )
        .first()
    )
    if existente:
        raise HTTPException(status.HTTP_409_CONFLICT, "La relación ya existe")

    relacion = RelacionEvidencia(
        id_evidencia_origen=origen.id_evidencia,
        id_evidencia_destino=destino.id_evidencia,
        tipo_relacion=tipo_relacion,
        descripcion=limpiar_texto(payload.descripcion, 1000) or None,
        id_usuario=usuario.id_usuario,
        activo=True,
    )
    with _mutacion(db):
        db.add(relacion)
        db.flush()
        datos = {
            "id_relacion": relacion.id_relacion,
            "tipo_relacion": tipo_relacion,
            "id_evidencia_origen": origen.id_evidencia,
            "id_evidencia_destino": destino.id_evidencia,
        }
        for evidencia in (origen, destino):
            registrar_movimiento(
                db,
                evidencia,
                "RELACION",
                usuario,
                nuevos=datos,
                accion_bitacora="RELACIONAR_EVIDENCIA",
                ip=usuario.ip,
            )
        db.flush()
        respuesta = ok(relacion_a_dict(relacion, id_evidencia), "Relación registrada")
    return respuesta


@router.patch("/relaciones/{id_relacion}/baja")
def quitar_relacion(
    id_relacion: int,
    payload: Motivo,
    db: Session = Depends(get_db),
    usuario: UsuarioActual = Depends(obtener_usuario_actual),
):
    _rol_directo(usuario)
    relacion = db.get(RelacionEvidencia, id_relacion)
    if not relacion:
        raise HTTPException(404, "Relación no encontrada")
    verificar_escritura(db, usuario, relacion.origen.id_caso)
    filas = _bloquear_evidencias(
        db, relacion.id_evidencia_origen, relacion.id_evidencia_destino
    )
    relacion = (
        db.query(RelacionEvidencia)
        .filter(RelacionEvidencia.id_relacion == id_relacion)
        .populate_existing()
        .with_for_update(of=RelacionEvidencia)
        .first()
    )
    if not relacion or not relacion.activo:
        raise HTTPException(404, "Relación no encontrada")
    origen = filas[relacion.id_evidencia_origen]
    destino = filas[relacion.id_evidencia_destino]
    verificar_escritura(db, usuario, origen.id_caso)
    if origen.id_caso != destino.id_caso:
        raise HTTPException(422, "Solo se relacionan evidencias del mismo caso")
    motivo = _motivo_valido(payload.motivo)
    # La baja de una relación existente permite limpiar aristas históricas,
    # incluso si un extremo fue dado de baja; nunca elimina evidencia.
    datos = {
        "id_relacion": id_relacion,
        "tipo_relacion": relacion.tipo_relacion,
        "id_evidencia_origen": origen.id_evidencia,
        "id_evidencia_destino": destino.id_evidencia,
    }
    with _mutacion(db):
        relacion.activo = False
        for evidencia in (origen, destino):
            registrar_movimiento(
                db,
                evidencia,
                "BAJA_RELACION",
                usuario,
                anteriores={**datos, "activo": True},
                nuevos={**datos, "activo": False},
                motivo=motivo,
                accion_bitacora="QUITAR_RELACION",
                ip=usuario.ip,
            )
    return ok({"id_relacion": id_relacion, "activo": False}, "Relación dada de baja")


@router.get("/casos/{id_caso}/grafo")
def grafo_del_caso(
    id_caso: int,
    db: Session = Depends(get_db),
    usuario: UsuarioActual = Depends(obtener_usuario_actual),
):
    """Nodos y aristas de evidencias activas del caso."""
    _rol_directo(usuario)
    verificar_lectura(db, usuario, id_caso)
    # Una sola sentencia para nodos y aristas bajo el mismo snapshot SQL.
    # LEFT JOIN conserva evidencias aisladas; solo incorpora destinos activos
    # del mismo caso. No bloquea escrituras ni reemplaza verificar_lectura.
    destino = aliased(Evidencia)
    aristas_validas = (
        db.query(
            RelacionEvidencia.id_relacion.label("id_relacion"),
            RelacionEvidencia.id_evidencia_origen.label("origen"),
            RelacionEvidencia.id_evidencia_destino.label("destino"),
            RelacionEvidencia.tipo_relacion.label("tipo_relacion"),
        )
        .join(destino, destino.id_evidencia == RelacionEvidencia.id_evidencia_destino)
        .filter(
            RelacionEvidencia.activo.is_(True),
            destino.activo.is_(True),
            destino.id_caso == id_caso,
        )
        .subquery()
    )
    filas = (
        db.query(
            Evidencia.id_evidencia,
            TipoEntidad.clave,
            Evidencia.valor_principal,
            aristas_validas.c.id_relacion,
            aristas_validas.c.origen,
            aristas_validas.c.destino,
            aristas_validas.c.tipo_relacion,
        )
        .join(TipoEntidad, TipoEntidad.id_tipo_entidad == Evidencia.id_tipo_entidad)
        .outerjoin(aristas_validas, aristas_validas.c.origen == Evidencia.id_evidencia)
        .filter(Evidencia.id_caso == id_caso, Evidencia.activo.is_(True))
        .order_by(Evidencia.id_evidencia, aristas_validas.c.id_relacion)
        .all()
    )
    nodos = {}
    aristas = []
    for eid, clave, valor, rid, origen, destino_id, tipo in filas:
        nodos[eid] = {"id": eid, "tipo": clave, "etiqueta": valor}
        if rid is not None:
            aristas.append({"id": rid, "origen": origen, "destino": destino_id, "tipo_relacion": tipo})
    datos = {
        "nodos": list(nodos.values()),
        "aristas": sorted(aristas, key=lambda arista: arista["id"]),
    }
    with _mutacion(db):
        registrar_bitacora(
            db, usuario, "CONSULTAR_GRAFO", "casos", id_caso, id_caso,
            {"total_nodos": len(datos["nodos"]), "total_aristas": len(datos["aristas"])},
            ip=usuario.ip,
        )
    return ok(datos)


@router.post(
    "/evidencias/{id_evidencia}/etiquetas", status_code=status.HTTP_201_CREATED
)
def etiquetar_evidencia(
    id_evidencia: int,
    payload: EtiquetaAsignar,
    db: Session = Depends(get_db),
    usuario: UsuarioActual = Depends(obtener_usuario_actual),
):
    _rol_directo(usuario)
    evidencia = obtener_evidencia(db, id_evidencia)
    verificar_escritura(db, usuario, evidencia.id_caso)
    evidencia = _bloquear_evidencias(db, id_evidencia)[id_evidencia]
    verificar_escritura(db, usuario, evidencia.id_caso)
    _activa(evidencia)
    nombre = (limpiar_texto(payload.nombre, 40) or "").lower()
    if not _NOMBRE_ETIQUETA.fullmatch(nombre):
        raise HTTPException(
            422, "Etiqueta no válida (2 a 40 caracteres: letras, números, espacios, guiones o guiones bajos)"
        )

    with _mutacion(db):
        etiqueta = db.query(Etiqueta).filter(Etiqueta.nombre == nombre).first()
        if not etiqueta:
            etiqueta = Etiqueta(nombre=nombre, color=payload.color)
            db.add(etiqueta)
            db.flush()
        ya = db.get(EvidenciaEtiqueta, (id_evidencia, etiqueta.id_etiqueta))
        if ya:
            raise HTTPException(
                status.HTTP_409_CONFLICT, "La evidencia ya tiene esa etiqueta"
            )
        db.add(
            EvidenciaEtiqueta(
                id_evidencia=id_evidencia,
                id_etiqueta=etiqueta.id_etiqueta,
                id_usuario=usuario.id_usuario,
            )
        )
        registrar_movimiento(
            db,
            evidencia,
            "ETIQUETA",
            usuario,
            nuevos={"id_etiqueta": etiqueta.id_etiqueta, "etiqueta": nombre},
            accion_bitacora="ETIQUETAR_EVIDENCIA",
            ip=usuario.ip,
        )
        db.flush()
        respuesta = ok(
            {
                "id_etiqueta": etiqueta.id_etiqueta,
                "nombre": etiqueta.nombre,
                "color": etiqueta.color,
            },
            "Etiqueta asignada",
        )
    return respuesta


@router.delete("/evidencias/{id_evidencia}/etiquetas/{id_etiqueta}")
def quitar_etiqueta(
    id_evidencia: int,
    id_etiqueta: int,
    db: Session = Depends(get_db),
    usuario: UsuarioActual = Depends(obtener_usuario_actual),
):
    """Quitar una etiqueta no borra evidencia; el cambio queda en la custodia."""
    _rol_directo(usuario)
    evidencia = obtener_evidencia(db, id_evidencia)
    verificar_escritura(db, usuario, evidencia.id_caso)
    evidencia = _bloquear_evidencias(db, id_evidencia)[id_evidencia]
    verificar_escritura(db, usuario, evidencia.id_caso)
    _activa(evidencia)
    vinculo = db.get(EvidenciaEtiqueta, (id_evidencia, id_etiqueta))
    if not vinculo:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "La evidencia no tiene esa etiqueta"
        )
    with _mutacion(db):
        nombre = db.get(Etiqueta, id_etiqueta).nombre
        db.delete(vinculo)
        registrar_movimiento(
            db,
            evidencia,
            "QUITAR_ETIQUETA",
            usuario,
            anteriores={"id_etiqueta": id_etiqueta, "etiqueta": nombre},
            accion_bitacora="QUITAR_ETIQUETA_EVIDENCIA",
            ip=usuario.ip,
        )
    return ok(
        {"id_evidencia": id_evidencia, "id_etiqueta": id_etiqueta}, "Etiqueta retirada"
    )
