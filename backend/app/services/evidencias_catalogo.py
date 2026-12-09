"""Catálogo de tipos de entidad leído de la migración del Equipo 4.

La migración SQL es la única fuente de verdad; este lector permite sembrar el
catálogo en SQLite (pruebas y demo local) sin duplicar las definiciones.
"""

import json
import os
import re
from pathlib import Path

NOMBRE_MIGRACION = "V202611250401__eq04_capturista_evidencias.sql"


def raiz_repo() -> Path:
    """Raíz del repositorio (donde están las migraciones y ``docs/``).

    En el contenedor ``backend`` solo se monta ``./backend`` como ``/app``,
    así que la raíz no existe ahí. Orden de búsqueda:

    1. Variable ``UDINT_RAIZ_REPO`` (p. ej. ``/repo`` si se monta ``./:/repo:ro``).
    2. La raíz real cuando se corre desde el host (``backend/..``).
    3. ``/repo`` como punto de montaje convencional.
    """
    candidatos = [
        os.getenv("UDINT_RAIZ_REPO"),
        Path(__file__).resolve().parents[3],
        "/repo",
    ]
    for candidato in candidatos:
        if candidato and (Path(candidato) / NOMBRE_MIGRACION).is_file():
            return Path(candidato)
    raise FileNotFoundError(
        f"No se encontró {NOMBRE_MIGRACION}. Corra las pruebas desde el host "
        "(cd backend && python -m pytest) o, en Docker, monte la raíz del "
        "repositorio (volumes: - ./:/repo:ro) o defina UDINT_RAIZ_REPO."
    )


def ruta_repo(*partes: str) -> Path:
    """Ruta dentro de la raíz del repo, p. ej. ruta_repo("docs", "04_integracion")."""
    return raiz_repo().joinpath(*partes)


_FILA = re.compile(
    r"\('(?P<clave>[A-Z_]+)', '(?P<nombre>[^']*)', '(?P<descripcion>[^']*)', "
    r"'(?P<atributos>\[.*?\])', (?P<archivo>TRUE|FALSE)\)",
    re.DOTALL,
)


def tipos_de_migracion() -> list[dict]:
    texto = ruta_repo(NOMBRE_MIGRACION).read_text(encoding="utf-8")
    return [
        {
            "clave": m["clave"],
            "nombre": m["nombre"],
            "descripcion": m["descripcion"],
            "atributos": json.loads(m["atributos"]),
            "requiere_archivo": m["archivo"] == "TRUE",
        }
        for m in _FILA.finditer(texto)
    ]
