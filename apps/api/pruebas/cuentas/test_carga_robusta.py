"""La carga en dos pasos por HTTP sobre la base real: partes, mapeo, limpieza, duplicados, confirmación y aislamiento.

Usa el set sintético de `docs/datos_prueba/dificiles/`; ningún dato es de un cliente.
"""

from typing import Any
from uuid import UUID

import pytest

from abasto_api.compras import cargas_previas
from infra.rutas import RAIZ_REPO

CARPETA = RAIZ_REPO / "docs" / "datos_prueba" / "dificiles"
MAPEO_PRODUCTOS = {"0": "codigo_producto", "1": "descripcion", "3": "unidad"}


def _subir(cuentas: Any, cab: dict[str, str], tipo: str, nombre: str, contenido: bytes) -> str:
    r = cuentas.cliente.post(
        "/api/v1/cargas/previas", json={"tipo": tipo, "nombre_archivo": nombre, "tamano_bytes": len(contenido)}, headers=cab
    )
    assert r.status_code == 201, r.text
    creada = r.json()
    tope = creada["parte_max_bytes"]
    for numero in range(creada["partes"]):
        parte = contenido[numero * tope : (numero + 1) * tope]
        r = cuentas.cliente.post(f"/api/v1/cargas/previas/{creada['id']}/partes/{numero}", content=parte, headers=cab)
        assert r.status_code == 200, r.text
    assert r.json() == {"recibidas": creada["partes"], "partes": creada["partes"]}
    return str(creada["id"])


def _archivo(cuentas: Any, cab: dict[str, str], tipo: str, nombre: str) -> str:
    return _subir(cuentas, cab, tipo, nombre, (CARPETA / nombre).read_bytes())


def _paso(cuentas: Any, cab: dict[str, str], carga: str, paso: str, **opciones: Any) -> Any:
    r = cuentas.cliente.post(f"/api/v1/cargas/previas/{carga}/{paso}", json=opciones, headers=cab)
    assert r.status_code in (200, 202), r.text
    return r.json()


def _resumen(cuentas: Any, cab: dict[str, str]) -> dict[str, Any]:
    datos: dict[str, Any] = cuentas.cliente.get("/api/v1/cargas/resumen", headers=cab).json()
    return datos


def _empresa(cuentas: Any, correo: str, nombre: str) -> tuple[dict[str, str], UUID]:
    persona = cuentas.persona(correo)
    empresa = cuentas.empresa(persona, nombre)
    return cuentas.cabeceras(persona, empresa), empresa


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-044.CA6", "RF-DAT-044.CA7", "RF-DAT-046.CA4")
def test_mapeo_confirmado_y_recordado_y_nada_se_guarda_sin_confirmar(cuentas: Any) -> None:
    cab, _ = _empresa(cuentas, "mapeo@abasto.test", "Mapeo")
    carga = _archivo(cuentas, cab, "productos", "01_productos_titulo_y_totales.xlsx")

    primero = _paso(cuentas, cab, carga, "analizar")["analisis"]
    assert primero["faltantes"] == ["Código producto", "Descripción"]
    assert not primero["lista_para_confirmar"]
    unidad = next(c for c in primero["columnas"] if c["encabezado"] == "Unidad de venta")
    assert (unidad["origen"], unidad["propuesto"]) == ("similitud", "unidad")
    r = cuentas.cliente.post(f"/api/v1/cargas/previas/{carga}/confirmar", json={}, headers=cab)
    assert r.json()["resultado"]["aceptada"] is False

    revisado = _paso(cuentas, cab, carga, "analizar", mapeo=MAPEO_PRODUCTOS)["analisis"]
    assert revisado["lista_para_confirmar"], revisado["errores"]
    assert revisado["fila_encabezado"] == 5
    assert any("totales" in frase for frase in revisado["resumen"])
    assert any("1.234,5" in frase for frase in revisado["resumen"])
    assert revisado["vista_previa"][0]["valores"]["costo"] == "1234.5"
    assert _resumen(cuentas, cab)["productos"] == 0  # analizar no guarda

    confirmado = _paso(cuentas, cab, carga, "confirmar", mapeo=MAPEO_PRODUCTOS)
    assert confirmado["estado"] == "confirmada"
    assert confirmado["resultado"]["filas_guardadas"] == 4
    assert _resumen(cuentas, cab)["productos"] == 4
    assert cuentas.valor("SELECT count(*) FROM abasto.carga_parte WHERE carga_previa_id = %(c)s", c=carga) == 0
    codigos = {f[0] for f in cuentas.filas("SELECT codigo FROM abasto.producto WHERE descripcion LIKE 'T%%'")}
    assert {"000123", "000124"} <= codigos

    otra = _archivo(cuentas, cab, "productos", "01_productos_titulo_y_totales.xlsx")
    recordado = _paso(cuentas, cab, otra, "analizar")["analisis"]
    origenes = {c["encabezado"]: (c["campo"], c["origen"]) for c in recordado["columnas"]}
    assert origenes["Cód. Artículo"] == ("codigo_producto", "recordado")
    assert recordado["faltantes"] == []
    r = cuentas.cliente.post(f"/api/v1/cargas/previas/{otra}/descartar", headers=cab)
    assert r.status_code == 204
    assert cuentas.cliente.get(f"/api/v1/cargas/previas/{otra}", headers=cab).json()["estado"] == "descartada"


