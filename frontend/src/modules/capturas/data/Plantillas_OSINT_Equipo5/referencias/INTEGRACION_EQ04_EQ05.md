# Integración de Capturista E5 con evidencias E4

Este documento describe el contrato actual de E5 y los acuerdos que faltan para integrar las
plantillas con los doce tipos de entidad y la API de evidencias del Equipo 4.

## Contrato OpenAPI y endpoints actuales

El snapshot enfocado está en [`openapi_capturista.json`](./openapi_capturista.json). Se genera
desde las rutas registradas en `backend/app/main.py`; el backend integrado también expone
`/openapi.json` y `/docs`.

| Método | Ruta | Contrato actual |
| --- | --- | --- |
| `GET` | `/api/v1/capturista/plantillas` | Devuelve las plantillas JSON cargadas desde el paquete. |
| `GET` | `/api/v1/capturista/capturas?id_caso={id}` | Lista capturas; `id_caso` es opcional. |
| `POST` | `/api/v1/capturista/capturas` | Guarda una captura y registra la acción en bitácora. |
| `POST` | `/api/v1/capturista/exportar` | Devuelve Markdown o PDF; registra formato y SHA-256. |

Las rutas usan Bearer JWT y autorizan los roles `ADMINISTRADOR`, `CAPTURISTA` y `CONSULTOR`.
En desarrollo local, el backend puede desactivar la exigencia de JWT mediante
`JWT_AUTH_ENABLED=false`; no debe asumirse que ese modo aplica en el entorno integrado.

Ejemplo mínimo del cuerpo para guardar una captura:

```json
{
  "id_caso": 1,
  "plantilla_slug": "persona",
  "tipo_entidad": "persona",
  "titulo": "Persona relacionada con el caso",
  "estado": "borrador",
  "datos_json": {
    "nombre_completo": "Ejemplo",
    "nivel_confianza": "Sin verificar"
  },
  "vinculos_json": [],
  "evidencias_json": ["101"]
}
```

`estado` acepta `borrador` o `final`. Para exportar una captura guardada se envían
`id_captura`, `id_caso` y `formato` (`md` o `pdf`). El contrato completo de esos cuerpos y
los parámetros está en el snapshot OpenAPI.

## Estructura de las plantillas

El ejemplo completo vigente es [`../json/01_persona.json`](../json/01_persona.json). Cada
archivo tiene metadatos de plantilla y una lista `campos`. Fragmento representativo:

```json
{
  "id": "persona",
  "nombre": "Persona",
  "tipo_entidad": "persona",
  "version": 1,
  "activa": true,
  "campos": [
    {
      "nombre": "nombre_completo",
      "etiqueta": "Nombre completo",
      "tipo_dato": "texto",
      "obligatorio": true,
      "seccion": "Identidad",
      "orden": 10
    },
    {
      "nombre": "evidencia_relacionada",
      "etiqueta": "Evidencia relacionada",
      "tipo_dato": "evidencia",
      "obligatorio": false,
      "multiple": true,
      "seccion": "Fuentes y evidencia",
      "orden": 30
    }
  ]
}
```

Los campos también pueden definir `validacion`, `opciones`, `solo_lectura`, `fuente`,
`oculto`, `ayuda` y `plantilla_destino`. Los tipos de campo están enumerados en
[`../json/00_indice.json`](../json/00_indice.json). El campo `evidencia` actualmente permite
referenciar IDs; no sube ni descarga archivos.

## Compatibilidad con los doce tipos del Equipo 4

E5 carga siete plantillas: `persona`, `cuenta`, `correo`, `telefono`, `dominio_ip`,
`organizacion` y `ubicacion`. El catálogo SQL de E4 define doce claves:
`PERSONA`, `ALIAS`, `CORREO`, `TELEFONO`, `DOMINIO`, `IP`, `PERFIL_RED_SOCIAL`,
`UBICACION`, `ORGANIZACION`, `VEHICULO`, `IMAGEN` y `DOCUMENTO`.

Este mapeo es solo una propuesta para revisar; **no representa compatibilidad ya implementada**:

| Tipo E4 | Posible plantilla/campo E5 | Estado |
| --- | --- | --- |
| `PERSONA` | `persona` | Correspondencia directa por concepto. |
| `ALIAS` | `cuenta` | Aproximada; acordar si alias y cuenta son equivalentes. |
| `CORREO` | `correo` | Correspondencia directa por concepto. |
| `TELEFONO` | `telefono` | Correspondencia directa por concepto. |
| `DOMINIO` | `dominio_ip` | E5 agrupa dominio e IP en una plantilla. |
| `IP` | `dominio_ip` | E5 agrupa dominio e IP en una plantilla. |
| `PERFIL_RED_SOCIAL` | `cuenta` | Aproximada; requiere acordar campos y validaciones. |
| `UBICACION` | `ubicacion` | Correspondencia directa por concepto. |
| `ORGANIZACION` | `organizacion` | Correspondencia directa por concepto. |
| `VEHICULO` | Sin plantilla E5 | Requiere una plantilla o decisión de alcance. |
| `IMAGEN` | Campo `evidencia` | No es una plantilla de entidad E5; requiere acordar manejo del archivo. |
| `DOCUMENTO` | Campo `evidencia` | No es una plantilla de entidad E5; requiere acordar manejo del archivo. |

También difieren los nombres de propiedades de los campos: E5 usa `tipo_dato` y
`obligatorio`; el catálogo E4 usa `tipo` y `requerido` (y puede usar `principal`).
Antes de intercambiar definiciones dinámicas, ambos equipos deben acordar un esquema canónico
o publicar una transformación explícita entre los dos formatos.

## Información que E5 necesita de la API de evidencias E4

**Estado actual:** Capturista E5 no llama a una API HTTP de evidencias. El formulario acepta
IDs separados por coma y los envía en `evidencias_json` como una lista de strings, por
ejemplo `["101", "102"]`. El backend los persiste como JSONB y la exportación los presenta
como referencias `Evidencia #101`; no comprueba que existan, pertenezcan al caso o sigan
activos, y no sube ni descarga archivos.

Para implementar la integración, E5 necesita que E4 comparta el OpenAPI vigente y acuerde:

1. **Listar evidencias por caso**, idealmente filtrando por `id_caso`, estado activo y tipo
   de entidad, con paginación si puede haber muchos resultados.
2. **Consultar una evidencia por ID**, verificando que pertenezca al caso indicado y que el
   usuario autenticado tenga acceso.
3. Si la captura debe mostrar adjuntos, **consultar metadatos y descargar el archivo** por
   una ruta autenticada. No se debe exponer `clave_almacenamiento` como URL pública.

Campos mínimos para referenciar una evidencia: `id_evidencia`, `id_caso`, clave o nombre
del tipo, `valor_principal`, `activo` y, si están disponibles, `fuente`, `herramienta`,
`fecha_obtencion` y `version`. Para adjuntos: `id_archivo`, `nombre_original`, `tipo_mime`,
`tamano_bytes` y `hash_sha256`; el archivo debe descargarse mediante la API autorizada.

Se debe acordar además si las referencias se envían como enteros o strings: el ID de E4 es
numérico, mientras que el contrato actual de E5 define `evidencias_json` como `string[]`.
La autenticación propuesta es el mismo Bearer JWT del usuario, con respuestas documentadas
para `401`, `403` y `404`. Las rutas y modelos anteriores son requisitos de integración,
**no endpoints que E5 afirme que E4 ya tenga implementados**.
