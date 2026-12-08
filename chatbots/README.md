# E10 — Chatbots (PoC)

Bot de Telegram para vincular una cuenta UDINT y consultar casos del módulo de
Administración de Casos (Equipo 3).

| Ruta | Contenido |
|---|---|
| `../database/migrations/e10_tablas_chatbots.sql` | `chatbot_vinculaciones`, `chatbot_sesiones`, `chatbot_mensajes` |
| `openapi_casos.yaml` | Contrato del Eq3 que consume el bot |
| `src/chatbot.py` | Lógica: vinculación, cliente de casos (HTTP y mock) |
| `src/bot_telegram.py` | Adaptador de Telegram |
| `tests/test_chatbot.py` | Pruebas unitarias |

`chatbot.py` no importa nada de Telegram ni de la red, por eso las pruebas
corren sin token y sin backend.

Comandos: `/start` `/vincular <id_usuario>` `/codigo <código>` `/caso <folio>`
`/miscasos` `/desvincular`. Sin vinculación activa, `/caso` y `/miscasos` se rechazan.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # coloca ahí tu TELEGRAM_BOT_TOKEN
pytest -q
python -m src.bot_telegram
```

Con `USAR_MOCK_CASOS=true` (por defecto) usa datos ficticios; con `false` llama
a la API del Eq3 en `CASOS_API_URL`. La migración se aplica con `psql -d udint_db
-f ../database/migrations/e10_tablas_chatbots.sql` y requiere `usuarios` y `casos`.

Todos los registros son ficticios. `.env` está en `.gitignore`; solo se versiona
`.env.example`.

**Fuera del alcance:** persistir vinculaciones en PostgreSQL (hoy en memoria),
enviar el código por el canal oficial del usuario y autenticar contra el Eq2.
