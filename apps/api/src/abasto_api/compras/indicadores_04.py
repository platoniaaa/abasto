"""Los 7 indicadores de 04 §3.9 con los datos que la empresa cargó (RF-IND-002 a RF-IND-008).

Lo que se puede calcular se calcula; lo que no, sale con `estado = "faltan_datos"` y el motivo en palabras, nunca con un número
inventado (RF-IND-010.CA4). Se calculan al pedirlos, sobre la corrida vigente y el mes de su fecha de datos.

TODO(definitiva): RF-IND-001 los calcula el trabajador después de cada corrida, por sucursal y por clase, y los guarda en
`indicador`; aquí son de la empresa y no se guardan.
"""

from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from typing import Any, Final, Literal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.compras.servicio import hoy

COSTO_MANTENER_ANUAL: Final = 0.25
"""`costo_mantener_anual` por defecto (00 §8.2). TODO(definitiva): el valor de la empresa, que todavía no se configura."""
SENSIBILIDAD_COSTO_MANTENER: Final = (0.15, 0.35)
TRAMOS_SIN_MOVIMIENTO: Final = (180, 270, 360)
"""`sin_movimiento_tramos_dias_corridos` (04 RF-IND-006.CA2)."""

Estado = Literal["calculado", "faltan_datos"]


@dataclass
class Indicador:
    clave: str
    titulo: str
    grupo: str
    estado: Estado
    valor: float | None = None
    unidad: str | None = None
    texto: str | None = None
    motivo: str | None = None
    como_se_calcula: str = ""
    detalle: dict[str, Any] = field(default_factory=dict)


_INVENTARIO_POR_FOTO = text(
    """
    SELECT f.fecha_datos, sum(greatest(f.stock_fisico, 0) * p.costo_unitario_clp) AS valor,
           count(*) FILTER (WHERE p.costo_unitario_clp IS NULL) AS sin_costo
      FROM abasto.foto_stock f JOIN abasto.producto p ON p.id = f.producto_id
     WHERE f.fecha_datos BETWEEN :desde AND :hasta
     GROUP BY f.fecha_datos ORDER BY f.fecha_datos
    """
)
_CMV = text(
    """
    SELECT coalesce(sum(v.cantidad * p.costo_unitario_clp), 0) AS cmv,
           count(*) FILTER (WHERE p.costo_unitario_clp IS NULL) AS sin_costo
      FROM abasto.venta v JOIN abasto.producto p ON p.id = v.producto_id
     WHERE v.fecha BETWEEN :desde AND :hasta
    """
)
_FERIADOS = text("SELECT fecha FROM abasto.feriado WHERE tipo <> 'regional' AND fecha BETWEEN :desde AND :hasta")
_EXCESO = text(
    """
    SELECT coalesce(sum(exceso * costo_unitario_clp) FILTER (WHERE exceso > 0), 0) AS valor,
           count(*) FILTER (WHERE exceso > 0) AS pares,
           count(*) FILTER (WHERE costo_unitario_clp IS NULL AND exceso > 0) AS sin_costo
      FROM abasto.resultado_motor WHERE corrida_id = :corrida
    """
)
_EXCESO_PARES = text(
    "SELECT producto_id, sucursal_id, exceso FROM abasto.resultado_motor WHERE corrida_id = :corrida AND exceso > 0"
)
_CORRIDA_INICIO_MES = text(
    "SELECT id, fecha_corte FROM abasto.corrida_motor WHERE fecha_corte < :inicio "
    "ORDER BY fecha_corte DESC, creado_en DESC LIMIT 1"
)
_ANTIGUEDAD = text(
    """
    SELECT r.producto_id, greatest(r.stock_fisico, 0) * r.costo_unitario_clp AS valor,
           (SELECT max(v.fecha) FROM abasto.venta v
             WHERE v.producto_id = r.producto_id AND v.sucursal_id = r.sucursal_id) AS ultima_venta,
           (SELECT min(f.fecha_datos) FROM abasto.foto_stock f
             WHERE f.producto_id = r.producto_id AND f.sucursal_id = r.sucursal_id AND f.stock_fisico > 0) AS primer_stock
      FROM abasto.resultado_motor r
     WHERE r.corrida_id = :corrida AND r.stock_fisico > 0
    """
)
_HISTORIA = text("SELECT least((SELECT min(fecha) FROM abasto.venta), (SELECT min(fecha_datos) FROM abasto.foto_stock))")
_COSTO_ACTUAL = text("SELECT id, costo_unitario_clp FROM abasto.producto WHERE eliminado_en IS NULL")


