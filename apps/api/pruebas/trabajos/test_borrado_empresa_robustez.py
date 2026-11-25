"""Robustez del borrado de una empresa (revisión independiente): candados, plazo en la base, carreras, avisos y redacción.

Todos los datos son sintéticos. Se usan los roles `abasto_api` y `abasto_worker`; `postgres` solo prepara y comprueba.
"""

import threading
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import procrastinate
import psycopg
import pytest
from datos.dos_empresas import FABRICAS
from procrastinate.testing import InMemoryConnector
from psycopg.types.json import Jsonb
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from trabajos.test_borrado_empresa import Mundo, foto, mundo, programar  # noqa: F401 -- las fixtures se registran al importarlas
from utiles_correo import AdaptadorFalso, ejecutar_sql, escenario, fila, filas  # noqa: F401
from utiles_puerta import fijar_contexto

from abasto_api.bd.adaptador import sesion_de_empresa
from abasto_api.correo.mensaje import ErrorEnvioTemporal
from abasto_api.empresas.eliminacion import alertar_atrasados
from abasto_api.plataforma import resumen
from abasto_api.trabajos import borrado_empresa
from abasto_api.trabajos.borrado_empresa import borrar_datos, pasada, registrar_borrado_de_empresas
from abasto_api.trabajos.contexto import contexto_de_trabajo

_CLAVE = "hashtextextended('empresa.eliminar:' || %s::text, 0)"


# --------------------------------------------------------------------------------------------- 1. candados y alerta externa


def test_el_trabajo_no_deja_un_candado_de_la_cola(config_migrada: Any) -> None:
    """Un proceso muerto deja el trabajo `doing`: con `lock` de Procrastinate nadie más borraría nada."""
    app = procrastinate.App(connector=InMemoryConnector())
    registrar_borrado_de_empresas(app, None, None)  # type: ignore[arg-type]
    for nombre in ("empresa.eliminar", "mantencion.borrados_atrasados"):
        assert app.tasks[nombre].lock is None
        assert app.tasks[nombre].queueing_lock == nombre  # solo frena los que esperan (`todo`), no los que corren


@pytest.mark.bd
async def test_otro_proceso_con_la_empresa_tomada_no_estorba_y_si_muere_se_recupera(escenario: Any) -> None:  # noqa: F811
    admin, a, b = escenario.admin, escenario.a, escenario.b
    programar(admin, a.id)
    programar(admin, b.id)
    otro = psycopg.connect(escenario.urls.trabajador)
    otro.execute(f"SELECT pg_advisory_xact_lock({_CLAVE})", (a.id,))
    resultado = await pasada(escenario.motores.trabajador, AdaptadorFalso(), escenario.opciones, "t1")
    assert (resultado.eliminadas, resultado.en_espera, resultado.fallidas) == (1, 1, 0)  # B no espera por A
    assert fila(admin, "SELECT estado FROM abasto.empresa WHERE id = %s", a.id) == ("por_eliminar",)
    otro.close()  # el proceso muere: la base suelta el candado sola
    resultado = await pasada(escenario.motores.trabajador, AdaptadorFalso(), escenario.opciones, "t2")
    assert resultado.eliminadas == 1


@pytest.mark.bd
async def test_la_alerta_de_atraso_no_depende_del_trabajo_que_borra(escenario: Any) -> None:  # noqa: F811
    admin, a, b = escenario.admin, escenario.a, escenario.b
    programar(admin, a.id, atraso_minutos=25 * 60)
    programar(admin, b.id, atraso_minutos=23 * 60)
    for motor in (escenario.motores.trabajador, escenario.motores.api, escenario.motores.api):
        assert await alertar_atrasados(motor, "t") == 1
    assert filas(admin, "SELECT empresa_id, estado FROM abasto.alerta_plataforma WHERE tipo = 'borrado_fallido'") == [
        (a.id, "abierta")
    ]


# ------------------------------------------------------------------------------------------------- 3. el plazo, en la base


