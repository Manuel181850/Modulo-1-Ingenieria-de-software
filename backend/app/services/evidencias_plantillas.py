"""Definiciones de los formularios dinámicos de captura (RF-04.08).

Por omisión se usan las definiciones del catálogo propio (cap_tipos_entidad).
Si PLANTILLAS_URL apunta a la API de plantillas del Equipo 5, sus campos
sustituyen a los locales para cada tipo de entidad que publique. Si esa API
no responde, el módulo sigue funcionando con el catálogo local.

Formato esperado del Equipo 5 (acordado en el Comité de Integración):
    {"ok": true, "data": [{"clave_tipo": "CORREO", "campos": [ ... ]}]}
donde cada campo tiene: nombre, etiqueta, tipo, requerido, opciones, principal.
"""

import logging
import time

import httpx
from sqlalchemy.orm import Session

from app.services.evidencias_config import config
from app.models_evidencias import TipoEntidad

log = logging.getLogger(__name__)
_CACHE: dict = {"momento": 0.0, "datos": {}}
_VIGENCIA_SEGUNDOS = 300


def _plantillas_remotas() -> dict[str, list[dict]]:
    if not config.plantillas_url:
        return {}
    if time.time() - _CACHE["momento"] < _VIGENCIA_SEGUNDOS:
        return _CACHE["datos"]
    try:
        respuesta = httpx.get(config.plantillas_url, timeout=3)
        respuesta.raise_for_status()
        datos = {
            p["clave_tipo"]: p["campos"]
            for p in respuesta.json().get("data", [])
            if p.get("clave_tipo") and isinstance(p.get("campos"), list)
        }
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        log.warning("Plantillas del Equipo 5 no disponibles: %s", exc)
        datos = {}
    _CACHE.update(momento=time.time(), datos=datos)
    return datos


def definicion_campos(tipo: TipoEntidad) -> list[dict]:
    return _plantillas_remotas().get(tipo.clave) or list(tipo.atributos or [])


def tipos_activos(db: Session) -> list[TipoEntidad]:
    return (
        db.query(TipoEntidad)
        .filter(TipoEntidad.activo.is_(True))
        .order_by(TipoEntidad.id_tipo_entidad)
        .all()
    )


def tipo_con_campos(tipo: TipoEntidad) -> dict:
    return {
        "id_tipo_entidad": tipo.id_tipo_entidad,
        "clave": tipo.clave,
        "nombre": tipo.nombre,
        "descripcion": tipo.descripcion,
        "requiere_archivo": tipo.requiere_archivo,
        "campos": definicion_campos(tipo),
        "origen_plantilla": (
            "EQUIPO_5" if tipo.clave in _plantillas_remotas() else "CATALOGO_LOCAL"
        ),
    }
