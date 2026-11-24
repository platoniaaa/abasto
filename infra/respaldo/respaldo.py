"""Respaldo externo de la base y prueba de restauración (B10; docs/operacion/respaldos.md).

    python -m infra.respaldo.respaldo respaldar
    python -m infra.respaldo.respaldo probar-restauracion [--archivo NOMBRE]
    python -m infra.respaldo.respaldo restaurar --confirmar-host HOST [--archivo NOMBRE]
    python -m infra.respaldo.respaldo comprobar | registrar-exito | registrar-falla   (flujo respaldo.yml)
    python -m infra.respaldo.respaldo generar-claves

`respaldar` (RF-OPS-007): `pg_dump -Fc` de los esquemas de Abasto con el rol de solo lectura `abasto_respaldo`
(`BD_RESPALDO_URL`; con un servidor remoto exige `sslmode=verify-full` y el certificado raíz), cifrado sobre la marcha (el volcado
en claro nunca toca el disco) con la clave PÚBLICA `RESPALDO_CLAVE_PUBLICA` (X25519 + AES-256-GCM; la privada nunca está en un
servicio) y subido con su manifiesto (filas por tabla, revisión de Alembic, SHA-256) a `RESPALDO_DESTINO`: una carpeta local
(simulacro) o `s3://depósito/bd` (AWS S3, o Cloudflare R2 con `RESPALDO_S3_ENDPOINT`), con la CLI `aws` y sus variables `AWS_*`.
Los archivos del almacenamiento se leen con otra credencial, de solo lectura (`ALMACENAMIENTO_AWS_*`, `entorno_almacenamiento`).

`probar-restauracion` (RF-OPS-008): trae el respaldo más nuevo (o `--archivo`), lo descifra en memoria con
`RESPALDO_CLAVE_PRIVADA` directo hacia `pg_restore` (nunca queda una copia descifrada en disco), lo restaura en una base
desechable de `RESTAURACION_ADMIN_URL` (en local, `BD_ADMIN_URL`), compara filas, revisión, RLS, dueños y permisos con
el manifiesto, mide cuánto demoró y borra la base. Nunca restaura sobre la base de producción.

`restaurar` es la restauración de verdad, en una base NUEVA (`RESTAURACION_URL`, rol `abasto_migraciones`): se niega si ya existe
alguno de los esquemas de Abasto y exige repetir el servidor en `--confirmar-host`. Corre en una sola transacción.

Ninguna salida lleva URLs, claves ni datos: solo nombres de archivo, tamaños, conteos y tiempos.
"""

import argparse
import base64
import contextlib
import getpass
import hashlib
import json
import os
import re
import secrets
import shutil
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
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

ESQUEMAS: Final = ("abasto", "app", "better_auth", "procrastinate")
MAGIA: Final = b"ABASTORESP2"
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


_SERVIDORES_LOCALES: Final = frozenset({"localhost", "127.0.0.1", "::1"})


def _partes_de(url: str, nombre: str) -> dict[str, str]:
    try:
        return {k: str(v) for k, v in conninfo_to_dict(url).items() if v is not None}
    except psycopg.ProgrammingError:
        raise ErrorRespaldo(f"{nombre} no es una URL de base válida") from None


def url_segura(entorno: Mapping[str, str], nombre: str) -> str:
    """La URL de `nombre`, lista para conectarse. Un servidor que no sea este equipo exige `sslmode=verify-full` y un certificado
    raíz que exista (`sslrootcert` de la URL o `PGSSLROOTCERT`): si no, falla antes de conectarse (06 RF-ARQ-006.CA4). Tampoco
    acepta parámetros que cambien el servidor por detrás (`hostaddr`, `service`)."""
    partes = _partes_de(exigir(entorno, nombre), nombre)
    if set(partes) - set(_PG_ENV):
        raise ErrorRespaldo(f"{nombre} trae parámetros que no se admiten (solo sslmode y sslrootcert)")
    servidor = partes.get("host", "")
    if not servidor:
        raise ErrorRespaldo(f"{nombre} no dice el servidor")
    if servidor in _SERVIDORES_LOCALES:
        return make_conninfo("", **partes)
    if partes.get("sslmode") != "verify-full":
        raise ErrorRespaldo(f"{nombre} debe usar sslmode=verify-full")
    raiz = partes.get("sslrootcert") or entorno.get("PGSSLROOTCERT", "").strip()
    if not raiz or not Path(raiz).is_file():
        raise ErrorRespaldo(f"{nombre} necesita el certificado raíz de la base (PGSSLROOTCERT con un archivo que exista)")
    return make_conninfo("", **(partes | {"sslrootcert": raiz}))