def _como(con: psycopg.Connection[Any], empresa: UUID | None) -> None:
    if empresa is None:
        fijar_contexto(con, rol="plataforma", es_plataforma=True, actor_tipo="super_admin")
    else:
        fijar_contexto(con, empresa_id=empresa, rol="administrador", actor_tipo="usuario")


_PEDIR = (
    "UPDATE abasto.empresa SET estado = 'por_eliminar', estado_antes_de_eliminar = 'activa', "
    "eliminacion_pedida_en = now() - interval '1 year', eliminacion_pedida_por_tipo = 'administrador', "
    "eliminacion_programada_en = now() - interval '1 day' WHERE id = %s"
)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-081.CA2")
@pytest.mark.parametrize("plataforma", [False, True])
def test_la_api_no_puede_acortar_el_plazo(mundo: Mundo, plataforma: bool) -> None:  # noqa: F811
    a = mundo.datos.a.id
    contexto = None if plataforma else a
    with psycopg.connect(mundo.base.api) as con:
        _como(con, contexto)
        con.execute(_PEDIR, (a,))
        con.commit()
        (reciente, gracia) = con.execute("SELECT 1, 1").fetchone() or (0, 0)  # la sesión sigue viva
        assert (reciente, gracia) == (1, 1)
        con.rollback()
        for cambio in (
            "eliminacion_programada_en = eliminacion_programada_en - interval '1 minute'",
            "eliminacion_programada_en = now()",
            "estado = 'eliminada', eliminada_en = now()",
        ):
            _como(con, contexto)
            with pytest.raises(psycopg.errors.RaiseException, match="(?s)^TRANSICION_NO_PERMITIDA.*ELIMINACION_"):
                con.execute(f"UPDATE abasto.empresa SET {cambio} WHERE id = %s", (a,))
            con.rollback()
        _como(con, contexto)  # la fecha del pedido tampoco se mueve, y alargar sí se puede
        con.execute(
            "UPDATE abasto.empresa SET eliminacion_pedida_en = now() - interval '1 year', "
            "eliminacion_programada_en = eliminacion_programada_en + interval '1 day' WHERE id = %s",
            (a,),
        )
        con.commit()
    pedida_hace, plazo = fila(
        mundo.base.admin,
        "SELECT now() - eliminacion_pedida_en < interval '10 minutes', eliminacion_programada_en - eliminacion_pedida_en "
        ">= interval '15 days' FROM abasto.empresa WHERE id = %s",
        a,
    )
    assert (pedida_hace, plazo) == (True, True)


@pytest.mark.bd
def test_el_plazo_tiene_un_piso_aunque_la_configuracion_diga_cero(mundo: Mundo) -> None:  # noqa: F811
    a, admin = mundo.datos.a.id, mundo.base.admin
    with psycopg.connect(admin) as con:
        fijar_contexto(con, rol="plataforma", es_plataforma=True, actor_tipo="super_admin")
        con.execute(
            "INSERT INTO abasto.configuracion_plataforma (clave, valor, vigente_desde, motivo) "
            "VALUES ('eliminacion_gracia_dias_corridos', %s, now(), 'Cambio de la prueba')",
            (Jsonb(0),),
        )
    with psycopg.connect(mundo.base.api) as con:
        _como(con, a)
        con.execute(_PEDIR, (a,))
    assert fila(
        admin,
        "SELECT eliminacion_programada_en >= eliminacion_pedida_en + interval '7 days' FROM abasto.empresa WHERE id = %s",
        a,
    ) == (True,)


_LLAMADAS = (
    "SELECT app.eliminar_datos_empresa_lote(CAST(:e AS uuid), 'venta', 10)",
    "SELECT count(*) FROM app.dar_de_baja_miembros_empresa(CAST(:e AS uuid), false)",
    "SELECT app.finalizar_eliminacion_empresa(CAST(:e AS uuid))",
)


