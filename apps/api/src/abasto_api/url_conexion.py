"""URL de conexión a la base para SQLAlchemy: la única copia de la conversión libpq a psycopg 3.

La usan `migraciones/env.py` (Alembic) y `infra/local/bd_local.py`, que la reexporta con la misma firma. La Tarea 9 puede
reexportarla desde el adaptador de base (`abasto_api/bd/adaptador.py`) sin cambiar la firma: este módulo sigue siendo el único
que la define.
"""

_PREFIJOS_LIBPQ = ("postgresql://", "postgres://")
_PREFIJO_SQLALCHEMY = "postgresql+psycopg://"


def url_sqlalchemy(url: str) -> str:
    """URL libpq (`postgresql://...` o `postgres://...`) como URL de SQLAlchemy con psycopg 3 (`postgresql+psycopg://...`).

    Cambia solo el prefijo y deja el resto igual. Una URL que ya trae `postgresql+psycopg://` vuelve sin cambios; cualquier otra
    lanza `ValueError`, sin copiar la URL en el mensaje (puede traer una clave).
    """
    for prefijo in _PREFIJOS_LIBPQ:
        if url.startswith(prefijo):
            return _PREFIJO_SQLALCHEMY + url.removeprefix(prefijo)
    if url.startswith(_PREFIJO_SQLALCHEMY):
        return url
    raise ValueError("La URL de la base debe empezar por postgresql://")
