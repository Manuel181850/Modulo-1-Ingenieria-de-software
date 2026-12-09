"""API que el Equipo 4 provee a los Equipos 3 y 8 (y lectura para 5, 7, 9 y 10)."""

import io

from app.services.evidencias_semilla import png_demo
from capturista.conftest import CAPTURISTA, ADMIN

BASE = "/api/v1/capturista"


def test_resumen_por_caso_para_equipo_3(cliente, crear):
    persona = crear("PERSONA", {"nombre_completo": "Persona Ficticia"})
    correo = crear()
    crear()
    cliente.post(
        f"{BASE}/evidencias/{persona}/relaciones",
        json={"id_evidencia_destino": correo, "tipo_relacion": "USA_CORREO"},
        headers=CAPTURISTA,
    )
    r = cliente.get(f"{BASE}/casos/1/resumen", headers=ADMIN)
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["total_evidencias"] == 3
    assert data["total_relaciones"] == 1
    assert data["por_tipo_entidad"][0] == {
        "clave": "CORREO",
        "tipo": "Correo electrónico",
        "cantidad": 2,
    }
    assert data["capturistas"] == [2]


def test_estadisticas_con_formato_del_equipo_8(cliente, crear):
    imagen = crear("IMAGEN", {"titulo": "Captura"})
    cliente.post(
        f"{BASE}/evidencias/{imagen}/archivos",
        files={"archivo": ("c.png", io.BytesIO(png_demo()), "image/png")},
        headers=CAPTURISTA,
    )
    crear()
    r = cliente.get(f"{BASE}/estadisticas", headers=ADMIN)
    body = r.json()
    assert body["ok"] is True
    assert body["data"]["total_evidencias"] == 2
    assert {"tipo", "cantidad"} == set(body["data"]["por_tipo_entidad"][0])
    formato = body["data"]["por_formato_archivo"]
    assert formato == [
        {"formato": "image/png", "cantidad": 1, "tamano_total_bytes": len(png_demo())}
    ]
    capturista = body["data"]["por_capturista"][0]
    assert capturista == {
        "id_capturista": 2,
        "nombre": "Capturista Ficticio",
        "capturas": 2,
        "archivos_sha256": 1,
    }


def test_estadisticas_restringidas_por_rol(cliente):
    assert cliente.get(f"{BASE}/estadisticas", headers=CAPTURISTA).status_code == 403


def test_servicio_lee_evidencia_de_cualquier_caso(cliente, crear):
    crear()
    r = cliente.get(f"{BASE}/casos/1/evidencias", headers=ADMIN)
    assert r.status_code == 200 and r.json()["data"]["total"] == 1


def test_health(cliente):
    assert cliente.get("/health").json()["status"] == "ok"


def test_respuestas_siguen_la_guia_de_estilos(cliente):
    body = cliente.get(f"{BASE}/tipos-entidad", headers=CAPTURISTA).json()
    assert set(body) == {"ok", "data", "mensaje"}
    error = cliente.post(
        f"{BASE}/casos/1/evidencias", json={"fuente": 1}, headers=CAPTURISTA
    ).json()
    # Errores con el formato estándar de FastAPI, como el resto del backend
    assert set(error) == {"detail"} and isinstance(error["detail"], list)


# ---- Correcciones de la revisión de Héctor (puntos 4 y 5) ----


def test_resumen_solo_cuenta_relaciones_con_ambos_extremos_activos(cliente, crear):
    from capturista.conftest import ADMIN

    persona = crear("PERSONA", {"nombre_completo": "Persona Ficticia"})
    correo = crear()
    r = cliente.post(
        f"{BASE}/evidencias/{persona}/relaciones",
        json={"id_evidencia_destino": correo, "tipo_relacion": "USA_CORREO"},
        headers=CAPTURISTA,
    )
    assert r.status_code == 201
    resumen = lambda: cliente.get(
        f"{BASE}/casos/1/resumen", headers=ADMIN
    ).json()[  # noqa: E731
        "data"
    ]["total_relaciones"]
    assert resumen() == 1
    baja = cliente.patch(
        f"{BASE}/evidencias/{correo}/baja",
        json={"motivo": "Registro duplicado de prueba"},
        headers=CAPTURISTA,
    )
    assert baja.status_code == 200, baja.text
    assert resumen() == 0


