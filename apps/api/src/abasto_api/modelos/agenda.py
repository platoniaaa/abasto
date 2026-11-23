"""Agenda propia de la reunión de puesta en marcha (07 §3.4.1; 01 RF-PLAT-074, decisión del fundador del 20-11-2026)."""

from datetime import date, datetime, time
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import TSTZRANGE, ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TIMESTAMP, Date, Time

from abasto_api.modelos.base import Base
from abasto_api.modelos.bloques import BloqueAutoriaEditable, BloqueAutoriaInsercion, BloqueEmpresa
from abasto_api.modelos.tipos import CORREO

_UUID_AUTOMATICO = text("gen_random_uuid()")
_ENLACE = "^https://[^[:space:][:cntrl:]]+$"


class AgendaConfiguracion(BloqueAutoriaEditable, Base):
    """Una sola fila (`id = 1`): duración, margen, anticipación y enlace fijo de videollamada."""

    __tablename__ = "agenda_configuracion"
    __table_args__ = (
        CheckConstraint("id = 1", name="una_fila"),
        CheckConstraint("duracion_minutos BETWEEN 15 AND 240", name="duracion_rango"),
        CheckConstraint("margen_minutos BETWEEN 0 AND 120", name="margen_rango"),
        CheckConstraint("anticipacion_minima_horas BETWEEN 0 AND 720", name="anticipacion_minima_rango"),
        CheckConstraint("anticipacion_maxima_dias_corridos BETWEEN 1 AND 90", name="anticipacion_maxima_rango"),
        CheckConstraint("cambio_hasta_horas BETWEEN 0 AND 168", name="cambio_rango"),
        CheckConstraint(f"enlace_videollamada ~ '{_ENLACE}' AND char_length(enlace_videollamada) <= 300", name="enlace_https"),
        CheckConstraint("zona_horaria = 'America/Santiago'", name="zona_santiago"),
        {"info": {"modulo": "plataforma"}},
    )

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, server_default=text("1"), autoincrement=False)
    duracion_minutos: Mapped[int] = mapped_column(SmallInteger, server_default=text("45"))
    margen_minutos: Mapped[int] = mapped_column(SmallInteger, server_default=text("15"))
    anticipacion_minima_horas: Mapped[int] = mapped_column(SmallInteger, server_default=text("24"))
    anticipacion_maxima_dias_corridos: Mapped[int] = mapped_column(Integer, server_default=text("21"))
    cambio_hasta_horas: Mapped[int] = mapped_column(SmallInteger, server_default=text("12"))
    enlace_videollamada: Mapped[str | None] = mapped_column(Text)
    zona_horaria: Mapped[str] = mapped_column(Text, server_default=text("'America/Santiago'"))


class AgendaFranja(BloqueAutoriaInsercion, Base):
    """Franja semanal de atención (hora de Santiago)."""

    __tablename__ = "agenda_franja"
    __table_args__ = (
        UniqueConstraint("dia_semana", "hora_inicio"),
        CheckConstraint("dia_semana BETWEEN 1 AND 7", name="dia_semana_rango"),
        CheckConstraint("hora_fin > hora_inicio", name="fin_posterior"),
        {"info": {"modulo": "plataforma"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    dia_semana: Mapped[int] = mapped_column(SmallInteger)
    hora_inicio: Mapped[time] = mapped_column(Time)
    hora_fin: Mapped[time] = mapped_column(Time)


class AgendaBloqueo(BloqueAutoriaInsercion, Base):
    """Días sin reuniones (vacaciones)."""

    __tablename__ = "agenda_bloqueo"
    __table_args__ = (
        CheckConstraint("fecha_hasta >= fecha_desde", name="hasta_posterior"),
        CheckConstraint("char_length(motivo) <= 200", name="motivo_largo"),
        {"info": {"modulo": "plataforma"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    fecha_desde: Mapped[date] = mapped_column(Date)
    fecha_hasta: Mapped[date] = mapped_column(Date)
    motivo: Mapped[str | None] = mapped_column(Text)


class Reunion(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """Reunión de puesta en marcha (00 §6.8: `agendada → cancelada`)."""

    __tablename__ = "reunion"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        ForeignKeyConstraint(
            ["empresa_id", "solicitud_plan_pago_id"],
            ["abasto.solicitud_plan_pago.empresa_id", "abasto.solicitud_plan_pago.id"],
        ),
        CheckConstraint("estado IN ('agendada', 'cancelada')", name="estado_valido"),
        CheckConstraint("termina_en > inicia_en", name="termina_posterior"),
        CheckConstraint("lower(bloqueo) = inicia_en AND upper(bloqueo) >= termina_en", name="bloqueo_cubre"),
        CheckConstraint("secuencia >= 0", name="secuencia_no_negativa"),
        CheckConstraint(
            "char_length(persona_nombre) BETWEEN 2 AND 80 AND persona_nombre !~ '[[:cntrl:]]'", name="persona_nombre_largo"
        ),
        CheckConstraint(f"enlace_videollamada ~ '{_ENLACE}'", name="enlace_https"),
        CheckConstraint("char_length(motivo_cancelacion) <= 300", name="motivo_largo"),
        CheckConstraint("(estado = 'cancelada') = (cancelada_en IS NOT NULL)", name="cancelada_coherente"),
        ExcludeConstraint(("bloqueo", "&&"), name="ex_reunion_sin_choque", using="gist", where=text("estado = 'agendada'")),
        Index("uq_reunion_vigente", "solicitud_plan_pago_id", unique=True, postgresql_where=text("estado = 'agendada'")),
        Index("ix_reunion_estado_inicia_en", "estado", "inicia_en"),
        {"info": {"modulo": "plataforma"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    solicitud_plan_pago_id: Mapped[UUID]
    estado: Mapped[str] = mapped_column(Text, server_default=text("'agendada'"))
    inicia_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True))
    termina_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True))
    bloqueo: Mapped[Any] = mapped_column(TSTZRANGE)
    persona_nombre: Mapped[str] = mapped_column(Text)
    persona_correo: Mapped[str] = mapped_column(CORREO)
    enlace_videollamada: Mapped[str | None] = mapped_column(Text)
    secuencia: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    recordatorio_enviado_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    reprogramada_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    cancelada_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    cancelada_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    motivo_cancelacion: Mapped[str | None] = mapped_column(Text)


class PlantillaWhatsappAprobada(BloqueAutoriaInsercion, Base):
    """Una plantilla de `infra/whatsapp/plantillas.json` que el fundador marcó como aprobada por Meta (`d2e4f6a8b0c3`)."""

    __tablename__ = "plantilla_whatsapp_aprobada"
    __table_args__ = (
        UniqueConstraint("plantilla"),
        CheckConstraint("plantilla ~ '^[a-z0-9_]+$' AND char_length(plantilla) <= 512", name="plantilla_formato"),
        {"info": {"modulo": "plataforma"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    plantilla: Mapped[str] = mapped_column(Text)
    """El nombre de la plantilla en Meta."""
