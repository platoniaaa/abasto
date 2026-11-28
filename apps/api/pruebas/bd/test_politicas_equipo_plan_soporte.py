"""Políticas de las tablas de equipo, plan y soporte: patrón E y Sp, plataforma, soporte y especiales (Tarea 3 de B1).

Cumple 07 RF-BD-005.CA1 a CA8, RF-BD-006.CA1 a CA5, CA7 y CA8 (en las tablas de esta tarea) y 06 RF-SEG-001.CA1 a CA7. El texto de
las políticas se compara con el de 07 (`patron_rls_07` y `politicas_especiales_07`) creando una tabla de referencia con la
sentencia de 07 y mirando cómo la normaliza Postgres (`politica_de`).
"""

import re
from collections.abc import Callable
from typing import Any
from uuid import UUID

import psycopg
import psycopg.errors
import pytest
from catalogo_bd import (
    empresa_id_mal_definida,
    politica_de,
    tablas_sin_empresa_no_listadas,
    tablas_sin_rls_forzada,
    vistas_indebidas,
)
from utiles_contexto import SemillaAB, con_tabla, en_contexto_url
from utiles_especificacion import patron_rls_07, politicas_especiales_07

from infra.rutas import RAIZ_REPO, RUTA_07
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
FILAS_DE_A = {
    "sucursal": 2,
    "membresia": 3,
    "membresia_sucursal": 2,
    "invitacion": 1,
    "plan_asignado": 1,
    "solicitud_plan_pago": 1,
    "acceso_soporte": 1,
}
INSERCION_MINIMA = {
    "sucursal": "INSERT INTO abasto.sucursal (codigo, nombre) VALUES ('X1', 'Sucursal X')",
    "membresia": "INSERT INTO abasto.membresia (usuario_id, rol) VALUES (%(super_admin)s, 'comprador')",
    "membresia_sucursal": (
        "INSERT INTO abasto.membresia_sucursal (membresia_id, sucursal_id) VALUES (%(membresia_encargado_a1)s, %(sucursal_a1)s)"
    ),
    "invitacion": (
        "INSERT INTO abasto.invitacion (correo, rol, vence_en, token_hash) "
        "VALUES ('usuario0200@abasto.test', 'comprador', now() + interval '7 days', md5('x'))"
    ),
    "plan_asignado": "INSERT INTO abasto.plan_asignado (plan_id, desde) VALUES (%(plan_gratis)s, now())",
    "solicitud_plan_pago": (
        "INSERT INTO abasto.solicitud_plan_pago (estado, origen, contacto_nombre, contacto_correo) "
        "VALUES ('solicitada', 'desde_abasto', 'Usuario 0201', 'usuario0201@abasto.test')"
    ),
    "acceso_soporte": (
        "INSERT INTO abasto.acceso_soporte (estado, alcance, motivo, duracion_horas) "
        "VALUES ('solicitado', 'lectura', 'Revisar la carga de ventas', 4)"
    ),
}
LISTA_PLATAFORMA = RAIZ_REPO / "infra" / "sql" / "tablas_plataforma.txt"
_PLAN_GRATIS = (
    "INSERT INTO abasto.plan (codigo, nombre, limite_sucursales, limite_usuarios, limite_productos, ia_tope_mensual_usd, "
    "red_multisucursal, abastin_permanente, conectores, canales_mensajeria, cobro_en_linea, onboarding_conversacional, "
    "vigente_desde) VALUES ('gratis', 'Gratis', 1, 2, 5000, 2.00, false, false, false, false, false, true, "
    "now() + interval '1 day')"
)
_CONFIGURACION = (
    "INSERT INTO abasto.configuracion_plataforma (clave, valor, vigente_desde, motivo) "
    "VALUES ('api_pagina_defecto', '50', now() + interval '1 day', 'Prueba')"
)
_FERIADO = "INSERT INTO abasto.feriado (fecha, nombre, tipo) VALUES ('2027-12-30', 'Feriado de prueba', 'nacional')"


