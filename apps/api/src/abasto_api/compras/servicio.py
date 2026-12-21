"""Cargas, cálculo y órdenes del prototipo. Todo corre en la transacción de la ruta, con su contexto: la RLS aísla la empresa."""

import json
import re
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Final, Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.bd.adaptador import punto_de_guardado
from abasto_api.compras import fechas_especiales, hilos, motor_entrada, transito, traslados
from abasto_api.compras import productos as productos_temporada
from abasto_api.compras.documentos import LineaDocumento, OrdenDocumento
from abasto_api.compras.lector import dias_de_venta, reparar_texto, ultimo_dia_de_venta
from abasto_api.compras.planillas import DiasPedido, ErrorFila, Lectura, MarcaTemporada, TipoPlanilla, normalizar
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.tipos import ZONA_SANTIAGO
from abasto_api.registros import obtener_registrador
from abasto_api.sucursales.comprobaciones import registrar_comprobacion_de_datos, registrar_comprobacion_de_pendientes
from abasto_motor.motor import calcular as calcular_motor
from abasto_motor.red import numero as numero_motor
from abasto_motor.reposicion import Parametros, dias_de_ventana
from abasto_motor.temporada_alta import leer_meses

_REGISTRO = obtener_registrador("api")

MAX_ERRORES: Final = 200
"""Los errores que se devuelven; el total siempre se informa."""


def _comprobacion(sql: str) -> Callable[[AsyncSession, UUID], Awaitable[bool]]:
    async def comprobar(sesion: AsyncSession, sucursal_id: UUID) -> bool:
        return bool((await sesion.execute(text(sql), {"s": sucursal_id})).scalar())

    return comprobar


registrar_comprobacion_de_datos("venta", _comprobacion("SELECT EXISTS (SELECT 1 FROM abasto.venta WHERE sucursal_id = :s)"))
registrar_comprobacion_de_datos(
    "foto_stock", _comprobacion("SELECT EXISTS (SELECT 1 FROM abasto.foto_stock WHERE sucursal_id = :s)")
)
registrar_comprobacion_de_datos(
    "orden_compra", _comprobacion("SELECT EXISTS (SELECT 1 FROM abasto.orden_compra WHERE sucursal_destino_id = :s)")
)
registrar_comprobacion_de_datos(
    "recepcion", _comprobacion("SELECT EXISTS (SELECT 1 FROM abasto.recepcion WHERE sucursal_id = :s)")
)
registrar_comprobacion_de_datos(
    "comprometido", _comprobacion("SELECT EXISTS (SELECT 1 FROM abasto.comprometido WHERE sucursal_id = :s)")
)


async def _ordenes_pendientes(sesion: AsyncSession, sucursal_id: UUID) -> dict[str, list[str]]:
    """Las OC aprobadas o en camino a la sucursal impiden desactivarla (07 `SUCURSAL_CON_PENDIENTES`): desactivada, la RLS por
    sucursal le oculta la OC al Encargado y nadie puede recibir la mercadería (revisión 12-12-2026 #14)."""
    filas = await sesion.execute(
        text(
            "SELECT numero FROM abasto.orden_compra WHERE sucursal_destino_id = :s "
            "AND estado IN ('aprobada', 'enviada', 'recepcion_parcial') ORDER BY numero"
        ),
        {"s": sucursal_id},
    )
    numeros = [f"OC N° {f.numero}" for f in filas]
    return {"ordenes_compra": numeros} if numeros else {}


registrar_comprobacion_de_pendientes("ordenes_compra", _ordenes_pendientes)


TEXTO_ESTADO_ORDEN: Final = {
    "borrador": "Borrador",
    "por_aprobar": "Por aprobar",
    "aprobada": "Aprobada",
    "enviada": "Enviada",
    "recepcion_parcial": "Recepción parcial",
    "cerrada": "Cerrada",
    "cerrada_con_faltante": "Cerrada con faltante",
    "anulada": "Anulada",
}
"""El estado de 00 §6.1 en palabras, para la pantalla y los documentos."""


def hoy() -> date:
    return datetime.now(ZONA_SANTIAGO).date()


@dataclass
class ResultadoCarga:
    filas_leidas: int
    filas_guardadas: int
    errores: list[ErrorFila]
    columnas_ignoradas: list[str]


async def _productos(sesion: AsyncSession) -> dict[str, UUID]:
    filas = await sesion.execute(text("SELECT id, codigo_normalizado FROM abasto.producto WHERE eliminado_en IS NULL"))
    return {f.codigo_normalizado: f.id for f in filas}


async def _sucursales(sesion: AsyncSession) -> tuple[dict[str, UUID], UUID | None]:
    """Código o nombre normalizado → id, y la primera sucursal activa."""
    filas = (
        await sesion.execute(
            text(
                "SELECT id, codigo, nombre FROM abasto.sucursal WHERE activa AND eliminado_en IS NULL ORDER BY creado_en, codigo"
            )
        )
    ).all()
    mapa: dict[str, UUID] = {}
    for fila in filas:
        mapa[normalizar(fila.nombre)] = fila.id
    for fila in filas:
        mapa[normalizar(fila.codigo)] = fila.id
    return mapa, filas[0].id if filas else None


def buscar_sucursal(mapa: dict[str, UUID], nombre: str) -> tuple[UUID | None, str | None]:
    """(sucursal, nombre corregido). Se busca por el nombre o código tal cual viene (sin mayúsculas, espacios ni tildes). Si no
    está y el nombre parece tener letras mal guardadas («BODEGA DAÃ‘ADOS»), se prueba con el corregido («BODEGA DAÑADOS»): si
    calza, es la sucursal y el segundo valor dice con qué texto; si no, el segundo valor es lo que se propone a la persona."""
    if (encontrada := mapa.get(normalizar(nombre))) is not None:
        return encontrada, None
    reparado = (reparar_texto(nombre) or "").strip() or None
    if reparado is not None and (encontrada := mapa.get(normalizar(reparado))) is not None:
        return encontrada, reparado
    return None, reparado


MAX_AVISOS_SUCURSAL: Final = 10


def _codigo(texto: str) -> str:
    return texto.strip().upper()


def _repetidos(lectura: Lectura, campo: str, columna: str) -> list[ErrorFila]:
    vistos: dict[str, int] = {}
    errores = []
    for numero, fila in lectura.filas:
        valor = fila.get(campo)
        if valor is None:
            continue
        clave = _codigo(valor)
        if clave in vistos:
            errores.append(ErrorFila(numero, columna, f"El código {valor} ya viene en la fila {vistos[clave]}."))
        vistos.setdefault(clave, numero)
    return errores


def _canal_sin_dato(lectura: Lectura) -> list[ErrorFila]:
    """Un canal WhatsApp o portal pide su dato en la misma fila: sin él, la OC aprobada no tendría por dónde salir."""
    dato = {"whatsapp": ("whatsapp", "WhatsApp de pedidos"), "portal": ("portal", "Portal B2B")}
    errores = []
    for numero, fila in lectura.filas:
        canal = fila.get("canal")
        if canal in dato and fila.get(dato[canal][0]) is None:
            errores.append(ErrorFila(numero, dato[canal][1], f"Para pedir por {canal} falta la columna «{dato[canal][1]}»."))
    return errores


async def _guardar_proveedores(sesion: AsyncSession, lectura: Lectura) -> int:
    filas = [f for _, f in lectura.filas]
    await sesion.execute(
        text(
            """
            INSERT INTO abasto.proveedor (codigo, nombre, plazo_declarado_dias_corridos, moq_defecto, multiplo_defecto,
                                          correo_pedidos, canal_pedido, whatsapp_pedidos, portal_url)
            SELECT c, n, p, coalesce(mi, 0), coalesce(mu, 1), co, coalesce(ca, 'correo'), w, po
              FROM unnest(CAST(:codigos AS text[]), CAST(:nombres AS text[]), CAST(:plazos AS integer[]),
                          CAST(:minimos AS numeric[]), CAST(:multiplos AS numeric[]), CAST(:correos AS text[]),
                          CAST(:canales AS text[]), CAST(:whatsapps AS text[]), CAST(:portales AS text[]))
                   AS t(c, n, p, mi, mu, co, ca, w, po)
            ON CONFLICT (empresa_id, codigo) WHERE eliminado_en IS NULL DO UPDATE SET
                nombre = EXCLUDED.nombre,
                plazo_declarado_dias_corridos = EXCLUDED.plazo_declarado_dias_corridos,
                -- Sin la columna o con la celda vacía, el mínimo y el múltiplo quedan como estaban: 0 y 1 son del nuevo.
                moq_defecto = coalesce((CAST(:minimos AS numeric[]))[
                                           array_position(CAST(:codigos AS text[]), EXCLUDED.codigo)], proveedor.moq_defecto),
                multiplo_defecto = coalesce((CAST(:multiplos AS numeric[]))[
                                                array_position(CAST(:codigos AS text[]), EXCLUDED.codigo)],
                                            proveedor.multiplo_defecto),
                -- Una planilla sin la columna no borra el correo que la persona escribió en pantalla.
                correo_pedidos = coalesce(EXCLUDED.correo_pedidos, proveedor.correo_pedidos),
                canal_pedido = CASE WHEN (CAST(:con_canal AS boolean[]))[
                                             array_position(CAST(:codigos AS text[]), EXCLUDED.codigo)]
                                    THEN EXCLUDED.canal_pedido ELSE proveedor.canal_pedido END,
                whatsapp_pedidos = coalesce(EXCLUDED.whatsapp_pedidos, proveedor.whatsapp_pedidos),
                portal_url = coalesce(EXCLUDED.portal_url, proveedor.portal_url)
            """
        ),
        {
            "codigos": [_codigo(f["codigo"]) for f in filas],
            "nombres": [f["nombre"] for f in filas],
            "plazos": [f["plazo"] for f in filas],
            "minimos": [f.get("minimo") for f in filas],
            "multiplos": [f.get("multiplo") for f in filas],
            "correos": [f.get("correo") for f in filas],
            "canales": [f.get("canal") for f in filas],
            "con_canal": [f.get("canal") is not None for f in filas],
            "whatsapps": [f.get("whatsapp") for f in filas],
            "portales": [f.get("portal") for f in filas],
        },
    )
    await _condiciones_de_pedido(sesion, filas)
    await _ficha_desde_planilla(sesion, filas)
    return len(filas)


async def _ficha_desde_planilla(sesion: AsyncSession, filas: list[dict[str, Any]]) -> None:
    """Costo de pedir, contacto, días de despacho, forma de envío (confianza T3) y RUT (bloque 5): sin la columna, queda lo que
    tenía."""
    campos = ("costo_pedir", "contacto", "telefono", "dias_despacho", "forma_envio", "rut")
    con_dato = [f for f in filas if any(f.get(c) is not None for c in campos)]
    if not con_dato:
        return
    await sesion.execute(
        text(
            """
            UPDATE abasto.proveedor p SET
                costo_flete_clp = coalesce(t.costo, p.costo_flete_clp),
                contacto_nombre = coalesce(t.contacto, p.contacto_nombre),
                contacto_telefono = coalesce(t.telefono, p.contacto_telefono),
                dias_despacho = coalesce(CAST(t.despacho AS smallint[]), p.dias_despacho),
                forma_envio = coalesce(t.forma, p.forma_envio),
                rut = coalesce(t.rut, p.rut)
              FROM unnest(CAST(:codigos AS text[]), CAST(:costos AS numeric[]), CAST(:contactos AS text[]),
                          CAST(:telefonos AS text[]), CAST(:despachos AS text[]), CAST(:formas AS text[]),
                          CAST(:ruts AS text[]))
                   AS t(codigo, costo, contacto, telefono, despacho, forma, rut)
             WHERE p.codigo = t.codigo AND p.eliminado_en IS NULL
            """
        ),
        {
            "codigos": [_codigo(f["codigo"]) for f in con_dato],
            "costos": [f.get("costo_pedir") for f in con_dato],
            "contactos": [f.get("contacto") for f in con_dato],
            "telefonos": [f.get("telefono") for f in con_dato],
            "despachos": [_arreglo_pg(f["dias_despacho"]) if f.get("dias_despacho") else None for f in con_dato],
            "formas": [f.get("forma_envio") for f in con_dato],
            "ruts": [f.get("rut") for f in con_dato],
        },
    )


