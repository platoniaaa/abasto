"""Rutas del panel del fundador bajo `/api/v1/plataforma/` (07 §3.12, filas P; 01 §3.8, §3.10 y §3.12).

Todas exigen el contexto de plataforma (super-admin) y su acción de la matriz. Las que 07 marca "Idem" llevan la clave de
idempotencia y las "Rev", `If-Match` con la revisión de la fila. La lista refresca antes `resumen_empresa` (TODO(definitiva):
lo hace el trabajador).
"""

from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion, contexto_de_plataforma
from abasto_api.controles import dependencias_de_plataforma
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.esquemas.equipo import CorreoInvitado
from abasto_api.idempotencia import ClaveRegistrada, con_idempotencia
from abasto_api.permisos import Accion
from abasto_api.plataforma import panel, precios, resumen
from abasto_api.revision_fila import comprobar_revision, exigir_if_match

enrutador = APIRouter(prefix="/plataforma", tags=["plataforma"])

_idem = con_idempotencia(contexto_de_plataforma)


class EntradaPlataforma(BaseModel):
    """Cuerpo del panel: `empresa_id` es la empresa de la que se habla, no el contexto (que es de plataforma, sin empresa)."""

    model_config = ConfigDict(extra="forbid")


Texto = Annotated[str, Field(min_length=1, max_length=1000)]


class ContactoDirecto(EntradaPlataforma):
    empresa_id: UUID
    contacto_nombre: Annotated[str, Field(min_length=2, max_length=80)]
    contacto_correo: CorreoInvitado
    contacto_telefono: Annotated[str, Field(max_length=30)] | None = None
    sucursales_estimadas: Annotated[int, Field(ge=1)] | None = None
    fecha_llamada: date
    notas: Texto | None = None


class Agendar(ModeloEntrada):
    fecha_llamada: date


class Notas(ModeloEntrada):
    notas: Texto | None = None


class Activar(ModeloEntrada):
    precio_acordado_clp: Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=0)]
    forma_cobro: Literal["transferencia", "factura"]
    limite_sucursales: Annotated[int, Field(ge=1)] | None = None
    limite_usuarios: Annotated[int, Field(ge=1)] | None = None
    limite_productos: Annotated[int, Field(ge=1)] | None = None
    motivo: Annotated[str, Field(max_length=300)] | None = None


class ExtenderPrueba(ModeloEntrada):
    # El máximo es `prueba_extension_max_dias` de `configuracion_plataforma`: lo comprueba `planes.extender_prueba`.
    dias: Annotated[int, Field(ge=1)]
    motivo: Annotated[str, Field(min_length=3, max_length=300)]


class Descartar(ModeloEntrada):
    motivo_descarte: Literal["no_responde", "no_califica", "precio", "prefiere_gratis", "otro"]
    motivo_descarte_texto: Annotated[str, Field(max_length=300)] | None = None


class PedirAcceso(EntradaPlataforma):
    empresa_id: UUID
    alcance: Literal["lectura", "lectura_escritura"] = "lectura"
    duracion_horas: int = panel.SOPORTE_DURACION_DEFECTO_HORAS
    motivo: Annotated[str, Field(min_length=10, max_length=500)]


class Integracion(ModeloEntrada):
    estado: Literal["pendiente", "en_curso", "lista"]
    notas: Annotated[str, Field(max_length=2000)] | None = None


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


async def _revision(
    sesion: AsyncSession, tabla: Literal["solicitud_plan_pago", "acceso_soporte"], fila_id: UUID, pedida: int
) -> None:
    actual = (await sesion.execute(text(f"SELECT revision FROM abasto.{tabla} WHERE id = :id"), {"id": fila_id})).scalar()
    if actual is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    comprobar_revision(int(actual), pedida)


@enrutador.get("/empresas", dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_EMPRESAS_VER))
async def listar_empresas(
    solicitud: Request,
    q: str | None = None,
    plan_codigo: str | None = None,
    estado: str | None = None,
    con_solicitud_abierta: bool = False,
    sobre_limite: bool = False,
) -> dict[str, Any]:
    """01 RF-ADM-002: empresas con plan, estado, uso frente a límite, solicitud, alertas y soporte vigente."""
    await resumen.refrescar_todos(solicitud.app.state.motores.api, _identidad(solicitud).contexto.solicitud_id)
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        datos = await panel.listar_empresas(
            sesion,
            q=q,
            plan_codigo=plan_codigo,
            estado=estado,
            con_solicitud_abierta=con_solicitud_abierta,
            sobre_limite=sobre_limite,
        )
        abiertas = sum(1 for s in await panel.listar_solicitudes(sesion) if s["estado"] in panel.ABIERTAS)
    return {"datos": datos, "solicitudes_abiertas": abiertas}


