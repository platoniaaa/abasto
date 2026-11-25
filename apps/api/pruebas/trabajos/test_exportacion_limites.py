# ruff: noqa: F811 -- la fixture `mundo` se importa y se pide por nombre
"""Los límites de la exportación completa: cola, una por empresa, tiempo, disco, descarga lenta y permiso tras la espera."""

import asyncio
import gc
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import UUID

import psycopg
import pytest
from aislamiento.test_exportacion_empresa import _contexto
from trabajos.test_borrado_empresa import Mundo, mundo  # noqa: F401 -- la fixture se registra al importarla

from abasto_api.empresas import exportacion
from abasto_api.empresas.exportacion import ExportacionLista, exportar_empresa
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.rutas.datos_empresa import DescargaAcotada


@pytest.fixture(autouse=True)
def carpeta_temporal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Todo archivo temporal de la prueba cae aquí: al final no puede quedar ninguno."""
    carpeta = tmp_path / "temporales"
    carpeta.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(carpeta))
    return carpeta


def _pedir(mundo: Mundo, empresa: Any, **k: Any) -> Any:
    return exportar_empresa(mundo.motores.api, _contexto(empresa.id, empresa.administrador), **k)


async def _codigo(corrutina: Any) -> tuple[CodigoError, int | None]:
    with pytest.raises(ErrorAbasto) as error:
        await corrutina
    return error.value.codigo, error.value.reintentar_en_segundos


def _lento(monkeypatch: pytest.MonkeyPatch, antes: Callable[[], Any] | None = None) -> asyncio.Event:
    """La primera tabla espera a que la prueba suelte el evento: la exportación queda «en curso»."""
    suelta = asyncio.Event()
    real = exportacion._escribir_tabla

    async def escribir(*args: Any) -> int:
        if antes is not None:
            antes()
        await suelta.wait()
        return await real(*args)

    monkeypatch.setattr(exportacion, "_escribir_tabla", escribir)
    return suelta


@pytest.mark.bd
async def test_una_exportacion_activa_por_empresa_hasta_que_termina_la_descarga(mundo: Mundo, carpeta_temporal: Path) -> None:
    a, b = mundo.datos.a, mundo.datos.b
    lista = await _pedir(mundo, a)
    codigo, espera = await _codigo(_pedir(mundo, a))  # la primera aún se está descargando
    assert codigo is CodigoError.DEMASIADAS_SOLICITUDES and espera
    (await _pedir(mundo, b)).cerrar()  # la otra empresa no espera por A
    lista.cerrar()
    lista.cerrar()  # repetirlo no libera el lugar de otra
    (await _pedir(mundo, a)).cerrar()
    assert list(carpeta_temporal.iterdir()) == []  # noqa: ASYNC240


@pytest.mark.bd
async def test_otra_instancia_exportando_la_misma_empresa_tambien_la_frena(mundo: Mundo) -> None:
    a = mundo.datos.a
    with psycopg.connect(mundo.base.api) as otra:
        otra.execute("SELECT pg_advisory_xact_lock(hashtextextended('empresa.exportar:' || %s::text, 0))", (a.id,))
        assert (await _codigo(_pedir(mundo, a)))[0] is CodigoError.DEMASIADAS_SOLICITUDES
    (await _pedir(mundo, a)).cerrar()


@pytest.mark.bd
async def test_la_cola_y_la_espera_tienen_tope(mundo: Mundo, monkeypatch: pytest.MonkeyPatch) -> None:
    a, b = mundo.datos.a, mundo.datos.b
    monkeypatch.setattr(exportacion, "ESPERA_MAXIMA", 0.3)
    suelta = _lento(monkeypatch)
    primera = asyncio.create_task(_pedir(mundo, a))
    await asyncio.sleep(0.2)
    inicio = time.monotonic()
    codigo, espera = await _codigo(_pedir(mundo, b))  # espera su turno y se cansa
    assert codigo is CodigoError.SERVICIO_NO_DISPONIBLE and espera and time.monotonic() - inicio < 5
    monkeypatch.setattr(exportacion, "MAXIMO_EN_COLA", 1)
    inicio = time.monotonic()
    codigo, _ = await _codigo(_pedir(mundo, b))  # sin lugar en la cola: ni espera
    assert codigo is CodigoError.SERVICIO_NO_DISPONIBLE and time.monotonic() - inicio < 0.25
    suelta.set()
    (await primera).cerrar()
    (await _pedir(mundo, b)).cerrar()


@pytest.mark.bd
async def test_un_tope_de_tiempo_total_y_la_conexion_queda_sana(
    mundo: Mundo,
    monkeypatch: pytest.MonkeyPatch,
    carpeta_temporal: Path,
) -> None:
    a = mundo.datos.a
    with monkeypatch.context() as parche:
        parche.setattr(exportacion, "TIEMPO_TOTAL", 0.5)
        _lento(parche)
        assert (await _codigo(_pedir(mundo, a)))[0] is CodigoError.SERVICIO_NO_DISPONIBLE
        parche.setattr(exportacion, "_consulta", lambda *_: "COPY (SELECT pg_sleep(30)) TO STDOUT")
        parche.undo()
    with monkeypatch.context() as parche:
        parche.setattr(exportacion, "TIEMPO_TOTAL", 0.5)
        parche.setattr(exportacion, "_consulta", lambda *_: "COPY (SELECT pg_sleep(30)) TO STDOUT")
        inicio = time.monotonic()
        assert (await _codigo(_pedir(mundo, a)))[0] is CodigoError.SERVICIO_NO_DISPONIBLE
        assert time.monotonic() - inicio < 10
    for _ in range(8):  # más que el pool: ninguna conexión quedó rota ni tomada
        (await _pedir(mundo, a)).cerrar()
    assert list(carpeta_temporal.iterdir()) == []  # noqa: ASYNC240


@pytest.mark.bd
async def test_un_tope_de_disco(mundo: Mundo, monkeypatch: pytest.MonkeyPatch, carpeta_temporal: Path) -> None:
    a = mundo.datos.a
    with monkeypatch.context() as parche:
        parche.setattr(exportacion, "TAMANO_MAXIMO", 2000)
        assert (await _codigo(_pedir(mundo, a)))[0] is CodigoError.SERVICIO_NO_DISPONIBLE
    (await _pedir(mundo, a)).cerrar()
    assert list(carpeta_temporal.iterdir()) == []  # noqa: ASYNC240


@pytest.mark.bd
@pytest.mark.parametrize(
    "cambio",
    [
        "UPDATE abasto.membresia SET rol = 'comprador' WHERE empresa_id = %(e)s AND usuario_id = %(u)s",
        "UPDATE abasto.membresia SET estado = 'desactivada' WHERE empresa_id = %(e)s AND usuario_id = %(u)s",
        "UPDATE abasto.empresa SET estado = 'suspendida', motivo_suspension = 'falta_de_pago' WHERE id = %(e)s",
    ],
)
def test_despues_de_esperar_se_vuelve_a_comprobar_el_permiso(mundo: Mundo, cambio: str) -> None:
    """La persona perdió el permiso mientras esperaba su turno: no se lleva los datos."""
    a = mundo.datos.a
    with psycopg.connect(mundo.base.admin, autocommit=True) as con, con.transaction():
        con.execute("SET LOCAL session_replication_role = replica")
        con.execute(cambio, {"e": a.id, "u": a.administrador})

    async def correr() -> CodigoError:
        return (await _codigo(_pedir(mundo, a)))[0]

    assert asyncio.run(correr(), loop_factory=asyncio.SelectorEventLoop) is CodigoError.SIN_PERMISO


@pytest.mark.bd
async def test_una_sesion_cerrada_mientras_esperaba_tampoco_se_la_lleva(mundo: Mundo) -> None:
    assert (await _codigo(_pedir(mundo, mundo.datos.a, sid="no-existe")))[0] is CodigoError.SESION_INVALIDA


# ---------------------------------------------------------------------------------------------------------- descarga lenta


def _lista(contenido: bytes, al_cerrar: list[UUID | None]) -> ExportacionLista:
    archivo = tempfile.TemporaryFile()  # noqa: SIM115
    archivo.write(contenido)
    archivo.seek(0)
    return ExportacionLista(archivo, "a.zip", len(contenido), {}, lambda: al_cerrar.append(None))


async def _recibir() -> dict[str, Any]:
    await asyncio.sleep(60)
    return {"type": "http.disconnect"}


async def test_una_descarga_que_no_avanza_se_corta_y_libera_el_archivo(carpeta_temporal: Path) -> None:
    cierres: list[UUID | None] = []

    async def enviar(mensaje: Any) -> None:
        if mensaje["type"] == "http.response.body":
            await asyncio.sleep(60)  # el cliente no lee

    inicio = time.monotonic()
    await DescargaAcotada(_lista(b"x" * 100, cierres), maximo_segundos=0.2)({"type": "http", "method": "POST"}, _recibir, enviar)
    assert time.monotonic() - inicio < 5 and len(cierres) == 1
    assert list(carpeta_temporal.iterdir()) == []  # noqa: ASYNC240


async def test_una_descarga_normal_entrega_todo_y_libera(carpeta_temporal: Path) -> None:
    cierres: list[UUID | None] = []
    cuerpo = bytearray()

    async def enviar(mensaje: Any) -> None:
        if mensaje["type"] == "http.response.body":
            cuerpo.extend(mensaje.get("body", b""))

    datos = b"z" * 700_000
    await DescargaAcotada(_lista(datos, cierres), maximo_segundos=5)({"type": "http", "method": "POST"}, _recibir, enviar)
    assert bytes(cuerpo) == datos and len(cierres) == 1


async def test_si_el_cliente_corta_se_libera(carpeta_temporal: Path) -> None:
    cierres: list[UUID | None] = []

    async def enviar(mensaje: Any) -> None:
        if mensaje["type"] == "http.response.body":
            raise OSError("el cliente cortó")

    with pytest.raises(Exception):  # noqa: B017, PT011 -- starlette lo envuelve; aquí importa que se libere
        await DescargaAcotada(_lista(b"x" * 100, cierres), maximo_segundos=5)(
            {"type": "http", "method": "POST"}, _recibir, enviar
        )
    assert len(cierres) == 1


@pytest.mark.bd
async def test_las_descargas_tienen_su_propio_tope(mundo: Mundo, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(exportacion, "MAXIMO_DESCARGANDO", 1)
    lista = await _pedir(mundo, mundo.datos.a)
    assert (await _codigo(_pedir(mundo, mundo.datos.b)))[0] is CodigoError.SERVICIO_NO_DISPONIBLE
    lista.cerrar()
    (await _pedir(mundo, mundo.datos.b)).cerrar()


@pytest.mark.bd
async def test_una_respuesta_que_nunca_se_envia_no_deja_el_lugar_tomado(mundo: Mundo, monkeypatch: pytest.MonkeyPatch) -> None:
    a = mundo.datos.a
    respuesta = DescargaAcotada(await _pedir(mundo, a))
    del respuesta
    gc.collect()
    retenida = await _pedir(mundo, a)
    with monkeypatch.context() as parche:
        parche.setattr(exportacion, "TIEMPO_DESCARGA", -1000.0)  # el lugar vencido se olvida aunque nadie lo suelte
        otra = await _pedir(mundo, a)
    retenida.cerrar()  # la vencida no libera el lugar de la otra
    assert a.id in exportacion._turnos().descargando
    otra.cerrar()
    assert a.id not in exportacion._turnos().descargando
