"""Compatibilidad de demostración E4/E5; no es la API original de E5."""
import json
from pathlib import Path

from sqlalchemy import text

SLUGS = {"persona", "cuenta", "correo", "telefono", "dominio_ip", "organizacion", "ubicacion"}


def validar_definicion(esquema, slug, tipo, version):
    """No sustituye una versión ausente con el archivo vigente."""
    return (
        isinstance(esquema, dict)
        and esquema.get("id") == slug
        and esquema.get("tipo_entidad") == tipo
        and type(esquema.get("version")) is int
        and esquema["version"] == version
        and isinstance(esquema.get("campos"), list)
        and bool(esquema["campos"])
        and all(isinstance(c, dict) and isinstance(c.get("nombre"), str)
                and c["nombre"].strip() for c in esquema["campos"])
    )


def inicializar(conn, directorio: Path, *, aplicar: bool = True):
    """Importa únicamente V1 vacías; el llamador controla la transacción."""
    definiciones = {}
    for ruta in sorted(directorio.glob("0[1-7]_*.json")):
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        slug = datos.get("id")
        if slug not in SLUGS or slug in definiciones:
            raise ValueError("Identificador de plantilla inesperado o duplicado")
        if not validar_definicion(datos, slug, slug, 1):
            raise ValueError(f"Definición V1 inválida: {slug}")
        definiciones[slug] = datos
    if set(definiciones) != SLUGS:
        raise ValueError("Se requieren las siete definiciones originales")

    filas = conn.execute(text("""
        SELECT p.slug, p.tipo_entidad, v.id_version, v.numero_version,
               v.esquema_json
        FROM plantilla p JOIN plantilla_version v
          ON v.id_plantilla = p.id_plantilla
        WHERE v.numero_version = 1
        ORDER BY p.slug
        FOR UPDATE OF v
    """)).mappings().all()
    if {f["slug"] for f in filas} != SLUGS or len(filas) != 7:
        raise ValueError("Las identidades V1 en PostgreSQL no coinciden")
    cambios = []
    for fila in filas:
        slug = fila["slug"]
        datos = definiciones[slug]
        if not validar_definicion(datos, slug, fila["tipo_entidad"], fila["numero_version"]):
            raise ValueError(f"Tipo o versión incompatible: {slug}")
        actual = fila["esquema_json"]
        if actual == datos:
            continue
        if actual != {}:
            raise ValueError(f"Se conserva la definición existente; conflicto: {slug}")
        if not aplicar:
            cambios.append(slug)
            continue
        resultado = conn.execute(text("""
            UPDATE plantilla_version SET esquema_json = CAST(:esquema AS jsonb)
            WHERE id_version = :id AND esquema_json = '{}'::jsonb
        """), {"esquema": json.dumps(datos, ensure_ascii=False), "id": fila["id_version"]})
        if resultado.rowcount != 1:
            raise RuntimeError(f"No se pudo inicializar: {slug}")
        cambios.append(slug)
    return cambios


def main():
    import argparse

    from app.database import engine
    from app.routers.capturista import PLANTILLAS_DIR

    parser = argparse.ArgumentParser(
        description="Inicialización controlada de plantillas E5 para E4"
    )
    parser.add_argument("--base-esperada", required=True)
    parser.add_argument("--aplicar", action="store_true")
    args = parser.parse_args()

    if (
        engine.url.get_backend_name() != "postgresql"
        or engine.url.host != "db"
        or engine.url.database != args.base_esperada
    ):
        raise RuntimeError("La conexión no coincide con el destino autorizado")

    with engine.begin() as conn:
        base_actual = conn.execute(
            text("SELECT current_database()")
        ).scalar_one()

        if base_actual != args.base_esperada:
            raise RuntimeError("Base de datos inesperada")

        cambios = inicializar(
            conn,
            PLANTILLAS_DIR,
            aplicar=args.aplicar,
        )

    print("Base de datos:", base_actual)
    print("Modo:", "APLICACION" if args.aplicar else "VERIFICACION")
    print("Definiciones pendientes o aplicadas:", len(cambios))
    print("Identificadores:", ", ".join(cambios) or "sin cambios")


if __name__ == "__main__":
    main()
