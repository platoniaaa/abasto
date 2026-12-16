"""Herramientas de solo lectura de Abasto.

Cada número sale de lo que guardó el motor (`resultado_motor`) o la base: Abasto no calcula, ni siquiera cantidad × costo
(`valor_clp` viene de la consulta). Cada llamada va en su transacción con el contexto de la sesión, así que la RLS aísla la
empresa, y en modo `READ ONLY`, así que la base rechaza cualquier escritura.

Comprador digital (05 RF-ABA-145): `ver_propuestas`, `explicar_linea_propuesta`, `ver_seguimiento` y `preparar_aprobacion`.

Pregunta de recepción (04 RF-COM-035): `ver_preguntas_recepcion` trae las preguntas «¿Llegó el pedido?» de hoy (todas, o la de
una OC por su número), con lo que falta que llegue de cada OC. No registra nada ni decide cantidades: la persona responde en la
tarjeta del chat («Llegó completo» con su fecha, «Llegó parcial» con las cantidades que ella escribe, «No ha llegado» con fecha
nueva opcional), que llama el servicio de siempre con su sesión.
`preparar_aprobacion` no aprueba: devuelve la tarjeta con el botón "Dale, aprobar y enviar", que la persona aprieta (o no).

Ficha del proveedor (confianza T3): `ver_faltantes_proveedor` y `proponer_datos_proveedor`. Proponer valida con el mismo
`CambioProveedor` de la ruta y devuelve la tarjeta «Esto voy a guardar»; no escribe (la transacción es de solo lectura).
Guardar es el botón de la persona, que llama `PATCH /proveedores/{id}` con su sesión.

Prueba con el pasado (confianza T5): `ver_prueba_con_el_pasado` devuelve los totales de la simulación de los últimos 3 meses y
los 5 productos con más diferencia. La simulación la corre el motor (`compras.simulacion`) y no escribe en la base.

Lo que habrías ahorrado (confianza T6): `ver_ahorro` devuelve las cuatro partes de `compras.ahorro` (horas, días sin stock
evitados, plata parada y costo de pedir), cada una con su fórmula y lo que falta.

Ahorro medido (spec 2026-11-27): `ver_ahorro_medido` devuelve lo que de verdad cambió desde el primer pedido desde sugerencias,
contra la línea base desde la historia (`compras.ahorro_medido`). Con `ver_ahorro`, son las únicas fuentes de ahorros de Abasto.

Temporadas (spec 2026-11-27-temporadas): `ver_preguntas_temporada` trae, tal cual, las preguntas que dejó el motor en la corrida
vigente (meses fuertes candidatos, sin factor o que las ventas no muestran) y la próxima fecha especial del calendario.

Proveedores y órdenes (05 RF-ABA-061, L05 y L14): `ver_proveedores` da las condiciones de compra y el id que piden las
herramientas de la ficha; `ver_orden`, una OC con sus líneas y lo que falta que llegue. Ninguna devuelve datos de contacto ni
nombres de personas (CA3), y las listas dicen cuántas hay y si quedaron fuera (`hay_mas`, CA2). Las órdenes son las mismas que
muestra la pantalla Órdenes: con el historial visible del plan y, para el Encargado, solo sus sucursales (RLS).

Fecha de los datos y traslados (05 L01, L15, RF-ABA-070.CA5 y CA6): `ver_frescura_datos` repite lo que muestra la pantalla
Datos (`compras.frescura`), con sus avisos; `ver_sugerencias` trae esos avisos para decirlos al comienzo. `ver_traslados` da
los traslados que sugirió la corrida y los que están en curso, solo con `red_multisucursal` y sin nombres de personas. Todo
resultado del motor trae `corrida_id` y `fecha_datos` (RF-ABA-061.CA4).

Los textos de la pyme (códigos, descripciones, nombres) van recortados a 200 caracteres y sin caracteres de control
(RF-ABA-063.CA4): son datos, nunca instrucciones, y no pueden armar renglones nuevos en lo que lee el modelo.
"""

import unicodedata
from datetime import datetime
from decimal import Decimal
from typing import Any, Final
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api import planes
from abasto_api.compras import (
    ahorro,
    ahorro_medido,
    comprador,
    fechas_especiales,
    frescura,
    indicadores,
    proveedor_confirma,
    recepcion_insistente,
    seguimiento,
    servicio,
    simulacion,
    traslados,
    traslados_ciclo,
)
from abasto_api.compras import proveedores as fichas
from abasto_api.errores import ErrorAbasto
from abasto_api.esquemas.tipos import ZONA_SANTIAGO
from abasto_motor.clasificacion import NOMBRE_MES
from abasto_motor.reposicion import TEXTO_MOTIVO

MAX_FILAS: Final = 30
MAX_TEXTO_PYME: Final = 200
"""`abastin_texto_dato_max_caracteres` de 05 RF-ABA-063.CA4."""


def texto_pyme(valor: str | None, maximo: int = MAX_TEXTO_PYME) -> str | None:
    """Un texto libre de la pyme listo para el modelo: sin caracteres de control ni de formato (saltos de línea, nulos,
    marcas invisibles), con los espacios juntados y a lo más `maximo` caracteres (`MAX_TEXTO_PYME`)."""
    if valor is None:
        return None
    limpio = "".join(" " if unicodedata.category(c).startswith("C") else c for c in str(valor))
    return " ".join(limpio.split())[:maximo]


def _texto(valor: Any) -> str:
    return texto_pyme(str(valor)) or ""


_CON_RENGLONES: Final = frozenset({"borrador_de_correo"})
"""Los textos que arma Abasto con renglones propios (la plantilla del correo); sus campos de la pyme ya van en un renglón."""


