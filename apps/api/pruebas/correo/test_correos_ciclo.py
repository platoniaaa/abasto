"""Los correos del ciclo de vida en el trabajador: cuándo sale cada uno, idempotencia, preferencias, aislamiento y baja.

Datos sintéticos (`@abasto.test`). El reloj se fija con `ahora` para no depender de la hora en que corre la prueba.
"""

import dataclasses
import secrets
from datetime import UTC, datetime, timedelta
from email import message_from_bytes
from uuid import UUID

import psycopg
from pydantic import SecretStr
from utiles_api import cliente_de
from utiles_correo import AdaptadorFalso, ejecutar_sql, fila, filas
from utiles_puerta import fijar_contexto

from abasto_api.aplicacion import crear_aplicacion
from abasto_api.correo.baja import clave_de_baja, firmar_baja
from abasto_api.correo.ciclo import EnvioCiclo, ResultadoCiclo, enviar_del_ciclo
from abasto_api.correo.mensaje import ErrorEnvioTemporal
from abasto_api.correo.plantillas import ZONA_SANTIAGO
from abasto_api.trabajos.correos_ciclo import (
    ArgumentosEvento,
    datos_de_transferencia,
    ejecutar_evento,
    monto_de,
    pasada_diaria,
    proximo_aniversario,
)

OCHO_DE_LA_MANANA = datetime.now(ZONA_SANTIAGO).replace(hour=8, minute=0, second=0, microsecond=0).astimezone(UTC)


def _opciones(escenario):  # noqa: ANN001, ANN202
    return dataclasses.replace(escenario.opciones, clave_enlaces=escenario.config.cursor_clave_hmac)


def _plan_de_prueba(admin: str, empresa_id: UUID, vence: datetime) -> None:
    with psycopg.connect(admin, autocommit=True) as conexion, conexion.transaction():
        fijar_contexto(conexion, empresa_id=empresa_id)
        conexion.execute("UPDATE abasto.plan_asignado SET hasta = now() WHERE empresa_id = %s AND hasta IS NULL", (empresa_id,))
        conexion.execute(
            "INSERT INTO abasto.plan_asignado (empresa_id, plan_id, desde, vence_en, motivo) "
            "SELECT %s, id, now(), %s, 'prueba de correos' FROM abasto.plan WHERE codigo = 'prueba' "
            "LIMIT 1",
            (empresa_id, vence),
        )


def _sin_datos_desde(admin: str, empresa_id: UUID, dias: int) -> None:
    ejecutar_sql(admin, "UPDATE abasto.empresa SET creado_en = now() - make_interval(days => %s) WHERE id = %s", dias, empresa_id)


def _destinatarios(adaptador: AdaptadorFalso, plantilla: str) -> list[str]:
    return sorted(m.destinatario for m in adaptador.mensajes if m.plantilla == plantilla)


def test_reglas_puras_de_montos_y_fechas() -> None:
    assert monto_de({"mensual_uf": 2.5}, "mensual") == "2,5 UF + IVA al mes"
    assert monto_de({"mensual_uf": 2}, "anual") == "24 UF + IVA al año"
    assert monto_de(None, "mensual") == "precio a conversar"
    hoy = datetime(2026, 11, 20).date()
    assert proximo_aniversario(datetime(2025, 12, 1).date(), hoy) == datetime(2026, 12, 1).date()
    assert proximo_aniversario(datetime(2026, 11, 20).date(), hoy) == datetime(2027, 11, 20).date()
    datos = datos_de_transferencia("Banco: Banco de Ejemplo\nTitular: Abasto SpA\nRUT: 11.111.111-1\nCuenta: Corriente 123")
    assert datos == {
        "banco": "Banco de Ejemplo",
        "titular": "Abasto SpA",
        "rut_titular": "11.111.111-1",
        "cuenta": "Corriente 123",
    }
    assert datos_de_transferencia("Cuenta 123 en Banco X")["cuenta"] == "Cuenta 123 en Banco X"


async def test_antes_de_las_siete_no_manda_nada(escenario) -> None:
    adaptador = AdaptadorFalso()
    seis = OCHO_DE_LA_MANANA - timedelta(hours=2)
    _plan_de_prueba(escenario.admin, escenario.a.id, datetime.now(UTC) + timedelta(days=5))
    assert await pasada_diaria(escenario.motores.trabajador, adaptador, _opciones(escenario), "t1", seis) == {}
    assert adaptador.mensajes == []


