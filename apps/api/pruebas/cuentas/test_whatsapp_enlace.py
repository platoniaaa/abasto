"""B10: «Conectar mi WhatsApp» con un toque (enlace wa.me de un solo uso), «salir», invitación del equipo y panel del fundador.

Modelo del fundador (20-11-2026): un solo número de WhatsApp Business de Abasto (Abastín) conversa con las personas de cada
empresa cliente. Meta está simulado: el webhook se firma aquí con un secreto de prueba y WhatsApp escribe en la carpeta simulada.
"""

import hashlib
import hmac
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse
from uuid import UUID, uuid4

import pytest

from abasto_api.canales import plantillas
from abasto_api.canales.entrante import SIN_EMPRESA
from abasto_api.canales.estado import ESTADO
from abasto_api.canales.mensajeria import WhatsAppSimulado

CANALES = "/api/v1/abastin/mis_canales"
ENLACE = f"{CANALES}/whatsapp/enlace"
RESPONDER = f"{ENLACE}/responder"
EQUIPO = "/api/v1/abastin/equipo/canales"
RUTA_WA = "/api/v1/canales/whatsapp/webhook"
SECRETO = "secreto-de-prueba-del-webhook"
DIGITOS = "56987650001"
OTRO = "56987650002"


@pytest.fixture
def whatsapp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> WhatsAppSimulado:
    carpeta = tmp_path / "whatsapp"
    monkeypatch.setenv("ABASTO_WHATSAPP_DIR", str(carpeta))
    monkeypatch.setenv("WHATSAPP_SECRETO_APP", SECRETO)
    monkeypatch.delenv("WHATSAPP_NUMERO_PUBLICO", raising=False)
    ESTADO.reiniciar()
    return WhatsAppSimulado(carpeta)


def _empresa(cuentas: Any, nombre: str, correo: str, plan: str = "pago") -> tuple[UUID, Any, dict[str, str]]:
    admin = cuentas.persona(correo, f"Admin {nombre}")
    empresa = cuentas.empresa(admin, nombre)
    cuentas.cambiar_plan(empresa, plan)
    return empresa, admin, cuentas.cabeceras(admin, empresa)


def _texto_del_enlace(cuentas: Any, cab: dict[str, str]) -> str:
    r = cuentas.cliente.post(ENLACE, headers=cab)
    assert r.status_code == 200, r.text
    datos = r.json()
    url = urlparse(datos["url"])
    assert (url.scheme, url.netloc, url.path) == ("https", "wa.me", "/56900000000")
    (texto,) = parse_qs(url.query)["text"]
    assert isinstance(texto, str)
    assert texto == datos["texto"] == unquote(datos["url"].split("text=", 1)[1])
    # El código de un solo uso: 20 caracteres al azar (unos 99 bits), que nadie escribe a mano.
    assert re.fullmatch(r"Conectar Abasto: AB-(?:[A-HJKMNP-Z2-9]{5}-){3}[A-HJKMNP-Z2-9]{5}", texto), texto
    return texto


def _webhook(cuentas: Any, numero: str, texto: str) -> Any:
    mensaje = {"from": numero, "id": f"wamid.{uuid4().hex}", "type": "text", "text": {"body": texto}}
    cuerpo = json.dumps({"entry": [{"changes": [{"value": {"messages": [mensaje]}}]}]}).encode()
    firma = "sha256=" + hmac.new(SECRETO.encode(), cuerpo, hashlib.sha256).hexdigest()
    r = cuentas.cliente.post(RUTA_WA, content=cuerpo, headers={"Content-Type": "application/json", "X-Hub-Signature-256": firma})
    assert r.status_code == 200, r.text
    return r.json()


def _conectar(cuentas: Any, cab: dict[str, str], numero: str, texto: str | None = None) -> Any:
    """Manda el código desde `numero` y responde «Sí, es mi número» en la misma sesión; devuelve la respuesta del «Sí»."""
    assert _webhook(cuentas, numero, texto or _texto_del_enlace(cuentas, cab))["aplicados"] == 1
    return cuentas.cliente.post(RESPONDER, json={"es_mio": True}, headers=cab)


def _sin_id(datos: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in datos.items() if k != "id"}


