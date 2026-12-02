-- =====================================================================
-- Dueño: Equipo 4 (Módulo Capturista: casos asignados y evidencia)
-- Tablas: cap_tipos_entidad, evidencias, cap_archivos_evidencia,
--         cap_cadena_custodia, cap_relaciones_evidencia, cap_etiquetas,
--         cap_evidencias_etiquetas
-- Depende de: usuarios (Equipo 2), casos (Equipo 3)
-- Escribe en: bitacora_auditoria (Equipo 1) desde la aplicación
--
-- Reglas que garantiza el esquema:
--   * RF-04.05: la evidencia no se borra físicamente (baja lógica con
--     activo = FALSE) y la cadena de custodia es de solo inserción.
--   * RF-04.04: cada archivo guarda su hash SHA-256 (64 caracteres hex).
--   * RF-04.06: una relación no puede unir una evidencia consigo misma.
-- =====================================================================


-- Catálogo de tipos de entidad (RF-04.02). "atributos" define los campos
-- del formulario dinámico; puede sustituirse por las plantillas del Eq. 5.

CREATE TABLE IF NOT EXISTS cap_tipos_entidad (
    id_tipo_entidad   SERIAL PRIMARY KEY,
    clave             VARCHAR(30) NOT NULL UNIQUE,
    nombre            VARCHAR(60) NOT NULL,
    descripcion       TEXT NULL,
    atributos         JSONB NOT NULL DEFAULT '[]'::jsonb,
    requiere_archivo  BOOLEAN NOT NULL DEFAULT FALSE,
    activo            BOOLEAN NOT NULL DEFAULT TRUE
);


-- Evidencia capturada dentro de un caso (RF-04.02, RF-04.03)

CREATE TABLE IF NOT EXISTS evidencias (
    id_evidencia              SERIAL PRIMARY KEY,
    id_caso                   INT NOT NULL,
    id_tipo_entidad           INT NOT NULL,
    valor_principal           VARCHAR(500) NOT NULL,
    atributos                 JSONB NOT NULL DEFAULT '{}'::jsonb,
    fuente                    VARCHAR(300) NOT NULL,
    herramienta               VARCHAR(150) NOT NULL,
    fecha_obtencion           TIMESTAMP WITH TIME ZONE NOT NULL,
    id_capturista             INT NOT NULL,
    notas                     TEXT NULL,
    version                   INT NOT NULL DEFAULT 1,
    activo                    BOOLEAN NOT NULL DEFAULT TRUE,
    fecha_registro            TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_ultima_modificacion TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_evid_caso
        FOREIGN KEY (id_caso) REFERENCES casos (id_caso) ON DELETE RESTRICT,
    CONSTRAINT fk_evid_tipo
        FOREIGN KEY (id_tipo_entidad) REFERENCES cap_tipos_entidad (id_tipo_entidad),
    CONSTRAINT fk_evid_capturista
        FOREIGN KEY (id_capturista) REFERENCES usuarios (id_usuario),
    CONSTRAINT ck_evid_fecha_obtencion
        CHECK (fecha_obtencion <= fecha_registro + INTERVAL '1 day')
);

CREATE INDEX IF NOT EXISTS idx_evid_caso_activo
    ON evidencias (id_caso, fecha_registro DESC)
    WHERE activo;
CREATE INDEX IF NOT EXISTS idx_evid_tipo
    ON evidencias (id_caso, id_tipo_entidad);
CREATE INDEX IF NOT EXISTS idx_evid_atributos
    ON evidencias USING GIN (atributos);
CREATE INDEX IF NOT EXISTS idx_evid_busqueda_fulltext
    ON evidencias
    USING GIN (to_tsvector('spanish',
        valor_principal || ' ' || fuente || ' ' || herramienta || ' ' ||
        COALESCE(notas, '')));

CREATE OR REPLACE FUNCTION fn_evidencias_actualizar_modificacion()
RETURNS trigger AS $$
BEGIN
    NEW.fecha_ultima_modificacion := CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_evidencias_modificacion ON evidencias;
CREATE TRIGGER trg_evidencias_modificacion
    BEFORE UPDATE ON evidencias
    FOR EACH ROW
    EXECUTE FUNCTION fn_evidencias_actualizar_modificacion();

