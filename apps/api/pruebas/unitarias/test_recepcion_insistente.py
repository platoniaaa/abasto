"""Las reglas puras de la pregunta diaria de recepción (04 RF-COM-035; compras/recepcion_insistente.py)."""

from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from abasto_api.compras import recepcion_insistente as ri
from abasto_api.compras.ordenes import LineaRecibida
from abasto_api.errores import ErrorAbasto
from abasto_motor.calendario import Calendario

LUNES = date(2026, 12, 7)
MARTES = date(2026, 12, 8)  # feriado (Inmaculada Concepción) en el calendario de prueba
MIERCOLES = date(2026, 12, 9)
JUEVES = date(2026, 12, 10)
VIERNES = date(2026, 12, 11)
SABADO = date(2026, 12, 12)
LUNES_SIGUIENTE = date(2026, 12, 14)
CAL = Calendario(feriados={MARTES: "nacional"})


def _linea(codigo: str, saldo: str) -> ri.LineaSaldo:
    return ri.LineaSaldo(uuid4(), codigo, f"Producto {codigo}", "unidad", Decimal(saldo))


def test_fecha_esperada_prioriza_el_proveedor_luego_la_linea_y_al_final_el_respaldo() -> None:
    b, c, d = date(2026, 12, 2), date(2026, 12, 3), date(2026, 12, 4)
    assert ri.fecha_efectiva(None, b, c, d) == b
    assert ri.fecha_efectiva(None, None, c, d) == c
    assert ri.fecha_efectiva(None, None, None, d) == d
    assert ri.fecha_efectiva(None, None, None, None) is None


def test_preguntar_desde_solo_corre_la_fecha_hacia_adelante() -> None:
    # «No ha llegado» sin fecha el lunes: se pregunta el miércoles (el martes es feriado), aunque la esperada ya pasó.
    assert ri.fecha_efectiva(MIERCOLES, date(2026, 12, 4), None, None) == MIERCOLES
    assert ri.fecha_efectiva(MIERCOLES, None, None, None) == MIERCOLES
    # Después el proveedor confirma para el lunes siguiente: esa fecha manda y no se pregunta antes.
    assert ri.fecha_efectiva(MIERCOLES, LUNES_SIGUIENTE, None, None) == LUNES_SIGUIENTE
    assert ri.fecha_efectiva(MIERCOLES, None, LUNES_SIGUIENTE, None) == LUNES_SIGUIENTE


def test_la_serie_de_una_fecha_esperada_anterior_no_cuenta() -> None:
    # Cinco avisos desde el lunes y el proveedor confirma para el lunes siguiente: ese día la serie parte de cero.
    assert ri.serie_vigente(LUNES, ri.MAX_AVISOS, LUNES_SIGUIENTE) == (None, 0, True)
    assert ri.serie_vigente(LUNES, 2, MIERCOLES) == (None, 0, True)
    # La serie de la fecha vigente sigue contando.
    assert ri.serie_vigente(LUNES, 2, LUNES) == (LUNES, 2, False)
    assert ri.serie_vigente(MIERCOLES, 2, LUNES) == (MIERCOLES, 2, False)
    assert ri.serie_vigente(None, 0, LUNES) == (None, 0, False)


def test_toca_preguntar_hoy_o_si_ya_paso_y_no_antes() -> None:
    assert ri.toca_preguntar(LUNES, LUNES)
    assert ri.toca_preguntar(date(2026, 12, 1), LUNES)
    assert not ri.toca_preguntar(MIERCOLES, LUNES)
    assert not ri.toca_preguntar(None, LUNES)


def test_dia_de_insistencia_cuenta_dias_habiles_de_la_sucursal() -> None:
    assert ri.dia_insistencia(CAL, LUNES, LUNES) == 1
    assert ri.dia_insistencia(CAL, LUNES, MIERCOLES) == 2  # el martes es feriado
    assert ri.dia_insistencia(CAL, LUNES, JUEVES) == 3
    assert ri.dia_insistencia(CAL, LUNES, LUNES_SIGUIENTE) == 5


