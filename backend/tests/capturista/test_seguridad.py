"""RNF de seguridad: sesión válida y rol validado en el backend."""

import time

from app.services.evidencias_seguridad import crear_jwt
from capturista.conftest import (
    CLAVE_EQ9,
    CLAVE_INACTIVA,
    CLAVE_OTRO_ALCANCE,
    ADMIN,
    API_KEY_DEV,
    CAPTURISTA,
    CONSULTOR,
    INVESTIGADOR,
    OTRO_CAPTURISTA,
    datos_evidencia,
)

SECRETO = "secreto-de-pruebas-de-al-menos-32-bytes"
EVIDENCIAS = "/api/v1/capturista/casos/{}/evidencias"

URL_CASOS = "/api/v1/capturista/casos-asignados"


def test_sin_sesion_responde_401(cliente, jwt_obligatorio):
    r = cliente.get(URL_CASOS)
    assert r.status_code == 401
    assert r.json() == {"detail": "Token Bearer requerido"}


def test_cabeceras_de_desarrollo_no_valen_con_jwt_activo(cliente, jwt_obligatorio):
    assert cliente.get(URL_CASOS, headers=CAPTURISTA).status_code == 401


def test_rol_desconocido_responde_403(cliente):
    r = cliente.get(URL_CASOS, headers={"X-Dev-User-Id": "2", "X-Dev-Rol": "HACKER"})
    assert r.status_code == 403


