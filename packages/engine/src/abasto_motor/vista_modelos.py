"""Selector de modelo con vista previa (spec 2026-11-25, T4): qué pasaría con cada modelo de reposición, sin guardar nada.

El motor sigue eligiendo el modelo de cada producto (`arbol`); la persona puede cambiarlo y antes ve, para cada uno de los 5
modos, la cantidad, el monto y los días de cobertura. Todo sale de `calcular_fila` sobre la **misma** `EntradaFila`, con la
política vigente (nivel de servicio, piso y mínimo fijo se conservan) y los topes y bandas de historia de T1 ya aplicados.
La vista previa no incluye el Paso 13 (monto mínimo del proveedor) ni la red entre sucursales: la pantalla lo dice al pie.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any, Final

from abasto_motor.arbol import (
    ALCANCES_POR_ESPECIFICIDAD,
    CONTRA_PEDIDO,
    MINIMO_FIJO,
    MINIMO_MAXIMO,
    MOTIVO_FUERA_DEL_PLAN,
    NO_COMPRAR,
    PERIODICO,
    TEXTO_MODO,
    Configuracion,
    EntradaFila,
    Politica,
    calcular_fila,
    segmento,
)
from abasto_motor.explicacion import n
from abasto_motor.motor import Entrada, Item, preparar

MODOS: Final = (PERIODICO, MINIMO_MAXIMO, MINIMO_FIJO, CONTRA_PEDIDO, NO_COMPRAR)
PIE_VISTA_PREVIA: Final = "Sin contar el mínimo de compra del proveedor ni traslados entre sucursales."
TEXTO_SIN_DATOS: Final = "Me faltan datos; súbeme más meses."
TEXTO_CICLO_VIDA: Final = "Lo marcaste como descontinuado, en liquidación o reemplazado (o es un kit): no se cambia el modelo."
TEXTO_CRITICO: Final = "Es un producto crítico: para dejar de tenerlo, cámbialo en el producto mismo."
TEXTO_MINIMO_GRUPO: Final = "El mínimo fijo se elige producto por producto."
TEXTO_MINIMO_SIN_DATOS: Final = "Me faltan datos: para un mínimo fijo, escribe tú cuántas unidades quieres tener."
TEXTO_FUERA_DEL_PLAN: Final = "Este producto queda fuera de los que calcula tu plan."
TEXTO_REGLA_PROPIA: Final = "Este producto tiene su propia regla: sigue con {modelo}."
TEXTO_REGLA_PROPIA_SUCURSAL: Final = "En esta sucursal tiene su propia regla: sigue con {modelo}."
LIMITE_PRODUCTOS: Final = 300
"""Productos por vista previa (5 cálculos por producto); límite propio, independiente del plan."""


@dataclass(frozen=True)
class OpcionModelo:
    modo: str
    sugerido: float
    monto_clp: float
    cobertura_dias_habiles: float | None
    """Días hábiles que alcanza lo que tienes más lo que pides, al ritmo de venta del motor: (IP + Q) / d."""
    cobertura_dias_corridos: float | None
    motivo: str
    es_actual: bool
    es_del_motor: bool
    bloqueado: str | None
    """Texto si el modo no aplica a este producto (p. ej. crítico en un grupo); los números son los que de verdad quedarían."""
    minimo_fijo: float | None = None
    """En `minimo_fijo`: las unidades que mantendría (la de la política, el piso o un mínimo provisional)."""
    minimo_lo_calcula_abasto: bool = False
    """En `minimo_fijo`: el mínimo no lo fijó la persona (ni es su piso): lo calculó Abasto, bajo los topes de seguridad."""
    nota: str | None = None
    es_provisional: bool = False
    """En rojo por historia o semáforo: para pedir hay que marcar «Entiendo que es provisional» con cualquier modelo."""
    cantidad_minima_posible: float | None = None


def _sin_modo(p: Politica | None) -> Politica | None:
    if p is None or p.modo is None:
        return p
    sin = replace(p, modo=None, origen_modo=None, motivo=None)
    vacia = sin.csl is None and sin.piso is None and sin.minimo_fijo is None
    return None if vacia else sin


def _tope_con_bodega_vacia(e: EntradaFila, cfg: Configuracion, base: Politica, m: float) -> float | None:
    """Lo más que dejan pedir los topes de seguridad (mes mayor y cobertura; los de rojo con poca historia) con la bodega vacía.

    Un mínimo guardado como regla del producto no lo recorta ningún tope en las corridas siguientes; por eso el mínimo que
    calcula Abasto nunca pasa de esto: con cualquier stock, lo que pida queda bajo los topes de hoy.
    """
    vacia = replace(e, stock=0.0, transito=0.0, comprometido=0.0, comprometido_calzado=0.0)
    politica = replace(base, modo=MINIMO_FIJO, origen_modo="producto", motivo=None, minimo_fijo=m)
    tope = calcular_fila(replace(vacia, politica=politica), cfg).get("tope_unidades")
    return None if tope is None else float(tope)


def _minimo_provisional(
    e: EntradaFila, cfg: Configuracion, actual: Politica, del_motor: dict[str, Any]
) -> tuple[float, str | None, bool]:
    """Las unidades de `minimo_fijo` cuando la persona no fijó un mínimo: el piso, el del árbol o lo de un intervalo de venta.

    Devuelve (unidades, nota, si lo calculó Abasto). El que calcula Abasto queda bajo los topes de seguridad de la banda.
    """
    if actual.minimo_fijo:
        return float(actual.minimo_fijo), None, False
    piso = actual.piso or e.piso
    if piso:
        return float(piso), f"Sin un mínimo fijado, uso tu piso de {n(piso)} u.", False
    if del_motor["modo"] == MINIMO_FIJO and del_motor.get("minimo_fijo"):
        m = float(del_motor["minimo_fijo"])
        nota = f"Uso el mínimo que calcula Abasto: {n(m)} u."
    else:
        pi = e.espera + e.revision + e.plazo
        m = float(max(1, math.ceil(e.dd * pi - 1e-9)))
        nota = f"Sin un mínimo fijado, uso uno provisional de {n(m)} u. (lo que vendes en {n(pi)} días hábiles)."
    tope = _tope_con_bodega_vacia(e, cfg, actual, m)
    if tope is not None and m > tope + 1e-9:
        m = max(1.0, tope)
        nota = f"Sin un mínimo fijado, uso uno provisional de {n(m)} u.: es lo más que dejan pedir los topes de seguridad."
    return m, nota, True


def _regla_mas_especifica(origen_modo: str | None, alcance: str) -> bool:
    """Si el modo vigente viene de un alcance más específico que `alcance` (RF-MOT-075: esa regla gana y no cambia)."""
    orden = list(ALCANCES_POR_ESPECIFICIDAD)
    if origen_modo not in orden or alcance not in orden:
        return False
    return orden.index(origen_modo) < orden.index(alcance)


def _opcion(fila: dict[str, Any], e: EntradaFila, modo: str, *, actual: str, del_motor: str) -> OpcionModelo:
    dd = float(fila["dd"])
    q = float(fila["sugerido"])
    ip = float(fila["posicion"])
    habiles = (ip + q) / dd if dd > 0 and fila["stock"] is not None else None
    corridos = habiles * 365 / e.h_anio if habiles is not None and e.h_anio > 0 else None
    minimo = fila.get("minimo_fijo")
    return OpcionModelo(
        modo=modo,
        sugerido=q,
        monto_clp=float(fila["monto_sugerido_clp"]),
        cobertura_dias_habiles=habiles,
        cobertura_dias_corridos=corridos,
        motivo=str(fila["motivo"]),
        es_actual=modo == actual,
        es_del_motor=modo == del_motor,
        bloqueado=None,
        minimo_fijo=None if minimo is None else float(minimo),
        nota=TEXTO_SIN_DATOS if fila.get("banda_historia") == "sin_datos" else None,
        es_provisional=bool(fila.get("es_referencial")),
        cantidad_minima_posible=fila.get("cantidad_minima_posible"),
    )


def opciones_de_modelo(
    e: EntradaFila, cfg: Configuracion, politica_actual: Politica | None, alcance: str = "producto"
) -> list[OpcionModelo]:
    """Los 5 modos para un producto × sucursal, con lo que el motor sugeriría en cada uno (topes de T1 incluidos).

    `alcance` es dónde se guardaría la elección: `producto`, o `proveedor` / `segmento` para un grupo (en un grupo, un
    crítico no puede quedar en no comprar ni contra pedido, y el mínimo fijo no aplica: se elige producto por producto).
    """
    actual_pol = politica_actual or Politica()
    fila_actual = calcular_fila(replace(e, politica=politica_actual), cfg)
    fila_motor = calcular_fila(replace(e, politica=_sin_modo(politica_actual)), cfg)
    actual, del_motor = str(fila_actual["modo"]), str(fila_motor["modo"])
    fuera = actual_pol.motivo == MOTIVO_FUERA_DEL_PLAN
    minimo, nota_minimo, minimo_calculado = _minimo_provisional(e, cfg, actual_pol, fila_motor)
    piso_fijado = bool(actual_pol.piso or e.piso)
    # Una regla más específica que la que se guardaría (p. ej. la del producto, en un grupo) le gana: ese producto no cambia.
    propia = _regla_mas_especifica(actual_pol.origen_modo, alcance)
    opciones: list[OpcionModelo] = []
    for modo in MODOS:
        if modo == actual or propia:
            fila = fila_actual
        elif modo == del_motor and actual_pol.modo is None:
            fila = fila_motor
        else:
            politica = replace(
                actual_pol, modo=modo, origen_modo=alcance, motivo=None,
                minimo_fijo=minimo if modo == MINIMO_FIJO else actual_pol.minimo_fijo,
            )  # fmt: skip
            fila = calcular_fila(replace(e, politica=politica), cfg)
        opcion = _opcion(fila, e, modo, actual=actual, del_motor=del_motor)
        bloqueado = None
        if fuera:
            bloqueado = TEXTO_FUERA_DEL_PLAN
        elif fila["paso_arbol"] == 1 and fila["modo"] != modo:
            bloqueado = TEXTO_CICLO_VIDA
        elif propia and modo != actual:
            texto = TEXTO_REGLA_PROPIA_SUCURSAL if str(actual_pol.origen_modo).endswith("_sucursal") else TEXTO_REGLA_PROPIA
            bloqueado = texto.format(modelo=TEXTO_MODO[actual])
        elif modo == MINIMO_FIJO and alcance != "producto":
            bloqueado = TEXTO_MINIMO_GRUPO
        elif modo == MINIMO_FIJO and fila["banda_historia"] == "sin_datos" and not (actual_pol.minimo_fijo or piso_fijado):
            # Sin datos solo se respeta lo que fijó la persona: un mínimo provisional no es suyo, así que no se sugiere.
            bloqueado = TEXTO_MINIMO_SIN_DATOS
            cobertura = opcion.cobertura_dias_habiles
            if cobertura is not None and opcion.sugerido:
                cobertura -= opcion.sugerido / float(fila["dd"])
            corridos = cobertura * 365 / e.h_anio if cobertura is not None and e.h_anio > 0 else None
            opcion = replace(
                opcion, sugerido=0.0, monto_clp=0.0, cobertura_dias_habiles=cobertura, cobertura_dias_corridos=corridos
            )
        elif fila["modo"] != modo:
            bloqueado = (
                TEXTO_CRITICO if e.es_critico else f"Con este producto, el modelo queda en {TEXTO_MODO[str(fila['modo'])]}."
            )
        nota = opcion.nota
        calculado = False
        if modo == MINIMO_FIJO and fila is not fila_actual and fila is not fila_motor:
            nota = nota or nota_minimo
            calculado = minimo_calculado
        elif modo == MINIMO_FIJO and actual_pol.modo is None and minimo_calculado and not propia:
            # El árbol ya eligió mínimo fijo: su M no lo fijó la persona. Al guardarlo, se guarda bajo los topes (`minimo`).
            calculado = True
            opcion = replace(opcion, minimo_fijo=minimo)
        opciones.append(replace(opcion, bloqueado=bloqueado, nota=nota, minimo_lo_calcula_abasto=calculado))
    return opciones


@dataclass(frozen=True)
class VistaFila:
    producto_id: str
    sucursal_id: str
    codigo: str
    segmento: str
    opciones: list[OpcionModelo]


def vista_previa(
    entrada: Entrada,
    *,
    producto_ids: Sequence[str] | None = None,
    proveedor_id: str | None = None,
    segmento_codigo: str | None = None,
    alcance: str = "producto",
) -> list[VistaFila]:
    """Las opciones de modelo de los productos elegidos (por lista, por proveedor o por segmento), sin guardar nada."""
    ids = None if producto_ids is None else set(producto_ids)

    def incluir(item: Item) -> bool:
        if ids is not None and item.producto_id not in ids:
            return False
        return proveedor_id is None or item.proveedor_id == proveedor_id

    salida: list[VistaFila] = []
    for p in preparar(entrada, incluir):
        e = p.entrada_fila
        seg = segmento(e.frecuencia.clase, e.clase_valor, e.es_critico)
        if segmento_codigo is not None and seg != segmento_codigo:
            continue
        opciones = opciones_de_modelo(e, entrada.configuracion, e.politica, alcance)
        salida.append(VistaFila(e.producto_id, e.sucursal_id, e.codigo, seg, opciones))
    return salida
