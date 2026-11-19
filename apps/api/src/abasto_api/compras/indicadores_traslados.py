"""Los dos indicadores de los traslados (04 RF-TRA-009, decisión del fundador del 18-11-2026).

- **Plata liberada de la bodega**: lo que vale lo trasladado (Σ cantidad × costo al crear la línea). Es inventario que estaba de
  más en el origen y que el destino no tuvo que comprar.
- **Venta perdida estimada**: las unidades que el destino no habría podido vender si hubiera esperado una compra normal. Por
  línea, con los números del motor de la corrida que sugirió el traslado: faltante = mín(q; máx(0; DD × L − IP)), con DD la
  demanda diaria del destino, L el plazo de su proveedor en días corridos e IP su posición de inventario antes del traslado.

Solo cuentan los traslados que ya salieron del origen; lo recibido, por lo recibido. Si no hay datos para calcular, el indicador
sale `faltan_datos` con el motivo en palabras, nunca con un número inventado (RF-IND-010.CA4). La venta perdida va en unidades
y a costo: Abasto no tiene precios de venta. TODO(definitiva): en $ a precio de venta, con el rango de 04 RF-IND-007.
"""

from dataclasses import asdict
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.compras.indicadores_04 import Indicador

_GRUPO = "¿Me sirven los traslados?"
_COMO_PLATA = "Suma de lo que salió en cada traslado (o lo que llegó, si ya se recibió) por su costo unitario."
_COMO_VENTA = (
    "Por cada producto trasladado: lo que el destino habría vendido mientras esperaba una compra normal y no tenía stock,"
    " = mín(trasladado; demanda diaria × plazo del proveedor − lo que tenía), con los números del cálculo que sugirió el"
    " traslado."
)

_LINEAS = text(
    """
    SELECT t.numero, t.corrida_id, t.sucursal_destino_id, l.producto_id, l.costo_unitario_clp AS costo,
           CASE WHEN t.estado = 'recibido' THEN l.cantidad_recibida ELSE l.cantidad_enviada END AS cantidad,
           r.dd, coalesce(r.plazo_dias_habiles, r.plazo_dias_corridos) AS plazo, r.posicion_inventario AS posicion
      FROM abasto.traslado t
      JOIN abasto.traslado_linea l ON l.traslado_id = t.id
      LEFT JOIN abasto.resultado_motor r
        ON r.corrida_id = t.corrida_id AND r.producto_id = l.producto_id AND r.sucursal_id = t.sucursal_destino_id
     WHERE t.estado IN ('enviado', 'recibido_parcial', 'recibido')
    """
)


def _cl(valor: float) -> str:
    """Sin decimales, con punto de miles."""
    return f"{valor:,.0f}".replace(",", ".")


def _faltan(clave: str, titulo: str, motivo: str, como: str) -> Indicador:
    return Indicador(clave, titulo, _GRUPO, "faltan_datos", motivo=motivo, como_se_calcula=como)


def plata_liberada(lineas: list[Any]) -> Indicador:
    titulo = "Plata liberada de la bodega"
    if not lineas:
        return _faltan(
            "plata_liberada",
            titulo,
            "Todavía no sale ningún traslado: se calcula con los que ya despachaste.",
            _COMO_PLATA,
        )
    con_costo = [x for x in lineas if x.costo is not None and x.cantidad > 0]
    if not con_costo:
        return _faltan(
            "plata_liberada",
            titulo,
            "Los productos trasladados no tienen costo cargado: súbelo en la planilla de productos.",
            _COMO_PLATA,
        )
    valor = float(sum(x.cantidad * x.costo for x in con_costo))
    sin_costo = len({x.producto_id for x in lineas if x.costo is None})
    texto = (
        f"Moviste ${_cl(valor)} de inventario que sobraba a donde se vende, en vez de comprarlo de nuevo"
        f" ({len({x.numero for x in con_costo})} traslados)."
    )
    if sin_costo:
        texto += f" No cuenta {sin_costo} productos sin costo cargado."
    return Indicador(
        "plata_liberada",
        titulo,
        _GRUPO,
        "calculado",
        round(valor),
        "CLP",
        texto,
        como_se_calcula=_COMO_PLATA,
        detalle={"traslados": len({x.numero for x in con_costo}), "productos_sin_costo": sin_costo},
    )


def venta_perdida(lineas: list[Any]) -> Indicador:
    titulo = "Venta perdida estimada que evitaste"
    if not lineas:
        return _faltan(
            "venta_perdida_evitada",
            titulo,
            "Todavía no sale ningún traslado: se estima con los que ya despachaste.",
            _COMO_VENTA,
        )
    medibles = [x for x in lineas if x.dd is not None and x.plazo is not None and x.posicion is not None]
    if not medibles:
        return _faltan(
            "venta_perdida_evitada",
            titulo,
            "Los productos trasladados no tienen proveedor con plazo, o el cálculo que sugirió el traslado ya no está:"
            " sin plazo no sé cuánto habría esperado el destino.",
            _COMO_VENTA,
        )
    unidades = 0.0
    a_costo = 0.0
    sin_costo = 0
    for x in medibles:
        faltante = min(float(x.cantidad), max(0.0, float(x.dd) * float(x.plazo) - float(x.posicion)))
        unidades += faltante
        if faltante > 0 and x.costo is None:
            sin_costo += 1
        elif faltante > 0:
            a_costo += faltante * float(x.costo)
    sin_medir = len(lineas) - len(medibles)
    if unidades <= 0:
        texto = "Los traslados que salieron no evitaban un quiebre: el destino alcanzaba a esperar una compra normal."
    else:
        texto = (
            f"Sin estos traslados, unas {_cl(unidades)} u se habrían dejado de vender mientras llegaba la compra"
            f" (${_cl(a_costo)} a costo; a precio de venta es más, pero no tengo tus precios)."
        )
    if sin_medir:
        texto += f" No cuenta {sin_medir} líneas sin plazo de proveedor."
    return Indicador(
        "venta_perdida_evitada",
        titulo,
        _GRUPO,
        "calculado",
        round(unidades, 2),
        "u",
        texto,
        como_se_calcula=_COMO_VENTA,
        detalle={
            "estimado": True,
            "a_costo_clp": round(a_costo),
            "lineas_sin_plazo": sin_medir,
            "lineas_sin_costo": sin_costo,
        },
    )


async def calcular(sesion: AsyncSession) -> list[dict[str, Any]]:
    lineas = list((await sesion.execute(_LINEAS)).all())
    return [asdict(venta_perdida(lineas)), asdict(plata_liberada(lineas))]
