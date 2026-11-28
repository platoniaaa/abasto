"""El borrado de una empresa por el trabajador: cobertura de tablas, aislamiento, reanudación y cuentas compartidas.

Cubre 01 RF-PLAT-083, 06 RF-SEG-028, 07 RF-BD-030 y RF-API-023. Todos los datos son sintéticos.
"""

import asyncio
import dataclasses
from collections.abc import Iterator
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from datos.dos_empresas import FABRICAS, DosEmpresas, construir_dos_empresas
from psycopg import sql
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from utiles_bd import UrlsBase, config_hacia
from utiles_correo import AdaptadorFalso, ejecutar_sql, escenario, fila, filas  # noqa: F401 -- la fixture se registra al importarla

from abasto_api.bd import adaptador
from abasto_api.bd.adaptador import Motores, crear_motores, sesion_de_empresa
from abasto_api.claves import ClavesPlataforma
from abasto_api.config import Configuracion
from abasto_api.correo.mensaje import ErrorEnvioTemporal
from abasto_api.trabajos import borrado_empresa
from abasto_api.trabajos.borrado_empresa import ORDEN_DE_BORRADO, RETENIDAS, borrar_datos, pasada
from abasto_api.trabajos.contexto import contexto_de_trabajo

_TABLAS = (
    "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace JOIN pg_attribute a ON a.attrelid = c.oid "
    "WHERE n.nspname = 'abasto' AND c.relkind IN ('r', 'p') AND a.attname = 'empresa_id' AND NOT a.attisdropped"
)


@dataclasses.dataclass(frozen=True)
class Mundo:
    base: UrlsBase
    datos: DosEmpresas
    motores: Motores


@pytest.fixture
def mundo(base_desechable: UrlsBase, config_migrada: Configuracion) -> Iterator[Mundo]:
    motores = crear_motores(config_hacia(config_migrada, base_desechable), ClavesPlataforma.por_defecto())
    yield Mundo(base_desechable, construir_dos_empresas(base_desechable), motores)

    async def cerrar() -> None:
        await motores.api.dispose()
        await motores.trabajador.dispose()

    with asyncio.Runner(loop_factory=adaptador.fabrica_de_bucle) as ejecutor:
        ejecutor.run(cerrar())


def programar(
    url: str,
    empresa_id: UUID,
    *,
    vencido: bool = True,
    atraso_minutos: int = 5,
    faltan_minutos: int = 60,
    pedida_hace_dias: int = 14,
) -> None:
    """Deja la empresa `por_eliminar` en otro momento del plazo. Sin disparadores: no dejan mover esas fechas."""
    with psycopg.connect(url, autocommit=True) as con, con.transaction():
        con.execute("SET LOCAL session_replication_role = replica")
        con.execute(
            "UPDATE abasto.empresa SET estado = 'por_eliminar', estado_antes_de_eliminar = 'activa', "
            "eliminacion_pedida_en = now() - make_interval(days => %s), eliminacion_pedida_por_tipo = 'administrador', "
            "eliminacion_programada_en = now() + make_interval(mins => %s) WHERE id = %s",
            (pedida_hace_dias, -atraso_minutos if vencido else faltan_minutos, empresa_id),
        )


