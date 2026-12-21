# ruff: noqa: F811 -- las fixtures `encolador` y `whatsapp` se importan de otras pruebas y se piden por nombre
"""Canal de pedido del proveedor y confirmación por enlace público (decisión del fundador del 18-11-2026).

En cada caso: la OC sale por el canal del proveedor solo después de la aprobación; el enlace del proveedor va firmado, vence,
cada acción sirve una sola vez, no sirve en otra empresa y no muestra más de lo que trae la OC; el dueño recibe el aviso por su
canal y las cantidades siguen siendo las de la OC (del motor).
"""

import base64
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from cuentas.test_aprobacion_canal import _config, whatsapp  # noqa: F401
from cuentas.test_ciclo_orden import _empresa as _empresa_gratis
from cuentas.test_ciclo_orden import _orden
from cuentas.test_comprador_digital import (  # noqa: F401
    CORREO_PV1,
    DALE,
    _bandeja,
    _por_proveedor,
    _revisar,
    _Trabajador,
    encolador,
)
from cuentas.test_flujo_compra import _subir, _xlsx
from pydantic import SecretStr
from utiles_correo import REMITENTE, EncoladorFalso

from abasto_api.canales.mensajeria import WhatsAppSimulado
from abasto_api.compras import enlace_proveedor, proveedor_confirma
from abasto_api.correo.opciones import OpcionesCorreo
from abasto_api.trabajos.correo import ResultadoTrabajoCorreo


def _hoy() -> date:
    """La fecha de Chile, como la de la API: la UTC del runner ya es mañana entre las 21:00 y las 24:00."""
    return datetime.now(ZoneInfo("America/Santiago")).date()


def _empresa(cuentas: Any, nombre: str, correo: str) -> tuple[UUID, dict[str, str]]:
    """En Premium: los canales correo y WhatsApp son de Premium y Corporativo (decisión del fundador del 18-11-2026)."""
    empresa, cab = _empresa_gratis(cuentas, nombre, correo)
    cuentas.cambiar_plan(empresa, "pago")
    return empresa, cab


PUBLICA = "/api/v1/proveedor/pedido"
WSP_PV1 = "+56 9 1234 5678"
PORTAL_PV1 = "https://b2b.proveedor-uno.test/pedidos"
CLAVES_PEDIDO = {
    "numero",
    "empresa",
    "sucursal",
    "fecha_envio",
    "fecha_esperada",
    "fecha_entrega",
    "estado_proveedor",
    "puede_confirmar",
    "puede_despachar",
    "lineas",
}


class _TrabajadorConEnlace(_Trabajador):
    """El trabajador de la prueba con la clave de los enlaces, como en la API."""

    def __init__(self, cuentas: Any, carpeta: Path) -> None:
        super().__init__(cuentas, carpeta)
        self.opciones = OpcionesCorreo(
            "local", carpeta, "http://localhost:3000", REMITENTE, None, cuentas.config.cursor_clave_hmac
        )


@pytest.fixture
def trabajador(cuentas: Any, tmp_path: Path) -> _TrabajadorConEnlace:
    return _TrabajadorConEnlace(cuentas, tmp_path / "buzon_trabajador")


@pytest.fixture
def corporativo(monkeypatch: pytest.MonkeyPatch) -> None:
    """El portal B2B es de Premium y Corporativo: estas pruebas lo simulan sin tocar los planes."""

    async def si(_sesion: Any) -> bool:
        return True

    monkeypatch.setattr(proveedor_confirma, "portal_disponible", si)


@pytest.fixture
def sin_portal(monkeypatch: pytest.MonkeyPatch) -> None:
    """Un plan que envía pedidos pero no trae el portal B2B (Premium lo trae desde c1e3a5b7d9f2): se simula sin tocar planes."""

    async def no(_sesion: Any) -> bool:
        return False

    monkeypatch.setattr(proveedor_confirma, "portal_disponible", no)


def _clave(cuentas: Any) -> bytes:
    return enlace_proveedor.clave_de(cuentas.config.clave_enlaces_proveedor)


