"""B10: WhatsApp y Teams por persona, respuesta por el webhook entrante, 2FA en la API y restablecimiento asistido.

Los servicios externos están simulados: WhatsApp escribe en la carpeta simulada, los webhooks se firman aquí con un secreto de
prueba y el JWT de Bot Framework con una clave RSA generada en la prueba. No se contacta a Meta ni a Microsoft.
"""

import hashlib
import hmac
import json
import re
import time
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import jwt
import psycopg
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from cuentas.test_aprobacion_canal import _config, _empresa
from cuentas.test_ciclo_orden import _empresa as _empresa_gratis
from cuentas.test_comprador_digital import _bandeja, _por_proveedor, _revisar, encolador  # noqa: F401
from utiles_correo import EncoladorFalso

from abasto_api.canales.mensajeria import WhatsAppSimulado
from abasto_api.canales.teams import EMISOR_BOT_FRAMEWORK

CANALES = "/api/v1/abastin/mis_canales"
RUTA_WA = "/api/v1/canales/whatsapp/webhook"
RUTA_TEAMS = "/api/v1/canales/teams/mensajes"
SECRETO = "secreto-de-prueba-del-webhook"
NUMERO = "+56 9 8765 4321"
DIGITOS = "56987654321"


@pytest.fixture
def whatsapp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> WhatsAppSimulado:
    carpeta = tmp_path / "whatsapp"
    monkeypatch.setenv("ABASTO_WHATSAPP_DIR", str(carpeta))
    monkeypatch.setenv("WHATSAPP_SECRETO_APP", SECRETO)
    return WhatsAppSimulado(carpeta)


def _codigo_recibido(whatsapp: WhatsAppSimulado, empresa: UUID, usuario: UUID) -> str:
    (ultimo, *_) = [m for m in whatsapp.leer(empresa, usuario) if "Tu código de Abasto" in m["texto"]]
    encontrado = re.search(r"\b(\d{6})\b", ultimo["texto"])
    assert encontrado is not None
    return encontrado.group(1)


def _verificar_whatsapp(cuentas: Any, whatsapp: WhatsAppSimulado, empresa: UUID, persona: Any, cab: dict[str, str]) -> None:
    r = cuentas.cliente.post(f"{CANALES}/whatsapp", json={"numero": NUMERO}, headers=cab)
    assert r.status_code == 200, r.text
    codigo = _codigo_recibido(whatsapp, empresa, persona.usuario_id)
    correos_antes = len(cuentas.correos())
    r = cuentas.cliente.post(f"{CANALES}/whatsapp/confirmar", json={"codigo": codigo}, headers=cab)
    assert r.status_code == 200, r.text
    # El vínculo real dispara `canal_vinculado` con la plantilla base y el número enmascarado (nunca completo).
    (aviso,) = [c for c in cuentas.correos()[correos_antes:] if c["tipo"] == "canal_vinculado"]
    assert aviso["asunto"] == "Se vinculó tu WhatsApp a Abasto" and NUMERO[-8:] not in json.dumps(aviso)


def _admin(cuentas: Any, empresa: UUID) -> Any:
    fila = cuentas.fila(
        "SELECT u.id, u.auth_user_id, u.correo FROM abasto.membresia m JOIN abasto.usuario u ON u.id = m.usuario_id "
        "WHERE m.empresa_id = %(e)s AND m.rol = 'administrador'",
        e=empresa,
    )
    from cuentas.conftest import Persona  # noqa: PLC0415

    return Persona(fila[0], fila[1], fila[2], "Admin", False)


def _webhook(cuentas: Any, mensajes: list[dict[str, Any]]) -> Any:
    cuerpo = json.dumps({"entry": [{"changes": [{"value": {"messages": mensajes}}]}]}).encode()
    firma = "sha256=" + hmac.new(SECRETO.encode(), cuerpo, hashlib.sha256).hexdigest()
    return cuentas.cliente.post(
        RUTA_WA, content=cuerpo, headers={"Content-Type": "application/json", "X-Hub-Signature-256": firma}
    )


def _boton(referencia: str, palabra: str = "dale", numero: str = DIGITOS, wamid: str | None = None) -> dict[str, Any]:
    return {
        "from": numero,
        "id": wamid or f"wamid.{uuid4().hex}",
        "type": "button",
        "button": {"text": palabra.capitalize(), "payload": f"{palabra}:{referencia}"},
    }


def _texto(texto: str, numero: str = DIGITOS) -> dict[str, Any]:
    return {"from": numero, "id": f"wamid.{uuid4().hex}", "type": "text", "text": {"body": texto}}


# ------------------------------------------------------------------------------------------ canal verificado por persona