def _admin_a(base, s: SemillaAB):
    return en_contexto_url(base.api, empresa_id=s.empresa_a, usuario_id=s.admin_a, rol="administrador")


def _plataforma(base, s: SemillaAB):
    return en_contexto_url(
        base.api, empresa_id=None, usuario_id=s.super_admin, rol="plataforma", es_plataforma=True, actor_tipo="super_admin"
    )


def _soporte_a(base, s: SemillaAB, rol: str = "soporte_lectura"):
    return en_contexto_url(
        base.api,
        empresa_id=s.empresa_a,
        usuario_id=s.super_admin,
        rol=rol,
        acceso_soporte_id=s.acceso_a,
        actor_tipo="super_admin",
    )


def _encargado_a1(base, s: SemillaAB, sucursales: list[UUID] | None = None):
    return en_contexto_url(
        base.api,
        empresa_id=s.empresa_a,
        usuario_id=s.encargado_a1,
        rol="encargado_sucursal",
        sucursal_ids=[s.sucursal_a1] if sucursales is None else sucursales,
    )


def _valores(s: SemillaAB) -> dict[str, Any]:
    return {nombre: getattr(s, nombre) for nombre in s.__dataclass_fields__}


def _cuenta(con: psycopg.Connection[Any], tabla: str) -> int:
    fila = con.execute(f"SELECT count(*) FROM abasto.{tabla}").fetchone()
    assert fila is not None
    return int(fila[0])


# ---------------------------------------------------------------- texto de las políticas


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-005.CA1", "RF-SEG-001.CA3", "RF-SEG-001.CA4")
# Atada a su versión (patrón RLS de su 07); la compatibilidad anterior no la corre (28-11-2026: c8e1a3f5b7d9).
@pytest.mark.cabeza_propia
@pytest.mark.parametrize("tabla", TABLAS_T)
def test_politicas_del_patron_como_en_07(conexion_desechable, tabla: str) -> None:
    patron, referencia = patron_rls_07(RUTA_07), f"ref_{tabla}"
    sufijos = ["empresa", "soporte", "soporte_borra"] + (["sucursal"] if tabla == "membresia_sucursal" else [])
    conexion_desechable.execute(f"CREATE TABLE abasto.{referencia} (LIKE abasto.{tabla})")
    for sufijo in sufijos:
        conexion_desechable.execute(con_tabla(patron[sufijo], "t", referencia))
        assert politica_de(conexion_desechable, tabla, f"{tabla}_{sufijo}") == politica_de(
            conexion_desechable, referencia, f"t_{sufijo}"
        )
    especiales = {n for n, (t, _) in politicas_especiales_07(RUTA_07).items() if t == tabla}
    nombres = {
        n
        for (n,) in conexion_desechable.execute(
            "SELECT policyname FROM pg_policies WHERE schemaname = 'abasto' AND tablename = %s", (tabla,)
        ).fetchall()
    }
    assert nombres == {f"{tabla}_{s}" for s in sufijos} | especiales


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-006.CA1", "RF-BD-006.CA3", "RF-BD-006.CA4", "RF-BD-006.CA5", "RF-BD-006.CA8")
@pytest.mark.parametrize("nombre", sorted(politicas_especiales_07(RUTA_07)))
def test_politicas_especiales_como_en_07(conexion_desechable, nombre: str) -> None:
    tabla, sentencia = politicas_especiales_07(RUTA_07)[nombre]
    referencia = f"ref_{tabla}"
    conexion_desechable.execute(f"CREATE TABLE abasto.{referencia} (LIKE abasto.{tabla})")
    conexion_desechable.execute(con_tabla(sentencia, tabla, referencia))
    assert politica_de(conexion_desechable, tabla, nombre) == politica_de(conexion_desechable, referencia, nombre)


