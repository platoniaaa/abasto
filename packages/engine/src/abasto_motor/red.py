"""Red del plan Pago, versión delgada: traslados sugeridos con exceso real, desde la bodega central y entre sucursales
(03 RF-MOT-115; decisión del fundador del 18-11-2026: si a una sucursal le sobra y a otra le falta, se traslada antes de comprar).

Corre después de `reposicion.calcular` y antes de guardar, sobre sus filas, solo si la empresa tiene `red_multisucursal` y una
bodega central activa (03 RF-MOT-110). Por producto:

    Origen, la central CD:
      E_CD          = máx(0, IP_CD − S_CD)              (S_CD = nivel objetivo de la central; 0 si no vende)
      despachable   = mín(E_CD, máx(0, F_CD))           (F = stock físico; sin comprometido en el prototipo)
    Destino j (toda sucursal que no es la central):
      N_j           = Q_bruta de j (lo que le falta para llegar a su nivel objetivo, solo si está bajo su punto de reorden)
    Si Σ N_j ≤ despachable: q_j = piso(N_j) (RF-MOT-114.CA4).
    Si no, reparto igualando cobertura (RF-MOT-114), por nivel de `prioridad_reparto` ascendente (sin prioridad, al final):
      buscar T ≥ 0 con Σ_j mín(N_j, máx(0, T × DD_j − IP_j)) = lo que queda   (bisección de 100 iteraciones)
      x_j = mín(N_j, máx(0, T × DD_j − IP_j));  los de DD_j = 0 reciben después, por código, mín(N_j, lo que quede)
      enteros por mayores restos (empate: menor cobertura (IP_j + piso(x_j)) / DD_j, luego código), sin superar N_j
    Q_bruta_j ← N_j − q_j, y la compra de j se vuelve a redondear con su mínimo y múltiplo (RF-MOT-115.CA2)

Nunca deja a la central bajo su S_CD (RF-MOT-115.CA4): solo reparte lo que le sobra.

Después, entre sucursales (`traslados_entre_sucursales`), con lo que a cada destino le sigue faltando:

    Origen i (toda sucursal que no compra el producto, también la central con lo que le quedó después de repartir):
      E_i           = máx(0, IP_i − S_i)                (lo que le sobra sobre su nivel objetivo)
      despachable_i = mín(E_i, máx(0, F_i))             (F = disponible: stock físico menos lo ya comprometido en traslados)
    Destinos en el mismo orden de cobertura; cada uno toma primero del origen con más despachable (empate por código):
      q_ij          = piso(mín(despachable_i, N_j)) y la compra de j se vuelve a redondear

Como q_ij ≤ E_i, el origen queda con IP_i − q_ij ≥ S_i: nunca bajo su nivel objetivo y, por eso, nunca bajo su punto de
reorden (s ≤ S), así que el traslado no le dispara una compra.

TODO(definitiva): la compra de la central por escalón (RF-MOT-113), la regla única de abastecimiento (RF-MOT-111) y la prueba
de costo del flete con `ruta_traslado` (RF-MOT-115, reactivo y proactivo). Aquí todo traslado con exceso real conviene. La venta
propia de la central no participa del reparto como en RF-MOT-114: ya está protegida porque solo se reparte lo que supera su S_CD.
"""

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any, Final

from abasto_motor.cantidades import piso_a_multiplo
from abasto_motor.reposicion import redondear_cantidad

MOTIVO_REACTIVO: Final = "TRASLADO_EXCESO_REACTIVO"
"""El destino se quedaría sin stock antes de que llegue una compra normal."""
MOTIVO_PROACTIVO: Final = "TRASLADO_EXCESO_PROACTIVO"
TIPO_REPARTO_CENTRAL: Final = "reparto_central"
TIPO_ENTRE_SUCURSALES: Final = "entre_sucursales"
_TOLERANCIA: Final = 1e-9


@dataclass(frozen=True)
class TrasladoSugerido:
    producto_id: str
    origen_id: str
    destino_id: str
    cantidad: float
    motivo: str
    exceso_origen: float
    """E del origen antes de repartir, para la explicación."""
    tipo: str = TIPO_REPARTO_CENTRAL
    nivel_origen: float = 0.0
    """S del origen: el nivel bajo el que nunca queda."""


def _cobertura(fila: Mapping[str, Any]) -> float:
    return math.inf if fila["dd"] <= 0 else float(fila["posicion"]) / float(fila["dd"])


@dataclass(frozen=True)
class Participante:
    id: str
    necesidad: float
    posicion: float
    dd: float
    codigo: str = ""
    prioridad: int | None = None


