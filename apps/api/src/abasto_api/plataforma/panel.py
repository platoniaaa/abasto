"""El panel del fundador: empresas, ficha, solicitudes de plan Pago, accesos de soporte e integración (01 §3.8, §3.10, §3.12).

Todo corre en la transacción de plataforma de la ruta. El contexto de plataforma ve `empresa`, `resumen_empresa`, las
solicitudes, los accesos, las alertas, los planes y, solo en lectura, `membresia`; la RLS le niega `sucursal`, `producto`,
`venta`, `foto_stock`, `corrida_motor`, `orden_compra` y las demás tablas comerciales (06 RF-SEG-006; 01 RNF-ADM-001), así que
ningún dato comercial puede salir de aquí aunque una consulta lo pida.

TODO(definitiva): los avisos y correos de 01 (`solicitud_plan.*`, `acceso_soporte.*`, `empresa.plan_cambiado`) cuando el
catálogo de eventos los admita; la 2FA y la reautenticación del super-admin (B10); `app.administradores_de_empresa` como función
de puerta en vez de leer `membresia` y `usuario`.
"""

import json
from collections.abc import Mapping
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any, Final
from uuid import UUID

from sqlalchemy import RowMapping, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from abasto_api.auditoria.acciones import Accion
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.bd.adaptador import sesion_de_empresa
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.planes import (
    FILA_PLAN_ASIGNADO,
    PLANES_ELEGIBLES,
    Valor,
    activar_plan_pago,
    asignado_vigente_para_cambiar,
    asignar_plan,
    es_plan_sin_pago,
    extender_prueba,
    historial_de_planes,
    nivel_de_plan,
    plan_asignado_de,
)
from abasto_api.plataforma import agenda, cambio_de_plan, precios
from abasto_api.plataforma.cobro import hoy_en_santiago, ultimo_dia_antes_de
from abasto_api.revision_fila import comprobar_revision
from abasto_api.trabajos.contexto import contexto_de_trabajo
from abasto_api.trabajos.correos_ciclo import monto_primer_pago, precio_del_primer_pago, puesta_en_marcha_a_pagar

ABIERTAS: Final = ("solicitada", "llamada_agendada", "integrando")
SOPORTE_DURACION_DEFECTO_HORAS: Final = 72
"""El valor por defecto del formulario. TODO(definitiva): `soporte_duracion_defecto_horas` de `configuracion_plataforma`."""
_ENTERO_DE_CONFIGURACION = text("SELECT (app.configuracion_vigente(:clave) #>> '{}')::integer")


async def clave_entera(sesion: AsyncSession, clave: str) -> int:
    """Una clave entera vigente de `configuracion_plataforma` (00 §8); `RuntimeError` si falta."""
    valor = (await sesion.execute(_ENTERO_DE_CONFIGURACION, {"clave": clave})).scalar()
    if valor is None:
        raise RuntimeError(f"Falta la clave {clave} en configuracion_plataforma")
    return int(valor)


async def validar_duracion_soporte(sesion: AsyncSession, horas: int) -> None:
    """422 `DURACION_FUERA_DE_RANGO` si `horas` no va de 1 a `soporte_duracion_max_dias_corridos` días."""
    maximo_dias = await clave_entera(sesion, "soporte_duracion_max_dias_corridos")
    if not 1 <= horas <= maximo_dias * 24:
        unidad = "día" if maximo_dias == 1 else "días"
        raise ErrorAbasto(CodigoError.DURACION_FUERA_DE_RANGO, mensaje=f"La duración va de 1 hora a {maximo_dias} {unidad}.")


_LISTA = """
    SELECT e.id, e.nombre_fantasia, e.razon_social, e.rut, e.estado, e.origen_alta, e.creado_en, e.ultima_actividad_en,
           e.revision, e.sistema_ventas, e.eliminacion_programada_en, e.eliminacion_pedida_en, e.eliminacion_pedida_por_tipo,
           e.estado_antes_de_eliminar, e.correo_oc_pausado_en,
           EXISTS (SELECT 1 FROM abasto.empresa o WHERE o.rut = e.rut AND o.id <> e.id AND o.estado <> 'eliminada')
               AS rut_repetido,
           r.plan_codigo, r.prueba_vence_en, r.productos, r.limite_productos, r.sucursales_activas, r.limite_sucursales,
           r.usuarios,
           r.limite_usuarios, r.membresias_activas, r.ultima_carga_aceptada_en, r.ultima_corrida_exitosa_en,
           r.ultima_corrida_fecha_datos, r.tiene_bodega_central, r.actualizado_en AS resumen_actualizado_en,
           coalesce(r.whatsapp_conectados, 0) AS whatsapp_conectados,
           (SELECT count(*) FROM abasto.alerta_plataforma a WHERE a.empresa_id = e.id AND a.estado = 'abierta')
               AS alertas_abiertas,
           (SELECT s.estado FROM abasto.solicitud_plan_pago s
             WHERE s.empresa_id = e.id AND s.estado IN ('solicitada', 'llamada_agendada', 'integrando') LIMIT 1)
               AS solicitud_plan_pago_estado,
           (SELECT a.alcance FROM abasto.acceso_soporte a
             WHERE a.empresa_id = e.id AND a.estado = 'autorizado' AND a.vence_en > now() LIMIT 1) AS soporte_alcance,
           (SELECT a.vence_en FROM abasto.acceso_soporte a
             WHERE a.empresa_id = e.id AND a.estado = 'autorizado' AND a.vence_en > now() LIMIT 1) AS soporte_vence_en
      FROM abasto.empresa e
      LEFT JOIN abasto.resumen_empresa r ON r.empresa_id = e.id
     WHERE e.estado <> 'eliminada'
"""


def _sobre_limite(fila: Mapping[str, Any]) -> bool:
    pares = (("productos", "limite_productos"), ("sucursales_activas", "limite_sucursales"), ("usuarios", "limite_usuarios"))
    return any(fila[u] is not None and fila[t] is not None and fila[u] > fila[t] for u, t in pares)


