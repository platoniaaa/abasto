"""Lee y valida `infra/whatsapp/plantillas.json`, las plantillas de WhatsApp de Abastín que van a aprobación de Meta.

`validar` devuelve la lista de problemas (vacía si el archivo está bien). Revisa lo que Meta rechaza de entrada (nombre, idioma,
categoría, largo del cuerpo y del pie, variables `{{1}}`... seguidas, que el cuerpo no empiece ni termine con una variable, el
ejemplo de cada variable, los botones) y que calce con lo que usa el envío (`abasto_api.canales.plantillas`): mismos nombres,
categoría, cantidad de variables y botones. Lo usan `registrar_plantillas.py` y las pruebas.
"""

import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Final

from abasto_api.canales import plantillas as envio

ARCHIVO: Final = Path(__file__).resolve().parent / "plantillas.json"
CATEGORIAS: Final = ("UTILITY", "AUTHENTICATION")
"""Abastín no manda publicidad: `MARKETING` no se acepta."""
IDIOMAS: Final = ("es",)
"""Meta no ofrece `es_CL`; las plantillas se aprueban en español (`es`)."""
LARGO_CUERPO: Final = 1024
LARGO_PIE: Final = 60
LARGO_BOTON: Final = 25
_NOMBRE = re.compile(r"[a-z0-9_]{1,512}")
_VARIABLE = re.compile(r"\{\{(\d+)\}\}")
_CLAVES_META: Final = ("name", "language", "category", "components")


def cargar(ruta: Path = ARCHIVO) -> dict[str, Any]:
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    if not isinstance(datos, dict):
        raise ValueError("plantillas.json no es un objeto")
    return datos


def para_meta(plantilla: Mapping[str, Any]) -> dict[str, Any]:
    """Lo que se manda a `POST /<cuenta>/message_templates`: sin `uso` ni la descripción de las variables."""
    return {clave: plantilla[clave] for clave in _CLAVES_META}


def _componente(plantilla: Mapping[str, Any], tipo: str) -> list[Mapping[str, Any]]:
    return [c for c in plantilla.get("components", []) if isinstance(c, Mapping) and c.get("type") == tipo]


def _validar_cuerpo(nombre: str, plantilla: Mapping[str, Any], problemas: list[str]) -> int:
    """Revisa el cuerpo y devuelve cuántas variables tiene."""
    cuerpos = _componente(plantilla, "BODY")
    if len(cuerpos) != 1:
        problemas.append(f"{nombre}: debe tener exactamente un BODY")
        return 0
    (cuerpo,) = cuerpos
    if plantilla.get("category") == "AUTHENTICATION":
        if "text" in cuerpo:
            problemas.append(f"{nombre}: en AUTHENTICATION el texto del cuerpo lo pone Meta (sin `text`)")
        return 1  # el código
    texto = cuerpo.get("text")
    if not isinstance(texto, str) or not texto.strip():
        problemas.append(f"{nombre}: el BODY no tiene texto")
        return 0
    if len(texto) > LARGO_CUERPO:
        problemas.append(f"{nombre}: el cuerpo pasa de {LARGO_CUERPO} caracteres")
    numeros = [int(n) for n in _VARIABLE.findall(texto)]
    if sorted(set(numeros)) != list(range(1, len(set(numeros)) + 1)):
        problemas.append(f"{nombre}: las variables deben ser {{{{1}}}}, {{{{2}}}}... seguidas")
    limpio = texto.strip()
    if _VARIABLE.match(limpio) or re.search(r"\{\{\d+\}\}$", limpio):
        problemas.append(f"{nombre}: el cuerpo no puede empezar ni terminar con una variable")
    if re.search(r"\}\}\s*\{\{", texto):
        problemas.append(f"{nombre}: dos variables seguidas sin texto entre ellas")
    ejemplo = (cuerpo.get("example") or {}).get("body_text")
    cantidad = len(set(numeros))
    if cantidad and (not isinstance(ejemplo, list) or len(ejemplo) != 1 or len(ejemplo[0]) != cantidad):
        problemas.append(f"{nombre}: falta un ejemplo para cada variable (example.body_text)")
    return cantidad


