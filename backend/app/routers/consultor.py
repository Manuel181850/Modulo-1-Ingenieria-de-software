"""Equipo 7 · Módulo Consultor (solo lectura).

El consultor solo ve los casos y campos que el Administrador le autorizó
(tabla permisos_consulta_caso + vistas v_consultor_*). Cada consulta se
registra en bitacora_auditoria con modulo='CONSULTOR'.
Ninguna ruta de este archivo escribe sobre casos ni evidencias.
"""
import ipaddress
import json
from datetime import date, datetime, timedelta, timezone
from typing import Literal, Optional

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth_jwt import JWT_ALGORITHM, JWT_AUTH_ENABLED, JWT_SECRET, _bearer, requerir_roles
from app.database import get_db
from app.services import consultor as svc

router = APIRouter(prefix="/api/v1/consultor", tags=["Consultor (Equipo 7)"])
MODULO = "CONSULTOR"
NO_ENCONTRADO = "Caso no encontrado o sin autorización. Puede solicitar acceso."


# ------------------------------------------------------------------ esquemas
class _Campos(BaseModel):
    @field_validator("campos_solicitados", "campos_visibles", check_fields=False)
    @classmethod
    def _validos(cls, v):
        if v is None:
            return v
        malos = [c for c in v if c not in svc.CAMPOS_AUTORIZABLES]
        if malos:
            raise ValueError(f"Campos no autorizables: {malos}")
        return sorted(set(v))


class SolicitudEntrada(_Campos):
    numero_caso: str
    justificacion: str = Field(min_length=20, max_length=1000)
    campos_solicitados: list[str] = Field(default_factory=lambda: ["titulo", "estatus"])

    @field_validator("numero_caso")
    @classmethod
    def _numero(cls, v: str) -> str:
        v = v.strip().upper()
        if not svc.RE_NUMERO_CASO.match(v):
            raise ValueError("Formato esperado: UDINT-AAAA-NNNN")
        return v

    @field_validator("justificacion")
    @classmethod
    def _sin_html(cls, v: str) -> str:
        if "<" in v or ">" in v:
            raise ValueError("La justificación no puede contener < o >")
        return v.strip()


class ResolucionEntrada(_Campos):
    decision: Literal["APROBAR", "RECHAZAR"]
    motivo: str = Field(min_length=3, max_length=500)
    campos_visibles: Optional[list[str]] = None  # None => los solicitados
    ver_sin_mascara: bool = False
    vigente_hasta: Optional[date] = None


class TokenDevEntrada(BaseModel):
    id_usuario: int = Field(ge=1)


# ----------------------------------------------------------- utilidades
def _ip(request: Request) -> Optional[str]:
    """IP del cliente solo si es válida (la columna ip_origen es INET)."""
    host = request.client.host if request.client else None
    try:
        return str(ipaddress.ip_address(host)) if host else None
    except ValueError:
        return None


def _bitacora(db: Session, id_usuario: Optional[int], accion: str, request: Request,
              numero_caso: Optional[str] = None, id_caso: Optional[int] = None,
              detalle: Optional[dict] = None) -> None:
    """Inserta en la bitácora común. Si el usuario no existe en `usuarios`, se guarda
    id_usuario NULL y el id va en el detalle (para no romper la llave foránea)."""
    det = {"id_usuario_token": id_usuario, **(detalle or {})}
    db.execute(text("""
        INSERT INTO bitacora_auditoria (id_usuario, modulo, accion, entidad, id_entidad, id_caso, detalle, ip_origen)
        VALUES ((SELECT id_usuario FROM usuarios WHERE id_usuario = :u), :m, :a, 'casos', :n, :c,
                CAST(:d AS JSONB), CAST(:ip AS INET))"""),
        {"u": id_usuario, "m": MODULO, "a": accion, "n": numero_caso, "c": id_caso,
         "d": json.dumps(det, ensure_ascii=False, default=str), "ip": _ip(request)})


