"""Restauración del respaldo: simulacro en un clúster desechable, restauración de verdad y pasos posteriores.

Siempre entra sin superusuario, exige una huella SHA-256 de una fuente independiente del archivo y descifra en memoria directo
hacia `pg_restore`. La restauración se puede retomar: si se corta después de cargar los datos, la misma orden sigue desde el
cierre.
"""

import contextlib
import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, BinaryIO, Final, cast
from uuid import UUID

import psycopg
from psycopg import sql

from infra.respaldo import catalogo
from infra.respaldo.respaldo import (
    PLAZO_CONEXION_SEGUNDOS,
    PREFIJO,
    SERVIDORES_LOCALES,
    SUFIJO,
    Destino,
    ErrorRespaldo,
    SeparadorDeManifiesto,
    binario,
    descifrar,
    destino_de,
    detener_proceso,
    entorno_pg,
    exigir,
    leer_manifiesto_externo,
    partes_de,
    privada_de,
    url_segura,
)

_DUENO: Final = "abasto_owner"
_PUERTA: Final = "abasto_puerta"
ROLES: Final = (_DUENO, _PUERTA, "abasto_migraciones", "abasto_api", "abasto_worker", "abasto_auth", "abasto_respaldo")
# Los esquemas y sus comentarios los pone la restauración: el comentario de un esquema es su marca.
_LINEA_DE_ESQUEMA: Final = re.compile(r"^\d+; \d+ \d+ (SCHEMA - |COMMENT - SCHEMA )")
_SHA256: Final = re.compile(r"[0-9a-f]{64}")
_MARCA: Final = "abasto: restauración sin cerrar de "
_MARCA_CERRADA: Final = "abasto: restaurada, pendiente de pasos, de "


@dataclass(frozen=True)
class Restauracion:
    archivo: str
    segundos: float
    tablas_abasto: int
    revision: str | None
    diferencias: dict[str, tuple[object, object]]
    """Lo que difiere del manifiesto cifrado: (esperado, restaurado). Vacío = aprobado."""

    @property
    def aprobada(self) -> bool:
        return not self.diferencias


def huella_independiente(entorno: Mapping[str, str], archivo: str, sha256: str | None) -> str:
    """La huella de `archivo` que no viene con él: la de `respaldo_ejecucion` (con `BD_RESPALDO_URL`) o la que entrega el
    fundador, copiada del resumen de la corrida de GitHub o de esa tabla. Sin ninguna, falla: quien cambie el archivo cambia
    su manifiesto."""
    if sha256 is not None:
        if not _SHA256.fullmatch(sha256.strip().lower()):
            raise ErrorRespaldo("--sha256 debe ser la huella de 64 dígitos hexadecimales")
        return sha256.strip().lower()
    if not entorno.get("BD_RESPALDO_URL", "").strip():
        raise ErrorRespaldo("falta la huella independiente: usa --sha256 o BD_RESPALDO_URL para leerla de respaldo_ejecucion")
    with psycopg.connect(url_segura(entorno, "BD_RESPALDO_URL"), connect_timeout=PLAZO_CONEXION_SEGUNDOS) as con:
        filas = con.execute(
            "SELECT DISTINCT sha256 FROM abasto.respaldo_ejecucion "
            "WHERE tipo = 'dump_bd' AND estado = 'exitoso' AND detalle ->> 'archivo' = %s",
            (archivo,),
        ).fetchall()
    if len(filas) != 1 or not filas[0][0]:
        raise ErrorRespaldo("respaldo_ejecucion no tiene una huella única para ese archivo")
    return str(filas[0][0])


def _bajar_comprobado(
    destino: Destino, archivo: str | None, sha256: str | None, entorno: Mapping[str, str], carpeta: Path
) -> tuple[str, Path]:
    """El respaldo pedido (o el más nuevo) en `carpeta`, con su SHA-256 igual al del manifiesto y al independiente."""
    if archivo is None:
        disponibles = destino.listar()
        if not disponibles:
            raise ErrorRespaldo("no hay respaldos en el destino")
        archivo = disponibles[-1]
    cifrado = carpeta / archivo
    destino.bajar(archivo, cifrado)
    externo = leer_manifiesto_externo(destino, archivo, carpeta)
    real = hashlib.sha256(cifrado.read_bytes()).hexdigest()
    if real != externo.get("sha256"):
        raise ErrorRespaldo("el SHA-256 del respaldo no coincide con su manifiesto")
    if real != huella_independiente(entorno, archivo, sha256):
        raise ErrorRespaldo("el SHA-256 del respaldo no coincide con el registro independiente: no se restaura")
    return archivo, cifrado


