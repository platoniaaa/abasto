"""La vista de Ventas (especificación del 26-11-2026, secciones 4, 5.2 y 6, tarea T6): `GET /ventas` y `GET /ventas/producto`.

Datos sintéticos. El día de hoy se fija en cada prueba: el 23-11-2026 es lunes. Sin feriados, noviembre tiene como días
hábiles de lunes a viernes; octubre tiene feriado el lunes 12 y septiembre el viernes 18.
"""

import asyncio
import json
from collections.abc import Callable
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import pytest
from sqlalchemy import event
from sqlalchemy.engine import Engine

from abasto_api import planes
from abasto_api.bd import adaptador
from abasto_api.claves import ClavesPlataforma
from abasto_api.compras import frescura as modulo_frescura
from abasto_api.compras import motor_entrada, servicio
from abasto_api.compras.lector import _partes_del_mes
from abasto_api.esquemas.tipos import ZONA_SANTIAGO

RUTA = "/api/v1/ventas"
DETALLE = "/api/v1/ventas/producto"
HOY = date(2026, 11, 23)
MESES = ("2026-09", "2026-10", "2026-11")
FUERA_DEL_PLAN = "Ese período está fuera de los 3 meses que muestra tu plan. Tus datos siguen guardados."
RECORTADO = "Totales desde el 01-09-2026. Tu plan muestra los últimos 3 meses."


def _ok(r: Any, estado: int = 200) -> Any:
    assert r.status_code == estado, r.text
    return r.json()


def _dias(desde: date, hasta: date) -> list[date]:
    return [desde + timedelta(days=i) for i in range((hasta - desde).days + 1)]


class _Mundo:
    """Una empresa con su sucursal principal (`Centro`) y los productos pedidos."""

    def __init__(
        self,
        cuentas: Any,
        monkeypatch: pytest.MonkeyPatch,
        nombre: str,
        codigos: tuple[str, ...] = ("A", "B"),
        plan: str = "pago",
    ) -> None:
        self.cuentas = cuentas
        self.admin = cuentas.persona(f"{nombre}@abasto.test")
        self.empresa = cuentas.empresa(self.admin, nombre.title(), plan=plan)
        self.cab = cuentas.cabeceras(self.admin, self.empresa)
        self.centro = cuentas.sucursal_principal(self.empresa)
        cuentas.ejecutar("UPDATE abasto.sucursal SET nombre = 'Centro' WHERE id = %(i)s", i=self.centro)
        self.productos = {c: self.producto_nuevo(c) for c in codigos}
        monkeypatch.setattr(servicio, "hoy", lambda: HOY)
        monkeypatch.setattr(planes, "inicio_del_mes", lambda ahora=None: datetime(2026, 11, 1, tzinfo=ZONA_SANTIAGO))

    def producto_nuevo(self, codigo: str, unidad: str = "unidad") -> UUID:
        producto = uuid4()
        self.cuentas.ejecutar(
            "INSERT INTO abasto.producto (id, empresa_id, codigo, descripcion, unidad_base) "
            "VALUES (%(i)s, %(e)s, %(c)s, %(d)s, %(u)s)",
            i=producto,
            e=self.empresa,
            c=codigo,
            d=f"Producto {codigo}",
            u=unidad,
        )
        return producto

    def cambiar(self, codigo: str, **campos: Any) -> None:
        for campo, valor in campos.items():
            sql = f"UPDATE abasto.producto SET {campo} = %(v)s WHERE id = %(p)s"  # noqa: S608 -- nombres de la prueba
            self.cuentas.ejecutar(sql, v=valor, p=self.productos[codigo])

    def sucursal(self, codigo: str, nombre: str) -> UUID:
        return UUID(str(self.cuentas.sucursal(self.empresa, codigo, nombre)))

    def venta(
        self,
        codigo: str,
        fecha: date,
        cantidad: Any = 1,
        sucursal: UUID | None = None,
        granularidad: str = "dia",
        cargada: str = "2026-11-23 09:00-03",
    ) -> None:
        self.cuentas.ejecutar(
            "INSERT INTO abasto.venta (empresa_id, sucursal_id, producto_id, fecha, cantidad, granularidad, creado_en) "
            "VALUES (%(e)s, %(s)s, %(p)s, %(f)s, %(q)s, %(g)s, %(c)s)",
            e=self.empresa,
            s=sucursal or self.centro,
            p=self.productos[codigo],
            f=fecha,
            q=cantidad,
            g=granularidad,
            c=cargada,
        )

    def cada_dia(self, codigo: str, desde: date, hasta: date, cantidad: Any = 1, sucursal: UUID | None = None) -> None:
        for dia in _dias(desde, hasta):
            self.venta(codigo, dia, cantidad, sucursal)

    def por_mes(self, codigo: str, mes: date, total: str, sucursal: UUID | None = None) -> None:
        """Una venta mensual con el reparto antiguo: todos los días iguales, redondeados a 4 decimales."""
        dias = _dias(mes, (mes + timedelta(days=31)).replace(day=1) - timedelta(days=1))
        parte = (Decimal(total) / len(dias)).quantize(Decimal("0.0001"))
        for dia in dias:
            self.venta(codigo, dia, parte, sucursal, "mes")

    def ver(self, cab: dict[str, str] | None = None, **parametros: Any) -> Any:
        return _ok(self.cuentas.cliente.get(RUTA, params=parametros, headers=cab or self.cab))

    def detalle(self, codigo: str, cab: dict[str, str] | None = None, **parametros: Any) -> Any:
        parametros = {"producto_id": str(self.productos[codigo]), **parametros}
        return _ok(self.cuentas.cliente.get(DETALLE, params=parametros, headers=cab or self.cab))

    def error(self, ruta: str = RUTA, cab: dict[str, str] | None = None, **parametros: Any) -> tuple[int, str, list[str]]:
        r = self.cuentas.cliente.get(ruta, params=parametros, headers=cab or self.cab)
        error = r.json().get("error", {})
        return r.status_code, error.get("codigo"), [c["campo"] for c in error.get("campos") or []]


