"""Pruebas de la PoC del chatbot, sin Telegram ni red."""

from datetime import datetime, timedelta, timezone

import pytest

from src.chatbot import (
    MAX_INTENTOS,
    CasoNoEncontrado,
    ClienteMock,
    ErrorApiCasos,
    ServicioChatbot,
    normalizar_folio,
)

CHAT = "123456789"
AHORA = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)
TARDE = AHORA + timedelta(minutes=11)


@pytest.fixture
def servicio():
    return ServicioChatbot(ClienteMock())


def vincular(servicio, id_usuario=7):
    servicio.vincular(CHAT, str(id_usuario), AHORA)
    codigo = servicio.vinculaciones[CHAT].codigo
    servicio.codigo(CHAT, codigo, AHORA)
    return codigo


# --- cliente de casos ---------------------------------------------------
@pytest.mark.parametrize(
    "entrada", ["UDINT-2026-0001", "udint-2026-0001", "udint 2026 0001", "2026-0001"]
)
def test_normalizar_folio(entrada):
    assert normalizar_folio(entrada) == "UDINT-2026-0001"


def test_folio_vacio_y_caso_inexistente():
    with pytest.raises(ValueError):
        normalizar_folio("  ")
    with pytest.raises(CasoNoEncontrado):
        ClienteMock().obtener_caso("UDINT-2026-9999")


def test_listar_casos_filtra_por_usuario_y_limite():
    cliente = ClienteMock()
    assert len(cliente.listar_casos_de_usuario(9)) == 2
    assert len(cliente.listar_casos_de_usuario(7)) == 1
    assert cliente.listar_casos_de_usuario(999) == []
    assert len(cliente.listar_casos_de_usuario(9, limite=1)) == 1


# --- vinculación --------------------------------------------------------
def test_flujo_feliz(servicio):
    assert "código" in servicio.vincular(CHAT, "7", AHORA)
    codigo = servicio.vinculaciones[CHAT].codigo
    assert len(codigo) == 6 and not set(codigo) & {"O", "0", "I", "1", "L"}
    assert "vinculada" in servicio.codigo(CHAT, codigo, AHORA)


def test_codigo_tolera_minusculas_y_espacios(servicio):
    servicio.vincular(CHAT, "7", AHORA)
    sucio = f" {servicio.vinculaciones[CHAT].codigo.lower()} "
    assert "vinculada" in servicio.codigo(CHAT, sucio, AHORA)


def test_codigo_se_consume_y_no_se_vincula_dos_veces(servicio):
    vincular(servicio)
    assert servicio.vinculaciones[CHAT].codigo is None
    assert "ya está vinculada" in servicio.vincular(CHAT, "9", AHORA)


def test_argumento_invalido_y_sin_solicitud_previa(servicio):
    assert "Uso:" in servicio.vincular(CHAT, "abc", AHORA)
    assert "solicitud activa" in servicio.codigo(CHAT, "ABC123", AHORA)


def test_codigo_expirado(servicio):
    servicio.vincular(CHAT, "7", AHORA)
    codigo = servicio.vinculaciones[CHAT].codigo
    assert "expiró" in servicio.codigo(CHAT, codigo, TARDE)
    assert servicio.vinculaciones[CHAT].estado == "EXPIRADA"


def test_se_revoca_tras_demasiados_intentos(servicio):
    servicio.vincular(CHAT, "7", AHORA)
    for _ in range(MAX_INTENTOS - 1):
        assert "incorrecto" in servicio.codigo(CHAT, "XXXXXX", AHORA)
    assert "Demasiados intentos" in servicio.codigo(CHAT, "XXXXXX", AHORA)
    assert servicio.vinculaciones[CHAT].estado == "REVOCADA"


# --- consulta de casos --------------------------------------------------
def test_consultas_rechazadas_sin_vincular(servicio):
    assert servicio.caso(CHAT, "UDINT-2026-0001") == servicio.SIN_VINCULAR
    assert servicio.miscasos(CHAT) == servicio.SIN_VINCULAR


def test_consultar_caso_vinculado(servicio):
    vincular(servicio)
    texto = servicio.caso(CHAT, "2026-0001")
    assert "UDINT-2026-0001" in texto
    assert "Campaña de phishing" in texto
    assert "🟠" in texto  # prioridad ALTA


def test_caso_inexistente_o_folio_vacio(servicio):
    vincular(servicio)
    assert "No encontré" in servicio.caso(CHAT, "UDINT-2026-9999")
    assert "Uso:" in servicio.caso(CHAT, "")


def test_miscasos_lista_solo_los_asignados(servicio):
    vincular(servicio, id_usuario=7)
    texto = servicio.miscasos(CHAT)
    assert "UDINT-2026-0001" in texto
    assert "UDINT-2026-0002" not in texto  # no asignado al usuario 7


def test_desvincular_bloquea_consultas(servicio):
    vincular(servicio)
    assert "revocada" in servicio.desvincular(CHAT)
    assert servicio.caso(CHAT, "UDINT-2026-0001") == servicio.SIN_VINCULAR


def test_api_caida_devuelve_mensaje_amable(servicio):
    class Caido:
        def obtener_caso(self, folio):
            raise ErrorApiCasos("timeout")

        def listar_casos_de_usuario(self, id_usuario, limite=5):
            raise ErrorApiCasos("timeout")

    vincular(servicio)
    servicio.cliente = Caido()
    assert "no está disponible" in servicio.caso(CHAT, "UDINT-2026-0001")
    assert "no está disponible" in servicio.miscasos(CHAT)
