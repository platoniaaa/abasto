"""Conectores sin base: cifrado, firma del receptor, reintentos y lectura de Bsale y Defontana con respuestas grabadas.

Las respuestas son las de `abasto_api/conectores/simulaciones/` (sintéticas, con la forma de cada API pública); nada sale a
internet.
"""

import asyncio
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest
from pydantic import SecretStr

from abasto_api.conectores import webhook
from abasto_api.conectores.base import ErrorConector, SucursalExterna
from abasto_api.conectores.bsale import ConectorBsale
from abasto_api.conectores.cifrado import ClaveCifrado, CredencialesIlegibles, pista
from abasto_api.conectores.defontana import ConectorDefontana
from abasto_api.conectores.http import ClienteGrabado, Grabada, Respuesta, con_reintentos
from abasto_api.conectores.servicio import proponer_mapeo
from abasto_api.config import ErrorConfiguracion


async def _sin_espera(_segundos: float) -> None:
    return None


def correr(corrutina: Any) -> Any:
    return asyncio.run(corrutina)


class _Config:
    def __init__(self, ambiente: str) -> None:
        self.ambiente = ambiente
        self.cursor_clave_hmac = SecretStr("x" * 48)


def test_cifrado_ida_y_vuelta_ligado_a_empresa_y_conector() -> None:
    clave = ClaveCifrado.desde_config(_Config("local"), {})  # type: ignore[arg-type]
    empresa, conector = uuid4(), uuid4()
    cifrado = clave.cifrar(empresa, conector, {"access_token": "token-sintetico-123456"})
    assert b"token-sintetico" not in cifrado
    assert clave.descifrar(empresa, conector, cifrado) == {"access_token": "token-sintetico-123456"}
    with pytest.raises(CredencialesIlegibles):
        clave.descifrar(uuid4(), conector, cifrado)  # pegado en la fila de otra empresa no se abre
    with pytest.raises(CredencialesIlegibles):
        clave.descifrar(empresa, uuid4(), cifrado)
    assert "x" not in repr(clave)
    assert pista("token-sintetico-123456") == "…3456"


def test_clave_obligatoria_fuera_de_local() -> None:
    with pytest.raises(ErrorConfiguracion):
        ClaveCifrado.desde_config(_Config("produccion"), {})  # type: ignore[arg-type]
    propia = ClaveCifrado.desde_config(_Config("produccion"), {"CONECTORES_CLAVE_CIFRADO": "A" * 43 + "="})  # type: ignore[arg-type]
    e, c = uuid4(), uuid4()
    assert propia.descifrar(e, c, propia.cifrar(e, c, {"a": 1})) == {"a": 1}
    with pytest.raises(ErrorConfiguracion):
        ClaveCifrado.desde_config(_Config("produccion"), {"CONECTORES_CLAVE_CIFRADO": "corta"})  # type: ignore[arg-type]


def test_firma_del_receptor() -> None:
    secreto = webhook.nuevo_secreto()
    cuerpo = b'{"filas": []}'
    firma = webhook.firmar(secreto, cuerpo, 1_800_000_000)
    assert webhook.firma_valida(secreto, cuerpo, firma, ahora=1_800_000_100)
    assert not webhook.firma_valida(secreto, cuerpo + b" ", firma, ahora=1_800_000_100)
    assert not webhook.firma_valida("otro", cuerpo, firma, ahora=1_800_000_100)
    assert not webhook.firma_valida(secreto, cuerpo, firma, ahora=1_800_000_000 + webhook.TOLERANCIA_SEGUNDOS + 1)
    assert not webhook.firma_valida(secreto, cuerpo, None)
    assert not webhook.firma_valida(secreto, cuerpo, "v1=abc")


def test_reintentos_de_lo_transitorio_y_no_de_las_credenciales() -> None:
    respuestas = [Respuesta(503, b""), Respuesta(429, b""), Respuesta(200, b"{}")]
    esperas: list[float] = []

    async def dormir(s: float) -> None:
        esperas.append(s)

    async def llamada() -> Respuesta:
        return respuestas.pop(0)

    assert correr(con_reintentos(llamada, dormir=dormir)).estado == 200
    assert esperas == [1.0, 2.0]

    async def rechazo() -> Respuesta:
        return Respuesta(401, b"")

    with pytest.raises(ErrorConector) as error:
        correr(con_reintentos(rechazo, dormir=dormir))
    assert error.value.credenciales and not error.value.transitorio

    async def caido() -> Respuesta:
        return Respuesta(502, b"")

    with pytest.raises(ErrorConector) as error:
        correr(con_reintentos(caido, dormir=dormir))
    assert error.value.transitorio


