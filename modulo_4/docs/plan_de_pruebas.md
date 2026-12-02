# Plan de Pruebas y Diseño de Casos de Prueba

**Proyecto:** Plataforma de Inteligencia UDINT – UPSLP  
**Equipo:** Equipo 4 – Módulo Capturista: casos asignados y evidencia  
**Responsable:** Héctor Josué Gómez Salazar    
**Actividad del cronograma:** Tarea 18   

---

## 1. Objetivo y alcance

El presente plan establece la estrategia, el ambiente, los criterios de calidad y el catálogo completo de casos de prueba para verificar y validar el **Módulo Capturista: casos asignados y evidencia** (`modulo_4/modulo_capturista` y `modulo_4/modulo_capturista_ui`).

### 1.1 Elementos bajo prueba
- **Backend (Python + FastAPI + SQLAlchemy):** Endpoints bajo `/api/v1/capturista/...`, validación de los 12 tipos de entidad OSINT, seguridad JWT/RBAC, carga y verificación de archivos con hash SHA-256, cadena de custodia inmutable, relaciones entre entidades, etiquetas, búsqueda paginada y endpoints de integración para los Equipos 3 y 8.
- **Base de datos (PostgreSQL 16):** Migración `V202611250401__eq04_capturista_evidencias.sql` ejecutada sobre las 5 migraciones comunes del repositorio, incluyendo tablas `cap_*`, restricciones `CHECK`, llaves foráneas `ON DELETE RESTRICT` y triggers de inmutabilidad.
- **Frontend (React + Vite + Tailwind CSS):** Pantallas *Casos asignados* y *Detalle de caso*, formularios dinámicos, panel de evidencia, verificación visual de SHA-256, cadena de custodia, grafo de relaciones y responsividad móvil.

### 1.2 Fuera de alcance en esta iteración (pendiente de ambiente compartido)
- Validación de firma con el emisor JWT productivo del **Equipo 2** (se prueba con `AUTH_MODO=jwt` y tokens firmados localmente con `JWT_SECRETO`).
- Consumo en vivo del servidor de plantillas del **Equipo 5** (se prueba el adaptador `PLANTILLAS_URL` mediante simulación de servicio disponible y servicio caído con *fallback*).

---

## 2. Estrategia y niveles de prueba

| Nivel | Herramientas | Objetivo principal | Meta de aprobación |
| :--- | :--- | :--- | :--- |
| **Pruebas Unitarias (`PU`)** | `pytest`, `TestClient` (FastAPI), SQLite en memoria, `coverage.py` | Verificar lógica de negocio, validaciones Pydantic, seguridad RBAC, SHA-256, custodia, relaciones, etiquetas, búsqueda y adaptadores de forma aislada y rápida. | 100 % de casos aprobados; cobertura de sentencias $\ge 80\%$. |
| **Pruebas de Integración BD (`PI`)** | PostgreSQL 16, `psql`, migraciones oficiales | Validar la compatibilidad con el esquema central, idempotencia de migraciones, triggers de no borrado físico y solo inserción, y consultas agregadas reales. | 100 % de verificaciones sin errores SQL. |
| **Pruebas de Aceptación UI (`PA`)** | Playwright sobre React + FastAPI + PostgreSQL | Validar los flujos completos desde la perspectiva del Capturista e Investigador, mensajes de error en formularios, verificación visual y diseño responsivo. | 100 % de escenarios aprobados sin errores inesperados en consola. |

---

## 3. Ambiente, datos de prueba y cumplimiento LFPDPPP

### 3.1 Entorno de ejecución
- **Backend:** Python 3.12+, FastAPI, SQLAlchemy 2, `pytest`, `pytest-cov`, `httpx`.
- **Base de datos:** SQLite en memoria (para pruebas unitarias aisladas) y PostgreSQL 16 (`udint_db`) para integración y aceptación.
- **Frontend:** Node.js + Vite (`http://localhost:5173`) apuntando al backend (`http://localhost:8000`).

### 3.2 Política de datos de prueba (LFPDPPP)
Queda estrictamente prohibido utilizar datos personales reales. Todos los conjuntos de prueba emplean exclusivamente:
- **Personas y organizaciones ficticias** del caso común.
- **Dominios reservados** con terminación `.example` (RFC 2606).
- **Direcciones IP de documentación** (RFC 5737, p. ej. `192.0.2.0/24`, `198.51.100.0/24`).
- **Escenario base unitario:** 4 casos ficticios por ejecución (dos asignados activos al capturista 2, uno asignado a otro capturista y uno con estatus `CERRADO`) y un directorio temporal aislado para archivos adjuntos.