async def test_prueba_por_vencer_sale_una_vez_y_solo_a_la_empresa(escenario) -> None:
    a = escenario.a
    _plan_de_prueba(escenario.admin, a.id, OCHO_DE_LA_MANANA + timedelta(days=5))
    adaptador = AdaptadorFalso()
    opciones = _opciones(escenario)
    await pasada_diaria(escenario.motores.trabajador, adaptador, opciones, "t1", OCHO_DE_LA_MANANA)
    assert _destinatarios(adaptador, "prueba_por_vencer") == ["admin1.a@abasto.test", "admin2.a@abasto.test"]
    assert all("@abasto.test" in m.destinatario and ".b@" not in m.destinatario for m in adaptador.mensajes)
    mensaje = next(m for m in adaptador.mensajes if m.plantilla == "prueba_por_vencer")
    assert "5 días" in mensaje.texto and mensaje.baja is None  # esencial: sin baja
    # La misma pasada otra vez, y media hora después: la clave en la base no deja repetir.
    await pasada_diaria(escenario.motores.trabajador, adaptador, opciones, "t2", OCHO_DE_LA_MANANA)
    await pasada_diaria(escenario.motores.trabajador, adaptador, opciones, "t3", OCHO_DE_LA_MANANA + timedelta(minutes=30))
    assert len(_destinatarios(adaptador, "prueba_por_vencer")) == 2
    claves = filas(
        escenario.admin,
        "SELECT clave_idempotencia, estado, empresa_id FROM abasto.envio_correo WHERE plantilla = 'prueba_por_vencer'",
    )
    assert len(claves) == 2 and all(c[1] == "enviado" and c[2] == a.id for c in claves)
    assert all(c[0].startswith(f"prueba_por_vencer:{a.id}:") for c in claves)
    # A falta de 1 día sale la etapa siguiente; vencida, la de «vencida».
    await pasada_diaria(escenario.motores.trabajador, adaptador, opciones, "t4", OCHO_DE_LA_MANANA + timedelta(days=4))
    assert len(_destinatarios(adaptador, "prueba_por_vencer")) == 4
    await pasada_diaria(escenario.motores.trabajador, adaptador, opciones, "t5", OCHO_DE_LA_MANANA + timedelta(days=7))
    assert _destinatarios(adaptador, "prueba_vencida") == ["admin1.a@abasto.test", "admin2.a@abasto.test"]


async def test_datos_sin_actualizar_respeta_la_preferencia_y_lleva_baja(escenario) -> None:
    a = escenario.a
    _sin_datos_desde(escenario.admin, a.id, 4)
    ejecutar_sql(
        escenario.admin,
        "INSERT INTO abasto.preferencia_aviso (usuario_id, evento, por_correo) VALUES (%s, 'correo.datos_sin_actualizar', false)",
        a.admin1,
    )
    adaptador = AdaptadorFalso()
    await pasada_diaria(escenario.motores.trabajador, adaptador, _opciones(escenario), "t1", OCHO_DE_LA_MANANA)
    enviados = [m for m in adaptador.mensajes if m.plantilla == "datos_sin_actualizar"]
    assert [m.destinatario for m in enviados] == ["admin2.a@abasto.test"]
    assert enviados[0].baja is not None and "/correo/baja/un-clic?token=" in enviados[0].baja
    assert "/correo/baja?token=" in enviados[0].texto
    # Sin clave para firmar la baja, un opcional no sale.
    otro = AdaptadorFalso()
    _sin_datos_desde(escenario.admin, escenario.b.id, 4)
    await pasada_diaria(escenario.motores.trabajador, otro, escenario.opciones, "t2", OCHO_DE_LA_MANANA)
    assert [m for m in otro.mensajes if m.plantilla == "datos_sin_actualizar"] == []


