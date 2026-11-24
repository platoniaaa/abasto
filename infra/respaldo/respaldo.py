"""Respaldo externo de la base (B10; docs/operacion/respaldos.md).

    python -m infra.respaldo.respaldo respaldar [--sin-registrar]
    python -m infra.respaldo.respaldo comprobar | registrar-exito | registrar-falla       (flujo respaldo.yml)
    python -m infra.respaldo.respaldo generar-claves | huella
    python -m infra.respaldo.respaldo probar-restauracion --acepto-copia-local [--sha256 HUELLA] [--archivo NOMBRE]
    python -m infra.respaldo.respaldo restaurar --confirmar-host HOST --confirmar-proyecto REF
        [--sha256 HUELLA] [--archivo NOMBRE]
    python -m infra.respaldo.respaldo exportar-borrados --desde NOMBRE --salida ARCHIVO
    python -m infra.respaldo.respaldo despues-de-restaurar --confirmar-host HOST --confirmar-proyecto REF
        (--borrados ARCHIVO | --sin-borrados)
    python -m infra.respaldo.respaldo limpiar-simulacros

`respaldar` (RF-OPS-007): `pg_dump -Fc` de los esquemas de Abasto con el rol de solo lectura `abasto_respaldo`
(`BD_RESPALDO_URL`; con un servidor remoto exige `sslmode=verify-full` y el certificado raíz), cifrado sobre la marcha con la
clave PÚBLICA `RESPALDO_CLAVE_PUBLICA` (X25519 + AES-256-GCM; la privada nunca está en un servicio), que debe tener la huella
fijada en `clave_publica.huella`. El manifiesto (filas, revisión, catálogo) va DENTRO de lo cifrado; afuera solo quedan el
nombre, el tamaño y el SHA-256. Se sube a `RESPALDO_DESTINO`: una carpeta local o `s3://depósito/bd` (AWS S3, o Cloudflare R2 con
`RESPALDO_S3_ENDPOINT`), con la CLI `aws` y sus variables `AWS_*`. Los archivos del almacenamiento se leen con otra credencial, de
solo lectura (`ALMACENAMIENTO_AWS_*`, `entorno_almacenamiento`).

La restauración, el simulacro y los pasos posteriores están en `infra/respaldo/restauracion.py`.

Ninguna salida lleva URLs, claves ni datos: solo nombres de archivo, huellas, tamaños, conteos y tiempos.
"""

import argparse
import base64
import getpass
import hashlib
import json
import os
import re
import secrets
import shutil
import signal
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, BinaryIO, Final, cast

import psycopg
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, PublicFormat
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from infra.respaldo import catalogo

MAGIA: Final = b"ABASTORESP2"
MAGIA_MANIFIESTO: Final = b"ABASTOMANIF1"
MANIFIESTO_MAXIMO: Final = 16 * 1024 * 1024
RUTA_HUELLA: Final = Path(__file__).with_name("clave_publica.huella")
TAMANO_TROZO: Final = 4 * 1024 * 1024
PLAZO_CONEXION_SEGUNDOS: Final = 15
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


def privada_de(texto: str) -> X25519PrivateKey:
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


def huella_de_clave(clave_publica: str) -> str:
    """SHA-256 de los 32 bytes de la clave pública."""
    return hashlib.sha256(_32_bytes(clave_publica, "RESPALDO_CLAVE_PUBLICA")).hexdigest()


def exigir_clave_fijada(clave_publica: str) -> None:
    """Falla si la clave pública no es la que el fundador fijó en el repositorio: quien cambie la variable de GitHub (o de Render)
    por la suya podría leer todos los respaldos siguientes."""
    real = huella_de_clave(clave_publica)
    try:
        lineas = [x.strip() for x in RUTA_HUELLA.read_text(encoding="utf-8").splitlines()]
    except OSError:
        raise ErrorRespaldo(f"falta {RUTA_HUELLA.name}, con la huella de la clave pública") from None
    fijadas = [x for x in lineas if x and not x.startswith("#")]
    if len(fijadas) != 1 or re.fullmatch(r"[0-9a-f]{64}", fijadas[0]) is None:
        raise ErrorRespaldo(f"{RUTA_HUELLA.name} no tiene la huella: complétala con la que da `huella` y únela por un PR")
    if fijadas[0] != real:
        raise ErrorRespaldo(f"RESPALDO_CLAVE_PUBLICA no es la clave fijada en {RUTA_HUELLA.name}")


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
    privada = privada_de(clave_privada)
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