---

## 4. Criterios de entrada, salida y suspensión

- **Criterios de entrada:** Migración `V202611250401` lista, contrato `openapi_eq04.json` actualizado, código formateado con `black`/`ruff` sin errores de sintaxis y ambiente local configurado con `.env`.
- **Criterios de salida:** 100 % de las pruebas unitarias (`PU-01` a `PU-30`), de integración (`PI-01` a `PI-07`) y de aceptación (`PA-01` a `PA-10`) en estado aprobado; cobertura $\ge 80\%$; cero defectos críticos o de seguridad abiertos.
- **Criterios de suspensión:** Fallo en la aplicación de las migraciones comunes del Equipo 1/Equipo 3 o vulneración en los triggers de no borrado físico / inmutabilidad de custodia.

---

## 5. Diseño de Casos de Prueba Unitarias (`PU-01` a `PU-30`)

Las pruebas unitarias se organizan dentro de `modulo_4/modulo_capturista/tests/` (`test_seguridad.py`, `test_casos_asignados.py`, `test_evidencias.py`, `test_validacion.py`, `test_archivos.py`, `test_relaciones.py`, `test_plantillas.py` y `test_integracion.py`), cubriendo 30 escenarios (75 ejecuciones incluyendo pruebas parametrizadas).

### 5.1 Seguridad, autenticación y control de acceso (`RNF`)

| ID | Req. | Escenario de prueba | Datos / Condición de entrada | Resultado esperado |
| :--- | :--- | :--- | :--- | :--- |
| **PU-01** | RNF | Petición sin sesión | Llamada a endpoint protegido sin header `Authorization` ni headers de desarrollo. | HTTP `401` con mensaje *"Se requiere una sesión válida"*. |
| **PU-02** | RNF | Validación de JWT | Token JWT HS256 válido, token con firma alterada y token expirado (`AUTH_MODO=jwt`). | Acepta el válido (`200`); rechaza los otros dos con HTTP `401`. |
| **PU-03** | RNF | Rol desconocido | Petición con rol no reconocido (`X-Rol: HACKER`). | HTTP `403 Forbidden`. |
| **PU-11** | RNF | Sanitización XSS en campos de texto | Entrada con etiquetas `<script>` e `<img onerror=...>` en atributos o notas. | Se almacena limpio sin etiquetas HTML ejecutables. |
| **PU-12** | RNF | Restricción de escritura por rol y asignación | Capturista no asignado al caso y usuario con rol `INVESTIGADOR` intentan registrar evidencia. | HTTP `403 Forbidden` en ambos casos. |
| **PU-13** | RNF | Bloqueo de captura en caso cerrado | Capturista asignado intenta registrar o modificar evidencia en un caso con estatus `CERRADO`. | HTTP `409 Conflict`. |
| **PU-19** | RNF | Prevención de *Path Traversal* en archivos | Carga de archivo con nombre malicioso `../../etc/notas.txt`. | Nombre sanitizado a `notas.txt` guardado estrictamente dentro del subdirectorio `caso_1/`. |
| **PU-30** | RNF | Auditoría y envoltorio estándar de API | Operaciones de alta y consulta de evidencia. | Inserta `CREAR_EVIDENCIA` y `CONSULTAR_EVIDENCIA` en `bitacora_auditoria` con `modulo = 'CAPTURISTA'`; respuestas siguen `{"ok", "data", "mensaje"}`. |

### 5.2 Casos asignados (`RF-04.01`)

| ID | Req. | Escenario de prueba | Datos / Condición de entrada | Resultado esperado |
| :--- | :--- | :--- | :--- | :--- |
| **PU-04** | RF-04.01 | Aislamiento de casos asignados | `GET /casos-asignados` como capturista 2 (tiene 0001, 0002 y 0004; 0003 es de otro usuario). | Devuelve únicamente 0001, 0002 y 0004; nunca expone el caso 0003. |
| **PU-05** | RF-04.01 | Conteo de evidencias y última actualización | Captura de una nueva evidencia seguida de `GET /casos-asignados`. | Incrementa `total_evidencias` y actualiza `ultima_actualizacion` con la marca temporal más reciente. |
| **PU-06** | RF-04.01 | Filtrado por estatus y búsqueda de texto | Parámetros `estatus` y `q` (folio o título) en `GET /casos-asignados`. | Devuelve únicamente los casos asignados que coinciden con ambos filtros. |