def entorno_pg(url: str) -> dict[str, str]:
    """Las variables PG* de `url`: la clave no queda en la línea de comandos que ven otros procesos."""
    partes = _partes_de(url, "la URL de la base")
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


# Por tabla: RLS activa y forzada, dueño, políticas y permisos; por función: dueño, SECURITY DEFINER y permisos. Solo el catálogo.
_SEGURIDAD: Final = """
SELECT 'tabla ' || n.nspname || '.' || c.relname,
       concat_ws('|', c.relrowsecurity, c.relforcerowsecurity, pg_get_userbyid(c.relowner),
         (SELECT md5(string_agg(p::text, ';' ORDER BY p.policyname)) FROM pg_policies p
           WHERE p.schemaname = n.nspname AND p.tablename = c.relname),
         (SELECT md5(string_agg(x.linea, ';' ORDER BY x.linea)) FROM (
            SELECT concat_ws(',', a.grantee::regrole, a.privilege_type, a.is_grantable) AS linea
              FROM aclexplode(coalesce(c.relacl, acldefault('r', c.relowner))) a
            UNION ALL
            SELECT concat_ws(',', t.attname, a.grantee::regrole, a.privilege_type)
              FROM pg_attribute t CROSS JOIN LATERAL aclexplode(t.attacl) a
             WHERE t.attrelid = c.oid AND t.attacl IS NOT NULL) x))
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
 WHERE c.relkind IN ('r', 'p') AND n.nspname = ANY (%(esquemas)s)
UNION ALL
SELECT 'esquema ' || n.nspname,
       concat_ws('|', pg_get_userbyid(n.nspowner),
         (SELECT md5(string_agg(concat_ws(',', a.grantee::regrole, a.privilege_type), ';'
                                ORDER BY a.grantee::regrole::text, a.privilege_type))
            FROM aclexplode(coalesce(n.nspacl, acldefault('n', n.nspowner))) a))
  FROM pg_namespace n WHERE n.nspname = ANY (%(esquemas)s)
UNION ALL
SELECT 'funcion ' || n.nspname || '.' || f.proname || '(' || pg_get_function_identity_arguments(f.oid) || ')',
       concat_ws('|', pg_get_userbyid(f.proowner), f.prosecdef, f.proconfig::text,
         (SELECT md5(string_agg(concat_ws(',', a.grantee::regrole, a.privilege_type), ';'
                                ORDER BY a.grantee::regrole::text, a.privilege_type))
            FROM aclexplode(coalesce(f.proacl, acldefault('f', f.proowner))) a))
  FROM pg_proc f JOIN pg_namespace n ON n.oid = f.pronamespace WHERE n.nspname = ANY (%(esquemas)s)
"""


