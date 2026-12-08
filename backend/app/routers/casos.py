from datetime import datetime, timezone
from typing import Dict, Iterable, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.auth_jwt import obtener_usuario_actual, requerir_roles
from app.database import get_db
from app.models import (
    AsignacionCaso,
    BitacoraAuditoria,
    Caso,
    HistorialEstatusCaso,
)
from app.schemas import (
    AsignacionCreate,
    AsignacionResponse,
    CasoCreate,
    CasoDetalle,
    CasoUpdate,
    CasoUpdateEstatus,
    EstatusTipo,
    PaginacionCasos,
    PrioridadTipo,
)

router = APIRouter(prefix="/api/v1/casos", tags=["Casos"])

TRANSICIONES_ESTATUS_PERMITIDAS = {
    "ABIERTO": {"EN INVESTIGACION", "CERRADO"},
    "EN INVESTIGACION": {"EN PAUSA", "CERRADO"},
    "EN PAUSA": {"EN INVESTIGACION"},
    "CERRADO": {"ABIERTO", "EN INVESTIGACION"},
}


def _generar_siguiente_folio(db: Session) -> str:
    anio = datetime.now(timezone.utc).year
    dialecto = db.bind.dialect.name if db.bind is not None else ""
    if dialecto == "postgresql":
        siguiente_num = db.execute(
            text("SELECT nextval('seq_casos_folio')")
        ).scalar_one()
    else:
        ultimo_caso = db.query(Caso).order_by(Caso.id_caso.desc()).first()
        siguiente_num = (ultimo_caso.id_caso + 1) if ultimo_caso else 1
    return f"UDINT-{anio}-{siguiente_num:04d}"


def _obtener_conteo_evidencias(
    db: Session, ids_casos: Iterable[int]
) -> Dict[int, int]:
    ids_lista = list({int(i) for i in ids_casos if i is not None})
    if not ids_lista:
        return {}

    placeholders = ", ".join(f":id_{idx}" for idx in range(len(ids_lista)))
    params = {f"id_{idx}": val for idx, val in enumerate(ids_lista)}

    try:
        filas = db.execute(
            text(
                f"""
                SELECT id_caso, COUNT(*) AS total
                FROM evidencias
                WHERE activo = TRUE AND id_caso IN ({placeholders})
                GROUP BY id_caso
                """
            ),
            params,
        ).all()
        return {int(fila[0]): int(fila[1]) for fila in filas}
    except SQLAlchemyError:
        return {}


def _registrar_auditoria(
    db: Session,
    id_usuario: int,
    tipo_evento: str,
    tabla_afectada: str,
    id_registro: Optional[int],
    descripcion: str,
    request: Optional[Request] = None,
) -> None:
    ip = request.client.host if (request and request.client) else None
    evento = BitacoraAuditoria(
        id_usuario=id_usuario,
        tipo_evento=tipo_evento,
        tabla_afectada=tabla_afectada,
        id_registro=id_registro,
        direccion_ip=ip,
        descripcion=descripcion,
    )
    db.add(evento)


@router.post("", response_model=CasoDetalle, status_code=status.HTTP_201_CREATED)
def crear_caso(
    payload: CasoCreate,
    request: Request,
    db: Session = Depends(get_db),
    usuario_actual: dict = Depends(requerir_roles(["ADMINISTRADOR"])),
):
    id_usuario = int(usuario_actual["id_usuario"])
    folio = _generar_siguiente_folio(db)

    nuevo_caso = Caso(
        numero_caso=folio,
        titulo=payload.titulo,
        descripcion=payload.descripcion,
        entidad_afectada=payload.entidad_afectada,
        categoria_delito=payload.categoria_delito,
        prioridad=payload.prioridad,
        estatus="ABIERTO",
        id_usuario_creador=id_usuario,
    )
    db.add(nuevo_caso)
    db.flush()

    historial_inicial = HistorialEstatusCaso(
        id_caso=nuevo_caso.id_caso,
        estatus_anterior=None,
        estatus_nuevo="ABIERTO",
        motivo_cambio="Apertura inicial del caso",
        id_usuario_modifico=id_usuario,
    )
    db.add(historial_inicial)

    _registrar_auditoria(
        db=db,
        id_usuario=id_usuario,
        tipo_evento="CREACION_CASO",
        tabla_afectada="casos",
        id_registro=nuevo_caso.id_caso,
        descripcion=f"Se registró el caso {folio}: {nuevo_caso.titulo}",
        request=request,
    )

    db.commit()
    db.refresh(nuevo_caso)
    nuevo_caso.evidencias_count = 0
    return nuevo_caso


