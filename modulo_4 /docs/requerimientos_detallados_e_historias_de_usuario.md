# Requerimientos Detallados e Historias de Usuario

**Proyecto:** Plataforma de Inteligencia UDINT – UPSLP  
**Equipo:** Equipo 4 – Módulo Capturista: casos asignados y evidencia  
**Responsable:** Héctor Josué Gómez Salazar   
**Actividad del cronograma:** Tarea 8    

---

## 1. Alcance y roles del módulo

El Módulo Capturista es la fuente estructurada y trazable de evidencia OSINT de la plataforma UDINT.

| Rol | Permisos en el módulo |
| :--- | :--- |
| **CAPTURISTA** | Consulta únicamente sus casos asignados; registra, edita, relaciona, etiqueta y da de baja lógica evidencia en casos que no estén en estatus `CERRADO`. |
| **INVESTIGADOR** | Consulta de solo lectura sobre los casos que tiene asignados. |
| **ADMINISTRADOR / CONSULTOR / SERVICIO** | Consulta de evidencia de todos los casos y acceso a los endpoints de integración (`/resumen` y `/estadisticas`). |

---

## 2. Requerimientos Funcionales (`RF-04.01` a `RF-04.08`)

- **RF-04.01 — Listado de casos asignados:** El sistema debe mostrar al usuario únicamente los casos en los que cuenta con una asignación activa (`asignaciones_caso`), incluyendo folio, título, categoría, prioridad, estatus, `roles_en_caso`, `fecha_asignacion`, `total_evidencias` y `ultima_actualizacion`, con filtros por estatus y texto (`q`).
- **RF-04.02 — Alta estructurada de 12 tipos de entidad OSINT:** El capturista debe poder registrar evidencias tipificadas según el catálogo `cap_tipos_entidad` (`PERSONA`, `ALIAS`, `CORREO`, `TELEFONO`, `DOMINIO`, `IP`, `PERFIL_RED_SOCIAL`, `UBICACION`, `ORGANIZACION`, `VEHICULO`, `IMAGEN`, `DOCUMENTO`), con validación de formato por tipo de campo y extracción automática de `valor_principal`.
- **RF-04.03 — Metadatos obligatorios de procedencia:** Todo registro de evidencia debe exigir `fuente`, `herramienta` y `fecha_obtencion` (no futura). El campo `id_capturista` se asigna exclusivamente desde la sesión autenticada.
- **RF-04.04 — Carga segura de archivos e integridad SHA-256:** El sistema debe permitir adjuntar archivos (PDF, PNG, JPG, GIF, WEBP, TXT, CSV, JSON, DOCX, XLSX; máx. 20 MB por defecto), validar extensión y firma binaria (MIME real), almacenarlos fuera de rutas públicas (`ALMACEN_DIR`), calcular su hash `SHA-256`, ofrecer verificación de integridad (`GET /archivos/{id}/verificacion`) y comprobar el hash antes de cada descarga (`GET /archivos/{id}/descarga`).
- **RF-04.05 — Cadena de custodia inmutable y sin borrado físico:** Toda alta, modificación (con `motivo` obligatorio y versionamiento incremental), baja lógica (`PATCH /evidencias/{id}/baja`), carga/descarga/verificación de archivo, relación o etiqueta debe registrarse en `cap_cadena_custodia` (solo inserción). El borrado físico está prohibido tanto en la API (HTTP `405`) como por trigger en PostgreSQL.
- **RF-04.06 — Relaciones entre entidades y etiquetas:** El capturista debe poder crear y dar de baja lógica relaciones dirigidas entre dos evidencias distintas del mismo caso, visualizar el grafo de nodos y aristas (`GET /casos/{id}/grafo`), así como asignar y retirar etiquetas (`cap_etiquetas`) registrando el movimiento en custodia.
- **RF-04.07 — Búsqueda y filtrado avanzado con paginación:** El sistema debe permitir buscar evidencias dentro de un caso mediante texto libre `q` (buscando en `valor_principal`, `atributos`, `fuente`, `herramienta` y `notas`, escapando comodines `%`) y combinar filtros dedicados por `tipo`, `etiqueta` (filtro independiente del texto libre), `id_capturista`, rango de fechas (`desde`, `hasta`), `con_archivo`, `incluir_bajas` y paginación (`page`, `limit`).
- **RF-04.08 — Formularios dinámicos e integración con plantillas:** Los campos de cada tipo de entidad se cargan dinámicamente desde `GET /api/v1/capturista/tipos-entidad` (propiedad `campos`). Si `PLANTILLAS_URL` (Equipo 5) está disponible se consumen sus plantillas (`origen_plantilla = EQUIPO_5`); si no responde, se aplica *fallback* automático al catálogo local (`CATALOGO_LOCAL`).

