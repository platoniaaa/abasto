"""La revisión `b6d8f0a2c4e7` (cancelar hasta el fin del período): columnas, CHECK, transición nueva y bajada."""

import psycopg
import pytest

from infra.local.bd_local import aplicar_migraciones, bajar_migraciones

REVISION = "b6d8f0a2c4e7"
ANTERIOR = "a7c3e9f1b5d2"
_COLUMNAS = (
    "SELECT column_name, data_type, is_nullable FROM information_schema.columns WHERE table_schema = 'abasto' "
    "AND table_name = 'plan_asignado' AND column_name IN ('termina_en', 'termino_pedido_en') ORDER BY column_name"
)
_TRANSICION = (
    "SELECT count(*) FROM abasto.transicion_permitida WHERE entidad = 'solicitud_plan_pago' AND desde = 'cancelada' "
    "AND hacia = 'activo'"
)
_EMPRESA = "00000000-0000-0000-0000-0000000000e6"
_CONTEXTO = "SELECT app.fijar_contexto(%s::uuid, NULL, 'sistema', 'todas', NULL, false, 'sistema', gen_random_uuid()::text)"


@pytest.mark.bd
def test_el_termino_del_plan_sube_valida_y_baja(base_vacia) -> None:
    aplicar_migraciones(base_vacia.migraciones, REVISION)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        assert con.execute(_COLUMNAS).fetchall() == [
            ("termina_en", "timestamp with time zone", "YES"),
            ("termino_pedido_en", "timestamp with time zone", "YES"),
        ]
        assert con.execute(_TRANSICION).fetchone() == (1,)
        with con.transaction(force_rollback=True):
            con.execute(_CONTEXTO, (_EMPRESA,))
            con.execute("INSERT INTO abasto.empresa (id, nombre_fantasia) VALUES (%s, 'Ferretería Demo')", (_EMPRESA,))
            con.execute(
                "INSERT INTO abasto.plan_asignado (empresa_id, plan_id, desde) "
                "SELECT %s, id, now() FROM app.plan_vigente('pago')",
                (_EMPRESA,),
            )
            for cambio in (
                "termina_en = now() + interval '1 day'",  # sin el instante en que se pidió
                "termino_pedido_en = now()",
                "termina_en = desde, termino_pedido_en = now()",  # no termina antes de empezar
            ):
                with pytest.raises(psycopg.errors.CheckViolation), con.transaction():
                    con.execute(f"UPDATE abasto.plan_asignado SET {cambio} WHERE empresa_id = %s", (_EMPRESA,))  # noqa: S608
            con.execute(
                "UPDATE abasto.plan_asignado SET termina_en = now() + interval '1 day', termino_pedido_en = now() "
                "WHERE empresa_id = %s",
                (_EMPRESA,),
            )
    bajar_migraciones(base_vacia.migraciones, ANTERIOR)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        assert con.execute(_COLUMNAS).fetchall() == []
        assert con.execute(_TRANSICION).fetchone() == (0,)
    aplicar_migraciones(base_vacia.migraciones, REVISION)


@pytest.mark.bd
@pytest.mark.parametrize(
    ("termina", "queda"),
    [("-1 day", [("gratis", False, 0)]), ("10 days", [("pago", False, 0)])],
    ids=["ya_termino", "sigue_corriendo"],
)
def test_la_bajada_no_deja_a_un_cancelado_listo_para_cobrar(base_vacia, termina: str, queda: list[tuple[str, bool, int]]) -> None:
    """El código anterior no conoce el término y cobraría cada mes a quien canceló."""
    aplicar_migraciones(base_vacia.migraciones, REVISION)
    with psycopg.connect(base_vacia.admin) as con:
        con.execute(_CONTEXTO, (_EMPRESA,))
        con.execute("INSERT INTO abasto.empresa (id, nombre_fantasia) VALUES (%s, 'Ferretería Demo')", (_EMPRESA,))
        con.execute(
            "INSERT INTO abasto.plan_asignado (empresa_id, plan_id, desde, forma_cobro, termina_en, termino_pedido_en) "
            "SELECT %s, id, now() - interval '40 days', 'transferencia', now() + CAST(%s AS interval), now() - interval '5 days' "
            "FROM app.plan_vigente('pago')",
            (_EMPRESA, termina),
        )
    bajar_migraciones(base_vacia.migraciones, ANTERIOR)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        assert (
            con.execute(
                "SELECT p.codigo, pa.hasta IS NOT NULL, pa.precio_acordado_clp FROM abasto.plan_asignado pa "
                "JOIN abasto.plan p ON p.id = pa.plan_id WHERE pa.empresa_id = %s ORDER BY pa.desde",
                (_EMPRESA,),
            ).fetchall()
            == queda
        )