async def listar_empresas(
    sesion: AsyncSession,
    *,
    q: str | None = None,
    plan_codigo: str | None = None,
    estado: str | None = None,
    con_solicitud_abierta: bool = False,
    sobre_limite: bool = False,
) -> list[dict[str, Any]]:
    """01 RF-ADM-002: por defecto primero las con más alertas abiertas y, a igualdad, la última actividad más antigua."""
    filtros: list[str] = []
    parametros: dict[str, object] = {}
    if q:
        filtros.append("(e.nombre_fantasia ILIKE :q OR e.razon_social ILIKE :q OR e.rut ILIKE :q)")
        parametros["q"] = f"%{q.strip()}%"
    if plan_codigo:
        filtros.append("r.plan_codigo = :plan")
        parametros["plan"] = plan_codigo
    if estado:
        filtros.append("e.estado = :estado")
        parametros["estado"] = estado
    consulta = _LISTA + "".join(f" AND {f}" for f in filtros)
    consulta = (
        f"SELECT * FROM ({consulta}) x ORDER BY alertas_abiertas DESC, ultima_actividad_en ASC NULLS FIRST, nombre_fantasia"
    )
    filas = [dict(f) for f in (await sesion.execute(text(consulta), parametros)).mappings().all()]
    for fila in filas:
        fila["sobre_limite"] = _sobre_limite(fila)
    if con_solicitud_abierta:
        filas = [f for f in filas if f["solicitud_plan_pago_estado"] is not None]
    if sobre_limite:
        filas = [f for f in filas if f["sobre_limite"]]
    return filas


async def _empresa(sesion: AsyncSession, empresa_id: UUID) -> dict[str, Any]:
    fila = (await sesion.execute(text(_LISTA + " AND e.id = :id"), {"id": empresa_id})).mappings().first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    datos = dict(fila)
    datos["sobre_limite"] = _sobre_limite(datos)
    return datos


_ADMINISTRADORES = text(
    """
    SELECT u.id AS usuario_id, u.nombre, u.correo, u.ultimo_acceso_en
      FROM abasto.membresia m JOIN abasto.usuario u ON u.id = m.usuario_id
     WHERE m.empresa_id = :id AND m.estado = 'activa' AND m.rol = 'administrador'
     ORDER BY u.correo
    """
)
_ROLES = text(
    "SELECT count(*) FILTER (WHERE rol = 'comprador') AS compradores, count(*) FILTER (WHERE rol = 'encargado_sucursal') "
    "AS encargados FROM abasto.membresia WHERE empresa_id = :id AND estado = 'activa'"
)
_SOLICITUDES = """
    SELECT s.id, s.empresa_id, e.nombre_fantasia AS empresa, s.estado, s.origen, s.plan_codigo, s.contacto_nombre,
           s.contacto_correo,
           s.contacto_telefono, s.sucursales_estimadas, s.fecha_llamada, s.notas_cliente, s.notas, s.motivo_descarte,
           s.creado_en, s.estado_cambiado_en, s.periodicidad, s.condiciones, s.transferencia_confirmar_antes_de,
           s.transferencia_confirmada_en,
           (s.estado IN ('activo', 'cancelada') AND s.transferencia_confirmar_antes_de IS NOT NULL
            AND s.transferencia_confirmada_en IS NULL)
               AS transferencia_pendiente,
           (s.estado IN ('activo', 'cancelada') AND s.transferencia_confirmada_en IS NULL
            AND s.transferencia_confirmar_antes_de < now())
               AS transferencia_atrasada,
           (current_date - (s.estado_cambiado_en AT TIME ZONE 'America/Santiago')::date)
           AS dias_en_estado, s.revision
      FROM abasto.solicitud_plan_pago s JOIN abasto.empresa e ON e.id = s.empresa_id
"""
_ACCESOS = """
    SELECT a.id, a.empresa_id, e.nombre_fantasia AS empresa, a.estado, a.alcance, a.motivo, a.duracion_horas,
           a.solicitud_vence_en, a.autorizado_en, a.vence_en, a.terminado_en, a.creado_en,
           (a.estado = 'autorizado' AND a.vence_en > now()) AS vigente, a.revision
      FROM abasto.acceso_soporte a JOIN abasto.empresa e ON e.id = a.empresa_id
"""
_ALERTAS = text(
    "SELECT id, tipo, estado, abierta_en, ultima_ocurrencia_en, ocurrencias, nota FROM abasto.alerta_plataforma "
    "WHERE empresa_id = :id ORDER BY abierta_en DESC"
)
_INTEGRACION = text(
    "SELECT avance AS estado, notas, avance_cambiado_en AS estado_cambiado_en, actualizado_en, revision "
    "FROM abasto.integracion_plan_pago WHERE empresa_id = :id"
)
_HISTORIA = text(
    """
    SELECT accion, entidad, entidad_id, instante, actor_tipo, detalle
      FROM abasto.auditoria
     WHERE empresa_id IS NULL AND detalle ->> 'empresa_id' = CAST(:id AS text)
     ORDER BY instante DESC LIMIT 50
    """
)


def _ultimo_dia_si_cancelo(termina_en: datetime | None, hasta: datetime | None) -> date | None:
    """El último día de un plan que el cliente canceló. Nulo si no canceló, o si la fila se cerró antes por otro cambio."""
    return None if termina_en is None or (hasta is not None and hasta < termina_en) else ultimo_dia_antes_de(termina_en)


async def ficha(sesion: AsyncSession, empresa_id: UUID) -> dict[str, Any]:
    """01 RF-ADM-003, sin datos comerciales: identificación, Administradores, plan e historia, uso, solicitudes, soporte."""
    empresa = await _empresa(sesion, empresa_id)
    roles = (await sesion.execute(_ROLES, {"id": empresa_id})).mappings().one()
    integracion = (await sesion.execute(_INTEGRACION, {"id": empresa_id})).mappings().first()
    return {
        "empresa": empresa,
        "administradores": [dict(f) for f in (await sesion.execute(_ADMINISTRADORES, {"id": empresa_id})).mappings()],
        "compradores": roles["compradores"],
        "encargados": roles["encargados"],
        "planes": [
            {**f, "ultimo_dia": _ultimo_dia_si_cancelo(f["termina_en"], f["hasta"])}
            for f in await historial_de_planes(sesion, empresa_id)
        ],
        "solicitudes": await listar_solicitudes(sesion, empresa_id=empresa_id),
        "accesos_soporte": await listar_accesos(sesion, empresa_id=empresa_id),
        "alertas": [dict(f) for f in (await sesion.execute(_ALERTAS, {"id": empresa_id})).mappings()],
        "integracion": None if integracion is None else dict(integracion),
        "historia": [dict(f) for f in (await sesion.execute(_HISTORIA, {"id": empresa_id})).mappings()],
    }