@router.get("", response_model=PaginacionCasos)
def listar_casos(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    estatus: Optional[EstatusTipo] = None,
    prioridad: Optional[PrioridadTipo] = None,
    categoria_delito: Optional[str] = None,
    id_usuario: Optional[int] = None,
    db: Session = Depends(get_db),
    _: dict = Depends(obtener_usuario_actual),
):
    query = db.query(Caso)

    if estatus:
        query = query.filter(Caso.estatus == estatus)
    if prioridad:
        query = query.filter(Caso.prioridad == prioridad)
    if categoria_delito:
        query = query.filter(Caso.categoria_delito.ilike(f"%{categoria_delito}%"))
    if id_usuario:
        query = query.join(AsignacionCaso).filter(
            AsignacionCaso.id_usuario == id_usuario,
            AsignacionCaso.activo.is_(True),
        )

    total = query.count()
    offset = (page - 1) * limit
    casos = (
        query.order_by(Caso.fecha_apertura.desc()).offset(offset).limit(limit).all()
    )

    conteos = _obtener_conteo_evidencias(db, [c.id_caso for c in casos])
    for c in casos:
        c.evidencias_count = conteos.get(c.id_caso, 0)

    return PaginacionCasos(total=total, page=page, limit=limit, data=casos)


@router.get("/{numero_caso}", response_model=CasoDetalle)
def obtener_caso_por_folio(
    numero_caso: str,
    db: Session = Depends(get_db),
    _: dict = Depends(obtener_usuario_actual),
):
    caso = db.query(Caso).filter(Caso.numero_caso == numero_caso).first()
    if not caso:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró el caso con folio {numero_caso}",
        )

    conteos = _obtener_conteo_evidencias(db, [caso.id_caso])
    caso.evidencias_count = conteos.get(caso.id_caso, 0)
    return caso


@router.patch("/{id_caso}", response_model=CasoDetalle)
def actualizar_caso(
    id_caso: int,
    payload: CasoUpdate,
    request: Request,
    db: Session = Depends(get_db),
    usuario_actual: dict = Depends(requerir_roles(["ADMINISTRADOR"])),
):
    caso = db.query(Caso).filter(Caso.id_caso == id_caso).first()
    if not caso:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Caso no encontrado",
        )

    datos_actualizados = payload.model_dump(exclude_unset=True)
    if not datos_actualizados:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No se enviaron campos para actualizar",
        )

    campos_modificados = []
    for campo, valor in datos_actualizados.items():
        if getattr(caso, campo) != valor:
            setattr(caso, campo, valor)
            campos_modificados.append(campo)

    if campos_modificados:
        id_usuario = int(usuario_actual["id_usuario"])
        _registrar_auditoria(
            db=db,
            id_usuario=id_usuario,
            tipo_evento="EDICION_CASO",
            tabla_afectada="casos",
            id_registro=caso.id_caso,
            descripcion=(
                f"Se actualizaron metadatos del caso {caso.numero_caso} "
                f"({', '.join(campos_modificados)})"
            ),
            request=request,
        )
        db.commit()
        db.refresh(caso)

    conteos = _obtener_conteo_evidencias(db, [caso.id_caso])
    caso.evidencias_count = conteos.get(caso.id_caso, 0)
    return caso


