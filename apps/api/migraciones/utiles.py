"""Ayudantes de las migraciones de Alembic.

Se importan como `migraciones.utiles`: `alembic.ini` pone `apps/api` en `sys.path` (`prepend_sys_path`) y las pruebas lo ponen
en el `pythonpath` de pytest. `migraciones` es un paquete de espacios de nombres (sin `__init__.py`, igual que
`apps/api/pruebas/migraciones`): no se le agrega ese archivo, porque dejaría de unir las dos carpetas. Los archivos de `versions/`
empiezan con dígitos y no se pueden importar; lo que una revisión comparte con otra o con las pruebas va aquí.
"""

from sqlalchemy.engine import Connection

ROL_DUENO = "abasto_owner"
_PREFIJOS_LIBPQ = ("postgresql://", "postgres://")


def url_con_controlador(url: str) -> str:
    """URL libpq (`postgresql://...`) como URL de SQLAlchemy con psycopg 3 (`postgresql+psycopg://...`).

    Es la misma conversión de `infra.local.bd_local.url_sqlalchemy`; `infra` no viaja con el despliegue de la API, así que
    `env.py` no puede importarla. La Tarea 9 deja una sola copia en el adaptador de base.
    """
    for prefijo in _PREFIJOS_LIBPQ:
        if url.startswith(prefijo):
            return "postgresql+psycopg://" + url.removeprefix(prefijo)
    if url.startswith("postgresql+psycopg://"):
        return url
    raise ValueError("La URL de migraciones debe empezar por postgresql://")


def preparar_conexion(conexion: Connection, lock_timeout_segundos: int) -> None:
    """Deja la conexión de migraciones lista: `SET ROLE abasto_owner` y `SET lock_timeout` (07 RF-BD-027.CA1, RF-BD-028.CA4).

    Con el rol del dueño, todo objeto que cree una revisión queda a nombre de `abasto_owner`. Los dos ajustes valen para la
    sesión, así que se confirman aquí: una migración que falla deshace su transacción, pero no el rol ni el plazo.
    """
    segundos = int(lock_timeout_segundos)
    if segundos <= 0:
        raise ValueError("lock_timeout_segundos debe ser un entero positivo: 0 dejaría la espera de bloqueos sin límite.")
    conexion.exec_driver_sql(f"SET ROLE {ROL_DUENO}")
    conexion.exec_driver_sql(f"SET lock_timeout = '{segundos}s'")
    conexion.commit()
