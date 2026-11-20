"""Respaldo cifrado con clave pública y simulacro de restauración (B10; 06 RF-OPS-007 y RF-OPS-008).

La prueba completa respalda la base local `abasto` (que `levantar` deja migrada; el respaldo solo la lee) y la restaura en una
base desechable del mismo clúster local.
"""

import io
import json
import os
import secrets
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

import psycopg
import pytest

from infra.respaldo.respaldo import (
    SUFIJO_MANIFIESTO,
    TAMANO_TROZO,
    ErrorRespaldo,
    cifrar,
    descifrar,
    generar_claves,
    principal,
    probar_restauracion,
    respaldar,
)

PUBLICA, PRIVADA = generar_claves()


def _ida_y_vuelta(datos: bytes, privada: str = PRIVADA) -> bytes:
    cifrado = io.BytesIO()
    cifrar(io.BytesIO(datos), cifrado, PUBLICA)
    salida = io.BytesIO()
    descifrar(io.BytesIO(cifrado.getvalue()), salida, privada)
    return salida.getvalue()


@pytest.mark.criterio("RF-OPS-007.CA2")
def test_cifrado_ida_y_vuelta() -> None:
    for datos in (b"", b"hola", secrets.token_bytes(TAMANO_TROZO * 2 + 7)):
        assert _ida_y_vuelta(datos) == datos


@pytest.mark.criterio("RF-OPS-007.CA5")
def test_solo_la_privada_descifra_y_se_detecta_corte_o_alteracion() -> None:
    datos = secrets.token_bytes(TAMANO_TROZO + 10)
    cifrado = io.BytesIO()
    cifrar(io.BytesIO(datos), cifrado, PUBLICA)
    crudo = cifrado.getvalue()
    with pytest.raises(ErrorRespaldo):
        _ida_y_vuelta(datos, generar_claves()[1])
    for malo in (crudo[: TAMANO_TROZO + 60], crudo[:-1] + bytes([crudo[-1] ^ 1]), b"otro archivo"):
        with pytest.raises(ErrorRespaldo):
            descifrar(io.BytesIO(malo), io.BytesIO(), PRIVADA)
    with pytest.raises(ErrorRespaldo, match="32 bytes"):
        cifrar(io.BytesIO(b"x"), io.BytesIO(), "Y29ydGE=")


def _url_con_rol(url_admin: str, rol: str, clave: str) -> str:
    partes = urlsplit(url_admin)
    return urlunsplit(partes._replace(netloc=f"{rol}:{quote(clave, safe='')}@{partes.hostname}:{partes.port}"))


@pytest.mark.bd
@pytest.mark.criterio("RF-OPS-008.CA2")
def test_respaldo_y_simulacro_de_restauracion(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    url_admin = os.environ.get("BD_ADMIN_URL", "")
    clave_respaldo = os.environ.get("BD_CLAVE_ABASTO_RESPALDO", "")
    if not url_admin or not clave_respaldo or not os.environ.get("ABASTO_PG_BIN"):
        pytest.skip("sin el clúster local de pruebas (BD_ADMIN_URL, BD_CLAVE_ABASTO_RESPALDO y ABASTO_PG_BIN)")
    destino = tmp_path / "respaldos"
    entorno = dict(os.environ) | {
        "BD_RESPALDO_URL": _url_con_rol(url_admin, "abasto_respaldo", clave_respaldo),
        "RESPALDO_CLAVE_PUBLICA": PUBLICA,
        "RESPALDO_DESTINO": str(destino),
    }
    entorno.pop("RESPALDO_CLAVE_PRIVADA", None)
    nombre, tamano = respaldar(entorno)
    manifiesto = json.loads((destino / (nombre + SUFIJO_MANIFIESTO)).read_text(encoding="utf-8"))
    assert tamano > 0 and manifiesto["sha256"] and manifiesto["filas"]
    # El respaldo no se puede leer sin la privada, que el cron no tiene.
    with pytest.raises(ErrorRespaldo):
        probar_restauracion(entorno)
    resultado = probar_restauracion(entorno | {"RESPALDO_CLAVE_PRIVADA": PRIVADA})
    assert resultado.aprobada, resultado.diferencias
    assert resultado.archivo == nombre and resultado.tablas_abasto > 20
    assert resultado.revision == manifiesto["revision"]
    with psycopg.connect(url_admin) as con:
        assert con.execute("SELECT count(*) FROM pg_database WHERE datname LIKE 'abasto_restauracion_%'").fetchone() == (0,)
    # Un respaldo alterado no pasa la huella del manifiesto.
    archivo = destino / nombre
    archivo.write_bytes(archivo.read_bytes() + b"x")
    with pytest.raises(ErrorRespaldo, match="SHA-256"):
        probar_restauracion(entorno | {"RESPALDO_CLAVE_PRIVADA": PRIVADA})
    salida = capsys.readouterr()
    assert clave_respaldo not in salida.out + salida.err


@pytest.mark.criterio("RF-OPS-007.CA6")
def test_sin_variables_falla_sin_mostrar_valores(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.delenv("BD_RESPALDO_URL", raising=False)
    assert principal(["respaldar"]) == 1
    assert "BD_RESPALDO_URL" in capsys.readouterr().err
