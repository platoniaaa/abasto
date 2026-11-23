"""Tablas raíz `empresa` y `usuario`: RLS, privilegios y CHECK (07 RF-BD-006, RF-BD-010; 06 RF-SEG-001)."""

from uuid import uuid4

import psycopg
import psycopg.errors
import pytest
from utiles_contexto import (
    EMPRESA_A,
    EMPRESA_B,
    EMPRESA_NUEVA,
    PLATAFORMA,
    SIN_EMPRESA,
    SOPORTE_LECTURA,
    SUPER_ADMIN,
    USUARIO_A,
    USUARIO_B,
    en_contexto,
    ids,
)

from infra.seeds.sinteticos import correo_sintetico

NUEVA = "INSERT INTO abasto.empresa (id, nombre_fantasia) VALUES (%s, 'Comercial Prueba Tres SpA')"
CAMBIAR_NOMBRE = "UPDATE abasto.empresa SET nombre_fantasia = 'Cambiada SpA' WHERE id = %s"


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-006.CA2", "RF-SEG-001.CA1")
def test_empresa_visible_solo_en_su_contexto_o_en_plataforma(conexion_api) -> None:
    assert conexion_api.execute(
        "SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE oid = 'abasto.empresa'::regclass"
    ).fetchone() == (True, True)
    with en_contexto(conexion_api) as c:
        assert ids(c) == [EMPRESA_A]
    with en_contexto(conexion_api, empresa_id=EMPRESA_B, usuario_id=USUARIO_B) as c:
        assert ids(c) == [EMPRESA_B]
    with en_contexto(conexion_api, **PLATAFORMA) as c:
        assert ids(c) == sorted([EMPRESA_A, EMPRESA_B])
    with en_contexto(conexion_api, **SIN_EMPRESA) as c:
        assert ids(c) == []


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-006.CA2")
def test_ningun_rol_en_ejecucion_borra_empresas(conexion_api) -> None:
    assert conexion_api.execute(
        "SELECT has_table_privilege(r, 'abasto.empresa', 'DELETE') "
        "FROM unnest(ARRAY['abasto_api', 'abasto_worker', 'abasto_auth']) AS r"
    ).fetchall() == [(False,), (False,), (False,)]
    with pytest.raises(psycopg.errors.InsufficientPrivilege), en_contexto(conexion_api) as c:
        c.execute("DELETE FROM abasto.empresa WHERE id = %s", (EMPRESA_A,))


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-006.CA2", "RF-BD-004.CA7")
def test_empresa_se_inserta_solo_con_su_id_o_en_plataforma(conexion_api) -> None:
    with en_contexto(conexion_api, empresa_id=EMPRESA_NUEVA, rol="sistema") as c:
        c.execute(NUEVA, (EMPRESA_NUEVA,))
        assert ids(c) == [EMPRESA_NUEVA]
    for cambios in ({}, SIN_EMPRESA):
        with pytest.raises(psycopg.errors.InsufficientPrivilege), en_contexto(conexion_api, **cambios) as c:
            c.execute(NUEVA, (uuid4(),))
    with en_contexto(conexion_api, **PLATAFORMA) as c:
        c.execute(NUEVA, (uuid4(),))


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-006.CA2")
def test_actualizar_otra_empresa_no_afecta_filas(conexion_api) -> None:
    with en_contexto(conexion_api) as c:
        assert c.execute(CAMBIAR_NOMBRE, (EMPRESA_B,)).rowcount == 0
        assert c.execute(CAMBIAR_NOMBRE, (EMPRESA_A,)).rowcount == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-005.CA5")
def test_soporte_de_lectura_no_escribe_la_empresa(conexion_api) -> None:  # decisión T2-4
    with en_contexto(conexion_api, **SOPORTE_LECTURA) as c:
        assert ids(c) == [EMPRESA_A]
        assert c.execute(CAMBIAR_NOMBRE, (EMPRESA_A,)).rowcount == 0
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        en_contexto(conexion_api, **{**SOPORTE_LECTURA, "empresa_id": EMPRESA_NUEVA}) as c,
    ):
        c.execute(NUEVA, (EMPRESA_NUEVA,))


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA8")
@pytest.mark.parametrize(
    ("cambio", "restriccion"),
    [
        ("estado = 'por_eliminar', estado_antes_de_eliminar = 'activa'", "ck_empresa_por_eliminar_completa"),
        ("estado = 'por_eliminar', eliminacion_programada_en = now() + interval '30 days'", "ck_empresa_por_eliminar_completa"),
        ("estado = 'suspendida'", "ck_empresa_suspendida_con_motivo"),
        ("estado = 'suspendida', motivo_suspension = 'otro'", "ck_empresa_motivo_otro_con_texto"),
        ("eliminacion_programada_en = now()", "ck_empresa_programada_solo_por_eliminar"),
        ("sistema_ventas = 'bsale', sistema_ventas_detalle = 'Planilla propia'", "ck_empresa_detalle_solo_con_otro"),
    ],
)
def test_checks_de_empresa_rechazan(conexion_desechable, raices, cambio: str, restriccion: str) -> None:
    with pytest.raises(psycopg.errors.CheckViolation) as error:
        conexion_desechable.execute(f"UPDATE abasto.empresa SET {cambio} WHERE id = %s", (EMPRESA_A,))
    assert (error.value.sqlstate, error.value.diag.constraint_name) == ("23514", restriccion)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA8")