async def listar_solicitudes(
    sesion: AsyncSession, *, estado: str | None = None, empresa_id: UUID | None = None
) -> list[dict[str, Any]]:
    """01 RF-ADM-010: todas las solicitudes, las más nuevas primero."""
    filtros: list[str] = []
    parametros: dict[str, object] = {}
    if estado:
        filtros.append("s.estado = :estado")
        parametros["estado"] = estado
    if empresa_id:
        filtros.append("s.empresa_id = :empresa_id")
        parametros["empresa_id"] = empresa_id
    donde = (" WHERE " + " AND ".join(filtros)) if filtros else ""
    consulta = text(_SOLICITUDES + donde + " ORDER BY s.creado_en DESC")
    filas = [dict(f) for f in (await sesion.execute(consulta, parametros)).mappings()]
    for fila in filas:
        fila["transferencia_monto"] = (
            monto_primer_pago(fila["condiciones"], fila["periodicidad"]) if fila["transferencia_pendiente"] else None
        )
        # Pidió otro plan mientras corre el que canceló: sus días sin usar y el descuento sugerido (spec 2026-12-16).
        cambio = (
            await cambio_de_plan.en_curso(sesion, fila["empresa_id"], str(fila["plan_codigo"]), hoy_en_santiago())
            if fila["estado"] in ABIERTAS
            else None
        )
        fila["cambio_de_plan"] = None if cambio is None else cambio.como_dato()
    return filas


async def listar_accesos(sesion: AsyncSession, *, empresa_id: UUID | None = None) -> list[dict[str, Any]]:
    donde = " WHERE a.empresa_id = :empresa_id" if empresa_id else ""
    consulta = text(_ACCESOS + donde + " ORDER BY a.creado_en DESC")
    return [dict(f) for f in (await sesion.execute(consulta, {"empresa_id": empresa_id})).mappings()]


# --- solicitudes de plan Pago (01 RF-ADM-011 y RF-ADM-012; 00 §6.5)


async def _solicitud(sesion: AsyncSession, solicitud_id: UUID) -> RowMapping:
    fila = (
        (
            await sesion.execute(
                text(
                    "SELECT s.*, e.estado AS empresa_estado FROM abasto.solicitud_plan_pago s "
                    "JOIN abasto.empresa e ON e.id = s.empresa_id WHERE s.id = :id FOR UPDATE OF s"
                ),
                {"id": solicitud_id},
            )
        )
        .mappings()
        .first()
    )
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return fila


def _exigir_estado(fila: RowMapping, *permitidos: str) -> None:
    if fila["estado"] not in permitidos:
        raise ErrorAbasto(
            CodigoError.TRANSICION_NO_PERMITIDA,
            mensaje="La solicitud ya no está en un estado que permita este paso.",
            detalle={"estado": fila["estado"]},
        )


async def _auditar_solicitud(
    sesion: AsyncSession, fila: RowMapping, nuevo: str, extra: Mapping[str, object] | None = None
) -> None:
    await registrar_auditoria(
        sesion,
        Accion.SOLICITUD_PLAN_ESTADO_CAMBIADO,
        "solicitud_plan_pago",
        fila["id"],
        {"id": fila["id"], "estado": fila["estado"]},
        {"id": fila["id"], "estado": nuevo},
        {"empresa_id": str(fila["empresa_id"]), **(extra or {})},
        sin_empresa=True,
    )


async def registrar_contacto_directo(
    sesion: AsyncSession,
    empresa_id: UUID,
    *,
    contacto_nombre: str,
    contacto_correo: str,
    contacto_telefono: str | None,
    sucursales_estimadas: int | None,
    fecha_llamada: date,
    notas: str | None,
) -> UUID:
    """01 RF-ADM-011.CA1: nace en `llamada_agendada` con origen `contacto_directo`."""
    estado = (await sesion.execute(text("SELECT estado FROM abasto.empresa WHERE id = :id"), {"id": empresa_id})).scalar()
    if estado is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    if estado != "activa" or not es_plan_sin_pago(await plan_asignado_de(sesion, empresa_id)):
        raise ErrorAbasto(
            CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Solo una empresa activa en prueba puede pasar a un plan de pago."
        )
    abierta = await sesion.execute(
        text("SELECT 1 FROM abasto.solicitud_plan_pago WHERE empresa_id = :id AND estado = ANY(:abiertas)"),
        {"id": empresa_id, "abiertas": list(ABIERTAS)},
    )
    if abierta.first() is not None:
        raise ErrorAbasto(CodigoError.SOLICITUD_ABIERTA, mensaje="Tu empresa ya tiene una solicitud de plan Pago en curso.")
    nueva: UUID = (
        await sesion.execute(
            text(
                """
                INSERT INTO abasto.solicitud_plan_pago
                    (empresa_id, estado, origen, contacto_nombre, contacto_correo, contacto_telefono, sucursales_estimadas,
                     fecha_llamada, notas, agendada_en)
                VALUES (:empresa_id, 'llamada_agendada', 'contacto_directo', :nombre, :correo, :telefono, :sucursales,
                        :fecha, :notas, now())
                RETURNING id
                """
            ),
            {
                "empresa_id": empresa_id,
                "nombre": contacto_nombre,
                "correo": contacto_correo,
                "telefono": contacto_telefono,
                "sucursales": sucursales_estimadas,
                "fecha": fecha_llamada,
                "notas": notas,
            },
        )
    ).scalar_one()
    await registrar_auditoria(
        sesion,
        Accion.SOLICITUD_PLAN_CREADA,
        "solicitud_plan_pago",
        nueva,
        None,
        {"id": nueva, "estado": "llamada_agendada", "origen": "contacto_directo"},
        {"empresa_id": str(empresa_id)},
        sin_empresa=True,
    )
    return nueva


async def agendar(sesion: AsyncSession, solicitud_id: UUID, fecha_llamada: date) -> None:
    """`solicitada → llamada_agendada`, o cambia la fecha de una ya agendada (RF-ADM-011.CA2)."""
    fila = await _solicitud(sesion, solicitud_id)
    _exigir_estado(fila, "solicitada", "llamada_agendada")
    if fila["estado"] == "llamada_agendada":
        await sesion.execute(
            text("UPDATE abasto.solicitud_plan_pago SET fecha_llamada = :f WHERE id = :id"),
            {"f": fecha_llamada, "id": solicitud_id},
        )
        return
    await sesion.execute(
        text(
            "UPDATE abasto.solicitud_plan_pago SET estado = 'llamada_agendada', fecha_llamada = :f, agendada_en = now(), "
            "estado_cambiado_en = now() WHERE id = :id"
        ),
        {"f": fecha_llamada, "id": solicitud_id},
    )
    await _auditar_solicitud(sesion, fila, "llamada_agendada", {"fecha_llamada": fecha_llamada.isoformat()})


