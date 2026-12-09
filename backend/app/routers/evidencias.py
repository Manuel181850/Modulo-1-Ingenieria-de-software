"""RF-04.02, RF-04.03, RF-04.05 y RF-04.07: captura, consulta, cambios con
cadena de custodia y búsqueda de evidencia dentro de un caso."""

import ipaddress
import math
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import String, cast, func, or_
from sqlalchemy.orm import Session, lazyload

from app.database import get_db
from app.models import Caso
from app.models_evidencias import (
    Etiqueta,
    Evidencia,
    MovimientoCustodia,
    RelacionEvidencia,
    TipoEntidad,
)
from app.services.evidencias_respuestas import RutaCapturista, ok
from app.schemas_evidencias import EvidenciaActualizar, EvidenciaCrear, Motivo
from app.services.evidencias_seguridad import (
    UsuarioActual,
    obtener_usuario_actual,
    verificar_escritura,
    verificar_lectura,
)
from app.services import plantillas
from app.services.plantillas import (
    CAMPOS_INSTITUCIONALES,
    es_campo_institucional,
    rechazar_metadatos_cliente,
    sanitizar_atributos_cliente,
)
from app.services.evidencias_custodia import (
    foto_evidencia,
    registrar_bitacora,
    registrar_movimiento,
)
from app.services.evidencias_serializacion import (
    evidencia_detalle,
    evidencia_resumen,
    movimiento_a_dict,
)
from app.services.evidencias_validacion import limpiar_texto, _validar_valor
from app.services.validacion import validar_valor

router = APIRouter(
    prefix="/api/v1/capturista",
    tags=["Capturista: evidencia"],
    route_class=RutaCapturista,
)

TOLERANCIA_FUTURO = timedelta(minutes=5)


def obtener_evidencia(db: Session, id_evidencia: int) -> Evidencia:
    evidencia = db.get(Evidencia, id_evidencia)
    if not evidencia:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Evidencia no encontrada")
    return evidencia


def bloquear_evidencia_escritura(db: Session, usuario: UsuarioActual, id_evidencia: int) -> Evidencia:
    """Orden común: caso/asignación primero, después evidencia FOR UPDATE."""
    inicial = obtener_evidencia(db, id_evidencia)
    id_caso = inicial.id_caso
    verificar_escritura(db, usuario, id_caso)
    evidencia = (
        db.query(Evidencia)
        .options(lazyload("*"))
        .filter(Evidencia.id_evidencia == id_evidencia)
        .populate_existing()
        .with_for_update(of=Evidencia)
        .one_or_none()
    )
    if evidencia is None:
        raise HTTPException(404, "Evidencia no encontrada")
    if evidencia.id_caso != id_caso:
        raise HTTPException(409, "La evidencia cambió de caso; vuelva a consultar")
    return evidencia


def _fecha_valida(fecha: datetime) -> datetime:
    if fecha.tzinfo is None:
        fecha = fecha.replace(tzinfo=timezone.utc)
    if fecha > datetime.now(timezone.utc) + TOLERANCIA_FUTURO:
        raise HTTPException(422, "La fecha de obtención no puede estar en el futuro")
    return fecha


def _tipo(db: Session, id_tipo: Optional[int], clave: Optional[str]) -> TipoEntidad:
    consulta = db.query(TipoEntidad).filter(TipoEntidad.activo.is_(True))
    if id_tipo is not None:
        tipo = consulta.filter(TipoEntidad.id_tipo_entidad == id_tipo).first()
    else:
        tipo = consulta.filter(TipoEntidad.clave == (clave or "").upper()).first()
    if not tipo or (clave is not None and tipo.clave != clave.upper()):
        raise HTTPException(422, "Tipo de entidad no válido o no coincidente")
    return tipo


