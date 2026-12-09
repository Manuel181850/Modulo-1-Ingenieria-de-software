"""Adaptador de plantillas OSINT del Equipo 5 (RF-04.08).

Rutas confirmadas de Equipo 5:
  - GET /api/v1/plantillas
  - GET /api/v1/plantillas/{id}
  - GET /api/v1/plantillas/{id}/versiones/{version}

Reglas de negocio:
  1. Reenvía el JWT del usuario autenticado al consultar Equipo 5.
  2. Normaliza y proyecta las 7 plantillas de E5 a los 9 tipos compatibles del
     catálogo v0.4 de E4 (conservando los 3 tipos locales exclusivos).
  3. Clasifica y excluye campos institucionales/contexto E3-E2, ajusta campos
     analíticos (nivel_confianza, fuentes, herramientas_usadas, notas) y filtra
     campos excluidos por protección de datos (rfc, curp).
  4. Al registrar con plantilla de E5, guarda metadatos en atributos["_plantilla"]
     ({"origen": "EQUIPO_5", "id": ..., "version": ...}) desde el backend,
     rechazando con HTTP 422 cualquier intento del cliente de enviar _plantilla.
  5. En edición ordinaria (PUT), exige recuperar /plantillas/{id}/versiones/{version}.
     Si falla o los metadatos históricos están dañados, bloquea la edición (HTTP 409).
"""

from __future__ import annotations

import logging
import os
import re
from copy import deepcopy
from typing import Any, Optional

import httpx
from fastapi import HTTPException, status

from app.models_evidencias import TipoEntidad

log = logging.getLogger(__name__)

CLAVE_META_PLANTILLA = "_plantilla"

# Campos institucionales / contexto del expediente E3-E2 presentes en las 7 plantillas de E5.
# Los resuelve el backend desde la ruta, el caso y la sesión; nunca se exigen al cliente
# ni se persisten dentro de evidencias.atributos.
CAMPOS_INSTITUCIONALES = frozenset(
    {
        "id_caso",
        "numero_caso",
        "titulo_caso",
        "categoria_delito",
        "prioridad_caso",
        "estatus_caso",
        "fecha_captura",
        "id_capturista",
    }
)

# Campos analíticos comunes de E5: no se imponen como obligatorios en E4
# (E4 ya exige fuente, herramienta y fecha_obtencion propios).
CAMPOS_ANALITICOS_OPCIONALES = frozenset(
    {
        "nivel_confianza",
        "fuentes",
        "herramientas_usadas",
        "notas",
    }
)

# Campos excluidos por criterio de protección de datos (catálogo v0.4 sec. 1 y 4.3).
CAMPOS_EXCLUIDOS_E5 = frozenset({"rfc", "curp"})

# Equivalencias de tipos de datos E5 -> Catálogo v0.4 de Equipo 4.
# Los tipos desconocidos NO se degradan a "texto".
EQUIVALENCIAS_TIPOS_DATO: dict[str, str] = {
    "string": "texto",
    "texto": "texto",
    "text": "texto_largo",
    "textarea": "texto_largo",
    "texto_largo": "texto_largo",
    "integer": "numero",
    "int": "numero",
    "number": "numero",
    "decimal": "numero",
    "float": "numero",
    "numero": "numero",
    "boolean": "booleano",
    "bool": "booleano",
    "booleano": "booleano",
    "date": "fecha",
    "fecha": "fecha",
    "datetime": "fecha",
    "fecha_hora": "fecha",
    "select": "seleccion",
    "enum": "seleccion",
    "lista": "seleccion",
    "seleccion": "seleccion",
    "multiselect": "seleccion_multiple",
    "seleccion_multiple": "seleccion_multiple",
    "email": "correo",
    "correo": "correo",
    "phone": "telefono",
    "telefono": "telefono",
    "domain": "dominio",
    "dominio": "dominio",
    "ip": "ip",
    "url": "url",
    "uri": "url",
    "vinculo": "vinculo",
    "evidencia": "evidencia",
}

# Proyección 7 plantillas E5 -> 9 tipos compatibles E4 (catálogo v0.4 sec. 4.1).
PLANTILLA_E5_POR_CLAVE_E4: dict[str, str] = {
    "PERSONA": "persona",
    "ALIAS": "cuenta",
    "PERFIL_RED_SOCIAL": "cuenta",
    "CORREO": "correo",
    "TELEFONO": "telefono",
    "DOMINIO": "dominio_ip",
    "IP": "dominio_ip",
    "ORGANIZACION": "organizacion",
    "UBICACION": "ubicacion",
}