def _leer_manifiesto(con: psycopg.Connection[Any]) -> dict[str, Any]:
    """Filas por tabla (las de `abasto` sin prefijo; las de los demás esquemas en `filas_otros`), revisión de Alembic y la foto
    de seguridad del catálogo. Se lee con un rol que ve todas las filas."""
    lista = con.execute(
        "SELECT schemaname, tablename FROM pg_tables WHERE schemaname = ANY (%s) ORDER BY 1, 2", (list(ESQUEMAS),)
    ).fetchall()
    filas: dict[str, int] = {}
    otros: dict[str, int] = {}
    for esquema, tabla in lista:
        fila = con.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(esquema, tabla))).fetchone()
        cuenta = int(fila[0]) if fila else 0
        if esquema == "abasto":
            filas[tabla] = cuenta
        else:
            otros[f"{esquema}.{tabla}"] = cuenta
    revision = None
    if "alembic_version" in filas:
        revision = con.execute("SELECT version_num FROM abasto.alembic_version").fetchone()
    # Sin ningún esquema en el camino, los nombres que arma el catálogo (políticas) salen siempre completos.
    con.execute("SET LOCAL search_path = ''")
    seguridad = {str(k): str(v) for k, v in con.execute(_SEGURIDAD, {"esquemas": list(ESQUEMAS)})}
    return {
        "revision": revision[0] if revision else None,
        "filas": filas,
        "filas_otros": otros,
        "seguridad": seguridad,
    }


def _volcar_cifrado(url: str, foto: str, destino: Path, publica: str, entorno: Mapping[str, str]) -> None:
    """`pg_dump` de la foto `foto`, cifrado sobre la marcha: el volcado en claro nunca toca el disco. Lleva dueños y permisos,
    que una restauración de verdad necesita (RLS, funciones de puerta y roles de la aplicación)."""
    esquemas = [a for e in ESQUEMAS for a in ("-n", e)]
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
            cifrar(cast(BinaryIO, proceso.stdout), salida, publica)
    except BaseException:
        proceso.kill()
        raise
    finally:
        proceso.stdout.close()
        codigo = proceso.wait()
    if codigo != 0:
        raise ErrorRespaldo(f"pg_dump terminó con código {codigo}")


def respaldar(entorno: Mapping[str, str] = os.environ, ahora: datetime | None = None) -> tuple[str, int]:
    """Vuelca, cifra con la clave pública y sube el respaldo y su manifiesto. Devuelve el nombre y el tamaño cifrado."""
    url = url_segura(entorno, "BD_RESPALDO_URL")
    publica = exigir(entorno, "RESPALDO_CLAVE_PUBLICA")
    _publica_de(publica)  # falla antes de volcar si la clave no sirve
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
            manifiesto = _leer_manifiesto(con)
            if manifiesto["revision"] is None:
                raise ErrorRespaldo("la base no tiene las tablas de Abasto: un respaldo vacío no sirve")
            _volcar_cifrado(url, str(fila[0]), cifrado, publica, entorno)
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
    diferencias: dict[str, tuple[object, object]]
    """Lo que difiere del manifiesto (filas, revisión, RLS, dueños o permisos): (esperado, restaurado). Vacío = aprobado."""

    @property
    def aprobada(self) -> bool:
        return not self.diferencias


def _diferencias(manifiesto: Mapping[str, Any], restaurado: Mapping[str, Any]) -> dict[str, tuple[object, object]]:
    diferencias: dict[str, tuple[object, object]] = {}
    for grupo in ("filas", "filas_otros", "seguridad"):
        if grupo not in manifiesto and grupo != "filas":
            continue  # respaldo anterior al formato con todos los esquemas
        esperadas, obtenidas = manifiesto.get(grupo, {}), restaurado[grupo]
        for clave in sorted(set(esperadas) | set(obtenidas)):
            if esperadas.get(clave) != obtenidas.get(clave):
                diferencias[clave] = (esperadas.get(clave), obtenidas.get(clave))
    if restaurado["revision"] != manifiesto.get("revision"):
        diferencias["revision"] = (manifiesto.get("revision"), restaurado["revision"])
    return diferencias


