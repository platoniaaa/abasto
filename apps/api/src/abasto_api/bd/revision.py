"""La revisión de Alembic que este código espera encontrar en la base (07 RF-BD-027.CA5)."""

from alembic.script import ScriptDirectory

from abasto_api.ubicaciones import RUTA_MIGRACIONES


def cabeza_esperada() -> str:
    """Identificador de la cabeza de `apps/api/migraciones`. Lanza `RuntimeError` si no hay ninguna revisión."""
    cabeza = ScriptDirectory(str(RUTA_MIGRACIONES)).get_current_head()
    if cabeza is None:
        raise RuntimeError("apps/api/migraciones no tiene ninguna revisión.")
    return cabeza