# ----------------------------------------------------------------------------------------------------------- pg_restore


def _alimentar(
    orden: list[str], pg_env: Mapping[str, str], cifrado: Path, privada: str, salida: Path | None = None
) -> SeparadorDeManifiesto:
    """Corre `pg_restore` con el volcado descifrado por la entrada estándar y devuelve el manifiesto que venía cifrado con él.
    Si el descifrado falla (clave, corte o alteración) mata el proceso: con `--single-transaction` no queda nada aplicado."""
    with (salida or Path(os.devnull)).open("wb") as hacia:
        proceso = subprocess.Popen(orden, stdin=subprocess.PIPE, stdout=hacia, stderr=subprocess.DEVNULL, env=dict(pg_env))  # noqa: S603
        assert proceso.stdin is not None
        separador = SeparadorDeManifiesto(cast(BinaryIO, proceso.stdin))
        try:
            with cifrado.open("rb") as entrada:
                descifrar(entrada, cast(BinaryIO, separador), privada)
            proceso.stdin.close()
        except OSError:
            # `pg_restore` dejó de leer: `--list` solo lee la cabecera; en otro caso, su código de salida lo dice.
            with contextlib.suppress(OSError):
                proceso.stdin.close()
        except BaseException:
            detener_proceso(proceso)
            with contextlib.suppress(OSError):
                proceso.stdin.close()
            raise
        finally:
            codigo = proceso.wait()
    if codigo != 0:
        raise ErrorRespaldo(f"pg_restore terminó con código {codigo}")
    return separador


def _exigir_base_restaurable(con: psycopg.Connection[Any], marca: str) -> str:
    """`nueva` (sin esquemas), `preparada` (vacíos, con la marca) o `cargada` (con datos y la marca: falta el cierre)."""
    fila = con.execute("SELECT rolsuper FROM pg_roles WHERE rolname = current_user").fetchone()
    if fila is None or fila[0]:
        raise ErrorRespaldo("no se restaura con un superusuario: usa abasto_migraciones")
    presentes = {str(f[0]) for f in con.execute("SELECT rolname FROM pg_roles WHERE rolname = ANY (%s)", (list(ROLES),))}
    if presentes != set(ROLES):
        raise ErrorRespaldo(f"al servidor le faltan roles de Abasto ({', '.join(sorted(set(ROLES) - presentes))})")
    esquemas = con.execute(
        "SELECT nspname, obj_description(oid, 'pg_namespace') FROM pg_namespace WHERE nspname = ANY (%s)",
        (list(catalogo.ESQUEMAS),),
    ).fetchall()
    if not esquemas:
        return "nueva"
    if len(esquemas) != len(catalogo.ESQUEMAS) or any(nota != marca for _, nota in esquemas):
        raise ErrorRespaldo("la base ya tiene esquemas de Abasto: se restaura solo en una base nueva")
    tablas = con.execute("SELECT 1 FROM pg_tables WHERE schemaname = ANY (%s) LIMIT 1", (list(catalogo.ESQUEMAS),)).fetchone()
    return "cargada" if tablas else "preparada"


