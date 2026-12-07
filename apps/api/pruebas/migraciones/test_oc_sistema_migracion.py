"""La revisión `d5f7a9c1e3b6` (OC en formato para tu sistema): columnas nuevas, sus CHECK y la bajada."""

from uuid import uuid4

import psycopg
import pytest

from infra.local.bd_local import aplicar_migraciones, bajar_migraciones

REVISION = "d5f7a9c1e3b6"
ANTERIOR = "a7c9e1f3b5d8"
_COLUMNAS = (
    "SELECT table_name, column_name, data_type FROM information_schema.columns WHERE table_schema = 'abasto' "
    "AND column_name IN ('formato_oc_sistema', 'formato_oc_sistema_revision', 'codigo_proveedor') "
    "OR (table_schema = 'abasto' AND table_name = 'proveedor' AND column_name = 'rut') ORDER BY table_name, column_name"
)
_EMPRESA = "00000000-0000-0000-0000-0000000000e5"


@pytest.mark.bd
def test_oc_para_tu_sistema_sube_valida_y_baja(base_vacia) -> None:
    aplicar_migraciones(base_vacia.migraciones, REVISION)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        assert con.execute(_COLUMNAS).fetchall() == [
            ("empresa", "formato_oc_sistema", "jsonb"),
            ("empresa", "formato_oc_sistema_revision", "integer"),
            ("producto_proveedor", "codigo_proveedor", "text"),
            ("proveedor", "rut", "text"),
        ]
        with con.transaction(force_rollback=True):
            con.execute(
                "SELECT app.fijar_contexto(%s::uuid, NULL, 'sistema', 'todas', NULL, false, 'sistema', %s)",
                (_EMPRESA, str(uuid4())),
            )
            con.execute("INSERT INTO abasto.empresa (id, nombre_fantasia) VALUES (%s, 'Ferretería Demo')", (_EMPRESA,))
            fila = con.execute(
                "SELECT formato_oc_sistema, formato_oc_sistema_revision FROM abasto.empresa WHERE id = %s", (_EMPRESA,)
            ).fetchone()
            assert fila == (None, 0)  # lo que hace main: valores de Chile
            con.execute('UPDATE abasto.empresa SET formato_oc_sistema = \'{"separador": ";"}\' WHERE id = %s', (_EMPRESA,))
            with pytest.raises(psycopg.errors.CheckViolation), con.transaction():
                con.execute("UPDATE abasto.empresa SET formato_oc_sistema = '[1]' WHERE id = %s", (_EMPRESA,))
            proveedor, producto = uuid4(), uuid4()
            con.execute(
                "INSERT INTO abasto.proveedor (id, empresa_id, codigo, nombre, plazo_declarado_dias_corridos, rut) "
                "VALUES (%s, %s, 'PV1', 'Proveedor Uno', 5, '76123451-K')",
                (proveedor, _EMPRESA),
            )
            with pytest.raises(psycopg.errors.CheckViolation), con.transaction():
                con.execute("UPDATE abasto.proveedor SET rut = '76.123.451-K' WHERE id = %s", (proveedor,))
            con.execute("INSERT INTO abasto.producto (id, empresa_id, codigo) VALUES (%s, %s, 'P1')", (producto, _EMPRESA))
            con.execute(
                "INSERT INTO abasto.producto_proveedor (empresa_id, producto_id, proveedor_id, codigo_proveedor) "
                "VALUES (%s, %s, %s, 'FD-9')",
                (_EMPRESA, producto, proveedor),
            )
            for malo in ("''", "' FD-9'", f"'{'x' * 61}'"):
                with pytest.raises(psycopg.errors.CheckViolation), con.transaction():
                    con.execute(
                        f"UPDATE abasto.producto_proveedor SET codigo_proveedor = {malo} WHERE producto_id = %s", (producto,)
                    )
    bajar_migraciones(base_vacia.migraciones, ANTERIOR)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        assert con.execute(_COLUMNAS).fetchall() == []
    aplicar_migraciones(base_vacia.migraciones, REVISION)
