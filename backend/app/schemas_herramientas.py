from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator

ModeloCostoTipo = Literal["Gratuita", "Freemium", "De pago"]
TipoMaterialTipo = Literal["GUIA", "METODOLOGIA", "DOCUMENTO", "ENLACE"]


def _validar_url_segura(valor: str) -> str:
    limpio = valor.strip()
    if not (limpio.startswith("https://") or limpio.startswith("http://")):
        raise ValueError("La URL debe iniciar con http:// o https://")
    return limpio


class HerramientaBase(BaseModel):
    nombre: str = Field(..., min_length=2, max_length=120)
    descripcion: str = Field(..., min_length=10)
    categoria: str = Field(..., min_length=2, max_length=60)
    url: str = Field(..., min_length=8, max_length=500)
    tipo_dato_entrada: str = Field(..., min_length=2, max_length=120)
    modelo_costo: ModeloCostoTipo
    notas_uso_etico_legal: str = Field(..., min_length=10)

    @field_validator("url")
    @classmethod
    def validar_url(cls, v: str) -> str:
        return _validar_url_segura(v)


class HerramientaCreate(HerramientaBase):
    pass


class HerramientaUpdate(BaseModel):
    nombre: Optional[str] = Field(None, min_length=2, max_length=120)
    descripcion: Optional[str] = Field(None, min_length=10)
    categoria: Optional[str] = Field(None, min_length=2, max_length=60)
    url: Optional[str] = Field(None, min_length=8, max_length=500)
    tipo_dato_entrada: Optional[str] = Field(None, min_length=2, max_length=120)
    modelo_costo: Optional[ModeloCostoTipo] = None
    notas_uso_etico_legal: Optional[str] = Field(None, min_length=10)
    activa: Optional[bool] = None

    @field_validator("url")
    @classmethod
    def validar_url_opcional(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return _validar_url_segura(v)


class HerramientaResponse(HerramientaBase):
    id_herramienta: int
    activa: bool
    fecha_creacion: datetime
    fecha_actualizacion: datetime

    model_config = {"from_attributes": True}


class PaginacionHerramientas(BaseModel):
    total: int
    page: int
    limit: int
    data: List[HerramientaResponse]


class MaterialReferenciaCreate(BaseModel):
    titulo: str = Field(..., min_length=3, max_length=160)
    tipo_material: TipoMaterialTipo
    descripcion: str = Field(..., min_length=10)
    url_o_ruta: str = Field(..., min_length=3, max_length=500)
    categoria_relacionada: Optional[str] = Field(None, max_length=60)


class MaterialReferenciaResponse(MaterialReferenciaCreate):
    id_material: int
    id_usuario_creador: int
    fecha_creacion: datetime

    model_config = {"from_attributes": True}


class RecomendacionResponse(BaseModel):
    tipo_entidad: str
    categorias_asociadas: List[str]
    total: int
    data: List[HerramientaResponse]