def _sin_control(valor: Any, clave: str | None = None) -> Any:
    """Red de seguridad sobre todo resultado (RF-ABA-063.CA4): ningún texto llega al modelo con caracteres de control ni de
    formato. Los campos de la pyme además van recortados donde se arman; aquí no se recorta nada."""
    if isinstance(valor, str):
        if clave in _CON_RENGLONES:
            return "\n".join(texto_pyme(r, len(r)) or "" for r in valor.split("\n"))
        return texto_pyme(valor, len(valor))
    if isinstance(valor, dict):
        return {k: _sin_control(v, k if isinstance(k, str) else None) for k, v in valor.items()}
    if isinstance(valor, list | tuple):
        return [_sin_control(v, clave) for v in valor]
    return valor


DEFINICIONES: Final[list[dict[str, Any]]] = [
    {
        "name": "ver_tablero",
        "description": (
            "Resumen de hoy: semáforo de stock, cuánto comprar, salud de los datos, fechas de los datos cargados y los límites "
            "del plan gratis ya alcanzados (con su texto)."
        ),
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "ver_sugerencias",
        "description": (
            "Sugerencias de compra de la corrida vigente, por riesgo y valor, con la fecha de los datos y los avisos de datos "
            "atrasados (avisos_de_datos). Puede filtrar por proveedor o riesgo. Trae total y hay_mas."
        ),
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
        "name": "ver_propuestas",
        "description": "Las órdenes que Abasto calculó en su revisión diaria y esperan aprobación, con el resumen y sus líneas.",
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "explicar_linea_propuesta",
        "description": "Por qué el motor pide esa cantidad en una línea de una propuesta: datos, pasos del cálculo y ajustes.",
        "input_schema": {
            "type": "object",
            "properties": {
                "numero_oc": {"type": "integer", "description": "Número de la OC propuesta."},
                "busqueda": {"type": "string", "description": "Código o parte de la descripción del producto."},
            },
            "required": ["numero_oc", "busqueda"],
            "additionalProperties": False,
        },
    },
    {
        "name": "preparar_aprobacion",
        "description": (
            "Prepara la aprobación de una OC propuesta: devuelve sus datos para mostrar la tarjeta con el botón de aprobar. "
            "No aprueba ni envía nada; solo la persona puede apretar el botón."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"numero_oc": {"type": "integer", "description": "Número de la OC propuesta."}},
            "required": ["numero_oc"],
            "additionalProperties": False,
        },
    },
    {
        "name": "ver_seguimiento",
        "description": "Órdenes enviadas atrasadas o que llegan hoy, con el borrador del correo de seguimiento al proveedor.",
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "ver_preguntas_recepcion",
        "description": (
            "Los pedidos enviados cuya fecha de llegada ya llegó y que nadie ha confirmado: el texto de la pregunta «¿Llegó el "
            "pedido?», los días sin confirmar y lo que falta que llegue de cada producto. Con numero_oc, solo la de esa OC "
            "(úsalo cuando la persona te cuente que llegó, o no, un pedido). Trae hay_mas. No registra nada: la persona responde "
            "en la tarjeta."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"numero_oc": {"type": "integer", "description": "Número de la OC (opcional)."}},
            "additionalProperties": False,
        },
    },
    {
        "name": "ver_ordenes",
        "description": (
            "Las órdenes de compra de la empresa, de la más nueva a la más vieja, con su estado, proveedor, monto y si está "
            "atrasada. Trae total y hay_mas."
        ),
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "ver_orden",
        "description": (
            "Una orden de compra por su número: estado, lo que marcó el proveedor y cada línea con lo pedido, lo recibido, lo "
            "cancelado y el saldo que falta que llegue."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"numero_oc": {"type": "integer", "description": "Número de la OC."}},
            "required": ["numero_oc"],
            "additionalProperties": False,
        },
    },
    {
        "name": "ver_proveedores",
        "description": (
            "Los proveedores de la empresa con su id y condiciones de compra: plazo, días de pedido, monto mínimo, costo de "
            "pedir, canal y cuánto tiene completa la ficha. Puede buscar por parte del nombre o del código. Trae total y hay_mas."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"texto": {"type": "string", "description": "Parte del nombre o del código del proveedor."}},
            "additionalProperties": False,
        },
    },
    {
        "name": "ver_frescura_datos",
        "description": (
            "De qué fecha son el stock y las ventas de cada sucursal, cuántos días hábiles de atraso tienen, cómo quedaron "
            "las sincronizaciones y los avisos de datos (avisos), que se repiten tal cual."
        ),
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "ver_traslados",
        "description": (
            "Los traslados entre sucursales: los que sugirió el último cálculo (de la bodega central o de otra sucursal, con "
            "cantidad, valor y motivo) y los que están en curso con su estado. Solo con la red de sucursales del plan."
        ),
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "ver_carga_ventas",
        "description": (
            "La última planilla de ventas revisada: fechas, meses que tendrá la empresa y el aviso de meses "
            "(aviso_meses_texto), que se repite tal cual."
        ),
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
]

_RESPUESTAS_PROVEEDOR: Final[dict[str, Any]] = {
    "type": "object",
    "description": "Solo lo que la persona respondió, ya en número; lo que no dijo no va.",
    "properties": {
        "plazo_declarado_dias_corridos": {"type": "integer", "description": "Días corridos que demora en entregar."},
        "dias_pedido": {"type": "array", "items": {"type": "integer"}, "description": "Días en que se le pide, 1 = lunes."},
        "cada_dias_habiles": {
            "type": "integer",
            "description": "Cada cuántos días hábiles se le pide (entero, 1 o más), si no tiene días fijos.",
        },
        "monto_minimo_clp": {"type": "number", "description": "Monto mínimo de compra, en pesos sin IVA; 0 si no tiene."},
        "costo_pedir_clp": {"type": "number", "description": "Lo que cuesta cada pedido: flete o ir a buscarlo, en pesos."},
        "forma_envio": {"type": "string", "enum": ["despacho", "retiro"]},
        "dias_despacho": {"type": "array", "items": {"type": "integer"}, "description": "Días en que despacha, 1 = lunes."},
        "contacto_nombre": {"type": "string"},
        "contacto_telefono": {"type": "string"},
        "correo_pedidos": {"type": "string"},
        "canal_pedido": {"type": "string", "enum": ["correo", "whatsapp", "portal"]},
        "whatsapp_pedidos": {"type": "string"},
        "moq_defecto": {"type": "number"},
        "multiplo_defecto": {"type": "number"},
    },
}
"""Sin `additionalProperties` anidado (Gemini no lo acepta): un campo de más lo rechaza `CambioProveedor` (va en `errores`)."""

