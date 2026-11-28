"""El tablero de Inicio e Indicadores: agrega lo que guardó el motor y lo cargado. No recalcula ninguna sugerencia."""

from datetime import date
from typing import Any, Final
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.compras import indicadores_04, servicio

DIAS_SIN_MOVIMIENTO: Final = 180
_MONTOS: Final = ("plata_exceso", "compra", "ya_en_orden", "inventario")

_SEMAFORO = text(
    """
    WITH r AS (
        SELECT x.*, coalesce(a.cantidad, x.sugerido) AS cantidad, coalesce(x.costo_unitario_clp, 0) AS costo,
               EXISTS (SELECT 1 FROM abasto.orden_compra_linea l JOIN abasto.orden_compra o ON o.id = l.orden_compra_id
                        WHERE l.resultado_motor_id = x.id AND o.estado <> 'anulada') AS en_orden
          FROM abasto.resultado_motor x
          LEFT JOIN abasto.ajuste_manual a ON a.resultado_motor_id = x.id
         WHERE x.corrida_id = :corrida
    )
    SELECT count(*) AS total,
           count(*) FILTER (WHERE es_riesgo_quiebre) AS riesgo,
           count(*) FILTER (WHERE es_riesgo_quiebre AND coalesce(stock_fisico, 0) <= 0) AS en_cero,
           count(*) FILTER (WHERE NOT es_riesgo_quiebre AND exceso > 0) AS sobrestock,
           coalesce(sum(exceso * costo) FILTER (WHERE NOT es_riesgo_quiebre AND exceso > 0), 0) AS plata_exceso,
           coalesce(sum(cantidad * costo) FILTER (WHERE cantidad > 0 AND NOT en_orden), 0) AS compra,
           count(*) FILTER (WHERE cantidad > 0 AND NOT en_orden) AS productos_compra,
           count(DISTINCT proveedor_id) FILTER (WHERE cantidad > 0 AND NOT en_orden) AS proveedores_compra,
           coalesce(sum(cantidad * costo) FILTER (WHERE cantidad > 0 AND en_orden), 0) AS ya_en_orden,
           coalesce(sum(stock_fisico * costo) FILTER (WHERE stock_fisico > 0), 0) AS inventario,
           count(*) FILTER (WHERE stock_fisico < 0) AS negativos
      FROM r
    """
)
_VENTA_A_COSTO = text(
    """
    SELECT coalesce(sum(v.cantidad * coalesce(p.costo_unitario_clp, 0)), 0)
      FROM abasto.venta v JOIN abasto.producto p ON p.id = v.producto_id
     WHERE v.fecha > CAST(:corte AS date) - CAST(:dias AS integer)
    """
)
_SIN_MOVIMIENTO = text(
    """
    SELECT coalesce(sum(r.stock_fisico * coalesce(r.costo_unitario_clp, 0)), 0)
      FROM abasto.resultado_motor r
     WHERE r.corrida_id = :corrida AND r.stock_fisico > 0
       AND NOT EXISTS (SELECT 1 FROM abasto.venta v
                        WHERE v.producto_id = r.producto_id AND v.sucursal_id = r.sucursal_id
                          AND v.fecha > CAST(:corte AS date) - CAST(:dias AS integer))
    """
)
_VENTA_MENSUAL = text(
    """
    SELECT to_char(date_trunc('month', v.fecha), 'YYYY-MM') AS mes, sum(v.cantidad) AS unidades
      FROM abasto.venta v
      JOIN abasto.resultado_motor r ON r.producto_id = v.producto_id AND r.sucursal_id = v.sucursal_id
     WHERE r.id = :id AND (CAST(:desde AS date) IS NULL OR v.fecha >= CAST(:desde AS date))
     GROUP BY 1 ORDER BY 1 DESC LIMIT 12
    """
)


def _salud(stock_fecha: date | None, negativos: int, total: int) -> dict[str, Any]:
    """La insignia de la maqueta: rojo con más de 3 días sin stock o 5% negativo; amarillo con más de 1 día o 1%."""
    dias = None if stock_fecha is None else (servicio.hoy() - stock_fecha).days
    fraccion = negativos / total if total else 0.0
    if dias is None or dias > 3 or fraccion >= 0.05:
        color = "rojo"
    elif dias > 1 or fraccion >= 0.01:
        color = "amarillo"
    else:
        color = "verde"
    return {"color": color, "dias_sin_stock": dias, "negativos": negativos, "total": total, "fraccion_negativos": fraccion}


async def tablero(sesion: AsyncSession) -> dict[str, Any]:
    datos = await servicio.resumen_de_datos(sesion)
    corrida = await servicio.corrida_vigente(sesion)
    ordenes = await servicio.listar_ordenes(sesion)
    salida: dict[str, Any] = {
        "datos": datos,
        "corrida": None,
        "semaforo": None,
        "indicadores": None,
        "indicadores_04": [],
        "salud": _salud(datos["stock_fecha"], 0, 0),
        "borradores": [
            {"id": o.id, "numero": o.numero, "proveedor": o.proveedor, "sucursal": o.sucursal, "total": float(o.monto_total_clp)}
            for o in ordenes
            if o.estado == "borrador"
        ],
    }
    if corrida is None:
        return salida
    fila = (await sesion.execute(_SEMAFORO, {"corrida": corrida.id})).one()
    semaforo = {k: float(v) if k in _MONTOS else v for k, v in fila._mapping.items()}
    semaforo["en_rango"] = fila.total - fila.riesgo - fila.sobrestock
    ventana = {"corte": corrida.fecha_corte, "dias": corrida.dias_ventana}
    venta = float((await sesion.execute(_VENTA_A_COSTO, ventana)).scalar_one())
    quieto = (
        await sesion.execute(_SIN_MOVIMIENTO, {"corrida": corrida.id, "corte": corrida.fecha_corte, "dias": DIAS_SIN_MOVIMIENTO})
    ).scalar_one()
    salida["corrida"] = {"fecha_corte": corrida.fecha_corte, "creado_en": corrida.creado_en, "dias_ventana": corrida.dias_ventana}
    salida["semaforo"] = semaforo
    salida["salud"] = _salud(datos["stock_fecha"], fila.negativos, fila.total)
    salida["indicadores"] = {
        "dias_de_inventario": None if venta <= 0 else round(semaforo["inventario"] / (venta / corrida.dias_ventana), 1),
        "sin_movimiento_clp": float(quieto),
    }
    salida["indicadores_04"] = await indicadores_04.calcular(sesion, corrida, int(fila.en_cero))
    return salida


async def venta_mensual(sesion: AsyncSession, resultado_id: UUID, desde: date | None = None) -> list[dict[str, Any]]:
    """La venta de los últimos 12 meses del producto; con `desde` (historial visible del plan), solo desde ese día. Es solo la
    vista: el motor calcula con toda la historia."""
    filas = (await sesion.execute(_VENTA_MENSUAL, {"id": resultado_id, "desde": desde})).all()
    return [{"mes": f.mes, "unidades": float(f.unidades)} for f in reversed(filas)]
