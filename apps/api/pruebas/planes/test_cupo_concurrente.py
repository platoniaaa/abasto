"""Dos solicitudes simultáneas en el límite: una pasa y la otra recibe 409 (07 RF-API-007.CA3; 01 RNF-PLAT-002.CA1)."""

import asyncio
from uuid import uuid4

import psycopg
import pytest
from sqlalchemy import text
from utiles_planes import EntornoC6, contar, crear_empresa_c6
from utiles_puerta import fijar_contexto

from abasto_api import planes
from abasto_api.bd.adaptador import sesion_de_empresa
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.planes import ClaveLimite, verificar_cupo

PAUSA_CARRERA_SEGUNDOS = 0.2
"""Entre contar y escribir: sin bloqueo, la otra transacción cuenta en ese lapso."""

INSERTAR_INVITACION = (
    "INSERT INTO abasto.invitacion (empresa_id, correo, rol, vence_en, token_hash) "
    "VALUES (app.empresa_actual(), :correo, 'comprador', now() + interval '7 days', :token_hash)"
)


async def _invitar(entorno: EntornoC6, empresa, correo: str, barrera: asyncio.Barrier) -> int:  # type: ignore[no-untyped-def]
    async with sesion_de_empresa(entorno.motores.api, empresa.contexto()) as s:
        pid = int((await s.execute(text("SELECT pg_backend_pid()"))).scalar_one())
        entorno.pids.append(pid)  # antes de la barrera: queda aunque esta transacción termine en 409
        await barrera.wait()
        await verificar_cupo(s, ClaveLimite.LIMITE_USUARIOS, 1)
        await asyncio.sleep(PAUSA_CARRERA_SEGUNDOS)
        await s.execute(text(INSERTAR_INVITACION), {"correo": correo, "token_hash": uuid4().hex + uuid4().hex})
    return pid


async def _sin_bloqueo(sesion: object) -> None:
    """Reemplazo de `_bloquear_fila_de_cupo` que no bloquea nada."""


@pytest.mark.bd
@pytest.mark.criterio("RNF-PLAT-002.CA1", "RF-API-007.CA3")
async def test_dos_invitaciones_a_la_vez_en_el_limite(entorno_c6: EntornoC6) -> None:
    empresa = crear_empresa_c6(entorno_c6.base)  # uso 1 = límite 2 − 1
    barrera = asyncio.Barrier(2)
    resultados = await asyncio.gather(
        _invitar(entorno_c6, empresa, "uno@abasto.test", barrera),
        _invitar(entorno_c6, empresa, "dos@abasto.test", barrera),
        return_exceptions=True,
    )
    pids = [r for r in resultados if isinstance(r, int)]
    errores = [r for r in resultados if isinstance(r, ErrorAbasto)]
    assert len(pids) == 1 and len(errores) == 1
    assert (errores[0].codigo, errores[0].detalle) == (
        CodigoError.LIMITE_PLAN_EXCEDIDO,
        {"clave": "limite_usuarios", "limite": 2, "uso": 2},
    )
    sql = "SELECT count(*) FROM abasto.invitacion WHERE empresa_id = %s AND estado = 'pendiente'"
    assert contar(entorno_c6.base, sql, empresa.id) == 1
    assert len(set(entorno_c6.pids)) == 2  # dos conexiones reales del pool, no una compartida


@pytest.mark.bd
@pytest.mark.criterio("RF-API-007.CA3")
async def test_sin_bloqueo_la_carrera_deja_pasar_las_dos(entorno_c6: EntornoC6, monkeypatch: pytest.MonkeyPatch) -> None:
    # Control de la prueba anterior: sin el FOR UPDATE las dos pasan, así que la anterior sí mide el bloqueo.
    monkeypatch.setattr(planes, "_bloquear_fila_de_cupo", _sin_bloqueo)
    empresa = crear_empresa_c6(entorno_c6.base)
    barrera = asyncio.Barrier(2)
    resultados = await asyncio.gather(
        _invitar(entorno_c6, empresa, "uno@abasto.test", barrera),
        _invitar(entorno_c6, empresa, "dos@abasto.test", barrera),
        return_exceptions=True,
    )
    assert all(isinstance(r, int) for r in resultados)
    sql = "SELECT count(*) FROM abasto.invitacion WHERE empresa_id = %s AND estado = 'pendiente'"
    assert contar(entorno_c6.base, sql, empresa.id) == 2


async def _contar_cupo_suave(entorno: EntornoC6, empresa, barrera: asyncio.Barrier) -> planes.Cupo:  # type: ignore[no-untyped-def]
    async with sesion_de_empresa(entorno.motores.api, empresa.contexto()) as s:
        await barrera.wait()
        cupo = await planes.cupo_suave(s, ClaveLimite.LIMITE_PRODUCTOS, 0)
        await asyncio.sleep(PAUSA_CARRERA_SEGUNDOS)
    return cupo


@pytest.mark.bd
async def test_dos_cupos_suaves_a_la_vez_nunca_lanzan_y_avisan_una_vez(entorno_c6: EntornoC6) -> None:
    """Las claves nuevas de Gratis para siempre (25-11-2026) son suaves: a la vez en el límite, ninguna lanza ni bloquea, y el
    aviso del mes llega una sola vez a la otra Administradora. Sucursales y usuarios siguen con el bloqueo de fila de arriba."""
    empresa = crear_empresa_c6(entorno_c6.base, limites_propios={"limite_productos": 2}, administradores=2)
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con, con.transaction():
        fijar_contexto(con, empresa_id=empresa.id)
        for codigo in ("A", "B", "C"):
            con.execute("INSERT INTO abasto.producto (empresa_id, codigo) VALUES (%s, %s)", (empresa.id, codigo))
    barrera = asyncio.Barrier(2)
    resultados = await asyncio.gather(
        _contar_cupo_suave(entorno_c6, empresa, barrera), _contar_cupo_suave(entorno_c6, empresa, barrera), return_exceptions=True
    )
    assert all(isinstance(r, planes.Cupo) and (r.limite, r.usado, r.alcanzado) == (2, 3, True) for r in resultados), resultados
    sql = (
        "SELECT count(*) FROM abasto.notificacion WHERE empresa_id = %s AND evento = 'empresa.limite_alcanzado' "
        "AND agrupacion_clave LIKE 'limite:limite_productos:%%'"
    )
    assert contar(entorno_c6.base, sql, empresa.id) == 1
