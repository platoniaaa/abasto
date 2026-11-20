"""Auditoría de las cuentas de Google y Microsoft (`app.registrar_proveedor_vinculado`, decisión del fundador del 20-11-2026).

Los datos son sintéticos.
"""

from typing import Any
from uuid import uuid4

import psycopg
import pytest
from utiles_puerta import Conexiones, auditoria_de, insertar_usuario_ba, usuario_por_auth

from abasto_api.auditoria.acciones import Accion


def _cuenta(auth: psycopg.Connection[Any], auth_user_id: str, proveedor: str) -> None:
    auth.execute(
        'INSERT INTO better_auth.account (id, "accountId", "providerId", "userId", "createdAt", "updatedAt") '
        "VALUES (%s, %s, %s, %s, now(), now())",
        (uuid4().hex, uuid4().hex, proveedor, auth_user_id),
    )


@pytest.mark.bd
def test_cuenta_nueva_con_google_queda_en_auditoria(conexiones: Conexiones) -> None:
    auth_id = insertar_usuario_ba(conexiones.auth, "nueva.google@abasto.test", terminos_version=None, terminos_aceptados_en=None)
    _cuenta(conexiones.auth, auth_id, "google")
    u = usuario_por_auth(conexiones.admin, auth_id)
    [fila] = auditoria_de(conexiones.admin, Accion.USUARIO_PROVEEDOR_VINCULADO)
    assert (fila.empresa_id, fila.actor_tipo, fila.actor_usuario_id, fila.entidad_id, fila.canal) == (
        None,
        "usuario",
        u.id,
        u.id,
        "web",
    )
    assert fila.detalle == {"proveedor": "google", "cuenta": "nueva"}


@pytest.mark.bd
def test_vincular_microsoft_a_una_cuenta_con_contrasena_dice_existente(conexiones: Conexiones) -> None:
    auth_id = insertar_usuario_ba(conexiones.auth, "con.clave@abasto.test")
    _cuenta(conexiones.auth, auth_id, "credential")
    assert auditoria_de(conexiones.admin, Accion.USUARIO_PROVEEDOR_VINCULADO) == []
    _cuenta(conexiones.auth, auth_id, "microsoft")
    [fila] = auditoria_de(conexiones.admin, Accion.USUARIO_PROVEEDOR_VINCULADO)
    assert fila.detalle == {"proveedor": "microsoft", "cuenta": "existente"}


@pytest.mark.bd
def test_vinculo_sin_usuario_vigente_igual_queda_en_auditoria(conexiones: Conexiones) -> None:
    auth_id = insertar_usuario_ba(conexiones.auth, "eliminada.google@abasto.test")
    u = usuario_por_auth(conexiones.admin, auth_id)
    conexiones.admin.execute("UPDATE abasto.usuario SET eliminado_en = now() WHERE id = %s", (u.id,))
    _cuenta(conexiones.auth, auth_id, "google")
    [fila] = auditoria_de(conexiones.admin, Accion.USUARIO_PROVEEDOR_VINCULADO)
    assert (fila.actor_tipo, fila.actor_usuario_id, fila.entidad_id) == ("sistema", None, None)
    assert fila.detalle == {"proveedor": "google", "auth_user_id": auth_id, "sin_usuario": True}


@pytest.mark.bd
def test_el_disparador_no_se_puede_llamar_directo(conexiones: Conexiones) -> None:
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        conexiones.api.execute("SELECT app.registrar_proveedor_vinculado()")
