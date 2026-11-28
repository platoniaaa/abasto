"""Conector Bsale (02 RF-DAT-202): API REST pública con `access_token`, según la documentación pública de Bsale.

Lo que se lee:

- Sucursales: `GET /v1/offices.json`.
- Productos: `GET /v1/variants.json?expand=[product]` (cada variante es un producto de Abasto, por su `code`) y su costo
  promedio en `GET /v1/variants/{id}/costs.json`.
- Stock por sucursal: `GET /v1/stocks.json?officeid=…`, con `quantityAvailable` como stock (RF-DAT-202.CA1).
- Ventas: `GET /v1/documents.json?emissiondaterange=[desde,hasta]&expand=[details,document_type,office]`; las notas de
  crédito restan.
- Compras: las recepciones de stock, `GET /v1/stocks/receptions.json` (solo se cuentan; ver `base.TIPOS_QUE_SE_CARGAN`).

Toda lista se pide de a 50 (`limit` y `offset`, el máximo de Bsale). Bsale no tiene maestro de proveedores.
Cada supuesto del formato que no se pudo confirmar contra una cuenta real lleva TODO(verificar-api).
"""

from collections.abc import Mapping
from datetime import UTC, date, datetime, time
from decimal import Decimal
from typing import Any, Final

from abasto_api.conectores.base import Compra, ErrorConector, Producto, Stock, SucursalExterna, TipoDato, Venta
from abasto_api.conectores.http import ClienteHttp, Dormir, con_reintentos

URL_BASE: Final = "https://api.bsale.io"
"""TODO(verificar-api): Bsale Chile también publica `api.bsale.cl`; confirmar cuál responde a los tokens de clientes chilenos."""
POR_PAGINA: Final = 50
MAX_PAGINAS: Final = 2000
"""Tope de páginas por lista (100.000 filas): una paginación que no termina no deja la sincronización colgada."""
MAX_COSTOS: Final = 5000
"""Costos que se piden por sincronización (uno por variante). TODO(verificar-api): un endpoint de costos en lote."""


def _decimal(valor: Any) -> Decimal:
    try:
        return Decimal(str(valor if valor is not None else 0))
    except ArithmeticError:
        raise ErrorConector(f"Bsale entregó un número que no se entiende: {valor!r}.") from None


def _fecha_de_bsale(valor: Any) -> date:
    """`emissionDate` es un tiempo Unix en segundos de la fecha a las 00:00 UTC. TODO(verificar-api): zona horaria."""
    return datetime.fromtimestamp(int(valor), tz=UTC).date()


def _unix(dia: date) -> int:
    return int(datetime.combine(dia, time(0, 0), tzinfo=UTC).timestamp())


def _es_nota_de_credito(tipo: Mapping[str, Any]) -> bool:
    """TODO(verificar-api): `document_type.isCreditNote` (1 o 0); si falta, se mira el nombre."""
    if "isCreditNote" in tipo:
        return str(tipo["isCreditNote"]) == "1"
    return "credito" in str(tipo.get("name", "")).lower().replace("é", "e")


