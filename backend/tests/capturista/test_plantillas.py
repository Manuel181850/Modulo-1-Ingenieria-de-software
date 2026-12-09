"""Regresión INC-04: referencias explícitas, catálogo y preservación histórica."""
import pytest

from app.models_evidencias import Evidencia
from app.services import plantillas
from capturista.conftest import CAPTURISTA, OMITIR, datos_evidencia

BASE = "/api/v1/capturista"
ALTA = f"{BASE}/casos/1/evidencias"
LOCAL = {"origen": "CATALOGO_LOCAL"}
E5 = {"origen": "EQUIPO_5", "id": "correo", "version": 2}

PLANTILLA_EQ5 = {
    "id": "correo", "clave_tipo": "CORREO", "version": 2, "activa": True,
    "campos": [
        {"nombre": "correo", "tipo": "correo", "requerido": True},
        {"nombre": "fuga_conocida", "tipo": "booleano", "requerido": True},
    ],
}


def _mock_e5(monkeypatch):
    monkeypatch.setattr(plantillas, "consultar_listado_e5", lambda _: [{"id": "correo"}])
    monkeypatch.setattr(
        plantillas, "consultar_detalle_e5",
        lambda pid, auth, version=None: PLANTILLA_EQ5 if pid == "correo" and version in (None, 2) else None,
    )


def test_usa_campos_del_equipo_5_cuando_estan_disponibles(cliente, monkeypatch, sesion_bd):
    _mock_e5(monkeypatch)
    tipos = {t["clave"]: t for t in cliente.get(f"{BASE}/tipos-entidad", headers=CAPTURISTA).json()["data"]}
    assert tipos["CORREO"]["referencia_plantilla"] == E5
    assert [c["nombre"] for c in tipos["CORREO"]["campos"]] == ["correo", "fuga_conocida"]
    assert tipos["IP"]["referencia_plantilla"] == LOCAL
    falta = cliente.post(ALTA, json=datos_evidencia(referencia_plantilla=E5), headers=CAPTURISTA)
    assert falta.status_code == 422
    completa = cliente.post(
        ALTA, json=datos_evidencia(atributos={"correo": "a@b.example", "fuga_conocida": True},
                                  referencia_plantilla=E5), headers=CAPTURISTA,
    )
    assert completa.status_code == 201, completa.text
    data = completa.json()["data"]
    assert data["referencia_plantilla"] == E5
    assert "_plantilla" not in data["atributos"]
    with sesion_bd() as db:
        assert db.get(Evidencia, data["id_evidencia"]).atributos["_plantilla"] == E5
    url = f"{BASE}/evidencias/{data['id_evidencia']}"
    consulta = cliente.get(url, headers=CAPTURISTA).json()["data"]
    assert "_plantilla" not in consulta["atributos"]
    assert consulta["referencia_plantilla"] == E5
    assert consulta["definicion_plantilla"]["version"] == 2
    assert consulta["edicion_habilitada"] is True
    monkeypatch.setattr(plantillas, "consultar_detalle_e5", lambda *a, **k: None)
    consulta = cliente.get(url, headers=CAPTURISTA).json()["data"]
    assert consulta["edicion_habilitada"] is False
    r = cliente.put(url, json={"notas": "No debe guardarse", "motivo": "Prueba histórica"}, headers=CAPTURISTA)
    assert r.status_code == 409
    assert r.json()["detail"]["codigo"] == "PLANTILLA_HISTORICA_NO_DISPONIBLE"


def test_si_el_equipo_5_no_responde_usa_el_catalogo_local(cliente, monkeypatch):
    monkeypatch.setattr(plantillas, "consultar_listado_e5", lambda _: [])
    monkeypatch.setattr(plantillas, "consultar_detalle_e5", lambda *a, **k: None)
    tipos = cliente.get(f"{BASE}/tipos-entidad", headers=CAPTURISTA).json()["data"]
    assert all(t["referencia_plantilla"] == LOCAL for t in tipos)
    assert cliente.post(ALTA, json=datos_evidencia(), headers=CAPTURISTA).status_code == 201
    assert cliente.post(ALTA, json=datos_evidencia(referencia_plantilla=E5), headers=CAPTURISTA).status_code == 503


