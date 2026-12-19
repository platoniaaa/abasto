"""Rutas de empresa del plan y del soporte (07 §3.12, filas A y S-L; 01 RF-PLAT-065, 070, 071, 090 y RF-ADM-041).

`/plan`, `/solicitudes_plan_pago` y `/accesos_soporte` son del Administrador; `/soporte/*` las usa el super-admin en modo
soporte para saber dónde está y dejar el inicio y el término de su sesión en la auditoría.
"""

from dataclasses import asdict
from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import Field
from sqlalchemy import text

from abasto_api.auditoria.acciones import Accion as AccionAuditoria
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion, contexto_de_empresa
from abasto_api.autenticacion.tasa import exigir_tasa
from abasto_api.controles import dependencias_de_empresa
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.esquemas.equipo import CorreoInvitado
from abasto_api.idempotencia import ClaveRegistrada, con_idempotencia
from abasto_api.permisos import Accion
from abasto_api.piloto import detalle_de_solicitud, titulo_de_solicitud
from abasto_api.planes import plan_efectivo, planes_elegibles, resumen_c6
from abasto_api.plataforma import cobro, correos, correos_reunion, de_la_empresa, panel, precios
from abasto_api.revision_fila import comprobar_revision, exigir_if_match
from abasto_api.trabajos.correos_ciclo import (
    CORREO_COMPROBANTE,
    avisar_evento,
    monto_primer_pago,
    referencia_de,
)

enrutador = APIRouter(tags=["plan_y_soporte"])
_idem = con_idempotencia(contexto_de_empresa)


class NuevaSolicitud(ModeloEntrada):
    contacto_nombre: Annotated[str, Field(min_length=2, max_length=80)]
    contacto_correo: CorreoInvitado
    contacto_telefono: Annotated[str, Field(max_length=30)] | None = None
    sucursales_estimadas: Annotated[int, Field(ge=1)] | None = None
    notas_cliente: Annotated[str, Field(max_length=1000)] | None = None
    # Decisión del fundador del 17-11-2026: se elige entre "1 sucursal" y "Multisucursal" (el Pago con bodega central).
    plan_codigo: Literal["una_sucursal", "pago", "corporativo"] = "pago"


class Contratar(ModeloEntrada):
    """«Contratar» (01 RF-PLAT-073.CA4): «1 sucursal» queda activa al confirmar; «Multisucursal» pide la puesta en marcha."""

    plan_codigo: Literal["pago", "corporativo", "una_sucursal"]
    """La web ofrece Premium (`pago`) y Corporativo; «1 sucursal» queda en la API hasta que el fundador decida."""
    periodicidad: Literal["mensual", "anual"]
    contacto_nombre: Annotated[str, Field(min_length=2, max_length=80)]
    contacto_correo: CorreoInvitado
    contacto_telefono: Annotated[str, Field(max_length=30)] | None = None
    sucursales_estimadas: Annotated[int, Field(ge=1)] | None = None
    fecha_puesta_en_marcha: date | None = None
    """Opcional desde la agenda propia (RF-PLAT-074): sin ella, el cliente agenda la reunión con `/reunion_puesta_en_marcha`."""
    notas_cliente: Annotated[str, Field(max_length=1000)] | None = None


_PEDIR_PLAN = [*dependencias_de_empresa(Accion.SOLICITUD_PLAN_GESTIONAR), Depends(exigir_tasa("tasa_solicitudes_plan_por_dia"))]
"""Pedir o contratar un plan cuenta en `tasa_solicitudes_plan_por_dia` (06 RF-SEG-017). Los correos de contratar y retirar van a
los Administradores de la empresa, no al correo de contacto que se escribe en el formulario: si no, cualquiera mandaba correos
con la marca de Abasto a una dirección ajena, una y otra vez (revisión 12-12-2026 #30)."""
NOMBRE_PLAN = {"una_sucursal": "1 sucursal", "pago": "Premium", "corporativo": "Corporativo"}


