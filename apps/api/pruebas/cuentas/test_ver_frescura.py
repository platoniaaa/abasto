"""La fecha de los datos y sus avisos (especificación del 26-11-2026, secciones 2 y 6, tarea T4): `GET /datos/frescura`.

Datos sintéticos. El día de hoy se fija en cada prueba: el 23-11-2026 es lunes y no tiene feriados cerca; el 08-12, feriado.
"""

import asyncio
import io
import json
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from openpyxl import Workbook
from psycopg.types.json import Jsonb
from sqlalchemy import text

from abasto_api.autenticacion.contexto import abrir_lectura, abrir_transaccion
from abasto_api.bd import adaptador
from abasto_api.claves import ClavesPlataforma
from abasto_api.compras import frescura as modulo_frescura
from abasto_api.compras import motor_entrada, servicio
from abasto_api.conectores import webhook
from abasto_api.conectores.http import ClienteGrabado

RUTA = "/api/v1/datos/frescura"
VIE, SAB, DOM, LUN = (date(2026, 11, n) for n in (20, 21, 22, 23))
LUNES_A_VIERNES, LUNES_A_SABADO = [1, 2, 3, 4, 5], [1, 2, 3, 4, 5, 6]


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
    """Una empresa con su sucursal principal (`Centro`) y los productos A y B."""

    def __init__(self, cuentas: Any, monkeypatch: pytest.MonkeyPatch, nombre: str, hoy: date | None = LUN) -> None:
        self.cuentas = cuentas
        self.admin = cuentas.persona(f"{nombre}@abasto.test")
        self.empresa = cuentas.empresa(self.admin, nombre.title(), plan="pago")
        self.cab = cuentas.cabeceras(self.admin, self.empresa)
        self.centro = cuentas.sucursal_principal(self.empresa)
        cuentas.ejecutar("UPDATE abasto.sucursal SET nombre = 'Centro' WHERE id = %(i)s", i=self.centro)
        productos = _xlsx(["SKU", "Glosa", "Costo"], [[c, f"Producto {c}", 100] for c in ("A", "B")])
        assert _ok(cuentas.cliente.post("/api/v1/cargas/productos", content=productos, headers=self.cab))["aceptada"]
        if hoy is not None:
            monkeypatch.setattr(servicio, "hoy", lambda: hoy)

    def producto(self, codigo: str) -> UUID:
        sql = "SELECT id FROM abasto.producto WHERE empresa_id = %(e)s AND codigo = %(c)s"
        return UUID(str(self.cuentas.valor(sql, e=self.empresa, c=codigo)))

    def sucursal(self, codigo: str, nombre: str) -> UUID:
        return UUID(str(self.cuentas.sucursal(self.empresa, codigo, nombre)))

    def stock(self, fecha: date, codigo: str = "A", sucursal: UUID | None = None) -> None:
        self.cuentas.ejecutar(
            "INSERT INTO abasto.foto_stock (empresa_id, sucursal_id, producto_id, fecha_datos, stock_fisico) "
            "VALUES (%(e)s, %(s)s, %(p)s, %(f)s, 5)",
            e=self.empresa,
            s=sucursal or self.centro,
            p=self.producto(codigo),
            f=fecha,
        )

    def venta(
        self,
        fecha: date,
        codigo: str = "A",
        sucursal: UUID | None = None,
        cargada: str | None = None,
        granularidad: str = "dia",
    ) -> None:
        """Una venta cargada en `cargada` (instante ISO); por defecto, el día siguiente al mediodía."""
        self.cuentas.ejecutar(
            "INSERT INTO abasto.venta (empresa_id, sucursal_id, producto_id, fecha, cantidad, granularidad, creado_en) "
            "VALUES (%(e)s, %(s)s, %(p)s, %(f)s, 1, %(g)s, CAST(%(c)s AS timestamptz))",
            e=self.empresa,
            s=sucursal or self.centro,
            p=self.producto(codigo),
            f=fecha,
            g=granularidad,
            c=cargada or f"{(fecha + timedelta(days=1)).isoformat()}T12:00:00-03:00",
        )

    def dias(self, dias: list[int], sucursal: UUID | None = None) -> None:
        self.cuentas.ejecutar(
            "UPDATE abasto.sucursal SET dias_semana_atencion = %(d)s::smallint[] WHERE id = %(i)s",
            d=dias,
            i=sucursal or self.centro,
        )

    def ver(self, cab: dict[str, str] | None = None, **parametros: str) -> Any:
        return _ok(self.cuentas.cliente.get(RUTA, params=parametros, headers=cab or self.cab))

    def centro_de(self, respuesta: Any) -> Any:
        return next(s for s in respuesta["sucursales"] if s["sucursal_id"] == str(self.centro))

    # --- conectores
    def conector(self, tipo: str = "archivo", nombre: str = "Carpeta", activo: bool = True, **configuracion: Any) -> UUID:
        conector_id = uuid4()
        self.cuentas.ejecutar(
            "INSERT INTO abasto.conector (id, empresa_id, tipo, nombre, activo, configuracion) "
            "VALUES (%(i)s, %(e)s, %(t)s, %(n)s, %(a)s, %(c)s)",
            i=conector_id,
            e=self.empresa,
            t=tipo,
            n=nombre,
            a=activo,
            c=Jsonb(configuracion),
        )
        return conector_id

    def ejecucion(
        self, conector: UUID, instante: str, *tipos: dict[str, Any], resultado: str = "exitosa", disparo: str = "programada"
    ) -> None:
        """Una ejecución terminada en `instante` (hora de Santiago, `aaaa-mm-dd hh:mm`)."""
        self.cuentas.ejecutar(
            "INSERT INTO abasto.conector_ejecucion (empresa_id, conector_id, disparo, resultado, iniciada_en, terminada_en, "
            "detalle) VALUES (%(e)s, %(c)s, %(d)s, %(r)s, CAST(%(i)s AS timestamptz), CAST(%(i)s AS timestamptz), %(j)s)",
            e=self.empresa,
            c=conector,
            d=disparo,
            r=resultado,
            i=f"{instante}:00-03:00",
            j=Jsonb({"tipos": list(tipos)} if tipos else {}),
        )


