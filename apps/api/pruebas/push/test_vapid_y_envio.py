"""Claves VAPID, cifrado RFC 8291, mensaje del aviso y adaptadores (proto/pwa). Sin base ni red."""

import json
from pathlib import Path
from uuid import uuid4

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from abasto_api.push.envio import (
    EVENTOS_PUSH,
    PLANTILLAS,
    Destino,
    PushSimulado,
    ResultadoPush,
    WebPushVapid,
    crear_adaptador_push,
    endpoint_permitido,
    mensaje_de_aviso,
)
from abasto_api.push.vapid import b64url, cabecera_autorizacion, cifrar, claves_del_entorno, descifrar, generar_claves, main


def suscripcion() -> tuple[ec.EllipticCurvePrivateKey, str, str]:
    privada = ec.generate_private_key(ec.SECP256R1())
    publica = privada.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return privada, b64url(publica), b64url(b"0123456789abcdef")


def test_claves_generadas_validan_y_un_par_cruzado_no() -> None:
    claves = generar_claves()
    claves.validar()
    otra = generar_claves()
    entorno = {"ABASTO_VAPID_PUBLICA": otra.publica, "ABASTO_VAPID_PRIVADA": claves.privada}
    with pytest.raises(ValueError, match="no corresponde"):
        claves_del_entorno(entorno)
    assert claves_del_entorno({}) is None
    leidas = claves_del_entorno({"ABASTO_VAPID_PUBLICA": claves.publica, "ABASTO_VAPID_PRIVADA": claves.privada})
    assert leidas is not None and leidas.publica == claves.publica


def test_jwt_vapid_firmado_para_el_origen_del_endpoint() -> None:
    claves = generar_claves("mailto:ops@abasto.test")
    cabecera = cabecera_autorizacion(claves, "https://push.ejemplo.test/envio/abc?x=1")
    token = cabecera.split("t=", 1)[1].split(",", 1)[0]
    assert cabecera.endswith(f"k={claves.publica}")
    reclamos = jwt.decode(token, claves.clave_privada().public_key(), algorithms=["ES256"], audience="https://push.ejemplo.test")
    assert reclamos["sub"] == "mailto:ops@abasto.test"


def test_cifrado_aes128gcm_lo_descifra_el_navegador() -> None:
    privada, p256dh, auth = suscripcion()
    carga = json.dumps({"titulo": "Orden lista para aprobar"}).encode()
    cuerpo = cifrar(p256dh, auth, carga)
    assert cuerpo[16:20] == (4096).to_bytes(4, "big") and cuerpo[20] == 65
    assert descifrar(privada, auth, cuerpo) == carga
    assert carga not in cuerpo
    with pytest.raises(ValueError):
        cifrar(p256dh, auth, b"x" * 4000)


def test_mensaje_abre_la_orden_y_recorta_el_texto() -> None:
    orden, aviso = uuid4(), uuid4()
    m = mensaje_de_aviso("oc.por_aprobar", "La OC NÂ° 7 espera tu aprobaciÃ³n.", "orden_compra", orden, aviso)
    assert (m.titulo, m.url, m.urgente) == ("Orden lista para aprobar", f"/ordenes/{orden}", True)
    otro = mensaje_de_aviso("traslado.con_diferencia", "Proveedor Uno: $ 123.456", None, None, aviso)
    assert otro.url == f"/inicio?aviso={aviso}"


def test_cuerpo_del_push_es_plantilla_sin_montos_ni_proveedores() -> None:
    for evento in EVENTOS_PUSH:
        assert evento in PLANTILLAS
        m = mensaje_de_aviso(evento, "Distribuidora Sintetica SpA $ 1.234.567", None, None, uuid4())
        assert "$" not in m.cuerpo and "Sintetica" not in m.cuerpo and not any(c.isdigit() for c in m.cuerpo)


def test_endpoint_solo_de_servicios_de_push_conocidos() -> None:
    for bueno in (
        "https://fcm.googleapis.com/fcm/send/abc",
        "https://updates.push.services.mozilla.com/wpush/v2/x",
        "https://web.push.apple.com/Q",
        "https://wns2-par02p.notify.windows.com/w/?token=x",
    ):
        assert endpoint_permitido(bueno), bueno
    for malo in (
        "https://169.254.169.254/latest",
        "https://10.0.0.1/x",
        "https://[::1]/x",
        "http://fcm.googleapis.com/x",
        "https://fcm.googleapis.com.evil.test/x",
        "https://servicio-interno/x",
        "https://fcm.googleapis.com:8443/x",
        "https://u:p@fcm.googleapis.com/x",
        "https://push.invalid/local/x",
    ):
        assert not endpoint_permitido(malo), malo


async def test_simulado_escribe_sin_endpoint_y_la_vencida_responde_410(tmp_path: Path) -> None:
    adaptador = PushSimulado(tmp_path)
    empresa, usuario = uuid4(), uuid4()
    m = mensaje_de_aviso("oc.por_aprobar", "Hola", "orden_compra", uuid4(), uuid4())
    secreta = Destino(uuid4(), "https://push.invalid/local/secreta", "p" * 87, "a" * 22)
    assert await adaptador.enviar(secreta, m, empresa_id=empresa, usuario_id=usuario) == ResultadoPush.ENVIADO
    vencida = Destino(uuid4(), "https://push.invalid/local/vencida", "p" * 87, "a" * 22)
    assert await adaptador.enviar(vencida, m, empresa_id=empresa, usuario_id=usuario) == ResultadoPush.VENCIDA
    guardados = adaptador.leer(empresa, usuario)
    assert len(guardados) == 1 and guardados[0]["titulo"] == "Orden lista para aprobar"
    assert "secreta" not in next(tmp_path.glob("*.json")).read_text(encoding="utf-8")  # noqa: ASYNC240 -- prueba: un archivo chico en tmp_path
    assert adaptador.leer(uuid4(), usuario) == []


async def test_web_push_real_cifra_firma_y_reconoce_410() -> None:
    claves = generar_claves()
    privada, p256dh, auth = suscripcion()
    vistas: list[httpx.Request] = []

    def responder(peticion: httpx.Request) -> httpx.Response:
        vistas.append(peticion)
        return httpx.Response(410 if peticion.url.path.endswith("/vieja") else 201)

    cliente = httpx.AsyncClient(transport=httpx.MockTransport(responder))
    adaptador = WebPushVapid(claves, cliente)
    m = mensaje_de_aviso("oc.por_aprobar", "La OC NÂ° 7 espera tu aprobaciÃ³n.", "orden_compra", uuid4(), uuid4())
    destino = Destino(uuid4(), "https://fcm.googleapis.com/fcm/send/nueva", p256dh, auth)
    assert await adaptador.enviar(destino, m, empresa_id=uuid4(), usuario_id=uuid4()) == ResultadoPush.ENVIADO
    vieja = Destino(uuid4(), "https://fcm.googleapis.com/fcm/send/vieja", p256dh, auth)
    assert await adaptador.enviar(vieja, m, empresa_id=uuid4(), usuario_id=uuid4()) == ResultadoPush.VENCIDA
    peticion = vistas[0]
    assert peticion.headers["Content-Encoding"] == "aes128gcm" and peticion.headers["Urgency"] == "high"
    assert json.loads(descifrar(privada, auth, peticion.content))["url"].startswith("/ordenes/")
    ajeno = Destino(uuid4(), "https://169.254.169.254/latest/meta-data", p256dh, auth)
    assert await adaptador.enviar(ajeno, m, empresa_id=uuid4(), usuario_id=uuid4()) == ResultadoPush.VENCIDA
    assert len(vistas) == 2  # al host ajeno no se le hizo ninguna peticion
    await cliente.aclose()


def test_adaptador_por_ambiente_nunca_llama_afuera_en_local(tmp_path: Path) -> None:
    assert isinstance(crear_adaptador_push("local", {"ABASTO_PUSH_DIR": str(tmp_path)}), PushSimulado)
    assert isinstance(crear_adaptador_push("pruebas", {}), PushSimulado)
    assert crear_adaptador_push("produccion", {}) is None
    claves = generar_claves()
    entorno = {"ABASTO_VAPID_PUBLICA": claves.publica, "ABASTO_VAPID_PRIVADA": claves.privada}
    assert crear_adaptador_push("produccion", entorno) is None  # sin contacto VAPID propio no hay push real
    real = crear_adaptador_push("produccion", {**entorno, "ABASTO_VAPID_CONTACTO": "mailto:ops@abasto.test"})
    assert isinstance(real, WebPushVapid)


def test_generar_imprime_lineas_de_env(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--generar"]) == 0
    salida = capsys.readouterr().out
    assert salida.startswith("ABASTO_VAPID_PUBLICA=") and "ABASTO_VAPID_PRIVADA=" in salida
