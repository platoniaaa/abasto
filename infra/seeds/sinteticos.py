"""Generadores de datos inventados: RUT con dígito verificador, correos de `abasto.test` y nombres de producto genéricos.

Nada de aquí se parece a un cliente real ni al prototipo (06 RF-PRU-010.CA1; 00 §0, regla 9). Todo es determinista dado el
`random.Random` que se entrega, así que una semilla fija reproduce el mismo conjunto.
"""

import random

# Un RUT chileno tiene 7 u 8 dígitos antes del guion: de 1.000.000 a 99.999.999.
RUT_MINIMO = 1_000_000
RUT_MAXIMO = 99_999_999

# Los dígitos del RUT se multiplican, desde la derecha, por esta serie que vuelve a empezar después del 7 (módulo 11).
_SERIE_MODULO_11 = (2, 3, 4, 5, 6, 7)
_MODULO = 11

DOMINIO_DE_CORREOS = "abasto.test"  # dominio reservado (RFC 6761): nunca llega a un buzón real

# Nombres genéricos de ferretería: el nombre del producto es "Producto NNNN · <genérico>".
NOMBRES_GENERICOS: tuple[str, ...] = (
    "Tornillo 6 mm",
    "Tornillo 8 mm",
    "Clavo 2 pulgadas",
    "Clavo 3 pulgadas",
    "Tuerca hexagonal 8 mm",
    "Golilla plana 6 mm",
    "Perno de anclaje 10 mm",
    "Broca para metal 5 mm",
    "Cinta aisladora negra",
    "Cinta métrica 5 m",
    "Martillo de carpintero",
    "Destornillador plano",
    "Destornillador cruz",
    "Alicate universal",
    "Llave ajustable 10 pulgadas",
    "Pintura látex blanca 1 galón",
    "Brocha 3 pulgadas",
    "Rodillo de espuma",
    "Lija al agua 220",
    "Pegamento para PVC",
    "Silicona transparente",
    "Cable eléctrico 2,5 mm",
    "Enchufe doble",
    "Ampolleta LED 9 W",
    "Candado 40 mm",
    "Bisagra 3 pulgadas",
    "Cerradura de embutir",
    "Guante de trabajo",
    "Manguera de jardín 15 m",
    "Llave de paso 1/2 pulgada",
)


def _exigir_no_negativo(n: int, nombre: str) -> None:
    if n < 0:
        raise ValueError(f"{nombre} no puede ser negativo: {n}")


def digito_verificador(numero: int) -> str:
    """Dígito verificador del RUT por módulo 11: `11 - suma % 11`, donde 11 es `0` y 10 es `K`."""
    _exigir_no_negativo(numero, "El número del RUT")
    suma = 0
    for posicion, digito in enumerate(reversed(str(numero))):
        suma += int(digito) * _SERIE_MODULO_11[posicion % len(_SERIE_MODULO_11)]
    resto = _MODULO - suma % _MODULO
    if resto == _MODULO:
        return "0"
    return "K" if resto == _MODULO - 1 else str(resto)


def generar_rut(azar: random.Random) -> str:
    """RUT al azar con su dígito verificador correcto, sin puntos: `"NNNNNNNN-D"` (7 u 8 dígitos)."""
    numero = azar.randint(RUT_MINIMO, RUT_MAXIMO)
    return f"{numero}-{digito_verificador(numero)}"


def correo_sintetico(n: int) -> str:
    """Correo del usuario sintético número `n`, en el dominio reservado `abasto.test`: `usuario0001@abasto.test`."""
    _exigir_no_negativo(n, "El número del correo")
    return f"usuario{n:04d}@{DOMINIO_DE_CORREOS}"


def nombre_producto(n: int, azar: random.Random) -> str:
    """Nombre del producto sintético número `n`: `Producto 0001 · Tornillo 6 mm` (el genérico sale de `NOMBRES_GENERICOS`)."""
    _exigir_no_negativo(n, "El número del producto")
    return f"Producto {n:04d} · {azar.choice(NOMBRES_GENERICOS)}"
