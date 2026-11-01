"""Piezas del detector de nombres del prototipo: normalización, n-gramas, lectura de archivos, huellas y salida de la CLI.

Todos los nombres de estas pruebas son inventados; los del prototipo nunca están en el repositorio (06 RF-PRU-010.CA2).
"""

import getpass
import hashlib
import subprocess
from pathlib import Path

import pytest

from infra.ci import sin_datos_prototipo as modulo
from infra.ci.sin_datos_prototipo import coincidencias, ngramas, normalizar


def huella(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def repositorio_git(raiz: Path, archivos: dict[str, bytes]) -> None:
    """Crea un repositorio en `raiz`: escribe y agrega al índice solo los archivos de `archivos` que no empiezan por `_`."""
    subprocess.run(["git", "init", "-q"], cwd=raiz, check=True)
    for ruta, contenido in archivos.items():
        destino = raiz / ruta
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(contenido)
        if not ruta.startswith("_"):
            subprocess.run(["git", "add", ruta], cwd=raiz, check=True)


@pytest.mark.criterio("RF-PRU-010.CA2")
def test_normalizar_baja_a_minusculas_quita_tildes_y_convierte_lo_demas_en_espacios() -> None:
    assert normalizar("Ferretería ÑANDÚ, S.A.!") == "ferreteria nandu s a"
    assert normalizar("  Ferretería \t\n  Ejemplo--2 ") == "ferreteria ejemplo 2"
    assert normalizar("¡¿...?!") == ""


@pytest.mark.criterio("RF-PRU-010.CA2")
def test_ngramas_son_las_secuencias_de_una_a_maximo_palabras() -> None:
    assert ngramas("Uno dos tres", maximo=2) == {"uno", "dos", "tres", "uno dos", "dos tres"}
    cinco = ngramas("a b c d e")
    assert "a b c d" in cinco and "b c d e" in cinco and "a b c d e" not in cinco
    assert ngramas("") == set()


@pytest.mark.criterio("RF-PRU-010.CA2")
def test_ngramas_con_maximo_menor_que_uno_falla_en_vez_de_no_detectar_nada() -> None:
    with pytest.raises(ValueError, match="maximo"):
        ngramas("uno dos", maximo=0)


@pytest.mark.criterio("RF-PRU-010.CA2")
def test_coincidencias_informa_cada_linea_una_vez_con_ruta_relativa_en_posix(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "nota.md").write_text("nada\nAlfa Beta y alfa beta otra vez\nsigue\nBETA", encoding="utf-8")
    (tmp_path / "b.txt").write_bytes(b"alfa\r\nbeta")  # en bytes: `write_text` en Windows convertiría el `\n` en otro `\r\n`
    huellas = {huella("alfa beta")}
    assert coincidencias(tmp_path, huellas, [tmp_path / "docs" / "nota.md", tmp_path / "b.txt"]) == [
        ("b.txt", 1),  # "alfa" y "beta" están en líneas distintas, pero siguen siendo "alfa beta"
        ("docs/nota.md", 2),
    ]
    huellas = {huella("alfa"), huella("beta")}
    assert coincidencias(tmp_path, huellas, [tmp_path / "docs" / "nota.md", tmp_path / "b.txt"]) == [
        ("b.txt", 1),
        ("b.txt", 2),
        ("docs/nota.md", 2),
        ("docs/nota.md", 4),
    ]


@pytest.mark.criterio("RF-PRU-010.CA2")
def test_coincidencias_no_encuentra_un_nombre_cortado_por_otra_palabra(tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_text("ferreteria del ejemplo\nferreteriaejemplo\n", encoding="utf-8")
    assert coincidencias(tmp_path, {huella("ferreteria ejemplo")}, [tmp_path / "a.txt"]) == []


@pytest.mark.criterio("RF-PRU-010.CA2", "RF-ARQ-002.CA4")
def test_coincidencias_encuentra_un_nombre_partido_en_dos_lineas_e_informa_la_linea_de_su_primera_palabra(
    tmp_path: Path,
) -> None:
    (tmp_path / "a.txt").write_text("uno\nmenciona a Ferreteria\nEjemplo en la tercera linea\n", encoding="utf-8")
    assert coincidencias(tmp_path, {huella("ferreteria ejemplo")}, [tmp_path / "a.txt"]) == [("a.txt", 2)]


@pytest.mark.criterio("RF-PRU-010.CA2", "RF-ARQ-002.CA4")
@pytest.mark.parametrize("salto", ["\r\n", "\r", "\n"], ids=["crlf", "cr_solo", "lf"])
def test_coincidencias_encuentra_un_nombre_partido_con_cualquier_salto_de_linea_y_cuenta_bien_las_lineas(
    tmp_path: Path, salto: str
) -> None:
    archivo = tmp_path / "a.txt"
    lineas = ["uno", "dos Ferreteria", "Ejemplo tres", "cuatro Ferreteria", "x", "Ejemplo", "siete Ferreteria", "Ejemplo"]
    archivo.write_bytes(salto.join(lineas).encode("utf-8"))
    assert coincidencias(tmp_path, {huella("ferreteria ejemplo")}, [archivo]) == [("a.txt", 2), ("a.txt", 7)]
    archivo.write_bytes(salto.join(["uno", "dos", "Ferreteria", "Ejemplo"]).encode("utf-8"))
    assert coincidencias(tmp_path, {huella("ferreteria ejemplo")}, [archivo]) == [("a.txt", 3)]


@pytest.mark.criterio("RF-PRU-010.CA2", "RF-ARQ-002.CA4")
def test_coincidencias_encuentra_un_nombre_de_cuatro_palabras_repartido_en_lineas_con_sangria_comentarios_y_vacias(
    tmp_path: Path,
) -> None:
    codigo = (
        "def f() -> None:\n"
        '    """Aviso que cita a la\n'
        "    Ferreteria Ejemplo\n"
        "\n"
        "        del Sur ya no existe.\n"
        '    """\n'
        "    # Gran Ferreteria\n"
        "    # Ejemplo del\n"
        "    # Sur\n"
    )
    archivo = tmp_path / "m.py"
    archivo.write_text(codigo, encoding="utf-8")
    assert coincidencias(tmp_path, {huella("ferreteria ejemplo del sur")}, [archivo]) == [("m.py", 3), ("m.py", 7)]
    assert coincidencias(tmp_path, {huella("gran ferreteria ejemplo del")}, [archivo]) == [("m.py", 7)]


@pytest.mark.criterio("RF-PRU-010.CA2", "RF-ARQ-002.CA4")
def test_coincidencias_informa_cada_linea_de_inicio_una_sola_vez_aunque_el_nombre_aparezca_junto_y_partido(
    tmp_path: Path,
) -> None:
    (tmp_path / "a.txt").write_text("Ferreteria Ejemplo y Ferreteria\nEjemplo\nFerreteria\nEjemplo\n", encoding="utf-8")
    assert coincidencias(tmp_path, {huella("ferreteria ejemplo")}, [tmp_path / "a.txt"]) == [("a.txt", 1), ("a.txt", 3)]


@pytest.mark.criterio("RF-PRU-010.CA2", "RF-ARQ-002.CA4")
def test_coincidencias_no_junta_la_ultima_palabra_de_un_archivo_con_la_primera_del_siguiente(tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_text("hola Ferreteria", encoding="utf-8")
    (tmp_path / "b.txt").write_text("Ejemplo adios", encoding="utf-8")
    assert coincidencias(tmp_path, {huella("ferreteria ejemplo")}, [tmp_path / "a.txt", tmp_path / "b.txt"]) == []


@pytest.mark.criterio("RF-PRU-010.CA2", "RF-ARQ-002.CA4")
def test_coincidencias_con_git_encuentra_un_nombre_partido_en_dos_lineas(tmp_path: Path) -> None:
    repositorio_git(
        tmp_path, {"src/a.md": b"un texto largo que cita a Ferreteria\nEjemplo al cortar la linea\n", "b.md": b"limpio"}
    )
    assert coincidencias(tmp_path, {huella("ferreteria ejemplo")}) == [("src/a.md", 1)]


@pytest.mark.criterio("RF-PRU-010.CA2")
def test_coincidencias_acepta_rutas_relativas_a_la_raiz_y_lee_texto_que_no_es_utf8(tmp_path: Path) -> None:
    (tmp_path / "viejo.txt").write_bytes("Ferretería Ejemplo".encode("latin-1"))
    assert coincidencias(tmp_path, {huella("ferreteria ejemplo")}, [Path("viejo.txt")]) == [("viejo.txt", 1)]


@pytest.mark.criterio("RF-PRU-010.CA2")
def test_coincidencias_con_git_revisa_solo_los_archivos_que_sigue_git_y_salta_los_binarios(tmp_path: Path) -> None:
    repositorio_git(
        tmp_path,
        {
            "src/a.txt": b"hola\nFerreteria Ejemplo\n",
            "binario.bin": b"\x00\x01Ferreteria Ejemplo",
            "limpio.txt": b"nada que ver",
            "_sin_agregar.txt": b"Ferreteria Ejemplo",
        },
    )
    assert coincidencias(tmp_path, {huella("ferreteria ejemplo")}) == [("src/a.txt", 2)]


@pytest.mark.criterio("RF-PRU-010.CA2")
def test_coincidencias_ignora_un_archivo_que_git_sigue_pero_ya_no_existe(tmp_path: Path) -> None:
    repositorio_git(tmp_path, {"a.txt": b"Ferreteria Ejemplo", "b.txt": b"otro"})
    (tmp_path / "a.txt").unlink()
    assert coincidencias(tmp_path, {huella("ferreteria ejemplo")}) == []


@pytest.mark.criterio("RF-PRU-010.CA2")
def test_huellas_de_nombres_son_el_sha256_del_nombre_normalizado(monkeypatch: pytest.MonkeyPatch) -> None:
    assert modulo.huellas_de(["Ferretería  Ejemplo", "ACME-Sur"]) == [huella("ferreteria ejemplo"), huella("acme sur")]
    with pytest.raises(ValueError, match="letras ni números"):
        modulo.huellas_de(["¡¡!!"])
    with pytest.raises(ValueError, match="más de 4 palabras"):
        modulo.huellas_de(["uno dos tres cuatro cinco"])


@pytest.mark.criterio("RF-PRU-010.CA2", "RF-ARQ-002.CA4")
def test_cli_huella_pide_los_nombres_sin_eco_y_muestra_solo_las_huellas(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    respuestas = iter(["Ferretería Ejemplo", "ACME", ""])
    pedidos: list[str] = []

    def pedir(pregunta: str) -> str:
        pedidos.append(pregunta)
        return next(respuestas)

    monkeypatch.setattr(getpass, "getpass", pedir)
    monkeypatch.setattr(modulo, "hay_terminal", lambda: True)
    assert modulo.main(["--huella"]) == 0
    salida = capsys.readouterr()
    assert salida.out.strip() == f"{huella('ferreteria ejemplo')},{huella('acme')}"
    assert "Ferretería" not in salida.out + salida.err and "ACME" not in salida.out + salida.err
    assert len(pedidos) == 3


@pytest.mark.criterio("RF-PRU-010.CA2")
def test_cli_huella_repite_la_pregunta_si_un_nombre_no_sirve_y_no_lo_repite_en_pantalla(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    respuestas = iter(["!!!", "uno dos tres cuatro cinco", "Bueno", ""])
    monkeypatch.setattr(getpass, "getpass", lambda pregunta: next(respuestas))
    monkeypatch.setattr(modulo, "hay_terminal", lambda: True)
    assert modulo.main(["--huella"]) == 0
    salida = capsys.readouterr()
    assert salida.out.strip() == huella("bueno")
    assert "letras ni números" in salida.err and "más de 4 palabras" in salida.err
    assert "uno dos tres" not in salida.out + salida.err


@pytest.mark.criterio("RF-PRU-010.CA2")
def test_cli_huella_sin_nombres_falla(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(getpass, "getpass", lambda pregunta: "")
    monkeypatch.setattr(modulo, "hay_terminal", lambda: True)
    assert modulo.main(["--huella"]) == 1
    assert capsys.readouterr().out == ""


@pytest.mark.criterio("RF-PRU-010.CA2")
def test_cli_huella_sin_terminal_avisa_en_vez_de_colgarse(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def no_debe_pedir(pregunta: str) -> str:
        raise AssertionError("no debe llamar a getpass sin una terminal")

    monkeypatch.setattr(getpass, "getpass", no_debe_pedir)
    monkeypatch.setattr(modulo, "hay_terminal", lambda: False)
    assert modulo.main(["--huella"]) == 1
    assert "PowerShell" in capsys.readouterr().err


@pytest.mark.criterio("RF-PRU-010.CA2", "RF-ARQ-002.CA4")
def test_cli_sin_argumentos_sale_con_1_si_hay_coincidencias_y_no_muestra_el_texto(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    repositorio_git(tmp_path, {"docs/a.md": b"x\nFerreteria Ejemplo\n", "b.md": b"limpio"})
    monkeypatch.setenv("HASHES_PROHIBIDOS", f"{huella('otro nombre')}, {huella('ferreteria ejemplo').upper()}")
    assert modulo.main([], raiz=tmp_path) == 1
    salida = capsys.readouterr()
    assert "docs/a.md:2" in salida.err and "Ferreteria" not in salida.out + salida.err


@pytest.mark.criterio("RF-PRU-010.CA2", "RF-ARQ-002.CA4")
def test_cli_sin_argumentos_sale_con_1_si_el_nombre_esta_partido_en_dos_lineas(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    repositorio_git(tmp_path, {"docs/a.md": b"x\nvisita a Ferreteria\nEjemplo\n", "b.md": b"limpio"})
    monkeypatch.setenv("HASHES_PROHIBIDOS", huella("ferreteria ejemplo"))
    assert modulo.main([], raiz=tmp_path) == 1
    salida = capsys.readouterr()
    assert "docs/a.md:2" in salida.err
    assert "Ferreteria" not in salida.out + salida.err and "Ejemplo" not in salida.out + salida.err


@pytest.mark.criterio("RF-PRU-010.CA2", "RF-ARQ-002.CA4")
def test_cli_sin_argumentos_sale_con_0_si_el_repositorio_esta_limpio(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    repositorio_git(tmp_path, {"b.md": b"limpio"})
    monkeypatch.setenv("HASHES_PROHIBIDOS", huella("ferreteria ejemplo"))
    assert modulo.main([], raiz=tmp_path) == 0


@pytest.mark.criterio("RF-PRU-010.CA2", "RF-ARQ-002.CA4")
def test_cli_sin_huellas_avisa_y_sale_con_0_salvo_que_se_exijan(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    repositorio_git(tmp_path, {"b.md": b"limpio"})
    monkeypatch.setenv("HASHES_PROHIBIDOS", "")
    monkeypatch.delenv("ABASTO_EXIGIR_HASHES", raising=False)
    assert modulo.main([], raiz=tmp_path) == 0
    assert "HASHES_PROHIBIDOS" in capsys.readouterr().err
    monkeypatch.setenv("ABASTO_EXIGIR_HASHES", "si")
    assert modulo.main([], raiz=tmp_path) == 1
    assert "HASHES_PROHIBIDOS" in capsys.readouterr().err
