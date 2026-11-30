"""PoC del chatbot UDINT (E10): vinculación de cuentas y consulta de casos.

No depende de Telegram ni de la base de datos, así que se prueba completo sin
token y sin backend. Persistencia: database/migrations/e10_tablas_chatbots.sql
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

ALFABETO = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # sin O/0 ni I/1/L
MINUTOS_VIGENCIA = 10
MAX_INTENTOS = 3
EMOJI = {"BAJA": "🟢", "MEDIA": "🟡", "ALTA": "🟠", "CRITICA": "🔴"}

# Datos ficticios: ninguna persona, entidad ni expediente real.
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


class ErrorApiCasos(Exception):
    """Falla al hablar con la API de casos."""


class CasoNoEncontrado(ErrorApiCasos):
    """El folio consultado no existe."""


def normalizar_folio(folio: str) -> str:
    """'udint 2026 0001' y '2026-0001' llegan al mismo folio."""
    partes = (folio or "").upper().replace("_", "-").replace(" ", "-").split("-")
    limpio = "-".join(p for p in partes if p)
    if not limpio:
        raise ValueError("El folio no puede estar vacío")
    return limpio if limpio.startswith("UDINT-") else f"UDINT-{limpio}"


class ClienteMock:
    """Datos ficticios, para la PoC y las pruebas."""

    def __init__(self, casos: Optional[List[Dict[str, Any]]] = None) -> None:
        self.casos = casos or CASOS_FICTICIOS

    def obtener_caso(self, folio: str) -> Dict[str, Any]:
        numero = normalizar_folio(folio)
        for caso in self.casos:
            if caso["numero_caso"] == numero:
                return caso
        raise CasoNoEncontrado(numero)

    def listar_casos_de_usuario(self, id_usuario: int, limite: int = 5):
        return [c for c in self.casos if id_usuario in c["usuarios_asignados"]][:limite]


class ClienteHTTP:
    """Consume la API real del Equipo 3 (ver openapi_casos.yaml)."""

    def __init__(self, base_url: str, timeout: float = 5.0) -> None:
        self.base_url, self.timeout = base_url.rstrip("/"), timeout

    def _get(self, ruta: str, params: Optional[Dict[str, Any]] = None) -> Any:
        import httpx  # import diferido: las pruebas usan el mock

        try:
            r = httpx.get(f"{self.base_url}{ruta}", params=params, timeout=self.timeout)
        except httpx.HTTPError as exc:  # pragma: no cover - requiere red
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
    """Comandos del bot. El almacén es en memoria para la PoC; en producción
    se reemplaza por chatbot_vinculaciones sin tocar la lógica."""

    AYUDA = (
        "Bot UDINT — Equipo 10\n"
        "/vincular <id_usuario> · /codigo <código> · /caso <folio>\n"
        "/miscasos · /desvincular"
    )
    SIN_VINCULAR = "🔒 Vincula tu cuenta UDINT primero: /vincular <id_usuario>"

    def __init__(self, cliente) -> None:
        self.cliente = cliente
        self.vinculaciones: Dict[str, Vinculacion] = {}

    def vincular(self, chat: str, arg: str, momento: Optional[datetime] = None) -> str:
        momento = momento or _ahora()
        actual = self.vinculaciones.get(chat)
        if actual and actual.estado == "ACTIVA":
            return "Tu cuenta ya está vinculada."
        if not str(arg).strip().isdigit() or int(arg) <= 0:
            return "Uso: /vincular <id_usuario> (por ejemplo /vincular 7)"

        codigo = "".join(secrets.choice(ALFABETO) for _ in range(6))
        self.vinculaciones[chat] = Vinculacion(
            id_usuario=int(arg),
            codigo=codigo,
            expira=momento + timedelta(minutes=MINUTOS_VIGENCIA),
        )
        # En producción el código llega por el canal oficial del usuario.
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
            return "El código expiró. Envía /vincular otra vez."

        if not secrets.compare_digest(v.codigo or "", (valor or "").strip().upper()):
            v.intentos += 1
            if v.intentos >= MAX_INTENTOS:
                v.estado = "REVOCADA"
                return "Demasiados intentos. Envía /vincular para generar otro código."
            return "Código incorrecto. Inténtalo de nuevo."

        v.estado, v.codigo = "ACTIVA", None  # el código es de un solo uso
        return "✅ Cuenta vinculada. Ya puedes usar /caso y /miscasos."

    def desvincular(self, chat: str) -> str:
        v = self.vinculaciones.get(chat)
        if v is None or v.estado != "ACTIVA":
            return self.SIN_VINCULAR
        v.estado = "REVOCADA"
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
        return (
            f"{c['numero_caso']} — {c['titulo']}\n"
            f"Estatus: {c['estatus']}\n"
            f"Prioridad: {EMOJI.get(c['prioridad'], '')} {c['prioridad']}\n"
            f"Categoría: {c['categoria_delito']}\n"
            f"Entidad: {c.get('entidad_afectada') or 'no especificada'}\n"
            f"Apertura: {c['fecha_apertura'][:10]}"
        )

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
        return "Tus casos asignados:\n" + "\n".join(lineas)