@pytest.mark.bd
@pytest.mark.criterio("RNF-PLAT-003.CA2")
def test_el_mapeo_recordado_y_las_cargas_son_de_cada_empresa(cuentas: Any) -> None:
    cab_a, empresa_a = _empresa(cuentas, "a-mapeo@abasto.test", "Empresa A")
    cab_b, empresa_b = _empresa(cuentas, "b-mapeo@abasto.test", "Empresa B")
    carga_a = _archivo(cuentas, cab_a, "productos", "01_productos_titulo_y_totales.xlsx")
    assert _paso(cuentas, cab_a, carga_a, "analizar", mapeo=MAPEO_PRODUCTOS)["estado"] == "lista"
    assert _paso(cuentas, cab_a, carga_a, "confirmar", mapeo=MAPEO_PRODUCTOS)["estado"] == "confirmada"
    assert cuentas.valor("SELECT count(*) FROM abasto.mapeo_columna WHERE empresa_id = %(e)s", e=empresa_a) == 3

    carga_b = _archivo(cuentas, cab_b, "productos", "01_productos_titulo_y_totales.xlsx")
    sin_recuerdo = _paso(cuentas, cab_b, carga_b, "analizar")["analisis"]
    assert sin_recuerdo["faltantes"] == ["Código producto", "Descripción"]
    assert all(c["origen"] != "recordado" for c in sin_recuerdo["columnas"])
    assert cuentas.valor("SELECT count(*) FROM abasto.mapeo_columna WHERE empresa_id = %(e)s", e=empresa_b) == 0

    for metodo, ruta in (
        ("get", f"/api/v1/cargas/previas/{carga_a}"),
        ("post", f"/api/v1/cargas/previas/{carga_a}/analizar"),
        ("post", f"/api/v1/cargas/previas/{carga_a}/confirmar"),
        ("post", f"/api/v1/cargas/previas/{carga_a}/descartar"),
        ("post", f"/api/v1/cargas/previas/{carga_a}/partes/0"),
    ):
        r = getattr(cuentas.cliente, metodo)(ruta, headers=cab_b, **({"content": b"x"} if ruta.endswith("/0") else {}))
        assert r.status_code == 404, (ruta, r.text)
        assert "Tornillo" not in r.text


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-032.CA1")
def test_limites_de_formato_y_tamano(cuentas: Any) -> None:
    cab, _ = _empresa(cuentas, "limites@abasto.test", "Límites")
    grande = cargas_previas.TAMANO_MAX_BYTES + 1
    r = cuentas.cliente.post(
        "/api/v1/cargas/previas", json={"tipo": "ventas", "nombre_archivo": "v.csv", "tamano_bytes": grande}, headers=cab
    )
    assert (r.status_code, r.json()["error"]["codigo"]) == (413, "ARCHIVO_DEMASIADO_GRANDE")
    assert r.json()["error"]["detalle"] == {"maximo_mb": 100}
    r = cuentas.cliente.post(
        "/api/v1/cargas/previas", json={"tipo": "ventas", "nombre_archivo": "v.ods", "tamano_bytes": 10}, headers=cab
    )
    assert r.json()["error"]["codigo"] == "FORMATO_NO_SOPORTADO"
    assert ".xlsx" in r.json()["error"]["mensaje"]
    carga = _subir(cuentas, cab, "ventas", "v.xlsx", b"no soy un excel")
    rechazada = _paso(cuentas, cab, carga, "analizar")
    assert rechazada["estado"] == "rechazada"
    assert "no se pudo abrir" in rechazada["mensaje_error"]
    r = cuentas.cliente.post(f"/api/v1/cargas/previas/{carga}/confirmar", json={}, headers=cab)
    assert r.json()["error"]["codigo"] == "TRANSICION_NO_PERMITIDA"


