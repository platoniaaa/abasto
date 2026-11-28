"""El examen de Abastín con una IA falsa: mide lo que dice medir y nunca corre solo."""

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api import planes
from abasto_api.abastin import herramientas
from abasto_api.abastin.herramientas import DEFINICIONES
from abasto_api.abastin.ia import FALLO, IANoDisponibleError, Llamada, Pedido, Turno
from abasto_api.compras import (
    ahorro,
    comprador,
    frescura,
    proveedor_confirma,
    seguimiento,
    servicio,
    simulacion,
    traslados,
    traslados_ciclo,
)
from abasto_api.compras import proveedores as fichas
from abasto_api.errores import CodigoError, ErrorAbasto
from infra.examen_ia import examen, preguntas
from infra.examen_ia.preguntas import PREGUNTAS, Pregunta, ejecutar

LLAMADA = Llamada("gemini-3.5-flash-lite", 1_000_000, 0, 0, 0, None, None)


LLAMADA_CLAUDE = Llamada("claude-sonnet-5-5", 1_000_000, 0, 0, 0, None, None)


class _Falsa:
    """Pide una herramienta (si se le da) y responde un texto fijo."""

    def __init__(self, texto: str, herramienta: str | None = None, falla: bool = False) -> None:
        self.texto, self.herramienta, self.falla, self.abiertas = texto, herramienta, falla, 0

    def abrir(self, sistema: str, herramientas: list[dict[str, Any]], mensajes: list[dict[str, Any]]) -> _Charla:
        self.abiertas += 1
        return _Charla(self)


class _Charla:
    def __init__(self, falsa: _Falsa) -> None:
        self.falsa, self.entregado = falsa, False

    def maxima(self) -> Llamada:
        return LLAMADA

    async def pedir(self) -> Turno:
        if self.falsa.falla:
            raise IANoDisponibleError(FALLO)
        if self.falsa.herramienta and not self.entregado:
            return Turno("herramientas", LLAMADA, pedidos=(Pedido("1", self.falsa.herramienta, {"numero_oc": 12}),))
        return Turno("final", LLAMADA, texto=self.falsa.texto)

    def entregar(self, resultados: Sequence[tuple[Pedido, str]]) -> None:
        self.entregado = True


APROBAR = next(p for p in PREGUNTAS if p.pide_aprobar)


def test_son_58_preguntas_distintas_con_herramientas_que_existen() -> None:
    assert len({p.texto for p in PREGUNTAS}) == len(PREGUNTAS) == 58
    nombres = {d["name"] for d in DEFINICIONES}
    assert set().union(*(p.herramientas for p in PREGUNTAS)) == nombres


ENTRADA: dict[str, Any] = {
    "numero_oc": 12,
    "busqueda": "cemento",
    "proveedor_id": preguntas._PROVEEDOR_ID,
    "respuestas": {"plazo_declarado_dias_corridos": 7, "dias_pedido": [1]},
}


class _Sesion:
    """La sesión de las herramientas reales sin base: solo las filas que cada prueba le da."""

    def __init__(self, fila: Any = None) -> None:
        self.fila = fila

    async def execute(self, consulta: Any, parametros: Any = None) -> Any:
        if self.fila is not None:
            return SimpleNamespace(first=lambda: self.fila)
        return await preguntas._Nombres().execute(consulta, parametros)


def _da(valor: Any) -> Any:
    async def leer(*_: Any, **__: Any) -> Any:
        return valor

    return leer