def _tipo(tipo: str, *, omitidas: int = 0, errores: tuple[str, ...] = (), mapeo: bool = False) -> dict[str, Any]:
    return {
        "tipo": tipo,
        "leidas": 3,
        "guardadas": 3 - omitidas,
        "omitidas": omitidas,
        "errores": list(errores),
        "avisos": ["Aviso con detalle de filas de otra sucursal"],
        "esperando_mapeo": mapeo,
    }


def _avisos(respuesta: Any) -> list[tuple[str, str]]:
    return [(a["codigo"], a["texto"]) for a in respuesta["avisos"]]


def _de_sincronizacion(respuesta: Any) -> list[tuple[str, str]]:
    return [a for a in _avisos(respuesta) if a[0].startswith("sincronizacion_")]


def _sincronizacion(respuesta: Any, tipo: str, conector: str = "Carpeta") -> Any:
    (una,) = [s for s in respuesta["sincronizaciones"] if (s["conector"], s["tipo"]) == (conector, tipo)]
    return una


# --- Fechas, atraso y estado -----------------------------------------------------------------------------------------------


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-091.CA2", "RF-DAT-091.CA5")
@pytest.mark.parametrize(
    ("dias", "fecha", "atraso", "estado"),
    [
        (LUNES_A_SABADO, SAB, 0, "al_dia"),
        (LUNES_A_SABADO, VIE, 1, "atrasado"),
        (LUNES_A_VIERNES, VIE, 0, "al_dia"),
    ],
)
def test_el_atraso_se_cuenta_en_dias_habiles_de_la_sucursal(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch, dias: list[int], fecha: date, atraso: int, estado: str
) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "habiles")
    mundo.dias(dias)
    mundo.stock(fecha)
    mundo.venta(fecha)
    s = mundo.centro_de(mundo.ver())
    assert (s["sucursal"], s["stock_fecha"], s["ventas_hasta"]) == ("Centro", fecha.isoformat(), fecha.isoformat())
    assert (s["stock_atraso_habiles"], s["stock_estado"]) == (atraso, estado)
    assert (s["ventas_atraso_habiles"], s["ventas_estado"]) == (atraso, estado)


