-- =====================================================================
-- Seed inicial consolidado para pruebas e integración (Equipo 1)
-- =====================================================================

INSERT INTO usuarios (id_usuario, usuario, nombre, correo, password_hash, id_rol)
SELECT v.id_usuario, v.usuario, v.nombre, v.correo, v.password_hash, r.id_rol
FROM (
  VALUES
    (1, 'admin', 'Administrador Inicial', 'admin@upslp.edu.mx', 'scrypt$7a4f238897440b7be478ee308d4987c8$e72570a5ea53d97e2b1e58ee696a9ae959643db26f8ddf25d0d503a19bf2b258b6af99002604b59760ca70664742c0a46163de22abf53f9fe4d8b9f8920f5a09', 'ADMINISTRADOR'),
    (2, 'investigador1', 'Investigador Prueba', 'investigador1@upslp.edu.mx', 'scrypt$7a4f238897440b7be478ee308d4987c8$e72570a5ea53d97e2b1e58ee696a9ae959643db26f8ddf25d0d503a19bf2b258b6af99002604b59760ca70664742c0a46163de22abf53f9fe4d8b9f8920f5a09', 'CONSULTOR'),
    (3, 'capturista1', 'Capturista Prueba', 'capturista1@upslp.edu.mx', 'scrypt$7a4f238897440b7be478ee308d4987c8$e72570a5ea53d97e2b1e58ee696a9ae959643db26f8ddf25d0d503a19bf2b258b6af99002604b59760ca70664742c0a46163de22abf53f9fe4d8b9f8920f5a09', 'CAPTURISTA')
) AS v(id_usuario, usuario, nombre, correo, password_hash, rol_nombre)
JOIN roles r ON UPPER(r.nombre) = v.rol_nombre
ON CONFLICT (id_usuario) DO UPDATE
  SET id_rol = EXCLUDED.id_rol,
      password_hash = EXCLUDED.password_hash
  WHERE usuarios.usuario = EXCLUDED.usuario;

SELECT setval('usuarios_id_usuario_seq', (SELECT MAX(id_usuario) FROM usuarios));

INSERT INTO casos (
    numero_caso, titulo, descripcion, entidad_afectada,
    categoria_delito, prioridad, estatus, fecha_cierre, id_usuario_creador
) VALUES
('UDINT-2026-0001', 'Campaña de phishing suplantando portal bancario nacional', 'Detección de múltiples dominios recién registrados que replican la interfaz de acceso bancario para captura de credenciales mediante enlaces enviados por SMS.', 'Banco Nacional de México', 'Phishing', 'CRITICA', 'EN INVESTIGACION', NULL, 1),
('UDINT-2026-0002', 'Suplantación de identidad corporativa en redes sociales', 'Creación de perfiles falsos en Instagram y WhatsApp Business ofreciendo créditos fraudulentos a nombre de una financiera regulada.', 'Financiera del Centro S.A.', 'Suplantacion de Identidad', 'ALTA', 'ABIERTO', NULL, 1),
('UDINT-2026-0003', 'Filtración de base de datos de clientes en foro clandestino', 'Publicación de muestra con 15,000 registros de correo electrónico, teléfono y RFC atribuida a una brecha en servidor web desactualizado.', 'Comercializadora Potosina', 'Fuga de Informacion', 'CRITICA', 'EN INVESTIGACION', NULL, 1),
('UDINT-2026-0004', 'Fraude mediante tiendas en línea apócrifas de electrónica', 'Red de sitios web con pasarelas de pago falsas que simulan remates de equipos de cómputo sin realizar entregas.', 'Consumidores Generales', 'Fraude', 'MEDIA', 'EN PAUSA', NULL, 1),
('UDINT-2026-0005', 'Incidente de ransomware en servidor de archivos administrativo', 'Cifrado parcial de documentos internos mediante variante LockBit; análisis forense concluido y respaldo restaurado sin pago de rescate.', 'Logística Industrial del Bajío', 'Ransomware', 'ALTA', 'CERRADO', NOW() - INTERVAL '2 days', 1)
ON CONFLICT (numero_caso) DO NOTHING;

