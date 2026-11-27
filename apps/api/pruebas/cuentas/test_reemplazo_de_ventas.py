"""Subir ventas no borra en silencio las de otros productos (especificación del 26-11-2026, secciones 7.1 y 7.5, tarea T1).

Cubre todos los caminos que reescriben `abasto.venta`: Excel o CSV en dos pasos (con la web publicada hoy, que no sabe
elegir, y con la nueva), POST directo, receptor, carpeta o URL y los conectores API. Datos sintéticos.
"""

import asyncio
import io
import json
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from openpyxl import Workbook

from abasto_api.compras import cargas_previas, servicio
from abasto_api.compras.servicio import hoy as hoy_de_santiago
from abasto_api.conectores import webhook
from abasto_api.conectores.http import ClienteGrabado, Grabada

PARES = "Actualizar solo los productos de este archivo (las demás se conservan)"
ENCABEZADOS = ["Producto", "Local", "Fecha", "Unidades"]
D1, D2, D3, D4 = (date(2026, 9, n) for n in (1, 2, 3, 4))


def _xlsx(encabezados: list[str], filas: list[list[Any]]) -> bytes:
    libro = Workbook()
    hoja = libro.active
    hoja.append(encabezados)
    for fila in filas:
        hoja.append(fila)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _ventas(filas: list[tuple[str, date, int]], local: str = "") -> bytes:
    return _xlsx(ENCABEZADOS, [[codigo, local, fecha, cantidad] for codigo, fecha, cantidad in filas])


def _ok(r: Any, estado: int = 200) -> Any:
    assert r.status_code == estado, r.text
    return r.json() if r.content else None


def _directo(cuentas: Any, cab: dict[str, str], contenido: bytes, reemplazar: str | None = None, tipo: str = "ventas") -> Any:
    parametros = {} if reemplazar is None else {"reemplazar": reemplazar}
    return cuentas.cliente.post(f"/api/v1/cargas/{tipo}", content=contenido, params=parametros, headers=cab)


def _empresa(
    cuentas: Any, correo: str, nombre: str, codigos: tuple[str, ...] = ("A", "B"), plan: str = "pago"
) -> tuple[dict[str, str], UUID]:
    persona = cuentas.persona(correo)
    empresa = cuentas.empresa(persona, nombre, plan=plan)
    cab = cuentas.cabeceras(persona, empresa)
    productos = _xlsx(["SKU", "Glosa", "Costo"], [[c, f"Producto {c}", 100] for c in codigos])
    assert _ok(_directo(cuentas, cab, productos, tipo="productos"))["aceptada"]
    return cab, empresa


def _previa(cuentas: Any, cab: dict[str, str], contenido: bytes, tipo: str = "ventas", **opciones: Any) -> tuple[str, Any]:
    creada = _ok(
        cuentas.cliente.post(
            "/api/v1/cargas/previas",
            json={"tipo": tipo, "nombre_archivo": f"{tipo}.xlsx", "tamano_bytes": len(contenido)},
            headers=cab,
        ),
        201,
    )
    _ok(cuentas.cliente.post(f"/api/v1/cargas/previas/{creada['id']}/partes/0", content=contenido, headers=cab))
    analisis = _ok(cuentas.cliente.post(f"/api/v1/cargas/previas/{creada['id']}/analizar", json=opciones, headers=cab))
    return str(creada["id"]), analisis["analisis"]


def _confirmar(cuentas: Any, cab: dict[str, str], carga: str, **opciones: Any) -> Any:
    return _ok(cuentas.cliente.post(f"/api/v1/cargas/previas/{carga}/confirmar", json=opciones, headers=cab))


def _guardadas(cuentas: Any, empresa: UUID) -> list[tuple[str, str, date, int]]:
    """(sucursal, producto, fecha, cantidad) de todas las ventas de la empresa."""
    filas = cuentas.filas(
        "SELECT s.codigo, p.codigo, v.fecha, v.cantidad FROM abasto.venta v "
        "JOIN abasto.producto p ON p.id = v.producto_id JOIN abasto.sucursal s ON s.id = v.sucursal_id "
        "WHERE v.empresa_id = %(e)s ORDER BY 1, 2, 3, 4",
        e=empresa,
    )
    return [(f[0], f[1], f[2], int(f[3])) for f in filas]


def _de(cuentas: Any, empresa: UUID) -> list[tuple[str, date, int]]:
    return [(p, f, c) for _, p, f, c in _guardadas(cuentas, empresa)]


BASE = [("A", D1, 1), ("A", D2, 2), ("A", D3, 3), ("B", D1, 4), ("B", D2, 5), ("B", D3, 6)]
SOLO_A = [("A", D1, 10), ("A", D3, 30)]
CON_PERIODO = [("A", D1, 10), ("A", D3, 30)]
CON_PARES = [("A", D1, 10), ("A", D3, 30), ("B", D1, 4), ("B", D2, 5), ("B", D3, 6)]


