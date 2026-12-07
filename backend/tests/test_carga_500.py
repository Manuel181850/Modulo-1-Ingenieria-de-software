import time
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


# Compatibilidad de tipos PostgreSQL (JSONB e INET) para pruebas en SQLite en memoria
@compiles(JSONB, "sqlite")
def compile_jsonb_sqlite(type_, compiler, **kw):
    return "TEXT"


@compiles(INET, "sqlite")
def compile_inet_sqlite(type_, compiler, **kw):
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


def test_integracion_flujo_completo():
    """Prueba de integración: Alta -> Consulta -> Asignación -> Cambio de estatus -> Auditoría."""
    # 1. Crear caso
    resp_crear = client.post(
        "/api/v1/casos",
        json={
            "titulo": "Investigación OSINT sobre infraestructura maliciosa",
            "descripcion": "Detección de dominios clonados y campañas de ingeniería social.",
            "entidad_afectada": "Organización Objetivo",
            "categoria_delito": "Phishing",
            "prioridad": "ALTA",
        },
    )
    assert resp_crear.status_code == 201
    caso = resp_crear.json()
    id_caso = caso["id_caso"]
    folio = caso["numero_caso"]
    assert caso["estatus"] == "ABIERTO"

    # 2. Asignar investigador y capturista
    r_inv = client.post(
        f"/api/v1/casos/{id_caso}/asignaciones",
        json={"id_usuario": 2, "rol_en_caso": "INVESTIGADOR"},
    )
    assert r_inv.status_code == 201

    r_cap = client.post(
        f"/api/v1/casos/{id_caso}/asignaciones",
        json={"id_usuario": 3, "rol_en_caso": "CAPTURISTA"},
    )
    assert r_cap.status_code == 201

    # 3. Transicionar estatus a EN INVESTIGACION y luego a CERRADO
    r_est1 = client.patch(
        f"/api/v1/casos/{id_caso}/estatus",
        json={
            "estatus_nuevo": "EN INVESTIGACION",
            "motivo_cambio": "Asignación completada, inicia recolección OSINT",
        },
    )
    assert r_est1.status_code == 200

    r_est2 = client.patch(
        f"/api/v1/casos/{id_caso}/estatus",
        json={
            "estatus_nuevo": "CERRADO",
            "motivo_cambio": "Informe final entregado sin hallazgos pendientes",
        },
    )
    assert r_est2.status_code == 200
    assert r_est2.json()["fecha_cierre"] is not None

    # 4. Verificar detalle consolidado (historial + asignaciones) y bitácora
    r_detalle = client.get(f"/api/v1/casos/{folio}")
    assert r_detalle.status_code == 200
    detalle = r_detalle.json()
    assert len(detalle["asignaciones"]) == 2
    assert len(detalle["historial_estatus"]) == 3

    r_timeline = client.get("/api/v1/admin/timeline")
    assert r_timeline.status_code == 200
    assert r_timeline.json()["total"] >= 5


def test_carga_500_casos_y_rendimiento():
    """Prueba de carga: Inserción masiva de 500 casos y medición de latencia en consultas."""
    total_objetivo = 500
    categorias = ["Phishing", "Suplantación de Identidad", "Fraude", "Ransomware"]
    prioridades = ["BAJA", "MEDIA", "ALTA", "CRITICA"]

    inicio_carga = time.perf_counter()
    folios_generados = set()

    for i in range(1, total_objetivo + 1):
        payload = {
            "titulo": f"Expediente Carga #{i:03d} - Análisis de red",
            "descripcion": f"Registro automatizado número {i} para prueba de volumen de datos.",
            "entidad_afectada": f"Objetivo {i % 20}",
            "categoria_delito": categorias[i % len(categorias)],
            "prioridad": prioridades[i % len(prioridades)],
        }
        resp = client.post("/api/v1/casos", json=payload)
        assert resp.status_code == 201, f"Fallo en el caso {i}: {resp.text}"
        folios_generados.add(resp.json()["numero_caso"])

    tiempo_carga = time.perf_counter() - inicio_carga
    assert len(folios_generados) == total_objetivo

    # Medir consultas administrativas con más de 500 registros en base de datos
    inicio_consultas = time.perf_counter()

    r_paginado = client.get("/api/v1/casos", params={"page": 1, "limit": 50})
    assert r_paginado.status_code == 200
    assert r_paginado.json()["total"] >= total_objetivo

    r_busqueda = client.get(
        "/api/v1/admin/consulta-general", params={"q": "Expediente Carga #250"}
    )
    assert r_busqueda.status_code == 200
    assert r_busqueda.json()["total"] == 1

    r_timeline = client.get("/api/v1/admin/timeline", params={"limit": 50})
    assert r_timeline.status_code == 200
    assert r_timeline.json()["total"] >= total_objetivo

    r_indicadores = client.get("/api/v1/admin/indicadores")
    assert r_indicadores.status_code == 200
    assert r_indicadores.json()["total_casos"] >= total_objetivo

    tiempo_consultas = time.perf_counter() - inicio_consultas

    print(f"\n[OK CARGA] {total_objetivo} casos creados sin colisión en {tiempo_carga:.2f}s")
    print(f"[OK CONSULTAS] Listado, búsqueda, timeline e indicadores en {tiempo_consultas:.4f}s")