def _canal(cuentas: Any, cab: dict[str, str], proveedor_id: str, **cuerpo: Any) -> Any:
    return cuentas.cliente.post(f"/api/v1/proveedores/{proveedor_id}/canal", json=cuerpo, headers=cab)


def _publica(cuentas: Any, accion: str, token: str, **extra: Any) -> Any:
    """Sin cabeceras de sesión: el proveedor no tiene cuenta."""
    return cuentas.cliente.post(f"{PUBLICA}/{accion}", json={"token": token, **extra})


def _propuesta_pv1(cuentas: Any, nombre: str, correo: str, con_correo: bool = True) -> tuple[UUID, dict[str, str], Any]:
    empresa, cab = _empresa(cuentas, nombre, correo)
    fila = ["PV1", "Proveedor Uno", 9, 24, 12, CORREO_PV1 if con_correo else None]
    encabezados = ["Código proveedor", "Razón social", "Lead time", "MOQ", "Múltiplo", "Email"]
    assert _subir(cuentas, cab, "proveedores", _xlsx(encabezados, [fila, ["PV2", "Proveedor Dos", 5, 0, 1, None]]))["aceptada"]
    _revisar(cuentas, cab)
    return empresa, cab, _por_proveedor(_bandeja(cuentas, cab))["Proveedor Uno"]


def _token_del_correo(mensaje: Any) -> str:
    texto = mensaje.get_body(("plain",)).get_content()
    encontrado = re.search(r"http://localhost:3000/proveedor/([A-Za-z0-9_.-]+)", texto)
    assert encontrado, texto
    return encontrado.group(1)


def _enviar_por_correo(cuentas: Any, cab: dict[str, str], uno: Any, encolador: EncoladorFalso, trabajador: Any) -> str:
    r = cuentas.cliente.post(f"/api/v1/abastin/propuestas/{uno['id']}/aprobar", json=DALE, headers=cab)
    assert r.status_code == 200 and r.json()["estado"] == "en_cola", r.text
    assert trabajador.correo(encolador.llamadas[-1]) is ResultadoTrabajoCorreo.ENVIADO
    return _token_del_correo(trabajador.mensajes()[-1])


def _manana() -> str:
    return (_hoy() + timedelta(days=1)).isoformat()


@pytest.mark.bd
def test_canal_de_pedido_se_edita_con_permiso_y_validado(cuentas: Any, corporativo: None) -> None:
    empresa, cab, uno = _propuesta_pv1(cuentas, "Canal Pedido Uno", "canalp1@abasto.test")
    pv = uno["proveedor_id"]
    assert _canal(cuentas, cab, pv, canal_pedido="whatsapp").status_code == 422  # falta el número
    assert _canal(cuentas, cab, pv, canal_pedido="whatsapp", whatsapp_pedidos="912345678").status_code == 422  # sin país
    assert _canal(cuentas, cab, pv, canal_pedido="portal", portal_url="b2b.proveedor.cl").status_code == 422
    assert _canal(cuentas, cab, pv, canal_pedido="fax").status_code == 422
    r = _canal(cuentas, cab, pv, canal_pedido="whatsapp", whatsapp_pedidos=WSP_PV1)
    assert r.status_code == 200, r.text
    assert (r.json()["canal_pedido"], r.json()["whatsapp_pedidos"]) == ("whatsapp", "+56912345678")
    auditoria = [f for f in cuentas.auditoria(empresa) if f.accion == "proveedor.canal_cambiado"]
    assert auditoria and "+569" not in str(auditoria[-1])  # sin el número (06 RF-SEG-023)

    # El Comprador no cambia el canal y otra empresa ni lo ve.
    comprador = cuentas.persona("carla.canalp1@abasto.test", "Carla Compras")
    cuentas.miembro(empresa, comprador, "comprador")
    assert _canal(cuentas, cuentas.cabeceras(comprador, empresa), pv, canal_pedido="correo").status_code == 403
    _, cab_otra = _empresa(cuentas, "Canal Pedido Otra", "otra.canalp1@abasto.test")
    assert _canal(cuentas, cab_otra, pv, canal_pedido="correo").status_code == 404