INSERT INTO asignaciones_caso (id_caso, id_usuario, rol_en_caso, id_usuario_asigno, activo)
SELECT c.id_caso, v.id_usuario, v.rol_en_caso, 1, TRUE
FROM (
    VALUES
        ('UDINT-2026-0001', 1, 'INVESTIGADOR'),
        ('UDINT-2026-0001', 2, 'CAPTURISTA'),
        ('UDINT-2026-0002', 1, 'INVESTIGADOR'),
        ('UDINT-2026-0003', 2, 'INVESTIGADOR'),
        ('UDINT-2026-0003', 3, 'CAPTURISTA'),
        ('UDINT-2026-0004', 1, 'INVESTIGADOR'),
        ('UDINT-2026-0005', 2, 'INVESTIGADOR')
) AS v(numero_caso, id_usuario, rol_en_caso)
JOIN casos c ON c.numero_caso = v.numero_caso
WHERE NOT EXISTS (
    SELECT 1 FROM asignaciones_caso a
    WHERE a.id_caso = c.id_caso AND a.id_usuario = v.id_usuario AND a.rol_en_caso = v.rol_en_caso
);
INSERT INTO herramientas_osint
    (nombre, descripcion, categoria, url, tipo_dato_entrada, modelo_costo, notas_uso_etico_legal)
