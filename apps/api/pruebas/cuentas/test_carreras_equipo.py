"""Carreras de equipo: el último Administrador y las invitaciones al mismo correo (Tarea 12 de B1; RNF-PLAT-002.CA2)."""

import asyncio
from datetime import UTC, datetime
from uuid import UUID

import pytest
from cuentas.utiles_equipo import admin_y_empresa, con_limite_usuarios, membresia_de

from abasto_api.bd.adaptador import sesion_de_empresa
from abasto_api.equipo import invitaciones, membresias
from abasto_api.equipo.reautenticacion import Reautenticacion
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.errores.catalogo import MENSAJE_POR_DEFECTO
from abasto_api.esquemas.equipo import CambiarMembresia, CrearInvitacion


async def _a_la_vez(cuentas, monkeypatch, operacion) -> tuple[list[str], UUID]:
    ana, a = admin_y_empresa(cuentas)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, "administrador")
    m_ana, m_beto = membresia_de(cuentas, a, ana), membresia_de(cuentas, a, beto)
    barrera = asyncio.Barrier(2)
    original = membresias._bloquear_administradores

    async def bloquear_tras_la_barrera(sesion):
        await barrera.wait()
        return await original(sesion)

    monkeypatch.setattr(membresias, "_bloquear_administradores", bloquear_tras_la_barrera)

    async def uno(quien, objetivo) -> str:
        try:
            async with sesion_de_empresa(
                cuentas.motor_api, cuentas.contexto(quien, a, rol="administrador", actor_tipo="usuario")
            ) as sesion:
                await operacion(sesion, objetivo)
            return "hecho"
        except ErrorAbasto as error:
            return error.codigo.value

    return sorted(await asyncio.gather(uno(ana, m_beto), uno(beto, m_ana))), a


@pytest.mark.bd
@pytest.mark.criterio("RNF-PLAT-002.CA2", "RF-PLAT-034.CA3")
async def test_dos_administradores_se_desactivan_a_la_vez(cuentas, monkeypatch) -> None:
    resultados, a = await _a_la_vez(cuentas, monkeypatch, lambda s, m: membresias.desactivar_membresia(s, m, 1))
    assert resultados == ["ULTIMO_ADMINISTRADOR", "hecho"]
    assert (
        cuentas.valor(
            "SELECT count(*) FROM abasto.membresia WHERE empresa_id = %(a)s AND rol = 'administrador' AND estado = 'activa'", a=a
        )
        == 1
    )
    assert MENSAJE_POR_DEFECTO[CodigoError.ULTIMO_ADMINISTRADOR] == "Tu empresa necesita al menos un Administrador activo."


@pytest.mark.bd
@pytest.mark.criterio("RNF-PLAT-002.CA2", "RF-PLAT-033.CA4")
async def test_dos_administradores_se_quitan_el_rol_a_la_vez(cuentas, monkeypatch) -> None:
    vigente = Reautenticacion(vigente=True, en=datetime.now(UTC))

    def cambio(s, m):
        return membresias.cambiar_membresia(s, m, 1, CambiarMembresia(rol="comprador"), vigente)

    resultados, a = await _a_la_vez(cuentas, monkeypatch, cambio)
    assert resultados == ["ULTIMO_ADMINISTRADOR", "hecho"]
    assert (
        cuentas.valor(
            "SELECT count(*) FROM abasto.membresia WHERE empresa_id = %(a)s AND rol = 'administrador' AND estado = 'activa'", a=a
        )
        == 1
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA4")
async def test_dos_invitaciones_al_mismo_correo_a_la_vez(cuentas, monkeypatch) -> None:
    ana, a = admin_y_empresa(cuentas)
    con_limite_usuarios(cuentas, a, 10)
    barrera = asyncio.Barrier(2)
    original = invitaciones.verificar_cupo

    async def cupo_tras_la_barrera(*args, **kwargs):
        await barrera.wait()
        return await original(*args, **kwargs)

    monkeypatch.setattr(invitaciones, "verificar_cupo", cupo_tras_la_barrera)
    vigente = Reautenticacion(vigente=True, en=datetime.now(UTC))

    async def uno() -> str:
        try:
            async with sesion_de_empresa(
                cuentas.motor_api, cuentas.contexto(ana, a, rol="administrador", actor_tipo="usuario")
            ) as sesion:
                await invitaciones.crear_invitacion(
                    sesion, CrearInvitacion(correo="beto@abasto.test", rol="comprador"), vigente, lambda: None
                )
            return "creada"
        except ErrorAbasto as error:
            return error.codigo.value

    assert sorted(await asyncio.gather(uno(), uno())) == ["INVITACION_PENDIENTE_EXISTE", "creada"]
    assert cuentas.valor("SELECT count(*) FROM abasto.invitacion WHERE correo = 'beto@abasto.test'") == 1
