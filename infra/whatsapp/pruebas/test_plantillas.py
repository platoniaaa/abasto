"""`infra/whatsapp/plantillas.json` y el script que lo sube a Meta (B10). No se contacta a Meta: el transporte es simulado."""

import copy
import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from abasto_api.canales import plantillas as envio
from infra.whatsapp import plantillas, registrar_plantillas


@pytest.fixture
def datos() -> dict[str, Any]:
    return plantillas.cargar()


def _por_nombre(datos: dict[str, Any], nombre: str) -> dict[str, Any]:
    plantilla: dict[str, Any] = next(p for p in datos["plantillas"] if p["name"] == nombre)
    return plantilla


def test_el_archivo_versionado_es_valido_y_calza_con_el_envio(datos: dict[str, Any]) -> None:
    assert plantillas.validar(datos) == []
    assert sorted(plantillas.nombres(datos)) == sorted(envio.TODAS)
    # Las cuatro que pidió el fundador, más la OC al proveedor y las novedades de la OC.
    for nombre in ("abastin_aprobacion_oc", "abastin_resumen_matutino", "abastin_orden_atrasada", "abastin_codigo_vinculacion"):
        assert nombre in envio.TODAS
    aprobacion = _por_nombre(datos, "abastin_aprobacion_oc")
    assert aprobacion["category"] == "UTILITY" and aprobacion["language"] == "es"
    (botones,) = [c for c in aprobacion["components"] if c["type"] == "BUTTONS"]
    assert [b["text"] for b in botones["buttons"]] == ["Dale, aprobar", "No"]
    assert envio.APROBACION_OC.respuestas_rapidas == ("dale", "no")  # el payload «dale:<referencia>» del webhook


@pytest.mark.parametrize(
    ("cambio", "esperado"),
    [
        (lambda d: _por_nombre(d, "abastin_aprobacion_oc").update(name="Abastín Aprobacion"), "minúsculas"),
        (lambda d: _por_nombre(d, "abastin_aprobacion_oc").update(language="es_CL"), "idioma"),
        (lambda d: _por_nombre(d, "abastin_resumen_matutino").update(category="MARKETING"), "categoría"),
        (lambda d: _por_nombre(d, "abastin_orden_atrasada")["components"][0].update(text="Hola {{1}}, la OC {{3}}."), "seguidas"),
        (lambda d: _por_nombre(d, "abastin_novedad_oc")["components"][0].update(text="{{1}}: {{2}} en {{3}}."), "empezar"),
        (lambda d: _por_nombre(d, "abastin_novedad_oc")["components"][0].update(text="Hola {{1}}: {{2}} {{3}}"), "terminar"),
        (lambda d: _por_nombre(d, "abastin_novedad_oc")["components"][0].update(text="Hola {{1}}{{2}}, ve {{3}}."), "sin texto"),
        (lambda d: _por_nombre(d, "abastin_aprobacion_oc")["components"][0].update(example={}), "ejemplo"),
        (lambda d: _por_nombre(d, "abastin_aprobacion_oc")["components"][1].update(text="x" * 61), "pie"),
        (lambda d: _por_nombre(d, "abastin_aprobacion_oc")["components"][2]["buttons"].pop(), "no calza"),
        (lambda d: d["plantillas"].pop(), "no está en plantillas.json"),
        (lambda d: d["plantillas"].append(copy.deepcopy(d["plantillas"][0])), "repetida"),
        (lambda d: d["plantillas"].append(copy.deepcopy(d["plantillas"][0]) | {"name": "abastin_nueva"}), "el envío no la usa"),
        (lambda d: _por_nombre(d, "abastin_codigo_vinculacion")["components"].pop(), "COPY_CODE"),
    ],
)
def test_validar_encuentra_lo_que_meta_o_el_envio_rechazan(datos: dict[str, Any], cambio: Any, esperado: str) -> None:
    cambio(datos)
    problemas = plantillas.validar(datos)
    assert any(esperado in p for p in problemas), problemas


def test_sin_confirmar_solo_muestra_y_no_llama_a_meta(capsys: pytest.CaptureFixture[str]) -> None:
    def prohibido(_: httpx.Request) -> httpx.Response:
        raise AssertionError("no debía llamar a Meta")

    entorno = {"WHATSAPP_TOKEN": "token-que-no-se-imprime", "WHATSAPP_CUENTA_ID": "123"}
    assert registrar_plantillas.principal([], entorno, httpx.MockTransport(prohibido)) == 0
    salida = capsys.readouterr().out
    assert "haría POST https://graph.facebook.com/v21.0/123/message_templates: abastin_aprobacion_oc" in salida
    assert "token-que-no-se-imprime" not in salida


def test_confirmar_exige_token_y_cuenta_y_no_corre_en_ci(capsys: pytest.CaptureFixture[str]) -> None:
    assert registrar_plantillas.principal(["--confirmar"], {}) == 2
    assert registrar_plantillas.principal(["--confirmar"], {"WHATSAPP_TOKEN": "t"}) == 2
    assert registrar_plantillas.principal(["--confirmar"], {"WHATSAPP_TOKEN": "t", "WHATSAPP_CUENTA_ID": "1", "CI": "true"}) == 2
    assert "En CI no se suben" in capsys.readouterr().out


def test_un_archivo_con_problemas_no_se_sube(tmp_path: Path, datos: dict[str, Any]) -> None:
    _por_nombre(datos, "abastin_aprobacion_oc").update(category="MARKETING")
    archivo = tmp_path / "plantillas.json"
    archivo.write_text(json.dumps(datos), encoding="utf-8")
    entorno = {"WHATSAPP_TOKEN": "t", "WHATSAPP_CUENTA_ID": "1"}
    assert registrar_plantillas.principal(["--archivo", str(archivo), "--confirmar"], entorno) == 1


def test_confirmar_sube_cada_plantilla_con_el_formato_de_meta(capsys: pytest.CaptureFixture[str]) -> None:
    vistas: list[httpx.Request] = []

    def responder(peticion: httpx.Request) -> httpx.Response:
        vistas.append(peticion)
        nombre = json.loads(peticion.content)["name"]
        if nombre == "abastin_novedad_oc":
            return httpx.Response(400, json={"error": {"code": 100, "error_subcode": 2388023, "message": "ya existe"}})
        return httpx.Response(200, json={"id": "99", "status": "PENDING", "category": "UTILITY"})

    entorno = {"WHATSAPP_TOKEN": "token-secreto", "WHATSAPP_CUENTA_ID": "777"}
    assert registrar_plantillas.principal(["--confirmar"], entorno, httpx.MockTransport(responder)) == 0
    assert len(vistas) == len(envio.TODAS)
    primera = vistas[0]
    assert str(primera.url) == "https://graph.facebook.com/v21.0/777/message_templates"
    assert primera.headers["Authorization"] == "Bearer token-secreto"
    assert set(json.loads(primera.content)) == {"name", "language", "category", "components"}  # sin `uso` ni `variables`
    salida = capsys.readouterr().out
    assert "abastin_novedad_oc: ya existía en Meta" in salida and "token-secreto" not in salida
