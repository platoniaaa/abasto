"""El comparador de contratos OpenAPI detecta las rupturas de `/api/v1/` (06 RNF-API-001.CA2)."""

import copy
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from infra.ci.contrato_compatible import rupturas

Operacion = tuple[str, str, dict[str, Any]]


def _campo(tipo: str | dict[str, Any]) -> dict[str, Any]:
    """`"string"` o `"integer"` o `{"enum": [...]}` como esquema JSON."""
    return {"type": "string", **tipo} if isinstance(tipo, dict) else {"type": tipo}


def get(ruta: str, respuesta: dict[str, Any]) -> Operacion:
    """Un GET cuya respuesta 200 es un objeto (por `$ref`) con los campos dados."""
    nombre = "Resp" + ruta.replace("/", "_")
    esquema = {"type": "object", "properties": {k: _campo(v) for k, v in respuesta.items()}, "required": list(respuesta)}
    operacion = {
        "responses": {"200": {"content": {"application/json": {"schema": {"$ref": f"#/components/schemas/{nombre}"}}}}},
        "x-esquema": {nombre: esquema},
    }
    return ruta, "get", operacion


def post(ruta: str, entrada: dict[str, Any], obligatorios: list[str]) -> Operacion:
    """Un POST cuyo cuerpo es un objeto (por `$ref`) con los campos dados y los obligatorios indicados."""
    nombre = "Ent" + ruta.replace("/", "_")
    esquema = {"type": "object", "properties": {k: _campo(v) for k, v in entrada.items()}, "required": obligatorios}
    operacion = {
        "requestBody": {"content": {"application/json": {"schema": {"$ref": f"#/components/schemas/{nombre}"}}}},
        "responses": {"201": {"description": "creado"}},
        "x-esquema": {nombre: esquema},
    }
    return ruta, "post", operacion


def contrato(*operaciones: Operacion) -> dict[str, Any]:
    """Un contrato OpenAPI mínimo con las operaciones dadas."""
    resultado: dict[str, Any] = {"openapi": "3.1.0", "paths": {}, "components": {"schemas": {}}}
    for ruta, metodo, original in operaciones:
        operacion = copy.deepcopy(original)
        resultado["components"]["schemas"].update(operacion.pop("x-esquema"))
        resultado["paths"].setdefault(ruta, {})[metodo] = operacion
    return resultado


def _esquema_de(base: dict[str, Any], ruta: str, metodo: str, *, entrada: bool) -> dict[str, Any]:
    operacion = base["paths"][ruta][metodo]
    if entrada:
        ref = operacion["requestBody"]["content"]["application/json"]["schema"]["$ref"]
    else:
        ref = next(iter(operacion["responses"].values()))["content"]["application/json"]["schema"]["$ref"]
    return base["components"]["schemas"][ref.rsplit("/", 1)[1]]  # type: ignore[no-any-return]


def cambiar(base: dict[str, Any], **cambio: Any) -> dict[str, Any]:
    """Copia de `base` con un cambio: quitar_campo, tipo_de_a, obligatorios_post, enum_e, agregar_campo_opcional o ..._v2."""
    copia = copy.deepcopy(base)
    ((clave, valor),) = cambio.items()
    respuesta = _esquema_de(copia, "/api/v1/x", "get", entrada=False)
    if clave == "quitar_campo":
        del respuesta["properties"][valor]
        respuesta["required"].remove(valor)
    elif clave == "tipo_de_a":
        respuesta["properties"]["a"] = {"type": valor}
    elif clave == "obligatorios_post":
        _esquema_de(copia, "/api/v1/x", "post", entrada=True)["required"] = valor
    elif clave == "enum_e":
        respuesta["properties"]["e"]["enum"] = valor
    elif clave == "agregar_campo_opcional":
        respuesta["properties"][valor] = {"type": "string"}
    elif clave == "quitar_campo_v2":
        del _esquema_de(copia, "/api/v2/x", "get", entrada=False)["properties"][valor]
    else:  # pragma: no cover -- error de la prueba misma
        raise ValueError(clave)
    return copia