def foto(url: str, empresa_id: UUID) -> dict[str, int]:
    """Filas por tabla de una empresa, recorriendo el catálogo."""
    with psycopg.connect(url, autocommit=True) as con:
        tablas = [str(t) for (t,) in con.execute(_TABLAS).fetchall()]
        conteo = {}
        for tabla in tablas:
            cuenta = con.execute(
                sql.SQL("SELECT count(*) FROM abasto.{} WHERE empresa_id = %s").format(sql.Identifier(tabla)), (empresa_id,)
            ).fetchone()
            assert cuenta is not None
            conteo[tabla] = int(cuenta[0])
        return conteo


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-030.CA1", "RF-BD-030.CA3")
# Atada a su versión (catálogo de tablas); la compatibilidad anterior no la corre (28-11-2026: tabla cobro).
@pytest.mark.cabeza_propia
def test_cada_tabla_con_empresa_se_borra_o_se_retiene_con_motivo(conexion_migrada) -> None:
    """Ensayo sin borrar: el catálogo contra la lista. Una tabla nueva con `empresa_id` hace fallar esta prueba."""
    catalogo = {str(t) for (t,) in conexion_migrada.execute(_TABLAS).fetchall()}
    assert len(ORDEN_DE_BORRADO) == len(set(ORDEN_DE_BORRADO))
    assert set(ORDEN_DE_BORRADO).isdisjoint(RETENIDAS)
    assert set(ORDEN_DE_BORRADO) | set(RETENIDAS) == catalogo
    assert all(motivo.strip() for motivo in RETENIDAS.values())


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-030.CA1")
def test_las_hijas_se_borran_antes_que_las_madres(conexion_migrada) -> None:
    claves = conexion_migrada.execute(
        "SELECT h.relname, m.relname FROM pg_constraint c JOIN pg_class h ON h.oid = c.conrelid JOIN pg_class m "
        "ON m.oid = c.confrelid WHERE c.contype = 'f' AND c.connamespace = 'abasto'::regnamespace AND h.oid <> m.oid"
    ).fetchall()
    lugar = {t: i for i, t in enumerate(ORDEN_DE_BORRADO)}
    circulares = {("membresia", "invitacion")}  # la función de puerta anula `membresia.invitacion_id` antes
    malas = [(h, m) for h, m in claves if h in lugar and m in lugar and lugar[h] > lugar[m] and (h, m) not in circulares]
    assert malas == []


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-030.CA2", "RF-BD-030.CA3", "RF-SEG-028.CA2", "RF-SEG-028.CA3", "RF-API-023.CA3")
# Atada a su versión (fábricas por tabla); la compatibilidad anterior no la corre (28-11-2026: tabla cobro).
@pytest.mark.cabeza_propia
async def test_borra_todo_lo_de_a_y_nada_de_b(mundo: Mundo) -> None:
    a, b = mundo.datos.a.id, mundo.datos.b.id
    admin = mundo.base.admin
    with psycopg.connect(admin, autocommit=True) as con:  # la referencia circular de 07 RF-BD-030.CA1
        con.execute(
            "UPDATE abasto.membresia SET invitacion_id = (SELECT id FROM abasto.invitacion WHERE empresa_id = %s LIMIT 1) "
            "WHERE empresa_id = %s AND usuario_id = %s",
            (a, a, mundo.datos.a.administrador),
        )
    antes_a, antes_b = foto(admin, a), foto(admin, b)
    assert all(antes_a[t] > 0 for t in ORDEN_DE_BORRADO if t in FABRICAS), "el conjunto debe sembrar todas las tablas"
    assert set(antes_a) <= set(FABRICAS)
    programar(admin, a)
    empresa_b = fila(admin, "SELECT to_jsonb(e) FROM abasto.empresa e WHERE id = %s", b)

    await borrar_datos(mundo.motores.trabajador, a, "t1", 2)

    assert {t: n for t, n in foto(admin, a).items() if n} == {}
    assert foto(admin, b) == antes_b
    assert fila(admin, "SELECT to_jsonb(e) FROM abasto.empresa e WHERE id = %s", b) == empresa_b
    (registro,) = fila(admin, "SELECT to_jsonb(e) FROM abasto.empresa e WHERE id = %s", a)
    assert registro["estado"] == "eliminada" and registro["eliminada_en"] is not None
    assert registro["eliminacion_pedida_en"] is not None and registro["eliminacion_programada_en"] is not None
    assert registro["eliminacion_pedida_por_tipo"] == "administrador"
    assert registro["nombre_fantasia"] == "Empresa eliminada"
    for campo in (
        "razon_social",
        "rut",
        "rubro",
        "eliminacion_pedida_por",
        "creado_por",
        "eliminacion_filas",
        "abastin_aprobadores",
    ):
        assert registro[campo] is None, campo
    auditadas = filas(
        admin,
        "SELECT actor_tipo, actor_usuario_id, canal, empresa_id, detalle FROM abasto.auditoria "
        "WHERE accion = 'empresa.eliminada' AND entidad_id = %s",
        a,
    )
    assert len(auditadas) == 1
    actor, quien, canal, empresa, detalle = auditadas[0]
    assert (actor, quien, canal, empresa) == ("sistema", None, "trabajador", None)
    assert detalle["filas"] == {t: n for t, n in antes_a.items() if n}
    assert fila(admin, "SELECT count(*) FROM better_auth.organization WHERE id = %s", str(a)) == (0,)
    assert fila(admin, 'SELECT count(*) FROM better_auth.member WHERE "organizationId" = %s', str(a)) == (0,)

    # Repetirlo es inofensivo: una empresa eliminada ya no se puede borrar de nuevo.
    with pytest.raises(DBAPIError, match="ELIMINACION_NO_PERMITIDA"):
        await borrar_datos(mundo.motores.trabajador, a, "t2", 2)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-030.CA5", "RF-API-023.CA4")