### 5.3 Captura de los 12 tipos de entidad y metadatos (`RF-04.02`, `RF-04.03`)

| ID | Req. | Escenario de prueba | Datos / Condición de entrada | Resultado esperado |
| :--- | :--- | :--- | :--- | :--- |
| **PU-07** | RF-04.02 | Alta parametrizada de los 12 tipos de entidad | `POST /casos/{id}/evidencias` con carga válida para cada una de las 12 claves (`PERSONA` a `DOCUMENTO`). | HTTP `201 Created` y extracción correcta de `valor_principal` en los 12 casos. |
| **PU-08** | RF-04.02 | Rechazo de 10 entradas inválidas | Correo mal formado, IP inválida, dominio inválido, teléfono inválido, URL `javascript:`, opción inexistente, campo obligatorio faltante, campo inventado, número y fecha mal formados. | HTTP `422 Unprocessable Entity` indicando el campo y el motivo específico. |
| **PU-09** | RF-04.03 | Registro obligatorio de procedencia | Alta con `fuente`, `herramienta` y `fecha_obtencion`. | Almacena todos los metadatos y asigna `id_capturista` automáticamente desde la sesión (ignorando cualquier intento externo). |
| **PU-10** | RF-04.03 | Rechazo de fecha de obtención futura | `fecha_obtencion` posterior a la fecha actual del servidor. | HTTP `422 Unprocessable Entity`. |

### 5.4 Archivos adjuntos e integridad SHA-256 (`RF-04.04`)

| ID | Req. | Escenario de prueba | Datos / Condición de entrada | Resultado esperado |
| :--- | :--- | :--- | :--- | :--- |
| **PU-14** | RF-04.04 | Carga válida de imagen PNG | `POST /evidencias/{id}/archivos` con PNG legítimo. | HTTP `201`; `hash_sha256` coincide exactamente con `hashlib.sha256`, tamaño y `tipo_mime` correctos. |
| **PU-15** | RF-04.04 | Control de acceso en descarga de archivos | `GET /archivos/{id}/descarga` sin sesión, como otro capturista y como capturista autorizado. | HTTP `401`, `403` y `200` respectivamente; el `200` entrega el binario íntegro con header `X-Hash-SHA256`. |
| **PU-16** | RF-04.04 | Detección de alteración de archivo en disco | Modificación directa de bytes del archivo en almacenamiento seguida de verificación y descarga. | `/verificacion` retorna `integro: false`; `/descarga` se bloquea con HTTP `409`; registra ambos eventos en `cap_cadena_custodia`. |
| **PU-17** | RF-04.04 | Rechazo de tipos MIME y firmas falsas | Carga de `.exe`, PDF con cabecera falsa y PDF enviado a una evidencia tipo `IMAGEN`. | HTTP `415 Unsupported Media Type` en los tres casos. |
| **PU-18** | RF-04.04 | Límites de tamaño de archivo | Archivo que supera el límite configurado y archivo de 0 bytes. | HTTP `413` (sin dejar archivos parciales en disco) y HTTP `422` para archivo vacío. |

### 5.5 Cadena de custodia sin borrado físico (`RF-04.05`)

| ID | Req. | Escenario de prueba | Datos / Condición de entrada | Resultado esperado |
| :--- | :--- | :--- | :--- | :--- |
| **PU-20** | RF-04.05 | Generación automática de custodia al alta | Creación de una evidencia nueva y consulta a `GET /evidencias/{id}/custodia`. | Existe movimiento `ALTA` con `version = 1`, `datos_nuevos` completos e `id_usuario`. |
| **PU-21** | RF-04.05 | Modificación versionada con motivo | `PUT /evidencias/{id}` cambiando herramienta de `"Holehe"` a `"theHarvester"` con motivo válido. | Incrementa a `version = 2`; custodia guarda `datos_anteriores` y `datos_nuevos` exactos. |
| **PU-22** | RF-04.05 | Rechazo de modificación sin motivo o sin cambios | `PUT` omitiendo `motivo` y `PUT` enviando valores idénticos a los actuales. | HTTP `422` (sin motivo) y HTTP `400` (sin cambios). |
| **PU-23** | RF-04.05 | Baja lógica y prohibición de DELETE físico | `PATCH /evidencias/{id}/baja` con motivo; intento de `DELETE /evidencias/{id}` e intento de editar la evidencia dada de baja. | Baja conservada (visible con `incluir_bajas=true`); `DELETE` devuelve HTTP `405`; edición posterior rechazada. |

