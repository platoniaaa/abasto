"""C6, el único lugar que lee el plan: catálogo, límites efectivos, funciones, uso y cupos (01 RF-PLAT-060 a 063; 07
RF-API-007)."""

import asyncio
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import timedelta
from decimal import Decimal
from uuid import UUID

import psycopg
import pytest
import sentry_sdk
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from utiles_bd import UrlsBase
from utiles_planes import (
    EmpresaC6,
    EntornoC6,
    agregar_acceso_soporte,
    agregar_invitacion,
    agregar_membresia,
    agregar_sucursal,
    ahora,
    cambiar_limites_propios,
    contar,
    crear_empresa_c6,
    crear_usuario,
    filas_de,
    insertar_plan_asignado_vigente,
    nueva_version_de_plan,
    pasar_solicitud_a,
)
from utiles_puerta import fijar_contexto

from abasto_api.bd.adaptador import sesion_de_empresa
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.planes import (
    CONTADORES,
    ClaveFuncion,
    ClaveLimite,
    UsoNoDisponible,
    asignar_plan,
    contador_cero,
    exigir_funcion,
    funcion_habilitada,
    limite,
    plan_efectivo,
    registrar_contador,
    resumen_c6,
    uso,
    verificar_cupo,
)
from infra.rutas import RAIZ_REPO

Abrir = Callable[[EmpresaC6], AbstractAsyncContextManager[AsyncSession]]

INSERTAR_INVITACION = (
    "INSERT INTO abasto.invitacion (empresa_id, correo, rol, vence_en, token_hash) "
    "VALUES (app.empresa_actual(), :correo, 'comprador', now() + interval '7 days', :token_hash) RETURNING id"
)


@pytest.fixture
def abrir(entorno_c6: EntornoC6) -> Abrir:
    """`abrir(empresa)`: la sesión de empresa del primer Administrador de `empresa`, hacia la base de la prueba."""
    return lambda empresa: sesion_de_empresa(entorno_c6.motores.api, empresa.contexto())


async def invitar_con_cupo(entorno: EntornoC6, empresa: EmpresaC6, correo: str) -> UUID:
    """Abre la sesión del Administrador, verifica el cupo de usuarios para 1 y deja una invitación pendiente."""
    async with sesion_de_empresa(entorno.motores.api, empresa.contexto()) as s:
        await verificar_cupo(s, ClaveLimite.LIMITE_USUARIOS, 1)
        fila = (await s.execute(text(INSERTAR_INVITACION), {"correo": correo, "token_hash": correo * 3})).one()
    return UUID(str(fila[0]))


def revocar(base: UrlsBase, invitacion_id: UUID) -> None:
    """Pasa la invitación a `revocada` con la conexión de administración."""
    with psycopg.connect(base.admin, autocommit=True) as con, con.transaction():
        fila = con.execute("SELECT empresa_id FROM abasto.invitacion WHERE id = %s", (invitacion_id,)).fetchone()
        assert fila is not None
        fijar_contexto(con, empresa_id=UUID(str(fila[0])))
        con.execute("UPDATE abasto.invitacion SET estado = 'revocada', revocada_en = now() WHERE id = %s", (invitacion_id,))


