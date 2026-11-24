"""Descargar todos los datos de la empresa: un ZIP con un CSV por tabla (06 RF-SEG-032 y RF-SEG-016.CA1; 01 RF-PLAT-081.CA6).

Se lee como `abasto_api` con el contexto de quien lo pide (Administrador), así la RLS aísla la empresa, y además cada consulta
filtra por `app.empresa_actual()`. Todo sale de una sola transacción `REPEATABLE READ`: las tablas calzan entre sí.

Memoria acotada (el servidor tiene 512 MB): las filas llegan con un cursor del servidor, por lotes, y el ZIP se escribe en un
archivo temporal del disco que el sistema borra al cerrarlo; se arma uno a la vez por proceso. La conexión se devuelve antes de
empezar la descarga, así que una descarga lenta no ocupa la base, y una falla llega como error y no como un ZIP cortado.

Qué sale: `TABLAS_EXPORTADAS` (lo que no está ahí está en `TABLAS_FUERA` con su motivo; una prueba compara las dos con el
catálogo). Nunca salen las columnas de credenciales, tokens, huellas ni claves (`COLUMNA_RESERVADA`), ni las `bytea`.

TODO(definitiva): `exportacion` + `documentos.exportar` con el almacenamiento privado y URL firmada (07 RF-API-017); la versión 1
no tiene almacenamiento de objetos, así que el archivo se arma y se entrega en la misma petición y no queda guardado.
"""

import asyncio
import csv
import io
import json
import re
import tempfile
import zipfile
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import IO, Any, Final
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from abasto_api.bd.adaptador import ContextoC7, sesion_de_empresa
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.tipos import ZONA_SANTIAGO
from abasto_api.planes import FILA_PLAN_ASIGNADO

FILAS_POR_LOTE: Final = 1000
TAMANO_TROZO: Final = 64 * 1024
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
    TablaExportada("traslado"),
    TablaExportada("traslado_linea"),
    TablaExportada("traslado_recepcion"),
    TablaExportada("onboarding", archivo="configuracion_inicial"),
    TablaExportada("conector", frozenset({"configuracion", "avance", "ultimo_error"})),
    TablaExportada(FILA_PLAN_ASIGNADO, frozenset({"motivo"})),
    TablaExportada("solicitud_plan_pago", frozenset({"notas", "motivo_descarte", "motivo_descarte_texto"})),
    TablaExportada("reunion", frozenset({"bloqueo"})),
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
    "carga_parte": "El archivo original de una carga, que RF-SEG-032.CA4 deja fuera.",
    "clave_idempotencia": "Registro técnico que vence en horas; repite respuestas de la API.",
    "conector_ejecucion": "Registro técnico de las sincronizaciones; puede traer respuestas del sistema conectado.",
    "consumo_ia": "Medición técnica del uso de IA (tokens y costo de Abasto).",
    "envio_correo": "Registro técnico del correo; lo enviado a proveedores está en orden_compra.",
    "integracion_plan_pago": "Notas internas del equipo de Abasto sobre la integración.",
    "reserva_ia": "Reserva técnica del tope de IA; vence en minutos.",
    "resumen_empresa": "Conteos que se calculan de las demás tablas para el panel de Abasto.",
    "suscripcion_push": "Credenciales del navegador de cada persona.",
}

_COLUMNAS = text(
    "SELECT a.attname AS nombre, format_type(a.atttypid, a.atttypmod) AS tipo FROM pg_attribute a "
    "WHERE a.attrelid = to_regclass(:tabla) AND a.attnum > 0 AND NOT a.attisdropped "
    "AND has_column_privilege(a.attrelid, a.attnum, 'SELECT') ORDER BY a.attnum"
)
_FORMULA: Final = frozenset("=+-@＝＋－＠")
_CONTROL: Final = frozenset("\t\r\n")


def celda(valor: object) -> str:
    """El texto de una celda. Un texto que Excel podría leer como fórmula lleva un apóstrofo (RF-SEG-016.CA1).

    Los números, fechas y booleanos no son texto: un `-5` sigue siendo un número. Los decimales van con coma.
    """
    if valor is None:
        return ""
    if isinstance(valor, bool):
        return "sí" if valor else "no"
    if isinstance(valor, Decimal):
        return f"{valor:f}".replace(".", ",")
    if isinstance(valor, int | float):
        return str(valor).replace(".", ",")
    if isinstance(valor, datetime):
        return valor.astimezone(ZONA_SANTIAGO).isoformat(sep=" ", timespec="seconds")
    if isinstance(valor, date | UUID):
        return str(valor)
    if isinstance(valor, list | tuple):
        texto = ", ".join("" if x is None else str(x) for x in valor)
    elif isinstance(valor, dict):
        texto = json.dumps(valor, ensure_ascii=False, default=str)
    else:
        texto = str(valor)
    texto = texto.replace("\x00", "")
    if not texto:
        return ""
    limpio = texto.lstrip()
    if texto[0] in _CONTROL or (limpio and limpio[0] in _FORMULA):
        return f"'{texto}"
    return texto


def columnas_que_salen(columnas: Sequence[tuple[str, str]], tabla: TablaExportada) -> list[str]:
    """Las columnas `(nombre, tipo)` de la tabla menos las reservadas, las binarias y las que la tabla deja fuera."""
    return [n for n, tipo in columnas if tipo != "bytea" and n not in tabla.sin and not COLUMNA_RESERVADA.search(n)]