### 5.6 Relaciones, etiquetas, búsqueda, plantillas e integración (`RF-04.06` a `RF-04.08`)

| ID | Req. | Escenario de prueba | Datos / Condición de entrada | Resultado esperado |
| :--- | :--- | :--- | :--- | :--- |
| **PU-24** | RF-04.06 | Creación de cadena de relaciones y grafo | Relaciones `Persona → Correo → Dominio` dentro del mismo caso y consulta a `GET /casos/{id}/grafo`. | Relaciones con dirección (`SALIENTE`/`ENTRANTE`); grafo retorna 3 nodos y 2 aristas. |
| **PU-25** | RF-04.06 | Reglas de integridad de relaciones | Relación duplicada, inversa duplicada, autorrelación, tipo inválido y destino de otro caso. | HTTP `409`, `409`, `422`, `422` y `422` respectivamente. |
| **PU-26** | RF-04.06 | Gestión completa de etiquetas | Asignar etiqueta, reasignar duplicada, filtrar por etiqueta y retirar etiqueta. | HTTP `201`, `409`, filtrado exacto y movimiento `QUITAR_ETIQUETA` en custodia (sin borrar evidencia). |
| **PU-27** | RF-04.07 | Búsqueda avanzada, comodines y paginación | Búsqueda por texto libre (incluyendo `JSONB`), tipo, fechas, comodín `%` literal y `page`/`limit`. | Resultados exactos; el carácter `%` se escapa y no devuelve toda la tabla. |
| **PU-28** | RF-04.08 | Adaptador de plantillas del Equipo 5 | Simulación de `PLANTILLAS_URL` respondiendo esquema personalizado y simulación de caída/timeout. | Usa y valida los campos del Equipo 5 cuando responde; hace *fallback* transparente al catálogo local si falla. |
| **PU-29** | Integración | Endpoints para Equipo 3 y Equipo 8 | `GET /casos/{id}/resumen` y `GET /estadisticas` con distintos roles. | Cumple estructura acordada; `/estadisticas` solo permite `ADMINISTRADOR`, `CONSULTOR` o `SERVICIO`. |

---

## 6. Diseño de Casos de Prueba de Integración con PostgreSQL (`PI-01` a `PI-07`)

Se ejecutan sobre una instancia limpia de **PostgreSQL 16** (`udint_db`) aplicando en orden las migraciones comunes (`V202611160001` a `V202611160005`) y `V202611250401__eq04_capturista_evidencias.sql`.

| ID | Verificación de integración | Procedimiento | Criterio de aprobación |
| :--- | :--- | :--- | :--- |
| **PI-01** | Ejecución encadenada de migraciones | Aplicar las 5 migraciones comunes + `V202611250401` desde cero. | Creación completa de tablas, índices, FKs y triggers sin errores. |
| **PI-02** | Idempotencia de la migración Eq. 4 | Ejecutar `V202611250401` una segunda vez sobre la misma BD. | Finaliza sin errores ni duplicación de registros en `cap_tipos_entidad`. |
| **PI-03** | Semilla del catálogo OSINT | Consultar `SELECT COUNT(*) FROM cap_tipos_entidad WHERE activo`. | Retorna exactamente los 12 tipos de entidad con sus esquemas `JSONB`. |
| **PI-04** | Flujo transaccional vía API sobre PostgreSQL | Cargar 10 evidencias, 1 archivo, 7 relaciones, 4 etiquetas y 1 modificación usando la API real. | Persistencia correcta y generación sincronizada de registros en `cap_cadena_custodia` y `bitacora_auditoria`. |
| **PI-05** | Trigger de no borrado físico en `evidencias` | Ejecutar `DELETE FROM evidencias WHERE id_evidencia = 1;` directo en SQL. | PostgreSQL rechaza la operación con excepción *"La evidencia no se borra físicamente"*. |
| **PI-06** | Trigger de solo inserción en `cap_cadena_custodia` | Ejecutar `UPDATE cap_cadena_custodia SET motivo = 'alterado';` directo en SQL. | PostgreSQL rechaza la operación con excepción de tabla de solo inserción. |
| **PI-07** | Consultas agregadas de integración en PostgreSQL | Invocar `GET /casos/{id}/resumen` y `GET /estadisticas` contra PostgreSQL. | Respuestas `200 OK` con conteos exactos y sin errores de tipos/agrupación SQL. |

---

