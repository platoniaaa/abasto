"""Cambios de los datos de la empresa y su RUT (01 RF-PLAT-011; decisión T11-8)."""

from collections.abc import Mapping

from abasto_api.errores import CampoInvalido, CodigoCampo, CodigoError, ErrorAbasto
from abasto_api.errores.catalogo import MENSAJE_POR_CAMPO
from abasto_api.esquemas.empresa import ActualizarEmpresa
from abasto_api.rut import RutInvalido, normalizar_rut

CAMPOS_EDITABLES_DE_EMPRESA: tuple[str, ...] = (
    "nombre_fantasia",
    "razon_social",
    "rut",
    "rubro",
    "sistema_ventas",
    "sistema_ventas_detalle",
)

SISTEMA_CON_DETALLE = "otro"
MENSAJE_RUT_INVALIDO = "El RUT no es válido. Revisa el dígito verificador."


def rut_o_error(texto: str) -> str:
    """El RUT normalizado, o 422 `RUT_INVALIDO` con `detalle.campo = "rut"`."""
    try:
        return normalizar_rut(texto)
    except RutInvalido:
        raise ErrorAbasto(CodigoError.RUT_INVALIDO, mensaje=MENSAJE_RUT_INVALIDO, detalle={"campo": "rut"}) from None


def cambios_de_empresa(actual: Mapping[str, object], cuerpo: ActualizarEmpresa, rut: str | None) -> dict[str, object]:
    """Los campos que el cuerpo cambia de verdad. `rut` ya viene normalizado.

    Si el sistema de ventas resultante no es `otro`, el detalle se limpia; un detalle que llega con otro sistema es 422
    `VALOR_NO_PERMITIDO` en `sistema_ventas_detalle`.
    """
    cambios: dict[str, object] = {}
    for campo in cuerpo.model_fields_set:
        valor = rut if campo == "rut" else getattr(cuerpo, campo)
        if valor != actual[campo]:
            cambios[campo] = valor
    sistema = cambios["sistema_ventas"] if "sistema_ventas" in cambios else actual["sistema_ventas"]
    if sistema != SISTEMA_CON_DETALLE:
        if cuerpo.sistema_ventas_detalle is not None:
            raise ErrorAbasto(
                CodigoError.VALIDACION,
                campos=[
                    CampoInvalido(
                        campo="sistema_ventas_detalle",
                        codigo=CodigoCampo.VALOR_NO_PERMITIDO,
                        mensaje=MENSAJE_POR_CAMPO[CodigoCampo.VALOR_NO_PERMITIDO],
                    )
                ],
            )
        if actual["sistema_ventas_detalle"] is not None:
            cambios["sistema_ventas_detalle"] = None
    return cambios