async def integrar(sesion: AsyncSession, solicitud_id: UUID) -> None:
    """`llamada_agendada → integrando` (RF-ADM-011.CA3). C6 ya responde con Pago y la integración queda `pendiente`."""
    fila = await _solicitud(sesion, solicitud_id)
    _exigir_estado(fila, "llamada_agendada")
    await sesion.execute(
        text(
            "UPDATE abasto.solicitud_plan_pago SET estado = 'integrando', integrando_en = now(), estado_cambiado_en = now() "
            "WHERE id = :id"
        ),
        {"id": solicitud_id},
    )
    await sesion.execute(
        text("INSERT INTO abasto.integracion_plan_pago (empresa_id) VALUES (:e) ON CONFLICT (empresa_id) DO NOTHING"),
        {"e": fila["empresa_id"]},
    )
    await _auditar_solicitud(sesion, fila, "integrando")


async def _plazo_de_transferencia(sesion: AsyncSession) -> int:
    """Los días para confirmar. 422 si el cliente no tendría dónde transferir."""
    if not precios.transferencia_usable(await precios.valor(sesion, precios.CLAVE_TRANSFERENCIA)):
        raise ErrorAbasto(
            CodigoError.VALIDACION,
            mensaje="Antes de cobrar por transferencia, carga los datos de tu cuenta en Plataforma > Precios: al menos el banco "
            "y el número de la cuenta.",
        )
    return int(await precios.valor(sesion, precios.CLAVE_PLAZO_TRANSFERENCIA) or 5)


async def activar(
    sesion: AsyncSession,
    solicitud_id: UUID,
    usuario_id: UUID,
    *,
    precio_acordado_clp: Decimal,
    forma_cobro: str,
    limites_propios: Mapping[str, Valor] | None,
    motivo: str | None,
    descuento_dias_clp: Decimal | None = None,
) -> UUID:
    """`integrando → activo` y plan Pago asignado, en una sola transacción (RF-ADM-012.CA2, CA6 y CA7).

    Si la empresa canceló su plan anterior y todavía corre, `descuento_dias_clp` es lo que se descuenta del primer pago por los
    días que no alcanza a usar (spec 2026-12-16)."""
    fila = await _solicitud(sesion, solicitud_id)
    _exigir_estado(fila, "integrando")
    if fila["empresa_estado"] != "activa":
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="La empresa no está activa.")
    if precio_acordado_clp == 0 and not motivo:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Con precio 0 escribe el motivo, por ejemplo «piloto».")
    # Lo acordado queda fijo en la solicitud: cambiar el plan o el precio después no altera lo que el cliente debe transferir.
    condiciones = {**(fila["condiciones"] or {}), "precio_acordado_clp": int(precio_acordado_clp)}
    await asignado_vigente_para_cambiar(sesion, fila["empresa_id"])  # bloqueado: el término no cambia mientras se calcula
    descuento = cambio_de_plan.condiciones_del_descuento(
        await cambio_de_plan.en_curso(sesion, fila["empresa_id"], str(fila["plan_codigo"]), hoy_en_santiago()),
        None if descuento_dias_clp is None else int(descuento_dias_clp),
        precio_del_primer_pago(condiciones, str(fila["periodicidad"])) or 0,
    )
    if descuento is not None:
        condiciones["cambio_de_plan"] = descuento
    # Con transferencia y algo por pagar (el precio o la puesta en marcha), queda un pago por confirmar: el cliente ve los datos y
    # el fundador lo confirma al recibirlo. La factura se lleva fuera de Abasto.
    por_transferir = precio_del_primer_pago(condiciones, str(fila["periodicidad"])) or 0
    por_cobrar = forma_cobro == "transferencia" and (por_transferir > 0 or puesta_en_marcha_a_pagar(condiciones) > 0)
    plazo = await _plazo_de_transferencia(sesion) if por_cobrar else None
    # Los días del plan anterior alcanzaron para todo el primer pago: queda pagado, sin una transferencia que esperar.
    cubierto = forma_cobro == "transferencia" and not por_cobrar and precio_acordado_clp > 0
    plan_id = await activar_plan_pago(
        sesion,
        fila["empresa_id"],
        activado_por=usuario_id,
        solicitud_plan_pago_id=solicitud_id,
        precio_acordado_clp=precio_acordado_clp,
        forma_cobro=forma_cobro,
        limites_propios=limites_propios,
        motivo=motivo or "Activación del plan de pago",
        codigo=str(fila["plan_codigo"]),
    )
    await sesion.execute(
        text(
            "UPDATE abasto.solicitud_plan_pago SET estado = 'activo', activada_en = now(), estado_cambiado_en = now(), "
            "transferencia_confirmar_antes_de = now() + make_interval(days => CAST(:plazo AS integer)), "
            "transferencia_confirmada_en = CASE WHEN :cubierto THEN now() END, "
            "transferencia_confirmada_por = CASE WHEN :cubierto THEN CAST(:u AS uuid) END, "
            "condiciones = CAST(:condiciones AS jsonb) WHERE id = :id"
        ),
        {
            "id": solicitud_id,
            "plazo": 0 if cubierto else plazo,
            "cubierto": cubierto,
            "u": usuario_id,
            "condiciones": json.dumps(condiciones),
        },
    )
    await _auditar_solicitud(sesion, fila, "activo")
    await registrar_auditoria(
        sesion,
        Accion.PLAN_ASIGNADO_CREADO,
        FILA_PLAN_ASIGNADO,
        plan_id,
        None,
        {"id": plan_id, "precio_acordado_clp": int(precio_acordado_clp), "forma_cobro": forma_cobro},
        {"empresa_id": str(fila["empresa_id"]), "solicitud_plan_pago_id": str(solicitud_id), "cambio_de_plan": descuento},
        sin_empresa=True,
    )
    return plan_id


async def descartar(
    sesion: AsyncSession, solicitud_id: UUID, usuario_id: UUID, motivo: str, texto_motivo: str | None
) -> UUID | None:
    """Descarta una solicitud no terminal (RF-ADM-011.CA5). TODO(definitiva): la selección de RF-ADM-013 si queda sobre Gratis."""
    fila = await _solicitud(sesion, solicitud_id)
    _exigir_estado(fila, *ABIERTAS)
    await sesion.execute(
        text(
            "UPDATE abasto.solicitud_plan_pago SET estado = 'descartada', motivo_descarte = :m, motivo_descarte_texto = :t, "
            "descartada_en = now(), descartada_por = :u, estado_cambiado_en = now() WHERE id = :id"
        ),
        {"m": motivo, "t": texto_motivo, "u": usuario_id, "id": solicitud_id},
    )
    await _auditar_solicitud(sesion, fila, "descartada", {"motivo_descarte": motivo})
    # Con la solicitud cerrada, su reunión de puesta en marcha agendada se cancela (RF-PLAT-074.CA6). Devuelve su id.
    return await agenda.cancelar_de_la_solicitud(sesion, solicitud_id, usuario_id, motivo="El fundador cerró la solicitud")