SERVIDORES_LOCALES: Final = frozenset({"localhost", "127.0.0.1", "::1"})


def partes_de(url: str, nombre: str) -> dict[str, str]:
    try:
        return {k: str(v) for k, v in conninfo_to_dict(url).items() if v is not None}
    except psycopg.ProgrammingError:
        raise ErrorRespaldo(f"{nombre} no es una URL de base válida") from None


def url_segura(entorno: Mapping[str, str], nombre: str) -> str:
    """La URL de `nombre`, lista para conectarse. Un servidor que no sea este equipo exige `sslmode=verify-full` y un certificado
    raíz que exista (`sslrootcert` de la URL o `PGSSLROOTCERT`): si no, falla antes de conectarse (06 RF-ARQ-006.CA4). Tampoco
    acepta parámetros que cambien el servidor por detrás (`hostaddr`, `service`)."""
    partes = partes_de(exigir(entorno, nombre), nombre)
    if set(partes) - set(_PG_ENV):
        raise ErrorRespaldo(f"{nombre} trae parámetros que no se admiten (solo sslmode y sslrootcert)")
    servidor = partes.get("host", "")
    if not servidor:
        raise ErrorRespaldo(f"{nombre} no dice el servidor")
    if servidor in SERVIDORES_LOCALES:
        return make_conninfo("", **partes)
    if partes.get("sslmode") != "verify-full":
        raise ErrorRespaldo(f"{nombre} debe usar sslmode=verify-full")
    raiz = partes.get("sslrootcert") or entorno.get("PGSSLROOTCERT", "").strip()
    if not raiz or not Path(raiz).is_file():
        raise ErrorRespaldo(f"{nombre} necesita el certificado raíz de la base (PGSSLROOTCERT con un archivo que exista)")
    return make_conninfo("", **(partes | {"sslrootcert": raiz}))


def entorno_pg(url: str) -> dict[str, str]:
    """Las variables PG* de `url`: la clave no queda en la línea de comandos que ven otros procesos."""
    partes = partes_de(url, "la URL de la base")
    hijo = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    hijo.update({_PG_ENV[k]: v for k, v in partes.items() if k in _PG_ENV})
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


# El texto claro de un respaldo es MAGIA_MANIFIESTO + largo u32 + manifiesto JSON + volcado. Así las filas y el catálogo van
# cifrados y autenticados con los datos, y no en el archivo de al lado.


class _ConManifiesto:
    """Lee primero el manifiesto y después `volcado`, como un solo flujo."""

    def __init__(self, manifiesto: Mapping[str, Any], volcado: BinaryIO) -> None:
        crudo = json.dumps(manifiesto, ensure_ascii=False).encode()
        self._previo = MAGIA_MANIFIESTO + struct.pack(">I", len(crudo)) + crudo
        self._volcado = volcado

    def read(self, cantidad: int) -> bytes:
        previo, self._previo = self._previo[:cantidad], self._previo[cantidad:]
        return previo + self._volcado.read(cantidad - len(previo)) if len(previo) < cantidad else previo


class SeparadorDeManifiesto:
    """Recibe el texto claro, se queda con el manifiesto y pasa el volcado a `destino`."""

    def __init__(self, destino: BinaryIO) -> None:
        self._destino = destino
        self._previo: bytes | None = b""
        self._manifiesto: dict[str, Any] | None = None

    def write(self, datos: bytes) -> int:
        if self._previo is None:
            self._destino.write(datos)
            return len(datos)
        self._previo += datos
        cabecera = len(MAGIA_MANIFIESTO) + 4
        if len(self._previo) >= cabecera:
            if not self._previo.startswith(MAGIA_MANIFIESTO):
                raise ErrorRespaldo("el respaldo no trae su manifiesto cifrado")
            largo = struct.unpack(">I", self._previo[cabecera - 4 : cabecera])[0]
            if largo > MANIFIESTO_MAXIMO:
                raise ErrorRespaldo("el manifiesto del respaldo es demasiado grande")
            if len(self._previo) >= cabecera + largo:
                self._manifiesto = json.loads(self._previo[cabecera : cabecera + largo])
                resto, self._previo = self._previo[cabecera + largo :], None
                self._destino.write(resto)
        return len(datos)

    @property
    def manifiesto(self) -> dict[str, Any]:
        if self._manifiesto is None:
            raise ErrorRespaldo("el respaldo no trae su manifiesto cifrado")
        return self._manifiesto


