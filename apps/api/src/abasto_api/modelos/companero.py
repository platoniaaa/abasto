"""Abasto como compañero (revisión `a7c3e9f1b5d2`, 05 RF-ABA-150 a 153): canal por persona, preguntas por orden y el registro
de un mensaje de la mañana por persona y día."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TIMESTAMP

from abasto_api.modelos.base import Base
from abasto_api.modelos.bloques import BloqueAutoriaEditable, BloqueEmpresa
from abasto_api.modelos.tipos import MONTO_CLP

_UUID_AUTOMATICO = text("gen_random_uuid()")
_AHORA = text("now()")
_INFO = {"info": {"modulo": "abastin"}}
_CANALES = "canal IN ('app', 'correo', 'whatsapp', 'teams')"


def _fk_membresia() -> ForeignKeyConstraint:
    return ForeignKeyConstraint(["empresa_id", "usuario_id"], ["abasto.membresia.empresa_id", "abasto.membresia.usuario_id"])


class CanalPreferido(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """Dónde le habla Abasto a una persona en una empresa. Sin fila rige el canal de la empresa; siempre acotado por el plan."""

    __tablename__ = "canal_preferido"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        UniqueConstraint("empresa_id", "usuario_id"),
        _fk_membresia(),
        CheckConstraint(_CANALES, name="canal_valido"),
        _INFO,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    usuario_id: Mapped[UUID] = mapped_column(server_default=text("app.usuario_actual()"))
    canal: Mapped[str] = mapped_column(Text)


class PreguntaCompra(BloqueEmpresa, Base):
    """«¿Envío la orden a X por $Y?» a una persona en un día de Santiago, con su respuesta y el enlace «Ahora no»."""

    __tablename__ = "pregunta_compra"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        UniqueConstraint("empresa_id", "orden_compra_id", "usuario_id", "dia"),
        UniqueConstraint("referencia_hash"),
        ForeignKeyConstraint(["empresa_id", "orden_compra_id"], ["abasto.orden_compra.empresa_id", "abasto.orden_compra.id"]),
        _fk_membresia(),
        CheckConstraint("intento IN (1, 2)", name="intento_valido"),
        CheckConstraint("productos >= 0", name="productos_positivo"),
        CheckConstraint(_CANALES, name="canal_valido"),
        CheckConstraint("respuesta IN ('dale', 'pidio_aprobacion', 'ajustar', 'ahora_no')", name="respuesta_valida"),
        CheckConstraint("motivo IN ('sin_plata', 'pedido_por_fuera', 'espero_precio', 'otro')", name="motivo_valido"),
        CheckConstraint("(respondida_en IS NULL) = (respuesta IS NULL)", name="respondida_con_respuesta"),
        CheckConstraint("(motivo IS NULL AND motivo_texto IS NULL) OR respuesta = 'ahora_no'", name="motivo_solo_ahora_no"),
        CheckConstraint("(referencia_hash IS NULL) OR (vence_en IS NOT NULL)", name="referencia_con_vencimiento"),
        Index("ix_pregunta_compra_empresa_id_orden_compra_id_dia", "empresa_id", "orden_compra_id", "dia"),
        _INFO,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    orden_compra_id: Mapped[UUID] = mapped_column()
    usuario_id: Mapped[UUID] = mapped_column()
    dia: Mapped[date] = mapped_column(Date)
    intento: Mapped[int] = mapped_column(SmallInteger, server_default=text("1"))
    monto_clp: Mapped[Decimal] = mapped_column(MONTO_CLP)
    productos: Mapped[int] = mapped_column(Integer)
    canal: Mapped[str] = mapped_column(Text, server_default=text("'app'"))
    respuesta: Mapped[str | None] = mapped_column(Text)
    motivo: Mapped[str | None] = mapped_column(Text)
    motivo_texto: Mapped[str | None] = mapped_column(String(140))
    respondida_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    referencia_hash: Mapped[str | None] = mapped_column(Text)
    vence_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    creado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)


class MatutinoPersona(Base):
    """El mensaje de la mañana que ya salió a una persona hoy: a lo más uno por persona y día."""

    __tablename__ = "matutino_persona"
    __table_args__ = (_fk_membresia(), CheckConstraint(_CANALES, name="canal_valido"), _INFO)

    empresa_id: Mapped[UUID] = mapped_column(
        ForeignKey("abasto.empresa.id"), primary_key=True, server_default=text("app.empresa_actual()")
    )
    usuario_id: Mapped[UUID] = mapped_column(primary_key=True)
    dia: Mapped[date] = mapped_column(Date, primary_key=True)
    canal: Mapped[str] = mapped_column(Text)
    enviado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)
