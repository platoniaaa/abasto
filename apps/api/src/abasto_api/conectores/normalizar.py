"""Lo que trae un conector entra por el mismo camino que la carga de Excel: `compras.lector` lee y valida cada fila con los
campos canónicos de `compras.planillas`, y `compras.servicio.cargar` resuelve códigos y guarda. Aquí no se valida ni se guarda
nada por otra vía.

Dos entradas:

- `cargar_registros`: filas ya estructuradas (Bsale, Defontana, JSON del receptor). Las columnas son los campos canónicos,
  elegidos a mano (`origen = persona`), y los valores van con su tipo (Decimal, date): no hay texto que reinterpretar.
- `cargar_archivo`: un CSV o Excel (carpeta, URL o receptor). Se lee con `lector.analizar` y el mapeo de columnas que la
  empresa ya confirmó (`mapeo_columna`, RF-DAT-046). Si faltan columnas, el archivo queda esperando mapeo (RF-DAT-200.CA6).

Diferencia con la carga manual, a propósito: una carga manual con una fila mala no se guarda (la persona la corrige y la vuelve
a subir); una sincronización automática guarda las filas buenas, omite las malas y las deja en la bitácora con su motivo, para
no frenar la reposición por un producto nuevo sin costo (RF-DAT-202.CA3: se siguen usando los últimos datos aceptados).
Lo que el sistema del cliente no entrega (el plazo de un proveedor, el mínimo de compra, la unidad o el costo) se completa con
lo que Abasto ya tenía: una sincronización nunca borra lo que la persona configuró.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any, Final

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.bd.adaptador import punto_de_guardado
from abasto_api.compras import aislado, cargas_previas, lector, servicio
from abasto_api.compras.planillas import CAMPOS, ErrorFila, Lectura, TipoPlanilla
from abasto_api.conectores.base import Producto, Proveedor, Stock, Venta

MAX_MENSAJES: Final = 20
MAX_VUELTAS: Final = 3
"""Veces que se quitan las filas que `servicio.cargar` rechazó y se vuelve a intentar (cada vuelta deshace la anterior)."""


@dataclass
class ResumenTipo:
    """Lo que dejó un tipo de dato en una sincronización; va a `conector_ejecucion.detalle`."""

    tipo: str
    leidas: int = 0
    guardadas: int = 0
    omitidas: int = 0
    errores: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    esperando_mapeo: bool = False
    primera_omitida: date | None = None
    """La fecha más antigua de una fila omitida (ventas): hasta ahí avanza el cursor `ventas_hasta`."""
    omitidas_sin_fecha: bool = False
    sin_producto: bool = False
    """Llegó una venta que no se sabe de qué producto es: no se puede reemplazar el período completo."""
    sin_fecha: bool = False
    """El archivo de stock tiene filas sin Fecha: quedan como la foto del día en que se toma."""
    repetido: bool = False
    """El archivo de stock sin Fecha ya se había tomado: no se guardó."""

    def a_json(self) -> dict[str, Any]:
        datos = asdict(self)
        datos["errores"] = self.errores[:MAX_MENSAJES]
        for interno in ("primera_omitida", "omitidas_sin_fecha", "sin_producto", "sin_fecha", "repetido"):
            del datos[interno]
        return datos

    def anotar_omitida(self, fecha: Any) -> None:
        if not isinstance(fecha, date):
            self.omitidas_sin_fecha = True
        elif self.primera_omitida is None or fecha < self.primera_omitida:
            self.primera_omitida = fecha

    @property
    def con_problemas(self) -> bool:
        return bool(self.omitidas or self.errores or self.esperando_mapeo)


class _Deshacer(Exception):  # noqa: N818 -- control de flujo
    pass


def _codigo(texto: str) -> str:
    """Igual que `compras.servicio`: los códigos se comparan sin espacios y en mayúsculas."""
    return texto.strip().upper()


# --- Del sistema del cliente a filas canónicas ----------------------------------------------------------------------------


async def _existentes(sesion: AsyncSession, sql: str) -> dict[str, Any]:
    return {_codigo(f.codigo): f for f in await sesion.execute(text(sql))}


async def filas_de_proveedores(
    sesion: AsyncSession, proveedores: Sequence[Proveedor], resumen: ResumenTipo
) -> list[dict[str, Any]]:
    previos = await _existentes(
        sesion,
        "SELECT codigo, plazo_declarado_dias_corridos AS plazo, moq_defecto AS minimo, multiplo_defecto AS multiplo "
        "FROM abasto.proveedor WHERE eliminado_en IS NULL",
    )
    filas, sin_plazo = [], []
    for p in proveedores:
        previo = previos.get(_codigo(p.codigo))
        plazo = p.plazo_dias_corridos if p.plazo_dias_corridos is not None else (previo.plazo if previo else None)
        if plazo is None:
            sin_plazo.append(p.codigo)
            continue
        fila: dict[str, Any] = {"codigo": p.codigo, "nombre": p.nombre, "plazo": plazo, "correo": p.correo}
        if previo is not None:
            fila |= {"minimo": previo.minimo, "multiplo": previo.multiplo}
        filas.append(fila)
    if sin_plazo:
        resumen.omitidas += len(sin_plazo)
        resumen.avisos.append(
            f"{len(sin_plazo)} proveedor(es) nuevos sin plazo de entrega ({', '.join(sin_plazo[:5])}): agrégalos con su plazo "
            "en Proveedores o en la planilla; el sistema del cliente no lo informa."
        )
    return filas


async def filas_de_productos(sesion: AsyncSession, productos: Sequence[Producto], resumen: ResumenTipo) -> list[dict[str, Any]]:
    previos = await _existentes(
        sesion,
        "SELECT codigo, costo_unitario_clp AS costo, unidad_base AS unidad FROM abasto.producto WHERE eliminado_en IS NULL",
    )
    filas, sin_costo = [], []
    for p in productos:
        previo = previos.get(_codigo(p.codigo))
        costo = p.costo if p.costo is not None else (previo.costo if previo else None)
        if costo is None:
            sin_costo.append(p.codigo)
            continue
        unidad = p.unidad or (previo.unidad if previo else None)
        filas.append({"codigo_producto": p.codigo, "descripcion": p.descripcion, "costo": costo, "unidad": unidad})
    if sin_costo:
        resumen.omitidas += len(sin_costo)
        resumen.avisos.append(
            f"{len(sin_costo)} producto(s) nuevos sin costo en el sistema del cliente ({', '.join(sin_costo[:5])}): "
            "súbelos con su costo en la planilla de productos."
        )
    return filas


def _sucursal(externa: str, mapeo: Mapping[str, Any], sin_mapear: dict[str, int]) -> str | None:
    codigo = mapeo.get(str(externa))
    if not codigo:
        sin_mapear[str(externa)] = sin_mapear.get(str(externa), 0) + 1
        return None
    return str(codigo)


def _avisar_sin_mapear(resumen: ResumenTipo, sin_mapear: dict[str, int]) -> None:
    if sin_mapear:
        resumen.omitidas += sum(sin_mapear.values())
        lista = ", ".join(f"{k} ({v} filas)" for k, v in sorted(sin_mapear.items())[:5])
        resumen.avisos.append(f"Sucursales del sistema del cliente sin mapear en Abasto: {lista}. Mapéalas en el conector.")


def filas_de_stock(stock: Sequence[Stock], mapeo: Mapping[str, Any], resumen: ResumenTipo) -> list[dict[str, Any]]:
    sin_mapear: dict[str, int] = {}
    filas = []
    for s in stock:
        sucursal = _sucursal(s.sucursal_externa, mapeo, sin_mapear)
        if sucursal is not None:
            filas.append({"codigo_producto": s.codigo_producto, "sucursal": sucursal, "stock": s.stock, "fecha": s.fecha})
    _avisar_sin_mapear(resumen, sin_mapear)
    return filas


def filas_de_ventas(ventas: Sequence[Venta], mapeo: Mapping[str, Any], resumen: ResumenTipo) -> list[dict[str, Any]]:
    sin_mapear: dict[str, int] = {}
    filas = []
    for v in ventas:
        if not v.codigo_producto:
            resumen.sin_producto = True
        sucursal = _sucursal(v.sucursal_externa, mapeo, sin_mapear)
        if sucursal is None:
            resumen.anotar_omitida(v.fecha)
        else:
            filas.append(
                {
                    "codigo_producto": v.codigo_producto,
                    "sucursal": sucursal,
                    "fecha": v.fecha,
                    "cantidad": v.cantidad,
                    "numero_documento": v.numero_documento,
                }
            )
    _avisar_sin_mapear(resumen, sin_mapear)
    return filas


# --- Al camino de la carga de Excel -----------------------------------------------------------------------------------------


def lectura_de_registros(tipo: TipoPlanilla, registros: Iterable[Mapping[str, Any]], hoy: date | None = None) -> Lectura:
    """Las filas con los campos canónicos, leídas y validadas por `lector.leer_filas` (las mismas reglas que un Excel)."""
    registros = list(registros)
    validos = {c.nombre for c in CAMPOS[tipo]}
    presentes = {k for r in registros for k, v in r.items() if v is not None}
    encabezados = tuple(c.nombre for c in CAMPOS[tipo] if c.nombre in presentes and c.nombre in validos)
    if not registros:
        return Lectura()
    columnas = lector.proponer_columnas(encabezados, tipo, {}, dict(enumerate(encabezados)))
    filas = [encabezados, *(tuple(r.get(c) for c in encabezados) for r in registros)]
    return lector.leer_filas(tipo, filas, 0, columnas, lector.Limpieza(), hoy, con_totales=False)


def _copia(lectura: Lectura, sin: set[int]) -> Lectura:
    return Lectura([(n, dict(f)) for n, f in lectura.filas if n not in sin], [], list(lectura.columnas_ignoradas))


def _mensajes(errores: Iterable[ErrorFila]) -> list[str]:
    return [f"Fila {e.fila}: {e.mensaje}" if e.fila else e.mensaje for e in errores]


async def _politica_de_ventas(
    sesion: AsyncSession, lectura: Lectura, malas: set[int], periodo: tuple[date, date] | None, resumen: ResumenTipo
) -> tuple[servicio.PoliticaReemplazo, set[int]]:
    """Cómo reemplaza una carga automática (especificación del 26-11-2026, 7.1) y las filas buenas que quedan fuera.

    Un conector que pidió el período completo (`periodo`) lo reemplaza entero; un archivo o un envío, solo lo que trae. En
    los dos casos, un par (sucursal, producto) con una fila omitida no se toca. Si no se sabe de qué producto era una venta,
    el período completo no se reemplaza: solo lo que llega.
    """
    pares = await servicio.pares_de_ventas(sesion, [f for _, f in lectura.filas])
    filas = [(n, f, propios) for (n, f), propios in zip(lectura.filas, pares, strict=True)]
    protegidos = frozenset(par for n, _, propios in filas if n in malas for par in propios)
    fuera = {n for n, _, propios in filas if n not in malas and not protegidos.isdisjoint(propios)}
    completo = periodo is not None and not resumen.sin_producto and all(f.get("codigo_producto") is not None for _, f, _ in filas)
    if completo:
        return servicio.PoliticaReemplazo("periodo", protegidos, periodo), fuera
    return servicio.PoliticaReemplazo("pares", protegidos), fuera


async def guardar(
    sesion: AsyncSession,
    tipo: TipoPlanilla,
    lectura: Lectura,
    resumen: ResumenTipo,
    periodo: tuple[date, date] | None = None,
) -> None:
    """Guarda las filas buenas con `compras.servicio.cargar` y omite las malas, con su motivo en `resumen`.

    `periodo` es el rango de ventas que un conector pidió completo.

    Límite que queda: al reemplazar solo lo que llega, si en el sistema del cliente se anularon todas las ventas de un
    producto en un período, no llega ninguna fila y se conserva lo anterior. Se corrige subiendo el período a mano con
    «Reemplazar todo el período».
    """
    malas = {e.fila for e in lectura.errores if e.fila}
    resumen.errores.extend(_mensajes(lectura.errores))
    if lectura.errores and not malas:  # un error del archivo entero, no de una fila
        return
    resumen.leidas += len({n for n, _ in lectura.filas})
    fuera: set[int] = set()
    """Filas buenas que no se guardan porque su par tiene otra fila omitida."""
    for _ in range(MAX_VUELTAS):
        politica = None
        if tipo == "ventas":
            politica, fuera = await _politica_de_ventas(sesion, lectura, malas, periodo, resumen)
        intento = _copia(lectura, malas | fuera)
        if not intento.filas:
            break
        try:
            async with punto_de_guardado(sesion):
                resultado = await servicio.cargar(sesion, tipo, intento, politica)
                if resultado.errores:
                    raise _Deshacer
        except _Deshacer:
            nuevas = {e.fila for e in resultado.errores if e.fila}
            resumen.errores.extend(_mensajes(resultado.errores))
            if not nuevas - malas:
                break
            malas |= nuevas
            continue
        resumen.guardadas += resultado.filas_guardadas
        break
    omitidas = malas | fuera
    resumen.omitidas += len(omitidas)
    fechas = {n: f.get("fecha") for n, f in reversed(lectura.filas)}  # de un mes repartido, su primer día
    for n in omitidas:
        resumen.anotar_omitida(fechas.get(n))


async def cargar_registros(
    sesion: AsyncSession,
    tipo: TipoPlanilla,
    registros: Sequence[Mapping[str, Any]],
    resumen: ResumenTipo,
    hoy: date | None = None,
    periodo: tuple[date, date] | None = None,
) -> ResumenTipo:
    if registros:
        await guardar(sesion, tipo, lectura_de_registros(tipo, registros, hoy), resumen, periodo)
    return resumen


async def cargar_archivo(
    sesion: AsyncSession,
    tipo: TipoPlanilla,
    contenido: bytes,
    nombre: str,
    resumen: ResumenTipo,
    hoy: date | None = None,
    *,
    ya_tomado: bool = False,
) -> ResumenTipo:
    """Un CSV o Excel con el mapeo recordado de la empresa. Sin columnas reconocidas, queda esperando mapeo.

    `ya_tomado`: el mismo contenido se tomó otro día. Si además es stock sin Fecha, no se vuelve a guardar (`repetido`).
    """
    try:
        recordado = await cargas_previas.recordado(sesion, tipo)
        # En un proceso hijo con topes y con el turno de lecturas del proceso, como la carga en dos pasos (`aislado`): en el
        # bucle una planilla lenta congelaba toda la API, y en un hilo una pesada se comía su memoria. La transacción espera
        # más mientras lee, como en `cargas_previas`.
        espera = cargas_previas.ESPERA_DURANTE_LA_LECTURA
        await sesion.execute(text(f"SET LOCAL idle_in_transaction_session_timeout = '{espera}'"))
        analisis = await aislado.analizar_bytes(tipo, contenido, nombre, recordado=recordado, hoy=hoy)
    except lector.ArchivoInvalido as error:
        resumen.errores.append(f"{nombre}: {error}")
        return resumen
    if analisis.faltantes or not analisis.columnas:
        resumen.esperando_mapeo = True
        faltan = ", ".join(analisis.faltantes) or "los encabezados"
        resumen.avisos.append(
            f"{nombre}: no reconocimos {faltan}. Sube este archivo una vez a mano en Datos para enseñarle a Abasto sus columnas."
        )
        return resumen
    resumen.sin_fecha = tipo == "stock" and bool(servicio.filas_sin_fecha(analisis.lectura))
    if ya_tomado and resumen.sin_fecha:
        resumen.repetido = True
        return resumen
    await guardar(sesion, tipo, analisis.lectura, resumen)
    return resumen
