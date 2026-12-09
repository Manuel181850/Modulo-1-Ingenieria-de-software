"""Fixtures del Módulo Capturista (Equipo 4): cliente, crear, sesion_bd.

Por defecto usan SQLite en memoria. Para correrlas contra un PostgreSQL
aislado con las migraciones reales del repositorio:

    EQ04_TEST_POSTGRES_URL=postgresql+psycopg://usuario:clave@host:5432/postgres \
        python -m pytest tests/capturista

Se crea una base temporal (udint_eq04_test_<pid>), se aplican las
migraciones en el orden del docker-compose (sin la semilla) y se borra al
terminar. Cada prueba corre dentro de una transacción que se revierte.
"""

import hashlib
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite://")
SECRETO_PRUEBAS = "secreto-de-pruebas-de-al-menos-32-bytes"
os.environ["JWT_SECRETO"] = SECRETO_PRUEBAS
os.environ["ALMACEN_DIR"] = tempfile.mkdtemp(prefix="almacen_eq04_")
os.environ["PLANTILLAS_URL"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, event, text  # noqa: E402
from sqlalchemy.dialects.postgresql import INET, JSONB  # noqa: E402
from sqlalchemy.ext.compiler import compiles  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.services.evidencias_catalogo import raiz_repo, tipos_de_migracion  # noqa: E402
from app.services.evidencias_config import config  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app import auth_jwt  # noqa: E402
from app.main import app  # noqa: E402
from app.models import AsignacionCaso, Caso  # noqa: E402
from app.models_evidencias import TipoEntidad  # noqa: E402

# La configuración se lee al importar la app; si otro archivo de pruebas la
# importó antes, se fija aquí para que estas pruebas no dependan del orden.
config.almacen_dir = __import__("pathlib").Path(os.environ["ALMACEN_DIR"])
config.plantillas_url = ""

# Sesión de desarrollo de app/auth_jwt.py (JWT_AUTH_ENABLED=false)
CAPTURISTA = {"X-Dev-User-Id": "2", "X-Dev-Rol": "CAPTURISTA"}
OTRO_CAPTURISTA = {"X-Dev-User-Id": "3", "X-Dev-Rol": "CAPTURISTA"}
# INVESTIGADOR es rol dentro del caso: el usuario 4 tiene rol general CAPTURISTA
INVESTIGADOR = {"X-Dev-User-Id": "4", "X-Dev-Rol": "CAPTURISTA"}
CONSULTOR = {"X-Dev-User-Id": "9", "X-Dev-Rol": "CONSULTOR"}
ADMIN = {"X-Dev-User-Id": "1", "X-Dev-Rol": "ADMINISTRADOR"}
API_KEY_DEV = {"X-API-Key": auth_jwt.DEV_SERVICE_API_KEY}


# Claves de servicio ficticias (tabla credenciales_servicio del Eq. 2)
CLAVE_EQ9 = "clave-ficticia-eq9-pruebas"
CLAVE_OTRO_ALCANCE = "clave-ficticia-reportes"
CLAVE_INACTIVA = "clave-ficticia-inactiva"
CLAVES = [
    (CLAVE_EQ9, "evidencias:leer", True),
    (CLAVE_OTRO_ALCANCE, "reportes:leer", True),
    (CLAVE_INACTIVA, "evidencias:leer", False),
]

# Usuarios ficticios: (id, usuario, nombre, rol general del Eq. 2)
USUARIOS = [
    (1, "admin_eq04", "Administrador Ficticio", "ADMINISTRADOR"),
    (2, "capturista_eq04", "Capturista Ficticio", "CAPTURISTA"),
    (3, "capturista2_eq04", "Otro Capturista Ficticio", "CAPTURISTA"),
    (4, "investigador_eq04", "Investigador Ficticio", "CAPTURISTA"),
    (9, "consultor_eq04", "Consultor Ficticio", "CONSULTOR"),
]

# (id_caso, folio, título, estatus, usuarios asignados)
CASOS = [
    (1, "UDINT-2026-0001", "Fraude con boletos falsos", "EN INVESTIGACION", [2, 4]),
    (2, "UDINT-2026-0002", "Suplantación de tienda", "ABIERTO", [2]),
    (3, "UDINT-2026-0003", "Caso de otro capturista", "ABIERTO", [3]),
    (4, "UDINT-2026-0004", "Caso cerrado", "CERRADO", [2]),
    (5, "UDINT-2026-0005", "Caso en pausa", "EN PAUSA", [2]),
]

URL_POSTGRES = os.getenv("EQ04_TEST_POSTGRES_URL")
# Raíz del repo resuelta igual que en la app (funciona en host y en Docker)
try:
    RAIZ_REPO = raiz_repo()
except FileNotFoundError as _error:  # se informa al usar los fixtures
    RAIZ_REPO = None
    _ERROR_RAIZ = str(_error)


# Tipos de PostgreSQL de los modelos centrales, compilados para SQLite
@compiles(JSONB, "sqlite")
def _jsonb_sqlite(element, compiler, **kw):
    return "JSON"


@compiles(INET, "sqlite")
def _inet_sqlite(element, compiler, **kw):
    return "VARCHAR(45)"


# ---------------------------------------------------------------------------
# Datos de prueba comunes a SQLite y PostgreSQL
# ---------------------------------------------------------------------------
def _sembrar(db, postgres: bool) -> None:
    if postgres:
        for id_usuario, usuario, nombre, rol in USUARIOS:
            db.execute(
                text("""
                    INSERT INTO usuarios (id_usuario, usuario, nombre, correo,
                                          password_hash, id_rol, activo)
                    SELECT :id, :usuario, :nombre, :correo, 'SIN_ACCESO_PRUEBAS',
                           r.id_rol, TRUE
                    FROM roles r WHERE r.nombre = :rol
                    ON CONFLICT (id_usuario) DO UPDATE SET nombre = EXCLUDED.nombre
                    """),
                {
                    "id": id_usuario,
                    "usuario": usuario,
                    "nombre": nombre,
                    "correo": f"{usuario}@ejemplo.invalid",
                    "rol": rol,
                },
            )
    else:
        for tipo in tipos_de_migracion():
            db.add(TipoEntidad(**tipo, activo=True))
        for id_usuario, _, nombre, _ in USUARIOS:
            db.execute(
                text("INSERT INTO usuarios (id_usuario, nombre) VALUES (:i, :n)"),
                {"i": id_usuario, "n": nombre},
            )
    for i, (clave, alcance, activa) in enumerate(CLAVES, start=1):
        db.execute(
            text(
                "INSERT INTO credenciales_servicio (nombre, hash_clave, alcance, activa) "
                "VALUES (:n, :h, :a, :act)"
            ),
            {
                "n": f"servicio-prueba-eq04-{i}",
                "h": hashlib.sha256(clave.encode()).hexdigest(),
                "a": alcance,
                "act": activa,
            },
        )
    for id_caso, numero, titulo, estatus, usuarios in CASOS:
        db.add(
            Caso(
                id_caso=id_caso,
                numero_caso=numero,
                titulo=titulo,
                descripcion="Caso ficticio",
                categoria_delito="Fraude Informático",
                prioridad="ALTA",
                estatus=estatus,
                id_usuario_creador=1,
            )
        )
        db.flush()
        for id_usuario in usuarios:
            db.add(
                AsignacionCaso(
                    id_caso=id_caso,
                    id_usuario=id_usuario,
                    rol_en_caso="INVESTIGADOR" if id_usuario == 4 else "CAPTURISTA",
                    id_usuario_asigno=1,
                    activo=True,
                )
            )
    db.commit()


# ---------------------------------------------------------------------------
# PostgreSQL aislado (opcional)
# ---------------------------------------------------------------------------
def _migraciones_en_orden() -> list[Path]:
    """Archivos SQL del docker-compose en su orden de montaje, sin la semilla."""
    if RAIZ_REPO is None:
        raise FileNotFoundError(_ERROR_RAIZ)
    compose = (RAIZ_REPO / "docker-compose.yml").read_text(encoding="utf-8")
    montajes = re.findall(
        r"\./([^:\s]+\.sql):/docker-entrypoint-initdb\.d/([^:\s]+)", compose
    )
    return [
        RAIZ_REPO / origen
        for origen, destino in sorted(montajes, key=lambda m: m[1])
        if "seed" not in origen.lower()
    ]


# Tiempos máximos para que una prueba con bloqueos nunca se quede colgada
LOCK_TIMEOUT = os.getenv("EQ04_TEST_LOCK_TIMEOUT", "5s")
STATEMENT_TIMEOUT = os.getenv("EQ04_TEST_STATEMENT_TIMEOUT", "30s")


def _motor_con_limites(url):
    motor = create_engine(url)

    @event.listens_for(motor, "connect")
    def _limites(con, _):
        with con.cursor() as cur:
            cur.execute(f"SET lock_timeout = '{LOCK_TIMEOUT}'")
            cur.execute(f"SET statement_timeout = '{STATEMENT_TIMEOUT}'")
        con.commit()

    return motor


def _crear_bd(nombre: str):
    """Crea la base ``nombre``, aplica las migraciones y devuelve su motor."""
    from sqlalchemy.engine import make_url

    admin = create_engine(URL_POSTGRES, isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as con:
            con.execute(text(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)'))
            con.execute(text(f'CREATE DATABASE "{nombre}"'))
    finally:
        admin.dispose()
    motor = _motor_con_limites(make_url(URL_POSTGRES).set(database=nombre))
    try:
        crudo = motor.raw_connection()
        try:
            with crudo.cursor() as cur:
                for archivo in _migraciones_en_orden():
                    cur.execute(archivo.read_text(encoding="utf-8"))
            crudo.commit()
        finally:
            crudo.close()
    except Exception:
        _borrar_bd(motor, nombre)
        raise
    return motor


def _borrar_bd(motor, nombre: str) -> None:
    motor.dispose()
    admin = create_engine(URL_POSTGRES, isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as con:
            con.execute(text(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)'))
    finally:
        admin.dispose()


@pytest.fixture(scope="session")
def motor_postgres():
    """Base temporal compartida por la sesión de pruebas (solo PostgreSQL)."""
    if not URL_POSTGRES:
        yield None
        return
    nombre = f"udint_eq04_test_{os.getpid()}"
    motor = _crear_bd(nombre)
    try:
        yield motor
    finally:
        _borrar_bd(motor, nombre)


@pytest.fixture()
def bd_concurrencia(request):
    """Base PostgreSQL nueva para UNA prueba, con los datos ficticios ya
    confirmados (commit), para abrir conexiones independientes.

    Uso::

        def test_algo(bd_concurrencia):
            with Session(bd_concurrencia) as a, Session(bd_concurrencia) as b:
                ...

    Cada ``Session`` usa su propia conexión, con lock_timeout y
    statement_timeout (EQ04_TEST_LOCK_TIMEOUT / EQ04_TEST_STATEMENT_TIMEOUT).
    La base se borra al terminar, aunque la prueba falle.
    """
    if not URL_POSTGRES:
        pytest.skip("Requiere EQ04_TEST_POSTGRES_URL (PostgreSQL aislado)")
    nombre = f"udint_eq04_conc_{os.getpid()}_{abs(hash(request.node.nodeid)) % 10**8}"
    motor = _crear_bd(nombre)
    try:
        Sesion = sessionmaker(bind=motor, autoflush=False)
        with Sesion() as db:
            _sembrar(db, postgres=True)
        yield motor
    finally:
        _borrar_bd(motor, nombre)


# ---------------------------------------------------------------------------
# Fixtures públicas: sesion_bd, cliente, crear
# ---------------------------------------------------------------------------
@pytest.fixture()
def sesion_bd(motor_postgres):
    """Fábrica de sesiones aislada por prueba (``with sesion_bd() as db``)."""
    if motor_postgres is not None:
        conexion = motor_postgres.connect()
        transaccion = conexion.begin()
        Sesion = sessionmaker(
            bind=conexion,
            autoflush=False,
            join_transaction_mode="create_savepoint",
        )
        with Sesion() as db:
            _sembrar(db, postgres=True)
        yield Sesion
        transaccion.rollback()
        conexion.close()
        return

    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    # SQLite no tiene NOW(); auth_jwt.requerir_api_key lo usa en su consulta.
    event.listen(
        engine,
        "connect",
        lambda con, _: con.create_function(
            "NOW", 0, lambda: datetime.now(timezone.utc).isoformat(" ")
        ),
    )
    Base.metadata.create_all(bind=engine)
    with engine.begin() as con:
        # Tablas del Eq. 2 que no tienen modelo ORM en el central
        con.execute(
            text("CREATE TABLE usuarios (id_usuario INTEGER PRIMARY KEY, nombre TEXT)")
        )
        con.execute(text("""
                CREATE TABLE credenciales_servicio (
                    id_credencial INTEGER PRIMARY KEY AUTOINCREMENT,
                    nombre TEXT, alcance TEXT, activa BOOLEAN,
                    hash_clave TEXT, expira_en TIMESTAMP
                )
                """))
    Sesion = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    with Sesion() as db:
        _sembrar(db, postgres=False)
    yield Sesion
    engine.dispose()


@pytest.fixture()
def cliente(sesion_bd, monkeypatch):
    monkeypatch.setattr(auth_jwt, "JWT_SECRET", os.environ["JWT_SECRETO"])
    monkeypatch.setattr(auth_jwt, "JWT_AUTH_ENABLED", False)

    def _get_db():
        db = sesion_bd()
        try:
            yield db
        finally:
            db.close()

    anterior = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _get_db
    with TestClient(app) as c:
        yield c
    # Restaurar el override de los demás equipos en lugar de borrarlo todo
    if anterior is None:
        app.dependency_overrides.pop(get_db, None)
    else:
        app.dependency_overrides[get_db] = anterior


# Pasar referencia_plantilla=OMITIR quita el campo (pruebas negativas)
OMITIR = object()
REFERENCIA_LOCAL = {"origen": "CATALOGO_LOCAL"}


def datos_evidencia(clave="CORREO", atributos=None, **extra):
    """Cuerpo válido para POST /casos/{id}/evidencias.

    Se puede sobrescribir cualquier campo. ``referencia_plantilla`` va por
    defecto con el catálogo local; con ``OMITIR`` se quita y con ``None``
    se envía null.
    """
    datos = {
        "clave_tipo": clave,
        "atributos": atributos or {"correo": "ventas@boletos-ficticios.example"},
        "fuente": "Biografía del perfil de la red social",
        "herramienta": "Holehe",
        "fecha_obtencion": "2026-11-20T10:30:00Z",
        "referencia_plantilla": dict(REFERENCIA_LOCAL),
    }
    datos.update(extra)
    return {k: v for k, v in datos.items() if v is not OMITIR}


@pytest.fixture()
def crear(cliente):
    """Crea una evidencia en el caso 1 como capturista y devuelve su id."""

    def _crear(clave="CORREO", atributos=None, caso=1, **extra):
        r = cliente.post(
            f"/api/v1/capturista/casos/{caso}/evidencias",
            json=datos_evidencia(clave, atributos, **extra),
            headers=CAPTURISTA,
        )
        assert r.status_code == 201, r.text
        return r.json()["data"]["id_evidencia"]

    return _crear


@pytest.fixture()
def jwt_obligatorio(monkeypatch):
    """Como en el ambiente integrado: JWT_AUTH_ENABLED=true."""
    monkeypatch.setattr(auth_jwt, "JWT_AUTH_ENABLED", True)


@pytest.fixture()
def delegacion_habilitada(monkeypatch):
    """Enciende las consultas delegadas (TRABAJO FUTURO, fuera de la entrega).

    Solo para las pruebas que conservan el comportamiento delegado. En la
    entrega oficial EVIDENCIAS_DELEGACION_HABILITADA=false.
    """
    monkeypatch.setattr(config, "delegacion_habilitada", True)