def _whatsapp_de(cuentas: Any, usuario: UUID) -> list[tuple[Any, ...]]:
    filas: list[tuple[Any, ...]] = cuentas.filas(
        "SELECT empresa_id, destino FROM abasto.canal_persona WHERE usuario_id = %(u)s AND canal = 'whatsapp' "
        "AND verificado_en IS NOT NULL ORDER BY empresa_id",
        u=usuario,
    )
    return filas


# ---------------------------------------------------------------------------------------------- vinculación por wa.me


@pytest.mark.bd
def test_el_enlace_vincula_el_numero_que_escribe(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    empresa, admin, cab = _empresa(cuentas, "Enlace Uno", "enlace.uno@abasto.test")
    estado = cuentas.cliente.get(CANALES, headers=cab).json()
    assert (estado["plan_con_whatsapp"], estado["whatsapp_disponible"], estado["numero_abastin"]) == (True, True, "56900000000")
    assert estado["aprueba"] is True
    # Pedir el enlace es una acción delicada, como el código de 6 dígitos.
    sin_reauth = cuentas.cabeceras(admin, empresa, reautenticado_hace=None)
    assert cuentas.cliente.post(ENLACE, headers=sin_reauth).json()["error"]["codigo"] == "REAUTENTICACION_REQUERIDA"
    texto = _texto_del_enlace(cuentas, cab)
    # Mientras no llega el mensaje no hay canal, y se guarda el SHA-256 del código, nunca el código.
    assert cuentas.cliente.get(CANALES, headers=cab).json()["canales"] == []
    guardado = cuentas.valor("SELECT enlace_hash FROM abasto.canal_persona WHERE usuario_id = %(u)s", u=admin.usuario_id)
    assert guardado and texto.split(": ")[1] not in guardado

    correos_antes = len(cuentas.correos())
    # Meta da el número real del remitente, pero todavía no queda vinculado: espera «¿Este es tu número?» en la app.
    assert _webhook(cuentas, DIGITOS, texto) == {"recibidos": 1, "aplicados": 1}
    assert _whatsapp_de(cuentas, admin.usuario_id) == []
    (espera,) = whatsapp.leer(empresa, admin.usuario_id)
    assert "confirma que este es tu número" in espera["texto"]
    estado = cuentas.cliente.get(CANALES, headers=cab).json()
    assert estado["whatsapp_por_confirmar"] == f"+56 9 **** {DIGITOS[-4:]}" and estado["canales"] == []
    r = cuentas.cliente.post(RESPONDER, json={"es_mio": True}, headers=cab)
    assert r.status_code == 200, r.text
    assert r.json()["whatsapp_por_confirmar"] is None
    assert _whatsapp_de(cuentas, admin.usuario_id) == [(empresa, f"+{DIGITOS}")]
    (canal,) = cuentas.cliente.get(CANALES, headers=cab).json()["canales"]
    assert (canal["canal"], canal["verificado"]) == ("whatsapp", True) and DIGITOS[-8:-4] not in str(canal["destino"])
    verificado = [f for f in cuentas.auditoria(empresa) if f.accion == "canal_persona.verificado"]
    assert [_sin_id(f.despues) for f in verificado] == [{"canal": "whatsapp", "via": "enlace"}]
    pendientes = [f for f in cuentas.auditoria(empresa) if f.accion == "canal_persona.pendiente"]
    assert [_sin_id(f.despues) for f in pendientes] == [
        {"canal": "whatsapp", "via": "enlace", "destino": f"+56 9 **** {DIGITOS[-4:]}"}
    ]
    # Bienvenida fija de Abastín por WhatsApp (texto libre: responde dentro de las 24 horas), con cómo desconectar.
    (bienvenida,) = [m for m in whatsapp.leer(empresa, admin.usuario_id) if "Abastín de Abasto" in m["texto"]]
    assert bienvenida["destino"] == f"+{DIGITOS}" and bienvenida["plantilla"] is None
    assert "Abastín" in bienvenida["texto"] and "escribe «salir»" in bienvenida["texto"] and "«dale 12»" in bienvenida["texto"]
    # Correo «Se vinculó tu WhatsApp», sin el número completo.
    (correo,) = cuentas.correos()[correos_antes:]
    assert correo["asunto"] == "Se vinculó tu WhatsApp a Abasto" and DIGITOS not in json.dumps(correo)
    assert ESTADO.vinculos == 1

    # Reusado: el código ya no sirve, y Abastín le responde al número que pida otro.
    assert _webhook(cuentas, OTRO, texto)["aplicados"] == 0
    assert _whatsapp_de(cuentas, admin.usuario_id) == [(empresa, f"+{DIGITOS}")]
    (respuesta,) = whatsapp.leer(SIN_EMPRESA)
    assert respuesta["destino"] == f"+{OTRO}" and "venció o ya se usó" in respuesta["texto"]


@pytest.mark.bd
def test_el_enlace_vence_en_5_minutos_y_solo_vale_el_ultimo(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    _, admin, cab = _empresa(cuentas, "Enlace Vence", "enlace.vence@abasto.test")
    viejo = _texto_del_enlace(cuentas, cab)
    vence = cuentas.valor("SELECT enlace_vence_en - now() FROM abasto.canal_persona WHERE usuario_id = %(u)s", u=admin.usuario_id)
    assert 4 * 60 < vence.total_seconds() <= 5 * 60
    nuevo = _texto_del_enlace(cuentas, cab)
    assert _webhook(cuentas, DIGITOS, viejo)["aplicados"] == 0  # pidió otro: el anterior ya no vale
    cuentas.ejecutar(
        "UPDATE abasto.canal_persona SET enlace_vence_en = now() - interval '1 minute' WHERE usuario_id = %(u)s",
        u=admin.usuario_id,
    )
    assert _webhook(cuentas, DIGITOS, nuevo)["aplicados"] == 0
    assert _whatsapp_de(cuentas, admin.usuario_id) == []
    # El pendiente vence con el código: un número que llegó a tiempo ya no se puede confirmar.
    tercero = _texto_del_enlace(cuentas, cab)
    assert _webhook(cuentas, DIGITOS, tercero)["aplicados"] == 1
    cuentas.ejecutar(
        "UPDATE abasto.canal_persona SET enlace_vence_en = now() - interval '1 second' WHERE usuario_id = %(u)s",
        u=admin.usuario_id,
    )
    assert cuentas.cliente.get(CANALES, headers=cab).json()["whatsapp_por_confirmar"] is None
    assert cuentas.cliente.post(RESPONDER, json={"es_mio": True}, headers=cab).status_code == 404
    assert _whatsapp_de(cuentas, admin.usuario_id) == []
    # Un texto que solo se parece al mensaje del enlace tampoco vincula nada.
    assert _webhook(cuentas, DIGITOS, "Conectar Abasto: AB-AAAAA-AAAAA")["aplicados"] == 0


@pytest.mark.bd
def test_un_numero_verificado_no_se_reemplaza_desde_whatsapp(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    """Revisión de seguridad (hallazgo 1): con el código de otra persona no se le cambia el número que ya tenía verificado."""
    empresa, admin, cab = _empresa(cuentas, "Enlace Fijo", "enlace.fijo@abasto.test")
    assert _conectar(cuentas, cab, DIGITOS).status_code == 200
    assert _webhook(cuentas, OTRO, _texto_del_enlace(cuentas, cab))["aplicados"] == 0
    assert _whatsapp_de(cuentas, admin.usuario_id) == [(empresa, f"+{DIGITOS}")]
    assert any("ya tiene otro WhatsApp conectado" in m["texto"] for m in whatsapp.leer(empresa, admin.usuario_id))
    # Desde el mismo número sí vale (no cambia nada).
    assert _conectar(cuentas, cab, DIGITOS).status_code == 200


@pytest.mark.bd
def test_un_reintento_de_meta_no_se_procesa_dos_veces(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    """Revisión de seguridad (hallazgo 3): el mismo `wamid` dos veces se procesa una sola."""
    empresa, admin, cab = _empresa(cuentas, "Enlace Reintento", "enlace.reintento@abasto.test")
    mensaje = {"from": DIGITOS, "id": f"wamid.{uuid4().hex}", "type": "text", "text": {"body": _texto_del_enlace(cuentas, cab)}}
    cuerpo = json.dumps({"entry": [{"changes": [{"value": {"messages": [mensaje]}}]}]}).encode()
    firma = "sha256=" + hmac.new(SECRETO.encode(), cuerpo, hashlib.sha256).hexdigest()
    cab_wa = {"Content-Type": "application/json", "X-Hub-Signature-256": firma}
    assert cuentas.cliente.post(RUTA_WA, content=cuerpo, headers=cab_wa).json()["aplicados"] == 1
    antes = len(whatsapp.leer(SIN_EMPRESA)) + len(whatsapp.leer(empresa, admin.usuario_id))
    assert cuentas.cliente.post(RUTA_WA, content=cuerpo, headers=cab_wa).json()["aplicados"] == 0
    assert len(whatsapp.leer(SIN_EMPRESA)) + len(whatsapp.leer(empresa, admin.usuario_id)) == antes


@pytest.mark.bd
def test_el_enlace_tiene_tope_por_persona(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    _, _, cab = _empresa(cuentas, "Enlace Tope", "enlace.tope@abasto.test")
    estados = [cuentas.cliente.post(ENLACE, headers=cab).status_code for _ in range(11)]
    assert estados == [200] * 10 + [429]


@pytest.mark.bd
def test_el_codigo_es_de_quien_lo_pidio(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    """El código liga el número a la persona que pidió el enlace, nunca a quien lo manda; con la membresía inactiva, a nadie."""
    empresa_a, admin_a, cab_a = _empresa(cuentas, "Enlace Dueña", "enlace.duena@abasto.test")
    _, admin_b, cab_b = _empresa(cuentas, "Enlace Ajena", "enlace.ajena@abasto.test")
    texto_a = _texto_del_enlace(cuentas, cab_a)
    _texto_del_enlace(cuentas, cab_b)
    assert _conectar(cuentas, cab_a, DIGITOS, texto_a).status_code == 200
    assert _whatsapp_de(cuentas, admin_a.usuario_id) == [(empresa_a, f"+{DIGITOS}")]
    assert _whatsapp_de(cuentas, admin_b.usuario_id) == []  # el de B sigue pendiente, sin número

    comprador = cuentas.persona("carla.enlace@abasto.test", "Carla Compras")
    cuentas.miembro(empresa_a, comprador, "comprador")
    texto_c = _texto_del_enlace(cuentas, cuentas.cabeceras(comprador, empresa_a))
    cuentas.ejecutar(
        "UPDATE abasto.membresia SET estado = 'desactivada' WHERE usuario_id = %(u)s AND empresa_id = %(e)s",
        u=comprador.usuario_id,
        e=empresa_a,
    )
    assert _webhook(cuentas, OTRO, texto_c)["aplicados"] == 0
    assert _whatsapp_de(cuentas, comprador.usuario_id) == []


@pytest.mark.bd
def test_un_numero_no_se_vincula_a_otra_persona(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    empresa_a, admin_a, cab_a = _empresa(cuentas, "Numero Uno", "numero.uno@abasto.test")
    empresa_b, admin_b, cab_b = _empresa(cuentas, "Numero Dos", "numero.dos@abasto.test")
    assert _conectar(cuentas, cab_a, DIGITOS).status_code == 200
    # Otra persona (de otra empresa) no se queda con un número que ya es de alguien en Abasto.
    assert _webhook(cuentas, DIGITOS, _texto_del_enlace(cuentas, cab_b))["aplicados"] == 0
    assert _whatsapp_de(cuentas, admin_b.usuario_id) == []
    assert any("ya está conectado a otra persona" in m["texto"] for m in whatsapp.leer(empresa_b, admin_b.usuario_id))
    # La misma persona en una segunda empresa sí usa su número (un solo Abastín para todas sus empresas).
    cuentas.miembro(empresa_b, admin_a, "administrador")
    assert _conectar(cuentas, cuentas.cabeceras(admin_a, empresa_b), DIGITOS).status_code == 200
    assert _whatsapp_de(cuentas, admin_a.usuario_id) == sorted([(empresa_a, f"+{DIGITOS}"), (empresa_b, f"+{DIGITOS}")])


@pytest.mark.bd
def test_salir_desconecta_en_todas_sus_empresas_y_queda_en_auditoria(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    empresa_a, admin, cab_a = _empresa(cuentas, "Salir Uno", "salir.uno@abasto.test")
    empresa_b, _, _ = _empresa(cuentas, "Salir Dos", "salir.dos@abasto.test")
    cuentas.miembro(empresa_b, admin, "administrador")
    assert _conectar(cuentas, cab_a, DIGITOS).status_code == 200
    assert _conectar(cuentas, cuentas.cabeceras(admin, empresa_b), DIGITOS).status_code == 200
    # Un «salir» de otro número no toca nada.
    assert _webhook(cuentas, OTRO, "salir")["aplicados"] == 0
    assert len(_whatsapp_de(cuentas, admin.usuario_id)) == 2

    assert _webhook(cuentas, DIGITOS, " Salir. ")["aplicados"] == 1
    assert _whatsapp_de(cuentas, admin.usuario_id) == []
    for empresa in (empresa_a, empresa_b):
        quitado = [f for f in cuentas.auditoria(empresa) if f.accion == "canal_persona.quitado"]
        assert [(f.actor_usuario_id, _sin_id(f.antes)) for f in quitado] == [
            (admin.usuario_id, {"canal": "whatsapp", "via": "salir"})
        ]
    # La confirmación va una vez, con la última empresa que desconectó (el orden entre empresas no importa).
    respuestas = [m["texto"] for e in (empresa_a, empresa_b) for m in whatsapp.leer(e, admin.usuario_id)]
    assert sum("desconecté este WhatsApp" in t for t in respuestas) == 1
    assert _webhook(cuentas, DIGITOS, "salir")["aplicados"] == 0  # ya no hay nada que desconectar
    assert ESTADO.salidas == 1


# ------------------------------------------------------------------------------------------------------- permisos


@pytest.mark.bd
def test_gratis_no_tiene_whatsapp(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    empresa, admin, cab = _empresa(cuentas, "Enlace Gratis", "enlace.gratis@abasto.test", plan="gratis")
    estado = cuentas.cliente.get(CANALES, headers=cab).json()
    assert (estado["plan_con_whatsapp"], estado["whatsapp_disponible"]) == (False, False)
    r = cuentas.cliente.post(ENLACE, headers=cab)
    assert r.status_code == 403 and r.json()["error"]["codigo"] == "FUNCION_NO_HABILITADA"
    r = cuentas.cliente.post(f"{EQUIPO}/invitar", json={}, headers=cab)
    assert r.status_code == 403 and r.json()["error"]["codigo"] == "FUNCION_NO_HABILITADA"
    # Un enlace pedido en Premium no vincula si la empresa ya bajó a Gratis.
    cuentas.cambiar_plan(empresa, "pago")
    texto = _texto_del_enlace(cuentas, cab)
    cuentas.cambiar_plan(empresa, "gratis")
    assert _webhook(cuentas, DIGITOS, texto)["aplicados"] == 0
    assert _whatsapp_de(cuentas, admin.usuario_id) == []
    assert any("Premium y Corporativo" in m["texto"] for m in whatsapp.leer(empresa, admin.usuario_id))


@pytest.mark.bd
def test_el_administrador_invita_a_su_equipo_y_ve_quien_conecto(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    empresa, admin, cab = _empresa(cuentas, "Equipo Wsp", "equipo.wsp@abasto.test")
    socia = cuentas.persona("socia.wsp@abasto.test", "Socia Dueña")
    cuentas.miembro(empresa, socia, "administrador")
    comprador = cuentas.persona("comprador.wsp@abasto.test", "Carlos Compras")
    cuentas.miembro(empresa, comprador, "comprador")
    encargado = cuentas.persona("encargado.wsp@abasto.test", "Ema Encargada")
    sucursal = cuentas.valor("SELECT id FROM abasto.sucursal WHERE empresa_id = %(e)s LIMIT 1", e=empresa)
    cuentas.miembro(empresa, encargado, "encargado_sucursal", [sucursal])
    assert _conectar(cuentas, cab, DIGITOS).status_code == 200

    equipo = cuentas.cliente.get(EQUIPO, headers=cab)
    assert equipo.status_code == 200, equipo.text
    vista = {p["nombre"]: (p["aprueba"], p["whatsapp"], p["soy_yo"]) for p in equipo.json()["personas"]}
    assert vista == {
        "Admin Equipo Wsp": (True, True, True),
        "Socia Dueña": (True, False, False),
        "Carlos Compras": (False, False, False),
        "Ema Encargada": (False, False, False),
    }
    assert DIGITOS[-4:] not in equipo.text  # nunca el número de otra persona

    correos_antes = len(cuentas.correos())
    r = cuentas.cliente.post(f"{EQUIPO}/invitar", json={}, headers=cab)
    assert r.status_code == 200, r.text
    assert (r.json()["invitadas"], r.json()["omitidas"]) == (1, 3)
    (invitacion,) = cuentas.correos()[correos_antes:]
    assert invitacion["destinatario"] == "socia.wsp@abasto.test"
    assert "/abastin?conectar=whatsapp" in json.dumps(invitacion, ensure_ascii=False)
    invitaciones = [f.despues for f in cuentas.auditoria(empresa) if f.accion == "canal_persona.invitacion_whatsapp"]
    assert [_sin_id(d) for d in invitaciones] == [{"personas": 1}]
    # El administrador no puede vincular el número de otra persona: el enlace es siempre de quien lo pide.
    r = cuentas.cliente.post(ENLACE, json={"usuario_id": str(socia.usuario_id)}, headers=cab)
    assert r.status_code in (200, 422)
    assert _whatsapp_de(cuentas, socia.usuario_id) == []
    assert cuentas.valor("SELECT count(*) FROM abasto.canal_persona WHERE usuario_id = %(u)s", u=socia.usuario_id) == 0

    # El encargado y el comprador no ven el equipo ni invitan.
    for persona in (encargado, comprador):
        cab_p = cuentas.cabeceras(persona, empresa)
        assert cuentas.cliente.post(f"{EQUIPO}/invitar", json={}, headers=cab_p).status_code == 403
    assert cuentas.cliente.get(EQUIPO, headers=cuentas.cabeceras(encargado, empresa)).status_code == 403
    # Pero cualquiera conecta su propio WhatsApp.
    assert cuentas.cliente.post(ENLACE, headers=cuentas.cabeceras(encargado, empresa)).status_code == 200


# ------------------------------------------------------------------------------------- aislamiento y panel del fundador


@pytest.mark.bd
def test_aislamiento_y_panel_del_fundador(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    empresa_a, admin_a, cab_a = _empresa(cuentas, "Aisla Wsp Uno", "aisla.uno@abasto.test")
    empresa_b, _, cab_b = _empresa(cuentas, "Aisla Wsp Dos", "aisla.dos@abasto.test")
    assert _conectar(cuentas, cab_a, DIGITOS).status_code == 200
    nombres_b = [p["nombre"] for p in cuentas.cliente.get(EQUIPO, headers=cab_b).json()["personas"]]
    assert nombres_b == ["Admin Aisla Wsp Dos"]
    assert cuentas.cliente.get(CANALES, headers=cab_b).json()["canales"] == []
    # Desde la empresa B no se ve la fila de A, ni con la RLS de la API.
    assert cuentas.cliente.post(f"{CANALES}/quitar", json={"canal": "whatsapp"}, headers=cab_b).status_code == 200
    assert len(_whatsapp_de(cuentas, admin_a.usuario_id)) == 1

    fundador = cuentas.persona("fundador.wsp@abasto.test", "Fundador", super_admin=True)
    cab_f = cuentas.cabeceras(fundador)
    assert cuentas.cliente.get("/api/v1/plataforma/whatsapp", headers=cab_a).status_code == 403
    r = cuentas.cliente.get("/api/v1/plataforma/whatsapp", headers=cab_f)
    assert r.status_code == 200, r.text
    estado = r.json()
    assert estado["claves"] == dict.fromkeys(
        ("token", "numero_id", "numero_publico", "secreto_app", "token_verificacion"), False
    ) | {"secreto_app": True}
    assert estado["envio_real"] is False and estado["webhook"]["validos"] == 1 and estado["vinculos"] == 1
    assert [p["nombre"] for p in estado["plantillas"]] == list(plantillas.TODAS)
    assert not any(p["aprobada"] for p in estado["plantillas"])
    conectados = {e["empresa_id"]: e["whatsapp_conectados"] for e in estado["empresas"]}
    assert (conectados[str(empresa_a)], conectados[str(empresa_b)]) == (1, 0)
    assert DIGITOS[-4:] not in r.text and SECRETO not in r.text
    # El fundador marca las plantillas que Meta ya aprobó.
    ruta = "/api/v1/plataforma/whatsapp/plantillas"
    marcado = cuentas.cliente.post(f"{ruta}/abastin_aprobacion_oc", json={"aprobada": True}, headers=cab_f).json()
    assert [p["nombre"] for p in marcado["plantillas"] if p["aprobada"]] == ["abastin_aprobacion_oc"]
    desmarcado = cuentas.cliente.post(f"{ruta}/abastin_aprobacion_oc", json={"aprobada": False}, headers=cab_f).json()
    assert not any(p["aprobada"] for p in desmarcado["plantillas"])
    assert cuentas.cliente.post(f"{ruta}/no_existe", json={"aprobada": True}, headers=cab_f).status_code == 404
    # Una firma mala cuenta como rechazada y deja un error sin datos personales.
    malo = cuentas.cliente.post(RUTA_WA, content=b"{}", headers={"X-Hub-Signature-256": "sha256=00"})
    assert malo.status_code == 401
    estado = cuentas.cliente.get("/api/v1/plataforma/whatsapp", headers=cab_f).json()
    assert estado["webhook"]["rechazados"] == 1 and estado["errores"][0]["codigo"] == "FIRMA_INVALIDA"


@pytest.mark.bd
def test_bandeja_simulada_solo_en_local(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    empresa, admin, cab = _empresa(cuentas, "Simulada Wsp", "simulada.wsp@abasto.test")
    texto = _texto_del_enlace(cuentas, cab)
    r = cuentas.cliente.post("/api/v1/dev/whatsapp/entrante", json={"numero": f"+{DIGITOS}", "texto": texto}, headers=cab)
    if str(cuentas.config.ambiente) == "local":
        assert r.json() == {"recibidos": 1, "aplicados": 1}
        assert _whatsapp_de(cuentas, admin.usuario_id) == []  # pendiente hasta el «Sí» en la app
        assert cuentas.cliente.post(RESPONDER, json={"es_mio": True}, headers=cab).status_code == 200
        assert _whatsapp_de(cuentas, admin.usuario_id) == [(empresa, f"+{DIGITOS}")]
    else:
        assert r.status_code == 404
        assert _whatsapp_de(cuentas, admin.usuario_id) == []


# ------------------------------------------------------------------- confirmar en la app (revisión de seguridad, 21-11-2026)


@pytest.mark.bd
def test_el_atacante_que_manda_primero_no_queda_vinculado(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    """Quien manda primero el código (un QR fotografiado, un enlace del historial) no queda vinculado sin el «Sí» en la app."""
    empresa, admin, cab = _empresa(cuentas, "Atacante Wsp", "atacante.wsp@abasto.test")
    texto = _texto_del_enlace(cuentas, cab)
    assert _webhook(cuentas, OTRO, texto)["aplicados"] == 1  # el atacante
    assert _whatsapp_de(cuentas, admin.usuario_id) == []
    assert (
        cuentas.valor(
            "SELECT verificado_en FROM abasto.canal_persona WHERE usuario_id = %(u)s AND canal = 'whatsapp'", u=admin.usuario_id
        )
        is None
    )
    # Ni le llega la bienvenida ni el correo «Se vinculó»: solo «confirma en la app».
    (unico,) = whatsapp.leer(empresa, admin.usuario_id)
    assert unico["destino"] == f"+{OTRO}" and "Abastín de Abasto" not in unico["texto"]
    # La persona dueña llega después con el mismo código: ya hay un pendiente, no lo pisa, y la app muestra el del atacante.
    assert _webhook(cuentas, DIGITOS, texto)["aplicados"] == 0
    assert cuentas.cliente.get(CANALES, headers=cab).json()["whatsapp_por_confirmar"] == f"+56 9 **** {OTRO[-4:]}"
    # Los avisos de Abastín no van a un número pendiente.
    assert (
        cuentas.valor(
            "SELECT count(*) FROM abasto.canal_persona WHERE usuario_id = %(u)s AND verificado_en IS NOT NULL", u=admin.usuario_id
        )
        == 0
    )


@pytest.mark.bd
def test_no_fui_yo_descarta_y_avisa(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    empresa, admin, cab = _empresa(cuentas, "Rechaza Wsp", "rechaza.wsp@abasto.test")
    texto = _texto_del_enlace(cuentas, cab)
    assert _webhook(cuentas, OTRO, texto)["aplicados"] == 1
    correos_antes = len(cuentas.correos())
    r = cuentas.cliente.post(RESPONDER, json={"es_mio": False}, headers=cab)
    assert r.status_code == 200, r.text
    assert r.json()["whatsapp_por_confirmar"] is None and r.json()["canales"] == []
    assert _whatsapp_de(cuentas, admin.usuario_id) == []
    # El código ya circuló: no sirve ni para el número correcto; la persona pide uno nuevo.
    assert _webhook(cuentas, DIGITOS, texto)["aplicados"] == 0
    assert cuentas.cliente.post(RESPONDER, json={"es_mio": True}, headers=cab).status_code == 404
    rechazos = [f for f in cuentas.auditoria(empresa) if f.accion == "canal_persona.rechazado"]
    assert [(f.actor_usuario_id, _sin_id(f.antes)) for f in rechazos] == [
        (admin.usuario_id, {"canal": "whatsapp", "via": "enlace", "destino": f"+56 9 **** {OTRO[-4:]}"})
    ]
    (correo,) = cuentas.correos()[correos_antes:]
    assert (correo["destinatario"], correo["tipo"]) == ("rechaza.wsp@abasto.test", "canal_rechazado")
    assert correo["asunto"].startswith("Rechazaste un WhatsApp")
    assert OTRO not in json.dumps(correo)
    # Con un enlace nuevo, su número sí se conecta.
    assert _conectar(cuentas, cab, DIGITOS).status_code == 200
    assert _whatsapp_de(cuentas, admin.usuario_id) == [(empresa, f"+{DIGITOS}")]


@pytest.mark.bd
def test_solo_la_sesion_que_pidio_el_enlace_confirma(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    """Otra persona de la empresa no ve ni confirma el pendiente (RLS); otra sesión de la misma persona tampoco."""
    empresa, admin, cab = _empresa(cuentas, "Sesion Wsp", "sesion.wsp@abasto.test")
    socia = cuentas.persona("socia.sesion@abasto.test", "Socia Sesión")
    cuentas.miembro(empresa, socia, "administrador")
    cab_socia = cuentas.cabeceras(socia, empresa)
    assert _webhook(cuentas, DIGITOS, _texto_del_enlace(cuentas, cab))["aplicados"] == 1
    assert cuentas.cliente.get(CANALES, headers=cab_socia).json()["whatsapp_por_confirmar"] is None
    for es_mio in (True, False):
        assert cuentas.cliente.post(RESPONDER, json={"es_mio": es_mio}, headers=cab_socia).status_code == 404
    otra_sesion = cuentas.cabeceras(admin, empresa)
    assert otra_sesion != cab
    assert cuentas.cliente.get(CANALES, headers=otra_sesion).json()["whatsapp_por_confirmar"] is None
    assert cuentas.cliente.post(RESPONDER, json={"es_mio": True}, headers=otra_sesion).status_code == 404
    assert _whatsapp_de(cuentas, admin.usuario_id) == [] and _whatsapp_de(cuentas, socia.usuario_id) == []
    # La sesión que lo pidió sí.
    assert cuentas.cliente.post(RESPONDER, json={"es_mio": True}, headers=cab).status_code == 200
    assert _whatsapp_de(cuentas, admin.usuario_id) == [(empresa, f"+{DIGITOS}")]


@pytest.mark.bd
def test_el_si_revisa_que_el_numero_siga_libre(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    """Dos personas con el mismo número pendiente: la primera que dice Sí se lo queda; la segunda recibe 409."""
    empresa_a, admin_a, cab_a = _empresa(cuentas, "Libre Uno", "libre.uno@abasto.test")
    _, admin_b, cab_b = _empresa(cuentas, "Libre Dos", "libre.dos@abasto.test")
    assert _webhook(cuentas, DIGITOS, _texto_del_enlace(cuentas, cab_a))["aplicados"] == 1
    assert _webhook(cuentas, DIGITOS, _texto_del_enlace(cuentas, cab_b))["aplicados"] == 1
    assert cuentas.cliente.post(RESPONDER, json={"es_mio": True}, headers=cab_a).status_code == 200
    r = cuentas.cliente.post(RESPONDER, json={"es_mio": True}, headers=cab_b)
    assert r.status_code == 409 and r.json()["error"]["codigo"] == "CONFLICTO_UNICIDAD"
    assert _whatsapp_de(cuentas, admin_a.usuario_id) == [(empresa_a, f"+{DIGITOS}")]
    assert _whatsapp_de(cuentas, admin_b.usuario_id) == []
