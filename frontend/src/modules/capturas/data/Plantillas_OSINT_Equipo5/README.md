# Plantillas OSINT – Equipo 5 (Proyecto UDINT)

Plantillas para el Módulo Capturista de la Plataforma de Inteligencia UDINT.
Basadas en [obsidian-osint-templates](https://github.com/WebBreacher/obsidian-osint-templates)
de Micah Hoffman (licencia CC BY-SA 4.0), que incluye las plantillas *person* y *domain or ip*.
Este set las adapta al español y agrega más tipos de entidad.

## Contenido

| Archivo | Para qué sirve |
| --- | --- |
| `obsidian/*.md` | Notas plantilla para copiar a un vault de Obsidian. La exportación de la aplicación genera Markdown a partir de los datos capturados. |
| `json/*.json` | Definiciones de campos usadas por el formulario frontend y servidas por el endpoint de plantillas del backend. |
| `json/00_indice.json` | Lista de plantillas, tipos de dato permitidos, expresiones regulares de validación (RF-06) e integración con la API de casos. |
| `INTEGRACION_API_CASOS.md` | Cómo se conectan las plantillas con la API de casos del Equipo 3, reglas, faltantes del contrato y cómo probar con el mock. |
| `referencias/openapi_casos.yaml` | Copia del contrato de casos del Equipo 3, solo para consulta. |
| `referencias/openapi_capturista.json` | Snapshot OpenAPI de las rutas actuales de Capturista (Equipo 5). |
| `referencias/INTEGRACION_EQ04_EQ05.md` | Contrato, ejemplo de plantilla, compatibilidad de entidades y requisitos propuestos para la API de evidencias del Equipo 4. |

## Ubicación en la aplicación

Este paquete permanece junto al módulo frontend en `frontend/src/modules/capturas/data/`.
Vite importa los JSON desde esa ubicación. Para ejecutar el backend en Docker, el servicio
debe montar `json/` como directorio de solo lectura y configurar `PLANTILLAS_DIR` para
`GET /api/v1/capturista/plantillas`. Los archivos de `obsidian/` y `referencias/` son
recursos/documentación y no se requieren para ejecutar la API. La migración
`V202612051900__eq05_capturista_plantillas.sql` crea el catálogo y su versión inicial; las
definiciones completas de campos siguen siendo los JSON del paquete.

## API del módulo Capturista

Base URL local: `http://127.0.0.1:8000`. Los endpoints del módulo son:

| Método | Endpoint | Uso |
| --- | --- | --- |
| `GET` | `/api/v1/capturista/plantillas` | Obtener las plantillas y sus campos. |
| `GET` | `/api/v1/capturista/capturas?id_caso={id}` | Consultar capturas; el filtro `id_caso` es opcional. |
| `POST` | `/api/v1/capturista/capturas` | Guardar una captura como borrador o final. |
| `POST` | `/api/v1/capturista/exportar` | Exportar una captura en Markdown (`md`) o PDF (`pdf`). |

Todos requieren autenticación y un usuario con rol `ADMINISTRADOR`, `CAPTURISTA` o
`CONSULTOR`. La documentación interactiva local está en `http://127.0.0.1:8000/docs`.
`127.0.0.1` solo es accesible desde la computadora donde corre el backend; para integrar
otros equipos, reemplazarlo por la URL del servidor compartido. No compartir tokens ni
credenciales.

Para compartir el contrato enfocado del módulo, usar
[`referencias/openapi_capturista.json`](./referencias/openapi_capturista.json); el backend
también genera el OpenAPI integrado en `/openapi.json`. Un ejemplo completo de plantilla es
[`json/01_persona.json`](./json/01_persona.json). La correspondencia con los doce tipos de
entidad del Equipo 4 todavía requiere acuerdo; ver
[`referencias/INTEGRACION_EQ04_EQ05.md`](./referencias/INTEGRACION_EQ04_EQ05.md).

## Plantillas

| # | Plantilla | Tipo de entidad |
| --- | --- | --- |
| 01 | Persona | `persona` |
| 02 | Cuenta / Nombre de usuario | `cuenta` |
| 03 | Correo electrónico | `correo` |
| 04 | Número telefónico | `telefono` |
| 05 | Dominio o IP | `dominio_ip` |
| 06 | Organización | `organizacion` |
| 07 | Ubicación | `ubicacion` |

## Estructura de un campo (JSON)

```json
{
  "nombre": "direccion",
  "etiqueta": "Dirección de correo",
  "tipo_dato": "correo",
  "obligatorio": true,
  "validacion": "^[^\\s@]+@[^\\s@]+\\.[^\\s@]{2,}$",
  "multiple": false,
  "solo_lectura": false,
  "seccion": "Correo",
  "orden": 5
}
```

Los campos que llegan de otra API traen `"solo_lectura": true` y `"fuente"` (de dónde se llenan); `"oculto": true` indica que no se muestran en el formulario.

Tipos de dato: `texto`, `texto_largo`, `numero`, `fecha`, `correo`, `telefono`, `url`, `ip`, `lista`
(con `opciones`), `vinculo` (con `plantilla_destino`; se guarda en `captura_vinculo` y se exporta
como enlace `[[ ]]`) y `evidencia` (referencia por ID; la consulta a la API del Equipo 4 está
pendiente de acordar e implementar).

Todas las plantillas comparten:

- **Campos de cabecera:** datos del caso que se llenan solos desde la API del Equipo 3 (id y número de caso, título, categoría, prioridad y estatus), más fecha de captura, capturista y nivel de confianza. Ver `INTEGRACION_API_CASOS.md`.
- **Campos de cierre:** fuentes, herramientas usadas, evidencia relacionada y notas.

## Uso en Obsidian

1. Copiar la carpeta `obsidian/` a la carpeta de plantillas del vault.
2. Activar el plugin principal *Templates* y apuntarlo a esa carpeta.
3. Crear una nota con el nombre de la entidad e insertar la plantilla.
   Las variables `{{title}}` y `{{date:YYYY-MM-DD}}` se llenan solas.

## Reglas del proyecto

- Usar solo los datos del caso ficticio que proporcione el docente.
- Conservar la atribución y la licencia CC BY-SA 4.0 en las plantillas derivadas.
