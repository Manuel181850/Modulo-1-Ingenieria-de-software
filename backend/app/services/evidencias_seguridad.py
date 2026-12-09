"""Sesión, rol y permisos del Módulo Capturista.

Reutiliza la interfaz común de ``app/auth_jwt.py`` (Equipo 1) mientras el
Equipo 2 publica la definitiva:

* Usuario: ``auth_jwt.obtener_usuario_actual`` (Bearer HS256 con JWT_SECRET;
  con JWT_AUTH_ENABLED=false acepta X-Dev-User-Id y X-Dev-Rol).
* Consultas delegadas (``X-API-Key``): FUERA DEL ALCANCE DE ENTREGA.
  Apagadas por defecto (EVIDENCIAS_DELEGACION_HABILITADA=false): cualquier
  ``X-API-Key`` recibe 403 después de autenticar al usuario. El código se
  conserva como trabajo futuro, sin afirmar que sea una integración
  homologada con E9 o E10. Si se enciende, la clave se valida con
  ``auth_jwt.requerir_api_key("evidencias:leer")`` y los permisos siguen
  siendo los del usuario del JWT (nunca se amplían ni permiten escribir).
* Precedencia: primero se autentica el JWT (401 si falta o es inválido,
  aunque venga X-API-Key); después se aplican rol, delegación y permisos.
* Un JWT marcado como delegado (ver ``es_jwt_delegado``) nunca se acepta
  como sesión humana ordinaria.

Reglas de negocio acordadas en el equipo:

* Roles generales: ADMINISTRADOR, CAPTURISTA y CONSULTOR. INVESTIGADOR es un
  rol dentro del caso (asignaciones_caso.rol_en_caso) y SERVICIO no existe.
* ADMINISTRADOR: acceso global sin asignación.
* CONSULTOR: sin acceso a esta API, aunque tenga asignación (el Eq. 7 lee
  con su propia vista y permisos).
* Lectura: asignación activa en el caso con cualquier rol_en_caso.
* Consulta delegada (X-API-Key, p. ej. Eq. 9): solo listado y detalle de
  evidencias, con los permisos del usuario del JWT.
* Escritura: ADMINISTRADOR o asignación activa como CAPTURISTA, y solo en
  casos ABIERTO o EN INVESTIGACION. EN PAUSA y CERRADO son de solo lectura,
  incluso para administradores.
"""

import base64
import hashlib
import hmac
import ipaddress
import json
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app import auth_jwt
from app.database import get_db
from app.models import AsignacionCaso, Caso
from app.services.evidencias_config import config

ROLES_GENERALES = {"ADMINISTRADOR", "CAPTURISTA", "CONSULTOR"}
ROLES_CON_ACCESO = {"ADMINISTRADOR", "CAPTURISTA"}
# Únicas rutas que acepta una consulta delegada con X-API-Key.
RUTAS_DELEGADAS = {
    "/api/v1/capturista/casos/{id_caso}/evidencias",
    "/api/v1/capturista/evidencias/{id_evidencia}",
}
ESTATUS_ESCRITURA = {"ABIERTO", "EN INVESTIGACION"}

# Marcas de un JWT emitido para una consulta delegada (servicio actuando en
# nombre de un usuario). E1/E2 no han definido un formato oficial, así que
# se reconocen las convenciones habituales:
#   * ``delegado``/``delegated`` verdadero;
#   * ``tipo``/``tipo_token``/``token_type``/``typ`` = DELEGADO, DELEGATED,
#     SERVICIO o SERVICE;
#   * ``act`` (actor, RFC 8693), ``id_credencial`` o ``servicio``.
_CLAIMS_DELEGACION = ("act", "id_credencial", "servicio")
_TIPOS_DELEGADOS = {"DELEGADO", "DELEGATED", "SERVICIO", "SERVICE"}
_bearer_opcional = HTTPBearer(auto_error=False)


def es_jwt_delegado(claims: dict) -> bool:
    if any(claims.get(c) for c in ("delegado", "delegated")):
        return True
    for campo in ("tipo", "tipo_token", "token_type", "typ"):
        if str(claims.get(campo) or "").upper() in _TIPOS_DELEGADOS:
            return True
    return any(claims.get(c) for c in _CLAIMS_DELEGACION)


ALCANCE_LECTURA = "evidencias:leer"


@dataclass
class UsuarioActual:
    id_usuario: int
    rol: str
    ip: str | None = None
    servicio: str | None = None  # nombre de la API Key, si la consulta es delegada

    @property
    def es_admin(self) -> bool:
        return self.rol == "ADMINISTRADOR"


def crear_jwt(reclamos: dict, secreto: str) -> str:
    """Utilidad para pruebas (el emisor real es el Equipo 2)."""

    def b64(datos: bytes) -> str:
        return base64.urlsafe_b64encode(datos).rstrip(b"=").decode()

    encabezado = b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    cuerpo = b64(json.dumps(reclamos).encode())
    firma = hmac.new(
        secreto.encode(), f"{encabezado}.{cuerpo}".encode(), hashlib.sha256
    ).digest()
    return f"{encabezado}.{cuerpo}.{b64(firma)}"


def _ip_valida(valor: str | None) -> str | None:
    try:
        return str(ipaddress.ip_address(valor)) if valor else None
    except ValueError:
        return None


