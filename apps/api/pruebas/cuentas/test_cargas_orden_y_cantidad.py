"""Cargas que no traban la puesta en marcha (04-12-2026), en la carga en dos pasos con base de datos. Datos sintéticos.

- El stock subido antes que los productos da un solo aviso con el orden de las planillas y los problemas agrupados.
- Las ventas sin Cantidad se omiten (lo propuesto) o quedan en cero, según lo que elige la persona, y queda guardado.
"""

import io
from typing import Any
from uuid import UUID

import pytest
from openpyxl import Workbook


def _xlsx(filas: list[list[Any]]) -> bytes:
    libro = Workbook()
    hoja = libro.active
    assert hoja is not None
    for fila in filas:
        hoja.append(fila)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _ok(r: Any, estado: int = 200) -> Any:
    assert r.status_code == estado, r.text
    return r.json() if r.content else None


def _empresa(cuentas: Any, correo: str, nombre: str, *, con_productos: bool) -> tuple[dict[str, str], UUID]:
    persona = cuentas.persona(correo)
    empresa = cuentas.empresa(persona, nombre, plan="pago")
    cab = cuentas.cabeceras(persona, empresa)
    if con_productos:
        productos = _xlsx([["SKU", "Glosa", "Costo"], *[[c, f"Producto {c}", 100] for c in ("A", "B", "C")]])
        assert _ok(cuentas.cliente.post("/api/v1/cargas/productos", content=productos, headers=cab))["aceptada"]
    return cab, empresa


def _previa(cuentas: Any, cab: dict[str, str], tipo: str, contenido: bytes, **opciones: Any) -> tuple[str, Any]:
    nueva = {"tipo": tipo, "nombre_archivo": f"{tipo}.xlsx", "tamano_bytes": len(contenido)}
    creada = _ok(cuentas.cliente.post("/api/v1/cargas/previas", json=nueva, headers=cab), 201)
    ruta = f"/api/v1/cargas/previas/{creada['id']}"
    _ok(cuentas.cliente.post(f"{ruta}/partes/0", content=contenido, headers=cab))
    return ruta, _ok(cuentas.cliente.post(f"{ruta}/analizar", json=opciones, headers=cab))["analisis"]


@pytest.mark.bd
def test_stock_antes_que_los_productos_da_el_orden_y_los_problemas_agrupados(cuentas: Any) -> None:
    cab, _ = _empresa(cuentas, "orden@abasto.test", "Orden", con_productos=False)
    filas: list[list[Any]] = [["Código producto", "Sucursal", "Stock"], *[[f"P{n % 40}", "AUTOPARK", n] for n in range(500)]]
    _, analisis = _previa(cuentas, cab, "stock", _xlsx(filas))
    assert not analisis["lista_para_confirmar"]
    aviso = analisis["aviso_orden"]
    assert aviso["titulo"] == "Primero sube tus productos y crea tus sucursales"
    assert [p.split(":")[0] for p in aviso["pasos"]] == ["Sucursales", "Productos"]  # ni Proveedores ni Stock
    grupos = {g["tipo"]: g for g in analisis["grupos_errores"]}
    assert (grupos["producto"]["cantidad"], grupos["producto"]["distintos"]) == (500, 40)
    assert (grupos["sucursal"]["cantidad"], grupos["sucursal"]["distintos"]) == (500, 1)
    assert analisis["total_errores"] == 1000


@pytest.mark.bd
def test_con_productos_un_codigo_desconocido_no_da_el_aviso_de_orden(cuentas: Any) -> None:
    cab, _ = _empresa(cuentas, "sin-orden@abasto.test", "Sin orden", con_productos=True)
    filas: list[list[Any]] = [["Código producto", "Stock"], ["A", 1], ["B", 2], ["C", 3], ["Z", 4]]
    _, analisis = _previa(cuentas, cab, "stock", _xlsx(filas))
    assert analisis["aviso_orden"] is None
    assert [(g["tipo"], g["cantidad"]) for g in analisis["grupos_errores"]] == [("producto", 1)]


_VENTAS: list[list[Any]] = [
    ["Código producto", "Fecha", "Cantidad"],
    ["A", "02-11-2026", 3],
    ["B", "03-11-2026", None],
    ["C", "04-11-2026", 5],
]


