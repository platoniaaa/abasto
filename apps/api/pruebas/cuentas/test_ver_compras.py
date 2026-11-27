"""Las vistas de Compras (especificación del 26-11-2026, secciones 4, 5.3 y 6, tarea T7): `GET /compras`, `/compras/lineas`
y `/recepciones`.

Datos sintéticos. El día de hoy se fija en el 23-11-2026 y el mes en curso de los planes en noviembre: con el plan Gratis se ven
las órdenes abiertas y las cerradas desde el 01-09-2026.
"""

from collections.abc import Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import pytest
from sqlalchemy.dialects import postgresql

from abasto_api import planes
from abasto_api.compras import servicio, ver_compras
from abasto_api.esquemas.tipos import ZONA_SANTIAGO
from abasto_api.paginacion import ParametrosLista

COMPRAS, LINEAS, RECEPCIONES = "/api/v1/compras", "/api/v1/compras/lineas", "/api/v1/recepciones"
HOY = date(2026, 11, 23)
ENVIO = date(2026, 11, 3)
RECORTADO = "Incluye las órdenes abiertas y las cerradas desde el 01-09-2026. No es el total de un período."
FUERA_DEL_PLAN = "Ese período está fuera de los 3 meses que muestra tu plan. Tus datos siguen guardados."
ESTADOS = ("borrador", "por_aprobar", "aprobada", "enviada", "recepcion_parcial", "cerrada", "cerrada_con_faltante", "anulada")
# A los estados que no admite una OC nueva se llega pasando por sus transiciones (00 §6.1).
_CAMINOS = {
    "por_aprobar": ("borrador", ("por_aprobar",)),
    "aprobada": ("borrador", ("aprobada",)),
    "anulada": ("borrador", ("anulada",)),
    "cerrada_con_faltante": ("enviada", ("cerrada_con_faltante",)),
}


def _ok(r: Any, estado: int = 200) -> Any:
    assert r.status_code == estado, r.text
    return r.json() if r.content else None


class _Mundo:
    """Una empresa con su sucursal principal (`Centro`), dos proveedores y los productos pedidos."""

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
        self.proveedores = {n: self.proveedor_nuevo(n) for n in ("Aceros", "Maderas")}
        self.productos = {c: self.producto_nuevo(c) for c in codigos}
        self.numero = 0
        monkeypatch.setattr(servicio, "hoy", lambda: HOY)
        monkeypatch.setattr(planes, "inicio_del_mes", lambda ahora=None: datetime(2026, 11, 1, tzinfo=ZONA_SANTIAGO))

    def proveedor_nuevo(self, nombre: str) -> UUID:
        proveedor = uuid4()
        self.cuentas.ejecutar(
            "INSERT INTO abasto.proveedor (id, empresa_id, codigo, nombre, plazo_declarado_dias_corridos) "
            "VALUES (%(i)s, %(e)s, %(n)s, %(n)s, 5)",
            i=proveedor,
            e=self.empresa,
            n=nombre,
        )
        return proveedor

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

    def orden(
        self,
        lineas: Sequence[tuple[str, Any, Any]] = (("A", 10, 100),),
        estado: str = "enviada",
        proveedor: str = "Aceros",
        sucursal: UUID | None = None,
        enviada: date | None = ENVIO,
        creada: str = "2026-11-02 12:00-03",
        cerrada: str | None = None,
    ) -> UUID:
        """Una OC en `estado` con sus líneas `(código, cantidad, costo)`; el monto total es la suma de las líneas, como lo deja
        la aplicación."""
        orden = uuid4()
        self.numero += 1
        monto = sum((round(Decimal(str(q)) * Decimal(str(k)), 4) for _, q, k in lineas), Decimal(0))
        inicial, pasos = _CAMINOS.get(estado, (estado, ()))
        self.cuentas.ejecutar(
            "INSERT INTO abasto.orden_compra (id, empresa_id, numero, proveedor_id, sucursal_destino_id, estado, medio_envio, "
            "fecha_envio, creado_en, actualizado_en, cerrada_en, monto_total_clp) VALUES (%(i)s, %(e)s, %(n)s, %(v)s, %(s)s, "
            "%(t)s, 'pdf', %(f)s, %(c)s, %(c)s, %(x)s, %(m)s)",
            i=orden,
            e=self.empresa,
            n=self.numero,
            v=self.proveedores[proveedor],
            s=sucursal or self.centro,
            t=inicial,
            f=enviada,
            c=creada,
            x=cerrada,
            m=monto,
        )
        for paso in pasos:
            self.cuentas.ejecutar("UPDATE abasto.orden_compra SET estado = %(t)s WHERE id = %(o)s", t=paso, o=orden)
        for codigo, cantidad, costo in lineas:
            self.cuentas.ejecutar(
                "INSERT INTO abasto.orden_compra_linea (empresa_id, orden_compra_id, producto_id, cantidad, costo_unitario_clp) "
                "VALUES (%(e)s, %(o)s, %(p)s, %(q)s, %(k)s)",
                e=self.empresa,
                o=orden,
                p=self.productos[codigo],
                q=cantidad,
                k=costo,
            )
        return orden

    def linea(self, orden: UUID, codigo: str) -> UUID:
        valor: UUID = self.cuentas.valor(
            "SELECT id FROM abasto.orden_compra_linea WHERE orden_compra_id = %(o)s AND producto_id = %(p)s",
            o=orden,
            p=self.productos[codigo],
        )
        return valor

    def recibir(self, orden: UUID, fecha: date, cantidades: dict[str, Any], documento: str | None = None) -> Any:
        """La recepción por la ruta de siempre, `POST /recepciones`."""
        revision = self.cuentas.valor("SELECT revision FROM abasto.orden_compra WHERE id = %(o)s", o=orden)
        cuerpo = {
            "orden_compra_id": str(orden),
            "fecha_recepcion": fecha.isoformat(),
            "numero_documento": documento,
            "lineas": [{"linea_id": str(self.linea(orden, c)), "cantidad": q} for c, q in cantidades.items()],
        }
        cab = {**self.cuentas.cabeceras(self.admin, self.empresa), "If-Match": f'"{revision}"'}
        return _ok(self.cuentas.cliente.post(RECEPCIONES, json=cuerpo, headers=cab), 201)

    def ver(self, ruta: str = COMPRAS, cab: dict[str, str] | None = None, **parametros: Any) -> Any:
        return _ok(self.cuentas.cliente.get(ruta, params=parametros, headers=cab or self.cab))

    def numeros(self, ruta: str = COMPRAS, cab: dict[str, str] | None = None, **parametros: Any) -> list[int]:
        campo = "numero_oc" if ruta == RECEPCIONES else "numero"
        return sorted(f[campo] for f in self.ver(ruta, cab, **parametros)["datos"])

    def error(self, ruta: str, cab: dict[str, str] | None = None, **parametros: Any) -> tuple[int, str, list[str]]:
        r = self.cuentas.cliente.get(ruta, params=parametros, headers=cab or self.cab)
        error = r.json().get("error", {})
        return r.status_code, error.get("codigo"), [c["campo"] for c in error.get("campos") or []]