# ---------------------------------------------------------------- estructura


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-SEG-001.CA1", "RF-BD-005.CA1")
def test_rls_forzada_en_las_tablas_nuevas(conexion_migrada) -> None:
    filas = conexion_migrada.execute(
        "SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class WHERE relnamespace = 'abasto'::regnamespace "
        "AND relname = ANY(%s)",
        ([*TABLAS, "empresa"],),
    ).fetchall()
    estado = {nombre: (activada, forzada) for nombre, activada, forzada in filas}
    assert estado == dict.fromkeys([*TABLAS, "empresa"], (True, True))
    assert tablas_sin_rls_forzada(conexion_migrada) == []


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-SEG-001.CA2")
def test_empresa_id_bien_definida(conexion_migrada) -> None:
    assert empresa_id_mal_definida(conexion_migrada) == []
    filas = conexion_migrada.execute(
        "SELECT c.relname, a.attnotnull, pg_get_expr(d.adbin, d.adrelid) FROM pg_attribute a "
        "JOIN pg_class c ON c.oid = a.attrelid JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum "
        "WHERE c.relnamespace = 'abasto'::regnamespace AND c.relname = ANY(%s) AND a.attname = 'empresa_id'",
        ([*TABLAS_T, "alerta_plataforma"],),
    ).fetchall()
    assert {tabla: (no_nula, valor) for tabla, no_nula, valor in filas} == {
        **dict.fromkeys(TABLAS_T, (True, "app.empresa_actual()")),
        "alerta_plataforma": (False, "app.empresa_actual()"),
    }


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-SEG-001.CA6")
def test_sin_politicas_que_no_dependen_del_contexto(conexion_migrada) -> None:
    filas = conexion_migrada.execute(
        "SELECT tablename, policyname, qual, with_check FROM pg_policies WHERE schemaname = 'abasto' AND tablename = ANY(%s)",
        (list(TABLAS),),
    ).fetchall()
    assert filas
    for tabla, politica, qual, con_chequeo in filas:
        for expresion in (qual, con_chequeo):
            if expresion is not None:
                assert expresion.strip() != "true", f"{tabla}.{politica} no depende del contexto"
                assert "app." in expresion, f"{tabla}.{politica} no nombra una función app.*"


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-005.CA7", "RF-SEG-001.CA7")
def test_indice_empresa_primero_y_funciones_en_select(conexion_migrada) -> None:
    for tabla in (*TABLAS_T, "alerta_plataforma"):
        primeras = conexion_migrada.execute(
            "SELECT a.attname FROM pg_index i JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = i.indkey[0] "
            "WHERE i.indrelid = to_regclass(%s)",
            (f"abasto.{tabla}",),
        ).fetchall()
        assert ("empresa_id",) in primeras, f"{tabla} no tiene un índice con empresa_id primero"
    for tabla in TABLAS_T:
        for sufijo in ("empresa", "soporte", "soporte_borra"):
            qual, con_chequeo = politica_de(conexion_migrada, tabla, f"{tabla}_{sufijo}")[3:]
            for expresion in (qual, con_chequeo):
                for funcion in ("empresa_actual", "soporte_vigente", "puede_escribir"):
                    llamadas = len(re.findall(rf"app\.{funcion}\(\)", expresion or ""))
                    envueltas = len(re.findall(rf"\( SELECT app\.{funcion}\(\)", expresion or ""))
                    assert llamadas == envueltas, f"{tabla}_{sufijo} llama a app.{funcion}() sin ( SELECT"


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-005.CA8")
def test_vistas_con_security_invoker(conexion_migrada) -> None:
    assert vistas_indebidas(conexion_migrada) == []


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-006.CA8")
def test_tablas_sin_empresa_listadas(conexion_migrada) -> None:
    listadas = {
        linea.split("	")[0]: linea.split("	")[1] if "	" in linea else ""
        for linea in LISTA_PLATAFORMA.read_text(encoding="utf-8").splitlines()
        if linea.strip()
    }
    assert listadas["preferencia_aviso"].strip() and listadas["cambio_correo"].strip()
    assert tablas_sin_empresa_no_listadas(conexion_migrada, LISTA_PLATAFORMA) == []


