"""Doble de la API (y de la web) para las pruebas de la comprobación de despliegue: un `httpx.AsyncClient` sobre un
`MockTransport` y un reloj simulado que avanza lo que se duerme, así que ninguna prueba espera de verdad."""

import httpx

RUTA_SALUD = "/api/v1/salud"
RUTA_LISTA = "/api/v1/salud/lista"


class ApiFalsa:
    """Responde 502 mientras el reloj simulado esté por debajo de `responde_502_hasta`; después, `version` en la ruta de salud y
    `lista` (200 o 503) en la de lista. Con `tiempos_agotados`, la ruta de lista no contesta (`httpx.ReadTimeout`). Cualquier otra
    ruta (por ejemplo un gancho de despliegue) responde 200. La página principal de la web lleva el texto de `pagina`."""

    def __init__(
        self,
        responde_502_hasta: float,
        version: str,
        lista: int,
        tiempos_agotados: bool = False,
        pagina: str = "",
    ) -> None:
        self.responde_502_hasta = responde_502_hasta
        self.version = version
        self.lista = lista
        self.tiempos_agotados = tiempos_agotados
        self.pagina = pagina
        self.ahora = 0.0
        self.pedidas: list[str] = []
        self.cliente = httpx.AsyncClient(transport=httpx.MockTransport(self._responder))

    def reloj(self) -> float:
        return self.ahora

    async def dormir(self, segundos: float) -> None:
        self.ahora += segundos

    def _responder(self, pedido: httpx.Request) -> httpx.Response:
        self.pedidas.append(str(pedido.url))
        if self.ahora < self.responde_502_hasta:
            return httpx.Response(502, text="Bad Gateway")
        ruta = pedido.url.path
        if ruta == RUTA_SALUD:
            return httpx.Response(200, json={"estado": "ok", "version": self.version, "esquema": "abc"})
        if ruta == RUTA_LISTA:
            if self.tiempos_agotados:
                raise httpx.ReadTimeout("sin respuesta", request=pedido)
            return httpx.Response(self.lista, json={"estado": "lista", "esquema": "abc"})
        if ruta == "/" and self.pagina:
            return httpx.Response(200, text=self.pagina)
        return httpx.Response(200)
