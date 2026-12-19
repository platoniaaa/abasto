"""Rutas del cobro mensual, la cancelación del plan y los avisos de pago (docs/superpowers/specs/2026-11-27-cobro.md).

- Empresa (Administrador): `GET /plan/avisos` (la franja de pago atrasado y de correos rebotados), `POST /plan/cancelar` y
  `POST /plan/seguir` (se arrepiente antes del último día pagado).
- Fundador: `GET`/`PUT /plataforma/cobro` (monto, descuento y plazos), `GET /plataforma/cobros`, y marcar pagado o anular uno.

El cobro está apagado mientras el fundador no configure un monto: entonces `/plan/avisos` no trae ningún cobro.
"""

import json
import os
from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import AfterValidator, Field

from abasto_api import planes
from abasto_api.autenticacion.contexto import (
    ContextoSolicitud,
    abrir_transaccion,
    contexto_de_empresa,
    contexto_de_plataforma,
    registrar_ruta_publica_con_token,
)
from abasto_api.autenticacion.reautenticacion import exigir_reautenticacion_con_codigo
from abasto_api.autenticacion.tasa import exigir_tasa
from abasto_api.controles import dependencias_de_empresa, dependencias_de_plataforma
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.idempotencia import ClaveRegistrada, con_idempotencia
from abasto_api.permisos import Accion
from abasto_api.plataforma import cobro, correos, de_la_empresa, rebotes
from abasto_api.registros import obtener_registrador
from abasto_api.revision_fila import exigir_if_match
from abasto_api.solicitud import solicitud_o_nueva

enrutador = APIRouter(prefix="/plan", tags=["plan_y_soporte"])
enrutador_panel = APIRouter(prefix="/plataforma", tags=["plataforma"])
enrutador_webhook = APIRouter(tags=["correo"])
RUTA_WEBHOOK = "/api/v1/correo/webhook"
LARGO_MAX_CUERPO = 256_000
registrar_ruta_publica_con_token("POST", RUTA_WEBHOOK)
_idem = con_idempotencia(contexto_de_empresa)
_idem_panel = con_idempotencia(contexto_de_plataforma)
_DEL_FUNDADOR = dependencias_de_plataforma(Accion.PLATAFORMA_PLANES_GESTIONAR)


def _sin_control(valor: str) -> str:
    if any(ord(c) < 32 and c not in "\n\t" or ord(c) == 127 for c in valor):
        raise ValueError("sin caracteres de control")
    return valor.strip()


Motivo = Annotated[str, Field(min_length=3, max_length=300), AfterValidator(_sin_control)]


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


# ---------------------------------------------------------------- empresa


@enrutador.get("/avisos", dependencies=dependencias_de_empresa(Accion.PLAN_VER))
async def avisos_del_plan(solicitud: Request) -> dict[str, Any]:
    """La franja de todas las pantallas: un pago atrasado (solo con el cobro encendido) y los correos que rebotaron."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        cfg = await cobro.configuracion(sesion)
        atrasado = cobro.atrasado(await cobro.pendientes(sesion, cobro.hoy_en_santiago())) if cfg.encendido else None
        rebotados = await rebotes.recientes(sesion)
    return {"cobro": atrasado, "correos_rebotados": rebotados}


class Cancelar(ModeloEntrada):
    motivo: Annotated[str, Field(max_length=500), AfterValidator(_sin_control)] | None = None


@enrutador.post("/cancelar", dependencies=dependencias_de_empresa(Accion.SOLICITUD_PLAN_GESTIONAR))
async def cancelar_plan(
    solicitud: Request, cuerpo: Cancelar, _clave: Annotated[ClaveRegistrada, Depends(_idem)]
) -> dict[str, Any]:
    """El cliente cancela: su plan sigue hasta el último día pagado y después es Gratis, sin perder datos (spec 2026-12-16)."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        hecho = await de_la_empresa.cancelar_plan(sesion, identidad.usuario_id, cuerpo.motivo)
    if identidad.contexto.empresa_id is not None:
        await correos.avisar(
            solicitud,
            identidad.contexto.empresa_id,
            al_fundador="El cliente canceló su plan",
            al_cliente="Cancelaste tu plan de Abasto",
            detalle=de_la_empresa.texto_cancelado(hecho["ultimo_dia"], hecho["vuelve_a"]),
            entidad=planes.FILA_PLAN_ASIGNADO,
        )
    return hecho


