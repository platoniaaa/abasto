"""Decisiones del fundador del 18-11-2026: canales de Abasto por plan, tope de IA desde /plataforma y mensaje matutino.

- Gratis, prueba y «1 sucursal» aprueban solo en la app; Premium y Corporativo además por correo, WhatsApp o Teams (simulado).
  La API rechaza un canal no permitido con `FUNCION_NO_HABILITADA` y, si la empresa baja de plan, su canal vuelve a `app`.
- El tope mensual de IA de cada plan lo cambia el fundador en `/plataforma/topes_ia` (versión nueva del plan, auditada); al
  80 % y al 100 % avisa a los Administradores, y con el tope alcanzado Abasto no llama al modelo.
- El mensaje matutino resume lo que conviene pedir con números del motor, por el canal elegido y en la tarjeta de Inicio.
"""

import asyncio
from pathlib import Path
from typing import Any

import pytest
from cuentas.test_abastin import _eco
from cuentas.test_aprobacion_canal import RUTA, _config
from cuentas.test_ciclo_orden import _empresa
from cuentas.test_comprador_digital import _revisar

from abasto_api.bd import adaptador
from abasto_api.bd.adaptador import crear_motores
from abasto_api.canales.mensajeria import WhatsAppSimulado
from abasto_api.claves import ClavesPlataforma
from abasto_api.correo.opciones import OpcionesCorreo
from abasto_api.trabajos import abastin as trabajo_abastin

TOPES = "/api/v1/plataforma/topes_ia"


def _put_tope(cuentas: Any, cuerpo: dict[str, Any], cab: dict[str, str]) -> Any:
    """`PUT` con el `If-Match` de la revisión vigente del plan (lo que haría la web tras su GET)."""
    vigentes = cuentas.cliente.get(TOPES, headers=cab)
    revision = (
        next((t["revision"] for t in vigentes.json() if t["codigo"] == cuerpo["codigo"]), 1) if vigentes.status_code == 200 else 1
    )
    return cuentas.cliente.put(TOPES, json=cuerpo, headers={**cab, "If-Match": f'"{revision}"'})


@pytest.fixture
def whatsapp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> WhatsAppSimulado:
    carpeta = tmp_path / "whatsapp"
    monkeypatch.setenv("ABASTO_WHATSAPP_DIR", str(carpeta))
    return WhatsAppSimulado(carpeta)


