-- =====================================================================
-- Equipo 7 · DATOS 100 % FICTICIOS para probar el Módulo Consultor.
-- NO se monta en docker-compose: cárguelo a mano si lo necesita:
--   docker exec -i udint_postgres psql -U udint_user -d udint_db < database/seeds/eq07_datos_ficticios_consultor.sql
-- Usuarios usados: 1 (admin/creador), 701 y 702 (consultores de prueba).
-- =====================================================================
INSERT INTO usuarios (id_usuario) VALUES (1), (701), (702) ON CONFLICT DO NOTHING;

INSERT INTO casos (numero_caso, titulo, descripcion, entidad_afectada, categoria_delito, prioridad, estatus, id_usuario_creador) VALUES
 ('UDINT-2026-0701', 'Fraude en tienda en línea "Ofertas Ficticias"', 'Cobros no reconocidos tras compras en un sitio apócrifo. Caso de práctica.', 'Banco Ejemplo', 'Fraude Informático', 'ALTA', 'EN INVESTIGACION', 1),
 ('UDINT-2026-0702', 'Suplantación de perfil en red social', 'Perfil falso que suplanta a una víctima ficticia.', 'Persona física', 'Suplantación de identidad', 'MEDIA', 'ABIERTO', 1),
 ('UDINT-2026-0703', 'Extorsión telefónica simulada', 'Llamadas de extorsión con números ficticios.', 'Telefonía Simulada', 'Extorsión', 'CRITICA', 'ABIERTO', 1)
ON CONFLICT (numero_caso) DO NOTHING;

INSERT INTO evidencias (id_caso, id_tipo_entidad, valor_principal, atributos, fuente, herramienta, fecha_obtencion, id_capturista)
SELECT c.id_caso, t.id_tipo_entidad, v.valor, v.atributos::jsonb, 'Fuente abierta ficticia', 'Herramienta de práctica', CURRENT_TIMESTAMP, 1
FROM (VALUES
  ('UDINT-2026-0701', 'PERSONA',  'Juan Pérez Ejemplo',        '{"nombre_completo":"Juan Pérez Ejemplo","alias":"jp_ejemplo"}'),
  ('UDINT-2026-0701', 'TELEFONO', '+524441234567',             '{"numero":"+524441234567","tipo_linea":"MOVIL"}'),
  ('UDINT-2026-0701', 'CORREO',   'ventas@ofertas.test',       '{"correo":"ventas@ofertas.test"}'),
  ('UDINT-2026-0701', 'DOMINIO',  'ofertas-ficticias.test',    '{"dominio":"ofertas-ficticias.test"}'),
  ('UDINT-2026-0702', 'PERSONA',  'Ana Gómez Prueba',          '{"nombre_completo":"Ana Gómez Prueba","alias":"ana.g"}'),
  ('UDINT-2026-0703', 'PERSONA',  'Luis Torres Simulado',      '{"nombre_completo":"Luis Torres Simulado"}'),
  ('UDINT-2026-0703', 'TELEFONO', '+524440001122',             '{"numero":"+524440001122"}')
) AS v(numero, clave, valor, atributos)
JOIN casos c ON c.numero_caso = v.numero
JOIN cap_tipos_entidad t ON t.clave = v.clave
WHERE NOT EXISTS (SELECT 1 FROM evidencias e WHERE e.id_caso = c.id_caso AND e.valor_principal = v.valor);

-- Permisos: 701 ve el 0701 completo y el 0702 parcial; 702 ve el 0703 sin máscara
INSERT INTO permisos_consulta_caso (id_usuario, id_caso, campos_visibles, ver_sin_mascara, id_usuario_otorgo)
SELECT v.u, c.id_caso, v.campos::text[], v.vsm, 1
FROM (VALUES
  (701, 'UDINT-2026-0701', '{titulo,descripcion,entidad_afectada,categoria_delito,prioridad,estatus,fecha_apertura,fecha_cierre,evidencia}', FALSE),
  (701, 'UDINT-2026-0702', '{titulo,estatus,categoria_delito}', FALSE),
  (702, 'UDINT-2026-0703', '{titulo,estatus,prioridad,evidencia}', TRUE)
) AS v(u, numero, campos, vsm)
JOIN casos c ON c.numero_caso = v.numero
ON CONFLICT (id_usuario, id_caso) DO NOTHING;
