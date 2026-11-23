"""Las opciones de correo de la API y del trabajador, leídas del entorno (06 RF-ARQ-010, RF-ARQ-001.CA5; Tarea 7 de B1).

`Configuracion` no lleva estas variables: son de correo y solo las lee este módulo. La API y el trabajador leen
`CORREO_CLAVE_TRABAJADOR`; la clave de correo de la web no pasa por aquí.
"""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from pydantic import SecretStr

from abasto_api.config import Configuracion, ErrorConfiguracion
from abasto_api.correo.remitentes import (
    PEDIDOS_DEFECTO,
    REMITENTE_ABASTIN_DEFECTO,
    REMITENTE_FACTURACION_DEFECTO,
    RESPONDER_A_DEFECTO,
    Remitentes,
)
from abasto_api.ubicaciones import RAIZ_REPO

AMBIENTES_SIN_PROVEEDOR = ("local", "ci")
"""En estos ambientes el correo va al buzón de archivos y no hace falta la clave del proveedor."""
WEB_URL_DEFECTO = "http://localhost:3000"
REMITENTE_DEFECTO = "Abasto <no-responder@abasto.test>"
VARIABLE_CLAVE = "CORREO_CLAVE_TRABAJADOR"
VARIABLE_PROVEEDOR = "ABASTO_CORREO_PROVEEDOR"
PROVEEDOR_RESEND = "resend"
PROVEEDORES = ("", PROVEEDOR_RESEND)
"""Vacío = sin proveedor real (como antes de B10); `resend` = Resend con `CORREO_CLAVE_TRABAJADOR`."""


@dataclass(frozen=True)
class OpcionesCorreo:
    """Lo que necesita el correo de la API y del trabajador."""

    ambiente: str
    carpeta_buzon: Path
    web_url_base: str
    remitente: str
    clave_proveedor: SecretStr | None
    clave_enlaces: SecretStr | None = None
    """`CURSOR_CLAVE_HMAC`, de la que se deriva la firma de los enlaces de baja de los correos."""
    proveedor: str = ""
    """`ABASTO_CORREO_PROVEEDOR`: vacío o `resend`. En `local` y `ci` no se usa (manda el buzón)."""
    clave_enlaces_proveedor: SecretStr | None = None
    """`ABASTO_ENLACES_CLAVE` (en local y CI, si falta, la del cursor): firma el enlace del proveedor del correo de la OC."""
    responder_a: str | None = None
    """`ABASTO_CORREO_RESPONDER_A`: «responder a» de todos menos pedidos cuando el mensaje no trae uno propio."""
    remitente_abastin: str = REMITENTE_ABASTIN_DEFECTO
    remitente_facturacion: str = REMITENTE_FACTURACION_DEFECTO
    pedidos: str | None = None
    """`ABASTO_CORREO_PEDIDOS`: solo la dirección de los pedidos; `None` = salen con `remitente`."""

    @property
    def remitentes(self) -> Remitentes:
        return Remitentes(self.remitente, self.remitente_abastin, self.remitente_facturacion, self.pedidos, self.responder_a)


def _valor(entorno: Mapping[str, str], nombre: str) -> str | None:
    valor = entorno.get(nombre, "").strip()
    return valor or None


def opciones_de_correo(config: Configuracion, entorno: Mapping[str, str] = os.environ) -> OpcionesCorreo:
    """Las opciones del ambiente de `config`. Lanza `ErrorConfiguracion` si falta la clave o la URL de la web no es válida."""
    carpeta = _valor(entorno, "ABASTO_BUZON_DIR")
    web = (_valor(entorno, "ABASTO_WEB_URL") or WEB_URL_DEFECTO).rstrip("/")
    if not web.startswith(("http://", "https://")):
        raise ErrorConfiguracion("ABASTO_WEB_URL", "ABASTO_WEB_URL debe empezar con http:// o https://.")
    proveedor = (_valor(entorno, VARIABLE_PROVEEDOR) or "").lower()
    if proveedor not in PROVEEDORES:
        raise ErrorConfiguracion(VARIABLE_PROVEEDOR, f"{VARIABLE_PROVEEDOR} solo admite: resend.")
    clave = _valor(entorno, VARIABLE_CLAVE)
    if clave is None and config.ambiente not in AMBIENTES_SIN_PROVEEDOR:
        raise ErrorConfiguracion(
            VARIABLE_CLAVE, f"Falta la variable de entorno {VARIABLE_CLAVE} en el ambiente {config.ambiente}."
        )
    return OpcionesCorreo(
        ambiente=config.ambiente,
        carpeta_buzon=Path(carpeta) if carpeta else RAIZ_REPO / ".buzon",
        web_url_base=web,
        remitente=_valor(entorno, "ABASTO_CORREO_REMITENTE") or REMITENTE_DEFECTO,
        clave_proveedor=SecretStr(clave) if clave else None,
        clave_enlaces=config.cursor_clave_hmac,
        clave_enlaces_proveedor=config.clave_enlaces_proveedor,
        proveedor=proveedor,
        responder_a=_valor(entorno, "ABASTO_CORREO_RESPONDER_A") or RESPONDER_A_DEFECTO,
        remitente_abastin=_valor(entorno, "ABASTO_CORREO_REMITENTE_ABASTIN") or REMITENTE_ABASTIN_DEFECTO,
        remitente_facturacion=_valor(entorno, "ABASTO_CORREO_REMITENTE_FACTURACION") or REMITENTE_FACTURACION_DEFECTO,
        pedidos=_valor(entorno, "ABASTO_CORREO_PEDIDOS") or PEDIDOS_DEFECTO,
    )
