"""Límites de tasa de la API (06 RF-SEG-017.CA2 a CA5; D35).

Los contadores son ventanas móviles en memoria del proceso (una cola de instantes por clave y sujeto, de largo a lo más el
límite); `_por_minuto` son 60 s, `_por_hora` 3.600 s y `_por_dia` 86.400 s móviles, no el día calendario de Santiago. Solo cuentan
los consumos aceptados. B1 corre una sola instancia (D2 de B0), que es la condición de RF-SEG-017.CA2 para el contador en memoria:
el contador compartido en Postgres llega con la segunda instancia (B10).

Los valores salen de `configuracion_plataforma` y rigen en `RECARGA_CLAVES_SEGUNDOS` o menos (RF-SEG-017.CA4).
"""

import logging
import math
import time
from collections import deque
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from fastapi import Request
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine

from abasto_api.bd.adaptador import ErrorBaseInalcanzable, leer_claves_plataforma
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.ip_cliente import ip_del_cliente

if TYPE_CHECKING:
    from abasto_api.claves import ClavesSolicitud

RECARGA_CLAVES_SEGUNDOS = 300
"""Cada cuánto se vuelven a leer las claves de la base: el cambio de un límite rige en 5 min o menos (06 RF-SEG-017.CA4)."""
VENTANA_POR_SUFIJO: Mapping[str, int] = {"_por_minuto": 60, "_por_hora": 3600, "_por_dia": 86400}
CLAVE_DE_LA_WEB = "tasa_correo_cuenta_por_destinatario_hora"
"""La única clave `tasa_*` que no cuenta la API sino la web (contador en la base de la web)."""

SUJETO_POR_CLAVE: Mapping[str, Literal["usuario", "empresa", "origen", "remitente", "destino", "plataforma"]] = {
    "tasa_api_lectura_por_minuto": "usuario",
    "tasa_api_escritura_por_minuto": "usuario",
    "tasa_cargas_por_hora": "empresa",
    "tasa_invitaciones_por_dia": "empresa",
    "tasa_solicitudes_plan_por_dia": "empresa",
    "tasa_recalculo_por_hora": "empresa",
    "tasa_abastin_por_minuto": "usuario",
    "tasa_abastin_por_dia": "usuario",
    "tasa_exportaciones_por_hora": "usuario",
    "tasa_correos_oc_por_dia": "empresa",
    "tasa_correos_oc_nueva_por_dia": "empresa",
    "tasa_webhooks_por_minuto": "origen",
    "tasa_enlace_proveedor_por_minuto": "origen",
    "tasa_enlace_proveedor_token_por_minuto": "origen",
    "tasa_codigos_canal_por_hora": "usuario",
    "tasa_vinculos_teams_por_hora": "remitente",
    "tasa_codigos_whatsapp_empresa_por_dia": "empresa",
    "tasa_codigos_whatsapp_destino_por_dia": "destino",
    "tasa_codigos_whatsapp_plataforma_por_dia": "plataforma",
    "tasa_webhooks_remitente_por_minuto": "remitente",
    "tasa_enlaces_whatsapp_por_hora": "usuario",
    "tasa_vinculos_whatsapp_por_hora": "remitente",
    "tasa_invitaciones_whatsapp_por_dia": "empresa",
    "tasa_reuniones_por_dia": "empresa",
    "tasa_consulta_invitacion_por_minuto": "origen",
}
"""La columna "Clave del conteo" de 06 RF-SEG-017, por clave de configuración. `remitente` es el número de WhatsApp o la persona
de Teams que manda el mensaje; `destino`, el SHA-256 del número al que va; `plataforma`, un solo contador para todas."""

_REGISTRO = logging.getLogger("abasto_api.autenticacion.tasa")


