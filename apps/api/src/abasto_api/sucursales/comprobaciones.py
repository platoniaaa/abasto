"""Los registros que crecen por bloque: lo que impide eliminar o desactivar una sucursal (decisión T11-6).

Cada bloque registra su comprobación junto con su tabla; una prueba de `calidad` exige que las claves de
`COMPROBACIONES_DE_DATOS` sean exactamente las tablas de `TABLAS_CON_DATOS_DE_SUCURSAL` que ya existen (patrón de D21 y D22).
Los dos registros están vacíos en B1.
"""

from collections.abc import Awaitable, Callable, Mapping, Sequence
from types import MappingProxyType
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

ComprobacionDeDatos = Callable[[AsyncSession, UUID], Awaitable[bool]]
"""`True` si la tabla tiene filas de la sucursal (eso impide eliminarla)."""

ComprobacionDePendientes = Callable[[AsyncSession, UUID], Awaitable[Mapping[str, Sequence[str]]]]
"""Los documentos pendientes de la sucursal, por clave `ordenes_compra` o `traslados` (eso impide desactivarla)."""

TABLAS_CON_DATOS_DE_SUCURSAL: Mapping[str, str] = MappingProxyType(
    {
        "carga_archivo": "B3",
        "foto_stock": "B3",
        "venta": "B3",
        "comprometido": "B3",
        "traslado": "B5",
        "orden_compra": "B6",
        "recepcion": "B6",
    }
)
"""Cada tabla con datos de una sucursal y el bloque que registra su comprobación junto con ella."""

COMPROBACIONES_DE_DATOS: dict[str, ComprobacionDeDatos] = {}
COMPROBACIONES_DE_PENDIENTES: dict[str, ComprobacionDePendientes] = {}


def registrar_comprobacion_de_datos(tabla: str, comprobar: ComprobacionDeDatos, *, reemplazar: bool = False) -> None:
    """Registra la comprobación de `tabla`. `ValueError` si la tabla no es de `TABLAS_CON_DATOS_DE_SUCURSAL` o ya tiene una."""
    if tabla not in TABLAS_CON_DATOS_DE_SUCURSAL:
        raise ValueError(f"{tabla} no es una tabla con datos de sucursal")
    if tabla in COMPROBACIONES_DE_DATOS and not reemplazar:
        raise ValueError(f"{tabla} ya tiene comprobación; usa reemplazar=True para cambiarla")
    COMPROBACIONES_DE_DATOS[tabla] = comprobar


def registrar_comprobacion_de_pendientes(nombre: str, comprobar: ComprobacionDePendientes, *, reemplazar: bool = False) -> None:
    """Registra la comprobación de pendientes `nombre`. `ValueError` si ya existe y no se pidió `reemplazar`."""
    if nombre in COMPROBACIONES_DE_PENDIENTES and not reemplazar:
        raise ValueError(f"{nombre} ya tiene comprobación; usa reemplazar=True para cambiarla")
    COMPROBACIONES_DE_PENDIENTES[nombre] = comprobar