async def anotar(sesion: AsyncSession, solicitud_id: UUID, notas: str | None) -> None:
    await _solicitud(sesion, solicitud_id)
    await sesion.execute(
        text("UPDATE abasto.solicitud_plan_pago SET notas = :n WHERE id = :id"), {"n": notas, "id": solicitud_id}
    )


# --- acceso de soporte (01 RF-ADM-040 y RF-ADM-042.CA3)


VENCER_ACCESOS_SOPORTE = text(
    """
    WITH vencidos AS (
        SELECT id, estado FROM abasto.acceso_soporte
         WHERE empresa_id = coalesce(CAST(:e AS uuid), app.empresa_actual())
           AND ((estado = 'solicitado' AND solicitud_vence_en IS NOT NULL AND solicitud_vence_en <= now())
                OR (estado = 'autorizado' AND vence_en <= now()))
           FOR UPDATE
    )
    UPDATE abasto.acceso_soporte a
       SET estado = 'vencido',
           terminado_en = least(now(), CASE WHEN v.estado = 'solicitado' THEN a.solicitud_vence_en ELSE a.vence_en END)
      FROM vencidos v WHERE a.id = v.id
    RETURNING a.id, v.estado AS antes
    """
)
"""Pasa a `vencido` los pedidos de soporte sin respuesta que pasaron su plazo y los accesos que ya terminaron, de la empresa
`:e` (o, si es nulo, la del contexto). Devuelve cada id con su estado anterior. `terminado_en` es cuando venció el plazo, no
cuando alguien lo notó (cuarta vuelta, T47)."""


async def vencer_accesos(sesion: AsyncSession) -> None:
    """Vence lo que pasó su plazo (`VENCER_ACCESOS_SOPORTE`) y deja `acceso_soporte.vencido` en la auditoría de cada uno
    (tercera vuelta de seguridad, N11: antes el acceso terminaba sin rastro)."""
    for acceso_id, antes in (await sesion.execute(VENCER_ACCESOS_SOPORTE, {"e": None})).all():
        await registrar_auditoria(
            sesion,
            Accion.ACCESO_SOPORTE_VENCIDO,
            "acceso_soporte",
            acceso_id,
            {"estado": antes},
            {"estado": "vencido"},
            {"motivo": "plazo_cumplido"},
        )


async def vencer_accesos_como_sistema(motor: AsyncEngine, empresa_id: UUID, traza: str) -> None:
    """Vence los pedidos y accesos de soporte cuyo plazo pasó, con el contexto `sistema` de la empresa (como
    `eliminacion.ajustar_como_sistema`): la única política UPDATE de la plataforma solo deja revocar (revisión 12-12-2026 #2)."""
    async with sesion_de_empresa(motor, contexto_de_trabajo(empresa_id, traza, None)) as sesion:
        await vencer_accesos(sesion)


async def pedir_acceso(
    sesion: AsyncSession, empresa_id: UUID, usuario_id: UUID, *, alcance: str, duracion_horas: int, motivo: str
) -> UUID:
    await validar_duracion_soporte(sesion, duracion_horas)
    vigencia = await clave_entera(sesion, "soporte_solicitud_vigencia_horas")
    estado = (await sesion.execute(text("SELECT estado FROM abasto.empresa WHERE id = :id"), {"id": empresa_id})).scalar()
    if estado is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    if estado != "activa":
        raise ErrorAbasto(
            CodigoError.TRANSICION_NO_PERMITIDA,
            mensaje=f"No se puede pedir acceso de soporte mientras la empresa esté {estado.replace('_', ' ')}.",
        )
    # Revisión 12-12-2026 #32: un pedido sin respuesta vence en `solicitud_vence_en`; antes bloqueaba para siempre. Lo vence
    # `vencer_accesos_como_sistema`, que la ruta corre antes de esta transacción: la RLS no deja a la plataforma vencerlo.
    abierto = await sesion.execute(
        text("SELECT 1 FROM abasto.acceso_soporte WHERE empresa_id = :id AND estado IN ('solicitado', 'autorizado')"),
        {"id": empresa_id},
    )
    if abierto.first() is not None:
        raise ErrorAbasto(
            CodigoError.ACCESO_SOPORTE_VIGENTE, mensaje="La empresa ya tiene un acceso de soporte pedido o vigente."
        )
    nuevo: UUID = (
        await sesion.execute(
            text(
                """
                INSERT INTO abasto.acceso_soporte
                    (empresa_id, estado, alcance, motivo, duracion_horas, solicitado_por, solicitud_vence_en)
                VALUES (:e, 'solicitado', :alcance, :motivo, :horas, :u, now() + make_interval(hours => :vigencia))
                RETURNING id
                """
            ),
            {
                "e": empresa_id,
                "alcance": alcance,
                "motivo": motivo,
                "horas": duracion_horas,
                "u": usuario_id,
                "vigencia": vigencia,
            },
        )
    ).scalar_one()
    await registrar_auditoria(
        sesion,
        Accion.ACCESO_SOPORTE_SOLICITADO,
        "acceso_soporte",
        nuevo,
        None,
        {"id": nuevo, "estado": "solicitado", "alcance": alcance, "duracion_horas": duracion_horas},
        {"empresa_id": str(empresa_id)},
        sin_empresa=True,
    )
    return nuevo


async def terminar_acceso(sesion: AsyncSession, acceso_id: UUID, usuario_id: UUID) -> None:
    """ "Terminar ahora" (RF-ADM-042.CA3): `autorizado → revocado`."""
    fila = (
        (
            await sesion.execute(
                text("SELECT id, empresa_id, estado FROM abasto.acceso_soporte WHERE id = :id FOR UPDATE"), {"id": acceso_id}
            )
        )
        .mappings()
        .first()
    )
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    if fila["estado"] != "autorizado":
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Solo se termina un acceso autorizado.")
    await sesion.execute(
        text("UPDATE abasto.acceso_soporte SET estado = 'revocado', terminado_en = now(), terminado_por = :u WHERE id = :id"),
        {"u": usuario_id, "id": acceso_id},
    )
    await registrar_auditoria(
        sesion,
        Accion.ACCESO_SOPORTE_REVOCADO,
        "acceso_soporte",
        acceso_id,
        {"id": acceso_id, "estado": "autorizado"},
        {"id": acceso_id, "estado": "revocado"},
        {"empresa_id": str(fila["empresa_id"])},
        sin_empresa=True,
    )


