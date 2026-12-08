"""Equipo 7 · Módulo Consultor: reglas puras (enmascarar, validar) y ficha PDF.

Sin dependencias de base de datos para poder probarse de forma unitaria.
"""
import re
from datetime import date, datetime
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from fpdf import FPDF

RE_NUMERO_CASO = re.compile(r"^UDINT-\d{4}-\d{3,6}$")
RE_TEXTO_BUSQUEDA = re.compile(r"^[A-Za-z0-9ÁÉÍÓÚÜÑáéíóúüñ .@_\-+]{2,100}$")

# Matriz de visibilidad: campos que el Administrador puede autorizar por caso
CAMPOS_AUTORIZABLES = [
    "titulo", "descripcion", "entidad_afectada", "categoria_delito", "prioridad",
    "estatus", "fecha_apertura", "fecha_cierre", "evidencia",
]
CAMPOS_CASO = [c for c in CAMPOS_AUTORIZABLES if c != "evidencia"]
TIPOS_PERSONA = ("PERSONA", "ALIAS")
TIPOS_ENTIDAD = ("ORGANIZACION", "DOMINIO", "PERFIL_RED_SOCIAL")
ZONA = ZoneInfo("America/Mexico_City")


# ---------------------------------------------------------------- enmascarar
def enmascarar_telefono(valor: Optional[str]) -> Optional[str]:
    """+524441234567 -> ********4567"""
    if not valor:
        return valor
    digitos = "".join(ch for ch in str(valor) if ch.isdigit())
    if len(digitos) <= 4:
        return "*" * len(digitos)
    return "*" * (len(digitos) - 4) + digitos[-4:]


def enmascarar_correo(valor: Optional[str]) -> Optional[str]:
    """ventas@ofertas.test -> v***@ofertas.test"""
    if not valor:
        return valor
    valor = str(valor)
    if "@" not in valor:
        return "***"
    local, dominio = valor.split("@", 1)
    return (local[:1] or "") + "***@" + dominio


def enmascarar_evidencia(ev: dict) -> dict:
    """Oculta parcialmente teléfonos y correos de una evidencia (no muta el original)."""
    ev = dict(ev)
    atributos = dict(ev.get("atributos") or {})
    if ev.get("tipo_clave") == "TELEFONO":
        ev["valor_principal"] = enmascarar_telefono(ev.get("valor_principal"))
        if "numero" in atributos:
            atributos["numero"] = enmascarar_telefono(atributos["numero"])
    elif ev.get("tipo_clave") == "CORREO":
        ev["valor_principal"] = enmascarar_correo(ev.get("valor_principal"))
        if "correo" in atributos:
            atributos["correo"] = enmascarar_correo(atributos["correo"])
    ev["atributos"] = atributos
    return ev


# ----------------------------------------------------------------- validar
def validar_numero_caso(valor: str) -> str:
    v = (valor or "").strip().upper()
    if not RE_NUMERO_CASO.match(v):
        raise HTTPException(422, "Número de caso inválido. Formato esperado: UDINT-AAAA-NNNN")
    return v


def validar_texto(valor: str, nombre: str) -> str:
    v = (valor or "").strip()
    if not RE_TEXTO_BUSQUEDA.match(v):
        raise HTTPException(422, f"El criterio '{nombre}' debe tener de 2 a 100 caracteres "
                                 "(letras, números, espacio, punto, guion, + o @)")
    return v


def patron_like(valor: str) -> str:
    """Escapa comodines de LIKE para que el usuario no amplíe resultados."""
    return "%" + valor.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


# --------------------------------------------------------------- ficha PDF
def _latin1(texto) -> str:
    if texto is None:
        return "-"
    if isinstance(texto, datetime):
        texto = texto.astimezone(ZONA).strftime("%d/%m/%Y %H:%M")
    elif isinstance(texto, date):
        texto = texto.strftime("%d/%m/%Y")
    return str(texto).replace("—", "-").replace("·", "-").encode("latin-1", "replace").decode("latin-1")


ETIQUETAS = {
    "titulo": "Título", "descripcion": "Descripción", "entidad_afectada": "Entidad afectada",
    "categoria_delito": "Categoría del delito", "prioridad": "Prioridad", "estatus": "Estatus",
    "fecha_apertura": "Fecha de apertura", "fecha_cierre": "Fecha de cierre",
}


def generar_ficha_pdf(ficha: dict, id_usuario: int) -> bytes:
    """Ficha de consulta con marca de agua del usuario en cada página (RF-07.07)."""
    ahora = datetime.now(ZONA).strftime("%d/%m/%Y %H:%M")
    marca = f"USUARIO {id_usuario} - {ahora} - CONFIDENCIAL"

    class Ficha(FPDF):
        def header(self):
            self.set_font("Helvetica", "B", 20)
            self.set_text_color(235, 205, 205)
            for i in range(-2, 9):
                with self.rotation(35, self.w / 2, 40 + i * 35):
                    self.text(10, 40 + i * 35, marca)
            self.set_text_color(0, 0, 0)
            self.set_y(12)

        def footer(self):
            self.set_y(-12)
            self.set_font("Helvetica", "", 7)
            self.cell(0, 5, _latin1(f"UDINT - Módulo Consultor - consultado por el usuario {id_usuario} "
                                    f"el {ahora} - página {self.page_no()}"), align="C")

    pdf = Ficha(format="Letter")
    pdf.set_auto_page_break(True, margin=18)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(0, 9, _latin1("Unidad de Delitos Informáticos - Ficha de consulta"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, _latin1(f"Caso {ficha['numero_caso']}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    for campo in CAMPOS_CASO:
        if campo in ficha["campos_visibles"]:
            pdf.set_font("Helvetica", "B", 9)
            pdf.cell(45, 6, _latin1(ETIQUETAS[campo]))
            pdf.set_font("Helvetica", "", 9)
            pdf.multi_cell(0, 6, _latin1(ficha.get(campo)), new_x="LMARGIN", new_y="NEXT")
    if ficha.get("evidencia") is not None:
        pdf.ln(3)
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 7, "Evidencia", new_x="LMARGIN", new_y="NEXT")
        if not ficha["evidencia"]:
            pdf.set_font("Helvetica", "", 9)
            pdf.cell(0, 6, "Sin registros", new_x="LMARGIN", new_y="NEXT")
        else:
            with pdf.table(col_widths=(30, 70, 50, 40), text_align="LEFT", line_height=5) as tabla:
                fila = tabla.row()
                for t in ("Tipo", "Valor", "Fuente", "Fecha de obtención"):
                    fila.cell(t)
                pdf.set_font("Helvetica", "", 8)
                for ev in ficha["evidencia"]:
                    fila = tabla.row()
                    for v in (ev["tipo"], ev["valor_principal"], ev["fuente"], ev["fecha_obtencion"]):
                        fila.cell(_latin1(v))
    pdf.ln(4)
    pdf.set_font("Helvetica", "I", 8)
    pdf.multi_cell(0, 5, _latin1("Documento de solo consulta. Su reproducción o difusión no autorizada está "
                                 "prohibida (LFPDPPP). Esta descarga quedó registrada en la bitácora de auditoría."))
    return bytes(pdf.output())