def _id_desde_payload(payload: dict) -> int:
    try:
        return int(payload.get("id_usuario") or payload.get("sub"))
    except (TypeError, ValueError):
        raise HTTPException(401, "El token no trae el id del usuario")


def _usuario_con_rol(*roles: str):
    """Valida token y rol EN EL BACKEND. A diferencia del modo dev del resto de la
    plataforma, aquí siempre se exige un token real con el rol correcto."""
    def _dep(request: Request, cred: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
             db: Session = Depends(get_db)) -> int:
        if cred is None:
            raise HTTPException(401, "Se requiere iniciar sesión (token Bearer)")
        payload = requerir_roles(["ADMINISTRADOR", "CAPTURISTA", "CONSULTOR", "AUDITOR", "ANALISTA"])(cred)
        id_usuario = _id_desde_payload(payload)
        rol = str(payload.get("rol", "")).upper()
        if rol not in roles:
            _bitacora(db, id_usuario, "ACCESO_DENEGADO", request,
                      detalle={"motivo": "rol_no_permitido", "rol": rol, "ruta": request.url.path})
            db.commit()
            raise HTTPException(403, "Su rol no tiene acceso a esta operación")
        return id_usuario
    return _dep


consultor = _usuario_con_rol("CONSULTOR")
administrador = _usuario_con_rol("ADMINISTRADOR")
auditor = _usuario_con_rol("AUDITOR", "ADMINISTRADOR")


def _fijar_usuario(db: Session, id_usuario: int) -> None:
    # set_config(..., true) = SET LOCAL: vive solo en esta transacción
    db.execute(text("SELECT set_config('app.id_usuario', :u, true)"), {"u": str(id_usuario)})


def _resumen(f) -> dict:
    return {"numero_caso": f["numero_caso"], "titulo": f["titulo"], "estatus": f["estatus"],
            "prioridad": f["prioridad"], "categoria_delito": f["categoria_delito"],
            "vigente_hasta": f["vigente_hasta"]}


# ------------------------------------------------------------------- rutas
@router.get("/casos", summary="Busca entre los casos autorizados por número de caso, persona o entidad")
def buscar_casos(request: Request,
                 numero: Optional[str] = Query(None, description="UDINT-AAAA-NNNN"),
                 persona: Optional[str] = Query(None, description="Nombre o alias (evidencia tipo PERSONA/ALIAS)"),
                 entidad: Optional[str] = Query(None, description="Entidad afectada u organización/dominio/perfil"),
                 db: Session = Depends(get_db), id_usuario: int = Depends(consultor)):
    num = svc.validar_numero_caso(numero) if numero else None
    per = svc.validar_texto(persona, "persona") if persona else None
    ent = svc.validar_texto(entidad, "entidad") if entidad else None
    cond, params = [], {}
    if num:
        cond.append("c.numero_caso = :num"); params["num"] = num
    if per:
        cond.append("""EXISTS (SELECT 1 FROM v_consultor_evidencias e WHERE e.id_caso = c.id_caso
                       AND e.tipo_clave IN ('PERSONA', 'ALIAS')
                       AND (e.valor_principal ILIKE :per ESCAPE '\\' OR e.atributos->>'alias' ILIKE :per ESCAPE '\\'))""")
        params["per"] = svc.patron_like(per)
    if ent:
        cond.append("""(c.entidad_afectada ILIKE :ent ESCAPE '\\' OR EXISTS (
                       SELECT 1 FROM v_consultor_evidencias e WHERE e.id_caso = c.id_caso
                       AND e.tipo_clave IN ('ORGANIZACION', 'DOMINIO', 'PERFIL_RED_SOCIAL')
                       AND e.valor_principal ILIKE :ent ESCAPE '\\'))""")
        params["ent"] = svc.patron_like(ent)
    criterio = "; ".join(f"{k}={v}" for k, v in (("numero", num), ("persona", per), ("entidad", ent)) if v) or "listado"
    _fijar_usuario(db, id_usuario)
    filas = db.execute(text(f"SELECT * FROM v_consultor_casos c WHERE {' AND '.join(cond) or 'TRUE'} "
                            "ORDER BY c.numero_caso LIMIT 50"), params).mappings().all()
    res = [_resumen(f) for f in filas]
    _bitacora(db, id_usuario, "CONSULTA", request, numero_caso=num,
              detalle={"criterio": criterio, "resultados": [r["numero_caso"] for r in res]})
    db.commit()
    return res