# --- integración a mano del sistema de ventas (decisión del fundador, 13-11-2026)


async def guardar_integracion(sesion: AsyncSession, empresa_id: UUID, estado: str, notas: str | None) -> None:
    """Crea o cambia la integración de una empresa en Pago o integrando. TODO(definitiva): conector de la etapa 2."""
    empresa = await _empresa(sesion, empresa_id)
    plan = await plan_asignado_de(sesion, empresa_id)
    if es_plan_sin_pago(plan) and empresa["solicitud_plan_pago_estado"] != "integrando":
        raise ErrorAbasto(
            CodigoError.TRANSICION_NO_PERMITIDA, mensaje="La integración es para empresas en Pago o integrándose a Pago."
        )
    antes = (await sesion.execute(_INTEGRACION, {"id": empresa_id})).mappings().first()
    await sesion.execute(
        text(
            """
            INSERT INTO abasto.integracion_plan_pago (empresa_id, avance, notas) VALUES (:e, :estado, :notas)
            ON CONFLICT (empresa_id) DO UPDATE SET notas = EXCLUDED.notas, avance = EXCLUDED.avance,
                avance_cambiado_en = CASE WHEN abasto.integracion_plan_pago.avance = EXCLUDED.avance
                                          THEN abasto.integracion_plan_pago.avance_cambiado_en ELSE now() END
            """
        ),
        {"e": empresa_id, "estado": estado, "notas": notas},
    )
    # TODO(definitiva): acción propia `integracion_plan_pago.actualizada` en 01 §7.1; hasta entonces, datos de la empresa.
    await registrar_auditoria(
        sesion,
        Accion.EMPRESA_DATOS_ACTUALIZADOS,
        "integracion_plan_pago",
        empresa_id,
        None if antes is None else {"id": empresa_id, "estado": antes["estado"]},
        {"id": empresa_id, "estado": estado},
        {"empresa_id": str(empresa_id), "sistema_ventas": empresa["sistema_ventas"]},
        sin_empresa=True,
    )


# --- prueba de 30 días (decisión del fundador, 17-11-2026)


async def extender_prueba_de(sesion: AsyncSession, empresa_id: UUID, dias: int, usuario_id: UUID, motivo: str) -> datetime:
    """Alarga la prueba de una empresa y lo deja en la auditoría, como la activación de un plan."""
    await _empresa(sesion, empresa_id)
    plan_id, vence_en = await extender_prueba(sesion, empresa_id, dias, activado_por=usuario_id, motivo=motivo)
    await registrar_auditoria(
        sesion,
        Accion.PLAN_ASIGNADO_CREADO,
        FILA_PLAN_ASIGNADO,
        plan_id,
        None,
        {"vence_en": vence_en.isoformat(), "dias": dias},
        {"empresa_id": str(empresa_id), "motivo": motivo},
        sin_empresa=True,
    )
    return vence_en


# --- contratación directa (01 RF-PLAT-073.CA4; decisión del fundador del 18-11-2026)


async def confirmar_transferencia(sesion: AsyncSession, solicitud_id: UUID, usuario_id: UUID) -> RowMapping:
    """El fundador confirma que llegó la transferencia de una contratación directa.

    También si el cliente canceló con la transferencia todavía por confirmar (spec 2026-11-27-cobro, §3): esa deuda no se pierde,
    y si el pago llega el fundador lo registra igual.
    """
    fila = await _solicitud(sesion, solicitud_id)
    if not _con_transferencia_por_confirmar(fila):
        raise ErrorAbasto(
            CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Esta contratación no tiene una transferencia por confirmar."
        )
    await sesion.execute(
        text(
            "UPDATE abasto.solicitud_plan_pago SET transferencia_confirmada_en = now(), transferencia_confirmada_por = :u "
            "WHERE id = :id"
        ),
        {"u": usuario_id, "id": solicitud_id},
    )
    await registrar_auditoria(
        sesion,
        Accion.EMPRESA_CONDICIONES_CAMBIADAS,
        "solicitud_plan_pago",
        solicitud_id,
        {"id": solicitud_id, "transferencia_confirmada": False},
        {"id": solicitud_id, "transferencia_confirmada": True},
        {"empresa_id": str(fila["empresa_id"])},
        sin_empresa=True,
    )
    return fila


def _con_transferencia_por_confirmar(fila: RowMapping) -> bool:
    return (
        fila["estado"] in ("activo", "cancelada")
        and fila["transferencia_confirmar_antes_de"] is not None
        and not fila["transferencia_confirmada_en"]
    )


async def anular_transferencia(sesion: AsyncSession, solicitud_id: UUID, motivo: str) -> RowMapping:
    """El fundador da por anulada la primera transferencia de una contratación que el cliente **canceló** sin pagarla
    (spec 2026-11-27-cobro, §3): deja de estar por confirmar y de contarse como atrasada. No se borra nada; el plazo que tenía y
    el motivo quedan en la auditoría y en `condiciones.transferencia_anulada_en`. Con la contratación activa no se anula: para
    eso están «Corregir el monto» o el cambio a factura."""
    fila = await _solicitud(sesion, solicitud_id)
    if fila["estado"] != "cancelada" or not _con_transferencia_por_confirmar(fila):
        raise ErrorAbasto(
            CodigoError.TRANSICION_NO_PERMITIDA,
            mensaje="Solo se anula la transferencia por confirmar de una contratación que el cliente canceló.",
        )
    await sesion.execute(
        text(
            "UPDATE abasto.solicitud_plan_pago SET transferencia_confirmar_antes_de = NULL, "
            "condiciones = coalesce(condiciones, '{}'::jsonb) || jsonb_build_object('transferencia_anulada_en', now(), "
            "'transferencia_anulada_motivo', CAST(:m AS text)) WHERE id = :id"
        ),
        {"m": motivo, "id": solicitud_id},
    )
    await registrar_auditoria(
        sesion,
        Accion.EMPRESA_CONDICIONES_CAMBIADAS,
        "solicitud_plan_pago",
        solicitud_id,
        {"id": solicitud_id, "transferencia_confirmar_antes_de": fila["transferencia_confirmar_antes_de"].isoformat()},
        {"id": solicitud_id, "transferencia_confirmar_antes_de": None, "transferencia_anulada": True},
        {"empresa_id": str(fila["empresa_id"]), "motivo": motivo},
        sin_empresa=True,
    )
    return fila


_NO_CORREGIBLE: Final = "Esta contratación no tiene una transferencia sin confirmar que corregir."
_POSTERIOR = text(
    "SELECT 1 FROM abasto.solicitud_plan_pago WHERE empresa_id = :e AND estado = 'activo' AND activada_en > :desde LIMIT 1"
)


