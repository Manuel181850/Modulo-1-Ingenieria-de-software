# Catálogo de los 12 Tipos de Entidad OSINT y sus Atributos

**Proyecto:** Plataforma de Inteligencia UDINT – UPSLP 
**Equipo:** Equipo 4 – Módulo Capturista: casos asignados y evidencia  
**Responsable:** Héctor Josué Gómez Salazar  
**Actividad del cronograma:** Tarea 3  

---

## 1. Propósito y alineación técnica

Este catálogo define los **12 tipos de entidad OSINT** (`RF-04.02`) sembrados en la tabla `cap_tipos_entidad` y expuestos en el endpoint `GET /api/v1/capturista/tipos-entidad`. Cada tipo describe los **campos dinámicos** (`campos`) que renderiza el frontend y valida el backend (con soporte de sustitución por las plantillas del Equipo 5 mediante `PLANTILLAS_URL`).

- **Metadatos comunes obligatorios en todas las evidencias (`RF-04.03`):** `fuente` (máx. 300), `herramienta` (máx. 150), `fecha_obtencion` (ISO 8601, no futura), `id_capturista` (tomado automáticamente de la sesión) y `notas` (opcional).
- **Cumplimiento LFPDPPP:** No se solicitan datos personales sensibles (como CURP, RFC o identificaciones oficiales). Todos los registros de prueba emplean datos ficticios, dominios `.example` e IPs de documentación (RFC 5737).
- **Tipos de campo soportados:** `texto`, `texto_largo`, `correo`, `telefono`, `dominio`, `ip`, `url`, `fecha`, `numero`, `booleano` y `seleccion` (con arreglo `opciones`).

---

## 2. Resumen del catálogo (`cap_tipos_entidad`)

| # | Clave | Nombre visible | Campo principal | Requiere archivo |
| :---: | :--- | :--- | :--- | :---: |
| 1 | `PERSONA` | Persona | `nombre_completo` | No |
| 2 | `ALIAS` | Nombre de usuario / alias | `usuario` | No |
| 3 | `CORREO` | Correo electrónico | `correo` | No |
| 4 | `TELEFONO` | Teléfono | `numero` | No |
| 5 | `DOMINIO` | Dominio | `dominio` | No |
| 6 | `IP` | Dirección IP | `direccion_ip` | No |
| 7 | `PERFIL_RED_SOCIAL` | Perfil de red social | `url_perfil` | No |
| 8 | `UBICACION` | Ubicación | `descripcion` | No |
| 9 | `ORGANIZACION` | Organización | `nombre` | No |
| 10 | `VEHICULO` | Vehículo | `placa` | No |
| 11 | `IMAGEN` | Imagen | `titulo` | **Sí** |
| 12 | `DOCUMENTO` | Documento | `titulo` | **Sí** |

---

## 3. Definición detallada de campos por tipo de entidad

### 1. `PERSONA` — Persona
Persona física relacionada con el caso.

| Nombre del campo | Etiqueta | Tipo | Requerido | Principal |
| :--- | :--- | :--- | :---: | :---: |
| `nombre_completo` | Nombre completo | `texto` | Sí | Sí |
| `alias` | Alias conocido | `texto` | No | No |
| `fecha_nacimiento` | Fecha de nacimiento | `fecha` | No | No |
| `nacionalidad` | Nacionalidad | `texto` | No | No |
| `ocupacion` | Ocupación | `texto` | No | No |

### 2. `ALIAS` — Nombre de usuario / alias
Nombre de usuario o alias en una plataforma.

| Nombre del campo | Etiqueta | Tipo | Requerido | Principal |
| :--- | :--- | :--- | :---: | :---: |
| `usuario` | Nombre de usuario | `texto` | Sí | Sí |
| `plataforma` | Plataforma | `texto` | No | No |

### 3. `CORREO` — Correo electrónico
Dirección de correo electrónico.

| Nombre del campo | Etiqueta | Tipo | Requerido | Principal |
| :--- | :--- | :--- | :---: | :---: |
| `correo` | Correo | `correo` | Sí | Sí |
| `proveedor` | Proveedor | `texto` | No | No |
| `verificado` | Existencia verificada | `booleano` | No | No |

### 4. `TELEFONO` — Teléfono
Número telefónico.