def detener_proceso(proceso: subprocess.Popen[bytes]) -> None:
    """Pide terminar (el envoltorio de Docker mata su contenedor con esa señal) y, si no obedece en 20 s, mata."""
    proceso.terminate()
    try:
        proceso.wait(timeout=20)
    except subprocess.TimeoutExpired:
        proceso.kill()


def _volcar_cifrado(
    url: str, foto: str, manifiesto: Mapping[str, Any], destino: Path, publica: str, entorno: Mapping[str, str]
) -> None:
    """`pg_dump` de la foto `foto`, precedido por el manifiesto y cifrado sobre la marcha. Lleva dueños y permisos, que una
    restauración de verdad necesita (RLS, funciones de puerta y roles de la aplicación)."""
    esquemas = [a for e in catalogo.ESQUEMAS for a in ("-n", e)]
    proceso = subprocess.Popen(  # noqa: S603
        [binario("pg_dump", entorno), *esquemas, "-Fc", f"--snapshot={foto}"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,  # puede nombrar el host
        env=entorno_pg(url),
    )
    assert proceso.stdout is not None
    try:
        with destino.open("wb") as salida:
            cifrar(cast(BinaryIO, _ConManifiesto(manifiesto, cast(BinaryIO, proceso.stdout))), salida, publica)
    except BaseException:
        detener_proceso(proceso)
        raise
    finally:
        proceso.stdout.close()
        codigo = proceso.wait()
    if codigo != 0:
        raise ErrorRespaldo(f"pg_dump terminó con código {codigo}")


def respaldar(entorno: Mapping[str, str] = os.environ, ahora: datetime | None = None) -> tuple[str, int]:
    """Vuelca, cifra con la clave pública fijada y sube el respaldo. Devuelve el nombre y el tamaño cifrado."""
    url = url_segura(entorno, "BD_RESPALDO_URL")
    publica = exigir(entorno, "RESPALDO_CLAVE_PUBLICA")
    exigir_clave_fijada(publica)
    destino = destino_de(entorno)
    marca = (ahora or datetime.now(UTC)).strftime("%Y%m%dT%H%M%SZ")
    nombre = f"{PREFIJO}{marca}{SUFIJO}"
    inicio = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="abasto-respaldo-") as carpeta:
        cifrado = Path(carpeta) / nombre
        with psycopg.connect(url, application_name="abasto-respaldo", connect_timeout=PLAZO_CONEXION_SEGUNDOS) as con:
            # El manifiesto y el volcado leen la misma foto: lo que se escriba mientras tanto no los hace diferir.
            con.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
            con.read_only = True
            fila = con.execute("SELECT pg_export_snapshot()").fetchone()
            assert fila is not None
            desconocidos = catalogo.esquemas_desconocidos(con)
            if desconocidos:
                raise ErrorRespaldo(
                    f"hay esquemas que el respaldo no copia ({', '.join(desconocidos)}): decide si van en catalogo.py"
                )
            manifiesto = catalogo.leer(con)
            if manifiesto["revision"] is None:
                raise ErrorRespaldo("la base no tiene las tablas de Abasto: un respaldo vacío no sirve")
            _volcar_cifrado(url, str(fila[0]), manifiesto | {"archivo": nombre}, cifrado, publica, entorno)
        huella = hashlib.sha256(cifrado.read_bytes()).hexdigest()
        archivo_manifiesto = Path(carpeta) / (nombre + SUFIJO_MANIFIESTO)
        datos = {
            "archivo": nombre,
            "sha256": huella,
            "bytes": cifrado.stat().st_size,
            "segundos": round(time.monotonic() - inicio, 1),
        }
        archivo_manifiesto.write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
        destino.subir(cifrado)
        destino.subir(archivo_manifiesto)
        return nombre, cifrado.stat().st_size


def leer_manifiesto_externo(destino: Destino, archivo: str, carpeta: Path) -> dict[str, Any]:
    """Lo que va al lado del respaldo: nombre, SHA-256, tamaño y duración. Nada de la base."""
    ruta = carpeta / (archivo + SUFIJO_MANIFIESTO)
    destino.bajar(archivo + SUFIJO_MANIFIESTO, ruta)
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except ValueError:
        datos = None
    if not isinstance(datos, dict) or datos.get("archivo") != archivo:
        raise ErrorRespaldo("el manifiesto no es el de ese respaldo")
    return datos


