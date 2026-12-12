"""La carga en dos pasos (02 RF-DAT-040 a RF-DAT-046): subir por partes, analizar, revisar y recién entonces confirmar.

1. `crear`: la persona declara tipo, nombre y tamaño (hasta `carga_tamano_max_mb`, 100 MB); el archivo llega en partes de
   hasta `PARTE_MAX_BYTES` (el tope de cuerpo de la API es 1 MB) y la web muestra el avance.
2. `analizar`: lee el archivo con `compras.lector` y prueba guardarlo dentro de un punto de guardado que se deshace, para que
   los errores que dependen de la base (un producto que no existe) se vean antes de confirmar. Nada queda guardado.
3. `confirmar`: lo mismo, pero se queda con lo guardado si no hay errores, recuerda el mapeo de la empresa y borra el archivo.
   En ventas, si reemplazar el período borraría productos que el archivo no trae, la persona elige antes cómo reemplazar.
   En stock, si el archivo no trae Fecha, se usa la de hoy en Chile y se dice en el resumen; la persona puede elegir otra.
   En ventas, las filas sin Cantidad se omiten o quedan en cero según lo que elige la persona (se propone omitirlas).

Los archivos grandes se analizan y confirman en segundo plano (`UMBRAL_SEGUNDO_PLANO_BYTES`); la web consulta el estado y el
avance. Si el proceso muere a mitad del paso, la carga no queda `analizando` ni `confirmando` para siempre: la siguiente consulta
(o la vigilancia del trabajador) la da por interrumpida cuando nadie tiene su fila tomada, y vuelve a `rechazada` o `lista` con
aviso. La confirmación es una sola transacción, así que no deja nada a medias, y el `intento` impide que una tarea tardía
trabaje encima de un reintento (docs/superpowers/specs/2026-11-27-robustez.md §1).
TODO(definitiva): el trabajo `cargas.procesar` en el trabajador de Procrastinate (06 RF-ARQ-007) en vez de una tarea de fondo de
la API, y la clave `carga_tamano_max_mb` leída de `configuracion_plataforma`.
"""

import contextlib
import json
import tempfile
from collections.abc import AsyncIterator, Awaitable, Callable, Iterable, Sequence
from dataclasses import asdict
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Final, Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from abasto_api import planes
from abasto_api.auditoria.acciones import Accion
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.bd.adaptador import ContextoC7, punto_de_guardado, sesion_de_empresa
from abasto_api.compras import aislado, lector, servicio, xls
from abasto_api.compras.planillas import CAMPOS, Lectura, TipoPlanilla, normalizar
from abasto_api.errores import CodigoError, ErrorAbasto

TAMANO_MAX_MB: Final = 100
"""`carga_tamano_max_mb` de 00 §8.3 (02 RF-DAT-032.CA1)."""
TAMANO_MAX_BYTES: Final = TAMANO_MAX_MB * 1024 * 1024
PARTE_MAX_BYTES: Final = 1_000_000
"""Cada parte cabe en el tope de cuerpo de 1 MB de la API (06 RF-SEG-018.CA4)."""
UMBRAL_SEGUNDO_PLANO_BYTES: Final = 2 * 1024 * 1024
"""Desde aquí el análisis y la confirmación no esperan en la solicitud: corren en segundo plano y la web consulta el avance."""

_TIPOS: Final = ("proveedores", "productos", "ventas", "stock")

MINUTOS_GRACIA_CARGA: Final = 2
"""Una carga `analizando` o `confirmando` sin cambios hace más que esto y sin nadie que tenga su fila tomada quedó huérfana. La
tarea viva tiene la fila tomada durante todo el paso: lee el archivo en un hilo (el bucle sigue atendiendo) y con la espera de su
transacción ampliada (`ESPERA_DURANTE_LA_LECTURA`), así que Postgres no le corta la conexión mientras lee. Los minutos cubren el
instante entre la respuesta 202 y el momento en que la tarea la toma."""
ESPERA_DURANTE_LA_LECTURA: Final = "15min"
"""La espera sin actividad de la transacción del paso mientras lee el archivo en un hilo (en vez de los 60 s de
`ESPERA_EN_TRANSACCION`). Un CSV de 12 MB tarda unos 10 s en una máquina de desarrollo; uno de 100 MB con la CPU de Render puede
pasar varios minutos sin hablarle a la base. Con 60 s Postgres cortaba la conexión, soltaba la fila y la carga se daba por
interrumpida sin que nada se hubiera caído."""
MENSAJE_ANALISIS_INTERRUMPIDO: Final = (
    "Se cortó la revisión del archivo antes de terminar (por ejemplo, porque el servidor se reinició). No se guardó nada. "
    "Vuelve a revisarlo: no tienes que subirlo de nuevo. Si se corta otra vez, divídelo en archivos más chicos."
)
MENSAJE_CONFIRMACION_INTERRUMPIDA: Final = (
    "Se cortó la confirmación antes de terminar (por ejemplo, porque el servidor se reinició). No se guardó ninguna fila de "
    "este archivo. Revisa y confirma de nuevo. Si se corta otra vez, divídelo en archivos más chicos."
)
MENSAJE_FALLA: Final = "No pudimos terminar de revisar el archivo. Inténtalo de nuevo."
_VUELTA_SI_SE_INTERRUMPE: Final = {"analizando": "rechazada", "confirmando": "lista"}
_SIN_PREGUNTAS_PENDIENTES: Final = "analisis = analisis - 'reemplazo_pendiente' - 'fecha_stock_pendiente'"


PREGUNTA_FECHA_STOCK: Final = "¿De qué fecha es este stock?"
TEXTO_FECHA_DE_HOY: Final = "El archivo no trae Fecha: si no eliges otra, guardamos el stock con la de hoy, {hoy:%d-%m-%Y}."
ANOS_DE_STOCK: Final = 10
"""Lo más antiguo que se acepta al elegir la fecha de un stock."""

Modo = Literal["periodo", "pares"]
AvisoMeses = Literal["ideal", "ok", "sin_temporada", "provisional", "muy_corto"]
TEXTO_AVISO_MESES: Final[dict[str, str]] = {
    "ideal": "Con esta carga tengo {n} meses de ventas. Con eso veo bien la temporada.",
    "ok": "Con esta carga tengo {n} meses de ventas. Sirve; con 24 meses vería mejor la temporada.",
    "sin_temporada": (
        "Con esta carga tengo solo {n} meses de ventas. Te sugiero cantidades, pero sin un año completo no veo la "
        "temporada. Lo ideal son 12 meses (mejor 24)."
    ),
    "provisional": (
        "Con esta carga tengo solo {n} meses de ventas. Mis cantidades serán provisionales y chicas, y tendrás que "
        "confirmarlas. Súbeme 12 meses (ideal 24)."
    ),
    "muy_corto": "Tengo menos de un mes de ventas. Así no puedo sugerir cantidades: súbeme al menos 12 meses (ideal 24).",
}
"""Lo que Abasto y la pantalla de revisión dicen tal cual según los meses de ventas que tendrá la empresa (confianza T1)."""


