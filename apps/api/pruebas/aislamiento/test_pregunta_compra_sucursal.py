"""Las preguntas del compañero siguen a la sucursal de su orden: el Encargado solo ve y toca las de las suyas."""

from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from utiles_planes import EntornoC6, agregar_membresia, agregar_sucursal, crear_empresa_c6
from utiles_puerta import fijar_contexto

from abasto_api.bd.adaptador import sesion_de_empresa


def _orden_y_pregunta(
    con: psycopg.Connection[Any], empresa: UUID, proveedor: UUID, sucursal: UUID, numero: int, usuario: UUID
) -> UUID:
    orden = uuid4()
    con.execute(
        "INSERT INTO abasto.orden_compra (id, empresa_id, numero, proveedor_id, sucursal_destino_id, estado, origen, "
        "monto_total_clp) VALUES (%s, %s, %s, %s, %s, 'borrador', 'abasto', 3000)",
        (orden, empresa, numero, proveedor, sucursal),
    )
    con.execute(
        "INSERT INTO abasto.pregunta_compra (empresa_id, orden_compra_id, usuario_id, dia, monto_clp, productos, canal) "
        "VALUES (%s, %s, %s, current_date, 3000, 1, 'app')",
        (empresa, orden, usuario),
    )
    return orden


@pytest.mark.bd
@pytest.mark.criterio("RF-ABA-151.CA1")
async def test_el_encargado_solo_ve_y_toca_las_preguntas_de_sus_sucursales(entorno_c6: EntornoC6) -> None:
    a = crear_empresa_c6(entorno_c6.base)
    norte = agregar_sucursal(entorno_c6.base, a)
    encargado = agregar_membresia(entorno_c6.base, a, rol="encargado_sucursal")
    proveedor = uuid4()
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con, con.transaction():
        fijar_contexto(con, empresa_id=a.id)
        con.execute(
            "INSERT INTO abasto.proveedor (id, empresa_id, codigo, nombre, plazo_declarado_dias_corridos) "
            "VALUES (%s, %s, 'PVA', 'Proveedor de A', 5)",
            (proveedor, a.id),
        )
        propia = _orden_y_pregunta(con, a.id, proveedor, a.sucursal_principal_id, 1, encargado)
        ajena = _orden_y_pregunta(con, a.id, proveedor, norte, 2, encargado)

    del_encargado = a.contexto(encargado, "encargado_sucursal", (a.sucursal_principal_id,))
    async with sesion_de_empresa(entorno_c6.motores.api, del_encargado) as s:
        vistas = {f[0] for f in (await s.execute(text("SELECT orden_compra_id FROM abasto.pregunta_compra"))).all()}
    assert vistas == {propia}

    async with sesion_de_empresa(entorno_c6.motores.api, a.contexto()) as s:
        todas = {f[0] for f in (await s.execute(text("SELECT orden_compra_id FROM abasto.pregunta_compra"))).all()}
    assert todas == {propia, ajena}

    # No puede responder (ni crear) una pregunta de una sucursal que no es suya.
    async with sesion_de_empresa(entorno_c6.motores.api, del_encargado) as s:
        tocadas = await s.execute(
            text("UPDATE abasto.pregunta_compra SET respuesta = 'dale', respondida_en = now() WHERE orden_compra_id = :o"),
            {"o": ajena},
        )
        assert tocadas.rowcount == 0  # type: ignore[attr-defined]
    with pytest.raises(DBAPIError):
        async with sesion_de_empresa(entorno_c6.motores.api, del_encargado) as s:
            await s.execute(
                text(
                    "INSERT INTO abasto.pregunta_compra (orden_compra_id, usuario_id, dia, monto_clp, productos, canal) "
                    "VALUES (:o, :u, current_date - 1, 1, 1, 'app')"
                ),
                {"o": ajena, "u": encargado},
            )