@pytest.mark.bd
def test_planilla_de_proveedores_trae_el_canal(cuentas: Any, corporativo: None) -> None:
    empresa, cab = _empresa(cuentas, "Canal Planilla", "canalpl@abasto.test")
    encabezados = ["Código proveedor", "Razón social", "Lead time", "Canal de pedido", "WhatsApp", "Portal B2B"]
    malo = _subir(cuentas, cab, "proveedores", _xlsx(encabezados, [["PV1", "Proveedor Uno", 9, "portal", None, None]]))
    assert not malo["aceptada"]
    filas = [["PV1", "Proveedor Uno", 9, "WhatsApp", WSP_PV1, None], ["PV2", "Proveedor Dos", 5, "portal", None, PORTAL_PV1]]
    assert _subir(cuentas, cab, "proveedores", _xlsx(encabezados, filas))["aceptada"]
    # Una planilla sin la columna no pisa el canal que ya estaba.
    assert _subir(cuentas, cab, "proveedores", _xlsx(["Código proveedor", "Razón social", "Lead time"], [["PV1", "Uno", 9]]))[
        "aceptada"
    ]
    lista = {p["codigo"]: p for p in cuentas.cliente.get("/api/v1/proveedores", headers=cab).json()}
    assert (lista["PV1"]["canal_pedido"], lista["PV1"]["whatsapp_pedidos"]) == ("whatsapp", "+56912345678")
    assert (lista["PV2"]["canal_pedido"], lista["PV2"]["portal_url"]) == ("portal", PORTAL_PV1)
    _ = empresa


@pytest.mark.bd
def test_correo_con_enlace_proveedor_confirma_despacha_y_el_dueno_se_entera(
    cuentas: Any, encolador: EncoladorFalso, trabajador: _TrabajadorConEnlace, whatsapp: WhatsAppSimulado
) -> None:
    empresa, cab, uno = _propuesta_pv1(cuentas, "Confirma Uno", "confirma1@abasto.test")
    assert _config(cuentas, cab, canal="whatsapp").status_code == 200
    token = _enviar_por_correo(cuentas, cab, uno, encolador, trabajador)
    assert _orden(cuentas, cab, uno["id"])["orden"]["estado"] == "enviada"
    assert cuentas.valor("SELECT proveedor_enlace_hash FROM abasto.orden_compra WHERE id = %(o)s", o=uno["id"]) not in (
        None,
        token,
    )

    r = _publica(cuentas, "consultar", token)
    assert r.status_code == 200, r.text
    pedido = r.json()
    # Solo lo que trae la OC: sin ids, correos, montos ni datos de otras OC.
    assert set(pedido) == CLAVES_PEDIDO
    assert all(set(x) == {"codigo", "descripcion", "unidad", "cantidad"} for x in pedido["lineas"])
    texto = str(pedido)
    assert CORREO_PV1 not in texto and uno["id"] not in texto and str(empresa) not in texto and "monto" not in texto
    cantidades = {x["codigo"]: x["cantidad"] for x in _orden(cuentas, cab, uno["id"])["detalle"]}
    assert {x["codigo"]: x["cantidad"] for x in pedido["lineas"]} == cantidades  # las de la OC (del motor)
    assert (pedido["estado_proveedor"], pedido["puede_confirmar"], pedido["puede_despachar"]) == (None, True, False)

    # Despachar antes de confirmar no se puede; una fecha pasada tampoco.
    assert _publica(cuentas, "despachar", token).status_code == 409
    assert _publica(cuentas, "confirmar", token, fecha_entrega=(_hoy() - timedelta(days=1)).isoformat()).status_code == 422
    r = _publica(cuentas, "confirmar", token, fecha_entrega=_manana())
    assert r.status_code == 200, r.text
    assert r.json()["pedido"]["estado_proveedor"] == "confirmada"
    assert _publica(cuentas, "confirmar", token, fecha_entrega=_manana()).status_code == 409  # un solo uso por acción
    orden = _orden(cuentas, cab, uno["id"])["orden"]
    assert (orden["estado_proveedor"], orden["proveedor_fecha_entrega"]) == ("confirmada", _manana())

    r = _publica(cuentas, "despachar", token)
    assert r.status_code == 200 and r.json()["pedido"]["estado_proveedor"] == "en_camino"
    assert _publica(cuentas, "despachar", token).status_code == 409
    assert _orden(cuentas, cab, uno["id"])["orden"]["estado_proveedor"] == "en_camino"
    # Las cantidades y el saldo en tránsito no cambian con la confirmación.
    assert {x["codigo"]: x["cantidad"] for x in _orden(cuentas, cab, uno["id"])["detalle"]} == cantidades

    # Abasto le avisó al dueño por su canal (WhatsApp) al confirmar y al despachar, y la bandeja lo muestra.
    textos = [m["texto"] for m in whatsapp.leer(empresa)]
    assert any("propone entregar" in t or "confirmó la OC" in t for t in textos)
    assert any("va en camino" in t for t in textos)
    novedades = _bandeja(cuentas, cab)["novedades"]
    assert [n["estado_proveedor"] for n in novedades if n["id"] == uno["id"]] == ["en_camino"]
    acciones = {f.accion for f in cuentas.auditoria(empresa)}
    assert {"orden_compra.confirmada_por_proveedor", "orden_compra.despachada_por_proveedor"} <= acciones


