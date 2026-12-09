"""RF-04.04: archivos con hash SHA-256, validación y acceso sin URL pública."""

import hashlib
import io
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session, lazyload, sessionmaker

from app.database import get_db
from app.main import app
from app.models import BitacoraAuditoria
from app.routers import archivos_evidencia as rutas_archivos

from app.services.evidencias_config import config
from app.models_evidencias import ArchivoEvidencia, Evidencia, MovimientoCustodia
from app.services.evidencias_semilla import png_demo
from app.services import evidencias_almacenamiento as almacenamiento
from capturista.conftest import CAPTURISTA, OTRO_CAPTURISTA, datos_evidencia

BASE = "/api/v1/capturista"
PNG = png_demo()
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"


def subir(cliente, id_ev, nombre, contenido, headers=CAPTURISTA):
    return cliente.post(
        f"{BASE}/evidencias/{id_ev}/archivos",
        files={"archivo": (nombre, io.BytesIO(contenido), "application/octet-stream")},
        headers=headers,
    )


def test_carga_calcula_sha256(cliente, crear):
    id_ev = crear("IMAGEN", {"titulo": "Captura"})
    r = subir(cliente, id_ev, "captura.png", PNG)
    assert r.status_code == 201, r.text
    data = r.json()["data"]
    assert data["hash_sha256"] == hashlib.sha256(PNG).hexdigest()
    assert data["tamano_bytes"] == len(PNG)
    assert data["tipo_mime"] == "image/png"
    detalle = cliente.get(f"{BASE}/evidencias/{id_ev}", headers=CAPTURISTA).json()[
        "data"
    ]
    assert detalle["pendiente_archivo"] is False and len(detalle["archivos"]) == 1


def test_descarga_requiere_sesion_y_entrega_mismo_contenido(
    cliente, crear, monkeypatch
):
    id_ev = crear("DOCUMENTO", {"titulo": "Acta"})
    id_archivo = subir(cliente, id_ev, "acta.pdf", PDF).json()["data"]["id_archivo"]
    url = f"{BASE}/archivos/{id_archivo}/descarga"
    from app import auth_jwt

    monkeypatch.setattr(auth_jwt, "JWT_AUTH_ENABLED", True)
    assert cliente.get(url).status_code == 401
    monkeypatch.setattr(auth_jwt, "JWT_AUTH_ENABLED", False)
    assert cliente.get(url, headers=OTRO_CAPTURISTA).status_code == 403
    r = cliente.get(url, headers=CAPTURISTA)
    assert r.status_code == 200
    assert r.content == PDF
    assert r.headers["x-hash-sha256"] == hashlib.sha256(PDF).hexdigest()


def test_detecta_archivo_alterado_y_bloquea_descarga(cliente, crear, sesion_bd):
    id_ev = crear("DOCUMENTO", {"titulo": "Acta"})
    id_archivo = subir(cliente, id_ev, "acta.pdf", PDF).json()["data"]["id_archivo"]
    with sesion_bd() as db:
        clave = db.get(ArchivoEvidencia, id_archivo).clave_almacenamiento
    ruta = almacenamiento.ruta_archivo(clave)
    ruta.write_bytes(PDF + b"alterado")

    verif = cliente.get(
        f"{BASE}/archivos/{id_archivo}/verificacion", headers=CAPTURISTA
    )
    assert verif.json()["data"]["integro"] is False
    r = cliente.get(f"{BASE}/archivos/{id_archivo}/descarga", headers=CAPTURISTA)
    assert r.status_code == 409
    acciones = [
        m["accion"]
        for m in cliente.get(
            f"{BASE}/evidencias/{id_ev}/custodia", headers=CAPTURISTA
        ).json()["data"]
    ]
    assert acciones.count("VERIFICACION_HASH") == 2


def test_verificacion_de_archivo_integro(cliente, crear):
    id_ev = crear("DOCUMENTO", {"titulo": "Acta"})
    id_archivo = subir(cliente, id_ev, "acta.pdf", PDF).json()["data"]["id_archivo"]
    data = cliente.get(
        f"{BASE}/archivos/{id_archivo}/verificacion", headers=CAPTURISTA
    ).json()["data"]
    assert data["integro"] is True and data["hash_actual"] == data["hash_registrado"]


def test_rechaza_extension_no_permitida(cliente, crear):
    id_ev = crear("DOCUMENTO", {"titulo": "Programa"})
    assert subir(cliente, id_ev, "virus.exe", b"MZ\x90\x00").status_code == 415


def test_rechaza_contenido_que_no_coincide_con_extension(cliente, crear):
    id_ev = crear("DOCUMENTO", {"titulo": "Falso PDF"})
    assert subir(cliente, id_ev, "falso.pdf", b"esto no es un pdf").status_code == 415


def test_imagen_solo_acepta_imagenes(cliente, crear):
    id_ev = crear("IMAGEN", {"titulo": "Captura"})
    assert subir(cliente, id_ev, "doc.pdf", PDF).status_code == 415