class ConectorBsale:
    tipos: frozenset[TipoDato] = frozenset({"productos", "stock", "ventas", "compras"})

    def __init__(self, http: ClienteHttp, token: str, *, url_base: str = URL_BASE, dormir: Dormir | None = None) -> None:
        if not token.strip():
            raise ErrorConector("Falta el access_token de Bsale.", credenciales=True)
        self._http = http
        self._token = token.strip()
        self._url = url_base.rstrip("/")
        self._dormir = dormir
        self._codigos: dict[str, str] | None = None
        """Id de variante activa → código de Abasto."""

    async def _get(self, ruta: str, params: Mapping[str, str] | None = None) -> Any:
        encabezados = {"access_token": self._token, "Accept": "application/json"}

        async def llamada() -> Any:
            return await self._http.pedir("GET", self._url + ruta, params=params, encabezados=encabezados)

        return (await con_reintentos(llamada, dormir=self._dormir)).json()

    async def _todas(self, ruta: str, params: Mapping[str, str] | None = None) -> list[dict[str, Any]]:
        """Todas las páginas: `items` de cada una hasta que llega una incompleta o se alcanza `count`."""
        filas: list[dict[str, Any]] = []
        for pagina in range(MAX_PAGINAS):
            datos = await self._get(ruta, {**(params or {}), "limit": str(POR_PAGINA), "offset": str(pagina * POR_PAGINA)})
            items = datos.get("items") if isinstance(datos, dict) else None
            if not isinstance(items, list):
                raise ErrorConector("Bsale respondió una lista sin «items».")
            filas.extend(items)
            total = datos.get("count")
            if len(items) < POR_PAGINA or (isinstance(total, int) and len(filas) >= total):
                return filas
        raise ErrorConector("Bsale devolvió demasiadas páginas; revisa los filtros del conector.")

    async def probar(self) -> str:
        sucursales = await self.sucursales()
        return f"Conectado a Bsale: {len(sucursales)} sucursal{'es' if len(sucursales) != 1 else ''}."

    async def sucursales(self) -> list[SucursalExterna]:
        # TODO(verificar-api): `state` 0 es activa y 1 inactiva, como en las variantes.
        return [
            SucursalExterna(str(o["id"]), str(o.get("name") or o["id"]))
            for o in await self._todas("/v1/offices.json")
            if str(o.get("state", 0)) == "0"
        ]

    async def proveedores(self) -> list[Any]:
        return []

    async def _variantes(self, estado: str = "0") -> list[dict[str, Any]]:
        """`state` 0 son las activas y 1 las inactivas."""
        return await self._todas("/v1/variants.json", {"expand": "[product]", "state": estado})

    @staticmethod
    def _codigo(variante: Mapping[str, Any]) -> str:
        """El código de Abasto: `code` (SKU); si falta, el de barras; si tampoco, el id de Bsale."""
        return str(variante.get("code") or variante.get("barCode") or variante["id"]).strip()

    async def _codigos_por_id(self) -> dict[str, str]:
        if self._codigos is None:
            self._codigos = {str(v["id"]): self._codigo(v) for v in await self._variantes()}
        return self._codigos

    async def _codigos_de_ventas(self) -> dict[str, str]:
        """Todas las variantes: una venta de un producto que hoy está inactivo sigue siendo suya."""
        activas = await self._codigos_por_id()
        return {str(v["id"]): self._codigo(v) for v in await self._variantes("1")} | activas

    async def productos(self) -> list[Producto]:
        variantes = await self._variantes()
        self._codigos = {str(v["id"]): self._codigo(v) for v in variantes}
        salida = []
        for n, v in enumerate(variantes):
            producto = v.get("product") or {}
            nombre = " ".join(x for x in (str(producto.get("name") or "").strip(), str(v.get("description") or "").strip()) if x)
            costo = None
            if n < MAX_COSTOS:
                # TODO(verificar-api): `averageCost` en pesos sin IVA.
                costos = await self._get(f"/v1/variants/{v['id']}/costs.json")
                if isinstance(costos, dict) and costos.get("averageCost") is not None:
                    costo = _decimal(costos["averageCost"])
            salida.append(Producto(self._codigo(v), nombre or self._codigo(v), costo))
        return salida

    async def stock(self, hoy: date) -> list[Stock]:
        codigos = await self._codigos_por_id()
        salida = []
        for sucursal in await self.sucursales():
            for s in await self._todas("/v1/stocks.json", {"officeid": sucursal.id}):
                variante = str((s.get("variant") or {}).get("id", ""))
                if variante not in codigos:
                    continue  # una variante inactiva: no es un producto de Abasto
                salida.append(Stock(codigos[variante], sucursal.id, _decimal(s.get("quantityAvailable")), hoy))
        return salida

    async def ventas(self, desde: date, hasta: date) -> list[Venta]:
        """Una línea que no se puede resolver sale con el código vacío: la carga la cuenta como omitida."""
        codigos = await self._codigos_de_ventas()
        params = {
            "emissiondaterange": f"[{_unix(desde)},{_unix(hasta)}]",
            "expand": "[details,document_type,office]",
            "state": "0",
        }
        salida = []
        for d in await self._todas("/v1/documents.json", params):
            signo = Decimal(-1) if _es_nota_de_credito(d.get("document_type") or {}) else Decimal(1)
            oficina = str((d.get("office") or {}).get("id", ""))
            fecha = _fecha_de_bsale(d["emissionDate"])
            # TODO(verificar-api): con más de 25 líneas, `details` puede venir paginado (`details.href`).
            detalle = d.get("details") or {}
            lineas = detalle.get("items", [])
            numero = str(d.get("number") or "")
            for linea in lineas:
                variante = str((linea.get("variant") or {}).get("id", ""))
                cantidad = signo * _decimal(linea.get("quantity"))
                salida.append(Venta(codigos.get(variante, ""), oficina, fecha, cantidad, numero))
            total = detalle.get("count")
            if isinstance(total, int):  # de las líneas que no vinieron en la primera tanda tampoco se sabe el producto
                salida.extend(Venta("", oficina, fecha, Decimal(0), numero) for _ in range(total - len(lineas)))
        return salida

    async def compras(self, desde: date, hasta: date) -> list[Compra]:
        # TODO(verificar-api): filtro por fecha (`admissiondaterange`) y forma del detalle de la recepción.
        params = {"admissiondaterange": f"[{_unix(desde)},{_unix(hasta)}]", "expand": "[details]"}
        codigos = await self._codigos_por_id()
        salida = []
        for r in await self._todas("/v1/stocks/receptions.json", params):
            for linea in (r.get("details") or {}).get("items", []):
                variante = str((linea.get("variant") or {}).get("id", ""))
                if variante in codigos:
                    salida.append(
                        Compra(
                            str(r.get("document") or r.get("id")),
                            str(r.get("note") or ""),
                            _fecha_de_bsale(r.get("admissionDate", 0)),
                            codigos[variante],
                            _decimal(linea.get("quantity")),
                            str((r.get("office") or {}).get("id", "")) or None,
                        )
                    )
        return salida
