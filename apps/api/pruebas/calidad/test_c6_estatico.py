"""C6 es el único lugar que lee el plan, y los límites y funciones se comprueban solo donde dice 07 (RF-API-007.CA2 y CA6)."""

from pathlib import Path

import pytest
from utiles_especificacion import lugares_de_07

from infra.ci.importaciones import llamadas_a_verificar_cupo, usos_de_plan_fuera_de_c6
from infra.rutas import RAIZ_REPO, RUTAS_CAPITULOS


@pytest.mark.criterio("RF-API-007.CA2", "RF-PLAT-061.CA6")
def test_nadie_lee_el_plan_fuera_de_c6(tmp_path: Path) -> None:
    assert usos_de_plan_fuera_de_c6(RAIZ_REPO / "apps/api/src/abasto_api") == []
    (tmp_path / "x.py").write_text(
        'from abasto_api.modelos.plataforma import Plan\nq = "SELECT * FROM abasto.plan_asignado"\n'
        'if codigo == "pago":\n    pass\n',
        encoding="utf-8",
    )
    assert usos_de_plan_fuera_de_c6(tmp_path) == [("x.py", 1), ("x.py", 2), ("x.py", 3)]


@pytest.mark.criterio("RF-API-007.CA6")
def test_limites_y_funciones_solo_donde_dice_07(tmp_path: Path) -> None:
    lugares = lugares_de_07(
        RUTAS_CAPITULOS["07"]
    )  # clave -> módulos de rutas, de la tabla "Dónde se comprueba cada límite o función"
    assert lugares["limite_sucursales"] == {"rutas/sucursales.py"}
    assert lugares["limite_usuarios"] == {"rutas/invitaciones.py", "rutas/membresias.py"}
    for archivo, clave in llamadas_a_verificar_cupo(RAIZ_REPO / "apps/api/src/abasto_api"):
        # El servicio de equipo (`equipo/<recurso>.py`, Tarea 12) hace lo que 07 pone en la ruta `rutas/<recurso>.py`.
        lugar = archivo.replace("equipo/", "rutas/", 1)
        assert archivo == "planes.py" or lugar in lugares[clave], (archivo, clave)
    (tmp_path / "rutas").mkdir()
    (tmp_path / "rutas/empresa.py").write_text("await verificar_cupo(s, ClaveLimite.LIMITE_USUARIOS, 1)\n", encoding="utf-8")
    assert llamadas_a_verificar_cupo(tmp_path) == [("rutas/empresa.py", "limite_usuarios")]
