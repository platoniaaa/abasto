"""El piloto gratuito y limitado, en los correos de la contratación. Espejo de `apps/web/src/lib/piloto.ts` (hay una prueba).

Con `EN_PILOTO` en `False` vuelven los títulos de contratación; lo demás no cambia: un pago solo se nombra si de verdad está
pendiente.
"""

from typing import Final

EN_PILOTO: Final[bool] = True

AVISO_SIN_COBRO: Final = "Estás en el piloto gratuito: por ahora no se cobra nada y el precio es solo una referencia."
"""Va en el correo de una solicitud sin pago pendiente."""


def titulo_de_solicitud(plan: str) -> str:
    """El título del correo al cliente cuando contratar solo deja una solicitud."""
    return f"Registramos tu solicitud del plan {plan}" if EN_PILOTO else "Recibimos tu contratación"


def detalle_de_solicitud(detalle: str) -> str:
    return f"{detalle} {AVISO_SIN_COBRO}" if EN_PILOTO else detalle