@pytest.mark.bd
# Atada a la cabeza: los valores sembrados de Gratis cambiaron a propósito (Gratis para siempre, 25-11-2026).
@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-PLAT-060.CA1", "RF-PLAT-060.CA3")
async def test_catalogo_de_dos_planes_con_sus_valores_iniciales(entorno_c6: EntornoC6, abrir: Abrir) -> None:
    # Decisión del fundador del 17-11-2026: a Gratis y Pago se suman `prueba` y `una_sucursal` (Pago se llama "Multisucursal");
    # la del 18-11-2026 (contratación directa, a3e5c7d9b1f2) agrega `corporativo`.
    assert contar(entorno_c6.base, "SELECT count(DISTINCT codigo) FROM abasto.plan") == 5
    empresa = crear_empresa_c6(entorno_c6.base)
    async with abrir(empresa) as s:
        efectivo = await plan_efectivo(s)
    assert (efectivo.codigo, dict(efectivo.limites)) == (
        "gratis",
        {
            ClaveLimite.LIMITE_SUCURSALES: 1,
            ClaveLimite.LIMITE_USUARIOS: 2,
            ClaveLimite.LIMITE_PRODUCTOS: 5000,
            ClaveLimite.IA_TOPE_MENSUAL_USD: Decimal("5.00"),
            ClaveLimite.LIMITE_PROVEEDORES: 10,
            ClaveLimite.LIMITE_CARGAS_MES: 4,
            ClaveLimite.LIMITE_MENSAJES_ABASTIN_MES: 100,
            ClaveLimite.HISTORIAL_MESES: 3,
        },
    )
    # Gratis para siempre (25-11-2026): Abasto es parte del plan; enviar pedidos y los avisos externos son de Premium.
    assert {c for c, v in efectivo.funciones.items() if v} == {
        ClaveFuncion.ONBOARDING_CONVERSACIONAL,
        ClaveFuncion.ABASTIN_PERMANENTE,
    }
    pago = crear_empresa_c6(entorno_c6.base, solicitud="integrando")
    async with abrir(pago) as s:
        efectivo = await plan_efectivo(s)
    assert (
        efectivo.limites[ClaveLimite.LIMITE_SUCURSALES],
        efectivo.limites[ClaveLimite.LIMITE_USUARIOS],
        efectivo.limites[ClaveLimite.LIMITE_PRODUCTOS],
        efectivo.limites[ClaveLimite.IA_TOPE_MENSUAL_USD],
    ) == (16, 30, 50000, Decimal("30.00"))
    # Los límites nuevos en NULL son «sin límite» y no rompen `plan_efectivo`.
    assert [efectivo.limites[c] for c in (ClaveLimite.LIMITE_CARGAS_MES, ClaveLimite.HISTORIAL_MESES)] == [None, None]
    # Desde e11008e (canales de Abasto por plan) Premium también trae los canales de mensajería (WhatsApp y Teams).
    assert {c for c, v in efectivo.funciones.items() if v} == {
        ClaveFuncion.RED_MULTISUCURSAL,
        ClaveFuncion.ABASTIN_PERMANENTE,
        ClaveFuncion.CANALES_MENSAJERIA,
        ClaveFuncion.CONECTORES,  # 20-11-2026: Premium integra el sistema de ventas del cliente
        ClaveFuncion.ENVIO_PEDIDOS_PROVEEDOR,  # 25-11-2026: Abasto envía y carga los pedidos
        ClaveFuncion.AVISOS_EXTERNOS,  # 25-11-2026: avisos por correo y WhatsApp
        ClaveFuncion.PORTAL_B2B,  # 02-12-2026: deja el archivo listo para el portal del proveedor
    }
    # Dos versiones de Gratis, las dos a $0: la inicial y Gratis para siempre (25-11-2026).
    assert contar(entorno_c6.base, "SELECT count(*) FROM abasto.plan WHERE codigo = 'gratis' AND precio_mensual_clp = 0") == 2
    # Seis versiones de Pago: la inicial, "Multisucursal" (17-11-2026), "Premium" (18-11-2026), Premium con conectores
    # (20-11-2026), con envío al proveedor (25-11-2026) y con el archivo para el portal (02-12-2026), sin precio de lista.
    assert contar(entorno_c6.base, "SELECT count(*) FROM abasto.plan WHERE codigo = 'pago' AND precio_mensual_clp IS NULL") == 6


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-060.CA2")
async def test_version_vigente_es_la_mayor_no_futura(entorno_c6: EntornoC6, abrir: Abrir) -> None:
    empresa = crear_empresa_c6(entorno_c6.base)
    nueva_version_de_plan(entorno_c6.base, "gratis", vigente_desde=ahora() + timedelta(days=1), limite_usuarios=9)
    async with abrir(empresa) as s:
        assert await limite(s, ClaveLimite.LIMITE_USUARIOS) == 2
    nueva_version_de_plan(entorno_c6.base, "gratis", vigente_desde=ahora() - timedelta(minutes=1), limite_usuarios=4)
    async with abrir(empresa) as s:
        assert await limite(s, ClaveLimite.LIMITE_USUARIOS) == 4


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-061.CA2", "RF-API-007.CA2")
async def test_limite_usa_limites_propios_sobre_el_plan(entorno_c6: EntornoC6, abrir: Abrir) -> None:
    empresa = crear_empresa_c6(entorno_c6.base, limites_propios={"limite_sucursales": 3})
    async with abrir(empresa) as s:
        assert (await limite(s, ClaveLimite.LIMITE_SUCURSALES), await limite(s, ClaveLimite.LIMITE_USUARIOS)) == (3, 2)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-061.CA3")