@pytest.fixture(autouse=True)
def _sin_cliente(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    yield
    cuentas.cliente.app.state.cliente_claude = None


@pytest.mark.bd
@pytest.mark.parametrize("plan", ["gratis", "prueba", "una_sucursal"])
def test_planes_sin_canales_aprueban_solo_en_la_app(cuentas: Any, plan: str) -> None:
    empresa, cab = _empresa(cuentas, f"Canal Plan {plan}", f"canal.plan.{plan}@abasto.test")
    cuentas.cambiar_plan(empresa, plan)
    config = cuentas.cliente.get(RUTA, headers=cab).json()
    assert (config["canal"], config["canales_permitidos"]) == ("app", ["app"])
    for canal in ("correo", "whatsapp", "teams"):
        r = _config(cuentas, cab, canal=canal)
        assert r.status_code == 403, r.text
        assert r.json()["error"]["codigo"] == "FUNCION_NO_HABILITADA"
    assert _config(cuentas, cab, canal="app", hora=8).status_code == 200


@pytest.mark.bd
@pytest.mark.parametrize("plan", ["pago", "corporativo"])
def test_premium_y_corporativo_eligen_whatsapp_o_teams(cuentas: Any, plan: str) -> None:
    empresa, cab = _empresa(cuentas, f"Canal Pago {plan}", f"canal.pago.{plan}@abasto.test")
    cuentas.cambiar_plan(empresa, plan)
    assert cuentas.cliente.get(RUTA, headers=cab).json()["canales_permitidos"] == ["app", "correo", "whatsapp", "teams"]
    r = _config(cuentas, cab, canal="teams")
    assert r.status_code == 200 and r.json()["canal"] == "teams"
    assert _config(cuentas, cab, canal="whatsapp").json()["canal"] == "whatsapp"


@pytest.mark.bd
def test_al_bajar_de_plan_el_canal_vuelve_a_la_app(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:
    empresa, cab = _empresa(cuentas, "Canal Baja", "canal.baja@abasto.test")
    cuentas.cambiar_plan(empresa, "pago")
    assert _config(cuentas, cab, canal="teams").status_code == 200
    _revisar(cuentas, cab)
    teams = whatsapp.leer(empresa)
    assert teams and {m["canal"] for m in teams} == {"teams"}
    cuentas.cambiar_plan(empresa, "gratis")
    assert cuentas.cliente.get(RUTA, headers=cab).json()["canal"] == "app"
    antes = len(whatsapp.leer(empresa))
    _revisar(cuentas, cab)
    assert len(whatsapp.leer(empresa)) == antes  # ya no sale nada por Teams
    # Con el plan de vuelta, su elección guardada rige otra vez.
    cuentas.cambiar_plan(empresa, "pago")
    assert cuentas.cliente.get(RUTA, headers=cab).json()["canal"] == "teams"


@pytest.mark.bd
def test_tope_de_ia_desde_plataforma_con_permisos_y_auditoria(cuentas: Any) -> None:
    fundador = cuentas.persona("fundador.topes@abasto.test", "Fundador", super_admin=True)
    cab_f = cuentas.cabeceras(fundador)
    empresa, cab = _empresa(cuentas, "Tope Plataforma", "tope.plataforma@abasto.test")
    cuentas.cambiar_plan(empresa, "una_sucursal")
    # Una persona de empresa no ve ni cambia los topes.
    assert cuentas.cliente.get(TOPES, headers=cab).status_code == 403
    cuerpo = {"codigo": "una_sucursal", "ia_tope_mensual_usd": 0.05, "motivo": "Prueba del tope"}
    assert _put_tope(cuentas, cuerpo, cab).status_code == 403
    topes = {t["codigo"]: t["ia_tope_mensual_usd"] for t in cuentas.cliente.get(TOPES, headers=cab_f).json()}
    assert set(topes) == {"prueba", "gratis", "una_sucursal", "pago", "corporativo"}
    original = topes["una_sucursal"]
    try:
        assert _put_tope(cuentas, cuerpo | {"ia_tope_mensual_usd": -1}, cab_f).status_code == 422
        assert cuentas.cliente.put(TOPES, json=cuerpo, headers={**cab_f, "If-Match": '"999"'}).status_code == 412
        r = _put_tope(cuentas, cuerpo, cab_f)
        assert r.status_code == 200, r.text
        assert {t["codigo"]: t["ia_tope_mensual_usd"] for t in r.json()}["una_sucursal"] == 0.05
        assert cuentas.valor("SELECT count(*) FROM abasto.auditoria WHERE accion = 'plan.tope_ia_cambiado'") >= 1
        # Rige desde la consulta siguiente de la empresa del plan.
        assert cuentas.cliente.get("/api/v1/abastin/estado", headers=cab).json()["uso"]["tope_usd"] == 0.05
        eco = _eco(cuentas)
        cuentas.ejecutar(
            "INSERT INTO abasto.consumo_ia (empresa_id, funcion, modelo, tokens_entrada, tokens_salida, costo_usd_estimado) "
            "VALUES (%(e)s, 'asesor', 'claude-opus-5-5', 0, 0, 0.05)",
            e=empresa,
        )
        r = cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "¿Qué compro?"}, headers=cab)
        assert r.json()["tope_alcanzado"] is True and "tope de Abasto" in r.json()["texto"]
        assert eco.llamadas == []
    finally:
        _put_tope(cuentas, cuerpo | {"ia_tope_mensual_usd": original, "motivo": "Vuelve"}, cab_f)


# Atada a la cabeza: cuenta con el tope de IA de Gratis, que la siembra del 25-11-2026 cambió de 2 a 5 USD.
@pytest.mark.cabeza_propia
@pytest.mark.bd
def test_avisa_al_80_y_al_100_por_ciento_una_vez(cuentas: Any) -> None:
    cuentas.fijar_tope_ia_de_gratis("2.00")  # la prueba se escribió con el tope de 2 USD (hoy Gratis tiene 5)
    admin = cuentas.persona("tope.avisos@abasto.test")
    empresa = cuentas.empresa(admin, "Tope Avisos")  # Gratis: 2 USD
    cab = cuentas.cabeceras(admin, empresa)
    otro = cuentas.persona("tope.avisos.otro@abasto.test")
    cuentas.miembro(empresa, otro, "administrador")
    _eco(cuentas)  # cada respuesta cuesta 0,0175 USD
    avisos = "SELECT evento FROM abasto.notificacion WHERE usuario_id = %(u)s AND evento LIKE 'ia.tope%%' ORDER BY creado_en"
    gasto = "INSERT INTO abasto.consumo_ia (empresa_id, funcion, modelo, tokens_entrada, tokens_salida, costo_usd_estimado) "
    cuentas.ejecutar(gasto + "VALUES (%(e)s, 'asesor', 'm', 0, 0, 1.59)", e=empresa)
    assert cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "Hola"}, headers=cab).status_code == 200
    assert [f[0] for f in cuentas.filas(avisos, u=otro.usuario_id)] == ["ia.tope_cercano"]
    cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "Otra"}, headers=cab)
    assert [f[0] for f in cuentas.filas(avisos, u=otro.usuario_id)] == ["ia.tope_cercano"]  # una vez
    cuentas.ejecutar(gasto + "VALUES (%(e)s, 'asesor', 'm', 0, 0, 0.37)", e=empresa)
    cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "Última"}, headers=cab)
    assert [f[0] for f in cuentas.filas(avisos, u=otro.usuario_id)] == ["ia.tope_cercano", "ia.tope_alcanzado"]
    # Ya alcanzado: no llama al modelo y lo explica.
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "¿Y ahora?"}, headers=cab).json()
    assert r["tope_alcanzado"] is True and "Premium" in r["texto"]