def texto_condiciones(plan_codigo: str, periodicidad: str, condiciones: dict[str, Any]) -> str:
    """«Mensual · 2 UF/mes + IVA · sin instalación»: lo que dicen los correos y el panel de lo contratado."""
    mensual = condiciones.get("mensual_uf")
    partes = [periodicidad.capitalize(), "precio a conversar" if mensual is None else f"{mensual} UF/mes + IVA"]
    if condiciones.get("sucursal_adicional_uf"):
        partes.append(f"{condiciones['sucursal_adicional_uf']} UF por sucursal adicional")
    if condiciones.get("puesta_en_marcha_uf"):
        partes.append(f"puesta en marcha {condiciones.get('puesta_en_marcha_a_pagar_uf')} UF")
    return f"Plan {NOMBRE_PLAN.get(plan_codigo, plan_codigo)} · " + " · ".join(partes)


class Autorizar(ModeloEntrada):
    alcance: Literal["lectura", "lectura_escritura"] | None = None
    duracion_horas: Annotated[int, Field(ge=1)] | None = None


class AccesoDirecto(ModeloEntrada):
    alcance: Literal["lectura", "lectura_escritura"] = "lectura"
    duracion_horas: Annotated[int, Field(ge=1)] = 72
    motivo: Annotated[str, Field(min_length=10, max_length=500)]


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


async def _revision(
    solicitud: Request, tabla: Literal["solicitud_plan_pago", "acceso_soporte"], fila_id: UUID, pedida: int
) -> None:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        actual = (await sesion.execute(text(f"SELECT revision FROM abasto.{tabla} WHERE id = :id"), {"id": fila_id})).scalar()
    if actual is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    comprobar_revision(int(actual), pedida)


