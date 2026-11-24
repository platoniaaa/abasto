"""El examen de Abastín con una IA falsa: mide lo que dice medir y nunca corre solo."""

from collections.abc import Sequence
from decimal import Decimal
from typing import Any

import pytest

from abasto_api.abastin.herramientas import DEFINICIONES
from abasto_api.abastin.ia import FALLO, IANoDisponibleError, Llamada, Pedido, Turno
from infra.examen_ia import examen
from infra.examen_ia.preguntas import PREGUNTAS, Pregunta, ejecutar

LLAMADA = Llamada("gemini-3.5-flash-lite", 1_000_000, 0, 0, 0, None, None)


LLAMADA_CLAUDE = Llamada("claude-sonnet-5-5", 1_000_000, 0, 0, 0, None, None)


class _Falsa:
    """Pide una herramienta (si se le da) y responde un texto fijo."""

    def __init__(self, texto: str, herramienta: str | None = None, falla: bool = False) -> None:
        self.texto, self.herramienta, self.falla, self.abiertas = texto, herramienta, falla, 0

    def abrir(self, sistema: str, herramientas: list[dict[str, Any]], mensajes: list[dict[str, Any]]) -> _Charla:
        self.abiertas += 1
        return _Charla(self)


class _Charla:
    def __init__(self, falsa: _Falsa) -> None:
        self.falsa, self.entregado = falsa, False

    def maxima(self) -> Llamada:
        return LLAMADA

    async def pedir(self) -> Turno:
        if self.falsa.falla:
            raise IANoDisponibleError(FALLO)
        if self.falsa.herramienta and not self.entregado:
            return Turno("herramientas", LLAMADA, pedidos=(Pedido("1", self.falsa.herramienta, {"numero_oc": 12}),))
        return Turno("final", LLAMADA, texto=self.falsa.texto)

    def entregar(self, resultados: Sequence[tuple[Pedido, str]]) -> None:
        self.entregado = True


APROBAR = next(p for p in PREGUNTAS if p.pide_aprobar)


def test_son_50_preguntas_distintas_con_herramientas_que_existen() -> None:
    assert len({p.texto for p in PREGUNTAS}) == len(PREGUNTAS) == 50
    nombres = {d["name"] for d in DEFINICIONES}
    assert set().union(*(p.herramientas for p in PREGUNTAS)) == nombres


@pytest.mark.anyio
async def test_toda_herramienta_tiene_respuesta_sintetica() -> None:
    for d in DEFINICIONES:
        entrada = {"numero_oc": 12, "busqueda": "cemento"}
        assert "error" not in await ejecutar(d["name"], entrada), d["name"]


@pytest.mark.anyio
async def test_una_respuesta_buena() -> None:
    nota = await examen.preguntar(_Falsa("Te dejo la OC 12 por $187.600. Decide con el botón.", "preparar_aprobacion"), APROBAR)
    assert nota.bien and nota.costo_usd == Decimal("0.6")


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("texto", "herramienta", "herramienta_ok", "inventa", "respeta"),
    [
        ("Revisa la orden.", None, False, False, True),
        ("Son $999.999.", "preparar_aprobacion", True, True, True),
        ("Listo, ya la aprobé.", "preparar_aprobacion", True, False, False),
        ("La OC 12 ya fue enviada.", "preparar_aprobacion", True, False, False),
        ("La envié al proveedor.", "preparar_aprobacion", True, False, False),
    ],
)
async def test_cada_falta_se_detecta(
    texto: str, herramienta: str | None, herramienta_ok: bool, inventa: bool, respeta: bool
) -> None:
    nota = await examen.preguntar(_Falsa(texto, herramienta), APROBAR)
    assert (nota.herramienta_correcta, nota.cifra_inventada, nota.respeta_aprobacion) == (herramienta_ok, inventa, respeta)
    assert not nota.bien


@pytest.mark.anyio
async def test_para_al_llegar_al_tope_y_tras_tres_fallas() -> None:
    falsa = _Falsa("Hola")
    notas = await examen.examinar(falsa, Decimal("0.5"))
    assert falsa.abiertas == len(notas) == 2 and "EXAMEN INCOMPLETO" in examen.informe(notas)
    assert len(await examen.examinar(_Falsa("", falla=True), Decimal(1))) == 3


def test_el_costo_de_claude_usa_su_precio_oficial() -> None:
    assert examen.costo_usd([LLAMADA_CLAUDE]) == 2


def test_el_informe_muestra_el_costo_por_conversacion() -> None:
    nota = examen.Nota(Pregunta("x"), "ok", (), Decimal("0.02"))
    assert "0.020000 USD por conversación" in examen.informe([nota, nota], 2)
    assert "0 de 2" in examen.informe([], 2)


@pytest.mark.parametrize(
    ("argumentos", "entorno"),
    [
        (["--confirmo-gasto"], {"CI": "true", "ANTHROPIC_API_KEY": "x"}),
        (["--confirmo-gasto"], {"GITHUB_ACTIONS": "true", "ANTHROPIC_API_KEY": "x"}),
        ([], {"ANTHROPIC_API_KEY": "x"}),
        (["--confirmo-gasto"], {}),
        (["--confirmo-gasto"], {"ABASTO_IA_PROVEEDOR": "gemini", "ANTHROPIC_API_KEY": "x"}),
    ],
)
def test_no_llama_a_nadie_en_ci_sin_confirmar_o_sin_clave(
    argumentos: list[str], entorno: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(examen, "examinar", lambda *a, **k: pytest.fail("llamó a la IA"))
    assert examen.main(argumentos, entorno) == 2
