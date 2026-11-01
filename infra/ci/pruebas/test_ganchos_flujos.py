"""Gancho previo al empuje, casos de borde: disparadores que exponen los secretos del repositorio (D5) y refs que revisa."""

import pytest

from infra.ci.ganchos import ErrorAlRevisarFlujos, previo_al_empuje

CERO = "0" * 40
RUTA = ".github/workflows/x.yml"
LINEA = f"refs/heads/b0/t01 {'a' * 40} refs/heads/b0/t01 {'b' * 40}"
PUSH_FUERA_DE_MAIN = f"El flujo {RUTA} se dispara con push fuera de main"
PULL_REQUEST_TARGET = f"El flujo {RUTA} usa pull_request_target"


def empujar_con(texto: str) -> tuple[int, str]:
    return previo_al_empuje([LINEA], lambda base, cabeza: True, lambda base, cabeza: {RUTA: texto})


def no_consulta_ancestros(base: str, cabeza: str) -> bool:
    raise AssertionError("no se debía consultar git")


def no_consulta_flujos(base: str, cabeza: str) -> dict[str, str]:
    raise AssertionError("no se debía consultar git")


@pytest.mark.criterio("RF-SEG-014.CA3")
@pytest.mark.parametrize(
    "texto",
    [
        "on: push\n",
        "on: [push, pull_request]\n",
        "on:\n  push:\n",
        "on:\n  push:\n    branches: [main, 'release/**']\n",
        "on:\n  push:\n    branches-ignore: [wip]\n",
        "on:\n  push:\n    tags: ['v*']\n",
        "on:\n  push:\n    branches: [main]\n    tags: ['v*']\n",
        "on:\n  push:\n    paths: ['apps/**']\n",
    ],
)
def test_flujo_con_push_fuera_de_main_se_rechaza(texto: str) -> None:
    assert empujar_con(texto) == (1, PUSH_FUERA_DE_MAIN)


@pytest.mark.criterio("RF-SEG-014.CA3")
@pytest.mark.parametrize(
    "texto",
    [
        "on:\n  push:\n    branches: [main]\n",
        "on:\n  push:\n    branches: main\n",
        "on:\n  pull_request:\n    types: [opened, synchronize]\n  workflow_dispatch:\n",
        "on:\n  workflow_call:\n    inputs:\n      base:\n        type: string\n",
        "on: pull_request\n",
        "",
    ],
)
def test_flujo_sin_push_fuera_de_main_se_acepta(texto: str) -> None:
    assert empujar_con(texto) == (0, "")


@pytest.mark.criterio("RF-SEG-014.CA3")
@pytest.mark.parametrize(
    "texto",
    [
        "on: pull_request_target\n",
        "on: [pull_request, pull_request_target]\n",
        "on:\n  pull_request_target:\n    types: [opened]\n",
    ],
)
def test_flujo_con_pull_request_target_se_rechaza(texto: str) -> None:
    assert empujar_con(texto) == (1, PULL_REQUEST_TARGET)


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_flujo_con_los_dos_problemas_los_informa_ambos() -> None:
    assert empujar_con("on:\n  push:\n  pull_request_target:\n") == (1, f"{PUSH_FUERA_DE_MAIN}\n{PULL_REQUEST_TARGET}")


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_flujo_que_no_es_yaml_se_rechaza() -> None:
    assert empujar_con("on: [push\n") == (1, f"El flujo {RUTA} no es un YAML válido")


@pytest.mark.criterio("RF-PRU-006.CA3")
def test_borrar_una_rama_no_revisa_ancestros_ni_flujos() -> None:
    linea = f"(delete) {CERO} refs/heads/b0/t01 {'b' * 40}"
    assert previo_al_empuje([linea], no_consulta_ancestros, no_consulta_flujos) == (0, "")


@pytest.mark.criterio("RF-PRU-006.CA3")
def test_borrar_main_se_rechaza() -> None:
    linea = f"(delete) {CERO} refs/heads/main {'b' * 40}"
    assert previo_al_empuje([linea], no_consulta_ancestros, no_consulta_flujos) == (
        1,
        "No se empuja a main: abre un PR y únelo con infra/ci/unir.py",
    )


@pytest.mark.criterio("RF-PRU-006.CA3")
def test_empuje_a_main_no_revisa_nada_mas() -> None:
    linea = f"refs/heads/b0/t01 {'a' * 40} refs/heads/main {'b' * 40}"
    assert previo_al_empuje([linea], no_consulta_ancestros, no_consulta_flujos)[0] == 1