VALUES
    ('WhatsMyName', 'Buscador de nombres de usuario en cientos de plataformas web y redes sociales.', 'Personas', 'https://whatsmyname.app/', 'Nombre de usuario', 'Gratuita', 'Verificar términos de servicio de las plataformas consultadas; uso exclusivo para fines de investigación autorizada y respetando la LFPDPPP.'),
    ('Sherlock', 'Herramienta de línea de comandos para rastrear cuentas de redes sociales por nombre de usuario.', 'Personas', 'https://github.com/sherlock-project/sherlock', 'Nombre de usuario', 'Gratuita', 'Código abierto; evitar consultas masivas automatizadas que vulneren límites de tasa de sitios terceros.'),
    ('Maigret', 'Recopilador de expedientes de personas a partir de un nombre de usuario en múltiples sitios.', 'Personas', 'https://github.com/soxoj/maigret', 'Nombre de usuario', 'Gratuita', 'No almacenar ni difundir perfiles de personas reales fuera del marco legal autorizado por la UDINT.'),
    ('Namechk', 'Verificador de disponibilidad y registro de nombres de usuario y dominios en servicios populares.', 'Personas', 'https://namechk.com/', 'Nombre de usuario / Dominio', 'Freemium', 'Uso informativo sobre disponibilidad pública; respetar políticas de privacidad de cada plataforma.'),
    ('PeekYou', 'Motor de búsqueda de personas que indexa perfiles públicos en redes sociales y sitios web.', 'Personas', 'https://www.peekyou.com/', 'Nombre completo / Usuario', 'Freemium', 'Consultar únicamente información de acceso público; prohibido el hostigamiento o uso fuera de investigación oficial.'),
    ('TruePeopleSearch', 'Directorio público de búsqueda inversa de personas, direcciones y teléfonos en EE. UU.', 'Personas', 'https://www.truepeoplesearch.com/', 'Nombre / Teléfono / Dirección', 'Gratuita', 'Aplicable solo a registros públicos en jurisdicción estadounidense; tratar datos conforme a la LFPDPPP.'),
    ('Have I Been Pwned', 'Verificador de exposición de correos electrónicos y contraseñas en brechas de seguridad conocidas.', 'Correos', 'https://haveibeenpwned.com/', 'Correo electrónico', 'Freemium', 'No utilizar la información de filtraciones para acceso no autorizado; uso preventivo y forense.'),
    ('Hunter.io', 'Buscador y verificador de direcciones de correo electrónico corporativas asociadas a un dominio.', 'Correos', 'https://hunter.io/', 'Dominio / Correo electrónico', 'Freemium', 'Respetar normativas anti-spam y de protección de datos personales en contactos corporativos.'),
    ('Holehe', 'Herramienta que verifica si un correo electrónico está registrado en diversas plataformas web.', 'Correos', 'https://github.com/megadose/holehe', 'Correo electrónico', 'Gratuita', 'No abusar de endpoints de recuperación de contraseña; emplear únicamente en investigaciones legitimadas.'),
    ('Epieos', 'Motor de búsqueda OSINT que obtiene información pública vinculada a un correo o teléfono.', 'Correos', 'https://epieos.com/', 'Correo electrónico / Teléfono', 'Freemium', 'Limitar la consulta a datos públicos indexados; apegarse estrictamente al marco legal de privacidad.'),
    ('EmailRep', 'Servicio de evaluación de reputación y actividad pública asociada a una dirección de correo.', 'Correos', 'https://emailrep.io/', 'Correo electrónico', 'Freemium', 'Uso orientado a prevención de fraude y análisis de amenazas; respetar límites de API.'),
    ('PhoneInfoga', 'Framework avanzado para recopilar información pública de números telefónicos internacionales.', 'Teléfonos', 'https://github.com/sundowndev/phoneinfoga', 'Número telefónico', 'Gratuita', 'No realizar llamadas ni mensajes no solicitados; consultar únicamente fuentes abiertas y metadatos públicos.'),
    ('NumLookup', 'Servicio gratuito de búsqueda inversa de números telefónicos y validación de operadora.', 'Teléfonos', 'https://www.numlookup.com/', 'Número telefónico', 'Freemium', 'Verificar la exactitud de los registros antes de usarlos como evidencia; cumplir con la LFPDPPP.'),
    ('Truecaller Web', 'Identificador público de números telefónicos y reportes comunitarios de spam.', 'Teléfonos', 'https://www.truecaller.com/', 'Número telefónico', 'Freemium', 'Requiere cuenta para consultas; respetar términos de uso y confidencialidad de los datos consultados.'),
    ('Sync.me', 'Buscador de identidad asociada a números telefónicos basado en directorios públicos.', 'Teléfonos', 'https://sync.me/', 'Número telefónico', 'Freemium', 'Evitar la extracción masiva de registros; uso estrictamente limitado a validación puntual.'),
    ('Free Carrier Lookup', 'Identificador de operador telefónico (carrier) y tipo de línea (móvil o fija).', 'Teléfonos', 'https://freecarrierlookup.com/', 'Número telefónico', 'Freemium', 'Información técnica de enrutamiento; no vulnera privacidad si se usa bajo protocolos institucionales.'),
    ('crt.sh', 'Buscador de registros en logs públicos de Transparencia de Certificados (Certificate Transparency).', 'Dominios', 'https://crt.sh/', 'Dominio', 'Gratuita', 'Información pública emitida por autoridades certificadoras; uso pasivo sin interacción con el servidor objetivo.'),
    ('Whois.com', 'Consulta pública de registros WHOIS sobre titularidad, fechas y servidores DNS de dominios.', 'Dominios', 'https://www.whois.com/whois/', 'Dominio / IP', 'Gratuita', 'Respetar restricciones de consulta automatizada de los registradores y la privacidad de titulares.'),
    ('SecurityTrails', 'Plataforma de inteligencia histórica de DNS, subdominios y registros asociados a dominios.', 'Dominios', 'https://securitytrails.com/', 'Dominio / IP', 'Freemium', 'Reconocimiento pasivo autorizado; prohibido utilizar los hallazgos para intrusión sin orden legal.'),
    ('DNSdumpster', 'Herramienta gratuita de reconocimiento de dominios que mapea registros DNS y subdominios.', 'Dominios', 'https://dnsdumpster.com/', 'Dominio', 'Gratuita', 'Uso exclusivamente pasivo para mapeo de superficie de ataque externa.'),
    ('BuiltWith', 'Analizador de tecnologías web, frameworks, servidores y analíticas empleadas por un sitio.', 'Dominios', 'https://builtwith.com/', 'Dominio / URL', 'Freemium', 'Consulta no intrusiva de huella tecnológica pública; no emplear para explotación de vulnerabilidades.'),
    ('ViewDNS.info', 'Conjunto de herramientas web para consultas inversas de DNS, historial de IP y propagación.', 'Dominios', 'https://viewdns.info/', 'Dominio / IP', 'Freemium', 'Respetar límites de peticiones por hora; análisis pasivo de infraestructura.'),
    ('Shodan', 'Motor de búsqueda para dispositivos, servidores y servicios conectados a Internet.', 'IP', 'https://www.shodan.io/', 'Dirección IP / Dominio / Puerto', 'Freemium', 'Consulta pasiva de banners indexados; prohibido intentar acceder a dispositivos expuestos sin autorización.'),
    ('Censys', 'Plataforma de búsqueda y análisis de hosts, certificados y superficie de ataque en Internet.', 'IP', 'https://search.censys.io/', 'Dirección IP / Dominio / Certificado', 'Freemium', 'Uso orientado a ciberseguridad defensiva e investigación; respetar términos de licencia.'),
    ('AbuseIPDB', 'Base de datos colaborativa de reportes de actividad maliciosa y reputación de direcciones IP.', 'IP', 'https://www.abuseipdb.com/', 'Dirección IP', 'Freemium', 'Información de inteligencia de amenazas; validar contexto antes de atribuir responsabilidad.'),
    ('GreyNoise', 'Analizador que distingue escaneos masivos de Internet (ruido) frente a tráfico dirigido.', 'IP', 'https://viz.greynoise.io/', 'Dirección IP', 'Freemium', 'Ayuda a reducir falsos positivos en investigaciones de incidentes informáticos.'),
    ('BGPView', 'Explorador de sistemas autónomos (ASN), prefijos IP y enrutamiento BGP global.', 'IP', 'https://bgpview.io/', 'Dirección IP / ASN', 'Gratuita', 'Datos públicos de asignación de redes; uso técnico y de atribución de infraestructura.'),
    ('Social Searcher', 'Motor de búsqueda en tiempo real de menciones y publicaciones públicas en redes sociales.', 'Redes sociales', 'https://www.social-searcher.com/', 'Palabra clave / Usuario / Hashtag', 'Freemium', 'Analiza únicamente contenido configurado como público por los usuarios.'),
    ('TweetDeck / X Pro', 'Panel de monitoreo en tiempo real de búsquedas avanzadas, listas y tendencias en X.', 'Redes sociales', 'https://pro.x.com/', 'Palabra clave / Usuario', 'De pago', 'Requiere suscripción y cumplimiento de las reglas de desarrolladores y privacidad de X.'),
    ('Instaloader', 'Herramienta para descargar publicaciones y metadatos públicos de perfiles de Instagram.', 'Redes sociales', 'https://instaloader.github.io/', 'Nombre de usuario / Hashtag', 'Gratuita', 'Respetar términos de uso de Meta; evitar cuentas privadas o recolección masiva no justificada.'),
    ('Telegram Web / TGStat', 'Analizador de estadísticas, canales públicos y menciones dentro del ecosistema de Telegram.', 'Redes sociales', 'https://tgstat.com/', 'Nombre de canal / Palabra clave', 'Freemium', 'Monitoreo limitado a canales y grupos públicos indexados.'),
    ('Snap Map', 'Mapa público interactivo de historias compartidas geográficamente en Snapchat.', 'Redes sociales', 'https://map.snapchat.com/', 'Ubicación geográfica', 'Gratuita', 'Solo muestra contenido compartido voluntariamente de forma pública en el mapa.'),
    ('TinEye', 'Motor de búsqueda inversa de imágenes para rastrear origen, modificaciones y apariciones en la web.', 'Imágenes', 'https://tineye.com/', 'Archivo de imagen / URL', 'Freemium', 'No subir imágenes sensibles o confidenciales sin autorización; verificar políticas de retención.'),
    ('Google Lens', 'Herramienta de búsqueda visual inversa y reconocimiento de objetos, lugares y texto en imágenes.', 'Imágenes', 'https://lens.google.com/', 'Archivo de imagen / URL', 'Gratuita', 'Evitar cargar evidencia que contenga datos personales sensibles sin anonimizar.'),
    ('ExifTool', 'Utilidad de línea de comandos para leer, escribir y analizar metadatos EXIF/XMP en archivos.', 'Imágenes', 'https://exiftool.org/', 'Archivo de imagen / Documento', 'Gratuita', 'Ejecución 100% local; preserva la confidencialidad de la evidencia digital analizada.'),
    ('Forensically', 'Suite web gratuita para análisis forense de imágenes (detección de clones, nivel de error ELA).', 'Imágenes', 'https://29a.ch/photo-forensics/', 'Archivo de imagen', 'Gratuita', 'Procesamiento en el navegador del cliente; útil para detectar manipulación visual preliminar.'),
    ('Yandex Images', 'Buscador de imágenes con alta precisión en reconocimiento facial y geolocalización visual.', 'Imágenes', 'https://yandex.com/images/', 'Archivo de imagen / URL', 'Gratuita', 'Manejar con extrema cautela el uso de reconocimiento facial conforme a la LFPDPPP.'),
    ('Wayback Machine', 'Archivo histórico de páginas web y documentos capturados a lo largo del tiempo.', 'Documentos', 'https://web.archive.org/', 'URL / Dominio', 'Gratuita', 'Permite consultar versiones históricas públicas; útil para preservar evidencia volátil.'),
    ('Google Dorks (GHDB)', 'Base de datos de operadores avanzados de búsqueda para localizar documentos indexados.', 'Documentos', 'https://www.exploit-db.com/google-hacking-database', 'Consulta / Dominio / Tipo de archivo', 'Gratuita', 'Consultar únicamente archivos indexados públicamente; prohibido descargar información restringida.'),
    ('Metagoofil', 'Herramienta para extraer metadatos de documentos públicos (PDF, DOCX, XLSX) de un dominio.', 'Documentos', 'https://github.com/opsdisk/metagoofil', 'Dominio / Tipo de archivo', 'Gratuita', 'Uso exclusivo en auditorías autorizadas para identificar fuga de metadatos internos.'),
    ('VirusTotal', 'Analizador de archivos, URLs, dominios e IPs mediante múltiples motores antivirus y sandboxes.', 'Documentos', 'https://www.virustotal.com/', 'Archivo / Hash / URL / IP', 'Freemium', 'Los archivos subidos se comparten con la comunidad de seguridad; nunca subir documentos confidenciales.'),
    ('FOCA', 'Herramienta para descubrir metadatos e información oculta en documentos publicados en sitios web.', 'Documentos', 'https://github.com/ElevenPaths/FOCA', 'Dominio / Documentos', 'Gratuita', 'Emplear únicamente sobre objetivos autorizados dentro de investigaciones formales.')
