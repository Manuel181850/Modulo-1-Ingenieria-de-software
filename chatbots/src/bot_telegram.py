"""Adaptador de Telegram: traduce comandos a llamadas de ServicioChatbot.

Toda la lógica vive en chatbot.py, por eso aquí no hay pruebas.
Ejecutar: python -m src.bot_telegram   (requiere TELEGRAM_BOT_TOKEN)
"""

from __future__ import annotations

import logging
import os

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from .chatbot import ClienteHTTP, ClienteMock, ServicioChatbot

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


def main() -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    if not token:
        raise SystemExit("Falta TELEGRAM_BOT_TOKEN. Copia .env.example a .env.")

    usar_mock = os.getenv("USAR_MOCK_CASOS", "true").lower() in {"1", "true", "si"}
    url = os.getenv("CASOS_API_URL", "http://localhost:8000")
    cliente = ClienteMock() if usar_mock else ClienteHTTP(url)

    app = Application.builder().token(token).build()
    app.bot_data["servicio"] = ServicioChatbot(cliente)
    for nombre in ("vincular", "codigo", "desvincular", "caso", "miscasos"):
        app.add_handler(CommandHandler(nombre, _handler(nombre)))
    app.add_handler(
        CommandHandler(
            "start",
            lambda u, c: u.message.reply_text(ServicioChatbot.AYUDA),
        )
    )

    logging.info("Bot UDINT en marcha con %s", type(cliente).__name__)
    app.run_polling()


if __name__ == "__main__":
    main()
