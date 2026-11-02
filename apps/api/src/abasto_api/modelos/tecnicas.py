"""Tablas técnicas sin empresa: `transicion_permitida` (07 §3.4.8, RF-BD-019 y RF-BD-002)."""

from sqlalchemy import Text
from sqlalchemy.orm import Mapped, mapped_column

from abasto_api.modelos.base import Base


class TransicionPermitida(Base):
    """Una transición de estado válida de una entidad; solo la cambian las migraciones.

    Su PK es `(entidad, desde, hacia)`: es la séptima excepción a `id uuid` de RF-BD-001.CA2 (decisión 4 del plan).
    `desde = '_nueva'` es la creación.
    """

    __tablename__ = "transicion_permitida"
    __table_args__ = ({"info": {"modulo": "tecnicas"}},)

    entidad: Mapped[str] = mapped_column(Text, primary_key=True)
    desde: Mapped[str] = mapped_column(Text, primary_key=True)
    hacia: Mapped[str] = mapped_column(Text, primary_key=True)
