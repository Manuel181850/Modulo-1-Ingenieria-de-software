"""H24-06.2: visibilidad del catálogo de etiquetas (GET /etiquetas).

ADMINISTRADOR ve el catálogo global. Los demás solo ven etiquetas asociadas
a evidencias activas de casos con asignación activa. Nunca se exponen
asociaciones, conteos ni casos.
"""

from capturista.conftest import (
    ADMIN,
    CAPTURISTA,
    INVESTIGADOR,
    OTRO_CAPTURISTA,
    datos_evidencia,
)

BASE = "/api/v1/capturista"
SIN_CASOS = {"X-Dev-User-Id": "7", "X-Dev-Rol": "CAPTURISTA"}


def _evidencia(cliente, caso, sesion):
    r = cliente.post(
        f"{BASE}/casos/{caso}/evidencias", json=datos_evidencia(), headers=sesion
    )
    assert r.status_code == 201, r.text
    return r.json()["data"]["id_evidencia"]


def _etiquetar(cliente, id_evidencia, nombre, sesion):
    r = cliente.post(
        f"{BASE}/evidencias/{id_evidencia}/etiquetas",
        json={"nombre": nombre},
        headers=sesion,
    )
    assert r.status_code == 201, r.text


def _nombres(cliente, sesion):
    r = cliente.get(f"{BASE}/etiquetas", headers=sesion)
    assert r.status_code == 200, r.text
    return [e["nombre"] for e in r.json()["data"]]


def _escenario(cliente):
    """Capturista 2 etiqueta en el caso 1 y capturista 3 en el caso 3."""
    propia = _evidencia(cliente, 1, CAPTURISTA)
    ajena = _evidencia(cliente, 3, OTRO_CAPTURISTA)
    _etiquetar(cliente, propia, "boletos-falsos", CAPTURISTA)
    _etiquetar(cliente, ajena, "cuenta-mula", OTRO_CAPTURISTA)
    return propia, ajena


def test_cada_capturista_solo_ve_etiquetas_de_sus_casos(cliente):
    _escenario(cliente)
    assert _nombres(cliente, CAPTURISTA) == ["boletos-falsos"]
    assert _nombres(cliente, OTRO_CAPTURISTA) == ["cuenta-mula"]


def test_administrador_ve_el_catalogo_global(cliente):
    _escenario(cliente)
    assert _nombres(cliente, ADMIN) == ["boletos-falsos", "cuenta-mula"]


def test_usuario_sin_casos_recibe_lista_vacia(cliente):
    _escenario(cliente)
    assert _nombres(cliente, SIN_CASOS) == []


def test_al_revocar_la_asignacion_deja_de_ver_las_etiquetas(cliente, sesion_bd):
    from app.models import AsignacionCaso

    _escenario(cliente)
    with sesion_bd() as db:
        db.query(AsignacionCaso).filter(
            AsignacionCaso.id_caso == 3, AsignacionCaso.id_usuario == 3
        ).update({"activo": False})
        db.commit()
    assert _nombres(cliente, OTRO_CAPTURISTA) == []


def test_investigador_contextual_ve_las_etiquetas_de_su_caso(cliente):
    _escenario(cliente)
    assert _nombres(cliente, INVESTIGADOR) == ["boletos-falsos"]


def test_evidencia_dada_de_baja_ya_no_hace_visible_su_etiqueta(cliente):
    propia, _ = _escenario(cliente)
    r = cliente.patch(
        f"{BASE}/evidencias/{propia}/baja",
        json={"motivo": "Registro duplicado de prueba"},
        headers=CAPTURISTA,
    )
    assert r.status_code == 200, r.text
    assert _nombres(cliente, CAPTURISTA) == []


def test_etiqueta_compartida_no_revela_asociaciones_ajenas(cliente):
    propia, ajena = _escenario(cliente)
    _etiquetar(cliente, ajena, "compartida", OTRO_CAPTURISTA)
    _etiquetar(cliente, propia, "compartida", CAPTURISTA)
    r = cliente.get(f"{BASE}/etiquetas", headers=CAPTURISTA).json()["data"]
    assert [e["nombre"] for e in r] == ["boletos-falsos", "compartida"]
    assert all(set(e) == {"id_etiqueta", "nombre", "color"} for e in r)
