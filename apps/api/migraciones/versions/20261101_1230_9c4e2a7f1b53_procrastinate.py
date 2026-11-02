"""Cola de trabajos: el esquema de Procrastinate y los privilegios del trabajador.

Revision ID: 9c4e2a7f1b53
Revises: 7b2d4e6a8c10
Create Date: 2026-11-01 12:30

Instala en el esquema `procrastinate` el SQL que entrega `procrastinate schema --read` de la versión fijada en `uv.lock`
(`datos/procrastinate_3.10.0_esquema.sql`, 07 RF-BD-027.CA8). El SQL no califica sus objetos, así que se corre con
`SET LOCAL search_path TO procrastinate`: nada queda en `public`. Después da a `abasto_worker` lo que dice
`infra/sql/matriz_grants.csv`: uso del esquema, lectura y escritura de sus tablas, uso de sus secuencias y ejecución de sus
funciones. `abasto_api` no recibe nada: ninguna ruta encola en B0 (llega en B3). El respaldo ya lee el esquema por los
privilegios por defecto de la primera revisión.

Cuando Dependabot suba `procrastinate`, la prueba `test_esquema_procrastinate_de_la_version_fijada` obliga a agregar una
revisión nueva con el esquema de esa versión (una migración de Procrastinate, no un reemplazo de este archivo).
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import RUTA_DATOS

revision: str = "9c4e2a7f1b53"
down_revision: str | Sequence[str] | None = "7b2d4e6a8c10"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ESQUEMA_SQL = "procrastinate_3.10.0_esquema.sql"


def upgrade() -> None:
    sql = (RUTA_DATOS / ESQUEMA_SQL).read_text(encoding="utf-8")
    op.execute("SET LOCAL search_path TO procrastinate")
    # Cursor del driver y sin parámetros: psycopg no interpreta los `%` del SQL (con `exec_driver_sql` sí los interpretaría).
    cursor = op.get_bind().connection.cursor()
    try:
        cursor.execute(sql)
    finally:
        cursor.close()
    op.execute("GRANT USAGE ON SCHEMA procrastinate TO abasto_worker")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA procrastinate TO abasto_worker")
    op.execute("GRANT USAGE ON ALL SEQUENCES IN SCHEMA procrastinate TO abasto_worker")
    op.execute("GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA procrastinate TO abasto_worker")


def downgrade() -> None:
    # Borrar el esquema borra también su ACL y sus privilegios por defecto: se vuelven a dejar como los dejó la primera revisión.
    op.execute("DROP SCHEMA procrastinate CASCADE")
    op.execute("CREATE SCHEMA procrastinate AUTHORIZATION abasto_owner")
    op.execute("REVOKE ALL ON SCHEMA procrastinate FROM PUBLIC")
    op.execute("GRANT USAGE ON SCHEMA procrastinate TO abasto_respaldo")
    op.execute("ALTER DEFAULT PRIVILEGES FOR ROLE abasto_owner IN SCHEMA procrastinate GRANT SELECT ON TABLES TO abasto_respaldo")
    op.execute(
        "ALTER DEFAULT PRIVILEGES FOR ROLE abasto_owner IN SCHEMA procrastinate GRANT SELECT ON SEQUENCES TO abasto_respaldo"
    )