async def test_funcion_sale_de_la_version_vigente_y_no_del_plan_id(entorno_c6: EntornoC6, abrir: Abrir) -> None:
    empresa = crear_empresa_c6(entorno_c6.base)  # su plan_asignado.plan_id es la versión inicial
    async with abrir(empresa) as s:
        assert await funcion_habilitada(s, ClaveFuncion.RED_MULTISUCURSAL) is False
    nueva_version_de_plan(entorno_c6.base, "gratis", vigente_desde=ahora() - timedelta(minutes=1), red_multisucursal=True)
    async with abrir(empresa) as s:
        assert await funcion_habilitada(s, ClaveFuncion.RED_MULTISUCURSAL) is True
        with pytest.raises(ErrorAbasto) as error:
            await exigir_funcion(s, ClaveFuncion.CONECTORES)
    assert (error.value.codigo, error.value.detalle) == (CodigoError.FUNCION_NO_HABILITADA, {"funcion": "conectores"})


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-061.CA5", "RF-API-007.CA2")
async def test_integrando_responde_con_pago_sin_cambiar_el_plan_asignado(entorno_c6: EntornoC6, abrir: Abrir) -> None:
    empresa = crear_empresa_c6(entorno_c6.base, limites_propios={"limite_usuarios": 5}, solicitud="integrando")
    async with abrir(empresa) as s:
        efectivo = await plan_efectivo(s)
        assert (efectivo.codigo, efectivo.codigo_asignado, efectivo.por_integracion) == ("pago", "gratis", True)
        assert (
            await funcion_habilitada(s, ClaveFuncion.RED_MULTISUCURSAL),
            await limite(s, ClaveLimite.LIMITE_SUCURSALES),
            await limite(s, ClaveLimite.LIMITE_USUARIOS),
        ) == (True, 16, 5)
    sql = "SELECT count(*) FROM abasto.plan_asignado WHERE empresa_id = %s AND hasta IS NULL"
    assert contar(entorno_c6.base, sql, empresa.id) == 1
    pasar_solicitud_a(entorno_c6.base, empresa.solicitud_id, "descartada")
    async with abrir(empresa) as s:
        assert (await funcion_habilitada(s, ClaveFuncion.RED_MULTISUCURSAL), await limite(s, ClaveLimite.LIMITE_SUCURSALES)) == (
            False,
            1,
        )


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-061.CA7")
async def test_sin_plan_asignado_responde_gratis_y_va_al_monitoreo(
    entorno_c6: EntornoC6, eventos_sentry: list[dict[str, object]], abrir: Abrir
) -> None:
    empresa = crear_empresa_c6(entorno_c6.base, sin_plan_asignado=True, limites_propios=None)
    async with abrir(empresa) as s:
        assert ((await plan_efectivo(s)).codigo, await limite(s, ClaveLimite.LIMITE_USUARIOS)) == ("gratis", 2)
    sentry_sdk.flush()
    assert [e["exception"]["values"][0]["type"] for e in eventos_sentry] == ["PlanAsignadoFaltante"]  # type: ignore[index]
    assert eventos_sentry[0]["tags"]["empresa_id"] == str(empresa.id)  # type: ignore[index]


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-061.CA1")
async def test_un_plan_asignado_vigente_y_el_cambio_cierra_el_anterior(entorno_c6: EntornoC6, abrir: Abrir) -> None:
    empresa = crear_empresa_c6(entorno_c6.base)
    async with abrir(empresa) as s:
        nuevo = await asignar_plan(s, empresa.id, "gratis", "Límite propio de prueba", limites_propios={"limite_usuarios": 4})
    filas = filas_de(
        entorno_c6.base,
        "SELECT id, hasta IS NULL, motivo FROM abasto.plan_asignado WHERE empresa_id = %s ORDER BY desde",
        empresa.id,
    )
    assert [(f[1], f[2]) for f in filas][-1] == (True, "Límite propio de prueba") and filas[-1][0] == nuevo
    assert sum(1 for f in filas if f[1]) == 1
    with pytest.raises(psycopg.errors.UniqueViolation):
        insertar_plan_asignado_vigente(entorno_c6.base, empresa)  # segundo vigente: 23505


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-061.CA8", "RNF-PLAT-001.CA2")
async def test_cambios_rigen_en_la_consulta_siguiente_sin_cache(entorno_c6: EntornoC6, abrir: Abrir) -> None:
    empresa = crear_empresa_c6(entorno_c6.base)
    async with abrir(empresa) as s:
        assert await limite(s, ClaveLimite.LIMITE_SUCURSALES) == 1
    cambiar_limites_propios(entorno_c6.base, empresa, {"limite_sucursales": 3})  # sin llamar a nada de planes.py
    async with abrir(empresa) as s:
        assert await limite(s, ClaveLimite.LIMITE_SUCURSALES) == 3
    fuente = (RAIZ_REPO / "apps/api/src/abasto_api/planes.py").read_text(encoding="utf-8")
    assert not any(t in fuente for t in ("lru_cache", "functools.cache", "@cache", "TTLCache", "_cache"))


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-062.CA1")
async def test_uso_de_sucursales(entorno_c6: EntornoC6, abrir: Abrir) -> None:
    empresa = crear_empresa_c6(entorno_c6.base, limites_propios={"limite_sucursales": 5})
    agregar_sucursal(entorno_c6.base, empresa, rol="bodega_central")
    agregar_sucursal(entorno_c6.base, empresa, activa=False)
    agregar_sucursal(entorno_c6.base, empresa, eliminada=True)
    async with abrir(empresa) as s:
        assert await uso(s, ClaveLimite.LIMITE_SUCURSALES) == 2  # la principal y la bodega central


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-062.CA2", "RF-PLAT-061.CA4")
async def test_uso_de_usuarios(entorno_c6: EntornoC6, abrir: Abrir) -> None:
    empresa = crear_empresa_c6(entorno_c6.base, limites_propios={"limite_usuarios": 10})  # 1 Administrador activo
    agregar_membresia(entorno_c6.base, empresa, rol="comprador")
    agregar_membresia(entorno_c6.base, empresa, rol="comprador", estado="desactivada")
    agregar_invitacion(entorno_c6.base, empresa)  # pendiente y vigente
    agregar_invitacion(entorno_c6.base, empresa, vence_en=ahora() - timedelta(seconds=1))  # pendiente pero vencida
    agregar_invitacion(entorno_c6.base, empresa, estado="revocada")
    crear_usuario(entorno_c6.base, "soporte@abasto.test", es_super_admin=True)
    agregar_acceso_soporte(entorno_c6.base, empresa)
    async with abrir(empresa) as s:
        assert await uso(s, ClaveLimite.LIMITE_USUARIOS) == 3
        agregar_invitacion(entorno_c6.base, empresa)
        assert await uso(s, ClaveLimite.LIMITE_USUARIOS) == 4  # en el momento de la consulta (READ COMMITTED)


