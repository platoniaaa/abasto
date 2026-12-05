"""Quitar el ejemplo de la empresa (paquete «Ejemplo y datos», apps/web/src/lib/ejemplo).

El ejemplo se reconoce por el código: sus productos y proveedores empiezan con `EJEMPLO-` (sin distinguir mayúsculas ni espacios
de los lados, como `esCodigoDeEjemplo` de la web). Todo va en la transacción de quien llama, con la RLS de su empresa y con el
rol `abasto_api`: nunca se ve ni se toca otra empresa.

Qué hace, en orden:

1. Toma con `FOR UPDATE` los productos y proveedores vigentes del ejemplo: una carga que llega a la vez espera. Si no hay
   ninguno, no hace nada (repetirlo es inofensivo).
2. Toma con `FOR UPDATE` las órdenes de compra y los traslados que usan el ejemplo, y recién entonces revisa si alguno ya
   salió (enviado, con recepción, cerrado o con su correo al proveedor pendiente o mandado).
   Así un envío que corre a la vez o terminó antes (y se ve) o espera a que esto
   termine (y ya no encuentra la orden): nunca se borra algo que el proveedor recibió. Si alguno salió, responde 409
   `EJEMPLO_EN_USO` y no cambia nada.
3. Lo que es del ejemplo se borra entero; lo mezclado conserva lo propio:
   - una orden que no salió se borra con sus líneas y sus avisos si su proveedor es del ejemplo (un pedido a un proveedor
     inventado, que nunca se envió) o todas sus líneas son del ejemplo; si es de un proveedor propio y mezcla productos,
     se borran solo las líneas del ejemplo y se recalcula su total;
   - un traslado que no salió se borra si todas sus líneas son del ejemplo; si mezcla, pierde solo esas líneas;
   - una corrida del motor se borra entera (con resultados, traslados sugeridos y ajustes) solo si todo lo que tiene es del
     ejemplo y nada la usa; si no, se borran solo sus filas del ejemplo y los ajustes hechos sobre ellas.
4. Borra las ventas, las fotos de stock y los comprometidos de los productos del ejemplo.
5. Marca `eliminado_en` (borrado lógico, `BloqueBorradoLogico`) en las políticas y equivalencias que los nombran, en sus
   asociaciones producto-proveedor y en los productos y proveedores del ejemplo. Las listas y el motor ya ignoran lo eliminado
   y los índices únicos de código son parciales (`eliminado_en IS NULL`): los mismos códigos se pueden volver a cargar.
6. Deja una fila de auditoría `empresa.ejemplo_quitado` con cuánto se quitó.
"""

from typing import Any, Final
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.compras import servicio
from abasto_api.errores import CodigoError, ErrorAbasto

PREFIJO_EJEMPLO: Final = "EJEMPLO-"

_DEL_EJEMPLO: Final = "eliminado_en IS NULL AND starts_with(upper(btrim(codigo)), :prefijo)"
_PRODUCTOS = text(f"SELECT id FROM abasto.producto WHERE {_DEL_EJEMPLO} ORDER BY id FOR UPDATE")  # noqa: S608
_PROVEEDORES = text(f"SELECT id FROM abasto.proveedor WHERE {_DEL_EJEMPLO} ORDER BY id FOR UPDATE")  # noqa: S608

