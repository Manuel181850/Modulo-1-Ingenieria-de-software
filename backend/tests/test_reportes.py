import pytest
import os
from datetime import datetime, timezone

import jwt
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth_jwt import JWT_ALGORITHM, JWT_SECRET
from app.database import Base, get_db
from app.main import app
from app.models import AsignacionCaso, BitacoraAuditoria, Caso, HerramientaOsint
from app.services.exportacion import HistorialReporteGenerado


@compiles(JSONB, "sqlite")
def _compilar_jsonb_sqlite(element, compiler, **kw):
    return "TEXT"


@compiles(INET, "sqlite")
def _compilar_inet_sqlite(element, compiler, **kw):
    return "VARCHAR(45)"

TEST_DATABASE_URL = os.getenv("DATABASE_URL", "sqlite://")

if TEST_DATABASE_URL.startswith("sqlite"):
    engine = create_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
else:
    engine = create_engine(TEST_DATABASE_URL)

TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base.metadata.create_all(bind=engine)

def override_get_db():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    if db.query(Caso).count() == 0:
        try:
            db.execute(
                text(
                    "INSERT INTO usuarios (id_usuario) VALUES (1), (2) ON CONFLICT (id_usuario) DO NOTHING"
                )
            )
            db.flush()
        except Exception:
            db.rollback()

        caso = Caso(
            numero_caso="UDINT-2026-0001",
            titulo="Fraude en dominio institucional",
            descripcion="Analisis de infraestructura sospechosa",
            entidad_afectada="Institucion",
            categoria_delito="Phishing",
            prioridad="ALTA",
            estatus="EN INVESTIGACION",
            id_usuario_creador=1,
        )
        db.add(caso)
        db.flush()
        db.add(
            AsignacionCaso(
                id_caso=caso.id_caso,
                id_usuario=1,
                rol_en_caso="CAPTURISTA",
                id_usuario_asigno=1,
                activo=True,
            )
        )
        db.add(
            BitacoraAuditoria(
                id_usuario=1,
                tipo_evento="LOGIN",
                tabla_afectada="usuarios",
                id_registro=1,
                direccion_ip="192.168.1.10",
                descripcion="Inicio de sesion exitoso",
            )
        )
        db.commit()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


def _crear_token(rol: str, sub: str = "1") -> str:
    payload = {
        "sub": sub,
        "rol": rol,
        "exp": int(datetime.now(timezone.utc).timestamp()) + 3600,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


@pytest.fixture(autouse=True)
def _aislar_override_db_reportes():
    prev = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_get_db
    try:
        yield
    finally:
        if prev is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = prev

def test_obtener_dashboard():
    resp = client.get("/api/v1/reportes/dashboard")
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert body["data"]["casos"]["total"] >= 1


def test_listar_casos_con_filtro_prioridad():
    resp = client.get("/api/v1/reportes/casos?prioridad=ALTA")
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert all(c["prioridad"] == "ALTA" for c in body["data"])


def test_consultar_auditoria():
    resp = client.get("/api/v1/reportes/auditoria")
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert len(body["data"]) >= 1


def test_auditoria_filtros_usuario_y_fechas():
    resp_ok = client.get("/api/v1/reportes/auditoria?id_usuario=1")
    assert resp_ok.status_code == 200
    assert len(resp_ok.json()["data"]) >= 1

    resp_uuid = client.get(
        "/api/v1/reportes/auditoria?id_usuario=550e8400-e29b-41d4-a716-446655440000"
    )
    assert resp_uuid.status_code == 200
    assert resp_uuid.json()["data"] == []

    resp_fecha = client.get("/api/v1/reportes/auditoria?fecha_inicio=2099-01-01")
    assert resp_fecha.status_code == 200
    assert resp_fecha.json()["data"] == []


def test_exportar_pdf():
    resp = client.get("/api/v1/reportes/exportar/pdf")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert len(resp.content) > 100


def test_exportar_pdf_con_filtros_e_historial():
    resp = client.get(
        "/api/v1/reportes/exportar/pdf?tipo_reporte=CASOS&fecha_inicio=2026-01-01&prioridad=ALTA"
    )
    assert resp.status_code == 200
    assert resp.content.startswith(b"%PDF-")

    db = TestingSessionLocal()
    try:
        ultimo = (
            db.query(HistorialReporteGenerado)
            .order_by(HistorialReporteGenerado.id_reporte_generado.desc())
            .first()
        )
        assert ultimo is not None
        assert ultimo.formato_exportacion == "PDF"
        assert ultimo.parametros_filtro.get("prioridad") == "ALTA"
    finally:
        db.close()


def test_exportar_excel():
    resp = client.get("/api/v1/reportes/exportar/excel")
    assert resp.status_code == 200
    assert "spreadsheetml.sheet" in resp.headers["content-type"]
    assert len(resp.content) > 100


def test_estadisticas_evidencias():
    resp = client.get("/api/v1/reportes/estadisticas/evidencias")
    assert resp.status_code == 200
    assert resp.json()["ok"] is True


def test_ranking_herramientas_sin_datos():
    resp = client.get("/api/v1/reportes/herramientas")
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert isinstance(body["data"], list)


def test_ranking_herramientas_catalogo_equipo6():
    db = TestingSessionLocal()
    db.query(HerramientaOsint).delete(synchronize_session=False)
    db.commit()
    try:
        db.add(
            HerramientaOsint(
                nombre="WhatsMyName",
                descripcion="Buscador de perfiles por usuario",
                categoria="Personas",
                url="https://whatsmyname.app/",
                tipo_dato_entrada="Nombre de usuario",
                modelo_costo="Gratuita",
                notas_uso_etico_legal="Uso autorizado",
                activa=True,
            )
        )
        db.add(
            HerramientaOsint(
                nombre="crt.sh",
                descripcion="Logs de transparencia de certificados",
                categoria="Dominios",
                url="https://crt.sh/",
                tipo_dato_entrada="Dominio",
                modelo_costo="Gratuita",
                notas_uso_etico_legal="Uso autorizado",
                activa=True,
            )
        )
        db.commit()

        resp = client.get("/api/v1/reportes/herramientas?categoria=Personas")
        assert resp.status_code == 200
        body = resp.json()
        assert body["ok"] is True
        assert "Equipo 6" in body["mensaje"]
        assert len(body["data"]) == 1
        assert body["data"][0]["nombre"] == "WhatsMyName"
    finally:
            db.query(HerramientaOsint).filter(
                HerramientaOsint.nombre.in_(["WhatsMyName", "crt.sh"])
            ).delete(synchronize_session=False)
            db.commit()


def test_estadisticas_canales():
    resp = client.get("/api/v1/reportes/canales")
    assert resp.status_code == 200
    assert resp.json()["ok"] is True


def test_control_acceso_jwt_roles():
    token_consultor = _crear_token("CONSULTOR", sub="2")
    token_admin = _crear_token("ADMINISTRADOR", sub="1")

    resp_dash = client.get(
        "/api/v1/reportes/dashboard",
        headers={"Authorization": f"Bearer {token_consultor}"},
    )
    assert resp_dash.status_code == 200

    resp_audit_denied = client.get(
        "/api/v1/reportes/auditoria",
        headers={"Authorization": f"Bearer {token_consultor}"},
    )
    assert resp_audit_denied.status_code == 403

    resp_audit_ok = client.get(
        "/api/v1/reportes/auditoria",
        headers={"Authorization": f"Bearer {token_admin}"},
    )
    assert resp_audit_ok.status_code == 200