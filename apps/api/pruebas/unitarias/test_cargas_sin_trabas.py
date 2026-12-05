"""Cargas que no traban la puesta en marcha (04-12-2026): problemas agrupados, orden de las planillas, ventas sin Cantidad,
letras mal guardadas, plantillas con * y el mensaje del libro demasiado grande. Datos sintéticos, sin base de datos."""

import io
import json
import zipfile
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from openpyxl import Workbook, load_workbook

from abasto_api.compras import lector, servicio, xls
from abasto_api.compras.planillas import CAMPOS, ErrorFila, normalizar, plantilla

HOY = date(2026, 12, 4)


def _xlsx(filas: list[list[Any]]) -> bytes:
    libro = Workbook()
    hoja = libro.active
    assert hoja is not None
    for fila in filas:
        hoja.append(fila)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


# --- Letras mal guardadas ------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("BODEGA DAÃ‘ADOS", "BODEGA DAÑADOS"),
        ("CÃ³digo producto", "Código producto"),
        ("NÂ° documento", "N° documento"),
        ("Ã\x81RIDOS", "ÁRIDOS"),  # 0x81 no existe en Windows-1252: quedó como su código
        ("CAÃ‘ERÃA", None),  # la vuelta no da un UTF-8 válido: no se toca
        ("Ã", None),
        ("BODEGA DAÑADOS", None),
        ("TORNILLO 3/8", None),
    ],
)
def test_reparar_texto_solo_cuando_la_vuelta_es_exacta(texto: str, esperado: str | None) -> None:
    assert lector.reparar_texto(texto) == esperado


def test_la_descripcion_con_letras_mal_guardadas_se_corrige_y_se_dice() -> None:
    contenido = "Código producto;Descripción;Costo unitario\nA1;CAÃ‘O DE COBRE;1000\nA2;CODO;500\n".encode()
    analisis = lector.analizar("productos", contenido, "productos.csv", hoy=HOY)
    assert [f["descripcion"] for _, f in analisis.lectura.filas] == ["CAÑO DE COBRE", "CODO"]
    assert analisis.limpieza.textos_reparados == 1
    assert any("«CAÃ‘O DE COBRE» → «CAÑO DE COBRE»" in frase for frase in analisis.resumen())


def test_las_claves_con_letras_mal_guardadas_no_se_tocan_y_se_avisa() -> None:
    """Una empresa que ya guardó «CAÃ‘O-1» dejaría de reconocerlo si aquí se arreglara: se deja igual y se dice."""
    contenido = "Código producto;Descripción;Costo unitario\nCAÃ‘O-1;CAÃ‘O;1000\nCAÃ‘O-1;CAÃ‘O;1000\nCODO;CODO;5\n".encode()
    analisis = lector.analizar("productos", contenido, "productos.csv", hoy=HOY)
    assert [f["codigo_producto"] for _, f in analisis.lectura.filas] == ["CAÃ‘O-1", "CAÃ‘O-1", "CODO"]
    assert analisis.limpieza.claves_mal_guardadas == 2 and analisis.limpieza.ejemplos_claves == ["CAÃ‘O-1"]
    assert (
        "Estos códigos parecen tener letras mal guardadas: «CAÃ‘O-1» (en total 2 celdas). No los cambié para no separarlos de "
        "los que ya tienes; si quieres corregirlos, arréglalos en tu sistema y vuelve a subir." in analisis.resumen()
    )


def test_un_codigo_guardado_mal_y_el_mismo_ya_arreglado_no_se_juntan() -> None:
    """Lo guardado («CAÃ‘O-1») y lo que llega arreglado («CAÑO-1») siguen siendo claves distintas: ninguno se reescribe."""
    contenido = "Código producto;Descripción;Costo unitario\nCAÑO-1;CAÑO;1000\nCAÃ‘O-1;CAÑO;1000\n".encode()
    analisis = lector.analizar("productos", contenido, "productos.csv", hoy=HOY)
    assert [f["codigo_producto"] for _, f in analisis.lectura.filas] == ["CAÑO-1", "CAÃ‘O-1"]
    assert analisis.limpieza.claves_mal_guardadas == 1
    assert analisis.lectura.errores == []


