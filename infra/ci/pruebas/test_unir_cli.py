"""Estado de un PR y CLI de unión (`python -m infra.ci.unir <pr>`): comandos de `gh` y qué cuenta como revisión posterior."""

import subprocess
from collections.abc import Sequence

import pytest

from infra.ci.pruebas.gh_falso import REVISION, GhFalso, revision_de
from infra.ci.unir import ErrorGh, correr_gh, leer_estado_pr, main, motivos_para_no_unir
from infra.ci.verificaciones import VERIFICACIONES

SHA = "a" * 40


def completado(codigo: int, salida: str = "", error: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=["gh"], returncode=codigo, stdout=salida, stderr=error)


@pytest.mark.criterio("RF-MET-005.CA1", "RF-MET-005.CA3")
def test_leer_estado_pr_usa_los_comandos_de_gh_del_plan() -> None:
    gh = GhFalso(sha=SHA)
    estado = leer_estado_pr(7, gh)
    assert gh.llamadas == [
        ("pr", "view", "7", "--json", "headRefOid,isDraft,labels,comments,commits"),
        ("pr", "checks", "7", "--json", "name,state"),
        ("issue", "list", "--label", "main-en-rojo", "--state", "open", "--json", "number"),
        ("api", f"repos/{{owner}}/{{repo}}/compare/main...{SHA}"),
    ]
    assert (estado.numero, estado.sha, estado.es_borrador, estado.al_dia, estado.etiquetas) == (
        7,
        SHA,
        False,
        True,
        frozenset({"revision-aprobada"}),
    )
    assert motivos_para_no_unir(estado) == []


@pytest.mark.criterio("RF-MET-005.CA2")
def test_leer_estado_pr_con_main_en_rojo() -> None:
    estado = leer_estado_pr(7, GhFalso(avisos_main_en_rojo=[12]))
    assert estado.principal_en_rojo is True
    assert motivos_para_no_unir(estado) == ["main está en rojo: primero se corrige o se revierte"]


@pytest.mark.criterio("RF-PRU-006.CA2")
def test_leer_estado_pr_borrador_y_etiqueta_ausente() -> None:
    estado = leer_estado_pr(7, GhFalso(es_borrador=True, etiquetas=[]))
    assert motivos_para_no_unir(estado) == ["El PR es un borrador", "Falta la revisión aprobada (etiqueta revision-aprobada)"]


@pytest.mark.criterio("RF-PRU-006.CA2")
def test_leer_estado_pr_con_una_verificacion_repetida_cuenta_la_peor() -> None:
    gh = GhFalso(verificaciones={"calidad": "SUCCESS"})
    original = gh.__call__

    def con_repetida(args: Sequence[str]) -> str:
        if tuple(args[:2]) == ("pr", "checks"):
            return '[{"name": "calidad", "state": "SUCCESS"}, {"name": "calidad", "state": "FAILURE"}]'
        return original(args)

    estado = leer_estado_pr(7, con_repetida)
    assert estado.verificaciones["calidad"] == "FAILURE"


ENCABEZADO = "## Revisión independiente"


