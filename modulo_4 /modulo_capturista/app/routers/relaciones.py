"""RF-04.06: relacionar entidades entre sí y etiquetarlas."""

import re

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Etiqueta, Evidencia, EvidenciaEtiqueta, RelacionEvidencia
from app.respuestas import ok
from app.routers.evidencias import obtener_evidencia
from app.schemas import EtiquetaAsignar, Motivo, RelacionCrear
from app.seguridad import (
    UsuarioActual,
    obtener_usuario_actual,
    verificar_escritura,
    verificar_lectura,
)
from app.services.custodia import registrar_movimiento
from app.services.serializacion import relacion_a_dict
from app.services.validacion import limpiar_texto, validar_tipo_relacion

router = APIRouter(
    prefix="/api/v1/capturista", tags=["Capturista: relaciones y etiquetas"]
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


@router.get("/tipos-relacion")
def listar_tipos_relacion(_: UsuarioActual = Depends(obtener_usuario_actual)):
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
    origen = obtener_evidencia(db, id_evidencia)
    verificar_escritura(db, usuario, origen.id_caso)
    destino = obtener_evidencia(db, payload.id_evidencia_destino)
    if origen.id_evidencia == destino.id_evidencia:
        raise HTTPException(422, "Una evidencia no puede relacionarse consigo misma")
    if destino.id_caso != origen.id_caso:
        raise HTTPException(422, "Solo se relacionan evidencias del mismo caso")
    if not (origen.activo and destino.activo):
        raise HTTPException(status.HTTP_409_CONFLICT, "Alguna evidencia está de baja")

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
        )
    db.commit()
    db.refresh(relacion)
    return ok(relacion_a_dict(relacion, origen.id_evidencia), "Relación registrada")


@router.patch("/relaciones/{id_relacion}/baja")
def quitar_relacion(
    id_relacion: int,
    payload: Motivo,
    db: Session = Depends(get_db),
    usuario: UsuarioActual = Depends(obtener_usuario_actual),
):
    relacion = db.get(RelacionEvidencia, id_relacion)
    if not relacion or not relacion.activo:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Relación no encontrada")
    verificar_escritura(db, usuario, relacion.origen.id_caso)
    relacion.activo = False
    datos = {"id_relacion": id_relacion, "tipo_relacion": relacion.tipo_relacion}
    for evidencia in (relacion.origen, relacion.destino):
        registrar_movimiento(
            db,
            evidencia,
            "BAJA_RELACION",
            usuario,
            anteriores=datos,
            motivo=limpiar_texto(payload.motivo),
            accion_bitacora="QUITAR_RELACION",
        )
    db.commit()
    return ok({"id_relacion": id_relacion, "activo": False}, "Relación dada de baja")


@router.get("/casos/{id_caso}/grafo")
def grafo_del_caso(
    id_caso: int,
    db: Session = Depends(get_db),
    usuario: UsuarioActual = Depends(obtener_usuario_actual),
):
    """Nodos y aristas para visualizar las relaciones (vis.js / Cytoscape)."""
    verificar_lectura(db, usuario, id_caso)
    evidencias = (
        db.query(Evidencia)
        .filter(Evidencia.id_caso == id_caso, Evidencia.activo.is_(True))
        .all()
    )
    ids = {e.id_evidencia for e in evidencias}
    relaciones = (
        db.query(RelacionEvidencia)
        .filter(
            RelacionEvidencia.activo.is_(True),
            RelacionEvidencia.id_evidencia_origen.in_(ids or {0}),
        )
        .all()
    )
    return ok(
        {
            "nodos": [
                {
                    "id": e.id_evidencia,
                    "tipo": e.tipo.clave,
                    "etiqueta": e.valor_principal,
                }
                for e in evidencias
            ],
            "aristas": [
                {
                    "id": r.id_relacion,
                    "origen": r.id_evidencia_origen,
                    "destino": r.id_evidencia_destino,
                    "tipo_relacion": r.tipo_relacion,
                }
                for r in relaciones
                if r.id_evidencia_destino in ids
            ],
        }
    )


@router.post(
    "/evidencias/{id_evidencia}/etiquetas", status_code=status.HTTP_201_CREATED
)
def etiquetar_evidencia(
    id_evidencia: int,
    payload: EtiquetaAsignar,
    db: Session = Depends(get_db),
    usuario: UsuarioActual = Depends(obtener_usuario_actual),
):
    evidencia = obtener_evidencia(db, id_evidencia)
    verificar_escritura(db, usuario, evidencia.id_caso)
    nombre = (limpiar_texto(payload.nombre, 40) or "").lower()
    if not _NOMBRE_ETIQUETA.match(nombre):
        raise HTTPException(
            422, "Etiqueta no válida (2 a 40 letras, números o guiones)"
        )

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
        nuevos={"etiqueta": nombre},
        accion_bitacora="ETIQUETAR_EVIDENCIA",
    )
    db.commit()
    return ok(
        {
            "id_etiqueta": etiqueta.id_etiqueta,
            "nombre": etiqueta.nombre,
            "color": etiqueta.color,
        },
        "Etiqueta asignada",
    )


@router.delete("/evidencias/{id_evidencia}/etiquetas/{id_etiqueta}")
def quitar_etiqueta(
    id_evidencia: int,
    id_etiqueta: int,
    db: Session = Depends(get_db),
    usuario: UsuarioActual = Depends(obtener_usuario_actual),
):
    """Quitar una etiqueta no borra evidencia; el cambio queda en la custodia."""
    evidencia = obtener_evidencia(db, id_evidencia)
    verificar_escritura(db, usuario, evidencia.id_caso)
    vinculo = db.get(EvidenciaEtiqueta, (id_evidencia, id_etiqueta))
    if not vinculo:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "La evidencia no tiene esa etiqueta"
        )
    nombre = db.get(Etiqueta, id_etiqueta).nombre
    db.delete(vinculo)
    registrar_movimiento(
        db,
        evidencia,
        "QUITAR_ETIQUETA",
        usuario,
        anteriores={"etiqueta": nombre},
        accion_bitacora="QUITAR_ETIQUETA_EVIDENCIA",
    )
    db.commit()
    return ok(
        {"id_evidencia": id_evidencia, "id_etiqueta": id_etiqueta}, "Etiqueta retirada"
    )
