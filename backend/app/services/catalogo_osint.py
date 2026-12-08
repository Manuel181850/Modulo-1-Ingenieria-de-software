import csv
import io
from pathlib import Path
from typing import Optional
from pydantic import ValidationError
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.models import HerramientaOsint
from app.schemas_herramientas import HerramientaCreate

MAPA_ENTIDADES_CATEGORIA: dict[str, list[str]] = {
    "persona": ["Personas", "Redes sociales"],
    "usuario": ["Personas", "Redes sociales"],
    "username": ["Personas", "Redes sociales"],
    "correo": ["Correos", "Personas"],
    "email": ["Correos", "Personas"],
    "telefono": ["Teléfonos", "Personas"],
    "dominio": ["Dominios", "IP"],
    "domain": ["Dominios", "IP"],
    "ip": ["IP", "Dominios"],
    "red_social": ["Redes sociales", "Personas"],
    "imagen": ["Imágenes", "Documentos"],
    "documento": ["Documentos", "Imágenes"],
    "archivo": ["Documentos", "Imágenes"],
}


def obtener_ruta_csv_defecto() -> Path:
    return Path(__file__).resolve().parents[3] / "catalogo_herramientas_osint_eq06.csv"


COLUMNAS_CSV = (
    "nombre",
    "descripcion",
    "categoria",
    "url",
    "tipo_dato_entrada",
    "modelo_costo",
    "notas_uso_etico_legal",
)


def decodificar_csv(datos: bytes) -> str:
    """Decodifica el CSV: UTF-8 y, si falla, Windows-1252 (Excel en español)."""
    for codificacion in ("utf-8-sig", "cp1252"):
        try:
            return datos.decode(codificacion)
        except UnicodeDecodeError:
            continue
    return datos.decode("latin-1")


def importar_csv_herramientas(
    db: Session,
    contenido_csv: str,
    actualizar_existentes: bool = False,
) -> dict[str, int]:
    texto_limpio = contenido_csv.lstrip("\ufeff")
    if not texto_limpio.strip():
        raise ValueError("El archivo CSV está vacío")

    encabezado = texto_limpio.splitlines()[0]
    delimitador = ";" if encabezado.count(";") > encabezado.count(",") else ","
    reader = csv.DictReader(io.StringIO(texto_limpio), delimiter=delimitador)
    if reader.fieldnames:
        reader.fieldnames = [
            campo.lstrip("\ufeff").strip().lower()
            for campo in reader.fieldnames
            if campo
        ]
    faltantes = [c for c in COLUMNAS_CSV if c not in (reader.fieldnames or [])]
    if faltantes:
        raise ValueError(f"Faltan columnas en el CSV: {', '.join(faltantes)}")

    insertadas = 0
    actualizadas = 0
    omitidas = 0

    vistos: set[str] = set()

    for numero, fila in enumerate(reader, start=2):
        if not fila or not any((v or "").strip() for v in fila.values() if v):
            continue

        limpia = {
            "nombre": (fila.get("nombre") or "").strip(),
            "descripcion": (fila.get("descripcion") or "").strip(),
            "categoria": (fila.get("categoria") or "").strip(),
            "url": (fila.get("url") or "").strip(),
            "tipo_dato_entrada": (fila.get("tipo_dato_entrada") or "").strip(),
            "modelo_costo": (fila.get("modelo_costo") or "").strip(),
            "notas_uso_etico_legal": (fila.get("notas_uso_etico_legal") or "").strip(),
        }
        try:
            validador = HerramientaCreate(**limpia)
        except ValidationError as exc:
            detalle = "; ".join(
                f"{'.'.join(str(x) for x in e['loc'])}: {e['msg']}"
                for e in exc.errors()
            )
            raise ValueError(
                f"Fila {numero} ({limpia['nombre'] or 'sin nombre'}): {detalle}"
            ) from exc

        clave = validador.nombre.lower()
        if clave in vistos: 
            omitidas += 1
            continue
        vistos.add(clave)

        existente = (
            db.query(HerramientaOsint)
            .filter(func.lower(HerramientaOsint.nombre) == clave)
            .first()
        )
        if existente is None:
            nueva = HerramientaOsint(
                nombre=validador.nombre,
                descripcion=validador.descripcion,
                categoria=validador.categoria,
                url=validador.url,
                tipo_dato_entrada=validador.tipo_dato_entrada,
                modelo_costo=validador.modelo_costo,
                notas_uso_etico_legal=validador.notas_uso_etico_legal,
                activa=True,
            )
            db.add(nueva)
            insertadas += 1
        elif actualizar_existentes:
            existente.descripcion = validador.descripcion
            existente.categoria = validador.categoria
            existente.url = validador.url
            existente.tipo_dato_entrada = validador.tipo_dato_entrada
            existente.modelo_costo = validador.modelo_costo
            existente.notas_uso_etico_legal = validador.notas_uso_etico_legal
            existente.activa = True
            actualizadas += 1
        else:
            omitidas += 1

    db.flush()
    return {
        "insertadas": insertadas,
        "actualizadas": actualizadas,
        "omitidas": omitidas,
    }


def cargar_catalogo_inicial_si_vacio(
    db: Session, ruta_csv: Optional[Path] = None
) -> dict[str, int]:
    vacio = {"insertadas": 0, "actualizadas": 0, "omitidas": 0}

    if db.query(HerramientaOsint).count() > 0:
        return vacio

    objetivo = ruta_csv or obtener_ruta_csv_defecto()
    if not objetivo.exists():
        return vacio

    try:
        # Con varios procesos/workers, el bloqueo asesor serializa la siembra.
        if db.bind is not None and db.bind.dialect.name == "postgresql":
            db.execute(text("SELECT pg_advisory_xact_lock(60601)"))
            if db.query(HerramientaOsint).count() > 0:  # otro proceso ya sembró
                db.rollback()
                return vacio

        contenido = objetivo.read_text(encoding="utf-8-sig")
        resumen = importar_csv_herramientas(db, contenido, actualizar_existentes=False)
        db.commit()  # sin esto, get_db() hace rollback al cerrar la sesión
        return resumen
    except Exception:
        db.rollback()
        raise


def recomendar_por_entidad(
    db: Session, tipo_entidad: str
) -> tuple[list[str], list[HerramientaOsint]]:
    clave = tipo_entidad.strip().lower().replace(" ", "_")
    categorias = MAPA_ENTIDADES_CATEGORIA.get(clave)

    query = db.query(HerramientaOsint).filter(HerramientaOsint.activa.is_(True))
    if categorias:
        candidatas = query.filter(HerramientaOsint.categoria.in_(categorias)).all()
        orden_cat = {cat: idx for idx, cat in enumerate(categorias)}
        candidatas.sort(key=lambda h: (orden_cat.get(h.categoria, 99), h.nombre.lower()))
        return categorias, candidatas

    patron = f"%{tipo_entidad.strip()}%"
    candidatas = (
        query.filter(
            HerramientaOsint.categoria.ilike(patron)
            | HerramientaOsint.tipo_dato_entrada.ilike(patron)
        )
        .order_by(HerramientaOsint.nombre.asc())
        .all()
    )
    categorias_detectadas = sorted({h.categoria for h in candidatas})
    return categorias_detectadas, candidatas