# Integración de las plantillas con la API de casos (Equipo 3)

Contrato revisado: `openapi_casos.yaml`, versión 1.0.0, "API de Casos y Módulo Administrador – UDINT (Equipo 03)".
Se incluye una copia en `referencias/` solo como consulta; el dueño del contrato es el Equipo 3.

## 1. Qué consume el módulo de plantillas

| Para qué | Endpoint del Equipo 3 | Cuándo se llama |
| --- | --- | --- |
| Llenar la cabecera de la captura | `GET /api/v1/casos/{numero_caso}` | Al abrir una nueva captura dentro de un caso |
| Mostrar la lista de casos al capturista | `GET /api/v1/casos?estatus=...&page=...&limit=...` | Al entrar al módulo (ver la petición pendiente en la sección 4) |

Todas las llamadas llevan el encabezado `Authorization: Bearer <JWT>` (lo emite el Equipo 2).
Las tres operaciones de escritura del Equipo 3 (`POST /casos` y `PATCH /casos/{id_caso}/estatus`) **no** las usa el Equipo 5.

## 2. Mapeo de campos (API → plantilla)

Estos campos aparecen en todas las plantillas, en la sección "General". Son de solo lectura:
el formulario los llena con la respuesta `CasoDetalle` y el capturista no los edita.

| Campo en la plantilla | Campo en `CasoDetalle` | Tipo | Notas |
| --- | --- | --- | --- |
| `id_caso` | `id_caso` | integer | Oculto en el formulario; es la llave foránea de la tabla `captura`. |
| `numero_caso` | `numero_caso` | string | Formato `UDINT-AAAA-NNNN`; se valida con `^UDINT-\d{4}-\d{4}$`. |
| `titulo_caso` | `titulo` | string | |
| `categoria_delito` | `categoria_delito` | string | |
| `prioridad_caso` | `prioridad` | enum | `BAJA`, `MEDIA`, `ALTA`, `CRITICA` |
| `estatus_caso` | `estatus` | enum | `ABIERTO`, `EN INVESTIGACION`, `EN PAUSA`, `CERRADO` (con espacio, tal cual) |
| `id_capturista` | — | integer | Sale del JWT (`id_usuario`), no de esta API. |

Se guarda una copia de título, categoría, prioridad y estatus en la captura para que el
Markdown y el PDF muestren cómo estaba el caso al momento de capturar.

## 3. Reglas de negocio derivadas del contrato

1. **Quién puede capturar.** Solo el usuario cuyo `id_usuario` aparece en `CasoDetalle.asignados[]`
   con `rol_en_caso = "CAPTURISTA"` (RF-14). Si no está asignado, el backend del Equipo 5 responde `403`.
2. **En qué estatus se captura.** Solo con `ABIERTO` o `EN INVESTIGACION`. Con `EN PAUSA` o `CERRADO`
   las capturas existentes se pueden ver y exportar, pero no se crean ni se editan.
3. **Errores de la API de casos.**
   - `401`: la sesión expiró; se manda al usuario a iniciar sesión otra vez.
   - `404`: el número de caso no existe; el formulario no se abre y se muestra el mensaje del campo `error`.
4. **Prefijo de rutas.** Las rutas propias del módulo usan `/api/v1/capturista`
   (por ejemplo, `GET /api/v1/capturista/plantillas`) y consultan los casos del Equipo 3
   bajo `/api/v1/casos`.

## 4. Lo que falta en el contrato (pedir al Equipo 3 en el Comité de Integración)

