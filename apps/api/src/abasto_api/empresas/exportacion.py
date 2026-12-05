"""Descargar todos los datos de la empresa: un ZIP con un CSV por tabla (06 RF-SEG-032 y RF-SEG-016.CA1; 01 RF-PLAT-081.CA6).

Se lee como `abasto_api` con el contexto de quien lo pide (Administrador), así la RLS aísla la empresa, y además cada consulta
filtra por `app.empresa_actual()`. Todo sale de una sola transacción `REPEATABLE READ`: las tablas calzan entre sí.

Memoria acotada (el servidor tiene 512 MB y poca CPU): cada CSV lo escribe Postgres con `COPY (SELECT ...) TO STDOUT`, que
llega por trozos, y el ZIP se escribe en un archivo temporal del disco. La conexión se devuelve antes de empezar la descarga, así
que una descarga lenta no ocupa la base, y una falla llega como error y no como un ZIP cortado.

Topes: se arma un ZIP a la vez por proceso, con a lo más `MAXIMO_EN_COLA` esperando o armándose y, aparte,
`MAXIMO_DESCARGANDO` descargas (503 si no hay lugar o si la espera pasa de `ESPERA_MAXIMA`);
una activa por empresa, también entre instancias (429);
`TIEMPO_TOTAL` para armarla, con el `statement_timeout` de lo que quede; `TAMANO_MAXIMO` de disco; y una descarga no dura más que
`TIEMPO_DESCARGA`. Al terminar la espera se vuelve a comprobar la sesión, el rol y el estado de la empresa.

El archivo temporal no tiene nombre (`TemporaryFile`): el sistema lo borra al cerrarlo, también si el proceso muere, así que no
quedan restos que limpiar.

Qué sale: `TABLAS_EXPORTADAS` (lo que no está ahí está en `TABLAS_FUERA` con su motivo; una prueba compara las dos con el
catálogo). Nunca salen las columnas de credenciales, tokens, huellas ni claves (`COLUMNA_RESERVADA`), ni las `bytea`.

TODO(definitiva): `exportacion` + `documentos.exportar` con el almacenamiento privado y URL firmada (07 RF-API-017); la versión 1
no tiene almacenamiento de objetos, así que el archivo se arma y se entrega en la misma petición y no queda guardado.
"""

import asyncio
import re
import tempfile
import time
import zipfile
from collections.abc import AsyncIterator, Callable, Iterator, Mapping, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime
from typing import IO, Any, Final
from uuid import UUID
from weakref import WeakKeyDictionary

import psycopg
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from abasto_api.bd.adaptador import ContextoC7, sesion_de_empresa
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.tipos import ZONA_SANTIAGO
from abasto_api.permisos import MATRIZ, Accion
from abasto_api.planes import FILA_PLAN_ASIGNADO

TAMANO_TROZO: Final = 256 * 1024
MAXIMO_EN_COLA = 3
"""Exportaciones esperando o armándose."""
MAXIMO_DESCARGANDO = 3
"""ZIP terminados que se están descargando. Con `TAMANO_MAXIMO` acota el disco."""
ESPERA_MAXIMA = 30.0
TIEMPO_TOTAL = 180.0
"""Segundos para armar el ZIP. Cada `COPY` es una sola sentencia y el `statement_timeout` de la API (15 s) no alcanza."""
TAMANO_MAXIMO = 150 * 1024 * 1024
TIEMPO_DESCARGA: Final = 600.0
MARGEN_DE_LUGAR: Final = 60.0
REINTENTAR_EN_SEGUNDOS: Final = 60
BOM: Final = "﻿"
SEPARADOR: Final = ";"
"""El que abre bien el Excel en español (Chile), donde la coma es el separador decimal."""

COLUMNA_RESERVADA: Final = re.compile(
    r"(^|_)(token|hash|huella|secreto|contrasena|password|clave|credenciales|cifrad[oa]s?|pista|endpoint|p256dh|auth)(_|$)"
)
"""Una columna con una de estas palabras no sale nunca, aunque alguien agregue la tabla sin mirar (06 RF-SEG-032.CA4)."""


