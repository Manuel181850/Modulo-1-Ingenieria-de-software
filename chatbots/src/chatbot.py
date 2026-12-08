"""PoC del chatbot UDINT (E10): vinculación, consulta de casos, resumen y notificaciones.

Funciona en memoria sin red ni BD para pruebas unitarias, y puede persistir en
PostgreSQL (chatbot_vinculaciones, chatbot_sesiones, chatbot_mensajes) y
consumir los endpoints de los Equipos 2, 3 y 4.
"""

from __future__ import annotations

import logging

import json
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

ALFABETO = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # sin O/0 ni I/1/L
MINUTOS_VIGENCIA = 10
MAX_INTENTOS = 3
EMOJI = {"BAJA": "🟢", "MEDIA": "🟡", "ALTA": "🟠", "CRITICA": "🔴"}

CASOS_FICTICIOS = [
    {
        "id_caso": 1,
        "numero_caso": "UDINT-2026-0001",
        "titulo": "Campaña de phishing contra portal ciudadano",
        "entidad_afectada": "Entidad Ficticia Alfa",
        "categoria_delito": "FRAUDE DIGITAL",
        "prioridad": "ALTA",
        "estatus": "EN INVESTIGACION",
        "fecha_apertura": "2026-01-14",
        "usuarios_asignados": [7, 9],
    },
    {
        "id_caso": 2,
        "numero_caso": "UDINT-2026-0002",
        "titulo": "Perfiles falsos en redes sociales",
        "entidad_afectada": "Entidad Ficticia Beta",
        "categoria_delito": "SUPLANTACION DE IDENTIDAD",
        "prioridad": "MEDIA",
        "estatus": "ABIERTO",
        "fecha_apertura": "2026-02-03",
        "usuarios_asignados": [9],
    },
]

RESUMENES_FICTICIOS: Dict[int, Dict[str, Any]] = {
    1: {
        "id_caso": 1,
        "total_evidencias": 4,
        "total_archivos": 6,
        "total_relaciones": 3,
        "ultima_captura": "2026-01-20",
        "capturistas": ["capturista_1"],
        "por_tipo_entidad": {"DOMINIO": 2, "CORREO": 1, "TELEFONO": 1},
    },
    2: {
        "id_caso": 2,
        "total_evidencias": 2,
        "total_archivos": 3,
        "total_relaciones": 1,
        "ultima_captura": "2026-02-05",
        "capturistas": ["capturista_2"],
        "por_tipo_entidad": {"RED_SOCIAL": 2, "USUARIO": 1},
    },
}


logger = logging.getLogger(__name__)


class ErrorApiCasos(Exception):
    """Falla al hablar con la API de casos o resumen."""


class CasoNoEncontrado(ErrorApiCasos):
    """El folio consultado no existe."""


class ErrorNotificaciones(Exception):
    """Falla en autenticación de servicio o envío de notificaciones (Equipo 2)."""


def normalizar_folio(folio: str) -> str:
    """'udint 2026 0001' y '2026-0001' llegan al mismo folio."""
    partes = (folio or "").upper().replace("_", "-").replace(" ", "-").split("-")
    limpio = "-".join(p for p in partes if p)
    if not limpio:
        raise ValueError("El folio no puede estar vacío")
    return limpio if limpio.startswith("UDINT-") else f"UDINT-{limpio}"


class ClienteMock:
    """Datos ficticios para la PoC y pruebas."""

    def __init__(
        self,
        casos: Optional[List[Dict[str, Any]]] = None,
        resumenes: Optional[Dict[int, Dict[str, Any]]] = None,
    ) -> None:
        self.casos = casos if casos is not None else CASOS_FICTICIOS
        self.resumenes = resumenes if resumenes is not None else RESUMENES_FICTICIOS

    def obtener_caso(self, folio: str) -> Dict[str, Any]:
        numero = normalizar_folio(folio)
        for caso in self.casos:
            if caso["numero_caso"] == numero:
                return caso
        raise CasoNoEncontrado(numero)

    def listar_casos_de_usuario(self, id_usuario: int, limite: int = 5):
        return [c for c in self.casos if id_usuario in c["usuarios_asignados"]][:limite]

    def obtener_resumen_caso(self, id_caso: int) -> Dict[str, Any]:
        if id_caso not in self.resumenes:
            raise CasoNoEncontrado(f"resumen:{id_caso}")
        return self.resumenes[id_caso]