def _arreglo_pg(valores: tuple[int, ...]) -> str:
    return "{" + ",".join(str(v) for v in valores) + "}"


async def _condiciones_de_pedido(sesion: AsyncSession, filas: list[dict[str, Any]]) -> None:
    """Monto mínimo y días de pedido (03 §unidades de compra y calendario): sin la columna, queda lo que tenía."""
    con_dato = [f for f in filas if f.get("monto_minimo") is not None or f.get("dias_pedido") is not None]
    if not con_dato:
        return
    dias: list[DiasPedido | None] = [f.get("dias_pedido") for f in con_dato]
    await sesion.execute(
        text(
            """
            UPDATE abasto.proveedor p SET
                monto_minimo_clp = coalesce(t.monto, p.monto_minimo_clp),
                monto_minimo_respondido = p.monto_minimo_respondido OR t.monto IS NOT NULL,
                dias_pedido = CASE WHEN t.con_dias THEN CAST(t.dias AS smallint[]) ELSE p.dias_pedido END,
                cada_dias_habiles = CASE WHEN t.con_dias THEN t.cada ELSE p.cada_dias_habiles END
              FROM unnest(CAST(:codigos AS text[]), CAST(:montos AS numeric[]), CAST(:con_dias AS boolean[]),
                          CAST(:dias AS text[]), CAST(:cadas AS integer[])) AS t(codigo, monto, con_dias, dias, cada)
             WHERE p.codigo = t.codigo AND p.eliminado_en IS NULL
            """
        ),
        {
            "codigos": [_codigo(f["codigo"]) for f in con_dato],
            "montos": [f.get("monto_minimo") for f in con_dato],
            "con_dias": [d is not None for d in dias],
            "dias": [_arreglo_pg(d.dias) if d is not None and d.dias else None for d in dias],
            "cadas": [d.cada if d is not None else None for d in dias],
        },
    )


async def _cargar_proveedores(sesion: AsyncSession, lectura: Lectura) -> int:
    lectura.errores.extend(_repetidos(lectura, "codigo", "Código proveedor"))
    lectura.errores.extend(_canal_sin_dato(lectura))
    from abasto_api.compras import proveedor_confirma  # noqa: PLC0415 -- proveedor_confirma importa planes

    if not await proveedor_confirma.portal_disponible(sesion):
        lectura.errores.extend(
            ErrorFila(n, "Canal de pedido", proveedor_confirma.TEXTO_PORTAL_NO_DISPONIBLE)
            for n, f in lectura.filas
            if f.get("canal") == "portal"
        )
    return 0 if lectura.errores else await _guardar_proveedores(sesion, lectura)


async def _cargar_productos(sesion: AsyncSession, lectura: Lectura) -> int:
    lectura.errores.extend(_repetidos(lectura, "codigo_producto", "Código producto"))
    filas_prov = await sesion.execute(text("SELECT id, codigo FROM abasto.proveedor WHERE eliminado_en IS NULL"))
    proveedores = {_codigo(f.codigo): f.id for f in filas_prov}
    for numero, fila in lectura.filas:
        codigo = fila.get("proveedor")
        if codigo is not None and _codigo(codigo) not in proveedores:
            lectura.errores.append(
                ErrorFila(numero, "Proveedor", f"El proveedor {codigo} no existe. Sube primero la planilla de proveedores.")
            )
    temporadas = await _leer_temporadas(sesion, lectura)
    if lectura.errores:
        return 0
    filas = [f for _, f in lectura.filas]
    await sesion.execute(
        text(
            """
            INSERT INTO abasto.producto (codigo, descripcion, costo_unitario_clp, unidad_base)
            SELECT * FROM unnest(CAST(:codigos AS text[]), CAST(:descripciones AS text[]), CAST(:costos AS numeric[]),
                                 CAST(:unidades AS text[]))
            ON CONFLICT (empresa_id, codigo) WHERE eliminado_en IS NULL DO UPDATE SET
                descripcion = EXCLUDED.descripcion,
                costo_unitario_clp = EXCLUDED.costo_unitario_clp
            """
        ),
        {
            "codigos": [_codigo(f["codigo_producto"]) for f in filas],
            "descripciones": [f["descripcion"] for f in filas],
            "costos": [f["costo"] for f in filas],
            # Solo vale para los productos nuevos: la de los que ya existen la cambia `_marcas_de_producto` si viene.
            "unidades": [f.get("unidad") or "unidad" for f in filas],
        },
    )
    await _marcas_de_producto(sesion, filas)
    ids = await _productos(sesion)
    await _guardar_temporadas(sesion, {ids[c]: t for c, t in temporadas.items()})
    con_proveedor = [f for f in filas if f.get("proveedor") is not None]
    if con_proveedor:
        await sesion.execute(
            text(
                """
                INSERT INTO abasto.producto_proveedor (producto_id, proveedor_id, moq, multiplo, factor, unidad_compra,
                                                       codigo_proveedor)
                SELECT * FROM unnest(CAST(:productos AS uuid[]), CAST(:proveedores AS uuid[]), CAST(:minimos AS numeric[]),
                                     CAST(:multiplos AS numeric[]), CAST(:factores AS numeric[]), CAST(:unidades AS text[]),
                                     CAST(:codigos_proveedor AS text[]))
                ON CONFLICT (empresa_id, producto_id) WHERE es_principal AND eliminado_en IS NULL DO UPDATE SET
                    proveedor_id = EXCLUDED.proveedor_id, moq = EXCLUDED.moq, multiplo = EXCLUDED.multiplo,
                    -- Sin la columna, la unidad de compra que ya tenía se queda, pero no pasa a otro proveedor (revisión
                    -- 12-12-2026 #23): la caja de 24 del anterior no es la del nuevo.
                    factor = CASE
                        WHEN EXCLUDED.factor IS NOT NULL THEN EXCLUDED.factor
                        WHEN producto_proveedor.proveedor_id = EXCLUDED.proveedor_id THEN producto_proveedor.factor
                    END,
                    unidad_compra = CASE
                        WHEN EXCLUDED.unidad_compra IS NOT NULL THEN EXCLUDED.unidad_compra
                        WHEN producto_proveedor.proveedor_id = EXCLUDED.proveedor_id THEN producto_proveedor.unidad_compra
                    END,
                    -- El código en el proveedor se queda si no viene, pero no pasa a otro proveedor.
                    codigo_proveedor = CASE
                        WHEN EXCLUDED.codigo_proveedor IS NOT NULL THEN EXCLUDED.codigo_proveedor
                        WHEN producto_proveedor.proveedor_id = EXCLUDED.proveedor_id THEN producto_proveedor.codigo_proveedor
                    END
                """
            ),
            {
                "productos": [ids[_codigo(f["codigo_producto"])] for f in con_proveedor],
                "proveedores": [proveedores[_codigo(f["proveedor"])] for f in con_proveedor],
                "minimos": [f.get("minimo") for f in con_proveedor],
                "multiplos": [f.get("multiplo") for f in con_proveedor],
                "factores": [f.get("factor") for f in con_proveedor],
                "unidades": [f.get("unidad_compra") for f in con_proveedor],
                "codigos_proveedor": [f.get("codigo_proveedor") for f in con_proveedor],
            },
        )
    await _codigos_sin_proveedor(sesion, lectura, ids, filas)
    return len(filas)


async def _codigos_sin_proveedor(
    sesion: AsyncSession, lectura: Lectura, ids: dict[str, Any], filas: list[dict[str, Any]]
) -> None:
    """Una fila con «Código en el proveedor» y sin Proveedor completa el código del proveedor principal que el producto ya tiene.

    Si el producto no tiene proveedor, el código no tiene dónde guardarse: se avisa en vez de descartarlo en silencio."""
    solo_codigo = [f for f in filas if f.get("proveedor") is None and f.get("codigo_proveedor") is not None]
    if not solo_codigo:
        return
    guardados = await sesion.execute(
        text(
            """
            UPDATE abasto.producto_proveedor pp SET codigo_proveedor = t.codigo
              FROM unnest(CAST(:productos AS uuid[]), CAST(:codigos AS text[])) AS t(producto_id, codigo)
             WHERE pp.producto_id = t.producto_id AND pp.es_principal AND pp.eliminado_en IS NULL
            RETURNING pp.producto_id
            """
        ),
        {
            "productos": [ids[_codigo(f["codigo_producto"])] for f in solo_codigo],
            "codigos": [f["codigo_proveedor"] for f in solo_codigo],
        },
    )
    puestos = {fila.producto_id for fila in guardados}
    perdidos = [f["codigo_producto"] for f in solo_codigo if ids[_codigo(f["codigo_producto"])] not in puestos]
    if perdidos:
        muestra = ", ".join(str(c) for c in perdidos[:5]) + ("…" if len(perdidos) > 5 else "")
        lectura.avisos.append(
            f"{len(perdidos)} {'producto trae' if len(perdidos) == 1 else 'productos traen'} «Código en el proveedor» pero no "
            f"tienen proveedor (y la fila no trae Proveedor), así que ese código no se guardó: {muestra}."
        )


_MARCAS: tuple[str, ...] = ("unidad", "critico", "estado", "vida_util", "fraccionable")


async def _leer_temporadas(sesion: AsyncSession, lectura: Lectura) -> dict[str, dict[str, Any]]:
    """Código → marca de temporada de las filas con la celda «Temporada» llena; los meses se leen con el calendario de la
    empresa y lo que no se entiende es error de su fila (spec 2026-11-27-temporadas)."""
    con_celda = [(n, f) for n, f in lectura.filas if f.get("temporada") is not None]
    if not con_celda:
        return {}
    calendario = await fechas_especiales.vigentes(sesion)
    salida: dict[str, dict[str, Any]] = {}
    for numero, fila in con_celda:
        marca: MarcaTemporada = fila["temporada"]
        meses: tuple[int, ...] = ()
        nombres: tuple[str, ...] = ()
        factor: float | None = None
        if marca.meses is not None:
            try:
                # Las fechas quedan por nombre: si la empresa las mueve en el calendario, el producto las sigue.
                leida = leer_meses(marca.meses, calendario)
                meses, nombres, factor = leida.meses, leida.fechas, leida.factor
            except ValueError as error:
                texto = str(error)
                lectura.errores.append(
                    ErrorFila(numero, "Temporada", texto[0].upper() + texto[1:] + ". También vale Sí (solo en temporada) o No.")
                )
                continue
        salida[_codigo(fila["codigo_producto"])] = {
            "es_estacional_declarado": marca.estacional,
            "meses_alta": list(meses),
            "fechas_alta": list(nombres),
            "factor_alta_declarado": factor,
        }
    return salida


async def _guardar_temporadas(sesion: AsyncSession, marcas: dict[UUID, dict[str, Any]]) -> None:
    """Aplica la marca de temporada de la planilla y audita cada producto que cambia, con antes y después (02 RF-DAT-011.CA5)."""
    if not marcas:
        return
    actuales = await sesion.execute(
        text(
            "SELECT id, es_estacional_declarado, meses_alta, fechas_alta, factor_alta_declarado FROM abasto.producto"
            " WHERE id = ANY(CAST(:ids AS uuid[]))"
        ),
        {"ids": list(marcas)},
    )
    for actual in actuales.mappings():
        antes, despues = productos_temporada.diferencias(actual, marcas[actual["id"]])
        if not despues:
            continue
        await productos_temporada.guardar_temporada(sesion, actual["id"], marcas[actual["id"]])
        await registrar_auditoria(
            sesion, AccionAuditada.PRODUCTO_TEMPORADA_CAMBIADA, "producto", actual["id"], antes, despues, {"origen": "planilla"}
        )