@dataclass(frozen=True)
class TablaExportada:
    """Una tabla del ZIP. `sin` son columnas que no son de la empresa (notas internas de Abasto) o que no aportan."""

    tabla: str
    sin: frozenset[str] = frozenset()
    donde: str = ""
    archivo: str = ""

    @property
    def nombre(self) -> str:
        return f"{self.archivo or self.tabla}.csv"


_INTERNAS_DE_EMPRESA = frozenset(
    {
        "motivo_suspension",
        "motivo_suspension_texto",
        "correo_oc_pausado_en",
        "eliminacion_filas",
        "corrida_vigente_id",
        "abastin_aprobacion_revision",
        "formato_oc_sistema_revision",
    }
)
_PROPIAS = "usuario_id = app.usuario_actual()"

TABLAS_EXPORTADAS: Final[tuple[TablaExportada, ...]] = (
    TablaExportada("empresa", _INTERNAS_DE_EMPRESA),
    TablaExportada("sucursal"),
    TablaExportada("membresia", archivo="equipo"),
    TablaExportada("membresia_sucursal", archivo="equipo_sucursales"),
    TablaExportada("invitacion"),
    TablaExportada("producto"),
    TablaExportada("producto_proveedor"),
    TablaExportada("producto_equivalencia"),
    TablaExportada("proveedor"),
    TablaExportada("venta"),
    TablaExportada("foto_stock"),
    TablaExportada("comprometido"),
    TablaExportada("carga_previa", frozenset({"analisis", "resultado"}), archivo="cargas"),
    TablaExportada("mapeo_columna"),
    TablaExportada("configuracion_motor"),
    TablaExportada("politica_asignada"),
    TablaExportada("corrida_motor"),
    TablaExportada("resultado_motor"),
    TablaExportada("resultado_traslado"),
    TablaExportada("ajuste_manual"),
    TablaExportada("orden_compra"),
    TablaExportada("orden_compra_linea"),
    TablaExportada("recepcion"),
    TablaExportada("recepcion_linea"),
    TablaExportada("orden_compra_pregunta_recepcion", archivo="preguntas_de_recepcion"),
    TablaExportada("compra_calzada"),
    TablaExportada("solicitud_sucursal"),
    TablaExportada("traslado"),
    TablaExportada("traslado_linea"),
    TablaExportada("traslado_recepcion"),
    TablaExportada("pregunta_compra", frozenset({"referencia_hash", "vence_en"}), archivo="preguntas_de_abasto"),
    TablaExportada("onboarding", archivo="configuracion_inicial"),
    TablaExportada("conector", frozenset({"configuracion", "avance", "ultimo_error"})),
    TablaExportada(FILA_PLAN_ASIGNADO, frozenset({"motivo"})),
    TablaExportada("solicitud_plan_pago", frozenset({"notas", "motivo_descarte", "motivo_descarte_texto"})),
    TablaExportada("reunion", frozenset({"bloqueo"})),
    TablaExportada("cobro", frozenset({"motivo_anulacion"})),
    TablaExportada("acceso_soporte"),
    TablaExportada("conversacion", donde=_PROPIAS, archivo="mis_conversaciones"),
    TablaExportada(
        "mensaje",
        donde="conversacion_id IN (SELECT c.id FROM abasto.conversacion c WHERE c.empresa_id = app.empresa_actual() "
        "AND c.usuario_id = app.usuario_actual())",
        archivo="mis_mensajes",
    ),
    TablaExportada("notificacion", donde=_PROPIAS, archivo="mis_avisos"),
    TablaExportada("auditoria"),
)

