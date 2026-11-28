"""El correo de la OC que rebota y la pausa del correo de OC de la empresa (04 RF-COM-011.CA6, RF-COM-024.CA4 a CA6; 06
RF-ARQ-010.CA9; spec 2026-11-27-rebotes).

- `al_rebotar` corre en la transacción del webhook con el contexto `sistema` de la empresa del correo: marca la OC enviada como
  `correo_estado = rebotado` sin cambiar su estado, avisa a quien la envió y revisa la pausa.
- `revisar_pausa` cuenta los correos de OC de la empresa en la ventana de días corridos y, desde el umbral, pausa el envío,
  avisa a los Administradores y al super-admin y abre la alerta de plataforma `correo_oc_pausado`.
- `reanudar` es del super-admin (contexto de plataforma): quita la pausa y atiende la alerta.

Todos los cambios quedan auditados. La RLS decide qué se ve: un rebote de una empresa nunca toca a otra.
"""

import json
from decimal import Decimal
from typing import Final, Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.correo.ciclo import destino_rebotado
from abasto_api.errores import CodigoError, ErrorAbasto

TEXTO_PAUSA: Final = (
    "El envío de OC por correo está pausado para tu empresa. Descarga el PDF o el Excel, envíalo tú y márcala como enviada."
)
MIN_REBOTES_PARA_PAUSAR: Final = 3
"""Decisión de la spec 2026-11-27-rebotes, §3: sin este mínimo, una sola dirección mal escrita (1 de 1 envío) pausaría toda la
empresa. El ejemplo de 04 RF-COM-024.CA6 (40 envíos: el 3.° rebote pausa) se cumple igual. TODO(definitiva): confirmar."""
_FRACCION_POR_DEFECTO: Final = Decimal("0.05")
_VENTANA_POR_DEFECTO: Final = 7

_PAUSADA = text("SELECT correo_oc_pausado_en IS NOT NULL FROM abasto.empresa WHERE id = app.empresa_actual()")


async def correo_oc_pausado(sesion: AsyncSession) -> bool:
    """`True` si el envío de OC por correo de la empresa del contexto está pausado (RF-COM-024.CA5)."""
    return bool((await sesion.execute(_PAUSADA)).scalar())


TEXTO_PAUSA_ANULAR: Final = (
    "El envío de OC por correo está pausado para tu empresa: no podemos avisarle al proveedor por correo. Anúlala sin el "
    "aviso y avísale tú por teléfono o WhatsApp para que no la despache."
)
TEXTO_PAUSA_SEGUIMIENTO: Final = (
    "El envío de OC por correo está pausado para tu empresa: no podemos mandarle el seguimiento. Escríbele o llámalo tú."
)
TEXTO_REBOTADO_ANULAR: Final = (
    "El correo de pedidos de este proveedor rebotó hace poco: el aviso no le llegaría. Corrígelo en la ficha del proveedor, "
    "o anúlala sin el aviso y avísale tú por teléfono o WhatsApp para que no la despache."
)
TEXTO_REBOTADO_SEGUIMIENTO: Final = (
    "El correo de pedidos de este proveedor rebotó hace poco: el seguimiento no le llegaría. Corrígelo en la ficha del "
    "proveedor, o escríbele o llámalo tú."
)

PorQueNoSale = Literal["rebote", "destino_rebotado", "pausa"]
"""`rebote`: el correo ya salió y el webhook lo marcó rebotado. `destino_rebotado`: la cola no lo mandó porque la dirección
rebotó hace poco. `pausa`: la cola no lo mandó porque el correo de OC de la empresa está pausado."""


async def exigir_correo_disponible(sesion: AsyncSession, correo: str, para: Literal["anular", "seguimiento"]) -> None:
    """La API no acepta un correo al proveedor que la cola no va a mandar (04 RF-COM-024.CA5; spec 2026-11-27-rebotes, §5):
    con el correo de OC pausado o con la dirección rebotada hace poco, responde 422 con qué hacer y no cambia nada."""
    if await correo_oc_pausado(sesion):
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=TEXTO_PAUSA_ANULAR if para == "anular" else TEXTO_PAUSA_SEGUIMIENTO)
    if await destino_rebotado(sesion, correo):
        raise ErrorAbasto(
            CodigoError.VALIDACION, mensaje=TEXTO_REBOTADO_ANULAR if para == "anular" else TEXTO_REBOTADO_SEGUIMIENTO
        )