| Nombre del campo | Etiqueta | Tipo | Requerido | Principal | Opciones |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `numero` | Número (formato internacional) | `telefono` | Sí | Sí | — |
| `pais` | País | `texto` | No | No | — |
| `compania` | Compañía | `texto` | No | No | — |
| `tipo_linea` | Tipo de línea | `seleccion` | No | No | `MOVIL`, `FIJO`, `VOIP` |

### 5. `DOMINIO` — Dominio
Nombre de dominio de Internet.

| Nombre del campo | Etiqueta | Tipo | Requerido | Principal |
| :--- | :--- | :--- | :---: | :---: |
| `dominio` | Dominio | `dominio` | Sí | Sí |
| `registrante` | Registrante | `texto` | No | No |
| `fecha_registro` | Fecha de registro | `fecha` | No | No |
| `servidores_dns` | Servidores DNS | `texto` | No | No |

### 6. `IP` — Dirección IP
Dirección IPv4 o IPv6.

| Nombre del campo | Etiqueta | Tipo | Requerido | Principal |
| :--- | :--- | :--- | :---: | :---: |
| `direccion_ip` | Dirección IP | `ip` | Sí | Sí |
| `asn` | ASN | `texto` | No | No |
| `pais` | País | `texto` | No | No |
| `proveedor` | Proveedor | `texto` | No | No |

### 7. `PERFIL_RED_SOCIAL` — Perfil de red social
Perfil público en una red social.

| Nombre del campo | Etiqueta | Tipo | Requerido | Principal | Opciones |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `url_perfil` | URL del perfil | `url` | Sí | Sí | — |
| `red_social` | Red social | `seleccion` | Sí | No | `Facebook`, `Instagram`, `X`, `TikTok`, `LinkedIn`, `YouTube`, `Telegram`, `Otra` |
| `usuario` | Usuario | `texto` | No | No | — |
| `seguidores` | Seguidores | `numero` | No | No | — |

### 8. `UBICACION` — Ubicación
Lugar físico o coordenadas.

| Nombre del campo | Etiqueta | Tipo | Requerido | Principal |
| :--- | :--- | :--- | :---: | :---: |
| `descripcion` | Descripción del lugar | `texto` | Sí | Sí |
| `direccion` | Dirección | `texto` | No | No |
| `latitud` | Latitud | `numero` | No | No |
| `longitud` | Longitud | `numero` | No | No |

### 9. `ORGANIZACION` — Organización
Empresa, grupo u organización.

| Nombre del campo | Etiqueta | Tipo | Requerido | Principal |
| :--- | :--- | :--- | :---: | :---: |
| `nombre` | Nombre | `texto` | Sí | Sí |
| `giro` | Giro | `texto` | No | No |
| `sitio_web` | Sitio web | `url` | No | No |

### 10. `VEHICULO` — Vehículo
Vehículo automotor.

| Nombre del campo | Etiqueta | Tipo | Requerido | Principal |
| :--- | :--- | :--- | :---: | :---: |
| `placa` | Placa | `texto` | Sí | Sí |
| `marca` | Marca | `texto` | No | No |
| `modelo` | Modelo | `texto` | No | No |
| `color` | Color | `texto` | No | No |
| `anio` | Año | `numero` | No | No |

### 11. `IMAGEN` — Imagen
Fotografía o captura de pantalla (`requiere_archivo = TRUE`). Solo admite archivos adjuntos de tipo imagen.

| Nombre del campo | Etiqueta | Tipo | Requerido | Principal |
| :--- | :--- | :--- | :---: | :---: |
| `titulo` | Título | `texto` | Sí | Sí |
| `origen_url` | URL de origen | `url` | No | No |
| `descripcion` | Descripción | `texto_largo` | No | No |

### 12. `DOCUMENTO` — Documento
Documento digital en formato PDF, Office o texto (`requiere_archivo = TRUE`).

| Nombre del campo | Etiqueta | Tipo | Requerido | Principal |
| :--- | :--- | :--- | :---: | :---: |
| `titulo` | Título | `texto` | Sí | Sí |
| `tipo_documento` | Tipo de documento | `texto` | No | No |
| `descripcion` | Descripción | `texto_largo` | No | No |