def test_las_sucursales_no_se_reescriben_al_leer() -> None:
    contenido = "Código producto;Sucursal;Stock\nA1;BODEGA DAÃ‘ADOS;3\nA2;CENTRAL;4\n".encode()
    analisis = lector.analizar("stock", contenido, "stock.csv", hoy=HOY)
    assert [f["sucursal"] for _, f in analisis.lectura.filas] == ["BODEGA DAÃ‘ADOS", "CENTRAL"]
    assert analisis.limpieza.textos_reparados == 0 and analisis.limpieza.claves_mal_guardadas == 0


ID_BODEGA, ID_CENTRAL, ID_MALA = UUID(int=1), UUID(int=2), UUID(int=9)
_SUCURSALES = {normalizar("BODEGA DAÑADOS"): ID_BODEGA, normalizar("Central"): ID_CENTRAL}


def test_la_sucursal_mal_guardada_calza_con_la_que_ya_existe() -> None:
    """Se compara sin mayúsculas ni espacios de más; se dice con qué texto se reconoció."""
    mapa = _SUCURSALES
    assert servicio.buscar_sucursal(mapa, "bodega  DAÃ‘ADOS ") == (ID_BODEGA, "bodega  DAÑADOS")
    assert servicio.buscar_sucursal(mapa, "BODEGA DAÑADOS") == (ID_BODEGA, None)
    assert servicio.buscar_sucursal(mapa, "CENTRAL") == (ID_CENTRAL, None)


def test_la_sucursal_mal_guardada_sin_par_muestra_las_dos_formas() -> None:
    mapa = _SUCURSALES
    assert servicio.buscar_sucursal(mapa, "TIENDA ÃÑEÚ") == (None, None)
    assert servicio.buscar_sucursal(mapa, "BODEGA ROTÃ‘A") == (None, "BODEGA ROTÑA")
    # Lo guardado con las letras mal puestas sigue calzando con el archivo que las trae igual.
    guardadas = {normalizar("BODEGA DAÃ‘ADOS"): ID_MALA}
    assert servicio.buscar_sucursal(guardadas, "BODEGA DAÃ‘ADOS") == (ID_MALA, None)


def test_el_problema_de_sucursal_muestra_las_dos_formas_y_se_agrupa() -> None:
    errores = [
        ErrorFila(n, "Sucursal", "No encontramos la sucursal BODEGA DAÃ‘ADOS (¿será BODEGA DAÑADOS?).") for n in range(2, 6)
    ]
    (grupo,) = lector.agrupar_errores(errores)
    assert grupo["tipo"] == "sucursal" and grupo["cantidad"] == 4 and grupo["distintos"] == 1
    assert "«BODEGA DAÃ‘ADOS (¿será BODEGA DAÑADOS?)»" in grupo["texto"]


def test_xlsx_con_encabezado_mal_guardado_se_reconoce() -> None:
    analisis = lector.analizar("stock", _xlsx([["CÃ³digo producto", "Stock"], ["A1", 3]]), "s.xlsx", hoy=HOY)
    assert not analisis.faltantes
    assert analisis.columnas[0].encabezado == "Código producto"
    assert analisis.columnas[0].campo == "codigo_producto"


# --- Ventas sin Cantidad -------------------------------------------------------------------------------------------------------

_VENTAS: list[list[Any]] = [
    ["Código producto", "Fecha", "Cantidad"],
    ["A1", "01-11-2026", 3],
    ["A2", "02-11-2026", None],
    ["A3", "03-11-2026", 5],
]


def test_ventas_sin_cantidad_por_omision_del_lector_son_error() -> None:
    """Los conectores y la carga directa siguen como antes: una venta sin Cantidad es error de su fila."""
    analisis = lector.analizar("ventas", _xlsx(_VENTAS), "v.xlsx", hoy=HOY)
    assert [(e.fila, e.mensaje) for e in analisis.lectura.errores] == [(3, "Falta Cantidad.")]


def test_ventas_sin_cantidad_omitidas() -> None:
    analisis = lector.analizar("ventas", _xlsx(_VENTAS), "v.xlsx", hoy=HOY, sin_cantidad="omitir")
    assert analisis.lectura.errores == []
    assert [f["codigo_producto"] for _, f in analisis.lectura.filas] == ["A1", "A3"]
    assert analisis.a_json()["sin_cantidad"] == {"filas": 1, "eleccion": "omitir"}
    assert "Omitimos 1 fila de ventas sin Cantidad (la fila 3): esas filas no se guardan." in analisis.resumen()


