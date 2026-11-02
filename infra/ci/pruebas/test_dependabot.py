"""Dependabot semanal con espera de 14 días (06 RF-PRU-009.CA4)."""

import pytest
import yaml  # type: ignore[import-untyped]  # PyYAML no trae tipos y types-PyYAML sería una dependencia más fuera del plan

from infra.rutas import RAIZ_REPO


@pytest.mark.criterio("RF-PRU-009.CA4")
def test_dependabot_semanal_con_espera_de_14_dias() -> None:
    actualizaciones = yaml.safe_load((RAIZ_REPO / ".github/dependabot.yml").read_text(encoding="utf-8"))["updates"]
    assert {u["package-ecosystem"] for u in actualizaciones} == {"uv", "npm", "github-actions"}
    assert all(u["schedule"]["interval"] == "weekly" and u["cooldown"]["default-days"] == 14 for u in actualizaciones)