-- Sin borrado físico de evidencia (RF-04.05)
CREATE OR REPLACE FUNCTION fn_evidencias_sin_borrado()
RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'La evidencia no se borra físicamente; use baja lógica (activo = FALSE)';
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_evidencias_sin_borrado ON evidencias;
CREATE TRIGGER trg_evidencias_sin_borrado
    BEFORE DELETE ON evidencias
    FOR EACH ROW
    EXECUTE FUNCTION fn_evidencias_sin_borrado();

-- Archivos adjuntos con hash SHA-256 (RF-04.04). El archivo vive fuera de
-- cualquier carpeta pública; solo se descarga por la API con sesión.
CREATE TABLE IF NOT EXISTS cap_archivos_evidencia (
    id_archivo            SERIAL PRIMARY KEY,
    id_evidencia          INT NOT NULL,
    nombre_original       VARCHAR(255) NOT NULL,
    clave_almacenamiento  VARCHAR(300) NOT NULL UNIQUE,
    tipo_mime             VARCHAR(100) NOT NULL,
    tamano_bytes          BIGINT NOT NULL CHECK (tamano_bytes > 0),
    hash_sha256           CHAR(64) NOT NULL CHECK (hash_sha256 ~ '^[0-9a-f]{64}$'),
    id_usuario_carga      INT NOT NULL,
    fecha_carga           TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    activo                BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT fk_arch_evidencia
        FOREIGN KEY (id_evidencia) REFERENCES evidencias (id_evidencia) ON DELETE RESTRICT,
    CONSTRAINT fk_arch_usuario
        FOREIGN KEY (id_usuario_carga) REFERENCES usuarios (id_usuario)
);

CREATE INDEX IF NOT EXISTS idx_arch_evidencia
    ON cap_archivos_evidencia (id_evidencia);
CREATE INDEX IF NOT EXISTS idx_arch_hash
    ON cap_archivos_evidencia (hash_sha256);

-- Cadena de custodia: historial de altas y cambios (RF-04.05)
CREATE TABLE IF NOT EXISTS cap_cadena_custodia (
    id_movimiento     BIGSERIAL PRIMARY KEY,
    id_evidencia      INT NOT NULL,
    accion            VARCHAR(30) NOT NULL
        CHECK (accion IN ('ALTA', 'MODIFICACION', 'BAJA_LOGICA', 'CARGA_ARCHIVO',
                          'DESCARGA_ARCHIVO', 'VERIFICACION_HASH', 'RELACION',
                          'BAJA_RELACION', 'ETIQUETA', 'QUITAR_ETIQUETA')),
    version           INT NOT NULL,
    datos_anteriores  JSONB NULL,
    datos_nuevos      JSONB NULL,
    motivo            TEXT NULL,
    id_usuario        INT NOT NULL,
    ip_origen         INET NULL,
    fecha_movimiento  TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_cust_evidencia
        FOREIGN KEY (id_evidencia) REFERENCES evidencias (id_evidencia) ON DELETE RESTRICT,
    CONSTRAINT fk_cust_usuario
        FOREIGN KEY (id_usuario) REFERENCES usuarios (id_usuario)
);

CREATE INDEX IF NOT EXISTS idx_cust_evidencia_fecha
    ON cap_cadena_custodia (id_evidencia, fecha_movimiento DESC);

CREATE OR REPLACE FUNCTION fn_custodia_solo_insercion()
RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'cap_cadena_custodia es de solo inserción (operación %)', TG_OP;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_custodia_solo_insercion ON cap_cadena_custodia;
CREATE TRIGGER trg_custodia_solo_insercion
    BEFORE UPDATE OR DELETE ON cap_cadena_custodia
    FOR EACH ROW
    EXECUTE FUNCTION fn_custodia_solo_insercion();

-- Relaciones entre entidades (RF-04.06): persona <-> correo <-> dominio
CREATE TABLE IF NOT EXISTS cap_relaciones_evidencia (
    id_relacion            SERIAL PRIMARY KEY,
    id_evidencia_origen    INT NOT NULL,
    id_evidencia_destino   INT NOT NULL,
    tipo_relacion          VARCHAR(50) NOT NULL,
    descripcion            TEXT NULL,
    id_usuario             INT NOT NULL,
    fecha_registro         TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    activo                 BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT fk_rel_origen
        FOREIGN KEY (id_evidencia_origen) REFERENCES evidencias (id_evidencia),
    CONSTRAINT fk_rel_destino
        FOREIGN KEY (id_evidencia_destino) REFERENCES evidencias (id_evidencia),
    CONSTRAINT fk_rel_usuario
        FOREIGN KEY (id_usuario) REFERENCES usuarios (id_usuario),
    CONSTRAINT ck_rel_distintas
        CHECK (id_evidencia_origen <> id_evidencia_destino)
);

