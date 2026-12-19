"""Abasto por HTTP con un cliente falso de Claude: sin clave, herramientas de solo lectura y aislamiento entre empresas."""

import asyncio
import concurrent.futures
import contextlib
import functools
import json
import logging
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import httpx
import pytest
from cuentas.test_flujo_compra import _calcular, _empresa_con_datos
from sqlalchemy import text

from abasto_api.abastin import conversaciones, herramientas, ia, precios
from abasto_api.abastin.ia import Llamada, Pedido, Turno
from abasto_api.adaptadores.claude.conversacion import MODELO
from abasto_api.adaptadores.gemini import conversacion as gemini
from abasto_api.adaptadores.gemini.conversacion import ProveedorGemini
from abasto_api.compras import cargas_previas

PREGUNTA = {"texto": "¿Qué compro?"}


@dataclass
class _Mensajes:
    """Pide una herramienta en la primera vuelta y en la segunda responde con lo que recibió."""

    herramienta: str
    entrada: dict[str, Any]
    llamadas: list[dict[str, Any]] = field(default_factory=list)

    async def create(self, **parametros: Any) -> Any:
        self.llamadas.append(parametros)
        if len(self.llamadas) == 1:
            bloque = SimpleNamespace(type="tool_use", id="t1", name=self.herramienta, input=self.entrada)
            return SimpleNamespace(stop_reason="tool_use", content=[bloque])
        resultado = parametros["messages"][-1]["content"][0]["content"]
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=resultado)])


def _falso(cuentas: Any, herramienta: str, entrada: dict[str, Any] | None = None) -> _Mensajes:
    mensajes = _Mensajes(herramienta, entrada or {})
    cuentas.cliente.app.state.cliente_claude = SimpleNamespace(messages=mensajes)
    return mensajes


@pytest.fixture(autouse=True)
def _sin_cliente(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    for variable in (
        "ANTHROPIC_API_KEY",
        "GEMINI_API_KEY",
        "ABASTO_IA_PROVEEDOR",
        "ABASTO_IA_MODELO",
        "ABASTO_GEMINI_MODO",
        "ABASTO_GEMINI_EMPRESAS_SIMULADAS",
    ):
        monkeypatch.delenv(variable, raising=False)
    yield
    cuentas.cliente.app.state.cliente_claude = None
    cuentas.cliente.app.state.proveedor_ia = None


@pytest.fixture(autouse=True)
def _tope_de_dos_dolares(cuentas: Any) -> None:
    """Estas pruebas cuentan con el tope de 2 USD de Gratis; desde el 25-11-2026 es 5 USD (ajustable): se fija 2 aquí."""
    cuentas.fijar_tope_ia_de_gratis("2.00")


@pytest.mark.bd
def test_sin_clave_avisa_y_no_falla(cuentas: Any) -> None:
    cab = _empresa_con_datos(cuentas, "Sin Clave", "sinclave@abasto.test")
    assert cuentas.cliente.get("/api/v1/abastin/estado", headers=cab).json()["disponible"] is False
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=cab)
    assert r.status_code == 200
    assert r.json()["disponible"] is False
    assert "no está disponible" in r.json()["texto"]
    assert not any(t in r.json()["texto"] for t in ("ANTHROPIC", "API_KEY", "Claude"))


@pytest.mark.bd
def test_usa_el_modelo_y_los_numeros_del_motor(cuentas: Any) -> None:
    cab = _empresa_con_datos(cuentas, "Con Claude", "conclaude@abasto.test")
    _calcular(cuentas, cab)
    sugerencia = cuentas.cliente.get("/api/v1/sugerencias", headers=cab).json()["sugerencias"][0]
    mensajes = _falso(cuentas, "explicar_producto", {"busqueda": "A1"})
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=cab)
    assert r.status_code == 200, r.text
    assert r.json()["herramientas"] == ["explicar_producto"]
    assert mensajes.llamadas[0]["model"] == MODELO == "claude-sonnet-5-5"
    explicado = json.loads(r.json()["texto"])
    assert explicado["corrida_id"] and explicado["fecha_datos"]
    resultado = explicado["productos"][0]
    assert resultado["cantidad_a_comprar"] == sugerencia["cantidad_final"]
    assert resultado["pasos_del_calculo"] == sugerencia["explicacion"]


@pytest.mark.bd
def test_una_empresa_no_ve_lo_de_otra(cuentas: Any) -> None:
    uno = _empresa_con_datos(cuentas, "Abasto Uno", "abauno@abasto.test")
    _calcular(cuentas, uno)
    assert cuentas.cliente.post("/api/v1/ordenes", headers=uno).status_code == 200
    otra = _empresa_con_datos(cuentas, "Abasto Dos", "abados@abasto.test")
    _falso(cuentas, "ver_ordenes")
    texto = cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=otra).json()["texto"]
    assert json.loads(texto) == {"total": 0, "hay_mas": False, "ordenes": []}
    _falso(cuentas, "ver_sugerencias")
    texto = cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=otra).json()["texto"]
    assert "error" in json.loads(texto)


@pytest.mark.anyio
async def test_una_herramienta_desconocida_no_ejecuta_nada() -> None:
    class Sesion:
        async def execute(self, sentencia: Any) -> None:
            assert str(sentencia) == str(text("SET TRANSACTION READ ONLY"))

    assert "error" in await herramientas.ejecutar(Sesion(), "borrar_todo", {})  # type: ignore[arg-type]


@pytest.mark.bd
def test_el_arranque_guarda_lo_confirmado_por_empresa(cuentas: Any) -> None:
    uno = _empresa_con_datos(cuentas, "Arranque Uno", "arruno@abasto.test")
    otra = _empresa_con_datos(cuentas, "Arranque Dos", "arrdos@abasto.test")
    assert cuentas.cliente.get("/api/v1/onboarding", headers=uno).json() == {
        "estado": "no_iniciado",
        "respuestas": {},
        "revision": 1,
    }
    cuerpo = {"codigo": "OB02", "valor": {"dolor_principal": "quiebres"}}
    r = cuentas.cliente.put("/api/v1/onboarding/respuestas", json=cuerpo, headers={**uno, "If-Match": '"1"'})
    assert r.status_code == 204, r.text
    malo = {"codigo": "OB99", "valor": {}}
    assert cuentas.cliente.put("/api/v1/onboarding/respuestas", json=malo, headers={**uno, "If-Match": '"2"'}).status_code == 422
    assert cuentas.cliente.post("/api/v1/onboarding/completar", headers=uno).status_code == 204
    vista = cuentas.cliente.get("/api/v1/onboarding", headers=uno).json()
    assert vista["estado"] == "completado"
    assert vista["respuestas"] == {"OB02": {"dolor_principal": "quiebres"}}
    assert cuentas.cliente.get("/api/v1/onboarding", headers=otra).json()["respuestas"] == {}