def _nivel(participantes: list[Participante], disponible: float) -> dict[str, float]:
    """x_j de un nivel con la bisección de RF-MOT-114 (sin redondear)."""
    if sum(p.necesidad for p in participantes) <= disponible + _TOLERANCIA:
        return {p.id: p.necesidad for p in participantes}
    con_venta = [p for p in participantes if p.dd > 0]
    x = {p.id: 0.0 for p in participantes}
    if con_venta:

        def total(t: float) -> float:
            return sum(min(p.necesidad, max(0.0, t * p.dd - p.posicion)) for p in con_venta)

        bajo, alto = 0.0, max((p.necesidad + p.posicion) / p.dd for p in con_venta)
        for _ in range(100):
            medio = (bajo + alto) / 2
            if total(medio) > disponible:
                alto = medio
            else:
                bajo = medio
        for p in con_venta:
            x[p.id] = min(p.necesidad, max(0.0, bajo * p.dd - p.posicion))
    queda = disponible - sum(x.values())
    for p in sorted((p for p in participantes if p.dd <= 0), key=lambda p: p.codigo):
        x[p.id] = min(p.necesidad, max(0.0, queda))
        queda -= x[p.id]
    return x


def repartir(participantes: list[Participante], disponible: float) -> dict[str, int]:
    """El reparto igualando cobertura de RF-MOT-114, en unidades enteras por mayores restos."""
    niveles: dict[float, list[Participante]] = {}
    for p in participantes:
        if p.necesidad > 0:
            niveles.setdefault(math.inf if p.prioridad is None else p.prioridad, []).append(p)
    crudo: dict[str, float] = {}
    queda = max(0.0, disponible)
    for clave in sorted(niveles):
        x = _nivel(niveles[clave], queda)
        crudo.update(x)
        queda -= sum(x.values())
    enteros = {i: math.floor(v + _TOLERANCIA) for i, v in crudo.items()}
    sobran = math.floor(max(0.0, disponible) + _TOLERANCIA) - sum(enteros.values())
    por_id = {p.id: p for p in participantes}

    def orden(i: str) -> tuple[float, float, str]:
        p = por_id[i]
        cobertura = math.inf if p.dd <= 0 else (p.posicion + enteros[i]) / p.dd
        return (-(crudo[i] - enteros[i]), cobertura, p.codigo)

    for i in sorted(crudo, key=orden):
        if sobran <= 0:
            break
        if crudo[i] - enteros[i] > _TOLERANCIA and enteros[i] + 1 <= por_id[i].necesidad + _TOLERANCIA:
            enteros[i] += 1
            sobran -= 1
    return enteros


def traslados_desde_central(
    filas: Iterable[dict[str, Any]],
    central_id: str,
    codigo_de: Mapping[str, str],
    prioridad_de: Mapping[str, int | None] | None = None,
) -> list[TrasladoSugerido]:
    """Sugiere los traslados y ajusta en el lugar `cantidad_bruta` y `sugerido` de cada destino.

    `filas`: las de `reposicion.calcular` como diccionarios (`producto_id`, `sucursal_id`, `stock`, `posicion`, `dd`,
    `nivel_objetivo`, `cantidad_bruta`, `minimo`, `multiplo`, `riesgo_quiebre`). `codigo_de`: sucursal → código, para el empate.
    A cada destino que recibe le agrega `traslado_recibido` y a la central `traslado_enviado`.
    """
    por_producto: dict[str, list[dict[str, Any]]] = {}
    for fila in filas:
        por_producto.setdefault(fila["producto_id"], []).append(fila)
    traslados: list[TrasladoSugerido] = []
    for producto, grupo in sorted(por_producto.items()):
        central = next((f for f in grupo if f["sucursal_id"] == central_id), None)
        if central is None or central["stock"] is None:
            continue
        exceso = max(0.0, float(central["posicion"]) - float(central["nivel_objetivo"]))
        despachable = min(exceso, max(0.0, float(central["stock"])))
        destinos = sorted(
            (f for f in grupo if f["sucursal_id"] != central_id and f["cantidad_bruta"] > 0),
            key=lambda f: (_cobertura(f), codigo_de.get(f["sucursal_id"], f["sucursal_id"])),
        )
        reparto = repartir(
            [
                Participante(
                    f["sucursal_id"],
                    float(f["cantidad_bruta"]),
                    float(f["posicion"]),
                    float(f["dd"]),
                    codigo_de.get(f["sucursal_id"], f["sucursal_id"]),
                    (prioridad_de or {}).get(f["sucursal_id"]),
                )
                for f in destinos
            ],
            despachable,
        )
        enviado = 0.0
        for destino in destinos:
            q = reparto.get(destino["sucursal_id"], 0)
            if q <= 0:
                continue
            enviado += q
            _recibir(destino, q)
            motivo = MOTIVO_REACTIVO if destino["riesgo_quiebre"] else MOTIVO_PROACTIVO
            traslados.append(
                TrasladoSugerido(
                    producto, central_id, destino["sucursal_id"], float(q), motivo, exceso, nivel_origen=central["nivel_objetivo"]
                )
            )
        if enviado:
            central["traslado_enviado"] = enviado
        if destinos and sum(float(f["cantidad_bruta"]) + reparto.get(f["sucursal_id"], 0) for f in destinos) > despachable:
            central["reparto_insuficiente"] = True  # RF-MOT-114.CA3: no alcanzó para todas
    return traslados