@pytest.mark.bd
def test_un_feriado_no_cuenta_como_atraso(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "feriado", hoy=date(2026, 12, 9))
    mundo.stock(date(2026, 12, 7))  # el 8 es feriado
    mundo.venta(date(2026, 12, 4))
    r = mundo.ver()
    s = mundo.centro_de(r)
    assert (s["stock_atraso_habiles"], s["stock_estado"]) == (0, "al_dia")
    assert (s["ventas_atraso_habiles"], s["ventas_estado"]) == (1, "atrasado")
    assert _avisos(r) == [
        (
            "ventas_atrasadas",
            "Las ventas de Centro llegan hasta el 04-12-2026 (faltan 1 días hábiles). "
            "Si no vendiste en esos días, no habrá nada que cargar.",
        )
    ]


@pytest.mark.bd
def test_el_limite_del_aviso_sale_de_la_configuracion(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "umbral")
    mundo.stock(date(2026, 11, 19))
    assert mundo.centro_de(mundo.ver())["stock_estado"] == "atrasado"
    cuentas.fijar_configuracion("aviso_datos_antiguos_dias_habiles", 2)
    assert mundo.centro_de(mundo.ver())["stock_estado"] == "al_dia"


@pytest.mark.bd
def test_sin_datos_no_es_cero_y_se_avisa(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "vacia")
    r = mundo.ver()
    assert mundo.centro_de(r) == {
        "sucursal_id": str(mundo.centro),
        "sucursal": "Centro",
        "stock_fecha": None,
        "stock_atraso_habiles": None,
        "stock_estado": "sin_datos",
        "ventas_hasta": None,
        "ventas_atraso_habiles": None,
        "ventas_estado": "sin_datos",
        "stock_en_fecha": 0,
        "stock_con_foto": 0,
        "ventas_ultimo_dia_parcial": False,
    }
    assert r["sincronizaciones"] == []
    assert [(a["codigo"], a["sucursal_id"], a["texto"]) for a in r["avisos"]] == [
        ("sin_stock", str(mundo.centro), "Todavía no hay stock cargado de Centro."),
        ("sin_ventas", str(mundo.centro), "Todavía no hay ventas cargadas de Centro."),
    ]
    assert datetime.fromisoformat(r["calculada_en"]).utcoffset() is not None


@pytest.mark.bd
def test_al_dia_no_genera_aviso(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "al-dia")
    mundo.stock(DOM)
    mundo.venta(DOM)
    assert mundo.ver()["avisos"] == []


@pytest.mark.bd
def test_una_sucursal_al_dia_no_tapa_a_otra_atrasada(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "dos-locales")
    norte = mundo.sucursal("norte", "Norte")
    cerrada = mundo.sucursal("cerrada", "Cerrada")
    borrada = mundo.sucursal("borrada", "Borrada")
    cuentas.ejecutar("UPDATE abasto.sucursal SET activa = false WHERE id = %(i)s", i=cerrada)
    cuentas.ejecutar("UPDATE abasto.sucursal SET activa = false, eliminado_en = now() WHERE id = %(i)s", i=borrada)
    mundo.stock(DOM)
    mundo.venta(DOM)
    mundo.stock(date(2026, 11, 18), sucursal=norte)
    mundo.venta(DOM, sucursal=norte)
    mundo.stock(DOM, sucursal=cerrada)
    r = mundo.ver()
    assert [(s["sucursal"], s["stock_estado"], s["stock_atraso_habiles"]) for s in r["sucursales"]] == [
        ("Centro", "al_dia", 0),
        ("Norte", "atrasado", 2),
    ]
    assert [(a["codigo"], a["sucursal_id"], a["texto"]) for a in r["avisos"] if a["codigo"] == "stock_atrasado"] == [
        (
            "stock_atrasado",
            str(norte),
            "El stock de Norte es del 18-11-2026 (faltan 2 días hábiles). Lo que ves puede haber cambiado.",
        )
    ]
    solo = mundo.ver(sucursal_id=str(norte))
    assert [s["sucursal"] for s in solo["sucursales"]] == ["Norte"]
    assert {a["sucursal_id"] for a in solo["avisos"]} == {str(norte)}
    assert [s["sucursal"] for s in mundo.ver(sucursal_id=f"{norte},{mundo.centro}")["sucursales"]] == ["Centro", "Norte"]
    # Una sucursal inactiva, eliminada o inexistente no es de la lista.
    for ajena in (cerrada, borrada, uuid4()):
        malo = cuentas.cliente.get(RUTA, params={"sucursal_id": f"{norte},{ajena}"}, headers=mundo.cab)
        assert (malo.status_code, malo.json()["error"]["codigo"]) == (404, "NO_ENCONTRADO"), malo.text
    for mala in ("norte", "", f"{norte},", ",".join(str(uuid4()) for _ in range(101))):
        malo = cuentas.cliente.get(RUTA, params={"sucursal_id": mala}, headers=mundo.cab)
        assert (malo.status_code, malo.json()["error"]["codigo"]) == (422, "VALIDACION"), (mala, malo.text)


