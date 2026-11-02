"""Las decisiones de `principal.yml` que leen GitHub: origen del commit y verificación previa (Tarea 21, D4)."""

import json
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from infra.ci.principal import CEROS, ErrorGh, main, origen, pr_unido_del_commit, ya_verificado
from infra.ci.verificaciones import VERIFICACIONES

REPO = "fundador/abasto"
SHA = "c" * 40
CABEZA = "d" * 40
ARBOL = "e" * 40


class GhDePrincipal:
    """Doble de `gh`: el PR que contiene el commit, el árbol de su cabeza y el estado de sus verificaciones."""

    def __init__(
        self,
        *,
        prs: Sequence[Mapping[str, object]] | None = None,
        arbol_de_la_cabeza: str = ARBOL,
        verificaciones: Mapping[str, str] | None = None,
        falla_en: str | None = None,
    ) -> None:
        unido = {"number": 7, "merged_at": "2026-11-02T10:00:00Z", "base": {"ref": "main"}, "head": {"sha": CABEZA}}
        self.prs = [unido] if prs is None else list(prs)
        self.arbol_de_la_cabeza = arbol_de_la_cabeza
        self.verificaciones = dict.fromkeys(VERIFICACIONES, "SUCCESS") if verificaciones is None else dict(verificaciones)
        self.falla_en = falla_en
        self.llamadas: list[tuple[str, ...]] = []

    def __call__(self, args: Sequence[str]) -> str:
        self.llamadas.append(tuple(args))
        if self.falla_en is not None and self.falla_en in " ".join(args):
            raise ErrorGh(f"gh {args[0]} falló")
        if args[0] == "api" and args[1].endswith("/pulls"):
            assert args[1] == f"repos/{REPO}/commits/{SHA}/pulls"
            return json.dumps(self.prs)
        if args[0] == "api" and "/git/commits/" in args[1]:
            return json.dumps({"tree": {"sha": self.arbol_de_la_cabeza}})
        if tuple(args[:2]) == ("pr", "checks"):
            return json.dumps([{"name": nombre, "state": estado} for nombre, estado in self.verificaciones.items()])
        if tuple(args[:2]) == ("issue", "create"):
            return ""
        raise AssertionError(f"Llamada inesperada a gh: {list(args)}")

    def avisos(self) -> list[tuple[str, ...]]:
        return [llamada for llamada in self.llamadas if llamada[:2] == ("issue", "create")]


def test_commit_de_un_pr_unido_pasa() -> None:
    gh = GhDePrincipal()
    assert origen(gh, REPO, SHA, "a" * 40, False, {}) == 0
    assert gh.avisos() == []


def test_commit_sin_pr_abre_el_aviso_y_falla() -> None:
    gh = GhDePrincipal(prs=[])
    assert origen(gh, REPO, SHA, "a" * 40, False, {"GITHUB_RUN_ID": "9"}) == 1
    [aviso] = gh.avisos()
    assert aviso[aviso.index("--label") + 1] == "empuje-directo" and SHA[:7] in aviso[aviso.index("--title") + 1]


def test_pr_sin_unir_o_de_otra_rama_no_cuenta() -> None:
    sin_unir = {"number": 8, "merged_at": None, "base": {"ref": "main"}, "head": {"sha": CABEZA}}
    de_otra_rama = {"number": 9, "merged_at": "2026-11-02T10:00:00Z", "base": {"ref": "rama"}, "head": {"sha": CABEZA}}
    assert pr_unido_del_commit(GhDePrincipal(prs=[sin_unir, de_otra_rama]), REPO, SHA) is None


def test_empuje_forzado_falla_aunque_venga_de_un_pr() -> None:
    gh = GhDePrincipal()
    assert origen(gh, REPO, SHA, "a" * 40, True, {}) == 1
    assert len(gh.avisos()) == 1


def test_primer_empuje_pasa_sin_consultar_a_github() -> None:
    gh = GhDePrincipal(prs=[])
    assert origen(gh, REPO, SHA, CEROS, False, {}) == 0
    assert gh.llamadas == []


def test_si_github_no_responde_no_se_publica() -> None:
    assert origen(GhDePrincipal(falla_en="commits"), REPO, SHA, "a" * 40, False, {}) == 1


def test_ya_verificado_con_el_mismo_arbol_y_nueve_verdes() -> None:
    assert ya_verificado(GhDePrincipal(), REPO, SHA, lambda _sha: ARBOL) is True


@pytest.mark.parametrize(
    ("gh", "arbol"),
    [
        (GhDePrincipal(), "f" * 40),
        (GhDePrincipal(prs=[]), ARBOL),
        (GhDePrincipal(verificaciones=dict.fromkeys(VERIFICACIONES, "SUCCESS") | {"aislamiento": "FAILURE"}), ARBOL),
        (GhDePrincipal(verificaciones={n: "SUCCESS" for n in VERIFICACIONES if n != "web"}), ARBOL),
        (GhDePrincipal(verificaciones=dict.fromkeys(VERIFICACIONES, "SKIPPED")), ARBOL),
    ],
    ids=["otro_arbol", "sin_pr", "una_en_rojo", "falta_una", "saltadas"],
)
def test_no_esta_verificado_si_algo_no_calza(gh: GhDePrincipal, arbol: str) -> None:
    assert ya_verificado(gh, REPO, SHA, lambda _sha: arbol) is False


def test_cli_escribe_el_resultado_en_la_salida(tmp_path: Path) -> None:
    salida = tmp_path / "salida.txt"
    entorno = {"GH_REPO": REPO}
    assert (
        main(
            ["ya_verificado", "--sha", SHA, "--salida", str(salida)],
            gh=GhDePrincipal(),
            arbol_local=lambda _s: ARBOL,
            entorno=entorno,
        )
        == 0
    )
    assert salida.read_text(encoding="utf-8") == "resultado=si\n"
    assert (
        main(
            ["ya_verificado", "--sha", SHA, "--salida", str(salida)],
            gh=GhDePrincipal(),
            arbol_local=lambda _s: "x",
            entorno=entorno,
        )
        == 0
    )
    assert salida.read_text(encoding="utf-8") == "resultado=si\nresultado=no\n"


def test_cli_ante_un_error_de_github_vuelve_a_verificar(tmp_path: Path) -> None:
    salida = tmp_path / "salida.txt"
    gh = GhDePrincipal(falla_en="git/commits")
    assert (
        main(
            ["ya_verificado", "--sha", SHA, "--salida", str(salida)],
            gh=gh,
            arbol_local=lambda _s: ARBOL,
            entorno={"GH_REPO": REPO},
        )
        == 0
    )
    assert salida.read_text(encoding="utf-8") == "resultado=no\n"


def test_cli_de_origen_devuelve_el_codigo_y_exige_el_repositorio() -> None:
    argumentos = ["origen", "--sha", SHA, "--antes", "a" * 40, "--forzado", "false"]
    assert main(argumentos, gh=GhDePrincipal(), entorno={"GH_REPO": REPO}) == 0
    assert main(argumentos, gh=GhDePrincipal(prs=[]), entorno={"GH_REPO": REPO}) == 1
    assert main(argumentos, gh=GhDePrincipal(), entorno={}) == 2