@pytest.mark.bd
def test_el_tablero_cuadra_con_las_sugerencias(cuentas: Any) -> None:
    cab = _empresa_con_datos(cuentas, "Tablero", "tablero@abasto.test")
    _calcular(cuentas, cab)
    sugerencias = cuentas.cliente.get("/api/v1/sugerencias", headers=cab).json()["sugerencias"]
    tablero = cuentas.cliente.get("/api/v1/indicadores/tablero", headers=cab).json()
    esperado = sum(s["cantidad_final"] * (s["costo_unitario_clp"] or 0) for s in sugerencias)
    assert tablero["semaforo"]["compra"] == pytest.approx(esperado)
    assert tablero["semaforo"]["total"] == len(sugerencias)
    detalle = cuentas.cliente.get(f"/api/v1/sugerencias/{sugerencias[0]['id']}", headers=cab).json()
    assert detalle["sugerencia"]["codigo"] == "A1"
    assert detalle["ventas"]


@dataclass
class _Eco:
    """Responde siempre con texto y con un uso conocido: 1.000 tokens de entrada y 500 de salida."""

    llamadas: list[dict[str, Any]] = field(default_factory=list)

    async def create(self, **parametros: Any) -> Any:
        self.llamadas.append(parametros)
        uso = SimpleNamespace(input_tokens=1000, output_tokens=500, cache_read_input_tokens=0, cache_creation_input_tokens=0)
        texto = f"Respuesta {len(self.llamadas)}"
        return SimpleNamespace(
            stop_reason="end_turn", content=[SimpleNamespace(type="text", text=texto)], usage=uso, model=MODELO
        )


def _eco(cuentas: Any) -> _Eco:
    eco = _Eco()
    cuentas.cliente.app.state.cliente_claude = SimpleNamespace(messages=eco)
    return eco


# Atada a la cabeza: cuenta con el tope de IA de Gratis, que la siembra del 25-11-2026 cambió de 2 a 5 USD.
@pytest.mark.cabeza_propia
@pytest.mark.bd
def test_guarda_la_conversacion_y_sigue_con_su_historia(cuentas: Any) -> None:
    cab = _empresa_con_datos(cuentas, "Conversa", "conversa@abasto.test")
    eco = _eco(cuentas)
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "¿Qué compro hoy?"}, headers=cab)
    assert r.status_code == 200, r.text
    conversacion = r.json()["conversacion_id"]
    r = cuentas.cliente.post(
        "/api/v1/abastin/mensajes", json={"texto": "¿Y mañana?", "conversacion_id": conversacion}, headers=cab
    )
    assert r.json()["texto"] == "Respuesta 2"
    # La segunda llamada lleva la historia guardada, no la que mande el navegador.
    assert [m["content"] for m in eco.llamadas[1]["messages"]] == ["¿Qué compro hoy?", "Respuesta 1", "¿Y mañana?"]
    lista = cuentas.cliente.get("/api/v1/abastin/conversaciones", headers=cab).json()
    assert [(c["id"], c["titulo"], c["mensajes"]) for c in lista] == [(conversacion, "¿Qué compro hoy?", 4)]
    detalle = cuentas.cliente.get(f"/api/v1/abastin/conversaciones/{conversacion}", headers=cab).json()
    assert [(m["rol"], m["texto"]) for m in detalle["mensajes"]][-1] == ("abastin", "Respuesta 2")
    # Dos llamadas al modelo, cada una con su costo: el modelo no está en la tabla de precios y se usa el más caro
    # ($5 y $25 por millón).
    consumos = cuentas.filas("SELECT tokens_entrada, tokens_salida, costo_usd_estimado FROM abasto.consumo_ia ORDER BY instante")
    assert [(e, s, float(c)) for e, s, c in consumos] == [(1000, 500, 0.0175), (1000, 500, 0.0175)]
    uso = cuentas.cliente.get("/api/v1/abastin/estado", headers=cab).json()["uso"]
    assert (uso["usado_usd"], uso["tope_usd"], uso["alcanzado"]) == (0.035, 2.0, False)


@pytest.mark.bd
def test_las_conversaciones_son_personales_y_de_cada_empresa(cuentas: Any) -> None:
    admin = cuentas.persona("conv.admin@abasto.test")
    empresa = cuentas.empresa(admin, "Conversaciones")
    cab = cuentas.cabeceras(admin, empresa)
    _eco(cuentas)
    conversacion = cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "Hola"}, headers=cab).json()["conversacion_id"]
    colega = cuentas.persona("conv.colega@abasto.test")
    cuentas.miembro(empresa, colega, "comprador")
    cab_colega = cuentas.cabeceras(colega, empresa)
    assert cuentas.cliente.get("/api/v1/abastin/conversaciones", headers=cab_colega).json() == []
    assert cuentas.cliente.get(f"/api/v1/abastin/conversaciones/{conversacion}", headers=cab_colega).status_code == 404
    seguir = {"texto": "Sigo yo", "conversacion_id": conversacion}
    assert cuentas.cliente.post("/api/v1/abastin/mensajes", json=seguir, headers=cab_colega).status_code == 404
    otra = _empresa_con_datos(cuentas, "Conversaciones Dos", "conv.otra@abasto.test")
    assert cuentas.cliente.get(f"/api/v1/abastin/conversaciones/{conversacion}", headers=otra).status_code == 404
    assert cuentas.cliente.get("/api/v1/abastin/conversaciones", headers=otra).json() == []


# Atada a la cabeza: cuenta con el tope de IA de Gratis, que la siembra del 25-11-2026 cambió de 2 a 5 USD.
@pytest.mark.cabeza_propia
@pytest.mark.bd
def test_con_el_tope_del_plan_alcanzado_no_llama_al_modelo(cuentas: Any) -> None:
    admin = cuentas.persona("tope@abasto.test")
    empresa = cuentas.empresa(admin, "Tope")
    cab = cuentas.cabeceras(admin, empresa)
    eco = _eco(cuentas)
    # El plan Gratis tiene un tope de 2 USD al mes (00 §7.2); este consumo lo alcanza.
    cuentas.ejecutar(
        "INSERT INTO abasto.consumo_ia (empresa_id, funcion, modelo, tokens_entrada, tokens_salida, costo_usd_estimado) "
        "VALUES (%(e)s, 'asesor', 'claude-opus-5-5', 0, 0, 2)",
        e=empresa,
    )
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "¿Qué compro?"}, headers=cab)
    assert r.status_code == 200
    assert r.json()["tope_alcanzado"] is True and "tope de Abasto" in r.json()["texto"]
    assert eco.llamadas == []
    assert cuentas.cliente.get("/api/v1/abastin/conversaciones", headers=cab).json() == []
    # Otra empresa tiene su propio tope.
    otra = _empresa_con_datos(cuentas, "Sin Tope", "sintope@abasto.test")
    assert (
        cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "Hola"}, headers=otra).json()["tope_alcanzado"] is False
    )
    assert len(eco.llamadas) == 1


