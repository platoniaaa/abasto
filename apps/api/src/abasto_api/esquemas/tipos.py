"""Tipos de entrada y salida de la API (07 RF-API-001.CA3 y CA4; 00 §3.4).

Cantidades y montos entran como `Decimal` con sus dígitos y decimales (los de 07 §3.1) y salen como número JSON, nunca como
texto. Un instante entra con cualquier desfase (o `Z`) y sale en America/Santiago, sin fracción de segundo.
"""

from datetime import datetime
from decimal import Decimal
from typing import Annotated
from zoneinfo import ZoneInfo

from pydantic import AwareDatetime, Field, PlainSerializer

ZONA_SANTIAGO = ZoneInfo("America/Santiago")
"""Zona de salida de los instantes. En Windows la base de zonas viene de `tzdata`."""


def _como_numero(valor: Decimal) -> float:
    return float(valor)


def _como_instante_de_santiago(valor: datetime) -> str:
    return valor.astimezone(ZONA_SANTIAGO).isoformat(timespec="seconds")


_NUMERO_JSON = PlainSerializer(_como_numero, return_type=float, when_used="json")

CANTIDAD_MAXIMA = Decimal("9999999999.9999")
"""Lo mayor que cabe en `abasto.cantidad`, `numeric(14,4)`: el tope (`le=`) de una cantidad de entrada, para responder 422."""

MONTO_CLP_MAXIMO = Decimal("999999999999.9999")
"""Lo mayor que cabe en `abasto.monto_clp`, `numeric(16,4)`."""

ENTERO_MAXIMO = 2_147_483_647
"""Lo mayor que cabe en una columna `integer`."""

Cantidad = Annotated[Decimal, Field(max_digits=14, decimal_places=4), _NUMERO_JSON]
"""`numeric(14,4)`: unidades de producto."""

MontoClp = Annotated[Decimal, Field(max_digits=16, decimal_places=4), _NUMERO_JSON]
"""`numeric(16,4)`: pesos chilenos."""

Fraccion = Annotated[Decimal, Field(max_digits=7, decimal_places=6, ge=0, le=1), _NUMERO_JSON]
"""`numeric(7,6)` entre 0 y 1: porcentajes y probabilidades."""

DiasHabiles = Annotated[Decimal, Field(max_digits=8, decimal_places=2, ge=0), _NUMERO_JSON]
"""`numeric(8,2)`, 0 o más: duraciones en días hábiles."""

Instante = Annotated[AwareDatetime, PlainSerializer(_como_instante_de_santiago, return_type=str, when_used="json")]
"""Un instante con desfase. Sin desfase se rechaza con `FORMATO_INVALIDO`."""