def _bajar_comprobado(destino: Destino, archivo: str | None, carpeta: Path) -> tuple[str, Path, dict[str, Any]]:
    """El respaldo pedido (o el más nuevo) en `carpeta`, con su manifiesto y su SHA-256 comprobado."""
    if archivo is None:
        disponibles = destino.listar()
        if not disponibles:
            raise ErrorRespaldo("no hay respaldos en el destino")
        archivo = disponibles[-1]
    cifrado, ruta_manifiesto = carpeta / archivo, carpeta / (archivo + SUFIJO_MANIFIESTO)
    destino.bajar(archivo, cifrado)
    destino.bajar(archivo + SUFIJO_MANIFIESTO, ruta_manifiesto)
    manifiesto: dict[str, Any] = json.loads(ruta_manifiesto.read_text(encoding="utf-8"))
    if hashlib.sha256(cifrado.read_bytes()).hexdigest() != manifiesto.get("sha256"):
        raise ErrorRespaldo("el SHA-256 del respaldo no coincide con su manifiesto")
    return archivo, cifrado, manifiesto


def probar_restauracion(entorno: Mapping[str, str] = os.environ, archivo: str | None = None) -> Restauracion:
    """El simulacro de RF-OPS-008: descifra en memoria hacia `pg_restore` (sin copia descifrada en disco), restaura en una base
    desechable, compara con el manifiesto y borra la base. El servidor debe tener los roles de Abasto (el local los tiene)."""
    privada = exigir(entorno, "RESPALDO_CLAVE_PRIVADA")
    _privada_de(privada)
    url_admin = url_segura(
        entorno, "RESTAURACION_ADMIN_URL" if entorno.get("RESTAURACION_ADMIN_URL", "").strip() else "BD_ADMIN_URL"
    )
    destino = destino_de(entorno)
    inicio = time.monotonic()
    base = f"abasto_restauracion_{secrets.token_hex(4)}"
    with tempfile.TemporaryDirectory(prefix="abasto-restauracion-") as carpeta:
        archivo, cifrado, manifiesto = _bajar_comprobado(destino, archivo, Path(carpeta))
        with psycopg.connect(url_admin, autocommit=True) as admin:
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(base)))
        try:
            url_base = make_conninfo(url_admin, dbname=base)
            _restaurar(url_base, cifrado, privada, Path(carpeta), entorno)
            with psycopg.connect(url_base) as con:
                restaurado = _leer_manifiesto(con)
        finally:
            with psycopg.connect(url_admin, autocommit=True) as admin:
                admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(base)))
    return _resultado(archivo, inicio, manifiesto, restaurado)


def restaurar(entorno: Mapping[str, str], confirmar_host: str, archivo: str | None = None) -> Restauracion:
    """La restauración de verdad, en una base nueva (`RESTAURACION_URL`, rol `abasto_migraciones`, sin superusuario)."""
    privada = exigir(entorno, "RESPALDO_CLAVE_PRIVADA")
    _privada_de(privada)
    url = url_segura(entorno, "RESTAURACION_URL")
    if _partes_de(url, "RESTAURACION_URL").get("host") != confirmar_host:
        raise ErrorRespaldo("--confirmar-host no es el servidor de RESTAURACION_URL: no se toca nada")
    inicio = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="abasto-restauracion-") as carpeta:
        archivo, cifrado, manifiesto = _bajar_comprobado(destino_de(entorno), archivo, Path(carpeta))
        _restaurar(url, cifrado, privada, Path(carpeta), entorno)
        with psycopg.connect(url) as con:
            restaurado = _leer_manifiesto(con)
    return _resultado(archivo, inicio, manifiesto, restaurado)


def _resultado(archivo: str, inicio: float, manifiesto: Mapping[str, Any], restaurado: Mapping[str, Any]) -> Restauracion:
    return Restauracion(
        archivo,
        round(time.monotonic() - inicio, 1),
        len(restaurado["filas"]),
        restaurado["revision"],
        _diferencias(manifiesto, restaurado),
    )