@enrutador.post(
    "/seguir",
    # Cancelar y arrepentirse una y otra vez manda correos en cada vuelta: cuenta en el límite de las solicitudes de plan, con su
    # propio contador para no gastar las de contratar. Cancelar no tiene límite: siempre se puede.
    dependencies=[
        *dependencias_de_empresa(Accion.SOLICITUD_PLAN_GESTIONAR),
        Depends(exigir_tasa("tasa_solicitudes_plan_por_dia", ambito="seguir")),
    ],
)
async def seguir_con_el_plan(solicitud: Request, _clave: Annotated[ClaveRegistrada, Depends(_idem)]) -> dict[str, Any]:
    """El cliente se arrepiente de cancelar, antes del último día pagado (spec 2026-12-16)."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        hecho = await de_la_empresa.seguir_con_el_plan(sesion)
    if identidad.contexto.empresa_id is not None:
        await correos.avisar(
            solicitud,
            identidad.contexto.empresa_id,
            al_fundador="El cliente sigue con su plan",
            al_cliente="Sigues con tu plan de Abasto",
            detalle=de_la_empresa.TEXTO_SIGUE,
            entidad=planes.FILA_PLAN_ASIGNADO,
        )
    return hecho


# ---------------------------------------------------------------- fundador


class ConfiguracionEntrada(ModeloEntrada):
    montos_clp: dict[Literal["una_sucursal", "pago", "corporativo"], int | None]
    descuento_pct: Annotated[float, Field(ge=0, le=100)] = 0
    dias_para_pagar: Annotated[int, Field(ge=1, le=60)] = cobro.DIAS_PARA_PAGAR
    dias_mora: Annotated[int, Field(ge=1, le=90)] = cobro.DIAS_MORA
    dias_aviso_suspension: Annotated[int, Field(ge=1, le=180)] | None = None
    motivo: Motivo


@enrutador_panel.get("/cobro", dependencies=_DEL_FUNDADOR)
async def ver_configuracion(solicitud: Request) -> dict[str, Any]:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await cobro.vista(sesion)


@enrutador_panel.put("/cobro", dependencies=_DEL_FUNDADOR)
async def guardar_configuracion(
    solicitud: Request,
    cuerpo: ConfiguracionEntrada,
    revision: Annotated[int, Depends(exigir_if_match)],
    _reautenticado: Annotated[datetime, Depends(exigir_reautenticacion_con_codigo())],
) -> dict[str, Any]:
    """Monto por plan, descuento y plazos: una fila nueva de `configuracion_plataforma`, auditada. Pide la segunda clave."""
    datos = cuerpo.model_dump(exclude={"motivo"})
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await cobro.guardar(sesion, datos, cuerpo.motivo, revision)


@enrutador_panel.get("/cobros", dependencies=_DEL_FUNDADOR)
async def listar_cobros(
    solicitud: Request, estado: Literal["pendiente", "pagado", "anulado"] | None = None
) -> list[dict[str, Any]]:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await cobro.listar(sesion, estado, cobro.hoy_en_santiago())


@enrutador_panel.post("/cobros/{cobro_id}/marcar_pagado", status_code=204, dependencies=_DEL_FUNDADOR)
async def marcar_pagado(
    solicitud: Request,
    cobro_id: UUID,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem_panel)],
) -> None:
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await cobro.marcar_pagado(sesion, cobro_id, identidad.usuario_id, revision)


class Anular(ModeloEntrada):
    motivo: Motivo


@enrutador_panel.post("/cobros/{cobro_id}/anular", status_code=204, dependencies=_DEL_FUNDADOR)
async def anular(
    solicitud: Request,
    cobro_id: UUID,
    cuerpo: Anular,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem_panel)],
) -> None:
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await cobro.anular(sesion, cobro_id, identidad.usuario_id, cuerpo.motivo, revision)


# ---------------------------------------------------------------- webhook del proveedor de correo (público, con firma)


@enrutador_webhook.post(RUTA_WEBHOOK.removeprefix("/api/v1"), include_in_schema=False)
async def recibir_evento_de_correo(solicitud: Request) -> dict[str, int]:
    """Rebotes y quejas del proveedor (06 RF-ARQ-010.CA5). Sin secreto configurado, 404; con firma inválida, 401 sin cambios.
    Cualquier otro evento firmado responde 200 sin efecto (el proveedor reintenta ante otra respuesta)."""
    secreto = os.environ.get("ABASTO_CORREO_WEBHOOK_SECRETO", "").strip()
    if not secreto:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    cuerpo = await solicitud.body()
    if len(cuerpo) > LARGO_MAX_CUERPO:
        raise ErrorAbasto(CodigoError.VALIDACION)
    cab = solicitud.headers
    if not rebotes.firma_valida(secreto, cab.get("svix-id"), cab.get("svix-timestamp"), cab.get("svix-signature"), cuerpo):
        raise ErrorAbasto(CodigoError.NO_AUTENTICADO)
    try:
        datos = json.loads(cuerpo)
    except ValueError:
        raise ErrorAbasto(CodigoError.VALIDACION) from None
    evento = rebotes.tipo_y_mensaje(datos) if isinstance(datos, dict) else None
    if evento is None:
        return {"marcados": 0}
    tipo, mensaje_id = evento
    marcados = await rebotes.registrar(solicitud.app.state.motores.api, mensaje_id, tipo, solicitud_o_nueva())
    obtener_registrador("api").info(f"webhook de correo: {tipo}, {marcados} envíos marcados")
    return {"marcados": marcados}
