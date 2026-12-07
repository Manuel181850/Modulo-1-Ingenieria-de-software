"""Traduce una frase escrita al mismo diálogo que recibe Alexa."""

import re

from pydantic import BaseModel, Field

from app.peticion import construir_peticion, intent_caso
from app.respuesta import texto_dicho
from app.skill import manejar

_ACENTOS = str.maketrans("áéíóúü", "aeiouu")
_EXACTOS = {
    "ayuda": ("IntentRequest", "AMAZON.HelpIntent"),
    "que puedo decir": ("IntentRequest", "AMAZON.HelpIntent"),
    "repite": ("IntentRequest", "AMAZON.RepeatIntent"),
    "repetir": ("IntentRequest", "AMAZON.RepeatIntent"),
    "repite eso": ("IntentRequest", "AMAZON.RepeatIntent"),
    "otra vez": ("IntentRequest", "AMAZON.RepeatIntent"),
    "siguiente": ("IntentRequest", "SiguienteAlertaIntent"),
    "la siguiente": ("IntentRequest", "SiguienteAlertaIntent"),
    "continua": ("IntentRequest", "SiguienteAlertaIntent"),
    "sigue": ("IntentRequest", "SiguienteAlertaIntent"),
    "otra alerta": ("IntentRequest", "SiguienteAlertaIntent"),
    "cancela": ("IntentRequest", "AMAZON.CancelIntent"),
    "cancelar": ("IntentRequest", "AMAZON.CancelIntent"),
    "salir": ("IntentRequest", "AMAZON.CancelIntent"),
    "adios": ("IntentRequest", "AMAZON.CancelIntent"),
    "hasta luego": ("IntentRequest", "AMAZON.CancelIntent"),
    "stop": ("IntentRequest", "AMAZON.CancelIntent"),
    "si": ("IntentRequest", "AMAZON.YesIntent"),
    "claro": ("IntentRequest", "AMAZON.YesIntent"),
    "correcto": ("IntentRequest", "AMAZON.YesIntent"),
    "asi es": ("IntentRequest", "AMAZON.YesIntent"),
    "no": ("IntentRequest", "AMAZON.NoIntent"),
    "negativo": ("IntentRequest", "AMAZON.NoIntent"),
    "hola": ("LaunchRequest", None),
    "abre udint": ("LaunchRequest", None),
    "alexa abre udint": ("LaunchRequest", None),
    "inicia": ("LaunchRequest", None),
}


def es_token_de_prueba(token: str | None) -> bool:
    """Las cuentas del caso 1042 empiezan por token-. Un JWT es la sesión real."""
    limpio = (token or "").strip()
    return not limpio or limpio.startswith("token-")


class DemoEntrada(BaseModel):
    texto: str = Field(min_length=1, max_length=200)
    token: str | None = None
    sesion: dict = Field(default_factory=dict)


def interpretar_texto(texto: str) -> tuple[str, dict | None]:
    limpio = _normalizar(texto)
    if not limpio:
        raise ValueError("La frase está vacía")

    exacto = _EXACTOS.get(limpio)
    if exacto is not None:
        tipo, nombre = exacto
        if nombre is None:
            return tipo, None
        return tipo, {"name": nombre, "confirmationStatus": "NONE"}

    if _pide_alertas(limpio):
        return "IntentRequest", {
            "name": "MisAlertasIntent",
            "confirmationStatus": "NONE",
        }

    numero = _numero(limpio)
    if _pide_investigadores(limpio):
        return "IntentRequest", _intent_de_caso("ConsultarInvestigadoresIntent", numero)
    if _pide_estatus(limpio):
        return "IntentRequest", _intent_de_caso("ConsultarEstatusIntent", numero)
    if _pide_caso(limpio) or numero is not None:
        return "IntentRequest", _intent_de_caso("ConsultarCasoIntent", numero)

    return "IntentRequest", {
        "name": "AMAZON.FallbackIntent",
        "confirmationStatus": "NONE",
    }


def atender_demo(entrada: DemoEntrada, fuente) -> dict:
    tipo, intent = interpretar_texto(entrada.texto)
    token = (entrada.token or "").strip() or None
    cuerpo = construir_peticion(
        tipo=tipo,
        intent=intent,
        token=token,
        atributos=entrada.sesion if isinstance(entrada.sesion, dict) else {},
        nueva=tipo == "LaunchRequest",
    )
    respuesta = manejar(cuerpo, fuente)
    habla = respuesta.get("response") or {}
    return {
        "frase": texto_dicho(respuesta),
        "sesion": respuesta.get("sessionAttributes") or {},
        "terminar": bool(habla.get("shouldEndSession")),
        "vincular": (habla.get("card") or {}).get("type") == "LinkAccount",
    }


def _normalizar(texto: str) -> str:
    return " ".join(str(texto).strip().lower().translate(_ACENTOS).split())


def _numero(texto: str) -> int | None:
    hallado = re.search(r"\d{1,6}", texto)
    if hallado is None:
        return None
    numero = int(hallado.group())
    if numero < 1:
        return None
    return numero


def _intent_de_caso(nombre: str, numero: int | None) -> dict:
    if numero is None:
        return {"name": nombre, "confirmationStatus": "NONE", "slots": {}}
    return intent_caso(nombre, numero)


def _pide_alertas(texto: str) -> bool:
    return "alerta" in texto or "notificacion" in texto


def _pide_investigadores(texto: str) -> bool:
    return (
        "investigador" in texto
        or "quien lleva" in texto
        or "quienes llevan" in texto
        or "a quien esta asignado" in texto
    )


def _pide_estatus(texto: str) -> bool:
    return "estatus" in texto or "estado del caso" in texto or "como va" in texto


def _pide_caso(texto: str) -> bool:
    return any(
        marca in texto
        for marca in ("caso", "consulta", "consultar", "busca", "informacion")
    )