@pytest.mark.bd
def test_el_encargado_solo_ve_sus_sucursales(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "encargado")
    secreta = mundo.sucursal("sur", "Bodega Sur Reservada")
    mundo.stock(date(2026, 11, 2), sucursal=secreta)
    conector = mundo.conector(nombre="Carpeta")
    mundo.ejecucion(conector, "2026-11-22 08:00", _tipo("ventas", omitidas=1), resultado="parcial")
    persona = cuentas.persona("encargado.local@abasto.test")
    cuentas.miembro(mundo.empresa, persona, "encargado_sucursal", [mundo.centro])
    cab = cuentas.cabeceras(persona, mundo.empresa)
    r = cuentas.cliente.get(RUTA, headers=cab)
    cuerpo = _ok(r)
    assert [s["sucursal"] for s in cuerpo["sucursales"]] == ["Centro"]
    assert {a["sucursal_id"] for a in cuerpo["avisos"]} == {str(mundo.centro), None}
    for oculto in ("Bodega Sur Reservada", str(secreta), "detalle de filas"):
        assert oculto not in r.text
    assert set(cuerpo["sincronizaciones"][0]) == {"conector", "tipo", "activo", "resultado", "terminada_en", "ultima_completa_en"}
    ajena = cuentas.cliente.get(RUTA, params={"sucursal_id": str(secreta)}, headers=cab)
    assert (ajena.status_code, ajena.json()["error"]["codigo"]) == (404, "NO_ENCONTRADO"), ajena.text
    assert "Reservada" not in ajena.text
    # Sin sucursales asignadas no ve ninguna.
    sin = cuentas.persona("encargado.sin@abasto.test")
    cuentas.miembro(mundo.empresa, sin, "encargado_sucursal", [])
    assert mundo.ver(cab=cuentas.cabeceras(sin, mundo.empresa))["sucursales"] == []


# --- Cobertura del stock, stock anterior a ventas y último día parcial -------------------------------------------------------


@pytest.mark.bd
def test_la_cobertura_cuenta_los_productos_con_stock_de_la_ultima_fecha(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "cobertura")
    productos = _xlsx(["SKU", "Glosa", "Costo"], [["C", "Producto C", 100]])
    _ok(cuentas.cliente.post("/api/v1/cargas/productos", content=productos, headers=mundo.cab))
    for codigo in ("A", "B", "C"):
        mundo.stock(VIE, codigo)
    cuentas.ejecutar("UPDATE abasto.producto SET eliminado_en = now() WHERE id = %(p)s", p=mundo.producto("C"))
    s = mundo.centro_de(mundo.ver())
    assert (s["stock_fecha"], s["stock_en_fecha"], s["stock_con_foto"]) == (VIE.isoformat(), 2, 2)
    # La carga de un solo producto mueve la fecha: el conteo lo muestra.
    mundo.stock(DOM, "A")
    r = mundo.ver()
    s = mundo.centro_de(r)
    assert (s["stock_fecha"], s["stock_en_fecha"], s["stock_con_foto"]) == (DOM.isoformat(), 1, 2)
    assert ("stock_incompleto", "En Centro, 1 productos no tienen stock del 22-11-2026: ves su último dato con su fecha.") in (
        _avisos(r)
    )


