# ruff: noqa: E501 -- cada sentencia SQL va completa
"""canales de Abastin por plan: `teams` como canal de aprobación (decisión del fundador del 18-11-2026)

Revision ID: e4f6a8c0d2b3
Revises: b7e2c4a9d351
Create Date: 2026-11-19 10:00:00

Gratis, la prueba y «1 sucursal» aprueban solo en la app; Premium y Corporativo además por correo, WhatsApp o Teams
(función `canales_mensajeria` del plan). Teams va simulado como WhatsApp (TODO(definitiva): Microsoft Graph).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "e4f6a8c0d2b3"
down_revision: str | Sequence[str] | None = "b7e2c4a9d351"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Ampliar una enumeración: NOT VALID y luego VALIDATE, para no bloquear la tabla mientras se revisan las filas (RF-BD-028.CA6).
    op.execute(
        """
        ALTER TABLE abasto.empresa
            DROP CONSTRAINT ck_empresa_abastin_canal_aprobacion_valido,
            ADD CONSTRAINT ck_empresa_abastin_canal_aprobacion_valido CHECK (abastin_canal_aprobacion IN ('app', 'correo', 'whatsapp', 'teams')) NOT VALID
        """
    )
    op.execute("ALTER TABLE abasto.empresa VALIDATE CONSTRAINT ck_empresa_abastin_canal_aprobacion_valido")


def downgrade() -> None:
    op.execute("UPDATE abasto.empresa SET abastin_canal_aprobacion = 'whatsapp' WHERE abastin_canal_aprobacion = 'teams'")
    op.execute(
        """
        ALTER TABLE abasto.empresa
            DROP CONSTRAINT ck_empresa_abastin_canal_aprobacion_valido,
            ADD CONSTRAINT ck_empresa_abastin_canal_aprobacion_valido CHECK (abastin_canal_aprobacion IN ('app', 'correo', 'whatsapp'))
        """
    )