@pytest.mark.criterio("RF-PRU-006.CA3")
def test_varias_lineas_informan_cada_problema() -> None:
    forzado = f"refs/heads/b0/t02 {'a' * 40} refs/heads/b0/t02 {'c' * 40}"
    a_main = f"refs/heads/b0/t01 {'a' * 40} refs/heads/main {'b' * 40}"
    assert previo_al_empuje([a_main, forzado], lambda base, cabeza: False, lambda base, cabeza: {}) == (
        1,
        "No se empuja a main: abre un PR y únelo con infra/ci/unir.py\nNo se permiten empujes forzados",
    )


@pytest.mark.criterio("RF-PRU-006.CA3")
def test_linea_de_empuje_mal_formada_se_rechaza() -> None:
    codigo, mensaje = previo_al_empuje(["refs/heads/x solo tres"], no_consulta_ancestros, no_consulta_flujos)
    assert codigo == 1 and mensaje.startswith("Línea de empuje no válida")


@pytest.mark.criterio("RF-PRU-006.CA3")
def test_lineas_vacias_se_ignoran() -> None:
    assert previo_al_empuje(["", "  "], no_consulta_ancestros, no_consulta_flujos) == (0, "")


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_rama_nueva_revisa_los_flujos_contra_el_sha_cero() -> None:
    llamadas: list[tuple[str, str]] = []

    def flujos_de(base: str, cabeza: str) -> dict[str, str]:
        llamadas.append((base, cabeza))
        return {}

    linea = f"refs/heads/b0/t01 {'a' * 40} refs/heads/b0/t01 {CERO}"
    assert previo_al_empuje([linea], no_consulta_ancestros, flujos_de) == (0, "")
    assert llamadas == [(CERO, "a" * 40)]


def flujo_con_secretos(*expresiones: str, disparador: str = "pull_request") -> str:
    pasos = "".join(f"      - run: echo 1\n        env:\n          X: {expresion}\n" for expresion in expresiones)
    return f"on: {disparador}\njobs:\n  a:\n    runs-on: ubuntu-24.04\n    steps:\n{pasos}"


def usa_secretos(ruta: str, nombres: str) -> str:
    return f"El flujo {ruta} usa secretos del repositorio ({nombres}): solo principal.yml puede citarlos"


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_no_poder_revisar_los_flujos_rechaza_el_empuje() -> None:
    def flujos_de(base: str, cabeza: str) -> dict[str, str]:
        raise ErrorAlRevisarFlujos("git diff falló (128): fatal: bad object")

    assert previo_al_empuje([LINEA], lambda base, cabeza: True, flujos_de) == (
        1,
        "No se pudieron revisar los flujos: git diff falló (128): fatal: bad object",
    )


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_no_poder_revisar_una_linea_no_impide_informar_las_demas() -> None:
    otra = f"refs/heads/b0/t02 {'a' * 40} refs/heads/b0/t02 {'c' * 40}"

    def flujos_de(base: str, cabeza: str) -> dict[str, str]:
        if base == "b" * 40:
            raise ErrorAlRevisarFlujos("git diff falló (128): fatal: bad object")
        return {RUTA: "on: pull_request_target\n"}

    assert previo_al_empuje([LINEA, otra], lambda base, cabeza: True, flujos_de) == (
        1,
        f"No se pudieron revisar los flujos: git diff falló (128): fatal: bad object\n{PULL_REQUEST_TARGET}",
    )


@pytest.mark.criterio("RF-SEG-014.CA3")
@pytest.mark.parametrize(
    "texto",
    [
        flujo_con_secretos("${{ secrets.HASHES_PROHIBIDOS }}"),
        flujo_con_secretos("${{ secrets.hashes_prohibidos }}"),  # los nombres de secretos no distinguen mayúsculas
        flujo_con_secretos("${{ secrets.GITHUB_TOKEN }}"),  # no es un secreto del repositorio
        flujo_con_secretos("${{ secrets.HASHES_PROHIBIDOS }}", "${{ secrets.GITHUB_TOKEN }}"),
        flujo_con_secretos("${{ secrets['HASHES_PROHIBIDOS'] }}"),
        flujo_con_secretos("${{ github.token }}", "${{ vars.VERCEL_ORG_ID }}"),
        flujo_con_secretos("${{ steps.secrets.outputs.valor }}", "${{ needs.secrets.result }}"),  # un paso o job llamado así
        flujo_con_secretos("${{ contains(github.event.pull_request.title, 'secrets') }}"),  # la palabra, entre comillas
        "on: pull_request\n# no usa ningún secreto\nname: Revisar que no haya secretos\n",
    ],
)
def test_flujo_que_solo_cita_los_secretos_permitidos_se_acepta(texto: str) -> None:
    assert empujar_con(texto) == (0, "")