@pytest.mark.bd
def test_se_avisa_cuando_el_stock_es_anterior_a_las_ventas(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "anterior")
    mundo.stock(SAB)
    mundo.venta(SAB)
    assert "stock_anterior_a_ventas" not in {c for c, _ in _avisos(mundo.ver())}
    mundo.venta(DOM, "B")
    assert _avisos(mundo.ver()) == [
        (
            "stock_anterior_a_ventas",
            "El stock de Centro es del 21-11-2026 y hay ventas hasta el 22-11-2026: "
            "el stock no descuenta lo vendido después del 21-11-2026.",
        )
    ]


@pytest.mark.bd
@pytest.mark.parametrize(
    ("cargas", "parcial"),
    [
        ([("2026-11-23T12:00:00-03:00", "dia")], False),
        # 23:30 del domingo en Santiago ya es lunes en UTC: cuenta el día de Santiago.
        ([("2026-11-22T23:30:00-03:00", "dia")], True),
        ([("2026-11-21T09:00:00-03:00", "dia")], True),
        # Manda la carga diaria más reciente de ese día.
        ([("2026-11-22T10:00:00-03:00", "dia"), ("2026-11-23T09:00:00-03:00", "dia")], False),
        # Lo informado por mes no dice nada del día.
        ([("2026-11-22T10:00:00-03:00", "mes")], False),
    ],
)
def test_ultimo_dia_de_ventas_parcial(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch, cargas: list[tuple[str, str]], parcial: bool
) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "parcial")
    mundo.stock(DOM)
    mundo.venta(SAB, cargada="2026-11-21T09:00:00-03:00")  # un día anterior no cuenta
    for (cargada, granularidad), codigo in zip(cargas, ("A", "B"), strict=False):
        mundo.venta(DOM, codigo, cargada=cargada, granularidad=granularidad)
    r = mundo.ver()
    assert mundo.centro_de(r)["ventas_ultimo_dia_parcial"] is parcial
    aviso = ("ventas_dia_parcial", "Las ventas del 22-11-2026 se cargaron ese mismo día: pueden estar incompletas.")
    assert (aviso in _avisos(r)) is parcial


# --- Sincronizaciones --------------------------------------------------------------------------------------------------------


@pytest.mark.bd
def test_una_sincronizacion_parcial_no_mueve_la_ultima_completa(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "parcial-sinc")
    conector = mundo.conector()
    mundo.ejecucion(conector, "2026-11-20 08:00", _tipo("stock"), _tipo("ventas"))
    r = mundo.ver()
    assert _de_sincronizacion(r) == []
    assert _sincronizacion(r, "ventas") == {
        "conector": "Carpeta",
        "tipo": "ventas",
        "activo": True,
        "resultado": "exitosa",
        "terminada_en": "2026-11-20T08:00:00-03:00",
        "ultima_completa_en": "2026-11-20T08:00:00-03:00",
    }
    mundo.ejecucion(conector, "2026-11-21 09:15", _tipo("stock"), _tipo("ventas", omitidas=1), resultado="parcial")
    r = mundo.ver()
    ventas, stock = _sincronizacion(r, "ventas"), _sincronizacion(r, "stock")
    assert (ventas["resultado"], ventas["terminada_en"]) == ("parcial", "2026-11-21T09:15:00-03:00")
    assert ventas["ultima_completa_en"] == "2026-11-20T08:00:00-03:00"
    # El estado es por tipo: el stock de esa misma corrida entró entero.
    assert (stock["resultado"], stock["ultima_completa_en"]) == ("exitosa", "2026-11-21T09:15:00-03:00")
    assert _de_sincronizacion(r) == [
        (
            "sincronizacion_parcial",
            "La última sincronización con Carpeta (21-11-2026 09:15) quedó incompleta: pueden faltar datos. "
            "La última completa fue el 20-11-2026.",
        )
    ]


@pytest.mark.bd
def test_con_errores_y_sin_ninguna_completa(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "sin-completa")
    conector = mundo.conector()
    mundo.ejecucion(conector, "2026-11-21 09:15", _tipo("ventas", errores=("Fila 2: mala",)), resultado="parcial")
    r = mundo.ver()
    assert _sincronizacion(r, "ventas")["ultima_completa_en"] is None
    assert _de_sincronizacion(r) == [
        (
            "sincronizacion_parcial",
            "La última sincronización con Carpeta (21-11-2026 09:15) quedó incompleta: pueden faltar datos. "
            "Todavía no hay ninguna completa.",
        )
    ]