async def _marcas_de_producto(sesion: AsyncSession, filas: list[dict[str, Any]]) -> None:
    """Unidad, crítico, estado, vida útil y fraccionable (02 T3): sin la columna o con la celda vacía queda lo que tenía."""
    con_dato = [f for f in filas if any(f.get(m) is not None for m in _MARCAS)]
    if not con_dato:
        return
    await sesion.execute(
        text(
            """
            UPDATE abasto.producto p SET
                unidad_base = coalesce(t.unidad, p.unidad_base),
                es_critico = coalesce(t.critico, p.es_critico),
                estado_ciclo_vida = coalesce(t.estado, p.estado_ciclo_vida),
                vida_util_dias_corridos = coalesce(t.vida, p.vida_util_dias_corridos),
                es_fraccionable = coalesce(t.fraccionable, p.es_fraccionable)
              FROM unnest(CAST(:codigos AS text[]), CAST(:criticos AS boolean[]), CAST(:estados AS text[]),
                          CAST(:vidas AS integer[]), CAST(:fraccionables AS boolean[]), CAST(:unidades AS text[]))
                       AS t(codigo, critico, estado, vida, fraccionable, unidad)
             WHERE p.codigo_normalizado = t.codigo AND p.eliminado_en IS NULL
            """
        ),
        {
            "codigos": [_codigo(f["codigo_producto"]) for f in con_dato],
            "criticos": [f.get("critico") for f in con_dato],
            "estados": [f.get("estado") for f in con_dato],
            "vidas": [f.get("vida_util") for f in con_dato],
            "fraccionables": [f.get("fraccionable") for f in con_dato],
            "unidades": [f.get("unidad") for f in con_dato],
        },
    )


async def _ubicacion_de_sucursales(sesion: AsyncSession, resueltas: list[tuple[dict[str, Any], UUID, UUID]]) -> None:
    """Región y comuna de la sucursal desde la planilla de stock (02 RF-DAT-022.CA5): la última fila de cada una manda."""
    ubicaciones: dict[UUID, tuple[str | None, str | None]] = {}
    for fila, _, sucursal in resueltas:
        if fila.get("region") is not None or fila.get("comuna") is not None:
            ubicaciones[sucursal] = (fila.get("region"), fila.get("comuna"))
    if not ubicaciones:
        return
    await sesion.execute(
        text(
            """
            UPDATE abasto.sucursal s SET
                region_codigo = coalesce(t.region, s.region_codigo),
                comuna = coalesce(t.comuna, s.comuna)
              FROM unnest(CAST(:ids AS uuid[]), CAST(:regiones AS text[]), CAST(:comunas AS text[])) AS t(id, region, comuna)
             WHERE s.id = t.id
            """
        ),
        {
            "ids": list(ubicaciones),
            "regiones": [r for r, _ in ubicaciones.values()],
            "comunas": [c for _, c in ubicaciones.values()],
        },
    )


async def _resolver_hechos(sesion: AsyncSession, lectura: Lectura) -> list[tuple[dict[str, Any], UUID, UUID]]:
    """Cada fila con su producto y su sucursal; lo que no se resuelve queda en `errores`."""
    productos = await _productos(sesion)
    sucursales, primera = await _sucursales(sesion)
    resueltas = []
    for numero, fila in lectura.filas:
        codigo = fila.get("codigo_producto")
        producto = None if codigo is None else productos.get(_codigo(codigo))
        if codigo is not None and producto is None:
            lectura.errores.append(
                ErrorFila(
                    numero, "Código producto", f"El producto {codigo} no existe. Súbelo primero en la planilla de productos."
                )
            )
        nombre = fila.get("sucursal")
        sucursal, reparada = (primera, None) if nombre is None else buscar_sucursal(sucursales, nombre)
        if sucursal is None:
            sugerencia = f" (¿será {reparada}?)" if reparada else ""
            lectura.errores.append(ErrorFila(numero, "Sucursal", f"No encontramos la sucursal {nombre}{sugerencia}."))
        elif reparada:
            aviso = (
                f"La sucursal «{nombre}» del archivo parece tener letras mal guardadas: la reconocimos como «{reparada}», "
                "que ya tienes."
            )
            if aviso not in lectura.avisos and len(lectura.avisos) < MAX_AVISOS_SUCURSAL:
                lectura.avisos.append(aviso)
        fecha = fila.get("fecha")
        if fecha is not None and fecha > hoy():
            lectura.errores.append(ErrorFila(numero, "Fecha", "La fecha no puede ser posterior a hoy."))
        if producto is not None and sucursal is not None:
            resueltas.append((fila, producto, sucursal))
    return resueltas


Par = tuple[UUID, UUID]
"""(sucursal, producto)."""
Resuelta = tuple[dict[str, Any], UUID, UUID]
"""Una fila leída, con su producto y su sucursal."""


@dataclass(frozen=True)
class PoliticaReemplazo:
    """Qué ventas guardadas reemplaza una carga (especificación del 26-11-2026, 7.1).

    - `periodo`: por sucursal, todo lo guardado entre la primera y la última fecha de la carga, o en `rango` cuando es el
      período que un conector pidió completo.
    - `pares`: por sucursal y producto, solo entre la primera y la última fecha que llegó de ese par.

    De los pares `protegidos` (con filas omitidas) no se borra ni se inserta nada.
    """

    modo: Literal["periodo", "pares"]
    protegidos: frozenset[Par] = frozenset()
    rango: tuple[date, date] | None = None


@dataclass(frozen=True)
class Perdida:
    """Lo que `periodo` borraría en una sucursal de productos que no vienen en la carga."""

    sucursal_id: UUID
    sucursal: str
    desde: date
    hasta: date
    filas: int
    productos: int
    huella: str
    """Resume el contenido de esas filas: cambia aunque los conteos sigan iguales."""

    @property
    def texto(self) -> str:
        return (
            f"Este archivo reemplaza las ventas de {self.sucursal} del {self.desde:%d-%m-%Y} al {self.hasta:%d-%m-%Y}. "
            f"Hay {_miles(self.filas)} filas de {_miles(self.productos)} productos que no vienen en él."
        )


def _miles(n: int) -> str:
    return f"{n:,}".replace(",", ".")


TEXTO_SOLO_LO_QUE_VIENE: Final = "Actualizar solo los productos de este archivo (las demás se conservan)"


def reemplazo_a_json(perdidas: Sequence[Perdida]) -> dict[str, Any]:
    """Lo que la persona ve antes de elegir: los números y los textos los arma la API."""
    filas = sum(p.filas for p in perdidas)
    return {
        "filas": filas,
        "sucursales": [
            {
                "sucursal_id": str(p.sucursal_id),
                "sucursal": p.sucursal,
                "desde": p.desde.isoformat(),
                "hasta": p.hasta.isoformat(),
                "filas": p.filas,
                "productos": p.productos,
                "huella": p.huella,
                "texto": p.texto,
            }
            for p in perdidas
        ],
        "opciones": [
            {"valor": "periodo", "texto": f"Reemplazar todo el período (esas {_miles(filas)} filas se borran)"},
            {"valor": "pares", "texto": TEXTO_SOLO_LO_QUE_VIENE},
        ],
    }


def rangos_de_ventas(resueltas: Sequence[Resuelta]) -> tuple[dict[UUID, tuple[date, date]], dict[Par, tuple[date, date]]]:
    """La primera y la última fecha que trae la carga, por sucursal y por (sucursal, producto)."""
    sucursales: dict[UUID, tuple[date, date]] = {}
    pares: dict[Par, tuple[date, date]] = {}
    for fila, producto, sucursal in resueltas:
        fecha, fin = fila["fecha"], ultimo_dia_de_venta(fila)  # una venta mensual cubre su mes entero
        desde, hasta = sucursales.get(sucursal, (fecha, fin))
        sucursales[sucursal] = (min(desde, fecha), max(hasta, fin))
        desde, hasta = pares.get((sucursal, producto), (fecha, fin))
        pares[(sucursal, producto)] = (min(desde, fecha), max(hasta, fin))
    return sucursales, pares


_PERDIDAS: Final = text(
    """
    SELECT s.id, s.nombre, r.desde, r.hasta, count(*) AS filas, count(DISTINCT v.producto_id) AS productos,
           sum(hashtextextended(concat_ws('|', v.producto_id, v.fecha, v.cantidad, v.granularidad), 0)::numeric) AS huella
      FROM unnest(CAST(:sucursales AS uuid[]), CAST(:desdes AS date[]), CAST(:hastas AS date[])) AS r(sucursal, desde, hasta)
      JOIN abasto.sucursal s ON s.id = r.sucursal
      JOIN abasto.venta v ON v.sucursal_id = r.sucursal AND v.fecha BETWEEN r.desde AND r.hasta
     WHERE NOT EXISTS (
           SELECT 1 FROM unnest(CAST(:par_sucursales AS uuid[]), CAST(:par_productos AS uuid[])) AS x(sucursal, producto)
            WHERE x.sucursal = v.sucursal_id AND x.producto = v.producto_id)
     GROUP BY s.id, s.nombre, r.desde, r.hasta
     ORDER BY s.nombre, s.id
    """
)


_CANDADO_DE_VENTAS: Final = text(
    "SELECT pg_advisory_xact_lock(hashtext('abasto.ventas'), hashtext(CAST(app.empresa_actual() AS text)))"
)


async def bloquear_ventas(sesion: AsyncSession) -> None:
    """Una sola carga de ventas a la vez por empresa, hasta el fin de la transacción.

    Va antes de mirar qué se perdería y de borrar: en READ COMMITTED, sin él otra carga podría confirmar ventas entre medio
    (se borrarían sin aviso) o dos cargas del mismo período insertarían las dos (ventas duplicadas). Toda carga que escribe
    en `abasto.venta` pasa por aquí.
    """
    await sesion.execute(_CANDADO_DE_VENTAS)


async def perdidas_de_ventas(sesion: AsyncSession, resueltas: Sequence[Resuelta]) -> list[Perdida]:
    """Por sucursal, lo guardado de productos que no vienen en la carga y que `periodo` borraría."""
    if not resueltas:
        return []
    sucursales, pares = rangos_de_ventas(resueltas)
    filas = await sesion.execute(
        _PERDIDAS,
        {
            "sucursales": list(sucursales),
            "desdes": [d for d, _ in sucursales.values()],
            "hastas": [h for _, h in sucursales.values()],
            "par_sucursales": [s for s, _ in pares],
            "par_productos": [p for _, p in pares],
        },
    )
    return [Perdida(f.id, f.nombre, f.desde, f.hasta, f.filas, f.productos, str(f.huella)) for f in filas]


async def ventas_resueltas(sesion: AsyncSession, lectura: Lectura) -> list[Resuelta]:
    """Las filas de una planilla de ventas que se pueden resolver, sin tocar los errores de `lectura`."""
    copia = Lectura([(n, f) for n, f in lectura.filas if f.get("fecha") is not None])
    return await _resolver_hechos(sesion, copia)


