# app/services/exportacion_capturista.py
import hashlib
from datetime import datetime, timezone
from typing import Any


def construir_markdown_captura(captura: dict[str, Any]) -> str:
    """Convierte una captura en Markdown compatible con notas y enlaces de Obsidian."""
    # Los defaults permiten exportar capturas parciales o generadas desde el formulario.
    datos = captura.get("datos_json") or {}
    vinculos = captura.get("vinculos_json") or []
    evidencias = captura.get("evidencias_json") or []

    # El bloque YAML inicial conserva metadatos útiles para indexar la nota.
    lineas = [
        "---",
        f'tipo_entidad: "{captura.get("tipo_entidad", "entidad")}"',
        f'id_caso: {captura.get("id_caso", 1)}',
        f'numero_caso: "{datos.get("numero_caso", "UDINT-2026-0001")}"',
        f'estado: "{captura.get("estado", "borrador")}"',
        f'fecha_exportacion: "{datetime.now(timezone.utc).isoformat()}"',
        "---",
        "",
        f'# {captura.get("titulo", "Reporte de Captura OSINT")}',
        "",
        "## Campos capturados",
    ]

    # Omite campos vacíos y representa listas en una sola línea para facilitar su lectura.
    for clave, valor in datos.items():
        if valor in (None, "", []):
            continue
        texto = ", ".join(str(x) for x in valor) if isinstance(valor, list) else str(valor)
        lineas.append(f"- **{clave}:** {texto}")

    lineas.append("")
    lineas.append("## Vínculos Obsidian")
    # La sintaxis [[...]] crea enlaces internos al abrir el archivo dentro de Obsidian.
    if vinculos:
        for v in vinculos:
            lineas.append(f"- [[{v}]]")
    else:
        lineas.append("- Sin vínculos")

    lineas.append("")
    lineas.append("## Evidencias asociadas")
    # Las evidencias se referencian por ID; los archivos no se incrustan en la exportación.
    if evidencias:
        for ev in evidencias:
            lineas.append(f"- Evidencia #{ev}")
    else:
        lineas.append("- Sin evidencias")

    return "\n".join(lineas)


def construir_pdf_captura(titulo: str, contenido_md: str) -> tuple[bytes, str]:
    def _escapar(txt: str) -> str:
        # La fuente PDF base es Helvetica; se normaliza a ASCII y se escapan caracteres delimitadores.
        return (
            txt.encode("ascii", "ignore")
            .decode("ascii")
            .replace("\\", "\\\\")
            .replace("(", "\\(")
            .replace(")", "\\)")
        )

    # Implementación PDF mínima de una página, sin dependencias externas.
    lineas_pdf = [f"BT /F1 14 Tf 40 750 Td ({_escapar(titulo)}) Tj ET"]
    y = 725
    # Limita el contenido para que quepa en la página; esta exportación no pagina informes largos.
    for linea in contenido_md.splitlines()[:45]:
        if y < 50:
            break
        lineas_pdf.append(f"BT /F1 9 Tf 40 {y} Td ({_escapar(linea)[:95]}) Tj ET")
        y -= 14

    stream = "\n".join(lineas_pdf)
    # Objetos PDF básicos: catálogo, páginas, página, contenido y fuente.
    objetos = [
        "1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj",
        "2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj",
        "3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj",
        f"4 0 obj << /Length {len(stream)} >> stream\n{stream}\nendstream endobj",
        "5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj",
    ]

    pdf = "%PDF-1.4\n"
    offsets = [0]
    # Guarda la posición de cada objeto para construir la tabla xref al final.
    for obj in objetos:
        offsets.append(len(pdf))
        pdf += f"{obj}\n"

    xref_pos = len(pdf)
    pdf += f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n"
    # Los datos ya son ASCII, así que las posiciones en caracteres coinciden con las posiciones en bytes.
    for i in range(1, len(objetos) + 1):
        pdf += f"{offsets[i]:010d} 00000 n \n"

    pdf += f"trailer << /Size {len(objetos) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF"
    pdf_bytes = pdf.encode("latin-1")
    # Se devuelve el hash junto al binario para dejar trazabilidad en la tabla de exportaciones.
    digest = hashlib.sha256(pdf_bytes).hexdigest()
    return pdf_bytes, digest