@pytest.mark.bd
def test_whatsapp_de_la_persona_se_verifica_con_el_codigo_del_canal(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    empresa, cab = _empresa(cuentas, "Canal Persona", "canalpersona@abasto.test")
    admin = _admin(cuentas, empresa)
    # Sin una reautenticación reciente no se cambia el canal (acción delicada).
    sin_reauth = cuentas.cabeceras(admin, empresa, reautenticado_hace=None)
    r = cuentas.cliente.post(f"{CANALES}/whatsapp", json={"numero": NUMERO}, headers=sin_reauth)
    assert r.status_code == 403 and r.json()["error"]["codigo"] == "REAUTENTICACION_REQUERIDA"
    assert cuentas.cliente.post(f"{CANALES}/whatsapp", json={"numero": "12"}, headers=cab).status_code == 422

    r = cuentas.cliente.post(f"{CANALES}/whatsapp", json={"numero": NUMERO}, headers=cab)
    assert r.status_code == 200, r.text
    (estado,) = r.json()["canales"]
    assert (estado["canal"], estado["verificado"], estado["pendiente"]) == ("whatsapp", False, True)
    assert "8765" not in str(estado["destino"])  # enmascarado: la app no vuelve a mostrar el número entero
    codigo = _codigo_recibido(whatsapp, empresa, admin.usuario_id)
    assert cuentas.valor("SELECT codigo_hash FROM abasto.canal_persona WHERE usuario_id = %(u)s", u=admin.usuario_id) != codigo
    malo = "000000" if codigo != "000000" else "111111"
    r = cuentas.cliente.post(f"{CANALES}/whatsapp/confirmar", json={"codigo": malo}, headers=cab)
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "CODIGO_2FA_INVALIDO"
    assert cuentas.valor("SELECT intentos FROM abasto.canal_persona WHERE usuario_id = %(u)s", u=admin.usuario_id) == 1
    r = cuentas.cliente.post(f"{CANALES}/whatsapp/confirmar", json={"codigo": codigo}, headers=cab)
    assert r.status_code == 200 and r.json()["canales"][0]["verificado"] is True
    assert cuentas.valor(
        "SELECT destino FROM abasto.canal_persona WHERE usuario_id = %(u)s AND verificado_en IS NOT NULL", u=admin.usuario_id
    ) == NUMERO.replace(" ", "")
    assert any(f.accion == "canal_persona.verificado" for f in cuentas.auditoria(empresa))
    # El código no sirve dos veces.
    assert cuentas.cliente.post(f"{CANALES}/whatsapp/confirmar", json={"codigo": codigo}, headers=cab).status_code == 422

    # Otra persona de la empresa no ve ni cambia el número del dueño: solo el suyo.
    comprador = cuentas.persona("carla.canalpersona@abasto.test", "Carla Compras")
    cuentas.miembro(empresa, comprador, "comprador")
    cab_c = cuentas.cabeceras(comprador, empresa)
    assert cuentas.cliente.get(CANALES, headers=cab_c).json()["canales"] == []
    assert cuentas.cliente.post(f"{CANALES}/quitar", json={"canal": "whatsapp"}, headers=cab_c).status_code == 200
    assert cuentas.valor("SELECT count(*) FROM abasto.canal_persona WHERE usuario_id = %(u)s", u=admin.usuario_id) == 1
    # Quitarlo lo deja sin avisos.
    assert cuentas.cliente.post(f"{CANALES}/quitar", json={"canal": "whatsapp"}, headers=cab).json()["canales"] == []


@pytest.mark.bd
def test_los_codigos_de_canal_tienen_tope_por_hora(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    empresa, cab = _empresa(cuentas, "Canal Tope", "canaltope@abasto.test")
    estados = [cuentas.cliente.post(f"{CANALES}/whatsapp", json={"numero": NUMERO}, headers=cab).status_code for _ in range(6)]
    assert estados == [200] * 5 + [429]
    assert len(whatsapp.leer(empresa)) == 5


# ------------------------------------------------------------------------------------- aviso real y respuesta del webhook


@pytest.mark.bd
def test_el_aviso_sale_al_numero_verificado_y_el_boton_dale_aprueba_una_sola_vez(
    cuentas: Any,
    encolador: EncoladorFalso,  # noqa: F811
    whatsapp: WhatsAppSimulado,
) -> None:
    from cuentas.test_aprobacion_canal import _con_correo_pv1  # noqa: PLC0415

    empresa, cab = _empresa(cuentas, "Canal Webhook", "canalwebhook@abasto.test")
    admin = _admin(cuentas, empresa)
    _con_correo_pv1(cuentas, cab)
    _verificar_whatsapp(cuentas, whatsapp, empresa, admin, cab)
    assert _config(cuentas, cab, canal="whatsapp").status_code == 200
    _revisar(cuentas, cab)
    avisos = [m for m in whatsapp.leer(empresa) if "Si respondes «dale»" in m["texto"]]
    assert len(avisos) == 2
    # Los avisos llevan el destino real de la persona y una referencia de un solo uso para los botones.
    assert {m["destino"] for m in avisos} == {NUMERO.replace(" ", "")} and all(m["referencia"] for m in avisos)
    assert cuentas.valor("SELECT count(*) FROM abasto.aviso_canal WHERE empresa_id = %(e)s", e=empresa) == 2
    uno = _por_proveedor(_bandeja(cuentas, cab))["Proveedor Uno"]
    (aviso_uno,) = [m for m in avisos if m["orden_id"] == uno["id"]]
    (aviso_otro,) = [m for m in avisos if m["orden_id"] != uno["id"]]

    # Un «dale» escrito a mano sin el número de la OC no aprueba nada.
    assert _webhook(cuentas, [_texto("Dale")]).json() == {"recibidos": 1, "aplicados": 0}
    # Un número que no es el verificado no aprueba aunque traiga la referencia.
    assert _webhook(cuentas, [_boton(aviso_uno["referencia"], numero="56911112222")]).json()["aplicados"] == 0
    assert encolador.llamadas == []

    mensaje = _boton(aviso_uno["referencia"], wamid="wamid.unico")
    assert _webhook(cuentas, [mensaje]).json() == {"recibidos": 1, "aplicados": 1}
    assert cuentas.valor("SELECT estado FROM abasto.orden_compra WHERE id = %(o)s", o=uno["id"]) == "aprobada"
    assert [(x["tipo"], x["referencia_id"]) for x in encolador.llamadas] == [("oc_proveedor", UUID(uno["id"]))]
    assert (
        cuentas.valor(
            "SELECT mensaje_externo FROM abasto.aviso_canal WHERE orden_compra_id = %(o)s AND respondido_en IS NOT NULL",
            o=uno["id"],
        )
        == "wamid.unico"
    )
    # Meta reintenta o alguien reenvía el mismo mensaje: no aprueba dos veces ni encola otro correo.
    assert _webhook(cuentas, [mensaje, mensaje]).json() == {"recibidos": 2, "aplicados": 0}
    assert len(encolador.llamadas) == 1

    # Queda un solo aviso pendiente: «ok», «sí», «dale» o «no» sueltos (la respuesta casual a otro mensaje) no hacen nada
    # (revisión de seguridad A3); tampoco el número de otra OC.
    otro_estado = cuentas.valor("SELECT estado FROM abasto.orden_compra WHERE id = %(o)s", o=aviso_otro["orden_id"])
    for casual in ("ok", "Sí", "si", "dale", "no", "dale!"):
        assert _webhook(cuentas, [_texto(casual)]).json()["aplicados"] == 0, casual
    numero_otro = cuentas.valor("SELECT numero FROM abasto.orden_compra WHERE id = %(o)s", o=aviso_otro["orden_id"])
    assert _webhook(cuentas, [_texto(f"no {numero_otro + 1000}")]).json()["aplicados"] == 0
    assert cuentas.valor("SELECT estado FROM abasto.orden_compra WHERE id = %(o)s", o=aviso_otro["orden_id"]) == otro_estado
    # Escrito con el número de la OC, sí: «no N° 12» es «Ahora no» (no la anula; 05 RF-ABA-146).
    assert _webhook(cuentas, [_texto(f"No N° {numero_otro}")]).json()["aplicados"] == 1
    assert cuentas.valor("SELECT estado FROM abasto.orden_compra WHERE id = %(o)s", o=aviso_otro["orden_id"]) == "borrador"
    assert (
        cuentas.valor("SELECT respuesta FROM abasto.pregunta_compra WHERE orden_compra_id = %(o)s", o=aviso_otro["orden_id"])
        == "ahora_no"
    )
    assert len(encolador.llamadas) == 1
    assert sum(1 for f in cuentas.auditoria(empresa) if f.accion == "abastin.aprobacion_por_canal") == 2


@pytest.mark.bd
def test_el_webhook_respeta_el_monto_maximo_los_aprobadores_y_el_canal(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    empresa, cab = _empresa(cuentas, "Canal Reglas", "canalreglas@abasto.test")
    admin = _admin(cuentas, empresa)
    _verificar_whatsapp(cuentas, whatsapp, empresa, admin, cab)
    assert _config(cuentas, cab, canal="whatsapp").status_code == 200
    _revisar(cuentas, cab)
    primero, segundo = [m for m in whatsapp.leer(empresa) if "Si respondes «dale»" in m["texto"]][:2]

    # Monto máximo: el dueño lo bajó después del aviso; el «dale» del webhook no aprueba lo que lo supera.
    cuentas.ejecutar("UPDATE abasto.empresa SET abastin_monto_maximo_clp = 1 WHERE id = %(e)s", e=empresa)
    assert _webhook(cuentas, [_boton(primero["referencia"])]).json()["aplicados"] == 0
    assert cuentas.valor("SELECT estado FROM abasto.orden_compra WHERE id = %(o)s", o=primero["orden_id"]) != "aprobada"
    cuentas.ejecutar("UPDATE abasto.empresa SET abastin_monto_maximo_clp = NULL WHERE id = %(e)s", e=empresa)

    # Canal: si el dueño volvió a «app», el webhook no aprueba aunque el aviso siga pendiente.
    cuentas.ejecutar("UPDATE abasto.empresa SET abastin_canal_aprobacion = 'app' WHERE id = %(e)s", e=empresa)
    assert _webhook(cuentas, [_boton(segundo["referencia"])]).json()["aplicados"] == 0
    cuentas.ejecutar("UPDATE abasto.empresa SET abastin_canal_aprobacion = 'whatsapp' WHERE id = %(e)s", e=empresa)
    # De vuelta en WhatsApp, el mismo aviso sí se aprueba.
    assert _webhook(cuentas, [_boton(segundo["referencia"])]).json()["aplicados"] == 1
    assert cuentas.valor("SELECT estado FROM abasto.orden_compra WHERE id = %(o)s", o=segundo["orden_id"]) == "aprobada"

    # Aprobadores: si el dueño deja a otra persona como aprobadora, el «dale» del encargado ya no aprueba: solo pide el
    # visto bueno (la orden pasa a esperar aprobación y nada sale al proveedor).
    otro = cuentas.persona("otro.canalreglas@abasto.test", "Otro Dueño")
    cuentas.miembro(empresa, otro, "administrador")
    cuentas.ejecutar(
        "UPDATE abasto.empresa SET abastin_aprobadores = ARRAY[%(u)s]::uuid[] WHERE id = %(e)s", u=otro.usuario_id, e=empresa
    )
    assert _webhook(cuentas, [_boton(primero["referencia"])]).json()["aplicados"] == 1
    assert cuentas.valor("SELECT estado FROM abasto.orden_compra WHERE id = %(o)s", o=primero["orden_id"]) == "por_aprobar"


@pytest.mark.bd
def test_el_webhook_no_cruza_empresas(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    """El mismo número verificado en dos empresas: la referencia del botón decide la empresa, y nunca aprueba en la otra."""
    a, cab_a = _empresa(cuentas, "Canal Cruce A", "cruce.a@abasto.test")
    b, cab_b = _empresa(cuentas, "Canal Cruce B", "cruce.b@abasto.test")
    for empresa, cab in ((a, cab_a), (b, cab_b)):
        _verificar_whatsapp(cuentas, whatsapp, empresa, _admin(cuentas, empresa), cab)
        assert _config(cuentas, cab, canal="whatsapp").status_code == 200
        _revisar(cuentas, cab)
    (de_a, *_) = [m for m in whatsapp.leer(a) if "Si respondes «dale»" in m["texto"]]
    assert _webhook(cuentas, [_boton(de_a["referencia"])]).json()["aplicados"] == 1
    assert cuentas.valor("SELECT empresa_id FROM abasto.orden_compra WHERE id = %(o)s", o=de_a["orden_id"]) == a
    assert cuentas.valor("SELECT count(*) FROM abasto.orden_compra WHERE empresa_id = %(e)s AND estado = 'aprobada'", e=b) == 0


# ---------------------------------------------------------------------------------------------------------------- Teams


def _actividad_teams(cuentas: Any, clave: Any, cuerpo: dict[str, Any]) -> Any:
    ahora = int(time.time())
    reclamos = {"iss": EMISOR_BOT_FRAMEWORK, "aud": "app-de-prueba", "exp": ahora + 600, "serviceurl": cuerpo["serviceUrl"]}
    token = jwt.encode(reclamos, clave, algorithm="RS256")
    return cuentas.cliente.post(RUTA_TEAMS, json=cuerpo, headers={"Authorization": f"Bearer {token}"})


SERVICE_URL = "https://smba.trafficmanager.net/amer/"


def _base_teams(conversacion: str = "a:conv-dueno", aad: str = "aad-dueno", tenant: str = "tenant-uno") -> dict[str, Any]:
    """Una actividad de la conversación personal de Teams, como la manda Bot Framework."""
    return {
        "type": "message",
        "channelId": "msteams",
        "serviceUrl": SERVICE_URL,
        "conversation": {"id": conversacion, "conversationType": "personal", "tenantId": tenant},
        "from": {"id": f"29:{aad}", "aadObjectId": aad},
        "channelData": {"tenant": {"id": tenant}},
    }


@pytest.fixture
def bot_teams(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setenv("TEAMS_APP_ID", "app-de-prueba")
    clave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    cuentas.cliente.app.state.resolver_clave_teams = lambda _token: clave.public_key()
    return clave


@pytest.mark.bd
def test_teams_vincula_la_conversacion_con_el_codigo_y_responde_con_el_boton(
    cuentas: Any, whatsapp: WhatsAppSimulado, bot_teams: Any
) -> None:
    clave = bot_teams
    empresa, cab = _empresa(cuentas, "Canal Teams", "canalteams@abasto.test")
    codigo = cuentas.cliente.post(f"{CANALES}/teams", headers=cab).json()["codigo"]
    # 12 caracteres al azar (revisión A1): un código de 6 dígitos se adivinaba entre todas las empresas.
    assert re.fullmatch(r"[A-HJKMNP-Z2-9]{4}-[A-HJKMNP-Z2-9]{4}-[A-HJKMNP-Z2-9]{4}", codigo), codigo
    base = _base_teams()
    # Un código equivocado (o uno de 6 dígitos) no vincula nada.
    for malo in ("000000", "BBBB-BBBB-BBBB" if codigo == "AAAA-AAAA-AAAA" else "AAAA-AAAA-AAAA"):
        r = _actividad_teams(cuentas, clave, base | {"id": "a0", "text": malo})
        assert r.status_code == 200 and r.json()["aplicados"] == 0
    # En un chat grupal o un canal no se vincula (cualquier miembro respondería por el dueño); tampoco desde Web Chat ni sin
    # la persona de Entra ID.
    grupo = base | {"conversation": base["conversation"] | {"conversationType": "groupChat", "isGroup": True}}
    assert _actividad_teams(cuentas, clave, grupo | {"id": "g1", "text": codigo}).json()["recibidos"] == 0
    assert _actividad_teams(cuentas, clave, base | {"id": "w1", "channelId": "webchat", "text": codigo}).json()["recibidos"] == 0
    sin_persona = {k: v for k, v in base.items() if k != "from"}
    assert _actividad_teams(cuentas, clave, sin_persona | {"id": "s1", "text": codigo}).json()["recibidos"] == 0
    # Una serviceUrl que no es de Bot Framework no pasa (ahí iría el token del bot), ni un JWT sin el reclamo `serviceurl`.
    ajena = base | {"serviceUrl": "https://atacante.example/amer/"}
    assert _actividad_teams(cuentas, clave, ajena | {"id": "x1", "text": codigo}).status_code == 401
    sin_reclamo = jwt.encode(
        {"iss": EMISOR_BOT_FRAMEWORK, "aud": "app-de-prueba", "exp": int(time.time()) + 600}, clave, algorithm="RS256"
    )
    r = cuentas.cliente.post(
        RUTA_TEAMS, json=base | {"id": "x2", "text": codigo}, headers={"Authorization": f"Bearer {sin_reclamo}"}
    )
    assert r.status_code == 401

    correos_antes = len(cuentas.correos())
    r = _actividad_teams(cuentas, clave, base | {"id": "a1", "text": f" {codigo.lower().replace('-', ' ')} "})
    assert r.json() == {"recibidos": 1, "aplicados": 1}
    (estado,) = cuentas.cliente.get(CANALES, headers=cab).json()["canales"]
    assert (estado["canal"], estado["verificado"]) == ("teams", True)
    # La persona recibe un correo: si no fue ella, lo ve y quita Teams.
    assert [c["asunto"] for c in cuentas.correos()[correos_antes:]] == ["Se vinculó tu Microsoft Teams a Abasto"]
    # El código no sirve dos veces.
    assert _actividad_teams(cuentas, clave, base | {"id": "a1b", "text": codigo}).json()["aplicados"] == 0

    assert _config(cuentas, cab, canal="teams").status_code == 200
    _revisar(cuentas, cab)
    avisos = [m for m in whatsapp.leer(empresa) if m.get("canal") == "teams" and "Si respondes «dale»" in m["texto"]]
    destino = "https://smba.trafficmanager.net/amer|a:conv-dueno|aad-dueno|tenant-uno"
    assert avisos and all(m["destino"] == destino for m in avisos)
    valor = {"abasto_ref": avisos[0]["referencia"], "respuesta": "dale"}
    # Otra persona u otro inquilino en esa conversación no aprueba: el remitente es parte del canal verificado.
    for intruso in (_base_teams(aad="aad-intruso"), _base_teams(tenant="tenant-dos")):
        assert _actividad_teams(cuentas, clave, intruso | {"id": "i1", "text": "dale", "value": valor}).json()["aplicados"] == 0
    r = _actividad_teams(cuentas, clave, base | {"id": "a2", "text": "dale", "value": valor})
    assert r.json()["aplicados"] == 1
    assert cuentas.valor("SELECT estado FROM abasto.orden_compra WHERE id = %(o)s", o=avisos[0]["orden_id"]) == "aprobada"
    # Otra conversación con la misma referencia no aprueba (la conversación es la verificada).
    r = _actividad_teams(cuentas, clave, _base_teams(conversacion="a:otra") | {"id": "a3", "value": valor})
    assert r.json()["aplicados"] == 0


@pytest.mark.bd
def test_teams_tope_de_intentos_de_vinculo_por_persona_de_teams(cuentas: Any, bot_teams: Any) -> None:
    """Probar códigos se corta por persona de Teams (`tasa_vinculos_teams_por_hora` = 10), no por la IP de Microsoft."""
    clave = bot_teams
    _, cab = _empresa(cuentas, "Canal Teams Tope", "canalteamstope@abasto.test")
    codigo = cuentas.cliente.post(f"{CANALES}/teams", headers=cab).json()["codigo"]
    otro = "ZZZZ-ZZZZ-ZZZZ" if codigo != "ZZZZ-ZZZZ-ZZZZ" else "YYYY-YYYY-YYYY"
    atacante = _base_teams(conversacion="a:conv-atacante", aad="aad-atacante")
    for i in range(10):
        assert _actividad_teams(cuentas, clave, atacante | {"id": f"t{i}", "text": otro}).json()["aplicados"] == 0
    # Agotado su cupo, ni el código correcto le sirve; la dueña, con su propia cuenta de Teams, sí vincula.
    assert _actividad_teams(cuentas, clave, atacante | {"id": "t10", "text": codigo}).json()["aplicados"] == 0
    assert _actividad_teams(cuentas, clave, _base_teams() | {"id": "t11", "text": codigo}).json()["aplicados"] == 1


@pytest.mark.bd
def test_dos_codigos_de_teams_vigentes_no_pueden_ser_iguales(cuentas: Any) -> None:
    a, _ = _empresa(cuentas, "Teams Unico A", "teamsunico.a@abasto.test")
    b, _ = _empresa(cuentas, "Teams Unico B", "teamsunico.b@abasto.test")
    insertar = (
        "INSERT INTO abasto.canal_persona (empresa_id, usuario_id, canal, codigo_hash, codigo_vence_en, intentos) "
        "VALUES (%(e)s, %(u)s, 'teams', 'mismo-hash', now() + interval '10 minutes', 0)"
    )
    cuentas.ejecutar(insertar, e=a, u=_admin(cuentas, a).usuario_id)
    with pytest.raises(psycopg.errors.UniqueViolation):
        cuentas.ejecutar(insertar, e=b, u=_admin(cuentas, b).usuario_id)


# ------------------------------------------------------------------------------------------------------- 2FA en la API


def _obligar_2fa(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """`ABASTO_2FA_OBLIGATORIA=si` desde aquí (la empresa de prueba se arma antes, sin la 2FA)."""
    estado = cuentas.cliente.app.state
    monkeypatch.setattr(estado, "config", estado.config.model_copy(update={"segunda_clave_obligatoria": True}))


@pytest.mark.bd
def test_la_api_exige_el_segundo_factor_a_administradores_y_al_panel(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    empresa, _ = _empresa(cuentas, "Dos Claves API", "dosclaves.api@abasto.test")
    _obligar_2fa(cuentas, monkeypatch)
    admin = _admin(cuentas, empresa)
    sin_mfa = cuentas.cabeceras(admin, empresa)
    r = cuentas.cliente.get("/api/v1/abastin/aprobacion", headers=sin_mfa)
    assert r.status_code == 403 and r.json()["error"]["codigo"] == "SEGUNDO_FACTOR_REQUERIDO"
    # `GET /sesion` responde igual, para que la web lleve a la pantalla de la segunda clave.
    assert cuentas.cliente.get("/api/v1/sesion", headers=sin_mfa).status_code == 200
    con_mfa = cuentas.cabeceras(admin, empresa, segundo_factor_hace=timedelta(minutes=1))
    assert cuentas.cliente.get("/api/v1/abastin/aprobacion", headers=con_mfa).status_code == 200
    # Un token con `mfa` cuya sesión no verificó el código en la base no pasa.
    sid = cuentas.valor(
        'SELECT id FROM better_auth.session WHERE "userId" = %(a)s AND segundo_factor_verificado_en IS NOT NULL',
        a=admin.auth_user_id,
    )
    cuentas.ejecutar("UPDATE better_auth.session SET segundo_factor_verificado_en = NULL WHERE id = %(s)s", s=sid)
    assert cuentas.cliente.get("/api/v1/abastin/aprobacion", headers=con_mfa).status_code == 403
    # Un Comprador no necesita la segunda clave.
    comprador = cuentas.persona("carla.dosclaves@abasto.test", "Carla Compras")
    cuentas.miembro(empresa, comprador, "comprador")
    assert cuentas.cliente.get("/api/v1/abastin/aprobacion", headers=cuentas.cabeceras(comprador, empresa)).status_code == 200
    # El panel de plataforma también la exige.
    fundador = cuentas.persona("fundador.dosclaves@abasto.test", "Fundador", super_admin=True)
    r = cuentas.cliente.get("/api/v1/plataforma/precios", headers=cuentas.cabeceras(fundador))
    assert r.status_code == 403 and r.json()["error"]["codigo"] == "SEGUNDO_FACTOR_REQUERIDO"
    r = cuentas.cliente.get(
        "/api/v1/plataforma/precios", headers=cuentas.cabeceras(fundador, segundo_factor_hace=timedelta(minutes=1))
    )
    assert r.status_code == 200, r.text


@pytest.mark.bd
def test_acciones_delicadas_piden_el_codigo_reciente(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    empresa, _ = _empresa(cuentas, "Dos Claves Reauth", "dosclaves.reauth@abasto.test")
    _obligar_2fa(cuentas, monkeypatch)
    admin = _admin(cuentas, empresa)
    viejo = cuentas.cabeceras(admin, empresa, segundo_factor_hace=timedelta(minutes=30))
    # Leer no pide el código; cambiar el canal o el monto máximo, sí (la contraseña no basta para quien tiene la 2FA).
    assert cuentas.cliente.get("/api/v1/abastin/aprobacion", headers=viejo).status_code == 200
    r = _config(cuentas, viejo, canal="whatsapp")
    assert r.status_code == 403 and r.json()["error"]["detalle"] == {"metodo": "codigo"}
    assert _config(cuentas, viejo, dias=[1, 2], hora=9).status_code == 200  # solo días y hora: no pide nada
    # Quiénes aprueban, sí (revisión A5): sumar a otra persona, sacar al dueño o volver a «todos».
    otro = cuentas.persona("otra.dosclaves@abasto.test", "Otra Dueña")
    cuentas.miembro(empresa, otro, "administrador")
    for aprobadores in ([str(otro.usuario_id)], [str(admin.usuario_id)]):
        r = _config(cuentas, viejo, aprobadores=aprobadores)
        assert r.status_code == 403 and r.json()["error"]["detalle"] == {"metodo": "codigo"}, aprobadores
    reciente = cuentas.cabeceras(admin, empresa, segundo_factor_hace=timedelta(minutes=1))
    assert _config(cuentas, reciente, aprobadores=[str(admin.usuario_id)]).status_code == 200
    r = _config(cuentas, viejo, aprobadores=None)  # de vuelta a «todos»
    assert r.status_code == 403 and r.json()["error"]["detalle"] == {"metodo": "codigo"}
    assert _config(cuentas, viejo, aprobadores=[str(admin.usuario_id)], dias=[3]).status_code == 200  # mismos aprobadores
    assert _config(cuentas, reciente, canal="whatsapp", monto_maximo_clp=90000).status_code == 200
    assert cuentas.cliente.post(f"{CANALES}/teams", headers=viejo).status_code == 403
    assert cuentas.cliente.post(f"{CANALES}/teams", headers=reciente).status_code == 200


@pytest.mark.bd
def test_rutas_de_usuario_piden_el_segundo_factor_a_quien_administra(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """Revisión A6: un Administrador con una sesión sin la segunda clave (p. ej., entró con Google) no cambia su perfil, su
    empresa activa ni elimina su cuenta; un Comprador sí cambia su perfil; aceptar los términos no la pide."""
    empresa, _ = _empresa(cuentas, "Dos Claves Usuario", "dosclaves.usuario@abasto.test")
    _obligar_2fa(cuentas, monkeypatch)
    admin = _admin(cuentas, empresa)
    perfil = {"nombre": "Dueña Prueba"}
    for metodo, ruta, cuerpo in (
        ("PATCH", "/api/v1/usuarios/yo", perfil),
        ("POST", "/api/v1/sesion/empresa_activa", None),
        ("POST", "/api/v1/usuarios/yo/eliminar", None),
    ):
        cab = {**cuentas.cabeceras(admin, empresa), "If-Match": '"1"'}
        r = cuentas.cliente.request(metodo, ruta, json=cuerpo, headers=cab)
        assert (r.status_code, r.json()["error"]["codigo"]) == (403, "SEGUNDO_FACTOR_REQUERIDO"), ruta
    # Anotar el navegador sí pasa sin el código: el aviso de dispositivo nuevo es justo para esa sesión (unión con proto/correos).
    r = cuentas.cliente.post(
        "/api/v1/sesion/dispositivo",
        json={"agente": "Mozilla/5.0 (Windows NT 10.0) Chrome/130.0", "ip": "198.51.100.7"},
        headers=cuentas.cabeceras(admin, empresa),
    )
    assert r.status_code == 204, r.text
    con_mfa = {**cuentas.cabeceras(admin, empresa, segundo_factor_hace=timedelta(minutes=1)), "If-Match": '"1"'}
    assert cuentas.cliente.patch("/api/v1/usuarios/yo", json=perfil, headers=con_mfa).status_code == 200
    # Eliminar la cuenta pide el código reciente (no basta la contraseña) a quien debe tener la segunda clave.
    viejo = cuentas.cabeceras(admin, empresa, segundo_factor_hace=timedelta(minutes=30))
    r = cuentas.cliente.post("/api/v1/usuarios/yo/eliminar", headers=viejo)
    assert r.status_code == 403 and r.json()["error"]["detalle"] == {"metodo": "codigo"}
    comprador = cuentas.persona("carla.dosclavesusuario@abasto.test", "Carla Compras")
    cuentas.miembro(empresa, comprador, "comprador")
    cab_c = {**cuentas.cabeceras(comprador, empresa), "If-Match": '"1"'}
    assert cuentas.cliente.patch("/api/v1/usuarios/yo", json={"nombre": "Carla C."}, headers=cab_c).status_code == 200


@pytest.mark.bd
def test_el_fundador_restablece_la_segunda_clave_con_su_codigo_y_queda_auditado(cuentas: Any) -> None:
    empresa, _ = _empresa(cuentas, "Celular Perdido", "celular.perdido@abasto.test")
    admin = _admin(cuentas, empresa)
    cuentas.ejecutar(
        'INSERT INTO better_auth."twoFactor" (id, secret, "backupCodes", "userId", verified) '
        "VALUES (%(i)s, %(s)s, %(b)s, %(u)s, true)",
        i=uuid4().hex,
        s="secreto-cifrado-de-prueba",
        b="codigos-cifrados-de-prueba",
        u=admin.auth_user_id,
    )
    cuentas.ejecutar('UPDATE better_auth."user" SET "twoFactorEnabled" = true WHERE id = %(u)s', u=admin.auth_user_id)
    fundador = cuentas.persona("fundador.recupera@abasto.test", "Fundador", super_admin=True)
    cuerpo = {"correo": admin.correo, "motivo": "Videollamada con la dueña y su carnet a la vista"}
    ruta = "/api/v1/plataforma/segunda_clave/restablecer"
    # Sin el código reciente del fundador, no.
    sin_codigo = cuentas.cabeceras(fundador, reautenticado_hace=None)
    assert cuentas.cliente.post(ruta, json=cuerpo, headers=sin_codigo).status_code == 403
    # Un Administrador no puede.
    assert cuentas.cliente.post(ruta, json=cuerpo, headers=cuentas.cabeceras(admin, empresa)).status_code == 403
    con_codigo = cuentas.cabeceras(fundador, segundo_factor_hace=timedelta(minutes=1))
    r = cuentas.cliente.post(ruta, json=cuerpo, headers=con_codigo)
    assert r.status_code == 204, r.text
    assert cuentas.valor('SELECT count(*) FROM better_auth."twoFactor" WHERE "userId" = %(u)s', u=admin.auth_user_id) == 0
    assert cuentas.valor('SELECT "twoFactorEnabled" FROM better_auth."user" WHERE id = %(u)s', u=admin.auth_user_id) is False
    assert cuentas.valor('SELECT count(*) FROM better_auth.session WHERE "userId" = %(u)s', u=admin.auth_user_id) == 0
    assert cuentas.valor(
        "SELECT segundo_factor_restablecido_en IS NOT NULL FROM abasto.usuario WHERE id = %(u)s", u=admin.usuario_id
    )
    detalle = cuentas.valor(
        "SELECT detalle FROM abasto.auditoria WHERE accion = 'usuario.2fa_restablecida' AND entidad_id = %(u)s",
        u=admin.usuario_id,
    )
    assert detalle["motivo"].startswith("Videollamada") and "reautenticado_en" in detalle
    # Nunca sobre un super-admin desde el panel.
    otro = cuentas.persona("otro.fundador@abasto.test", "Otro Fundador", super_admin=True)
    r = cuentas.cliente.post(ruta, json=cuerpo | {"correo": otro.correo}, headers=con_codigo)
    assert r.status_code == 403
    # Con un cambio de correo reciente, tampoco (CA6).
    cuentas.ejecutar(
        "UPDATE abasto.usuario SET correo_cambiado_en = now() - interval '2 days' WHERE id = %(u)s", u=admin.usuario_id
    )
    r = cuentas.cliente.post(ruta, json=cuerpo, headers=con_codigo)
    assert r.status_code == 409 and r.json()["error"]["codigo"] == "OPERACION_DE_RECUPERACION_RECIENTE"


def _con_tasas(cliente: Any, monkeypatch: pytest.MonkeyPatch, **tasas: int) -> None:
    """Las claves de tasa de la semilla con estos límites encima, sin tocar la base."""
    from abasto_api.claves import ClavesSolicitud  # noqa: PLC0415

    base = ClavesSolicitud.por_defecto()
    claves = base.model_copy(update={"tasas": {**base.tasas, **tasas}})

    async def vigentes(_motor: object) -> ClavesSolicitud:
        return claves

    monkeypatch.setattr(cliente.app.state.claves_solicitud, "vigentes", vigentes)


@pytest.mark.bd
def test_los_codigos_de_whatsapp_tienen_tope_por_empresa_por_numero_y_de_la_plataforma(
    cuentas: Any, whatsapp: WhatsAppSimulado, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Revisión A8: cada código es una plantilla pagada a un número cualquiera; el tope por persona no basta."""
    a, cab_a = _empresa(cuentas, "Canal Tope A", "canaltope.a@abasto.test")
    b, cab_b = _empresa(cuentas, "Canal Tope B", "canaltope.b@abasto.test")
    _con_tasas(
        cuentas.cliente,
        monkeypatch,
        tasa_codigos_whatsapp_empresa_por_dia=3,
        tasa_codigos_whatsapp_destino_por_dia=2,
        tasa_codigos_whatsapp_plataforma_por_dia=4,
    )

    def pedir(cab: dict[str, str], numero: str) -> int:
        return int(cuentas.cliente.post(f"{CANALES}/whatsapp", json={"numero": numero}, headers=cab).status_code)

    # Al mismo número, a lo más 2 por día (aunque se escriba distinto).
    assert [pedir(cab_a, "+56 9 1111 0001"), pedir(cab_a, "+56911110001"), pedir(cab_a, "56 9 1111 0001")] == [200, 200, 429]
    # La empresa A ya gastó su cupo de 3, también para otro número.
    assert pedir(cab_a, "+56 9 1111 0002") == 429
    # Otra empresa sigue, hasta el tope de toda la plataforma (4).
    assert [pedir(cab_b, "+56 9 1111 0003"), pedir(cab_b, "+56 9 1111 0004"), pedir(cab_b, "+56 9 1111 0005")] == [
        200,
        200,
        429,
    ]
    assert len(whatsapp.leer(a)) + len(whatsapp.leer(b)) == 4


@pytest.mark.bd
def test_el_webhook_limita_por_remitente_despues_de_la_firma(
    cuentas: Any, whatsapp: WhatsAppSimulado, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Revisión A9: un número que manda de más se ignora (200, sin aplicar) sin cortar al resto."""
    empresa, cab = _empresa(cuentas, "Canal Remitente", "canalremitente@abasto.test")
    _verificar_whatsapp(cuentas, whatsapp, empresa, _admin(cuentas, empresa), cab)
    assert _config(cuentas, cab, canal="whatsapp").status_code == 200
    _revisar(cuentas, cab)
    (aviso, *_) = [m for m in whatsapp.leer(empresa) if "Si respondes «dale»" in m["texto"]]
    _con_tasas(cuentas.cliente, monkeypatch, tasa_webhooks_remitente_por_minuto=2)
    assert _webhook(cuentas, [_texto("hola"), _texto("hola de nuevo")]).json() == {"recibidos": 2, "aplicados": 0}
    assert _webhook(cuentas, [_boton(aviso["referencia"])]).json() == {"recibidos": 1, "aplicados": 0}  # sobre el tope
    assert cuentas.valor("SELECT estado FROM abasto.orden_compra WHERE id = %(o)s", o=aviso["orden_id"]) != "aprobada"
    # Otro número no se ve afectado (aquí no tiene aviso, pero se procesa).
    assert _webhook(cuentas, [_texto("dale 1", numero="56911112222")]).json() == {"recibidos": 1, "aplicados": 0}


@pytest.mark.bd
def test_quien_activo_la_segunda_clave_confirma_con_el_codigo(cuentas: Any) -> None:
    """Revisión A7: sin ser Administrador ni con la 2FA obligatoria, quien la encendió no confirma con la contraseña o Google."""
    empresa, _ = _empresa(cuentas, "Dos Claves Propia", "dosclaves.propia@abasto.test")
    comprador = cuentas.persona("carla.dosclavespropia@abasto.test", "Carla Compras")
    cuentas.miembro(empresa, comprador, "comprador")
    con_contrasena = cuentas.cabeceras(comprador, empresa)  # reautenticada con la contraseña hace 1 minuto, sin código
    assert cuentas.cliente.post(f"{CANALES}/teams", headers=con_contrasena).status_code == 200
    cuentas.ejecutar('UPDATE better_auth."user" SET "twoFactorEnabled" = true WHERE id = %(u)s', u=comprador.auth_user_id)
    r = cuentas.cliente.post(f"{CANALES}/teams", headers=cuentas.cabeceras(comprador, empresa))
    assert r.status_code == 403 and r.json()["error"]["codigo"] == "SEGUNDO_FACTOR_REQUERIDO"  # revisión 12-12-2026 #12
    viejo = cuentas.cabeceras(comprador, empresa, segundo_factor_hace=timedelta(minutes=30))  # código de hace rato
    r = cuentas.cliente.post(f"{CANALES}/teams", headers=viejo)
    assert r.status_code == 403 and r.json()["error"]["detalle"] == {"metodo": "codigo"}
    con_codigo = cuentas.cabeceras(comprador, empresa, segundo_factor_hace=timedelta(minutes=1))
    assert cuentas.cliente.post(f"{CANALES}/teams", headers=con_codigo).status_code == 200


@pytest.mark.bd
def test_los_codigos_de_canal_son_de_premium_y_sin_canal_no_se_guarda_el_numero(
    cuentas: Any, whatsapp: WhatsAppSimulado, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Revisión de la unión: una empresa Gratis no pide códigos (cada uno es una plantilla pagada), y sin canal de WhatsApp
    configurado el número no queda guardado."""
    empresa, cab = _empresa_gratis(cuentas, "Canal Gratis", "canalgratis@abasto.test")
    for ruta, cuerpo in ((f"{CANALES}/whatsapp", {"numero": f"+{DIGITOS}"}), (f"{CANALES}/teams", None)):
        r = cuentas.cliente.post(ruta, json=cuerpo, headers=cab)
        assert (r.status_code, r.json()["error"]["codigo"]) == (403, "FUNCION_NO_HABILITADA"), ruta
    assert whatsapp.leer(empresa) == []
    assert cuentas.valor("SELECT count(*) FROM abasto.canal_persona WHERE empresa_id = %(e)s", e=empresa) == 0

    premium, cab_p = _empresa(cuentas, "Canal Sin WhatsApp", "canalsinwa@abasto.test")
    monkeypatch.setattr("abasto_api.rutas.canales_persona.canal_whatsapp", lambda _solicitud: None)
    r = cuentas.cliente.post(f"{CANALES}/whatsapp", json={"numero": f"+{DIGITOS}"}, headers=cab_p)
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "FUNCION_NO_HABILITADA")
    assert cuentas.valor("SELECT count(*) FROM abasto.canal_persona WHERE empresa_id = %(e)s", e=premium) == 0
