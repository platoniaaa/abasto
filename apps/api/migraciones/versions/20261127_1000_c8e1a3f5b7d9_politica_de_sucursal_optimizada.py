# ruff: noqa: E501 -- cada sentencia SQL va completa
"""política de sucursal optimizada (T12 de ver ventas, stock y compras; docs/operacion/prueba-de-escala.md)

Revision ID: c8e1a3f5b7d9
Revises: e4a6c8e0f2b3
Create Date: 2026-11-27 10:00:00

- `app.sucursal_permitida(col)` lleva `SET search_path = ''` (RF-SEG-004.CA3) y no se expande en línea: en las políticas
  restrictivas `<tabla>_sucursal` PostgreSQL la llama una vez por fila (41 de 54 s en Ventas de 10 sucursales y 12 meses).
- Crea dos funciones sin argumentos, también `STABLE`, `SECURITY INVOKER` y `SET search_path = ''`, con EXECUTE solo para
  `abasto_api` y `abasto_worker`: `app.todas_las_sucursales()` (true solo si `app.sucursal_ids` es exactamente `todas`) y
  `app.sucursales_del_contexto()` (la lista; NULL con `todas`, sin contexto o vacío).
- Las 10 políticas `<tabla>_sucursal` pasan a `(SELECT app.todas_las_sucursales()) OR col = ANY (coalesce((SELECT
  app.sucursales_del_contexto()), '{}'))`: subconsultas escalares que se evalúan una vez por consulta. Da lo mismo que hoy:
  `todas` ve todo (también sucursal NULL); una lista ve solo esas; sin contexto, vacío o `{}` no ve nada; un valor mal
  formado falla igual que antes (error de conversión). Mismos roles, comando y carácter restrictivo (ALTER POLICY).
- `app.sucursal_permitida` sigue: la usan consultas explícitas sobre `sucursal`.
- Bajada: vuelve a las expresiones con `app.sucursal_permitida` y borra las dos funciones.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "c8e1a3f5b7d9"
down_revision: str | Sequence[str] | None = "e4a6c8e0f2b3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TODAS = "(SELECT app.todas_las_sucursales())"


def _en(col: str) -> str:
    return f"{col} = ANY (coalesce((SELECT app.sucursales_del_contexto()), '{{}}'::uuid[]))"


def _vieja(col: str) -> str:
    return f"app.sucursal_permitida({col})"


# tabla → (expresión nueva, expresión vieja)
_POLITICAS: dict[str, tuple[str, str]] = {
    t: (f"{_TODAS} OR {_en('sucursal_id')}", _vieja("sucursal_id"))
    for t in ("membresia_sucursal", "venta", "foto_stock", "resultado_motor", "recepcion", "comprometido")
}
_POLITICAS["orden_compra"] = (f"{_TODAS} OR {_en('sucursal_destino_id')}", _vieja("sucursal_destino_id"))
for _t in ("resultado_traslado", "traslado"):
    _POLITICAS[_t] = (
        f"{_TODAS} OR {_en('sucursal_origen_id')} OR {_en('sucursal_destino_id')}",
        f"{_vieja('sucursal_origen_id')} OR {_vieja('sucursal_destino_id')}",
    )
_POLITICAS["politica_asignada"] = (
    f"sucursal_id IS NULL OR {_TODAS} OR {_en('sucursal_id')}",
    f"sucursal_id IS NULL OR {_vieja('sucursal_id')}",
)


def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION app.todas_las_sucursales() RETURNS boolean LANGUAGE sql STABLE SET search_path = ''
        AS $cuerpo$ SELECT coalesce(current_setting('app.sucursal_ids', true) = 'todas', false) $cuerpo$
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.sucursales_del_contexto() RETURNS uuid[] LANGUAGE sql STABLE SET search_path = ''
        AS $cuerpo$ SELECT CASE WHEN current_setting('app.sucursal_ids', true) = 'todas' THEN NULL
            ELSE nullif(current_setting('app.sucursal_ids', true), '')::uuid[] END $cuerpo$
        """
    )
    for funcion in ("todas_las_sucursales()", "sucursales_del_contexto()"):
        op.execute(f"REVOKE EXECUTE ON FUNCTION app.{funcion} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION app.{funcion} TO abasto_api, abasto_worker")
    for tabla, (nueva, _) in _POLITICAS.items():
        op.execute(f"ALTER POLICY {tabla}_sucursal ON abasto.{tabla} USING ({nueva}) WITH CHECK ({nueva})")


def downgrade() -> None:
    for tabla, (_, vieja) in _POLITICAS.items():
        op.execute(f"ALTER POLICY {tabla}_sucursal ON abasto.{tabla} USING ({vieja}) WITH CHECK ({vieja})")
    op.execute("DROP FUNCTION app.sucursales_del_contexto()")
    op.execute("DROP FUNCTION app.todas_las_sucursales()")