TABLAS_FUERA: Final[Mapping[str, str]] = {
    "alerta_plataforma": "Alertas internas del equipo de Abasto: no son datos de la empresa.",
    "aviso_canal": "Solo huellas y enlaces de un uso de los avisos por WhatsApp o Teams.",
    "canal_persona": "El número o la cuenta de cada persona y sus códigos: dato de la persona, no de la empresa.",
    "canal_preferido": "Dónde le habla Abasto a cada persona: preferencia de la persona, no dato de la empresa.",
    "carga_parte": "El archivo original de una carga, que RF-SEG-032.CA4 deja fuera.",
    "clave_idempotencia": "Registro técnico que vence en horas; repite respuestas de la API.",
    "conector_ejecucion": "Registro técnico de las sincronizaciones; puede traer respuestas del sistema conectado.",
    "consumo_ia": "Medición técnica del uso de IA (tokens y costo de Abasto).",
    "envio_correo": "Registro técnico del correo; lo enviado a proveedores está en orden_compra.",
    "matutino_persona": "Registro técnico de qué día salió el mensaje de la mañana a cada persona.",
    "integracion_plan_pago": "Notas internas del equipo de Abasto sobre la integración.",
    "reserva_ia": "Reserva técnica del tope de IA; vence en minutos.",
    "resumen_empresa": "Conteos que se calculan de las demás tablas para el panel de Abasto.",
    "suscripcion_push": "Credenciales del navegador de cada persona.",
}

_COLUMNAS = text(
    "SELECT a.attname AS nombre, coalesce(b.typname, t.typname) AS tipo, t.typcategory AS categoria FROM pg_attribute a "
    "JOIN pg_type t ON t.oid = a.atttypid LEFT JOIN pg_type b ON b.oid = t.typbasetype "
    "WHERE a.attrelid = to_regclass(:tabla) AND a.attnum > 0 AND NOT a.attisdropped "
    "AND has_column_privilege(a.attrelid, a.attnum, 'SELECT') ORDER BY a.attnum"
)
_TIPOS_SIN_TEXTO_LIBRE: Final = frozenset({"uuid", "date", "time"})
_OPERADORES: Final = r"[=+\-@＝＋－＠]"
_INICIO_SQL: Final = rf"'^[\t\r\n]|^[\s\"]*{_OPERADORES}'"
_INCRUSTADA_SQL: Final = rf"'([;,\t\r\n][\s\"]*)({_OPERADORES})'"


@dataclass(frozen=True)
class Columna:
    """Una columna del catálogo: su nombre, su tipo base (sin el dominio) y la categoría del tipo (`N` número, `B` booleano)."""

    nombre: str
    tipo: str
    categoria: str


def expresion_de_celda(columna: Columna) -> str:
    """La expresión SQL del texto de la celda. Un texto que una planilla podría leer como fórmula lleva un apóstrofo
    (RF-SEG-016.CA1).

    Los números, fechas y booleanos no son texto libre: un `-5` sigue siendo un número. Los decimales van con coma y los instantes
    en hora de Santiago. El nombre sale del catálogo y va entre comillas.
    """
    valor = 't."' + columna.nombre.replace('"', '""') + '"'
    if columna.categoria == "N":
        return f"replace({valor}::text, '.', ',')"
    if columna.categoria == "B":
        return f"CASE WHEN {valor} THEN 'sí' WHEN NOT {valor} THEN 'no' END"
    if columna.tipo == "timestamptz":
        return f"to_char({valor} AT TIME ZONE 'America/Santiago', 'YYYY-MM-DD HH24:MI:SS')"
    if columna.tipo in _TIPOS_SIN_TEXTO_LIBRE:
        return f"{valor}::text"
    return texto_sin_formula(f"{valor}::text")


def texto_sin_formula(valor: str) -> str:
    """`valor` (una expresión SQL de texto) con un apóstrofo donde empezaría una fórmula: al comienzo y, por si la planilla parte
    mal la celda, después de un separador o de un salto de línea."""
    limpio = f"regexp_replace({valor}, {_INCRUSTADA_SQL}, E'\\\\1''\\\\2', 'g')"
    return f"CASE WHEN {valor} ~ {_INICIO_SQL} THEN chr(39) || {limpio} ELSE {limpio} END"


def columnas_que_salen(columnas: Sequence[Columna], tabla: TablaExportada) -> list[Columna]:
    """Las columnas de la tabla menos las reservadas, las binarias y las que la tabla deja fuera."""
    return [c for c in columnas if c.tipo != "bytea" and c.nombre not in tabla.sin and not COLUMNA_RESERVADA.search(c.nombre)]