@pytest.mark.parametrize(
    "cambio",
    [
        "estado = 'suspendida', motivo_suspension = 'falta_de_pago', suspendida_en = now()",
        "estado = 'por_eliminar', estado_antes_de_eliminar = 'activa', eliminacion_pedida_en = now(), "
        "eliminacion_programada_en = now() + interval '30 days'",
    ],
)
def test_checks_de_empresa_aceptan(conexion_desechable, raices, cambio: str) -> None:
    assert conexion_desechable.execute(f"UPDATE abasto.empresa SET {cambio} WHERE id = %s", (EMPRESA_A,)).rowcount == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-006.CA5", "RF-SEG-003.CA6")
def test_usuario_visible_para_si_mismo_y_en_plataforma(conexion_api) -> None:
    consulta = "SELECT id FROM abasto.usuario ORDER BY id"
    with en_contexto(conexion_api, **SIN_EMPRESA) as c:
        assert ids(c, consulta) == [USUARIO_A]
    with en_contexto(conexion_api) as c:
        assert ids(c, consulta) == [USUARIO_A]  # sus compañeros los suma la política de la Tarea 3 (T2-3)
    with en_contexto(conexion_api, **PLATAFORMA) as c:
        assert ids(c, consulta) == sorted([USUARIO_A, USUARIO_B, SUPER_ADMIN])
    with conexion_api.transaction():
        assert ids(conexion_api, consulta) == []


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-006.CA5")
def test_la_api_actualiza_solo_sus_columnas_de_su_fila(conexion_api, conexion_worker) -> None:
    with en_contexto(conexion_api, **SIN_EMPRESA) as c:
        assert (
            c.execute(
                "UPDATE abasto.usuario SET ultimo_acceso_en = now(), ultima_empresa_id = %s, terminos_version = '2026-11-01', "
                "terminos_aceptados_en = now() WHERE id = %s",
                (EMPRESA_A, USUARIO_A),
            ).rowcount
            == 1
        )
        assert c.execute("UPDATE abasto.usuario SET ultimo_acceso_en = now() WHERE id = %s", (USUARIO_B,)).rowcount == 0
    for columna in ("correo = 'otro@abasto.test'", "es_super_admin = true", "nombre = 'Otra Persona'"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege), en_contexto(conexion_api, **SIN_EMPRESA) as c:
            c.execute(f"UPDATE abasto.usuario SET {columna} WHERE id = %s", (USUARIO_A,))
    with pytest.raises(psycopg.errors.InsufficientPrivilege), en_contexto(conexion_api, **SIN_EMPRESA) as c:
        c.execute("INSERT INTO abasto.usuario (auth_user_id, correo) VALUES ('ba-9999', %s)", (correo_sintetico(9999),))
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        en_contexto(conexion_worker, usuario_id=None, rol="sistema", actor_tipo="sistema") as c,
    ):
        c.execute("UPDATE abasto.usuario SET ultimo_acceso_en = now() WHERE id = %s", (USUARIO_A,))


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-008.CA4")
def test_autoria_apunta_a_usuario(conexion_migrada) -> None:  # decisión T2-16 y decisión 2 de B0
    hacia_usuario = {
        f[0]
        for f in conexion_migrada.execute(
            "SELECT k.conrelid::regclass::text || '.' || a.attname FROM pg_constraint k "
            "JOIN pg_attribute a ON a.attrelid = k.conrelid AND a.attnum = k.conkey[1] "
            "WHERE k.contype = 'f' AND k.confrelid = 'abasto.usuario'::regclass"
        ).fetchall()
    }
    assert {
        "abasto.plan.creado_por",
        "abasto.configuracion_plataforma.creado_por",
        "abasto.feriado.creado_por",
        "abasto.feriado.actualizado_por",
        "abasto.empresa.creado_por",
        "abasto.empresa.actualizado_por",
        "abasto.empresa.eliminacion_pedida_por",
        "abasto.empresa.contrato_encargo_aceptado_por",
    } <= hacia_usuario
