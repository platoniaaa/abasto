"""la baja de una cuenta borra sus canales, su push y el contenido de sus conversaciones; dejar una empresa, sus canales de ahí

Revision ID: b7d9f1a3c5e8
Revises: f6a8c0e2b4d5
Create Date: 2026-11-24 09:00

01 RF-PLAT-008.CA1, 05 RF-ABA-101.CA5 y CA6. Solo agrega: dos funciones de disparador de `abasto_puerta` (07 §3.3.4), sus
disparadores y los privilegios que usan. No toca `app.borrar_cuenta_usuario`: el disparador de `usuario` corre en su misma
transacción, cuando el espejo fija `eliminado_en`, sea quien sea el que pide la baja.

- `app.borrar_datos_personales_de_usuario()`: al fijarse `usuario.eliminado_en`, borra `canal_persona` y `suscripcion_push` de la
  persona en todas las empresas (también en las que ya dejó) y deja sus conversaciones solo con fechas y tipo, y sus mensajes sin
  contenido. Conserva `consumo_ia` y la auditoría, que es de solo inserción y guarda el `usuario_id`.
- `app.borrar_canales_de_membresia()`: al desactivarse una membresía, borra sus canales y su push en esa empresa. Las
  conversaciones siguen hasta su retención (RF-ABA-101.CA5).

Una sola vez, borra también lo mismo de las cuentas cerradas y de las membresías desactivadas antes de esta revisión, y lo deja
anotado en la auditoría. No se deshace al bajar.

Además, `session_registrar_ingreso` no corre para una sesión que nace vencida: con la segunda clave, el cambio de contraseña abre
una así y no es un ingreso (01 RF-PLAT-004.CA8, RF-ADM-001.CA5).
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import ROL_DUENO, dar_a_la_puerta, registrar_migracion_datos
from sqlalchemy import text

revision: str = "b7d9f1a3c5e8"
down_revision: str | Sequence[str] | None = "f6a8c0e2b4d5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FUNCIONES = ("app.borrar_datos_personales_de_usuario()", "app.borrar_canales_de_membresia()")


_LIMPIEZA = (
    """
    DELETE FROM abasto.canal_persona c WHERE EXISTS (
      SELECT 1 FROM abasto.membresia m JOIN abasto.usuario u ON u.id = m.usuario_id
       WHERE m.empresa_id = c.empresa_id AND m.usuario_id = c.usuario_id
         AND (m.estado = 'desactivada' OR u.eliminado_en IS NOT NULL))
    """,
    """
    DELETE FROM abasto.suscripcion_push s WHERE EXISTS (
      SELECT 1 FROM abasto.usuario u WHERE u.id = s.usuario_id AND u.eliminado_en IS NOT NULL)
      OR EXISTS (SELECT 1 FROM abasto.membresia m WHERE m.empresa_id = s.empresa_id AND m.usuario_id = s.usuario_id
                  AND m.estado = 'desactivada')
    """,
    """
    UPDATE abasto.mensaje m SET contenido = NULL, datos = NULL, contenido_borrado_en = now()
      FROM abasto.conversacion c JOIN abasto.usuario u ON u.id = c.usuario_id
     WHERE c.id = m.conversacion_id AND u.eliminado_en IS NOT NULL AND m.contenido_borrado_en IS NULL
    """,
    """
    UPDATE abasto.conversacion c SET titulo = NULL, contexto_pagina = NULL
      FROM abasto.usuario u
     WHERE u.id = c.usuario_id AND u.eliminado_en IS NOT NULL AND (c.titulo IS NOT NULL OR c.contexto_pagina IS NOT NULL)
    """,
)


def _disparador_de_ingreso(condicion: str) -> None:
    """Recrea `session_registrar_ingreso`. Lo hace `abasto_migraciones`: su función no tiene `EXECUTE` para `abasto_owner`."""
    op.execute("DROP TRIGGER session_registrar_ingreso ON better_auth.session")
    op.execute(
        'CREATE TRIGGER session_registrar_ingreso AFTER INSERT OR UPDATE OF "activeOrganizationId" ON better_auth.session '
        f"FOR EACH ROW {condicion} EXECUTE FUNCTION app.registrar_ingreso()"
    )


def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION app.borrar_datos_personales_de_usuario() RETURNS trigger
          LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $cuerpo$
        BEGIN
            DELETE FROM abasto.canal_persona WHERE usuario_id = NEW.id;
            DELETE FROM abasto.suscripcion_push WHERE usuario_id = NEW.id;
            UPDATE abasto.mensaje SET contenido = NULL, datos = NULL, contenido_borrado_en = now()
             WHERE conversacion_id IN (SELECT c.id FROM abasto.conversacion c WHERE c.usuario_id = NEW.id)
               AND contenido_borrado_en IS NULL;
            UPDATE abasto.conversacion SET titulo = NULL, contexto_pagina = NULL WHERE usuario_id = NEW.id;
            RETURN NULL;
        END $cuerpo$
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.borrar_canales_de_membresia() RETURNS trigger
          LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $cuerpo$
        BEGIN
            DELETE FROM abasto.canal_persona WHERE empresa_id = NEW.empresa_id AND usuario_id = NEW.usuario_id;
            DELETE FROM abasto.suscripcion_push WHERE empresa_id = NEW.empresa_id AND usuario_id = NEW.usuario_id;
            RETURN NULL;
        END $cuerpo$
        """
    )
    op.execute(
        """
        CREATE TRIGGER usuario_borrar_datos_personales AFTER UPDATE OF eliminado_en ON abasto.usuario
          FOR EACH ROW WHEN (OLD.eliminado_en IS NULL AND NEW.eliminado_en IS NOT NULL)
          EXECUTE FUNCTION app.borrar_datos_personales_de_usuario()
        """
    )
    op.execute(
        """
        CREATE TRIGGER membresia_borrar_canales AFTER UPDATE OF estado ON abasto.membresia
          FOR EACH ROW WHEN (OLD.estado IS DISTINCT FROM NEW.estado AND NEW.estado = 'desactivada')
          EXECUTE FUNCTION app.borrar_canales_de_membresia()
        """
    )
    for firma in FUNCIONES:
        op.execute(f"REVOKE EXECUTE ON FUNCTION {firma} FROM PUBLIC")
    op.execute("GRANT DELETE ON abasto.canal_persona TO abasto_puerta")
    op.execute("GRANT SELECT, DELETE ON abasto.suscripcion_push TO abasto_puerta")
    op.execute("GRANT SELECT ON abasto.conversacion, abasto.mensaje TO abasto_puerta")
    op.execute("GRANT UPDATE (titulo, contexto_pagina) ON abasto.conversacion TO abasto_puerta")
    op.execute("GRANT UPDATE (contenido, datos, contenido_borrado_en) ON abasto.mensaje TO abasto_puerta")
    dar_a_la_puerta(op.get_bind(), FUNCIONES)

    op.execute("RESET ROLE")  # abasto_migraciones (BYPASSRLS): ve las filas de todas las empresas
    try:
        conexion = op.get_bind()
        filas = sum(max(conexion.execute(text(sentencia)).rowcount, 0) for sentencia in _LIMPIEZA)
        registrar_migracion_datos(conexion, revision, "canal_persona", filas)
        _disparador_de_ingreso('WHEN (NEW."expiresAt" > now())')
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")


def downgrade() -> None:
    op.execute("DROP TRIGGER membresia_borrar_canales ON abasto.membresia")
    op.execute("DROP TRIGGER usuario_borrar_datos_personales ON abasto.usuario")
    op.execute("RESET ROLE")  # `abasto_migraciones` es miembro de `abasto_puerta`, la dueña de las funciones
    _disparador_de_ingreso("")
    for firma in FUNCIONES:
        op.execute(f"DROP FUNCTION {firma}")
    op.execute("SET ROLE abasto_owner")
    op.execute("REVOKE UPDATE (contenido, datos, contenido_borrado_en) ON abasto.mensaje FROM abasto_puerta")
    op.execute("REVOKE UPDATE (titulo, contexto_pagina) ON abasto.conversacion FROM abasto_puerta")
    op.execute("REVOKE SELECT ON abasto.conversacion, abasto.mensaje FROM abasto_puerta")
    op.execute("REVOKE SELECT, DELETE ON abasto.suscripcion_push FROM abasto_puerta")
    op.execute("REVOKE DELETE ON abasto.canal_persona FROM abasto_puerta")