async def pares_de_ventas(sesion: AsyncSession, filas: Sequence[dict[str, Any]]) -> list[frozenset[Par]]:
    """Los pares que toca cada fila, aunque esté mala o su producto esté eliminado (para no tocar lo que no se pudo leer).

    Una fila sin código, de un código que Abasto no tiene o de una sucursal que no existe no toca ninguno.
    """
    sucursales, primera = await _sucursales(sesion)
    productos: dict[str, list[UUID]] = {}
    for f in await sesion.execute(text("SELECT id, codigo_normalizado FROM abasto.producto")):
        productos.setdefault(f.codigo_normalizado, []).append(f.id)
    salida = []
    for fila in filas:
        codigo, nombre = fila.get("codigo_producto"), fila.get("sucursal")
        sucursal = primera if nombre is None else buscar_sucursal(sucursales, nombre)[0]
        ids = [] if codigo is None else productos.get(_codigo(codigo), [])
        salida.append(frozenset() if sucursal is None else frozenset((sucursal, p) for p in ids))
    return salida


async def aviso_sin_sucursal(sesion: AsyncSession) -> str | None:
    """El aviso de un archivo de ventas o de stock sin columna Sucursal cuando hay más de una (7.1)."""
    filas = (
        await sesion.execute(
            text("SELECT nombre FROM abasto.sucursal WHERE activa AND eliminado_en IS NULL ORDER BY creado_en, codigo LIMIT 2")
        )
    ).all()
    if len(filas) < 2:
        return None
    return f"Este archivo no indica sucursal: se guardará en {filas[0].nombre}. Confirma antes de seguir."


_BORRAR_PERIODO: Final = text(
    """
    DELETE FROM abasto.venta v
     WHERE v.sucursal_id = :s AND v.fecha BETWEEN :desde AND :hasta
       AND NOT EXISTS (
           SELECT 1 FROM unnest(CAST(:par_sucursales AS uuid[]), CAST(:par_productos AS uuid[])) AS x(sucursal, producto)
            WHERE x.sucursal = v.sucursal_id AND x.producto = v.producto_id)
    """
)
_BORRAR_PARES: Final = text(
    """
    DELETE FROM abasto.venta v
     USING unnest(CAST(:sucursales AS uuid[]), CAST(:productos AS uuid[]), CAST(:desdes AS date[]), CAST(:hastas AS date[]))
           AS x(sucursal, producto, desde, hasta)
     WHERE v.sucursal_id = x.sucursal AND v.producto_id = x.producto AND v.fecha BETWEEN x.desde AND x.hasta
    """
)


async def _borrar_ventas(sesion: AsyncSession, resueltas: Sequence[Resuelta], politica: PoliticaReemplazo) -> None:
    """Borra lo guardado que la carga reemplaza. `resueltas` ya viene sin los pares protegidos."""
    sucursales, pares = rangos_de_ventas(resueltas)
    if politica.modo == "periodo":
        for sucursal, propio in sucursales.items():
            desde, hasta = politica.rango or propio
            await sesion.execute(
                _BORRAR_PERIODO,
                {
                    "s": sucursal,
                    "desde": desde,
                    "hasta": hasta,
                    "par_sucursales": [s for s, _ in politica.protegidos],
                    "par_productos": [p for _, p in politica.protegidos],
                },
            )
        if politica.rango is None:
            return
    # En `pares` es todo lo que se borra. Con un período pedido, además cubre lo que llegue fechado fuera de él.
    await sesion.execute(
        _BORRAR_PARES,
        {
            "sucursales": [s for s, _ in pares],
            "productos": [p for _, p in pares],
            "desdes": [d for d, _ in pares.values()],
            "hastas": [h for _, h in pares.values()],
        },
    )


_INSERTAR_VENTAS: Final = text(
    """
    INSERT INTO abasto.venta (producto_id, sucursal_id, fecha, cantidad, granularidad)
    SELECT * FROM unnest(CAST(:productos AS uuid[]), CAST(:sucursales AS uuid[]), CAST(:fechas AS date[]),
                         CAST(:cantidades AS numeric[]), CAST(:granularidades AS text[]))
    """
)
LOTE_VENTAS: Final = 20_000
"""Días de venta por INSERT: las ventas mensuales se reparten en días recién aquí, y de a un lote."""


async def _cargar_ventas(sesion: AsyncSession, lectura: Lectura, politica: PoliticaReemplazo | None) -> int:
    resueltas = await _resolver_hechos(sesion, lectura)
    if lectura.errores:
        return 0
    await bloquear_ventas(sesion)
    if politica is None:
        # Sin una elección, la carga entra solo si no se pierde nada de productos que no trae: nunca se borra en silencio.
        perdidas = await perdidas_de_ventas(sesion, resueltas)
        if perdidas:
            raise ErrorAbasto(
                CodigoError.CONFIRMACION_REQUERIDA,
                mensaje=" ".join(p.texto for p in perdidas),
                detalle={"reemplazo": reemplazo_a_json(perdidas)},
            )
        politica = PoliticaReemplazo("periodo")
    resueltas = [r for r in resueltas if (r[2], r[1]) not in politica.protegidos]
    if not resueltas:
        return 0
    # Subir de nuevo un período lo reemplaza: las ventas no se duplican.
    await _borrar_ventas(sesion, resueltas, politica)
    lote: dict[str, list[Any]] = {"productos": [], "sucursales": [], "fechas": [], "cantidades": [], "granularidades": []}
    for fila, producto, sucursal in resueltas:
        granularidad = fila.get("granularidad", "dia")
        for fecha, cantidad in dias_de_venta(fila):  # una venta mensual se reparte aquí, de a un lote
            lote["productos"].append(producto)
            lote["sucursales"].append(sucursal)
            lote["fechas"].append(fecha)
            lote["cantidades"].append(cantidad)
            lote["granularidades"].append(granularidad)
        if len(lote["fechas"]) >= LOTE_VENTAS:
            await sesion.execute(_INSERTAR_VENTAS, lote)
            lote = {clave: [] for clave in lote}
    if lote["fechas"]:
        await sesion.execute(_INSERTAR_VENTAS, lote)
    return len(resueltas)


def filas_sin_fecha(lectura: Lectura) -> list[dict[str, Any]]:
    """Las filas buenas de una planilla de stock sin Fecha (no hay columna o la celda está vacía): si nadie dice otra, quedan
    como la foto de hoy."""
    malas = {e.fila for e in lectura.errores}
    return [fila for numero, fila in lectura.filas if numero not in malas and fila.get("fecha") is None]


async def _cargar_stock(sesion: AsyncSession, lectura: Lectura) -> int:
    resueltas = await _resolver_hechos(sesion, lectura)
    if lectura.errores:
        return 0
    await _ubicacion_de_sucursales(sesion, resueltas)
    # Varias bodegas internas del mismo producto se suman (02 RF-DAT-071).
    sumas: dict[tuple[UUID, UUID, date], Decimal] = {}
    comprometidos: dict[tuple[UUID, UUID, date], Decimal] = {}
    for fila, producto, sucursal in resueltas:
        clave = (producto, sucursal, fila.get("fecha") or hoy())
        sumas[clave] = sumas.get(clave, Decimal(0)) + fila["stock"]
        if fila.get("comprometido") is not None:  # 02 RF-DAT-110: la columna de comprometido de la foto, si viene
            comprometidos[clave] = comprometidos.get(clave, Decimal(0)) + fila["comprometido"]
    await sesion.execute(
        text(
            """
            INSERT INTO abasto.foto_stock (producto_id, sucursal_id, fecha_datos, stock_fisico)
            SELECT * FROM unnest(CAST(:productos AS uuid[]), CAST(:sucursales AS uuid[]), CAST(:fechas AS date[]),
                                 CAST(:stocks AS numeric[]))
            ON CONFLICT (empresa_id, sucursal_id, producto_id, fecha_datos) DO UPDATE SET stock_fisico = EXCLUDED.stock_fisico
            """
        ),
        {
            "productos": [c[0] for c in sumas],
            "sucursales": [c[1] for c in sumas],
            "fechas": [c[2] for c in sumas],
            "stocks": list(sumas.values()),
        },
    )
    sin_dato = [c for c in sumas if c not in comprometidos]
    if sin_dato:
        # Subir de nuevo la foto de un día sin el comprometido de un par lo deja sin ese dato (02 RF-DAT-110.CA3): el de la
        # foto anterior del mismo día no sigue restando.
        await sesion.execute(
            text(
                """
                DELETE FROM abasto.comprometido c
                 USING unnest(CAST(:productos AS uuid[]), CAST(:sucursales AS uuid[]), CAST(:fechas AS date[])) AS x(p, s, f)
                 WHERE c.producto_id = x.p AND c.sucursal_id = x.s AND c.fecha_datos = x.f
                """
            ),
            {"productos": [c[0] for c in sin_dato], "sucursales": [c[1] for c in sin_dato], "fechas": [c[2] for c in sin_dato]},
        )
    if comprometidos:
        await sesion.execute(
            text(
                """
                INSERT INTO abasto.comprometido (producto_id, sucursal_id, fecha_datos, cantidad)
                SELECT * FROM unnest(CAST(:productos AS uuid[]), CAST(:sucursales AS uuid[]), CAST(:fechas AS date[]),
                                     CAST(:cantidades AS numeric[]))
                ON CONFLICT (empresa_id, sucursal_id, producto_id, fecha_datos) DO UPDATE SET cantidad = EXCLUDED.cantidad
                """
            ),
            {
                "productos": [c[0] for c in comprometidos],
                "sucursales": [c[1] for c in comprometidos],
                "fechas": [c[2] for c in comprometidos],
                "cantidades": list(comprometidos.values()),
            },
        )
    return len(resueltas)


async def cargar(
    sesion: AsyncSession, tipo: TipoPlanilla, lectura: Lectura, politica: PoliticaReemplazo | None = None
) -> ResultadoCarga:
    """Guarda la planilla solo si ninguna fila tiene errores: un archivo con errores no se usa (07 §2).

    `politica` vale para ventas. Sin ella, una carga que borraría ventas de productos que no trae se rechaza con
    `CONFIRMACION_REQUERIDA`.
    """
    guardadas = 0
    if not (lectura.errores and not lectura.filas):
        if tipo == "ventas":
            guardadas = await _cargar_ventas(sesion, lectura, politica)
        else:
            cargadores = {"proveedores": _cargar_proveedores, "productos": _cargar_productos, "stock": _cargar_stock}
            guardadas = await cargadores[tipo](sesion, lectura)
    lectura.errores.sort(key=lambda e: e.fila)
    return ResultadoCarga(len(lectura.filas), guardadas, lectura.errores, lectura.columnas_ignoradas)


async def resumen_de_datos(sesion: AsyncSession) -> dict[str, Any]:
    fila = (
        await sesion.execute(
            text(
                """
                SELECT (SELECT count(*) FROM abasto.proveedor WHERE eliminado_en IS NULL) AS proveedores,
                       (SELECT count(*) FROM abasto.producto WHERE eliminado_en IS NULL) AS productos,
                       (SELECT count(*) FROM abasto.venta) AS ventas,
                       (SELECT min(fecha) FROM abasto.venta) AS ventas_desde,
                       (SELECT max(fecha) FROM abasto.venta) AS ventas_hasta,
                       (SELECT count(*) FROM abasto.foto_stock) AS stock,
                       (SELECT max(fecha_datos) FROM abasto.foto_stock) AS stock_fecha,
                       (SELECT nombre_fantasia FROM abasto.empresa WHERE id = app.empresa_actual()) AS empresa
                """
            )
        )
    ).one()
    return dict(fila._mapping)