def test_ventas_sin_cantidad_en_cero() -> None:
    analisis = lector.analizar("ventas", _xlsx(_VENTAS), "v.xlsx", hoy=HOY, sin_cantidad="cero")
    assert analisis.lectura.errores == []
    assert [f["cantidad"] for _, f in analisis.lectura.filas] == [Decimal(3), Decimal(0), Decimal(5)]
    assert "Dejamos en cero 1 fila de ventas sin Cantidad (la fila 3)." in analisis.resumen()


def test_una_fila_omitida_no_arrastra_sus_otros_problemas() -> None:
    filas: list[list[Any]] = [["Código producto", "Fecha", "Cantidad"], ["A1", "no es fecha", None], ["A2", "02-11-2026", 1]]
    analisis = lector.analizar("ventas", _xlsx(filas), "v.xlsx", hoy=HOY, sin_cantidad="omitir")
    assert analisis.lectura.errores == []
    assert len(analisis.lectura.filas) == 1


def test_si_ninguna_venta_trae_cantidad_se_explica() -> None:
    filas: list[list[Any]] = [["Código producto", "Fecha", "Cantidad"], ["A1", "01-11-2026", None]]
    analisis = lector.analizar("ventas", _xlsx(filas), "v.xlsx", hoy=HOY, sin_cantidad="omitir")
    assert analisis.lectura.errores[0].mensaje.startswith("Ninguna fila trae Cantidad")


def test_el_stock_sin_stock_sigue_siendo_error() -> None:
    filas: list[list[Any]] = [["Código producto", "Stock"], ["A1", None]]
    analisis = lector.analizar("stock", _xlsx(filas), "s.xlsx", hoy=HOY, sin_cantidad="omitir")
    assert [e.mensaje for e in analisis.lectura.errores] == ["Falta Stock."]


# --- Problemas agrupados y orden de las planillas ------------------------------------------------------------------------------


def _sin_producto(fila: int, codigo: str) -> ErrorFila:
    return ErrorFila(fila, "Código producto", f"El producto {codigo} no existe. Súbelo primero en la planilla de productos.")


def test_miles_de_problemas_quedan_en_pocos_grupos() -> None:
    errores = [_sin_producto(n, f"P{n % 300}") for n in range(2, 5002)]
    errores += [ErrorFila(n, "Sucursal", "No encontramos la sucursal AUTOPARK.") for n in range(2, 1002)]
    errores += [ErrorFila(n, "Cantidad", "Falta Cantidad.") for n in (72, 80, 95)]
    errores.append(ErrorFila(9, "Cantidad", "Cantidad: «abc» no es un número."))
    grupos = lector.agrupar_errores(errores)
    assert [(g["tipo"], g["cantidad"], g["distintos"]) for g in grupos] == [
        ("producto", 5000, 300),
        ("sucursal", 1000, 1),
        ("falta", 3, 1),
        ("valor", 1, 1),
    ]
    producto, sucursal, falta, valor = grupos
    assert producto["filas"] == [2, 3, 4, 5, 6]
    assert producto["texto"].startswith("5.000 filas con 300 códigos que todavía no están en tus productos, por ejemplo «P2»")
    assert "«AUTOPARK»" in sucursal["texto"] and "Configuración › Sucursales" in sucursal["texto"]
    assert (falta["titulo"], falta["texto"]) == ("Falta Cantidad", "3 filas sin Cantidad (por ejemplo las filas 72, 80 y 95).")
    assert valor["texto"] == "1 fila (la fila 9). Por ejemplo: fila 9: «abc» no es un número."


def test_a_json_trae_los_grupos_de_todos_los_problemas_no_solo_los_primeros() -> None:
    filas: list[list[Any]] = [["Código producto", "Fecha", "Cantidad"]] + [[f"A{n}", "01-11-2026", None] for n in range(300)]
    datos = lector.analizar("ventas", _xlsx(filas), "v.xlsx", hoy=HOY).a_json()
    assert len(datos["errores"]) == lector.MAX_ERRORES_ANALISIS
    assert datos["grupos_errores"][0]["cantidad"] == 300


def test_sin_productos_el_aviso_pide_los_productos_y_no_la_planilla_que_se_sube() -> None:
    errores = [_sin_producto(n, f"P{n}") for n in range(2, 12)]
    aviso = lector.aviso_de_orden("stock", errores, 10, productos=0, proveedores=0)
    assert aviso is not None
    assert aviso["titulo"] == "Primero sube tus productos"
    assert aviso["pasos"] == [lector.PASOS_DEL_ORDEN["producto"]]
    texto = " ".join([aviso["texto"], *aviso["pasos"]])
    assert "Proveedores" not in texto and "Stock" not in texto and "Ventas" not in texto and "Sucursales" not in texto


