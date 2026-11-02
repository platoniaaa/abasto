"""La regla de CI que impide emitir errores fuera del catálogo se ve fallar con cada forma prohibida (07 RF-API-003.CA8)."""

from pathlib import Path

import pytest

from infra.ci.importaciones import llamadas_a_error_sin_enum


def _fuente(carpeta: Path, ruta: str, texto: str) -> None:
    archivo = carpeta / ruta
    archivo.parent.mkdir(parents=True, exist_ok=True)
    archivo.write_text(texto, encoding="utf-8")


@pytest.mark.criterio("RF-API-003.CA8")
def test_marca_cada_forma_de_emitir_un_error_fuera_del_catalogo(tmp_path: Path) -> None:
    _fuente(tmp_path, "a.py", 'raise ErrorAbasto("NO_ENCONTRADO")\n')
    _fuente(tmp_path, "b.py", 'raise ErrorAbasto(codigo="NO_ENCONTRADO")\n')
    _fuente(tmp_path, "c.py", 'raise ErrorAbasto(f"X_{n}")\n')
    _fuente(tmp_path, "d.py", "from fastapi import HTTPException\nraise HTTPException(status_code=404)\n")
    _fuente(tmp_path, "e.py", "import fastapi\nraise fastapi.HTTPException(404)\n")
    _fuente(tmp_path, "f.py", "r = JSONResponse(status_code=500, content={})\n")
    _fuente(tmp_path, "g.py", "r = JSONResponse({}, 404)\n")
    assert llamadas_a_error_sin_enum(tmp_path) == [(f"{letra}.py", 2 if letra in "de" else 1) for letra in "abcdefg"]


@pytest.mark.criterio("RF-API-003.CA8")
def test_acepta_el_enum_las_respuestas_buenas_y_la_carpeta_errores(tmp_path: Path) -> None:
    _fuente(
        tmp_path,
        "ok.py",
        "raise ErrorAbasto(CodigoError.NO_ENCONTRADO)\nr = JSONResponse({}, status_code=200)\nq = JSONResponse({})\n",
    )
    _fuente(
        tmp_path,
        "errores/manejadores.py",
        'raise HTTPException(404)\nr = JSONResponse({}, status_code=500)\nraise ErrorAbasto("X")\n',
    )
    assert llamadas_a_error_sin_enum(tmp_path) == []


@pytest.mark.criterio("RF-API-003.CA8")
def test_una_raiz_inexistente_no_cuenta_como_limpia(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        llamadas_a_error_sin_enum(tmp_path / "no_existe")
