"""Un cliente de Claude simulado para recorrer Abasto en el navegador sin llamar a la API real.

Solo existe en ambiente `local` y solo con `ABASTO_ABASTIN_SIMULADO=1`, con un uso conocido (1.000 tokens de entrada y 200 de
salida) para que el recorrido pruebe guardar conversaciones y contar el tope. Responde un texto fijo que repite la pregunta, salvo
cuando la pregunta nombra el trabajo del comprador digital: entonces pide la herramienta que corresponde (como lo haría Claude) y
responde con lo que ella devolvió, sin agregar números propios.
TODO(definitiva): sale junto con las demás ayudas de ambiente local cuando el recorrido use un servidor de pruebas propio.
"""

import json
import os
import re
from types import SimpleNamespace
from typing import Any

from abasto_api.adaptadores.claude.conversacion import MODELO

_RUTAS = (
    (re.compile(r"\b(aprueb|aprobar|dale)", re.IGNORECASE), "preparar_aprobacion"),
    (re.compile(r"atrasad|seguimiento", re.IGNORECASE), "ver_seguimiento"),
    (re.compile(r"llegaron|lleg[óo] (el|mi)", re.IGNORECASE), "ver_preguntas_recepcion"),
    (re.compile(r"propuest|propone|órdenes listas|ordenes listas", re.IGNORECASE), "ver_propuestas"),
)
_NUMERO = re.compile(r"\b(\d{1,6})\b")


def activo() -> bool:
    return os.environ.get("ABASTO_AMBIENTE") == "local" and os.environ.get("ABASTO_ABASTIN_SIMULADO") == "1"


def _uso() -> SimpleNamespace:
    return SimpleNamespace(input_tokens=1000, output_tokens=200, cache_read_input_tokens=0, cache_creation_input_tokens=0)


def _texto(texto: str) -> SimpleNamespace:
    return SimpleNamespace(
        stop_reason="end_turn", content=[SimpleNamespace(type="text", text=texto)], usage=_uso(), model=MODELO, id=None
    )


def _respuesta_de_herramienta(nombre: str, contenido: str) -> str:
    try:
        datos: Any = json.loads(contenido)
    except ValueError:
        datos = None
    if isinstance(datos, dict) and "error" in datos:
        return f"(Abasto simulado) {datos['error']}"
    if nombre == "ver_propuestas" and isinstance(datos, dict):
        return f"(Abasto simulado) {datos.get('resumen')} Revisa cada una en «Abasto te trae» y apruébala con «Dale»."
    if nombre == "preparar_aprobacion" and isinstance(datos, dict):
        return (
            f"(Abasto simulado) Te traigo la OC N° {datos.get('numero_oc')} a {datos.get('proveedor')}. "
            "Si está bien, aprieta «Dale, aprobar y enviar»; yo no la apruebo."
        )
    if nombre == "ver_seguimiento" and isinstance(datos, list):
        if not datos:
            return "(Abasto simulado) No tienes órdenes atrasadas ni que lleguen hoy."
        return "(Abasto simulado) " + " ".join(f"OC N° {x['numero_oc']} a {x['proveedor']}: {x['situacion']}." for x in datos)
    if nombre == "ver_preguntas_recepcion" and isinstance(datos, dict):
        if not datos.get("preguntas"):
            return "(Abasto simulado) No tienes pedidos por confirmar."
        return "(Abasto simulado) " + " ".join(x["texto_pregunta"] for x in datos["preguntas"]) + " Responde con los botones."
    return "(Abasto simulado) Revisé tus datos."


class _Mensajes:
    async def create(self, **parametros: Any) -> Any:
        ultima = parametros["messages"][-1]["content"]
        if isinstance(ultima, list) and ultima and isinstance(ultima[0], dict) and ultima[0].get("type") == "tool_result":
            pedida = parametros["messages"][-2]["content"][0]
            return _texto(_respuesta_de_herramienta(pedida.name, str(ultima[0]["content"])))
        pregunta = ultima if isinstance(ultima, str) else "tu pregunta"
        for patron, herramienta in _RUTAS:
            if patron.search(pregunta):
                elegida, entrada = herramienta, {}
                if herramienta == "preparar_aprobacion":
                    numero = _NUMERO.search(pregunta)
                    if numero is None:
                        elegida = "ver_propuestas"
                    else:
                        entrada = {"numero_oc": int(numero.group(1))}
                bloque = SimpleNamespace(type="tool_use", id="simulado_1", name=elegida, input=entrada)
                return SimpleNamespace(stop_reason="tool_use", content=[bloque], usage=_uso(), model=MODELO, id=None)
        return _texto(f"(Abasto simulado, ambiente local) Recibí: «{pregunta}». Con la clave real te respondería con tus datos.")


class ClienteSimulado:
    def __init__(self) -> None:
        self.messages = _Mensajes()
