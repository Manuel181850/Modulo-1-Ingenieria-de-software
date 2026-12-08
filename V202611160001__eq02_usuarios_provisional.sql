-- =====================================================================
-- UDINT - Equipo 2: Esquema final completo
-- Parte 1: roles, usuarios, tokens_revocados
-- Parte 2: notificaciones, credenciales_servicio
-- Parte 3: bitacora_accesos
-- Mantiene tabla usuarios con id_usuario SERIAL PRIMARY KEY e inserta
-- usuario inicial (id_usuario = 1) para compatibilidad con los demás equipos.
-- =====================================================================

-- 1. Catálogo de roles (Parte 1) --------------------------------------
CREATE TABLE IF NOT EXISTS roles (
    id_rol SERIAL PRIMARY KEY,
    nombre VARCHAR(20) NOT NULL UNIQUE,
    descripcion VARCHAR(200) NOT NULL
);

INSERT INTO roles (nombre, descripcion) VALUES
    ('ADMINISTRADOR', 'Gestiona usuarios, roles, credenciales y consulta la bitácora'),
    ('CAPTURISTA', 'Captura y da seguimiento a casos de investigación'),
    ('CONSULTOR', 'Consulta casos y reportes sin modificarlos')
ON CONFLICT (nombre) DO NOTHING;

-- 2. Usuarios (Parte 1) -----------------------------------------------
CREATE TABLE IF NOT EXISTS usuarios (
    id_usuario SERIAL PRIMARY KEY,
    usuario VARCHAR(50) NOT NULL UNIQUE,
    nombre VARCHAR(120) NOT NULL,
    correo VARCHAR(150) UNIQUE,
    password_hash TEXT NOT NULL,
    id_rol INT NOT NULL REFERENCES roles (id_rol),
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    intentos_fallidos INT NOT NULL DEFAULT 0 CHECK (intentos_fallidos >= 0),
    bloqueado_hasta TIMESTAMPTZ,
    ultimo_acceso TIMESTAMPTZ,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT now(),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_usuarios_id_rol ON usuarios (id_rol);

-- Datos semilla: usuario inicial con id_usuario = 1 para pruebas de otros equipos
-- Nota: ejecutar crear_usuarios.py en backend para asignar el hash Argon2 real.
INSERT INTO usuarios (usuario, nombre, correo, password_hash, id_rol, activo)
SELECT
    'admin',
    'Administrador Inicial',
    'admin@upslp.edu.mx',
    'PENDIENTE_HASH_ARGON2_EJECUTAR_CREAR_USUARIOS',
    r.id_rol,
    TRUE
FROM roles r
WHERE r.nombre = 'ADMINISTRADOR'
ON CONFLICT (usuario) DO NOTHING;

-- 3. Tokens JWT cerrados / cierre de sesión (Parte 1) -----------------
CREATE TABLE IF NOT EXISTS tokens_revocados (
    id_token_revocado SERIAL PRIMARY KEY,
    jti VARCHAR(36) NOT NULL UNIQUE,
    id_usuario INT REFERENCES usuarios (id_usuario) ON DELETE CASCADE,
    expira_en TIMESTAMPTZ NOT NULL,
    revocado_en TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_tokens_revocados_expira
    ON tokens_revocados (expira_en);

-- 4. Notificaciones (Parte 2) -----------------------------------------
CREATE TABLE IF NOT EXISTS notificaciones (
    id_notificacion SERIAL PRIMARY KEY,
    id_usuario INT NOT NULL REFERENCES usuarios (id_usuario) ON DELETE CASCADE,
    titulo VARCHAR(150) NOT NULL,
    mensaje TEXT NOT NULL,
    leida BOOLEAN NOT NULL DEFAULT FALSE,
    creada_en TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_notificaciones_id_usuario
    ON notificaciones (id_usuario, leida);

-- 5. Credenciales de servicio / API Keys (Parte 2) --------------------
CREATE TABLE IF NOT EXISTS credenciales_servicio (
    id_credencial SERIAL PRIMARY KEY,
    nombre VARCHAR(120) NOT NULL,
    hash_clave VARCHAR(128) NOT NULL UNIQUE,
    alcance VARCHAR(255) NOT NULL,
    activa BOOLEAN NOT NULL DEFAULT TRUE,
    creada_en TIMESTAMPTZ NOT NULL DEFAULT now(),
    expira_en TIMESTAMPTZ NULL
);

-- 6. Bitácora de accesos y movimientos de cuentas (Parte 3) -----------
CREATE TABLE IF NOT EXISTS bitacora_accesos (
    id_bitacora SERIAL PRIMARY KEY,
    id_usuario INT NULL REFERENCES usuarios (id_usuario) ON DELETE SET NULL,
    usuario VARCHAR(150) NOT NULL,
    evento VARCHAR(120) NOT NULL,
    fecha TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_bitacora_accesos_fecha
    ON bitacora_accesos (fecha DESC);

CREATE INDEX IF NOT EXISTS idx_bitacora_accesos_id_usuario
    ON bitacora_accesos (id_usuario);

CREATE INDEX IF NOT EXISTS idx_bitacora_accesos_evento
    ON bitacora_accesos (evento);