ON CONFLICT (nombre) DO NOTHING;

INSERT INTO materiales_referencia
    (titulo, tipo_material, descripcion, url_o_ruta, categoria_relacionada, id_usuario_creador)
SELECT v.titulo, v.tipo_material, v.descripcion, v.url_o_ruta, v.categoria_relacionada, u.id_usuario
FROM (
    VALUES
        ('Guía de uso ético y legal de herramientas OSINT', 'GUIA', 'Lineamientos para usar fuentes abiertas con autorización formal, minimización de datos y respeto a la privacidad. Material de ejemplo.', 'docs/guias/guia_uso_etico_osint.pdf', 'Personas'),
        ('Metodología básica de investigación en fuentes abiertas', 'METODOLOGIA', 'Ciclo de investigación: planeación, recolección, verificación, análisis y reporte. Material de ejemplo.', 'docs/metodologias/metodologia_osint_basica.pdf', NULL),
        ('Plantilla de registro de evidencias digitales', 'DOCUMENTO', 'Formato para documentar origen, fecha de captura y huella de cada evidencia. Material de ejemplo.', 'docs/plantillas/registro_evidencias.docx', 'Documentos'),
        ('OSINT Framework', 'ENLACE', 'Directorio en línea de herramientas y recursos OSINT organizados por tipo de dato.', 'https://osintframework.com/', NULL)
) AS v (titulo, tipo_material, descripcion, url_o_ruta, categoria_relacionada)
CROSS JOIN (SELECT id_usuario FROM usuarios ORDER BY id_usuario LIMIT 1) AS u
WHERE NOT EXISTS (
    SELECT 1 FROM materiales_referencia m WHERE m.titulo = v.titulo
);
-- Seed de prueba - Equipo 4 (Capturista y Evidencias)

