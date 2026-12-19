"""Plan asignado, solicitudes de plan de pago, accesos de soporte y alertas de plataforma (07 §3.4.1; Tarea 3 de B1).

Las cuatro tablas de B2 (`solicitud_plan_pago`, `acceso_soporte`, `alerta_plataforma` y, en `equipo.py`, `cambio_correo`) se crean
completas y sin rutas (D19).
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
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
from abasto_api.modelos.bloques import BloqueAutoriaEditable, BloqueEmpresa
from abasto_api.modelos.enumeraciones import (
    AlcanceSoporte,
    EstadoAccesoSoporte,
    EstadoAlerta,
    EstadoSolicitudPlanPago,
    FormaCobro,
    MotivoDescarte,
    OrigenSolicitudPlanPago,
    TipoAlerta,
    en_lista,
)
from abasto_api.modelos.tipos import CORREO, MONTO_CLP

_UUID_AUTOMATICO = text("gen_random_uuid()")
_AHORA = text("now()")


class PlanAsignado(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """El plan de una empresa durante un período. Solo uno tiene `hasta` nulo (CA3); cambiar de plan cierra el vigente."""

    __tablename__ = "plan_asignado"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        ForeignKeyConstraint(
            ["empresa_id", "solicitud_plan_pago_id"],
            ["abasto.solicitud_plan_pago.empresa_id", "abasto.solicitud_plan_pago.id"],
        ),
        CheckConstraint("hasta > desde", name="hasta_posterior"),
        CheckConstraint("vence_en > desde", name="vence_posterior"),
        CheckConstraint("termina_en > desde", name="termino_posterior"),
        CheckConstraint("(termina_en IS NULL) = (termino_pedido_en IS NULL)", name="termino_coherente"),
        CheckConstraint("app.limites_validos(limites_propios)", name="limites_validos"),
        CheckConstraint(en_lista("forma_cobro", FormaCobro), name="forma_cobro_valida"),
        CheckConstraint("forma_cobro IS DISTINCT FROM 'en_linea'", name="sin_cobro_en_linea"),
        Index("uq_plan_asignado_vigente", "empresa_id", unique=True, postgresql_where=text("hasta IS NULL")),
        {"info": {"modulo": "plataforma"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    plan_id: Mapped[UUID] = mapped_column(ForeignKey("abasto.plan.id"))
    desde: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True))
    hasta: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    # El término de la prueba (decisión del fundador, 17-11-2026); solo lo tiene el plan `prueba`.
    vence_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    # El cliente canceló (`termino_pedido_en`) y el plan sigue hasta el fin de lo pagado: desde `termina_en` la empresa está en
    # Gratis (spec 2026-12-16). Lo responde C6 en `planes.py`; ningún trabajo cierra la fila.
    termina_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    termino_pedido_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    limites_propios: Mapped[Any] = mapped_column(JSONB, server_default=text("'{}'"))
    precio_acordado_clp: Mapped[Decimal | None] = mapped_column(MONTO_CLP)
    forma_cobro: Mapped[str | None] = mapped_column(Text)
    activado_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    solicitud_plan_pago_id: Mapped[UUID | None]
    motivo: Mapped[str | None] = mapped_column(Text)


class SolicitudPlanPago(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """Pedido de una empresa para pasar al plan de pago (00 §6.5). A lo más una abierta por empresa (CA4)."""

    __tablename__ = "solicitud_plan_pago"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        CheckConstraint(en_lista("estado", EstadoSolicitudPlanPago), name="estado_valido"),
        CheckConstraint(en_lista("origen", OrigenSolicitudPlanPago), name="origen_valido"),
        CheckConstraint(en_lista("motivo_descarte", MotivoDescarte), name="motivo_descarte_valido"),
        CheckConstraint("sucursales_estimadas >= 1", name="sucursales_estimadas_positivas"),
        CheckConstraint("plan_codigo IN ('una_sucursal', 'pago', 'corporativo')", name="plan_codigo_valido"),
        CheckConstraint("char_length(notas_cliente) <= 1000", name="notas_cliente_largo"),
        CheckConstraint("periodicidad IN ('mensual', 'anual')", name="periodicidad_valida"),
        CheckConstraint("estado <> 'descartada' OR motivo_descarte IS NOT NULL", name="descarte_con_motivo"),
        CheckConstraint("motivo_descarte IS DISTINCT FROM 'otro' OR motivo_descarte_texto IS NOT NULL", name="otro_con_texto"),
        CheckConstraint("char_length(motivo_cancelacion) <= 500", name="motivo_cancelacion_largo"),
        CheckConstraint("(estado = 'cancelada') = (cancelada_en IS NOT NULL)", name="cancelada_coherente"),
        Index(
            "uq_solicitud_plan_pago_abierta",
            "empresa_id",
            unique=True,
            postgresql_where=text("estado IN ('solicitada', 'llamada_agendada', 'integrando')"),
        ),
        Index("ix_solicitud_plan_pago_estado_creado_en", "estado", "creado_en"),
        {"info": {"modulo": "plataforma"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    estado: Mapped[str] = mapped_column(Text)
    origen: Mapped[str] = mapped_column(Text)
    contacto_nombre: Mapped[str] = mapped_column(Text)
    contacto_correo: Mapped[str] = mapped_column(CORREO)
    contacto_telefono: Mapped[str | None] = mapped_column(Text)
    sucursales_estimadas: Mapped[int | None] = mapped_column(SmallInteger)
    fecha_llamada: Mapped[date | None]
    notas_cliente: Mapped[str | None] = mapped_column(Text)
    # El plan que eligió la empresa: "1 sucursal" o "Multisucursal" (decisión del fundador, 17-11-2026).
    plan_codigo: Mapped[str] = mapped_column(Text, server_default=text("'pago'"))
    notas: Mapped[str | None] = mapped_column(Text)
    motivo_descarte: Mapped[str | None] = mapped_column(Text)
    motivo_descarte_texto: Mapped[str | None] = mapped_column(Text)
    estado_cambiado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)
    agendada_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    integrando_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    activada_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    descartada_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    descartada_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    periodicidad: Mapped[str] = mapped_column(Text, server_default=text("'mensual'"))
    """`mensual` o `anual` (contratación directa, decisión del fundador del 18-11-2026; 01 RF-PLAT-073)."""
    condiciones: Mapped[Any | None] = mapped_column(JSONB)
    """El precio en UF que vio el cliente al contratar (copia de `precios_planes` para su plan)."""
    transferencia_confirmar_antes_de: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    transferencia_confirmada_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    transferencia_confirmada_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    cancelada_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    """El cliente canceló su plan y volvió a Gratis (spec 2026-11-27-cobro, §3)."""
    cancelada_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    motivo_cancelacion: Mapped[str | None] = mapped_column(Text)


class Cobro(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """El cobro mensual por transferencia de un plan de pago (00 §6.8: `pendiente → pagado | anulado`; spec 2026-11-27-cobro).

    Lo emite el trabajo diario solo con el cobro encendido por el fundador (`configuracion_plataforma.cobro_mensual`).
    """

    __tablename__ = "cobro"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        ForeignKeyConstraint(["empresa_id", "plan_asignado_id"], ["abasto.plan_asignado.empresa_id", "abasto.plan_asignado.id"]),
        CheckConstraint("estado IN ('pendiente', 'pagado', 'anulado')", name="estado_valido"),
        CheckConstraint("plan_codigo IN ('una_sucursal', 'pago', 'corporativo')", name="plan_codigo_valido"),
        CheckConstraint("extract(day FROM periodo) = 1", name="periodo_primer_dia"),
        CheckConstraint("monto_lista_clp >= 1", name="monto_lista_positivo"),
        CheckConstraint("monto_clp >= 1 AND monto_clp <= monto_lista_clp", name="monto_positivo"),
        CheckConstraint("monto_clp = round(monto_clp) AND monto_lista_clp = round(monto_lista_clp)", name="montos_en_pesos"),
        CheckConstraint("descuento_pct BETWEEN 0 AND 100", name="descuento_rango"),
        CheckConstraint("vence_el >= periodo", name="vence_posterior"),
        CheckConstraint("(estado = 'pagado') = (pagado_en IS NOT NULL)", name="pagado_coherente"),
        CheckConstraint(
            "(estado = 'anulado') = (anulado_en IS NOT NULL AND motivo_anulacion IS NOT NULL)", name="anulado_coherente"
        ),
        CheckConstraint("char_length(motivo_anulacion) BETWEEN 3 AND 300", name="motivo_largo"),
        Index("uq_cobro_periodo", "empresa_id", "periodo", unique=True, postgresql_where=text("estado <> 'anulado'")),
        Index("ix_cobro_estado_vence_el", "estado", "vence_el"),
        {"info": {"modulo": "plataforma"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    plan_asignado_id: Mapped[UUID]
    periodo: Mapped[date]
    plan_codigo: Mapped[str] = mapped_column(Text)
    monto_lista_clp: Mapped[Decimal] = mapped_column(MONTO_CLP)
    descuento_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default=text("0"))
    monto_clp: Mapped[Decimal] = mapped_column(MONTO_CLP)
    vence_el: Mapped[date]
    estado: Mapped[str] = mapped_column(Text, server_default=text("'pendiente'"))
    pagado_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    pagado_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    anulado_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    anulado_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    motivo_anulacion: Mapped[str | None] = mapped_column(Text)


class AccesoSoporte(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """Acceso del super-admin a los datos de una empresa, que autoriza un Administrador (00 §6.6). A lo más uno abierto."""

    __tablename__ = "acceso_soporte"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        CheckConstraint(en_lista("estado", EstadoAccesoSoporte), name="estado_valido"),
        CheckConstraint(en_lista("alcance", AlcanceSoporte), name="alcance_valido"),
        CheckConstraint("char_length(motivo) BETWEEN 10 AND 500", name="motivo_largo"),
        CheckConstraint("duracion_horas >= 1", name="duracion_positiva"),
        CheckConstraint("autorizado_en IS NULL OR vence_en IS NOT NULL", name="vence_si_autorizado"),
        Index(
            "uq_acceso_soporte_abierto",
            "empresa_id",
            unique=True,
            postgresql_where=text("estado IN ('solicitado', 'autorizado')"),
        ),
        Index("ix_acceso_soporte_estado_vence_en", "estado", "vence_en"),
        {"info": {"modulo": "plataforma"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    estado: Mapped[str] = mapped_column(Text)
    alcance: Mapped[str] = mapped_column(Text)
    motivo: Mapped[str] = mapped_column(Text)
    duracion_horas: Mapped[int] = mapped_column(Integer)
    solicitado_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    solicitud_vence_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    autorizado_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    autorizado_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    vence_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    terminado_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    terminado_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))


class AlertaPlataforma(Base):
    """Alerta para el super-admin. `empresa_id` es nulo en las de toda la plataforma (decisión 3e), así que no lleva [T]."""

    __tablename__ = "alerta_plataforma"
    __table_args__ = (
        CheckConstraint(en_lista("tipo", TipoAlerta), name="tipo_valido"),
        CheckConstraint(en_lista("estado", EstadoAlerta), name="estado_valido"),
        CheckConstraint("ocurrencias >= 1", name="ocurrencias_positivas"),
        Index(
            "uq_alerta_plataforma_abierta",
            "empresa_id",
            "tipo",
            unique=True,
            postgresql_where=text("estado = 'abierta'"),
            postgresql_nulls_not_distinct=True,
        ),
        Index("ix_alerta_plataforma_empresa_id_abierta_en", "empresa_id", text("abierta_en DESC")),
        {"info": {"modulo": "plataforma"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    empresa_id: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.empresa.id"), server_default=text("app.empresa_actual()"))
    tipo: Mapped[str] = mapped_column(Text)
    detalle: Mapped[Any] = mapped_column(JSONB)
    estado: Mapped[str] = mapped_column(Text, server_default=text("'abierta'"))
    abierta_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)
    ultima_ocurrencia_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)
    ocurrencias: Mapped[int] = mapped_column(SmallInteger, server_default=text("1"))
    atendida_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    atendida_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    nota: Mapped[str | None] = mapped_column(Text)
    creado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)
