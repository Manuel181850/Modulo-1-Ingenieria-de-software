from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import BitacoraAuditoria, HerramientaOsint, MaterialReferencia  # noqa: F401

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


def test_catalogo_carga_csv_y_filtros():
    resp = client.get("/api/v1/herramientas")
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert body["data"]["total"] >= 40

    resp_cat = client.get("/api/v1/herramientas", params={"categoria": "IP"})
    assert resp_cat.status_code == 200
    assert resp_cat.json()["data"]["total"] >= 1

    resp_q = client.get("/api/v1/herramientas", params={"q": "Sherlock"})
    assert resp_q.status_code == 200
    assert any(h["nombre"] == "Sherlock" for h in resp_q.json()["data"]["data"])


def test_ficha_alta_edicion_baja_y_recomendaciones():
    nueva = {
        "nombre": "TestOsintRadar",
        "descripcion": "Herramienta de prueba para consulta de dominios en entorno local.",
        "categoria": "Dominios",
        "url": "https://example.com/osint-radar",
        "tipo_dato_entrada": "Dominio",
        "modelo_costo": "Gratuita",
        "notas_uso_etico_legal": "Uso exclusivo con autorización formal y datos ficticios.",
    }
    r_alta = client.post("/api/v1/herramientas", json=nueva)
    assert r_alta.status_code == 201
    creada = r_alta.json()["data"]
    hid = creada["id_herramienta"]

    r_ficha = client.get(f"/api/v1/herramientas/{hid}")
    assert r_ficha.status_code == 200
    assert r_ficha.json()["data"]["nombre"] == "TestOsintRadar"

    r_edit = client.put(
        f"/api/v1/herramientas/{hid}",
        json={"modelo_costo": "Freemium"},
    )
    assert r_edit.status_code == 200
    assert r_edit.json()["data"]["modelo_costo"] == "Freemium"

    r_rec = client.get(
        "/api/v1/herramientas/recomendaciones", params={"tipo_entidad": "dominio"}
    )
    assert r_rec.status_code == 200
    assert r_rec.json()["data"]["total"] >= 1

    r_del = client.delete(f"/api/v1/herramientas/{hid}")
    assert r_del.status_code == 200
    assert r_del.json()["data"]["activa"] is False


def test_materiales_referencia():
    payload = {
        "titulo": "Guía base de investigación OSINT",
        "tipo_material": "GUIA",
        "descripcion": "Lineamientos metodológicos y éticos para analistas UDINT.",
        "url_o_ruta": "https://example.com/guia-osint",
        "categoria_relacionada": "Personas",
    }
    r = client.post("/api/v1/herramientas/materiales", json=payload)
    assert r.status_code == 201
    assert r.json()["ok"] is True

    r_list = client.get("/api/v1/herramientas/materiales")
    assert r_list.status_code == 200
    assert len(r_list.json()["data"]) >= 1