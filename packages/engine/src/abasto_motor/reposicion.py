"""Reposición del prototipo: cuánto comprar de cada producto × sucursal.

Es la versión delgada del motor de 03: demanda promedio reciente en días corridos y política (s, S).

    DD  = unidades de la ventana / días de la ventana                [u/día]
    σ   = desviación estándar de la venta diaria, con los días en 0  [u/día]
    k   = Φ⁻¹(nivel de servicio), a 3 decimales (03 RF-MOT-061)
    SS  = k × σ × √L                                                 stock de seguridad
    s   = DD × L + SS                                                punto de reorden
    S   = s + DD × R                                                 nivel objetivo; R = días de cobertura por compra
    IP  = máx(stock, 0) + tránsito                                   posición de inventario
    Q   = S − IP si IP ≤ s; si no, 0
    Q'  = techo_a_múltiplo(máx(Q, mínimo), múltiplo) si Q > 0

Riesgo de quiebre: DD > 0 e IP / DD < L. Sobrestock: exceso = máx(0, IP − (S + máx(mínimo, múltiplo))) (03, campo `exceso`).
"""

import math
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import NormalDist
from typing import Any, Final

import polars as pl

from abasto_motor.arbol import TEXTO_MOTIVO as TEXTO_MOTIVO_03

_TOLERANCIA: Final = 1e-9
"""Evita que 48,0000000001 / 12 suba un múltiplo por un error de coma flotante."""

MOTIVO_COMPRAR: Final = "BAJO_PUNTO_DE_REORDEN"
MOTIVO_SUFICIENTE: Final = "STOCK_SUFICIENTE"
MOTIVO_SOBRESTOCK: Final = "SOBRESTOCK"
MOTIVO_SIN_VENTAS: Final = "SIN_VENTAS_RECIENTES"
MOTIVO_SIN_STOCK: Final = "FALTA_STOCK"
MOTIVO_SIN_PROVEEDOR: Final = "FALTA_PROVEEDOR"

_TEXTO_MOTIVO_PROTOTIPO: Final = {
    MOTIVO_COMPRAR: "Bajo el punto de reorden",
    MOTIVO_SUFICIENTE: "Stock suficiente",
    MOTIVO_SOBRESTOCK: "Sobrestock",
    MOTIVO_SIN_VENTAS: "Sin ventas recientes",
    MOTIVO_SIN_STOCK: "Falta el stock",
    MOTIVO_SIN_PROVEEDOR: "Falta el proveedor o su plazo",
}
TEXTO_MOTIVO: Final = {**_TEXTO_MOTIVO_PROTOTIPO, **TEXTO_MOTIVO_03}
"""Los motivos de 03 RF-MOT-131 (los que da `abasto_motor.motor`) y los del prototipo delgado."""


@dataclass(frozen=True)
class Parametros:
    """Lo que la persona elige al calcular."""

    nivel_servicio: float = 0.95
    dias_recientes: int = 90
    dias_cobertura: int = 14

    def __post_init__(self) -> None:
        if not 0.5 <= self.nivel_servicio < 1:
            raise ValueError("el nivel de servicio va de 0,50 a 0,999")
        if self.dias_recientes < 1 or self.dias_cobertura < 0:
            raise ValueError("los días deben ser positivos")


def factor_seguridad(nivel_servicio: float) -> float:
    """k = Φ⁻¹(nivel de servicio) a 3 decimales: 0,95 → 1,645 (03 RF-MOT-061.CA2)."""
    return round(NormalDist().inv_cdf(nivel_servicio), 3)


def redondear_cantidad(bruta: float, minimo: float, multiplo: float) -> float:
    """La cantidad a pedir: sube al mínimo y después al múltiplo. Sin necesidad (bruta ≤ 0) no se pide."""
    if bruta <= 0:
        return 0.0
    if multiplo <= 0:
        raise ValueError("el múltiplo debe ser positivo")
    return math.ceil(max(bruta, minimo) / multiplo - _TOLERANCIA) * multiplo


