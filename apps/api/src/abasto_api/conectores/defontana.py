"""Conector Defontana (02 RF-DAT-203): API REST con un token que se pide con cliente, empresa, usuario y contraseña.

La empresa crea un usuario dedicado para Abasto (RF-DAT-203.CA2); sus datos se guardan cifrados. Lo que se lee:

- Token: `GET /api/Auth?client=…&company=…&user=…&password=…` → `access_token` (va como `Bearer`).
- Bodegas (las sucursales): `GET /api/Inventory/GetStorages`.
- Productos: `GET /api/Inventory/GetProducts`; stock por bodega: `GET /api/Inventory/GetStorageStock?storageCode=…`.
- Ventas: `GET /api/Sale/GetSalebyDate?initialDate=…&endingDate=…`, con su detalle; las notas de crédito restan.
- Proveedores: `GET /api/Purchase/GetProviders`; OC: `GET /api/Purchase/GetPurchaseOrders`.

Las listas se piden de a 100 (`itemsPerPage`, `pageNumber` desde 1). Defontana publica su API en su portal de desarrolladores,
pero los nombres exactos de rutas y campos no se pudieron confirmar contra una cuenta real: todo supuesto lleva
TODO(verificar-api).
"""

from collections.abc import Mapping
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Final

from abasto_api.conectores.base import (
    Compra,
    ErrorConector,
    Producto,
    Proveedor,
    Stock,
    SucursalExterna,
    TipoDato,
    Venta,
)
from abasto_api.conectores.http import ClienteHttp, Dormir, con_reintentos

URL_BASE: Final = "https://api.defontana.com"
"""TODO(verificar-api): producción en `api.defontana.com` y pruebas en `replapi.defontana.com`."""
POR_PAGINA: Final = 100
MAX_PAGINAS: Final = 1000
_TIPOS_NOTA_CREDITO: Final = ("NC", "NCE", "NCV")
"""TODO(verificar-api): códigos de documento de las notas de crédito (`documentType`)."""


def _decimal(valor: Any) -> Decimal:
    try:
        return Decimal(str(valor if valor is not None else 0))
    except ArithmeticError:
        raise ErrorConector(f"Defontana entregó un número que no se entiende: {valor!r}.") from None


def _fecha(valor: Any) -> date:
    """TODO(verificar-api): fechas como `2026-11-17T00:00:00`."""
    try:
        return datetime.fromisoformat(str(valor)[:19]).date()
    except ValueError:
        raise ErrorConector(f"Defontana entregó una fecha que no se entiende: {valor!r}.") from None


