-- Equipo 10 — Módulo de Chatbots (E10)
-- Solo crea objetos con prefijo chatbot_; no altera tablas de otros módulos.
-- Depende por FK de usuarios (Eq2) y casos (Eq3). Convenciones: GUIA_DE_ESTILOS.md §2.1

-- Liga una cuenta de mensajería con un usuario UDINT mediante un código de un solo uso.
CREATE TABLE IF NOT EXISTS chatbot_vinculaciones (
    id_vinculacion      SERIAL PRIMARY KEY,
    id_usuario          INT NOT NULL REFERENCES usuarios (id_usuario),
    canal               VARCHAR(20) NOT NULL CHECK (canal IN ('TELEGRAM', 'WHATSAPP', 'WEB')),
    id_externo          VARCHAR(64) NOT NULL,
    codigo_vinculacion  VARCHAR(8),
    estado              VARCHAR(15) NOT NULL DEFAULT 'PENDIENTE'
        CHECK (estado IN ('PENDIENTE', 'ACTIVA', 'REVOCADA', 'EXPIRADA')),
    intentos_fallidos   SMALLINT NOT NULL DEFAULT 0,
    fecha_solicitud     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_expiracion    TIMESTAMPTZ NOT NULL,
    fecha_confirmacion  TIMESTAMPTZ,
    CONSTRAINT uq_chatbot_vinculaciones_externo UNIQUE (canal, id_externo)
);

-- Un usuario no puede tener dos vinculaciones ACTIVAS en el mismo canal.
CREATE UNIQUE INDEX IF NOT EXISTS uq_chatbot_vinculaciones_activa
    ON chatbot_vinculaciones (id_usuario, canal) WHERE estado = 'ACTIVA';

-- Conversación en curso de una vinculación.
CREATE TABLE IF NOT EXISTS chatbot_sesiones (
    id_sesion       SERIAL PRIMARY KEY,
    id_vinculacion  INT NOT NULL
        REFERENCES chatbot_vinculaciones (id_vinculacion) ON DELETE CASCADE,
    contexto        JSONB NOT NULL DEFAULT '{}'::JSONB,
    activa          BOOLEAN NOT NULL DEFAULT TRUE,
    fecha_inicio    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Bitácora: id_caso_consultado permite auditar qué expedientes se vieron por chat.
CREATE TABLE IF NOT EXISTS chatbot_mensajes (
    id_mensaje          SERIAL PRIMARY KEY,
    id_sesion           INT NOT NULL REFERENCES chatbot_sesiones (id_sesion) ON DELETE CASCADE,
    origen              VARCHAR(10) NOT NULL CHECK (origen IN ('USUARIO', 'BOT')),
    comando             VARCHAR(30),
    contenido           TEXT NOT NULL,
    id_caso_consultado  INT REFERENCES casos (id_caso),
    fecha_mensaje       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_chatbot_mensajes_sesion
    ON chatbot_mensajes (id_sesion, fecha_mensaje DESC);