def _alimentar(orden: list[str], pg_env: Mapping[str, str], cifrado: Path, privada: str, salida: Path | None = None) -> None:
    """Corre `pg_restore` con el respaldo descifrado por la entrada estándar. Si el descifrado falla (clave, corte o alteración)
    mata el proceso: con `--single-transaction` no queda nada aplicado. `salida` guarda su salida estándar (la lista)."""
    with (salida or Path(os.devnull)).open("wb") as hacia:
        proceso = subprocess.Popen(  # noqa: S603
            orden, stdin=subprocess.PIPE, stdout=hacia, stderr=subprocess.DEVNULL, env=dict(pg_env)
        )
        assert proceso.stdin is not None
        try:
            with cifrado.open("rb") as entrada:
                descifrar(entrada, cast(BinaryIO, proceso.stdin), privada)
            proceso.stdin.close()
        except OSError:
            # `pg_restore` dejó de leer: `--list` solo lee la cabecera; en otro caso, su código de salida lo dice.
            with contextlib.suppress(OSError):
                proceso.stdin.close()
        except BaseException:
            proceso.kill()
            with contextlib.suppress(OSError):
                proceso.stdin.close()
            raise
        finally:
            codigo = proceso.wait()
    if codigo != 0:
        raise ErrorRespaldo(f"pg_restore terminó con código {codigo}")


_DUENO: Final = "abasto_owner"
_PUERTA: Final = "abasto_puerta"
ROLES: Final = (_DUENO, _PUERTA, "abasto_migraciones", "abasto_api", "abasto_worker", "abasto_auth", "abasto_respaldo")
_LINEA_DE_ESQUEMA: Final = re.compile(r"^\d+; \d+ \d+ SCHEMA - ")


