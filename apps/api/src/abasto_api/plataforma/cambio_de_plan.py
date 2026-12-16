"""Cambiar de plan mientras sigue corriendo uno cancelado (docs/superpowers/specs/2026-12-16-cancelar-fin-de-periodo.md).

Decisión del fundador del 16-12-2026: quien canceló puede subir de plan sin esperar, y los días pagados que no alcanza a usar se
descuentan del primer pago del plan nuevo. Abasto calcula una sugerencia y el fundador confirma el monto al activar. Bajar de plan
no tiene descuento: el plan nuevo se activa cuando termina el cancelado.

Todo va en pesos netos, como el precio acordado. Nunca se convierte la UF: sin un precio en pesos no hay sugerencia.
"""

from calendar import monthrange
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Final
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api import planes
from abasto_api.correo.programacion import fecha_local, un_anio_despues
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.plataforma import cobro

AVISO_SIN_PRECIO: Final = "Ese plan no tiene un precio en pesos: calcula tú el descuento."
AVISO_POR_PAGAR: Final = "El cobro de este mes todavía no está pagado: el descuento supone que lo va a pagar."
AVISO_RENOVACION: Final = "Abasto no registra el pago de las renovaciones: confirma que pagó este año antes de descontar."


@dataclass(frozen=True)
class CambioDePlan:
    """El plan cancelado que sigue corriendo y lo que valen sus días sin usar, para quien contrata otro."""

    plan_actual: str
    ultimo_dia: date
    sube: bool
    """Falso si el plan nuevo es menor: se activa recién cuando termina el actual, sin descuento."""
    dias: int
    """Días completos que quedan después de hoy."""
    credito_clp: int | None
    """El descuento sugerido, sin IVA; nulo si no hay un precio en pesos con que calcularlo."""
    avisos: tuple[str, ...] = ()

    def como_dato(self) -> dict[str, Any]:
        return {**asdict(self), "avisos": list(self.avisos)}


def valor_de_los_dias(
    hoy: date,
    ultimo_dia: date,
    *,
    anual: bool,
    precio: int | None,
    pagada: date | None = None,
    precio_pagado: int | None = None,
    cobros: Mapping[date, int] | None = None,
) -> int | None:
    """Lo que valen, sin IVA, los días pagados que quedan después de `hoy` y hasta `ultimo_dia`; nulo si falta un precio.

    `precio` es el mensual de hoy y `precio_pagado` el que cubrió la primera transferencia (confirmada en `pagada`); `cobros`, el
    monto de los meses con cobro, por su primer día. Un año vale 12 meses repartidos en 365 días. Mes a mes, cada día vale lo que
    se cobró por él: su parte del cobro de ese mes, de los 30 días de la primera transferencia o del mes facturado.
    """
    dias = (ultimo_dia - hoy).days
    if dias <= 0:
        return 0
    if anual:
        if precio is None:
            return None
        total = min(Decimal(precio * 12) * dias / 365, Decimal(precio * 12))
        return int(total.quantize(Decimal(1), ROUND_HALF_UP))
    suma = Decimal(0)
    for n in range(1, dias + 1):
        dia = hoy + timedelta(days=n)
        largo = monthrange(dia.year, dia.month)[1]
        cobrado = (cobros or {}).get(dia.replace(day=1))
        if cobrado is not None:
            suma += Decimal(cobrado) / largo
        elif pagada is not None and dia <= pagada + timedelta(days=cobro.DIAS_DEL_PRIMER_PAGO):
            if precio_pagado is None:
                return None
            suma += Decimal(precio_pagado) / cobro.DIAS_DEL_PRIMER_PAGO
        elif precio is None:
            return None
        else:
            suma += Decimal(precio) / largo
    return int(suma.quantize(Decimal(1), ROUND_HALF_UP))


# La cancelación marca el plan y la contratación en la misma transacción, así que comparten el instante.
_CONTRATACION_CANCELADA = text(
    "SELECT periodicidad, condiciones, activada_en, transferencia_confirmada_en FROM abasto.solicitud_plan_pago "
    "WHERE empresa_id = :e AND estado = 'cancelada' AND cancelada_en = :pedido LIMIT 1"
)
_COBROS = text(
    "SELECT periodo, monto_clp, estado FROM abasto.cobro WHERE empresa_id = :e AND estado <> 'anulado' "
    "AND periodo BETWEEN :desde AND :hasta"
)


