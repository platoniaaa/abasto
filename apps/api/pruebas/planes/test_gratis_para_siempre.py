"""C6 con los límites suaves de Gratis para siempre (T2 de confianza, 25-11-2026): `cupo_suave`, `desde_historial`, los avisos
externos de Premium y los productos que el plan calcula (`marcar_fuera_del_plan`). Las pruebas por HTTP están en
`cuentas/test_gratis_para_siempre.py`.
"""

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import date, datetime
from types import SimpleNamespace
from typing import Any

import psycopg
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from utiles_planes import EmpresaC6, EntornoC6, cambiar_limites_propios, contar, crear_empresa_c6
from utiles_puerta import fijar_contexto

from abasto_api.avisos.emision import ContenidoEvento, emitir_evento
from abasto_api.bd.adaptador import sesion_de_empresa
from abasto_api.compras.motor_entrada import marcar_fuera_del_plan
from abasto_api.planes import (
    ZONA_DE_LOS_CUPOS,
    ClaveLimite,
    cupo_suave,
    desde_historial,
    inicio_del_mes,
    primero_del_mes_siguiente,
    texto_de_cupo,
)
from abasto_motor.arbol import MOTIVO_FUERA_DEL_PLAN, NO_COMPRAR, Asignada
from abasto_motor.demanda import HistoriaDia
from abasto_motor.motor import Item

Abrir = Callable[[EmpresaC6], AbstractAsyncContextManager[AsyncSession]]


@pytest.fixture
def abrir(entorno_c6: EntornoC6) -> Abrir:
    return lambda empresa: sesion_de_empresa(entorno_c6.motores.api, empresa.contexto())


def test_el_mes_de_los_cupos_es_el_de_chile() -> None:
    # 1 de diciembre a las 01:00 UTC todavía es 30 de noviembre en Santiago (UTC-3).
    assert inicio_del_mes(datetime(2026, 12, 1, 1, 0, tzinfo=ZONA_DE_LOS_CUPOS)).date() == date(2026, 12, 1)
    utc = datetime.fromisoformat("2026-12-01T01:00:00+00:00")
    assert inicio_del_mes(utc).date() == date(2026, 11, 1)
    assert primero_del_mes_siguiente(utc) == date(2026, 12, 1)
    assert primero_del_mes_siguiente(datetime.fromisoformat("2026-12-15T12:00:00-03:00")) == date(2027, 1, 1)


def test_los_textos_de_los_cupos_son_los_definitivos() -> None:
    assert texto_de_cupo(ClaveLimite.HISTORIAL_MESES, 3) == (
        "Ves los últimos 3 meses. Guardamos todo tu historial; con Premium lo ves completo."
    )
    assert texto_de_cupo(ClaveLimite.LIMITE_PROVEEDORES, 10) == (
        "Tu plan gratis optimiza 10 proveedores. Los demás se guardan y siguen en tus sugerencias."
    )
    assert texto_de_cupo(ClaveLimite.LIMITE_PRODUCTOS, 5000).startswith("Tu plan gratis calcula 5.000 productos")


def _producto(con: Any, empresa: EmpresaC6, codigo: str) -> None:
    con.execute("INSERT INTO abasto.producto (empresa_id, codigo) VALUES (%s, %s)", (empresa.id, codigo))


@pytest.mark.bd
async def test_cupo_suave_nunca_lanza_y_avisa_una_vez_por_mes(entorno_c6: EntornoC6, abrir: Abrir) -> None:
    # Dos Administradores: el aviso no le llega a quien lo causa.
    empresa = crear_empresa_c6(entorno_c6.base, limites_propios={"limite_productos": 2}, administradores=2)
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con, con.transaction():
        fijar_contexto(con, empresa_id=empresa.id)
        for codigo in ("A", "B", "C"):
            _producto(con, empresa, codigo)
    for _ in range(2):
        async with abrir(empresa) as s:
            cupo = await cupo_suave(s, ClaveLimite.LIMITE_PRODUCTOS, 0)
        assert (cupo.limite, cupo.usado, cupo.alcanzado) == (2, 3, True)
        assert cupo.texto is not None and cupo.texto.startswith("Tu plan gratis calcula 2 productos")
    avisos = contar(
        entorno_c6.base,
        "SELECT count(*) FROM abasto.notificacion WHERE evento = 'empresa.limite_alcanzado' "
        f"AND agrupacion_clave = 'limite:limite_productos:{inicio_del_mes():%Y-%m}'",
    )
    assert avisos == 1
    # Sin límite (Premium responde con NULL): nunca se alcanza ni avisa.
    premium = crear_empresa_c6(entorno_c6.base, solicitud="integrando")
    async with abrir(premium) as s:
        cupo = await cupo_suave(s, ClaveLimite.LIMITE_CARGAS_MES, 50)
    assert (cupo.limite, cupo.alcanzado, cupo.texto) == (None, False, None)


@pytest.mark.bd
async def test_el_encargado_cuenta_los_cupos_de_toda_la_empresa(entorno_c6: EntornoC6) -> None:
    from utiles_planes import agregar_membresia

    empresa = crear_empresa_c6(entorno_c6.base)
    encargado = agregar_membresia(entorno_c6.base, empresa, rol="encargado_sucursal")
    contexto = empresa.contexto(encargado, "encargado_sucursal", (empresa.sucursal_principal_id,))
    async with sesion_de_empresa(entorno_c6.motores.api, contexto) as s:
        cupo = await cupo_suave(s, ClaveLimite.LIMITE_USUARIOS, 0)
        rol = (await s.execute(text("SELECT app.rol_actual()"))).scalar()
    assert (cupo.usado, rol) == (2, "encargado_sucursal")  # el Administrador y el Encargado; vuelve a su rol