class _EscritorCsv:
    """Un CSV dentro del ZIP, en UTF-8 con BOM."""

    def __init__(self, zip_: zipfile.ZipFile, nombre: str) -> None:
        self._texto = io.TextIOWrapper(zip_.open(nombre, "w", force_zip64=True), encoding="utf-8", newline="")
        self._texto.write(BOM)
        self._csv = csv.writer(self._texto, delimiter=SEPARADOR, lineterminator="\r\n")

    def filas(self, filas: Sequence[Sequence[object]]) -> None:
        self._csv.writerows([celda(v) for v in fila] for fila in filas)

    def cerrar(self) -> None:
        self._texto.close()


def _consulta(tabla: TablaExportada, columnas: Sequence[str]) -> str:
    propia = "id" if tabla.tabla == "empresa" else "empresa_id"
    lista = ", ".join(f't."{c}"' for c in columnas)
    if tabla.tabla == "membresia":
        lista += (
            ", (SELECT u.nombre FROM abasto.usuario u WHERE u.id = t.usuario_id) AS nombre"
            ", (SELECT u.correo FROM abasto.usuario u WHERE u.id = t.usuario_id) AS correo"
        )
    donde = f" AND {tabla.donde}" if tabla.donde else ""
    return f"SELECT {lista} FROM abasto.{tabla.tabla} t WHERE t.{propia} = (SELECT app.empresa_actual()){donde}"


async def _escribir_tabla(sesion: AsyncSession, zip_: zipfile.ZipFile, tabla: TablaExportada) -> int:
    columnas = [(str(f.nombre), str(f.tipo)) for f in await sesion.execute(_COLUMNAS, {"tabla": f"abasto.{tabla.tabla}"})]
    salen = columnas_que_salen(columnas, tabla)
    total = 0
    escritor = _EscritorCsv(zip_, tabla.nombre)
    try:
        resultado = await sesion.stream(
            text(_consulta(tabla, salen)), execution_options={"stream_results": True, "max_row_buffer": FILAS_POR_LOTE}
        )
        escritor.filas([list(resultado.keys())])
        async for lote in resultado.partitions(FILAS_POR_LOTE):
            await asyncio.to_thread(escritor.filas, [tuple(f) for f in lote])
            total += len(lote)
    finally:
        escritor.cerrar()
    return total


def _leeme(nombre_empresa: str, generado: datetime, conteo: Mapping[str, int]) -> str:
    cuando = generado.astimezone(ZONA_SANTIAGO).strftime("%d-%m-%Y a las %H:%M")
    lineas = [
        f"Datos de {nombre_empresa} en Abasto, generados el {cuando}.",
        "",
        "Cada archivo es un CSV en UTF-8, separado por punto y coma, con la fila de títulos. Las fechas van en hora de Santiago",
        "y los decimales con coma. Un apóstrofo al comienzo de un texto evita que una planilla lo lea como fórmula.",
        "",
        "Archivo: filas",
        *(f"{archivo}: {filas}" for archivo, filas in conteo.items()),
        "",
        "No se incluyen contraseñas, códigos, enlaces de un uso ni credenciales de integraciones; los archivos originales que",
        "subiste; las conversaciones de otras personas con Abastín; ni los registros internos del equipo de Abasto.",
    ]
    return BOM + "\r\n".join(lineas) + "\r\n"


_EMPRESA = text("SELECT nombre_fantasia, now() AS ahora FROM abasto.empresa WHERE id = app.empresa_actual()")
_CANDADOS: dict[int, asyncio.Semaphore] = {}


def _candado() -> asyncio.Semaphore:
    """Un ZIP a la vez por proceso (y por bucle: las pruebas usan uno por cliente)."""
    return _CANDADOS.setdefault(id(asyncio.get_running_loop()), asyncio.Semaphore(1))


@dataclass
class ExportacionLista:
    """El ZIP en su archivo temporal, listo para leerse, y las filas de cada CSV. Se cierra al terminar de enviarlo."""

    archivo: IO[bytes]
    nombre: str
    tamano: int
    filas: dict[str, int]

    def trozos(self) -> Iterator[bytes]:
        try:
            while trozo := self.archivo.read(TAMANO_TROZO):
                yield trozo
        finally:
            self.archivo.close()


async def exportar_empresa(motor: AsyncEngine, contexto: ContextoC7) -> ExportacionLista:
    """Arma el ZIP de la empresa del contexto. Con otra empresa, plataforma o sin empresa no hay qué exportar: lo exige la RLS."""
    if contexto.empresa_id is None or contexto.es_plataforma or contexto.usuario_id is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    async with _candado():
        archivo: Any = tempfile.TemporaryFile(prefix="abasto-exportacion-")  # noqa: SIM115 -- lo cierra `ExportacionLista`
        try:
            lectura = motor.execution_options(isolation_level="REPEATABLE READ")
            conteo: dict[str, int] = {}
            async with sesion_de_empresa(lectura, contexto) as sesion:
                empresa = (await sesion.execute(_EMPRESA)).first()
                if empresa is None:
                    raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
                with zipfile.ZipFile(archivo, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zip_:
                    for tabla in TABLAS_EXPORTADAS:
                        conteo[tabla.nombre] = await _escribir_tabla(sesion, zip_, tabla)
                    zip_.writestr("LEEME.txt", _leeme(str(empresa.nombre_fantasia), empresa.ahora, conteo).encode("utf-8"))
            tamano = archivo.tell()
            archivo.seek(0)
            dia = empresa.ahora.astimezone(ZONA_SANTIAGO).strftime("%Y-%m-%d")
            return ExportacionLista(archivo, f"abasto-datos-empresa-{dia}.zip", tamano, conteo)
        except BaseException:
            archivo.close()
            raise