CREATE UNIQUE INDEX IF NOT EXISTS uk_rel_activa
    ON cap_relaciones_evidencia (id_evidencia_origen, id_evidencia_destino, tipo_relacion)
    WHERE activo;

-- Etiquetas (RF-04.06)
CREATE TABLE IF NOT EXISTS cap_etiquetas (
    id_etiqueta  SERIAL PRIMARY KEY,
    nombre       VARCHAR(40) NOT NULL UNIQUE,
    color        VARCHAR(20) NOT NULL DEFAULT 'cyan'
);

CREATE TABLE IF NOT EXISTS cap_evidencias_etiquetas (
    id_evidencia    INT NOT NULL,
    id_etiqueta     INT NOT NULL,
    id_usuario      INT NOT NULL,
    fecha_registro  TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_evidencia, id_etiqueta),
    CONSTRAINT fk_evet_evidencia
        FOREIGN KEY (id_evidencia) REFERENCES evidencias (id_evidencia),
    CONSTRAINT fk_evet_etiqueta
        FOREIGN KEY (id_etiqueta) REFERENCES cap_etiquetas (id_etiqueta),
    CONSTRAINT fk_evet_usuario
        FOREIGN KEY (id_usuario) REFERENCES usuarios (id_usuario)
);

-- Datos del catálogo de tipos de entidad (12 tipos de RF-04.02)
INSERT INTO cap_tipos_entidad (clave, nombre, descripcion, atributos, requiere_archivo) VALUES
('PERSONA', 'Persona', 'Persona física relacionada con el caso', '[
  {"nombre": "nombre_completo", "etiqueta": "Nombre completo", "tipo": "texto", "requerido": true, "principal": true},
  {"nombre": "alias", "etiqueta": "Alias conocido", "tipo": "texto", "requerido": false},
  {"nombre": "fecha_nacimiento", "etiqueta": "Fecha de nacimiento", "tipo": "fecha", "requerido": false},
  {"nombre": "nacionalidad", "etiqueta": "Nacionalidad", "tipo": "texto", "requerido": false},
  {"nombre": "ocupacion", "etiqueta": "Ocupación", "tipo": "texto", "requerido": false}
]', FALSE),
('ALIAS', 'Nombre de usuario / alias', 'Nombre de usuario o alias en una plataforma', '[
  {"nombre": "usuario", "etiqueta": "Nombre de usuario", "tipo": "texto", "requerido": true, "principal": true},
  {"nombre": "plataforma", "etiqueta": "Plataforma", "tipo": "texto", "requerido": false}
]', FALSE),
('CORREO', 'Correo electrónico', 'Dirección de correo electrónico', '[
  {"nombre": "correo", "etiqueta": "Correo", "tipo": "correo", "requerido": true, "principal": true},
  {"nombre": "proveedor", "etiqueta": "Proveedor", "tipo": "texto", "requerido": false},
  {"nombre": "verificado", "etiqueta": "Existencia verificada", "tipo": "booleano", "requerido": false}
]', FALSE),
('TELEFONO', 'Teléfono', 'Número telefónico', '[
  {"nombre": "numero", "etiqueta": "Número (formato internacional)", "tipo": "telefono", "requerido": true, "principal": true},
  {"nombre": "pais", "etiqueta": "País", "tipo": "texto", "requerido": false},
  {"nombre": "compania", "etiqueta": "Compañía", "tipo": "texto", "requerido": false},
  {"nombre": "tipo_linea", "etiqueta": "Tipo de línea", "tipo": "seleccion", "requerido": false, "opciones": ["MOVIL", "FIJO", "VOIP"]}
]', FALSE),
('DOMINIO', 'Dominio', 'Nombre de dominio de Internet', '[
  {"nombre": "dominio", "etiqueta": "Dominio", "tipo": "dominio", "requerido": true, "principal": true},
  {"nombre": "registrante", "etiqueta": "Registrante", "tipo": "texto", "requerido": false},
  {"nombre": "fecha_registro", "etiqueta": "Fecha de registro", "tipo": "fecha", "requerido": false},
  {"nombre": "servidores_dns", "etiqueta": "Servidores DNS", "tipo": "texto", "requerido": false}
]', FALSE),
('IP', 'Dirección IP', 'Dirección IPv4 o IPv6', '[
  {"nombre": "direccion_ip", "etiqueta": "Dirección IP", "tipo": "ip", "requerido": true, "principal": true},
  {"nombre": "asn", "etiqueta": "ASN", "tipo": "texto", "requerido": false},
  {"nombre": "pais", "etiqueta": "País", "tipo": "texto", "requerido": false},
  {"nombre": "proveedor", "etiqueta": "Proveedor", "tipo": "texto", "requerido": false}
]', FALSE),
('PERFIL_RED_SOCIAL', 'Perfil de red social', 'Perfil público en una red social', '[
  {"nombre": "url_perfil", "etiqueta": "URL del perfil", "tipo": "url", "requerido": true, "principal": true},
  {"nombre": "red_social", "etiqueta": "Red social", "tipo": "seleccion", "requerido": true, "opciones": ["Facebook", "Instagram", "X", "TikTok", "LinkedIn", "YouTube", "Telegram", "Otra"]},
  {"nombre": "usuario", "etiqueta": "Usuario", "tipo": "texto", "requerido": false},
  {"nombre": "seguidores", "etiqueta": "Seguidores", "tipo": "numero", "requerido": false}
]', FALSE),
('UBICACION', 'Ubicación', 'Lugar físico o coordenadas', '[
  {"nombre": "descripcion", "etiqueta": "Descripción del lugar", "tipo": "texto", "requerido": true, "principal": true},
  {"nombre": "direccion", "etiqueta": "Dirección", "tipo": "texto", "requerido": false},
  {"nombre": "latitud", "etiqueta": "Latitud", "tipo": "numero", "requerido": false},
  {"nombre": "longitud", "etiqueta": "Longitud", "tipo": "numero", "requerido": false}
]', FALSE),
('ORGANIZACION', 'Organización', 'Empresa, grupo u organización', '[
  {"nombre": "nombre", "etiqueta": "Nombre", "tipo": "texto", "requerido": true, "principal": true},
  {"nombre": "giro", "etiqueta": "Giro", "tipo": "texto", "requerido": false},
  {"nombre": "sitio_web", "etiqueta": "Sitio web", "tipo": "url", "requerido": false}
]', FALSE),
('VEHICULO', 'Vehículo', 'Vehículo automotor', '[
  {"nombre": "placa", "etiqueta": "Placa", "tipo": "texto", "requerido": true, "principal": true},
  {"nombre": "marca", "etiqueta": "Marca", "tipo": "texto", "requerido": false},
  {"nombre": "modelo", "etiqueta": "Modelo", "tipo": "texto", "requerido": false},
  {"nombre": "color", "etiqueta": "Color", "tipo": "texto", "requerido": false},
  {"nombre": "anio", "etiqueta": "Año", "tipo": "numero", "requerido": false}
]', FALSE),
('IMAGEN', 'Imagen', 'Fotografía o captura de pantalla', '[
  {"nombre": "titulo", "etiqueta": "Título", "tipo": "texto", "requerido": true, "principal": true},
  {"nombre": "origen_url", "etiqueta": "URL de origen", "tipo": "url", "requerido": false},
  {"nombre": "descripcion", "etiqueta": "Descripción", "tipo": "texto_largo", "requerido": false}
]', TRUE),
('DOCUMENTO', 'Documento', 'Documento digital (PDF, Office, texto)', '[
  {"nombre": "titulo", "etiqueta": "Título", "tipo": "texto", "requerido": true, "principal": true},
  {"nombre": "tipo_documento", "etiqueta": "Tipo de documento", "tipo": "texto", "requerido": false},
  {"nombre": "descripcion", "etiqueta": "Descripción", "tipo": "texto_largo", "requerido": false}
]', TRUE)
ON CONFLICT (clave) DO NOTHING;
