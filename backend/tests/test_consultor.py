"""Equipo 7 · Pruebas del Módulo Consultor.

- Unitarias (siempre corren): enmascaramiento y validación.
- De API y autorización contra PostgreSQL real (las vistas usan funciones de
  PostgreSQL): se ejecutan si existe TEST_POSTGRES_ADMIN_URL, por ejemplo
    TEST_POSTGRES_ADMIN_URL=postgresql://udint_user:udint_pass@localhost:5432/postgres pytest tests/test_consultor.py
  Crean una base temporal con TODAS las migraciones del docker-compose y la borran al final.
"""
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest
from fastapi import HTTPException

from app.services import consultor as svc

RAIZ = Path(__file__).resolve().parents[2]
P = "/api/v1/consultor"


# ============================ UNITARIAS ============================
def test_enmascara_telefono_y_correo():
    assert svc.enmascarar_telefono("+524441234567") == "********4567"
    assert svc.enmascarar_telefono("123") == "***"
    assert svc.enmascarar_correo("ventas@ofertas.test") == "v***@ofertas.test"
    assert svc.enmascarar_correo("sin-arroba") == "***"
    assert svc.enmascarar_telefono(None) is None


def test_enmascara_evidencia_sin_mutar_original():
    ev = {"tipo_clave": "TELEFONO", "valor_principal": "+524441234567", "atributos": {"numero": "+524441234567"}}
    m = svc.enmascarar_evidencia(ev)
    assert m["valor_principal"] == "********4567" and m["atributos"]["numero"] == "********4567"
    assert ev["valor_principal"] == "+524441234567"
    otra = {"tipo_clave": "DOMINIO", "valor_principal": "x.test", "atributos": {}}
    assert svc.enmascarar_evidencia(otra)["valor_principal"] == "x.test"


@pytest.mark.parametrize("v", ["UDINT-2026-0001", "udint-2026-701", " UDINT-2026-0702 "])
def test_numero_caso_valido(v):
    assert svc.validar_numero_caso(v).startswith("UDINT-2026-")


@pytest.mark.parametrize("v", ["", "2026-001", "UDINT-2026-0001' OR '1'='1", "<script>"])
def test_numero_caso_invalido(v):
    with pytest.raises(HTTPException):
        svc.validar_numero_caso(v)


@pytest.mark.parametrize("v", ["' OR 1=1 --", "<img src=x onerror=alert(1)>", "a", "x" * 101])
def test_texto_peligroso_rechazado(v):
    with pytest.raises(HTTPException):
        svc.validar_texto(v, "persona")


def test_patron_like_escapa_comodines():
    assert svc.patron_like("a%b_c") == "%a\\%b\\_c%"


def test_pdf_generado_con_marca():
    pdf = svc.generar_ficha_pdf({"numero_caso": "UDINT-2026-0701", "campos_visibles": ["titulo"],
                                 "titulo": "Fraude ficticio"}, 701)
    assert pdf[:4] == b"%PDF"


def test_rutas_de_casos_solo_get():
    from app.main import app
    for r in app.routes:
        if getattr(r, "path", "").startswith(f"{P}/casos"):
            assert r.methods <= {"GET", "HEAD"}, (r.path, r.methods)


# ======================= INTEGRACIÓN (PostgreSQL) =======================
ADMIN_URL = os.getenv("TEST_POSTGRES_ADMIN_URL")
pg = pytest.mark.skipif(not ADMIN_URL, reason="Defina TEST_POSTGRES_ADMIN_URL para las pruebas con PostgreSQL")


def _migraciones_en_orden():
    """Lee del docker-compose las migraciones montadas en initdb, en el mismo orden."""
    compose = (RAIZ / "docker-compose.yml").read_text(encoding="utf-8")
    pares = re.findall(r"-\s*\./(\S+?\.sql):/docker-entrypoint-initdb\.d/(\S+?\.sql)", compose)
    return [RAIZ / src for src, _ in sorted(pares, key=lambda p: p[1])]


