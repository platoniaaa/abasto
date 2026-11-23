"""La base desechable de las pruebas de Vitest con base (decisión 14.16 del plan B1)."""

import psycopg
import pytest

from infra.local.base_para_vitest import PREFIJO, borrar, crear


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-006.CA2")
def test_crear_entrega_una_base_migrada_solo_con_la_url_de_abasto_auth(conexion_admin) -> None:
    datos = crear()
    try:
        assert set(datos) == {"nombre", "BD_WEB_URL"}
        assert datos["nombre"].startswith(f"{PREFIJO}_")
        with psycopg.connect(datos["BD_WEB_URL"]) as con:
            assert con.execute("SELECT current_user").fetchone() == ("abasto_auth",)
            assert con.execute("SELECT count(*) FROM better_auth.jwks").fetchone() == (0,)
    finally:
        borrar(datos["nombre"])
    with pytest.raises(ValueError):
        borrar("abasto")