| # | Falta | Por qué la necesitamos | Propuesta |
| --- | --- | --- | --- |
| 1 | No hay forma de listar **los casos asignados a un usuario**. `GET /casos` no filtra por usuario y `CasoResumen` no trae `asignados`. | Sin esto hay que pedir el detalle de cada caso uno por uno para saber cuáles le tocan al capturista. | Agregar el filtro `asignado_a` (o `GET /casos/mis-casos` que use el JWT). |
| 2 | No está documentada la respuesta `403` (usuario sin permiso sobre el caso). | Necesitamos distinguir "no existe" de "no es tuyo". | Agregar `403` con `ErrorResponse`. |
| 3 | `401` no tiene esquema de respuesta. | Para manejar el error igual que los demás. | Usar `ErrorResponse` también en `401`. |
| 4 | El detalle se busca por `numero_caso` y el estatus se cambia por `id_caso`. | No nos afecta, pero conviene dejarlo claro. | Documentar que ambos identificadores son válidos y cuál usar. |
| 5 | El ejemplo de `asignados` solo trae un INVESTIGADOR. | En el mock no se puede probar a un capturista autorizado. | Agregar al ejemplo un asignado con `rol_en_caso: CAPTURISTA`. |

## 5. Probar sin esperar al Equipo 3 (mock con Prism)

Prism lee el YAML y responde datos de ejemplo. Probado con Prism 5.14.2.

**Importante:** aunque el contrato declara el servidor `http://localhost:4010/api/v1`, el mock de Prism
**no usa el prefijo `/api/v1`**; las rutas quedan en la raíz (`http://localhost:4010/casos/...`).
Por eso la URL base de la API de casos debe ir en una variable de entorno y no escrita en el código:

```bash
# .env para desarrollo con el mock
API_CASOS_URL=http://localhost:4010
# .env cuando el Equipo 3 tenga su backend real
API_CASOS_URL=http://<host-del-equipo-3>/api/v1
```

Requisito: Node.js 18 o superior (`node -v` para revisarlo).

```bash
# 1. Entrar a la carpeta donde está el YAML
cd referencias

# 2. Levantar el mock (la primera vez descarga Prism; tarda un poco)
npx @stoplight/prism-cli mock openapi_casos.yaml -p 4010

# 3. En otra terminal, pedir el detalle de un caso.
#    El contrato exige BearerAuth, así que el mock pide el encabezado; cualquier token sirve.
curl -H "Authorization: Bearer prueba" http://localhost:4010/casos/UDINT-2026-0001

# 4. Pedir la lista filtrada
curl -H "Authorization: Bearer prueba" "http://localhost:4010/casos?estatus=ABIERTO"
```

Lo que responde el mock:

| Prueba | Resultado |
| --- | --- |
| Paso 3 con token | `200` con un `CasoDetalle` completo |
| Paso 3 sin el encabezado `Authorization` | `401` |
| Paso 4 | `200` con `total`, `page` y `data[]` |
| `?estatus=OTRO` (valor fuera del enum) | `422`; el mock valida los parámetros contra el contrato |

Respuesta real del paso 3:

```json
{
  "id_caso": 1,
  "numero_caso": "UDINT-2026-0001",
  "titulo": "Phishing bancario masivo vía SMS",
  "categoria_delito": "Phishing",
  "prioridad": "BAJA",
  "estatus": "ABIERTO",
  "fecha_apertura": "2026-11-10T14:30:00Z",
  "descripcion": "Reporte de campaña de suplantación de identidad dirigida a clientes.",
  "entidad_afectada": "Institución Financiera X",
  "fecha_cierre": null,
  "fecha_ultima_modificacion": "2026-11-12T09:15:00Z",
  "asignados": [{ "id_usuario": 14, "rol_en_caso": "INVESTIGADOR" }]
}
```

Notas sobre el mock:

- **Prioridad y estatus.** Salen como `BAJA` y `ABIERTO` aunque el ejemplo del YAML dice
  `ALTA` y `EN INVESTIGACION`: con `allOf`, Prism toma el primer valor del enum. No es un error del módulo.
- **El ejemplo no sirve para probar la captura completa.** El único asignado es `INVESTIGADOR`,
  así que con la regla 1 un capturista no podría capturar en ese caso. Para probar el flujo
  completo, pedir al Equipo 3 que agregue al ejemplo un asignado con rol `CAPTURISTA`, o usar
  un mock propio con ese dato.
