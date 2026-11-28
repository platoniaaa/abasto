"""Ahorro medido (spec 2026-11-27): lo que de verdad cambió desde la primera OC desde sugerencias, con los datos de la empresa.

Lee fotos de stock, ventas y OC (con RLS: cada empresa lo suyo y un Encargado solo sus sucursales) y le pasa al motor
(`abasto_motor.ahorro_medido`) los totales de los dos períodos sobre el mismo panel y con el costo de hoy. Abasto calcula: los
números y los textos salen del motor. No guarda nada.
"""

from datetime import date
from typing import Any, Final

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.compras import indicadores_04, motor_entrada
from abasto_motor.ahorro_medido import (
    ESTADO_MEDIDO,
    AhorroMedido,
    Eleccion,
    EntradaMedida,
    MedidaPeriodo,
    elegir_periodos,
    medir_ahorro,
)
from abasto_motor.arbol import configuracion_desde

_FECHA_OC: Final = "(coalesce(o.aprobada_en, o.enviada_en, o.creado_en) AT TIME ZONE 'America/Santiago')::date"
"""El día en que la persona aprobó (o envió) la OC; sin esas marcas, el de creación."""
_CONFIRMADA: Final = "o.estado NOT IN ('borrador', 'por_aprobar', 'anulada')"
"""Solo cuenta como uso una OC que la persona aprobó o envió: un borrador que Abastín armó solo (revisión automática) o uno
que nadie aprobó todavía no es uso real, no corta la línea base ni suma horas ahorradas."""

_INICIO: Final = text(
    f"""
    SELECT min({_FECHA_OC}) FROM abasto.orden_compra o
     WHERE {_CONFIRMADA}
       AND EXISTS (SELECT 1 FROM abasto.orden_compra_linea l
                    WHERE l.orden_compra_id = o.id AND l.resultado_motor_id IS NOT NULL)
    """  # noqa: S608 -- expresión fija
)
_FOTOS: Final = text("SELECT DISTINCT sucursal_id, fecha_datos FROM abasto.foto_stock")
_FERIADOS: Final = text("SELECT fecha FROM abasto.feriado WHERE tipo <> 'regional' AND fecha BETWEEN :desde AND :hasta")

# Inventario promedio: cada sucursal se promedia solo en los días en que subió foto y después se suman las sucursales. Así un
# día sin foto de una sucursal no cuenta como inventario parcial de la empresa (y no aparece plata parada de menos que no existe).
_MEDIDA: Final = text(
    """
    WITH f AS (
        SELECT producto_id, sucursal_id, fecha_datos, stock_fisico,
               CASE WHEN fecha_datos <= :ah THEN 'antes' ELSE 'ahora' END AS periodo
          FROM abasto.foto_stock
         WHERE fecha_datos BETWEEN :ad AND :ah OR fecha_datos BETWEEN :hd AND :hh
    ), pares AS (
        SELECT producto_id, sucursal_id, bool_or(periodo = 'antes') AS en_antes, bool_or(periodo = 'ahora') AS en_ahora
          FROM f GROUP BY producto_id, sucursal_id
    ), panel AS (
        SELECT pa.producto_id, pa.sucursal_id, p.costo_unitario_clp AS costo,
               EXISTS (SELECT 1 FROM abasto.venta v
                        WHERE v.producto_id = pa.producto_id AND v.sucursal_id = pa.sucursal_id
                          AND v.fecha BETWEEN :ad AND :ah AND v.cantidad > 0) AS vende
          FROM pares pa JOIN abasto.producto p ON p.id = pa.producto_id
         WHERE pa.en_antes AND pa.en_ahora AND p.eliminado_en IS NULL
    ), dias AS (
        SELECT f.periodo, f.sucursal_id, f.fecha_datos, sum(greatest(f.stock_fisico, 0) * pn.costo) AS valor
          FROM f JOIN panel pn USING (producto_id, sucursal_id)
         WHERE pn.costo IS NOT NULL
         GROUP BY f.periodo, f.sucursal_id, f.fecha_datos
    ), por_sucursal AS (
        SELECT periodo, sucursal_id, avg(valor) AS valor FROM dias GROUP BY periodo, sucursal_id
    ), ventas AS (
        SELECT CASE WHEN v.fecha <= :ah THEN 'antes' ELSE 'ahora' END AS periodo, sum(v.cantidad * pn.costo) AS cmv
          FROM abasto.venta v JOIN panel pn USING (producto_id, sucursal_id)
         WHERE pn.costo IS NOT NULL AND (v.fecha BETWEEN :ad AND :ah OR v.fecha BETWEEN :hd AND :hh)
         GROUP BY 1
    )
    SELECT (SELECT count(*) FROM panel) AS panel,
           (SELECT count(*) FROM panel WHERE vende) AS con_venta,
           (SELECT count(*) FROM panel WHERE costo IS NULL) AS sin_costo,
           (SELECT count(*) FROM pares WHERE en_antes AND NOT en_ahora) AS solo_antes,
           (SELECT count(*) FROM pares WHERE en_ahora AND NOT en_antes) AS solo_ahora,
           (SELECT count(*) FROM f JOIN panel pn USING (producto_id, sucursal_id)
             WHERE pn.vende AND f.periodo = 'antes') AS medidos_antes,
           (SELECT count(*) FROM f JOIN panel pn USING (producto_id, sucursal_id)
             WHERE pn.vende AND f.periodo = 'antes' AND f.stock_fisico <= 0) AS quiebre_antes,
           (SELECT count(*) FROM f JOIN panel pn USING (producto_id, sucursal_id)
             WHERE pn.vende AND f.periodo = 'ahora') AS medidos_ahora,
           (SELECT count(*) FROM f JOIN panel pn USING (producto_id, sucursal_id)
             WHERE pn.vende AND f.periodo = 'ahora' AND f.stock_fisico <= 0) AS quiebre_ahora,
           (SELECT sum(valor) FROM por_sucursal WHERE periodo = 'antes') AS inventario_antes,
           (SELECT sum(valor) FROM por_sucursal WHERE periodo = 'ahora') AS inventario_ahora,
           (SELECT cmv FROM ventas WHERE periodo = 'antes') AS cmv_antes,
           (SELECT cmv FROM ventas WHERE periodo = 'ahora') AS cmv_ahora
    """
)
_PEDIDOS: Final = text(
    f"""
    SELECT count(*) AS lineas, count(DISTINCT o.id) AS pedidos
      FROM abasto.orden_compra o JOIN abasto.orden_compra_linea l ON l.orden_compra_id = o.id
     WHERE {_CONFIRMADA} AND l.resultado_motor_id IS NOT NULL AND {_FECHA_OC} BETWEEN :desde AND :hasta
    """  # noqa: S608 -- expresión fija
)