def _ficha(db: Session, id_usuario: int, numero: str, request: Request, tipo: str) -> dict:
    num = svc.validar_numero_caso(numero)
    _fijar_usuario(db, id_usuario)
    c = db.execute(text("SELECT * FROM v_consultor_casos WHERE numero_caso = :n"), {"n": num}).mappings().first()
    if c is None:
        _bitacora(db, id_usuario, "ACCESO_DENEGADO", request, numero_caso=num,
                  detalle={"tipo": tipo, "motivo": "sin_permiso_o_inexistente"})
        db.commit()
        raise HTTPException(404, NO_ENCONTRADO)
    campos = list(c["campos_visibles"])
    ficha = {"numero_caso": c["numero_caso"], "campos_visibles": campos,
             "datos_enmascarados": not c["ver_sin_mascara"], "vigente_hasta": c["vigente_hasta"]}
    ficha.update({k: c[k] for k in svc.CAMPOS_CASO if k in campos})
    sensible = False
    if "evidencia" in campos:
        evs = [dict(e) for e in db.execute(text(
            "SELECT tipo_clave, tipo, valor_principal, atributos, fuente, herramienta, fecha_obtencion "
            "FROM v_consultor_evidencias WHERE id_caso = :id ORDER BY id_evidencia"), {"id": c["id_caso"]}).mappings()]
        if c["ver_sin_mascara"]:
            sensible = any(e["tipo_clave"] in ("TELEFONO", "CORREO") for e in evs)
        else:
            evs = [svc.enmascarar_evidencia(e) for e in evs]
        ficha["evidencia"] = evs
    _bitacora(db, id_usuario, "CONSULTA_SENSIBLE" if sensible else "CONSULTA", request,
              numero_caso=num, id_caso=c["id_caso"], detalle={"tipo": tipo, "campos": campos})
    db.commit()
    return ficha


@router.get("/casos/{numero}", summary="Ficha restringida (solo campos autorizados) y enmascarada")
def ver_caso(numero: str, request: Request, db: Session = Depends(get_db), id_usuario: int = Depends(consultor)):
    return _ficha(db, id_usuario, numero, request, "ficha")


@router.get("/casos/{numero}/ficha.pdf", response_class=Response,
            responses={200: {"content": {"application/pdf": {}}}},
            summary="Ficha de consulta en PDF con marca de agua del usuario")
