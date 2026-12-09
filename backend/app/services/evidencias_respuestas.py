"""Respuestas exitosas del módulo: {ok, data, mensaje}.

Los errores usan el formato estándar de FastAPI ({"detail": ...}), igual que
el resto del backend común.
"""

from typing import Any

from fastapi.encoders import jsonable_encoder
from fastapi.routing import APIRoute


def ok(data: Any = None, mensaje: str = "Operación realizada correctamente") -> dict:
    return {"ok": True, "data": jsonable_encoder(data), "mensaje": mensaje}


# Compatibilidad: los routers que aún declaran ``route_class=RutaCapturista``
# siguen funcionando, pero ya con los errores estándar de FastAPI.
RutaCapturista = APIRoute
