# Manual Técnico — Módulo Chatbots (Equipo 10)

## 1. Propósito y alcance
Este documento describe la arquitectura y operación base del módulo de chatbots (Prueba de Concepto / PoC del bot de Telegram) integrado en `main` tras la fusión del PR #29 (`feature/e10-chatbots`). El módulo permite la vinculación de cuentas, gestión de sesiones y mensajes, y consulta de casos con soporte para modo mock/memoria y servicios externos.

## 2. Estructura del código
- `chatbots/src/chatbot.py`: Lógica principal del bot, flujos de vinculación/desvinculación, normalización de folios, sesiones, mensajes y manejo de comandos/consultas.
- `chatbots/src/bot_telegram.py`: Adaptador de entrada/salida para Telegram que conecta los eventos del bot con la lógica de `chatbot.py`.
- `chatbots/tests/test_chatbot.py`: Suite de pruebas automatizadas con `pytest` (18 pruebas unitarias y de flujo).

## 3. Modelo de datos actual
La migración vigente conserva las **3 tablas base** del módulo:
- `chatbot_vinculaciones`
- `chatbot_sesiones`
- `chatbot_mensajes`

> Nota de alcance: `chatbot_bitacora_consultas` y modificaciones adicionales de esquema quedan fuera del alcance de esta entrega base.

## 4. Variables de entorno
Configurar según el entorno (local, Codespace o pruebas):
- `TELEGRAM_BOT_TOKEN`: Token del bot de Telegram proporcionado por BotFather.
- `USAR_MOCK_CASOS`: Habilita o deshabilita el modo mock/memoria para casos y pruebas (`true`/`false`).
- `CASOS_API_URL`: URL base del servicio o API de casos.
- `UDINT_API_URL`: URL base de la API institucional/UDINT.
- `UDINT_API_KEY`: Clave de API enviada en la cabecera `X-API-Key`.
- `DATABASE_URL`: Cadena de conexión a la base de datos.

## 5. Ejecución y pruebas
Desde la carpeta `chatbots/`:

```bash
# Ejecutar pruebas automatizadas
pytest -v

# Verificar compilación de código y pruebas
python -m compileall src tests

# Iniciar el bot de Telegram
python -m src.bot_telegram