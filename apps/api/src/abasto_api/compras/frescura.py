"""La fecha de los datos de Stock, Ventas y Compras y sus avisos (especificación del 26-11-2026, sección 2).

Todo lo calcula el servidor, por sucursal visible y activa. Solo `SELECT`: quien llama abre la transacción con `abrir_lectura`,
así las fechas, los conteos y las sincronizaciones salen de la misma foto de la base. La frescura no se recorta por el
historial del plan: es el estado de hoy.

`app.sucursal_permitida` va explícito porque la RLS no filtra por sucursal la tabla `sucursal`. Las tablas de conectores son de
toda la empresa: de ellas solo salen el nombre, el tipo de dato, el estado y las horas, nunca el detalle de filas.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Final, Literal
from uuid import UUID

from sqlalchemy import RowMapping, text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.compras.motor_entrada import calendarios
from abasto_api.conectores.base import TIPOS_DATO
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloSalida
from abasto_api.esquemas.tipos import ZONA_SANTIAGO, Instante
from abasto_motor.calendario import Calendario

CLAVE_DIAS_DE_AVISO: Final = "aviso_datos_antiguos_dias_habiles"
DIAS_DE_AVISO_POR_DEFECTO: Final = 1
"""El valor de 00 §8.3 (02 RF-DAT-091.CA2). La clave no está sembrada en `configuracion_plataforma`: si no está, vale esto."""
CONECTORES_EN_VERIFICACION: Final = ("bsale", "defontana")
"""Integraciones sin probar contra una cuenta real: sus avisos lo dicen (P13)."""
ROTULO_EN_VERIFICACION: Final = "Integración en verificación"

Estado = Literal["al_dia", "atrasado", "sin_datos"]
Resultado = Literal["exitosa", "parcial", "fallida", "esperando_mapeo"]


class AvisoDato(ModeloSalida):
    codigo: str
    sucursal_id: UUID | None
    texto: str


class FrescuraSucursal(ModeloSalida):
    sucursal_id: UUID
    sucursal: str
    stock_fecha: date | None
    stock_atraso_habiles: int | None
    stock_estado: Estado
    ventas_hasta: date | None
    ventas_atraso_habiles: int | None
    ventas_estado: Estado
    stock_en_fecha: int
    stock_con_foto: int
    ventas_ultimo_dia_parcial: bool


class Sincronizacion(ModeloSalida):
    conector: str
    tipo: Literal["stock", "ventas"]
    activo: bool
    resultado: Resultado | None
    terminada_en: Instante | None
    ultima_completa_en: Instante | None


class Frescura(ModeloSalida):
    calculada_en: Instante
    sucursales: list[FrescuraSucursal]
    sincronizaciones: list[Sincronizacion]
    avisos: list[AvisoDato]


_SUCURSALES: Final = text(
    "SELECT s.id, s.nombre FROM abasto.sucursal s "
    "WHERE s.activa AND s.eliminado_en IS NULL AND app.sucursal_permitida(s.id) ORDER BY s.nombre, s.id"
)

# La última fecha se busca por producto con `LATERAL ... LIMIT 1` sobre el índice (empresa, sucursal, producto, fecha) y de
# esas se toma la mayor: no se recorre toda la tabla.
_STOCK: Final = text(
    """
    WITH ultimas AS (
        SELECT s.id AS sucursal_id, p.eliminado_en IS NULL AS vigente, u.fecha
          FROM unnest(CAST(:sucursales AS uuid[])) AS s(id)
         CROSS JOIN abasto.producto p
         CROSS JOIN LATERAL (SELECT f.fecha_datos AS fecha FROM abasto.foto_stock f
                              WHERE f.sucursal_id = s.id AND f.producto_id = p.id
                              ORDER BY f.fecha_datos DESC LIMIT 1) u
    ), maximas AS (
        SELECT sucursal_id, max(fecha) AS fecha FROM ultimas GROUP BY sucursal_id
    )
    SELECT m.sucursal_id, m.fecha,
           count(*) FILTER (WHERE u.vigente) AS con_foto,
           count(*) FILTER (WHERE u.vigente AND u.fecha = m.fecha) AS en_fecha
      FROM maximas m JOIN ultimas u ON u.sucursal_id = m.sucursal_id
     GROUP BY m.sucursal_id, m.fecha
    """
)

# `parcial`: de las filas diarias del último día, la carga más reciente es de ese mismo día (en Santiago) o anterior; es
# decir, hay filas diarias y ninguna se cargó después. Se pregunta producto por producto y se para en el primero que responde:
# lo normal, que se haya cargado después, se sabe con el primero y no leyendo todas las ventas de ese día.
_FILA_DIARIA_DEL_ULTIMO_DIA: Final = """EXISTS (
        SELECT 1 FROM ultimas u
         WHERE u.sucursal_id = m.sucursal_id AND u.fecha = m.fecha
           AND (SELECT true FROM abasto.venta v
                 WHERE v.sucursal_id = u.sucursal_id AND v.producto_id = u.producto_id AND v.fecha = u.fecha
                   AND v.granularidad = 'dia' {condicion}
                 LIMIT 1) IS NOT NULL)"""
_CARGADA_DESPUES: Final = _FILA_DIARIA_DEL_ULTIMO_DIA.format(
    condicion="AND (v.creado_en AT TIME ZONE 'America/Santiago')::date > m.fecha"
)
_VENTAS: Final = text(
    f"""
    WITH ultimas AS (
        SELECT s.id AS sucursal_id, p.id AS producto_id, u.fecha
          FROM unnest(CAST(:sucursales AS uuid[])) AS s(id)
         CROSS JOIN abasto.producto p
         CROSS JOIN LATERAL (SELECT v.fecha FROM abasto.venta v
                              WHERE v.sucursal_id = s.id AND v.producto_id = p.id
                              ORDER BY v.fecha DESC LIMIT 1) u
    ), maximas AS (
        SELECT sucursal_id, max(fecha) AS fecha FROM ultimas GROUP BY sucursal_id
    )
    SELECT m.sucursal_id, m.fecha,
           CASE WHEN {_CARGADA_DESPUES} THEN false
                ELSE {_FILA_DIARIA_DEL_ULTIMO_DIA.format(condicion="")} END AS parcial
      FROM maximas m
    """  # noqa: S608 -- solo une fragmentos fijos; los datos van como parámetros
)

# Por conector y tipo: la última ejecución terminada que trajo ese tipo, la última que lo trajo completo y la última fallida
# (sin detalle: vale para todos sus tipos). Ni las pruebas de conexión ni las que están en curso cuentan, y una ejecución sin
# ese tipo se ignora: así una carpeta sin archivos nuevos o un envío de stock no tapan unas ventas incompletas.
_SINCRONIZACIONES: Final = text(
    """
    WITH por_tipo AS NOT MATERIALIZED (
        SELECT e.conector_id, t.tipo, e.iniciada_en, e.terminada_en, r.parcial, r.mapeo
          FROM abasto.conector_ejecucion e
         CROSS JOIN (VALUES ('stock'), ('ventas')) AS t(tipo)
         CROSS JOIN LATERAL (
               SELECT count(*) AS entradas,
                      bool_or(coalesce(CAST(x->>'omitidas' AS integer), 0) > 0
                              OR coalesce(x->'errores', '[]') <> '[]') AS parcial,
                      bool_or(coalesce(CAST(x->>'esperando_mapeo' AS boolean), false)) AS mapeo
                 FROM jsonb_array_elements(coalesce(e.detalle->'tipos', '[]')) AS x
                WHERE x->>'tipo' = t.tipo) r
         WHERE e.disparo <> 'prueba' AND e.resultado <> 'en_curso' AND r.entradas > 0
    )
    SELECT c.id, c.nombre, c.tipo AS clase, c.activo, c.configuracion, t.tipo,
           u.iniciada_en, u.terminada_en, u.parcial, u.mapeo, k.terminada_en AS completa_en,
           f.iniciada_en AS fallida_iniciada_en, f.terminada_en AS fallida_en
      FROM abasto.conector c
     CROSS JOIN (VALUES ('stock'), ('ventas')) AS t(tipo)
      LEFT JOIN LATERAL (SELECT p.iniciada_en, p.terminada_en, p.parcial, p.mapeo FROM por_tipo p
                          WHERE p.conector_id = c.id AND p.tipo = t.tipo
                          ORDER BY p.iniciada_en DESC LIMIT 1) u ON true
      LEFT JOIN LATERAL (SELECT p.terminada_en FROM por_tipo p
                          WHERE p.conector_id = c.id AND p.tipo = t.tipo AND NOT p.parcial AND NOT p.mapeo
                          ORDER BY p.iniciada_en DESC LIMIT 1) k ON true
      LEFT JOIN LATERAL (SELECT e.iniciada_en, e.terminada_en FROM abasto.conector_ejecucion e
                          WHERE e.conector_id = c.id AND e.disparo <> 'prueba' AND e.resultado = 'fallida'
                          ORDER BY e.iniciada_en DESC LIMIT 1) f ON true
     ORDER BY c.creado_en, c.id, t.tipo
    """
)


def _fecha(valor: date) -> str:
    return valor.strftime("%d-%m-%Y")


def _momento(valor: datetime) -> str:
    return valor.astimezone(ZONA_SANTIAGO).strftime("%d-%m-%Y %H:%M")


def _atraso(fecha: date | None, hoy: date, calendario: Calendario, limite: int) -> tuple[int | None, Estado]:
    """Los días hábiles que faltan (`fecha` < d ≤ ayer) y el estado del dato."""
    if fecha is None:
        return None, "sin_datos"
    atraso = calendario.dh(fecha, hoy - timedelta(days=1))
    return atraso, "atrasado" if atraso >= limite else "al_dia"


async def sucursales_visibles(sesion: AsyncSession, pedidas: Sequence[UUID] | None) -> list[tuple[UUID, str]]:
    """Las sucursales activas que la persona ve, o las pedidas entre ellas; una que no es suya es 404 `NO_ENCONTRADO`."""
    visibles = [(s.id, str(s.nombre)) for s in await sesion.execute(_SUCURSALES)]
    if pedidas is None:
        return visibles
    if set(pedidas) - {i for i, _ in visibles}:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO, mensaje="No encontramos esa sucursal.")
    return [(i, nombre) for i, nombre in visibles if i in pedidas]


async def _dias_de_aviso(sesion: AsyncSession) -> int:
    """Desde cuántos días hábiles de atraso un dato está atrasado."""
    vigente = (await sesion.execute(text("SELECT (app.configuracion_vigente(:c))::int"), {"c": CLAVE_DIAS_DE_AVISO})).scalar()
    return DIAS_DE_AVISO_POR_DEFECTO if vigente is None else int(vigente)


def _corte(hoy: date, calendario: Calendario, limite: int) -> date:
    """La última fecha que ya está atrasada: desde ella hasta ayer faltan `limite` días hábiles."""
    if limite <= 0:
        return date.max
    dia, faltan = hoy - timedelta(days=1), limite
    while faltan:
        faltan -= calendario.es_habil(dia)
        dia -= timedelta(days=1)
    return dia


async def cortes_de_atraso(sesion: AsyncSession, hoy: date, sucursales: Sequence[UUID]) -> dict[UUID, date]:
    """Por sucursal, la última fecha atrasada: un dato de esa fecha o anterior tiene estado `atrasado`. Es la regla del
    encabezado dicha como una fecha, para compararla en la base."""
    calendario = await calendarios(sesion)
    limite = await _dias_de_aviso(sesion)
    return {s: _corte(hoy, calendario[str(s)], limite) for s in sucursales}


async def _por_sucursal(sesion: AsyncSession, hoy: date, visibles: Sequence[tuple[UUID, str]]) -> list[FrescuraSucursal]:
    calendario = await calendarios(sesion)
    limite = await _dias_de_aviso(sesion)
    ids = {"sucursales": [i for i, _ in visibles]}
    stock = {f.sucursal_id: f for f in await sesion.execute(_STOCK, ids)}
    ventas = {f.sucursal_id: f for f in await sesion.execute(_VENTAS, ids)}
    salida = []
    for sucursal_id, nombre in visibles:
        foto, venta = stock.get(sucursal_id), ventas.get(sucursal_id)
        stock_fecha = None if foto is None else foto.fecha
        ventas_hasta = None if venta is None else venta.fecha
        stock_atraso, stock_estado = _atraso(stock_fecha, hoy, calendario[str(sucursal_id)], limite)
        ventas_atraso, ventas_estado = _atraso(ventas_hasta, hoy, calendario[str(sucursal_id)], limite)
        salida.append(
            FrescuraSucursal(
                sucursal_id=sucursal_id,
                sucursal=nombre,
                stock_fecha=stock_fecha,
                stock_atraso_habiles=stock_atraso,
                stock_estado=stock_estado,
                ventas_hasta=ventas_hasta,
                ventas_atraso_habiles=ventas_atraso,
                ventas_estado=ventas_estado,
                stock_en_fecha=0 if foto is None else foto.en_fecha,
                stock_con_foto=0 if foto is None else foto.con_foto,
                ventas_ultimo_dia_parcial=venta is not None and bool(venta.parcial),
            )
        )
    return salida


def _avisos_de_sucursal(s: FrescuraSucursal) -> list[AvisoDato]:
    textos: list[tuple[str, str]] = []
    if s.stock_fecha is None:
        textos.append(("sin_stock", f"Todavía no hay stock cargado de {s.sucursal}."))
    else:
        fecha = _fecha(s.stock_fecha)
        if s.stock_estado == "atrasado":
            texto = (
                f"El stock de {s.sucursal} es del {fecha} (faltan {s.stock_atraso_habiles} días hábiles). "
                "Lo que ves puede haber cambiado."
            )
            textos.append(("stock_atrasado", texto))
        sin_esa_fecha = s.stock_con_foto - s.stock_en_fecha
        if sin_esa_fecha > 0:
            texto = f"En {s.sucursal}, {sin_esa_fecha} productos no tienen stock del {fecha}: ves su último dato con su fecha."
            textos.append(("stock_incompleto", texto))
        if s.ventas_hasta is not None and s.stock_fecha < s.ventas_hasta:
            texto = (
                f"El stock de {s.sucursal} es del {fecha} y hay ventas hasta el {_fecha(s.ventas_hasta)}: "
                f"el stock no descuenta lo vendido después del {fecha}."
            )
            textos.append(("stock_anterior_a_ventas", texto))
    if s.ventas_hasta is None:
        textos.append(("sin_ventas", f"Todavía no hay ventas cargadas de {s.sucursal}."))
    else:
        fecha = _fecha(s.ventas_hasta)
        if s.ventas_estado == "atrasado":
            texto = (
                f"Las ventas de {s.sucursal} llegan hasta el {fecha} (faltan {s.ventas_atraso_habiles} días hábiles). "
                "Si no vendiste en esos días, no habrá nada que cargar."
            )
            textos.append(("ventas_atrasadas", texto))
        if s.ventas_ultimo_dia_parcial:
            texto = f"Las ventas del {fecha} se cargaron ese mismo día: pueden estar incompletas."
            textos.append(("ventas_dia_parcial", texto))
    return [AvisoDato(codigo=codigo, sucursal_id=s.sucursal_id, texto=texto) for codigo, texto in textos]


def _tipos_configurados(clase: str, configuracion: Mapping[str, Any]) -> set[str]:
    """Los tipos que un conector va a traer según su configuración; el receptor no los declara."""
    if clase == "webhook":
        return set()
    if clase == "archivo":
        return {str(f.get("tipo")) for f in configuracion.get("fuentes") or []}
    return set(configuracion.get("tipos_dato") or TIPOS_DATO)


@dataclass(frozen=True)
class _Leida:
    """Una `Sincronizacion` y de qué conector es, para sus avisos."""

    conector_id: UUID
    clase: str
    dato: Sincronizacion


def _sincronizacion(fila: RowMapping) -> Sincronizacion:
    resultado: Resultado | None = None
    terminada: datetime | None = None
    fallo = fila["fallida_iniciada_en"]
    if fallo is not None and (fila["iniciada_en"] is None or fallo > fila["iniciada_en"]):
        resultado, terminada = "fallida", fila["fallida_en"]
    elif fila["iniciada_en"] is not None:
        resultado = "parcial" if fila["parcial"] else "esperando_mapeo" if fila["mapeo"] else "exitosa"
        terminada = fila["terminada_en"]
    return Sincronizacion(
        conector=fila["nombre"],
        tipo=fila["tipo"],
        activo=fila["activo"],
        resultado=resultado,
        terminada_en=terminada,
        ultima_completa_en=fila["completa_en"],
    )


def _tiene_el_tipo(fila: RowMapping, con_datos: set[UUID]) -> bool:
    """El conector ya trajo ese tipo o su configuración lo pide. De un receptor que solo ha fallado no se sabe qué le
    mandaron: cuentan los dos."""
    if fila["iniciada_en"] is not None or fila["tipo"] in _tipos_configurados(fila["clase"], fila["configuracion"]):
        return True
    return fila["clase"] == "webhook" and fila["id"] not in con_datos and fila["fallida_en"] is not None


def _avisos_de_sincronizacion(leidas: Sequence[_Leida], pausados: Sequence[tuple[str, str]]) -> list[AvisoDato]:
    """Sin repetir: los dos tipos de una misma corrida suelen decir lo mismo. `pausados`: (nombre, clase) de cada conector."""
    avisos: dict[tuple[str, str], None] = {}

    def anotar(codigo: str, texto: str, clase: str) -> None:
        if clase in CONECTORES_EN_VERIFICACION:
            texto = f"{texto} {ROTULO_EN_VERIFICACION}"
        avisos[(codigo, texto)] = None

    for leida in leidas:
        s = leida.dato
        if s.resultado == "parcial" and s.terminada_en is not None:
            completa = s.ultima_completa_en
            ultima = (
                "Todavía no hay ninguna completa."
                if completa is None
                else f"La última completa fue el {_fecha(completa.astimezone(ZONA_SANTIAGO).date())}."
            )
            texto = (
                f"La última sincronización con {s.conector} ({_momento(s.terminada_en)}) quedó incompleta: "
                f"pueden faltar datos. {ultima}"
            )
            anotar("sincronizacion_parcial", texto, leida.clase)
        elif s.resultado == "fallida" and s.terminada_en is not None:
            texto = f"La última sincronización con {s.conector} ({_momento(s.terminada_en)}) falló. Ves lo que había antes."
            anotar("sincronizacion_fallida", texto, leida.clase)
        elif s.resultado == "esperando_mapeo":
            texto = f"Llegó un archivo de {s.conector} con columnas que Abasto no reconoce: no se cargó."
            anotar("sincronizacion_mapeo", texto, leida.clase)
    for nombre, clase in pausados:
        anotar("sincronizacion_pausada", f"La sincronización con {nombre} está pausada.", clase)
    return [AvisoDato(codigo=codigo, sucursal_id=None, texto=texto) for codigo, texto in avisos]


async def _sincronizaciones(sesion: AsyncSession) -> tuple[list[Sincronizacion], list[AvisoDato]]:
    filas = (await sesion.execute(_SINCRONIZACIONES)).mappings().all()
    con_datos = {f["id"] for f in filas if f["iniciada_en"] is not None}
    leidas = [_Leida(f["id"], f["clase"], _sincronizacion(f)) for f in filas if _tiene_el_tipo(f, con_datos)]
    con_tipos = {x.conector_id for x in leidas}
    # La pausa es del conector. Un receptor que nunca recibió nada no tiene tipos, pero su pausa igual se avisa.
    pausados = {
        f["id"]: (f["nombre"], f["clase"]) for f in filas if not f["activo"] and (f["id"] in con_tipos or f["clase"] == "webhook")
    }
    return [x.dato for x in leidas], _avisos_de_sincronizacion(leidas, list(pausados.values()))


async def frescura(sesion: AsyncSession, hoy: date, sucursales: Sequence[UUID] | None) -> Frescura:
    """La fecha de los datos, las sincronizaciones y sus avisos. `sucursales`: las pedidas; `None` son todas las visibles."""
    calculada = (await sesion.execute(text("SELECT now()"))).scalar_one()
    por_sucursal = await _por_sucursal(sesion, hoy, await sucursales_visibles(sesion, sucursales))
    sincronizaciones, de_sincronizacion = await _sincronizaciones(sesion)
    return Frescura(
        calculada_en=calculada,
        sucursales=por_sucursal,
        sincronizaciones=sincronizaciones,
        avisos=[*(a for s in por_sucursal for a in _avisos_de_sucursal(s)), *de_sincronizacion],
    )