async def en_curso(sesion: AsyncSession, empresa_id: UUID, plan_nuevo: str, hoy: date) -> CambioDePlan | None:
    """El cambio desde el plan cancelado de `empresa_id` que todavía corre a `plan_nuevo`; `None` si no hay uno corriendo."""
    vigente = await planes.cancelado_que_corre(sesion, empresa_id)
    if vigente is None:
        return None
    ultimo_dia = cobro.ultimo_dia_antes_de(vigente.termina_en)
    if planes.nivel_de_plan(plan_nuevo) < planes.nivel_de_plan(vigente.codigo):
        return CambioDePlan(vigente.codigo, ultimo_dia, sube=False, dias=0, credito_clp=0)
    contrato = (await sesion.execute(_CONTRATACION_CANCELADA, {"e": empresa_id, "pedido": vigente.termino_pedido_en})).first()
    precio = None if vigente.precio_acordado_clp is None else int(vigente.precio_acordado_clp)
    anual = contrato is not None and contrato.periodicidad == "anual"
    pagada = None
    acordado = None
    if contrato is not None:
        acordado = (contrato.condiciones or {}).get("precio_acordado_clp")
        if contrato.transferencia_confirmada_en is not None and acordado != 0:
            pagada = fecha_local(contrato.transferencia_confirmada_en)
    avisos: list[str] = []
    cobros: dict[date, int] = {}
    if anual and contrato is not None:
        # El primer año vale lo que se cobró al activar (transferencia o factura); uno renovado, el precio con que se renovó.
        base = pagada or (None if contrato.activada_en is None else fecha_local(contrato.activada_en))
        if base is not None and ultimo_dia > un_anio_despues(base):
            avisos.append(AVISO_RENOVACION)
        elif acordado is not None:
            precio = int(acordado)
    else:
        filas = await sesion.execute(_COBROS, {"e": empresa_id, "desde": hoy.replace(day=1), "hasta": ultimo_dia})
        for fila in filas:
            cobros[fila.periodo] = int(fila.monto_clp)
            if fila.estado == "pendiente" and ultimo_dia > hoy:
                avisos.append(AVISO_POR_PAGAR)
    credito = valor_de_los_dias(
        hoy,
        ultimo_dia,
        anual=anual,
        precio=precio,
        pagada=pagada,
        precio_pagado=precio if acordado is None else int(acordado),
        cobros=cobros,
    )
    if credito is None:
        avisos.append(AVISO_SIN_PRECIO)
    return CambioDePlan(
        vigente.codigo, ultimo_dia, sube=True, dias=max((ultimo_dia - hoy).days, 0), credito_clp=credito, avisos=tuple(avisos)
    )


def condiciones_del_descuento(
    cambio: CambioDePlan | None, descuento_clp: int | None, primer_pago_clp: int
) -> dict[str, Any] | None:
    """Lo que queda fijo en `condiciones.cambio_de_plan` al activar, con el descuento que confirmó el fundador.

    `None` si la empresa no viene de un plan cancelado que todavía corre. 409 si el plan nuevo es menor (parte cuando termina el
    actual) y 422 si falta confirmar el descuento o no calza con lo que se va a cobrar."""
    if cambio is None:
        if descuento_clp:
            raise ErrorAbasto(
                CodigoError.VALIDACION,
                mensaje="El plan que canceló ya terminó y no quedan días por descontar. Vuelve a cargar la página.",
            )
        return None
    if not cambio.sube:
        raise ErrorAbasto(
            CodigoError.TRANSICION_NO_PERMITIDA,
            mensaje=f"Su plan actual sigue pagado hasta el {cambio.ultimo_dia:%d-%m-%Y}. Activa este desde el día siguiente.",
        )
    if descuento_clp is None:
        if cambio.dias == 0:
            descuento_clp = 0
        else:
            raise ErrorAbasto(
                CodigoError.VALIDACION,
                mensaje=f"Le quedan {cambio.dias} días pagados de su plan anterior: confirma el descuento (puede ser 0).",
            )
    if descuento_clp > primer_pago_clp:
        raise ErrorAbasto(
            CodigoError.VALIDACION,
            mensaje=f"El descuento no puede ser mayor que el primer pago ({cobro.pesos(primer_pago_clp)} + IVA).",
        )
    # Lo que no cabe en el primer pago no se pierde: queda anotado y el fundador lo acuerda con el cliente.
    saldo = max((cambio.credito_clp or 0) - descuento_clp, 0) if descuento_clp == primer_pago_clp else 0
    return {
        "plan_anterior": cambio.plan_actual,
        "dias": cambio.dias,
        "descuento_clp": descuento_clp,
        "sugerido_clp": cambio.credito_clp,
        "saldo_a_favor_clp": saldo,
    }


def corregir_descuento(
    cambio: Mapping[str, Any] | None, pedido_clp: int | None, primer_periodo_clp: int, *, reabre: bool
) -> dict[str, Any] | None:
    """`condiciones.cambio_de_plan` cuando el fundador corrige el monto de la primera transferencia.

    Sin un descuento escrito se conserva el que había, hasta donde quepa en el precio nuevo, y lo que no cabe queda a favor del
    cliente. Al reabrir después de pasar por factura parte en 0: pudo haberse descontado en ella."""
    if not cambio:
        if pedido_clp:
            raise ErrorAbasto(CodigoError.VALIDACION, mensaje="No viene de un cambio de plan: no hay qué descontar.")
        return None
    if pedido_clp is not None and pedido_clp > primer_periodo_clp:
        raise ErrorAbasto(
            CodigoError.VALIDACION,
            mensaje=f"El descuento no puede ser mayor que el primer pago ({cobro.pesos(primer_periodo_clp)} + IVA).",
        )
    saldo = int(cambio.get("saldo_a_favor_clp") or 0)
    if reabre:
        return {**cambio, "descuento_clp": pedido_clp or 0, "saldo_a_favor_clp": saldo}
    credito = int(cambio.get("descuento_clp") or 0) + saldo
    descuento = min(credito, primer_periodo_clp) if pedido_clp is None else pedido_clp
    return {
        **cambio,
        "descuento_clp": descuento,
        "saldo_a_favor_clp": max(credito - descuento, 0) if descuento == primer_periodo_clp else 0,
    }
