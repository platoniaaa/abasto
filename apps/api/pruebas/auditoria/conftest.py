"""Fixtures de auditoría, avisos, idempotencia y envíos de correo (Tarea 4 de B1). Los datos son sintéticos."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import psycopg
import pytest
from datos.minimos import EmpresaMinima, sembrar_empresa_minima, sembrar_super_admin
from utiles_bd import UrlsBase


@dataclass(frozen=True)
class EmpresasAB:
    """Dos empresas sembradas y el super-admin."""

    a: EmpresaMinima
    b: EmpresaMinima
    super_admin_id: UUID


@pytest.fixture
def empresas_ab(conexion_desechable: psycopg.Connection[Any]) -> EmpresasAB:
    """ "Ferretería Prueba Uno SpA" (Ana y Bruno), "Ferretería Prueba Dos SpA" (Carla y Diego) y el super-admin Fundador."""
    a = sembrar_empresa_minima(conexion_desechable, "Ferretería Prueba Uno SpA", "ana@abasto.test", "bruno@abasto.test")
    b = sembrar_empresa_minima(conexion_desechable, "Ferretería Prueba Dos SpA", "carla@abasto.test", "diego@abasto.test")
    return EmpresasAB(a=a, b=b, super_admin_id=sembrar_super_admin(conexion_desechable, "fundador@abasto.test"))


@pytest.fixture
def una_fila_de_auditoria(conexion_desechable: psycopg.Connection[Any]) -> UUID:
    """Inserta una fila de plataforma en `auditoria` y devuelve su id."""
    fila = conexion_desechable.execute(
        "INSERT INTO abasto.auditoria (empresa_id, actor_tipo, accion, entidad, canal) "
        "VALUES (NULL, 'sistema', 'sucursal.creada', 'sucursal', 'script') RETURNING id"
    ).fetchone()
    assert fila is not None
    return UUID(str(fila[0]))


@pytest.fixture
def conexion_como(
    conexion_desechable: psycopg.Connection[Any], base_desechable: UrlsBase
) -> Iterator[Callable[[str], psycopg.Connection[Any]]]:
    """`conexion_como("postgres")` es `conexion_desechable`; `conexion_como("abasto_migraciones")` abre una conexión en autocommit
    a `base_desechable.migraciones` y la cierra al terminar la prueba."""
    abiertas: list[psycopg.Connection[Any]] = []

    def abrir(rol: str) -> psycopg.Connection[Any]:
        if rol == "postgres":
            return conexion_desechable
        if rol == "abasto_migraciones":
            conexion = psycopg.connect(base_desechable.migraciones, autocommit=True)
            abiertas.append(conexion)
            return conexion
        raise ValueError(f"conexion_como no conoce el rol {rol!r}")

    try:
        yield abrir
    finally:
        for conexion in abiertas:
            conexion.close()
