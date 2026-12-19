"""Rutas del panel del fundador bajo `/api/v1/plataforma/` (07 §3.12, filas P; 01 §3.8, §3.10 y §3.12).

Todas exigen el contexto de plataforma (super-admin) y su acción de la matriz. Las que 07 marca "Idem" llevan la clave de
idempotencia y las "Rev", `If-Match` con la revisión de la fila. La lista refresca antes `resumen_empresa` (TODO(definitiva):
lo hace el trabajador).
"""

import os
import re
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api import planes
from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion, contexto_de_plataforma
from abasto_api.autenticacion.reautenticacion import detalle_reautenticacion, exigir_reautenticacion_con_codigo
from abasto_api.canales import plantillas
from abasto_api.canales.estado import ESTADO
from abasto_api.canales.mensajeria import AMBIENTES_SIMULADOS
from abasto_api.compras import rebotes_oc
from abasto_api.controles import dependencias_de_plataforma
from abasto_api.correo.plantillas import ZONA_SANTIAGO, limpiar_linea
from abasto_api.empresas import eliminacion
from abasto_api.empresas.datos import rut_o_error
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.esquemas.equipo import CorreoInvitado
from abasto_api.idempotencia import ClaveRegistrada, con_idempotencia
from abasto_api.permisos import Accion
from abasto_api.planes import FILA_PLAN_ASIGNADO
from abasto_api.plataforma import cobro, correos, correos_reunion, panel, precios, resumen, tareas
from abasto_api.revision_fila import comprobar_revision, exigir_if_match
from abasto_api.rutas.canales_webhook import RUTA_WHATSAPP
from abasto_api.trabajos.correos_ciclo import avisar_evento, descuento_por_dias, referencia_de

enrutador = APIRouter(prefix="/plataforma", tags=["plataforma"])

_idem = con_idempotencia(contexto_de_plataforma)
TEXTO_PRUEBA_RETIRADA = "La prueba de 30 días ya no existe."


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
    descuento_dias_clp: Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=0)] | None = None
    """Por los días sin usar del plan que canceló; obligatorio (puede ser 0) si todavía corre (spec 2026-12-16)."""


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
    await eliminacion.alertar_atrasados_sin_fallar(solicitud.app.state.motores.api, _identidad(solicitud).contexto.solicitud_id)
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
    solicitud: Request,
    empresa_id: UUID,
    cuerpo: Integracion,
    revision: Annotated[int, Depends(exigir_if_match)],
    _reautenticado: Annotated[datetime, Depends(exigir_reautenticacion_con_codigo())],
) -> dict[str, Any]:
    """La integración a mano del sistema de ventas (estado y notas). `If-Match: 0` la crea. Pide el código (B10)."""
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
    """Retirada el 25-11-2026 (Gratis para siempre): la prueba de 30 días ya no existe. Responde 410 y no cambia nada; la ruta
    queda una versión para que la web vieja reciba un mensaje claro."""
    del solicitud, empresa_id, cuerpo, _clave
    raise ErrorAbasto(CodigoError.FUNCION_RETIRADA, mensaje=TEXTO_PRUEBA_RETIRADA)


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
    fecha = cuerpo.fecha_llamada.strftime("%d-%m-%Y")
    await correos.avisar_solicitud(
        solicitud,
        solicitud_id,
        al_fundador="Agendaste la puesta en marcha",
        al_cliente="Agendamos tu puesta en marcha",
        detalle=f"La puesta en marcha queda para el {fecha}.",
    )


@enrutador.post(
    "/solicitudes_plan_pago/{solicitud_id}/integrar",
    status_code=204,
    dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_SOLICITUDES_GESTIONAR, reautenticar=True),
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
    await correos.avisar_solicitud(
        solicitud,
        solicitud_id,
        al_fundador="Empezó la integración",
        al_cliente="Estamos configurando tu cuenta",
        detalle="Ya tienes las funciones del plan mientras terminamos la puesta en marcha.",
    )


