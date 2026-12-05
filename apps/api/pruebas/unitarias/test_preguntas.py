"""Abasto como compañero (05 RF-ABA-150 a 153), sin base de datos: plantillas de las preguntas, qué preguntar cada día, el
encargado de compras por defecto y el canal de cada persona."""

from datetime import date, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from abasto_api.abastin import matutino
from abasto_api.canales.preferencia import CanalEfectivo, efectivo
from abasto_api.compras import preguntas
from abasto_api.compras.aprobacion import respuesta_escrita
from abasto_api.compras.encargado import Miembro, resolver
from abasto_api.compras.preguntas import Historial, contador_habiles, decidir

PRINCIPAL = UUID(int=1)
REEMPLAZO = UUID(int=2)
ORDEN = UUID(int=10)
LUNES = date(2026, 12, 7)
MARTES = LUNES + timedelta(days=1)
MIERCOLES = LUNES + timedelta(days=2)
VIERNES = LUNES + timedelta(days=4)
LUNES_SIGUIENTE = LUNES + timedelta(days=7)
HABILES = contador_habiles(set())


# ------------------------------------------------------------------------------------------------------------ plantillas


def test_texto_de_la_pregunta_singular_y_plural_con_pesos() -> None:
    assert preguntas.texto_pregunta("Ferretería Sur", Decimal("480000"), 3) == (
        "¿Envío la orden a Ferretería Sur por $480.000 (3 productos)?"
    )
    assert (
        preguntas.texto_pregunta("Repuestos Ñuble", 1234567.4, 1)
        == "¿Envío la orden a Repuestos Ñuble por $1.234.567 (1 producto)?"
    )


def test_texto_de_espera_y_encabezado() -> None:
    assert preguntas.texto_espera("Ferretería Sur", 2) == "La orden a Ferretería Sur espera tu respuesta hace 2 días."
    assert preguntas.encabezado("Ana", 1) == "Buenos días, Ana. Tengo una orden lista para tu respuesta:"
    assert preguntas.encabezado("Ana", 3) == "Buenos días, Ana. Tengo 3 órdenes listas para tu respuesta:"
    assert preguntas.ayuda_whatsapp(12) == "Responde «dale 12» o «ahora no 12»."


def test_el_texto_libre_de_ahora_no_se_limpia_y_se_recorta() -> None:
    limpio = preguntas.limpiar_texto("Llamar a juan@correo.test o al +56 9 1234 5678 " + "x" * 300)
    assert limpio is not None and len(limpio) <= preguntas.TEXTO_MAX
    assert "juan@correo.test" not in limpio and "1234 5678" not in limpio
    assert preguntas.limpiar_texto("   ") is None and preguntas.limpiar_texto(None) is None


def test_los_motivos_tienen_su_texto() -> None:
    assert dict(preguntas.MOTIVOS) == {
        "sin_plata": "No hay plata por ahora",
        "pedido_por_fuera": "Ya lo pedí por fuera",
        "espero_precio": "Estoy esperando precio",
        "otro": "Otro motivo",
    }


def _preparada(intento: int) -> preguntas.PreguntaPreparada:
    return preguntas.PreguntaPreparada(
        uuid4(), ORDEN, 12, "Ferretería Sur", Decimal(100000), 2, PRINCIPAL, "Ana", "ana@abasto.test", intento, "correo"
    )


def test_la_repregunta_lleva_su_prefijo() -> None:
    assert _preparada(1).texto == "¿Envío la orden a Ferretería Sur por $100.000 (2 productos)?"
    assert _preparada(2).texto.startswith("Te lo pregunto de nuevo: ¿Envío la orden")


# ------------------------------------------------------------------------------------------------- qué preguntar cada día


def test_primera_vez_pregunta_solo_al_encargado() -> None:
    d = decidir(ORDEN, [], PRINCIPAL, REEMPLAZO, LUNES, HABILES)
    assert (d.preguntar_a, d.intento, d.dias_esperando, d.con_espera) == ((PRINCIPAL,), 1, 0, False)


def test_mismo_dia_no_vuelve_a_preguntar() -> None:
    d = decidir(ORDEN, [Historial(PRINCIPAL, LUNES, 1)], PRINCIPAL, REEMPLAZO, LUNES, HABILES)
    assert (d.preguntar_a, d.motivo) == ((), "ya_preguntada_hoy")