@pytest.mark.criterio("RF-MET-004.CA1", "RF-MET-005.CA3")
@pytest.mark.parametrize(
    ("comentarios", "esperado"),
    [
        ([REVISION], True),
        ([revision_de(SHA[:7])], True),  # el prefijo más corto que se acepta
        ([revision_de(SHA[:12])], True),
        ([revision_de(SHA.upper())], True),  # los sha se comparan sin distinguir mayúsculas
        ([revision_de(SHA[:6])], False),  # menos de 7 caracteres nunca basta
        ([revision_de("b" * 40)], False),  # la revisión es de otra cabeza
        ([revision_de("b" * 7)], False),
        ([revision_de(SHA + "a")], False),  # más largo que un sha
        ([revision_de("zzzzzzz")], False),  # no es hexadecimal
        ([(f"{ENCABEZADO}\nSin observaciones", "2026-11-02T10:00:00Z")], False),  # no nombra la cabeza
        ([(f"{ENCABEZADO}\nMira la Cabeza: {SHA} de ayer", "2026-11-02T10:00:00Z")], False),  # no es una línea propia
        ([(f"{ENCABEZADO}\n> Cabeza: {SHA}", "2026-11-02T10:00:00Z")], False),  # una cita no cuenta
        ([(f"{ENCABEZADO}\nCabeza: {'b' * 40}\nCabeza: {SHA}", "2026-11-02T10:00:00Z")], False),  # dos cabezas: ambiguo
        ([(f"Me parece bien\nCabeza: {SHA}", "2026-11-02T10:00:00Z")], False),  # no empieza con el encabezado
        ([(f"Mira el {ENCABEZADO} de ayer\nCabeza: {SHA}", "2026-11-02T10:00:00Z")], False),
        ([(f"  \n{ENCABEZADO}\nCon espacios antes\nCabeza: {SHA}", "2026-11-02T10:00:00Z")], True),
        ([(f"{ENCABEZADO}\r\nCon fin de línea de Windows\r\nCabeza: {SHA}\r\n", "2026-11-02T10:00:00Z")], True),
        ([(f"{ENCABEZADO}\nCabeza:{SHA}", "2026-11-02T10:00:00Z")], True),  # sin espacio tras los dos puntos
        ([(chr(0xFEFF) + f"{ENCABEZADO}\nCabeza: {SHA}", "2026-11-02T10:00:00Z")], True),  # con marca de orden de bytes
        ([revision_de("b" * 40), REVISION], True),  # una revisión anterior de otra cabeza y la de la cabeza actual
        ([REVISION, revision_de("b" * 40)], True),  # basta con que alguna revisión sea de la cabeza actual
        ([], False),
    ],
)
def test_revision_de_la_cabeza_actual(comentarios: list[tuple[str, str]], esperado: bool) -> None:
    estado = leer_estado_pr(7, GhFalso(sha=SHA, comentarios=comentarios))
    assert estado.revision_posterior is esperado


@pytest.mark.criterio("RF-MET-004.CA1", "RF-MET-005.CA3")
def test_la_hora_de_la_revision_y_la_de_los_commits_no_deciden() -> None:
    # La revisión de la cabeza actual vale aunque se haya publicado antes que los commits de la rama...
    antes_de_los_commits = revision_de(SHA, creada_en="2026-11-01T00:00:00Z")
    assert leer_estado_pr(7, GhFalso(sha=SHA, comentarios=[antes_de_los_commits])).revision_posterior is True
    # ...y una de otra cabeza no vale por ser más nueva que todos los commits.
    de_otra_cabeza = revision_de("b" * 40, creada_en="2026-11-03T00:00:00Z")
    assert leer_estado_pr(7, GhFalso(sha=SHA, comentarios=[de_otra_cabeza])).revision_posterior is False


@pytest.mark.criterio("RF-MET-004.CA1", "RF-MET-005.CA3")
def test_un_commit_hecho_antes_de_la_revision_y_empujado_despues_no_se_une(capsys: pytest.CaptureFixture[str]) -> None:
    # C2 se hizo a las 09:00 sin empujarlo; la sesión revisora comentó sobre C1 a las 10:00; C2 se empujó a las 11:00.
    c1, c2 = "b" * 40, "c" * 40
    gh = GhFalso(sha=c2, ultimo_commit_en="2026-11-02T09:00:00Z", comentarios=[revision_de(c1, creada_en="2026-11-02T10:00:00Z")])
    estado = leer_estado_pr(7, gh)
    assert (estado.revision_posterior, estado.cabeza_revisada) == (False, c1)
    assert motivos_para_no_unir(estado) == [f"La revisión es de otra cabeza: {c1} y el PR está en {c2}"]
    assert main(["7"], gh) == 1
    assert not any(llamada[:2] == ("pr", "merge") for llamada in gh.llamadas)
    assert capsys.readouterr().err.splitlines() == [f"La revisión es de otra cabeza: {c1} y el PR está en {c2}"]


@pytest.mark.criterio("RF-MET-005.CA3")
def test_la_cabeza_revisada_es_la_de_la_revision_mas_reciente() -> None:
    gh = GhFalso(sha="c" * 40, comentarios=[revision_de("a" * 40), revision_de("b" * 40)])
    assert leer_estado_pr(7, gh).cabeza_revisada == "b" * 40


@pytest.mark.criterio("RF-MET-005.CA3")
def test_sin_revision_valida_no_hay_cabeza_revisada() -> None:
    gh = GhFalso(sha=SHA, comentarios=[(f"{ENCABEZADO}\nSin la línea de cabeza", "2026-11-02T10:00:00Z")])
    estado = leer_estado_pr(7, gh)
    assert estado.cabeza_revisada is None
    assert motivos_para_no_unir(estado) == [
        "Falta el comentario de revisión independiente de la cabeza actual (línea Cabeza: <sha>)"
    ]


