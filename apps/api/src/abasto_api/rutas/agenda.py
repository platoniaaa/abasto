"""Rutas de la agenda de la reunión de puesta en marcha (07 §3.12; 01 RF-PLAT-074).

`/reunion_puesta_en_marcha` es del Administrador (`solicitud_plan.gestionar`: Comprador y Encargado reciben 403 `SIN_PERMISO`) y
solo con una contratación Premium o Corporativo abierta (si no, 403 `FUNCION_NO_HABILITADA`). `/plataforma/agenda` y
`/plataforma/reuniones` son del fundador.
"""

from datetime import date, datetime, time
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import AfterValidator, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion, contexto_de_empresa, contexto_de_plataforma
from abasto_api.autenticacion.tasa import exigir_tasa
from abasto_api.controles import dependencias_de_empresa, dependencias_de_plataforma
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.esquemas.equipo import CorreoInvitado
from abasto_api.idempotencia import ClaveRegistrada, con_idempotencia
from abasto_api.permisos import Accion
from abasto_api.plataforma import agenda, correos_reunion
from abasto_api.revision_fila import comprobar_revision, exigir_if_match

enrutador = APIRouter(prefix="/reunion_puesta_en_marcha", tags=["agenda"])
enrutador_panel = APIRouter(prefix="/plataforma", tags=["plataforma"])
_idem = con_idempotencia(contexto_de_empresa)
_idem_panel = con_idempotencia(contexto_de_plataforma)


def _sin_control(valor: str) -> str:
    if any(ord(c) < 32 or ord(c) == 127 for c in valor):
        raise ValueError("sin caracteres de control")
    return valor.strip()


def _https(valor: str) -> str:
    if not valor.startswith("https://") or any(c.isspace() or ord(c) < 32 or ord(c) == 127 or c in '"<>;,' for c in valor):
        raise ValueError("debe ser un enlace https:// sin espacios")
    return valor


Nombre = Annotated[str, Field(min_length=2, max_length=80), AfterValidator(_sin_control)]
Motivo = Annotated[str, Field(min_length=1, max_length=300), AfterValidator(_sin_control)]


class Agendar(ModeloEntrada):
    inicia_en: datetime
    persona_nombre: Nombre
    persona_correo: CorreoInvitado | None = None


class Reprogramar(ModeloEntrada):
    inicia_en: datetime


class Cancelar(ModeloEntrada):
    motivo: Motivo | None = None


class ReprogramarPanel(ModeloEntrada):
    inicia_en: datetime
    motivo: Motivo


class CancelarPanel(ModeloEntrada):
    motivo: Motivo


class Franja(ModeloEntrada):
    dia_semana: Annotated[int, Field(ge=1, le=7)]
    hora_inicio: time
    hora_fin: time


class Bloqueo(ModeloEntrada):
    fecha_desde: date
    fecha_hasta: date
    motivo: Annotated[str, Field(max_length=200)] | None = None


class ConfiguracionAgenda(ModeloEntrada):
    duracion_minutos: Annotated[int, Field(ge=15, le=240)] = 45
    margen_minutos: Annotated[int, Field(ge=0, le=120)] = 15
    anticipacion_minima_horas: Annotated[int, Field(ge=0, le=720)] = 24
    anticipacion_maxima_dias_corridos: Annotated[int, Field(ge=1, le=90)] = 21
    cambio_hasta_horas: Annotated[int, Field(ge=0, le=168)] = 12
    enlace_videollamada: Annotated[str, Field(max_length=300), AfterValidator(_https)] | None = None
    franjas: Annotated[list[Franja], Field(max_length=50)] = []
    bloqueos: Annotated[list[Bloqueo], Field(max_length=100)] = []


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


def _horarios(libres: list[tuple[datetime, datetime]], conf: dict[str, Any]) -> dict[str, Any]:
    return {
        "zona_horaria": "America/Santiago",
        "duracion_minutos": conf["duracion_minutos"],
        "cambio_hasta_horas": conf["cambio_hasta_horas"],
        "horarios": [{"inicia_en": i, "termina_en": f} for i, f in libres],
    }


async def _revision_reunion(sesion: AsyncSession, reunion_id: UUID, pedida: int) -> None:
    actual = (await sesion.execute(text("SELECT revision FROM abasto.reunion WHERE id = :id"), {"id": reunion_id})).scalar()
    if actual is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    comprobar_revision(int(actual), pedida)


_DEL_CLIENTE = dependencias_de_empresa(Accion.SOLICITUD_PLAN_GESTIONAR)
_CAMBIAR_REUNION = [*_DEL_CLIENTE, Depends(exigir_tasa("tasa_reuniones_por_dia"))]
"""Agendar, reprogramar y cancelar mandan invitaciones por correo: tienen su propio límite diario por empresa (6; revisión
12-12-2026 #17 y tercera vuelta). El de solicitudes de plan (3) no alcanza: agendar, las 3 reprogramaciones que se permiten y
cancelar ya son 5; el de invitaciones del equipo (20) dejaba mandar 20 correos de reunión al día."""
_DEL_FUNDADOR = dependencias_de_plataforma(Accion.PLATAFORMA_PLANES_GESTIONAR)


# ------------------------------------------------------------------------------------------------------------------ cliente


@enrutador.get("", dependencies=_DEL_CLIENTE)
async def ver(solicitud: Request) -> dict[str, Any]:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await agenda.estado_cliente(sesion)