# Atada a la cabeza: cuenta con el tope de IA de Gratis, que la siembra del 25-11-2026 cambió de 2 a 5 USD.
@pytest.mark.cabeza_propia
@pytest.mark.bd
def test_la_reserva_del_tope_frena_las_preguntas_en_paralelo(cuentas: Any) -> None:
    """Con 1 USD usado de 2, una pregunta en curso (0,95 apartado) deja sin espacio a la siguiente hasta que termina."""

    admin = cuentas.persona("reserva@abasto.test")
    empresa = cuentas.empresa(admin, "Reserva")
    cab = cuentas.cabeceras(admin, empresa)
    eco = _eco(cuentas)
    cuentas.ejecutar(
        "INSERT INTO abasto.consumo_ia (empresa_id, funcion, modelo, tokens_entrada, tokens_salida, costo_usd_estimado) "
        "VALUES (%(e)s, 'asesor', 'claude-opus-5-5', 0, 0, 1)",
        e=empresa,
    )
    # La reserva vive en la base (`reserva_ia`): la ve cualquier copia de la API. Una vencida no cuenta.
    cuentas.ejecutar(
        "INSERT INTO abasto.reserva_ia (empresa_id, monto_usd, creado_en, vence_en) "
        "VALUES (%(e)s, 0.95, now() - interval '1 hour', now() - interval '1 minute')",
        e=empresa,
    )
    cuentas.ejecutar(
        "INSERT INTO abasto.reserva_ia (empresa_id, monto_usd, vence_en) VALUES (%(e)s, 0.95, now() + interval '5 minutes')",
        e=empresa,
    )
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=cab)
    # No es el tope del mes: cabe apenas termine la otra. No bloquea, no avisa a los Administradores y no guarda la pregunta.
    assert r.json()["tope_alcanzado"] is False and r.json()["sin_cupo"] == "en_curso" and eco.llamadas == []
    assert r.json()["uso"]["alcanzado"] is False and "otra pregunta" in r.json()["texto"]
    assert cuentas.cliente.get("/api/v1/abastin/conversaciones", headers=cab).json() == []
    assert cuentas.fila("SELECT count(*) FROM abasto.notificacion WHERE empresa_id = %(e)s", e=empresa) == (0,)
    cuentas.ejecutar("DELETE FROM abasto.reserva_ia WHERE empresa_id = %(e)s AND vence_en > now()", e=empresa)
    assert cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=cab).json()["tope_alcanzado"] is False
    assert len(eco.llamadas) == 1
    assert cuentas.fila("SELECT count(*) FROM abasto.reserva_ia WHERE empresa_id = %(e)s", e=empresa) == (0,)


@pytest.mark.bd
def test_preguntar_cuenta_el_limite_de_tasa_por_persona(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from abasto_api.claves import ClavesSolicitud  # noqa: PLC0415

    admin = cuentas.persona("tasa-abastin@abasto.test")
    empresa = cuentas.empresa(admin, "Tasa Abasto")
    cab = cuentas.cabeceras(admin, empresa)
    _eco(cuentas)
    claves = ClavesSolicitud.por_defecto().con_valores({"tasa_abastin_por_minuto": 1})

    async def vigentes(_motor: Any) -> ClavesSolicitud:
        return claves

    monkeypatch.setattr(cuentas.cliente.app.state.claves_solicitud, "vigentes", vigentes)
    assert cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=cab).status_code == 200
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=cab)
    assert r.status_code == 429 and r.json()["error"]["codigo"] == "DEMASIADAS_SOLICITUDES"


def _gemini(cuentas: Any, *respuestas: httpx.Response) -> list[httpx.Request]:
    """Gemini contra un transporte falso: responde en orden y repite la última."""
    pedidas: list[httpx.Request] = []

    def responder(peticion: httpx.Request) -> httpx.Response:
        pedidas.append(peticion)
        elegida = respuestas[min(len(pedidas), len(respuestas)) - 1]
        return httpx.Response(elegida.status_code, content=elegida.content)

    cuentas.cliente.app.state.proveedor_ia = ProveedorGemini("clave-falsa", transporte=httpx.MockTransport(responder))
    return pedidas


def _de_gemini(parte: dict[str, Any], modelo: str = "gemini-3.8-flash") -> httpx.Response:
    uso = {"promptTokenCount": 1_000_000, "candidatesTokenCount": 60_000, "thoughtsTokenCount": 40_000}
    candidato = {"content": {"role": "model", "parts": [parte]}, "finishReason": "STOP"}
    return httpx.Response(200, json={"candidates": [candidato], "usageMetadata": uso, "modelVersion": modelo})


# Atada a la cabeza: cuenta con el tope de IA de Gratis, que la siembra del 25-11-2026 cambió de 2 a 5 USD.
@pytest.mark.cabeza_propia
@pytest.mark.bd
def test_gemini_cuenta_su_precio_y_respeta_el_tope(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    admin = cuentas.persona("gemini.tope@abasto.test")
    cab = cuentas.cabeceras(admin, cuentas.empresa(admin, "Gemini Tope"))
    fijo = precios.PRECIOS["gemini-3.8-flash"][0][1]
    monkeypatch.setitem(precios.PRECIOS, "gemini-3.8-flash", ((date(2026, 1, 1), fijo),))
    pedidas = _gemini(cuentas, _de_gemini({"text": "Hola"}))
    for _ in range(2):  # 0,75 + 0,375 USD cada una; el plan Gratis tiene 2 USD
        r = cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "Hola"}, headers=cab)
        assert r.status_code == 200 and r.json()["tope_alcanzado"] is False, r.text
    assert r.json()["uso"]["usado_usd"] == 2.25
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "Hola"}, headers=cab)
    assert r.json()["tope_alcanzado"] is True and len(pedidas) == 2
    assert cuentas.filas("SELECT DISTINCT modelo, costo_usd_estimado FROM abasto.consumo_ia") == [
        ("gemini-3.8-flash", Decimal("1.125000"))
    ]


@pytest.mark.bd
def test_un_modelo_que_responde_sin_precio_se_cobra_al_mas_caro(cuentas: Any) -> None:
    admin = cuentas.persona("gemini.precio@abasto.test")
    cab = cuentas.cabeceras(admin, cuentas.empresa(admin, "Gemini Sin Precio"))
    _gemini(cuentas, _de_gemini({"text": "Hola"}, "gemini-sin-precio"))
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "Hola"}, headers=cab)
    assert r.json()["uso"]["usado_usd"] == 7.5  # 5 de entrada y 25 de salida por millón


@pytest.mark.bd
def test_con_gemini_las_herramientas_ven_solo_su_empresa_y_la_falla_cobra_lo_respondido(cuentas: Any) -> None:
    uno = _empresa_con_datos(cuentas, "Gemini Uno", "gemuno@abasto.test")
    _calcular(cuentas, uno)
    assert cuentas.cliente.post("/api/v1/ordenes", headers=uno).status_code == 200
    otra = _empresa_con_datos(cuentas, "Gemini Dos", "gemdos@abasto.test")
    pedidas = _gemini(cuentas, _de_gemini({"functionCall": {"id": "f1", "name": "ver_ordenes", "args": {}}}), httpx.Response(503))
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=otra)
    assert r.status_code == 200 and r.json()["disponible"] is False and "503" not in r.text
    devuelto = json.loads(pedidas[1].content)["contents"][-1]["parts"][0]["functionResponse"]["response"]
    assert devuelto == {"result": {"total": 0, "hay_mas": False, "ordenes": []}}
    assert cuentas.cliente.get("/api/v1/abastin/estado", headers=otra).json()["uso"]["usado_usd"] > 0
    assert cuentas.cliente.get("/api/v1/abastin/estado", headers=uno).json()["uso"]["usado_usd"] == 0
    assert cuentas.fila("SELECT count(*) FROM abasto.reserva_ia WHERE vence_en > now()") == (0,)


