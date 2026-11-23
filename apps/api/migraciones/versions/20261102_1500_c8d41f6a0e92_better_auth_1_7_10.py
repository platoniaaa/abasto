"""Better Auth: el esquema de su CLI en `better_auth` y la tabla propia `bloqueo_ingreso`.

Revision ID: c8d41f6a0e92
Revises: 9c4e2a7f1b53
Create Date: 2026-11-02 15:00

Instala en el esquema `better_auth` el SQL que genera `@better-auth/cli generate` (1.4.22) sobre
`apps/web/src/lib/auth/esquema.ts` con `better-auth` 1.7.10 (`datos/better_auth_1.7.10_esquema.sql`, 07 RF-BD-026.CA1 y
RF-BD-027.CA8): `user`, `session`, `account`, `verification`, `organization`, `member`, `invitation`, `jwks` y `rateLimit`,
con los campos adicionales `user.terminos_version`, `user.terminos_aceptados_en` y `session.reautenticado_en` (D15, D29) y
sin la tabla ni la columna de la 2FA (C3). Agrega la tabla propia `bloqueo_ingreso` (D29, T1-g) y da a `abasto_auth` lectura
y escritura de todas. `abasto_api` y `abasto_worker` no reciben nada; el respaldo ya lee el esquema por los privilegios por
defecto de la primera revisión.

El SQL no califica sus objetos, así que se corre con `SET LOCAL search_path TO better_auth`, como el de Procrastinate: nada
queda en `public`. La migración propia de Better Auth (`migrate`) no se ejecuta nunca (07 RF-BD-026.CA1).

Diferencias con la documentación de Better Auth (07 RF-BD-026.CA8): ninguna en los nombres de columna que Abasto usa; los
tipos son los de `COLUMNAS_QUE_USA_ABASTO` en `pruebas/migraciones/test_better_auth.py`. El DDL de la CLI coincide con el que
compila `getMigrations` de `better-auth` 1.7.10 sobre la misma configuración, salvo el índice único redundante
`organization_slug_uidx` (`slug` ya es `unique`), que solo emite la CLI y no cambia el comportamiento.

Cuando suba `better-auth`, la prueba `test_esquema_better_auth_de_la_version_fijada` obliga a agregar una revisión nueva con
la diferencia de DDL (no se reemplaza este archivo).
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import RUTA_DATOS

revision: str = "c8d41f6a0e92"
down_revision: str | Sequence[str] | None = "9c4e2a7f1b53"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ESQUEMA_SQL = "better_auth_1.7.10_esquema.sql"

# D29: el conteo de intentos por cuenta que Better Auth no trae (06 RF-SEG-013.CA3).
# Sin RLS: no tiene empresa_id y solo abasto_auth la toca.
SQL_BLOQUEO_INGRESO = """
CREATE TABLE better_auth.bloqueo_ingreso (
    auth_user_id text PRIMARY KEY REFERENCES better_auth."user" (id) ON DELETE CASCADE,
    intentos integer NOT NULL DEFAULT 0 CONSTRAINT bloqueo_ingreso_intentos_no_negativos CHECK (intentos >= 0),
    bloqueado_hasta timestamptz
)
"""


def upgrade() -> None:
    sql = (RUTA_DATOS / ESQUEMA_SQL).read_text(encoding="utf-8")
    op.execute("SET LOCAL search_path TO better_auth")
    cursor = op.get_bind().connection.cursor()  # cursor del driver y sin parámetros: el SQL trae `%` y comillas
    try:
        cursor.execute(sql)
    finally:
        cursor.close()
    op.execute(SQL_BLOQUEO_INGRESO)
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA better_auth TO abasto_auth")


def downgrade() -> None:
    # Borrar el esquema borra también su ACL y sus privilegios por defecto: se deja como lo dejó la primera revisión,
    # que luego lo borra vacío.
    op.execute("DROP SCHEMA better_auth CASCADE")
    op.execute("CREATE SCHEMA better_auth AUTHORIZATION abasto_owner")
    op.execute("REVOKE ALL ON SCHEMA better_auth FROM PUBLIC")
    op.execute("GRANT USAGE ON SCHEMA better_auth TO abasto_auth, abasto_respaldo")
    op.execute("ALTER DEFAULT PRIVILEGES FOR ROLE abasto_owner IN SCHEMA better_auth GRANT SELECT ON TABLES TO abasto_respaldo")
    op.execute(
        "ALTER DEFAULT PRIVILEGES FOR ROLE abasto_owner IN SCHEMA better_auth GRANT SELECT ON SEQUENCES TO abasto_respaldo"
    )
