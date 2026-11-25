"""Abastín con Gemini contra un transporte HTTP falso, la elección del proveedor y los precios. Nunca sale de este
equipo."""

import asyncio
import json
import logging
import traceback
from collections.abc import Callable, Mapping
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

import httpx
import pytest

from abasto_api.abastin import ia, precios
from abasto_api.abastin.herramientas import DEFINICIONES
from abasto_api.adaptadores import ia as proveedores
from abasto_api.adaptadores.claude.conversacion import MODELO as MODELO_CLAUDE
from abasto_api.adaptadores.claude.conversacion import ProveedorClaude
from abasto_api.adaptadores.gemini import conversacion as gemini
from abasto_api.adaptadores.gemini.conversacion import MAX_TOKENS, MODELO, ProveedorGemini

CLAVE = "clave-falsa-de-prueba-123"
USO = {
    "promptTokenCount": 1000,
    "cachedContentTokenCount": 200,
    "candidatesTokenCount": 100,
    "thoughtsTokenCount": 50,
    "totalTokenCount": 1150,
}
DATOS = {"codigo": "A1", "cantidad_a_comprar": 24.0, "valor_clp_sin_iva": 12500.0}
PREGUNTA = [{"role": "user", "content": "¿Qué compro?"}]


def _cuerpo(partes: list[Any], termino: str = "STOP", **extra: Any) -> dict[str, Any]:
    candidato = {"content": {"role": "model", "parts": partes}, "finishReason": termino}
    return {"candidates": [candidato], "usageMetadata": USO, "modelVersion": MODELO, "responseId": "r1", **extra}


def _funcion(nombre: str, argumentos: Any, identificador: str = "f1", firma: str | None = None) -> dict[str, Any]:
    parte: dict[str, Any] = {"functionCall": {"id": identificador, "name": nombre, "args": argumentos}}
    return parte if firma is None else {**parte, "thoughtSignature": firma}


class _Google:
    """Responde en orden lo que se le dio y guarda lo que recibió."""

    def __init__(self, *respuestas: httpx.Response | dict[str, Any] | Exception) -> None:
        self.respuestas = list(respuestas)
        self.pedidas: list[httpx.Request] = []

    def __call__(self, peticion: httpx.Request) -> httpx.Response:
        self.pedidas.append(peticion)
        respuesta = self.respuestas.pop(0) if len(self.respuestas) > 1 else self.respuestas[0]
        if isinstance(respuesta, Exception):
            raise respuesta
        return respuesta if isinstance(respuesta, httpx.Response) else httpx.Response(200, json=respuesta)

    def cuerpo(self, n: int) -> dict[str, Any]:
        datos: dict[str, Any] = json.loads(self.pedidas[n].content)
        return datos


class _Ejecutor:
    def __init__(self) -> None:
        self.pedidos: list[tuple[str, dict[str, Any]]] = []

    async def __call__(self, nombre: str, entrada: dict[str, Any]) -> Any:
        self.pedidos.append((nombre, entrada))
        return DATOS


async def _conversar(google: Callable[[httpx.Request], httpx.Response], ejecutor: _Ejecutor | None = None) -> ia.Respuesta:
    proveedor = ProveedorGemini(CLAVE, transporte=httpx.MockTransport(google))
    return await ia.conversar(proveedor, "sistema", DEFINICIONES, PREGUNTA, ejecutor or _Ejecutor())


@pytest.mark.anyio
async def test_respuesta_normal() -> None:
    google = _Google(_cuerpo([{"text": "pienso", "thought": True}, {"text": "Hola, ¿qué revisamos?"}]))
    respuesta = await _conversar(google)
    assert respuesta.texto == "Hola, ¿qué revisamos?" and respuesta.herramientas == ()
    peticion, cuerpo = google.pedidas[0], google.cuerpo(0)
    assert str(peticion.url) == f"https://generativelanguage.googleapis.com/v1beta/models/{MODELO}:generateContent"
    assert peticion.headers["x-goog-api-key"] == CLAVE and CLAVE not in peticion.content.decode()
    assert cuerpo["system_instruction"] == {"parts": [{"text": "sistema"}]}
    assert cuerpo["contents"] == [{"role": "user", "parts": [{"text": "¿Qué compro?"}]}]
    declaradas = cuerpo["tools"][0]["functionDeclarations"]
    assert [d["name"] for d in declaradas] == [d["name"] for d in DEFINICIONES]
    assert "additionalProperties" not in peticion.content.decode()
    [llamada] = respuesta.llamadas
    assert (llamada.tokens_entrada, llamada.tokens_cache_lectura, llamada.tokens_salida) == (800, 200, 150)
    assert (llamada.modelo, llamada.stop_reason, llamada.id_solicitud) == (MODELO, "STOP", "r1")


