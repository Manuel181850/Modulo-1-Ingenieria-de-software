from datetime import datetime, timedelta, timezone
import uuid
import jwt
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import auth_jwt
from app.database import Base, get_db
from app.main import app
from app.models import BitacoraAuditoria, HerramientaOsint, MaterialReferencia  # noqa: F401


@compiles(INET, "sqlite")
def _inet_en_sqlite(element, compiler, **kw):
    return "VARCHAR(45)"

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


def _crear_token(
    rol: str = "ADMINISTRADOR",
    id_usuario: int = 1,
    usuario: str = "tester_eq06",
    secret: str = "udint_mock_dev_secret_no_prod",
) -> str:
    payload = {
        "id_usuario": id_usuario,
        "usuario": usuario,
        "rol": rol,
        "jti": str(uuid.uuid4()),
        "exp": datetime.now(timezone.utc) + timedelta(hours=1),
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def _headers_auth(rol: str = "ADMINISTRADOR", id_usuario: int = 1) -> dict[str, str]:
    token = _crear_token(rol=rol, id_usuario=id_usuario)
    return {"Authorization": f"Bearer {token}"}


def test_catalogo_carga_csv_y_filtros():
    headers = _headers_auth(rol="CONSULTOR", id_usuario=2)
    resp = client.get("/api/v1/herramientas", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert body["data"]["total"] >= 40

    resp_cat = client.get("/api/v1/herramientas", params={"categoria": "IP"}, headers=headers)
    assert resp_cat.status_code == 200
    assert resp_cat.json()["data"]["total"] >= 1

    resp_q = client.get("/api/v1/herramientas", params={"q": "Sherlock"}, headers=headers)
    assert resp_q.status_code == 200
    assert any(h["nombre"] == "Sherlock" for h in resp_q.json()["data"]["data"])


def test_ficha_alta_edicion_baja_y_recomendaciones():
    admin_headers = _headers_auth(rol="ADMINISTRADOR", id_usuario=1)
    nueva = {
        "nombre": "TestOsintRadar",
        "descripcion": "Herramienta de prueba para consulta de dominios en entorno local.",
        "categoria": "Dominios",
        "url": "https://example.com/osint-radar",
        "tipo_dato_entrada": "Dominio",
        "modelo_costo": "Gratuita",
        "notas_uso_etico_legal": "Uso exclusivo con autorización formal y datos ficticios.",
    }
    r_alta = client.post("/api/v1/herramientas", json=nueva, headers=admin_headers)
    assert r_alta.status_code == 201
    creada = r_alta.json()["data"]
    hid = creada["id_herramienta"]

    r_ficha = client.get(f"/api/v1/herramientas/{hid}", headers=admin_headers)
    assert r_ficha.status_code == 200
    assert r_ficha.json()["data"]["nombre"] == "TestOsintRadar"

    r_edit = client.put(
        f"/api/v1/herramientas/{hid}",
        json={"modelo_costo": "Freemium"},
        headers=admin_headers,
    )
    assert r_edit.status_code == 200
    assert r_edit.json()["data"]["modelo_costo"] == "Freemium"

    r_rec = client.get(
        "/api/v1/herramientas/recomendaciones",
        params={"tipo_entidad": "dominio"},
        headers=admin_headers,
    )
    assert r_rec.status_code == 200
    assert r_rec.json()["data"]["total"] >= 1

    r_del = client.delete(f"/api/v1/herramientas/{hid}", headers=admin_headers)
    assert r_del.status_code == 200
    assert r_del.json()["data"]["activa"] is False


def test_materiales_referencia():
    headers = _headers_auth(rol="CAPTURISTA", id_usuario=1)
    payload = {
        "titulo": "Guía base de investigación OSINT",
        "tipo_material": "GUIA",
        "descripcion": "Lineamientos metodológicos y éticos para analistas UDINT.",
        "url_o_ruta": "https://example.com/guia-osint",
        "categoria_relacionada": "Personas",
    }
    r = client.post("/api/v1/herramientas/materiales", json=payload, headers=headers)
    assert r.status_code == 201
    assert r.json()["ok"] is True

    r_list = client.get("/api/v1/herramientas/materiales", headers=headers)
    assert r_list.status_code == 200
    assert len(r_list.json()["data"]) >= 1


def test_jwt_estricto_401_y_403(monkeypatch):
    monkeypatch.setattr(auth_jwt, "JWT_AUTH_ENABLED", True)
    monkeypatch.setattr(auth_jwt, "JWT_SECRET", "udint_mock_dev_secret_no_prod")

    r_sin_token = client.get("/api/v1/herramientas")
    assert r_sin_token.status_code == 401

    consultor_headers = _headers_auth(rol="CONSULTOR", id_usuario=3)
    r_no_admin = client.post(
        "/api/v1/herramientas",
        json={
            "nombre": "HerramientaBloqueada",
            "descripcion": "Intento de alta sin permiso de administrador.",
            "categoria": "Dominios",
            "url": "https://example.com/bloqueada",
            "tipo_dato_entrada": "Dominio",
            "modelo_costo": "Gratuita",
            "notas_uso_etico_legal": "Prueba de control de acceso por rol.",
        },
        headers=consultor_headers,
    )
    assert r_no_admin.status_code == 403