def _consumo(cuentas: Any, empresa: Any) -> list[tuple[int, int]]:
    filas = cuentas.filas(
        "SELECT tokens_entrada, tokens_salida FROM abasto.consumo_ia WHERE empresa_id = %(e)s ORDER BY instante", e=empresa
    )
    return [(e, s) for e, s in filas]


def _google_real(cuentas: Any, monkeypatch: pytest.MonkeyPatch, modo: str, empresas: str) -> list[httpx.Request]:
    """El camino de producción completo (variables → `proveedores.crear` → adaptador), con Google reemplazado en el transporte."""
    pedidas: list[httpx.Request] = []

    def responder(peticion: httpx.Request) -> httpx.Response:
        pedidas.append(peticion)
        return _de_gemini({"text": "Hola"})

    fabrica = functools.partial(ProveedorGemini, transporte=httpx.MockTransport(responder))
    monkeypatch.setattr(gemini, "ProveedorGemini", fabrica)
    monkeypatch.setattr(precios, "precio_de", lambda *_: dict.fromkeys(precios.TIPOS, 0.001))
    for nombre, valor in {
        "ABASTO_AMBIENTE": "produccion",
        "ABASTO_IA_PROVEEDOR": "gemini",
        "GEMINI_API_KEY": "clave-falsa",
        "ABASTO_GEMINI_MODO": modo,
        "ABASTO_GEMINI_EMPRESAS_SIMULADAS": empresas,
    }.items():
        monkeypatch.setenv(nombre, valor)
    cuentas.cliente.app.state.proveedor_ia = None
    return pedidas


def _preguntar(cuentas: Any, cab: Any, texto: str, conversacion: str | None = None, **extra: Any) -> httpx.Response:
    cuerpo = {"texto": texto, "conversacion_id": conversacion} | extra
    respuesta: httpx.Response = cuentas.cliente.post("/api/v1/abastin/mensajes", json=cuerpo, headers=cab)
    return respuesta


@pytest.mark.bd
def test_solo_simulados_deja_usar_gemini_solo_a_las_empresas_de_la_lista(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    # La misma persona en las dos empresas: lo que decide es la empresa de la sesión.
    admin = cuentas.persona("simulados@abasto.test")
    ensayo = cuentas.empresa(admin, "Ensayo")
    real = cuentas.empresa(cuentas.persona("simulados.real@abasto.test"), "Cliente Real")
    cuentas.miembro(real, admin, "administrador")
    cab_ensayo, cab_real = cuentas.cabeceras(admin, ensayo), cuentas.cabeceras(admin, real)
    # La empresa real tiene una conversación de antes, con otro proveedor.
    _eco(cuentas)
    previa = _preguntar(cuentas, cab_real, "dato-confidencial-real").json()["conversacion_id"]
    cuentas.cliente.app.state.cliente_claude = None
    pedidas = _google_real(cuentas, monkeypatch, "solo_simulados", f" {str(ensayo).upper()} ")

    for conversacion in (None, previa):
        r = _preguntar(cuentas, cab_real, "otro-dato-real", conversacion)
        assert r.status_code == 200 and r.json()["disponible"] is False and "no está disponible" in r.json()["texto"]
        assert not any(t in r.text.lower() for t in ("gemini", "simulad", "google"))
    assert cuentas.cliente.get("/api/v1/abastin/estado", headers=cab_real).json()["disponible"] is False
    # Decir otra empresa en el cuerpo, la consulta o una cabecera no cambia la de la sesión.
    _preguntar(cuentas, cab_real, "otro-dato-real", empresa_id=str(ensayo))
    cuentas.cliente.post(
        f"/api/v1/abastin/mensajes?empresa_id={ensayo}",
        json={"texto": "otro-dato-real"},
        headers={**cab_real, "X-Empresa-Id": str(ensayo)},
    )
    assert pedidas == []

    # Desde la empresa de la lista no se puede seguir la conversación de la otra: nada sale.
    assert _preguntar(cuentas, cab_ensayo, "sigo", previa).status_code == 404 and pedidas == []
    assert cuentas.cliente.get("/api/v1/abastin/estado", headers=cab_ensayo).json()["disponible"] is True
    r = _preguntar(cuentas, cab_ensayo, "pregunta inventada")
    assert r.status_code == 200 and r.json()["texto"] == "Hola", r.text
    _preguntar(cuentas, cab_ensayo, "otra inventada", r.json()["conversacion_id"])
    enviado = b"".join(p.content for p in pedidas)
    assert len(pedidas) == 2 and b"pregunta inventada" in pedidas[1].content
    assert b"dato-confidencial-real" not in enviado and b"otro-dato-real" not in enviado


@pytest.mark.bd
def test_una_conversacion_mudada_de_lista_no_se_envia(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """La empresa salió de la lista: su conversación con Gemini ya no se puede seguir. Con `pagado`, cualquiera lo usa."""
    admin = cuentas.persona("simulados.sale@abasto.test")
    empresa = cuentas.empresa(admin, "Sale De Lista")
    cab = cuentas.cabeceras(admin, empresa)
    pedidas = _google_real(cuentas, monkeypatch, "solo_simulados", str(empresa))
    conversacion = _preguntar(cuentas, cab, "inventada").json()["conversacion_id"]
    assert len(pedidas) == 1
    monkeypatch.setenv("ABASTO_GEMINI_EMPRESAS_SIMULADAS", "00000000-0000-4000-8000-000000000001")
    assert _preguntar(cuentas, cab, "sigo", conversacion).json()["disponible"] is False and len(pedidas) == 1
    for modo, empresas in (("", str(empresa)), ("solo_simulados", ""), ("solo_simulados", f"{empresa},x"), ("si", str(empresa))):
        monkeypatch.setenv("ABASTO_GEMINI_MODO", modo)
        monkeypatch.setenv("ABASTO_GEMINI_EMPRESAS_SIMULADAS", empresas)
        assert cuentas.cliente.get("/api/v1/salud").status_code == 200
        assert _preguntar(cuentas, cab, "sigo", conversacion).json()["disponible"] is False and len(pedidas) == 1
    monkeypatch.setenv("ABASTO_GEMINI_MODO", "pagado")
    assert _preguntar(cuentas, cab, "sigo", conversacion).json()["disponible"] is True and len(pedidas) == 2


@pytest.mark.bd
@pytest.mark.parametrize("como", ["falla", "cancelada"])
def test_lo_pagado_queda_aunque_la_herramienta_falle_o_cancelen(cuentas: Any, monkeypatch: pytest.MonkeyPatch, como: str) -> None:
    admin = cuentas.persona(f"pagado.{como}@abasto.test")
    empresa = cuentas.empresa(admin, f"Pagado {como}")
    cab = cuentas.cabeceras(admin, empresa)
    _gemini(cuentas, _de_gemini({"functionCall": {"id": "f1", "name": "ver_ordenes", "args": {}}}))

    async def rompe(*_: Any) -> Any:
        if como == "cancelada":
            raise asyncio.CancelledError
        raise RuntimeError("falla de prueba")

    monkeypatch.setattr(herramientas, "ejecutar", rompe)
    with contextlib.suppress(RuntimeError, asyncio.CancelledError, concurrent.futures.CancelledError):
        cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=cab)
    assert _consumo(cuentas, empresa) == [(1_000_000, 100_000)]
    assert cuentas.fila("SELECT count(*) FROM abasto.reserva_ia WHERE empresa_id = %(e)s", e=empresa) == (0,)


# Atada a la cabeza: cuenta con el tope de IA de Gratis, que la siembra del 25-11-2026 cambió de 2 a 5 USD.
@pytest.mark.cabeza_propia
@pytest.mark.bd
def test_el_tope_se_vuelve_a_mirar_entre_vueltas_y_avisa_una_vez(cuentas: Any) -> None:
    admin = cuentas.persona("gemini.vueltas@abasto.test")
    empresa = cuentas.empresa(admin, "Gemini Vueltas")
    cuentas.miembro(empresa, cuentas.persona("gemini.vueltas.otro@abasto.test"), "administrador")
    cab = cuentas.cabeceras(admin, empresa)
    cuentas.ejecutar(
        "INSERT INTO abasto.consumo_ia (empresa_id, funcion, modelo, tokens_entrada, tokens_salida, costo_usd_estimado) "
        "VALUES (%(e)s, 'asesor', 'm', 0, 0, 1.5)",
        e=empresa,
    )
    # La primera vuelta cuesta 1,125 USD o más (informa un millón de tokens): la segunda ya no cabe en los 2 del plan Gratis.
    pedidas = _gemini(cuentas, _de_gemini({"functionCall": {"id": "f1", "name": "ver_ordenes", "args": {}}}))
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=cab)
    assert r.status_code == 200 and r.json()["tope_alcanzado"] is True and "tope de Abasto" in r.json()["texto"], r.text
    assert len(pedidas) == 1 and _consumo(cuentas, empresa)[1:] == [(1_000_000, 100_000)]
    assert cuentas.fila("SELECT count(*) FROM abasto.reserva_ia WHERE empresa_id = %(e)s", e=empresa) == (0,)
    avisos = (
        "SELECT count(*), max(cantidad_agrupada) FROM abasto.notificacion "
        "WHERE evento = 'ia.tope_alcanzado' AND empresa_id = %(e)s"
    )
    primero = cuentas.fila(avisos, e=empresa)
    assert primero[0] == 1
    cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=cab)
    assert len(pedidas) == 1 and cuentas.fila(avisos, e=empresa) == primero


