"""Fecha esperada y gracia de las OC en días hábiles de la sucursal de destino (04 RF-COM-020.CA1 y CA2).

    L          = plazo vigente del proveedor para la sucursal (03 RF-MOT-052: medido sucursal → medido proveedor → declarado
                 → defecto), en días hábiles de esa sucursal                                                   [días hábiles]
    esperada   = sumar_habiles(fecha_envio, ⌈L⌉)
    gracia     = ⌈máx(`oc_gracia_min_dias_habiles`; `oc_gracia_fraccion_plazo` × L)⌉                          [días hábiles]
    atrasada   ⇔ saldo > 0 ∧ sumar_habiles(base, gracia) < hoy, con base = fecha confirmada por el proveedor o la esperada

Las dos claves de gracia son de la empresa (nivel E de 00 §8.1): salen de la versión vigente de `configuracion_motor` y, sin
versión o sin la clave, valen sus valores por defecto.
"""

import math
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from typing import Final

from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.compras.motor_entrada import calendarios, configuracion_vigente, leer_proveedores
from abasto_motor.calendario import Calendario, plazo_habil_desde_corridos
from abasto_motor.motor import Proveedor
from abasto_motor.plazo import plazo_medido, plazo_vigente

GRACIA_MIN_DIAS_HABILES: Final = 3
"""`oc_gracia_min_dias_habiles` (00 §8.1)."""
GRACIA_FRACCION_PLAZO: Final = 0.2
"""`oc_gracia_fraccion_plazo` (00 §8.1)."""


@dataclass(frozen=True)
class Plazos:
    calendarios: Mapping[str, Calendario]
    proveedores: Mapping[str, Proveedor]
    dia: date
    gracia_min_dias_habiles: float = GRACIA_MIN_DIAS_HABILES
    gracia_fraccion_plazo: float = GRACIA_FRACCION_PLAZO

    def calendario(self, sucursal_id: object) -> Calendario:
        return self.calendarios.get(str(sucursal_id), Calendario())

    def l_vigente(self, proveedor_id: object, sucursal_id: object) -> float:
        """L del proveedor para la sucursal, en días hábiles, con la jerarquía del motor (RF-MOT-052)."""
        prov = self.proveedores.get(str(proveedor_id))
        cal = self.calendario(sucursal_id)
        if prov is None:
            return plazo_vigente(None, None, None).dias_habiles
        suc = str(sucursal_id)
        suc_med = plazo_medido(prov.plazos_observados.get(suc, ()), prov.edades_abiertas.get(suc, ()))
        prov_med = plazo_medido([x for obs in prov.plazos_observados.values() for x in obs])
        declarado = (
            plazo_habil_desde_corridos(cal, self.dia, int(prov.plazo_declarado_dias_corridos))
            if prov.plazo_declarado_dias_corridos
            else None
        )
        return plazo_vigente(suc_med, prov_med, declarado).dias_habiles

    def fecha_esperada(self, proveedor_id: object, sucursal_id: object, envio: date) -> date:
        return self.calendario(sucursal_id).sumar_habiles(envio, math.ceil(self.l_vigente(proveedor_id, sucursal_id)))

    def es_atrasada(self, proveedor_id: object, sucursal_id: object, base: date, hoy: date) -> bool:
        dias = gracia(self.l_vigente(proveedor_id, sucursal_id), self.gracia_min_dias_habiles, self.gracia_fraccion_plazo)
        return self.calendario(sucursal_id).sumar_habiles(base, dias) < hoy


def gracia(l_dias_habiles: float, minimo: float = GRACIA_MIN_DIAS_HABILES, fraccion: float = GRACIA_FRACCION_PLAZO) -> int:
    return math.ceil(max(minimo, fraccion * l_dias_habiles))


async def leer_plazos(sesion: AsyncSession, dia: date) -> Plazos:
    cals = await calendarios(sesion)
    vigente = await configuracion_vigente(sesion)
    parametros = {} if vigente is None else vigente[1]
    return Plazos(
        cals,
        await leer_proveedores(sesion, cals, dia),
        dia,
        float(parametros.get("oc_gracia_min_dias_habiles", GRACIA_MIN_DIAS_HABILES)),
        float(parametros.get("oc_gracia_fraccion_plazo", GRACIA_FRACCION_PLAZO)),
    )