@enrutador.get("/plan", dependencies=dependencias_de_empresa(Accion.PLAN_VER))
async def ver_plan(solicitud: Request) -> dict[str, Any]:
    """01 RF-PLAT-065: plan, funciones, límites, uso y la solicitud de Pago en curso."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        c6 = await resumen_c6(sesion)
        efectivo = await plan_efectivo(sesion)
        solicitudes = await de_la_empresa.mis_solicitudes(sesion)
        puede = await de_la_empresa.puede_pedir_pago(sesion)
        # El que canceló y todavía corre no se ofrece: para conservarlo está «Seguir con mi plan» (spec 2026-12-16).
        catalogo = [
            p for p in await planes_elegibles(sesion) if efectivo.termina_en is None or p["codigo"] != efectivo.codigo_asignado
        ]
        condiciones = await precios.vigentes(sesion)
        cobro_mensual = cobro.resumen(await cobro.pendientes(sesion, cobro.hoy_en_santiago()))
        cancelacion = await de_la_empresa.cancelacion_del_plan(sesion)
    abierta = next((s for s in solicitudes if s["estado"] in ("solicitada", "llamada_agendada", "integrando")), None)
    pendiente = next(
        (
            s
            for s in solicitudes
            if s["estado"] == "activo" and s["transferencia_confirmar_antes_de"] and not s["transferencia_confirmada_en"]
        ),
        None,
    )
    return {
        "plan_codigo": c6.plan_codigo,
        "codigo_asignado": efectivo.codigo_asignado,
        "por_integracion": efectivo.por_integracion,
        "funciones": dict(c6.funciones),
        "limites": {k: None if v is None else int(v) for k, v in c6.limites.items()},
        "uso": None if c6.uso is None else {k: int(v) for k, v in c6.uso.items()},
        "cupos": [asdict(c) for c in c6.cupos],
        "solicitud_abierta": abierta,
        "puede_pedir_pago": puede and abierta is None,
        "prueba_vence_en": efectivo.prueba_vence_en,
        "prueba_vencida": efectivo.prueba_vencida,
        "planes_elegibles": catalogo,
        "precios": condiciones["precios"],
        "enlace_agenda": condiciones["enlace_agenda"],
        "transferencia_pendiente": pendiente,
        "transferencia_datos": condiciones["transferencia_datos"] if pendiente else None,
        "transferencia_monto": monto_primer_pago(pendiente["condiciones"], pendiente["periodicidad"]) if pendiente else None,
        "transferencia_referencia": referencia_de(pendiente["id"]) if pendiente else None,
        "transferencia_comprobante": CORREO_COMPROBANTE if pendiente else None,
        # Cobro mensual (spec 2026-11-27-cobro): nulo con el cobro apagado y sin nada pendiente.
        "cobro_mensual": None
        if cobro_mensual is None
        else {
            **cobro_mensual,
            "transferencia_datos": condiciones["transferencia_datos"],
            "correo_comprobante": CORREO_COMPROBANTE,
        },
        # Cancelar (spec 2026-12-16): `puede_cancelar`, hasta qué día seguiría el plan y, si ya canceló, su último día.
        **cancelacion,
    }


@enrutador.get("/solicitudes_plan_pago", dependencies=dependencias_de_empresa(Accion.SOLICITUD_PLAN_GESTIONAR))
async def listar_solicitudes(solicitud: Request) -> list[dict[str, Any]]:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await de_la_empresa.mis_solicitudes(sesion)


@enrutador.post("/solicitudes_plan_pago", status_code=201, dependencies=_PEDIR_PLAN)
async def pedir_pago(
    solicitud: Request, cuerpo: NuevaSolicitud, _clave: Annotated[ClaveRegistrada, Depends(_idem)]
) -> dict[str, Any]:
    """01 RF-PLAT-070: "Quiero el plan Pago". `enlace_agenda` es `enlace_agenda_externa` de `configuracion_plataforma`."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        nueva = await de_la_empresa.crear_solicitud(
            sesion,
            contacto_nombre=cuerpo.contacto_nombre.strip(),
            contacto_correo=str(cuerpo.contacto_correo),
            contacto_telefono=cuerpo.contacto_telefono,
            sucursales_estimadas=cuerpo.sucursales_estimadas,
            notas_cliente=cuerpo.notas_cliente,
            plan_codigo=cuerpo.plan_codigo,
        )
        enlace = (await sesion.execute(text("SELECT app.configuracion_vigente('enlace_agenda_externa') #>> '{}'"))).scalar()
    return {"solicitud": {"id": nueva, "estado": "solicitada"}, "enlace_agenda": enlace}


