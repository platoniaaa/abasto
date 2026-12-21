"""Conectores sin base: cifrado, firma del receptor, reintentos y lectura de Bsale y Defontana con respuestas grabadas.

Las respuestas son las de `abasto_api/conectores/simulaciones/` (sintéticas, con la forma de cada API pública); nada sale a
internet.
"""

import asyncio
import os
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr

from abasto_api.conectores import webhook
from abasto_api.conectores.archivo import VARIABLE_CARPETA, ConectorArchivo, validar_fuentes
from abasto_api.conectores.base import ErrorConector, SucursalExterna
from abasto_api.conectores.bsale import ConectorBsale
from abasto_api.conectores.cifrado import ClaveCifrado, CredencialesIlegibles, pista
from abasto_api.conectores.defontana import ConectorDefontana
from abasto_api.conectores.http import (
    ClienteGrabado,
    ClienteHttpx,
    Grabada,
    Respuesta,
    con_reintentos,
    revisar_url_publica,
)
from abasto_api.conectores.normalizar import ResumenTipo
from abasto_api.conectores.servicio import _ventas_hasta, proponer_mapeo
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


# --- Revisión del 20-11-2026: redirecciones, SSRF, fuentes del conector por archivo y cursor de ventas


def test_una_redireccion_es_error_y_no_se_lee_como_dato() -> None:
    async def redirige() -> Respuesta:
        return Respuesta(302, b"<html>moved</html>", {"location": "https://otro.test/"})

    with pytest.raises(ErrorConector, match="redirección") as error:
        correr(con_reintentos(redirige, dormir=_sin_espera))
    assert not error.value.transitorio


@pytest.mark.parametrize(
    "url",
    [
        "http://exportaciones.cliente.cl/stock.csv",
        "https://localhost/stock.csv",
        "https://intranet/stock.csv",
        "https://servidor.local/stock.csv",
        "https://10.0.0.5/stock.csv",
        "https://127.0.0.1/stock.csv",
        "https://169.254.169.254/latest/meta-data",
        "https://100.64.0.1/stock.csv",
        "https://[::1]/stock.csv",
        "https://exportaciones.cliente.cl:8443/stock.csv",
        "https://usuario:clave@exportaciones.cliente.cl/stock.csv",
    ],
)
def test_la_url_debe_ser_un_servidor_publico(url: str) -> None:
    with pytest.raises(ErrorConector):
        revisar_url_publica(url)


def test_una_url_publica_pasa_la_revision() -> None:
    assert revisar_url_publica("https://Exportaciones.Cliente.cl/stock.csv") == "exportaciones.cliente.cl"
    assert revisar_url_publica("https://exportaciones.cliente.cl:443/stock.csv") == "exportaciones.cliente.cl"


class _SinLeer(httpx.AsyncBaseTransport):
    """Como `httpx.MockTransport`, pero sin leer la respuesta antes de entregarla (como la red): `ClienteHttpx` lee lo crudo."""

    def __init__(self, responder: Any) -> None:
        self._responder = responder

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        respuesta: httpx.Response = self._responder(request)
        if not isinstance(respuesta.stream, httpx.ByteStream):
            return respuesta  # ya es un flujo propio de la prueba
        crudo = b"".join([trozo async for trozo in respuesta.stream])  # sin descomprimir: `.content` ya viene descomprimido
        return httpx.Response(respuesta.status_code, headers=respuesta.headers, stream=_EnTrozos(crudo))


class _EnTrozos(httpx.AsyncByteStream):
    """El cuerpo en trozos de 64 KiB, como lo entrega httpcore."""

    def __init__(self, datos: bytes) -> None:
        self._datos = datos

    async def __aiter__(self):  # noqa: ANN204
        for i in range(0, len(self._datos), 65_536):
            yield self._datos[i : i + 65_536]