def _recorrer(mundo: _Mundo, ruta: str, limite: int, **parametros: Any) -> list[Any]:
    """Todas las páginas, siguiendo el cursor."""
    paginas = [mundo.ver(ruta, limite=limite, **parametros)]
    while paginas[-1]["pagina"]["siguiente_cursor"] is not None:
        cursor = paginas[-1]["pagina"]["siguiente_cursor"]
        paginas.append(mundo.ver(ruta, limite=limite, cursor=cursor, **parametros))
        assert len(paginas) < 50
    return paginas


# --- Qué es una compra -------------------------------------------------------------------------------------------------------


@pytest.mark.bd
def test_solo_las_ordenes_enviadas_son_compras_y_las_sin_enviar_se_cuentan(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "estados")
    for estado in ESTADOS:
        cerrada = "2026-11-10 12:00-03" if estado.startswith("cerrada") else None
        mundo.orden(estado=estado, cerrada=cerrada)
    r = mundo.ver()
    assert {(f["numero"], f["estado"], f["estado_texto"]) for f in r["datos"]} == {
        (4, "enviada", "Enviada"),
        (5, "recepcion_parcial", "Recepción parcial"),
        (6, "cerrada", "Cerrada"),
        (7, "cerrada_con_faltante", "Cerrada con faltante"),
    }
    assert r["sin_enviar"] == 3  # borrador, por aprobar y aprobada; la anulada no es nada
    assert r["totales"] == {"ordenes": 4, "monto_estimado_clp": 4000, "lineas_sin_costo": 0}
    assert r["pagina"]["total"] == 4
    assert mundo.numeros(LINEAS) == [4, 5, 6, 7]
    assert mundo.ver(LINEAS)["pagina"]["total"] == 4