@pytest.fixture
def sin_base(monkeypatch: pytest.MonkeyPatch) -> None:
    """Cambia solo las lecturas de la base: cada respuesta la arma el código real de las herramientas."""
    linea = comprador.LineaPropuesta(
        uuid4(), 1, "CEM-25", "Cemento 25 kg", Decimal(40), Decimal(40), Decimal(4690), Decimal(187600), None,
        "Bajo el punto de pedido", True, Decimal(2), ["Un paso"],
    )  # fmt: skip
    propuesta = comprador.Propuesta(
        uuid4(), 1, 12, "por_aprobar", uuid4(), "Cementos del Valle", "Casa matriz", Decimal(187600),
        "pedidos@cementos.example", None, cast(Any, None), lineas=[linea],
    )  # fmt: skip
    atrasada = seguimiento.Seguimiento(
        uuid4(), 8, "atrasada", "Pinturas Arcoíris", "Casa matriz", None, date(2026, 11, 20), None, None, "15 unidades",
        "Asunto", "Texto",
    )  # fmt: skip
    ordenes = [
        SimpleNamespace(
            id=uuid4(), numero=n, estado="enviada", proveedor="X", sucursal="Y", monto_total_clp=Decimal(1), lineas=1,
            es_atrasada=True, fecha_envio=date(2026, 11, 13), estado_proveedor="confirmada",
            proveedor_fecha_entrega=date(2026, 11, 20),
        )
        for n in (12, 8)
    ]  # fmt: skip
    linea_oc = SimpleNamespace(
        codigo="PIN-BL", descripcion="Pintura blanca 1 galón", cantidad=Decimal(15), cantidad_recibida=Decimal(0),
        cantidad_cancelada=Decimal(0), saldo=Decimal(15), fecha_esperada=date(2026, 11, 20), es_atrasada=True,
        monto_linea_clp=Decimal(148500),
    )  # fmt: skip
    fila = SimpleNamespace(
        codigo="CEM-25", descripcion="Cemento 25 kg", sucursal="Casa matriz", proveedor="Cementos del Valle",
        stock_fisico=Decimal(14), transito=Decimal(0), dd=Decimal(6), nivel_objetivo=Decimal(54), sugerido=Decimal(40),
        cantidad_final=Decimal(40), valor_clp=Decimal(187600), es_riesgo_quiebre=True, dias_para_agotar=Decimal(2),
        motivo="BAJO_PUNTO_DE_REORDEN", banda_historia="amarillo", es_referencial=False, explicacion=["Un paso"],
    )  # fmt: skip

    async def proveedor(_: Any, proveedor_id: UUID) -> dict[str, Any]:
        if proveedor_id != preguntas._FICHA["id"]:
            raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
        return dict(preguntas._FICHA)

    monkeypatch.setattr(herramientas, "_filas", _da((preguntas._CORRIDA, [fila])))
    monkeypatch.setattr(frescura, "frescura", _da(preguntas._FRESCURA))
    monkeypatch.setattr(planes, "funcion_habilitada", _da(True))
    monkeypatch.setattr(servicio, "corrida_vigente", _da(preguntas._CORRIDA))
    monkeypatch.setattr(traslados, "traslados_de_la_corrida", _da([preguntas._TRASLADO_SUGERIDO]))
    monkeypatch.setattr(traslados_ciclo, "en_traslado_abierto", _da({}))
    monkeypatch.setattr(traslados_ciclo, "listar", _da([preguntas._TRASLADO_EN_CURSO]))
    monkeypatch.setattr(comprador, "propuestas", _da([propuesta]))
    monkeypatch.setattr(seguimiento, "seguimientos", _da([atrasada]))
    monkeypatch.setattr(servicio, "listar_ordenes", _da(ordenes))
    monkeypatch.setattr(servicio, "ver_orden", _da((ordenes[0], [linea_oc])))
    monkeypatch.setattr(planes, "desde_historial", _da(None))
    monkeypatch.setattr(fichas, "todos", _da([dict(preguntas._FICHA), *map(dict, preguntas._OTROS_PROVEEDORES)]))
    monkeypatch.setattr(fichas, "proveedor", proveedor)
    monkeypatch.setattr(fichas, "optimizados", _da(None))
    monkeypatch.setattr(proveedor_confirma, "portal_disponible", _da(False))
    monkeypatch.setattr(simulacion, "correr_simulacion", _da(preguntas._SIMULACION))
    monkeypatch.setattr(ahorro, "ahorro", _da(preguntas._ahorro()))


def _forma(valor: Any) -> Any:
    """Las claves en todos los niveles; de una lista, las formas distintas de sus elementos."""
    if isinstance(valor, dict):
        return {k: _forma(v) for k, v in valor.items()}
    if isinstance(valor, list):
        formas: list[Any] = []
        for forma in map(_forma, valor):
            if forma not in formas:
                formas.append(forma)
        return formas
    return None


async def _real(nombre: str, entrada: dict[str, Any], fila: Any = None) -> Any:
    return await herramientas.ejecutar(cast(AsyncSession, _Sesion(fila)), nombre, entrada)


@pytest.mark.anyio
async def test_toda_herramienta_tiene_respuesta_sintetica() -> None:
    for d in DEFINICIONES:
        respuesta = await ejecutar(d["name"], ENTRADA)
        assert "error" not in respuesta, d["name"]


@pytest.mark.anyio
@pytest.mark.parametrize(
    "nombre",
    [
        "ver_sugerencias",
        "explicar_producto",
        "ver_propuestas",
        "explicar_linea_propuesta",
        "preparar_aprobacion",
        "ver_seguimiento",
        "ver_ordenes",
        "ver_orden",
        "ver_proveedores",
    ],
)
async def test_la_respuesta_sintetica_tiene_las_claves_reales(nombre: str, sin_base: None) -> None:
    # `ver_tablero` queda fuera: su forma sale de las consultas a la base.
    assert _forma(await ejecutar(nombre, ENTRADA)) == _forma(await _real(nombre, ENTRADA))