async def test_una_falla_temporal_se_reintenta_en_otra_pasada(escenario) -> None:
    a = escenario.a
    envio = EnvioCiclo(a.id, a.admin1, "admin1.a@abasto.test", "prueba_vencida",
                       {"nombre": "Ana", "empresa": a.nombre, "enlace_planes": "http://localhost:3000/plan"},
                       f"prueba_vencida:{a.id}:{a.admin1}:x", "empresa", a.id)  # fmt: skip
    falla = AdaptadorFalso([ErrorEnvioTemporal("TIEMPO_AGOTADO")])
    motor, opciones = escenario.motores.trabajador, _opciones(escenario)
    assert await enviar_del_ciclo(motor, falla, opciones, envio, "t1") == ResultadoCiclo.FALLIDO
    assert fila(escenario.admin, "SELECT estado, ultimo_error FROM abasto.envio_correo WHERE clave_idempotencia = %s",
                envio.clave) == ("en_cola", "TIEMPO_AGOTADO")  # fmt: skip
    assert await enviar_del_ciclo(motor, falla, opciones, envio, "t2") == ResultadoCiclo.ENVIADO
    assert await enviar_del_ciclo(motor, falla, opciones, envio, "t3") == ResultadoCiclo.OMITIDO_YA_ENVIADO
    assert fila(escenario.admin, "SELECT estado, intentos FROM abasto.envio_correo WHERE clave_idempotencia = %s",
                envio.clave) == ("enviado", 2)  # fmt: skip


async def test_resumen_del_fundador_va_a_los_super_admin(escenario) -> None:
    adaptador = AdaptadorFalso()
    await pasada_diaria(escenario.motores.trabajador, adaptador, _opciones(escenario), "t1", OCHO_DE_LA_MANANA)
    assert _destinatarios(adaptador, "resumen_fundador") == ["super1@abasto.test", "super2@abasto.test"]
    assert fila(escenario.admin, "SELECT count(*) FROM abasto.envio_correo WHERE plantilla = 'resumen_fundador' "
                "AND empresa_id IS NULL AND estado = 'enviado'")[0] == 2  # fmt: skip
    await pasada_diaria(escenario.motores.trabajador, adaptador, _opciones(escenario), "t2", OCHO_DE_LA_MANANA)
    assert len(_destinatarios(adaptador, "resumen_fundador")) == 2


def _solicitud_activa(admin: str, empresa_id: UUID, confirmada: bool) -> UUID:
    with psycopg.connect(admin, autocommit=True) as conexion, conexion.transaction():
        fijar_contexto(conexion, empresa_id=empresa_id)
        creada = conexion.execute(
            "INSERT INTO abasto.solicitud_plan_pago (empresa_id, estado, origen, plan_codigo, contacto_nombre, contacto_correo, "
            "periodicidad, condiciones, activada_en, transferencia_confirmar_antes_de, transferencia_confirmada_en) "
            "VALUES (%s, 'activo', 'desde_abasto', 'una_sucursal', 'Ana', 'admin1.a@abasto.test', 'mensual', "
            "'{\"mensual_uf\": 2}'::jsonb, now(), now() + interval '5 days', CASE WHEN %s THEN now() END) RETURNING id",
            (empresa_id, confirmada),
        ).fetchone()
    assert creada is not None
    return UUID(str(creada[0]))


def _evento(escenario, evento: str, referencia: UUID, usuario: UUID | None = None, **extra) -> ArgumentosEvento:  # noqa: ANN001, ANN003
    return ArgumentosEvento(v=1, evento=evento, empresa_id=escenario.a.id, referencia_id=referencia, usuario_id=usuario,  # type: ignore[arg-type]
                            ocurrido_en=datetime.now(UTC), traza_id="traza", **extra)  # fmt: skip


async def test_pago_recibido_y_recordatorio(escenario) -> None:
    a, motor, opciones = escenario.a, escenario.motores.trabajador, _opciones(escenario)
    pendiente = _solicitud_activa(escenario.admin, a.id, confirmada=False)
    adaptador = AdaptadorFalso()
    # Pendiente de pago: el evento de pago no manda nada; al 3.er día sale el recordatorio.
    assert await ejecutar_evento(motor, adaptador, opciones, _evento(escenario, "pago_recibido", pendiente), "t1") == []
    await pasada_diaria(motor, adaptador, opciones, "t2", OCHO_DE_LA_MANANA + timedelta(days=3))
    recordatorios = [m for m in adaptador.mensajes if m.plantilla == "recordatorio_pago"]
    assert sorted(m.destinatario for m in recordatorios) == ["admin1.a@abasto.test", "admin2.a@abasto.test"]
    assert "2 UF + IVA al mes" in recordatorios[0].texto  # el monto sale de `condiciones`, no se inventa
    ejecutar_sql(
        escenario.admin, "UPDATE abasto.solicitud_plan_pago SET transferencia_confirmada_en = now() WHERE id = %s", pendiente
    )
    resultados = await ejecutar_evento(motor, adaptador, opciones, _evento(escenario, "pago_recibido", pendiente), "t3")
    assert resultados == [ResultadoCiclo.ENVIADO, ResultadoCiclo.ENVIADO]
    otra_vez = await ejecutar_evento(motor, adaptador, opciones, _evento(escenario, "pago_recibido", pendiente), "t4")
    assert otra_vez == [ResultadoCiclo.OMITIDO_YA_ENVIADO] * 2
    # Una solicitud de otra empresa no se lee desde la empresa `a`.
    ajena = _solicitud_activa(escenario.admin, escenario.b.id, confirmada=True)
    assert await ejecutar_evento(motor, adaptador, opciones, _evento(escenario, "pago_recibido", ajena), "t5") == []