# Atada a la cabeza: cuenta con el tope de IA de Gratis, que la siembra del 25-11-2026 cambió de 2 a 5 USD.
@pytest.mark.cabeza_propia
@pytest.mark.bd
def test_una_peticion_que_no_cabe_entera_en_el_tope_no_se_hace(cuentas: Any) -> None:
    """Quedan 0,02 USD y la salida máxima de Gemini cuesta más de 0,03: antes bastaba con que quedara algo."""
    admin = cuentas.persona("gemini.justo@abasto.test")
    empresa = cuentas.empresa(admin, "Gemini Justo")
    cab = cuentas.cabeceras(admin, empresa)
    cuentas.ejecutar(
        "INSERT INTO abasto.consumo_ia (empresa_id, funcion, modelo, tokens_entrada, tokens_salida, costo_usd_estimado) "
        "VALUES (%(e)s, 'asesor', 'm', 0, 0, 1.98)",
        e=empresa,
    )
    pedidas = _gemini(cuentas, _de_gemini({"text": "Hola"}))
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=cab).json()
    assert r["tope_alcanzado"] is True and pedidas == []


# Atada a la cabeza: cuenta con el tope de IA de Gratis, que la siembra del 25-11-2026 cambió de 2 a 5 USD.
@pytest.mark.cabeza_propia
@pytest.mark.bd
def test_una_conversacion_larga_que_no_cabe_no_es_el_tope(cuentas: Any) -> None:
    """Una conversación larga no cabe en lo que queda y una nueva sí: se propone, sin bloquear ni avisar."""
    admin = cuentas.persona("larga@abasto.test")
    empresa = cuentas.empresa(admin, "Larga")
    cuentas.miembro(empresa, cuentas.persona("larga.otro@abasto.test"), "administrador")
    cab = cuentas.cabeceras(admin, empresa)
    eco = _eco(cuentas)
    conversacion = _preguntar(cuentas, cab, "Hola").json()["conversacion_id"]
    cuentas.ejecutar(
        "INSERT INTO abasto.mensaje (empresa_id, conversacion_id, rol, contenido) "
        "SELECT %(e)s, %(c)s, 'usuario', repeat('x', 4000) FROM generate_series(1, 30)",
        e=empresa,
        c=conversacion,
    )
    # 120 KB de historia son 0,6 USD más que una conversación nueva (0,13 en Claude).
    cuentas.ejecutar(
        "INSERT INTO abasto.consumo_ia (empresa_id, funcion, modelo, tokens_entrada, tokens_salida, costo_usd_estimado) "
        "VALUES (%(e)s, 'asesor', 'm', 0, 0, 1.5)",
        e=empresa,
    )
    r = _preguntar(cuentas, cab, "¿Y ahora?", conversacion).json()
    assert r["sin_cupo"] == "larga" and r["tope_alcanzado"] is False and r["uso"]["alcanzado"] is False
    assert "conversación nueva" in r["texto"] and len(eco.llamadas) == 1
    avisos = "SELECT count(*) FROM abasto.notificacion WHERE empresa_id = %(e)s AND evento = 'ia.tope_alcanzado'"
    assert cuentas.fila(avisos, e=empresa) == (0,)
    r = _preguntar(cuentas, cab, "¿Y ahora?").json()
    assert r["sin_cupo"] is None and r["tope_alcanzado"] is False and len(eco.llamadas) == 2


class _CharlaCara:
    """Pide una herramienta y luego responde. La segunda vuelta de una pregunta cuesta más: lleva lo que devolvió la primera."""

    def __init__(self, dueno: Any, mensajes: list[dict[str, Any]]) -> None:
        self._dueno, self._mensajes, self._revisado = dueno, mensajes, "ver_ordenes" in mensajes[-1]["content"]

    def maxima(self) -> Llamada:
        return Llamada("gemini-sin-precio", 0, 20_000 if self._revisado else 4_000, 0, 0, None, None)  # 0,50 o 0,10 USD

    async def pedir(self) -> Turno:
        self._dueno.pedidas.append([m["content"] for m in self._mensajes])
        llamada = Llamada("gemini-sin-precio", 0, 4_000, 0, 0, None, None)  # 0,10 USD
        if self._revisado:
            return Turno("final", llamada, texto="Listo")
        return Turno("herramientas", llamada, pedidos=(Pedido("f1", "ver_ordenes", {}),))

    def entregar(self, resultados: Any) -> None:
        self._revisado = True


class _ProveedorCaro:
    def __init__(self) -> None:
        self.pedidas: list[list[str]] = []

    def abrir(self, _sistema: str, _herramientas: Any, mensajes: list[dict[str, Any]]) -> _CharlaCara:
        return _CharlaCara(self, mensajes)