def _con_base(cuentas: Any, correo: str, nombre: str) -> tuple[dict[str, str], UUID]:
    cab, empresa = _empresa(cuentas, correo, nombre)
    assert _ok(_directo(cuentas, cab, _ventas(BASE)))["aceptada"]
    return cab, empresa


@pytest.mark.bd
def test_un_archivo_de_un_producto_no_borra_a_los_demas_sin_eleccion(cuentas: Any) -> None:
    """El defecto publicado: la web de hoy confirma sin elegir nada y el archivo de A borraba las ventas de B."""
    cab, empresa = _con_base(cuentas, "defecto@abasto.test", "Defecto")
    carga, analisis = _previa(cuentas, cab, _ventas(SOLO_A))
    assert analisis["lista_para_confirmar"]  # la web publicada habilita su botón con esto
    r = _confirmar(cuentas, cab, carga)
    assert r["confirmada"] and r["estado"] == "confirmada", r
    assert [f for f in _de(cuentas, empresa) if f[0] == "B"] == BASE[3:]
    assert _de(cuentas, empresa) == CON_PARES
    assert PARES in r["resultado"]["resumen"]  # no es en silencio: la web publicada muestra el resumen


@pytest.mark.bd
def test_el_post_directo_sin_elegir_no_guarda_y_dice_que_se_perderia(cuentas: Any) -> None:
    cab, empresa = _con_base(cuentas, "directo@abasto.test", "Directo")
    r = _directo(cuentas, cab, _ventas(SOLO_A))
    assert (r.status_code, r.json()["error"]["codigo"]) == (409, "CONFIRMACION_REQUERIDA"), r.text
    error = r.json()["error"]
    local = cuentas.valor("SELECT nombre FROM abasto.sucursal WHERE empresa_id = %(e)s", e=empresa)
    texto = (
        f"Este archivo reemplaza las ventas de {local} del 01-09-2026 al 03-09-2026. "
        "Hay 3 filas de 1 productos que no vienen en él."
    )
    assert error["mensaje"] == texto
    (sucursal,) = error["detalle"]["reemplazo"]["sucursales"]
    assert (sucursal["filas"], sucursal["productos"], sucursal["desde"], sucursal["hasta"]) == (3, 1, str(D1), str(D3))
    assert _de(cuentas, empresa) == BASE
    assert _directo(cuentas, cab, _ventas(SOLO_A), "todo").status_code == 422
    assert _de(cuentas, empresa) == BASE


@pytest.mark.bd
@pytest.mark.parametrize(("modo", "queda"), [("periodo", CON_PERIODO), ("pares", CON_PARES)])
def test_cada_modo_deja_exactamente_lo_descrito_y_repetir_no_duplica(cuentas: Any, modo: str, queda: list[Any]) -> None:
    cab, empresa = _con_base(cuentas, f"{modo}@abasto.test", modo.title())
    for _ in range(2):
        assert _ok(_directo(cuentas, cab, _ventas(SOLO_A), modo))["filas_guardadas"] == 2
        assert _de(cuentas, empresa) == queda
    assert _ok(_directo(cuentas, cab, _ventas(BASE), modo))["aceptada"]
    assert _de(cuentas, empresa) == BASE
    # Sin productos que se pierdan no se pregunta: subir de nuevo el período lo reemplaza.
    assert _ok(_directo(cuentas, cab, _ventas(BASE)))["aceptada"]
    assert _de(cuentas, empresa) == BASE


@pytest.mark.bd
def test_pares_usa_el_rango_de_cada_producto(cuentas: Any) -> None:
    cab, empresa = _con_base(cuentas, "rango@abasto.test", "Rango")
    # A viene solo el día 2 y B solo el día 3: cada uno reemplaza únicamente sus propias fechas.
    assert _ok(_directo(cuentas, cab, _ventas([("A", D2, 20), ("B", D3, 60)]), "pares"))["aceptada"]
    assert _de(cuentas, empresa) == [("A", D1, 1), ("A", D2, 20), ("A", D3, 3), ("B", D1, 4), ("B", D2, 5), ("B", D3, 60)]