@pytest.mark.bd
def test_enlace_firmado_vence_se_reemplaza_y_no_sirve_en_otra_empresa(
    cuentas: Any, encolador: EncoladorFalso, trabajador: _TrabajadorConEnlace
) -> None:
    empresa, cab, uno = _propuesta_pv1(cuentas, "Confirma Dos", "confirma2@abasto.test")
    token = _enviar_por_correo(cuentas, cab, uno, encolador, trabajador)
    assert _publica(cuentas, "consultar", token).status_code == 200
    clave = _clave(cuentas)
    orden_id = UUID(uno["id"])

    # Firma alterada: un byte del cuerpo o de la firma.
    cuerpo, firma = token.split(".")
    otro = "A" if cuerpo[5] != "A" else "B"
    assert _publica(cuentas, "consultar", f"{cuerpo[:5]}{otro}{cuerpo[6:]}.{firma}").status_code == 404
    assert _publica(cuentas, "consultar", f"{cuerpo}.{firma[:-2]}AA").status_code == 404
    # Firmado con otra clave.
    ajena = enlace_proveedor.clave_de(SecretStr("x" * 43))
    falso, _ = enlace_proveedor.emitir(ajena, empresa, orden_id)
    assert _publica(cuentas, "consultar", falso).status_code == 404
    # Bien firmado pero con un nonce que no es el vigente de la OC (o un enlace inventado con la clave correcta).
    adivinado, _ = enlace_proveedor.emitir(clave, empresa, orden_id)
    assert _publica(cuentas, "consultar", adivinado).status_code == 404
    # Vencido.
    viejo, enlace = enlace_proveedor.emitir(clave, empresa, orden_id, ahora=datetime.now(UTC) - timedelta(days=31))
    cuentas.ejecutar(
        "UPDATE abasto.orden_compra SET proveedor_enlace_hash = %(h)s WHERE id = %(o)s", h=enlace.nonce_hash, o=orden_id
    )
    assert _publica(cuentas, "consultar", viejo).status_code == 404
    # Al dejar vigente otro, el primero deja de servir: reenviar la OC reemplaza el enlace.
    assert _publica(cuentas, "consultar", token).status_code == 404

    # Otra empresa: un enlace bien firmado con la empresa B y la OC de A no la encuentra (la RLS aísla).
    empresa_b, cab_b, uno_b = _propuesta_pv1(cuentas, "Confirma Otra", "otra.confirma2@abasto.test")
    vigente, enlace = enlace_proveedor.emitir(clave, empresa, orden_id)
    cuentas.ejecutar(
        "UPDATE abasto.orden_compra SET proveedor_enlace_hash = %(h)s WHERE id = %(o)s", h=enlace.nonce_hash, o=orden_id
    )
    assert _publica(cuentas, "consultar", vigente).status_code == 200
    cruzado = _reempaquetar(vigente, clave, empresa_b)
    assert _publica(cuentas, "consultar", cruzado).status_code == 404
    assert _publica(cuentas, "confirmar", cruzado, fecha_entrega=_manana()).status_code == 404
    assert cuentas.valor("SELECT proveedor_confirmada_en FROM abasto.orden_compra WHERE id = %(o)s", o=orden_id) is None
    # Formato que no es el del enlace: 422 antes de mirar nada.
    assert _publica(cuentas, "consultar", "no-es-un-enlace").status_code == 422
    _ = (cab_b, uno_b)


