from datetime import datetime, timedelta, timezone
import uuid
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import INET, JSONB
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


@compiles(JSONB, "sqlite")
def _jsonb_en_sqlite(element, compiler, **kw):
    # SQLite no tiene JSONB; en estas pruebas se guarda como texto.
    return "TEXT"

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


@pytest.fixture(autouse=True)
def _aislar_override_db_herramientas():
    prev = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_get_db
    try:
        yield
    finally:
        if prev is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = prev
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
    headers = _headers_auth(rol="ADMINISTRADOR", id_usuario=1)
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


# ---------------------------------------------------------------------------
# Utilidades de las pruebas siguientes
# ---------------------------------------------------------------------------
CABECERA_CSV = (
    "nombre,descripcion,categoria,url,tipo_dato_entrada,modelo_costo,"
    "notas_uso_etico_legal"
)
URL_PRUEBA = "https://example.com/prueba"


def _fila_csv(
    nombre: str,
    costo: str = "Gratuita",
    descripcion: str = "Herramienta ficticia para pruebas de importación.",
    sep: str = ",",
) -> str:
    return sep.join(
        [
            nombre,
            descripcion,
            "Dominios",
            URL_PRUEBA,
            "Dominio",
            costo,
            "Uso solo con autorización y datos ficticios.",
        ]
    )


def _subir_csv(contenido: bytes, headers, nombre_archivo="catalogo_prueba.csv", actualizar=False):
    return client.post(
        "/api/v1/herramientas/importar-csv",
        params={"actualizar_existentes": "true" if actualizar else "false"},
        files={"archivo": (nombre_archivo, contenido, "text/csv")},
        headers=headers,
    )


def _payload_herramienta(nombre: str) -> dict:
    return {
        "nombre": nombre,
        "descripcion": "Herramienta de prueba para validar permisos y bitácora.",
        "categoria": "Dominios",
        "url": "https://example.com/permisos",
        "tipo_dato_entrada": "Dominio",
        "modelo_costo": "Gratuita",
        "notas_uso_etico_legal": "Uso exclusivo con autorización formal y datos ficticios.",
    }


def _payload_material(titulo: str) -> dict:
    return {
        "titulo": titulo,
        "tipo_material": "GUIA",
        "descripcion": "Material ficticio para validar el permiso de registro.",
        "url_o_ruta": "https://example.com/guia-permisos",
        "categoria_relacionada": "Personas",
    }


def _borrar_herramientas(prefijo: str) -> None:
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        db.query(HerramientaOsint).filter(
            HerramientaOsint.nombre.like(f"{prefijo}%")
        ).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def _contar_eventos(accion: str) -> int:
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        return db.query(BitacoraAuditoria).filter(BitacoraAuditoria.accion == accion).count()
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Importación CSV
# ---------------------------------------------------------------------------
def test_importar_csv_utf8_inserta_omite_y_actualiza():
    admin = _headers_auth("ADMINISTRADOR")
    prefijo = "CsvPruebaUtf8"
    contenido = "\r\n".join(
        [
            CABECERA_CSV,
            _fila_csv(f"{prefijo} Alfa"),
            _fila_csv(f"{prefijo} Beta"),
            _fila_csv(f"{prefijo} alfa"),  # mismo nombre (otra capitalización) en el archivo
        ]
    ).encode("utf-8")
    try:
        r1 = _subir_csv(contenido, admin)
        assert r1.status_code == 200, r1.text
        assert r1.json()["data"] == {"insertadas": 2, "actualizadas": 0, "omitidas": 1}

        r2 = _subir_csv(contenido, admin)
        assert r2.json()["data"] == {"insertadas": 0, "actualizadas": 0, "omitidas": 3}

        r3 = _subir_csv(contenido, admin, actualizar=True)
        assert r3.json()["data"] == {"insertadas": 0, "actualizadas": 2, "omitidas": 1}

        r_q = client.get("/api/v1/herramientas", params={"q": prefijo}, headers=admin)
        assert r_q.json()["data"]["total"] == 2
    finally:
        _borrar_herramientas(prefijo)


