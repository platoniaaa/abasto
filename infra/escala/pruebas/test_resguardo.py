"""El resguardo de la prueba de escala: ningún medidor corre contra la base del fundador ni fuera de esta máquina."""

import pytest

from infra.escala import consultas, generar, medir_carga, medir_motor, medir_nocturna, medir_rutas
from infra.escala.resguardo import VARIABLES_DE_BASE, exigir_base_propia, motivo_de_rechazo

PROPIA = "postgresql://abasto_worker:x@127.0.0.1:20990/abasto"


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://postgres:x@127.0.0.1:20870/abasto",
        "postgresql://postgres:x@127.0.0.1:20870?sslmode=disable",  # sin nombre de base: el `:20870/` de antes no lo veía
        "postgresql://postgres:x@127.0.0.1:20870",
        "postgresql://postgres:x@127.0.0.1:20990/abasto?port=20870",  # libpq usa el de la consulta
        "postgresql://postgres:x@/abasto?host=127.0.0.1&port=20990,20870",
        "postgresql://postgres:x@127.0.0.1/abasto",  # sin puerto: PGPORT o 5432, no se sabe cuál
        "postgresql://postgres:x@db.ejemplo.cl:20990/abasto",  # otra máquina
        "postgresql://postgres:x@127.0.0.1:20990/abasto?host=10.0.0.5",
    ],
)
def test_rechaza(url: str) -> None:
    assert motivo_de_rechazo(url) is not None


@pytest.mark.parametrize("url", [PROPIA, "postgresql://postgres:x@localhost:20990/abasto?sslmode=disable"])
def test_acepta_la_base_propia(url: str) -> None:
    assert motivo_de_rechazo(url) is None


def test_revisa_todas_las_url_del_entorno(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ABASTO_AMBIENTE", "local")
    for nombre in VARIABLES_DE_BASE:
        monkeypatch.setenv(nombre, PROPIA)
    exigir_base_propia()
    monkeypatch.setenv("BD_ADMIN_URL", "postgresql://postgres:x@127.0.0.1:20870/abasto")
    with pytest.raises(SystemExit, match="BD_ADMIN_URL"):
        exigir_base_propia()


def test_fuera_de_local_no_corre(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ABASTO_AMBIENTE", "produccion")
    with pytest.raises(SystemExit, match="ABASTO_AMBIENTE=local"):
        exigir_base_propia(PROPIA)


@pytest.mark.parametrize("modulo", [generar, medir_carga, medir_motor, medir_nocturna, medir_rutas, consultas])
def test_cada_script_se_detiene_antes_de_tocar_la_base(modulo: object, monkeypatch: pytest.MonkeyPatch) -> None:
    """Con la base del fundador en el entorno, `principal()` sale antes de conectarse (no hay base a la que conectarse)."""
    monkeypatch.setenv("ABASTO_AMBIENTE", "local")
    for nombre in VARIABLES_DE_BASE:
        monkeypatch.setenv(nombre, "postgresql://postgres:x@127.0.0.1:20870/abasto")
    argumentos = {medir_nocturna: ["--empresas", "1"], generar: [], medir_rutas: []}.get(modulo, ["1"])  # type: ignore[call-overload]
    monkeypatch.setattr("sys.argv", ["script", *argumentos])
    with pytest.raises(SystemExit) as salida:
        modulo.principal()  # type: ignore[attr-defined]
    assert "fundador" in str(salida.value)