def descargar_ficha(numero: str, request: Request, db: Session = Depends(get_db),
                    id_usuario: int = Depends(consultor)):
    f = _ficha(db, id_usuario, numero, request, "descarga_pdf")
    return Response(svc.generar_ficha_pdf(f, id_usuario), media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="ficha_{f["numero_caso"]}.pdf"', "Cache-Control": "no-store"})


SQL_SOL = """SELECT id_solicitud, id_usuario, numero_caso, justificacion, campos_solicitados, estado,
                    fecha_solicitud, fecha_resolucion, motivo_resolucion FROM solicitudes_acceso_caso"""


@router.post("/solicitudes", status_code=201, summary="Solicita acceso a un caso")
def crear_solicitud(datos: SolicitudEntrada, request: Request, db: Session = Depends(get_db),
                    id_usuario: int = Depends(consultor)):
    try:
        fila = db.execute(text("""INSERT INTO solicitudes_acceso_caso (id_usuario, numero_caso, justificacion, campos_solicitados)
                                  VALUES (:u, :n, :j, :c) RETURNING id_solicitud"""),
                          {"u": id_usuario, "n": datos.numero_caso, "j": datos.justificacion,
                           "c": datos.campos_solicitados}).first()
    except IntegrityError as e:
        db.rollback()
        if "uk_sol_pendiente" in str(e.orig):
            raise HTTPException(409, "Ya tiene una solicitud pendiente para ese caso")
        raise HTTPException(422, "Su usuario no está registrado en la plataforma")
    _bitacora(db, id_usuario, "SOLICITUD_ACCESO", request, numero_caso=datos.numero_caso,
              detalle={"id_solicitud": fila.id_solicitud, "campos": datos.campos_solicitados})
    db.commit()
    return dict(db.execute(text(SQL_SOL + " WHERE id_solicitud = :i"), {"i": fila.id_solicitud}).mappings().first())


@router.get("/solicitudes/mias", summary="Mis solicitudes de acceso")
def mis_solicitudes(db: Session = Depends(get_db), id_usuario: int = Depends(consultor)):
    return [dict(r) for r in db.execute(text(SQL_SOL + " WHERE id_usuario = :u ORDER BY id_solicitud DESC"),
                                        {"u": id_usuario}).mappings()]


@router.get("/notificaciones", summary="Solicitudes resueltas en los últimos 30 días")
def notificaciones(db: Session = Depends(get_db), id_usuario: int = Depends(consultor)):
    filas = db.execute(text("""SELECT numero_caso, estado, motivo_resolucion, fecha_resolucion FROM solicitudes_acceso_caso
                               WHERE id_usuario = :u AND estado <> 'PENDIENTE'
                                 AND fecha_resolucion > now() - interval '30 days'
                               ORDER BY fecha_resolucion DESC"""), {"u": id_usuario}).mappings().all()
    return [{"tipo": f["estado"], "fecha": f["fecha_resolucion"],
             "mensaje": f"Su solicitud para el caso {f['numero_caso']} fue "
                        f"{'aprobada' if f['estado'] == 'APROBADA' else 'rechazada'}: {f['motivo_resolucion']}"}
            for f in filas]


# ---- Interfaz para el Administrador ----
@router.get("/admin/solicitudes", summary="[Administrador] Lista solicitudes de acceso")
def listar_solicitudes(estado: Literal["PENDIENTE", "APROBADA", "RECHAZADA"] = "PENDIENTE",
                       db: Session = Depends(get_db), _: int = Depends(administrador)):
    return [dict(r) for r in db.execute(text(SQL_SOL + " WHERE estado = :e ORDER BY fecha_solicitud"),
                                        {"e": estado}).mappings()]


@router.post("/admin/solicitudes/{id_solicitud}/resolver", summary="[Administrador] Aprueba o rechaza una solicitud")
def resolver_solicitud(id_solicitud: int, datos: ResolucionEntrada, request: Request,
                       db: Session = Depends(get_db), id_admin: int = Depends(administrador)):
    s = db.execute(text("SELECT * FROM solicitudes_acceso_caso WHERE id_solicitud = :i FOR UPDATE"),
                   {"i": id_solicitud}).mappings().first()
    if s is None:
        raise HTTPException(404, "Solicitud no encontrada")
    if s["estado"] != "PENDIENTE":
        raise HTTPException(409, "La solicitud ya fue resuelta")
    id_caso = None
    if datos.decision == "APROBAR":
        id_caso = db.execute(text("SELECT id_caso FROM casos WHERE numero_caso = :n"),
                             {"n": s["numero_caso"]}).scalar()
        if id_caso is None:
            raise HTTPException(422, "El caso solicitado no existe; rechace la solicitud")
        db.execute(text("""
            INSERT INTO permisos_consulta_caso (id_usuario, id_caso, campos_visibles, ver_sin_mascara, vigente_hasta, id_usuario_otorgo)
            VALUES (:u, :c, :campos, :vsm, :vh, (SELECT id_usuario FROM usuarios WHERE id_usuario = :adm))
            ON CONFLICT (id_usuario, id_caso) DO UPDATE SET campos_visibles = EXCLUDED.campos_visibles,
                ver_sin_mascara = EXCLUDED.ver_sin_mascara, vigente_hasta = EXCLUDED.vigente_hasta,
                id_usuario_otorgo = EXCLUDED.id_usuario_otorgo, fecha_otorgado = now()"""),
            {"u": s["id_usuario"], "c": id_caso, "campos": datos.campos_visibles or list(s["campos_solicitados"]),
             "vsm": datos.ver_sin_mascara, "vh": datos.vigente_hasta, "adm": id_admin})
    nuevo = "APROBADA" if datos.decision == "APROBAR" else "RECHAZADA"
    db.execute(text("""UPDATE solicitudes_acceso_caso SET estado = :e, fecha_resolucion = now(), motivo_resolucion = :m,
                       id_usuario_resolvio = (SELECT id_usuario FROM usuarios WHERE id_usuario = :adm)
                       WHERE id_solicitud = :i"""), {"e": nuevo, "m": datos.motivo, "adm": id_admin, "i": id_solicitud})
    _bitacora(db, id_admin, "RESOLVER_SOLICITUD", request, numero_caso=s["numero_caso"], id_caso=id_caso,
              detalle={"id_solicitud": id_solicitud, "decision": nuevo})
    db.commit()
    return dict(db.execute(text(SQL_SOL + " WHERE id_solicitud = :i"), {"i": id_solicitud}).mappings().first())


# ---- Interfaz para el Equipo 8 (reportes de auditoría) ----
@router.get("/auditoria/consultas", summary="[Auditor/Administrador · Eq. 8] Bitácora del Módulo Consultor")
def bitacora_consultas(desde: Optional[datetime] = None, hasta: Optional[datetime] = None,
                       id_usuario: Optional[int] = None,
                       caso: Optional[str] = Query(None, pattern=r"^UDINT-\d{4}-\d{3,6}$"),
                       limite: int = Query(200, ge=1, le=1000),
                       db: Session = Depends(get_db), _: int = Depends(auditor)):
    cond, p = ["modulo = 'CONSULTOR'"], {"lim": limite}
    if desde:
        cond.append("fecha_evento >= :desde"); p["desde"] = desde
    if hasta:
        cond.append("fecha_evento <= :hasta"); p["hasta"] = hasta
    if id_usuario:
        cond.append("(id_usuario = :uid OR (detalle->>'id_usuario_token')::INT = :uid)"); p["uid"] = id_usuario
    if caso:
        cond.append("id_entidad = :caso"); p["caso"] = caso
    return [dict(r) for r in db.execute(text(
        "SELECT id_bitacora, fecha_evento, id_usuario, accion, id_entidad AS numero_caso, id_caso, detalle, "
        f"CAST(ip_origen AS TEXT) AS ip_origen FROM bitacora_auditoria WHERE {' AND '.join(cond)} "
        "ORDER BY fecha_evento DESC, id_bitacora DESC LIMIT :lim"), p).mappings()]


# ---- Solo desarrollo, mientras el Equipo 2 entrega el login ----
@router.post("/dev/token", summary="[Solo desarrollo] Token de consultor de prueba",
             description="Disponible únicamente con JWT_AUTH_ENABLED=false.")
def token_desarrollo(datos: TokenDevEntrada):
    if JWT_AUTH_ENABLED:
        raise HTTPException(404, "No disponible")
    ahora = datetime.now(timezone.utc)
    token = jwt.encode({"sub": str(datos.id_usuario), "id_usuario": datos.id_usuario, "rol": "CONSULTOR",
                        "iat": ahora, "exp": ahora + timedelta(minutes=30)}, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return {"access_token": token, "token_type": "bearer", "rol": "CONSULTOR", "id_usuario": datos.id_usuario}
