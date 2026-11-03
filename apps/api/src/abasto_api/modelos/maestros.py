"""Maestros sin empresa: `feriado` (07 §3.4.2, RF-BD-011)."""

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, Integer, Text, text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TIMESTAMP

from abasto_api.modelos.base import Base

_AHORA = text("now()")
_USUARIO_ACTUAL = text("app.usuario_actual()")


class Feriado(Base):
    """Feriado de Chile: nacional, irrenunciable o regional (con región y, si aplica, comuna)."""

    __tablename__ = "feriado"
    __table_args__ = (
        Index(
            "uq_feriado_fecha_region_comuna",
            "fecha",
            text("coalesce(region_codigo, '')"),
            text("coalesce(comuna, '')"),
            unique=True,
        ),
        CheckConstraint("tipo IN ('nacional', 'irrenunciable', 'regional')", name="tipo_valido"),
        CheckConstraint("(tipo = 'regional') = (region_codigo IS NOT NULL)", name="region_si_y_solo_si_regional"),
        CheckConstraint("tipo = 'regional' OR comuna IS NULL", name="comuna_solo_regional"),
        {"info": {"modulo": "maestros"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    fecha: Mapped[date] = mapped_column(Date)
    nombre: Mapped[str] = mapped_column(Text)
    tipo: Mapped[str] = mapped_column(Text)
    region_codigo: Mapped[str | None] = mapped_column(Text)
    comuna: Mapped[str | None] = mapped_column(Text)
    # [AE] Autoría editable. Las FK de `creado_por` y `actualizado_por` a `usuario` las agregó B1 (decisión 2 del plan; T2-16).
    creado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)
    creado_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"), server_default=_USUARIO_ACTUAL)
    actualizado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)
    actualizado_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    revision: Mapped[int] = mapped_column(Integer, server_default=text("1"))