def _filas(respuesta: Any) -> dict[str, Any]:
    return {f["codigo"]: f for f in respuesta["datos"]}


def _celdas(fila: Any) -> dict[str, tuple[Any, Any, bool]]:
    return {c["mes"]: (c["netas"], c["devoluciones"], c["incompleto"]) for c in fila["meses"]}


def _resumen(respuesta: Any) -> dict[tuple[str, str, str | None], tuple[Any, Any]]:
    return {(r["mes"], r["sucursal"], r["unidad"]): (r["netas"], r["devoluciones"]) for r in respuesta["resumen"]}


def _totales(respuesta: Any) -> dict[str, tuple[Any, Any]]:
    return {t["unidad"]: (t["netas"], t["devoluciones"]) for t in respuesta["totales"]}


# --- Sumas -----------------------------------------------------------------------------------------------------------------


@pytest.mark.bd
def test_netas_y_devoluciones_por_producto_mes_y_unidad(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "sumas", ("A", "B", "M", "SIN"))
    norte = mundo.sucursal("norte", "Norte")
    mundo.cambiar("M", unidad_base="metro")
    mundo.venta("A", date(2026, 9, 1), 10)
    mundo.venta("A", date(2026, 9, 1), "-2.5")
    mundo.venta("A", date(2026, 9, 30), 4, norte)
    mundo.venta("A", date(2026, 11, 20), "-1", norte)
    mundo.venta("B", date(2026, 10, 5), 3)
    mundo.venta("M", date(2026, 10, 5), "0.1111")
    mundo.venta("M", date(2026, 11, 2), "0.2222", norte)
    mundo.venta("A", date(2026, 8, 31), 1000)  # antes del período
    r = mundo.ver()
    assert (r["periodo_desde"], r["periodo_hasta"]) == ("2026-09-01", "2026-11-30")
    assert (r["datos_desde"], r["datos_hasta"]) == ("2026-08-31", "2026-11-20")
    assert r["historial"] == {"desde": None, "recortado": False, "texto": None}
    assert r["hay_mensuales"] is False
    assert [s["sucursal"] for s in r["frescura"]["sucursales"]] == ["Centro", "Norte"]
    assert [f["codigo"] for f in r["datos"]] == ["A", "B", "M"]  # por defecto, el total neto de mayor a menor
    assert r["pagina"]["total"] == 3
    a = _filas(r)["A"]
    assert {k: a[k] for k in ("producto_id", "descripcion", "unidad", "eliminado", "netas", "devoluciones")} == {
        "producto_id": str(mundo.productos["A"]),
        "descripcion": "Producto A",
        "unidad": "unidad",
        "eliminado": False,
        "netas": 10.5,
        "devoluciones": -3.5,
    }
    assert a["devoluciones_solo_diarias"] is False
    assert [c["mes"] for c in a["meses"]] == list(MESES)
    # Norte no tiene ventas en octubre: A no tiene un 0 ahí, no hay datos.
    assert [(c["netas"], c["devoluciones"]) for c in a["meses"]] == [(11.5, -2.5), (None, None), (-1, -1)]
    # Dos unidades no se suman: cada total y cada línea del resumen es de una sola.
    assert r["totales"] == [
        {"unidad": "metro", "netas": 0.3333, "devoluciones": 0, "devoluciones_solo_diarias": False},
        {"unidad": "unidad", "netas": 13.5, "devoluciones": -3.5, "devoluciones_solo_diarias": False},
    ]
    assert _resumen(r) == {
        ("2026-09", "Centro", "unidad"): (7.5, -2.5),
        ("2026-09", "Norte", "unidad"): (4, 0),
        ("2026-10", "Centro", "metro"): (0.1111, 0),
        ("2026-10", "Centro", "unidad"): (3, 0),
        ("2026-10", "Norte", None): (None, None),
        ("2026-11", "Centro", None): (None, None),
        ("2026-11", "Norte", "metro"): (0.2222, 0),
        ("2026-11", "Norte", "unidad"): (-1, -1),
    }

    solo = mundo.ver(sucursal_id=str(norte))
    assert _totales(solo) == {"metro": (0.2222, 0), "unidad": (3, -1)}
    assert {x["sucursal"] for x in solo["resumen"]} == {"Norte"}
    assert (solo["datos_desde"], solo["datos_hasta"]) == ("2026-09-30", "2026-11-20")

    # La búsqueda filtra filas, totales y resumen; donde hay ventas cargadas pero ninguna del filtro, el resumen dice 0.
    buscado = mundo.ver(q="producto b")
    assert [f["codigo"] for f in buscado["datos"]] == ["B"]
    assert _totales(buscado) == {"unidad": (3, 0)}
    assert _resumen(buscado) == {
        ("2026-09", "Centro", None): (0, 0),
        ("2026-09", "Norte", None): (0, 0),
        ("2026-10", "Centro", "unidad"): (3, 0),
        ("2026-10", "Norte", None): (None, None),
        ("2026-11", "Centro", None): (None, None),
        ("2026-11", "Norte", None): (0, 0),
    }
    assert buscado["huecos"] == mundo.ver()["huecos"]
    nada = mundo.ver(q="no está")
    assert (nada["datos"], nada["totales"], nada["pagina"]["total"]) == ([], [], 0)
    assert nada["datos_desde"] == "2026-08-31"