def dias_de_ventana(fecha_corte: date, primera_venta: date, parametros: Parametros) -> int:
    """Los días de la ventana: los pedidos, o menos si la historia de la empresa es más corta."""
    return max(1, min(parametros.dias_recientes, (fecha_corte - primera_venta).days + 1))


def demanda_diaria(ventas: pl.DataFrame, fecha_corte: date, dias: int) -> pl.DataFrame:
    """`dd` y `sigma` por producto × sucursal. Un día con devoluciones que superan las ventas cuenta como 0."""
    desde = fecha_corte - timedelta(days=dias - 1)
    por_dia = (
        ventas.filter(pl.col("fecha").is_between(desde, fecha_corte))
        .group_by("producto_id", "sucursal_id", "fecha")
        .agg(pl.col("cantidad").sum().clip(lower_bound=0).alias("q"))
    )
    resumen = por_dia.group_by("producto_id", "sucursal_id").agg(
        pl.col("q").sum().alias("suma"), (pl.col("q") ** 2).sum().alias("suma_cuadrados")
    )
    media = pl.col("suma") / dias
    varianza = (pl.col("suma_cuadrados") - dias * media**2) / (dias - 1) if dias > 1 else pl.lit(0.0)
    return resumen.select(
        "producto_id",
        "sucursal_id",
        media.alias("dd"),
        varianza.clip(lower_bound=0).sqrt().alias("sigma"),
    )


def calcular(items: pl.DataFrame, ventas: pl.DataFrame, fecha_corte: date, dias: int, parametros: Parametros) -> pl.DataFrame:
    """Una fila por cada fila de `items`, con los números y el motivo.

    `items`: `producto_id`, `sucursal_id`, `stock` (nulo si no hay foto), `transito`, `plazo` (nulo si no hay proveedor),
    `minimo`, `multiplo`. `ventas`: `producto_id`, `sucursal_id`, `fecha`, `cantidad`.
    """
    k = factor_seguridad(parametros.nivel_servicio)
    cobertura = parametros.dias_cobertura
    tiene_stock = pl.col("stock").is_not_null()
    tiene_plazo = pl.col("plazo").is_not_null()
    con_demanda = (
        items.join(demanda_diaria(ventas, fecha_corte, dias), on=["producto_id", "sucursal_id"], how="left")
        .with_columns(pl.col("dd").fill_null(0.0), pl.col("sigma").fill_null(0.0))
        .with_columns(
            (pl.col("stock").fill_null(0.0).clip(lower_bound=0) + pl.col("transito")).alias("posicion"),
            (k * pl.col("sigma") * pl.col("plazo").fill_null(0.0).sqrt()).alias("stock_seguridad"),
        )
        .with_columns((pl.col("dd") * pl.col("plazo").fill_null(0.0) + pl.col("stock_seguridad")).alias("punto_reorden"))
        .with_columns((pl.col("punto_reorden") + pl.col("dd") * cobertura).alias("nivel_objetivo"))
    )
    calculable = tiene_stock & tiene_plazo & (pl.col("dd") > 0)
    lote = pl.max_horizontal("minimo", "multiplo")
    resultado = con_demanda.with_columns(
        pl.when(calculable & (pl.col("posicion") <= pl.col("punto_reorden")))
        .then(pl.col("nivel_objetivo") - pl.col("posicion"))
        .otherwise(0.0)
        .alias("cantidad_bruta"),
        (calculable & (pl.col("posicion") / pl.col("dd") < pl.col("plazo"))).fill_null(False).alias("riesgo_quiebre"),
        pl.when(tiene_stock & tiene_plazo)
        .then((pl.col("posicion") - pl.col("nivel_objetivo") - lote).clip(lower_bound=0))
        .otherwise(0.0)
        .alias("exceso"),
        pl.when(tiene_stock & (pl.col("dd") > 0))
        .then(pl.col("stock").clip(lower_bound=0) / pl.col("dd"))
        .otherwise(None)
        .alias("dias_para_agotar"),
    )
    bruta = pl.col("cantidad_bruta")
    sugerida = (pl.max_horizontal(bruta, "minimo") / pl.col("multiplo") - _TOLERANCIA).ceil() * pl.col("multiplo")
    return resultado.with_columns(
        pl.when(bruta > 0).then(sugerida).otherwise(0.0).alias("sugerido"),
        pl.when(~tiene_stock)
        .then(pl.lit(MOTIVO_SIN_STOCK))
        .when(~tiene_plazo)
        .then(pl.lit(MOTIVO_SIN_PROVEEDOR))
        .when(bruta > 0)
        .then(pl.lit(MOTIVO_COMPRAR))
        .when(pl.col("exceso") > 0)
        .then(pl.lit(MOTIVO_SOBRESTOCK))
        .when(pl.col("dd") == 0)
        .then(pl.lit(MOTIVO_SIN_VENTAS))
        .otherwise(pl.lit(MOTIVO_SUFICIENTE))
        .alias("motivo"),
    )


