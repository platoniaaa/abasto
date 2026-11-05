"""La web emite solo códigos del catálogo único de la API (07 RF-API-003.CA8; decisión 14.3 del plan B1)."""

import re

import pytest

from abasto_api.errores.catalogo import CodigoError
from infra.rutas import RAIZ_REPO

ERRORES_WEB = RAIZ_REPO / "apps/web/src/lib/auth/errores.ts"


@pytest.mark.criterio("RF-SEG-013.CA4")
def test_los_codigos_de_la_web_estan_en_el_catalogo() -> None:
    texto = ERRORES_WEB.read_text(encoding="utf-8")
    tipo = re.search(r"export type CodigoErrorAuth =([^;]+);", texto)
    assert tipo is not None
    codigos = set(re.findall(r'"([A-Z_]+)"', tipo.group(1)))
    assert codigos == {"NO_ENCONTRADO", "CREDENCIALES_INVALIDAS", "CORREO_NO_VERIFICADO", "DEMASIADAS_SOLICITUDES", "SIN_PERMISO",
                       "VALIDACION", "NO_AUTENTICADO", "ERROR_INTERNO"}  # fmt: skip
    assert codigos <= {c.value for c in CodigoError}
    assert '"El correo o la contraseña no son correctos."' in texto
