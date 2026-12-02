# Diseño del Modelo de Datos: Evidencia y Cadena de Custodia

**Proyecto:** Plataforma de Inteligencia UDINT – UPSLP    
**Equipo:** Equipo 4 – Módulo Capturista: casos asignados y evidencia  
**Responsable:** Héctor Josué Gómez Salazar  
**Actividad del cronograma:** Tarea 9   
**Migración SQL:** `modulo_4/modulo_capturista/migrations/V202611250401__eq04_capturista_evidencias.sql`  
**Motor de BD:** PostgreSQL 16 (compatible con `JSONB`, `INET`, índices `GIN` y triggers PL/pgSQL)  


---

## 1. Decisiones de diseño y alineación con el esquema central

El modelo del Módulo Capturista se integra con las tablas comunes `usuarios` (Equipo 2), `casos` y `asignaciones_caso` (Equipo 3), y escribe eventos desde la aplicación en `bitacora_auditoria` (Equipo 1):

- **Convención de nombres:** `snake_case` en español y prefijo `cap_` para las tablas auxiliares propias del módulo (`cap_tipos_entidad`, `cap_archivos_evidencia`, `cap_cadena_custodia`, `cap_relaciones_evidencia`, `cap_etiquetas`, `cap_evidencias_etiquetas`), manteniendo `evidencias` como tabla principal compartida.
- **Sin borrado físico (`RF-04.05`):** Baja lógica mediante `activo = FALSE`. Los triggers `trg_evidencias_sin_borrado` (bloquea `DELETE` en `evidencias`) y `trg_custodia_solo_insercion` (bloquea `UPDATE` y `DELETE` en `cap_cadena_custodia`) garantizan la integridad forense a nivel de motor.
- **Modelo híbrido (`RF-04.02`, `RF-04.08`):** Columnas fijas para procedencia y versionamiento (`fuente`, `herramienta`, `fecha_obtencion`, `version`) combinadas con `atributos` (`JSONB` con índice `GIN`) y catálogo dinámico en `cap_tipos_entidad`.

---

## 2. Diagrama Entidad-Relación (Mermaid)

```mermaid
erDiagram
    casos ||--o{ evidencias : "contiene"
    cap_tipos_entidad ||--o{ evidencias : "tipifica"
    usuarios ||--o{ evidencias : "captura"
    evidencias ||--o{ cap_archivos_evidencia : "adjunta"
    usuarios ||--o{ cap_archivos_evidencia : "carga"
    evidencias ||--o{ cap_cadena_custodia : "registra"
    usuarios ||--o{ cap_cadena_custodia : "ejecuta"
    evidencias ||--o{ cap_relaciones_evidencia : "origen"
    evidencias ||--o{ cap_relaciones_evidencia : "destino"
    usuarios ||--o{ cap_relaciones_evidencia : "crea"
    evidencias ||--o{ cap_evidencias_etiquetas : "tiene"
    cap_etiquetas ||--o{ cap_evidencias_etiquetas : "clasifica"

    cap_tipos_entidad {
        int id_tipo_entidad PK
        varchar clave UK
        varchar nombre
        text descripcion
        jsonb atributos
        boolean requiere_archivo
        boolean activo
    }

    evidencias {
        int id_evidencia PK
        int id_caso FK
        int id_tipo_entidad FK
        varchar valor_principal
        jsonb atributos
        varchar fuente
        varchar herramienta
        timestamptz fecha_obtencion
        int id_capturista FK
        text notas
        int version
        boolean activo
        timestamptz fecha_registro
        timestamptz fecha_ultima_modificacion
    }

    cap_archivos_evidencia {
        int id_archivo PK
        int id_evidencia FK
        varchar nombre_original
        varchar clave_almacenamiento UK
        varchar tipo_mime
        bigint tamano_bytes
        char hash_sha256
        int id_usuario_carga FK
        timestamptz fecha_carga
        boolean activo
    }

    cap_cadena_custodia {
        bigint id_movimiento PK
        int id_evidencia FK
        varchar accion
        int version
        jsonb datos_anteriores
        jsonb datos_nuevos
        text motivo
        int id_usuario FK
        inet ip_origen
        timestamptz fecha_movimiento
    }

    cap_relaciones_evidencia {
        int id_relacion PK
        int id_evidencia_origen FK
        int id_evidencia_destino FK
        varchar tipo_relacion
        text descripcion
        int id_usuario FK
        timestamptz fecha_registro
        boolean activo
    }

    cap_etiquetas {
        int id_etiqueta PK
        varchar nombre UK
        varchar color
    }

    cap_evidencias_etiquetas {
        int id_evidencia PK,FK
        int id_etiqueta PK,FK
        int id_usuario FK
        timestamptz fecha_registro
    }
```