@pytest.mark.bd
async def test_desde_historial_recorta_tres_meses_y_premium_no(entorno_c6: EntornoC6, abrir: Abrir) -> None:
    empresa = crear_empresa_c6(entorno_c6.base)
    hoy = inicio_del_mes().date()
    total = hoy.year * 12 + hoy.month - 1 - 2
    async with abrir(empresa) as s:
        assert await desde_historial(s) == date(total // 12, total % 12 + 1, 1)
    cambiar_limites_propios(entorno_c6.base, empresa, {"historial_meses": 12})
    async with abrir(empresa) as s:
        desde = await desde_historial(s)
    assert desde is not None and (hoy.year - desde.year) * 12 + hoy.month - desde.month == 11
    pago = crear_empresa_c6(entorno_c6.base, solicitud="integrando")  # responde con Premium: sin límite
    async with abrir(pago) as s:
        assert await desde_historial(s) is None


@pytest.mark.bd
async def test_en_gratis_un_aviso_no_obligatorio_no_pide_correo_y_uno_obligatorio_si(entorno_c6: EntornoC6, abrir: Abrir) -> None:
    # Dos Administradores: el aviso no le llega a quien lo causa (el primero), sí al segundo.
    gratis = crear_empresa_c6(entorno_c6.base, administradores=2)
    premium = crear_empresa_c6(entorno_c6.base, solicitud="integrando", administradores=2)
    for empresa in (gratis, premium):
        async with abrir(empresa) as s:
            for evento in ("oc.atrasada", "empresa.plan_cambiado"):  # no obligatorio / obligatorio
                await emitir_evento(s, evento, ContenidoEvento(proceso_id=f"prueba-{evento}", texto="Aviso de prueba"))

    def pide_correo(empresa: EmpresaC6, evento: str) -> bool:
        return bool(
            contar(
                entorno_c6.base,
                f"SELECT count(*) FROM abasto.notificacion WHERE empresa_id = '{empresa.id}' AND evento = '{evento}' "
                "AND requiere_correo",
            )
        )

    # En Gratis el aviso no obligatorio queda en la bandeja (sin correo); el obligatorio sale siempre.
    assert contar(entorno_c6.base, f"SELECT count(*) FROM abasto.notificacion WHERE empresa_id = '{gratis.id}'") == 2
    assert (pide_correo(gratis, "oc.atrasada"), pide_correo(gratis, "empresa.plan_cambiado")) == (False, True)
    assert (pide_correo(premium, "oc.atrasada"), pide_correo(premium, "empresa.plan_cambiado")) == (True, True)


def _item(codigo: str, *, critico: bool = False, piso: float | None = None, asignadas: tuple[Asignada, ...] = ()) -> Item:
    return Item(
        producto_id=f"id-{codigo}",
        sucursal_id="s1",
        codigo=codigo,
        historia=HistoriaDia(ventas_base={}, devoluciones={}, especiales={}, fotos={}, recepciones={}),
        stock=1.0,
        es_critico=critico,
        piso=piso,
        asignadas=asignadas,
    )


def test_marcar_fuera_del_plan_deja_dentro_criticos_fijados_y_los_que_mas_venden() -> None:
    items = [
        _item("CARO"),
        _item("MEDIO"),
        _item("BARATO"),
        _item("CRITICO", critico=True),
        _item("PISO", piso=2.0),
        _item("MINIMO", asignadas=(Asignada(alcance="producto", minimo_fijo=3.0),)),
        _item("EMPATE_B"),
        _item("EMPATE_A"),
    ]
    valor = {"id-CARO": 900.0, "id-MEDIO": 500.0, "id-BARATO": 1.0, "id-EMPATE_A": 100.0, "id-EMPATE_B": 100.0}
    marcados = marcar_fuera_del_plan(items, 6, valor)
    fuera = {i.codigo for i in marcados if i.politica is not None and i.politica.motivo == MOTIVO_FUERA_DEL_PLAN}
    # Dentro: los 3 fijados (aunque no vendan) y los 3 de más valor; el empate lo decide el código.
    assert fuera == {"BARATO", "EMPATE_B"}
    politica = next(i.politica for i in marcados if i.codigo == "BARATO")
    assert politica is not None and (politica.modo, politica.origen_modo) == (NO_COMPRAR, "producto")
    # Nada se borra: los ítems siguen todos, en el mismo orden.
    assert [i.codigo for i in marcados] == [i.codigo for i in items]
    assert marcar_fuera_del_plan(items, 300, valor) == items


def test_un_producto_entra_o_sale_con_todas_sus_sucursales() -> None:
    a1 = _item("A")
    a2 = SimpleNamespace(**{**a1.__dict__, "sucursal_id": "s2"})
    items = [a1, Item(**a2.__dict__), _item("B")]
    marcados = marcar_fuera_del_plan(items, 1, {"id-A": 10.0, "id-B": 50.0})
    assert [(i.codigo, i.sucursal_id, i.politica is not None) for i in marcados] == [
        ("A", "s1", True),
        ("A", "s2", True),
        ("B", "s1", False),
    ]
