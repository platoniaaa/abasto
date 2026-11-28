"""Tablas de operación: `envio_correo` (07 §3.4.9, RF-BD-031; Tarea 4 de B1, que adelanta su creación por D20)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, SmallInteger, Text, text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TIMESTAMP

from abasto_api.modelos.base import Base
from abasto_api.modelos.bloques import BloqueAutoriaEditable
from abasto_api.modelos.enumeraciones import EstadoEnvioCorreo, en_lista
from abasto_api.modelos.tipos import CORREO


class EnvioCorreo(BloqueAutoriaEditable, Base):
    """El registro de un correo y su resultado. `empresa_id` es nulo en los correos de plataforma (B2).

    `proveedor_mensaje_id` es el id del mensaje en el proveedor de correo: no nombra la entidad `proveedor`
    (`infra/sql/ids_externos.txt`). Sigue la máquina `envio_correo` de 00 §6.8.
    """

    __tablename__ = "envio_correo"
    __table_args__ = (
        CheckConstraint(en_lista("estado", EstadoEnvioCorreo), name="estado_valido"),
        Index("ix_envio_correo_empresa_id_entidad_entidad_id", "empresa_id", "entidad", "entidad_id"),
        Index("ix_envio_correo_estado_creado_en", "estado", "creado_en"),
        Index("ix_envio_correo_proveedor_mensaje_id", "proveedor_mensaje_id"),
        CheckConstraint("rebote_tipo IN ('rebote', 'queja')", name="rebote_tipo_valido"),
        Index(
            "ix_envio_correo_empresa_id_destinatario_rebotado_en",
            "empresa_id",
            "destinatario",
            "rebotado_en",
            postgresql_where=text("estado = 'rebotado'"),
        ),
        Index(
            "uq_envio_correo_clave_idempotencia",
            "clave_idempotencia",
            unique=True,
            postgresql_where=text("clave_idempotencia IS NOT NULL"),
        ),
        {"info": {"modulo": "operacion"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    empresa_id: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.empresa.id"), server_default=text("app.empresa_actual()"))
    plantilla: Mapped[str] = mapped_column(Text)
    entidad: Mapped[str | None] = mapped_column(Text)
    entidad_id: Mapped[UUID | None]
    destinatario: Mapped[str] = mapped_column(CORREO)
    estado: Mapped[str] = mapped_column(Text)
    proveedor_mensaje_id: Mapped[str | None] = mapped_column(Text)
    intentos: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    ultimo_error: Mapped[str | None] = mapped_column(Text)
    clave_idempotencia: Mapped[str | None] = mapped_column(Text)
    """`tipo:empresa:sujeto:etapa` de los correos del ciclo de vida: una etapa sale una sola vez (proto/correos)."""
    rebote_tipo: Mapped[str | None] = mapped_column(Text)
    """`rebote` o `queja`, del webhook firmado del proveedor (spec 2026-11-27-cobro, §4)."""
    rebotado_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
