# Módulo 4 · Capturista: casos asignados y evidencia (Equipo 4)

Captura estructurada y trazable de la evidencia OSINT de cada caso. Es el
corazón de los datos de UDINT: los Equipos 3, 5, 7, 8, 9 y 10 consumen la
evidencia que se registra aquí.

|Carpeta|Contenido|
|-|-|
|`modulo\_capturista/`|Backend en Python (FastAPI + SQLAlchemy + PostgreSQL)|
|`modulo\_capturista/migrations/`|Migración `V202611250401\_\_eq04\_capturista\_evidencias.sql`|
|`modulo\_capturista/tests/`|77 pruebas automatizadas (pytest), cobertura 95 %|
|`modulo\_capturista/docs/openapi\_eq04.json`|Contrato OpenAPI de la API de evidencia|
|`modulo\_capturista\_ui/`|Frontend en React (Vite + Tailwind CSS v4 + Lucide)|

## Requerimientos cubiertos

|Req.|Qué hace|Dónde|
|-|-|-|
|RF-04.01|Lista solo los casos asignados al usuario, con estatus y última actualización|`GET /casos-asignados`, pantalla *Casos asignados*|
|RF-04.02|Alta de 12 tipos de entidad (persona, alias, correo, teléfono, dominio, IP, perfil, ubicación, organización, vehículo, imagen, documento)|`POST /casos/{id}/evidencias`, catálogo `cap\_tipos\_entidad`|
|RF-04.03|Fuente, herramienta, fecha de obtención y capturista (tomado de la sesión)|Campos obligatorios de `evidencias`|
|RF-04.04|Archivos con hash SHA-256, validación de tipo, tamaño y firma del contenido|`POST /evidencias/{id}/archivos`, `GET /archivos/{id}/verificacion`|
|RF-04.05|Cadena de custodia de solo inserción; baja lógica, sin borrado físico|`cap\_cadena\_custodia` + triggers, `GET /evidencias/{id}/custodia`|
|RF-04.06|Relaciones entre entidades y etiquetas|`POST /evidencias/{id}/relaciones`, `/etiquetas`, `GET /casos/{id}/grafo`|
|RF-04.07|Búsqueda por texto (incluye atributos), tipo, etiqueta, capturista y fechas, con paginación|`GET /casos/{id}/evidencias`|
|RF-04.08|Formularios dinámicos: campos por tipo desde el catálogo o desde las plantillas del Eq. 5|`GET /tipos-entidad`, variable `PLANTILLAS\_URL`|

RNF de seguridad: sesión obligatoria y rol validado en el backend (solo el
rol **CAPTURISTA asignado al caso** escribe; caso CERRADO no admite cambios),
consultas parametrizadas con SQLAlchemy, limpieza de HTML contra XSS,
archivos fuera de carpetas públicas (solo se descargan por la API y antes se
verifica su hash), bitácora en `bitacora\_auditoria` con módulo `CAPTURISTA` y
solo datos ficticios.

## Puesta en marcha

### 1\. Base de datos

Correr, en orden, las migraciones comunes de la raíz del repositorio y después
la del Equipo 4:

```bash
psql -d udint\_db -f V202611160001\_\_eq02\_usuarios\_provisional.sql
psql -d udint\_db -f V202611160002\_\_eq01\_bitacora\_auditoria.sql
psql -d udint\_db -f V202611160003\_\_eq03\_casos.sql
psql -d udint\_db -f V202611160004\_\_eq03\_asignaciones\_caso.sql
psql -d udint\_db -f V202611160005\_\_eq03\_historial\_estatus\_caso.sql
psql -d udint\_db -f modulo\_4/modulo\_capturista/migrations/V202611250401\_\_eq04\_capturista\_evidencias.sql
```

La migración es idempotente (se puede correr dos veces) y ya siembra el
catálogo de los 12 tipos de entidad.

### 2\. Backend

```bash
cd modulo\_4/modulo\_capturista
python -m venv .venv \&\& source .venv/bin/activate   # en Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
cp .env.example .env          # ajustar DATABASE\_URL
python -m app.semilla         # opcional: casos y evidencia ficticios de demostración
uvicorn app.main:app --reload --port 8000
```