CLAVES_E4_POR_PLANTILLA_E5: dict[str, frozenset[str]] = {
    "PERSONA": frozenset({"PERSONA"}),
    "CUENTA": frozenset({"ALIAS", "PERFIL_RED_SOCIAL"}),
    "CORREO": frozenset({"CORREO"}),
    "TELEFONO": frozenset({"TELEFONO"}),
    "DOMINIO_IP": frozenset({"DOMINIO", "IP"}),
    "ORGANIZACION": frozenset({"ORGANIZACION"}),
    "UBICACION": frozenset({"UBICACION"}),
}

# Principal semántico por clave E4 (acepta tanto el nombre en E5 como el canónico de E4).
PRINCIPALES_SEMANTICOS_E4: dict[str, tuple[str, ...]] = {
    "PERSONA": ("nombre_completo",),
    "ALIAS": ("nombre_usuario", "usuario"),
    "CORREO": ("direccion", "correo"),
    "TELEFONO": ("numero",),
    "DOMINIO": ("valor", "dominio"),
    "IP": ("valor", "direccion_ip"),
    "PERFIL_RED_SOCIAL": ("url_perfil",),
    "UBICACION": ("nombre_lugar", "descripcion"),
    "ORGANIZACION": ("nombre",),
    "VEHICULO": ("placa",),
    "IMAGEN": ("titulo",),
    "DOCUMENTO": ("titulo",),
}

_BACKREF_RE = re.compile(r"\\[1-9]")
_NESTED_QUANT_RE = re.compile(r"(\+|\*|\{[^}]+\})\s*(\+|\*|\?|\{)")


def es_campo_institucional(campo: dict[str, Any]) -> bool:
    """True si el campo es institucional/contexto (bandera normalizada o nombre reservado)."""
    nombre = str(campo.get("nombre") or "").strip().lower()
    return bool(campo.get("institucional")) or nombre in CAMPOS_INSTITUCIONALES


def es_plantilla_compatible(clave_e5: str, clave_e4: str) -> bool:
    """Verifica si el tipo_entidad de E5 puede proyectarse a la clave E4 solicitada."""
    c_e5 = (clave_e5 or "").strip().upper()
    c_e4 = (clave_e4 or "").strip().upper()
    compatibles = CLAVES_E4_POR_PLANTILLA_E5.get(c_e5)
    if compatibles is not None:
        return c_e4 in compatibles
    return False


def _regex_segura(patron: Any) -> Optional[str]:
    """Valida que una regex de E5 sea acotada, sintácticamente válida y libre de ReDoS."""
    if not isinstance(patron, str):
        return None
    limpio = patron.strip()
    if not limpio or len(limpio) > 256:
        return None
    if _BACKREF_RE.search(limpio) or _NESTED_QUANT_RE.search(limpio):
        log.warning("Regex de E5 rechazada por complejidad potencial: %s", limpio)
        return None
    try:
        re.compile(limpio)
    except re.error:
        log.warning("Regex de E5 con sintaxis inválida ignorada: %s", limpio)
        return None
    return limpio


class ErrorPlantillaHistorica(Exception):
    """Se lanza cuando no puede recuperarse o validarse una versión histórica de plantilla."""

    def __init__(self, detalle: str, codigo_http: int = status.HTTP_409_CONFLICT):
        self.detalle = detalle
        self.codigo_http = codigo_http
        super().__init__(detalle)


def _base_url_plantillas() -> str:
    """Devuelve la URL base hacia /api/v1/plantillas de E5 o cadena vacía si no aplica."""
    raw = (
        os.getenv("PLANTILLAS_URL")
        or os.getenv("EQUIPO5_API_URL")
        or ""
    ).strip().rstrip("/")
    if not raw:
        return ""
    if raw.endswith("/plantillas"):
        return raw
    return f"{raw}/plantillas"


def _timeout_segundos() -> float:
    try:
        return float(os.getenv("PLANTILLAS_TIMEOUT_SECONDS", "5.0"))
    except ValueError:
        return 5.0


def _headers_e5(auth_header: Optional[str]) -> dict[str, str]:
    headers = {"Accept": "application/json"}
    if auth_header:
        token = auth_header.strip()
        if not token.lower().startswith("bearer "):
            token = f"Bearer {token}"
        headers["Authorization"] = token
    return headers


# ---------------------------------------------------------------------------
# 1. Cliente HTTP hacia Equipo 5
# ---------------------------------------------------------------------------


def consultar_listado_e5(auth_header: Optional[str]) -> list[dict[str, Any]]:
    """Consulta GET /api/v1/plantillas en E5 usando el JWT del usuario."""
    base = _base_url_plantillas()
    if not base:
        return []
    try:
        with httpx.Client(timeout=_timeout_segundos()) as client:
            resp = client.get(base, headers=_headers_e5(auth_header))
            if resp.status_code in (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN):
                raise HTTPException(resp.status_code, "Equipo 5 rechazó la consulta de plantillas")
            resp.raise_for_status()
            payload = resp.json()
            if isinstance(payload, list):
                return payload
            if isinstance(payload, dict):
                data = payload.get("data", payload.get("items", []))
                return data if isinstance(data, list) else []
            return []
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("No se pudo consultar listado de plantillas de E5: %s", exc)
        return []


