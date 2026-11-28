"""Tablas de sucursales, equipo, plan y soporte: columnas, restricciones, índices, disparadores y carreras (Tarea 3 de B1).

Cumple 07 RF-BD-010.CA1 a CA8, RF-BD-008.CA1 a CA4 y 01 RNF-PLAT-002.CA3. Las pruebas que escriben usan la semilla de dos empresas
(`semilla_ab`) y fijan el contexto con SQL (`en_contexto_url`, decisión 3l del plan).
"""

import queue
import re
import threading
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

import psycopg
import psycopg.errors
import pytest
from utiles_contexto import (
    SemillaAB,
    agregar_administrador,
    en_contexto_url,
    esperar_bloqueo,
)
from utiles_especificacion import columnas_de_07

from abasto_api.errores.base_datos import traducir_error_bd
from abasto_api.errores.catalogo import ESTADO_HTTP, CodigoError
from abasto_api.modelos.enumeraciones import (
    AlcanceSoporte,
    CausaCancelacionCambioCorreo,
    EstadoAccesoSoporte,
    EstadoAlerta,
    EstadoCambioCorreo,
    EstadoInvitacion,
    EstadoMembresia,
    EstadoSolicitudPlanPago,
    FormaCobro,
    MotivoDescarte,
    OrigenSolicitudPlanPago,
    RolMembresia,
    RolSucursal,
    TipoAlerta,
)
from infra.rutas import RUTA_07
from infra.seeds.sinteticos import correo_sintetico

TABLAS = (
    "sucursal",
    "membresia",
    "membresia_sucursal",
    "invitacion",
    "plan_asignado",
    "preferencia_aviso",
    "solicitud_plan_pago",
    "acceso_soporte",
    "alerta_plataforma",
    "cambio_correo",
)
TABLAS_T = ("sucursal", "membresia", "membresia_sucursal", "invitacion", "plan_asignado", "solicitud_plan_pago", "acceso_soporte")