_ORDEN_USA_EJEMPLO: Final = (
    "(o.proveedor_id = ANY(CAST(:v AS uuid[])) OR EXISTS (SELECT 1 FROM abasto.orden_compra_linea l "
    "WHERE l.orden_compra_id = o.id AND l.producto_id = ANY(CAST(:p AS uuid[]))))"
)
_ORDEN_SALIO: Final = (
    # Un correo al proveedor pendiente o ya mandado también cuenta: el trabajador lo envía fuera de esta transacción.
    "(o.enviada_en IS NOT NULL OR o.estado IN ('enviada', 'recepcion_parcial', 'cerrada', 'cerrada_con_faltante') "
    "OR o.correo_estado IN ('pendiente', 'enviado', 'rebotado') "
    "OR EXISTS (SELECT 1 FROM abasto.recepcion r WHERE r.orden_compra_id = o.id))"
)
_TRASLADO_USA_EJEMPLO: Final = (
    "EXISTS (SELECT 1 FROM abasto.traslado_linea l WHERE l.traslado_id = t.id AND l.producto_id = ANY(CAST(:p AS uuid[])))"
)
_TRASLADO_SALIO: Final = (
    "(t.enviado_en IS NOT NULL OR t.estado IN ('enviado', 'recibido_parcial', 'recibido') "
    "OR EXISTS (SELECT 1 FROM abasto.traslado_recepcion r WHERE r.traslado_id = t.id))"
)
_ORDENES_QUE_SALIERON = text(
    f"SELECT o.numero FROM abasto.orden_compra o WHERE {_ORDEN_USA_EJEMPLO} AND {_ORDEN_SALIO} ORDER BY o.numero"  # noqa: S608
)
_TRASLADOS_QUE_SALIERON = text(
    f"SELECT t.numero FROM abasto.traslado t WHERE {_TRASLADO_USA_EJEMPLO} AND {_TRASLADO_SALIO} ORDER BY t.numero"  # noqa: S608
)
_BLOQUEAR_ORDENES = text(f"SELECT o.id FROM abasto.orden_compra o WHERE {_ORDEN_USA_EJEMPLO} ORDER BY o.id FOR UPDATE")  # noqa: S608
_BLOQUEAR_TRASLADOS = text(f"SELECT t.id FROM abasto.traslado t WHERE {_TRASLADO_USA_EJEMPLO} ORDER BY t.id FOR UPDATE")  # noqa: S608
# Entera del ejemplo: su proveedor es del ejemplo o no tiene ninguna línea de un producto propio.
_ORDENES_DEL_EJEMPLO = text(
    """
    SELECT o.id FROM abasto.orden_compra o WHERE o.id = ANY(CAST(:o AS uuid[]))
       AND (o.proveedor_id = ANY(CAST(:v AS uuid[])) OR NOT EXISTS (SELECT 1 FROM abasto.orden_compra_linea l
            WHERE l.orden_compra_id = o.id AND NOT l.producto_id = ANY(CAST(:p AS uuid[]))))
    """
)
_TRASLADOS_DEL_EJEMPLO = text(
    """
    SELECT t.id FROM abasto.traslado t WHERE t.id = ANY(CAST(:t AS uuid[]))
       AND NOT EXISTS (SELECT 1 FROM abasto.traslado_linea l
                        WHERE l.traslado_id = t.id AND NOT l.producto_id = ANY(CAST(:p AS uuid[])))
    """
)

# Las compras calzadas y los pedidos de sucursal sueltan las líneas que se van a borrar (vuelven a «por agregar»), y los de un
# producto del ejemplo se anulan o se rechazan: el producto deja de existir para la compra.
_SOLTAR_PEDIDOS: Final = (
    "UPDATE abasto.compra_calzada c SET estado = 'pendiente', orden_compra_linea_id = NULL FROM abasto.orden_compra_linea l "
    "WHERE l.id = c.orden_compra_linea_id AND l.orden_compra_id = ANY(CAST(:o AS uuid[])) "
    "AND (o_entera OR l.producto_id = ANY(CAST(:p AS uuid[])))",
    "UPDATE abasto.solicitud_sucursal s SET estado = 'pendiente', orden_compra_linea_id = NULL FROM abasto.orden_compra_linea l "
    "WHERE l.id = s.orden_compra_linea_id AND l.orden_compra_id = ANY(CAST(:o AS uuid[])) "
    "AND (o_entera OR l.producto_id = ANY(CAST(:p AS uuid[])))",
)
_ANULAR_PEDIDOS_DEL_EJEMPLO: Final = (
    "UPDATE abasto.compra_calzada SET estado = 'anulada' WHERE producto_id = ANY(CAST(:p AS uuid[])) AND estado = 'pendiente'",
    "UPDATE abasto.solicitud_sucursal SET estado = 'rechazada', respuesta = 'El producto era del ejemplo y se quitó.' "
    "WHERE producto_id = ANY(CAST(:p AS uuid[])) AND estado = 'pendiente'",
)

