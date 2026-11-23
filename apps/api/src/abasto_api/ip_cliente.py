"""La IP real de quien llama, detrás del proxy de la nube, para los límites de tasa por origen (06 RF-SEG-017; B10).

Sin configuración (local, ci) vale la IP del socket, como antes. En la nube hay dos fuentes de confianza, en este orden:

1. **La web**, cuando llama a la API en nombre de un visitante (enlace del proveedor): manda la IP del visitante en
   `X-Abasto-Ip-Cliente` junto con `X-Abasto-Clave-Web`. Solo se cree si la clave coincide con `ABASTO_IP_CLAVE_WEB`
   (comparación en tiempo constante); así nadie que llame directo a la API puede elegir su propia IP.
2. **El proxy delante de la API** (Render): `ABASTO_IP_CABECERA` nombra la cabecera (`x-forwarded-for` en Render,
   `cf-connecting-ip` detrás de Cloudflare) y `ABASTO_IP_SALTOS` cuántos proxies de confianza agregan su entrada al final de
   `X-Forwarded-For` (1 en Render). Se toma la entrada que dejó el proxy más externo de confianza, nunca la primera, que la
   escribe quien llama.

Un valor que no es una IP válida se ignora y se usa la del socket.
"""

import hmac
import ipaddress
import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

from fastapi import Request

CABECERA_IP_WEB: Final = "x-abasto-ip-cliente"
CABECERA_CLAVE_WEB: Final = "x-abasto-clave-web"
DESCONOCIDA: Final = "desconocido"


@dataclass(frozen=True)
class OpcionesIp:
    cabecera: str | None = None
    saltos: int = 1
    clave_web: str | None = None

    @classmethod
    def del_entorno(cls, entorno: Mapping[str, str] = os.environ) -> OpcionesIp:
        cabecera = entorno.get("ABASTO_IP_CABECERA", "").strip().lower() or None
        texto = entorno.get("ABASTO_IP_SALTOS", "").strip() or "1"
        try:
            saltos = int(texto)
        except ValueError:
            raise ValueError("ABASTO_IP_SALTOS debe ser un entero de 1 a 5") from None
        if not 1 <= saltos <= 5:  # noqa: PLR2004
            raise ValueError("ABASTO_IP_SALTOS debe ser un entero de 1 a 5")
        clave = entorno.get("ABASTO_IP_CLAVE_WEB", "").strip() or None
        return cls(cabecera, saltos, clave)


def _ip_valida(texto: str | None) -> str | None:
    if not texto:
        return None
    try:
        return str(ipaddress.ip_address(texto.strip()))
    except ValueError:
        return None


def ip_de_cabeceras(cabeceras: Mapping[str, str], socket: str | None, opciones: OpcionesIp) -> str:
    """La IP según `opciones`; `cabeceras` con nombres en minúsculas (como las de Starlette)."""
    if opciones.clave_web is not None:
        clave = cabeceras.get(CABECERA_CLAVE_WEB, "")
        if clave and hmac.compare_digest(clave.encode(), opciones.clave_web.encode()):
            if (ip := _ip_valida(cabeceras.get(CABECERA_IP_WEB))) is not None:
                return ip
    if opciones.cabecera is not None and (valor := cabeceras.get(opciones.cabecera)):
        partes = [p.strip() for p in valor.split(",") if p.strip()]
        if len(partes) >= opciones.saltos and (ip := _ip_valida(partes[-opciones.saltos])) is not None:
            return ip
    return _ip_valida(socket) or socket or DESCONOCIDA


def ip_del_cliente(solicitud: Request) -> str:
    """La IP de la solicitud. Las opciones se leen del entorno una vez por aplicación (`app.state.opciones_ip`)."""
    estado = solicitud.app.state
    opciones: OpcionesIp | None = getattr(estado, "opciones_ip", None)
    if opciones is None:
        opciones = OpcionesIp.del_entorno()
        estado.opciones_ip = opciones
    socket = solicitud.client.host if solicitud.client is not None else None
    return ip_de_cabeceras(solicitud.headers, socket, opciones)
