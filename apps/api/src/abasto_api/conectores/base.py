"""La interfaz común de los conectores: lo que todo sistema de ventas y stock entrega a Abasto, ya en sus campos canónicos.

Cada conector traduce su sistema a estas filas; nada más. Validar, resolver códigos y guardar lo hace el mismo camino de la carga
de Excel (`conectores.normalizar` → `compras.lector` y `compras.servicio`). Las sucursales llegan con el id del sistema del
cliente (`sucursal_externa`); el mapeo a las sucursales de Abasto lo hace `normalizar` con `conector.mapeo_sucursales`.

Los números (stock, cantidades, costos) vienen tal cual del sistema del cliente: el conector no calcula ni estima nada.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Final, Literal, Protocol

TipoDato = Literal["proveedores", "productos", "stock", "ventas", "compras"]
TIPOS_DATO: Final[tuple[TipoDato, ...]] = ("proveedores", "productos", "stock", "ventas", "compras")
"""En este orden se sincronizan: los proveedores y productos antes que el stock y las ventas que los nombran."""
TIPOS_QUE_SE_CARGAN: Final = ("proveedores", "productos", "stock", "ventas")
"""Los que Abasto ya guarda (las planillas de `compras.planillas`). Las compras se leen y se cuentan en la bitácora; guardarlas
como OC externas es de 02 RF-DAT-090 (TODO(definitiva))."""


class ErrorConector(Exception):  # noqa: N818 -- el nombre dice lo que pasó
    """Una falla del sistema del cliente, en palabras para la persona. `transitorio` se reintenta; `credenciales` no."""

    def __init__(self, mensaje: str, *, transitorio: bool = False, credenciales: bool = False) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje[:500]
        self.transitorio = transitorio
        self.credenciales = credenciales


@dataclass(frozen=True)
class SucursalExterna:
    id: str
    nombre: str


@dataclass(frozen=True)
class Proveedor:
    codigo: str
    nombre: str
    plazo_dias_corridos: int | None = None
    correo: str | None = None


@dataclass(frozen=True)
class Producto:
    codigo: str
    descripcion: str
    costo: Decimal | None = None
    """Costo unitario sin IVA, si el sistema lo da. Sin costo, `normalizar` deja el que Abasto ya tenía."""
    unidad: str | None = None
    proveedor: str | None = None


@dataclass(frozen=True)
class Stock:
    codigo_producto: str
    sucursal_externa: str
    stock: Decimal
    fecha: date


@dataclass(frozen=True)
class Venta:
    codigo_producto: str
    sucursal_externa: str
    fecha: date
    cantidad: Decimal
    """Unidades; una nota de crédito llega en negativo."""
    numero_documento: str | None = None


@dataclass(frozen=True)
class Compra:
    numero: str
    proveedor: str
    fecha: date
    codigo_producto: str
    cantidad: Decimal
    sucursal_externa: str | None = None


class Conector(Protocol):
    """Un sistema con API (Bsale, Defontana). Cada método puede lanzar `ErrorConector`."""

    tipos: frozenset[TipoDato]
    """Lo que este sistema entrega; lo demás no se pide."""

    async def probar(self) -> str:
        """Un pedido liviano que prueba las credenciales; devuelve una frase para la persona («Conectado: 3 sucursales»)."""
        ...

    async def sucursales(self) -> list[SucursalExterna]: ...

    async def proveedores(self) -> list[Proveedor]: ...

    async def productos(self) -> list[Producto]: ...

    async def stock(self, hoy: date) -> list[Stock]: ...

    async def ventas(self, desde: date, hasta: date) -> list[Venta]: ...

    async def compras(self, desde: date, hasta: date) -> list[Compra]: ...
