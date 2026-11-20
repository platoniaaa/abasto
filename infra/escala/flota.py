"""La flota sintética de la prueba de escala: cuántas empresas, de qué tamaño y con cuánta historia (todo inventado).

La mezcla sale del encargo de la prueba: 70 % de empresas con 1 sucursal y unos 2.000 productos, 25 % con 3 a 5 sucursales y
unos 5.000 productos, 5 % con 10 sucursales y unos 15.000 productos, cada una con 12 a 24 meses de ventas diarias.

Es determinista: la misma semilla da la misma flota, los mismos ids y, en `generar.py`, las mismas ventas. Las ventas no usan
`random` fila por fila (serían cientos de millones): salen de `azar_entero`, un generador de Lehmer escrito con aritmética
entera de 64 bits que Polars evalúa en bloque y que no depende de la versión de Polars (su `hash` sí).
"""

import random
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Final
from uuid import UUID

import polars as pl

SEMILLA_DEFECTO: Final = 20261120
FECHA_FIN: Final = date(2026, 11, 18)
"""Último día con ventas y foto de stock de toda la flota: fijo para que la flota no cambie con el día en que se genera."""

MODULO: Final = 2_147_483_647  # 2^31 - 1, primo de Mersenne del generador de Lehmer (MINSTD)
_MULTIPLICADOR: Final = 48_271


@dataclass(frozen=True)
class Tramo:
    nombre: str
    fraccion: float
    sucursales: tuple[int, int]
    productos: int


TRAMOS: Final = (
    Tramo("pequena", 0.70, (1, 1), 2_000),
    Tramo("mediana", 0.25, (3, 5), 5_000),
    Tramo("grande", 0.05, (10, 10), 15_000),
)

# Clases de rotación: fracción del surtido, probabilidad de venta en un día y unidades medias en un día con venta. Un 25 % del
# catálogo no se mueve (productos muertos), como en cualquier ferretería o minimarket con años de códigos acumulados.
CLASES: Final = (
    ("rapida", 0.10, 0.80, 6.0),
    ("media", 0.25, 0.20, 2.0),
    ("lenta", 0.40, 0.03, 1.0),
    ("muerta", 0.25, 0.0, 0.0),
)
SURTIDO_POR_SUCURSAL: Final = 0.70
"""En las empresas con varias sucursales, cada sucursal (salvo la principal) trabaja el 70 % del catálogo."""


@dataclass(frozen=True)
class EmpresaSintetica:
    numero: int
    tramo: str
    id: UUID
    nombre: str
    sucursales: tuple[UUID, ...]
    productos: int
    proveedores: int
    meses: int
    semilla: int

    @property
    def dias(self) -> int:
        return round(self.meses * 365 / 12)

    @property
    def fecha_inicio(self) -> date:
        return FECHA_FIN - timedelta(days=self.dias - 1)


def _uuid(azar: random.Random) -> UUID:
    return UUID(int=azar.getrandbits(128), version=4)


def armar_flota(total: int = 300, semilla: int = SEMILLA_DEFECTO) -> list[EmpresaSintetica]:
    """Las `total` empresas de la mezcla, en orden: primero las pequeñas, luego las medianas y al final las grandes."""
    azar = random.Random(semilla)
    cuantas = [round(total * t.fraccion) for t in TRAMOS]
    cuantas[0] += total - sum(cuantas)
    flota = []
    numero = 0
    for tramo, n in zip(TRAMOS, cuantas, strict=True):
        for _ in range(n):
            numero += 1
            n_suc = azar.randint(*tramo.sucursales)
            flota.append(
                EmpresaSintetica(
                    numero=numero,
                    tramo=tramo.nombre,
                    id=_uuid(azar),
                    nombre=f"Escala {numero:03d} {tramo.nombre.capitalize()} de Prueba SpA",
                    sucursales=tuple(_uuid(azar) for _ in range(n_suc)),
                    productos=round(tramo.productos * azar.uniform(0.9, 1.1)),
                    proveedores=max(5, round(tramo.productos / 100 * azar.uniform(0.6, 1.4))),
                    meses=azar.randint(12, 24),
                    semilla=azar.getrandbits(30),
                )
            )
    return flota


def azar_entero(*partes: pl.Expr | int) -> pl.Expr:
    """Un entero pseudoaleatorio en [1, 2^31 - 2] a partir de enteros (índices y semillas), igual en cualquier versión de Polars.

    Mezcla las partes con primos y aplica tres pasos de Lehmer; ningún producto intermedio pasa de 2^47, así que Int64 no
    se desborda.
    """
    primos = (7_919, 104_729, 1_299_709, 15_485_863, 179_424_673)
    x: pl.Expr = pl.lit(0, dtype=pl.Int64)
    for primo, parte in zip(primos, partes, strict=False):
        valor = parte if isinstance(parte, pl.Expr) else pl.lit(parte, dtype=pl.Int64)
        x = (x + (valor.cast(pl.Int64) % MODULO) * primo) % MODULO
    x = x + 1
    for _ in range(3):
        x = (x * _MULTIPLICADOR) % MODULO
    return x


def uniforme(*partes: pl.Expr | int) -> pl.Expr:
    """Un número en (0, 1) a partir de `azar_entero`."""
    return azar_entero(*partes) / MODULO


def resumen(flota: list[EmpresaSintetica]) -> dict[str, dict[str, int]]:
    """Cuántas empresas, sucursales y productos hay por tramo (para el informe)."""
    salida: dict[str, dict[str, int]] = {}
    for e in flota:
        t = salida.setdefault(e.tramo, {"empresas": 0, "sucursales": 0, "productos": 0, "pares": 0})
        t["empresas"] += 1
        t["sucursales"] += len(e.sucursales)
        t["productos"] += e.productos
        t["pares"] += e.productos + round(e.productos * SURTIDO_POR_SUCURSAL) * (len(e.sucursales) - 1)
    return salida
