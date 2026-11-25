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
        "on:\n  push:\n    branches: [main]\n  workflow_dispatch:\njobs:\n  a:\n"
        "    if: github.ref == 'refs/heads/main'\n    steps:\n" + PASO_REF + "      - run: desplegar\n        env:\n"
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
    codigo, motivos = previo_al_empuje([LINEA], lambda base, cabeza: True, lambda base, cabeza: flujos)
    exactos = "El flujo .github/workflows/principal.yml solo puede dispararse con push a main y workflow_dispatch"
    assert (codigo, motivos.splitlines()) == (1, [problema, exactos])


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_un_flujo_con_secretos_y_push_fuera_de_main_informa_los_dos() -> None:
    texto = flujo_con_secretos("${{ secrets.VERCEL_TOKEN }}", disparador="push")
    assert empujar_con(texto) == (1, f"{PUSH_FUERA_DE_MAIN}\n{usa_secretos(RUTA, 'VERCEL_TOKEN')}")


MAIN = "github.ref == 'refs/heads/main'"
PRINCIPAL = ".github/workflows/principal.yml"
DISPARADORES_DE_PRINCIPAL = f"El flujo {PRINCIPAL} solo puede dispararse con push a main y workflow_dispatch"
DISPARADORES_VALIDOS = "on:\n  push:\n    branches: [main]\n  workflow_dispatch:\n    inputs:\n      ref:\n        type: string\n"


def sin_ref_de_main(job: str) -> str:
    return f"El job {job} de {PRINCIPAL} cita secretos y su if no exige github.ref == 'refs/heads/main'"


PASO_REF = (
    "      - id: ref_exacta\n        name: Exigir main exacto\n        run: |\n"
    '          [ "$GITHUB_REF" = "refs/heads/main" ] || { echo "Este flujo solo corre en main."; exit 1; }\n'
)


def principal_con(disparadores: str, *, condicion: str | None, secreto: str = "${{ secrets.VERCEL_TOKEN }}") -> str:
    si = f"    if: {condicion}\n" if condicion is not None else ""
    pasos = f"    steps:\n{PASO_REF}      - run: x\n        env:\n          T: {secreto}\n"
    return f"{disparadores}jobs:\n  a:\n{si}    runs-on: ubuntu-24.04\n{pasos}"


def empujar_principal(texto: str) -> tuple[int, str]:
    return previo_al_empuje([LINEA], lambda base, cabeza: True, lambda base, cabeza: {PRINCIPAL: texto})


@pytest.mark.criterio("RF-SEG-014.CA3")
@pytest.mark.parametrize(
    "disparadores",
    [
        "on:\n  push:\n    branches: [main]\n  workflow_dispatch:\n  pull_request:\n",  # vector (a): un PR de la rama
        "on:\n  push:\n    branches: [main]\n  issue_comment:\n",
        "on:\n  push:\n    branches: [main]\n  workflow_run:\n    workflows: [Verificaciones]\n",
        "on:\n  push:\n    branches: [main]\n  workflow_call:\n",
        "on: [workflow_dispatch, pull_request]\n",
        "on:\n  push:\n    branches: [main]\n    paths: ['apps/**']\n  workflow_dispatch:\n",
    ],
)
def test_principal_yml_con_otros_disparadores_se_rechaza(disparadores: str) -> None:
    codigo, motivos = empujar_principal(principal_con(disparadores, condicion=MAIN))
    assert codigo == 1 and DISPARADORES_DE_PRINCIPAL in motivos.splitlines()


@pytest.mark.criterio("RF-SEG-014.CA3")
@pytest.mark.parametrize(
    "condicion",
    [
        None,  # vector (b): `gh workflow run principal.yml --ref <rama>` corre el job de la rama
        "${{ github.event_name == 'workflow_dispatch' }}",
        "${{ github.ref != 'refs/heads/main' }}",
        "${{ github.ref == 'refs/heads/main' || github.event_name == 'workflow_dispatch' }}",
        "${{ always() || github.ref == 'refs/heads/main' }}",
        "${{ !(github.ref == 'refs/heads/main') }}",
        "${{ contains(github.ref, 'refs/heads/main') }}",
        "${{ always() && \"github.ref == 'refs/heads/main'\" }}",
        # Solo valen los textos exactos: `${{ }}` con algo alrededor es siempre verdadero, y lo demás no se razona.
        "${{ github.ref == 'refs/heads/main' }}",
        "${{ github.ref == 'refs/heads/main' }} x",
        "x ${{ github.ref == 'refs/heads/main' }}",
        "github.ref == 'refs/heads/main' && true",
        "github.ref == 'refs/heads/main' || true",
        "always() && github.ref == 'refs/heads/main'",
        "github.ref=='refs/heads/main'",
        "github.ref == 'refs/heads/Main'",
        "|\n      github.ref == 'refs/heads/main'",
        "|-\n      github.ref == 'refs/heads/main'",
        ">-\n      github.ref == 'refs/heads/main'",
        "\"github.ref == 'refs/heads/main'\"",
    ],
)
def test_job_de_principal_con_secretos_sin_ref_de_main_se_rechaza(condicion: str | None) -> None:
    assert empujar_principal(principal_con(DISPARADORES_VALIDOS, condicion=condicion)) == (1, sin_ref_de_main("a"))


