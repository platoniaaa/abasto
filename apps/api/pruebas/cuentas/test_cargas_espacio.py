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


@pytest.mark.bd
def test_cada_parte_pesa_lo_que_le_toca_del_tamano_declarado(cuentas: Any) -> None:
    """Revisión #12: el tope suma lo declarado, así que una carga de 10 bytes no puede guardar partes de 1 MB."""
    persona = cuentas.persona("caro.espacio@abasto.test")
    empresa = cuentas.empresa(persona, "Ferretería Partes")
    cab = cuentas.cabeceras(persona, empresa)
    carga = _crear(cuentas, cab, 10).json()["id"]
    ruta = f"/api/v1/cargas/previas/{carga}/partes/0"
    for contenido in (b"x" * 1_000_000, b"x" * 11, b"x" * 9):
        r = cuentas.cliente.post(ruta, content=contenido, headers=cab)
        assert (r.status_code, r.json()["error"]["codigo"]) == (422, "VALIDACION"), r.text
    assert cuentas.cliente.post(ruta, content=b"x" * 10, headers=cab).status_code == 200
    grande = _crear(cuentas, cab, cargas_previas.PARTE_MAX_BYTES + 5).json()["id"]
    ruta = f"/api/v1/cargas/previas/{grande}/partes"
    assert cuentas.cliente.post(f"{ruta}/0", content=b"x" * 5, headers=cab).status_code == 422
    assert cuentas.cliente.post(f"{ruta}/1", content=b"x" * cargas_previas.PARTE_MAX_BYTES, headers=cab).status_code == 422
    assert cuentas.cliente.post(f"{ruta}/1", content=b"x" * 5, headers=cab).status_code == 200


@pytest.mark.bd
def test_un_archivo_que_no_se_puede_leer_no_sigue_ocupando_espacio(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """Revisión #13: un archivo rechazado (grande, roto) dejaba sus partes contando en el tope y el reintento daba 413."""
    monkeypatch.setattr(cargas_previas, "PENDIENTE_MAX_MB", 1)
    persona = cuentas.persona("dani.espacio@abasto.test")
    empresa = cuentas.empresa(persona, "Ferretería Rechazo")
    cab = cuentas.cabeceras(persona, empresa)
    contenido = b"no soy un excel" * 40_000  # 600 KB: dos no caben en 1 MB
    r = cuentas.cliente.post(
        "/api/v1/cargas/previas", json={"tipo": "ventas", "nombre_archivo": "v.xlsx", "tamano_bytes": len(contenido)}, headers=cab
    )
    carga = r.json()["id"]
    assert cuentas.cliente.post(f"/api/v1/cargas/previas/{carga}/partes/0", content=contenido, headers=cab).status_code == 200
    rechazada = cuentas.cliente.post(f"/api/v1/cargas/previas/{carga}/analizar", json={}, headers=cab).json()
    assert rechazada["estado"] == "rechazada"
    assert cuentas.valor("SELECT count(*) FROM abasto.carga_parte WHERE carga_previa_id = %(c)s", c=carga) == 0
    assert _crear(cuentas, cab, len(contenido)).status_code == 201
    # Una subida a medias sí ocupa espacio, y se libera sola a las 2 horas.
    r = _crear(cuentas, cab, len(contenido))
    assert r.status_code == 413
    assert "Datos" not in r.json()["error"]["mensaje"]
