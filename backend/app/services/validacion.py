import ipaddress
import re
import unicodedata
from datetime import date
from typing import Optional

from fastapi import HTTPException

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def limpiar_texto(valor: Optional[str], maximo: int) -> Optional[str]:
    """Quita caracteres de control y espacios sobrantes."""
    if valor is None:
        return None
    return _CONTROL.sub("", valor).strip()[:maximo]


def validar_tipo_relacion(valor: str) -> str:
    """Normaliza a MAYUSCULAS_CON_GUION_BAJO (p. ej. 'pertenece a')."""
    sin_acentos = unicodedata.normalize("NFKD", valor or "")
    sin_acentos = sin_acentos.encode("ascii", "ignore").decode()
    tipo = re.sub(r"[\s\-]+", "_", sin_acentos.strip()).upper()
    if not re.fullmatch(r"[A-Z0-9_]{3,50}", tipo):
        raise HTTPException(422, "tipo_relacion no válido")
    return tipo


# Reglas por tipo de campo del catálogo (cap_tipos_entidad.atributos y E5 normalizado)
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_DOMINIO = re.compile(r"^(?=.{1,253}$)([a-z0-9-]{1,63}\.)+[a-z]{2,63}$", re.I)
_TEL = re.compile(r"^\+?[0-9]{7,15}$")


def _valores_opciones(opciones: list) -> list[str]:
    """Soporta opciones como lista de strings o lista de objetos {valor, etiqueta}."""
    valores: list[str] = []
    for op in opciones:
        if isinstance(op, dict):
            val = op.get("valor") if op.get("valor") is not None else op.get("value")
            if val is not None:
                valores.append(str(val))
        else:
            valores.append(str(op))
    return valores


def _validar_referencia_entidad(nombre: str, tipo: str, valor) -> None:
    """Valida campos de tipo 'vinculo' o 'evidencia' como referencias válidas (nunca texto libre)."""
    if isinstance(valor, int) and not isinstance(valor, bool) and valor > 0:
        return
    if isinstance(valor, dict):
        ref_id = valor.get("id_evidencia") if "id_evidencia" in valor else valor.get("id")
        if isinstance(ref_id, int) and not isinstance(ref_id, bool) and ref_id > 0:
            return
    raise HTTPException(
        422,
        f"'{nombre}': referencia de tipo '{tipo}' inválida (se requiere identificador positivo)",
    )


def validar_valor(campo: dict, valor) -> None:
    nombre, tipo = campo["nombre"], campo.get("tipo", "texto")

    if tipo == "desconocido":
        origen = campo.get("tipo_origen_e5", "desconocido")
        raise HTTPException(422, f"'{nombre}': tipo de dato '{origen}' no soportado")

    if tipo in ("vinculo", "evidencia"):
        _validar_referencia_entidad(nombre, tipo, valor)
        return

    if tipo in ("texto", "texto_largo") and not isinstance(valor, str):
        raise HTTPException(422, f"'{nombre}' debe ser texto")
    if tipo == "correo" and not (isinstance(valor, str) and _EMAIL.match(valor)):
        raise HTTPException(422, f"'{nombre}': correo electrónico no válido")
    if tipo == "dominio" and not (isinstance(valor, str) and _DOMINIO.match(valor)):
        raise HTTPException(422, f"'{nombre}': dominio no válido")
    if tipo == "telefono":
        compacto = re.sub(r"[\s()-]", "", valor) if isinstance(valor, str) else ""
        if not (isinstance(valor, str) and _TEL.match(compacto)):
            raise HTTPException(
                422, f"'{nombre}': teléfono no válido (formato +521234567890)"
            )
    if tipo == "ip":
        if not isinstance(valor, str):
            raise HTTPException(422, f"'{nombre}': IP no válida")
        try:
            ipaddress.ip_address(valor)
        except ValueError:
            raise HTTPException(422, f"'{nombre}': IP no válida") from None
    if tipo == "url" and not (
        isinstance(valor, str) and re.match(r"^https?://\S+$", valor)
    ):
        raise HTTPException(422, f"'{nombre}': URL no válida")
    if tipo == "numero" and (
        isinstance(valor, bool) or not isinstance(valor, (int, float))
    ):
        raise HTTPException(422, f"'{nombre}' debe ser numérico")
    if tipo == "booleano" and not isinstance(valor, bool):
        raise HTTPException(422, f"'{nombre}' debe ser verdadero o falso")
    if tipo == "fecha":
        if not isinstance(valor, str):
            raise HTTPException(422, f"'{nombre}': fecha no válida (AAAA-MM-DD)")
        try:
            date.fromisoformat(valor[:10])
        except ValueError:
            raise HTTPException(422, f"'{nombre}': fecha no válida (AAAA-MM-DD)") from None
    if tipo in ("seleccion", "seleccion_multiple") and campo.get("opciones"):
        permitidos = _valores_opciones(campo["opciones"])
        if not isinstance(valor, str) or valor not in permitidos:
            raise HTTPException(
                422, f"'{nombre}' debe ser uno de: {', '.join(permitidos)}"
            )

    patron = campo.get("validacion")
    if isinstance(patron, str) and patron.strip() and isinstance(valor, str):
        try:
            if not re.search(patron, valor):
                raise HTTPException(422, f"'{nombre}': no cumple el formato esperado")
        except re.error:
            pass