_BORRAR_ORDENES: Final = (
    "DELETE FROM abasto.aviso_canal WHERE orden_compra_id = ANY(CAST(:o AS uuid[]))",
    "DELETE FROM abasto.pregunta_compra WHERE orden_compra_id = ANY(CAST(:o AS uuid[]))",
    "DELETE FROM abasto.orden_compra_linea WHERE orden_compra_id = ANY(CAST(:o AS uuid[]))",
    "DELETE FROM abasto.orden_compra WHERE id = ANY(CAST(:o AS uuid[]))",
)
_BORRAR_TRASLADOS: Final = (
    "DELETE FROM abasto.traslado_linea WHERE traslado_id = ANY(CAST(:t AS uuid[]))",
    "DELETE FROM abasto.traslado WHERE id = ANY(CAST(:t AS uuid[]))",
)
# Órdenes y traslados mezclados (de un proveedor propio, con productos propios): pierden solo las líneas del ejemplo.
_QUITAR_LINEAS_DE_ORDENES: Final = (
    "DELETE FROM abasto.orden_compra_linea "
    "WHERE orden_compra_id = ANY(CAST(:o AS uuid[])) AND producto_id = ANY(CAST(:p AS uuid[]))",
    "UPDATE abasto.orden_compra o SET monto_total_clp = COALESCE((SELECT sum(l.monto_linea_clp) "
    "FROM abasto.orden_compra_linea l WHERE l.orden_compra_id = o.id), 0) WHERE o.id = ANY(CAST(:o AS uuid[]))",
)
_QUITAR_LINEAS_DE_TRASLADOS: Final = (
    "DELETE FROM abasto.traslado_linea WHERE traslado_id = ANY(CAST(:t AS uuid[])) AND producto_id = ANY(CAST(:p AS uuid[]))",
)

# Un resultado es del ejemplo por su producto: un producto propio con un proveedor del ejemplo sigue siendo propio.
_RESULTADO_DEL_EJEMPLO: Final = "r.producto_id = ANY(CAST(:p AS uuid[]))"
_CORRIDAS = text(
    f"""
    SELECT r.corrida_id AS id FROM abasto.resultado_motor r WHERE {_RESULTADO_DEL_EJEMPLO}
     UNION
    SELECT rt.corrida_id FROM abasto.resultado_traslado rt WHERE rt.producto_id = ANY(CAST(:p AS uuid[]))
    """  # noqa: S608
)
# Una corrida con algún resultado de un producto o proveedor propio no se borra entera: ahí hay sugerencias y ajustes propios.
_CORRIDAS_CON_PROPIOS = text(
    """
    SELECT c.id FROM unnest(CAST(:c AS uuid[])) AS c(id)
     WHERE EXISTS (SELECT 1 FROM abasto.resultado_motor r
                    WHERE r.corrida_id = c.id AND NOT r.producto_id = ANY(CAST(:p AS uuid[])))
        OR EXISTS (SELECT 1 FROM abasto.resultado_traslado rt
                    WHERE rt.corrida_id = c.id AND NOT rt.producto_id = ANY(CAST(:p AS uuid[])))
    """
)
_CORRIDAS_EN_USO = text(
    """
    SELECT c.id FROM unnest(CAST(:c AS uuid[])) AS c(id)
     WHERE EXISTS (SELECT 1 FROM abasto.orden_compra o WHERE o.corrida_id = c.id)
        OR EXISTS (SELECT 1 FROM abasto.traslado t WHERE t.corrida_id = c.id)
        OR EXISTS (SELECT 1 FROM abasto.orden_compra_linea l JOIN abasto.resultado_motor r ON r.id = l.resultado_motor_id
                    WHERE r.corrida_id = c.id)
    """
)
_BORRAR_CORRIDAS: Final = (
    "DELETE FROM abasto.ajuste_manual a USING abasto.resultado_motor r "
    "WHERE r.id = a.resultado_motor_id AND r.corrida_id = ANY(CAST(:c AS uuid[]))",
    "DELETE FROM abasto.resultado_motor WHERE corrida_id = ANY(CAST(:c AS uuid[]))",
    "DELETE FROM abasto.resultado_traslado WHERE corrida_id = ANY(CAST(:c AS uuid[]))",
    "DELETE FROM abasto.corrida_motor WHERE id = ANY(CAST(:c AS uuid[]))",
)
_BORRAR_FILAS_DE_CORRIDAS_EN_USO: Final = (
    # Una línea que queda y apuntaba a un resultado del ejemplo pierde solo ese enlace (la línea sigue igual).
    "UPDATE abasto.orden_compra_linea l SET resultado_motor_id = NULL FROM abasto.resultado_motor r "
    f"WHERE r.id = l.resultado_motor_id AND r.corrida_id = ANY(CAST(:c AS uuid[])) AND {_RESULTADO_DEL_EJEMPLO}",
    "DELETE FROM abasto.ajuste_manual a USING abasto.resultado_motor r "
    f"WHERE r.id = a.resultado_motor_id AND r.corrida_id = ANY(CAST(:c AS uuid[])) AND {_RESULTADO_DEL_EJEMPLO}",
    f"DELETE FROM abasto.resultado_motor r WHERE r.corrida_id = ANY(CAST(:c AS uuid[])) AND {_RESULTADO_DEL_EJEMPLO}",
    "DELETE FROM abasto.resultado_traslado WHERE corrida_id = ANY(CAST(:c AS uuid[])) AND producto_id = ANY(CAST(:p AS uuid[]))",
)

