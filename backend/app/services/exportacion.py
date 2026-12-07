import io
from datetime import datetime
from fpdf import FPDF
from fpdf.enums import XPos, YPos
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy import Column, DateTime, Integer, JSON, String, func
from sqlalchemy.orm import Session

from app.database import Base


class HistorialReporteGenerado(Base):
    __tablename__ = "rep_historial_reportes_generados"

    id_reporte_generado = Column(Integer, primary_key=True, index=True)
    id_usuario_solicitante = Column(Integer, nullable=False)
    tipo_reporte = Column(String(50), nullable=False)
    formato_exportacion = Column(String(10), nullable=False)
    parametros_filtro = Column(JSON, nullable=True)
    fecha_generacion = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


def registrar_historial_reporte(
    db: Session,
    id_usuario_solicitante: int,
    tipo_reporte: str,
    formato_exportacion: str,
    parametros_filtro: dict,
) -> None:
    registro = HistorialReporteGenerado(
        id_usuario_solicitante=id_usuario_solicitante,
        tipo_reporte=tipo_reporte,
        formato_exportacion=formato_exportacion,
        parametros_filtro=parametros_filtro,
    )
    db.add(registro)
    db.commit()

def _formatear_filtros(filtros: dict | None) -> str:
    if not filtros:
        return "Filtros aplicados: Ninguno (Reporte general)"

    etiquetas = {
        "fecha_inicio": "Inicio",
        "fecha_fin": "Fin",
        "prioridad": "Prioridad",
        "estatus": "Estatus",
        "id_capturista": "Capturista",
        "id_usuario": "Usuario",
        "categoria": "Categoria",
    }
    activos = [
        f"{etiquetas[k]}={v}"
        for k, v in filtros.items()
        if k in etiquetas and v not in (None, "")
    ]
    return (
        f"Filtros aplicados: {' | '.join(activos)}"
        if activos
        else "Filtros aplicados: Ninguno (Reporte general)"
    )


def _generar_pdf_tabla(
    titulo: str,
    headers: list[str],
    widths: list[int],
    filas: list[list[str]],
    filtros: dict | None = None,
) -> io.BytesIO:
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(
        0,
        10,
        titulo,
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
        align="C",
    )
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(
        0,
        6,
        f"Fecha de emision: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
        align="R",
    )
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(
        0,
        6,
        _formatear_filtros(filtros)[:140],
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
        align="L",
    )
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 9)
    pdf.set_fill_color(15, 23, 42)
    pdf.set_text_color(255, 255, 255)
    for h, w in zip(headers, widths):
        pdf.cell(w, 8, h, border=1, fill=True)
    pdf.ln()

    pdf.set_font("Helvetica", "", 8)
    pdf.set_text_color(0, 0, 0)
    for fila in filas:
        for val, w in zip(fila, widths):
            pdf.cell(w, 7, str(val), border=1)
        pdf.ln()

    buffer = io.BytesIO()
    pdf.output(buffer)
    buffer.seek(0)
    return buffer


def _generar_excel_tabla(
    nombre_hoja: str, headers: list[str], filas: list[list]
) -> io.BytesIO:
    wb = Workbook()
    ws = wb.active
    ws.title = nombre_hoja[:31]
    ws.append(headers)

    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    for fila in filas:
        ws.append(fila)

    for col in ws.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        ws.column_dimensions[col[0].column_letter].width = max(max_len + 4, 14)

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer


def generar_pdf_casos(casos: list, filtros: dict) -> io.BytesIO:
    headers = ["Folio", "Titulo", "Categoria", "Prioridad", "Estatus", "Apertura"]
    widths = [38, 92, 47, 28, 36, 36]
    filas = [
        [
            str(c.get("numero_caso", "")),
            str(c.get("titulo", ""))[:48],
            str(c.get("categoria_delito", ""))[:24],
            str(c.get("prioridad", "")),
            str(c.get("estatus", "")),
            str(c.get("fecha_apertura", ""))[:16],
        ]
        for c in casos
    ]
    return _generar_pdf_tabla(
        "UDINT - Reporte Oficial de Casos de Investigacion", headers, widths, filas, filtros
    )


def generar_excel_casos(casos: list) -> io.BytesIO:
    headers = [
        "ID",
        "Numero de Caso",
        "Titulo",
        "Categoria",
        "Prioridad",
        "Estatus",
        "ID Capturista",
        "Fecha Apertura",
    ]
    filas = [
        [
            c.get("id_caso"),
            c.get("numero_caso"),
            c.get("titulo"),
            c.get("categoria_delito"),
            c.get("prioridad"),
            c.get("estatus"),
            c.get("id_capturista"),
            str(c.get("fecha_apertura", ""))[:19],
        ]
        for c in casos
    ]
    return _generar_excel_tabla("Casos UDINT", headers, filas)


