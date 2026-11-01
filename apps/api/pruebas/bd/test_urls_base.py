"""`urls_base` arma una URL libpq por rol contra una base del clúster del ambiente."""

import pytest
from utiles_bd import urls_base

ENTORNO = {
    "BD_HOST": "127.0.0.1",
    "BD_PUERTO": "20123",
    "BD_CLAVE_POSTGRES": "clave+admin/1",
    "BD_CLAVE_ABASTO_MIGRACIONES": "clave-migraciones",
    "BD_CLAVE_ABASTO_API": "clave-api",
    "BD_CLAVE_ABASTO_WORKER": "clave-worker",
    "BD_CLAVE_ABASTO_AUTH": "clave-auth",
}


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_urls_base_arma_una_url_por_rol() -> None:
    urls = urls_base("abasto_prueba_0a1b2c3d", ENTORNO)
    assert urls.nombre == "abasto_prueba_0a1b2c3d"
    assert urls.admin == "postgresql://postgres:clave%2Badmin%2F1@127.0.0.1:20123/abasto_prueba_0a1b2c3d"
    assert urls.migraciones == "postgresql://abasto_migraciones:clave-migraciones@127.0.0.1:20123/abasto_prueba_0a1b2c3d"
    assert urls.api == "postgresql://abasto_api:clave-api@127.0.0.1:20123/abasto_prueba_0a1b2c3d"
    assert urls.trabajador == "postgresql://abasto_worker:clave-worker@127.0.0.1:20123/abasto_prueba_0a1b2c3d"
    assert urls.auth == "postgresql://abasto_auth:clave-auth@127.0.0.1:20123/abasto_prueba_0a1b2c3d"


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_urls_base_falla_si_falta_una_variable() -> None:
    entorno = {k: v for k, v in ENTORNO.items() if k != "BD_CLAVE_ABASTO_AUTH"}
    with pytest.raises(KeyError, match="BD_CLAVE_ABASTO_AUTH"):
        urls_base("abasto", entorno)
