"""La vista de Stock (especificación del 26-11-2026, secciones 4, 5.1 y 6, tarea T5): `GET /stock`.

Datos sintéticos. El día de hoy se fija en cada prueba: el 23-11-2026 es lunes y no tiene feriados cerca.
"""

import asyncio
import io
from collections.abc import Awaitable, Callable
from datetime import date
from typing import Any
from uuid import UUID, uuid4

import pytest
from openpyxl import Workbook
from sqlalchemy import event
from sqlalchemy.engine import Engine

from abasto_api.bd import adaptador
from abasto_api.claves import ClavesPlataforma
from abasto_api.compras import frescura as modulo_frescura
from abasto_api.compras import motor_entrada, servicio

RUTA = "/api/v1/stock"
MAR, MIE, JUE, VIE, SAB, DOM, LUN = (date(2026, 11, n) for n in (17, 18, 19, 20, 21, 22, 23))


def _xlsx(encabezados: list[str], filas: list[list[Any]]) -> bytes:
    libro = Workbook()
    hoja = libro.active
    hoja.append(encabezados)
    for fila in filas:
        hoja.append(fila)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _ok(r: Any, estado: int = 200) -> Any:
    assert r.status_code == estado, r.text
    return r.json() if r.content else None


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
        self.proveedor = uuid4()
        cuentas.ejecutar(
            "INSERT INTO abasto.proveedor (id, empresa_id, codigo, nombre, plazo_declarado_dias_corridos) "
            "VALUES (%(i)s, %(e)s, 'PV', 'Proveedor', 5)",
            i=self.proveedor,
            e=self.empresa,
        )
        self.productos = {c: self.producto_nuevo(c) for c in codigos}
        self.numero = 0
        monkeypatch.setattr(servicio, "hoy", lambda: LUN)

    def producto_nuevo(self, codigo: str, descripcion: str | None = None, unidad: str = "unidad") -> UUID:
        producto = uuid4()
        self.cuentas.ejecutar(
            "INSERT INTO abasto.producto (id, empresa_id, codigo, descripcion, unidad_base) "
            "VALUES (%(i)s, %(e)s, %(c)s, %(d)s, %(u)s)",
            i=producto,
            e=self.empresa,
            c=codigo,
            d=f"Producto {codigo}" if descripcion is None else descripcion,
            u=unidad,
        )
        return producto

    def cambiar(self, codigo: str, **campos: Any) -> None:
        for campo, valor in campos.items():
            sql = f"UPDATE abasto.producto SET {campo} = %(v)s WHERE id = %(p)s"  # noqa: S608 -- nombres de la prueba
            self.cuentas.ejecutar(sql, v=valor, p=self.productos[codigo])

    def sucursal(self, codigo: str, nombre: str) -> UUID:
        return UUID(str(self.cuentas.sucursal(self.empresa, codigo, nombre)))

    def stock(self, codigo: str, fecha: date, cantidad: Any = 5, sucursal: UUID | None = None) -> None:
        self.cuentas.ejecutar(
            "INSERT INTO abasto.foto_stock (empresa_id, sucursal_id, producto_id, fecha_datos, stock_fisico) "
            "VALUES (%(e)s, %(s)s, %(p)s, %(f)s, %(q)s)",
            e=self.empresa,
            s=sucursal or self.centro,
            p=self.productos[codigo],
            f=fecha,
            q=cantidad,
        )

    def venta(self, codigo: str, fecha: date, sucursal: UUID | None = None) -> None:
        self.cuentas.ejecutar(
            "INSERT INTO abasto.venta (empresa_id, sucursal_id, producto_id, fecha, cantidad) "
            "VALUES (%(e)s, %(s)s, %(p)s, %(f)s, 1)",
            e=self.empresa,
            s=sucursal or self.centro,
            p=self.productos[codigo],
            f=fecha,
        )

    def reservado(self, codigo: str, fecha: date, cantidad: Any, sucursal: UUID | None = None) -> None:
        self.cuentas.ejecutar(
            "INSERT INTO abasto.comprometido (empresa_id, sucursal_id, producto_id, fecha_datos, cantidad) "
            "VALUES (%(e)s, %(s)s, %(p)s, %(f)s, %(q)s)",
            e=self.empresa,
            s=sucursal or self.centro,
            p=self.productos[codigo],
            f=fecha,
            q=cantidad,
        )

    def orden(self, codigo: str, cantidad: Any, estado: str = "enviada", sucursal: UUID | None = None) -> tuple[UUID, UUID]:
        """Una OC de una línea; devuelve (orden, línea)."""
        orden, linea = uuid4(), uuid4()
        self.numero += 1
        self.cuentas.ejecutar(
            "INSERT INTO abasto.orden_compra (id, empresa_id, numero, proveedor_id, sucursal_destino_id, estado, medio_envio, "
            "fecha_envio, enviada_en) VALUES (%(i)s, %(e)s, %(n)s, %(v)s, %(s)s, %(t)s, 'pdf', %(f)s, now())",
            i=orden,
            e=self.empresa,
            n=self.numero,
            v=self.proveedor,
            s=sucursal or self.centro,
            t=estado,
            f=MAR,
        )
        self.cuentas.ejecutar(
            "INSERT INTO abasto.orden_compra_linea (id, empresa_id, orden_compra_id, producto_id, cantidad, costo_unitario_clp) "
            "VALUES (%(i)s, %(e)s, %(o)s, %(p)s, %(q)s, 100)",
            i=linea,
            e=self.empresa,
            o=orden,
            p=self.productos[codigo],
            q=cantidad,
        )
        return orden, linea

    def recepcion(self, orden: tuple[UUID, UUID], codigo: str, fecha: date, cantidad: Any) -> None:
        recepcion = uuid4()
        self.cuentas.ejecutar(
            "INSERT INTO abasto.recepcion (id, empresa_id, orden_compra_id, sucursal_id, fecha_recepcion, origen) "
            "SELECT %(i)s, empresa_id, id, sucursal_destino_id, %(f)s, 'marcada' FROM abasto.orden_compra WHERE id = %(o)s",
            i=recepcion,
            f=fecha,
            o=orden[0],
        )
        self.cuentas.ejecutar(
            "INSERT INTO abasto.recepcion_linea (empresa_id, recepcion_id, orden_compra_linea_id, producto_id, cantidad) "
            "VALUES (%(e)s, %(r)s, %(l)s, %(p)s, %(q)s)",
            e=self.empresa,
            r=recepcion,
            l=orden[1],
            p=self.productos[codigo],
            q=cantidad,
        )

    def traslado(
        self,
        codigo: str,
        origen: UUID,
        destino: UUID,
        estados: tuple[str, ...],
        enviada: Any,
        recibida: Any = 0,
        fecha_envio: date | None = None,
        recepciones: tuple[tuple[date, Any], ...] = (),
    ) -> None:
        """Un traslado que pasa de borrador por `estados`, con su línea y sus recepciones."""
        traslado, linea = uuid4(), uuid4()
        self.numero += 1
        self.cuentas.ejecutar(
            "INSERT INTO abasto.traslado (id, empresa_id, numero, sucursal_origen_id, sucursal_destino_id, estado, tipo, "
            "fecha_envio) VALUES (%(i)s, %(e)s, %(n)s, %(o)s, %(d)s, 'borrador', 'entre_sucursales', %(f)s)",
            i=traslado,
            e=self.empresa,
            n=self.numero,
            o=origen,
            d=destino,
            f=fecha_envio,
        )
        for estado in estados:
            self.cuentas.ejecutar("UPDATE abasto.traslado SET estado = %(s)s WHERE id = %(i)s", s=estado, i=traslado)
        self.cuentas.ejecutar(
            "INSERT INTO abasto.traslado_linea (id, empresa_id, traslado_id, producto_id, cantidad_sugerida, cantidad_enviada, "
            "cantidad_recibida) VALUES (%(i)s, %(e)s, %(t)s, %(p)s, %(q)s, %(q)s, %(r)s)",
            i=linea,
            e=self.empresa,
            t=traslado,
            p=self.productos[codigo],
            q=enviada,
            r=recibida,
        )
        for fecha, cantidad in recepciones:
            self.cuentas.ejecutar(
                "INSERT INTO abasto.traslado_recepcion (empresa_id, traslado_id, traslado_linea_id, producto_id, "
                "fecha_recepcion, cantidad) VALUES (%(e)s, %(t)s, %(l)s, %(p)s, %(f)s, %(q)s)",
                e=self.empresa,
                t=traslado,
                l=linea,
                p=self.productos[codigo],
                f=fecha,
                q=cantidad,
            )

    def ver(self, cab: dict[str, str] | None = None, **parametros: Any) -> Any:
        return _ok(self.cuentas.cliente.get(RUTA, params=parametros, headers=cab or self.cab))

    def filas(self, **parametros: Any) -> dict[tuple[str, str], Any]:
        return {(f["codigo"], f["sucursal"]): f for f in self.ver(**parametros)["datos"]}

    def en_sesion[T](self, funcion: Callable[[Any], Awaitable[T]]) -> T:
        """Corre `funcion` con una sesión de lectura de la empresa, como su Administrador."""
        contexto = self.cuentas.contexto(self.admin, self.empresa, rol="administrador", actor_tipo="usuario")

        async def correr() -> T:
            motores = adaptador.crear_motores(self.cuentas.config, ClavesPlataforma.por_defecto())
            try:
                async with adaptador.sesion_de_lectura(motores.api, contexto) as sesion:
                    return await funcion(sesion)
            finally:
                await motores.api.dispose()
                await motores.trabajador.dispose()

        with asyncio.Runner(loop_factory=adaptador.fabrica_de_bucle) as ejecutor:
            return ejecutor.run(correr())


