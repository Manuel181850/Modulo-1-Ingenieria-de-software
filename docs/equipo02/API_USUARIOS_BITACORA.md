# Documentación de API: Usuarios y Bitácora (Equipo 2 — Parte 3)

- **Requisitos cubiertos:** `RF-02.05` (API de gestión de usuarios) y `RF-02.09` (Bitácora de accesos).
- **Audiencia:** Equipo 3 (pantallas de alta/administración de usuarios) y Equipo 2 (integración en `develop`).
- **Base de datos:** Alineada al esquema oficial de la Parte 1 (`roles`, `usuarios` con `usuario` e `id_rol`, `tokens_revocados` y `bitacora_accesos`).
- **Base URL local:** `http://localhost:8000`
- **Autenticación:** Todos los endpoints requieren encabezado `Authorization: Bearer <JWT>` perteneciente a un usuario con rol `ADMINISTRADOR` (`requiere_rol("ADMINISTRADOR")`).

## Formato estándar de respuesta

Todas las respuestas exitosas y de error siguen el formato del Equipo 2:

```json
{
  "ok": true,
  "data": {},
  "mensaje": "Operación realizada correctamente"
}
```

En caso de error (`400`, `401`, `403`, `404`, `409`, `422`):

```json
{
  "ok": false,
  "data": null,
  "mensaje": "Descripción del error"
}
```

> **Regla de seguridad:** Ningún endpoint devuelve el campo `password_hash`.

---

## Endpoints de Gestión de Usuarios (`RF-02.05`)

### 1. Listar usuarios
- **Método y ruta:** `GET /api/v1/auth/usuarios`
- **Query params opcionales:**
  - `activo` (`true` | `false`)
  - `rol` (`ADMINISTRADOR` | `CAPTURISTA` | `CONSULTOR`)
- **Respuesta `200 OK`:**
```json
{
  "ok": true,
  "data": [
    {
      "id_usuario": 1,
      "usuario": "admin",
      "nombre": "Admin Prueba",
      "correo": "admin@upslp.edu.mx",
      "id_rol": 1,
      "rol": "ADMINISTRADOR",
      "activo": true,
      "ultimo_acceso": "2026-12-05T19:30:00+00:00",
      "creado_en": "2026-12-05T19:30:00+00:00",
      "actualizado_en": "2026-12-05T19:30:00+00:00"
    }
  ],
  "mensaje": "Usuarios listados correctamente"
}
```

### 2. Alta de usuario
- **Método y ruta:** `POST /api/v1/auth/usuarios`
- **Reglas de contraseña (`validar_password`):** mínimo 8 caracteres, al menos una mayúscula, una minúscula, un número y un carácter especial.
- **Body JSON:** (`correo` es opcional, igual que en la tabla `usuarios`)
```json
{
  "usuario": "ana.lopez",
  "nombre": "Ana López",
  "correo": "ana.lopez@upslp.edu.mx",
  "password": "ClaveSegura1!",
  "rol": "CAPTURISTA"
}
```
- **Respuestas:**
  - `201 Created`: resuelve `id_rol` desde el catálogo `roles`, devuelve el objeto del usuario creado (sin `password_hash`) y registra `USUARIO_CREADO` en `bitacora_accesos`.
  - `409 Conflict`: el `usuario` o el `correo` ya existe.
  - `422 Unprocessable Entity`: datos inválidos o contraseña débil.

### 3. Cambiar rol de usuario
- **Método y ruta:** `PATCH /api/v1/auth/usuarios/{id_usuario}/rol`
- **Body JSON:**
```json
{
  "rol": "CONSULTOR"
}
```
- **Valores permitidos:** `ADMINISTRADOR`, `CAPTURISTA`, `CONSULTOR` (se resuelve automáticamente contra la tabla `roles`).
- **Respuestas:**
  - `200 OK`: actualiza `id_rol` y registra `ROL_ACTUALIZADO` en `bitacora_accesos`.
  - `400 Bad Request`: el administrador intenta quitarse a sí mismo el rol `ADMINISTRADOR`.
  - `404 Not Found`: el usuario no existe.

### 4. Restablecer contraseña
- **Método y ruta:** `PATCH /api/v1/auth/usuarios/{id_usuario}/password`
- **Body JSON:**
```json
{
  "nueva_password": "NuevaClave99$"
}
```
- **Respuestas:**
  - `200 OK`: guarda nuevo hash Argon2, reinicia `intentos_fallidos = 0` y `bloqueado_hasta = NULL`, y registra `PASSWORD_RESTABLECIDO` en `bitacora_accesos`.
  - `404 Not Found`: el usuario no existe.
  - `422 Unprocessable Entity`: la contraseña no cumple `validar_password`.

### 5. Baja lógica de usuario
- **Método y ruta:** `DELETE /api/v1/auth/usuarios/{id_usuario}`
- **Comportamiento:** actualiza `activo = false` (no elimina el registro físicamente para mantener integridad referencial con otros equipos mediante `id_usuario`). El usuario dado de baja ya no puede iniciar sesión ni reutilizar tokens activos.
- **Respuestas:**
  - `200 OK`: devuelve el usuario con `"activo": false` y registra `USUARIO_BAJA` en `bitacora_accesos`.
  - `400 Bad Request`: el administrador intenta darse de baja a sí mismo.
  - `404 Not Found`: el usuario no existe.

---

## Endpoints de Bitácora de Accesos (`RF-02.09`)

### 6. Consultar bitácora
- **Método y ruta:** `GET /api/v1/auth/bitacora`
- **Query params opcionales:**
  - `evento` (texto parcial, ej. `LOGIN`, `USUARIO_BAJA`)
  - `usuario` (nombre de usuario parcial)
  - `limite` (entero `1..500`, por defecto `100`)
- **Respuesta `200 OK`:**
```json
{
  "ok": true,
  "data": [
    {
      "id_bitacora": 12,
      "id_usuario": 4,
      "usuario": "ana.lopez",
      "evento": "USUARIO_BAJA por admin",
      "fecha": "2026-12-05T19:45:10+00:00"
    }
  ],
  "mensaje": "Bitácora consultada correctamente"
}
```

### Códigos HTTP comunes de seguridad
- `401 Unauthorized`: falta el encabezado `Authorization: Bearer <token>`, el token expiró, su `jti` figura en `tokens_revocados` o la cuenta fue dada de baja.
- `403 Forbidden`: el usuario autenticado tiene rol `CAPTURISTA` o `CONSULTOR` (solo `ADMINISTRADOR` tiene acceso).
