"""Validación y limpieza de los datos de evidencia por tipo de entidad.

Cada tipo de entidad define sus campos (ver cap_tipos_entidad.atributos). Esta
capa aplica esas definiciones en el backend, sin confiar en la interfaz.
"""

import ipaddress
import re
from datetime import date
from urllib.parse import urlparse

from fastapi import HTTPException, status

_ETIQUETAS_HTML = re.compile(r"<[^>]*>")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_CORREO = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,63}$")
_TELEFONO = re.compile(r"^\+?[0-9][0-9 ()\-]{6,19}$")
_DOMINIO = re.compile(
    r"^(?=.{4,253}$)(?!-)[a-z0-9-]{1,63}(?<!-)(\.(?!-)[a-z0-9-]{1,63}(?<!-))*"
    r"\.[a-z]{2,63}$"
)
_RELACION = re.compile(r"^[A-Z][A-Z_]{2,49}$")

LIMITE_TEXTO = 500
LIMITE_TEXTO_LARGO = 5000


def limpiar_texto(valor: str | None, limite: int = LIMITE_TEXTO) -> str | None:
    """Quita etiquetas HTML y caracteres de control (defensa contra XSS)."""
    if valor is None:
        return None
    limpio = _CONTROL.sub("", _ETIQUETAS_HTML.sub("", str(valor))).strip()
    if len(limpio) > limite:
        raise HTTPException(
            422,
            f"El texto excede {limite} caracteres",
        )
    return limpio


def _invalido(etiqueta: str, motivo: str) -> HTTPException:
    return HTTPException(422, f"{etiqueta}: {motivo}")


def _validar_valor(campo: dict, valor):
    tipo = campo.get("tipo", "texto")
    etiqueta = campo.get("etiqueta", campo["nombre"])

    if tipo == "booleano":
        if isinstance(valor, bool):
            return valor
        if str(valor).lower() in {"true", "1", "si", "sí"}:
            return True
        if str(valor).lower() in {"false", "0", "no"}:
            return False
        raise _invalido(etiqueta, "debe ser sí o no")

    if tipo == "numero":
        try:
            numero = float(valor)
        except (TypeError, ValueError) as exc:
            raise _invalido(etiqueta, "debe ser numérico") from exc
        return int(numero) if numero.is_integer() else numero

    texto = limpiar_texto(
        str(valor), LIMITE_TEXTO_LARGO if tipo == "texto_largo" else LIMITE_TEXTO
    )
    if tipo == "correo":
        texto = texto.lower()
        if not _CORREO.match(texto):
            raise _invalido(etiqueta, "correo electrónico no válido")
    elif tipo == "telefono":
        if not _TELEFONO.match(texto):
            raise _invalido(
                etiqueta, "use formato internacional, p. ej. +52 444 123 4567"
            )
    elif tipo == "dominio":
        texto = texto.lower().rstrip(".")
        if not _DOMINIO.match(texto):
            raise _invalido(etiqueta, "dominio no válido")
    elif tipo == "ip":
        try:
            texto = str(ipaddress.ip_address(texto))
        except ValueError as exc:
            raise _invalido(etiqueta, "dirección IP no válida") from exc
    elif tipo == "url":
        partes = urlparse(texto)
        if partes.scheme not in {"http", "https"} or not partes.netloc:
            raise _invalido(etiqueta, "debe ser una URL http(s) válida")
    elif tipo == "fecha":
        try:
            texto = date.fromisoformat(texto[:10]).isoformat()
        except ValueError as exc:
            raise _invalido(etiqueta, "use el formato AAAA-MM-DD") from exc
    elif tipo == "seleccion":
        opciones = campo.get("opciones") or []
        if texto not in opciones:
            raise _invalido(etiqueta, f"debe ser una de: {', '.join(opciones)}")
    return texto


def validar_atributos(definicion: list[dict], atributos: dict) -> tuple[dict, str]:
    """Valida los atributos contra la definición del tipo.

    Devuelve los atributos limpios y el valor principal (el campo marcado como
    ``principal``), que se usa para mostrar y buscar la evidencia.
    """
    if not isinstance(atributos, dict):
        raise HTTPException(422, "atributos debe ser un objeto")
    nombres = {c["nombre"] for c in definicion}
    sobrantes = set(atributos) - nombres
    if sobrantes:
        raise HTTPException(
            422,
            f"Campos no definidos para este tipo: {', '.join(sorted(sobrantes))}",
        )

    limpios: dict = {}
    principal = None
    for campo in definicion:
        valor = atributos.get(campo["nombre"])
        vacio = valor is None or (isinstance(valor, str) and not valor.strip())
        if vacio:
            if campo.get("requerido"):
                raise _invalido(
                    campo.get("etiqueta", campo["nombre"]), "es obligatorio"
                )
            continue
        limpios[campo["nombre"]] = _validar_valor(campo, valor)
        if campo.get("principal"):
            principal = str(limpios[campo["nombre"]])

    if principal is None:
        principal = next((str(v) for v in limpios.values()), "")
    if not principal:
        raise HTTPException(422, "La evidencia no tiene datos")
    return limpios, principal[:500]


def validar_tipo_relacion(valor: str) -> str:
    texto = (limpiar_texto(valor, 50) or "").upper().replace(" ", "_")
    if not _RELACION.match(texto):
        raise HTTPException(
            422,
            "tipo_relacion: use mayúsculas y guiones bajos, p. ej. USA_CORREO",
        )
    return texto
