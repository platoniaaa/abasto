"""Validación del destinatario y lista permitida de local, ci y pruebas (06 RF-ARQ-010.CA6).

En esos ambientes solo se entregan direcciones `@abasto.test`: cualquier otra queda `suprimido_en_pruebas`.
"""

import re

from abasto_api.correo.mensaje import ErrorDestinatario

SUFIJOS_PERMITIDOS = ("@abasto.test",)
AMBIENTES_CON_LISTA = ("local", "ci", "pruebas")

_DIRECCION = re.compile(r"[a-z0-9._%+\-]+@[a-z0-9\-]+(?:\.[a-z0-9\-]+)+")


def validar_destinatario(texto: str) -> str:
    """La dirección recortada y en minúsculas. Lanza `ErrorDestinatario` si no es una sola dirección simple.

    Rechaza `<`, `>`, `,`, `;`, comillas, espacios y caracteres de control, que permitirían copiar o inyectar cabeceras.
    """
    direccion = texto.strip().lower()
    if not _DIRECCION.fullmatch(direccion):
        raise ErrorDestinatario
    return direccion


def destinatario_permitido(destinatario: str, ambiente: str) -> bool:
    """`True` si se puede entregar a `destinatario` en `ambiente`. La lista rige solo en `AMBIENTES_CON_LISTA`."""
    if ambiente not in AMBIENTES_CON_LISTA:
        return True
    return destinatario.strip().lower().endswith(SUFIJOS_PERMITIDOS)
