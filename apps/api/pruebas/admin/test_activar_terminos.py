"""El comando `abasto-admin activar-terminos` (01 RF-PLAT-007.CA4; 06 RF-ARQ-012.CA3). Los datos son sintéticos."""

import pytest
from utiles_bd import UrlsBase
from utiles_puerta import Conexiones, auditoria_de

from abasto_api.admin.comando import principal
from abasto_api.autenticacion.contexto import faltan_terminos


def _vigente(conexiones: Conexiones) -> object:
    fila = conexiones.admin.execute("SELECT app.configuracion_vigente('terminos_version_vigente') #>> '{}'").fetchone()
    assert fila is not None
    return fila[0]


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-007.CA4", "RF-ARQ-012.CA3")
def test_las_migraciones_no_activan_y_el_comando_si(
    conexiones: Conexiones, base_desechable: UrlsBase, capsys: pytest.CaptureFixture[str]
) -> None:
    entorno = {"BD_MIGRACIONES_URL": base_desechable.migraciones}
    assert _vigente(conexiones) == "1"
    assert principal(["activar-terminos", "2"], entorno) == 0
    assert _vigente(conexiones) == "2"
    [fila] = auditoria_de(conexiones.admin, "configuracion_plataforma.cambiada")
    assert (fila.actor_tipo, fila.canal, fila.empresa_id) == ("sistema", "script", None)
    capsys.readouterr()
    assert principal(["activar-terminos", "2"], entorno) == 0
    assert "ya regía" in capsys.readouterr().out
    assert len(auditoria_de(conexiones.admin, "configuracion_plataforma.cambiada")) == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-007.CA4")
@pytest.mark.parametrize("version", ["0", "3", "dos"])
def test_solo_activa_la_siguiente(conexiones: Conexiones, base_desechable: UrlsBase, version: str) -> None:
    assert principal(["activar-terminos", version], {"BD_MIGRACIONES_URL": base_desechable.migraciones}) == 1
    assert _vigente(conexiones) == "1"


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-007.CA4")
def test_solo_con_el_rol_de_migraciones(conexiones: Conexiones, base_desechable: UrlsBase) -> None:
    assert principal(["activar-terminos", "2"], {"BD_MIGRACIONES_URL": base_desechable.api}) == 2
    assert _vigente(conexiones) == "1"


@pytest.mark.criterio("RF-PLAT-007.CA3")
@pytest.mark.parametrize(
    ("aceptada", "vigente", "faltan"),
    [
        ("1", "1", False),
        ("1", "2", True),
        ("2", "1", False),
        (None, "1", True),
        ("0", "1", True),
        ("9", "10", True),
        ("x", "1", True),
    ],
)
def test_faltan_terminos(aceptada: str | None, vigente: str, faltan: bool) -> None:
    assert faltan_terminos(aceptada, vigente) is faltan
