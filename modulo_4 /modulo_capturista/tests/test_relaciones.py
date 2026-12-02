"""RF-04.06: relaciones entre entidades y etiquetas."""

from tests.conftest import CAPTURISTA

BASE = "/api/v1/capturista"


def relacionar(cliente, origen, destino, tipo="USA_CORREO"):
    return cliente.post(
        f"{BASE}/evidencias/{origen}/relaciones",
        json={"id_evidencia_destino": destino, "tipo_relacion": tipo},
        headers=CAPTURISTA,
    )


def test_relaciona_persona_correo_dominio(cliente, crear):
    persona = crear("PERSONA", {"nombre_completo": "Persona Ficticia"})
    correo = crear()
    dominio = crear("DOMINIO", {"dominio": "boletos-ficticios.example"})
    assert relacionar(cliente, persona, correo).status_code == 201
    assert relacionar(cliente, correo, dominio, "pertenece a").status_code == 201

    detalle = cliente.get(f"{BASE}/evidencias/{correo}", headers=CAPTURISTA).json()[
        "data"
    ]
    tipos = {r["tipo_relacion"]: r["direccion"] for r in detalle["relaciones"]}
    assert tipos == {"USA_CORREO": "ENTRANTE", "PERTENECE_A": "SALIENTE"}

    grafo = cliente.get(f"{BASE}/casos/1/grafo", headers=CAPTURISTA).json()["data"]
    assert len(grafo["nodos"]) == 3 and len(grafo["aristas"]) == 2


def test_no_duplica_ni_autorrelaciona(cliente, crear):
    a, b = crear(), crear("IP", {"direccion_ip": "192.0.2.1"})
    assert relacionar(cliente, a, b).status_code == 201
    assert relacionar(cliente, a, b).status_code == 409
    assert relacionar(cliente, b, a).status_code == 409  # mismo vínculo al revés
    assert relacionar(cliente, a, a).status_code == 422
    assert relacionar(cliente, a, b, "no valido!").status_code == 422


def test_solo_relaciona_evidencias_del_mismo_caso(cliente, crear):
    a = crear()
    b = crear(caso=2)
    assert relacionar(cliente, a, b).status_code == 422


def test_baja_de_relacion_queda_en_custodia(cliente, crear):
    a, b = crear(), crear("IP", {"direccion_ip": "192.0.2.1"})
    id_rel = relacionar(cliente, a, b).json()["data"]["id_relacion"]
    r = cliente.patch(
        f"{BASE}/relaciones/{id_rel}/baja",
        json={"motivo": "Vínculo erróneo"},
        headers=CAPTURISTA,
    )
    assert r.status_code == 200
    acciones = [
        m["accion"]
        for m in cliente.get(
            f"{BASE}/evidencias/{a}/custodia", headers=CAPTURISTA
        ).json()["data"]
    ]
    assert acciones == ["ALTA", "RELACION", "BAJA_RELACION"]
    assert (
        cliente.get(f"{BASE}/casos/1/grafo", headers=CAPTURISTA).json()["data"][
            "aristas"
        ]
        == []
    )


def test_etiquetas_asignar_filtrar_y_quitar(cliente, crear):
    a, b = crear(), crear("IP", {"direccion_ip": "192.0.2.1"})
    r = cliente.post(
        f"{BASE}/evidencias/{a}/etiquetas",
        json={"nombre": "Sospechoso", "color": "rose"},
        headers=CAPTURISTA,
    )
    assert r.status_code == 201 and r.json()["data"]["nombre"] == "sospechoso"
    assert (
        cliente.post(
            f"{BASE}/evidencias/{a}/etiquetas",
            json={"nombre": "sospechoso"},
            headers=CAPTURISTA,
        ).status_code
        == 409
    )
    assert (
        cliente.post(
            f"{BASE}/evidencias/{b}/etiquetas",
            json={"nombre": "<b>x</b>"},
            headers=CAPTURISTA,
        ).status_code
        == 422
    )

    filtrado = cliente.get(
        f"{BASE}/casos/1/evidencias",
        params={"etiqueta": "sospechoso"},
        headers=CAPTURISTA,
    ).json()["data"]
    assert [e["id_evidencia"] for e in filtrado["items"]] == [a]
    assert (
        cliente.get(f"{BASE}/etiquetas", headers=CAPTURISTA).json()["data"][0]["nombre"]
        == "sospechoso"
    )

    id_etq = r.json()["data"]["id_etiqueta"]
    assert (
        cliente.delete(
            f"{BASE}/evidencias/{a}/etiquetas/{id_etq}", headers=CAPTURISTA
        ).status_code
        == 200
    )
    acciones = [
        m["accion"]
        for m in cliente.get(
            f"{BASE}/evidencias/{a}/custodia", headers=CAPTURISTA
        ).json()["data"]
    ]
    assert acciones == ["ALTA", "ETIQUETA", "QUITAR_ETIQUETA"]