@pytest.mark.bd
def test_tarjeta_matutina_con_numeros_del_motor_y_aislada(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Matutino App", "matutino.app@abasto.test")
    vacia = cuentas.cliente.get("/api/v1/abastin/matutino", headers=cab).json()
    assert vacia["ordenes"] == 0 and "no hace falta pedir" in vacia["texto"]
    _revisar(cuentas, cab)
    bandeja = cuentas.cliente.get("/api/v1/abastin/propuestas", headers=cab).json()["propuestas"]
    m = cuentas.cliente.get("/api/v1/abastin/matutino", headers=cab).json()
    assert m["ordenes"] == len(bandeja) == 2
    assert m["total_clp"] == sum(p["monto_total_clp"] for p in bandeja)
    lineas = {(linea["codigo"], linea["cantidad"]) for p in bandeja for linea in p["lineas"]}
    assert {(d["codigo"], d["cantidad"]) for d in m["destacados"]} <= lineas
    assert m["destacados"][0]["riesgo_de_quiebre"] is True  # B1 sin stock va primero
    assert "Nada se envía sin tu «dale»" in m["texto"] and m["canal"] == "app"
    # Otra empresa ve solo lo suyo.
    _, cab_otra = _empresa(cuentas, "Matutino Otra", "matutino.otra@abasto.test")
    assert cuentas.cliente.get("/api/v1/abastin/matutino", headers=cab_otra).json()["ordenes"] == 0
    # Sin sesión no hay tarjeta.
    assert cuentas.cliente.get("/api/v1/abastin/matutino").status_code == 401


def _revision_diaria(cuentas: Any, carpeta: Path) -> dict[str, int]:
    opciones = OpcionesCorreo("local", carpeta, "http://localhost:3000", "abastin@abasto.test", None)

    async def correr() -> dict[str, int]:
        motores = crear_motores(cuentas.config, ClavesPlataforma.por_defecto())
        try:
            return await trabajo_abastin.revisar_empresas(motores.trabajador, "prueba", opciones)
        finally:
            await motores.api.dispose()
            await motores.trabajador.dispose()

    with asyncio.Runner(loop_factory=adaptador.fabrica_de_bucle) as ejecutor:
        return ejecutor.run(correr())


@pytest.mark.bd
def test_mensaje_matutino_por_whatsapp_a_su_hora(cuentas: Any, whatsapp: WhatsAppSimulado, tmp_path: Path) -> None:
    empresa, cab = _empresa(cuentas, "Matutino WhatsApp", "matutino.wa@abasto.test")
    solo_app, cab_app = _empresa(cuentas, "Matutino Gratis", "matutino.gratis@abasto.test")
    cuentas.cambiar_plan(empresa, "pago")
    assert _config(cuentas, cab, canal="whatsapp", hora=0).status_code == 200
    assert _config(cuentas, cab_app, hora=0).status_code == 200
    assert _revision_diaria(cuentas, tmp_path / "buzon")["fallidas"] == 0
    matutinos = [m for m in whatsapp.leer(empresa) if "Buenos días" in m["texto"]]
    assert len(matutinos) == 1
    (mensaje,) = matutinos
    # Abasto como compañero (05 RF-ABA-152): pregunta por cada orden en vez de solo informar.
    assert "Tengo 2 órdenes listas para tu respuesta" in mensaje["texto"] and mensaje["enlace"].endswith("/abastin")
    tarjeta = cuentas.cliente.get("/api/v1/abastin/matutino", headers=cab).json()
    assert len(tarjeta["preguntas"]) == 2 and all(p["puede_aprobar"] for p in tarjeta["preguntas"])
    assert all(p["texto"] in mensaje["texto"] for p in tarjeta["preguntas"])
    # Un solo mensaje de la mañana (05 RF-ABA-153): las preguntas no salen además sueltas con botones; cada una dice cómo
    # responderla por escrito con el número de la OC.
    assert [m for m in whatsapp.leer(empresa) if "Si respondes «dale»" in m["texto"]] == []
    assert all(f"Responde «dale {p['numero']}»" in mensaje["texto"] for p in tarjeta["preguntas"])
    # Nada se aprobó ni salió al proveedor con el mensaje.
    assert (
        cuentas.valor("SELECT count(*) FROM abasto.orden_compra WHERE empresa_id = %(e)s AND estado = 'enviada'", e=empresa) == 0
    )
    # La empresa en Gratis no recibe nada por WhatsApp: tiene su tarjeta en Inicio.
    assert whatsapp.leer(solo_app) == []
    assert cuentas.cliente.get("/api/v1/abastin/matutino", headers=cab_app).json()["ordenes"] == 2
