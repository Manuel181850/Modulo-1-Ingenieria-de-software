"""RF-04.02, RF-04.03, RF-04.05 y RF-04.07."""

import pytest

from capturista.conftest import CAPTURISTA, datos_evidencia

BASE = "/api/v1/capturista"

EJEMPLOS = {
    "PERSONA": {
        "nombre_completo": "Persona Ficticia Uno",
        "fecha_nacimiento": "1990-05-04",
    },
    "ALIAS": {"usuario": "alias_demo", "plataforma": "Foro"},
    "CORREO": {"correo": "demo@correo.example", "verificado": "si"},
    "TELEFONO": {"numero": "+52 444 000 1111", "tipo_linea": "MOVIL"},
    "DOMINIO": {"dominio": "Sitio-Demo.example"},
    "IP": {"direccion_ip": "198.51.100.7"},
    "PERFIL_RED_SOCIAL": {
        "url_perfil": "https://social.example/demo",
        "red_social": "X",
    },
    "UBICACION": {"descripcion": "Lugar de entrega", "latitud": "22.15"},
    "ORGANIZACION": {"nombre": "Organización Demo"},
    "VEHICULO": {"placa": "ABC-123-D", "anio": 2019},
    "IMAGEN": {"titulo": "Captura de pantalla"},
    "DOCUMENTO": {"titulo": "Contrato ficticio"},
}


@pytest.mark.parametrize("clave", sorted(EJEMPLOS))
def test_registra_los_doce_tipos_de_entidad(cliente, clave):
    r = cliente.post(
        f"{BASE}/casos/1/evidencias",
        json=datos_evidencia(clave, EJEMPLOS[clave]),
        headers=CAPTURISTA,
    )
    assert r.status_code == 201, r.text
    data = r.json()["data"]
    assert data["tipo"]["clave"] == clave
    assert data["valor_principal"]
    assert data["pendiente_archivo"] is (clave in {"IMAGEN", "DOCUMENTO"})


def test_registra_fuente_herramienta_fecha_y_capturista(cliente):
    r = cliente.post(
        f"{BASE}/casos/1/evidencias", json=datos_evidencia(), headers=CAPTURISTA
    )
    data = r.json()["data"]
    assert data["fuente"] == "Biografía del perfil de la red social"
    assert data["herramienta"] == "Holehe"
    assert data["fecha_obtencion"].startswith("2026-11-20")
    assert data["id_capturista"] == 2  # siempre el usuario de la sesión
    assert data["version"] == 1


def test_normaliza_valores(cliente):
    r = cliente.post(
        f"{BASE}/casos/1/evidencias",
        json=datos_evidencia("DOMINIO", {"dominio": "Sitio-Demo.EXAMPLE."}),
        headers=CAPTURISTA,
    )
    assert r.json()["data"]["valor_principal"] == "sitio-demo.example"


@pytest.mark.parametrize(
    "clave,atributos",
    [
        ("CORREO", {"correo": "no-es-correo"}),
        ("IP", {"direccion_ip": "999.1.1.1"}),
        ("DOMINIO", {"dominio": "sin_punto"}),
        ("TELEFONO", {"numero": "abc"}),
        ("PERFIL_RED_SOCIAL", {"url_perfil": "javascript:alert(1)", "red_social": "X"}),
        (
            "PERFIL_RED_SOCIAL",
            {"url_perfil": "https://a.example", "red_social": "MySpace"},
        ),
        ("PERSONA", {"alias": "falta el nombre"}),
        ("CORREO", {"correo": "a@b.example", "campo_inventado": "x"}),
        ("VEHICULO", {"placa": "X1", "anio": "dos mil"}),
        ("PERSONA", {"nombre_completo": "P", "fecha_nacimiento": "31/12/1990"}),
    ],
)
def test_rechaza_datos_invalidos(cliente, clave, atributos):
    r = cliente.post(
        f"{BASE}/casos/1/evidencias",
        json=datos_evidencia(clave, atributos),
        headers=CAPTURISTA,
    )
    assert r.status_code == 422
    assert "detail" in r.json()


def test_rechaza_fecha_futura_y_tipo_inexistente(cliente):
    futura = datos_evidencia(fecha_obtencion="2999-01-01T00:00:00Z")
    assert (
        cliente.post(
            f"{BASE}/casos/1/evidencias", json=futura, headers=CAPTURISTA
        ).status_code
        == 422
    )
    sin_tipo = datos_evidencia(clave="NAVE_ESPACIAL")
    assert (
        cliente.post(
            f"{BASE}/casos/1/evidencias", json=sin_tipo, headers=CAPTURISTA
        ).status_code
        == 422
    )


def test_quita_html_para_evitar_xss(cliente):
    r = cliente.post(
        f"{BASE}/casos/1/evidencias",
        json=datos_evidencia(
            "ALIAS",
            {"usuario": "<script>alert(1)</script>demo"},
            notas="<img src=x onerror=alert(1)>Nota segura",
        ),
        headers=CAPTURISTA,
    )
    data = r.json()["data"]
    assert (
        "<" not in data["valor_principal"] and data["valor_principal"] == "alert(1)demo"
    )
    assert data["notas"] == "Nota segura"


def test_alta_genera_cadena_de_custodia(cliente, crear):
    id_ev = crear()
    movimientos = cliente.get(
        f"{BASE}/evidencias/{id_ev}/custodia", headers=CAPTURISTA
    ).json()["data"]
    assert [m["accion"] for m in movimientos] == ["ALTA"]
    assert (
        movimientos[0]["datos_nuevos"]["valor_principal"]
        == "ventas@boletos-ficticios.example"
    )
    assert movimientos[0]["id_usuario"] == 2


