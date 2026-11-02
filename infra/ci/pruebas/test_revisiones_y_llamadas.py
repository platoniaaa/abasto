"""Casos de borde de `revisiones.py` y de `llamadas_a` (07 RF-BD-027.CA3, CA6 y CA7; RF-BD-028.CA6)."""

from pathlib import Path

import pytest

from infra.ci.importaciones import llamadas_a
from infra.ci.revisiones import checks_reemplazados_sin_not_valid, revisiones_sin_ddl_explicito

TABLA_COMPLETA = '''
def upgrade() -> None:
    op.execute("""
        CREATE TABLE abasto.demo (id uuid PRIMARY KEY, empresa_id uuid NOT NULL DEFAULT app.empresa_actual());
        ALTER TABLE abasto.demo ENABLE ROW LEVEL SECURITY;
        ALTER TABLE abasto.demo FORCE ROW LEVEL SECURITY;
        CREATE POLICY demo_empresa ON abasto.demo USING (empresa_id = app.empresa_actual());
        GRANT SELECT, INSERT ON abasto.demo TO abasto_api;
    """)


def downgrade() -> None:
    op.execute("DROP TABLE abasto.demo")
'''


@pytest.mark.criterio("RF-BD-027.CA3")
def test_una_tabla_con_empresa_id_y_todo_su_ddl_pasa(tmp_path: Path) -> None:
    (tmp_path / "ok.py").write_text(TABLA_COMPLETA, encoding="utf-8")
    assert revisiones_sin_ddl_explicito(tmp_path) == []


@pytest.mark.criterio("RF-BD-027.CA3")
def test_una_tabla_sin_empresa_id_no_exige_rls(tmp_path: Path) -> None:
    (tmp_path / "t.py").write_text(
        'op.execute("CREATE TABLE abasto.plan (id uuid PRIMARY KEY, codigo text)")\n', encoding="utf-8"
    )
    assert revisiones_sin_ddl_explicito(tmp_path) == []


@pytest.mark.criterio("RF-BD-027.CA3")
def test_op_create_table_con_empresa_id_exige_el_ddl_explicito(tmp_path: Path) -> None:
    (tmp_path / "t.py").write_text(
        'op.create_table("demo", sa.Column("empresa_id", sa.Uuid()), schema="abasto")\n', encoding="utf-8"
    )
    assert revisiones_sin_ddl_explicito(tmp_path) == [
        ("t.py", "abasto.demo: falta ENABLE ROW LEVEL SECURITY, FORCE ROW LEVEL SECURITY, CREATE POLICY y GRANT")
    ]


@pytest.mark.criterio("RF-BD-027.CA3")
def test_el_ddl_de_otra_tabla_no_cuenta(tmp_path: Path) -> None:
    (tmp_path / "t.py").write_text(TABLA_COMPLETA.replace("ON abasto.demo TO", "ON abasto.otra TO"), encoding="utf-8")
    assert revisiones_sin_ddl_explicito(tmp_path) == [("t.py", "abasto.demo: falta GRANT")]


@pytest.mark.criterio("RF-BD-027.CA3")
def test_lo_que_hay_en_downgrade_no_cuenta(tmp_path: Path) -> None:
    (tmp_path / "t.py").write_text(
        'def upgrade() -> None:\n    op.execute("SELECT 1")\n\n\n'
        'def downgrade() -> None:\n    op.execute("CREATE TABLE abasto.demo (empresa_id uuid)")\n',
        encoding="utf-8",
    )
    assert revisiones_sin_ddl_explicito(tmp_path) == []


@pytest.mark.criterio("RF-BD-027.CA3")
def test_una_carpeta_que_no_existe_falla_en_voz_alta(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        revisiones_sin_ddl_explicito(tmp_path / "no_existe")
    with pytest.raises(FileNotFoundError):
        checks_reemplazados_sin_not_valid(tmp_path / "no_existe")


REEMPLAZO = (
    'op.execute("ALTER TABLE abasto.feriado DROP CONSTRAINT feriado_tipo_check, ADD CONSTRAINT feriado_tipo_check '
    "CHECK (tipo IN ('nacional', 'otro')) NOT VALID\")\n"
)


@pytest.mark.criterio("RF-BD-028.CA6")
def test_el_reemplazo_con_not_valid_y_validate_pasa(tmp_path: Path) -> None:
    (tmp_path / "ok.py").write_text(
        REEMPLAZO + 'op.execute("ALTER TABLE abasto.feriado VALIDATE CONSTRAINT feriado_tipo_check")\n'
    )
    assert checks_reemplazados_sin_not_valid(tmp_path) == []


@pytest.mark.criterio("RF-BD-028.CA6")
def test_el_reemplazo_sin_validate_se_reporta(tmp_path: Path) -> None:
    (tmp_path / "t.py").write_text(REEMPLAZO)
    assert checks_reemplazados_sin_not_valid(tmp_path) == [("t.py", "feriado_tipo_check: falta VALIDATE CONSTRAINT")]


@pytest.mark.criterio("RF-BD-028.CA6")
def test_un_check_nuevo_sin_drop_no_es_un_reemplazo(tmp_path: Path) -> None:
    (tmp_path / "t.py").write_text('op.execute("ALTER TABLE abasto.x ADD CONSTRAINT x_a_check CHECK (a > 0)")\n')
    assert checks_reemplazados_sin_not_valid(tmp_path) == []


@pytest.mark.criterio("RF-BD-027.CA6", "RF-BD-027.CA4")
def test_llamadas_a_encuentra_metodos_y_no_nombres_sueltos(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("Base.metadata.create_all(motor)\ncomando.upgrade(c)\ncreate_all()\n")
    (tmp_path / "b.py").write_text("def upgrade():\n    pass\nx = create_all\n")
    assert llamadas_a(tmp_path, ("create_all", "upgrade")) == [("a.py", "create_all"), ("a.py", "upgrade")]
    assert llamadas_a(tmp_path, ("downgrade",)) == []


@pytest.mark.criterio("RF-BD-027.CA6")
def test_llamadas_a_falla_si_la_raiz_no_existe(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        llamadas_a(tmp_path / "no_existe", ("create_all",))
