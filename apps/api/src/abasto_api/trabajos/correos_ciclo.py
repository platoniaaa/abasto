"""Los correos del ciclo de vida en el trabajador Procrastinate (proto/correos, parte 2).

- `correo.diario`: cada `MINUTOS_ENTRE_PASADAS` minutos; desde las 7:00 de America/Santiago revisa cada empresa (contexto de
  sistema de esa empresa, así la RLS la aísla) y manda lo que toque hoy según `correo.programacion`: prueba por vencer o vencida,
  recordatorio de pago, renovación anual, datos sin actualizar y el resumen matutino; al final, el resumen del fundador (contexto
  de plataforma). Cada etapa sale una vez por la clave de `envio_correo.clave_idempotencia`: aunque corra cada media hora
  no repite nada, y si un día no corrió, la ventana de la regla lo manda al siguiente.
- `correo.evento`: lo encola la API después de confirmar un cambio: inicio de la prueba, contratación con transferencia (datos
  para pagar), monto corregido o transferencia reabierta, pago marcado en /plataforma (pago recibido) y entrada desde un
  dispositivo nuevo. Los argumentos llevan ids y el nombre legible del navegador; nunca una dirección, una IP ni un user agent.
  Si un correo queda pendiente (falla temporal del
  proveedor, u otra ejecución lo tiene tomado), el trabajo lanza `ErrorEventoPendiente` y procrastinate lo reintenta pasado el
  plazo de toma (`ESPERA_REINTENTO_EVENTO`), hasta `MAX_INTENTOS` ejecuciones; lo ya enviado no se repite por la clave.
- El resumen matutino y el del fundador salen solo entre las 7:00 y las 10:00 de Santiago.

Los números (días, montos en UF de `condiciones`, cuentas del motor) salen de la base; nada lo escribe la IA.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any, Final, Literal
from uuid import UUID

import procrastinate
from procrastinate import RetryStrategy
from procrastinate.exceptions import AlreadyEnqueued
from procrastinate.job_context import JobContext
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from abasto_api.bd.adaptador import sesion_de_empresa, sesion_de_plataforma
from abasto_api.correo.adaptador import AdaptadorCorreo, crear_adaptador_correo
from abasto_api.correo.ciclo import MAX_INTENTOS, PLAZO_TOMA_MINUTOS, EnvioCiclo, ResultadoCiclo, enviar_del_ciclo
from abasto_api.correo.opciones import OpcionesCorreo
from abasto_api.correo.plantillas import CATEGORIA_OPCIONAL, ZONA_SANTIAGO, limpiar_linea, texto_de_instante
from abasto_api.correo.programacion import (
    DIAS_DISPOSITIVO,
    HORA_RESUMEN_MATUTINO,
    aviso_sin_datos,
    clave_idempotencia,
    en_ventana_matutina,
    etapa_recordatorio_pago,
    etapa_renovacion,
    fecha_local,
    un_anio_despues,
)
from abasto_api.monitoreo import capturar_excepcion
from abasto_api.plataforma import cobro
from abasto_api.registros import obtener_registrador
from abasto_api.solicitud import solicitud_o_nueva
from abasto_api.trabajos.contexto import contexto_de_plataforma_de_trabajo, contexto_de_trabajo

NOMBRE_DIARIO: Final = "correo.diario"
NOMBRE_EVENTO: Final = "correo.evento"
COLA: Final = "correo"
MINUTOS_ENTRE_PASADAS: Final = 30
CORREO_COMPROBANTE: Final = "contacto@abastoapp.cl"
"""TODO(definitiva): la casilla de comprobantes, como clave de `configuracion_plataforma`."""
NOMBRE_PLAN: Final = {"una_sucursal": "1 sucursal", "pago": "Premium", "corporativo": "Corporativo", "prueba": "Prueba"}
CANALES_CON_MENSAJERIA: Final = ("whatsapp", "teams")
ESPERA_REINTENTO_EVENTO: Final = (PLAZO_TOMA_MINUTOS + 5) * 60
"""Segundos entre ejecuciones de `correo.evento`: más que el plazo de toma, para que la fila pendiente se pueda retomar."""
POR_REINTENTAR: Final = frozenset({ResultadoCiclo.PENDIENTE, ResultadoCiclo.EN_CURSO})
Evento = Literal[
    "prueba_iniciada",
    "contratacion_transferencia",
    "transferencia_corregida",
    "pago_recibido",
    "nuevo_dispositivo",
    "borrado_programado",
    "borrado_cancelado",
]

_REGISTRO = obtener_registrador("trabajador")


def _fecha(valor: date | datetime) -> str:
    dia = fecha_local(valor) if isinstance(valor, datetime) else valor
    return dia.strftime("%d-%m-%Y")


def _dias(n: int) -> str:
    return "1 día" if n == 1 else f"{n} días"


def _pesos(valor: int) -> str:
    return f"${valor:,}".replace(",", ".")


def monto_de(condiciones: dict[str, Any] | None, periodicidad: str) -> str:
    """El precio mensual en pesos que el fundador acordó al activar (`precio_acordado_clp`, fijo en `condiciones`); si no lo hay,
    el que vio el cliente al contratar, en UF + IVA. Sin precio fijado, «a conversar». Nunca convierte la UF ni suma el IVA."""
    acordado = (condiciones or {}).get("precio_acordado_clp")
    if acordado is not None:
        return f"{_pesos(acordado * 12)} + IVA al año" if periodicidad == "anual" else f"{_pesos(acordado)} + IVA al mes"
    mensual = (condiciones or {}).get("mensual_uf")
    if mensual is None:
        return "precio a conversar"
    if periodicidad == "anual":
        anual = (condiciones or {}).get("anual_uf")
        total = Decimal(str(anual)) if anual is not None else Decimal(str(mensual)) * 12
        return f"{total.normalize():f} UF + IVA al año".replace(".", ",")
    return f"{Decimal(str(mensual)).normalize():f} UF + IVA al mes".replace(".", ",")


def puesta_en_marcha_a_pagar(condiciones: dict[str, Any] | None) -> Decimal:
    return Decimal(str((condiciones or {}).get("puesta_en_marcha_a_pagar_uf") or 0))


def _con_precio_cero(condiciones: dict[str, Any] | None) -> bool:
    return (condiciones or {}).get("precio_acordado_clp") == 0


def descuento_por_dias(condiciones: dict[str, Any] | None) -> int:
    """Lo que el fundador descontó por los días sin usar del plan anterior (spec 2026-12-16); 0 si no hubo un cambio de plan."""
    return int(((condiciones or {}).get("cambio_de_plan") or {}).get("descuento_clp") or 0)


def precio_del_primer_pago(condiciones: dict[str, Any] | None, periodicidad: str) -> int | None:
    """Los pesos netos del primer período, con el descuento del cambio de plan; nulo sin un precio acordado en pesos."""
    acordado = (condiciones or {}).get("precio_acordado_clp")
    if acordado is None:
        return None
    return max(int(acordado) * (12 if periodicidad == "anual" else 1) - descuento_por_dias(condiciones), 0)


def _monto_con_descuento(condiciones: dict[str, Any] | None, periodicidad: str) -> str:
    monto = monto_de(condiciones, periodicidad)
    descuento = descuento_por_dias(condiciones)
    a_pagar = precio_del_primer_pago(condiciones, periodicidad)
    if descuento <= 0 or a_pagar is None or _con_precio_cero(condiciones):
        return monto
    cambio = (condiciones or {})["cambio_de_plan"]
    anterior = NOMBRE_PLAN.get(str(cambio.get("plan_anterior")), "tu plan anterior")
    return f"{_pesos(a_pagar)} + IVA ({monto}, menos {_pesos(descuento)} por {_dias(int(cambio['dias']))} de {anterior} sin usar)"


def monto_primer_pago(condiciones: dict[str, Any] | None, periodicidad: str) -> str:
    """`monto_de`, menos los días del plan anterior, más la puesta en marcha que quedó por pagar al contratar (con precio 0, solo
    la puesta en marcha)."""
    monto = _monto_con_descuento(condiciones, periodicidad)
    puesta = puesta_en_marcha_a_pagar(condiciones)
    if puesta <= 0:
        return monto
    texto_puesta = f"{puesta.normalize():f}".replace(".", ",") + " UF + IVA de puesta en marcha"
    return texto_puesta if _con_precio_cero(condiciones) else f"{monto}, más {texto_puesta}"


def referencia_de(solicitud_id: UUID) -> str:
    return f"AB-{str(solicitud_id)[:8].upper()}"


def proximo_aniversario(desde: date, hoy: date) -> date:
    """La próxima fecha de renovación anual (hoy o después) contando desde `desde`."""
    anio = hoy.year
    while True:
        try:
            candidata = desde.replace(year=anio)
        except ValueError:  # 29 de febrero
            candidata = date(anio, 2, 28)
        if candidata >= hoy and candidata > desde:
            return candidata
        anio += 1


# ------------------------------------------------------------------------------------------------- lecturas de la empresa


@dataclass(frozen=True)
class Persona:
    id: UUID
    nombre: str
    correo: str


_ADMINISTRADORES = text(
    "SELECT u.id, coalesce(u.nombre, u.correo) AS nombre, u.correo FROM abasto.membresia m "
    "JOIN abasto.usuario u ON u.id = m.usuario_id "
    "WHERE m.empresa_id = app.empresa_actual() AND m.estado = 'activa' AND m.rol = 'administrador' AND u.eliminado_en IS NULL "
    "ORDER BY u.correo"
)


async def administradores(sesion: AsyncSession) -> list[Persona]:
    return [Persona(UUID(str(f.id)), str(f.nombre), str(f.correo)) for f in await sesion.execute(_ADMINISTRADORES)]


async def _persona(sesion: AsyncSession, usuario_id: UUID) -> Persona | None:
    fila = (
        await sesion.execute(
            text(
                "SELECT u.id, coalesce(u.nombre, u.correo) AS nombre, u.correo FROM abasto.membresia m "
                "JOIN abasto.usuario u ON u.id = m.usuario_id WHERE m.empresa_id = app.empresa_actual() "
                "AND m.usuario_id = :u AND m.estado = 'activa' AND u.eliminado_en IS NULL"
            ),
            {"u": usuario_id},
        )
    ).first()
    return None if fila is None else Persona(UUID(str(fila.id)), str(fila.nombre), str(fila.correo))


_EMPRESA = text(
    "SELECT nombre_fantasia, estado, creado_en, abastin_canal_aprobacion, abastin_revision_hora, abastin_dias_revision "
    "FROM abasto.empresa WHERE id = app.empresa_actual()"
)


async def _para_renovar(sesion: AsyncSession, plan: str, condiciones: dict[str, Any] | None) -> tuple[str, dict[str, Any]]:
    """El plan y las condiciones con que se renueva: los vigentes, si cambiaron después de activar. Los lee C6 (`planes`)."""
    from abasto_api.planes import precio_acordado_vigente  # noqa: PLC0415

    codigo, precio = await precio_acordado_vigente(sesion) or (plan, None)
    return codigo, {**(condiciones or {}), **({} if precio is None else {"precio_acordado_clp": int(precio)})}


_CONTRATACION = text(
    "SELECT id, plan_codigo, periodicidad, condiciones, activada_en, transferencia_confirmar_antes_de, "
    "transferencia_confirmada_en FROM abasto.solicitud_plan_pago WHERE empresa_id = app.empresa_actual() AND estado = 'activo' "
    "ORDER BY activada_en DESC NULLS LAST LIMIT 1"
)
_ULTIMA_CARGA = text("SELECT max(actualizado_en) FROM abasto.carga_previa WHERE estado = 'confirmada'")
_POR_APROBAR = text("SELECT count(*) FROM abasto.orden_compra WHERE estado IN ('borrador', 'por_aprobar') AND origen = 'abastin'")
_QUIEBRES = text(
    "SELECT count(*) FROM abasto.resultado_motor r WHERE r.es_riesgo_quiebre AND r.corrida_id = "
    "(SELECT c.id FROM abasto.corrida_motor c ORDER BY c.creado_en DESC LIMIT 1)"
)
_MATUTINO_DE_HOY = text("SELECT usuario_id FROM abasto.matutino_persona WHERE dia = :hoy")
_ENTREGAS_HOY = text(
    "SELECT count(*) FROM abasto.orden_compra o WHERE o.estado IN ('enviada', 'recepcion_parcial') AND "
    "(o.proveedor_fecha_entrega = :hoy OR EXISTS (SELECT 1 FROM abasto.orden_compra_linea l "
    "WHERE l.orden_compra_id = o.id AND l.fecha_esperada = :hoy))"
)


def _envio(
    empresa_id: UUID | None,
    persona: Persona,
    plantilla: str,
    etapa: str,
    datos: dict[str, str],
    entidad: str = "empresa",
    entidad_id: UUID | None = None,
) -> EnvioCiclo:
    return EnvioCiclo(
        empresa_id=empresa_id,
        usuario_id=persona.id,
        destinatario=persona.correo,
        plantilla=plantilla,
        datos=datos,
        clave=clave_idempotencia(plantilla, empresa_id or UUID(int=0), persona.id, etapa),
        entidad=entidad,
        entidad_id=entidad_id if entidad_id is not None else empresa_id,
    )


def con_mensaje_de_abasto(destinatarios: Any) -> tuple[UUID, ...]:
    """Quienes seguro reciben el mensaje de la mañana de Abasto: el encargado de compras.

    Su reemplazo solo lo recibe los días en que tiene preguntas propias (`matutino.avisos`), y eso no se sabe antes de la
    revisión: los demás días necesita el resumen del ciclo."""
    return () if destinatarios is None else (destinatarios.principal.id,)


def recibe_resumen_por_correo(
    usuario_id: UUID, canal: str, de_abasto: Sequence[UUID], revisa_hoy: bool, ya_recibieron: set[UUID]
) -> bool:
    """Si a esta persona le toca el resumen de la mañana por correo (05 RF-ABA-153: un mensaje de la mañana por persona y día).

    No le toca si ya recibió hoy el mensaje de Abasto, si su canal es WhatsApp o Teams (ahí le habla Abasto), ni si es el
    encargado de compras con un canal propio (correo) y Abasto revisa hoy: su mensaje de la mañana es el de Abasto, que sale a la
    hora de la revisión aunque este ciclo pase antes. Con «solo en la app» sigue recibiéndolo, como antes.
    """
    if usuario_id in ya_recibieron or canal in CANALES_CON_MENSAJERIA:
        return False
    return not (revisa_hoy and canal != "app" and usuario_id in de_abasto)


async def envios_del_dia(sesion: AsyncSession, empresa_id: UUID, web: str, ahora: datetime) -> list[EnvioCiclo]:
    """Lo que toca mandar hoy a la empresa del contexto. Solo decide; no manda nada."""
    hoy = fecha_local(ahora)
    empresa = (await sesion.execute(_EMPRESA)).first()
    if empresa is None or empresa.estado in ("por_eliminar", "eliminada"):
        return []  # 01 RF-PLAT-080.CA8: por eliminar, solo salen los avisos obligatorios de su borrado
    nombre_empresa = str(empresa.nombre_fantasia)
    admins = await administradores(sesion)
    envios: list[EnvioCiclo] = []
    # Gratis para siempre (25-11-2026): ya no se programan «tu prueba vence» ni «tu prueba terminó»; las plantillas quedan
    # registradas para el historial de envíos.
    contratacion = (await sesion.execute(_CONTRATACION)).first()
    if contratacion is not None and contratacion.activada_en is not None:
        nombre_plan = NOMBRE_PLAN.get(str(contratacion.plan_codigo), str(contratacion.plan_codigo))
        pendiente = contratacion.transferencia_confirmar_antes_de is not None and contratacion.transferencia_confirmada_en is None
        if pendiente and empresa.estado != "suspendida":
            # Reabierta después de pasar por factura: se recuerda desde entonces, con sus propias etapas.
            reabierta = (contratacion.condiciones or {}).get("transferencia_reabierta_en")
            desde = contratacion.activada_en if reabierta is None else datetime.fromisoformat(reabierta)
            etapa = etapa_recordatorio_pago(fecha_local(desde), hoy, pagado=False)
            if etapa is not None:
                etapa = etapa if reabierta is None else f"{reabierta}/{etapa}"
                for a in admins:
                    datos = {
                        "nombre": a.nombre,
                        "empresa": nombre_empresa,
                        "plan": nombre_plan,
                        "monto": monto_primer_pago(contratacion.condiciones, str(contratacion.periodicidad)),
                        "referencia": referencia_de(contratacion.id),
                        "vence": _fecha(contratacion.transferencia_confirmar_antes_de),
                        "correo_comprobante": CORREO_COMPROBANTE,
                        "enlace": f"{web}/plan",
                    }
                    envios.append(
                        _envio(
                            empresa_id,
                            a,
                            "recordatorio_pago",
                            f"{contratacion.id}/{etapa}",
                            datos,
                            "solicitud_plan_pago",
                            contratacion.id,
                        )
                    )
        elif not pendiente and contratacion.periodicidad == "anual":
            renovacion = proximo_aniversario(fecha_local(contratacion.activada_en), hoy)
            etapa = etapa_renovacion(renovacion, hoy, anual=True)
            if etapa is not None:
                codigo, condiciones = await _para_renovar(sesion, str(contratacion.plan_codigo), contratacion.condiciones)
                for a in admins:
                    datos = {
                        "nombre": a.nombre,
                        "empresa": nombre_empresa,
                        "plan": NOMBRE_PLAN.get(codigo, codigo),
                        "fecha_renovacion": _fecha(renovacion),
                        "monto": monto_de(condiciones, str(contratacion.periodicidad)),
                        "enlace": f"{web}/plan",
                    }
                    envios.append(_envio(empresa_id, a, "renovacion_proxima", f"{renovacion}/{etapa}", datos))
    if empresa.estado == "activa":
        envios.extend(await envios_de_cobro(sesion, empresa_id, nombre_empresa, admins, web, hoy))
    ultima = (await sesion.execute(_ULTIMA_CARGA)).scalar()
    aviso = aviso_sin_datos(None if ultima is None else fecha_local(ultima), fecha_local(empresa.creado_en), hoy)
    if aviso is not None:
        etapa_datos, dias = aviso
        for a in admins:
            datos = {
                "nombre": a.nombre,
                "empresa": nombre_empresa,
                "dias": _dias(dias),
                "ultima_actualizacion": "todavía no hay cargas" if ultima is None else _fecha(ultima),
                "enlace": f"{web}/datos",
            }
            envios.append(_envio(empresa_id, a, "datos_sin_actualizar", etapa_datos, datos))
    # Abasto como compañero (05 RF-ABA-153): a lo más un mensaje de la mañana por persona y día, sin importar qué trabajo corre
    # primero. El resumen por correo decide con el canal de cada persona (no con el de la empresa) y se salta a quien le habla
    # Abasto esa mañana: el encargado de compras y su reemplazo con un canal propio, si Abasto revisa hoy (a su hora, que puede
    # ser después de este ciclo), y a quien ya recibió hoy el mensaje de Abasto (`matutino_persona`).
    if en_ventana_matutina(ahora):
        from abasto_api.canales import preferencia  # noqa: PLC0415 -- el trabajo diario carga canales solo al usarlo
        from abasto_api.compras import aprobacion, encargado  # noqa: PLC0415 -- el trabajo diario carga compras solo al usarlo

        por_aprobar = int((await sesion.execute(_POR_APROBAR)).scalar_one())
        quiebres = int((await sesion.execute(_QUIEBRES)).scalar_one())
        entregas = int((await sesion.execute(_ENTREGAS_HOY, {"hoy": hoy})).scalar_one())
        if por_aprobar or quiebres or entregas:
            ya_recibieron = {UUID(str(f.usuario_id)) for f in await sesion.execute(_MATUTINO_DE_HOY, {"hoy": hoy})}
            destinatarios = await encargado.destinatarios_de_compras(sesion)
            de_abasto = con_mensaje_de_abasto(destinatarios)
            revisa_hoy = empresa.abastin_revision_hora is not None and hoy.isoweekday() in (empresa.abastin_dias_revision or ())
            aprobadores = await aprobacion.personas_que_aprueban(sesion)
            canales = await preferencia.canales_de_personas(sesion, [UUID(str(p.id)) for p in aprobadores])
            for p in aprobadores:
                uid = UUID(str(p.id))
                if not recibe_resumen_por_correo(uid, canales[uid].canal, de_abasto, revisa_hoy, ya_recibieron):
                    continue
                persona = Persona(uid, str(p.nombre), str(p.correo))
                datos = {
                    "nombre": persona.nombre,
                    "empresa": nombre_empresa,
                    "fecha": _fecha(hoy),
                    "por_aprobar": str(por_aprobar),
                    "quiebres": str(quiebres),
                    "entregas_hoy": str(entregas),
                    "enlace": f"{web}/inicio",
                }
                envios.append(_envio(empresa_id, persona, "resumen_matutino", hoy.isoformat(), datos))
    if empresa.estado != "activa":  # suspendida: solo lo que siempre llega (01 RF-PLAT-080.CA3)
        return [e for e in envios if e.plantilla not in CATEGORIA_OPCIONAL]
    return envios


async def envios_de_cobro(
    sesion: AsyncSession, empresa_id: UUID, nombre_empresa: str, admins: Sequence[Persona], web: str, hoy: date
) -> list[EnvioCiclo]:
    """Aviso del cobro del mes y de su atraso (spec 2026-11-27-cobro, §2). Nada con el cobro apagado, ni a una empresa que ya
    no está en un plan de pago (canceló), ni a una que paga con factura (01 RF-PLAT-073.CA9: sin transferencia ni
    recordatorios): lo pendiente queda para el fundador."""
    cfg = await cobro.configuracion(sesion)
    from abasto_api.planes import cobro_vigente  # noqa: PLC0415

    vigente = await cobro_vigente(sesion)
    if (
        not cfg.encendido
        or vigente is None
        or vigente.codigo not in cobro.PLANES_COBRABLES
        or vigente.forma_cobro != "transferencia"
    ):
        return []
    envios: list[EnvioCiclo] = []
    for c in await cobro.pendientes(sesion, hoy):
        estado = c["estado_mora"]
        etapa = {"por_pagar": "emitido", "vencido": "vencido"}.get(estado, "mora")
        plantilla = "cobro_emitido" if etapa == "emitido" else "cobro_atrasado"
        for a in admins:
            datos = {
                "nombre": a.nombre,
                "empresa": nombre_empresa,
                "mes": c["mes"],
                "monto": f"{cobro.pesos(c['monto_clp'])} + IVA",
                "referencia": c["referencia"],
                "vence": _fecha(c["vence_el"]),
                "correo_comprobante": CORREO_COMPROBANTE,
                "enlace": f"{web}/plan",
            }
            if plantilla == "cobro_emitido":
                datos["plan"] = NOMBRE_PLAN.get(str(c["plan_codigo"]), str(c["plan_codigo"]))
            else:
                datos["dias_atraso"] = _dias((hoy - c["vence_el"]).days)
            envios.append(_envio(empresa_id, a, plantilla, f"{c['id']}/{etapa}", datos, "cobro", c["id"]))
    return envios


_SUPER_ADMINS = text(
    "SELECT id, coalesce(nombre, correo) AS nombre, correo FROM abasto.usuario WHERE es_super_admin AND eliminado_en IS NULL "
    "ORDER BY correo"
)
_CIFRAS_FUNDADOR = text(
    """
    SELECT (SELECT count(*) FROM abasto.solicitud_plan_pago WHERE creado_en >= now() - interval '1 day') AS contrataciones,
           (SELECT count(*) FROM abasto.resumen_empresa
             WHERE limite_alcanzado_mes = to_char(now() AT TIME ZONE 'America/Santiago', 'YYYY-MM'))
               AS empresas_en_limite,
           (SELECT count(*) FROM abasto.solicitud_plan_pago
             WHERE estado IN ('activo', 'cancelada') AND transferencia_confirmar_antes_de IS NOT NULL
               AND transferencia_confirmada_en IS NULL)
               AS pagos_pendientes,
           (SELECT count(*) FROM abasto.alerta_plataforma WHERE estado = 'abierta') AS alertas_abiertas
    """
)


_REUNIONES_DE_HOY = text(
    """
    SELECT r.inicia_en, e.nombre_fantasia AS empresa
      FROM abasto.reunion r JOIN abasto.empresa e ON e.id = r.empresa_id
     WHERE r.estado = 'agendada' AND (r.inicia_en AT TIME ZONE 'America/Santiago')::date = :hoy
     ORDER BY r.inicia_en
    """
)


def texto_de_reuniones(filas: Sequence[tuple[datetime, str]]) -> str:
    """`ninguna` o `2 (10:00 Empresa A; 15:30 Empresa B)`, con la hora de Santiago. Las cifras las arma Abasto, no la IA."""
    if not filas:
        return "ninguna"
    detalle = "; ".join(
        f"{inicia.astimezone(ZONA_SANTIAGO).strftime('%H:%M')} {limpiar_linea(empresa)}" for inicia, empresa in filas
    )
    return f"{len(filas)} ({detalle})"


async def envios_del_fundador(sesion: AsyncSession, web: str, ahora: datetime) -> list[EnvioCiclo]:
    """El resumen del fundador para cada super-admin, en contexto de plataforma, en la ventana matutina (7:00 a 10:00)."""
    if not en_ventana_matutina(ahora):
        return []
    hoy = fecha_local(ahora)
    cifras = (await sesion.execute(_CIFRAS_FUNDADOR)).one()
    reuniones = [(f.inicia_en, str(f.empresa)) for f in await sesion.execute(_REUNIONES_DE_HOY, {"hoy": hoy})]
    datos = {
        "fecha": _fecha(hoy),
        "contrataciones": str(cifras.contrataciones),
        "empresas_en_limite": str(cifras.empresas_en_limite),
        "pagos_pendientes": str(cifras.pagos_pendientes),
        "alertas_abiertas": str(cifras.alertas_abiertas),
        "reuniones": texto_de_reuniones(reuniones),
        "enlace": f"{web}/plataforma",
    }
    return [
        _envio(
            None, Persona(UUID(str(f.id)), str(f.nombre), str(f.correo)), "resumen_fundador", hoy.isoformat(), datos, "plataforma"
        )
        for f in await sesion.execute(_SUPER_ADMINS)
    ]


_EMPRESAS = text("SELECT id FROM abasto.empresa WHERE estado <> 'eliminada' ORDER BY id")
_PURGAR_DISPOSITIVOS = text(
    """
    DELETE FROM abasto.dispositivo_conocido d
     WHERE EXISTS (SELECT 1 FROM abasto.usuario u WHERE u.id = d.usuario_id AND u.eliminado_en IS NOT NULL)
        OR (d.visto_en < now() - make_interval(days => :dias)
            AND EXISTS (SELECT 1 FROM abasto.dispositivo_conocido n
                         WHERE n.usuario_id = d.usuario_id AND (n.visto_en, n.id) > (d.visto_en, d.id)))
    """
)


async def purgar_dispositivos(motor: AsyncEngine, trabajo_id: str) -> int:
    """Ley 21.719: olvida las huellas vencidas de quien no vuelve a entrar y todas las de las cuentas eliminadas.

    De cada persona queda la más reciente, la marca de que la cuenta tuvo dispositivos (sin ella, una cuenta dormida no avisaría).
    Corre en contexto de plataforma; el trabajador no puede leer la huella, solo `id`, `usuario_id` y `visto_en`.
    """
    async with sesion_de_plataforma(motor, contexto_de_plataforma_de_trabajo(trabajo_id)) as sesion:
        resultado = await sesion.execute(_PURGAR_DISPOSITIVOS, {"dias": DIAS_DISPOSITIVO})
    return int(getattr(resultado, "rowcount", 0) or 0)


async def _mandar(
    motor: AsyncEngine,
    adaptador: AdaptadorCorreo,
    opciones: OpcionesCorreo,
    envios: Sequence[EnvioCiclo],
    trabajo_id: str,
    ahora: datetime,
    cuenta: dict[str, int],
) -> None:
    for envio in envios:
        resultado = await enviar_del_ciclo(motor, adaptador, opciones, envio, trabajo_id, ahora)
        cuenta[resultado.value] = cuenta.get(resultado.value, 0) + 1


async def pasada_diaria(
    motor: AsyncEngine, adaptador: AdaptadorCorreo, opciones: OpcionesCorreo, trabajo_id: str, ahora: datetime | None = None
) -> dict[str, int]:
    """Una pasada del trabajo diario. Antes de las 7:00 de Santiago no hace nada. Una empresa que falla no detiene a las demás."""
    ahora = ahora or datetime.now(UTC)
    cuenta: dict[str, int] = {}
    if ahora.astimezone(ZONA_SANTIAGO).hour < HORA_RESUMEN_MATUTINO:
        return cuenta
    async with sesion_de_plataforma(motor, contexto_de_plataforma_de_trabajo(trabajo_id)) as sesion:
        empresas = [UUID(str(f.id)) for f in await sesion.execute(_EMPRESAS)]
    for empresa_id in empresas:
        try:
            # El cobro del mes (spec 2026-11-27-cobro): solo con el cobro encendido; va antes, así el aviso sale hoy mismo.
            async with sesion_de_empresa(motor, contexto_de_trabajo(empresa_id, trabajo_id, None)) as sesion:
                if await cobro.emitir_del_mes(sesion, fecha_local(ahora)) is not None:
                    cuenta["cobros_emitidos"] = cuenta.get("cobros_emitidos", 0) + 1
            async with sesion_de_empresa(motor, contexto_de_trabajo(empresa_id, trabajo_id, None)) as sesion:
                envios = await envios_del_dia(sesion, empresa_id, opciones.web_url_base, ahora)
            await _mandar(motor, adaptador, opciones, envios, trabajo_id, ahora, cuenta)
        except Exception as error:  # noqa: BLE001 -- una empresa no detiene a las demás; el error va al monitoreo
            cuenta["empresas_con_error"] = cuenta.get("empresas_con_error", 0) + 1
            capturar_excepcion(error, trabajo_id)
    try:
        async with sesion_de_plataforma(motor, contexto_de_plataforma_de_trabajo(trabajo_id)) as sesion:
            envios = await envios_del_fundador(sesion, opciones.web_url_base, ahora)
        await _mandar(motor, adaptador, opciones, envios, trabajo_id, ahora, cuenta)
    except Exception as error:  # noqa: BLE001
        capturar_excepcion(error, trabajo_id)
    try:
        cuenta["dispositivos_purgados"] = await purgar_dispositivos(motor, trabajo_id)
    except Exception as error:  # noqa: BLE001 -- la purga no detiene los correos; el error va al monitoreo
        capturar_excepcion(error, trabajo_id)
    _REGISTRO.info(f"{NOMBRE_DIARIO}: {cuenta}", extra={"trabajo": NOMBRE_DIARIO})
    return cuenta


# ------------------------------------------------------------------------------------------------------------- por evento


class ArgumentosEvento(BaseModel):
    """Solo ids, el evento y, para el dispositivo nuevo, el navegador legible y la huella (HMAC) para la clave."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    v: Literal[1]
    evento: Evento
    empresa_id: UUID | None = None
    """Nulo solo en `nuevo_dispositivo`: el aviso es de la cuenta, no de una empresa, y sale en contexto de plataforma."""
    referencia_id: UUID
    usuario_id: UUID | None = None
    navegador: str | None = Field(default=None, max_length=60)
    huella: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    ocurrido_en: datetime
    traza_id: str

    @model_validator(mode="after")
    def _empresa_si_no_es_de_la_cuenta(self) -> ArgumentosEvento:
        if self.empresa_id is None and self.evento != "nuevo_dispositivo":
            raise ValueError("el evento necesita su empresa")
        return self