_DESDE_LA_FOTO: Final = "coalesce(f.fecha_datos, '-infinity'::date)"
"""Sin foto de stock, todo lo recibido o despachado alguna vez es posterior a ella."""
_ITEMS = text(
    f"""
    -- Prueba de escala (docs/operacion/prueba-de-escala.md): con la RLS el planificador no sabe cuántas filas tiene la empresa
    -- (el filtro es un parámetro) y con un UNION de todas las ventas y un DISTINCT ON de todas las fotos elegía un bucle anidado
    -- que en una empresa de 10 sucursales tardaba más de 30 min. Los pares y la última foto se buscan por índice, par por par.
    WITH pares AS (
        SELECT p.id AS producto_id, s.id AS sucursal_id FROM abasto.producto p CROSS JOIN abasto.sucursal s
         WHERE EXISTS (SELECT 1 FROM abasto.venta v WHERE v.producto_id = p.id AND v.sucursal_id = s.id)
            OR EXISTS (SELECT 1 FROM abasto.foto_stock fs WHERE fs.producto_id = p.id AND fs.sucursal_id = s.id)
    )
    SELECT par.producto_id, par.sucursal_id, f.stock_fisico AS stock, pv.id AS proveedor_id,
           pv.plazo_declarado_dias_corridos AS plazo,
           coalesce(pp.moq, pv.moq_defecto, 0) AS minimo, coalesce(pp.multiplo, pv.multiplo_defecto, 1) AS multiplo,
           p.costo_unitario_clp AS costo,
           -- Tránsito (04 RF-COM-023): el saldo de las OC enviadas y abiertas, más lo recibido después de la última foto de
           -- stock, que esa foto todavía no cuenta. Lo recibido antes de la foto ya está en el stock.
           {transito.ORDENES_ABIERTAS.del_par()}
           + {transito.RECIBIDO_DE_ORDENES.del_par(_DESDE_LA_FOTO)}
           -- Traslados (00 §6.2, decisión del 18-11-2026): lo aprobado que todavía no sale y el saldo de lo enviado vienen
           -- en camino al destino, más lo recibido después de la última foto.
           + {transito.TRASLADOS_HACIA.del_par()}
           + {transito.RECIBIDO_DE_TRASLADOS.del_par(_DESDE_LA_FOTO)} AS transito,
           -- Y salen del origen: lo aprobado queda comprometido, y lo despachado después de la última foto todavía está en ella.
           {transito.SALIENTE.del_par(_DESDE_LA_FOTO)} AS saliente
      FROM pares par
      JOIN abasto.producto p ON p.id = par.producto_id AND p.eliminado_en IS NULL
      JOIN abasto.sucursal s ON s.id = par.sucursal_id AND s.activa AND s.eliminado_en IS NULL
      LEFT JOIN LATERAL (
          SELECT fs.stock_fisico, fs.fecha_datos FROM abasto.foto_stock fs
           WHERE fs.producto_id = par.producto_id AND fs.sucursal_id = par.sucursal_id
           ORDER BY fs.fecha_datos DESC LIMIT 1
      ) f ON true
      LEFT JOIN abasto.producto_proveedor pp ON pp.producto_id = p.id AND pp.es_principal AND pp.eliminado_en IS NULL
      LEFT JOIN abasto.proveedor pv ON pv.id = pp.proveedor_id AND pv.eliminado_en IS NULL
    """  # noqa: S608 -- solo une fragmentos fijos de `transito`
)
_INSERTAR_RESULTADO = text(
    """
    INSERT INTO abasto.resultado_motor
        (corrida_id, producto_id, sucursal_id, proveedor_id, dd, sigma, plazo_dias_corridos, stock_fisico, transito,
         posicion_inventario, stock_seguridad, punto_pedido, nivel_objetivo, q_bruta, sugerido, moq, multiplo, costo_unitario_clp,
         es_riesgo_quiebre, dias_para_agotar, exceso, motivo, explicacion,
         plazo_dias_habiles, fuente_plazo, revision_dias_habiles, espera_dias_habiles, proximo_dia_pedido, clase_frecuencia,
         clase_valor, patron_demanda, semaforo, es_referencial, paso_arbol, modo, variante, origen_politica, csl_objetivo,
         factor_seguridad, distribucion, quiebres_esperados_anio, fill_rate_estimado, sugerido_unidades_compra, factor_compra,
         unidad_compra, redondeo_aplicado, cantidad_relleno, motivos, banderas, explicacion_pasos, banda_historia,
         historia_meses, historia_dias_corridos, semaforo_motivos, tope_aplicado, tope_unidades, temporada_alta)
    VALUES (:corrida_id, :producto_id, :sucursal_id, :proveedor_id, :dd, :sigma, :plazo_dias, :stock_fisico, :transito, :posicion,
            :stock_seguridad, :punto_pedido, :nivel_objetivo, :q_bruta, :sugerido, :moq, :multiplo, :costo, :riesgo,
            :dias_para_agotar, :exceso, :motivo, CAST(:explicacion AS text[]),
            :plazo_dias_habiles, :fuente_plazo, :revision, :espera, :proximo_dia_pedido, :clase_frecuencia, :clase_valor,
            :patron_demanda, :semaforo, :es_referencial, :paso_arbol, :modo, :variante, :origen_politica, :csl_objetivo,
            :factor_seguridad, :distribucion, :quiebres, :fill_rate, :sugerido_compra, :factor_compra, :unidad_compra,
            :redondeo_aplicado, :cantidad_relleno, CAST(:motivos AS text[]), CAST(:banderas AS text[]),
            CAST(:explicacion_pasos AS jsonb), :banda_historia, :historia_meses, :historia_dias,
            CAST(:semaforo_motivos AS text[]), :tope_aplicado, :tope_unidades, CAST(:temporada_alta AS jsonb))
    """
)


FILAS_POR_INSERT: Final = 400
"""Filas de resultado por sentencia: 400 × 56 columnas = 22.400 parámetros, bajo el tope de 65.535 del protocolo de
PostgreSQL que aplica psycopg (el controlador de la API). Con asyncpg el tope sería 32.767: revisar si cambia el
controlador."""

_COLUMNAS_RESULTADO, _, _FILA_RESULTADO = _INSERTAR_RESULTADO.text.partition("VALUES")


def _insert_de_varias_filas(cuantas: int) -> Any:
    """`_INSERTAR_RESULTADO` con `cuantas` filas en un solo VALUES: cada parámetro `:x` de la fila `i` pasa a ser `:x_i`."""
    filas = [re.sub(r"(?<![:\w]):(\w+)", rf":\1_{i}", _FILA_RESULTADO.strip()) for i in range(cuantas)]
    return text(_COLUMNAS_RESULTADO + "VALUES " + ",\n".join(filas))


async def insertar_resultados(sesion: AsyncSession, filas: list[dict[str, Any]]) -> None:
    """Guarda las filas de la corrida de a `FILAS_POR_INSERT` por sentencia, con las mismas columnas y conversiones.

    Prueba de escala: una sentencia por fila (`executemany`) tardaba 2,8 ms por fila, más de 5 min en una empresa de 10
    sucursales (114.000 filas). Con varias filas por sentencia PostgreSQL planifica y ejecuta una vez por lote.
    """
    sentencias: dict[int, Any] = {}
    for inicio in range(0, len(filas), FILAS_POR_INSERT):
        lote = filas[inicio : inicio + FILAS_POR_INSERT]
        if len(lote) not in sentencias:
            sentencias[len(lote)] = _insert_de_varias_filas(len(lote))
        parametros = {f"{k}_{i}": v for i, fila in enumerate(lote) for k, v in fila.items()}
        await sesion.execute(sentencias[len(lote)], parametros)


def _f(valor: Any) -> float | None:
    return None if valor is None else float(valor)


def _d(valor: float | None, decimales: int = 4) -> Decimal | None:
    return None if valor is None else Decimal(str(round(valor, decimales)))


def _pasos_saliente(item: Any) -> list[str]:
    if not item.saliente or item.stock is None:
        return []
    return [
        f"De tu stock, {numero_motor(float(item.saliente))} u ya están en traslados aprobados o despachados: no cuentan "
        "como disponibles."
    ]


def _json(valor: Any) -> Any:
    if isinstance(valor, date):
        return valor.isoformat()
    if isinstance(valor, tuple | list):
        return [_json(v) for v in valor]
    if isinstance(valor, dict):
        return {k: _json(v) for k, v in valor.items()}
    return valor


ESPERA_DURANTE_EL_MOTOR: Final = "30min"
"""Lo que la transacción del cálculo del trabajador puede quedar sin enviar nada mientras el motor calcula (en vez de los 60 s
de `ESPERA_EN_TRANSACCION`). Con la flota de la prueba de escala el motor de una empresa grande tarda varios minutos; con 60 s
PostgreSQL cortaba la conexión y el guardado fallaba (docs/operacion/prueba-de-escala.md)."""

ESPERA_DEL_MOTOR_EN_LA_API: Final = "5min"
"""La misma espera cuando el cálculo lo pide una ruta (`POST /calculos`, la revisión manual, la vista previa). Más corta que
la del trabajador: una solicitud abandonada no retiene una conexión del pool de la API media hora. Una empresa grande que no
alcanza a calcular en este plazo debe calcular en el trabajador (riesgo 9 del informe)."""

CANDADO_DEL_CALCULO = text(
    "SELECT pg_advisory_xact_lock(hashtext('abasto.calculo'), hashtext(CAST(app.empresa_actual() AS text)))"
)
"""Un cálculo a la vez por empresa. La llave de dos enteros no choca con la de `armar_ordenes` (una sola llave): armar órdenes
no espera a que termine un cálculo largo."""

_LIMITES = text("SELECT min(fecha) AS desde, max(fecha) AS hasta FROM abasto.venta")


async def ampliar_espera_del_calculo(sesion: AsyncSession, espera: str = ESPERA_DEL_MOTOR_EN_LA_API) -> None:
    """La espera sin actividad de esta transacción (`SET LOCAL`): vuelve a la de la conexión al terminarla.

    No solo el motor deja la conexión callada: en una empresa grande, armar la foto de entrada con millones de ventas ya
    leídas también pasa del minuto sin enviar nada a la base.
    """
    if espera not in (ESPERA_DURANTE_EL_MOTOR, ESPERA_DEL_MOTOR_EN_LA_API):
        raise ValueError(f"Espera no prevista: {espera!r}")  # el valor va al SQL: solo las dos constantes
    await sesion.execute(text(f"SET LOCAL idle_in_transaction_session_timeout = '{espera}'"))


async def calcular_sin_bloquear(sesion: AsyncSession, entrada: Any) -> list[dict[str, Any]]:
    """El motor en un hilo aparte, sin pasar del tope de motores del proceso (`hilos`).

    El motor es CPU puro y no toca la base (RNF-MOT-005): en un hilo, el bucle de la API y del trabajador sigue atendiendo
    mientras calcula, y el resultado es el mismo. La conexión queda ociosa dentro de la transacción mientras tanto, así que
    quien llama amplía antes la espera (`ampliar_espera_del_calculo`).
    """
    return await hilos.en_hilo("motor", calcular_motor, entrada)