def test_el_cliente_real_no_se_conecta_si_el_nombre_resuelve_a_la_red_interna() -> None:
    pedidos: list[httpx.Request] = []

    def responder(pedido: httpx.Request) -> httpx.Response:
        pedidos.append(pedido)
        return httpx.Response(200, content=b"ok")

    async def interno(_host: str) -> list[str]:
        return ["93.184.216.34", "10.1.2.3"]  # basta una interna para rechazar

    async def publico(_host: str) -> list[str]:
        return ["93.184.216.34"]

    async def probar() -> None:
        async with httpx.AsyncClient(transport=_SinLeer(responder)) as cliente:
            with pytest.raises(ErrorConector, match="público"):
                await ClienteHttpx(cliente, interno).pedir("GET", "https://exportaciones.cliente.cl/stock.csv")
            assert pedidos == []
            r = await ClienteHttpx(cliente, publico).pedir(
                "GET", "https://exportaciones.cliente.cl/stock.csv", encabezados={"Authorization": "x"}
            )
            assert r.estado == 200
            # Se conecta a la IP ya revisada, con el nombre en Host y en el SNI (el certificado se valida contra el nombre).
            assert pedidos[0].url.host == "93.184.216.34"
            assert pedidos[0].headers["host"] == "exportaciones.cliente.cl"
            assert pedidos[0].extensions["sni_hostname"] == "exportaciones.cliente.cl"

    correr(probar())


def test_el_cliente_real_corta_una_respuesta_gigante_sin_tenerla_entera_en_memoria(monkeypatch: pytest.MonkeyPatch) -> None:
    """Revisión 12-12-2026 #6: el tope se mira mientras se lee (ya descomprimido), no después de bajar todo."""
    import gzip

    from abasto_api.conectores import http as conector_http

    monkeypatch.setattr(conector_http, "RESPUESTA_MAX_BYTES", 1000)
    leidos: list[int] = []

    class Gigante(httpx.AsyncByteStream):
        async def __aiter__(self):
            for _ in range(10_000):  # 10.000 trozos de 1 KB: nunca debería llegar al final
                leidos.append(1)
                yield b"x" * 1024

    bomba = gzip.compress(b"\0" * 200_000)

    def responder(pedido: httpx.Request) -> httpx.Response:
        if pedido.url.path == "/declarado.csv":
            return httpx.Response(200, headers={"content-length": "5000"}, content=b"y" * 5000)
        if pedido.url.path == "/bomba.csv":
            return httpx.Response(200, headers={"content-encoding": "gzip"}, content=bomba)
        if pedido.url.path == "/chico.csv":
            return httpx.Response(200, content=b"codigo;stock\nP-1;3\n")
        return httpx.Response(200, stream=Gigante())

    async def publico(_host: str) -> list[str]:
        return ["93.184.216.34"]

    async def probar() -> None:
        async with httpx.AsyncClient(transport=_SinLeer(responder)) as cliente:
            real = ClienteHttpx(cliente, publico)
            for ruta in ("/sin_largo.csv", "/declarado.csv", "/bomba.csv"):
                with pytest.raises(ErrorConector, match="demasiado grande"):
                    await real.pedir("GET", f"https://exportaciones.cliente.cl{ruta}")
            assert len(leidos) < 10
            r = await real.pedir("GET", "https://exportaciones.cliente.cl/chico.csv")
            assert (r.estado, r.cuerpo) == (200, b"codigo;stock\nP-1;3\n")

    correr(probar())


@pytest.mark.parametrize(
    "fuente",
    [
        {"tipo": "stock", "carpeta": "../otra_empresa"},
        {"tipo": "stock", "carpeta": "a/../../b"},
        {"tipo": "stock", "url": "http://exportaciones.cliente.cl/stock.csv"},
        {"tipo": "stock", "url": "https://192.168.1.10/stock.csv"},
        {"tipo": "compras", "carpeta": "x"},
    ],
)
def test_validar_fuentes_rechaza_rutas_fuera_de_la_carpeta_y_urls_internas(fuente: dict[str, str]) -> None:
    with pytest.raises(ErrorConector):
        validar_fuentes([fuente])


def test_validar_fuentes_acepta_subcarpeta_y_url_publica() -> None:
    assert validar_fuentes([{"tipo": "ventas", "carpeta": "/ventas/", "patron": "*.csv"}]) == [
        {"tipo": "ventas", "carpeta": "ventas", "patron": "*.csv"}
    ]
    assert validar_fuentes([{"tipo": "stock", "url": " https://exportaciones.cliente.cl/stock.csv "}]) == [
        {"tipo": "stock", "url": "https://exportaciones.cliente.cl/stock.csv"}
    ]


