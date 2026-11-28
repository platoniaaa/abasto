"""Herramientas de solo lectura de Abastín.

Cada número sale de lo que guardó el motor (`resultado_motor`) o la base: Abastín no calcula, ni siquiera cantidad × costo
(`valor_clp` viene de la consulta). Cada llamada va en su transacción con el contexto de la sesión, así que la RLS aísla la
empresa, y en modo `READ ONLY`, así que la base rechaza cualquier escritura.

Comprador digital (05 RF-ABA-145): `ver_propuestas`, `explicar_linea_propuesta`, `ver_seguimiento` y `preparar_aprobacion`.
`preparar_aprobacion` no aprueba: devuelve la tarjeta con el botón "Dale, aprobar y enviar", que la persona aprieta (o no).

Ficha del proveedor (confianza T3): `ver_faltantes_proveedor` y `proponer_datos_proveedor`. Proponer valida con el mismo
`CambioProveedor` de la ruta y devuelve la tarjeta «Esto voy a guardar»; no escribe (la transacción es de solo lectura).
Guardar es el botón de la persona, que llama `PATCH /proveedores/{id}` con su sesión.

Prueba con el pasado (confianza T5): `ver_prueba_con_el_pasado` devuelve los totales de la simulación de los últimos 3 meses y
los 5 productos con más diferencia. La simulación la corre el motor (`compras.simulacion`) y no escribe en la base.

Lo que habrías ahorrado (confianza T6): `ver_ahorro` devuelve las cuatro partes de `compras.ahorro` (horas, días sin stock
evitados, plata parada y costo de pedir), cada una con su fórmula y lo que falta.

Ahorro medido (spec 2026-11-27): `ver_ahorro_medido` devuelve lo que de verdad cambió desde el primer pedido desde sugerencias,
contra la línea base desde la historia (`compras.ahorro_medido`). Con `ver_ahorro`, son las únicas fuentes de ahorros de Abastín.

Temporadas (spec 2026-11-27-temporadas): `ver_preguntas_temporada` trae, tal cual, las preguntas que dejó el motor en la corrida
vigente (meses fuertes candidatos, sin factor o que las ventas no muestran) y la próxima fecha especial del calendario.
"""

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
    indicadores,
    proveedor_confirma,
    seguimiento,
    servicio,
    simulacion,
)
from abasto_api.compras import proveedores as fichas
from abasto_api.errores import ErrorAbasto
from abasto_api.esquemas.tipos import ZONA_SANTIAGO
from abasto_motor.clasificacion import NOMBRE_MES
from abasto_motor.reposicion import TEXTO_MOTIVO

MAX_FILAS: Final = 30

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
        "name": "ver_ordenes",
        "description": "Las órdenes de compra de la empresa con su estado, proveedor y monto.",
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
"""La banda de historia en palabras (confianza T1): Abastín la repite tal cual."""

_SIN_CALCULO: Final = {"error": "Todavía no hay cálculo: faltan datos o la persona no ha calculado."}


def _fila(f: Any) -> dict[str, Any]:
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


_ULTIMA_CARGA_VENTAS: Final = text(
    """
    SELECT nombre_archivo, estado, analisis FROM abasto.carga_previa
     WHERE tipo = 'ventas' AND estado IN ('lista', 'confirmando', 'confirmada') AND analisis->>'aviso_meses' IS NOT NULL
     ORDER BY creado_en DESC, id DESC LIMIT 1
    """
)
_CAMPOS_CARGA: Final = ("desde", "hasta", "meses_archivo", "meses_total", "aviso_meses", "aviso_meses_texto")


async def _carga_ventas(sesion: AsyncSession) -> dict[str, Any]:
    """El aviso de meses que calculó el análisis de la carga (confianza T1): Abastín lo repite, no lo calcula."""
    fila = (await sesion.execute(_ULTIMA_CARGA_VENTAS)).first()
    if fila is None:
        return {"error": "Todavía no hay una planilla de ventas revisada."}
    analisis = fila.analisis or {}
    return {
        "archivo": fila.nombre_archivo,
        "confirmada": fila.estado == "confirmada",
        **{campo: analisis.get(campo) for campo in _CAMPOS_CARGA},
    }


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


def _numero(valor: Any) -> float | None:
    return None if valor is None else float(valor)