@pytest.mark.bd
def test_cada_orden_muestra_sus_datos_y_el_monto_es_el_de_las_ordenes(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "montos", ("A", "B", "C"))
    una = mundo.orden((("A", "2.5", "1000.5"), ("B", 3, 0), ("C", 4, 250)))
    otra = mundo.orden((("B", 7, 0),), proveedor="Maderas", estado="cerrada", cerrada="2026-11-12 15:30-03")
    cuentas.ejecutar(
        "UPDATE abasto.orden_compra SET es_atrasada = true, proveedor_confirmada_en = now(), "
        "proveedor_fecha_entrega = '2026-11-28' WHERE id = %(o)s",
        o=una,
    )
    r = mundo.ver(orden="numero")
    primera, segunda = r["datos"]
    assert primera == {
        "orden_id": str(una),
        "numero": 1,
        "fecha": "2026-11-03",
        "proveedor": "Aceros",
        "sucursal": "Centro",
        "estado": "enviada",
        "estado_texto": "Enviada",
        "lineas": 3,
        "lineas_sin_costo": 1,
        "monto_estimado_clp": 3501.25,
        "es_atrasada": True,
        "entrega_confirmada": "2026-11-28",
        "cerrada_en": None,
    }
    assert (segunda["orden_id"], segunda["lineas"], segunda["lineas_sin_costo"], segunda["monto_estimado_clp"]) == (
        str(otra),
        1,
        1,
        0,
    )
    assert (segunda["cerrada_en"], segunda["entrega_confirmada"]) == ("2026-11-12T15:30:00-03:00", None)
    assert r["totales"] == {"ordenes": 2, "monto_estimado_clp": 3501.25, "lineas_sin_costo": 2}
    assert datetime.fromisoformat(r["consultado_en"]).utcoffset() is not None
    # El mismo monto que en Órdenes de compra.
    de_ordenes = {o["id"]: o["monto_total_clp"] for o in _ok(cuentas.cliente.get("/api/v1/ordenes", headers=mundo.cab))}
    assert {f["orden_id"]: f["monto_estimado_clp"] for f in r["datos"]} == {i: float(m) for i, m in de_ordenes.items()}

    lineas = mundo.ver(LINEAS, orden="codigo")
    filas = {(f["numero"], f["codigo"]): f for f in lineas["datos"]}
    assert filas[(1, "A")] == {
        "linea_id": str(mundo.linea(una, "A")),
        "orden_id": str(una),
        "numero": 1,
        "fecha": "2026-11-03",
        "proveedor": "Aceros",
        "sucursal": "Centro",
        "estado_texto": "Enviada",
        "producto_id": str(mundo.productos["A"]),
        "codigo": "A",
        "descripcion": "Producto A",
        "unidad": "unidad",
        "pedido": 2.5,
        "recibido": 0,
        "cancelado": 0,
        "pendiente": 2.5,
        "recibido_de_mas": 0,
        "costo_unitario_clp": 1000.5,
        "monto_estimado_clp": 2501.25,
    }
    # Costo 0: sin costo, no un monto de 0.
    assert (filas[(1, "B")]["costo_unitario_clp"], filas[(1, "B")]["monto_estimado_clp"]) == (None, None)
    assert (lineas["monto_estimado_clp"], lineas["lineas_sin_costo"]) == (3501.25, 2)


@pytest.mark.bd
def test_pedido_recibido_cancelado_pendiente_y_recibido_de_mas(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "cuadra", ("A", "B", "C", "M"))
    mundo.cambiar("M", unidad_base="metro")
    orden = mundo.orden((("A", 100, 10), ("B", 100, 10), ("C", 10, 10), ("M", "5.5", 10)))
    # A queda dentro de la tolerancia (se cancela el saldo), B parcial, C recibe de más.
    mundo.recibir(orden, date(2026, 11, 10), {"A": 96, "B": 40, "C": 12})
    r = mundo.ver(LINEAS, orden="codigo")
    cantidades = {
        f["codigo"]: (f["pedido"], f["recibido"], f["cancelado"], f["pendiente"], f["recibido_de_mas"]) for f in r["datos"]
    }
    assert cantidades == {
        "A": (100, 96, 4, 0, 0),
        "B": (100, 40, 0, 60, 0),
        "C": (10, 12, 0, 0, 2),
        "M": (5.5, 0, 0, 5.5, 0),
    }
    for pedido, recibido, cancelado, pendiente, de_mas in cantidades.values():
        assert pedido == recibido + cancelado + pendiente - de_mas
    assert r["totales"] == [
        {"unidad": "metro", "pedido": 5.5, "recibido": 0, "cancelado": 0, "pendiente": 5.5, "recibido_de_mas": 0},
        {"unidad": "unidad", "pedido": 210, "recibido": 148, "cancelado": 4, "pendiente": 60, "recibido_de_mas": 2},
    ]
    # El monto estimado incluye lo cancelado: es el de lo pedido.
    assert r["monto_estimado_clp"] == 2155
    assert mundo.ver()["datos"][0]["estado"] == "recepcion_parcial"