Documentación interactiva: [http://localhost:8000/docs](http://localhost:8000/docs)

Para probar sin PostgreSQL: `DATABASE\_URL=sqlite:///./demo\_eq04.db python -m app.semilla`
crea todo en SQLite.

### 3\. Frontend

```bash
cd modulo\_4/modulo\_capturista\_ui
npm install
cp .env.example .env          # VITE\_API\_URL=http://localhost:8000
npm run dev                   # http://localhost:5173
```

Rutas internas: `#/casos` y `#/casos/{id}`. Mientras el Equipo 2 no publique el
inicio de sesión aparece el selector **Sesión de desarrollo** (capturista 2,
capturista 3 o investigador 4). Cuando exista el JWT en `localStorage`
(`udint\_token`) el selector desaparece y se usa el token.

### 4\. Pruebas y estilo

```bash
cd modulo\_4/modulo\_capturista
pytest                       # 77 pruebas
pytest --cov=app             # cobertura
black app tests \&\& ruff check app tests
```

## API (prefijo `/api/v1/capturista`)

Todas las respuestas usan el formato común `{"ok", "data", "mensaje"}`.

|Método|Ruta|Uso|
|-|-|-|
|GET|`/casos-asignados`|Casos del usuario (filtros `estatus`, `q`)|
|GET|`/tipos-entidad`|Catálogo con campos del formulario dinámico|
|GET|`/tipos-relacion`|Tipos de relación sugeridos|
|GET|`/etiquetas`|Etiquetas existentes|
|GET|`/casos/{id\_caso}/evidencias`|Búsqueda: `q`, `tipo`, `etiqueta`, `id\_capturista`, `desde`, `hasta`, `con\_archivo`, `incluir\_bajas`, `page`, `limit`|
|POST|`/casos/{id\_caso}/evidencias`|Alta de evidencia|
|GET|`/evidencias/{id}`|Detalle (atributos, archivos, relaciones)|
|PUT|`/evidencias/{id}`|Modificación con `motivo` obligatorio (nueva versión)|
|PATCH|`/evidencias/{id}/baja`|Baja lógica con `motivo`|
|GET|`/evidencias/{id}/custodia`|Cadena de custodia completa|
|POST|`/evidencias/{id}/archivos`|Carga de archivo (`multipart/form-data`, campo `archivo`)|
|GET|`/archivos/{id}/verificacion`|Recalcula y compara el SHA-256|
|GET|`/archivos/{id}/descarga`|Descarga con sesión; bloquea si el hash no coincide|
|POST|`/evidencias/{id}/relaciones`|Relacionar con otra evidencia del mismo caso|
|PATCH|`/relaciones/{id}/baja`|Quitar relación (con motivo)|
|GET|`/casos/{id\_caso}/grafo`|Nodos y aristas para visualizar|
|POST|`/evidencias/{id}/etiquetas`|Etiquetar (crea la etiqueta si no existe)|
|DELETE|`/evidencias/{id}/etiquetas/{id\_etiqueta}`|Quitar etiqueta (no borra evidencia)|
|GET|`/casos/{id\_caso}/resumen`|**Para el Eq. 3**: totales por tipo, archivos y relaciones|
|GET|`/estadisticas`|**Para el Eq. 8**: mismo formato que su `/estadisticas/evidencias`|

### Sesión y roles

|Rol|Lectura|Escritura|
|-|-|-|
|CAPTURISTA|Casos asignados|Casos asignados que no estén cerrados|
|INVESTIGADOR|Casos asignados|—|
|ADMINISTRADOR, CONSULTOR, SERVICIO|Todos los casos|—|

`AUTH\_MODO=jwt`: `Authorization: Bearer <token>` HS256 firmado con
`JWT\_SECRETO`, reclamos `id\_usuario` (o `sub`) y `rol`.
`AUTH\_MODO=desarrollo` además acepta `X-Id-Usuario` y `X-Rol` (solo local).

## Modelo de datos

```
casos (Eq.3) 1───\* evidencias \*───1 cap\_tipos\_entidad
                    │  1
                    ├──\* cap\_archivos\_evidencia   (hash\_sha256 CHAR(64))
                    ├──\* cap\_cadena\_custodia      (solo inserción)
                    ├──\* cap\_relaciones\_evidencia (origen/destino)
                    └──\* cap\_evidencias\_etiquetas \*───1 cap\_etiquetas
```

## Dependencias con otros equipos

|Equipo|Qué se usa|Estado|
|-|-|-|
|Eq. 1|BD común y `bitacora\_auditoria` (migración V…0002)|Integrado|
|Eq. 2|JWT con `id\_usuario` y `rol`|Pendiente: se usa modo desarrollo; basta `AUTH\_MODO=jwt` y el secreto|
|Eq. 3|`casos` y `asignaciones\_caso`|Integrado (lectura)|
|Eq. 5|Plantillas de campos por tipo de entidad|Adaptador listo (`PLANTILLAS\_URL`); si no responde se usa el catálogo local|

**Nota para el Eq. 1 y el Eq. 3:** `backend/app/models.py` en `main` mapea
`bitacora\_auditoria` con columnas (`id\_auditoria`, `tipo\_evento`,
`tabla\_afectada`…) que no coinciden con la migración oficial
`V202611160002\_\_eq01\_bitacora\_auditoria.sql` (`id\_bitacora`, `modulo`,
`accion`, `entidad`…). Este módulo usa las columnas de la migración.

## Rama y Pull Request

Rama `feature/eq04-capturista` creada desde `main`; se integra por Pull Request
con al menos un revisor, sin subir `.env` reales ni archivos de evidencia.

Uso de IA: el código y la documentación se elaboraron con apoyo de un
asistente de IA (Claude) y fueron revisados y probados por el equipo.

