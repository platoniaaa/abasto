"""Suscripciones push en la base: RLS por persona y por empresa, emisiÃ³n con preferencias y trabajo `push.enviar` (proto/pwa)."""

import json
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import text
from utiles_correo import EncoladorFalso, contexto_de_persona, ejecutar_sql, fila

from abasto_api.avisos.emision import ContenidoEvento, emitir_evento, esperar_encolados
from abasto_api.bd.adaptador import sesion_de_empresa
from abasto_api.push.envio import PushSimulado
from abasto_api.trabajos.contexto import contexto_de_trabajo
from abasto_api.trabajos.push import enviar_push

P256 = "B" + "x" * 86
AUTH = "a" * 22


class EncoladorConPush(EncoladorFalso):
    def __init__(self) -> None:
        super().__init__()
        self.push: list[UUID] = []

    async def encolar_push(self, *, empresa_id: UUID, notificacion_id: UUID) -> None:
        del empresa_id
        self.push.append(notificacion_id)


async def suscribir(esc: Any, empresa_id: UUID, usuario: UUID, endpoint: str, rol: str = "administrador", **extra: Any) -> None:
    async with sesion_de_empresa(esc.motores.api, contexto_de_persona(empresa_id, usuario, rol)) as sesion:
        await sesion.execute(
            text(
                "INSERT INTO abasto.suscripcion_push (usuario_id, endpoint, clave_p256dh, clave_auth, expira_en) "
                "VALUES (:u, :e, :p, :a, CAST(:x AS timestamptz))"
            ),
            {"u": usuario, "e": endpoint, "p": P256, "a": AUTH, "x": extra.get("expira_en")},
        )


async def contar(esc: Any, empresa_id: UUID, usuario: UUID, rol: str = "administrador") -> int:
    async with sesion_de_empresa(esc.motores.api, contexto_de_persona(empresa_id, usuario, rol)) as sesion:
        return int((await sesion.execute(text("SELECT count(*) FROM abasto.suscripcion_push"))).scalar_one())


@pytest.mark.bd
async def test_cada_persona_ve_solo_las_suyas_y_en_su_empresa(escenario: Any) -> None:
    a, b = escenario.a, escenario.b
    await suscribir(escenario, a.id, a.admin1, "https://push.invalid/local/uno")
    await suscribir(escenario, a.id, a.comprador, "https://push.invalid/local/compartido", "comprador")
    assert await contar(escenario, a.id, a.admin1) == 1
    assert await contar(escenario, a.id, a.admin2) == 0  # otro Administrador de la misma empresa no la ve
    assert await contar(escenario, a.id, a.comprador, "comprador") == 1
    assert await contar(escenario, b.id, a.comprador, "comprador") == 0  # la misma persona, en la otra empresa
    # nadie inserta a nombre de otra persona ni en otra empresa
    with pytest.raises(Exception, match="row-level security"):
        async with sesion_de_empresa(escenario.motores.api, contexto_de_persona(a.id, a.admin1, "administrador")) as sesion:
            await sesion.execute(
                text(
                    "INSERT INTO abasto.suscripcion_push (usuario_id, endpoint, clave_p256dh, clave_auth) VALUES (:u, :e, :p, :a)"
                ),
                {"u": a.admin2, "e": "https://push.invalid/local/ajena", "p": P256, "a": AUTH},
            )
    async with sesion_de_empresa(escenario.motores.trabajador, contexto_de_trabajo(b.id, "prueba", None)) as sesion:
        vistas = (await sesion.execute(text("SELECT count(*) FROM abasto.suscripcion_push"))).scalar_one()
    assert vistas == 0  # el trabajador con la empresa b no ve las de a


@pytest.mark.bd
async def test_endpoint_y_claves_con_formato(escenario: Any) -> None:
    a = escenario.a
    with pytest.raises(Exception, match="ck_suscripcion_push_endpoint_formato"):
        await suscribir(escenario, a.id, a.admin1, "http://inseguro.test/x")


@pytest.mark.bd
async def test_emision_encola_push_solo_de_eventos_importantes_y_respeta_preferencias(escenario: Any) -> None:
    a = escenario.a
    ejecutar_sql(
        escenario.admin,
        "INSERT INTO abasto.preferencia_aviso (usuario_id, evento, por_correo) VALUES (%s, 'oc.por_aprobar', false)",
        a.admin2,
    )
    encolador = EncoladorConPush()
    async with sesion_de_empresa(escenario.motores.trabajador, contexto_de_trabajo(a.id, "prueba", None)) as sesion:
        por_aprobar = await emitir_evento(
            sesion,
            "oc.por_aprobar",
            ContenidoEvento(proceso_id="oc-1", texto="La OC NÂ° 1 espera tu aprobaciÃ³n."),
            encolador=encolador,
        )
        await emitir_evento(sesion, "corrida.exitosa", ContenidoEvento(proceso_id="c-1", texto="Listo."), encolador=encolador)
    await esperar_encolados()
    del_admin1 = [x.notificacion_id for x in por_aprobar.avisos if x.usuario_id == a.admin1]
    assert encolador.push == del_admin1  # admin2 apagÃ³ ese aviso; corrida.exitosa no va por push