def meses_entre(desde: date, hasta: date) -> int:
    """Meses completos de `desde` a `hasta`, ambos incluidos: del 01-01 al 31-12 son 12; del 01-01 al 15-01, 0."""
    fin = hasta + timedelta(days=1)
    meses = (fin.year - desde.year) * 12 + fin.month - desde.month
    return max(0, meses - (1 if fin.day < desde.day else 0))


def aviso_de_meses(meses_total: int) -> AvisoMeses:
    """≥ 24 ideal, 12–23 ok, 3–11 sin temporada, 1–2 provisional, < 1 muy corto."""
    if meses_total >= 24:
        return "ideal"
    if meses_total >= 12:
        return "ok"
    if meses_total >= 3:
        return "sin_temporada"
    if meses_total >= 1:
        return "provisional"
    return "muy_corto"


Tramo = tuple[date, date]
"""La primera y la última fecha con ventas de un mes calendario."""


def tramos_por_mes(fechas: Iterable[date]) -> list[Tramo]:
    """Cada mes con ventas, con su primera y su última fecha."""
    por_mes: dict[tuple[int, int], Tramo] = {}
    for fecha in fechas:
        clave = (fecha.year, fecha.month)
        inicio, fin = por_mes.get(clave, (fecha, fecha))
        por_mes[clave] = (min(inicio, fecha), max(fin, fecha))
    return sorted(por_mes.values())


def _mes(fecha: date) -> int:
    return fecha.year * 12 + fecha.month


def meses_continuos(tramos: Iterable[Tramo]) -> int:
    """Los meses con ventas sin contar los huecos: une los tramos de meses seguidos y suma `meses_entre` de cada bloque.

    Dos meses de 2024 y dos de 2026 son 4 meses, no 26: el hueco de 2025 no es historia.
    """
    total = 0
    bloque: Tramo | None = None
    for inicio, fin in sorted(tramos):
        if bloque is not None and _mes(inicio) <= _mes(bloque[1]) + 1:
            bloque = (bloque[0], max(bloque[1], fin))
            continue
        if bloque is not None:
            total += meses_entre(*bloque)
        bloque = (inicio, fin)
    return total + (meses_entre(*bloque) if bloque is not None else 0)


def meses_de_ventas(archivo: Sequence[Tramo], guardado: Sequence[Tramo] = ()) -> dict[str, Any]:
    """Los meses del archivo y los que tendrá la empresa sumando lo ya guardado (una carga de 1 mes que completa 24 es ideal).

    `archivo` y `guardado` son tramos por mes (`tramos_por_mes`); `guardado` ya viene sin lo que la carga reemplaza. Los
    huecos no cuentan como meses.
    """
    desde, hasta = min(t[0] for t in archivo), max(t[1] for t in archivo)
    total = meses_continuos([*archivo, *guardado])
    aviso = aviso_de_meses(total)
    return {
        "meses_archivo": meses_continuos(archivo),
        "desde": desde.isoformat(),
        "hasta": hasta.isoformat(),
        "meses_total": total,
        "aviso_meses": aviso,
        "aviso_meses_texto": TEXTO_AVISO_MESES[aviso].format(n=total),
    }


_MESES_SIN_PERIODO: Final = text(
    """
    SELECT min(v.fecha), max(v.fecha) FROM abasto.venta v
     WHERE NOT EXISTS (
           SELECT 1 FROM unnest(CAST(:sucursales AS uuid[]), CAST(:desdes AS date[]), CAST(:hastas AS date[]))
                         AS x(sucursal, desde, hasta)
            WHERE x.sucursal = v.sucursal_id AND v.fecha BETWEEN x.desde AND x.hasta)
     GROUP BY date_trunc('month', v.fecha)
    """
)
_MESES_SIN_PARES: Final = text(
    """
    SELECT min(v.fecha), max(v.fecha) FROM abasto.venta v
     WHERE NOT EXISTS (
           SELECT 1 FROM unnest(CAST(:sucursales AS uuid[]), CAST(:productos AS uuid[]), CAST(:desdes AS date[]),
                                CAST(:hastas AS date[])) AS x(sucursal, producto, desde, hasta)
            WHERE x.sucursal = v.sucursal_id AND x.producto = v.producto_id AND v.fecha BETWEEN x.desde AND x.hasta)
     GROUP BY date_trunc('month', v.fecha)
    """
)
"""Lo ya guardado sin lo que la carga reemplaza, según el modo (`servicio.PoliticaReemplazo`)."""


async def _meses_de_la_carga(
    sesion: AsyncSession, lectura: Lectura, resueltas: Sequence[servicio.Resuelta], modo: Modo
) -> dict[str, Any]:
    fechas = [
        dia
        for _, f in lectura.filas
        if isinstance(f.get("fecha"), date)
        for dia in (f["fecha"], lector.ultimo_dia_de_venta(f))  # una venta mensual cubre su mes entero
    ]
    if not fechas:
        return {}
    sucursales, pares = servicio.rangos_de_ventas(resueltas)
    if modo == "periodo":
        consulta, rangos = _MESES_SIN_PERIODO, list(sucursales.values())
        parametros: dict[str, Any] = {"sucursales": list(sucursales)}
    else:
        consulta, rangos = _MESES_SIN_PARES, list(pares.values())
        parametros = {"sucursales": [s for s, _ in pares], "productos": [p for _, p in pares]}
    parametros |= {"desdes": [d for d, _ in rangos], "hastas": [h for _, h in rangos]}
    filas = (await sesion.execute(consulta, parametros)).all()
    return meses_de_ventas(tramos_por_mes(fechas), [(f[0], f[1]) for f in filas])