def _cl(valor: float, decimales: int = 0) -> str:
    """Un número como en Chile: punto de miles y coma decimal."""
    texto = f"{valor:,.{decimales}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def dias_habiles(desde: date, hasta: date, feriados: set[date]) -> int:
    """Lunes a viernes sin feriados nacionales. TODO(definitiva): el calendario de la sucursal o de la empresa (00 §3.4)."""
    dias = 0
    dia = desde
    while dia <= hasta:
        if dia.weekday() < 5 and dia not in feriados:
            dias += 1
        dia += timedelta(days=1)
    return dias


async def _inventario_promedio(sesion: AsyncSession, desde: date, hasta: date) -> tuple[float | None, int, int]:
    """I_prom sobre los días con foto del período (RF-IND-004.CA1), los días medidos y los productos sin costo."""
    filas = (await sesion.execute(_INVENTARIO_POR_FOTO, {"desde": desde, "hasta": hasta})).all()
    if not filas:
        return None, 0, 0
    valores = [float(f.valor or 0) for f in filas]
    return sum(valores) / len(valores), len(filas), max(int(f.sin_costo) for f in filas)


def _faltan(clave: str, titulo: str, grupo: str, motivo: str, como: str, **detalle: Any) -> Indicador:
    return Indicador(clave, titulo, grupo, "faltan_datos", motivo=motivo, como_se_calcula=como, detalle=detalle)


