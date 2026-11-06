"""Herramientas de solo lectura de Abastin.

Cada número sale de lo que guardó el motor (`resultado_motor`) o la base: Abastin no calcula. Cada llamada va en su transacción
con el contexto de la sesión, así que la RLS aísla la empresa, y en modo `READ ONLY`, así que la base rechaza cualquier escritura.
"""

from typing import Any, Final

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.compras import indicadores, servicio
from abasto_motor.reposicion import TEXTO_MOTIVO

MAX_FILAS: Final = 30

DEFINICIONES: Final[list[dict[str, Any]]] = [
    {
        "name": "ver_tablero",
        "description": "Resumen de hoy: semáforo de stock, cuánto comprar, salud de los datos y fechas de los datos cargados.",
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "ver_sugerencias",
        "description": "Sugerencias de compra de la corrida vigente, por riesgo y valor. Puede filtrar por proveedor o riesgo.",
        "input_schema": {
            "type": "object",
            "properties": {
                "proveedor": {"type": "string", "description": "Parte del nombre del proveedor."},
                "solo_riesgo": {"type": "boolean", "description": "Solo productos en riesgo de quiebre."},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "explicar_producto",
        "description": "Cómo llegó el motor al número de un producto: datos, cantidad y pasos. Busca por código o nombre.",
        "input_schema": {
            "type": "object",
            "properties": {"busqueda": {"type": "string", "description": "Código o parte de la descripción."}},
            "required": ["busqueda"],
            "additionalProperties": False,
        },
    },
    {
        "name": "ver_ordenes",
        "description": "Las órdenes de compra de la empresa con su estado, proveedor y monto.",
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
]

_SIN_CALCULO: Final = {"error": "Todavía no hay cálculo: faltan datos o la persona no ha calculado."}


def _fila(f: Any) -> dict[str, Any]:
    costo = None if f.costo_unitario_clp is None else float(f.costo_unitario_clp)
    cantidad = float(f.cantidad_final)
    return {
        "codigo": f.codigo,
        "descripcion": f.descripcion,
        "sucursal": f.sucursal,
        "proveedor": f.proveedor,
        "stock": None if f.stock_fisico is None else float(f.stock_fisico),
        "en_camino": float(f.transito),
        "venta_diaria": float(f.dd),
        "nivel_objetivo": float(f.nivel_objetivo),
        "cantidad_sugerida_por_motor": float(f.sugerido),
        "cantidad_a_comprar": cantidad,
        "valor_clp_sin_iva": None if costo is None else round(cantidad * costo),
        "riesgo_de_quiebre": f.es_riesgo_quiebre,
        "dias_para_agotar": None if f.dias_para_agotar is None else float(f.dias_para_agotar),
        "motivo": TEXTO_MOTIVO[f.motivo],
    }


async def _filas(sesion: AsyncSession) -> list[Any] | None:
    corrida = await servicio.corrida_vigente(sesion)
    return None if corrida is None else list(await servicio.sugerencias(sesion, corrida.id))


async def _ordenes(sesion: AsyncSession) -> list[dict[str, Any]]:
    return [
        {
            "numero": o.numero,
            "estado": o.estado,
            "proveedor": o.proveedor,
            "sucursal": o.sucursal,
            "monto_total_clp_sin_iva": float(o.monto_total_clp),
            "lineas": o.lineas,
        }
        for o in (await servicio.listar_ordenes(sesion))[:MAX_FILAS]
    ]


def _sugerencias(filas: list[Any], entrada: dict[str, Any]) -> dict[str, Any]:
    proveedor = str(entrada.get("proveedor") or "").casefold()
    solo_riesgo = bool(entrada.get("solo_riesgo"))
    elegidas = [f for f in filas if proveedor in (f.proveedor or "").casefold() and (f.es_riesgo_quiebre or not solo_riesgo)]
    return {"total": len(elegidas), "mostradas": [_fila(f) for f in elegidas[:MAX_FILAS]]}


def _explicar(filas: list[Any], entrada: dict[str, Any]) -> Any:
    busqueda = str(entrada.get("busqueda") or "").strip().casefold()
    halladas = [
        f for f in filas if busqueda and (busqueda in f.codigo.casefold() or busqueda in (f.descripcion or "").casefold())
    ]
    if not halladas:
        return {"error": "No encontré ese producto en la corrida vigente."}
    return [{**_fila(f), "pasos_del_calculo": list(f.explicacion)} for f in halladas[:5]]


async def ejecutar(sesion: AsyncSession, nombre: str, entrada: dict[str, Any]) -> Any:
    """Corre una herramienta en la transacción que recibe. Un nombre desconocido devuelve un error, no una excepción."""
    await sesion.execute(text("SET TRANSACTION READ ONLY"))
    if nombre == "ver_tablero":
        return await indicadores.tablero(sesion)
    if nombre == "ver_ordenes":
        return await _ordenes(sesion)
    if nombre not in ("ver_sugerencias", "explicar_producto"):
        return {"error": f"No existe la herramienta {nombre}."}
    filas = await _filas(sesion)
    if filas is None:
        return _SIN_CALCULO
    return _sugerencias(filas, entrada) if nombre == "ver_sugerencias" else _explicar(filas, entrada)