@enrutador.post("/solicitudes_plan_pago/contratar", status_code=201, dependencies=_PEDIR_PLAN)
async def contratar(solicitud: Request, cuerpo: Contratar, _clave: Annotated[ClaveRegistrada, Depends(_idem)]) -> dict[str, Any]:
    """01 RF-PLAT-073.CA4. Responde con los datos de transferencia («1 sucursal») o el enlace de agenda («Multisucursal»)."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        hecha = await de_la_empresa.contratar(
            sesion,
            identidad.usuario_id,
            plan_codigo=cuerpo.plan_codigo,
            periodicidad=cuerpo.periodicidad,
            contacto_nombre=cuerpo.contacto_nombre.strip(),
            contacto_correo=str(cuerpo.contacto_correo),
            contacto_telefono=cuerpo.contacto_telefono,
            sucursales_estimadas=cuerpo.sucursales_estimadas,
            fecha_puesta_en_marcha=cuerpo.fecha_puesta_en_marcha,
            notas_cliente=cuerpo.notas_cliente,
        )
    resumen = texto_condiciones(cuerpo.plan_codigo, cuerpo.periodicidad, hecha["condiciones"])
    if hecha["estado"] == "activo":
        detalle = (
            f"{resumen}. El plan ya está activo; falta confirmar el pago por transferencia: los datos para transferir están en "
            "Plan y soporte."
        )
        titulos = ("Nueva contratación por confirmar", "Contrataste Abasto")
    else:
        if cuerpo.fecha_puesta_en_marcha:
            fecha = cuerpo.fecha_puesta_en_marcha.strftime("%d-%m-%Y")
            detalle = f"{resumen}. Puesta en marcha propuesta para el {fecha}: ahí integramos tu sistema de ventas y stock."
        else:
            detalle = (
                f"{resumen}. Elige en Abasto la hora de tu reunión de puesta en marcha (Plan y soporte): ahí integramos tu "
                "sistema de ventas y stock."
            )
        if cuerpo.plan_codigo == "corporativo":
            detalle += " La carga de pedidos en los portales B2B de tus proveedores se coordina en la puesta en marcha."
        detalle = detalle_de_solicitud(detalle)  # sin un pago pendiente
        nombre_plan = NOMBRE_PLAN[cuerpo.plan_codigo]
        titulos = (f"Nueva contratación {nombre_plan}", titulo_de_solicitud(nombre_plan))
    empresa_id = identidad.contexto.empresa_id
    if empresa_id is not None:
        if hecha["estado"] == "activo":
            await avisar_evento(
                getattr(solicitud.app.state, "cola", None),
                "contratacion_transferencia",
                empresa_id=empresa_id,
                referencia_id=hecha["id"],
                usuario_id=identidad.usuario_id,
            )
        await correos.avisar(
            solicitud,
            empresa_id,
            al_fundador=titulos[0],
            al_cliente=titulos[1],
            detalle=detalle,
            entidad_id=hecha["id"],
        )
    return hecha


@enrutador.post(
    "/solicitudes_plan_pago/{solicitud_id}/retirar",
    status_code=204,
    dependencies=dependencias_de_empresa(Accion.SOLICITUD_PLAN_GESTIONAR),
)
async def retirar(
    solicitud: Request,
    solicitud_id: UUID,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem)],
) -> None:
    await _revision(solicitud, "solicitud_plan_pago", solicitud_id, revision)
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        fila = await de_la_empresa.retirar_solicitud(sesion, solicitud_id, identidad.usuario_id)
    if identidad.contexto.empresa_id is not None:
        await correos.avisar(
            solicitud,
            identidad.contexto.empresa_id,
            al_fundador="El cliente retiró su solicitud",
            al_cliente="Retiraste tu solicitud de plan",
            detalle=f"Plan {NOMBRE_PLAN.get(str(fila['plan_codigo']), fila['plan_codigo'])}.",
            entidad_id=solicitud_id,
        )
    await correos_reunion.avisar(solicitud, fila["reunion_cancelada_id"], "cancelada")


@enrutador.get("/accesos_soporte", dependencies=dependencias_de_empresa(Accion.SOPORTE_AUTORIZAR))
async def listar_accesos(solicitud: Request) -> list[dict[str, Any]]:
    """Seguridad › Acceso de soporte: la historia, con cuántas lecturas hizo cada acceso (RF-PLAT-090.CA6)."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await de_la_empresa.mis_accesos(sesion)


@enrutador.post(
    "/accesos_soporte", status_code=201, dependencies=dependencias_de_empresa(Accion.SOPORTE_AUTORIZAR, reautenticar=True)
)
async def dar_acceso(
    solicitud: Request, cuerpo: AccesoDirecto, _clave: Annotated[ClaveRegistrada, Depends(_idem)]
) -> dict[str, UUID]:
    identidad = _identidad(solicitud)
    if identidad.contexto.empresa_id is not None:
        # Cuarta vuelta (T47): el vencimiento por plazo queda a nombre del sistema, no del Administrador que da el acceso.
        await panel.vencer_accesos_como_sistema(
            solicitud.app.state.motores.api, identidad.contexto.empresa_id, identidad.contexto.solicitud_id
        )
    async with abrir_transaccion(solicitud, identidad) as sesion:
        nuevo = await de_la_empresa.dar_acceso_directo(
            sesion, identidad.usuario_id, cuerpo.alcance, cuerpo.duracion_horas, cuerpo.motivo.strip()
        )
    return {"id": nuevo}