def _con_usado(cuentas: Any, correo: str, usado: float) -> tuple[Any, Any, _ProveedorCaro]:
    admin = cuentas.persona(correo)
    empresa = cuentas.empresa(admin, "Reintento")
    cuentas.ejecutar(
        "INSERT INTO abasto.consumo_ia (empresa_id, funcion, modelo, tokens_entrada, tokens_salida, costo_usd_estimado) "
        "VALUES (%(e)s, 'asesor', 'm', 0, 0, %(u)s)",
        e=empresa,
        u=usado,
    )
    proveedor = _ProveedorCaro()
    cuentas.cliente.app.state.proveedor_ia = proveedor
    return empresa, cuentas.cabeceras(admin, empresa), proveedor


def _de_la_empresa(cuentas: Any, empresa: Any, tabla: str, donde: str = "true") -> int:
    return int(cuentas.valor(f"SELECT count(*) FROM abasto.{tabla} WHERE empresa_id = %(e)s AND {donde}", e=empresa))  # noqa: S608


# Atada a la cabeza: cuenta con el tope de IA de Gratis, que la siembra del 25-11-2026 cambió de 2 a 5 USD.
@pytest.mark.cabeza_propia
@pytest.mark.bd
def test_reintentar_la_misma_pregunta_no_la_duplica_ni_vuelve_a_pagar_lo_revisado(cuentas: Any) -> None:
    empresa, cab, proveedor = _con_usado(cuentas, "reintento@abasto.test", 1.2)
    # Otra pregunta en curso: la primera vuelta cabe (0,10 de 0,80 menos 0,45 apartado) y la segunda (0,50), no.
    cuentas.ejecutar(
        "INSERT INTO abasto.reserva_ia (empresa_id, monto_usd, vence_en) VALUES (%(e)s, 0.45, now() + interval '5 minutes')",
        e=empresa,
    )
    ids = {"mensaje_cliente_id": str(uuid4())}
    r = _preguntar(cuentas, cab, "¿Qué órdenes hay?", **ids).json()
    assert (r["sin_cupo"], r["tope_alcanzado"]) == ("en_curso", False) and r["conversacion_id"] is not None
    assert len(proveedor.pedidas) == 1
    cuentas.ejecutar("DELETE FROM abasto.reserva_ia WHERE empresa_id = %(e)s", e=empresa)
    # El mismo id sigue en su conversación aunque el navegador no alcanzó a saber cuál era.
    otra = _preguntar(cuentas, cab, "¿Qué órdenes hay?", **ids).json()
    assert (otra["texto"], otra["conversacion_id"], otra["sin_cupo"]) == ("Listo", r["conversacion_id"], None)
    assert len(proveedor.pedidas) == 2  # la segunda vuelta sola: no pidió otra vez la herramienta
    (ultima,) = proveedor.pedidas[1:]
    assert len(ultima) == 1 and ultima[0].startswith("¿Qué órdenes hay?") and "ver_ordenes" in ultima[0]
    assert _de_la_empresa(cuentas, empresa, "mensaje", "rol = 'usuario'") == 1
    assert _de_la_empresa(cuentas, empresa, "conversacion") == 1
    consumos = _de_la_empresa(cuentas, empresa, "consumo_ia")
    # Ya respondida: devuelve lo guardado, sin llamar ni cobrar.
    repetida = _preguntar(cuentas, cab, "¿Qué órdenes hay?", r["conversacion_id"], **ids).json()
    assert (repetida["texto"], repetida["conversacion_id"]) == ("Listo", r["conversacion_id"])
    assert len(proveedor.pedidas) == 2 and _de_la_empresa(cuentas, empresa, "consumo_ia") == consumos
    visibles = cuentas.cliente.get(f"/api/v1/abastin/conversaciones/{r['conversacion_id']}", headers=cab).json()["mensajes"]
    assert [(m["rol"], m["texto"]) for m in visibles] == [("usuario", "¿Qué órdenes hay?"), ("abastin", "Listo")]


# Atada a la cabeza: cuenta con el tope de IA de Gratis, que la siembra del 25-11-2026 cambió de 2 a 5 USD.
@pytest.mark.cabeza_propia
@pytest.mark.bd
def test_una_pregunta_larga_en_una_conversacion_nueva_no_propone_otra_ni_se_cobra_de_nuevo(cuentas: Any) -> None:
    empresa, cab, proveedor = _con_usado(cuentas, "larga.nueva@abasto.test", 1.6)  # quedan 0,40: cabe la primera vuelta
    ids = {"mensaje_cliente_id": str(uuid4())}
    r = _preguntar(cuentas, cab, "¿Qué órdenes hay?", **ids).json()
    assert r["sin_cupo"] == "larga" and r["conversacion_id"] is not None and len(proveedor.pedidas) == 1
    assert "conversación nueva" not in r["texto"] and "más corta" in r["texto"]
    for _ in range(2):
        r = _preguntar(cuentas, cab, "¿Qué órdenes hay?", r["conversacion_id"], **ids).json()
        assert r["sin_cupo"] == "larga"
    assert len(proveedor.pedidas) == 1 and _de_la_empresa(cuentas, empresa, "consumo_ia") == 2
    assert _de_la_empresa(cuentas, empresa, "mensaje", "rol = 'usuario'") == 1


@pytest.mark.bd
def test_el_id_de_la_pregunta_de_otra_persona_no_sirve(cuentas: Any) -> None:
    empresa, cab, _ = _con_usado(cuentas, "id.ajeno@abasto.test", 0)
    ids = {"mensaje_cliente_id": str(uuid4())}
    mia = _preguntar(cuentas, cab, "¿Qué órdenes hay?", **ids).json()
    colega = cuentas.persona("id.colega@abasto.test")
    cuentas.miembro(empresa, colega, "comprador")
    suya = _preguntar(cuentas, cuentas.cabeceras(colega, empresa), "¿Qué órdenes hay?", **ids).json()
    assert suya["conversacion_id"] != mia["conversacion_id"]
    otra = _empresa_con_datos(cuentas, "Id Ajeno", "id.otra@abasto.test")
    assert _preguntar(cuentas, otra, "¿Qué órdenes hay?", **ids).json()["conversacion_id"] != mia["conversacion_id"]