def _recorrer(mundo: _Mundo, limite: int, **parametros: Any) -> list[Any]:
    """Todas las páginas, siguiendo el cursor; cada una trae los mismos totales."""
    paginas = [mundo.ver(limite=limite, **parametros)]
    while paginas[-1]["pagina"]["siguiente_cursor"] is not None:
        cursor = paginas[-1]["pagina"]["siguiente_cursor"]
        paginas.append(mundo.ver(limite=limite, cursor=cursor, **parametros))
        assert len(paginas) < 50
    assert all(p["totales"] == paginas[0]["totales"] for p in paginas)
    assert all(p["pagina"]["total"] == paginas[0]["totales"]["filas"] for p in paginas)
    return paginas


# --- Filas -----------------------------------------------------------------------------------------------------------------


@pytest.mark.bd
def test_cada_par_muestra_su_ultima_foto_y_sin_foto_no_es_cero(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "ultima", ("A", "B", "C", "D", "SINNADA"))
    mundo.cambiar("B", descripcion=None, unidad_base="metro")
    mundo.stock("A", JUE, 100)
    mundo.stock("A", DOM, "12.3456")  # la última foto manda
    mundo.stock("B", VIE, "-3")  # no vino en la última carga
    mundo.venta("C", VIE)  # sin foto
    mundo.stock("D", DOM, 0)
    r = mundo.ver()
    filas = {f["codigo"]: f for f in r["datos"]}
    assert list(filas) == ["A", "B", "C", "D"]
    assert filas["A"] == {
        "producto_id": str(mundo.productos["A"]),
        "codigo": "A",
        "descripcion": "Producto A",
        "unidad": "unidad",
        "sucursal_id": str(mundo.centro),
        "sucursal": "Centro",
        "stock": 12.3456,
        "fecha_stock": DOM.isoformat(),
        "reservado": None,
        "reservado_fecha": None,
        "en_camino": 0,
        "recibido_despues": 0,
        "sale_en_traslado": 0,
        "no_vino_en_ultima_carga": False,
        "atrasado": False,
        "con_ventas_posteriores": False,
    }
    b, c, d = filas["B"], filas["C"], filas["D"]
    assert (b["descripcion"], b["unidad"], b["stock"], b["fecha_stock"]) == (None, "metro", -3, VIE.isoformat())
    assert (b["no_vino_en_ultima_carga"], b["atrasado"]) == (True, False)  # el sábado y el domingo no son hábiles
    assert (c["stock"], c["fecha_stock"], c["recibido_despues"]) == (None, None, None)
    assert (c["no_vino_en_ultima_carga"], c["atrasado"], c["con_ventas_posteriores"]) == (False, False, False)
    assert (d["stock"], d["no_vino_en_ultima_carga"]) == (0, False)
    assert r["totales"] == {
        "filas": 4,
        "productos": 4,
        "en_cero": 1,
        "negativos": 1,
        "atrasadas": 0,
        "sin_dato": 1,
        "fecha_min": None,
        "fecha_max": None,
        "por_unidad": [
            {
                "unidad": "metro",
                "filas": 1,
                "stock": -3,
                "reservado": None,
                "filas_con_reservado": 0,
                "en_camino": 0,
                "recibido_despues": 0,
                "sale_en_traslado": 0,
            },
            {
                "unidad": "unidad",
                "filas": 3,
                "stock": 12.3456,
                "reservado": None,
                "filas_con_reservado": 0,
                "en_camino": 0,
                "recibido_despues": 0,
                "sale_en_traslado": 0,
            },
        ],
    }
    assert (r["productos_sin_datos"], r["eliminados_con_stock"], r["en_sucursales_inactivas"]) == (1, 0, 0)
    assert r["fecha_calculo"] is None
    assert r["pagina"] == {"limite": 50, "siguiente_cursor": None, "total": 4}
    assert r["frescura"]["sucursales"][0]["stock_fecha"] == DOM.isoformat()


