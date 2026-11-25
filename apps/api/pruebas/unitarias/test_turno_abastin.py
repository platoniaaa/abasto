"""El turno de Abastín bajo falla: lo pagado siempre se anota, el tope se mira antes de cada vuelta y hay límites y plazo."""

import asyncio
import json
from collections.abc import Awaitable, Callable, Sequence
from types import SimpleNamespace
from typing import Any

import anthropic
import httpx2
import pytest

from abasto_api.abastin import ia
from abasto_api.abastin.conversaciones import VIGENCIA_RESERVA_SEGUNDOS
from abasto_api.adaptadores.claude import conversacion as claude

ESPERAS = ia.ESPERAS_REINTENTO


@pytest.fixture(autouse=True)
def _sin_esperas(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ia, "ESPERAS_REINTENTO", (0, 0))


def _llamada(n: int) -> ia.Llamada:
    return ia.Llamada("m", n, 0, 0, 0, None, None)


MAXIMA = _llamada(999)


class _Charla:
    """Cada paso es un turno, una excepción o una función que no vuelve (un proveedor colgado). El último se repite."""

    def __init__(self, pasos: list[Any]) -> None:
        self.pasos = pasos
        self.entregado: list[Sequence[tuple[ia.Pedido, str]]] = []

    def maxima(self) -> ia.Llamada:
        return MAXIMA

    async def pedir(self) -> ia.Turno:
        paso = self.pasos.pop(0) if len(self.pasos) > 1 else self.pasos[0]
        if isinstance(paso, BaseException):
            raise paso
        if not isinstance(paso, ia.Turno):
            await paso()
        assert isinstance(paso, ia.Turno)
        return paso

    def entregar(self, resultados: Sequence[tuple[ia.Pedido, str]]) -> None:
        self.entregado.append(resultados)


class _Proveedor:
    def __init__(self, *pasos: Any) -> None:
        self.charla = _Charla(list(pasos))

    def abrir(self, sistema: str, herramientas: list[dict[str, Any]], mensajes: list[dict[str, Any]]) -> _Charla:
        return self.charla


class _Libreta:
    """Deja `cupos` vueltas; anota lento, para que una cancelación pueda caer en medio."""

    def __init__(self, cupos: int = 99) -> None:
        self.cupos = cupos
        self.apartadas: list[ia.Llamada] = []
        self.anotadas: list[ia.Llamada] = []

    async def apartar(self, maxima: ia.Llamada) -> bool:
        self.apartadas.append(maxima)
        self.cupos -= 1
        return self.cupos >= 0

    async def anotar(self, llamada: ia.Llamada) -> None:
        await asyncio.sleep(0.05)
        self.anotadas.append(llamada)


def _pide(n: int = 1) -> ia.Turno:
    return ia.Turno("herramientas", _llamada(1), pedidos=tuple(ia.Pedido(str(i), "ver_tablero") for i in range(n)))


FINAL = ia.Turno("final", _llamada(2), texto="Hola")


async def _nada(_nombre: str, _entrada: dict[str, Any]) -> Any:
    return {}


async def _colgado(*_: Any) -> Any:
    await asyncio.sleep(60)


async def _conversar(
    proveedor: ia.ProveedorIA, libreta: _Libreta, ejecutar: Callable[[str, dict[str, Any]], Awaitable[Any]] = _nada
) -> ia.Respuesta:
    return await ia.conversar(proveedor, "s", [], [{"role": "user", "content": "hola"}], ejecutar, libreta)


@pytest.mark.anyio
async def test_una_herramienta_que_falla_no_pierde_lo_pagado() -> None:
    async def explota(_nombre: str, _entrada: dict[str, Any]) -> Any:
        raise RuntimeError("base caída")

    libreta = _Libreta()
    with pytest.raises(RuntimeError):
        await _conversar(_Proveedor(_pide(), FINAL), libreta, explota)
    assert libreta.anotadas == [_llamada(1)]


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("pasos", "espera", "anotada"),
    [
        ((_pide(), FINAL), 0.3, _llamada(1)),  # corriendo la herramienta
        ((_pide(), FINAL), 0.02, _llamada(1)),  # anotando lo pagado
        ((_colgado,), 0.1, MAXIMA),  # esperando al modelo: pudo cobrarse
    ],
)
async def test_cancelar_no_pierde_lo_pagado_ni_con_dos_cancelaciones(
    pasos: tuple[Any, ...], espera: float, anotada: ia.Llamada
) -> None:
    libreta = _Libreta()
    tarea = asyncio.create_task(_conversar(_Proveedor(*pasos), libreta, _colgado))
    await asyncio.sleep(espera)
    tarea.cancel()
    await asyncio.sleep(0.01)
    tarea.cancel()
    with pytest.raises(asyncio.CancelledError):
        await tarea
    assert libreta.anotadas == [anotada]


@pytest.mark.anyio
async def test_una_falla_inesperada_del_adaptador_cuenta_el_maximo() -> None:
    libreta = _Libreta()
    with pytest.raises(KeyError):
        await _conversar(_Proveedor(_pide(), KeyError("x")), libreta)
    assert libreta.anotadas == [_llamada(1), MAXIMA]


