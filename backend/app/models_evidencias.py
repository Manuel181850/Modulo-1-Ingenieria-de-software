"""Modelos SQLAlchemy de las tablas propias del Equipo 4 (evidencias).

Usan la ``Base`` común. Caso, AsignacionCaso y BitacoraAuditoria se importan
del ``app.models`` central para no duplicar tablas; los ids de usuario son
enteros sin FK en el ORM, igual que en el central (la FK real está en la
migración SQL).
"""

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.orm import relationship

from app.database import Base
from app.models import AsignacionCaso, BitacoraAuditoria, Caso  # noqa: F401  (comunes)

JSON_DOC = JSON(none_as_null=True).with_variant(JSONB(none_as_null=True), "postgresql")
IP = String(45).with_variant(INET(), "postgresql")
BIG_ID = BigInteger().with_variant(Integer(), "sqlite")


# ---------------------------------------------------------------------------
# Tablas propias del Equipo 4
# ---------------------------------------------------------------------------
class TipoEntidad(Base):
    __tablename__ = "cap_tipos_entidad"

    id_tipo_entidad = Column(Integer, primary_key=True)
    clave = Column(String(30), unique=True, nullable=False)
    nombre = Column(String(60), nullable=False)
    descripcion = Column(Text, nullable=True)
    atributos = Column(JSON_DOC, nullable=False, default=list)
    requiere_archivo = Column(Boolean, nullable=False, default=False)
    activo = Column(Boolean, nullable=False, default=True)


class Evidencia(Base):
    __tablename__ = "evidencias"

    id_evidencia = Column(Integer, primary_key=True)
    id_caso = Column(Integer, ForeignKey("casos.id_caso"), nullable=False)
    id_tipo_entidad = Column(
        Integer, ForeignKey("cap_tipos_entidad.id_tipo_entidad"), nullable=False
    )
    valor_principal = Column(String(500), nullable=False)
    atributos = Column(JSON_DOC, nullable=False, default=dict)
    fuente = Column(String(300), nullable=False)
    herramienta = Column(String(150), nullable=False)
    fecha_obtencion = Column(DateTime(timezone=True), nullable=False)
    id_capturista = Column(Integer, nullable=False)
    notas = Column(Text, nullable=True)
    version = Column(Integer, nullable=False, default=1)
    activo = Column(Boolean, nullable=False, default=True)
    fecha_registro = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    fecha_ultima_modificacion = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    tipo = relationship("TipoEntidad", lazy="joined")
    archivos = relationship(
        "ArchivoEvidencia",
        back_populates="evidencia",
        order_by="ArchivoEvidencia.fecha_carga.desc()",
    )
    etiquetas = relationship("Etiqueta", secondary="cap_evidencias_etiquetas")


class ArchivoEvidencia(Base):
    __tablename__ = "cap_archivos_evidencia"

    id_archivo = Column(Integer, primary_key=True)
    id_evidencia = Column(
        Integer, ForeignKey("evidencias.id_evidencia"), nullable=False
    )
    nombre_original = Column(String(255), nullable=False)
    clave_almacenamiento = Column(String(300), unique=True, nullable=False)
    tipo_mime = Column(String(100), nullable=False)
    tamano_bytes = Column(BIG_ID, nullable=False)
    hash_sha256 = Column(String(64), nullable=False)
    id_usuario_carga = Column(Integer, nullable=False)
    fecha_carga = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    activo = Column(Boolean, nullable=False, default=True)

    evidencia = relationship("Evidencia", back_populates="archivos")


class MovimientoCustodia(Base):
    __tablename__ = "cap_cadena_custodia"

    id_movimiento = Column(BIG_ID, primary_key=True, autoincrement=True)
    id_evidencia = Column(
        Integer, ForeignKey("evidencias.id_evidencia"), nullable=False
    )
    accion = Column(String(30), nullable=False)
    version = Column(Integer, nullable=False)
    datos_anteriores = Column(JSON_DOC, nullable=True)
    datos_nuevos = Column(JSON_DOC, nullable=True)
    motivo = Column(Text, nullable=True)
    id_usuario = Column(Integer, nullable=False)
    ip_origen = Column(IP, nullable=True)
    fecha_movimiento = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class RelacionEvidencia(Base):
    __tablename__ = "cap_relaciones_evidencia"

    id_relacion = Column(Integer, primary_key=True)
    id_evidencia_origen = Column(
        Integer, ForeignKey("evidencias.id_evidencia"), nullable=False
    )
    id_evidencia_destino = Column(
        Integer, ForeignKey("evidencias.id_evidencia"), nullable=False
    )
    tipo_relacion = Column(String(50), nullable=False)
    descripcion = Column(Text, nullable=True)
    id_usuario = Column(Integer, nullable=False)
    fecha_registro = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    activo = Column(Boolean, nullable=False, default=True)

    origen = relationship("Evidencia", foreign_keys=[id_evidencia_origen])
    destino = relationship("Evidencia", foreign_keys=[id_evidencia_destino])


class Etiqueta(Base):
    __tablename__ = "cap_etiquetas"

    id_etiqueta = Column(Integer, primary_key=True)
    nombre = Column(String(40), unique=True, nullable=False)
    color = Column(String(20), nullable=False, default="cyan")


class EvidenciaEtiqueta(Base):
    __tablename__ = "cap_evidencias_etiquetas"

    id_evidencia = Column(
        Integer, ForeignKey("evidencias.id_evidencia"), primary_key=True
    )
    id_etiqueta = Column(
        Integer, ForeignKey("cap_etiquetas.id_etiqueta"), primary_key=True
    )
    id_usuario = Column(Integer, nullable=False)
    fecha_registro = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
