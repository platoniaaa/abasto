"""El trabajo pesado en hilos tiene tope por proceso, y el detalle de una sugerencia no puede leer otra (prueba de escala)."""

import asyncio
import threading
import time

import pytest

from abasto_api.claves import ClavesPlataforma
from abasto_api.compras import hilos, servicio


@pytest.fixture
def topes_de_dos():
    claves = ClavesPlataforma.por_defecto()
    hilos.configurar_topes(claves.con_valores({"motor_concurrencia_por_instancia": 2, "cargas_concurrencia_por_instancia": 1}))
    yield
    hilos.configurar_topes(claves)


async def test_no_corren_mas_motores_que_el_tope(topes_de_dos) -> None:
    """Sin el tope, seis cálculos de una empresa grande correrían juntos en el ejecutor por defecto y se comerían la memoria."""
    candado = threading.Lock()
    en_curso = [0]
    maximo = [0]

    def trabajo() -> int:
        with candado:
            en_curso[0] += 1
            maximo[0] = max(maximo[0], en_curso[0])
        time.sleep(0.15)
        with candado:
            en_curso[0] -= 1
        return 1

    resultados = await asyncio.gather(*(hilos.en_hilo("motor", trabajo) for _ in range(6)))
    assert resultados == [1] * 6
    assert maximo[0] == 2


async def test_las_cargas_tienen_su_propio_tope(topes_de_dos) -> None:
    hilos_vistos: list[str] = []

    def leer(nombre: str) -> str:
        hilos_vistos.append(threading.current_thread().name)
        return nombre

    assert await hilos.en_hilo("cargas", leer, nombre="x") == "x"
    assert hilos.tope("cargas") == 1
    assert hilos_vistos and hilos_vistos[0] != threading.main_thread().name


def test_el_detalle_falla_al_importar_si_el_filtro_de_corrida_cambio() -> None:
    assert "AND r.id = :id" in servicio._SUGERENCIA.text
    with pytest.raises(RuntimeError, match="otra sugerencia"):
        servicio._solo_una_fila("SELECT * FROM abasto.resultado_motor r WHERE r.corrida_id = :c")
