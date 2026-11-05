"""`auditoria`: el registro de quién hizo qué (07 §3.4.1, RF-BD-021; Tarea 4 de B1). De solo inserción (RF-BD-020)."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, ForeignKeyConstraint, Index, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TIMESTAMP

from abasto_api.modelos.base import Base

_UUID_AUTOMATICO = text("gen_random_uuid()")


class Auditoria(Base):
    """Una fila por acción auditada. `empresa_id` es nulo en las acciones de plataforma y de cuenta.

    La escribe solo `registrar_auditoria` (`abasto_api.auditoria.registro`), en la transacción de la acción. Ningún rol en
    ejecución puede cambiarla ni borrarla: lo impide el disparador `app.prohibir_cambio`.
    """

    __tablename__ = "auditoria"
    __table_args__ = (
        ForeignKeyConstraint(
            ["empresa_id", "acceso_soporte_id"], ["abasto.acceso_soporte.empresa_id", "abasto.acceso_soporte.id"]
        ),
        CheckConstraint("actor_tipo IN ('usuario', 'super_admin', 'sistema', 'abastin')", name="actor_tipo_valido"),
        CheckConstraint("canal IN ('web', 'trabajador', 'script')", name="canal_valido"),
        CheckConstraint(r"accion ~ '^[a-z][a-z0-9_]*\.[a-z0-9_]+$'", name="accion_valida"),
        CheckConstraint("actor_tipo <> 'sistema' OR actor_usuario_id IS NULL", name="sistema_sin_usuario"),
        Index("ix_auditoria_empresa_id_instante", "empresa_id", text("instante DESC")),
        Index("ix_auditoria_empresa_id_entidad_entidad_id", "empresa_id", "entidad", "entidad_id"),
        Index("ix_auditoria_actor_usuario_id_instante", "actor_usuario_id", text("instante DESC")),
        {"info": {"modulo": "plataforma"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    empresa_id: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.empresa.id"), server_default=text("app.empresa_actual()"))
    instante: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=text("now()"))
    actor_usuario_id: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    actor_tipo: Mapped[str] = mapped_column(Text)
    acceso_soporte_id: Mapped[UUID | None]
    accion: Mapped[str] = mapped_column(Text)
    entidad: Mapped[str] = mapped_column(Text)
    entidad_id: Mapped[UUID | None]
    antes: Mapped[Any] = mapped_column(JSONB, nullable=True)
    despues: Mapped[Any] = mapped_column(JSONB, nullable=True)
    detalle: Mapped[Any] = mapped_column(JSONB, nullable=True)
    traza_id: Mapped[str | None] = mapped_column(Text)
    canal: Mapped[str] = mapped_column(Text)
