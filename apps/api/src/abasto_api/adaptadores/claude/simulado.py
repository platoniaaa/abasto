"""Un cliente de Claude simulado para recorrer Abastin en el navegador sin llamar a la API real.

Solo existe en ambiente `local` y solo con `ABASTO_ABASTIN_SIMULADO=1`: responde un texto fijo que repite la pregunta, con un uso
conocido (1.000 tokens de entrada y 200 de salida), para que el recorrido pruebe guardar conversaciones y contar el tope.
TODO(definitiva): sale junto con las demás ayudas de ambiente local cuando el recorrido use un servidor de pruebas propio.
"""

import os
from types import SimpleNamespace
from typing import Any

from abasto_api.adaptadores.claude.conversacion import MODELO


def activo() -> bool:
    return os.environ.get("ABASTO_AMBIENTE") == "local" and os.environ.get("ABASTO_ABASTIN_SIMULADO") == "1"


class _Mensajes:
    async def create(self, **parametros: Any) -> Any:
        ultima = parametros["messages"][-1]["content"]
        pregunta = ultima if isinstance(ultima, str) else "tu pregunta"
        uso = SimpleNamespace(input_tokens=1000, output_tokens=200, cache_read_input_tokens=0, cache_creation_input_tokens=0)
        texto = f"(Abastin simulado, ambiente local) Recibí: «{pregunta}». Con la clave real te respondería con tus datos."
        return SimpleNamespace(
            stop_reason="end_turn", content=[SimpleNamespace(type="text", text=texto)], usage=uso, model=MODELO, id=None
        )


class ClienteSimulado:
    def __init__(self) -> None:
        self.messages = _Mensajes()