async def _revision(sesion: AsyncSession, analisis: lector.Analisis, cuerpo: dict[str, Any]) -> dict[str, Any]:
    """Lo que la persona ve antes de confirmar. En ventas y stock suma el aviso de sucursal; en stock, la pregunta por la fecha
    si el archivo no la trae (`fecha_stock`, nulo si no hace falta); en ventas, lo que se borraría de productos que no vienen
    (`reemplazo`, nulo si nada) y los meses según cada forma de reemplazar."""
    datos = analisis.a_json()
    tipo, lectura = analisis.tipo, analisis.lectura
    datos["resumen"] = [*datos["resumen"], *lectura.avisos]
    datos["opciones"] = {**cuerpo}
    datos["lista_para_confirmar"] = not analisis.faltantes and not lectura.errores and bool(lectura.filas)
    datos["aviso_orden"] = await _aviso_de_orden(sesion, analisis) if lectura.errores else None
    if tipo not in ("ventas", "stock"):
        return datos
    sin_columna = bool(analisis.columnas) and all(c.campo != "sucursal" for c in analisis.columnas)
    datos["aviso_sucursal"] = await servicio.aviso_sin_sucursal(sesion) if sin_columna and not analisis.faltantes else None
    if tipo == "stock":
        preguntar = datos["lista_para_confirmar"] and servicio.filas_sin_fecha(lectura)
        hoy = servicio.hoy()
        minima = fecha_minima_de_stock(hoy)
        datos["fecha_stock"] = (
            {
                "pregunta": PREGUNTA_FECHA_STOCK,
                "minima": minima.isoformat(),
                "maxima": hoy.isoformat(),
                "aviso_minima": _aviso_fecha_antigua(minima),
                "opcional": True,
                "por_omision": hoy.isoformat(),
                "aviso": TEXTO_FECHA_DE_HOY.format(hoy=hoy),
            }
            if preguntar
            else None
        )
        return datos
    resueltas = await servicio.ventas_resueltas(sesion, lectura)
    perdidas = await servicio.perdidas_de_ventas(sesion, resueltas) if datos["lista_para_confirmar"] else []
    datos["reemplazo"] = None
    if not perdidas:
        datos.update(await _meses_de_la_carga(sesion, lectura, resueltas, cuerpo.get("reemplazar") or "periodo"))
        return datos
    datos["reemplazo"] = reemplazo = servicio.reemplazo_a_json(perdidas)
    por_modo = {}
    for opcion in reemplazo["opciones"]:
        por_modo[opcion["valor"]] = meses = await _meses_de_la_carga(sesion, lectura, resueltas, opcion["valor"])
        opcion.update(meses)
    # Sin elegir, los meses se cuentan sin borrar nada que el archivo no traiga.
    datos.update(por_modo[cuerpo.get("reemplazar") or "pares"])
    return datos


def _lo_que_se_borraria(reemplazo: dict[str, Any] | None) -> list[tuple[Any, ...]]:
    sucursales = (reemplazo or {}).get("sucursales", [])
    return [(s["sucursal_id"], s["desde"], s["hasta"], s["filas"], s["productos"], s.get("huella")) for s in sucursales]


async def _como_reemplazar(sesion: AsyncSession, previa: Any, lectura: Lectura, cuerpo: dict[str, Any]) -> Modo | None:
    """Cómo reemplaza una confirmación de ventas, o `None` si hay que preguntarle (otra vez) a la persona.

    Se pregunta si borrar el período perdería productos que no vienen y no eligió, o si eligió borrarlo y lo que se borraría
    ya no es lo que vio. Un cliente que no sabe preguntar (`elige_reemplazo` falso: la web publicada antes de esta versión)
    carga igual, pero reemplazando solo lo que trae el archivo: nunca se borra en silencio.
    """
    elegido: Modo | None = cuerpo.get("reemplazar")
    if elegido == "pares":
        return elegido
    perdidas = await servicio.perdidas_de_ventas(sesion, await servicio.ventas_resueltas(sesion, lectura))
    if not perdidas:
        return "periodo"
    if elegido is None:
        return None if cuerpo.get("elige_reemplazo") else "pares"
    visto = (previa.analisis or {}).get("reemplazo")
    return elegido if _lo_que_se_borraria(visto) == _lo_que_se_borraria(servicio.reemplazo_a_json(perdidas)) else None


def fecha_minima_de_stock(hoy: date) -> date:
    """El mismo día de hace `ANOS_DE_STOCK` años (un 29 de febrero pasa al 28)."""
    dia = 28 if (hoy.month, hoy.day) == (2, 29) else hoy.day
    return hoy.replace(year=hoy.year - ANOS_DE_STOCK, day=dia)


def _aviso_fecha_antigua(minima: date) -> str:
    return f"La fecha no puede ser anterior al {minima:%d-%m-%Y}: son más de {ANOS_DE_STOCK} años."


def validar_fecha_stock(cuerpo: dict[str, Any]) -> None:
    """La fecha elegida para un stock sin Fecha no puede ser futura ni de hace más de `ANOS_DE_STOCK` años (un año mal
    escrito, como 0026, quedaría guardado como foto)."""
    elegida = cuerpo.get("fecha_stock")
    if elegida is None:
        return
    fecha, hoy = date.fromisoformat(elegida), servicio.hoy()
    if fecha > hoy:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="La fecha no puede ser posterior a hoy.")
    if fecha < (minima := fecha_minima_de_stock(hoy)):
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=_aviso_fecha_antigua(minima))


def _poner_fecha_de_stock(lectura: Lectura, cuerpo: dict[str, Any]) -> str | None:
    """Pone la fecha en las filas de stock que no la traen: la elegida o, si nadie eligió, la de hoy en Chile (decisión del
    fundador del 04-12-2026: la Fecha del stock es opcional y no se pregunta antes de guardar). Devuelve la frase del resumen
    que lo dice, o `None` si todas las filas traían su fecha."""
    sin_fecha = servicio.filas_sin_fecha(lectura)
    if not sin_fecha:
        return None
    elegida = cuerpo.get("fecha_stock")
    fecha = date.fromisoformat(elegida) if elegida is not None else servicio.hoy()
    for fila in sin_fecha:
        fila["fecha"] = fecha
    cuantas = f"{len(sin_fecha):,}".replace(",", ".") + (" fila" if len(sin_fecha) == 1 else " filas")
    cual = "la que elegiste" if elegida is not None else "la de hoy"
    return f"{cuantas} sin Fecha: guardamos el stock con {cual}, {fecha:%d-%m-%Y}."


_CUANTOS_PRODUCTOS = text("SELECT count(*) FROM abasto.producto WHERE eliminado_en IS NULL")
_CUANTOS_PROVEEDORES = text("SELECT count(*) FROM abasto.proveedor WHERE eliminado_en IS NULL")


async def _aviso_de_orden(sesion: AsyncSession, analisis: lector.Analisis) -> dict[str, Any] | None:
    """El aviso con el orden de las planillas (`lector.aviso_de_orden`), con lo que la empresa ya tiene (la RLS cuenta solo
    lo suyo)."""
    if analisis.tipo not in ("ventas", "stock", "productos"):
        return None
    productos = int((await sesion.execute(_CUANTOS_PRODUCTOS)).scalar_one())
    proveedores = int((await sesion.execute(_CUANTOS_PROVEEDORES)).scalar_one())
    filas = len({n for n, _ in analisis.lectura.filas})
    return lector.aviso_de_orden(analisis.tipo, analisis.lectura.errores, filas, productos=productos, proveedores=proveedores)


