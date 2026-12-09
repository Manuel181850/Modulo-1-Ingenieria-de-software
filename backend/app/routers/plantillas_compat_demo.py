"""API de compatibilidad de la rama demo, de solo lectura y basada en V1+ persistidas."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.evidencias_seguridad import obtener_usuario_actual, UsuarioActual
from app.services.plantillas_compat_demo import validar_definicion

router = APIRouter(prefix="/api/v1/plantillas", tags=["Compatibilidad E5 (demo E4)"])

_SELECT = """
    SELECT p.slug, p.nombre, p.tipo_entidad, p.activa,
           v.numero_version, v.esquema_json
    FROM plantilla p JOIN plantilla_version v
      ON v.id_plantilla = p.id_plantilla
"""


def _definicion(fila):
    if fila is None or not validar_definicion(
        fila["esquema_json"], fila["slug"], fila["tipo_entidad"], fila["numero_version"]
    ):
        raise HTTPException(404, "Definición de plantilla no disponible")
    # La identidad y versión vienen de la fila validada; activa es el estado actual.
    return {**fila["esquema_json"], "activa": fila["activa"]}


@router.get("")
def listado(
    tipo_entidad: Optional[str] = Query(None),
    activa: Optional[bool] = Query(None),
    db: Session = Depends(get_db),
    _: UsuarioActual = Depends(obtener_usuario_actual),
):
    filas = db.execute(text(_SELECT + """
        WHERE v.numero_version = (
            SELECT MAX(v2.numero_version) FROM plantilla_version v2
            WHERE v2.id_plantilla = p.id_plantilla
        )
        ORDER BY p.slug
    """)).mappings().all()
    datos = []
    for f in filas:
        if tipo_entidad is not None and f["tipo_entidad"].lower() != tipo_entidad.lower():
            continue
        if activa is not None and f["activa"] != activa:
            continue
        if not validar_definicion(f["esquema_json"], f["slug"], f["tipo_entidad"], f["numero_version"]):
            continue
        datos.append({"id": f["slug"], "nombre": f["nombre"],
                      "tipo_entidad": f["tipo_entidad"], "activa": f["activa"],
                      "version": f["numero_version"]})
    return {"total": len(datos), "data": datos}


@router.get("/{id}")
def detalle(
    id: str,
    db: Session = Depends(get_db),
    _: UsuarioActual = Depends(obtener_usuario_actual),
):
    fila = db.execute(text(_SELECT + """
        WHERE p.slug = :slug ORDER BY v.numero_version DESC LIMIT 1
    """), {"slug": id}).mappings().first()
    return {"data": _definicion(fila)}


@router.get("/{id}/versiones/{version}")
def historica(
    id: str, version: int,
    db: Session = Depends(get_db),
    _: UsuarioActual = Depends(obtener_usuario_actual),
):
    fila = db.execute(text(_SELECT + """
        WHERE p.slug = :slug AND v.numero_version = :version
    """), {"slug": id, "version": version}).mappings().first()
    return {"data": _definicion(fila)}
