"""Tablas de la carga en dos pasos (02 RF-DAT-040 a RF-DAT-046): el archivo subido por partes, su análisis y el mapeo recordado.

Nada de estas tablas son datos del negocio: `carga_previa` y `carga_parte` guardan el archivo mientras la persona revisa el mapeo
y la limpieza, y se borran al confirmar o descartar. `mapeo_columna` recuerda, por empresa, a qué campo corresponde cada
encabezado que la persona confirmó (RF-DAT-046). TODO(definitiva): el archivo va al almacenamiento de objetos (06 RF-SEG-015),
no a la base, y `carga_previa` pasa a ser la `carga` de 07 con su historial.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
    LargeBinary,
    SmallInteger,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TIMESTAMP

from abasto_api.modelos.base import Base
from abasto_api.modelos.bloques import BloqueAutoriaEditable, BloqueEmpresa

_UUID_AUTOMATICO = text("gen_random_uuid()")
_AHORA = text("now()")
_CARGAS = {"info": {"modulo": "cargas"}}
_TIPOS = "tipo IN ('proveedores', 'productos', 'ventas', 'stock')"


class CargaPrevia(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """Un archivo subido que espera confirmación: su estado, el avance del análisis y lo que se encontró."""

    __tablename__ = "carga_previa"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        CheckConstraint(_TIPOS, name="tipo_valido"),
        CheckConstraint(
            "estado IN ('subiendo', 'analizando', 'lista', 'confirmando', 'confirmada', 'rechazada', 'descartada')",
            name="estado_valido",
        ),
        CheckConstraint("tamano_bytes > 0", name="tamano_positivo"),
        CheckConstraint("partes_esperadas BETWEEN 1 AND 1000", name="partes_validas"),
        CheckConstraint("progreso BETWEEN 0 AND 100", name="progreso_valido"),
        CheckConstraint("char_length(nombre_archivo) <= 255", name="nombre_archivo_largo"),
        CheckConstraint("intento >= 0", name="intento_no_negativo"),
        Index("ix_carga_previa_empresa_id_creado_en", "empresa_id", "creado_en"),
        _CARGAS,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    tipo: Mapped[str] = mapped_column(Text)
    nombre_archivo: Mapped[str] = mapped_column(Text)
    tamano_bytes: Mapped[int] = mapped_column(BigInteger)
    partes_esperadas: Mapped[int]
    estado: Mapped[str] = mapped_column(Text, server_default=text("'subiendo'"))
    progreso: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    analisis: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    """El último análisis (sin las filas): columnas, limpieza, duplicados, errores y vista previa."""
    resultado: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    """Lo que dejó la confirmación: filas guardadas o errores."""
    mensaje_error: Mapped[str | None] = mapped_column(Text)
    intento: Mapped[int] = mapped_column(server_default=text("0"))
    """Sube cada vez que la carga entra a `analizando` o `confirmando`: la tarea de fondo trabaja solo en su intento."""
    interrumpida_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    """Cuándo se dio por interrumpida porque el proceso murió a mitad del paso; la limpia el paso siguiente."""


class CargaParte(BloqueEmpresa, Base):
    """Un trozo del archivo (hasta 1 MB, el tope de cuerpo de la API): el archivo se sube por partes con su avance."""

    __tablename__ = "carga_parte"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        UniqueConstraint("carga_previa_id", "numero"),
        ForeignKeyConstraint(
            ["empresa_id", "carga_previa_id"],
            ["abasto.carga_previa.empresa_id", "abasto.carga_previa.id"],
            ondelete="CASCADE",
        ),
        CheckConstraint("numero >= 0", name="numero_no_negativo"),
        _CARGAS,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    carga_previa_id: Mapped[UUID]
    numero: Mapped[int]
    contenido: Mapped[bytes] = mapped_column(LargeBinary)
    creado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)


class MapeoColumna(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """Un encabezado (normalizado) y el campo que la persona confirmó; `campo` nulo es "no usar esta columna"."""

    __tablename__ = "mapeo_columna"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        UniqueConstraint("empresa_id", "tipo", "encabezado"),
        CheckConstraint(_TIPOS, name="tipo_valido"),
        CheckConstraint("encabezado ~ '^[a-z0-9]{1,200}$'", name="encabezado_normalizado"),
        CheckConstraint("campo ~ '^[a-z_]{1,60}$'", name="campo_valido"),
        _CARGAS,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    tipo: Mapped[str] = mapped_column(Text)
    encabezado: Mapped[str] = mapped_column(Text)
    campo: Mapped[str | None] = mapped_column(Text)