class _Deshacer(Exception):  # noqa: N818 -- es un control de flujo, no un error
    """Se lanza dentro del punto de guardado para deshacer la prueba de guardado del análisis."""


def _no_encontrada() -> ErrorAbasto:
    return ErrorAbasto(CodigoError.NO_ENCONTRADO, mensaje="No encontramos esa carga. Súbela de nuevo.")


HORAS_CARGA_ABANDONADA: Final = 24
"""Una carga `rechazada` sin cambios por más que esto se da por abandonada: se borran sus partes."""
HORAS_SUBIDA_ABANDONADA: Final = 2
"""Una carga que sigue `subiendo` después de esto se da por cortada (revisión 12-12-2026 #13): 100 MB en 2 horas son 14 KB/s.
Con 24 horas, una subida que se cortó dejaba a la empresa sin espacio para reintentarla hasta el día siguiente."""
DIAS_CARGA_LISTA: Final = 40
"""Una carga `lista` (por ejemplo, guardada para confirmarla el mes siguiente por el cupo del plan) se borra después de esto."""
PENDIENTE_MAX_MB: Final = 100
"""Lo más que una empresa puede tener subido sin confirmar, sumando sus cargas abiertas (revisión 12-12-2026 #1 y #5): sin
tope, una cuenta Gratis llenaba los 500 MB de Supabase Free en minutos con cargas que nunca confirmaba."""

_PURGAR_ABANDONADAS = text(
    """
    WITH viejas AS (
        SELECT id FROM abasto.carga_previa
         WHERE (estado = 'subiendo' AND actualizado_en < now() - make_interval(hours => :horas_subida))
            OR (estado = 'rechazada' AND actualizado_en < now() - make_interval(hours => :horas))
            OR (estado = 'lista' AND actualizado_en < now() - make_interval(days => :dias))
         FOR UPDATE SKIP LOCKED
    ), partes AS (
        DELETE FROM abasto.carga_parte WHERE carga_previa_id IN (SELECT id FROM viejas)
    )
    UPDATE abasto.carga_previa SET estado = 'descartada' WHERE id IN (SELECT id FROM viejas) RETURNING id
    """
)
_PENDIENTE = text(
    "SELECT coalesce(sum(tamano_bytes), 0) FROM abasto.carga_previa c WHERE estado IN ('subiendo', 'analizando', 'lista', "
    "'confirmando') OR (estado = 'rechazada' AND EXISTS (SELECT 1 FROM abasto.carga_parte p WHERE p.carga_previa_id = c.id))"
)
"""Lo subido sin confirmar. Una `rechazada` sin partes (el archivo no se podía leer, `_rechazar`) ya no ocupa espacio."""
_ABIERTAS = text(
    "SELECT id, tipo, nombre_archivo, tamano_bytes, estado, actualizado_en FROM abasto.carga_previa c "
    "WHERE (estado IN ('subiendo', 'lista') "
    "OR (estado = 'rechazada' AND EXISTS (SELECT 1 FROM abasto.carga_parte p WHERE p.carga_previa_id = c.id))) "
    "AND (CAST(:con_proveedores AS boolean) OR tipo <> 'proveedores') "
    "ORDER BY tamano_bytes DESC, actualizado_en DESC LIMIT 50"
)
"""Las cargas que ocupan espacio y se pueden descartar (`descartar`), para la lista «Archivos sin terminar» de Datos.

Cuarta vuelta: primero las que más pesan (T53). La lista corta en 50 y el tope de espacio suma todas: así, descartar lo
que se ve libera lo que hace falta. Las de proveedores, solo para quien puede editar proveedores (T51)."""
_CANDADO_DE_CARGAS = text("SELECT pg_advisory_xact_lock(hashtext('carga_previa:' || CAST(app.empresa_actual() AS text)))")
"""Crear una carga se hace de a una por empresa (tercera vuelta): sin candado, diez creaciones a la vez leían el mismo espacio
libre antes de que las otras insertaran y pasaban juntas el tope (cerca de 1 GB en vez de 100 MB)."""
TEXTO_PENDIENTE: Final = (
    "Tienes otros archivos subidos sin terminar que ya ocupan el espacio disponible. Descártalos en Datos, en «Archivos "
    "sin terminar», y vuelve a subir este. Una subida que se cortó se libera sola en 2 horas."
)
_CODIGOS_QUE_DEPENDEN_DE_LAS_OPCIONES: Final = frozenset({"HOJA_NO_ENCONTRADA"})


async def _rechazar(sesion: AsyncSession, carga_id: UUID, error: lector.ArchivoInvalido, **otros: Any) -> None:
    """Deja la carga `rechazada`. Si el archivo mismo no se puede leer (grande, con macros, roto), reintentarlo con otras
    opciones no sirve: se borran sus partes para que no siga ocupando el espacio de la empresa (revisión 12-12-2026 #13)."""
    if error.codigo not in _CODIGOS_QUE_DEPENDEN_DE_LAS_OPCIONES:
        await sesion.execute(text("DELETE FROM abasto.carga_parte WHERE carga_previa_id = :c"), {"c": carga_id})
    await _cambiar(sesion, carga_id, estado="rechazada", mensaje_error=str(error), progreso=100, **otros)


async def purgar_abandonadas(sesion: AsyncSession) -> int:
    """Descarta las cargas abandonadas de la empresa (la RLS la acota) y borra sus partes; devuelve cuántas."""
    filas = await sesion.execute(
        _PURGAR_ABANDONADAS,
        {"horas": HORAS_CARGA_ABANDONADA, "horas_subida": HORAS_SUBIDA_ABANDONADA, "dias": DIAS_CARGA_LISTA},
    )
    return len(filas.all())


def exigir_espacio(pendiente: int, tamano: int) -> None:
    """413 si con esta carga la empresa pasa `PENDIENTE_MAX_MB` sin confirmar."""
    if pendiente + tamano > PENDIENTE_MAX_MB * 1024 * 1024:
        raise ErrorAbasto(CodigoError.ARCHIVO_DEMASIADO_GRANDE, mensaje=TEXTO_PENDIENTE, detalle={"maximo_mb": PENDIENTE_MAX_MB})