def _igual_estricto(a: Any, b: Any) -> bool:
    """Comparación estructural y de tipo estricto para JSON (True != 1, False != 0)."""
    if type(a) is not type(b):
        return False
    if isinstance(a, list):
        return len(a) == len(b) and all(_igual_estricto(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_igual_estricto(a[k], b[k]) for k in a)
    return a == b


def _contexto_institucional(db: Session, id_caso: int, id_capturista: int) -> dict:
    """Valores que el sistema conoce de los campos institucionales/contexto E3-E2."""
    caso = db.get(Caso, id_caso)
    return {
        "id_caso": id_caso,
        "id_capturista": id_capturista,
        "numero_caso": getattr(caso, "numero_caso", None) if caso else None,
        "titulo_caso": getattr(caso, "titulo", None) if caso else None,
        "categoria_delito": getattr(caso, "categoria_delito", None) if caso else None,
        "prioridad_caso": getattr(caso, "prioridad", None) if caso else None,
        "estatus_caso": getattr(caso, "estatus", None) if caso else None,
    }


def _coincide_contexto(contexto: Optional[dict], nombre: str, valor: Any) -> bool:
    clave = nombre.lower()
    if clave == "fecha_captura":
        if not isinstance(valor, str):
            return False
        texto = valor.strip()
        if len(texto) != 10:
            return False
        try:
            date.fromisoformat(texto)
            return True
        except ValueError:
            return False
    esperado = (contexto or {}).get(clave)
    return esperado is not None and str(valor).strip() == str(esperado)


def _validar_coherencia_subtipo(tipo: TipoEntidad, limpios: dict[str, Any]) -> None:
    """Valida coherencia entre clave E4 (DOMINIO / IP) y el campo subtipo 'tipo' de E5."""
    clave = str(getattr(tipo, "clave", "") or "").upper()
    subtipo = limpios.get("tipo")
    if clave == "IP" and "valor" in limpios and subtipo in ("IPv4", "IPv6"):
        ip_obj = ipaddress.ip_address(str(limpios["valor"]))
        esperado = f"IPv{ip_obj.version}"
        if subtipo != esperado:
            raise HTTPException(
                422, f"El valor '{limpios['valor']}' es {esperado} y no coincide con '{subtipo}'"
            )


def _valor_principal(
    tipo: TipoEntidad,
    atributos: dict,
    campos_definicion: Optional[list[dict]] = None,
    conservar: Optional[dict] = None,
    contexto: Optional[dict] = None,
    origen: str = "CATALOGO_LOCAL",
) -> tuple[dict, str]:
    """Valida contra la definición de plantilla (E5 o catálogo local) y calcula valor_principal."""
    rechazar_metadatos_cliente(atributos)
    atributos_usuario = sanitizar_atributos_cliente(atributos)
    lista_campos = (
        campos_definicion
        if campos_definicion is not None
        else list(tipo.atributos or [])
    )
    institucionales = {c["nombre"] for c in lista_campos if es_campo_institucional(c)}
    enviados = []
    for k in [
        k
        for k in atributos_usuario
        if k in institucionales or k.lower() in CAMPOS_INSTITUCIONALES
    ]:
        if _coincide_contexto(contexto, k, atributos_usuario[k]):
            atributos_usuario.pop(k)
        else:
            enviados.append(k)
    enviados.sort()
    if enviados:
        raise HTTPException(
            422,
            f"Los campos {', '.join(enviados)} son institucionales y los asigna el sistema",
        )

    campos = {c["nombre"]: c for c in lista_campos if c["nombre"] not in institucionales}
    desconocidos = sorted(set(atributos_usuario) - set(campos))
    if desconocidos:
        raise HTTPException(422, f"Atributos no definidos: {', '.join(desconocidos)}")

    conservar = conservar or {}
    for k in list(atributos_usuario):
        if k in conservar:
            continue
        campo_def = campos[k]
        if campo_def.get("oculto") or campo_def.get("solo_lectura"):
            raise HTTPException(
                422, f"El campo '{k}' es protegido y no puede ser enviado por el cliente"
            )

    limpios: dict = {}
    for nombre, campo in campos.items():
        if nombre in conservar:
            limpios[nombre] = conservar[nombre]
            continue
        valor = atributos_usuario.get(nombre)
        limite = 5000 if campo.get("tipo") == "texto_largo" else 500
        if isinstance(valor, str):
            valor = limpiar_texto(valor, limite)
        if valor is None or valor == "" or valor == []:
            if campo.get("requerido") or campo.get("obligatorio") or campo.get("principal"):
                raise HTTPException(422, f"Falta el atributo requerido '{nombre}'")
            continue
        elementos = valor if campo.get("multiple") else [valor]
        if campo.get("multiple") and not isinstance(valor, list):
            raise HTTPException(422, f"'{nombre}' debe ser una lista")
        normalizados = []
        for elemento in elementos:
            if isinstance(elemento, str):
                elemento = limpiar_texto(elemento, limite)
            if elemento is None or elemento == "":
                raise HTTPException(422, f"'{nombre}' contiene un valor vacío")
            if origen == "CATALOGO_LOCAL":
                if isinstance(elemento, (list, dict)):
                    raise HTTPException(422, f"'{nombre}' requiere un valor escalar")
                elemento = _validar_valor(campo, elemento)
            else:
                validar_valor(campo, elemento)
            if isinstance(elemento, float) and not math.isfinite(elemento):
                raise HTTPException(422, f"'{nombre}' requiere un número finito")
            normalizados.append(elemento)
        limpios[nombre] = normalizados if campo.get("multiple") else normalizados[0]

    _validar_coherencia_subtipo(tipo, limpios)

    principal = next((c for c in campos.values() if c.get("principal")), None)
    if not principal:
        raise HTTPException(422, "El tipo de entidad no tiene atributo principal")
    val_primario = limpios[principal["nombre"]]
    if isinstance(val_primario, list):
        texto = str(val_primario[0])
    else:
        texto = str(val_primario)
    if tipo.clave == "ALIAS" and limpios.get("plataforma"):
        texto = f"{limpios['plataforma']}:{texto}"
    if len(texto) > 500:
        raise HTTPException(422, "El valor principal excede 500 caracteres")
    return limpios, texto


def _atributos_edicion(
    tipo: TipoEntidad,
    actuales: Optional[dict],
    nuevos: dict,
    campos_def: list[dict],
    contexto: Optional[dict] = None,
    origen: str = "CATALOGO_LOCAL",
) -> tuple[dict, str]:
    """Fusiona atributos del PUT sin perder ni reescribir datos históricos."""
    rechazar_metadatos_cliente(nuevos)
    actuales_limpios = sanitizar_atributos_cliente(actuales)
    nuevos_limpios = sanitizar_atributos_cliente(nuevos)
    institucionales = {c["nombre"] for c in campos_def if es_campo_institucional(c)}
    campos = {c["nombre"]: c for c in campos_def if c["nombre"] not in institucionales}
    huerfanos = {k: v for k, v in actuales_limpios.items() if k not in campos}
    conservar: dict = {}

    for k in [
        k
        for k in nuevos_limpios
        if k in institucionales or k.lower() in CAMPOS_INSTITUCIONALES
    ]:
        if not (
            k in actuales_limpios and _igual_estricto(actuales_limpios[k], nuevos_limpios[k])
        ) and not _coincide_contexto(contexto, k, nuevos_limpios[k]):
            raise HTTPException(422, f"El campo '{k}' es institucional y lo asigna el sistema")
        nuevos_limpios.pop(k)

    for k, v in nuevos_limpios.items():
        if k in campos:
            campo_def = campos[k]
            if campo_def.get("oculto"):
                if k not in actuales_limpios or not _igual_estricto(v, actuales_limpios[k]):
                    raise HTTPException(422, f"El campo '{k}' es oculto y no puede ser modificado")
            if campo_def.get("solo_lectura"):
                if k not in actuales_limpios or not _igual_estricto(v, actuales_limpios[k]):
                    raise HTTPException(422, f"El campo '{k}' es de solo lectura")
            if k in actuales_limpios and _igual_estricto(actuales_limpios[k], v):
                conservar[k] = actuales_limpios[k]
        elif k in actuales_limpios:
            if not _igual_estricto(actuales_limpios[k], v):
                raise HTTPException(
                    422, f"El atributo histórico '{k}' no está en la plantilla y no es editable"
                )

    for k, c in campos.items():
        if (c.get("solo_lectura") or c.get("oculto")) and k in actuales_limpios and k not in nuevos_limpios:
            conservar[k] = actuales_limpios[k]

    a_validar = {k: v for k, v in nuevos_limpios.items() if k in campos or k not in actuales_limpios}
    limpios, principal = _valor_principal(tipo, a_validar, campos_def, conservar, contexto, origen)
    limpios.update(huerfanos)
    return limpios, principal



def relaciones_activas(db: Session, id_evidencia: int) -> list[RelacionEvidencia]:
    return (
        db.query(RelacionEvidencia)
        .filter(
            RelacionEvidencia.activo.is_(True),
            or_(
                RelacionEvidencia.id_evidencia_origen == id_evidencia,
                RelacionEvidencia.id_evidencia_destino == id_evidencia,
            ),
        )
        .order_by(RelacionEvidencia.fecha_registro)
        .all()
    )


@router.get("/casos/{id_caso}/evidencias")
def buscar_evidencias(
    id_caso: int,
    q: Optional[str] = Query(None, max_length=200, description="Texto libre"),
    tipo: Optional[str] = Query(None, description="Clave del tipo, p. ej. CORREO"),
    etiqueta: Optional[str] = Query(None, max_length=40),
    id_capturista: Optional[int] = None,
    desde: Optional[date] = Query(None, description="Fecha de obtención inicial"),
    hasta: Optional[date] = Query(None, description="Fecha de obtención final"),
    con_archivo: Optional[bool] = None,
    incluir_bajas: bool = False,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    usuario: UsuarioActual = Depends(obtener_usuario_actual),
):
    """RF-04.07: buscar y filtrar la evidencia de un caso."""
    verificar_lectura(db, usuario, id_caso)
    consulta = db.query(Evidencia).filter(Evidencia.id_caso == id_caso)
    if not incluir_bajas:
        consulta = consulta.filter(Evidencia.activo.is_(True))
    if tipo:
        consulta = consulta.join(TipoEntidad).filter(TipoEntidad.clave == tipo.upper())
    if etiqueta:
        consulta = consulta.filter(
            Evidencia.etiquetas.any(Etiqueta.nombre == etiqueta.strip().lower())
        )
    if id_capturista:
        consulta = consulta.filter(Evidencia.id_capturista == id_capturista)
    if desde:
        consulta = consulta.filter(
            Evidencia.fecha_obtencion >= datetime.combine(desde, datetime.min.time())
        )
    if hasta:
        consulta = consulta.filter(
            Evidencia.fecha_obtencion
            < datetime.combine(hasta + timedelta(days=1), datetime.min.time())
        )
    if con_archivo is not None:
        tiene = Evidencia.archivos.any()
        consulta = consulta.filter(tiene if con_archivo else ~tiene)
    if q and q.strip():
        patron = q.strip().lower()
        consulta = consulta.filter(
            or_(
                *[
                    func.lower(columna).contains(patron, autoescape=True)
                    for columna in (
                        Evidencia.valor_principal,
                        Evidencia.fuente,
                        Evidencia.herramienta,
                        Evidencia.notas,
                        cast(Evidencia.atributos, String),
                    )
                ]
            )
        )

    total = consulta.count()
    filas = (
        consulta.order_by(
            Evidencia.fecha_registro.desc(), Evidencia.id_evidencia.desc()
        )
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )
    return ok(
        {
            "total": total,
            "page": page,
            "limit": limit,
            "items": [evidencia_resumen(e) for e in filas],
        },
        f"{total} evidencia(s) encontrada(s)",
    )


@router.post("/casos/{id_caso}/evidencias", status_code=status.HTTP_201_CREATED)
def registrar_evidencia(
    id_caso: int,
    payload: EvidenciaCrear,
    request: Request,
    db: Session = Depends(get_db),
    usuario: UsuarioActual = Depends(obtener_usuario_actual),
):
    """RF-04.02 y RF-04.03: alta de un dato con fuente, herramienta, fecha de
    obtención y capturista (el capturista es siempre el usuario de la sesión)."""
    verificar_escritura(db, usuario, id_caso)
    tipo = _tipo(db, payload.id_tipo_entidad, payload.clave_tipo)
    # Sin referencia explícita, el legado solo puede usar el catálogo local.
    referencia = (
        payload.referencia_plantilla.model_dump()
        if payload.referencia_plantilla is not None
        else {"origen": "CATALOGO_LOCAL"}
    )
    plantilla = plantillas.resolver_plantilla_creacion(
        tipo, request.headers.get("authorization"), referencia=referencia
    )
    atributos, principal = _valor_principal(
        tipo, payload.atributos, plantilla["campos"],
        contexto=_contexto_institucional(db, id_caso, usuario.id_usuario),
        origen=plantilla["origen"],
    )
    atributos = plantillas.inyectar_metadatos_plantilla(atributos, plantilla)
    evidencia = Evidencia(
        id_caso=id_caso,
        id_tipo_entidad=tipo.id_tipo_entidad,
        valor_principal=principal,
        atributos=atributos,
        fuente=limpiar_texto(payload.fuente, 300),
        herramienta=limpiar_texto(payload.herramienta, 150),
        fecha_obtencion=_fecha_valida(payload.fecha_obtencion),
        id_capturista=usuario.id_usuario,
        notas=limpiar_texto(payload.notas, 5000) or None,
        version=1,
        activo=True,
    )
    db.add(evidencia)
    db.flush()
    db.refresh(evidencia)
    registrar_movimiento(
        db,
        evidencia,
        "ALTA",
        usuario,
        nuevos=foto_evidencia(evidencia),
        accion_bitacora="CREAR_EVIDENCIA",
    )
    db.commit()
    db.refresh(evidencia)
    return ok(
        evidencia_detalle(
            evidencia, [],
            definicion_plantilla=plantillas.definicion_plantilla_objeto(plantilla),
        ),
        "Evidencia registrada",
    )


@router.get("/evidencias/{id_evidencia}")
def consultar_evidencia(
    id_evidencia: int,
    request: Request,
    db: Session = Depends(get_db),
    usuario: UsuarioActual = Depends(obtener_usuario_actual),
):
    evidencia = obtener_evidencia(db, id_evidencia)
    verificar_lectura(db, usuario, evidencia.id_caso)
    registrar_bitacora(
        db,
        usuario,
        "CONSULTAR_EVIDENCIA",
        "evidencias",
        id_evidencia,
        evidencia.id_caso,
    )
    db.commit()
    try:
        plantilla = plantillas.resolver_plantilla_edicion(
            evidencia.tipo, evidencia.atributos, request.headers.get("authorization")
        )
        definicion = plantillas.definicion_plantilla_objeto(plantilla)
        error_historico = None
    except plantillas.ErrorPlantillaHistorica as exc:
        definicion = None
        error_historico = exc.detalle
    return ok(evidencia_detalle(
        evidencia, relaciones_activas(db, id_evidencia),
        definicion_plantilla=definicion,
        edicion_habilitada=error_historico is None,
        error_plantilla_historica=error_historico,
    ))


@router.put("/evidencias/{id_evidencia}")
def modificar_evidencia(
    id_evidencia: int,
    payload: EvidenciaActualizar,
    request: Request,
    db: Session = Depends(get_db),
    usuario: UsuarioActual = Depends(obtener_usuario_actual),
):
    """Cambio con motivo obligatorio; guarda el antes y el después (RF-04.05)."""
    evidencia = bloquear_evidencia_escritura(db, usuario, id_evidencia)
    if not evidencia.activo:
        raise HTTPException(status.HTTP_409_CONFLICT, "La evidencia está dada de baja")
    try:
        plantilla = plantillas.resolver_plantilla_edicion(
            evidencia.tipo, evidencia.atributos, request.headers.get("authorization")
        )
    except plantillas.ErrorPlantillaHistorica as exc:
        raise HTTPException(
            exc.codigo_http,
            {"codigo": "PLANTILLA_HISTORICA_NO_DISPONIBLE", "mensaje": exc.detalle},
        ) from exc

    motivo = limpiar_texto(payload.motivo, 500)
    if len(motivo or "") < 5:
        raise HTTPException(422, "El motivo debe tener al menos 5 caracteres")
    antes = foto_evidencia(evidencia)
    if payload.atributos is not None:
        estado, _ = plantillas.clasificar_metadatos_plantilla(evidencia.atributos)
        atributos, principal = _atributos_edicion(
            evidencia.tipo, evidencia.atributos, payload.atributos, plantilla["campos"],
            contexto=_contexto_institucional(db, evidencia.id_caso, evidencia.id_capturista),
            origen=plantilla["origen"],
        )
        evidencia.atributos = plantillas.inyectar_metadatos_plantilla(
            atributos, plantilla, marcar_local=estado != "SIN_REFERENCIA"
        )
        evidencia.valor_principal = principal
    if payload.fuente is not None:
        evidencia.fuente = limpiar_texto(payload.fuente, 300)
    if payload.herramienta is not None:
        evidencia.herramienta = limpiar_texto(payload.herramienta, 150)
    if payload.fecha_obtencion is not None:
        evidencia.fecha_obtencion = _fecha_valida(payload.fecha_obtencion)
    if "notas" in payload.model_fields_set:
        evidencia.notas = limpiar_texto(payload.notas, 5000) or None

    despues = foto_evidencia(evidencia)
    nuevos = {k: v for k, v in despues.items() if not _igual_estricto(antes[k], v)}
    anteriores = {k: antes[k] for k in nuevos}
    if not nuevos:
        db.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No hay cambios que guardar")
    evidencia.version += 1
    registrar_movimiento(
        db,
        evidencia,
        "MODIFICACION",
        usuario,
        anteriores,
        nuevos,
        motivo,
        "MODIFICAR_EVIDENCIA",
    )
    db.commit()
    db.refresh(evidencia)
    return ok(
        evidencia_detalle(
            evidencia, relaciones_activas(db, id_evidencia),
            definicion_plantilla=plantillas.definicion_plantilla_objeto(plantilla),
        ),
        "Evidencia actualizada",
    )


@router.patch("/evidencias/{id_evidencia}/baja")
def dar_de_baja_evidencia(
    id_evidencia: int,
    payload: Motivo,
    db: Session = Depends(get_db),
    usuario: UsuarioActual = Depends(obtener_usuario_actual),
):
    """Baja lógica: la evidencia y su historial se conservan (sin borrado físico)."""
    evidencia = bloquear_evidencia_escritura(db, usuario, id_evidencia)
    if not evidencia.activo:
        raise HTTPException(status.HTTP_409_CONFLICT, "La evidencia ya estaba de baja")
    evidencia.activo = False
    evidencia.version += 1
    registrar_movimiento(
        db,
        evidencia,
        "BAJA_LOGICA",
        usuario,
        {"activo": True},
        {"activo": False},
        limpiar_texto(payload.motivo),
        "BAJA_EVIDENCIA",
    )
    db.commit()
    return ok({"id_evidencia": id_evidencia, "activo": False}, "Evidencia dada de baja")


@router.get("/evidencias/{id_evidencia}/custodia")
def consultar_cadena_custodia(
    id_evidencia: int,
    db: Session = Depends(get_db),
    usuario: UsuarioActual = Depends(obtener_usuario_actual),
):
    """Historial completo de altas y cambios de la evidencia (RF-04.05)."""
    evidencia = obtener_evidencia(db, id_evidencia)
    verificar_lectura(db, usuario, evidencia.id_caso)
    movimientos = (
        db.query(MovimientoCustodia)
        .filter(MovimientoCustodia.id_evidencia == id_evidencia)
        .order_by(MovimientoCustodia.id_movimiento)
        .all()
    )
    registrar_bitacora(
        db, usuario, "CONSULTAR_CUSTODIA", "evidencias", id_evidencia, evidencia.id_caso
    )
    db.commit()
    return ok([movimiento_a_dict(m) for m in movimientos])
