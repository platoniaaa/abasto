import itertools
from typing import Any
from uuid import UUID

import pytest
from utiles_correo import EncoladorFalso, contexto_de_persona, ejecutar_sql, fila, filas

from abasto_api.avisos.emision import ContenidoEvento, ResultadoEmision, emitir_evento, esperar_encolados
from abasto_api.bd.adaptador import sesion_de_empresa
from abasto_api.correo.buzon import listar_mensajes
from abasto_api.trabajador import crear_app_procrastinate, ejecutar_trabajador
from abasto_api.trabajos.contexto import contexto_de_trabajo
from abasto_api.trabajos.correo import registrar_correo_enviar
from abasto_api.trabajos.encolado import EncoladorProcrastinate

_PROCESO = itertools.count(1)


def contenido(**cambios: Any) -> ContenidoEvento:
    return ContenidoEvento(**({"proceso_id": f"proceso-{next(_PROCESO)}", "texto": "Texto de prueba."} | cambios))


async def emitir(esc, empresa, evento: str, *, encolador=None, contexto=None, **cambios: Any) -> ResultadoEmision:
    ctx = contexto or contexto_de_trabajo(empresa.id, "prueba", None)
    motor = esc.motores.trabajador if ctx.rol == "sistema" else esc.motores.api
    async with sesion_de_empresa(motor, ctx) as sesion:
        resultado = await emitir_evento(
            sesion, evento, contenido(**cambios), encolador=EncoladorFalso() if encolador is None else encolador
        )
    await esperar_encolados()
    return resultado


@pytest.fixture(autouse=True)
def _en_premium(escenario) -> None:
    """Estas pruebas miran el correo de los avisos: desde Gratis para siempre (25-11-2026) los no obligatorios salen por correo
    solo en Premium (`avisos_externos`), así que las dos empresas quedan en Premium. Gratis se prueba en
    `planes/test_gratis_para_siempre.py`."""
    for empresa in (escenario.a, escenario.b):
        ejecutar_sql(
            escenario.admin,
            "INSERT INTO abasto.plan_asignado (empresa_id, plan_id, desde) SELECT %s, id, now() FROM app.plan_vigente('pago')",
            empresa.id,
        )


