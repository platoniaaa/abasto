"""Tablas del prototipo del flujo de compra (nombres de 07; solo las columnas que el flujo necesita)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import (
    ARRAY,
    CheckConstraint,
    Computed,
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
from abasto_api.modelos.bloques import BloqueAutoriaEditable, BloqueAutoriaInsercion, BloqueBorradoLogico, BloqueEmpresa
from abasto_api.modelos.tipos import CANTIDAD, CORREO, DIAS_HABILES, FRACCION, MONTO_CLP, RUT

_UUID_AUTOMATICO = text("gen_random_uuid()")
_AHORA = text("now()")
_INFO = {"info": {"modulo": "compras"}}
_MAESTROS = {"info": {"modulo": "maestros"}}
_CARGAS = {"info": {"modulo": "cargas"}}
_MOTOR = {"info": {"modulo": "motor"}}


def _fk(columna: str, tabla: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(["empresa_id", columna], [f"abasto.{tabla}.empresa_id", f"abasto.{tabla}.id"])


class Proveedor(BloqueEmpresa, BloqueAutoriaEditable, BloqueBorradoLogico, Base):
    """Proveedor con su plazo en días corridos y el mínimo y múltiplo que valen para sus productos."""

    __tablename__ = "proveedor"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        CheckConstraint("plazo_declarado_dias_corridos >= 0", name="plazo_positivo"),
        CheckConstraint("moq_defecto >= 0", name="moq_no_negativo"),
        CheckConstraint("multiplo_defecto > 0", name="multiplo_positivo"),
        CheckConstraint("canal_pedido IN ('correo', 'whatsapp', 'portal')", name="canal_pedido_valido"),
        CheckConstraint("whatsapp_pedidos ~ '^\\+[1-9][0-9]{7,14}$'", name="whatsapp_pedidos_formato"),
        CheckConstraint("portal_url ~ '^https?://' AND char_length(portal_url) <= 500", name="portal_url_formato"),
        CheckConstraint("dias_pedido <@ '{1,2,3,4,5,6,7}'::smallint[]", name="dias_pedido_validos"),
        CheckConstraint("cada_dias_habiles > 0", name="cada_dias_habiles_positivo"),
        CheckConstraint("char_length(contacto_nombre) <= 120", name="contacto_nombre_largo"),
        CheckConstraint("char_length(contacto_telefono) <= 30", name="contacto_telefono_largo"),
        CheckConstraint("dias_despacho <@ '{1,2,3,4,5,6,7}'::smallint[]", name="dias_despacho_validos"),
        CheckConstraint("forma_envio IN ('despacho', 'retiro')", name="forma_envio_valida"),
        Index("uq_proveedor_codigo", "empresa_id", "codigo", unique=True, postgresql_where=text("eliminado_en IS NULL")),
        _MAESTROS,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    codigo: Mapped[str] = mapped_column(Text)
    nombre: Mapped[str] = mapped_column(Text)
    plazo_declarado_dias_corridos: Mapped[int]
    moq_defecto: Mapped[Decimal] = mapped_column(CANTIDAD, server_default=text("0"))
    multiplo_defecto: Mapped[Decimal] = mapped_column(CANTIDAD, server_default=text("1"))
    correo_pedidos: Mapped[str | None] = mapped_column(CORREO)
    canal_pedido: Mapped[str] = mapped_column(Text, server_default=text("'correo'"))
    """`correo`, `whatsapp` o `portal`: por dónde sale la OC aprobada (decisión del fundador del 18-11-2026)."""
    whatsapp_pedidos: Mapped[str | None] = mapped_column(Text)
    portal_url: Mapped[str | None] = mapped_column(Text)
    monto_minimo_clp: Mapped[Decimal] = mapped_column(MONTO_CLP, server_default=text("0"))
    monto_minimo_respondido: Mapped[bool] = mapped_column(server_default=text("false"))
    """Alguien dijo el monto mínimo, aunque sea 0 («sin monto mínimo»); sin esto, 0 es el valor de partida (confianza T3)."""
    costo_flete_clp: Mapped[Decimal | None] = mapped_column(
        MONTO_CLP, comment="Costo de pedir: flete o costo de ir a buscar, por pedido. Lo ingresa la persona."
    )
    """«Costo de pedir»: flete o lo que cuesta ir a buscarlo, por pedido. Lo ingresa la persona (confianza T3)."""
    dias_pedido: Mapped[list[int] | None] = mapped_column(ARRAY(SmallInteger))
    """Días de la semana en que toma pedidos, ISO (1 = lunes): R y E de 03 RF-MOT-013."""
    cada_dias_habiles: Mapped[Decimal | None] = mapped_column(DIAS_HABILES)
    es_importado: Mapped[bool] = mapped_column(server_default=text("false"))
    contacto_nombre: Mapped[str | None] = mapped_column(Text)
    contacto_telefono: Mapped[str | None] = mapped_column(Text)
    dias_despacho: Mapped[list[int] | None] = mapped_column(ARRAY(SmallInteger))
    """Días ISO en que despacha (1 = lunes). Solo informativo en la ficha (confianza T3)."""
    forma_envio: Mapped[str | None] = mapped_column(Text)
    """`despacho` (lo traen) o `retiro` (lo vas a buscar)."""
    rut: Mapped[str | None] = mapped_column(RUT)
    """El RUT del proveedor (opcional): sale en las OC «para tu sistema»."""


class Producto(BloqueEmpresa, BloqueAutoriaEditable, BloqueBorradoLogico, Base):
    """Producto de la empresa; el costo es por unidad base, en CLP sin IVA."""

    __tablename__ = "producto"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        CheckConstraint("costo_unitario_clp >= 0", name="costo_no_negativo"),
        CheckConstraint(
            "estado_ciclo_vida IN ('activo', 'descontinuado', 'liquidacion', 'reemplazado', 'solo_a_pedido')",
            name="estado_ciclo_vida_valido",
        ),
        CheckConstraint("precio_venta_clp >= 0", name="precio_no_negativo"),
        CheckConstraint("piso >= 0", name="piso_no_negativo"),
        CheckConstraint("vida_util_dias_corridos > 0", name="vida_util_positiva"),
        CheckConstraint("meses_alta <@ '{1,2,3,4,5,6,7,8,9,10,11,12}'::smallint[]", name="meses_alta_validos"),
        CheckConstraint("factor_alta_declarado BETWEEN 1.1 AND 10", name="factor_alta_declarado_rango"),
        CheckConstraint(
            "cardinality(fechas_alta) <= 30 AND array_position(fechas_alta, NULL) IS NULL", name="fechas_alta_validas"
        ),
        Index("uq_producto_codigo", "empresa_id", "codigo", unique=True, postgresql_where=text("eliminado_en IS NULL")),
        Index("ix_producto_empresa_id_codigo_normalizado", "empresa_id", "codigo_normalizado"),
        _MAESTROS,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    codigo: Mapped[str] = mapped_column(Text)
    codigo_normalizado: Mapped[str] = mapped_column(Text, Computed("upper(btrim(codigo))", persisted=True))
    descripcion: Mapped[str | None] = mapped_column(Text)
    unidad_base: Mapped[str] = mapped_column(Text, server_default=text("'unidad'"))
    costo_unitario_clp: Mapped[Decimal | None] = mapped_column(MONTO_CLP)
    es_critico: Mapped[bool] = mapped_column(server_default=text("false"))
    estado_ciclo_vida: Mapped[str] = mapped_column(Text, server_default=text("'activo'"))
    es_estacional_declarado: Mapped[bool] = mapped_column(server_default=text("false"))
    es_fraccionable: Mapped[bool] = mapped_column(server_default=text("false"))
    es_kit_virtual: Mapped[bool] = mapped_column(server_default=text("false"))
    es_importado: Mapped[bool] = mapped_column(server_default=text("false"))
    precio_venta_clp: Mapped[Decimal | None] = mapped_column(MONTO_CLP)
    venta_mensual_esperada: Mapped[Decimal | None] = mapped_column(CANTIDAD)
    piso: Mapped[Decimal | None] = mapped_column(CANTIDAD)
    vida_util_dias_corridos: Mapped[int | None] = mapped_column(Integer)
    meses_alta: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger), server_default=text("'{}'"))
    """Meses fuertes (1 a 12) de un producto que se vende todo el año (spec 2026-11-27-temporadas)."""
    fechas_alta: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'"))
    """Fechas especiales marcadas, por nombre: el motor las busca en el calendario vigente (siguen a la fecha si se mueve)."""
    factor_alta_declarado: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    """Cuántas veces más vende en un mes fuerte, si la persona lo dijo; el motor lo usa sin 12 meses para medirlo."""


class ProductoProveedor(BloqueEmpresa, BloqueAutoriaEditable, BloqueBorradoLogico, Base):
    """El proveedor principal de un producto. `moq` o `multiplo` nulos toman el valor del proveedor."""

    __tablename__ = "producto_proveedor"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        _fk("producto_id", "producto"),
        _fk("proveedor_id", "proveedor"),
        CheckConstraint("moq >= 0", name="moq_no_negativo"),
        CheckConstraint("multiplo > 0", name="multiplo_positivo"),
        CheckConstraint("factor > 0", name="factor_positivo"),
        CheckConstraint(
            "length(codigo_proveedor) BETWEEN 1 AND 60 AND codigo_proveedor = btrim(codigo_proveedor)",
            name="codigo_proveedor_formato",
        ),
        Index(
            "uq_producto_proveedor_principal",
            "empresa_id",
            "producto_id",
            unique=True,
            postgresql_where=text("es_principal AND eliminado_en IS NULL"),
        ),
        Index("ix_producto_proveedor_empresa_id_proveedor_id", "empresa_id", "proveedor_id"),
        _MAESTROS,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    producto_id: Mapped[UUID]
    proveedor_id: Mapped[UUID]
    moq: Mapped[Decimal | None] = mapped_column(CANTIDAD)
    multiplo: Mapped[Decimal | None] = mapped_column(CANTIDAD)
    es_principal: Mapped[bool] = mapped_column(server_default=text("true"))
    factor: Mapped[Decimal | None] = mapped_column(CANTIDAD)
    unidad_compra: Mapped[str | None] = mapped_column(Text)
    costo_compra_clp: Mapped[Decimal | None] = mapped_column(MONTO_CLP)
    codigo_proveedor: Mapped[str | None] = mapped_column(Text)
    """El código del producto en el proveedor (02 RF-DAT-014): sale en las OC «para tu sistema»."""


class Venta(BloqueEmpresa, Base):
    """Unidades vendidas por día, con su signo: una devolución va en negativo."""

    __tablename__ = "venta"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        _fk("sucursal_id", "sucursal"),
        _fk("producto_id", "producto"),
        Index("ix_venta_empresa_id_sucursal_id_producto_id_fecha", "empresa_id", "sucursal_id", "producto_id", "fecha"),
        Index("ix_venta_empresa_id_fecha", "empresa_id", "fecha"),
        _CARGAS,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    sucursal_id: Mapped[UUID]
    producto_id: Mapped[UUID]
    fecha: Mapped[date]
    cantidad: Mapped[Decimal] = mapped_column(CANTIDAD)
    creado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)
    es_venta_especial: Mapped[bool] = mapped_column(server_default=text("false"))
    granularidad: Mapped[str] = mapped_column(Text, server_default=text("'dia'"))
    """`dia` o `mes` (una venta mensual repartida en los días del mes, 02 §3.4.1)."""


class FotoStock(BloqueEmpresa, Base):
    """Stock al cierre de `fecha_datos`; puede ser negativo tal como llega."""

    __tablename__ = "foto_stock"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        UniqueConstraint("empresa_id", "sucursal_id", "producto_id", "fecha_datos"),
        Index("ix_foto_stock_empresa_id_fecha_datos", "empresa_id", "fecha_datos"),
        _fk("sucursal_id", "sucursal"),
        _fk("producto_id", "producto"),
        _CARGAS,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    sucursal_id: Mapped[UUID]
    producto_id: Mapped[UUID]
    fecha_datos: Mapped[date]
    stock_fisico: Mapped[Decimal] = mapped_column(CANTIDAD)
    creado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)


class CorridaMotor(BloqueEmpresa, BloqueAutoriaInsercion, Base):
    """Un cálculo: la fecha de corte y los parámetros elegidos. La vigente es la última."""

    __tablename__ = "corrida_motor"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        Index("ix_corrida_motor_empresa_id_creado_en", "empresa_id", "creado_en"),
        _MOTOR,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    fecha_corte: Mapped[date]
    dias_ventana: Mapped[int]
    nivel_servicio: Mapped[Decimal] = mapped_column(FRACCION)
    dias_recientes: Mapped[int]
    dias_cobertura: Mapped[int]
    configuracion_version: Mapped[int | None]
    """La versión de `configuracion_motor` que usó (03 RF-MOT-140.CA5)."""


class ResultadoMotor(BloqueEmpresa, Base):
    """Lo que el cálculo dijo de un producto × sucursal, con los números de su explicación."""

    __tablename__ = "resultado_motor"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        UniqueConstraint("corrida_id", "producto_id", "sucursal_id"),
        _fk("corrida_id", "corrida_motor"),
        _fk("producto_id", "producto"),
        _fk("sucursal_id", "sucursal"),
        _fk("proveedor_id", "proveedor"),
        CheckConstraint("banda_historia IN ('sin_datos', 'rojo', 'amarillo', 'verde')", name="banda_historia"),
        CheckConstraint("tope_aplicado IN ('mes_mayor', 'cobertura')", name="tope_aplicado"),
        _MOTOR,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    corrida_id: Mapped[UUID]
    producto_id: Mapped[UUID]
    sucursal_id: Mapped[UUID]
    proveedor_id: Mapped[UUID | None]
    dd: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    sigma: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    plazo_dias_corridos: Mapped[int | None]
    stock_fisico: Mapped[Decimal | None] = mapped_column(CANTIDAD)
    transito: Mapped[Decimal] = mapped_column(CANTIDAD)
    posicion_inventario: Mapped[Decimal] = mapped_column(CANTIDAD)
    stock_seguridad: Mapped[Decimal] = mapped_column(CANTIDAD)
    punto_pedido: Mapped[Decimal | None] = mapped_column(CANTIDAD)
    nivel_objetivo: Mapped[Decimal] = mapped_column(CANTIDAD)
    q_bruta: Mapped[Decimal] = mapped_column(CANTIDAD)
    sugerido: Mapped[Decimal] = mapped_column(CANTIDAD)
    moq: Mapped[Decimal] = mapped_column(CANTIDAD)
    multiplo: Mapped[Decimal] = mapped_column(CANTIDAD)
    costo_unitario_clp: Mapped[Decimal | None] = mapped_column(MONTO_CLP)
    es_riesgo_quiebre: Mapped[bool]
    dias_para_agotar: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    exceso: Mapped[Decimal] = mapped_column(CANTIDAD)
    motivo: Mapped[str] = mapped_column(Text)
    explicacion: Mapped[list[str]] = mapped_column(ARRAY(Text))
    plazo_dias_habiles: Mapped[Decimal | None] = mapped_column(DIAS_HABILES)
    fuente_plazo: Mapped[str | None] = mapped_column(Text)
    revision_dias_habiles: Mapped[Decimal | None] = mapped_column(DIAS_HABILES)
    espera_dias_habiles: Mapped[Decimal | None] = mapped_column(DIAS_HABILES)
    proximo_dia_pedido: Mapped[date | None]
    clase_frecuencia: Mapped[str | None] = mapped_column(Text)
    clase_valor: Mapped[str | None] = mapped_column(Text)
    patron_demanda: Mapped[str | None] = mapped_column(Text)
    semaforo: Mapped[str | None] = mapped_column(Text)
    es_referencial: Mapped[bool] = mapped_column(server_default=text("false"))
    paso_arbol: Mapped[int | None] = mapped_column(SmallInteger)
    modo: Mapped[str | None] = mapped_column(Text)
    variante: Mapped[str | None] = mapped_column(Text)
    origen_politica: Mapped[str | None] = mapped_column(Text)
    csl_objetivo: Mapped[Decimal | None] = mapped_column(FRACCION)
    factor_seguridad: Mapped[Decimal | None] = mapped_column(Numeric(6, 3))
    distribucion: Mapped[str | None] = mapped_column(Text)
    quiebres_esperados_anio: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    fill_rate_estimado: Mapped[Decimal | None] = mapped_column(FRACCION)
    sugerido_unidades_compra: Mapped[Decimal | None] = mapped_column(CANTIDAD)
    factor_compra: Mapped[Decimal | None] = mapped_column(CANTIDAD)
    unidad_compra: Mapped[str | None] = mapped_column(Text)
    redondeo_aplicado: Mapped[str | None] = mapped_column(Text)
    cantidad_relleno: Mapped[Decimal] = mapped_column(CANTIDAD, server_default=text("0"))
    motivos: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'"))
    banderas: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'"))
    explicacion_pasos: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default=text("'[]'"))
    temporada_alta: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    """Los meses fuertes de la fila (aplicados, candidatos y preguntas para Abasto); nula sin nada que decir."""
    banda_historia: Mapped[str | None] = mapped_column(Text)
    """Historia mínima (confianza T1): `sin_datos`, `rojo`, `amarillo` o `verde`; nula en corridas anteriores."""
    historia_meses: Mapped[int | None] = mapped_column(SmallInteger)
    historia_dias_corridos: Mapped[int | None]
    semaforo_motivos: Mapped[list[str] | None] = mapped_column(ARRAY(Text))
    tope_aplicado: Mapped[str | None] = mapped_column(Text)
    """El tope de seguridad que recortó la cantidad: `mes_mayor` o `cobertura`."""
    tope_unidades: Mapped[Decimal | None] = mapped_column(CANTIDAD)
    """El menor de los topes de la fila; un ajuste manual sobre él muestra TOPE_SUPERADO_POR_TI."""


class AjusteManual(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """La cantidad que la persona pone en lugar de la sugerida, con su motivo."""

    __tablename__ = "ajuste_manual"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        UniqueConstraint("resultado_motor_id"),
        _fk("resultado_motor_id", "resultado_motor"),
        CheckConstraint("cantidad >= 0", name="cantidad_no_negativa"),
        CheckConstraint("motivo IS NULL OR btrim(motivo) <> ''", name="motivo_con_texto"),
        _MOTOR,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    resultado_motor_id: Mapped[UUID]
    cantidad: Mapped[Decimal] = mapped_column(CANTIDAD)
    motivo: Mapped[str | None] = mapped_column(Text)
    """Opcional desde el bloque 4 («flexibilidad»): subir o bajar lo sugerido no pide motivo."""


class Onboarding(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """El arranque guiado de la empresa: una fila por empresa con las respuestas confirmadas (05 RF-ABA-012)."""

    __tablename__ = "onboarding"
    __table_args__ = (
        UniqueConstraint("empresa_id"),
        UniqueConstraint("empresa_id", "id"),
        CheckConstraint("estado IN ('no_iniciado', 'en_curso', 'completado', 'omitido', 'no_aplica')", name="estado_valido"),
        {"info": {"modulo": "abastin"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    estado: Mapped[str] = mapped_column(Text, server_default=text("'no_iniciado'"))
    respuestas: Mapped[dict[str, object]] = mapped_column(JSONB, server_default=text("'{}'"))


class OrdenCompra(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """Orden de compra a un proveedor para una sucursal."""

    __tablename__ = "orden_compra"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        UniqueConstraint("empresa_id", "numero"),
        _fk("proveedor_id", "proveedor"),
        _fk("sucursal_destino_id", "sucursal"),
        _fk("corrida_id", "corrida_motor"),
        CheckConstraint(
            "estado IN ('borrador', 'por_aprobar', 'aprobada', 'enviada', 'recepcion_parcial', 'cerrada', "
            "'cerrada_con_faltante', "
            "'anulada')",
            name="estado_valido",
        ),
        CheckConstraint("medio_envio IN ('pdf', 'excel', 'correo', 'externo', 'whatsapp', 'portal')", name="medio_envio_valido"),
        CheckConstraint(
            "(proveedor_confirmada_en IS NULL) = (proveedor_fecha_entrega IS NULL)", name="proveedor_confirmacion_completa"
        ),
        CheckConstraint("proveedor_despachada_en IS NULL OR proveedor_confirmada_en IS NOT NULL", name="despacho_tras_confirmar"),
        CheckConstraint("origen IN ('abasto', 'abastin', 'externa')", name="origen_valido"),
        CheckConstraint("correo_estado IN ('pendiente', 'enviado', 'fallido', 'rebotado')", name="correo_estado_valido"),
        CheckConstraint("char_length(seguimiento_nota) <= 500", name="seguimiento_nota_largo"),
        CheckConstraint(
            "(aprobacion_token_hash IS NULL) = (aprobacion_token_vence_en IS NULL)", name="aprobacion_token_completo"
        ),
        Index(
            "ux_orden_compra_aprobacion_token_hash",
            "aprobacion_token_hash",
            unique=True,
            postgresql_where=text("aprobacion_token_hash IS NOT NULL"),
        ),
        Index("ix_orden_compra_empresa_id_estado", "empresa_id", "estado"),
        Index("ix_orden_compra_empresa_id_origen_estado", "empresa_id", "origen", "estado"),
        Index("ix_orden_compra_empresa_id_proveedor_id_estado", "empresa_id", "proveedor_id", "estado"),
        Index("ix_orden_compra_empresa_id_sucursal_destino_id_estado", "empresa_id", "sucursal_destino_id", "estado"),
        _INFO,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    numero: Mapped[int]
    proveedor_id: Mapped[UUID]
    sucursal_destino_id: Mapped[UUID]
    estado: Mapped[str] = mapped_column(Text, server_default=text("'borrador'"))
    corrida_id: Mapped[UUID | None]
    monto_total_clp: Mapped[Decimal] = mapped_column(MONTO_CLP, server_default=text("0"))
    fecha_envio: Mapped[date | None]
    enviada_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    enviada_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    medio_envio: Mapped[str | None] = mapped_column(Text)
    aprobada_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    aprobada_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    cerrada_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    motivo_rechazo: Mapped[str | None] = mapped_column(Text)
    motivo_cierre_texto: Mapped[str | None] = mapped_column(Text)
    origen: Mapped[str] = mapped_column(Text, server_default=text("'abasto'"))
    """`abastin` si la propuso la revisión diaria de Abasto (05 RF-ABA-140)."""
    correo_para: Mapped[str | None] = mapped_column(CORREO)
    correo_estado: Mapped[str | None] = mapped_column(Text)
    es_atrasada: Mapped[bool] = mapped_column(server_default=text("false"))
    seguimiento_nota: Mapped[str | None] = mapped_column(Text)
    seguimiento_enviado_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    aprobacion_token_hash: Mapped[str | None] = mapped_column(Text)
    """SHA-256 del enlace de aprobación de un solo uso (05 §3.15.2); nunca el token."""
    aprobacion_token_vence_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    proveedor_enlace_hash: Mapped[str | None] = mapped_column(Text)
    """SHA-256 del nonce del último enlace firmado que recibió el proveedor; nunca el enlace."""
    proveedor_confirmada_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    proveedor_fecha_entrega: Mapped[date | None]
    proveedor_despachada_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    portal_cargada_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))


class OrdenCompraLinea(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """Línea de una orden; `motivo_cambio` copia el motivo del ajuste si la cantidad difiere de la sugerida."""

    __tablename__ = "orden_compra_linea"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        UniqueConstraint("orden_compra_id", "producto_id", "tipo_linea"),
        _fk("orden_compra_id", "orden_compra"),
        _fk("producto_id", "producto"),
        _fk("resultado_motor_id", "resultado_motor"),
        Index("ix_orden_compra_linea_empresa_id_resultado_motor_id", "empresa_id", "resultado_motor_id"),
        CheckConstraint("cantidad >= 0", name="cantidad_no_negativa"),
        CheckConstraint("costo_unitario_clp >= 0", name="costo_no_negativo"),
        CheckConstraint("cantidad_recibida >= 0", name="recibida_no_negativa"),
        CheckConstraint(
            "cantidad_cancelada >= 0 AND cantidad_cancelada <= greatest(0, cantidad - cantidad_recibida)",
            name="cancelada_dentro_del_saldo",
        ),
        CheckConstraint("tipo_linea IN ('reposicion', 'calzada', 'pedido_sucursal')", name="tipo_linea_valido"),
        _INFO,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    orden_compra_id: Mapped[UUID]
    producto_id: Mapped[UUID]
    cantidad: Mapped[Decimal] = mapped_column(CANTIDAD)
    costo_unitario_clp: Mapped[Decimal] = mapped_column(MONTO_CLP)
    monto_linea_clp: Mapped[Decimal] = mapped_column(
        MONTO_CLP, Computed("round(cantidad * costo_unitario_clp, 4)", persisted=True)
    )
    cantidad_sugerida: Mapped[Decimal | None] = mapped_column(CANTIDAD)
    resultado_motor_id: Mapped[UUID | None]
    motivo_cambio: Mapped[str | None] = mapped_column(Text)
    provisional_entendida: Mapped[bool] = mapped_column(server_default=text("false"))
    """La persona marcó «Entiendo que es provisional» para una sugerencia referencial (confianza T1)."""
    cantidad_recibida: Mapped[Decimal] = mapped_column(CANTIDAD, server_default=text("0"))
    cantidad_cancelada: Mapped[Decimal] = mapped_column(CANTIDAD, server_default=text("0"))
    saldo: Mapped[Decimal] = mapped_column(
        CANTIDAD, Computed("greatest(0, cantidad - cantidad_recibida - cantidad_cancelada)", persisted=True)
    )
    fecha_esperada: Mapped[date | None]
    es_atrasada: Mapped[bool] = mapped_column(server_default=text("false"))
    tipo_linea: Mapped[str] = mapped_column(Text, server_default=text("'reposicion'"))
    """`reposicion` (lo que sugiere el motor), `calzada` (para un pedido de un cliente) o `pedido_sucursal`."""


class CompraCalzada(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """Compra contra un pedido confirmado de un cliente: va a la OC como línea `calzada` y queda comprometida para él."""

    __tablename__ = "compra_calzada"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        _fk("sucursal_id", "sucursal"),
        _fk("producto_id", "producto"),
        _fk("orden_compra_linea_id", "orden_compra_linea"),
        CheckConstraint("cantidad > 0", name="cantidad_positiva"),
        CheckConstraint("char_length(btrim(referencia_cliente)) BETWEEN 1 AND 120", name="referencia_largo"),
        CheckConstraint("char_length(nota) <= 300", name="nota_largo"),
        CheckConstraint("estado IN ('pendiente', 'en_orden', 'entregada', 'anulada')", name="estado_valido"),
        CheckConstraint("estado <> 'en_orden' OR orden_compra_linea_id IS NOT NULL", name="linea_si_en_orden"),
        CheckConstraint("(estado = 'entregada') = (fecha_entrega IS NOT NULL)", name="entregada_con_fecha"),
        Index("ix_compra_calzada_empresa_id_estado", "empresa_id", "estado"),
        Index("ix_compra_calzada_empresa_id_orden_compra_linea_id", "empresa_id", "orden_compra_linea_id"),
        _INFO,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    sucursal_id: Mapped[UUID]
    producto_id: Mapped[UUID]
    cantidad: Mapped[Decimal] = mapped_column(CANTIDAD)
    referencia_cliente: Mapped[str] = mapped_column(Text)
    """Texto libre (ej. N° de cotización); nunca se pide un dato personal."""
    necesita_para: Mapped[date]
    estado: Mapped[str] = mapped_column(Text, server_default=text("'pendiente'"))
    orden_compra_linea_id: Mapped[UUID | None]
    fecha_entrega: Mapped[date | None]
    nota: Mapped[str | None] = mapped_column(Text)


class SolicitudSucursal(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """Lo que un Encargado pide para su sucursal; el Comprador lo acepta, lo ajusta o lo rechaza en el borrador de la OC."""

    __tablename__ = "solicitud_sucursal"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        _fk("sucursal_id", "sucursal"),
        _fk("producto_id", "producto"),
        _fk("orden_compra_linea_id", "orden_compra_linea"),
        CheckConstraint("cantidad > 0", name="cantidad_positiva"),
        CheckConstraint("producto_id IS NOT NULL OR btrim(coalesce(texto_producto, '')) <> ''", name="producto_o_texto"),
        CheckConstraint("char_length(texto_producto) <= 200", name="texto_producto_largo"),
        CheckConstraint("char_length(btrim(motivo)) BETWEEN 1 AND 300", name="motivo_largo"),
        CheckConstraint("char_length(respuesta) <= 300", name="respuesta_largo"),
        CheckConstraint("estado IN ('pendiente', 'aceptada', 'rechazada')", name="estado_valido"),
        Index("ix_solicitud_sucursal_empresa_id_estado", "empresa_id", "estado"),
        Index("ix_solicitud_sucursal_empresa_id_orden_compra_linea_id", "empresa_id", "orden_compra_linea_id"),
        _INFO,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    sucursal_id: Mapped[UUID]
    producto_id: Mapped[UUID | None]
    texto_producto: Mapped[str | None] = mapped_column(Text)
    """Un producto que no está en el catálogo, descrito por el Encargado para que el Comprador lo cree."""
    cantidad: Mapped[Decimal] = mapped_column(CANTIDAD)
    motivo: Mapped[str] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(Text, server_default=text("'pendiente'"))
    respuesta: Mapped[str | None] = mapped_column(Text)
    resuelta_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    resuelta_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    orden_compra_linea_id: Mapped[UUID | None]


class Recepcion(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """Mercadería que llegó de una OC enviada, en la sucursal de destino (07 RF-BD-014)."""

    __tablename__ = "recepcion"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        _fk("orden_compra_id", "orden_compra"),
        _fk("sucursal_id", "sucursal"),
        CheckConstraint("origen IN ('marcada', 'inferida_confirmada', 'carga')", name="origen_valido"),
        Index("ix_recepcion_empresa_id_orden_compra_id", "empresa_id", "orden_compra_id"),
        Index("ix_recepcion_empresa_id_sucursal_id_fecha_recepcion", "empresa_id", "sucursal_id", "fecha_recepcion"),
        _INFO,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    orden_compra_id: Mapped[UUID]
    sucursal_id: Mapped[UUID]
    fecha_recepcion: Mapped[date]
    origen: Mapped[str] = mapped_column(Text, server_default=text("'marcada'"))
    registrada_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    numero_documento: Mapped[str | None] = mapped_column(Text)


class OrdenCompraPreguntaRecepcion(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """La pregunta diaria «¿Llegó el pedido?» de una OC en camino (04 RF-COM-035): la serie de avisos y la última respuesta."""

    __tablename__ = "orden_compra_pregunta_recepcion"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        UniqueConstraint("empresa_id", "orden_compra_id"),
        ForeignKeyConstraint(
            ["empresa_id", "orden_compra_id"],
            ["abasto.orden_compra.empresa_id", "abasto.orden_compra.id"],
            ondelete="CASCADE",
        ),
        _fk("sucursal_id", "sucursal"),
        CheckConstraint("avisos_enviados >= 0", name="avisos_enviados_no_negativo"),
        CheckConstraint(
            "ultima_respuesta IS NULL OR ultima_respuesta IN ('completo', 'parcial', 'no_llego')", name="ultima_respuesta_valida"
        ),
        Index("ix_orden_compra_pregunta_recepcion_empresa_id_sucursal_id", "empresa_id", "sucursal_id"),
        _INFO,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    orden_compra_id: Mapped[UUID]
    sucursal_id: Mapped[UUID]
    primera_pregunta_dia: Mapped[date | None]
    ultimo_aviso_dia: Mapped[date | None]
    avisos_enviados: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    preguntar_desde: Mapped[date | None]
    fecha_nueva: Mapped[date | None]
    ultima_respuesta: Mapped[str | None] = mapped_column(Text)
    respondida_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    respondida_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))


class RecepcionLinea(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """Cuánto llegó de una línea de la OC; el disparador suma estas cantidades en `orden_compra_linea.cantidad_recibida`."""

    __tablename__ = "recepcion_linea"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        UniqueConstraint("recepcion_id", "orden_compra_linea_id"),
        _fk("recepcion_id", "recepcion"),
        _fk("orden_compra_linea_id", "orden_compra_linea"),
        _fk("producto_id", "producto"),
        CheckConstraint("cantidad > 0", name="cantidad_positiva"),
        _INFO,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    recepcion_id: Mapped[UUID]
    orden_compra_linea_id: Mapped[UUID]
    producto_id: Mapped[UUID]
    cantidad: Mapped[Decimal] = mapped_column(CANTIDAD)
