"""Esquemas de sucursales (07 RF-API-008; 01 RF-PLAT-020 y RF-PLAT-022; Tarea 11 de B1).

En B1 la API acepta solo `codigo`, `nombre`, `region_codigo`, `vende_al_publico` y, al editar, `activa` y
`confirmar_cambio_codigo`; el resto de los campos de la sucursal llega con su bloque (T11-2).
"""

from typing import Annotated, ClassVar, Literal
from uuid import UUID

from pydantic import StringConstraints, field_validator

from abasto_api.esquemas.base import ModeloEntrada, ModeloSalida
from abasto_api.esquemas.tipos import Instante
from abasto_api.paginacion import RespuestaLista
from abasto_api.revision_fila import ModeloEditable

CodigoRegion = Literal[
    "CL-AP", "CL-TA", "CL-AN", "CL-AT", "CL-CO", "CL-VS", "CL-RM", "CL-LI",
    "CL-ML", "CL-NB", "CL-BI", "CL-AR", "CL-LR", "CL-LL", "CL-AI", "CL-MA",
]  # fmt: skip
CodigoSucursal = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9_-]{1,20}$")]
NombreSucursal = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]

_NO_ANULABLES = ("codigo", "nombre", "vende_al_publico", "activa")


class CrearSucursal(ModeloEntrada):
    """`POST /api/v1/sucursales`."""

    CAMPOS_DE_NEGOCIO: ClassVar[frozenset[str]] = frozenset({"rol"})  # el rol de la sucursal (B8), no el de quien llama

    codigo: CodigoSucursal
    nombre: NombreSucursal
    region_codigo: CodigoRegion | None = None
    vende_al_publico: bool = True
    rol: Literal["sucursal", "bodega_central"] = "sucursal"
    """`bodega_central` exige `red_multisucursal` y es a lo más una por empresa (01 RF-PLAT-021, B8)."""


class ActualizarSucursal(ModeloEntrada):
    """`PATCH /api/v1/sucursales/{id}`: solo cambia lo que viene; `region_codigo: null` limpia la región."""

    codigo: CodigoSucursal | None = None
    nombre: NombreSucursal | None = None
    region_codigo: CodigoRegion | None = None
    vende_al_publico: bool | None = None
    activa: bool | None = None
    confirmar_cambio_codigo: bool = False

    @field_validator(*_NO_ANULABLES, mode="before")
    @classmethod
    def _sin_nulo_explicito(cls, valor: object) -> object:
        if valor is None:
            raise ValueError("Este dato no admite null.")
        return valor


class SucursalSalida(ModeloEditable):
    id: UUID
    codigo: str
    nombre: str
    rol: Literal["sucursal", "bodega_central"]
    vende_al_publico: bool
    activa: bool
    region_codigo: str | None
    creado_en: Instante


class RespuestaSucursales(RespuestaLista[SucursalSalida]):
    """La lista de sucursales con el uso y el límite del plan; ambos son `null` para el Encargado (T11-7)."""

    uso_sucursales: int | None
    limite_sucursales: int | None


class SucursalEliminada(ModeloSalida):
    id: UUID
    eliminada_en: Instante