def _consulta(tabla: TablaExportada, columnas: Sequence[Columna]) -> str:
    propia = "id" if tabla.tabla == "empresa" else "empresa_id"
    partes = [f'{expresion_de_celda(c)} AS "{c.nombre}"' for c in columnas]
    if tabla.tabla == "membresia":
        for dato in ("nombre", "correo"):
            partes.append(
                f"{texto_sin_formula(f'(SELECT u.{dato}::text FROM abasto.usuario u WHERE u.id = t.usuario_id)')} AS {dato}"
            )
    donde = f" AND {tabla.donde}" if tabla.donde else ""
    return (
        f"COPY (SELECT {', '.join(partes)} FROM abasto.{tabla.tabla} t WHERE t.{propia} = (SELECT app.empresa_actual()){donde}) "
        f"TO STDOUT WITH (FORMAT csv, HEADER true, DELIMITER '{SEPARADOR}', ENCODING 'UTF8')"
    )


async def _escribir_tabla(sesion: AsyncSession, zip_: zipfile.ZipFile, tabla: TablaExportada, limite: float) -> int:
    """El CSV de una tabla. `limite` es el instante (reloj del bucle) en que se acaba el tiempo de toda la exportación."""
    columnas = [
        Columna(str(f.nombre), str(f.tipo), str(f.categoria))
        for f in await sesion.execute(_COLUMNAS, {"tabla": f"abasto.{tabla.tabla}"})
    ]
    consulta = _consulta(tabla, columnas_que_salen(columnas, tabla))
    queda = max(1, int((limite - asyncio.get_running_loop().time()) * 1000))
    await sesion.execute(text(f"SET LOCAL statement_timeout = {queda}"))
    conexion = await sesion.connection()
    cruda = (await conexion.get_raw_connection()).driver_connection
    assert cruda is not None
    pendiente = bytearray(BOM.encode("utf-8"))
    try:
        with zip_.open(tabla.nombre, "w", force_zip64=True) as archivo:
            async with cruda.cursor() as cursor:
                async with cursor.copy(consulta) as copia:
                    async for trozo in copia:
                        pendiente += trozo
                        if len(pendiente) >= TAMANO_TROZO:
                            await asyncio.to_thread(archivo.write, bytes(pendiente))
                            pendiente.clear()
                            _exigir_tamano(zip_)
                filas = int(cursor.rowcount)
            await asyncio.to_thread(archivo.write, bytes(pendiente))
    except BaseException:
        await conexion.invalidate()  # a medio `COPY` la conexión no sirve: se descarta y el pool abre otra
        raise
    _exigir_tamano(zip_)
    return filas


def _exigir_tamano(zip_: zipfile.ZipFile) -> None:
    assert zip_.fp is not None
    if zip_.fp.tell() > TAMANO_MAXIMO:
        raise _no_disponible("Los datos de tu empresa pesan más de lo que podemos armar aquí. Escríbenos y te los enviamos.")


def _no_disponible(mensaje: str) -> ErrorAbasto:
    return ErrorAbasto(
        CodigoError.SERVICIO_NO_DISPONIBLE,
        mensaje=mensaje,
        detalle={"servicio": "almacenamiento"},
        reintentar_en_segundos=REINTENTAR_EN_SEGUNDOS,
    )


def _ya_en_curso() -> ErrorAbasto:
    return ErrorAbasto(
        CodigoError.DEMASIADAS_SOLICITUDES,
        mensaje="Ya hay una descarga de los datos de tu empresa en curso. Espera a que termine.",
        reintentar_en_segundos=REINTENTAR_EN_SEGUNDOS,
    )


def _leeme(nombre_empresa: str, generado: datetime, conteo: Mapping[str, int]) -> str:
    cuando = generado.astimezone(ZONA_SANTIAGO).strftime("%d-%m-%Y a las %H:%M")
    lineas = [
        f"Datos de {nombre_empresa} en Abasto, generados el {cuando}.",
        "",
        "Cada archivo es un CSV en UTF-8, separado por punto y coma, con la fila de títulos. Las fechas van en hora de Santiago",
        "y los decimales con coma. Un apóstrofo delante de =, +, - o @ en un texto evita que una planilla lo lea como fórmula.",
        "",
        "Archivo: filas",
        *(f"{archivo}: {filas}" for archivo, filas in conteo.items()),
        "",
        "No se incluyen contraseñas, códigos, enlaces de un uso ni credenciales de integraciones; los archivos originales que",
        "subiste; las conversaciones de otras personas con Abasto; ni los registros internos del equipo de Abasto.",
    ]
    return BOM + "\r\n".join(lineas) + "\r\n"


