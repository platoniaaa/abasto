"""Better Auth: segunda clave (plugin `twoFactor`, TOTP) para dueños y el panel de plataforma (B10; levanta C3)

Revision ID: b3d5f7a9c1e4
Revises: a7c9e1b3d5f0
Create Date: 2026-11-20 11:00:00

Aplica la diferencia entre `datos/better_auth_1.7.10_esquema.sql` (revisión `c8d41f6a0e92`, sin 2FA) y
`datos/better_auth_1.7.10_esquema_2fa.sql`, que es lo que genera la CLI de Better Auth sobre `apps/web/src/lib/auth/esquema.ts`
con `twoFactor()`: la columna `user."twoFactorEnabled"` y la tabla `"twoFactor"` con sus dos índices. Better Auth guarda el
secreto TOTP cifrado con `BETTER_AUTH_SECRET` y los códigos de respaldo cifrados; los valores por defecto (`false`, `true`, `0`)
los pone Better Auth, como en el DDL de su CLI. `abasto_auth` opera la tabla; el respaldo la lee por los privilegios por defecto.
La única diferencia conocida con `getMigrations` sigue siendo el índice redundante `organization_slug_uidx` de `c8d41f6a0e92`.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "b3d5f7a9c1e4"
down_revision: str | Sequence[str] | None = "a7c9e1b3d5f0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute('ALTER TABLE better_auth."user" ADD COLUMN "twoFactorEnabled" boolean')
    op.execute(
        'CREATE TABLE better_auth."twoFactor" ("id" text not null primary key, "secret" text not null,'
        ' "backupCodes" text not null,'
        ' "userId" text not null references better_auth."user" ("id") on delete cascade, "verified" boolean,'
        ' "failedVerificationCount" integer, "lockedUntil" timestamptz)'
    )
    op.execute('CREATE INDEX "twoFactor_secret_idx" ON better_auth."twoFactor" ("secret")')
    op.execute('CREATE INDEX "twoFactor_userId_idx" ON better_auth."twoFactor" ("userId")')
    op.execute('GRANT SELECT, INSERT, UPDATE, DELETE ON better_auth."twoFactor" TO abasto_auth')


def downgrade() -> None:
    op.execute('DROP TABLE better_auth."twoFactor"')
    op.execute('ALTER TABLE better_auth."user" DROP COLUMN "twoFactorEnabled"')
