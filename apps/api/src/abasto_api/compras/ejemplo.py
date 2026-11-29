"""Quitar el ejemplo de la empresa (paquete «Ejemplo y datos», apps/web/src/lib/ejemplo).

El ejemplo se reconoce por el código: sus productos y proveedores empiezan con `EJEMPLO-` (sin distinguir mayúsculas ni espacios
de los lados, como `esCodigoDeEjemplo` de la web). Todo va en la transacción de quien llama, con la RLS de su empresa y con el
rol `abasto_api`: nunca se ve ni se toca otra empresa.

Qué hace, en orden:

1. Toma con `FOR UPDATE` los productos y proveedores vigentes del ejemplo: una carga que llega a la vez espera. Si no hay
   ninguno, no hace nada (repetirlo es inofensivo).
2. Si una orden de compra o un traslado que ya salió (enviado, con recepción o cerrado) usa un producto o un proveedor del
   ejemplo, responde 409 `EJEMPLO_EN_USO` y no cambia nada: lo enviado queda registrado.
3. Borra las órdenes que no salieron (borrador, por aprobar, aprobada o anulada sin enviar) que usan el ejemplo, con sus líneas
   y sus avisos por WhatsApp o Teams, y los traslados que no salieron con productos del ejemplo, con sus líneas.
4. Borra las corridas del motor que tienen productos o proveedores del ejemplo, con sus resultados, sus traslados sugeridos y
   sus ajustes manuales. Si una orden o un traslado que queda apunta a esa corrida (o a uno de sus resultados), la corrida se
   conserva y solo se borran sus filas del ejemplo.
5. Borra las ventas, las fotos de stock y los comprometidos de los productos del ejemplo.
6. Marca `eliminado_en` (borrado lógico, `BloqueBorradoLogico`) en las políticas y equivalencias que los nombran, en sus
   asociaciones producto-proveedor y en los productos y proveedores del ejemplo. Las listas y el motor ya ignoran lo eliminado
   y los índices únicos de código son parciales (`eliminado_en IS NULL`): los mismos códigos se pueden volver a cargar.
7. Deja una fila de auditoría `empresa.ejemplo_quitado` con cuánto se quitó.
"""

from typing import Any, Final
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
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
    "(o.enviada_en IS NOT NULL OR o.estado IN ('enviada', 'recepcion_parcial', 'cerrada', 'cerrada_con_faltante') "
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
_ORDENES_A_BORRAR = text(f"SELECT o.id FROM abasto.orden_compra o WHERE {_ORDEN_USA_EJEMPLO} FOR UPDATE")  # noqa: S608
_TRASLADOS_A_BORRAR = text(f"SELECT t.id FROM abasto.traslado t WHERE {_TRASLADO_USA_EJEMPLO} FOR UPDATE")  # noqa: S608

_BORRAR_ORDENES: Final = (
    "DELETE FROM abasto.aviso_canal WHERE orden_compra_id = ANY(CAST(:o AS uuid[]))",
    "DELETE FROM abasto.orden_compra_linea WHERE orden_compra_id = ANY(CAST(:o AS uuid[]))",
    "DELETE FROM abasto.orden_compra WHERE id = ANY(CAST(:o AS uuid[]))",
)
_BORRAR_TRASLADOS: Final = (
    "DELETE FROM abasto.traslado_linea WHERE traslado_id = ANY(CAST(:t AS uuid[]))",
    "DELETE FROM abasto.traslado WHERE id = ANY(CAST(:t AS uuid[]))",
)

_RESULTADO_DEL_EJEMPLO: Final = "(r.producto_id = ANY(CAST(:p AS uuid[])) OR r.proveedor_id = ANY(CAST(:v AS uuid[])))"
_CORRIDAS = text(
    f"""
    SELECT r.corrida_id AS id FROM abasto.resultado_motor r WHERE {_RESULTADO_DEL_EJEMPLO}
     UNION
    SELECT rt.corrida_id FROM abasto.resultado_traslado rt WHERE rt.producto_id = ANY(CAST(:p AS uuid[]))
    """  # noqa: S608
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
    prefijo = {"prefijo": PREFIJO_EJEMPLO}
    productos = [str(i) for i in await _ids(sesion, _PRODUCTOS, prefijo)]
    proveedores = [str(i) for i in await _ids(sesion, _PROVEEDORES, prefijo)]
    if not productos and not proveedores:
        return None
    pv = {"p": productos, "v": proveedores}

    ordenes_que_salieron = [fila[0] for fila in await sesion.execute(_ORDENES_QUE_SALIERON, pv)]
    traslados_que_salieron = [fila[0] for fila in await sesion.execute(_TRASLADOS_QUE_SALIERON, pv)]
    if ordenes_que_salieron or traslados_que_salieron:
        raise ErrorAbasto(
            CodigoError.EJEMPLO_EN_USO,
            mensaje=_mensaje_en_uso(ordenes_que_salieron, traslados_que_salieron),
            detalle={"ordenes_compra": ordenes_que_salieron, "traslados": traslados_que_salieron},
        )

    ordenes = [str(i) for i in await _ids(sesion, _ORDENES_A_BORRAR, pv)]
    traslados = [str(i) for i in await _ids(sesion, _TRASLADOS_A_BORRAR, pv)]
    *_, ordenes_borradas = await _borrar(sesion, _BORRAR_ORDENES, {"o": ordenes})
    *_, traslados_borrados = await _borrar(sesion, _BORRAR_TRASLADOS, {"t": traslados})

    corridas = [str(i) for i in await _ids(sesion, _CORRIDAS, pv)]
    en_uso = {str(i) for i in await _ids(sesion, _CORRIDAS_EN_USO, {"c": corridas})}
    *_, corridas_borradas = await _borrar(sesion, _BORRAR_CORRIDAS, {"c": [c for c in corridas if c not in en_uso]})
    await _borrar(sesion, _BORRAR_FILAS_DE_CORRIDAS_EN_USO, {**pv, "c": sorted(en_uso)})

    quitado: dict[str, int] = {"ordenes_compra": ordenes_borradas, "traslados": traslados_borrados}
    quitado["corridas"] = corridas_borradas
    for nombre, sentencia in _BORRAR_DATOS.items():
        quitado[nombre] = (await sesion.execute(text(sentencia), pv)).rowcount  # type: ignore[attr-defined]
    for nombre, sentencia in _MARCAR_ELIMINADOS.items():
        quitado[nombre] = (await sesion.execute(text(sentencia), pv)).rowcount  # type: ignore[attr-defined]

    empresa_id = (await sesion.execute(text("SELECT app.empresa_actual()"))).scalar_one()
    await registrar_auditoria(sesion, AccionAuditada.EMPRESA_EJEMPLO_QUITADO, "empresa", empresa_id, detalle=quitado)
    return quitado
