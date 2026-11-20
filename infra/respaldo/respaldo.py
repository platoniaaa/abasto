"""Respaldo externo de la base y prueba de restauración (B10; docs/operacion/respaldos.md).

    python -m infra.respaldo.respaldo respaldar
    python -m infra.respaldo.respaldo probar-restauracion [--archivo NOMBRE]
    python -m infra.respaldo.respaldo generar-claves

`respaldar` (RF-OPS-007): `pg_dump -Fc` de los esquemas de Abasto con el rol de solo lectura `abasto_respaldo`
(`BD_RESPALDO_URL`), cifrado con la clave PÚBLICA `RESPALDO_CLAVE_PUBLICA` (X25519 + AES-256-GCM; la privada nunca está en un
servicio) y subido con su manifiesto (filas por tabla, revisión de Alembic, SHA-256) a `RESPALDO_DESTINO`: una carpeta local
(simulacro) o `s3://depósito/bd` (AWS S3, o Cloudflare R2 con `RESPALDO_S3_ENDPOINT`), con la CLI `aws` y sus variables `AWS_*`.

`probar-restauracion` (RF-OPS-008): trae el respaldo más nuevo (o `--archivo`), lo descifra en memoria con
`RESPALDO_CLAVE_PRIVADA` directo hacia `pg_restore` (nunca queda una copia descifrada en disco), lo restaura en una base
desechable del servidor de `RESTAURACION_ADMIN_URL` (en local, `BD_ADMIN_URL`), compara filas y revisión con el manifiesto, mide
cuánto demoró y borra la base. Nunca restaura sobre la base de producción.

Ninguna salida lleva URLs, claves ni datos: solo nombres de archivo, tamaños, conteos y tiempos.
"""

import argparse
import base64
import hashlib
import json
import os
import secrets
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO, Final, cast

import psycopg
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, PublicFormat
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

ESQUEMAS: Final = ("abasto", "app", "better_auth", "procrastinate")
MAGIA: Final = b"ABASTORESP2"
TAMANO_TROZO: Final = 4 * 1024 * 1024
PREFIJO: Final = "abasto_"
SUFIJO: Final = ".dump.cifrado"
SUFIJO_MANIFIESTO: Final = ".manifiesto.json"
_PG_ENV: Final = {"host": "PGHOST", "port": "PGPORT", "user": "PGUSER", "password": "PGPASSWORD", "dbname": "PGDATABASE",
                  "sslmode": "PGSSLMODE", "sslrootcert": "PGSSLROOTCERT"}  # fmt: skip


class ErrorRespaldo(Exception):  # noqa: N818 -- igual que ErrorCorreo
    """Falla del respaldo o de la restauración. El mensaje nunca lleva una URL ni una clave."""


# ------------------------------------------------------------------------------------------------------------- cifrado
# Cifrado de clave pública (RF-OPS-007.CA5): el cron solo tiene la clave pública X25519; la privada la guarda el fundador y la
# entrega solo al simulacro. Por archivo: clave efímera X25519 + HKDF-SHA256 -> clave AES-256-GCM, y el volcado en trozos.


def _publica_de(texto: str) -> X25519PublicKey:
    return X25519PublicKey.from_public_bytes(_32_bytes(texto, "RESPALDO_CLAVE_PUBLICA"))


def _privada_de(texto: str) -> X25519PrivateKey:
    return X25519PrivateKey.from_private_bytes(_32_bytes(texto, "RESPALDO_CLAVE_PRIVADA"))


def _32_bytes(texto: str, nombre: str) -> bytes:
    try:
        crudo = base64.b64decode(texto.strip(), validate=True)
    except ValueError:
        raise ErrorRespaldo(f"{nombre} no es base64 válido") from None
    if len(crudo) != 32:  # noqa: PLR2004
        raise ErrorRespaldo(f"{nombre} debe tener 32 bytes (genera el par con `generar-claves`)")
    return crudo


def generar_claves() -> tuple[str, str]:
    """(pública, privada) en base64."""
    privada = X25519PrivateKey.generate()
    crudo_privada = privada.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
    crudo_publica = privada.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    return base64.b64encode(crudo_publica).decode(), base64.b64encode(crudo_privada).decode()


def _clave_aes(compartido: bytes, efimera: bytes, publica: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=efimera + publica, info=b"abasto-respaldo-v2").derive(compartido)