def consultar_detalle_e5(
    plantilla_id: str,
    auth_header: Optional[str],
    version: Optional[int] = None,
) -> Optional[dict[str, Any]]:
    """Consulta GET /api/v1/plantillas/{id} o /plantillas/{id}/versiones/{version}."""
    base = _base_url_plantillas()
    if not base or not plantilla_id:
        return None

    if version is not None:
        if isinstance(version, bool) or not isinstance(version, int) or version < 1:
            return None
        url = f"{base}/{plantilla_id}/versiones/{version}"
    else:
        url = f"{base}/{plantilla_id}"

    try:
        with httpx.Client(timeout=_timeout_segundos()) as client:
            resp = client.get(url, headers=_headers_e5(auth_header))
            if resp.status_code == status.HTTP_404_NOT_FOUND:
                return None
            if resp.status_code in (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN):
                raise HTTPException(resp.status_code, "Equipo 5 rechazó la consulta de plantillas")
            resp.raise_for_status()
            payload = resp.json()
            if isinstance(payload, dict):
                inner = payload.get("data")
                return inner if isinstance(inner, dict) else payload
            return None
    except (httpx.HTTPError, ValueError) as exc:
        log.warning(
            "Error consultando plantilla E5 '%s' (version=%s): %s",
            plantilla_id,
            version,
            exc,
        )
        return None


# ---------------------------------------------------------------------------
# 2. Normalización y proyección de PlantillaDetalle (E5) -> Catálogo v0.4 (E4)
# ---------------------------------------------------------------------------


def _normalizar_opciones(opciones_raw: Any) -> list[dict[str, str]]:
    """Normaliza opciones a formato estándar [{valor, etiqueta}] del catálogo v0.4."""
    if not isinstance(opciones_raw, list):
        return []
    normalizadas: list[dict[str, str]] = []
    for op in opciones_raw:
        if isinstance(op, dict):
            valor = op.get("valor") if op.get("valor") is not None else op.get("value")
            if valor is None:
                valor = op.get("id")
            if valor is None:
                continue
            valor_str = str(valor).strip()
            if not valor_str:
                continue
            etiqueta = (
                op.get("etiqueta")
                or op.get("label")
                or op.get("nombre")
                or valor_str
            )
            normalizadas.append({"valor": valor_str, "etiqueta": str(etiqueta).strip()})
        elif isinstance(op, (str, int, float)):
            texto = str(op).strip()
            if texto:
                normalizadas.append({"valor": texto, "etiqueta": texto})
    return normalizadas


def _version_valida(valor: Any) -> Optional[int]:
    if isinstance(valor, bool):
        return None
    if isinstance(valor, int):
        return valor if valor >= 1 else None
    if isinstance(valor, str) and valor.strip().isdigit():
        n = int(valor.strip())
        return n if n >= 1 else None
    return None


def plantilla_e5_completa(norm: dict[str, Any]) -> bool:
    """True si E5 envió id, versión válida y tipo explícito."""
    return bool(
        norm.get("id_explicito") and norm.get("clave_tipo_explicita") and norm.get("version")
    )


def homologar_campo(campo: dict[str, Any]) -> dict[str, Any]:
    """opciones -> valores canónicos (str); opciones_detalle -> [{valor, etiqueta}]."""
    c = dict(campo)
    detalle = _normalizar_opciones(c.get("opciones_detalle") or c.get("opciones"))
    if detalle:
        c["opciones"] = [o["valor"] for o in detalle]
        c["opciones_detalle"] = detalle
    return c


def homologar_campos(campos: Optional[list]) -> list[dict[str, Any]]:
    return [homologar_campo(c) for c in (campos or []) if isinstance(c, dict)]


def definicion_plantilla_objeto(plantilla: dict[str, Any]) -> dict[str, Any]:
    """Estructura homologada con Moi: {origen, id, version, clave_tipo, campos}."""
    return {
        "origen": plantilla.get("origen"),
        "id": plantilla.get("id"),
        "version": plantilla.get("version"),
        "clave_tipo": plantilla.get("clave_tipo"),
        "campos": homologar_campos(plantilla.get("campos")),
    }


def _plantilla_local(tipo: TipoEntidad) -> dict[str, Any]:
    """Definición local homologada sin identificadores ni versiones ficticias."""
    return {
        "id": None,
        "clave_tipo": tipo.clave,
        "nombre": tipo.nombre,
        "version": None,
        "origen": "CATALOGO_LOCAL",
        "campos": homologar_campos(list(tipo.atributos or [])),
    }