@enrutador.post(
    "/solicitudes_plan_pago/{solicitud_id}/activar",
    dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_PLANES_GESTIONAR, reautenticar=True),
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
            descuento_dias_clp=cuerpo.descuento_dias_clp,
        )
        activada = (
            await sesion.execute(
                text(
                    "SELECT empresa_id, plan_codigo, condiciones, transferencia_confirmar_antes_de IS NOT NULL "
                    "AND transferencia_confirmada_en IS NULL AS por_cobrar "
                    "FROM abasto.solicitud_plan_pago WHERE id = :id"
                ),
                {"id": solicitud_id},
            )
        ).one()
        debe = bool(
            (
                await sesion.execute(
                    text("SELECT EXISTS (SELECT 1 FROM abasto.cobro WHERE empresa_id = :e AND estado = 'pendiente')"),
                    {"e": activada.empresa_id},
                )
            ).scalar_one()
        )
    avisados: bool | None = None  # sin transferencia por confirmar no hay un correo del ciclo
    if activada.por_cobrar:
        avisados = await avisar_evento(
            getattr(solicitud.app.state, "cola", None),
            "contratacion_transferencia",
            empresa_id=UUID(str(activada.empresa_id)),
            referencia_id=solicitud_id,
        )
    detalle = f"Terminamos la puesta en marcha: tu plan {_NOMBRE_PLAN[activada.plan_codigo]} quedó activo."
    descuento = descuento_por_dias(activada.condiciones)
    if descuento:
        detalle += f" Descontamos {cobro.pesos(descuento)} + IVA del primer pago por los días que te quedaban del plan anterior."
    saldo = int(((activada.condiciones or {}).get("cambio_de_plan") or {}).get("saldo_a_favor_clp") or 0)
    if saldo:
        detalle += f" Quedan {cobro.pesos(saldo)} + IVA a tu favor: te escribiremos para acordar cómo usarlos."
    if cuerpo.forma_cobro == "transferencia" and not activada.por_cobrar:
        detalle += (
            " No tienes que pagar nada por el plan nuevo. Sigue pendiente el cobro mensual que ves en Plan y soporte."
            if debe
            else " No tienes ningún pago pendiente."
        )  # con factura, lo que se cobra va fuera de Abasto
    await correos.avisar_solicitud(
        solicitud,
        solicitud_id,
        al_fundador="Activaste el plan",
        al_cliente="Tu plan de Abasto está activo",
        detalle=detalle,
        administradores_avisados=avisados,
        falta_pago=activada.por_cobrar,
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
        cancelada = await panel.descartar(
            sesion, solicitud_id, identidad.usuario_id, cuerpo.motivo_descarte, cuerpo.motivo_descarte_texto
        )
    await correos.avisar_solicitud(
        solicitud,
        solicitud_id,
        al_fundador="Descartaste una solicitud",
        al_cliente="Cerramos tu solicitud de plan",
        detalle="Si quieres retomarla, contrata de nuevo desde Plan y soporte.",
    )
    await correos_reunion.avisar(solicitud, cancelada, "cancelada")


@enrutador.get("/accesos_soporte", dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_SOPORTE_PEDIR))
async def listar_accesos(solicitud: Request, empresa_id: UUID | None = None) -> list[dict[str, Any]]:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await panel.listar_accesos(sesion, empresa_id=empresa_id)


@enrutador.post(
    "/accesos_soporte",
    status_code=201,
    dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_SOPORTE_PEDIR, reautenticar=True),
)
async def pedir_acceso(
    solicitud: Request, cuerpo: PedirAcceso, _clave: Annotated[ClaveRegistrada, Depends(_idem)]
) -> dict[str, UUID]:
    """01 RF-ADM-040: pide el acceso; lo autoriza un Administrador de la empresa."""
    identidad = _identidad(solicitud)
    await panel.vencer_accesos_como_sistema(solicitud.app.state.motores.api, cuerpo.empresa_id, identidad.contexto.solicitud_id)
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


class PreciosCorporativo(PreciosPlan):
    mensual_uf: Annotated[Decimal | None, Field(ge=0, le=1000)] = None  # type: ignore[assignment]
    """Nulo: «a conversar»."""