@enrutador.get("/empresas/{empresa_id}", dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_EMPRESAS_VER))
async def ver_empresa(solicitud: Request, empresa_id: UUID) -> dict[str, Any]:
    """01 RF-ADM-003: la ficha, sin datos comerciales."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        existe = (await sesion.execute(text("SELECT 1 FROM abasto.empresa WHERE id = :e"), {"e": empresa_id})).first()
    if existe is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    await resumen.refrescar_una(solicitud.app.state.motores.api, empresa_id, _identidad(solicitud).contexto.solicitud_id)
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await panel.ficha(sesion, empresa_id)


@enrutador.put("/empresas/{empresa_id}/integracion", dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_PLANES_GESTIONAR))
async def guardar_integracion(
    solicitud: Request, empresa_id: UUID, cuerpo: Integracion, revision: Annotated[int, Depends(exigir_if_match)]
) -> dict[str, Any]:
    """La integración a mano del sistema de ventas (estado y notas). `If-Match: 0` la crea."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        actual = (
            await sesion.execute(
                text("SELECT revision FROM abasto.integracion_plan_pago WHERE empresa_id = :e"), {"e": empresa_id}
            )
        ).scalar()
        comprobar_revision(int(actual or 0), revision)
        await panel.guardar_integracion(sesion, empresa_id, cuerpo.estado, (cuerpo.notas or "").strip() or None)
        return (await panel.ficha(sesion, empresa_id))["integracion"] or {}


@enrutador.post(
    "/empresas/{empresa_id}/prueba/extender", dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_PLANES_GESTIONAR)
)
async def extender_prueba(
    solicitud: Request, empresa_id: UUID, cuerpo: ExtenderPrueba, _clave: Annotated[ClaveRegistrada, Depends(_idem)]
) -> dict[str, Any]:
    """Decisión del fundador del 17-11-2026: alarga la prueba de una empresa (desde su término, o desde hoy si ya venció)."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        vence_en = await panel.extender_prueba_de(sesion, empresa_id, cuerpo.dias, identidad.usuario_id, cuerpo.motivo.strip())
    await resumen.refrescar_una(solicitud.app.state.motores.api, empresa_id, identidad.contexto.solicitud_id)
    return {"prueba_vence_en": vence_en}


@enrutador.get("/solicitudes_plan_pago", dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_SOLICITUDES_GESTIONAR))
async def listar_solicitudes(solicitud: Request, estado: str | None = None) -> list[dict[str, Any]]:
    """01 RF-ADM-010: la bandeja, con días en el estado actual."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await panel.listar_solicitudes(sesion, estado=estado)


@enrutador.post(
    "/solicitudes_plan_pago", status_code=201, dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_SOLICITUDES_GESTIONAR)
)
async def contacto_directo(
    solicitud: Request, cuerpo: ContactoDirecto, _clave: Annotated[ClaveRegistrada, Depends(_idem)]
) -> dict[str, UUID]:
    """01 RF-ADM-011.CA1: contacto directo de una empresa en Gratis; nace en `llamada_agendada`."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        nueva = await panel.registrar_contacto_directo(
            sesion,
            cuerpo.empresa_id,
            contacto_nombre=cuerpo.contacto_nombre.strip(),
            contacto_correo=str(cuerpo.contacto_correo),
            contacto_telefono=cuerpo.contacto_telefono,
            sucursales_estimadas=cuerpo.sucursales_estimadas,
            fecha_llamada=cuerpo.fecha_llamada,
            notas=cuerpo.notas,
        )
    return {"id": nueva}


@enrutador.patch(
    "/solicitudes_plan_pago/{solicitud_id}", dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_SOLICITUDES_GESTIONAR)
)
async def anotar(
    solicitud: Request, solicitud_id: UUID, cuerpo: Notas, revision: Annotated[int, Depends(exigir_if_match)]
) -> None:
    """Las notas del fundador sobre la solicitud."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await _revision(sesion, "solicitud_plan_pago", solicitud_id, revision)
        await panel.anotar(sesion, solicitud_id, cuerpo.notas)


@enrutador.post(
    "/solicitudes_plan_pago/{solicitud_id}/agendar",
    status_code=204,
    dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_SOLICITUDES_GESTIONAR),
)
async def agendar(
    solicitud: Request,
    solicitud_id: UUID,
    cuerpo: Agendar,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem)],
) -> None:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await _revision(sesion, "solicitud_plan_pago", solicitud_id, revision)
        await panel.agendar(sesion, solicitud_id, cuerpo.fecha_llamada)


@enrutador.post(
    "/solicitudes_plan_pago/{solicitud_id}/integrar",
    status_code=204,
    dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_SOLICITUDES_GESTIONAR),
)
async def integrar(
    solicitud: Request,
    solicitud_id: UUID,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem)],
) -> None:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await _revision(sesion, "solicitud_plan_pago", solicitud_id, revision)
        await panel.integrar(sesion, solicitud_id)


