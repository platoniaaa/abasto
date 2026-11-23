"""Fixtures de las pruebas de rutas con C6, idempotencia y revisión de filas (Tarea 9 de B1)."""

import pytest
from utiles_auth import EmisorDeTokens
from utiles_planes import (
    EmpresaC6,
    EntornoC6,
    InvitacionPendiente,
    agregar_invitacion,
    agregar_membresia,
    cabeceras_de,
    crear_empresa_c6,
)


@pytest.fixture(autouse=True)
def _contadores_vacios() -> None:
    """Los contadores en memoria de las rutas de prueba de C6 parten vacíos en cada prueba."""
    from utiles_rutas_c6 import reiniciar  # aquí y no arriba: importa C6, la idempotencia y la revisión de filas

    reiniciar()


@pytest.fixture
def empresa_de_cab(entorno_c6: EntornoC6) -> EmpresaC6:
    """Una empresa Gratis nueva con un Administrador."""
    return crear_empresa_c6(entorno_c6.base)


@pytest.fixture
def cab(emisor_de_tokens: EmisorDeTokens, empresa_de_cab: EmpresaC6) -> dict[str, str]:
    """Las cabeceras de autenticación del primer Administrador de `empresa_de_cab`."""
    return cabeceras_de(emisor_de_tokens, empresa_de_cab.administradores[0], empresa_de_cab.id)


@pytest.fixture
def cab_otro_usuario(entorno_c6: EntornoC6, emisor_de_tokens: EmisorDeTokens, empresa_de_cab: EmpresaC6) -> dict[str, str]:
    """Las cabeceras de un segundo Administrador de la misma empresa (que se agrega al pedir esta fixture)."""
    otro = agregar_membresia(entorno_c6.base, empresa_de_cab, rol="administrador")
    return cabeceras_de(emisor_de_tokens, otro, empresa_de_cab.id)


@pytest.fixture
def invitacion_pendiente(entorno_c6: EntornoC6, empresa_de_cab: EmpresaC6) -> InvitacionPendiente:
    """Una invitación pendiente de la empresa (`revision` = 1)."""
    return InvitacionPendiente(id=agregar_invitacion(entorno_c6.base, empresa_de_cab))