# ---------------------------------------------------------------- comportamiento de la empresa


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-005.CA2")
@pytest.mark.parametrize("tabla", TABLAS_T)
def test_empresa_a_no_ve_filas_de_b(base_desechable, semilla_ab, tabla: str) -> None:
    s = semilla_ab
    with _admin_a(base_desechable, s) as con:
        assert con.execute(
            f"SELECT count(*) FILTER (WHERE empresa_id = %s), count(*) FROM abasto.{tabla}", (s.empresa_b,)
        ).fetchone() == (0, FILAS_DE_A[tabla])


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-005.CA3")
@pytest.mark.parametrize("caso", ["insertar_en_b", "mover_a_b"])
def test_insertar_o_mover_a_otra_empresa_da_42501(base_desechable, semilla_ab, caso: str) -> None:
    s = semilla_ab
    with pytest.raises(psycopg.errors.InsufficientPrivilege) as error, _admin_a(base_desechable, s) as con:
        if caso == "insertar_en_b":
            con.execute(
                "INSERT INTO abasto.sucursal (empresa_id, codigo, nombre) VALUES (%s, 'X1', 'Sucursal X')", (s.empresa_b,)
            )
        else:
            con.execute("UPDATE abasto.sucursal SET empresa_id = %s WHERE id = %s", (s.empresa_b, s.sucursal_a1))
    assert error.value.sqlstate == "42501"


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-005.CA4", "RF-SEG-001.CA4")
def test_encargado_ve_solo_su_sucursal(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    with _encargado_a1(base_desechable, s) as con:
        assert con.execute("SELECT sucursal_id FROM abasto.membresia_sucursal").fetchall() == [(s.sucursal_a1,)]
        assert _cuenta(con, "sucursal") == 2  # la API filtra `sucursal` (07 §3.3.5)
    with pytest.raises(psycopg.errors.InsufficientPrivilege) as error, _encargado_a1(base_desechable, s) as con:
        con.execute(
            "INSERT INTO abasto.membresia_sucursal (membresia_id, sucursal_id) VALUES (%s, %s)",
            (s.membresia_encargado_a1, s.sucursal_a2),
        )
    assert error.value.sqlstate == "42501"
    with _encargado_a1(base_desechable, s, sucursales=[]) as con:
        assert _cuenta(con, "membresia_sucursal") == 0


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-005.CA5")
def test_soporte_lectura_no_escribe(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    with _soporte_a(base_desechable, s) as con:
        assert _cuenta(con, "sucursal") == 2
    with pytest.raises(psycopg.errors.InsufficientPrivilege) as inserta, _soporte_a(base_desechable, s) as con:
        con.execute(INSERCION_MINIMA["sucursal"])
    assert inserta.value.sqlstate == "42501"
    with pytest.raises(psycopg.errors.InsufficientPrivilege) as cambia, _soporte_a(base_desechable, s) as con:
        con.execute("UPDATE abasto.sucursal SET nombre = 'Otra'")
    assert cambia.value.sqlstate == "42501"
    with _soporte_a(base_desechable, s) as con:
        assert con.execute("DELETE FROM abasto.membresia_sucursal").rowcount == 0


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-005.CA5")
def test_soporte_escritura_exige_alcance(base_desechable, semilla_ab) -> None:
    with _soporte_a(base_desechable, semilla_ab, rol="soporte_escritura") as con:
        assert _cuenta(con, "sucursal") == 0  # decisión 3b: el acceso es de alcance `lectura`


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-005.CA6")
@pytest.mark.parametrize(
    "sentencia",
    [
        "UPDATE abasto.acceso_soporte SET vence_en = now() - interval '1 minute' WHERE id = %s",
        "UPDATE abasto.acceso_soporte SET estado = 'revocado', terminado_en = now() WHERE id = %s",
    ],
    ids=["vencido", "revocado"],
)
def test_soporte_que_termina_a_mitad_de_la_transaccion(base_desechable, semilla_ab, sentencia: str) -> None:
    s = semilla_ab
    with _soporte_a(base_desechable, s) as con:
        assert _cuenta(con, "sucursal") == 2
        with psycopg.connect(base_desechable.migraciones) as otra:
            otra.execute(sentencia, (s.acceso_a,))
        assert _cuenta(con, "sucursal") == 0


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-006.CA7")
def test_plataforma_no_ve_tablas_comerciales(base_desechable, semilla_ab) -> None:
    with _plataforma(base_desechable, semilla_ab) as con:
        cuenta = {t: _cuenta(con, t) for t in TABLAS_T}
    assert cuenta == {
        "sucursal": 0,
        "membresia": 5,
        "membresia_sucursal": 0,
        "invitacion": 0,
        "plan_asignado": 2,
        "solicitud_plan_pago": 2,
        "acceso_soporte": 2,
    }


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-001.CA5")
@pytest.mark.parametrize("tabla", TABLAS_T)
def test_sin_contexto_cero_filas_e_insercion_fallida(base_desechable, semilla_ab, tabla: str) -> None:
    with psycopg.connect(base_desechable.api) as con:
        assert _cuenta(con, tabla) == 0
        with pytest.raises(psycopg.Error) as error:
            con.execute(INSERCION_MINIMA[tabla], _valores(semilla_ab))
    assert error.value.sqlstate in {"42501", "23502", "23514"}


# ---------------------------------------------------------------- tablas de referencia y de plataforma


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-006.CA1")
def test_referencia_escrita_solo_en_plataforma(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    with _plataforma(base_desechable, s) as con:
        con.execute(_PLAN_GRATIS)
        con.execute(_CONFIGURACION)
        con.execute(_FERIADO)
        assert con.execute("UPDATE abasto.feriado SET nombre = 'Otro nombre' WHERE fecha = '2027-12-30'").rowcount == 1
    with pytest.raises(psycopg.errors.InsufficientPrivilege) as de_empresa, _admin_a(base_desechable, s) as con:
        con.execute(_PLAN_GRATIS)
    assert de_empresa.value.sqlstate == "42501"
    with psycopg.connect(base_desechable.api) as con:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            con.execute("INSERT INTO abasto.transicion_permitida (entidad, desde, hacia) VALUES ('x', 'a', 'b')")
        con.rollback()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            con.execute("UPDATE abasto.plan SET nombre = 'x'")


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-006.CA2")
def test_empresa_visible_y_sin_delete(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    with _admin_a(base_desechable, s) as con:
        assert con.execute("SELECT id FROM abasto.empresa").fetchall() == [(s.empresa_a,)]
    with _plataforma(base_desechable, s) as con:
        assert _cuenta(con, "empresa") == 2
    with pytest.raises(psycopg.errors.InsufficientPrivilege), _admin_a(base_desechable, s) as con:
        con.execute("DELETE FROM abasto.empresa")


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-006.CA3")
def test_plataforma_lee_y_escribe_plan_y_solicitudes(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    with _plataforma(base_desechable, s) as con:
        con.execute(
            "UPDATE abasto.solicitud_plan_pago SET estado = 'llamada_agendada', agendada_en = now() WHERE id = %s",
            (s.solicitud_b,),
        )
        con.execute("UPDATE abasto.plan_asignado SET hasta = now() WHERE empresa_id = %s", (s.empresa_b,))
        con.execute(
            "INSERT INTO abasto.plan_asignado (empresa_id, plan_id, desde) VALUES (%s, %s, now())", (s.empresa_b, s.plan_gratis)
        )
    with psycopg.connect(base_desechable.migraciones) as con:
        assert con.execute(
            "SELECT count(*), count(*) FILTER (WHERE hasta IS NULL) FROM abasto.plan_asignado WHERE empresa_id = %s",
            (s.empresa_b,),
        ).fetchone() == (2, 1)


_INSERTA_ACCESO = (
    "INSERT INTO abasto.acceso_soporte (empresa_id, estado, alcance, motivo, duracion_horas, solicitado_por) "
    "VALUES (%s, %s, 'lectura', 'Revisar la carga de ventas', 4, %s)"
)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-006.CA3")
def test_plataforma_solicita_y_revoca_acceso(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    with _plataforma(base_desechable, s) as con:
        con.execute(
            "UPDATE abasto.acceso_soporte SET estado = 'revocado', terminado_en = now(), terminado_por = %s WHERE id = %s",
            (s.super_admin, s.acceso_a),
        )
        con.execute(_INSERTA_ACCESO, (s.empresa_a, "solicitado", s.super_admin))
    with pytest.raises(psycopg.errors.InsufficientPrivilege), _plataforma(base_desechable, s) as con:
        con.execute(_INSERTA_ACCESO, (s.empresa_a, "solicitado", s.admin_a))
    with pytest.raises(psycopg.errors.InsufficientPrivilege), _plataforma(base_desechable, s) as con:
        con.execute(_INSERTA_ACCESO, (s.empresa_a, "autorizado", s.super_admin))
    with pytest.raises(psycopg.errors.InsufficientPrivilege), _plataforma(base_desechable, s) as con:
        con.execute("UPDATE abasto.acceso_soporte SET estado = 'rechazado', terminado_en = now() WHERE id = %s", (s.acceso_b,))


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-006.CA3")
@pytest.mark.parametrize("caso", ["encargado", "sistema", "administrador_ajeno"])
def test_autorizar_soporte_solo_administrador(base_desechable, semilla_ab, caso: str) -> None:
    s = semilla_ab
    with psycopg.connect(base_desechable.migraciones) as con:
        con.execute("UPDATE abasto.acceso_soporte SET estado = 'revocado', terminado_en = now() WHERE id = %s", (s.acceso_a,))
        solicitado = con.execute(
            "INSERT INTO abasto.acceso_soporte (empresa_id, estado, alcance, motivo, duracion_horas, solicitado_por) "
            "VALUES (%s, 'solicitado', 'lectura', 'Revisar la carga de ventas', 4, %s) RETURNING id",
            (s.empresa_a, s.super_admin),
        ).fetchone()
    assert solicitado is not None
    acceso = solicitado[0]
    autoriza = (
        "UPDATE abasto.acceso_soporte SET estado = 'autorizado', autorizado_por = %s, autorizado_en = now(), "
        "vence_en = now() + interval '1 hour' WHERE id = %s"
    )
    contextos: dict[str, tuple[Callable[[], Any], UUID]] = {
        "encargado": (lambda: _encargado_a1(base_desechable, s), s.encargado_a1),
        "sistema": (
            lambda: en_contexto_url(
                base_desechable.api, empresa_id=s.empresa_a, usuario_id=None, rol="sistema", actor_tipo="sistema"
            ),
            s.admin_a,
        ),
        "administrador_ajeno": (lambda: _admin_a(base_desechable, s), s.encargado_a1),
    }
    abrir, autorizado_por = contextos[caso]
    with pytest.raises(psycopg.errors.InsufficientPrivilege) as error, abrir() as con:
        con.execute(autoriza, (autorizado_por, acceso))
    assert error.value.diag.message_primary == "AUTORIZACION_SOPORTE_NO_PERMITIDA"
    with psycopg.connect(base_desechable.migraciones) as con:
        assert con.execute("SELECT estado FROM abasto.acceso_soporte WHERE id = %s", (acceso,)).fetchone() == ("solicitado",)
    if caso == "encargado":
        with _admin_a(base_desechable, s) as con:
            con.execute(autoriza, (s.admin_a, acceso))
        with psycopg.connect(base_desechable.migraciones) as con:
            assert con.execute("SELECT estado FROM abasto.acceso_soporte WHERE id = %s", (acceso,)).fetchone() == ("autorizado",)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-006.CA4")
def test_alerta_plataforma_por_contexto(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    with en_contexto_url(
        base_desechable.trabajador, empresa_id=s.empresa_a, usuario_id=None, rol="sistema", actor_tipo="sistema"
    ) as con:
        con.execute("INSERT INTO abasto.alerta_plataforma (tipo, detalle) VALUES ('sin_carga', '{\"dias_habiles\": 5}')")
        con.execute("UPDATE abasto.alerta_plataforma SET ocurrencias = ocurrencias + 1 WHERE tipo = 'sin_carga'")
    with psycopg.connect(base_desechable.migraciones) as con:
        assert con.execute("SELECT empresa_id, ocurrencias FROM abasto.alerta_plataforma").fetchall() == [(s.empresa_a, 2)]
    with en_contexto_url(
        base_desechable.trabajador, empresa_id=s.empresa_b, usuario_id=None, rol="sistema", actor_tipo="sistema"
    ) as con:
        assert _cuenta(con, "alerta_plataforma") == 0
    with _admin_a(base_desechable, s) as con:
        con.execute("INSERT INTO abasto.alerta_plataforma (tipo, detalle) VALUES ('limite_alcanzado', '{\"limite\": 1}')")
    with _admin_a(base_desechable, s) as con:
        assert _cuenta(con, "alerta_plataforma") == 0
    with _plataforma(base_desechable, s) as con:
        assert _cuenta(con, "alerta_plataforma") == 2
        assert (
            con.execute(
                "UPDATE abasto.alerta_plataforma SET estado = 'atendida', atendida_por = %s, atendida_en = now() "
                "WHERE tipo = 'sin_carga'",
                (s.super_admin,),
            ).rowcount
            == 1
        )


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-006.CA5")
def test_usuario_visible_por_membresia(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    with _admin_a(base_desechable, s) as con:
        assert [c for (c,) in con.execute("SELECT correo FROM abasto.usuario ORDER BY correo").fetchall()] == [
            correo_sintetico(1),
            correo_sintetico(2),
            correo_sintetico(3),
        ]
        assert con.execute("UPDATE abasto.usuario SET ultimo_acceso_en = now() WHERE id = %s", (s.admin_a,)).rowcount == 1
        assert con.execute("UPDATE abasto.usuario SET ultimo_acceso_en = now() WHERE id = %s", (s.encargado_a1,)).rowcount == 0
    with pytest.raises(psycopg.errors.InsufficientPrivilege), _admin_a(base_desechable, s) as con:
        con.execute("UPDATE abasto.usuario SET nombre = 'x' WHERE id = %s", (s.admin_a,))
    with en_contexto_url(base_desechable.api, empresa_id=None, usuario_id=s.admin_b, rol="usuario") as con:
        assert [c for (c,) in con.execute("SELECT correo FROM abasto.usuario").fetchall()] == [correo_sintetico(4)]
    with _plataforma(base_desechable, s) as con:
        assert _cuenta(con, "usuario") == 6


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-006.CA8")
def test_preferencias_solo_propias(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    insertar = "INSERT INTO abasto.preferencia_aviso (usuario_id, evento, por_correo) VALUES (%s, 'invitacion.aceptada', false)"
    with _admin_a(base_desechable, s) as con:
        con.execute(insertar, (s.admin_a,))
    with pytest.raises(psycopg.errors.InsufficientPrivilege) as error, _admin_a(base_desechable, s) as con:
        con.execute(insertar, (s.encargado_a1,))
    assert error.value.sqlstate == "42501"
    with _encargado_a1(base_desechable, s) as con:
        assert _cuenta(con, "preferencia_aviso") == 0


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA1")
def test_cambio_correo_visible_para_administradores(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    with _plataforma(base_desechable, s) as con:
        con.execute(
            "INSERT INTO abasto.cambio_correo (usuario_id, correo_nuevo, motivo, estado, token_nuevo_hash, token_objecion_hash) "
            "VALUES (%s, %s, 'Verificado por videollamada', 'pendiente', repeat('a', 64), repeat('b', 64))",
            (s.encargado_a1, correo_sintetico(301)),
        )
    cuentas = []
    for abrir in (
        lambda: _admin_a(base_desechable, s),
        lambda: en_contexto_url(base_desechable.api, empresa_id=s.empresa_b, usuario_id=s.admin_b, rol="administrador"),
        lambda: _encargado_a1(base_desechable, s),
    ):
        with abrir() as con:
            cuentas.append(_cuenta(con, "cambio_correo"))
    assert cuentas == [1, 0, 0]