@pytest.mark.bd
async def test_las_funciones_vuelven_a_comprobar_el_piso(mundo: Mundo) -> None:  # noqa: F811
    """Aunque alguien lograra dejar vencida la fecha, un pedido de hace menos de 7 días no se borra."""
    a, admin = mundo.datos.a.id, mundo.base.admin
    programar(admin, a, pedida_hace_dias=6)
    antes = foto(admin, a)
    for llamada in _LLAMADAS:
        with pytest.raises(DBAPIError, match="ELIMINACION_NO_PERMITIDA"):
            async with sesion_de_empresa(mundo.motores.trabajador, contexto_de_trabajo(a, "t", None)) as sesion:
                await sesion.execute(text(llamada), {"e": a})
    assert foto(admin, a) == antes


# ------------------------------------------------------------------------------------------------------------ 5. carreras


@pytest.mark.bd
async def test_una_empresa_eliminada_no_recibe_mas_filas(mundo: Mundo) -> None:  # noqa: F811
    a, admin = mundo.datos.a, mundo.base.admin
    programar(admin, a.id)
    await borrar_datos(mundo.motores.trabajador, a.id, "t1", 1000)
    con_disparador = {
        str(t)
        for (t,) in filas(
            admin,
            "SELECT c.relname FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid JOIN pg_proc p ON p.oid = t.tgfoid "
            "WHERE p.proname = 'rechazar_empresa_eliminada'",
        )
    }
    assert con_disparador == set(foto(admin, a.id))  # toda tabla con `empresa_id`, del catálogo
    for url in (mundo.base.api, mundo.base.trabajador):
        with psycopg.connect(url) as con:
            fijar_contexto(con, empresa_id=a.id, rol="sistema", actor_tipo="sistema")
            with pytest.raises(psycopg.errors.ForeignKeyViolation, match="EMPRESA_ELIMINADA"):
                con.execute(
                    "INSERT INTO abasto.auditoria (empresa_id, actor_tipo, accion, entidad, canal) "
                    "VALUES (%s, 'sistema', 'exportacion.generada', 'empresa', 'web')",
                    (a.id,),
                )
    await resumen.refrescar_una(mundo.motores.api, a.id, "t")  # el panel abierto no revive la fila de resumen
    assert {t: n for t, n in foto(admin, a.id).items() if n} == {}


@pytest.mark.bd
async def test_una_escritura_que_llega_durante_el_cierre_se_rechaza(mundo: Mundo) -> None:  # noqa: F811
    a, admin = mundo.datos.a.id, mundo.base.admin
    programar(admin, a)
    with pytest.MonkeyPatch.context() as parche:
        parche.setattr(borrado_empresa, "_FINALIZAR", text("SELECT 1"))
        await borrar_datos(mundo.motores.trabajador, a, "t1", 1000)
    errores: list[str] = []

    def escribir() -> None:
        try:
            with psycopg.connect(mundo.base.api) as con:
                fijar_contexto(con, empresa_id=a, rol="sistema", actor_tipo="sistema")
                con.execute(
                    "INSERT INTO abasto.auditoria (empresa_id, actor_tipo, accion, entidad, canal) "
                    "VALUES (%s, 'sistema', 'exportacion.generada', 'empresa', 'web')",
                    (a,),
                )
        except psycopg.Error as error:
            errores.append(str(error))

    with psycopg.connect(mundo.base.trabajador) as cierre:
        fijar_contexto(cierre, empresa_id=a, rol="sistema", actor_tipo="sistema")
        cierre.execute("SELECT app.finalizar_eliminacion_empresa(%s)", (a,))
        hilo = threading.Thread(target=escribir)
        hilo.start()
        hilo.join(2)
        assert hilo.is_alive()  # espera el candado de la fila de la empresa
        cierre.commit()
        hilo.join(20)
    assert len(errores) == 1 and "EMPRESA_ELIMINADA" in errores[0]
    assert {t: n for t, n in foto(admin, a).items() if n} == {}