@pytest.fixture(scope="module")
def cliente():
    import psycopg
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.database import get_db
    from app.main import app

    nombre = f"udint_eq07_{uuid.uuid4().hex[:8]}"
    base = ADMIN_URL.rsplit("/", 1)[0]
    with psycopg.connect(ADMIN_URL, autocommit=True) as c:
        c.execute(f'CREATE DATABASE "{nombre}"')
    with psycopg.connect(f"{base}/{nombre}", autocommit=True) as c:
        for f in _migraciones_en_orden() + [RAIZ / "database/seeds/eq07_datos_ficticios_consultor.sql"]:
            c.execute(f.read_text(encoding="utf-8-sig").encode())
        c.execute("INSERT INTO usuarios (id_usuario) VALUES (2), (3) ON CONFLICT DO NOTHING")
    url = f"{base}/{nombre}".replace("postgresql://", "postgresql+psycopg://", 1)
    engine = create_engine(url)
    Sesion = sessionmaker(bind=engine, autoflush=False)

    def _get_db():
        db = Sesion()
        try:
            yield db
        finally:
            db.close()

    anterior = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _get_db
    yield TestClient(app), engine
    if anterior:
        app.dependency_overrides[get_db] = anterior
    else:
        app.dependency_overrides.pop(get_db, None)
    engine.dispose()
    with psycopg.connect(ADMIN_URL, autocommit=True) as c:
        c.execute(f'DROP DATABASE "{nombre}" WITH (FORCE)')


def _h(rol="CONSULTOR", uid=701, secreto=None, minutos=10):
    from app.auth_jwt import JWT_ALGORITHM, JWT_SECRET
    tok = jwt.encode({"sub": str(uid), "id_usuario": uid, "rol": rol,
                      "exp": datetime.now(timezone.utc) + timedelta(minutes=minutos)},
                     secreto or JWT_SECRET, algorithm=JWT_ALGORITHM)
    return {"Authorization": f"Bearer {tok}"}


def _ultima(engine):
    from sqlalchemy import text
    with engine.connect() as c:
        return dict(c.execute(text("SELECT * FROM bitacora_auditoria ORDER BY id_bitacora DESC LIMIT 1")).mappings().first())


@pg
def test_sin_token_401_y_token_invalido(cliente):
    c, _ = cliente
    assert c.get(f"{P}/casos").status_code == 401
    assert c.get(f"{P}/casos", headers=_h(secreto="otro-secreto-de-al-menos-treinta-y-dos")).status_code == 401
    assert c.get(f"{P}/casos", headers=_h(minutos=-1)).status_code == 401


@pg
def test_rol_validado_en_backend(cliente):
    c, engine = cliente
    assert c.get(f"{P}/casos/UDINT-2026-0701", headers=_h("CAPTURISTA", 1)).status_code == 403
    assert _ultima(engine)["accion"] == "ACCESO_DENEGADO"
    assert c.get(f"{P}/admin/solicitudes", headers=_h()).status_code == 403
    assert c.get(f"{P}/auditoria/consultas", headers=_h()).status_code == 403


@pg
def test_listado_solo_autorizados(cliente):
    c, _ = cliente
    assert [x["numero_caso"] for x in c.get(f"{P}/casos", headers=_h()).json()] == ["UDINT-2026-0701", "UDINT-2026-0702"]
    assert [x["numero_caso"] for x in c.get(f"{P}/casos", headers=_h(uid=702)).json()] == ["UDINT-2026-0703"]


@pg
@pytest.mark.parametrize("caso", ["UDINT-2026-0703", "UDINT-2026-9999"])
def test_caso_ajeno_o_inexistente_404_igual(cliente, caso):
    c, engine = cliente
    r = c.get(f"{P}/casos/{caso}", headers=_h())
    assert r.status_code == 404 and r.json()["detail"].startswith("Caso no encontrado o sin autorización")
    b = _ultima(engine)
    assert b["accion"] == "ACCESO_DENEGADO" and b["id_entidad"] == caso and b["modulo"] == "CONSULTOR"
    assert c.get(f"{P}/casos/{caso}/ficha.pdf", headers=_h()).status_code == 404


@pg
def test_busqueda_no_revela_casos_ajenos(cliente):
    c, _ = cliente
    assert c.get(f"{P}/casos", params={"persona": "Luis Torres"}, headers=_h()).json() == []
    assert [x["numero_caso"] for x in c.get(f"{P}/casos", params={"persona": "Luis"}, headers=_h(uid=702)).json()] == ["UDINT-2026-0703"]
    assert [x["numero_caso"] for x in c.get(f"{P}/casos", params={"entidad": "ofertas"}, headers=_h()).json()] == ["UDINT-2026-0701"]
    # 0702 no tiene 'evidencia' autorizada: buscar a su persona no lo encuentra
    assert c.get(f"{P}/casos", params={"persona": "Ana Gómez"}, headers=_h()).json() == []
    assert c.get(f"{P}/casos", params={"persona": "__"}, headers=_h()).json() == []


