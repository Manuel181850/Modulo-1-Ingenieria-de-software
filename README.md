# Modulo-1-Ingenieria-de-software
# Plataforma UDINT

## Arranque rápido con Docker
1. Levantar servicios: `docker compose up --build`
2. Las migraciones montadas en `/docker-entrypoint-initdb.d/` se ejecutan solo al inicializar un volumen de PostgreSQL vacío.
3. Para aplicar esta migración a una base existente sin borrar sus datos: `docker compose exec -T db psql -U udint_user -d udint_db -f /docker-entrypoint-initdb.d/10_capturista_plantillas.sql`

> No uses `docker compose down -v` para aplicar migraciones en una base con datos: `-v` elimina el volumen de PostgreSQL.

## URLs locales
- Frontend unificado: http://localhost:5173
- Backend API (Swagger): http://localhost:8000/docs
- PostgreSQL (pgvector): localhost:5432

## Reglas de contribución
- Crear rama `feature/eqXX-<tarea>` desde `main` y abrir Pull Request.
- Vistas frontend dentro de `frontend/src/modules/<modulo>/`.
- Migraciones SQL en la raíz con formato `V<AAAAMMDDHHMM>__eqXX_<nombre>.sql`.
Documentos y código del proyecto final UDINT.

- `backend/`: API de casos.
- `skill-alexa/`: skill de voz del equipo 11. Ver `skill-alexa/README.md`.