def test_avisa_un_dia_habil_una_sola_vez_y_corta_en_cinco() -> None:
    assert ri.debe_avisar(CAL, LUNES, None, 0)
    assert not ri.debe_avisar(CAL, SABADO, None, 0)  # no hábil
    assert not ri.debe_avisar(CAL, MARTES, LUNES, 1)  # feriado
    assert not ri.debe_avisar(CAL, LUNES, LUNES, 1)  # ya avisó hoy
    assert ri.debe_avisar(CAL, MIERCOLES, LUNES, 1)
    assert ri.debe_avisar(CAL, VIERNES, JUEVES, 4)
    assert not ri.debe_avisar(CAL, LUNES_SIGUIENTE, VIERNES, ri.MAX_AVISOS)


def test_escala_al_encargado_de_compras_desde_el_tercer_dia_o_sin_encargado_de_sucursal() -> None:
    assert not ri.escalar(1, hay_encargado=True)
    assert not ri.escalar(2, hay_encargado=True)
    assert ri.escalar(3, hay_encargado=True)
    assert ri.escalar(1, hay_encargado=False)


def test_alerta_fija_y_dias_sin_confirmar_en_dias_corridos() -> None:
    assert not ri.alerta_fija(4)
    assert ri.alerta_fija(5)
    assert ri.dias_sin_confirmar(None, LUNES) == 0
    assert ri.dias_sin_confirmar(LUNES, LUNES_SIGUIENTE) == 7


def test_siguiente_dia_habil_no_es_hoy_aunque_hoy_sea_habil() -> None:
    assert ri.siguiente_dia_habil(CAL, LUNES) == MIERCOLES  # salta el feriado
    assert ri.siguiente_dia_habil(CAL, VIERNES) == LUNES_SIGUIENTE
    assert ri.siguiente_dia_habil(CAL, SABADO) == LUNES_SIGUIENTE


def test_textos_exactos_de_la_pregunta_y_del_aviso() -> None:
    assert ri.texto_pregunta(12, "Ferretería Sur", "Casa matriz") == "¿Llegó el pedido N.º 12 de Ferretería Sur a Casa matriz?"
    assert (
        ri.texto_pregunta(12, "Ferretería Sur", "Casa matriz", "confirmar_inferida")
        == "¿Confirmas que llegó el pedido N.º 12 de Ferretería Sur a Casa matriz?"
    )
    pregunta = ri.texto_pregunta(12, "Ferretería Sur", "Casa matriz")
    assert ri.texto_aviso(pregunta, 2, 1) == pregunta
    assert ri.texto_aviso(pregunta, 3, 3) == f"{pregunta} Lleva 3 días sin respuesta."
    assert ri.texto_fecha(date(2026, 12, 9)) == "09-12-2026"


def test_llego_completo_recibe_el_saldo_de_cada_linea_con_saldo() -> None:
    a, b = _linea("A1", "48"), _linea("B1", "0")
    assert ri.lineas_completo([a, b]) == [LineaRecibida(a.linea_id, Decimal("48"))]


def test_llego_parcial_exige_una_cantidad_y_no_mas_de_lo_que_faltaba() -> None:
    a, b = _linea("A1", "10"), _linea("B1", "4")
    with pytest.raises(ErrorAbasto) as vacio:
        ri.validar_parcial([a, b], [LineaRecibida(a.linea_id, Decimal(0))])
    assert vacio.value.mensaje == 'Indica al menos una cantidad recibida o elige "No ha llegado".'
    with pytest.raises(ErrorAbasto) as demas:
        ri.validar_parcial([a, b], [LineaRecibida(b.linea_id, Decimal("4.5"))])
    assert demas.value.mensaje == "En B1 llegaron más unidades de las que faltaban (4). Revisa la cantidad."
    ok = ri.validar_parcial([a, b], [LineaRecibida(a.linea_id, Decimal(3)), LineaRecibida(b.linea_id, Decimal(0))])
    assert ok == [LineaRecibida(a.linea_id, Decimal(3))]


def test_llego_parcial_rechaza_lineas_que_ya_no_esperan_nada() -> None:
    a = _linea("A1", "10")  # `lineas` trae solo las con saldo: la que ya llegó entera no está
    with pytest.raises(ErrorAbasto) as sin_saldo:
        ri.validar_parcial([a], [LineaRecibida(a.linea_id, Decimal(5)), LineaRecibida(uuid4(), Decimal(50))])
    assert sin_saldo.value.mensaje == ri.TEXTO_LINEA_SIN_SALDO


