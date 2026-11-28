"""Remitente y «responder a» de cada correo según su plantilla (decisión del fundador, dominio verificado `abastoapp.cl`).

- Cuenta (`ABASTO_CORREO_REMITENTE`): bienvenida, verificación, contraseña, código, dispositivo nuevo, invitaciones.
- Abastín (`ABASTO_CORREO_REMITENTE_ABASTIN`): orden para aprobar, resumen matutino, novedades de la OC, alertas.
- Pedidos (`ABASTO_CORREO_PEDIDOS`, solo la dirección): la OC al proveedor sale como «<Empresa> vía Abasto <pedidos@…>» y
  responde al comprador de la empresa (nunca a soporte).
- Facturación (`ABASTO_CORREO_REMITENTE_FACTURACION`): plan, prueba por vencer, cobros, recibos.
- `ABASTO_CORREO_RESPONDER_A`: «responder a» de todos menos pedidos, si el mensaje no trae uno propio.

Una plantilla que no está en `CATEGORIA_DE_PLANTILLA` sale como de cuenta.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final, Literal

from abasto_api.correo.lista_permitida import validar_destinatario
from abasto_api.correo.mensaje import MensajeCorreo

Categoria = Literal["cuenta", "abastin", "pedidos", "facturacion"]

REMITENTE_ABASTIN_DEFECTO: Final = "Abastín de Abasto <abastin@abastoapp.cl>"
REMITENTE_FACTURACION_DEFECTO: Final = "Abasto <facturacion@abastoapp.cl>"
PEDIDOS_DEFECTO: Final = "pedidos@abastoapp.cl"
RESPONDER_A_DEFECTO: Final = "soporte@abastoapp.cl"
LARGO_MAX_NOMBRE: Final = 60

CATEGORIA_DE_PLANTILLA: Final[Mapping[str, Categoria]] = {
    # Abastín
    "abastin_aprobacion": "abastin",
    "abastin_novedad_oc": "abastin",
    "abastin_matutino": "abastin",
    "resumen_matutino": "abastin",
    "aviso": "abastin",
    "aviso_obligatorio": "abastin",
    "datos_sin_actualizar": "abastin",
    # Pedidos (al proveedor)
    "oc_proveedor": "pedidos",
    "oc_proveedor_con_enlace": "pedidos",
    "oc_seguimiento": "pedidos",
    "oc_anulada": "pedidos",
    # Facturación
    "prueba_por_vencer": "facturacion",
    "prueba_vencida": "facturacion",
    "pago_recibido": "facturacion",
    "recordatorio_pago": "facturacion",
    "cobro_emitido": "facturacion",
    "cobro_atrasado": "facturacion",
    "renovacion_proxima": "facturacion",
    "datos_transferencia": "facturacion",
    "transferencia_corregida": "facturacion",
    "contratacion": "facturacion",
}

_NO_PERMITIDOS = re.compile(r"[\x00-\x1f\x7f-\x9f\"<>\\,;:()\[\]@  ]+")
_ESPACIOS = re.compile(r"\s+")


def categoria_de(plantilla: str) -> Categoria:
    return CATEGORIA_DE_PLANTILLA.get(plantilla, "cuenta")


def sanear_nombre(nombre: str) -> str:
    """El nombre de la empresa apto para el nombre visible del remitente: sin comillas, `<>`, saltos de línea ni controles."""
    limpio = _ESPACIOS.sub(" ", _NO_PERMITIDOS.sub(" ", nombre)).strip()
    return limpio[:LARGO_MAX_NOMBRE].strip()


@dataclass(frozen=True)
class Remitentes:
    cuenta: str
    abastin: str
    facturacion: str
    pedidos: str | None
    """Solo la dirección; `None` = los pedidos salen con `cuenta` tal cual."""
    responder_a: str | None

    @classmethod
    def unico(cls, remitente: str) -> Remitentes:
        """Un solo remitente para todo, sin «responder a» por defecto (pruebas y compatibilidad)."""
        return cls(remitente, remitente, remitente, None, None)

    def encabezados(self, mensaje: MensajeCorreo) -> tuple[str, str | None]:
        """(`From`, `Reply-To`) de `mensaje`."""
        categoria = categoria_de(mensaje.plantilla)
        if categoria == "pedidos":
            if self.pedidos is None:
                remitente = self.cuenta
            else:
                nombre = sanear_nombre(mensaje.empresa_nombre or "")
                remitente = f"{nombre} vía Abasto <{self.pedidos}>" if nombre else f"Abasto <{self.pedidos}>"
            responder = mensaje.responder_a
        else:
            remitente = {"cuenta": self.cuenta, "abastin": self.abastin, "facturacion": self.facturacion}[categoria]
            responder = mensaje.responder_a or self.responder_a
        return remitente, validar_destinatario(responder) if responder else None