def normalizar_plantilla_e5(
    plantilla_e5: dict[str, Any],
    clave_tipo_fallback: Optional[str] = None,
) -> dict[str, Any]:
    """Convierte PlantillaDetalle de E5 al esquema interno del catálogo v0.4."""
    campos_raw = plantilla_e5.get("campos") or []
    campos_norm: list[dict[str, Any]] = []
    nombres_vistos: set[str] = set()

    for campo in campos_raw:
        if not isinstance(campo, dict):
            continue
        nombre = str(
            campo.get("nombre") or campo.get("clave") or campo.get("id") or ""
        ).strip()
        if not nombre:
            continue
        nombre_lower = nombre.lower()
        if nombre_lower in CAMPOS_EXCLUIDOS_E5 or nombre_lower in nombres_vistos:
            continue
        nombres_vistos.add(nombre_lower)

        tipo_raw = str(
            campo.get("tipo_dato") or campo.get("tipo") or campo.get("type") or "texto"
        ).strip().lower()
        sin_equivalencia = tipo_raw not in EQUIVALENCIAS_TIPOS_DATO
        tipo_v04 = EQUIVALENCIAS_TIPOS_DATO.get(tipo_raw, "desconocido")
        if sin_equivalencia:
            log.warning("tipo_dato '%s' de E5 sin equivalencia v0.4", tipo_raw)

        requerido = bool(
            campo.get("requerido")
            if "requerido" in campo
            else campo.get("obligatorio", campo.get("required", False))
        )
        multiple = bool(campo.get("multiple") or campo.get("es_multiple", False))
        principal = bool(campo.get("principal") or campo.get("es_principal", False))

        campo_norm: dict[str, Any] = {
            "nombre": nombre,
            "etiqueta": str(
                campo.get("etiqueta") or campo.get("label") or nombre
            ).strip(),
            "tipo": tipo_v04,
            "requerido": requerido,
            "obligatorio": requerido,
            "multiple": multiple,
            "principal": principal,
        }

        opciones = _normalizar_opciones(campo.get("opciones") or campo.get("options"))
        if opciones:
            campo_norm["opciones"] = [o["valor"] for o in opciones]
            campo_norm["opciones_detalle"] = opciones
        for extra in ("solo_lectura", "oculto", "seccion", "orden", "plantilla_destino"):
            if extra in campo:
                campo_norm[extra] = campo[extra]
        if campo.get("placeholder"):
            campo_norm["placeholder"] = str(campo["placeholder"])
        if campo.get("ayuda") or campo.get("descripcion"):
            campo_norm["ayuda"] = str(campo.get("ayuda") or campo.get("descripcion"))

        if "validacion" in campo:
            regex_ok = _regex_segura(campo.get("validacion"))
            if regex_ok:
                campo_norm["validacion"] = regex_ok

        if sin_equivalencia:
            campo_norm["tipo_origen_e5"] = tipo_raw

        if nombre_lower in CAMPOS_INSTITUCIONALES:
            campo_norm.update(
                institucional=True,
                oculto=True,
                solo_lectura=True,
                requerido=False,
                obligatorio=False,
                principal=False,
            )
        elif nombre_lower in CAMPOS_ANALITICOS_OPCIONALES:
            campo_norm.update(
                analitico=True,
                requerido=False,
                obligatorio=False,
                principal=False,
            )
        elif tipo_v04 in ("vinculo", "evidencia"):
            campo_norm.update(
                es_referencia=True,
                solo_lectura=True,
                requerido=False,
                obligatorio=False,
                principal=False,
            )

        campos_norm.append(campo_norm)

    pid_raw = (
        plantilla_e5.get("id")
        if plantilla_e5.get("id") is not None
        else plantilla_e5.get("codigo")
    )
    id_explicito = pid_raw is not None and bool(str(pid_raw).strip())
    pid = str(pid_raw).strip() if id_explicito else (clave_tipo_fallback or "").lower()

    clave_raw = plantilla_e5.get("clave_tipo") or plantilla_e5.get("tipo_entidad")
    clave_explicita = bool(clave_raw and str(clave_raw).strip())
    clave_tipo = str(clave_raw or clave_tipo_fallback or pid).strip().upper()

    version = _version_valida(plantilla_e5.get("version"))
    activa = plantilla_e5.get("activa", True)

    return {
        "id": pid,
        "clave_tipo": clave_tipo,
        "nombre": str(
            plantilla_e5.get("nombre") or plantilla_e5.get("titulo") or pid
        ).strip(),
        "version": version,
        "activa": bool(activa) if activa is not None else True,
        "origen": "EQUIPO_5",
        "campos": campos_norm,
        "id_explicito": id_explicito,
        "clave_tipo_explicita": clave_explicita,
    }