---

## 3. Diccionario de Datos (Tablas implementadas en `V202611250401`)

### 3.1 `cap_tipos_entidad`
Catálogo de los 12 tipos de entidad OSINT y la definición JSONB de los campos del formulario dinámico.

| Columna | Tipo SQL | Restricciones | Descripción |
| :--- | :--- | :--- | :--- |
| `id_tipo_entidad` | `SERIAL` | `PRIMARY KEY` | Identificador del tipo de entidad. |
| `clave` | `VARCHAR(30)` | `NOT NULL UNIQUE` | Clave en mayúsculas (`PERSONA`, `ALIAS`, `CORREO`, `TELEFONO`, `DOMINIO`, `IP`, `PERFIL_RED_SOCIAL`, `UBICACION`, `ORGANIZACION`, `VEHICULO`, `IMAGEN`, `DOCUMENTO`). |
| `nombre` | `VARCHAR(60)` | `NOT NULL` | Nombre legible en español. |
| `descripcion` | `TEXT` | `NULL` | Descripción breve del tipo. |
| `atributos` | `JSONB` | `NOT NULL DEFAULT '[]'` | Arreglo de definición de campos (`nombre`, `etiqueta`, `tipo`, `requerido`, `principal`, `opciones`). |
| `requiere_archivo` | `BOOLEAN` | `NOT NULL DEFAULT FALSE` | `TRUE` para `IMAGEN` y `DOCUMENTO`. |
| `activo` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | Indica si el tipo está habilitado. |

### 3.2 `evidencias`
Tabla principal de hallazgos OSINT por caso (`RF-04.02`, `RF-04.03`, `RF-04.05`).

| Columna | Tipo SQL | Restricciones | Descripción |
| :--- | :--- | :--- | :--- |
| `id_evidencia` | `SERIAL` | `PRIMARY KEY` | Identificador único de la evidencia. |
| `id_caso` | `INT` | `NOT NULL`, FK → `casos(id_caso) ON DELETE RESTRICT` | Expediente al que pertenece. |
| `id_tipo_entidad` | `INT` | `NOT NULL`, FK → `cap_tipos_entidad(id_tipo_entidad)` | Tipo de entidad OSINT. |
| `valor_principal` | `VARCHAR(500)` | `NOT NULL` | Dato principal extraído para listados y búsqueda. |
| `atributos` | `JSONB` | `NOT NULL DEFAULT '{}'` | Valores específicos de la entidad (índice `GIN`). |
| `fuente` | `VARCHAR(300)` | `NOT NULL` | Origen del dato (`RF-04.03`). |
| `herramienta` | `VARCHAR(150)` | `NOT NULL` | Herramienta OSINT o método empleado (`RF-04.03`). |
| `fecha_obtencion` | `TIMESTAMPTZ` | `NOT NULL`, `CHECK (<= fecha_registro + 1 day)` | Fecha y hora en que se obtuvo el dato. |
| `id_capturista` | `INT` | `NOT NULL`, FK → `usuarios(id_usuario)` | Usuario Capturista que dio de alta el registro. |
| `notas` | `TEXT` | `NULL` | Observaciones adicionales. |
| `version` | `INT` | `NOT NULL DEFAULT 1` | Número de versión incremental en cada modificación. |
| `activo` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | Bandera de baja lógica (`FALSE` = dada de baja). |
| `fecha_registro` | `TIMESTAMPTZ` | `NOT NULL DEFAULT CURRENT_TIMESTAMP` | Fecha/hora de alta en BD. |
| `fecha_ultima_modificacion` | `TIMESTAMPTZ` | `NOT NULL DEFAULT CURRENT_TIMESTAMP` | Actualizada por trigger `trg_evidencias_modificacion`. |

