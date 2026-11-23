"""`ultima_actividad_en` de la empresa lo fijan las acciones de las personas, sin subir su revisión (Tarea 10 de B1)."""

import pytest

from abasto_api.auditoria.acciones import Accion
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.bd.adaptador import sesion_de_empresa


async def auditar(cuentas, persona, empresa_id, *, rol: str, actor_tipo: str) -> None:
    async with sesion_de_empresa(
        cuentas.motor_api, cuentas.contexto(persona, empresa_id, rol=rol, actor_tipo=actor_tipo)
    ) as sesion:
        await registrar_auditoria(sesion, Accion("usuario.nombre_cambiado"), "usuario", persona.usuario_id, None, None, None)


def con_actividad_de_hace(cuentas, empresa_id, minutos: int):
    cuentas.ejecutar(
        "UPDATE abasto.empresa SET ultima_actividad_en = now() - make_interval(mins => %(m)s) WHERE id = %(e)s",
        m=minutos,
        e=empresa_id,
    )
    return cuentas.fila("SELECT ultima_actividad_en, revision FROM abasto.empresa WHERE id = %(e)s", e=empresa_id)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-013.CA1")
async def test_accion_de_usuario_fija_la_ultima_actividad_sin_subir_la_revision(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    antes, revision = con_actividad_de_hace(cuentas, a, 60)
    await auditar(cuentas, ana, a, rol="administrador", actor_tipo="usuario")
    despues, revision_despues = cuentas.fila("SELECT ultima_actividad_en, revision FROM abasto.empresa WHERE id = %(e)s", e=a)
    assert despues > antes and revision_despues == revision == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-013.CA1")
async def test_ultima_actividad_respeta_la_resolucion(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    antes, _ = con_actividad_de_hace(cuentas, a, 14)  # actividad_resolucion_minutos = 15
    await auditar(cuentas, ana, a, rol="administrador", actor_tipo="usuario")
    assert cuentas.valor("SELECT ultima_actividad_en FROM abasto.empresa WHERE id = %(e)s", e=a) == antes


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-013.CA2")
@pytest.mark.anyio
@pytest.mark.parametrize(
    ("rol", "actor_tipo"), [("sistema", "sistema"), ("administrador", "abastin"), ("soporte_escritura", "super_admin")]
)
async def test_super_admin_sistema_y_abastin_no_cambian_la_ultima_actividad(cuentas, rol: str, actor_tipo: str) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    actor = cuentas.persona("fundador@abasto.test", "Fundador Prueba", super_admin=True) if actor_tipo == "super_admin" else ana
    antes, _ = con_actividad_de_hace(cuentas, a, 60)
    await auditar(cuentas, actor, a, rol=rol, actor_tipo=actor_tipo)
    assert cuentas.valor("SELECT ultima_actividad_en FROM abasto.empresa WHERE id = %(e)s", e=a) == antes
