"""Cobro mensual por transferencia y su mora (docs/superpowers/specs/2026-11-27-cobro.md).

El fundador todavía no define el precio: todo es la clave `cobro_mensual` de `configuracion_plataforma`, que no se siembra. Sin
ella, o sin un monto mayor que cero para algún plan, el cobro está **apagado**: no se emite nada, no sale ningún correo de cobro y
nadie ve avisos de pago. La mora se calcula (no se guarda) y solo cambia los avisos: nunca borra ni bloquea datos, y la
suspensión sigue siendo una decisión manual del fundador (01 RF-PLAT-202.CA3).

Los montos van en pesos enteros, netos: el IVA llega con la factura electrónica (E4), así que los textos dicen «+ IVA».
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Final
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api import planes
from abasto_api.auditoria.acciones import Accion
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.correo.plantillas import ZONA_SANTIAGO
from abasto_api.correo.programacion import fecha_local
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.revision_fila import comprobar_revision

CLAVE: Final = "cobro_mensual"
PLANES_COBRABLES: Final = ("una_sucursal", "pago", "corporativo")
MONTO_MAXIMO_CLP: Final = 10_000_000
DIAS_PARA_PAGAR: Final = 10
DIAS_MORA: Final = 15
DIAS_DEL_PRIMER_PAGO: Final = 30
"""Lo que cubre la primera transferencia de un plan mensual (lo dice el correo `pago_recibido`)."""
_MESES: Final = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)
ESTADOS_ATRASADOS: Final = frozenset({"vencido", "en_mora", "para_suspender"})


@dataclass(frozen=True)
class ConfiguracionCobro:
    """La clave `cobro_mensual` leída con sus valores por defecto. `encendido` es la regla de oro."""

    montos_clp: Mapping[str, int | None] = field(default_factory=dict)
    descuento_pct: Decimal = Decimal(0)
    dias_para_pagar: int = DIAS_PARA_PAGAR
    dias_mora: int = DIAS_MORA
    dias_aviso_suspension: int | None = None
    primer_periodo: date | None = None

    @property
    def hay_montos(self) -> bool:
        return any((m or 0) > 0 for m in self.montos_clp.values())

    @property
    def encendido(self) -> bool:
        return self.hay_montos and self.primer_periodo is not None

    def como_valor(self) -> dict[str, Any]:
        return {
            "montos_clp": {plan: self.montos_clp.get(plan) for plan in PLANES_COBRABLES},
            "descuento_pct": float(self.descuento_pct),
            "dias_para_pagar": self.dias_para_pagar,
            "dias_mora": self.dias_mora,
            "dias_aviso_suspension": self.dias_aviso_suspension,
            "primer_periodo": None if self.primer_periodo is None else self.primer_periodo.strftime("%Y-%m"),
        }


def _periodo_de_texto(valor: object) -> date | None:
    if not isinstance(valor, str):
        return None
    try:
        anio, mes = (int(p) for p in valor.split("-"))
        return date(anio, mes, 1)
    except ValueError:
        return None


def desde_valor(valor: Mapping[str, Any] | None) -> ConfiguracionCobro:
    """La configuración de un valor guardado. Lo que no se reconoce queda en su valor por defecto (o apagado)."""
    if not isinstance(valor, Mapping):
        return ConfiguracionCobro()
    montos_crudos = valor.get("montos_clp") if isinstance(valor.get("montos_clp"), Mapping) else {}
    montos = {
        plan: (int(m) if isinstance(m, int | float) and not isinstance(m, bool) else None)
        for plan, m in dict(montos_crudos or {}).items()
        if plan in PLANES_COBRABLES
    }
    suspension = valor.get("dias_aviso_suspension")
    return ConfiguracionCobro(
        montos_clp=montos,
        descuento_pct=Decimal(str(valor.get("descuento_pct") or 0)),
        dias_para_pagar=int(valor.get("dias_para_pagar") or DIAS_PARA_PAGAR),
        dias_mora=int(valor.get("dias_mora") or DIAS_MORA),
        dias_aviso_suspension=None if suspension is None else int(suspension),
        primer_periodo=_periodo_de_texto(valor.get("primer_periodo")),
    )


_VIGENTE = text("SELECT app.configuracion_vigente(:clave)")


async def configuracion(sesion: AsyncSession) -> ConfiguracionCobro:
    return desde_valor((await sesion.execute(_VIGENTE, {"clave": CLAVE})).scalar())


def monto_de_empresa(
    cfg: ConfiguracionCobro, plan_codigo: str, precio_acordado_clp: Decimal | int | None
) -> tuple[int, int] | None:
    """`(monto de lista, monto con descuento)` en pesos, o `None` si a esa empresa no se le cobra.

    Primero el plan: si su monto en `montos_clp` es nulo o 0, ese plan **no se cobra**, aunque la empresa tenga un precio
    acordado (así encender el cobro de un plan no le cobra sin querer a los clientes de otro). Con el plan encendido, manda el
    `precio_acordado_clp` de la empresa si lo tiene (0 = un piloto, no se cobra); si no, el monto del plan. Si el descuento
    deja el monto en $0, tampoco se cobra: nunca se emite un cobro de $0.
    """
    if not cfg.encendido or plan_codigo not in PLANES_COBRABLES:
        return None
    del_plan = cfg.montos_clp.get(plan_codigo)
    if del_plan is None or del_plan <= 0:
        return None
    lista = int(precio_acordado_clp) if precio_acordado_clp is not None else del_plan
    if lista <= 0:
        return None
    neto = int((Decimal(lista) * (Decimal(100) - cfg.descuento_pct) / Decimal(100)).quantize(Decimal(1), ROUND_HALF_UP))
    if neto <= 0:
        return None
    return lista, neto


def estado_mora(vence_el: date, hoy: date, cfg: ConfiguracionCobro) -> str:
    """De un cobro pendiente: `por_pagar`, `vencido`, `en_mora` o `para_suspender` (este último solo lo ve el fundador)."""
    atraso = (hoy - vence_el).days
    if atraso <= 0:
        return "por_pagar"
    if cfg.dias_aviso_suspension is not None and atraso >= cfg.dias_aviso_suspension:
        return "para_suspender"
    if atraso >= cfg.dias_mora:
        return "en_mora"
    return "vencido"


def estado_para_el_cliente(estado: str) -> str:
    """El cliente no ve «para decidir suspensión»: para él es mora."""
    return "en_mora" if estado == "para_suspender" else estado


def referencia(cobro_id: UUID) -> str:
    return f"AB-{str(cobro_id)[:8].upper()}"


def nombre_del_mes(periodo: date) -> str:
    return f"{_MESES[periodo.month - 1]} de {periodo.year}"


def pesos(monto: int | Decimal) -> str:
    return f"${int(monto):,}".replace(",", ".")


def hoy_en_santiago(ahora: datetime | None = None) -> date:
    return (ahora or datetime.now(ZONA_SANTIAGO)).astimezone(ZONA_SANTIAGO).date()


def _mes_siguiente(dia: date) -> date:
    return (dia.replace(day=1) + timedelta(days=32)).replace(day=1)


# ---------------------------------------------------------------- configuración del fundador


async def revision(sesion: AsyncSession) -> int:
    return int(
        (
            await sesion.execute(
                text("SELECT count(*) FROM abasto.configuracion_plataforma WHERE clave = :clave"), {"clave": CLAVE}
            )
        ).scalar_one()
    )


async def vista(sesion: AsyncSession) -> dict[str, Any]:
    """La configuración y, para que el fundador decida el monto con eso a la vista, cuántas empresas sin precio acordado en
    pesos aceptaron al contratar un precio en UF del catálogo (decisión del 27-11-2026: el cobro mensual usa los montos en pesos
    de esta configuración, no la UF de lo contratado; ver la especificación §1)."""
    cfg = await configuracion(sesion)
    contratados = [
        {
            "plan_codigo": f.plan_codigo,
            "mensual_uf": None if f.mensual_uf is None else float(f.mensual_uf),
            "iva_incluido": bool(f.iva_incluido),
            "empresas": int(f.empresas),
        }
        for f in await planes.contratados_en_uf(sesion, list(PLANES_COBRABLES))
    ]
    return {
        "configuracion": cfg.como_valor(),
        "encendido": cfg.encendido,
        "revision": await revision(sesion),
        "contratados_en_uf": contratados,
    }


def _entero(dato: object, campo: str, minimo: int, maximo: int, *, nulo: bool = False) -> int | None:
    if dato is None and nulo:
        return None
    if isinstance(dato, bool) or not isinstance(dato, int) or not minimo <= dato <= maximo:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=f"{campo} va de {minimo} a {maximo}.")
    return dato


def validar(datos: Mapping[str, Any]) -> ConfiguracionCobro:
    """Lo que manda el fundador, validado (422 `VALIDACION` con el campo en palabras). Sin `primer_periodo`: lo fija `guardar`."""
    montos_crudos = datos.get("montos_clp") or {}
    if not isinstance(montos_crudos, Mapping) or not set(montos_crudos) <= set(PLANES_COBRABLES):
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Los montos son de 1 sucursal, Premium y Corporativo.")
    montos = {
        plan: _entero(montos_crudos.get(plan), "El monto mensual", 0, MONTO_MAXIMO_CLP, nulo=True) for plan in PLANES_COBRABLES
    }
    try:
        descuento = Decimal(str(datos.get("descuento_pct", 0)))
    except Exception:  # noqa: BLE001 -- cualquier cosa que no sea número es un error de validación
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="El descuento va de 0 a 100 %.") from None
    if not Decimal(0) <= descuento <= Decimal(100):
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="El descuento va de 0 a 100 %.")
    return ConfiguracionCobro(
        montos_clp=montos,
        descuento_pct=descuento.quantize(Decimal("0.01")),
        dias_para_pagar=_entero(datos.get("dias_para_pagar", DIAS_PARA_PAGAR), "El plazo para pagar", 1, 60) or DIAS_PARA_PAGAR,
        dias_mora=_entero(datos.get("dias_mora", DIAS_MORA), "Los días para quedar en mora", 1, 90) or DIAS_MORA,
        dias_aviso_suspension=_entero(
            datos.get("dias_aviso_suspension"), "Los días para proponer la suspensión", 1, 180, nulo=True
        ),
    )


_CANDADO_DE_CONFIGURACION = text("SELECT pg_advisory_xact_lock(hashtext('abasto.cobro_mensual'))")


async def guardar(
    sesion: AsyncSession, datos: Mapping[str, Any], motivo: str, revision_vista: int, hoy: date | None = None
) -> dict[str, Any]:
    """El fundador cambia el cobro: una fila nueva, auditada con el antes y el después.

    Al encenderlo, el primer mes cobrado es el **siguiente** (lo más seguro para el cliente); si ya estaba encendido, sigue el
    mismo. Apagarlo no toca los cobros emitidos.
    """
    await sesion.execute(_CANDADO_DE_CONFIGURACION)  # dos PUT a la vez: el segundo espera y ve la revisión nueva (412)
    comprobar_revision(await revision(sesion), revision_vista)
    antes = await configuracion(sesion)
    nueva = validar(datos)
    if not nueva.hay_montos:
        primer = None
    elif antes.encendido:
        primer = antes.primer_periodo
    else:
        primer = _mes_siguiente(hoy or hoy_en_santiago())
    nueva = ConfiguracionCobro(
        montos_clp=nueva.montos_clp,
        descuento_pct=nueva.descuento_pct,
        dias_para_pagar=nueva.dias_para_pagar,
        dias_mora=nueva.dias_mora,
        dias_aviso_suspension=nueva.dias_aviso_suspension,
        primer_periodo=primer,
    )
    if nueva.como_valor() != antes.como_valor() or await revision(sesion) == 0:
        await sesion.execute(
            text(
                "INSERT INTO abasto.configuracion_plataforma (clave, valor, vigente_desde, motivo) "
                "VALUES (:clave, CAST(:valor AS jsonb), now(), :motivo)"
            ),
            {"clave": CLAVE, "valor": json.dumps(nueva.como_valor()), "motivo": motivo},
        )
        await registrar_auditoria(
            sesion,
            Accion.COBRO_CONFIGURACION_CAMBIADA,
            "configuracion_plataforma",
            None,
            antes.como_valor(),
            nueva.como_valor(),
            {"motivo": motivo},
            sin_empresa=True,
        )
    return await vista(sesion)


# ---------------------------------------------------------------- emisión (trabajo diario, contexto de sistema de la empresa)

_INSERTAR = text(
    """
    INSERT INTO abasto.cobro (plan_asignado_id, periodo, plan_codigo, monto_lista_clp, descuento_pct, monto_clp, vence_el)
    VALUES (:plan_asignado_id, :periodo, :plan, :lista, :descuento, :neto, :vence)
    ON CONFLICT (empresa_id, periodo) WHERE estado <> 'anulado' DO NOTHING
    RETURNING id
    """
)


async def emitir_del_mes(sesion: AsyncSession, hoy: date) -> UUID | None:
    """El cobro del mes en curso de la empresa del contexto, si le corresponde (spec §2). Una sola vez por mes."""
    cfg = await configuracion(sesion)
    periodo = hoy.replace(day=1)
    if not cfg.encendido or cfg.primer_periodo is None or periodo < cfg.primer_periodo:
        return None
    fila = await planes.candidato_a_cobro(sesion, list(PLANES_COBRABLES), periodo)
    if fila is None:
        return None
    montos = monto_de_empresa(cfg, str(fila.codigo), fila.precio_acordado_clp)
    if montos is None:
        return None
    lista, neto = montos
    vence = max(hoy, periodo) + timedelta(days=cfg.dias_para_pagar)
    nuevo = (
        await sesion.execute(
            _INSERTAR,
            {
                "plan_asignado_id": fila.plan_asignado_id,
                "periodo": periodo,
                "plan": fila.codigo,
                "lista": lista,
                "descuento": cfg.descuento_pct,
                "neto": neto,
                "vence": vence,
            },
        )
    ).scalar()
    if nuevo is None:
        return None
    cobro_id = UUID(str(nuevo))
    await registrar_auditoria(
        sesion,
        Accion.COBRO_CREADO,
        "cobro",
        cobro_id,
        None,
        {
            "id": cobro_id,
            "periodo": periodo.isoformat(),
            "plan_codigo": fila.codigo,
            "monto_clp": neto,
            "vence_el": vence.isoformat(),
        },
    )
    return cobro_id


# ---------------------------------------------------------------- hasta cuándo está pagado (cancelar, spec 2026-12-16)


def fin_del_periodo_pagado(
    hoy: date,
    *,
    anual: bool,
    activada: date | None = None,
    pagada: date | None = None,
    facturado: bool = False,
    mes_cobrado: bool = False,
) -> date | None:
    """El último día que el cliente ya pagó (o debe), o `None` si no hay un período en curso: entonces cancelar es inmediato.

    `pagada` es la primera transferencia confirmada, si pagó un período y no solo la puesta en marcha; `facturado`, si el mes en
    curso (o, en un contrato anual, el contrato) se cobró con factura; `mes_cobrado`, si este mes tiene un cobro sin anular
    (pagado o por pagar: lo usa entero y lo debe). Un contrato anual se renueva en el aniversario de su activación (lo que avisa
    `renovacion_proxima`), y Abasto no registra ese pago: el año que empezó se da por contratado. El primer año nunca termina
    antes de lo que prometió `pago_recibido` (un año desde la transferencia).
    """
    fin_de_mes = _mes_siguiente(hoy) - timedelta(days=1)
    fines = [fin_de_mes] if mes_cobrado else []
    if anual:
        if pagada is not None:
            fines += [_fin_del_anio_en_curso(activada or pagada, hoy), _en_el_anio(pagada, pagada.year + 1)]
        elif facturado and activada is not None:
            fines.append(_fin_del_anio_en_curso(activada, hoy))
    else:
        if pagada is not None:
            fines.append(pagada + timedelta(days=DIAS_DEL_PRIMER_PAGO))
        if facturado:
            fines.append(fin_de_mes)
    return max((f for f in fines if f >= hoy), default=None)


def _fin_del_anio_en_curso(base: date, hoy: date) -> date:
    """El primer aniversario de `base` que no ha pasado."""
    anio = max(base.year + 1, hoy.year)
    fin = _en_el_anio(base, anio)
    return fin if fin >= hoy else _en_el_anio(base, anio + 1)


def _en_el_anio(dia: date, anio: int) -> date:
    """El mismo día en otro año; el 29 de febrero pasa al 28 (como `un_anio_despues`)."""
    try:
        return dia.replace(year=anio)
    except ValueError:
        return date(anio, 2, 28)


def termino_despues_de(ultimo_dia: date) -> datetime:
    """El primer instante sin plan: las 00:00 de Santiago del día siguiente al último pagado."""
    return datetime.combine(ultimo_dia + timedelta(days=1), time.min, ZONA_SANTIAGO)


def ultimo_dia_antes_de(termina_en: datetime) -> date:
    return fecha_local(termina_en - timedelta(microseconds=1))


_CONTRATACION_EN_CURSO = text(
    "SELECT periodicidad, condiciones, activada_en, transferencia_confirmada_en, transferencia_confirmar_antes_de "
    "FROM abasto.solicitud_plan_pago "
    "WHERE empresa_id = app.empresa_actual() AND estado = 'activo' ORDER BY activada_en DESC NULLS LAST LIMIT 1"
)
# Solo los cobros de este contrato: el del plan anterior no paga días del nuevo (cambio de plan, spec 2026-12-16).
_MES_COBRADO = text(
    "SELECT EXISTS (SELECT 1 FROM abasto.cobro WHERE empresa_id = app.empresa_actual() AND periodo = :periodo "
    "AND estado <> 'anulado' AND (CAST(:desde AS timestamptz) IS NULL OR creado_en >= :desde))"
)


async def ultimo_dia_pagado(sesion: AsyncSession, hoy: date) -> date | None:
    """`fin_del_periodo_pagado` de la empresa del contexto."""
    contratacion = (await sesion.execute(_CONTRATACION_EN_CURSO)).first()
    del_contrato = {"periodo": hoy.replace(day=1), "desde": None if contratacion is None else contratacion.activada_en}
    mes_cobrado = bool((await sesion.execute(_MES_COBRADO, del_contrato)).scalar_one())
    activada = None if contratacion is None or contratacion.activada_en is None else fecha_local(contratacion.activada_en)
    anual = contratacion is not None and contratacion.periodicidad == "anual"
    pagada = None
    if contratacion is not None and contratacion.transferencia_confirmada_en is not None:
        # Con precio 0 la transferencia pagó solo la puesta en marcha: no hay un período (como en `pago_recibido`).
        if (contratacion.condiciones or {}).get("precio_acordado_clp") != 0:
            pagada = fecha_local(contratacion.transferencia_confirmada_en)
    # Se mira cómo se cobró el período y no la forma de cobro de hoy: el fundador puede cambiarla a mitad de camino. Lo facturado
    # en un contrato anterior no cuenta, y con una transferencia por confirmar todavía no hay nada pagado.
    desde = datetime.combine(hoy.replace(day=1), time.min, ZONA_SANTIAGO)
    por_confirmar = False
    if contratacion is not None:
        por_confirmar = (
            contratacion.transferencia_confirmar_antes_de is not None and contratacion.transferencia_confirmada_en is None
        )
        if contratacion.activada_en is not None:
            desde = contratacion.activada_en if anual else max(desde, contratacion.activada_en)
    facturado = not por_confirmar and await planes.hubo_factura_desde(sesion, desde)
    return fin_del_periodo_pagado(
        hoy, anual=anual, activada=activada, pagada=pagada, facturado=facturado, mes_cobrado=mes_cobrado
    )


# ---------------------------------------------------------------- lo que ve la empresa

_PENDIENTES = text(
    "SELECT id, periodo, plan_codigo, monto_clp, vence_el FROM abasto.cobro WHERE estado = 'pendiente' ORDER BY periodo"
)


async def pendientes(sesion: AsyncSession, hoy: date) -> list[dict[str, Any]]:
    """Los cobros pendientes de la empresa del contexto, con su estado de mora. Se ven aunque el cobro se apague: son deuda."""
    cfg = await configuracion(sesion)
    return [
        {
            "id": f.id,
            "periodo": f.periodo,
            "mes": nombre_del_mes(f.periodo),
            "plan_codigo": f.plan_codigo,
            "monto_clp": int(f.monto_clp),
            "vence_el": f.vence_el,
            "estado_mora": estado_para_el_cliente(estado_mora(f.vence_el, hoy, cfg)),
            "referencia": referencia(f.id),
        }
        for f in await sesion.execute(_PENDIENTES)
    ]


_ORDEN_DE_ESTADO: Final = {"por_pagar": 0, "vencido": 1, "en_mora": 2}


def resumen(lista: list[dict[str, Any]]) -> dict[str, Any] | None:
    """El estado del cobro de la empresa: el peor de sus pendientes; `None` sin pendientes.

    `total_clp` suma todo lo pendiente (la tabla de Plan y soporte). La franja de pago atrasado usa `atrasado`.
    """
    if not lista:
        return None
    peor = max(lista, key=lambda c: (_ORDEN_DE_ESTADO[c["estado_mora"]], c["periodo"]))
    return {"estado": peor["estado_mora"], "pendientes": lista, "total_clp": sum(c["monto_clp"] for c in lista)}


def atrasado(lista: list[dict[str, Any]]) -> dict[str, Any] | None:
    """La franja «Tienes un pago atrasado de $X del mes de …»: suma **solo** los cobros vencidos o en mora (uno que todavía no
    vence no está atrasado) y nombra el más antiguo. `None` si nada está atrasado."""
    vencidos = [c for c in lista if c["estado_mora"] in ESTADOS_ATRASADOS]
    if not vencidos:
        return None
    peor = max(vencidos, key=lambda c: (_ORDEN_DE_ESTADO[c["estado_mora"]], c["periodo"]))
    primero = min(vencidos, key=lambda c: c["periodo"])
    return {
        "estado": peor["estado_mora"],
        "total_clp": sum(c["monto_clp"] for c in vencidos),
        "mes": primero["mes"],
        "vence_el": primero["vence_el"],
    }


# ---------------------------------------------------------------- panel del fundador (contexto de plataforma)

_LISTA = text(
    """
    SELECT c.id, c.empresa_id, e.nombre_fantasia AS empresa, c.periodo, c.plan_codigo, c.monto_lista_clp, c.descuento_pct,
           c.monto_clp, c.vence_el, c.estado, c.pagado_en, c.anulado_en, c.motivo_anulacion, c.revision
      FROM abasto.cobro c JOIN abasto.empresa e ON e.id = c.empresa_id
     WHERE (CAST(:estado AS text) IS NULL OR c.estado = :estado)
     ORDER BY c.vence_el, e.nombre_fantasia
     LIMIT 500
    """
)


async def listar(sesion: AsyncSession, estado: str | None, hoy: date) -> list[dict[str, Any]]:
    cfg = await configuracion(sesion)
    return [
        {
            **dict(f),
            "monto_lista_clp": int(f.monto_lista_clp),
            "monto_clp": int(f.monto_clp),
            "descuento_pct": float(f.descuento_pct),
            "mes": nombre_del_mes(f.periodo),
            "referencia": referencia(f.id),
            "estado_mora": estado_mora(f.vence_el, hoy, cfg) if f.estado == "pendiente" else None,
        }
        for f in (await sesion.execute(_LISTA, {"estado": estado})).mappings()
    ]


async def _pendiente(sesion: AsyncSession, cobro_id: UUID, revision_vista: int) -> Any:
    fila = (
        await sesion.execute(
            text("SELECT id, empresa_id, estado, revision, monto_clp, periodo FROM abasto.cobro WHERE id = :id FOR UPDATE"),
            {"id": cobro_id},
        )
    ).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    comprobar_revision(int(fila.revision), revision_vista)
    if fila.estado != "pendiente":
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Ese cobro ya no está pendiente.")
    return fila


async def marcar_pagado(sesion: AsyncSession, cobro_id: UUID, usuario_id: UUID, revision_vista: int) -> UUID:
    fila = await _pendiente(sesion, cobro_id, revision_vista)
    await sesion.execute(
        text("UPDATE abasto.cobro SET estado = 'pagado', pagado_en = now(), pagado_por = :u WHERE id = :id"),
        {"u": usuario_id, "id": cobro_id},
    )
    await registrar_auditoria(
        sesion,
        Accion.COBRO_PAGADO,
        "cobro",
        cobro_id,
        {"id": cobro_id, "estado": "pendiente"},
        {"id": cobro_id, "estado": "pagado"},
        {"empresa_id": str(fila.empresa_id), "monto_clp": int(fila.monto_clp), "periodo": fila.periodo.isoformat()},
        sin_empresa=True,
    )
    return UUID(str(fila.empresa_id))


async def anular(sesion: AsyncSession, cobro_id: UUID, usuario_id: UUID, motivo: str, revision_vista: int) -> UUID:
    fila = await _pendiente(sesion, cobro_id, revision_vista)
    await sesion.execute(
        text(
            "UPDATE abasto.cobro SET estado = 'anulado', anulado_en = now(), anulado_por = :u, motivo_anulacion = :m "
            "WHERE id = :id"
        ),
        {"u": usuario_id, "m": motivo, "id": cobro_id},
    )
    await registrar_auditoria(
        sesion,
        Accion.COBRO_ANULADO,
        "cobro",
        cobro_id,
        {"id": cobro_id, "estado": "pendiente"},
        {"id": cobro_id, "estado": "anulado"},
        {"empresa_id": str(fila.empresa_id), "motivo": motivo, "periodo": fila.periodo.isoformat()},
        sin_empresa=True,
    )
    return UUID(str(fila.empresa_id))
