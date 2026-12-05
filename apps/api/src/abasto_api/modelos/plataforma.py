"""Tablas de plataforma: `plan`, `configuracion_plataforma` y las raíces `usuario` y `empresa` (07 §3.4.1, RF-BD-010)."""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, Numeric, SmallInteger, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.dialects.postgresql import UUID as UUID_PG
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TIMESTAMP

from abasto_api.modelos.base import Base
from abasto_api.modelos.bloques import BloqueAutoriaEditable
from abasto_api.modelos.tipos import CORREO, MONTO_CLP, RUT

_UUID_AUTOMATICO = text("gen_random_uuid()")
_AHORA = text("now()")
_USUARIO_ACTUAL = text("app.usuario_actual()")


class Plan(Base):
    """Una fila por versión de un plan; de solo inserción. La vigente es la de mayor `vigente_desde` (RF-BD-020.CA3)."""

    __tablename__ = "plan"
    __table_args__ = (
        UniqueConstraint("codigo", "vigente_desde"),
        CheckConstraint("codigo IN ('gratis', 'prueba', 'una_sucursal', 'pago', 'corporativo')", name="codigo_valido"),
        CheckConstraint("limite_sucursales >= 1 AND limite_usuarios >= 1 AND limite_productos >= 1", name="limites_minimos"),
        CheckConstraint("ia_tope_mensual_usd >= 0", name="ia_tope_no_negativo"),
        # T2 de confianza (25-11-2026): los límites suaves de Gratis; NULL = sin límite (Premium y Corporativo).
        CheckConstraint("limite_proveedores IS NULL OR limite_proveedores >= 0", name="limite_proveedores_no_negativo"),
        CheckConstraint("limite_cargas_mes IS NULL OR limite_cargas_mes >= 0", name="limite_cargas_mes_no_negativo"),
        CheckConstraint(
            "limite_mensajes_abastin_mes IS NULL OR limite_mensajes_abastin_mes >= 0",
            name="limite_mensajes_abastin_mes_no_negativo",
        ),
        CheckConstraint("historial_meses IS NULL OR historial_meses >= 0", name="historial_meses_no_negativo"),
        {"info": {"modulo": "plataforma"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    codigo: Mapped[str] = mapped_column(Text)
    nombre: Mapped[str] = mapped_column(Text)
    limite_sucursales: Mapped[int] = mapped_column(Integer)
    limite_usuarios: Mapped[int] = mapped_column(Integer)
    limite_productos: Mapped[int] = mapped_column(Integer)
    ia_tope_mensual_usd: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    red_multisucursal: Mapped[bool]
    abastin_permanente: Mapped[bool]
    conectores: Mapped[bool]
    canales_mensajeria: Mapped[bool]
    cobro_en_linea: Mapped[bool]
    onboarding_conversacional: Mapped[bool]
    portal_b2b: Mapped[bool] = mapped_column(server_default=text("false"))
    limite_proveedores: Mapped[int | None] = mapped_column(Integer)
    limite_cargas_mes: Mapped[int | None] = mapped_column(Integer)
    limite_mensajes_abastin_mes: Mapped[int | None] = mapped_column(Integer)
    historial_meses: Mapped[int | None] = mapped_column(Integer)
    envio_pedidos_proveedor: Mapped[bool] = mapped_column(server_default=text("false"))
    avisos_externos: Mapped[bool] = mapped_column(server_default=text("false"))
    precio_mensual_clp: Mapped[Decimal | None] = mapped_column(MONTO_CLP)
    vigente_desde: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True))
    motivo: Mapped[str | None] = mapped_column(Text)
    # [AI] Autoría de solo inserción. La FK de `creado_por` a `usuario` la agregó B1 (decisión 2 del plan; T2-16).
    creado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)
    creado_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"), server_default=_USUARIO_ACTUAL)


class ConfiguracionPlataforma(Base):
    """Valores de las claves de nivel P de 00 §8; de solo inserción. El vigente es el de mayor `vigente_desde` <= now()."""

    __tablename__ = "configuracion_plataforma"
    __table_args__ = (UniqueConstraint("clave", "vigente_desde"), {"info": {"modulo": "plataforma"}})

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    clave: Mapped[str] = mapped_column(Text)
    valor: Mapped[Any] = mapped_column(JSONB)
    vigente_desde: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True))
    motivo: Mapped[str] = mapped_column(Text)
    creado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)
    creado_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"), server_default=_USUARIO_ACTUAL)


