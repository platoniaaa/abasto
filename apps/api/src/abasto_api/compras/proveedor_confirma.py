"""Canal de pedido del proveedor y su confirmación por el enlace público (decisión del fundador del 18-11-2026).

- Canal de pedido: `correo` (el envío de siempre, ahora con el enlace de confirmación), `whatsapp` (mensaje simulado como el
  canal de aprobación; TODO(definitiva) WhatsApp Business) o `portal`. Con `portal` la OC aprobada queda esperando: Abasto deja
  el Excel y el CSV listos y le avisa al dueño «carga este pedido en el portal de X»; cuando la persona aprieta «Ya lo cargué»,
  la OC pasa a `enviada` con `medio_envio = 'portal'`. Ningún portal se automatiza (TODO(definitiva): servicio aparte, se cobra).
- Confirmación: con el enlace firmado (`enlace_proveedor`), el proveedor, sin cuenta, confirma la fecha de entrega o propone otra
  y después marca «despachado». La OC muestra `confirmada` o `en_camino`. Ninguna de las dos acciones cambia cantidades: el
  saldo en tránsito sigue siendo el de las líneas (las cantidades son del motor).
- Avisos al dueño: al confirmar, al despachar y si se atrasa, por el canal que el dueño eligió en «Abasto te trae». Con `app`
  queda en «Novedades de proveedores» de la bandeja; el atraso ya emite `oc.atrasada` (04 RF-COM-020).
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Final, Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.compras import enlace_proveedor
from abasto_api.compras.enlace_proveedor import Enlace
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.planes import ClaveFuncion, funcion_habilitada
from abasto_api.seguridad_celdas import texto_seguro

CanalPedido = Literal["correo", "whatsapp", "portal"]
CANALES_PEDIDO: Final = ("correo", "whatsapp", "portal")
ESTADOS_CON_ENLACE: Final = ("enviada", "recepcion_parcial")
"""El enlace sirve mientras la OC está en camino; cerrada o anulada ya no."""
PLAZO_MAXIMO_FECHA: Final = timedelta(days=365)
TEXTO_PORTAL_NO_DISPONIBLE: Final = "El pedido por portal B2B es de los planes Premium y Corporativo. Tu plan no lo incluye."


async def portal_disponible(sesion: AsyncSession) -> bool:
    """`True` si el plan efectivo enciende la función `portal_b2b` (Premium y Corporativo); en los demás se muestra como no
    disponible."""
    return await funcion_habilitada(sesion, ClaveFuncion.PORTAL_B2B)


TEXTO_ENLACE_NO_SIRVE: Final = "Este enlace ya no está disponible. Si lo necesitas, escríbele a tu cliente."
"""Neutro: el mismo para un enlace inventado, vencido, reemplazado o de una empresa que no está activa (01 RF-PLAT-080)."""


# ------------------------------------------------------------------------------------------------------- canal del proveedor


def _whatsapp(valor: str | None) -> str | None:
    """+56 9 1234 5678 → +56912345678. Solo el formato E.164: el número lo escribe la persona."""
    if not valor or not valor.strip():
        return None
    limpio = "".join(c for c in valor if c.isdigit() or c == "+")
    if not limpio.startswith("+") or not 9 <= len(limpio) <= 16 or not limpio[1:].isdigit() or limpio[1] == "0":
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Escribe el WhatsApp con código de país, por ejemplo +56 9 1234 5678.")
    return limpio


def _portal(valor: str | None) -> str | None:
    if not valor or not valor.strip():
        return None
    url = valor.strip()
    if not url.startswith(("https://", "http://")) or len(url) > 500 or any(c.isspace() for c in url):
        raise ErrorAbasto(
            CodigoError.VALIDACION, mensaje="Escribe la dirección del portal, por ejemplo https://b2b.proveedor.cl."
        )
    return url


def normalizar_whatsapp(valor: str | None) -> str | None:
    """El WhatsApp en E.164, o `None` si viene vacío; `VALIDACION` si no tiene la forma (ficha del proveedor, confianza T3)."""
    return _whatsapp(valor)


def normalizar_portal(valor: str | None) -> str | None:
    """La dirección del portal, o `None` si viene vacía; `VALIDACION` si no es una dirección http(s)."""
    return _portal(valor)


def validar_canal(canal: str, correo: str | None, whatsapp: str | None, portal: str | None) -> tuple[str | None, str | None]:
    """El WhatsApp y la URL del portal normalizados. El canal elegido debe tener su dato (el correo se valida aparte)."""
    if canal not in CANALES_PEDIDO:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Elige correo, WhatsApp o portal.")
    numero, url = _whatsapp(whatsapp), _portal(portal)
    faltan = {"correo": correo is None, "whatsapp": numero is None, "portal": url is None}
    if faltan[canal]:
        nombre = {"correo": "el correo de pedidos", "whatsapp": "el WhatsApp de pedidos", "portal": "la dirección del portal"}
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=f"Para pedir por {canal} falta {nombre[canal]}.")
    return numero, url


async def cambiar_canal(sesion: AsyncSession, proveedor_id: UUID, canal: str, whatsapp: str | None, portal: str | None) -> None:
    """Canal de pedido, WhatsApp y portal del proveedor, auditado sin guardar el número ni la dirección."""
    antes = (
        await sesion.execute(
            text(
                "SELECT canal_pedido, correo_pedidos, whatsapp_pedidos, portal_url FROM abasto.proveedor "
                "WHERE id = :id AND eliminado_en IS NULL FOR UPDATE"
            ),
            {"id": proveedor_id},
        )
    ).first()
    if antes is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    if canal == "portal" and not await portal_disponible(sesion):
        raise ErrorAbasto(
            CodigoError.FUNCION_NO_HABILITADA, mensaje=TEXTO_PORTAL_NO_DISPONIBLE, detalle={"funcion": "portal_b2b"}
        )
    numero, url = validar_canal(canal, antes.correo_pedidos, whatsapp, portal)
    await sesion.execute(
        text("UPDATE abasto.proveedor SET canal_pedido = :c, whatsapp_pedidos = :w, portal_url = :p WHERE id = :id"),
        {"id": proveedor_id, "c": canal, "w": numero, "p": url},
    )
    await registrar_auditoria(
        sesion,
        AccionAuditada.PROVEEDOR_CANAL_CAMBIADO,
        "proveedor",
        proveedor_id,
        {
            "canal_pedido": antes.canal_pedido,
            "tiene_whatsapp": antes.whatsapp_pedidos is not None,
            "tiene_portal": antes.portal_url is not None,
        },
        {"canal_pedido": canal, "tiene_whatsapp": numero is not None, "tiene_portal": url is not None},
    )


# ---------------------------------------------------------------------------------------------------------- envío por canal


@dataclass(frozen=True)
class DatosEnvio:
    orden_id: UUID
    numero: int
    proveedor: str
    canal: str
    whatsapp: str | None
    portal_url: str | None
    empresa: str
    sucursal: str
    monto_total_clp: Any


async def datos_de_envio(sesion: AsyncSession, orden_id: UUID) -> DatosEnvio | None:
    fila = (
        await sesion.execute(
            text(
                "SELECT o.id AS orden_id, o.numero, pv.nombre AS proveedor, pv.canal_pedido AS canal, "
                "pv.whatsapp_pedidos AS whatsapp, pv.portal_url, e.nombre_fantasia AS empresa, s.nombre AS sucursal, "
                "o.monto_total_clp FROM abasto.orden_compra o JOIN abasto.proveedor pv ON pv.id = o.proveedor_id "
                "JOIN abasto.empresa e ON e.id = o.empresa_id JOIN abasto.sucursal s ON s.id = o.sucursal_destino_id "
                "WHERE o.id = :id"
            ),
            {"id": orden_id},
        )
    ).first()
    return None if fila is None else DatosEnvio(**fila._mapping)


async def guardar_enlace(sesion: AsyncSession, enlace: Enlace) -> None:
    """El enlace recién emitido pasa a ser el vigente de la OC; el anterior deja de servir."""
    await sesion.execute(
        text("UPDATE abasto.orden_compra SET proveedor_enlace_hash = :h WHERE id = :id"),
        {"h": enlace.nonce_hash, "id": enlace.orden_id},
    )


async def marcar_enviada_por(
    sesion: AsyncSession, orden_id: UUID, medio: Literal["whatsapp", "portal"], usuario_id: UUID
) -> None:
    """La OC aprobada pasa a `enviada` por WhatsApp (al salir el mensaje) o por portal («Ya lo cargué»)."""
    from abasto_api.compras import ordenes  # noqa: PLC0415 -- ordenes importa comprador, que importa este módulo

    await ordenes.marcar_enviada(sesion, orden_id, usuario_id, medio)
    if medio == "portal":
        await sesion.execute(text("UPDATE abasto.orden_compra SET portal_cargada_en = now() WHERE id = :id"), {"id": orden_id})
        await registrar_auditoria(sesion, AccionAuditada.ORDEN_COMPRA_CARGADA_EN_PORTAL, "orden_compra", orden_id)


async def exigir_portal_pendiente(sesion: AsyncSession, orden_id: UUID) -> DatosEnvio:
    datos = await datos_de_envio(sesion, orden_id)
    estado = (
        await sesion.execute(text("SELECT estado FROM abasto.orden_compra WHERE id = :id FOR UPDATE"), {"id": orden_id})
    ).scalar()
    if datos is None or estado is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    if estado != "aprobada" or datos.canal != "portal":
        raise ErrorAbasto(
            CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Solo una OC aprobada de un proveedor con portal se marca como cargada."
        )
    return datos


async def lineas_para_portal(sesion: AsyncSession, orden_id: UUID) -> Sequence[Any]:
    """Código, descripción, unidad y cantidad de cada línea: la lista que se carga en el portal (cantidades de la OC)."""
    return (
        await sesion.execute(
            text(
                "SELECT p.codigo, coalesce(p.descripcion, '') AS descripcion, p.unidad_base, l.cantidad "
                "FROM abasto.orden_compra_linea l JOIN abasto.producto p ON p.id = l.producto_id "
                "WHERE l.orden_compra_id = :id ORDER BY p.codigo"
            ),
            {"id": orden_id},
        )
    ).all()


def csv_para_portal(lineas: Sequence[Any]) -> bytes:
    """CSV con `;` (Excel en Chile) y BOM: código;descripción;unidad;cantidad. Un texto que parece fórmula va con ' (la regla
    común de `seguridad_celdas`)."""

    def celda(valor: object) -> str:
        texto = texto_seguro(str(valor)).replace('"', '""')
        return f'"{texto}"' if any(c in texto for c in ';"\r\n') else texto

    filas = ["codigo;descripcion;unidad;cantidad"]
    for linea in lineas:
        cantidad = format(linea.cantidad.normalize(), "f").replace(".", ",")
        filas.append(";".join(celda(v) for v in (linea.codigo, linea.descripcion, linea.unidad_base)) + f";{cantidad}")
    return ("﻿" + "\r\n".join(filas) + "\r\n").encode("utf-8")


# ------------------------------------------------------------------------------------------------- página pública del proveedor


@dataclass(frozen=True)
class LineaPublica:
    codigo: str
    descripcion: str
    unidad: str
    cantidad: Any


@dataclass(frozen=True)
class PedidoPublico:
    numero: int
    empresa: str
    sucursal: str
    fecha_envio: date | None
    fecha_esperada: date | None
    fecha_entrega: date | None
    estado_proveedor: str | None
    puede_confirmar: bool
    puede_despachar: bool
    lineas: tuple[LineaPublica, ...]


async def _orden_del_enlace(sesion: AsyncSession, enlace: Enlace, bloquear: bool = False) -> Any:
    """La OC del enlace en la empresa del enlace, si el nonce es el vigente, sigue en camino y la empresa está activa (01
    RF-PLAT-080.CA2 y CA8). Si no, 404 sin decir por qué. Al escribir toma la empresa: suspenderla o pedir su borrado espera."""
    fila = (
        await sesion.execute(
            text(
                "SELECT o.id, o.numero, o.fecha_envio, o.proveedor_confirmada_en, o.proveedor_fecha_entrega, "
                "o.proveedor_despachada_en, e.nombre_fantasia AS empresa, s.nombre AS sucursal, pv.nombre AS proveedor, "
                "(SELECT max(l.fecha_esperada) FROM abasto.orden_compra_linea l "
                "WHERE l.orden_compra_id = o.id) AS fecha_esperada "
                "FROM abasto.orden_compra o JOIN abasto.empresa e ON e.id = o.empresa_id "
                "JOIN abasto.sucursal s ON s.id = o.sucursal_destino_id JOIN abasto.proveedor pv ON pv.id = o.proveedor_id "
                "WHERE o.id = :id AND o.empresa_id = :empresa AND o.proveedor_enlace_hash = :h "
                "AND e.estado = 'activa' AND o.estado = ANY(CAST(:estados AS text[]))"
                + (" FOR UPDATE OF o FOR SHARE OF e" if bloquear else "")
            ),
            {"id": enlace.orden_id, "empresa": enlace.empresa_id, "h": enlace.nonce_hash, "estados": list(ESTADOS_CON_ENLACE)},
        )
    ).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO, mensaje=TEXTO_ENLACE_NO_SIRVE)
    return fila


async def consultar(sesion: AsyncSession, enlace: Enlace) -> PedidoPublico:
    """Lo que ve el proveedor: lo mismo que la OC que recibió, sin montos de otras OC, correos ni ids."""
    fila = await _orden_del_enlace(sesion, enlace)
    lineas = await lineas_para_portal(sesion, fila.id)
    return PedidoPublico(
        numero=fila.numero,
        empresa=fila.empresa,
        sucursal=fila.sucursal,
        fecha_envio=fila.fecha_envio,
        fecha_esperada=fila.fecha_esperada,
        fecha_entrega=fila.proveedor_fecha_entrega,
        estado_proveedor=enlace_proveedor.estado_proveedor(fila.proveedor_confirmada_en, fila.proveedor_despachada_en),
        puede_confirmar=fila.proveedor_confirmada_en is None,
        puede_despachar=fila.proveedor_confirmada_en is not None and fila.proveedor_despachada_en is None,
        lineas=tuple(LineaPublica(x.codigo, x.descripcion, x.unidad_base, x.cantidad) for x in lineas),
    )


@dataclass(frozen=True)
class Novedad:
    """Lo que Abasto le cuenta al dueño después de confirmar la transacción."""

    orden_id: UUID
    numero: int
    proveedor: str
    texto: str


def _ya_hecho(mensaje: str) -> ErrorAbasto:
    return ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje=mensaje)


async def confirmar(sesion: AsyncSession, enlace: Enlace, fecha: date, hoy: date) -> Novedad:
    """El proveedor confirma la fecha de entrega (la esperada u otra). Una sola vez."""
    fila = await _orden_del_enlace(sesion, enlace, bloquear=True)
    if fila.proveedor_confirmada_en is not None:
        raise _ya_hecho("Ya confirmaste la fecha de esta orden. Si cambia, avísale directamente al cliente.")
    if fecha < hoy or fecha > hoy + PLAZO_MAXIMO_FECHA:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Elige una fecha desde hoy y dentro de un año.")
    await sesion.execute(
        text("UPDATE abasto.orden_compra SET proveedor_confirmada_en = now(), proveedor_fecha_entrega = :f WHERE id = :id"),
        {"id": fila.id, "f": fecha},
    )
    # RF-COM-035: la fecha confirmada manda sobre la pregunta «¿Llegó el pedido?» (preguntar_desde viejo y serie de avisos).
    from abasto_api.compras.recepcion_insistente import reiniciar_tras_confirmacion_proveedor  # noqa: PLC0415 -- evita el ciclo

    await reiniciar_tras_confirmacion_proveedor(sesion, fila.id)
    otra = fila.fecha_esperada is not None and fecha != fila.fecha_esperada
    await registrar_auditoria(
        sesion,
        AccionAuditada.ORDEN_COMPRA_CONFIRMADA_POR_PROVEEDOR,
        "orden_compra",
        fila.id,
        None,
        {"proveedor_fecha_entrega": fecha.isoformat()},
        detalle={"propone_otra_fecha": otra},
    )
    fecha_txt = enlace_proveedor.fecha_texto(fecha)
    if otra:
        texto = (
            f"{fila.proveedor} propone entregar la OC N° {fila.numero} el {fecha_txt} "
            f"(esperábamos el {enlace_proveedor.fecha_texto(fila.fecha_esperada)})."
        )
    else:
        texto = f"{fila.proveedor} confirmó la OC N° {fila.numero}: entrega el {fecha_txt}."
    return Novedad(fila.id, fila.numero, fila.proveedor, texto)


async def despachar(sesion: AsyncSession, enlace: Enlace) -> Novedad:
    """El proveedor marca «despachado» después de confirmar. Una sola vez; después el enlace solo muestra el pedido."""
    fila = await _orden_del_enlace(sesion, enlace, bloquear=True)
    if fila.proveedor_confirmada_en is None:
        raise _ya_hecho("Primero confirma la fecha de entrega.")
    if fila.proveedor_despachada_en is not None:
        raise _ya_hecho("Ya marcaste esta orden como despachada.")
    await sesion.execute(text("UPDATE abasto.orden_compra SET proveedor_despachada_en = now() WHERE id = :id"), {"id": fila.id})
    await registrar_auditoria(sesion, AccionAuditada.ORDEN_COMPRA_DESPACHADA_POR_PROVEEDOR, "orden_compra", fila.id)
    return Novedad(fila.id, fila.numero, fila.proveedor, f"{fila.proveedor} despachó la OC N° {fila.numero}: va en camino.")


# ------------------------------------------------------------------------------------------------------- novedades para la app


async def novedades_recientes(sesion: AsyncSession, dias: int = 7) -> Sequence[Any]:
    """Las confirmaciones y despachos de los últimos días: el aviso del canal `app` en la bandeja de Abasto."""
    return (
        await sesion.execute(
            text(
                "SELECT o.id, o.numero, pv.nombre AS proveedor, o.proveedor_fecha_entrega AS fecha_entrega, "
                "o.proveedor_confirmada_en AS confirmada_en, o.proveedor_despachada_en AS despachada_en, "
                "CASE WHEN o.proveedor_despachada_en IS NOT NULL THEN 'en_camino' ELSE 'confirmada' END AS estado_proveedor "
                "FROM abasto.orden_compra o JOIN abasto.proveedor pv ON pv.id = o.proveedor_id "
                "WHERE greatest(o.proveedor_confirmada_en, o.proveedor_despachada_en) >= now() - make_interval(days => :d) "
                "ORDER BY greatest(o.proveedor_confirmada_en, o.proveedor_despachada_en) DESC LIMIT 20"
            ),
            {"d": dias},
        )
    ).all()


# ---------------------------------------------------------------------------------------------------------- avisos al dueño


@dataclass(frozen=True)
class AvisoDueno:
    """Un aviso de Abasto al dueño por su canal (correo o WhatsApp), para entregar después de confirmar."""

    canal: Literal["correo", "whatsapp", "teams"]
    usuario_id: UUID
    nombre: str
    correo: str
    orden_id: UUID
    asunto: str
    texto: str
    destino: str | None = None
    """El destino verificado de la persona en su canal (`canal_persona`); sin él, el canal real no lo envía."""
    atraso: tuple[int, str] | None = None
    """Si el aviso es de una OC atrasada: `(número, proveedor)` para la plantilla `abastin_orden_atrasada` de WhatsApp."""


async def _destinatarios(sesion: AsyncSession, canales: tuple[str, ...]) -> list[tuple[Any, Any]]:
    """El encargado de compras (05 RF-ABA-150) con su canal (05 RF-ABA-151), si es uno de `canales`.

    Solo el encargado: el reemplazo entra cuando el encargado no responde en el día, y eso lo lleva la re-pregunta del día
    siguiente (`compras.preguntas`). Un aviso o un atraso no espera respuesta, así que no va a los dos a la vez.
    """
    from abasto_api.canales import preferencia  # noqa: PLC0415 -- canales importa compras
    from abasto_api.compras import encargado  # noqa: PLC0415

    destinatarios = await encargado.destinatarios_de_compras(sesion)
    if destinatarios is None:
        return []
    personas = [destinatarios.principal]
    efectivos = await preferencia.canales_de_personas(sesion, [m.id for m in personas])
    return [(m, efectivos[m.id]) for m in personas if efectivos[m.id].canal in canales]


async def avisos_al_dueno(sesion: AsyncSession, orden_id: UUID, asunto: str, texto: str) -> list[AvisoDueno]:
    """Los avisos al encargado de compras, por su canal. Con `app` no hay: la novedad queda en la bandeja."""
    return [
        AvisoDueno(canal.canal, m.id, m.nombre, m.correo, orden_id, asunto, texto, canal.destino)
        for m, canal in await _destinatarios(sesion, ("correo", "whatsapp", "teams"))
    ]


async def avisos_de_atraso(sesion: AsyncSession, atrasadas: Sequence[UUID]) -> list[AvisoDueno]:
    """Atrasos al encargado de compras por WhatsApp o Teams: por correo y en la app ya avisa `oc.atrasada` (04 RF-COM-020), así
    no llega dos veces."""
    if not atrasadas:
        return []
    personas = await _destinatarios(sesion, ("whatsapp", "teams"))
    if not personas:
        return []
    avisos: list[AvisoDueno] = []
    for f in await sesion.execute(
        text(
            "SELECT o.id, o.numero, pv.nombre AS proveedor FROM abasto.orden_compra o "
            "JOIN abasto.proveedor pv ON pv.id = o.proveedor_id WHERE o.id = ANY(CAST(:ids AS uuid[])) ORDER BY o.numero"
        ),
        {"ids": [str(x) for x in atrasadas]},
    ):
        texto = (
            f"La OC N° {f.numero} a {f.proveedor} está atrasada. Te dejé listo un correo de seguimiento para el proveedor; "
            "revísalo y envíalo."
        )
        avisos.extend(
            AvisoDueno(
                canal.canal,
                m.id,
                m.nombre,
                m.correo,
                f.id,
                f"Abasto: la OC N° {f.numero} está atrasada",
                texto,
                canal.destino,
                (int(f.numero), str(f.proveedor)),
            )
            for m, canal in personas
        )
    return avisos


def texto_portal(numero: int, proveedor: str, portal_url: str) -> str:
    return (
        f"Carga este pedido en el portal de {proveedor}: la OC N° {numero} ya está aprobada y te dejé el Excel y el CSV "
        f"listos en la orden. Portal: {portal_url}. Cuando lo cargues, aprieta «Ya lo cargué»."
    )
