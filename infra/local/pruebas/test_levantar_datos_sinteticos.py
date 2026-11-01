"""`levantar` carga los datos sintéticos después de migrar y lo dice en su salida (06 RF-ARQ-011.CA2 y CA3).

No necesita PostgreSQL: se reemplazan `levantar` y `cargar` por dobles, así que corre también en CI.
"""

from pathlib import Path

import psycopg
import pytest

from infra.local import levantar as modulo
from infra.local.bd_local import ErrorBdLocal
from infra.rutas import RAIZ_REPO
from infra.seeds.cargar import CONJUNTOS

URL_MIGRACIONES = "postgresql://abasto_migraciones:clave@127.0.0.1:5999/abasto"


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_los_datos_sinteticos_se_cargan_con_la_url_de_migraciones_y_la_semilla_fija(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / ".env").write_text(f"BD_MIGRACIONES_URL={URL_MIGRACIONES}\n", encoding="utf-8")
    llamadas: list[tuple[str, str, int]] = []

    def cargar_falso(url: str, conjunto: str, semilla: int) -> int:
        llamadas.append((url, conjunto, semilla))
        return 0

    monkeypatch.setattr(modulo, "cargar", cargar_falso)
    assert modulo.cargar_datos_sinteticos(tmp_path) == 0
    assert llamadas == [(URL_MIGRACIONES, "local", 20261101)]


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_sin_url_de_migraciones_el_error_nombra_la_variable(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("BD_NOMBRE=abasto\n", encoding="utf-8")
    with pytest.raises(ErrorBdLocal, match="BD_MIGRACIONES_URL"):
        modulo.cargar_datos_sinteticos(tmp_path)


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_la_salida_de_levantar_informa_los_datos_sinteticos_antes_de_la_linea_final(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    pasos: list[tuple[str, Path]] = []

    def levantar_falso(raiz: Path) -> modulo.EstadoLocal:
        pasos.append(("levantar", raiz))
        return modulo.EstadoLocal(puerto=5999, inicializado=False, revision="abc")

    def cargar_falso(raiz: Path) -> int:
        pasos.append(("datos sintéticos", raiz))
        return 0

    monkeypatch.setattr(modulo, "levantar", levantar_falso)
    monkeypatch.setattr(modulo, "cargar_datos_sinteticos", cargar_falso)
    monkeypatch.setattr("sys.argv", ["levantar"])
    assert modulo.main() == 0
    assert pasos == [("levantar", RAIZ_REPO), ("datos sintéticos", RAIZ_REPO)]
    lineas = capsys.readouterr().out.splitlines()
    assert lineas == [
        f"Datos sintéticos: {len(CONJUNTOS)} conjuntos registrados en B0",
        "Abasto local listo en 127.0.0.1:5999 (base abasto, revisión abc)",
    ]


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_un_error_de_la_base_al_cargar_se_informa_como_error_del_ambiente_local(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / ".env").write_text(f"BD_MIGRACIONES_URL={URL_MIGRACIONES}\n", encoding="utf-8")

    def cargar_roto(url: str, conjunto: str, semilla: int) -> int:
        raise psycopg.OperationalError("sin conexión")

    monkeypatch.setattr(modulo, "cargar", cargar_roto)
    with pytest.raises(ErrorBdLocal, match="datos sintéticos.*sin conexión"):
        modulo.cargar_datos_sinteticos(tmp_path)