@pytest.mark.bd
@pytest.mark.parametrize(("eleccion", "guardadas"), [(None, [("A", 3), ("C", 5)]), ("cero", [("A", 3), ("B", 0), ("C", 5)])])
def test_ventas_sin_cantidad_segun_lo_que_elige_la_persona(cuentas: Any, eleccion: str | None, guardadas: Any) -> None:
    cab, empresa = _empresa(cuentas, f"cantidad-{eleccion}@abasto.test", f"Cantidad {eleccion}", con_productos=True)
    opciones = {"elige_reemplazo": True} | ({"sin_cantidad": eleccion} if eleccion else {})
    ruta, analisis = _previa(cuentas, cab, "ventas", _xlsx(_VENTAS), **opciones)
    assert analisis["lista_para_confirmar"], analisis["errores"]
    assert analisis["sin_cantidad"] == {"filas": 1, "eleccion": eleccion or "omitir"}
    r = _ok(cuentas.cliente.post(f"{ruta}/confirmar", json=opciones, headers=cab))
    assert r["confirmada"], r
    assert r["resultado"]["opciones"] == {"sin_cantidad": eleccion or "omitir"}
    filas = cuentas.filas(
        "SELECT p.codigo, v.cantidad FROM abasto.venta v JOIN abasto.producto p ON p.id = v.producto_id "
        "WHERE v.empresa_id = %(e)s ORDER BY 1",
        e=empresa,
    )
    assert [(f[0], int(f[1])) for f in filas] == guardadas
    guardado = cuentas.filas(
        "SELECT resultado -> 'opciones' ->> 'sin_cantidad' FROM abasto.carga_previa WHERE empresa_id = %(e)s", e=empresa
    )
    assert [f[0] for f in guardado] == [eleccion or "omitir"]


@pytest.mark.bd
def test_solo_sucursales_desconocidas_el_aviso_solo_habla_de_sucursales(cuentas: Any) -> None:
    cab, _ = _empresa(cuentas, "solo-suc@abasto.test", "Solo sucursales", con_productos=True)
    filas: list[list[Any]] = [["Código producto", "Sucursal", "Stock"], *[[c, "AUTOPARK", 1] for c in ("A", "B", "C")]]
    _, analisis = _previa(cuentas, cab, "stock", _xlsx(filas))
    aviso = analisis["aviso_orden"]
    assert aviso["titulo"] == "Casi todas las filas son de sucursales que Abasto no conoce"
    assert [p.split(":")[0] for p in aviso["pasos"]] == ["Sucursales"]


@pytest.mark.bd
def test_sucursal_mal_guardada_se_reconoce_por_la_que_ya_existe_y_se_dice(cuentas: Any) -> None:
    cab, empresa = _empresa(cuentas, "mojibake-suc@abasto.test", "Mojibake", con_productos=True)
    cuentas.sucursal(empresa, "dan", "BODEGA DAÑADOS")
    filas: list[list[Any]] = [["Código producto", "Sucursal", "Stock"], ["A", "bodega DAÃ‘ADOS", 3]]
    ruta, analisis = _previa(cuentas, cab, "stock", _xlsx(filas))
    assert analisis["lista_para_confirmar"], analisis["errores"]
    aviso = (
        "La sucursal «bodega DAÃ‘ADOS» del archivo parece tener letras mal guardadas: la reconocimos como «bodega DAÑADOS», "
        "que ya tienes."
    )
    assert aviso in analisis["resumen"]
    r = _ok(cuentas.cliente.post(f"{ruta}/confirmar", json={}, headers=cab))
    assert r["confirmada"] and aviso in r["resultado"]["resumen"], r


@pytest.mark.bd
def test_sucursal_mal_guardada_sin_par_muestra_las_dos_formas(cuentas: Any) -> None:
    cab, _ = _empresa(cuentas, "mojibake-sin@abasto.test", "Mojibake sin par", con_productos=True)
    filas: list[list[Any]] = [["Código producto", "Sucursal", "Stock"], ["A", "BODEGA DAÃ‘ADOS", 3]]
    _, analisis = _previa(cuentas, cab, "stock", _xlsx(filas))
    (grupo,) = [g for g in analisis["grupos_errores"] if g["tipo"] == "sucursal"]
    assert "«BODEGA DAÃ‘ADOS (¿será BODEGA DAÑADOS?)»" in grupo["texto"]


@pytest.mark.bd
def test_un_codigo_guardado_mal_no_se_junta_con_el_arreglado(cuentas: Any) -> None:
    """La empresa ya guardó «CAÃ‘O-1»: el archivo con el mismo código mal escrito lo actualiza y no crea otro producto."""
    cab, empresa = _empresa(cuentas, "mojibake-cod@abasto.test", "Mojibake códigos", con_productos=False)
    primera = _xlsx([["SKU", "Glosa", "Costo"], ["CAÃ‘O-1", "Caño", 100]])
    assert _ok(cuentas.cliente.post("/api/v1/cargas/productos", content=primera, headers=cab))["aceptada"]
    ruta, analisis = _previa(cuentas, cab, "productos", _xlsx([["SKU", "Glosa", "Costo"], ["CAÃ‘O-1", "CAÃ‘O GRANDE", 120]]))
    frase = "Estos códigos parecen tener letras mal guardadas: «CAÃ‘O-1». No los cambié"
    assert any(frase in f for f in analisis["resumen"]), analisis["resumen"]
    assert _ok(cuentas.cliente.post(f"{ruta}/confirmar", json={}, headers=cab))["confirmada"]
    filas = cuentas.filas("SELECT codigo, descripcion FROM abasto.producto WHERE empresa_id = %(e)s", e=empresa)
    assert [tuple(f) for f in filas] == [("CAÃ‘O-1", "CAÑO GRANDE")]