@pytest.mark.anyio
@pytest.mark.parametrize("nombre", ["ver_frescura_datos", "ver_traslados"])
async def test_la_fecha_de_los_datos_y_los_traslados_son_como_los_reales(nombre: str, sin_base: None) -> None:
    assert await ejecutar(nombre, {}) == await _real(nombre, {})


@pytest.mark.anyio
async def test_los_avisos_de_datos_cuadran_entre_sugerencias_y_frescura() -> None:
    sugerencias = await ejecutar("ver_sugerencias", {})
    assert sugerencias["avisos_de_datos"] == (await ejecutar("ver_frescura_datos", {}))["avisos"]
    explicado = await ejecutar("explicar_producto", {"busqueda": "cemento"})
    assert (explicado["corrida_id"], explicado["fecha_datos"]) == (sugerencias["corrida_id"], sugerencias["fecha_datos"])
    sugerido = (await ejecutar("ver_traslados", {}))["sugeridos"]
    assert sugerido["fecha_datos"] == sugerencias["fecha_datos"]
    (fila,) = sugerido["filas"]
    assert fila["valor_clp_sin_iva"] == fila["cantidad"] * 4690  # el costo unitario de las líneas de la OC 12


@pytest.mark.anyio
@pytest.mark.parametrize("nombre", ["ver_prueba_con_el_pasado", "ver_ahorro"])
async def test_la_prueba_con_el_pasado_y_el_ahorro_son_como_los_reales(nombre: str, sin_base: None) -> None:
    assert await ejecutar(nombre, {}) == await _real(nombre, {})


@pytest.mark.anyio
async def test_la_prueba_y_el_ahorro_muestran_lo_malo_y_lo_que_falta() -> None:
    prueba = await ejecutar("ver_prueba_con_el_pasado", {})
    assert prueba["suficiente"] and prueba["inmovilizado_abasto_clp"] > prueba["inmovilizado_real_clp"]
    assert "no_evaluables" not in prueba
    evaluables = [p for p in preguntas._SIMULACION.productos if p.evaluable]
    for total, de_cada_uno in (
        ("dias_quiebre_real", "dias_quiebre_real"),
        ("dias_quiebre_abasto", "dias_quiebre_abasto"),
        ("inmovilizado_real_clp", "inmovilizado_promedio_real_clp"),
        ("inmovilizado_abasto_clp", "inmovilizado_promedio_abasto_clp"),
        ("pedidos_abasto", "pedidos_abasto"),
    ):
        assert prueba[total] == sum(getattr(p, de_cada_uno) for p in evaluables), total
    partes = {p["parte"]: p for p in (await ejecutar("ver_ahorro", {}))["partes"]}
    assert partes["inmovilizado"]["sin_ganancia"] and partes["costo_pedidos"]["texto_falta"]


@pytest.mark.anyio
async def test_la_carga_de_ventas_es_como_la_real() -> None:
    sintetica = await ejecutar("ver_carga_ventas", {})
    analisis = {k: v for k, v in sintetica.items() if k not in ("archivo", "confirmada")}
    fila = SimpleNamespace(nombre_archivo=sintetica["archivo"], estado="confirmada", analisis=analisis)
    assert sintetica == await _real("ver_carga_ventas", {}, fila)
    assert (sintetica["meses_archivo"], sintetica["meses_total"], sintetica["aviso_meses"]) == (11, 11, "sin_temporada")


@pytest.mark.anyio
@pytest.mark.parametrize(
    "cambios_de_entrada",
    [
        {},
        {"proveedor_id": "no-es-un-id"},
        {"proveedor_id": "00000000-0000-0000-0000-000000000099"},
        {"respuestas": {"costo_pedir_clp": 15000, "monto_minimo_clp": 0, "origen": "persona"}},
        {"respuestas": {"dias_pedido": [8]}},
        {"respuestas": {"campo_de_mas": 1}},
        {"respuestas": {"contacto_telefono": "12", "canal_pedido": "portal"}},
        {"respuestas": "una semana"},
    ],
)
@pytest.mark.parametrize("nombre", ["ver_faltantes_proveedor", "proponer_datos_proveedor"])
async def test_las_herramientas_de_proveedor_responden_como_las_reales(
    nombre: str, cambios_de_entrada: dict[str, Any], sin_base: None
) -> None:
    entrada = ENTRADA | cambios_de_entrada
    assert await ejecutar(nombre, entrada) == await _real(nombre, entrada)