@pytest.mark.anyio
async def test_la_historia_usa_los_roles_de_gemini() -> None:
    google = _Google(_cuerpo([{"text": "ok"}]))
    mensajes = [*PREGUNTA, {"role": "assistant", "content": "Hola"}, {"role": "user", "content": "¿Y?"}]
    proveedor = ProveedorGemini(CLAVE, transporte=httpx.MockTransport(google))
    await ia.conversar(proveedor, "s", [], mensajes, _Ejecutor())
    assert [c["role"] for c in google.cuerpo(0)["contents"]] == ["user", "model", "user"]
    assert "tools" not in google.cuerpo(0)


@pytest.mark.anyio
async def test_llamada_a_herramienta_devuelve_el_contenido_con_su_firma() -> None:
    parte = _funcion("explicar_producto", {"busqueda": "A1"}, firma="firma-opaca")
    google = _Google(_cuerpo([parte]), _cuerpo([{"text": "Compra 24 unidades por $12.500."}]))
    ejecutor = _Ejecutor()
    respuesta = await _conversar(google, ejecutor)
    assert respuesta.texto == "Compra 24 unidades por $12.500."
    assert ejecutor.pedidos == [("explicar_producto", {"busqueda": "A1"})] and respuesta.herramientas == ("explicar_producto",)
    _, modelo, resultado = google.cuerpo(1)["contents"]
    assert modelo == {"role": "model", "parts": [parte]}
    assert resultado == {
        "role": "user",
        "parts": [{"functionResponse": {"id": "f1", "name": "explicar_producto", "response": {"result": DATOS}}}],
    }
    assert len(respuesta.llamadas) == 2


@pytest.mark.anyio
async def test_varias_herramientas_en_un_turno_vuelven_juntas_y_en_orden() -> None:
    partes = [
        _funcion("ver_tablero", {}, "a", "firma"),
        _funcion("explicar_linea_propuesta", {"numero_oc": 7.0, "busqueda": "A1"}, "b"),
    ]
    google = _Google(_cuerpo(partes), _cuerpo([{"text": "Listo."}]))
    ejecutor = _Ejecutor()
    await _conversar(google, ejecutor)
    assert ejecutor.pedidos == [("ver_tablero", {}), ("explicar_linea_propuesta", {"numero_oc": 7, "busqueda": "A1"})]
    ids = [p["functionResponse"]["id"] for p in google.cuerpo(1)["contents"][2]["parts"]]
    assert ids == ["a", "b"]


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("falla", "motivo", "intentos"),
    [
        (httpx.Response(429, text=f"detalle {CLAVE}"), ia.CON_DEMANDA, 3),
        (httpx.Response(500, text="x"), ia.FALLO, 1),
        (httpx.Response(503, text="x"), ia.FALLO, 3),
        (httpx.Response(400, json={"error": {"message": f"API key not valid: {CLAVE}"}}), ia.FALLO, 1),
        (httpx.Response(302, headers={"location": "https://otro.test/"}), ia.FALLO, 1),
        (httpx.Response(401, text="x"), ia.NO_DISPONIBLE, 1),
        (httpx.Response(403, text="x"), ia.NO_DISPONIBLE, 1),
        (httpx.ConnectError(f"sin red {CLAVE}"), ia.SIN_CONEXION, 3),
        (httpx.ConnectTimeout("x"), ia.SIN_CONEXION, 3),
        (httpx.PoolTimeout("x"), ia.SIN_CONEXION, 3),
    ],
)
async def test_los_errores_son_amables_y_nunca_muestran_la_clave(
    falla: Any, motivo: str, intentos: int, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ia, "ESPERAS_REINTENTO", (0, 0))
    caplog.set_level(logging.DEBUG)
    google = _Google(_cuerpo([_funcion("ver_tablero", {})]), falla)
    with pytest.raises(ia.IANoDisponibleError) as capturado:
        await _conversar(google)
    error = capturado.value
    assert error.motivo == motivo and len(error.llamadas) == 1  # la vuelta que sí respondió se cobra
    assert error.__cause__ is None and error.__context__ is None
    rastro = "".join(traceback.format_exception(error))
    assert CLAVE not in rastro + caplog.text + repr(error)
    assert all(CLAVE not in repr(r.__dict__) for r in caplog.records)
    assert len(google.pedidas) == 1 + intentos  # solo se reintenta lo pasajero; no sigue la redirección