@pytest.mark.criterio("RF-SEG-014.CA3")
@pytest.mark.parametrize(
    ("texto", "nombres"),
    [
        (flujo_con_secretos("${{ secrets.VERCEL_TOKEN }}"), "VERCEL_TOKEN"),  # el vector de un PR desde una rama propia
        (flujo_con_secretos("${{ secrets.vercel_token }}"), "VERCEL_TOKEN"),
        (flujo_con_secretos("${{ secrets . VERCEL_TOKEN }}"), "VERCEL_TOKEN"),
        (flujo_con_secretos("${{ secrets['VERCEL_TOKEN'] }}"), "VERCEL_TOKEN"),
        (flujo_con_secretos('${{ secrets["VERCEL_TOKEN"] }}'), "VERCEL_TOKEN"),
        (flujo_con_secretos("${{ secrets.HASHES_PROHIBIDOS_OTRO }}"), "HASHES_PROHIBIDOS_OTRO"),  # el nombre entero cuenta
        (
            flujo_con_secretos("${{ secrets.BD_RESPALDO_PRUEBAS_URL }}", "${{ secrets.RENDER_GANCHO_PRUEBAS }}"),
            "BD_RESPALDO_PRUEBAS_URL, RENDER_GANCHO_PRUEBAS",
        ),
        (flujo_con_secretos("${{ secrets.HASHES_PROHIBIDOS }}", "${{ secrets.VERCEL_TOKEN }}"), "VERCEL_TOKEN"),
        (flujo_con_secretos("${{ toJSON(secrets) }}"), "secrets sin nombre"),  # vuelca todos los secretos
        (flujo_con_secretos("${{ secrets[format('{0}_TOKEN', 'VERCEL')] }}"), "secrets sin nombre"),
        (
            "on: pull_request\njobs:\n  a:\n    uses: ./.github/workflows/principal.yml\n    secrets: inherit\n",
            "secrets sin nombre",
        ),
        (flujo_con_secretos("${{ secrets.VERCEL_TOKEN }}", disparador="pull_request_review"), "VERCEL_TOKEN"),
        (flujo_con_secretos("${{ secrets.VERCEL_TOKEN }}", disparador="workflow_dispatch"), "VERCEL_TOKEN"),
    ],
)
def test_flujo_que_cita_otros_secretos_fuera_de_principal_se_rechaza(texto: str, nombres: str) -> None:
    assert empujar_con(texto) == (1, usa_secretos(RUTA, nombres))


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_los_secretos_de_despliegue_solo_se_aceptan_en_principal_yml() -> None:
    texto = (
        "on:\n  push:\n    branches: [main]\njobs:\n  a:\n    steps:\n"
        "      - run: desplegar\n        env:\n"
        "          VERCEL_TOKEN: ${{ secrets.VERCEL_TOKEN }}\n"
        "          RENDER: ${{ secrets.RENDER_GANCHO_PRUEBAS }}\n"
        "          BD: ${{ secrets.BD_MIGRACIONES_PRUEBAS_URL }}\n"
        "          HASHES: ${{ secrets.HASHES_PROHIBIDOS }}\n"
    )
    principal = ".github/workflows/principal.yml"
    assert previo_al_empuje([LINEA], lambda base, cabeza: True, lambda base, cabeza: {principal: texto}) == (0, "")
    assert previo_al_empuje([LINEA], lambda base, cabeza: True, lambda base, cabeza: {RUTA: texto}) == (
        1,
        usa_secretos(RUTA, "BD_MIGRACIONES_PRUEBAS_URL, RENDER_GANCHO_PRUEBAS, VERCEL_TOKEN"),
    )
    otro = ".github/workflows/principal.yaml"  # solo el archivo principal.yml es la excepción
    assert previo_al_empuje([LINEA], lambda base, cabeza: True, lambda base, cabeza: {otro: texto}) == (
        1,
        usa_secretos(otro, "BD_MIGRACIONES_PRUEBAS_URL, RENDER_GANCHO_PRUEBAS, VERCEL_TOKEN"),
    )


@pytest.mark.criterio("RF-SEG-014.CA3")
@pytest.mark.parametrize(
    ("texto", "problema"),
    [
        ("on: push\n", PUSH_FUERA_DE_MAIN.replace(RUTA, ".github/workflows/principal.yml")),
        ("on: pull_request_target\n", PULL_REQUEST_TARGET.replace(RUTA, ".github/workflows/principal.yml")),
    ],
)
def test_principal_yml_tampoco_puede_dispararse_fuera_de_main(texto: str, problema: str) -> None:
    flujos = {".github/workflows/principal.yml": texto}
    assert previo_al_empuje([LINEA], lambda base, cabeza: True, lambda base, cabeza: flujos) == (1, problema)


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_un_flujo_con_secretos_y_push_fuera_de_main_informa_los_dos() -> None:
    texto = flujo_con_secretos("${{ secrets.VERCEL_TOKEN }}", disparador="push")
    assert empujar_con(texto) == (1, f"{PUSH_FUERA_DE_MAIN}\n{usa_secretos(RUTA, 'VERCEL_TOKEN')}")