async def calcular(sesion: AsyncSession, corrida: Any, en_cero: int) -> list[dict[str, Any]]:
    corte: date = corrida.fecha_corte
    inicio = corte.replace(day=1)
    periodo = {"desde": inicio, "hasta": corte}
    feriados = {f.fecha for f in await sesion.execute(_FERIADOS, periodo)}
    habiles = dias_habiles(inicio, corte, feriados)
    i_prom, dias_medidos, sin_costo_inv = await _inventario_promedio(sesion, inicio, corte)
    cmv_fila = (await sesion.execute(_CMV, periodo)).one()
    cmv = float(cmv_fila.cmv)
    salida: list[Indicador] = []

    salida.append(
        _faltan(
            "disponibilidad_ab",
            "Disponibilidad de tus productos A/B",
            "¿Me falta lo importante?",
            "Necesito la clasificación de tus productos por frecuencia de venta (A/B), que el cálculo todavía no hace, y fotos de"
            " stock de cada día hábil para contar los días en cero.",
            "De cada $100 que esperabas vender en tus productos importantes, cuántos tenían stock: 1 − Σ días en cero × venta"
            " diaria × costo / Σ días medidos × venta diaria × costo.",
            productos_en_cero_hoy=en_cero,
        )
    )

    como_doi = (
        "Inventario promedio a costo en los días con foto de stock del mes, dividido por lo que vendiste al día a costo:"
        " I_prom / (CMV / días hábiles del mes)."
    )
    if i_prom is None:
        salida.append(
            _faltan(
                "dias_inventario",
                "Días de inventario",
                "¿Me falta lo importante?",
                "No hay fotos de stock de este mes.",
                como_doi,
            )
        )
    elif cmv <= 0:
        salida.append(
            _faltan("dias_inventario", "Días de inventario", "¿Me falta lo importante?", "Sin ventas en el período.", como_doi)
        )
    else:
        doi = i_prom / (cmv / habiles)
        salida.append(
            Indicador(
                "dias_inventario",
                "Días de inventario",
                "¿Me falta lo importante?",
                "calculado",
                round(doi, 1),
                "días hábiles",
                f"Tu inventario alcanza para {_cl(doi, 1)} días hábiles de venta.",
                como_se_calcula=como_doi,
                detalle={
                    "inventario_promedio_clp": round(i_prom),
                    "cmv_clp": round(cmv),
                    "dias_habiles": habiles,
                    "dias_medidos": dias_medidos,
                    "productos_sin_costo": max(sin_costo_inv, int(cmv_fila.sin_costo)),
                },
            )
        )

    salida.append(
        _faltan(
            "venta_perdida",
            "Venta y margen perdidos del mes",
            "¿Cuánto me cuesta?",
            "Sin precios de venta cargados: no puedo estimar la venta perdida. Tampoco hay fotos de stock diarias para saber qué"
            " días estuvo en cero cada producto.",
            "Unidades que no pudiste vender en los días sin stock × precio × la fracción de clientes que se van (entre 2 y 6 de"
            " cada 10).",
        )
    )

    exceso = (await sesion.execute(_EXCESO, {"corrida": corrida.id})).one()
    detalle_exceso: dict[str, Any] = {"productos": int(exceso.pares), "productos_sin_costo": int(exceso.sin_costo)}
    if i_prom:
        detalle_exceso["fraccion_del_inventario"] = round(float(exceso.valor) / i_prom, 4)
    anterior = (await sesion.execute(_CORRIDA_INICIO_MES, {"inicio": inicio})).first()
    if anterior is None:
        detalle_exceso["drenado_motivo"] = "No hay un cálculo de antes de comenzar el mes para comparar."
    else:
        costos = {f.id: f.costo_unitario_clp for f in await sesion.execute(_COSTO_ACTUAL)}
        ahora = {(f.producto_id, f.sucursal_id): f.exceso for f in await sesion.execute(_EXCESO_PARES, {"corrida": corrida.id})}
        antes = {(f.producto_id, f.sucursal_id): f.exceso for f in await sesion.execute(_EXCESO_PARES, {"corrida": anterior.id})}
        pares = {p for p in set(ahora) | set(antes) if costos.get(p[0]) is not None}

        def valorizar(mapa: dict[Any, Any]) -> float:
            return sum(float(mapa.get(p, 0)) * float(costos[p[0]]) for p in pares)

        detalle_exceso["drenado_clp"] = round(valorizar(antes) - valorizar(ahora))
        detalle_exceso["drenado_desde"] = anterior.fecha_corte
    salida.append(
        Indicador(
            "exceso",
            "Exceso",
            "¿Cuánto me cuesta?",
            "calculado",
            round(float(exceso.valor)),
            "CLP",
            f"Tienes plata por sobre lo que necesitas en {int(exceso.pares)} producto{'' if int(exceso.pares) == 1 else 's'}.",
            como_se_calcula="Por producto, lo que tienes más lo que viene por sobre el stock de seguridad más un lote de compra"
            " (el mayor entre el mínimo y el múltiplo del proveedor), a costo.",
            detalle=detalle_exceso,
        )
    )

    historia_desde = (await sesion.execute(_HISTORIA)).scalar()
    dias_historia = None if historia_desde is None else (corte - historia_desde).days
    tramos = {f"desde_{t}": 0.0 for t in TRAMOS_SIN_MOVIMIENTO}
    for fila in await sesion.execute(_ANTIGUEDAD, {"corrida": corrida.id}):
        referencia = fila.ultima_venta or fila.primer_stock
        if referencia is None or fila.valor is None:
            continue
        dias = (corte - referencia).days
        tramo = next((t for t in reversed(TRAMOS_SIN_MOVIMIENTO) if dias >= t), None)
        if tramo is not None:
            tramos[f"desde_{tramo}"] += float(fila.valor)
    total = sum(tramos.values())
    nota = None
    if dias_historia is not None and dias_historia < TRAMOS_SIN_MOVIMIENTO[0]:
        nota = (
            f"Tu historia cargada cubre {dias_historia} días: ningún producto puede llevar todavía más de"
            f" {TRAMOS_SIN_MOVIMIENTO[0]} días sin venta. Sube más meses de ventas para medirlo."
        )
    salida.append(
        Indicador(
            "sin_movimiento",
            "Plata que no se mueve hace más de 6 meses",
            "¿Tengo plata dormida?",
            "calculado",
            round(total),
            "CLP",
            nota or "Abasto no decide rebajas contables: eso lo ves con tu contador.",
            como_se_calcula="Stock a costo de los productos sin venta hace 180 días o más, en tramos de 180 a 269, 270 a 359"
            " y 360 o más días desde su última venta (o desde que tienen stock, si nunca vendieron).",
            detalle={**{k: round(v) for k, v in tramos.items()}, "dias_de_historia": dias_historia},
        )
    )

    como_mantener = "Costo anual de mantener (plata parada, bodega, mermas) × inventario promedio / 12."
    if i_prom is None:
        salida.append(
            _faltan(
                "costo_mantener",
                "Costo de mantener del mes",
                "¿Tengo plata dormida?",
                "No hay fotos de stock de este mes.",
                como_mantener,
            )
        )
    else:
        costo = COSTO_MANTENER_ANUAL * i_prom / 12
        bajo, alto = (h * i_prom / 12 for h in SENSIBILIDAD_COSTO_MANTENER)
        salida.append(
            Indicador(
                "costo_mantener",
                "Costo de mantener del mes",
                "¿Tengo plata dormida?",
                "calculado",
                round(costo),
                "CLP",
                f"Tener este inventario te cuesta unos ${_cl(costo)} al mes (plata parada, bodega, mermas), con un costo"
                f" anual de {round(COSTO_MANTENER_ANUAL * 100)}% de su valor.",
                como_se_calcula=como_mantener,
                detalle={"estimado": True, "rango_clp": [round(bajo), round(alto)], "inventario_promedio_clp": round(i_prom)},
            )
        )

    # «Este mes» de la adherencia es el mes de hoy en Chile, no el de la última carga: las OC se envían hoy aunque los
    # datos lleguen con días o semanas de retraso.
    hoy_ = hoy()
    mes_de_hoy = {"desde": hoy_.replace(day=1), "hasta": hoy_}
    lineas = [LineaEnviada(**f._mapping) for f in await sesion.execute(_LINEAS_ENVIADAS, mes_de_hoy)]
    salida.append(adherencia(lineas))
    return [asdict(x) for x in salida]


