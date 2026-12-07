from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth_jwt import requerir_roles
from app.database import get_db

router = APIRouter(prefix="/api/v1/auth", tags=["API Keys"])


class CredencialCrear(BaseModel):
    nombre: str = Field(..., min_length=2, max_length=120)
    alcance: str = Field(default="notificaciones:crear", max_length=255)
    dias_expiracion: int | None = Field(default=30, ge=1, le=365)


def respuesta_ok(
    data: Any = None, mensaje: str = "Operación realizada correctamente"
) -> dict[str, Any]:
    return {"ok": True, "data": data, "mensaje": mensaje}


def hash_clave(clave_plana: str) -> str:
    return hashlib.sha256(clave_plana.encode("utf-8")).hexdigest()


def requiere_api_key(alcance_requerido: str | None = None):
    def verificador(
        x_api_key: str | None = Header(default=None, alias="X-API-Key"),
        db: Session = Depends(get_db),
    ) -> dict[str, Any]:
        if not x_api_key:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Encabezado X-API-Key requerido",
            )

        clave_cifrada = hash_clave(x_api_key.strip())
        fila = (
            db.execute(
                text(
                    """
                    SELECT id_credencial, nombre, alcance, activa, expira_en
                    FROM credenciales_servicio
                    WHERE hash_clave = :hash_clave
                    """
                ),
                {"hash_clave": clave_cifrada},
            )
            .mappings()
            .first()
        )

        if not fila:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="API Key inválida",
            )
        if not fila["activa"]:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="API Key revocada",
            )
        if fila["expira_en"] and fila["expira_en"] < datetime.now(timezone.utc):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="API Key expirada",
            )
        if alcance_requerido:
            alcances = {
                a.strip() for a in str(fila["alcance"]).split(",") if a.strip()
            }
            if alcance_requerido not in alcances:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Alcance insuficiente: se requiere {alcance_requerido}",
                )
        return dict(fila)

    return verificador


@router.post("/credenciales")
def crear_credencial(
    payload: CredencialCrear,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(requerir_roles(["ADMINISTRADOR"])),
):
    clave_plana = secrets.token_urlsafe(32)
    clave_cifrada = hash_clave(clave_plana)
    expira_en = (
        datetime.now(timezone.utc) + timedelta(days=payload.dias_expiracion)
        if payload.dias_expiracion
        else None
    )

    fila = (
        db.execute(
            text(
                """
                INSERT INTO credenciales_servicio
                    (nombre, hash_clave, alcance, activa, expira_en)
                VALUES (:nombre, :hash_clave, :alcance, TRUE, :expira_en)
                RETURNING id_credencial, nombre, alcance, activa, creada_en, expira_en
                """
            ),
            {
                "nombre": payload.nombre.strip(),
                "hash_clave": clave_cifrada,
                "alcance": payload.alcance.strip(),
                "expira_en": expira_en,
            },
        )
        .mappings()
        .first()
    )
    db.commit()

    datos = dict(fila)
    datos["creada_en"] = datos["creada_en"].isoformat()
    if datos["expira_en"]:
        datos["expira_en"] = datos["expira_en"].isoformat()
    datos["api_key"] = clave_plana

    return respuesta_ok(
        datos,
        "Credencial creada. Guarda la clave ahora, no se volverá a mostrar",
    )


@router.get("/credenciales")
def listar_credenciales(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(requerir_roles(["ADMINISTRADOR"])),
):
    filas = (
        db.execute(
            text(
                """
                SELECT id_credencial, nombre, alcance, activa, creada_en, expira_en
                FROM credenciales_servicio
                ORDER BY creada_en DESC
                """
            )
        )
        .mappings()
        .all()
    )

    lista = []
    for f in filas:
        item = dict(f)
        item["creada_en"] = item["creada_en"].isoformat()
        if item["expira_en"]:
            item["expira_en"] = item["expira_en"].isoformat()
        lista.append(item)
    return respuesta_ok(lista)


@router.delete("/credenciales/{id_credencial}")
def revocar_credencial(
    id_credencial: int,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(requerir_roles(["ADMINISTRADOR"])),
):
    fila = (
        db.execute(
            text(
                """
                UPDATE credenciales_servicio
                SET activa = FALSE
                WHERE id_credencial = :id_credencial
                RETURNING id_credencial, nombre, activa
                """
            ),
            {"id_credencial": id_credencial},
        )
        .mappings()
        .first()
    )
    db.commit()

    if not fila:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Credencial no encontrada",
        )
    return respuesta_ok(dict(fila), "Credencial revocada correctamente")


@router.get("/servicio/verificar")
def verificar_credencial(
    credencial: dict[str, Any] = Depends(requiere_api_key()),
):
    datos = {
        "id_credencial": credencial["id_credencial"],
        "nombre": credencial["nombre"],
        "alcance": credencial["alcance"],
        "expira_en": (
            credencial["expira_en"].isoformat() if credencial["expira_en"] else None
        ),
    }
    return respuesta_ok(datos, "API Key válida y activa")