INDICES = {
    "sucursal": {
        "pk_sucursal",
        "uq_sucursal_empresa_id_id",
        "uq_sucursal_codigo",
        "uq_sucursal_nombre",
        "uq_sucursal_bodega_central",
        "ix_sucursal_empresa_id_activa",
    },
    "membresia": {
        "pk_membresia",
        "uq_membresia_empresa_id_id",
        "uq_membresia_empresa_id_usuario_id",
        "ix_membresia_usuario_id",
        "ix_membresia_empresa_id_rol_estado",
    },
    "membresia_sucursal": {"pk_membresia_sucursal", "ix_membresia_sucursal_empresa_id_sucursal_id"},
    "invitacion": {"pk_invitacion", "uq_invitacion_empresa_id_id", "uq_invitacion_token_hash", "uq_invitacion_correo_pendiente"},
    "plan_asignado": {"pk_plan_asignado", "uq_plan_asignado_empresa_id_id", "uq_plan_asignado_vigente"},
    "preferencia_aviso": {"pk_preferencia_aviso", "uq_preferencia_aviso_usuario_id_evento"},
    "solicitud_plan_pago": {
        "pk_solicitud_plan_pago",
        "uq_solicitud_plan_pago_empresa_id_id",
        "uq_solicitud_plan_pago_abierta",
        "ix_solicitud_plan_pago_estado_creado_en",
    },
    "acceso_soporte": {
        "pk_acceso_soporte",
        "uq_acceso_soporte_empresa_id_id",
        "uq_acceso_soporte_abierto",
        "ix_acceso_soporte_estado_vence_en",
    },
    "alerta_plataforma": {"pk_alerta_plataforma", "uq_alerta_plataforma_abierta", "ix_alerta_plataforma_empresa_id_abierta_en"},
    "cambio_correo": {"pk_cambio_correo", "uq_cambio_correo_pendiente"},
}
DISPARADORES = {
    "sucursal": {"sucursal_empresa_eliminada", "sucursal_marcar_actualizacion"},
    "membresia": {
        "membresia_empresa_eliminada",
        "membresia_marcar_actualizacion",
        "membresia_validar_transicion",
        "membresia_exigir_administrador",
        "membresia_espejo_miembro",  # B1, Tarea 5
        "membresia_borrar_canales",  # dejar una empresa (24-11-2026)
    },
    "membresia_sucursal": {"membresia_sucursal_empresa_eliminada", "membresia_sucursal_validar_encargado"},
    "invitacion": {
        "invitacion_empresa_eliminada",
        "invitacion_marcar_actualizacion",
        "invitacion_validar_transicion",
        "invitacion_validar_sucursales",
    },
    "plan_asignado": {"plan_asignado_empresa_eliminada", "plan_asignado_marcar_actualizacion"},
    "preferencia_aviso": {"preferencia_aviso_marcar_actualizacion"},
    "solicitud_plan_pago": {
        "solicitud_plan_pago_empresa_eliminada",
        "solicitud_plan_pago_marcar_actualizacion",
        "solicitud_plan_pago_validar_transicion",
    },
    "acceso_soporte": {
        "acceso_soporte_empresa_eliminada",
        "acceso_soporte_marcar_actualizacion",
        "acceso_soporte_validar_transicion",
        "acceso_soporte_validar_autorizacion",
    },
    "alerta_plataforma": {"alerta_plataforma_empresa_eliminada", "alerta_plataforma_validar_transicion"},
    "cambio_correo": {"cambio_correo_validar_transicion", "cambio_correo_correo_nuevo_libre"},
}
# PostgreSQL corta los identificadores a 63 bytes; el nombre de la convención de esta clave foránea tiene 70.
FK_PLAN_ASIGNADO_SOLICITUD = "fk_plan_asignado_empresa_id_solicitud_plan_pago_id_solicitud_plan_pago"[:63]
FKS_COMPUESTAS = {
    "fk_membresia_empresa_id_invitacion_id_invitacion",
    "fk_membresia_sucursal_empresa_id_membresia_id_membresia",
    "fk_membresia_sucursal_empresa_id_sucursal_id_sucursal",
    "fk_invitacion_empresa_id_membresia_id_membresia",
    FK_PLAN_ASIGNADO_SOLICITUD,
}
ENUMERACIONES: dict[str, type[StrEnum]] = {
    "sucursal.rol": RolSucursal,
    "membresia.rol": RolMembresia,
    "membresia.estado": EstadoMembresia,
    "invitacion.rol": RolMembresia,
    "invitacion.estado": EstadoInvitacion,
    "plan_asignado.forma_cobro": FormaCobro,
    "solicitud_plan_pago.estado": EstadoSolicitudPlanPago,
    "solicitud_plan_pago.origen": OrigenSolicitudPlanPago,
    "solicitud_plan_pago.motivo_descarte": MotivoDescarte,
    "acceso_soporte.estado": EstadoAccesoSoporte,
    "acceso_soporte.alcance": AlcanceSoporte,
    "alerta_plataforma.tipo": TipoAlerta,
    "alerta_plataforma.estado": EstadoAlerta,
    "cambio_correo.estado": EstadoCambioCorreo,
    "cambio_correo.causa_cancelacion": CausaCancelacionCambioCorreo,
}

_INSERTAR_INVITACION = (
    "INSERT INTO abasto.invitacion (correo, rol, sucursal_ids, estado, vence_en, token_hash) "
    "VALUES (%s, %s, %s, %s, now() + interval '7 days', %s)"
)
_INSERTAR_SUCURSAL = "INSERT INTO abasto.sucursal (codigo, nombre, rol) VALUES (%s, %s, %s)"


def _tipo_de_07(tipo: str) -> str:
    """El tipo como lo escribe 07: sin el esquema de los dominios y `timestamptz` en lugar del nombre largo."""
    return tipo.removeprefix("abasto.").replace("timestamp with time zone", "timestamptz")


def _admin_a(base, s: SemillaAB):
    return en_contexto_url(base.api, empresa_id=s.empresa_a, usuario_id=s.admin_a, rol="administrador")


def _plataforma(base, s: SemillaAB):
    return en_contexto_url(
        base.api, empresa_id=None, usuario_id=s.super_admin, rol="plataforma", es_plataforma=True, actor_tipo="super_admin"
    )


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-010.CA1")
# Atada a su versión (columnas de su 07); la compatibilidad anterior no la corre (28-11-2026: cobro en solicitud_plan_pago).
@pytest.mark.cabeza_propia
@pytest.mark.parametrize("tabla", TABLAS)
def test_columnas_como_en_07(conexion_migrada, tabla: str) -> None:
    filas = conexion_migrada.execute(
        "SELECT a.attname, format_type(a.atttypid, a.atttypmod), NOT a.attnotnull FROM pg_attribute a "
        "WHERE a.attrelid = to_regclass(%s) AND a.attnum > 0 AND NOT a.attisdropped",
        (f"abasto.{tabla}",),
    ).fetchall()
    assert {c: (_tipo_de_07(t), n) for c, t, n in filas} == columnas_de_07(RUTA_07, tabla)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA2")