def _validar_pie_y_botones(nombre: str, plantilla: Mapping[str, Any], problemas: list[str]) -> tuple[int, bool]:
    """Revisa el pie y los botones; devuelve cuántas respuestas rápidas hay y si tiene el botón «Copiar código»."""
    autenticacion = plantilla.get("category") == "AUTHENTICATION"
    for pie in _componente(plantilla, "FOOTER"):
        if autenticacion:
            minutos = pie.get("code_expiration_minutes")
            if not isinstance(minutos, int) or not 1 <= minutos <= 90:  # noqa: PLR2004
                problemas.append(f"{nombre}: code_expiration_minutes va de 1 a 90")
        else:
            texto = pie.get("text", "")
            if not isinstance(texto, str) or not texto or len(texto) > LARGO_PIE or _VARIABLE.search(texto):
                problemas.append(f"{nombre}: el pie lleva hasta {LARGO_PIE} caracteres y ninguna variable")
    rapidas, copiar = 0, False
    for grupo in _componente(plantilla, "BUTTONS"):
        botones = grupo.get("buttons") or []
        if not 1 <= len(botones) <= 10:  # noqa: PLR2004
            problemas.append(f"{nombre}: entre 1 y 10 botones")
        for boton in botones:
            tipo = boton.get("type")
            texto = boton.get("text", "")
            if not isinstance(texto, str) or not texto or len(texto) > LARGO_BOTON:
                problemas.append(f"{nombre}: el texto de cada botón lleva hasta {LARGO_BOTON} caracteres")
            if tipo == "QUICK_REPLY" and not autenticacion:
                rapidas += 1
            elif tipo == "OTP" and autenticacion and boton.get("otp_type") == "COPY_CODE":
                copiar = True
            else:
                problemas.append(f"{nombre}: botón {tipo!r} no admitido en {plantilla.get('category')}")
    if autenticacion and not copiar:
        problemas.append(f"{nombre}: AUTHENTICATION lleva el botón OTP COPY_CODE")
    return rapidas, copiar


def validar(datos: Mapping[str, Any]) -> list[str]:
    """Los problemas del archivo; vacía si se puede mandar a Meta y calza con el envío."""
    problemas: list[str] = []
    lista = datos.get("plantillas")
    if not isinstance(datos.get("version"), int) or not isinstance(lista, list) or not lista:
        return ["el archivo necesita `version` (entero) y `plantillas` (lista no vacía)"]
    vistos: set[str] = set()
    for plantilla in lista:
        nombre = str(plantilla.get("name", ""))
        if not _NOMBRE.fullmatch(nombre):
            problemas.append(f"{nombre or '(sin nombre)'}: el nombre va en minúsculas, dígitos y _")
            continue
        if nombre in vistos:
            problemas.append(f"{nombre}: repetida")
        vistos.add(nombre)
        if plantilla.get("language") not in IDIOMAS:
            problemas.append(f"{nombre}: el idioma debe ser uno de {IDIOMAS}")
        if plantilla.get("category") not in CATEGORIAS:
            problemas.append(f"{nombre}: la categoría debe ser una de {CATEGORIAS}")
        descripciones = plantilla.get("variables")
        if not isinstance(plantilla.get("uso"), str) or not isinstance(descripciones, list):
            problemas.append(f"{nombre}: falta `uso` o la lista `variables`")
            descripciones = []
        cantidad = _validar_cuerpo(nombre, plantilla, problemas)
        if len(descripciones) != cantidad:
            problemas.append(f"{nombre}: `variables` describe {len(descripciones)} y el cuerpo tiene {cantidad}")
        rapidas, copiar = _validar_pie_y_botones(nombre, plantilla, problemas)
        usada = envio.TODAS.get(nombre)
        if usada is None:
            problemas.append(f"{nombre}: no está en abasto_api/canales/plantillas.py (el envío no la usa)")
            continue
        if (usada.categoria, usada.variables, len(usada.respuestas_rapidas), usada.copiar_codigo) != (
            plantilla.get("category"),
            cantidad,
            rapidas,
            copiar,
        ):
            problemas.append(f"{nombre}: no calza con abasto_api/canales/plantillas.py (categoría, variables o botones)")
        if plantilla.get("language") != envio.IDIOMA:
            problemas.append(f"{nombre}: el envío usa el idioma {envio.IDIOMA!r}")
    for faltante in sorted(set(envio.TODAS) - vistos):
        problemas.append(f"{faltante}: el envío la usa y no está en plantillas.json")
    return problemas


def nombres(datos: Mapping[str, Any]) -> Sequence[str]:
    return [str(p["name"]) for p in datos.get("plantillas", [])]
