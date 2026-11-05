"""Dependencia de existencia de las rutas de sucursales (07 RF-API-007.CA1; decisión T11-10)."""

from typing import cast
from uuid import UUID

from fastapi import Request
from sqlalchemy import Table, select

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion
from abasto_api.bd.adaptador import RolContexto
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.modelos import Sucursal

sucursal = cast(Table, Sucursal.__table__)


async def sucursal_existente(id_sucursal: UUID, solicitud: Request) -> None:
    """404 `NO_ENCONTRADO` si la sucursal no existe en la empresa, está eliminada o, para el Encargado, no es una de las suyas.

    La API aplica el alcance del Encargado (`id IN contexto.sucursal_ids`) porque la base no tiene una política por sucursal en
    `sucursal` (T11-10); lo ajeno se ve igual que lo inexistente (01 RF-PLAT-042.CA3).
    """
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    consulta = select(sucursal.c.id).where(sucursal.c.id == id_sucursal, sucursal.c.eliminado_en.is_(None))
    if identidad.contexto.rol is RolContexto.ENCARGADO_SUCURSAL:
        consulta = consulta.where(sucursal.c.id.in_(alcance_del_encargado(identidad)))
    async with abrir_transaccion(solicitud, identidad) as sesion:
        fila = (await sesion.execute(consulta)).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)


def alcance_del_encargado(identidad: ContextoSolicitud) -> tuple[UUID, ...]:
    """Las sucursales del Encargado; vacío si el contexto no trae una lista (no debería pasar con ese rol)."""
    ids = identidad.contexto.sucursal_ids
    return ids if isinstance(ids, tuple) else ()
