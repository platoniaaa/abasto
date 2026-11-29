"""El adaptador de correo, el buzón de archivos, la lista permitida y las plantillas (Tarea 7a de B1, bloque A)."""

import email
import json
import re
from datetime import datetime
from email import policy
from pathlib import Path
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest

from abasto_api.config import ErrorConfiguracion
from abasto_api.correo.adaptador import crear_adaptador_correo
from abasto_api.correo.buzon import BuzonArchivos, listar_mensajes
from abasto_api.correo.lista_permitida import destinatario_permitido
from abasto_api.correo.mensaje import ErrorDestinatario, ErrorProveedorNoDisponible, MensajeCorreo, ResultadoEnvio
from abasto_api.correo.opciones import opciones_de_correo
from abasto_api.correo.plantillas import ETIQUETA_DE_ROL, PLANTILLAS, exportar_plantillas, renderizar, texto_de_instante
from abasto_api.ubicaciones import RAIZ_API, RUTA_ENV_EJEMPLO
from infra.local.bd_local import leer_env
from infra.rutas import RAIZ_REPO

REMITENTE = "Abasto <no-responder@abasto.test>"
EMPRESA = UUID("11111111-1111-4111-8111-111111111111")
INVITACION = UUID("22222222-2222-4222-8222-222222222222")
ENLACE = "http://localhost:3000/invitacion/TOKEN123"
ASUNTO = "Ana Prueba te invitó a Ferretería Prueba Uno SpA en Abasto como Comprador"


def mensaje(destinatario: str = "ana@abasto.test", **cambios: object) -> MensajeCorreo:
    base: dict[str, Any] = {
        "plantilla": "invitacion",
        "destinatario": destinatario,
        "asunto": ASUNTO,
        "texto": f"Hola\n\nAcepta aquí: {ENLACE}\n",
        "html": f'<p>Hola</p><p><a href="{ENLACE}">Aceptar</a></p>',
        "enlaces": (ENLACE,),
        "entidad": "invitacion",
        "entidad_id": INVITACION,
        "empresa_id": EMPRESA,
    }
    return MensajeCorreo(**(base | cambios))


@pytest.mark.criterio("RF-ARQ-010.CA6")
def test_lista_permitida_solo_abasto_test() -> None:
    permitidos = ["ana@abasto.test", "ANA@Abasto.Test"]
    bloqueados = ["ana@gmail.com", "ana@evil.abasto.test", "ana@abasto.test.cl", "abasto.test@gmail.com"]
    assert all(destinatario_permitido(c, a) for c in permitidos for a in ("local", "ci", "pruebas"))
    assert not any(destinatario_permitido(c, a) for c in bloqueados for a in ("local", "ci", "pruebas"))
    assert destinatario_permitido("ana@gmail.com", "produccion")  # la lista rige solo en local, ci y pruebas (06 RF-ARQ-010.CA6)


@pytest.mark.criterio("RF-ARQ-010.CA6")
async def test_buzon_escribe_eml_y_json(tmp_path: Path) -> None:
    buzon = BuzonArchivos(tmp_path, remitente=REMITENTE, ambiente="local")
    resultado = await buzon.enviar(mensaje())
    emls, jsons = sorted(tmp_path.glob("*.eml")), sorted(tmp_path.glob("*.json"))  # noqa: ASYNC240 -- prueba
    assert len(emls) == len(jsons) == 1 and emls[0].stem == jsons[0].stem
    registro = json.loads(jsons[0].read_text(encoding="utf-8"))
    assert list(registro) == [
        "v",
        "id",
        "creado_en",
        "pieza",
        "tipo",
        "destinatario",
        "remitente",
        "asunto",
        "enlaces",
        "referencia",
        "archivo",
    ]
    assert registro == {
        "v": 1,
        "id": registro["id"],
        "creado_en": registro["creado_en"],
        "pieza": "api",
        "tipo": "invitacion",
        "destinatario": "ana@abasto.test",
        "remitente": REMITENTE,
        "asunto": ASUNTO,
        "enlaces": [ENLACE],
        "referencia": {"entidad": "invitacion", "entidad_id": str(INVITACION), "empresa_id": str(EMPRESA)},
        "archivo": emls[0].name,
    }
    assert registro["creado_en"].endswith(("-03:00", "-04:00"))
    assert resultado == ResultadoEnvio("enviado", f"buzon-{registro['id']}")
    correo = email.message_from_bytes(emls[0].read_bytes(), policy=policy.default)
    assert (correo["To"], correo["From"], correo["Subject"]) == ("ana@abasto.test", REMITENTE, ASUNTO)
    assert "TOKEN123" in correo.get_body(("plain",)).get_content()  # type: ignore[union-attr]
    assert "<a href" in correo.get_body(("html",)).get_content()  # type: ignore[union-attr]
    assert list(correo.iter_attachments()) == []
    assert [m.destinatario for m in listar_mensajes(tmp_path)] == ["ana@abasto.test"]


