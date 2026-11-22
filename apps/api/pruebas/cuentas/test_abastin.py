"""Abastín por HTTP con un cliente falso de Claude: sin clave, herramientas de solo lectura y aislamiento entre empresas."""

import json
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

import pytest
from cuentas.test_flujo_compra import _calcular, _empresa_con_datos
from sqlalchemy import text

from abasto_api.abastin import herramientas
from abasto_api.adaptadores.claude.conversacion import MODELO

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
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    yield
    cuentas.cliente.app.state.cliente_claude = None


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
    resultado = json.loads(r.json()["texto"])[0]
    assert resultado["cantidad_a_comprar"] == sugerencia["cantidad_final"]
    assert resultado["pasos_del_calculo"] == sugerencia["explicacion"]


@pytest.mark.bd
def test_una_empresa_no_ve_lo_de_otra(cuentas: Any) -> None:
    uno = _empresa_con_datos(cuentas, "Abastín Uno", "abauno@abasto.test")
    _calcular(cuentas, uno)
    assert cuentas.cliente.post("/api/v1/ordenes", headers=uno).status_code == 200
    otra = _empresa_con_datos(cuentas, "Abastín Dos", "abados@abasto.test")
    _falso(cuentas, "ver_ordenes")
    texto = cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=otra).json()["texto"]
    assert json.loads(texto) == []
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
    assert r.json()["tope_alcanzado"] is True and "tope de Abastín" in r.json()["texto"]
    assert eco.llamadas == []
    assert cuentas.cliente.get("/api/v1/abastin/conversaciones", headers=cab).json() == []
    # Otra empresa tiene su propio tope.
    otra = _empresa_con_datos(cuentas, "Sin Tope", "sintope@abasto.test")
    assert (
        cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "Hola"}, headers=otra).json()["tope_alcanzado"] is False
    )
    assert len(eco.llamadas) == 1


@pytest.mark.bd
def test_la_reserva_del_tope_frena_las_preguntas_en_paralelo(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """Con 1,95 USD usados de 2, una pregunta en curso (0,10 reservado) deja sin espacio a la siguiente hasta que termina."""

    from abasto_api.abastin import conversaciones  # noqa: PLC0415

    admin = cuentas.persona("reserva@abasto.test")
    empresa = cuentas.empresa(admin, "Reserva")
    cab = cuentas.cabeceras(admin, empresa)
    eco = _eco(cuentas)
    cuentas.ejecutar(
        "INSERT INTO abasto.consumo_ia (empresa_id, funcion, modelo, tokens_entrada, tokens_salida, costo_usd_estimado) "
        "VALUES (%(e)s, 'asesor', 'claude-opus-5-5', 0, 0, 1.95)",
        e=empresa,
    )
    # La reserva vive en la base (`reserva_ia`): la ve cualquier copia de la API. Una vencida no cuenta.
    cuentas.ejecutar(
        "INSERT INTO abasto.reserva_ia (empresa_id, monto_usd, creado_en, vence_en) "
        "VALUES (%(e)s, %(m)s, now() - interval '1 hour', now() - interval '1 minute')",
        e=empresa,
        m=conversaciones.COSTO_RESERVADO_USD,
    )
    cuentas.ejecutar(
        "INSERT INTO abasto.reserva_ia (empresa_id, monto_usd, vence_en) VALUES (%(e)s, %(m)s, now() + interval '5 minutes')",
        e=empresa,
        m=conversaciones.COSTO_RESERVADO_USD,
    )
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=cab)
    assert r.json()["tope_alcanzado"] is True and eco.llamadas == []
    cuentas.ejecutar("DELETE FROM abasto.reserva_ia WHERE empresa_id = %(e)s AND vence_en > now()", e=empresa)
    assert cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=cab).json()["tope_alcanzado"] is False
    assert len(eco.llamadas) == 1
    assert cuentas.fila("SELECT count(*) FROM abasto.reserva_ia WHERE empresa_id = %(e)s", e=empresa) == (0,)


@pytest.mark.bd
def test_preguntar_cuenta_el_limite_de_tasa_por_persona(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from abasto_api.claves import ClavesSolicitud  # noqa: PLC0415

    admin = cuentas.persona("tasa-abastin@abasto.test")
    empresa = cuentas.empresa(admin, "Tasa Abastín")
    cab = cuentas.cabeceras(admin, empresa)
    _eco(cuentas)
    claves = ClavesSolicitud.por_defecto().con_valores({"tasa_abastin_por_minuto": 1})

    async def vigentes(_motor: Any) -> ClavesSolicitud:
        return claves

    monkeypatch.setattr(cuentas.cliente.app.state.claves_solicitud, "vigentes", vigentes)
    assert cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=cab).status_code == 200
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json=PREGUNTA, headers=cab)
    assert r.status_code == 429 and r.json()["error"]["codigo"] == "DEMASIADAS_SOLICITUDES"
