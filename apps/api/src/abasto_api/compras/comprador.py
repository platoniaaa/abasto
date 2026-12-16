"""El comprador digital: Abasto revisa los datos, arma órdenes y las envía con aprobación (05 §3.15, etapa 2 de autonomía).

Decisión del fundador del 13-11-2026. Dos reglas no se negocian:

1. Las cantidades y los montos los calcula el motor (`resultado_motor`) y los ajusta una persona (`orden_compra_linea`); aquí
   no se calcula ninguna cantidad ni ningún monto, solo se suman los montos de línea que dejó la base para el resumen.
2. Nada sale al proveedor sin que una persona con `ordenes_compra.aprobar` apriete "Dale, aprobar y enviar" (o «Dale, envíala»
   en la pregunta de Abasto, `compras.preguntas`). La revisión diaria
   deja borradores con `origen = 'abastin'`; aprobar sigue el ciclo de la OC de 04 (`ordenes.aprobar`) y el correo lo manda el
   trabajador (`correo.enviar`, tipo `oc_proveedor`), que deja la OC `enviada` solo cuando el correo salió.

Cada función corre en la transacción que recibe: la de la ruta (contexto de la persona) o la del trabajador (rol `sistema`).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Final, Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.compras import ordenes, proveedor_confirma, rebotes_oc, servicio
from abasto_api.correo.lista_permitida import validar_destinatario
from abasto_api.correo.mensaje import ErrorDestinatario
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.planes import ClaveFuncion, funcion_habilitada
from abasto_motor.reposicion import TEXTO_MOTIVO, Parametros

ORIGEN_ABASTIN: Final = "abastin"
ESTADOS_PROPUESTA: Final = ("borrador", "por_aprobar")
ESTADOS_BANDEJA: Final = (*ESTADOS_PROPUESTA, "aprobada")
"""La bandeja muestra también las aprobadas que todavía no salen (falta el correo del proveedor o el envío falló)."""
ESTADOS_RESERVAN: Final = ("borrador", "por_aprobar", "aprobada")
"""Una OC en estos estados ya tiene el producto pedido aunque no sea tránsito: Abasto no lo vuelve a proponer."""
NIVEL_SERVICIO_DEFECTO: Final = 0.95
MOTIVO_SIN_COMPRA: Final = "Abasto ya no la calcula: el cálculo de hoy no pide comprar estos productos."

Disparo = Literal["automatica", "manual"]


def texto_clp(monto: Decimal | float) -> str:
    """`$480.000`: solo formato, el monto viene de la base."""
    return "$" + f"{round(Decimal(str(monto))):,}".replace(",", ".")


def texto_fecha(valor: date | None) -> str:
    return "—" if valor is None else valor.strftime("%d-%m-%Y")


@dataclass(frozen=True)
class Revision:
    corrida_id: UUID | None
    ordenes: tuple[UUID, ...] = ()
    atrasadas: tuple[UUID, ...] = ()
    motivo: str | None = None
    """Por qué no hubo cálculo (faltan datos), en palabras."""
    avisos: tuple[Any, ...] = ()
    """Los `aprobacion.Aviso` por entregar después de confirmar (canal correo o WhatsApp)."""
    novedades: tuple[Any, ...] = ()
    """Los `proveedor_confirma.AvisoDueno` de atraso por WhatsApp, también después de confirmar."""
    preguntas: tuple[Any, ...] = ()
    """Las `preguntas.PreguntaPreparada` que Abasto hizo en esta revisión (las de hoy que ya existían no se repiten)."""
    esperas: Mapping[UUID, tuple[str, ...]] = field(default_factory=dict)
    """Las líneas «La orden a X espera tu respuesta hace N días», por persona."""


async def parametros_de_la_empresa(sesion: AsyncSession) -> Parametros:
    """El nivel de servicio que eligió la persona en el arranque (OB15); sin respuesta rige el 95% (el mismo de la web).

    Las políticas por segmento, proveedor o producto (`politica_asignada`) las resuelve el motor sobre este nivel (RF-MOT-075).
    """
    fila = (await sesion.execute(text("SELECT respuestas FROM abasto.onboarding LIMIT 1"))).first()
    nivel = NIVEL_SERVICIO_DEFECTO
    if fila is not None and isinstance(fila.respuestas, dict):
        valor = (fila.respuestas.get("OB15") or {}).get("nivel_servicio")
        try:
            nivel = float(valor) if valor else nivel
        except TypeError, ValueError:
            nivel = NIVEL_SERVICIO_DEFECTO
    return Parametros(min(max(nivel, 0.5), 0.999), 90, 14)


_RESERVADOS = text(
    """
    SELECT r.id FROM abasto.resultado_motor r
     WHERE r.corrida_id = :corrida AND r.proveedor_id IS NOT NULL AND r.sugerido > 0
       AND NOT EXISTS (
           SELECT 1 FROM abasto.orden_compra o JOIN abasto.orden_compra_linea l ON l.orden_compra_id = o.id
            WHERE l.producto_id = r.producto_id AND o.sucursal_destino_id = r.sucursal_id AND l.tipo_linea = 'reposicion'
              AND o.estado = ANY(CAST(:reservan AS text[])) AND NOT (o.origen = 'abastin' AND o.estado = 'borrador'))
    """
)


async def revisar(sesion: AsyncSession, disparo: Disparo) -> Revision:
    """La revisión de Abasto: calcula con los datos vigentes, marca atrasos y rehace sus borradores (05 RF-ABA-140).

    Los productos que ya están en una OC de una persona, en una OC que espera aprobación o en una aprobada no se vuelven a
    proponer (lo enviado ya cuenta como tránsito en el motor). Los borradores de Abasto que el cálculo de hoy deja sin compra
    se anulan con su motivo.
    """
    from abasto_api.compras import seguimiento  # evita el ciclo comprador ↔ seguimiento

    # El candado de empresa de armar_ordenes, tomado antes de tocar órdenes o insertar resultados: así la revisión no queda
    # con filas de producto u órdenes tomadas esperando el candado que ya tiene «Quitar el ejemplo» (ni al revés).
    await sesion.execute(text("SELECT pg_advisory_xact_lock(hashtext(CAST(app.empresa_actual() AS text)))"))
    atrasadas = await seguimiento.marcar_atrasadas(sesion)
    novedades = tuple(await proveedor_confirma.avisos_de_atraso(sesion, atrasadas))
    try:
        # La revisión automática corre en el trabajador y puede esperar al motor más que una ruta.
        espera = servicio.ESPERA_DURANTE_EL_MOTOR if disparo == "automatica" else servicio.ESPERA_DEL_MOTOR_EN_LA_API
        corrida_id = await servicio.correr_calculo(sesion, await parametros_de_la_empresa(sesion), espera=espera)
    except ErrorAbasto as error:
        if error.codigo is not CodigoError.VALIDACION:
            raise
        await _cerrar_revision(sesion, disparo, None, ())
        return Revision(None, (), atrasadas, error.mensaje, novedades=novedades)
    propias = [
        f.id
        for f in await sesion.execute(
            text("SELECT id FROM abasto.orden_compra WHERE origen = 'abastin' AND estado = 'borrador' FOR UPDATE")
        )
    ]
    if propias:
        await sesion.execute(
            text(
                "DELETE FROM abasto.orden_compra_linea WHERE orden_compra_id = ANY(CAST(:ids AS uuid[])) "
                "AND tipo_linea = 'reposicion'"
            ),
            {"ids": [str(x) for x in propias]},
        )
    seleccion = [f.id for f in await sesion.execute(_RESERVADOS, {"corrida": corrida_id, "reservan": list(ESTADOS_RESERVAN)})]
    # Abasto nunca marca «Entiendo que es provisional»: las referenciales quedan para que la persona decida.
    armadas = (await servicio.armar_ordenes(sesion, seleccion, origen=ORIGEN_ABASTIN)).ordenes if seleccion else []
    for orden_id in propias:
        if orden_id not in armadas:
            await ordenes.anular(sesion, orden_id, MOTIVO_SIN_COMPRA)
    from abasto_api.compras import aprobacion  # evita el ciclo comprador ↔ aprobacion

    armadas = await aprobacion.aplicar_monto_maximo(sesion, armadas)
    await _avisar_propuestas(sesion, [x for x in armadas if x not in propias])
    # Abasto pregunta por cada orden lista al encargado de compras (05 RF-ABA-152); la misma pregunta no se repite el mismo día.
    from abasto_api.compras import preguntas  # evita el ciclo comprador ↔ preguntas

    preparacion = await preguntas.preparar(sesion)
    await _cerrar_revision(sesion, disparo, corrida_id, armadas)
    return Revision(
        corrida_id,
        tuple(armadas),
        atrasadas,
        avisos=tuple(aprobacion.avisos_de(preparacion.preguntas)),
        novedades=novedades,
        preguntas=preparacion.preguntas,
        esperas=preparacion.esperas,
    )


async def _avisar_propuestas(sesion: AsyncSession, armadas: Sequence[UUID]) -> None:
    """Aviso «orden lista para aprobar» (con push a quien lo activó, proto/pwa) por cada propuesta nueva de Abasto.

    Solo las nuevas: un borrador que Abasto rehace no vuelve a avisar. Usa el mismo `proceso_id` que
    `ordenes.pedir_aprobacion`, así mandarla a aprobación a mano después no duplica el aviso. Quien pidió la revisión a
    mano no se avisa a sí mismo (lo quita `resolver_destinatarios`); en la revisión diaria del trabajador avisa a todos.
    """
    if not armadas:
        return
    from abasto_api.avisos.emision import ContenidoEvento, emitir_evento  # noqa: PLC0415 -- evita el ciclo con avisos

    for propuesta in await propuestas(sesion):
        if propuesta.id not in armadas or propuesta.estado not in ESTADOS_PROPUESTA:
            continue
        await emitir_evento(
            sesion,
            "oc.por_aprobar",
            ContenidoEvento(
                proceso_id=f"oc.por_aprobar:{propuesta.id}",
                texto=f"Abasto dejó la OC N° {propuesta.numero} lista para tu aprobación.",
                entidad="orden_compra",
                entidad_id=propuesta.id,
            ),
        )


async def _cerrar_revision(sesion: AsyncSession, disparo: Disparo, corrida_id: UUID | None, armadas: Sequence[UUID]) -> None:
    await sesion.execute(text("UPDATE abasto.empresa SET abastin_revision_ultima_en = now() WHERE id = app.empresa_actual()"))
    await registrar_auditoria(
        sesion,
        AccionAuditada.ABASTIN_REVISION_HECHA,
        "empresa",
        None,
        detalle={"disparo": disparo, "corrida_id": corrida_id, "ordenes": [str(x) for x in armadas]},
    )


# ------------------------------------------------------------------------------------------------------------- bandeja


@dataclass
class LineaPropuesta:
    id: UUID
    revision: int
    codigo: str
    descripcion: str
    cantidad: Decimal
    cantidad_sugerida: Decimal | None
    costo_unitario_clp: Decimal
    monto_linea_clp: Decimal
    motivo_cambio: str | None
    motivo_texto: str | None
    riesgo_de_quiebre: bool
    dias_para_agotar: Decimal | None
    explicacion: list[str]


@dataclass
class Propuesta:
    id: UUID
    revision: int
    numero: int
    estado: str
    proveedor_id: UUID
    proveedor: str
    sucursal: str
    monto_total_clp: Decimal
    correo_pedidos: str | None
    correo_estado: str | None
    creado_en: datetime
    canal_pedido: str = "correo"
    lineas: list[LineaPropuesta] = field(default_factory=list)


_PROPUESTAS = text(
    """
    SELECT o.id, o.revision, o.numero, o.estado, o.proveedor_id, pv.nombre AS proveedor, s.nombre AS sucursal,
           o.monto_total_clp, pv.correo_pedidos, o.correo_estado, o.creado_en, pv.canal_pedido
      FROM abasto.orden_compra o
      JOIN abasto.proveedor pv ON pv.id = o.proveedor_id
      JOIN abasto.sucursal s ON s.id = o.sucursal_destino_id
     WHERE o.origen = 'abastin' AND o.estado = ANY(CAST(:estados AS text[]))
       AND (CAST(:id AS uuid) IS NULL OR o.id = CAST(:id AS uuid))
     ORDER BY o.monto_total_clp DESC, o.numero
    """
)
_LINEAS = text(
    """
    SELECT l.orden_compra_id, l.id, l.revision, p.codigo, coalesce(p.descripcion, '') AS descripcion, l.cantidad,
           l.cantidad_sugerida, l.costo_unitario_clp, l.monto_linea_clp, l.motivo_cambio, r.motivo,
           coalesce(r.es_riesgo_quiebre, false) AS riesgo, r.dias_para_agotar,
           coalesce(r.explicacion, ARRAY[]::text[]) AS explicacion
      FROM abasto.orden_compra_linea l
      JOIN abasto.producto p ON p.id = l.producto_id
      LEFT JOIN abasto.resultado_motor r ON r.id = l.resultado_motor_id
     WHERE l.orden_compra_id = ANY(CAST(:ordenes AS uuid[]))
     ORDER BY coalesce(r.es_riesgo_quiebre, false) DESC, l.monto_linea_clp DESC, p.codigo
    """
)


async def propuestas(sesion: AsyncSession, orden_id: UUID | None = None) -> list[Propuesta]:
    """Las OC que propuso Abasto y siguen esperando a una persona, con la explicación del motor de cada línea."""
    filas = (await sesion.execute(_PROPUESTAS, {"estados": list(ESTADOS_BANDEJA), "id": orden_id})).all()
    lista = {f.id: Propuesta(**f._mapping) for f in filas}
    if not lista:
        return []
    for x in await sesion.execute(_LINEAS, {"ordenes": [str(i) for i in lista]}):
        lista[x.orden_compra_id].lineas.append(
            LineaPropuesta(
                id=x.id,
                revision=x.revision,
                codigo=x.codigo,
                descripcion=x.descripcion,
                cantidad=x.cantidad,
                cantidad_sugerida=x.cantidad_sugerida,
                costo_unitario_clp=x.costo_unitario_clp,
                monto_linea_clp=x.monto_linea_clp,
                motivo_cambio=x.motivo_cambio,
                motivo_texto=None if x.motivo is None else TEXTO_MOTIVO.get(x.motivo, x.motivo),
                riesgo_de_quiebre=x.riesgo,
                dias_para_agotar=x.dias_para_agotar,
                explicacion=list(x.explicacion),
            )
        )
    return list(lista.values())


def resumen(lista: Sequence[Propuesta]) -> str:
    """«3 órdenes listas: Proveedor A $480.000, …»: las que esperan aprobación, con el monto de cada OC tal cual."""
    lista = [p for p in lista if p.estado in ESTADOS_PROPUESTA]
    if not lista:
        return "No tengo órdenes nuevas para proponerte."
    partes = ", ".join(f"{p.proveedor} {texto_clp(p.monto_total_clp)}" for p in lista)
    cuantas = "1 orden lista" if len(lista) == 1 else f"{len(lista)} órdenes listas"
    return f"{cuantas}: {partes}."


async def _propuesta_bloqueada(sesion: AsyncSession, orden_id: UUID) -> Any:
    fila = (
        await sesion.execute(
            text("SELECT id, estado, origen FROM abasto.orden_compra WHERE id = :id FOR UPDATE"), {"id": orden_id}
        )
    ).first()
    if fila is None or fila.origen != ORIGEN_ABASTIN:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return fila


EstadoEnvio = Literal[
    "en_cola", "falta_correo", "whatsapp", "falta_whatsapp", "portal", "falta_portal", "portal_no_disponible",
    "sin_envio_en_plan", "correo_pausado",
]  # fmt: skip
"""`en_cola`: el correo va al trabajador. `whatsapp` y `portal`: sigue la ruta. `falta_*`: falta el dato. `sin_envio_en_plan`:
el plan gratis no tiene que Abasto envíe el pedido; la OC queda aprobada y la persona la envía desde Órdenes.
`correo_pausado`: el envío de OC por correo de la empresa está pausado por rebotes o quejas (04 RF-COM-024.CA5); la OC queda
aprobada y no se encola nada."""


@dataclass(frozen=True)
class Envio:
    estado: EstadoEnvio
    orden_id: UUID
    numero: int


async def aprobar(sesion: AsyncSession, orden_id: UUID, usuario_id: UUID, revision: int | None = None) -> Envio:
    """ "Dale": aprueba con el ciclo de 04 (RF-COM-007) y deja el correo listo para encolar (RF-COM-011).

    La ruta exige `ordenes_compra.aprobar` (solo el Administrador). Si el proveedor no tiene correo de pedidos, la OC queda
    `aprobada` y la respuesta pide completarlo; nada sale. `revision` es la que vio la persona: 412 si la OC cambió después.
    """
    await _propuesta_bloqueada(sesion, orden_id)
    await ordenes.aprobar(sesion, orden_id, usuario_id, revision)  # exige el monto máximo y quema el enlace (origen `abastin`)
    if not await funcion_habilitada(sesion, ClaveFuncion.ENVIO_PEDIDOS_PROVEEDOR):
        numero = (
            await sesion.execute(text("SELECT numero FROM abasto.orden_compra WHERE id = :id"), {"id": orden_id})
        ).scalar_one()
        return Envio("sin_envio_en_plan", orden_id, int(numero))
    return await preparar_envio(sesion, orden_id)


async def quemar_enlace(sesion: AsyncSession, orden_id: UUID) -> None:
    """Aprobar o descartar por cualquier camino deja sin efecto el enlace del canal (un solo uso, 05 §3.15.2)."""
    await sesion.execute(
        text("UPDATE abasto.orden_compra SET aprobacion_token_hash = NULL, aprobacion_token_vence_en = NULL WHERE id = :id"),
        {"id": orden_id},
    )


async def preparar_envio(sesion: AsyncSession, orden_id: UUID) -> Envio:
    """Según el canal del proveedor. Correo: deja `correo_estado = 'pendiente'` y `correo_para` del maestro; nadie escribe el
    destinatario (RF-COM-024). WhatsApp y portal: la OC sigue `aprobada` y la ruta continúa por ese canal."""
    fila = (
        await sesion.execute(
            text(
                "SELECT o.numero, o.estado, o.correo_estado, pv.correo_pedidos, pv.canal_pedido, pv.whatsapp_pedidos, "
                "pv.portal_url FROM abasto.orden_compra o "
                "JOIN abasto.proveedor pv ON pv.id = o.proveedor_id WHERE o.id = :id FOR UPDATE OF o"
            ),
            {"id": orden_id},
        )
    ).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    if fila.estado != "aprobada":
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Solo una OC aprobada se envía al proveedor.")
    if fila.correo_estado == "pendiente" and (fila.canal_pedido in ("whatsapp", "portal") or fila.correo_pedidos is None):
        # La OC estaba en cola para un correo que ya no es el del proveedor: no debe salir a esa dirección.
        await sesion.execute(
            text("UPDATE abasto.orden_compra SET correo_estado = NULL, correo_para = NULL WHERE id = :id"), {"id": orden_id}
        )
    if fila.canal_pedido == "whatsapp":
        return Envio("whatsapp" if fila.whatsapp_pedidos else "falta_whatsapp", orden_id, fila.numero)
    if fila.canal_pedido == "portal":
        if not await proveedor_confirma.portal_disponible(sesion):
            return Envio("portal_no_disponible", orden_id, fila.numero)
        return Envio("portal" if fila.portal_url else "falta_portal", orden_id, fila.numero)
    if await rebotes_oc.correo_oc_pausado(sesion):
        return Envio("correo_pausado", orden_id, fila.numero)
    if fila.correo_pedidos is None:
        return Envio("falta_correo", orden_id, fila.numero)
    # También si ya estaba pendiente: el destinatario es el correo de pedidos de ahora, no el de cuando se aprobó por primera vez.
    await sesion.execute(
        text("UPDATE abasto.orden_compra SET correo_estado = 'pendiente', correo_para = :c WHERE id = :id"),
        {"id": orden_id, "c": fila.correo_pedidos},
    )
    return Envio("en_cola", orden_id, fila.numero)


async def rechazar(sesion: AsyncSession, orden_id: UUID, motivo: str) -> None:
    """La persona descarta la propuesta: la OC queda anulada con su motivo, que Abasto muestra en la actividad."""
    await _propuesta_bloqueada(sesion, orden_id)
    await quemar_enlace(sesion, orden_id)
    await ordenes.anular(sesion, orden_id, motivo)


async def cambiar_correo_proveedor(sesion: AsyncSession, proveedor_id: UUID, correo: str | None) -> str | None:
    """El correo de pedidos del proveedor (02, 04 RF-COM-011.CA4), auditado. Vacío lo borra."""
    nuevo = None
    if correo:
        try:
            nuevo = validar_destinatario(correo)
        except ErrorDestinatario:
            raise ErrorAbasto(
                CodigoError.VALIDACION, mensaje="Escribe un solo correo, por ejemplo pedidos@proveedor.cl."
            ) from None
    antes = (
        await sesion.execute(
            text("SELECT correo_pedidos FROM abasto.proveedor WHERE id = :id AND eliminado_en IS NULL FOR UPDATE"),
            {"id": proveedor_id},
        )
    ).first()
    if antes is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    await sesion.execute(text("UPDATE abasto.proveedor SET correo_pedidos = :c WHERE id = :id"), {"id": proveedor_id, "c": nuevo})
    await registrar_auditoria(
        sesion,
        AccionAuditada.PROVEEDOR_CORREO_CAMBIADO,
        "proveedor",
        proveedor_id,
        # La auditoría no guarda correos (06 RF-SEG-023): solo si había uno y si quedó uno.
        {"tiene_correo_pedidos": antes.correo_pedidos is not None},
        {"tiene_correo_pedidos": nuevo is not None},
    )
    return nuevo


async def proveedores(sesion: AsyncSession) -> Sequence[Any]:
    return (
        await sesion.execute(
            text(
                "SELECT id, codigo, nombre, plazo_declarado_dias_corridos AS plazo_dias, correo_pedidos, canal_pedido, "
                "whatsapp_pedidos, portal_url FROM abasto.proveedor "
                "WHERE eliminado_en IS NULL ORDER BY nombre, codigo"
            )
        )
    ).all()


# ----------------------------------------------------------------------------------------------------------- actividad


async def configuracion(sesion: AsyncSession) -> Any:
    return (
        await sesion.execute(
            text(
                "SELECT abastin_revision_hora AS hora, abastin_revision_ultima_en AS ultima_en FROM abasto.empresa "
                "WHERE id = app.empresa_actual()"
            )
        )
    ).one()


async def fijar_hora(sesion: AsyncSession, hora: int | None) -> None:
    await sesion.execute(
        text("UPDATE abasto.empresa SET abastin_revision_hora = :h WHERE id = app.empresa_actual()"), {"h": hora}
    )


_ACTIVIDAD = text(
    """
    SELECT count(*) AS propuestas,
           count(*) FILTER (WHERE aprobada_en IS NOT NULL) AS aprobadas,
           count(*) FILTER (WHERE estado IN ('enviada', 'recepcion_parcial', 'cerrada', 'cerrada_con_faltante')) AS enviadas,
           count(*) FILTER (WHERE estado = 'anulada') AS descartadas,
           count(*) FILTER (WHERE estado IN ('borrador', 'por_aprobar')) AS esperando,
           coalesce(sum(monto_total_clp) FILTER (WHERE estado IN ('enviada', 'recepcion_parcial', 'cerrada',
                                                                 'cerrada_con_faltante')), 0) AS gasto_clp
      FROM abasto.orden_compra WHERE origen = 'abastin' AND creado_en >= :desde
    """
)
_RECIENTES = text(
    """
    SELECT o.id, o.numero, o.estado, pv.nombre AS proveedor, o.monto_total_clp, o.creado_en, o.aprobada_en, o.enviada_en,
           ua.nombre AS aprobada_por, o.motivo_rechazo, o.correo_estado, o.es_atrasada
      FROM abasto.orden_compra o
      JOIN abasto.proveedor pv ON pv.id = o.proveedor_id
      LEFT JOIN abasto.usuario ua ON ua.id = o.aprobada_por
     WHERE o.origen = 'abastin' AND o.creado_en >= :desde AND NOT (o.estado = 'anulada' AND o.motivo_rechazo = :sin_compra)
     ORDER BY o.creado_en DESC, o.numero DESC LIMIT 30
    """
)


async def actividad(sesion: AsyncSession, desde: datetime) -> tuple[Any, Sequence[Any]]:
    """Qué propuso Abasto, qué se aprobó y envió, y cuánto suman las enviadas (05 RF-ABA-144)."""
    totales = (await sesion.execute(_ACTIVIDAD, {"desde": desde})).one()
    recientes = (await sesion.execute(_RECIENTES, {"desde": desde, "sin_compra": MOTIVO_SIN_COMPRA})).all()
    return totales, recientes
