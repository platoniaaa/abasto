"""`verificador_scram` calcula en el cliente el verificador SCRAM-SHA-256 que PostgreSQL guarda en `rolpassword`."""

import base64
import hashlib
import hmac
import os
import re
import subprocess
import sys

import pytest

from infra.local.scram import verificador_scram
from infra.rutas import RAIZ_REPO

PATRON = re.compile(r"^SCRAM-SHA-256\$(\d+):([A-Za-z0-9+/]+=*)\$([A-Za-z0-9+/]+=*):([A-Za-z0-9+/]+=*)$")

# Intercambio de ejemplo de RFC 7677 §3 (usuario "user", clave "pencil", SCRAM-SHA-256).
SAL_RFC = base64.b64decode("W22ZaJ0SNY7soEsUEjb6gQ==")
MENSAJE_RFC = (
    b"n=user,r=rOprNGfwEbeRWgbNEkqO,"
    b"r=rOprNGfwEbeRWgbNEkqO%hvYDpWUa2RaTCAfuxFIlj)hNlF$k0,s=W22ZaJ0SNY7soEsUEjb6gQ==,i=4096,"
    b"c=biws,r=rOprNGfwEbeRWgbNEkqO%hvYDpWUa2RaTCAfuxFIlj)hNlF$k0"
)
PRUEBA_DEL_CLIENTE_RFC = base64.b64decode("dHzbZapWIk4jUhN+Ute9ytag9zjfMHgsqmmiz7AndVQ=")
FIRMA_DEL_SERVIDOR_RFC = base64.b64decode("6rriTRBi23WpRR/wtup+mMhUZUn/dB5nLTJRsjl95G4=")


def _partes(verificador: str) -> tuple[int, bytes, bytes, bytes]:
    coincidencia = PATRON.match(verificador)
    assert coincidencia is not None, verificador
    iteraciones, sal, stored_key, server_key = coincidencia.groups()
    return int(iteraciones), base64.b64decode(sal), base64.b64decode(stored_key), base64.b64decode(server_key)


@pytest.mark.criterio("RF-SEG-002.CA1")
def test_verificador_scram_calza_con_el_ejemplo_de_rfc_7677() -> None:
    iteraciones, sal, stored_key, server_key = _partes(verificador_scram("pencil", sal=SAL_RFC))
    assert (iteraciones, sal) == (4096, SAL_RFC)
    # La firma del servidor sale de ServerKey, y la prueba del cliente descubre ClientKey, cuyo hash es StoredKey.
    assert hmac.new(server_key, MENSAJE_RFC, hashlib.sha256).digest() == FIRMA_DEL_SERVIDOR_RFC
    firma_del_cliente = hmac.new(stored_key, MENSAJE_RFC, hashlib.sha256).digest()
    clave_del_cliente = bytes(a ^ b for a, b in zip(PRUEBA_DEL_CLIENTE_RFC, firma_del_cliente, strict=True))
    assert hashlib.sha256(clave_del_cliente).digest() == stored_key


@pytest.mark.criterio("RF-SEG-002.CA1")
def test_verificador_scram_usa_una_sal_nueva_en_cada_llamada() -> None:
    a, b = verificador_scram("misma-clave"), verificador_scram("misma-clave")
    assert a != b and _partes(a)[0] == 4096 and len(_partes(a)[1]) == 16


@pytest.mark.criterio("RF-SEG-002.CA1")
def test_verificador_scram_respeta_las_iteraciones() -> None:
    assert verificador_scram("clave", sal=SAL_RFC, iteraciones=5000).startswith("SCRAM-SHA-256$5000:W22ZaJ0SNY7soEsUEjb6gQ==$")


@pytest.mark.criterio("RF-SEG-002.CA1")
def test_verificador_scram_rechaza_una_clave_que_no_es_ascii() -> None:
    # PostgreSQL le aplica SASLprep a la clave; sin esa transformación el verificador sería otro y el rol no podría entrar.
    with pytest.raises(ValueError, match="ASCII"):
        verificador_scram("contraseña")


@pytest.mark.criterio("RF-SEG-002.CA1")
def test_cli_lee_la_clave_de_la_entrada_estandar() -> None:
    clave = "clave-secreta-que-no-va-en-argumentos"
    resultado = subprocess.run(
        [sys.executable, "-m", "infra.local.scram"],
        input=clave + "\n",
        capture_output=True,
        text=True,
        cwd=RAIZ_REPO,
        env=os.environ.copy(),
        check=False,
    )
    assert resultado.returncode == 0, resultado.stderr
    verificador = resultado.stdout.strip()
    assert _partes(verificador)[0] == 4096 and clave not in resultado.stdout + resultado.stderr
