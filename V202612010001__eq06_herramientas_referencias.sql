-- =====================================================================
-- Dueño: Equipo 6 (Módulo Herramientas y Referencias)
-- Tablas: herramientas_osint, materiales_referencia
-- =====================================================================

CREATE TABLE IF NOT EXISTS herramientas_osint (
    id_herramienta        SERIAL PRIMARY KEY,
    nombre                VARCHAR(120) NOT NULL UNIQUE,
    descripcion           TEXT NOT NULL,
    categoria             VARCHAR(60) NOT NULL,
    url                   VARCHAR(500) NOT NULL,
    tipo_dato_entrada     VARCHAR(120) NOT NULL,
    modelo_costo          VARCHAR(30) NOT NULL
        CHECK (modelo_costo IN ('Gratuita', 'Freemium', 'De pago')),
    notas_uso_etico_legal TEXT NOT NULL,
    activa                BOOLEAN NOT NULL DEFAULT TRUE,
    fecha_creacion        TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion   TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_herramientas_categoria
    ON herramientas_osint (categoria)
    WHERE activa = TRUE;

CREATE INDEX IF NOT EXISTS idx_herramientas_modelo_costo
    ON herramientas_osint (modelo_costo)
    WHERE activa = TRUE;

CREATE TABLE IF NOT EXISTS materiales_referencia (
    id_material           SERIAL PRIMARY KEY,
    titulo                VARCHAR(160) NOT NULL,
    tipo_material         VARCHAR(30) NOT NULL
        CHECK (tipo_material IN ('GUIA', 'METODOLOGIA', 'DOCUMENTO', 'ENLACE')),
    descripcion           TEXT NOT NULL,
    url_o_ruta            VARCHAR(500) NOT NULL,
    categoria_relacionada VARCHAR(60) NULL,
    id_usuario_creador    INT NOT NULL,
    fecha_creacion        TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_material_usuario_creador
        FOREIGN KEY (id_usuario_creador)
        REFERENCES usuarios (id_usuario)
);

CREATE INDEX IF NOT EXISTS idx_materiales_tipo
    ON materiales_referencia (tipo_material);