@pytest.mark.bd
@pytest.mark.parametrize(("modo", "queda"), [("periodo", CON_PERIODO), ("pares", CON_PARES)])
def test_la_web_nueva_no_confirma_sin_elegir(cuentas: Any, modo: str, queda: list[Any]) -> None:
    cab, empresa = _con_base(cuentas, f"nueva-{modo}@abasto.test", f"Nueva {modo}")
    local = cuentas.valor("SELECT nombre FROM abasto.sucursal WHERE empresa_id = %(e)s", e=empresa)
    carga, analisis = _previa(cuentas, cab, _ventas(SOLO_A), elige_reemplazo=True)
    reemplazo = analisis["reemplazo"]
    assert [s["texto"] for s in reemplazo["sucursales"]] == [
        f"Este archivo reemplaza las ventas de {local} del 01-09-2026 al 03-09-2026. "
        "Hay 3 filas de 1 productos que no vienen en él."
    ]
    assert [(o["valor"], o["texto"]) for o in reemplazo["opciones"]] == [
        ("periodo", "Reemplazar todo el período (esas 3 filas se borran)"),
        ("pares", PARES),
    ]
    r = _confirmar(cuentas, cab, carga, elige_reemplazo=True)
    assert (r["confirmada"], r["estado"]) == (False, "lista"), r
    estado = _ok(cuentas.cliente.get(f"/api/v1/cargas/previas/{carga}", headers=cab))
    assert estado["estado"] == "lista" and estado["analisis"]["reemplazo_pendiente"] is True
    assert _de(cuentas, empresa) == BASE
    r = _confirmar(cuentas, cab, carga, elige_reemplazo=True, reemplazar=modo)
    assert r["confirmada"] and r["resultado"]["filas_guardadas"] == 2, r
    assert PARES not in r["resultado"]["resumen"]
    assert _de(cuentas, empresa) == queda


@pytest.mark.bd
def test_si_lo_que_se_borraria_cambio_desde_la_vista_previa_se_pregunta_de_nuevo(cuentas: Any) -> None:
    cab, empresa = _con_base(cuentas, "cambio@abasto.test", "Cambio")
    carga, analisis = _previa(cuentas, cab, _ventas(SOLO_A), elige_reemplazo=True)
    assert analisis["reemplazo"]["filas"] == 3
    # Entre la vista previa y la confirmación llega otra venta de B: la persona aceptó borrar 3, no 4.
    assert _ok(_directo(cuentas, cab, _ventas([("B", D2, 7), ("B", D2, 8)]), "pares"))["aceptada"]
    antes = _de(cuentas, empresa)
    r = _confirmar(cuentas, cab, carga, elige_reemplazo=True, reemplazar="periodo")
    assert r["confirmada"] is False, r
    assert _de(cuentas, empresa) == antes
    estado = _ok(cuentas.cliente.get(f"/api/v1/cargas/previas/{carga}", headers=cab))
    assert estado["analisis"]["reemplazo"]["filas"] == 4
    assert _confirmar(cuentas, cab, carga, elige_reemplazo=True, reemplazar="periodo")["confirmada"]
    assert _de(cuentas, empresa) == CON_PERIODO


@pytest.mark.bd
def test_si_cambia_el_contenido_con_los_mismos_conteos_se_pregunta_de_nuevo(cuentas: Any) -> None:
    cab, empresa = _con_base(cuentas, "contenido@abasto.test", "Contenido")
    carga, analisis = _previa(cuentas, cab, _ventas(SOLO_A), elige_reemplazo=True)
    assert analisis["reemplazo"]["filas"] == 3
    assert _ok(_directo(cuentas, cab, _ventas([("B", D2, 77)]), "pares"))["aceptada"]  # siguen siendo 3 filas de B
    antes = _de(cuentas, empresa)
    r = _confirmar(cuentas, cab, carga, elige_reemplazo=True, reemplazar="periodo")
    assert r["confirmada"] is False, r
    assert _de(cuentas, empresa) == antes
    assert _confirmar(cuentas, cab, carga, elige_reemplazo=True, reemplazar="periodo")["confirmada"]
    assert _de(cuentas, empresa) == CON_PERIODO


