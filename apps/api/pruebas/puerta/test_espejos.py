"""Espejos de Better Auth: usuario, organización y miembro (07 RF-BD-026; Tarea 5 de B1). Los datos son sintéticos."""

import re
from datetime import datetime
from uuid import uuid4

import psycopg
import pytest
from utiles_puerta import (
    INSTANTE_TERMINOS,
    TERMINOS_VIGENTES,
    Conexiones,
    agregar_membresia,
    auditoria_de,
    crear_empresa,
    desactivar_membresia,
    fijar_contexto,
    insertar_usuario_ba,
    usuario_por_auth,
)

from abasto_api.auditoria.acciones import Accion
from abasto_api.ubicaciones import RUTA_MIGRACIONES


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA2", "RF-PLAT-007.CA2")
def test_espejo_usuario_crea_usuario_con_correo_en_minusculas(conexiones: Conexiones) -> None:
    auth_id = insertar_usuario_ba(conexiones.auth, "Ana.Compras@Abasto.TEST", nombre="Ana Compras")
    u = usuario_por_auth(conexiones.admin, auth_id)
    assert (u.correo, u.nombre, u.es_super_admin, u.terminos_version, u.terminos_aceptados_en, u.eliminado_en) == (
        "ana.compras@abasto.test",
        "Ana Compras",
        False,
        TERMINOS_VIGENTES,
        INSTANTE_TERMINOS,
        None,
    )
    assert not hasattr(u, "tiene_2fa")  # T2-1: la columna llega con B10 (C3); el espejo no la escribe


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA2", "RF-PLAT-007.CA2")
def test_aceptar_terminos_al_registrarse_queda_en_auditoria(conexiones: Conexiones) -> None:
    u = usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, "beto@abasto.test"))
    [fila] = auditoria_de(conexiones.admin, "usuario.terminos_aceptados")
    assert (fila.empresa_id, fila.actor_tipo, fila.actor_usuario_id, fila.entidad, fila.entidad_id, fila.canal) == (
        None,
        "usuario",
        u.id,
        "usuario",
        u.id,
        "web",
    )
    assert (fila.despues["id"], fila.despues["terminos_version"]) == (str(u.id), TERMINOS_VIGENTES)
    assert datetime.fromisoformat(fila.despues["terminos_aceptados_en"]) == INSTANTE_TERMINOS


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA2")
def test_usuario_sin_terminos_no_audita(conexiones: Conexiones) -> None:
    auth_id = insertar_usuario_ba(conexiones.auth, "google@abasto.test", terminos_version=None, terminos_aceptados_en=None)
    assert usuario_por_auth(conexiones.admin, auth_id).terminos_version is None
    assert auditoria_de(conexiones.admin, "usuario.terminos_aceptados") == []


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA2", "RF-PLAT-007.CA2")
def test_espejo_no_pisa_terminos_aceptados_por_la_api(conexiones: Conexiones) -> None:
    auth_id = insertar_usuario_ba(conexiones.auth, "carla@abasto.test")
    conexiones.admin.execute(
        "UPDATE abasto.usuario SET terminos_version = '2', terminos_aceptados_en = '2026-12-01T09:00:00-03:00' "
        "WHERE auth_user_id = %s",
        (auth_id,),
    )
    conexiones.auth.execute(
        'UPDATE better_auth."user" SET name = %s, "updatedAt" = now() WHERE id = %s', ("Carla Bodega", auth_id)
    )
    u = usuario_por_auth(conexiones.admin, auth_id)
    assert (u.nombre, u.terminos_version) == ("Carla Bodega", "2")


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA2", "RF-BD-026.CA4")
def test_borrar_user_marca_eliminado_y_desactiva_membresias(conexiones: Conexiones) -> None:
    ana = usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, "ana@abasto.test"))
    beto_auth = insertar_usuario_ba(conexiones.auth, "beto@abasto.test")
    empresa = crear_empresa(conexiones.admin, "Ferretería Prueba Uno SpA", ana.id)
    membresia = agregar_membresia(conexiones.admin, empresa, usuario_por_auth(conexiones.admin, beto_auth).id, "comprador")
    conexiones.admin.execute('DELETE FROM better_auth."user" WHERE id = %s', (beto_auth,))
    assert usuario_por_auth(conexiones.admin, beto_auth).eliminado_en is not None
    assert conexiones.admin.execute(
        "SELECT estado, desactivada_en IS NOT NULL FROM abasto.membresia WHERE id = %s", (membresia,)
    ).fetchone() == ("desactivada", True)
    assert conexiones.admin.execute("SELECT count(*) FROM better_auth.member WHERE id = %s", (str(membresia),)).fetchone() == (0,)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA6", "RF-SEG-009.CA6", "RF-ADM-001.CA2")
