"""Tablas de plataforma sin empresa: `plan` y `configuracion_plataforma` (07 §3.4.1, RF-BD-010)."""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, Integer, Numeric, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TIMESTAMP

from abasto_api.modelos.base import Base
from abasto_api.modelos.tipos import MONTO_CLP

_UUID_AUTOMATICO = text("gen_random_uuid()")
_AHORA = text("now()")
_USUARIO_ACTUAL = text("app.usuario_actual()")


class Plan(Base):
    """Una fila por versión de un plan; de solo inserción. La vigente es la de mayor `vigente_desde` (RF-BD-020.CA3)."""

    __tablename__ = "plan"
    __table_args__ = (
        UniqueConstraint("codigo", "vigente_desde"),
        CheckConstraint("codigo IN ('gratis', 'pago')", name="codigo_valido"),
        CheckConstraint("limite_sucursales >= 1 AND limite_usuarios >= 1 AND limite_productos >= 1", name="limites_minimos"),
        CheckConstraint("ia_tope_mensual_usd >= 0", name="ia_tope_no_negativo"),
        {"info": {"modulo": "plataforma"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    codigo: Mapped[str] = mapped_column(Text)
    nombre: Mapped[str] = mapped_column(Text)
    limite_sucursales: Mapped[int] = mapped_column(Integer)
    limite_usuarios: Mapped[int] = mapped_column(Integer)
    limite_productos: Mapped[int] = mapped_column(Integer)
    ia_tope_mensual_usd: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    red_multisucursal: Mapped[bool]
    abastin_permanente: Mapped[bool]
    conectores: Mapped[bool]
    canales_mensajeria: Mapped[bool]
    cobro_en_linea: Mapped[bool]
    onboarding_conversacional: Mapped[bool]
    precio_mensual_clp: Mapped[Decimal | None] = mapped_column(MONTO_CLP)
    vigente_desde: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True))
    motivo: Mapped[str | None] = mapped_column(Text)
    # [AI] Autoría de solo inserción. La FK de `creado_por` a `usuario` la agrega B1 (decisión 2 del plan).
    creado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)
    creado_por: Mapped[UUID | None] = mapped_column(server_default=_USUARIO_ACTUAL)


class ConfiguracionPlataforma(Base):
    """Valores de las claves de nivel P de 00 §8; de solo inserción. El vigente es el de mayor `vigente_desde` <= now()."""

    __tablename__ = "configuracion_plataforma"
    __table_args__ = (UniqueConstraint("clave", "vigente_desde"), {"info": {"modulo": "plataforma"}})

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    clave: Mapped[str] = mapped_column(Text)
    valor: Mapped[Any] = mapped_column(JSONB)
    vigente_desde: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True))
    motivo: Mapped[str] = mapped_column(Text)
    creado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)
    creado_por: Mapped[UUID | None] = mapped_column(server_default=_USUARIO_ACTUAL)