@enrutador.get("/horarios", dependencies=_DEL_CLIENTE)
async def horarios(solicitud: Request) -> dict[str, Any]:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        solicitud_abierta = await agenda.exigir_habilitada(sesion)
        vigente = await agenda.reunion_vigente(sesion, solicitud_abierta["id"])
        libres = await agenda.horarios_libres(sesion, propia=vigente["id"] if vigente else None)
        conf = await agenda.configuracion(sesion)
    return _horarios(libres, conf)


@enrutador.post("", status_code=201, dependencies=_CAMBIAR_REUNION)
async def agendar(solicitud: Request, cuerpo: Agendar, _clave: Annotated[ClaveRegistrada, Depends(_idem)]) -> dict[str, Any]:
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        reunion_id = await agenda.agendar(
            sesion,
            identidad.usuario_id,
            inicia_en=cuerpo.inicia_en,
            persona_nombre=cuerpo.persona_nombre,
            persona_correo=str(cuerpo.persona_correo) if cuerpo.persona_correo else None,
        )
        estado = await agenda.estado_cliente(sesion)
    await correos_reunion.avisar(solicitud, reunion_id, "agendada")
    return dict(estado["reunion"])


@enrutador.post("/{reunion_id}/reprogramar", dependencies=_CAMBIAR_REUNION)
async def reprogramar(
    solicitud: Request,
    reunion_id: UUID,
    cuerpo: Reprogramar,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem)],
) -> dict[str, Any]:
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await _revision_reunion(sesion, reunion_id, revision)
        await agenda.reprogramar(sesion, reunion_id, identidad.usuario_id, cuerpo.inicia_en, por_fundador=False)
        estado = await agenda.estado_cliente(sesion)
    await correos_reunion.avisar(solicitud, reunion_id, "reprogramada")
    return dict(estado["reunion"])


@enrutador.post("/{reunion_id}/cancelar", status_code=204, dependencies=_CAMBIAR_REUNION)
async def cancelar(
    solicitud: Request,
    reunion_id: UUID,
    cuerpo: Cancelar,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem)],
) -> None:
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await _revision_reunion(sesion, reunion_id, revision)
        await agenda.cancelar(sesion, reunion_id, identidad.usuario_id, cuerpo.motivo, por_fundador=False)
    await correos_reunion.avisar(solicitud, reunion_id, "cancelada")


# ------------------------------------------------------------------------------------------------------------------ fundador


@enrutador_panel.get("/agenda", dependencies=_DEL_FUNDADOR)
async def ver_agenda(solicitud: Request) -> dict[str, Any]:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        conf = await agenda.configuracion(sesion)
        bloqueos = await agenda.bloqueos(sesion)
        libres = await agenda.horarios_libres(sesion, con_anticipacion=False)
    return {**conf, "bloqueos": bloqueos, "proximos_libres": [{"inicia_en": i, "termina_en": f} for i, f in libres[:20]]}


@enrutador_panel.put("/agenda", dependencies=_DEL_FUNDADOR)
async def guardar_agenda(
    solicitud: Request, cuerpo: ConfiguracionAgenda, revision: Annotated[int, Depends(exigir_if_match)]
) -> dict[str, Any]:
    for b in cuerpo.bloqueos:
        if b.fecha_hasta < b.fecha_desde:
            raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Un bloqueo termina antes de empezar.")
    for f in cuerpo.franjas:
        if f.hora_fin <= f.hora_inicio:
            raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Una franja termina antes de empezar.")
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        actual = (
            await sesion.execute(text("SELECT revision FROM abasto.agenda_configuracion WHERE id = 1 FOR UPDATE"))
        ).scalar_one()
        comprobar_revision(int(actual), revision)
        datos = cuerpo.model_dump(exclude={"franjas", "bloqueos"})
        await agenda.guardar_configuracion(
            sesion, datos, [f.model_dump() for f in cuerpo.franjas], [b.model_dump() for b in cuerpo.bloqueos]
        )
        return await agenda.configuracion(sesion)


@enrutador_panel.get("/reuniones", dependencies=_DEL_FUNDADOR)
async def reuniones(solicitud: Request, incluir_canceladas: bool = False) -> list[dict[str, Any]]:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await agenda.reuniones_del_panel(sesion, incluir_canceladas=incluir_canceladas)


@enrutador_panel.get("/reuniones/{reunion_id}/horarios", dependencies=_DEL_FUNDADOR)
async def horarios_panel(solicitud: Request, reunion_id: UUID) -> dict[str, Any]:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        libres = await agenda.horarios_libres(sesion, con_anticipacion=False, propia=reunion_id)
        conf = await agenda.configuracion(sesion)
    return _horarios(libres, conf)


@enrutador_panel.post("/reuniones/{reunion_id}/reprogramar", status_code=204, dependencies=_DEL_FUNDADOR)
async def reprogramar_panel(
    solicitud: Request,
    reunion_id: UUID,
    cuerpo: ReprogramarPanel,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem_panel)],
) -> None:
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await _revision_reunion(sesion, reunion_id, revision)
        await agenda.reprogramar(
            sesion, reunion_id, identidad.usuario_id, cuerpo.inicia_en, por_fundador=True, motivo=cuerpo.motivo
        )
    await correos_reunion.avisar(solicitud, reunion_id, "reprogramada")


@enrutador_panel.post("/reuniones/{reunion_id}/cancelar", status_code=204, dependencies=_DEL_FUNDADOR)
async def cancelar_panel(
    solicitud: Request,
    reunion_id: UUID,
    cuerpo: CancelarPanel,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem_panel)],
) -> None:
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await _revision_reunion(sesion, reunion_id, revision)
        await agenda.cancelar(sesion, reunion_id, identidad.usuario_id, cuerpo.motivo, por_fundador=True)
    await correos_reunion.avisar(solicitud, reunion_id, "cancelada")
