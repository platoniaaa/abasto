"""La carga en dos pasos (02 RF-DAT-040 a RF-DAT-046): subir por partes, analizar, revisar y recién entonces confirmar.

1. `crear`: la persona declara tipo, nombre y tamaño (hasta `carga_tamano_max_mb`, 100 MB); el archivo llega en partes de
   hasta `PARTE_MAX_BYTES` (el tope de cuerpo de la API es 1 MB) y la web muestra el avance.
2. `analizar`: lee el archivo con `compras.lector` y prueba guardarlo dentro de un punto de guardado que se deshace, para que
   los errores que dependen de la base (un producto que no existe) se vean antes de confirmar. Nada queda guardado.
3. `confirmar`: lo mismo, pero se queda con lo guardado si no hay errores, recuerda el mapeo de la empresa y borra el archivo.

Los archivos grandes se analizan y confirman en segundo plano (`UMBRAL_SEGUNDO_PLANO_BYTES`); la web consulta el estado y el
avance. TODO(definitiva): el trabajo `cargas.procesar` en el trabajador de Procrastinate (06 RF-ARQ-007) en vez de una tarea
de fondo de la API, y la clave `carga_tamano_max_mb` leída de `configuracion_plataforma`.
"""

import json
from collections.abc import Awaitable, Callable, Iterable, Sequence
from dataclasses import asdict
from datetime import date, timedelta
from typing import Any, Final, Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from abasto_api import planes
from abasto_api.bd.adaptador import ContextoC7, punto_de_guardado, sesion_de_empresa
from abasto_api.compras import lector, servicio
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
"""Lo que Abastín y la pantalla de revisión dicen tal cual según los meses de ventas que tendrá la empresa (confianza T1)."""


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


_MESES_GUARDADOS: Final = text(
    """
    SELECT min(fecha), max(fecha) FROM abasto.venta
     WHERE fecha NOT BETWEEN :desde AND :hasta
     GROUP BY date_trunc('month', fecha)
    """
)
"""Lo ya guardado sin el período que la carga reemplaza (al confirmar, `_cargar_ventas` borra ese período y lo vuelve a
escribir; por sucursal, aquí se aproxima con el período del archivo completo)."""


async def _meses_de_la_carga(sesion: AsyncSession, lectura: Lectura) -> dict[str, Any]:
    fechas = [f["fecha"] for _, f in lectura.filas if isinstance(f.get("fecha"), date)]
    if not fechas:
        return {}
    archivo = tramos_por_mes(fechas)
    filas = (await sesion.execute(_MESES_GUARDADOS, {"desde": min(fechas), "hasta": max(fechas)})).all()
    return meses_de_ventas(archivo, [(f[0], f[1]) for f in filas])


class _Deshacer(Exception):  # noqa: N818 -- es un control de flujo, no un error
    """Se lanza dentro del punto de guardado para deshacer la prueba de guardado del análisis."""


def _no_encontrada() -> ErrorAbasto:
    return ErrorAbasto(CodigoError.NO_ENCONTRADO, mensaje="No encontramos esa carga. Súbela de nuevo.")


async def crear(sesion: AsyncSession, tipo: str, nombre: str, tamano: int) -> dict[str, Any]:
    if tipo not in _TIPOS:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Ese tipo de archivo no existe.")
    if lector.extension(nombre) not in lector.EXTENSIONES:
        raise ErrorAbasto(CodigoError.FORMATO_NO_SOPORTADO, mensaje="Sube un Excel (.xlsx o .xls) o un CSV (.csv o .txt).")
    if tamano > TAMANO_MAX_BYTES:
        raise ErrorAbasto(CodigoError.ARCHIVO_DEMASIADO_GRANDE, detalle={"maximo_mb": TAMANO_MAX_MB})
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
        "mensaje_error FROM abasto.carga_previa WHERE id = :c"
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
    if not contenido or len(contenido) > PARTE_MAX_BYTES:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Cada parte debe traer entre 1 byte y 1 MB.")
    await sesion.execute(
        text(
            "INSERT INTO abasto.carga_parte (carga_previa_id, numero, contenido) VALUES (:c, :n, :b) "
            "ON CONFLICT (carga_previa_id, numero) DO UPDATE SET contenido = EXCLUDED.contenido"
        ),
        {"c": carga_id, "n": numero, "b": contenido},
    )
    recibidas = (
        await sesion.execute(text("SELECT count(*) FROM abasto.carga_parte WHERE carga_previa_id = :c"), {"c": carga_id})
    ).scalar_one()
    return {"recibidas": recibidas, "partes": previa.partes_esperadas}


