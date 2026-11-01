"""Entorno de Alembic de Abasto (07 RF-BD-027, RF-BD-028; 06 RF-ARQ-012).

Las migraciones corren con `abasto_migraciones` y `SET ROLE abasto_owner`, una transacción por migración, y nunca al arrancar la
API ni el trabajador. La URL viene de `config.attributes["url"]` (infra/local y las pruebas) o, si no, de `BD_MIGRACIONES_URL`
(el despliegue); la clave nunca se imprime.
"""

import os
from logging.config import fileConfig

from alembic import context
from migraciones.utiles import ROL_DUENO, preparar_conexion
from sqlalchemy import create_engine, pool
from sqlalchemy.schema import SchemaItem

from abasto_api.modelos import Base
from abasto_api.modelos.base import ESQUEMA
from abasto_api.semilla import valores_configuracion_semilla
from abasto_api.url_conexion import url_sqlalchemy

config = context.config
target_metadata = Base.metadata


def _url() -> str:
    url = config.attributes.get("url") or os.environ.get("BD_MIGRACIONES_URL")
    if not url:
        raise RuntimeError("Falta la URL de migraciones: pásala en config.attributes['url'] o define BD_MIGRACIONES_URL.")
    return url_sqlalchemy(str(url))


def _incluir_nombre(nombre: str | None, tipo: str, nombres_padre: object) -> bool:
    """El autogenerado y `alembic check` solo miran `abasto`; los otros esquemas no tienen modelos."""
    return nombre == ESQUEMA if tipo == "schema" else True


def _incluir_objeto(objeto: SchemaItem, nombre: str | None, tipo: str, reflejado: bool, comparar_con: SchemaItem | None) -> bool:
    return getattr(objeto, "schema", None) == ESQUEMA if tipo == "table" else True


def migrar_en_linea() -> None:
    motor = create_engine(_url(), poolclass=pool.NullPool)
    try:
        with motor.connect() as conexion:
            preparar_conexion(conexion, int(str(valores_configuracion_semilla()["migracion_lock_timeout_segundos"])))
            # Alembic crea `abasto.alembic_version` antes de la primera revisión, así que el esquema tiene que existir ya.
            conexion.exec_driver_sql(f"CREATE SCHEMA IF NOT EXISTS {ESQUEMA} AUTHORIZATION {ROL_DUENO}")
            conexion.commit()
            context.configure(
                connection=conexion,
                target_metadata=target_metadata,
                version_table_schema=ESQUEMA,
                transaction_per_migration=True,
                include_schemas=True,
                include_name=_incluir_nombre,
                include_object=_incluir_objeto,
                compare_type=True,
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        motor.dispose()


if context.is_offline_mode():
    raise RuntimeError(
        "Las migraciones de Abasto no admiten el modo sin conexión (--sql): se escriben a mano y corren contra la base."
    )
if config.config_file_name is not None and not config.attributes.get("url"):
    # Solo desde la línea de comandos: dentro de las pruebas no se toca la configuración de registros.
    fileConfig(config.config_file_name, disable_existing_loggers=False)
migrar_en_linea()