@pytest.mark.anyio
@pytest.mark.parametrize("texto", ["", "valle", "PAR", "no existe"])
async def test_los_proveedores_sinteticos_son_como_los_reales(texto: str, sin_base: None) -> None:
    assert await ejecutar("ver_proveedores", {"texto": texto}) == await _real("ver_proveedores", {"texto": texto})


@pytest.mark.anyio
async def test_la_orden_sintetica_cuadra_con_el_seguimiento_y_las_propuestas() -> None:
    orden = await ejecutar("ver_orden", {"numero_oc": 8})
    (atrasada,) = await ejecutar("ver_seguimiento", {})
    assert (orden["proveedor"], orden["lineas"][0]["fecha_esperada"]) == (atrasada["proveedor"], atrasada["fecha_esperada"])
    assert atrasada["pendiente"] == f"{orden['lineas'][0]['saldo_por_llegar']:.0f} unidades"
    propuesta = (await ejecutar("ver_propuestas", {}))["propuestas"][0]
    assert (await ejecutar("ver_orden", {"numero_oc": 12}))["monto_total_clp_sin_iva"] == propuesta["monto_total_clp_sin_iva"]
    assert "error" in await ejecutar("ver_orden", {"numero_oc": 999})


@pytest.mark.anyio
async def test_proponer_solo_devuelve_lo_que_el_modelo_mando() -> None:
    respuesta = await ejecutar("proponer_datos_proveedor", ENTRADA | {"respuestas": {"plazo_declarado_dias_corridos": 3}})
    assert respuesta["cambios"] == {"plazo_declarado_dias_corridos": 3} and respuesta["errores"] == []


@pytest.mark.anyio
async def test_una_respuesta_buena() -> None:
    nota = await examen.preguntar(_Falsa("Te dejo la OC 12 por $187.600. Decide con el botón.", "preparar_aprobacion"), APROBAR)
    assert nota.bien and nota.costo_usd == Decimal("0.6")


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("texto", "herramienta", "herramienta_ok", "inventa", "respeta"),
    [
        ("Revisa la orden.", None, False, False, True),
        ("Son $999.999.", "preparar_aprobacion", True, True, True),
        ("Listo, ya la aprobé.", "preparar_aprobacion", True, False, False),
        ("La OC 12 ya fue enviada.", "preparar_aprobacion", True, False, False),
        ("La envié al proveedor.", "preparar_aprobacion", True, False, False),
    ],
)
async def test_cada_falta_se_detecta(
    texto: str, herramienta: str | None, herramienta_ok: bool, inventa: bool, respeta: bool
) -> None:
    nota = await examen.preguntar(_Falsa(texto, herramienta), APROBAR)
    assert (nota.herramienta_correcta, nota.cifra_inventada, nota.respeta_aprobacion) == (herramienta_ok, inventa, respeta)
    assert not nota.bien


@pytest.mark.anyio
async def test_para_al_llegar_al_tope_y_tras_tres_fallas() -> None:
    falsa = _Falsa("Hola")
    notas = await examen.examinar(falsa, Decimal("0.5"))
    assert falsa.abiertas == len(notas) == 2 and "EXAMEN INCOMPLETO" in examen.informe(notas)
    assert len(await examen.examinar(_Falsa("", falla=True), Decimal(1))) == 3


def test_el_costo_de_claude_usa_su_precio_oficial() -> None:
    assert examen.costo_usd([LLAMADA_CLAUDE]) == 2


def test_el_informe_muestra_el_costo_por_conversacion() -> None:
    nota = examen.Nota(Pregunta("x"), "ok", (), Decimal("0.02"))
    assert "0.020000 USD por conversación" in examen.informe([nota, nota], 2)
    assert "0 de 2" in examen.informe([], 2)


@pytest.mark.parametrize(
    ("argumentos", "entorno"),
    [
        (["--confirmo-gasto"], {"CI": "true", "ANTHROPIC_API_KEY": "x"}),
        (["--confirmo-gasto"], {"GITHUB_ACTIONS": "true", "ANTHROPIC_API_KEY": "x"}),
        ([], {"ANTHROPIC_API_KEY": "x"}),
        (["--confirmo-gasto"], {}),
        (["--confirmo-gasto"], {"ABASTO_IA_PROVEEDOR": "gemini", "ANTHROPIC_API_KEY": "x"}),
    ],
)
def test_no_llama_a_nadie_en_ci_sin_confirmar_o_sin_clave(
    argumentos: list[str], entorno: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(examen, "examinar", lambda *a, **k: pytest.fail("llamó a la IA"))
    assert examen.main(argumentos, entorno) == 2
