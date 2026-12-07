-- =====================================================================
-- Dueño: Equipo 9 (Herramienta complementaria: Módulo IA - PoC RAG)
-- Tabla: ia_mensajes
-- Depende de: casos (Equipo 3), usuarios (Equipo 2)
-- =====================================================================

CREATE TABLE IF NOT EXISTS ia_mensajes (
    id_mensaje       SERIAL PRIMARY KEY,
    id_usuario       INT NULL,
    id_caso          INT NULL,
    canal            VARCHAR(20) NOT NULL DEFAULT 'WEB'
        CHECK (canal IN ('WEB', 'TELEGRAM', 'WHATSAPP', 'ALEXA')),
    pregunta         TEXT NOT NULL,
    respuesta        TEXT NOT NULL,
    citas            JSONB NOT NULL DEFAULT '[]'::jsonb,
    sin_informacion  BOOLEAN NOT NULL DEFAULT FALSE,
    fecha_registro   TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_ia_msg_usuario
        FOREIGN KEY (id_usuario) REFERENCES usuarios (id_usuario) ON DELETE SET NULL,
    CONSTRAINT fk_ia_msg_caso
        FOREIGN KEY (id_caso) REFERENCES casos (id_caso) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_ia_mensajes_caso
    ON ia_mensajes (id_caso, fecha_registro DESC);

CREATE INDEX IF NOT EXISTS idx_ia_mensajes_fecha
    ON ia_mensajes (fecha_registro DESC);