@pytest.mark.anyio
@pytest.mark.parametrize(
    "falla",
    [
        httpx.ReadTimeout("tarde"),
        httpx.ReadError("cortada"),
        httpx.WriteTimeout("a medias"),
        httpx.WriteError("a medias"),
        httpx.RemoteProtocolError("cortada"),
        httpx.DecodingError("ilegible"),
    ],
)
async def test_una_peticion_enviada_sin_respuesta_se_cuenta_al_maximo(falla: httpx.HTTPError) -> None:
    google = _Google(_cuerpo([_funcion("ver_tablero", {})]), falla)
    with pytest.raises(ia.IANoDisponibleError) as capturado:
        await _conversar(google)
    assert capturado.value.motivo == ia.SIN_CONEXION and capturado.value.__context__ is None
    _, perdida = capturado.value.llamadas
    assert len(google.pedidas) == 2  # pudo cobrarse: no se reintenta
    assert perdida == ia.Llamada(MODELO, len(google.pedidas[1].content), MAX_TOKENS, 0, 0, None, None)


@pytest.mark.anyio
async def test_lo_apartado_es_lo_que_se_envia_y_toda_la_salida() -> None:
    google = _Google(_cuerpo([{"text": "ok"}]))
    charla = ProveedorGemini(CLAVE, transporte=httpx.MockTransport(google)).abrir("sistema", DEFINICIONES, PREGUNTA)
    maxima = charla.maxima()
    await charla.pedir()
    assert (maxima.modelo, maxima.tokens_salida) == (MODELO, MAX_TOKENS)
    assert maxima.tokens_entrada == len(google.pedidas[0].content)


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("version", "contado"),
    [
        (MODELO, MODELO),
        (f"models/{MODELO}", MODELO),
        (f"{MODELO}-001", MODELO),
        (f"models/{MODELO}-012", MODELO),
        (None, MODELO),
        (f"{MODELO}-preview", f"{MODELO}-preview"),
        (f"{MODELO}-lite-001", f"{MODELO}-lite-001"),
        (f"{MODELO}-0001", f"{MODELO}-0001"),
        ("gemini-3.5-pro-001", "gemini-3.5-pro-001"),
        ("gemini-3.6-flash-001", "gemini-3.6-flash-001"),
    ],
)
async def test_una_version_numerada_del_modelo_pedido_tiene_su_precio(version: str | None, contado: str) -> None:
    [llamada] = (await _conversar(_Google(_cuerpo([{"text": "ok"}], modelVersion=version)))).llamadas
    assert llamada.modelo == contado
    esperado = precios.PRECIOS[MODELO][0][1] if contado == MODELO else precios.CONSERVADOR
    assert precios.precio_de(llamada.modelo, {}, date(2026, 12, 1)) == esperado