TextoDeCuenta = Annotated[str, BeforeValidator(lambda v: limpiar_linea(v) if isinstance(v, str) else v)]


class CuentaTransferencia(ModeloEntrada):
    """La cuenta del fundador donde transfieren los clientes: banco y número bastan; lo demás, si viene, se revisa."""

    banco: Annotated[TextoDeCuenta, Field(min_length=2, max_length=80)]
    tipo_cuenta: Annotated[TextoDeCuenta, Field(max_length=40)] | None = None
    numero: Annotated[TextoDeCuenta, Field(max_length=30, pattern=r"^[0-9][0-9 .-]{2,}$")]
    titular: Annotated[TextoDeCuenta, Field(max_length=120)] | None = None
    rut: Annotated[TextoDeCuenta, Field(max_length=12)] | None = None
    correo: CorreoInvitado | None = None
    otros: Annotated[str, Field(max_length=500)] | None = None
    """Lo demás que ve el cliente, en sus líneas."""

    def datos(self) -> dict[str, str]:
        campos = self.model_dump(exclude_none=True)
        if self.rut:
            campos["rut"] = rut_o_error(self.rut)
        if self.otros:
            campos["otros"] = "\n".join(filter(None, (limpiar_linea(linea) for linea in self.otros.splitlines())))
        return {campo: str(valor) for campo, valor in campos.items() if valor}


class PreciosEntrada(ModeloEntrada):
    pago: PreciosPlan
    corporativo: PreciosCorporativo
    una_sucursal: PreciosPlan | None = None
    """No se ofrece (cambio del fundador del 18-11-2026); si no viene, sigue el vigente."""
    transferencia_cuenta: CuentaTransferencia | None = None
    transferencia_datos: Annotated[str | None, Field(max_length=500)] = None
    """El texto libre de antes; los datos por campo van en `transferencia_cuenta`. Sin ninguno de los dos, se borran."""
    transferencia_plazo_confirmacion_dias: Annotated[int, Field(ge=1, le=60)]
    enlace_agenda: Annotated[str | None, Field(max_length=300)] = None
    motivo: Annotated[str, Field(min_length=3, max_length=300)]


@enrutador.get("/precios", dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_PLANES_GESTIONAR))
async def ver_precios(solicitud: Request) -> dict[str, Any]:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await precios.vigentes(sesion)


@enrutador.put("/precios", dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_PLANES_GESTIONAR))
async def guardar_precios(
    solicitud: Request,
    cuerpo: PreciosEntrada,
    revision: Annotated[int, Depends(exigir_if_match)],
    _reautenticado: Annotated[datetime, Depends(exigir_reautenticacion_con_codigo())],
) -> dict[str, Any]:
    """Precios en UF + IVA y condiciones de contratación: filas nuevas de `configuracion_plataforma`, auditadas. Pide el código
    de la segunda clave del fundador (B10)."""
    texto_libre = (cuerpo.transferencia_datos or "").strip() or None
    if cuerpo.transferencia_cuenta is not None and texto_libre is not None:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Los datos de transferencia van por campo o como texto, no los dos.")
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await precios.guardar(
            sesion,
            planes={
                "pago": cuerpo.pago.model_dump(),
                "corporativo": cuerpo.corporativo.model_dump(),
                **({"una_sucursal": cuerpo.una_sucursal.model_dump()} if cuerpo.una_sucursal else {}),
            },
            transferencia=cuerpo.transferencia_cuenta.datos() if cuerpo.transferencia_cuenta else texto_libre,
            plazo_dias=cuerpo.transferencia_plazo_confirmacion_dias,
            enlace_agenda=cuerpo.enlace_agenda,
            motivo=cuerpo.motivo.strip(),
            revision_vista=revision,
        )


# --- tope mensual de gasto de IA por plan (decisión del fundador del 18-11-2026)


class TopeIaEntrada(ModeloEntrada):
    codigo: Literal["prueba", "gratis", "una_sucursal", "pago", "corporativo"]
    ia_tope_mensual_usd: Annotated[Decimal, Field(ge=0, le=10000, decimal_places=2)]
    motivo: Annotated[str, Field(min_length=3, max_length=300)]


