# Minuta de Análisis del Documento UDINT y Aclaración de Dudas

**Proyecto:** Plataforma de Inteligencia UDINT – UPSLP <br>
**Equipo:** Equipo 4 – Módulo Capturista: casos asignados y evidencia <br>
**Responsable:** Héctor Josué Gómez Salazar <br>
**Actividad del cronograma:** Tarea 2

-------------------------

## Registro de dudas y acuerdos técnicos

| # | Tema/Duda Identificada | Resolución / Acuerdo | Impacto en el Módulo Capturista (Eq. 4) |
| --- | --- | --- | --- |
| 1 | Delimitación del alcance: ¿Se recortarán módulos o requisitos del documento original? | El grupo acordó implementar la totalidad de los requisitos planteados en la asignación, apoyados con una semana adicional de prórroga otorgada por el docente. | Se mantienen todos los requisitos obligatorios (RF-04.01 a RF-04.05, RF-04.07) y los deseables (RF-04.06 relaciones/etiquetas y RF-04.08 formularios dinámicos) |
| 2 | Stack tecnológico definitivo: El Avance 1 del Eq. 1 mencionaba NestJS, pero la Guía de Estilos especifica Python. | Se ratifica Python + FastAPI para el backend, React + Vite + Tailwind CSS para el frontend y PostgreSQL para la base de datos. | Los esquemas Pydantic, rutas /api/v1/ y modelos SQLAlchemy/SQL del Equipo 4 se diseñarán siguiendo PEP 8 y snake_case. |
| 3 | Dependencias de BD (llaves foráneas): ¿Cómo referenciar usuarios y casos? | El Eq. 1 y Eq. 3 publicaron las migraciones base: usuarios(id_usuario), casos(id_caso) y asignaciones_caso (con índice parcial por usuario activo y rol CAPTURISTA). | Las tablas de evidencia usarán id_caso e id_usuario con ON DELETE RESTRICT para proteger la integridad auditable. |
| 4 | Bitácora y cadena de custodia: ¿Dónde se registran las acciones sensibles? | Existe la tabla común bitacora_auditoria (de solo inserción mediante trigger) que acepta modulo = 'CAPTURISTA'. | Además del historial propio de cambios de evidencia (RF-04.05), cada alta, edición o descarga se registrará en bitacora_auditoria. |
| 5 | Privacidad y archivos adjuntos: ¿Cómo manejar datos personales y evidencia binaria? | Prohibido usar datos reales (LFPDPPP); solo se usa el caso ficticio común. Archivos en disco/MinIO sin URL pública directa, validando sesión JWT y rol en backend. | Se calculará el hash SHA-256 al subir cada archivo (RF-04.04) y se restringirá tamaño (configurable, p. ej. 20 MB) y tipo MIME. |
| 6 | Interfaz con Equipo 3 y Equipo 5: ¿Cómo se intercambian datos? | El Eq. 3 expone /api/v1/casos (OpenAPI 3.0.3). El Eq. 4 proveerá la API de evidencia y un resumen por caso al Eq. 3, y alineará el catálogo con el Eq. 5. | El contrato OpenAPI del Eq. 4 incluirá endpoints de resumen por caso y soporte para atributos dinámicos en JSONB. |