async def crear(sesion: AsyncSession, tipo: str, nombre: str, tamano: int) -> dict[str, Any]:
    if tipo not in _TIPOS:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Ese tipo de archivo no existe.")
    if lector.extension(nombre) not in lector.EXTENSIONES:
        raise ErrorAbasto(CodigoError.FORMATO_NO_SOPORTADO, mensaje="Sube un Excel (.xlsx o .xls) o un CSV (.csv o .txt).")
    if tamano > TAMANO_MAX_BYTES:
        raise ErrorAbasto(CodigoError.ARCHIVO_DEMASIADO_GRANDE, detalle={"maximo_mb": TAMANO_MAX_MB})
    if lector.extension(nombre) in (".csv", ".txt") and tamano > lector.CSV_MAX_BYTES:
        # El lector lo rechazaría igual, pero recién después de subir y juntar todas las partes (cuarta vuelta, 12-12-2026).
        mensaje = xls.mensaje_libro_grande(tipo).replace("Este Excel", "Este archivo")
        raise ErrorAbasto(
            CodigoError.ARCHIVO_DEMASIADO_GRANDE, mensaje=mensaje, detalle={"maximo_mb": lector.CSV_MAX_BYTES // (1024 * 1024)}
        )
    await sesion.execute(_CANDADO_DE_CARGAS)
    await purgar_abandonadas(sesion)
    exigir_espacio(int((await sesion.execute(_PENDIENTE)).scalar_one()), tamano)
    partes = max(1, -(-tamano // PARTE_MAX_BYTES))
    fila = (
        await sesion.execute(
            text(
                "INSERT INTO abasto.carga_previa (tipo, nombre_archivo, tamano_bytes, partes_esperadas) "
                "VALUES (:t, :n, :b, :p) RETURNING id"
            ),
            {"t": tipo, "n": nombre[:255], "b": tamano, "p": partes},
        )
    ).one()
    return {"id": fila.id, "partes": partes, "parte_max_bytes": PARTE_MAX_BYTES}


async def _previa(sesion: AsyncSession, carga_id: UUID, *, bloquear: bool = False) -> Any:
    sql = (
        "SELECT id, tipo, nombre_archivo, tamano_bytes, partes_esperadas, estado, progreso, analisis, resultado, "
        "mensaje_error, intento, interrumpida_en, creado_por FROM abasto.carga_previa WHERE id = :c"
    )
    fila = (await sesion.execute(text(sql + (" FOR UPDATE" if bloquear else "")), {"c": carga_id})).first()
    if fila is None:
        raise _no_encontrada()
    return fila


async def guardar_parte(sesion: AsyncSession, carga_id: UUID, numero: int, contenido: bytes) -> dict[str, Any]:
    previa = await _previa(sesion, carga_id, bloquear=True)
    if previa.estado != "subiendo":
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Este archivo ya se terminó de subir.")
    if not 0 <= numero < previa.partes_esperadas:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Esa parte no corresponde a este archivo.")
    # Cada parte pesa exactamente lo que le toca del tamaño declarado (revisión 12-12-2026 #12): el tope de espacio de la
    # empresa suma lo declarado, así que una carga de 10 bytes no puede guardar 100 partes de 1 MB.
    esperado = previa.tamano_bytes - numero * PARTE_MAX_BYTES if numero == previa.partes_esperadas - 1 else PARTE_MAX_BYTES
    if not contenido or len(contenido) != esperado:
        raise ErrorAbasto(
            CodigoError.VALIDACION, mensaje="Esa parte no calza con el tamaño del archivo. Recarga la página y súbelo de nuevo."
        )
    await sesion.execute(
        text(
            "INSERT INTO abasto.carga_parte (carga_previa_id, numero, contenido) VALUES (:c, :n, :b) "
            "ON CONFLICT (carga_previa_id, numero) DO UPDATE SET contenido = EXCLUDED.contenido"
        ),
        {"c": carga_id, "n": numero, "b": contenido},
    )
    # Cada parte renueva `actualizado_en` (el disparador lo marca): las 2 horas de una subida cortada se cuentan desde la última
    # parte, no desde que se creó (tercera vuelta: una subida lenta pero viva se descartaba a la mitad).
    await sesion.execute(text("UPDATE abasto.carga_previa SET progreso = progreso WHERE id = :c"), {"c": carga_id})
    recibidas = (
        await sesion.execute(text("SELECT count(*) FROM abasto.carga_parte WHERE carga_previa_id = :c"), {"c": carga_id})
    ).scalar_one()
    return {"recibidas": recibidas, "partes": previa.partes_esperadas}


async def abiertas(sesion: AsyncSession, *, con_proveedores: bool = True) -> list[dict[str, Any]]:
    """Las cargas de la empresa que ocupan espacio sin confirmarse (revisión #13): sin esta lista, una carga `lista` que se
    dejó a medias ocupaba el espacio 40 días sin forma de descartarla."""
    filas = await sesion.execute(_ABIERTAS, {"con_proveedores": con_proveedores})
    return [dict(f) for f in filas.mappings()]


@contextlib.asynccontextmanager
async def _archivo(sesion: AsyncSession, previa: Any) -> AsyncIterator[Path]:
    """El archivo de la carga en un temporal del disco, escrito parte por parte, para que lo lea el hijo (`aislado`).

    Antes se juntaban todas las partes en memoria con `fetchall` y un `join` (cuarta vuelta, 12-12-2026): con 100 MB eran unos
    300 MB en la API (el bytea llega como texto hex, más las partes, más el archivo entero), antes del turno de lectura.
    """
    partes = (
        await sesion.execute(
            text(
                "SELECT numero, octet_length(contenido) AS largo FROM abasto.carga_parte WHERE carga_previa_id = :c "
                "ORDER BY numero"
            ),
            {"c": previa.id},
        )
    ).all()
    if [p.numero for p in partes] != list(range(previa.partes_esperadas)):
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Faltan partes del archivo. Súbelo de nuevo.")
    if sum(p.largo for p in partes) != previa.tamano_bytes:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="El archivo llegó incompleto. Súbelo de nuevo.")
    una_parte = text("SELECT contenido FROM abasto.carga_parte WHERE carga_previa_id = :c AND numero = :n")
    with tempfile.TemporaryDirectory(prefix="abasto-carga-", ignore_cleanup_errors=True) as carpeta:
        ruta = Path(carpeta) / "archivo"
        with ruta.open("wb") as archivo:
            for numero in range(previa.partes_esperadas):
                contenido = (await sesion.execute(una_parte, {"c": previa.id, "n": numero})).scalar_one()
                archivo.write(contenido)
                del contenido
        yield ruta


async def recordado(sesion: AsyncSession, tipo: str) -> dict[str, str]:
    """Encabezado normalizado → campo ("" = no usar), confirmado antes por esta empresa (la RLS deja ver solo la suya)."""
    filas = await sesion.execute(text("SELECT encabezado, campo FROM abasto.mapeo_columna WHERE tipo = :t"), {"t": tipo})
    return {f.encabezado: f.campo or "" for f in filas}


async def _codigos_existentes(sesion: AsyncSession, tipo: str) -> list[str]:
    tabla = "proveedor" if tipo == "proveedores" else "producto"
    filas = await sesion.execute(text(f"SELECT codigo FROM abasto.{tabla} WHERE eliminado_en IS NULL"))  # noqa: S608
    return [f.codigo for f in filas]


def _opciones(cuerpo: dict[str, Any]) -> dict[str, Any]:
    elegido: dict[int, str | None] = {}
    for clave, campo in (cuerpo.get("mapeo") or {}).items():
        if not str(clave).isascii() or not str(clave).isdigit():  # la posición de la columna: 0, 1, 2…
            raise ErrorAbasto(CodigoError.VALIDACION, mensaje="El mapeo de columnas no es válido: recarga el archivo.")
        elegido[int(clave)] = campo or None
    fusiones = [lector.Fusion(tuple(f["variantes"]), f["destino"]) for f in cuerpo.get("fusiones") or []]
    return {
        "hoja": cuerpo.get("hoja"),
        "fila_encabezado": cuerpo.get("fila_encabezado"),
        "elegido": elegido,
        "fusiones": fusiones,
        "sin_cantidad": cuerpo.get("sin_cantidad") or "omitir",
    }


def _validar_opciones(tipo: TipoPlanilla, opciones: dict[str, Any]) -> None:
    validos = {c.nombre for c in CAMPOS[tipo]}
    malos = [c for c in opciones["elegido"].values() if c is not None and c not in validos]
    if malos:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=f"El campo {malos[0]} no existe en este tipo de archivo.")
    repetidos = [c for c in validos if list(opciones["elegido"].values()).count(c) > 1]
    if repetidos:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=f"Elegiste {repetidos[0]} para dos columnas; deja solo una.")