@enrutador.get("/topes_ia", dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_PLANES_GESTIONAR))
async def ver_topes_ia(solicitud: Request) -> list[dict[str, Any]]:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await planes.topes_ia(sesion)


@enrutador.put("/topes_ia", dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_PLANES_GESTIONAR, reautenticar=True))
async def guardar_tope_ia(
    solicitud: Request, cuerpo: TopeIaEntrada, revision: Annotated[int, Depends(exigir_if_match)]
) -> list[dict[str, Any]]:
    """Una versión nueva del plan con el tope cambiado; rige desde la consulta siguiente de cada empresa, auditada.

    `If-Match` con la `revision` del plan que vio el fundador (412 si otro lo cambió antes)."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await planes.cambiar_tope_ia(
            sesion, cuerpo.codigo, cuerpo.ia_tope_mensual_usd, cuerpo.motivo.strip(), revision_vista=revision
        )


# --- contratación directa y condiciones (01 RF-PLAT-073.CA4; decisión del fundador del 18-11-2026)


@enrutador.post(
    "/solicitudes_plan_pago/{solicitud_id}/confirmar_transferencia",
    status_code=204,
    dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_PLANES_GESTIONAR),
)
async def confirmar_transferencia(
    solicitud: Request,
    solicitud_id: UUID,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem)],
) -> None:
    """El fundador confirma que llegó la transferencia de una contratación directa."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await _revision(sesion, "solicitud_plan_pago", solicitud_id, revision)
        fila = await panel.confirmar_transferencia(sesion, solicitud_id, identidad.usuario_id)
    avisados = await avisar_evento(
        getattr(solicitud.app.state, "cola", None),
        "pago_recibido",
        empresa_id=UUID(str(fila["empresa_id"])),
        referencia_id=solicitud_id,
    )
    await correos.avisar_solicitud(
        solicitud,
        solicitud_id,
        al_fundador="Confirmaste la transferencia",
        al_cliente="Recibimos tu pago",
        detalle="Confirmamos tu transferencia. ¡Gracias!",
        administradores_avisados=avisados,
    )


class AnularTransferencia(ModeloEntrada):
    motivo: Annotated[str, Field(min_length=3, max_length=300)]