_BORRAR_DATOS: Final = {
    "ventas": "DELETE FROM abasto.venta WHERE producto_id = ANY(CAST(:p AS uuid[]))",
    "fotos_stock": "DELETE FROM abasto.foto_stock WHERE producto_id = ANY(CAST(:p AS uuid[]))",
    "comprometidos": "DELETE FROM abasto.comprometido WHERE producto_id = ANY(CAST(:p AS uuid[]))",
}
_MARCAR_ELIMINADOS: Final = {
    "politicas": "UPDATE abasto.politica_asignada SET eliminado_en = now() WHERE eliminado_en IS NULL "
    "AND (producto_id = ANY(CAST(:p AS uuid[])) OR proveedor_id = ANY(CAST(:v AS uuid[])))",
    "equivalencias": "UPDATE abasto.producto_equivalencia SET eliminado_en = now() WHERE eliminado_en IS NULL "
    "AND (producto_antiguo_id = ANY(CAST(:p AS uuid[])) OR producto_nuevo_id = ANY(CAST(:p AS uuid[])))",
    "producto_proveedor": "UPDATE abasto.producto_proveedor SET eliminado_en = now() WHERE eliminado_en IS NULL "
    "AND (producto_id = ANY(CAST(:p AS uuid[])) OR proveedor_id = ANY(CAST(:v AS uuid[])))",
    "productos": "UPDATE abasto.producto SET eliminado_en = now() WHERE id = ANY(CAST(:p AS uuid[]))",
    "proveedores": "UPDATE abasto.proveedor SET eliminado_en = now() WHERE id = ANY(CAST(:v AS uuid[]))",
}


def _lista(numeros: list[int]) -> str:
    textos = [f"N° {n}" for n in numeros[:5]]
    if len(numeros) > 5:
        textos.append(f"{len(numeros) - 5} más")
    return textos[0] if len(textos) == 1 else ", ".join(textos[:-1]) + " y " + textos[-1]


def _mensaje_en_uso(ordenes: list[int], traslados: list[int]) -> str:
    partes = []
    if ordenes:
        partes.append(f"{'la orden de compra' if len(ordenes) == 1 else 'las órdenes de compra'} {_lista(ordenes)}")
    if traslados:
        partes.append(f"{'el traslado' if len(traslados) == 1 else 'los traslados'} {_lista(traslados)}")
    plural = len(ordenes) + len(traslados) > 1
    return (
        f"No pudimos quitar el ejemplo: {' y '.join(partes)} ya {'salieron' if plural else 'salió'} y "
        f"{'usan' if plural else 'usa'} productos del ejemplo. Lo enviado queda guardado y no se borra. "
        "Escríbenos y lo vemos contigo."
    )


async def _ids(sesion: AsyncSession, consulta: Any, parametros: dict[str, Any]) -> list[UUID]:
    return [fila[0] for fila in await sesion.execute(consulta, parametros)]


async def _borrar(sesion: AsyncSession, sentencias: tuple[str, ...], parametros: dict[str, Any]) -> list[int]:
    return [(await sesion.execute(text(s), parametros)).rowcount for s in sentencias]  # type: ignore[attr-defined]


