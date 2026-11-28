"""La revisión `d9f1b3c5e7a2` (cobro mensual y rebotes): la bajada no deja una contratación `cancelada` fuera del CHECK."""

import psycopg
import pytest

from infra.local.bd_local import aplicar_migraciones, bajar_migraciones

REVISION = "d9f1b3c5e7a2"
ANTERIOR = "d4f6a8c0e2b4"
_EMPRESA = "00000000-0000-0000-0000-0000000000c7"


@pytest.mark.bd
def test_la_bajada_trata_las_contrataciones_canceladas(base_vacia) -> None:
    aplicar_migraciones(base_vacia.migraciones, REVISION)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con, con.transaction():
        con.execute("SET LOCAL session_replication_role = replica")  # la fila llega cancelada sin pasar por la máquina
        con.execute("INSERT INTO abasto.empresa (id, nombre_fantasia) VALUES (%s, 'Ferretería Demo')", (_EMPRESA,))
        con.execute(
            "INSERT INTO abasto.solicitud_plan_pago (empresa_id, estado, origen, contacto_nombre, contacto_correo, "
            "cancelada_en, motivo_cancelacion) VALUES (%s, 'cancelada', 'desde_abasto', 'Ana Demo', 'ana.demo@abasto.test', "
            "now(), 'Por ahora no')",
            (_EMPRESA,),
        )
    bajar_migraciones(base_vacia.migraciones, ANTERIOR)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        fila = con.execute(
            "SELECT estado, motivo_descarte, descartada_en IS NOT NULL FROM abasto.solicitud_plan_pago WHERE empresa_id = %s",
            (_EMPRESA,),
        ).fetchone()
        assert fila == ("descartada", "retirada_por_cliente", True)
    aplicar_migraciones(base_vacia.migraciones, REVISION)