@dataclass
class _Origen:
    fila: dict[str, Any]
    exceso: float
    despachable: float


def _recibir(destino: dict[str, Any], q: float) -> None:
    """Descuenta lo recibido y vuelve a redondear la compra sin deshacer lo que el motor ya recortó (T1).

    El traslado solo baja la necesidad, así que la compra nunca sube sobre la que dejaron los topes y la banda de
    historia: `sin_datos` sigue en 0 y el tope por mes mayor sigue mandando. El tope de cobertura se mide sobre lo que
    llega en total, así que baja en lo recibido. Si lo que queda bajo el tope no alcanza el mínimo, no se compra.
    """
    antes = float(destino["sugerido"])
    destino["cantidad_bruta"] = float(destino["cantidad_bruta"]) - q
    nuevo = min(redondear_cantidad(destino["cantidad_bruta"], destino["minimo"], destino["multiplo"]), antes)
    if destino.get("tope_aplicado") == "cobertura":
        nuevo = min(nuevo, piso_a_multiplo(max(0.0, antes - q), destino["multiplo"]))
    if 0 < nuevo < float(destino["minimo"]) - _TOLERANCIA:
        nuevo = 0.0
    destino["sugerido"] = nuevo
    destino["traslado_recibido"] = destino.get("traslado_recibido", 0.0) + q


def traslados_entre_sucursales(
    filas: Iterable[dict[str, Any]], central_id: str | None, codigo_de: Mapping[str, str]
) -> list[TrasladoSugerido]:
    """Traslados de una sucursal a la que le sobra a otra a la que le falta; ajusta los destinos en el lugar.

    Corre después de `traslados_desde_central` (o sola, si la empresa no tiene bodega central): solo mira lo que a cada
    destino le sigue faltando. Las filas son las de `reposicion.calcular`; `stock` es el disponible.
    """
    por_producto: dict[str, list[dict[str, Any]]] = {}
    for fila in filas:
        por_producto.setdefault(fila["producto_id"], []).append(fila)
    traslados: list[TrasladoSugerido] = []
    for producto, grupo in sorted(por_producto.items()):
        origenes: list[_Origen] = []
        for fila in grupo:
            if fila["stock"] is None or fila["cantidad_bruta"] > 0:
                continue
            # La central también es origen, con lo que le quedó después de repartir (RF-MOT-115: «o la central»).
            ya = float(fila.get("traslado_enviado", 0.0))
            exceso = max(0.0, float(fila["posicion"]) - ya - float(fila["nivel_objetivo"]))
            despachable = min(exceso, max(0.0, float(fila["stock"]) - ya))
            if despachable >= 1 - _TOLERANCIA:
                origenes.append(_Origen(fila, exceso, despachable))
        if not origenes:
            continue
        destinos = sorted(
            (f for f in grupo if f["cantidad_bruta"] > 0 and f["sucursal_id"] != central_id),
            key=lambda f: (_cobertura(f), codigo_de.get(f["sucursal_id"], f["sucursal_id"])),
        )
        for destino in destinos:
            for origen in sorted(origenes, key=lambda o: (-o.despachable, codigo_de.get(o.fila["sucursal_id"], ""))):
                fila_origen = origen.fila
                q = math.floor(min(origen.despachable, float(destino["cantidad_bruta"])) + _TOLERANCIA)
                if q <= 0:
                    continue
                origen.despachable -= q
                _recibir(destino, q)
                fila_origen["traslado_enviado"] = fila_origen.get("traslado_enviado", 0.0) + q
                motivo = MOTIVO_REACTIVO if destino["riesgo_quiebre"] else MOTIVO_PROACTIVO
                traslados.append(
                    TrasladoSugerido(
                        producto,
                        fila_origen["sucursal_id"],
                        destino["sucursal_id"],
                        float(q),
                        motivo,
                        origen.exceso,
                        TIPO_REPARTO_CENTRAL if fila_origen["sucursal_id"] == central_id else TIPO_ENTRE_SUCURSALES,
                        float(fila_origen["nivel_objetivo"]),
                    )
                )
    return traslados


def numero(valor: float) -> str:
    """Un número con coma decimal, hasta 2 decimales y sin ceros de más."""
    texto = f"{valor:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return texto.rstrip("0").rstrip(",")


def explicar_traslado(traslado: TrasladoSugerido, origen: str) -> list[str]:
    """La explicación del traslado (RF-MOT-115.CA6, sin el costo del flete del prototipo)."""
    pasos = [
        f"Antes de comprar, trae {numero(traslado.cantidad)} u desde {origen}: le sobran {numero(traslado.exceso_origen)} u "
        "sobre su nivel objetivo."
    ]
    if traslado.tipo == TIPO_ENTRE_SUCURSALES:
        pasos.append(
            f"{origen} queda con al menos {numero(traslado.nivel_origen)} u, su nivel objetivo: el traslado no la deja corta."
        )
    if traslado.motivo == MOTIVO_REACTIVO:
        pasos.append("Tu sucursal se quedaría sin stock antes de que llegue una compra normal.")
    return pasos