def restaurar_en(
    url: str, archivo: str, cifrado: Path, privada: str, carpeta: Path, entorno: Mapping[str, str]
) -> tuple[dict[str, Any], dict[str, tuple[object, object]]]:
    """Restaura en la base de `url` y devuelve lo restaurado y sus diferencias con el manifiesto cifrado.

    Sin superusuario (Supabase), pasar una función de puerta a `abasto_puerta` exige que ese rol tenga `CREATE` en el esquema,
    y el volcado nunca lo da. Por eso los esquemas se crean antes, con ese permiso de paso y una marca, y `pg_restore` (una sola
    transacción) se salta sus `CREATE SCHEMA`. El cierre es otra transacción: quita el permiso, repone los privilegios por defecto
    globales, compara todo y solo si calza cambia la marca
    a «pendiente de pasos», que exige y quita `despues_de_restaurar`. Mientras la marca esté, repetir la orden retoma desde
    donde quedó.
    """
    pg_restore, pg_env = binario("pg_restore", entorno), entorno_pg(url)
    base = partes_de(url, "la URL de la base").get("dbname", "")
    marca = _MARCA + hashlib.sha256(cifrado.read_bytes()).hexdigest()
    lista = carpeta / "lista.txt"
    manifiesto = _alimentar([pg_restore, "--list"], pg_env, cifrado, privada, lista).manifiesto
    if manifiesto.get("archivo") != archivo:
        raise ErrorRespaldo("el respaldo cifrado dice ser otro archivo: no se restaura")
    lineas = lista.read_text(encoding="utf-8").splitlines()
    lista.write_text(
        "\n".join(("; " if _LINEA_DE_ESQUEMA.match(x) else "") + x for x in lineas) + "\n", encoding="utf-8", newline="\n"
    )
    with psycopg.connect(url, autocommit=True, connect_timeout=PLAZO_CONEXION_SEGUNDOS) as con:
        estado = _exigir_base_restaurable(con, marca)
        if estado == "nueva":
            with con.transaction():
                for esquema in catalogo.ESQUEMAS:
                    nombre = sql.Identifier(esquema)
                    con.execute(sql.SQL("CREATE SCHEMA {} AUTHORIZATION {}").format(nombre, sql.Identifier(_DUENO)))
                    con.execute(sql.SQL("GRANT CREATE ON SCHEMA {} TO {}").format(nombre, sql.Identifier(_PUERTA)))
                    con.execute(sql.SQL("COMMENT ON SCHEMA {} IS {}").format(nombre, sql.Literal(marca)))
    if estado != "cargada":
        try:
            _alimentar([pg_restore, "--single-transaction", "-L", str(lista), "-d", base], pg_env, cifrado, privada)
        except BaseException:
            # Los esquemas están vacíos (una sola transacción): se quitan. Si tampoco se puede, la marca deja reintentar.
            with contextlib.suppress(psycopg.Error), psycopg.connect(url, connect_timeout=PLAZO_CONEXION_SEGUNDOS) as con:
                for esquema in catalogo.ESQUEMAS:
                    con.execute(sql.SQL("DROP SCHEMA {}").format(sql.Identifier(esquema)))
            raise
    return _cerrar(url, manifiesto, marca.removeprefix(_MARCA))


def _cerrar(url: str, manifiesto: Mapping[str, Any], huella: str) -> tuple[dict[str, Any], dict[str, tuple[object, object]]]:
    """El cierre, en una sola transacción que solo se confirma si lo restaurado calza con el manifiesto."""
    with psycopg.connect(url, connect_timeout=PLAZO_CONEXION_SEGUNDOS) as con:
        for esquema in catalogo.ESQUEMAS:
            nombre = sql.Identifier(esquema)
            con.execute(sql.SQL("REVOKE CREATE ON SCHEMA {} FROM {}").format(nombre, sql.Identifier(_PUERTA)))
        for orden in catalogo.PRIVILEGIOS_POR_DEFECTO_GLOBALES:
            con.execute(cast(Any, orden))
        restaurado = catalogo.leer(con)
        diferencias = catalogo.diferencias(manifiesto, restaurado)
        if diferencias:
            con.rollback()
        else:
            for esquema in catalogo.ESQUEMAS:
                con.execute(
                    sql.SQL("COMMENT ON SCHEMA {} IS {}").format(sql.Identifier(esquema), sql.Literal(_MARCA_CERRADA + huella))
                )
    return restaurado, diferencias


# ------------------------------------------------------------------------------------------------------------- órdenes


def probar_restauracion(
    entorno: Mapping[str, str] = os.environ,
    archivo: str | None = None,
    *,
    sha256: str | None = None,
    acepta_copia_local: bool = False,
) -> Restauracion:
    """El simulacro: restaura en un clúster desechable de este equipo, aparte del de desarrollo, compara y lo borra siempre.

    Es una desviación de RF-OPS-008.CA2 y CA4 (la copia queda descifrada en el equipo del fundador mientras dura), que solo él
    puede aceptar: sin `acepta_copia_local` falla antes de leer nada.
    """
    if not acepta_copia_local:
        raise ErrorRespaldo(
            "el simulacro local deja una copia descifrada en este equipo mientras dura (se aparta de RF-OPS-008.CA2 y CA4); "
            "si lo aceptas, usa --acepto-copia-local"
        )
    from infra.respaldo.cluster_desechable import cluster_desechable  # noqa: PLC0415 -- solo el simulacro usa infra/local

    privada = exigir(entorno, "RESPALDO_CLAVE_PRIVADA")
    privada_de(privada)
    inicio = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="abasto-restauracion-") as carpeta:
        archivo, cifrado = _bajar_comprobado(destino_de(entorno), archivo, sha256, entorno, Path(carpeta))
        with cluster_desechable(entorno) as cluster:
            restaurado, diferencias = restaurar_en(
                cluster.url("abasto_migraciones"), archivo, cifrado, privada, Path(carpeta), entorno
            )
    return _resultado(archivo, inicio, restaurado, diferencias)