def principal_local(tipo: Any) -> Optional[str]:
    """Nombre del atributo principal del catálogo local para ese tipo de entidad."""
    for atributo in getattr(tipo, "atributos", None) or []:
        if isinstance(atributo, dict) and atributo.get("principal"):
            return atributo.get("nombre")
    return None


def _candidatos_principal_semantico(tipo: Any) -> list[str]:
    clave = str(getattr(tipo, "clave", "") or "").strip().upper()
    candidatos: list[str] = list(PRINCIPALES_SEMANTICOS_E4.get(clave, ()))
    local = principal_local(tipo)
    if local and local not in candidatos:
        candidatos.append(local)
    return candidatos


def fijar_principal(norm: dict[str, Any], tipo: Any) -> dict[str, Any]:
    """Prioriza siempre el principal semántico de E4 sobre la marca de E5.

    Orden:
      1. Campo cuyo nombre coincide con el principal semántico de E4 (o principal local).
      2. Único campo cuyo tipo normalizado coincide con la clave del tipo (CORREO, IP, URL...).
      3. Principal explícito enviado por E5 (nunca institucional, analítico ni referencia).
      4. Si ninguno coincide, queda sin principal y el llamador bloquea.
    """
    campos = [dict(c) for c in norm.get("campos") or []]
    candidatos = [
        c
        for c in campos
        if not es_campo_institucional(c)
        and not c.get("analitico")
        and not c.get("es_referencia")
    ]

    elegido = None
    for nombre_sem in _candidatos_principal_semantico(tipo):
        elegido = next((c for c in candidatos if c.get("nombre") == nombre_sem), None)
        if elegido is not None:
            break

    if elegido is None:
        clave = str(getattr(tipo, "clave", "") or "").strip().lower()
        coincidentes = [c for c in candidatos if c.get("tipo") == clave]
        if len(coincidentes) == 1:
            elegido = coincidentes[0]

    if elegido is None:
        elegido = next((c for c in candidatos if c.get("principal")), None)

    for c in campos:
        c["principal"] = c is elegido
    return {**norm, "campos": campos}


def proyectar_plantilla_e5(norm: dict[str, Any], tipo: Any) -> dict[str, Any]:
    """Proyecta una plantilla E5 normalizada hacia la clave específica de E4 (9 tipos)."""
    clave_e4 = str(getattr(tipo, "clave", "") or "").strip().upper()
    campos = [dict(c) for c in norm.get("campos") or []]

    if clave_e4 == "ALIAS":
        for c in campos:
            if c.get("nombre") == "url_perfil":
                c["requerido"] = False
                c["obligatorio"] = False
    elif clave_e4 == "PERFIL_RED_SOCIAL":
        for c in campos:
            if c.get("nombre") in ("nombre_usuario", "usuario"):
                c["requerido"] = False
                c["obligatorio"] = False
    elif clave_e4 == "DOMINIO":
        for c in campos:
            if c.get("nombre") == "valor":
                c["tipo"] = "dominio"
            elif c.get("nombre") == "tipo":
                c["subtipo_entidad"] = "DOMINIO"
                c["opciones"] = ["Dominio", "Subdominio"]
                c["opciones_detalle"] = [
                    {"valor": "Dominio", "etiqueta": "Dominio"},
                    {"valor": "Subdominio", "etiqueta": "Subdominio"},
                ]
    elif clave_e4 == "IP":
        for c in campos:
            if c.get("nombre") == "valor":
                c["tipo"] = "ip"
            elif c.get("nombre") == "tipo":
                c["subtipo_entidad"] = "IP"
                c["opciones"] = ["IPv4", "IPv6"]
                c["opciones_detalle"] = [
                    {"valor": "IPv4", "etiqueta": "IPv4"},
                    {"valor": "IPv6", "etiqueta": "IPv6"},
                ]

    proyectada = {**norm, "clave_tipo": clave_e4 or norm.get("clave_tipo"), "campos": campos}
    return fijar_principal(proyectada, tipo)


def tiene_principal(norm: dict[str, Any]) -> bool:
    return any(c.get("principal") for c in norm.get("campos") or [])


def _candidatos_id_e5(
    tipo: TipoEntidad, plantilla_id_solicitada: Optional[str] = None
) -> list[str]:
    if plantilla_id_solicitada and plantilla_id_solicitada.strip():
        return [plantilla_id_solicitada.strip()]
    clave_upper = tipo.clave.upper()
    mapeada = PLANTILLA_E5_POR_CLAVE_E4.get(clave_upper)
    if not mapeada:
        return []
    candidatos = [mapeada]
    if mapeada.upper() not in candidatos:
        candidatos.append(mapeada.upper())
    return candidatos