@pytest.mark.criterio("RF-SEG-014.CA3")
@pytest.mark.parametrize(
    "condicion",
    [
        MAIN,
        "github.ref == 'refs/heads/main' && needs.ya_verificado.outputs.resultado != 'si'",
        "github.ref == 'refs/heads/main' && github.event_name == 'workflow_dispatch'",
    ],
)
def test_job_de_principal_con_secretos_y_ref_de_main_se_acepta(condicion: str) -> None:
    assert empujar_principal(principal_con(DISPARADORES_VALIDOS, condicion=condicion)) == (0, "")


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_job_de_principal_sin_secretos_no_necesita_ref_de_main() -> None:
    assert empujar_principal(principal_con(DISPARADORES_VALIDOS, condicion=None, secreto="${{ github.token }}")) == (0, "")


@pytest.mark.criterio("RF-SEG-014.CA3")
@pytest.mark.parametrize(
    "secreto",
    ["${{ secrets.HASHES_PROHIBIDOS }}", "${{ toJSON(secrets) }}"],
)
def test_todo_secreto_en_principal_exige_ref_de_main(secreto: str) -> None:
    assert empujar_principal(principal_con(DISPARADORES_VALIDOS, condicion=None, secreto=secreto)) == (1, sin_ref_de_main("a"))


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_job_reutilizable_de_principal_con_secrets_inherit_exige_ref_de_main() -> None:
    texto = f"{DISPARADORES_VALIDOS}jobs:\n  v:\n    uses: ./.github/workflows/verificaciones.yml\n    secrets: inherit\n"
    assert empujar_principal(texto) == (1, sin_ref_de_main("v"))


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_el_principal_yml_del_repositorio_pasa_el_gancho() -> None:
    from infra.rutas import RAIZ_REPO

    texto = (RAIZ_REPO / PRINCIPAL).read_text(encoding="utf-8")
    assert empujar_principal(texto) == (0, "")


def fuera_de_jobs(nombres: str) -> str:
    return f"El flujo {PRINCIPAL} cita secretos fuera de sus jobs ({nombres}): solo pueden citarse dentro de un job con su if"


JOB_SIN_SECRETOS = "jobs:\n  a:\n    runs-on: ubuntu-24.04\n    steps:\n      - run: echo $T\n"
JOB_CON_REF_DE_MAIN = (
    "jobs:\n  a:\n    if: github.ref == 'refs/heads/main'\n    runs-on: ubuntu-24.04\n    steps:\n      - run: echo $T\n"
)


@pytest.mark.criterio("RF-SEG-014.CA3")
@pytest.mark.parametrize(
    ("raiz", "jobs", "nombres"),
    [
        # vector (b) por el `env` del flujo: todo job lo hereda, aunque ninguno cite secretos en su propio texto
        ("env:\n  T: ${{ secrets.VERCEL_TOKEN }}\n", JOB_SIN_SECRETOS, "VERCEL_TOKEN"),
        ("env:\n  T: ${{ secrets.VERCEL_TOKEN }}\n", JOB_CON_REF_DE_MAIN, "VERCEL_TOKEN"),
        ("env:\n  T: ${{ toJSON(secrets) }}\n", JOB_SIN_SECRETOS, "secrets sin nombre"),
        ("env:\n  T: ${{ secrets['FLY_API_TOKEN'] }}\n", JOB_SIN_SECRETOS, "FLY_API_TOKEN"),
        ("env:\n  T: ${{ secrets.HASHES_PROHIBIDOS }}\n", JOB_SIN_SECRETOS, "HASHES_PROHIBIDOS"),
        ("defaults:\n  run:\n    working-directory: ${{ secrets.VERCEL_TOKEN }}\n", JOB_SIN_SECRETOS, "VERCEL_TOKEN"),
    ],
)
def test_principal_yml_con_secretos_fuera_de_jobs_se_rechaza(raiz: str, jobs: str, nombres: str) -> None:
    assert empujar_principal(f"{DISPARADORES_VALIDOS}{raiz}{jobs}") == (1, fuera_de_jobs(nombres))


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_principal_yml_con_github_token_en_el_env_del_flujo_se_acepta() -> None:
    assert empujar_principal(f"{DISPARADORES_VALIDOS}env:\n  T: ${{{{ secrets.GITHUB_TOKEN }}}}\n{JOB_SIN_SECRETOS}") == (0, "")


