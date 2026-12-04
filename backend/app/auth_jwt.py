import os
from typing import Iterable, Optional
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

JWT_SECRET = os.getenv("JWT_SECRET", "udint_mock_dev_secret_no_prod")
JWT_ALGORITHM = "HS256"
JWT_AUTH_ENABLED = os.getenv("JWT_AUTH_ENABLED", "false").lower() == "true"

_bearer = HTTPBearer(auto_error=False)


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

        try:
            payload = jwt.decode(
                credenciales.credentials,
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

        rol = str(payload.get("rol", "")).upper()
        if rol not in roles_set:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Rol '{rol}' sin permisos para este reporte",
            )
        return payload

    return _validar