_SOLICITUD = text(
    "SELECT id, estado, plan_codigo, periodicidad, condiciones, transferencia_confirmar_antes_de, transferencia_confirmada_en "
    "FROM abasto.solicitud_plan_pago WHERE id = :id AND empresa_id = app.empresa_actual()"
)


def datos_de_transferencia(texto_libre: str) -> str:
    """Todas las líneas que cargó el fundador, tal cual y en una sola (un campo de plantilla no lleva saltos de línea)."""
    return " · ".join(linea.strip() for linea in texto_libre.replace(";", "\n").splitlines() if linea.strip())


_CUENTA = text("SELECT id, coalesce(nombre, correo) AS nombre, correo FROM abasto.usuario WHERE id = :u AND eliminado_en IS NULL")


async def envios_de_dispositivo(sesion: AsyncSession, argumentos: ArgumentosEvento, web: str) -> list[EnvioCiclo]:
    """El aviso de dispositivo nuevo, en contexto de plataforma: es de la cuenta (con o sin empresa, también del super-admin).

    La etapa lleva la huella y el día de la entrada: si el navegador se olvidó (180 días) y vuelve, avisa de nuevo; dos entradas
    seguidas del mismo navegador nuevo el mismo día mandan un solo correo.
    """
    fila = None if argumentos.usuario_id is None else (await sesion.execute(_CUENTA, {"u": argumentos.usuario_id})).first()
    if fila is None:
        return []
    persona = Persona(UUID(str(fila.id)), str(fila.nombre), str(fila.correo))
    datos = {
        "nombre": persona.nombre,
        "navegador": argumentos.navegador or "un navegador",
        "lugar": "ubicación no registrada (no guardamos tu IP)",
        "fecha": argumentos.ocurrido_en.astimezone(ZONA_SANTIAGO).strftime("%d-%m-%Y %H:%M"),
        "enlace_seguridad": f"{web}/perfil",
    }
    etapa = f"{(argumentos.huella or str(argumentos.referencia_id))[:32]}/{fecha_local(argumentos.ocurrido_en).isoformat()}"
    return [_envio(None, persona, "nuevo_dispositivo", etapa, datos, "usuario", persona.id)]