@pg
def test_campos_no_autorizados_y_mascara(cliente):
    c, _ = cliente
    f2 = c.get(f"{P}/casos/UDINT-2026-0702", headers=_h()).json()
    assert "descripcion" not in f2 and "evidencia" not in f2 and f2["titulo"]
    f1 = c.get(f"{P}/casos/UDINT-2026-0701", headers=_h()).json()
    valores = {e["tipo_clave"]: e["valor_principal"] for e in f1["evidencia"]}
    assert valores["TELEFONO"] == "********4567" and valores["CORREO"] == "v***@ofertas.test"


@pg
def test_sin_mascara_es_consulta_sensible(cliente):
    c, engine = cliente
    f = c.get(f"{P}/casos/UDINT-2026-0703", headers=_h(uid=702)).json()
    assert any(e["valor_principal"] == "+524440001122" for e in f["evidencia"])
    assert _ultima(engine)["accion"] == "CONSULTA_SENSIBLE"


@pg
def test_bitacora_registra_criterio_y_eq8_la_lee(cliente):
    c, engine = cliente
    c.get(f"{P}/casos", params={"persona": "Juan"}, headers=_h())
    b = _ultima(engine)
    assert b["accion"] == "CONSULTA" and b["id_usuario"] == 701
    assert b["detalle"]["criterio"] == "persona=Juan" and b["detalle"]["resultados"] == ["UDINT-2026-0701"]
    r = c.get(f"{P}/auditoria/consultas", params={"id_usuario": 701}, headers=_h("AUDITOR", 3))
    assert r.status_code == 200 and len(r.json()) >= 1


@pg
def test_pdf_descarga(cliente):
    c, engine = cliente
    r = c.get(f"{P}/casos/UDINT-2026-0701/ficha.pdf", headers=_h())
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    assert _ultima(engine)["detalle"]["tipo"] == "descarga_pdf"


@pg
def test_flujo_solicitud_aprobada_y_rechazada(cliente):
    c, _ = cliente
    just = "Necesito revisar el caso para comparar patrones con el 0701."
    r = c.post(f"{P}/solicitudes", headers=_h(), json={"numero_caso": "UDINT-2026-0703", "justificacion": just,
                                                     "campos_solicitados": ["titulo", "estatus", "evidencia"]})
    assert r.status_code == 201
    sid = r.json()["id_solicitud"]
    assert c.post(f"{P}/solicitudes", headers=_h(), json={"numero_caso": "UDINT-2026-0703", "justificacion": just}).status_code == 409
    assert c.post(f"{P}/admin/solicitudes/{sid}/resolver", headers=_h(),
                  json={"decision": "APROBAR", "motivo": "yo mismo"}).status_code == 403
    r = c.post(f"{P}/admin/solicitudes/{sid}/resolver", headers=_h("ADMINISTRADOR", 1),
               json={"decision": "APROBAR", "motivo": "Autorizado"})
    assert r.json()["estado"] == "APROBADA"
    f = c.get(f"{P}/casos/UDINT-2026-0703", headers=_h()).json()
    assert f["evidencia"] and f["evidencia"][1]["valor_principal"].startswith("*")
    assert any("aprobada" in n["mensaje"] for n in c.get(f"{P}/notificaciones", headers=_h()).json())
    sid2 = c.post(f"{P}/solicitudes", headers=_h(uid=702),
                  json={"numero_caso": "UDINT-2026-0701", "justificacion": just}).json()["id_solicitud"]
    c.post(f"{P}/admin/solicitudes/{sid2}/resolver", headers=_h("ADMINISTRADOR", 1),
           json={"decision": "RECHAZAR", "motivo": "No corresponde"})
    assert c.get(f"{P}/casos/UDINT-2026-0701", headers=_h(uid=702)).status_code == 404


@pg
def test_validaciones(cliente):
    c, _ = cliente
    for q in ({"persona": "' OR 1=1 --"}, {"entidad": "<script>"}, {"numero": "1;DROP TABLE casos"}):
        assert c.get(f"{P}/casos", params=q, headers=_h()).status_code == 422
    for body in ({"numero_caso": "XX", "justificacion": "x" * 25},
                 {"numero_caso": "UDINT-2026-0701", "justificacion": "corta"},
                 {"numero_caso": "UDINT-2026-0701", "justificacion": "<b>justificación suficientemente larga</b>"},
                 {"numero_caso": "UDINT-2026-0701", "justificacion": "x" * 25, "campos_solicitados": ["password"]}):
        assert c.post(f"{P}/solicitudes", headers=_h(uid=702), json=body).status_code == 422
