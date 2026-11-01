"""Cuarentena acotada, casos de borde (06 RF-PRU-006.CA5): vigencia, marcas mal escritas, dónde se busca y la CLI."""

import json
from collections.abc import Sequence
from datetime import date
from pathlib import Path

import pytest

from infra.ci.cuarentena import avisos_citados, main, revisar_cuarentenas

HOY = date(2026, 11, 2)


def escribir(ruta: Path, texto: str) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")


def marca(aviso: str = "5", desde: str = "2026-11-01", vence: str = "2026-11-08") -> str:
    return f'@pytest.mark.cuarentena(aviso={aviso}, desde="{desde}", vence="{vence}")\ndef test_x(): ...\n'


@pytest.mark.criterio("RF-PRU-006.CA5")
def test_una_cuarentena_en_regla_no_da_problemas(tmp_path: Path) -> None:
    escribir(tmp_path / "apps/api/pruebas/api/test_a.py", marca(vence="2026-11-08"))  # 7 días justos
    assert revisar_cuarentenas(tmp_path, HOY, {5}) == []


@pytest.mark.criterio("RF-PRU-006.CA5")
def test_la_cuarentena_vence_al_dia_siguiente_de_su_fecha(tmp_path: Path) -> None:
    escribir(tmp_path / "apps/api/pruebas/api/test_a.py", marca(desde="2026-10-28", vence="2026-11-02"))
    assert revisar_cuarentenas(tmp_path, date(2026, 11, 2), {5}) == []
    assert revisar_cuarentenas(tmp_path, date(2026, 11, 3), {5}) == [
        "apps/api/pruebas/api/test_a.py: la cuarentena venció el 2026-11-02",
    ]


@pytest.mark.criterio("RF-PRU-006.CA5")
def test_vence_antes_de_desde(tmp_path: Path) -> None:
    escribir(tmp_path / "apps/api/pruebas/api/test_a.py", marca(desde="2026-11-05", vence="2026-11-03"))
    assert revisar_cuarentenas(tmp_path, HOY, {5}) == ["apps/api/pruebas/api/test_a.py: la cuarentena vence antes de empezar"]


@pytest.mark.criterio("RF-PRU-006.CA5")
@pytest.mark.parametrize(
    "decorador",
    [
        "@pytest.mark.cuarentena\ndef test_x(): ...\n",
        '@pytest.mark.cuarentena(desde="2026-11-01", vence="2026-11-05")\ndef test_x(): ...\n',
        '@pytest.mark.cuarentena(aviso="tres", desde="2026-11-01", vence="2026-11-05")\ndef test_x(): ...\n',
        '@pytest.mark.cuarentena(aviso=3, desde="ayer", vence="2026-11-05")\ndef test_x(): ...\n',
        '@pytest.mark.cuarentena(aviso=3, desde=INICIO, vence="2026-11-05")\ndef test_x(): ...\n',
        '@pytest.mark.cuarentena(aviso=3, desde="2026-11-01", vence="2026-11-05", extra=1)\ndef test_x(): ...\n',
    ],
)
def test_marca_mal_escrita(tmp_path: Path, decorador: str) -> None:
    escribir(tmp_path / "apps/api/pruebas/api/test_a.py", decorador)
    assert revisar_cuarentenas(tmp_path, HOY, {3}) == [
        "apps/api/pruebas/api/test_a.py: la marca cuarentena necesita aviso (entero), desde y vence (AAAA-MM-DD) tal cual",
    ]


@pytest.mark.criterio("RF-PRU-006.CA5")
def test_marca_con_valores_por_posicion(tmp_path: Path) -> None:
    escribir(
        tmp_path / "apps/api/pruebas/api/test_a.py", '@pytest.mark.cuarentena(5, "2026-11-01", "2026-11-05")\ndef test_x(): ...\n'
    )
    assert revisar_cuarentenas(tmp_path, HOY, {5}) == []
    assert revisar_cuarentenas(tmp_path, HOY, set()) == ["apps/api/pruebas/api/test_a.py: el aviso #5 no está abierto"]


