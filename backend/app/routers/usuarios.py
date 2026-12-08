"""Módulo de gestión de usuarios y bitácora de accesos (RF-02.05 y RF-02.09).
Equipo 2 
Adaptado a SQLAlchemy (database.get_db) y JWT (auth_jwt.requerir_roles)
del repositorio integrado UDINT.
"""

import hashlib
import os
import re
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth_jwt import requerir_roles
from app.database import get_db

try:
    from argon2 import PasswordHasher

    _hasher = PasswordHasher()
except ImportError:
    _hasher = None

RolLiteral = Literal["ADMINISTRADOR", "CAPTURISTA", "CONSULTOR"]

router = APIRouter(prefix="/api/v1/auth", tags=["Usuarios y Bitácora"])


class UsuarioCrearRequest(BaseModel):
    """Datos requeridos para dar de alta un usuario."""

    usuario: str = Field(
        ...,
        min_length=3,
        max_length=50,
        pattern=r"^[a-zA-Z0-9._-]+$",
    )
    nombre: str = Field(..., min_length=2, max_length=120)
    correo: str | None = Field(
        default=None,
        max_length=150,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    )
    password: str = Field(..., min_length=8, max_length=128)
    rol: RolLiteral


class CambioRolRequest(BaseModel):
    """Datos requeridos para cambiar el rol de un usuario."""

    rol: RolLiteral


class RestablecerPasswordRequest(BaseModel):
    """Datos requeridos para restablecer la contraseña de un usuario."""

    nueva_password: str = Field(..., min_length=8, max_length=128)


def validar_password(password: str) -> None:
    """Valida reglas mínimas de seguridad para contraseñas."""
    errores: list[str] = []
    if len(password) < 8:
        errores.append("al menos 8 caracteres")
    if not re.search(r"[A-Z]", password):
        errores.append("una letra mayúscula")
    if not re.search(r"[a-z]", password):
        errores.append("una letra minúscula")
    if not re.search(r"\d", password):
        errores.append("un número")
    if not re.search(r"[^A-Za-z0-9]", password):
        errores.append("un carácter especial")

    if errores:
        detalle = ", ".join(errores)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"La contraseña debe incluir: {detalle}.",
        )


def hash_password(password: str) -> str:
    """Genera hash Argon2 (o scrypt si argon2-cffi no está instalado)."""
    if _hasher is not None:
        return _hasher.hash(password)
    salt = os.urandom(16)
    derivada = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=16384,
        r=8,
        p=1,
    )
    return f"scrypt${salt.hex()}${derivada.hex()}"


def respuesta_ok(data: Any, mensaje: str) -> dict[str, Any]:
    """Construye el formato estándar de respuesta del Equipo 2."""
    return {
        "ok": True,
        "data": data,
        "mensaje": mensaje,
    }


def _iso(valor: Any) -> Any:
    """Convierte datetime a texto ISO-8601 si aplica."""
    return valor.isoformat() if isinstance(valor, datetime) else valor


def _obtener_id_admin(admin: dict[str, Any]) -> int | None:
    """Obtiene el id del administrador desde el payload JWT."""
    valor = admin.get("id_usuario") or admin.get("sub")
    try:
        return int(valor) if valor is not None else None
    except (TypeError, ValueError):
        return None


def _obtener_usuario_admin(admin: dict[str, Any]) -> str:
    """Obtiene el identificador legible del administrador actual."""
    return str(admin.get("usuario") or admin.get("correo") or "admin")


def _serializar_usuario(fila: Any) -> dict[str, Any]:
    """Devuelve solo los campos públicos del usuario (sin password_hash)."""
    return {
        "id_usuario": fila["id_usuario"],
        "usuario": fila["usuario"],
        "nombre": fila["nombre"],
        "correo": fila["correo"],
        "id_rol": fila["id_rol"],
        "rol": fila["rol"],
        "activo": fila["activo"],
        "ultimo_acceso": _iso(fila["ultimo_acceso"]),
        "creado_en": _iso(fila["creado_en"]),
        "actualizado_en": _iso(fila["actualizado_en"]),
    }


def _serializar_bitacora(fila: Any) -> dict[str, Any]:
    """Serializa un registro de la tabla bitacora_accesos."""
    return {
        "id_bitacora": fila["id_bitacora"],
        "id_usuario": fila["id_usuario"],
        "usuario": fila["usuario"],
        "evento": fila["evento"],
        "fecha": _iso(fila["fecha"]),
    }


def _obtener_id_rol(db: Session, nombre_rol: str) -> int:
    """Resuelve id_rol en el catálogo roles a partir de su nombre."""
    fila = (
        db.execute(
            text("SELECT id_rol FROM roles WHERE nombre = :nombre"),
            {"nombre": nombre_rol.upper()},
        )
        .mappings()
        .first()
    )
    if not fila:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"El rol '{nombre_rol}' no existe en el catálogo.",
        )
    return int(fila["id_rol"])


