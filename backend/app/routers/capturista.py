# app/routers/capturista.py
import hashlib
import json
import os
from pathlib import Path
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth_jwt import requerir_roles
from app.database import get_db
from app.services.exportacion_capturista import (
    construir_markdown_captura,
    construir_pdf_captura,
)

# Roles habilitados para consultar plantillas, capturas y exportaciones.
ROLES_CAPTURISTA = ["ADMINISTRADOR", "CAPTURISTA", "CONSULTOR"]
# Ruta del paquete JSON en el repositorio; permite ejecutar el backend sin configuración adicional.
PLANTILLAS_DIR_POR_DEFECTO = (
    Path(__file__).resolve().parents[3]
    / "frontend"
    / "src"
    / "modules"
    / "capturas"
    / "data"
    / "Plantillas_OSINT_Equipo5"
    / "json"
)
# En contenedores u otros entornos se puede apuntar al directorio montado mediante esta variable.
PLANTILLAS_DIR = Path(
    os.getenv("PLANTILLAS_DIR", str(PLANTILLAS_DIR_POR_DEFECTO))
).resolve()

# Agrupa todos los endpoints del módulo bajo el mismo prefijo de API y etiqueta de documentación.
router = APIRouter(
    prefix="/api/v1/capturista",
    tags=["Capturista y Plantillas"],
)


class CapturaEntrada(BaseModel):
    """Datos validados que el cliente envía al guardar una captura."""

    id_caso: int
    plantilla_slug: str
    tipo_entidad: str = "entidad"
    titulo: str
    # El estado se limita a estos valores para evitar estados arbitrarios en la base.
    estado: Literal["borrador", "final"] = "borrador"
    datos_json: dict[str, Any] = Field(default_factory=dict)
    vinculos_json: list[str] = Field(default_factory=list)
    evidencias_json: list[str] = Field(default_factory=list)


class ExportarCapturaEntrada(BaseModel):
    """Permite exportar una captura guardada o los datos temporales del formulario."""

    id_captura: Optional[int] = None
    id_caso: int
    formato: Literal["md", "pdf"] = "md"
    # Se usa para previsualizar/exportar antes de que exista un registro persistido.
    captura_fallback: Optional[dict[str, Any]] = None


def _id_usuario_actual(usuario: dict[str, Any]) -> int:
    """Obtiene el usuario autenticado; el cliente no decide quién figura como capturista."""
    try:
        return int(usuario["id_usuario"])
    except (KeyError, TypeError, ValueError) as error:
        raise HTTPException(
            status_code=401,
            detail="El token de autenticación no contiene un id_usuario válido",
        ) from error


def _leer_plantillas_json() -> list[dict[str, Any]]:
    """Carga las siete plantillas del paquete y falla explícitamente si falta alguna."""
    if not PLANTILLAS_DIR.exists():
        raise HTTPException(
            status_code=500,
            detail=f"No se encontró el directorio de plantillas: {PLANTILLAS_DIR}",
        )
    salida = []
    # El patrón fija el conjunto esperado de archivos 01–07 y el orden de lectura.
    for ruta in sorted(PLANTILLAS_DIR.glob("0[1-7]_*.json")):
        with ruta.open("r", encoding="utf-8") as archivo:
            salida.append(json.load(archivo))
    if len(salida) != 7:
        raise HTTPException(
            status_code=500,
            detail=f"Se esperaban 7 plantillas JSON en {PLANTILLAS_DIR}; se encontraron {len(salida)}",
        )
    return salida


@router.get("/plantillas")
def listar_plantillas(
    _: dict[str, Any] = Depends(requerir_roles(ROLES_CAPTURISTA)),
):
    """Devuelve los esquemas JSON que el frontend usa para construir los formularios."""
    plantillas = _leer_plantillas_json()
    return {
        "ok": True,
        "data": plantillas,
        "mensaje": "Plantillas OSINT obtenidas correctamente",
    }


@router.get("/capturas")
def listar_capturas(
    id_caso: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(requerir_roles(ROLES_CAPTURISTA)),
):
    """Lista capturas; el filtro por caso es opcional."""
    sql = """
        SELECT c.id_captura, c.id_caso, c.id_version, c.id_capturista,
               c.titulo, c.estado, c.datos_json, c.vinculos_json,
               c.evidencias_json, c.creado_en, p.slug AS plantilla_slug,
               p.tipo_entidad
        FROM captura c
        JOIN plantilla_version v ON v.id_version = c.id_version
        JOIN plantilla p ON p.id_plantilla = v.id_plantilla
        WHERE 1=1
    """
    # El filtro se enlaza como parámetro, no se concatena el valor recibido en el SQL.
    params: dict[str, Any] = {}
    if id_caso is not None:
        sql += " AND c.id_caso = :id_caso"
        params["id_caso"] = id_caso
    sql += " ORDER BY c.creado_en DESC"

    filas = db.execute(text(sql), params).mappings().all()
    return {
        "ok": True,
        "data": [dict(f) for f in filas],
        "mensaje": "Capturas obtenidas correctamente",
    }