@pytest.mark.bd
async def test_productos_cuentan_de_verdad_y_la_ia_por_b7(entorno_c6: EntornoC6, abrir: Abrir) -> None:
    # Gratis para siempre (25-11-2026): productos deja `contador_cero` y cuenta los productos no eliminados.
    empresa = crear_empresa_c6(entorno_c6.base)
    async with abrir(empresa) as s:
        assert (await uso(s, ClaveLimite.LIMITE_PRODUCTOS), await uso(s, ClaveLimite.IA_TOPE_MENSUAL_USD)) == (0, 0)
    assert CONTADORES[ClaveLimite.LIMITE_PRODUCTOS] is not contador_cero
    with pytest.raises(ValueError, match="ya tiene contador"):
        registrar_contador(ClaveLimite.LIMITE_USUARIOS, contador_cero)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-063.CA1")
async def test_verificar_cupo_suma_n(entorno_c6: EntornoC6, abrir: Abrir) -> None:
    empresa = crear_empresa_c6(entorno_c6.base)  # usuarios: uso 1, límite 2
    async with abrir(empresa) as s:
        with pytest.raises(ErrorAbasto) as error:
            await verificar_cupo(s, ClaveLimite.LIMITE_USUARIOS, 2)
        await verificar_cupo(s, ClaveLimite.LIMITE_USUARIOS, 1)
    assert (error.value.codigo, error.value.detalle) == (
        CodigoError.LIMITE_PLAN_EXCEDIDO,
        {"clave": "limite_usuarios", "limite": 2, "uso": 1},
    )
    with pytest.raises(ValueError):  # noqa: PT011 -- el mensaje no importa: el tope de IA no es un cupo
        async with abrir(empresa) as s:
            await verificar_cupo(s, ClaveLimite.IA_TOPE_MENSUAL_USD, 1)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-063.CA5")