@pytest.mark.parametrize("via", ["desactivar_con_la_api", "borrar_con_migraciones"])
def test_ultimo_administrador_no_se_desactiva(base_desechable, semilla_ab, via: str) -> None:
    s = semilla_ab
    with pytest.raises(psycopg.errors.RaiseException) as error:
        if via == "desactivar_con_la_api":
            with _admin_a(base_desechable, s) as con:
                con.execute(
                    "UPDATE abasto.membresia SET estado = 'desactivada', desactivada_en = now() WHERE id = %s",
                    (s.membresia_admin_a,),
                )
        else:
            with psycopg.connect(base_desechable.migraciones) as con:
                con.execute("DELETE FROM abasto.membresia WHERE id = %s", (s.membresia_admin_a,))
    assert error.value.diag.message_primary == "ULTIMO_ADMINISTRADOR"
    with psycopg.connect(base_desechable.migraciones) as con:
        assert con.execute("SELECT estado FROM abasto.membresia WHERE id = %s", (s.membresia_admin_a,)).fetchone() == ("activa",)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA2")
def test_dos_administradores_se_desactivan_a_la_vez_en_la_base(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    otro_usuario, otra_membresia = agregar_administrador(base_desechable.migraciones, s.empresa_a, correo_sintetico(7))
    barrera = threading.Barrier(2)
    errores: list[psycopg.Error] = []

    def desactivar(actor: UUID, membresia: UUID) -> None:
        try:
            with en_contexto_url(base_desechable.api, empresa_id=s.empresa_a, usuario_id=actor, rol="administrador") as con:
                con.execute("UPDATE abasto.membresia SET estado = 'desactivada' WHERE id = %s", (membresia,))
                barrera.wait(timeout=10)  # las dos confirman a la vez
        except psycopg.Error as e:
            errores.append(e)

    hilos = [
        threading.Thread(target=desactivar, args=(s.admin_a, otra_membresia)),
        threading.Thread(target=desactivar, args=(otro_usuario, s.membresia_admin_a)),
    ]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join(timeout=20)
    assert [e.diag.message_primary for e in errores] == ["ULTIMO_ADMINISTRADOR"]
    with psycopg.connect(base_desechable.migraciones) as con:
        assert con.execute(
            "SELECT count(*) FROM abasto.membresia WHERE empresa_id = %s AND rol = 'administrador' AND estado = 'activa'",
            (s.empresa_a,),
        ).fetchone() == (1,)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA3")
def test_dos_planes_vigentes_rechazados(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    with pytest.raises(psycopg.errors.UniqueViolation) as error, _admin_a(base_desechable, s) as con:
        con.execute("INSERT INTO abasto.plan_asignado (plan_id, desde) VALUES (%s, now())", (s.plan_gratis,))
    assert error.value.diag.constraint_name == "uq_plan_asignado_vigente"


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA7")
@pytest.mark.parametrize(
    "limites",
    ['{"limite_bodegas": 2}', '{"limite_usuarios": -1}', '{"ia_tope_mensual_usd": "5"}', '{"limite_sucursales": 1.5}', "[3]"],
)
def test_limites_propios_invalidos(base_desechable, semilla_ab, limites: str) -> None:
    with pytest.raises(psycopg.errors.CheckViolation) as error, psycopg.connect(base_desechable.migraciones) as con:
        con.execute(
            "UPDATE abasto.plan_asignado SET limites_propios = %s::jsonb WHERE empresa_id = %s", (limites, semilla_ab.empresa_a)
        )
    assert error.value.diag.constraint_name == "ck_plan_asignado_limites_validos"


@dataclass(frozen=True)
class CasoSinCarrera:
    nombre: str
    primera: str
    segunda: str
    restriccion: str


def _sucursal_central(numero: int) -> str:
    return (
        "INSERT INTO abasto.sucursal (empresa_id, codigo, nombre, rol) "
        f"VALUES (%(empresa)s, 'BC{numero}', 'Bodega central {numero}', 'bodega_central')"
    )


_SOLICITUD_ABIERTA = (
    "INSERT INTO abasto.solicitud_plan_pago (empresa_id, estado, origen, contacto_nombre, contacto_correo) "
    f"VALUES (%(empresa)s, 'solicitada', 'desde_abasto', 'Usuario 0009', '{correo_sintetico(9)}')"
)
_ACCESO_ABIERTO = (
    "INSERT INTO abasto.acceso_soporte (empresa_id, estado, alcance, motivo, duracion_horas, solicitado_por, solicitud_vence_en) "
    "VALUES (%(empresa)s, 'solicitado', 'lectura', 'Revisar la carga de ventas', 4, %(super_admin)s, now() + interval '48 hours')"
)


def _cambio_de_correo(numero: int, hash_: str) -> str:
    return (
        "INSERT INTO abasto.cambio_correo (usuario_id, correo_nuevo, motivo, estado, token_nuevo_hash, token_objecion_hash, "
        f"creado_por) VALUES (%(usuario)s, '{correo_sintetico(numero)}', 'Verificado por videollamada', 'pendiente', "
        f"repeat('{hash_}', 64), repeat('b', 64), %(super_admin)s)"
    )


CASOS_SIN_CARRERA = (
    CasoSinCarrera("bodega_central", _sucursal_central(1), _sucursal_central(2), "uq_sucursal_bodega_central"),
    CasoSinCarrera("solicitud_plan_pago", _SOLICITUD_ABIERTA, _SOLICITUD_ABIERTA, "uq_solicitud_plan_pago_abierta"),
    CasoSinCarrera("acceso_soporte", _ACCESO_ABIERTO, _ACCESO_ABIERTO, "uq_acceso_soporte_abierto"),
    CasoSinCarrera("cambio_correo", _cambio_de_correo(301, "a"), _cambio_de_correo(302, "c"), "uq_cambio_correo_pendiente"),
)


@pytest.mark.bd
@pytest.mark.criterio("RNF-PLAT-002.CA3")
@pytest.mark.parametrize("caso", CASOS_SIN_CARRERA, ids=lambda c: c.nombre)
def test_unicidad_sin_carreras(base_desechable, semilla_ab, empresa_vacia, caso: CasoSinCarrera) -> None:
    empresa, usuario = empresa_vacia
    valores = {"empresa": empresa, "usuario": usuario, "super_admin": semilla_ab.super_admin}
    primera = psycopg.connect(base_desechable.migraciones)
    primera.execute(caso.primera, valores)  # queda sin confirmar
    pid: queue.Queue[int] = queue.Queue()
    errores: list[psycopg.Error] = []

    def segunda() -> None:
        try:
            with psycopg.connect(base_desechable.migraciones) as con:
                pid.put(con.info.backend_pid)
                con.execute(caso.segunda, valores)
        except psycopg.Error as e:
            errores.append(e)

    hilo = threading.Thread(target=segunda)
    hilo.start()
    esperar_bloqueo(base_desechable.admin, pid.get(timeout=10))  # la segunda espera a la primera
    primera.commit()
    primera.close()
    hilo.join(timeout=10)
    assert [(type(e), e.diag.constraint_name) for e in errores] == [(psycopg.errors.UniqueViolation, caso.restriccion)]


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-010.CA1")
def test_indices_y_unicidades(conexion_migrada) -> None:
    filas = conexion_migrada.execute(
        "SELECT tablename, indexname, indexdef FROM pg_indexes WHERE schemaname = 'abasto' AND tablename = ANY(%s)",
        (list(TABLAS),),
    ).fetchall()
    por_tabla: dict[str, set[str]] = {tabla: set() for tabla in TABLAS}
    definiciones = {}
    for tabla, indice, definicion in filas:
        por_tabla[tabla].add(indice)
        definiciones[indice] = definicion
    assert por_tabla == INDICES
    assert "NULLS NOT DISTINCT" in definiciones["uq_alerta_plataforma_abierta"]
    assert "WHERE (estado = 'abierta'::text)" in definiciones["uq_alerta_plataforma_abierta"]
    assert "lower(codigo)" in definiciones["uq_sucursal_codigo"]
    assert "WHERE (eliminado_en IS NULL)" in definiciones["uq_sucursal_codigo"]


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-010.CA1", "RF-BD-010.CA2")
# Atada a la cabeza: la lista exacta crece con cada disparador que se agrega (24-11-2026, `b7d9f1a3c5e8` y `a1c4e7b0d3f6`).
@pytest.mark.cabeza_propia
def test_disparadores_de_las_tablas(conexion_migrada) -> None:
    filas = conexion_migrada.execute(
        "SELECT c.relname, t.tgname, t.tgdeferrable, t.tginitdeferred FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid "
        "JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'abasto' AND NOT t.tgisinternal AND c.relname = ANY(%s)",
        (list(TABLAS),),
    ).fetchall()
    por_tabla: dict[str, set[str]] = {tabla: set() for tabla in TABLAS}
    for tabla, disparador, _, _ in filas:
        por_tabla[tabla].add(disparador)
    assert por_tabla == DISPARADORES
    assert ("membresia", "membresia_exigir_administrador", True, True) in filas


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-010.CA1")
# Atada a su versión (estados de su 07); la compatibilidad anterior no la corre (28-11-2026: 'cancelada' del cobro).
@pytest.mark.cabeza_propia
def test_enumeraciones_como_los_check(conexion_migrada) -> None:
    for par, enumeracion in ENUMERACIONES.items():
        tabla, columna = par.split(".")
        definiciones = conexion_migrada.execute(
            "SELECT pg_get_constraintdef(k.oid) FROM pg_constraint k JOIN pg_attribute a ON a.attrelid = k.conrelid "
            "AND a.attnum = ANY (k.conkey) WHERE k.contype = 'c' AND k.conrelid = to_regclass(%s) AND a.attname = %s "
            "AND pg_get_constraintdef(k.oid) LIKE '%%ANY (ARRAY%%'",
            (f"abasto.{tabla}", columna),
        ).fetchall()
        assert len(definiciones) == 1, par
        assert set(re.findall(r"'([^']*)'", definiciones[0][0])) == {v.value for v in enumeracion}, par


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA1")
def test_transiciones_validadas_en_las_tablas_nuevas(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    with pytest.raises(psycopg.errors.RaiseException) as revivir, _admin_a(base_desechable, s) as con:
        con.execute("UPDATE abasto.invitacion SET estado = 'revocada', revocada_en = now() WHERE id = %s", (s.invitacion_a,))
        con.execute("UPDATE abasto.invitacion SET estado = 'pendiente' WHERE id = %s", (s.invitacion_a,))
    assert str(revivir.value.diag.message_primary).startswith("TRANSICION_NO_PERMITIDA")
    with pytest.raises(psycopg.errors.RaiseException) as nacer, _admin_a(base_desechable, s) as con:
        con.execute(_INSERTAR_INVITACION, (correo_sintetico(150), "comprador", [], "aceptada", "t" * 64))
    assert str(nacer.value.diag.message_primary).startswith("TRANSICION_NO_PERMITIDA")


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA2")
def test_cambio_de_administrador_en_una_transaccion(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    with _admin_a(base_desechable, s) as con:
        con.execute("DELETE FROM abasto.membresia_sucursal WHERE membresia_id = %s", (s.membresia_encargado_a2,))
        con.execute("UPDATE abasto.membresia SET rol = 'administrador' WHERE id = %s", (s.membresia_encargado_a2,))
        con.execute("UPDATE abasto.membresia SET estado = 'desactivada' WHERE id = %s", (s.membresia_admin_a,))
    with psycopg.connect(base_desechable.migraciones) as con:
        assert con.execute(
            "SELECT count(*) FROM abasto.membresia WHERE empresa_id = %s AND rol = 'administrador' AND estado = 'activa'",
            (s.empresa_a,),
        ).fetchone() == (1,)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA2")
def test_empresa_por_eliminar_puede_quedar_sin_administrador(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    with psycopg.connect(base_desechable.migraciones) as con:
        con.execute(
            "UPDATE abasto.empresa SET estado = 'por_eliminar', estado_antes_de_eliminar = 'activa', "
            "eliminacion_programada_en = now() + interval '30 days' WHERE id = %s",
            (s.empresa_a,),
        )
    with _admin_a(base_desechable, s) as con:
        con.execute(
            "UPDATE abasto.membresia SET estado = 'desactivada', desactivada_en = now() WHERE id = %s", (s.membresia_admin_a,)
        )
    with psycopg.connect(base_desechable.migraciones) as con:
        assert con.execute(
            "SELECT count(*) FROM abasto.membresia WHERE empresa_id = %s AND rol = 'administrador' AND estado = 'activa'",
            (s.empresa_a,),
        ).fetchone() == (0,)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA2")
def test_exigir_administrador_falla_cerrado_si_el_contexto_no_ve_la_empresa(base_desechable, semilla_ab) -> None:
    """Si al confirmar el contexto vigente no ve la fila de la empresa (NOT FOUND), la validación aborta; no se omite."""
    s = semilla_ab
    with pytest.raises(psycopg.errors.RaiseException) as error:
        with _admin_a(base_desechable, s) as con:
            con.execute(
                "UPDATE abasto.membresia SET estado = 'desactivada', desactivada_en = now() WHERE id = %s",
                (s.membresia_admin_a,),
            )
            # Cambio de contexto a la empresa B antes de confirmar: el disparador diferido ya no ve la empresa A.
            con.execute(
                "SELECT app.fijar_contexto(%s, %s, 'administrador', 'todas', NULL, false, 'usuario', 'prueba')",
                (s.empresa_b, s.admin_b),
            )
    assert error.value.diag.message_primary == "ULTIMO_ADMINISTRADOR"
    with psycopg.connect(base_desechable.migraciones) as con:
        assert con.execute("SELECT estado FROM abasto.membresia WHERE id = %s", (s.membresia_admin_a,)).fetchone() == ("activa",)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA3")
def test_cambio_de_plan_cierra_el_vigente(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    with _admin_a(base_desechable, s) as con:
        con.execute("UPDATE abasto.plan_asignado SET hasta = now() WHERE hasta IS NULL")
        con.execute(
            "INSERT INTO abasto.plan_asignado (plan_id, desde, limites_propios) VALUES (%s, now(), '{\"limite_sucursales\": 3}')",
            (s.plan_gratis,),
        )
    with psycopg.connect(base_desechable.migraciones) as con:
        filas = con.execute(
            "SELECT hasta IS NULL, limites_propios FROM abasto.plan_asignado WHERE empresa_id = %s ORDER BY hasta IS NULL",
            (s.empresa_a,),
        ).fetchall()
    assert filas == [(False, {}), (True, {"limite_sucursales": 3})]


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA4")
def test_segunda_solicitud_abierta_rechazada(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    nueva = (
        "INSERT INTO abasto.solicitud_plan_pago (estado, origen, contacto_nombre, contacto_correo) "
        "VALUES ('solicitada', 'desde_abasto', 'Usuario 0001', %s)"
    )
    with pytest.raises(psycopg.errors.UniqueViolation) as error, _admin_a(base_desechable, s) as con:
        con.execute(nueva, (correo_sintetico(1),))
    assert error.value.diag.constraint_name == "uq_solicitud_plan_pago_abierta"
    with _admin_a(base_desechable, s) as con:
        con.execute(
            "UPDATE abasto.solicitud_plan_pago SET estado = 'descartada', motivo_descarte = 'prefiere_gratis', "
            "descartada_en = now() WHERE id = %s",
            (s.solicitud_a,),
        )
        con.execute(nueva, (correo_sintetico(1),))
    with psycopg.connect(base_desechable.migraciones) as con:
        assert con.execute(
            "SELECT count(*) FROM abasto.solicitud_plan_pago WHERE empresa_id = %s", (s.empresa_a,)
        ).fetchone() == (2,)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA4")
def test_segundo_acceso_abierto_rechazado(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    with pytest.raises(psycopg.errors.UniqueViolation) as error, _plataforma(base_desechable, s) as con:
        con.execute(
            "INSERT INTO abasto.acceso_soporte (empresa_id, estado, alcance, motivo, duracion_horas, solicitado_por) "
            "VALUES (%s, 'solicitado', 'lectura', 'Revisar la carga de ventas', 4, %s)",
            (s.empresa_b, s.super_admin),
        )
    assert error.value.diag.constraint_name == "uq_acceso_soporte_abierto"


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA5")
def test_segunda_bodega_central_rechazada(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    with _admin_a(base_desechable, s) as con:
        con.execute(_INSERTAR_SUCURSAL, ("BC1", "Bodega central 1", "bodega_central"))
    with pytest.raises(psycopg.errors.UniqueViolation) as error, _admin_a(base_desechable, s) as con:
        con.execute(_INSERTAR_SUCURSAL, ("BC2", "Bodega central 2", "bodega_central"))
    assert error.value.diag.constraint_name == "uq_sucursal_bodega_central"
    with _admin_a(base_desechable, s) as con:
        con.execute("UPDATE abasto.sucursal SET eliminado_en = now() WHERE codigo = 'BC1'")
        con.execute(_INSERTAR_SUCURSAL, ("BC2", "Bodega central 2", "bodega_central"))


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA1")
def test_codigo_y_nombre_repetidos_sin_mayusculas(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    with pytest.raises(psycopg.errors.UniqueViolation) as codigo, _admin_a(base_desechable, s) as con:
        con.execute(_INSERTAR_SUCURSAL, ("a1", "Otra sucursal", "sucursal"))
    assert codigo.value.diag.constraint_name == "uq_sucursal_codigo"
    with pytest.raises(psycopg.errors.UniqueViolation) as nombre, _admin_a(base_desechable, s) as con:
        con.execute(_INSERTAR_SUCURSAL, ("Z9", "CASA MATRIZ", "sucursal"))
    assert nombre.value.diag.constraint_name == "uq_sucursal_nombre"


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA6")
def test_invitacion_pendiente_duplicada(base_desechable, semilla_ab) -> None:
    with pytest.raises(psycopg.errors.UniqueViolation) as error, _admin_a(base_desechable, semilla_ab) as con:
        con.execute(_INSERTAR_INVITACION, (correo_sintetico(101), "comprador", [], "pendiente", "c" * 64))
    assert error.value.diag.constraint_name == "uq_invitacion_correo_pendiente"


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA6")
def test_invitacion_de_encargado_sin_sucursal(base_desechable, semilla_ab) -> None:
    with pytest.raises(psycopg.errors.CheckViolation) as error, _admin_a(base_desechable, semilla_ab) as con:
        con.execute(_INSERTAR_INVITACION, (correo_sintetico(151), "encargado_sucursal", [], "pendiente", "d" * 64))
    assert error.value.diag.constraint_name == "ck_invitacion_encargado_con_sucursal"


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA6")
def test_invitacion_con_sucursal_ajena(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    with pytest.raises(psycopg.errors.ForeignKeyViolation) as error, _admin_a(base_desechable, s) as con:
        con.execute(_INSERTAR_INVITACION, (correo_sintetico(152), "encargado_sucursal", [s.sucursal_b1], "pendiente", "e" * 64))
    assert error.value.diag.constraint_name == "fk_invitacion_sucursal_ids_sucursal"


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA7")
def test_limites_propios_validos(base_desechable, semilla_ab) -> None:
    with psycopg.connect(base_desechable.migraciones) as con:
        con.execute(
            "UPDATE abasto.plan_asignado SET limites_propios = %s::jsonb WHERE empresa_id = %s",
            ('{"limite_sucursales": 3, "ia_tope_mensual_usd": 5.5}', semilla_ab.empresa_a),
        )


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA8")
@pytest.mark.parametrize(
    "cambio",
    [
        "estado = 'por_eliminar', estado_antes_de_eliminar = 'activa'",
        "estado = 'por_eliminar', eliminacion_programada_en = now() + interval '30 days'",
        "estado = 'suspendida'",
        "estado = 'suspendida', motivo_suspension = 'otro'",
    ],
    ids=["sin_programada", "sin_estado_anterior", "sin_motivo", "otro_sin_texto"],
)
def test_restricciones_de_empresa(base_desechable, semilla_ab, cambio: str) -> None:
    with pytest.raises(psycopg.errors.CheckViolation), psycopg.connect(base_desechable.migraciones) as con:
        con.execute(f"UPDATE abasto.empresa SET {cambio} WHERE id = %s", (semilla_ab.empresa_a,))  # noqa: S608 -- texto fijo


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA1")
def test_membresia_sucursal_solo_de_encargado(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    with pytest.raises(psycopg.errors.CheckViolation) as error, _admin_a(base_desechable, s) as con:
        con.execute(
            "INSERT INTO abasto.membresia_sucursal (membresia_id, sucursal_id) VALUES (%s, %s)",
            (s.membresia_admin_a, s.sucursal_a1),
        )
    assert error.value.diag.constraint_name == "ck_membresia_sucursal_rol_encargado"


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA1")
def test_correo_nuevo_no_repite_un_usuario(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    with pytest.raises(psycopg.errors.UniqueViolation) as error, _plataforma(base_desechable, s) as con:
        con.execute(
            "INSERT INTO abasto.cambio_correo (usuario_id, correo_nuevo, motivo, estado, token_nuevo_hash, token_objecion_hash) "
            "VALUES (%s, %s, 'Verificado por videollamada', 'pendiente', repeat('a', 64), repeat('b', 64))",
            (s.encargado_a1, correo_sintetico(4)),
        )
    assert error.value.diag.constraint_name == "uq_cambio_correo_correo_nuevo_libre"


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-008.CA1")
def test_fks_compuestas_con_empresa(conexion_migrada) -> None:
    from catalogo_bd import fks_sin_empresa

    assert fks_sin_empresa(conexion_migrada) == []
    filas = conexion_migrada.execute(
        "SELECT k.conname, (SELECT array_agg(a.attname ORDER BY x.ord) FROM unnest(k.conkey) WITH ORDINALITY x(num, ord) "
        "JOIN pg_attribute a ON a.attrelid = k.conrelid AND a.attnum = x.num) FROM pg_constraint k "
        "WHERE k.contype = 'f' AND k.conrelid = ANY (%s::regclass[]) AND k.confrelid = ANY (%s::regclass[])",
        ([f"abasto.{t}" for t in TABLAS_T],) * 2,
    ).fetchall()
    assert {nombre for nombre, _ in filas} == FKS_COMPUESTAS
    assert all(len(columnas) == 2 and columnas[0] == "empresa_id" for _, columnas in filas)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-008.CA2")
@pytest.mark.parametrize("caso", ["membresia_sucursal", "plan_asignado"])
def test_referencia_a_otra_empresa_da_23503(base_desechable, semilla_ab, caso: str) -> None:
    s = semilla_ab
    with pytest.raises(psycopg.errors.ForeignKeyViolation) as error, _admin_a(base_desechable, s) as con:
        if caso == "membresia_sucursal":
            con.execute(
                "INSERT INTO abasto.membresia_sucursal (membresia_id, sucursal_id) VALUES (%s, %s)",
                (s.membresia_encargado_a1, s.sucursal_b1),
            )
        else:
            con.execute(
                "INSERT INTO abasto.plan_asignado (plan_id, desde, hasta, solicitud_plan_pago_id) "
                "VALUES (%s, now() - interval '2 days', now() - interval '1 day', %s)",
                (s.plan_gratis, s.solicitud_b),
            )
    assert error.value.sqlstate == "23503"


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-008.CA2")
def test_error_de_referencia_no_revela_la_otra_empresa(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    with pytest.raises(psycopg.errors.ForeignKeyViolation) as error, _admin_a(base_desechable, s) as con:
        con.execute(
            "INSERT INTO abasto.membresia_sucursal (membresia_id, sucursal_id) VALUES (%s, %s)",
            (s.membresia_encargado_a1, s.sucursal_b1),
        )
    traducido = traducir_error_bd(error.value)
    assert traducido.codigo == CodigoError.REFERENCIA_INVALIDA
    assert ESTADO_HTTP[traducido.codigo] == 422
    visible = f"{traducido.mensaje} {traducido.detalle}"
    assert str(s.sucursal_b1) not in visible
    assert str(s.empresa_b) not in visible


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-008.CA3")
def test_fk_compuesta_anulable_es_match_simple(conexion_migrada) -> None:
    filas = conexion_migrada.execute(
        "SELECT conname, confmatchtype FROM pg_constraint WHERE conname = ANY(%s)",
        (
            [
                "fk_membresia_empresa_id_invitacion_id_invitacion",
                "fk_invitacion_empresa_id_membresia_id_membresia",
                FK_PLAN_ASIGNADO_SOLICITUD,
            ],
        ),
    ).fetchall()
    assert sorted(filas) == [
        ("fk_invitacion_empresa_id_membresia_id_membresia", "s"),
        ("fk_membresia_empresa_id_invitacion_id_invitacion", "s"),
        (FK_PLAN_ASIGNADO_SOLICITUD, "s"),
    ]


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-008.CA3")
def test_la_semilla_tiene_membresias_sin_invitacion(base_desechable, semilla_ab) -> None:
    with psycopg.connect(base_desechable.migraciones) as con:
        assert con.execute("SELECT count(*) FROM abasto.membresia WHERE invitacion_id IS NULL").fetchone() == (5,)


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-008.CA4")
def test_fks_a_usuario_y_plan_son_simples(conexion_migrada) -> None:
    filas = conexion_migrada.execute(
        "SELECT k.conname, cardinality(k.conkey), "
        "(SELECT array_agg(a.attname) FROM pg_attribute a WHERE a.attrelid = k.conrelid AND a.attnum = ANY (k.conkey)) "
        "FROM pg_constraint k WHERE k.contype = 'f' AND k.conrelid = ANY (%s::regclass[]) "
        "AND k.confrelid IN ('abasto.usuario'::regclass, 'abasto.plan'::regclass)",
        ([f"abasto.{t}" for t in TABLAS],),
    ).fetchall()
    assert filas
    assert all(largo == 1 and columnas != ["empresa_id"] for _, largo, columnas in filas)