DIAS_RECORDATORIO_BORRADO: Final = 3
"""Cuántos días antes del borrado se recuerda que todavía se puede cancelar."""
_BORRADO = text(
    "SELECT nombre_fantasia, estado, eliminacion_pedida_en, eliminacion_programada_en, eliminacion_cancelada_en, "
    "eliminacion_programada_en > now() AS a_tiempo, "
    "eliminacion_programada_en <= now() + make_interval(days => :dias) AS recordar, "
    "eliminacion_cancelada_en > now() - interval '7 days' AS cancelado_hace_poco, "
    "(app.configuracion_vigente('retencion_respaldo_dias_corridos') #>> '{}')::int AS dias_respaldo "
    "FROM abasto.empresa WHERE id = app.empresa_actual()"
)


async def envios_del_borrado(sesion: AsyncSession, empresa_id: UUID, web: str) -> list[EnvioCiclo]:
    """Los avisos que corresponden al borrado de la empresa del contexto: programado, recordatorio o cancelado.

    Salen de las columnas de la empresa y no de un mensaje en la cola: los pide la API al confirmar y los repite cada hora
    `empresa.eliminar`, así que un aviso no se pierde aunque la cola o el proveedor fallen. La clave de `envio_correo` (el
    instante del pedido, de la fecha o de la cancelación) evita repetirlos. Van a todos los Administradores (01 RF-PLAT-081.CA4).
    """
    fila = (await sesion.execute(_BORRADO, {"dias": DIAS_RECORDATORIO_BORRADO})).first()
    if fila is None:
        return []
    comunes = {"empresa": str(fila.nombre_fantasia)}
    pendientes: list[tuple[str, str, dict[str, str]]] = []
    if fila.estado == "por_eliminar" and fila.a_tiempo:
        datos = comunes | {
            "fecha": texto_de_instante(fila.eliminacion_programada_en),
            "dias_respaldo": str(fila.dias_respaldo),
            "enlace": f"{web}/empresa-por-eliminar",
        }
        pendientes.append(("borrado_programado", fila.eliminacion_pedida_en.isoformat(), datos))
        if fila.recordar:
            pendientes.append(("borrado_recordatorio", fila.eliminacion_programada_en.isoformat(), datos))
    elif fila.estado in ("activa", "suspendida") and fila.cancelado_hace_poco:
        datos = comunes | {"enlace": f"{web}/inicio"}
        pendientes.append(("borrado_cancelado", fila.eliminacion_cancelada_en.isoformat(), datos))
    admins = await administradores(sesion)
    return [
        _envio(empresa_id, a, plantilla, etapa, {"nombre": a.nombre} | datos)
        for plantilla, etapa, datos in pendientes
        for a in admins
    ]


