import threading
from typing import Optional
from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.auth_jwt import requerir_roles
from app.database import get_db
from app.models import BitacoraAuditoria, HerramientaOsint, MaterialReferencia
from app.schemas_herramientas import (
    HerramientaCreate,
    HerramientaResponse,
    HerramientaUpdate,
    MaterialReferenciaCreate,
    MaterialReferenciaResponse,
    PaginacionHerramientas,
    RecomendacionResponse,
)
from app.services.catalogo_osint import (
    cargar_catalogo_inicial_si_vacio,
    decodificar_csv,
    importar_csv_herramientas,
    recomendar_por_entidad,
)

_siembra_lock = threading.Lock()
_siembra_lista = False


def asegurar_catalogo_inicial(db: Session = Depends(get_db)) -> None:
    """Siembra el catálogo una sola vez por proceso, en la primera petición al módulo."""
    global _siembra_lista
    if _siembra_lista:
        return
    with _siembra_lock:  # las peticiones paralelas esperan aquí
        if _siembra_lista:
            return
        try:
            cargar_catalogo_inicial_si_vacio(db)  # incluye commit
            _siembra_lista = True
        except Exception as exc:
            db.rollback()
            print(f"[herramientas] No se pudo sembrar el catálogo: {exc}")


router = APIRouter(
    prefix="/api/v1/herramientas",
    tags=["Herramientas y Referencias"],
    dependencies=[Depends(asegurar_catalogo_inicial)],
)

USUARIO_ADMIN = Depends(requerir_roles(["ADMINISTRADOR"]))
USUARIO_AUTENTICADO = Depends(
    requerir_roles(["ADMINISTRADOR", "CAPTURISTA", "CONSULTOR", "ANALISTA"])
)


def _auditar(
    db: Session,
    usuario: dict,
    tipo_evento: str,
    tabla_afectada: str,
    id_registro: Optional[int],
    descripcion: str,
    request: Optional[Request] = None,
) -> None:
    ip = request.client.host if (request and request.client) else None
    id_usr = int(usuario.get("id_usuario") or 1)
    db.add(
        BitacoraAuditoria(
            id_usuario=id_usr,
            tipo_evento=tipo_evento,
            tabla_afectada=tabla_afectada,
            id_registro=id_registro,
            direccion_ip=ip,
            descripcion=descripcion,
        )
    )


