"""La revisión del usuario y la última actividad de la empresa (Tarea 10 de B1; D43)."""

from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest


def insertar_usuario_ba(conexion: psycopg.Connection[Any], correo: str, nombre: str) -> str:
    """Una cuenta de Better Auth, con la conexión `postgres` (solo prepara filas); el espejo crea `abasto.usuario`."""
    auth_id = uuid4().hex
    conexion.execute(
        'INSERT INTO better_auth."user" (id, name, email, "emailVerified", "createdAt", "updatedAt") '
        "VALUES (%s, %s, %s, true, now(), now())",
        (auth_id, nombre, correo),
    )
    return auth_id


def insertar_empresa(conexion: psycopg.Connection[Any], nombre: str) -> UUID:
    """Una empresa `activa`, con la conexión `postgres` (solo prepara filas)."""
    empresa_id = uuid4()
    with conexion.transaction():
        conexion.execute(
            "SELECT app.fijar_contexto(%s::uuid, NULL, 'sistema', 'todas', NULL, false, 'sistema', %s)",
            (empresa_id, str(uuid4())),
        )
        conexion.execute("INSERT INTO abasto.empresa (id, nombre_fantasia) VALUES (%s, %s)", (empresa_id, nombre))
    return empresa_id


@pytest.mark.criterio("RF-PLAT-006.CA2")
@pytest.mark.bd
def test_revision_del_usuario_sube_solo_con_nombre_o_correo(conexion_desechable) -> None:
    auth_id = insertar_usuario_ba(conexion_desechable, "ana@abasto.test", "Ana Prueba")  # el espejo crea abasto.usuario

    def leer() -> int:
        fila = conexion_desechable.execute("SELECT revision FROM abasto.usuario WHERE auth_user_id = %s", (auth_id,)).fetchone()
        assert fila is not None
        return int(fila[0])

    assert leer() == 1
    conexion_desechable.execute("UPDATE abasto.usuario SET ultimo_acceso_en = now() WHERE auth_user_id = %s", (auth_id,))
    assert leer() == 1
    conexion_desechable.execute('UPDATE better_auth."user" SET name = %s WHERE id = %s', ("Ana María", auth_id))
    assert leer() == 2


@pytest.mark.criterio("RF-PLAT-013.CA1")
@pytest.mark.bd
def test_empresa_no_sube_la_revision_por_la_ultima_actividad(conexion_desechable) -> None:
    empresa_id = insertar_empresa(conexion_desechable, "Ferretería Prueba Uno SpA")

    def leer() -> tuple[int, Any]:
        fila = conexion_desechable.execute(
            "SELECT revision, actualizado_en FROM abasto.empresa WHERE id = %s", (empresa_id,)
        ).fetchone()
        assert fila is not None
        return (int(fila[0]), fila[1])

    revision, actualizado_en = leer()
    conexion_desechable.execute(
        "UPDATE abasto.empresa SET ultima_actividad_en = now() + interval '1 second' WHERE id = %s", (empresa_id,)
    )
    assert leer() == (revision, actualizado_en)
    conexion_desechable.execute(
        "UPDATE abasto.empresa SET nombre_fantasia = %s WHERE id = %s", ("Ferretería Prueba Dos SpA", empresa_id)
    )
    assert leer()[0] == revision + 1
