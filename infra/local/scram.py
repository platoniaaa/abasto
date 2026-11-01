"""Verificador SCRAM-SHA-256 de PostgreSQL calculado en el cliente.

Con el verificador, `roles.sql` fija la clave de un rol sin que la clave pase por el servidor ni por su registro
(06 RF-SEG-002.CA1). Uso: `uv run python -m infra.local.scram` lee la clave de la entrada estándar (nunca como argumento).
"""

import base64
import hashlib
import hmac
import secrets
import sys

ITERACIONES_POR_OMISION = 4096  # el valor por omisión de `scram_iterations` en PostgreSQL 17
LARGO_DE_SAL = 16


def _b64(datos: bytes) -> str:
    return base64.b64encode(datos).decode("ascii")


def verificador_scram(clave: str, sal: bytes | None = None, iteraciones: int = ITERACIONES_POR_OMISION) -> str:
    """Devuelve `SCRAM-SHA-256$<iteraciones>:<sal>$<StoredKey>:<ServerKey>` (RFC 7677 y formato de `rolpassword`)."""
    if not clave.isascii():
        # PostgreSQL le aplica SASLprep a la clave; para ASCII no cambia nada, para el resto este cálculo daría otro verificador.
        raise ValueError("La clave debe ser ASCII: este cálculo no aplica SASLprep.")
    sal = secrets.token_bytes(LARGO_DE_SAL) if sal is None else sal
    clave_salada = hashlib.pbkdf2_hmac("sha256", clave.encode("ascii"), sal, iteraciones)
    clave_del_cliente = hmac.new(clave_salada, b"Client Key", hashlib.sha256).digest()
    stored_key = hashlib.sha256(clave_del_cliente).digest()
    server_key = hmac.new(clave_salada, b"Server Key", hashlib.sha256).digest()
    return f"SCRAM-SHA-256${iteraciones}:{_b64(sal)}${_b64(stored_key)}:{_b64(server_key)}"


def main() -> int:
    clave = sys.stdin.readline().rstrip("\r\n")
    if not clave:
        print("Entrega la clave por la entrada estándar (una línea); no se acepta como argumento.", file=sys.stderr)
        return 2
    print(verificador_scram(clave))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
