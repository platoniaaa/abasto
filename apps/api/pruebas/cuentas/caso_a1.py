"""El caso A1 de las pruebas de compras (10 días alternando 3 y 5 u hasta AYER, stock 30, PV1 con plazo 9, MOQ 24 y
múltiplo 12), calculado a mano con las reglas de 03 en días hábiles.

AYER es una fecha fija de los datos (el motor corta en la última fecha de los datos, no en el reloj): miércoles
18-03-2026, sin feriados en la ventana de ventas ni en la del plazo, así la corrida no cambia con el día de la semana en que
corre la prueba (antes, un plazo que cruzaba un fin de semana cambiaba L y con él S y el riesgo de quiebre). Los días
hábiles se cuentan igual aquí con lunes a viernes y los feriados sembrados (no regionales): DD = unidades / días hábiles
desde la primera venta (o el promedio de los meses cerrados, si los 10 días cruzan un fin de mes), L = días hábiles de
(D, D + 9], R = 5 por defecto, σ = 0 (menos de 2 meses) y S = DD × (R + L). Sin red, Q = S − 30 y se redondea al MOQ y al
múltiplo. Con la fecha fija: DD = 40 / 8 = 5, L = 7, S = 60, Q = 30 → 36 y riesgo de quiebre (30 / 5 = 6 < 7).
"""

import json
import math
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

AYER = date(2026, 3, 18)  # miércoles; ventas del lunes 9 al miércoles 18 (8 días hábiles), L = 7 días hábiles
VENTAS = {AYER - timedelta(days=i): (3 if i % 2 == 0 else 5) for i in range(10)}


@dataclass(frozen=True)
class CasoA1:
    dd: float
    plazo: int
    nivel: float
    falta: float
    compra: float


def _ultimo_dia(d: date) -> date:
    siguiente = date(d.year + d.month // 12, d.month % 12 + 1, 1)
    return siguiente - timedelta(days=1)


def caso_a1(cuentas: Any, stock: float = 30) -> CasoA1:
    feriados = {f for (f,) in cuentas.filas("SELECT fecha FROM abasto.feriado WHERE tipo <> 'regional'")}

    def habil(d: date) -> bool:
        return d.weekday() < 5 and d not in feriados

    def habiles(desde: date, hasta: date) -> int:
        return sum(1 for i in range((hasta - desde).days + 1) if habil(desde + timedelta(days=i)))

    d = AYER
    primera = min(VENTAS)
    cerrados = sorted({(x.year, x.month) for x in VENTAS if _ultimo_dia(x) <= d})
    if cerrados:
        dds = []
        for anio, mes in cerrados:
            inicio = max(primera, date(anio, mes, 1))
            unidades = sum(q for x, q in VENTAS.items() if (x.year, x.month) == (anio, mes))
            dds.append(unidades / habiles(inicio, _ultimo_dia(inicio)))
        dd = sum(dds) / len(dds)
    else:
        dd = sum(VENTAS.values()) / habiles(primera, d)
    plazo = habiles(d + timedelta(days=1), d + timedelta(days=9))
    nivel = dd * (5 + plazo)
    falta = max(0.0, nivel - stock)
    # Con u > 0 el redondeo bajaría, pero IP + q quedaría bajo S − SS = S: sube al múltiplo (03 §3.10).
    compra = 0.0 if falta <= 0 else 12.0 * math.ceil(max(falta, 24.0) / 12 - 1e-9)
    return CasoA1(dd, plazo, nivel, falta, compra)


HISTORIA_CORTA_PERMITIDA: dict[str, int] = {"sin_datos_min_dias_corridos": 0, "semaforo_rojo_historia_meses": 0}
"""El caso A1 tiene 10 días de ventas: con las reglas de historia mínima (confianza T1) no se sugeriría nada y sus sugerencias
serían provisionales. Las pruebas que lo usan son de órdenes, aprobación, canales y red, no de historia: su empresa lleva
una versión de `configuracion_motor` sin esas reglas. Las reglas mismas las prueban `test_historia_minima*.py`."""


def permitir_historia_corta(cuentas: Any, empresa: Any) -> None:
    """Una versión nueva de `configuracion_motor` de `empresa` (copia de la vigente) con `HISTORIA_CORTA_PERMITIDA`."""
    cuentas.ejecutar(
        "INSERT INTO abasto.configuracion_motor (empresa_id, version, parametros, motivo) "
        "SELECT %(e)s, coalesce(max(version), 0) + 1, coalesce((SELECT parametros FROM abasto.configuracion_motor "
        "WHERE empresa_id = %(e)s ORDER BY version DESC LIMIT 1), '{}'::jsonb) || CAST(%(p)s AS jsonb), "
        "'pruebas del caso A1: 10 días de ventas' FROM abasto.configuracion_motor WHERE empresa_id = %(e)s",
        e=empresa,
        p=json.dumps(HISTORIA_CORTA_PERMITIDA),
    )


def permitir_historia_corta_de(cuentas: Any, cab: dict[str, str]) -> None:
    """`permitir_historia_corta` de la empresa activa de la sesión de `cab`."""
    sesion = cuentas.cliente.get("/api/v1/sesion", headers=cab)
    assert sesion.status_code == 200, sesion.text
    permitir_historia_corta(cuentas, sesion.json()["empresa_activa"]["id"])
