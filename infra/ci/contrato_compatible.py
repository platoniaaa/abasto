"""Detecta rupturas de compatibilidad entre dos contratos OpenAPI en `/api/v1/` (06 RNF-API-001.CA2, decisión 14 del plan).

Compara el contrato de la base (`main`) con el de la cabeza (la rama). Una ruptura es quitar una ruta, quitar un campo de una
respuesta 2xx, cambiar su tipo, quitar un valor de una enumeración de respuesta o volver obligatorio un campo de entrada. Agregar
campos opcionales no es ruptura, y `/api/v2/` queda fuera de la comparación.

Uso: `uv run python -m infra.ci.contrato_compatible <base.json> <cabeza.json>` (sale con 1 si hay rupturas).
"""

import json
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

PREFIJO_COMPARADO = "/api/v1/"
METODOS = ("get", "put", "post", "delete", "options", "head", "patch", "trace")
_JSON = "application/json"

Esquema = dict[str, Any]
Contrato = dict[str, Any]


def _resolver(contrato: Contrato, esquema: Esquema, vistos: frozenset[str]) -> tuple[Esquema, frozenset[str]]:
    """Sigue las `$ref` de `components/schemas`; devuelve el esquema final y las referencias ya recorridas."""
    while "$ref" in esquema:
        ref = esquema["$ref"]
        if ref in vistos:
            return {"x-ciclo": ref}, vistos
        vistos = vistos | {ref}
        nodo: Any = contrato
        for parte in ref.removeprefix("#/").split("/"):
            nodo = nodo.get(parte, {}) if isinstance(nodo, dict) else {}
        esquema = nodo
    return esquema, vistos


def _variantes(esquema: Esquema) -> list[Esquema]:
    return [*esquema.get("oneOf", []), *esquema.get("anyOf", [])]


def _firma(contrato: Contrato, esquema: Esquema, vistos: frozenset[str]) -> str:
    """Un texto que identifica el tipo del esquema, para comparar tipos sin importar cómo se escribió."""
    esquema, vistos = _resolver(contrato, esquema, vistos)
    if "x-ciclo" in esquema:
        return str(esquema["x-ciclo"])
    variantes = _variantes(esquema)
    if variantes:
        return "|".join(sorted({_firma(contrato, v, vistos) for v in variantes}))
    tipo = esquema.get("type")
    if isinstance(tipo, list):
        return "|".join(sorted(map(str, tipo)))
    if tipo == "array":
        return f"array<{_firma(contrato, esquema.get('items', {}), vistos)}>"
    if tipo is None and "properties" in esquema:
        return "object"
    return str(tipo)


def _campos(contrato: Contrato, esquema: Esquema, prefijo: str, vistos: frozenset[str]) -> Iterator[tuple[str, Esquema, Esquema]]:
    """Cada propiedad (con su ruta `a.b` o `a[].b`) del esquema y de sus hijos: ruta, esquema resuelto y propiedad original."""
    esquema, vistos = _resolver(contrato, esquema, vistos)
    if "x-ciclo" in esquema:
        return
    for variante in [*esquema.get("allOf", []), *_variantes(esquema)]:
        yield from _campos(contrato, variante, prefijo, vistos)
    if esquema.get("type") == "array" or "items" in esquema:
        yield from _campos(contrato, esquema.get("items", {}), f"{prefijo}[]", vistos)
    for nombre, propiedad in esquema.get("properties", {}).items():
        ruta = f"{prefijo}.{nombre}" if prefijo else nombre
        resuelta, vistos_hijo = _resolver(contrato, propiedad, vistos)
        yield ruta, propiedad, resuelta
        yield from _campos(contrato, propiedad, ruta, vistos_hijo if "x-ciclo" not in resuelta else vistos)


def _valores_de_enumeracion(contrato: Contrato, propiedad: Esquema) -> list[Any] | None:
    resuelta, _ = _resolver(contrato, propiedad, frozenset())
    if "enum" in resuelta:
        return list(resuelta["enum"])
    valores: list[Any] = []
    hay = False
    for variante in _variantes(resuelta):
        interno = _valores_de_enumeracion(contrato, variante)
        if interno is not None:
            hay = True
            valores.extend(interno)
    return valores if hay else None