async def test_si_se_corta_continua_y_no_pierde_la_cuenta(mundo: Mundo, monkeypatch: pytest.MonkeyPatch) -> None:
    a, admin = mundo.datos.a.id, mundo.base.admin
    antes = {t: n for t, n in foto(admin, a).items() if n}
    programar(admin, a)
    completo = borrado_empresa.ORDEN_DE_BORRADO
    monkeypatch.setattr(borrado_empresa, "ORDEN_DE_BORRADO", (*completo[:12], "tabla_que_no_existe"))
    with pytest.raises(DBAPIError, match="TABLA_NO_PERMITIDA"):
        await borrar_datos(mundo.motores.trabajador, a, "t1", 1)
    assert fila(admin, "SELECT estado FROM abasto.empresa WHERE id = %s", a) == ("por_eliminar",)
    monkeypatch.setattr(borrado_empresa, "ORDEN_DE_BORRADO", completo)
    await borrar_datos(mundo.motores.trabajador, a, "t2", 1000)
    (detalle,) = fila(admin, "SELECT detalle FROM abasto.auditoria WHERE accion = 'empresa.eliminada' AND entidad_id = %s", a)
    assert detalle["filas"] == antes


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-028.CA4")
async def test_no_se_cierra_si_queda_una_tabla_sin_borrar(mundo: Mundo, monkeypatch: pytest.MonkeyPatch) -> None:
    a, admin = mundo.datos.a.id, mundo.base.admin
    programar(admin, a)
    monkeypatch.setattr(borrado_empresa, "ORDEN_DE_BORRADO", tuple(t for t in ORDEN_DE_BORRADO if t != "mapeo_columna"))
    with pytest.raises(DBAPIError, match="ELIMINACION_INCOMPLETA"):
        await borrar_datos(mundo.motores.trabajador, a, "t1", 1000)
    assert fila(admin, "SELECT estado, nombre_fantasia <> 'Empresa eliminada' FROM abasto.empresa WHERE id = %s", a) == (
        "por_eliminar",
        True,
    )


_LLAMADAS = {
    "lote": "SELECT app.eliminar_datos_empresa_lote(CAST(:e AS uuid), 'venta', 10)",
    "bajas": "SELECT count(*) FROM app.dar_de_baja_miembros_empresa(CAST(:e AS uuid), false)",
    "cierre": "SELECT app.finalizar_eliminacion_empresa(CAST(:e AS uuid))",
}


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-007.CA6", "RF-API-023.CA1")
async def test_sin_el_plazo_cumplido_no_borra(mundo: Mundo) -> None:
    a, admin = mundo.datos.a.id, mundo.base.admin
    antes = foto(admin, a)
    for por_eliminar in (False, True):  # activa, y por eliminar sin vencer
        if por_eliminar:
            programar(admin, a, vencido=False)
        for llamada in _LLAMADAS.values():
            with pytest.raises(DBAPIError, match="ELIMINACION_NO_PERMITIDA"):
                async with sesion_de_empresa(mundo.motores.trabajador, contexto_de_trabajo(a, "t", None)) as sesion:
                    await sesion.execute(text(llamada), {"e": a})
    assert foto(admin, a) == antes


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-028.CA1")
async def test_en_contexto_de_a_no_se_borra_b(mundo: Mundo) -> None:
    """Aislamiento: aunque B esté vencida, un trabajo de A no puede nombrarla."""
    a, b, admin = mundo.datos.a.id, mundo.datos.b.id, mundo.base.admin
    programar(admin, a)
    programar(admin, b)
    antes = foto(admin, b)
    for llamada in _LLAMADAS.values():
        with pytest.raises(DBAPIError, match="CONTEXTO_INVALIDO"):
            async with sesion_de_empresa(mundo.motores.trabajador, contexto_de_trabajo(a, "t", None)) as sesion:
                await sesion.execute(text(llamada), {"e": b})
    assert foto(admin, b) == antes


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-028.CA1")
async def test_la_api_no_puede_borrar(mundo: Mundo) -> None:
    a = mundo.datos.a.id
    programar(mundo.base.admin, a)
    for llamada in _LLAMADAS.values():
        with pytest.raises(DBAPIError, match="permission denied|permiso denegado"):
            async with sesion_de_empresa(mundo.motores.api, contexto_de_trabajo(a, "t", None)) as sesion:
                await sesion.execute(text(llamada), {"e": a})