_PARA_AVISO = text(
    """
    SELECT o.numero, pv.nombre AS proveedor, coalesce(CAST(:persona AS uuid), o.enviada_por, o.aprobada_por) AS persona
      FROM abasto.orden_compra o JOIN abasto.proveedor pv ON pv.id = o.proveedor_id
     WHERE o.id = :id
    """
)
_NADIE: Final = UUID(int=0)
"""Un causante que no es ninguna persona: así la emisión no quita del aviso a la persona del contexto."""
_POR_QUE = {
    "destino_rebotado": "su correo de pedidos rebotó hace poco",
    "pausa": "el envío de OC por correo está pausado para tu empresa",
}


def _texto_de_falla(tipo: str, causa: PorQueNoSale, numero: object, proveedor: object) -> str:
    if causa == "rebote":
        if tipo == "oc_anulada":
            return (
                f"El aviso a {proveedor} de que anulaste la OC N° {numero} rebotó: no le llegó. Avísale tú por teléfono o "
                "WhatsApp para que no la despache."
            )
        if tipo == "oc_seguimiento":
            return f"El seguimiento de la OC N° {numero} a {proveedor} rebotó: no le llegó. Escríbele o llámalo tú."
        return (
            f"El correo de la OC N° {numero} a {proveedor} rebotó: no le llegó. Revisa el correo de pedidos del proveedor y "
            "envíasela por otro medio."
        )
    motivo = _POR_QUE[causa]
    if tipo == "oc_anulada":
        return (
            f"No pudimos avisarle a {proveedor} que anulaste la OC N° {numero}: {motivo}. Avísale tú por teléfono o WhatsApp "
            "para que no la despache."
        )
    if tipo == "oc_seguimiento":
        return f"No enviamos el seguimiento de la OC N° {numero} a {proveedor}: {motivo}. Escríbele o llámalo tú."
    return (
        f"No enviamos por correo la OC N° {numero} a {proveedor}: {motivo}. Descarga el PDF o el Excel, envíaselo tú por "
        "otro medio y márcala como enviada."
    )


async def avisar_envio_fallido(
    sesion: AsyncSession,
    orden_id: UUID,
    tipo: str = "oc_proveedor",
    causa: PorQueNoSale = "rebote",
    persona: UUID | None = None,
    *,
    avisar_al_causante: bool = False,
) -> None:
    """`oc.envio_fallido` a quien pidió el correo: `persona` (quien anuló o envió el seguimiento) o, si falta, a quien envió la
    OC o la aprobó. El texto dice qué correo no salió y qué hacer; no lleva la dirección.

    Con `avisar_al_causante`, la persona del contexto (quien disparó el trabajo) también recibe el aviso: la emisión no le avisa
    al causante (01 RF-PLAT-113.CA2), y este aviso es justamente para esa persona."""
    from abasto_api.avisos.emision import ContenidoEvento, emitir_evento  # noqa: PLC0415 -- avisos importa trabajos.correo

    fila = (await sesion.execute(_PARA_AVISO, {"id": orden_id, "persona": persona})).first()
    if fila is None or fila.persona is None:
        return
    proceso = "oc_rebote" if tipo == "oc_proveedor" else tipo
    contenido = ContenidoEvento(
        proceso_id=f"{proceso}:{orden_id}",
        texto=_texto_de_falla(tipo, causa, fila.numero, fila.proveedor),
        entidad="orden_compra",
        entidad_id=orden_id,
        personas=(UUID(str(fila.persona)),),
        causante_id=_NADIE if avisar_al_causante else None,
    )
    await emitir_evento(sesion, "oc.envio_fallido", contenido)


_ENVIO = text("SELECT plantilla, entidad, entidad_id FROM abasto.envio_correo WHERE id = :id")
_MARCAR_OC = text(
    "UPDATE abasto.orden_compra SET correo_estado = 'rebotado' WHERE id = :id AND correo_estado = 'enviado' "
    "AND (estado = 'anulada') = :anulada RETURNING estado"
)
_ANULADA = text("SELECT 1 FROM abasto.orden_compra WHERE id = :id AND estado = 'anulada'")
_ACCION_QUE_LO_PIDIO = {"oc_anulada": Accion.ORDEN_COMPRA_ANULADA, "oc_seguimiento": Accion.ORDEN_COMPRA_SEGUIMIENTO_ENVIADO}
_QUIEN_LO_PIDIO = text(
    "SELECT actor_usuario_id FROM abasto.auditoria WHERE entidad = 'orden_compra' AND entidad_id = :id AND accion = :accion "
    "ORDER BY instante DESC LIMIT 1"
)


