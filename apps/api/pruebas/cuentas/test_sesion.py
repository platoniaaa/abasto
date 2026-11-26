"""`GET /api/v1/sesion` y `POST /api/v1/sesion/empresa_activa` (Tarea 10 de B1; 01 RF-PLAT-012, 07 RF-API-008)."""

from datetime import timedelta
from typing import Any

import pytest

from abasto_api.cuentas.sesion import clave_alfabetica

FUNCIONES_GRATIS = {
    "red_multisucursal": False,
    "abastin_permanente": True,
    "conectores": False,
    "canales_mensajeria": False,
    "cobro_en_linea": False,
    "portal_b2b": False,
    "onboarding_conversacional": True,
    "envio_pedidos_proveedor": False,
    "avisos_externos": False,
}


TEXTO_SUCURSALES = "Ya tienes todas las sucursales de tu plan. Para agregar otra, cambia de plan."


def sesion(cuentas, persona, empresa_id=None, **opciones) -> Any:
    return cuentas.cliente.get("/api/v1/sesion", headers=cuentas.cabeceras(persona, empresa_id, **opciones))


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-012.CA1")
def test_sesion_de_usuario_sin_empresa(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    r = sesion(cuentas, ana)
    assert r.status_code == 200
    assert r.json() == {
        "usuario": {
            "id": str(ana.usuario_id),
            "correo": "ana@abasto.test",
            "nombre": "Ana Prueba",
            "es_super_admin": False,
            "revision": 1,
        },
        "empresa_activa": None,
        "empresa_sugerida_id": None,
        "empresa_no_disponible": None,
        "empresas": [],
        "terminos_pendientes": False,
        "terminos_version_vigente": "1",
        "requiere_reautenticacion": False,
    }


# Atada a la cabeza: los valores sembrados de Gratis cambiaron a propósito (Gratis para siempre, 25-11-2026).
@pytest.mark.cabeza_propia
@pytest.mark.bd
@pytest.mark.criterio("RF-API-008.CA3")
def test_sesion_con_empresa_activa_trae_c6(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    activa = sesion(cuentas, ana, a).json()["empresa_activa"]
    assert activa == {
        "id": str(a),
        "nombre_fantasia": "Ferretería Prueba Uno SpA",
        "estado": "activa",
        "rol": "administrador",
        "sucursal_ids": [str(cuentas.sucursal_principal(a))],
        "plan_codigo": "gratis",
        "funciones": FUNCIONES_GRATIS,
        "limites": {"limite_sucursales": 1, "limite_usuarios": 2, "limite_productos": 5000},
        "uso": {"limite_sucursales": 1, "limite_usuarios": 1, "limite_productos": 0},
        "prueba_vence_en": None,
        "prueba_vencida": False,
        "cupos": [
            {"clave": "limite_sucursales", "limite": 1, "usado": 1, "alcanzado": True, "texto": TEXTO_SUCURSALES},
            {"clave": "limite_usuarios", "limite": 2, "usado": 1, "alcanzado": False, "texto": None},
            {"clave": "limite_productos", "limite": 5000, "usado": 0, "alcanzado": False, "texto": None},
            {"clave": "limite_proveedores", "limite": 10, "usado": 0, "alcanzado": False, "texto": None},
            {"clave": "limite_cargas_mes", "limite": 4, "usado": 0, "alcanzado": False, "texto": None},
            {"clave": "limite_mensajes_abastin_mes", "limite": 100, "usado": 0, "alcanzado": False, "texto": None},
            {"clave": "historial_meses", "limite": 3, "usado": 0, "alcanzado": False, "texto": None},
        ],
    }
    cuentas.ejecutar(
        "UPDATE abasto.plan_asignado SET limites_propios = '{\"limite_sucursales\": 3}' "
        "WHERE empresa_id = %(e)s AND hasta IS NULL",
        e=a,
    )
    assert sesion(cuentas, ana, a).json()["empresa_activa"]["limites"]["limite_sucursales"] == 3


@pytest.mark.bd
@pytest.mark.criterio("RF-API-008.CA3")
def test_sesion_del_encargado_solo_sus_sucursales(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos")
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, "encargado_sucursal", [s2])
    activa = sesion(cuentas, beto, a).json()["empresa_activa"]
    assert (activa["rol"], activa["sucursal_ids"]) == ("encargado_sucursal", [str(s2)])


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-012.CA1")
def test_empresa_sugerida_es_la_ultima_usada_o_la_primera_alfabetica(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    dario = cuentas.persona("dario@abasto.test", "Darío Prueba")
    b = cuentas.empresa(ana, "Bodega Prueba SpA")  # el registro fija usuario.ultima_empresa_id = b
    a = cuentas.empresa(carla, "Árbol Prueba SpA")
    cuentas.miembro(a, ana, "comprador")
    c = cuentas.empresa(dario, "Comercial Prueba SpA")
    cuentas.miembro(c, ana, "comprador", estado="desactivada")
    s = sesion(cuentas, ana).json()
    assert [(e["nombre_fantasia"], e["rol"]) for e in s["empresas"]] == [
        ("Árbol Prueba SpA", "comprador"),
        ("Bodega Prueba SpA", "administrador"),
    ]
    assert s["empresa_sugerida_id"] == str(b)
    cuentas.ejecutar("UPDATE abasto.usuario SET ultima_empresa_id = %(c)s WHERE id = %(u)s", c=c, u=ana.usuario_id)
    assert sesion(cuentas, ana).json()["empresa_sugerida_id"] == str(a)  # c ya no está activa para ella


@pytest.mark.criterio("RF-PLAT-004.CA6", "RF-API-008.CA3")
@pytest.mark.bd
def test_sesion_con_membresia_desactivada_o_empresa_suspendida(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    c = cuentas.empresa(carla, "Comercial Prueba SpA")
    cuentas.miembro(c, ana, "comprador", estado="desactivada")
    s = sesion(cuentas, ana, c).json()
    assert (s["empresa_activa"], s["empresa_no_disponible"]) == (None, {"empresa_id": str(c), "motivo": "membresia_desactivada"})
    cuentas.ejecutar(
        "UPDATE abasto.empresa SET estado = 'suspendida', motivo_suspension = 'falta_de_pago', suspendida_en = now() "
        "WHERE id = %(c)s",
        c=c,
    )
    r = sesion(cuentas, carla, c)
    assert (r.status_code, r.json()["empresa_activa"]["estado"]) == (200, "suspendida")


@pytest.mark.criterio("RF-PLAT-008.CA1")
@pytest.mark.bd
@pytest.mark.parametrize(("hace", "requiere"), [(timedelta(minutes=9), False), (timedelta(minutes=11), True), (None, True)])
def test_requiere_reautenticacion(cuentas, hace, requiere: bool) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    assert sesion(cuentas, ana, reautenticado_hace=hace).json()["requiere_reautenticacion"] is requiere


@pytest.mark.criterio("RF-PLAT-008.CA1", "RF-SEG-012.CA2")
@pytest.mark.bd
def test_con_la_segunda_clave_activa_requiere_el_codigo(cuentas) -> None:
    """La misma regla que la API aplica (B10): quien tiene la 2FA activa no se reautentica con la contraseña sola."""
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    cuentas.ejecutar('UPDATE better_auth."user" SET "twoFactorEnabled" = true WHERE id = %(u)s', u=ana.auth_user_id)
    assert sesion(cuentas, ana).json()["requiere_reautenticacion"] is True
    con_codigo = sesion(cuentas, ana, segundo_factor_hace=timedelta(minutes=1)).json()
    assert con_codigo["requiere_reautenticacion"] is False
    assert sesion(cuentas, ana, segundo_factor_hace=timedelta(minutes=11)).json()["requiere_reautenticacion"] is True


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-012.CA2")
def test_cambiar_empresa_activa_guarda_la_ultima_empresa(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    cuentas.empresa(ana, "Bodega Prueba SpA")
    a = cuentas.empresa(carla, "Árbol Prueba SpA")
    cuentas.miembro(a, ana, "comprador")
    r = cuentas.cliente.post("/api/v1/sesion/empresa_activa", headers=cuentas.cabeceras(ana, a, con_clave=False))
    assert (r.status_code, r.json()["empresa_activa"]["id"], r.json()["empresa_activa"]["rol"]) == (200, str(a), "comprador")
    assert cuentas.valor("SELECT ultima_empresa_id FROM abasto.usuario WHERE id = %(u)s", u=ana.usuario_id) == a
    assert sesion(cuentas, ana, a).json()["empresa_activa"]["nombre_fantasia"] == "Árbol Prueba SpA"


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-012.CA2")
def test_empresa_activa_sin_membresia_no_cambia_nada(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    a = cuentas.empresa(carla, "Árbol Prueba SpA")
    r = cuentas.cliente.post("/api/v1/sesion/empresa_activa", headers=cuentas.cabeceras(ana, a, con_clave=False))
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "SIN_EMPRESA_ACTIVA")
    assert cuentas.valor("SELECT ultima_empresa_id FROM abasto.usuario WHERE id = %(u)s", u=ana.usuario_id) is None


@pytest.mark.criterio("RF-PLAT-012.CA1")
def test_clave_alfabetica() -> None:
    assert sorted(["Bodega Prueba SpA", "árbol Prueba SpA", "Ñandú Prueba SpA"], key=clave_alfabetica) == [
        "árbol Prueba SpA",
        "Bodega Prueba SpA",
        "Ñandú Prueba SpA",
    ]
