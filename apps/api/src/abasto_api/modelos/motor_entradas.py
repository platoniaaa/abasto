"""Entradas del motor de la empresa: `comprometido`, `producto_equivalencia`, `politica_asignada` y `configuracion_motor`.

La migración `f3a5c7e9b1d4` las crea con su RLS.
"""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Boolean, CheckConstraint, ForeignKeyConstraint, Index, Integer, Numeric, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TIMESTAMP

from abasto_api.modelos.base import Base
from abasto_api.modelos.bloques import BloqueAutoriaEditable, BloqueAutoriaInsercion, BloqueBorradoLogico, BloqueEmpresa
from abasto_api.modelos.tipos import CANTIDAD, FRACCION

_UUID = text("gen_random_uuid()")


def _info(modulo: str) -> dict[str, dict[str, str]]:
    return {"info": {"modulo": modulo}}


def _fk(columna: str, tabla: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(["empresa_id", columna], [f"abasto.{tabla}.empresa_id", f"abasto.{tabla}.id"])


class Comprometido(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """Unidades vendidas por retirar o reservadas (02 RF-DAT-110): restan del stock disponible en la posición."""

    __tablename__ = "comprometido"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        UniqueConstraint("empresa_id", "sucursal_id", "producto_id", "fecha_datos"),
        _fk("sucursal_id", "sucursal"),
        _fk("producto_id", "producto"),
        CheckConstraint("cantidad >= 0", name="cantidad_no_negativa"),
        _info("cargas"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID)
    sucursal_id: Mapped[UUID]
    producto_id: Mapped[UUID]
    fecha_datos: Mapped[date]
    cantidad: Mapped[Decimal] = mapped_column(CANTIDAD)
    carga_id: Mapped[UUID | None]


class ProductoEquivalencia(BloqueEmpresa, BloqueAutoriaEditable, BloqueBorradoLogico, Base):
    """Un código que reemplaza a otro con su factor (03 RF-MOT-031)."""

    __tablename__ = "producto_equivalencia"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        _fk("producto_antiguo_id", "producto"),
        _fk("producto_nuevo_id", "producto"),
        CheckConstraint("producto_antiguo_id <> producto_nuevo_id", name="distintos"),
        CheckConstraint("factor > 0", name="factor_positivo"),
        Index(
            "uq_producto_equivalencia_antiguo_vigente",
            "empresa_id",
            "producto_antiguo_id",
            unique=True,
            postgresql_where=text("eliminado_en IS NULL"),
        ),
        _info("maestros"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID)
    producto_antiguo_id: Mapped[UUID]
    producto_nuevo_id: Mapped[UUID]
    factor: Mapped[Decimal] = mapped_column(Numeric(14, 6), server_default=text("1"))
    es_intercambiable: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    fecha_desde: Mapped[date | None]


class PoliticaAsignada(BloqueEmpresa, BloqueAutoriaEditable, BloqueBorradoLogico, Base):
    """Política para un alcance (03 RF-MOT-075); gana la más específica, campo por campo."""

    __tablename__ = "politica_asignada"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        _fk("sucursal_id", "sucursal"),
        _fk("proveedor_id", "proveedor"),
        _fk("producto_id", "producto"),
        CheckConstraint("alcance IN ('empresa', 'segmento', 'proveedor', 'producto')", name="alcance_valido"),
        CheckConstraint(
            "(alcance = 'empresa' AND segmento_codigo IS NULL AND proveedor_id IS NULL AND producto_id IS NULL "
            "AND sucursal_id IS NULL) "
            "OR (alcance = 'segmento' AND segmento_codigo IS NOT NULL AND proveedor_id IS NULL AND producto_id IS NULL "
            "AND sucursal_id IS NULL) "
            "OR (alcance = 'proveedor' AND proveedor_id IS NOT NULL AND segmento_codigo IS NULL AND producto_id IS NULL) "
            "OR (alcance = 'producto' AND producto_id IS NOT NULL AND segmento_codigo IS NULL AND proveedor_id IS NULL)",
            name="alcance_coherente",
        ),
        CheckConstraint("segmento_codigo ~ '^(F[A-D]_V[A-C]|CRITICO)$'", name="segmento_formato"),
        CheckConstraint(
            "modo IN ('periodico', 'minimo_maximo', 'minimo_fijo', 'contra_pedido', 'no_comprar')", name="modo_valido"
        ),
        CheckConstraint(
            "modo IS NOT NULL OR csl_objetivo IS NOT NULL OR piso IS NOT NULL OR minimo_fijo IS NOT NULL",
            name="algo_definido",
        ),
        CheckConstraint("origen IN ('usuario', 'propuesta_confirmada')", name="origen_valido"),
        CheckConstraint("char_length(motivo) BETWEEN 1 AND 300", name="motivo_largo"),
        CheckConstraint("csl_objetivo BETWEEN 0.5 AND 0.995", name="csl_rango"),
        CheckConstraint("minimo_fijo >= 0", name="minimo_fijo_no_negativo"),
        CheckConstraint("piso >= 0", name="piso_no_negativo"),
        CheckConstraint("motivo_codigo IN ('descontinuado_proveedor', 'sale_de_linea', 'otro')", name="motivo_codigo_valido"),
        Index(
            "ix_politica_asignada_empresa_id_alcance",
            "empresa_id",
            "alcance",
            postgresql_where=text("eliminado_en IS NULL"),
        ),
        Index(
            "uq_politica_asignada_alcance_vigente",
            "empresa_id",
            "alcance",
            "segmento_codigo",
            "proveedor_id",
            "producto_id",
            "sucursal_id",
            unique=True,
            postgresql_where=text("eliminado_en IS NULL"),
            postgresql_nulls_not_distinct=True,
        ),
        _info("motor"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID)
    alcance: Mapped[str] = mapped_column(Text)
    sucursal_id: Mapped[UUID | None]
    segmento_codigo: Mapped[str | None] = mapped_column(Text)
    proveedor_id: Mapped[UUID | None]
    producto_id: Mapped[UUID | None]
    modo: Mapped[str | None] = mapped_column(Text)
    csl_objetivo: Mapped[Decimal | None] = mapped_column(FRACCION)
    minimo_fijo: Mapped[Decimal | None] = mapped_column(CANTIDAD)
    piso: Mapped[Decimal | None] = mapped_column(CANTIDAD)
    revisar_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    motivo: Mapped[str] = mapped_column(Text)
    origen: Mapped[str] = mapped_column(Text, server_default=text("'usuario'"))
    motivo_codigo: Mapped[str | None] = mapped_column(Text)
    """«No reponer» (bloque 4): `descontinuado_proveedor`, `sale_de_linea` u `otro`; nulo en las demás políticas."""
    vigente_desde: Mapped[date | None]
    """Desde qué fecha rige; el motor ignora la política en una corrida con fecha de datos anterior."""


class ConfiguracionMotor(BloqueEmpresa, BloqueAutoriaInsercion, Base):
    """Una versión inmutable de los parámetros de nivel E del motor (03 RF-MOT-140)."""

    __tablename__ = "configuracion_motor"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        UniqueConstraint("empresa_id", "version"),
        CheckConstraint("version > 0", name="version_positiva"),
        CheckConstraint("jsonb_typeof(parametros) = 'object'", name="parametros_objeto"),
        CheckConstraint("char_length(motivo) BETWEEN 1 AND 300", name="motivo_largo"),
        _info("motor"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID)
    version: Mapped[int] = mapped_column(Integer)
    vigente_desde: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=text("now()"))
    parametros: Mapped[dict[str, object]] = mapped_column(JSONB)
    motivo: Mapped[str] = mapped_column(Text)