# ------------------------------------------------------------------------------- archivos del almacenamiento (RF-OPS-007.CA3)

SUFIJO_ARCHIVOS: Final = ".archivos.tar.cifrado"


def destino_de_archivos(entorno: Mapping[str, str]) -> Destino:
    """`RESPALDO_ARCHIVOS_DESTINO`, o el prefijo hermano `archivos/` del de la base (`s3://dep/bd` → `s3://dep/archivos`)."""
    propio = entorno.get("RESPALDO_ARCHIVOS_DESTINO", "").strip()
    if not propio:
        base = exigir(entorno, "RESPALDO_DESTINO").rstrip("/")
        if base.startswith("s3://"):
            propio = base[: -len("/bd")] + "/archivos" if base.endswith("/bd") else base + "/archivos"
        else:
            carpeta = Path(base)
            propio = str(carpeta.parent / "archivos" if carpeta.name == "bd" else carpeta / "archivos")
    return Destino(propio, entorno.get("RESPALDO_S3_ENDPOINT", "").strip() or None)


CREDENCIAL_ALMACENAMIENTO: Final = {
    "ALMACENAMIENTO_AWS_ACCESS_KEY_ID": "AWS_ACCESS_KEY_ID",
    "ALMACENAMIENTO_AWS_SECRET_ACCESS_KEY": "AWS_SECRET_ACCESS_KEY",
    "ALMACENAMIENTO_AWS_SESSION_TOKEN": "AWS_SESSION_TOKEN",
    "ALMACENAMIENTO_AWS_DEFAULT_REGION": "AWS_DEFAULT_REGION",
    "ALMACENAMIENTO_AWS_PROFILE": "AWS_PROFILE",
}
"""La credencial de SOLO LECTURA del almacenamiento de producción, aparte de la `AWS_*` que escribe los respaldos."""


def entorno_almacenamiento(entorno: Mapping[str, str]) -> dict[str, str]:
    """El entorno de `aws s3 sync` del origen: sin ninguna `AWS_*` (la credencial que escribe los respaldos) y con las
    `ALMACENAMIENTO_AWS_*` puestas como `AWS_*`. Sin perfil ni par de claves propios, falla: una sola credencial que lea
    producción y escriba los respaldos rompe la separación (revisión de seguridad A10)."""
    propio = {destino: entorno.get(origen, "").strip() for origen, destino in CREDENCIAL_ALMACENAMIENTO.items()}
    con_claves = bool(propio["AWS_ACCESS_KEY_ID"] and propio["AWS_SECRET_ACCESS_KEY"])
    if not (con_claves or propio["AWS_PROFILE"]):
        raise ErrorRespaldo(
            "falta la credencial de solo lectura del almacenamiento: ALMACENAMIENTO_AWS_PROFILE o "
            "ALMACENAMIENTO_AWS_ACCESS_KEY_ID y ALMACENAMIENTO_AWS_SECRET_ACCESS_KEY"
        )
    hijo = {k: v for k, v in os.environ.items() if not k.startswith("AWS_")}
    hijo.update({k: v for k, v in propio.items() if v})
    return hijo


def _traer_archivos(origen: str, a: Path, entorno: Mapping[str, str]) -> None:
    """Copia el almacenamiento a `a`: con `s3://`, por `aws s3 sync` con la credencial de solo lectura del almacenamiento
    (`entorno_almacenamiento`), nunca con la que escribe los respaldos; si no, una carpeta local (simulacro y pruebas)."""
    if origen.startswith("s3://"):
        endpoint = entorno.get("ALMACENAMIENTO_S3_ENDPOINT", "").strip()
        orden = [shutil.which("aws") or "aws", "s3", "sync", origen, str(a), "--only-show-errors"]
        correr([*orden, "--endpoint-url", endpoint] if endpoint else orden, entorno_almacenamiento(entorno), "aws s3 sync")
        return
    carpeta = Path(origen)
    if not carpeta.is_dir():
        raise ErrorRespaldo("RESPALDO_ARCHIVOS_ORIGEN no es una carpeta")
    shutil.copytree(carpeta, a, dirs_exist_ok=True)


