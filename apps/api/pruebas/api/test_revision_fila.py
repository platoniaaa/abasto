"""Control de concurrencia con la revisión de la fila (07 RF-API-006)."""

import asyncio
from typing import cast
from uuid import uuid4

import pytest
from sqlalchemy import Table
from utiles_planes import ClienteC6, EmpresaC6, EntornoC6, InvitacionPendiente, contar, crear_empresa_c6, filas_de

from abasto_api.bd.adaptador import sesion_de_empresa
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.modelos import Sucursal
from abasto_api.revision_fila import actualizar_con_revision

RUTA = "/api/v1/pruebas_c6/sucursales"


@pytest.mark.bd
@pytest.mark.criterio("RF-API-006.CA1")
def test_salida_editable_trae_revision_y_etag(cliente_c6: ClienteC6, cab: dict[str, str], empresa_de_cab: EmpresaC6) -> None:
    r = cliente_c6.patch(
        f"{RUTA}/{empresa_de_cab.sucursal_principal_id}", json={"nombre": "Casa Matriz"}, headers=cab | {"If-Match": '"1"'}
    )
    assert (r.status_code, r.json()["revision"], r.headers["ETag"]) == (200, 2, '"2"')


@pytest.mark.bd
@pytest.mark.criterio("RF-API-006.CA2")
@pytest.mark.parametrize("if_match", [None, 'W/"1"', "*"])
def test_sin_if_match_utilizable_428(
    cliente_c6: ClienteC6, cab: dict[str, str], empresa_de_cab: EmpresaC6, entorno_c6: EntornoC6, if_match: str | None
) -> None:
    r = cliente_c6.patch(
        f"{RUTA}/{empresa_de_cab.sucursal_principal_id}",
        json={"nombre": "Otra"},
        headers=cab | ({"If-Match": if_match} if if_match else {}),
    )
    assert (r.status_code, r.json()["error"]["codigo"]) == (428, "REVISION_REQUERIDA")
    assert (
        contar(entorno_c6.base, "SELECT revision FROM abasto.sucursal WHERE id = %s", empresa_de_cab.sucursal_principal_id) == 1
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-API-006.CA3")
def test_revision_vieja_412_sin_cambiar_nada(
    cliente_c6: ClienteC6, cab: dict[str, str], empresa_de_cab: EmpresaC6, entorno_c6: EntornoC6
) -> None:
    ruta = f"{RUTA}/{empresa_de_cab.sucursal_principal_id}"
    assert cliente_c6.patch(ruta, json={"nombre": "Primera"}, headers=cab | {"If-Match": '"1"'}).status_code == 200
    r = cliente_c6.patch(ruta, json={"nombre": "Segunda"}, headers=cab | {"If-Match": '"1"'})
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
        412,
        "REVISION_DESACTUALIZADA",
        {"revision_actual": 2},
    )
    assert filas_de(
        entorno_c6.base, "SELECT nombre, revision FROM abasto.sucursal WHERE id = %s", empresa_de_cab.sucursal_principal_id
    ) == [("Primera", 2)]


@pytest.mark.bd
@pytest.mark.criterio("RF-API-006.CA3")
async def test_dos_escrituras_con_la_misma_revision(entorno_c6: EntornoC6) -> None:
    empresa = crear_empresa_c6(entorno_c6.base)

    async def escribir(nombre: str, barrera: asyncio.Barrier) -> object:
        async with sesion_de_empresa(entorno_c6.motores.api, empresa.contexto()) as s:
            await barrera.wait()
            return await actualizar_con_revision(
                s, cast(Table, Sucursal.__table__), empresa.sucursal_principal_id, 1, {"nombre": nombre}
            )

    barrera = asyncio.Barrier(2)
    resultados = await asyncio.gather(escribir("A", barrera), escribir("B", barrera), return_exceptions=True)
    errores = [r for r in resultados if isinstance(r, ErrorAbasto)]
    assert len(errores) == 1 and (errores[0].codigo, errores[0].detalle) == (
        CodigoError.REVISION_DESACTUALIZADA,
        {"revision_actual": 2},
    )


@pytest.mark.bd
def test_revision_se_compara_antes_que_el_estado(
    cliente_c6: ClienteC6, cab: dict[str, str], invitacion_pendiente: InvitacionPendiente
) -> None:  # 412 antes de 409 (RF-API-007.CA1, Tarea 8)
    ruta = f"/api/v1/pruebas_c6/invitaciones/{invitacion_pendiente.id}/revocar"
    cliente_c6.post(ruta, headers=cab | {"Idempotency-Key": str(uuid4()), "If-Match": '"1"'})
    assert cliente_c6.post(ruta, headers=cab | {"Idempotency-Key": str(uuid4()), "If-Match": '"1"'}).status_code == 412