def _propuesta(p: comprador.Propuesta, *, con_pasos: bool = False) -> dict[str, Any]:
    return {
        "numero_oc": p.numero,
        "estado": p.estado,
        "proveedor": p.proveedor,
        "sucursal": p.sucursal,
        "monto_total_clp_sin_iva": float(p.monto_total_clp),
        "proveedor_tiene_correo": p.correo_pedidos is not None,
        "lineas": [
            {
                "codigo": x.codigo,
                "descripcion": x.descripcion,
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
    if nombre == "ver_seguimiento":
        return [
            {
                "numero_oc": x.numero,
                "situacion": "atrasada" if x.tipo == "atrasada" else "llega hoy: registra la recepción cuando llegue",
                "proveedor": x.proveedor,
                "fecha_esperada": comprador.texto_fecha(x.fecha_esperada),
                "pendiente": x.pendiente,
                "borrador_de_correo": x.texto,
                "correo_ya_enviado": x.seguimiento_enviado_en is not None,
            }
            for x in await seguimiento.seguimientos(sesion)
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
            if busqueda and (busqueda in x["codigo"].casefold() or busqueda in x["descripcion"].casefold())
        ]
        return halladas or {"error": "Esa OC no tiene ese producto."}
    return {
        "orden_id": str(propuesta.id),
        "numero_oc": propuesta.numero,
        "proveedor": propuesta.proveedor,
        "monto_total_clp_sin_iva": float(propuesta.monto_total_clp),
        "proveedor_tiene_correo": propuesta.correo_pedidos is not None,
        "instruccion": (
            "Muestra la tarjeta: la persona aprueba con el botón «Dale, aprobar y enviar» "
            "(en Gratis, «Dale, aprobar»: no sale sola al proveedor). Tú no apruebas ni envías. "
            "Solo un Administrador puede aprobar."
        ),
    }


HERRAMIENTAS_COMPRADOR: Final = frozenset(
    {"ver_propuestas", "explicar_linea_propuesta", "preparar_aprobacion", "ver_seguimiento"}
)


async def _cupos_alcanzados(sesion: AsyncSession) -> list[dict[str, str]]:
    """Los límites del plan gratis ya alcanzados, con el texto fijo que Abastín repite (Gratis para siempre, 25-11-2026).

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
            "proveedor": p["nombre"],
            "faltantes": [{"campo": f.campo, "importancia": f.importancia, "texto": f.texto} for f in lista],
            "completo_pct": fichas.completo_pct(lista),
            "ayuda_costo_pedir": fichas.TEXTO_COSTO_PEDIR,
        }
    respuestas = entrada.get("respuestas")
    limpias = {k: v for k, v in respuestas.items() if k != "origen"} if isinstance(respuestas, dict) else {}
    base = {"proveedor_id": str(p["id"]), "proveedor": p["nombre"], "revision": int(p["revision"])}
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
    proxima = None if not fechas else f"La próxima fecha especial es {fechas[0]}, en {NOMBRE_MES[meses[fechas[0]] - 1]}."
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
        preguntas = [{"codigo": f.codigo, "descripcion": f.descripcion, "preguntas": list(f.preguntas)} for f in filas]
    return {
        "preguntas": preguntas,
        "texto_proxima_fecha": proxima,
        "como_marcar": "La persona marca los meses o las fechas especiales en que vende más en la tarjeta «Meses fuertes» del "
        "detalle de la sugerencia del producto (en Sugerencias), o en la columna Temporada de la planilla de productos.",
    }


async def ejecutar(sesion: AsyncSession, nombre: str, entrada: dict[str, Any]) -> Any:
    """Corre una herramienta en la transacción que recibe. Un nombre desconocido devuelve un error, no una excepción."""
    await sesion.execute(text("SET TRANSACTION READ ONLY"))
    if nombre in HERRAMIENTAS_PROVEEDOR:
        return await _ficha_proveedor(sesion, nombre, entrada)
    if nombre in HERRAMIENTAS_COMPRADOR:
        return await _comprador(sesion, nombre, entrada)
    if nombre == "ver_tablero":
        return {
            **await indicadores.tablero(sesion),
            "cupos_del_plan_alcanzados": await _cupos_alcanzados(sesion),
            "cargas_esperando_confirmar": await _cargas_esperando(sesion),
        }
    if nombre == "ver_ordenes":
        return await _ordenes(sesion)
    if nombre == "ver_carga_ventas":
        return await _carga_ventas(sesion)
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
    filas = await _filas(sesion)
    if filas is None:
        return _SIN_CALCULO
    return _sugerencias(filas, entrada) if nombre == "ver_sugerencias" else _explicar(filas, entrada)