def _restaurar(url: str, cifrado: Path, privada: str, carpeta: Path, entorno: Mapping[str, str]) -> None:
    """Restaura en la base de `url`, que no puede tener ningún esquema de Abasto.

    Sin superusuario (Supabase), pasar una función de puerta a `abasto_puerta` exige que ese rol tenga `CREATE` en el esquema, y
    el volcado nunca lo da (las migraciones lo dan solo un momento, `dar_a_la_puerta`). Por eso los esquemas se crean antes, con
    ese permiso de paso, `pg_restore` se salta sus `CREATE SCHEMA`, y al final se quita.
    """
    pg_restore, pg_env = binario("pg_restore", entorno), entorno_pg(url)
    base = _partes_de(url, "la URL de la base").get("dbname", "")
    lista = carpeta / "lista.txt"
    _alimentar([pg_restore, "--list"], pg_env, cifrado, privada, lista)
    lineas = lista.read_text(encoding="utf-8").splitlines()
    lista.write_text(
        "\n".join(("; " if _LINEA_DE_ESQUEMA.match(x) else "") + x for x in lineas) + "\n", encoding="utf-8", newline="\n"
    )
    with psycopg.connect(url, autocommit=True) as con:
        presentes = {str(f[0]) for f in con.execute("SELECT rolname FROM pg_roles WHERE rolname = ANY (%s)", (list(ROLES),))}
        if presentes != set(ROLES):
            raise ErrorRespaldo(f"al servidor le faltan roles de Abasto ({', '.join(sorted(set(ROLES) - presentes))})")
        if con.execute("SELECT 1 FROM pg_namespace WHERE nspname = ANY (%s)", (list(ESQUEMAS),)).fetchone():
            raise ErrorRespaldo("la base ya tiene esquemas de Abasto: se restaura solo en una base nueva")
        with con.transaction():
            for esquema in ESQUEMAS:
                nombre = sql.Identifier(esquema)
                con.execute(sql.SQL("CREATE SCHEMA {} AUTHORIZATION {}").format(nombre, sql.Identifier(_DUENO)))
                con.execute(sql.SQL("GRANT CREATE ON SCHEMA {} TO {}").format(nombre, sql.Identifier(_PUERTA)))
    try:
        _alimentar([pg_restore, "--single-transaction", "-L", str(lista), "-d", base], pg_env, cifrado, privada)
    except BaseException:
        # Los esquemas están vacíos (una sola transacción): se quitan para poder reintentar.
        with contextlib.suppress(psycopg.Error), psycopg.connect(url, autocommit=True) as con:
            for esquema in ESQUEMAS:
                con.execute(sql.SQL("DROP SCHEMA {}").format(sql.Identifier(esquema)))
        raise
    with psycopg.connect(url, autocommit=True) as con:
        for esquema in ESQUEMAS:
            con.execute(sql.SQL("REVOKE CREATE ON SCHEMA {} FROM {}").format(sql.Identifier(esquema), sql.Identifier(_PUERTA)))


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
    _publica_de(publica)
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
    estado: str,
    iniciado_en: datetime,
    tamano_bytes: int | None = None,
    sha256: str | None = None,
    ubicacion: str | None = None,
    detalle: Mapping[str, object] | None = None,
) -> bool:
    """Deja la fila `respaldo_ejecucion` con `app.registrar_respaldo` (y la alerta `respaldo_fallido` si falló).

    Con la misma `BD_RESPALDO_URL`: `abasto_respaldo` no escribe ninguna tabla y esa función de puerta es la única que ejecuta
    para escribir. El rol abre sus transacciones en solo lectura, así que esta pide lectura y escritura. Sin la variable devuelve
    `False`. La ubicación nunca lleva credenciales.
    """
    if not entorno.get("BD_RESPALDO_URL", "").strip():
        return False
    url = url_segura(entorno, "BD_RESPALDO_URL")
    with psycopg.connect(url, application_name="abasto-respaldo", connect_timeout=PLAZO_CONEXION_SEGUNDOS) as con:
        con.read_only = False
        con.execute(
            "SELECT app.registrar_respaldo(%s, %s, %s, now(), %s, %s, %s, %s::jsonb)",
            (tipo, estado, iniciado_en, tamano_bytes, sha256, ubicacion, json.dumps(dict(detalle or {}), ensure_ascii=False)),
        )
    return True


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
    """La orden `respaldar` del cron: base y archivos, cada uno registrado como `exitoso` o `fallido`. Devuelve las líneas de la
    salida; si algo falló, lanza `ErrorRespaldo` después de registrarlo, para que el cron termine con código distinto de 0."""
    lineas: list[str] = []
    anotar = _registrar if registrar else _no_registrar
    fallas: list[str] = []
    destino = entorno.get("RESPALDO_DESTINO", "").strip() or None
    inicio = ahora or datetime.now(UTC)
    try:
        nombre, tamano = respaldar(entorno, ahora)
    except (ErrorRespaldo, OSError, psycopg.Error) as error:
        anotar(entorno, fallas, tipo="dump_bd", estado="fallido", iniciado_en=inicio, detalle={"error": _motivo(error)})
        fallas.append(f"base: {_motivo(error)}")
    else:
        anotar(
            entorno,
            fallas,
            tipo="dump_bd",
            estado="exitoso",
            iniciado_en=inicio,
            tamano_bytes=tamano,
            ubicacion=None if destino is None else f"{destino.rstrip('/')}/{nombre}",
        )
        lineas.append(f"Respaldo listo: {nombre} ({tamano / 1_048_576:.1f} MB cifrado).")
    inicio_archivos = datetime.now(UTC)
    try:
        archivos = respaldar_archivos(entorno, ahora)
    except (ErrorRespaldo, OSError, tarfile.TarError) as error:
        anotar(entorno, fallas, tipo="archivos", estado="fallido", iniciado_en=inicio_archivos, detalle={"error": _motivo(error)})
        fallas.append(f"archivos: {_motivo(error)}")
    else:
        if archivos is not None:
            nombre, tamano, huella, cantidad = archivos
            anotar(
                entorno,
                fallas,
                tipo="archivos",
                estado="exitoso",
                iniciado_en=inicio_archivos,
                tamano_bytes=tamano,
                sha256=huella,
                ubicacion=f"{destino_de_archivos(entorno).texto.rstrip('/')}/{nombre}",
                detalle={"archivos": cantidad},
            )
            lineas.append(f"Archivos listos: {nombre} ({cantidad} archivos, {tamano / 1_048_576:.1f} MB cifrado).")
    if fallas:
        raise ErrorRespaldo("; ".join(fallas))
    return lineas


