"""`POST /api/v1/registro` y `crear_empresa` (Tarea 10 de B1; 01 RF-PLAT-010, 07 RF-API-008.CA2)."""

import asyncio
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from utiles_especificacion import RUTA_07, tablas_entre_comillas, texto_del_criterio

from abasto_api.bd.adaptador import sesion_de_empresa
from abasto_api.empresas import crear
from abasto_api.errores import ErrorAbasto


def registrar(cuentas, persona, nombre="Ferretería Prueba Uno SpA", cliente=None) -> Any:
    return (cliente or cuentas.cliente).post(
        "/api/v1/registro", json={"nombre_fantasia": nombre}, headers=cuentas.cabeceras(persona)
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-010.CA2", "RF-PLAT-010.CA6", "RF-API-008.CA2", "RF-PLAT-013.CA3")
def test_registro_crea_todo_en_una_transaccion(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    r = registrar(cuentas, ana)
    assert (r.status_code, r.headers["Location"]) == (201, "/api/v1/empresa")
    e = r.json()
    empresa_id = UUID(e["id"])
    assert set(e) == {
        "id",
        "nombre_fantasia",
        "razon_social",
        "rut",
        "rubro",
        "sistema_ventas",
        "estado",
        "origen_alta",
        "creado_en",
        "revision",
    }
    assert {
        k: e[k]
        for k in ("nombre_fantasia", "razon_social", "rut", "rubro", "sistema_ventas", "estado", "origen_alta", "revision")
    } == {
        "nombre_fantasia": "Ferretería Prueba Uno SpA",
        "razon_social": None,
        "rut": None,
        "rubro": None,
        "sistema_ventas": None,
        "estado": "activa",
        "origen_alta": "autoservicio",
        "revision": 1,
    }
    creado_en, ultima = cuentas.fila("SELECT creado_en, ultima_actividad_en FROM abasto.empresa WHERE id = %(e)s", e=empresa_id)
    assert ultima == creado_en
    plan = cuentas.fila(
        "SELECT p.codigo, pa.desde, pa.hasta, pa.precio_acordado_clp, pa.forma_cobro, pa.limites_propios "
        "FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id WHERE pa.empresa_id = %(e)s",
        e=empresa_id,
    )
    assert tuple(plan) == (
        "gratis",
        creado_en,
        None,
        Decimal("0"),
        None,
        {},
    )  # La empresa nueva parte en Gratis para siempre, sin término (decisión del fundador, 25-11-2026).
    assert cuentas.filas(
        "SELECT codigo, nombre, rol, vende_al_publico, activa FROM abasto.sucursal WHERE empresa_id = %(e)s", e=empresa_id
    ) == [("principal", "Sucursal principal", "sucursal", True, True)]
    assert cuentas.filas("SELECT usuario_id, rol, estado FROM abasto.membresia WHERE empresa_id = %(e)s", e=empresa_id) == [
        (ana.usuario_id, "administrador", "activa")
    ]
    assert cuentas.valor("SELECT ultima_empresa_id FROM abasto.usuario WHERE id = %(u)s", u=ana.usuario_id) == empresa_id


@pytest.mark.bd
@pytest.mark.criterio("RF-API-008.CA2")
def test_registro_deja_la_organizacion_y_el_miembro_en_better_auth(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    empresa_id = registrar(cuentas, ana).json()["id"]
    assert (
        cuentas.valor("SELECT name FROM better_auth.organization WHERE id = %(e)s", e=empresa_id) == "Ferretería Prueba Uno SpA"
    )
    assert (
        cuentas.valor(
            'SELECT count(*) FROM better_auth.member WHERE "organizationId" = %(e)s AND "userId" = %(a)s',
            e=empresa_id,
            a=ana.auth_user_id,
        )
        == 1
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-010.CA2")
def test_registro_audita_y_avisa_al_super_admin(cuentas) -> None:
    fundador = cuentas.persona("fundador@abasto.test", "Fundador Prueba", super_admin=True)
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    empresa_id = UUID(registrar(cuentas, ana).json()["id"])
    assert [
        (f.actor_tipo, f.actor_usuario_id, f.entidad, f.entidad_id)
        for f in cuentas.auditoria(empresa_id)
        if f.accion == "empresa.creada"
    ] == [("usuario", ana.usuario_id, "empresa", empresa_id)]
    assert cuentas.filas(
        "SELECT evento, requiere_correo FROM abasto.notificacion WHERE usuario_id = %(s)s", s=fundador.usuario_id
    ) == [("empresa.creada", False)]


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-010.CA4")
def test_registro_que_falla_no_deja_ninguna_fila(cuentas, monkeypatch, eventos_sentry) -> None:
    async def falla(_sesion, _empresa) -> None:
        raise RuntimeError("falla simulada")

    monkeypatch.setattr(
        crear, "PASOS_AL_CREAR_EMPRESA", (*crear.PASOS_AL_CREAR_EMPRESA, crear.PasoAlCrearEmpresa("falla", "prueba", falla))
    )
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    tablas = (
        "abasto.empresa",
        "abasto.plan_asignado",
        "abasto.sucursal",
        "abasto.membresia",
        "abasto.auditoria",
        "abasto.notificacion",
        "better_auth.organization",
        "better_auth.member",
    )
    antes = {
        tabla: cuentas.valor(f"SELECT count(*) FROM {tabla}") for tabla in tablas
    }  # la auditoría ya trae la migración de datos
    r = registrar(cuentas, ana, cliente=cuentas.cliente_sin_relanzar)
    assert (r.status_code, r.json()["error"]["codigo"]) == (500, "ERROR_INTERNO")
    for tabla in tablas:
        assert cuentas.valor(f"SELECT count(*) FROM {tabla}") == antes[tabla], tabla
    assert antes["abasto.empresa"] == 0
    assert cuentas.valor("SELECT ultima_empresa_id FROM abasto.usuario WHERE id = %(u)s", u=ana.usuario_id) is None
    assert len(eventos_sentry) == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-010.CA5")
def test_ya_tiene_empresa(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    c = cuentas.empresa(carla, "Comercial Prueba SpA")
    cuentas.miembro(c, ana, "comprador")
    r = registrar(cuentas, ana)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (
        409,
        "YA_TIENE_EMPRESA",
        "Ya eres parte de una empresa en Abasto, así que no puedes crear otra.",
    )
    assert cuentas.valor("SELECT count(*) FROM abasto.empresa") == 1
    cuentas.ejecutar(
        "UPDATE abasto.membresia SET estado = 'desactivada', desactivada_en = now() WHERE usuario_id = %(u)s", u=ana.usuario_id
    )
    assert registrar(cuentas, ana).status_code == 201  # una membresía desactivada no cuenta


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-010.CA5")
async def test_dos_registros_a_la_vez_dejan_una_empresa(cuentas, monkeypatch) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    barrera = asyncio.Barrier(2)
    original = crear._bloquear_usuario

    async def bloquear_tras_la_barrera(sesion) -> None:
        await barrera.wait()
        await original(sesion)

    monkeypatch.setattr(crear, "_bloquear_usuario", bloquear_tras_la_barrera)

    async def uno(nombre: str) -> str:
        try:
            async with sesion_de_empresa(
                cuentas.motor_api, cuentas.contexto(ana, None, rol="usuario", actor_tipo="usuario")
            ) as sesion:
                await crear.crear_empresa(sesion, crear.DatosEmpresaNueva(nombre, "autoservicio", ana.usuario_id))
            return "creada"
        except ErrorAbasto as error:
            return error.codigo.value

    assert sorted(await asyncio.gather(uno("Ferretería Prueba Uno SpA"), uno("Ferretería Prueba Dos SpA"))) == [
        "YA_TIENE_EMPRESA",
        "creada",
    ]
    assert cuentas.valor("SELECT count(*) FROM abasto.membresia WHERE usuario_id = %(u)s", u=ana.usuario_id) == 1


@pytest.mark.criterio("RF-PLAT-010.CA1")
@pytest.mark.bd
def test_super_admin_no_registra_empresa(cuentas) -> None:
    fundador = cuentas.persona("fundador@abasto.test", "Fundador Prueba", super_admin=True)
    r = registrar(cuentas, fundador)
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "SIN_PERMISO")
    assert cuentas.valor("SELECT count(*) FROM abasto.empresa") == 0


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-010.CA2", "RF-PLAT-010.CA6")
@pytest.mark.parametrize(
    ("cuerpo", "campo", "codigo"),
    [
        ({"nombre_fantasia": "F"}, "nombre_fantasia", "FORMATO_INVALIDO"),
        ({"nombre_fantasia": "x" * 81}, "nombre_fantasia", "FORMATO_INVALIDO"),
        ({"nombre_fantasia": "Ferretería Prueba Uno SpA", "rut": "76123456-K"}, "rut", "CAMPO_NO_PERMITIDO"),
        (
            {"nombre_fantasia": "Ferretería Prueba Uno SpA", "sucursal_nombre": "Casa matriz"},
            "sucursal_nombre",
            "CAMPO_NO_PERMITIDO",
        ),
    ],
)
def test_registro_con_datos_no_validos(cuentas, cuerpo, campo: str, codigo: str) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    r = cuentas.cliente.post("/api/v1/registro", json=cuerpo, headers=cuentas.cabeceras(ana))
    assert (r.status_code, r.json()["error"]["campos"][0]["campo"], r.json()["error"]["campos"][0]["codigo"]) == (
        422,
        campo,
        codigo,
    )


FILAS_RF_BD_029_CA2 = frozenset(
    {
        "empresa",
        "configuracion_motor",
        "calendario",
        "correlativo",
        "resumen_empresa",
        "onboarding",
        "plan_asignado",
        "sucursal",
        "membresia",
    }
)
"""Las filas que 07 RF-BD-029.CA2 manda crear con la empresa ("la sucursal inicial" y "la membresía" van sin comillas en 07)."""


@pytest.mark.criterio("RF-PLAT-010.CA2", "RF-BD-029.CA2")
def test_pasos_al_crear_empresa_y_filas_pendientes() -> None:
    assert [(p.nombre, p.fila) for p in crear.PASOS_AL_CREAR_EMPRESA] == [
        ("plan_asignado", "plan_asignado"),
        ("sucursal_principal", "sucursal"),
        ("membresia_administrador", "membresia"),
        ("configuracion_motor", "configuracion_motor"),
    ]
    assert crear.FILAS_PENDIENTES == {
        "resumen_empresa": "B2",
        "calendario": "B3",
        "correlativo": "B6",
        "onboarding": "B7",
    }
    assert {"empresa"} | {p.fila for p in crear.PASOS_AL_CREAR_EMPRESA} | set(crear.FILAS_PENDIENTES) == FILAS_RF_BD_029_CA2
    assert tablas_entre_comillas(texto_del_criterio(RUTA_07, "RF-BD-029", "CA2")) <= FILAS_RF_BD_029_CA2