def validar_mapeo(tipo: TipoPlanilla, cuerpo: dict[str, Any]) -> None:
    """El mapeo que manda el cliente, antes de pasar la carga a analizar o confirmar (también si el paso va en segundo plano)."""
    _validar_opciones(tipo, _opciones(cuerpo))


async def _probar_guardado(
    sesion: AsyncSession, tipo: TipoPlanilla, lectura: Lectura, *, quedarse: bool, modo: Modo = "periodo"
) -> int:
    """Corre el guardado de `servicio`. Sin `quedarse`, o con errores, lo deshace: la base queda como estaba."""
    guardadas = 0
    try:
        async with punto_de_guardado(sesion):
            resultado = await servicio.cargar(sesion, tipo, lectura, servicio.PoliticaReemplazo(modo))
            guardadas = resultado.filas_guardadas
            if resultado.errores or not quedarse:
                raise _Deshacer
    except _Deshacer:
        if quedarse:
            guardadas = 0
    return guardadas


async def _ejecutar(
    sesion: AsyncSession,
    tipo: TipoPlanilla,
    ruta: Path,
    nombre: str,
    opciones: dict[str, Any],
    mapeo_guardado: dict[str, str],
    existentes: list[str],
    hoy: date | None,
) -> lector.Analisis:
    """Lee el archivo en un proceso hijo con topes de memoria y tiempo (`aislado`), sin pasar del tope de lecturas del proceso
    (`hilos`), con la fila de la carga tomada.

    La lectura es CPU pura y no toca la base: en el bucle lo bloqueaba entero (otra tarea de fondo no alcanzaba a tomar su fila) y
    la transacción quedaba callada más de los 60 s de la conexión. Antes se amplía la espera de esta transacción (`SET LOCAL`,
    vuelve a la de la conexión al terminarla), también para el rato que espera turno en el tope.
    """
    await sesion.execute(text(f"SET LOCAL idle_in_transaction_session_timeout = '{ESPERA_DURANTE_LA_LECTURA}'"))
    return await aislado.analizar_archivo(
        tipo,
        ruta,
        nombre,
        hoja=opciones["hoja"],
        fila_encabezado=opciones["fila_encabezado"],
        elegido=opciones["elegido"],
        recordado=mapeo_guardado,
        fusiones=opciones["fusiones"],
        existentes=existentes,
        hoy=hoy,
        sin_cantidad=opciones["sin_cantidad"],
    )


async def _cambiar(sesion: AsyncSession, carga_id: UUID, **valores: Any) -> None:
    for clave in ("analisis", "resultado"):
        if clave in valores and valores[clave] is not None:
            valores[clave] = json.dumps(valores[clave], ensure_ascii=False, default=str)
    asignaciones = ", ".join(f"{k} = CAST(:{k} AS jsonb)" if k in ("analisis", "resultado") else f"{k} = :{k}" for k in valores)
    await sesion.execute(text(f"UPDATE abasto.carga_previa SET {asignaciones} WHERE id = :c"), {**valores, "c": carga_id})  # noqa: S608


async def _analizar_en_sesion(sesion: AsyncSession, carga_id: UUID, cuerpo: dict[str, Any], hoy: date | None) -> dict[str, Any]:
    previa = await _previa(sesion, carga_id, bloquear=True)
    tipo: TipoPlanilla = previa.tipo
    opciones = _opciones(cuerpo)
    _validar_opciones(tipo, opciones)
    mapeo_guardado, existentes = await recordado(sesion, tipo), await _codigos_existentes(sesion, tipo)
    try:
        async with _archivo(sesion, previa) as ruta:
            analisis = await _ejecutar(sesion, tipo, ruta, previa.nombre_archivo, opciones, mapeo_guardado, existentes, hoy)
    except lector.ArchivoInvalido as error:
        await _rechazar(sesion, carga_id, error, analisis=None)
        return {"estado": "rechazada", "mensaje_error": str(error), "codigo": error.codigo}
    if not analisis.faltantes and analisis.lectura.filas and not analisis.lectura.errores:
        await _probar_guardado(sesion, tipo, analisis.lectura, quedarse=False)
    datos = await _revision(sesion, analisis, cuerpo)
    await _cambiar(sesion, carga_id, estado="lista", progreso=100, analisis=datos, mensaje_error=None)
    return {"estado": "lista", "analisis": datos}


async def _recordar_mapeo(sesion: AsyncSession, tipo: str, columnas: list[lector.Columna]) -> None:
    """Guarda lo que la persona eligió (también "no usar"): la próxima carga de la empresa lo propone solo (RF-DAT-046)."""
    for columna in columnas:
        if columna.origen not in ("persona", "recordado"):
            continue
        clave = normalizar(columna.encabezado)[:200]
        if not clave:
            continue
        await sesion.execute(
            text(
                "INSERT INTO abasto.mapeo_columna (tipo, encabezado, campo) VALUES (:t, :e, :c) "
                "ON CONFLICT (empresa_id, tipo, encabezado) DO UPDATE SET campo = EXCLUDED.campo, "
                "actualizado_por = app.usuario_actual()"
            ),
            {"t": tipo, "e": clave, "c": columna.campo},
        )


