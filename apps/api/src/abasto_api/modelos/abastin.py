"""Tablas de Abastin: conversaciones personales, sus mensajes y el consumo de IA de solo inserción (07 RF-BD-016)."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TIMESTAMP

from abasto_api.modelos.base import Base
from abasto_api.modelos.bloques import BloqueAutoriaEditable, BloqueAutoriaInsercion, BloqueEmpresa

_UUID_AUTOMATICO = text("gen_random_uuid()")
_AHORA = text("now()")
_INFO = {"info": {"modulo": "abastin"}}


def _fk(columna: str, tabla: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(["empresa_id", columna], [f"abasto.{tabla}.empresa_id", f"abasto.{tabla}.id"])


class Conversacion(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """Una conversación de una persona con Abastin; solo la ve su autor (política Uc) y el soporte solo la lee."""

    __tablename__ = "conversacion"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        CheckConstraint("canal IN ('web')", name="canal_valido"),
        CheckConstraint("tipo IN ('onboarding', 'asesor', 'carga')", name="tipo_valido"),
        CheckConstraint("estado IN ('abierta', 'cerrada')", name="estado_valido"),
        Index(
            "ix_conversacion_empresa_id_usuario_id_ultima_actividad_en",
            "empresa_id",
            "usuario_id",
            text("ultima_actividad_en DESC"),
        ),
        _INFO,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    usuario_id: Mapped[UUID] = mapped_column(ForeignKey("abasto.usuario.id"), server_default=text("app.usuario_actual()"))
    canal: Mapped[str] = mapped_column(Text, server_default=text("'web'"))
    tipo: Mapped[str] = mapped_column(Text, server_default=text("'asesor'"))
    estado: Mapped[str] = mapped_column(Text, server_default=text("'abierta'"))
    titulo: Mapped[str | None] = mapped_column(Text)
    contexto_pagina: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    instrucciones_version: Mapped[str] = mapped_column(Text)
    herramientas_version: Mapped[str] = mapped_column(Text)
    ultima_actividad_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)
    cerrada_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))


class ConsumoIa(BloqueEmpresa, Base):
    """Una llamada al modelo con sus tokens y su costo estimado; de solo inserción para que el tope sea auditable."""

    __tablename__ = "consumo_ia"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        _fk("conversacion_id", "conversacion"),
        CheckConstraint("funcion IN ('onboarding', 'asesor', 'mapeo', 'carga')", name="funcion_valida"),
        CheckConstraint(
            "tokens_entrada >= 0 AND tokens_salida >= 0 AND tokens_cache_lectura >= 0 AND tokens_cache_escritura >= 0",
            name="tokens_no_negativos",
        ),
        CheckConstraint("intento >= 1", name="intento_positivo"),
        CheckConstraint("costo_usd_estimado >= 0", name="costo_no_negativo"),
        Index("ix_consumo_ia_empresa_id_instante", "empresa_id", "instante"),
        _INFO,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    usuario_id: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    conversacion_id: Mapped[UUID | None]
    funcion: Mapped[str] = mapped_column(Text)
    modelo: Mapped[str] = mapped_column(Text)
    tokens_entrada: Mapped[int]
    tokens_salida: Mapped[int]
    tokens_cache_lectura: Mapped[int] = mapped_column(server_default=text("0"))
    tokens_cache_escritura: Mapped[int] = mapped_column(server_default=text("0"))
    intento: Mapped[int] = mapped_column(SmallInteger, server_default=text("1"))
    stop_reason: Mapped[str | None] = mapped_column(Text)
    costo_usd_estimado: Mapped[Decimal] = mapped_column(Numeric(12, 6))
    id_solicitud_proveedor: Mapped[str | None] = mapped_column(Text)
    instante: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)


class ReservaIa(BloqueEmpresa, Base):
    """Lo que aparta del tope una pregunta en curso; la comparten todas las copias de la API (B10, revisión `a7c9e1b3d5f0`)."""

    __tablename__ = "reserva_ia"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        CheckConstraint("monto_usd > 0", name="monto_positivo"),
        CheckConstraint("vence_en > creado_en", name="vence_despues"),
        Index("ix_reserva_ia_empresa_id_vence_en", "empresa_id", "vence_en"),
        _INFO,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    monto_usd: Mapped[Decimal] = mapped_column(Numeric(12, 6))
    creado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)
    vence_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True))


class Mensaje(BloqueEmpresa, BloqueAutoriaInsercion, Base):
    """Un turno de la conversación. Solo `contenido`, `datos` y `contenido_borrado_en` cambian después de insertar."""

    __tablename__ = "mensaje"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        _fk("conversacion_id", "conversacion"),
        _fk("consumo_ia_id", "consumo_ia"),
        CheckConstraint("rol IN ('usuario', 'abastin', 'herramienta', 'sistema')", name="rol_valido"),
        CheckConstraint("rol <> 'herramienta' OR herramienta IS NOT NULL", name="herramienta_con_nombre"),
        Index("ix_mensaje_empresa_id_conversacion_id_creado_en", "empresa_id", "conversacion_id", "creado_en"),
        Index(
            "uq_mensaje_conversacion_id_mensaje_cliente_id",
            "conversacion_id",
            "mensaje_cliente_id",
            unique=True,
            postgresql_where=text("mensaje_cliente_id IS NOT NULL"),
        ),
        _INFO,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    conversacion_id: Mapped[UUID]
    rol: Mapped[str] = mapped_column(Text)
    contenido: Mapped[str | None] = mapped_column(Text)
    herramienta: Mapped[str | None] = mapped_column(Text)
    datos: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    es_error: Mapped[bool] = mapped_column(server_default=text("false"))
    contenido_borrado_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    consumo_ia_id: Mapped[UUID | None]
    mensaje_cliente_id: Mapped[UUID | None]