class ClienteHTTP:
    """Consume Casos (Equipo 3) y Resumen de Capturista (Equipo 4)."""

    def __init__(self, base_url: str, timeout: float = 5.0) -> None:
        self.base_url, self.timeout = base_url.rstrip("/"), timeout

    def _get(self, ruta: str, params: Optional[Dict[str, Any]] = None) -> Any:
        import httpx

        try:
            r = httpx.get(f"{self.base_url}{ruta}", params=params, timeout=self.timeout)
        except httpx.HTTPError as exc:
            raise ErrorApiCasos(str(exc)) from exc
        if r.status_code == 404:
            raise CasoNoEncontrado(ruta)
        if r.status_code >= 400:
            raise ErrorApiCasos(f"La API respondió {r.status_code}")
        return r.json()

    def obtener_caso(self, folio: str) -> Dict[str, Any]:
        return self._get(f"/api/v1/casos/{normalizar_folio(folio)}")

    def listar_casos_de_usuario(self, id_usuario: int, limite: int = 5):
        cuerpo = self._get(
            "/api/v1/casos", params={"id_usuario": id_usuario, "limit": limite}
        )
        return cuerpo.get("data", [])

    def obtener_resumen_caso(self, id_caso: int) -> Dict[str, Any]:
        return self._get(f"/api/v1/capturista/casos/{id_caso}/resumen")