def respaldar_archivos(
    entorno: Mapping[str, str] = os.environ, ahora: datetime | None = None
) -> tuple[str, int, str, int] | None:
    """Empaqueta en `.tar`, cifra con la misma clave pública y sube los archivos del almacenamiento. Devuelve nombre, tamaño
    cifrado, SHA-256 y cuántos archivos; `None` sin `RESPALDO_ARCHIVOS_ORIGEN` (todavía no hay almacenamiento de objetos).

    TODO(definitiva): solo los objetos nuevos o cambiados desde la ejecución anterior (CA3), cuando haya almacenamiento real.
    """
    origen = entorno.get("RESPALDO_ARCHIVOS_ORIGEN", "").strip()
    if not origen:
        return None
    publica = exigir(entorno, "RESPALDO_CLAVE_PUBLICA")
    exigir_clave_fijada(publica)
    destino = destino_de_archivos(entorno)
    marca = (ahora or datetime.now(UTC)).strftime("%Y%m%dT%H%M%SZ")
    nombre = f"{PREFIJO}{marca}{SUFIJO_ARCHIVOS}"
    with tempfile.TemporaryDirectory(prefix="abasto-archivos-") as carpeta:
        copia = Path(carpeta) / "archivos"
        copia.mkdir()
        _traer_archivos(origen, copia, entorno)
        cantidad = sum(1 for p in copia.rglob("*") if p.is_file())
        paquete = Path(carpeta) / "archivos.tar"
        with tarfile.open(paquete, "w") as tar:
            tar.add(copia, arcname="archivos")
        shutil.rmtree(copia)
        cifrado = Path(carpeta) / nombre
        with paquete.open("rb") as entrada, cifrado.open("wb") as salida:
            cifrar(entrada, salida, publica)
        paquete.unlink()
        huella = hashlib.sha256(cifrado.read_bytes()).hexdigest()
        tamano = cifrado.stat().st_size
        destino.subir(cifrado)
        return nombre, tamano, huella, cantidad


# ------------------------------------------------------------------------------------- registro en la base (RF-OPS-007.CA6)


def registrar_ejecucion(
    entorno: Mapping[str, str],
    *,
    tipo: str,
    exitoso: bool,
    segundos: int = 0,
    tamano_bytes: int | None = None,
    sha256: str | None = None,
    archivo: str | None = None,
    ubicacion: str | None = None,
) -> bool:
    """Deja la fila `respaldo_ejecucion` con `app.registrar_corrida_respaldo` (y la alerta `respaldo_fallido` si falló).

    Con la misma `BD_RESPALDO_URL`: `abasto_respaldo` no escribe ninguna tabla y esa función de puerta, que pone la hora del
    servidor y valida cada campo, es la única que ejecuta. El rol abre sus transacciones en solo lectura, así que esta pide
    lectura y escritura. Sin la variable devuelve `False`.
    """
    if not entorno.get("BD_RESPALDO_URL", "").strip():
        return False
    url = url_segura(entorno, "BD_RESPALDO_URL")
    with psycopg.connect(url, application_name="abasto-respaldo", connect_timeout=PLAZO_CONEXION_SEGUNDOS) as con:
        con.read_only = False
        con.execute(
            "SELECT app.registrar_corrida_respaldo(%s, %s, %s, %s, %s, %s, %s)",
            (tipo, exitoso, max(0, min(segundos, 7200)), tamano_bytes, sha256, archivo, ubicacion),
        )
    return True


def _ubicacion(destino: str | None) -> str | None:
    """Solo direcciones de depósito: una carpeta local no dice nada en el registro."""
    return destino.rstrip("/") if destino is not None and destino.startswith("s3://") else None


def _registrar(entorno: Mapping[str, str], fallas: list[str], **campos: object) -> None:
    """`registrar_ejecucion` sin cortar el cron: si la base del registro falla, queda como una falla más (el cron termina con
    código distinto de 0 y Render lo muestra), sin perder las fallas anteriores (revisión de seguridad A10)."""
    try:
        registrar_ejecucion(entorno, **campos)  # type: ignore[arg-type]
    except (ErrorRespaldo, psycopg.Error, OSError) as error:
        fallas.append(f"registro de {campos.get('tipo')}: {_motivo(error)}")


def _no_registrar(_entorno: Mapping[str, str], _fallas: list[str], **_campos: object) -> None:
    """`--sin-registrar`: el flujo de GitHub registra en un paso aparte, después de subir el artefacto."""