@enrutador.post(
    "/solicitudes_plan_pago/{solicitud_id}/anular_transferencia",
    status_code=204,
    dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_PLANES_GESTIONAR),
)
async def anular_transferencia(
    solicitud: Request,
    solicitud_id: UUID,
    cuerpo: AnularTransferencia,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem)],
) -> None:
    """El cliente canceló sin pagar la primera transferencia: el fundador la anula (spec 2026-11-27-cobro, §3). Auditado; no
    se le avisa al cliente ni se borra nada."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await _revision(sesion, "solicitud_plan_pago", solicitud_id, revision)
        await panel.anular_transferencia(sesion, solicitud_id, cuerpo.motivo.strip())


class CorregirTransferencia(ModeloEntrada):
    precio_acordado_clp: Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=0)]
    puesta_en_marcha_uf: Annotated[Decimal, Field(ge=0, le=1000, decimal_places=4)] | None = None
    """Si no viene, queda la que se acordó al contratar."""
    motivo: Annotated[str, Field(min_length=3, max_length=300)]
    descuento_dias_clp: Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=0)] | None = None
    """El descuento por los días del plan anterior; sin él se conserva el que había (al reabrir, 0)."""


@enrutador.post(
    "/solicitudes_plan_pago/{solicitud_id}/corregir_transferencia",
    dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_PLANES_GESTIONAR, reautenticar=True),
)
async def corregir_transferencia(
    solicitud: Request,
    solicitud_id: UUID,
    cuerpo: CorregirTransferencia,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem)],
) -> dict[str, str | bool]:
    """01 RF-ADM-012.CA10: corrige el monto de una transferencia sin confirmar, o la reabre si la empresa volvió de factura a
    transferencia. Auditado; avisa el monto a los Administradores."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await _revision(sesion, "solicitud_plan_pago", solicitud_id, revision)
        hecha = await panel.corregir_transferencia(
            sesion,
            solicitud_id,
            precio_acordado_clp=cuerpo.precio_acordado_clp,
            puesta_en_marcha_uf=cuerpo.puesta_en_marcha_uf,
            motivo=cuerpo.motivo.strip(),
            usuario_id=_identidad(solicitud).usuario_id,
            descuento_dias_clp=cuerpo.descuento_dias_clp,
        )
    if hecha["cubierta"]:
        await correos.avisar_solicitud(
            solicitud,
            solicitud_id,
            al_fundador="Corregiste el monto y el descuento cubre el primer pago",
            al_cliente="El primer pago de tu plan está cubierto",
            detalle=f"Plan {_NOMBRE_PLAN[hecha['plan_codigo']]}. Los días que te quedaban del plan anterior cubren el primer "
            "pago: no tienes que transferir nada por él.",
        )
        return {"transferencia_monto": hecha["monto"], "aviso_en_cola": True}
    en_cola = await avisar_evento(
        getattr(solicitud.app.state, "cola", None),
        "transferencia_corregida",
        empresa_id=UUID(str(hecha["empresa_id"])),
        referencia_id=solicitud_id,
    )
    await correos.avisar_solicitud(
        solicitud,
        solicitud_id,
        al_fundador="Reabriste una transferencia" if hecha["reabierta"] else "Corregiste el monto de una transferencia",
        al_cliente="El monto por transferir de tu plan",
        detalle=f"Plan {_NOMBRE_PLAN[hecha['plan_codigo']]}. El monto por transferir es {hecha['monto']}, con referencia "
        f"{referencia_de(solicitud_id)}, antes del {hecha['vence'].astimezone(ZONA_SANTIAGO):%d-%m-%Y}. Los datos para "
        "transferir están en Plan y soporte.",
        administradores_avisados=en_cola,
        al_contacto=False,
    )
    return {"transferencia_monto": hecha["monto"], "aviso_en_cola": en_cola}


class Suspender(ModeloEntrada):
    motivo_suspension: Literal["falta_de_pago", "pedido_del_cliente", "uso_indebido", "otro"]
    motivo_suspension_texto: Annotated[str, Field(max_length=300)] | None = None


class CambiarPlan(ModeloEntrada):
    """Bajar de plan o cambiar las condiciones. Lo que no viene queda como está."""

    plan_codigo: Literal["una_sucursal", "pago", "corporativo"] | None = None
    precio_acordado_clp: Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=0)] | None = None
    forma_cobro: Literal["transferencia", "factura"] | None = None
    limite_sucursales: Annotated[int, Field(ge=1)] | None = None
    limite_usuarios: Annotated[int, Field(ge=1)] | None = None
    limite_productos: Annotated[int, Field(ge=1)] | None = None
    motivo: Annotated[str, Field(min_length=3, max_length=300)]


_NOMBRE_PLAN = {"una_sucursal": "1 sucursal", "pago": "Premium", "corporativo": "Corporativo"}


@enrutador.post(
    "/empresas/{empresa_id}/suspender",
    status_code=204,
    dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_EMPRESAS_SUSPENDER, reautenticar=True),
)
async def suspender(
    solicitud: Request,
    empresa_id: UUID,
    cuerpo: Suspender,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem)],
) -> None:
    if cuerpo.motivo_suspension == "otro" and not (cuerpo.motivo_suspension_texto or "").strip():
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Con «otro», escribe el motivo.")
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await panel.suspender(
            sesion,
            empresa_id,
            cuerpo.motivo_suspension,
            (cuerpo.motivo_suspension_texto or "").strip() or None,
            revision,
        )
    await resumen.refrescar_una(solicitud.app.state.motores.api, empresa_id, identidad.contexto.solicitud_id)
    await correos.avisar(
        solicitud,
        empresa_id,
        al_fundador="Suspendiste una empresa",
        al_cliente="Suspendimos tu cuenta de Abasto",
        detalle="Tus datos se conservan. Escríbenos para reactivarla.",
        entidad="empresa",
        entidad_id=empresa_id,
    )