def test_al_dia_siguiente_repregunta_una_vez_tambien_al_reemplazo() -> None:
    d = decidir(ORDEN, [Historial(PRINCIPAL, LUNES, 1)], PRINCIPAL, REEMPLAZO, MARTES, HABILES)
    assert (d.preguntar_a, d.intento) == ((PRINCIPAL, REEMPLAZO), 2)
    sin_reemplazo = decidir(ORDEN, [Historial(PRINCIPAL, LUNES, 1)], PRINCIPAL, None, MARTES, HABILES)
    assert sin_reemplazo.preguntar_a == (PRINCIPAL,)


def test_despues_de_dos_intentos_solo_la_linea_de_espera() -> None:
    historial = [Historial(PRINCIPAL, LUNES, 1), Historial(PRINCIPAL, MARTES, 2), Historial(REEMPLAZO, MARTES, 2)]
    d = decidir(ORDEN, historial, PRINCIPAL, REEMPLAZO, MIERCOLES, HABILES)
    assert (d.preguntar_a, d.motivo, d.dias_esperando, d.con_espera) == ((), "agotada", 2, True)


def test_la_espera_cuenta_dias_habiles_sin_fin_de_semana_ni_feriado() -> None:
    historial = [Historial(PRINCIPAL, VIERNES, 1), Historial(PRINCIPAL, LUNES_SIGUIENTE, 2)]
    # Viernes → lunes: un solo día hábil esperando (sábado y domingo no cuentan).
    assert decidir(ORDEN, historial, PRINCIPAL, None, LUNES_SIGUIENTE + timedelta(days=0), HABILES).dias_esperando == 1
    martes = LUNES_SIGUIENTE + timedelta(days=1)
    assert decidir(ORDEN, historial, PRINCIPAL, None, martes, HABILES).dias_esperando == 2
    # Con el lunes feriado, el martes recién lleva un día.
    con_feriado = contador_habiles({LUNES_SIGUIENTE})
    assert decidir(ORDEN, historial, PRINCIPAL, None, martes, con_feriado).dias_esperando == 1


def test_ahora_no_de_hoy_no_vuelve_a_preguntar_y_abre_un_ciclo_nuevo_manana() -> None:
    pospuesta = [Historial(PRINCIPAL, LUNES, 1, "ahora_no")]
    assert decidir(ORDEN, pospuesta, PRINCIPAL, REEMPLAZO, LUNES, HABILES).motivo == "respondida_hoy"
    manana = decidir(ORDEN, pospuesta, PRINCIPAL, REEMPLAZO, MARTES, HABILES)
    assert (manana.preguntar_a, manana.intento, manana.dias_esperando) == ((PRINCIPAL,), 1, 0)


def test_dale_o_aprobacion_pedida_cierran_la_pregunta() -> None:
    for respuesta in ("dale", "pidio_aprobacion"):
        d = decidir(ORDEN, [Historial(PRINCIPAL, LUNES, 1, respuesta)], PRINCIPAL, REEMPLAZO, MIERCOLES, HABILES)
        assert (d.preguntar_a, d.motivo) == ((), "cerrada")


def test_que_preguntar_decide_por_cada_orden() -> None:
    otra = UUID(int=11)
    decisiones = preguntas.que_preguntar(
        {ORDEN: [Historial(PRINCIPAL, LUNES, 1)]}, [ORDEN, otra], PRINCIPAL, REEMPLAZO, MARTES, HABILES
    )
    assert [(d.orden_id, d.intento) for d in decisiones] == [(ORDEN, 2), (otra, 1)]


# ------------------------------------------------------------------------------------------------------ mensaje de la mañana


def _m(**cambios: object) -> matutino.Matutino:
    base = matutino.Matutino(2, Decimal(300000), ("Ferretería Sur", "Repuestos Ñuble"))
    return base if not cambios else matutino.Matutino(**{**base.__dict__, **cambios})


def test_matutino_con_preguntas_pregunta_en_vez_de_informar() -> None:
    p = matutino.Pregunta(ORDEN, 12, "Ferretería Sur", preguntas.texto_pregunta("Ferretería Sur", 100000, 2))
    m = _m(preguntas=(p,), esperas=("La orden a Repuestos Ñuble espera tu respuesta hace 2 días.",))
    texto = matutino.texto(m, "Ana")
    assert texto.startswith("Buenos días, Ana. Tengo una orden lista para tu respuesta: ¿Envío la orden a Ferretería Sur")
    assert "espera tu respuesta hace 2 días" in texto and texto.count("Nada sale al proveedor sin tu «dale».") == 1
    assert "conviene pedir" not in texto
    assert matutino.cuerpo(m).startswith("Tengo una orden lista para tu respuesta:")