@pytest.mark.criterio("RF-PRU-006.CA5")
def test_marcas_a_nivel_de_modulo_clase_y_parametro(tmp_path: Path) -> None:
    fuente = (
        "import pytest\n"
        'pytestmark = pytest.mark.cuarentena(aviso=1, desde="2026-11-01", vence="2026-11-05")\n'
        '@pytest.mark.cuarentena(aviso=2, desde="2026-11-01", vence="2026-11-05")\n'
        "class TestA:\n    def test_x(self): ...\n"
        '@pytest.mark.parametrize("v", [pytest.param(1, marks=pytest.mark.cuarentena('
        'aviso=3, desde="2026-11-01", vence="2026-11-05"))])\n'
        "def test_y(v): ...\n"
    )
    escribir(tmp_path / "apps/api/pruebas/api/test_a.py", fuente)
    assert revisar_cuarentenas(tmp_path, HOY, set()) == [
        "apps/api/pruebas/api/test_a.py: el aviso #1 no está abierto",
        "apps/api/pruebas/api/test_a.py: el aviso #2 no está abierto",
        "apps/api/pruebas/api/test_a.py: el aviso #3 no está abierto",
    ]
    assert avisos_citados(tmp_path) == {1, 2, 3}


@pytest.mark.criterio("RF-PRU-006.CA5")
def test_aislamiento_se_reconoce_por_la_carpeta_sin_importar_donde_este(tmp_path: Path) -> None:
    escribir(
        tmp_path / "otro/aislamiento/conftest.py",
        'pytestmark = pytest.mark.cuarentena(aviso=1, desde="2026-11-01", vence="2026-11-05")\n',
    )
    assert revisar_cuarentenas(tmp_path, HOY, {1}) == [
        "otro/aislamiento/conftest.py: la verificación aislamiento no admite cuarentena (RF-PRU-006.CA5)",
    ]


@pytest.mark.criterio("RF-PRU-006.CA5")
def test_un_mismo_problema_se_informa_una_vez_por_archivo(tmp_path: Path) -> None:
    fuente = marca(aviso="9", vence="2026-11-20") * 2
    escribir(tmp_path / "apps/api/pruebas/api/test_a.py", fuente)
    assert revisar_cuarentenas(tmp_path, HOY, set()) == [
        "apps/api/pruebas/api/test_a.py: la cuarentena dura más de 7 días",
        "apps/api/pruebas/api/test_a.py: el aviso #9 no está abierto",
    ]


@pytest.mark.criterio("RF-PRU-006.CA5")
def test_el_texto_dentro_de_una_cadena_no_es_una_marca(tmp_path: Path) -> None:
    escribir(tmp_path / "apps/api/pruebas/api/test_a.py", 'TEXTO = \'@pytest.mark.cuarentena(aviso=1, desde="a", vence="b")\'\n')
    assert revisar_cuarentenas(tmp_path, HOY, set()) == []


@pytest.mark.criterio("RF-PRU-006.CA5")
def test_un_archivo_python_con_error_de_sintaxis_se_informa(tmp_path: Path) -> None:
    escribir(tmp_path / "apps/api/pruebas/api/test_a.py", "@pytest.mark.cuarentena(\n")
    (problema,) = revisar_cuarentenas(tmp_path, HOY, set())
    assert problema.startswith("apps/api/pruebas/api/test_a.py: no se pudo analizar")


@pytest.mark.criterio("RF-PRU-006.CA5")
@pytest.mark.parametrize(
    "linea",
    [
        'test.skip("z", () => {});',
        'it.skip("z", () => {});',
        'describe.skip("z", () => {});',
        'test.describe.skip("z", () => {});',
        'test.describe.fixme("z", () => {});',
        'test.fixme("z", async ({ page }) => {});',
        'test.skip(process.platform === "win32", "razón");',
        'it.skipIf(esCI)("z", () => {});',
        'xit("z", () => {});',
        'xdescribe("z", () => {});',
    ],
)
def test_pruebas_typescript_con_skip_o_fixme(tmp_path: Path, linea: str) -> None:
    escribir(tmp_path / "apps/web/src/c.test.ts", linea + "\n")
    assert revisar_cuarentenas(tmp_path, HOY, set()) == [
        "apps/web/src/c.test.ts: en B0 no se admite .skip ni .fixme en pruebas TypeScript"
    ]


