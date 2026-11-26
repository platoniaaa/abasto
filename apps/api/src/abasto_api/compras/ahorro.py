"""Lo que habrías ahorrado (confianza T6): las cuatro partes de `abasto_motor.ahorro` con los datos de la empresa.

- Horas: productos con sugerencia (corridas de los últimos 30 días) y órdenes armadas en los últimos 30 días que no se
  anularon (ni las que descartó la persona ni los borradores que Abastín rearmó o dejó sin compra), por los minutos
  de `configuracion_motor` (`ahorro_minutos_por_producto` / `ahorro_minutos_por_pedido`).
- Días sin stock evitados y plata parada liberada: de la prueba con el pasado (`compras.simulacion`, T5).
- Costo de pedir: la frecuencia óptima de los proveedores (`compras.proveedores.frecuencias`, T3); en Gratis, solo de los
  proveedores con ficha completa del plan (los mismos que muestran la frecuencia en su ficha).

Abasto calcula: todos los números salen del motor. No guarda nada. `calcular=False` usa solo la prueba con el pasado que ya
esté en caché (el tablero y la tarjeta de Inicio no la disparan porque tarda) y devuelve `None` si no hay. El mensaje del
lunes por correo o WhatsApp sí la calcula, en el trabajador (`abastin.matutino.linea_para_canal`).
"""

from typing import Any, Final

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.compras import motor_entrada, simulacion
from abasto_api.compras import proveedores as fichas
from abasto_api.compras.comprador import texto_clp
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_motor.ahorro import (
    FALTA_COSTO_PEDIR,
    FALTA_FOTOS,
    FALTA_FRECUENCIA_ACTUAL,
    FALTA_HISTORIA,
    PARTE_COSTO,
    Ahorro,
    calcular_ahorro,
    entrada_ahorro,
)
from abasto_motor.arbol import configuracion_desde
from abasto_motor.explicacion import n
from abasto_motor.simulacion import ResultadoSimulacion

DIAS_DEL_MES: Final = 30
LEYENDA: Final = "Son estimaciones de Abasto con tus datos. Tú decides qué hacer."
NOTA: Final = (
    "Los días sin stock y la plata parada salen de la prueba con el pasado: es una simulación con tus ventas reales. "
    "El ahorro en pedidos es a futuro, con el costo de pedir que pusiste."
)
TEXTO_FALTA: Final = {
    FALTA_HISTORIA: "Necesito más historia para calcular esto.",
    FALTA_FOTOS: "Necesito fotos de stock más seguidas para calcular esto.",
    FALTA_COSTO_PEDIR: "Pon el costo de pedir de tus proveedores para ver este ahorro.",
    FALTA_FRECUENCIA_ACTUAL: "Pon en la ficha de tus proveedores cada cuánto les pides hoy para ver este ahorro.",
}
TEXTO_SIN_GANANCIA: Final = "En esto no habrías ganado."

_CONTEOS: Final = text(
    """
    SELECT (SELECT count(DISTINCT (r.producto_id, r.sucursal_id))
              FROM abasto.resultado_motor r JOIN abasto.corrida_motor c ON c.id = r.corrida_id
             WHERE c.creado_en >= now() - make_interval(days => :dias) AND r.sugerido > 0) AS productos,
           (SELECT count(*) FROM abasto.orden_compra o
             WHERE o.creado_en >= now() - make_interval(days => :dias) AND o.estado <> 'anulada') AS pedidos
    """
)


async def _simulacion(sesion: AsyncSession, calcular: bool) -> tuple[bool, ResultadoSimulacion | None]:
    """(hay resultado para mostrar, la simulación). Sin ventas o con un error de validación, la simulación queda vacía."""
    if not calcular:
        guardada = await simulacion.en_cache(sesion)
        return guardada is not None, guardada
    try:
        return True, await simulacion.correr_simulacion(sesion)
    except ErrorAbasto as error:
        if error.codigo != CodigoError.VALIDACION:
            raise
        return True, None


async def ahorro(sesion: AsyncSession, *, calcular: bool = True) -> tuple[Ahorro, ResultadoSimulacion | None] | None:
    """Las cuatro partes del ahorro y la simulación de la que salen; con `calcular=False`, `None` si no está en caché."""
    hay, sim = await _simulacion(sesion, calcular)
    if not hay:
        return None
    frecuencias = await fichas.frecuencias(sesion)
    optimizados = await fichas.optimizados(sesion)
    if optimizados is not None:
        frecuencias = {p: f for p, f in frecuencias.items() if p in optimizados}
    conteos = (await sesion.execute(_CONTEOS, {"dias": DIAS_DEL_MES})).one()
    vigente = await motor_entrada.configuracion_vigente(sesion)
    cfg = configuracion_desde(vigente[1] if vigente else {})
    lista = [frecuencias[p] for p in sorted(frecuencias, key=str)]
    return calcular_ahorro(entrada_ahorro(sim, lista, int(conteos.productos), int(conteos.pedidos), cfg)), sim