-- 1. Evidencias vinculadas a los 5 casos existentes
INSERT INTO evidencias (
    id_caso, id_tipo_entidad, valor_principal, atributos,
    fuente, herramienta, fecha_obtencion, id_capturista, notas
)
SELECT
    c.id_caso,
    t.id_tipo_entidad,
    v.valor_principal,
    v.atributos::jsonb,
    v.fuente,
    v.herramienta,
    NOW() - (v.dias_atras || ' days')::interval,
    v.id_capturista,
    v.notas
FROM (
    VALUES
        ('UDINT-2026-0001', 'DOMINIO', 'portal-verificacion-institucional.com.mx', '{"dominio":"portal-verificacion-institucional.com.mx","registrante":"Privado / WhoisGuard","servidores_dns":"ns1.hosting-offshore.net"}', 'Registro WHOIS público', 'Whois.com', 4, 2, 'Dominio clonado utilizado en campaña de SMS fraudulento.'),
        ('UDINT-2026-0001', 'IP', '185.220.101.45', '{"direccion_ip":"185.220.101.45","asn":"AS205100","pais":"DE","proveedor":"F3 Netze e.V."}', 'Resolución DNS A y escaneo pasivo', 'Shodan', 4, 2, 'Servidor que aloja la página de captura de credenciales.'),
        ('UDINT-2026-0001', 'DOCUMENTO', 'Reporte de certificados TLS portal-verificacion-institucional', '{"titulo":"Reporte certificados TLS","tipo_documento":"PDF","descripcion":"Historial de emisión Let''s Encrypt"}', 'Certificate Transparency Logs', 'crt.sh', 3, 2, 'Evidencia documental con captura de transparencia de certificados.'),
        ('UDINT-2026-0002', 'PERFIL_RED_SOCIAL', 'https://instagram.com/financiera_centro_creditos', '{"url_perfil":"https://instagram.com/financiera_centro_creditos","red_social":"Instagram","usuario":"financiera_centro_creditos","seguidores":1420}', 'Perfil público en Instagram', 'Instaloader', 3, 3, 'Cuenta apócrifa que ofrece préstamos inmediatos usando logotipo oficial.'),
        ('UDINT-2026-0002', 'TELEFONO', '+524448129901', '{"numero":"+524448129901","pais":"México","compania":"Telcel","tipo_linea":"MOVIL"}', 'Enlace WhatsApp Business en biografía', 'PhoneInfoga', 2, 3, 'Línea utilizada para solicitar depósitos de apertura.'),
        ('UDINT-2026-0003', 'CORREO', 'admin_leak_slp@proton.me', '{"correo":"admin_leak_slp@proton.me","proveedor":"ProtonMail","verificado":true}', 'Publicación en foro clandestino', 'Have I Been Pwned', 5, 3, 'Contacto publicado por el actor que ofrece la base de datos filtrada.'),
        ('UDINT-2026-0004', 'DOMINIO', 'remates-computo-bajio.store', '{"dominio":"remates-computo-bajio.store","registrante":"Namecheap Inc.","servidores_dns":"dns1.registrar-servers.com"}', 'Sitio web denunciado por compradores', 'BuiltWith', 2, 2, 'Tienda falsa construida con plantilla de comercio electrónico y pasarela SPEI falsa.'),
        ('UDINT-2026-0005', 'IMAGEN', 'Captura nota de rescate LockBit README_RESTORE.png', '{"titulo":"Nota de rescate LockBit","origen_url":"file://servidor-archivos/README_RESTORE.png","descripcion":"Captura del mensaje dejado en el directorio raíz"}', 'Servidor de archivos interno', 'ExifTool', 6, 2, 'Metadatos EXIF preservados antes de la restauración del respaldo.')
) AS v(numero_caso, clave_tipo, valor_principal, atributos, fuente, herramienta, dias_atras, id_capturista, notas)
JOIN casos c ON c.numero_caso = v.numero_caso
JOIN cap_tipos_entidad t ON t.clave = v.clave_tipo
WHERE NOT EXISTS (
    SELECT 1 FROM evidencias e
    WHERE e.id_caso = c.id_caso AND e.valor_principal = v.valor_principal
);