@pytest.mark.bd
def test_una_corrida_sin_ese_tipo_no_tapa_unas_ventas_parciales(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "no-tapa")
    conector = mundo.conector()
    mundo.ejecucion(conector, "2026-11-20 09:00", _tipo("ventas", omitidas=2), resultado="parcial")
    mundo.ejecucion(conector, "2026-11-21 09:00")  # sin tipos (carpeta sin archivos nuevos, sin `tipos`)
    cuentas.ejecutar(
        "UPDATE abasto.conector_ejecucion SET detalle = '{\"tipos\": []}' WHERE conector_id = %(c)s AND detalle = '{}'",
        c=conector,
    )
    mundo.ejecucion(conector, "2026-11-22 09:00", _tipo("stock"))  # un envío de stock posterior
    # Una prueba de conexión y una corrida en curso tampoco cuentan.
    mundo.ejecucion(conector, "2026-11-22 10:00", _tipo("ventas"), disparo="prueba")
    mundo.ejecucion(conector, "2026-11-22 10:30", resultado="fallida", disparo="prueba")
    mundo.ejecucion(conector, "2026-11-22 11:00", _tipo("ventas"), resultado="en_curso", disparo="manual")
    r = mundo.ver()
    assert (_sincronizacion(r, "ventas")["resultado"], _sincronizacion(r, "stock")["resultado"]) == ("parcial", "exitosa")
    assert [c for c, _ in _de_sincronizacion(r)] == ["sincronizacion_parcial"]
    assert "(20-11-2026 09:00)" in _de_sincronizacion(r)[0][1]


@pytest.mark.bd
def test_una_falla_posterior_se_muestra_hasta_la_siguiente_que_trae_el_tipo(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "fallida")
    conector = mundo.conector()
    mundo.ejecucion(conector, "2026-11-20 09:00", _tipo("ventas"), _tipo("stock"))
    mundo.ejecucion(conector, "2026-11-21 09:30", resultado="fallida")
    r = mundo.ver()
    for tipo in ("ventas", "stock"):
        s = _sincronizacion(r, tipo)
        assert (s["resultado"], s["terminada_en"]) == ("fallida", "2026-11-21T09:30:00-03:00")
        assert s["ultima_completa_en"] == "2026-11-20T09:00:00-03:00"
    assert _de_sincronizacion(r) == [  # una sola vez, aunque falló para los dos tipos
        ("sincronizacion_fallida", "La última sincronización con Carpeta (21-11-2026 09:30) falló. Ves lo que había antes.")
    ]
    mundo.ejecucion(conector, "2026-11-22 09:00", _tipo("ventas"))
    r = mundo.ver()
    assert (_sincronizacion(r, "ventas")["resultado"], _sincronizacion(r, "stock")["resultado"]) == ("exitosa", "fallida")


@pytest.mark.bd
@pytest.mark.parametrize(
    ("tipo", "configuracion", "esperados"),
    [
        ("bsale", {}, ["stock", "ventas"]),
        ("defontana", {"tipos_dato": ["productos", "ventas"]}, ["ventas"]),
        ("archivo", {"fuentes": [{"tipo": "stock", "carpeta": "x"}]}, ["stock"]),
        ("webhook", {}, ["stock", "ventas"]),
    ],
)
def test_un_conector_que_solo_ha_fallado_tambien_avisa(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch, tipo: str, configuracion: dict[str, Any], esperados: list[str]
) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "solo-falla")
    conector = mundo.conector(tipo, "Mi sistema", **configuracion)
    mundo.ejecucion(conector, "2026-11-21 09:30", resultado="fallida")
    r = mundo.ver()
    assert [(s["tipo"], s["resultado"], s["ultima_completa_en"]) for s in r["sincronizaciones"]] == [
        (t, "fallida", None) for t in esperados
    ]
    texto = "La última sincronización con Mi sistema (21-11-2026 09:30) falló. Ves lo que había antes."
    if tipo in ("bsale", "defontana"):
        texto += " Integración en verificación"
    assert _de_sincronizacion(r) == [("sincronizacion_fallida", texto)]


