"""Tablas del panel del fundador (B2) y de la red multisucursal (B8): `resumen_empresa`, `resultado_traslado` e
`integracion_plan_pago`. La migración `c5a8e2f71d43` las crea con su RLS."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import ARRAY, CheckConstraint, ForeignKey, ForeignKeyConstraint, Integer, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TIMESTAMP

from abasto_api.modelos.base import Base
from abasto_api.modelos.bloques import BloqueAutoriaEditable, BloqueEmpresa
from abasto_api.modelos.tipos import CANTIDAD, MONTO_CLP

_AHORA = text("now()")


def _fk(columna: str, tabla: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(["empresa_id", columna], [f"abasto.{tabla}.empresa_id", f"abasto.{tabla}.id"])


class ResumenEmpresa(Base):
    """Conteos y fechas de una empresa para el panel (06 RF-SEG-006): nunca nombres, códigos, cantidades ni montos."""

    __tablename__ = "resumen_empresa"
    __table_args__ = ({"info": {"modulo": "tecnicas"}},)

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
