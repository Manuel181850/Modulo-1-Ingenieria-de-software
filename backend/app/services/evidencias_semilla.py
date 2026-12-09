"""Datos de demostración FICTICIOS para el Módulo Capturista.

Uso:
    python -m app.services.evidencias_semilla            # usa DATABASE_URL del .env
    DATABASE_URL=sqlite:///./demo_eq04.db python -m app.services.evidencias_semilla

* En SQLite crea todas las tablas (incluidas las de otros equipos, en su
  versión mínima) y el catálogo de tipos de entidad.
* En PostgreSQL supone que ya se corrieron las migraciones comunes y la del
  Equipo 4; solo agrega usuarios, casos y asignaciones de prueba si faltan.

Toda la evidencia se registra a través de la API para que tenga cadena de
custodia y bitácora, igual que en el uso real. Los datos son inventados:
dominios .example y direcciones IP de documentación (RFC 5737).
"""

import io
import os
import struct
import zlib
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from sqlalchemy import text

from app.services.evidencias_catalogo import tipos_de_migracion
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import AsignacionCaso, Caso
from app.models_evidencias import TipoEntidad

CAPTURISTA = {"X-Dev-User-Id": "2", "X-Dev-Rol": "CAPTURISTA"}

CASOS = [
    (
        "UDINT-2026-0001",
        "Fraude por venta de boletos falsos en redes sociales",
        "Fraude Informático",
        "ALTA",
        "EN INVESTIGACION",
    ),
    (
        "UDINT-2026-0002",
        "Suplantación de identidad de una tienda en línea",
        "Suplantación de Identidad",
        "MEDIA",
        "ABIERTO",
    ),
    (
        "UDINT-2026-0003",
        "Extorsión telefónica a comercio local",
        "Extorsión",
        "CRITICA",
        "EN PAUSA",
    ),
    (
        "UDINT-2026-0004",
        "Phishing a cuentas institucionales",
        "Phishing",
        "ALTA",
        "CERRADO",
    ),
    (
        "UDINT-2026-0005",
        "Venta de datos personales en foro",
        "Robo de Datos",
        "BAJA",
        "ABIERTO",
    ),
]