class ConectorDefontana:
    tipos: frozenset[TipoDato] = frozenset({"proveedores", "productos", "stock", "ventas", "compras"})

    def __init__(
        self,
        http: ClienteHttp,
        *,
        cliente: str,
        empresa: str,
        usuario: str,
        contrasena: str,
        url_base: str = URL_BASE,
        dormir: Dormir | None = None,
    ) -> None:
        if not all(x.strip() for x in (cliente, empresa, usuario, contrasena)):
            raise ErrorConector(
                "Faltan datos del usuario de Defontana: cliente, empresa, usuario y contraseña.", credenciales=True
            )
        self._http = http
        self._acceso = {"client": cliente.strip(), "company": empresa.strip(), "user": usuario.strip(), "password": contrasena}
        self._url = url_base.rstrip("/")
        self._dormir = dormir
        self._token: str | None = None

    async def _pedir(self, ruta: str, params: Mapping[str, str], encabezados: Mapping[str, str]) -> Any:
        async def llamada() -> Any:
            return await self._http.pedir("GET", self._url + ruta, params=params, encabezados=encabezados)

        datos = (await con_reintentos(llamada, dormir=self._dormir)).json()
        if isinstance(datos, dict) and datos.get("success") is False:
            # TODO(verificar-api): las respuestas traen `success` y `message`.
            raise ErrorConector(f"Defontana respondió: {str(datos.get('message') or 'sin detalle')[:200]}")
        return datos

    async def _autenticar(self) -> str:
        if self._token is None:
            datos = await self._pedir("/api/Auth", self._acceso, {"Accept": "application/json"})
            token = datos.get("access_token") if isinstance(datos, dict) else None
            if not token:
                raise ErrorConector(
                    "Defontana no entregó un token: revisa cliente, empresa, usuario y contraseña.", credenciales=True
                )
            self._token = str(token)
        return self._token

    async def _get(self, ruta: str, params: Mapping[str, str] | None = None) -> Any:
        token = await self._autenticar()
        return await self._pedir(ruta, params or {}, {"Authorization": f"Bearer {token}", "Accept": "application/json"})

    async def _todas(self, ruta: str, lista: str, params: Mapping[str, str] | None = None) -> list[dict[str, Any]]:
        filas: list[dict[str, Any]] = []
        for pagina in range(1, MAX_PAGINAS + 1):
            datos = await self._get(ruta, {**(params or {}), "itemsPerPage": str(POR_PAGINA), "pageNumber": str(pagina)})
            items = datos.get(lista) if isinstance(datos, dict) else None
            if not isinstance(items, list):
                raise ErrorConector(f"Defontana respondió sin «{lista}».")
            filas.extend(items)
            total = datos.get("totalItems")
            if len(items) < POR_PAGINA or (isinstance(total, int) and len(filas) >= total):
                return filas
        raise ErrorConector("Defontana devolvió demasiadas páginas.")

    async def probar(self) -> str:
        bodegas = await self.sucursales()
        return f"Conectado a Defontana: {len(bodegas)} bodega{'s' if len(bodegas) != 1 else ''}."

    async def sucursales(self) -> list[SucursalExterna]:
        datos = await self._get("/api/Inventory/GetStorages")
        bodegas = datos.get("storageList", []) if isinstance(datos, dict) else []
        return [SucursalExterna(str(b["code"]), str(b.get("description") or b["code"])) for b in bodegas]

    async def proveedores(self) -> list[Proveedor]:
        # TODO(verificar-api): ruta y campos (`legalCode`, `name`, `email`); el plazo de entrega no viene de Defontana.
        return [
            Proveedor(str(p["legalCode"]), str(p.get("name") or p["legalCode"]), None, p.get("email") or None)
            for p in await self._todas("/api/Purchase/GetProviders", "providerList")
        ]

    async def productos(self) -> list[Producto]:
        # TODO(verificar-api): `status=0` son los activos; `cost` es el costo unitario sin IVA.
        return [
            Producto(
                str(p["code"]).strip(),
                str(p.get("name") or p["code"]),
                None if p.get("cost") is None else _decimal(p["cost"]),
                p.get("unit") or None,
            )
            for p in await self._todas("/api/Inventory/GetProducts", "productList", {"status": "0"})
        ]

    async def stock(self, hoy: date) -> list[Stock]:
        salida = []
        for bodega in await self.sucursales():
            # TODO(verificar-api): `GetStorageStock` con `productCode` y `quantity` (stock disponible).
            for s in await self._todas("/api/Inventory/GetStorageStock", "stockList", {"storageCode": bodega.id}):
                salida.append(Stock(str(s["productCode"]).strip(), bodega.id, _decimal(s.get("quantity")), hoy))
        return salida

    async def ventas(self, desde: date, hasta: date) -> list[Venta]:
        params = {"initialDate": desde.isoformat(), "endingDate": hasta.isoformat()}
        salida = []
        for v in await self._todas("/api/Sale/GetSalebyDate", "saleList", params):
            signo = Decimal(-1) if str(v.get("documentType", "")).upper() in _TIPOS_NOTA_CREDITO else Decimal(1)
            # TODO(verificar-api): la bodega de la venta (`storageCode`) y el detalle (`details` con `code` y `count`).
            bodega = str(v.get("storageCode") or "")
            for linea in v.get("details") or []:
                salida.append(
                    Venta(
                        str(linea["code"]).strip(),
                        str(linea.get("storageCode") or bodega),
                        _fecha(v["emissionDate"]),
                        signo * _decimal(linea.get("count")),
                        str(v.get("firstFolio") or "") or None,
                    )
                )
        return salida

    async def compras(self, desde: date, hasta: date) -> list[Compra]:
        # TODO(verificar-api): ruta, filtros (`fromDate`, `toDate`) y campos de la OC.
        params = {"fromDate": desde.isoformat(), "toDate": hasta.isoformat()}
        salida = []
        for oc in await self._todas("/api/Purchase/GetPurchaseOrders", "purchaseOrderList", params):
            for linea in oc.get("details") or []:
                salida.append(
                    Compra(
                        str(oc.get("number")),
                        str(oc.get("providerLegalCode") or ""),
                        _fecha(oc.get("date")),
                        str(linea["productCode"]).strip(),
                        _decimal(linea.get("quantity")),
                        oc.get("storageCode") or None,
                    )
                )
        return salida