async def envios_del_evento(sesion: AsyncSession, argumentos: ArgumentosEvento, web: str) -> list[EnvioCiclo]:
    """Lo que manda un evento de empresa, leído en la empresa del trabajo (contexto de sistema)."""
    empresa_id = argumentos.empresa_id
    if empresa_id is None:
        return []
    empresa = (await sesion.execute(_EMPRESA)).first()
    if empresa is None:
        return []
    nombre_empresa = str(empresa.nombre_fantasia)
    if argumentos.evento == "prueba_iniciada":
        persona = None if argumentos.usuario_id is None else await _persona(sesion, argumentos.usuario_id)
        if persona is None:
            return []
        # El evento conserva su nombre (lo encola el alta, también la de main); desde el 25-11-2026 da la bienvenida a Gratis.
        datos = {"nombre": persona.nombre, "empresa": nombre_empresa, "enlace": f"{web}/inicio"}
        return [_envio(empresa_id, persona, "bienvenida_gratis", "inicio", datos)]
    if argumentos.evento in ("borrado_programado", "borrado_cancelado"):
        # Si el estado ya cambió, el aviso dejó de ser cierto y no sale.
        return [e for e in await envios_del_borrado(sesion, empresa_id, web) if e.plantilla == argumentos.evento]
    solicitud = (await sesion.execute(_SOLICITUD, {"id": argumentos.referencia_id})).first()
    if solicitud is None:
        return []
    nombre_plan = NOMBRE_PLAN.get(str(solicitud.plan_codigo), str(solicitud.plan_codigo))
    monto = monto_primer_pago(solicitud.condiciones, str(solicitud.periodicidad))
    admins = await administradores(sesion)
    if argumentos.usuario_id is not None and argumentos.evento == "contratacion_transferencia":
        quien = await _persona(sesion, argumentos.usuario_id)
        admins = [quien] if quien is not None else admins
    envios: list[EnvioCiclo] = []
    if argumentos.evento == "contratacion_transferencia":
        if solicitud.transferencia_confirmar_antes_de is None or solicitud.transferencia_confirmada_en is not None:
            return []
        from abasto_api.plataforma import precios  # noqa: PLC0415

        transferencia = precios.texto_transferencia(await precios.valor(sesion, precios.CLAVE_TRANSFERENCIA))
        if not transferencia:
            _REGISTRO.info("datos_transferencia omitido: el fundador no cargó los datos de transferencia")
            return []
        for a in admins:
            datos = {
                "nombre": a.nombre,
                "empresa": nombre_empresa,
                "plan": nombre_plan,
                "monto": monto,
                "datos_cuenta": datos_de_transferencia(transferencia),
                "correo_comprobante": CORREO_COMPROBANTE,
                "referencia": referencia_de(solicitud.id),
                "vence": _fecha(solicitud.transferencia_confirmar_antes_de),
            }
            envios.append(
                _envio(empresa_id, a, "datos_transferencia", str(solicitud.id), datos, "solicitud_plan_pago", solicitud.id)
            )
    elif argumentos.evento == "transferencia_corregida":
        if solicitud.transferencia_confirmar_antes_de is None or solicitud.transferencia_confirmada_en is not None:
            return []
        for a in admins:
            datos = {
                "nombre": a.nombre,
                "empresa": nombre_empresa,
                "plan": nombre_plan,
                "monto": monto,
                "referencia": referencia_de(solicitud.id),
                "vence": _fecha(solicitud.transferencia_confirmar_antes_de),
                "enlace": f"{web}/plan",
            }
            etapa = f"{solicitud.id}/{(solicitud.condiciones or {}).get('transferencia_cambio_en')}"  # uno por corrección
            envios.append(_envio(empresa_id, a, "transferencia_corregida", etapa, datos, "solicitud_plan_pago", solicitud.id))
    elif argumentos.evento == "pago_recibido":
        if solicitud.transferencia_confirmada_en is None:
            return []
        pagado = fecha_local(solicitud.transferencia_confirmada_en)
        # TODO(definitiva): la vigencia debería venir de la solicitud (su período pagado), no calcularse aquí.
        hasta = un_anio_despues(pagado) if solicitud.periodicidad == "anual" else pagado + timedelta(days=30)
        if solicitud.estado == "cancelada":
            # Canceló con la primera transferencia por confirmar y volvió a Gratis (spec 2026-11-27-cobro, §3): el pago se
            # registra, pero no hay vigencia que prometer. La cancelada no cuenta como abierta, así que pudo volver a
            # contratar: el plan que se nombra es el asignado vigente (C6), no el que supone la solicitud.
            from abasto_api.planes import plan_efectivo, precio_acordado_vigente  # noqa: PLC0415

            vigente = await precio_acordado_vigente(sesion)
            if vigente is None:
                vigencia = "Tu plan ya está cancelado y tu empresa sigue en el plan Gratis."
            else:
                nombre_vigente = NOMBRE_PLAN.get(vigente[0], vigente[0])
                # Canceló con un período pagado: sigue hasta su último día (spec 2026-12-16).
                termina_en = (await plan_efectivo(sesion)).termina_en
                cuando = "" if termina_en is None else f" hasta el {_fecha(cobro.ultimo_dia_antes_de(termina_en))}"
                vigencia = f"Esa contratación ya está cancelada; tu empresa está en el plan {nombre_vigente}{cuando}."
        elif _con_precio_cero(solicitud.condiciones):
            # Con precio 0 se pagó solo la puesta en marcha: no hay un período pagado.
            vigencia = "Tu plan sigue activo."
        else:
            vigencia = f"Tu plan está vigente hasta el {_fecha(hasta)}."
        for a in admins:
            datos = {
                "nombre": a.nombre,
                "empresa": nombre_empresa,
                "plan": nombre_plan,
                "monto": monto,
                "fecha_pago": _fecha(pagado),
                "vigencia": vigencia,
            }
            envios.append(_envio(empresa_id, a, "pago_recibido", str(solicitud.id), datos, "solicitud_plan_pago", solicitud.id))
    return envios


