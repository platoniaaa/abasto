"""Base declarativa de los modelos de `abasto` (07 RF-BD-001, RF-BD-027)."""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

ESQUEMA = "abasto"

# Nombres explícitos para las restricciones y los índices: así `alembic check` y las revisiones escritas a mano usan los mismos.
CONVENCION_DE_NOMBRES = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Todos los modelos viven en el esquema `abasto`; los modelos llegan con las tablas de cada tarea."""

    metadata = MetaData(schema=ESQUEMA, naming_convention=CONVENCION_DE_NOMBRES)