class ClienteNotificaciones:
    """Comunicación servidor-a-servidor con Equipo 2 mediante X-API-Key."""

    def __init__(self, base_url: str, api_key: str = "", timeout: float = 5.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = (api_key or "").strip()
        self.timeout = timeout

    @property
    def configurada(self) -> bool:
        return bool(self.api_key)

    def _headers(self) -> Dict[str, str]:
        return {
            "X-API-Key": self.api_key,
            "Content-Type": "application/json",
        }

    def verificar_api_key(self) -> Dict[str, Any]:
        import httpx

        if not self.configurada:
            raise ErrorNotificaciones("API Key no configurada")
        try:
            r = httpx.get(
                f"{self.base_url}/api/v1/auth/servicio/verificar",
                headers={"X-API-Key": self.api_key},
                timeout=self.timeout,
            )
        except httpx.HTTPError as exc:
            raise ErrorNotificaciones(str(exc)) from exc
        if r.status_code >= 400:
            raise ErrorNotificaciones(f"Error {r.status_code} al verificar API Key")
        return r.json()

    def enviar_notificacion(
        self, id_usuario: int, titulo: str, mensaje: str
    ) -> Dict[str, Any]:
        import httpx

        if not self.configurada:
            raise ErrorNotificaciones("API Key no configurada")
        titulo_limpio = (titulo or "Aviso del Chatbot").strip()
        if not titulo_limpio.startswith("[Telegram]"):
            titulo_limpio = f"[Telegram] {titulo_limpio}"
        payload = {
            "id_usuario": int(id_usuario),
            "titulo": titulo_limpio[:150],
            "mensaje": mensaje,
        }
        try:
            r = httpx.post(
                f"{self.base_url}/api/v1/notificaciones/externas",
                headers=self._headers(),
                json=payload,
                timeout=self.timeout,
            )
        except httpx.HTTPError as exc:
            raise ErrorNotificaciones(str(exc)) from exc
        if r.status_code >= 400:
            raise ErrorNotificaciones(f"Error {r.status_code} al enviar notificación")
        return r.json()


class RepositorioPostgresChatbot:
    """Persiste vinculaciones, sesiones y mensajes en PostgreSQL (Equipo 1)."""

    def __init__(self, database_url: str, canal: str = "TELEGRAM") -> None:
        self.database_url = database_url
        self.canal = canal

    def _connect(self):
        import psycopg

        return psycopg.connect(self.database_url)

    def guardar_vinculacion(
        self,
        chat_id: str,
        id_usuario: int,
        codigo: Optional[str],
        expira: datetime,
        estado: str = "PENDIENTE",
        intentos: int = 0,
        confirmada: bool = False,
    ) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id_vinculacion FROM chatbot_vinculaciones
                    WHERE canal = %s AND id_externo = %s
                    ORDER BY id_vinculacion DESC LIMIT 1
                    """,
                    (self.canal, str(chat_id)),
                )
                fila = cur.fetchone()
                if fila:
                    cur.execute(
                        """
                        UPDATE chatbot_vinculaciones
                        SET id_usuario = %s,
                            codigo_vinculacion = %s,
                            estado = %s,
                            intentos_fallidos = %s,
                            fecha_expiracion = %s,
                            fecha_confirmacion = CASE WHEN %s THEN COALESCE(fecha_confirmacion, NOW()) ELSE fecha_confirmacion END
                        WHERE id_vinculacion = %s
                        """,
                        (
                            id_usuario,
                            codigo,
                            estado,
                            intentos,
                            expira,
                            confirmada,
                            fila[0],
                        ),
                    )
                else:
                    cur.execute(
                        """
                        INSERT INTO chatbot_vinculaciones (
                            id_usuario, canal, id_externo, codigo_vinculacion,
                            estado, intentos_fallidos, fecha_expiracion, fecha_confirmacion
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            id_usuario,
                            self.canal,
                            str(chat_id),
                            codigo,
                            estado,
                            intentos,
                            expira,
                            expira if confirmada else None,
                        ),
                    )
            conn.commit()

    def registrar_mensaje(
        self,
        chat_id: str,
        origen: str,
        contenido: str,
        comando: Optional[str] = None,
        id_caso_consultado: Optional[int] = None,
    ) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id_vinculacion FROM chatbot_vinculaciones
                    WHERE canal = %s AND id_externo = %s AND estado = 'ACTIVA'
                    ORDER BY id_vinculacion DESC LIMIT 1
                    """,
                    (self.canal, str(chat_id)),
                )
                vinc = cur.fetchone()
                if not vinc:
                    return
                id_vinc = vinc[0]
                cur.execute(
                    """
                    SELECT id_sesion FROM chatbot_sesiones
                    WHERE id_vinculacion = %s AND activa = TRUE
                    ORDER BY id_sesion DESC LIMIT 1
                    """,
                    (id_vinc,),
                )
                ses = cur.fetchone()
                if ses:
                    id_sesion = ses[0]
                else:
                    cur.execute(
                        """
                        INSERT INTO chatbot_sesiones (id_vinculacion, contexto, activa)
                        VALUES (%s, %s::jsonb, TRUE)
                        RETURNING id_sesion
                        """,
                        (id_vinc, json.dumps({"canal": self.canal})),
                    )
                    id_sesion = cur.fetchone()[0]

                caso_valido: Optional[int] = None
                if id_caso_consultado is not None:
                    cur.execute(
                        "SELECT 1 FROM casos WHERE id_caso = %s",
                        (id_caso_consultado,),
                    )
                    if cur.fetchone():
                        caso_valido = id_caso_consultado

                cur.execute(
                    """
                    INSERT INTO chatbot_mensajes (
                        id_sesion, origen, comando, contenido, id_caso_consultado
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        id_sesion,
                        origen,
                        (comando or "")[:30] or None,
                        contenido,
                        caso_valido,
                    ),
                )
            conn.commit()


@dataclass
class Vinculacion:
    """Fila de chatbot_vinculaciones."""

    id_usuario: int
    codigo: Optional[str]
    expira: datetime
    estado: str = "PENDIENTE"
    intentos: int = 0


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


