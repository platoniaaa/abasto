"""La línea semanal de lo que habrías ahorrado (confianza T6): solo formato de los números del motor."""

from dataclasses import replace
from datetime import date

from abasto_api.abastin import matutino
from abasto_api.compras import ahorro
from abasto_motor.ahorro import Ahorro, calcular_ahorro, entrada_ahorro
from abasto_motor.arbol import Configuracion
from abasto_motor.frecuencia import FORMULA, Frecuencia
from abasto_motor.simulacion import ResultadoSimulacion

SIM = ResultadoSimulacion(True, None, [], 40, 12, 900_000.0, 650_000.0, 9, 12, 5, 6, date(2026, 7, 30), date(2026, 10, 30), 5, 4)
FREC = Frecuencia("a", "s", "ok", 10.0, 25.0, None, None, 150_000.0, FORMULA, "", costo_pedir_clp=10_000.0)


def _a(sim: ResultadoSimulacion | None = SIM, frecs: list[Frecuencia] | None = None, productos: int = 120) -> Ahorro:
    return calcular_ahorro(entrada_ahorro(sim, [FREC] if frecs is None else frecs, productos, 8, Configuracion()))


def test_linea_con_todas_las_partes() -> None:
    assert ahorro.linea_semanal(_a()) == (
        "Lo que habrías ahorrado con Abasto (es una simulación con tus datos): unas 6 horas al mes en revisar y pedir; "
        "28 días sin stock evitados en los últimos 3 meses; $250.000 menos de plata parada en bodega, en promedio. "
        "Además, podrías ahorrar unos $150.000 al año pidiendo cada cuánto conviene."
    )


def test_sin_dato_no_hay_monto() -> None:
    linea = ahorro.linea_semanal(_a(sim=None, frecs=[]))
    assert linea is not None and "$" not in linea and "días sin stock" not in linea


def test_sin_ninguna_parte_no_hay_linea() -> None:
    assert ahorro.linea_semanal(calcular_ahorro(entrada_ahorro(None, [], 0, 0, Configuracion()))) is None


def test_solo_el_ahorro_a_futuro() -> None:
    a = calcular_ahorro(entrada_ahorro(None, [FREC], 0, 0, Configuracion()))
    assert ahorro.linea_semanal(a) == "Con Abasto podrías ahorrar unos $150.000 al año pidiendo cada cuánto conviene."


def test_salida_dice_cuando_no_habrias_ganado() -> None:
    peor = ResultadoSimulacion(True, None, [], 10, 15, 100.0, 200.0, None, 3, 1, 1, date(2026, 7, 30), date(2026, 10, 30), 1, 1)
    partes = {p["parte"]: p for p in ahorro.salida(_a(sim=peor), peor)["partes"]}
    assert partes["quiebres"]["valor"] == 0 and partes["quiebres"]["sin_ganancia"] is True
    assert partes["quiebres"]["texto_sin_ganancia"] == "En esto no habrías ganado."
    assert partes["inmovilizado"]["texto_sin_ganancia"] == "En esto no habrías ganado."
    assert partes["horas"]["texto_sin_ganancia"] is None


def test_el_matutino_suma_la_linea_al_cuerpo() -> None:
    m = matutino.Matutino(0, 0, (), ahorro="Con Abasto podrías ahorrar unos $1 al año.")  # type: ignore[arg-type]
    assert matutino.cuerpo(m) == "Revisé tus datos y hoy no hace falta pedir nada. Con Abasto podrías ahorrar unos $1 al año."
    assert matutino.cuerpo(matutino.Matutino(0, 0, ())) == "Revisé tus datos y hoy no hace falta pedir nada."  # type: ignore[arg-type]


def test_la_linea_dice_cuando_el_ahorro_en_pedidos_es_provisional() -> None:
    linea = ahorro.linea_semanal(_a(frecs=[replace(FREC, provisional=True)]))
    assert linea is not None
    assert linea.endswith("cada cuánto conviene (es provisional: sale de productos con pocos meses de ventas).")
    assert "provisional" not in (ahorro.linea_semanal(_a()) or "")
