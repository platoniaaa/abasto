"""La lectura de planillas en un proceso hijo con topes duros (revisión 12-12-2026, cuarta vuelta).

Corren en Linux (CI y Render: `RLIMIT_AS` y `RLIMIT_CPU`) y en Windows (Job Object). Ninguna se salta: si el sistema no
tuviera cómo poner el tope, el hijo no leería y la prueba fallaría.
"""

import asyncio
import io
import os
import pickle
import time
import zipfile
from pathlib import Path

import openpyxl
import pytest

from abasto_api.compras import aislado, lector

TOPES_PRUEBA = aislado.Topes(memoria_mb=200, cpu_s=120, pared_s=300)


def _xlsx(filas: list[list[object]]) -> bytes:
    libro = openpyxl.Workbook()
    hoja = libro.active
    assert hoja is not None
    for fila in filas:
        hoja.append(fila)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


PRODUCTOS = _xlsx([["Código", "Nombre", "Costo unitario"], ["A1", "Arroz", 1000], ["B2", "Azúcar", 900]])


def _estilos_hostiles(elementos: int = 600_000) -> bytes:
    """Un .xlsx de unos 50 KB cuyo styles.xml trae 600.000 `<xf/>`: dentro de la API subía +368 MB (sección E, 12-12-2026).
    Lleva relleno sin comprimir para no caer en el tope barato de proporción del zip."""
    origen = zipfile.ZipFile(io.BytesIO(PRODUCTOS))
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as libro:
        for parte in origen.infolist():
            datos = origen.read(parte.filename)
            if parte.filename == "xl/styles.xml":
                datos = (
                    b'<?xml version="1.0"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                    b'<cellXfs count="1">' + b"<xf/>" * elementos + b"</cellXfs></styleSheet>"
                )
            libro.writestr(parte.filename, datos)
        libro.writestr("docProps/relleno.bin", os.urandom(40_000), compress_type=zipfile.ZIP_STORED)
    return salida.getvalue()


def _analizar(contenido: bytes, topes: aislado.Topes = TOPES_PRUEBA) -> lector.Analisis:
    return asyncio.run(aislado.analizar_bytes("productos", contenido, "p.xlsx", topes=topes))


def test_un_archivo_normal_se_lee_igual_que_dentro_de_la_api() -> None:
    aislada = _analizar(PRODUCTOS)
    directa = lector.analizar("productos", PRODUCTOS, "p.xlsx")
    assert aislada.a_json() == directa.a_json()
    assert aislada.lectura.filas == directa.lectura.filas


def test_un_archivo_invalido_trae_su_codigo_y_su_mensaje() -> None:
    with pytest.raises(lector.ArchivoInvalido) as error:
        _analizar(b"esto no es un Excel")
    assert error.value.codigo == "TIPO_ARCHIVO_NO_PERMITIDO"


def test_un_archivo_hostil_mata_al_hijo_y_la_siguiente_lectura_responde_bien() -> None:
    """El caso de la sección E que botaba la API: el hijo se queda sin memoria, la persona ve el consejo para dividir y la
    siguiente lectura del mismo proceso (la API) sale bien."""
    inicio = time.monotonic()
    with pytest.raises(lector.ArchivoInvalido) as error:
        _analizar(_estilos_hostiles())
    assert error.value.codigo == "ARCHIVO_DEMASIADO_GRANDE"
    assert aislado.CAUSA_DEMASIADO_PESADO in str(error.value)
    assert time.monotonic() - inicio < 120
    assert len(_analizar(PRODUCTOS).lectura.filas) == 2


def test_el_tiempo_de_pared_detiene_al_hijo() -> None:
    topes = aislado.Topes(memoria_mb=700, cpu_s=120, pared_s=1)
    inicio = time.monotonic()
    with pytest.raises(lector.ArchivoInvalido) as error:
        _analizar(_estilos_hostiles(), topes)
    assert error.value.codigo == "ARCHIVO_DEMASIADO_GRANDE"
    assert time.monotonic() - inicio < 30


def test_el_hijo_no_hereda_los_secretos_del_entorno(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ABASTO_BD_URL", "postgresql://secreto")
    monkeypatch.setenv("ABASTO_SECRETO_PRUEBA", "x")
    entorno = aislado._entorno_minimo()  # noqa: SLF001
    assert "ABASTO_BD_URL" not in entorno
    assert not any(nombre.startswith("ABASTO_") for nombre in entorno)


def test_los_topes_se_configuran_por_entorno() -> None:
    assert aislado.Topes.del_entorno({}) == aislado.Topes(200, 180, 600)
    entorno = {"ABASTO_LECTURA_MEMORIA_MB": "256", "ABASTO_LECTURA_CPU_S": "60", "ABASTO_LECTURA_PARED_S": "abc"}
    assert aislado.Topes.del_entorno(entorno) == aislado.Topes(256, 60, 600)


def test_el_resultado_del_hijo_no_puede_llamar_funciones(tmp_path: Path) -> None:
    """Un pickle puede pedir llamar cualquier función que nombre. El de la lectura solo arma clases del lector y datos."""

    class Malicioso:
        def __reduce__(self) -> tuple[object, tuple[str]]:
            return (os.system, ("echo hola",))

    archivo = tmp_path / "r.pickle"
    archivo.write_bytes(pickle.dumps(("ok", Malicioso())))
    with archivo.open("rb") as entrada, pytest.raises(pickle.UnpicklingError):
        aislado._Desempaque(entrada).load()  # noqa: SLF001
    funcion = tmp_path / "f.pickle"
    funcion.write_bytes(pickle.dumps(lector.analizar))
    with funcion.open("rb") as entrada, pytest.raises(pickle.UnpicklingError):
        aislado._Desempaque(entrada).load()  # noqa: SLF001
