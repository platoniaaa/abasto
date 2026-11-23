"""El trabajo `correo.enviar`: reintentos, `envio_correo`, contexto de sistema y encolado de la API (Tarea 7a de B1, bloque B)."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import psycopg
import pytest
from procrastinate.jobs import Job
from utiles_api import cliente_de
from utiles_correo import (
    AdaptadorFalso,
    ejecutar_sql,
    espiar_contexto,
    fila,
    instantanea,
    sembrar_invitacion,
    sembrar_notificacion,
    token_de_enlace,
)
from utiles_especificacion import criterio_de

from abasto_api.aplicacion import crear_aplicacion
from abasto_api.claves import ClavesPlataforma
from abasto_api.correo.buzon import listar_mensajes
from abasto_api.correo.mensaje import ErrorEnvioPermanente, ErrorEnvioTemporal
from abasto_api.trabajador import crear_app_procrastinate, ejecutar_trabajador
from abasto_api.trabajos.correo import (
    ESPERAS_CORREO_MINUTOS,
    ArgumentosCorreo,
    ErrorEntidadNoEncontrada,
    ErrorTipoDeCorreoNoSoportado,
    EstrategiaReintentoCorreo,
    enviar_correo,
    espera_en_minutos,
    registrar_correo_enviar,
)
from abasto_api.trabajos.correo import ResultadoTrabajoCorreo as R
from abasto_api.trabajos.encolado import crear_cola_de_encolado, encolar_correo
from infra.rutas import RUTA_06


def args(empresa, tipo: Any, referencia, **extra: Any) -> ArgumentosCorreo:
    return ArgumentosCorreo(v=1, empresa_id=empresa.id, tipo=tipo, referencia_id=referencia, traza_id=str(uuid4()), **extra)


async def ejecutar(esc, argumentos, *, adaptador=None, ultimo: bool = False, trabajo_id: str = "42") -> R:
    return await enviar_correo(
        esc.motores.trabajador, adaptador or esc.buzon, esc.opciones, argumentos, trabajo_id=trabajo_id, es_ultimo_intento=ultimo
    )


def trabajo(intentos: int) -> Job:
    return Job(id=1, queue="correo", lock=None, queueing_lock=None, task_name="correo.enviar", attempts=intentos)


@pytest.mark.criterio("RF-ARQ-010.CA4")
def test_reintentos_con_las_esperas_de_06() -> None:
    claves = ClavesPlataforma.por_defecto()
    assert ESPERAS_CORREO_MINUTOS == (1, 5, 15, 60, 240) and len(ESPERAS_CORREO_MINUTOS) == claves.correo_reintentos_max == 5
    assert "1, 5, 15, 60 y 240 min" in criterio_de(RUTA_06, "RF-ARQ-010", "CA4")
    assert [espera_en_minutos(i, claves.correo_reintentos_max) for i in range(7)] == [1, 5, 15, 60, 240, None, None]
    estrategia, ahora = EstrategiaReintentoCorreo(claves.correo_reintentos_max), datetime.now(UTC)
    for intentos, minutos in enumerate(ESPERAS_CORREO_MINUTOS):
        decision = estrategia.get_retry_decision(exception=ErrorEnvioTemporal("TIEMPO_AGOTADO"), job=trabajo(intentos))
        assert decision is not None and decision.retry_at is not None
        assert abs((decision.retry_at - ahora) - timedelta(minutes=minutos)) < timedelta(seconds=5)
    assert estrategia.get_retry_decision(exception=ErrorEnvioTemporal("TIEMPO_AGOTADO"), job=trabajo(5)) is None
    assert estrategia.get_retry_decision(exception=RuntimeError("falla de la base"), job=trabajo(0)) is not None


def test_errores_sin_reintento() -> None:
    estrategia = EstrategiaReintentoCorreo(5)
    for error in (ErrorEntidadNoEncontrada(), ErrorTipoDeCorreoNoSoportado(), ErrorEnvioPermanente("DESTINATARIO_RECHAZADO")):
        assert estrategia.get_retry_decision(exception=error, job=trabajo(0)) is None
    assert ErrorEntidadNoEncontrada().codigo == "ENTIDAD_NO_ENCONTRADA"


@pytest.mark.bd
@pytest.mark.criterio("RF-API-021.CA6", "RF-BD-031.CA2")
async def test_invitacion_se_envia_y_se_marca(escenario) -> None:
    a = escenario.a
    assert await ejecutar(escenario, args(a, "invitacion", a.invitacion)) == R.ENVIADO
    [m] = listar_mensajes(escenario.carpeta)
    assert (m.destinatario, m.tipo, m.asunto) == (
        a.correo_invitado,
        "invitacion",
        f"{a.nombre_admin1} te invitó a {a.nombre} en Abasto como Comprador",
    )
    token = token_de_enlace(m.enlaces[0])
    assert m.enlaces == (f"http://localhost:3000/invitacion/{token}",)
    consulta = "SELECT token_hash, correo_enviado_en IS NOT NULL, correo_error FROM abasto.invitacion WHERE id = %s"
    assert fila(escenario.admin, consulta, a.invitacion) == (hashlib.sha256(token.encode()).hexdigest(), True, None)
    envio = (
        "SELECT plantilla, entidad, entidad_id, destinatario, estado, intentos, ultimo_error, proveedor_mensaje_id IS NOT NULL "
        "FROM abasto.envio_correo WHERE empresa_id = %s"
    )
    assert fila(escenario.admin, envio, a.id) == (
        "invitacion",
        "invitacion",
        a.invitacion,
        a.correo_invitado,
        "enviado",
        1,
        None,
        True,
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-010.CA7", "RF-API-021.CA1")
async def test_correo_confirmado_no_se_reenvia(escenario) -> None:
    a, falso = escenario.a, AdaptadorFalso()
    primero = await ejecutar(escenario, args(a, "invitacion", a.invitacion), adaptador=falso)
    segundo = await ejecutar(escenario, args(a, "invitacion", a.invitacion), adaptador=falso)
    assert (primero, segundo) == (R.ENVIADO, R.OMITIDO_YA_ENVIADO) and len(falso.mensajes) == 1
    assert fila(escenario.admin, "SELECT count(*) FROM abasto.envio_correo")[0] == 1


class _ReenvioDuranteElEnvio(AdaptadorFalso):
    """Mientras el primer correo sale, un Administrador reenvía la invitación: otro `token_hash` y `correo_enviado_en` nulo."""

    def __init__(self, url: str, invitacion: Any, resultados: Any = ()) -> None:
        super().__init__(resultados)
        self._url, self._invitacion = url, invitacion

    async def enviar(self, mensaje: Any) -> Any:
        if not self.mensajes:
            ejecutar_sql(
                self._url,
                "UPDATE abasto.invitacion SET token_hash = %s, correo_enviado_en = NULL, correo_error = NULL WHERE id = %s",
                "provisional-del-reenvio",
                self._invitacion,
            )
        return await super().enviar(mensaje)


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-010.CA7", "RF-PLAT-032.CA2")
async def test_reenvio_durante_el_envio_no_marca_el_correo_viejo(escenario) -> None:
    a = escenario.a
    falso = _ReenvioDuranteElEnvio(escenario.admin, a.invitacion)
    consulta = "SELECT token_hash, correo_enviado_en IS NOT NULL, correo_error FROM abasto.invitacion WHERE id = %s"
    assert await ejecutar(escenario, args(a, "invitacion", a.invitacion), adaptador=falso) == R.ENVIADO
    # el enlace del primer correo ya no sirve y la invitacion no figura como enviada
    assert fila(escenario.admin, consulta, a.invitacion) == ("provisional-del-reenvio", False, None)
    # el trabajo del reenvio no la omite y manda el correo vigente
    assert await ejecutar(escenario, args(a, "invitacion", a.invitacion), adaptador=falso) == R.ENVIADO
    primero, segundo = (token_de_enlace(m.enlaces[0]) for m in falso.mensajes)
    assert fila(escenario.admin, consulta, a.invitacion) == (hashlib.sha256(segundo.encode()).hexdigest(), True, None)
    assert primero != segundo


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-010.CA5", "RF-PLAT-032.CA2")
async def test_reenvio_durante_un_envio_fallido_no_marca_el_error_viejo(escenario, monkeypatch) -> None:
    monkeypatch.setattr("abasto_api.trabajos.correo.capturar_excepcion", lambda *_a, **_k: None)
    a = escenario.a
    falso = _ReenvioDuranteElEnvio(escenario.admin, a.invitacion, [ErrorEnvioPermanente("DESTINATARIO_RECHAZADO")])
    with pytest.raises(ErrorEnvioPermanente):
        await ejecutar(escenario, args(a, "invitacion", a.invitacion), adaptador=falso)
    assert fila(escenario.admin, "SELECT correo_error FROM abasto.invitacion WHERE id = %s", a.invitacion) == (None,)


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-010.CA7", "RF-ARQ-010.CA4")
async def test_se_reintenta_solo_si_no_hay_id_de_envio(escenario) -> None:
    a, falso = escenario.a, AdaptadorFalso([ErrorEnvioTemporal("TIEMPO_AGOTADO"), None])
    with pytest.raises(ErrorEnvioTemporal):
        await ejecutar(escenario, args(a, "invitacion", a.invitacion), adaptador=falso)
    envio = "SELECT estado, intentos, ultimo_error FROM abasto.envio_correo WHERE entidad_id = %s"
    assert fila(escenario.admin, envio, a.invitacion) == ("en_cola", 1, "TIEMPO_AGOTADO")
    assert fila(escenario.admin, "SELECT correo_enviado_en FROM abasto.invitacion WHERE id = %s", a.invitacion) == (None,)
    assert await ejecutar(escenario, args(a, "invitacion", a.invitacion), adaptador=falso) == R.ENVIADO
    assert len(falso.mensajes) == 2 and fila(escenario.admin, envio, a.invitacion) == ("enviado", 2, None)
    assert (
        fila(escenario.admin, "SELECT count(*) FROM abasto.envio_correo")[0] == 1
    )  # una fila por envío, actualizada en cada intento
    primero, segundo = (token_de_enlace(m.enlaces[0]) for m in falso.mensajes)
    hash_guardado = fila(escenario.admin, "SELECT token_hash FROM abasto.invitacion WHERE id = %s", a.invitacion)[0]
    assert hash_guardado == hashlib.sha256(segundo.encode()).hexdigest() != hashlib.sha256(primero.encode()).hexdigest()


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-010.CA4", "RF-API-021.CA5")
async def test_al_agotar_los_reintentos_queda_fallido(escenario, monkeypatch) -> None:
    capturados: list[BaseException] = []
    monkeypatch.setattr("abasto_api.trabajos.correo.capturar_excepcion", lambda error, *_a, **_k: capturados.append(error))
    a, falso = escenario.a, AdaptadorFalso([ErrorEnvioTemporal("TIEMPO_AGOTADO")] * 2)
    with pytest.raises(ErrorEnvioTemporal):
        await ejecutar(escenario, args(a, "invitacion", a.invitacion), adaptador=falso, ultimo=False)
    with pytest.raises(ErrorEnvioTemporal):
        await ejecutar(escenario, args(a, "invitacion", a.invitacion), adaptador=falso, ultimo=True)
    assert fila(
        escenario.admin, "SELECT estado, intentos, ultimo_error FROM abasto.envio_correo WHERE entidad_id = %s", a.invitacion
    ) == ("fallido", 2, "TIEMPO_AGOTADO")
    assert fila(
        escenario.admin, "SELECT estado, correo_enviado_en, correo_error FROM abasto.invitacion WHERE id = %s", a.invitacion
    ) == ("pendiente", None, "TIEMPO_AGOTADO")
    assert len(capturados) == 1 and isinstance(capturados[0], ErrorEnvioTemporal) and "@" not in str(capturados[0])


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-010.CA6")
async def test_destinatario_fuera_de_la_lista_queda_suprimido_en_el_registro(escenario) -> None:
    a = escenario.a
    fuera = sembrar_invitacion(escenario.admin, a, "gente@gmail.com")
    assert await ejecutar(escenario, args(a, "invitacion", fuera)) == R.SUPRIMIDO_EN_PRUEBAS
    assert listar_mensajes(escenario.carpeta) == []
    assert fila(
        escenario.admin, "SELECT estado, proveedor_mensaje_id, intentos FROM abasto.envio_correo WHERE entidad_id = %s", fuera
    ) == ("suprimido_en_pruebas", None, 1)
    assert fila(escenario.admin, "SELECT correo_enviado_en, correo_error FROM abasto.invitacion WHERE id = %s", fuera) == (
        None,
        "SUPRIMIDO_EN_PRUEBAS",
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-003.CA4", "RF-SEG-005.CA5")
async def test_trabajo_de_a_con_un_id_de_b_no_cambia_nada(escenario) -> None:
    a, b = escenario.a, escenario.b
    antes = instantanea(escenario.admin)
    for tipo, ajena in (("invitacion", b.invitacion), ("notificacion", b.notificacion)):
        with pytest.raises(ErrorEntidadNoEncontrada):
            await ejecutar(escenario, args(a, tipo, ajena), adaptador=AdaptadorFalso())
    with pytest.raises(ErrorEntidadNoEncontrada):  # y al revés: el contexto de B no ve lo de A
        await ejecutar(escenario, args(b, "invitacion", a.invitacion), adaptador=AdaptadorFalso())
    assert instantanea(escenario.admin) == antes and listar_mensajes(escenario.carpeta) == []


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-005.CA1", "RF-SEG-005.CA4")
async def test_corre_con_contexto_de_sistema(escenario, monkeypatch) -> None:
    a, vistos = escenario.a, espiar_contexto(monkeypatch)
    await ejecutar(escenario, args(a, "invitacion", a.invitacion, disparado_por=a.admin1), trabajo_id="777")
    assert {
        (c.empresa_id, c.usuario_id, c.rol, c.actor_tipo, c.sucursal_ids, c.es_plataforma, c.solicitud_id)
        for c in vistos.contextos
    } == {(a.id, a.admin1, "sistema", "sistema", "todas", False, "777")}
    assert vistos.ajustes == {(str(a.id), str(a.admin1), "sistema", "sistema", "777")}
    assert fila(escenario.admin, "SELECT count(*) FROM abasto.auditoria WHERE actor_tipo <> 'sistema'")[0] == 0


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-005.CA2")
async def test_empresa_no_activa_omite_el_correo(escenario) -> None:
    a, falso = escenario.a, AdaptadorFalso()
    ejecutar_sql(
        escenario.admin,
        "UPDATE abasto.empresa SET estado = 'suspendida', motivo_suspension = 'pedido_del_cliente' WHERE id = %s",
        a.id,
    )
    assert await ejecutar(escenario, args(a, "invitacion", a.invitacion), adaptador=falso) == R.OMITIDO_EMPRESA_NO_DISPONIBLE
    ejecutar_sql(
        escenario.admin,
        "UPDATE abasto.empresa SET estado = 'por_eliminar', motivo_suspension = NULL, estado_antes_de_eliminar = 'activa', "
        "eliminacion_programada_en = now() + interval '14 days' WHERE id = %s",
        a.id,
    )
    assert await ejecutar(escenario, args(a, "invitacion", a.invitacion), adaptador=falso) == R.OMITIDO_EMPRESA_NO_DISPONIBLE
    assert falso.mensajes == [] and fila(escenario.admin, "SELECT count(*) FROM abasto.envio_correo")[0] == 0


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-003.CA7")
async def test_contexto_en_el_trabajo_y_en_los_registros(escenario, capturar_lineas, monkeypatch) -> None:
    a, vistos = escenario.a, espiar_contexto(monkeypatch)
    await ejecutar(escenario, args(a, "invitacion", a.invitacion), trabajo_id="777")
    lineas = [linea for linea in capturar_lineas() if linea.get("trabajo") == "correo.enviar"]
    assert len(lineas) >= 2  # inicio y fin del trabajo
    assert {(linea["empresa_id"], linea["solicitud_id"], linea["pieza"]) for linea in lineas} == {
        (str(a.id), "777", "trabajador")
    }
    assert {(e, s) for e, _u, _r, _t, s in vistos.ajustes} == {
        (str(a.id), "777")
    }  # los mismos valores en la sesión y en el registro


@pytest.mark.bd
@pytest.mark.criterio("RF-API-021.CA6")
async def test_ningun_registro_lleva_cuerpo_ni_enlace_ni_correo(escenario, capturar_lineas) -> None:
    a = escenario.a
    await ejecutar(escenario, args(a, "invitacion", a.invitacion))
    [m] = listar_mensajes(escenario.carpeta)
    salida = json.dumps(capturar_lineas(), ensure_ascii=False)
    for secreto in (m.destinatario, token_de_enlace(m.enlaces[0]), m.enlaces[0], m.asunto, "Acepta"):
        assert secreto not in salida


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-031.CA2")
async def test_envio_correo_y_fila_de_dominio_en_la_misma_transaccion(escenario, monkeypatch) -> None:
    async def falla(*_a: object, **_k: object) -> None:
        raise RuntimeError("falla al marcar")

    a = escenario.a
    monkeypatch.setattr("abasto_api.trabajos.correo.marcar_fila_de_dominio", falla)
    with pytest.raises(RuntimeError):
        await ejecutar(escenario, args(a, "invitacion", a.invitacion), adaptador=AdaptadorFalso())
    assert fila(escenario.admin, "SELECT estado, intentos FROM abasto.envio_correo WHERE entidad_id = %s", a.invitacion) == (
        "en_cola",
        1,
    )  # el cierre se deshizo completo
    assert fila(escenario.admin, "SELECT correo_enviado_en FROM abasto.invitacion WHERE id = %s", a.invitacion) == (None,)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-111.CA1", "RF-PLAT-111.CA4")
async def test_aviso_se_envia_por_correo_y_se_marca(escenario) -> None:
    a = escenario.a
    assert await ejecutar(escenario, args(a, "notificacion", a.notificacion)) == R.ENVIADO
    [m] = listar_mensajes(escenario.carpeta)
    assert (m.destinatario, m.tipo, m.asunto) == (a.correo_comprador, "aviso", "[Abasto] Tu carga fue rechazada.")
    assert "perfil/avisos" in m.texto and a.nombre in m.texto
    assert fila(
        escenario.admin,
        "SELECT enviada_por_correo_en IS NOT NULL, correo_intentos FROM abasto.notificacion WHERE id = %s",
        a.notificacion,
    ) == (True, 0)


@pytest.mark.bd
async def test_aviso_sin_requiere_correo_no_se_envia(escenario) -> None:
    a = escenario.a
    ejecutar_sql(escenario.admin, "UPDATE abasto.notificacion SET requiere_correo = false WHERE id = %s", a.notificacion)
    assert await ejecutar(escenario, args(a, "notificacion", a.notificacion)) == R.OMITIDO_SIN_CORREO
    assert listar_mensajes(escenario.carpeta) == []


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-111.CA5", "RF-API-021.CA5")
async def test_aviso_agotado_queda_en_la_bandeja(escenario, monkeypatch) -> None:
    monkeypatch.setattr("abasto_api.trabajos.correo.capturar_excepcion", lambda *_a, **_k: None)
    a, falso = escenario.a, AdaptadorFalso([ErrorEnvioTemporal("TIEMPO_AGOTADO")] * 6)
    for intento in range(6):
        with pytest.raises(ErrorEnvioTemporal):
            await ejecutar(escenario, args(a, "notificacion", a.notificacion), adaptador=falso, ultimo=intento == 5)
    assert fila(
        escenario.admin, "SELECT enviada_por_correo_en, correo_intentos FROM abasto.notificacion WHERE id = %s", a.notificacion
    ) == (None, 6)
    assert fila(escenario.admin, "SELECT estado, intentos FROM abasto.envio_correo WHERE entidad_id = %s", a.notificacion) == (
        "fallido",
        6,
    )


@pytest.mark.bd
async def test_aviso_para_el_super_admin(escenario) -> None:
    a = escenario.a  # el super-admin no es miembro: su correo se lee en contexto de plataforma
    aviso = sembrar_notificacion(escenario.admin, a, escenario.super_admins[0], "empresa.creada", "Se creó una empresa.")
    assert await ejecutar(escenario, args(a, "notificacion", aviso)) == R.ENVIADO
    [m] = listar_mensajes(escenario.carpeta)
    assert (m.destinatario, m.asunto) == ("super1@abasto.test", "[Abasto] Se creó una empresa.")


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-113.CA3")
async def test_aviso_obligatorio_sale_con_la_empresa_suspendida(escenario) -> None:
    a = escenario.a
    ejecutar_sql(
        escenario.admin,
        "UPDATE abasto.empresa SET estado = 'suspendida', motivo_suspension = 'pedido_del_cliente' WHERE id = %s",
        a.id,
    )
    obligatorio = sembrar_notificacion(escenario.admin, a, a.admin1, "empresa.suspendida", "Tu empresa está suspendida.")
    assert await ejecutar(escenario, args(a, "notificacion", obligatorio)) == R.ENVIADO
    [m] = listar_mensajes(escenario.carpeta)
    assert m.asunto == "[Abasto] Tu empresa está suspendida." and "perfil/avisos" not in m.texto
    assert (
        await ejecutar(escenario, args(a, "notificacion", a.notificacion)) == R.OMITIDO_EMPRESA_NO_DISPONIBLE
    )  # carga.rechazada no es obligatorio


@pytest.mark.bd
@pytest.mark.criterio("RF-API-018.CA4")
async def test_invitacion_revocada_o_vencida_no_se_envia(escenario) -> None:
    a, falso = escenario.a, AdaptadorFalso()
    ejecutar_sql(
        escenario.admin, "UPDATE abasto.invitacion SET estado = 'revocada', revocada_en = now() WHERE id = %s", a.invitacion
    )
    assert await ejecutar(escenario, args(a, "invitacion", a.invitacion), adaptador=falso) == R.OMITIDO_YA_NO_VIGENTE
    vencida = sembrar_invitacion(escenario.admin, a, "otra@abasto.test", vence="-1 hour")
    assert await ejecutar(escenario, args(a, "invitacion", vencida), adaptador=falso) == R.OMITIDO_YA_NO_VIGENTE
    assert falso.mensajes == [] and fila(escenario.admin, "SELECT count(*) FROM abasto.envio_correo")[0] == 0


@pytest.mark.bd
@pytest.mark.criterio("RF-API-018.CA5", "RF-ARQ-007.CA2")
async def test_trabajo_registrado_se_ejecuta_en_el_trabajador(escenario) -> None:
    a = escenario.a
    cola = crear_app_procrastinate(escenario.config, escenario.claves)
    registrar_correo_enviar(
        cola, escenario.motores.trabajador, escenario.claves, opciones=escenario.opciones, adaptador=escenario.buzon
    )
    async with cola.open_async():
        assert await encolar_correo(cola, tipo="invitacion", referencia_id=a.invitacion, empresa_id=a.id, disparado_por=a.admin1)
        assert not await encolar_correo(
            cola, tipo="invitacion", referencia_id=a.invitacion, empresa_id=a.id
        )  # candado de encolado
        cola_, tarea, candado, candado_encolado, argumentos = fila(
            escenario.admin, "SELECT queue_name, task_name, lock, queueing_lock, args FROM procrastinate.procrastinate_jobs"
        )
        assert (cola_, tarea) == ("correo", "correo.enviar")
        assert candado == candado_encolado == f"correo:invitacion:{a.invitacion}"
        assert set(argumentos) == {"v", "empresa_id", "tipo", "referencia_id", "revision", "disparado_por", "traza_id"}
        assert "@" not in json.dumps(argumentos) and "token" not in json.dumps(argumentos)  # solo ids
        await ejecutar_trabajador(cola, concurrencia=1, esperar=False)
    assert [m.destinatario for m in listar_mensajes(escenario.carpeta)] == [a.correo_invitado]


@pytest.mark.bd
async def test_la_api_encola_con_su_rol(escenario) -> None:
    a = escenario.a
    cola = crear_cola_de_encolado(escenario.config, escenario.claves)
    async with cola.open_async():
        assert await encolar_correo(cola, tipo="invitacion", referencia_id=a.invitacion, empresa_id=a.id)
    assert (
        fila(escenario.admin, "SELECT count(*) FROM procrastinate.procrastinate_jobs WHERE task_name = 'correo.enviar'")[0] == 1
    )
    with psycopg.connect(escenario.urls.api, autocommit=True) as conexion:  # la API encola pero no toma, cierra ni borra trabajos
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conexion.execute("UPDATE procrastinate.procrastinate_jobs SET status = 'failed'")
    with cliente_de(crear_aplicacion(escenario.config)) as cliente:
        assert cliente.app.state.cola is not None  # type: ignore[attr-defined]
