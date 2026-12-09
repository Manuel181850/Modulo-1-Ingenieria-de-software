"""Cadena de custodia (RF-04.05) y bitácora de auditoría común (RNF).

Cada alta o cambio de una evidencia deja un movimiento en cap_cadena_custodia
(tabla de solo inserción) y un evento en bitacora_auditoria del Equipo 1.
"""

from datetime import date, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.models import BitacoraAuditoria
from app.models_evidencias import Evidencia, MovimientoCustodia
from app.services.evidencias_seguridad import UsuarioActual

MODULO = "CAPTURISTA"


def _json(valor: Any) -> Any:
    if isinstance(valor, dict):
        return {k: _json(v) for k, v in valor.items()}
    if isinstance(valor, list):
        return [_json(v) for v in valor]
    if isinstance(valor, (datetime, date)):
        return valor.isoformat()
    return valor


def registrar_bitacora(
    db: Session,
    usuario: UsuarioActual,
    accion: str,
    entidad: str,
    id_entidad: Any = None,
    id_caso: int | None = None,
    detalle: dict | None = None,
    ip: str | None = None,
) -> None:
    """La IP se toma de ``usuario.ip`` (firma definitiva A27).

    ``ip`` se acepta solo por compatibilidad con llamadas anteriores; si se
    pasa, tiene prioridad. Se puede retirar cuando nadie lo envíe.
    """
    db.add(
        BitacoraAuditoria(
            id_usuario=usuario.id_usuario,
            modulo=MODULO,
            accion=accion,
            entidad=entidad,
            id_entidad=None if id_entidad is None else str(id_entidad),
            id_caso=id_caso,
            detalle=_json(detalle) if detalle else None,
            ip_origen=ip or usuario.ip,
        )
    )


def registrar_movimiento(
    db: Session,
    evidencia: Evidencia,
    accion: str,
    usuario: UsuarioActual,
    anteriores: dict | None = None,
    nuevos: dict | None = None,
    motivo: str | None = None,
    accion_bitacora: str | None = None,
    ip: str | None = None,
) -> MovimientoCustodia:
    """La IP se toma de ``usuario.ip``; ``ip`` solo por compatibilidad (A27)."""
    movimiento = MovimientoCustodia(
        id_evidencia=evidencia.id_evidencia,
        accion=accion,
        version=evidencia.version,
        datos_anteriores=_json(anteriores) if anteriores else None,
        datos_nuevos=_json(nuevos) if nuevos else None,
        motivo=motivo,
        id_usuario=usuario.id_usuario,
        ip_origen=ip or usuario.ip,
    )
    db.add(movimiento)
    registrar_bitacora(
        db,
        usuario,
        accion_bitacora or f"{accion}_EVIDENCIA",
        "evidencias",
        evidencia.id_evidencia,
        evidencia.id_caso,
        {"version": evidencia.version, "motivo": motivo} if motivo else None,
        ip=ip,
    )
    return movimiento


def foto_evidencia(evidencia: Evidencia) -> dict:
    """Estado de los campos editables, para guardar antes y después."""
    return {
        "valor_principal": evidencia.valor_principal,
        "atributos": dict(evidencia.atributos or {}),
        "fuente": evidencia.fuente,
        "herramienta": evidencia.herramienta,
        "fecha_obtencion": evidencia.fecha_obtencion,
        "notas": evidencia.notas,
    }


def diferencias(antes: dict, despues: dict) -> tuple[dict, dict]:
    claves = [k for k in despues if _json(antes.get(k)) != _json(despues.get(k))]
    return {k: antes.get(k) for k in claves}, {k: despues.get(k) for k in claves}