@router.get("", response_model=dict)
def listar_herramientas(
    q: Optional[str] = Query(None, min_length=1),
    categoria: Optional[str] = Query(None),
    tipo_dato: Optional[str] = Query(None),
    modelo_costo: Optional[str] = Query(None),
    incluir_inactivas: bool = Query(False),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _usuario: dict = USUARIO_AUTENTICADO,
):
    query = db.query(HerramientaOsint)

    if not incluir_inactivas:
        query = query.filter(HerramientaOsint.activa.is_(True))
    if categoria:
        query = query.filter(HerramientaOsint.categoria.ilike(categoria.strip()))
    if tipo_dato:
        query = query.filter(
            HerramientaOsint.tipo_dato_entrada.ilike(f"%{tipo_dato.strip()}%")
        )
    if modelo_costo:
        query = query.filter(HerramientaOsint.modelo_costo == modelo_costo)
    if q:
        patron = f"%{q.strip()}%"
        query = query.filter(
            or_(
                HerramientaOsint.nombre.ilike(patron),
                HerramientaOsint.descripcion.ilike(patron),
                HerramientaOsint.tipo_dato_entrada.ilike(patron),
                HerramientaOsint.categoria.ilike(patron),
            )
        )

    total = query.count()
    items = (
        query.order_by(HerramientaOsint.nombre.asc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )
    paginado = PaginacionHerramientas(
        total=total,
        page=page,
        limit=limit,
        data=[HerramientaResponse.model_validate(i) for i in items],
    )
    return {
        "ok": True,
        "data": paginado.model_dump(),
        "mensaje": "Catálogo OSINT obtenido correctamente",
    }


@router.get("/categorias", response_model=dict)
def listar_categorias(
    db: Session = Depends(get_db),
    _usuario: dict = USUARIO_AUTENTICADO,
):
    filas = (
        db.query(HerramientaOsint.categoria)
        .filter(HerramientaOsint.activa.is_(True))
        .distinct()
        .order_by(HerramientaOsint.categoria.asc())
        .all()
    )
    return {
        "ok": True,
        "data": [f[0] for f in filas],
        "mensaje": "Categorías obtenidas correctamente",
    }


@router.get("/recomendaciones", response_model=dict)
def obtener_recomendaciones(
    tipo_entidad: str = Query(..., min_length=2),
    db: Session = Depends(get_db),
    _usuario: dict = USUARIO_AUTENTICADO,
):
    categorias, herramientas = recomendar_por_entidad(db, tipo_entidad)
    payload = RecomendacionResponse(
        tipo_entidad=tipo_entidad,
        categorias_asociadas=categorias,
        total=len(herramientas),
        data=[HerramientaResponse.model_validate(h) for h in herramientas],
    )
    return {
        "ok": True,
        "data": payload.model_dump(),
        "mensaje": "Recomendaciones generadas correctamente",
    }


@router.get("/materiales", response_model=dict)
def listar_materiales_referencia(
    tipo_material: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    _usuario: dict = USUARIO_AUTENTICADO,
):
    query = db.query(MaterialReferencia)
    if tipo_material:
        query = query.filter(MaterialReferencia.tipo_material == tipo_material.upper())
    materiales = query.order_by(MaterialReferencia.fecha_creacion.desc()).all()
    return {
        "ok": True,
        "data": [
            MaterialReferenciaResponse.model_validate(m).model_dump() for m in materiales
        ],
        "mensaje": "Materiales de referencia obtenidos correctamente",
    }


@router.post("/materiales", response_model=dict, status_code=status.HTTP_201_CREATED)
def crear_material_referencia(
    payload: MaterialReferenciaCreate,
    request: Request,
    db: Session = Depends(get_db),
    usuario: dict = USUARIO_ADMIN,
):
    id_usr = int(usuario.get("id_usuario") or 1)
    nuevo = MaterialReferencia(
        titulo=payload.titulo.strip(),
        tipo_material=payload.tipo_material,
        descripcion=payload.descripcion.strip(),
        url_o_ruta=payload.url_o_ruta.strip(),
        categoria_relacionada=(
            payload.categoria_relacionada.strip()
            if payload.categoria_relacionada
            else None
        ),
        id_usuario_creador=id_usr,
    )
    db.add(nuevo)
    db.flush()

    _auditar(
        db=db,
        usuario=usuario,
        tipo_evento="CREAR_MATERIAL_REFERENCIA",
        tabla_afectada="materiales_referencia",
        id_registro=nuevo.id_material,
        descripcion=f"Se agregó material de referencia: {nuevo.titulo}",
        request=request,
    )
    db.commit()
    db.refresh(nuevo)

    return {
        "ok": True,
        "data": MaterialReferenciaResponse.model_validate(nuevo).model_dump(),
        "mensaje": "Material de referencia registrado correctamente",
    }


@router.get("/{id_herramienta}", response_model=dict)
def obtener_ficha_herramienta(
    id_herramienta: int,
    request: Request,
    db: Session = Depends(get_db),
    usuario: dict = USUARIO_AUTENTICADO,
):
    herramienta = (
        db.query(HerramientaOsint)
        .filter(HerramientaOsint.id_herramienta == id_herramienta)
        .first()
    )
    if not herramienta:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Herramienta no encontrada",
        )

    _auditar(
        db=db,
        usuario=usuario,
        tipo_evento="CONSULTA_FICHA_HERRAMIENTA",
        tabla_afectada="herramientas_osint",
        id_registro=herramienta.id_herramienta,
        descripcion=f"Consulta de ficha de herramienta: {herramienta.nombre}",
        request=request,
    )
    db.commit()

    return {
        "ok": True,
        "data": HerramientaResponse.model_validate(herramienta).model_dump(),
        "mensaje": "Ficha de herramienta obtenida correctamente",
    }