def test_solo_sucursales_el_aviso_solo_habla_de_sucursales() -> None:
    errores = [ErrorFila(n, "Sucursal", "No encontramos la sucursal AUTOPARK.") for n in range(2, 12)]
    for productos in (0, 50):  # sin productos tampoco se pide subirlos: ningún código falló
        aviso = lector.aviso_de_orden("ventas", errores, 10, productos=productos, proveedores=0)
        assert aviso is not None
        assert aviso["titulo"] == "Casi todas las filas son de sucursales que Abasto no conoce"
        assert aviso["pasos"] == [lector.PASOS_DEL_ORDEN["sucursal"]]
        assert "productos" not in " ".join([aviso["texto"], *aviso["pasos"]]).lower()


def test_solo_productos_con_productos_ya_cargados_no_dice_primero() -> None:
    errores = [_sin_producto(n, f"P{n}") for n in range(2, 12)]
    aviso = lector.aviso_de_orden("ventas", errores, 10, productos=50, proveedores=0)
    assert aviso is not None
    assert aviso["titulo"] == "Casi todos los productos de este archivo no están en Abasto"
    assert "rimero" not in aviso["titulo"] + aviso["texto"]
    assert aviso["pasos"] == [lector.PASOS_DEL_ORDEN["producto"]]


def test_productos_y_sucursales_juntos_traen_los_dos_pasos_en_orden() -> None:
    errores = [_sin_producto(n, "P1") for n in range(2, 12)] + [
        ErrorFila(n, "Sucursal", "No encontramos la sucursal X.") for n in range(2, 12)
    ]
    aviso = lector.aviso_de_orden("stock", errores, 10, productos=50, proveedores=0)
    assert aviso is not None and aviso["filas"] == 10
    assert aviso["pasos"] == [lector.PASOS_DEL_ORDEN["sucursal"], lector.PASOS_DEL_ORDEN["producto"]]


def test_con_productos_el_aviso_sale_solo_si_falla_la_mitad_o_mas() -> None:
    pocos = [_sin_producto(2, "P1")]
    assert lector.aviso_de_orden("ventas", pocos, 10, productos=50, proveedores=3) is None
    muchos = [_sin_producto(n, "P1") for n in range(2, 8)] + [ErrorFila(9, "Sucursal", "No encontramos la sucursal X.")]
    aviso = lector.aviso_de_orden("ventas", muchos, 10, productos=50, proveedores=3)
    assert aviso is not None and aviso["filas"] == 6 and len(aviso["pasos"]) == 1  # la sucursal de una fila no cuenta
    assert lector.aviso_de_orden("ventas", [ErrorFila(2, "Cantidad", "Falta Cantidad.")], 1, productos=0, proveedores=0) is None


def test_los_proveedores_son_opcionales_y_solo_aparecen_en_productos() -> None:
    errores = [ErrorFila(2, "Proveedor", "El proveedor PR1 no existe. Sube primero la planilla de proveedores.")]
    aviso = lector.aviso_de_orden("productos", errores, 5, productos=0, proveedores=0)
    assert aviso is not None and aviso["titulo"] == "Todavía no tienes proveedores en Abasto"
    assert aviso["pasos"] == [lector.PASOS_DEL_ORDEN["proveedor"]] and "si vas a usarlos" in aviso["pasos"][0]
    assert "deja vacía la columna Proveedor" in aviso["texto"]
    con = lector.aviso_de_orden("productos", errores, 1, productos=0, proveedores=4)
    assert con is not None and con["titulo"] == "Casi todos los proveedores de este archivo no están en Abasto"
    assert lector.aviso_de_orden("proveedores", errores, 5, productos=0, proveedores=0) is None
    ventas = [_sin_producto(n, "P") for n in range(2, 6)]
    for tipo in ("ventas", "stock"):
        dicho = lector.aviso_de_orden(tipo, ventas, 4, productos=0, proveedores=0)
        assert dicho is not None and "roveedor" not in " ".join([dicho["titulo"], dicho["texto"], *dicho["pasos"]])


# --- Cota de los problemas agrupados ----------------------------------------------------------------------------------------