async def test_bienvenida_y_dispositivo_nuevo_por_evento(escenario) -> None:
    a, motor, opciones = escenario.a, escenario.motores.trabajador, _opciones(escenario)
    _plan_de_prueba(escenario.admin, a.id, datetime.now(UTC) + timedelta(days=30))
    adaptador = AdaptadorFalso()
    await ejecutar_evento(motor, adaptador, opciones, _evento(escenario, "prueba_iniciada", a.id, a.admin1), "t1")
    await ejecutar_evento(motor, adaptador, opciones, _evento(escenario, "prueba_iniciada", a.id, a.admin1), "t2")
    assert _destinatarios(adaptador, "bienvenida_prueba") == ["admin1.a@abasto.test"]
    huella = secrets.token_hex(32)
    evento = _evento(escenario, "nuevo_dispositivo", a.admin1, a.admin1, navegador="Edge en Windows", huella=huella)
    await ejecutar_evento(motor, adaptador, opciones, evento, "t3")
    mensaje = next(m for m in adaptador.mensajes if m.plantilla == "nuevo_dispositivo")
    assert "Edge en Windows" in mensaje.texto and "IP" in mensaje.texto
    # Alguien de la empresa `b` no recibe nada por un evento de la empresa `a`.
    assert (
        await ejecutar_evento(motor, adaptador, opciones, _evento(escenario, "prueba_iniciada", a.id, escenario.b.admin1), "t4")
        == []
    )


async def test_baja_publica_con_token(escenario) -> None:
    a = escenario.a
    clave = clave_de_baja(escenario.config.cursor_clave_hmac)
    token = firmar_baja(clave, a.admin1, "resumen_matutino", datetime.now(UTC))
    with cliente_de(crear_aplicacion(escenario.config)) as cliente:
        consulta = cliente.post("/api/v1/correo/baja/consultar", json={"token": token})
        assert consulta.status_code == 200 and consulta.json()["categoria"] == "resumen_matutino"
        assert fila(escenario.admin, "SELECT count(*) FROM abasto.preferencia_aviso WHERE usuario_id = %s", a.admin1)[0] == 0
        for _ in range(2):  # repetible
            assert cliente.post("/api/v1/correo/baja", json={"token": token}).status_code == 200
        malo = token[:-3] + ("AAA" if not token.endswith("AAA") else "BBB")
        assert cliente.post("/api/v1/correo/baja", json={"token": malo}).status_code == 404
        falso = firmar_baja(clave_de_baja(SecretStr(secrets.token_urlsafe(32))), a.admin1, "resumen_matutino", datetime.now(UTC))
        assert cliente.post("/api/v1/correo/baja", json={"token": falso}).status_code == 404
    assert filas(escenario.admin, "SELECT usuario_id, evento, por_correo FROM abasto.preferencia_aviso") == [
        (a.admin1, "correo.resumen_matutino", False)
    ]


def test_el_buzon_pone_list_unsubscribe(tmp_path) -> None:  # noqa: ANN001
    import asyncio  # noqa: PLC0415

    from abasto_api.correo.buzon import BuzonArchivos, listar_mensajes  # noqa: PLC0415
    from abasto_api.correo.mensaje import MensajeCorreo  # noqa: PLC0415

    buzon = BuzonArchivos(tmp_path, remitente="Abasto <no-responder@abasto.test>", ambiente="local")
    baja = "http://localhost:3000/correo/baja/un-clic?token=x.y"
    asyncio.run(buzon.enviar(MensajeCorreo("resumen_matutino", "ana@abasto.test", "Asunto", "texto", "<p>h</p>", baja=baja)))
    crudo = message_from_bytes(listar_mensajes(tmp_path)[0].ruta_eml.read_bytes())
    assert crudo["List-Unsubscribe"] == f"<{baja}>" and crudo["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
