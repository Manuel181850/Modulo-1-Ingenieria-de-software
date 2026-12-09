"""Configuración del Módulo Capturista leída de variables de entorno (.env)."""

import os
from zoneinfo import ZoneInfo
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Configuracion:
    almacen_dir: Path = field(
        # EVIDENCIAS_DIR es la variable del docker-compose común (/data/evidencias)
        default_factory=lambda: Path(
            os.getenv("ALMACEN_DIR")
            or os.getenv("EVIDENCIAS_DIR", "./almacen_evidencias")
        )
    )
    max_archivo_mb: int = field(
        default_factory=lambda: int(os.getenv("MAX_ARCHIVO_MB", "20"))
    )
    # Consultas delegadas con X-API-Key (Eq. 9). Fuera del alcance de entrega:
    # apagadas por defecto; el código se conserva como trabajo futuro.
    delegacion_habilitada: bool = field(
        default_factory=lambda: os.getenv(
            "EVIDENCIAS_DELEGACION_HABILITADA", "false"
        ).lower()
        == "true"
    )
    # Misma zona que usa el resto de la plataforma (p. ej. Eq. 7)
    zona_horaria: ZoneInfo = ZoneInfo(
        os.getenv("UDINT_ZONA_HORARIA", "America/Mexico_City")
    )
    plantillas_url: str = field(
        default_factory=lambda: os.getenv("PLANTILLAS_URL", "").strip()
    )

    @property
    def max_archivo_bytes(self) -> int:
        return self.max_archivo_mb * 1024 * 1024


config = Configuracion()
