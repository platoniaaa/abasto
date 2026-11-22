"""Canales por persona (WhatsApp y Teams) y avisos con respuesta (revisión `c4e6a8b0d2f3`, B10), y `respaldo_ejecucion`
(revisión `e6a8c0d2f4b5`, 06 RF-OPS-007.CA6)."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, ForeignKeyConstraint, Index, SmallInteger, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TIMESTAMP

from abasto_api.modelos.base import Base
from abasto_api.modelos.bloques import BloqueEmpresa

_UUID_AUTOMATICO = text("gen_random_uuid()")
_AHORA = text("now()")


class CanalPersona(BloqueEmpresa, Base):
    """El destino real de los avisos de Abastín a una persona en una empresa: número verificado o conversación de Teams."""

    __tablename__ = "canal_persona"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        UniqueConstraint("empresa_id", "usuario_id", "canal"),
        ForeignKeyConstraint(["empresa_id", "usuario_id"], ["abasto.membresia.empresa_id", "abasto.membresia.usuario_id"]),
        CheckConstraint("canal IN ('whatsapp', 'teams')", name="canal_valido"),
        CheckConstraint("intentos BETWEEN 0 AND 10", name="intentos_rango"),
        CheckConstraint("(codigo_hash IS NULL) = (codigo_vence_en IS NULL)", name="codigo_con_vencimiento"),
        CheckConstraint(
            "verificado_en IS NULL OR (destino IS NOT NULL AND destino_hash IS NOT NULL)", name="verificado_con_destino"
        ),
        # WhatsApp con un toque (`d2e4f6a8b0c3`): el código de un solo uso del enlace wa.me.
        CheckConstraint("(enlace_hash IS NULL) = (enlace_vence_en IS NULL)", name="enlace_con_vencimiento"),
        CheckConstraint("enlace_hash IS NULL OR canal = 'whatsapp'", name="enlace_solo_whatsapp"),
        # Confirmar en la app (`f6a8c0e2b4d5`): el número que mandó el código espera el «Sí» de la sesión que pidió el enlace.
        CheckConstraint("(enlace_numero IS NULL) = (enlace_numero_hash IS NULL)", name="enlace_numero_con_hash"),
        CheckConstraint(
            "(enlace_numero IS NULL AND enlace_sesion_hash IS NULL) OR enlace_hash IS NOT NULL",
            name="enlace_pendiente_con_codigo",
        ),
        Index(
            "ix_canal_persona_canal_destino_hash",
            "canal",
            "destino_hash",
            postgresql_where=text("verificado_en IS NOT NULL"),
        ),
        Index("ix_canal_persona_canal_codigo_hash", "canal", "codigo_hash", postgresql_where=text("codigo_hash IS NOT NULL")),
        # Revisión A1 (`b9d1f3a5c7e0`): dos códigos de Teams vigentes nunca son iguales.
        Index(
            "canal_persona_codigo_teams_unico",
            "codigo_hash",
            unique=True,
            postgresql_where=text("canal = 'teams' AND codigo_hash IS NOT NULL"),
        ),
        Index("canal_persona_enlace_unico", "enlace_hash", unique=True, postgresql_where=text("enlace_hash IS NOT NULL")),
        {"info": {"modulo": "plataforma"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    usuario_id: Mapped[UUID] = mapped_column(server_default=text("app.usuario_actual()"))
    canal: Mapped[str] = mapped_column(Text)
    destino: Mapped[str | None] = mapped_column(Text)
    destino_hash: Mapped[str | None] = mapped_column(Text)
    codigo_hash: Mapped[str | None] = mapped_column(Text)
    codigo_vence_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    intentos: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    verificado_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    creado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)
    actualizado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)
    enlace_hash: Mapped[str | None] = mapped_column(Text)
    enlace_vence_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    enlace_sesion_hash: Mapped[str | None] = mapped_column(Text)
    enlace_numero: Mapped[str | None] = mapped_column(Text)
    enlace_numero_hash: Mapped[str | None] = mapped_column(Text)


class AvisoCanal(BloqueEmpresa, Base):
    """Un aviso de aprobación que salió por WhatsApp o Teams, con su referencia de un solo uso para la respuesta."""

    __tablename__ = "aviso_canal"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        UniqueConstraint("referencia_hash"),
        ForeignKeyConstraint(["empresa_id", "usuario_id"], ["abasto.membresia.empresa_id", "abasto.membresia.usuario_id"]),
        ForeignKeyConstraint(["empresa_id", "orden_compra_id"], ["abasto.orden_compra.empresa_id", "abasto.orden_compra.id"]),
        CheckConstraint("canal IN ('whatsapp', 'teams')", name="canal_valido"),
        CheckConstraint("respuesta IN ('dale', 'no')", name="respuesta_valida"),
        CheckConstraint("(respondido_en IS NULL) = (respuesta IS NULL)", name="respondido_con_respuesta"),
        CheckConstraint("vence_en > creado_en", name="vence_despues"),
        Index("ix_aviso_canal_canal_destino_hash", "canal", "destino_hash", postgresql_where=text("respondido_en IS NULL")),
        Index("ix_aviso_canal_empresa_id_orden_compra_id", "empresa_id", "orden_compra_id"),
        {"info": {"modulo": "abastin"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    usuario_id: Mapped[UUID] = mapped_column()
    orden_compra_id: Mapped[UUID] = mapped_column()
    canal: Mapped[str] = mapped_column(Text)
    destino_hash: Mapped[str] = mapped_column(Text)
    referencia_hash: Mapped[str] = mapped_column(Text)
    vence_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True))
    respondido_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    respuesta: Mapped[str | None] = mapped_column(Text)
    mensaje_externo: Mapped[str | None] = mapped_column(Text)
    creado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)


class RespaldoEjecucion(Base):
    """Una corrida del cron de respaldo (07 §5.2): solo de plataforma, sin `empresa_id` y sin datos comerciales."""

    __tablename__ = "respaldo_ejecucion"
    __table_args__ = (
        CheckConstraint("tipo IN ('dump_bd', 'archivos', 'simulacro')", name="tipo_valido"),
        CheckConstraint("estado IN ('en_curso', 'exitoso', 'fallido')", name="estado_valido"),
        CheckConstraint("tamano_bytes >= 0", name="tamano_no_negativo"),
        CheckConstraint("terminado_en IS NULL OR terminado_en >= iniciado_en", name="termina_despues"),
        CheckConstraint("ubicacion !~ '://[^/]*@'", name="ubicacion_sin_credenciales"),
        Index("ix_respaldo_ejecucion_tipo_iniciado_en", "tipo", text("iniciado_en DESC")),
        {"info": {"modulo": "operacion"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    tipo: Mapped[str] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(Text)
    iniciado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True))
    terminado_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    tamano_bytes: Mapped[int | None] = mapped_column(BigInteger)
    sha256: Mapped[str | None] = mapped_column(Text)
    ubicacion: Mapped[str | None] = mapped_column(Text)
    detalle: Mapped[Any] = mapped_column(JSONB, nullable=True)