@pytest.mark.anyio
async def test_por_un_socket_real_los_registros_de_httpx_y_httpcore_no_muestran_la_clave(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Contra un servidor de este equipo que corta sin responder: nivel DEBUG y la falla completa."""
    caplog.set_level(logging.DEBUG)
    recibido: list[bytes] = []

    async def cortar(lector: asyncio.StreamReader, escritor: asyncio.StreamWriter) -> None:
        recibido.append(await lector.readuntil(b"\r\n\r\n"))
        escritor.close()

    servidor = await asyncio.start_server(cortar, "127.0.0.1", 0)
    async with servidor:
        puerto = servidor.sockets[0].getsockname()[1]
        monkeypatch.setattr(gemini, "URL", f"http://127.0.0.1:{puerto}/{{modelo}}")
        with pytest.raises(ia.IANoDisponibleError) as capturado:
            await ProveedorGemini(CLAVE).abrir("s", [], PREGUNTA).pedir()
    assert CLAVE.encode() in recibido[0] and capturado.value.cobrada is not None
    assert any(r.name.startswith("httpcore") for r in caplog.records)
    assert CLAVE not in caplog.text and all(CLAVE not in repr(r.__dict__) for r in caplog.records)
    assert CLAVE not in "".join(traceback.format_exception(capturado.value))


def test_el_repr_no_muestra_la_clave() -> None:
    proveedor = ProveedorGemini(CLAVE)
    assert CLAVE not in repr(proveedor) + repr(proveedor.abrir("s", [], []))


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("cuerpo", "texto"),
    [
        ({"promptFeedback": {"blockReason": "SAFETY"}, "usageMetadata": USO}, ia.NEGATIVA),
        (_cuerpo([{"text": "algo"}], "SAFETY"), ia.NEGATIVA),
        (_cuerpo([], "PROHIBITED_CONTENT"), ia.NEGATIVA),
        (_cuerpo([]), ia.VACIA),
        (_cuerpo([{"text": "  "}]), ia.VACIA),
        (_cuerpo([{"text": "solo pienso", "thought": True}], "MAX_TOKENS"), ia.VACIA),
        (_cuerpo([{"text": "x"}], "MALFORMED_FUNCTION_CALL"), ia.VACIA),
        (_cuerpo([_funcion("ver_tablero", {})], "MAX_TOKENS"), ia.VACIA),
        ({"candidates": [], "usageMetadata": USO}, ia.VACIA),
        ({"candidates": "raro", "usageMetadata": "raro"}, ia.VACIA),
        ([1, 2], ia.VACIA),
    ],
)
async def test_respuesta_bloqueada_o_vacia(cuerpo: Any, texto: str) -> None:
    ejecutor = _Ejecutor()
    respuesta = await _conversar(_Google(httpx.Response(200, json=cuerpo)), ejecutor)
    assert respuesta.texto == texto and ejecutor.pedidos == []
    assert len(respuesta.llamadas) == 1 and respuesta.llamadas[0].tokens_entrada > 0


@pytest.mark.anyio
async def test_un_200_ilegible_o_sin_uso_se_cuenta_al_maximo_nunca_cero() -> None:
    for respuesta_http in (httpx.Response(200, text="<html>"), httpx.Response(200, json={"candidates": []})):
        google = _Google(respuesta_http)
        [llamada] = (await _conversar(google)).llamadas
        assert llamada.tokens_entrada == len(google.pedidas[0].content) and llamada.tokens_salida == MAX_TOKENS
        assert precios.costo(llamada, precios.precio_de(llamada.modelo, {})) > 0


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("nombre", "argumentos"),
    [
        ("explicar_producto", {}),
        ("explicar_producto", {"busqueda": 5}),
        ("explicar_producto", {"busqueda": "A1", "empresa_id": "otra"}),
        ("explicar_producto", "A1"),
        ("preparar_aprobacion", {"numero_oc": "7"}),
        ("preparar_aprobacion", {"numero_oc": True}),
        ("preparar_aprobacion", {"numero_oc": 7.5}),
        ("ver_sugerencias", {"solo_riesgo": "si"}),
        ("aprobar_orden", {"numero_oc": 7}),
    ],
)
async def test_argumentos_invalidos_no_ejecutan_nada_ni_respaldan_cifras(nombre: str, argumentos: Any) -> None:
    google = _Google(_cuerpo([_funcion(nombre, argumentos)]), _cuerpo([{"text": "Son 7.777 unidades."}]))
    ejecutor = _Ejecutor()
    respuesta = await _conversar(google, ejecutor)
    assert ejecutor.pedidos == [] and respuesta.herramientas == ()
    devuelto = google.cuerpo(1)["contents"][2]["parts"][0]["functionResponse"]
    assert "error" in devuelto["response"]["result"]
    assert respuesta.texto == ia.RESPUESTA_SEGURA


@pytest.mark.anyio
async def test_una_cifra_inventada_no_llega_a_la_persona() -> None:
    google = _Google(_cuerpo([_funcion("ver_sugerencias", {})]), _cuerpo([{"text": "Compra 30 por $15.000."}]))
    assert (await _conversar(google)).texto == ia.RESPUESTA_SEGURA


@pytest.mark.anyio
async def test_una_cifra_cortada_por_el_tope_de_salida_tambien_se_frena() -> None:
    google = _Google(_cuerpo([_funcion("ver_sugerencias", {})]), _cuerpo([{"text": "Compra 24 por $12.5"}], "MAX_TOKENS"))
    assert (await _conversar(google)).texto == ia.RESPUESTA_SEGURA


@pytest.mark.anyio
async def test_el_limite_de_vueltas_vale_para_gemini() -> None:
    google = _Google(_cuerpo([_funcion("ver_tablero", {})]))
    respuesta = await _conversar(google)
    assert respuesta.texto == ia.ENREDADO and len(google.pedidas) == ia.MAX_VUELTAS == len(respuesta.llamadas)


@pytest.mark.anyio
@pytest.mark.parametrize(
    "uso",
    [
        {"promptTokenCount": 1000},
        {"promptTokenCount": 1000, "totalTokenCount": 1000},
        {"promptTokenCount": 1000, "candidatesTokenCount": 0, "thoughtsTokenCount": 0},
        {"promptTokenCount": 1000, "candidatesTokenCount": "raro"},
    ],
)
async def test_con_uso_de_entrada_y_sin_uso_de_salida_se_cuenta_toda_la_salida(uso: dict[str, Any]) -> None:
    [llamada] = (await _conversar(_Google(_cuerpo([{"text": "Hola"}], usageMetadata=uso)))).llamadas
    assert (llamada.tokens_entrada, llamada.tokens_salida) == (1000, MAX_TOKENS)


def test_lo_apartado_cubre_que_responda_un_modelo_sin_precio() -> None:
    caro = dict.fromkeys(precios.TIPOS, 99.0)
    for tabla in ({}, {"caro": caro}):
        apartado = precios.precio_reserva(MODELO, tabla)
        for respondio in (MODELO, "gemini-nuevo-9", "gemini-3.5-flash-lite"):
            real = precios.precio_de(respondio, tabla)
            assert all(apartado[t] >= real[t] for t in precios.TIPOS)
    assert precios.precio_reserva(MODELO, {MODELO: caro}) == caro


def _llamada(modelo: str) -> ia.Llamada:
    return ia.Llamada(modelo, 1_000_000, 1_000_000, 1_000_000, 0, None, None)


def test_costo_con_el_precio_del_modelo_usado_y_su_fecha() -> None:
    antes = precios.precio_de(MODELO, {}, date(2026, 12, 30))
    despues = precios.precio_de(MODELO, {}, date(2027, 1, 1))
    assert precios.costo(_llamada(MODELO), antes) == Decimal("4.575000")
    assert precios.costo(_llamada(MODELO), despues) == Decimal("9.150000")


def test_un_modelo_sin_precio_se_cuenta_al_mas_caro_nunca_cero() -> None:
    barato = {"entrada": 0.1, "salida": 0.5, "lectura_cache": 0.01, "escritura_cache_5min": 0.1}
    tablas: list[Mapping[str, precios.Precio]] = [{}, {"otro": barato}, {"raro": {"entrada": 0.0}}]
    for tabla in tablas:
        assert precios.precio_de("raro", tabla) == precios.CONSERVADOR
    caro = dict.fromkeys(precios.TIPOS, 99.0)
    assert precios.precio_de("raro", {"caro": caro}) == caro
    assert precios.precio_de("x", {"x": barato}) == barato


@pytest.mark.parametrize("opcion", proveedores.PROVEEDORES.values())
def test_todo_modelo_elegible_tiene_precio(opcion: proveedores.Opcion) -> None:
    assert opcion.modelo_defecto in opcion.modelos
    if opcion.variable_clave == "GEMINI_API_KEY":
        assert opcion.modelos == set(precios.PRECIOS)


def test_claude_sigue_siendo_el_valor_por_defecto() -> None:
    for entorno in ({}, {"ABASTO_IA_PROVEEDOR": " ", "ABASTO_IA_MODELO": ""}, {"ABASTO_IA_PROVEEDOR": "Claude"}):
        elegido = proveedores.elegir(entorno)
        assert elegido is not None and elegido[1] == MODELO_CLAUDE
        assert isinstance(proveedores.crear(None, entorno | {"ANTHROPIC_API_KEY": CLAVE}), ProveedorClaude)


def test_gemini_por_configuracion() -> None:
    entorno = {"ABASTO_IA_PROVEEDOR": "gemini", "GEMINI_API_KEY": CLAVE, "ABASTO_AMBIENTE": "local"}
    assert isinstance(proveedores.crear(None, entorno), ProveedorGemini)
    assert isinstance(proveedores.crear(None, entorno | {"ABASTO_IA_MODELO": "gemini-3.5-flash-lite"}), ProveedorGemini)


EMPRESA = UUID("11111111-1111-4111-8111-11111111111a")
OTRA = UUID("22222222-2222-4222-8222-22222222222b")
GEMINI = {"ABASTO_IA_PROVEEDOR": "gemini", "GEMINI_API_KEY": CLAVE}


@pytest.mark.parametrize("ambiente", [{}, {"ABASTO_AMBIENTE": "pruebas"}, {"ABASTO_AMBIENTE": "produccion"}])
def test_fuera_de_local_gemini_exige_su_modo(ambiente: dict[str, str], caplog: pytest.LogCaptureFixture) -> None:
    proveedores._avisar.cache_clear()
    entorno = GEMINI | ambiente | {"ABASTO_GEMINI_EMPRESAS_SIMULADAS": str(EMPRESA)}
    assert proveedores.crear(EMPRESA, entorno) is None
    for modo in ("", "no", "si", "gratis", "solo-simulados", CLAVE):
        assert proveedores.crear(EMPRESA, entorno | {"ABASTO_GEMINI_MODO": modo}) is None
    assert "ABASTO_GEMINI_MODO" in caplog.text and CLAVE not in caplog.text
    for empresa in (EMPRESA, OTRA):
        assert isinstance(proveedores.crear(empresa, entorno | {"ABASTO_GEMINI_MODO": " Pagado "}), ProveedorGemini)
        assert isinstance(proveedores.crear(empresa, ambiente | {"ANTHROPIC_API_KEY": CLAVE}), ProveedorClaude)


@pytest.mark.parametrize("ambiente", ["produccion", "local"])
def test_solo_simulados_admite_solo_las_empresas_de_la_lista(ambiente: str) -> None:
    entorno = GEMINI | {"ABASTO_GEMINI_MODO": "solo_simulados", "ABASTO_AMBIENTE": ambiente}
    for lista in (f"{EMPRESA}", f" {str(EMPRESA).upper()} , 33333333-3333-4333-8333-333333333333"):
        con_lista = entorno | {"ABASTO_GEMINI_EMPRESAS_SIMULADAS": lista}
        assert isinstance(proveedores.crear(EMPRESA, con_lista), ProveedorGemini)
        assert proveedores.crear(OTRA, con_lista) is None
        assert proveedores.crear(None, con_lista) is None


@pytest.mark.parametrize(
    "lista", [None, "", " ", ",", "*", "todas", f"{EMPRESA},", f"{EMPRESA},x", f"{EMPRESA} {OTRA}", f"{{{EMPRESA}}}", EMPRESA.hex]
)
def test_una_lista_vacia_o_con_un_error_no_admite_a_nadie(lista: str | None, caplog: pytest.LogCaptureFixture) -> None:
    proveedores._avisar.cache_clear()
    entorno = GEMINI | {"ABASTO_GEMINI_MODO": "solo_simulados", "ABASTO_AMBIENTE": "produccion"}
    if lista is not None:
        entorno["ABASTO_GEMINI_EMPRESAS_SIMULADAS"] = lista
    assert proveedores.crear(EMPRESA, entorno) is None
    assert "ABASTO_GEMINI_EMPRESAS_SIMULADAS" in caplog.text and str(EMPRESA) not in caplog.text


@pytest.mark.parametrize(
    "entorno",
    [
        {},
        {"ABASTO_IA_PROVEEDOR": "gemini"},
        {"ABASTO_IA_PROVEEDOR": "gemini", "ANTHROPIC_API_KEY": CLAVE},
        {"ABASTO_IA_PROVEEDOR": "gemini", "GEMINI_API_KEY": "  "},
        {"ABASTO_IA_PROVEEDOR": "gemini", "GEMINI_API_KEY": CLAVE + "\nx"},
        {"ABASTO_IA_PROVEEDOR": "gemini", "GEMINI_API_KEY": CLAVE + "ñ"},
        {"ABASTO_IA_PROVEEDOR": CLAVE, "GEMINI_API_KEY": CLAVE, "ANTHROPIC_API_KEY": CLAVE},
        {"ABASTO_IA_PROVEEDOR": "gemini", "ABASTO_IA_MODELO": "gemini-desconocido", "GEMINI_API_KEY": CLAVE},
        {"ABASTO_IA_PROVEEDOR": "gemini", "ABASTO_IA_MODELO": "../otro", "GEMINI_API_KEY": CLAVE},
        {"ABASTO_IA_MODELO": CLAVE, "ANTHROPIC_API_KEY": CLAVE},
        {"ABASTO_IA_MODELO": MODELO, "ANTHROPIC_API_KEY": CLAVE},
    ],
)
def test_configuracion_invalida_no_crea_proveedor_ni_registra_valores(
    entorno: dict[str, str], caplog: pytest.LogCaptureFixture
) -> None:
    proveedores._avisar.cache_clear()
    with caplog.at_level(logging.WARNING, logger="abasto_api.adaptadores.ia"):
        assert proveedores.crear(None, entorno) is None
    assert CLAVE not in caplog.text
