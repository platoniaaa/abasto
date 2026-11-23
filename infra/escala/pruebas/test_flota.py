"""La flota sintética de la prueba de escala: la mezcla pedida, reproducible con semilla y sin datos de nadie."""

import polars as pl

from infra.escala.flota import armar_flota, azar_entero, resumen
from infra.escala.generar import pares, stock, tablas_de_maestros, ventas_de_sucursal


def test_la_mezcla_de_300_empresas() -> None:
    flota = armar_flota(300)
    tramos = resumen(flota)
    assert {t: v["empresas"] for t, v in tramos.items()} == {"pequena": 210, "mediana": 75, "grande": 15}
    for e in flota:
        assert 12 <= e.meses <= 24
        assert e.nombre.endswith("de Prueba SpA")
        n = len(e.sucursales)
        assert {"pequena": n == 1, "mediana": 3 <= n <= 5, "grande": n == 10}[e.tramo]
        base = {"pequena": 2_000, "mediana": 5_000, "grande": 15_000}[e.tramo]
        assert 0.9 * base <= e.productos <= 1.1 * base


def test_misma_semilla_misma_flota_otra_semilla_otra() -> None:
    assert armar_flota(300, 7) == armar_flota(300, 7)
    assert armar_flota(300, 7)[0].id != armar_flota(300, 8)[0].id


def test_azar_entero_fijo_y_en_rango() -> None:
    df = pl.DataFrame({"i": list(range(1000))}).select(x=azar_entero(pl.col("i"), 3, 5))
    valores = df["x"].to_list()
    assert valores[:3] == pl.DataFrame({"i": [0, 1, 2]}).select(x=azar_entero(pl.col("i"), 3, 5))["x"].to_list()
    assert all(0 < v < 2_147_483_647 for v in valores)
    assert len(set(valores)) > 990


def test_ventas_y_stock_reproducibles_sin_domingos() -> None:
    e = armar_flota(300)[0]
    maestros = tablas_de_maestros(e)
    todos = pares(e, maestros["producto"])
    primera = ventas_de_sucursal(e, todos)
    assert primera.equals(ventas_de_sucursal(e, pares(e, tablas_de_maestros(e)["producto"])))
    assert primera.height > 0
    assert primera["fecha"].dt.weekday().max() == 6  # de lunes a sábado
    assert primera.select((pl.col("cantidad") >= 1).all()).item()
    assert primera.select((pl.col("fecha") >= e.fecha_inicio).all()).item()
    fotos = stock(e, todos)
    assert fotos.height == todos.height == e.productos  # una sola sucursal: todo el catálogo
    assert fotos.select((pl.col("stock_fisico") >= 0).all()).item()


def test_la_huella_del_motor_cubre_todas_las_columnas_del_resultado() -> None:
    """La huella con que se compara el motor antes y después de un arreglo no deja columnas fuera (revisión de la escala)."""
    from abasto_api.modelos.compras import ResultadoMotor  # noqa: PLC0415
    from abasto_api.modelos.panel_y_red import ResultadoTraslado  # noqa: PLC0415
    from infra.escala.medir_motor import columnas_de_huella  # noqa: PLC0415

    resultado = set(columnas_de_huella(ResultadoMotor.__table__))
    esperadas = {"plazo_dias_corridos", "costo_unitario_clp", "fuente_plazo", "proximo_dia_pedido", "factor_compra",
                 "unidad_compra", "fill_rate_estimado", "quiebres_esperados_anio", "origen_politica", "distribucion",
                 "factor_seguridad", "sugerido", "explicacion_pasos"}  # fmt: skip
    assert esperadas <= resultado
    assert not resultado & {"id", "corrida_id", "empresa_id", "producto_id", "proveedor_id", "creado_en", "revision"}
    sin_meta = {c.name for c in ResultadoMotor.__table__.columns} - {"id", "empresa_id", "corrida_id", "creado_en",
                                                                      "actualizado_en", "revision"}  # fmt: skip
    assert sin_meta - resultado == {"producto_id", "sucursal_id", "proveedor_id"}  # estas van por su código
    assert {"tipo", "cantidad", "motivo", "explicacion"} <= set(columnas_de_huella(ResultadoTraslado.__table__))
