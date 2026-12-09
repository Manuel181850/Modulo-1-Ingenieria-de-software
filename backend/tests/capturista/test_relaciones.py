"""RF-04.06: relaciones entre entidades y etiquetas."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event

import pytest

from capturista.conftest import CAPTURISTA, OTRO_CAPTURISTA
from app.models import BitacoraAuditoria
from app.models_evidencias import (
    Etiqueta, Evidencia, EvidenciaEtiqueta, MovimientoCustodia, RelacionEvidencia,
)
from app.routers import relaciones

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
    assert sorted(acciones) == sorted(["ALTA", "RELACION", "BAJA_RELACION"])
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
    assert sorted(acciones) == sorted(["ALTA", "ETIQUETA", "QUITAR_ETIQUETA"])


# Escenarios adicionales v0.2. Los fixtures de identidad de conftest deben
# homologarse con Juan antes de ejecutar en el backend central.

def test_ambos_extremos_y_realta_relacion(cliente, crear, sesion_bd):
    a, b = crear(), crear("IP", {"direccion_ip": "192.0.2.2"})
    r = relacionar(cliente, a, b)
    assert r.status_code == 201
    id_rel = r.json()["data"]["id_relacion"]
    assert relacionar(cliente, a, b, "ASOCIADO_CON").status_code == 201
    assert cliente.patch(
        f"{BASE}/relaciones/{id_rel}/baja",
        json={"motivo": "Corrección ficticia"}, headers=CAPTURISTA,
    ).status_code == 200
    assert relacionar(cliente, b, a).status_code == 201
    with sesion_bd() as db:
        for eid in (a, b):
            movimientos = db.query(MovimientoCustodia).filter_by(
                id_evidencia=eid, accion="BAJA_RELACION"
            ).all()
            assert len(movimientos) == 1
            assert movimientos[0].datos_anteriores["activo"] is True
            assert movimientos[0].datos_nuevos["activo"] is False
            assert movimientos[0].id_usuario == 2


def test_motivo_vacio_despues_de_sanitizar(cliente, crear):
    a, b = crear(), crear("IP", {"direccion_ip": "192.0.2.3"})
    id_rel = relacionar(cliente, a, b).json()["data"]["id_relacion"]
    r = cliente.patch(
        f"{BASE}/relaciones/{id_rel}/baja",
        json={"motivo": "     "}, headers=CAPTURISTA,
    )
    assert r.status_code == 422
    grafo = cliente.get(f"{BASE}/casos/1/grafo", headers=CAPTURISTA).json()["data"]
    assert len(grafo["aristas"]) == 1


def test_evidencia_inactiva_no_admite_etiquetas_y_no_aparece_en_grafo(cliente, crear):
    a, b = crear(), crear("IP", {"direccion_ip": "192.0.2.4"})
    alta = relacionar(cliente, a, b)
    assert alta.status_code == 201, alta.text
    id_rel = alta.json()["data"]["id_relacion"]
    etiqueta = cliente.post(
        f"{BASE}/evidencias/{b}/etiquetas",
        json={"nombre": "prueba"}, headers=CAPTURISTA,
    ).json()["data"]["id_etiqueta"]
    assert cliente.patch(
        f"{BASE}/evidencias/{b}/baja",
        json={"motivo": "Dato de prueba dado de baja"}, headers=CAPTURISTA,
    ).status_code == 200
    assert cliente.post(
        f"{BASE}/evidencias/{b}/etiquetas", json={"nombre": "nueva"},
        headers=CAPTURISTA,
    ).status_code == 409
    assert cliente.delete(
        f"{BASE}/evidencias/{b}/etiquetas/{etiqueta}", headers=CAPTURISTA,
    ).status_code == 409
    assert relacionar(cliente, b, a).status_code == 409
    grafo = cliente.get(f"{BASE}/casos/1/grafo", headers=CAPTURISTA).json()["data"]
    assert {n["id"] for n in grafo["nodos"]} == {a}
    assert grafo["aristas"] == []

    # Acuerdo H24-05: se permite retirar el vínculo activo histórico.
    assert cliente.patch(
        f"{BASE}/relaciones/{id_rel}/baja",
        json={"motivo": "Retirar vínculo histórico"}, headers=CAPTURISTA,
    ).status_code == 200
    for eid in (a, b):
        movimientos = cliente.get(f"{BASE}/evidencias/{eid}/custodia", headers=CAPTURISTA)
        assert movimientos.status_code == 200, movimientos.text
        assert sum(m["accion"] == "BAJA_RELACION" for m in movimientos.json()["data"]) == 1


def test_caso_ajeno_no_permite_grafo_ni_mutacion(cliente, crear):
    a, b = crear(), crear("IP", {"direccion_ip": "192.0.2.5"})
    assert cliente.get(f"{BASE}/casos/1/grafo", headers=OTRO_CAPTURISTA).status_code == 403
    assert cliente.post(
        f"{BASE}/evidencias/{a}/relaciones",
        json={"id_evidencia_destino": b, "tipo_relacion": "ASOCIADO_CON"},
        headers=OTRO_CAPTURISTA,
    ).status_code == 403
    assert cliente.post(
        f"{BASE}/evidencias/{a}/etiquetas", json={"nombre": "prueba"},
        headers=OTRO_CAPTURISTA,
    ).status_code == 403


def test_grafo_auditado_sin_datos_sensibles(cliente, crear, sesion_bd):
    crear()
    assert cliente.get(f"{BASE}/casos/1/grafo", headers=CAPTURISTA).status_code == 200
    with sesion_bd() as db:
        eventos = db.query(BitacoraAuditoria).filter_by(
            accion="CONSULTAR_GRAFO", id_caso=1, id_usuario=2,
        ).all()
        assert len(eventos) == 1
        assert eventos[0].modulo == "CAPTURISTA"
        assert eventos[0].detalle == {"total_nodos": 1, "total_aristas": 0}


def test_rollback_si_falla_custodia_relacion(cliente, crear, sesion_bd, monkeypatch):
    import pytest

    a, b = crear(), crear("IP", {"direccion_ip": "192.0.2.6"})
    original = relaciones.registrar_movimiento

    def falla_segundo(db, evidencia, *args, **kwargs):
        if evidencia.id_evidencia == b:
            raise RuntimeError("fallo simulado")
        return original(db, evidencia, *args, **kwargs)

    monkeypatch.setattr(relaciones, "registrar_movimiento", falla_segundo)
    # TestClient por defecto propaga excepciones no manejadas del servidor.
    with pytest.raises(RuntimeError, match="fallo simulado"):
        relacionar(cliente, a, b)
    with sesion_bd() as db:
        assert db.query(RelacionEvidencia).count() == 0
        assert db.query(MovimientoCustodia).filter_by(accion="RELACION").count() == 0
        assert db.query(BitacoraAuditoria).filter_by(accion="RELACIONAR_EVIDENCIA").count() == 0


def test_rollback_si_falla_custodia_etiqueta(cliente, crear, sesion_bd, monkeypatch):
    import pytest

    a = crear()

    def falla(*args, **kwargs):
        raise RuntimeError("fallo simulado")

    monkeypatch.setattr(relaciones, "registrar_movimiento", falla)
    with pytest.raises(RuntimeError, match="fallo simulado"):
        cliente.post(
            f"{BASE}/evidencias/{a}/etiquetas",
            json={"nombre": "prueba"}, headers=CAPTURISTA,
        )
    with sesion_bd() as db:
        assert db.query(EvidenciaEtiqueta).count() == 0
        assert db.query(Etiqueta).filter_by(nombre="prueba").count() == 0
        assert db.query(MovimientoCustodia).filter_by(accion="ETIQUETA").count() == 0
        assert db.query(BitacoraAuditoria).filter_by(accion="ETIQUETAR_EVIDENCIA").count() == 0

# Escenarios candidatos de autorización RF-04.06.
# Reutilizan los fixtures previstos de E4. Ejecutar tras homologar imports
# y conftest con el backend consolidado; los encabezados X-Dev-* son solo
# para pruebas aisladas, no sustituyen las pruebas de JWT institucional.


def _preparar_operaciones_protegidas(cliente, crear):
    """Prepara recursos válidos para que la denegación no dependa del payload."""
    a = crear()
    b = crear("IP", {"direccion_ip": "192.0.2.7"})
    relacion = relacionar(cliente, a, b)
    assert relacion.status_code == 201, relacion.text
    id_rel = relacion.json()["data"]["id_relacion"]
    etiqueta = cliente.post(
        f"{BASE}/evidencias/{a}/etiquetas",
        json={"nombre": "referencia"}, headers=CAPTURISTA,
    )
    assert etiqueta.status_code == 201, etiqueta.text
    id_etq = etiqueta.json()["data"]["id_etiqueta"]
    return [
        ("POST", f"{BASE}/evidencias/{a}/relaciones",
         {"id_evidencia_destino": b, "tipo_relacion": "ASOCIADO_CON"}),
        ("PATCH", f"{BASE}/relaciones/{id_rel}/baja",
         {"motivo": "Corrección ficticia"}),
        ("POST", f"{BASE}/evidencias/{a}/etiquetas", {"nombre": "otra etiqueta"}),
        ("DELETE", f"{BASE}/evidencias/{a}/etiquetas/{id_etq}", None),
    ]


def _estado_mutaciones(sesion_bd):
    """Estado de relaciones, etiquetas asignadas y movimientos de custodia."""
    with sesion_bd() as db:
        relaciones_bd = sorted(
            (r.id_relacion, r.activo) for r in db.query(RelacionEvidencia).all()
        )
        etiquetas_bd = sorted(
            (e.id_evidencia, e.id_etiqueta)
            for e in db.query(EvidenciaEtiqueta).all()
        )
        movimientos = db.query(MovimientoCustodia).count()
        catalogo = db.query(Etiqueta).count()
        acciones_mutacion = ["RELACIONAR_EVIDENCIA", "QUITAR_RELACION", "ETIQUETAR_EVIDENCIA", "QUITAR_ETIQUETA_EVIDENCIA"]
        auditorias = db.query(BitacoraAuditoria).filter(BitacoraAuditoria.accion.in_(acciones_mutacion)).count()
    return relaciones_bd, etiquetas_bd, movimientos, catalogo, auditorias


def _comprobar_denegaciones(cliente, operaciones, headers, estado):
    for metodo, ruta, cuerpo in operaciones:
        opciones = {"headers": headers}
        if cuerpo is not None:
            opciones["json"] = cuerpo
        r = cliente.request(metodo, ruta, **opciones)
        assert r.status_code == estado, f"{metodo} {ruta}: {r.status_code} {r.text}"


def test_grafo_vacio_y_caso_inexistente(cliente):
    r = cliente.get(f"{BASE}/casos/1/grafo", headers=CAPTURISTA)
    assert r.status_code == 200, r.text
    assert r.json()["data"] == {"nodos": [], "aristas": []}
    r = cliente.get(f"{BASE}/casos/999999/grafo", headers=CAPTURISTA)
    assert r.status_code == 404, r.text


def test_investigador_contextual_lee_pero_no_muta(cliente, crear, sesion_bd):
    operaciones = _preparar_operaciones_protegidas(cliente, crear)
    # Fixture previsto: usuario 4, rol general CAPTURISTA y asignación
    # contextual INVESTIGADOR activa en el caso 1.
    investigador = {"X-Dev-User-Id": "4", "X-Dev-Rol": "CAPTURISTA"}
    antes = _estado_mutaciones(sesion_bd)
    r = cliente.get(f"{BASE}/casos/1/grafo", headers=investigador)
    assert r.status_code == 200, r.text
    assert len(r.json()["data"]["nodos"]) == 2
    assert len(r.json()["data"]["aristas"]) == 1
    _comprobar_denegaciones(cliente, operaciones, investigador, 403)
    assert _estado_mutaciones(sesion_bd) == antes


def test_consultor_con_asignacion_no_accede_a_relaciones(
    cliente, crear, sesion_bd
):
    operaciones = _preparar_operaciones_protegidas(cliente, crear)
    # El usuario 2 tiene asignación contextual CAPTURISTA activa en el
    # fixture; simular rol general CONSULTOR no debe conceder acceso.
    consultor = {"X-Dev-User-Id": "2", "X-Dev-Rol": "CONSULTOR"}
    antes = _estado_mutaciones(sesion_bd)
    lecturas = [
        ("GET", f"{BASE}/tipos-relacion", None),
        ("GET", f"{BASE}/casos/1/grafo", None),
    ]
    _comprobar_denegaciones(cliente, lecturas + operaciones, consultor, 403)
    assert _estado_mutaciones(sesion_bd) == antes


def test_credencial_delegada_eq9_no_accede_a_relaciones(
    cliente, crear, sesion_bd
):
    from app import auth_jwt

    operaciones = _preparar_operaciones_protegidas(cliente, crear)
    # Clave exclusivamente de desarrollo provista por la interfaz común.
    # Incluso un administrador queda limitado a listado/detalle delegado.
    delegado = {
        "X-Dev-User-Id": "1", "X-Dev-Rol": "ADMINISTRADOR",
        "X-API-Key": auth_jwt.DEV_SERVICE_API_KEY,
    }
    antes = _estado_mutaciones(sesion_bd)
    lecturas = [
        ("GET", f"{BASE}/tipos-relacion", None),
        ("GET", f"{BASE}/casos/1/grafo", None),
    ]
    _comprobar_denegaciones(cliente, lecturas + operaciones, delegado, 403)
    assert _estado_mutaciones(sesion_bd) == antes


@pytest.mark.parametrize("estatus", ["EN PAUSA", "CERRADO"])
@pytest.mark.parametrize("headers", [
    CAPTURISTA,
    {"X-Dev-User-Id": "1", "X-Dev-Rol": "ADMINISTRADOR"},
], ids=["capturista", "administrador"])
def test_caso_bloqueado_permite_grafo_pero_no_mutaciones(
    cliente, crear, sesion_bd, estatus, headers
):
    from app.models import Caso

    operaciones = _preparar_operaciones_protegidas(cliente, crear)
    # Preparar recursos mientras el expediente admite escritura y después
    # simular el cambio de estatus en la BD desechable del fixture.
    with sesion_bd() as db:
        caso = db.get(Caso, 1)
        assert caso is not None
        caso.estatus = estatus
        db.commit()
    antes = _estado_mutaciones(sesion_bd)
    r = cliente.get(f"{BASE}/casos/1/grafo", headers=headers)
    assert r.status_code == 200, r.text
    assert len(r.json()["data"]["aristas"]) == 1
    _comprobar_denegaciones(cliente, operaciones, headers, 409)
    assert _estado_mutaciones(sesion_bd) == antes



def test_relaciones_distinto_tipo_y_direccion_en_grafo(cliente, crear):
    a, b = crear(), crear("IP", {"direccion_ip": "192.0.2.8"})
    assert relacionar(cliente, a, b, "ASOCIADO_CON").status_code == 201
    assert relacionar(cliente, b, a, "PERTENECE_A").status_code == 201
    respuesta = cliente.get(f"{BASE}/casos/1/grafo", headers=CAPTURISTA)
    assert respuesta.status_code == 200, respuesta.text
    aristas = respuesta.json()["data"]["aristas"]
    assert {(r["origen"], r["destino"], r["tipo_relacion"]) for r in aristas} == {
        (a, b, "ASOCIADO_CON"), (b, a, "PERTENECE_A")
    }


def test_auxiliares_conservan_version_y_orden_custodia(cliente, crear, sesion_bd):
    a, b = crear(), crear("IP", {"direccion_ip": "192.0.2.9"})
    with sesion_bd() as db:
        versiones = {eid: db.get(Evidencia, eid).version for eid in (a, b)}
    respuesta = relacionar(cliente, a, b)
    assert respuesta.status_code == 201, respuesta.text
    id_rel = respuesta.json()["data"]["id_relacion"]
    etiqueta = cliente.post(
        f"{BASE}/evidencias/{a}/etiquetas",
        json={"nombre": "regresion"}, headers=CAPTURISTA,
    )
    assert etiqueta.status_code == 201, etiqueta.text
    id_etq = etiqueta.json()["data"]["id_etiqueta"]
    assert cliente.delete(
        f"{BASE}/evidencias/{a}/etiquetas/{id_etq}", headers=CAPTURISTA,
    ).status_code == 200
    assert cliente.patch(
        f"{BASE}/relaciones/{id_rel}/baja",
        json={"motivo": "Corrección de prueba"}, headers=CAPTURISTA,
    ).status_code == 200
    with sesion_bd() as db:
        for eid, version in versiones.items():
            assert db.get(Evidencia, eid).version == version
            movimientos = db.query(MovimientoCustodia).filter_by(
                id_evidencia=eid
            ).order_by(MovimientoCustodia.id_movimiento).all()
            assert all(m.version == version for m in movimientos)
    for eid in (a, b):
        respuesta = cliente.get(
            f"{BASE}/evidencias/{eid}/custodia", headers=CAPTURISTA,
        )
        assert respuesta.status_code == 200, respuesta.text
        ids = [m["id_movimiento"] for m in respuesta.json()["data"]]
        assert ids == sorted(ids)
        assert len(ids) == len(set(ids))


def test_rollback_baja_relacion_segundo_extremo(cliente, crear, sesion_bd, monkeypatch):
    a, b = crear(), crear("IP", {"direccion_ip": "192.0.2.10"})
    respuesta = relacionar(cliente, a, b)
    assert respuesta.status_code == 201, respuesta.text
    id_rel = respuesta.json()["data"]["id_relacion"]
    antes = _estado_mutaciones(sesion_bd)
    original = relaciones.registrar_movimiento

    def falla_segundo(db, evidencia, *args, **kwargs):
        if evidencia.id_evidencia == b:
            raise RuntimeError("fallo baja simulado")
        return original(db, evidencia, *args, **kwargs)

    monkeypatch.setattr(relaciones, "registrar_movimiento", falla_segundo)
    with pytest.raises(RuntimeError, match="fallo baja simulado"):
        cliente.patch(
            f"{BASE}/relaciones/{id_rel}/baja",
            json={"motivo": "Corrección de prueba"}, headers=CAPTURISTA,
        )
    assert _estado_mutaciones(sesion_bd) == antes
    with sesion_bd() as db:
        assert db.get(RelacionEvidencia, id_rel).activo is True
        assert db.query(BitacoraAuditoria).filter_by(
            accion="QUITAR_RELACION"
        ).count() == 0


def test_baja_relacion_ambos_extremos_inactivos(cliente, crear, sesion_bd):
    a = crear(referencia_plantilla={"origen": "CATALOGO_LOCAL"})
    b = crear("IP", {"direccion_ip": "192.0.2.11"},
              referencia_plantilla={"origen": "CATALOGO_LOCAL"})
    alta = relacionar(cliente, a, b)
    assert alta.status_code == 201, alta.text
    id_rel = alta.json()["data"]["id_relacion"]
    for eid in (a, b):
        r = cliente.patch(f"{BASE}/evidencias/{eid}/baja",
                          json={"motivo": "Baja ficticia para prueba"}, headers=CAPTURISTA)
        assert r.status_code == 200, r.text
    with sesion_bd() as db:
        versiones = {eid: db.get(Evidencia, eid).version for eid in (a, b)}
    r = cliente.patch(f"{BASE}/relaciones/{id_rel}/baja",
                      json={"motivo": "Retirar vínculo histórico"}, headers=CAPTURISTA)
    assert r.status_code == 200, r.text
    with sesion_bd() as db:
        assert db.get(RelacionEvidencia, id_rel).activo is False
        for eid in (a, b):
            assert db.get(Evidencia, eid).activo is False
            assert db.get(Evidencia, eid).version == versiones[eid]
            m = db.query(MovimientoCustodia).filter_by(
                id_evidencia=eid, accion="BAJA_RELACION").one()
            assert m.version == versiones[eid]


def test_ip_propagada_a_custodia_y_bitacora(cliente, crear, monkeypatch):
    # TestClient puede usar "testclient" como host, no una IP real.
    # Comprobar la propagación exacta a la interfaz compartida, sin falsificar
    # cabeceras de proxy ni afirmar que se verificó la persistencia INET.
    a, b = crear(), crear("IP", {"direccion_ip": "192.0.2.12"})
    from fastapi import Request
    from starlette.datastructures import Address
    monkeypatch.setattr(Request, "client", property(lambda self: Address("192.0.2.44", 12345)))
    ips = []
    original_mov = relaciones.registrar_movimiento
    original_bit = relaciones.registrar_bitacora

    def movimiento(*args, **kwargs):
        ips.append(kwargs.get("ip"))
        return original_mov(*args, **kwargs)

    def bitacora(*args, **kwargs):
        ips.append(kwargs.get("ip"))
        return original_bit(*args, **kwargs)

    monkeypatch.setattr(relaciones, "registrar_movimiento", movimiento)
    monkeypatch.setattr(relaciones, "registrar_bitacora", bitacora)
    r = relacionar(cliente, a, b)
    assert r.status_code == 201, r.text
    id_rel = r.json()["data"]["id_relacion"]
    r = cliente.patch(f"{BASE}/relaciones/{id_rel}/baja",
                      json={"motivo": "Prueba de auditoría"}, headers=CAPTURISTA)
    assert r.status_code == 200, r.text
    r = cliente.post(f"{BASE}/evidencias/{a}/etiquetas",
                     json={"nombre": "trazabilidad"}, headers=CAPTURISTA)
    assert r.status_code == 201, r.text
    id_etq = r.json()["data"]["id_etiqueta"]
    assert cliente.delete(f"{BASE}/evidencias/{a}/etiquetas/{id_etq}",
                          headers=CAPTURISTA).status_code == 200
    assert cliente.get(f"{BASE}/casos/1/grafo", headers=CAPTURISTA).status_code == 200
    assert ips == ["192.0.2.44"] * 7


@pytest.fixture()
def entorno_pg_t24(bd_concurrencia, monkeypatch):
    """Adaptador HTTP sobre el motor independiente del fixture común."""
    import os
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import sessionmaker
    from app import auth_jwt
    from app.database import get_db
    from app.main import app
    from capturista.conftest import datos_evidencia

    Sesion = sessionmaker(bind=bd_concurrencia, autoflush=False)
    monkeypatch.setattr(auth_jwt, "JWT_SECRET", os.environ["JWT_SECRETO"])
    monkeypatch.setattr(auth_jwt, "JWT_AUTH_ENABLED", False)

    def _get_db():
        with Sesion() as db:
            yield db

    with monkeypatch.context() as m:
        m.setitem(app.dependency_overrides, get_db, _get_db)
        with TestClient(app) as cliente:
            def crear(clave="CORREO", atributos=None, caso=1, **extra):
                r = cliente.post(f"{BASE}/casos/{caso}/evidencias",
                                 json=datos_evidencia(clave, atributos, **extra),
                                 headers=CAPTURISTA)
                assert r.status_code == 201, r.text
                return r.json()["data"]["id_evidencia"]
            yield cliente, crear, Sesion


def _dos_solicitudes(operacion):
    barrera = Barrier(2, timeout=10)

    def ejecutar(i):
        barrera.wait()
        return operacion(i)

    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(ejecutar, range(2)))


def test_pg_relacion_concurrente_inversa(entorno_pg_t24):
    cliente, crear, sesion_bd = entorno_pg_t24
    a, b = crear(), crear("IP", {"direccion_ip": "192.0.2.13"})
    respuestas = _dos_solicitudes(
        lambda i: relacionar(cliente, a, b) if i == 0 else relacionar(cliente, b, a)
    )
    assert sorted(r.status_code for r in respuestas) == [201, 409]
    with sesion_bd() as db:
        assert db.query(RelacionEvidencia).filter_by(activo=True).count() == 1
        assert db.query(MovimientoCustodia).filter_by(accion="RELACION").count() == 2
        assert db.query(BitacoraAuditoria).filter_by(accion="RELACIONAR_EVIDENCIA").count() == 2


def test_pg_etiqueta_concurrente_misma_evidencia(entorno_pg_t24):
    cliente, crear, sesion_bd = entorno_pg_t24
    a = crear()
    respuestas = _dos_solicitudes(lambda i: cliente.post(
        f"{BASE}/evidencias/{a}/etiquetas",
        json={"nombre": "concurrente"}, headers=CAPTURISTA,
    ))
    assert sorted(r.status_code for r in respuestas) == [201, 409]
    with sesion_bd() as db:
        assert db.query(Etiqueta).filter_by(nombre="concurrente").count() == 1
        assert db.query(EvidenciaEtiqueta).filter_by(id_evidencia=a).count() == 1
        assert db.query(MovimientoCustodia).filter_by(accion="ETIQUETA").count() == 1
        assert db.query(BitacoraAuditoria).filter_by(accion="ETIQUETAR_EVIDENCIA").count() == 1


# T24 v0.5: intercalaciones controladas. Solo PostgreSQL aislado.
# El actor externo modifica filas de prueba directamente; no simula la API E3
# ni acredita la auditoría de E3. NOWAIT verifica el conflicto real de locks.
def _fila_concurrente(db, objetivo, eid):
    from app.models import Caso, AsignacionCaso

    if objetivo == "caso":
        return db.query(Caso).filter_by(id_caso=1)
    if objetivo == "asignacion":
        return db.query(AsignacionCaso).filter_by(
            id_caso=1, id_usuario=2, rol_en_caso="CAPTURISTA", activo=True)
    from sqlalchemy.orm import lazyload

    return db.query(Evidencia).options(lazyload("*")).filter_by(id_evidencia=eid)


def _cambio_externo(sesion_bd, objetivo, eid):
    with sesion_bd() as db:
        fila = _fila_concurrente(db, objetivo, eid).with_for_update(nowait=True).one()
        if objetivo == "caso":
            fila.estatus = "CERRADO"
        elif objetivo == "asignacion":
            fila.activo = False
        else:
            fila.activo = False
            fila.version += 1
        db.commit()


@pytest.mark.parametrize("objetivo", ["caso", "asignacion", "evidencia"])
def test_pg_relacion_protege_filas_hasta_commit(entorno_pg_t24, monkeypatch, objetivo):
    from sqlalchemy.exc import DBAPIError

    cliente, crear, sesion_bd = entorno_pg_t24
    a = crear(referencia_plantilla={"origen": "CATALOGO_LOCAL"})
    b = crear("IP", {"direccion_ip": "192.0.2.21"},
              referencia_plantilla={"origen": "CATALOGO_LOCAL"})
    listo, continuar = Event(), Event()
    original = relaciones.registrar_movimiento

    def pausar(db, evidencia, *args, **kwargs):
        if not listo.is_set():
            listo.set()
            if not continuar.wait(10):
                raise RuntimeError("Tiempo agotado en barrera de custodia T24")
        return original(db, evidencia, *args, **kwargs)

    monkeypatch.setattr(relaciones, "registrar_movimiento", pausar)
    with ThreadPoolExecutor(max_workers=1) as pool:
        futuro = pool.submit(relacionar, cliente, a, b)
        try:
            assert listo.wait(10), "La mutación no alcanzó custodia"
            with sesion_bd() as db:
                try:
                    with pytest.raises(DBAPIError) as error:
                        _fila_concurrente(db, objetivo, b).with_for_update(nowait=True).one()
                    orig = error.value.orig
                    assert (getattr(orig, "sqlstate", None) or getattr(orig, "pgcode", None)) == "55P03"
                finally:
                    db.rollback()
        finally:
            continuar.set()
        respuesta = futuro.result(timeout=15)
    assert respuesta.status_code == 201, respuesta.text
    _cambio_externo(sesion_bd, objetivo, b)
    # Tras liberar locks, el actor externo modifica y la siguiente alta se deniega.
    esperado = 403 if objetivo == "asignacion" else 409
    antes = _estado_mutaciones(sesion_bd)
    assert relacionar(cliente, a, b, "ASOCIADO_CON").status_code == esperado
    assert _estado_mutaciones(sesion_bd) == antes
    with sesion_bd() as db:
        assert db.query(RelacionEvidencia).filter_by(activo=True).count() == 1
        assert db.query(MovimientoCustodia).filter_by(accion="RELACION").count() == 2


@pytest.mark.parametrize("objetivo", ["caso", "asignacion", "evidencia"])
def test_pg_cambio_externo_precede_validacion(entorno_pg_t24, monkeypatch, objetivo):
    cliente, crear, sesion_bd = entorno_pg_t24
    a = crear(referencia_plantilla={"origen": "CATALOGO_LOCAL"})
    b = crear("IP", {"direccion_ip": "192.0.2.22"},
              referencia_plantilla={"origen": "CATALOGO_LOCAL"})
    antes = _estado_mutaciones(sesion_bd)
    listo, continuar = Event(), Event()
    nombre = "_bloquear_evidencias" if objetivo == "evidencia" else "verificar_escritura"
    original = getattr(relaciones, nombre)

    def pausar(*args, **kwargs):
        if not listo.is_set():
            listo.set()
            if not continuar.wait(10):
                raise RuntimeError("Tiempo agotado en barrera de autorización T24")
        return original(*args, **kwargs)

    monkeypatch.setattr(relaciones, nombre, pausar)
    with ThreadPoolExecutor(max_workers=1) as pool:
        futuro = pool.submit(relacionar, cliente, a, b)
        try:
            assert listo.wait(10), "La mutación no alcanzó la barrera"
            _cambio_externo(sesion_bd, objetivo, b)
        finally:
            continuar.set()
        respuesta = futuro.result(timeout=15)
    assert respuesta.status_code == (403 if objetivo == "asignacion" else 409), respuesta.text
    assert _estado_mutaciones(sesion_bd) == antes


def test_grafo_conserva_aislados_y_excluye_aristas_historicas(cliente, crear):
    local = {"origen": "CATALOGO_LOCAL"}
    a = crear(referencia_plantilla=local)
    b = crear("IP", {"direccion_ip": "192.0.2.31"}, referencia_plantilla=local)
    c = crear("PERSONA", {"nombre_completo": "Persona ficticia aislada"},
              referencia_plantilla=local)
    otro = crear(caso=2, referencia_plantilla=local)
    r = relacionar(cliente, a, b)
    assert r.status_code == 201, r.text
    id_rel = r.json()["data"]["id_relacion"]
    r = cliente.get(f"{BASE}/casos/1/grafo", headers=CAPTURISTA)
    assert r.status_code == 200, r.text
    datos = r.json()["data"]
    assert [n["id"] for n in datos["nodos"]] == sorted([a, b, c])
    assert otro not in [n["id"] for n in datos["nodos"]]
    assert datos["aristas"] == [{"id": id_rel, "origen": a, "destino": b,
                                 "tipo_relacion": "USA_CORREO"}]
    r = cliente.patch(f"{BASE}/evidencias/{b}/baja",
                      json={"motivo": "Baja ficticia para prueba"}, headers=CAPTURISTA)
    assert r.status_code == 200, r.text
    r = cliente.get(f"{BASE}/casos/1/grafo", headers=CAPTURISTA)
    assert r.status_code == 200, r.text
    assert [n["id"] for n in r.json()["data"]["nodos"]] == sorted([a, c])
    assert r.json()["data"]["aristas"] == []


@pytest.mark.parametrize("clave", ["", "clave-ficticia-eq9-pruebas"])
def test_sin_jwt_precede_restriccion_delegada(cliente, jwt_obligatorio, clave):
    for ruta in ("/tipos-relacion", "/casos/1/grafo"):
        r = cliente.get(BASE + ruta, headers={"X-API-Key": clave})
        assert r.status_code == 401, r.text


@pytest.mark.parametrize("operacion", ["relacion", "etiqueta"])
def test_rollback_si_falla_construccion_respuesta(cliente, crear, sesion_bd, monkeypatch, operacion):
    a, b = crear(), crear("IP", {"direccion_ip": "192.0.2.45"})
    antes = _estado_mutaciones(sesion_bd)

    def falla(*args, **kwargs):
        raise RuntimeError("fallo simulado de respuesta T24")

    # El fallo ocurre después de preparar la mutación y antes del commit.
    with monkeypatch.context() as m:
        m.setattr(relaciones, "relacion_a_dict" if operacion == "relacion" else "ok", falla)
        with pytest.raises(RuntimeError, match="fallo simulado de respuesta T24"):
            if operacion == "relacion":
                relacionar(cliente, a, b)
            else:
                cliente.post(f"{BASE}/evidencias/{a}/etiquetas",
                             json={"nombre": "rollback-respuesta"}, headers=CAPTURISTA)
    assert _estado_mutaciones(sesion_bd) == antes
    # Una repetición legítima debe poder completarse, no encontrar un duplicado.
    if operacion == "relacion":
        r = relacionar(cliente, a, b)
    else:
        r = cliente.post(f"{BASE}/evidencias/{a}/etiquetas",
                         json={"nombre": "rollback-respuesta"}, headers=CAPTURISTA)
    assert r.status_code == 201, r.text
