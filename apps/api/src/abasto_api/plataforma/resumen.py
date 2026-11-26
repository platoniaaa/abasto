"""`resumen_empresa`: lo único que el panel del fundador lee de cada empresa (06 RF-SEG-006; 01 RF-ADM-002.CA4).

Se calcula dentro del contexto de cada empresa (rol `sistema`, el de un trabajo) y solo deja conteos y fechas: ni nombres ni
códigos de productos o proveedores, ni cantidades ni montos. El contexto de plataforma solo lo lee.

TODO(definitiva): lo corre el trabajador (`mantencion.resumen_empresas`, cada pocos minutos y al terminar cargas y corridas);
en el prototipo lo refresca la propia API al abrir el panel, empresa por empresa y con el mismo contexto de trabajo.
"""

from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from abasto_api.bd.adaptador import TODAS, ActorTipo, ContextoC7, RolContexto, sesion_de_empresa, sesion_de_plataforma
from abasto_api.errores.base_datos import EMPRESA_ELIMINADA
from abasto_api.planes import (
    CLAVES_QUE_SE_AVISAN,
    ClaveLimite,
    UsoNoDisponible,
    Valor,
    cupos_del_plan,
    inicio_del_mes,
    plan_efectivo,
)

_CONTEOS = text(
    """
    SELECT e.estado, e.creado_en AS empresa_creado_en, e.ultima_actividad_en,
           (SELECT count(*) FROM abasto.producto WHERE eliminado_en IS NULL) AS productos,
           (SELECT count(*) FROM abasto.sucursal WHERE activa AND eliminado_en IS NULL) AS sucursales_activas,
           (SELECT count(*) FROM abasto.membresia WHERE estado = 'activa') AS membresias_activas,
           (SELECT count(*) FROM abasto.membresia WHERE estado = 'activa' AND rol = 'comprador') AS compradores_activos,
           (SELECT count(*) FROM abasto.membresia WHERE estado = 'activa' AND rol = 'encargado_sucursal') AS encargados_activos,
           (SELECT count(*) FROM abasto.invitacion WHERE estado = 'pendiente' AND vence_en > now()) AS invitaciones_pendientes,
           -- TODO(definitiva): la última `carga_archivo` aceptada; el prototipo no guarda las cargas, sí sus filas.
           greatest((SELECT max(creado_en) FROM abasto.venta), (SELECT max(creado_en) FROM abasto.foto_stock))
               AS ultima_carga_aceptada_en,
           (SELECT count(*) FROM abasto.corrida_motor WHERE creado_en > now() - interval '7 days')
               AS corridas_exitosas_7_dias_corridos,
           (SELECT max(creado_en) FROM abasto.corrida_motor) AS ultima_corrida_exitosa_en,
           (SELECT fecha_corte FROM abasto.corrida_motor ORDER BY creado_en DESC LIMIT 1) AS ultima_corrida_fecha_datos,
           (SELECT estado FROM abasto.solicitud_plan_pago
             WHERE estado IN ('solicitada', 'llamada_agendada', 'integrando') LIMIT 1) AS solicitud_plan_pago_estado,
           EXISTS (SELECT 1 FROM abasto.sucursal WHERE rol = 'bodega_central' AND activa AND eliminado_en IS NULL)
               AS tiene_bodega_central,
           (SELECT count(*) FROM abasto.canal_persona c JOIN abasto.membresia m
              ON m.empresa_id = c.empresa_id AND m.usuario_id = c.usuario_id
             WHERE c.canal = 'whatsapp' AND c.verificado_en IS NOT NULL AND m.estado = 'activa') AS whatsapp_conectados
      FROM abasto.empresa e WHERE e.id = app.empresa_actual() AND e.estado <> 'eliminada'
    """
)
_GUARDAR = text(
    """
    INSERT INTO abasto.resumen_empresa AS r
        (plan_codigo, estado, empresa_creado_en, ultima_actividad_en, productos, limite_productos, sucursales_activas,
         limite_sucursales, membresias_activas, invitaciones_pendientes, usuarios, limite_usuarios, compradores_activos,
         encargados_activos, ultima_carga_aceptada_en, corridas_exitosas_7_dias_corridos, ultima_corrida_exitosa_en,
         ultima_corrida_fecha_datos, solicitud_plan_pago_estado, tiene_bodega_central, prueba_vence_en, whatsapp_conectados,
         limite_alcanzado_mes, actualizado_en)
    VALUES (:plan_codigo, :estado, :empresa_creado_en, :ultima_actividad_en, :productos, :limite_productos, :sucursales_activas,
            :limite_sucursales, :membresias_activas, :invitaciones_pendientes, :usuarios, :limite_usuarios, :compradores_activos,
            :encargados_activos, :ultima_carga_aceptada_en, :corridas_exitosas_7_dias_corridos, :ultima_corrida_exitosa_en,
            :ultima_corrida_fecha_datos, :solicitud_plan_pago_estado, :tiene_bodega_central, :prueba_vence_en,
            :whatsapp_conectados, :limite_alcanzado_mes, now())
    ON CONFLICT (empresa_id) DO UPDATE SET
        plan_codigo = EXCLUDED.plan_codigo, estado = EXCLUDED.estado, empresa_creado_en = EXCLUDED.empresa_creado_en,
        ultima_actividad_en = EXCLUDED.ultima_actividad_en, productos = EXCLUDED.productos,
        limite_productos = EXCLUDED.limite_productos, sucursales_activas = EXCLUDED.sucursales_activas,
        limite_sucursales = EXCLUDED.limite_sucursales, membresias_activas = EXCLUDED.membresias_activas,
        invitaciones_pendientes = EXCLUDED.invitaciones_pendientes, usuarios = EXCLUDED.usuarios,
        limite_usuarios = EXCLUDED.limite_usuarios, compradores_activos = EXCLUDED.compradores_activos,
        encargados_activos = EXCLUDED.encargados_activos, ultima_carga_aceptada_en = EXCLUDED.ultima_carga_aceptada_en,
        corridas_exitosas_7_dias_corridos = EXCLUDED.corridas_exitosas_7_dias_corridos,
        ultima_corrida_exitosa_en = EXCLUDED.ultima_corrida_exitosa_en,
        ultima_corrida_fecha_datos = EXCLUDED.ultima_corrida_fecha_datos,
        solicitud_plan_pago_estado = EXCLUDED.solicitud_plan_pago_estado,
        tiene_bodega_central = EXCLUDED.tiene_bodega_central, prueba_vence_en = EXCLUDED.prueba_vence_en,
        whatsapp_conectados = EXCLUDED.whatsapp_conectados,
        limite_alcanzado_mes = coalesce(EXCLUDED.limite_alcanzado_mes, r.limite_alcanzado_mes), actualizado_en = now()
    """
)
_EMPRESAS = text("SELECT id FROM abasto.empresa WHERE estado <> 'eliminada' ORDER BY id")


