"""RF-04.01: casos asignados al capturista y catálogos del módulo."""

from datetime import datetime
from typing import Optional

from fastapi import HTTPException, APIRouter, Depends, Query, Request
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AsignacionCaso, Caso
from app.models_evidencias import Etiqueta, Evidencia, EvidenciaEtiqueta
from app.services.evidencias_respuestas import ok
from app.services.evidencias_seguridad import (
    ESTATUS_ESCRITURA,
    UsuarioActual,
    obtener_usuario_actual,
    rol_compatible,
)
from app.services import evidencias_plantillas as plantillas
from app.services.plantillas import construir_catalogo_tipos

router = APIRouter(prefix="/api/v1/capturista", tags=["Capturista: casos y catálogos"])

ESTATUS = ("ABIERTO", "EN INVESTIGACION", "EN PAUSA", "CERRADO")


def _mayor(*fechas):
    validas = [f for f in fechas if f is not None]
    if not validas:
        return None
    try:
        return max(validas)
    except TypeError:  # mezcla de fechas con y sin zona horaria
        return max(validas, key=lambda f: f.replace(tzinfo=None))


@router.get("/casos-asignados")
def listar_casos_asignados(
    estatus: Optional[str] = Query(None, description="Filtra por estatus del caso"),
    q: Optional[str] = Query(None, max_length=100, description="Folio o título"),
    db: Session = Depends(get_db),
    usuario: UsuarioActual = Depends(obtener_usuario_actual),
):
    """Casos con asignación activa del usuario (el ADMINISTRADOR ve todos),
    con estatus, roles en el caso, si admite captura y última actualización."""
    if usuario.es_admin:
        consulta = (
            db.query(AsignacionCaso, Caso)
            .select_from(Caso)
            .outerjoin(
                AsignacionCaso,
                (AsignacionCaso.id_caso == Caso.id_caso)
                & (AsignacionCaso.id_usuario == usuario.id_usuario)
                & AsignacionCaso.activo.is_(True),
            )
        )
    else:
        consulta = (
            db.query(AsignacionCaso, Caso)
            .join(Caso, Caso.id_caso == AsignacionCaso.id_caso)
            .filter(
                AsignacionCaso.id_usuario == usuario.id_usuario,
                AsignacionCaso.activo.is_(True),
            )
        )
    if estatus is not None:
        if estatus.upper() not in ESTATUS:
            raise HTTPException(
                422,
                "Estatus no válido. Use: " + ", ".join(sorted(ESTATUS)),
            )
        consulta = consulta.filter(Caso.estatus == estatus.upper())
    if q:
        patron = q.strip().lower()
        consulta = consulta.filter(
            or_(
                func.lower(Caso.numero_caso).contains(patron, autoescape=True),
                func.lower(Caso.titulo).contains(patron, autoescape=True),
            )
        )

    filas = consulta.all()
    ids = {caso.id_caso for _, caso in filas}
    conteos = {}
    if ids:
        conteos = {
            id_caso: (total, ultima)
            for id_caso, total, ultima in db.query(
                Evidencia.id_caso,
                func.count(Evidencia.id_evidencia),
                func.max(Evidencia.fecha_ultima_modificacion),
            )
            .filter(Evidencia.id_caso.in_(ids), Evidencia.activo.is_(True))
            .group_by(Evidencia.id_caso)
        }

    casos: dict[int, dict] = {}
    for asignacion, caso in filas:
        rol_en_caso = asignacion.rol_en_caso if asignacion else None
        if caso.id_caso in casos:
            if rol_en_caso:
                casos[caso.id_caso]["roles_en_caso"].append(rol_en_caso)
            continue
        total, ultima_evidencia = conteos.get(caso.id_caso, (0, None))
        casos[caso.id_caso] = {
            "id_caso": caso.id_caso,
            "numero_caso": caso.numero_caso,
            "titulo": caso.titulo,
            "categoria_delito": caso.categoria_delito,
            "prioridad": caso.prioridad,
            "estatus": caso.estatus,
            "roles_en_caso": [rol_en_caso] if rol_en_caso else [],
            "fecha_asignacion": asignacion.fecha_asignacion if asignacion else None,
            "total_evidencias": total,
            "ultima_actualizacion": _mayor(
                caso.fecha_ultima_modificacion, ultima_evidencia
            ),
        }

    for c in casos.values():
        c["puede_capturar"] = (
            not usuario.servicio
            and c["estatus"] in ESTATUS_ESCRITURA
            and (usuario.es_admin or "CAPTURISTA" in c["roles_en_caso"])
        )
    lista = sorted(
        casos.values(),
        key=lambda c: (c["ultima_actualizacion"] or datetime.min).replace(tzinfo=None),
        reverse=True,
    )
    return ok(lista, f"{len(lista)} caso(s) asignado(s)")


@router.get("/tipos-entidad")
def listar_tipos_entidad(
    request: Request,
    db: Session = Depends(get_db),
    _: UsuarioActual = Depends(obtener_usuario_actual),
):
    """Catálogo de tipos de entidad con los campos del formulario dinámico."""
    return ok(construir_catalogo_tipos(plantillas.tipos_activos(db), request.headers.get("authorization")))


@router.get("/etiquetas")
def listar_etiquetas(
    db: Session = Depends(get_db),
    usuario: UsuarioActual = Depends(obtener_usuario_actual),
):
    """Etiquetas visibles para el usuario (acuerdo H24-06.2).

    * ADMINISTRADOR: catálogo global completo.
    * Los demás: solo etiquetas asociadas a evidencias activas de casos donde
      tienen una asignación activa (cualquier rol_en_caso, igual que
      verificar_lectura). Sin casos autorizados, la lista sale vacía.

    Solo se devuelven id, nombre y color: nunca asociaciones, conteos ni
    casos. CONSULTOR y las consultas delegadas ya se rechazan en
    obtener_usuario_actual.
    """
    consulta = db.query(Etiqueta)
    if not usuario.es_admin:
        if not rol_compatible(usuario):
            return ok([])
        visibles = (
            db.query(EvidenciaEtiqueta.id_etiqueta)
            .join(Evidencia, Evidencia.id_evidencia == EvidenciaEtiqueta.id_evidencia)
            .join(
                AsignacionCaso,
                (AsignacionCaso.id_caso == Evidencia.id_caso)
                & (AsignacionCaso.id_usuario == usuario.id_usuario)
                & AsignacionCaso.activo.is_(True),
            )
            .filter(Evidencia.activo.is_(True))
        )
        consulta = consulta.filter(Etiqueta.id_etiqueta.in_(visibles))
    etiquetas = consulta.order_by(Etiqueta.nombre).all()
    return ok(
        [
            {"id_etiqueta": e.id_etiqueta, "nombre": e.nombre, "color": e.color}
            for e in etiquetas
        ]
    )