class ServicioChatbot:
    """Comandos del bot con soporte opcional para PostgreSQL y Equipo 2/3/4."""

    AYUDA = (
        "Bot UDINT — Equipo 10\n"
        "/vincular <id_usuario> · /codigo <código> · /caso <folio>\n"
        "/resumen <folio> · /miscasos · /desvincular"
    )
    SIN_VINCULAR = "� Vincula tu cuenta UDINT primero: /vincular <id_usuario>"

    def __init__(
        self,
        cliente,
        repo_bd: Optional[RepositorioPostgresChatbot] = None,
        notificaciones: Optional[ClienteNotificaciones] = None,
    ) -> None:
        self.cliente = cliente
        self.repo_bd = repo_bd
        self.notificaciones = notificaciones
        self.vinculaciones: Dict[str, Vinculacion] = {}

    def _persistir_vinculacion(
        self, chat: str, v: Vinculacion, confirmada: bool = False
    ) -> None:
        if not self.repo_bd:
            return
        try:
            self.repo_bd.guardar_vinculacion(
                chat_id=chat,
                id_usuario=v.id_usuario,
                codigo=v.codigo,
                expira=v.expira,
                estado=v.estado,
                intentos=v.intentos,
                confirmada=confirmada,
            )
        except Exception as exc:
            logger.warning("No se pudo persistir vinculación en BD: %s", exc)

    def _registrar_evento(
        self,
        chat: str,
        respuesta: str,
        comando: str,
        id_caso_consultado: Optional[int] = None,
    ) -> None:
        if not self.repo_bd:
            return
        try:
            self.repo_bd.registrar_mensaje(
                chat_id=chat,
                origen="BOT",
                contenido=respuesta,
                comando=comando,
                id_caso_consultado=id_caso_consultado,
            )
        except Exception as exc:
            logger.warning("No se pudo registrar evento en BD: %s", exc)

    def _notificar_si_configurado(
        self, id_usuario: int, titulo: str, mensaje: str
    ) -> None:
        if not self.notificaciones or not self.notificaciones.configurada:
            return
        try:
            self.notificaciones.enviar_notificacion(id_usuario, titulo, mensaje)
        except ErrorNotificaciones:
            pass

    def vincular(self, chat: str, arg: str, momento: Optional[datetime] = None) -> str:
        momento = momento or _ahora()
        actual = self.vinculaciones.get(chat)
        if actual and actual.estado == "ACTIVA":
            return "Tu cuenta ya está vinculada."
        if not str(arg).strip().isdigit() or int(arg) <= 0:
            return "Uso: /vincular <id_usuario> (por ejemplo /vincular 7)"

        codigo = "".join(secrets.choice(ALFABETO) for _ in range(6))
        v = Vinculacion(
            id_usuario=int(arg),
            codigo=codigo,
            expira=momento + timedelta(minutes=MINUTOS_VIGENCIA),
        )
        self.vinculaciones[chat] = v
        self._persistir_vinculacion(chat, v)
        return f"Tu código es {codigo}. Confírmalo con /codigo <código> (10 min)."

    def codigo(self, chat: str, valor: str, momento: Optional[datetime] = None) -> str:
        momento = momento or _ahora()
        v = self.vinculaciones.get(chat)
        if v is None:
            return "No tienes una solicitud activa. Envía /vincular <id_usuario>."
        if v.estado == "ACTIVA":
            return "Tu cuenta ya está vinculada."
        if momento > v.expira:
            v.estado = "EXPIRADA"
            self._persistir_vinculacion(chat, v)
            return "El código expiró. Envía /vincular otra vez."

        if not secrets.compare_digest(v.codigo or "", (valor or "").strip().upper()):
            v.intentos += 1
            if v.intentos >= MAX_INTENTOS:
                v.estado = "REVOCADA"
                self._persistir_vinculacion(chat, v)
                return "Demasiados intentos. Envía /vincular para generar otro código."
            self._persistir_vinculacion(chat, v)
            return "Código incorrecto. Inténtalo de nuevo."

        v.estado, v.codigo = "ACTIVA", None
        self._persistir_vinculacion(chat, v, confirmada=True)
        self._registrar_evento(chat, "Cuenta vinculada por Telegram", "/codigo")
        self._notificar_si_configurado(
            v.id_usuario,
            "Vinculación de Telegram activa",
            f"Tu cuenta UDINT se vinculó correctamente con el chat {chat}.",
        )
        return "✅ Cuenta vinculada. Ya puedes usar /caso y /miscasos."

    def desvincular(self, chat: str) -> str:
        v = self.vinculaciones.get(chat)
        if v is None or v.estado != "ACTIVA":
            return self.SIN_VINCULAR
        self._registrar_evento(chat, "Vinculación revocada", "/desvincular")
        v.estado = "REVOCADA"
        self._persistir_vinculacion(chat, v)
        return "Vinculación revocada."

    def _id_usuario(self, chat: str) -> Optional[int]:
        v = self.vinculaciones.get(chat)
        return v.id_usuario if v and v.estado == "ACTIVA" else None

    def caso(self, chat: str, folio: str) -> str:
        if self._id_usuario(chat) is None:
            return self.SIN_VINCULAR
        try:
            c = self.cliente.obtener_caso(folio)
        except CasoNoEncontrado:
            return "No encontré un caso con ese folio."
        except ErrorApiCasos:
            return "El servicio de casos no está disponible."
        except ValueError:
            return "Uso: /caso <folio> (por ejemplo /caso UDINT-2026-0001)"
        texto = (
            f"{c['numero_caso']} — {c['titulo']}\n"
            f"Estatus: {c['estatus']}\n"
            f"Prioridad: {EMOJI.get(c['prioridad'], '')} {c['prioridad']}\n"
            f"Categoría: {c['categoria_delito']}\n"
            f"Entidad: {c.get('entidad_afectada') or 'no especificada'}\n"
            f"Apertura: {str(c['fecha_apertura'])[:10]}"
        )
        self._registrar_evento(chat, texto, "/caso", c.get("id_caso"))
        return texto

    def resumen(self, chat: str, folio: str) -> str:
        if self._id_usuario(chat) is None:
            return self.SIN_VINCULAR
        try:
            c = self.cliente.obtener_caso(folio)
            id_caso = c.get("id_caso")
            if id_caso is None or not hasattr(self.cliente, "obtener_resumen_caso"):
                return "El resumen del caso no está disponible por ahora."
            r = self.cliente.obtener_resumen_caso(int(id_caso))
        except CasoNoEncontrado:
            return "No encontré un caso o resumen para ese folio."
        except ErrorApiCasos:
            return "El servicio de resumen no está disponible o aún requiere permisos."
        except ValueError:
            return "Uso: /resumen <folio> (por ejemplo /resumen UDINT-2026-0001)"

        datos = (
            r.get("data")
            if isinstance(r, dict) and isinstance(r.get("data"), dict)
            else (r if isinstance(r, dict) else {})
        )
        entidades = (
            datos.get("por_tipo_entidad")
            or datos.get("entidades_por_tipo")
            or {}
        )
        det_entidades = (
            ", ".join(f"{k}: {v}" for k, v in entidades.items()) or "sin entidades"
        )
        capturistas = datos.get("capturistas")
        if isinstance(capturistas, list):
            txt_capturistas = ", ".join(str(x) for x in capturistas if x) or "N/A"
        else:
            txt_capturistas = str(capturistas) if capturistas else "N/A"

        numero_caso = c.get("numero_caso") or folio.strip().upper()
        id_mostrado = datos.get("id_caso", id_caso)
        texto = (
            f"Resumen {numero_caso} (ID {id_mostrado})\n"
            f"Evidencias: {datos.get('total_evidencias', 0)} · "
            f"Archivos: {datos.get('total_archivos', 0)} · "
            f"Relaciones: {datos.get('total_relaciones', 0)}\n"
            f"Última captura: {str(datos.get('ultima_captura') or 'N/A')[:10]}\n"
            f"Capturistas: {txt_capturistas}\n"
            f"Entidades: {det_entidades}"
        )
        self._registrar_evento(chat, texto, "/resumen", int(id_caso))
        return texto

    def miscasos(self, chat: str) -> str:
        id_usuario = self._id_usuario(chat)
        if id_usuario is None:
            return self.SIN_VINCULAR
        try:
            casos = self.cliente.listar_casos_de_usuario(id_usuario)
        except ErrorApiCasos:
            return "El servicio de casos no está disponible."
        if not casos:
            return "No tienes casos asignados por el momento."
        lineas = [
            f"{EMOJI.get(c['prioridad'], '')} {c['numero_caso']} — {c['titulo']}"
            for c in casos
        ]
        texto = "Tus casos asignados:\n" + "\n".join(lineas)
        self._registrar_evento(chat, texto, "/miscasos")
        return texto