async def test_limite_alcanzado_se_avisa_una_vez_hasta_volver_bajo(entorno_c6: EntornoC6) -> None:
    empresa = crear_empresa_c6(entorno_c6.base, administradores=2, limites_propios={"limite_usuarios": 3})  # uso 2
    otro = empresa.administradores[1]
    sql = "SELECT count(*) FROM abasto.notificacion WHERE evento = 'empresa.limite_alcanzado' AND usuario_id = %s"

    def avisos() -> int:
        return contar(entorno_c6.base, sql, otro)

    def causante() -> int:
        return contar(entorno_c6.base, sql, empresa.administradores[0])

    invitacion = await invitar_con_cupo(entorno_c6, empresa, "comprador1@abasto.test")  # uso 3 = límite: cruza
    assert (avisos(), causante()) == (1, 0)
    with pytest.raises(ErrorAbasto):
        await invitar_con_cupo(entorno_c6, empresa, "comprador2@abasto.test")  # ya en el límite: 409, sin aviso
    assert avisos() == 1
    revocar(entorno_c6.base, invitacion)  # vuelve bajo el límite
    await invitar_con_cupo(entorno_c6, empresa, "comprador3@abasto.test")  # cruza otra vez
    assert avisos() == 2
    texto = filas_de(
        entorno_c6.base, "SELECT texto FROM abasto.notificacion WHERE usuario_id = %s ORDER BY creado_en LIMIT 1", otro
    )[0][0]
    assert texto == "Tu empresa llegó al límite de usuarios de su plan: 3 de 3."


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-063.CA5")
async def test_cruzar_el_limite_y_deshacer_no_deja_aviso(entorno_c6: EntornoC6) -> None:  # T9-5: el aviso va con la escritura
    empresa = crear_empresa_c6(entorno_c6.base, administradores=2, limites_propios={"limite_usuarios": 3})  # uso 2
    sql = "SELECT count(*) FROM abasto.notificacion WHERE evento = 'empresa.limite_alcanzado'"
    with pytest.raises(RuntimeError, match="se deshace"):
        async with sesion_de_empresa(entorno_c6.motores.api, empresa.contexto()) as s:
            await verificar_cupo(s, ClaveLimite.LIMITE_USUARIOS, 1)  # cruza: el aviso queda en la transacción
            raise RuntimeError("la escritura falla y se deshace")
    assert contar(entorno_c6.base, sql) == 0  # sin escritura no hay aviso: el siguiente intento no lo repite
    await invitar_con_cupo(entorno_c6, empresa, "comprador1@abasto.test")  # el intento que sí escribe cruza y avisa una vez
    assert contar(entorno_c6.base, sql) == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-063.CA5", "RF-API-007.CA3")
