"""Tablas del panel del fundador (B2) y de la red multisucursal (B8): `resumen_empresa`, `resultado_traslado` e
`integracion_plan_pago`. La migración `c5a8e2f71d43` las crea con su RLS."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    ARRAY,
    Boolean,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TIMESTAMP

from abasto_api.modelos.base import Base
from abasto_api.modelos.bloques import BloqueAutoriaEditable, BloqueAutoriaInsercion, BloqueEmpresa
from abasto_api.modelos.tipos import CANTIDAD, MONTO_CLP

_AHORA = text("now()")


def _fk(columna: str, tabla: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(["empresa_id", columna], [f"abasto.{tabla}.empresa_id", f"abasto.{tabla}.id"])


class ResumenEmpresa(Base):
    """Conteos y fechas de una empresa para el panel (06 RF-SEG-006): nunca nombres, códigos, cantidades ni montos."""

    __tablename__ = "resumen_empresa"
    __table_args__ = (
        CheckConstraint("limite_alcanzado_mes ~ '^[0-9]{4}-[0-9]{2}$'", name="limite_alcanzado_mes_formato"),
        {"info": {"modulo": "tecnicas"}},
    )

    empresa_id: Mapped[UUID] = mapped_column(
        ForeignKey("abasto.empresa.id"), primary_key=True, server_default=text("app.empresa_actual()")
    )
    plan_codigo: Mapped[str] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(Text)
    empresa_creado_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    ultima_actividad_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    productos: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    limite_productos: Mapped[int] = mapped_column(Integer)
    sucursales_activas: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    limite_sucursales: Mapped[int] = mapped_column(Integer)
    membresias_activas: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    invitaciones_pendientes: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    usuarios: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    limite_usuarios: Mapped[int] = mapped_column(Integer)
    compradores_activos: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    encargados_activos: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    ultima_carga_aceptada_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    corridas_exitosas_7_dias_corridos: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    ultima_corrida_exitosa_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    ultima_corrida_fecha_datos: Mapped[date | None]
    solicitud_plan_pago_estado: Mapped[str | None] = mapped_column(Text)
    tiene_bodega_central: Mapped[bool] = mapped_column(server_default=text("false"))
    prueba_vence_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    whatsapp_conectados: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    """Personas con WhatsApp verificado (`d2e4f6a8b0c3`): solo el conteo, nunca el número."""
    limite_alcanzado_mes: Mapped[str | None] = mapped_column(Text)
    """El mes (`AAAA-MM`) en que la empresa tocó un límite suave del plan; lo cuenta el resumen del fundador (25-11-2026)."""
    actualizado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)


class ResultadoTraslado(BloqueEmpresa, Base):
    """Un traslado sugerido por una corrida (03 RF-MOT-115): solo una sugerencia, el documento lo crea una persona."""

    __tablename__ = "resultado_traslado"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        UniqueConstraint(
            "corrida_id",
            "producto_id",
            "sucursal_origen_id",
            "sucursal_destino_id",
            name="uq_resultado_traslado_corrida_producto_origen_destino",
        ),
        _fk("corrida_id", "corrida_motor"),
        _fk("producto_id", "producto"),
        _fk("sucursal_origen_id", "sucursal"),
        _fk("sucursal_destino_id", "sucursal"),
        CheckConstraint("sucursal_origen_id <> sucursal_destino_id", name="origen_distinto"),
        CheckConstraint("tipo IN ('reparto_central', 'entre_sucursales')", name="tipo_valido"),
        CheckConstraint("cantidad > 0", name="cantidad_positiva"),
        {"info": {"modulo": "motor"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    corrida_id: Mapped[UUID]
    producto_id: Mapped[UUID]
    sucursal_origen_id: Mapped[UUID]
    sucursal_destino_id: Mapped[UUID]
    tipo: Mapped[str] = mapped_column(Text)
    cantidad: Mapped[Decimal] = mapped_column(CANTIDAD)
    motivo: Mapped[str] = mapped_column(Text)
    costo_estimado_clp: Mapped[Decimal | None] = mapped_column(MONTO_CLP)
    explicacion: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'"))
    creado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)


class IntegracionPlanPago(BloqueAutoriaEditable, Base):
    """La integración a mano del sistema de ventas de una empresa Pago. Solo de la plataforma.

    TODO(definitiva): el conector de la etapa 2 (07 RF-BD-040) la reemplaza.
    """

    __tablename__ = "integracion_plan_pago"
    __table_args__ = (
        CheckConstraint("avance IN ('pendiente', 'en_curso', 'lista')", name="avance_valido"),
        CheckConstraint("char_length(notas) <= 2000", name="notas_largo"),
        {"info": {"modulo": "plataforma"}},
    )

    empresa_id: Mapped[UUID] = mapped_column(
        ForeignKey("abasto.empresa.id"), primary_key=True, server_default=text("app.empresa_actual()")
    )
    avance: Mapped[str] = mapped_column(Text, server_default=text("'pendiente'"))
    notas: Mapped[str | None] = mapped_column(Text)
    avance_cambiado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)


_INFO_RED = {"info": {"modulo": "compras"}}


class Traslado(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """El documento de traslado (04 RF-TRA-002 a 007; máquina de 00 §6.2 con la aprobación del 18-11-2026)."""

    __tablename__ = "traslado"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        UniqueConstraint("empresa_id", "numero"),
        _fk("sucursal_origen_id", "sucursal"),
        _fk("sucursal_destino_id", "sucursal"),
        _fk("corrida_id", "corrida_motor"),
        CheckConstraint("sucursal_origen_id <> sucursal_destino_id", name="origen_distinto"),
        CheckConstraint("tipo IN ('reparto_central', 'entre_sucursales')", name="tipo_valido"),
        CheckConstraint(
            "estado IN ('borrador', 'aprobado', 'en_preparacion', 'enviado', 'recibido_parcial', 'recibido', 'anulado')",
            name="estado_valido",
        ),
        CheckConstraint("numero > 0", name="numero_positivo"),
        CheckConstraint("char_length(motivo_anulacion) <= 300", name="motivo_anulacion_largo"),
        Index("ix_traslado_empresa_id_sucursal_destino_id_estado", "empresa_id", "sucursal_destino_id", "estado"),
        Index("ix_traslado_empresa_id_sucursal_origen_id_estado", "empresa_id", "sucursal_origen_id", "estado"),
        _INFO_RED,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    numero: Mapped[int] = mapped_column(Integer)
    sucursal_origen_id: Mapped[UUID]
    sucursal_destino_id: Mapped[UUID]
    estado: Mapped[str] = mapped_column(Text, server_default=text("'borrador'"))
    tipo: Mapped[str] = mapped_column(Text)
    corrida_id: Mapped[UUID | None]
    fecha_envio: Mapped[date | None]
    fecha_recepcion: Mapped[date | None]
    tiene_diferencia: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    es_atrasado: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    motivo_anulacion: Mapped[str | None] = mapped_column(Text)
    aprobado_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    aprobado_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    preparado_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    preparado_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    enviado_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    enviado_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    recibido_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))


class TrasladoLinea(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """Un producto del traslado: lo sugerido, lo que se envía (o se envió) y lo recibido hasta ahora."""

    __tablename__ = "traslado_linea"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        UniqueConstraint("traslado_id", "producto_id"),
        _fk("traslado_id", "traslado"),
        _fk("producto_id", "producto"),
        CheckConstraint("cantidad_enviada >= 0", name="enviada_no_negativa"),
        CheckConstraint("cantidad_recibida >= 0", name="recibida_no_negativa"),
        CheckConstraint("char_length(motivo_cambio) <= 300", name="motivo_cambio_largo"),
        _INFO_RED,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    traslado_id: Mapped[UUID]
    producto_id: Mapped[UUID]
    cantidad_sugerida: Mapped[Decimal | None] = mapped_column(CANTIDAD)
    cantidad_enviada: Mapped[Decimal] = mapped_column(CANTIDAD)
    cantidad_recibida: Mapped[Decimal] = mapped_column(CANTIDAD, server_default=text("0"))
    costo_unitario_clp: Mapped[Decimal | None] = mapped_column(MONTO_CLP)
    motivo_cambio: Mapped[str | None] = mapped_column(Text)


class TrasladoRecepcion(BloqueEmpresa, BloqueAutoriaInsercion, Base):
    """Cuánto llegó de una línea y cuándo: lo recibido después de la última foto de stock todavía es tránsito."""

    __tablename__ = "traslado_recepcion"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        _fk("traslado_id", "traslado"),
        _fk("traslado_linea_id", "traslado_linea"),
        _fk("producto_id", "producto"),
        CheckConstraint("cantidad > 0", name="cantidad_positiva"),
        Index("ix_traslado_recepcion_empresa_id_traslado_id", "empresa_id", "traslado_id"),
        _INFO_RED,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    traslado_id: Mapped[UUID]
    traslado_linea_id: Mapped[UUID]
    producto_id: Mapped[UUID]
    fecha_recepcion: Mapped[date]
    cantidad: Mapped[Decimal] = mapped_column(CANTIDAD)
