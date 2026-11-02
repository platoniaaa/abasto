"""Tipos de columna que son dominios de PostgreSQL (07 RF-BD-001, "Especificación de tipos").

Los dominios los crea la primera revisión. `create_type=False` evita que Alembic quiera crearlos o compararlos como tipos
nuevos, así que `alembic check` no marca diferencias falsas.
"""

from sqlalchemy import ARRAY, Numeric, SmallInteger, Text
from sqlalchemy.dialects import postgresql

from abasto_api.modelos.base import ESQUEMA

CANTIDAD = postgresql.DOMAIN("cantidad", Numeric(14, 4), schema=ESQUEMA, create_type=False)
MONTO_CLP = postgresql.DOMAIN("monto_clp", Numeric(16, 4), schema=ESQUEMA, create_type=False)
FRACCION = postgresql.DOMAIN("fraccion", Numeric(7, 6), schema=ESQUEMA, create_type=False)
DIAS_HABILES = postgresql.DOMAIN("dias_habiles", Numeric(8, 2), schema=ESQUEMA, create_type=False)
DIAS_SEMANA = postgresql.DOMAIN("dias_semana", ARRAY(SmallInteger()), schema=ESQUEMA, create_type=False)
RUT = postgresql.DOMAIN("rut", Text(), schema=ESQUEMA, create_type=False)
CORREO = postgresql.DOMAIN("correo", Text(), schema=ESQUEMA, create_type=False)