# ------------------------------------------------------------------------- flujo de GitHub Actions (respaldo.yml, planes gratis)
# El flujo separa los pasos: `comprobar`, `respaldar` (sin registrar) hacia una carpeta, subir el artefacto y, solo si la subida
# terminó bien, `registrar-exito`. Así la señal de «último respaldo exitoso» nunca se adelanta al artefacto.


def _exigir_rol(entorno: Mapping[str, str], nombre: str, rol: str) -> None:
    usuario = _partes_de(url_segura(entorno, nombre), nombre).get("user", "")
    if usuario != rol and not usuario.startswith(f"{rol}."):  # Supavisor: `<rol>.<proyecto>`
        raise ErrorRespaldo(f"{nombre} debe usar el rol {rol}")


def comprobar_entorno(entorno: Mapping[str, str]) -> None:
    """Falla cerrado, antes de leer nada, si falta un secreto, no sirve o la clave privada llegó adonde no debe."""
    if entorno.get("RESPALDO_CLAVE_PRIVADA", "").strip():
        raise ErrorRespaldo("RESPALDO_CLAVE_PRIVADA no puede estar donde se hace el respaldo: bórrala de aquí")
    _exigir_rol(entorno, "BD_RESPALDO_URL", "abasto_respaldo")
    _publica_de(exigir(entorno, "RESPALDO_CLAVE_PUBLICA"))
    destino_de(entorno)


