"""`verificar_local` corre las mismas órdenes que los jobs de `verificaciones.yml` y dice cuáles fallaron (Tarea 21, D13)."""

import re
from pathlib import Path

import pytest

from infra.ci.pruebas.test_flujos import cargar_flujo
from infra.ci.verificaciones import VERIFICACIONES
from infra.ci.verificar_local import MENSAJE_EN_VERDE, NECESITAN_BASE, Correr, Orden, main, ordenes_de, verificar
from infra.rutas import RAIZ_REPO

_RUTAS_DE_PRUEBA = re.compile(r"(?:apps/api/pruebas|infra/\w+/pruebas|packages/engine/pruebas)[\w/.]*")


def _rutas_de_prueba(texto: str) -> set[str]:
    return {ruta.rstrip("/") for ruta in _RUTAS_DE_PRUEBA.findall(texto)}


@pytest.mark.parametrize("verificacion", VERIFICACIONES)
def test_las_pruebas_locales_son_las_del_flujo(verificacion: str) -> None:
    flujo = cargar_flujo("verificaciones.yml")["jobs"][verificacion]
    del_flujo = _rutas_de_prueba(" ".join(p.get("run", "") for p in flujo["steps"]))
    locales = _rutas_de_prueba(" ".join(" ".join(o.comando) for o in ordenes_de(verificacion, base="main", entorno={})))
    assert locales == del_flujo


def _registrar(corridas: list[str]) -> Correr:
    """Un `correr` que anota el título de cada orden y siempre sale bien."""

    def correr(orden: Orden, _raiz: Path) -> int:
        corridas.append(orden.titulo)
        return 0

    return correr


def test_corre_las_nueve_y_termina_en_verde() -> None:
    corridas: list[str] = []
    fallas = verificar(
        VERIFICACIONES,
        base="main",
        con_recorridos=True,
        correr=_registrar(corridas),
        entorno={},
    )
    assert fallas == [] and len(corridas) >= len(VERIFICACIONES)


def test_sin_la_bandera_se_salta_recorridos() -> None:
    corridas: list[str] = []
    verificar(
        VERIFICACIONES,
        base="main",
        con_recorridos=False,
        correr=_registrar(corridas),
        entorno={},
    )
    assert "recorridos en tres navegadores" not in corridas and "vitest" in corridas


def test_una_falla_corta_su_verificacion_y_se_informa_sin_cortar_las_demas() -> None:
    corridas: list[str] = []

    def correr(orden: Orden, _raiz: Path) -> int:
        corridas.append(orden.titulo)
        return 3 if orden.titulo == "mypy" else 0

    fallas = verificar(("calidad", "motor"), base="main", con_recorridos=False, correr=correr, entorno={})
    assert fallas == ["calidad: mypy (código 3)"]
    assert "pruebas de calidad" not in corridas and "pruebas del motor" in corridas


def test_levanta_la_base_solo_si_alguna_la_necesita() -> None:
    levantadas: list[Path] = []
    verificar(
        ("motor", "calidad"), base="main", con_recorridos=False, correr=lambda *_: 0, entorno={}, levantar_base=levantadas.append
    )
    assert levantadas == []
    verificar(
        ("motor", "api"), base="main", con_recorridos=False, correr=lambda *_: 0, entorno={}, levantar_base=levantadas.append
    )
    assert levantadas == [RAIZ_REPO]


def test_la_prueba_de_nombres_solo_se_exige_con_las_huellas() -> None:
    sin = [o for o in ordenes_de("seguridad", base="main", entorno={}) if o.titulo.startswith("pruebas de seguridad")]
    con = [
        o
        for o in ordenes_de("seguridad", base="main", entorno={"HASHES_PROHIBIDOS": "a" * 64})
        if o.titulo.startswith("pruebas de seguridad")
    ]
    assert sin[0].entorno == {} and con[0].entorno == {"ABASTO_EXIGIR_HASHES": "si"}


def test_las_salidas_de_las_auditorias_quedan_dentro_del_worktree() -> None:
    for orden in ordenes_de("seguridad", base="main", entorno={}) + ordenes_de("calidad", base="main", entorno={}):
        if orden.salida_a is not None:
            assert RAIZ_REPO in orden.salida_a.parents, orden.titulo


def test_el_npm_y_pip_audit_no_cortan_el_paso_pero_auditar_si() -> None:
    ordenes = {o.titulo: o for o in ordenes_de("seguridad", base="main", entorno={})}
    assert ordenes["pip-audit"].tolera_falla and ordenes["npm audit"].tolera_falla and not ordenes["auditar"].tolera_falla


def test_construccion_no_toca_el_venv_de_desarrollo() -> None:
    sync = next(o for o in ordenes_de("construccion", base="main", entorno={}) if "--no-dev" in o.comando)
    assert Path(sync.entorno["UV_PROJECT_ENVIRONMENT"]) != RAIZ_REPO / ".venv"


def test_una_verificacion_desconocida_se_rechaza(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--solo", "nada"]) == 2
    assert "nada" in capsys.readouterr().err


def test_el_mensaje_final_es_el_de_la_ficha() -> None:
    assert MENSAJE_EN_VERDE == "Verificaciones locales en verde"


@pytest.mark.criterio("RF-ARQ-006.CA2")
def test_la_web_necesita_base_y_corre_vitest_con_base() -> None:
    assert "web" in NECESITAN_BASE
    assert [o.titulo for o in ordenes_de("web", base="main", entorno={})] == [
        "vitest", "vitest con base", "tipos de la API", "tipos de la API sin cambios",
    ]  # fmt: skip
