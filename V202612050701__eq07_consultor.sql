-- =====================================================================
-- Dueño: Equipo 7 · Módulo Consultor (solo lectura)
-- Tablas: permisos_consulta_caso, solicitudes_acceso_caso
-- Vistas restringidas: v_consultor_casos, v_consultor_evidencias
-- Depende de: usuarios (Eq. 2), casos (Eq. 3), evidencias y
--             cap_tipos_entidad (Eq. 4). Escribe en bitacora_auditoria (Eq. 1).
--
-- No modifica tablas de otros equipos. Las vistas filtran por el usuario
-- de la transacción: SELECT set_config('app.id_usuario', '<id>', true).
-- Si no se fija, las vistas no regresan filas.
-- =====================================================================

CREATE TABLE IF NOT EXISTS permisos_consulta_caso (
    id_permiso         SERIAL PRIMARY KEY,
    id_usuario         INT NOT NULL,
    id_caso            INT NOT NULL,
    -- Campos del caso que el consultor puede ver (matriz de visibilidad)
    campos_visibles    TEXT[] NOT NULL DEFAULT ARRAY['titulo', 'estatus'],
    -- FALSE: teléfonos y correos de la evidencia se muestran enmascarados
    ver_sin_mascara    BOOLEAN NOT NULL DEFAULT FALSE,
    vigente_hasta      DATE NULL,
    id_usuario_otorgo  INT NULL,
    fecha_otorgado     TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uk_permiso_usuario_caso UNIQUE (id_usuario, id_caso),
    CONSTRAINT fk_perm_usuario FOREIGN KEY (id_usuario) REFERENCES usuarios (id_usuario),
    CONSTRAINT fk_perm_caso FOREIGN KEY (id_caso) REFERENCES casos (id_caso) ON DELETE RESTRICT,
    CONSTRAINT fk_perm_otorgo FOREIGN KEY (id_usuario_otorgo) REFERENCES usuarios (id_usuario),
    CONSTRAINT ck_perm_campos CHECK (campos_visibles <@ ARRAY[
        'titulo', 'descripcion', 'entidad_afectada', 'categoria_delito', 'prioridad',
        'estatus', 'fecha_apertura', 'fecha_cierre', 'evidencia']::TEXT[])
);

CREATE INDEX IF NOT EXISTS idx_perm_usuario ON permisos_consulta_caso (id_usuario);

CREATE TABLE IF NOT EXISTS solicitudes_acceso_caso (
    id_solicitud         SERIAL PRIMARY KEY,
    id_usuario           INT NOT NULL,
    numero_caso          VARCHAR(30) NOT NULL,
    justificacion        VARCHAR(1000) NOT NULL CHECK (char_length(justificacion) >= 20),
    campos_solicitados   TEXT[] NOT NULL DEFAULT ARRAY['titulo', 'estatus'],
    estado               VARCHAR(10) NOT NULL DEFAULT 'PENDIENTE'
        CHECK (estado IN ('PENDIENTE', 'APROBADA', 'RECHAZADA')),
    fecha_solicitud      TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    id_usuario_resolvio  INT NULL,
    fecha_resolucion     TIMESTAMP WITH TIME ZONE NULL,
    motivo_resolucion    VARCHAR(500) NULL,
    CONSTRAINT fk_sol_usuario FOREIGN KEY (id_usuario) REFERENCES usuarios (id_usuario),
    CONSTRAINT fk_sol_resolvio FOREIGN KEY (id_usuario_resolvio) REFERENCES usuarios (id_usuario)
);

-- Una sola solicitud pendiente por usuario y caso
CREATE UNIQUE INDEX IF NOT EXISTS uk_sol_pendiente
    ON solicitudes_acceso_caso (id_usuario, numero_caso) WHERE estado = 'PENDIENTE';

CREATE OR REPLACE FUNCTION fn_consultor_usuario_sesion() RETURNS INT
LANGUAGE sql STABLE AS $$
    SELECT NULLIF(current_setting('app.id_usuario', true), '')::INT
$$;

-- Casos autorizados al usuario de la sesión; columnas no autorizadas en NULL
CREATE OR REPLACE VIEW v_consultor_casos WITH (security_barrier) AS
SELECT c.id_caso,
       c.numero_caso,
       CASE WHEN 'titulo'           = ANY(p.campos_visibles) THEN c.titulo END           AS titulo,
       CASE WHEN 'descripcion'      = ANY(p.campos_visibles) THEN c.descripcion END      AS descripcion,
       CASE WHEN 'entidad_afectada' = ANY(p.campos_visibles) THEN c.entidad_afectada END AS entidad_afectada,
       CASE WHEN 'categoria_delito' = ANY(p.campos_visibles) THEN c.categoria_delito END AS categoria_delito,
       CASE WHEN 'prioridad'        = ANY(p.campos_visibles) THEN c.prioridad END        AS prioridad,
       CASE WHEN 'estatus'          = ANY(p.campos_visibles) THEN c.estatus END          AS estatus,
       CASE WHEN 'fecha_apertura'   = ANY(p.campos_visibles) THEN c.fecha_apertura END   AS fecha_apertura,
       CASE WHEN 'fecha_cierre'     = ANY(p.campos_visibles) THEN c.fecha_cierre END     AS fecha_cierre,
       p.campos_visibles,
       p.ver_sin_mascara,
       p.vigente_hasta
FROM casos c
JOIN permisos_consulta_caso p ON p.id_caso = c.id_caso
WHERE p.id_usuario = fn_consultor_usuario_sesion()
  AND (p.vigente_hasta IS NULL OR p.vigente_hasta >= CURRENT_DATE);

-- Evidencia activa de casos con permiso 'evidencia' (sin archivos ni rutas)
CREATE OR REPLACE VIEW v_consultor_evidencias WITH (security_barrier) AS
SELECT e.id_evidencia,
       e.id_caso,
       t.clave  AS tipo_clave,
       t.nombre AS tipo,
       e.valor_principal,
       e.atributos,
       e.fuente,
       e.herramienta,
       e.fecha_obtencion
FROM evidencias e
JOIN cap_tipos_entidad t ON t.id_tipo_entidad = e.id_tipo_entidad
JOIN permisos_consulta_caso p ON p.id_caso = e.id_caso
WHERE e.activo
  AND p.id_usuario = fn_consultor_usuario_sesion()
  AND (p.vigente_hasta IS NULL OR p.vigente_hasta >= CURRENT_DATE)
  AND 'evidencia' = ANY(p.campos_visibles);