def _bsale() -> tuple[ConectorBsale, ClienteGrabado]:
    http = ClienteGrabado.desde_archivos("bsale.json")
    return ConectorBsale(http, "token-sintetico", dormir=_sin_espera), http


def test_bsale_sucursales_productos_stock_y_ventas() -> None:
    conector, http = _bsale()
    assert correr(conector.probar()) == "Conectado a Bsale: 2 sucursales."
    productos = {p.codigo: p for p in correr(conector.productos())}
    assert productos["TOR-001"].descripcion == "Tornillo 1/4 x 2"
    assert productos["TOR-001"].costo == Decimal("85.5")
    assert productos["7800000000013"].costo is None  # sin código usa el de barras; sin costo promedio queda vacío
    stock = correr(conector.stock(date(2026, 11, 19)))
    assert {(s.codigo_producto, s.sucursal_externa, s.stock) for s in stock} == {
        ("TOR-001", "1", Decimal(120)),
        ("MAR-010", "1", Decimal(8)),
        ("TOR-001", "2", Decimal(40)),
        ("7800000000013", "2", Decimal("12.5")),
    }  # la variante 999 no está activa: no se trae
    ventas = correr(conector.ventas(date(2026, 11, 17), date(2026, 11, 18)))
    tornillo = [(v.fecha, v.cantidad) for v in ventas if v.codigo_producto == "TOR-001"]
    assert sorted(tornillo) == [(date(2026, 11, 17), Decimal(12)), (date(2026, 11, 18), Decimal(-2))]  # la nota de crédito resta
    consulta = next(c for m, r, c in http.pedidos if r == "/v1/documents.json")
    assert consulta["emissiondaterange"] == "[1794873600,1794960000]" and consulta["limit"] == "50"
    assert len(correr(conector.compras(date(2026, 11, 1), date(2026, 11, 18)))) == 1


def test_bsale_pagina_de_a_50() -> None:
    pagina = [{"id": n, "name": f"Local {n}", "state": 0} for n in range(50)]
    http = ClienteGrabado(
        [
            Grabada("GET", "/v1/offices.json", {"offset": "0"}, 200, {"count": 51, "items": pagina}),
            Grabada("GET", "/v1/offices.json", {"offset": "50"}, 200, {"count": 51, "items": [{"id": 99, "name": "Otro"}]}),
        ]
    )
    assert len(correr(ConectorBsale(http, "t").sucursales())) == 51


def test_defontana_con_token_y_sin_guardar_la_contrasena_en_los_pedidos() -> None:
    http = ClienteGrabado.desde_archivos("defontana.json")
    conector = ConectorDefontana(http, cliente="C1", empresa="E1", usuario="abasto", contrasena="clave-sintetica")
    assert correr(conector.probar()) == "Conectado a Defontana: 2 bodegas."
    assert all("password" not in c and "user" not in c for _, _, c in http.pedidos)
    assert [p.codigo for p in correr(conector.proveedores())] == ["76.000.001-1", "76.000.002-2"]
    assert {p.codigo: p.costo for p in correr(conector.productos())}["DF-300"] is None
    assert len(correr(conector.stock(date(2026, 11, 19)))) == 4
    ventas = correr(conector.ventas(date(2026, 11, 17), date(2026, 11, 18)))
    assert sum(v.cantidad for v in ventas if v.codigo_producto == "DF-200") == Decimal(4)
    assert correr(conector.compras(date(2026, 11, 1), date(2026, 11, 18)))[0].cantidad == Decimal(48)


def test_defontana_sin_token_es_error_de_credenciales() -> None:
    http = ClienteGrabado([Grabada("GET", "/api/Auth", {}, 200, {"success": True, "access_token": ""})])
    conector = ConectorDefontana(http, cliente="C", empresa="E", usuario="u", contrasena="p")
    with pytest.raises(ErrorConector) as error:
        correr(conector.probar())
    assert error.value.credenciales


def test_propuesta_de_mapeo_por_nombre() -> None:
    externas = [SucursalExterna("1", "Casa Matriz"), SucursalExterna("2", "Sucursal Norte"), SucursalExterna("3", "Otra")]
    abasto = [{"codigo": "matriz", "nombre": "Casa matriz"}, {"codigo": "norte", "nombre": "Norte"}]
    propuesta = proponer_mapeo(externas, abasto, {"2": "norte"})
    assert propuesta == {"1": "matriz", "2": "norte"}
    assert proponer_mapeo([SucursalExterna("9", "X")], [{"codigo": "unica", "nombre": "Y"}], {}) == {"9": "unica"}
