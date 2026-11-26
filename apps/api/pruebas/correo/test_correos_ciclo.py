"""Los correos del ciclo de vida en el trabajador: cuándo sale cada uno, idempotencia, preferencias, aislamiento y baja.

Datos sintéticos (`@abasto.test`). El reloj se fija con `ahora` para no depender de la hora en que corre la prueba.
"""

import asyncio
import dataclasses
import json
import re
import secrets
from collections.abc import Mapping
from datetime import UTC, date, datetime, timedelta
from email import message_from_bytes
from uuid import UUID

import procrastinate
import psycopg
import pytest
from procrastinate.testing import InMemoryConnector
from pydantic import SecretStr
from utiles_api import cliente_de
from utiles_correo import AdaptadorFalso, Escenario, ejecutar_sql, fila, filas
from utiles_puerta import fijar_contexto

from abasto_api.aplicacion import crear_aplicacion
from abasto_api.correo.baja import clave_de_baja, firmar_baja
from abasto_api.correo.ciclo import MAX_INTENTOS, EnvioCiclo, ResultadoCiclo, enviar_del_ciclo
from abasto_api.correo.mensaje import ErrorEnvioTemporal, MensajeCorreo, ResultadoEnvio
from abasto_api.correo.opciones import OpcionesCorreo
from abasto_api.correo.plantillas import CATEGORIA_OPCIONAL, ZONA_SANTIAGO
from abasto_api.correo.programacion import resumen_por_correo, un_anio_despues
from abasto_api.trabajos.correos_ciclo import (
    ESPERA_REINTENTO_EVENTO,
    NOMBRE_EVENTO,
    ArgumentosEvento,
    ErrorEventoPendiente,
    datos_de_transferencia,
    ejecutar_evento,
    ejecutar_evento_o_reintentar,
    monto_de,
    monto_primer_pago,
    pasada_diaria,
    proximo_aniversario,
    registrar_correos_del_ciclo,
    texto_de_reuniones,
)

OCHO_DE_LA_MANANA = datetime.now(ZONA_SANTIAGO).replace(hour=8, minute=0, second=0, microsecond=0).astimezone(UTC)


def _opciones(escenario: Escenario) -> OpcionesCorreo:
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


def _envejecer_envios(admin: str, minutos: int = 20) -> None:
    """Simula que pasó el plazo de toma: corre sin disparadores, que si no fijarían `actualizado_en` en `now()`."""
    with psycopg.connect(admin, autocommit=True) as conexion, conexion.transaction():
        conexion.execute("SET LOCAL session_replication_role = replica")
        conexion.execute("UPDATE abasto.envio_correo SET actualizado_en = actualizado_en - make_interval(mins => %s)", (minutos,))


def _destinatarios(adaptador: AdaptadorFalso, plantilla: str) -> list[str]:
    return sorted(m.destinatario for m in adaptador.mensajes if m.plantilla == plantilla)


def test_reglas_puras_de_montos_y_fechas() -> None:
    assert monto_de({"mensual_uf": 2.5}, "mensual") == "2,5 UF + IVA al mes"
    assert monto_de({"mensual_uf": 2}, "anual") == "24 UF + IVA al año"
    assert monto_de(None, "mensual") == "precio a conversar"
    # El precio en pesos acordado al activar manda sobre la UF de la contratación.
    assert monto_de({"mensual_uf": 4, "precio_acordado_clp": 150000}, "mensual") == "$150.000 + IVA al mes"
    assert monto_de({"precio_acordado_clp": 150000}, "anual") == "$1.800.000 + IVA al año"
    assert monto_primer_pago({"precio_acordado_clp": 0, "puesta_en_marcha_a_pagar_uf": 10}, "mensual") == (
        "10 UF + IVA de puesta en marcha"
    )
    assert monto_primer_pago({"precio_acordado_clp": 0}, "mensual") == "$0 + IVA al mes"
    assert monto_primer_pago({"mensual_uf": 4, "puesta_en_marcha_a_pagar_uf": 2.5}, "mensual") == (
        "4 UF + IVA al mes, más 2,5 UF + IVA de puesta en marcha"
    )
    hoy = datetime(2026, 11, 20).date()
    assert proximo_aniversario(datetime(2025, 12, 1).date(), hoy) == datetime(2026, 12, 1).date()
    assert proximo_aniversario(datetime(2026, 11, 20).date(), hoy) == datetime(2027, 11, 20).date()
    # Los datos de la cuenta van todos, tal como los cargó el fundador: ni se pierden líneas ni se inventan campos.
    assert datos_de_transferencia(
        "Nombre: Abasto SpA\nBanco: Uno; Tipo de cuenta: Vista\n\nCuenta: 123\nCorreo: p@abasto.test"
    ) == ("Nombre: Abasto SpA · Banco: Uno · Tipo de cuenta: Vista · Cuenta: 123 · Correo: p@abasto.test")
    assert datos_de_transferencia("Cuenta 123 en Banco X") == "Cuenta 123 en Banco X"
    assert un_anio_despues(date(2028, 2, 29)) == date(2029, 2, 28)  # el pago anual del 29 de febrero no rompe
    assert un_anio_despues(date(2026, 11, 20)) == date(2027, 11, 20)