def test_miles_de_problemas_distintos_quedan_acotados() -> None:
    """20.000 filas con un texto distinto cada una: no pasan de `MAX_GRUPOS_ERRORES` grupos ni de unos pocos KB."""
    errores = [ErrorFila(n, f"Col{n}", f"Texto raro número {n} " + "x" * 300) for n in range(2, 20_002)]
    errores += [
        ErrorFila(n, "Temporada", f"No entiendo «cosa {n}». También vale Sí (solo en temporada) o No.") for n in range(5, 9005)
    ]
    errores += [_sin_producto(n, f"P{n}") for n in range(2, 5002)]
    grupos = lector.agrupar_errores(errores)
    assert len(grupos) <= lector.MAX_GRUPOS_ERRORES
    otros = grupos[-1]
    assert otros["titulo"] == "Otros problemas" and otros["tipo"] == "otro"
    assert otros["cantidad"] == 20_000 - (lector.MAX_GRUPOS_ERRORES - 1 - 2) and len(otros["filas"]) <= lector.MAX_EJEMPLOS_FILAS
    assert sum(g["cantidad"] for g in grupos) == len(errores)
    assert len(json.dumps(grupos, ensure_ascii=False)) < 40_000
    for g in grupos:
        assert len(g["filas"]) <= lector.MAX_EJEMPLOS_FILAS and len(g["texto"]) < 1_000 and len(g["titulo"]) < 300


def test_el_texto_de_temporada_se_agrupa_por_columna_no_por_mensaje() -> None:
    errores = [
        ErrorFila(n, "Temporada", f"No entiendo «cosa {n}». También vale Sí (solo en temporada) o No.") for n in range(2, 502)
    ]
    (grupo,) = lector.agrupar_errores(errores)
    assert (grupo["tipo"], grupo["columna"], grupo["cantidad"]) == ("valor", "Temporada", 500)
    assert grupo["titulo"] == "Temporada: valores que no pudimos leer"
    assert "No entiendo «cosa 2»" in grupo["texto"]


def test_los_ejemplos_largos_se_cortan() -> None:
    (grupo,) = lector.agrupar_errores([ErrorFila(3, "Temporada", "No entiendo «" + "z" * 5_000 + "».")])
    assert len(grupo["texto"]) < 400


def test_el_resultado_con_20000_filas_ilegibles_es_acotado() -> None:
    """De punta a punta: un archivo de 20.000 filas de ventas con fechas distintas e ilegibles."""
    filas: list[list[Any]] = [["Código producto", "Fecha", "Cantidad"]] + [[f"A{n}", f"fecha rara {n}", 1] for n in range(20_000)]
    contenido = "\n".join(";".join(str(c) for c in f) for f in filas).encode()
    datos = lector.analizar("ventas", contenido, "v.csv", hoy=HOY).a_json()
    assert datos["total_errores"] == 20_000
    assert len(datos["grupos_errores"]) <= lector.MAX_GRUPOS_ERRORES
    assert len(json.dumps(datos["grupos_errores"])) < 20_000
    assert len(datos["errores"]) == lector.MAX_ERRORES_ANALISIS


# --- Plantillas con * -----------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("tipo", ["proveedores", "productos", "ventas", "stock"])
def test_la_plantilla_marca_las_obligatorias_y_se_reconoce_con_o_sin_asterisco(tipo: str) -> None:
    libro = load_workbook(io.BytesIO(plantilla(tipo)))  # type: ignore[arg-type]
    encabezados = [c.value for c in next(libro.worksheets[0].iter_rows(max_row=1))]
    assert encabezados == [c.encabezado + (" *" if c.obligatorio else "") for c in CAMPOS[tipo]]  # type: ignore[index]
    sin_marca: list[Any] = [str(e).removesuffix(" *") for e in encabezados]
    for fila in (list(encabezados), sin_marca):
        analisis = lector.analizar(tipo, _xlsx([fila]), "p.xlsx", hoy=HOY)  # type: ignore[arg-type]
        assert analisis.faltantes == []
        assert all(c.origen == "plantilla" for c in analisis.columnas)


# --- Libro demasiado grande -----------------------------------------------------------------------------------------------------