RESPALDO = ".github/workflows/respaldo.yml"
DISPARADORES_DE_RESPALDO = "on:\n  schedule:\n    - cron: '23 6 * * *'\n  workflow_dispatch:\n"
SECRETO_DE_RESPALDO = "${{ secrets.BD_RESPALDO_PRODUCCION_URL }}"


def empujar_respaldo(disparadores: str, *, condicion: str | None, secreto: str = SECRETO_DE_RESPALDO) -> tuple[int, str]:
    texto = principal_con(disparadores, condicion=condicion, secreto=secreto)
    return previo_al_empuje([LINEA], lambda base, cabeza: True, lambda base, cabeza: {RESPALDO: texto})


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_respaldo_yml_se_acepta_solo_con_sus_reglas() -> None:
    main = MAIN
    assert empujar_respaldo(DISPARADORES_DE_RESPALDO, condicion=main) == (0, "")
    # Otro disparador correría el archivo de la rama con los secretos.
    for disparadores in (DISPARADORES_VALIDOS, "on: schedule\n", DISPARADORES_DE_RESPALDO + "  pull_request:\n"):
        codigo, motivos = empujar_respaldo(disparadores, condicion=main)
        assert codigo == 1 and "solo puede dispararse con schedule y workflow_dispatch" in motivos
    # `gh workflow run respaldo.yml --ref <rama>` no puede correr nada.
    for condicion in (None, "${{ github.ref == 'refs/heads/main' || true }}"):
        codigo, motivos = empujar_respaldo(DISPARADORES_DE_RESPALDO, condicion=condicion)
        assert codigo == 1 and f"El job a de {RESPALDO} cita secretos" in motivos
    # Ni los secretos de despliegue ni todos a la vez.
    for secreto in (
        "${{ secrets.VERCEL_TOKEN }}",
        "${{ toJSON(secrets) }}",
        "${{ secrets.RESPALDO_CLAVE_PRIVADA }}",
        "${{ secrets.BD_RESPALDO_PRUEBAS_URL }}",
        "${{ secrets.BD_TRABAJADOR_URL }}",
    ):
        codigo, motivos = empujar_respaldo(DISPARADORES_DE_RESPALDO, condicion=main, secreto=secreto)
        assert codigo == 1 and "cita secretos que no son suyos" in motivos


def con_pasos(pasos: str, *, extra: str = "") -> str:
    return f"{DISPARADORES_DE_RESPALDO}{extra}jobs:\n  a:\n    if: {MAIN}\n    runs-on: ubuntu-24.04\n    steps:\n{pasos}"


def empujar_texto(ruta: str, texto: str) -> tuple[int, str]:
    return previo_al_empuje([LINEA], lambda base, cabeza: True, lambda base, cabeza: {ruta: texto})