@pytest.mark.bd
def test_esperando_mapeo_y_pausada(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "mapeo")
    conector = mundo.conector(activo=False)
    mundo.ejecucion(conector, "2026-11-21 09:00", _tipo("ventas", mapeo=True), resultado="esperando_mapeo")
    r = mundo.ver()
    s = _sincronizacion(r, "ventas")
    assert (s["activo"], s["resultado"], s["ultima_completa_en"]) == (False, "esperando_mapeo", None)
    assert _de_sincronizacion(r) == [
        (
            "sincronizacion_mapeo",
            "Llegó un archivo de Carpeta con columnas que Abasto no reconoce: no se cargó.",
        ),
        ("sincronizacion_pausada", "La sincronización con Carpeta está pausada."),
    ]
    assert all(a["sucursal_id"] is None for a in r["avisos"] if a["codigo"].startswith("sincronizacion_"))


@pytest.mark.bd
def test_un_conector_nuevo_no_inventa_un_resultado(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "nuevo")
    mundo.conector("bsale", "Bsale")
    r = mundo.ver()
    assert [(s["tipo"], s["resultado"], s["terminada_en"]) for s in r["sincronizaciones"]] == [
        ("stock", None, None),
        ("ventas", None, None),
    ]
    assert _de_sincronizacion(r) == []


