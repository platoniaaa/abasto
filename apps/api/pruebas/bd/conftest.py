"""Fixtures de las pruebas de base de las tablas de equipo, plan y soporte (Tarea 3 de B1)."""

from uuid import UUID

import pytest
from utiles_bd import UrlsBase
from utiles_contexto import SemillaAB, crear_empresa_vacia, sembrar_dos_empresas


@pytest.fixture
def semilla_ab(base_desechable: UrlsBase) -> SemillaAB:
    """Dos empresas sembradas (A y B) en `base_desechable`, con sus usuarios, sucursales, equipo, plan y accesos."""
    return sembrar_dos_empresas(base_desechable)


@pytest.fixture
def empresa_vacia(base_desechable: UrlsBase) -> tuple[UUID, UUID]:
    """Una empresa sin membresías y un usuario suyo sin membresía, en `base_desechable`: `(empresa_id, usuario_id)`."""
    return crear_empresa_vacia(base_desechable.migraciones)