def ventana_de(clave: str) -> int:
    """Los segundos de la ventana móvil de esa clave, según su sufijo (`_por_minuto`, `_por_hora` o `_por_dia`)."""
    for sufijo, segundos in VENTANA_POR_SUFIJO.items():
        if clave.endswith(sufijo):
            return segundos
    raise ValueError(f"La clave {clave!r} no termina en un sufijo de ventana conocido")


@dataclass(frozen=True)
class LimiteTasa:
    """Cuántos consumos caben en la ventana de una clave."""

    clave: str
    limite: int
    ventana_segundos: int


MAX_SUJETOS = 100_000
"""Tope de pares (clave, sujeto) en memoria. Un sujeto lo puede elegir quien llama (la IP, el hash de un token inventado): sin
tope, la tabla crecería hasta botar el proceso de 512 MB de Render Free. Al pasarlo se barren los vencidos y, si aún sobran,
se olvidan los más antiguos (pierden su conteo, que es el mal menor frente a quedarse sin memoria)."""
BARRIDO_CADA_SEGUNDOS = 60.0
"""Cada cuánto se barren las colas cuya ventana ya pasó entera."""


class LimitadorTasa:
    """Contadores de ventana móvil en memoria, uno por clave y sujeto, con tope de memoria (`MAX_SUJETOS`)."""

    def __init__(self, reloj: Callable[[], float] = time.monotonic, max_sujetos: int = MAX_SUJETOS) -> None:
        self._reloj = reloj
        self._instantes: dict[tuple[str, str], deque[float]] = {}
        self._ventanas: dict[str, int] = {}
        self._max_sujetos = max_sujetos
        self._barrido_en = reloj()

    def __len__(self) -> int:
        return len(self._instantes)

    def _barrer(self, ahora: float) -> None:
        """Borra las colas vacías o cuya ventana ya pasó entera; si aún se pasa del tope, olvida las más antiguas."""
        self._barrido_en = ahora
        vencidas = [k for k, cola in self._instantes.items() if not cola or ahora - cola[-1] >= self._ventanas.get(k[0], 86400)]
        for k in vencidas:
            del self._instantes[k]
        sobran = len(self._instantes) - self._max_sujetos
        if sobran >= 0:
            for k in list(self._instantes)[: sobran + 1]:
                del self._instantes[k]

    def _cola(self, limite: LimiteTasa, sujeto: str, ahora: float) -> deque[float]:
        self._ventanas[limite.clave] = limite.ventana_segundos
        llave = (limite.clave, sujeto)
        cola = self._instantes.get(llave)
        if cola is None:
            if len(self._instantes) >= self._max_sujetos or ahora - self._barrido_en >= BARRIDO_CADA_SEGUNDOS:
                self._barrer(ahora)
            cola = self._instantes[llave] = deque()
        while cola and ahora - cola[0] >= limite.ventana_segundos:
            cola.popleft()
        return cola

    def consumir(self, limite: LimiteTasa, sujeto: str) -> None:
        """Cuenta un consumo de `sujeto`; si ya se alcanzó el límite, 429 `DEMASIADAS_SOLICITUDES` con `Retry-After`."""
        ahora = self._reloj()
        cola = self._cola(limite, sujeto, ahora)
        if len(cola) >= limite.limite:
            masantiguo = cola[0] if cola else ahora  # con límite 0 la cola está vacía: se espera la ventana entera
            espera = max(1, math.ceil(masantiguo + limite.ventana_segundos - ahora))
            raise ErrorAbasto(
                CodigoError.DEMASIADAS_SOLICITUDES,
                mensaje=f"Hiciste muchas solicitudes seguidas. Espera {espera} segundos y vuelve a intentar.",
                reintentar_en_segundos=espera,
            )
        cola.append(ahora)

    def consumir_varios(self, limite: LimiteTasa, sujeto: str, cantidad: int) -> None:
        """Todo o nada: cuenta `cantidad` consumos de `sujeto` solo si caben todos; si no, 429 sin contar ninguno."""
        if cantidad <= 0:
            return
        ahora = self._reloj()
        cola = self._cola(limite, sujeto, ahora)
        if len(cola) + cantidad > limite.limite:
            masantiguo = cola[0] if cola else ahora
            espera = max(1, math.ceil(masantiguo + limite.ventana_segundos - ahora))
            raise ErrorAbasto(
                CodigoError.DEMASIADAS_SOLICITUDES,
                mensaje=f"Hiciste muchas solicitudes seguidas. Espera {espera} segundos y vuelve a intentar.",
                reintentar_en_segundos=espera,
            )
        cola.extend([ahora] * cantidad)