@pytest.mark.bd
def test_la_misma_pregunta_a_la_vez_se_paga_una_sola_vez(cuentas: Any) -> None:
    """La web reintenta mientras la primera sigue: ni otra llamada, ni otra conversación, ni una transacción abierta esperando."""
    empresa, cab, _ = _con_usado(cuentas, "a.la.vez@abasto.test", 0)
    llamadas: list[int] = []

    class Charla:
        def maxima(self) -> Llamada:
            return Llamada("gemini-sin-precio", 0, 4_000, 0, 0, None, None)

        async def pedir(self) -> Turno:
            llamadas.append(1)
            await asyncio.sleep(1.5)
            abiertas.append(
                cuentas.valor(
                    "SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() AND state = 'idle in transaction' "
                    "AND usename = 'abasto_api'"
                )
            )
            return Turno("final", self.maxima(), texto="Listo")

        def entregar(self, resultados: Any) -> None:
            raise AssertionError

    abiertas: list[Any] = []
    cuentas.cliente.app.state.proveedor_ia = SimpleNamespace(abrir=lambda *_: Charla())
    ids = {"mensaje_cliente_id": str(uuid4())}
    with concurrent.futures.ThreadPoolExecutor(3) as hilos:
        respuestas = [r.json() for r in hilos.map(lambda _: _preguntar(cuentas, cab, "¿Qué compro?", **ids), range(3))]
    esperan = [r for r in respuestas if r["respondiendo"]]
    (lista,) = [r for r in respuestas if not r["respondiendo"]]
    assert lista["texto"] == "Listo" and len(esperan) == 2 and len(llamadas) == 1 and abiertas == [0]
    assert {(r["conversacion_id"], r["sin_cupo"], r["tope_alcanzado"]) for r in esperan} == {
        (lista["conversacion_id"], "en_curso", False)
    }
    assert _de_la_empresa(cuentas, empresa, "conversacion") == _de_la_empresa(cuentas, empresa, "consumo_ia") - 1 == 1
    assert _de_la_empresa(cuentas, empresa, "mensaje", "rol = 'usuario'") == 1
    # Al terminar, la espera devuelve la respuesta guardada, también si después hubo otra pregunta en la conversación.
    assert _preguntar(cuentas, cab, "¿Y mañana?", lista["conversacion_id"], mensaje_cliente_id=str(uuid4())).status_code == 200
    repetida = _preguntar(cuentas, cab, "¿Qué compro?", **ids).json()
    assert (repetida["texto"], repetida["respondiendo"], len(llamadas)) == ("Listo", False, 2)


# Atada a la cabeza: cuenta con el tope de IA de Gratis, que la siembra del 25-11-2026 cambió de 2 a 5 USD.
@pytest.mark.cabeza_propia
@pytest.mark.bd
def test_la_marca_en_curso_se_borra_al_terminar_y_vence_si_la_api_se_cayo(cuentas: Any) -> None:
    empresa, cab, proveedor = _con_usado(cuentas, "marca@abasto.test", 1.2)
    # Con lo apartado por otra, la segunda vuelta no cabe: queda sin responder.
    cuentas.ejecutar(
        "INSERT INTO abasto.reserva_ia (empresa_id, monto_usd, vence_en) VALUES (%(e)s, 0.45, now() + interval '5 minutes')",
        e=empresa,
    )
    ids = {"mensaje_cliente_id": str(uuid4())}
    assert _preguntar(cuentas, cab, "¿Qué órdenes hay?", **ids).json()["sin_cupo"] == "en_curso"
    assert _de_la_empresa(cuentas, empresa, "mensaje", "datos ? 'en_curso_hasta'") == 0
    # Como si la copia que respondía se hubiera caído.
    marcar = (
        "UPDATE abasto.mensaje SET datos = jsonb_build_object('en_curso_hasta', now() + make_interval(secs => %(s)s), "
        "'intento', 'x') WHERE empresa_id = %(e)s AND rol = 'usuario'"
    )
    cuentas.ejecutar(marcar, e=empresa, s=60)
    cuentas.ejecutar("DELETE FROM abasto.reserva_ia WHERE empresa_id = %(e)s", e=empresa)
    assert _preguntar(cuentas, cab, "¿Qué órdenes hay?", **ids).json()["respondiendo"] is True and len(proveedor.pedidas) == 1
    cuentas.ejecutar(marcar, e=empresa, s=-1)
    r = _preguntar(cuentas, cab, "¿Qué órdenes hay?", **ids).json()
    assert (r["texto"], r["respondiendo"], len(proveedor.pedidas)) == ("Listo", False, 2)
    assert conversaciones.VIGENCIA_EN_CURSO_SEGUNDOS > ia.PLAZO_SEGUNDOS + 60


@pytest.mark.bd
def test_la_respuesta_repetida_trae_sus_tarjetas_de_aprobacion(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    _, cab, proveedor = _con_usado(cuentas, "repetida.tarjeta@abasto.test", 0)
    tarjeta = {
        "orden_id": str(uuid4()),
        "revision": 3,
        "numero_oc": 7,
        "proveedor": "Uno",
        "monto_total_clp_sin_iva": 1000.0,
        "proveedor_tiene_correo": True,
    }
    monkeypatch.setattr(_CharlaCara, "pedir", _pedir_aprobacion)

    async def ejecutar(*_: Any) -> Any:
        return {**tarjeta, "instruccion": "Aprueba con el botón"}

    monkeypatch.setattr(herramientas, "ejecutar", ejecutar)
    ids = {"mensaje_cliente_id": str(uuid4())}
    primera = _preguntar(cuentas, cab, "Prepara la OC", **ids).json()
    repetida = _preguntar(cuentas, cab, "Prepara la OC", **ids).json()
    assert primera["aprobaciones"] == repetida["aprobaciones"] == [tarjeta] and len(proveedor.pedidas) == 2
    assert repetida["herramientas"] == ["preparar_aprobacion"]


async def _pedir_aprobacion(charla: _CharlaCara) -> Turno:
    charla._dueno.pedidas.append([])
    llamada = Llamada("gemini-sin-precio", 0, 4_000, 0, 0, None, None)
    if charla._revisado:
        return Turno("final", llamada, texto="Listo")
    return Turno("herramientas", llamada, pedidos=(Pedido("f1", "preparar_aprobacion", {}),))


# Atada a la cabeza: cuenta con el tope de IA de Gratis, que la siembra del 25-11-2026 cambió de 2 a 5 USD.
@pytest.mark.cabeza_propia
@pytest.mark.bd
def test_un_modelo_sin_precio_no_pasa_lo_apartado(cuentas: Any) -> None:
    """Se pide un modelo barato y responde uno sin precio con todo el uso posible: aun así el gasto queda bajo el tope."""
    admin = cuentas.persona("gemini.inexacto@abasto.test")
    empresa = cuentas.empresa(admin, "Gemini Inexacto")
    cab = cuentas.cabeceras(admin, empresa)
    uso = {"promptTokenCount": 3000, "candidatesTokenCount": gemini.MAX_TOKENS}
    candidato = {"content": {"role": "model", "parts": [{"text": "Hola"}]}, "finishReason": "STOP"}
    cuerpo = {"candidates": [candidato], "usageMetadata": uso, "modelVersion": "gemini-nuevo-9"}
    pedidas = _gemini(cuentas, httpx.Response(200, json=cuerpo))
    cuentas.ejecutar(
        "INSERT INTO abasto.consumo_ia (empresa_id, funcion, modelo, tokens_entrada, tokens_salida, costo_usd_estimado) "
        "VALUES (%(e)s, 'asesor', 'm', 0, 0, 1.5)",
        e=empresa,
    )
    respuestas = [_preguntar(cuentas, cab, "Hola").json() for _ in range(3)]
    assert [r["tope_alcanzado"] for r in respuestas] == [False, False, True] and len(pedidas) == 2
    [total] = cuentas.fila("SELECT sum(costo_usd_estimado) FROM abasto.consumo_ia WHERE empresa_id = %(e)s", e=empresa)
    assert Decimal("1.9") < total <= 2


@pytest.mark.bd
def test_un_gasto_mayor_que_lo_apartado_queda_en_el_registro(cuentas: Any, caplog: pytest.LogCaptureFixture) -> None:
    admin = cuentas.persona("gemini.sobre@abasto.test")
    cab = cuentas.cabeceras(admin, cuentas.empresa(admin, "Gemini Sobre"))
    _gemini(cuentas, _de_gemini({"text": "Hola"}))  # informa un millón de tokens por una pregunta de 4 KB
    with caplog.at_level(logging.WARNING, logger="abasto_api.abastin.conversaciones"):
        assert _preguntar(cuentas, cab, "dato-privado").status_code == 200
    assert "costó más que lo apartado" in caplog.text and "dato-privado" not in caplog.text


# Atada a la cabeza: cuenta con el tope de IA de Gratis, que la siembra del 25-11-2026 cambió de 2 a 5 USD.
@pytest.mark.cabeza_propia
@pytest.mark.bd
def test_preguntas_a_la_vez_no_pasan_el_tope(cuentas: Any) -> None:
    """Seis preguntas juntas; en lo que queda del tope caben dos llamadas máximas. El proveedor cobra siempre el máximo."""
    admin = cuentas.persona("gemini.juntas@abasto.test")
    empresa = cuentas.empresa(admin, "Gemini Juntas")
    cab = cuentas.cabeceras(admin, empresa)
    llamadas = 0

    class Charla:
        def maxima(self) -> Llamada:
            return Llamada("gemini-sin-precio", 0, 10_000, 0, 0, None, None)  # 0,25 USD

        async def pedir(self) -> Turno:
            nonlocal llamadas
            llamadas += 1
            await asyncio.sleep(1)
            return Turno("final", self.maxima(), texto="Hola")

        def entregar(self, resultados: Any) -> None:
            raise AssertionError

    class Proveedor:
        def abrir(self, *_: Any) -> Charla:
            return Charla()

    cuentas.cliente.app.state.proveedor_ia = Proveedor()
    cuentas.ejecutar(
        "INSERT INTO abasto.consumo_ia (empresa_id, funcion, modelo, tokens_entrada, tokens_salida, costo_usd_estimado) "
        "VALUES (%(e)s, 'asesor', 'm', 0, 0, 1.4)",
        e=empresa,
    )

    def preguntar(_: int) -> bool:
        r = cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=cab)
        assert r.status_code == 200, r.text
        return r.json()["sin_cupo"] == "en_curso" or bool(r.json()["tope_alcanzado"])

    with concurrent.futures.ThreadPoolExecutor(6) as hilos:
        topes = list(hilos.map(preguntar, range(6)))
    assert llamadas == topes.count(False) == 2
    total = cuentas.fila("SELECT sum(costo_usd_estimado) FROM abasto.consumo_ia WHERE empresa_id = %(e)s", e=empresa)
    assert total == (Decimal("1.900000"),)


