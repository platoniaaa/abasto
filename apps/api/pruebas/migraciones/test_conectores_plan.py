"""La revisión de conectores (`a9d4c2e7f1b3`) enciende `conectores` en Premium sin pisar lo que el fundador ya cambió.

Revisión de la unión: la versión nueva de `plan` es una copia de la vigente en la base que se migra (con el tope de IA que fijó el
fundador desde el panel) y rige desde `now()`; no se siembra con valores escritos a mano ni con una fecha en el pasado.
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest

from infra.local.bd_local import aplicar_migraciones, bajar_migraciones

REVISION = "a9d4c2e7f1b3"
ANTERIOR = "e7b2d4f6a8c1"
_VIGENTE = "SELECT ia_tope_mensual_usd, conectores, limite_usuarios, vigente_desde FROM app.plan_vigente('pago')"
_TOPE_DEL_FUNDADOR = """
    INSERT INTO abasto.plan (codigo, nombre, limite_sucursales, limite_usuarios, limite_productos, ia_tope_mensual_usd,
      red_multisucursal, abastin_permanente, conectores, canales_mensajeria, cobro_en_linea, onboarding_conversacional,
      portal_b2b, precio_mensual_clp, vigente_desde, motivo)
    SELECT codigo, nombre, limite_sucursales, 33, limite_productos, 55.00, red_multisucursal, abastin_permanente, conectores,
      canales_mensajeria, cobro_en_linea, onboarding_conversacional, portal_b2b, precio_mensual_clp,
      now() - interval '1 minute', 'tope cambiado por el fundador hoy (prueba)'
    FROM app.plan_vigente('pago')
"""


def _vigente(con: psycopg.Connection[Any]) -> tuple[Any, ...]:
    """Tope, `conectores` y límite de usuarios de la versión vigente de Premium, y si rige desde hace menos de una hora."""
    fila = con.execute(_VIGENTE).fetchone()
    assert fila is not None
    return (*fila[:3], fila[3] > datetime.now(UTC) - timedelta(hours=1))


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-200.CA1")
def test_premium_recibe_conectores_copiando_la_version_vigente(base_vacia) -> None:
    aplicar_migraciones(base_vacia.migraciones, ANTERIOR)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        con.execute(_TOPE_DEL_FUNDADOR)
        assert _vigente(con) == (Decimal("55.00"), False, 33, True)
    aplicar_migraciones(base_vacia.migraciones, REVISION)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        # El tope y el límite del fundador siguen; solo se enciende la función, desde ahora.
        assert _vigente(con) == (Decimal("55.00"), True, 33, True)
    bajar_migraciones(base_vacia.migraciones, ANTERIOR)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        assert _vigente(con) == (Decimal("55.00"), False, 33, True)
    aplicar_migraciones(base_vacia.migraciones, REVISION)
    aplicar_migraciones(base_vacia.migraciones, REVISION)  # repetir no inserta otra versión
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        assert con.execute("SELECT count(*) FROM abasto.plan WHERE codigo = 'pago' AND conectores").fetchone() == (1,)