def test_no_ha_llegado_ofrece_el_seguimiento_solo_atrasada_y_a_quien_puede_enviar() -> None:
    assert ri._cola_no_llego(atrasada=True, puede_enviar=True) == (ri.TEXTO_OFERTA_SEGUIMIENTO, True)
    assert ri._cola_no_llego(atrasada=False, puede_enviar=True) == (ri.TEXTO_SIN_ATRASO, False)
    assert ri._cola_no_llego(atrasada=True, puede_enviar=False) == (ri.TEXTO_ENCARGADO, False)


async def test_hoy_no_hay_recepciones_inferidas_que_confirmar() -> None:
    assert await ri.inferidas_pendientes(None, [uuid4()]) == {}  # type: ignore[arg-type]


def test_la_entrada_de_la_ruta_exige_cantidades_solo_con_parcial_y_fecha_nueva_solo_con_no_llego() -> None:
    from pydantic import ValidationError  # noqa: PLC0415

    from abasto_api.rutas.compras import RespuestaRecepcionEntrada  # noqa: PLC0415

    linea = {"linea_id": str(uuid4()), "cantidad": "2"}
    sin_cantidades = RespuestaRecepcionEntrada.model_validate({"respuesta": "parcial"})
    assert sin_cantidades.a_respuesta(LUNES) == ri.Parcial(LUNES, (), None)  # lo rechaza el servicio con su texto
    with pytest.raises(ValidationError):
        RespuestaRecepcionEntrada.model_validate({"respuesta": "completo", "lineas": [linea]})
    with pytest.raises(ValidationError):
        RespuestaRecepcionEntrada.model_validate({"respuesta": "parcial", "lineas": [linea], "fecha_nueva": "2026-12-09"})
    assert RespuestaRecepcionEntrada.model_validate({"respuesta": "completo"}).a_respuesta(LUNES) == ri.Completo(LUNES, None)
    no_llego = RespuestaRecepcionEntrada.model_validate({"respuesta": "no_llego", "fecha_nueva": "2026-12-09"})
    assert no_llego.a_respuesta(LUNES) == ri.NoLlego(MIERCOLES)
    parcial = RespuestaRecepcionEntrada.model_validate({"respuesta": "parcial", "lineas": [linea], "numero_documento": " 77 "})
    assert parcial.a_respuesta(LUNES) == ri.Parcial(LUNES, (LineaRecibida(UUID(linea["linea_id"]), Decimal(2)),), "77")


class _SesionQueAnota:
    """Una sesión falsa que anota cada sentencia que recibe (sin base)."""

    def __init__(self) -> None:
        self.sentencias: list[tuple[str, dict[str, object]]] = []

    async def execute(self, sentencia: object, parametros: dict[str, object] | None = None) -> None:
        self.sentencias.append((str(sentencia), dict(parametros or {})))


async def test_la_confirmacion_del_proveedor_borra_el_preguntar_desde_viejo_y_reinicia_la_serie(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace  # noqa: PLC0415

    from abasto_api.compras import proveedor_confirma  # noqa: PLC0415

    orden_id = uuid4()
    fila = SimpleNamespace(
        id=orden_id, numero=7, proveedor="Ferretería Sur", proveedor_confirmada_en=None, fecha_esperada=LUNES_SIGUIENTE
    )

    async def orden_del_enlace(*_: object, **__: object) -> SimpleNamespace:
        return fila

    async def auditar(*_: object, **__: object) -> UUID:
        return uuid4()

    monkeypatch.setattr(proveedor_confirma, "_orden_del_enlace", orden_del_enlace)
    monkeypatch.setattr(proveedor_confirma, "registrar_auditoria", auditar)
    sesion = _SesionQueAnota()
    # La persona había dicho «No ha llegado» con fecha nueva el lunes siguiente; el proveedor confirma para el miércoles.
    await proveedor_confirma.confirmar(sesion, None, MIERCOLES, LUNES)  # type: ignore[arg-type]
    ((sql, parametros),) = [s for s in sesion.sentencias if "orden_compra_pregunta_recepcion" in s[0]]
    assert "preguntar_desde = NULL" in sql and "primera_pregunta_dia = NULL" in sql and "avisos_enviados = 0" in sql
    assert "ultimo_aviso_dia" not in sql  # si ya se avisó hoy, no se avisa dos veces
    assert parametros == {"o": orden_id}
    # Sin el preguntar_desde viejo, la pregunta vuelve el miércoles confirmado y la serie parte de cero.
    assert ri.fecha_efectiva(None, MIERCOLES, LUNES_SIGUIENTE, None) == MIERCOLES
    assert ri.serie_vigente(None, 0, MIERCOLES) == (None, 0, False)
