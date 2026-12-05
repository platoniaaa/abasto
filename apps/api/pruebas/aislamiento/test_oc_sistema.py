"""Las OC «para tu sistema» (bloque 5) leen solo la empresa y las sucursales del contexto, y nunca pierden ni duplican líneas.

A tiene una OC aprobada a su sucursal principal (#7, dos líneas), una enviada a una segunda sucursal (#8), un borrador (#9), una
importada desde su sistema (#10), una anulada (#11) y una cerrada hace mucho (#12, fuera del historial de Gratis). B no ve nada
de A; el Encargado de la sucursal principal solo ve la #7 y, si filtra por la otra sucursal, el lote viene vacío.
"""

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from utiles_planes import EntornoC6, agregar_membresia, agregar_sucursal, crear_empresa_c6
from utiles_puerta import fijar_contexto

from abasto_api.bd.adaptador import ContextoC7, sesion_de_empresa
from abasto_api.compras import formato_sistema
from abasto_api.errores import ErrorAbasto
from abasto_api.esquemas.tipos import ZONA_SANTIAGO

HOY = datetime.now(ZONA_SANTIAGO).date()
INICIO = HOY - timedelta(days=10)


def _orden(
    con: psycopg.Connection[Any],
    empresa_id: UUID,
    proveedor: UUID,
    productos: list[UUID],
    sucursal: UUID,
    numero: int,
    estado: str,
    origen: str = "abasto",
    cerrada_en: date | None = None,
) -> UUID:
    """Una OC con sus líneas. Aprobada y anulada no nacen así (`transicion_permitida`): nacen en borrador y pasan."""
    orden = uuid4()
    inicial = "borrador" if estado in ("aprobada", "anulada") else estado
    con.execute(
        "INSERT INTO abasto.orden_compra (id, empresa_id, numero, proveedor_id, sucursal_destino_id, estado, origen, "
        "aprobada_en, "
        "cerrada_en, monto_total_clp) VALUES (%s, %s, %s, %s, %s, %s, %s, now(), %s, 3000)",
        (orden, empresa_id, numero, proveedor, sucursal, inicial, origen, cerrada_en),
    )
    for producto in productos:
        con.execute(
            "INSERT INTO abasto.orden_compra_linea (empresa_id, orden_compra_id, producto_id, cantidad, costo_unitario_clp) "
            "VALUES (%s, %s, %s, 3, 1000)",
            (empresa_id, orden, producto),
        )
    if inicial != estado:
        con.execute("UPDATE abasto.orden_compra SET estado = %s WHERE id = %s", (estado, orden))
    return orden


async def _lote(entorno: EntornoC6, contexto: ContextoC7, **filtros: Any) -> list[formato_sistema.FilaSistema]:
    async with sesion_de_empresa(entorno.motores.api, contexto) as s:
        return await formato_sistema.filas_de_lote(
            s,
            filtros.get("desde", INICIO),
            filtros.get("hasta", HOY),
            filtros.get("sucursal_id"),
            filtros.get("proveedor_id"),
            filtros.get("historial_desde"),
        )


async def _una(entorno: EntornoC6, contexto: ContextoC7, orden_id: UUID) -> formato_sistema.OrdenSistema:
    async with sesion_de_empresa(entorno.motores.api, contexto) as s:
        return await formato_sistema.filas_de_orden(s, orden_id)