async def _contenido(sesion: AsyncSession, previa: Any) -> bytes:
    partes = (
        await sesion.execute(
            text("SELECT numero, contenido FROM abasto.carga_parte WHERE carga_previa_id = :c ORDER BY numero"),
            {"c": previa.id},
        )
    ).all()
    if [p.numero for p in partes] != list(range(previa.partes_esperadas)):
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Faltan partes del archivo. Súbelo de nuevo.")
    contenido = b"".join(bytes(p.contenido) for p in partes)
    if len(contenido) != previa.tamano_bytes:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="El archivo llegó incompleto. Súbelo de nuevo.")
    return contenido


async def recordado(sesion: AsyncSession, tipo: str) -> dict[str, str]:
    """Encabezado normalizado → campo ("" = no usar), confirmado antes por esta empresa (la RLS deja ver solo la suya)."""
    filas = await sesion.execute(text("SELECT encabezado, campo FROM abasto.mapeo_columna WHERE tipo = :t"), {"t": tipo})
    return {f.encabezado: f.campo or "" for f in filas}


async def _codigos_existentes(sesion: AsyncSession, tipo: str) -> list[str]:
    tabla = "proveedor" if tipo == "proveedores" else "producto"
    filas = await sesion.execute(text(f"SELECT codigo FROM abasto.{tabla} WHERE eliminado_en IS NULL"))  # noqa: S608
    return [f.codigo for f in filas]


def _opciones(cuerpo: dict[str, Any]) -> dict[str, Any]:
    elegido = {int(k): (v or None) for k, v in (cuerpo.get("mapeo") or {}).items()}
    fusiones = [lector.Fusion(tuple(f["variantes"]), f["destino"]) for f in cuerpo.get("fusiones") or []]
    return {
        "hoja": cuerpo.get("hoja"),
        "fila_encabezado": cuerpo.get("fila_encabezado"),
        "elegido": elegido,
        "fusiones": fusiones,
    }


def _validar_opciones(tipo: TipoPlanilla, opciones: dict[str, Any]) -> None:
    validos = {c.nombre for c in CAMPOS[tipo]}
    malos = [c for c in opciones["elegido"].values() if c is not None and c not in validos]
    if malos:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=f"El campo {malos[0]} no existe en este tipo de archivo.")
    repetidos = [c for c in validos if list(opciones["elegido"].values()).count(c) > 1]
    if repetidos:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=f"Elegiste {repetidos[0]} para dos columnas; deja solo una.")


async def _probar_guardado(sesion: AsyncSession, tipo: TipoPlanilla, lectura: Lectura, *, quedarse: bool) -> int:
    """Corre el guardado de `servicio`. Sin `quedarse`, o con errores, lo deshace: la base queda como estaba."""
    guardadas = 0
    try:
        async with punto_de_guardado(sesion):
            resultado = await servicio.cargar(sesion, tipo, lectura)
            guardadas = resultado.filas_guardadas
            if resultado.errores or not quedarse:
                raise _Deshacer
    except _Deshacer:
        if quedarse:
            guardadas = 0
    return guardadas