async def correr_calculo(sesion: AsyncSession, parametros: Parametros, *, espera: str = ESPERA_DEL_MOTOR_EN_LA_API) -> UUID:
    """Calcula con lo cargado (el motor de 03, etapa 1) y deja una corrida nueva, que pasa a ser la vigente.

    El nivel de servicio de `parametros` (OB15) es la base de la tabla de CSL por segmento; `dias_recientes` y
    `dias_cobertura` quedan en la corrida solo como registro. La versión vigente de `configuracion_motor` (03 §3.16) reemplaza
    los valores por defecto y la corrida guarda cuál usó (RF-MOT-140.CA5). `espera` es la de la transacción mientras calcula:
    la del trabajador (`ESPERA_DURANTE_EL_MOTOR`) o la de la API. Dos cálculos de la misma empresa no corren a la vez: el
    segundo espera al primero.
    """
    await ampliar_espera_del_calculo(sesion, espera)
    await sesion.execute(CANDADO_DEL_CALCULO)
    limites = (await sesion.execute(_LIMITES)).one()
    if limites.hasta is None:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Sube la planilla de ventas antes de calcular.")
    base = (await sesion.execute(_ITEMS)).all()
    entrada = await motor_entrada.leer_entrada(sesion, list(base), parametros.nivel_servicio)
    corte = entrada.fecha_datos
    dias = dias_de_ventana(corte, limites.desde, parametros)
    filas_motor = await calcular_sin_bloquear(sesion, entrada)
    vigente = await motor_entrada.configuracion_vigente(sesion)
    corrida_id: UUID = (
        await sesion.execute(
            text(
                "INSERT INTO abasto.corrida_motor (fecha_corte, dias_ventana, nivel_servicio, dias_recientes, dias_cobertura, "
                "configuracion_version) VALUES (:corte, :dias, :nivel, :recientes, :cobertura, :version) RETURNING id"
            ),
            {
                "version": None if vigente is None else vigente[0],
                "corte": corte,
                "dias": dias,
                "nivel": Decimal(str(parametros.nivel_servicio)),
                "recientes": parametros.dias_recientes,
                "cobertura": parametros.dias_cobertura,
            },
        )
    ).scalar_one()
    por_par = {(str(f.producto_id), str(f.sucursal_id)): f for f in base}
    red = await traslados.aplicar_red(sesion, filas_motor)  # B8: cambia la compra de los destinos antes de guardarla
    filas = []
    for r in filas_motor:
        origen = por_par[(r["producto_id"], r["sucursal_id"])]
        if r.get("traslado_recibido"):
            # El traslado bajó la compra: la cantidad en unidades de compra sigue al sugerido nuevo.
            r["sugerido_unidades_compra"] = r["sugerido"] / (r["factor_compra"] or 1)
        filas.append(
            {
                "corrida_id": corrida_id,
                "producto_id": origen.producto_id,
                "sucursal_id": origen.sucursal_id,
                "proveedor_id": origen.proveedor_id,
                "dd": _d(r["dd"]),
                "sigma": _d(r["sigma_mensual"]),
                "plazo_dias": origen.plazo,
                "stock_fisico": origen.stock,
                "transito": _d(r["transito"]),
                "posicion": _d(r["posicion"]),
                "stock_seguridad": _d(r["stock_seguridad"]),
                "punto_pedido": _d(r["punto_pedido"]),
                "nivel_objetivo": _d(r["nivel_objetivo"]),
                "q_bruta": _d(r["q_bruta"]),
                "sugerido": _d(r["sugerido"]),
                "moq": _d(r["minimo"]),
                "multiplo": _d(r["multiplo"]),
                "costo": origen.costo,
                "riesgo": r["riesgo_quiebre"],
                "dias_para_agotar": _d(r["dias_para_agotar"], 2),
                "exceso": _d(r["exceso"]),
                "motivo": r["motivo"],
                "explicacion": r["explicacion"] + _pasos_saliente(origen) + traslados.pasos_de_red(r, red),
                "plazo_dias_habiles": _d(r["plazo_dias_habiles"], 2),
                "fuente_plazo": r["fuente_plazo"],
                "revision": r["revision_dias_habiles"],
                "espera": r["espera_dias_habiles"],
                "proximo_dia_pedido": r["proximo_dia_pedido"],
                "clase_frecuencia": r["clase_frecuencia"],
                "clase_valor": r["clase_valor"],
                "patron_demanda": r["patron_demanda"],
                "semaforo": r["semaforo"],
                "es_referencial": r["es_referencial"],
                "paso_arbol": r["paso_arbol"],
                "modo": r["modo"],
                "variante": r["variante"],
                "origen_politica": r["origen_politica"],
                "csl_objetivo": _d(r["csl_objetivo"]),
                "factor_seguridad": _d(r["factor_seguridad"], 3),
                "distribucion": r["distribucion"],
                "quiebres": _d(r["quiebres_esperados_anio"], 2),
                "fill_rate": _d(r["fill_rate_estimado"]),
                "sugerido_compra": _d(r["sugerido_unidades_compra"]),
                "factor_compra": _d(r["factor_compra"]),
                "unidad_compra": r["unidad_compra"],
                "redondeo_aplicado": r["redondeo_aplicado"],
                "cantidad_relleno": _d(r["cantidad_relleno"]),
                "motivos": r["motivos"],
                "banderas": r["banderas"],
                "explicacion_pasos": json.dumps(_json(r["explicacion_pasos"]), ensure_ascii=False),
                "banda_historia": r.get("banda_historia"),
                "historia_meses": r.get("historia_meses"),
                "historia_dias": r.get("historia_dias"),
                "semaforo_motivos": r.get("semaforo_motivos"),
                "tope_aplicado": r.get("tope_aplicado"),
                "tope_unidades": _d(r.get("tope_unidades")),
                "temporada_alta": (
                    None if not r.get("temporada_alta") else json.dumps(_json(r["temporada_alta"]), ensure_ascii=False)
                ),
            }
        )
    await insertar_resultados(sesion, filas)
    await traslados.guardar_traslados(sesion, corrida_id, red, {str(f.producto_id): f.producto_id for f in base})
    await _podar_corridas(sesion)
    return corrida_id


CORRIDAS_COMPLETAS: Final = 3
"""Cuántos cálculos recientes se guardan enteros; de los anteriores queda solo lo que cita `app.podar_corridas_motor`."""


async def _podar_corridas(sesion: AsyncSession) -> None:
    """Borra lo que ya nadie usa de los cálculos anteriores: cada uno guarda una fila por producto y sucursal, y sin esto la base
    se llena (revisión del 16-12-2026). Si falla, el cálculo recién hecho vale igual y lo pendiente se borra en el próximo."""
    try:
        async with punto_de_guardado(sesion):
            await sesion.execute(text("SELECT app.podar_corridas_motor(:n)"), {"n": CORRIDAS_COMPLETAS})
    except DBAPIError as error:
        _REGISTRO.warning("No se pudieron podar los cálculos anteriores", extra={"clase": type(error.orig).__name__})


_CORRIDA_VIGENTE = text(
    "SELECT id, fecha_corte, dias_ventana, nivel_servicio, dias_cobertura, creado_en FROM abasto.corrida_motor "
    "ORDER BY creado_en DESC, id LIMIT 1"
)
_SUGERENCIAS = text(
    """
    SELECT r.id, p.codigo, p.descripcion, s.nombre AS sucursal, pv.nombre AS proveedor, r.dd,
           r.plazo_dias_corridos AS plazo_dias, r.stock_fisico,
           r.transito, r.stock_seguridad, r.punto_pedido, r.nivel_objetivo, r.sugerido, r.moq, r.multiplo,
           r.costo_unitario_clp, r.es_riesgo_quiebre, r.dias_para_agotar, r.exceso, r.motivo, r.explicacion,
           a.cantidad AS cantidad_ajustada, a.motivo AS motivo_ajuste,
           coalesce(a.cantidad, r.sugerido) AS cantidad_final,
           round(coalesce(a.cantidad, r.sugerido) * r.costo_unitario_clp) AS valor_clp,
           r.plazo_dias_habiles, r.modo, r.origen_politica, r.clase_frecuencia, r.clase_valor, r.csl_objetivo, r.semaforo,
           r.es_referencial,
           r.sugerido_unidades_compra, r.unidad_compra,
           CASE WHEN a.cantidad > r.tope_unidades AND NOT 'TOPE_SUPERADO_POR_TI' = ANY(r.banderas)
                THEN array_append(r.banderas, 'TOPE_SUPERADO_POR_TI') ELSE r.banderas END AS banderas,
           r.quiebres_esperados_anio, r.banda_historia, r.historia_meses, r.tope_aplicado, r.tope_unidades,
           CASE WHEN r.motivo IN ('COBERTURA_SOBRE_TOPE', 'TOPE_BAJO_MINIMO_PROVEEDOR') AND r.multiplo > 0
                THEN ceil(r.moq / r.multiplo) * r.multiplo END AS cantidad_minima_posible,
           r.producto_id, coalesce(pol.origen = 'usuario', false) AS modelo_elegido_por_ti,
           pol.motivo AS motivo_politica, pol.actualizado_en AS politica_actualizada_en,
           nr.motivo AS no_reponer_motivo, nr.vigente_desde AS no_reponer_desde, nr.sucursal_id AS no_reponer_sucursal_id
      FROM abasto.resultado_motor r
      JOIN abasto.producto p ON p.id = r.producto_id
      JOIN abasto.sucursal s ON s.id = r.sucursal_id
      LEFT JOIN abasto.proveedor pv ON pv.id = r.proveedor_id
      LEFT JOIN abasto.ajuste_manual a ON a.resultado_motor_id = r.id
      -- La regla de la persona que fijó el modo (confianza T4): la del alcance que dice `origen_politica`.
      LEFT JOIN LATERAL (
          SELECT pa.origen, pa.motivo, pa.actualizado_en FROM abasto.politica_asignada pa
           WHERE pa.eliminado_en IS NULL AND pa.modo IS NOT NULL
             AND pa.alcance = split_part(r.origen_politica, '_', 1)
             AND CASE WHEN right(r.origen_politica, 9) = '_sucursal' THEN pa.sucursal_id = r.sucursal_id
                      ELSE pa.sucursal_id IS NULL END
             AND CASE pa.alcance
                     WHEN 'producto' THEN pa.producto_id = r.producto_id
                     WHEN 'proveedor' THEN pa.proveedor_id = r.proveedor_id
                     WHEN 'segmento' THEN pa.segmento_codigo = CASE WHEN p.es_critico THEN 'CRITICO'
                         ELSE 'F' || right(r.clase_frecuencia, 1) || '_V' || right(coalesce(r.clase_valor, 'V-C'), 1) END
                     ELSE true END
           LIMIT 1
      ) pol ON r.origen_politica IS NOT NULL AND r.origen_politica <> 'arbol'
      -- La marca «No reponer» (bloque 4), solo si fue la que mandó en esta fila: el motor dejó el modo `no_comprar` desde el
      -- alcance de producto (con o sin sucursal). Así no aparece la etiqueta donde otra regla de la sucursal le ganó, ni con
      -- una marca que todavía no rige (fecha futura). También cuenta una `no_comprar` de antes, sin código.
      LEFT JOIN LATERAL (
          SELECT nrp.motivo, nrp.vigente_desde, nrp.sucursal_id FROM abasto.politica_asignada nrp
           WHERE nrp.eliminado_en IS NULL AND nrp.alcance = 'producto' AND nrp.modo = 'no_comprar'
             AND nrp.producto_id = r.producto_id
             AND CASE WHEN r.origen_politica = 'producto_sucursal' THEN nrp.sucursal_id = r.sucursal_id
                      ELSE nrp.sucursal_id IS NULL END
           LIMIT 1
      ) nr ON r.modo = 'no_comprar' AND r.origen_politica IN ('producto', 'producto_sucursal')
     WHERE r.corrida_id = :corrida
     ORDER BY r.es_riesgo_quiebre DESC, coalesce(a.cantidad, r.sugerido) * coalesce(r.costo_unitario_clp, 0) DESC,
              p.codigo, s.nombre
    """
)


async def corrida_vigente(sesion: AsyncSession) -> Any | None:
    return (await sesion.execute(_CORRIDA_VIGENTE)).first()


async def sugerencias(sesion: AsyncSession, corrida_id: UUID) -> Sequence[Any]:
    return (await sesion.execute(_SUGERENCIAS, {"corrida": corrida_id})).all()


def _solo_una_fila(sql: str) -> str:
    """`sql` con `AND r.id = :id` en su filtro de corrida; falla al importar si el filtro cambió y el reemplazo no ocurre."""
    filtro = "WHERE r.corrida_id = :corrida"
    if sql.count(filtro) != 1:
        raise RuntimeError(f"_SUGERENCIAS debe tener una vez `{filtro}`: el detalle leería otra sugerencia.")
    return sql.replace(filtro, f"{filtro} AND r.id = :id")


