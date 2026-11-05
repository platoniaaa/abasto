"""La API encola trabajos: lo mínimo de `procrastinate` que necesita `abasto_api` (T7-f).

Revision ID: fd6930c26f26
Revises: b9e3d7a41c60
Create Date: 2026-11-05 12:00

Tarea 7a del bloque B1 (06 RF-SEG-002, fila `abasto_api`: «uso de `procrastinate` para encolar», que B0 dejó para B3;
07 RF-API-018).
Corre como `abasto_owner` (`SET ROLE` de env.py). Da a `abasto_api` el uso del esquema `procrastinate`, `SELECT` e `INSERT` en
`procrastinate_jobs` y `procrastinate_events`, el uso de sus dos secuencias y `EXECUTE` solo de `procrastinate_defer_jobs_v1`: la
API puede dejar un trabajo en la cola, pero no tomarlo, cerrarlo ni borrarlo, y no ejecuta ninguna otra función del esquema.
Cada privilegio tiene su fila en `infra/sql/matriz_grants.csv`.

La cabeza de la que cuelga es la que daba `alembic heads` al escribirla; si cambia al rebasar, se vuelve a apuntar (D43).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "fd6930c26f26"
down_revision: str | Sequence[str] | None = "b9e3d7a41c60"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLAS = "procrastinate.procrastinate_jobs, procrastinate.procrastinate_events"
SECUENCIAS = "procrastinate.procrastinate_jobs_id_seq, procrastinate.procrastinate_events_id_seq"
FUNCION = "procrastinate.procrastinate_defer_jobs_v1(procrastinate.procrastinate_job_to_defer_v1[])"


def upgrade() -> None:
    op.execute("GRANT USAGE ON SCHEMA procrastinate TO abasto_api")
    op.execute(f"GRANT SELECT, INSERT ON {TABLAS} TO abasto_api")
    op.execute(f"GRANT USAGE ON SEQUENCE {SECUENCIAS} TO abasto_api")
    op.execute(f"GRANT EXECUTE ON FUNCTION {FUNCION} TO abasto_api")


def downgrade() -> None:
    op.execute(f"REVOKE EXECUTE ON FUNCTION {FUNCION} FROM abasto_api")
    op.execute(f"REVOKE USAGE ON SEQUENCE {SECUENCIAS} FROM abasto_api")
    op.execute(f"REVOKE SELECT, INSERT ON {TABLAS} FROM abasto_api")
    op.execute("REVOKE USAGE ON SCHEMA procrastinate FROM abasto_api")