def cifrar(origen: BinaryIO, destino: BinaryIO, clave_publica: str) -> None:
    """Formato: MAGIA + efímera (32) + prefijo de nonce (8) + trozos [largo u32][AES-GCM(trozo)]. El nonce de cada trozo es
    prefijo + número (u32) y el último lleva la marca `fin` como dato asociado: no se puede truncar ni reordenar."""
    publica = _publica_de(clave_publica)
    efimera = X25519PrivateKey.generate()
    crudo_efimera = efimera.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    crudo_publica = publica.public_bytes(Encoding.Raw, PublicFormat.Raw)
    aes = AESGCM(_clave_aes(efimera.exchange(publica), crudo_efimera, crudo_publica))
    prefijo = secrets.token_bytes(8)
    destino.write(MAGIA + crudo_efimera + prefijo)
    numero = 0
    trozo = origen.read(TAMANO_TROZO)
    while True:
        siguiente = origen.read(TAMANO_TROZO)
        marca = b"fin" if not siguiente else b"sigue"
        cifrado = aes.encrypt(prefijo + struct.pack(">I", numero), trozo, marca)
        destino.write(struct.pack(">I", len(cifrado)) + cifrado)
        if not siguiente:
            return
        trozo, numero = siguiente, numero + 1


def descifrar(origen: BinaryIO, destino: BinaryIO, clave_privada: str) -> None:
    privada = _privada_de(clave_privada)
    cabecera = origen.read(len(MAGIA) + 32 + 8)
    if len(cabecera) < len(MAGIA) + 40 or not cabecera.startswith(MAGIA):
        raise ErrorRespaldo("el archivo no es un respaldo cifrado de Abasto")
    crudo_efimera, prefijo = cabecera[len(MAGIA) : len(MAGIA) + 32], cabecera[len(MAGIA) + 32 :]
    crudo_publica = privada.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    compartido = privada.exchange(X25519PublicKey.from_public_bytes(crudo_efimera))
    aes = AESGCM(_clave_aes(compartido, crudo_efimera, crudo_publica))
    numero = 0
    while True:
        largo = origen.read(4)
        if len(largo) < 4:  # noqa: PLR2004
            raise ErrorRespaldo("el respaldo está cortado")
        cifrado = origen.read(struct.unpack(">I", largo)[0])
        nonce = prefijo + struct.pack(">I", numero)
        for marca in (b"sigue", b"fin"):
            try:
                claro = aes.decrypt(nonce, cifrado, marca)
            except InvalidTag:
                continue
            destino.write(claro)
            if marca == b"fin":
                if origen.read(1):
                    raise ErrorRespaldo("hay datos después del final del respaldo")
                return
            break
        else:
            raise ErrorRespaldo("la clave no corresponde o el respaldo fue alterado")
        numero += 1


# ------------------------------------------------------------------------------------------------------------- utilidades


def binario(nombre: str, entorno: Mapping[str, str]) -> str:
    carpeta = entorno.get("ABASTO_PG_BIN", "").strip()
    if carpeta:
        for candidato in (Path(carpeta) / f"{nombre}.exe", Path(carpeta) / nombre):
            if candidato.is_file():
                return str(candidato)
    encontrado = shutil.which(nombre)
    if encontrado is None:
        raise ErrorRespaldo(f"no encuentro {nombre}: instala el cliente de PostgreSQL 17 o define ABASTO_PG_BIN")
    return encontrado


def entorno_pg(url: str) -> dict[str, str]:
    """Las variables PG* de `url`: la clave no queda en la línea de comandos que ven otros procesos."""
    try:
        partes = conninfo_to_dict(url)
    except psycopg.ProgrammingError:
        raise ErrorRespaldo("la URL de la base no es válida") from None
    hijo = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    hijo.update({_PG_ENV[k]: str(v) for k, v in partes.items() if k in _PG_ENV and v is not None})
    return hijo


def correr(argumentos: list[str], entorno: Mapping[str, str], que: str) -> None:
    resultado = subprocess.run(argumentos, env=dict(entorno), capture_output=True, text=True, check=False)  # noqa: S603
    if resultado.returncode != 0:
        # La salida de pg_dump puede nombrar el host; solo se muestra el código.
        raise ErrorRespaldo(f"{que} terminó con código {resultado.returncode}")


def exigir(entorno: Mapping[str, str], nombre: str) -> str:
    valor = entorno.get(nombre, "").strip()
    if not valor:
        raise ErrorRespaldo(f"falta la variable de entorno {nombre}")
    return valor