@pytest.mark.bd
def test_archivo_grande_por_partes_en_segundo_plano(cuentas: Any) -> None:
    cab, _ = _empresa(cuentas, "grande@abasto.test", "Grande")
    lineas = ["Código producto;Descripción;Costo unitario"]
    lineas += [
        f"{i:07d};Producto sintético número {i} con una descripción larga para pesar;{i % 900 + 100},5" for i in range(40000)
    ]
    contenido = ("\n".join(lineas)).encode("utf-8")
    assert cargas_previas.es_grande(len(contenido))
    carga = _subir(cuentas, cab, "productos", "grande.csv", contenido)
    assert cuentas.valor("SELECT partes_esperadas FROM abasto.carga_previa WHERE id = %(c)s", c=carga) >= 3
    r = cuentas.cliente.post(f"/api/v1/cargas/previas/{carga}/analizar", json={}, headers=cab)
    assert (r.status_code, r.json()) == (202, {"estado": "analizando"})
    # El cliente de pruebas corre la tarea de fondo antes de volver; en la web, se consulta hasta que termina.
    estado = cuentas.cliente.get(f"/api/v1/cargas/previas/{carga}", headers=cab).json()
    assert (estado["estado"], estado["progreso"]) == ("lista", 100)
    assert estado["analisis"]["filas_leidas"] == 40000
    assert estado["analisis"]["lista_para_confirmar"]
    r = cuentas.cliente.post(f"/api/v1/cargas/previas/{carga}/confirmar", json={}, headers=cab)
    assert r.status_code == 202
    assert cuentas.cliente.get(f"/api/v1/cargas/previas/{carga}", headers=cab).json()["estado"] == "confirmada"
    assert _resumen(cuentas, cab)["productos"] == 40000


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-053.CA1")
def test_duplicados_se_proponen_y_solo_se_fusionan_si_la_persona_confirma(cuentas: Any) -> None:
    cab, empresa = _empresa(cuentas, "duplicados@abasto.test", "Duplicados")
    carga = _archivo(cuentas, cab, "productos", "05_productos_casi_duplicados.xlsx")
    analisis = _paso(cuentas, cab, carga, "analizar")["analisis"]
    grupos = {d["clave"]: d for d in analisis["duplicados"]}
    assert set(grupos) == {"ab100", "4567"}
    sin_fusion = _paso(cuentas, cab, carga, "confirmar")["resultado"]
    assert not sin_fusion["aceptada"]  # AB100 y ab100 chocan: nada se guarda solo
    assert _resumen(cuentas, cab)["productos"] == 0
    fusiones = [{"variantes": d["variantes"], "destino": d["propuesto"]} for d in grupos.values()]
    con_fusion = _paso(cuentas, cab, carga, "confirmar", fusiones=fusiones)["resultado"]
    assert con_fusion["aceptada"], con_fusion["errores"]
    codigos = sorted(f[0] for f in cuentas.filas("SELECT codigo FROM abasto.producto WHERE empresa_id = %(e)s", e=empresa))
    assert codigos == ["004567", "AB-100", "CD-200"]


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-032.CA3")
def test_csv_de_stock_y_ventas_por_mes(cuentas: Any) -> None:
    cab, _ = _empresa(cuentas, "csv@abasto.test", "CSV")
    productos = _archivo(cuentas, cab, "productos", "01_productos_titulo_y_totales.xlsx")
    r = cuentas.cliente.post(f"/api/v1/cargas/previas/{productos}/confirmar", json={"mapeo": MAPEO_PRODUCTOS}, headers=cab)
    assert r.json()["error"]["mensaje"] == "Primero revisa el archivo."  # sin el resumen no se confirma
    _paso(cuentas, cab, productos, "analizar", mapeo=MAPEO_PRODUCTOS)
    _paso(cuentas, cab, productos, "confirmar", mapeo=MAPEO_PRODUCTOS)

    stock = _archivo(cuentas, cab, "stock", "04_stock_bom_coma.csv")
    analisis = _paso(cuentas, cab, stock, "analizar")["analisis"]
    assert analisis["faltantes"] == ["Stock"]
    assert analisis["limpieza"]["codificacion"] == "UTF-8 con BOM"
    assert _paso(cuentas, cab, stock, "confirmar", mapeo={"2": "stock"})["resultado"]["filas_guardadas"] == 4

    ventas = _archivo(cuentas, cab, "ventas", "03_ventas_mensuales_latin1.csv")
    analisis = _paso(cuentas, cab, ventas, "analizar", mapeo={"3": "cantidad"})["analisis"]
    assert analisis["granularidad"] == "mes"
    assert (analisis["meses_total"], analisis["aviso_meses"]) == (3, "sin_temporada")  # agosto a octubre (confianza T1)
    assert analisis["lista_para_confirmar"], analisis["errores"]
    assert _paso(cuentas, cab, ventas, "confirmar", mapeo={"3": "cantidad"})["estado"] == "confirmada"
    resumen = _resumen(cuentas, cab)
    assert resumen["ventas"] == 31 + 30 + 31 + 31 + 30
    assert (resumen["ventas_desde"], resumen["ventas_hasta"]) == ("2026-08-01", "2026-10-31")


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-040.CA6")
def test_proveedores_pide_su_permiso(cuentas: Any) -> None:
    admin = cuentas.persona("admin-prov@abasto.test")
    empresa = cuentas.empresa(admin, "Permisos carga")
    comprador = cuentas.persona("comprador-prov@abasto.test")
    cuentas.miembro(empresa, comprador, "comprador")
    cab = cuentas.cabeceras(comprador, empresa)
    r = cuentas.cliente.post(
        "/api/v1/cargas/previas", json={"tipo": "proveedores", "nombre_archivo": "p.csv", "tamano_bytes": 10}, headers=cab
    )
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "SIN_PERMISO")
    assert _subir(cuentas, cab, "productos", "p.csv", b"Producto;Glosa;Costo\nA1;Uno;10\n")
