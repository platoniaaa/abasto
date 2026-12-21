"""Una carga cuyo proceso murió a mitad del paso no queda `analizando` ni `confirmando` para siempre, sin duplicar ni perder.

docs/superpowers/specs/2026-11-27-robustez.md §1. Se simula el proceso caído dejando la carga como la deja la solicitud que
responde 202 (estado nuevo e intento sumado) sin que ninguna tarea la tenga tomada. Los datos son sintéticos.
"""

import asyncio
import threading
import time
from typing import Any
from uuid import UUID

import psycopg
import pytest
from sqlalchemy import text

from abasto_api.bd import adaptador
from abasto_api.bd.adaptador import crear_motores, sesion_de_empresa
from abasto_api.claves import ClavesPlataforma
from abasto_api.compras import aislado, cargas_previas, lector
from abasto_api.trabajos import vigilancia

PRODUCTOS = b"Codigo;Descripcion;Unidad;Costo\nA1;Tornillo sintetico;un;100\nA2;Tuerca sintetica;un;50\n"
MAPEO = {"0": "codigo_producto", "1": "descripcion", "2": "unidad", "3": "costo"}


@pytest.fixture(autouse=True)
def _sin_gracia(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cargas_previas, "MINUTOS_GRACIA_CARGA", 0)


def _empresa(cuentas: Any, correo: str, nombre: str) -> tuple[Any, UUID, dict[str, str]]:
    persona = cuentas.persona(correo)
    empresa = cuentas.empresa(persona, nombre)
    return persona, empresa, cuentas.cabeceras(persona, empresa)


def _lista(cuentas: Any, cab: dict[str, str]) -> str:
    r = cuentas.cliente.post(
        "/api/v1/cargas/previas",
        json={"tipo": "productos", "nombre_archivo": "p.csv", "tamano_bytes": len(PRODUCTOS)},
        headers=cab,
    )
    carga = str(r.json()["id"])
    assert cuentas.cliente.post(f"/api/v1/cargas/previas/{carga}/partes/0", content=PRODUCTOS, headers=cab).status_code == 200
    r = cuentas.cliente.post(f"/api/v1/cargas/previas/{carga}/analizar", json={"mapeo": MAPEO}, headers=cab)
    assert r.json()["estado"] == "lista", r.text
    return carga


def _morir_en(cuentas: Any, carga: str, estado: str) -> None:
    """Como la deja `pasar_a` antes de responder 202, sin tarea viva que la tome."""
    cuentas.ejecutar(
        "UPDATE abasto.carga_previa SET estado = %(e)s, intento = intento + 1, progreso = 5 WHERE id = %(c)s", e=estado, c=carga
    )


def _ver(cuentas: Any, cab: dict[str, str], carga: str) -> dict[str, Any]:
    r = cuentas.cliente.get(f"/api/v1/cargas/previas/{carga}", headers=cab)
    assert r.status_code == 200, r.text
    datos: dict[str, Any] = r.json()
    return datos


def _productos(cuentas: Any, empresa: UUID) -> int:
    return int(cuentas.valor("SELECT count(*) FROM abasto.producto WHERE empresa_id = %(e)s", e=empresa))


def _correr(coro_fabrica: Any) -> Any:
    with asyncio.Runner(loop_factory=adaptador.fabrica_de_bucle) as ejecutor:
        return ejecutor.run(coro_fabrica())


@pytest.mark.bd
def test_confirmacion_interrumpida_vuelve_a_lista_con_aviso_y_se_confirma_una_sola_vez(cuentas: Any) -> None:
    _, empresa, cab = _empresa(cuentas, "interrumpida@abasto.test", "Interrumpida")
    carga = _lista(cuentas, cab)
    _morir_en(cuentas, carga, "confirmando")

    estado = _ver(cuentas, cab, carga)
    assert (estado["estado"], estado["interrumpida"], estado["progreso"]) == ("lista", True, 100)
    assert estado["mensaje_error"] == cargas_previas.MENSAJE_CONFIRMACION_INTERRUMPIDA
    assert "No se guardó ninguna fila" in estado["mensaje_error"]
    assert _productos(cuentas, empresa) == 0
    assert (
        cuentas.valor("SELECT count(*) FROM abasto.carga_parte WHERE carga_previa_id = %(c)s", c=carga) == 1
    )  # no hay que subirlo

    [fila] = [f for f in cuentas.auditoria(empresa) if f.accion == "carga.interrumpida"]
    assert (fila.entidad, str(fila.entidad_id)) == ("carga_previa", carga)
    assert fila.antes["estado"] == "confirmando" and fila.despues["estado"] == "lista"

    r = cuentas.cliente.post(f"/api/v1/cargas/previas/{carga}/confirmar", json={"mapeo": MAPEO}, headers=cab)
    assert r.json()["estado"] == "confirmada", r.text
    assert _productos(cuentas, empresa) == 2
    assert _ver(cuentas, cab, carga)["interrumpida"] is False