-- 2. Cadena de custodia inicial (ALTA) para cada evidencia
INSERT INTO cap_cadena_custodia (
    id_evidencia, accion, version, datos_nuevos, motivo, id_usuario, ip_origen
)
SELECT
    e.id_evidencia,
    'ALTA',
    1,
    jsonb_build_object('valor_principal', e.valor_principal, 'herramienta', e.herramienta),
    'Registro inicial de evidencia en carpeta de investigación',
    e.id_capturista,
    '192.168.1.25'::inet
FROM evidencias e
WHERE NOT EXISTS (
    SELECT 1 FROM cap_cadena_custodia cc
    WHERE cc.id_evidencia = e.id_evidencia AND cc.accion = 'ALTA'
);

-- 3. Archivos adjuntos de ejemplo con SHA-256 válido (64 caracteres hex)
INSERT INTO cap_archivos_evidencia (
    id_evidencia, nombre_original, clave_almacenamiento, tipo_mime, tamano_bytes, hash_sha256, id_usuario_carga
)
SELECT
    e.id_evidencia,
    'certificados_tls_crtsh.pdf',
    'casos/1/evidencias/certificados_tls_crtsh.pdf',
    'application/pdf',
    248320,
    'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
    2
FROM evidencias e
WHERE e.valor_principal = 'Reporte de certificados TLS portal-verificacion-institucional'
ON CONFLICT (clave_almacenamiento) DO NOTHING;