async def quitar_ejemplo(sesion: AsyncSession) -> dict[str, int] | None:
    """Quita el ejemplo de la empresa de la sesión. Devuelve lo que quitó, o `None` si no había ejemplo.

    `ErrorAbasto(EJEMPLO_EN_USO)` (409) si una orden de compra o un traslado que ya salió usa el ejemplo; entonces no cambia nada.
    """
    # Los candados de empresa, en el orden de siempre (empresa, cálculo, ventas), antes de tomar filas: así no se cruza con
    # armar_ordenes ni la revisión de Abasto (empresa), con un cálculo (que toma productos al guardar resultados) ni con una
    # carga de ventas, cada uno bloqueando las mismas filas en otro orden.
    await sesion.execute(text("SELECT pg_advisory_xact_lock(hashtext(CAST(app.empresa_actual() AS text)))"))
    await sesion.execute(servicio.CANDADO_DEL_CALCULO)
    await servicio.bloquear_ventas(sesion)
    prefijo = {"prefijo": PREFIJO_EJEMPLO}
    productos = [str(i) for i in await _ids(sesion, _PRODUCTOS, prefijo)]
    proveedores = [str(i) for i in await _ids(sesion, _PROVEEDORES, prefijo)]
    if not productos and not proveedores:
        return None
    pv = {"p": productos, "v": proveedores}

    # Primero se bloquean las órdenes y traslados que usan el ejemplo; la revisión de «ya salió» va después, para que un envío
    # que corre a la vez no quede entre la revisión y el borrado.
    ordenes = [str(i) for i in await _ids(sesion, _BLOQUEAR_ORDENES, pv)]
    traslados = [str(i) for i in await _ids(sesion, _BLOQUEAR_TRASLADOS, pv)]
    ordenes_que_salieron = [fila[0] for fila in await sesion.execute(_ORDENES_QUE_SALIERON, pv)]
    traslados_que_salieron = [fila[0] for fila in await sesion.execute(_TRASLADOS_QUE_SALIERON, pv)]
    if ordenes_que_salieron or traslados_que_salieron:
        raise ErrorAbasto(
            CodigoError.EJEMPLO_EN_USO,
            mensaje=_mensaje_en_uso(ordenes_que_salieron, traslados_que_salieron),
            detalle={"ordenes_compra": ordenes_que_salieron, "traslados": traslados_que_salieron},
        )

    enteras = {str(i) for i in await _ids(sesion, _ORDENES_DEL_EJEMPLO, {**pv, "o": ordenes})}
    mezcladas = [o for o in ordenes if o not in enteras]
    for sentencia in _SOLTAR_PEDIDOS:
        await sesion.execute(text(sentencia.replace("o_entera", "true")), {**pv, "o": sorted(enteras)})
        await sesion.execute(text(sentencia.replace("o_entera", "false")), {**pv, "o": mezcladas})
    await _borrar(sesion, _ANULAR_PEDIDOS_DEL_EJEMPLO, pv)
    *_, ordenes_borradas = await _borrar(sesion, _BORRAR_ORDENES, {"o": sorted(enteras)})
    lineas_de_ordenes, _ = await _borrar(sesion, _QUITAR_LINEAS_DE_ORDENES, {**pv, "o": mezcladas})
    traslados_enteros = {str(i) for i in await _ids(sesion, _TRASLADOS_DEL_EJEMPLO, {**pv, "t": traslados})}
    traslados_mezclados = [t for t in traslados if t not in traslados_enteros]
    *_, traslados_borrados = await _borrar(sesion, _BORRAR_TRASLADOS, {"t": sorted(traslados_enteros)})
    (lineas_de_traslados,) = await _borrar(sesion, _QUITAR_LINEAS_DE_TRASLADOS, {**pv, "t": traslados_mezclados})

    corridas = [str(i) for i in await _ids(sesion, _CORRIDAS, pv)]
    se_conservan = {str(i) for i in await _ids(sesion, _CORRIDAS_EN_USO, {"c": corridas})}
    se_conservan |= {str(i) for i in await _ids(sesion, _CORRIDAS_CON_PROPIOS, {**pv, "c": corridas})}
    *_, corridas_borradas = await _borrar(sesion, _BORRAR_CORRIDAS, {"c": [c for c in corridas if c not in se_conservan]})
    await _borrar(sesion, _BORRAR_FILAS_DE_CORRIDAS_EN_USO, {**pv, "c": sorted(se_conservan)})

    quitado: dict[str, int] = {"ordenes_compra": ordenes_borradas, "traslados": traslados_borrados}
    quitado["lineas_de_ordenes_propias"] = lineas_de_ordenes
    quitado["lineas_de_traslados_propios"] = lineas_de_traslados
    quitado["corridas"] = corridas_borradas
    for nombre, sentencia in _BORRAR_DATOS.items():
        quitado[nombre] = (await sesion.execute(text(sentencia), pv)).rowcount  # type: ignore[attr-defined]
    for nombre, sentencia in _MARCAR_ELIMINADOS.items():
        quitado[nombre] = (await sesion.execute(text(sentencia), pv)).rowcount  # type: ignore[attr-defined]

    empresa_id = (await sesion.execute(text("SELECT app.empresa_actual()"))).scalar_one()
    await registrar_auditoria(sesion, AccionAuditada.EMPRESA_EJEMPLO_QUITADO, "empresa", empresa_id, detalle=quitado)
    return quitado