@pytest.mark.bd
def test_la_recepcion_sigue_igual_y_las_recepciones_se_listan(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "recibos", ("A", "B", "M"))
    mundo.cambiar("M", unidad_base="metro")
    orden = mundo.orden((("A", 10, 100), ("B", 10, 100), ("M", 10, 100)))
    assert mundo.recibir(orden, date(2026, 11, 5), {"A": 4, "M": "2.5"}, "G-1") == {
        "estado": "recepcion_parcial",
        "estado_texto": "Recepción parcial",
    }
    assert mundo.recibir(orden, date(2026, 11, 9), {"A": 6, "B": 10, "M": "7.5"}) == {
        "estado": "cerrada",
        "estado_texto": "Cerrada",
    }
    cuentas.ejecutar("UPDATE abasto.usuario SET nombre = 'Ana' WHERE id = %(i)s", i=mundo.admin.usuario_id)
    r = mundo.ver(RECEPCIONES)
    segunda, primera = r["datos"]
    assert primera == {
        "recepcion_id": primera["recepcion_id"],
        "fecha": "2026-11-05",
        "numero_documento": "G-1",
        "orden_id": str(orden),
        "numero_oc": 1,
        "proveedor": "Aceros",
        "sucursal": "Centro",
        "registrada_por": "Ana",
        "productos": 2,
        "coincidencias": [],
    }
    assert (segunda["fecha"], segunda["numero_documento"], segunda["productos"]) == ("2026-11-09", None, 3)
    assert (r["total_recepciones"], r["pagina"]["total"]) == (2, 2)
    assert datetime.fromisoformat(r["consultado_en"]).utcoffset() is not None
    assert [f["fecha"] for f in mundo.ver(RECEPCIONES, orden="fecha")["datos"]] == ["2026-11-05", "2026-11-09"]

    # Al buscar un producto: cuenta solo ese y agrega su cantidad y unidad.
    de_b = mundo.ver(RECEPCIONES, q="producto b")
    (fila,) = de_b["datos"]
    assert (fila["fecha"], fila["productos"], de_b["total_recepciones"], de_b["pagina"]["total"]) == ("2026-11-09", 1, 1, 1)
    assert fila["coincidencias"] == [
        {"producto_id": str(mundo.productos["B"]), "codigo": "B", "unidad": "unidad", "cantidad": 10}
    ]
    # Varios productos calzan: uno por uno, sin sumar entre ellos.
    varios = mundo.ver(RECEPCIONES, q="Producto", orden="fecha")["datos"]
    assert [(f["productos"], [(c["codigo"], c["unidad"], c["cantidad"]) for c in f["coincidencias"]]) for f in varios] == [
        (2, [("A", "unidad", 4), ("M", "metro", 2.5)]),
        (3, [("A", "unidad", 6), ("B", "unidad", 10), ("M", "metro", 7.5)]),
    ]
    nada = mundo.ver(RECEPCIONES, q="no existe")
    assert (nada["datos"], nada["total_recepciones"], nada["pagina"]["total"]) == ([], 0, 0)


# --- Fechas ------------------------------------------------------------------------------------------------------------------


@pytest.mark.bd
def test_sin_fecha_de_envio_vale_el_dia_de_creacion_en_santiago(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "santiago")
    mundo.orden(enviada=None, creada="2026-11-02 01:30+00")  # en Santiago todavía es el 1
    mundo.orden(enviada=date(2026, 11, 2))
    assert {f["numero"]: f["fecha"] for f in mundo.ver()["datos"]} == {1: "2026-11-01", 2: "2026-11-02"}
    assert {f["numero"]: f["fecha"] for f in mundo.ver(LINEAS)["datos"]} == {1: "2026-11-01", 2: "2026-11-02"}
    for ruta in (COMPRAS, LINEAS):
        assert mundo.numeros(ruta, fecha_hasta="2026-11-01") == [1]
        assert mundo.numeros(ruta, fecha_desde="2026-11-02") == [2]
        assert mundo.numeros(ruta, fecha_desde="2026-11-01", fecha_hasta="2026-11-02") == [1, 2]
    assert mundo.ver(fecha_hasta="2026-11-01")["totales"]["ordenes"] == 1


# --- Filtros -----------------------------------------------------------------------------------------------------------------