BASE = contrato(
    get("/api/v1/x", respuesta={"a": "string", "e": {"enum": ["v1", "v2"]}}),
    post("/api/v1/x", entrada={"b": "string"}, obligatorios=[]),
    get("/api/v2/x", respuesta={"a": "string"}),
)


@pytest.mark.criterio("RNF-API-001.CA2")
@pytest.mark.parametrize(
    ("cabeza", "esperado"),
    [
        (
            contrato(post("/api/v1/x", entrada={"b": "string"}, obligatorios=[]), get("/api/v2/x", respuesta={"a": "string"})),
            ["Se quitó la ruta GET /api/v1/x"],
        ),
        (cambiar(BASE, quitar_campo="a"), ["Se quitó el campo de respuesta a en GET /api/v1/x"]),
        (cambiar(BASE, tipo_de_a="integer"), ["Cambió el tipo de a en GET /api/v1/x"]),
        (cambiar(BASE, obligatorios_post=["b"]), ["Se volvió obligatorio el campo de entrada b en POST /api/v1/x"]),
        (cambiar(BASE, enum_e=["v1"]), ["Se quitó el valor v2 de la enumeración e en GET /api/v1/x"]),
        (cambiar(BASE, agregar_campo_opcional="c"), []),
        (cambiar(BASE, quitar_campo_v2="a"), []),  # /api/v2/ queda fuera de la comparación
    ],
)
def test_rupturas(cabeza: dict[str, Any], esperado: list[str]) -> None:
    assert rupturas(BASE, cabeza) == esperado


def _con_anidado(anidado: dict[str, Any]) -> dict[str, Any]:
    respuesta = {"content": {"application/json": {"schema": {"$ref": "#/components/schemas/R"}}}}
    lista = {"type": "array", "items": {"$ref": "#/components/schemas/N"}}
    return {
        "paths": {"/api/v1/y": {"get": {"responses": {"200": respuesta}}}},
        "components": {"schemas": {"R": {"type": "object", "properties": {"a": lista}}, "N": anidado}},
    }


@pytest.mark.criterio("RNF-API-001.CA2")
def test_rupturas_recorre_campos_anidados_y_listas() -> None:
    base = _con_anidado({"type": "object", "properties": {"b": {"type": "string"}, "c": {"type": "string"}}})
    cabeza = _con_anidado({"type": "object", "properties": {"c": {"type": "integer"}}})
    assert rupturas(base, cabeza) == [
        "Se quitó el campo de respuesta a[].b en GET /api/v1/y",
        "Cambió el tipo de a[].c en GET /api/v1/y",
    ]


@pytest.mark.criterio("RNF-API-001.CA2")
def test_rupturas_tolera_esquemas_recursivos() -> None:
    recursivo = {"type": "object", "properties": {"hijo": {"$ref": "#/components/schemas/N"}, "x": {"type": "string"}}}
    assert rupturas(_con_anidado(recursivo), _con_anidado(recursivo)) == []


@pytest.mark.criterio("RNF-API-001.CA2")
def test_cli_sale_con_1_y_lista_las_rupturas(tmp_path: Path) -> None:
    (tmp_path / "base.json").write_text(json.dumps(BASE), encoding="utf-8")
    (tmp_path / "cabeza.json").write_text(json.dumps(cambiar(BASE, quitar_campo="a")), encoding="utf-8")
    comando = [sys.executable, "-m", "infra.ci.contrato_compatible", str(tmp_path / "base.json")]
    roto = subprocess.run(
        [*comando, str(tmp_path / "cabeza.json")], capture_output=True, text=True, encoding="utf-8", check=False
    )
    assert roto.returncode == 1
    assert "Se quitó el campo de respuesta a en GET /api/v1/x" in roto.stdout
    igual = subprocess.run([*comando, str(tmp_path / "base.json")], capture_output=True, text=True, encoding="utf-8", check=False)
    assert igual.returncode == 0