@pytest.mark.bd
async def test_solo_acepta_tablas_con_empresa(mundo: Mundo) -> None:
    a = mundo.datos.a.id
    programar(mundo.base.admin, a)
    for tabla in ("empresa", "usuario", "plan", "venta; DROP TABLE abasto.venta", "pg_class", ""):
        with pytest.raises(DBAPIError, match="TABLA_NO_PERMITIDA"):
            async with sesion_de_empresa(mundo.motores.trabajador, contexto_de_trabajo(a, "t", None)) as sesion:
                await sesion.execute(
                    text("SELECT app.eliminar_datos_empresa_lote(CAST(:e AS uuid), :t, 10)"), {"e": a, "t": tabla}
                )


# ------------------------------------------------------------------------------------------------ la pasada, con correos


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-083.CA1", "RF-PLAT-083.CA3", "RF-PLAT-083.CA4", "RF-BD-030.CA4")
async def test_las_cuentas_de_otra_empresa_sobreviven(escenario: Any) -> None:  # noqa: F811
    admin, a, b = escenario.admin, escenario.a, escenario.b
    assert a.comprador == b.comprador  # la Compradora está en las dos empresas
    nombre_b = fila(admin, "SELECT to_jsonb(u) FROM abasto.usuario u WHERE id = %s", b.admin1)
    ejecutar_sql(admin, "UPDATE abasto.usuario SET ultima_empresa_id = %s WHERE id = %s", a.id, a.comprador)
    ejecutar_sql(admin, "INSERT INTO abasto.dispositivo_conocido (usuario_id, huella) VALUES (%s, %s)", a.admin1, uuid4().hex * 2)
    programar(admin, a.id)
    adaptador_falso = AdaptadorFalso()
    resultado = await pasada(escenario.motores.trabajador, adaptador_falso, escenario.opciones, "t1")
    assert (resultado.eliminadas, resultado.fallidas) == (1, 0)

    for usuario in (a.admin1, a.admin2, a.encargado1, a.encargado2, a.desactivado):
        nombre, correo, eliminado = fila(admin, "SELECT nombre, correo, eliminado_en FROM abasto.usuario WHERE id = %s", usuario)
        assert nombre == "Usuario eliminado" and correo == f"eliminado-{usuario}@anonimo.abasto.invalid" and eliminado is not None
    nombre, correo, eliminado, ultima = fila(
        admin, "SELECT nombre, correo, eliminado_en, ultima_empresa_id FROM abasto.usuario WHERE id = %s", a.comprador
    )
    assert (nombre, correo, eliminado, ultima) == ("Carla Compradora", a.correo_comprador, None, None)
    assert fila(
        admin, "SELECT count(*) FROM abasto.membresia WHERE usuario_id = %s AND estado = 'activa' AND empresa_id = %s",
        b.comprador, b.id,
    ) == (1,)  # fmt: skip
    assert fila(admin, "SELECT to_jsonb(u) FROM abasto.usuario u WHERE id = %s", b.admin1) == nombre_b
    assert fila(admin, "SELECT count(*) FROM abasto.dispositivo_conocido WHERE usuario_id = %s", a.admin1) == (0,)
    assert fila(
        admin, "SELECT actor_tipo, actor_usuario_id, canal FROM abasto.auditoria WHERE accion = 'usuario.eliminado' "
        "AND entidad_id = %s", a.admin1,
    ) == ("sistema", None, "trabajador")  # fmt: skip

    correos = {m.destinatario: m for m in adaptador_falso.mensajes}
    assert {m.plantilla for m in adaptador_falso.mensajes} == {"empresa_eliminada"}
    assert a.correo_comprador not in correos  # no es Administradora y conserva su cuenta
    assert "Tu cuenta de Abasto también se eliminará" in correos["admin1.a@abasto.test"].texto
    assert "30 días corridos" in correos["admin1.a@abasto.test"].texto
    assert not any(d.endswith(".b@abasto.test") for d in correos)

    # Repetir la pasada no hace nada más.
    otra = await pasada(escenario.motores.trabajador, adaptador_falso, escenario.opciones, "t2")
    assert otra == borrado_empresa.ResultadoPasada() and len(adaptador_falso.mensajes) == len(correos)