@pytest.mark.bd
def test_cada_filtro_y_su_combinacion_cambia_filas_y_totales(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "filtros", ("CLAVO", "TABLA"))
    norte = mundo.sucursal("norte", "Norte")
    mundo.orden((("CLAVO", 1, 100),), enviada=date(2026, 10, 1))  # 1: Aceros, Centro, enviada
    mundo.orden((("TABLA", 2, 100),), proveedor="Maderas", sucursal=norte, estado="recepcion_parcial")  # 2
    cerrada = "2026-11-10 12:00-03"
    mundo.orden((("CLAVO", 4, 100), ("TABLA", 8, 100)), sucursal=norte, estado="cerrada", cerrada=cerrada)  # 3
    mundo.orden(estado="borrador", sucursal=norte, lineas=(("CLAVO", 1, 1),))  # 4
    aceros, maderas = (str(mundo.proveedores[n]) for n in ("Aceros", "Maderas"))
    casos: list[tuple[dict[str, Any], list[int], int]] = [
        ({"proveedor_id": aceros}, [1, 3], 1300),
        ({"proveedor_id": f"{aceros},{maderas}"}, [1, 2, 3], 1500),
        ({"sucursal_id": str(norte)}, [2, 3], 1400),
        ({"sucursal_id": f"{norte},{mundo.centro}"}, [1, 2, 3], 1500),
        ({"estado": "enviada,cerrada"}, [1, 3], 1300),
        ({"fecha_desde": "2026-11-01"}, [2, 3], 1400),
        ({"fecha_hasta": "2026-10-31"}, [1], 100),
        ({"proveedor_id": aceros, "sucursal_id": str(norte), "estado": "cerrada"}, [3], 1200),
        ({"estado": "cerrada_con_faltante"}, [], 0),
    ]
    for parametros, numeros, monto in casos:
        r = mundo.ver(**parametros)
        assert sorted(f["numero"] for f in r["datos"]) == numeros, parametros
        assert (r["totales"]["ordenes"], r["totales"]["monto_estimado_clp"], r["pagina"]["total"]) == (
            len(numeros),
            monto,
            len(numeros),
        ), parametros
        lineas = mundo.ver(LINEAS, **parametros)
        assert sorted({f["numero"] for f in lineas["datos"]}) == numeros, parametros
        assert lineas["monto_estimado_clp"] == monto, parametros
    # En Órdenes se busca por número o proveedor; en Productos pedidos, por producto.
    assert mundo.numeros(q="made") == [2]
    for _ in range(5, 13):
        mundo.orden((("TABLA", 1, 1),))
    assert mundo.numeros(q="12") == [12]
    # Las órdenes del 1 al 9 se buscan por su número exacto: «2» no trae la 12.
    assert mundo.numeros(q="2") == [2]
    assert mundo.numeros(q=" 7 ") == [7]
    assert mundo.error(COMPRAS, q="a")[0] == 422
    assert mundo.numeros(LINEAS, q="clav") == [1, 3]
    assert mundo.ver(LINEAS, q="producto clavo")["totales"][0]["pedido"] == 5
    assert mundo.numeros(LINEAS, q="Aceros") == []
    assert mundo.numeros(q="producto") == []
    # El conteo de órdenes sin enviar sigue a la sucursal elegida.
    assert (mundo.ver()["sin_enviar"], mundo.ver(sucursal_id=str(norte))["sin_enviar"]) == (1, 1)
    assert mundo.ver(sucursal_id=str(mundo.centro))["sin_enviar"] == 0


@pytest.mark.bd
def test_filtros_de_las_recepciones(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "recfiltros")
    norte = mundo.sucursal("norte", "Norte")
    una = mundo.orden((("A", 10, 1),), enviada=date(2026, 10, 1))
    otra = mundo.orden((("B", 10, 1),), proveedor="Maderas", sucursal=norte)
    mundo.recibir(una, date(2026, 10, 5), {"A": 1})
    mundo.recibir(otra, date(2026, 11, 5), {"B": 1})
    aceros = str(mundo.proveedores["Aceros"])
    casos: list[tuple[dict[str, Any], list[int]]] = [
        ({"proveedor_id": aceros}, [1]),
        ({"sucursal_id": str(norte)}, [2]),
        ({"fecha_desde": "2026-11-01"}, [2]),
        ({"fecha_hasta": "2026-10-05"}, [1]),
        ({"fecha_desde": "2026-10-05", "fecha_hasta": "2026-11-05"}, [1, 2]),
        ({"q": "producto b", "proveedor_id": aceros}, []),
        ({"q": "producto b", "sucursal_id": str(norte)}, [2]),
    ]
    for parametros, numeros in casos:
        r = mundo.ver(RECEPCIONES, **parametros)
        assert sorted(f["numero_oc"] for f in r["datos"]) == numeros, parametros
        assert r["total_recepciones"] == len(numeros), parametros


@pytest.mark.bd
def test_productos_eliminados_y_sucursales_inactivas_siguen_en_las_compras(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "cerradas")
    cerrada = mundo.sucursal("cerrada", "Cerrada")
    orden = mundo.orden(sucursal=cerrada)
    mundo.recibir(orden, date(2026, 11, 5), {"A": 1})
    cuentas.ejecutar("UPDATE abasto.sucursal SET activa = false WHERE id = %(i)s", i=cerrada)
    cuentas.ejecutar("UPDATE abasto.producto SET eliminado_en = now() WHERE id = %(i)s", i=mundo.productos["A"])
    for ruta in (COMPRAS, LINEAS, RECEPCIONES):
        assert mundo.numeros(ruta) == [1]
        # Una sucursal inactiva no se puede pedir (2.1).
        assert mundo.error(ruta, sucursal_id=str(cerrada))[:2] == (404, "NO_ENCONTRADO")


