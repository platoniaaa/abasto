"""La marca de super-admin solo se fija por el comando (07 RF-BD-026.CA6; 01 RF-ADM-001.CA2; Tarea 5 de B1)."""

import json
from typing import Any

import psycopg
import pytest

from infra.rutas import RAIZ_REPO


def propiedades_de_entrada(contrato: dict[str, Any]) -> set[str]:
    """Los nombres de `properties` de cada esquema que alcanza un `requestBody` o un parámetro, siguiendo `$ref`, `allOf`,
    `anyOf`, `oneOf`, `items` y `additionalProperties`, más el `name` de cada parámetro."""
    vistos: set[str] = set()
    nombres: set[str] = set()

    def recorrer(nodo: object) -> None:
        if isinstance(nodo, list):
            for hijo in nodo:
                recorrer(hijo)
            return
        if not isinstance(nodo, dict):
            return
        referencia = nodo.get("$ref")
        if isinstance(referencia, str):
            if referencia in vistos:
                return
            vistos.add(referencia)
            destino: Any = contrato
            for parte in referencia.removeprefix("#/").split("/"):
                destino = destino[parte]
            recorrer(destino)
        nombre = nodo.get("name")
        if isinstance(nombre, str) and "in" in nodo:
            nombres.add(nombre)
        contenido = nodo.get("content")
        if isinstance(contenido, dict):
            recorrer(list(contenido.values()))
        propiedades = nodo.get("properties")
        if isinstance(propiedades, dict):
            nombres.update(propiedades)
            recorrer(list(propiedades.values()))
        for clave in ("allOf", "anyOf", "oneOf", "items", "additionalProperties", "schema"):
            recorrer(nodo.get(clave))

    for operaciones in contrato.get("paths", {}).values():
        for operacion in operaciones.values():
            if not isinstance(operacion, dict):
                continue
            recorrer(operacion.get("requestBody"))
            recorrer(operacion.get("parameters"))
    return nombres


@pytest.mark.criterio("RF-BD-026.CA6", "RF-ADM-001.CA2")
def test_solo_el_comando_de_administracion_nombra_la_url_de_migraciones() -> None:
    raiz = RAIZ_REPO / "apps/api/src/abasto_api"
    nombran = sorted(p.relative_to(raiz).as_posix() for p in raiz.rglob("*.py") if b"BD_MIGRACIONES_URL" in p.read_bytes())
    assert nombran == ["admin/comando.py"]


@pytest.mark.criterio("RF-ADM-001.CA2", "RF-BD-026.CA6")
def test_el_recorrido_encuentra_las_marcas_en_cuerpos_y_parametros() -> None:
    contrato: dict[str, Any] = {
        "paths": {
            "/a": {
                "post": {"requestBody": {"content": {"application/json": {"schema": {"$ref": "#/components/schemas/Entrada"}}}}},
                "get": {"parameters": [{"name": "q", "in": "query", "schema": {"type": "string"}}]},
            },
            "/c": {"get": {"parameters": [{"name": "es_super_admin", "in": "query", "schema": {"type": "boolean"}}]}},
            "/b": {"put": {"requestBody": {"$ref": "#/components/requestBodies/Cuerpo"}}},
        },
        "components": {
            "schemas": {"Entrada": {"type": "object", "properties": {"es_super_admin": {"type": "boolean"}}}},
            "requestBodies": {
                "Cuerpo": {"content": {"multipart/form-data": {"schema": {"properties": {"role": {"type": "string"}}}}}}
            },
        },
    }
    assert propiedades_de_entrada(contrato) == {"es_super_admin", "role", "q"}
    sin_cuerpo = {"paths": {"/c": contrato["paths"]["/c"]}}
    assert propiedades_de_entrada(sin_cuerpo) == {"es_super_admin"}


@pytest.mark.criterio("RF-ADM-001.CA2", "RF-BD-026.CA6")
def test_ninguna_ruta_recibe_la_marca_de_super_admin() -> None:
    contrato = json.loads((RAIZ_REPO / "apps/api/openapi.json").read_text(encoding="utf-8"))
    assert propiedades_de_entrada(contrato) & {"es_super_admin", "role"} == set()


@pytest.mark.bd
@pytest.mark.criterio("RF-ADM-001.CA2", "RF-BD-026.CA6")
def test_la_api_y_el_trabajador_no_escriben_es_super_admin(conexion_migrada: psycopg.Connection[Any]) -> None:
    consulta = "SELECT has_column_privilege(%s, 'abasto.usuario', 'es_super_admin', %s)"
    assert [
        conexion_migrada.execute(consulta, (r, p)).fetchall()[0][0]
        for r in ("abasto_api", "abasto_worker")
        for p in ("INSERT", "UPDATE")
    ] == [False] * 4