def _url_confirmada(entorno: Mapping[str, str], confirmar_host: str, confirmar_proyecto: str) -> str:
    """`RESTAURACION_URL`, si su rol es `abasto_migraciones` y el operador escribió su servidor y su proyecto. El servidor del
    pooler es el mismo para todos los proyectos de la región: solo el REF (`abasto_migraciones.<REF>`) distingue el nuevo de
    producción. En este equipo no hay REF y se escribe `local`."""
    url = url_segura(entorno, "RESTAURACION_URL")
    partes = partes_de(url, "RESTAURACION_URL")
    servidor = partes.get("host", "")
    if servidor != confirmar_host:
        raise ErrorRespaldo("--confirmar-host no es el servidor de RESTAURACION_URL: no se toca nada")
    rol, _, proyecto = partes.get("user", "").partition(".")
    if rol != "abasto_migraciones":
        raise ErrorRespaldo("RESTAURACION_URL debe usar abasto_migraciones")
    if not proyecto and servidor in SERVIDORES_LOCALES:
        proyecto = "local"
    if not proyecto or proyecto != confirmar_proyecto:
        raise ErrorRespaldo(
            "--confirmar-proyecto no es el proyecto de RESTAURACION_URL (abasto_migraciones.<REF>): no se toca nada"
        )
    return url


def restaurar(
    entorno: Mapping[str, str],
    confirmar_host: str,
    confirmar_proyecto: str,
    archivo: str | None = None,
    *,
    sha256: str | None = None,
) -> Restauracion:
    """La restauración de verdad, en una base nueva (`RESTAURACION_URL`, rol `abasto_migraciones`)."""
    privada = exigir(entorno, "RESPALDO_CLAVE_PRIVADA")
    privada_de(privada)
    url = _url_confirmada(entorno, confirmar_host, confirmar_proyecto)
    inicio = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="abasto-restauracion-") as carpeta:
        archivo, cifrado = _bajar_comprobado(destino_de(entorno), archivo, sha256, entorno, Path(carpeta))
        restaurado, diferencias = restaurar_en(url, archivo, cifrado, privada, Path(carpeta), entorno)
    return _resultado(archivo, inicio, restaurado, diferencias)


def _resultado(
    archivo: str, inicio: float, restaurado: Mapping[str, Any], diferencias: dict[str, tuple[object, object]]
) -> Restauracion:
    tablas = sum(1 for nombre in restaurado["filas"] if nombre.startswith("abasto."))
    return Restauracion(archivo, round(time.monotonic() - inicio, 1), tablas, restaurado["revision"], diferencias)


# ---------------------------------------------------------------------------- después de restaurar (RF-OPS-009.CA2)


def _momento_del_respaldo(archivo: str) -> datetime:
    try:
        return datetime.strptime(archivo, f"{PREFIJO}%Y%m%dT%H%M%SZ{SUFIJO}").replace(tzinfo=UTC)
    except ValueError:
        raise ErrorRespaldo("--desde debe ser el nombre de un respaldo (abasto_<fecha>.dump.cifrado)") from None