# --- Páginas -----------------------------------------------------------------------------------------------------------------


@pytest.mark.bd
def test_las_paginas_no_repiten_ni_saltan_y_cada_una_trae_los_totales(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "paginas", ("A", "B", "C"))
    for i in range(5):
        orden = mundo.orden((("C", i + 1, 10), ("A", 1, 0), ("B", 2, 5)), enviada=date(2026, 11, 3 + i % 2))
        mundo.recibir(orden, date(2026, 11, 10 + i % 2), {"A": 1})
    for ruta, total, ordenes in (
        (COMPRAS, 5, ("-fecha", "fecha", "numero", "-numero")),
        (LINEAS, 15, ("-fecha", "fecha", "codigo", "-codigo")),
        (RECEPCIONES, 5, ("-fecha", "fecha")),
    ):
        clave = {COMPRAS: "orden_id", LINEAS: "linea_id", RECEPCIONES: "recepcion_id"}[ruta]
        for pedido_por in ordenes:
            todo = mundo.ver(ruta, orden=pedido_por)
            assert (len(todo["datos"]), todo["pagina"]["siguiente_cursor"]) == (total, None)
            paginas = _recorrer(mundo, ruta, 2, orden=pedido_por)
            assert [f[clave] for p in paginas for f in p["datos"]] == [f[clave] for f in todo["datos"]]
            for p in paginas:
                for campo in ("totales", "monto_estimado_clp", "lineas_sin_costo", "total_recepciones", "sin_enviar"):
                    assert p.get(campo) == todo.get(campo), (ruta, pedido_por, campo)
                assert p["pagina"]["total"] == total
            campo = pedido_por.lstrip("-")
            valores = [f["numero_oc" if campo == "numero_oc" else campo] for f in todo["datos"]]
            assert valores == sorted(valores, reverse=pedido_por.startswith("-")), (ruta, pedido_por)
    assert [f["fecha"] for f in mundo.ver()["datos"]][0] == "2026-11-04"
    primera = mundo.ver(limite=2)["pagina"]["siguiente_cursor"]
    assert mundo.error(COMPRAS, cursor=primera, estado="enviada")[1] == "CURSOR_INVALIDO"


@pytest.mark.bd
def test_parametros_malos_se_rechazan(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "malos")
    comunes: list[tuple[dict[str, Any], str]] = [
        ({"fecha_desde": "03-11-2026"}, "fecha_desde"),
        ({"fecha_hasta": "ayer"}, "fecha_hasta"),
        ({"fecha_desde": "2026-11-05", "fecha_hasta": "2026-11-04"}, "fecha_desde"),
        ({"proveedor_id": "x"}, "proveedor_id"),
        ({"sucursal_id": "x"}, "sucursal_id"),
        ({"q": "a"}, "q"),
        ({"q": "a\x00b"}, "q"),
        ({"orden": "monto"}, "orden"),
        ({"limite": "501"}, "limite"),
        ({"producto_id": str(mundo.productos["A"])}, "producto_id"),
    ]
    por_ruta: dict[str, list[tuple[dict[str, Any], str]]] = {
        COMPRAS: [*comunes, ({"estado": "borrador"}, "estado"), ({"estado": "enviada,otra"}, "estado")],
        LINEAS: [*comunes, ({"estado": "anulada"}, "estado"), ({"orden": "numero"}, "orden")],
        RECEPCIONES: [*comunes, ({"estado": "enviada"}, "estado"), ({"orden": "numero"}, "orden")],
    }
    for ruta, casos in por_ruta.items():
        for parametros, campo in casos:
            assert mundo.error(ruta, **parametros) == (422, "VALIDACION", [campo]), (ruta, parametros)
        for campo in ("proveedor_id", "sucursal_id"):
            ajeno: dict[str, Any] = {campo: str(uuid4())}
            assert mundo.error(ruta, **ajeno)[:2] == (404, "NO_ENCONTRADO"), (ruta, campo)
    assert mundo.error(COMPRAS, estado="x", fecha_desde="x")[2] == ["fecha_desde", "estado"]