# ---------------------------------------------------------------------------
# 3. Resolución de catálogo vigente vs. evidencia nueva vs. edición histórica
# ---------------------------------------------------------------------------


def construir_catalogo_tipos(
    tipos_locales: list[TipoEntidad],
    auth_header: Optional[str],
) -> list[dict[str, Any]]:
    """Mantiene los 12 tipos de cap_tipos_entidad y proyecta las 7 plantillas E5 a 9 tipos."""
    remotas_por_clave_e5: dict[str, dict[str, Any]] = {}
    listado = consultar_listado_e5(auth_header)

    for resumen in listado:
        if not isinstance(resumen, dict):
            continue
        if resumen.get("activa") is False:
            continue
        pid = str(resumen.get("id") or resumen.get("codigo") or "").strip()
        if not pid:
            continue
        detalle = consultar_detalle_e5(pid, auth_header, version=None)
        if detalle:
            norm = normalizar_plantilla_e5(detalle)
            if not plantilla_e5_completa(norm) or not norm.get("activa", True):
                continue
            remotas_por_clave_e5[norm["clave_tipo"]] = norm
            remotas_por_clave_e5[pid.upper()] = norm

    resultado: list[dict[str, Any]] = []
    for t in tipos_locales:
        clave_upper = t.clave.upper()
        clave_e5 = PLANTILLA_E5_POR_CLAVE_E4.get(clave_upper)
        remota = None
        if clave_e5:
            base_e5 = remotas_por_clave_e5.get(clave_e5.upper())
            if base_e5 and es_plantilla_compatible(base_e5["clave_tipo"], clave_upper):
                remota = proyectar_plantilla_e5(base_e5, t)

        if remota and remota["campos"] and tiene_principal(remota):
            resultado.append(
                {
                    "id_tipo_entidad": t.id_tipo_entidad,
                    "clave": t.clave,
                    "nombre": t.nombre,
                    "descripcion": t.descripcion,
                    "requiere_archivo": t.requiere_archivo,
                    "campos": homologar_campos(remota["campos"]),
                    "origen_plantilla": "EQUIPO_5",
                    "plantilla_id": remota["id"],
                    "version_plantilla": remota["version"],
                    "referencia_plantilla": {
                        "origen": "EQUIPO_5",
                        "id": remota["id"],
                        "version": remota["version"],
                    },
                }
            )
        else:
            resultado.append(
                {
                    "id_tipo_entidad": t.id_tipo_entidad,
                    "clave": t.clave,
                    "nombre": t.nombre,
                    "descripcion": t.descripcion,
                    "requiere_archivo": t.requiere_archivo,
                    "campos": homologar_campos(list(t.atributos or [])),
                    "origen_plantilla": "CATALOGO_LOCAL",
                    "plantilla_id": None,
                    "version_plantilla": None,
                    "referencia_plantilla": {"origen": "CATALOGO_LOCAL"},
                }
            )
    return resultado


def _conflicto(
    codigo: str, mensaje: str, http: int = status.HTTP_409_CONFLICT, **extra
) -> HTTPException:
    return HTTPException(http, {"codigo": codigo, "mensaje": mensaje, **extra})