@pytest.mark.bd
def test_si_falla_guardar_el_consumo_se_reintenta_al_cerrar_y_no_se_duplica(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    admin = cuentas.persona("gemini.reintento@abasto.test")
    empresa = cuentas.empresa(admin, "Gemini Reintento")
    cab = cuentas.cabeceras(admin, empresa)
    _gemini(cuentas, _de_gemini({"text": "Hola"}))
    original, fallas = conversaciones.guardar_consumo, [RuntimeError("base caída")]

    async def a_la_segunda(*args: Any) -> Any:
        if fallas:
            raise fallas.pop()
        return await original(*args)

    monkeypatch.setattr(conversaciones, "guardar_consumo", a_la_segunda)
    with contextlib.suppress(RuntimeError):
        cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=cab)
    assert _consumo(cuentas, empresa) == [(1_000_000, 100_000)]
    assert cuentas.fila("SELECT count(*) FROM abasto.reserva_ia WHERE empresa_id = %(e)s", e=empresa) == (0,)


@pytest.mark.bd
@pytest.mark.parametrize(
    "entorno",
    [
        {"ABASTO_IA_PROVEEDOR": "inexistente", "ANTHROPIC_API_KEY": "x"},
        {"ABASTO_IA_PROVEEDOR": "gemini"},
        {"ABASTO_IA_PROVEEDOR": "gemini", "ABASTO_IA_MODELO": "otro", "GEMINI_API_KEY": "x"},
        {"ABASTO_IA_PROVEEDOR": "gemini", "GEMINI_API_KEY": "x", "ABASTO_AMBIENTE": "produccion"},
    ],
)
def test_configuracion_invalida_da_el_mensaje_amable(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch, entorno: dict[str, str]
) -> None:
    for nombre, valor in entorno.items():
        monkeypatch.setenv(nombre, valor)
    admin = cuentas.persona("ia.invalida@abasto.test")
    cab = cuentas.cabeceras(admin, cuentas.empresa(admin, "IA Inválida"))
    assert cuentas.cliente.get("/api/v1/salud").status_code == 200
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=cab)
    assert r.status_code == 200 and r.json()["disponible"] is False
    assert "no está disponible" in r.json()["texto"]
    assert not any(t in r.text.lower() for t in ("gemini", "claude", "api_key", "abasto_ia"))


@pytest.mark.bd
def test_abastin_repite_el_aviso_de_meses_de_la_carga_de_ventas(cuentas: Any) -> None:
    # Confianza T1: el aviso de meses lo calcula el análisis de la carga; Abasto solo lo lee y lo repite tal cual.
    persona = cuentas.persona("avisomeses@abasto.test")
    empresa = cuentas.empresa(persona, "Aviso Meses")
    cab = cuentas.cabeceras(persona, empresa)
    _falso(cuentas, "ver_carga_ventas")
    vacia = json.loads(cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=cab).json()["texto"])
    assert "error" in vacia
    texto = cargas_previas.meses_de_ventas([(date(2026, 8, 1), date(2026, 8, 31)), (date(2026, 9, 1), date(2026, 10, 31))])
    cuentas.ejecutar(
        """
        INSERT INTO abasto.carga_previa (empresa_id, tipo, nombre_archivo, tamano_bytes, partes_esperadas)
        VALUES (%(e)s, 'ventas', 'ventas.csv', 10, 1)
        """,
        e=empresa,
    )
    for estado in ("analizando", "lista"):
        cuentas.ejecutar(
            "UPDATE abasto.carga_previa SET estado = %(s)s, analisis = %(a)s::jsonb WHERE empresa_id = %(e)s",
            s=estado,
            a=json.dumps(texto),
            e=empresa,
        )
    otra_persona = cuentas.persona("avisootra@abasto.test")
    otra = cuentas.cabeceras(otra_persona, cuentas.empresa(otra_persona, "Aviso Otra"))
    _falso(cuentas, "ver_carga_ventas")
    assert "error" in json.loads(cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=otra).json()["texto"])
    _falso(cuentas, "ver_carga_ventas")
    leida = json.loads(cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=cab).json()["texto"])
    assert (leida["meses_total"], leida["aviso_meses"]) == (3, "sin_temporada")
    assert leida["aviso_meses_texto"] == texto["aviso_meses_texto"]
    assert "sin un año completo no veo la temporada" in leida["aviso_meses_texto"]