async def al_rebotar(sesion: AsyncSession, envio_id: UUID) -> None:
    """Lo que un rebote o una queja de un correo de OC cambia en la empresa del contexto (`sistema`).

    El correo de la OC (`oc_proveedor`) y el aviso de anulación (`oc_anulada`) dejan la OC con `correo_estado = rebotado`,
    auditado; los tres correos de OC (también el seguimiento) avisan `oc.envio_fallido` a quien lo pidió."""
    envio = (await sesion.execute(_ENVIO, {"id": envio_id})).first()
    if envio is None or envio.entidad != "orden_compra":
        return
    tipo = str(envio.plantilla)
    if tipo in ("oc_proveedor", "oc_anulada", "oc_seguimiento") and envio.entidad_id is not None:
        orden_id = UUID(str(envio.entidad_id))
        avisar = tipo == "oc_seguimiento"
        if tipo != "oc_seguimiento":
            marcada = (await sesion.execute(_MARCAR_OC, {"id": orden_id, "anulada": tipo == "oc_anulada"})).first()
            if marcada is not None:
                await registrar_auditoria(
                    sesion,
                    Accion.ORDEN_COMPRA_CORREO_REBOTADO,
                    "orden_compra",
                    orden_id,
                    {"id": orden_id, "estado": marcada.estado, "correo_estado": "enviado"},
                    {"id": orden_id, "estado": marcada.estado, "correo_estado": "rebotado"},
                    {"envio_correo_id": str(envio_id), "correo": tipo},
                )
                avisar = True
            elif tipo == "oc_proveedor" and (await sesion.execute(_ANULADA, {"id": orden_id})).first() is not None:
                avisar = True  # rebote tardío de una OC ya anulada: no cambia la OC, pero quien la envió debe saberlo
        if avisar:
            persona = None
            if (accion := _ACCION_QUE_LO_PIDIO.get(tipo)) is not None:
                persona = (await sesion.execute(_QUIEN_LO_PIDIO, {"id": orden_id, "accion": accion.value})).scalar()
            await avisar_envio_fallido(sesion, orden_id, tipo, "rebote", None if persona is None else UUID(str(persona)))
    await revisar_pausa(sesion)


_CONTEO = text(
    """
    SELECT count(*) FILTER (WHERE estado IN ('enviado', 'rebotado')) AS envios,
           count(*) FILTER (WHERE estado = 'rebotado') AS rebotes,
           coalesce((app.configuracion_vigente('correo_oc_quejas_max_fraccion') #>> '{}')::numeric, :fraccion) AS fraccion,
           coalesce((app.configuracion_vigente('correo_oc_quejas_ventana_dias_corridos') #>> '{}')::int, :ventana) AS ventana
      FROM abasto.envio_correo
     WHERE empresa_id = app.empresa_actual() AND entidad = 'orden_compra'
       AND creado_en > now() - make_interval(days => coalesce(
               (app.configuracion_vigente('correo_oc_quejas_ventana_dias_corridos') #>> '{}')::int, :ventana))
       AND creado_en > coalesce(
               (SELECT max(a.atendida_en) FROM abasto.alerta_plataforma a
                 WHERE a.empresa_id = app.empresa_actual() AND a.tipo = 'correo_oc_pausado' AND a.estado = 'atendida'),
               '-infinity')
    """
)
"""Los correos de OC de la ventana, desde la última reanudación (la alerta `correo_oc_pausado` atendida): reanudar parte de
cero, así los rebotes de antes de la pausa no vuelven a pausar con un solo rebote nuevo."""
_PAUSAR = text(
    "UPDATE abasto.empresa SET correo_oc_pausado_en = now() WHERE id = app.empresa_actual() AND correo_oc_pausado_en IS NULL "
    "RETURNING id"
)
_ABRIR_ALERTA = text(
    "INSERT INTO abasto.alerta_plataforma (empresa_id, tipo, detalle) "
    "VALUES (app.empresa_actual(), 'correo_oc_pausado', CAST(:detalle AS jsonb)) ON CONFLICT DO NOTHING"
)


