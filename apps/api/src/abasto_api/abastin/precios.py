"""Precios de los modelos de IA que no están en `precio_modelo_ia`, en USD por millón de tokens, y el costo de una llamada.

Gemini: https://ai.google.dev/gemini-api/docs/pricing (redirige a https://aistudio.google.com/docs/pricing), consultada el
24-11-2026. Plan de pago, nivel Standard, texto. La salida incluye los tokens de razonamiento. El plan gratis se cuenta igual, al
precio de pago: el tope de Abasto acota el uso aunque Google no cobre.
"""

from collections.abc import Mapping
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Final

from abasto_api.abastin.ia import Llamada

Precio = Mapping[str, float]
TIPOS: Final = ("entrada", "salida", "lectura_cache", "escritura_cache_5min")

_FLASH: Final[tuple[tuple[date, Precio], ...]] = (
    (date(2026, 1, 1), {"entrada": 0.75, "salida": 3.75, "lectura_cache": 0.075, "escritura_cache_5min": 0.75}),
    # La página anuncia el alza «from January 1, 2027», sin zona horaria: se aplica un día antes para no contar de menos.
    (date(2026, 12, 31), {"entrada": 1.5, "salida": 7.5, "lectura_cache": 0.15, "escritura_cache_5min": 1.5}),
)
PRECIOS: Final[Mapping[str, tuple[tuple[date, Precio], ...]]] = {
    "gemini-3.8-flash": _FLASH,
    "gemini-3.6-flash": _FLASH,
    "gemini-3.5-flash-lite": (
        (date(2026, 1, 1), {"entrada": 0.3, "salida": 2.5, "lectura_cache": 0.03, "escritura_cache_5min": 0.3}),
    ),
}

CONSERVADOR: Final[Precio] = {"entrada": 5.0, "salida": 25.0, "lectura_cache": 0.5, "escritura_cache_5min": 6.25}
"""Piso para un modelo sin precio conocido: el más alto de la semilla de `precio_modelo_ia`. Nunca cero."""


def precio_de(modelo: str, tabla: Mapping[str, Precio], hoy: date | None = None) -> Precio:
    """El precio de `modelo`: el de la configuración, el de `PRECIOS` vigente o, si no hay, el más alto de cada tipo."""
    configurado = tabla.get(modelo)
    if configurado is not None and all(configurado.get(t, 0) > 0 for t in TIPOS):
        return configurado
    dia = hoy or datetime.now(UTC).date()
    vigentes = [precio for desde, precio in PRECIOS.get(modelo, ()) if desde <= dia]
    if vigentes:
        return vigentes[-1]
    return {t: max([CONSERVADOR[t], *(p.get(t, 0) for p in tabla.values())]) for t in TIPOS}


def precio_reserva(modelo: str, tabla: Mapping[str, Precio]) -> Precio:
    """Lo que se aparta por token antes de llamar: el más caro entre el de `modelo` y el de un modelo sin precio. El proveedor
    dice qué modelo respondió recién en la respuesta; si no tiene precio se cuenta al conservador y eso ya estaba apartado."""
    propio, desconocido = precio_de(modelo, tabla), precio_de("", tabla)
    return {t: max(propio[t], desconocido[t]) for t in TIPOS}


def costo(llamada: Llamada, precio: Precio) -> Decimal:
    total = (
        llamada.tokens_entrada * precio["entrada"]
        + llamada.tokens_salida * precio["salida"]
        + llamada.tokens_cache_lectura * precio["lectura_cache"]
        + llamada.tokens_cache_escritura * precio["escritura_cache_5min"]
    )
    return (Decimal(str(total)) / Decimal(1_000_000)).quantize(Decimal("0.000001"))