async def corregir_transferencia(
    sesion: AsyncSession,
    solicitud_id: UUID,
    *,
    precio_acordado_clp: Decimal,
    puesta_en_marcha_uf: Decimal | None,
    motivo: str,
    usuario_id: UUID,
    descuento_dias_clp: Decimal | None = None,
) -> dict[str, Any]:
    """El fundador corrige el monto fijo de una transferencia sin confirmar o, si se había quitado al pasar a factura y la empresa
    volvió a transferencia, la reabre. Reabierta o vencida, parte un plazo nuevo: no se pide pagar antes de una fecha que ya pasó.
    No cambia el plan ni su precio vigente (eso es `cambiar_plan`)."""
    previa = (
        await sesion.execute(
            text("SELECT empresa_id, estado FROM abasto.solicitud_plan_pago WHERE id = :id"), {"id": solicitud_id}
        )
    ).first()
    if previa is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    if previa.estado != "activo":
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje=_NO_CORREGIBLE)
    # Primero el plan y después la solicitud, como `cambiar_plan`: así dos cambios a la vez no se bloquean entre sí.
    vigente = await asignado_vigente_para_cambiar(sesion, previa.empresa_id)
    fila = await _solicitud(sesion, solicitud_id)
    posterior = (await sesion.execute(_POSTERIOR, {"e": fila["empresa_id"], "desde": fila["activada_en"]})).first()
    if fila["transferencia_confirmada_en"] or posterior is not None:
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje=_NO_CORREGIBLE)
    if fila["empresa_estado"] != "activa" or vigente is None or vigente["codigo"] not in PLANES_ELEGIBLES:
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="La empresa no está activa con un plan de pago.")
    vence = fila["transferencia_confirmar_antes_de"]
    reabre = vence is None
    if reabre and vigente["forma_cobro"] != "transferencia":
        raise ErrorAbasto(
            CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Primero cambia la forma de cobro de la empresa a transferencia."
        )
    antes = dict(fila["condiciones"] or {})
    if reabre and "transferencia_quitada_en" not in antes:
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje=_NO_CORREGIBLE)
    ahora = datetime.now(UTC)
    plazo_nuevo = reabre or vence < ahora
    condiciones = {**antes, "precio_acordado_clp": int(precio_acordado_clp), "transferencia_cambio_en": ahora.isoformat()}
    if reabre:
        # La puesta en marcha pudo pagarse con la factura: se cobra solo si el fundador lo dice.
        del condiciones["transferencia_quitada_en"]
        condiciones["puesta_en_marcha_a_pagar_uf"] = 0
    if puesta_en_marcha_uf is not None:
        condiciones["puesta_en_marcha_a_pagar_uf"] = float(puesta_en_marcha_uf)
    anual = fila["periodicidad"] == "anual"
    cambio = cambio_de_plan.corregir_descuento(
        antes.get("cambio_de_plan"),
        None if descuento_dias_clp is None else int(descuento_dias_clp),
        int(precio_acordado_clp) * (12 if anual else 1),
        reabre=reabre,
    )
    if cambio is not None:
        condiciones["cambio_de_plan"] = cambio
    sin_transferir = not precio_del_primer_pago(condiciones, str(fila["periodicidad"])) and (
        puesta_en_marcha_a_pagar(condiciones) == 0
    )
    # El descuento por los días del plan anterior paga todo el primer período: queda confirmada, como al activar.
    cubierta = sin_transferir and precio_acordado_clp > 0
    if sin_transferir and not cubierta:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Con ese monto no queda nada por transferir.")
    plazo = 0 if cubierta else await _plazo_de_transferencia(sesion)
    if plazo_nuevo:
        condiciones["transferencia_reabierta_en"] = ahora.isoformat()  # desde aquí se cuentan los recordatorios
    nueva_fecha: datetime = (
        await sesion.execute(
            text(
                "UPDATE abasto.solicitud_plan_pago SET condiciones = CAST(:condiciones AS jsonb), "
                "transferencia_confirmar_antes_de = CASE WHEN :nuevo THEN now() + make_interval(days => CAST(:plazo AS integer)) "
                "ELSE transferencia_confirmar_antes_de END, "
                "transferencia_confirmada_en = CASE WHEN :cubierta THEN now() END, "
                "transferencia_confirmada_por = CASE WHEN :cubierta THEN CAST(:u AS uuid) END "
                "WHERE id = :id RETURNING transferencia_confirmar_antes_de"
            ),
            {
                "id": solicitud_id,
                "condiciones": json.dumps(condiciones),
                "plazo": plazo,
                "nuevo": plazo_nuevo,
                "cubierta": cubierta,
                "u": usuario_id,
            },
        )
    ).scalar_one()

    def auditable(c: Mapping[str, Any], fecha: datetime | None) -> dict[str, Any]:
        return {
            "id": solicitud_id,
            "precio_acordado_clp": c.get("precio_acordado_clp"),
            "puesta_en_marcha_a_pagar_uf": c.get("puesta_en_marcha_a_pagar_uf"),
            "cambio_de_plan": c.get("cambio_de_plan"),
            "transferencia_confirmar_antes_de": None if fecha is None else fecha.isoformat(),
        }

    await registrar_auditoria(
        sesion,
        Accion.EMPRESA_CONDICIONES_CAMBIADAS,
        "solicitud_plan_pago",
        solicitud_id,
        auditable(antes, vence),
        auditable(condiciones, nueva_fecha),
        {"empresa_id": str(fila["empresa_id"]), "motivo": motivo},
        sin_empresa=True,
    )
    return {
        "empresa_id": fila["empresa_id"],
        "plan_codigo": fila["plan_codigo"],
        "monto": monto_primer_pago(condiciones, fila["periodicidad"]),
        "vence": nueva_fecha,
        "reabierta": reabre,
        "cubierta": cubierta,
    }


async def transferencias_atrasadas(sesion: AsyncSession) -> int:
    """El aviso al fundador: contrataciones cuya transferencia no confirmó en `transferencia_plazo_confirmacion_dias`.

    TODO(definitiva): una alerta de plataforma y un correo del trabajador al vencer el plazo; hoy el panel lo calcula al abrir.
    """
    return int(
        (
            await sesion.execute(
                text(
                    "SELECT count(*) FROM abasto.solicitud_plan_pago WHERE estado IN ('activo', 'cancelada') "
                    "AND transferencia_confirmada_en IS NULL AND transferencia_confirmar_antes_de < now()"
                )
            )
        ).scalar_one()
    )


_ESTADO_EMPRESA = text("SELECT estado, motivo_suspension, revision FROM abasto.empresa WHERE id = :id FOR UPDATE")