@enrutador.post(
    "/empresas/{empresa_id}/reactivar",
    status_code=204,
    dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_EMPRESAS_SUSPENDER, reautenticar=True),
)
async def reactivar(
    solicitud: Request,
    empresa_id: UUID,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem)],
) -> None:
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await panel.reactivar(sesion, empresa_id, revision)
    await resumen.refrescar_una(solicitud.app.state.motores.api, empresa_id, identidad.contexto.solicitud_id)
    await correos.avisar(
        solicitud,
        empresa_id,
        al_fundador="Reactivaste una empresa",
        al_cliente="Tu cuenta de Abasto está activa otra vez",
        detalle="Ya puedes entrar y seguir como antes.",
        entidad="empresa",
        entidad_id=empresa_id,
    )


class ReanudarCorreoOc(ModeloEntrada):
    """La nota que queda en la alerta atendida (opcional)."""

    nota: Annotated[str, Field(max_length=300)] | None = None


@enrutador.post(
    "/empresas/{empresa_id}/reanudar_correo_oc",
    status_code=204,
    dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_EMPRESAS_SUSPENDER),
)
async def reanudar_correo_oc(
    solicitud: Request, empresa_id: UUID, cuerpo: ReanudarCorreoOc, _clave: Annotated[ClaveRegistrada, Depends(_idem)]
) -> None:
    """«Reanudar el envío de OC por correo» desde la alerta `correo_oc_pausado` (01 RF-ADM-030.CA2; 04 RF-COM-024.CA5)."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await rebotes_oc.reanudar(sesion, empresa_id, (cuerpo.nota or "").strip() or None)


@enrutador.post(
    "/empresas/{empresa_id}/plan", dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_PLANES_GESTIONAR, reautenticar=True)
)
async def cambiar_plan(
    solicitud: Request, empresa_id: UUID, cuerpo: CambiarPlan, _clave: Annotated[ClaveRegistrada, Depends(_idem)]
) -> dict[str, UUID]:
    """Bajar de plan o cambiar precio, cobro o límites: plan asignado nuevo, auditado `empresa.condiciones_cambiadas`."""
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
        nuevo = await panel.cambiar_plan(
            sesion,
            empresa_id,
            identidad.usuario_id,
            plan_codigo=cuerpo.plan_codigo,
            precio_acordado_clp=cuerpo.precio_acordado_clp,
            forma_cobro=cuerpo.forma_cobro,
            limites_propios=limites or None,
            motivo=cuerpo.motivo.strip(),
        )
    await resumen.refrescar_una(solicitud.app.state.motores.api, empresa_id, identidad.contexto.solicitud_id)
    plan = f"Plan {_NOMBRE_PLAN[cuerpo.plan_codigo]}. " if cuerpo.plan_codigo else ""
    cobro = "Desde ahora el cobro es con factura. " if cuerpo.forma_cobro == "factura" else ""
    await correos.avisar(
        solicitud,
        empresa_id,
        al_fundador="Cambiaste el plan o las condiciones",
        al_cliente="Cambiaron las condiciones de tu plan",
        detalle=f"{plan}{cobro}{cuerpo.motivo.strip()}",
        entidad=FILA_PLAN_ASIGNADO,
        entidad_id=nuevo,
    )
    return {"plan_asignado_id": nuevo}


@enrutador.get("/avisos_contratacion", dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_SOLICITUDES_GESTIONAR))
async def avisos_contratacion(solicitud: Request) -> dict[str, int]:
    """Cuántas transferencias pasaron el plazo sin confirmar (el aviso del inicio del panel)."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return {"transferencias_atrasadas": await panel.transferencias_atrasadas(sesion)}


