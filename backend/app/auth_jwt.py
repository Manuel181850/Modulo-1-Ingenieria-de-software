import hashlib
import os
from typing import Iterable, Optional

import jwt
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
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


def obtener_usuario_actual(
    credenciales: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
    x_dev_user_id: Optional[int] = Header(default=None, alias="X-Dev-User-Id"),
    x_dev_rol: Optional[str] = Header(default=None, alias="X-Dev-Rol"),
) -> dict:
    """Interfaz provisional para obtener id_usuario y rol general vigente."""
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
    return {
        "id_usuario": int(payload.get("id_usuario") or payload.get("sub") or 1),
        "usuario": payload.get("usuario", ""),
        "rol": str(payload.get("rol", "CONSULTOR")).upper(),
    }


def requerir_roles(roles_permitidos: Iterable[str]):
    roles_set = {r.upper() for r in roles_permitidos}

    def _validar(
        credenciales: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
    ) -> dict:
        if credenciales is None:
            if not JWT_AUTH_ENABLED:
                return {
                    "id_usuario": 1,
                    "usuario": "admin_dev",
                    "rol": "ADMINISTRADOR",
                }
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token Bearer requerido",
            )

        payload = validar_jwt(credenciales.credentials)
        rol = str(payload.get("rol", "")).upper()
        if rol not in roles_set:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Rol '{rol}' sin permisos para esta operacion",
            )
        return payload

    return _validar


def requerir_api_key(alcance_requerido: str = "evidencias:leer"):
    """Valida X-API-Key y su alcance contra credenciales_servicio."""
    def _validar_api_key(
        x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
        db: Session = Depends(get_db),
    ) -> dict:
        if not x_api_key:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Header X-API-Key requerido",
            )

        if not JWT_AUTH_ENABLED and x_api_key == DEV_SERVICE_API_KEY:
            return {
                "id_credencial": 0,
                "nombre": "eq09-ia-dev",
                "alcance": "evidencias:leer",
            }

        clave_sha256 = hashlib.sha256(x_api_key.encode("utf-8")).hexdigest()
        fila = db.execute(
            text("""
                SELECT id_credencial, nombre, alcance, activa
                FROM credenciales_servicio
                WHERE (hash_clave = :raw_key OR hash_clave = :sha256_key)
                  AND (expira_en IS NULL OR expira_en > NOW())
                LIMIT 1
            """),
            {"raw_key": x_api_key, "sha256_key": clave_sha256},
        ).mappings().first()

        if not fila or not fila["activa"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="API Key invalida, expirada o inactiva",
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
        }

    return _validar_api_key
