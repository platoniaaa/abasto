"""Sesiones del adaptador con el contexto fijado en cada transacción (06 RF-SEG-003; 07 RF-BD-004)."""

from typing import Any

import pytest
from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError
from utiles_contexto import (
    EMPRESA_A,
    EMPRESA_B,
    EMPRESA_NUEVA,
    SOLICITUD,
    SUCURSAL_1,
    SUPER_ADMIN,
    USUARIO_A,
    USUARIO_B,
    contexto,
)

from abasto_api.bd.adaptador import (
    ActorTipo,
    ContextoC7,
    ErrorContexto,
    RolContexto,
    cambiar_contexto_a_sistema,
    contexto_vigente,
    punto_de_guardado,
    sesion_de_empresa,
    sesion_de_plataforma,
)
from abasto_api.errores.base_datos import traducir_error_bd
from abasto_api.errores.catalogo import ESTADO_HTTP, CodigoError


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-003.CA1", "RF-BD-004.CA1")
async def test_fijar_contexto_es_la_primera_sentencia_de_cada_transaccion(motores_de_una_conexion, raices) -> None:
    capturadas: list[tuple[str, Any]] = []

    def capturar(_conexion: Any, _cursor: Any, sentencia: str, parametros: Any, _contexto: Any, _varias: bool) -> None:
        capturadas.append((sentencia, parametros))

    motor = motores_de_una_conexion.api
    event.listen(motor.sync_engine, "before_cursor_execute", capturar)
    try:
        async with sesion_de_empresa(motor, contexto()) as sesion:
            await sesion.execute(text("SELECT 1"))
            await sesion.commit()
            await sesion.execute(text("SELECT 2"))
    finally:
        event.remove(motor.sync_engine, "before_cursor_execute", capturar)
    assert [s.split("(")[0] for s, _ in capturadas] == [
        "SELECT app.fijar_contexto",
        "SELECT 1",
        "SELECT app.fijar_contexto",
        "SELECT 2",
    ]
    assert capturadas[0][1] == {
        "empresa_id": EMPRESA_A,
        "usuario_id": USUARIO_A,
        "rol": "administrador",
        "sucursal_ids": "todas",
        "acceso_soporte_id": None,
        "es_plataforma": False,
        "actor_tipo": "usuario",
        "solicitud_id": SOLICITUD,
    }
    assert str(EMPRESA_A) not in capturadas[0][0] and str(USUARIO_A) not in capturadas[0][0]


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-004.CA2", "RF-SEG-003.CA6", "RF-SEG-001.CA5")
async def test_contexto_no_pasa_a_la_transaccion_siguiente(motores_de_una_conexion, raices) -> None:
    motor = motores_de_una_conexion.api  # una sola conexión en el pool: la segunda transacción la reutiliza
    async with sesion_de_empresa(motor, contexto()) as sesion:
        pid = (await sesion.execute(text("SELECT pg_backend_pid()"))).scalar_one()
        assert (await sesion.execute(text("SELECT id FROM abasto.empresa"))).scalars().all() == [EMPRESA_A]
    async with motor.connect() as conexion:  # una transacción abierta sin sesion_de_empresa
        assert (await conexion.execute(text("SELECT pg_backend_pid()"))).scalar_one() == pid
        assert (
            await conexion.execute(text("SELECT coalesce(current_setting('app.empresa_id', true), ''), app.rol_actual()"))
        ).one() == ("", "ninguno")
        assert (await conexion.execute(text("SELECT count(*) FROM abasto.empresa"))).scalar_one() == 0
    async with sesion_de_empresa(motor, contexto(empresa_id=EMPRESA_B, usuario_id=USUARIO_B)) as sesion:
        assert (await sesion.execute(text("SELECT pg_backend_pid()"))).scalar_one() == pid
        assert (await sesion.execute(text("SELECT id FROM abasto.empresa"))).scalars().all() == [EMPRESA_B]


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-004.CA3", "RF-SEG-001.CA5", "RF-SEG-003.CA6")
async def test_sin_sesion_de_empresa_cero_filas_e_insercion_fallida(motores_de_una_conexion, tabla_demo_de_empresa) -> None:
    motor = motores_de_una_conexion.api
    async with motor.connect() as conexion:
        assert (await conexion.execute(text("SELECT count(*) FROM abasto.demo_t"))).scalar_one() == 0
        assert (await conexion.execute(text("SELECT count(*) FROM abasto.empresa"))).scalar_one() == 0
        with pytest.raises(DBAPIError) as error:
            await conexion.execute(text("INSERT INTO abasto.demo_t (nota) VALUES ('sin contexto')"))
    # El WITH CHECK de la RLS corre antes que NOT NULL: con empresa_id nulo falla con 42501; si no, con 23502. Las dos son CA3.
    assert getattr(error.value.orig, "sqlstate", None) in {"42501", "23502"}
    async with sesion_de_empresa(motor, contexto()) as sesion:
        assert (await sesion.execute(text("SELECT empresa_id FROM abasto.demo_t"))).scalars().all() == [EMPRESA_A]


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-003.CA4")
async def test_cada_sesion_exige_su_tipo_de_contexto(motores_de_una_conexion, raices) -> None:
    motor = motores_de_una_conexion.api
    plataforma = contexto(
        empresa_id=None, usuario_id=SUPER_ADMIN, rol=RolContexto.PLATAFORMA, es_plataforma=True, actor_tipo=ActorTipo.SUPER_ADMIN
    )
    with pytest.raises(ErrorContexto, match="sesion_de_empresa no abre un contexto de plataforma"):
        async with sesion_de_empresa(motor, plataforma):
            pass
    with pytest.raises(ErrorContexto, match="sin empresa solo se abre el rol usuario"):
        async with sesion_de_empresa(motor, contexto(empresa_id=None)):
            pass
    with pytest.raises(ErrorContexto, match="sesion_de_plataforma exige es_plataforma y ninguna empresa"):
        async with sesion_de_plataforma(motor, contexto()):
            pass
    async with sesion_de_plataforma(motor, plataforma) as sesion:
        assert set((await sesion.execute(text("SELECT id FROM abasto.empresa"))).scalars()) == {EMPRESA_A, EMPRESA_B}


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-003.CA5", "RF-BD-004.CA5")
async def test_lista_vacia_no_es_todas(motores_de_una_conexion, raices) -> None:
    encargado = contexto(rol=RolContexto.ENCARGADO_SUCURSAL, sucursal_ids=())
    assert encargado.parametros()["sucursal_ids"] == "{}"
    assert (
        contexto(rol=RolContexto.ENCARGADO_SUCURSAL, sucursal_ids=(SUCURSAL_1,)).parametros()["sucursal_ids"]
        == f"{{{SUCURSAL_1}}}"
    )
    with pytest.raises(ErrorContexto):
        contexto(sucursal_ids="")
    async with sesion_de_empresa(motores_de_una_conexion.api, encargado) as sesion:
        assert (
            await sesion.execute(
                text("SELECT current_setting('app.sucursal_ids'), app.sucursal_permitida(:s), app.sucursal_permitida(NULL)"),
                {"s": SUCURSAL_1},
            )
        ).one() == ("{}", False, False)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-004.CA7")
