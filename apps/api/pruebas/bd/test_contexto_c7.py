"""Contexto C7 en la base: `app.fijar_contexto` y las funciones de contexto (07 RF-BD-004; 06 RF-SEG-003)."""

from uuid import UUID

import psycopg
import psycopg.errors
import pytest
from utiles_contexto import (
    ACCESO,
    EMPRESA_A,
    PLATAFORMA,
    SIN_EMPRESA,
    SOLICITUD,
    SOPORTE_LECTURA,
    SUCURSAL_1,
    SUCURSAL_2,
    SUPER_ADMIN,
    USUARIO_A,
    en_contexto,
)

VARIABLES = (
    "empresa_id",
    "usuario_id",
    "rol",
    "sucursal_ids",
    "acceso_soporte_id",
    "es_plataforma",
    "actor_tipo",
    "solicitud_id",
)
LEER_VARIABLES = "SELECT " + ", ".join(f"current_setting('app.{v}', true)" for v in VARIABLES)
FUNCIONES_DE_CONTEXTO = (
    "fijar_contexto",
    "empresa_actual",
    "usuario_actual",
    "rol_actual",
    "es_plataforma",
    "acceso_soporte_actual",
    "sucursal_permitida",
    "puede_escribir",
)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-004.CA1", "RF-BD-004.CA2", "RF-SEG-003.CA1")
def test_fijar_contexto_fija_las_ocho_variables_solo_en_la_transaccion(conexion_api) -> None:
    with en_contexto(conexion_api, rol="encargado_sucursal", sucursal_ids=f"{{{SUCURSAL_2}, {SUCURSAL_1}}}") as c:
        assert c.execute(LEER_VARIABLES).fetchone() == (
            str(EMPRESA_A),
            str(USUARIO_A),
            "encargado_sucursal",
            f"{{{SUCURSAL_2},{SUCURSAL_1}}}",
            "",
            "",
            "usuario",
            SOLICITUD,
        )
    with conexion_api.transaction():
        assert conexion_api.execute(LEER_VARIABLES).fetchone() == ("",) * 8
        assert conexion_api.execute("SELECT app.empresa_actual(), app.usuario_actual(), app.rol_actual()").fetchone() == (
            None,
            None,
            "ninguno",
        )


INVALIDOS: dict[str, dict[str, object]] = {
    "plataforma_con_empresa": {
        "usuario_id": SUPER_ADMIN,
        "rol": "plataforma",
        "es_plataforma": True,
        "actor_tipo": "super_admin",
    },
    "soporte_sin_acceso": {"usuario_id": SUPER_ADMIN, "rol": "soporte_lectura", "actor_tipo": "super_admin"},
    "super_admin_con_rol_de_empresa": {"usuario_id": SUPER_ADMIN},
    "rol_desconocido": {"rol": "dueno"},
    "rol_nulo": {"rol": None},
    "usuario_con_empresa": {"rol": "usuario"},
    "plataforma_sin_marca": {"empresa_id": None, "usuario_id": SUPER_ADMIN, "rol": "plataforma", "actor_tipo": "super_admin"},
    "marca_de_plataforma_con_rol_de_empresa": {"empresa_id": None, "rol": "comprador", "es_plataforma": True},
    "rol_de_empresa_sin_empresa": {"empresa_id": None, "rol": "comprador"},
    "sistema_sin_empresa_ni_plataforma": {"empresa_id": None, "usuario_id": None, "rol": "sistema", "actor_tipo": "sistema"},
    "encargado_con_todas": {"rol": "encargado_sucursal"},
    "administrador_con_lista": {"sucursal_ids": "{}"},
    "lista_mal_formada": {"rol": "encargado_sucursal", "sucursal_ids": "[1]"},
    "sucursales_nulas": {"sucursal_ids": None},
    "actor_desconocido": {"actor_tipo": "robot"},
    "acceso_con_rol_de_empresa": {"acceso_soporte_id": ACCESO},
    "sin_solicitud": {"solicitud_id": ""},
}


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-004.CA4", "RF-BD-004.CA5", "RF-SEG-003.CA5")
@pytest.mark.parametrize("cambios", INVALIDOS.values(), ids=INVALIDOS.keys())
def test_fijar_contexto_rechaza_contextos_invalidos(conexion_api, cambios: dict[str, object]) -> None:
    with pytest.raises(psycopg.errors.RaiseException) as error, en_contexto(conexion_api, **cambios):
        pass
    assert (error.value.sqlstate, error.value.diag.message_primary) == ("P0001", "CONTEXTO_INVALIDO")