GRUPOS_DE_BORRADOS: Final = ("empresas", "membresias", "usuarios")
"""En el orden en que se aplican: una empresa `por_eliminar` puede quedar sin Administrador; las demás, no."""
_MARGEN: Final = timedelta(hours=1)
_DAR_DE_BAJA: Final = "SELECT app.borrar_cuenta_usuario(%s)"
_EXISTEN: Final[Mapping[str, str]] = {
    "empresas": "SELECT id FROM abasto.empresa WHERE id = ANY (%s)",
    "membresias": "SELECT id FROM abasto.membresia WHERE id = ANY (%s)",
    "usuarios": "SELECT id FROM abasto.usuario WHERE id = ANY (%s)",
}
_HECHOS: Final[Mapping[str, str]] = {
    "empresas": "SELECT id FROM abasto.empresa WHERE id = ANY (%s) AND estado IN ('por_eliminar', 'eliminada')",
    "membresias": "SELECT id FROM abasto.membresia WHERE id = ANY (%s) AND estado = 'desactivada'",
    "usuarios": "SELECT u.id FROM abasto.usuario u WHERE u.id = ANY (%s) AND u.eliminado_en IS NOT NULL "
    'AND NOT EXISTS (SELECT 1 FROM better_auth."user" b WHERE b.id = u.auth_user_id)',
}


def exportar_borrados(entorno: Mapping[str, str], desde: str) -> dict[str, list[str]]:
    """Lo que se borró o desactivó después del respaldo `desde`, leído de la base vieja si todavía responde (`BD_RESPALDO_URL`).
    Solo ids. Lo creado después del respaldo no está en la copia y no se lista, con una hora de margen: si algo de ese margen no
    alcanzó a entrar, `despues_de_restaurar` lo nombra y no cambia nada, en vez de omitirlo en silencio."""
    momento = _momento_del_respaldo(desde)
    valores = {"desde": momento, "hasta": momento + _MARGEN}
    consultas = {
        "empresas": "SELECT id FROM abasto.empresa WHERE creado_en <= %(hasta)s AND ("
        "(estado = 'por_eliminar' AND eliminacion_pedida_en > %(desde)s) OR (estado = 'eliminada' AND eliminada_en > %(desde)s))",
        "membresias": "SELECT id FROM abasto.membresia "
        "WHERE creado_en <= %(hasta)s AND estado = 'desactivada' AND desactivada_en > %(desde)s",
        "usuarios": "SELECT id FROM abasto.usuario WHERE creado_en <= %(hasta)s AND eliminado_en > %(desde)s",
    }
    with psycopg.connect(url_segura(entorno, "BD_RESPALDO_URL"), connect_timeout=PLAZO_CONEXION_SEGUNDOS) as con:
        return {
            grupo: [str(f[0]) for f in con.execute(cast(Any, consultas[grupo] + " ORDER BY id"), valores)]
            for grupo in GRUPOS_DE_BORRADOS
        }


def _leer_borrados(ruta: Path) -> dict[str, list[UUID]]:
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        if not isinstance(datos, dict) or set(datos) != set(GRUPOS_DE_BORRADOS):
            raise ValueError
        return {grupo: sorted({UUID(str(x)) for x in datos[grupo]}) for grupo in GRUPOS_DE_BORRADOS}
    except OSError, ValueError, TypeError:
        raise ErrorRespaldo(
            'el archivo de borrados debe ser {"empresas": [ids], "membresias": [ids], "usuarios": [ids]}'
        ) from None


def _faltan(con: psycopg.Connection[Any], consultas: Mapping[str, str], pedidos: Mapping[str, list[UUID]]) -> list[str]:
    """Los ids pedidos que la consulta de su grupo no devuelve, como `grupo: id, id`."""
    faltan = []
    for grupo in GRUPOS_DE_BORRADOS:
        hallados = {f[0] for f in con.execute(cast(Any, consultas[grupo]), (pedidos[grupo],))}
        ausentes = [str(x) for x in pedidos[grupo] if x not in hallados]
        if ausentes:
            faltan.append(f"{grupo}: {', '.join(ausentes)}")
    return faltan


@contextlib.contextmanager
def _sin_dejar_empresas_solas(que: str) -> Iterator[None]:
    try:
        yield
    except psycopg.errors.RaiseException as error:
        if error.diag.message_primary != "ULTIMO_ADMINISTRADOR":
            raise
        raise ErrorRespaldo(
            f"{que} dejaría una empresa activa sin Administrador en la copia (¿hubo un cambio de Administrador después del "
            "respaldo?): agrega la empresa a la lista o quítalo y resuélvelo a mano; no se cambió nada"
        ) from None