### Requisitos derivados de integración inter-equipos
- **Integración con Equipo 3 (Administración de casos):** Exponer `GET /api/v1/capturista/casos/{id_caso}/resumen` con totales de evidencias activas, archivos, relaciones, capturistas, última captura y desglose por tipo de entidad.
- **Integración con Equipo 8 (Reportes):** Exponer `GET /api/v1/capturista/estadisticas` (roles `ADMINISTRADOR`, `CONSULTOR` o `SERVICIO`) con totales por tipo de entidad y por capturista.

---

## 3. Requerimientos No Funcionales (`RNF`)

- **RNF-04.01 — Autenticación y autorización:** Todas las rutas bajo `/api/v1/capturista` validan sesión JWT HS256 (`AUTH_MODO=jwt`) o encabezados locales en desarrollo (`AUTH_MODO=desarrollo`), verificando rol y asignación al caso en backend.
- **RNF-04.02 — Seguridad de entradas y archivos:** Consultas parametrizadas con SQLAlchemy, sanitización contra XSS (eliminación de etiquetas HTML), prevención de *Path Traversal* y permisos `600` en archivos almacenados.
- **RNF-04.03 — Auditoría institucional:** Toda operación relevante inserta un evento en `bitacora_auditoria` con `modulo = 'CAPTURISTA'`.
- **RNF-04.04 — Formato estándar de respuestas:** Todas las respuestas JSON (incluyendo errores `422` de validación) siguen el envoltorio `{"ok": bool, "data": ..., "mensaje": str}`.
- **RNF-04.05 — Privacidad (LFPDPPP):** Uso estricto de datos ficticios, dominios `.example` e IPs RFC 5737.
- **RNF-04.06 — Usabilidad y responsividad:** Interfaz React + Tailwind CSS adaptable a pantallas móviles (390 px) con retroalimentación clara por campo.
- **RNF-04.07 — Contrato de API verificable:** Especificación en **OpenAPI 3.1.0** (`docs/openapi_eq04.json`) validada automáticamente por `pytest`.

---

## 4. Historias de Usuario y Criterios de Aceptación

### HU-01: Consultar casos asignados (`RF-04.01`)
**Como** Capturista, **quiero** ver únicamente los casos que tengo asignados con su estatus y conteo de evidencias, **para** enfocarme en mis expedientes activos.
- **CA-01:** `GET /api/v1/capturista/casos-asignados` devuelve solo casos con asignación activa para el usuario autenticado.
- **CA-02:** Si el usuario intenta consultar evidencias de un caso no asignado, el backend responde HTTP `403` con el mensaje **«No tiene asignado este caso»**.
- **CA-03:** Permite filtrar por `estatus` y texto `q` (folio o título).