def test_modificacion_guarda_antes_y_despues(cliente, crear):
    id_ev = crear()
    r = cliente.put(
        f"{BASE}/evidencias/{id_ev}",
        json={
            "herramienta": "theHarvester",
            "motivo": "Se corrigió la herramienta usada",
        },
        headers=CAPTURISTA,
    )
    assert r.status_code == 200
    assert r.json()["data"]["version"] == 2
    movimientos = cliente.get(
        f"{BASE}/evidencias/{id_ev}/custodia", headers=CAPTURISTA
    ).json()["data"]
    cambio = movimientos[-1]
    assert cambio["accion"] == "MODIFICACION"
    assert cambio["datos_anteriores"] == {"herramienta": "Holehe"}
    assert cambio["datos_nuevos"] == {"herramienta": "theHarvester"}
    assert cambio["motivo"] == "Se corrigió la herramienta usada"


def test_modificacion_exige_motivo_y_cambios(cliente, crear):
    id_ev = crear()
    sin_motivo = cliente.put(
        f"{BASE}/evidencias/{id_ev}", json={"herramienta": "X"}, headers=CAPTURISTA
    )
    assert sin_motivo.status_code == 422
    sin_cambio = cliente.put(
        f"{BASE}/evidencias/{id_ev}",
        json={"herramienta": "Holehe", "motivo": "Sin cambios reales"},
        headers=CAPTURISTA,
    )
    assert sin_cambio.status_code == 400


def test_baja_logica_sin_borrado_fisico(cliente, crear):
    id_ev = crear()
    r = cliente.patch(
        f"{BASE}/evidencias/{id_ev}/baja",
        json={"motivo": "Dato duplicado"},
        headers=CAPTURISTA,
    )
    assert r.status_code == 200
    # No existe borrado físico por la API
    assert (
        cliente.delete(f"{BASE}/evidencias/{id_ev}", headers=CAPTURISTA).status_code
        == 405
    )
    # Ya no aparece en la búsqueda normal, pero se conserva
    lista = cliente.get(f"{BASE}/casos/1/evidencias", headers=CAPTURISTA).json()["data"]
    assert lista["total"] == 0
    todas = cliente.get(
        f"{BASE}/casos/1/evidencias", params={"incluir_bajas": True}, headers=CAPTURISTA
    ).json()["data"]
    assert todas["total"] == 1 and todas["items"][0]["activo"] is False
    acciones = [
        m["accion"]
        for m in cliente.get(
            f"{BASE}/evidencias/{id_ev}/custodia", headers=CAPTURISTA
        ).json()["data"]
    ]
    assert acciones == ["ALTA", "BAJA_LOGICA"]
    # Una evidencia de baja ya no se modifica
    assert (
        cliente.put(
            f"{BASE}/evidencias/{id_ev}",
            json={"notas": "x", "motivo": "intento"},
            headers=CAPTURISTA,
        ).status_code
        == 409
    )


def test_busqueda_por_texto_tipo_y_fecha(cliente, crear):
    crear()
    crear(
        "IP",
        {"direccion_ip": "203.0.113.45", "proveedor": "Hosting Sombrio"},
        fecha_obtencion="2026-11-01T08:00:00Z",
    )
    crear("PERSONA", {"nombre_completo": "Ricardo Ficticio"}, herramienta="Entrevista")

    def buscar(**params):
        return cliente.get(
            f"{BASE}/casos/1/evidencias", params=params, headers=CAPTURISTA
        ).json()["data"]

    assert buscar()["total"] == 3
    assert buscar(q="sombrio")["total"] == 1  # busca también dentro de atributos
    assert buscar(q="RICARDO")["items"][0]["tipo"]["clave"] == "PERSONA"
    assert buscar(tipo="ip")["total"] == 1
    assert buscar(desde="2026-11-15")["total"] == 2
    assert buscar(hasta="2026-11-05")["total"] == 1
    assert buscar(q="%")["total"] == 0  # comodines escapados
    pagina = buscar(limit=2, page=2)
    assert pagina["total"] == 3 and len(pagina["items"]) == 1


def test_consulta_de_detalle_queda_en_bitacora(cliente, crear, sesion_bd):
    from app.models import BitacoraAuditoria

    id_ev = crear()
    assert (
        cliente.get(f"{BASE}/evidencias/{id_ev}", headers=CAPTURISTA).status_code == 200
    )
    with sesion_bd() as db:
        acciones = [
            b.accion
            for b in db.query(BitacoraAuditoria).order_by(BitacoraAuditoria.id_bitacora)
        ]
        assert acciones == ["CREAR_EVIDENCIA", "CONSULTAR_EVIDENCIA"]
        assert db.query(BitacoraAuditoria).first().modulo == "CAPTURISTA"


def test_datos_evidencia_permite_omitir_o_anular_referencia_plantilla():
    from capturista.conftest import OMITIR, REFERENCIA_LOCAL, datos_evidencia

    assert datos_evidencia()["referencia_plantilla"] == REFERENCIA_LOCAL
    assert "referencia_plantilla" not in datos_evidencia(referencia_plantilla=OMITIR)
    assert datos_evidencia(referencia_plantilla=None)["referencia_plantilla"] is None
    otra = {"origen": "E5", "id_plantilla": 7, "version": 2}
    assert datos_evidencia(referencia_plantilla=otra)["referencia_plantilla"] == otra
