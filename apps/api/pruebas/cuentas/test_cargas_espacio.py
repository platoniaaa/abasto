"""Las cargas sin confirmar no llenan la base: tope por empresa y limpieza de las abandonadas (revisión 12-12-2026 #1 y #5).

Los datos son sintéticos.
"""

from typing import Any

import pytest

from abasto_api.compras import cargas_previas

_MB = 1024 * 1024


def _crear(cuentas: Any, cab: dict[str, str], tamano: int) -> Any:
    return cuentas.cliente.post(
        "/api/v1/cargas/previas",
        json={"tipo": "productos", "nombre_archivo": "p.csv", "tamano_bytes": tamano},
        headers=cab,
    )


@pytest.mark.bd
def test_una_empresa_no_pasa_el_tope_de_lo_subido_sin_confirmar(cuentas: Any) -> None:
    persona = cuentas.persona("ana.espacio@abasto.test")
    empresa = cuentas.empresa(persona, "Ferretería Espacio")
    cab = cuentas.cabeceras(persona, empresa)
    primera = _crear(cuentas, cab, 60 * _MB)
    assert primera.status_code == 201, primera.text
    r = _crear(cuentas, cab, 60 * _MB)
    assert r.status_code == 413, r.text
    assert r.json()["error"]["codigo"] == "ARCHIVO_DEMASIADO_GRANDE"
    # Descartar la primera libera el espacio.
    assert cuentas.cliente.post(f"/api/v1/cargas/previas/{primera.json()['id']}/descartar", headers=cab).status_code == 204
    assert _crear(cuentas, cab, 60 * _MB).status_code == 201


@pytest.mark.bd
def test_las_cargas_abandonadas_se_descartan_y_pierden_sus_partes(cuentas: Any) -> None:
    persona = cuentas.persona("beto.espacio@abasto.test")
    empresa = cuentas.empresa(persona, "Ferretería Abandono")
    cab = cuentas.cabeceras(persona, empresa)
    vieja = _crear(cuentas, cab, 10).json()["id"]
    assert cuentas.cliente.post(f"/api/v1/cargas/previas/{vieja}/partes/0", content=b"0123456789", headers=cab).status_code == 200
    horas = cargas_previas.HORAS_CARGA_ABANDONADA + 1
    # Sin disparadores: `app.marcar_actualizacion` volvería a poner `actualizado_en` en `now()`.
    cuentas.ejecutar("SET session_replication_role = replica")
    try:
        cuentas.ejecutar(
            f"UPDATE abasto.carga_previa SET actualizado_en = now() - interval '{horas} hours' WHERE id = %(c)s",  # noqa: S608
            c=vieja,
        )
    finally:
        cuentas.ejecutar("SET session_replication_role = origin")
    assert _crear(cuentas, cab, 10).status_code == 201  # crear otra limpia las abandonadas de la empresa
    assert cuentas.valor("SELECT estado FROM abasto.carga_previa WHERE id = %(c)s", c=vieja) == "descartada"
    assert cuentas.valor("SELECT count(*) FROM abasto.carga_parte WHERE carga_previa_id = %(c)s", c=vieja) == 0