async def test_cruzar_sin_plan_asignado_con_dos_administradores_no_se_cuelga(entorno_c6: EntornoC6) -> None:  # T9-5 y T9-6
    nueva_version_de_plan(entorno_c6.base, "gratis", vigente_desde=ahora() - timedelta(minutes=1), limite_usuarios=3)
    empresa = crear_empresa_c6(entorno_c6.base, administradores=2, sin_plan_asignado=True)  # bloquea la fila de empresa
    sql = "SELECT count(*) FROM abasto.notificacion WHERE evento = 'empresa.limite_alcanzado'"
    await asyncio.wait_for(invitar_con_cupo(entorno_c6, empresa, "comprador1@abasto.test"), timeout=20)
    assert contar(entorno_c6.base, sql) == 1  # lo recibe el otro Administrador; el causante no


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-063.CA6")
async def test_llegar_o_pasar_el_limite_no_borra_ni_esconde(entorno_c6: EntornoC6, abrir: Abrir) -> None:
    empresa = crear_empresa_c6(entorno_c6.base)
    agregar_membresia(entorno_c6.base, empresa, rol="comprador")  # uso 2 = límite 2
    cambiar_limites_propios(entorno_c6.base, empresa, {"limite_usuarios": 1})  # queda sobre el límite
    sql = "SELECT id, estado FROM abasto.membresia WHERE empresa_id = %s ORDER BY id"
    antes = filas_de(entorno_c6.base, sql, empresa.id)
    async with abrir(empresa) as s:
        assert (await uso(s, ClaveLimite.LIMITE_USUARIOS), await limite(s, ClaveLimite.LIMITE_USUARIOS)) == (2, 1)
        with pytest.raises(ErrorAbasto) as error:
            await verificar_cupo(s, ClaveLimite.LIMITE_USUARIOS, 1)
        assert error.value.detalle == {"clave": "limite_usuarios", "limite": 1, "uso": 2}
        assert len((await s.execute(text("SELECT id FROM abasto.membresia"))).all()) == 2  # el Administrador las sigue viendo
    assert filas_de(entorno_c6.base, sql, empresa.id) == antes


@pytest.mark.bd
async def test_uso_exige_un_contexto_que_vea_toda_la_empresa(entorno_c6: EntornoC6) -> None:  # decisión T9-2
    empresa = crear_empresa_c6(entorno_c6.base)
    encargado = agregar_membresia(entorno_c6.base, empresa, rol="encargado_sucursal")
    contexto = empresa.contexto(encargado, "encargado_sucursal", (empresa.sucursal_principal_id,))
    async with sesion_de_empresa(entorno_c6.motores.api, contexto) as s:
        with pytest.raises(UsoNoDisponible):
            await uso(s, ClaveLimite.LIMITE_SUCURSALES)
        assert (await resumen_c6(s)).uso is None