@pytest.mark.criterio("RF-ARQ-010.CA6")
async def test_destinatario_fuera_de_la_lista_queda_suprimido(tmp_path: Path) -> None:
    buzon = BuzonArchivos(tmp_path, remitente=REMITENTE, ambiente="pruebas")
    assert await buzon.enviar(mensaje("ana@gmail.com")) == ResultadoEnvio("suprimido_en_pruebas", None)
    assert list(tmp_path.iterdir()) == []  # noqa: ASYNC240 -- prueba


async def test_destinatario_invalido_se_rechaza(tmp_path: Path) -> None:
    buzon = BuzonArchivos(tmp_path, remitente=REMITENTE, ambiente="local")
    for malo in (
        "ana@abasto.test\r\nBcc: x@abasto.test",
        "a@abasto.test, b@abasto.test",
        "Ana <ana@abasto.test>",
        "",
        "sin-arroba",
    ):
        with pytest.raises(ErrorDestinatario) as error:
            await buzon.enviar(mensaje(malo))
        assert "@" not in str(error.value) and error.value.codigo == "DESTINATARIO_INVALIDO"
    assert list(tmp_path.iterdir()) == []  # noqa: ASYNC240 -- prueba


def test_datos_con_saltos_de_linea_no_inyectan_cabeceras() -> None:
    datos = {
        "invitador": "Ana\r\nBcc: x@abasto.test",
        "empresa": "Empresa <b>X</b>",
        "rol": "Comprador",
        "enlace": ENLACE,
        "vence": "09-11-2026 10:00",
    }
    asunto, _texto, html = renderizar("invitacion", datos)
    assert asunto == "Ana Bcc: x@abasto.test te invitó a Empresa <b>X</b> en Abasto como Comprador"
    assert "&lt;b&gt;X&lt;/b&gt;" in html and "<b>X</b>" not in html


@pytest.mark.criterio("RF-PLAT-114.CA2")
def test_plantilla_de_invitacion() -> None:
    vence = texto_de_instante(datetime(2026, 11, 9, 10, 0, tzinfo=ZoneInfo("America/Santiago")))
    datos = {
        "invitador": "Ana Prueba",
        "empresa": "Ferretería Prueba Uno SpA",
        "rol": ETIQUETA_DE_ROL["comprador"],
        "enlace": ENLACE,
        "vence": vence,
    }
    asunto, texto, html = renderizar("invitacion", datos)
    assert asunto == ASUNTO and vence == "09-11-2026 10:00"
    assert ENLACE in texto and "vence el 09-11-2026 10:00" in texto and f'href="{ENLACE}"' in html
    assert not re.search(r"\b(usted|ustedes)\b", texto, re.IGNORECASE)


@pytest.mark.criterio("RF-PLAT-111.CA4")
def test_plantilla_de_aviso() -> None:
    datos = {
        "texto": "Tu carga fue rechazada.",
        "empresa": "Ferretería Prueba Uno SpA",
        "enlace": "http://localhost:3000/avisos?aviso=AAA",
        "enlace_preferencias": "http://localhost:3000/perfil/avisos",
    }
    asunto, texto, html = renderizar("aviso", datos)
    assert asunto == "[Abasto] Tu carga fue rechazada."
    assert "Ferretería Prueba Uno SpA" in texto and "Ver en Abasto: http://localhost:3000/avisos?aviso=AAA" in texto
    assert "http://localhost:3000/perfil/avisos" in texto and ">Ver en Abasto</a>" in html
    sin_pie = {k: v for k, v in datos.items() if k != "enlace_preferencias"}
    asunto2, texto2, _ = renderizar("aviso_obligatorio", sin_pie)  # los obligatorios no llevan el enlace a las preferencias
    assert asunto2 == asunto and "perfil/avisos" not in texto2