def test_estadisticas_incluyen_a_quien_solo_cargo_archivos(cliente, crear):
    import io

    from app.services.evidencias_semilla import png_demo
    from capturista.conftest import ADMIN

    id_ev = crear("IMAGEN", {"titulo": "Captura ficticia"})
    r = cliente.post(
        f"{BASE}/evidencias/{id_ev}/archivos",
        files={"archivo": ("captura.png", io.BytesIO(png_demo()), "image/png")},
        headers=ADMIN,
    )
    assert r.status_code == 201, r.text
    stats = cliente.get(f"{BASE}/estadisticas", headers=ADMIN).json()["data"]
    por_usuario = {c["id_capturista"]: c for c in stats["por_capturista"]}
    assert por_usuario[1]["capturas"] == 0 and por_usuario[1]["archivos_sha256"] == 1
    assert por_usuario[2]["archivos_sha256"] == 0


def test_estadisticas_validan_y_respetan_rango_de_fechas(cliente, crear):
    from datetime import datetime, timedelta

    from app.services.evidencias_config import config
    from capturista.conftest import ADMIN

    crear()
    hoy = datetime.now(config.zona_horaria).date()
    url = f"{BASE}/estadisticas"
    total = lambda **p: cliente.get(url, params=p, headers=ADMIN).json()[
        "data"
    ][  # noqa: E731
        "total_evidencias"
    ]
    assert total(desde=hoy.isoformat(), hasta=hoy.isoformat()) >= 1
    assert total(desde=(hoy + timedelta(days=1)).isoformat()) == 0
    assert total(hasta=(hoy - timedelta(days=1)).isoformat()) == 0
    r = cliente.get(
        url,
        params={
            "desde": hoy.isoformat(),
            "hasta": (hoy - timedelta(days=1)).isoformat(),
        },
        headers=ADMIN,
    )
    assert r.status_code == 422


def test_resumen_no_cuenta_relaciones_con_evidencias_de_otro_caso(
    cliente, crear, sesion_bd
):
    from capturista.conftest import ADMIN
    from app.models_evidencias import RelacionEvidencia

    propia = crear()
    ajena = crear(caso=2)  # el usuario 2 también captura en el caso 2
    with sesion_bd() as db:  # la API no lo permite; se simula un dato inconsistente
        db.add(
            RelacionEvidencia(
                id_evidencia_origen=propia,
                id_evidencia_destino=ajena,
                tipo_relacion="USA_CORREO",
                id_usuario=2,
                activo=True,
            )
        )
        db.commit()
    resumen = cliente.get(f"{BASE}/casos/1/resumen", headers=ADMIN).json()["data"]
    assert resumen["total_relaciones"] == 0


def test_estadisticas_usan_nombre_de_usuario_o_respaldo(cliente, crear, sesion_bd):
    from sqlalchemy import text

    from capturista.conftest import ADMIN

    crear()
    stats = cliente.get(f"{BASE}/estadisticas", headers=ADMIN).json()["data"]
    assert stats["por_capturista"][0]["nombre"] == "Capturista Ficticio"
    with sesion_bd() as db:  # usuario sin nombre (solo posible en SQLite)
        if db.get_bind().dialect.name != "sqlite":
            return  # en PostgreSQL usuarios.nombre es NOT NULL (Eq. 2)
        db.execute(text("UPDATE usuarios SET nombre = NULL WHERE id_usuario = 2"))
        db.commit()
    stats = cliente.get(f"{BASE}/estadisticas", headers=ADMIN).json()["data"]
    assert stats["por_capturista"][0]["nombre"] == "Usuario #2"