@pytest.mark.bd
def test_una_falla_en_segundo_plano_no_se_confunde_con_la_pregunta(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    cab, empresa = _con_base(cuentas, "falla@abasto.test", "Falla")
    monkeypatch.setattr(cargas_previas, "UMBRAL_SEGUNDO_PLANO_BYTES", 0)
    contenido = _ventas(SOLO_A)
    nueva = {"tipo": "ventas", "nombre_archivo": "v.xlsx", "tamano_bytes": len(contenido)}
    creada = _ok(cuentas.cliente.post("/api/v1/cargas/previas", json=nueva, headers=cab), 201)
    ruta = f"/api/v1/cargas/previas/{creada['id']}"
    _ok(cuentas.cliente.post(f"{ruta}/partes/0", content=contenido, headers=cab))

    def paso(accion: str, **opciones: Any) -> Any:
        cuerpo = {"elige_reemplazo": True, **opciones}
        _ok(cuentas.cliente.post(f"{ruta}/{accion}", json=cuerpo, headers=cab), 202)
        return _ok(cuentas.cliente.get(ruta, headers=cab))

    paso("analizar")
    assert paso("confirmar")["analisis"]["reemplazo_pendiente"] is True

    async def fallar(*_: Any) -> None:
        raise RuntimeError("falla sintética")

    with monkeypatch.context() as parche:
        parche.setattr(cargas_previas, "_como_reemplazar", fallar)
        estado = paso("confirmar", reemplazar="periodo")
    assert estado["estado"] == "lista"
    assert estado["mensaje_error"] == "No pudimos terminar de revisar el archivo. Inténtalo de nuevo."
    assert "reemplazo_pendiente" not in estado["analisis"]
    assert _de(cuentas, empresa) == BASE
    estado = paso("confirmar", reemplazar="periodo")
    assert (estado["estado"], estado["mensaje_error"]) == ("confirmada", None)
    assert _de(cuentas, empresa) == CON_PERIODO


# --- Dos cargas a la vez ---------------------------------------------------------------------------------------------------


def _a_la_vez(
    monkeypatch: pytest.MonkeyPatch, primera: Callable[[], Any], segunda: Callable[[], Any], *, antes_de_borrar: bool
) -> tuple[Any, Any]:
    """Corre `segunda` mientras `primera` está detenida 1,5 s justo antes (o después) de borrar, sin haber confirmado."""
    original = servicio._borrar_ventas
    detenida = threading.Event()

    async def borrar(*args: Any) -> None:
        if detenida.is_set():
            await original(*args)
            return
        if not antes_de_borrar:
            await original(*args)
        detenida.set()
        await asyncio.sleep(1.5)
        if antes_de_borrar:
            await original(*args)

    monkeypatch.setattr(servicio, "_borrar_ventas", borrar)
    with ThreadPoolExecutor(2) as hilos:
        una = hilos.submit(primera)
        assert detenida.wait(30), "la primera carga no llegó a borrar"
        otra = hilos.submit(segunda)
        return una.result(60), otra.result(60)


@pytest.mark.bd
def test_dos_cargas_del_mismo_periodo_a_la_vez_no_duplican(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    cab, empresa = _con_base(cuentas, "doble@abasto.test", "Doble")

    def subir() -> Any:
        return _directo(cuentas, cab, _ventas(BASE))

    una, otra = _a_la_vez(monkeypatch, subir, subir, antes_de_borrar=False)
    assert _ok(una)["aceptada"] and _ok(otra)["aceptada"]
    assert _de(cuentas, empresa) == BASE


@pytest.mark.bd
@pytest.mark.parametrize("via", ["directo", "web_publicada", "web_nueva"])
def test_una_venta_que_llega_mientras_se_reemplaza_no_se_borra(cuentas: Any, monkeypatch: pytest.MonkeyPatch, via: str) -> None:
    cab, empresa = _empresa(cuentas, f"cruce-{via}@abasto.test", f"Cruce {via}")
    assert _ok(_directo(cuentas, cab, _ventas(BASE[:3])))["aceptada"]  # solo A: el período no pierde nada
    opciones: dict[str, Any] = {"elige_reemplazo": True} if via == "web_nueva" else {}
    carga = None if via == "directo" else _previa(cuentas, cab, _ventas(SOLO_A), **opciones)[0]

    def primera() -> Any:
        if carga is None:
            return _ok(_directo(cuentas, cab, _ventas(SOLO_A)))
        return _confirmar(cuentas, cab, carga, **opciones)

    def segunda() -> Any:
        return _ok(_directo(cuentas, cab, _ventas([("B", D2, 99)]), "pares"))

    una, otra = _a_la_vez(monkeypatch, primera, segunda, antes_de_borrar=True)
    assert una["filas_guardadas" if carga is None else "confirmada"] and otra["aceptada"], (una, otra)
    assert _de(cuentas, empresa) == [("A", D1, 10), ("A", D3, 30), ("B", D2, 99)]


@pytest.mark.bd
def test_los_meses_de_la_carga_respetan_el_modo(cuentas: Any) -> None:
    cab, _ = _empresa(cuentas, "meses@abasto.test", "Meses")
    # B tiene todo julio, agosto y septiembre; A solo viene en el archivo, del 1 de julio al 30 de septiembre.
    dias = [date(2026, 7, 1) + timedelta(days=n) for n in range(92)]
    assert _ok(_directo(cuentas, cab, _ventas([("B", d, 1) for d in dias])))["aceptada"]
    archivo = _ventas([("A", date(2026, 7, 1), 1), ("A", date(2026, 9, 30), 1)])
    carga, analisis = _previa(cuentas, cab, archivo, elige_reemplazo=True)
    por_modo = {o["valor"]: o["meses_total"] for o in analisis["reemplazo"]["opciones"]}
    assert por_modo == {"periodo": 0, "pares": 3}
    assert analisis["meses_total"] == 3  # sin elegir, lo que no borra nada
    nuevo = _ok(
        cuentas.cliente.post(
            f"/api/v1/cargas/previas/{carga}/analizar",
            json={"elige_reemplazo": True, "reemplazar": "periodo"},
            headers=cab,
        )
    )["analisis"]
    assert (nuevo["meses_total"], nuevo["aviso_meses"]) == (0, "muy_corto")


@pytest.mark.bd
@pytest.mark.parametrize("tipo", ["ventas", "stock"])
def test_aviso_de_archivo_sin_sucursal_con_varias_sucursales(cuentas: Any, tipo: str) -> None:
    cab, empresa = _empresa(cuentas, f"aviso-{tipo}@abasto.test", f"Aviso {tipo}")
    principal = cuentas.valor("SELECT nombre FROM abasto.sucursal WHERE empresa_id = %(e)s", e=empresa)
    columnas = ["Producto", "Fecha", "Unidades" if tipo == "ventas" else "Existencia"]
    sin = _xlsx(columnas, [["A", D1, 1]])
    assert _previa(cuentas, cab, sin, tipo)[1]["aviso_sucursal"] is None  # una sola sucursal
    cuentas.sucursal(empresa, "norte", "Sucursal Norte")
    assert _previa(cuentas, cab, sin, tipo)[1]["aviso_sucursal"] == (
        f"Este archivo no indica sucursal: se guardará en {principal}. Confirma antes de seguir."
    )
    con = _xlsx([*columnas, "Local"], [["A", D1, 1, "Sucursal Norte"]])
    assert _previa(cuentas, cab, con, tipo)[1]["aviso_sucursal"] is None


@pytest.mark.bd
def test_ni_el_encargado_carga_ni_se_cuenta_o_toca_otra_empresa(cuentas: Any) -> None:
    cab_a, empresa_a = _con_base(cuentas, "a-aisla@abasto.test", "Empresa A")
    cab_b, empresa_b = _con_base(cuentas, "b-aisla@abasto.test", "Empresa B")
    norte = cuentas.sucursal(empresa_a, "norte", "Sucursal Norte")
    assert _ok(_directo(cuentas, cab_a, _ventas([("B", D2, 9)], "norte")))["aceptada"]
    encargado = cuentas.persona("encargado-aisla@abasto.test")
    cuentas.miembro(empresa_a, encargado, "encargado_sucursal", [norte])
    cab_e = cuentas.cabeceras(encargado, empresa_a)
    antes_a, antes_b = _guardadas(cuentas, empresa_a), _guardadas(cuentas, empresa_b)
    for modo in (None, "periodo", "pares"):
        assert _directo(cuentas, cab_e, _ventas(SOLO_A), modo).status_code == 403
    nueva = {"tipo": "ventas", "nombre_archivo": "v.xlsx", "tamano_bytes": 10}
    assert cuentas.cliente.post("/api/v1/cargas/previas", json=nueva, headers=cab_e).status_code == 403
    assert _guardadas(cuentas, empresa_a) == antes_a

    carga, analisis = _previa(cuentas, cab_a, _ventas(SOLO_A), elige_reemplazo=True)
    assert analisis["reemplazo"]["filas"] == 3  # ni las de B (otra empresa) ni la de la sucursal que no viene
    assert _confirmar(cuentas, cab_a, carga, elige_reemplazo=True, reemplazar="periodo")["confirmada"]
    assert _guardadas(cuentas, empresa_b) == antes_b
    assert [f for f in _guardadas(cuentas, empresa_a) if f[0] == "norte"] == [("norte", "B", D2, 9)]


# --- Receptor y carpeta o URL: solo lo que llega -------------------------------------------------------------------------


def _receptor(cuentas: Any, cab: dict[str, str]) -> tuple[str, str]:
    creado = _ok(cuentas.cliente.post("/api/v1/conectores", json={"tipo": "webhook"}, headers=cab), 201)
    return creado["secreto_firma"], creado["conector"]["receptor"]["ruta"].removesuffix("/{tipo}")


def _enviar(cuentas: Any, receptor: tuple[str, str], filas: list[tuple[str, date, Any]]) -> Any:
    secreto, ruta = receptor
    cuerpo = json.dumps({"filas": [{"codigo_producto": c, "fecha": f.isoformat(), "cantidad": n} for c, f, n in filas]}).encode()
    cabeceras = {"Content-Type": "application/json", webhook.CABECERA_FIRMA: webhook.firmar(secreto, cuerpo)}
    return _ok(cuentas.cliente.post(f"{ruta}/ventas", content=cuerpo, headers=cabeceras))


@pytest.mark.bd
def test_dos_envios_del_mismo_periodo_con_productos_distintos_se_conservan(cuentas: Any) -> None:
    cab, empresa = _empresa(cuentas, "lotes@abasto.test", "Lotes")
    receptor = _receptor(cuentas, cab)
    assert _enviar(cuentas, receptor, BASE[:3])["resultado"] == "exitosa"
    assert _enviar(cuentas, receptor, BASE[3:])["resultado"] == "exitosa"
    assert _de(cuentas, empresa) == BASE
    _enviar(cuentas, receptor, SOLO_A)
    assert _de(cuentas, empresa) == CON_PARES


@pytest.mark.bd
def test_en_el_receptor_el_producto_con_una_fila_omitida_no_cambia(cuentas: Any) -> None:
    cab, empresa = _empresa(cuentas, "protegido@abasto.test", "Protegido")
    receptor = _receptor(cuentas, cab)
    _enviar(cuentas, receptor, BASE)
    r = _enviar(cuentas, receptor, [("A", D1, 10), ("A", D3, "muchas"), ("B", D2, 50)])
    assert r["resultado"] == "parcial", r
    (ventas,) = r["detalle"]["tipos"]
    assert (ventas["guardadas"], ventas["omitidas"]) == (1, 2)
    assert _de(cuentas, empresa) == [("A", D1, 1), ("A", D2, 2), ("A", D3, 3), ("B", D1, 4), ("B", D2, 50), ("B", D3, 6)]


@pytest.mark.bd
def test_un_archivo_por_url_solo_reemplaza_lo_que_trae(cuentas: Any) -> None:
    cab, empresa = _con_base(cuentas, "url@abasto.test", "Por URL")
    http = ClienteGrabado.desde_archivos("archivo.json")
    cuentas.app.state.http_conectores = http
    csv = f"Producto;Fecha;Unidades\nA;{D1:%d-%m-%Y};10\nA;{D3:%d-%m-%Y};30\n"
    http.grabadas.append(Grabada("GET", "/exportaciones/ventas.csv", {}, 200, csv))
    fuentes = [{"tipo": "ventas", "url": "https://exportaciones.cliente.test/exportaciones/ventas.csv"}]
    conector = _ok(
        cuentas.cliente.post("/api/v1/conectores", json={"tipo": "archivo", "configuracion": {"fuentes": fuentes}}, headers=cab),
        201,
    )["conector"]
    r = _ok(cuentas.cliente.post(f"/api/v1/conectores/{conector['id']}/sincronizar", headers=cab))
    assert r["resultado"] == "exitosa", r
    assert _de(cuentas, empresa) == CON_PARES


# --- Conectores API: el período pedido completo ---------------------------------------------------------------------------


def _documento(dia: date, lineas: list[tuple[int, int]], total: int | None = None, oficina: int = 1) -> dict[str, Any]:
    emision = int(datetime(dia.year, dia.month, dia.day, tzinfo=UTC).timestamp())
    detalle: dict[str, Any] = {"items": [{"quantity": n, "variant": {"id": v}} for v, n in lineas]}
    if total is not None:
        detalle["count"] = total
    return {
        "id": emision + oficina - 1,
        "number": 1,
        "emissionDate": emision,
        "office": {"id": oficina},
        "document_type": {"isCreditNote": 0},
        "details": detalle,
    }


class _Bsale:
    """Bsale simulado con una sucursal, dos productos activos (101 = TOR-001, 102 = MAR-010) y los documentos que se pidan."""

    def __init__(self, cuentas: Any, correo: str, nombre: str) -> None:
        self.cuentas = cuentas
        self.http = ClienteGrabado.desde_archivos("bsale.json")
        cuentas.app.state.http_conectores = self.http
        self.cab, self.empresa = _empresa(cuentas, correo, nombre, ("TOR-001", "MAR-010", "INA-001"))
        principal = cuentas.valor("SELECT codigo FROM abasto.sucursal WHERE empresa_id = %(e)s", e=self.empresa)
        creado = _ok(
            cuentas.cliente.post(
                "/api/v1/conectores",
                json={
                    "tipo": "bsale",
                    "credenciales": {"access_token": "token-sintetico-bsale-0002"},
                    "configuracion": {"tipos_dato": ["ventas"]},
                },
                headers=self.cab,
            ),
            201,
        )
        self.id = creado["conector"]["id"]
        actual = _ok(cuentas.cliente.get(f"/api/v1/conectores/{self.id}", headers=self.cab))
        _ok(
            cuentas.cliente.patch(
                f"/api/v1/conectores/{self.id}",
                json={"mapeo_sucursales": {"1": principal}, "activo": True},
                headers={**self.cab, "If-Match": f'"{actual["revision"]}"'},
            )
        )

    def sincronizar(self, *documentos: dict[str, Any]) -> Any:
        grabada = next(g for g in self.http.grabadas if g.ruta == "/v1/documents.json")
        grabada.cuerpo = {"count": len(documentos), "items": list(documentos)}
        return _ok(self.cuentas.cliente.post(f"/api/v1/conectores/{self.id}/sincronizar", headers=self.cab))

    def mapear(self, mapeo: dict[str, str]) -> str:
        """Cambia el mapeo de oficinas y devuelve el código de la sucursal principal."""
        actual = _ok(self.cuentas.cliente.get(f"/api/v1/conectores/{self.id}", headers=self.cab))
        _ok(
            self.cuentas.cliente.patch(
                f"/api/v1/conectores/{self.id}",
                json={"mapeo_sucursales": mapeo},
                headers={**self.cab, "If-Match": f'"{actual["revision"]}"'},
            )
        )
        return str(self.cuentas.valor("SELECT codigo FROM abasto.sucursal WHERE empresa_id = %(e)s", e=self.empresa))

    def ventas(self) -> list[tuple[str, date, int]]:
        return _de(self.cuentas, self.empresa)


@pytest.mark.bd
def test_api_la_primera_sincronizacion_solo_reemplaza_lo_que_llega(cuentas: Any) -> None:
    """Sin avance de ventas no se borra el período pedido: lo subido a mano de productos que el sistema no envía se queda."""
    bsale = _Bsale(cuentas, "primera-api@abasto.test", "Primera API")
    hoy = hoy_de_santiago()
    antes, ayer = hoy - timedelta(days=10), hoy - timedelta(days=1)
    a_mano = _ventas([("INA-001", antes, 4), ("INA-001", ayer, 6), ("TOR-001", antes, 8), ("TOR-001", ayer, 9)])
    assert _ok(_directo(cuentas, bsale.cab, a_mano))["aceptada"]
    r = bsale.sincronizar(_documento(ayer, [(101, 1)]), _documento(hoy, [(101, 2), (102, 3)]))
    assert r["resultado"] == "exitosa", r
    quedan = [("INA-001", antes, 4), ("INA-001", ayer, 6)]
    assert bsale.ventas() == [*quedan, ("MAR-010", hoy, 3), ("TOR-001", antes, 8), ("TOR-001", ayer, 1), ("TOR-001", hoy, 2)]
    # Con avance previo se reemplaza el período pedido (desde ayer): lo anterior a él no se toca.
    r = bsale.sincronizar(_documento(hoy, [(101, 2)]))
    assert r["resultado"] == "exitosa", r
    assert bsale.ventas() == [("INA-001", antes, 4), ("TOR-001", antes, 8), ("TOR-001", hoy, 2)]


@pytest.mark.bd
@pytest.mark.parametrize("caso", ["parcial", "sin_guardar_nada"])
def test_api_tras_una_primera_sincronizacion_incompleta_no_se_borra_lo_subido_a_mano(cuentas: Any, caso: str) -> None:
    """Lo que se vuelve a pedir por filas omitidas, o tras una primera vez sin nada guardado, reemplaza solo lo que llega."""
    bsale = _Bsale(cuentas, f"incompleta-{caso}@abasto.test", caso)
    hoy = hoy_de_santiago()
    a_mano = [("INA-001", hoy - timedelta(days=40), 4), ("INA-001", hoy - timedelta(days=10), 6)]
    a_mano += [("MAR-010", hoy - timedelta(days=30), 5)]
    assert _ok(_directo(cuentas, bsale.cab, _ventas(a_mano)))["aceptada"]
    antigua = hoy - timedelta(days=60)
    if caso == "parcial":  # una venta antigua de una oficina sin mapear: el cursor queda en esa fecha
        documentos = [_documento(hoy, [(101, 2)]), _documento(antigua, [(101, 1)], oficina=2)]
        assert bsale.sincronizar(*documentos)["resultado"] == "parcial"
        esperado, resultado = [*a_mano, ("TOR-001", hoy, 2)], "parcial"
    else:
        documentos = [_documento(hoy, [(101, 2)]), _documento(antigua, [(101, 1)])]
        principal = bsale.mapear({})
        r = bsale.sincronizar(*documentos)
        assert r["detalle"]["tipos"][0]["guardadas"] == 0, r
        bsale.mapear({"1": principal})
        esperado, resultado = [*a_mano, ("TOR-001", antigua, 1), ("TOR-001", hoy, 2)], "exitosa"
    for _ in range(2 if caso == "parcial" else 1):
        r = bsale.sincronizar(*documentos)
        assert r["resultado"] == resultado, r
        assert bsale.ventas() == sorted(esperado)


@pytest.mark.bd
def test_api_con_una_omision_que_persiste_solo_reemplaza_lo_que_llega(cuentas: Any) -> None:
    bsale = _Bsale(cuentas, "persiste@abasto.test", "Persiste")
    hoy = hoy_de_santiago()
    ayer = hoy - timedelta(days=1)
    bsale.sincronizar(_documento(hoy, [(101, 1)]))
    documentos = [_documento(hoy, [(101, 2)]), _documento(ayer, [(101, 1)], oficina=2)]
    assert bsale.sincronizar(*documentos)["resultado"] == "parcial"
    assert _ok(_directo(cuentas, bsale.cab, _ventas([("INA-001", ayer, 6)])))["aceptada"]
    for _ in range(2):
        assert bsale.sincronizar(*documentos)["resultado"] == "parcial"
        assert bsale.ventas() == [("INA-001", ayer, 6), ("TOR-001", hoy, 2)]
    # Sin omisiones, la que completa todavía reemplaza solo lo que llega; la siguiente, otra vez el período pedido.
    assert bsale.sincronizar(documentos[0])["resultado"] == "exitosa"
    assert bsale.ventas() == [("INA-001", ayer, 6), ("TOR-001", hoy, 2)]
    assert bsale.sincronizar(documentos[0])["resultado"] == "exitosa"
    assert bsale.ventas() == [("TOR-001", hoy, 2)]


@pytest.mark.bd
@pytest.mark.parametrize("anulado", [0, 1], ids=["primer_dia", "ultimo_dia"])
def test_api_una_anulacion_en_un_borde_del_rango_pedido_no_sobrevive(cuentas: Any, anulado: int) -> None:
    bsale = _Bsale(cuentas, f"borde{anulado}@abasto.test", f"Borde {anulado}")
    hoy = hoy_de_santiago()
    dias = [hoy - timedelta(days=1), hoy]  # el rango de la segunda sincronización: desde ayer hasta hoy
    bsale.sincronizar(*(_documento(d, [(101, 1)]) for d in dias), *(_documento(d, [(102, 2)]) for d in dias))
    assert len(bsale.ventas()) == 4
    queda = dias[1 - anulado]
    r = bsale.sincronizar(_documento(queda, [(101, 1)]))
    assert r["resultado"] == "exitosa", r
    assert bsale.ventas() == [("TOR-001", queda, 1)]


@pytest.mark.bd
def test_api_el_par_con_una_fila_omitida_no_cambia_y_el_reintento_lo_completa(cuentas: Any) -> None:
    bsale = _Bsale(cuentas, "omitida-api@abasto.test", "Omitida API")
    hoy = hoy_de_santiago()
    ayer = hoy - timedelta(days=1)
    bsale.sincronizar(_documento(ayer, [(101, 1), (102, 2)]))
    antes = [("MAR-010", ayer, 2), ("TOR-001", ayer, 1)]
    assert bsale.ventas() == antes
    malo = _documento(hoy + timedelta(days=1), [(102, 9)])
    for _ in range(2):
        r = bsale.sincronizar(_documento(ayer, [(101, 5), (102, 7)]), malo)
        assert r["resultado"] == "parcial", r
        assert bsale.ventas() == [("MAR-010", ayer, 2), ("TOR-001", ayer, 5)]
    r = bsale.sincronizar(_documento(ayer, [(101, 5), (102, 7)]), _documento(hoy, [(102, 9)]))
    assert r["resultado"] == "exitosa", r
    assert bsale.ventas() == [("MAR-010", ayer, 7), ("MAR-010", hoy, 9), ("TOR-001", ayer, 5)]


@pytest.mark.bd
def test_bsale_una_variante_inactiva_no_pierde_sus_ventas_guardadas(cuentas: Any) -> None:
    bsale = _Bsale(cuentas, "inactiva@abasto.test", "Inactiva")
    hoy = hoy_de_santiago()
    inactiva = {"id": 104, "code": "INA-001", "state": 1}
    grabada = next(g for g in bsale.http.grabadas if g.consulta == {"state": "1"})
    grabada.cuerpo = {"count": 1, "items": [inactiva]}
    for _ in range(2):
        r = bsale.sincronizar(_documento(hoy, [(101, 1), (104, 4)]))
        assert r["resultado"] == "exitosa", r
        assert bsale.ventas() == [("INA-001", hoy, 4), ("TOR-001", hoy, 1)]


@pytest.mark.bd
@pytest.mark.parametrize("caso", ["variante_desconocida", "lineas_sin_traer"])
def test_bsale_con_una_linea_sin_resolver_reemplaza_solo_lo_que_llega(cuentas: Any, caso: str) -> None:
    bsale = _Bsale(cuentas, f"{caso}@abasto.test", caso)
    hoy = hoy_de_santiago()
    bsale.sincronizar(_documento(hoy, [(101, 1), (102, 2)]))
    if caso == "variante_desconocida":
        documento = _documento(hoy, [(101, 5), (999, 3)])
    else:
        documento = _documento(hoy, [(101, 5)], total=2)
    r = bsale.sincronizar(documento)
    assert r["resultado"] == "parcial", r
    (ventas,) = r["detalle"]["tipos"]
    assert (ventas["guardadas"], ventas["omitidas"]) == (1, 1)
    assert bsale.ventas() == [("MAR-010", hoy, 2), ("TOR-001", hoy, 5)]


@pytest.mark.bd
def test_un_codigo_que_empieza_con_total_no_se_toma_como_fila_de_totales(cuentas: Any) -> None:
    cab, empresa = _empresa(cuentas, "total@abasto.test", "Total")
    receptor = _receptor(cuentas, cab)
    secreto, ruta = receptor
    producto = {"codigo_producto": "TOTAL-5W30", "descripcion": "Aceite sintético", "costo": 10}
    cuerpo = json.dumps({"filas": [producto]}).encode()
    cabeceras = {"Content-Type": "application/json", webhook.CABECERA_FIRMA: webhook.firmar(secreto, cuerpo)}
    assert _ok(cuentas.cliente.post(f"{ruta}/productos", content=cuerpo, headers=cabeceras))["resultado"] == "exitosa"
    r = _enviar(cuentas, receptor, [("TOTAL-5W30", D1, 2)])
    assert r["detalle"]["tipos"][0]["guardadas"] == 1, r
    assert _de(cuentas, empresa) == [("TOTAL-5W30", D1, 2)]