def test_el_resumen_matutino_sale_solo_de_7_a_10_de_santiago() -> None:
    hoy = datetime.now(ZONA_SANTIAGO)

    def a_las(hora: int, minuto: int = 0) -> datetime:
        return hoy.replace(hour=hora, minute=minuto).astimezone(UTC)

    assert [resumen_por_correo(False, a_las(h, m)) for h, m in ((6, 59), (7, 0), (9, 59), (10, 0), (22, 30))] == [
        False, True, True, False, False,
    ]  # fmt: skip
    assert not resumen_por_correo(True, a_las(8))  # con WhatsApp o Teams verificado va por ahí, no por correo


async def test_de_noche_no_sale_el_resumen_del_fundador(escenario) -> None:
    adaptador = AdaptadorFalso()
    noche = OCHO_DE_LA_MANANA + timedelta(hours=14, minutes=30)  # 22:30 de Santiago
    await pasada_diaria(escenario.motores.trabajador, adaptador, _opciones(escenario), "t1", noche)
    assert _destinatarios(adaptador, "resumen_fundador") == [] and _destinatarios(adaptador, "resumen_matutino") == []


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


async def test_una_empresa_no_activa_no_recibe_correos_opcionales(escenario) -> None:
    """01 RF-PLAT-080.CA3 y CA8: suspendida, solo lo que siempre llega; por eliminar, solo los avisos de su borrado."""
    _sin_datos_desde(escenario.admin, escenario.a.id, 4)
    _sin_datos_desde(escenario.admin, escenario.b.id, 4)
    ejecutar_sql(
        escenario.admin,
        "UPDATE abasto.empresa SET estado = 'suspendida', motivo_suspension = 'falta_de_pago' WHERE id = %s",
        escenario.a.id,
    )
    ejecutar_sql(
        escenario.admin,
        "UPDATE abasto.empresa SET estado = 'por_eliminar', estado_antes_de_eliminar = 'activa', "
        "eliminacion_programada_en = now() + interval '14 days' WHERE id = %s",
        escenario.b.id,
    )
    adaptador = AdaptadorFalso()
    await pasada_diaria(escenario.motores.trabajador, adaptador, _opciones(escenario), "t1", OCHO_DE_LA_MANANA)
    assert [m for m in adaptador.mensajes if m.plantilla in CATEGORIA_OPCIONAL] == []
    assert [m for m in adaptador.mensajes if m.empresa_id == escenario.b.id] == []


async def test_una_falla_temporal_se_reintenta_en_otra_pasada(escenario) -> None:
    a = escenario.a
    envio = EnvioCiclo(a.id, a.admin1, "admin1.a@abasto.test", "prueba_vencida",
                       {"nombre": "Ana", "empresa": a.nombre, "enlace_planes": "http://localhost:3000/plan"},
                       f"prueba_vencida:{a.id}:{a.admin1}:x", "empresa", a.id)  # fmt: skip
    falla = AdaptadorFalso([ErrorEnvioTemporal("TIEMPO_AGOTADO")])
    motor, opciones = escenario.motores.trabajador, _opciones(escenario)
    assert await enviar_del_ciclo(motor, falla, opciones, envio, "t1") == ResultadoCiclo.PENDIENTE
    assert fila(escenario.admin, "SELECT estado, ultimo_error FROM abasto.envio_correo WHERE clave_idempotencia = %s",
                envio.clave) == ("en_cola", "TIEMPO_AGOTADO")  # fmt: skip
    # Dentro del plazo de toma, otra pasada no la retoma; vencido el plazo, sí.
    assert await enviar_del_ciclo(motor, falla, opciones, envio, "t2") == ResultadoCiclo.EN_CURSO
    _envejecer_envios(escenario.admin)
    assert await enviar_del_ciclo(motor, falla, opciones, envio, "t3") == ResultadoCiclo.ENVIADO
    assert await enviar_del_ciclo(motor, falla, opciones, envio, "t4") == ResultadoCiclo.OMITIDO_YA_ENVIADO
    assert fila(escenario.admin, "SELECT estado, intentos FROM abasto.envio_correo WHERE clave_idempotencia = %s",
                envio.clave) == ("enviado", 2)  # fmt: skip
    assert len(falla.mensajes) == 2