@pytest.mark.bd
def test_lo_mensual_se_muestra_por_mes_y_recupera_el_total_del_reparto_antiguo(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    codigos = ("CIEN", "DOS", "NUEVO", "DIARIO", "HUECO", "DISPAREJO", "MUCHAS", "NEG")
    mundo = _Mundo(cuentas, monkeypatch, "mensual", codigos)
    octubre = date(2026, 10, 1)
    dias = _dias(octubre, date(2026, 10, 31))
    mundo.por_mes("CIEN", octubre, "100")  # 31 partes de 3,2258: suman 99,9998
    mundo.por_mes("DOS", octubre, "100")
    mundo.por_mes("DOS", octubre, "100")  # dos filas por día
    for dia, parte in zip(dias, _partes_del_mes(Decimal("12.341"), len(dias)), strict=True):
        mundo.venta("NUEVO", dia, parte, granularidad="mes")
    mundo.cada_dia("DIARIO", octubre, dias[-1], "3.2258")  # diaria: nunca se redondea
    for dia in dias[:-1]:  # falta un día: no es la huella del reparto
        mundo.venta("HUECO", dia, "3.3333", granularidad="mes")
    for dia in dias:  # un día con otra suma
        mundo.venta("DISPAREJO", dia, "3.2259" if dia == octubre else "3.2258", granularidad="mes")
    for _ in range(4):  # 124 filas: la tolerancia ya no es menor que 0,005
        mundo.por_mes("MUCHAS", octubre, "100")
    mundo.por_mes("NEG", octubre, "-100")
    r = mundo.ver(limite=500)
    netas = {f["codigo"]: f["netas"] for f in r["datos"]}
    assert netas == {
        "CIEN": 100,
        "DOS": 200,
        "NUEVO": 12.341,
        "DIARIO": 99.9998,
        "HUECO": 99.999,
        "DISPAREJO": 99.9999,
        "MUCHAS": 399.9992,
        "NEG": -100,
    }
    assert r["hay_mensuales"] is True
    cien = _filas(r)["CIEN"]
    assert (cien["devoluciones"], cien["devoluciones_solo_diarias"]) == (None, False)
    assert _celdas(cien)["2026-10"][:2] == (100, None)
    # El total ya viene redondeado: suma lo mismo que las filas.
    assert _totales(r) == {"unidad": (pytest.approx(sum(netas.values())), 0)}
    assert r["totales"][0]["netas"] == 912.3389
    assert r["totales"][0]["devoluciones_solo_diarias"] is True
    assert _resumen(r)[("2026-10", "Centro", "unidad")] == (912.3389, 0)

    detalle = mundo.detalle("CIEN")
    assert [(f["granularidad"], f["fecha"], f["netas"], f["devoluciones"]) for f in detalle["filas"]] == [
        ("mes", "2026-10-01", 100, None)
    ]
    assert (detalle["netas"], detalle["devoluciones"]) == (100, None)


@pytest.mark.bd
def test_un_mes_con_diario_y_mensual_suma_las_devoluciones_diarias_y_el_detalle_los_separa(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "mezcla", ("A",))
    norte = mundo.sucursal("norte", "Norte")
    mundo.por_mes("A", date(2026, 10, 1), "100")
    mundo.venta("A", date(2026, 10, 7), 5, cargada="2026-10-08 10:00-03")
    mundo.venta("A", date(2026, 10, 7), "-2", cargada="2026-10-09 23:30-03")
    mundo.venta("A", date(2026, 10, 9), "-1", norte)
    mundo.venta("A", date(2026, 11, 3), 8)
    (fila,) = mundo.ver()["datos"]
    assert (fila["netas"], fila["devoluciones"], fila["devoluciones_solo_diarias"]) == (110, -3, True)
    octubre = next(c for c in fila["meses"] if c["mes"] == "2026-10")
    assert (octubre["netas"], octubre["devoluciones"], octubre["devoluciones_solo_diarias"]) == (102, -3, True)
    noviembre = next(c for c in fila["meses"] if c["mes"] == "2026-11")
    assert (noviembre["netas"], noviembre["devoluciones"], noviembre["devoluciones_solo_diarias"]) == (8, 0, False)

    r = mundo.detalle("A")
    assert (r["codigo"], r["descripcion"], r["unidad"], r["eliminado"]) == ("A", "Producto A", "unidad", False)
    assert [(f["granularidad"], f["fecha"], f["sucursal"], f["netas"], f["devoluciones"]) for f in r["filas"]] == [
        ("mes", "2026-10-01", "Centro", 100, None),
        ("dia", "2026-10-07", "Centro", 3, -2),
        ("dia", "2026-10-09", "Norte", -1, -1),
        ("dia", "2026-11-03", "Centro", 8, 0),
    ]
    cargado = datetime.fromisoformat(r["filas"][1]["cargado_en"])  # el más reciente de las dos filas
    assert cargado == datetime(2026, 10, 9, 23, 30, tzinfo=ZONA_SANTIAGO)
    assert (r["netas"], r["devoluciones"], r["devoluciones_solo_diarias"]) == (110, -3, True)
    solo = mundo.detalle("A", sucursal_id=str(norte))
    assert [(f["sucursal"], f["netas"]) for f in solo["filas"]] == [("Norte", -1)]
    assert (solo["netas"], solo["devoluciones"], solo["devoluciones_solo_diarias"]) == (-1, -1, False)
    assert [s["sucursal"] for s in solo["frescura"]["sucursales"]] == ["Norte"]


# --- Cobertura, mes en curso y huecos --------------------------------------------------------------------------------------


@pytest.mark.bd
def test_cero_solo_con_todas_las_sucursales_cubiertas_y_la_marca_de_incompleto(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "cobertura", ("BASE", "X"))
    norte = mundo.sucursal("norte", "Norte")
    # Centro: septiembre completo, octubre completo, noviembre hasta ayer. Norte: desde el 20 de septiembre.
    mundo.cada_dia("BASE", date(2026, 9, 1), date(2026, 11, 22))
    mundo.cada_dia("BASE", date(2026, 9, 20), date(2026, 11, 22), sucursal=norte)
    mundo.venta("X", date(2026, 8, 3))
    mundo.venta("X", date(2026, 10, 1), 2)
    r = mundo.ver(mes_desde="2026-08")
    celdas = _celdas(_filas(r)["X"])
    assert celdas["2026-08"] == (1, 0, True)  # Norte no tiene ventas ese mes
    assert celdas["2026-09"] == (0, 0, True)  # las dos tienen ventas, pero a Norte le faltan los primeros días
    assert celdas["2026-10"] == (2, 0, False)
    assert celdas["2026-11"] == (0, 0, True)  # mes en curso
    base = _celdas(_filas(r)["BASE"])
    assert base["2026-08"] == (None, None, True)  # sin filas y no todas cubiertas: sin datos, no un 0
    incompletos = {(x["mes"], x["sucursal"]): x["incompleto"] for x in r["resumen"]}
    assert incompletos[("2026-09", "Centro")] is False
    assert incompletos[("2026-09", "Norte")] is True
    assert incompletos[("2026-10", "Norte")] is False
    assert incompletos[("2026-11", "Centro")] is True

    # Solo con Centro, septiembre está completo.
    centro = _celdas(_filas(mundo.ver(sucursal_id=str(mundo.centro)))["X"])
    assert centro["2026-09"] == (0, 0, False)


@pytest.mark.bd
def test_un_dia_habil_sin_filas_o_un_ultimo_dia_parcial_marcan_el_mes(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "parcial", ("A",))
    # Septiembre: solo días hábiles (el feriado 18 y los fines de semana sin filas no cuentan).
    for dia in _dias(date(2026, 9, 1), date(2026, 9, 30)):
        if dia.weekday() < 5 and dia != date(2026, 9, 18):
            mundo.venta("A", dia)
    for dia in _dias(date(2026, 10, 1), date(2026, 10, 31)):
        if dia != date(2026, 10, 14):  # un miércoles sin ninguna fila
            mundo.venta("A", dia, cargada="2026-11-05 09:00-03")
    r = mundo.ver()
    (fila,) = r["datos"]
    assert [c["incompleto"] for c in fila["meses"]] == [False, True, True]

    # El último día cargado el mismo día: su mes queda incompleto aunque no falte ningún día.
    cuentas.ejecutar(
        "INSERT INTO abasto.venta (empresa_id, sucursal_id, producto_id, fecha, cantidad, creado_en) "
        "VALUES (%(e)s, %(s)s, %(p)s, '2026-10-14', 1, '2026-11-05 09:00-03')",
        e=mundo.empresa,
        s=mundo.centro,
        p=mundo.productos["A"],
    )
    assert [c["incompleto"] for c in mundo.ver()["datos"][0]["meses"]] == [False, False, True]
    cuentas.ejecutar(
        "UPDATE abasto.venta SET creado_en = '2026-10-31 12:00-03' WHERE empresa_id = %(e)s AND fecha = '2026-10-31'",
        e=mundo.empresa,
    )
    parcial = mundo.ver()
    assert parcial["frescura"]["sucursales"][0]["ventas_ultimo_dia_parcial"] is True
    assert [c["incompleto"] for c in parcial["datos"][0]["meses"]] == [False, True, True]


@pytest.mark.bd
def test_los_huecos_son_dias_habiles_entre_la_primera_venta_y_la_ultima(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "huecos", ("A", "B"))
    norte = mundo.sucursal("norte", "Norte")
    mundo.sucursal("vacia", "Vacía")
    # Centro parte el miércoles 7 de octubre; faltan el 8, el 9 y, ya en noviembre, el 18. El 12 es feriado. Llega al 19.
    sin = {date(2026, 10, 8), date(2026, 10, 9), date(2026, 10, 12), date(2026, 11, 18)}
    for dia in _dias(date(2026, 10, 7), date(2026, 11, 19)):
        if dia not in sin and dia.weekday() < 5:
            mundo.venta("A", dia)
    # Norte vende desde julio, antes del período: sus huecos parten con el período.
    mundo.venta("B", date(2026, 7, 1), sucursal=norte)
    mundo.cada_dia("B", date(2026, 9, 3), date(2026, 11, 22), sucursal=norte)
    esperado = {
        "sucursal_id": str(mundo.centro),
        "sucursal": "Centro",
        "dias": 3,
        "fechas": ["2026-10-08", "2026-10-09", "2026-11-18"],
        "mas": 0,
    }
    de_norte = {
        "sucursal_id": str(norte),
        "sucursal": "Norte",
        "dias": 2,
        "fechas": ["2026-09-01", "2026-09-02"],
        "mas": 0,
    }
    assert mundo.ver()["huecos"] == [esperado, de_norte]
    assert mundo.ver(q="producto b")["huecos"] == [esperado, de_norte]
    assert mundo.detalle("B")["huecos"] == [esperado, de_norte]
    assert mundo.detalle("A", sucursal_id=str(mundo.centro))["huecos"] == [esperado]
    # El fin del período también corta.
    hasta_octubre = {**esperado, "dias": 2, "fechas": ["2026-10-08", "2026-10-09"]}
    assert mundo.ver(mes_hasta="2026-10", sucursal_id=str(mundo.centro))["huecos"] == [hasta_octubre]
    assert mundo.detalle("A", mes_hasta="2026-10", sucursal_id=str(mundo.centro))["huecos"] == [hasta_octubre]


@pytest.mark.bd
def test_los_huecos_no_pasan_de_ayer_y_se_listan_hasta_31(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "largos", ("A",))
    mundo.venta("A", date(2026, 9, 1))
    mundo.venta("A", date(2026, 11, 27))  # una fecha posterior a hoy no corre el límite: se cuenta hasta ayer
    (hueco,) = mundo.ver()["huecos"]
    habiles = [
        d
        for d in _dias(date(2026, 9, 2), date(2026, 11, 22))
        if d.weekday() < 5 and d not in (date(2026, 9, 18), date(2026, 10, 12))
    ]
    assert (hueco["dias"], hueco["mas"]) == (len(habiles), len(habiles) - 31)
    assert hueco["fechas"] == [d.isoformat() for d in habiles[:31]]
    assert mundo.detalle("A")["huecos"] == [hueco]


@pytest.mark.bd
def test_el_mes_en_curso_y_los_meses_futuros_salen_incompletos(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "curso", ("A",))
    mundo.cada_dia("A", date(2026, 11, 1), HOY)
    r = mundo.ver(mes_desde="2026-11", mes_hasta="2026-12")
    assert _celdas(r["datos"][0]) == {"2026-11": (23, 0, True), "2026-12": (None, None, True)}
    # El detalle trae lo mismo que la lista para avisar el mes en curso: el período y hasta cuándo hay ventas.
    d = mundo.detalle("A", mes_desde="2026-11", mes_hasta="2026-12")
    claves = ("periodo_desde", "periodo_hasta", "datos_hasta")
    assert {c: d[c] for c in claves} == {c: r[c] for c in claves}
    assert d["datos_hasta"] == HOY.isoformat()


# --- Lo eliminado, lo inactivo y el plan -----------------------------------------------------------------------------------


@pytest.mark.bd
def test_productos_eliminados_y_sucursales_inactivas_suman_y_se_marcan(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "cerradas", ("A", "BORRADO"))
    cerrada = mundo.sucursal("cerrada", "Cerrada")
    mundo.sucursal("otra", "Otra cerrada")
    cuentas.ejecutar("UPDATE abasto.sucursal SET activa = false WHERE empresa_id = %(e)s AND codigo = 'otra'", e=mundo.empresa)
    mundo.cada_dia("A", date(2026, 10, 1), date(2026, 10, 31))
    mundo.venta("BORRADO", date(2026, 10, 2), 4)
    mundo.venta("A", date(2026, 10, 3), 7, cerrada)
    mundo.venta("A", date(2026, 7, 1), 7, cerrada)
    cuentas.ejecutar("UPDATE abasto.sucursal SET activa = false WHERE id = %(i)s", i=cerrada)
    cuentas.ejecutar("UPDATE abasto.producto SET eliminado_en = now() WHERE id = %(p)s", p=mundo.productos["BORRADO"])
    r = mundo.ver()
    assert {c: (f["netas"], f["eliminado"]) for c, f in _filas(r).items()} == {"A": (38, False), "BORRADO": (4, True)}
    assert _totales(r) == {"unidad": (42, 0)}
    assert r["datos_desde"] == "2026-07-01"
    marcas = {(x["mes"], x["sucursal"]): (x["netas"], x["sucursal_inactiva"]) for x in r["resumen"]}
    assert marcas == {
        ("2026-09", "Centro"): (None, False),
        ("2026-10", "Centro"): (35, False),
        ("2026-10", "Cerrada"): (7, True),  # una sucursal inactiva solo aparece donde tiene ventas
        ("2026-11", "Centro"): (None, False),
    }
    # La inactiva no cuenta para la cobertura ni para los huecos: octubre de Centro está completo.
    assert _celdas(_filas(r)["BORRADO"])["2026-10"] == (4, 0, False)
    assert [h["sucursal"] for h in r["huecos"]] == []
    detalle = mundo.detalle("A")
    assert {(f["sucursal"], f["sucursal_inactiva"]) for f in detalle["filas"]} == {("Centro", False), ("Cerrada", True)}
    assert detalle["netas"] == 38
    assert mundo.detalle("BORRADO")["eliminado"] is True
    # Elegir sucursales deja solo las elegidas; una inactiva no se puede elegir.
    assert _totales(mundo.ver(sucursal_id=str(mundo.centro))) == {"unidad": (35, 0)}
    assert mundo.error(sucursal_id=str(cerrada))[:2] == (404, "NO_ENCONTRADO")


@pytest.mark.bd
def test_gratis_recorta_filas_resumen_totales_detalle_y_huecos(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "gratis", ("A", "VIEJO"), plan="gratis")
    mundo.venta("VIEJO", date(2026, 7, 1), 500)
    mundo.venta("A", date(2026, 8, 31), 100)
    mundo.venta("A", date(2026, 9, 3), 2)
    mundo.venta("A", date(2026, 9, 4), 3)
    r = mundo.ver(mes_desde="2026-07", mes_hasta="2026-09")
    assert r["historial"] == {"desde": "2026-09-01", "recortado": True, "texto": RECORTADO}
    assert (r["periodo_desde"], r["periodo_hasta"]) == ("2026-07-01", "2026-09-30")
    assert [f["codigo"] for f in r["datos"]] == ["A"]
    assert [c["mes"] for c in r["datos"][0]["meses"]] == ["2026-09"]
    assert (r["datos"][0]["netas"], r["pagina"]["total"]) == (5, 1)
    assert _totales(r) == {"unidad": (5, 0)}
    assert {x["mes"] for x in r["resumen"]} == {"2026-09"}
    assert (r["datos_desde"], r["datos_hasta"]) == ("2026-09-03", "2026-09-04")
    # Ya vendía antes del corte: los huecos parten el primer día visible, no antes.
    (hueco,) = r["huecos"]
    assert (hueco["dias"], hueco["fechas"]) == (2, ["2026-09-01", "2026-09-02"])
    detalle = mundo.detalle("A", mes_desde="2026-07", mes_hasta="2026-09")
    assert [f["fecha"] for f in detalle["filas"]] == ["2026-09-03", "2026-09-04"]
    assert (detalle["netas"], detalle["historial"]) == (5, r["historial"])
    assert detalle["huecos"] == r["huecos"]

    normal = mundo.ver()
    assert normal["historial"] == {"desde": "2026-09-01", "recortado": False, "texto": None}

    fuera = mundo.ver(mes_desde="2026-06", mes_hasta="2026-08")
    assert fuera["historial"] == {"desde": "2026-09-01", "recortado": True, "texto": FUERA_DEL_PLAN}
    assert (fuera["datos"], fuera["totales"], fuera["resumen"], fuera["huecos"]) == ([], [], [], [])
    assert (fuera["datos_desde"], fuera["datos_hasta"]) == ("2026-09-03", "2026-09-04")
    sin = mundo.detalle("VIEJO", mes_desde="2026-06", mes_hasta="2026-08")
    assert (sin["filas"], sin["netas"], sin["huecos"], sin["historial"]["texto"]) == ([], 0, [], FUERA_DEL_PLAN)


@pytest.mark.bd
def test_doce_meses_si_trece_no_y_los_parametros_malos_se_rechazan(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "periodos", ("A",))
    mundo.venta("A", date(2025, 12, 1), 2)
    doce = mundo.ver(mes_desde="2025-12", mes_hasta="2026-11")
    assert len(doce["datos"][0]["meses"]) == 12
    assert (doce["periodo_desde"], doce["periodo_hasta"]) == ("2025-12-01", "2026-11-30")
    assert len(mundo.detalle("A", mes_desde="2025-12", mes_hasta="2026-11")["filas"]) == 1
    # Con un solo extremo: el otro es el mes en curso, o dos meses antes.
    assert mundo.ver(mes_hasta="2026-02")["periodo_desde"] == "2025-12-01"
    assert mundo.ver(mes_desde="2026-10")["periodo_hasta"] == "2026-11-30"
    malos: list[tuple[dict[str, str], str]] = [
        ({"mes_desde": "2025-11", "mes_hasta": "2026-11"}, "mes_desde"),
        ({"mes_desde": "2026-11", "mes_hasta": "2026-10"}, "mes_desde"),
        ({"mes_desde": "2026-13"}, "mes_desde"),
        ({"mes_desde": "2026-9"}, "mes_desde"),
        ({"mes_desde": "2026-09-01"}, "mes_desde"),
        ({"mes_hasta": "septiembre"}, "mes_hasta"),
        ({"mes_hasta": "0000-01"}, "mes_hasta"),
        ({"mes_hasta": "0001-01"}, "mes_hasta"),
        ({"mes_hasta": "10000-01"}, "mes_hasta"),
        ({"sucursal_id": "centro"}, "sucursal_id"),
        ({"desconocido": "1"}, "desconocido"),
    ]
    for parametros, campo in malos:
        pedidos: dict[str, Any] = parametros
        assert mundo.error(**pedidos) == (422, "VALIDACION", [campo]), parametros
        assert mundo.error(DETALLE, producto_id=str(mundo.productos["A"]), **pedidos) == (422, "VALIDACION", [campo])
    assert mundo.ver(mes_desde="9999-12", mes_hasta="9999-12")["datos"] == []
    for nombre, valor in (("q", "a"), ("orden", "unidad"), ("limite", "501")):
        assert mundo.error(**dict[str, Any]({nombre: valor})) == (422, "VALIDACION", [nombre])
    assert mundo.error(q="a", mes_desde="mal") == (422, "VALIDACION", ["q", "mes_desde"])
    assert mundo.error(DETALLE) == (422, "VALIDACION", ["producto_id"])
    assert mundo.error(DETALLE, producto_id="mal") == (422, "VALIDACION", ["producto_id"])
    assert mundo.error(DETALLE, producto_id=str(mundo.productos["A"]), q="ab") == (422, "VALIDACION", ["q"])
    assert mundo.error(DETALLE, producto_id=str(uuid4()))[:2] == (404, "NO_ENCONTRADO")


@pytest.mark.bd
def test_con_varias_sucursales_se_muestran_hasta_6_meses_y_se_avisa(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """T12: la medición a escala no llega a la meta con 10 sucursales y 12 meses; se recorta a los últimos 6 y se avisa."""
    mundo = _Mundo(cuentas, monkeypatch, "variassuc", ("A",))
    norte = mundo.sucursal("norte", "Norte")
    mundo.venta("A", date(2025, 12, 1), 2)
    mundo.venta("A", date(2026, 11, 2), 3, norte)
    una = mundo.ver(mes_desde="2025-12", mes_hasta="2026-11", sucursal_id=str(mundo.centro))
    assert len(una["datos"][0]["meses"]) == 12
    assert una["aviso_periodo"] is None
    varias = mundo.ver(mes_desde="2025-12", mes_hasta="2026-11")
    assert (varias["periodo_desde"], varias["periodo_hasta"]) == ("2026-06-01", "2026-11-30")
    assert len(varias["datos"][0]["meses"]) == 6
    assert varias["datos"][0]["netas"] == 3
    assert varias["aviso_periodo"] == (
        "Con varias sucursales se muestran hasta 6 meses: de junio 2026 a noviembre 2026. "
        "Para ver hasta 12 meses, elige una sucursal."
    )
    seis = mundo.ver(mes_desde="2026-06", mes_hasta="2026-11")
    assert (seis["periodo_desde"], seis["aviso_periodo"]) == ("2026-06-01", None)
    assert mundo.ver(mes_desde="2025-12", mes_hasta="2026-11", sucursal_id=f"{mundo.centro},{norte}")["aviso_periodo"]


@pytest.mark.bd
def test_producto_sin_ventas_en_el_periodo_y_empresa_sin_ventas(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "vacias", ("A",))
    r = mundo.ver()
    assert (r["datos"], r["totales"], r["huecos"], r["hay_mensuales"]) == ([], [], [], False)
    assert (r["datos_desde"], r["datos_hasta"]) == (None, None)
    assert {(x["mes"], x["netas"], x["unidad"], x["incompleto"]) for x in r["resumen"]} == {(m, None, None, True) for m in MESES}
    d = mundo.detalle("A")
    assert (d["filas"], d["netas"], d["devoluciones"], d["huecos"]) == ([], 0, None, [])


# --- Páginas, permisos y la foto única -------------------------------------------------------------------------------------


@pytest.mark.bd
def test_la_suma_de_las_paginas_es_el_total_y_la_suma_de_la_base(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    codigos = tuple(f"P{i:02d}" for i in range(13))
    mundo = _Mundo(cuentas, monkeypatch, "paginas", codigos)
    norte = mundo.sucursal("norte", "Norte")
    for i, codigo in enumerate(codigos):
        mundo.venta(codigo, date(2026, 9, 1 + i), Decimal(i % 4) + Decimal("0.1111"))  # con empates
        mundo.venta(codigo, date(2026, 11, 1 + i), "-0.0003", norte)
    todo = mundo.ver()
    directo = cuentas.valor(
        "SELECT sum(cantidad) FROM abasto.venta WHERE empresa_id = %(e)s AND fecha BETWEEN '2026-09-01' AND '2026-11-30'",
        e=mundo.empresa,
    )
    assert todo["totales"][0]["netas"] == float(directo)
    claves: dict[str, Callable[[Any], Any]] = {"netas": lambda f: f["netas"], "codigo": lambda f: f["codigo"]}
    claves["descripcion"] = lambda f: f["descripcion"]
    for orden, valor in claves.items():
        for signo in ("", "-"):
            paginas = [mundo.ver(limite=5, orden=signo + orden)]
            while paginas[-1]["pagina"]["siguiente_cursor"]:
                paginas.append(mundo.ver(limite=5, orden=signo + orden, cursor=paginas[-1]["pagina"]["siguiente_cursor"]))
            filas = [f for p in paginas for f in p["datos"]]
            assert [len(p["datos"]) for p in paginas] == [5, 5, 3], signo + orden
            assert len({f["producto_id"] for f in filas}) == 13, signo + orden
            valores = [valor(f) for f in filas]
            assert valores == sorted(valores, reverse=signo == "-"), signo + orden
            for p in paginas:
                assert (p["totales"], p["resumen"], p["huecos"], p["pagina"]["total"]) == (
                    todo["totales"],
                    todo["resumen"],
                    todo["huecos"],
                    13,
                )
            assert sum(Decimal(str(f["netas"])) for f in filas) == directo

    cursor = mundo.ver(limite=1)["pagina"]["siguiente_cursor"]
    mismo = mundo.ver(limite=1, cursor=cursor, mes_desde="2026-09", mes_hasta="2026-11", orden="-netas")
    assert len(mismo["datos"]) == 1
    otros: list[dict[str, Any]] = [{"mes_desde": "2026-10"}, {"sucursal_id": str(norte)}, {"q": "P0"}, {"orden": "codigo"}]
    for otro in otros:
        assert mundo.error(cursor=cursor, **otro)[:2] == (422, "CURSOR_INVALIDO"), otro


@pytest.mark.bd
def test_el_encargado_solo_ve_sus_sucursales(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "encargado", ("A", "RESERVADO"))
    secreta = mundo.sucursal("sur", "Bodega Sur Reservada")
    cerrada = mundo.sucursal("cerrada", "Cerrada")
    mundo.venta("A", date(2026, 10, 2), 1)
    mundo.venta("A", date(2026, 10, 3), "999.5", secreta)
    mundo.venta("RESERVADO", date(2026, 9, 1), "999.5", secreta)
    mundo.venta("A", date(2026, 7, 1), "999.5", cerrada)
    cuentas.ejecutar("UPDATE abasto.sucursal SET activa = false WHERE id = %(i)s", i=cerrada)
    persona = cuentas.persona("encargado.ventas@abasto.test")
    cuentas.miembro(mundo.empresa, persona, "encargado_sucursal", [mundo.centro])
    cab = cuentas.cabeceras(persona, mundo.empresa)
    for ruta, extra in ((RUTA, {}), (DETALLE, {"producto_id": str(mundo.productos["A"])})):
        r = cuentas.cliente.get(ruta, params=extra, headers=cab)
        _ok(r)
        for oculto in ("Reservada", "RESERVADO", str(secreta), str(cerrada), "999.5", "2026-07-01"):
            assert oculto not in r.text, (ruta, oculto)
        for ajena in (secreta, cerrada, uuid4()):
            malo = mundo.error(ruta, cab, sucursal_id=f"{mundo.centro},{ajena}", **extra)
            assert malo[:2] == (404, "NO_ENCONTRADO"), malo
    suyo = mundo.ver(cab=cab)
    assert (_totales(suyo), suyo["datos_desde"], suyo["datos_hasta"]) == ({"unidad": (1, 0)}, "2026-10-02", "2026-10-02")
    # Un producto de la empresa sin ventas en sus sucursales existe para él, pero sin ventas.
    assert mundo.detalle("RESERVADO", cab=cab)["filas"] == []
    sin = cuentas.persona("encargado.sin.ventas@abasto.test")
    cuentas.miembro(mundo.empresa, sin, "encargado_sucursal", [])
    nada = mundo.ver(cab=cuentas.cabeceras(sin, mundo.empresa))
    assert (nada["datos"], nada["totales"], nada["resumen"], nada["datos_desde"]) == ([], [], [], None)


@pytest.mark.bd
def test_una_carga_a_mitad_de_la_solicitud_no_descuadra_las_ventas(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "foto", ("A", "B"))
    mundo.venta("A", date(2026, 11, 2), 5)
    real = motor_entrada.calendarios
    cargas: list[str] = []

    async def con_una_carga_entre_medio(sesion: Any) -> Any:
        if not cargas:  # otra conexión confirma datos después de la primera sentencia de la solicitud
            cargas.append("hecha")
            mundo.venta("A", date(2026, 11, 3), 50)
            mundo.venta("B", date(2026, 11, 3), 60)
        return await real(sesion)

    monkeypatch.setattr(modulo_frescura, "calendarios", con_una_carga_entre_medio)
    r = mundo.ver()
    assert cargas == ["hecha"]
    assert [(f["codigo"], f["netas"]) for f in r["datos"]] == [("A", 5)]
    assert (_totales(r), r["datos_hasta"]) == ({"unidad": (5, 0)}, "2026-11-02")
    assert mundo.ver()["totales"][0]["netas"] == 115


# --- El costo --------------------------------------------------------------------------------------------------------------


def _nodos(plan: dict[str, Any]) -> list[dict[str, Any]]:
    return [plan, *(n for hijo in plan.get("Plans", []) for n in _nodos(hijo))]


@pytest.mark.bd
def test_una_sola_agregacion_de_ventas_por_solicitud(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """Filas, resumen, totales y días con datos salen de una sola sentencia que lee las ventas del período una vez."""
    codigos = tuple(f"P{i:03d}" for i in range(100))
    mundo = _Mundo(cuentas, monkeypatch, "costo", codigos)
    norte = mundo.sucursal("norte", "Norte")
    for sucursal in (mundo.centro, norte):
        cuentas.ejecutar(
            "INSERT INTO abasto.venta (empresa_id, sucursal_id, producto_id, fecha, cantidad) "
            "SELECT empresa_id, %(s)s, id, DATE '2026-11-20' - d, 1 FROM abasto.producto, generate_series(0, 79) d "
            "WHERE empresa_id = %(e)s",
            e=mundo.empresa,
            s=sucursal,
        )
    cuentas.ejecutar("ANALYZE")
    filtros: list[dict[str, Any]] = [{}, {"sucursal_id": str(norte)}, {"q": "P00"}, {"orden": "codigo"}]
    for filtro in filtros:
        enviadas: list[tuple[str, Any]] = []

        def anotar(_con: Any, _cursor: Any, sql: str, parametros: Any, *_: Any) -> None:
            enviadas.append((sql, parametros))  # noqa: B023 -- se llama en esta misma vuelta

        event.listen(Engine, "before_cursor_execute", anotar)
        try:
            r = mundo.ver(limite=5, **filtro)
        finally:
            event.remove(Engine, "before_cursor_execute", anotar)
        agregaciones = [s for s in enviadas if "abasto.venta" in s[0] and "sum(" in s[0]]
        assert len(agregaciones) == 1, (filtro, len(agregaciones))
        contexto = cuentas.contexto(mundo.admin, mundo.empresa, rol="administrador", actor_tipo="usuario")
        nodos = _nodos(_explicar(cuentas, contexto, agregaciones[0]))
        assert [n["Actual Loops"] for n in nodos if n.get("Relation Name") == "venta"] == [1], filtro
        filas = len(r["datos"]) + 1
        cruces = [n["Node Type"] for n in nodos if n.get("Rows Removed by Join Filter", 0) * n["Actual Loops"] > 100 * filas]
        assert not cruces, (filtro, cruces)


@pytest.mark.bd
def test_los_anexos_de_la_lista_llegan_una_sola_vez(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """Totales, resumen, días y celdas vienen en una sola fila: lo que devuelve la base crece con la página, no con su
    cuadrado."""
    codigos = tuple(f"P{i:03d}" for i in range(100))
    mundo = _Mundo(cuentas, monkeypatch, "tamano", codigos)
    cuentas.ejecutar(
        "INSERT INTO abasto.venta (empresa_id, sucursal_id, producto_id, fecha, cantidad) "
        "SELECT empresa_id, %(s)s, id, DATE '2026-11-20' - d, 1 FROM abasto.producto, generate_series(0, 79) d "
        "WHERE empresa_id = %(e)s",
        e=mundo.empresa,
        s=mundo.centro,
    )
    contexto = cuentas.contexto(mundo.admin, mundo.empresa, rol="administrador", actor_tipo="usuario")
    tamanos = {}
    for limite in (10, 100):
        enviadas: list[tuple[str, Any]] = []

        def anotar(_con: Any, _cursor: Any, sql: str, parametros: Any, *_: Any) -> None:
            enviadas.append((sql, parametros))  # noqa: B023 -- se llama en esta misma vuelta

        event.listen(Engine, "before_cursor_execute", anotar)
        try:
            r = mundo.ver(limite=limite)
        finally:
            event.remove(Engine, "before_cursor_execute", anotar)
        (lista,) = [s for s in enviadas if "anexo_celdas" in s[0]]
        filas = [f._mapping for f in _correr(cuentas, contexto, lista)]
        assert len(r["datos"]) == limite
        assert [f["posicion"] for f in filas] == list(range(1, min(limite + 1, len(codigos)) + 1))
        for anexo in ("anexo_totales", "anexo_resumen", "anexo_dias", "anexo_celdas"):
            assert [f["posicion"] for f in filas if f[anexo] is not None] == [1], (limite, anexo)
        assert all(c["netas"] is not None for fila in r["datos"] for c in fila["meses"])
        tamanos[limite] = len(json.dumps([dict(f) for f in filas], default=str))
    # Diez veces más productos: a lo más unas diez veces más bytes (repitiendo los anexos eran casi cien).
    assert tamanos[100] < 12 * tamanos[10], tamanos


def _explicar(cuentas: Any, contexto: Any, sentencia: tuple[str, Any]) -> dict[str, Any]:
    """El plan ejecutado de una sentencia, con la RLS de ese contexto."""
    sql, parametros = sentencia
    ((planes_json,),) = _correr(cuentas, contexto, ("EXPLAIN (ANALYZE, FORMAT JSON) " + sql, parametros))
    plan: dict[str, Any] = planes_json[0]["Plan"]
    return plan


def _correr(cuentas: Any, contexto: Any, sentencia: tuple[str, Any]) -> list[Any]:
    """Las filas que la base devuelve para una sentencia, con la RLS de ese contexto."""

    async def correr() -> list[Any]:
        motores = adaptador.crear_motores(cuentas.config, ClavesPlataforma.por_defecto())
        try:
            async with adaptador.sesion_de_lectura(motores.api, contexto) as sesion:
                conexion = await sesion.connection()
                sql, parametros = sentencia
                return list((await conexion.exec_driver_sql(sql, parametros)).all())
        finally:
            await motores.api.dispose()
            await motores.trabajador.dispose()

    with asyncio.Runner(loop_factory=adaptador.fabrica_de_bucle) as ejecutor:
        return ejecutor.run(correr())