@pytest.mark.bd
@pytest.mark.criterio("RF-API-023.CA1")
async def test_antes_del_plazo_solo_deja_la_alerta_y_los_avisos(escenario: Any) -> None:  # noqa: F811
    admin, a = escenario.admin, escenario.a
    programar(admin, a.id, vencido=False)
    antes = {t: n for t, n in foto(admin, a.id).items() if t not in ("alerta_plataforma", "envio_correo")}
    for trabajo in ("t1", "t2"):
        resultado = await pasada(escenario.motores.trabajador, AdaptadorFalso(), escenario.opciones, trabajo)
        assert (resultado.eliminadas, resultado.en_espera) == (0, 1)
    assert {t: n for t, n in foto(admin, a.id).items() if t not in ("alerta_plataforma", "envio_correo")} == antes
    assert filas(admin, "SELECT tipo, estado FROM abasto.alerta_plataforma WHERE empresa_id = %s", a.id) == [
        ("borrado_solicitado", "abierta")
    ]


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-083.CA4")
async def test_si_el_correo_falla_un_rato_espera(escenario: Any) -> None:  # noqa: F811
    admin, a = escenario.admin, escenario.a
    programar(admin, a.id)
    resultado = await pasada(escenario.motores.trabajador, AdaptadorFalso([ErrorEnvioTemporal()]), escenario.opciones, "t1")
    assert (resultado.eliminadas, resultado.en_espera) == (0, 1)
    assert fila(admin, "SELECT estado FROM abasto.empresa WHERE id = %s", a.id) == ("por_eliminar",)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-083.CA6", "RF-SEG-028.CA6")
async def test_una_falla_deja_alerta_y_no_detiene_a_las_demas(escenario: Any, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    admin, a, b = escenario.admin, escenario.a, escenario.b
    programar(admin, a.id)
    programar(admin, b.id)
    real = borrado_empresa.borrar_datos

    async def falla_en_a(motor: Any, empresa_id: UUID, trabajo_id: str, limite: int, latido: Any) -> None:
        if empresa_id == a.id:
            raise RuntimeError("falla de prueba")
        await real(motor, empresa_id, trabajo_id, limite, latido)

    monkeypatch.setattr(borrado_empresa, "borrar_datos", falla_en_a)
    for trabajo in ("t1", "t2"):
        resultado = await pasada(escenario.motores.trabajador, AdaptadorFalso(), escenario.opciones, trabajo)
        assert resultado.fallidas == 1
    assert fila(admin, "SELECT estado FROM abasto.empresa WHERE id = %s", b.id) == ("eliminada",)
    assert fila(admin, "SELECT estado FROM abasto.empresa WHERE id = %s", a.id) == ("por_eliminar",)
    assert filas(
        admin, "SELECT ocurrencias FROM abasto.alerta_plataforma WHERE empresa_id = %s AND tipo = 'borrado_fallido'", a.id
    ) == [(2,)]