@router.post("", response_model=dict, status_code=status.HTTP_201_CREATED)
def crear_herramienta(
    payload: HerramientaCreate,
    request: Request,
    db: Session = Depends(get_db),
    usuario: dict = USUARIO_ADMIN,
):
    existente = (
        db.query(HerramientaOsint)
        .filter(HerramientaOsint.nombre.ilike(payload.nombre.strip()))
        .first()
    )
    if existente:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe una herramienta con ese nombre",
        )

    nueva = HerramientaOsint(
        nombre=payload.nombre.strip(),
        descripcion=payload.descripcion.strip(),
        categoria=payload.categoria.strip(),
        url=payload.url.strip(),
        tipo_dato_entrada=payload.tipo_dato_entrada.strip(),
        modelo_costo=payload.modelo_costo,
        notas_uso_etico_legal=payload.notas_uso_etico_legal.strip(),
        activa=True,
    )
    db.add(nueva)
    db.flush()

    _auditar(
        db=db,
        usuario=usuario,
        tipo_evento="ALTA_HERRAMIENTA",
        tabla_afectada="herramientas_osint",
        id_registro=nueva.id_herramienta,
        descripcion=f"Alta de herramienta OSINT: {nueva.nombre}",
        request=request,
    )
    db.commit()
    db.refresh(nueva)

    return {
        "ok": True,
        "data": HerramientaResponse.model_validate(nueva).model_dump(),
        "mensaje": "Herramienta registrada correctamente",
    }


@router.put("/{id_herramienta}", response_model=dict)
def editar_herramienta(
    id_herramienta: int,
    payload: HerramientaUpdate,
    request: Request,
    db: Session = Depends(get_db),
    usuario: dict = USUARIO_ADMIN,
):
    herramienta = (
        db.query(HerramientaOsint)
        .filter(HerramientaOsint.id_herramienta == id_herramienta)
        .first()
    )
    if not herramienta:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Herramienta no encontrada",
        )

    datos = payload.model_dump(exclude_unset=True)
    for campo, valor in datos.items():
        if isinstance(valor, str):
            valor = valor.strip()
        setattr(herramienta, campo, valor)

    db.flush()
    _auditar(
        db=db,
        usuario=usuario,
        tipo_evento="EDICION_HERRAMIENTA",
        tabla_afectada="herramientas_osint",
        id_registro=herramienta.id_herramienta,
        descripcion=f"Edición de herramienta OSINT: {herramienta.nombre}",
        request=request,
    )
    db.commit()
    db.refresh(herramienta)

    return {
        "ok": True,
        "data": HerramientaResponse.model_validate(herramienta).model_dump(),
        "mensaje": "Herramienta actualizada correctamente",
    }


@router.delete("/{id_herramienta}", response_model=dict)
def eliminar_herramienta(
    id_herramienta: int,
    request: Request,
    db: Session = Depends(get_db),
    usuario: dict = USUARIO_ADMIN,
):
    herramienta = (
        db.query(HerramientaOsint)
        .filter(HerramientaOsint.id_herramienta == id_herramienta)
        .first()
    )
    if not herramienta:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Herramienta no encontrada",
        )

    herramienta.activa = False
    db.flush()
    _auditar(
        db=db,
        usuario=usuario,
        tipo_evento="BAJA_HERRAMIENTA",
        tabla_afectada="herramientas_osint",
        id_registro=herramienta.id_herramienta,
        descripcion=f"Baja lógica de herramienta OSINT: {herramienta.nombre}",
        request=request,
    )
    db.commit()

    return {
        "ok": True,
        "data": {"id_herramienta": herramienta.id_herramienta, "activa": False},
        "mensaje": "Herramienta dada de baja correctamente",
    }


@router.post("/importar-csv", response_model=dict)
async def importar_csv(
    request: Request,
    archivo: UploadFile = File(...),
    actualizar_existentes: bool = Query(False),
    db: Session = Depends(get_db),
    usuario: dict = USUARIO_ADMIN,
):
    if not (archivo.filename or "").lower().endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El archivo debe tener extensión .csv",
        )

    contenido = decodificar_csv(await archivo.read())
    try:
        resumen = importar_csv_herramientas(
            db, contenido, actualizar_existentes=actualizar_existentes
        )
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error al procesar CSV: {exc}",
        ) from exc

    try:
        _auditar(
            db=db,
            usuario=usuario,
            tipo_evento="IMPORTACION_CSV_HERRAMIENTAS",
            tabla_afectada="herramientas_osint",
            id_registro=None,
            descripcion=f"Importación CSV ({archivo.filename}): {resumen}",
            request=request,
        )
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"No se pudo guardar la importación: {exc}",
        ) from exc

    return {
        "ok": True,
        "data": resumen,
        "mensaje": "CSV procesado correctamente",
    }