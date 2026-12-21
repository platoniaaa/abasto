"""La reautenticación al dar o quitar el rol Administrador (Tarea 12 de B1; 06 RF-SEG-012.CA1; D15)."""

from datetime import timedelta

import pytest
from cuentas.utiles_equipo import (
    activar,
    admin_y_empresa,
    cambiar,
    con_limite_usuarios,
    error,
    invitar,
    membresia_de,
    trabajos_de_correo,
)

VENCIDAS = [timedelta(minutes=11), None]  # reautenticacion_vigencia_minutos = 10


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-033.CA2", "RF-SEG-012.CA1")
@pytest.mark.parametrize("hace", VENCIDAS)
def test_dar_rol_administrador_exige_reautenticacion(cuentas, hace) -> None:
    ana, a = admin_y_empresa(cuentas)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, "comprador")
    m = membresia_de(cuentas, a, beto)
    r = cambiar(cuentas, ana, a, m, {"rol": "administrador"}, reautenticado_hace=hace)
    assert error(r) == (403, "REAUTENTICACION_REQUERIDA")
    assert tuple(cuentas.fila("SELECT rol, revision FROM abasto.membresia WHERE id = %(m)s", m=m)) == ("comprador", 1)
    assert [f for f in cuentas.auditoria(a) if f.accion == "membresia.rol_cambiado"] == []
    r = cambiar(cuentas, ana, a, m, {"rol": "administrador"}, reautenticado_hace=timedelta(minutes=9))
    assert (r.status_code, r.json()["rol"]) == (200, "administrador")
    [fila] = [f for f in cuentas.auditoria(a) if f.accion == "membresia.rol_cambiado"]
    assert set(fila.detalle) >= {"reautenticado_en"}
    assert len(fila.detalle["reautenticado_en"]) == 25
    assert fila.detalle["reautenticado_en"][-6:] in ("-03:00", "-04:00")  # Santiago, con segundos


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-033.CA2", "RF-SEG-012.CA1")
def test_quitar_rol_administrador_exige_reautenticacion(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    con_limite_usuarios(cuentas, a, 5)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, "administrador")
    m = membresia_de(cuentas, a, beto)
    assert error(cambiar(cuentas, ana, a, m, {"rol": "comprador"}, reautenticado_hace=timedelta(minutes=11))) == (
        403,
        "REAUTENTICACION_REQUERIDA",
    )
    assert cuentas.valor("SELECT rol FROM abasto.membresia WHERE id = %(m)s", m=m) == "administrador"
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos")
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    cuentas.miembro(a, carla, "encargado_sucursal", [cuentas.sucursal_principal(a)])
    r = cambiar(
        cuentas, ana, a, membresia_de(cuentas, a, carla), {"sucursal_ids": [str(s2)]}, reautenticado_hace=timedelta(minutes=11)
    )
    assert r.status_code == 200  # cambiar sucursales no la pide


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA1", "RF-SEG-012.CA1")
@pytest.mark.parametrize("hace", VENCIDAS)
def test_invitar_como_administrador_exige_reautenticacion(cuentas, hace) -> None:
    ana, a = admin_y_empresa(cuentas)
    assert error(invitar(cuentas, ana, a, rol="administrador", reautenticado_hace=hace)) == (403, "REAUTENTICACION_REQUERIDA")
    assert (cuentas.valor("SELECT count(*) FROM abasto.invitacion"), trabajos_de_correo(cuentas)) == (0, [])
    assert invitar(cuentas, ana, a, rol="comprador", reautenticado_hace=hace).status_code == 201


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-034.CA4", "RF-SEG-012.CA1")
def test_reactivar_un_administrador_exige_reautenticacion(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, "administrador", estado="desactivada")
    m = membresia_de(cuentas, a, beto)
    assert error(activar(cuentas, ana, a, m, reautenticado_hace=timedelta(minutes=11))) == (403, "REAUTENTICACION_REQUERIDA")
    assert cuentas.valor("SELECT estado FROM abasto.membresia WHERE id = %(m)s", m=m) == "desactivada"
    assert activar(cuentas, ana, a, m).status_code == 200


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-012.CA1")
def test_baja_de_la_cuenta_exige_reautenticacion(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    r = cuentas.cliente.post(
        "/api/v1/usuarios/yo/eliminar", headers=cuentas.cabeceras(ana, reautenticado_hace=timedelta(minutes=11))
    )
    assert error(r) == (403, "REAUTENTICACION_REQUERIDA")
    assert cuentas.valor("SELECT eliminado_en FROM abasto.usuario WHERE id = %(u)s", u=ana.usuario_id) is None


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-012.CA1")
def test_con_segunda_clave_activa_dar_rol_administrador_pide_el_codigo(cuentas) -> None:
    """B10: quien tiene la segunda clave encendida confirma el cambio de rol con el código de su app, no con la contraseña."""
    ana, a = admin_y_empresa(cuentas)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, "comprador")
    m = membresia_de(cuentas, a, beto)
    cuentas.ejecutar('UPDATE better_auth."user" SET "twoFactorEnabled" = true WHERE id = %(u)s', u=ana.auth_user_id)
    # Sin el código en esta sesión ni siquiera entra (revisión 12-12-2026 #12: quien la activó, la pone).
    r = cambiar(cuentas, ana, a, m, {"rol": "administrador"}, reautenticado_hace=timedelta(minutes=1))
    assert error(r) == (403, "SEGUNDO_FACTOR_REQUERIDO")
    # Con el código de hace rato y la contraseña recién escrita, el cambio de rol pide el código de nuevo.
    r = cambiar(
        cuentas,
        ana,
        a,
        m,
        {"rol": "administrador"},
        reautenticado_hace=timedelta(minutes=1),
        segundo_factor_hace=timedelta(minutes=30),
    )
    assert error(r) == (403, "REAUTENTICACION_REQUERIDA") and r.json()["error"]["detalle"] == {"metodo": "codigo"}
    assert cuentas.valor("SELECT rol FROM abasto.membresia WHERE id = %(m)s", m=m) == "comprador"
    r = cambiar(cuentas, ana, a, m, {"rol": "administrador"}, reautenticado_hace=None, segundo_factor_hace=timedelta(minutes=1))
    assert (r.status_code, r.json()["rol"]) == (200, "administrador")
    [fila] = [f for f in cuentas.auditoria(a) if f.accion == "membresia.rol_cambiado"]
    assert set(fila.detalle) >= {"reautenticado_en"}
