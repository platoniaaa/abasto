"""El primer control que falla gana (Tarea 8 de B1; 07 RF-API-007.CA1)."""

import itertools

import pytest

from abasto_api.controles import ORDEN_DE_CONTROLES

FALLAS = (
    "sesion",
    "terminos",
    "empresa_activa",
    "estado_empresa",
    "permiso",
    "existencia",
    "cuerpo",
)  # en el orden de ORDEN_DE_CONTROLES
ESPERADO = {
    "sesion": (401, "NO_AUTENTICADO"),
    "terminos": (403, "TERMINOS_PENDIENTES"),
    "empresa_activa": (403, "SIN_EMPRESA_ACTIVA"),
    "estado_empresa": (403, "EMPRESA_SUSPENDIDA"),
    "permiso": (403, "SIN_PERMISO"),
    "existencia": (404, "NO_ENCONTRADO"),
    "cuerpo": (422, "VALIDACION"),
}


@pytest.mark.bd
@pytest.mark.criterio("RF-API-007.CA1")
@pytest.mark.parametrize(("primera", "segunda"), list(itertools.combinations(FALLAS, 2)))
def test_gana_el_primer_control_que_falla(mundo_auth, primera, segunda) -> None:
    assert list(FALLAS) == [c.value for c in ORDEN_DE_CONTROLES if c.value in FALLAS]
    r = mundo_auth.pedir_orden({primera, segunda})
    assert (r.status_code, r.json()["error"]["codigo"]) == ESPERADO[primera]