def test_importar_csv_excel_windows1252_con_punto_y_coma():
    """Excel en español guarda en Windows-1252 y separa con punto y coma."""
    admin = _headers_auth("ADMINISTRADOR")
    nombre = "CsvPruebaExcel Ñandú"
    descripcion = "Descripción con acentos y eñes: canción, información."
    contenido = "\r\n".join(
        [
            CABECERA_CSV.replace(",", ";"),
            _fila_csv(nombre, descripcion=descripcion, sep=";"),
        ]
    ).encode("cp1252")
    try:
        r = _subir_csv(contenido, admin)
        assert r.status_code == 200, r.text
        assert r.json()["data"]["insertadas"] == 1

        r_q = client.get("/api/v1/herramientas", params={"q": "CsvPruebaExcel"}, headers=admin)
        item = r_q.json()["data"]["data"][0]
        assert item["nombre"] == nombre
        assert item["descripcion"] == descripcion
    finally:
        _borrar_herramientas("CsvPruebaExcel")


def test_importar_csv_rechaza_archivos_invalidos_con_mensaje_claro():
    admin = _headers_auth("ADMINISTRADOR")

    r_ext = _subir_csv(b"x", admin, nombre_archivo="catalogo.txt")
    assert r_ext.status_code == 400
    assert ".csv" in r_ext.json()["detail"]

    r_vacio = _subir_csv(b"", admin)
    assert r_vacio.status_code == 400
    assert "vacío" in r_vacio.json()["detail"]

    r_cols = _subir_csv(b"nombre,descripcion\r\nA,B\r\n", admin)
    assert r_cols.status_code == 400
    assert "Faltan columnas" in r_cols.json()["detail"]

    mala = "\r\n".join([CABECERA_CSV, _fila_csv("CsvPruebaMala", costo="Barata")])
    r_mala = _subir_csv(mala.encode("utf-8"), admin)
    assert r_mala.status_code == 400
    detalle = r_mala.json()["detail"]
    assert "Fila 2" in detalle and "modelo_costo" in detalle

    # La fila inválida no debe haberse guardado
    r_q = client.get("/api/v1/herramientas", params={"q": "CsvPruebaMala"}, headers=admin)
    assert r_q.json()["data"]["total"] == 0


def test_importar_csv_solo_administrador():
    contenido = "\r\n".join([CABECERA_CSV, _fila_csv("CsvPruebaPermiso")]).encode("utf-8")
    for rol in ("CAPTURISTA", "CONSULTOR"):
        r = _subir_csv(contenido, _headers_auth(rol, id_usuario=2))
        assert r.status_code == 403
    _borrar_herramientas("CsvPruebaPermiso")


# ---------------------------------------------------------------------------
# Permisos por rol
# ---------------------------------------------------------------------------
def test_registrar_referencia_exige_rol_administrador(monkeypatch):
    url = "/api/v1/herramientas/materiales"
    titulo = f"Referencia permisos {uuid.uuid4().hex[:8]}"
    payload = _payload_material(titulo)

    for rol in ("CAPTURISTA", "CONSULTOR"):
        r = client.post(url, json=payload, headers=_headers_auth(rol=rol, id_usuario=2))
        assert r.status_code == 403
        assert "sin permisos" in r.json()["detail"]

    r_admin = client.post(url, json=payload, headers=_headers_auth("ADMINISTRADOR"))
    assert r_admin.status_code == 201

    # Cualquier rol con sesión puede consultar el material
    r_list = client.get(url, headers=_headers_auth("CONSULTOR", id_usuario=2))
    assert r_list.status_code == 200
    assert any(m["titulo"] == titulo for m in r_list.json()["data"])

    # Con JWT estricto, sin sesión no se puede registrar
    monkeypatch.setattr(auth_jwt, "JWT_AUTH_ENABLED", True)
    r_sin_token = client.post(url, json=payload)
    assert r_sin_token.status_code == 401