@pytest.mark.criterio("RF-MET-005.CA1")
def test_main_une_si_la_revision_nombra_un_prefijo_de_la_cabeza(capsys: pytest.CaptureFixture[str]) -> None:
    gh = GhFalso(sha=SHA, comentarios=[revision_de(SHA[:7])])
    assert main(["7"], gh) == 0
    assert gh.llamadas[-1] == ("pr", "merge", "7", "--squash", "--match-head-commit", SHA, "--delete-branch")
    assert f"PR #7 unido en {SHA}" in capsys.readouterr().out


@pytest.mark.criterio("RF-MET-005.CA1")
def test_main_une_con_squash_y_la_cabeza_exacta(capsys: pytest.CaptureFixture[str]) -> None:
    gh = GhFalso(sha=SHA)
    assert main(["7"], gh) == 0
    assert gh.llamadas[-1] == ("pr", "merge", "7", "--squash", "--match-head-commit", SHA, "--delete-branch")
    assert f"PR #7 unido en {SHA}" in capsys.readouterr().out


@pytest.mark.criterio("RF-PRU-006.CA2")
def test_main_no_une_y_dice_el_motivo(capsys: pytest.CaptureFixture[str]) -> None:
    gh = GhFalso(verificaciones=dict.fromkeys(VERIFICACIONES, "SUCCESS") | {"aislamiento": "FAILURE"})
    assert main(["7"], gh) == 1
    assert not any(llamada[:2] == ("pr", "merge") for llamada in gh.llamadas)
    assert capsys.readouterr().err.splitlines() == ["La verificación aislamiento no está en verde (FAILURE)"]


@pytest.mark.criterio("RF-PRU-006.CA2")
def test_main_informa_todos_los_motivos(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["7"], GhFalso(es_borrador=True, behind_by=3, etiquetas=[])) == 1
    assert capsys.readouterr().err.splitlines() == [
        "El PR es un borrador",
        "La rama no está al día con main",
        "Falta la revisión aprobada (etiqueta revision-aprobada)",
    ]


@pytest.mark.criterio("RF-PRU-006.CA2")
def test_main_con_un_error_de_gh_no_une(capsys: pytest.CaptureFixture[str]) -> None:
    def gh_roto(args: Sequence[str]) -> str:
        raise ErrorGh("gh pr view falló (1): no estás autenticado")

    assert main(["7"], gh_roto) == 1
    assert "no estás autenticado" in capsys.readouterr().err


@pytest.mark.criterio("RF-MET-005.CA1")
def test_main_exige_un_numero_de_pr() -> None:
    with pytest.raises(SystemExit):
        main([], GhFalso())


@pytest.mark.criterio("RF-PRU-006.CA2")
@pytest.mark.parametrize("codigo", [0, 1, 8])
def test_correr_gh_acepta_la_salida_de_checks_aunque_haya_fallas_o_pendientes(
    monkeypatch: pytest.MonkeyPatch, codigo: int
) -> None:
    monkeypatch.setattr(
        "infra.ci.unir.subprocess.run", lambda *_a, **_k: completado(codigo, '[{"name": "calidad", "state": "PENDING"}]')
    )
    assert correr_gh(["pr", "checks", "7", "--json", "name,state"]) == '[{"name": "calidad", "state": "PENDING"}]'


@pytest.mark.criterio("RF-PRU-006.CA2")
def test_correr_gh_sin_salida_es_un_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("infra.ci.unir.subprocess.run", lambda *_a, **_k: completado(1, "", "no checks reported"))
    with pytest.raises(ErrorGh, match="no checks reported"):
        correr_gh(["pr", "checks", "7", "--json", "name,state"])


@pytest.mark.criterio("RF-PRU-006.CA2")
def test_correr_gh_falla_si_otro_comando_sale_con_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("infra.ci.unir.subprocess.run", lambda *_a, **_k: completado(1, '[{"number": 1}]', "boom"))
    with pytest.raises(ErrorGh, match="boom"):
        correr_gh(["issue", "list", "--json", "number"])


@pytest.mark.criterio("RF-PRU-006.CA2")
def test_correr_gh_sin_gh_instalado_es_un_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def no_hay_gh(*_a: object, **_k: object) -> subprocess.CompletedProcess[str]:
        raise FileNotFoundError("gh")

    monkeypatch.setattr("infra.ci.unir.subprocess.run", no_hay_gh)
    with pytest.raises(ErrorGh, match="gh"):
        correr_gh(["pr", "view", "7"])
