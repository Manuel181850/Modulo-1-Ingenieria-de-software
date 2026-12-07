from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth_jwt import requerir_roles
from app.database import get_db
from app.routers.credenciales import requiere_api_key, respuesta_ok

router = APIRouter(prefix="/api/v1/notificaciones", tags=["Notificaciones"])

TODOS_LOS_ROLES = ["ADMINISTRADOR", "CAPTURISTA", "CONSULTOR"]


class NotificacionCrear(BaseModel):
    id_usuario: int = Field(..., gt=0)
    titulo: str = Field(..., min_length=1, max_length=150)
    mensaje: str = Field(..., min_length=1, max_length=2000)


class NotificacionSalida(BaseModel):
    id_notificacion: int
    id_usuario: int
    titulo: str
    mensaje: str
    leida: bool
    creada_en: datetime


def _obtener_id_usuario(usuario: dict[str, Any]) -> int:
    valor = usuario.get("id_usuario") or usuario.get("sub")
    try:
        return int(valor)
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token sin identificador de usuario válido",
        ) from exc


def _insertar_notificacion(
    db: Session, payload: NotificacionCrear, codigo_usuario_inexistente: int = 404
) -> dict[str, Any]:
    existe = db.execute(
        text("SELECT id_usuario FROM usuarios WHERE id_usuario = :id_usuario"),
        {"id_usuario": payload.id_usuario},
    ).fetchone()
    if not existe:
        raise HTTPException(
            status_code=codigo_usuario_inexistente,
            detail="El usuario destino no existe",
        )

    fila = (
        db.execute(
            text(
                """
                INSERT INTO notificaciones (id_usuario, titulo, mensaje)
                VALUES (:id_usuario, :titulo, :mensaje)
                RETURNING id_notificacion, id_usuario, titulo, mensaje, leida, creada_en
                """
            ),
            {
                "id_usuario": payload.id_usuario,
                "titulo": payload.titulo.strip(),
                "mensaje": payload.mensaje.strip(),
            },
        )
        .mappings()
        .first()
    )
    db.commit()
    return NotificacionSalida(**dict(fila)).model_dump(mode="json")


@router.post("/mensajes")
def crear_notificacion(
    payload: NotificacionCrear,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(requerir_roles(["ADMINISTRADOR"])),
):
    salida = _insertar_notificacion(db, payload, status.HTTP_404_NOT_FOUND)
    return respuesta_ok(salida)


@router.post("/externas")
def crear_notificacion_externa(
    payload: NotificacionCrear,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(requiere_api_key("notificaciones:crear")),
):
    salida = _insertar_notificacion(
        db, payload, status.HTTP_422_UNPROCESSABLE_ENTITY
    )
    return respuesta_ok(salida)


@router.get("/mensajes")
def listar_mis_notificaciones(
    db: Session = Depends(get_db),
    usuario: dict[str, Any] = Depends(requerir_roles(TODOS_LOS_ROLES)),
):
    id_usuario = _obtener_id_usuario(usuario)
    filas = (
        db.execute(
            text(
                """
                SELECT id_notificacion, id_usuario, titulo, mensaje, leida, creada_en
                FROM notificaciones
                WHERE id_usuario = :id_usuario
                ORDER BY creada_en DESC
                """
            ),
            {"id_usuario": id_usuario},
        )
        .mappings()
        .all()
    )

    lista = [
        NotificacionSalida(**dict(f)).model_dump(mode="json") for f in filas
    ]
    return respuesta_ok(lista)


@router.patch("/mensajes/{id_notificacion}/leida")
def marcar_notificacion_leida(
    id_notificacion: int,
    db: Session = Depends(get_db),
    usuario: dict[str, Any] = Depends(requerir_roles(TODOS_LOS_ROLES)),
):
    id_usuario = _obtener_id_usuario(usuario)
    fila = (
        db.execute(
            text(
                """
                UPDATE notificaciones
                SET leida = TRUE
                WHERE id_notificacion = :id_notificacion
                  AND id_usuario = :id_usuario
                RETURNING id_notificacion, id_usuario, titulo, mensaje, leida, creada_en
                """
            ),
            {
                "id_notificacion": id_notificacion,
                "id_usuario": id_usuario,
            },
        )
        .mappings()
        .first()
    )
    db.commit()

    if not fila:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notificación no encontrada",
        )
    salida = NotificacionSalida(**dict(fila)).model_dump(mode="json")
    return respuesta_ok(salida)