async def test_cambiar_contexto_a_sistema_vale_hasta_el_fin_de_la_transaccion(motores_de_una_conexion, raices) -> None:
    sin_empresa = contexto(empresa_id=None, rol=RolContexto.USUARIO)
    async with sesion_de_empresa(motores_de_una_conexion.api, sin_empresa) as sesion:
        nuevo = await cambiar_contexto_a_sistema(sesion, EMPRESA_NUEVA)
        assert (nuevo.empresa_id, nuevo.usuario_id, nuevo.rol, nuevo.sucursal_ids, nuevo.actor_tipo, nuevo.solicitud_id) == (
            EMPRESA_NUEVA,
            USUARIO_A,
            "sistema",
            "todas",
            "usuario",
            SOLICITUD,
        )
        assert contexto_vigente(sesion) == nuevo
        await sesion.execute(
            text("INSERT INTO abasto.empresa (id, nombre_fantasia) VALUES (:id, 'Comercial Prueba Tres SpA')"),
            {"id": EMPRESA_NUEVA},
        )
        await sesion.commit()
        assert (
            await sesion.execute(text("SELECT coalesce(current_setting('app.empresa_id', true), ''), app.rol_actual()"))
        ).one() == ("", "usuario")
        assert contexto_vigente(sesion) == sin_empresa
    async with sesion_de_empresa(
        motores_de_una_conexion.api, contexto(empresa_id=EMPRESA_NUEVA, rol=RolContexto.SISTEMA)
    ) as sesion:
        assert (await sesion.execute(text("SELECT id FROM abasto.empresa"))).scalars().all() == [EMPRESA_NUEVA]


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-004.CA7", "RF-SEG-003.CA6")
async def test_un_savepoint_no_pisa_el_contexto_de_la_transaccion(motores_de_una_conexion, raices) -> None:
    """La Tarea 12 usa SAVEPOINT: ni su apertura, ni su cierre, ni su reversión re-fijan ni borran el contexto."""
    sin_empresa = contexto(empresa_id=None, rol=RolContexto.USUARIO)
    async with sesion_de_empresa(motores_de_una_conexion.api, sin_empresa) as sesion:
        capturadas: list[str] = []

        @event.listens_for(motores_de_una_conexion.api.sync_engine, "before_cursor_execute")
        def _captura(_con: Any, _cursor: Any, sentencia: str, *_resto: Any) -> None:
            capturadas.append(sentencia)

        try:
            nuevo = await cambiar_contexto_a_sistema(sesion, EMPRESA_NUEVA)
            antes = len([c for c in capturadas if "fijar_contexto" in c])
            async with punto_de_guardado(sesion):
                await sesion.execute(text("SELECT 1"))
            with pytest.raises(DBAPIError):
                async with punto_de_guardado(sesion):
                    await sesion.execute(text("SELECT 1/0"))
            assert len([c for c in capturadas if "fijar_contexto" in c]) == antes
            assert contexto_vigente(sesion) == nuevo
            assert (await sesion.execute(text("SELECT app.empresa_actual(), app.rol_actual()"))).one() == (
                EMPRESA_NUEVA,
                "sistema",
            )
        finally:
            event.remove(motores_de_una_conexion.api.sync_engine, "before_cursor_execute", _captura)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-004.CA6")