class ErrorEventoPendiente(Exception):  # noqa: N818 -- se lanza para que procrastinate reintente; no es una falla del código
    """Un correo del evento quedó pendiente: el trabajo se reintenta (`ESPERA_REINTENTO_EVENTO`)."""


async def ejecutar_evento(
    motor: AsyncEngine, adaptador: AdaptadorCorreo, opciones: OpcionesCorreo, argumentos: ArgumentosEvento, trabajo_id: str
) -> list[ResultadoCiclo]:
    if argumentos.evento == "nuevo_dispositivo":
        async with sesion_de_plataforma(motor, contexto_de_plataforma_de_trabajo(trabajo_id)) as sesion:
            envios = await envios_de_dispositivo(sesion, argumentos, opciones.web_url_base)
    elif argumentos.empresa_id is None:
        return []
    else:
        async with sesion_de_empresa(motor, contexto_de_trabajo(argumentos.empresa_id, trabajo_id, None)) as sesion:
            envios = await envios_del_evento(sesion, argumentos, opciones.web_url_base)
    return [await enviar_del_ciclo(motor, adaptador, opciones, e, trabajo_id) for e in envios]


async def ejecutar_evento_o_reintentar(
    motor: AsyncEngine, adaptador: AdaptadorCorreo, opciones: OpcionesCorreo, argumentos: ArgumentosEvento, trabajo_id: str
) -> list[ResultadoCiclo]:
    """`ejecutar_evento` y, si algún correo quedó pendiente, `ErrorEventoPendiente` para que la cola lo reintente."""
    resultados = await ejecutar_evento(motor, adaptador, opciones, argumentos, trabajo_id)
    pendientes = sum(r in POR_REINTENTAR for r in resultados)
    if pendientes:
        raise ErrorEventoPendiente(f"{argumentos.evento}: {pendientes} correo(s) pendiente(s)")
    return resultados