def claves_tasa_de_la_api(valores: Mapping[str, object]) -> dict[str, int]:
    """Las claves `tasa_*` que cuenta la API, con su límite: las de sufijo conocido, sin la que cuenta la web."""
    claves: dict[str, int] = {}
    for clave, valor in valores.items():
        if clave.startswith("tasa_") and clave != CLAVE_DE_LA_WEB and clave.endswith(tuple(VENTANA_POR_SUFIJO)):
            if isinstance(valor, bool) or not isinstance(valor, int):
                raise ValueError(f"El límite {clave} debe ser un entero")
            claves[clave] = valor
    return claves


class CacheClavesSolicitud:
    """Las claves de plataforma que usa cada solicitud, guardadas `RECARGA_CLAVES_SEGUNDOS` y releídas después."""

    def __init__(self, reloj: Callable[[], float] = time.monotonic) -> None:
        self._reloj = reloj
        self._claves: ClavesSolicitud | None = None
        self._intento_en: float | None = None

    async def vigentes(self, motor: AsyncEngine) -> ClavesSolicitud:
        """Las claves vigentes. Carga en la primera llamada y relee cuando pasaron `RECARGA_CLAVES_SEGUNDOS` o más.

        Si la base falla, sigue con lo último (o con la semilla, si nunca cargó) y lo registra.
        """
        from abasto_api.claves import ClavesSolicitud

        ahora = self._reloj()
        if self._claves is not None and self._intento_en is not None and ahora - self._intento_en < RECARGA_CLAVES_SEGUNDOS:
            return self._claves
        base = self._claves or ClavesSolicitud.por_defecto()
        self._intento_en = ahora
        try:
            valores = await leer_claves_plataforma(motor, ClavesSolicitud.nombres())
            self._claves = base.con_valores(valores)
        except (ErrorBaseInalcanzable, DBAPIError, ValueError) as error:
            _REGISTRO.warning("No se leyeron las claves de tasa de la base (%s); siguen las anteriores.", type(error).__name__)
            self._claves = base
        return self._claves


def exigir_tasa(clave: str, ambito: str = "") -> Callable[[Request], Awaitable[None]]:
    """Dependencia de FastAPI: cuenta un consumo de `clave` para su sujeto (persona, empresa u origen) o responde 429.

    Con `ambito`, el mismo límite se cuenta aparte (otro contador para el mismo sujeto)."""
    if clave not in SUJETO_POR_CLAVE:
        raise ValueError(f"La clave {clave!r} no es un límite de tasa de la API")

    async def dependencia(solicitud: Request) -> None:
        sujeto_de = SUJETO_POR_CLAVE[clave]
        if sujeto_de == "usuario":
            sujeto = str(solicitud.state.contexto_solicitud.usuario_id)
        elif sujeto_de == "empresa":
            sujeto = str(solicitud.state.contexto_solicitud.contexto.empresa_id)
        else:  # por origen sirve también en rutas públicas, sin sesión
            sujeto = ip_del_cliente(solicitud)
        claves = await solicitud.app.state.claves_solicitud.vigentes(solicitud.app.state.motores.api)
        solicitud.app.state.limitador.consumir(claves.limite(clave), f"{ambito}:{sujeto}" if ambito else sujeto)

    return dependencia
