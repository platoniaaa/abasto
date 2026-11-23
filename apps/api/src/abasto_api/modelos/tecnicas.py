"""Tablas técnicas: `transicion_permitida` (07 §3.4.8, RF-BD-002) y `clave_idempotencia` (RF-BD-019; Tarea 4 de B1)."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, SmallInteger, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TIMESTAMP

from abasto_api.modelos.base import Base
from abasto_api.modelos.enumeraciones import EstadoClaveIdempotencia, en_lista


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


class ClaveIdempotencia(Base):
    """La respuesta guardada de una petición con `Idempotency-Key`, para repetirla ante un reintento (07 RF-BD-019, RF-API-005).

    `empresa_id` es nulo en las rutas de plataforma. `vence_en` toma `idempotencia_vigencia_horas` (24) de la configuración.
    Solo la usa la API: su `estado` es técnico y no sigue una máquina de 00 §6.
    """

    __tablename__ = "clave_idempotencia"
    __table_args__ = (
        UniqueConstraint("usuario_id", "clave"),
        CheckConstraint(en_lista("estado", EstadoClaveIdempotencia), name="estado_valido"),
        Index("ix_clave_idempotencia_vence_en", "vence_en"),
        {"info": {"modulo": "tecnicas"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    empresa_id: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.empresa.id"), server_default=text("app.empresa_actual()"))
    usuario_id: Mapped[UUID] = mapped_column(ForeignKey("abasto.usuario.id"))
    clave: Mapped[str] = mapped_column(Text)
    metodo: Mapped[str] = mapped_column(Text)
    ruta: Mapped[str] = mapped_column(Text)
    hash_cuerpo: Mapped[str] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(Text)
    codigo_http: Mapped[int | None] = mapped_column(SmallInteger)
    respuesta: Mapped[Any] = mapped_column(JSONB, nullable=True)
    creado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=text("now()"))
    vence_en: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        server_default=text(
            "now() + make_interval(hours => (app.configuracion_vigente('idempotencia_vigencia_horas'))::integer)"
        ),
    )