class Usuario(Base):
    """La persona que entra a Abasto. Puede estar en varias empresas, así que no lleva `empresa_id` (07 §3.4.1, RF-BD-006.CA5).

    `segundo_factor_restablecido_en` llega en B10 (revisión `d5f7b9c1e3a4`); `tiene_2fa` lo guarda Better Auth.
    Sin autoría (T2-15): su
    `actualizado_en` lo fija el espejo de Better Auth. `revision` solo sube si cambia `nombre` o `correo` (Tarea 10).
    """

    __tablename__ = "usuario"
    __table_args__ = (
        UniqueConstraint("auth_user_id"),
        UniqueConstraint("correo"),
        {"info": {"modulo": "plataforma"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    auth_user_id: Mapped[str] = mapped_column(Text)
    correo: Mapped[str] = mapped_column(CORREO)
    nombre: Mapped[str | None] = mapped_column(Text)
    es_super_admin: Mapped[bool] = mapped_column(server_default=text("false"))
    ultimo_acceso_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    terminos_version: Mapped[str | None] = mapped_column(Text)
    terminos_aceptados_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    # FK con `use_alter`: `usuario` y `empresa` se refieren entre sí (la revisión la agrega después de crear las dos).
    ultima_empresa_id: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.empresa.id", use_alter=True))
    creado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)
    actualizado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)
    eliminado_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    correo_cambiado_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    segundo_factor_restablecido_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    revision: Mapped[int] = mapped_column(server_default=text("1"))


class Empresa(BloqueAutoriaEditable, Base):
    """Raíz del aislamiento: su `id` es el `empresa_id` de las demás tablas (07 §3.4.1, RF-BD-010, RF-BD-006.CA2).

    `corrida_vigente_id` nace sin su FK compuesta a `corrida_motor`, que llega en B4 (decisión T2-2).
    """

    __tablename__ = "empresa"
    __table_args__ = (
        CheckConstraint("rubro IN ('distribuidora', 'ferreteria', 'repuestos', 'otro')", name="rubro_valido"),
        CheckConstraint("estado IN ('activa', 'suspendida', 'por_eliminar', 'eliminada')", name="estado_valido"),
        CheckConstraint(
            "motivo_suspension IN ('falta_de_pago', 'pedido_del_cliente', 'uso_indebido', 'otro')",
            name="motivo_suspension_valido",
        ),
        CheckConstraint(
            "sistema_ventas IN ('bsale', 'defontana', 'nubox', 'laudus', 'softland', 'random', 'manager', 'odoo', 'otro', "
            "'solo_excel')",
            name="sistema_ventas_valido",
        ),
        CheckConstraint("dolor_principal IN ('quiebres', 'sobrestock', 'tiempo_pedidos')", name="dolor_principal_valido"),
        CheckConstraint("origen_alta IN ('autoservicio', 'asistida')", name="origen_alta_valido"),
        CheckConstraint("estado_antes_de_eliminar IN ('activa', 'suspendida')", name="estado_antes_de_eliminar_valido"),
        CheckConstraint(
            "eliminacion_pedida_por_tipo IN ('administrador', 'super_admin')", name="eliminacion_pedida_por_tipo_valido"
        ),
        CheckConstraint("char_length(razon_social) BETWEEN 2 AND 120", name="razon_social_largo"),
        CheckConstraint("abastin_revision_hora BETWEEN 0 AND 23", name="abastin_revision_hora_valida"),
        CheckConstraint(
            "abastin_canal_aprobacion IN ('app', 'correo', 'whatsapp', 'teams')", name="abastin_canal_aprobacion_valido"
        ),
        CheckConstraint("abastin_monto_maximo_clp > 0", name="abastin_monto_maximo_positivo"),
        CheckConstraint("abastin_dias_revision <@ '{1,2,3,4,5,6,7}'::smallint[]", name="abastin_dias_revision_validos"),
        CheckConstraint(
            "encargado_reemplazo_id IS DISTINCT FROM encargado_compras_id OR encargado_reemplazo_id IS NULL",
            name="reemplazo_distinto",
        ),
        CheckConstraint("char_length(nombre_fantasia) BETWEEN 2 AND 80", name="nombre_fantasia_largo"),
        CheckConstraint("char_length(sistema_ventas_detalle) <= 80", name="sistema_ventas_detalle_largo"),
        CheckConstraint(
            "estado <> 'por_eliminar' OR (eliminacion_programada_en IS NOT NULL AND estado_antes_de_eliminar IS NOT NULL)",
            name="por_eliminar_completa",
        ),
        CheckConstraint(
            "eliminacion_programada_en IS NULL OR estado IN ('por_eliminar', 'eliminada')", name="programada_solo_por_eliminar"
        ),
        CheckConstraint("estado <> 'suspendida' OR motivo_suspension IS NOT NULL", name="suspendida_con_motivo"),
        CheckConstraint(
            "motivo_suspension IS DISTINCT FROM 'otro' OR motivo_suspension_texto IS NOT NULL", name="motivo_otro_con_texto"
        ),
        CheckConstraint("sistema_ventas_detalle IS NULL OR sistema_ventas = 'otro'", name="detalle_solo_con_otro"),
        CheckConstraint(
            "jsonb_typeof(fechas_especiales) = 'array' AND jsonb_array_length(fechas_especiales) <= 30",
            name="fechas_especiales_lista",
        ),
        CheckConstraint("jsonb_typeof(formato_oc_sistema) = 'object'", name="formato_oc_sistema_objeto"),
        Index("ix_empresa_estado", "estado"),
        Index("ix_empresa_ultima_actividad_en", "ultima_actividad_en"),
        Index("ix_empresa_rut", "rut", postgresql_where=text("estado <> 'eliminada'")),
        {"info": {"modulo": "plataforma"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    razon_social: Mapped[str | None] = mapped_column(Text)
    nombre_fantasia: Mapped[str] = mapped_column(Text)
    rut: Mapped[str | None] = mapped_column(RUT)
    rubro: Mapped[str | None] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(Text, server_default=text("'activa'"))
    motivo_suspension: Mapped[str | None] = mapped_column(Text)
    motivo_suspension_texto: Mapped[str | None] = mapped_column(Text)
    sistema_ventas: Mapped[str | None] = mapped_column(Text)
    sistema_ventas_detalle: Mapped[str | None] = mapped_column(Text)
    dolor_principal: Mapped[str | None] = mapped_column(Text)
    corrida_vigente_id: Mapped[UUID | None]
    ultima_actividad_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    origen_alta: Mapped[str] = mapped_column(Text, server_default=text("'autoservicio'"))
    suspendida_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    estado_antes_de_eliminar: Mapped[str | None] = mapped_column(Text)
    eliminacion_pedida_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    eliminacion_pedida_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    correo_oc_pausado_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    eliminacion_pedida_por_tipo: Mapped[str | None] = mapped_column(Text)
    eliminacion_programada_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    eliminada_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    eliminacion_filas: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    """Filas borradas por tabla mientras corre `empresa.eliminar` (07 RF-API-023): al terminar va a la auditoría."""
    eliminacion_cancelada_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    """La última vez que se canceló un borrado: la fija el disparador y de ella sale el aviso por correo, aunque la cola falle."""
    contrato_encargo_version: Mapped[str | None] = mapped_column(Text)
    contrato_encargo_aceptado_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    contrato_encargo_aceptado_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    abastin_revision_hora: Mapped[int | None] = mapped_column(SmallInteger, server_default=text("7"))
    """Hora de Santiago de la revisión diaria de Abasto (05 RF-ABA-140); nula = sin revisión automática."""
    abastin_revision_ultima_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    abastin_canal_aprobacion: Mapped[str] = mapped_column(Text, server_default=text("'app'"))
    """`app`, `correo` o `whatsapp`: por dónde llega el aviso de aprobación de las propuestas (05 §3.15.2)."""
    abastin_aprobadores: Mapped[list[UUID] | None] = mapped_column(ARRAY(UUID_PG(as_uuid=True)))
    """Quiénes reciben el aviso; nula = todas las personas con `ordenes_compra.aprobar`."""
    fechas_especiales: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)
    """El calendario de fechas especiales de la empresa, `[{nombre, mes, movil?}]`; nulo = el de Chile del motor."""
    abastin_monto_maximo_clp: Mapped[Decimal | None] = mapped_column(MONTO_CLP)
    abastin_dias_revision: Mapped[list[int]] = mapped_column(
        ARRAY(SmallInteger), server_default=text("'{1,2,3,4,5,6,7}'::smallint[]")
    )
    abastin_aprobacion_revision: Mapped[int] = mapped_column(Integer, server_default=text("1"))
    """La del `If-Match` de `PUT /abastin/aprobacion`; sube solo al guardar esa configuración."""
    formato_oc_sistema: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    """Cómo salen las OC «para tu sistema» (columnas, separador, fechas, decimales); nulo = los valores por defecto de Chile."""
    formato_oc_sistema_revision: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    """La del `If-Match` de `PUT /empresa/formato-oc`; sube solo al guardar ese formato."""
    encargado_compras_id: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    """A quién le habla primero Abasto (05 RF-ABA-150); nula = quien creó la empresa o el Administrador más antiguo."""
    encargado_reemplazo_id: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    """A quién más le escribe Abasto si el encargado no responde en el día; nula = nadie."""