def _reempaquetar(token: str, clave: bytes, empresa: UUID) -> str:
    """El mismo enlace (OC, vencimiento y nonce) firmado bien pero con otra empresa adentro."""
    import hashlib  # noqa: PLC0415
    import hmac  # noqa: PLC0415

    cuerpo = base64.urlsafe_b64decode(token.split(".")[0] + "==")
    nuevo = empresa.bytes + cuerpo[16:]
    firma = hmac.new(clave, nuevo, hashlib.sha256).digest()

    def b64(x: bytes) -> str:
        return base64.urlsafe_b64encode(x).decode().rstrip("=")

    return f"{b64(nuevo)}.{b64(firma)}"


@pytest.mark.bd
def test_whatsapp_simulado_al_proveedor_con_enlace(cuentas: Any, encolador: EncoladorFalso, whatsapp: WhatsAppSimulado) -> None:
    empresa, cab, uno = _propuesta_pv1(cuentas, "Confirma Tres", "confirma3@abasto.test", con_correo=False)
    assert _canal(cuentas, cab, uno["proveedor_id"], canal_pedido="whatsapp", whatsapp_pedidos=WSP_PV1).status_code == 200
    r = cuentas.cliente.post(f"/api/v1/abastin/propuestas/{uno['id']}/aprobar", json=DALE, headers=cab)
    assert r.status_code == 200 and r.json()["estado"] == "whatsapp", r.text
    assert encolador.llamadas == []  # no hay correo
    orden = _orden(cuentas, cab, uno["id"])["orden"]
    assert (orden["estado"], orden["medio_envio"]) == ("enviada", "whatsapp")
    (mensaje,) = whatsapp.leer(empresa, UUID(int=0))
    assert f"N° {uno['numero']}" in mensaje["texto"] and "/proveedor/" in mensaje["enlace"]
    token = mensaje["enlace"].rsplit("/", 1)[-1]
    assert _publica(cuentas, "confirmar", token, fecha_entrega=_manana()).status_code == 200
    # La bandeja local de WhatsApp muestra también lo que salió al proveedor.
    assert any(m["id"] == mensaje["id"] for m in cuentas.cliente.get("/api/v1/dev/whatsapp", headers=cab).json())


@pytest.mark.bd
def test_portal_prepara_archivo_avisa_y_ya_lo_cargue(
    cuentas: Any, encolador: EncoladorFalso, whatsapp: WhatsAppSimulado, corporativo: None
) -> None:
    empresa, cab, uno = _propuesta_pv1(cuentas, "Confirma Cuatro", "confirma4@abasto.test")
    assert _config(cuentas, cab, canal="whatsapp").status_code == 200
    assert _canal(cuentas, cab, uno["proveedor_id"], canal_pedido="portal", portal_url=PORTAL_PV1).status_code == 200
    r = cuentas.cliente.post(f"/api/v1/abastin/propuestas/{uno['id']}/aprobar", json=DALE, headers=cab)
    assert r.status_code == 200 and r.json()["estado"] == "portal", r.text
    assert "portal de Proveedor Uno" in r.json()["mensaje"] and encolador.llamadas == []
    orden = _orden(cuentas, cab, uno["id"])
    assert (orden["orden"]["estado"], orden["orden"]["canal_pedido"]) == ("aprobada", "portal")
    (aviso,) = whatsapp.leer(empresa)
    assert "Carga este pedido en el portal de Proveedor Uno" in aviso["texto"] and PORTAL_PV1 in aviso["texto"]

    csv = cuentas.cliente.get(f"/api/v1/ordenes/{uno['id']}/csv", headers=cab)
    assert csv.status_code == 200 and csv.headers["content-type"].startswith("text/csv")
    filas = csv.content.decode("utf-8-sig").splitlines()
    assert filas[0] == "codigo;descripcion;unidad;cantidad"
    assert len(filas) == 1 + len(orden["detalle"])

    _, cab_otra = _empresa(cuentas, "Confirma Cuatro Otra", "otra.confirma4@abasto.test")
    assert cuentas.cliente.get(f"/api/v1/ordenes/{uno['id']}/csv", headers=cab_otra).status_code == 404
    assert cuentas.cliente.post(f"/api/v1/ordenes/{uno['id']}/portal_cargado", headers=cab_otra).status_code == 404

    assert cuentas.cliente.post(f"/api/v1/ordenes/{uno['id']}/portal_cargado", headers=cab).status_code == 204
    orden = _orden(cuentas, cab, uno["id"])["orden"]
    assert (orden["estado"], orden["medio_envio"]) == ("enviada", "portal") and orden["portal_cargada_en"]
    assert cuentas.cliente.post(f"/api/v1/ordenes/{uno['id']}/portal_cargado", headers=cab).status_code == 409
    assert "orden_compra.cargada_en_portal" in {f.accion for f in cuentas.auditoria(empresa)}


