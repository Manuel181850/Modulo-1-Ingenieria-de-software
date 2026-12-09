"""Pruebas de la capa de compatibilidad: PostgreSQL aislado, no udint_demo."""
import json

import pytest
from sqlalchemy import text

from app import auth_jwt
from app.services.plantillas_compat_demo import SLUGS, inicializar
from capturista.conftest import CAPTURISTA, CONSULTOR


@pytest.fixture
def definiciones(tmp_path, sesion_bd):
    with sesion_bd() as db:
        if db.get_bind().dialect.name != "postgresql":
            pytest.skip("Requiere tablas E5 de PostgreSQL")
    for i, slug in enumerate(sorted(SLUGS), 1):
        (tmp_path / f"0{i}_{slug}.json").write_text(json.dumps({
            "id": slug, "tipo_entidad": slug, "version": 1,
            "nombre": slug, "activa": True,
            "campos": [{"nombre": "dato", "tipo_dato": "texto"}],
        }), encoding="utf-8")
    return tmp_path


def test_inicializacion_idempotente(sesion_bd, definiciones):
    with sesion_bd() as db:
        assert len(inicializar(db, definiciones)) == 7
        assert inicializar(db, definiciones) == []
        db.commit()


def test_conflicto_no_sobrescribe(sesion_bd, definiciones):
    with sesion_bd() as db:
        inicializar(db, definiciones)
        db.commit()
        ruta = next(definiciones.glob("*_correo.json"))
        datos = json.loads(ruta.read_text())
        datos["nombre"] = "Alterado"
        ruta.write_text(json.dumps(datos))
        with pytest.raises(ValueError, match="conflicto"):
            inicializar(db, definiciones)
        db.rollback()
        original = db.execute(text("""
            SELECT v.esquema_json FROM plantilla_version v JOIN plantilla p
            ON p.id_plantilla = v.id_plantilla WHERE p.slug = 'correo'
        """)).scalar_one()
        assert original["nombre"] == "correo"


def test_listado_detalle_historia(cliente, sesion_bd, definiciones, monkeypatch):
    with sesion_bd() as db:
        inicializar(db, definiciones)
        db.commit()
    base = "/api/v1/plantillas"
    r = cliente.get(base, headers=CAPTURISTA)
    assert r.status_code == 200
    assert r.json()["total"] == 7
    assert cliente.get(base, params={"tipo_entidad": "correo"}, headers=CAPTURISTA).json()["total"] == 1
    actual = cliente.get(base + "/correo", headers=CAPTURISTA)
    historica = cliente.get(base + "/correo/versiones/1", headers=CAPTURISTA)
    assert actual.status_code == historica.status_code == 200
    assert actual.json() == historica.json()
    assert cliente.get(base + "/correo/versiones/2", headers=CAPTURISTA).status_code == 404
    assert cliente.get(base, headers=CONSULTOR).status_code == 403
    with monkeypatch.context() as m:
        m.setattr(auth_jwt, "JWT_AUTH_ENABLED", True)
        assert cliente.get(base).status_code == 401


def test_version_vigente_vacia_no_sustituye_historia(cliente, sesion_bd, definiciones):
    with sesion_bd() as db:
        inicializar(db, definiciones)
        db.execute(text("""
            INSERT INTO plantilla_version (id_plantilla, numero_version)
            SELECT id_plantilla, 2 FROM plantilla WHERE slug = 'correo'
        """))
        db.commit()
    base = "/api/v1/plantillas"
    assert cliente.get(base + "/correo", headers=CAPTURISTA).status_code == 404
    assert cliente.get(base + "/correo/versiones/1", headers=CAPTURISTA).status_code == 200
    assert cliente.get(base, headers=CAPTURISTA).json()["total"] == 6


def test_verificacion_no_modifica_definiciones(sesion_bd, definiciones):
    with sesion_bd() as db:
        pendientes = inicializar(
            db, definiciones, aplicar=False
        )

        assert set(pendientes) == SLUGS

        db.commit()

        vacias = db.execute(text("""
            SELECT COUNT(*)
            FROM plantilla_version
            WHERE numero_version = 1
              AND esquema_json = '{}'::jsonb
        """)).scalar_one()

        assert vacias == 7

        assert len(inicializar(db, definiciones)) == 7
        db.commit()

        assert inicializar(
            db, definiciones, aplicar=False
        ) == []