@pytest.mark.bd
def test_sin_compras(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "vacias")
    sin_limite = {"desde": None, "recortado": False, "texto": None}
    r = mundo.ver()
    assert (r["datos"], r["totales"], r["sin_enviar"], r["historial"]) == (
        [],
        {"ordenes": 0, "monto_estimado_clp": 0, "lineas_sin_costo": 0},
        0,
        sin_limite,
    )
    lineas = mundo.ver(LINEAS)
    assert (lineas["datos"], lineas["totales"], lineas["monto_estimado_clp"], lineas["lineas_sin_costo"]) == ([], [], 0, 0)
    recepciones = mundo.ver(RECEPCIONES)
    assert (recepciones["datos"], recepciones["total_recepciones"], recepciones["historial"]) == ([], 0, sin_limite)


def test_las_cuentas_de_la_pagina_de_recepciones_se_calculan_una_sola_vez() -> None:
    """Sin materializar, PostgreSQL volvía a agregar las líneas de toda la página por cada recepción: el tiempo crecía con el
    cuadrado del límite hasta agotar el de la sentencia."""
    parametros = ParametrosLista(limite=500, cursor=None, orden="-fecha", filtros={}, desde={}, hasta={}, q="clavo")
    for buscados in (None, [uuid4()]):
        sentencia = ver_compras._lista_de_recepciones(parametros, b"clave", buscados)
        assert "cuentas AS MATERIALIZED" in str(sentencia.compile(dialect=postgresql.dialect()))  # type: ignore[no-untyped-call]


@pytest.mark.bd
def test_en_una_misma_fecha_salen_por_numero_de_orden_y_con_sus_lineas_juntas(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "desempate")
    for _ in range(11):
        mundo.orden((("A", 1, 1), ("B", 1, 1)))
    for ruta, parametros, esperados in (
        (COMPRAS, {}, list(range(11, 0, -1))),
        (COMPRAS, {"orden": "fecha"}, list(range(1, 12))),
        (LINEAS, {}, [n for n in range(11, 0, -1) for _ in "AB"]),
        (LINEAS, {"orden": "fecha"}, [n for n in range(1, 12) for _ in "AB"]),
        (LINEAS, {"orden": "codigo"}, [*range(1, 12), *range(1, 12)]),
    ):
        paginas = _recorrer(mundo, ruta, 3, **parametros)
        assert [f["numero"] for p in paginas for f in p["datos"]] == esperados, (ruta, parametros)


# --- Historial del plan ------------------------------------------------------------------------------------------------------


@pytest.mark.bd
def test_gratis_recorta_como_ordenes_y_trae_las_recepciones_de_las_visibles(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "gratis", plan="gratis")
    vieja = date(2026, 3, 2)
    abierta = mundo.orden(enviada=vieja, creada="2026-03-02 12:00-03")  # 1: abierta, se ve siempre
    parcial = mundo.orden(estado="recepcion_parcial", enviada=vieja, creada="2026-03-02 12:00-03")  # 2
    # 3: cerrada antes del corte; 4: cerrada el primer día visible; 5 y 6: sin fecha de cierre, vale la última actualización.
    antes = mundo.orden(enviada=vieja, estado="cerrada", cerrada="2026-08-31 12:00-03")
    borde = mundo.orden(enviada=vieja, estado="cerrada_con_faltante", cerrada="2026-09-01 12:00-03")
    mundo.orden(enviada=vieja, estado="cerrada", creada="2026-08-01 12:00-03")
    mundo.orden(enviada=vieja, estado="cerrada", creada="2026-09-15 12:00-03")
    for orden in (abierta, parcial, antes, borde):
        cuentas.ejecutar(
            "INSERT INTO abasto.recepcion (empresa_id, orden_compra_id, sucursal_id, fecha_recepcion) "
            "VALUES (%(e)s, %(o)s, %(s)s, '2026-03-10')",
            e=mundo.empresa,
            o=orden,
            s=mundo.centro,
        )
    de_ordenes = sorted(o["numero"] for o in _ok(cuentas.cliente.get("/api/v1/ordenes", headers=mundo.cab)))
    assert de_ordenes == [1, 2, 4, 6]
    recortado = {"desde": "2026-09-01", "recortado": True, "texto": RECORTADO}
    for ruta in (COMPRAS, LINEAS):
        r = mundo.ver(ruta)
        assert sorted(f["numero"] for f in r["datos"]) == de_ordenes, ruta
        assert (r["historial"], r["pagina"]["total"]) == (recortado, 4)
    assert mundo.ver()["totales"]["ordenes"] == 4
    assert mundo.ver(LINEAS)["totales"][0]["pedido"] == 40
    # Todas las recepciones de las órdenes visibles, aunque sean anteriores al corte; ninguna de las recortadas.
    recepciones = mundo.ver(RECEPCIONES)
    assert (mundo.numeros(RECEPCIONES), recepciones["total_recepciones"], recepciones["historial"]) == (
        [1, 2, 4],
        3,
        recortado,
    )
    for ruta in (COMPRAS, LINEAS, RECEPCIONES):
        # Pedir antes del corte no lo salta.
        pedido = mundo.ver(ruta, fecha_desde="2026-01-01")
        assert (mundo.numeros(ruta, fecha_desde="2026-01-01"), pedido["historial"]) == (
            mundo.numeros(ruta),
            recortado,
        )
        fuera = mundo.ver(ruta, fecha_desde="2026-01-01", fecha_hasta="2026-08-31")
        assert fuera["historial"] == {"desde": "2026-09-01", "recortado": True, "texto": FUERA_DEL_PLAN}, ruta
        dentro = mundo.ver(ruta, fecha_desde="2026-09-01")
        assert dentro["historial"] == {"desde": "2026-09-01", "recortado": False, "texto": None}, ruta