def test_respeta_tamano_maximo(cliente, crear, monkeypatch):
    monkeypatch.setattr(config, "max_archivo_mb", 1)
    id_ev = crear("DOCUMENTO", {"titulo": "Grande"})
    grande = b"%PDF" + b"0" * (1024 * 1024 + 10)
    assert subir(cliente, id_ev, "grande.pdf", grande).status_code == 413
    # No deja archivos a medias en el almacenamiento
    assert not list(config.almacen_dir.rglob("*.parcial"))


def test_archivo_vacio_es_rechazado(cliente, crear):
    id_ev = crear("DOCUMENTO", {"titulo": "Vacío"})
    assert subir(cliente, id_ev, "vacio.txt", b"").status_code == 422


def test_nombre_de_archivo_no_permite_recorrer_rutas(cliente, crear, sesion_bd):
    id_ev = crear("DOCUMENTO", {"titulo": "Ruta"})
    r = subir(cliente, id_ev, "../../etc/notas.txt", b"texto simple")
    assert r.status_code == 201
    assert r.json()["data"]["nombre_original"] == "notas.txt"
    with sesion_bd() as db:
        clave = db.query(ArchivoEvidencia).one().clave_almacenamiento
    assert ".." not in clave and clave.startswith("caso_1/")


def _archivos_fisicos():
    return {p for p in config.almacen_dir.rglob("*") if p.is_file()}


def _estado_carga(sesion_bd, id_ev):
    with sesion_bd() as db:
        return (
            db.get(Evidencia, id_ev).version,
            db.query(ArchivoEvidencia).filter_by(id_evidencia=id_ev).count(),
            db.query(MovimientoCustodia).filter_by(id_evidencia=id_ev).count(),
            db.query(BitacoraAuditoria).filter_by(
                accion="CARGAR_ARCHIVO_EVIDENCIA", id_entidad=str(id_ev)
            ).count(),
        )


def test_carga_conserva_version_y_custodia(cliente, crear, sesion_bd):
    id_ev = crear("PERSONA", {"nombre_completo": "Persona ficticia"})
    url = f"{BASE}/evidencias/{id_ev}"
    r = cliente.put(url, json={"notas": "Cambio ficticio", "motivo": "Prueba de versión"}, headers=CAPTURISTA)
    assert r.status_code == 200, r.text
    with sesion_bd() as db:
        anterior = db.get(Evidencia, id_ev).fecha_ultima_modificacion
    for nombre in ("primero.txt", "segundo.txt"):
        r = subir(cliente, id_ev, nombre, b"Prueba de carga")
        assert r.status_code == 201, r.text
    assert _estado_carga(sesion_bd, id_ev) == (2, 2, 4, 2)
    with sesion_bd() as db:
        ev = db.get(Evidencia, id_ev)
        assert ev.fecha_ultima_modificacion == anterior
        movimientos = db.query(MovimientoCustodia).filter_by(id_evidencia=id_ev).order_by(MovimientoCustodia.id_movimiento).all()
        assert [(m.accion, m.version) for m in movimientos] == [
            ("ALTA", 1), ("MODIFICACION", 2), ("CARGA_ARCHIVO", 2), ("CARGA_ARCHIVO", 2)
        ]


@pytest.mark.parametrize("fase", ["custodia", "respuesta", "commit_rechazado"])
def test_carga_compensa_fallo_confirmado(cliente, crear, sesion_bd, monkeypatch, fase):
    id_ev = crear("DOCUMENTO", {"titulo": "Compensación"})
    # Un archivo previo no debe ser eliminado por el fallo de una segunda carga.
    previo = subir(cliente, id_ev, "previo.txt", b"Conservar")
    assert previo.status_code == 201, previo.text
    estado = _estado_carga(sesion_bd, id_ev)
    fisicos = _archivos_fisicos()
    original = rutas_archivos.registrar_movimiento

    def fallar_custodia(db, *args, **kwargs):
        original(db, *args, **kwargs)
        db.flush()
        raise RuntimeError("Fallo simulado de custodia")

    def fallar(*args, **kwargs):
        raise RuntimeError("Fallo simulado de respuesta")

    def rechazar_commit(*args, **kwargs):
        raise IntegrityError("commit", {}, Exception("Rechazo simulado de BD"))

    with monkeypatch.context() as m:
        if fase == "custodia":
            m.setattr(rutas_archivos, "registrar_movimiento", fallar_custodia)
        elif fase == "respuesta":
            m.setattr(rutas_archivos, "ok", fallar)
        else:
            m.setattr(Session, "commit", rechazar_commit)
        with pytest.raises((RuntimeError, IntegrityError)):
            subir(cliente, id_ev, "fallo.txt", b"No persistir")
    assert _estado_carga(sesion_bd, id_ev) == estado
    assert _archivos_fisicos() == fisicos
    r = cliente.get(f"{BASE}/archivos/{previo.json()['data']['id_archivo']}/descarga", headers=CAPTURISTA)
    assert r.status_code == 200 and r.content == b"Conservar"


