from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr, model_validator

ColorEtiqueta = Literal["cyan", "emerald", "amber", "rose", "violet", "sky", "slate"]


class ReferenciaPlantilla(BaseModel):
    model_config = ConfigDict(extra="forbid")

    origen: Literal["CATALOGO_LOCAL", "EQUIPO_5"]
    id: StrictStr | StrictInt | None = None
    version: Optional[StrictInt] = Field(None, ge=1)

    @model_validator(mode="after")
    def _completa(self):
        if self.origen == "CATALOGO_LOCAL":
            if self.id is not None or self.version is not None:
                raise ValueError("CATALOGO_LOCAL no admite id ni version")
        elif self.id is None or not str(self.id).strip() or self.version is None:
            raise ValueError("EQUIPO_5 requiere id y version positiva")
        return self


class EvidenciaCrear(BaseModel):
    """RF-04.02 y RF-04.03: dato por tipo de entidad con su procedencia."""

    model_config = ConfigDict(extra="forbid")

    id_tipo_entidad: Optional[int] = Field(None, gt=0)
    clave_tipo: Optional[str] = Field(None, max_length=30)
    referencia_plantilla: Optional[ReferenciaPlantilla] = None
    plantilla_id: Optional[str] = Field(None, min_length=1, max_length=100)
    atributos: dict[str, Any]
    fuente: str = Field(..., min_length=3, max_length=300)
    herramienta: str = Field(..., min_length=2, max_length=150)
    fecha_obtencion: datetime
    notas: Optional[str] = Field(None, max_length=5000)

    @model_validator(mode="after")
    def _tipo_requerido(self):
        if self.id_tipo_entidad is None and not self.clave_tipo:
            raise ValueError("Indique id_tipo_entidad o clave_tipo")
        if "referencia_plantilla" in self.model_fields_set and self.referencia_plantilla is None:
            raise ValueError("referencia_plantilla no admite null")
        if self.plantilla_id is not None:
            ref = self.referencia_plantilla
            if ref is None or ref.origen != "EQUIPO_5" or str(ref.id) != self.plantilla_id:
                raise ValueError("plantilla_id requiere referencia EQUIPO_5 completa y coincidente")
        return self


class EvidenciaActualizar(BaseModel):
    model_config = ConfigDict(extra="forbid")

    atributos: Optional[dict[str, Any]] = None
    fuente: Optional[str] = Field(None, min_length=3, max_length=300)
    herramienta: Optional[str] = Field(None, min_length=2, max_length=150)
    fecha_obtencion: Optional[datetime] = None
    notas: Optional[str] = Field(None, max_length=5000)
    motivo: str = Field(..., min_length=5, max_length=500)


class Motivo(BaseModel):
    motivo: str = Field(..., min_length=5, max_length=500)


class RelacionCrear(BaseModel):
    id_evidencia_destino: int = Field(..., gt=0)
    tipo_relacion: str = Field(..., min_length=3, max_length=50)
    descripcion: Optional[str] = Field(None, max_length=1000)


class EtiquetaAsignar(BaseModel):
    nombre: str = Field(..., min_length=2, max_length=40)
    color: ColorEtiqueta = "cyan"