@pytest.mark.criterio("RF-PLAT-114.CA1", "RF-PLAT-114.CA2")
def test_plantillas_de_cuenta() -> None:
    entrar, recuperar, verificar = (
        "http://localhost:3000/entrar",
        "http://localhost:3000/recuperar-contrasena",
        "http://localhost:3000/api/auth/verify-email?token=T1",
    )
    esperados = {
        "verificacion": (
            "Confirma tu correo y te mostramos qué comprar esta semana",
            {"nombre": "Ana", "enlace": verificar, "vigencia": "24 horas"},
        ),
        "recuperacion": ("Crea una contraseña nueva en Abasto", {"nombre": "Ana", "enlace": recuperar, "vigencia": "60 minutos"}),
        "ya_tienes_cuenta": ("Ya tienes una cuenta en Abasto", {"enlace_entrar": entrar, "enlace_recuperar": recuperar}),
        "contrasena_cambiada": ("Tu contraseña de Abasto cambió", {"nombre": "Ana", "enlace_recuperar": recuperar}),
        "cuenta_eliminada": ("Tu cuenta de Abasto fue eliminada", {"nombre": "Ana"}),
        "bloqueo_por_intentos": (
            "Bloqueamos tu entrada a Abasto por unos minutos",
            {"minutos": "15", "enlace_recuperar": recuperar},
        ),
        "contratacion": (
            "[Abasto] Contrataste el plan 1 sucursal: Ferretería Uno",
            {"titulo": "Contrataste el plan 1 sucursal", "empresa": "Ferretería Uno", "detalle": "Mensual, 2 UF/mes + IVA."},
        ),
    }
    otras = {
        "invitacion",
        "aviso",
        "aviso_obligatorio",
        "oc_proveedor",
        "oc_proveedor_con_enlace",
        "oc_seguimiento",
    }  # las de OC: comprador digital
    from abasto_api.correo.muestras import DATOS_DE_MUESTRA  # el ciclo de vida: se prueba en test_plantillas_base.py

    assert set(esperados) | otras | set(DATOS_DE_MUESTRA) == set(PLANTILLAS)
    for codigo, (asunto_esperado, datos) in esperados.items():
        asunto, texto, _html = renderizar(codigo, datos)
        assert asunto == asunto_esperado and all(
            valor in texto for valor in datos.values()
        )  # cada plantilla usa todos sus campos
        assert not re.search(r"\b(usted|ustedes)\b|CLP|\$", texto)  # tuteo y sin datos comerciales
        assert PLANTILLAS[codigo].campos == frozenset(datos)


def test_casos_dorados_comunes_con_la_web() -> None:
    for caso in json.loads((RAIZ_API / "pruebas/datos/correo_casos.json").read_text(encoding="utf-8")):
        asunto, texto, html = renderizar(caso["plantilla"], caso["datos"])
        assert {"asunto": asunto, "texto": texto, "html": html} == caso["esperado"], caso["nombre"]


def test_exportacion_de_plantillas_al_dia() -> None:
    exportada = json.loads((RAIZ_REPO / "apps/web/src/lib/correo.plantillas.generado.json").read_text(encoding="utf-8"))
    assert exportada == json.loads(json.dumps(exportar_plantillas()))


def test_opciones_de_correo(config_pruebas, tmp_path: Path) -> None:
    local = config_pruebas.model_copy(update={"ambiente": "local"})
    o = opciones_de_correo(local, {})
    assert (o.carpeta_buzon, o.web_url_base, o.remitente, o.clave_proveedor) == (
        RAIZ_REPO / ".buzon",
        "http://localhost:3000",
        REMITENTE,
        None,
    )
    o = opciones_de_correo(
        local, {"ABASTO_BUZON_DIR": str(tmp_path), "ABASTO_WEB_URL": "http://localhost:3100/", "CORREO_CLAVE_TRABAJADOR": "x"}
    )
    assert (o.carpeta_buzon, o.web_url_base) == (tmp_path, "http://localhost:3100")
    assert isinstance(crear_adaptador_correo(o), BuzonArchivos)
    with pytest.raises(ErrorConfiguracion, match="CORREO_CLAVE_TRABAJADOR"):
        opciones_de_correo(config_pruebas, {})
    with pytest.raises(ErrorProveedorNoDisponible):  # el proveedor real llega en la fase nube (D18)
        crear_adaptador_correo(opciones_de_correo(config_pruebas, {"CORREO_CLAVE_TRABAJADOR": "x"}))


@pytest.mark.criterio("RF-ARQ-001.CA5")
def test_la_api_no_lee_la_clave_de_correo_de_la_web() -> None:
    fuentes = "\n".join(p.read_text(encoding="utf-8") for p in (RAIZ_API / "src").rglob("*.py"))
    assert "CORREO_CLAVE_WEB" not in fuentes and "CORREO_CLAVE_TRABAJADOR" in fuentes
    assert {"CORREO_CLAVE_WEB", "CORREO_CLAVE_TRABAJADOR"} <= set(leer_env(RUTA_ENV_EJEMPLO))