def test_carga_no_deja_archivo_si_falla_chmod(cliente, crear, sesion_bd, monkeypatch):
    id_ev = crear("DOCUMENTO", {"titulo": "Permisos"})
    estado = _estado_carga(sesion_bd, id_ev)
    fisicos = _archivos_fisicos()

    def fallar(*args, **kwargs):
        raise OSError("Fallo simulado de chmod")

    with monkeypatch.context() as m:
        m.setattr(almacenamiento.os, "chmod", fallar)
        with pytest.raises(OSError):
            subir(cliente, id_ev, "permisos.txt", b"Prueba")
    assert _estado_carga(sesion_bd, id_ev) == estado
    assert _archivos_fisicos() == fisicos


def test_carga_commit_incierto_no_borra_archivo_confirmado(cliente, crear, sesion_bd, monkeypatch):
    id_ev = crear("DOCUMENTO", {"titulo": "Commit incierto"})
    commit_real = Session.commit

    def commit_y_fallo(db):
        commit_real(db)
        raise RuntimeError("Fallo simulado después de confirmar")

    with monkeypatch.context() as m:
        m.setattr(Session, "commit", commit_y_fallo)
        with pytest.raises(RuntimeError):
            subir(cliente, id_ev, "confirmado.txt", b"Archivo confirmado")
    with sesion_bd() as db:
        registro = db.query(ArchivoEvidencia).filter_by(id_evidencia=id_ev).one()
        assert almacenamiento.ruta_archivo(registro.clave_almacenamiento).read_bytes() == b"Archivo confirmado"
    assert _estado_carga(sesion_bd, id_ev) == (1, 1, 2, 1)


@pytest.fixture()
def entorno_pg_archivos(bd_concurrencia, monkeypatch):
    import os
    from app import auth_jwt

    sesiones = sessionmaker(bind=bd_concurrencia, autoflush=False)
    monkeypatch.setattr(auth_jwt, "JWT_SECRET", os.environ["JWT_SECRETO"])
    monkeypatch.setattr(auth_jwt, "JWT_AUTH_ENABLED", False)

    def _get_db():
        with sesiones() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, _get_db)
    with TestClient(app) as cliente:
        r = cliente.post(f"{BASE}/casos/1/evidencias", json=datos_evidencia(), headers=CAPTURISTA)
        assert r.status_code == 201, r.text
        yield cliente, r.json()["data"]["id_evidencia"], sesiones


def test_pg_carga_bloquea_evidencia_hasta_commit(entorno_pg_archivos, monkeypatch):
    cliente, id_ev, sesiones = entorno_pg_archivos
    listo, continuar = Event(), Event()
    original = rutas_archivos.registrar_movimiento

    def pausar(*args, **kwargs):
        listo.set()
        if not continuar.wait(10):
            raise RuntimeError("Tiempo agotado en prueba de carga")
        return original(*args, **kwargs)

    monkeypatch.setattr(rutas_archivos, "registrar_movimiento", pausar)
    with ThreadPoolExecutor(max_workers=1) as pool:
        futuro = pool.submit(subir, cliente, id_ev, "concurrente.txt", b"Prueba")
        try:
            assert listo.wait(10), "No llegó a custodia"
            with sesiones() as db:
                with pytest.raises(DBAPIError) as error:
                    db.query(Evidencia).options(lazyload("*")).filter_by(id_evidencia=id_ev).with_for_update(nowait=True).one()
                assert getattr(error.value.orig, "sqlstate", None) == "55P03"
                db.rollback()
        finally:
            continuar.set()
        respuesta = futuro.result(timeout=15)
    assert respuesta.status_code == 201, respuesta.text
    assert _estado_carga(sesiones, id_ev) == (1, 1, 2, 1)


def test_pg_carga_revalida_despues_de_baja(entorno_pg_archivos, monkeypatch):
    cliente, id_ev, sesiones = entorno_pg_archivos
    listo, continuar = Event(), Event()
    original = rutas_archivos.bloquear_evidencia_escritura

    def pausar(db, usuario, eid):
        # Precargar la fila en la sesión de carga para reproducir estado obsoleto.
        inicial = db.get(Evidencia, eid)
        assert inicial.activo
        listo.set()
        if not continuar.wait(10):
            raise RuntimeError("Tiempo agotado en prueba de baja")
        return original(db, usuario, eid)

    monkeypatch.setattr(rutas_archivos, "bloquear_evidencia_escritura", pausar)
    fisicos = _archivos_fisicos()
    with ThreadPoolExecutor(max_workers=1) as pool:
        futuro = pool.submit(subir, cliente, id_ev, "rechazado.txt", b"Prueba")
        try:
            assert listo.wait(10), "No llegó a la barrera"
            r = cliente.patch(f"{BASE}/evidencias/{id_ev}/baja",
                              json={"motivo": "Baja ficticia concurrente"}, headers=CAPTURISTA)
            assert r.status_code == 200, r.text
        finally:
            continuar.set()
        respuesta = futuro.result(timeout=15)
    assert respuesta.status_code == 409, respuesta.text
    assert _estado_carga(sesiones, id_ev) == (2, 0, 2, 0)
    assert _archivos_fisicos() == fisicos