### 3.3 `cap_archivos_evidencia`
Metadatos e integridad SHA-256 de archivos adjuntos almacenados fuera de carpetas públicas (`RF-04.04`).

| Columna | Tipo SQL | Restricciones | Descripción |
| :--- | :--- | :--- | :--- |
| `id_archivo` | `SERIAL` | `PRIMARY KEY` | Identificador del archivo adjunto. |
| `id_evidencia` | `INT` | `NOT NULL`, FK → `evidencias(id_evidencia) ON DELETE RESTRICT` | Evidencia asociada. |
| `nombre_original` | `VARCHAR(255)` | `NOT NULL` | Nombre original sanitizado. |
| `clave_almacenamiento` | `VARCHAR(300)` | `NOT NULL UNIQUE` | Ruta relativa interna en `ALMACEN_DIR`. |
| `tipo_mime` | `VARCHAR(100)` | `NOT NULL` | Tipo MIME validado por extensión y firma binaria. |
| `tamano_bytes` | `BIGINT` | `NOT NULL`, `CHECK (tamano_bytes > 0)` | Tamaño exacto en bytes. |
| `hash_sha256` | `CHAR(64)` | `NOT NULL`, `CHECK (~ '^[0-9a-f]{64}$')` | Huella SHA-256 en hexadecimal minúsculas. |
| `id_usuario_carga` | `INT` | `NOT NULL`, FK → `usuarios(id_usuario)` | Usuario que cargó el archivo. |
| `fecha_carga` | `TIMESTAMPTZ` | `NOT NULL DEFAULT CURRENT_TIMESTAMP` | Marca temporal de carga. |
| `activo` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | Bandera de estado. |

### 3.4 `cap_cadena_custodia`
Bitácora inmutable (solo inserción mediante `trg_custodia_solo_insercion`) de cada evento sobre una evidencia (`RF-04.05`).

| Columna | Tipo SQL | Restricciones | Descripción |
| :--- | :--- | :--- | :--- |
| `id_movimiento` | `BIGSERIAL` | `PRIMARY KEY` | Identificador secuencial del evento. |
| `id_evidencia` | `INT` | `NOT NULL`, FK → `evidencias(id_evidencia) ON DELETE RESTRICT` | Evidencia afectada. |
| `accion` | `VARCHAR(30)` | `NOT NULL`, `CHECK` | `ALTA`, `MODIFICACION`, `BAJA_LOGICA`, `CARGA_ARCHIVO`, `DESCARGA_ARCHIVO`, `VERIFICACION_HASH`, `RELACION`, `BAJA_RELACION`, `ETIQUETA`, `QUITAR_ETIQUETA`. |
| `version` | `INT` | `NOT NULL` | Versión de la evidencia al momento del movimiento. |
| `datos_anteriores` | `JSONB` | `NULL` | Instantánea previa al cambio. |
| `datos_nuevos` | `JSONB` | `NULL` | Instantánea posterior al cambio. |
| `motivo` | `TEXT` | `NULL` | Justificación del movimiento (obligatoria en modificación y bajas). |
| `id_usuario` | `INT` | `NOT NULL`, FK → `usuarios(id_usuario)` | Usuario que ejecutó la acción. |
| `ip_origen` | `INET` | `NULL` | Dirección IP válida del cliente (si aplica). |
| `fecha_movimiento` | `TIMESTAMPTZ` | `NOT NULL DEFAULT CURRENT_TIMESTAMP` | Marca temporal exacta del evento. |