def obtener_usuario_actual(
    request: Request,
    datos: dict = Depends(auth_jwt.obtener_usuario_actual),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    credenciales: HTTPAuthorizationCredentials | None = Depends(_bearer_opcional),
    db: Session = Depends(get_db),
) -> UsuarioActual:
    # 1) La autenticación ya ocurrió en auth_jwt.obtener_usuario_actual: si
    #    faltaba el JWT o era inválido respondió 401, haya o no X-API-Key.
    try:
        id_usuario = int(datos["id_usuario"])
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sesión inválida") from exc
    rol = str(datos.get("rol") or "").upper()
    if rol not in ROLES_GENERALES:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Rol no reconocido")
    if rol not in ROLES_CON_ACCESO:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "El rol CONSULTOR no tiene acceso a esta API"
        )

    # 3) Un JWT delegado no es una sesión humana: sin X-API-Key se rechaza.
    token_delegado = credenciales is not None and es_jwt_delegado(
        auth_jwt.validar_jwt(credenciales.credentials)
    )
    if token_delegado and x_api_key is None:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Un token delegado no puede usarse como sesión de usuario",
        )

    servicio = None
    if x_api_key is not None:  # una cabecera vacía también es consulta delegada
        # 2) Usuario ya autenticado + X-API-Key con la delegación apagada → 403
        if not config.delegacion_habilitada:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Las consultas delegadas no están habilitadas en este módulo",
            )
        ruta = getattr(request.scope.get("route"), "path", "")
        if request.method != "GET" or ruta not in RUTAS_DELEGADAS:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Las consultas delegadas solo pueden listar o consultar evidencias",
            )
        credencial = auth_jwt.requerir_api_key(ALCANCE_LECTURA)(
            x_api_key=x_api_key, db=db
        )
        servicio = credencial.get("nombre") or "servicio"

    return UsuarioActual(
        id_usuario=id_usuario,
        rol=rol,
        ip=_ip_valida(request.client.host if request.client else None),
        servicio=servicio,
    )


def obtener_caso(db: Session, id_caso: int, bloquear: bool = False) -> Caso:
    """Caso por id. Con ``bloquear`` toma un bloqueo compartido (FOR SHARE)."""
    if bloquear:
        caso = (
            db.query(Caso)
            .filter(Caso.id_caso == id_caso)
            .with_for_update(read=True)
            .populate_existing()
            .one_or_none()
        )
    else:
        caso = db.get(Caso, id_caso)
    if not caso:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Caso no encontrado")
    return caso


def asignacion_activa(
    db: Session,
    id_caso: int,
    id_usuario: int,
    rol_en_caso: str | None = None,
    bloquear: bool = False,
) -> bool:
    consulta = db.query(AsignacionCaso).filter(
        AsignacionCaso.id_caso == id_caso,
        AsignacionCaso.id_usuario == id_usuario,
        AsignacionCaso.activo.is_(True),
    )
    if rol_en_caso:
        consulta = consulta.filter(AsignacionCaso.rol_en_caso == rol_en_caso)
    if bloquear:
        consulta = consulta.with_for_update(read=True).populate_existing()
    return consulta.first() is not None


def rol_compatible(usuario: UsuarioActual) -> bool:
    """Defensa adicional para quien reutilice estas funciones en sus routers."""
    return usuario.rol in ROLES_CON_ACCESO


def puede_leer(db: Session, usuario: UsuarioActual, id_caso: int) -> bool:
    if not rol_compatible(usuario):
        return False
    return usuario.es_admin or asignacion_activa(db, id_caso, usuario.id_usuario)


def puede_escribir(db: Session, usuario: UsuarioActual, caso: Caso) -> bool:
    """Permiso y estatus juntos (para mostrar u ocultar controles en la interfaz)."""
    if not rol_compatible(usuario) or usuario.servicio:
        return False
    if caso.estatus not in ESTATUS_ESCRITURA:
        return False
    return usuario.es_admin or asignacion_activa(
        db, caso.id_caso, usuario.id_usuario, "CAPTURISTA"
    )


def verificar_lectura(db: Session, usuario: UsuarioActual, id_caso: int) -> Caso:
    caso = obtener_caso(db, id_caso)
    if puede_leer(db, usuario, id_caso):
        return caso
    raise HTTPException(status.HTTP_403_FORBIDDEN, "No tiene asignado este caso")


def verificar_escritura(db: Session, usuario: UsuarioActual, id_caso: int) -> Caso:
    """ADMINISTRADOR o capturista asignado, y solo en casos que admiten cambios.

    Concurrencia: en PostgreSQL bloquea en modo compartido (SELECT ... FOR
    SHARE) la fila del caso y la asignación que autoriza la escritura. Si otro
    módulo intenta cambiar el estatus del caso o revocar la asignación
    mientras escribimos, su UPDATE espera a que esta transacción termine (y
    viceversa), así que nunca se escribe sobre un caso ya cerrado o con una
    asignación ya revocada. El bloqueo dura hasta el commit o rollback del
    router: no hay que hacer commit entre esta verificación y la escritura.
    En SQLite el bloqueo se ignora (las pruebas son de un solo hilo).
    """
    caso = obtener_caso(db, id_caso, bloquear=True)
    if not rol_compatible(usuario):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "El rol no puede modificar evidencias"
        )
    if usuario.servicio:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Las API Keys del módulo son de solo lectura"
        )
    if not usuario.es_admin and not asignacion_activa(
        db, id_caso, usuario.id_usuario, "CAPTURISTA", bloquear=True
    ):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Se requiere una asignación activa como Capturista en este caso",
        )
    if caso.estatus not in ESTATUS_ESCRITURA:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"El caso está {caso.estatus}; solo admite consulta",
        )
    return caso


def requerir_roles(*roles: str):
    def _dependencia(
        usuario: UsuarioActual = Depends(obtener_usuario_actual),
    ) -> UsuarioActual:
        if usuario.rol not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Rol sin permiso")
        return usuario

    return _dependencia


__all__ = [
    "UsuarioActual",
    "obtener_usuario_actual",
    "verificar_lectura",
    "verificar_escritura",
    "puede_leer",
    "puede_escribir",
    "requerir_roles",
    "crear_jwt",
    "get_db",
]