def despues_de_restaurar(
    entorno: Mapping[str, str], confirmar_host: str, confirmar_proyecto: str, borrados: Path | None
) -> dict[str, int]:
    """Antes de reabrir: cierra todas las sesiones y vuelve a aplicar lo borrado después del respaldo, en una sola transacción.

    Solo corre en una base con la marca que deja el cierre de `restaurar` en sus cuatro esquemas, y la quita al terminar: en
    cualquier otra (una producción sana, por ejemplo) se niega. Borra `session`, `verification` y `jwks` de Better Auth (los
    JWT ya emitidos dejan de valer y la web crea otra clave) y todos los dispositivos conocidos. Después, en este orden:
    empresas (el producto todavía no tiene su borrado definitivo, así que quedan `por_eliminar` con fecha de hoy, sin acceso),
    membresías y cuentas. Un id que no existe es un error antes de cambiar nada, y al final se comprueba que cada uno quedó
    borrado. Con `borrados=None` el fundador declara que no hubo ninguno. No repone contraseñas ni segundas claves cambiadas
    después del respaldo.
    """
    url = _url_confirmada(entorno, confirmar_host, confirmar_proyecto)
    pedidos = _leer_borrados(borrados) if borrados is not None else {grupo: [] for grupo in GRUPOS_DE_BORRADOS}
    cuentas: dict[str, int] = {}
    with psycopg.connect(url, connect_timeout=PLAZO_CONEXION_SEGUNDOS) as con:
        notas = con.execute(
            "SELECT obj_description(oid, 'pg_namespace') FROM pg_namespace WHERE nspname = ANY (%s)", (list(catalogo.ESQUEMAS),)
        ).fetchall()
        marcas = {str(nota or "") for (nota,) in notas}
        if len(notas) != len(catalogo.ESQUEMAS) or len(marcas) != 1 or not next(iter(marcas)).startswith(_MARCA_CERRADA):
            raise ErrorRespaldo("no es una base recién restaurada y cerrada por `restaurar`: no se toca nada")
        faltan = _faltan(con, _EXISTEN, pedidos)
        if faltan:
            raise ErrorRespaldo(f"la copia no tiene {'; '.join(faltan)}: revisa el archivo; no se cambió nada")
        con.execute("SELECT app.fijar_contexto(NULL, NULL, 'plataforma', 'todas', NULL, true, 'sistema', 'despues-de-restaurar')")
        cuentas["sesiones"] = con.execute("DELETE FROM better_auth.session").rowcount
        con.execute("DELETE FROM better_auth.verification")
        con.execute("DELETE FROM better_auth.jwks")
        cuentas["dispositivos"] = con.execute("DELETE FROM abasto.dispositivo_conocido").rowcount
        cuentas["empresas"] = con.execute(
            "UPDATE abasto.empresa SET estado_antes_de_eliminar = estado, estado = 'por_eliminar', "
            "eliminacion_pedida_en = now(), eliminacion_pedida_por_tipo = 'super_admin', eliminacion_programada_en = now() "
            "WHERE id = ANY (%s) AND estado IN ('activa', 'suspendida')",
            (pedidos["empresas"],),
        ).rowcount
        cuentas["membresias"] = 0
        for membresia in pedidos["membresias"]:
            with _sin_dejar_empresas_solas(f"desactivar la membresía {membresia}"):
                cuentas["membresias"] += con.execute(
                    "UPDATE abasto.membresia SET estado = 'desactivada', desactivada_en = now() "
                    "WHERE id = %s AND estado = 'activa'",
                    (membresia,),
                ).rowcount
                con.execute("SET CONSTRAINTS abasto.membresia_exigir_administrador IMMEDIATE")
                con.execute("SET CONSTRAINTS abasto.membresia_exigir_administrador DEFERRED")
        cuentas["usuarios"] = 0
        for usuario in pedidos["usuarios"]:
            with _sin_dejar_empresas_solas(f"dar de baja la cuenta {usuario}"):
                fila = con.execute(cast(Any, _DAR_DE_BAJA), (usuario,)).fetchone()
            cuentas["usuarios"] += 1 if fila and fila[0] else 0
        pendientes = _faltan(con, _HECHOS, pedidos)
        if pendientes:
            raise ErrorRespaldo(f"no quedaron borrados {'; '.join(pendientes)}: no se cambió nada")
        for esquema in catalogo.ESQUEMAS:
            con.execute(sql.SQL("COMMENT ON SCHEMA {} IS NULL").format(sql.Identifier(esquema)))
    return cuentas