@pytest.mark.bd
def test_varios_archivos_del_mismo_tipo_en_una_corrida(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """Una carpeta trae dos archivos de ventas: basta uno con problemas para que la corrida no esté completa."""
    mundo = _Mundo(cuentas, monkeypatch, "varios")
    conector = mundo.conector()
    mundo.ejecucion(conector, "2026-11-20 09:00", _tipo("ventas"), _tipo("ventas", omitidas=1), resultado="parcial")
    mundo.ejecucion(conector, "2026-11-21 09:00", _tipo("ventas"), _tipo("ventas", mapeo=True), resultado="parcial")
    r = mundo.ver()
    assert (_sincronizacion(r, "ventas")["resultado"], _sincronizacion(r, "ventas")["ultima_completa_en"]) == (
        "esperando_mapeo",
        None,
    )


def _sincronizar(mundo: _Mundo, conector: str) -> Any:
    r = _ok(mundo.cuentas.cliente.post(f"/api/v1/conectores/{conector}/sincronizar", headers=mundo.cab))
    return r


@pytest.mark.bd
def test_un_stock_sin_fecha_a_medias_sigue_avisado_tras_una_corrida_sin_nada_nuevo(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """La corrida siguiente de una carpeta o URL queda `exitosa`, sin tipos y sin `ultimo_error`: el aviso no se pierde."""
    mundo = _Mundo(cuentas, monkeypatch, "a-medias", hoy=None)
    http = ClienteGrabado.desde_archivos("archivo.json")
    cuentas.app.state.http_conectores = http
    next(g for g in http.grabadas if g.ruta == "/exportaciones/stock.csv").cuerpo = "Producto;Existencia\nA;3\nNO-EXISTE;4\n"
    fuente = {"tipo": "stock", "url": "https://exportaciones.cliente.test/exportaciones/stock.csv"}
    cuerpo = {"tipo": "archivo", "nombre": "Carpeta", "configuracion": {"fuentes": [fuente]}}
    conector = _ok(cuentas.cliente.post("/api/v1/conectores", json=cuerpo, headers=mundo.cab), 201)["conector"]["id"]
    assert _sincronizar(mundo, conector)["resultado"] == "parcial"
    segunda = _sincronizar(mundo, conector)
    assert (segunda["resultado"], segunda["detalle"]["tipos"]) == ("exitosa", [])
    assert cuentas.valor("SELECT ultimo_error FROM abasto.conector WHERE id = %(c)s", c=conector) is None
    r = mundo.ver()
    s = _sincronizacion(r, "stock")
    assert (s["resultado"], s["ultima_completa_en"]) == ("parcial", None)
    assert [c for c, _ in _de_sincronizacion(r)] == ["sincronizacion_parcial"]


@pytest.mark.bd
def test_un_envio_de_stock_al_receptor_no_tapa_unas_ventas_parciales(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "receptor", hoy=None)
    creado = _ok(cuentas.cliente.post("/api/v1/conectores", json={"tipo": "webhook"}, headers=mundo.cab), 201)
    nombre = creado["conector"]["nombre"]

    def enviar(tipo: str, filas: list[dict[str, Any]]) -> str:
        cuerpo = json.dumps({"filas": filas}).encode()
        cabeceras = {
            "Content-Type": "application/json",
            webhook.CABECERA_FIRMA: webhook.firmar(creado["secreto_firma"], cuerpo),
        }
        ruta = creado["conector"]["receptor"]["ruta"].replace("{tipo}", tipo)
        return str(_ok(cuentas.cliente.post(ruta, content=cuerpo, headers=cabeceras))["resultado"])

    venta = {"fecha": "2026-09-01", "cantidad": 1}
    assert enviar("ventas", [{**venta, "codigo_producto": c} for c in ("A", "NO-EXISTE")]) == "parcial"
    assert enviar("stock", [{"codigo_producto": "B", "stock": 4}]) == "exitosa"
    r = mundo.ver()
    assert _sincronizacion(r, "ventas", nombre)["resultado"] == "parcial"
    assert _sincronizacion(r, "stock", nombre)["resultado"] == "exitosa"
    assert [c for c, _ in _de_sincronizacion(r)] == ["sincronizacion_parcial"]


# --- Una sola foto de la base ----------------------------------------------------------------------------------------------


@pytest.mark.bd
def test_una_carga_confirmada_a_mitad_de_la_solicitud_no_descuadra_la_lectura(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    mundo = _Mundo(cuentas, monkeypatch, "foto")
    mundo.stock(VIE)
    mundo.venta(VIE)
    real = motor_entrada.calendarios
    cargas: list[str] = []

    async def con_una_carga_entre_medio(sesion: Any) -> Any:
        if not cargas:  # otra conexión confirma datos después de la primera sentencia de la solicitud
            cargas.append("hecha")
            mundo.stock(DOM)
            mundo.venta(DOM)
            conector = mundo.conector()
            mundo.ejecucion(conector, "2026-11-22 09:00", _tipo("ventas"))
        return await real(sesion)

    monkeypatch.setattr(modulo_frescura, "calendarios", con_una_carga_entre_medio)
    r = mundo.ver()
    assert cargas == ["hecha"]
    s = mundo.centro_de(r)
    assert (s["stock_fecha"], s["ventas_hasta"], r["sincronizaciones"]) == (VIE.isoformat(), VIE.isoformat(), [])
    despues = mundo.ver()
    assert mundo.centro_de(despues)["stock_fecha"] == DOM.isoformat()
    assert len(despues["sincronizaciones"]) == 1


@pytest.mark.bd
def test_abrir_lectura_usa_repeatable_read_y_no_contamina_el_pool(cuentas: Any) -> None:
    """El nivel queda fijado desde la primera sentencia (la del contexto) y la conexión vuelve al pool como estaba."""
    persona = cuentas.persona("nivel@abasto.test")
    empresa = cuentas.empresa(persona, "Nivel")
    contexto = cuentas.contexto(persona, empresa, rol="administrador", actor_tipo="usuario")
    nivel = text("SELECT current_setting('transaction_isolation'), pg_backend_pid(), CAST(app.empresa_actual() AS text)")

    async def leer() -> list[Any]:
        claves = ClavesPlataforma.por_defecto().model_copy(update={"bd_pool_api_max": 1})
        motores = adaptador.crear_motores(cuentas.config, claves)
        solicitud: Any = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(motores=motores)))
        quien: Any = SimpleNamespace(contexto=contexto)
        vistos = []
        try:
            for abrir in (abrir_lectura, abrir_transaccion, abrir_lectura):
                async with abrir(solicitud, quien) as sesion:
                    vistos.append(tuple((await sesion.execute(nivel)).one()))
        finally:
            await motores.api.dispose()
            await motores.trabajador.dispose()
        return vistos

    with asyncio.Runner(loop_factory=adaptador.fabrica_de_bucle) as ejecutor:
        vistos = ejecutor.run(leer())
    assert [v[0] for v in vistos] == ["repeatable read", "read committed", "repeatable read"]
    assert len({v[1] for v in vistos}) == 1  # la misma conexión
    assert {v[2] for v in vistos} == {str(empresa)}
