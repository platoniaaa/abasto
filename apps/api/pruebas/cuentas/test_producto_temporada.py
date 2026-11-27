"""Marcar o desmarcar un producto como de temporada (`productos.es_estacional_declarado`) por HTTP: el motor pide
«Parece un producto de temporada: confírmalo» y esta es la ruta para hacerlo. Revisión de la fila, permiso
`productos.editar`, auditoría y aislamiento entre empresas."""

from typing import Any
from uuid import UUID

import pytest
from cuentas.test_ficha_proveedor import _empresa, _producto


def _ver(cuentas: Any, cab: dict[str, str], producto: UUID) -> Any:
    return cuentas.cliente.get(f"/api/v1/productos/{producto}", headers=cab)


def _patch(cuentas: Any, cab: dict[str, str], producto: UUID, revision: int, valor: Any) -> Any:
    return cuentas.cliente.patch(
        f"/api/v1/productos/{producto}", json={"es_estacional_declarado": valor}, headers={**cab, "If-Match": f'"{revision}"'}
    )


def _declarado(cuentas: Any, producto: UUID) -> bool:
    valor: bool = cuentas.valor("SELECT es_estacional_declarado FROM abasto.producto WHERE id = %(p)s", p=producto)
    return valor


@pytest.mark.bd
def test_marcar_y_desmarcar_temporada_con_revision_y_auditoria(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Temporada Demo", "temporada@abasto.test")
    producto = _producto(cuentas, empresa, "A1")
    r = _ver(cuentas, cab, producto)
    assert r.status_code == 200, r.text
    ficha = r.json()
    assert ficha["codigo"] == "A1" and ficha["es_estacional_declarado"] is False
    assert r.headers["ETag"] == f'"{ficha["revision"]}"'
    assert _patch(cuentas, cab, producto, ficha["revision"], "quizas").status_code == 422
    sin = cuentas.cliente.patch(f"/api/v1/productos/{producto}", json={"es_estacional_declarado": True}, headers=cab)
    assert sin.status_code == 428
    r = _patch(cuentas, cab, producto, ficha["revision"], True)
    assert r.status_code == 200, r.text
    nueva = r.json()
    assert nueva["es_estacional_declarado"] is True and nueva["revision"] == ficha["revision"] + 1
    assert _declarado(cuentas, producto) is True
    # Con la revisión vieja no se escribe nada.
    assert _patch(cuentas, cab, producto, ficha["revision"], False).status_code == 412
    assert _declarado(cuentas, producto) is True
    # Lo mismo de nuevo no toca la fila ni audita.
    assert _patch(cuentas, cab, producto, nueva["revision"], True).json()["revision"] == nueva["revision"]
    r = _patch(cuentas, cab, producto, nueva["revision"], False)
    assert r.status_code == 200 and r.json()["es_estacional_declarado"] is False
    filas = [a for a in cuentas.auditoria(empresa) if a.accion == "producto.temporada_cambiada"]
    campo = "es_estacional_declarado"
    assert [(f.antes[campo], f.despues[campo]) for f in filas] == [(False, True), (True, False)]


@pytest.mark.bd
def test_sin_permiso_de_editar_productos_no_cambia(cuentas: Any) -> None:
    empresa, _cab = _empresa(cuentas, "Temporada Permiso", "temporadapermiso@abasto.test")
    producto = _producto(cuentas, empresa, "A1")
    sucursal: UUID = cuentas.valor("SELECT id FROM abasto.sucursal WHERE empresa_id = %(e)s LIMIT 1", e=empresa)
    encargada = cuentas.persona("temporadaencargada@abasto.test")
    cuentas.miembro(empresa, encargada, "encargado_sucursal", [sucursal])
    cab = cuentas.cabeceras(encargada, empresa)
    assert _patch(cuentas, cab, producto, 1, True).status_code == 403
    assert _declarado(cuentas, producto) is False


@pytest.mark.bd
def test_otra_empresa_no_ve_ni_cambia_el_producto(cuentas: Any) -> None:
    empresa, _cab = _empresa(cuentas, "Temporada A", "temporadaa@abasto.test")
    producto = _producto(cuentas, empresa, "A1")
    _, otra = _empresa(cuentas, "Temporada B", "temporadab@abasto.test")
    assert _ver(cuentas, otra, producto).status_code == 404
    for revision in (1, 2, 3):
        assert _patch(cuentas, otra, producto, revision, True).status_code == 404
    assert _declarado(cuentas, producto) is False
    assert not [a for a in cuentas.auditoria(empresa) if a.accion == "producto.temporada_cambiada"]
