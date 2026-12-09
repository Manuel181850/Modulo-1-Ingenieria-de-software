"""Almacenamiento privado de archivos de evidencia con hash SHA-256 (RF-04.04).

* El archivo se guarda con un nombre aleatorio fuera de cualquier carpeta
  pública; solo se entrega por la API con sesión válida (RNF).
* El hash se calcula mientras se recibe el archivo y se vuelve a calcular al
  descargarlo para comprobar que no cambió.
* El tipo se decide por la extensión y la firma del contenido, no por el
  Content-Type que envía el navegador.
"""

import hashlib
import os
import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from starlette.concurrency import run_in_threadpool

from app.services.evidencias_config import config

TAMANO_BLOQUE = 1024 * 1024


def _es_texto(cabecera: bytes) -> bool:
    try:
        cabecera.decode("utf-8")
        return True
    except UnicodeDecodeError:
        # El bloque pudo cortar un carácter multibyte al final
        try:
            cabecera[:-3].decode("utf-8")
            return True
        except UnicodeDecodeError:
            return False


TIPOS_PERMITIDOS = {
    "pdf": ("application/pdf", lambda c: c.startswith(b"%PDF")),
    "png": ("image/png", lambda c: c.startswith(b"\x89PNG\r\n\x1a\n")),
    "jpg": ("image/jpeg", lambda c: c.startswith(b"\xff\xd8\xff")),
    "jpeg": ("image/jpeg", lambda c: c.startswith(b"\xff\xd8\xff")),
    "gif": ("image/gif", lambda c: c[:6] in (b"GIF87a", b"GIF89a")),
    "webp": ("image/webp", lambda c: c[:4] == b"RIFF" and c[8:12] == b"WEBP"),
    "txt": ("text/plain", _es_texto),
    "csv": ("text/csv", _es_texto),
    "json": ("application/json", _es_texto),
    "docx": (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        lambda c: c.startswith(b"PK\x03\x04"),
    ),
    "xlsx": (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        lambda c: c.startswith(b"PK\x03\x04"),
    ),
}
EXTENSIONES_IMAGEN = {"png", "jpg", "jpeg", "gif", "webp"}


@dataclass
class ArchivoGuardado:
    clave: str
    nombre_original: str
    tipo_mime: str
    tamano_bytes: int
    hash_sha256: str


def _ruta(clave: str) -> Path:
    base = config.almacen_dir.resolve()
    ruta = (base / clave).resolve()
    if base not in ruta.parents:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Clave de archivo inválida")
    return ruta


def _nombre_seguro(nombre: str | None) -> str:
    nombre = os.path.basename(nombre or "archivo").replace("\x00", "").strip()
    return nombre[:255] or "archivo"


async def guardar_archivo(
    archivo: UploadFile, id_caso: int, solo_imagenes: bool = False
) -> ArchivoGuardado:
    """Interfaz asíncrona compatible para otros llamadores."""
    return await run_in_threadpool(guardar_archivo_sync, archivo, id_caso, solo_imagenes)


def guardar_archivo_sync(
    archivo: UploadFile, id_caso: int, solo_imagenes: bool = False
) -> ArchivoGuardado:
    """Carga síncrona para mantener la transacción y sus bloqueos en un worker."""

    nombre = _nombre_seguro(archivo.filename)
    extension = nombre.rsplit(".", 1)[-1].lower() if "." in nombre else ""
    permitidas = EXTENSIONES_IMAGEN if solo_imagenes else set(TIPOS_PERMITIDOS)
    if extension not in permitidas:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            f"Tipo de archivo no permitido. Use: {', '.join(sorted(permitidas))}",
        )
    tipo_mime, firma_valida = TIPOS_PERMITIDOS[extension]

    clave = f"caso_{id_caso}/{uuid.uuid4().hex}"
    destino = _ruta(clave)
    destino.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporal = destino.with_suffix(".parcial")

    sha = hashlib.sha256()
    tamano = 0
    cabecera = b""
    try:
        with open(temporal, "xb", opener=lambda ruta, flags: os.open(ruta, flags, 0o600)) as salida:
            while bloque := archivo.file.read(TAMANO_BLOQUE):
                tamano += len(bloque)
                if tamano > config.max_archivo_bytes:
                    raise HTTPException(
                        413,
                        f"El archivo excede {config.max_archivo_mb} MB",
                    )
                if len(cabecera) < 4096:
                    cabecera += bloque[: 4096 - len(cabecera)]
                sha.update(bloque)
                salida.write(bloque)
        if tamano == 0:
            raise HTTPException(422, "Archivo vacío")
        if not firma_valida(cabecera):
            raise HTTPException(
                status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                "El contenido no corresponde a la extensión del archivo",
            )
        # Si chmod falla, todavía solo existe el temporal.
        os.chmod(temporal, 0o600)
        os.replace(temporal, destino)
    finally:
        if temporal.exists():
            temporal.unlink()

    return ArchivoGuardado(
        clave=clave,
        nombre_original=nombre,
        tipo_mime=tipo_mime,
        tamano_bytes=tamano,
        hash_sha256=sha.hexdigest(),
    )


def eliminar_archivo_no_confirmado(clave: str) -> None:
    """Compensación exclusiva de una carga propia que no llegó a confirmarse."""
    _ruta(clave).unlink(missing_ok=True)


def ruta_archivo(clave: str) -> Path:
    ruta = _ruta(clave)
    if not ruta.exists():
        raise HTTPException(
            status.HTTP_410_GONE, "El archivo no se encuentra en el almacenamiento"
        )
    return ruta


def calcular_hash(clave: str) -> str:
    sha = hashlib.sha256()
    with open(ruta_archivo(clave), "rb") as entrada:
        while bloque := entrada.read(TAMANO_BLOQUE):
            sha.update(bloque)
    return sha.hexdigest()