def _respuestas(contrato: Contrato, operacion: Esquema) -> list[Esquema]:
    esquemas = []
    for codigo, respuesta in operacion.get("responses", {}).items():
        if str(codigo).startswith("2"):
            esquema = respuesta.get("content", {}).get(_JSON, {}).get("schema")
            if esquema is not None:
                esquemas.append(esquema)
    return esquemas


def _obligatorios_de_entrada(contrato: Contrato, operacion: Esquema) -> set[str]:
    cuerpo = operacion.get("requestBody", {}).get("content", {}).get(_JSON, {}).get("schema")
    if cuerpo is None:
        return set()
    obligatorios: set[str] = set()
    raiz, _ = _resolver(contrato, cuerpo, frozenset())
    obligatorios.update(raiz.get("required", []))
    for ruta, _propiedad, resuelta in _campos(contrato, cuerpo, "", frozenset()):
        prefijo = ruta
        obligatorios.update(f"{prefijo}.{nombre}" for nombre in resuelta.get("required", []))
    return obligatorios


def _campos_de_respuesta(contrato: Contrato, operacion: Esquema) -> dict[str, tuple[Esquema, Esquema]]:
    campos: dict[str, tuple[Esquema, Esquema]] = {}
    for esquema in _respuestas(contrato, operacion):
        for ruta, propiedad, resuelta in _campos(contrato, esquema, "", frozenset()):
            campos.setdefault(ruta, (propiedad, resuelta))
    return campos


def _operaciones(contrato: Contrato) -> dict[tuple[str, str], Esquema]:
    return {
        (metodo.upper(), ruta): operacion
        for ruta, item in contrato.get("paths", {}).items()
        if ruta.startswith(PREFIJO_COMPARADO)
        for metodo, operacion in item.items()
        if metodo in METODOS
    }


def rupturas(base: Contrato, cabeza: Contrato) -> list[str]:
    """Las rupturas de `cabeza` respecto de `base`, en español y en el orden de las rutas de `base`."""
    resultado: list[str] = []
    operaciones_cabeza = _operaciones(cabeza)
    for (metodo, ruta), operacion_base in sorted(_operaciones(base).items(), key=lambda par: (par[0][1], par[0][0])):
        operacion_cabeza = operaciones_cabeza.get((metodo, ruta))
        sitio = f"{metodo} {ruta}"
        if operacion_cabeza is None:
            resultado.append(f"Se quitó la ruta {sitio}")
            continue
        campos_base = _campos_de_respuesta(base, operacion_base)
        campos_cabeza = _campos_de_respuesta(cabeza, operacion_cabeza)
        for nombre, (propiedad_base, _) in campos_base.items():
            if nombre not in campos_cabeza:
                resultado.append(f"Se quitó el campo de respuesta {nombre} en {sitio}")
                continue
            propiedad_cabeza = campos_cabeza[nombre][0]
            if _firma(base, propiedad_base, frozenset()) != _firma(cabeza, propiedad_cabeza, frozenset()):
                resultado.append(f"Cambió el tipo de {nombre} en {sitio}")
                continue
            valores_base = _valores_de_enumeracion(base, propiedad_base)
            valores_cabeza = _valores_de_enumeracion(cabeza, propiedad_cabeza)
            if valores_base is not None and valores_cabeza is not None:
                resultado.extend(
                    f"Se quitó el valor {valor} de la enumeración {nombre} en {sitio}"
                    for valor in valores_base
                    if valor not in valores_cabeza
                )
        nuevos = _obligatorios_de_entrada(cabeza, operacion_cabeza) - _obligatorios_de_entrada(base, operacion_base)
        resultado.extend(f"Se volvió obligatorio el campo de entrada {nombre} en {sitio}" for nombre in sorted(nuevos))
    return resultado


def principal(argumentos: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]  # Windows usa cp1252 por defecto
    if len(argumentos) != 2:
        print("Uso: python -m infra.ci.contrato_compatible <base.json> <cabeza.json>", file=sys.stderr)
        return 2
    base, cabeza = (json.loads(Path(ruta).read_text(encoding="utf-8")) for ruta in argumentos)
    encontradas = rupturas(base, cabeza)
    for ruptura in encontradas:
        print(ruptura)
    return 1 if encontradas else 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
