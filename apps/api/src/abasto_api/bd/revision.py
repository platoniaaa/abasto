"""La revisión de Alembic que este código espera encontrar en la base (07 RF-BD-027.CA5)."""

import sys
from functools import cache
from typing import Literal

from alembic.script import ScriptDirectory

from abasto_api.ubicaciones import RAIZ_API, RUTA_MIGRACIONES

EstadoRevision = Literal["al_dia", "atrasada", "adelantada"]


def _directorio_de_revisiones() -> ScriptDirectory:
    """El `ScriptDirectory` de `apps/api/migraciones`.

    Leer las revisiones las importa, y ellas importan `migraciones.utiles`: fuera de las pruebas y de Alembic, `apps/api` no está
    en el `sys.path` (en Render solo está instalado `abasto_api`), así que se agrega al final para que no tape a nadie.
    """
    if str(RAIZ_API) not in sys.path:
        sys.path.append(str(RAIZ_API))
    return ScriptDirectory(str(RUTA_MIGRACIONES))


def cabeza_esperada() -> str:
    """Identificador de la cabeza de `apps/api/migraciones`. Lanza `RuntimeError` si no hay ninguna revisión."""
    cabeza = _directorio_de_revisiones().get_current_head()
    if cabeza is None:
        raise RuntimeError("apps/api/migraciones no tiene ninguna revisión.")
    return cabeza


@cache
def _revisiones_conocidas() -> frozenset[str]:
    """Los identificadores de todas las revisiones de `apps/api/migraciones` (se leen una vez por proceso)."""
    return frozenset(revision.revision for revision in _directorio_de_revisiones().walk_revisions())


def estado_de_revision(revision_bd: str | None) -> EstadoRevision:
    """Compara la revisión de la base con la cabeza del propio código.

    Igual a la cabeza: `al_dia`. `None` (la base no tiene la tabla de versión) o una revisión que el código conoce (un ancestro de
    la cabeza): `atrasada`. Una revisión que el código no conoce: `adelantada`, porque la base ya tiene migraciones de un código
    más nuevo (durante un despliegue o en la vuelta atrás sin bajar migraciones, 06 RF-ARQ-012.CA7).
    """
    if revision_bd is None:
        return "atrasada"
    if revision_bd == cabeza_esperada():
        return "al_dia"
    return "atrasada" if revision_bd in _revisiones_conocidas() else "adelantada"
