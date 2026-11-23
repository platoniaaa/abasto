"""Enmascarado de datos personales en textos: el mismo que aplica la web en `apps/web/src/lib/monitoreo.ts` (`enmascararTexto`).

Lo usan el registro y el filtro del monitoreo (06 RF-OPS-003.CA2; RF-SEG-025.CA4 prohíbe datos personales en ambos). Si cambia
una regla aquí, cambia también en la web, y al revés: los casos de prueba de las dos son los mismos.
"""

import re

# Los límites impiden que un identificador, un UUID o una marca de tiempo se lea como dato personal.
_NO_ES_PALABRA_ANTES = r"(?<!\w)"
_NO_ES_PALABRA_DESPUES = r"(?!\w)"

_CORREO = re.compile(r"(?<![\w.%+-])[\w.%+-]+(?:@|%40)(?:[^\W_]|-)+(?:\.(?:[^\W_]|-)+)+")

# RUT chileno con guion y dígito verificador, con o sin puntos: `12.345.678-5`, `12345678-K`.
_RUT = re.compile(_NO_ES_PALABRA_ANTES + r"[0-9]{1,2}\.?[0-9]{3}\.?[0-9]{3}-[0-9kK]" + _NO_ES_PALABRA_DESPUES)

# Teléfono internacional (`+56 9 1234 5678`) o chileno de 9 dígitos: móvil, fijo con código de área y fijo de Santiago.
_TELEFONO = re.compile(
    _NO_ES_PALABRA_ANTES
    + "(?:"
    + "|".join(
        [
            r"\+[0-9]{1,3}(?:[\s.-]?[0-9]){7,12}",
            r"9[\s.-]?[0-9]{4}[\s.-]?[0-9]{4}",
            r"\(?[2-7][0-9]\)?[\s.-]?[0-9]{3}[\s.-]?[0-9]{4}",
            r"2[\s.-]?[0-9]{4}[\s.-]?[0-9]{4}",
        ]
    )
    + ")"
    + _NO_ES_PALABRA_DESPUES
)

# Dirección con esquema dentro de un texto: se conserva hasta antes de la consulta o el fragmento.
_DIRECCION_EN_TEXTO = re.compile(r"(?<![a-z0-9+.-])([a-z][a-z0-9+.-]*://[^\s?#]*)[?#]\S*", re.IGNORECASE)

# Ruta que ocupa todo el texto (`/clientes?q=Ana`): se conserva hasta antes de la consulta o el fragmento.
_RUTA_CON_CONSULTA = re.compile(r"^(/[^\s?#]*)[?#]\S*$")


def enmascarar_texto(texto: str) -> str:
    """Texto sin datos personales.

    Corta la consulta y el fragmento de las direcciones y reemplaza por `[correo]`, `[rut]` o `[telefono]` todo valor con esa
    forma. Los números no se tocan (marcas de tiempo, contadores).
    """
    texto = _DIRECCION_EN_TEXTO.sub(r"\1", texto)
    texto = _RUTA_CON_CONSULTA.sub(r"\1", texto)
    texto = _CORREO.sub("[correo]", texto)
    texto = _RUT.sub("[rut]", texto)
    return _TELEFONO.sub("[telefono]", texto)


def contiene_correo(texto: str) -> bool:
    """`True` si `texto` contiene algo con forma de correo (incluido el escrito con `%40`)."""
    return _CORREO.search(texto) is not None