_SUGERENCIA = text(_solo_una_fila(_SUGERENCIAS.text))
"""Una sola fila de `_SUGERENCIAS`: el detalle no lee la corrida entera (en una empresa grande son más de 100.000 filas)."""


async def sugerencia(sesion: AsyncSession, corrida_id: UUID, resultado_id: UUID) -> Any | None:
    return (await sesion.execute(_SUGERENCIA, {"corrida": corrida_id, "id": resultado_id})).first()


async def pasos_de_explicacion(sesion: AsyncSession, resultado_id: UUID) -> list[dict[str, Any]]:
    """Los pasos de la explicación de una sugerencia, con la fórmula y los datos usados (confianza T4)."""
    pasos = (
        await sesion.execute(text("SELECT explicacion_pasos FROM abasto.resultado_motor WHERE id = :id"), {"id": resultado_id})
    ).scalar_one_or_none()
    return list(pasos or [])


async def ajustar(sesion: AsyncSession, resultado_id: UUID, cantidad: Decimal, motivo: str | None = None) -> bool:
    """Guarda la cantidad que la persona decide comprar (04 RF-SUG-010). El motivo es opcional y el cambio se audita.

    Devuelve si la cantidad pasa del doble de lo sugerido: la pantalla lo avisa, sin trabar la compra.
    """
    existe = (
        await sesion.execute(
            text(
                "SELECT r.sugerido, a.cantidad AS antes, a.motivo AS motivo_antes FROM abasto.resultado_motor r "
                "LEFT JOIN abasto.ajuste_manual a ON a.resultado_motor_id = r.id WHERE r.id = :id"
            ),
            {"id": resultado_id},
        )
    ).first()
    if existe is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    motivo = (motivo or "").strip() or None
    await sesion.execute(
        text(
            """
            INSERT INTO abasto.ajuste_manual (resultado_motor_id, cantidad, motivo) VALUES (:id, :cantidad, :motivo)
            ON CONFLICT (resultado_motor_id) DO UPDATE SET cantidad = EXCLUDED.cantidad, motivo = EXCLUDED.motivo
            """
        ),
        {"id": resultado_id, "cantidad": cantidad, "motivo": motivo},
    )
    sugerido = Decimal(existe.sugerido or 0)
    await registrar_auditoria(
        sesion,
        AccionAuditada.SUGERENCIA_AJUSTADA,
        "resultado_motor",
        resultado_id,
        {"cantidad": str(existe.antes if existe.antes is not None else sugerido), "motivo": existe.motivo_antes},
        {"cantidad": str(cantidad), "motivo": motivo},
        {"cantidad_sugerida": str(sugerido)},
    )
    return sobre_el_doble(cantidad, sugerido)


def sobre_el_doble(cantidad: Decimal | float, sugerido: Decimal | float | None) -> bool:
    """Más del doble de lo sugerido: un aviso suave, nunca un bloqueo (decisión del fundador, bloque 4)."""
    return sugerido is not None and sugerido > 0 and cantidad > 2 * sugerido


_LINEAS_A_ORDENAR = text(
    """
    SELECT r.id, r.producto_id, r.sucursal_id, r.proveedor_id, r.sugerido, coalesce(r.costo_unitario_clp, 0) AS costo,
           coalesce(a.cantidad, r.sugerido) AS cantidad, a.motivo, r.es_referencial, oc.numero AS en_otra_orden
      FROM abasto.resultado_motor r
      LEFT JOIN abasto.ajuste_manual a ON a.resultado_motor_id = r.id
      -- La OC que ya tiene el producto × sucursal sin haber salido (el motor solo cuenta lo enviado como tránsito). El
      -- borrador del mismo origen no cuenta: es el que se rehace. El mismo criterio que `comprador._RESERVADOS`. También la
      -- enviada después de que empezó la corrida vigente, aunque ya esté recibida: esa corrida no la tiene como tránsito ni
      -- como stock (04 RF-SUG-008.CA2).
      LEFT JOIN (
          SELECT l.producto_id, o.sucursal_destino_id, min(o.numero) AS numero
            FROM abasto.orden_compra o JOIN abasto.orden_compra_linea l ON l.orden_compra_id = o.id
           WHERE l.tipo_linea = 'reposicion'
             AND (o.estado = ANY(CAST(:reservan AS text[])) OR (o.enviada_en > :corrida_creada AND o.estado <> 'anulada'))
             AND NOT (o.origen = :origen AND o.estado = 'borrador')
           GROUP BY l.producto_id, o.sucursal_destino_id
      ) oc ON oc.producto_id = r.producto_id AND oc.sucursal_destino_id = r.sucursal_id
     WHERE r.corrida_id = :corrida AND r.proveedor_id IS NOT NULL AND coalesce(a.cantidad, r.sugerido) > 0
       AND (CAST(:ids AS uuid[]) IS NULL OR r.id = ANY(CAST(:ids AS uuid[])))
    """
)


_PROVISIONALES_CONFIRMADAS = text(
    """
    SELECT o.proveedor_id, o.sucursal_destino_id, l.producto_id
      FROM abasto.orden_compra_linea l JOIN abasto.orden_compra o ON o.id = l.orden_compra_id
     WHERE o.estado = 'borrador' AND o.origen = :origen AND l.provisional_entendida
    """
)
_ORIGEN_ABASTIN: Final = "abastin"
"""El de `comprador.ORIGEN_ABASTIN` (sin importarlo: comprador importa este módulo)."""
MENSAJE_FALTA_PROVISIONAL: Final = "Marca «Entiendo que es provisional» para pedir este producto."


def _mensaje_ya_en_otra_orden(numeros: Sequence[int]) -> str:
    """Lo elegido ya estaba en otra OC y no se agregó (04 RF-COM-001.CA3), con el número de la OC (RF-SUG-008.CA1)."""
    lista = ", ".join(f"N° {n}" for n in sorted(set(numeros)))
    if len(numeros) == 1:
        return f"Ese producto ya estaba en la OC {lista} y no se agregó."
    return f"Esos {len(numeros)} productos ya estaban en otra OC ({lista}) y no se agregaron."


@dataclass(frozen=True)
class ResultadoArmado:
    """Lo que dejó `armar_ordenes`: las órdenes tocadas, las sugerencias referenciales que quedaron fuera sin la marca y el
    número de la OC de cada producto que ya estaba en otra y no se agregó (04 RF-COM-001.CA3)."""

    ordenes: list[UUID]
    pendientes_provisional: list[UUID]
    ya_en_otra_orden: list[int]


MOTIVO_BORRADOR_SIN_COMPRA: Final = "El cálculo de hoy no pide comprar nada a este proveedor para esta sucursal."


async def _vaciar_borradores_sin_compra(sesion: AsyncSession, origen: str, armadas: Sequence[UUID]) -> None:
    """«Rehacer todo» también alcanza a los borradores del origen cuyo proveedor × sucursal hoy no tiene compra: sus líneas del
    motor son de un cálculo viejo y aprobarlas compraría lo que ya no hace falta (revisión 12-12-2026 #21).

    Como en el bucle de `armar_ordenes`, solo se borran las líneas `reposicion`: las calzadas y los pedidos de sucursal se
    quedan. Un borrador que queda sin ninguna línea se anula con su motivo; uno que conserva otras líneas recalcula su total.
    """
    from abasto_api.compras import ordenes  # noqa: PLC0415 -- ordenes importa este módulo

    viejos = [
        f.id
        for f in await sesion.execute(
            text(
                "SELECT id FROM abasto.orden_compra WHERE estado = 'borrador' AND origen = :origen "
                "AND NOT (id = ANY(CAST(:armadas AS uuid[]))) ORDER BY numero FOR UPDATE"
            ),
            {"origen": origen, "armadas": [str(x) for x in armadas]},
        )
    ]
    for orden_id in viejos:
        borradas = (
            await sesion.execute(
                text(
                    "DELETE FROM abasto.orden_compra_linea WHERE orden_compra_id = :o AND tipo_linea = 'reposicion' RETURNING id"
                ),
                {"o": orden_id},
            )
        ).all()
        if not borradas:
            continue
        quedan = (
            await sesion.execute(
                text("SELECT EXISTS (SELECT 1 FROM abasto.orden_compra_linea WHERE orden_compra_id = :o)"), {"o": orden_id}
            )
        ).scalar()
        if quedan:
            await ordenes.recalcular_total(sesion, orden_id)
        else:
            await ordenes.anular(sesion, orden_id, MOTIVO_BORRADOR_SIN_COMPRA)