### HU-02: Capturar evidencia estructurada con procedencia (`RF-04.02`, `RF-04.03`, `RF-04.08`)
**Como** Capturista, **quiero** elegir uno de los 12 tipos de entidad y llenar su formulario dinámico junto con fuente, herramienta y fecha, **para** registrar hallazgos OSINT consistentes y trazables.
- **CA-01:** `POST /api/v1/capturista/casos/{id_caso}/evidencias` valida cada campo según su tipo (`correo`, `ip`, `dominio`, `telefono`, `url`, `fecha`, `numero`, `seleccion`) y responde `422` con `{"ok": false, "data": ..., "mensaje": ...}` ante datos inválidos o fechas futuras.
- **CA-02:** Asigna `id_capturista` automáticamente desde la sesión.
- **CA-03:** Si el caso está `CERRADO`, rechaza el registro con HTTP `409`.

### HU-03: Adjuntar, verificar y descargar archivos con SHA-256 (`RF-04.04`)
**Como** Capturista, **quiero** subir archivos de evidencia con cálculo automático de SHA-256 y verificar su integridad antes de descargarlos, **para** garantizar que no fueron alterados.
- **CA-01:** `POST /api/v1/capturista/evidencias/{id_evidencia}/archivos` calcula el `hash_sha256` en servidor y devuelve `201`.
- **CA-02:** Si el tipo de archivo o su firma binaria no está permitido (o si se sube un PDF a una entidad `IMAGEN`), responde HTTP **`415`**. Si excede `MAX_ARCHIVO_MB`, responde HTTP **`413`** sin dejar archivos parciales. Si está vacío, responde `422`.
- **CA-03:** `GET /api/v1/capturista/archivos/{id_archivo}/descarga` verifica el hash antes de entregar el archivo con header `X-Hash-SHA256`; si el archivo fue alterado bloquea la descarga con `409` y si ya no existe en disco responde `410`.

### HU-04: Editar o dar de baja evidencia preservando cadena de custodia (`RF-04.05`)
**Como** Capturista, **quiero** modificar o desactivar una evidencia indicando el motivo, **para** corregir datos sin perder el historial forense.
- **CA-01:** `PUT /api/v1/capturista/evidencias/{id_evidencia}` exige `motivo` (mín. 5 caracteres), incrementa `version` y guarda `datos_anteriores` y `datos_nuevos` en `cap_cadena_custodia`. Sin cambios responde `400`; sin motivo responde `422`.
- **CA-02:** `PATCH /api/v1/capturista/evidencias/{id_evidencia}/baja` marca `activo = FALSE` con `motivo` obligatorio; `DELETE /evidencias/{id}` responde `405`.
- **CA-03:** `GET /api/v1/capturista/evidencias/{id_evidencia}/custodia` muestra todos los movimientos en orden cronológico descendente.

### HU-05: Relacionar entidades, etiquetar y visualizar grafo (`RF-04.06`)
**Como** Capturista, **quiero** vincular entidades del mismo caso, etiquetarlas y verlas en un grafo, **para** identificar patrones de la investigación.
- **CA-01:** `POST /api/v1/capturista/evidencias/{id_evidencia}/relaciones` impide autorrelaciones (`422`), vínculos entre casos distintos (`422`) y duplicados activos en cualquier dirección (`409`).
- **CA-02:** `GET /api/v1/capturista/casos/{id_caso}/grafo` entrega `nodos` y `aristas` listos para renderizado interactivo.
- **CA-03:** Asignar o quitar etiquetas (`POST`/`DELETE .../etiquetas`) registra los eventos `ETIQUETA` y `QUITAR_ETIQUETA` en custodia sin borrar la evidencia.

### HU-06: Buscar y filtrar evidencias del caso (`RF-04.07`)
**Como** Capturista o Investigador, **quiero** buscar evidencia por texto, tipo, etiqueta o fechas, **para** localizar datos clave rápidamente.
- **CA-01:** `GET /api/v1/capturista/casos/{id_caso}/evidencias` filtra por texto `q` (valor, atributos, fuente, herramienta y notas), `tipo`, `etiqueta` (filtro dedicado), `id_capturista`, `desde`, `hasta`, `con_archivo` e `incluir_bajas`, devolviendo resultados paginados (`total`, `page`, `limit`, `items`).