@enrutador.post(
    "/accesos_soporte/{acceso_id}/autorizar",
    status_code=204,
    dependencies=dependencias_de_empresa(Accion.SOPORTE_AUTORIZAR, reautenticar=True),
)
async def autorizar(
    solicitud: Request,
    acceso_id: UUID,
    cuerpo: Autorizar,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem)],
) -> None:
    await _revision(solicitud, "acceso_soporte", acceso_id, revision)
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await de_la_empresa.autorizar(sesion, acceso_id, identidad.usuario_id, cuerpo.alcance, cuerpo.duracion_horas)


@enrutador.post(
    "/accesos_soporte/{acceso_id}/rechazar", status_code=204, dependencies=dependencias_de_empresa(Accion.SOPORTE_AUTORIZAR)
)
async def rechazar(
    solicitud: Request,
    acceso_id: UUID,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem)],
) -> None:
    await _revision(solicitud, "acceso_soporte", acceso_id, revision)
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await de_la_empresa.rechazar(sesion, acceso_id, identidad.usuario_id)


@enrutador.post(
    "/accesos_soporte/{acceso_id}/revocar", status_code=204, dependencies=dependencias_de_empresa(Accion.SOPORTE_AUTORIZAR)
)
async def revocar(
    solicitud: Request,
    acceso_id: UUID,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem)],
) -> None:
    await _revision(solicitud, "acceso_soporte", acceso_id, revision)
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await de_la_empresa.revocar(sesion, acceso_id, identidad.usuario_id)


# --- modo soporte (01 RF-ADM-041)


def _exigir_soporte(identidad: ContextoSolicitud) -> UUID:
    if identidad.contexto.acceso_soporte_id is None:
        raise ErrorAbasto(CodigoError.SIN_PERMISO, mensaje="Esta ruta es del modo soporte.")
    return identidad.contexto.acceso_soporte_id


@enrutador.get("/soporte/sesion", dependencies=dependencias_de_empresa(Accion.EMPRESA_VER))
async def sesion_de_soporte(solicitud: Request) -> dict[str, Any]:
    """La franja del modo soporte: empresa, alcance y vencimiento (RF-ADM-041.CA2)."""
    identidad = _identidad(solicitud)
    acceso_id = _exigir_soporte(identidad)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        fila = (
            (
                await sesion.execute(
                    text(
                        "SELECT e.id AS empresa_id, e.nombre_fantasia, a.alcance, a.vence_en FROM abasto.acceso_soporte a "
                        "JOIN abasto.empresa e ON e.id = a.empresa_id WHERE a.id = :a"
                    ),
                    {"a": acceso_id},
                )
            )
            .mappings()
            .one()
        )
        efectivo = await plan_efectivo(sesion)
    vence: datetime = fila["vence_en"]
    return {**dict(fila), "vence_en": vence, "acceso_soporte_id": acceso_id, "plan_codigo": efectivo.codigo}


async def _marcar(solicitud: Request, accion: AccionAuditoria) -> None:
    identidad = _identidad(solicitud)
    acceso_id = _exigir_soporte(identidad)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await registrar_auditoria(sesion, accion, "acceso_soporte", acceso_id)


@enrutador.post("/soporte/entrar", status_code=204, dependencies=dependencias_de_empresa(Accion.EMPRESA_VER))
async def entrar(solicitud: Request) -> None:
    """RF-ADM-041.CA1: registra `soporte.sesion_iniciada`."""
    await _marcar(solicitud, AccionAuditoria.SOPORTE_SESION_INICIADA)


@enrutador.post("/soporte/salir", status_code=204, dependencies=dependencias_de_empresa(Accion.EMPRESA_VER))
async def salir(solicitud: Request) -> None:
    """RF-ADM-041.CA7: registra `soporte.sesion_terminada`."""
    await _marcar(solicitud, AccionAuditoria.SOPORTE_SESION_TERMINADA)