@pytest.mark.bd
async def test_trabajo_envia_a_la_persona_borra_vencidas_y_no_cruza_empresas(escenario: Any, tmp_path: Path) -> None:
    a, b = escenario.a, escenario.b
    await suscribir(escenario, a.id, a.comprador, "https://push.invalid/local/buena", "comprador")
    await suscribir(escenario, a.id, a.comprador, "https://push.invalid/local/vencida", "comprador")
    await suscribir(escenario, a.id, a.comprador, "https://push.invalid/local/caduca", "comprador", expira_en="2020-01-01")
    adaptador = PushSimulado(tmp_path)
    aviso_a = fila(
        escenario.admin, "SELECT id FROM abasto.notificacion WHERE empresa_id = %s AND usuario_id = %s", a.id, a.comprador
    )[0]
    cuenta = await enviar_push(escenario.motores.trabajador, adaptador, a.id, aviso_a, "t1")
    assert cuenta == {"enviados": 1, "borradas": 2, "fallidos": 0}
    assert await contar(escenario, a.id, a.comprador, "comprador") == 1
    enviado = json.loads(next(tmp_path.glob("*.json")).read_text(encoding="utf-8"))  # noqa: ASYNC240 -- prueba: un archivo chico en tmp_path
    assert enviado["empresa_id"] == str(a.id) and enviado["usuario_id"] == str(a.comprador)
    # el aviso de la empresa b para la misma persona no sale por la suscripciÃ³n de a
    aviso_b = fila(
        escenario.admin, "SELECT id FROM abasto.notificacion WHERE empresa_id = %s AND usuario_id = %s", b.id, a.comprador
    )[0]
    assert (await enviar_push(escenario.motores.trabajador, adaptador, b.id, aviso_b, "t2"))["enviados"] == 0
    # y con la empresa a no se puede leer un aviso de b
    assert (await enviar_push(escenario.motores.trabajador, adaptador, a.id, aviso_b, "t3"))["enviados"] == 0
    assert fila(escenario.admin, "SELECT count(*) FROM abasto.suscripcion_push WHERE ultimo_envio_en IS NOT NULL")[0] == 1


@pytest.mark.bd
async def test_trabajo_no_envia_a_quien_ya_no_es_miembro_activo(escenario: Any, tmp_path: Path) -> None:
    a = escenario.a
    await suscribir(escenario, a.id, a.comprador, "https://push.invalid/local/salio", "comprador")
    aviso = fila(
        escenario.admin, "SELECT id FROM abasto.notificacion WHERE empresa_id = %s AND usuario_id = %s", a.id, a.comprador
    )[0]
    ejecutar_sql(
        escenario.admin,
        "UPDATE abasto.membresia SET estado = 'desactivada' WHERE empresa_id = %s AND usuario_id = %s",
        a.id,
        a.comprador,
    )
    assert (await enviar_push(escenario.motores.trabajador, PushSimulado(tmp_path), a.id, aviso, "t4"))["enviados"] == 0
    assert not list(tmp_path.glob("*.json"))  # noqa: ASYNC240 -- prueba: carpeta chica en tmp_path


def test_roles_del_evento_salen_del_catalogo() -> None:
    from abasto_api.trabajos.push import _roles_del_evento  # noqa: PLC0415

    assert _roles_del_evento("oc.por_aprobar") == (["administrador"], False)
    assert _roles_del_evento("ia.tope_alcanzado") == (["administrador"], True)
    assert _roles_del_evento("oc.envio_fallido") == (None, False)


@pytest.mark.bd
async def test_empresa_no_activa_solo_recibe_lo_obligatorio_y_solo_sus_administradores(escenario: Any, tmp_path: Path) -> None:
    """01 RF-PLAT-080.CA3: el push ya encolado se vuelve a comprobar al enviar, igual que el correo."""
    a = escenario.a
    await suscribir(escenario, a.id, a.admin1, "https://push.invalid/local/admin")
    await suscribir(escenario, a.id, a.comprador, "https://push.invalid/local/compra", "comprador")
    avisos = {}
    for usuario, evento in ((a.admin1, "oc.por_aprobar"), (a.admin1, "empresa.suspendida"), (a.comprador, "oc.envio_fallido")):
        avisos[(usuario, evento)] = fila(
            escenario.admin,
            "INSERT INTO abasto.notificacion (empresa_id, usuario_id, evento, texto, requiere_correo) "
            "VALUES (%s, %s, %s, 'Aviso', false) RETURNING id",
            a.id,
            usuario,
            evento,
        )[0]
    llevar = {
        "suspendida": "estado = 'suspendida', motivo_suspension = 'falta_de_pago'",
        "por_eliminar": "estado = 'por_eliminar', estado_antes_de_eliminar = 'activa', "
        "eliminacion_programada_en = now() + interval '14 days'",
    }
    for cambio in llevar.values():  # suspendida, y de ahí por eliminar
        ejecutar_sql(escenario.admin, f"UPDATE abasto.empresa SET {cambio} WHERE id = %s", a.id)  # noqa: S608
        enviados = {}
        for (usuario, evento), aviso in avisos.items():
            cuenta = await enviar_push(escenario.motores.trabajador, PushSimulado(tmp_path), a.id, aviso, "t")
            enviados[(usuario, evento)] = cuenta["enviados"]
        assert enviados == {
            (a.admin1, "oc.por_aprobar"): 0,
            (a.admin1, "empresa.suspendida"): 1,
            (a.comprador, "oc.envio_fallido"): 0,
        }
