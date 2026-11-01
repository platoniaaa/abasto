"""Cuarentena acotada (06 RF-PRU-006.CA5): con aviso abierto, por 7 días como máximo y nunca en `aislamiento`."""

from datetime import date
from pathlib import Path

import pytest

from infra.ci.cuarentena import revisar_cuarentenas


def escribir(ruta: Path, texto: str) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")


@pytest.mark.criterio("RF-PRU-006.CA5")
def test_cuarentena(tmp_path: Path) -> None:
    escribir(
        tmp_path / "apps/api/pruebas/aislamiento/test_a.py",
        '@pytest.mark.cuarentena(aviso=3, desde="2026-11-01", vence="2026-11-05")\ndef test_x(): ...\n',
    )
    escribir(
        tmp_path / "apps/api/pruebas/api/test_b.py",
        '@pytest.mark.cuarentena(aviso=4, desde="2026-11-01", vence="2026-11-09")\ndef test_y(): ...\n',
    )
    escribir(tmp_path / "apps/web/src/c.test.ts", 'test.skip("z", () => {});\n')
    assert revisar_cuarentenas(tmp_path, date(2026, 11, 2), {3}) == [
        "apps/api/pruebas/aislamiento/test_a.py: la verificación aislamiento no admite cuarentena (RF-PRU-006.CA5)",
        "apps/api/pruebas/api/test_b.py: la cuarentena dura más de 7 días",
        "apps/api/pruebas/api/test_b.py: el aviso #4 no está abierto",
        "apps/web/src/c.test.ts: en B0 no se admite .skip ni .fixme en pruebas TypeScript",
    ]
