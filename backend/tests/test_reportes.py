from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import AsignacionCaso, BitacoraAuditoria, Caso
from app.services.exportacion import HistorialReporteGenerado  # noqa: F401

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    if db.query(Caso).count() == 0:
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
                id_usuario=2,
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


def test_exportar_pdf():
    resp = client.get("/api/v1/reportes/exportar/pdf")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert len(resp.content) > 100


def test_exportar_excel():
    resp = client.get("/api/v1/reportes/exportar/excel")
    assert resp.status_code == 200
    assert "spreadsheetml.sheet" in resp.headers["content-type"]
    assert len(resp.content) > 100


def test_estadisticas_evidencias():
    resp = client.get("/api/v1/reportes/estadisticas/evidencias")
    assert resp.status_code == 200
    assert resp.json()["ok"] is True


def test_ranking_herramientas():
    resp = client.get("/api/v1/reportes/herramientas")
    assert resp.status_code == 200
    assert resp.json()["ok"] is True


def test_estadisticas_canales():
    resp = client.get("/api/v1/reportes/canales")
    assert resp.status_code == 200
    assert resp.json()["ok"] is True