_EMPRESA = text("SELECT nombre_fantasia, now() AS ahora FROM abasto.empresa WHERE id = app.empresa_actual()")
_TOMAR = text("SELECT pg_try_advisory_xact_lock(hashtextextended('empresa.exportar:' || app.empresa_actual()::text, 0))")
_ROLES: Final = sorted(a.value for a in MATRIZ[Accion.EMPRESA_EXPORTAR])
_PERMISO = text(
    "SELECT 1 FROM abasto.membresia m JOIN abasto.empresa e ON e.id = m.empresa_id "
    "WHERE m.empresa_id = app.empresa_actual() AND m.usuario_id = app.usuario_actual() AND m.estado = 'activa' "
    "AND m.rol = ANY (CAST(:roles AS text[])) AND e.estado IN ('activa', 'por_eliminar')"
)
_SESION = text("SELECT 1 FROM app.sesion_vigente(:sid)")


async def exigir_permiso_vigente(sesion: AsyncSession, sid: str | None) -> None:
    """La sesión, el rol y el estado de la empresa, otra vez: la espera o el armado pudieron tardar minutos."""
    if sid is not None and (await sesion.execute(_SESION, {"sid": sid})).first() is None:
        raise ErrorAbasto(CodigoError.SESION_INVALIDA)
    if (await sesion.execute(_PERMISO, {"roles": _ROLES})).first() is None:
        raise ErrorAbasto(CodigoError.SIN_PERMISO, mensaje="Tu acceso a esta empresa cambió mientras se preparaba el archivo.")


class _Turnos:
    """Los lugares de un proceso: qué empresas tienen una exportación activa y quién la arma ahora."""

    def __init__(self) -> None:
        self.en_cola: dict[UUID, float] = {}
        self.descargando: dict[UUID, float] = {}
        self.armando = asyncio.Semaphore(1)

    def _olvidar_vencidas(self) -> None:
        """Un lugar de descarga no dura más que su tope, aunque algo impida soltarlo. El de la cola se suelta con su tarea."""
        limite = time.monotonic() - TIEMPO_DESCARGA - MARGEN_DE_LUGAR
        for empresa_id in [e for e, desde in self.descargando.items() if desde < limite]:
            del self.descargando[empresa_id]

    def tomar(self, empresa_id: UUID) -> None:
        self._olvidar_vencidas()
        if empresa_id in self.en_cola or empresa_id in self.descargando:
            raise _ya_en_curso()
        if len(self.en_cola) >= MAXIMO_EN_COLA:
            raise _no_disponible("Hay varias descargas en curso. Intenta de nuevo en un minuto.")
        self.en_cola[empresa_id] = time.monotonic()

    def exigir_lugar_de_descarga(self) -> None:
        """Antes de armar: como se arma una a la vez, al terminar el lugar sigue libre."""
        self._olvidar_vencidas()
        if len(self.descargando) >= MAXIMO_DESCARGANDO:
            raise _no_disponible("Hay varias descargas en curso. Intenta de nuevo en un minuto.")

    def pasar_a_descarga(self, empresa_id: UUID) -> Callable[[], None]:
        """Del armado a la descarga. Devuelve cómo soltar ese lugar; si venció y ya es de otra exportación, no lo toca."""
        self.en_cola.pop(empresa_id, None)
        desde = time.monotonic()
        self.descargando[empresa_id] = desde

        def soltar() -> None:
            if self.descargando.get(empresa_id) == desde:
                del self.descargando[empresa_id]

        return soltar

    @asynccontextmanager
    async def armar(self) -> AsyncIterator[None]:
        try:
            await asyncio.wait_for(self.armando.acquire(), ESPERA_MAXIMA)
        except TimeoutError:
            raise _no_disponible("Hay otra descarga preparándose. Intenta de nuevo en un minuto.") from None
        try:
            yield
        finally:
            self.armando.release()


_TURNOS: WeakKeyDictionary[asyncio.AbstractEventLoop, _Turnos] = WeakKeyDictionary()


