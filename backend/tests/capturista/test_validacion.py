"""Pruebas unitarias de la capa de validación."""

import pytest
from fastapi import HTTPException

from app.services.evidencias_validacion import (
    limpiar_texto,
    validar_atributos,
    validar_tipo_relacion,
)

DEF_CORREO = [
    {
        "nombre": "correo",
        "etiqueta": "Correo",
        "tipo": "correo",
        "requerido": True,
        "principal": True,
    },
    {"nombre": "verificado", "etiqueta": "Verificado", "tipo": "booleano"},
]


def test_limpiar_texto_quita_etiquetas_y_control():
    assert limpiar_texto("  <b>hola</b>\x00 mundo ") == "hola mundo"
    assert limpiar_texto(None) is None


def test_limpiar_texto_respeta_limite():
    with pytest.raises(HTTPException):
        limpiar_texto("x" * 501)


def test_validar_atributos_devuelve_principal_y_convierte_tipos():
    limpios, principal = validar_atributos(
        DEF_CORREO, {"correo": "A@B.Example", "verificado": "no"}
    )
    assert principal == "a@b.example"
    assert limpios == {"correo": "a@b.example", "verificado": False}


def test_validar_atributos_omite_vacios_opcionales():
    limpios, _ = validar_atributos(
        DEF_CORREO, {"correo": "a@b.example", "verificado": ""}
    )
    assert "verificado" not in limpios


def test_ipv6_y_normalizacion():
    definicion = [{"nombre": "ip", "tipo": "ip", "requerido": True, "principal": True}]
    _, principal = validar_atributos(definicion, {"ip": "2001:DB8:0:0::1"})
    assert principal == "2001:db8::1"


def test_tipo_relacion_normalizado():
    assert validar_tipo_relacion("usa correo") == "USA_CORREO"
    with pytest.raises(HTTPException):
        validar_tipo_relacion("x")
