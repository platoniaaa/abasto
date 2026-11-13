"""Red del plan Pago, versión delgada: traslados sugeridos desde la bodega central con exceso real (03 RF-MOT-115).

Corre después de `reposicion.calcular` y antes de guardar, sobre sus filas, solo si la empresa tiene `red_multisucursal` y una
bodega central activa (03 RF-MOT-110). Por producto:

    Origen, la central CD:
      E_CD          = máx(0, IP_CD − S_CD)              (S_CD = nivel objetivo de la central; 0 si no vende)
      despachable   = mín(E_CD, máx(0, F_CD))           (F = stock físico; sin comprometido en el prototipo)
    Destino j (toda sucursal que no es la central):
      N_j           = Q_bruta de j (lo que le falta para llegar a su nivel objetivo, solo si está bajo su punto de reorden)
    Orden de destinos: cobertura IP_j / DD_j ascendente (el que se queda antes sin stock primero); empate por código.
      q_j           = piso(mín(despachable restante, N_j))
      Q_bruta_j    ← N_j − q_j, y la compra de j se vuelve a redondear con su mínimo y múltiplo (RF-MOT-115.CA2)
      despachable  ← despachable − q_j

Nunca deja a la central bajo su S_CD (RF-MOT-115.CA4): solo reparte lo que le sobra.

TODO(definitiva): la compra de la central por escalón (RF-MOT-113), el reparto igualando cobertura cuando a la central no le
alcanza (RF-MOT-114), la regla única de abastecimiento (RF-MOT-111), los traslados entre sucursales y la prueba de costo del
flete con `ruta_traslado` (RF-MOT-115, reactivo y proactivo). Aquí todo traslado desde la central con exceso conviene.
"""

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any, Final

from abasto_motor.reposicion import redondear_cantidad

MOTIVO_REACTIVO: Final = "TRASLADO_EXCESO_REACTIVO"
"""El destino se quedaría sin stock antes de que llegue una compra normal."""
MOTIVO_PROACTIVO: Final = "TRASLADO_EXCESO_PROACTIVO"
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
    """E_CD antes de repartir, para la explicación."""


def _cobertura(fila: Mapping[str, Any]) -> float:
    return math.inf if fila["dd"] <= 0 else float(fila["posicion"]) / float(fila["dd"])


def traslados_desde_central(
    filas: Iterable[dict[str, Any]], central_id: str, codigo_de: Mapping[str, str]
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
        enviado = 0.0
        for destino in destinos:
            q = math.floor(min(despachable, float(destino["cantidad_bruta"])) + _TOLERANCIA)
            if q <= 0:
                break
            despachable -= q
            enviado += q
            destino["cantidad_bruta"] = float(destino["cantidad_bruta"]) - q
            destino["sugerido"] = redondear_cantidad(destino["cantidad_bruta"], destino["minimo"], destino["multiplo"])
            destino["traslado_recibido"] = destino.get("traslado_recibido", 0.0) + q
            motivo = MOTIVO_REACTIVO if destino["riesgo_quiebre"] else MOTIVO_PROACTIVO
            traslados.append(TrasladoSugerido(producto, central_id, destino["sucursal_id"], float(q), motivo, exceso))
        if enviado:
            central["traslado_enviado"] = enviado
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
    if traslado.motivo == MOTIVO_REACTIVO:
        pasos.append("Tu sucursal se quedaría sin stock antes de que llegue una compra normal.")
    return pasos