def respaldar_y_registrar(
    entorno: Mapping[str, str] = os.environ, ahora: datetime | None = None, *, registrar: bool = True
) -> list[str]:
    """La orden `respaldar`: base y archivos, cada uno registrado como exitoso o fallido. Devuelve las líneas de la salida; si
    algo falló, lanza `ErrorRespaldo` después de registrarlo, para que el proceso termine con código distinto de 0."""
    lineas: list[str] = []
    anotar = _registrar if registrar else _no_registrar
    fallas: list[str] = []
    inicio = time.monotonic()
    try:
        nombre, tamano = respaldar(entorno, ahora)
        huella = _huella_subida(entorno, nombre)
    except (ErrorRespaldo, OSError, psycopg.Error) as error:
        anotar(entorno, fallas, tipo="dump_bd", exitoso=False, segundos=int(time.monotonic() - inicio))
        fallas.append(f"base: {_motivo(error)}")
    else:
        anotar(
            entorno,
            fallas,
            tipo="dump_bd",
            exitoso=True,
            segundos=int(time.monotonic() - inicio),
            tamano_bytes=tamano,
            sha256=huella,
            archivo=nombre,
            ubicacion=_ubicacion(entorno.get("RESPALDO_DESTINO", "").strip()),
        )
        lineas.append(f"Respaldo listo: {nombre} ({tamano / 1_048_576:.1f} MB cifrado, SHA-256 {huella}).")
    inicio = time.monotonic()
    try:
        archivos = respaldar_archivos(entorno, ahora)
    except (ErrorRespaldo, OSError, tarfile.TarError) as error:
        anotar(entorno, fallas, tipo="archivos", exitoso=False, segundos=int(time.monotonic() - inicio))
        fallas.append(f"archivos: {_motivo(error)}")
    else:
        if archivos is not None:
            nombre, tamano, huella, cantidad = archivos
            anotar(
                entorno,
                fallas,
                tipo="archivos",
                exitoso=True,
                segundos=int(time.monotonic() - inicio),
                tamano_bytes=tamano,
                sha256=huella,
                archivo=nombre,
                ubicacion=_ubicacion(destino_de_archivos(entorno).texto),
            )
            lineas.append(f"Archivos listos: {nombre} ({cantidad} archivos, {tamano / 1_048_576:.1f} MB cifrado).")
    if fallas:
        raise ErrorRespaldo("; ".join(fallas))
    return lineas


def _huella_subida(entorno: Mapping[str, str], nombre: str) -> str:
    with tempfile.TemporaryDirectory(prefix="abasto-registro-") as carpeta:
        return str(leer_manifiesto_externo(destino_de(entorno), nombre, Path(carpeta)).get("sha256"))


# ------------------------------------------------------------------------- flujo de GitHub Actions (respaldo.yml, planes gratis)
# El flujo separa los pasos: `comprobar`, `respaldar` (sin registrar) hacia una carpeta, subir el artefacto y, solo si la subida
# terminó bien, `registrar-exito`. Así la señal de «último respaldo exitoso» nunca se adelanta al artefacto.


def _exigir_rol(entorno: Mapping[str, str], nombre: str, rol: str) -> None:
    usuario = partes_de(url_segura(entorno, nombre), nombre).get("user", "")
    if usuario != rol and not usuario.startswith(f"{rol}."):  # Supavisor: `<rol>.<proyecto>`
        raise ErrorRespaldo(f"{nombre} debe usar el rol {rol}")


def comprobar_entorno(entorno: Mapping[str, str]) -> None:
    """Falla cerrado, antes de leer nada, si falta un secreto, no sirve o la clave privada llegó adonde no debe."""
    if entorno.get("RESPALDO_CLAVE_PRIVADA", "").strip():
        raise ErrorRespaldo("RESPALDO_CLAVE_PRIVADA no puede estar donde se hace el respaldo: bórrala de aquí")
    _exigir_rol(entorno, "BD_RESPALDO_URL", "abasto_respaldo")
    exigir_clave_fijada(exigir(entorno, "RESPALDO_CLAVE_PUBLICA"))
    destino_de(entorno)