@pytest.mark.bd
def test_analisis_interrumpido_queda_rechazado_con_aviso_y_se_puede_revisar_de_nuevo(cuentas: Any) -> None:
    _, _, cab = _empresa(cuentas, "analisis-int@abasto.test", "Análisis interrumpido")
    carga = _lista(cuentas, cab)
    cuentas.ejecutar(
        "UPDATE abasto.carga_previa SET analisis = analisis || '{\"reemplazo_pendiente\": true}' WHERE id = %(c)s", c=carga
    )
    _morir_en(cuentas, carga, "analizando")

    estado = _ver(cuentas, cab, carga)
    assert (estado["estado"], estado["interrumpida"]) == ("rechazada", True)
    assert estado["mensaje_error"] == cargas_previas.MENSAJE_ANALISIS_INTERRUMPIDO
    assert "reemplazo_pendiente" not in (estado["analisis"] or {})

    r = cuentas.cliente.post(f"/api/v1/cargas/previas/{carga}/analizar", json={"mapeo": MAPEO}, headers=cab)
    assert r.json()["estado"] == "lista", r.text


@pytest.mark.bd
def test_una_carga_que_su_tarea_tiene_tomada_no_se_da_por_interrumpida(cuentas: Any) -> None:
    _, _, cab = _empresa(cuentas, "viva@abasto.test", "Viva")
    carga = _lista(cuentas, cab)
    _morir_en(cuentas, carga, "confirmando")
    with psycopg.connect(cuentas.base.admin) as tarea_viva:  # transacción abierta con la fila tomada, como la tarea de fondo
        tarea_viva.execute("SELECT 1 FROM abasto.carga_previa WHERE id = %s FOR UPDATE", (carga,))
        estado = _ver(cuentas, cab, carga)
        assert (estado["estado"], estado["interrumpida"]) == ("confirmando", False)
    assert _ver(cuentas, cab, carga)["estado"] == "lista"  # la tarea soltó la fila sin terminar: ahora sí


@pytest.mark.bd
def test_sin_gracia_vencida_no_se_toca(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cargas_previas, "MINUTOS_GRACIA_CARGA", 2)
    _, _, cab = _empresa(cuentas, "reciente@abasto.test", "Reciente")
    carga = _lista(cuentas, cab)
    _morir_en(cuentas, carga, "confirmando")
    assert _ver(cuentas, cab, carga)["estado"] == "confirmando"  # recién empezó: su tarea puede estar por tomarla


@pytest.mark.bd
def test_una_tarea_tardia_no_confirma_encima_de_un_reintento(cuentas: Any) -> None:
    persona, empresa, cab = _empresa(cuentas, "tardia@abasto.test", "Tardía")
    carga = _lista(cuentas, cab)
    _morir_en(cuentas, carga, "confirmando")
    intento_viejo = int(cuentas.valor("SELECT intento FROM abasto.carga_previa WHERE id = %(c)s", c=carga))
    assert _ver(cuentas, cab, carga)["estado"] == "lista"  # se dio por interrumpida
    contexto = cuentas.contexto(persona, empresa, rol="administrador", actor_tipo="usuario")
    cuerpo = {"mapeo": MAPEO}

    async def tardia(intento: int) -> None:
        motores = crear_motores(cuentas.config, ClavesPlataforma.por_defecto())
        try:
            await cargas_previas.en_segundo_plano(
                motores.api, contexto, cargas_previas.confirmar_en_sesion, UUID(carga), cuerpo, "lista", intento
            )
        finally:
            await motores.api.dispose()
            await motores.trabajador.dispose()

    _correr(lambda: tardia(intento_viejo))  # despertó después de que se dio por interrumpida: no hace nada
    assert _ver(cuentas, cab, carga)["estado"] == "lista"
    assert _productos(cuentas, empresa) == 0

    _morir_en(cuentas, carga, "confirmando")  # la persona reintenta (intento nuevo)…
    _correr(lambda: tardia(intento_viejo))  # …y la tarea vieja despierta: tampoco confirma
    assert cuentas.valor("SELECT estado FROM abasto.carga_previa WHERE id = %(c)s", c=carga) == "confirmando"
    assert _productos(cuentas, empresa) == 0
    _correr(lambda: tardia(intento_viejo + 1))  # la del intento vigente sí
    assert cuentas.valor("SELECT estado FROM abasto.carga_previa WHERE id = %(c)s", c=carga) == "confirmada"
    assert _productos(cuentas, empresa) == 2