def test_edicion_y_baja_exigen_administrador():
    admin = _headers_auth("ADMINISTRADOR")
    prefijo = "PermisosPrueba"
    r_alta = client.post("/api/v1/herramientas", json=_payload_herramienta(prefijo), headers=admin)
    assert r_alta.status_code == 201
    hid = r_alta.json()["data"]["id_herramienta"]
    try:
        for rol in ("CAPTURISTA", "CONSULTOR"):
            h = _headers_auth(rol, id_usuario=2)
            r_put = client.put(
                f"/api/v1/herramientas/{hid}", json={"modelo_costo": "Freemium"}, headers=h
            )
            assert r_put.status_code == 403
            assert client.delete(f"/api/v1/herramientas/{hid}", headers=h).status_code == 403
            r_post = client.post(
                "/api/v1/herramientas", json=_payload_herramienta(f"{prefijo}2"), headers=h
            )
            assert r_post.status_code == 403

        # La lectura sí está permitida a cualquier rol con sesión
        r_ficha = client.get(
            f"/api/v1/herramientas/{hid}", headers=_headers_auth("CONSULTOR", id_usuario=2)
        )
        assert r_ficha.status_code == 200
    finally:
        _borrar_herramientas(prefijo)


# ---------------------------------------------------------------------------
# Trazabilidad (bitácora de auditoría común)
# ---------------------------------------------------------------------------
def test_operaciones_quedan_registradas_en_bitacora():
    admin = _headers_auth("ADMINISTRADOR")
    prefijo = "AuditoriaPrueba"
    acciones = [
        "ALTA_HERRAMIENTA",
        "EDICION_HERRAMIENTA",
        "CONSULTA_FICHA_HERRAMIENTA",
        "BAJA_HERRAMIENTA",
        "IMPORTACION_CSV_HERRAMIENTAS",
        "CREAR_MATERIAL_REFERENCIA",
    ]
    antes = {a: _contar_eventos(a) for a in acciones}
    try:
        r_alta = client.post("/api/v1/herramientas", json=_payload_herramienta(prefijo), headers=admin)
        assert r_alta.status_code == 201
        hid = r_alta.json()["data"]["id_herramienta"]

        assert client.get(f"/api/v1/herramientas/{hid}", headers=admin).status_code == 200
        r_put = client.put(
            f"/api/v1/herramientas/{hid}", json={"modelo_costo": "Freemium"}, headers=admin
        )
        assert r_put.status_code == 200
        assert client.delete(f"/api/v1/herramientas/{hid}", headers=admin).status_code == 200

        csv_bytes = "\r\n".join([CABECERA_CSV, _fila_csv(f"{prefijo} Csv")]).encode("utf-8")
        assert _subir_csv(csv_bytes, admin).status_code == 200

        r_mat = client.post(
            "/api/v1/herramientas/materiales",
            json=_payload_material(f"Material {prefijo}"),
            headers=admin,
        )
        assert r_mat.status_code == 201

        despues = {a: _contar_eventos(a) for a in acciones}
        for accion in acciones:
            assert despues[accion] == antes[accion] + 1, accion
    finally:
        _borrar_herramientas(prefijo)


# ---------------------------------------------------------------------------
# Recomendaciones por tipo de entidad (claves del Equipo 4)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "tipo",
    ["PERSONA", "CORREO", "TELEFONO", "DOMINIO", "IP", "IMAGEN", "DOCUMENTO", "red_social"],
)
def test_recomendaciones_para_tipos_de_entidad_soportados(tipo):
    r = client.get(
        "/api/v1/herramientas/recomendaciones",
        params={"tipo_entidad": tipo},
        headers=_headers_auth("CONSULTOR", id_usuario=2),
    )
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["categorias_asociadas"]
    assert data["total"] >= 1
    assert data["total"] == len(data["data"])


@pytest.mark.parametrize("tipo", ["VEHICULO", "ORGANIZACION", "PERFIL_RED_SOCIAL"])
def test_recomendaciones_tipos_sin_mapeo_no_fallan(tipo):
    """Limitación de alcance documentada: estos tipos del Equipo 4 aún no tienen
    categoría asociada; la API responde bien, pero sin herramientas."""
    r = client.get(
        "/api/v1/herramientas/recomendaciones",
        params={"tipo_entidad": tipo},
        headers=_headers_auth("CONSULTOR", id_usuario=2),
    )
    assert r.status_code == 200
    assert r.json()["data"]["total"] == 0


def test_recomendaciones_valida_longitud_minima():
    r = client.get(
        "/api/v1/herramientas/recomendaciones",
        params={"tipo_entidad": "a"},
        headers=_headers_auth("CONSULTOR", id_usuario=2),
    )
    assert r.status_code == 422