async def armar_ordenes(
    sesion: AsyncSession,
    seleccion: Sequence[UUID] | None = None,
    *,
    origen: str = "abasto",
    provisionales_entendidas: Sequence[UUID] = (),
) -> ResultadoArmado:
    """Una orden en borrador por proveedor × sucursal (04 RF-COM-001).

    Una sugerencia referencial (semáforo rojo o historia `sin_datos`/`rojo`, confianza T1) entra solo si su id viene en
    `provisionales_entendidas` (la persona marcó «Entiendo que es provisional»); si no, queda en `pendientes_provisional`.
    Sin selección las referenciales nunca entran solas, y Abasto (`origen="abastin"`) nunca las marca. Si una persona elige
    solo referenciales sin marcar, la respuesta es un error de validación con `MENSAJE_FALTA_PROVISIONAL`.

    Sin `seleccion`, toma todas las sugerencias con compra y rehace el borrador de cada par con la corrida vigente (una
    provisional que la persona ya marcó en ese borrador se conserva con la cantidad vigente). Con
    `seleccion` (ids de sugerencias), solo agrega o actualiza esas líneas en el borrador del par y deja las demás como están.
    `origen` separa los borradores de una persona (`abasto`) de los que propone Abasto (`abastin`, 05 RF-ABA-140): cada uno
    rehace solo los suyos. Las cantidades y los costos salen siempre de `resultado_motor` y de `ajuste_manual`.

    Un producto × sucursal que ya está en otra OC que todavía no sale (`comprador.ESTADOS_RESERVAN`: por aprobar, aprobada o
    un borrador del otro origen) no se pide dos veces (04 RF-COM-001.CA3): el motor solo cuenta lo enviado como tránsito y lo
    vuelve a sugerir. Tampoco el que está en una OC enviada después de que empezó la corrida vigente (RF-SUG-008.CA2), que esa
    corrida no cuenta como tránsito: pasa al aprobar y enviar sin volver a calcular. Los que quedan fuera así vuelven en
    `ya_en_otra_orden`, para que la pantalla lo diga aunque se arme el resto o no quede nada que armar. Si una persona elige
    solo productos así, la respuesta es un error de validación que nombra la OC.
    """
    from abasto_api.compras.comprador import ESTADOS_RESERVAN  # noqa: PLC0415 -- comprador importa este módulo

    corrida = await corrida_vigente(sesion)
    if corrida is None:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Calcula las sugerencias antes de armar órdenes.")
    # El candado de empresa antes de leer: las OC que ya tienen el producto se ven como las dejó quien lo tenía (la revisión
    # de Abasto u otro armado), no como estaban antes de esperarlo.
    await sesion.execute(text("SELECT pg_advisory_xact_lock(hashtext(CAST(app.empresa_actual() AS text)))"))
    grupos: dict[tuple[UUID, UUID], list[Any]] = {}
    ids = None if seleccion is None else [str(x) for x in seleccion]
    parametros = {
        "corrida": corrida.id,
        "corrida_creada": corrida.creado_en,
        "ids": ids,
        "reservan": list(ESTADOS_RESERVAN),
        "origen": origen,
    }
    filas = (await sesion.execute(_LINEAS_A_ORDENAR, parametros)).all()
    if seleccion is not None and not filas:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Elige al menos un producto con cantidad a comprar y proveedor.")
    en_otra_orden = [x.en_otra_orden for x in filas if x.en_otra_orden is not None]
    filas = [x for x in filas if x.en_otra_orden is None]
    if seleccion is not None and not filas and origen != _ORIGEN_ABASTIN:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=_mensaje_ya_en_otra_orden(en_otra_orden))
    entendidas = set() if origen == _ORIGEN_ABASTIN else set(provisionales_entendidas)
    if seleccion is None and origen != _ORIGEN_ABASTIN:
        # Rehacer el borrador no borra una provisional que la persona ya confirmó con «Entiendo que es provisional».
        ya = {tuple(x) for x in (await sesion.execute(_PROVISIONALES_CONFIRMADAS, {"origen": origen})).all()}
        entendidas |= {x.id for x in filas if x.es_referencial and (x.proveedor_id, x.sucursal_id, x.producto_id) in ya}
    pendientes = [x.id for x in filas if x.es_referencial and x.id not in entendidas]
    filas = [x for x in filas if not x.es_referencial or x.id in entendidas]
    if seleccion is not None and not filas and origen != _ORIGEN_ABASTIN:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=MENSAJE_FALTA_PROVISIONAL)
    for linea in filas:
        grupos.setdefault((linea.proveedor_id, linea.sucursal_id), []).append(linea)
    creadas = []
    for (proveedor, sucursal), lineas in grupos.items():
        orden_id = (
            await sesion.execute(
                text(
                    "SELECT id FROM abasto.orden_compra WHERE proveedor_id = :p AND sucursal_destino_id = :s "
                    "AND estado = 'borrador' AND origen = :origen ORDER BY numero LIMIT 1"
                ),
                {"p": proveedor, "s": sucursal, "origen": origen},
            )
        ).scalar()
        if orden_id is None:
            orden_id = (
                await sesion.execute(
                    text(
                        """
                        INSERT INTO abasto.orden_compra (numero, proveedor_id, sucursal_destino_id, corrida_id, origen)
                        SELECT coalesce(max(numero), 0) + 1, :p, :s, :c, :origen FROM abasto.orden_compra RETURNING id
                        """
                    ),
                    {"p": proveedor, "s": sucursal, "c": corrida.id, "origen": origen},
                )
            ).scalar_one()
            await registrar_auditoria(sesion, AccionAuditada.ORDEN_COMPRA_CREADA, "orden_compra", orden_id)
        elif seleccion is None:
            # Las líneas calzadas y los pedidos de sucursal no salen del motor: rehacer el borrador no los toca.
            await sesion.execute(
                text("DELETE FROM abasto.orden_compra_linea WHERE orden_compra_id = :o AND tipo_linea = 'reposicion'"),
                {"o": orden_id},
            )
        await sesion.execute(
            text(
                """
                INSERT INTO abasto.orden_compra_linea
                    (orden_compra_id, producto_id, cantidad, costo_unitario_clp, cantidad_sugerida, resultado_motor_id,
                     motivo_cambio, provisional_entendida, tipo_linea)
                VALUES (:orden, :producto, :cantidad, :costo, :sugerido, :resultado, :motivo, :provisional, 'reposicion')
                ON CONFLICT (orden_compra_id, producto_id, tipo_linea) DO UPDATE SET
                    cantidad = EXCLUDED.cantidad, costo_unitario_clp = EXCLUDED.costo_unitario_clp,
                    cantidad_sugerida = EXCLUDED.cantidad_sugerida, resultado_motor_id = EXCLUDED.resultado_motor_id,
                    motivo_cambio = EXCLUDED.motivo_cambio, provisional_entendida = EXCLUDED.provisional_entendida
                """
            ),
            [
                {
                    "orden": orden_id,
                    "producto": x.producto_id,
                    "cantidad": x.cantidad,
                    "costo": x.costo,
                    "sugerido": x.sugerido,
                    "resultado": x.id,
                    "motivo": x.motivo,
                    "provisional": bool(x.es_referencial),
                }
                for x in lineas
            ],
        )
        await sesion.execute(
            text(
                """
                UPDATE abasto.orden_compra SET corrida_id = :c, monto_total_clp =
                    (SELECT coalesce(sum(monto_linea_clp), 0) FROM abasto.orden_compra_linea WHERE orden_compra_id = :o)
                 WHERE id = :o
                """
            ),
            {"o": orden_id, "c": corrida.id},
        )
        creadas.append(orden_id)
    if seleccion is None and origen != _ORIGEN_ABASTIN:
        await _vaciar_borradores_sin_compra(sesion, origen, creadas)
    if origen != _ORIGEN_ABASTIN:
        # Los pedidos de sucursal que esperan sin orden entran ahora al borrador de su proveedor principal (bloque 4).
        from abasto_api.compras import solicitudes  # noqa: PLC0415 -- solicitudes llega a ordenes, que importa este módulo

        await solicitudes.enganchar_pendientes(sesion)
    return ResultadoArmado(creadas, pendientes, sorted(en_otra_orden))


_ORDENES = """
    SELECT o.id, o.revision, o.numero, o.estado,
           o.monto_total_clp, o.creado_en, o.fecha_envio, pv.nombre AS proveedor, s.nombre AS sucursal,
           (SELECT count(*) FROM abasto.orden_compra_linea l WHERE l.orden_compra_id = o.id) AS lineas,
           o.creado_por, o.aprobada_en, ua.nombre AS aprobada_por, o.motivo_rechazo, o.medio_envio, o.cerrada_en,
           o.motivo_cierre_texto, o.origen, o.es_atrasada, o.correo_estado, o.correo_para, pv.correo_pedidos,
           pv.canal_pedido, pv.portal_url, o.proveedor_fecha_entrega, o.proveedor_confirmada_en, o.proveedor_despachada_en,
           o.portal_cargada_en,
           CASE WHEN o.proveedor_despachada_en IS NOT NULL THEN 'en_camino'
                WHEN o.proveedor_confirmada_en IS NOT NULL THEN 'confirmada' END AS estado_proveedor
      FROM abasto.orden_compra o
      LEFT JOIN abasto.usuario ua ON ua.id = o.aprobada_por
      JOIN abasto.proveedor pv ON pv.id = o.proveedor_id
      JOIN abasto.sucursal s ON s.id = o.sucursal_destino_id
"""


ESTADOS_CERRADOS: Final = ("cerrada", "cerrada_con_faltante", "anulada")
"""Las órdenes ya terminadas: las únicas que recorta el historial visible del plan gratis."""


RECORTE_DE_ORDENES: Final = (
    "(o.estado NOT IN ('cerrada', 'cerrada_con_faltante', 'anulada') OR coalesce(o.cerrada_en, o.actualizado_en)::date >= :desde)"
)
"""Qué órdenes deja ver el historial del plan desde `:desde`; la usan Órdenes de compra y la vista de Compras."""


async def listar_ordenes(sesion: AsyncSession, desde: date | None = None) -> Sequence[Any]:
    """Las órdenes, de la más nueva a la más vieja. Con `desde` (el historial visible del plan), las cerradas o anuladas antes
    de ese día no se muestran; las abiertas se muestran siempre, aunque sean viejas. La base guarda todo."""
    if desde is None:
        return (await sesion.execute(text(_ORDENES + " ORDER BY o.numero DESC"))).all()
    filtro = f" WHERE {RECORTE_DE_ORDENES} ORDER BY o.numero DESC"
    return (await sesion.execute(text(_ORDENES + filtro), {"desde": desde})).all()


async def ver_orden(sesion: AsyncSession, orden_id: UUID) -> tuple[Any, Sequence[Any]]:
    orden = (await sesion.execute(text(_ORDENES + " WHERE o.id = :id"), {"id": orden_id})).first()
    if orden is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    lineas = (
        await sesion.execute(
            text(
                """
                SELECT l.id, l.revision, p.codigo, coalesce(p.descripcion, '') AS descripcion, l.cantidad, l.costo_unitario_clp,
                       l.monto_linea_clp, l.cantidad_sugerida, l.motivo_cambio, l.cantidad_recibida, l.cantidad_cancelada,
                       l.saldo, l.fecha_esperada, l.es_atrasada, l.tipo_linea,
                       (SELECT coalesce(json_agg(json_build_object(
                                   'id', cc.id, 'referencia_cliente', cc.referencia_cliente,
                                   'necesita_para', cc.necesita_para, 'cantidad', cc.cantidad, 'estado', cc.estado)
                                   ORDER BY cc.necesita_para), '[]'::json)
                          FROM abasto.compra_calzada cc WHERE cc.orden_compra_linea_id = l.id) AS calzadas,
                       (SELECT coalesce(json_agg(json_build_object(
                                   'id', ss.id, 'revision', ss.revision, 'motivo', ss.motivo, 'cantidad', ss.cantidad,
                                   'estado', ss.estado) ORDER BY ss.creado_en), '[]'::json)
                          FROM abasto.solicitud_sucursal ss WHERE ss.orden_compra_linea_id = l.id) AS pedidos
                  FROM abasto.orden_compra_linea l JOIN abasto.producto p ON p.id = l.producto_id
                 WHERE l.orden_compra_id = :id ORDER BY l.tipo_linea <> 'reposicion', p.codigo, l.tipo_linea
                """
            ),
            {"id": orden_id},
        )
    ).all()
    return orden, lineas


async def orden_para_documento(sesion: AsyncSession, orden_id: UUID) -> OrdenDocumento:
    orden, lineas = await ver_orden(sesion, orden_id)
    empresa = (
        await sesion.execute(text("SELECT nombre_fantasia FROM abasto.empresa WHERE id = app.empresa_actual()"))
    ).scalar_one()
    return OrdenDocumento(
        empresa=empresa,
        numero=orden.numero,
        proveedor=orden.proveedor,
        sucursal=orden.sucursal,
        estado=TEXTO_ESTADO_ORDEN[orden.estado],
        fecha=orden.fecha_envio or orden.creado_en.astimezone(ZONA_SANTIAGO).date(),
        total_clp=orden.monto_total_clp,
        lineas=agrupar_por_producto(lineas),
    )


def agrupar_por_producto(lineas: Sequence[Any]) -> tuple[LineaDocumento, ...]:
    """Lo que recibe el proveedor (PDF, Excel y correo): una línea por producto, sumando reposición, calzadas y pedidos de
    sucursal. Nunca lleva la referencia del cliente ni los motivos internos."""
    suma: dict[str, list[Any]] = {}
    for x in lineas:
        if x.codigo in suma:
            fila = suma[x.codigo]
            fila[2] += x.cantidad
            fila[4] += x.monto_linea_clp
        else:
            suma[x.codigo] = [x.codigo, x.descripcion, x.cantidad, x.costo_unitario_clp, x.monto_linea_clp]
    return tuple(LineaDocumento(*fila) for fila in sorted(suma.values(), key=lambda f: f[0]))


async def filas_de_prueba(sesion: AsyncSession, parametros_propuestos: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Las filas del motor (con la red) para los datos de hoy, sin guardar nada: la vista previa de 03 RF-MOT-142.

    Usa el nivel de servicio de la última corrida (o el por defecto) y `parametros_propuestos` en vez de la versión vigente
    (con `None`, la vigente). Nunca crea una corrida ni cambia la vigente (RF-MOT-142.CA6).
    """
    ultima = (await sesion.execute(_CORRIDA_VIGENTE)).first()
    nivel = float(ultima.nivel_servicio) if ultima is not None else Parametros().nivel_servicio
    base = (await sesion.execute(_ITEMS)).all()
    await ampliar_espera_del_calculo(sesion)  # la vista previa es una ruta: el motor corre en un hilo, con la espera de la API
    entrada = await motor_entrada.leer_entrada(sesion, list(base), nivel, parametros_propuestos)
    filas = await calcular_sin_bloquear(sesion, entrada)
    await traslados.aplicar_red(sesion, filas)
    return filas