async def test_contexto_de_trabajo(motores_de_una_conexion, raices) -> None:
    trabajo = ContextoC7.de_trabajo(empresa_id=EMPRESA_A, trabajo_id=42, disparado_por=USUARIO_A)
    assert (
        trabajo.rol,
        trabajo.sucursal_ids,
        trabajo.actor_tipo,
        trabajo.solicitud_id,
        trabajo.usuario_id,
        trabajo.acceso_soporte_id,
        trabajo.es_plataforma,
    ) == ("sistema", "todas", "sistema", "42", USUARIO_A, None, False)
    async with sesion_de_empresa(motores_de_una_conexion.trabajador, trabajo) as sesion:
        assert (
            await sesion.execute(
                text(
                    "SELECT current_user, app.empresa_actual(), app.rol_actual(), "
                    "current_setting('app.actor_tipo'), current_setting('app.solicitud_id')"
                )
            )
        ).one() == ("abasto_worker", EMPRESA_A, "sistema", "sistema", "42")


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-002.CA2")
async def test_transicion_no_permitida_responde_409(motores_de_una_conexion, raices) -> None:
    with pytest.raises(DBAPIError) as error:
        async with sesion_de_empresa(motores_de_una_conexion.api, contexto()) as sesion:
            await sesion.execute(text("UPDATE abasto.empresa SET estado = 'eliminada' WHERE id = :id"), {"id": EMPRESA_A})
    traducido = traducir_error_bd(error.value)
    assert (traducido.codigo, ESTADO_HTTP[traducido.codigo]) == (CodigoError.TRANSICION_NO_PERMITIDA, 409)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-004.CA4")
async def test_contexto_invalido_es_error_interno(motores_de_una_conexion, raices) -> None:  # decisión T2-12
    with pytest.raises(DBAPIError) as error:
        async with sesion_de_empresa(motores_de_una_conexion.api, contexto(rol=RolContexto.USUARIO)) as sesion:
            await sesion.execute(text("SELECT 1"))
    assert getattr(getattr(error.value.orig, "diag", None), "message_primary", None) == "CONTEXTO_INVALIDO"
    traducido = traducir_error_bd(error.value)
    assert (traducido.codigo, traducido.alertar) == (CodigoError.ERROR_INTERNO, True)