async def test_sin_mas_intentos_queda_fallido(escenario) -> None:
    a = escenario.a
    envio = EnvioCiclo(a.id, a.admin1, "admin1.a@abasto.test", "prueba_vencida",
                       {"nombre": "Ana", "empresa": a.nombre, "enlace_planes": "http://localhost:3000/plan"},
                       f"prueba_vencida:{a.id}:{a.admin1}:agotado", "empresa", a.id)  # fmt: skip
    falla = AdaptadorFalso([ErrorEnvioTemporal("TIEMPO_AGOTADO")] * MAX_INTENTOS)
    motor, opciones = escenario.motores.trabajador, _opciones(escenario)
    resultados = []
    for n in range(MAX_INTENTOS + 1):
        resultados.append(await enviar_del_ciclo(motor, falla, opciones, envio, f"t{n}"))
        _envejecer_envios(escenario.admin)
    assert resultados == [ResultadoCiclo.PENDIENTE] * (MAX_INTENTOS - 1) + [
        ResultadoCiclo.FALLIDO, ResultadoCiclo.OMITIDO_YA_ENVIADO,
    ]  # fmt: skip
    assert fila(escenario.admin, "SELECT estado, intentos FROM abasto.envio_correo WHERE clave_idempotencia = %s",
                envio.clave) == ("fallido", MAX_INTENTOS)  # fmt: skip


class _AdaptadorLento(AdaptadorFalso):
    """Se queda «enviando» hasta que se abre la puerta: así dos pasadas se cruzan a mitad de un envío."""

    def __init__(self) -> None:
        super().__init__()
        self.puerta = asyncio.Event()
        self.enviando = asyncio.Event()

    async def enviar(self, mensaje: MensajeCorreo) -> ResultadoEnvio:
        self.enviando.set()
        await self.puerta.wait()
        return await super().enviar(mensaje)


async def test_dos_pasadas_a_la_vez_no_mandan_dos_veces(escenario) -> None:
    a = escenario.a
    envio = EnvioCiclo(a.id, a.admin1, "admin1.a@abasto.test", "prueba_vencida",
                       {"nombre": "Ana", "empresa": a.nombre, "enlace_planes": "http://localhost:3000/plan"},
                       f"prueba_vencida:{a.id}:{a.admin1}:a-la-vez", "empresa", a.id)  # fmt: skip
    motor, opciones = escenario.motores.trabajador, _opciones(escenario)
    lento, rapido = _AdaptadorLento(), AdaptadorFalso()
    primera = asyncio.create_task(enviar_del_ciclo(motor, lento, opciones, envio, "t1"))
    await asyncio.wait_for(lento.enviando.wait(), 10)
    # La segunda pasada corre mientras la primera envía (la fila ya está tomada y la transacción cerrada).
    assert await enviar_del_ciclo(motor, rapido, opciones, envio, "t2") == ResultadoCiclo.EN_CURSO
    lento.puerta.set()
    assert await primera == ResultadoCiclo.ENVIADO
    assert len(lento.mensajes) == 1 and rapido.mensajes == []