async def suspender(
    sesion: AsyncSession, empresa_id: UUID, motivo: str, texto_motivo: str | None, revision: int | None = None
) -> None:
    """Suspende una empresa activa (00 §6.1). Su gente no entra hasta que el fundador la reactive; no se borra nada."""
    actual = (await sesion.execute(_ESTADO_EMPRESA, {"id": empresa_id})).mappings().first()
    if actual is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    if revision is not None:
        comprobar_revision(int(actual["revision"]), revision)
    if actual["estado"] != "activa":
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Solo se suspende una empresa activa.")
    await sesion.execute(
        text(
            "UPDATE abasto.empresa SET estado = 'suspendida', motivo_suspension = :m, motivo_suspension_texto = :t, "
            "suspendida_en = now() WHERE id = :id"
        ),
        {"m": motivo, "t": texto_motivo, "id": empresa_id},
    )
    await registrar_auditoria(
        sesion,
        Accion.EMPRESA_SUSPENDIDA,
        "empresa",
        empresa_id,
        {"id": empresa_id, "estado": "activa"},
        {"id": empresa_id, "estado": "suspendida", "motivo_suspension": motivo},
        {"empresa_id": str(empresa_id)},
        sin_empresa=True,
    )


async def reactivar(sesion: AsyncSession, empresa_id: UUID, revision: int | None = None) -> None:
    actual = (await sesion.execute(_ESTADO_EMPRESA, {"id": empresa_id})).mappings().first()
    if actual is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    if revision is not None:
        comprobar_revision(int(actual["revision"]), revision)
    if actual["estado"] != "suspendida":
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="La empresa no está suspendida.")
    await sesion.execute(
        text(
            "UPDATE abasto.empresa SET estado = 'activa', motivo_suspension = NULL, motivo_suspension_texto = NULL, "
            "suspendida_en = NULL WHERE id = :id"
        ),
        {"id": empresa_id},
    )
    await registrar_auditoria(
        sesion,
        Accion.EMPRESA_REACTIVADA,
        "empresa",
        empresa_id,
        {"id": empresa_id, "estado": "suspendida", "motivo_suspension": actual["motivo_suspension"]},
        {"id": empresa_id, "estado": "activa"},
        {"empresa_id": str(empresa_id)},
        sin_empresa=True,
    )


def _clp(valor: Decimal | None) -> int | None:
    return None if valor is None else int(valor)


_POR_TRANSFERIR = text(
    "SELECT id, transferencia_confirmar_antes_de FROM abasto.solicitud_plan_pago WHERE empresa_id = :e AND estado = 'activo' "
    "AND transferencia_confirmar_antes_de IS NOT NULL AND transferencia_confirmada_en IS NULL FOR UPDATE"
)


async def _quitar_transferencia_pendiente(sesion: AsyncSession, empresa_id: UUID, motivo: str) -> None:
    """Con factura ya no hay transferencia que esperar ni recordar. El plazo que tenía queda en la auditoría."""
    for fila in (await sesion.execute(_POR_TRANSFERIR, {"e": empresa_id})).all():
        await sesion.execute(
            text(
                "UPDATE abasto.solicitud_plan_pago SET transferencia_confirmar_antes_de = NULL, "
                "condiciones = coalesce(condiciones, '{}'::jsonb) || jsonb_build_object('transferencia_quitada_en', now()) "
                "WHERE id = :id"
            ),
            {"id": fila.id},
        )
        await registrar_auditoria(
            sesion,
            Accion.EMPRESA_CONDICIONES_CAMBIADAS,
            "solicitud_plan_pago",
            fila.id,
            {"id": fila.id, "transferencia_confirmar_antes_de": fila.transferencia_confirmar_antes_de.isoformat()},
            {"id": fila.id, "transferencia_confirmar_antes_de": None, "forma_cobro": "factura"},
            {"empresa_id": str(empresa_id), "motivo": motivo},
            sin_empresa=True,
        )


async def cambiar_plan(
    sesion: AsyncSession,
    empresa_id: UUID,
    usuario_id: UUID,
    *,
    plan_codigo: str | None,
    precio_acordado_clp: Decimal | None,
    forma_cobro: str | None,
    limites_propios: Mapping[str, Valor] | None,
    motivo: str,
) -> UUID:
    """Bajar de plan o cambiar las condiciones (precio, cobro, límites): cierra el plan vigente y abre otro, auditado.

    `plan_codigo` nulo deja el mismo plan. Solo baja (Corporativo → Premium → 1 sucursal); subir es una contratación.
    TODO(definitiva): al bajar a «1 sucursal» con varias sucursales activas, elegir cuál queda (RF-ADM-013).
    """
    await _empresa(sesion, empresa_id)
    actual = await asignado_vigente_para_cambiar(sesion, empresa_id)
    if actual is None or actual["codigo"] not in PLANES_ELEGIBLES:
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="La empresa no tiene un plan de pago.")
    destino = plan_codigo or str(actual["codigo"])
    if nivel_de_plan(destino) > nivel_de_plan(str(actual["codigo"])):
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Para subir de plan, la empresa contrata desde Abasto.")
    precio = precio_acordado_clp if precio_acordado_clp is not None else actual["precio_acordado_clp"]
    cobro = forma_cobro or actual["forma_cobro"]
    limites = dict(limites_propios) if limites_propios is not None else dict(actual["limites_propios"] or {})
    nuevo = await asignar_plan(
        sesion,
        empresa_id,
        destino,
        motivo,
        limites_propios=limites,
        activado_por=usuario_id,
        precio_acordado_clp=precio,
        forma_cobro=cobro,
        # Si el cliente ya canceló, cambiar las condiciones no le renueva el plan (spec 2026-12-16).
        termina_en=actual["termina_en"],
        termino_pedido_en=actual["termino_pedido_en"],
    )
    await registrar_auditoria(
        sesion,
        Accion.EMPRESA_CONDICIONES_CAMBIADAS,
        FILA_PLAN_ASIGNADO,
        nuevo,
        {
            "plan_codigo": actual["codigo"],
            "precio_acordado_clp": _clp(actual["precio_acordado_clp"]),
            "forma_cobro": actual["forma_cobro"],
            "limites_propios": actual["limites_propios"],
        },
        {"plan_codigo": destino, "precio_acordado_clp": _clp(precio), "forma_cobro": cobro, "limites_propios": limites},
        {"empresa_id": str(empresa_id), "motivo": motivo},
        sin_empresa=True,
    )
    if cobro == "factura":
        await _quitar_transferencia_pendiente(sesion, empresa_id, motivo)
    return nuevo
