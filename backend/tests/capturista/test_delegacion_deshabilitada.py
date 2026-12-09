"""Alcance de entrega: consultas delegadas apagadas (E9 y E10 fuera del alcance).

Criterios acordados con Héctor:
1. Sin JWT o con JWT inválido → 401, aunque llegue X-API-Key.
2. Usuario autenticado + X-API-Key con la delegación apagada → 403.
3. Un JWT marcado como delegado, sin X-API-Key, no es una sesión humana → 403.
"""

import pytest

from app.services.evidencias_config import config
from app.services.evidencias_seguridad import crear_jwt, es_jwt_delegado
from capturista.conftest import CAPTURISTA, CLAVE_EQ9, SECRETO_PRUEBAS

EVIDENCIAS = "/api/v1/capturista/casos/1/evidencias"


def _token(**claims):
    base = {"id_usuario": 2, "rol": "CAPTURISTA"}
    return {"Authorization": "Bearer " + crear_jwt({**base, **claims}, SECRETO_PRUEBAS)}


def test_la_delegacion_esta_apagada_por_defecto():
    assert config.delegacion_habilitada is False


@pytest.mark.parametrize("clave", [CLAVE_EQ9, "no-existe", ""])
def test_sin_jwt_es_401_aunque_haya_api_key(cliente, jwt_obligatorio, clave):
    r = cliente.get(EVIDENCIAS, headers={"X-API-Key": clave})
    assert r.status_code == 401


def test_jwt_invalido_es_401_aunque_haya_api_key(cliente, jwt_obligatorio):
    malo = {"Authorization": "Bearer no.es.un.jwt", "X-API-Key": CLAVE_EQ9}
    assert cliente.get(EVIDENCIAS, headers=malo).status_code == 401


@pytest.mark.parametrize("clave", [CLAVE_EQ9, "no-existe", ""])
def test_usuario_autenticado_con_api_key_recibe_403(cliente, jwt_obligatorio, clave):
    r = cliente.get(EVIDENCIAS, headers={**_token(), "X-API-Key": clave})
    assert r.status_code == 403
    assert "no están habilitadas" in r.json()["detail"]


def test_api_key_en_modo_desarrollo_tambien_recibe_403(cliente):
    r = cliente.get(EVIDENCIAS, headers={**CAPTURISTA, "X-API-Key": CLAVE_EQ9})
    assert r.status_code == 403


@pytest.mark.parametrize(
    "marca",
    [
        {"delegado": True},
        {"tipo_token": "delegado"},
        {"token_type": "SERVICE"},
        {"act": {"sub": "eq09"}},
        {"id_credencial": 7},
    ],
)
def test_jwt_delegado_sin_api_key_no_es_sesion_humana(cliente, jwt_obligatorio, marca):
    assert es_jwt_delegado({"id_usuario": 2, **marca})
    r = cliente.get(EVIDENCIAS, headers=_token(**marca))
    assert r.status_code == 403
    assert "token delegado" in r.json()["detail"]


def test_jwt_ordinario_sin_api_key_si_entra(cliente, jwt_obligatorio):
    assert not es_jwt_delegado({"id_usuario": 2, "rol": "CAPTURISTA"})
    assert cliente.get(EVIDENCIAS, headers=_token()).status_code == 200