@router.patch("/{id_caso}/estatus", response_model=CasoDetalle)
def actualizar_estatus_caso(
    id_caso: int,
    payload: CasoUpdateEstatus,
    request: Request,
    db: Session = Depends(get_db),
    usuario_actual: dict = Depends(requerir_roles(["ADMINISTRADOR"])),
):
    caso = db.query(Caso).filter(Caso.id_caso == id_caso).first()
    if not caso:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Caso no encontrado",
        )

    if caso.estatus == payload.estatus_nuevo:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"El caso ya se encuentra en estatus {payload.estatus_nuevo}",
        )

    permitidos = TRANSICIONES_ESTATUS_PERMITIDAS.get(caso.estatus, set())
    if payload.estatus_nuevo not in permitidos:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Transición de estatus no permitida: "
                f"{caso.estatus} -> {payload.estatus_nuevo}"
            ),
        )

    if (
        caso.estatus == "ABIERTO"
        and payload.estatus_nuevo == "EN INVESTIGACION"
    ):
        asignados_activos = (
            db.query(AsignacionCaso)
            .filter(
                AsignacionCaso.id_caso == id_caso,
                AsignacionCaso.activo.is_(True),
            )
            .count()
        )
        if asignados_activos == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Se requiere al menos 1 usuario activo asignado para pasar a EN INVESTIGACION",
            )

    id_usuario = int(usuario_actual["id_usuario"])
    estatus_anterior = caso.estatus
    caso.estatus = payload.estatus_nuevo
    if payload.estatus_nuevo == "CERRADO":
        caso.fecha_cierre = datetime.now(timezone.utc)
    else:
        caso.fecha_cierre = None

    registro_historial = HistorialEstatusCaso(
        id_caso=caso.id_caso,
        estatus_anterior=estatus_anterior,
        estatus_nuevo=payload.estatus_nuevo,
        motivo_cambio=payload.motivo_cambio,
        id_usuario_modifico=id_usuario,
    )
    db.add(registro_historial)

    _registrar_auditoria(
        db=db,
        id_usuario=id_usuario,
        tipo_evento="CAMBIO_ESTATUS",
        tabla_afectada="casos",
        id_registro=caso.id_caso,
        descripcion=(
            f"Caso {caso.numero_caso} cambió de {estatus_anterior} a {payload.estatus_nuevo}"
        ),
        request=request,
    )

    db.commit()
    db.refresh(caso)

    conteos = _obtener_conteo_evidencias(db, [caso.id_caso])
    caso.evidencias_count = conteos.get(caso.id_caso, 0)
    return caso


@router.post(
    "/{id_caso}/asignaciones",
    response_model=AsignacionResponse,
    status_code=status.HTTP_201_CREATED,
)
def asignar_usuario_caso(
    id_caso: int,
    payload: AsignacionCreate,
    request: Request,
    db: Session = Depends(get_db),
    usuario_actual: dict = Depends(requerir_roles(["ADMINISTRADOR"])),
):
    caso = db.query(Caso).filter(Caso.id_caso == id_caso).first()
    if not caso:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Caso no encontrado",
        )

    existente = (
        db.query(AsignacionCaso)
        .filter(
            AsignacionCaso.id_caso == id_caso,
            AsignacionCaso.id_usuario == payload.id_usuario,
            AsignacionCaso.rol_en_caso == payload.rol_en_caso,
            AsignacionCaso.activo.is_(True),
        )
        .first()
    )
    if existente:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El usuario ya tiene una asignación activa con ese rol en este caso",
        )

    id_usuario_asigno = int(usuario_actual["id_usuario"])
    nueva_asignacion = AsignacionCaso(
        id_caso=id_caso,
        id_usuario=payload.id_usuario,
        rol_en_caso=payload.rol_en_caso,
        id_usuario_asigno=id_usuario_asigno,
        activo=True,
    )
    db.add(nueva_asignacion)
    db.flush()

    _registrar_auditoria(
        db=db,
        id_usuario=id_usuario_asigno,
        tipo_evento="ASIGNACION_CASO",
        tabla_afectada="asignaciones_caso",
        id_registro=nueva_asignacion.id_asignacion,
        descripcion=(
            f"Se asignó usuario {payload.id_usuario} ({payload.rol_en_caso}) al caso {caso.numero_caso}"
        ),
        request=request,
    )

    db.commit()
    db.refresh(nueva_asignacion)
    return nueva_asignacion


@router.delete(
    "/{id_caso}/asignaciones/{id_usuario}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def desasignar_usuario_caso(
    id_caso: int,
    id_usuario: int,
    request: Request,
    db: Session = Depends(get_db),
    usuario_actual: dict = Depends(requerir_roles(["ADMINISTRADOR"])),
):
    caso = db.query(Caso).filter(Caso.id_caso == id_caso).first()
    if not caso:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Caso no encontrado",
        )

    asignaciones = (
        db.query(AsignacionCaso)
        .filter(
            AsignacionCaso.id_caso == id_caso,
            AsignacionCaso.id_usuario == id_usuario,
            AsignacionCaso.activo.is_(True),
        )
        .all()
    )
    if not asignaciones:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontró una asignación activa para ese usuario en el caso",
        )

    for asig in asignaciones:
        asig.activo = False

    id_usuario_actual = int(usuario_actual["id_usuario"])
    _registrar_auditoria(
        db=db,
        id_usuario=id_usuario_actual,
        tipo_evento="DESASIGNACION_CASO",
        tabla_afectada="asignaciones_caso",
        id_registro=id_caso,
        descripcion=(
            f"Se desasignó usuario {id_usuario} del caso {caso.numero_caso}"
        ),
        request=request,
    )

    db.commit()
    return None