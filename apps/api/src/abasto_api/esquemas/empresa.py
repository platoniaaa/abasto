"""Esquemas de la empresa (07 RF-API-008; 01 RF-PLAT-011; Tarea 11 de B1)."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import StringConstraints, field_validator

from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.esquemas.tipos import Instante
from abasto_api.revision_fila import ModeloEditable

Rubro = Literal["distribuidora", "ferreteria", "repuestos", "otro"]
SistemaVentas = Literal["bsale", "defontana", "nubox", "laudus", "softland", "random", "manager", "odoo", "otro", "solo_excel"]

_NombreFantasia = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
_RazonSocial = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
_Rut = Annotated[str, StringConstraints(max_length=20)]
_DetalleSistema = Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)]


class EmpresaSalida(ModeloEditable):
    """Los datos de la empresa. Sin campos de borrado, suspensión ni contrato (T11-8)."""

    id: UUID
    nombre_fantasia: str
    razon_social: str | None
    rut: str | None
    rubro: Rubro | None
    sistema_ventas: SistemaVentas | None
    sistema_ventas_detalle: str | None
    estado: Literal["activa", "suspendida", "por_eliminar", "eliminada"]
    origen_alta: Literal["autoservicio", "asistida"]
    moneda: Literal["CLP"] = "CLP"
    zona_horaria: Literal["America/Santiago"] = "America/Santiago"
    idioma: Literal["es-CL"] = "es-CL"
    creado_en: Instante


class ActualizarEmpresa(ModeloEntrada):
    """`PATCH /api/v1/empresa`: solo cambia lo que viene; `null` limpia todos los campos salvo `nombre_fantasia`."""

    nombre_fantasia: _NombreFantasia | None = None
    razon_social: _RazonSocial | None = None
    rut: _Rut | None = None
    rubro: Rubro | None = None
    sistema_ventas: SistemaVentas | None = None
    sistema_ventas_detalle: _DetalleSistema | None = None

    @field_validator("nombre_fantasia", mode="before")
    @classmethod
    def _sin_nulo_explicito(cls, valor: object) -> object:
        if valor is None:
            raise ValueError("El nombre de fantasía no admite null.")
        return valor