async def _preguntar(
    sesion: AsyncSession, carga_id: UUID, analisis: lector.Analisis, cuerpo: dict[str, Any], marca: str
) -> dict[str, Any]:
    """No guarda: la carga queda lista, con la pregunta que falta responder (`marca`)."""
    datos = await _revision(sesion, analisis, cuerpo)
    datos[marca] = True
    await _cambiar(sesion, carga_id, estado="lista", progreso=100, analisis=datos, resultado=None, mensaje_error=None)
    return {"estado": "lista", "confirmada": False, "analisis": datos}


async def _confirmar_en_sesion(sesion: AsyncSession, carga_id: UUID, cuerpo: dict[str, Any], hoy: date | None) -> dict[str, Any]:
    previa = await _previa(sesion, carga_id, bloquear=True)
    tipo: TipoPlanilla = previa.tipo
    opciones = _opciones(cuerpo)
    _validar_opciones(tipo, opciones)
    mapeo_guardado, existentes = await recordado(sesion, tipo), await _codigos_existentes(sesion, tipo)
    try:
        async with _archivo(sesion, previa) as ruta:
            analisis = await _ejecutar(sesion, tipo, ruta, previa.nombre_archivo, opciones, mapeo_guardado, existentes, hoy)
    except lector.ArchivoInvalido as error:
        await _rechazar(sesion, carga_id, error)
        return {"estado": "rechazada", "mensaje_error": str(error)}
    lectura = analisis.lectura
    modo: Modo | None = "periodo"
    if tipo == "ventas" and not analisis.faltantes and not lectura.errores:
        await servicio.bloquear_ventas(sesion)  # lo que se decide aquí sigue valiendo al borrar
        modo = await _como_reemplazar(sesion, previa, lectura, cuerpo)
    if modo is None:
        return await _preguntar(sesion, carga_id, analisis, {**cuerpo, "reemplazar": None}, "reemplazo_pendiente")
    frase_fecha = None
    if tipo == "stock" and not analisis.faltantes and not lectura.errores:
        frase_fecha = _poner_fecha_de_stock(lectura, cuerpo)
    if analisis.faltantes:
        guardadas = 0
    else:
        guardadas = await _probar_guardado(sesion, tipo, lectura, quedarse=True, modo=modo)
    lectura.errores.sort(key=lambda e: e.fila)
    aceptada = not lectura.errores and guardadas > 0
    resultado: dict[str, Any] = {
        "aceptada": aceptada,
        "filas_leidas": len(lectura.filas),
        "filas_guardadas": guardadas,
        "total_errores": len(lectura.errores),
        "errores": [asdict(e) for e in lectura.errores[: servicio.MAX_ERRORES]],
        "grupos_errores": lector.agrupar_errores(lectura.errores),
        "columnas_ignoradas": lectura.columnas_ignoradas,
        "resumen": analisis.resumen(),
        # Lo que eligió la persona queda guardado con la carga (quién y cuándo están en la fila de `carga_previa`).
        "opciones": {"sin_cantidad": opciones["sin_cantidad"]} if tipo == "ventas" else {},
    }
    resultado["resumen"] = [*resultado["resumen"], *lectura.avisos]
    if frase_fecha is not None:
        resultado["resumen"] = [*resultado["resumen"], frase_fecha]
    if modo == "pares" and cuerpo.get("reemplazar") is None:  # lo que se decidió sin la persona se dice en el resultado
        resultado["resumen"] = [*resultado["resumen"], servicio.TEXTO_SOLO_LO_QUE_VIENE]
    if aceptada:
        await _recordar_mapeo(sesion, tipo, analisis.columnas)
        await sesion.execute(text("DELETE FROM abasto.carga_parte WHERE carga_previa_id = :c"), {"c": carga_id})
        await _cambiar(sesion, carga_id, estado="confirmada", progreso=100, resultado=resultado)
    else:
        datos = await _revision(sesion, analisis, cuerpo)
        datos["errores"] = resultado["errores"]
        datos["total_errores"] = resultado["total_errores"]
        datos["lista_para_confirmar"] = False
        await _cambiar(sesion, carga_id, estado="lista", progreso=100, resultado=resultado, analisis=datos)
    return {"estado": "confirmada" if aceptada else "lista", "confirmada": aceptada, "resultado": resultado}


TIPOS_CON_CUPO: Final = ("ventas", "productos")
"""Las cargas que gastan el cupo mensual de Gratis. Las de stock (lo esencial) y las de proveedores no (T2 de confianza)."""


async def cupo_para_confirmar(sesion: AsyncSession, carga_id: UUID) -> dict[str, Any] | None:
    """`None` si la carga se puede confirmar; si no, la respuesta de «esperando»: el cupo de cargas del mes se gastó.

    Se revisa al pedir confirmar, antes de pasar a `confirmando`. La carga sigue `lista` (no se borra ni se confirma sola: un
    archivo viejo podría pisar datos más nuevos) hasta que la persona la confirme el mes siguiente o con Premium. Las cargas
    de los primeros días desde el alta no gastan el cupo.
    """
    previa = await _previa(sesion, carga_id)
    if previa.tipo not in TIPOS_CON_CUPO or previa.estado != "lista" or await planes.en_puesta_en_marcha(sesion):
        return None
    cupo = await planes.cupo_suave(sesion, planes.ClaveLimite.LIMITE_CARGAS_MES)
    if not cupo.alcanzado:
        return None
    return {
        "estado": "lista",
        "confirmada": False,
        "aviso": cupo.texto,
        "confirmable_desde": planes.primero_del_mes_siguiente().isoformat(),
        "cupo": {"clave": cupo.clave.value, "limite": cupo.limite, "usado": cupo.usado},
    }


async def pasar_a(sesion: AsyncSession, carga_id: UUID, estado: str, desde: tuple[str, ...], mensaje: str) -> tuple[Any, int]:
    """Cambia el estado y devuelve la carga como estaba y el intento con que queda (sube al entrar a un paso)."""
    previa = await _previa(sesion, carga_id, bloquear=True)
    if previa.estado not in desde:
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje=mensaje)
    valores: dict[str, Any] = {"estado": estado, "progreso": previa.progreso}
    intento = int(previa.intento)
    if estado in _VUELTA_SI_SE_INTERRUMPE:
        intento += 1
        # La falla o la interrupción de un intento anterior ya no vale.
        valores |= {"progreso": 5, "mensaje_error": None, "intento": intento, "interrumpida_en": None}
    await _cambiar(sesion, carga_id, **valores)
    return previa, intento


_HUERFANA = text(
    "SELECT id, estado, intento, nombre_archivo, creado_por FROM abasto.carga_previa "
    "WHERE id = :c AND estado IN ('analizando', 'confirmando') AND actualizado_en < now() - make_interval(mins => :m) "
    "FOR UPDATE SKIP LOCKED"
)
_MARCAR_INTERRUMPIDA = text(
    "UPDATE abasto.carga_previa SET estado = :vuelta, progreso = 100, mensaje_error = :mensaje, interrumpida_en = now(), "
    f"{_SIN_PREGUNTAS_PENDIENTES} WHERE id = :c"
)
_PUEDE_ESCRIBIR = text("SELECT app.puede_escribir()")