### 3.5 `cap_relaciones_evidencia`, `cap_etiquetas` y `cap_evidencias_etiquetas`
- **`cap_relaciones_evidencia` (`RF-04.06`):** `id_relacion` (`SERIAL` PK), `id_evidencia_origen` (FK), `id_evidencia_destino` (FK, `CHECK (origen <> destino)`), `tipo_relacion` (`VARCHAR(50)`), `descripcion` (`TEXT`), `id_usuario` (FK), `fecha_registro` (`TIMESTAMPTZ`), `activo` (`BOOLEAN`). Índice único parcial `uk_rel_activa` sobre `(id_evidencia_origen, id_evidencia_destino, tipo_relacion) WHERE activo`. La pertenencia al mismo caso y la unicidad inversa se validan en la capa de aplicación.
- **`cap_etiquetas` (`RF-04.06`):** `id_etiqueta` (`SERIAL` PK), `nombre` (`VARCHAR(40)` `NOT NULL UNIQUE`), `color` (`VARCHAR(20)` `DEFAULT 'cyan'`).
- **`cap_evidencias_etiquetas`:** PK compuesta `(id_evidencia, id_etiqueta)`, `id_usuario` (FK), `fecha_registro` (`TIMESTAMPTZ`).

---

## 4. Operaciones de API expuestas (prefijo `/api/v1/capturista`)

Contrato completo en `modulo_4/modulo_capturista/docs/openapi_eq04.json` (OpenAPI 3.1.0).

| Método | Ruta | Propósito |
| :---: | :--- | :--- |
| `GET` | `/api/v1/capturista/casos-asignados` | Casos asignados al usuario (`RF-04.01`). |
| `GET` | `/api/v1/capturista/tipos-entidad` | Catálogo de 12 entidades y sus `campos` (`RF-04.02`, `RF-04.08`). |
| `GET` | `/api/v1/capturista/tipos-relacion` · `/etiquetas` | Catálogos auxiliares de relaciones y etiquetas. |
| `GET` / `POST` | `/api/v1/capturista/casos/{id_caso}/evidencias` | Búsqueda paginada (`RF-04.07`) y alta de evidencia (`RF-04.02`, `RF-04.03`). |
| `GET` / `PUT` | `/api/v1/capturista/evidencias/{id_evidencia}` | Detalle completo y modificación versionada con `motivo` (`RF-04.05`). |
| `PATCH` | `/api/v1/capturista/evidencias/{id_evidencia}/baja` | Baja lógica con `motivo` obligatorio (`RF-04.05`). |
| `GET` | `/api/v1/capturista/evidencias/{id_evidencia}/custodia` | Historial inmutable de cadena de custodia (`RF-04.05`). |
| `POST` | `/api/v1/capturista/evidencias/{id_evidencia}/archivos` | Carga segura de archivo con SHA-256 (`RF-04.04`). |
| `GET` | `/api/v1/capturista/archivos/{id_archivo}/verificacion` | Verificación de integridad SHA-256 (`RF-04.04`). |
| `GET` | `/api/v1/capturista/archivos/{id_archivo}/descarga` | Descarga autenticada con validación SHA-256 y `X-Hash-SHA256`. |
| `POST` | `/api/v1/capturista/evidencias/{id_evidencia}/relaciones` | Crear relación entre dos evidencias del mismo caso (`RF-04.06`). |
| `PATCH` | `/api/v1/capturista/relaciones/{id_relacion}/baja` | Baja lógica de relación con `motivo` (`RF-04.06`). |
| `GET` | `/api/v1/capturista/casos/{id_caso}/grafo` | Nodos y aristas para visualización de grafo (`RF-04.06`). |
| `POST` / `DELETE` | `/api/v1/capturista/evidencias/{id_evidencia}/etiquetas[/{id_etiqueta}]` | Asignar o retirar etiquetas (`RF-04.06`). |
| `GET` | `/api/v1/capturista/casos/{id_caso}/resumen` | Resumen de evidencia por caso para el **Equipo 3**. |
| `GET` | `/api/v1/capturista/estadisticas` | Estadísticas de evidencias para el **Equipo 8**. |