@pytest.mark.criterio("RF-PRU-006.CA5")
@pytest.mark.parametrize("nombre", ["a.spec.ts", "a.test.tsx", "a.dom.test.ts", "a.test-d.ts", "a.spec.mts"])
def test_pruebas_typescript_se_reconocen_por_el_nombre(tmp_path: Path, nombre: str) -> None:
    escribir(tmp_path / "pruebas_e2e" / nombre, 'test.skip("z", () => {});\n')
    assert len(revisar_cuarentenas(tmp_path, HOY, set())) == 1


@pytest.mark.criterio("RF-PRU-006.CA5")
def test_typescript_sin_skip_o_que_no_es_prueba_no_da_problemas(tmp_path: Path) -> None:
    escribir(tmp_path / "apps/web/src/a.test.ts", 'test("omite .skip en el título", () => {});\nconst salto = lista.skip;\n')
    escribir(tmp_path / "apps/web/src/lib/b.ts", 'test.skip("z", () => {});\n')
    assert revisar_cuarentenas(tmp_path, HOY, set()) == []


@pytest.mark.criterio("RF-PRU-006.CA5")
@pytest.mark.parametrize("carpeta", ["node_modules/x", ".venv/lib", ".git/hooks", ".local/pg", "apps/web/.next/server"])
def test_no_se_revisan_las_carpetas_ajenas(tmp_path: Path, carpeta: str) -> None:
    escribir(tmp_path / carpeta / "c.test.ts", 'test.skip("z", () => {});\n')
    escribir(tmp_path / carpeta / "test_a.py", marca(aviso="9"))
    assert revisar_cuarentenas(tmp_path, HOY, set()) == []


class GhDeAvisos:
    def __init__(self, abiertos: Sequence[int]) -> None:
        self.abiertos = list(abiertos)
        self.llamadas: list[tuple[str, ...]] = []

    def __call__(self, args: Sequence[str]) -> str:
        self.llamadas.append(tuple(args))
        return json.dumps([{"number": numero} for numero in self.abiertos])


@pytest.mark.criterio("RF-PRU-006.CA5")
def test_main_sin_cuarentenas_no_llama_a_gh(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    escribir(tmp_path / "apps/api/pruebas/api/test_a.py", "def test_x(): ...\n")
    gh = GhDeAvisos([])
    assert main([], gh=gh, hoy=HOY, raiz=tmp_path) == 0
    assert gh.llamadas == []
    assert "Sin cuarentenas" in capsys.readouterr().out


@pytest.mark.criterio("RF-PRU-006.CA5")
def test_main_lee_los_avisos_abiertos_de_github(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    escribir(tmp_path / "apps/api/pruebas/api/test_a.py", marca(aviso="5"))
    gh = GhDeAvisos([5])
    assert main([], gh=gh, hoy=HOY, raiz=tmp_path) == 0
    assert gh.llamadas == [("issue", "list", "--state", "open", "--json", "number", "--limit", "1000")]
    assert "Cuarentenas en regla" in capsys.readouterr().out


@pytest.mark.criterio("RF-PRU-006.CA5")
def test_main_informa_los_problemas_y_falla(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    escribir(tmp_path / "apps/api/pruebas/api/test_a.py", marca(aviso="5"))
    assert main([], gh=GhDeAvisos([]), hoy=HOY, raiz=tmp_path) == 1
    assert capsys.readouterr().err.splitlines() == ["apps/api/pruebas/api/test_a.py: el aviso #5 no está abierto"]