@pytest.mark.bd
async def test_oc_para_tu_sistema_solo_de_su_empresa_y_sucursales(entorno_c6: EntornoC6, monkeypatch: Any) -> None:
    a, b = crear_empresa_c6(entorno_c6.base), crear_empresa_c6(entorno_c6.base)
    norte = agregar_sucursal(entorno_c6.base, a)
    encargado = agregar_membresia(entorno_c6.base, a, rol="encargado_sucursal")  # solo la sucursal principal
    proveedor, uno, dos = uuid4(), uuid4(), uuid4()
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con, con.transaction():
        fijar_contexto(con, empresa_id=a.id)
        con.execute(
            "INSERT INTO abasto.proveedor (id, empresa_id, codigo, nombre, plazo_declarado_dias_corridos, rut) "
            "VALUES (%s, %s, 'PVA', 'Proveedor de A', 5, '76123451-K')",
            (proveedor, a.id),
        )
        for producto, codigo in ((uno, "000123"), (dos, "=1+1")):
            con.execute(
                "INSERT INTO abasto.producto (id, empresa_id, codigo, descripcion) VALUES (%s, %s, %s, 'Producto de A')",
                (producto, a.id, codigo),
            )
        # Dos vínculos del mismo producto con el proveedor (uno borrado): la línea sale una vez, con el código vigente.
        con.execute(
            "INSERT INTO abasto.producto_proveedor (empresa_id, producto_id, proveedor_id, codigo_proveedor) "
            "VALUES (%s, %s, %s, 'FD-9')",
            (a.id, uno, proveedor),
        )
        con.execute(
            "INSERT INTO abasto.producto_proveedor (empresa_id, producto_id, proveedor_id, es_principal, codigo_proveedor, "
            "eliminado_en) VALUES (%s, %s, %s, false, 'VIEJO', now())",
            (a.id, uno, proveedor),
        )
        siete = _orden(con, a.id, proveedor, [uno, dos], a.sucursal_principal_id, 7, "aprobada")
        ocho = _orden(con, a.id, proveedor, [uno], norte, 8, "enviada")
        nueve = _orden(con, a.id, proveedor, [uno], a.sucursal_principal_id, 9, "borrador")
        diez = _orden(con, a.id, proveedor, [uno], a.sucursal_principal_id, 10, "aprobada", origen="externa")
        once = _orden(con, a.id, proveedor, [uno], a.sucursal_principal_id, 11, "anulada")
        _orden(con, a.id, proveedor, [uno], a.sucursal_principal_id, 12, "cerrada", cerrada_en=date(2025, 1, 2))

    # La empresa ve las descargables del rango, sin las importadas ni las anuladas, y cada línea una vez.
    filas = await _lote(entorno_c6, a.contexto())
    assert [(f.numero_oc, f.producto_codigo) for f in filas] == [(7, "000123"), (7, "=1+1"), (8, "000123"), (12, "000123")]
    primera = filas[0]
    assert (primera.proveedor_rut, primera.codigo_proveedor, primera.avisos) == ("76123451-K", "FD-9", ())
    assert filas[1].avisos == (formato_sistema.AVISO_SIN_CODIGO_PROVEEDOR,)
    assert formato_sistema.AVISO_FORMULA in filas[1].avisos_de_planilla(apostrofo=True)
    assert formato_sistema.AVISO_FORMULA not in filas[1].avisos_de_planilla(apostrofo=False)
    assert (primera.cantidad, primera.precio_unitario_neto, primera.total_neto) == (Decimal(3), Decimal(1000), Decimal(3000))
    assert primera.fecha_oc == HOY

    # El historial visible del plan Gratis deja fuera la cerrada hace mucho; los filtros se respetan.
    assert {f.numero_oc for f in await _lote(entorno_c6, a.contexto(), historial_desde=HOY - timedelta(days=90))} == {7, 8}
    assert {f.numero_oc for f in await _lote(entorno_c6, a.contexto(), sucursal_id=norte)} == {8}
    assert await _lote(entorno_c6, a.contexto(), proveedor_id=uuid4()) == []
    # Un rango de un solo día es válido (aquí, uno sin OC); uno invertido es un error de validación, no un lote vacío.
    antes = INICIO - timedelta(days=1)
    assert await _lote(entorno_c6, a.contexto(), desde=antes, hasta=antes) == []
    assert {f.numero_oc for f in await _lote(entorno_c6, a.contexto(), desde=HOY)} == {7, 8, 12}
    with pytest.raises(ErrorAbasto) as invertido:
        await _lote(entorno_c6, a.contexto(), desde=HOY + timedelta(days=1))
    assert invertido.value.detalle == {"motivo": "rango_invertido"}

    # Una sola OC: la importada sí se puede bajar; borrador y anulada no.
    assert [f.producto_codigo for f in (await _una(entorno_c6, a.contexto(), siete)).filas] == ["000123", "=1+1"]
    assert len((await _una(entorno_c6, a.contexto(), diez)).filas) == 1
    for orden, texto in ((nueve, formato_sistema.TEXTO_NO_APROBADA), (once, formato_sistema.TEXTO_ANULADA)):
        with pytest.raises(ErrorAbasto) as error:
            await _una(entorno_c6, a.contexto(), orden)
        assert error.value.mensaje == texto

    # B no ve nada de A: el lote viene vacío y una OC de A por id es como si no existiera.
    assert await _lote(entorno_c6, b.contexto()) == []
    for orden in (siete, ocho, diez):
        with pytest.raises(ErrorAbasto) as error:
            await _una(entorno_c6, b.contexto(), orden)
        assert error.value.codigo.value == "NO_ENCONTRADO"

    # El Encargado de la sucursal principal ve solo lo suyo; filtrar por la otra sucursal da vacío.
    del_encargado = a.contexto(encargado, "encargado_sucursal", (a.sucursal_principal_id,))
    assert {f.numero_oc for f in await _lote(entorno_c6, del_encargado)} == {7, 12}
    assert await _lote(entorno_c6, del_encargado, sucursal_id=norte) == []
    with pytest.raises(ErrorAbasto) as error:
        await _una(entorno_c6, del_encargado, ocho)
    assert error.value.codigo.value == "NO_ENCONTRADO"

    # Más líneas que el tope: 422 con el texto del tope, nunca un archivo cortado.
    monkeypatch.setattr(formato_sistema, "TOPE_LINEAS", 3)
    with pytest.raises(ErrorAbasto) as error:
        await _lote(entorno_c6, a.contexto())
    assert error.value.mensaje == formato_sistema.TEXTO_DEMASIADAS