async def encolar_evento(
    cola: procrastinate.App,
    evento: Evento,
    *,
    empresa_id: UUID | None,
    referencia_id: UUID,
    usuario_id: UUID | None = None,
    navegador: str | None = None,
    huella: str | None = None,
) -> bool:
    """Encola `correo.evento`. `False` si ya hay uno igual esperando (candado por evento y referencia)."""
    argumentos = ArgumentosEvento(
        v=1,
        evento=evento,
        empresa_id=empresa_id,
        referencia_id=referencia_id,
        usuario_id=usuario_id,
        navegador=navegador,
        huella=huella,
        ocurrido_en=datetime.now(UTC),
        traza_id=solicitud_o_nueva(),
    )
    candado = f"correo:{evento}:{referencia_id}:{huella or ''}"
    try:
        await cola.configure_task(name=NOMBRE_EVENTO, queue=COLA, queueing_lock=candado).defer_async(
            **argumentos.model_dump(mode="json")
        )
    except AlreadyEnqueued:
        return False
    return True


async def avisar_evento(cola: procrastinate.App | None, evento: Evento, **kwargs: Any) -> bool:
    """`encolar_evento` a lo mejor posible, después de confirmar el cambio: si falla, el cambio ya quedó y se registra el tipo.
    `True` si el correo quedó en la cola (nuevo o ya esperando)."""
    if cola is None:
        return False
    try:
        await encolar_evento(cola, evento, **kwargs)
    except Exception as error:  # noqa: BLE001 -- el correo es un aviso; el cambio ya está confirmado
        _REGISTRO.error(f"no se pudo encolar el correo {evento} ({type(error).__name__})")
        return False
    return True