@pytest.mark.bd
def test_atraso_avisa_al_dueno_por_whatsapp(
    cuentas: Any, encolador: EncoladorFalso, trabajador: _TrabajadorConEnlace, whatsapp: WhatsAppSimulado
) -> None:
    empresa, cab, uno = _propuesta_pv1(cuentas, "Confirma Cinco", "confirma5@abasto.test")
    assert _config(cuentas, cab, canal="whatsapp").status_code == 200
    _enviar_por_correo(cuentas, cab, uno, encolador, trabajador)
    cuentas.ejecutar(
        "UPDATE abasto.orden_compra_linea SET fecha_esperada = current_date - 15 WHERE orden_compra_id = %(o)s", o=uno["id"]
    )
    _revisar(cuentas, cab)
    _revisar(cuentas, cab)
    atrasos = [m for m in whatsapp.leer(empresa) if "está atrasada" in m["texto"]]
    assert len(atrasos) == 1 and f"N° {uno['numero']}" in atrasos[0]["texto"]


@pytest.mark.bd
def test_rutas_publicas_no_piden_sesion_y_no_aceptan_campos_de_mas(cuentas: Any) -> None:
    token = "A" * 60 + "." + "B" * 43
    assert _publica(cuentas, "consultar", token).status_code == 404
    assert _publica(cuentas, "consultar", token, empresa_id=str(uuid4())).status_code == 422


@pytest.mark.bd
# Atada a la cabeza: desde c1e3a5b7d9f2 Premium trae el portal, y la copia de main lo esperaba no disponible en Premium.
@pytest.mark.cabeza_propia
@pytest.mark.usefixtures("sin_portal")
def test_portal_no_disponible_fuera_del_plan_corporativo(cuentas: Any, encolador: EncoladorFalso) -> None:
    empresa, cab, uno = _propuesta_pv1(cuentas, "Portal Sin Plan", "portalsp@abasto.test")
    r = _canal(cuentas, cab, uno["proveedor_id"], canal_pedido="portal", portal_url=PORTAL_PV1)
    assert r.status_code == 403 and r.json()["error"]["codigo"] == "FUNCION_NO_HABILITADA"
    lista = cuentas.cliente.get("/api/v1/proveedores", headers=cab).json()
    assert lista and not any(p["portal_disponible"] for p in lista)
    encabezados = ["Código proveedor", "Razón social", "Lead time", "Canal de pedido", "Portal B2B"]
    planilla = _xlsx(encabezados, [["PV1", "Proveedor Uno", 9, "portal", PORTAL_PV1]])
    assert not _subir(cuentas, cab, "proveedores", planilla)["aceptada"]
    # Un proveedor que quedó con portal (p. ej., al bajar de plan) no sale por portal: la OC queda aprobada y lo dice.
    cuentas.ejecutar(
        "UPDATE abasto.proveedor SET canal_pedido = 'portal', portal_url = %(u)s WHERE id = %(p)s",
        u=PORTAL_PV1,
        p=uno["proveedor_id"],
    )
    r = cuentas.cliente.post(f"/api/v1/abastin/propuestas/{uno['id']}/aprobar", json=DALE, headers=cab)
    assert r.status_code == 200 and r.json()["estado"] == "portal_no_disponible"
    assert "planes Premium y Corporativo" in r.json()["mensaje"] and encolador.llamadas == []
    _ = empresa