def _n(valor: float, decimales: int = 2) -> str:
    """Un número con coma decimal y punto de miles, sin ceros de más."""
    texto = f"{valor:,.{decimales}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return texto.rstrip("0").rstrip(",") if "," in texto else texto


def explicar(fila: dict[str, Any], dias: int, parametros: Parametros) -> list[str]:
    """La explicación paso a paso de una fila de `calcular`, con los mismos números."""
    motivo = fila["motivo"]
    if motivo == MOTIVO_SIN_STOCK:
        return ["No hay stock cargado para este producto en esta sucursal: sube la planilla de stock para calcularlo."]
    if motivo == MOTIVO_SIN_PROVEEDOR:
        return ["El producto no tiene proveedor con plazo de entrega: asígnalo en la planilla de productos para calcularlo."]
    k = factor_seguridad(parametros.nivel_servicio)
    dd, sigma, plazo = fila["dd"], fila["sigma"], fila["plazo"]
    pasos = [
        f"Demanda: {_n(dd, 3)} u/día, promedio de los últimos {dias} días (desviación diaria {_n(sigma, 3)}).",
        f"Plazo de entrega: {_n(plazo)} días corridos. Durante el plazo se venden {_n(dd * plazo)} u.",
        f"Stock de seguridad: k {_n(k, 3)} (nivel de servicio {_n(parametros.nivel_servicio * 100, 1)}% por ciclo) "
        f"× {_n(sigma, 3)} × √{_n(plazo)} = {_n(fila['stock_seguridad'])} u.",
        f"Punto de reorden: {_n(dd * plazo)} + {_n(fila['stock_seguridad'])} = {_n(fila['punto_reorden'])} u.",
        f"Nivel objetivo: {_n(fila['punto_reorden'])} + {parametros.dias_cobertura} días de cobertura × {_n(dd, 3)} "
        f"= {_n(fila['nivel_objetivo'])} u.",
        f"Posición: stock {_n(max(fila['stock'], 0))} + en tránsito {_n(fila['transito'])} = {_n(fila['posicion'])} u.",
    ]
    if fila["cantidad_bruta"] > 0:
        pasos.append(
            f"La posición está en o bajo el punto de reorden: faltan {_n(fila['nivel_objetivo'])} − {_n(fila['posicion'])} "
            f"= {_n(fila['cantidad_bruta'])} u."
        )
        pasos.append(
            f"Con mínimo {_n(fila['minimo'])} y múltiplo {_n(fila['multiplo'])} del proveedor, se piden {_n(fila['sugerido'])} u."
        )
    else:
        pasos.append("La posición está sobre el punto de reorden o no hay demanda: no hace falta comprar ahora.")
    if fila["riesgo_quiebre"]:
        pasos.append(f"Riesgo de quiebre: la posición alcanza {_n(fila['posicion'] / dd, 1)} días y el plazo es {_n(plazo)}.")
    if fila["exceso"] > 0:
        pasos.append(f"Sobrestock: hay {_n(fila['exceso'])} u por sobre el nivel objetivo más un lote de compra.")
    return pasos