def registrar_exito(entorno: Mapping[str, str], ahora: datetime | None = None) -> str:
    """Registra el respaldo más nuevo de `RESPALDO_DESTINO` (una carpeta), ya subido a `RESPALDO_UBICACION`."""
    exigir(entorno, "BD_RESPALDO_URL")
    ubicacion = exigir(entorno, "RESPALDO_UBICACION")
    with tempfile.TemporaryDirectory(prefix="abasto-registro-") as carpeta:
        archivo, cifrado, manifiesto = _bajar_comprobado(destino_de(entorno), None, Path(carpeta))
        tamano = cifrado.stat().st_size
    iniciado = datetime.strptime(archivo[len(PREFIJO) : -len(SUFIJO)], "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
    if (ahora or datetime.now(UTC)) - iniciado > timedelta(hours=2):
        raise ErrorRespaldo("el respaldo de la carpeta no es de esta corrida")
    registrar_ejecucion(
        entorno,
        tipo="dump_bd",
        estado="exitoso",
        iniciado_en=iniciado,
        tamano_bytes=tamano,
        sha256=str(manifiesto["sha256"]),
        ubicacion=ubicacion,
        detalle={"archivo": archivo},
    )
    return archivo


def registrar_falla(entorno: Mapping[str, str]) -> None:
    exigir(entorno, "BD_RESPALDO_URL")
    registrar_ejecucion(
        entorno,
        tipo="dump_bd",
        estado="fallido",
        iniciado_en=datetime.now(UTC),
        detalle={"error": "falló el flujo de respaldo", "corrida": entorno.get("RESPALDO_UBICACION", "")},
    )


def _entorno_local(entorno: Mapping[str, str]) -> dict[str, str]:
    """Para restaurar desde el equipo del fundador: el PostgreSQL portátil y el clúster del `.env`, sin copiar URL."""
    from infra.local.bd_local import carpeta_binarios_pg, leer_env  # noqa: PLC0415 -- la imagen del cron no lleva infra/local
    from infra.rutas import RAIZ_REPO  # noqa: PLC0415

    completo = dict(entorno)
    archivo = RAIZ_REPO / ".env"
    url = (leer_env(archivo) if archivo.is_file() else {}).get("BD_ADMIN_URL", "")
    if url:
        completo.setdefault("BD_ADMIN_URL", url)
    binarios = carpeta_binarios_pg(completo)
    if binarios is not None:
        completo.setdefault("ABASTO_PG_BIN", str(binarios))
    return completo


def _con_clave_privada(entorno: Mapping[str, str]) -> dict[str, str]:
    """Pide la clave privada sin mostrarla si no está en el entorno: así no queda en el historial de la terminal."""
    completo = _entorno_local(entorno)
    if not completo.get("RESPALDO_CLAVE_PRIVADA", "").strip() and sys.stdin is not None and sys.stdin.isatty():
        completo["RESPALDO_CLAVE_PRIVADA"] = getpass.getpass("RESPALDO_CLAVE_PRIVADA (no se muestra): ")
    return completo


def _motivo(error: BaseException) -> str:
    """El mensaje si es nuestro (nunca lleva una URL ni una clave); de los demás, solo el tipo."""
    return str(error) if isinstance(error, ErrorRespaldo) else type(error).__name__


def principal(argumentos: list[str] | None = None) -> int:
    lector = argparse.ArgumentParser(description="Respaldo externo de Abasto y simulacro de restauración.")
    ordenes = lector.add_subparsers(dest="orden", required=True)
    ordenes.add_parser("generar-claves")
    de_respaldo = ordenes.add_parser("respaldar")
    de_respaldo.add_argument("--sin-registrar", action="store_true", help="lo registra después `registrar-exito`")
    for nombre in ("comprobar", "registrar-exito", "registrar-falla"):
        ordenes.add_parser(nombre)
    prueba = ordenes.add_parser("probar-restauracion")
    prueba.add_argument("--archivo")
    verdadera = ordenes.add_parser("restaurar")
    verdadera.add_argument("--archivo")
    verdadera.add_argument("--confirmar-host", required=True)
    opciones = lector.parse_args(argumentos)
    try:
        if opciones.orden == "generar-claves":
            publica, privada = generar_claves()
            print(f"RESPALDO_CLAVE_PUBLICA={publica}")  # noqa: T201
            print(f"RESPALDO_CLAVE_PRIVADA={privada}")  # noqa: T201
            print("Guarda la privada SOLO en tu gestor de contraseñas y en una copia fuera de línea.")  # noqa: T201
        elif opciones.orden == "comprobar":
            comprobar_entorno(os.environ)
            print("Configuración del respaldo completa.")  # noqa: T201
        elif opciones.orden == "respaldar":
            for linea in respaldar_y_registrar(registrar=not opciones.sin_registrar):
                print(linea)  # noqa: T201
        elif opciones.orden == "registrar-exito":
            print(f"Registrado: {registrar_exito(os.environ)}.")  # noqa: T201
        elif opciones.orden == "registrar-falla":
            registrar_falla(os.environ)
            print("Falla registrada.")  # noqa: T201
        else:
            if opciones.orden == "restaurar":
                r = restaurar(_con_clave_privada(os.environ), opciones.confirmar_host, opciones.archivo)
            else:
                r = probar_restauracion(_con_clave_privada(os.environ), opciones.archivo)
            que, aprobado = ("Restauración", "COMPLETA") if opciones.orden == "restaurar" else ("Simulacro", "APROBADO")
            estado = aprobado if r.aprobada else f"FALLÓ (no coincide: {sorted(r.diferencias)})"
            print(f"{que} {estado}: {r.archivo} en {r.segundos} s; {r.tablas_abasto} tablas; revisión {r.revision}.")  # noqa: T201
            return 0 if r.aprobada else 1
    except ErrorRespaldo as error:
        print(f"Falló: {error}.", file=sys.stderr)  # noqa: T201
        return 1
    except (OSError, psycopg.Error) as error:
        # El mensaje de psycopg puede nombrar el servidor o el usuario: solo el tipo.
        print(f"Falló: {type(error).__name__}.", file=sys.stderr)  # noqa: T201
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(principal())