def _bomba() -> bytes:
    bomba = io.BytesIO()
    with zipfile.ZipFile(bomba, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/worksheets/sheet1.xml", b"0" * (5 * 1024 * 1024))
    return bomba.getvalue()


def test_el_libro_demasiado_grande_sin_planilla_conocida_da_un_consejo_para_todas() -> None:
    with pytest.raises(lector.ArchivoInvalido) as error:
        lector.abrir(_bomba(), "v.xlsx")
    assert str(error.value) == xls.MENSAJE_LIBRO_GRANDE == xls.mensaje_libro_grande(None)
    assert ".csv" not in str(error.value)
    for tipo in ("ventas", "stock", "productos", "proveedores"):
        assert tipo in str(error.value) or tipo[:-1] in str(error.value)


@pytest.mark.parametrize(
    ("tipo", "debe", "no_debe"),
    [
        ("ventas", ["3 en 3 meses", "fechas que no se repitan", "pisa al anterior"], ["por sucursal"]),
        (
            "stock",
            ["un archivo por sucursal", "mismo producto en una misma sucursal", "reemplaza el stock"],
            ["3 en 3 meses", "Fecha"],
        ),
        ("productos", ["otras filas", "cada código de producto en un solo archivo"], ["3 en 3 meses", "Fecha", "sucursal"]),
        ("proveedores", ["otras filas", "cada código de proveedor en un solo archivo"], ["3 en 3 meses", "Fecha", "sucursal"]),
    ],
)
def test_el_libro_demasiado_grande_habla_de_la_planilla_que_se_sube(tipo: str, debe: list[str], no_debe: list[str]) -> None:
    for abrir in (
        lambda: lector.analizar(tipo, _bomba(), "p.xlsx"),  # type: ignore[arg-type]
        lambda: lector.abrir(_bomba(), "p.xlsx", None, tipo),
    ):
        with pytest.raises(lector.ArchivoInvalido) as error:
            abrir()
        assert error.value.codigo == "ARCHIVO_DEMASIADO_GRANDE"
        mensaje = " ".join(str(error.value).split())
        assert str(error.value) == xls.mensaje_libro_grande(tipo)
        for frase in debe:
            assert frase in mensaje
        for frase in no_debe:
            assert frase not in mensaje


def test_un_xls_demasiado_grande_tambien_nombra_su_planilla(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lector, "DESCOMPRIMIDO_MAX_BYTES", 10)
    with pytest.raises(lector.ArchivoInvalido) as error:
        lector.abrir(xls.FIRMA + b"0" * 100, "s.xls", None, "stock")
    assert str(error.value) == xls.mensaje_libro_grande("stock")


def test_la_hoja_con_demasiadas_filas_tambien_nombra_su_planilla(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lector, "MAX_FILAS_HOJA", 3)
    with pytest.raises(lector.ArchivoInvalido) as error:
        lector.abrir(_xlsx([["x"]] * 4), "v.xlsx", None, "ventas")
    assert str(error.value).startswith("La hoja tiene más de 3 filas. ") and "3 en 3 meses" in str(error.value)


@pytest.mark.parametrize("tipo", ["proveedores", "productos", "ventas", "stock"])
def test_las_cabeceras_de_ejemplo_y_de_plantilla_se_reconocen_con_o_sin_asterisco(tipo: str) -> None:
    """Las que baja la plantilla (con « *»), sin la marca, con ella pegada y las de los archivos de ejemplo de la web."""
    campos = CAMPOS[tipo]  # type: ignore[index]
    for marca in (" *", "*", ""):  # la plantilla, la marca pegada y sin marca
        fila = [c.encabezado + (marca if c.obligatorio else "") for c in campos]
        analisis = lector.analizar(tipo, _xlsx([fila]), "p.xlsx", hoy=HOY)  # type: ignore[arg-type]
        assert analisis.faltantes == [], fila
        assert [c.campo for c in analisis.columnas] == [c.nombre for c in campos], fila
    en_mayusculas = [c.encabezado.upper() + (" *" if c.obligatorio else "") for c in campos]
    assert lector.analizar(tipo, _xlsx([en_mayusculas]), "p.xlsx", hoy=HOY).faltantes == []  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("tipo", "fila"),
    [
        ("productos", ["Código producto", "Descripción", "Costo unitario", "Unidad", "Proveedor", "Múltiplo", "Crítico"]),
        ("ventas", ["Código producto", "Fecha", "Cantidad"]),
        ("stock", ["Código producto", "Stock", "Fecha"]),
    ],
)
def test_los_archivos_de_ejemplo_de_la_web_se_reconocen_con_o_sin_asterisco(tipo: str, fila: list[str]) -> None:
    for cabecera in (fila, [c + " *" for c in fila]):
        analisis = lector.analizar(tipo, _xlsx([cabecera]), "p.xlsx", hoy=HOY)  # type: ignore[arg-type]
        assert analisis.faltantes == []
        assert all(c.campo is not None for c in analisis.columnas)