@pytest.mark.bd
def test_las_tres_funciones_toman_la_fila_de_la_empresa(mundo: Mundo) -> None:  # noqa: F811
    """Con `FOR UPDATE` una escritura en curso (que toma `FOR KEY SHARE` por su clave foránea) y el borrado no se cruzan."""
    a = mundo.datos.a.id
    programar(mundo.base.admin, a)
    with psycopg.connect(mundo.base.api) as escritura:
        fijar_contexto(escritura, empresa_id=a, rol="sistema", actor_tipo="sistema")
        escritura.execute(
            "INSERT INTO abasto.auditoria (empresa_id, actor_tipo, accion, entidad, canal) "
            "VALUES (%s, 'sistema', 'empresa.cambio', 'empresa', 'web')",
            (a,),
        )
        for llamada in (
            "SELECT app.eliminar_datos_empresa_lote(%s, 'venta', 10)",
            "SELECT count(*) FROM app.dar_de_baja_miembros_empresa(%s, true)",
            "SELECT app.finalizar_eliminacion_empresa(%s)",
        ):
            with psycopg.connect(mundo.base.trabajador) as con:
                fijar_contexto(con, empresa_id=a, rol="sistema", actor_tipo="sistema")
                con.execute("SET LOCAL lock_timeout = '300ms'")
                with pytest.raises(psycopg.errors.LockNotAvailable):
                    con.execute(llamada, (a,))


# ------------------------------------------------------------------------------------------- 7. avisos durables y recordatorio


def _plantillas(adaptador: AdaptadorFalso, plantilla: str) -> list[str]:
    return sorted(m.destinatario for m in adaptador.mensajes if m.plantilla == plantilla)


_ADMINS_A = ["admin1.a@abasto.test", "admin2.a@abasto.test"]


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-081.CA4", "RF-PLAT-082.CA2")
async def test_los_avisos_salen_aunque_la_cola_se_haya_perdido_y_una_sola_vez(escenario: Any) -> None:  # noqa: F811
    admin, a = escenario.admin, escenario.a
    programar(admin, a.id, vencido=False, faltan_minutos=10 * 24 * 60)
    correo = AdaptadorFalso([ErrorEnvioTemporal()])
    await pasada(escenario.motores.trabajador, correo, escenario.opciones, "t1")
    ejecutar_sql(admin, "UPDATE abasto.envio_correo SET actualizado_en = actualizado_en")  # sin cambios: sigue tomada
    with psycopg.connect(admin, autocommit=True) as con, con.transaction():
        con.execute("SET LOCAL session_replication_role = replica")
        con.execute("UPDATE abasto.envio_correo SET actualizado_en = actualizado_en - interval '20 minutes'")
    for trabajo in ("t2", "t3"):
        await pasada(escenario.motores.trabajador, correo, escenario.opciones, trabajo)
    enviados = [m.destinatario for m in correo.mensajes if m.plantilla == "borrado_programado"]
    assert sorted(set(enviados)) == _ADMINS_A and len(enviados) == 3  # uno se reintentó
    assert _plantillas(correo, "borrado_recordatorio") == []  # faltan 10 días

    with psycopg.connect(escenario.urls.api) as con:
        _como(con, a.id)
        con.execute(
            "UPDATE abasto.empresa SET estado = 'activa', estado_antes_de_eliminar = NULL, eliminacion_pedida_en = NULL, "
            "eliminacion_pedida_por = NULL, eliminacion_pedida_por_tipo = NULL, eliminacion_programada_en = NULL WHERE id = %s",
            (a.id,),
        )
    for trabajo in ("t4", "t5"):
        await pasada(escenario.motores.trabajador, correo, escenario.opciones, trabajo)
    assert _plantillas(correo, "borrado_cancelado") == _ADMINS_A


@pytest.mark.bd
async def test_recuerda_tres_dias_antes_una_sola_vez(escenario: Any) -> None:  # noqa: F811
    programar(escenario.admin, escenario.a.id, vencido=False, faltan_minutos=3 * 24 * 60 - 5)
    correo = AdaptadorFalso()
    for trabajo in ("t1", "t2"):
        await pasada(escenario.motores.trabajador, correo, escenario.opciones, trabajo)
    assert _plantillas(correo, "borrado_recordatorio") == _ADMINS_A
    (mensaje, *_) = [m for m in correo.mensajes if m.plantilla == "borrado_recordatorio"]
    assert "/empresa-por-eliminar" in mensaje.texto


