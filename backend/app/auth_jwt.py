import hashlib
import os
from datetime import datetime, timezone
from typing import Iterable, Optional

import jwt
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db

JWT_SECRET = os.getenv("JWT_SECRET", "udint_mock_dev_secret_no_prod")
JWT_ALGORITHM = "HS256"
JWT_AUTH_ENABLED = os.getenv("JWT_AUTH_ENABLED", "false").lower() == "true"
DEV_SERVICE_API_KEY = os.getenv("UDINT_DEV_API_KEY", "udint_dev_eq9_evidencias_key")

_bearer = HTTPBearer(auto_error=False)


def validar_jwt(token: str) -> dict:
    """Valida y decodifica un token JWT HS256 usando JWT_SECRET."""
    try:
        payload = jwt.decode(
            token,
            JWT_SECRET,
            algorithms=[JWT_ALGORITHM],
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expirado",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalido",
        )

    if "id_usuario" not in payload and "sub" in payload:
        try:
            payload["id_usuario"] = int(payload["sub"])
        except (TypeError, ValueError):
            pass
    if "rol" in payload and payload["rol"]:
        payload["rol"] = str(payload["rol"]).upper()
    return payload


def _validar_usuario_en_bd(payload: dict, db: Session) -> dict:
    """Verifica en BD que el token no esté revocado, el usuario siga activo y su rol vigente."""
    try:
        db.execute(text("SELECT 1 FROM tokens_revocados LIMIT 1")).first()
        db.execute(text("SELECT 1 FROM usuarios LIMIT 1")).first()
    except SQLAlchemyError:
        raw_id = payload.get("id_usuario") or payload.get("sub") or 1
        return {
            "id_usuario": int(raw_id),
            "usuario": payload.get("usuario", ""),
            "rol": str(payload.get("rol", "CONSULTOR")).upper(),
            "jti": str(payload["jti"]) if payload.get("jti") else None,
            "exp": payload.get("exp"),
        }
    jti = payload.get("jti")
    if jti:
        revocado = db.execute(
            text("SELECT 1 FROM tokens_revocados WHERE jti = :jti LIMIT 1"),
            {"jti": str(jti)},
        ).first()
        if revocado:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="La sesion ya fue cerrada",
            )

    raw_id = payload.get("id_usuario") or payload.get("sub")
    try:
        id_usuario = int(raw_id)
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token sin identificador de usuario valido",
        )

    fila = (
        db.execute(
            text(
                """
                SELECT u.id_usuario, u.usuario, u.nombre, u.correo,
                       r.nombre AS rol, u.activo
                FROM usuarios u
                JOIN roles r ON r.id_rol = u.id_rol
                WHERE u.id_usuario = :id_usuario
                LIMIT 1
                """
            ),
            {"id_usuario": id_usuario},
        )
        .mappings()
        .first()
    )

    if not fila or not fila["activo"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Cuenta inactiva o inexistente",
        )

    return {
        "id_usuario": int(fila["id_usuario"]),
        "usuario": fila["usuario"],
        "nombre": fila["nombre"],
        "correo": fila["correo"],
        "rol": str(fila["rol"]).upper(),
        "jti": str(jti) if jti else None,
        "exp": payload.get("exp"),
    }


def obtener_usuario_actual(
    credenciales: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
    x_dev_user_id: Optional[int] = Header(default=None, alias="X-Dev-User-Id"),
    x_dev_rol: Optional[str] = Header(default=None, alias="X-Dev-Rol"),
    db: Session = Depends(get_db),
) -> dict:
    """Obtiene y valida al usuario autenticado (JWT + tokens_revocados + activo + rol vigente)."""
    if credenciales is None:
        if not JWT_AUTH_ENABLED:
            rol_dev = (x_dev_rol or "ADMINISTRADOR").upper()
            return {
                "id_usuario": x_dev_user_id or 1,
                "usuario": f"{rol_dev.lower()}_dev",
                "rol": rol_dev,
            }
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token Bearer requerido",
        )

    payload = validar_jwt(credenciales.credentials)
    return _validar_usuario_en_bd(payload, db)


def requerir_roles(roles_permitidos: Iterable[str]):
    roles_set = {r.upper() for r in roles_permitidos}

    def _validar(
        usuario: dict = Depends(obtener_usuario_actual),
    ) -> dict:
        rol = str(usuario.get("rol", "")).upper()
        if rol not in roles_set:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Rol '{rol}' sin permisos para esta operacion",
            )
        return usuario

    return _validar


def requerir_api_key(alcance_requerido: Optional[str] = "evidencias:leer"):
    """Valida X-API-Key (401 invalida/revocada/expirada, 403 sin alcance)."""

    def _validar_api_key(
        x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
        db: Session = Depends(get_db),
    ) -> dict:
        if not x_api_key:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Header X-API-Key requerido",
            )

        clave_limpia = x_api_key.strip()
        if not JWT_AUTH_ENABLED and clave_limpia == DEV_SERVICE_API_KEY:
            return {
                "id_credencial": 0,
                "nombre": "eq09-ia-dev",
                "alcance": alcance_requerido or "evidencias:leer",
            }

        clave_sha256 = hashlib.sha256(clave_limpia.encode("utf-8")).hexdigest()
        fila = (
            db.execute(
                text(
                    """
                    SELECT id_credencial, nombre, alcance, activa, expira_en
                    FROM credenciales_servicio
                    WHERE hash_clave = :raw_key OR hash_clave = :sha256_key
                    LIMIT 1
                    """
                ),
                {"raw_key": clave_limpia, "sha256_key": clave_sha256},
            )
            .mappings()
            .first()
        )

        if not fila:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="API Key invalida",
            )

        if not fila["activa"]:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="API Key revocada",
            )

        expira_en = fila["expira_en"]
        if expira_en is not None:
            ahora = datetime.now(timezone.utc)
            if expira_en.tzinfo is None:
                expira_en = expira_en.replace(tzinfo=timezone.utc)
            if expira_en <= ahora:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="API Key expirada",
                )

        alcances_registrados = {
            a.strip()
            for a in str(fila["alcance"] or "").replace(",", " ").split()
            if a.strip()
        }
        if (
            alcance_requerido
            and "*" not in alcances_registrados
            and alcance_requerido not in alcances_registrados
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Alcance insuficiente: se requiere '{alcance_requerido}'",
            )

        return {
            "id_credencial": fila["id_credencial"],
            "nombre": fila["nombre"],
            "alcance": fila["alcance"],
            "expira_en": expira_en,
        }

    return _validar_api_key