def _validar_y_proyectar_vigente_e5(
    detalle: Optional[dict[str, Any]],
    pid_esperado: str,
    tipo: TipoEntidad,
    version_esperada: Optional[int] = None,
) -> dict[str, Any]:
    """Valida identidad, vigencia, estado activo y proyección compatible de E5."""
    if not detalle:
        raise _conflicto(
            "PLANTILLA_NO_DISPONIBLE",
            f"No se pudo obtener la plantilla '{pid_esperado}' de Equipo 5; alta bloqueada.",
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    norm = normalizar_plantilla_e5(detalle)
    if not plantilla_e5_completa(norm) or not norm.get("activa", True):
        raise _conflicto(
            "PLANTILLA_NO_DISPONIBLE",
            f"Equipo 5 devolvió la plantilla '{pid_esperado}' incompleta o inactiva; alta bloqueada.",
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    if norm["id"] != pid_esperado:
        raise _conflicto(
            "PLANTILLA_VERSION_CONFLICTO",
            f"La plantilla '{pid_esperado}' no coincide con la vigente '{norm['id']}'.",
            version_vigente=norm["version"],
        )
    if not es_plantilla_compatible(norm["clave_tipo"], tipo.clave):
        raise HTTPException(
            422,
            f"La plantilla '{pid_esperado}' ({norm['clave_tipo']}) no es compatible con {tipo.clave}",
        )
    if version_esperada is not None and norm["version"] != version_esperada:
        raise _conflicto(
            "PLANTILLA_VERSION_CONFLICTO",
            f"La versión {version_esperada} de la plantilla '{pid_esperado}' ya no es la vigente "
            f"({norm['version']}). Recargue la plantilla.",
            version_vigente=norm["version"],
        )
    if not norm["campos"]:
        raise HTTPException(422, f"La plantilla '{pid_esperado}' no define campos válidos")
    proyectada = proyectar_plantilla_e5(norm, tipo)
    if not tiene_principal(proyectada):
        raise HTTPException(
            422,
            f"No se pudo determinar el campo principal de la plantilla '{pid_esperado}' para {tipo.clave}",
        )
    return proyectada


def resolver_plantilla_creacion(
    tipo: TipoEntidad,
    auth_header: Optional[str],
    plantilla_id_e5: Optional[str] = None,
    referencia: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """POST /casos/{id}/evidencias.

    Valida identidad, vigencia y compatibilidad en todos los caminos:
      1. referencia_plantilla explícita (EQUIPO_5 o CATALOGO_LOCAL).
      2. Camino heredado con plantilla_id explícito.
      3. Camino heredado sin referencia ni plantilla_id.
    """
    if referencia is not None:
        if not isinstance(referencia, dict):
            raise HTTPException(422, "referencia_plantilla inválida")
        origen = referencia.get("origen")
        if origen == "CATALOGO_LOCAL":
            if referencia.get("id") is not None or referencia.get("version") is not None:
                raise HTTPException(422, "CATALOGO_LOCAL no admite id ni version")
            return _plantilla_local(tipo)
        pid = str(referencia.get("id") or "").strip()
        version = referencia.get("version")
        if (
            origen != "EQUIPO_5"
            or not pid
            or isinstance(version, bool)
            or not isinstance(version, int)
            or version < 1
        ):
            raise HTTPException(422, "referencia_plantilla de EQUIPO_5 requiere id y version válidos")
        vigente = consultar_detalle_e5(pid, auth_header, version=None)
        return _validar_y_proyectar_vigente_e5(vigente, pid, tipo, version_esperada=version)

    if plantilla_id_e5 is not None and plantilla_id_e5.strip():
        pid = plantilla_id_e5.strip()
        detalle = consultar_detalle_e5(pid, auth_header, version=None)
        return _validar_y_proyectar_vigente_e5(detalle, pid, tipo)

    for candidato in _candidatos_id_e5(tipo):
        detalle = consultar_detalle_e5(candidato, auth_header, version=None)
        if detalle:
            norm = normalizar_plantilla_e5(detalle)
            if (
                norm["campos"]
                and plantilla_e5_completa(norm)
                and norm.get("activa", True)
                and norm["id"].lower() == candidato.lower()
                and es_plantilla_compatible(norm["clave_tipo"], tipo.clave)
            ):
                proyectada = proyectar_plantilla_e5(norm, tipo)
                if tiene_principal(proyectada):
                    return proyectada

    return _plantilla_local(tipo)


def resolver_plantilla_edicion(
    tipo: TipoEntidad,
    atributos_actuales: Optional[dict[str, Any]],
    auth_header: Optional[str],
) -> dict[str, Any]:
    """Para GET/PUT /evidencias/{id}:
    - EQUIPO_5: exige /plantillas/{id}/versiones/{version} con identidad y proyección exactas.
    - CATALOGO_LOCAL o SIN_REFERENCIA: usa catálogo local con preservación histórica.
    - INVALIDA (metadatos dañados o de origen desconocido): bloquea edición (409).
    """
    estado_meta, meta = clasificar_metadatos_plantilla(atributos_actuales)

    if estado_meta == "INVALIDA":
        raise ErrorPlantillaHistorica(
            "Metadatos históricos de plantilla dañados o con origen desconocido; "
            "edición bloqueada para preservar integridad."
        )

    if estado_meta == "EQUIPO_5" and meta is not None:
        pid = meta["id"]
        version = meta["version"]
        detalle_hist = consultar_detalle_e5(pid, auth_header, version=version)
        if not detalle_hist:
            raise ErrorPlantillaHistorica(
                f"No se pudo recuperar la plantilla histórica '{pid}' versión {version} en Equipo 5. "
                "La edición está bloqueada para evitar pérdida de información."
            )

        norm = normalizar_plantilla_e5(detalle_hist)
        if not plantilla_e5_completa(norm):
            raise ErrorPlantillaHistorica(
                f"E5 no devolvió id, versión y tipo válidos de la plantilla '{pid}' v{version}; "
                "edición bloqueada."
            )
        if norm["id"] != pid or norm["version"] != version:
            raise ErrorPlantillaHistorica(
                f"E5 devolvió {norm['id']} v{norm['version']} y se esperaba {pid} v{version}; "
                "edición bloqueada."
            )
        if not es_plantilla_compatible(norm["clave_tipo"], tipo.clave):
            raise ErrorPlantillaHistorica(
                f"La plantilla histórica '{pid}' ({norm['clave_tipo']}) no es compatible con {tipo.clave}."
            )
        if not norm["campos"]:
            raise ErrorPlantillaHistorica(
                f"La plantilla histórica '{pid}' versión {version} no contiene definición de campos válida."
            )
        proyectada = proyectar_plantilla_e5(norm, tipo)
        if not tiene_principal(proyectada):
            raise ErrorPlantillaHistorica(
                f"No se pudo determinar el campo principal de la plantilla histórica '{pid}' v{version}."
            )
        return proyectada

    return _plantilla_local(tipo)


# ---------------------------------------------------------------------------
# 4. Gestión segura y clasificación estricta de metadatos (_plantilla)
# ---------------------------------------------------------------------------


def rechazar_metadatos_cliente(atributos_entrada: Optional[dict[str, Any]]) -> None:
    """Rechaza con HTTP 422 cualquier intento del cliente de enviar o alterar '_plantilla'."""
    if isinstance(atributos_entrada, dict) and CLAVE_META_PLANTILLA in atributos_entrada:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "El campo '_plantilla' es reservado del sistema y no puede ser enviado ni modificado",
        )


def sanitizar_atributos_cliente(atributos_entrada: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Elimina la clave reservada '_plantilla' al manipular copias internas de atributos."""
    if not isinstance(atributos_entrada, dict):
        return {}
    limpios = deepcopy(atributos_entrada)
    limpios.pop(CLAVE_META_PLANTILLA, None)
    return limpios


def clasificar_metadatos_plantilla(
    atributos: Optional[dict[str, Any]],
) -> tuple[str, Optional[dict[str, Any]]]:
    """Clasifica el bloque _plantilla almacenado en BD sin disfrazar registros dañados.

    Retorna (estado, meta_normalizada):
      - ("SIN_REFERENCIA", None): registro histórico previo sin clave '_plantilla'.
      - ("CATALOGO_LOCAL", {"origen": "CATALOGO_LOCAL"}): referencia local válida.
      - ("EQUIPO_5", {"origen": "EQUIPO_5", "id": ..., "version": ...}): referencia E5 válida.
      - ("INVALIDA", None): '_plantilla' corrupto, incompleto o con origen desconocido.
    """
    if not isinstance(atributos, dict) or CLAVE_META_PLANTILLA not in atributos:
        return "SIN_REFERENCIA", None

    meta = atributos.get(CLAVE_META_PLANTILLA)
    if not isinstance(meta, dict):
        return "INVALIDA", None

    origen = meta.get("origen")
    if origen == "CATALOGO_LOCAL":
        if (
            meta.get("id") is None
            and meta.get("version") is None
            and set(meta.keys()) <= {"origen", "id", "version"}
        ):
            return "CATALOGO_LOCAL", {"origen": "CATALOGO_LOCAL"}
        return "INVALIDA", None

    if origen == "EQUIPO_5":
        pid = meta.get("id")
        version = meta.get("version")
        if (
            isinstance(pid, str)
            and pid.strip()
            and not isinstance(version, bool)
            and isinstance(version, int)
            and version >= 1
            and set(meta.keys()) <= {"origen", "id", "version"}
        ):
            return "EQUIPO_5", {"origen": "EQUIPO_5", "id": pid.strip(), "version": version}
        return "INVALIDA", None

    return "INVALIDA", None


def extraer_referencia_plantilla(atributos: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """Extrae el bloque _plantilla válido si existe dentro de evidencias.atributos."""
    _, meta = clasificar_metadatos_plantilla(atributos)
    return deepcopy(meta) if meta is not None else None


def inyectar_metadatos_plantilla(
    atributos_validados: dict[str, Any],
    plantilla_resuelta: dict[str, Any],
    marcar_local: bool = True,
) -> dict[str, Any]:
    """Persiste _plantilla en JSONB exclusivamente desde el backend."""
    resultado = sanitizar_atributos_cliente(atributos_validados)
    if marcar_local and plantilla_resuelta.get("origen") == "CATALOGO_LOCAL":
        resultado[CLAVE_META_PLANTILLA] = {"origen": "CATALOGO_LOCAL"}
    elif plantilla_resuelta.get("origen") == "EQUIPO_5":
        resultado[CLAVE_META_PLANTILLA] = {
            "origen": "EQUIPO_5",
            "id": str(plantilla_resuelta["id"]),
            "version": int(plantilla_resuelta["version"]),
        }
    return resultado