def supera_el_umbral(rebotes: int, envios: int, fraccion: Decimal) -> bool:
    """RF-COM-024.CA4 y CA6 con el mínimo de la spec: 3 / 40 pausa (0,075 > 0,05); 2 / 40 no (0,05 no supera)."""
    return rebotes >= MIN_REBOTES_PARA_PAUSAR and envios > 0 and Decimal(rebotes) > fraccion * envios


async def revisar_pausa(sesion: AsyncSession) -> bool:
    """Pausa el correo de OC de la empresa del contexto si sus rebotes y quejas superan el umbral. `True` si la pausó ahora."""
    from abasto_api.avisos.emision import ContenidoEvento, emitir_evento  # noqa: PLC0415 -- avisos importa trabajos.correo

    conteo = (await sesion.execute(_CONTEO, {"fraccion": _FRACCION_POR_DEFECTO, "ventana": _VENTANA_POR_DEFECTO})).one()
    envios, rebotes = int(conteo.envios), int(conteo.rebotes)
    if not supera_el_umbral(rebotes, envios, Decimal(conteo.fraccion)):
        return False
    pausada = (await sesion.execute(_PAUSAR)).first()
    if pausada is None:
        return False  # ya estaba pausada: no se repite nada
    empresa_id = UUID(str(pausada.id))
    detalle = {"rebotes": rebotes, "envios": envios, "ventana_dias": int(conteo.ventana)}
    await registrar_auditoria(
        sesion,
        Accion.EMPRESA_CORREO_OC_PAUSADO,
        "empresa",
        empresa_id,
        {"id": empresa_id, "correo_oc_pausado": False},
        {"id": empresa_id, "correo_oc_pausado": True},
        detalle,
    )
    await sesion.execute(_ABRIR_ALERTA, {"detalle": json.dumps(detalle)})
    texto = (
        f"Pausamos el envío de órdenes de compra por correo de tu empresa: rebotaron o se marcaron como no deseados {rebotes} "
        f"de {envios} correos de OC de los últimos {int(conteo.ventana)} días. Mientras tanto, descarga el PDF o el Excel y "
        "envíalas tú. El equipo de Abasto revisa el caso para reanudarlo."
    )
    contenido = ContenidoEvento(
        proceso_id=f"correo_oc_pausado:{empresa_id}", texto=texto, entidad="empresa", entidad_id=empresa_id
    )
    await emitir_evento(sesion, "oc.correo_pausado", contenido)
    return True


_PAUSA_PARA_REANUDAR = text("SELECT correo_oc_pausado_en FROM abasto.empresa WHERE id = :id FOR UPDATE")
_REANUDAR = text("UPDATE abasto.empresa SET correo_oc_pausado_en = NULL WHERE id = :id")
_ATENDER_ALERTA = text(
    "UPDATE abasto.alerta_plataforma SET estado = 'atendida', atendida_en = now(), atendida_por = app.usuario_actual(), "
    "nota = :nota WHERE empresa_id = :id AND tipo = 'correo_oc_pausado' AND estado = 'abierta'"
)


async def reanudar(sesion: AsyncSession, empresa_id: UUID, nota: str | None) -> None:
    """El super-admin reanuda el envío de OC por correo (01 RF-ADM-030.CA2; 04 RF-COM-024.CA5). 409 si no estaba pausado."""
    fila = (await sesion.execute(_PAUSA_PARA_REANUDAR, {"id": empresa_id})).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    if fila.correo_oc_pausado_en is None:
        raise ErrorAbasto(
            CodigoError.TRANSICION_NO_PERMITIDA, mensaje="El envío de OC por correo de esta empresa no está pausado."
        )
    await sesion.execute(_REANUDAR, {"id": empresa_id})
    await sesion.execute(_ATENDER_ALERTA, {"id": empresa_id, "nota": nota or "Reanudado el envío de OC por correo"})
    await registrar_auditoria(
        sesion,
        Accion.EMPRESA_CORREO_OC_REANUDADO,
        "empresa",
        empresa_id,
        {"id": empresa_id, "correo_oc_pausado": True},
        {"id": empresa_id, "correo_oc_pausado": False},
        {"empresa_id": str(empresa_id), "nota": nota},
        sin_empresa=True,
    )
