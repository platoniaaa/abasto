"""Seguimiento de las OC enviadas: atrasos, aviso, seguimiento y recordatorio de recepción (04 RF-COM-020, 05 RF-ABA-143).

Una línea con saldo cuya fecha esperada (la confirmada por el proveedor, si la hay; o la fecha nueva que dio la persona al
responder «No ha llegado», si la dio después de esa confirmación, RF-COM-035) más la gracia de RF-COM-020.CA2 ya pasó queda
atrasada, y su OC también; la gracia y la fecha cuentan días hábiles de la sucursal de destino (`plazo_oc`). La marca no cambia el
estado ni saca el saldo del tránsito. Al pasar a atrasada, la OC emite `oc.atrasada` una sola vez y Abasto deja listo un correo
de seguimiento al proveedor, con texto fijo: la persona lo revisa, puede agregar una nota corta y lo envía; nada sale solo.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any, Final, Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.avisos.emision import ContenidoEvento, emitir_evento
from abasto_api.compras import rebotes_oc
from abasto_api.compras.comprador import texto_fecha
from abasto_api.compras.plazo_oc import leer_plazos
from abasto_api.compras.servicio import hoy
from abasto_api.correo.plantillas import renderizar
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.trabajos.encolado import encolador_configurado

ESTADOS_EN_CAMINO: Final = ("enviada", "recepcion_parcial")
NOTA_MAX: Final = 500
NADIE: Final = UUID(int=0)
"""Causante de un aviso que no causó ninguna persona (01 RF-PLAT-113.CA2 quita al causante de los destinatarios)."""

_CANDIDATAS = text(
    """
    SELECT l.id, l.es_atrasada, o.proveedor_id, o.sucursal_destino_id,
           (o.estado = ANY(CAST(:abiertas AS text[])) AND l.saldo > 0) AS abierta,
           CASE WHEN p.fecha_nueva IS NOT NULL
                     AND (o.proveedor_confirmada_en IS NULL OR o.proveedor_confirmada_en < p.respondida_en)
                THEN p.fecha_nueva
                ELSE coalesce(o.proveedor_fecha_entrega, l.fecha_esperada) END AS base
      FROM abasto.orden_compra_linea l JOIN abasto.orden_compra o ON o.id = l.orden_compra_id
      LEFT JOIN abasto.orden_compra_pregunta_recepcion p ON p.orden_compra_id = o.id
     WHERE l.es_atrasada OR (o.estado = ANY(CAST(:abiertas AS text[])) AND l.saldo > 0)
    """
)
_LINEAS = text("UPDATE abasto.orden_compra_linea SET es_atrasada = :a WHERE id = ANY(CAST(:ids AS uuid[]))")
_ORDENES = text(
    """
    WITH calculo AS (
        SELECT o.id,
               EXISTS (SELECT 1 FROM abasto.orden_compra_linea l WHERE l.orden_compra_id = o.id AND l.es_atrasada) AS atrasada
          FROM abasto.orden_compra o
    )
    UPDATE abasto.orden_compra o SET es_atrasada = c.atrasada
      FROM calculo c
     WHERE c.id = o.id AND o.es_atrasada <> c.atrasada
    RETURNING o.id, o.numero, o.sucursal_destino_id, c.atrasada,
              (SELECT nombre FROM abasto.proveedor pv WHERE pv.id = o.proveedor_id) AS proveedor
    """
)


async def marcar_atrasadas(sesion: AsyncSession) -> tuple[UUID, ...]:
    """Marca y desmarca atrasos con la fecha de hoy; emite `oc.atrasada` por cada OC que recién pasó a atrasada."""
    dia = hoy()
    candidatas = (await sesion.execute(_CANDIDATAS, {"abiertas": list(ESTADOS_EN_CAMINO)})).all()
    plazos = await leer_plazos(sesion, dia) if candidatas else None
    marcar: list[str] = []
    desmarcar: list[str] = []
    for c in candidatas:
        debe = bool(
            c.abierta
            and c.base is not None
            and plazos is not None
            and plazos.es_atrasada(c.proveedor_id, c.sucursal_destino_id, c.base, dia)
        )
        if debe != c.es_atrasada:
            (marcar if debe else desmarcar).append(str(c.id))
    for ids, valor in ((marcar, True), (desmarcar, False)):
        if ids:
            await sesion.execute(_LINEAS, {"ids": ids, "a": valor})
    cambios = (await sesion.execute(_ORDENES)).all()
    nuevas = [c for c in cambios if c.atrasada]
    for c in nuevas:
        await emitir_evento(
            sesion,
            "oc.atrasada",
            ContenidoEvento(
                proceso_id=f"seguimiento:{dia.isoformat()}",
                texto=(
                    f"La OC N° {c.numero} a {c.proveedor} está atrasada. Abasto te dejó listo un correo de seguimiento para "
                    "el proveedor; revísalo y envíalo. Si ya llegó, registra la recepción."
                ),
                entidad="orden_compra",
                entidad_id=c.id,
                sucursal_ids=(c.sucursal_destino_id,),
                # El atraso no lo causa quien apretó «Revisar ahora»: también le avisa a esa persona.
                causante_id=NADIE,
            ),
            encolador=encolador_configurado(),
        )
    return tuple(c.id for c in nuevas)


Tipo = Literal["atrasada", "llega_hoy"]


@dataclass(frozen=True)
class Seguimiento:
    id: UUID
    numero: int
    tipo: Tipo
    proveedor: str
    sucursal: str
    fecha_envio: date | None
    fecha_esperada: date | None
    correo_pedidos: str | None
    seguimiento_enviado_en: Any
    pendiente: str
    asunto: str | None
    texto: str | None


_EN_CAMINO = text(
    """
    SELECT o.id, o.numero, o.es_atrasada, pv.nombre AS proveedor, s.nombre AS sucursal, o.fecha_envio, pv.correo_pedidos,
           o.seguimiento_enviado_en, o.seguimiento_nota, e.nombre_fantasia AS empresa, ua.nombre AS firmante,
           ua.correo AS correo_firmante,
           (SELECT min(l.fecha_esperada) FROM abasto.orden_compra_linea l WHERE l.orden_compra_id = o.id AND l.saldo > 0)
               AS fecha_esperada
      FROM abasto.orden_compra o
      JOIN abasto.proveedor pv ON pv.id = o.proveedor_id
      JOIN abasto.sucursal s ON s.id = o.sucursal_destino_id
      JOIN abasto.empresa e ON e.id = o.empresa_id
      LEFT JOIN abasto.usuario ua ON ua.id = coalesce(o.enviada_por, o.aprobada_por)
     WHERE o.estado = ANY(CAST(:abiertas AS text[])) AND (CAST(:id AS uuid) IS NULL OR o.id = CAST(:id AS uuid))
    """
)
_PENDIENTE = text(
    """
    SELECT p.codigo, coalesce(p.descripcion, '') AS descripcion, l.saldo
      FROM abasto.orden_compra_linea l JOIN abasto.producto p ON p.id = l.producto_id
     WHERE l.orden_compra_id = :o AND l.saldo > 0 ORDER BY p.codigo
    """
)


def _numero(valor: Any) -> str:
    return f"{valor.normalize():f}".replace(".", ",")


async def pendiente(sesion: AsyncSession, orden_id: UUID) -> str:
    filas = (await sesion.execute(_PENDIENTE, {"o": orden_id})).all()
    return "; ".join(f"{f.codigo} {f.descripcion} ({_numero(f.saldo)} u.)".replace("  ", " ") for f in filas)


def datos_del_correo(fila: Any, pendiente: str, nota: str | None) -> dict[str, str]:
    """Los campos de la plantilla `oc_seguimiento`; la usan la bandeja (borrador) y el trabajador (envío)."""
    return {
        "proveedor": str(fila.proveedor),
        "numero": str(fila.numero),
        "empresa": str(fila.empresa),
        "fecha_envio": texto_fecha(fila.fecha_envio),
        "fecha_esperada": texto_fecha(fila.fecha_esperada),
        "pendiente": pendiente,
        "nota": nota or "",
        "firmante": str(fila.firmante or fila.empresa),
        "correo_firmante": str(fila.correo_firmante or ""),
    }


async def seguimientos(
    sesion: AsyncSession, orden_id: UUID | None = None, *, limpiar: Callable[[str, str], str] | None = None
) -> list[Seguimiento]:
    """Las OC en camino que piden atención hoy: atrasadas (con su borrador de correo) o que llegan hoy (recordar la recepción).

    `limpiar(campo, valor)` pasa cada campo del borrador antes de armarlo: Abasto recorta así la nota y los nombres de la pyme
    (05 RF-ABA-063.CA4). La bandeja y el correo que sale usan los campos tal cual."""
    dia = hoy()
    lista = []
    for f in await sesion.execute(_EN_CAMINO, {"abiertas": list(ESTADOS_EN_CAMINO), "id": orden_id}):
        if f.es_atrasada:
            tipo: Tipo = "atrasada"
        elif f.fecha_esperada is not None and f.fecha_esperada <= dia:
            tipo = "llega_hoy"
        else:
            continue
        falta = await pendiente(sesion, f.id)
        asunto = texto = None
        if tipo == "atrasada":
            campos = datos_del_correo(f, falta, f.seguimiento_nota)
            if limpiar is not None:
                campos = {campo: limpiar(campo, valor) for campo, valor in campos.items()}
            asunto, texto, _ = renderizar("oc_seguimiento", campos)
        lista.append(
            Seguimiento(
                f.id,
                f.numero,
                tipo,
                f.proveedor,
                f.sucursal,
                f.fecha_envio,
                f.fecha_esperada,
                f.correo_pedidos,
                f.seguimiento_enviado_en,
                falta,
                asunto,
                texto,
            )
        )
    lista.sort(key=lambda s: (s.tipo != "atrasada", s.fecha_esperada or dia, s.numero))
    return lista


async def fila_para_correo(sesion: AsyncSession, orden_id: UUID) -> Any:
    return (await sesion.execute(_EN_CAMINO, {"abiertas": list(ESTADOS_EN_CAMINO), "id": orden_id})).first()


async def preparar_seguimiento(sesion: AsyncSession, orden_id: UUID, nota: str | None) -> int:
    """La persona aprieta "Enviar al proveedor": guarda la nota y deja el correo para el trabajador. Devuelve el número de OC."""
    fila = (
        await sesion.execute(
            text(
                "SELECT o.numero, o.es_atrasada, o.estado, pv.correo_pedidos FROM abasto.orden_compra o "
                "JOIN abasto.proveedor pv ON pv.id = o.proveedor_id WHERE o.id = :id FOR UPDATE OF o"
            ),
            {"id": orden_id},
        )
    ).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    if not fila.es_atrasada or fila.estado not in ESTADOS_EN_CAMINO:
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Esta OC no está atrasada.")
    if fila.correo_pedidos is None:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Completa el correo de pedidos del proveedor antes de enviar.")
    await rebotes_oc.exigir_correo_disponible(sesion, str(fila.correo_pedidos), "seguimiento")  # RF-COM-024.CA5
    nota_limpia = (nota or "").strip()[:NOTA_MAX] or None
    await sesion.execute(
        text("UPDATE abasto.orden_compra SET seguimiento_nota = :n WHERE id = :id"), {"id": orden_id, "n": nota_limpia}
    )
    await registrar_auditoria(
        sesion, AccionAuditada.ORDEN_COMPRA_SEGUIMIENTO_ENVIADO, "orden_compra", orden_id, detalle={"con_nota": bool(nota_limpia)}
    )
    return int(fila.numero)
