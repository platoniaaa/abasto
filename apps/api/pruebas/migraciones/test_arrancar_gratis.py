"""`migraciones/arrancar_gratis.py`: en Render gratis migra con su rol y después arranca la API sin la URL de migraciones."""

import pytest
from migraciones import arrancar_gratis

URL = "postgresql://abasto_migraciones.ref:clave@aws-1-us-east-1.pooler.supabase.com:5432/postgres?sslmode=verify-full"


def test_migra_y_arranca_la_api_sin_la_url_de_migraciones(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(arrancar_gratis, "ejecutable_de_la_api", lambda: "/srv/.venv/bin/abasto-api")
    orden: list[str] = []
    reemplazos: list[tuple[str, list[str], dict[str, str]]] = []

    def migrar(url: str) -> tuple[str | None, str | None]:
        orden.append(f"migrar:{url == URL}")
        return None, "cabeza"

    def reemplazar(programa: str, argumentos: list[str], entorno: dict[str, str]) -> None:
        orden.append("api")
        reemplazos.append((programa, argumentos, entorno))

    entorno = {"BD_MIGRACIONES_URL": URL, "BD_API_URL": "api", "BD_TRABAJADOR_URL": "worker", "TRABAJADOR_EN_PROCESO": "si"}
    arrancar_gratis.iniciar(migrar, reemplazar, entorno)
    assert orden == ["migrar:True", "api"]
    programa, argumentos, entorno_api = reemplazos[0]
    assert programa == "/srv/.venv/bin/abasto-api" and argumentos == [programa]
    assert "BD_MIGRACIONES_URL" not in entorno_api
    assert entorno_api["BD_API_URL"] == "api" and entorno_api["BD_TRABAJADOR_URL"] == "worker"


def test_si_las_migraciones_fallan_la_api_no_arranca(capsys: pytest.CaptureFixture[str]) -> None:
    def migrar(_url: str) -> tuple[str | None, str | None]:
        raise TimeoutError(URL)

    def reemplazar(*_a: object) -> None:
        raise AssertionError("no debía arrancar la API")

    with pytest.raises(SystemExit) as salida:
        arrancar_gratis.iniciar(migrar, reemplazar, {"BD_MIGRACIONES_URL": URL})
    assert salida.value.code == 1
    assert "clave" not in capsys.readouterr().err  # nunca muestra la URL


def test_sin_url_de_migraciones_no_arranca() -> None:
    with pytest.raises(SystemExit) as salida:
        arrancar_gratis.iniciar(lambda _u: (None, None), lambda *_a: None, {})
    assert salida.value.code == 2


def test_encuentra_abasto_api_del_entorno() -> None:
    assert "abasto-api" in arrancar_gratis.ejecutable_de_la_api()