async def test_resumen_del_fundador_va_a_los_super_admin(escenario) -> None:
    adaptador = AdaptadorFalso()
    await pasada_diaria(escenario.motores.trabajador, adaptador, _opciones(escenario), "t1", OCHO_DE_LA_MANANA)
    assert _destinatarios(adaptador, "resumen_fundador") == ["super1@abasto.test", "super2@abasto.test"]
    assert fila(escenario.admin, "SELECT count(*) FROM abasto.envio_correo WHERE plantilla = 'resumen_fundador' "
                "AND empresa_id IS NULL AND estado = 'enviado'")[0] == 2  # fmt: skip
    await pasada_diaria(escenario.motores.trabajador, adaptador, _opciones(escenario), "t2", OCHO_DE_LA_MANANA)
    assert len(_destinatarios(adaptador, "resumen_fundador")) == 2


def test_texto_de_reuniones_con_hora_de_santiago() -> None:
    assert texto_de_reuniones([]) == "ninguna"
    diez = datetime(2026, 11, 25, 13, 0, tzinfo=UTC)  # 10:00 en Santiago (verano, UTC-3)
    assert texto_de_reuniones([(diez, "Ferretería\nUno"), (diez + timedelta(hours=5, minutes=30), "Dos")]) == (
        "2 (10:00 Ferretería Uno; 15:30 Dos)"
    )


async def test_resumen_del_fundador_cuenta_las_reuniones_de_hoy(escenario) -> None:
    a = escenario.a
    solicitud = _solicitud_activa(escenario.admin, a.id, confirmada=True)
    inicia = OCHO_DE_LA_MANANA + timedelta(hours=2)
    with psycopg.connect(escenario.admin, autocommit=True) as conexion, conexion.transaction():
        fijar_contexto(conexion, empresa_id=a.id)
        conexion.execute(
            "INSERT INTO abasto.reunion (empresa_id, solicitud_plan_pago_id, inicia_en, termina_en, bloqueo, persona_nombre, "
            "persona_correo) VALUES (%s, %s, %s, %s, tstzrange(%s, %s), 'Ana', 'admin1.a@abasto.test')",
            (a.id, solicitud, inicia, inicia + timedelta(hours=1), inicia, inicia + timedelta(hours=1, minutes=15)),
        )
    adaptador = AdaptadorFalso()
    await pasada_diaria(escenario.motores.trabajador, adaptador, _opciones(escenario), "t1", OCHO_DE_LA_MANANA)
    textos = [m.texto for m in adaptador.mensajes if m.plantilla == "resumen_fundador"]
    assert len(textos) == 2
    assert all(f"Reuniones de hoy: 1 (10:00 {a.nombre})" in t for t in textos)