def png_demo(ancho: int = 240, alto: int = 140) -> bytes:
    """Genera una imagen PNG simple (captura de pantalla simulada)."""
    filas = bytearray()
    for y in range(alto):
        filas.append(0)  # filtro "None" de cada renglón
        for x in range(ancho):
            en_tarjeta = 20 <= x < ancho - 20 and 20 <= y < alto - 20
            if en_tarjeta and 30 <= y < 42:
                filas += bytes((8, 145, 178))  # barra cian (título)
            elif en_tarjeta:
                filas += bytes((30, 41, 59))
            else:
                filas += bytes((2, 6, 23))

    def bloque(tipo: bytes, datos: bytes) -> bytes:
        return (
            struct.pack(">I", len(datos))
            + tipo
            + datos
            + struct.pack(">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF)
        )

    cabecera = struct.pack(">IIBBBBB", ancho, alto, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + bloque(b"IHDR", cabecera)
        + bloque(b"IDAT", zlib.compress(bytes(filas)))
        + bloque(b"IEND", b"")
    )


# Usuarios ficticios con los roles generales del Eq. 2 (INVESTIGADOR es un rol
# dentro del caso, no un rol general). Sin contraseña: solo sirven con JWT de prueba.
USUARIOS = [
    (2, "capturista_demo", "Capturista Ficticio Uno", "CAPTURISTA"),
    (3, "capturista_demo2", "Capturista Ficticio Dos", "CAPTURISTA"),
    (4, "investigador_demo", "Investigador Ficticio", "CAPTURISTA"),
    (5, "consultor_demo", "Consultor Ficticio", "CONSULTOR"),
]


def _usuarios_postgres(db) -> None:
    for id_usuario, usuario, nombre, rol in USUARIOS:
        db.execute(
            text("""
                INSERT INTO usuarios (id_usuario, usuario, nombre, correo,
                                      password_hash, id_rol, activo)
                SELECT :id, :usuario, :nombre, :correo, 'SIN_ACCESO_SEMILLA_EQ04',
                       r.id_rol, TRUE
                FROM roles r WHERE r.nombre = :rol
                ON CONFLICT DO NOTHING
                """),
            {
                "id": id_usuario,
                "usuario": usuario,
                "nombre": nombre,
                "correo": f"{usuario}@ejemplo.invalid",
                "rol": rol,
            },
        )
    db.execute(
        text(
            "SELECT setval(pg_get_serial_sequence('usuarios', 'id_usuario'), "
            "(SELECT MAX(id_usuario) FROM usuarios))"
        )
    )


def preparar_base() -> None:
    es_sqlite = engine.url.get_backend_name() == "sqlite"
    if es_sqlite:
        Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        if es_sqlite and not db.query(TipoEntidad).first():
            for tipo in tipos_de_migracion():
                db.add(TipoEntidad(**tipo, activo=True))
        if not es_sqlite:  # en SQLite los ids de usuario no tienen FK
            _usuarios_postgres(db)
        db.flush()
        for numero, titulo, categoria, prioridad, estatus in CASOS:
            if db.query(Caso).filter(Caso.numero_caso == numero).first():
                continue
            caso = Caso(
                numero_caso=numero,
                titulo=titulo,
                categoria_delito=categoria,
                descripcion=f"Caso ficticio de práctica: {titulo.lower()}.",
                prioridad=prioridad,
                estatus=estatus,
                id_usuario_creador=1,
            )
            db.add(caso)
            db.flush()
            if numero != "UDINT-2026-0005":
                db.add(
                    AsignacionCaso(
                        id_caso=caso.id_caso,
                        id_usuario=2,
                        rol_en_caso="CAPTURISTA",
                        id_usuario_asigno=1,
                        activo=True,
                    )
                )
            db.add(
                AsignacionCaso(
                    id_caso=caso.id_caso,
                    id_usuario=4,
                    rol_en_caso="INVESTIGADOR",
                    id_usuario_asigno=1,
                    activo=True,
                )
            )
        db.commit()


def _caso(db, numero: str) -> int:
    return db.query(Caso).filter(Caso.numero_caso == numero).one().id_caso


def capturar_evidencia(cliente: TestClient) -> None:
    with SessionLocal() as db:
        id_caso = _caso(db, "UDINT-2026-0001")
        id_caso_2 = _caso(db, "UDINT-2026-0002")
    hace = lambda horas: (  # noqa: E731
        datetime.now(timezone.utc) - timedelta(hours=horas)
    ).isoformat()

    existentes = cliente.get(
        f"/api/v1/capturista/casos/{id_caso}/evidencias", headers=CAPTURISTA
    ).json()["data"]["total"]
    if existentes:
        print("La evidencia de demostración ya existe; no se duplica.")
        return

    def alta(caso, clave, atributos, fuente, herramienta, horas, notas=None):
        r = cliente.post(
            f"/api/v1/capturista/casos/{caso}/evidencias",
            headers=CAPTURISTA,
            json={
                "clave_tipo": clave,
                "atributos": atributos,
                "fuente": fuente,
                "herramienta": herramienta,
                "fecha_obtencion": hace(horas),
                "notas": notas,
            },
        )
        r.raise_for_status()
        return r.json()["data"]["id_evidencia"]

    persona = alta(
        id_caso,
        "PERSONA",
        {
            "nombre_completo": "Ricardo Ficticio Gómez",
            "alias": "Richie Boletos",
            "nacionalidad": "Mexicana",
            "ocupacion": "Revendedor (presunto)",
        },
        "Denuncia ciudadana DEN-2026-114 (ficticia)",
        "Entrevista",
        70,
        "Persona señalada por tres víctimas como vendedor.",
    )
    alias = alta(
        id_caso,
        "ALIAS",
        {"usuario": "boletos_mx_oficial", "plataforma": "Instagram"},
        "Capturas aportadas por la víctima",
        "Sherlock",
        60,
    )
    perfil = alta(
        id_caso,
        "PERFIL_RED_SOCIAL",
        {
            "url_perfil": "https://social.example/boletos_mx_oficial",
            "red_social": "Instagram",
            "usuario": "boletos_mx_oficial",
            "seguidores": 1840,
        },
        "Búsqueda manual en red social",
        "Navegador (consulta pública)",
        58,
    )
    correo = alta(
        id_caso,
        "CORREO",
        {
            "correo": "Ventas@Boletos-Ficticios.example",
            "proveedor": "Propio",
            "verificado": True,
        },
        "Biografía del perfil boletos_mx_oficial",
        "Holehe",
        50,
    )
    dominio = alta(
        id_caso,
        "DOMINIO",
        {
            "dominio": "boletos-ficticios.example",
            "registrante": "Privado (proxy)",
            "fecha_registro": "2026-09-02",
            "servidores_dns": "ns1.dns.example",
        },
        "Consulta WHOIS",
        "whois / crt.sh",
        46,
    )
    ip = alta(
        id_caso,
        "IP",
        {
            "direccion_ip": "203.0.113.45",
            "asn": "AS64500",
            "pais": "Desconocido",
            "proveedor": "Hosting de ejemplo",
        },
        "Resolución DNS del dominio",
        "nslookup",
        45,
    )
    telefono = alta(
        id_caso,
        "TELEFONO",
        {"numero": "+52 444 000 1234", "pais": "México", "tipo_linea": "MOVIL"},
        "Publicación del perfil",
        "PhoneInfoga",
        40,
    )
    alta(
        id_caso,
        "UBICACION",
        {
            "descripcion": "Punto de entrega señalado por víctima",
            "direccion": "Plaza de ejemplo, San Luis Potosí",
            "latitud": 22.1565,
            "longitud": -100.9855,
        },
        "Declaración de víctima 2",
        "Google Maps",
        30,
    )
    imagen = alta(
        id_caso,
        "IMAGEN",
        {
            "titulo": "Captura de publicación de venta",
            "origen_url": "https://social.example/p/123",
        },
        "Captura de pantalla del perfil",
        "Herramienta de captura del navegador",
        20,
    )
    cliente.post(
        f"/api/v1/capturista/evidencias/{imagen}/archivos",
        headers=CAPTURISTA,
        files={
            "archivo": ("captura_publicacion.png", io.BytesIO(png_demo()), "image/png")
        },
    ).raise_for_status()
    alta(
        id_caso_2,
        "ORGANIZACION",
        {
            "nombre": "Tienda Demo S.A. (suplantada)",
            "sitio_web": "https://tienda-demo.example",
        },
        "Reporte de la empresa afectada",
        "Correo del denunciante",
        10,
    )

    for origen, destino, tipo in [
        (persona, alias, "USA_ALIAS"),
        (alias, perfil, "TIENE_PERFIL"),
        (perfil, correo, "USA_CORREO"),
        (correo, dominio, "PERTENECE_A"),
        (dominio, ip, "RESUELVE_A_IP"),
        (persona, telefono, "USA_TELEFONO"),
        (imagen, perfil, "APARECE_EN"),
    ]:
        cliente.post(
            f"/api/v1/capturista/evidencias/{origen}/relaciones",
            headers=CAPTURISTA,
            json={"id_evidencia_destino": destino, "tipo_relacion": tipo},
        ).raise_for_status()
    for evidencia, etiqueta, color in [
        (persona, "sospechoso", "rose"),
        (correo, "verificado", "emerald"),
        (dominio, "infraestructura", "violet"),
        (ip, "infraestructura", "violet"),
    ]:
        cliente.post(
            f"/api/v1/capturista/evidencias/{evidencia}/etiquetas",
            headers=CAPTURISTA,
            json={"nombre": etiqueta, "color": color},
        ).raise_for_status()
    cliente.put(
        f"/api/v1/capturista/evidencias/{telefono}",
        headers=CAPTURISTA,
        json={
            "atributos": {
                "numero": "+52 444 000 1234",
                "pais": "México",
                "tipo_linea": "MOVIL",
                "compania": "Operador de ejemplo",
            },
            "motivo": "Se identificó la compañía con PhoneInfoga",
        },
    ).raise_for_status()
    print("Evidencia de demostración registrada.")


def main() -> None:
    os.environ.setdefault("AUTH_MODO", "desarrollo")
    preparar_base()
    with TestClient(app) as cliente:
        capturar_evidencia(cliente)


if __name__ == "__main__":
    main()