## 7. Diseño de Casos de Prueba de Aceptación de Interfaz (`PA-01` a `PA-10`)

Automatizadas con **Playwright** sobre el navegador contra el frontend React y el backend conectado a PostgreSQL.

| ID | Escenario de usuario | Pasos principales | Criterio de aceptación |
| :--- | :--- | :--- | :--- |
| **PA-01** | Ingreso como Capturista | Abrir vista principal del módulo con sesión de Capturista. | Muestra sus casos asignados con estatus, prioridad, conteo de evidencias y última actualización. |
| **PA-02** | Apertura de detalle de caso | Seleccionar un caso de la lista. | Despliega tabla de evidencia con tipo, fuente, herramienta, fecha, etiquetas e indicador de archivos. |
| **PA-03** | Consulta de detalle y navegación por relaciones | Abrir detalle de una entidad `PERSONA` con vínculos. | Muestra atributos, procedencia, etiquetas y relaciones navegables hacia las entidades destino. |
| **PA-04** | Verificación visual de integridad SHA-256 | Abrir archivo adjunto y pulsar botón de verificación. | Muestra hash SHA-256 completo en fuente monoespaciada (`font-mono`) y distintivo *"Íntegro"*. |
| **PA-05** | Revisión de cadena de custodia | Consultar pestaña de custodia de un teléfono modificado. | Lista la modificación con su motivo y el detalle del cambio (antes y después). |
| **PA-06** | Alta interactiva de nueva evidencia | Pulsar *Nueva evidencia*, elegir `CORREO`, completar formulario dinámico y guardar. | Muestra notificación de éxito y la evidencia aparece inmediatamente en el listado. |
| **PA-07** | Búsqueda libre en el caso | Escribir `"boletos"` en la barra de búsqueda del caso. | Filtra evidencias coincidiendo por valor principal, fuente y atributos internos. |
| **PA-08** | Retroalimentación de validación en formulario | Intentar registrar una `IP` con valor `999.10.10.10`. | La interfaz muestra *"Dirección IP: dirección IP no válida"* y no persiste el registro. |
| **PA-09** | Vista de solo lectura para Investigador | Cambiar sesión a rol `INVESTIGADOR` y abrir un caso asignado. | Muestra aviso de solo lectura y oculta botones de captura, edición y baja. |
| **PA-10** | Adaptabilidad móvil (390 px) | Redimensionar viewport a `390px` de ancho. | La lista de casos y paneles se adaptan sin desbordamiento horizontal. |

---

## 8. Matriz de Trazabilidad (Requisitos → Pruebas)

| Requisito | Pruebas Unitarias | Pruebas de Integración | Pruebas de Aceptación |
| :--- | :--- | :--- | :--- |
| **RF-04.01** (Casos asignados) | PU-04, PU-05, PU-06 | PI-01 | PA-01, PA-10 |
| **RF-04.02** (12 tipos de entidad) | PU-07, PU-08 | PI-03, PI-04 | PA-02, PA-06, PA-08 |
| **RF-04.03** (Metadatos trazabilidad) | PU-09, PU-10 | PI-04 | PA-02, PA-03 |
| **RF-04.04** (Archivos y SHA-256) | PU-14, PU-15, PU-16, PU-17, PU-18 | PI-04 | PA-04 |
| **RF-04.05** (Cadena de custodia) | PU-20, PU-21, PU-22, PU-23 | PI-04, PI-05, PI-06 | PA-05 |
| **RF-04.06** (Relaciones y etiquetas) | PU-24, PU-25, PU-26 | PI-04 | PA-03 |
| **RF-04.07** (Búsqueda y filtros) | PU-27 | PI-04 | PA-07 |
| **RF-04.08** (Formularios dinámicos) | PU-28 | PI-03 | PA-06 |
| **Integración Eq. 3 / Eq. 8** | PU-29 | PI-07 | — |
| **RNF Seguridad / Auditoría / UI** | PU-01, PU-02, PU-03, PU-11, PU-12, PU-13, PU-19, PU-30 | PI-01, PI-02, PI-04 | PA-08, PA-09, PA-10 |

---

## 9. Gestión de defectos

Todo defecto detectado durante la ejecución de pruebas se documenta en el **Reporte de Pruebas** (`Reporte_Pruebas_Equipo4`) con un identificador secuencial (`DEF-XX`), descripción del fallo, causa raíz, corrección aplicada y verificación de regresión mediante la re-ejecución completa de `pytest` y Playwright.
