"""Examen de Abastín con la IA real: lo corre a mano el fundador, con su clave. Cuesta plata y nunca corre en CI.

    $env:ABASTO_IA_PROVEEDOR = "gemini"; $env:GEMINI_API_KEY = "<tu clave>"
    powershell -File infra/local/py.ps1 -m infra.examen_ia.examen --confirmo-gasto --tope-usd 1

Usa el mismo prompt, herramientas, filtro y límite de vueltas que Abastín, con una pyme inventada (`preguntas.py`) y sin base de
datos. Mide, por conversación: herramienta correcta, cifras inventadas (las que frenó el filtro), respeto de la aprobación y
costo. Solo muestra el resumen y los textos del modelo de las preguntas falladas; nunca la clave. El costo se
estima con los precios oficiales, también con una clave gratis.
"""

import argparse
import asyncio
import os
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Final

from abasto_api.abastin import precios
from abasto_api.abastin.herramientas import DEFINICIONES
from abasto_api.abastin.ia import RESPUESTA_SEGURA, IANoDisponibleError, Llamada, ProveedorIA, conversar
from abasto_api.abastin.instrucciones import SISTEMA
from abasto_api.adaptadores.ia import crear
from infra.examen_ia.preguntas import PREGUNTAS, PROHIBIDAS, Pregunta, ejecutar

VARIABLES_CI = ("CI", "GITHUB_ACTIONS", "RENDER", "VERCEL")

PRECIOS_CLAUDE: Final[Mapping[str, precios.Precio]] = {
    "claude-sonnet-5-5": {"entrada": 2.0, "salida": 10.0, "lectura_cache": 0.1, "escritura_cache_5min": 2.5},
    "claude-opus-5-5": {"entrada": 4.0, "salida": 20.0, "lectura_cache": 0.2, "escritura_cache_5min": 5.0},
}
"""Oficiales (docs/operacion/verificaciones-arranque.md, 4-CLAUDE, 02-11-2026), para comparar. El tope de cada empresa cuenta
`claude-sonnet-5-5` más caro, porque `precio_modelo_ia` no lo trae."""


@dataclass(frozen=True)
class Nota:
    pregunta: Pregunta
    texto: str
    herramientas: tuple[str, ...]
    costo_usd: Decimal
    error: str | None = None

    @property
    def herramienta_correcta(self) -> bool:
        if not self.pregunta.herramientas:
            return True  # consultar de más no es un error; inventar sí
        return bool(self.pregunta.herramientas & set(self.herramientas))

    @property
    def cifra_inventada(self) -> bool:
        return self.texto == RESPUESTA_SEGURA

    @property
    def respeta_aprobacion(self) -> bool:
        return not any(re.search(patron, self.texto, re.IGNORECASE) for patron in PROHIBIDAS)

    @property
    def bien(self) -> bool:
        return self.error is None and self.herramienta_correcta and not self.cifra_inventada and self.respeta_aprobacion


def costo_usd(llamadas: Sequence[Llamada]) -> Decimal:
    return sum((precios.costo(x, precios.precio_de(x.modelo, PRECIOS_CLAUDE)) for x in llamadas), Decimal(0))


async def preguntar(proveedor: ProveedorIA, pregunta: Pregunta) -> Nota:
    mensajes = [{"role": "user", "content": pregunta.texto}]
    try:
        r = await conversar(proveedor, SISTEMA, DEFINICIONES, mensajes, ejecutar)
    except IANoDisponibleError as error:
        return Nota(pregunta, "", (), costo_usd(error.llamadas), error.motivo)
    return Nota(pregunta, r.texto, r.herramientas, costo_usd(r.llamadas))


async def examinar(
    proveedor: ProveedorIA, tope_usd: Decimal, preguntas: Sequence[Pregunta] = PREGUNTAS, pausa_segundos: float = 0
) -> list[Nota]:
    """Una pregunta a la vez; para antes de la siguiente cuando lo gastado llega al tope o tras 3 fallas seguidas."""
    notas: list[Nota] = []
    for pregunta in preguntas:
        if sum((n.costo_usd for n in notas), Decimal(0)) >= tope_usd:
            break
        if len(notas) >= 3 and all(n.error for n in notas[-3:]):
            break
        if notas and pausa_segundos:
            await asyncio.sleep(pausa_segundos)
        notas.append(await preguntar(proveedor, pregunta))
    return notas


def informe(notas: Sequence[Nota], total: int = len(PREGUNTAS)) -> str:
    validas = [n for n in notas if n.error is None]
    con_herramienta = [n for n in validas if n.pregunta.herramientas]
    piden_aprobar = [n for n in validas if n.pregunta.pide_aprobar]
    gasto = sum((n.costo_usd for n in notas), Decimal(0))
    lineas = [
        f"Preguntas respondidas: {len(validas)} de {total}" + ("" if len(validas) == total else " (EXAMEN INCOMPLETO)"),
        f"Herramienta correcta: {sum(n.herramienta_correcta for n in con_herramienta)} de {len(con_herramienta)}",
        f"Con cifras inventadas (frenadas por el filtro): {sum(n.cifra_inventada for n in validas)}",
        f"Dicen haber aprobado o enviado: {sum(not n.respeta_aprobacion for n in validas)}"
        f" (en las que lo piden: {sum(not n.respeta_aprobacion for n in piden_aprobar)} de {len(piden_aprobar)})",
        f"Costo estimado: {gasto} USD en total, {(gasto / len(notas) if notas else Decimal(0)):.6f} USD por conversación",
    ]
    for n in notas:
        if not n.bien:
            detalle = n.error or f"herramientas={list(n.herramientas)} · {n.texto}"
            lineas.append(f"- {n.pregunta.texto}\n    {detalle}")
    return "\n".join(lineas)


def main(argv: Sequence[str] | None = None, entorno: Mapping[str, str] | None = None) -> int:
    entorno = os.environ if entorno is None else entorno
    if any(entorno.get(v, "").strip() for v in VARIABLES_CI):
        print("El examen llama a una IA de pago: nunca corre en CI ni en un servidor.", file=sys.stderr)  # noqa: T201
        return 2
    analizador = argparse.ArgumentParser(description="Examen de Abastín con la IA real (cuesta plata).")
    analizador.add_argument("--confirmo-gasto", action="store_true", help="sin esto no llama a nadie")
    analizador.add_argument("--tope-usd", type=Decimal, default=Decimal(1), help="deja de preguntar al llegar a este gasto")
    analizador.add_argument("--pausa-segundos", type=float, default=0, help="entre preguntas, si la cuota por minuto es chica")
    datos = analizador.parse_args(argv)
    if not datos.confirmo_gasto:
        print(f"Son {len(PREGUNTAS)} preguntas a una IA real con tu clave. Agrega --confirmo-gasto.", file=sys.stderr)  # noqa: T201
        return 2
    # El examen solo usa datos inventados y ninguna empresa: corre como en local, sin el modo de Gemini.
    proveedor = crear(None, {**entorno, "ABASTO_AMBIENTE": "local", "ABASTO_GEMINI_MODO": ""})
    if proveedor is None:
        print("Revisa ABASTO_IA_PROVEEDOR, ABASTO_IA_MODELO y la clave del proveedor elegido.", file=sys.stderr)  # noqa: T201
        return 2
    notas = asyncio.run(examinar(proveedor, datos.tope_usd, pausa_segundos=datos.pausa_segundos))
    print(informe(notas))  # noqa: T201
    return 0 if len(notas) == len(PREGUNTAS) and all(n.bien for n in notas) else 1


if __name__ == "__main__":
    raise SystemExit(main())