@dataclass(frozen=True)
class Destino:
    texto: str
    endpoint: str | None

    @property
    def es_s3(self) -> bool:
        return self.texto.startswith("s3://")

    def _aws(self, *argumentos: str) -> list[str]:
        base = [shutil.which("aws") or "aws", "s3", *argumentos]
        return [*base, "--endpoint-url", self.endpoint] if self.endpoint else base

    def subir(self, archivo: Path) -> None:
        if self.es_s3:
            remoto = f"{self.texto.rstrip('/')}/{archivo.name}"
            correr(self._aws("cp", str(archivo), remoto, "--only-show-errors"), os.environ, "aws s3 cp")
        else:
            carpeta = Path(self.texto)
            carpeta.mkdir(parents=True, exist_ok=True)
            shutil.copy2(archivo, carpeta / archivo.name)

    def listar(self) -> list[str]:
        if self.es_s3:
            salida = subprocess.run(  # noqa: S603
                self._aws("ls", f"{self.texto.rstrip('/')}/"), capture_output=True, text=True, check=False
            )
            if salida.returncode != 0:
                raise ErrorRespaldo(f"aws s3 ls terminó con código {salida.returncode}")
            nombres = [linea.split()[-1] for linea in salida.stdout.splitlines() if linea.strip()]
        else:
            carpeta = Path(self.texto)
            nombres = [p.name for p in carpeta.iterdir()] if carpeta.is_dir() else []
        return sorted(n for n in nombres if n.startswith(PREFIJO) and n.endswith(SUFIJO))

    def bajar(self, nombre: str, a: Path) -> None:
        if Path(nombre).name != nombre:
            raise ErrorRespaldo("el nombre del respaldo no puede llevar carpetas")
        if self.es_s3:
            correr(self._aws("cp", f"{self.texto.rstrip('/')}/{nombre}", str(a), "--only-show-errors"), os.environ, "aws s3 cp")
        else:
            shutil.copy2(Path(self.texto) / nombre, a)


def destino_de(entorno: Mapping[str, str]) -> Destino:
    return Destino(exigir(entorno, "RESPALDO_DESTINO"), entorno.get("RESPALDO_S3_ENDPOINT", "").strip() or None)


# ------------------------------------------------------------------------------------------------------------- órdenes


def _manifiesto_de(url: str) -> dict[str, object]:
    """Filas por tabla de `abasto` y revisión de Alembic, leídas con `abasto_respaldo` (ve todas las filas; solo lectura)."""
    with psycopg.connect(url, autocommit=True, application_name="abasto-respaldo") as con:
        tablas = [str(f[0]) for f in con.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'abasto' ORDER BY 1")]
        filas = {}
        for tabla in tablas:
            fila = con.execute(sql.SQL("SELECT count(*) FROM abasto.{}").format(sql.Identifier(tabla))).fetchone()
            filas[tabla] = int(fila[0]) if fila else 0
        revision = None
        if "alembic_version" in tablas:
            revision = con.execute("SELECT version_num FROM abasto.alembic_version").fetchone()
    return {"revision": revision[0] if revision else None, "filas": filas}


def respaldar(entorno: Mapping[str, str] = os.environ, ahora: datetime | None = None) -> tuple[str, int]:
    """Vuelca, cifra con la clave pública y sube el respaldo y su manifiesto. Devuelve el nombre y el tamaño cifrado."""
    url = exigir(entorno, "BD_RESPALDO_URL")
    publica = exigir(entorno, "RESPALDO_CLAVE_PUBLICA")
    _publica_de(publica)  # falla antes de volcar si la clave no sirve
    destino = destino_de(entorno)
    marca = (ahora or datetime.now(UTC)).strftime("%Y%m%dT%H%M%SZ")
    nombre = f"{PREFIJO}{marca}{SUFIJO}"
    inicio = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="abasto-respaldo-") as carpeta:
        volcado = Path(carpeta) / "volcado.dump"
        esquemas = [a for e in ESQUEMAS for a in ("-n", e)]
        manifiesto = _manifiesto_de(url)
        correr(
            [binario("pg_dump", entorno), *esquemas, "-Fc", "--no-owner", "--no-privileges", "-f", str(volcado)],
            entorno_pg(url),
            "pg_dump",
        )
        cifrado = Path(carpeta) / nombre
        with volcado.open("rb") as entrada, cifrado.open("wb") as salida:
            cifrar(entrada, salida, publica)
        volcado.unlink()
        huella = hashlib.sha256(cifrado.read_bytes()).hexdigest()
        archivo_manifiesto = Path(carpeta) / (nombre + SUFIJO_MANIFIESTO)
        datos = manifiesto | {
            "archivo": nombre,
            "sha256": huella,
            "bytes": cifrado.stat().st_size,
            "segundos": round(time.monotonic() - inicio, 1),
        }
        archivo_manifiesto.write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
        destino.subir(cifrado)
        destino.subir(archivo_manifiesto)
        return nombre, cifrado.stat().st_size


@dataclass(frozen=True)
class Restauracion:
    archivo: str
    segundos: float
    tablas_abasto: int
    revision: str | None
    diferencias: dict[str, tuple[int, int]]
    """Tablas cuyas filas no coinciden con el manifiesto: (esperadas, restauradas). Vacío = aprobado."""

    @property
    def aprobada(self) -> bool:
        return not self.diferencias