def test_jwt_valido_es_aceptado(cliente, jwt_obligatorio):
    token = crear_jwt(
        {"id_usuario": 2, "rol": "CAPTURISTA", "exp": time.time() + 60},
        SECRETO,
    )
    r = cliente.get(URL_CASOS, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert len(r.json()["data"]) == 4


def test_jwt_con_firma_incorrecta_es_rechazado(cliente):
    token = crear_jwt({"id_usuario": 2, "rol": "CAPTURISTA"}, "otro-secreto")
    r = cliente.get(URL_CASOS, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_jwt_expirado_es_rechazado(cliente):
    token = crear_jwt(
        {"id_usuario": 2, "rol": "CAPTURISTA", "exp": time.time() - 10},
        SECRETO,
    )
    r = cliente.get(URL_CASOS, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Token expirado"


def test_capturista_no_asignado_no_puede_ver_ni_capturar(cliente):
    assert (
        cliente.get(
            "/api/v1/capturista/casos/1/evidencias", headers=OTRO_CAPTURISTA
        ).status_code
        == 403
    )
    r = cliente.post(
        "/api/v1/capturista/casos/1/evidencias",
        json=datos_evidencia(),
        headers=OTRO_CAPTURISTA,
    )
    assert r.status_code == 403


def test_investigador_asignado_lee_pero_no_captura(cliente, crear):
    crear()
    assert (
        cliente.get(
            "/api/v1/capturista/casos/1/evidencias", headers=INVESTIGADOR
        ).status_code
        == 200
    )
    r = cliente.post(
        "/api/v1/capturista/casos/1/evidencias",
        json=datos_evidencia(),
        headers=INVESTIGADOR,
    )
    assert r.status_code == 403


def test_caso_cerrado_no_admite_captura(cliente):
    r = cliente.post(
        "/api/v1/capturista/casos/4/evidencias",
        json=datos_evidencia(),
        headers=CAPTURISTA,
    )
    assert r.status_code == 409


def test_caso_inexistente_responde_404(cliente):
    r = cliente.get("/api/v1/capturista/casos/999/evidencias", headers=CAPTURISTA)
    assert r.status_code == 404


# ---- Reglas acordadas: administrador, estatus, consultor y API Keys ----


def test_administrador_lee_y_captura_sin_asignacion(cliente):
    assert cliente.get(EVIDENCIAS.format(3), headers=ADMIN).status_code == 200
    r = cliente.post(EVIDENCIAS.format(3), json=datos_evidencia(), headers=ADMIN)
    assert r.status_code == 201


def test_en_pausa_y_cerrado_son_solo_lectura_incluso_para_admin(cliente):
    for id_caso in (4, 5):
        for sesion in (CAPTURISTA, ADMIN):
            assert (
                cliente.get(EVIDENCIAS.format(id_caso), headers=sesion).status_code
                == 200
            )
            r = cliente.post(
                EVIDENCIAS.format(id_caso), json=datos_evidencia(), headers=sesion
            )
            assert r.status_code == 409


def test_consultor_no_tiene_acceso_global(cliente):
    assert cliente.get(EVIDENCIAS.format(1), headers=CONSULTOR).status_code == 403
    assert (
        cliente.get("/api/v1/capturista/casos/1/resumen", headers=CONSULTOR).status_code
        == 403
    )


def test_investigador_es_rol_dentro_del_caso(cliente):
    """El usuario 4 entra con rol general CAPTURISTA, pero en el caso 1 es INVESTIGADOR."""
    sesion = {"X-Dev-User-Id": "4", "X-Dev-Rol": "CAPTURISTA"}
    assert cliente.get(EVIDENCIAS.format(1), headers=sesion).status_code == 200
    r = cliente.post(EVIDENCIAS.format(1), json=datos_evidencia(), headers=sesion)
    assert r.status_code == 403


def test_api_key_no_amplia_permisos_del_usuario(cliente, delegacion_habilitada):
    delegada = {**API_KEY_DEV, **INVESTIGADOR}
    assert cliente.get(EVIDENCIAS.format(1), headers=delegada).status_code == 200
    assert cliente.get(EVIDENCIAS.format(3), headers=delegada).status_code == 403


def test_api_key_es_solo_lectura(cliente, delegacion_habilitada):
    delegada = {**API_KEY_DEV, **CAPTURISTA}
    r = cliente.post(EVIDENCIAS.format(1), json=datos_evidencia(), headers=delegada)
    assert r.status_code == 403
    detalle = cliente.get(EVIDENCIAS.format(1), headers=delegada)
    assert detalle.status_code == 200


def test_api_key_solo_lista_y_detalle_de_evidencias(
    cliente, crear, delegacion_habilitada
):
    """Eq. 9 delegado: nada de casos, resumen, grafo, custodia, archivos ni catálogo."""
    delegada = {**API_KEY_DEV, **CAPTURISTA}
    id_ev = crear()
    permitidas = [EVIDENCIAS.format(1), f"/api/v1/capturista/evidencias/{id_ev}"]
    for url in permitidas:
        assert cliente.get(url, headers=delegada).status_code == 200, url
    bloqueadas = [
        URL_CASOS,
        "/api/v1/capturista/casos/1/resumen",
        "/api/v1/capturista/casos/1/grafo",
        "/api/v1/capturista/tipos-entidad",
        f"/api/v1/capturista/evidencias/{id_ev}/custodia",
    ]
    for url in bloqueadas:
        assert cliente.get(url, headers=delegada).status_code == 403, url


def test_consultor_sin_acceso_aunque_tenga_asignacion(cliente, sesion_bd):
    from app.models import AsignacionCaso

    with sesion_bd() as db:
        db.add(
            AsignacionCaso(
                id_caso=1,
                id_usuario=9,
                rol_en_caso="CAPTURISTA",
                id_usuario_asigno=1,
                activo=True,
            )
        )
        db.commit()
    assert cliente.get(EVIDENCIAS.format(1), headers=CONSULTOR).status_code == 403


def test_roles_generales_validos(cliente):
    for rol in ("INVESTIGADOR", "SERVICIO"):
        r = cliente.get(URL_CASOS, headers={"X-Dev-User-Id": "4", "X-Dev-Rol": rol})
        assert r.status_code == 403


def test_casos_asignados_indica_si_puede_capturar(cliente):
    casos = {
        c["id_caso"]: c
        for c in cliente.get(URL_CASOS, headers=CAPTURISTA).json()["data"]
    }
    assert casos[1]["puede_capturar"] and casos[2]["puede_capturar"]
    assert not casos[4]["puede_capturar"] and not casos[5]["puede_capturar"]
    casos = {
        c["id_caso"]: c
        for c in cliente.get(URL_CASOS, headers=INVESTIGADOR).json()["data"]
    }
    assert (
        casos[1]["roles_en_caso"] == ["INVESTIGADOR"] and not casos[1]["puede_capturar"]
    )


def test_administrador_ve_todos_los_casos(cliente):
    casos = cliente.get(URL_CASOS, headers=ADMIN).json()["data"]
    assert {c["id_caso"] for c in casos} == {1, 2, 3, 4, 5}


def test_estadisticas_solo_administrador(cliente):
    assert (
        cliente.get("/api/v1/capturista/estadisticas", headers=ADMIN).status_code == 200
    )
    for sesion in (CAPTURISTA, CONSULTOR):
        assert (
            cliente.get("/api/v1/capturista/estadisticas", headers=sesion).status_code
            == 403
        )


# ---- Segunda revisión de Héctor: consultas delegadas y roles compatibles ----

BASE = "/api/v1/capturista"


def test_api_key_vacia_o_invalida_no_da_acceso(cliente, jwt_obligatorio):
    from app.services.evidencias_seguridad import crear_jwt

    token = {
        "Authorization": "Bearer "
        + crear_jwt({"id_usuario": 2, "rol": "CAPTURISTA"}, SECRETO)
    }
    urls = [EVIDENCIAS.format(1), f"{BASE}/evidencias/1"]
    for clave in ("", "   ", "clave-que-no-existe", CLAVE_INACTIVA, CLAVE_OTRO_ALCANCE):
        for url in urls:
            r = cliente.get(url, headers={**token, "X-API-Key": clave})
            assert r.status_code in (401, 403), (clave, url, r.status_code)
    # La misma sesión sin cabecera X-API-Key sí entra (control)
    assert cliente.get(urls[0], headers=token).status_code == 200


def test_api_key_valida_solo_lista_y_detalle(
    cliente, crear, monkeypatch, delegacion_habilitada
):
    import io

    from app import auth_jwt
    from app.services.evidencias_seguridad import crear_jwt
    from app.services.evidencias_semilla import png_demo

    id_ev = crear("IMAGEN", {"titulo": "Captura ficticia"})
    otra = crear()
    monkeypatch.setattr(auth_jwt, "JWT_AUTH_ENABLED", True)
    archivo = cliente.post(
        f"{BASE}/evidencias/{id_ev}/archivos",
        files={"archivo": ("captura.png", io.BytesIO(png_demo()), "image/png")},
        headers={
            "Authorization": "Bearer "
            + crear_jwt({"id_usuario": 2, "rol": "CAPTURISTA"}, SECRETO)
        },
    ).json()["data"]["id_archivo"]
    for rol, id_usuario in (("CAPTURISTA", 2), ("ADMINISTRADOR", 1)):
        delegada = {
            "Authorization": "Bearer "
            + crear_jwt({"id_usuario": id_usuario, "rol": rol}, SECRETO),
            "X-API-Key": CLAVE_EQ9,
        }
        assert cliente.get(EVIDENCIAS.format(1), headers=delegada).status_code == 200
        assert (
            cliente.get(f"{BASE}/evidencias/{id_ev}", headers=delegada).status_code
            == 200
        )
        lecturas = [
            f"/archivos/{archivo}/descarga",
            f"/archivos/{archivo}/verificacion",
            f"/evidencias/{id_ev}/custodia",
            "/estadisticas",
            "/casos/1/grafo",
            "/casos/1/resumen",
            "/casos-asignados",
            "/tipos-entidad",
            "/tipos-relacion",
            "/etiquetas",
        ]
        for ruta in lecturas:
            r = cliente.get(BASE + ruta, headers=delegada)
            assert r.status_code == 403, (rol, ruta, r.status_code)
        escrituras = [
            ("post", "/casos/1/evidencias", {"json": datos_evidencia()}),
            ("put", f"/evidencias/{id_ev}", {"json": datos_evidencia()}),
            (
                "patch",
                f"/evidencias/{id_ev}/baja",
                {"json": {"motivo": "Prueba de baja"}},
            ),
            (
                "post",
                f"/evidencias/{id_ev}/relaciones",
                {"json": {"id_evidencia_destino": otra, "tipo_relacion": "USA_CORREO"}},
            ),
            ("patch", "/relaciones/1/baja", {"json": {"motivo": "Prueba de baja"}}),
            ("post", f"/evidencias/{id_ev}/etiquetas", {"json": {"nombre": "fraude"}}),
            ("delete", f"/evidencias/{id_ev}/etiquetas/1", {}),
            (
                "post",
                f"/evidencias/{id_ev}/archivos",
                {"files": {"archivo": ("a.png", io.BytesIO(png_demo()), "image/png")}},
            ),
        ]
        for metodo, ruta, extra in escrituras:
            r = getattr(cliente, metodo)(BASE + ruta, headers=delegada, **extra)
            assert r.status_code == 403, (rol, metodo, ruta, r.status_code)


def test_api_key_valida_respeta_asignaciones(
    cliente, jwt_obligatorio, delegacion_habilitada
):
    from app.services.evidencias_seguridad import crear_jwt

    otro = {
        "Authorization": "Bearer "
        + crear_jwt({"id_usuario": 3, "rol": "CAPTURISTA"}, SECRETO)
    }
    id_ev = cliente.post(
        EVIDENCIAS.format(3), json=datos_evidencia(), headers=otro
    ).json()["data"]["id_evidencia"]

    def delegada(id_usuario, rol):
        return {
            "Authorization": "Bearer "
            + crear_jwt({"id_usuario": id_usuario, "rol": rol}, SECRETO),
            "X-API-Key": CLAVE_EQ9,
        }

    # El usuario 2 no tiene asignado el caso 3: ni listado ni detalle
    assert (
        cliente.get(EVIDENCIAS.format(3), headers=delegada(2, "CAPTURISTA")).status_code
        == 403
    )
    assert (
        cliente.get(
            f"{BASE}/evidencias/{id_ev}", headers=delegada(2, "CAPTURISTA")
        ).status_code
        == 403
    )
    # El administrador sí, aunque no tenga asignación
    assert (
        cliente.get(
            EVIDENCIAS.format(3), headers=delegada(1, "ADMINISTRADOR")
        ).status_code
        == 200
    )
    assert (
        cliente.get(
            f"{BASE}/evidencias/{id_ev}", headers=delegada(1, "ADMINISTRADOR")
        ).status_code
        == 200
    )


def test_funciones_de_permiso_rechazan_roles_no_compatibles(sesion_bd):
    import pytest
    from fastapi import HTTPException

    from app.services.evidencias_seguridad import (
        UsuarioActual,
        puede_escribir,
        puede_leer,
        verificar_escritura,
    )
    from app.models import Caso

    with sesion_bd() as db:
        caso = db.get(Caso, 1)
        for rol in ("CONSULTOR", "INVESTIGADOR", "SERVICIO", ""):
            # El usuario 2 tiene asignación CAPTURISTA en el caso 1
            usuario = UsuarioActual(id_usuario=2, rol=rol)
            assert not puede_leer(db, usuario, 1)
            assert not puede_escribir(db, usuario, caso)
            with pytest.raises(HTTPException) as error:
                verificar_escritura(db, usuario, 1)
            assert error.value.status_code == 403
        assert puede_escribir(db, UsuarioActual(id_usuario=2, rol="CAPTURISTA"), caso)
