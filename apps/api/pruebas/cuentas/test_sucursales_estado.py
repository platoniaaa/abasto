"""Desactivar, reactivar y eliminar sucursales (01 RF-PLAT-022)."""

import pytest
from utiles_empresa import (
    auditoria_de,
    cambiar,
    con_revision,
    crear,
    eliminar,
    empresa_con_limite_de_tres,
    error_de,
    listar,
    nueva_sucursal,
)

from abasto_api.sucursales.comprobaciones import COMPROBACIONES_DE_DATOS, COMPROBACIONES_DE_PENDIENTES


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-022.CA1")
def test_desactivar_una_sucursal(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    assert listar(cuentas, ana, a).json()["uso_sucursales"] == 2
    r = cambiar(cuentas, ana, a, s2, {"activa": False})
    assert (r.status_code, r.json()["activa"], r.json()["revision"]) == (200, False, 2)
    assert listar(cuentas, ana, a).json()["uso_sucursales"] == 1  # deja de contar para el límite
    (fila,) = auditoria_de(cuentas, a, "sucursal.desactivada")
    assert (fila.antes["activa"], fila.despues["activa"]) == (True, False)
    assert auditoria_de(cuentas, a, "sucursal.actualizada") == []  # solo cambió el estado
    assert cuentas.fila("SELECT codigo, nombre, eliminado_en FROM abasto.sucursal WHERE id = %(s)s", s=s2) == (
        "S2",
        "Sucursal Dos",
        None,
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-022.CA2")
def test_no_se_desactiva_la_unica_sucursal_activa(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    principal = cuentas.sucursal_principal(a)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    assert cambiar(cuentas, ana, a, s2, {"activa": False}).status_code == 200  # ahora la principal es la única activa
    r = cambiar(cuentas, ana, a, principal, {"activa": False})
    assert (r.status_code, error_de(r)["codigo"], error_de(r)["mensaje"]) == (
        409,
        "SUCURSAL_UNICA",
        "Tu empresa necesita al menos una sucursal activa.",
    )
    assert cuentas.valor("SELECT activa FROM abasto.sucursal WHERE id = %(s)s", s=principal) is True
    assert len(auditoria_de(cuentas, a, "sucursal.desactivada")) == 1  # solo la de S2


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-022.CA3")
def test_no_se_desactiva_la_ultima_sucursal_de_un_encargado(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    cuentas.miembro(a, beto, "encargado_sucursal", [s2])
    cuentas.miembro(a, carla, "encargado_sucursal", [s2])
    r = cambiar(cuentas, ana, a, s2, {"activa": False})
    assert (r.status_code, error_de(r)["codigo"], error_de(r)["mensaje"]) == (
        422,
        "ENCARGADO_SIN_SUCURSAL",
        "Antes asigna otra sucursal a: Beto Prueba, Carla Prueba.",
    )
    assert cuentas.valor("SELECT activa FROM abasto.sucursal WHERE id = %(s)s", s=s2) is True


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-022.CA3")
def test_un_encargado_con_otra_sucursal_activa_o_desactivado_no_bloquea(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    principal = cuentas.sucursal_principal(a)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    cuentas.miembro(a, beto, "encargado_sucursal", [s2, principal])
    cuentas.miembro(a, carla, "encargado_sucursal", [s2], estado="desactivada")
    assert cambiar(cuentas, ana, a, s2, {"activa": False}).status_code == 200


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-022.CA6")
def test_reactivar_una_sucursal(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    assert cambiar(cuentas, ana, a, s2, {"activa": False}).status_code == 200
    r = cambiar(cuentas, ana, a, s2, {"activa": True})
    assert (r.status_code, r.json()["activa"], r.json()["revision"]) == (200, True, 3)
    (fila,) = auditoria_de(cuentas, a, "sucursal.reactivada")
    assert (fila.antes["activa"], fila.despues["activa"]) == (False, True)
    assert listar(cuentas, ana, a).json()["uso_sucursales"] == 2


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-022.CA6")
def test_reactivar_choca_con_el_limite(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    nueva_sucursal(cuentas, ana, a, "S3", "Sucursal Tres")
    assert cambiar(cuentas, ana, a, s2, {"activa": False}).status_code == 200
    nueva_sucursal(cuentas, ana, a, "S4", "Sucursal Cuatro")  # 3 activas de 3
    r = cambiar(cuentas, ana, a, s2, {"activa": True})
    assert (r.status_code, error_de(r)["codigo"], error_de(r)["detalle"]) == (
        409,
        "LIMITE_PLAN_EXCEDIDO",
        {"clave": "limite_sucursales", "limite": 3, "uso": 3},
    )
    assert cuentas.valor("SELECT activa FROM abasto.sucursal WHERE id = %(s)s", s=s2) is False
    assert auditoria_de(cuentas, a, "sucursal.reactivada") == []


@pytest.mark.bd
def test_repetir_el_estado_no_escribe_ni_audita(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    r = cambiar(cuentas, ana, a, s2, {"activa": True})  # ya estaba activa
    assert (r.status_code, r.json()["revision"]) == (200, 1)
    assert auditoria_de(cuentas, a, "sucursal.reactivada") == []
    assert cambiar(cuentas, ana, a, s2, {"activa": False}).status_code == 200
    r = cambiar(cuentas, ana, a, s2, {"activa": False})  # ya estaba inactiva
    assert (r.status_code, r.json()["revision"]) == (200, 2)
    assert len(auditoria_de(cuentas, a, "sucursal.desactivada")) == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-022.CA7")
def test_eliminar_una_sucursal_sin_datos(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    principal = cuentas.sucursal_principal(a)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    r = eliminar(cuentas, ana, a, s2)
    assert r.status_code == 200 and set(r.json()) == {"id", "eliminada_en"} and r.json()["id"] == str(s2)
    assert cuentas.valor("SELECT eliminado_en IS NOT NULL FROM abasto.sucursal WHERE id = %(s)s", s=s2) is True
    (fila,) = auditoria_de(cuentas, a, "sucursal.eliminada")
    assert (fila.entidad, fila.entidad_id) == ("sucursal", s2)
    lista = listar(cuentas, ana, a).json()
    assert [f["id"] for f in lista["datos"]] == [str(principal)] and lista["uso_sucursales"] == 1
    assert cuentas.cliente.get(f"/api/v1/sucursales/{s2}", headers=cuentas.cabeceras(ana, a, con_clave=False)).status_code == 404


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-022.CA8")
def test_no_se_elimina_una_sucursal_con_datos(cuentas, monkeypatch) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")

    async def con_datos(sesion, sucursal_id) -> bool:
        return True

    monkeypatch.setitem(COMPROBACIONES_DE_DATOS, "prueba", con_datos)
    r = eliminar(cuentas, ana, a, s2)
    assert (r.status_code, error_de(r)["codigo"], error_de(r)["mensaje"]) == (
        409,
        "SUCURSAL_CON_DATOS",
        "Esta sucursal tiene datos: puedes desactivarla.",
    )
    assert cuentas.valor("SELECT eliminado_en FROM abasto.sucursal WHERE id = %(s)s", s=s2) is None
    assert auditoria_de(cuentas, a, "sucursal.eliminada") == []


@pytest.mark.bd
def test_eliminar_respeta_la_unica_y_a_los_encargados(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    principal = cuentas.sucursal_principal(a)
    r = eliminar(cuentas, ana, a, principal)
    assert (r.status_code, error_de(r)["codigo"]) == (409, "SUCURSAL_UNICA")
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, "encargado_sucursal", [s2])
    r = eliminar(cuentas, ana, a, s2)
    assert (r.status_code, error_de(r)["codigo"], error_de(r)["mensaje"]) == (
        422,
        "ENCARGADO_SIN_SUCURSAL",
        "Antes asigna otra sucursal a: Beto Prueba.",
    )
    assert cuentas.valor("SELECT count(*) FROM abasto.sucursal WHERE empresa_id = %(e)s AND eliminado_en IS NOT NULL", e=a) == 0


@pytest.mark.bd
def test_eliminar_exige_if_match_y_clave_y_compara_la_revision(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    ruta = f"/api/v1/sucursales/{s2}/eliminar"
    sin_revision = cuentas.cliente.post(ruta, headers=cuentas.cabeceras(ana, a))
    assert (sin_revision.status_code, error_de(sin_revision)["codigo"]) == (428, "REVISION_REQUERIDA")
    sin_clave = cuentas.cliente.post(ruta, headers=con_revision(cuentas.cabeceras(ana, a, con_clave=False), 1))
    assert (sin_clave.status_code, error_de(sin_clave)["codigo"]) == (428, "IDEMPOTENCIA_REQUERIDA")
    vieja = eliminar(cuentas, ana, a, s2, revision=9)
    assert (vieja.status_code, error_de(vieja)["codigo"], error_de(vieja)["detalle"]) == (
        412,
        "REVISION_DESACTUALIZADA",
        {"revision_actual": 1},
    )
    assert cuentas.valor("SELECT eliminado_en FROM abasto.sucursal WHERE id = %(s)s", s=s2) is None


@pytest.mark.bd
def test_el_codigo_de_una_sucursal_eliminada_se_puede_usar_de_nuevo(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    assert eliminar(cuentas, ana, a, s2).status_code == 200
    r = crear(cuentas, ana, a, codigo="s2", nombre="SUCURSAL DOS")
    assert r.status_code == 201 and r.json()["id"] != str(s2)


@pytest.mark.bd
def test_gancho_de_pendientes_para_los_bloques_siguientes(cuentas, monkeypatch) -> None:
    """El CA4 de RF-PLAT-022 es de B4 a B6; aquí solo se prueba que el registro se consulta y arma el error."""
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")

    async def pendientes(sesion, sucursal_id) -> dict[str, list[str]]:
        return {"ordenes_compra": ["OC-0001"], "traslados": ["TR-0002"]}

    monkeypatch.setitem(COMPROBACIONES_DE_PENDIENTES, "prueba", pendientes)
    r = cambiar(cuentas, ana, a, s2, {"activa": False})
    e = error_de(r)
    assert (r.status_code, e["codigo"], e["detalle"]) == (
        409,
        "SUCURSAL_CON_PENDIENTES",
        {"ordenes_compra": ["OC-0001"], "traslados": ["TR-0002"]},
    )
    assert e["mensaje"] == (
        "Esta sucursal tiene documentos pendientes: OC-0001, TR-0002. Recíbelos o ciérralos antes de desactivar la sucursal."
    )
    assert cuentas.valor("SELECT activa FROM abasto.sucursal WHERE id = %(s)s", s=s2) is True


@pytest.mark.bd
def test_la_revision_se_comprueba_antes_que_el_estado(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    principal = cuentas.sucursal_principal(a)  # la única sucursal activa
    vieja = cambiar(cuentas, ana, a, principal, {"activa": False}, revision=7)
    assert (vieja.status_code, error_de(vieja)["codigo"]) == (412, "REVISION_DESACTUALIZADA")
    vigente = cambiar(cuentas, ana, a, principal, {"activa": False})
    assert (vigente.status_code, error_de(vigente)["codigo"]) == (409, "SUCURSAL_UNICA")