def _turnos() -> _Turnos:
    """Los de este proceso (por bucle: las pruebas usan uno por cliente)."""
    return _TURNOS.setdefault(asyncio.get_running_loop(), _Turnos())


@dataclass
class ExportacionLista:
    """El ZIP en su archivo temporal, listo para leerse, y las filas de cada CSV. `cerrar` borra el archivo y libera el lugar."""

    archivo: IO[bytes]
    nombre: str
    tamano: int
    filas: dict[str, int]
    al_cerrar: Callable[[], None]
    cerrada: bool = False

    def cerrar(self) -> None:
        if not self.cerrada:
            self.cerrada = True
            self.archivo.close()
            self.al_cerrar()

    def __del__(self) -> None:  # una respuesta que nunca se llegó a enviar
        self.cerrar()

    def trozos(self) -> Iterator[bytes]:
        try:
            while trozo := self.archivo.read(TAMANO_TROZO):
                yield trozo
        finally:
            self.cerrar()


async def _armar(
    motor: AsyncEngine, contexto: ContextoC7, sid: str | None, archivo: IO[bytes]
) -> tuple[datetime, dict[str, int]]:
    limite = asyncio.get_running_loop().time() + TIEMPO_TOTAL
    conteo: dict[str, int] = {}
    async with sesion_de_empresa(motor.execution_options(isolation_level="REPEATABLE READ"), contexto) as sesion:
        if not (await sesion.execute(_TOMAR)).scalar_one():
            raise _ya_en_curso()
        await exigir_permiso_vigente(sesion, sid)
        empresa = (await sesion.execute(_EMPRESA)).one()
        with zipfile.ZipFile(archivo, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as zip_:
            for tabla in TABLAS_EXPORTADAS:
                conteo[tabla.nombre] = await _escribir_tabla(sesion, zip_, tabla, limite)
            zip_.writestr("LEEME.txt", _leeme(str(empresa.nombre_fantasia), empresa.ahora, conteo).encode("utf-8"))
    ahora: datetime = empresa.ahora
    return ahora, conteo


_CONSULTA_CANCELADA: Final = "57014"


async def exportar_empresa(motor: AsyncEngine, contexto: ContextoC7, sid: str | None = None) -> ExportacionLista:
    """Arma el ZIP de la empresa del contexto. Con otra empresa, plataforma o sin empresa no hay qué exportar: lo exige la RLS.

    Quien lo recibe llama a `cerrar` (o termina de leer `trozos`): hasta entonces ocupa el lugar de su empresa.
    """
    if contexto.empresa_id is None or contexto.es_plataforma or contexto.usuario_id is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    turnos = _turnos()
    turnos.tomar(contexto.empresa_id)
    archivo: Any = None
    try:
        async with turnos.armar():
            turnos.exigir_lugar_de_descarga()
            archivo = tempfile.TemporaryFile(prefix="abasto-exportacion-")  # noqa: SIM115 -- lo cierra `ExportacionLista`
            try:
                async with asyncio.timeout(TIEMPO_TOTAL):
                    ahora, conteo = await _armar(motor, contexto, sid, archivo)
            except TimeoutError:
                raise _no_disponible(
                    "Tardamos demasiado en preparar tus datos. Intenta de nuevo; si se repite, escríbenos."
                ) from None
            except (DBAPIError, psycopg.Error) as error:
                if getattr(getattr(error, "orig", error), "sqlstate", None) != _CONSULTA_CANCELADA:
                    raise
                raise _no_disponible(
                    "Tardamos demasiado en preparar tus datos. Intenta de nuevo; si se repite, escríbenos."
                ) from None
            tamano = archivo.tell()
            archivo.seek(0)
            dia = ahora.astimezone(ZONA_SANTIAGO).strftime("%Y-%m-%d")
            soltar = turnos.pasar_a_descarga(contexto.empresa_id)
            return ExportacionLista(archivo, f"abasto-datos-empresa-{dia}.zip", tamano, conteo, soltar)
    except BaseException:
        if archivo is not None:
            archivo.close()
        raise
    finally:
        turnos.en_cola.pop(contexto.empresa_id, None)
