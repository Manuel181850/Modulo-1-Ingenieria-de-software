import ipaddress
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import relationship

from app.database import Base


class Caso(Base):
    __tablename__ = "casos"

    id_caso = Column(Integer, primary_key=True, index=True)
    numero_caso = Column(String(30), unique=True, nullable=False, index=True)
    titulo = Column(String(150), nullable=False)
    descripcion = Column(Text, nullable=False)
    entidad_afectada = Column(String(100), nullable=True)
    categoria_delito = Column(String(50), nullable=False)
    prioridad = Column(String(20), nullable=False)
    estatus = Column(String(30), nullable=False, default="ABIERTO")
    fecha_apertura = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    fecha_cierre = Column(DateTime(timezone=True), nullable=True)
    id_usuario_creador = Column(Integer, nullable=False)
    fecha_ultima_modificacion = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    asignaciones = relationship(
        "AsignacionCaso", back_populates="caso", cascade="all, delete-orphan"
    )
    historial_estatus = relationship(
        "HistorialEstatusCaso",
        back_populates="caso",
        cascade="all, delete-orphan",
        order_by="HistorialEstatusCaso.fecha_cambio.desc()",
    )


class AsignacionCaso(Base):
    __tablename__ = "asignaciones_caso"

    id_asignacion = Column(Integer, primary_key=True, index=True)
    id_caso = Column(
        Integer, ForeignKey("casos.id_caso", ondelete="RESTRICT"), nullable=False
    )
    id_usuario = Column(Integer, nullable=False)
    rol_en_caso = Column(String(30), nullable=False)
    fecha_asignacion = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    id_usuario_asigno = Column(Integer, nullable=False)
    activo = Column(Boolean, nullable=False, default=True)

    caso = relationship("Caso", back_populates="asignaciones")


class HistorialEstatusCaso(Base):
    __tablename__ = "historial_estatus_caso"

    id_historial = Column(Integer, primary_key=True, index=True)
    id_caso = Column(
        Integer, ForeignKey("casos.id_caso", ondelete="CASCADE"), nullable=False
    )
    estatus_anterior = Column(String(30), nullable=True)
    estatus_nuevo = Column(String(30), nullable=False)
    motivo_cambio = Column(Text, nullable=False)
    fecha_cambio = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    id_usuario_modifico = Column(Integer, nullable=False)

    caso = relationship("Caso", back_populates="historial_estatus")


from sqlalchemy.dialects.postgresql import INET, JSONB


class BitacoraAuditoria(Base):
    __tablename__ = "bitacora_auditoria"

    id_bitacora = Column(Integer, primary_key=True, index=True)
    fecha_evento = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    id_usuario = Column(Integer, nullable=True)
    modulo = Column(String(30), nullable=False, default="SISTEMA")
    accion = Column(String(50), nullable=False)
    entidad = Column(String(50), nullable=True)
    id_entidad = Column(String(50), nullable=True)
    id_caso = Column(Integer, nullable=True)
    detalle = Column(JSONB, nullable=True)
    ip_origen = Column(INET().with_variant(String(45), "sqlite"), nullable=True)

    def __init__(self, **kwargs):
        if "tipo_evento" in kwargs and "accion" not in kwargs:
            kwargs["accion"] = kwargs.pop("tipo_evento")
        else:
            kwargs.pop("tipo_evento", None)

        tabla = kwargs.pop("tabla_afectada", None)
        if tabla and "entidad" not in kwargs:
            kwargs["entidad"] = tabla
        if "modulo" not in kwargs:
            kwargs["modulo"] = (kwargs.get("entidad") or "SISTEMA").upper()[:30]

        if "id_registro" in kwargs:
            reg = kwargs.pop("id_registro")
            if reg is not None and "id_entidad" not in kwargs:
                kwargs["id_entidad"] = str(reg)
            if reg is not None and kwargs.get("entidad") == "casos" and "id_caso" not in kwargs:
                kwargs["id_caso"] = reg

        if "direccion_ip" in kwargs and "ip_origen" not in kwargs:
            kwargs["ip_origen"] = kwargs.pop("direccion_ip")
        if kwargs.get("ip_origen"):
            try:
                ipaddress.ip_address(str(kwargs["ip_origen"]))
            except ValueError:
                kwargs["ip_origen"] = None
        else:
            kwargs.pop("direccion_ip", None)

        if "descripcion" in kwargs:
            desc = kwargs.pop("descripcion")
            if desc is not None and "detalle" not in kwargs:
                kwargs["detalle"] = {"descripcion": desc}

        super().__init__(**kwargs)

    @property
    def id_auditoria(self):
        return self.id_bitacora

    @property
    def tipo_evento(self):
        return self.accion

    @property
    def tabla_afectada(self):
        return self.entidad or self.modulo

    @property
    def id_registro(self):
        if self.id_entidad and str(self.id_entidad).isdigit():
            return int(self.id_entidad)
        return None

    @property
    def direccion_ip(self):
        return str(self.ip_origen) if self.ip_origen else None

    @property
    def descripcion(self):
        if isinstance(self.detalle, dict) and "descripcion" in self.detalle:
            return self.detalle["descripcion"]
        return f"{self.modulo}: {self.accion}" 

class HerramientaOsint(Base):
    __tablename__ = "herramientas_osint"

    id_herramienta = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(120), unique=True, nullable=False, index=True)
    descripcion = Column(Text, nullable=False)
    categoria = Column(String(60), nullable=False, index=True)
    url = Column(String(500), nullable=False)
    tipo_dato_entrada = Column(String(120), nullable=False)
    modelo_costo = Column(String(30), nullable=False)
    notas_uso_etico_legal = Column(Text, nullable=False)
    activa = Column(Boolean, nullable=False, default=True)
    fecha_creacion = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    fecha_actualizacion = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class MaterialReferencia(Base):
    __tablename__ = "materiales_referencia"

    id_material = Column(Integer, primary_key=True, index=True)
    titulo = Column(String(160), nullable=False)
    tipo_material = Column(String(30), nullable=False)
    descripcion = Column(Text, nullable=False)
    url_o_ruta = Column(String(500), nullable=False)
    categoria_relacionada = Column(String(60), nullable=True)
    id_usuario_creador = Column(Integer, nullable=False)
    fecha_creacion = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )