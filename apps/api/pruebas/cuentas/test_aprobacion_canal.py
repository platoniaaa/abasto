"""Aprobación por canal (05 §3.15.2, decisión del fundador del 18-11-2026): app, correo o WhatsApp simulado.

En cada caso: nada sale al proveedor sin aprobación; el enlace es de un solo uso, vence y no sirve en otra empresa; «dale» por
el enlace exige el mismo permiso y la misma marca que el botón; el monto máximo del dueño deja fuera lo que lo supera.
"""

from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from cuentas.test_ciclo_orden import _empresa as _empresa_gratis
from cuentas.test_comprador_digital import CORREO_PV1, _bandeja, _por_proveedor, _revisar, encolador  # noqa: F401
from cuentas.test_flujo_compra import _subir, _xlsx
from utiles_correo import EncoladorFalso

from abasto_api.canales.mensajeria import WhatsAppSimulado
from abasto_api.rutas import aprobacion_canal


def _empresa(cuentas: Any, nombre: str, correo: str) -> tuple[UUID, dict[str, str]]:
    """En Premium: los canales correo y WhatsApp son de Premium y Corporativo (decisión del fundador del 18-11-2026)."""
    empresa, cab = _empresa_gratis(cuentas, nombre, correo)
    cuentas.cambiar_plan(empresa, "pago")
    return empresa, cab


RUTA = "/api/v1/abastin/aprobacion"


@pytest.fixture
def whatsapp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> WhatsAppSimulado:
    carpeta = tmp_path / "whatsapp"
    monkeypatch.setenv("ABASTO_WHATSAPP_DIR", str(carpeta))
    return WhatsAppSimulado(carpeta)


def _config(cuentas: Any, cab: dict[str, str], **cambios: Any) -> Any:
    actual = cuentas.cliente.get(RUTA, headers=cab).json()
    cuerpo = {k: actual[k] for k in ("canal", "aprobadores", "monto_maximo_clp", "dias", "hora")} | cambios
    return cuentas.cliente.put(RUTA, json=cuerpo, headers={**cab, "If-Match": f'"{actual.get("revision", 1)}"'})


def _con_correo_pv1(cuentas: Any, cab: dict[str, str]) -> None:
    proveedores = [["PV1", "Proveedor Uno", 9, 24, 12, CORREO_PV1], ["PV2", "Proveedor Dos", 5, 0, 1, None]]
    encabezados = ["Código proveedor", "Razón social", "Lead time", "MOQ", "Múltiplo", "Email"]
    assert _subir(cuentas, cab, "proveedores", _xlsx(encabezados, proveedores))["aceptada"]


def _token(mensaje: dict[str, str]) -> str:
    return mensaje["enlace"].rsplit("/", 1)[-1]


def _responder(cuentas: Any, cab: dict[str, str], token: str, respuesta: str = "dale", **extra: Any) -> Any:
    cuerpo = {"token": token, "respuesta": respuesta, "canal": "whatsapp"} | extra
    if respuesta == "dale" and "confirmacion" not in extra:
        cuerpo["confirmacion"] = "dale"
    return cuentas.cliente.post(f"{RUTA}/responder", json=cuerpo, headers=cab)


@pytest.mark.bd
def test_configuracion_con_permisos_y_validaciones(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Canal Uno", "canal1@abasto.test")
    inicial = cuentas.cliente.get(RUTA, headers=cab).json()
    assert (inicial["canal"], inicial["aprobadores"], inicial["dias"]) == ("app", None, [1, 2, 3, 4, 5, 6, 7])
    (admin,) = inicial["personas"]
    comprador = cuentas.persona("carla.canal1@abasto.test", "Carla Compras")
    cuentas.miembro(empresa, comprador, "comprador")
    cab_c = cuentas.cabeceras(comprador, empresa)

    # El Comprador ve la configuración pero no la cambia (empresa.editar).
    assert cuentas.cliente.get(RUTA, headers=cab_c).status_code == 200
    assert _config(cuentas, cab_c, canal="whatsapp").status_code == 403
    # Solo pueden aprobar personas con el permiso: el Comprador no.
    assert _config(cuentas, cab, aprobadores=[str(comprador.usuario_id)]).status_code == 422
    assert _config(cuentas, cab, dias=[]).status_code == 422
    assert _config(cuentas, cab, canal="sms").status_code == 422
    r = _config(cuentas, cab, canal="whatsapp", aprobadores=[admin["id"]], monto_maximo_clp=50000, dias=[1, 3, 5], hora=8)
    assert r.status_code == 200, r.text
    assert (r.json()["canal"], r.json()["aprobadores"], r.json()["monto_maximo_clp"], r.json()["dias"]) == (
        "whatsapp",
        [admin["id"]],
        50000,
        [1, 3, 5],
    )
    assert any(f.accion == "abastin.aprobacion_configurada" for f in cuentas.auditoria(empresa))
    # Otra empresa no ve ni cambia esta configuración: ve la suya.
    _, cab_otra = _empresa(cuentas, "Canal Otra", "otra.canal1@abasto.test")
    assert cuentas.cliente.get(RUTA, headers=cab_otra).json()["canal"] == "app"


@pytest.mark.bd
def test_whatsapp_dale_aprueba_y_el_enlace_es_de_un_solo_uso(
    cuentas: Any,
    encolador: EncoladorFalso,  # noqa: F811
    whatsapp: WhatsAppSimulado,
) -> None:
    empresa, cab = _empresa(cuentas, "Canal Dos", "canal2@abasto.test")
    _con_correo_pv1(cuentas, cab)
    assert _config(cuentas, cab, canal="whatsapp").status_code == 200
    _revisar(cuentas, cab)
    mensajes = whatsapp.leer(empresa)
    assert len(mensajes) == 2 and all("Si respondes «dale»" in m["texto"] for m in mensajes)
    # Antes de la respuesta nada sale al proveedor.
    assert encolador.llamadas == []
    uno = _por_proveedor(_bandeja(cuentas, cab))["Proveedor Uno"]
    (msj,) = [m for m in mensajes if m["orden_id"] == uno["id"]]
    token = _token(msj)

    # El enlace es de la persona a quien se le preguntó: otra persona de la empresa, aunque sea Compradora, no lo encuentra.
    comprador = cuentas.persona("carla.canal2@abasto.test", "Carla Compras")
    cuentas.miembro(empresa, comprador, "comprador")
    assert _responder(cuentas, cuentas.cabeceras(comprador, empresa), token).status_code == 404
    # Sin la marca «dale» tampoco aprueba.
    assert _responder(cuentas, cab, token, confirmacion=None).status_code == 422
    # Otra empresa no encuentra el enlace (la RLS lo deja fuera).
    _, cab_otra = _empresa(cuentas, "Canal Dos Otra", "otra.canal2@abasto.test")
    assert _responder(cuentas, cab_otra, token).status_code == 404
    assert cuentas.cliente.post(f"{RUTA}/enlace", json={"token": token}, headers=cab_otra).status_code == 404

    assert cuentas.cliente.post(f"{RUTA}/enlace", json={"token": token}, headers=cab).json()["numero"] == uno["numero"]
    # El token ya no se acepta en la ruta (quedaría en registros de acceso).
    assert cuentas.cliente.get(f"{RUTA}/enlace/{token}", headers=cab).status_code in (404, 405)
    r = _responder(cuentas, cab, token)
    assert r.status_code == 200, r.text
    assert (r.json()["resultado"], r.json()["estado_envio"]) == ("aprobada", "en_cola")
    assert [(x["tipo"], x["referencia_id"]) for x in encolador.llamadas] == [("oc_proveedor", UUID(uno["id"]))]
    assert cuentas.valor("SELECT aprobada_por IS NOT NULL FROM abasto.orden_compra WHERE id = %(o)s", o=uno["id"])
    assert any(f.accion == "abastin.aprobacion_por_canal" for f in cuentas.auditoria(empresa))
    # Un solo uso: el mismo enlace ya no sirve.
    assert _responder(cuentas, cab, token).status_code == 404

    # «no» es «Ahora no» (05 RF-ABA-146 y 152): la otra no se anula, queda en borrador con su motivo y nada sale.
    (otro,) = [m for m in mensajes if m["orden_id"] != uno["id"]]
    r = _responder(cuentas, cab, _token(otro), "no", motivo="espero_precio")
    assert r.status_code == 200 and r.json()["resultado"] == "pospuesta", r.text
    assert r.json()["mensaje"] == "Entendido. Hoy no te vuelvo a preguntar por esta orden."
    assert cuentas.valor("SELECT estado FROM abasto.orden_compra WHERE id = %(o)s", o=otro["orden_id"]) == "borrador"
    assert (
        cuentas.valor("SELECT motivo FROM abasto.pregunta_compra WHERE orden_compra_id = %(o)s", o=otro["orden_id"])
        == "espero_precio"
    )
    assert any(f.accion == "orden_compra.pospuesta" for f in cuentas.auditoria(empresa))
    assert len(encolador.llamadas) == 1


@pytest.mark.bd
def test_enlace_vencido_rechazado_y_monto_maximo(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    empresa, cab = _empresa(cuentas, "Canal Tres", "canal3@abasto.test")
    assert _config(cuentas, cab, canal="whatsapp").status_code == 200
    _revisar(cuentas, cab)
    (primero, *_) = whatsapp.leer(empresa)
    cuentas.ejecutar(
        "UPDATE abasto.pregunta_compra SET vence_en = now() - interval '1 minute' WHERE orden_compra_id = %(o)s",
        o=primero["orden_id"],
    )
    assert _responder(cuentas, cab, _token(primero)).status_code == 404
    assert cuentas.valor("SELECT estado FROM abasto.orden_compra WHERE id = %(o)s", o=primero["orden_id"]) == "borrador"

    # Con un monto máximo menor que todas las OC, Abasto no propone ninguna y no avisa.
    assert _config(cuentas, cab, monto_maximo_clp=1).status_code == 200
    antes = len(whatsapp.leer(empresa))
    revision = _revisar(cuentas, cab)
    assert revision["ordenes"] == 0
    assert len(whatsapp.leer(empresa)) == antes
    assert _bandeja(cuentas, cab)["propuestas"] == []
    # Pero no en silencio: el dueño (que pidió la revisión) recibe un aviso por cada OC sobre su máximo, con correo.
    textos = [
        t
        for (t,) in cuentas.filas(
            "SELECT texto FROM abasto.notificacion WHERE empresa_id = %(e)s AND evento = 'oc.por_aprobar' AND texto LIKE %(p)s",
            e=empresa,
            p="%supera tu máximo%",
        )
    ]
    assert textos and all("$1" in t and "no te la traje" in t for t in textos)


@pytest.mark.bd
def test_canal_correo_manda_el_enlace_al_aprobador(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Canal Cuatro", "canal4@abasto.test")
    assert _config(cuentas, cab, canal="correo").status_code == 200
    _revisar(cuentas, cab)
    avisos = [c for c in cuentas.correos() if c["tipo"] == "abastin_aprobacion"]
    assert len(avisos) == 2
    assert {c["destinatario"] for c in avisos} == {"canal4@abasto.test"}
    # Cada pregunta trae sus tres respuestas: «Dale, envíala», «Quiero ajustarla» (con el enlace de la pregunta, para que quede
    # anotada) y «Ahora no».
    assert all(e.startswith("http") for c in avisos for e in c["enlaces"])
    assert all(
        any("/aprobar/" in e for e in c["enlaces"])
        and any("/ajustar/" in e for e in c["enlaces"])
        and any("/ahora-no/" in e for e in c["enlaces"])
        for c in avisos
    )
    # Con canal app no sale ningún aviso.
    assert _config(cuentas, cab, canal="app").status_code == 200
    _revisar(cuentas, cab)
    assert len([c for c in cuentas.correos() if c["tipo"] == "abastin_aprobacion"]) == 2


@pytest.mark.bd
def test_bandeja_whatsapp_solo_en_local(cuentas: Any, whatsapp: WhatsAppSimulado, monkeypatch: pytest.MonkeyPatch) -> None:
    empresa, cab = _empresa(cuentas, "Canal Cinco", "canal5@abasto.test")
    assert _config(cuentas, cab, canal="whatsapp").status_code == 200
    _revisar(cuentas, cab)
    r = cuentas.cliente.get("/api/v1/dev/whatsapp", headers=cab)
    assert r.status_code == 200 and len(r.json()) == 2
    assert {m["token"] for m in r.json()} == {_token(m) for m in whatsapp.leer(empresa)}
    # Otra empresa no ve los mensajes de esta.
    _, cab_otra = _empresa(cuentas, "Canal Cinco Otra", "otra.canal5@abasto.test")
    assert cuentas.cliente.get("/api/v1/dev/whatsapp", headers=cab_otra).json() == []
    # Fuera del ambiente local la bandeja simulada no existe.
    monkeypatch.setattr(aprobacion_canal, "_ambiente", lambda _s: "produccion")
    assert cuentas.cliente.get("/api/v1/dev/whatsapp", headers=cab).status_code == 404


@pytest.mark.bd
def test_ajuste_del_comprador_anula_el_enlace_y_respeta_el_maximo(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    """Revisión de seguridad del 18-11-2026: el mensaje mostró un monto; si el Comprador cambia la propuesta, ese enlace ya
    no sirve, y una propuesta subida por sobre el máximo del dueño no se aprueba por ningún camino."""
    from cuentas.test_ciclo_orden import _con_revision

    empresa, cab = _empresa(cuentas, "Canal Ajuste", "canalajuste@abasto.test")
    assert _config(cuentas, cab, canal="whatsapp", monto_maximo_clp=100_000_000).status_code == 200
    _revisar(cuentas, cab)
    (msj, *_) = whatsapp.leer(empresa)
    orden_id = msj["orden_id"]
    (linea,) = cuentas.filas(
        "SELECT id FROM abasto.orden_compra_linea WHERE orden_compra_id = %(o)s ORDER BY id LIMIT 1", o=orden_id
    )[0:1]
    ruta = f"/api/v1/ordenes/{orden_id}/lineas/{linea[0]}"
    r = cuentas.cliente.patch(
        ruta, json={"cantidad": "999999", "motivo": "Viene la temporada"}, headers=_con_revision(cuentas, ruta, cab)
    )
    assert r.status_code == 204, r.text
    # El enlace del mensaje quedó sin efecto: está atado al monto que se preguntó y la orden ya es otra.
    r = _responder(cuentas, cab, _token(msj))
    assert r.status_code == 409 and "cambió desde que te preguntamos" in r.json()["error"]["mensaje"], r.text
    # Y por la app tampoco se aprueba sobre el máximo.
    r = cuentas.cliente.post(f"/api/v1/abastin/propuestas/{orden_id}/aprobar", json={"confirmacion": "dale"}, headers=cab)
    assert r.status_code == 409, r.text
    assert cuentas.valor("SELECT estado FROM abasto.orden_compra WHERE id = %(o)s", o=orden_id) != "aprobada"


@pytest.mark.bd
def test_configuracion_exige_if_match_vigente(cuentas: Any) -> None:
    _, cab = _empresa(cuentas, "Aprobación If-Match", "aprob.ifmatch@abasto.test")
    actual = cuentas.cliente.get(RUTA, headers=cab).json()
    cuerpo = {k: actual[k] for k in ("canal", "aprobadores", "monto_maximo_clp", "dias", "hora")}
    assert cuentas.cliente.put(RUTA, json=cuerpo, headers=cab).status_code == 428
    r = cuentas.cliente.put(RUTA, json=cuerpo, headers={**cab, "If-Match": f'"{actual["revision"]}"'})
    assert r.status_code == 200, r.text
    assert r.json()["revision"] == actual["revision"] + 1
    viejo = cuentas.cliente.put(RUTA, json=cuerpo, headers={**cab, "If-Match": f'"{actual["revision"]}"'})
    assert viejo.status_code == 412
    assert viejo.json()["error"]["detalle"]["revision_actual"] == actual["revision"] + 1


@pytest.mark.bd
def test_la_ruta_de_oc_respeta_el_maximo_y_quema_el_enlace_de_una_propuesta(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    """Aprobar una propuesta de Abasto desde la pantalla de OC no salta el monto máximo y deja el enlace del canal sin uso."""
    empresa, cab = _empresa(cuentas, "Canal Ruta OC", "canalruta@abasto.test")
    assert _config(cuentas, cab, canal="whatsapp").status_code == 200
    _revisar(cuentas, cab)
    (primero, *_) = whatsapp.leer(empresa)
    orden = primero["orden_id"]
    cuentas.ejecutar("UPDATE abasto.empresa SET abastin_monto_maximo_clp = 1 WHERE id = %(e)s", e=empresa)
    r = cuentas.cliente.post(f"/api/v1/ordenes/{orden}/aprobar", headers=cab)
    assert r.status_code == 409 and "monto máximo" in r.json()["error"]["mensaje"]
    cuentas.ejecutar("UPDATE abasto.empresa SET abastin_monto_maximo_clp = NULL WHERE id = %(e)s", e=empresa)
    assert cuentas.cliente.post(f"/api/v1/ordenes/{orden}/aprobar", headers=cab).status_code == 204
    assert _responder(cuentas, cab, _token(primero)).status_code == 404