@pytest.mark.bd
def test_una_fila_es_atrasada_por_los_dias_habiles_de_su_sucursal(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "atraso", ("A", "B"))
    sabados = mundo.sucursal("norte", "Norte")
    cuentas.ejecutar("UPDATE abasto.sucursal SET dias_semana_atencion = '{1,2,3,4,5,6}'::smallint[] WHERE id = %(i)s", i=sabados)
    mundo.stock("A", VIE)
    mundo.stock("B", JUE)
    mundo.stock("A", VIE, sucursal=sabados)
    mundo.stock("B", SAB, sucursal=sabados)
    r = mundo.ver()
    assert {(f["codigo"], f["sucursal"]): f["atrasado"] for f in r["datos"]} == {
        ("A", "Centro"): False,
        ("B", "Centro"): True,
        ("A", "Norte"): True,
        ("B", "Norte"): False,
    }
    totales = r["totales"]
    assert (totales["atrasadas"], totales["fecha_min"], totales["fecha_max"]) == (2, JUE.isoformat(), VIE.isoformat())
    cuentas.fijar_configuracion("aviso_datos_antiguos_dias_habiles", 2)
    assert mundo.ver()["totales"]["atrasadas"] == 0


@pytest.mark.bd
def test_se_marcan_las_ventas_posteriores_a_la_foto(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "posteriores", ("A", "B", "C"))
    norte = mundo.sucursal("norte", "Norte")
    for codigo in ("A", "B"):
        mundo.stock(codigo, VIE)
    mundo.venta("A", VIE)  # el mismo día de la foto no es posterior
    mundo.venta("B", SAB)
    mundo.venta("A", SAB, norte)  # de otra sucursal: no marca la fila de Centro
    mundo.venta("C", SAB)  # sin foto
    marcas = {k: f["con_ventas_posteriores"] for k, f in mundo.filas().items()}
    assert marcas == {("A", "Centro"): False, ("B", "Centro"): True, ("C", "Centro"): False, ("A", "Norte"): False}


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-110.CA3")
def test_reservado_es_el_del_motor_con_corte_hoy(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    codigos = ("IGUAL", "VIEJO", "FUTURO", "SINFOTO", "ULTIMO", "CERO")
    mundo = _Mundo(cuentas, monkeypatch, "reservado", codigos)
    mundo.stock("IGUAL", VIE)
    mundo.reservado("IGUAL", VIE, "2.5")
    mundo.reservado("VIEJO", MIE, 9)  # anterior a la última foto: ya no vale
    mundo.stock("VIEJO", VIE)
    mundo.stock("FUTURO", VIE)
    mundo.reservado("FUTURO", date(2026, 11, 24), 9)  # posterior a hoy
    mundo.venta("SINFOTO", VIE)
    mundo.reservado("SINFOTO", JUE, 4)
    mundo.stock("ULTIMO", JUE)
    mundo.reservado("ULTIMO", VIE, 1)
    mundo.reservado("ULTIMO", DOM, 6)  # con fecha distinta de la foto: se muestra la suya
    mundo.stock("CERO", VIE)
    mundo.reservado("CERO", VIE, 0)
    filas = {f["codigo"]: f for f in mundo.ver()["datos"]}
    assert {c: (f["reservado"], f["reservado_fecha"]) for c, f in filas.items()} == {
        "IGUAL": (2.5, VIE.isoformat()),
        "VIEJO": (None, None),
        "FUTURO": (None, None),
        "SINFOTO": (4, JUE.isoformat()),
        "ULTIMO": (6, DOM.isoformat()),
        "CERO": (0, VIE.isoformat()),
    }
    del_motor = mundo.en_sesion(lambda sesion: motor_entrada._comprometidos(sesion, LUN))  # noqa: SLF001
    de_la_vista = {(f["producto_id"], f["sucursal_id"]): f["reservado"] for f in filas.values() if f["reservado"] is not None}
    assert de_la_vista == del_motor
    (unidad,) = mundo.ver()["totales"]["por_unidad"]
    assert (unidad["reservado"], unidad["filas_con_reservado"], unidad["filas"]) == (12.5, 4, 6)


@pytest.mark.bd
@pytest.mark.criterio("RF-COM-023")
def test_en_camino_recibido_y_saliente_cuadran_con_el_calculo(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "transito", ("A", "SINFOTO"))
    norte = mundo.sucursal("norte", "Norte")
    mundo.stock("A", VIE, 10)
    mundo.venta("A", VIE, norte)  # Norte: sin foto
    mundo.venta("SINFOTO", VIE)

    for codigo in ("A", "SINFOTO"):
        mundo.orden(codigo, 100)  # enviada: 100 en camino
        parcial = mundo.orden(codigo, 50)
        mundo.recepcion(parcial, codigo, VIE, 5)  # el día de la foto: ya está en el stock
        mundo.recepcion(parcial, codigo, SAB, 7)  # después de la foto
        cuentas.ejecutar("UPDATE abasto.orden_compra SET estado = 'recepcion_parcial' WHERE id = %(o)s", o=parcial[0])
        mundo.orden(codigo, 999, estado="borrador")
        # Traslados hacia Centro: aprobado, en preparación, enviado con recepciones antes y después de la foto, y recibido.
        mundo.traslado(codigo, norte, mundo.centro, ("aprobado",), 3)
        mundo.traslado(codigo, norte, mundo.centro, ("aprobado", "en_preparacion"), 4)
        mundo.traslado(
            codigo,
            norte,
            mundo.centro,
            ("aprobado", "enviado", "recibido_parcial"),
            20,
            recibida=6,
            fecha_envio=JUE,
            recepciones=((JUE, 2), (DOM, 4)),
        )
        mundo.traslado(
            codigo, norte, mundo.centro, ("aprobado", "enviado", "recibido"), 8, 8, fecha_envio=SAB, recepciones=((DOM, 8),)
        )
        mundo.traslado(codigo, norte, mundo.centro, (), 999)  # borrador
        # Desde Centro: aprobado, despachado antes de la foto y despachado después.
        mundo.traslado(codigo, mundo.centro, norte, ("aprobado",), 11)
        mundo.traslado(codigo, mundo.centro, norte, ("aprobado", "enviado"), 13, fecha_envio=JUE)
        mundo.traslado(codigo, mundo.centro, norte, ("aprobado", "enviado"), 17, fecha_envio=SAB)

    filas = mundo.filas()
    a = filas[("A", "Centro")]
    # Órdenes: 100 + (50 - 12). Traslados: 3 + 4 + (20 - 6).
    assert (a["en_camino"], a["recibido_despues"], a["sale_en_traslado"]) == (159, 7 + 4 + 8, 11 + 17)
    assert a["stock"] == 10  # Abasto no suma ni resta nada al stock
    sin = filas[("SINFOTO", "Centro")]
    # Sin foto: lo recibido no aparece como en camino ni como recibido después, y solo sale lo que aún no se despacha.
    assert (sin["en_camino"], sin["recibido_despues"], sin["sale_en_traslado"]) == (159, None, 11)
    norte_a = filas[("A", "Norte")]
    assert (norte_a["en_camino"], norte_a["recibido_despues"], norte_a["sale_en_traslado"]) == (11 + 13 + 17, None, 3 + 4)

    async def del_calculo(sesion: Any) -> dict[tuple[str, str], tuple[float, float]]:
        items = await sesion.execute(servicio._ITEMS)  # noqa: SLF001 -- la foto de entrada del cálculo
        return {(str(f.producto_id), str(f.sucursal_id)): (float(f.transito), float(f.saliente)) for f in items}

    calculo = mundo.en_sesion(del_calculo)
    assert len(calculo) == len(filas)
    for (codigo, sucursal), f in filas.items():
        transito, saliente = calculo[(f["producto_id"], f["sucursal_id"])]
        if f["fecha_stock"] is not None:
            assert (f["en_camino"] + f["recibido_despues"], f["sale_en_traslado"]) == (transito, saliente), (codigo, sucursal)
    # El cálculo, sin foto, cuenta como tránsito todo lo recibido alguna vez: la vista no.
    assert calculo[(sin["producto_id"], sin["sucursal_id"])] == (159 + 12 + 14, 11 + 13 + 17)
    por_unidad = mundo.ver(sucursal_id=str(mundo.centro))["totales"]["por_unidad"]
    assert [(u["en_camino"], u["recibido_despues"], u["sale_en_traslado"]) for u in por_unidad] == [(318, 19, 39)]


@pytest.mark.bd
def test_gratis_muestra_la_foto_antigua(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "gratis", ("A",), plan="gratis")
    mundo.stock("A", date(2026, 1, 5), 9)
    (fila,) = mundo.ver()["datos"]
    assert (fila["stock"], fila["fecha_stock"], fila["atrasado"]) == (9, "2026-01-05", True)


# --- Totales, filtros, orden y cursor ---------------------------------------------------------------------------------------


def _surtido(cuentas: Any, monkeypatch: pytest.MonkeyPatch, nombre: str) -> tuple[_Mundo, UUID]:
    """Dos sucursales y productos en cada situación: C0 en cero, N1 negativo, V1 atrasado, S1 sin dato, y dos con stock."""
    mundo = _Mundo(cuentas, monkeypatch, nombre, ("C0", "N1", "V1", "S1", "M1", "U1"))
    norte = mundo.sucursal("norte", "Norte")
    mundo.cambiar("M1", unidad_base="metro", descripcion="Cable rojo")
    mundo.cambiar("C0", descripcion="Cable azul")
    mundo.cambiar("U1", descripcion=None)
    for sucursal in (mundo.centro, norte):
        mundo.stock("C0", DOM, 0, sucursal)
        mundo.stock("N1", DOM, "-2.5", sucursal)
        mundo.stock("V1", MAR, 4, sucursal)
        mundo.venta("S1", DOM, sucursal)
        mundo.stock("M1", DOM, "0.1111", sucursal)
        mundo.stock("U1", DOM, 7, sucursal)
        mundo.reservado("U1", DOM, 2, sucursal)
        mundo.orden("M1", "0.3333", sucursal=sucursal)
    return mundo, norte


@pytest.mark.bd
def test_los_totales_son_de_todo_el_filtro_y_el_cursor_no_repite_ni_salta(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo, _norte = _surtido(cuentas, monkeypatch, "paginas")
    todo = mundo.ver()
    assert len(todo["datos"]) == todo["pagina"]["total"] == 12
    totales = todo["totales"]
    assert {k: totales[k] for k in ("filas", "productos", "en_cero", "negativos", "atrasadas", "sin_dato")} == {
        "filas": 12,
        "productos": 6,
        "en_cero": 2,
        "negativos": 2,
        "atrasadas": 2,
        "sin_dato": 2,
    }
    assert (totales["fecha_min"], totales["fecha_max"]) == (MAR.isoformat(), MAR.isoformat())
    assert totales["por_unidad"] == [
        {
            "unidad": "metro",
            "filas": 2,
            "stock": 0.2222,
            "reservado": None,
            "filas_con_reservado": 0,
            "en_camino": 0.6666,
            "recibido_despues": 0,
            "sale_en_traslado": 0,
        },
        {
            "unidad": "unidad",
            "filas": 10,
            "stock": 17,
            "reservado": 4,
            "filas_con_reservado": 2,
            "en_camino": 0,
            "recibido_despues": 0,
            "sale_en_traslado": 0,
        },
    ]
    clave: dict[str, Callable[[Any], str]] = {
        "codigo": lambda f: f["codigo"],
        "descripcion": lambda f: f["descripcion"] or "",
        "fecha_stock": lambda f: f["fecha_stock"] or "",
    }
    for orden, valor in clave.items():
        for signo in ("", "-"):
            paginas = _recorrer(mundo, 5, orden=signo + orden)
            filas = [f for p in paginas for f in p["datos"]]
            assert [len(p["datos"]) for p in paginas] == [5, 5, 2], signo + orden
            assert len({(f["producto_id"], f["sucursal_id"]) for f in filas}) == 12, signo + orden
            assert paginas[0]["totales"] == totales
            valores = [valor(f) for f in filas]
            assert valores == sorted(valores, reverse=signo == "-"), signo + orden
    assert [f["codigo"] for f in todo["datos"]] == sorted(f["codigo"] for f in todo["datos"])  # por defecto, el código


@pytest.mark.bd
def test_cada_filtro_y_sus_combinaciones(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo, norte = _surtido(cuentas, monkeypatch, "filtros")

    def codigos(**parametros: Any) -> list[tuple[str, str]]:
        r = mundo.ver(**parametros)
        pares = [(f["codigo"], f["sucursal"]) for f in r["datos"]]
        assert r["pagina"]["total"] == r["totales"]["filas"] == len(pares)
        return sorted(pares)

    def en_las_dos(*cuales: str) -> list[tuple[str, str]]:
        return sorted((c, s) for c in cuales for s in ("Centro", "Norte"))

    assert codigos(situacion="cero") == en_las_dos("C0")
    assert codigos(situacion="negativo") == en_las_dos("N1")
    assert codigos(situacion="atrasado") == en_las_dos("V1")
    assert codigos(situacion="sin_dato") == en_las_dos("S1")
    # Las casillas se combinan con "o"...
    assert codigos(situacion="cero,negativo") == en_las_dos("C0", "N1")
    assert codigos(situacion="sin_dato,atrasado,cero") == en_las_dos("C0", "S1", "V1")
    # ...y el resto con "y".
    assert codigos(situacion="cero,negativo", sucursal_id=str(norte)) == [("C0", "Norte"), ("N1", "Norte")]
    assert codigos(q="cable") == en_las_dos("C0", "M1")  # por nombre
    assert codigos(q="v1") == en_las_dos("V1")  # por código
    assert codigos(q="cable", situacion="cero", sucursal_id=str(mundo.centro)) == [("C0", "Centro")]
    assert codigos(q="no está") == []
    nulo = cuentas.cliente.get(RUTA, params={"q": "a\x00b"}, headers=mundo.cab)
    assert (nulo.status_code, nulo.json()["error"]["codigo"]) == (422, "VALIDACION")
    assert codigos(sucursal_id=f"{norte},{mundo.centro}") == codigos()

    solo = mundo.ver(sucursal_id=str(norte), situacion="negativo")
    assert [s["sucursal"] for s in solo["frescura"]["sucursales"]] == ["Norte"]
    assert solo["totales"]["productos"] == 1
    assert [(u["unidad"], u["stock"]) for u in solo["totales"]["por_unidad"]] == [("unidad", -2.5)]
    vacio = mundo.ver(q="no está")
    assert vacio["totales"] == {
        "filas": 0,
        "productos": 0,
        "en_cero": 0,
        "negativos": 0,
        "atrasadas": 0,
        "sin_dato": 0,
        "fecha_min": None,
        "fecha_max": None,
        "por_unidad": [],
    }


@pytest.mark.bd
def test_los_parametros_malos_se_rechazan_y_un_cursor_de_otro_filtro_no_sirve(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    mundo, norte = _surtido(cuentas, monkeypatch, "malos")

    def pedir(**parametros: Any) -> tuple[int, str, list[str]]:
        r = cuentas.cliente.get(RUTA, params=parametros, headers=mundo.cab)
        error = r.json().get("error", {})
        return r.status_code, error.get("codigo"), [c["campo"] for c in error.get("campos") or []]

    malos: list[tuple[str, str]] = [
        ("situacion", "otra"),
        ("situacion", ""),
        ("situacion", "cero,"),
        ("q", "a"),
        ("orden", "stock"),
        ("limite", "501"),
        ("sucursal_id", "norte"),
        ("desconocido", "1"),
    ]
    for nombre, valor in malos:
        assert pedir(**{nombre: valor}) == (422, "VALIDACION", [nombre]), (nombre, valor)
    assert pedir(situacion="otra", q="a") == (422, "VALIDACION", ["q", "situacion"])
    assert pedir(sucursal_id=str(uuid4()))[:2] == (404, "NO_ENCONTRADO")

    cursor = mundo.ver(limite=1, situacion="cero,negativo")["pagina"]["siguiente_cursor"]
    mismo = mundo.ver(limite=1, situacion="negativo,cero", cursor=cursor)  # el orden de las casillas no importa
    assert len(mismo["datos"]) == 1
    otros: list[dict[str, str]] = [
        {},
        {"situacion": "cero"},
        {"situacion": "cero,negativo", "sucursal_id": str(norte)},
        {"situacion": "cero,negativo", "orden": "-codigo"},
        {"situacion": "cero,negativo", "q": "cable"},
    ]
    for otro in otros:
        assert pedir(cursor=cursor, **otro)[:2] == (422, "CURSOR_INVALIDO"), otro


# --- Lo que no se muestra, permisos y la foto única ------------------------------------------------------------------------


@pytest.mark.bd
def test_eliminados_e_inactivas_se_excluyen_y_se_cuentan(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    codigos = ("A", "BORRADO", "BORRADOSIN", "SOLOVIEJA", "NADA", "NADA2")
    mundo = _Mundo(cuentas, monkeypatch, "excluidos", codigos)
    norte = mundo.sucursal("norte", "Norte")
    cerrada = mundo.sucursal("cerrada", "Cerrada")
    mundo.stock("A", DOM)
    mundo.stock("A", DOM, sucursal=norte)
    mundo.stock("A", DOM, sucursal=cerrada)
    mundo.venta("SOLOVIEJA", DOM, cerrada)
    mundo.stock("BORRADO", DOM)
    mundo.stock("BORRADO", JUE)
    mundo.stock("BORRADO", DOM, sucursal=norte)
    mundo.stock("BORRADO", DOM, sucursal=cerrada)
    mundo.venta("BORRADOSIN", DOM)  # sin stock: no se cuenta como eliminado con stock
    cuentas.ejecutar("UPDATE abasto.sucursal SET activa = false WHERE id = %(i)s", i=cerrada)
    for codigo in ("BORRADO", "BORRADOSIN"):
        cuentas.ejecutar("UPDATE abasto.producto SET eliminado_en = now() WHERE id = %(p)s", p=mundo.productos[codigo])
    r = mundo.ver()
    assert {(f["codigo"], f["sucursal"]) for f in r["datos"]} == {
        ("A", "Centro"),
        ("A", "Norte"),
    }
    assert (r["eliminados_con_stock"], r["productos_sin_datos"], r["en_sucursales_inactivas"]) == (1, 2, 2)
    assert r["totales"]["filas"] == 2
    # Los conteos de lo que no se muestra no dependen de la búsqueda; los eliminados, de las sucursales elegidas.
    solo = mundo.ver(q="nada", sucursal_id=str(norte))
    assert (solo["eliminados_con_stock"], solo["productos_sin_datos"], solo["en_sucursales_inactivas"]) == (1, 2, 2)
    inactiva = cuentas.cliente.get(RUTA, params={"sucursal_id": str(cerrada)}, headers=mundo.cab)
    assert (inactiva.status_code, inactiva.json()["error"]["codigo"]) == (404, "NO_ENCONTRADO")


@pytest.mark.bd
def test_el_encargado_solo_ve_sus_sucursales(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "encargado", ("A", "RESERVADA", "NADA", "BORRADO"))
    secreta = mundo.sucursal("sur", "Bodega Sur Reservada")
    cerrada = mundo.sucursal("cerrada", "Cerrada")
    mundo.stock("A", DOM, 1)
    mundo.stock("A", DOM, "999.5", secreta)
    mundo.stock("RESERVADA", DOM, "999.5", secreta)
    mundo.stock("A", DOM, "999.5", cerrada)
    mundo.stock("BORRADO", DOM, "999.5", secreta)
    mundo.reservado("A", DOM, "888.5", secreta)
    mundo.orden("A", "777.5", sucursal=secreta)
    mundo.traslado("A", secreta, mundo.centro, ("aprobado",), 3)  # viene a la suya: lo ve como en camino
    cuentas.ejecutar("UPDATE abasto.sucursal SET activa = false WHERE id = %(i)s", i=cerrada)
    cuentas.ejecutar("UPDATE abasto.producto SET eliminado_en = now() WHERE id = %(p)s", p=mundo.productos["BORRADO"])
    persona = cuentas.persona("encargado.local@abasto.test")
    cuentas.miembro(mundo.empresa, persona, "encargado_sucursal", [mundo.centro])
    cab = cuentas.cabeceras(persona, mundo.empresa)
    r = cuentas.cliente.get(RUTA, headers=cab)
    cuerpo = _ok(r)
    assert [(f["codigo"], f["sucursal"], f["stock"], f["en_camino"], f["reservado"]) for f in cuerpo["datos"]] == [
        ("A", "Centro", 1, 3, None)
    ]
    assert (cuerpo["totales"]["filas"], cuerpo["pagina"]["total"]) == (1, 1)
    assert cuerpo["totales"]["por_unidad"][0]["stock"] == 1
    # Para él, un producto con datos solo en otra sucursal no tiene ninguno.
    assert (cuerpo["productos_sin_datos"], cuerpo["eliminados_con_stock"], cuerpo["en_sucursales_inactivas"]) == (2, 0, 0)
    for oculto in ("Reservada", str(secreta), str(cerrada), "999.5", "888.5", "777.5"):
        assert oculto not in r.text
    for ajena in (secreta, cerrada, uuid4()):
        malo = cuentas.cliente.get(RUTA, params={"sucursal_id": f"{mundo.centro},{ajena}"}, headers=cab)
        assert (malo.status_code, malo.json()["error"]["codigo"]) == (404, "NO_ENCONTRADO"), malo.text
    sin = cuentas.persona("encargado.sin@abasto.test")
    cuentas.miembro(mundo.empresa, sin, "encargado_sucursal", [])
    nada = mundo.ver(cab=cuentas.cabeceras(sin, mundo.empresa))
    assert (nada["datos"], nada["totales"]["filas"], nada["frescura"]["sucursales"]) == ([], 0, [])


@pytest.mark.bd
def test_la_fecha_del_calculo_es_la_de_la_ultima_corrida(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "corrida", ("A",))
    for corte, creada in ((JUE, "2026-11-20 08:00-03"), (MIE, "2026-11-21 08:00-03")):
        cuentas.ejecutar(
            "INSERT INTO abasto.corrida_motor (empresa_id, fecha_corte, dias_ventana, nivel_servicio, dias_recientes, "
            "dias_cobertura, creado_en) VALUES (%(e)s, %(f)s, 90, 0.95, 28, 14, %(c)s)",
            e=mundo.empresa,
            f=corte,
            c=creada,
        )
    assert mundo.ver()["fecha_calculo"] == MIE.isoformat()


@pytest.mark.bd
def test_una_carga_a_mitad_de_la_solicitud_no_descuadra_filas_y_totales(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "foto", ("A", "B"))
    mundo.stock("A", VIE, 5)
    real = motor_entrada.calendarios
    cargas: list[str] = []

    async def con_una_carga_entre_medio(sesion: Any) -> Any:
        if not cargas:  # otra conexión confirma datos después de la primera sentencia de la solicitud
            cargas.append("hecha")
            mundo.stock("A", DOM, 50)
            mundo.stock("B", DOM, 60)
        return await real(sesion)

    monkeypatch.setattr(modulo_frescura, "calendarios", con_una_carga_entre_medio)
    r = mundo.ver()
    assert cargas == ["hecha"]
    assert [(f["codigo"], f["stock"]) for f in r["datos"]] == [("A", 5)]
    assert (r["totales"]["filas"], r["totales"]["por_unidad"][0]["stock"]) == (1, 5)
    assert r["frescura"]["sucursales"][0]["stock_fecha"] == VIE.isoformat()
    assert mundo.ver()["totales"]["por_unidad"][0]["stock"] == 110


def _nodos(plan: dict[str, Any]) -> list[dict[str, Any]]:
    return [plan, *(n for hijo in plan.get("Plans", []) for n in _nodos(hijo))]


def _sentencias(pedir: Callable[[], Any]) -> list[tuple[str, Any]]:
    """Las sentencias, con sus parámetros, que manda a la base lo que haga `pedir`."""
    enviadas: list[tuple[str, Any]] = []

    def anotar(_con: Any, _cursor: Any, sql: str, parametros: Any, *_: Any) -> None:
        enviadas.append((sql, parametros))

    event.listen(Engine, "before_cursor_execute", anotar)
    try:
        pedir()
    finally:
        event.remove(Engine, "before_cursor_execute", anotar)
    return enviadas


def _plan(mundo: _Mundo, sentencia: tuple[str, Any]) -> list[dict[str, Any]]:
    """Los nodos del plan ejecutado de una sentencia, con la RLS del Administrador."""

    async def explicar(sesion: Any) -> Any:
        conexion = await sesion.connection()
        sql, parametros = sentencia
        return (await conexion.exec_driver_sql("EXPLAIN (ANALYZE, FORMAT JSON) " + sql, parametros)).scalar_one()

    return _nodos(mundo.en_sesion(explicar)[0]["Plan"])


def _vueltas(nodos: list[dict[str, Any]], tabla: str) -> int:
    """Cuántas veces se leyó esa tabla en total."""
    return sum(int(n["Actual Loops"]) for n in nodos if n.get("Relation Name") == tabla)


PRODUCTOS_A_ESCALA = 200
ORDENES_POR_SUCURSAL = 6


def _a_escala(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> tuple[_Mundo, UUID]:
    """200 productos en dos sucursales, todos con foto, ventas y varias órdenes recibidas en parte por par."""
    codigos = tuple(f"P{i:03d}" for i in range(PRODUCTOS_A_ESCALA))
    mundo = _Mundo(cuentas, monkeypatch, "costo", codigos)
    norte = mundo.sucursal("norte", "Norte")
    sentencias = (
        "INSERT INTO abasto.venta (empresa_id, sucursal_id, producto_id, fecha, cantidad, creado_en) "
        "SELECT empresa_id, %(s)s, id, DATE '2026-11-20' - d, 1, TIMESTAMPTZ '2026-11-22 09:00-03' "
        "FROM abasto.producto, generate_series(0, 19) d WHERE empresa_id = %(e)s",
        "INSERT INTO abasto.foto_stock (empresa_id, sucursal_id, producto_id, fecha_datos, stock_fisico) "
        "SELECT empresa_id, %(s)s, id, DATE '2026-11-19', 5 FROM abasto.producto WHERE empresa_id = %(e)s",
        "INSERT INTO abasto.orden_compra (empresa_id, numero, proveedor_id, sucursal_destino_id, estado, medio_envio, "
        "fecha_envio, enviada_en) SELECT %(e)s, %(n)s + g, %(v)s, %(s)s, 'enviada', 'pdf', DATE '2026-11-17', now() "
        "FROM generate_series(1, %(o)s) g",
        "INSERT INTO abasto.orden_compra_linea (empresa_id, orden_compra_id, producto_id, cantidad, costo_unitario_clp) "
        "SELECT o.empresa_id, o.id, p.id, 10, 100 FROM abasto.orden_compra o JOIN abasto.producto p USING (empresa_id) "
        "WHERE o.empresa_id = %(e)s AND o.sucursal_destino_id = %(s)s",
        "INSERT INTO abasto.recepcion (empresa_id, orden_compra_id, sucursal_id, fecha_recepcion, origen) "
        "SELECT empresa_id, id, sucursal_destino_id, DATE '2026-11-21', 'marcada' FROM abasto.orden_compra "
        "WHERE empresa_id = %(e)s AND sucursal_destino_id = %(s)s",
        "INSERT INTO abasto.recepcion_linea (empresa_id, recepcion_id, orden_compra_linea_id, producto_id, cantidad) "
        "SELECT r.empresa_id, r.id, l.id, l.producto_id, 1 FROM abasto.recepcion r "
        "JOIN abasto.orden_compra_linea l USING (empresa_id, orden_compra_id) "
        "WHERE r.empresa_id = %(e)s AND r.sucursal_id = %(s)s",
    )
    for numero, sucursal in enumerate((mundo.centro, norte)):
        valores = {"e": mundo.empresa, "v": mundo.proveedor, "s": sucursal, "n": numero * 100, "o": ORDENES_POR_SUCURSAL}
        for sql in sentencias:
            cuentas.ejecutar(sql, **valores)
    mundo.traslado("P000", norte, mundo.centro, ("aprobado", "enviado", "recibido_parcial"), 20, 8, SAB, recepciones=((SAB, 8),))
    cuentas.ejecutar("ANALYZE")
    return mundo, norte


@pytest.mark.bd
def test_la_consulta_cara_corre_una_vez_y_su_costo_no_crece_con_ningun_filtro(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Con cada filtro, filas y totales salen de una sola sentencia, que no cruza los pares contra los movimientos uno por
    uno, no busca la foto en cada recepción y mira las ventas posteriores solo en las filas de la página."""
    mundo, norte = _a_escala(cuentas, monkeypatch)
    filtros: list[dict[str, Any]] = [
        {},
        {"sucursal_id": str(norte)},
        {"sucursal_id": f"{norte},{mundo.centro}"},
        {"q": "P00"},
        {"sucursal_id": str(norte), "q": "P007"},
        {"situacion": "atrasado"},
        {"sucursal_id": str(mundo.centro), "situacion": "cero,negativo,atrasado"},
        {"sucursal_id": str(norte), "orden": "-fecha_stock"},
    ]
    for filtro in filtros:
        respuesta: dict[str, Any] = {}

        def pedir() -> None:
            respuesta.update(mundo.ver(limite=5, **filtro))  # noqa: B023 -- se llama en esta misma vuelta

        enviadas = _sentencias(pedir)
        caras = [s for s in enviadas if "abasto.recepcion_linea" in s[0]]
        assert len(caras) == 1, (filtro, len(caras))
        pares = PRODUCTOS_A_ESCALA * len(respuesta["frescura"]["sucursales"])
        nodos = _plan(mundo, caras[0])
        cruces = [
            (n["Node Type"], n["Rows Removed by Join Filter"] * n["Actual Loops"])
            for n in nodos
            if n.get("Rows Removed by Join Filter", 0) * n["Actual Loops"] > 2 * pares
        ]
        assert not cruces, (filtro, cruces)
        assert _vueltas(nodos, "foto_stock") <= pares + 5, filtro  # una búsqueda por par
        assert _vueltas(nodos, "venta") <= 6, filtro  # solo las filas de la página
        de_ventas = [n for n in nodos if n.get("Relation Name") == "venta" and n["Actual Loops"]]
        assert all("producto_id" in n.get("Index Cond", "") for n in de_ventas), (filtro, de_ventas)


@pytest.mark.bd
@pytest.mark.parametrize(
    ("cargadas", "busquedas"),
    # Una por par para la última fecha, más una por sucursal; el mismo día, otra pasada por los productos de cada sucursal.
    [("2026-11-22 09:00-03", 2 * PRODUCTOS_A_ESCALA + 4), ("2026-11-20 18:00-03", 4 * PRODUCTOS_A_ESCALA + 4)],
    ids=["despues", "ese-dia"],
)
def test_la_frescura_solo_recorre_el_ultimo_dia_si_nada_se_cargo_despues(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch, cargadas: str, busquedas: int
) -> None:
    """Para saber si el último día quedó parcial basta la primera fila cargada después en cada sucursal; solo si no hay
    ninguna se miran los productos de ese día."""
    mundo, _norte = _a_escala(cuentas, monkeypatch)
    cuentas.ejecutar(
        "UPDATE abasto.venta SET creado_en = CAST(%(c)s AS timestamptz) WHERE empresa_id = %(e)s", c=cargadas, e=mundo.empresa
    )
    respuesta: dict[str, Any] = {}
    enviadas = _sentencias(lambda: respuesta.update(_ok(cuentas.cliente.get("/api/v1/datos/frescura", headers=mundo.cab))))
    parciales = {s["ventas_ultimo_dia_parcial"] for s in respuesta["sucursales"]}
    assert parciales == {cargadas.startswith("2026-11-20")}
    (de_ventas,) = [s for s in enviadas if "abasto.venta" in s[0] and "creado_en" in s[0]]
    assert _vueltas(_plan(mundo, de_ventas), "venta") <= busquedas


def _entran(nodo: dict[str, Any]) -> int:
    """Cuántas filas recibe un nodo del plan desde los que tiene debajo."""
    return sum(int(h["Actual Rows"] * h["Actual Loops"]) for h in nodo.get("Plans", []) if h["Parent Relationship"] == "Outer")


@pytest.mark.bd
def test_una_foto_muy_antigua_no_hace_agrupar_el_historial_de_los_demas_pares(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Un solo par con una foto de hace años adelanta la fecha desde la que se leen los movimientos, pero cada línea se
    descarta por la foto de su propio par antes de agrupar: solo ese par suma su historial."""
    mundo, _norte = _a_escala(cuentas, monkeypatch)
    dias = 5
    cuentas.ejecutar(
        "INSERT INTO abasto.recepcion (empresa_id, orden_compra_id, sucursal_id, fecha_recepcion, origen) "
        "SELECT empresa_id, id, sucursal_destino_id, DATE '2025-03-01' + g, 'marcada' "
        "FROM abasto.orden_compra, generate_series(1, %(d)s) g WHERE empresa_id = %(e)s",
        e=mundo.empresa,
        d=dias,
    )
    cuentas.ejecutar(
        "INSERT INTO abasto.recepcion_linea (empresa_id, recepcion_id, orden_compra_linea_id, producto_id, cantidad) "
        "SELECT r.empresa_id, r.id, l.id, l.producto_id, 0.01 FROM abasto.recepcion r "
        "JOIN abasto.orden_compra_linea l USING (empresa_id, orden_compra_id) "
        "WHERE r.empresa_id = %(e)s AND r.fecha_recepcion < DATE '2026-01-01'",
        e=mundo.empresa,
    )
    cuentas.ejecutar(
        "UPDATE abasto.foto_stock SET fecha_datos = DATE '2024-01-01' WHERE producto_id = %(p)s AND sucursal_id = %(s)s",
        p=mundo.productos["P001"],
        s=mundo.centro,
    )
    cuentas.ejecutar("ANALYZE")
    # El par antiguo suma lo recibido el 21-11 y todo su historial; los demás, solo lo posterior a su propia foto.
    (antigua,) = mundo.ver(q="P001", sucursal_id=str(mundo.centro))["datos"]
    assert antigua["recibido_despues"] == pytest.approx(ORDENES_POR_SUCURSAL * (1 + dias * 0.01))
    assert mundo.filas(q="P002")[("P002", "Centro")]["recibido_despues"] == ORDENES_POR_SUCURSAL

    enviadas = _sentencias(lambda: mundo.ver(limite=5))
    (cara,) = [s for s in enviadas if "abasto.recepcion_linea" in s[0]]
    nodos = _plan(mundo, cara)
    pares = 2 * PRODUCTOS_A_ESCALA
    lineas = pares * ORDENES_POR_SUCURSAL
    # Los pares, lo pendiente de cada orden, lo recibido después de cada foto, el historial del par antiguo y el traslado.
    cuentan = pares + 2 * lineas + ORDENES_POR_SUCURSAL * dias + 10
    assert lineas * dias > 2 * cuentan  # el historial que no cuenta es mucho más que todo lo que cuenta
    pesados = [(n["Node Type"], _entran(n)) for n in nodos if n["Node Type"] in ("Aggregate", "WindowAgg")]
    assert not [p for p in pesados if p[1] > cuentan], pesados
    cruces = [n["Node Type"] for n in nodos if n.get("Rows Removed by Join Filter", 0) * n["Actual Loops"] > 2 * pares]
    assert not cruces, cruces