# --------------------------------------------------------------------------------- 8. sin texto libre · 9. la despedida es verdad


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-028.CA3")
async def test_la_auditoria_de_plataforma_queda_sin_texto_libre(escenario: Any) -> None:  # noqa: F811
    admin, a, b = escenario.admin, escenario.a, escenario.b
    for empresa in (a, b):
        ejecutar_sql(
            admin,
            "INSERT INTO abasto.auditoria (empresa_id, actor_tipo, accion, entidad, entidad_id, antes, despues, detalle, canal) "
            "VALUES (NULL, 'super_admin', 'empresa.borrado_programado', 'empresa', %s, %s, %s, %s, 'web')",
            empresa.id,
            Jsonb({"nota": "Juana Soto"}),
            Jsonb({"id": str(empresa.id)}),
            Jsonb({"empresa_id": str(empresa.id), "motivo": "pidió Juana Soto", "referencia_pedido_escrito": "PED-20261120-01"}),
        )
    programar(admin, a.id)
    (antes,) = fila(admin, "SELECT count(*) FROM abasto.auditoria WHERE empresa_id IS NULL")
    await pasada(escenario.motores.trabajador, AdaptadorFalso(), escenario.opciones, "t1")
    quedan = filas(
        admin,
        "SELECT actor_tipo, antes, despues, detalle FROM abasto.auditoria WHERE accion = 'empresa.borrado_programado' "
        "AND entidad_id = %s AND empresa_id IS NULL",
        a.id,
    )
    assert quedan == [
        ("super_admin", None, None, {"empresa_id": str(a.id), "redactada": True, "referencia_pedido_escrito": "PED-20261120-01"})
    ]  # el hecho queda, el texto no
    (despues,) = fila(admin, "SELECT count(*) FROM abasto.auditoria WHERE empresa_id IS NULL")
    assert despues > antes  # no se pierde ninguna fila
    assert fila(admin, "SELECT count(*) FROM abasto.auditoria WHERE to_jsonb(auditoria)::text LIKE '%%Juana%%'") == (
        1,
    )  # la de B


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-083.CA4")
async def test_la_despedida_dice_lo_que_va_a_pasar(escenario: Any) -> None:  # noqa: F811
    programar(escenario.admin, escenario.a.id)
    correo = AdaptadorFalso()
    await pasada(escenario.motores.trabajador, correo, escenario.opciones, "t1")
    mensajes = [m for m in correo.mensajes if m.plantilla == "empresa_eliminada"]
    assert mensajes
    for m in mensajes:
        assert m.asunto.startswith("Vamos a eliminar ")
        assert "Vamos a eliminar" in m.texto and "eliminamos" not in m.texto.lower() and "fue eliminada" not in m.texto


# -------------------------------------------------------------------------------------------------------------- sesiones


@pytest.mark.bd
async def test_las_sesiones_de_quien_sigue_en_otra_empresa_sueltan_la_eliminada(escenario: Any) -> None:  # noqa: F811
    admin, a, b = escenario.admin, escenario.a, escenario.b
    vence = datetime(2030, 1, 1, tzinfo=UTC)
    for sid, usuario, empresa in (("s-a", a.comprador, a.id), ("s-b", b.comprador, b.id), ("s-admin", a.admin1, a.id)):
        ejecutar_sql(
            admin,
            'INSERT INTO better_auth.session (id, token, "userId", "activeOrganizationId", "expiresAt", "createdAt", '
            '"updatedAt") '
            "SELECT %s, %s, auth_user_id, %s, %s, now(), now() FROM abasto.usuario WHERE id = %s",
            sid,
            f"token-de-prueba-{sid}",
            str(empresa),
            vence,
            usuario,
        )
    programar(admin, a.id)
    await pasada(escenario.motores.trabajador, AdaptadorFalso(), escenario.opciones, "t1")
    assert dict(filas(admin, 'SELECT id, "activeOrganizationId" FROM better_auth.session')) == {"s-a": None, "s-b": str(b.id)}


def test_las_fabricas_cubren_lo_que_se_borra() -> None:
    assert set(borrado_empresa.ORDEN_DE_BORRADO) <= set(FABRICAS)
