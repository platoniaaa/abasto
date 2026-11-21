"""`notificacion`: la bandeja de avisos de cada persona (07 §3.4.1, RF-BD-010.CA1; 01 RF-PLAT-110 a 113; Tarea 4 de B1)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, SmallInteger, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TIMESTAMP

from abasto_api.modelos.base import Base
from abasto_api.modelos.bloques import BloqueAutoriaEditable, BloqueAutoriaInsercion, BloqueEmpresa

_UUID_AUTOMATICO = text("gen_random_uuid()")


class Notificacion(BloqueEmpresa, BloqueAutoriaInsercion, Base):
    """Un aviso para una persona de una empresa. Se marca leída y se agrupa (`UPDATE` de tres columnas); nadie la borra en B1."""

    __tablename__ = "notificacion"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        CheckConstraint("cantidad_agrupada >= 1", name="cantidad_agrupada_positiva"),
        Index(
            "uq_notificacion_agrupacion",
            "empresa_id",
            "usuario_id",
            "evento",
            "agrupacion_clave",
            unique=True,
            postgresql_where=text("agrupacion_clave IS NOT NULL"),
        ),
        Index(
            "ix_notificacion_empresa_id_usuario_id_leida_en_creado_en",
            "empresa_id",
            "usuario_id",
            "leida_en",
            text("creado_en DESC"),
        ),
        Index(
            "ix_notificacion_correo_pendiente",
            "creado_en",
            postgresql_where=text("requiere_correo AND enviada_por_correo_en IS NULL"),
        ),
        {"info": {"modulo": "plataforma"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    usuario_id: Mapped[UUID] = mapped_column(ForeignKey("abasto.usuario.id"))
    evento: Mapped[str] = mapped_column(Text)
    entidad: Mapped[str | None] = mapped_column(Text)
    entidad_id: Mapped[UUID | None]
    texto: Mapped[str] = mapped_column(Text)
    leida_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    requiere_correo: Mapped[bool]
    enviada_por_correo_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    correo_intentos: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    cantidad_agrupada: Mapped[int] = mapped_column(server_default=text("1"))
    agrupacion_clave: Mapped[str | None] = mapped_column(Text)


class SuscripcionPush(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """La suscripción Web Push de una persona en una empresa (proto/pwa). La RLS la deja ver solo a su dueña y al trabajador."""

    __tablename__ = "suscripcion_push"
    __table_args__ = (
        UniqueConstraint("empresa_id", "usuario_id", "endpoint"),
        CheckConstraint(r"endpoint ~ '^https://[^\s]+$' AND length(endpoint) <= 1000", name="endpoint_formato"),
        CheckConstraint("clave_p256dh ~ '^[A-Za-z0-9_-]{80,100}$'", name="clave_p256dh_formato"),
        CheckConstraint("clave_auth ~ '^[A-Za-z0-9_-]{16,32}$'", name="clave_auth_formato"),
        CheckConstraint("navegador IS NULL OR length(navegador) <= 80", name="navegador_largo"),
        Index("ix_suscripcion_push_usuario_id", "usuario_id"),
        {"info": {"modulo": "plataforma"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    usuario_id: Mapped[UUID] = mapped_column(ForeignKey("abasto.usuario.id", ondelete="CASCADE"))
    endpoint: Mapped[str] = mapped_column(Text)
    clave_p256dh: Mapped[str] = mapped_column(Text)
    clave_auth: Mapped[str] = mapped_column(Text)
    navegador: Mapped[str | None] = mapped_column(Text)
    expira_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    ultimo_envio_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