def _consultar_usuario_publico(db: Session, id_usuario: int) -> Any:
    """Obtiene un usuario con su rol sin exponer password_hash."""
    return (
        db.execute(
            text(
                """
                SELECT u.id_usuario, u.usuario, u.nombre, u.correo,
                       u.id_rol, r.nombre AS rol, u.activo,
                       u.ultimo_acceso, u.creado_en, u.actualizado_en
                FROM usuarios u
                JOIN roles r ON r.id_rol = u.id_rol
                WHERE u.id_usuario = :id_usuario
                """
            ),
            {"id_usuario": id_usuario},
        )
        .mappings()
        .first()
    )


def registrar_evento_bitacora(
    db: Session,
    usuario: str,
    evento: str,
    id_usuario: int | None = None,
    hacer_commit: bool = True,
) -> dict[str, Any]:
    """Registra un evento en bitacora_accesos (reutilizable desde login/logout)."""
    registro = (
        db.execute(
            text(
                """
                INSERT INTO bitacora_accesos (id_usuario, usuario, evento)
                VALUES (:id_usuario, :usuario, :evento)
                RETURNING id_bitacora, id_usuario, usuario, evento, fecha
                """
            ),
            {
                "id_usuario": id_usuario,
                "usuario": usuario,
                "evento": evento,
            },
        )
        .mappings()
        .first()
    )
    if hacer_commit:
        db.commit()
    return _serializar_bitacora(registro)


@router.get("/usuarios")
def listar_usuarios(
    activo: bool | None = Query(default=None),
    rol: RolLiteral | None = Query(default=None),
    _admin: dict[str, Any] = Depends(requerir_roles(["ADMINISTRADOR"])),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Lista los usuarios sin devolver password_hash."""
    filtros: list[str] = []
    params: dict[str, Any] = {}

    if activo is not None:
        filtros.append("u.activo = :activo")
        params["activo"] = activo
    if rol is not None:
        filtros.append("r.nombre = :rol")
        params["rol"] = rol

    where_sql = f"WHERE {' AND '.join(filtros)}" if filtros else ""
    consulta = text(
        f"""
        SELECT u.id_usuario, u.usuario, u.nombre, u.correo,
               u.id_rol, r.nombre AS rol, u.activo,
               u.ultimo_acceso, u.creado_en, u.actualizado_en
        FROM usuarios u
        JOIN roles r ON r.id_rol = u.id_rol
        {where_sql}
        ORDER BY u.id_usuario ASC
        """
    )
    filas = db.execute(consulta, params).mappings().all()
    usuarios = [_serializar_usuario(fila) for fila in filas]
    return respuesta_ok(usuarios, "Usuarios listados correctamente")


@router.post("/usuarios", status_code=status.HTTP_201_CREATED)
def crear_usuario(
    payload: UsuarioCrearRequest,
    admin: dict[str, Any] = Depends(requerir_roles(["ADMINISTRADOR"])),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Da de alta un nuevo usuario con contraseña validada y hasheada."""
    validar_password(payload.password)
    usuario_norm = payload.usuario.strip().lower()
    nombre_limpio = payload.nombre.strip()
    correo_norm = payload.correo.strip().lower() if payload.correo else None
    id_rol = _obtener_id_rol(db, payload.rol)
    pwd_hash = hash_password(payload.password)

    try:
        fila_id = (
            db.execute(
                text(
                    """
                    INSERT INTO usuarios (
                        usuario, nombre, correo, password_hash, id_rol, activo
                    )
                    VALUES (
                        :usuario, :nombre, :correo, :password_hash, :id_rol, TRUE
                    )
                    RETURNING id_usuario
                    """
                ),
                {
                    "usuario": usuario_norm,
                    "nombre": nombre_limpio,
                    "correo": correo_norm,
                    "password_hash": pwd_hash,
                    "id_rol": id_rol,
                },
            )
            .mappings()
            .first()
        )
        nuevo_id = int(fila_id["id_usuario"])
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un usuario o correo registrado con esos datos.",
        ) from exc

    nuevo_usuario = _consultar_usuario_publico(db, nuevo_id)
    registrar_evento_bitacora(
        db=db,
        id_usuario=nuevo_id,
        usuario=usuario_norm,
        evento=(
            f"USUARIO_CREADO ({payload.rol}) por "
            f"{_obtener_usuario_admin(admin)}"
        ),
        hacer_commit=False,
    )
    db.commit()

    return respuesta_ok(
        _serializar_usuario(nuevo_usuario),
        "Usuario creado correctamente",
    )


