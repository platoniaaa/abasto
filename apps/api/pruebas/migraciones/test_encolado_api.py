"""La API solo encola: la revisión `encolado_api` (Tarea 7a de B1, bloque F; decisión T7-f)."""

import pytest


@pytest.mark.bd
def test_la_api_solo_encola(conexion_migrada) -> None:
    c = conexion_migrada
    assert c.execute("SELECT has_schema_privilege('abasto_api', 'procrastinate', 'USAGE')").fetchone() == (True,)
    for tabla in ("procrastinate_jobs", "procrastinate_events"):
        privilegios = {
            p: c.execute("SELECT has_table_privilege('abasto_api', %s, %s)", (f"procrastinate.{tabla}", p)).fetchone()[0]
            for p in ("SELECT", "INSERT", "UPDATE", "DELETE")
        }
        assert privilegios == {"SELECT": True, "INSERT": True, "UPDATE": False, "DELETE": False}, tabla
    ejecutables = {
        nombre
        for nombre, ok in c.execute(
            "SELECT p.proname, has_function_privilege('abasto_api', p.oid, 'EXECUTE') FROM pg_proc p "
            "JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'procrastinate' AND p.prokind = 'f'"
        ).fetchall()
        if ok
    }
    assert ejecutables == {"procrastinate_defer_jobs_v1"}