# --- Quién ve qué ------------------------------------------------------------------------------------------------------------


@pytest.mark.bd
def test_el_encargado_ve_los_montos_solo_de_sus_sucursales(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "encargado")
    norte = mundo.sucursal("norte", "Norte")
    propia = mundo.orden((("A", 1, 111),))
    ajena = mundo.orden((("B", 1, 999),), sucursal=norte)
    mundo.orden(estado="borrador", sucursal=norte)
    mundo.recibir(propia, date(2026, 11, 5), {"A": 1})
    mundo.recibir(ajena, date(2026, 11, 5), {"B": 1})
    encargado = cuentas.persona("encargado-compras@abasto.test")
    cuentas.miembro(mundo.empresa, encargado, "encargado_sucursal", [mundo.centro])
    cab = cuentas.cabeceras(encargado, mundo.empresa)
    r = mundo.ver(cab=cab)
    assert ([f["numero"] for f in r["datos"]], r["totales"]["monto_estimado_clp"], r["sin_enviar"]) == ([1], 111, 0)
    assert mundo.ver(LINEAS, cab=cab)["monto_estimado_clp"] == 111
    assert mundo.numeros(RECEPCIONES, cab=cab) == [1]
    for ruta in (COMPRAS, LINEAS, RECEPCIONES):
        assert mundo.error(ruta, cab=cab, sucursal_id=str(norte))[:2] == (404, "NO_ENCONTRADO")
        assert mundo.numeros(ruta, cab=cab, sucursal_id=str(mundo.centro)) == [1]
    comprador = cuentas.persona("comprador-compras@abasto.test")
    cuentas.miembro(mundo.empresa, comprador, "comprador", [])
    assert mundo.numeros(cab=cuentas.cabeceras(comprador, mundo.empresa)) == [1, 2]


# --- La búsqueda por producto ------------------------------------------------------------------------------------------------


@pytest.mark.bd
def test_buscar_muchos_productos_da_lo_mismo_que_buscar_pocos(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """Con más productos que `BUSQUEDA_ACOTADA` la consulta es otra: las filas, las coincidencias y los totales no cambian."""
    mundo = _Mundo(cuentas, monkeypatch, "muchos", ("CLAVO-1", "CLAVO-2", "TABLA"))
    una = mundo.orden((("CLAVO-1", 5, 10), ("CLAVO-2", 5, 0), ("TABLA", 5, 10)))
    otra = mundo.orden((("TABLA", 5, 10),))
    mundo.recibir(una, date(2026, 11, 5), {"CLAVO-1": 1, "CLAVO-2": 2, "TABLA": 3})
    mundo.recibir(otra, date(2026, 11, 6), {"TABLA": 4})
    # Una orden pidió el producto pero lo recibido fue otro: esa recepción no calza.
    tercera = mundo.orden((("CLAVO-1", 5, 10), ("TABLA", 5, 10)))
    mundo.recibir(tercera, date(2026, 11, 7), {"TABLA": 1})

    def buscar() -> tuple[Any, Any]:
        recibidas = mundo.ver(RECEPCIONES, q="clavo")
        pedidas = mundo.ver(LINEAS, q="clavo", orden="codigo")
        for respuesta in (recibidas, pedidas):
            del respuesta["consultado_en"]
        return recibidas, pedidas

    pocos = buscar()
    monkeypatch.setattr(ver_compras, "BUSQUEDA_ACOTADA", 1)
    assert buscar() == pocos
    recibidas, pedidas = pocos
    assert [(f["numero_oc"], f["productos"], [c["cantidad"] for c in f["coincidencias"]]) for f in recibidas["datos"]] == [
        (1, 2, [1, 2])
    ]
    assert (recibidas["total_recepciones"], pedidas["pagina"]["total"]) == (1, 3)
    assert (pedidas["totales"][0]["pedido"], pedidas["monto_estimado_clp"], pedidas["lineas_sin_costo"]) == (15, 100, 1)
