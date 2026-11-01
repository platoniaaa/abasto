"""El cargador conecta solo cuando hay un conjunto registrado y le entrega un azar con la semilla pedida (06 RF-ARQ-011.CA3)."""

import random
from typing import Any

import psycopg
import pytest

from infra.seeds import cargar as modulo


class ConexionFalsa:
    """Doble de `psycopg.Connection` que anota cómo se usó como administrador de contexto."""

    def __init__(self, url: str) -> None:
        self.url = url
        self.salio_con_error: bool | None = None

    def __enter__(self) -> ConexionFalsa:
        return self

    def __exit__(self, tipo: object, valor: object, traza: object) -> None:
        self.salio_con_error = tipo is not None


@pytest.fixture
def conexiones(monkeypatch: pytest.MonkeyPatch) -> list[ConexionFalsa]:
    creadas: list[ConexionFalsa] = []

    def conectar(url: str, **_: Any) -> ConexionFalsa:
        creadas.append(ConexionFalsa(url))
        return creadas[-1]

    monkeypatch.setattr(psycopg, "connect", conectar)
    return creadas


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_cargar_un_conjunto_registrado_lo_corre_con_la_semilla(
    monkeypatch: pytest.MonkeyPatch, conexiones: list[ConexionFalsa]
) -> None:
    recibido: dict[str, Any] = {}

    def conjunto(conexion: Any, azar: random.Random) -> int:
        recibido.update(conexion=conexion, primero=azar.random())
        return 5

    monkeypatch.setitem(modulo.CONJUNTOS, "local", conjunto)
    assert modulo.cargar("postgresql://x@127.0.0.1:1/x", "local", 20261101) == 5
    assert recibido["conexion"] is conexiones[0] and conexiones[0].url == "postgresql://x@127.0.0.1:1/x"
    assert recibido["primero"] == random.Random(20261101).random()
    assert conexiones[0].salio_con_error is False


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_cargar_un_conjunto_que_falla_propaga_el_error_y_la_conexion_lo_ve(
    monkeypatch: pytest.MonkeyPatch, conexiones: list[ConexionFalsa]
) -> None:
    def roto(conexion: Any, azar: random.Random) -> int:
        raise RuntimeError("falló la carga")

    monkeypatch.setitem(modulo.CONJUNTOS, "local", roto)
    with pytest.raises(RuntimeError, match="falló la carga"):
        modulo.cargar("postgresql://x@127.0.0.1:1/x", "local", 1)
    assert conexiones[0].salio_con_error is True


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_cargar_un_conjunto_que_no_existe_no_se_conecta(conexiones: list[ConexionFalsa]) -> None:
    assert modulo.cargar("postgresql://x@127.0.0.1:1/x", "no_existe", 1) == 0
    assert conexiones == []