def registrar_correos_del_ciclo(
    app: procrastinate.App, motor: AsyncEngine, opciones: OpcionesCorreo, adaptador: AdaptadorCorreo | None = None
) -> None:
    """Declara `correo.diario` (periódica) y `correo.evento` en la cola `correo`."""
    adaptadores: list[AdaptadorCorreo] = [] if adaptador is None else [adaptador]

    def _adaptador() -> AdaptadorCorreo:
        if not adaptadores:
            adaptadores.append(crear_adaptador_correo(opciones))
        return adaptadores[0]

    @app.periodic(cron=f"*/{MINUTOS_ENTRE_PASADAS} * * * *", periodic_id=NOMBRE_DIARIO)
    @app.task(name=NOMBRE_DIARIO, queue=COLA, pass_context=True, queueing_lock=NOMBRE_DIARIO)
    async def correo_diario(contexto: JobContext, timestamp: int) -> Any:
        del timestamp
        return await pasada_diaria(motor, _adaptador(), opciones, str(contexto.job.id))

    @app.task(
        name=NOMBRE_EVENTO,
        queue=COLA,
        pass_context=True,
        retry=RetryStrategy(max_attempts=MAX_INTENTOS - 1, wait=ESPERA_REINTENTO_EVENTO),
    )
    async def correo_evento(contexto: JobContext, /, **kwargs: Any) -> None:
        try:
            argumentos = ArgumentosEvento.model_validate(kwargs)
        except ValidationError:
            _REGISTRO.error(f"{NOMBRE_EVENTO}: argumentos inválidos")
            return
        await ejecutar_evento_o_reintentar(motor, _adaptador(), opciones, argumentos, str(contexto.job.id))
