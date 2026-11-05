"""Alcance por sucursal de las consultas de una ruta (01 RF-PLAT-042.CA1 y CA3).

La base ya filtra por sucursal las tablas que lo piden (`app.sucursal_permitida`); las rutas con sucursal agregan esta condición a
su consulta para que el Encargado solo vea las suyas, y una sucursal que no es suya responda 404 como si no existiera.
"""

from uuid import UUID

from sqlalchemy import Boolean, ColumnElement, func


def sucursal_permitida(columna: ColumnElement[UUID]) -> ColumnElement[bool]:
    """`app.sucursal_permitida(columna)`: verdadero si el contexto de la solicitud ve esa sucursal."""
    return func.app.sucursal_permitida(columna, type_=Boolean)