VALIDOS: dict[str, dict[str, object]] = {
    "administrador": {},
    "encargado_con_lista": {"rol": "encargado_sucursal", "sucursal_ids": f"{{{SUCURSAL_1}}}"},
    "encargado_con_lista_vacia": {"rol": "encargado_sucursal", "sucursal_ids": "{}"},
    "soporte_de_lectura": SOPORTE_LECTURA,
    "super_admin_como_sistema": {"usuario_id": SUPER_ADMIN, "rol": "sistema"},  # RF-BD-004.CA7 para un registro del super-admin
    "trabajo": {"usuario_id": None, "rol": "sistema", "actor_tipo": "sistema"},
    "usuario_sin_empresa": SIN_EMPRESA,
    "plataforma": PLATAFORMA,
    "mantencion_sin_empresa": {
        "empresa_id": None,
        "usuario_id": None,
        "rol": "sistema",
        "es_plataforma": True,
        "actor_tipo": "sistema",
    },
}


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-004.CA4", "RF-BD-004.CA5")
@pytest.mark.parametrize("cambios", VALIDOS.values(), ids=VALIDOS.keys())
def test_fijar_contexto_acepta_contextos_validos(conexion_api, cambios: dict[str, object]) -> None:
    with en_contexto(conexion_api, **cambios) as c:
        assert c.execute("SELECT app.rol_actual()").fetchone() == (cambios.get("rol", "administrador"),)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-004.CA5", "RF-SEG-003.CA5")
@pytest.mark.parametrize(
    ("rol", "sucursal_ids", "sucursal", "esperado"),
    [
        ("administrador", "todas", SUCURSAL_1, True),
        ("administrador", "todas", None, True),
        ("encargado_sucursal", f"{{{SUCURSAL_1}}}", SUCURSAL_1, True),
        ("encargado_sucursal", f"{{{SUCURSAL_1}}}", SUCURSAL_2, False),
        ("encargado_sucursal", f"{{{SUCURSAL_1}}}", None, False),
        ("encargado_sucursal", "{}", SUCURSAL_1, False),
        ("encargado_sucursal", "{}", None, False),
    ],
)
def test_sucursal_permitida(conexion_api, rol: str, sucursal_ids: str, sucursal: UUID | None, esperado: bool) -> None:
    with en_contexto(conexion_api, rol=rol, sucursal_ids=sucursal_ids) as c:
        assert c.execute("SELECT app.sucursal_permitida(%s::uuid)", (sucursal,)).fetchone() == (esperado,)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-004.CA3", "RF-SEG-003.CA5")
def test_sucursal_permitida_sin_contexto(conexion_api) -> None:
    with conexion_api.transaction():
        assert conexion_api.execute(
            "SELECT app.sucursal_permitida(%s), app.sucursal_permitida(NULL)", (SUCURSAL_1,)
        ).fetchone() == (False, False)


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-004.CA3")
@pytest.mark.parametrize(
    ("cambios", "esperado"), [(SOPORTE_LECTURA, False), ({**SOPORTE_LECTURA, "rol": "soporte_escritura"}, True), ({}, True)]
)
def test_puede_escribir(conexion_api, cambios: dict[str, object], esperado: bool) -> None:
    with en_contexto(conexion_api, **cambios) as c:
        assert c.execute("SELECT app.puede_escribir()").fetchone() == (esperado,)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-004.CA4")
@pytest.mark.parametrize(
    ("usuario", "esperado"),
    [(SUPER_ADMIN, True), (USUARIO_A, False), (UUID("ffffffff-0000-4000-8000-000000000000"), False), (None, False)],
)
def test_es_super_admin(conexion_api, usuario: UUID | None, esperado: bool) -> None:
    assert conexion_api.execute("SELECT app.es_super_admin(%s::uuid)", (usuario,)).fetchone() == (esperado,)


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-SEG-004.CA3")
def test_funciones_de_contexto_son_invoker_con_search_path_vacio(conexion_migrada) -> None:
    filas = {
        n: (d, c)
        for n, d, c in conexion_migrada.execute(
            "SELECT proname, prosecdef, coalesce(proconfig, '{}') FROM pg_proc "
            "WHERE pronamespace = 'app'::regnamespace AND proname = ANY(%s)",
            (list(FUNCIONES_DE_CONTEXTO),),
        ).fetchall()
    }
    assert filas == dict.fromkeys(FUNCIONES_DE_CONTEXTO, (False, ['search_path=""']))
    assert conexion_migrada.execute(
        "SELECT prosecdef, pg_get_userbyid(proowner), proconfig FROM pg_proc WHERE oid = 'app.es_super_admin(uuid)'::regprocedure"
    ).fetchone() == (True, "abasto_puerta", ['search_path=""'])