def probar_restauracion(entorno: Mapping[str, str] = os.environ, archivo: str | None = None) -> Restauracion:
    """El simulacro de RF-OPS-008: descifra en memoria hacia `pg_restore` (sin copia descifrada en disco), restaura en una base
    desechable, compara con el manifiesto y borra la base."""
    privada = exigir(entorno, "RESPALDO_CLAVE_PRIVADA")
    _privada_de(privada)
    url_admin = entorno.get("RESTAURACION_ADMIN_URL", "").strip() or exigir(entorno, "BD_ADMIN_URL")
    destino = destino_de(entorno)
    if archivo is None:
        disponibles = destino.listar()
        if not disponibles:
            raise ErrorRespaldo("no hay respaldos en el destino")
        archivo = disponibles[-1]
    inicio = time.monotonic()
    base = f"abasto_restauracion_{secrets.token_hex(4)}"
    with tempfile.TemporaryDirectory(prefix="abasto-restauracion-") as carpeta:
        cifrado = Path(carpeta) / archivo
        manifiesto_ruta = Path(carpeta) / (archivo + SUFIJO_MANIFIESTO)
        destino.bajar(archivo, cifrado)
        destino.bajar(archivo + SUFIJO_MANIFIESTO, manifiesto_ruta)
        manifiesto = json.loads(manifiesto_ruta.read_text(encoding="utf-8"))
        if hashlib.sha256(cifrado.read_bytes()).hexdigest() != manifiesto.get("sha256"):
            raise ErrorRespaldo("el SHA-256 del respaldo no coincide con su manifiesto")
        with psycopg.connect(url_admin, autocommit=True) as admin:
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(base)))
        try:
            url_base = make_conninfo(url_admin, dbname=base)
            _restaurar(binario("pg_restore", entorno), entorno_pg(url_base), base, cifrado, privada)
            restaurado = _manifiesto_de(url_base)
        finally:
            with psycopg.connect(url_admin, autocommit=True) as admin:
                admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(base)))
    esperadas: dict[str, int] = manifiesto.get("filas", {})
    obtenidas = cast(dict[str, int], restaurado["filas"])
    diferencias = {
        t: (esperadas.get(t, -1), obtenidas.get(t, -1))
        for t in sorted(set(esperadas) | set(obtenidas))
        if esperadas.get(t) != obtenidas.get(t)
    }
    if restaurado["revision"] != manifiesto.get("revision"):
        diferencias["alembic_version"] = (0, 1)
    revision = cast(str | None, restaurado["revision"])
    return Restauracion(archivo, round(time.monotonic() - inicio, 1), len(obtenidas), revision, diferencias)


def _restaurar(pg_restore: str, pg_env: Mapping[str, str], base: str, cifrado: Path, privada: str) -> None:
    proceso = subprocess.Popen(  # noqa: S603
        [pg_restore, "--no-owner", "--no-privileges", "--exit-on-error", "-d", base],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=dict(pg_env),
    )
    assert proceso.stdin is not None
    try:
        with cifrado.open("rb") as entrada:
            descifrar(entrada, cast(BinaryIO, proceso.stdin), privada)
    finally:
        proceso.stdin.close()
        codigo = proceso.wait()
    if codigo != 0:
        raise ErrorRespaldo(f"pg_restore terminó con código {codigo}")


def principal(argumentos: list[str] | None = None) -> int:
    lector = argparse.ArgumentParser(description="Respaldo externo de Abasto y simulacro de restauración.")
    ordenes = lector.add_subparsers(dest="orden", required=True)
    ordenes.add_parser("generar-claves")
    ordenes.add_parser("respaldar")
    prueba = ordenes.add_parser("probar-restauracion")
    prueba.add_argument("--archivo")
    opciones = lector.parse_args(argumentos)
    try:
        if opciones.orden == "generar-claves":
            publica, privada = generar_claves()
            print(f"RESPALDO_CLAVE_PUBLICA={publica}")  # noqa: T201
            print(f"RESPALDO_CLAVE_PRIVADA={privada}")  # noqa: T201
            print("Guarda la privada SOLO en tu gestor de contraseñas y en una copia fuera de línea.")  # noqa: T201
        elif opciones.orden == "respaldar":
            nombre, tamano = respaldar()
            print(f"Respaldo listo: {nombre} ({tamano / 1_048_576:.1f} MB cifrado).")  # noqa: T201
        else:
            r = probar_restauracion(archivo=opciones.archivo)
            estado = "APROBADO" if r.aprobada else f"FALLÓ (tablas distintas: {sorted(r.diferencias)})"
            print(f"Simulacro {estado}: {r.archivo} en {r.segundos} s; {r.tablas_abasto} tablas; revisión {r.revision}.")  # noqa: T201
            return 0 if r.aprobada else 1
    except ErrorRespaldo as error:
        print(f"Falló: {error}.", file=sys.stderr)  # noqa: T201
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(principal())