_LINEAS_ENVIADAS = text(
    """
    SELECT l.tipo_linea, l.cantidad, l.cantidad_sugerida AS sugerida, l.costo_unitario_clp AS costo
      FROM abasto.orden_compra_linea l JOIN abasto.orden_compra o ON o.id = l.orden_compra_id
     WHERE o.fecha_envio BETWEEN :desde AND :hasta AND o.estado <> 'anulada' AND o.origen <> 'externa'
    """
)
TOLERANCIA_ADHERENCIA: Final = 0.20
_COMO_ADHERENCIA: Final = (
    "Con las líneas de las OC enviadas este mes: una línea sigue la sugerencia si la cantidad queda a ±20% de lo sugerido."
    " Compraste de más: lo que pasó de lo sugerido, en pesos. Fuera de sugerencia: líneas sin sugerencia (incluye pedidos de"
    " sucursal). Las compras para clientes (calzadas) se informan aparte y no cuentan."
)


@dataclass(frozen=True)
class LineaEnviada:
    tipo_linea: str
    cantidad: Any
    sugerida: Any
    costo: Any


def adherencia(lineas: list[LineaEnviada]) -> Indicador:
    """RF-IND-008 en su versión simple (bloque 4): sobre las líneas de las OC enviadas del mes, sin episodios todavía.

    Comprar más o menos que lo sugerido no se traba; aquí se mide para aprender de las compras. Las líneas calzadas son
    compras para clientes: se informan aparte y no castigan la adherencia.
    """
    titulo, grupo = "Adherencia a las sugerencias", "¿Me sirve Abasto?"
    propias = [x for x in lineas if x.tipo_linea != "calzada"]
    con_sugerida = [x for x in propias if x.sugerida is not None and float(x.sugerida) > 0]
    if not con_sugerida:
        return _faltan(
            "adherencia",
            titulo,
            grupo,
            "Todavía no enviaste OC este mes con productos que Abasto haya sugerido.",
            _COMO_ADHERENCIA,
        )
    seguidas = sum(
        1 for x in con_sugerida if abs(float(x.cantidad) - float(x.sugerida)) <= TOLERANCIA_ADHERENCIA * float(x.sugerida)
    )
    pct = 100 * seguidas / len(con_sugerida)
    de_mas = sum(max(0.0, float(x.cantidad) - float(x.sugerida)) * float(x.costo) for x in con_sugerida)
    sugerido_valor = sum(float(x.sugerida) * float(x.costo) for x in con_sugerida)
    total = sum(float(x.cantidad) * float(x.costo) for x in propias)
    fuera = sum(float(x.cantidad) * float(x.costo) for x in propias if x.sugerida is None or float(x.sugerida) <= 0)
    calzadas = sum(float(x.cantidad) * float(x.costo) for x in lineas if x.tipo_linea == "calzada")
    return Indicador(
        "adherencia",
        titulo,
        grupo,
        "calculado",
        round(pct, 1),
        "%",
        f"De lo que Abasto sugirió, compraste lo sugerido (±20%) en {_cl(pct)}% de las líneas. Compraste de más ${_cl(de_mas)}"
        f" y fuera de sugerencia ${_cl(fuera)}.",
        como_se_calcula=_COMO_ADHERENCIA,
        detalle={
            "lineas_con_sugerencia": len(con_sugerida),
            "lineas_seguidas": seguidas,
            "sobrecompra_clp": round(de_mas),
            "sobrecompra_fraccion": round(de_mas / sugerido_valor, 4) if sugerido_valor else None,
            "fuera_de_sugerencia_clp": round(fuera),
            "fuera_de_sugerencia_fraccion": round(fuera / total, 4) if total else None,
            "compra_para_clientes_clp": round(calzadas),
        },
    )