@router.patch("/usuarios/{id_usuario}/rol")
def cambiar_rol_usuario(
    id_usuario: int,
    payload: CambioRolRequest,
    admin: dict[str, Any] = Depends(requerir_roles(["ADMINISTRADOR"])),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Actualiza el rol de un usuario existente y registra el cambio."""
    if id_usuario == _obtener_id_admin(admin) and payload.rol != "ADMINISTRADOR":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No puedes quitarte a ti mismo el rol de ADMINISTRADOR.",
        )

    existente = _consultar_usuario_publico(db, id_usuario)
    if not existente:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado.",
        )

    nuevo_id_rol = _obtener_id_rol(db, payload.rol)
    rol_anterior = existente["rol"]

    db.execute(
        text(
            """
            UPDATE usuarios
            SET id_rol = :id_rol, actualizado_en = now()
            WHERE id_usuario = :id_usuario
            """
        ),
        {"id_rol": nuevo_id_rol, "id_usuario": id_usuario},
    )

    actualizado = _consultar_usuario_publico(db, id_usuario)
    registrar_evento_bitacora(
        db=db,
        id_usuario=id_usuario,
        usuario=actualizado["usuario"],
        evento=(
            f"ROL_ACTUALIZADO ({rol_anterior} -> {payload.rol}) "
            f"por {_obtener_usuario_admin(admin)}"
        ),
        hacer_commit=False,
    )
    db.commit()

    return respuesta_ok(
        _serializar_usuario(actualizado),
        "Rol actualizado correctamente",
    )


@router.patch("/usuarios/{id_usuario}/password")
def restablecer_password_usuario(
    id_usuario: int,
    payload: RestablecerPasswordRequest,
    admin: dict[str, Any] = Depends(requerir_roles(["ADMINISTRADOR"])),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Restablece la contraseña y desbloquea intentos fallidos."""
    validar_password(payload.nueva_password)
    nuevo_hash = hash_password(payload.nueva_password)

    fila = (
        db.execute(
            text(
                """
                UPDATE usuarios
                SET password_hash = :password_hash,
                    intentos_fallidos = 0,
                    bloqueado_hasta = NULL,
                    actualizado_en = now()
                WHERE id_usuario = :id_usuario
                RETURNING id_usuario
                """
            ),
            {"password_hash": nuevo_hash, "id_usuario": id_usuario},
        )
        .mappings()
        .first()
    )

    if not fila:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado.",
        )

    actualizado = _consultar_usuario_publico(db, id_usuario)
    registrar_evento_bitacora(
        db=db,
        id_usuario=id_usuario,
        usuario=actualizado["usuario"],
        evento=f"PASSWORD_RESTABLECIDO por {_obtener_usuario_admin(admin)}",
        hacer_commit=False,
    )
    db.commit()

    return respuesta_ok(
        _serializar_usuario(actualizado),
        "Contraseña restablecida correctamente",
    )


@router.delete("/usuarios/{id_usuario}")
def dar_baja_logica_usuario(
    id_usuario: int,
    admin: dict[str, Any] = Depends(requerir_roles(["ADMINISTRADOR"])),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Realiza baja lógica (activo = false) impidiendo la auto-baja."""
    if id_usuario == _obtener_id_admin(admin):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El administrador no puede darse de baja a sí mismo.",
        )

    fila = (
        db.execute(
            text(
                """
                UPDATE usuarios
                SET activo = FALSE, actualizado_en = now()
                WHERE id_usuario = :id_usuario
                RETURNING id_usuario
                """
            ),
            {"id_usuario": id_usuario},
        )
        .mappings()
        .first()
    )

    if not fila:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado.",
        )

    actualizado = _consultar_usuario_publico(db, id_usuario)
    registrar_evento_bitacora(
        db=db,
        id_usuario=id_usuario,
        usuario=actualizado["usuario"],
        evento=f"USUARIO_BAJA por {_obtener_usuario_admin(admin)}",
        hacer_commit=False,
    )
    db.commit()

    return respuesta_ok(
        _serializar_usuario(actualizado),
        "Usuario dado de baja lógicamente",
    )


@router.get("/bitacora")
def consultar_bitacora(
    evento: str | None = Query(default=None),
    usuario: str | None = Query(default=None),
    limite: int = Query(default=100, ge=1, le=500),
    _admin: dict[str, Any] = Depends(requerir_roles(["ADMINISTRADOR"])),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Consulta los registros de bitacora_accesos ordenados por fecha."""
    filtros: list[str] = []
    params: dict[str, Any] = {"limite": limite}

    if evento:
        filtros.append("evento ILIKE :evento")
        params["evento"] = f"%{evento.strip()}%"
    if usuario:
        filtros.append("usuario ILIKE :usuario")
        params["usuario"] = f"%{usuario.strip()}%"

    where_sql = f"WHERE {' AND '.join(filtros)}" if filtros else ""
    consulta = text(
        f"""
        SELECT id_bitacora, id_usuario, usuario, evento, fecha
        FROM bitacora_accesos
        {where_sql}
        ORDER BY fecha DESC, id_bitacora DESC
        LIMIT :limite
        """
    )
    filas = db.execute(consulta, params).mappings().all()
    registros = [_serializar_bitacora(fila) for fila in filas]
    return respuesta_ok(registros, "Bitácora consultada correctamente")