def test_alta_local_guarda_referencia_y_edicion(cliente, sesion_bd):
    r = cliente.post(ALTA, json=datos_evidencia(), headers=CAPTURISTA)
    assert r.status_code == 201, r.text
    data = r.json()["data"]
    id_ev = data["id_evidencia"]
    assert data["referencia_plantilla"] == LOCAL
    assert "_plantilla" not in data["atributos"]
    with sesion_bd() as db:
        assert db.get(Evidencia, id_ev).atributos["_plantilla"] == LOCAL
    assert data["definicion_plantilla"]["origen"] == "CATALOGO_LOCAL"
    assert data["edicion_habilitada"] is True
    url = f"{BASE}/evidencias/{id_ev}"
    r = cliente.put(url, json={"atributos": {"correo": "nuevo@example.com", "verificado": False},
                              "motivo": "Corrección ficticia"}, headers=CAPTURISTA)
    assert r.status_code == 200, r.text
    assert r.json()["data"]["version"] == 2
    assert "_plantilla" not in r.json()["data"]["atributos"]
    assert r.json()["data"]["referencia_plantilla"] == LOCAL
    consulta = cliente.get(url, headers=CAPTURISTA)
    assert consulta.status_code == 200, consulta.text
    assert "_plantilla" not in consulta.json()["data"]["atributos"]
    assert consulta.json()["data"]["referencia_plantilla"] == LOCAL
    with sesion_bd() as db:
        assert db.get(Evidencia, id_ev).atributos["_plantilla"] == LOCAL
    historial = cliente.get(url + "/custodia", headers=CAPTURISTA).json()["data"]
    assert [m["accion"] for m in historial] == ["ALTA", "MODIFICACION"]
    assert historial[0]["datos_nuevos"]["atributos"]["_plantilla"] == LOCAL


def test_historica_sin_referencia_preserva_atributos(cliente, crear, sesion_bd):
    id_ev = crear()
    with sesion_bd() as db:
        ev = db.get(Evidencia, id_ev)
        ev.atributos = {"correo": ev.valor_principal, "dato_historico": {"valor": 1}}
        db.commit()
    url = f"{BASE}/evidencias/{id_ev}"
    data = cliente.get(url, headers=CAPTURISTA).json()["data"]
    assert data["referencia_plantilla"] == {"origen": "SIN_REFERENCIA"}
    assert data["edicion_habilitada"] is True
    assert data["definicion_plantilla"]["clave_tipo"] == "CORREO"
    r = cliente.put(url, json={"atributos": {"correo": "nuevo@example.com", "dato_historico": {"valor": True}},
                              "motivo": "No alterar historia"}, headers=CAPTURISTA)
    assert r.status_code == 422
    r = cliente.put(url, json={"atributos": {"correo": "nuevo@example.com"},
                              "motivo": "Corrección ficticia"}, headers=CAPTURISTA)
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["atributos"]["dato_historico"] == {"valor": 1}
    assert "_plantilla" not in data["atributos"]
    assert data["referencia_plantilla"] == {"origen": "SIN_REFERENCIA"}
    assert data["version"] == 2


@pytest.mark.parametrize("meta", [None, {}, {"origen": "DESCONOCIDO"}, {"origen": "EQUIPO_5", "id": "correo"}])
def test_referencia_danada_no_se_disfraza_ni_permite_edicion(cliente, crear, sesion_bd, meta):
    id_ev = crear()
    with sesion_bd() as db:
        ev = db.get(Evidencia, id_ev)
        ev.atributos = {**ev.atributos, "_plantilla": meta}
        db.commit()
    url = f"{BASE}/evidencias/{id_ev}"
    data = cliente.get(url, headers=CAPTURISTA).json()["data"]
    assert "_plantilla" not in data["atributos"]
    assert data["referencia_plantilla"] is None
    assert data["definicion_plantilla"] is None
    assert data["edicion_habilitada"] is False
    r = cliente.put(url, json={"notas": "No guardar", "motivo": "Prueba negativa"}, headers=CAPTURISTA)
    assert r.status_code == 409
    assert [m["accion"] for m in cliente.get(url + "/custodia", headers=CAPTURISTA).json()["data"]] == ["ALTA"]


def test_referencia_omitida_es_local_y_rechaza_manipulacion(cliente, monkeypatch):
    _mock_e5(monkeypatch)
    r = cliente.post(ALTA, json=datos_evidencia(referencia_plantilla=OMITIR), headers=CAPTURISTA)
    assert r.status_code == 201, r.text
    assert r.json()["data"]["referencia_plantilla"] == LOCAL
    for ref in (None, {"origen": "SIN_REFERENCIA"}, {"origen": "EQUIPO_5", "id": "correo", "version": True}):
        assert cliente.post(ALTA, json=datos_evidencia(referencia_plantilla=ref), headers=CAPTURISTA).status_code == 422
    r = cliente.post(ALTA, json=datos_evidencia(atributos={"correo": "a@b.example", "_plantilla": LOCAL}), headers=CAPTURISTA)
    assert r.status_code == 422
    r = cliente.post(ALTA, json=datos_evidencia(referencia_plantilla={**E5, "version": 1}), headers=CAPTURISTA)
    assert r.status_code == 409