INSERT INTO cap_archivos_evidencia (
    id_evidencia, nombre_original, clave_almacenamiento, tipo_mime, tamano_bytes, hash_sha256, id_usuario_carga
)
SELECT
    e.id_evidencia,
    'nota_rescate_lockbit.png',
    'casos/6/evidencias/nota_rescate_lockbit.png',
    'image/png',
    512940,
    '9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08',
    2
FROM evidencias e
WHERE e.valor_principal = 'Captura nota de rescate LockBit README_RESTORE.png'
ON CONFLICT (clave_almacenamiento) DO NOTHING;

-- 4. Etiquetas y vinculación
INSERT INTO cap_etiquetas (nombre, color) VALUES
    ('Critica', 'red'),
    ('Infraestructura', 'cyan'),
    ('Verificada', 'green')
ON CONFLICT (nombre) DO NOTHING;

INSERT INTO cap_evidencias_etiquetas (id_evidencia, id_etiqueta, id_usuario)
SELECT e.id_evidencia, et.id_etiqueta, 2
FROM evidencias e
JOIN cap_etiquetas et ON et.nombre = 'Infraestructura'
WHERE e.valor_principal IN ('portal-verificacion-institucional.com.mx', '185.220.101.45')
ON CONFLICT DO NOTHING;

-- 5. Relación entre dominio fraudulento e IP en el Caso 1
INSERT INTO cap_relaciones_evidencia (
    id_evidencia_origen, id_evidencia_destino, tipo_relacion, descripcion, id_usuario
)
SELECT
    e1.id_evidencia,
    e2.id_evidencia,
    'RESUELVE_A',
    'El dominio apócrifo apunta mediante registro DNS A a esta dirección IP.',
    2
FROM evidencias e1
JOIN evidencias e2
  ON e1.id_caso = e2.id_caso
 AND e1.valor_principal = 'portal-verificacion-institucional.com.mx'
 AND e2.valor_principal = '185.220.101.45'
WHERE NOT EXISTS (
    SELECT 1 FROM cap_relaciones_evidencia r
    WHERE r.id_evidencia_origen = e1.id_evidencia
      AND r.id_evidencia_destino = e2.id_evidencia
      AND r.tipo_relacion = 'RESUELVE_A'
);


-- ============================================================================
-- Datos de prueba Auditoria y Canales (Equipo 8)
-- ============================================================================
INSERT INTO usuarios (id_usuario, usuario, nombre, correo, password_hash, id_rol)
SELECT 4, 'consultor1', 'Consultor Prueba', 'consultor1@upslp.edu.mx', 'scrypt$7a4f238897440b7be478ee308d4987c8$e72570a5ea53d97e2b1e58ee696a9ae959643db26f8ddf25d0d503a19bf2b258b6af99002604b59760ca70664742c0a46163de22abf53f9fe4d8b9f8920f5a09', r.id_rol
FROM roles r WHERE UPPER(r.nombre) = 'CONSULTOR'
ON CONFLICT (id_usuario) DO UPDATE
  SET id_rol = EXCLUDED.id_rol,
      password_hash = EXCLUDED.password_hash;

SELECT setval('usuarios_id_usuario_seq', (SELECT MAX(id_usuario) FROM usuarios));

