import httpx
from fastapi.testclient import TestClient

from app.config import Config
from app.demo import DemoEntrada, atender_demo, interpretar_texto
from app.fuente_ejemplo import FuenteEjemplo
from app.fuente_plataforma import FuentePlataforma
from app.main import construir_app


def test_interpreta_el_guion():
    assert interpretar_texto("consulta el caso 1042")[1]["name"] == "ConsultarCasoIntent"
    assert interpretar_texto("consulta el caso 1042")[1]["slots"]["numeroCaso"]["value"] == "1042"
    assert interpretar_texto("quién lleva el caso 1042")[1]["name"] == "ConsultarInvestigadoresIntent"
    assert interpretar_texto("estatus del caso 1042")[1]["name"] == "ConsultarEstatusIntent"
    assert interpretar_texto("mis alertas")[1]["name"] == "MisAlertasIntent"
    assert interpretar_texto("siguiente")[1]["name"] == "SiguienteAlertaIntent"
    assert interpretar_texto("hola") == ("LaunchRequest", None)
    assert interpretar_texto("plátano")[1]["name"] == "AMAZON.FallbackIntent"


def test_el_ensayo_responde_el_caso_ficticio():
    fuente = FuenteEjemplo()
    saludo = atender_demo(DemoEntrada(texto="hola", token="token-ana"), fuente)
    assert saludo["frase"].startswith("Hola, Ana.")
    caso = atender_demo(
        DemoEntrada(texto="consulta el caso 1042", token="token-ana", sesion=saludo["sesion"]),
        fuente,
    )
    assert "Ana Ruiz" in caso["frase"]
    assert "Luis Pérez" in caso["frase"]


def test_un_jwt_de_sesion_saluda_con_el_nombre_de_la_plataforma():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/usuarios/me":
            return httpx.Response(404)
        if request.url.path == "/api/v1/auth/perfil":
            assert request.headers["authorization"] == "Bearer eyJsesion.real"
            return httpx.Response(
                200,
                json={
                    "ok": True,
                    "data": {"id_usuario": 8, "nombre": "Brandon Guzmán", "usuario": "brandon"},
                },
            )
        return httpx.Response(404)

    config = Config(
        modo_datos="ejemplo",
        casos_base_url="http://plataforma.local",
        alertas_base_url="http://plataforma.local",
        usuarios_base_url="http://plataforma.local",
        bitacora_base_url="",
        skill_id="",
        verificar_timestamp=True,
    )
    app = construir_app(config)
    app.state.fuente_plataforma = FuentePlataforma(
        config, httpx.Client(transport=httpx.MockTransport(handler))
    )
    cliente = TestClient(app)
    respuesta = cliente.post(
        "/api/v1/alexa/demo",
        json={"texto": "hola", "token": "eyJsesion.real", "sesion": {}},
    )
    assert respuesta.status_code == 200
    assert respuesta.json()["frase"].startswith("Hola, Brandon.")

    prueba = cliente.post(
        "/api/v1/alexa/demo",
        json={"texto": "hola", "token": "token-ana", "sesion": {}},
    )
    assert prueba.json()["frase"].startswith("Hola, Ana.")


def test_endpoint_de_demo():
    config = Config(
        modo_datos="ejemplo",
        casos_base_url="",
        alertas_base_url="",
        usuarios_base_url="",
        bitacora_base_url="",
        skill_id="",
        verificar_timestamp=True,
    )
    cliente = TestClient(construir_app(config))
    respuesta = cliente.post(
        "/api/v1/alexa/demo",
        json={"texto": "consulta el caso 1042", "token": "token-ana", "sesion": {}},
    )
    assert respuesta.status_code == 200
    assert "correo institucional comprometido" in respuesta.json()["frase"]
