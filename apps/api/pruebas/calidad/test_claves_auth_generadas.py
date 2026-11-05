"""La web y la base usan los mismos valores de Better Auth (D23): el archivo generado no se edita a mano."""

import pytest

from infra.local.claves_auth import RUTA_GENERADA, contenido_generado


@pytest.mark.criterio("RF-SEG-013.CA1", "RF-SEG-010.CA1", "RF-SEG-017.CA1")
def test_claves_auth_generado_esta_al_dia_con_la_semilla() -> None:
    assert RUTA_GENERADA.read_text(encoding="utf-8") == contenido_generado(), (
        "Corre `uv run python -m infra.local.claves_auth --escribir` y publica la web (D23)."
    )