async def _feriados(sesion: AsyncSession, desde: date, hasta: date) -> set[date]:
    filas = await sesion.execute(_FERIADOS, {"desde": desde, "hasta": hasta})
    return {f.fecha for f in filas}


async def _eleccion(sesion: AsyncSession) -> Eleccion:
    inicio: date | None = (await sesion.execute(_INICIO)).scalar_one()
    fotos: dict[str, set[date]] = {}
    for f in await sesion.execute(_FOTOS):
        fotos.setdefault(str(f.sucursal_id), set()).add(f.fecha_datos)
    todas = [d for dias in fotos.values() for d in dias]
    fecha_datos = max(todas) if todas else None
    feriados = await _feriados(sesion, min(todas), max(todas)) if todas else set()
    return elegir_periodos(inicio, fecha_datos, fotos, feriados)


def _float(valor: Any) -> float | None:
    return None if valor is None else float(valor)


async def medir(sesion: AsyncSession) -> tuple[Eleccion, AhorroMedido | None]:
    """La elección de los períodos y, si se puede comparar, la medición; si no, `None` y la elección dice por qué."""
    e = await _eleccion(sesion)
    if e.estado != ESTADO_MEDIDO or e.antes is None or e.ahora is None:
        return e, None
    a, h = e.antes, e.ahora
    fila = (await sesion.execute(_MEDIDA, {"ad": a.desde, "ah": a.hasta, "hd": h.desde, "hh": h.hasta})).one()
    pedidos = (await sesion.execute(_PEDIDOS, {"desde": h.desde, "hasta": h.hasta})).one()
    feriados = await _feriados(sesion, a.desde, h.hasta)
    vigente = await motor_entrada.configuracion_vigente(sesion)
    cfg = configuracion_desde(vigente[1] if vigente else {})
    entrada = EntradaMedida(
        antes=a,
        ahora=h,
        medida_antes=MedidaPeriodo(
            int(fila.medidos_antes),
            int(fila.quiebre_antes),
            _float(fila.inventario_antes),
            _float(fila.cmv_antes) or 0.0,
            indicadores_04.dias_habiles(a.desde, a.hasta, feriados),
        ),
        medida_ahora=MedidaPeriodo(
            int(fila.medidos_ahora),
            int(fila.quiebre_ahora),
            _float(fila.inventario_ahora),
            _float(fila.cmv_ahora) or 0.0,
            indicadores_04.dias_habiles(h.desde, h.hasta, feriados),
        ),
        pares_panel=int(fila.panel),
        pares_con_venta=int(fila.con_venta),
        pares_sin_costo=int(fila.sin_costo),
        pares_solo_antes=int(fila.solo_antes),
        pares_solo_ahora=int(fila.solo_ahora),
        lineas_sugeridas=int(pedidos.lineas),
        pedidos_sugeridos=int(pedidos.pedidos),
        minutos_por_producto=cfg.ahorro_minutos_por_producto,
        minutos_por_pedido=cfg.ahorro_minutos_por_pedido,
        costo_mantener_anual=indicadores_04.COSTO_MANTENER_ANUAL,
        costo_mantener_por_defecto=True,
    )
    return e, medir_ahorro(entrada)


def salida(e: Eleccion, m: AhorroMedido | None) -> dict[str, Any]:
    """Lo medido listo para la pantalla y para Abastín. Sin medición, el estado y su texto, sin ningún número."""
    estado = e.estado if m is None else m.estado
    return {
        "estado": estado,
        "texto": e.texto if m is None else m.texto,
        "inicio_uso": e.inicio_uso,
        "antes": None if m is None or not m.antes else m.antes,
        "ahora": None if m is None or not m.ahora else m.ahora,
        "cambio_disponibilidad_pp": None if m is None else m.cambio_disponibilidad_pp,
        "cambio_dias_inventario_pct": None if m is None else m.cambio_dias_inventario_pct,
        "partes": [] if m is None else m.partes,
        "supuestos": None if m is None or not m.supuestos else m.supuestos,
        "avisos": [] if m is None else m.avisos,
    }