@enrutador.post(
    "/solicitudes_plan_pago/{solicitud_id}/activar",
    dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_PLANES_GESTIONAR),
)
async def activar(
    solicitud: Request,
    solicitud_id: UUID,
    cuerpo: Activar,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem)],
) -> dict[str, UUID]:
    """01 RF-ADM-012: activa Pago a mano con precio, forma de cobro y límites propios opcionales."""
    identidad = _identidad(solicitud)
    limites = {
        clave: valor
        for clave, valor in (
            ("limite_sucursales", cuerpo.limite_sucursales),
            ("limite_usuarios", cuerpo.limite_usuarios),
            ("limite_productos", cuerpo.limite_productos),
        )
        if valor is not None
    }
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await _revision(sesion, "solicitud_plan_pago", solicitud_id, revision)
        plan_id = await panel.activar(
            sesion,
            solicitud_id,
            identidad.usuario_id,
            precio_acordado_clp=cuerpo.precio_acordado_clp,
            forma_cobro=cuerpo.forma_cobro,
            limites_propios=limites or None,
            motivo=(cuerpo.motivo or "").strip() or None,
        )
    return {"plan_asignado_id": plan_id}


@enrutador.post(
    "/solicitudes_plan_pago/{solicitud_id}/descartar",
    status_code=204,
    dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_SOLICITUDES_GESTIONAR),
)
async def descartar(
    solicitud: Request,
    solicitud_id: UUID,
    cuerpo: Descartar,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem)],
) -> None:
    if cuerpo.motivo_descarte == "otro" and not (cuerpo.motivo_descarte_texto or "").strip():
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Con «otro», escribe el motivo.")
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await _revision(sesion, "solicitud_plan_pago", solicitud_id, revision)
        await panel.descartar(sesion, solicitud_id, identidad.usuario_id, cuerpo.motivo_descarte, cuerpo.motivo_descarte_texto)


@enrutador.get("/accesos_soporte", dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_SOPORTE_PEDIR))
async def listar_accesos(solicitud: Request, empresa_id: UUID | None = None) -> list[dict[str, Any]]:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await panel.listar_accesos(sesion, empresa_id=empresa_id)


@enrutador.post("/accesos_soporte", status_code=201, dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_SOPORTE_PEDIR))
async def pedir_acceso(
    solicitud: Request, cuerpo: PedirAcceso, _clave: Annotated[ClaveRegistrada, Depends(_idem)]
) -> dict[str, UUID]:
    """01 RF-ADM-040: pide el acceso; lo autoriza un Administrador de la empresa."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        nuevo = await panel.pedir_acceso(
            sesion,
            cuerpo.empresa_id,
            identidad.usuario_id,
            alcance=cuerpo.alcance,
            duracion_horas=cuerpo.duracion_horas,
            motivo=cuerpo.motivo.strip(),
        )
    return {"id": nuevo}


@enrutador.post(
    "/accesos_soporte/{acceso_id}/terminar",
    status_code=204,
    dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_SOPORTE_PEDIR),
)
async def terminar_acceso(
    solicitud: Request,
    acceso_id: UUID,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem)],
) -> None:
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await _revision(sesion, "acceso_soporte", acceso_id, revision)
        await panel.terminar_acceso(sesion, acceso_id, identidad.usuario_id)


class PreciosPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mensual_uf: Annotated[Decimal, Field(ge=0, le=1000)]
    sucursal_adicional_uf: Annotated[Decimal | None, Field(ge=0, le=1000)] = None
    puesta_en_marcha_uf: Annotated[Decimal, Field(ge=0, le=1000)]
    puesta_en_marcha_gratis_anual: bool = False


class PreciosEntrada(ModeloEntrada):
    una_sucursal: PreciosPlan
    pago: PreciosPlan
    transferencia_datos: Annotated[str | None, Field(max_length=500)] = None
    transferencia_plazo_confirmacion_dias: Annotated[int, Field(ge=1, le=60)]
    enlace_agenda: Annotated[str | None, Field(max_length=300)] = None
    motivo: Annotated[str, Field(min_length=3, max_length=300)]


@enrutador.get("/precios", dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_PLANES_GESTIONAR))
async def ver_precios(solicitud: Request) -> dict[str, Any]:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await precios.vigentes(sesion)


@enrutador.put("/precios", dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_PLANES_GESTIONAR))
async def guardar_precios(
    solicitud: Request, cuerpo: PreciosEntrada, revision: Annotated[int, Depends(exigir_if_match)]
) -> dict[str, Any]:
    """Precios en UF + IVA y condiciones de contratación: filas nuevas de `configuracion_plataforma`, auditadas."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await precios.guardar(
            sesion,
            planes={"una_sucursal": cuerpo.una_sucursal.model_dump(), "pago": cuerpo.pago.model_dump()},
            transferencia_datos=cuerpo.transferencia_datos,
            plazo_dias=cuerpo.transferencia_plazo_confirmacion_dias,
            enlace_agenda=cuerpo.enlace_agenda,
            motivo=cuerpo.motivo.strip(),
            revision_vista=revision,
        )
