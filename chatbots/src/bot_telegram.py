"""Adaptador de Telegram: traduce comandos a llamadas de ServicioChatbot."""

from __future__ import annotations

import logging
import os

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from .chatbot import (
    ClienteHTTP,
    ClienteMock,
    ClienteNotificaciones,
    RepositorioPostgresChatbot,
    ServicioChatbot,
)

load_dotenv()
logging.basicConfig(level=logging.INFO)


def _handler(nombre: str):
    """Crea el handler del comando <nombre> sobre el método homónimo."""

    async def responder(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        servicio = context.application.bot_data["servicio"]
        chat = str(update.effective_chat.id)
        arg = context.args[0] if context.args else ""
        metodo = getattr(servicio, nombre)
        texto = (
            metodo(chat) if nombre in ("miscasos", "desvincular") else metodo(chat, arg)
        )
        await update.message.reply_text(texto)

    return responder

async def _error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
        logging.warning("Error transitorio en Telegram: %s", context.error)

def main() -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    if not token:
        raise SystemExit("Falta TELEGRAM_BOT_TOKEN. Copia .env.example a .env.")

    usar_mock = os.getenv("USAR_MOCK_CASOS", "true").lower() in {"1", "true", "si"}
    url = os.getenv("CASOS_API_URL", "http://localhost:8000")
    udint_url = os.getenv("UDINT_API_URL") or url
    db_url = os.getenv("DATABASE_URL", "").strip()
    api_key = os.getenv("UDINT_API_KEY", "").strip()

    cliente = ClienteMock() if usar_mock else ClienteHTTP(url)
    repo_bd = RepositorioPostgresChatbot(db_url) if db_url else None
    notificaciones = ClienteNotificaciones(udint_url, api_key=api_key)

    app = (
        Application.builder()
        .token(token)
        .connect_timeout(20.0)
        .read_timeout(30.0)
        .write_timeout(30.0)
        .build()
    )
    app.add_error_handler(_error_handler)
    app.bot_data["servicio"] = ServicioChatbot(
        cliente, repo_bd=repo_bd, notificaciones=notificaciones
    )
    for nombre in ("vincular", "codigo", "desvincular", "caso", "resumen", "miscasos"):
        app.add_handler(CommandHandler(nombre, _handler(nombre)))
    app.add_handler(
        CommandHandler(
            "start",
            lambda u, c: u.message.reply_text(ServicioChatbot.AYUDA),
        )
    )

    logging.info(
        "Bot UDINT en marcha con %s | BD=%s | APIKey=%s",
        type(cliente).__name__,
        "ACTIVA" if repo_bd else "MEMORIA",
        "SI" if notificaciones.configurada else "NO",
    )
    app.run_polling()


if __name__ == "__main__":
    main()