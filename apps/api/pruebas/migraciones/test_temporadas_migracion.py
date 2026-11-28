"""La revisión `f7b9d1e3a5c8` (temporadas y fechas especiales): columnas nuevas, sus CHECK y la bajada."""

import json
from uuid import uuid4

import psycopg
import pytest

from infra.local.bd_local import aplicar_migraciones, bajar_migraciones

REVISION = "f7b9d1e3a5c8"
ANTERIOR = "c8e1a3f5b7d9"
_COLUMNAS = (
    "SELECT table_name, column_name, data_type FROM information_schema.columns WHERE table_schema = 'abasto' "
    "AND column_name IN ('meses_alta', 'factor_alta_declarado', 'fechas_especiales', 'temporada_alta') "
    "ORDER BY table_name, column_name"
)
_EMPRESA = "00000000-0000-0000-0000-0000000000e2"


@pytest.mark.bd
def test_temporadas_sube_valida_y_baja(base_vacia) -> None:
    aplicar_migraciones(base_vacia.migraciones, REVISION)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        assert con.execute(_COLUMNAS).fetchall() == [
            ("empresa", "fechas_especiales", "jsonb"),
            ("producto", "factor_alta_declarado", "numeric"),
            ("producto", "meses_alta", "ARRAY"),
            ("resultado_motor", "temporada_alta", "jsonb"),
        ]
        with con.transaction(force_rollback=True):
            con.execute(
                "SELECT app.fijar_contexto(%s::uuid, NULL, 'sistema', 'todas', NULL, false, 'sistema', %s)",
                (_EMPRESA, str(uuid4())),
            )
            con.execute("INSERT INTO abasto.empresa (id, nombre_fantasia) VALUES (%s, 'Botillería Demo')", (_EMPRESA,))
            con.execute("INSERT INTO abasto.producto (empresa_id, codigo) VALUES (%s, 'P1')", (_EMPRESA,))
            fila = con.execute("SELECT meses_alta, factor_alta_declarado FROM abasto.producto WHERE codigo = 'P1'").fetchone()
            assert fila == ([], None)  # lo que hace main: sin meses fuertes
            con.execute("UPDATE abasto.producto SET meses_alta = '{9,12}', factor_alta_declarado = 2.5 WHERE codigo = 'P1'")
            for malo in ("meses_alta = '{0}'", "meses_alta = '{13}'", "factor_alta_declarado = 1", "factor_alta_declarado = 11"):
                with pytest.raises(psycopg.errors.CheckViolation), con.transaction():
                    con.execute(f"UPDATE abasto.producto SET {malo} WHERE codigo = 'P1'")
            lista = json.dumps([{"nombre": "Fiestas Patrias", "mes": 9}])
            con.execute("UPDATE abasto.empresa SET fechas_especiales = %s::jsonb WHERE id = %s", (lista, _EMPRESA))
            muchas = json.dumps([{"nombre": f"F{i}", "mes": 1} for i in range(31)])
            for malo in ('{"nombre": "x"}', muchas):
                with pytest.raises(psycopg.errors.CheckViolation), con.transaction():
                    con.execute("UPDATE abasto.empresa SET fechas_especiales = %s::jsonb WHERE id = %s", (malo, _EMPRESA))
    bajar_migraciones(base_vacia.migraciones, ANTERIOR)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        assert con.execute(_COLUMNAS).fetchall() == []
    aplicar_migraciones(base_vacia.migraciones, REVISION)


@pytest.mark.bd
def test_fechas_marcadas_sube_valida_y_baja(base_vacia) -> None:
    """La revisión `d4f6a8c0e2b4`: `producto.fechas_alta` (las fechas especiales marcadas, por nombre)."""
    aplicar_migraciones(base_vacia.migraciones, "d4f6a8c0e2b4")
    consulta = (
        "SELECT data_type, column_default FROM information_schema.columns WHERE table_schema = 'abasto' "
        "AND table_name = 'producto' AND column_name = 'fechas_alta'"
    )
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        assert con.execute(consulta).fetchone() == ("ARRAY", "'{}'::text[]")
        with con.transaction(force_rollback=True):
            con.execute(
                "SELECT app.fijar_contexto(%s::uuid, NULL, 'sistema', 'todas', NULL, false, 'sistema', %s)",
                (_EMPRESA, str(uuid4())),
            )
            con.execute("INSERT INTO abasto.empresa (id, nombre_fantasia) VALUES (%s, 'Botillería Demo')", (_EMPRESA,))
            con.execute("INSERT INTO abasto.producto (empresa_id, codigo) VALUES (%s, 'P1')", (_EMPRESA,))
            assert con.execute("SELECT fechas_alta FROM abasto.producto WHERE codigo = 'P1'").fetchone() == ([],)
            con.execute("UPDATE abasto.producto SET fechas_alta = '{\"Fiestas Patrias\"}' WHERE codigo = 'P1'")
            muchas = "{" + ",".join(f"F{i}" for i in range(31)) + "}"
            for malo in ("'{NULL}'", f"'{muchas}'"):
                with pytest.raises(psycopg.errors.CheckViolation), con.transaction():
                    con.execute(f"UPDATE abasto.producto SET fechas_alta = {malo} WHERE codigo = 'P1'")
    bajar_migraciones(base_vacia.migraciones, REVISION)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        assert con.execute(consulta).fetchone() is None
    aplicar_migraciones(base_vacia.migraciones, "d4f6a8c0e2b4")
