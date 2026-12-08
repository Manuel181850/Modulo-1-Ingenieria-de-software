CREATE TABLE IF NOT EXISTS plantilla (
    id_plantilla SERIAL PRIMARY KEY,
    slug VARCHAR(60) NOT NULL UNIQUE,
    nombre VARCHAR(120) NOT NULL,
    tipo_entidad VARCHAR(60) NOT NULL,
    activa BOOLEAN NOT NULL DEFAULT TRUE,
    fuente_licencia VARCHAR(160) DEFAULT 'obsidian-osint-templates (CC BY-SA 4.0)',
    id_usuario_creador INTEGER,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS plantilla_version (
    id_version SERIAL PRIMARY KEY,
    id_plantilla INTEGER NOT NULL REFERENCES plantilla(id_plantilla) ON DELETE CASCADE,
    numero_version INTEGER NOT NULL DEFAULT 1,
    notas_cambio TEXT,
    esquema_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (id_plantilla, numero_version)
);

CREATE TABLE IF NOT EXISTS captura (
    id_captura SERIAL PRIMARY KEY,
    id_caso INTEGER NOT NULL,
    id_version INTEGER NOT NULL REFERENCES plantilla_version(id_version),
    id_capturista INTEGER NOT NULL,
    titulo VARCHAR(180) NOT NULL,
    estado VARCHAR(20) NOT NULL DEFAULT 'borrador',
    datos_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    vinculos_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    evidencias_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finalizado_en TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS exportacion_reporte (
    id_exportacion SERIAL PRIMARY KEY,
    id_caso INTEGER NOT NULL,
    id_captura INTEGER REFERENCES captura(id_captura) ON DELETE SET NULL,
    id_usuario INTEGER NOT NULL,
    formato VARCHAR(10) NOT NULL,
    hash_sha256 VARCHAR(64) NOT NULL,
    generado_en TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS bitacora_captura (
    id_bitacora SERIAL PRIMARY KEY,
    id_usuario INTEGER NOT NULL,
    id_captura INTEGER REFERENCES captura(id_captura) ON DELETE SET NULL,
    accion VARCHAR(50) NOT NULL,
    detalle_json JSONB,
    fecha_hora TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_captura_caso ON captura(id_caso);
CREATE INDEX IF NOT EXISTS idx_captura_estado ON captura(estado);
CREATE INDEX IF NOT EXISTS idx_exportacion_caso ON exportacion_reporte(id_caso);

INSERT INTO plantilla (slug, nombre, tipo_entidad)
VALUES
    ('persona', 'Persona', 'persona'),
    ('cuenta', 'Cuenta / Nombre de usuario', 'cuenta'),
    ('correo', 'Correo electrónico', 'correo'),
    ('telefono', 'Número telefónico', 'telefono'),
    ('dominio_ip', 'Dominio o IP', 'dominio_ip'),
    ('organizacion', 'Organización', 'organizacion'),
    ('ubicacion', 'Ubicación', 'ubicacion')
ON CONFLICT (slug) DO UPDATE
SET nombre = EXCLUDED.nombre,
    tipo_entidad = EXCLUDED.tipo_entidad,
    activa = TRUE;

INSERT INTO plantilla_version (id_plantilla, numero_version)
SELECT id_plantilla, 1
FROM plantilla
WHERE slug IN (
    'persona', 'cuenta', 'correo', 'telefono',
    'dominio_ip', 'organizacion', 'ubicacion'
)
ON CONFLICT (id_plantilla, numero_version) DO NOTHING;