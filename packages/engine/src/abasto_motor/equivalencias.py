"""Códigos equivalentes (03 RF-MOT-031): la historia, el stock, el tránsito y el comprometido del antiguo pasan al sucesor.

    antiguo a → nuevo b con factor r (unidades de b por unidad de a):
        x_b,t ← x_b,t + r × x_a,t   en toda la historia (ventas, devoluciones, especiales, fotos y recepciones)
        F_b ← F_b + r × F_a;  igual con C (comprometido) y T (tránsito)
    En cadenas a → b → c todo se acumula en el último. Las relaciones que forman un ciclo se ignoran (REEMPLAZO_CICLO).
    El antiguo queda en el Paso 1 con estado `reemplazado` (CA3).

Se aplica por sucursal: el antiguo de una sucursal pasa al nuevo de esa misma sucursal. Si el nuevo no tiene fila en esa
sucursal, el antiguo se deja como está (no se inventa un ítem).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date

from abasto_motor.demanda import HistoriaDia
from abasto_motor.motor import Item


@dataclass(frozen=True)
class Equivalencia:
    antiguo_id: str
    nuevo_id: str
    factor: float = 1.0


def _destinos(equivalencias: Sequence[Equivalencia]) -> tuple[dict[str, tuple[str, float]], set[str]]:
    """antiguo → (último de la cadena, factor acumulado); y los productos en un ciclo."""
    siguiente = {e.antiguo_id: (e.nuevo_id, e.factor) for e in equivalencias}
    ciclo: set[str] = set()
    salida: dict[str, tuple[str, float]] = {}
    for inicio in siguiente:
        visto = [inicio]
        actual, factor = inicio, 1.0
        while actual in siguiente:
            nuevo, r = siguiente[actual]
            if nuevo in visto:
                ciclo.update(visto)
                break
            visto.append(nuevo)
            actual, factor = nuevo, factor * r
        else:
            salida[inicio] = (actual, factor)
    return {k: v for k, v in salida.items() if k not in ciclo}, ciclo


def _sumar(a: Mapping[date, float], b: Mapping[date, float], r: float) -> dict[date, float]:
    total = dict(a)
    for d, q in b.items():
        total[d] = total.get(d, 0.0) + r * q
    return total


def _historia(b: HistoriaDia, a: HistoriaDia, r: float) -> HistoriaDia:
    # Una foto suma solo el día en que las dos tienen foto; si solo una la tiene, el stock del otro ese día no se conoce.
    fotos = {d: q + r * a.fotos[d] for d, q in b.fotos.items() if d in a.fotos}
    fotos.update({d: q for d, q in b.fotos.items() if d not in a.fotos})
    return HistoriaDia(
        ventas_base=_sumar(b.ventas_base, a.ventas_base, r),
        devoluciones=_sumar(b.devoluciones, a.devoluciones, r),
        especiales=_sumar(b.especiales, a.especiales, r),
        fotos=fotos,
        recepciones=_sumar(b.recepciones, a.recepciones, r),
        meses_resumidos=b.meses_resumidos | a.meses_resumidos,
    )


def productos_en_ciclo(equivalencias: Sequence[Equivalencia]) -> set[str]:
    """Los productos cuyas relaciones forman un ciclo (CA4): esas relaciones no se aplican y llevan REEMPLAZO_CICLO."""
    return _destinos(equivalencias)[1]


def _marcar_ciclo(items: Sequence[Item], ciclo: set[str]) -> list[Item]:
    return [replace(i, banderas_entrada=(*i.banderas_entrada, "REEMPLAZO_CICLO")) if i.producto_id in ciclo else i for i in items]


def aplicar(items: Sequence[Item], equivalencias: Sequence[Equivalencia]) -> tuple[list[Item], set[str]]:
    """Los ítems con las equivalencias aplicadas y los productos en un ciclo, que quedan con REEMPLAZO_CICLO (CA4)."""
    destinos, ciclo = _destinos(equivalencias)
    if not destinos:
        return _marcar_ciclo(items, ciclo), ciclo
    por_clave = {(i.producto_id, i.sucursal_id): i for i in items}
    nuevos: dict[tuple[str, str], Item] = {}
    reemplazados: set[tuple[str, str]] = set()
    for item in items:
        destino = destinos.get(item.producto_id)
        if destino is None:
            continue
        clave_b = (destino[0], item.sucursal_id)
        b = nuevos.get(clave_b) or por_clave.get(clave_b)
        if b is None:
            continue
        r = destino[1]
        nuevos[clave_b] = replace(
            b,
            historia=_historia(b.historia, item.historia, r),
            stock=None if b.stock is None and item.stock is None else (b.stock or 0.0) + r * (item.stock or 0.0),
            transito=b.transito + r * item.transito,
            comprometido=b.comprometido + r * item.comprometido,
            comprometido_informado=b.comprometido_informado or item.comprometido_informado,
            comprometido_calzado=b.comprometido_calzado + r * item.comprometido_calzado,
        )
        reemplazados.add((item.producto_id, item.sucursal_id))
    salida = []
    for item in items:
        clave = (item.producto_id, item.sucursal_id)
        if clave in reemplazados:
            salida.append(replace(item, estado_ciclo_vida="reemplazado"))
        else:
            salida.append(nuevos.get(clave, item))
    return _marcar_ciclo(salida, ciclo), ciclo