@pytest.mark.parametrize("caso", ["web_actualiza", "admin_actualiza", "web_inserta"])
def test_rol_admin_solo_con_el_rol_de_migraciones(conexiones: Conexiones, caso: str) -> None:
    auth_id = insertar_usuario_ba(conexiones.auth, "dani@abasto.test")
    con = conexiones.admin if caso == "admin_actualiza" else conexiones.auth
    sentencia = (
        (
            'INSERT INTO better_auth."user" (id, name, email, "emailVerified", role, "createdAt", "updatedAt") '
            "VALUES (%s, %s, %s, true, %s, now(), now())",
            (uuid4().hex, "Eva", "eva@abasto.test", "admin"),
        )
        if caso == "web_inserta"
        else ('UPDATE better_auth."user" SET role = %s WHERE id = %s', ("admin", auth_id))
    )
    with pytest.raises(psycopg.errors.RaiseException, match="SUPER_ADMIN_SOLO_POR_COMANDO"):
        con.execute(*sentencia)
    assert usuario_por_auth(conexiones.admin, auth_id).es_super_admin is False
    assert conexiones.admin.execute("SELECT count(*) FROM abasto.usuario WHERE correo = 'eva@abasto.test'").fetchone() == (0,)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA3", "RF-SEG-009.CA3")
def test_empresa_creada_por_la_api_tiene_su_organizacion(conexiones: Conexiones) -> None:
    empresa_id = uuid4()
    with conexiones.api.transaction():
        fijar_contexto(conexiones.api, empresa_id=empresa_id)
        conexiones.api.execute(
            "INSERT INTO abasto.empresa (id, nombre_fantasia) VALUES (%s, %s)", (empresa_id, "Ferretería Prueba Uno SpA")
        )
    assert conexiones.admin.execute("SELECT id, slug, name FROM better_auth.organization").fetchall() == [
        (str(empresa_id), str(empresa_id), "Ferretería Prueba Uno SpA")
    ]


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA3")
def test_organizacion_sigue_el_nombre_y_se_borra_al_eliminar(conexiones: Conexiones) -> None:
    ana = usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, "ana@abasto.test"))
    empresa = crear_empresa(conexiones.admin, "Ferretería Prueba Uno SpA", ana.id)
    conexiones.admin.execute("UPDATE abasto.empresa SET nombre_fantasia = 'Ferretería Prueba Dos SpA' WHERE id = %s", (empresa,))
    assert conexiones.admin.execute("SELECT name FROM better_auth.organization WHERE id = %s", (str(empresa),)).fetchone() == (
        "Ferretería Prueba Dos SpA",
    )
    otra = crear_empresa(conexiones.admin, "Repuestos Prueba Tres SpA", ana.id, estado="eliminada")
    assert conexiones.admin.execute("SELECT count(*) FROM better_auth.organization WHERE id = %s", (str(otra),)).fetchone() == (
        0,
    )
    assert conexiones.admin.execute(
        'SELECT count(*) FROM better_auth.member WHERE "organizationId" = %s', (str(otra),)
    ).fetchone() == (0,)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA4", "RF-SEG-009.CA3")
def test_membresia_activa_tiene_su_miembro_y_desactivada_no(conexiones: Conexiones) -> None:
    ana = usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, "ana@abasto.test"))
    beto_auth = insertar_usuario_ba(conexiones.auth, "beto@abasto.test")
    empresa = crear_empresa(conexiones.admin, "Ferretería Prueba Uno SpA", ana.id)
    m = agregar_membresia(conexiones.admin, empresa, usuario_por_auth(conexiones.admin, beto_auth).id, "comprador")
    consulta = 'SELECT id, "organizationId", "userId", role FROM better_auth.member WHERE id = %s'
    assert conexiones.admin.execute(consulta, (str(m),)).fetchall() == [(str(m), str(empresa), beto_auth, "comprador")]
    conexiones.admin.execute("UPDATE abasto.membresia SET rol = 'administrador' WHERE id = %s", (m,))
    assert conexiones.admin.execute(consulta, (str(m),)).fetchall()[0][3] == "administrador"
    desactivar_membresia(conexiones.admin, m)
    assert conexiones.admin.execute(consulta, (str(m),)).fetchall() == []
    conexiones.admin.execute("UPDATE abasto.membresia SET estado = 'activa', desactivada_en = NULL WHERE id = %s", (m,))
    assert len(conexiones.admin.execute(consulta, (str(m),)).fetchall()) == 1
    conexiones.admin.execute("DELETE FROM abasto.membresia WHERE id = %s", (m,))
    assert conexiones.admin.execute(consulta, (str(m),)).fetchall() == []


ACCIONES_DE_LA_PUERTA = {"usuario.terminos_aceptados", "super_admin.inicio_sesion", "sesion.bloqueo_por_intentos"}


@pytest.mark.criterio("RF-BD-007.CA1")
def test_acciones_de_los_disparadores_estan_en_el_catalogo() -> None:
    [revision] = (RUTA_MIGRACIONES / "versions").glob("*_espejos_y_funciones_de_puerta.py")
    assert set(re.findall(r"'([a-z_]+\.[a-z0-9_]+)'", revision.read_text(encoding="utf-8"))) == ACCIONES_DE_LA_PUERTA
    assert ACCIONES_DE_LA_PUERTA <= {a.value for a in Accion}