@enrutador.get("/tareas", dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_PANEL))
async def ver_tareas(solicitud: Request) -> tareas.EstadoTareas:
    """Tareas automáticas: el latido del trabajador, cada tarea vigilada, la alerta `tarea_detenida` y las últimas cerradas."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await tareas.estado(sesion, str(solicitud.app.state.config.ambiente))


# --- restablecer la segunda clave de una persona que perdió el celular (01 RF-ADM-043; 06 RF-SEG-011.CA7; B10)


class RestablecerSegundaClaveEntrada(ModeloEntrada):
    correo: CorreoInvitado
    """El correo exacto de la cuenta (01 RF-ADM-043.CA1)."""
    motivo: Annotated[str, Field(min_length=10, max_length=300)]
    """Cómo verificó el fundador la identidad fuera de Abasto (por ejemplo, una videollamada). Va a la auditoría de plataforma."""


@enrutador.post("/segunda_clave/restablecer", status_code=204, dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_PANEL))
async def restablecer_segunda_clave(
    solicitud: Request,
    cuerpo: RestablecerSegundaClaveEntrada,
    reautenticado: Annotated[datetime, Depends(exigir_reautenticacion_con_codigo())],
) -> None:
    """Borra el secreto y los códigos de respaldo de la persona, cierra sus sesiones y la deja configurar la 2FA de nuevo.

    Pide el código de la segunda clave del fundador. Nunca sobre un super-admin (ese se restablece por comando de servidor) ni
    si a la cuenta se le cambió el correo hace menos de `recuperacion_reciente_dias_corridos` días (CA6). Audita
    `usuario.2fa_restablecida` con el motivo en la auditoría de plataforma.
    TODO(definitiva): el aviso y la fila de auditoría sin motivo en cada empresa de la persona (CA5) y el correo de seguridad.
    """
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        fila = (
            await sesion.execute(
                text(
                    "SELECT u.id, u.es_super_admin, u.correo_cambiado_en, "
                    "u.correo_cambiado_en + make_interval(days => coalesce("
                    "(app.configuracion_vigente('recuperacion_reciente_dias_corridos') #>> '{}')::int, 30)) AS espera_hasta "
                    "FROM abasto.usuario u WHERE u.correo = :c AND u.eliminado_en IS NULL"
                ),
                {"c": str(cuerpo.correo)},
            )
        ).first()
        if fila is None:
            raise ErrorAbasto(CodigoError.NO_ENCONTRADO, mensaje="No hay una cuenta con ese correo.")
        if fila.es_super_admin:
            raise ErrorAbasto(
                CodigoError.SIN_PERMISO,
                mensaje="La segunda clave de un super-admin se restablece solo con el comando de servidor.",
            )
        if fila.espera_hasta is not None and fila.espera_hasta > datetime.now(fila.espera_hasta.tzinfo):
            raise ErrorAbasto(
                CodigoError.OPERACION_DE_RECUPERACION_RECIENTE,
                mensaje=(
                    f"A esta cuenta se le cambió el correo el {fila.correo_cambiado_en:%d-%m-%Y}. "
                    f"Espera hasta el {fila.espera_hasta:%d-%m-%Y} para restablecer su segunda clave."
                ),
            )
        hecho = (await sesion.execute(text("SELECT app.restablecer_segundo_factor(:id)"), {"id": fila.id})).scalar()
        if not hecho:
            raise ErrorAbasto(CodigoError.NO_ENCONTRADO, mensaje="No hay una cuenta con ese correo.")
        await registrar_auditoria(
            sesion,
            AccionAuditada.USUARIO_2FA_RESTABLECIDA,
            "usuario",
            fila.id,
            detalle={"motivo": cuerpo.motivo.strip(), **detalle_reautenticacion(reautenticado)},
        )


# ------------------------------------------------------------------------------------------------ canal WhatsApp (B10)

_VARIABLES_WHATSAPP = (
    ("token", "WHATSAPP_TOKEN"),
    ("numero_id", "WHATSAPP_NUMERO_ID"),
    ("numero_publico", "WHATSAPP_NUMERO_PUBLICO"),
    ("secreto_app", "WHATSAPP_SECRETO_APP"),
    ("token_verificacion", "WHATSAPP_TOKEN_VERIFICACION"),
)


class MarcarPlantilla(ModeloEntrada):
    aprobada: bool


def _hay(nombre: str) -> bool:
    return bool(os.environ.get(nombre, "").strip())


async def _estado_whatsapp(solicitud: Request) -> dict[str, Any]:
    """Si están las claves (sí o no, nunca su valor), el número de Abasto, el webhook, los errores sin datos personales, las
    plantillas que el fundador marcó como aprobadas y cuántas personas de cada empresa tienen WhatsApp conectado."""
    await resumen.refrescar_todos(solicitud.app.state.motores.api, _identidad(solicitud).contexto.solicitud_id)
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        aprobadas = set((await sesion.execute(text("SELECT plantilla FROM abasto.plantilla_whatsapp_aprobada"))).scalars())
        empresas = (
            await sesion.execute(
                text(
                    "SELECT e.id, e.nombre_fantasia, r.plan_codigo, coalesce(r.whatsapp_conectados, 0) AS whatsapp_conectados "
                    "FROM abasto.empresa e LEFT JOIN abasto.resumen_empresa r ON r.empresa_id = e.id "
                    "WHERE e.estado <> 'eliminada' ORDER BY 4 DESC, 2"
                )
            )
        ).all()
    claves = {clave: _hay(variable) for clave, variable in _VARIABLES_WHATSAPP}
    real = os.environ.get("ABASTO_CANALES_PROVEEDOR", "").strip().lower() == "real"
    return {
        "claves": claves,
        "envio_real": real and claves["token"] and claves["numero_id"],
        "simulado": str(solicitud.app.state.config.ambiente) in AMBIENTES_SIMULADOS and not real,
        "numero_abastin": re.sub(r"\D", "", os.environ.get("WHATSAPP_NUMERO_PUBLICO", "")) or None,
        "webhook_url": str(solicitud.base_url).rstrip("/") + RUTA_WHATSAPP,
        "webhook": {
            "ultimo_en": None if ESTADO.ultimo_webhook_en is None else ESTADO.ultimo_webhook_en.isoformat(),
            "validos": ESTADO.webhooks_validos,
            "rechazados": ESTADO.webhooks_rechazados,
        },
        "enviados": ESTADO.enviados,
        "vinculos": ESTADO.vinculos,
        "salidas": ESTADO.salidas,
        "errores": [{"en": en.isoformat(), "codigo": codigo} for en, codigo in ESTADO.errores],
        "plantillas": [
            {"nombre": p.nombre, "categoria": p.categoria, "aprobada": p.nombre in aprobadas} for p in plantillas.TODAS.values()
        ],
        "empresas": [
            {
                "empresa_id": str(f.id),
                "nombre": f.nombre_fantasia,
                "plan_codigo": f.plan_codigo,
                "whatsapp_conectados": int(f.whatsapp_conectados),
            }
            for f in empresas
        ],
    }


@enrutador.get("/whatsapp", dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_EMPRESAS_VER))
async def estado_whatsapp(solicitud: Request) -> dict[str, Any]:
    """El estado del canal WhatsApp de Abasto (un solo número para todas las empresas)."""
    return await _estado_whatsapp(solicitud)


@enrutador.post("/whatsapp/plantillas/{nombre}", dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_PANEL))
async def marcar_plantilla(solicitud: Request, nombre: str, cuerpo: MarcarPlantilla) -> dict[str, Any]:
    """El fundador marca si Meta ya aprobó una plantilla de `infra/whatsapp/plantillas.json`. No cambia el envío: es su lista."""
    if nombre not in plantillas.TODAS:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        if cuerpo.aprobada:
            await sesion.execute(
                text("INSERT INTO abasto.plantilla_whatsapp_aprobada (plantilla) VALUES (:n) ON CONFLICT (plantilla) DO NOTHING"),
                {"n": nombre},
            )
        else:
            await sesion.execute(text("DELETE FROM abasto.plantilla_whatsapp_aprobada WHERE plantilla = :n"), {"n": nombre})
        await registrar_auditoria(
            sesion,
            AccionAuditada.PLANTILLA_WHATSAPP_MARCADA,
            "plantilla_whatsapp_aprobada",
            None,
            detalle={"nombre": nombre, "aprobada": cuerpo.aprobada},
        )
    return await _estado_whatsapp(solicitud)
