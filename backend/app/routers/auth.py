"""Router de autenticación, bloqueo y cierre de sesión (RF-02.01 a RF-02.04).

Equipo 2
Integrado con SQLAlchemy (app.database), JWT compartido (app.auth_jwt) y
bitácora de accesos (app.routers.usuarios) sin modificar auth_jwt.py.
"""

import hashlib
import hmac
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth_jwt import JWT_ALGORITHM, JWT_SECRET, requerir_roles, validar_jwt
from app.database import get_db
from app.routers.credenciales import requiere_api_key
from app.routers.usuarios import registrar_evento_bitacora

try:
    from argon2 import PasswordHasher
    from argon2.exceptions import InvalidHashError, VerifyMismatchError

    _hasher = PasswordHasher()
    _HASH_FALSO = _hasher.hash("usuario-inexistente-udint")
except ImportError:
    _hasher = None
    _HASH_FALSO = ""

MAX_INTENTOS = int(os.getenv("MAX_INTENTOS", "5"))
MINUTOS_BLOQUEO = int(os.getenv("MINUTOS_BLOQUEO", "15"))
JWT_MINUTOS = int(os.getenv("JWT_MINUTOS", "60"))
MINUTOS_TOKEN_DELEGADO = int(os.getenv("MINUTOS_TOKEN_DELEGADO", "10"))
ALCANCE_DELEGAR = "auth:delegar"
ROLES_DELEGABLES = {"CAPTURISTA", "CONSULTOR"}

_bearer = HTTPBearer(auto_error=False)

router = APIRouter(prefix="/api/v1/auth", tags=["Autenticación"])


class DelegadoSchema(BaseModel):
    """Solicitud de token delegado para un usuario ya vinculado."""

    id_usuario: int = Field(..., gt=0)
    alcance: str = Field(default="evidencias:resumen", min_length=3, max_length=100)


class LoginSchema(BaseModel):
    """Credenciales de inicio de sesión."""

    usuario: str = Field(..., min_length=3, max_length=150)
    password: str = Field(..., min_length=1, max_length=128)


def respuesta_ok(
    data: Any = None,
    mensaje: str = "Operación realizada correctamente",
) -> dict[str, Any]:
    """Formato estándar de respuesta del Equipo 2."""
    return {"ok": True, "data": data if data is not None else {}, "mensaje": mensaje}


