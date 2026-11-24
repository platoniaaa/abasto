# ruff: noqa: F811 -- las fixtures se importan de otras pruebas y se piden por nombre
"""Con la empresa suspendida, por eliminar o eliminada, lo que no pasa por una sesión tampoco actúa (01 RF-PLAT-080.CA2 y CA8)."""

import asyncio
from pathlib import Path
from typing import Any

import pytest
from cuentas.test_agenda import _agendar, _configurar, _contratar, _libres
from cuentas.test_comprador_digital import encolador  # noqa: F401
from cuentas.test_proveedor_confirma import (  # noqa: F401
    _enviar_por_correo,
    _manana,
    _propuesta_pv1,
    _publica,
    trabajador,
)
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool
from utiles_correo import EncoladorFalso

from abasto_api.autenticacion.contexto import identidad_de_persona
from abasto_api.errores import ErrorAbasto
from abasto_api.trabajos.agenda import mandar_recordatorios

_REACTIVAR = {
    "suspendida": "UPDATE abasto.empresa SET estado = 'activa', motivo_suspension = NULL, motivo_suspension_texto = NULL, "
    "suspendida_en = NULL WHERE id = %(e)s",
    "por_eliminar": "UPDATE abasto.empresa SET estado = 'activa', estado_antes_de_eliminar = NULL, "
    "eliminacion_programada_en = NULL, eliminacion_pedida_en = NULL WHERE id = %(e)s",
}


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-080.CA2")
@pytest.mark.parametrize("estado", sorted(_REACTIVAR))
def test_el_enlace_del_proveedor_no_muestra_ni_cambia_nada(
    cuentas: Any, encolador: EncoladorFalso, trabajador: Any, estado: str
) -> None:
    empresa, cab, uno = _propuesta_pv1(cuentas, "No Activa Uno", "noactiva1@abasto.test")
    token = _enviar_por_correo(cuentas, cab, uno, encolador, trabajador)
    inventado = _publica(cuentas, "consultar", "x" * 45 + "." + "y" * 45)
    cuentas.llevar_empresa_a(empresa, estado)
    antes = len(cuentas.auditoria(empresa))
    correos = len(cuentas.correos())
    for accion, extra in (("consultar", {}), ("confirmar", {"fecha_entrega": _manana()}), ("despachar", {})):
        r = _publica(cuentas, accion, token, **extra)
        assert r.status_code == 404, (accion, r.text)
        assert r.json()["error"]["mensaje"] == inventado.json()["error"]["mensaje"]  # neutro: no dice nada de la empresa
        assert "No Activa" not in r.text and "suspend" not in r.text.lower() and "elimin" not in r.text.lower()
    assert cuentas.fila(
        "SELECT proveedor_confirmada_en, proveedor_despachada_en FROM abasto.orden_compra WHERE id = %(o)s", o=uno["id"]
    ) == (None, None)
    assert (len(cuentas.auditoria(empresa)), len(cuentas.correos())) == (antes, correos)
    cuentas.ejecutar(_REACTIVAR[estado], e=empresa)
    assert _publica(cuentas, "consultar", token).status_code == 200


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-080.CA2")
@pytest.mark.parametrize("estado", ["suspendida", "por_eliminar", "eliminada"])
def test_por_whatsapp_o_teams_nadie_actua_en_su_nombre(cuentas: Any, estado: str) -> None:
    """Las respuestas por canal arman la identidad con `identidad_de_persona`, que exige la empresa activa."""
    ana = cuentas.persona("ana@abasto.test", "Ana")
    a = cuentas.empresa(ana, "Ferretería Canal", plan=None)
    if estado == "eliminada":
        from utiles_auth import llevar_empresa_a_estado  # noqa: PLC0415

        llevar_empresa_a_estado(cuentas._admin, a, "eliminada")
    else:
        cuentas.llevar_empresa_a(a, estado)
    with pytest.raises(ErrorAbasto):
        asyncio.run(_identidad(cuentas, ana, a), loop_factory=asyncio.SelectorEventLoop)


async def _identidad(cuentas: Any, persona: Any, empresa: Any) -> None:
    motor = create_async_engine(
        cuentas.cliente.app.state.motores.api.url.render_as_string(hide_password=False), poolclass=NullPool
    )
    try:
        await identidad_de_persona(motor, persona.usuario_id, empresa)
    finally:
        await motor.dispose()


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-080.CA3")
@pytest.mark.parametrize("estado", sorted(_REACTIVAR))
def test_el_recordatorio_de_la_reunion_espera_a_que_la_empresa_este_activa(cuentas: Any, estado: str, tmp_path: Path) -> None:
    fundador = cuentas.persona("fundador.na@abasto.test", "Fundador", super_admin=True)
    ana = cuentas.persona("ana.na@abasto.test", "Ana")
    a = cuentas.empresa(ana, "Ferretería Agenda NA", plan="prueba")
    _configurar(cuentas, fundador)
    _contratar(cuentas, ana, a)
    reunion = _agendar(cuentas, ana, a, _libres(cuentas, ana, a)[-1]).json()
    cuentas.ejecutar(
        "UPDATE abasto.reunion SET inicia_en = now() + interval '5 hours', termina_en = now() + interval '6 hours', "
        "bloqueo = tstzrange(now() + interval '5 hours', now() + interval '7 hours') WHERE id = %(i)s",
        i=reunion["id"],
    )
    url = cuentas.cliente.app.state.motores.trabajador.url.render_as_string(hide_password=False)

    async def pasada() -> int:
        motor = create_async_engine(url, poolclass=NullPool)
        try:
            return await mandar_recordatorios(motor, "prueba", None)
        finally:
            await motor.dispose()

    marca = "SELECT recordatorio_enviado_en IS NOT NULL FROM abasto.reunion WHERE id = %(i)s"
    cuentas.llevar_empresa_a(a, estado)
    asyncio.run(pasada(), loop_factory=asyncio.SelectorEventLoop)
    assert cuentas.valor(marca, i=reunion["id"]) is False
    cuentas.ejecutar(_REACTIVAR[estado], e=a)
    asyncio.run(pasada(), loop_factory=asyncio.SelectorEventLoop)
    assert cuentas.valor(marca, i=reunion["id"]) is True