@pytest.mark.anyio
@pytest.mark.parametrize(("cobrada", "esperado"), [(None, [_llamada(1)]), (MAXIMA, [_llamada(1), MAXIMA])])
async def test_una_falla_avisada_cuenta_solo_lo_que_pudo_cobrarse(cobrada: ia.Llamada | None, esperado: list[ia.Llamada]) -> None:
    libreta = _Libreta()
    with pytest.raises(ia.IANoDisponibleError) as error:
        await _conversar(_Proveedor(_pide(), ia.IANoDisponibleError(ia.FALLO, cobrada)), libreta)
    assert libreta.anotadas == esperado and error.value.llamadas == tuple(esperado)


def _ocupado() -> ia.IANoDisponibleError:
    return ia.IANoDisponibleError(ia.CON_DEMANDA, reintentable=True)


@pytest.mark.anyio
async def test_una_falla_no_cobrada_se_reintenta_dos_veces_y_se_aparta_cada_vez() -> None:
    libreta = _Libreta()
    assert (await _conversar(_Proveedor(_ocupado(), _ocupado(), FINAL), libreta)).texto == "Hola"
    assert libreta.apartadas == [MAXIMA] * 3 and libreta.anotadas == [_llamada(2)]
    libreta = _Libreta()
    with pytest.raises(ia.IANoDisponibleError) as error:
        await _conversar(_Proveedor(_ocupado()), libreta)
    assert error.value.motivo == ia.CON_DEMANDA and libreta.apartadas == [MAXIMA] * 3 and libreta.anotadas == []


@pytest.mark.anyio
async def test_un_reintento_que_no_cabe_en_el_tope_no_se_hace() -> None:
    libreta = _Libreta(cupos=1)
    assert (await _conversar(_Proveedor(_ocupado(), FINAL), libreta)).sin_presupuesto
    assert libreta.apartadas == [MAXIMA] * 2 and libreta.anotadas == []


@pytest.mark.anyio
async def test_lo_que_pudo_cobrarse_no_se_reintenta() -> None:
    for falla in (ia.IANoDisponibleError(ia.SIN_CONEXION, MAXIMA, reintentable=True), ia.IANoDisponibleError(ia.FALLO)):
        libreta = _Libreta()
        with pytest.raises(ia.IANoDisponibleError):
            await _conversar(_Proveedor(falla, FINAL), libreta)
        assert libreta.apartadas == [MAXIMA]


@pytest.mark.anyio
async def test_los_reintentos_caben_en_el_plazo(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ia, "PLAZO_SEGUNDOS", 0.2)
    monkeypatch.setattr(ia, "ESPERAS_REINTENTO", (30, 30))
    libreta = _Libreta()
    with pytest.raises(ia.IANoDisponibleError) as error:
        await _conversar(_Proveedor(_ocupado(), FINAL), libreta)
    assert error.value.motivo == ia.TARDE and libreta.anotadas == []


def test_las_esperas_son_dos_y_cortas() -> None:
    assert len(ESPERAS) == 2 and 0 < sum(ESPERAS) < 10


@pytest.mark.anyio
async def test_sin_presupuesto_para_otra_vuelta_no_llama() -> None:
    libreta = _Libreta(cupos=1)
    respuesta = await _conversar(_Proveedor(_pide(), FINAL), libreta)
    assert respuesta.sin_presupuesto and libreta.anotadas == [_llamada(1)] and libreta.apartadas == [MAXIMA, MAXIMA]
    libreta = _Libreta(cupos=0)
    assert (await _conversar(_Proveedor(FINAL), libreta)).sin_presupuesto and libreta.anotadas == []


@pytest.mark.anyio
async def test_limite_de_herramientas_por_vuelta_y_en_total() -> None:
    corridas = 0

    async def cuenta(_nombre: str, _entrada: dict[str, Any]) -> Any:
        nonlocal corridas
        corridas += 1
        return {}

    proveedor = _Proveedor(_pide(50), FINAL)
    await _conversar(proveedor, _Libreta(), cuenta)
    assert corridas == ia.MAX_HERRAMIENTAS_VUELTA
    [entregado] = proveedor.charla.entregado
    assert len(entregado) == 50 and all("error" in json.loads(c) for _, c in entregado[ia.MAX_HERRAMIENTAS_VUELTA :])
    corridas = 0
    respuesta = await _conversar(_Proveedor(_pide(50)), _Libreta(), cuenta)
    assert corridas == ia.MAX_HERRAMIENTAS == len(respuesta.herramientas)


@pytest.mark.anyio
@pytest.mark.parametrize("donde", ["modelo", "herramienta"])
async def test_el_plazo_cubre_al_modelo_y_a_las_herramientas(monkeypatch: pytest.MonkeyPatch, donde: str) -> None:
    monkeypatch.setattr(ia, "PLAZO_SEGUNDOS", 0.2)
    libreta = _Libreta()
    proveedor = _Proveedor(_pide(), _colgado) if donde == "modelo" else _Proveedor(_pide())
    with pytest.raises(ia.IANoDisponibleError) as error:
        await _conversar(proveedor, libreta, _nada if donde == "modelo" else _colgado)
    assert error.value.motivo == ia.TARDE
    esperado = [_llamada(1), MAXIMA] if donde == "modelo" else [_llamada(1)]
    assert libreta.anotadas == esperado and error.value.llamadas == tuple(esperado)