def generar_pdf_reporte(tipo_reporte: str, registros: list, filtros: dict) -> io.BytesIO:
    tipo = tipo_reporte.upper()
    if tipo == "CAPTURA":
        headers = ["ID", "Investigador", "Capturas", "SHA-256", "Imagenes", "Documentos", "Audios"]
        widths = [20, 77, 36, 36, 36, 36, 36]
        filas = [
            [
                r.get("id_capturista", ""),
                str(r.get("nombre", ""))[:35],
                r.get("capturas", 0),
                r.get("archivos_sha256", 0),
                r.get("imagenes", 0),
                r.get("documentos", 0),
                r.get("audios", 0),
            ]
            for r in registros
        ]
        return _generar_pdf_tabla("UDINT - Reporte de Captura de Evidencias", headers, widths, filas, filtros)

    if tipo == "HERRAMIENTAS":
        headers = ["ID", "Herramienta OSINT", "Categoria", "Consultas", "Ultima Ejecucion"]
        widths = [20, 82, 75, 40, 60]
        filas = [
            [
                r.get("id_herramienta", ""),
                str(r.get("nombre", ""))[:40],
                str(r.get("categoria", ""))[:36],
                r.get("consultas", 0),
                str(r.get("ultima_ejecucion", ""))[:19],
            ]
            for r in registros
        ]
        return _generar_pdf_tabla("UDINT - Ranking de Herramientas OSINT", headers, widths, filas, filtros)

    if tipo == "CANALES":
        headers = ["Canal", "Totales", "Exitosas", "Fallidas", "Uso (%)", "Usuarios", "Resp. (ms)"]
        widths = [67, 35, 35, 35, 35, 35, 35]
        filas = [
            [
                str(r.get("canal", ""))[:30],
                r.get("consultas_totales", 0),
                r.get("consultas_exitosas", 0),
                r.get("consultas_fallidas", 0),
                f"{r.get('porcentaje_uso', 0)}%",
                r.get("usuarios_vinculados", 0),
                r.get("tiempo_respuesta_ms", 0),
            ]
            for r in registros
        ]
        return _generar_pdf_tabla("UDINT - Reporte de Canales Externos", headers, widths, filas, filtros)

    if tipo == "AUDITORIA":
        headers = ["Fecha / Hora", "Usuario", "Modulo", "Accion", "Entidad", "IP Origen"]
        widths = [48, 32, 38, 52, 52, 55]
        filas = [
            [
                str(r.get("fecha_evento", ""))[:19],
                f"Usuario #{r.get('id_usuario', '')}",
                str(r.get("modulo", ""))[:18],
                str(r.get("accion", ""))[:26],
                str(r.get("entidad", ""))[:26],
                str(r.get("ip_origen", ""))[:26],
            ]
            for r in registros
        ]
        return _generar_pdf_tabla("UDINT - Bitacora de Auditoria", headers, widths, filas, filtros)

    return generar_pdf_casos(registros, filtros)


def generar_excel_reporte(tipo_reporte: str, registros: list) -> io.BytesIO:
    tipo = tipo_reporte.upper()
    if tipo == "CAPTURA":
        headers = ["ID Capturista", "Investigador", "Capturas", "Archivos SHA-256", "Imagenes", "Documentos", "Audios"]
        filas = [
            [
                r.get("id_capturista"),
                r.get("nombre"),
                r.get("capturas"),
                r.get("archivos_sha256"),
                r.get("imagenes", 0),
                r.get("documentos", 0),
                r.get("audios", 0),
            ]
            for r in registros
        ]
        return _generar_excel_tabla("Captura Evidencias", headers, filas)

    if tipo == "HERRAMIENTAS":
        headers = ["ID", "Herramienta", "Categoria", "Consultas", "Ultima Ejecucion"]
        filas = [
            [
                r.get("id_herramienta"),
                r.get("nombre"),
                r.get("categoria"),
                r.get("consultas"),
                r.get("ultima_ejecucion"),
            ]
            for r in registros
        ]
        return _generar_excel_tabla("Herramientas OSINT", headers, filas)

    if tipo == "CANALES":
        headers = ["Canal", "Consultas Totales", "Exitosas", "Fallidas", "Porcentaje Uso", "Usuarios Vinculados", "Tiempo Respuesta (ms)"]
        filas = [
            [
                r.get("canal"),
                r.get("consultas_totales"),
                r.get("consultas_exitosas", 0),
                r.get("consultas_fallidas", 0),
                r.get("porcentaje_uso", 0),
                r.get("usuarios_vinculados"),
                r.get("tiempo_respuesta_ms"),
            ]
            for r in registros
        ]
        return _generar_excel_tabla("Canales Externos", headers, filas)

    if tipo == "AUDITORIA":
        headers = ["ID Bitacora", "Fecha Evento", "ID Usuario", "Modulo", "Accion", "Entidad", "IP Origen", "Descripcion"]
        filas = [
            [
                r.get("id_bitacora"),
                str(r.get("fecha_evento", ""))[:19],
                r.get("id_usuario"),
                r.get("modulo"),
                r.get("accion"),
                r.get("entidad"),
                r.get("ip_origen"),
                r.get("descripcion"),
            ]
            for r in registros
        ]
        return _generar_excel_tabla("Bitacora Auditoria", headers, filas)

    return generar_excel_casos(registros)