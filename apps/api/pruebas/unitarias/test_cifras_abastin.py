"""Abasto calcula, Abastín conversa: una cifra del modelo sin respaldo en las herramientas o en la persona no le llega."""

from types import SimpleNamespace
from typing import Any

import pytest

from abasto_api.adaptadores.claude.conversacion import RESPUESTA_SEGURA, cifras_sin_respaldo, conversar

DATOS: list[Any] = [
    {"mostradas": [{"codigo": "A1", "cantidad_a_comprar": 24.0, "valor_clp_sin_iva": 12500.0, "dias_para_agotar": 3.4}]}
]


def test_cifras_del_motor_pasan_en_formato_chileno() -> None:
    texto = "Conviene comprar 24 unidades de A1 por $12.500; quedan para 3,4 días."
    assert cifras_sin_respaldo(texto, DATOS, []) == []


def test_una_cifra_inventada_se_detecta() -> None:
    assert cifras_sin_respaldo("Te ahorras $48.000 al mes.", DATOS, []) == ["48.000"]


def test_las_cifras_de_la_persona_y_los_conteos_chicos_pasan() -> None:
    mensajes = [{"role": "user", "content": "¿Qué pasa con la OC 1234?"}]
    assert cifras_sin_respaldo("La OC 1234 tiene 2 líneas.", [], mensajes) == []


class _Modelo:
    def __init__(self, texto: str) -> None:
        self.vueltas = 0
        self.texto = texto

    async def create(self, **_: Any) -> Any:
        self.vueltas += 1
        if self.vueltas == 1:
            bloque = SimpleNamespace(type="tool_use", name="ver_sugerencias", input={}, id="t1")
            return SimpleNamespace(stop_reason="tool_use", content=[bloque])
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=self.texto)])


async def _ejecutar(_nombre: str, _entrada: dict[str, Any]) -> Any:
    return DATOS[0]


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Compra 24 unidades por $12.500.", "Compra 24 unidades por $12.500."),
        ("Compra 30 unidades por $15.000.", RESPUESTA_SEGURA),
    ],
)
async def test_conversar_reemplaza_el_texto_con_cifras_sin_respaldo(texto: str, esperado: str) -> None:
    cliente = SimpleNamespace(messages=_Modelo(texto))
    respuesta = await conversar(cliente, "s", [], [{"role": "user", "content": "¿qué compro?"}], _ejecutar)
    assert respuesta.texto == esperado