def registrar_exito(entorno: Mapping[str, str], ahora: datetime | None = None) -> tuple[str, str]:
    """Registra el respaldo más nuevo de `RESPALDO_DESTINO` (una carpeta), ya subido a `RESPALDO_UBICACION`. Devuelve su nombre y
    su SHA-256, que queda en el resumen de la corrida como registro independiente del artefacto."""
    exigir(entorno, "BD_RESPALDO_URL")
    ubicacion = exigir(entorno, "RESPALDO_UBICACION")
    destino = destino_de(entorno)
    disponibles = destino.listar()
    if not disponibles:
        raise ErrorRespaldo("no hay respaldos en el destino")
    archivo = disponibles[-1]
    with tempfile.TemporaryDirectory(prefix="abasto-registro-") as carpeta:
        cifrado = Path(carpeta) / archivo
        destino.bajar(archivo, cifrado)
        externo = leer_manifiesto_externo(destino, archivo, Path(carpeta))
        huella = hashlib.sha256(cifrado.read_bytes()).hexdigest()
        tamano = cifrado.stat().st_size
    if huella != externo.get("sha256"):
        raise ErrorRespaldo("el SHA-256 del respaldo no coincide con su manifiesto")
    iniciado = datetime.strptime(archivo[len(PREFIJO) : -len(SUFIJO)], "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
    pasado = (ahora or datetime.now(UTC)) - iniciado
    if pasado > timedelta(hours=2):
        raise ErrorRespaldo("el respaldo de la carpeta no es de esta corrida")
    registrar_ejecucion(
        entorno,
        tipo="dump_bd",
        exitoso=True,
        segundos=int(pasado.total_seconds()),
        tamano_bytes=tamano,
        sha256=huella,
        archivo=archivo,
        ubicacion=ubicacion,
    )
    return archivo, huella


def registrar_falla(entorno: Mapping[str, str]) -> None:
    exigir(entorno, "BD_RESPALDO_URL")
    ubicacion = entorno.get("RESPALDO_UBICACION", "").strip() or None
    registrar_ejecucion(entorno, tipo="dump_bd", exitoso=False, ubicacion=ubicacion)


def _para_restaurar(entorno: Mapping[str, str]) -> dict[str, str]:
    """El PostgreSQL portátil del equipo y la clave privada, que se pide sin mostrarla: así no queda en el historial."""
    from infra.local.bd_local import carpeta_binarios_pg  # noqa: PLC0415 -- la imagen del cron no lleva infra/local

    completo = dict(entorno)
    binarios = carpeta_binarios_pg(completo)
    if binarios is not None:
        completo["ABASTO_PG_BIN"] = str(binarios)
    if not completo.get("RESPALDO_CLAVE_PRIVADA", "").strip() and sys.stdin is not None and sys.stdin.isatty():
        completo["RESPALDO_CLAVE_PRIVADA"] = getpass.getpass("RESPALDO_CLAVE_PRIVADA (no se muestra): ")
    return completo


def _motivo(error: BaseException) -> str:
    """El mensaje si es nuestro (nunca lleva una URL ni una clave); de los demás, solo el tipo."""
    return str(error) if isinstance(error, ErrorRespaldo) else type(error).__name__


def _lector() -> argparse.ArgumentParser:
    lector = argparse.ArgumentParser(description="Respaldo externo de Abasto y su restauración.")
    ordenes = lector.add_subparsers(dest="orden", required=True)
    for nombre in ("generar-claves", "huella", "comprobar", "registrar-exito", "registrar-falla", "limpiar-simulacros"):
        ordenes.add_parser(nombre)
    de_respaldo = ordenes.add_parser("respaldar")
    de_respaldo.add_argument("--sin-registrar", action="store_true", help="lo registra después `registrar-exito`")
    prueba = ordenes.add_parser("probar-restauracion")
    prueba.add_argument("--acepto-copia-local", action="store_true")
    verdadera = ordenes.add_parser("restaurar")
    for orden in (prueba, verdadera):
        orden.add_argument("--archivo")
        orden.add_argument("--sha256")
    exportar = ordenes.add_parser("exportar-borrados")
    exportar.add_argument("--desde", required=True)
    exportar.add_argument("--salida", required=True, type=Path)
    despues = ordenes.add_parser("despues-de-restaurar")
    for orden in (verdadera, despues):
        orden.add_argument("--confirmar-host", required=True)
        orden.add_argument("--confirmar-proyecto", required=True, help="el REF de Supabase; `local` en este equipo")
    cuales = despues.add_mutually_exclusive_group(required=True)
    cuales.add_argument("--borrados", type=Path)
    cuales.add_argument("--sin-borrados", action="store_true")
    return lector


def _restaurar_o_probar(opciones: argparse.Namespace) -> int:
    from infra.respaldo import restauracion  # noqa: PLC0415 -- la imagen del cron solo respalda

    entorno = _para_restaurar(os.environ)
    if opciones.orden == "restaurar":
        r = restauracion.restaurar(
            entorno, opciones.confirmar_host, opciones.confirmar_proyecto, opciones.archivo, sha256=opciones.sha256
        )
    else:
        # Que una señal de término también borre el clúster: los `finally` corren con SystemExit.
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
        r = restauracion.probar_restauracion(
            entorno, opciones.archivo, sha256=opciones.sha256, acepta_copia_local=opciones.acepto_copia_local
        )
    que, aprobado = ("Restauración", "COMPLETA") if opciones.orden == "restaurar" else ("Simulacro", "APROBADO")
    estado = aprobado if r.aprobada else f"FALLÓ (no coincide: {sorted(r.diferencias)})"
    print(f"{que} {estado}: {r.archivo} en {r.segundos} s; {r.tablas_abasto} tablas; revisión {r.revision}.")  # noqa: T201
    return 0 if r.aprobada else 1


def _despues(opciones: argparse.Namespace) -> None:
    from infra.respaldo import cluster_desechable, restauracion  # noqa: PLC0415 -- la imagen del cron solo respalda

    if opciones.orden == "exportar-borrados":
        datos = restauracion.exportar_borrados(os.environ, opciones.desde)
        opciones.salida.write_text(json.dumps(datos, indent=2), encoding="utf-8")
        print("Borrados: " + ", ".join(f"{k}: {len(v)}" for k, v in datos.items()) + ".")  # noqa: T201
    elif opciones.orden == "despues-de-restaurar":
        cuentas = restauracion.despues_de_restaurar(
            os.environ, opciones.confirmar_host, opciones.confirmar_proyecto, opciones.borrados
        )
        print(", ".join(f"{k}: {v}" for k, v in cuentas.items()) + ".")  # noqa: T201
    else:
        print(f"Simulacros borrados: {cluster_desechable.limpiar_restos(os.environ)}.")  # noqa: T201


def principal(argumentos: list[str] | None = None) -> int:
    opciones = _lector().parse_args(argumentos)
    try:
        if opciones.orden == "generar-claves":
            publica, privada = generar_claves()
            print(f"RESPALDO_CLAVE_PUBLICA={publica}")  # noqa: T201
            print(f"RESPALDO_CLAVE_PRIVADA={privada}")  # noqa: T201
            print(f"Huella para {RUTA_HUELLA.name}: {huella_de_clave(publica)}")  # noqa: T201
            print("Guarda la privada SOLO en tu gestor de contraseñas y en una copia fuera de línea.")  # noqa: T201
        elif opciones.orden == "huella":
            print(huella_de_clave(exigir(os.environ, "RESPALDO_CLAVE_PUBLICA")))  # noqa: T201
        elif opciones.orden == "comprobar":
            comprobar_entorno(os.environ)
            print("Configuración del respaldo completa.")  # noqa: T201
        elif opciones.orden == "respaldar":
            for linea in respaldar_y_registrar(registrar=not opciones.sin_registrar):
                print(linea)  # noqa: T201
        elif opciones.orden == "registrar-exito":
            archivo, huella = registrar_exito(os.environ)
            print(f"Registrado: {archivo} · SHA-256 {huella}")  # noqa: T201
        elif opciones.orden == "registrar-falla":
            registrar_falla(os.environ)
            print("Falla registrada.")  # noqa: T201
        elif opciones.orden in ("restaurar", "probar-restauracion"):
            return _restaurar_o_probar(opciones)
        else:
            _despues(opciones)
    except ErrorRespaldo as error:
        print(f"Falló: {error}.", file=sys.stderr)  # noqa: T201
        return 1
    except (OSError, psycopg.Error) as error:
        # El mensaje de psycopg puede nombrar el servidor o el usuario: solo el tipo.
        print(f"Falló: {type(error).__name__}.", file=sys.stderr)  # noqa: T201
        return 1
    return 0


if __name__ == "__main__":
    # Como módulo propio: `restauracion` importa este archivo por su nombre y debe ver las mismas clases.
    from infra.respaldo.respaldo import principal as _principal

    sys.exit(_principal())