def test_matutino_sin_preguntas_mantiene_el_texto_de_siempre() -> None:
    assert matutino.texto(_m(), "Ana").startswith("Buenos días Ana, soy Abasto. Hoy conviene pedir 2 órdenes por $300.000.")
    assert matutino.cuerpo(_m(ordenes=0, total_clp=Decimal(0))) == "Revisé tus datos y hoy no hace falta pedir nada."


# ------------------------------------------------------------------------------------------------- respuestas escritas


def test_ahora_no_escrito_con_el_numero_es_no() -> None:
    assert respuesta_escrita("ahora no 12") == ("no", 12)
    assert respuesta_escrita("Ahora no N° 7.") == ("no", 7)
    for casual in ("ahora no", "sí", "dale", "ahora"):
        assert respuesta_escrita(casual) is None, casual


# ------------------------------------------------------------------------------------------------------ encargado de compras


def _miembro(n: int, rol: str = "administrador", dias: int = 0) -> Miembro:
    return Miembro(UUID(int=n), f"Persona {n}", f"p{n}@abasto.test", rol, datetime(2026, 1, 1) + timedelta(days=dias))


def test_encargado_elegido_si_sigue_valido() -> None:
    miembros = [_miembro(1), _miembro(2, "comprador", 1), _miembro(3, "comprador", 2)]
    d = resolver(UUID(int=2), UUID(int=3), UUID(int=1), miembros)
    assert d is not None and (d.principal.id, d.reemplazo and d.reemplazo.id, d.por_defecto) == (UUID(int=2), UUID(int=3), False)
    assert d.ids == (UUID(int=2), UUID(int=3))


def test_sin_eleccion_es_quien_creo_la_empresa() -> None:
    d = resolver(None, None, UUID(int=2), [_miembro(1), _miembro(2, "comprador", 1)])
    assert d is not None and (d.principal.id, d.reemplazo, d.por_defecto) == (UUID(int=2), None, True)


def test_elegido_que_ya_no_es_valido_cae_en_quien_creo_y_luego_en_el_admin_mas_antiguo() -> None:
    miembros = [_miembro(5, dias=3), _miembro(4, dias=1), _miembro(6, "comprador")]
    # El elegido (9) dejó la empresa y quien la creó (8) tampoco está (alta asistida): el Administrador más antiguo (4).
    d = resolver(UUID(int=9), None, UUID(int=8), miembros)
    assert d is not None and (d.principal.id, d.por_defecto) == (UUID(int=4), True)


def test_reemplazo_invalido_o_igual_al_encargado_se_ignora() -> None:
    miembros = [_miembro(1), _miembro(2, "comprador", 1)]
    assert (d := resolver(UUID(int=1), UUID(int=1), None, miembros)) is not None and d.reemplazo is None
    assert (d := resolver(UUID(int=1), UUID(int=7), None, miembros)) is not None and d.reemplazo is None
    assert resolver(None, None, None, []) is None


# ------------------------------------------------------------------------------------------------------ canal de la persona


def test_canal_efectivo_acotado_por_plan_y_vinculo() -> None:
    todos = ("app", "correo", "whatsapp", "teams")
    assert efectivo("whatsapp", "correo", todos, "+56911112222", "a@b.test").canal == "whatsapp"
    # Sin elección rige el de la empresa.
    assert efectivo(None, "correo", todos, None, "a@b.test") == efectivo("correo", "app", todos, None, "a@b.test")
    # Gratis: solo la app, aunque la persona haya elegido WhatsApp.
    assert efectivo("whatsapp", "correo", ("app",), "+56911112222", "a@b.test").canal == "app"
    # WhatsApp elegido sin número verificado, o correo sin correo: la app.
    assert efectivo("whatsapp", "correo", todos, None, "a@b.test").canal == "app"
    # El canal de la empresa sin destino se mantiene, como antes (el simulado entrega; el real no y queda la tarjeta).
    assert efectivo(None, "whatsapp", todos, None, "a@b.test") == CanalEfectivo("whatsapp", None)
    assert efectivo("correo", "app", todos, None, None).canal == "app"
    assert efectivo("app", "whatsapp", todos, "+56911112222", "a@b.test").canal == "app"