def test_de_una_carpeta_el_stock_toma_solo_la_foto_mas_reciente(tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    empresa = uuid4()
    monkeypatch.setenv(VARIABLE_CARPETA, str(tmp_path))
    carpeta = tmp_path / str(empresa) / "stock"
    carpeta.mkdir(parents=True)
    for n, nombre in enumerate(("stock_lunes.csv", "stock_martes.csv")):
        ruta = carpeta / nombre
        ruta.write_text(f"Código producto;Stock\nA;{n}\n", encoding="utf-8")
        os.utime(ruta, (1_000_000 + n, 1_000_000 + n))
    conector = ConectorArchivo(ClienteGrabado([]), empresa, [{"tipo": "stock", "carpeta": "stock", "patron": "*"}])
    assert [a.nombre for a in correr(conector.archivos())] == ["stock_martes.csv"]


def test_el_cursor_de_ventas_no_pasa_la_venta_omitida_mas_antigua() -> None:
    hoy, desde = date(2026, 11, 20), date(2026, 11, 1)
    limpio = ResumenTipo("ventas", guardadas=3)
    assert _ventas_hasta(limpio, desde, hoy) == hoy
    omitida = ResumenTipo("ventas", omitidas=2)
    omitida.anotar_omitida(date(2026, 11, 15))
    omitida.anotar_omitida(date(2026, 11, 12))
    assert _ventas_hasta(omitida, desde, hoy) == date(2026, 11, 12)
    assert "primera_omitida" not in omitida.a_json()
    sin_fecha = ResumenTipo("ventas", omitidas=1)
    sin_fecha.anotar_omitida(None)
    assert _ventas_hasta(sin_fecha, desde, hoy) == date(2026, 11, 2)  # la próxima vuelve a pedir desde `desde`


def test_el_cliente_real_descomprime_con_tope_y_rechaza_gzip_encadenado(monkeypatch: pytest.MonkeyPatch) -> None:
    """Revisión 12-12-2026 #9: httpx descomprimía cada trozo entero y encadenaba `gzip, gzip`; ahora se descomprime aquí con
    `max_length`, así una bomba no pide más memoria que el tope."""
    import gzip
    import tracemalloc

    from abasto_api.conectores import http as conector_http

    monkeypatch.setattr(conector_http, "RESPUESTA_MAX_BYTES", 100_000)
    bomba = gzip.compress(b"\0" * 50_000_000)
    doble = gzip.compress(gzip.compress(b"\0" * 1_000_000))
    normal = gzip.compress(b"codigo;stock\nP-1;3\n")

    def responder(pedido: httpx.Request) -> httpx.Response:
        if pedido.url.path == "/bomba.csv":  # como flujo: con `content=` httpx la descomprimiría al armar la respuesta de prueba
            return httpx.Response(200, headers={"content-encoding": "gzip"}, stream=_EnTrozos(bomba))
        if pedido.url.path == "/doble.csv":
            return httpx.Response(200, headers={"content-encoding": "gzip, gzip"}, content=doble)
        if pedido.url.path == "/br.csv":
            return httpx.Response(200, headers={"content-encoding": "br"}, content=b"???")
        return httpx.Response(200, headers={"content-encoding": "gzip"}, content=normal)

    async def publico(_host: str) -> list[str]:
        return ["93.184.216.34"]

    async def probar() -> None:
        async with httpx.AsyncClient(transport=_SinLeer(responder)) as cliente:
            real = ClienteHttpx(cliente, publico)
            tracemalloc.start()
            try:
                with pytest.raises(ErrorConector, match="demasiado grande"):
                    await real.pedir("GET", "https://exportaciones.cliente.cl/bomba.csv")
                _, pico = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
            assert pico < 5_000_000  # la bomba son 50 MB descomprimidos: nunca se arman
            for ruta in ("/doble.csv", "/br.csv"):
                with pytest.raises(ErrorConector, match="solo gzip"):
                    await real.pedir("GET", f"https://exportaciones.cliente.cl{ruta}")
            r = await real.pedir("GET", "https://exportaciones.cliente.cl/normal.csv")
            assert r.cuerpo == b"codigo;stock\nP-1;3\n"
            assert "content-encoding" not in {k.lower() for k in r.encabezados}

    correr(probar())


def test_las_urls_de_un_conector_tienen_tope_de_lo_que_traen_juntas(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tercera vuelta: se piden todas antes de guardar, y 20 fuentes de 20 MB eran 400 MB en memoria."""
    from abasto_api.conectores import archivo  # noqa: PLC0415
    from abasto_api.conectores.http import Respuesta  # noqa: PLC0415

    class Exportaciones:
        def __init__(self) -> None:
            self.pedidos = 0

        async def pedir(self, metodo: str, url: str, **_kwargs: Any) -> Respuesta:
            self.pedidos += 1
            return Respuesta(200, b"codigo;stock\n" + b"P-1;3\n" * 10)

    monkeypatch.setattr(archivo, "URLS_MAX_BYTES", 150)
    fuentes = [{"tipo": "ventas", "url": f"https://exportaciones.cliente.cl/v{n}.csv"} for n in range(5)]
    http = Exportaciones()
    with pytest.raises(ErrorConector, match="suman más de"):
        correr(ConectorArchivo(http, uuid4(), fuentes).archivos())
    assert http.pedidos == 3  # 73 bytes cada una: la tercera pasa el tope y no se piden las demás
    assert len(correr(ConectorArchivo(Exportaciones(), uuid4(), fuentes[:2]).archivos())) == 2


def test_los_archivos_de_una_carpeta_se_leen_recien_al_guardarlos(tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    empresa = uuid4()
    monkeypatch.setenv(VARIABLE_CARPETA, str(tmp_path))
    carpeta = tmp_path / str(empresa) / "ventas"
    carpeta.mkdir(parents=True)
    (carpeta / "ventas.csv").write_text("Código producto;Cantidad\nA;1\n", encoding="utf-8")
    (recibido,) = correr(
        ConectorArchivo(ClienteGrabado([]), empresa, [{"tipo": "ventas", "carpeta": "ventas", "patron": "*"}]).archivos()
    )
    assert recibido.contenido == b"" and recibido.ruta is not None  # no quedó en memoria
    assert recibido.leer() == (carpeta / "ventas.csv").read_bytes()
    import hashlib  # noqa: PLC0415

    assert recibido.huella == hashlib.sha256(recibido.leer()).hexdigest()


class _ExportacionLenta:
    """Responde después de `espera` s y anota cuántas descargas corrían a la vez."""

    def __init__(self, espera: float = 0.05) -> None:
        self.espera = espera
        self.a_la_vez = 0
        self.maximo = 0

    async def pedir(self, metodo: str, url: str, **_kwargs: Any) -> Any:
        from abasto_api.conectores.http import Respuesta  # noqa: PLC0415

        self.a_la_vez += 1
        self.maximo = max(self.maximo, self.a_la_vez)
        try:
            await asyncio.sleep(self.espera)
        finally:
            self.a_la_vez -= 1
        return Respuesta(200, b"codigo;stock\nP-1;3\n")


def test_las_descargas_por_url_van_de_a_una_en_todo_el_proceso() -> None:
    """Cuarta vuelta (T1): cada /probar tenía su tope de 40 MB, y 8 llamadas a la vez retenían 320 MB."""
    http = _ExportacionLenta()
    fuentes = [{"tipo": "ventas", "url": f"https://exportaciones.cliente.cl/v{n}.csv"} for n in range(2)]

    async def varias() -> list[Any]:
        return await asyncio.gather(*(ConectorArchivo(http, uuid4(), fuentes).archivos() for _ in range(6)))

    resultados = correr(varias())
    assert http.maximo == 1
    assert all(len(r) == 2 for r in resultados)


def test_una_descarga_por_url_queda_en_disco_y_no_en_memoria() -> None:
    (recibido,) = correr(
        ConectorArchivo(_ExportacionLenta(0), uuid4(), [{"tipo": "ventas", "url": "https://x.cliente.cl/v.csv"}]).archivos()
    )
    assert recibido.contenido == b"" and recibido.ruta is not None
    assert recibido.leer() == b"codigo;stock\nP-1;3\n" and recibido.tamano == len(recibido.leer())
    carpeta = recibido.ruta.parent
    del recibido
    assert not carpeta.exists()  # la carpeta temporal se borra cuando nadie usa el archivo


def test_una_descarga_que_gotea_se_corta_por_plazo_total(monkeypatch: pytest.MonkeyPatch) -> None:
    from abasto_api.conectores import archivo  # noqa: PLC0415

    monkeypatch.setattr(archivo, "PLAZO_DESCARGA_SEGUNDOS", 0.2)
    conector = ConectorArchivo(_ExportacionLenta(5), uuid4(), [{"tipo": "ventas", "url": "https://x.cliente.cl/v.csv"}])
    with pytest.raises(ErrorConector, match="tardó más") as error:
        correr(conector.archivos())
    assert error.value.transitorio