def _solicitud_activa(
    admin: str,
    empresa_id: UUID,
    confirmada: bool,
    plan: str = "una_sucursal",
    periodicidad: str = "mensual",
    condiciones: Mapping[str, object] | None = None,
) -> UUID:
    with psycopg.connect(admin, autocommit=True) as conexion, conexion.transaction():
        fijar_contexto(conexion, empresa_id=empresa_id)
        creada = conexion.execute(
            "INSERT INTO abasto.solicitud_plan_pago (empresa_id, estado, origen, plan_codigo, contacto_nombre, contacto_correo, "
            "periodicidad, condiciones, activada_en, transferencia_confirmar_antes_de, transferencia_confirmada_en) "
            "VALUES (%s, 'activo', 'desde_abasto', %s, 'Ana', 'admin1.a@abasto.test', %s, "
            "%s::jsonb, now(), now() + interval '5 days', CASE WHEN %s THEN now() END) RETURNING id",
            (empresa_id, plan, periodicidad, json.dumps(condiciones or {"mensual_uf": 2}), confirmada),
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


def _cargar_transferencia(admin: str) -> None:
    ejecutar_sql(
        admin,
        "INSERT INTO abasto.configuracion_plataforma (clave, valor, vigente_desde, motivo) VALUES ('transferencia_datos', "
        "to_jsonb(%s::text), now(), 'prueba')",
        "Banco: Banco de Prueba\nTipo de cuenta: Corriente\nCuenta: 000123\nNombre: Abasto Prueba\nCorreo: pagos@abasto.test",
    )


async def test_datos_de_transferencia_al_activar_van_a_los_administradores(escenario) -> None:
    a, motor, opciones = escenario.a, escenario.motores.trabajador, _opciones(escenario)
    _cargar_transferencia(escenario.admin)
    condiciones = {"mensual_uf": None, "puesta_en_marcha_a_pagar_uf": 5, "precio_acordado_clp": 300000}
    pendiente = _solicitud_activa(escenario.admin, a.id, False, "corporativo", "anual", condiciones)
    adaptador = AdaptadorFalso()
    evento = _evento(escenario, "contratacion_transferencia", pendiente)
    assert await ejecutar_evento(motor, adaptador, opciones, evento, "t1") == [ResultadoCiclo.ENVIADO] * 2
    assert await ejecutar_evento(motor, adaptador, opciones, evento, "t2") == [ResultadoCiclo.OMITIDO_YA_ENVIADO] * 2
    assert _destinatarios(adaptador, "datos_transferencia") == ["admin1.a@abasto.test", "admin2.a@abasto.test"]
    texto = adaptador.mensajes[0].texto
    assert "$3.600.000 + IVA al año, más 5 UF + IVA de puesta en marcha" in texto and "Corporativo" in texto
    for linea in ("Banco: Banco de Prueba", "Tipo de cuenta: Corriente", "Cuenta: 000123", "Nombre: Abasto Prueba"):
        assert linea in texto
    assert "pagos@abasto.test" in texto and "—" not in texto
    # Ni la solicitud de otra empresa, ni una ya confirmada, ni una sin transferencia (factura) mandan los datos.
    ajena = _solicitud_activa(escenario.admin, escenario.b.id, False)
    assert await ejecutar_evento(motor, adaptador, opciones, _evento(escenario, "contratacion_transferencia", ajena), "t3") == []
    confirmada = _solicitud_activa(escenario.admin, a.id, True)
    otro = _evento(escenario, "contratacion_transferencia", confirmada)
    assert await ejecutar_evento(motor, adaptador, opciones, otro, "t4") == []
    ejecutar_sql(
        escenario.admin,
        "UPDATE abasto.solicitud_plan_pago SET transferencia_confirmar_antes_de = NULL, transferencia_confirmada_en = NULL "
        "WHERE id = %s",
        confirmada,
    )
    assert await ejecutar_evento(motor, adaptador, opciones, otro, "t5") == []
    assert len(adaptador.mensajes) == 2


async def test_el_pago_recibido_no_afirma_un_monto_que_no_conoce(escenario) -> None:
    a, motor, opciones = escenario.a, escenario.motores.trabajador, _opciones(escenario)
    condiciones = {"mensual_uf": 4, "puesta_en_marcha_a_pagar_uf": 5, "precio_acordado_clp": 150000}
    pagada = _solicitud_activa(escenario.admin, a.id, True, "pago", condiciones=condiciones)
    adaptador = AdaptadorFalso()
    await ejecutar_evento(motor, adaptador, opciones, _evento(escenario, "pago_recibido", pagada), "t1")
    texto = adaptador.mensajes[0].texto
    assert "Recibimos tu pago del plan Premium" in texto and "pago de $" not in texto
    assert (
        "Lo acordado: $150.000 + IVA al mes, más 5 UF + IVA de puesta en marcha." in texto
    )  # el precio fijo, sin sumar UF ni IVA
    # Con precio 0 solo se paga la puesta en marcha: no hay un período pagado que afirmar.
    piloto = _solicitud_activa(
        escenario.admin, a.id, True, "pago", condiciones={"puesta_en_marcha_a_pagar_uf": 5, "precio_acordado_clp": 0}
    )
    await ejecutar_evento(motor, adaptador, opciones, _evento(escenario, "pago_recibido", piloto), "t2")
    assert "vigente hasta" in texto and "vigente hasta" not in adaptador.mensajes[-1].texto


async def test_a_una_empresa_suspendida_no_se_le_recuerda_el_pago(escenario) -> None:
    a, motor, opciones = escenario.a, escenario.motores.trabajador, _opciones(escenario)
    _solicitud_activa(escenario.admin, a.id, False)
    ejecutar_sql(
        escenario.admin,
        "UPDATE abasto.empresa SET estado = 'suspendida', motivo_suspension = 'falta_de_pago', suspendida_en = now() "
        "WHERE id = %s",
        a.id,
    )
    adaptador = AdaptadorFalso()
    await pasada_diaria(motor, adaptador, opciones, "t1", OCHO_DE_LA_MANANA + timedelta(days=3))
    assert _destinatarios(adaptador, "recordatorio_pago") == []
    # Al reactivarla, el recordatorio que toca sale.
    ejecutar_sql(
        escenario.admin,
        "UPDATE abasto.empresa SET estado = 'activa', motivo_suspension = NULL, suspendida_en = NULL WHERE id = %s",
        a.id,
    )
    await pasada_diaria(motor, adaptador, opciones, "t2", OCHO_DE_LA_MANANA + timedelta(days=3))
    assert len(_destinatarios(adaptador, "recordatorio_pago")) == 2


async def test_el_monto_corregido_llega_una_vez_por_correccion(escenario) -> None:
    a, motor, opciones = escenario.a, escenario.motores.trabajador, _opciones(escenario)
    condiciones = {"precio_acordado_clp": 140000, "transferencia_cambio_en": "2026-11-24T12:00:00+00:00"}
    solicitud = _solicitud_activa(escenario.admin, a.id, False, "pago", condiciones=condiciones)
    adaptador = AdaptadorFalso()
    evento = _evento(escenario, "transferencia_corregida", solicitud)
    assert await ejecutar_evento(motor, adaptador, opciones, evento, "t1") == [ResultadoCiclo.ENVIADO] * 2
    assert await ejecutar_evento(motor, adaptador, opciones, evento, "t2") == [ResultadoCiclo.OMITIDO_YA_ENVIADO] * 2
    assert _destinatarios(adaptador, "transferencia_corregida") == ["admin1.a@abasto.test", "admin2.a@abasto.test"]
    texto = adaptador.mensajes[0].texto
    assert "$140.000 + IVA al mes" in texto and "Premium" in texto and "/plan" in texto and "AB-" in texto
    # Otra corrección es otro correo, con el monto de ese momento.
    ejecutar_sql(
        escenario.admin,
        "UPDATE abasto.solicitud_plan_pago SET condiciones = condiciones || %s::jsonb WHERE id = %s",
        json.dumps({"precio_acordado_clp": 130000, "transferencia_cambio_en": "2026-11-24T13:00:00+00:00"}),
        solicitud,
    )
    assert await ejecutar_evento(motor, adaptador, opciones, evento, "t3") == [ResultadoCiclo.ENVIADO] * 2
    assert "$130.000 + IVA al mes" in adaptador.mensajes[-1].texto
    # Confirmada o quitada, ya no se pide.
    ejecutar_sql(
        escenario.admin, "UPDATE abasto.solicitud_plan_pago SET transferencia_confirmada_en = now() WHERE id = %s", solicitud
    )
    assert await ejecutar_evento(motor, adaptador, opciones, evento, "t4") == []


async def test_una_transferencia_reabierta_se_recuerda_desde_que_se_reabrio(escenario) -> None:
    a, motor, opciones = escenario.a, escenario.motores.trabajador, _opciones(escenario)
    solicitud = _solicitud_activa(escenario.admin, a.id, False)
    adaptador = AdaptadorFalso()
    await pasada_diaria(motor, adaptador, opciones, "t1", OCHO_DE_LA_MANANA + timedelta(days=7))
    assert len(_destinatarios(adaptador, "recordatorio_pago")) == 2  # la etapa 7 ya salió
    reabierta = OCHO_DE_LA_MANANA + timedelta(days=20)
    ejecutar_sql(
        escenario.admin,
        "UPDATE abasto.solicitud_plan_pago SET condiciones = condiciones || %s::jsonb WHERE id = %s",
        json.dumps({"transferencia_reabierta_en": reabierta.isoformat()}),
        solicitud,
    )
    await pasada_diaria(motor, adaptador, opciones, "t2", reabierta + timedelta(days=1))
    assert len(_destinatarios(adaptador, "recordatorio_pago")) == 2  # recién reabierta: todavía no
    await pasada_diaria(motor, adaptador, opciones, "t3", reabierta + timedelta(days=7))
    assert len(_destinatarios(adaptador, "recordatorio_pago")) == 4


async def test_los_datos_de_transferencia_por_campo_van_en_el_correo(escenario) -> None:
    a, motor, opciones = escenario.a, escenario.motores.trabajador, _opciones(escenario)
    ejecutar_sql(
        escenario.admin,
        "INSERT INTO abasto.configuracion_plataforma (clave, valor, vigente_desde, motivo) "
        "VALUES ('transferencia_datos', %s::jsonb, now(), 'prueba')",
        json.dumps({"banco": "Banco de Prueba", "numero": "000123", "titular": None}),
    )
    pendiente = _solicitud_activa(escenario.admin, a.id, False)
    adaptador = AdaptadorFalso()
    await ejecutar_evento(motor, adaptador, opciones, _evento(escenario, "contratacion_transferencia", pendiente), "t1")
    assert "Banco: Banco de Prueba · Número de cuenta: 000123\n" in adaptador.mensajes[0].texto


async def test_la_renovacion_anual_usa_el_precio_y_el_plan_vigentes(escenario) -> None:
    """Lo acordado al activar es el primer pago; si después cambió el precio o el plan, la renovación va por lo vigente."""
    a, motor, opciones = escenario.a, escenario.motores.trabajador, _opciones(escenario)
    _solicitud_activa(escenario.admin, a.id, True, "corporativo", "anual", {"precio_acordado_clp": 300000})
    with psycopg.connect(escenario.admin, autocommit=True) as conexion, conexion.transaction():
        fijar_contexto(conexion, empresa_id=a.id)
        conexion.execute("UPDATE abasto.plan_asignado SET hasta = now() WHERE empresa_id = %s AND hasta IS NULL", (a.id,))
        conexion.execute(
            "INSERT INTO abasto.plan_asignado (empresa_id, plan_id, desde, motivo, precio_acordado_clp, forma_cobro) "
            "SELECT %s, id, now(), 'prueba de correos', 90000, 'factura' FROM abasto.plan WHERE codigo = 'pago' LIMIT 1",
            (a.id,),
        )
    adaptador = AdaptadorFalso()
    await pasada_diaria(motor, adaptador, opciones, "t1", OCHO_DE_LA_MANANA + timedelta(days=350))
    textos = [m.texto for m in adaptador.mensajes if m.plantilla == "renovacion_proxima"]
    assert len(textos) == 2
    assert all("plan Premium" in t and "$1.080.000 + IVA al año" in t for t in textos)


async def test_una_falla_temporal_en_un_evento_se_reintenta(escenario) -> None:
    a, motor, opciones = escenario.a, escenario.motores.trabajador, _opciones(escenario)
    pagada = _solicitud_activa(escenario.admin, a.id, confirmada=True)
    falla = AdaptadorFalso([ErrorEnvioTemporal("TIEMPO_AGOTADO")])
    evento = _evento(escenario, "pago_recibido", pagada)
    with pytest.raises(ErrorEventoPendiente):  # la cola reintenta el trabajo
        await ejecutar_evento_o_reintentar(motor, falla, opciones, evento, "t1")
    _envejecer_envios(escenario.admin)
    assert await ejecutar_evento_o_reintentar(motor, falla, opciones, evento, "t2") == [
        ResultadoCiclo.ENVIADO, ResultadoCiclo.OMITIDO_YA_ENVIADO,
    ]  # fmt: skip
    assert sorted(m.destinatario for m in falla.mensajes) == [
        "admin1.a@abasto.test", "admin1.a@abasto.test", "admin2.a@abasto.test",
    ]  # fmt: skip
    # La tarea `correo.evento` se declara con reintentos (5 ejecuciones, esperando más que el plazo de toma).
    app = procrastinate.App(connector=InMemoryConnector())
    registrar_correos_del_ciclo(app, motor, opciones, falla)
    estrategia = app.tasks[NOMBRE_EVENTO].retry_strategy
    assert estrategia is not None and estrategia.max_attempts == MAX_INTENTOS - 1  # type: ignore[attr-defined]
    assert estrategia.wait == ESPERA_REINTENTO_EVENTO  # type: ignore[attr-defined]


async def test_pago_anual_del_29_de_febrero(escenario) -> None:
    a, motor, opciones = escenario.a, escenario.motores.trabajador, _opciones(escenario)
    pagada = _solicitud_activa(escenario.admin, a.id, confirmada=True)
    ejecutar_sql(escenario.admin, "UPDATE abasto.solicitud_plan_pago SET periodicidad = 'anual', "
                 "transferencia_confirmada_en = '2028-02-29 12:00:00-03' WHERE id = %s", pagada)  # fmt: skip
    adaptador = AdaptadorFalso()
    resultados = await ejecutar_evento(motor, adaptador, opciones, _evento(escenario, "pago_recibido", pagada), "t1")
    assert resultados == [ResultadoCiclo.ENVIADO] * 2
    assert "28-02-2029" in adaptador.mensajes[0].texto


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
    dia = evento.ocurrido_en.astimezone(ZONA_SANTIAGO).strftime("%d-%m-%Y")
    assert "Edge en Windows" in mensaje.texto and dia in mensaje.texto
    assert re.search(r"\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}", mensaje.texto) is None  # ninguna IP en el correo
    # Es de la cuenta: sale en contexto de plataforma, sin empresa. El mismo navegador el mismo día no repite; otro día, sí.
    assert fila(escenario.admin, "SELECT empresa_id, entidad FROM abasto.envio_correo WHERE plantilla = 'nuevo_dispositivo'") == (
        None, "usuario",
    )  # fmt: skip
    assert await ejecutar_evento(motor, adaptador, opciones, evento, "t3b") == [ResultadoCiclo.OMITIDO_YA_ENVIADO]
    otro_dia = evento.model_copy(update={"ocurrido_en": evento.ocurrido_en + timedelta(days=200)})
    assert await ejecutar_evento(motor, adaptador, opciones, otro_dia, "t3c") == [ResultadoCiclo.ENVIADO]
    # Sin empresa también: el super-admin recibe su aviso.
    fundador = escenario.super_admins[0]
    del_fundador = ArgumentosEvento(v=1, evento="nuevo_dispositivo", referencia_id=fundador, usuario_id=fundador,
                                    navegador="Firefox en Mac", huella=secrets.token_hex(32), ocurrido_en=datetime.now(UTC),
                                    traza_id="traza")  # fmt: skip
    assert await ejecutar_evento(motor, adaptador, opciones, del_fundador, "t3d") == [ResultadoCiclo.ENVIADO]
    assert adaptador.mensajes[-1].destinatario == "super1@abasto.test"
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
        assert consulta.json()["activo"] is True
        assert fila(escenario.admin, "SELECT count(*) FROM abasto.preferencia_aviso WHERE usuario_id = %s", a.admin1)[0] == 0
        for _ in range(2):  # repetible
            assert cliente.post("/api/v1/correo/baja", json={"token": token}).status_code == 200
        # La página dice «Listo» porque la consulta lo lee de la base, no por un parámetro de la URL.
        assert cliente.post("/api/v1/correo/baja/consultar", json={"token": token}).json()["activo"] is False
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


def _dispositivo(admin: str, usuario: UUID, dias: int) -> None:
    ejecutar_sql(admin, "INSERT INTO abasto.dispositivo_conocido (usuario_id, huella, visto_en) "
                 "VALUES (%s, %s, now() - make_interval(days => %s))", usuario, secrets.token_hex(32), dias)  # fmt: skip


async def test_la_pasada_diaria_purga_dispositivos_de_quien_no_vuelve(escenario) -> None:
    a = escenario.a
    for dias in (200, 300):  # dormida: queda solo la más reciente (la marca de que la cuenta tuvo dispositivos)
        _dispositivo(escenario.admin, a.admin1, dias)
    for dias in (1, 250):  # activa: se va la vencida
        _dispositivo(escenario.admin, a.admin2, dias)
    _dispositivo(escenario.admin, a.desactivado, 1)
    with psycopg.connect(escenario.admin, autocommit=True) as conexion, conexion.transaction():
        conexion.execute("SET LOCAL session_replication_role = replica")
        conexion.execute("UPDATE abasto.usuario SET eliminado_en = now() WHERE id = %s", (a.desactivado,))
    cuenta = await pasada_diaria(escenario.motores.trabajador, AdaptadorFalso(), _opciones(escenario), "t1", OCHO_DE_LA_MANANA)
    assert cuenta["dispositivos_purgados"] == 3
    quedan = filas(escenario.admin, "SELECT usuario_id, (now() - visto_en) > interval '199 days' "
                   "FROM abasto.dispositivo_conocido")  # fmt: skip
    assert sorted(quedan) == sorted([(a.admin1, True), (a.admin2, False)])
    # El trabajador no puede leer la huella.
    with psycopg.connect(escenario.urls.trabajador, autocommit=True) as conexion:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conexion.execute("SELECT huella FROM abasto.dispositivo_conocido")