def _aviso_de_interrupcion(estado_previo: str, nombre: str) -> str:
    paso = "confirmar" if estado_previo == "confirmando" else "revisar"
    return (
        f"No pudimos terminar de {paso} «{nombre}»: se cortó antes de terminar (por ejemplo, porque el servidor se reinició). "
        "No se guardó nada de ese archivo: entra a Datos y súbelo de nuevo para revisarlo. Si se corta otra vez, divídelo en "
        "archivos más chicos."
    )


async def recuperar_si_interrumpida(sesion: AsyncSession, carga_id: UUID, *, avisar: bool = False) -> bool:
    """Si la carga quedó huérfana en `analizando` o `confirmando`, la deja en `rechazada` o `lista` con aviso y lo audita.

    Huérfana: sin cambios hace más de `MINUTOS_GRACIA_CARGA` y sin nadie que tenga su fila tomada (`SKIP LOCKED`): la tarea viva
    la tiene tomada durante todo el paso, y Postgres suelta el bloqueo cuando se corta su conexión (el proceso murió, o la
    transacción pasó más que su espera sin hablarle a la base). El mensaje no da por hecho cuál de las dos fue. Nada de la
    carga se guardó: la confirmación es una sola transacción. Con `avisar` (la vigilancia, cuando nadie está mirando), avisa a
    quien la subió con `carga.rechazada`. Devuelve si la marcó.
    """
    huerfana = (await sesion.execute(_HUERFANA, {"c": carga_id, "m": MINUTOS_GRACIA_CARGA})).first()
    if huerfana is None:
        return False
    vuelta = _VUELTA_SI_SE_INTERRUMPE[huerfana.estado]
    mensaje = MENSAJE_CONFIRMACION_INTERRUMPIDA if huerfana.estado == "confirmando" else MENSAJE_ANALISIS_INTERRUMPIDO
    await sesion.execute(_MARCAR_INTERRUMPIDA, {"c": carga_id, "vuelta": vuelta, "mensaje": mensaje})
    await registrar_auditoria(
        sesion,
        Accion.CARGA_INTERRUMPIDA,
        "carga_previa",
        carga_id,
        antes={"estado": huerfana.estado},
        despues={"estado": vuelta},
        detalle={"intento": huerfana.intento, "motivo": "proceso_interrumpido"},
    )
    if avisar and huerfana.creado_por is not None:
        from abasto_api.avisos.emision import ContenidoEvento, emitir_evento  # noqa: PLC0415 -- evita un ciclo de importación

        await emitir_evento(
            sesion,
            "carga.rechazada",
            ContenidoEvento(
                proceso_id=f"carga_previa:{carga_id}:{huerfana.intento}",
                texto=_aviso_de_interrupcion(huerfana.estado, huerfana.nombre_archivo),
                entidad="carga_previa",
                entidad_id=carga_id,
                personas=(huerfana.creado_por,),
            ),
        )
    return True


async def estado(sesion: AsyncSession, carga_id: UUID) -> dict[str, Any]:
    """La carga como la ve la web. Si quedó huérfana y la sesión puede escribir, primero la da por interrumpida."""
    if (await sesion.execute(_PUEDE_ESCRIBIR)).scalar():
        await recuperar_si_interrumpida(sesion, carga_id)
    previa = await _previa(sesion, carga_id)
    return {
        "id": previa.id,
        "tipo": previa.tipo,
        "nombre_archivo": previa.nombre_archivo,
        "tamano_bytes": previa.tamano_bytes,
        "estado": previa.estado,
        "progreso": previa.progreso,
        "analisis": previa.analisis,
        "resultado": previa.resultado,
        "mensaje_error": previa.mensaje_error,
        "interrumpida": previa.interrumpida_en is not None,
    }


def es_grande(tamano: int) -> bool:
    return tamano > UMBRAL_SEGUNDO_PLANO_BYTES


Paso = Callable[[AsyncSession, UUID, dict[str, Any], date | None], Awaitable[dict[str, Any]]]
analizar_en_sesion: Final[Paso] = _analizar_en_sesion
confirmar_en_sesion: Final[Paso] = _confirmar_en_sesion


_SIGUE_EN_SU_INTENTO = text("SELECT 1 FROM abasto.carga_previa WHERE id = :c AND estado = :e AND intento = :i FOR UPDATE")
_VOLVER_TRAS_FALLA = text(
    "UPDATE abasto.carga_previa SET estado = :vuelta, progreso = 100, mensaje_error = :mensaje, "
    f"{_SIN_PREGUNTAS_PENDIENTES} WHERE id = :c AND estado = :e AND intento = :i"
)


async def en_segundo_plano(
    motor: AsyncEngine, contexto: ContextoC7, paso: Paso, carga_id: UUID, cuerpo: dict[str, Any], vuelta: str, intento: int
) -> None:
    """Corre `paso` en su propia transacción, con el contexto de quien subió. Si falla, la carga vuelve a `vuelta` con aviso.

    Solo trabaja si la carga sigue en el estado del paso y en `intento`: si se dio por interrumpida mientras esta tarea esperaba,
    o la persona ya reintentó o la descartó, no hace nada (así no se confirma dos veces). Su falla tampoco pisa otro intento.
    """
    filtro = {"c": carga_id, "e": "confirmando" if paso is confirmar_en_sesion else "analizando", "i": intento}
    try:
        async with sesion_de_empresa(motor, contexto) as sesion:
            if (await sesion.execute(_SIGUE_EN_SU_INTENTO, filtro)).first() is None:
                return
            await paso(sesion, carga_id, cuerpo, None)
    except Exception as error:  # noqa: BLE001 -- se informa a la persona en la carga y al monitoreo
        from abasto_api.monitoreo import capturar_excepcion  # noqa: PLC0415

        capturar_excepcion(error, contexto.solicitud_id)
        async with sesion_de_empresa(motor, contexto) as sesion:
            # Una pregunta anterior (reemplazo o fecha del stock) no es la respuesta de este intento.
            await sesion.execute(_VOLVER_TRAS_FALLA, {**filtro, "vuelta": vuelta, "mensaje": MENSAJE_FALLA})


async def descartar(sesion: AsyncSession, carga_id: UUID) -> None:
    previa = await _previa(sesion, carga_id, bloquear=True)
    if previa.estado not in ("subiendo", "lista", "rechazada"):
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Esta carga ya no se puede descartar.")
    await sesion.execute(text("DELETE FROM abasto.carga_parte WHERE carga_previa_id = :c"), {"c": carga_id})
    await _cambiar(sesion, carga_id, estado="descartada")