INSERT INTO bitacora_accesos (id_usuario, usuario, evento, fecha)
SELECT v.id_usuario, v.usuario, v.evento, v.fecha
FROM (
  VALUES
    (1, 'admin', 'LOGIN_EXITOSO', NOW() - INTERVAL '3 hours'),
    (2, 'investigador1', 'LOGIN_EXITOSO', NOW() - INTERVAL '2 hours'),
    (3, 'capturista1', 'INTENTO_FALLIDO', NOW() - INTERVAL '1 hour'),
    (1, 'admin', 'CONSULTA_BITACORA', NOW() - INTERVAL '20 minutes')
) AS v(id_usuario, usuario, evento, fecha)
WHERE NOT EXISTS (
  SELECT 1 FROM bitacora_accesos WHERE usuario = 'admin' AND evento = 'CONSULTA_BITACORA'
);

INSERT INTO bitacora_auditoria (fecha_evento, id_usuario, modulo, accion, entidad, id_entidad, id_caso, detalle, ip_origen)
SELECT v.fecha_evento, v.id_usuario, v.modulo, v.accion, v.entidad, v.id_entidad, v.id_caso, v.detalle, v.ip_origen
FROM (
  VALUES
    (NOW() - INTERVAL '3 hours', 1, 'USUARIOS', 'ACTUALIZAR_ROL', 'usuarios', '2', NULL, '{"rol_anterior":"CAPTURISTA","rol_nuevo":"CONSULTOR"}'::jsonb, '127.0.0.1'::inet),
    (NOW() - INTERVAL '2 hours', 3, 'CAPTURISTA', 'CREAR_EVIDENCIA', 'evidencias', '101', 1, '{"tipo":"DOMINIO","valor":"portal-verificacion-institucional.com.mx"}'::jsonb, '127.0.0.1'::inet),
    (NOW() - INTERVAL '45 minutes', 1, 'HERRAMIENTAS', 'IMPORTACION_CSV_HERRAMIENTAS', 'herramientas_osint', 'batch-1', NULL, '{"insertadas":5,"omitidas":0}'::jsonb, '127.0.0.1'::inet)
) AS v(fecha_evento, id_usuario, modulo, accion, entidad, id_entidad, id_caso, detalle, ip_origen)
WHERE NOT EXISTS (
  SELECT 1 FROM bitacora_auditoria WHERE modulo = 'HERRAMIENTAS' AND accion = 'IMPORTACION_CSV_HERRAMIENTAS' AND id_entidad = 'batch-1'
);

INSERT INTO ia_mensajes (id_usuario, id_caso, canal, pregunta, respuesta, citas, sin_informacion, fecha_registro)
SELECT v.id_usuario, v.id_caso, v.canal, v.pregunta, v.respuesta, v.citas, v.sin_informacion, v.fecha_registro
FROM (
  VALUES
    (2, 1, 'TELEGRAM', '¿Qué dominios sospechosos están ligados al caso UDINT-2026-0001?', 'Se identificó el dominio portal-verificacion-institucional.com.mx asociado a la campaña de phishing.', '[{"fuente":"evidencias","id_caso":1}]'::jsonb, FALSE, NOW() - INTERVAL '2 hours'),
    (2, 2, 'TELEGRAM', '¿Cuál es el estatus actual de la investigación de Financiera del Centro?', 'El caso UDINT-2026-0002 se encuentra en estatus ABIERTO con prioridad ALTA.', '[{"fuente":"casos","id_caso":2}]'::jsonb, FALSE, NOW() - INTERVAL '1 hour'),
    (3, 3, 'TELEGRAM', '¿Hay registros bancarios internacionales vinculados al caso UDINT-2026-0003?', 'No se cuenta con información suficiente en el expediente para confirmar cuentas bancarias internacionales.', '[]'::jsonb, TRUE, NOW() - INTERVAL '30 minutes')
) AS v(id_usuario, id_caso, canal, pregunta, respuesta, citas, sin_informacion, fecha_registro)
WHERE NOT EXISTS (
  SELECT 1 FROM ia_mensajes WHERE canal = 'TELEGRAM' AND pregunta LIKE '¿Qué dominios sospechosos%'
);