def total_avisos(esc) -> int:
    return int(fila(esc.admin, "SELECT count(*) FROM abasto.notificacion")[0])


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-113.CA1")
async def test_destinatarios_por_rol(escenario) -> None:
    a = escenario.a
    assert (await emitir(escenario, a, "oc.por_aprobar")).usuarios == {a.admin1, a.admin2}
    assert (await emitir(escenario, a, "oc.atrasada", sucursal_ids=(a.sucursal1,))).usuarios == {
        a.comprador,
        a.admin1,
        a.admin2,
        a.encargado1,
    }
    assert (await emitir(escenario, a, "corrida.exitosa")).usuarios == {
        a.admin1,
        a.admin2,
        a.comprador,
        a.encargado1,
        a.encargado2,
    }
    assert (await emitir(escenario, a, "carga.aceptada", personas=(a.comprador,))).usuarios == {a.comprador}
    assert (
        await emitir(escenario, a, "carga.aceptada", personas=(a.desactivado,))
    ).usuarios == frozenset()  # su membresía no está activa
    assert (
        fila(
            escenario.admin,
            "SELECT count(*) FROM abasto.notificacion WHERE empresa_id = %s AND evento = 'oc.por_aprobar'",
            escenario.b.id,
        )[0]
        == 0
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-113.CA2")
async def test_no_avisa_al_causante(escenario) -> None:
    a, encolador = escenario.a, EncoladorFalso()
    assert (await emitir(escenario, a, "oc.por_aprobar", causante_id=a.admin1)).usuarios == {a.admin2}
    # emitido desde la petición de una persona: esa persona es el causante y el aviso nace en una transacción propia
    # con rol sistema (T7-a)
    contexto = contexto_de_persona(a.id, a.admin1, "administrador")
    resultado = await emitir(escenario, a, "oc.por_aprobar", contexto=contexto, encolador=encolador)
    assert resultado.usuarios == {a.admin2}
    assert [(c["tipo"], c["referencia_id"]) for c in encolador.llamadas] == [
        ("notificacion", resultado.avisos[0].notificacion_id)
    ]


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-113.CA3")
async def test_empresa_no_activa_solo_obligatorios_a_administradores(escenario) -> None:
    a = escenario.a
    suspender = "UPDATE abasto.empresa SET estado = 'suspendida', motivo_suspension = 'pedido_del_cliente' WHERE id = %s"
    programar = (
        "UPDATE abasto.empresa SET estado = 'por_eliminar', motivo_suspension = NULL, estado_antes_de_eliminar = 'activa', "
        "eliminacion_programada_en = now() + interval '14 days' WHERE id = %s"
    )
    for sql in (suspender, programar):
        ejecutar_sql(
            escenario.admin,
            "UPDATE abasto.empresa SET estado = 'activa', motivo_suspension = NULL, estado_antes_de_eliminar = NULL, "
            "eliminacion_programada_en = NULL WHERE id = %s",
            a.id,
        )
        ejecutar_sql(escenario.admin, sql, a.id)
        assert (await emitir(escenario, a, "corrida.exitosa")).usuarios == frozenset()
        assert (await emitir(escenario, a, "oc.por_aprobar")).usuarios == frozenset()
        assert (await emitir(escenario, a, "empresa.suspendida")).usuarios == {a.admin1, a.admin2}
        assert (await emitir(escenario, a, "empresa.plan_cambiado")).usuarios == {a.admin1, a.admin2}


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-113.CA4")
async def test_eventos_al_super_admin(escenario) -> None:
    a = escenario.a
    resultado = await emitir(escenario, a, "empresa.creada")
    assert resultado.usuarios == set(escenario.super_admins)
    assert (
        fila(
            escenario.admin, "SELECT count(*) FROM abasto.notificacion WHERE evento = 'empresa.creada' AND empresa_id = %s", a.id
        )[0]
        == 2
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-113.CA5")
async def test_sin_destinatarios_no_se_crea_ningun_aviso(escenario) -> None:
    antes, encolador = total_avisos(escenario), EncoladorFalso()
    resultado = await emitir(escenario, escenario.a, "carga.aceptada", personas=(), encolador=encolador)
    assert resultado.avisos == () and total_avisos(escenario) == antes and encolador.llamadas == []


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-112.CA1", "RF-PLAT-112.CA2", "RF-PLAT-112.CA4")
async def test_agrupa_los_avisos_de_un_mismo_proceso(escenario) -> None:
    a = escenario.a
    grupo = {
        "proceso_id": "corrida-1",
        "texto": "1 línea de OC quedó atrasada.",
        "texto_agrupado": "{cantidad} líneas de OC quedaron atrasadas",
        "sucursal_ids": (a.sucursal1,),
    }
    for _ in range(12):
        await emitir(escenario, a, "oc.atrasada", **grupo)
    consulta = (
        "SELECT usuario_id, cantidad_agrupada, texto, agrupacion_clave FROM abasto.notificacion "
        "WHERE empresa_id = %s AND evento = 'oc.atrasada'"
    )
    avisos = filas(escenario.admin, consulta, a.id)
    assert {f[0] for f in avisos} == {
        a.comprador,
        a.admin1,
        a.admin2,
        a.encargado1,
    }  # un aviso por destinatario: nunca uno por producto
    assert {(f[1], f[2], f[3]) for f in avisos} == {(12, "12 líneas de OC quedaron atrasadas", "corrida-1")}
    ejecutar_sql(escenario.admin, "UPDATE abasto.notificacion SET leida_en = now() WHERE evento = 'oc.atrasada'")
    await emitir(escenario, a, "oc.atrasada", **grupo)
    assert {(f[1], f[2]) for f in filas(escenario.admin, consulta, a.id)} == {(13, "13 líneas de OC quedaron atrasadas")}
    assert (
        fila(escenario.admin, "SELECT count(*) FROM abasto.notificacion WHERE evento = 'oc.atrasada' AND leida_en IS NOT NULL")[0]
        == 0
    )  # T7-k
    await emitir(escenario, a, "oc.atrasada", **(grupo | {"proceso_id": "corrida-2"}))
    assert len(filas(escenario.admin, consulta, a.id)) == 8
    with pytest.raises(ValueError):
        ContenidoEvento(proceso_id="", texto="Texto de prueba.")  # todo emisor trae el id de su proceso (C8)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-112.CA3")
async def test_un_solo_correo_por_aviso_agrupado(escenario) -> None:
    a, encolador = escenario.a, EncoladorFalso()
    for _ in range(12):
        await emitir(escenario, a, "oc.atrasada", proceso_id="corrida-1", sucursal_ids=(a.sucursal1,), encolador=encolador)
    assert [c["tipo"] for c in encolador.llamadas] == ["notificacion"] * 4
    assert len({c["referencia_id"] for c in encolador.llamadas}) == 4


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-111.CA1", "RF-PLAT-111.CA3")
async def test_requiere_correo_segun_catalogo_y_preferencias(escenario) -> None:
    a, b = escenario.a, escenario.b
    ejecutar_sql(
        escenario.admin,
        "INSERT INTO abasto.preferencia_aviso (usuario_id, evento, por_correo) VALUES "
        "(%s, 'carga.aceptada', true), (%s, 'carga.rechazada', false), (%s, 'empresa.suspendida', false)",
        a.comprador,
        a.comprador,
        a.admin2,
    )

    async def requiere(empresa, evento: str, usuario: UUID) -> bool:
        resultado = await emitir(escenario, empresa, evento, personas=(usuario,))
        return next(x.requiere_correo for x in resultado.avisos if x.usuario_id == usuario)

    # sin preferencia manda el "Correo por defecto" de 01 §7.2
    assert (await requiere(a, "carga.aceptada", a.encargado1), await requiere(a, "carga.rechazada", a.encargado1)) == (
        False,
        True,
    )
    # la preferencia manda sobre el defecto y vale en todas las empresas de la persona (CA3)
    assert [await requiere(e, ev, e.comprador) for e in (a, b) for ev in ("carga.aceptada", "carga.rechazada")] == [
        True,
        False,
        True,
        False,
    ]
    # lo obligatorio sale por correo aunque la persona lo haya apagado
    resultado = await emitir(escenario, a, "empresa.suspendida")
    assert {x.usuario_id: x.requiere_correo for x in resultado.avisos} == {a.admin1: True, a.admin2: True}


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-111.CA1")
async def test_el_correo_se_encola_solo_despues_de_confirmar(escenario) -> None:
    a, encolador, antes = escenario.a, EncoladorFalso(), total_avisos(escenario)
    contexto = contexto_de_trabajo(a.id, "prueba", None)
    async with sesion_de_empresa(escenario.motores.trabajador, contexto) as sesion:
        await emitir_evento(sesion, "carga.rechazada", contenido(personas=(a.comprador,)), encolador=encolador)
        await esperar_encolados()
        assert encolador.llamadas == []  # la transacción aún no se confirma
    await esperar_encolados()
    assert [c["tipo"] for c in encolador.llamadas] == ["notificacion"] and total_avisos(escenario) == antes + 1
    with pytest.raises(RuntimeError):
        async with sesion_de_empresa(escenario.motores.trabajador, contexto) as sesion:
            await emitir_evento(sesion, "carga.rechazada", contenido(personas=(a.comprador,)), encolador=encolador)
            raise RuntimeError("deshacer")
    await esperar_encolados()
    assert len(encolador.llamadas) == 1 and total_avisos(escenario) == antes + 1  # con rollback no queda el aviso ni se encola


@pytest.mark.bd
async def test_si_falla_el_encolado_el_aviso_queda_para_la_reconciliacion(escenario) -> None:
    a = escenario.a
    await emitir(
        escenario, a, "carga.rechazada", personas=(a.comprador,), encolador=EncoladorFalso(error=ConnectionError("cola caída"))
    )
    consulta = (
        "SELECT requiere_correo, enviada_por_correo_en IS NULL FROM abasto.notificacion "
        "WHERE usuario_id = %s AND evento = 'carga.rechazada' ORDER BY creado_en DESC"
    )
    assert fila(escenario.admin, consulta, a.comprador) == (True, True)
    async with sesion_de_empresa(escenario.motores.trabajador, contexto_de_trabajo(a.id, "prueba", None)) as sesion:
        await emitir_evento(
            sesion, "carga.rechazada", contenido(personas=(a.comprador,))
        )  # sin encolador y sin ninguno configurado: ni encola ni falla
    await esperar_encolados()
    # el aviso sembrado y los dos de la prueba, en la empresa A (el comprador también tiene un aviso sembrado en la B)
    propios = "SELECT 1 FROM abasto.notificacion WHERE usuario_id = %s AND empresa_id = %s AND evento = 'carga.rechazada'"
    assert len(filas(escenario.admin, propios, a.comprador, a.id)) == 3


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-111.CA1")
async def test_aviso_de_extremo_a_extremo(escenario) -> None:
    a = escenario.a
    cola = crear_app_procrastinate(escenario.config, escenario.claves)
    registrar_correo_enviar(
        cola, escenario.motores.trabajador, escenario.claves, opciones=escenario.opciones, adaptador=escenario.buzon
    )
    async with cola.open_async():
        resultado = await emitir(escenario, a, "carga.rechazada", personas=(a.comprador,), encolador=EncoladorProcrastinate(cola))
        await ejecutar_trabajador(cola, concurrencia=1, esperar=False)
    [m] = [m for m in listar_mensajes(escenario.carpeta) if m.asunto == "[Abasto] Texto de prueba."]
    assert m.destinatario == a.correo_comprador
    assert fila(
        escenario.admin,
        "SELECT enviada_por_correo_en IS NOT NULL FROM abasto.notificacion WHERE id = %s",
        resultado.avisos[0].notificacion_id,
    ) == (True,)