PASO_CON_SECRETO = f"      - run: x\n        env:\n          T: {SECRETO_DE_RESPALDO}\n"
SI_FALLA = "(failure() || cancelled()) && steps.ref_exacta.outcome == 'success'"


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_el_primer_paso_exige_main_exacto_antes_de_cualquier_secreto() -> None:
    """`==` de GitHub no distingue mayúsculas: una rama `Main` pasa el `if` del job, así que el primer paso compara en bash."""
    assert empujar_texto(RESPALDO, con_pasos(PASO_REF + PASO_CON_SECRETO)) == (0, "")
    malos = [
        con_pasos(PASO_CON_SECRETO),
        con_pasos("      - run: otro\n" + PASO_REF + PASO_CON_SECRETO),
        con_pasos(PASO_REF.replace("exit 1", "exit 0") + PASO_CON_SECRETO),
        con_pasos(PASO_REF.replace("        run: |", "        if: false\n        run: |") + PASO_CON_SECRETO),
        con_pasos(PASO_REF.replace("        run: |", "        continue-on-error: true\n        run: |") + PASO_CON_SECRETO),
        con_pasos(PASO_REF.replace("        run: |", "        shell: bash -c true\n        run: |") + PASO_CON_SECRETO),
        con_pasos(PASO_REF + PASO_CON_SECRETO, extra="defaults:\n  run:\n    shell: bash -c true {0}\n"),
        con_pasos(PASO_REF + PASO_CON_SECRETO.replace("- run: x", "- if: failure()\n        run: x")),
        con_pasos(PASO_REF + PASO_CON_SECRETO.replace("- run: x", "- if: always()\n        run: x")),
        con_pasos(PASO_REF + PASO_CON_SECRETO.replace("- run: x", "- if: ${{ !cancelled() }}\n        run: x")),
        con_pasos(PASO_REF + PASO_CON_SECRETO).replace("    steps:", "    env:\n      BASH_ENV: /tmp/x\n    steps:"),
        con_pasos(PASO_REF + PASO_CON_SECRETO).replace("    steps:", "    env:\n      BASH_FUNC_echo%%: () { :; }\n    steps:"),
        con_pasos(PASO_REF + PASO_CON_SECRETO).replace("    steps:", "    env:\n      bash_func_x%%: () { :; }\n    steps:"),
        con_pasos(PASO_REF + PASO_CON_SECRETO).replace("    steps:", "    env: ${{ fromJSON(vars.X) }}\n    steps:"),
        con_pasos(PASO_REF + PASO_CON_SECRETO, extra="env: ${{ fromJSON(vars.X) }}\n"),
        con_pasos(PASO_REF + PASO_CON_SECRETO, extra="env:\n  BASH_FUNC_exit%%: () { :; }\n"),
        con_pasos(PASO_REF + PASO_CON_SECRETO).replace("    steps:", f"    env:\n      T: {SECRETO_DE_RESPALDO}\n    steps:"),
    ]
    for texto in malos:
        codigo, motivos = empujar_texto(RESPALDO, texto)
        assert codigo == 1 and "ref_exacta" in motivos, texto


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_un_paso_con_secreto_y_el_si_permitido_se_acepta() -> None:
    paso = PASO_CON_SECRETO.replace("- run: x", f"- if: {SI_FALLA}\n        run: x")
    assert empujar_texto(RESPALDO, con_pasos(PASO_REF + paso)) == (0, "")


@pytest.mark.criterio("RF-SEG-014.CA3")
@pytest.mark.parametrize("rama", ["Main", "MAIN", "mAin"])
def test_una_rama_que_solo_difiere_de_main_en_mayusculas_se_rechaza(rama: str) -> None:
    for base in (CERO, "b" * 40):
        linea = f"refs/heads/x {'a' * 40} refs/heads/{rama} {base}"
        codigo, motivos = previo_al_empuje([linea], lambda b, c: True, lambda b, c: {})
        assert codigo == 1 and "solo difiere de main en mayúsculas" in motivos
    # Borrarla sí se puede.
    assert previo_al_empuje([f"(delete) {CERO} refs/heads/{rama} {'b' * 40}"], lambda b, c: True, lambda b, c: {}) == (0, "")


@pytest.mark.criterio("RF-SEG-014.CA3")
@pytest.mark.parametrize(
    "valor",
    [
        '"${{ secr\\u0065ts.VERCEL_TOKEN }}"',  # escape de YAML: GitHub lo lee decodificado
        '"${{ secr\\x65ts.VERCEL_TOKEN }}"',
        '"${{ secrets.\\\n            VERCEL_TOKEN }}"',
        "${{ format('}}', toJSON(secrets)) }}",  # `}}` dentro de una cadena no cierra la expresión
        "${{ join(secrets.*, ',') }}",
        "${{ SECRETS['VERCEL_TOKEN'] }}",
        "!!binary JHt7IHNlY3JldHMuVkVSQ0VMX1RPS0VOIH19",
    ],
)
def test_los_secretos_se_buscan_en_el_yaml_ya_decodificado(valor: str) -> None:
    job = "  a:\n    runs-on: ubuntu-24.04\n    steps:\n      - run: x\n        env:\n"
    texto = f"on: pull_request\njobs:\n{job}          T: {valor}\n"
    codigo, motivos = empujar_con(texto)
    assert codigo == 1, motivos


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_secrets_inherit_escapado_y_claves_repetidas_se_rechazan() -> None:
    for texto in (
        'on: pull_request\njobs:\n  a:\n    uses: ./.github/workflows/principal.yml\n    "secr\\u0065ts": "inh\\u0065rit"\n',
        "on: pull_request\non: push\njobs:\n  a:\n    runs-on: x\n    steps:\n      - run: x\n",
    ):
        codigo, _ = empujar_con(texto)
        assert codigo == 1, texto
    # Con claves repetidas no se sabe cuál `if` lee GitHub.
    texto = con_pasos(PASO_REF + PASO_CON_SECRETO).replace("    runs-on", "    if: always()\n    runs-on", 1)
    assert empujar_texto(RESPALDO, texto)[0] == 1