def _verificar_password(password: str, password_hash: str) -> bool:
    """Verifica contraseñas Argon2 (o scrypt de respaldo)."""
    if not password_hash:
        return False
    if password_hash.startswith("scrypt$"):
        partes = password_hash.split("$")
        if len(partes) != 3:
            return False
        salt = bytes.fromhex(partes[1])
        esperado = bytes.fromhex(partes[2])
        derivada = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=16384,
            r=8,
            p=1,
        )
        return hmac.compare_digest(derivada, esperado)
    if _hasher is None:
        return False
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def _crear_token(usuario: dict[str, Any]) -> str:
    """Genera un JWT compatible con app.auth_jwt (sub, id_usuario, usuario, rol, jti)."""
    ahora = datetime.now(timezone.utc)
    payload = {
        "sub": str(usuario["id_usuario"]),
        "id_usuario": int(usuario["id_usuario"]),
        "usuario": usuario["usuario"],
        "rol": str(usuario["rol"]).upper(),
        "jti": str(uuid.uuid4()),
        "iat": ahora,
        "exp": ahora + timedelta(minutes=JWT_MINUTOS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def _crear_token_delegado(usuario: dict[str, Any], servicio: str, alcance: str) -> str:
    """JWT corto compatible con app.auth_jwt, marcado como delegado."""
    ahora = datetime.now(timezone.utc)
    payload = {
        "sub": str(usuario["id_usuario"]),
        "id_usuario": int(usuario["id_usuario"]),
        "usuario": usuario["usuario"],
        "rol": str(usuario["rol"]).upper(),
        "jti": str(uuid.uuid4()),
        "iat": ahora,
        "exp": ahora + timedelta(minutes=MINUTOS_TOKEN_DELEGADO),
        "delegado": True,
        "servicio": servicio,
        "alcance": alcance,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def _datos_publicos(u: Any) -> dict[str, Any]:
    """Devuelve datos públicos del usuario sin password_hash."""
    return {
        "id_usuario": u["id_usuario"],
        "usuario": u["usuario"],
        "nombre": u["nombre"],
        "correo": u["correo"],
        "rol": u["rol"],
    }


def _usuario_sesion_activa(
    credenciales: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Valida JWT, cuenta activa y que el jti no haya sido revocado."""
    if credenciales is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Inicia sesión para continuar",
        )

    datos = validar_jwt(credenciales.credentials)
    jti = datos.get("jti")
    id_usuario = datos.get("id_usuario") or datos.get("sub")
    if not id_usuario:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sesión inválida o expirada",
        )

    if jti:
        revocado = db.execute(
            text("SELECT 1 FROM tokens_revocados WHERE jti = :jti"),
            {"jti": str(jti)},
        ).first()
        if revocado:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="La sesión ya fue cerrada",
            )

    usuario = (
        db.execute(
            text(
                """
                SELECT u.id_usuario, u.usuario, u.nombre, u.correo,
                       r.nombre AS rol, u.activo
                FROM usuarios u
                JOIN roles r ON r.id_rol = u.id_rol
                WHERE u.id_usuario = :id_usuario AND u.activo = TRUE
                """
            ),
            {"id_usuario": int(id_usuario)},
        )
        .mappings()
        .first()
    )
    if not usuario:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sesión inválida o cuenta inactiva",
        )

    return {
        **dict(usuario),
        "jti": str(jti) if jti else None,
        "exp": datos.get("exp"),
    }


@router.post("/login")
def login(datos: LoginSchema, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Inicia sesión, controla bloqueo tras 5 intentos y registra en bitácora."""
    identificador = datos.usuario.strip().lower()
    ahora = datetime.now(timezone.utc)

    u = (
        db.execute(
            text(
                """
                SELECT u.id_usuario, u.usuario, u.nombre, u.correo,
                       u.password_hash, u.activo, u.intentos_fallidos,
                       u.bloqueado_hasta, r.nombre AS rol
                FROM usuarios u
                JOIN roles r ON r.id_rol = u.id_rol
                WHERE u.usuario = :ident OR u.correo = :ident
                FOR UPDATE OF u
                """
            ),
            {"ident": identificador},
        )
        .mappings()
        .first()
    )

    if u is None:
        if _HASH_FALSO:
            _verificar_password(datos.password, _HASH_FALSO)
        registrar_evento_bitacora(
            db=db,
            id_usuario=None,
            usuario=identificador,
            evento="LOGIN_FALLIDO (usuario inexistente)",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario o contraseña incorrectos",
        )

    if not u["activo"]:
        registrar_evento_bitacora(
            db=db,
            id_usuario=u["id_usuario"],
            usuario=u["usuario"],
            evento="LOGIN_FALLIDO (cuenta inactiva)",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="La cuenta se encuentra dada de baja",
        )

    if u["bloqueado_hasta"] and u["bloqueado_hasta"] > ahora:
        registrar_evento_bitacora(
            db=db,
            id_usuario=u["id_usuario"],
            usuario=u["usuario"],
            evento="LOGIN_FALLIDO (cuenta bloqueada)",
        )
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Cuenta bloqueada temporalmente",
        )

    if not _verificar_password(datos.password, u["password_hash"]):
        intentos = int(u["intentos_fallidos"]) + 1
        bloqueo = None
        codigo = status.HTTP_401_UNAUTHORIZED
        detalle = "Usuario o contraseña incorrectos"
        evento = "LOGIN_FALLIDO (contraseña incorrecta)"

        if intentos >= MAX_INTENTOS:
            intentos = 0
            bloqueo = ahora + timedelta(minutes=MINUTOS_BLOQUEO)
            codigo = status.HTTP_423_LOCKED
            detalle = "Cuenta bloqueada temporalmente"
            evento = "LOGIN_FALLIDO (cuenta bloqueada)"

        db.execute(
            text(
                """
                UPDATE usuarios
                SET intentos_fallidos = :intentos,
                    bloqueado_hasta = :bloqueo,
                    actualizado_en = now()
                WHERE id_usuario = :id_usuario
                """
            ),
            {
                "intentos": intentos,
                "bloqueo": bloqueo,
                "id_usuario": u["id_usuario"],
            },
        )
        registrar_evento_bitacora(
            db=db,
            id_usuario=u["id_usuario"],
            usuario=u["usuario"],
            evento=evento,
            hacer_commit=False,
        )
        db.commit()
        raise HTTPException(status_code=codigo, detail=detalle)

    db.execute(
        text(
            """
            UPDATE usuarios
            SET intentos_fallidos = 0,
                bloqueado_hasta = NULL,
                ultimo_acceso = now(),
                actualizado_en = now()
            WHERE id_usuario = :id_usuario
            """
        ),
        {"id_usuario": u["id_usuario"]},
    )
    registrar_evento_bitacora(
        db=db,
        id_usuario=u["id_usuario"],
        usuario=u["usuario"],
        evento="LOGIN_EXITOSO",
        hacer_commit=False,
    )
    db.commit()

    token = _crear_token(dict(u))
    return respuesta_ok(
        {
            "token": token,
            "access_token": token,
            "token_type": "bearer",
            "usuario": _datos_publicos(u),
        },
        "Sesión iniciada",
    )


@router.post("/logout")
def logout(
    u: dict[str, Any] = Depends(_usuario_sesion_activa),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Revoca el token actual en tokens_revocados y registra LOGOUT."""
    if u.get("jti") and u.get("exp"):
        db.execute(
            text(
                """
                INSERT INTO tokens_revocados (jti, id_usuario, expira_en)
                VALUES (:jti, :id_usuario, to_timestamp(:exp))
                ON CONFLICT (jti) DO NOTHING
                """
            ),
            {
                "jti": u["jti"],
                "id_usuario": u["id_usuario"],
                "exp": float(u["exp"]),
            },
        )
        db.execute(text("DELETE FROM tokens_revocados WHERE expira_en < now()"))

    registrar_evento_bitacora(
        db=db,
        id_usuario=u["id_usuario"],
        usuario=u["usuario"],
        evento="LOGOUT",
        hacer_commit=False,
    )
    db.commit()
    return respuesta_ok(mensaje="Sesión cerrada")


@router.get("/salud")
def salud() -> dict[str, Any]:
    """Verifica que el servicio de autenticación esté activo."""
    return respuesta_ok(mensaje="Servicio de autenticación activo")


@router.get("/perfil")
def perfil(u: dict[str, Any] = Depends(_usuario_sesion_activa)) -> dict[str, Any]:
    """Devuelve el perfil del usuario autenticado."""
    return respuesta_ok(_datos_publicos(u))


@router.get("/solo-administrador")
def solo_administrador(
    _admin: dict[str, Any] = Depends(requerir_roles(["ADMINISTRADOR"])),
) -> dict[str, Any]:
    """Endpoint de prueba para confirmar control de acceso por rol."""
    return respuesta_ok(mensaje="Acceso de administrador confirmado")


@router.post("/token-delegado")
def token_delegado(
    datos: DelegadoSchema,
    credencial: dict[str, Any] = Depends(requiere_api_key(ALCANCE_DELEGAR)),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Emite un JWT de vida corta para que un servicio consulte en nombre
    de un usuario ya vinculado. Requiere X-API-Key con alcance auth:delegar."""
    alcances_clave = {
        a.strip() for a in str(credencial["alcance"]).replace(",", " ").split()
    }
    alcance = datos.alcance.strip()
    if alcance == ALCANCE_DELEGAR or alcance not in alcances_clave:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Alcance no permitido para esta API Key",
        )

    u = (
        db.execute(
            text(
                """
                SELECT u.id_usuario, u.usuario, r.nombre AS rol
                FROM usuarios u
                JOIN roles r ON r.id_rol = u.id_rol
                WHERE u.id_usuario = :id_usuario
                  AND u.activo = TRUE
                  AND (u.bloqueado_hasta IS NULL OR u.bloqueado_hasta <= now())
                """
            ),
            {"id_usuario": datos.id_usuario},
        )
        .mappings()
        .first()
    )
    # Mismo mensaje si no existe, está inactivo o su rol no es delegable.
    if not u or str(u["rol"]).upper() not in ROLES_DELEGABLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Usuario no elegible para delegación",
        )

    token = _crear_token_delegado(dict(u), credencial["nombre"], alcance)
    registrar_evento_bitacora(
        db=db,
        id_usuario=u["id_usuario"],
        usuario=u["usuario"],
        evento=f"TOKEN_DELEGADO ({credencial['nombre']}: {alcance})",
        hacer_commit=False,
    )
    db.commit()
    return respuesta_ok(
        {
            "token": token,
            "access_token": token,
            "token_type": "bearer",
            "expira_en_segundos": MINUTOS_TOKEN_DELEGADO * 60,
        },
        "Token delegado emitido",
    )
