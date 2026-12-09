"""RF-04.01: mostrar únicamente los casos asignados al capturista."""

from capturista.conftest import CAPTURISTA, OTRO_CAPTURISTA

URL = "/api/v1/capturista/casos-asignados"


def test_solo_muestra_casos_asignados(cliente):
    r = cliente.get(URL, headers=CAPTURISTA)
    assert r.status_code == 200
    folios = {c["numero_caso"] for c in r.json()["data"]}
    assert folios == {
        "UDINT-2026-0001",
        "UDINT-2026-0002",
        "UDINT-2026-0004",
        "UDINT-2026-0005",
    }
    assert "UDINT-2026-0003" not in folios


def test_incluye_estatus_y_ultima_actualizacion(cliente, crear):
    crear()
    casos = {
        c["id_caso"]: c for c in cliente.get(URL, headers=CAPTURISTA).json()["data"]
    }
    assert casos[1]["estatus"] == "EN INVESTIGACION"
    assert casos[1]["total_evidencias"] == 1
    assert casos[1]["ultima_actualizacion"] is not None
    assert casos[2]["total_evidencias"] == 0


def test_filtra_por_estatus_y_texto(cliente):
    r = cliente.get(URL, params={"estatus": "CERRADO"}, headers=CAPTURISTA)
    assert [c["numero_caso"] for c in r.json()["data"]] == ["UDINT-2026-0004"]
    r = cliente.get(URL, params={"q": "boletos"}, headers=CAPTURISTA)
    assert [c["id_caso"] for c in r.json()["data"]] == [1]


def test_otro_capturista_ve_solo_su_caso(cliente):
    r = cliente.get(URL, headers=OTRO_CAPTURISTA)
    assert [c["numero_caso"] for c in r.json()["data"]] == ["UDINT-2026-0003"]


def test_catalogo_tiene_los_doce_tipos_con_campos(cliente):
    r = cliente.get("/api/v1/capturista/tipos-entidad", headers=CAPTURISTA)
    tipos = r.json()["data"]
    assert len(tipos) == 12
    claves = {t["clave"] for t in tipos}
    assert {
        "PERSONA",
        "ALIAS",
        "CORREO",
        "TELEFONO",
        "DOMINIO",
        "IP",
        "PERFIL_RED_SOCIAL",
        "UBICACION",
        "ORGANIZACION",
        "VEHICULO",
        "IMAGEN",
        "DOCUMENTO",
    } == claves
    assert all(t["campos"] for t in tipos)
    assert all(t["origen_plantilla"] == "CATALOGO_LOCAL" for t in tipos)


def test_rechaza_estatus_de_filtro_no_valido(cliente):
    r = cliente.get(URL, params={"estatus": "TERMINADO"}, headers=CAPTURISTA)
    assert r.status_code == 422
    assert "Estatus no válido" in r.json()["detail"]
    r = cliente.get(URL, params={"estatus": "en pausa"}, headers=CAPTURISTA)
    assert r.status_code == 200
    assert [c["estatus"] for c in r.json()["data"]] == ["EN PAUSA"]