@pytest.mark.bd
def test_enlace_publico_con_limite_de_tasa_por_token_y_por_ip(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from uuid import uuid4  # noqa: PLC0415

    from abasto_api.autenticacion.tasa import LimitadorTasa  # noqa: PLC0415
    from abasto_api.claves import ClavesSolicitud  # noqa: PLC0415
    from abasto_api.compras import enlace_proveedor  # noqa: PLC0415
    from abasto_api.rutas import proveedor_publico  # noqa: PLC0415

    # Un token inventado no tiene contador propio (revisión #18): no pasa la firma y cuenta solo por IP.
    inventado = "a" * 43 + "." + "b" * 43
    assert {_publica(cuentas, "consultar", inventado).status_code for _ in range(21)} == {404}
    monkeypatch.setattr(cuentas.cliente.app.state, "limitador", LimitadorTasa())
    # Uno firmado (de una orden que no existe) sí cuenta por token: 20 y el 21 es 429.
    clave = enlace_proveedor.clave_de(cuentas.cliente.app.state.config.clave_enlaces_proveedor)
    token, _ = enlace_proveedor.emitir(clave, uuid4(), uuid4())
    estados = [_publica(cuentas, "consultar", token).status_code for _ in range(21)]
    assert estados == [404] * 20 + [429]
    r = _publica(cuentas, "consultar", token)
    assert r.status_code == 429 and int(r.headers["Retry-After"]) > 0
    monkeypatch.setattr(cuentas.cliente.app.state, "limitador", LimitadorTasa())
    # El tope por IP es la clave `tasa_enlace_proveedor_por_minuto` de la configuración: con 5, el sexto enlace distinto no pasa.
    base = ClavesSolicitud.por_defecto()
    claves = base.model_copy(update={"tasas": {**base.tasas, proveedor_publico.CLAVE_TASA_POR_IP: 5}})

    async def vigentes(_motor: object) -> ClavesSolicitud:
        return claves

    monkeypatch.setattr(cuentas.cliente.app.state.claves_solicitud, "vigentes", vigentes)
    otros = [_publica(cuentas, "consultar", f"{n}" * 43 + "." + "c" * 43).status_code for n in range(6)]
    assert otros == [404] * 5 + [429]


@pytest.mark.bd
def test_si_el_whatsapp_al_proveedor_falla_la_oc_sigue_aprobada_y_se_avisa(
    cuentas: Any, encolador: EncoladorFalso, whatsapp: WhatsAppSimulado, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Revisión 12-12-2026 #17: Meta rechaza el mensaje (número sin WhatsApp, plantilla no aprobada). Antes la OC quedaba
    `enviada`, su saldo contaba como en camino y la pantalla decía «se la mandé». Ahora sigue aprobada y la persona lo sabe."""
    _empresa, cab, uno = _propuesta_pv1(cuentas, "Confirma Falla", "confirma.falla@abasto.test", con_correo=False)
    assert _canal(cuentas, cab, uno["proveedor_id"], canal_pedido="whatsapp", whatsapp_pedidos=WSP_PV1).status_code == 200

    async def falla(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("Meta respondió 400")

    monkeypatch.setattr(WhatsAppSimulado, "enviar", falla)  # el canal se crea en cada petición
    r = cuentas.cliente.post(f"/api/v1/abastin/propuestas/{uno['id']}/aprobar", json=DALE, headers=cab)
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "falta_whatsapp" and "no salió" in r.json()["mensaje"], r.text
    orden = _orden(cuentas, cab, uno["id"])["orden"]
    assert orden["estado"] == "aprobada" and orden["medio_envio"] is None
