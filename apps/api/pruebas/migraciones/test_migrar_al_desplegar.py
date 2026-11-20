"""`migraciones/desplegar.py`: migra una base vacía hasta la cabeza, es repetible y respeta el candado de otro despliegue."""

import psycopg
import pytest
from migraciones.desplegar import CLAVE_CANDADO, migrar
from utiles_bd import UrlsBase

from abasto_api.bd.revision import cabeza_esperada


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-027.CA5")
def test_migra_hasta_la_cabeza_y_es_repetible(base_vacia: UrlsBase) -> None:
    assert migrar(base_vacia.migraciones) == (None, cabeza_esperada())
    assert migrar(base_vacia.migraciones) == (cabeza_esperada(), cabeza_esperada())


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-027.CA5")
def test_espera_el_candado_de_otro_despliegue(base_vacia: UrlsBase) -> None:
    with psycopg.connect(base_vacia.migraciones, autocommit=True) as otro:
        otro.execute("SELECT pg_advisory_lock(hashtextextended(%s, 0))", (CLAVE_CANDADO,))
        with pytest.raises(TimeoutError):
            migrar(base_vacia.migraciones, espera_segundos=0.5)