@pytest.mark.bd
@pytest.mark.criterio("RNF-PLAT-003.CA2")
def test_la_vigilancia_marca_las_de_cada_empresa_y_avisa_a_quien_subio(cuentas: Any) -> None:
    ana, empresa_a, cab_a = _empresa(cuentas, "vig-a@abasto.test", "Vigilada A")
    beto, empresa_b, cab_b = _empresa(cuentas, "vig-b@abasto.test", "Vigilada B")
    carga_a, carga_b = _lista(cuentas, cab_a), _lista(cuentas, cab_b)
    _morir_en(cuentas, carga_a, "confirmando")
    _morir_en(cuentas, carga_b, "analizando")

    async def vigilar() -> int:
        motores = crear_motores(cuentas.config, ClavesPlataforma.por_defecto())
        try:
            return await vigilancia.recuperar_cargas(motores.trabajador, "vigilancia-prueba")
        finally:
            await motores.api.dispose()
            await motores.trabajador.dispose()

    assert _correr(vigilar) == 2
    assert cuentas.valor("SELECT estado FROM abasto.carga_previa WHERE id = %(c)s", c=carga_a) == "lista"
    assert cuentas.valor("SELECT estado FROM abasto.carga_previa WHERE id = %(c)s", c=carga_b) == "rechazada"
    for empresa, carga, persona in ((empresa_a, carga_a, ana), (empresa_b, carga_b, beto)):
        [fila] = [f for f in cuentas.auditoria(empresa) if f.accion == "carga.interrumpida"]
        assert (str(fila.entidad_id), fila.actor_tipo) == (carga, "sistema")
        avisos = cuentas.filas(
            "SELECT usuario_id, evento, texto FROM abasto.notificacion WHERE empresa_id = %(e)s AND entidad_id = %(c)s",
            e=empresa, c=carga,
        )  # fmt: skip
        assert [(a[0], a[1]) for a in avisos] == [(persona.usuario_id, "carga.rechazada")]
        assert "p.csv" in avisos[0][2] and "se cortó antes de terminar" in avisos[0][2]
    assert _correr(vigilar) == 0  # ya no queda ninguna


@pytest.mark.bd
def test_la_lectura_corre_en_un_hilo_con_la_fila_tomada_y_la_espera_ampliada(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Un archivo grande pasa minutos leyéndose sin hablarle a la base. Si la lectura bloqueara el bucle, otra tarea de fondo no
    alcanzaría a tomar su fila; si la transacción quedara con la espera de 60 s de la conexión, Postgres la cortaría, soltaría la
    fila y la carga se daría por interrumpida sin que nada se hubiera caído."""
    persona, empresa, cab = _empresa(cuentas, "lectura-larga@abasto.test", "Lectura larga")
    carga = _lista(cuentas, cab)
    _morir_en(cuentas, carga, "analizando")
    intento = int(cuentas.valor("SELECT intento FROM abasto.carga_previa WHERE id = %(c)s", c=carga))
    contexto = cuentas.contexto(persona, empresa, rol="administrador", actor_tipo="usuario")
    analizar = aislado._correr_hijo  # noqa: SLF001 -- lo que corre en el hilo mientras el hijo lee
    visto: dict[str, Any] = {}

    def lenta(*args: Any, **kwargs: Any) -> lector.Analisis:
        visto["hilo"] = threading.current_thread() is not threading.main_thread()
        with psycopg.connect(cuentas.base.admin) as otra:  # lo que ve la consulta de la web mientras tanto
            libre = otra.execute("SELECT 1 FROM abasto.carga_previa WHERE id = %s FOR UPDATE SKIP LOCKED", (carga,)).fetchone()
            visto.setdefault("tomada", libre is None)  # en el paso de fondo (la segunda lectura no toma la fila)
        time.sleep(0.5)  # CPU que no suelta el hilo
        return analizar(*args, **kwargs)

    monkeypatch.setattr(aislado, "_correr_hijo", lenta)

    async def correr() -> tuple[int, str]:
        motores = crear_motores(cuentas.config, ClavesPlataforma.por_defecto())
        latidos = 0

        async def latir() -> None:
            nonlocal latidos
            while True:
                await asyncio.sleep(0.05)
                latidos += 1

        reloj = asyncio.create_task(latir())
        try:
            await cargas_previas.en_segundo_plano(
                motores.api, contexto, cargas_previas.analizar_en_sesion, UUID(carga), {"mapeo": MAPEO}, "rechazada", intento
            )
            async with sesion_de_empresa(motores.api, contexto) as sesion:
                with aislado.archivo_temporal(PRODUCTOS) as ruta:
                    await cargas_previas._ejecutar(  # noqa: SLF001 -- la espera es de la transacción del paso
                        sesion,
                        "productos",
                        ruta,
                        "p.csv",
                        cargas_previas._opciones({"mapeo": MAPEO}),
                        {},
                        [],
                        None,  # noqa: SLF001
                    )
                espera = str((await sesion.execute(text("SHOW idle_in_transaction_session_timeout"))).scalar())
            return latidos, espera
        finally:
            reloj.cancel()
            await motores.api.dispose()
            await motores.trabajador.dispose()

    latidos, espera = _correr(correr)
    assert visto == {"hilo": True, "tomada": True}
    assert latidos >= 10  # el bucle siguió atendiendo mientras se leía (dos lecturas de 0,5 s)
    assert espera == cargas_previas.ESPERA_DURANTE_LA_LECTURA
    estado = _ver(cuentas, cab, carga)
    assert (estado["estado"], estado["interrumpida"]) == ("lista", False)
