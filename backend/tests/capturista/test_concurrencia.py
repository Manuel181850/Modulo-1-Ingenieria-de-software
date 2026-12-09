"""Concurrencia entre escrituras de evidencia y cambios del caso (solo PostgreSQL).

verificar_escritura toma un bloqueo compartido (FOR SHARE) sobre el caso y la
asignación. Con dos conexiones independientes (fixture ``bd_concurrencia``)
se comprueba que:

* mientras se escribe evidencia, otro módulo no puede cerrar el caso ni
  revocar la asignación (su UPDATE espera);
* si otro módulo ya está cambiando el caso, la escritura espera y no lee un
  estatus viejo.

Se ejecutan con EQ04_TEST_POSTGRES_URL (ver conftest.py).
"""

import pytest
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.services.evidencias_seguridad import UsuarioActual, verificar_escritura

ID_CASO = 2  # ABIERTO, usuario 2 asignado como CAPTURISTA (conftest.CASOS)
CAPTURISTA = UsuarioActual(id_usuario=2, rol="CAPTURISTA")
ESPERA_CORTA = "500ms"


def _otro_modulo(motor, sql):
    """UPDATE desde otra conexión, esperando como máximo ESPERA_CORTA."""
    with motor.connect() as con:
        con.execute(text(f"SET lock_timeout = '{ESPERA_CORTA}'"))
        con.execute(text(sql), {"c": ID_CASO, "u": CAPTURISTA.id_usuario})
        con.commit()


def test_no_se_cierra_el_caso_mientras_se_escribe(bd_concurrencia):
    cerrar = "UPDATE casos SET estatus = 'CERRADO' WHERE id_caso = :c"
    with Session(bd_concurrencia) as escritura:
        verificar_escritura(escritura, CAPTURISTA, ID_CASO)  # transacción abierta
        with pytest.raises(OperationalError, match="lock"):
            _otro_modulo(bd_concurrencia, cerrar)
        escritura.commit()  # termina la escritura y libera el bloqueo

    _otro_modulo(bd_concurrencia, cerrar)
    with Session(bd_concurrencia) as escritura, pytest.raises(HTTPException) as error:
        verificar_escritura(escritura, CAPTURISTA, ID_CASO)
    assert error.value.status_code == 409


def test_no_se_revoca_la_asignacion_mientras_se_escribe(bd_concurrencia):
    revocar = (
        "UPDATE asignaciones_caso SET activo = FALSE "
        "WHERE id_caso = :c AND id_usuario = :u"
    )
    with Session(bd_concurrencia) as escritura:
        verificar_escritura(escritura, CAPTURISTA, ID_CASO)
        with pytest.raises(OperationalError, match="lock"):
            _otro_modulo(bd_concurrencia, revocar)
        escritura.rollback()

    _otro_modulo(bd_concurrencia, revocar)
    with Session(bd_concurrencia) as escritura, pytest.raises(HTTPException) as error:
        verificar_escritura(escritura, CAPTURISTA, ID_CASO)
    assert error.value.status_code == 403


def test_la_escritura_espera_si_otro_modulo_esta_cambiando_el_caso(bd_concurrencia):
    with bd_concurrencia.connect() as otro:
        otro.execute(
            text("UPDATE casos SET estatus = 'EN PAUSA' WHERE id_caso = :c"),
            {"c": ID_CASO},
        )  # sin commit todavía
        with Session(bd_concurrencia) as escritura:
            escritura.execute(text(f"SET lock_timeout = '{ESPERA_CORTA}'"))
            with pytest.raises(OperationalError, match="lock"):
                verificar_escritura(escritura, CAPTURISTA, ID_CASO)
        otro.commit()

    with Session(bd_concurrencia) as escritura, pytest.raises(HTTPException) as error:
        verificar_escritura(escritura, CAPTURISTA, ID_CASO)
    assert error.value.status_code == 409  # ya ve el estatus nuevo


def test_bd_concurrencia_tiene_limites_de_tiempo(bd_concurrencia):
    with bd_concurrencia.connect() as con:
        assert con.execute(text("SHOW lock_timeout")).scalar() == "5s"
        assert con.execute(text("SHOW statement_timeout")).scalar() == "30s"