@pytest.mark.anyio
async def test_un_timeout_de_una_herramienta_no_se_confunde_con_el_plazo() -> None:
    async def tarda(_nombre: str, _entrada: dict[str, Any]) -> Any:
        raise TimeoutError

    with pytest.raises(TimeoutError):
        await _conversar(_Proveedor(_pide()), _Libreta(), tarda)


def test_el_plazo_es_menor_que_la_reserva() -> None:
    assert ia.PLAZO_SEGUNDOS + 60 <= VIGENCIA_RESERVA_SEGUNDOS


def _cliente_claude(resultado: Any) -> Any:
    async def create(**_: Any) -> Any:
        if isinstance(resultado, Exception):
            raise resultado
        return resultado

    return SimpleNamespace(messages=SimpleNamespace(create=create))


@pytest.mark.anyio
@pytest.mark.parametrize(
    "uso", [None, SimpleNamespace(), SimpleNamespace(input_tokens=0, output_tokens=0), SimpleNamespace(input_tokens=10)]
)
async def test_claude_sin_uso_cuenta_el_maximo(uso: Any) -> None:
    respuesta = SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="Hola")], usage=uso)
    charla = claude.ProveedorClaude(_cliente_claude(respuesta)).abrir("sistema", [], [{"role": "user", "content": "hola"}])
    maxima = charla.maxima()
    llamada = (await charla.pedir()).llamada
    assert llamada.tokens_salida == claude.MAX_TOKENS == maxima.tokens_salida
    assert llamada.tokens_entrada == (getattr(uso, "input_tokens", 0) or maxima.tokens_entrada) > 0


@pytest.mark.anyio
async def test_claude_con_toda_la_entrada_en_cache_usa_el_uso_informado() -> None:
    uso = SimpleNamespace(input_tokens=0, output_tokens=5, cache_read_input_tokens=70, cache_creation_input_tokens=0)
    respuesta = SimpleNamespace(stop_reason="end_turn", content=[], usage=uso)
    charla = claude.ProveedorClaude(_cliente_claude(respuesta)).abrir("s", [], [])
    llamada = (await charla.pedir()).llamada
    assert (llamada.tokens_entrada, llamada.tokens_cache_lectura, llamada.tokens_salida) == (0, 70, 5)


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("falla", "cobra"),
    [
        ("ConnectError", False),
        ("ConnectTimeout", False),
        ("PoolTimeout", False),
        ("ReadTimeout", True),
        ("WriteError", True),
        ("RemoteProtocolError", True),
    ],
)
async def test_claude_distingue_no_conectar_de_no_recibir_respuesta(falla: str, cobra: bool) -> None:
    """Con el SDK de verdad sobre un transporte falso: sus errores de conexión, tal como los arma."""
    intentos = 0

    class Transporte(httpx2.AsyncBaseTransport):
        async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
            nonlocal intentos
            intentos += 1
            raise getattr(httpx2, falla)("x")

    cliente = anthropic.AsyncAnthropic(
        api_key="clave-falsa", max_retries=0, http_client=httpx2.AsyncClient(transport=Transporte())
    )
    charla = claude.ProveedorClaude(cliente).abrir("s", [], [{"role": "user", "content": "hola"}])
    with pytest.raises(ia.IANoDisponibleError) as capturado:
        await charla.pedir()
    assert capturado.value.motivo == ia.SIN_CONEXION and intentos == 1
    assert capturado.value.cobrada == (charla.maxima() if cobra else None)
    assert capturado.value.reintentable is not cobra
    assert capturado.value.__context__ is None and capturado.value.__cause__ is None


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("codigo", "reintenta"),
    [(429, True), (500, True), (503, True), (529, True), (400, False), (401, False), (403, False), (413, False)],
)
async def test_claude_reintenta_solo_lo_pasajero(codigo: int, reintenta: bool) -> None:
    class Transporte(httpx2.AsyncBaseTransport):
        async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
            return httpx2.Response(codigo, json={"type": "error", "error": {"type": "x", "message": "x"}}, request=request)

    cliente = anthropic.AsyncAnthropic(
        api_key="clave-falsa", max_retries=0, http_client=httpx2.AsyncClient(transport=Transporte())
    )
    charla = claude.ProveedorClaude(cliente).abrir("s", [], [{"role": "user", "content": "hola"}])
    with pytest.raises(ia.IANoDisponibleError) as capturado:
        await charla.pedir()
    assert capturado.value.reintentable is reintenta and capturado.value.cobrada is None


def test_el_cliente_de_claude_no_reintenta_por_su_cuenta() -> None:
    cliente: Any = claude.crear_cliente("clave-falsa")
    assert cliente.max_retries == 0 and cliente.timeout == claude.SEGUNDOS_ESPERA < ia.PLAZO_SEGUNDOS