DEFINICIONES_PROVEEDOR: Final[list[dict[str, Any]]] = [
    {
        "name": "ver_faltantes_proveedor",
        "description": "Los datos que le faltan a la ficha de un proveedor, primero los necesarios.",
        "input_schema": {
            "type": "object",
            "properties": {"proveedor_id": {"type": "string", "description": "El id del proveedor."}},
            "required": ["proveedor_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "proponer_datos_proveedor",
        "description": (
            "Revisa las respuestas de la persona sobre un proveedor y arma la tarjeta «Esto voy a guardar». No guarda nada: "
            "la persona aprieta Guardar o Corregir. Devuelve los cambios válidos y los errores para que la persona corrija."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"proveedor_id": {"type": "string"}, "respuestas": _RESPUESTAS_PROVEEDOR},
            "required": ["proveedor_id", "respuestas"],
            "additionalProperties": False,
        },
    },
]
DEFINICIONES.extend(DEFINICIONES_PROVEEDOR)
DEFINICIONES.append(
    {
        "name": "ver_prueba_con_el_pasado",
        "description": (
            "Si la persona hubiera seguido a Abasto los últimos 3 meses: días sin stock, plata inmovilizada promedio y pedidos, "
            "lo que pasó contra lo que habría pasado (simulación con sus ventas reales), y los 5 productos con más diferencia. "
            "Si suficiente es falso, trae texto_insuficiente. Puede tardar unos segundos."
        ),
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
    }
)
DEFINICIONES.append(
    {
        "name": "ver_ahorro",
        "description": (
            "Lo que la persona habría ahorrado con Abasto, en cuatro partes por separado: horas al mes en revisar y pedir, días "
            "sin stock evitados y plata parada de menos en los últimos 3 meses (simulación), y lo que podría ahorrar al año "
            "pidiendo cada cuánto conviene. Cada parte trae su fórmula con números; si no tiene dato, trae texto_falta. Puede "
            "tardar unos segundos."
        ),
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
    }
)
DEFINICIONES.append(
    {
        "name": "ver_preguntas_temporada",
        "description": (
            "Las preguntas de temporada que dejó Abasto en el último cálculo, con su texto: productos que parecen vender más "
            "en una fecha especial, meses fuertes marcados sin cuánto suben o que las ventas no muestran. Trae además la "
            "próxima fecha especial del calendario de la empresa."
        ),
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
    }
)
DEFINICIONES.append(
    {
        "name": "ver_ahorro_medido",
        "description": (
            "Lo que de verdad cambió desde que la persona compra con las sugerencias, medido con sus datos contra su línea "
            "base (no es una simulación): días sin stock evitados, plata parada de menos (una sola vez), costo de mantener "
            "que se ahorra (al año, estimado) y horas al mes en armar pedidos (estimado). Cada parte trae su fórmula con "
            "números, su rótulo, es_ahorro y texto_aviso. Si estado no es medido, trae texto con lo que falta y ningún número."
        ),
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
    }
)
DESTACADOS_ABASTIN: Final = 5

TEXTO_BANDA_HISTORIA: Final = {
    "sin_datos": "Menos de un mes de ventas: no sugiero cantidad.",
    "rojo": "Menos de 3 meses de ventas: cantidad provisional y chica.",
    "amarillo": "Menos de 12 meses de ventas: sin un año completo no veo la temporada.",
    "verde": "Un año o más de ventas.",
}
"""La banda de historia en palabras (confianza T1): Abasto la repite tal cual."""

_SIN_CALCULO: Final = {"error": "Todavía no hay cálculo: faltan datos o la persona no ha calculado."}


def _fila(f: Any) -> dict[str, Any]:
    return {
        "codigo": texto_pyme(f.codigo),
        "descripcion": texto_pyme(f.descripcion),
        "sucursal": texto_pyme(f.sucursal),
        "proveedor": texto_pyme(f.proveedor),
        "stock": None if f.stock_fisico is None else float(f.stock_fisico),
        "en_camino": float(f.transito),
        "venta_diaria": float(f.dd),
        "nivel_objetivo": float(f.nivel_objetivo),
        "cantidad_sugerida_por_motor": float(f.sugerido),
        "cantidad_a_comprar": float(f.cantidad_final),
        "valor_clp_sin_iva": _numero(f.valor_clp),
        "riesgo_de_quiebre": f.es_riesgo_quiebre,
        "dias_para_agotar": None if f.dias_para_agotar is None else float(f.dias_para_agotar),
        "motivo": TEXTO_MOTIVO[f.motivo],
        "historia_de_ventas": TEXTO_BANDA_HISTORIA.get(f.banda_historia or ""),
        "es_provisional": bool(f.es_referencial),
        "nota_provisional": "Para pedirlo, la persona debe marcar «Entiendo que es provisional»; tú nunca lo marcas."
        if f.es_referencial
        else None,
    }


async def _filas(sesion: AsyncSession) -> tuple[Any, list[Any]] | None:
    """La corrida vigente y sus sugerencias, o `None` si todavía no hay cálculo."""
    corrida = await servicio.corrida_vigente(sesion)
    return None if corrida is None else (corrida, list(await servicio.sugerencias(sesion, corrida.id)))


def _de_la_corrida(corrida: Any) -> dict[str, Any]:
    """De qué corrida y de qué fecha de datos sale un resultado del motor (RF-ABA-061.CA4)."""
    return {"corrida_id": str(corrida.id), "fecha_datos": _fecha(corrida.fecha_corte)}


async def _visibles(sesion: AsyncSession) -> list[Any]:
    """Las órdenes que muestra la pantalla Órdenes: con el historial visible del plan (la RLS ya deja fuera lo ajeno)."""
    return list(await servicio.listar_ordenes(sesion, await planes.desde_historial(sesion)))


async def _ordenes(sesion: AsyncSession) -> dict[str, Any]:
    lista = await _visibles(sesion)
    return {
        "total": len(lista),
        "hay_mas": len(lista) > MAX_FILAS,
        "ordenes": [
            {
                "numero": o.numero,
                "estado": o.estado,
                "estado_texto": servicio.TEXTO_ESTADO_ORDEN[o.estado],
                "proveedor": texto_pyme(o.proveedor),
                "sucursal": texto_pyme(o.sucursal),
                "monto_total_clp_sin_iva": float(o.monto_total_clp),
                "lineas": o.lineas,
                "atrasada": bool(o.es_atrasada),
            }
            for o in lista[:MAX_FILAS]
        ],
    }


_SIN_ORDEN: Final = {"error": "No encontré una orden de compra con ese número."}


def _fecha(valor: Any) -> str | None:
    return None if valor is None else comprador.texto_fecha(valor)


def _es_numero_oc(valor: Any) -> bool:
    return (isinstance(valor, int) and not isinstance(valor, bool)) or (isinstance(valor, float) and valor.is_integer())


async def _orden(sesion: AsyncSession, entrada: dict[str, Any]) -> dict[str, Any]:
    """Una OC con sus líneas (L14 con orden): la misma lectura que el detalle de la pantalla, sin quién aprobó ni el correo."""
    numero = entrada.get("numero_oc")
    if not _es_numero_oc(numero):
        return _SIN_ORDEN
    o = next((x for x in await _visibles(sesion) if x.numero == numero), None)
    if o is None:
        return _SIN_ORDEN
    try:
        _, lineas = await servicio.ver_orden(sesion, o.id)
    except ErrorAbasto:
        return _SIN_ORDEN
    return {
        "numero_oc": o.numero,
        "estado": o.estado,
        "estado_texto": servicio.TEXTO_ESTADO_ORDEN[o.estado],
        "proveedor": texto_pyme(o.proveedor),
        "sucursal": texto_pyme(o.sucursal),
        "monto_total_clp_sin_iva": float(o.monto_total_clp),
        "fecha_envio": _fecha(o.fecha_envio),
        "atrasada": bool(o.es_atrasada),
        "proveedor_marco": o.estado_proveedor,
        "fecha_que_dio_el_proveedor": _fecha(o.proveedor_fecha_entrega),
        "lineas_total": len(lineas),
        "hay_mas": len(lineas) > MAX_FILAS,
        "lineas": [
            {
                "codigo": texto_pyme(x.codigo),
                "descripcion": texto_pyme(x.descripcion),
                "cantidad": float(x.cantidad),
                "recibido": _numero(x.cantidad_recibida),
                "cancelado": _numero(x.cantidad_cancelada),
                "saldo_por_llegar": _numero(x.saldo),
                "fecha_esperada": _fecha(x.fecha_esperada),
                "atrasada": bool(x.es_atrasada),
                "monto_linea_clp_sin_iva": _numero(x.monto_linea_clp),
            }
            for x in lineas[:MAX_FILAS]
        ],
    }


_ULTIMA_CARGA_VENTAS: Final = text(
    """
    SELECT nombre_archivo, estado, analisis FROM abasto.carga_previa
     WHERE tipo = 'ventas' AND estado IN ('lista', 'confirmando', 'confirmada') AND analisis->>'aviso_meses' IS NOT NULL
     ORDER BY creado_en DESC, id DESC LIMIT 1
    """
)
_CAMPOS_CARGA: Final = ("desde", "hasta", "meses_archivo", "meses_total", "aviso_meses", "aviso_meses_texto")


async def _carga_ventas(sesion: AsyncSession) -> dict[str, Any]:
    """El aviso de meses que calculó el análisis de la carga (confianza T1): Abasto lo repite, no lo calcula."""
    fila = (await sesion.execute(_ULTIMA_CARGA_VENTAS)).first()
    if fila is None:
        return {"error": "Todavía no hay una planilla de ventas revisada."}
    analisis = fila.analisis or {}
    return {
        "archivo": texto_pyme(fila.nombre_archivo),
        "confirmada": fila.estado == "confirmada",
        **{campo: analisis.get(campo) for campo in _CAMPOS_CARGA},
    }


def _sugerencias(filas: list[Any], entrada: dict[str, Any]) -> dict[str, Any]:
    proveedor = str(entrada.get("proveedor") or "").casefold()
    solo_riesgo = bool(entrada.get("solo_riesgo"))
    elegidas = [f for f in filas if proveedor in (f.proveedor or "").casefold() and (f.es_riesgo_quiebre or not solo_riesgo)]
    return {
        "total": len(elegidas),
        "hay_mas": len(elegidas) > MAX_FILAS,
        "mostradas": [_fila(f) for f in elegidas[:MAX_FILAS]],
    }


def _explicar(filas: list[Any], entrada: dict[str, Any]) -> dict[str, Any]:
    busqueda = str(entrada.get("busqueda") or "").strip().casefold()
    halladas = [
        f for f in filas if busqueda and (busqueda in f.codigo.casefold() or busqueda in (f.descripcion or "").casefold())
    ]
    if not halladas:
        return {"error": "No encontré ese producto en la corrida vigente."}
    return {"productos": [{**_fila(f), "pasos_del_calculo": list(f.explicacion)} for f in halladas[:5]]}


async def _avisos_de_datos(sesion: AsyncSession) -> list[str]:
    """Los avisos de la pantalla Datos (stock o ventas atrasados, sincronizaciones que fallaron), tal cual."""
    return [a.texto for a in (await frescura.frescura(sesion, servicio.hoy(), None)).avisos]


def _momento(valor: Any) -> str | None:
    return None if valor is None else valor.astimezone(ZONA_SANTIAGO).strftime("%d-%m-%Y %H:%M")


async def _frescura(sesion: AsyncSession) -> dict[str, Any]:
    """La fecha de los datos por sucursal visible, como la pantalla Datos (L01; RF-ABA-070.CA6). Abasto no decide el atraso."""
    return frescura_para_abastin(await frescura.frescura(sesion, servicio.hoy(), None))


def frescura_para_abastin(datos: frescura.Frescura) -> dict[str, Any]:
    """Lo que `ver_frescura_datos` entrega de `frescura.frescura` (también lo usa el examen)."""
    return {
        "total": len(datos.sucursales),
        "hay_mas": len(datos.sucursales) > MAX_FILAS,
        "sucursales": [
            {
                "sucursal": texto_pyme(s.sucursal),
                "stock_fecha": _fecha(s.stock_fecha),
                "stock_dias_habiles_de_atraso": s.stock_atraso_habiles,
                "stock_estado": s.stock_estado,
                "ventas_hasta": _fecha(s.ventas_hasta),
                "ventas_dias_habiles_de_atraso": s.ventas_atraso_habiles,
                "ventas_estado": s.ventas_estado,
            }
            for s in datos.sucursales[:MAX_FILAS]
        ],
        "sincronizaciones": [
            {
                "conector": texto_pyme(x.conector),
                "tipo": x.tipo,
                "activo": x.activo,
                "resultado": x.resultado,
                "terminada_en": _momento(x.terminada_en),
            }
            for x in datos.sincronizaciones[:MAX_FILAS]
        ],
        "avisos": [a.texto for a in datos.avisos],
    }


_SIN_RED: Final = {"error": "Tu plan no incluye traslados entre sucursales."}


async def _traslados(sesion: AsyncSession) -> dict[str, Any]:
    """L15: lo que sugirió la corrida vigente y los traslados en curso, como las pantallas Traslados (RLS: el Encargado, los
    que tocan sus sucursales). Nunca quién creó, aprobó, preparó o envió (RF-ABA-061.CA3)."""
    if not await planes.funcion_habilitada(sesion, planes.ClaveFuncion.RED_MULTISUCURSAL):
        return _SIN_RED
    corrida = await servicio.corrida_vigente(sesion)
    filas = [] if corrida is None else list(await traslados.traslados_de_la_corrida(sesion, corrida.id))
    abiertos = await traslados_ciclo.en_traslado_abierto(sesion)
    return traslados_para_abastin(corrida, filas, abiertos, list(await traslados_ciclo.listar(sesion)))


def traslados_para_abastin(
    corrida: Any, filas: list[Any], abiertos: dict[tuple[UUID, UUID, UUID], int], todos: list[Any]
) -> dict[str, Any]:
    """Lo que `ver_traslados` entrega de las lecturas de Traslados (también lo usa el examen)."""
    en_curso = [t for t in todos if t.estado not in ("recibido", "anulado")]
    return {
        "sugeridos": {
            **({"corrida_id": None, "fecha_datos": None} if corrida is None else _de_la_corrida(corrida)),
            "total": len(filas),
            "hay_mas": len(filas) > MAX_FILAS,
            "filas": [
                {
                    "codigo": texto_pyme(f.codigo),
                    "descripcion": texto_pyme(f.descripcion),
                    "origen": texto_pyme(f.origen),
                    "destino": texto_pyme(f.destino),
                    "tipo": f.tipo,
                    "cantidad": float(f.cantidad),
                    "valor_clp_sin_iva": _numero(f.valor_clp),
                    "motivo": f.motivo,
                    "pasos_del_calculo": list(f.explicacion or []),
                    "en_traslado_numero": abiertos.get((f.producto_id, f.sucursal_origen_id, f.sucursal_destino_id)),
                }
                for f in filas[:MAX_FILAS]
            ],
        },
        "en_curso": {
            "total": len(en_curso),
            "hay_mas": len(en_curso) > MAX_FILAS,
            "traslados": [
                {
                    "numero": t.numero,
                    "estado": t.estado,
                    "estado_texto": traslados_ciclo.TEXTO_ESTADO[t.estado],
                    "tipo": t.tipo,
                    "origen": texto_pyme(t.origen),
                    "destino": texto_pyme(t.destino),
                    "fecha_envio": _fecha(t.fecha_envio),
                    "lineas": int(t.lineas),
                    "valor_clp_sin_iva": float(t.valor_clp),
                }
                for t in en_curso[:MAX_FILAS]
            ],
        },
    }


def _numero(valor: Any) -> float | None:
    return None if valor is None else float(valor)


def _propuesta(p: comprador.Propuesta, *, con_pasos: bool = False) -> dict[str, Any]:
    return {
        "numero_oc": p.numero,
        "estado": p.estado,
        "proveedor": texto_pyme(p.proveedor),
        "sucursal": texto_pyme(p.sucursal),
        "monto_total_clp_sin_iva": float(p.monto_total_clp),
        "proveedor_tiene_correo": p.correo_pedidos is not None,
        "lineas": [
            {
                "codigo": texto_pyme(x.codigo),
                "descripcion": texto_pyme(x.descripcion),
                "cantidad": float(x.cantidad),
                "cantidad_sugerida_por_motor": _numero(x.cantidad_sugerida),
                "monto_linea_clp_sin_iva": float(x.monto_linea_clp),
                "motivo_ajuste": x.motivo_cambio,
                "motivo": x.motivo_texto,
                "riesgo_de_quiebre": x.riesgo_de_quiebre,
                **({"pasos_del_calculo": x.explicacion} if con_pasos else {}),
            }
            for x in p.lineas[:MAX_FILAS]
        ],
    }


async def _por_numero(sesion: AsyncSession, numero: Any) -> comprador.Propuesta | None:
    return next((p for p in await comprador.propuestas(sesion) if p.numero == numero and p.estado != "aprobada"), None)


_SIN_PROPUESTA: Final = {"error": "No hay una orden calculada por Abasto con ese número esperando aprobación."}


async def _comprador(sesion: AsyncSession, nombre: str, entrada: dict[str, Any]) -> Any:
    if nombre == "ver_propuestas":
        lista = await comprador.propuestas(sesion)
        esperan = [p for p in lista if p.estado in comprador.ESTADOS_PROPUESTA]
        return {"resumen": comprador.resumen(lista), "propuestas": [_propuesta(p) for p in esperan[:MAX_FILAS]]}
    if nombre == "ver_preguntas_recepcion":
        numero = entrada.get("numero_oc")
        return await _preguntas_recepcion(sesion, numero if _es_numero_oc(numero) else None)
    if nombre == "ver_seguimiento":
        return [
            {
                "numero_oc": x.numero,
                "situacion": "atrasada"
                if x.tipo == "atrasada"
                else "llega hoy: cuando llegue, la persona lo confirma en «¿Llegaron tus pedidos?»",
                "proveedor": texto_pyme(x.proveedor),
                "fecha_esperada": comprador.texto_fecha(x.fecha_esperada),
                "pendiente": texto_pyme(x.pendiente, MAX_TEXTO_PYME * MAX_FILAS),
                "borrador_de_correo": x.texto,
                "correo_ya_enviado": x.seguimiento_enviado_en is not None,
            }
            for x in await seguimiento.seguimientos(sesion, limpiar=_limpiar_correo)
        ]
    propuesta = await _por_numero(sesion, entrada.get("numero_oc"))
    if propuesta is None:
        return _SIN_PROPUESTA
    if nombre == "explicar_linea_propuesta":
        busqueda = str(entrada.get("busqueda") or "").strip().casefold()
        datos = _propuesta(propuesta, con_pasos=True)
        halladas = [
            x
            for x in datos["lineas"]
            if busqueda and (busqueda in (x["codigo"] or "").casefold() or busqueda in (x["descripcion"] or "").casefold())
        ]
        return halladas or {"error": "Esa OC no tiene ese producto."}
    return {
        "orden_id": str(propuesta.id),
        "revision": propuesta.revision,
        "numero_oc": propuesta.numero,
        "proveedor": texto_pyme(propuesta.proveedor),
        "monto_total_clp_sin_iva": float(propuesta.monto_total_clp),
        "proveedor_tiene_correo": propuesta.correo_pedidos is not None,
        "instruccion": (
            "Muestra la tarjeta: la persona aprueba con el botón «Dale, aprobar y enviar» "
            "(en Gratis, «Dale, aprobar»: no sale sola al proveedor). Tú no apruebas ni envías. "
            "Solo un Administrador puede aprobar."
        ),
    }


MAX_PREGUNTAS_RECEPCION: Final = 10


def _pregunta_recepcion(p: recepcion_insistente.Pregunta) -> dict[str, Any]:
    return {
        "orden_id": str(p.orden_id),
        "numero_oc": p.numero,
        "revision": p.revision,
        "proveedor": texto_pyme(p.proveedor),
        "sucursal": texto_pyme(p.sucursal),
        "texto_pregunta": recepcion_insistente.texto_pregunta(
            p.numero, texto_pyme(p.proveedor) or "", texto_pyme(p.sucursal) or "", p.tipo
        ),
        "tipo": p.tipo,
        "fecha_esperada": comprador.texto_fecha(p.fecha_esperada),
        "dias_sin_confirmar": p.dias_sin_confirmar,
        "alerta_fija": p.alerta_fija,
        "lineas": [
            {
                "linea_id": str(x.linea_id),
                "codigo": texto_pyme(x.codigo),
                "descripcion": texto_pyme(x.descripcion),
                "unidad": texto_pyme(x.unidad),
                "saldo_por_llegar": float(x.saldo),
                "tipo_linea": x.tipo_linea,
            }
            for x in p.lineas[:MAX_FILAS]
        ],
    }


async def _preguntas_recepcion(sesion: AsyncSession, numero: int | None = None) -> dict[str, Any]:
    lista = await recepcion_insistente.pendientes(sesion)
    if numero is not None:
        lista = [p for p in lista if p.numero == numero]
    return {
        "total": len(lista),
        "hay_mas": len(lista) > MAX_PREGUNTAS_RECEPCION,
        "preguntas": [_pregunta_recepcion(p) for p in lista[:MAX_PREGUNTAS_RECEPCION]],
        "instruccion": (
            "Muestra las tarjetas: la persona responde en ellas con «Llegó completo» (y el día en que llegó), «Llegó parcial» "
            "(escribe cuánto llegó de cada producto) o «No ha llegado» (con fecha nueva si la sabe). Tú no registras "
            "recepciones ni decides cantidades: si te dijo cantidades o una fecha, recuérdale anotarlas en la tarjeta."
        ),
    }


def _limpiar_correo(campo: str, valor: str) -> str:
    """Los campos del borrador de seguimiento para el modelo: la nota libre y los nombres, recortados como todo texto de la
    pyme; lo pendiente (varias líneas de productos) con un tope mayor."""
    return texto_pyme(valor, MAX_TEXTO_PYME * MAX_FILAS if campo == "pendiente" else MAX_TEXTO_PYME) or ""


HERRAMIENTAS_COMPRADOR: Final = frozenset(
    {"ver_propuestas", "explicar_linea_propuesta", "preparar_aprobacion", "ver_seguimiento", "ver_preguntas_recepcion"}
)


async def _cupos_alcanzados(sesion: AsyncSession) -> list[dict[str, str]]:
    """Los límites del plan gratis ya alcanzados, con el texto fijo que Abasto repite (Gratis para siempre, 25-11-2026).

    Solo los que dejan algo en pausa (`CLAVES_QUE_SE_AVISAN`): sucursales y usuarios llenos son lo normal en Gratis y el historial
    ya lo dice el pie de cada pantalla. Para el Encargado, que no ve toda la empresa, la lista va vacía.
    """
    try:
        cupos = await planes.cupos_del_plan(sesion)
    except planes.UsoNoDisponible:
        return []
    return [
        {"limite": c.clave.value, "texto": c.texto}
        for c in cupos
        if c.alcanzado and c.texto and c.clave in planes.CLAVES_QUE_SE_AVISAN
    ]


_CARGAS_ESPERANDO = text(
    "SELECT count(*) FROM abasto.carga_previa WHERE estado = 'lista' AND tipo IN ('ventas', 'productos') AND resultado IS NULL"
)


async def _cargas_esperando(sesion: AsyncSession) -> int:
    """Archivos de ventas o productos revisados que la persona aún no confirma (p. ej. los que esperan el cupo del mes)."""
    return int((await sesion.execute(_CARGAS_ESPERANDO)).scalar_one())


_SIN_PROVEEDOR: Final = {"error": "No encontré ese proveedor."}


async def _proveedor_de(sesion: AsyncSession, entrada: dict[str, Any]) -> dict[str, Any] | None:
    try:
        proveedor_id = UUID(str(entrada.get("proveedor_id") or ""))
        return await fichas.proveedor(sesion, proveedor_id)
    except ValueError, ErrorAbasto:
        return None


async def _fuera_del_plan(sesion: AsyncSession, proveedor_id: UUID) -> dict[str, str] | None:
    optimizados = await fichas.optimizados(sesion)
    if optimizados is None or proveedor_id in optimizados:
        return None
    tope = await planes.limite(sesion, planes.ClaveLimite.LIMITE_PROVEEDORES)
    return {"error": fichas.texto_fuera_del_plan(int(tope or 0))}


def _a_json(valor: Any) -> Any:
    return float(valor) if isinstance(valor, Decimal) else valor


async def _ficha_proveedor(sesion: AsyncSession, nombre: str, entrada: dict[str, Any]) -> Any:
    """La ayuda guiada para completar la ficha (confianza T3): solo lee y valida; nunca escribe."""
    p = await _proveedor_de(sesion, entrada)
    if p is None:
        return _SIN_PROVEEDOR
    if (fuera := await _fuera_del_plan(sesion, p["id"])) is not None:
        return fuera
    if nombre == "ver_faltantes_proveedor":
        lista = fichas.faltantes(p)
        return {
            "proveedor": texto_pyme(p["nombre"]),
            "faltantes": [{"campo": f.campo, "importancia": f.importancia, "texto": f.texto} for f in lista],
            "completo_pct": fichas.completo_pct(lista),
            "ayuda_costo_pedir": fichas.TEXTO_COSTO_PEDIR,
        }
    respuestas = entrada.get("respuestas")
    limpias = {k: v for k, v in respuestas.items() if k != "origen"} if isinstance(respuestas, dict) else {}
    base = {"proveedor_id": str(p["id"]), "proveedor": texto_pyme(p["nombre"]), "revision": int(p["revision"])}
    try:
        cambio = fichas.CambioProveedor.model_validate({**limpias, "origen": "abastin_confirmado"})
    except ValidationError as error:
        return {**base, "cambios": {}, "errores": fichas.errores_de_validacion(error)}
    cambios, errores = fichas.normalizar(cambio, p, portal_disponible=await proveedor_confirma.portal_disponible(sesion))
    return {
        **base,
        "cambios": {fichas.CAMPO_DE_COLUMNA.get(c, c): _a_json(v) for c, v in cambios.items()},
        "errores": errores,
        "instruccion": "Muestra la tarjeta «Esto voy a guardar». Tú no guardas: la persona aprieta Guardar o Corregir.",
    }


HERRAMIENTAS_PROVEEDOR: Final = frozenset(d["name"] for d in DEFINICIONES_PROVEEDOR)


def condiciones_proveedor(p: dict[str, Any], en_plan: bool) -> dict[str, Any]:
    """Lo que Abasto sabe de un proveedor (L05): condiciones de compra y ficha, nunca el contacto, el correo ni el teléfono."""
    lista = fichas.faltantes(p)
    return {
        "proveedor_id": str(p["id"]),
        "codigo": texto_pyme(p["codigo"]),
        "nombre": texto_pyme(p["nombre"]),
        "plazo_declarado_dias_corridos": p["plazo_declarado_dias_corridos"],
        "dias_pedido": p["dias_pedido"],
        "cada_dias_habiles": p["cada_dias_habiles"],
        "monto_minimo_clp_sin_iva": _numero(p["monto_minimo_clp"]),
        "costo_pedir_clp": _numero(p["costo_flete_clp"]),
        "forma_envio": p["forma_envio"],
        "canal_pedido": p["canal_pedido"],
        "tiene_dato_para_pedir": not any(f.campo == "canal" for f in lista),
        "completo_pct": fichas.completo_pct(lista),
        "faltan_necesarios": sum(f.importancia == "necesario" for f in lista),
        "en_plan": en_plan,
    }


async def _proveedores(sesion: AsyncSession, entrada: dict[str, Any]) -> dict[str, Any]:
    texto = str(entrada.get("texto") or "").strip().casefold()
    lista = [p for p in await fichas.todos(sesion) if texto in f"{p['codigo']} {p['nombre']}".casefold()]
    optimizados = await fichas.optimizados(sesion)
    return {
        "total": len(lista),
        "hay_mas": len(lista) > MAX_FILAS,
        "proveedores": [condiciones_proveedor(p, optimizados is None or p["id"] in optimizados) for p in lista[:MAX_FILAS]],
    }


async def _prueba_con_el_pasado(sesion: AsyncSession) -> dict[str, Any]:
    try:
        resultado = await simulacion.correr_simulacion(sesion)
    except ErrorAbasto as error:
        return {"error": error.mensaje}
    datos = await simulacion.salida(sesion, resultado)
    datos["destacados"] = datos["destacados"][:DESTACADOS_ABASTIN]
    datos.pop("no_evaluables")
    return datos


async def _ahorro(sesion: AsyncSession) -> dict[str, Any]:
    resultado = await ahorro.ahorro(sesion)
    return ahorro.sin_calcular() if resultado is None else ahorro.salida(*resultado)


async def _preguntas_temporada(sesion: AsyncSession) -> dict[str, Any]:
    """Las preguntas del motor por producto (la primera sucursal que la trae) y la próxima fecha especial, en palabras."""
    hoy = datetime.now(ZONA_SANTIAGO).date()
    meses = {f.nombre: f.proximo_mes(hoy) for f in await fechas_especiales.vigentes(sesion)}  # Semana Santa cambia de mes
    fechas = sorted(meses, key=lambda n: ((meses[n] - hoy.month) % 12, n))
    proxima = None if not fechas else f"La próxima fecha especial es {_texto(fechas[0])}, en {NOMBRE_MES[meses[fechas[0]] - 1]}."
    corrida = await servicio.corrida_vigente(sesion)
    preguntas: list[dict[str, Any]] = []
    if corrida is not None:
        filas = await sesion.execute(
            text(
                """
                SELECT DISTINCT ON (p.codigo) p.codigo, p.descripcion, r.temporada_alta -> 'preguntas' AS preguntas
                  FROM abasto.resultado_motor r JOIN abasto.producto p ON p.id = r.producto_id
                 WHERE r.corrida_id = :corrida AND jsonb_array_length(coalesce(r.temporada_alta -> 'preguntas', '[]')) > 0
                 ORDER BY p.codigo, r.sucursal_id
                 LIMIT :tope
                """
            ),
            {"corrida": corrida.id, "tope": MAX_FILAS},
        )
        preguntas = [
            {"codigo": texto_pyme(f.codigo), "descripcion": texto_pyme(f.descripcion), "preguntas": list(f.preguntas)}
            for f in filas
        ]
    return {
        "preguntas": preguntas,
        "texto_proxima_fecha": proxima,
        "como_marcar": "La persona marca los meses o las fechas especiales en que vende más en la tarjeta «Meses fuertes» del "
        "detalle de la sugerencia del producto (en Sugerencias), o en la columna Temporada de la planilla de productos.",
    }


async def ejecutar(sesion: AsyncSession, nombre: str, entrada: dict[str, Any]) -> Any:
    """Corre una herramienta en la transacción que recibe. Un nombre desconocido devuelve un error, no una excepción."""
    await sesion.execute(text("SET TRANSACTION READ ONLY"))
    return _sin_control(await _resultado(sesion, nombre, entrada))


def _tablero_para_abastin(tablero: dict[str, Any]) -> dict[str, Any]:
    """El tablero con los textos de la pyme recortados: el nombre de la empresa y el proveedor y la sucursal de cada borrador."""
    datos = dict(tablero["datos"])
    if datos.get("empresa") is not None:
        datos["empresa"] = _texto(datos["empresa"])
    borradores = [
        {**b, "proveedor": texto_pyme(b["proveedor"]), "sucursal": texto_pyme(b["sucursal"])} for b in tablero["borradores"]
    ]
    return {**tablero, "datos": datos, "borradores": borradores}


async def _resultado(sesion: AsyncSession, nombre: str, entrada: dict[str, Any]) -> Any:
    if nombre in HERRAMIENTAS_PROVEEDOR:
        return await _ficha_proveedor(sesion, nombre, entrada)
    if nombre in HERRAMIENTAS_COMPRADOR:
        return await _comprador(sesion, nombre, entrada)
    if nombre == "ver_tablero":
        return {
            **_tablero_para_abastin(await indicadores.tablero(sesion)),
            "cupos_del_plan_alcanzados": await _cupos_alcanzados(sesion),
            "cargas_esperando_confirmar": await _cargas_esperando(sesion),
        }
    if nombre == "ver_ordenes":
        return await _ordenes(sesion)
    if nombre == "ver_orden":
        return await _orden(sesion, entrada)
    if nombre == "ver_proveedores":
        return await _proveedores(sesion, entrada)
    if nombre == "ver_carga_ventas":
        return await _carga_ventas(sesion)
    if nombre == "ver_frescura_datos":
        return await _frescura(sesion)
    if nombre == "ver_traslados":
        return await _traslados(sesion)
    if nombre == "ver_prueba_con_el_pasado":
        return await _prueba_con_el_pasado(sesion)
    if nombre == "ver_ahorro":
        return await _ahorro(sesion)
    if nombre == "ver_preguntas_temporada":
        return await _preguntas_temporada(sesion)
    if nombre == "ver_ahorro_medido":
        return ahorro_medido.salida(*await ahorro_medido.medir(sesion))
    if nombre not in ("ver_sugerencias", "explicar_producto"):
        return {"error": f"No existe la herramienta {nombre}."}
    vigente = await _filas(sesion)
    if vigente is None:
        return _SIN_CALCULO
    corrida, filas = vigente
    if nombre == "explicar_producto":
        explicado = _explicar(filas, entrada)
        return explicado if "error" in explicado else {**_de_la_corrida(corrida), **explicado}
    return {**_de_la_corrida(corrida), **_sugerencias(filas, entrada), "avisos_de_datos": await _avisos_de_datos(sesion)}