def _ejecutar(
    tipo: TipoPlanilla,
    contenido: bytes,
    nombre: str,
    opciones: dict[str, Any],
    mapeo_guardado: dict[str, str],
    existentes: list[str],
    progreso: Callable[[int], None] | None,
    hoy: date | None,
) -> lector.Analisis:
    return lector.analizar(
        tipo,
        contenido,
        nombre,
        hoja=opciones["hoja"],
        fila_encabezado=opciones["fila_encabezado"],
        elegido=opciones["elegido"],
        recordado=mapeo_guardado,
        fusiones=opciones["fusiones"],
        existentes=existentes,
        hoy=hoy,
        progreso=progreso,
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
    contenido = await _contenido(sesion, previa)
    try:
        analisis = _ejecutar(
            tipo, contenido, previa.nombre_archivo, opciones, await recordado(sesion, tipo),
            await _codigos_existentes(sesion, tipo), None, hoy,
        )  # fmt: skip
    except lector.ArchivoInvalido as error:
        await _cambiar(sesion, carga_id, estado="rechazada", mensaje_error=str(error), progreso=100, analisis=None)
        return {"estado": "rechazada", "mensaje_error": str(error), "codigo": error.codigo}
    if not analisis.faltantes and analisis.lectura.filas and not analisis.lectura.errores:
        await _probar_guardado(sesion, tipo, analisis.lectura, quedarse=False)
    datos = analisis.a_json()
    if tipo == "ventas":
        datos.update(await _meses_de_la_carga(sesion, analisis.lectura))
    datos["opciones"] = {**cuerpo}
    datos["lista_para_confirmar"] = not analisis.faltantes and not analisis.lectura.errores and bool(analisis.lectura.filas)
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


async def _confirmar_en_sesion(sesion: AsyncSession, carga_id: UUID, cuerpo: dict[str, Any], hoy: date | None) -> dict[str, Any]:
    previa = await _previa(sesion, carga_id, bloquear=True)
    tipo: TipoPlanilla = previa.tipo
    opciones = _opciones(cuerpo)
    contenido = await _contenido(sesion, previa)
    try:
        analisis = _ejecutar(
            tipo, contenido, previa.nombre_archivo, opciones, await recordado(sesion, tipo),
            await _codigos_existentes(sesion, tipo), None, hoy,
        )  # fmt: skip
    except lector.ArchivoInvalido as error:
        await _cambiar(sesion, carga_id, estado="rechazada", mensaje_error=str(error), progreso=100)
        return {"estado": "rechazada", "mensaje_error": str(error)}
    lectura = analisis.lectura
    if analisis.faltantes:
        guardadas = 0
    else:
        guardadas = await _probar_guardado(sesion, tipo, lectura, quedarse=True)
    lectura.errores.sort(key=lambda e: e.fila)
    aceptada = not lectura.errores and guardadas > 0
    resultado = {
        "aceptada": aceptada,
        "filas_leidas": len(lectura.filas),
        "filas_guardadas": guardadas,
        "total_errores": len(lectura.errores),
        "errores": [asdict(e) for e in lectura.errores[: servicio.MAX_ERRORES]],
        "columnas_ignoradas": lectura.columnas_ignoradas,
        "resumen": analisis.resumen(),
    }
    if aceptada:
        await _recordar_mapeo(sesion, tipo, analisis.columnas)
        await sesion.execute(text("DELETE FROM abasto.carga_parte WHERE carga_previa_id = :c"), {"c": carga_id})
        await _cambiar(sesion, carga_id, estado="confirmada", progreso=100, resultado=resultado)
    else:
        datos = analisis.a_json()
        datos["opciones"] = {**cuerpo}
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


async def pasar_a(sesion: AsyncSession, carga_id: UUID, estado: str, desde: tuple[str, ...], mensaje: str) -> Any:
    previa = await _previa(sesion, carga_id, bloquear=True)
    if previa.estado not in desde:
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje=mensaje)
    await _cambiar(sesion, carga_id, estado=estado, progreso=5 if estado in ("analizando", "confirmando") else previa.progreso)
    return previa


async def estado(sesion: AsyncSession, carga_id: UUID) -> dict[str, Any]:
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
    }


def es_grande(tamano: int) -> bool:
    return tamano > UMBRAL_SEGUNDO_PLANO_BYTES


Paso = Callable[[AsyncSession, UUID, dict[str, Any], date | None], Awaitable[dict[str, Any]]]
analizar_en_sesion: Final[Paso] = _analizar_en_sesion
confirmar_en_sesion: Final[Paso] = _confirmar_en_sesion


async def en_segundo_plano(
    motor: AsyncEngine, contexto: ContextoC7, paso: Paso, carga_id: UUID, cuerpo: dict[str, Any], vuelta: str
) -> None:
    """Corre `paso` en su propia transacción, con el contexto de quien subió. Si falla, la carga vuelve a `vuelta` con aviso."""
    try:
        async with sesion_de_empresa(motor, contexto) as sesion:
            await paso(sesion, carga_id, cuerpo, None)
    except Exception as error:  # noqa: BLE001 -- se informa a la persona en la carga y al monitoreo
        from abasto_api.monitoreo import capturar_excepcion  # noqa: PLC0415

        capturar_excepcion(error, contexto.solicitud_id)
        async with sesion_de_empresa(motor, contexto) as sesion:
            await _cambiar(
                sesion,
                carga_id,
                estado=vuelta,
                progreso=100,
                mensaje_error="No pudimos terminar de revisar el archivo. Inténtalo de nuevo.",
            )


async def descartar(sesion: AsyncSession, carga_id: UUID) -> None:
    previa = await _previa(sesion, carga_id, bloquear=True)
    if previa.estado not in ("subiendo", "lista", "rechazada"):
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Esta carga ya no se puede descartar.")
    await sesion.execute(text("DELETE FROM abasto.carga_parte WHERE carga_previa_id = :c"), {"c": carga_id})
    await _cambiar(sesion, carga_id, estado="descartada")