@router.post("/capturas", status_code=201)
def crear_captura(
    payload: CapturaEntrada,
    db: Session = Depends(get_db),
    usuario: dict[str, Any] = Depends(requerir_roles(ROLES_CAPTURISTA)),
):
    """Guarda la captura con la versión vigente de la plantilla y registra la acción."""
    id_usuario = _id_usuario_actual(usuario)
    # Cada captura queda ligada a la versión más reciente registrada para el slug.
    plantilla_row = db.execute(
        text(
            """
            SELECT v.id_version
            FROM plantilla p
            JOIN plantilla_version v ON v.id_plantilla = p.id_plantilla
            WHERE p.slug = :slug
            ORDER BY v.numero_version DESC
            LIMIT 1
            """
        ),
        {"slug": payload.plantilla_slug},
    ).mappings().first()

    if not plantilla_row:
        # La migración/seed debe crear el catálogo antes de aceptar capturas de esa plantilla.
        raise HTTPException(
            status_code=404,
            detail="Plantilla no encontrada en base de datos; ejecuta primero el seed o migración",
        )

    # Serializa los valores validados y los convierte a JSONB en PostgreSQL.
    nueva = db.execute(
        text(
            """
            INSERT INTO captura (
                id_caso, id_version, id_capturista, titulo, estado,
                datos_json, vinculos_json, evidencias_json
            )
            VALUES (
                :id_caso, :id_version, :id_usuario, :titulo, :estado,
                CAST(:datos_json AS jsonb),
                CAST(:vinculos_json AS jsonb),
                CAST(:evidencias_json AS jsonb)
            )
            RETURNING id_captura, id_caso, id_version, titulo, estado, creado_en
            """
        ),
        {
            "id_caso": payload.id_caso,
            "id_version": plantilla_row["id_version"],
            "id_usuario": id_usuario,
            "titulo": payload.titulo,
            "estado": payload.estado,
            "datos_json": json.dumps(payload.datos_json),
            "vinculos_json": json.dumps(payload.vinculos_json),
            "evidencias_json": json.dumps(payload.evidencias_json),
        },
    ).mappings().first()

    # La bitácora se escribe en la misma transacción: no se confirma una captura sin su auditoría.
    db.execute(
        text(
            """
            INSERT INTO bitacora_captura (id_usuario, id_captura, accion, detalle_json)
            VALUES (:id_usuario, :id_captura, :accion, CAST(:detalle AS jsonb))
            """
        ),
        {
            "id_usuario": id_usuario,
            "id_captura": nueva["id_captura"],
            "accion": f"crear_{payload.estado}",
            "detalle": json.dumps({"id_caso": payload.id_caso, "plantilla": payload.plantilla_slug}),
        },
    )
    # Confirma conjuntamente el registro de captura y su entrada de bitácora.
    db.commit()

    return {
        "ok": True,
        "data": dict(nueva),
        "mensaje": "Captura guardada correctamente",
    }


@router.post("/exportar")
def exportar_captura(
    req: ExportarCapturaEntrada,
    db: Session = Depends(get_db),
    usuario: dict[str, Any] = Depends(requerir_roles(ROLES_CAPTURISTA)),
):
    """Genera un archivo MD/PDF y registra su formato y hash en la base."""
    id_usuario = _id_usuario_actual(usuario)
    captura_data: dict[str, Any] | None = None
    id_captura_exportada: Optional[int] = None

    if req.id_captura is not None:
        # Si existe un ID, se exporta la versión guardada en la base y no datos obsoletos del cliente.
        fila = db.execute(
            text(
                """
                SELECT c.id_captura, c.id_caso, c.titulo, c.estado,
                       c.datos_json, c.vinculos_json, c.evidencias_json,
                       p.tipo_entidad
                FROM captura c
                JOIN plantilla_version v ON v.id_version = c.id_version
                JOIN plantilla p ON p.id_plantilla = v.id_plantilla
                WHERE c.id_captura = :id_captura
                """
            ),
            {"id_captura": req.id_captura},
        ).mappings().first()
        if fila:
            captura_data = dict(fila)
            id_captura_exportada = captura_data["id_captura"]

    # El fallback permite exportar una captura todavía no guardada, por ejemplo desde la vista previa.
    if captura_data is None:
        if req.id_captura is not None and req.captura_fallback is None:
            raise HTTPException(status_code=404, detail="Captura no encontrada")
        captura_data = req.captura_fallback
        if captura_data is None:
            raise HTTPException(
                status_code=422,
                detail="Se requiere id_captura o captura_fallback para exportar",
            )

    # Ambos formatos parten del mismo Markdown para mantener una fuente común de contenido.
    md_texto = construir_markdown_captura(captura_data)

    if req.formato == "pdf":
        contenido, digest = construir_pdf_captura(
            captura_data.get("titulo", "Reporte OSINT"), md_texto
        )
        media_type = "application/pdf"
        nombre_archivo = f"captura_caso_{req.id_caso}.pdf"
    else:
        contenido = md_texto.encode("utf-8")
        # El hash permite identificar/verificar exactamente los bytes enviados en la exportación.
        digest = hashlib.sha256(contenido).hexdigest()
        media_type = "text/markdown; charset=utf-8"
        nombre_archivo = f"captura_caso_{req.id_caso}.md"

    # id_captura puede ser NULL si se exportó desde el fallback sin guardar primero.
    db.execute(
        text(
            """
            INSERT INTO exportacion_reporte (
                id_caso, id_captura, id_usuario, formato, hash_sha256
            )
            VALUES (:id_caso, :id_captura, :id_usuario, :formato, :hash_sha256)
            """
        ),
        {
            "id_caso": req.id_caso,
            "id_captura": id_captura_exportada,
            "id_usuario": id_usuario,
            "formato": req.formato,
            "hash_sha256": digest,
        },
    )
    db.commit()

    # Fuerza la descarga con un nombre legible para el navegador.
    return Response(
        content=contenido,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{nombre_archivo}"'},
    )