def _valor(parte: dict[str, Any]) -> float | None:
    v = parte["valor"]
    return None if v is None else round(float(v), 1)


def salida(a: Ahorro, sim: ResultadoSimulacion | None) -> dict[str, Any]:
    """El ahorro listo para la pantalla y para Abastín: las cuatro partes por separado, cada una con su cómo lo calculé."""
    horas = a.detalle[0]
    suficiente = sim is not None and sim.suficiente
    return {
        "disponible": True,
        "horas_mes": round(a.horas_mes, 1),
        "minutos_por_producto": horas["minutos_por_producto"],
        "minutos_por_pedido": horas["minutos_por_pedido"],
        "quiebres_evitados_dias": a.quiebres_evitados_dias,
        "inmovilizado_liberado_clp": None if a.inmovilizado_liberado_clp is None else round(a.inmovilizado_liberado_clp),
        "costo_pedidos_ahorro_anual_clp": (
            None if a.costo_pedidos_ahorro_anual_clp is None else round(a.costo_pedidos_ahorro_anual_clp)
        ),
        "partes_sin_dato": a.partes_sin_dato,
        "partes": [
            {
                "parte": d["parte"],
                "valor": _valor(d),
                "formula": d["formula"],
                "formula_con_numeros": d["formula_con_numeros"],
                "origen": d["origen"],
                "falta": d["falta"],
                "texto_falta": None if d["falta"] is None else TEXTO_FALTA[d["falta"]],
                "sin_ganancia": d["sin_ganancia"],
                "texto_sin_ganancia": TEXTO_SIN_GANANCIA if d["sin_ganancia"] else None,
                "provisional": bool(d.get("provisional", False)),
            }
            for d in a.detalle
        ],
        "desde": sim.desde if suficiente and sim is not None else None,
        "hasta": sim.hasta if suficiente and sim is not None else None,
        "leyenda": LEYENDA,
        "nota": NOTA,
    }


def sin_calcular() -> dict[str, Any]:
    """Lo que ve el tablero cuando la prueba con el pasado no está en caché: el botón para calcular."""
    return {
        "disponible": False,
        "horas_mes": None,
        "minutos_por_producto": None,
        "minutos_por_pedido": None,
        "quiebres_evitados_dias": None,
        "inmovilizado_liberado_clp": None,
        "costo_pedidos_ahorro_anual_clp": None,
        "partes_sin_dato": [],
        "partes": [],
        "desde": None,
        "hasta": None,
        "leyenda": LEYENDA,
        "nota": NOTA,
    }


def linea_semanal(a: Ahorro) -> str | None:
    """La línea del resumen semanal de Abastín: solo formato de las partes con ahorro; sin ninguna, `None`."""
    pasado: list[str] = []
    if a.horas_mes > 0:
        pasado.append(f"unas {n(a.horas_mes, 1)} horas al mes en revisar y pedir")
    if a.quiebres_evitados_dias:
        dias = "1 día" if a.quiebres_evitados_dias == 1 else f"{n(a.quiebres_evitados_dias, 0)} días"
        pasado.append(f"{dias} sin stock evitados en los últimos 3 meses")
    if a.inmovilizado_liberado_clp:
        pasado.append(f"{texto_clp(a.inmovilizado_liberado_clp)} menos de plata parada en bodega, en promedio")
    costo = next((d for d in a.detalle if d["parte"] == PARTE_COSTO), {})
    provisional = " (es provisional: sale de productos con pocos meses de ventas)" if costo.get("provisional") else ""
    futuro = (
        f"podrías ahorrar unos {texto_clp(a.costo_pedidos_ahorro_anual_clp)} al año pidiendo cada cuánto conviene{provisional}"
        if a.costo_pedidos_ahorro_anual_clp
        else None
    )
    if not pasado and futuro is None:
        return None
    texto = "Lo que habrías ahorrado con Abasto (es una simulación con tus datos): " + "; ".join(pasado) if pasado else ""
    if futuro:
        texto = f"{texto}. Además, {futuro}" if texto else f"Con Abasto {futuro}"
    return texto + "."