def _entero(valor: Valor) -> int:
    """Sucursales, usuarios y productos son NOT NULL en `plan`; el resumen los guarda como enteros."""
    if valor is None:
        raise RuntimeError("Un límite de sucursales, usuarios o productos no puede ser nulo")
    return int(valor)


async def _mes_con_limite(sesion: AsyncSession) -> str | None:
    """El mes en curso (`AAAA-MM`) si la empresa tiene alcanzado algún límite que deja algo en pausa (`CLAVES_QUE_SE_AVISAN`);
    `None` si no. El resumen conserva el mes ya marcado aunque después baje del límite."""
    try:
        cupos = await cupos_del_plan(sesion)
    except UsoNoDisponible:
        return None
    tocado = any(c.alcanzado for c in cupos if c.clave in CLAVES_QUE_SE_AVISAN)
    return f"{inicio_del_mes():%Y-%m}" if tocado else None


async def refrescar_resumen(sesion: AsyncSession) -> None:
    """Recalcula la fila de `resumen_empresa` de la empresa del contexto (que debe ver toda la empresa)."""
    fila = (await sesion.execute(_CONTEOS)).first()
    if fila is None:
        return  # eliminada: no se vuelve a crear su resumen
    efectivo = await plan_efectivo(sesion)
    conteos = dict(fila._mapping)
    conteos["usuarios"] = conteos["membresias_activas"] + conteos["invitaciones_pendientes"]
    await sesion.execute(
        _GUARDAR,
        {
            **conteos,
            "plan_codigo": efectivo.codigo_asignado or efectivo.codigo,
            "limite_productos": _entero(efectivo.limites[ClaveLimite.LIMITE_PRODUCTOS]),
            "limite_sucursales": _entero(efectivo.limites[ClaveLimite.LIMITE_SUCURSALES]),
            "limite_usuarios": _entero(efectivo.limites[ClaveLimite.LIMITE_USUARIOS]),
            "prueba_vence_en": efectivo.prueba_vence_en,
            "limite_alcanzado_mes": await _mes_con_limite(sesion),
        },
    )


def _contexto_de_trabajo(empresa_id: UUID, solicitud_id: str) -> ContextoC7:
    return ContextoC7.de_trabajo(empresa_id, solicitud_id, None)


def contexto_de_plataforma_del_sistema(solicitud_id: str) -> ContextoC7:
    """El contexto de plataforma del sistema, solo para listar las empresas que hay que resumir."""
    return ContextoC7(
        empresa_id=None,
        usuario_id=None,
        rol=RolContexto.PLATAFORMA,
        sucursal_ids=TODAS,
        acceso_soporte_id=None,
        es_plataforma=True,
        actor_tipo=ActorTipo.SISTEMA,
        solicitud_id=solicitud_id,
    )


async def refrescar_una(motor: AsyncEngine, empresa_id: UUID, solicitud_id: str) -> None:
    """Refresca el resumen de una empresa (la ficha lo pide al abrirse). TODO(definitiva): lo hace el trabajador."""
    async with sesion_de_empresa(motor, _contexto_de_trabajo(empresa_id, solicitud_id)) as sesion:
        await refrescar_resumen(sesion)


async def refrescar_todos(motor: AsyncEngine, solicitud_id: str | None = None) -> int:
    """Refresca el resumen de cada empresa no eliminada, cada una en su propia transacción. Devuelve cuántas resumió."""
    traza = solicitud_id or str(uuid4())
    async with sesion_de_plataforma(motor, contexto_de_plataforma_del_sistema(traza)) as sesion:
        ids = [UUID(str(f.id)) for f in (await sesion.execute(_EMPRESAS)).all()]
    for empresa_id in ids:
        try:
            async with sesion_de_empresa(motor, _contexto_de_trabajo(empresa_id, traza)) as sesion:
                await refrescar_resumen(sesion)
        except DBAPIError as error:  # se eliminó entre la lista y su turno: la base rechaza la fila
            if EMPRESA_ELIMINADA not in str(error.orig):
                raise
    return len(ids)
