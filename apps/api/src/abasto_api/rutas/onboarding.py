"""El arranque guiado (05 RF-ABA-010 a 012; 07 rutas de onboarding): cada respuesta se guarda al confirmarla. No bloquea Abasto.

TODO(definitiva): falta `POST /onboarding/recomendacion`; `completar` lo debe decidir el servidor (RF-ABA-012).
"""

import json
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion, contexto_de_empresa
from abasto_api.controles import dependencias_de_empresa
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.idempotencia import ClaveRegistrada, con_idempotencia
from abasto_api.permisos import Accion
from abasto_api.revision_fila import comprobar_revision, exigir_if_match

enrutador = APIRouter(prefix="/onboarding", tags=["onboarding"])

_LEER = text("SELECT estado, respuestas, revision FROM abasto.onboarding")
_BLOQUEAR = text("SELECT revision FROM abasto.onboarding FOR UPDATE")
_ASEGURAR = text("INSERT INTO abasto.onboarding DEFAULT VALUES ON CONFLICT (empresa_id) DO NOTHING")
_GUARDAR = text(
    "UPDATE abasto.onboarding SET respuestas = respuestas || jsonb_build_object(CAST(:codigo AS text), CAST(:valor AS jsonb))"
)
_RETOMAR = text("UPDATE abasto.onboarding SET estado = 'en_curso' WHERE estado IN ('no_iniciado', 'omitido', 'no_aplica')")
_OMITIR = text("UPDATE abasto.onboarding SET estado = 'omitido' WHERE estado IN ('no_iniciado', 'en_curso')")
_COMPLETAR = text("UPDATE abasto.onboarding SET estado = 'completado' WHERE estado = 'en_curso'")


class Onboarding(BaseModel):
    estado: Literal["no_iniciado", "en_curso", "completado", "omitido", "no_aplica"]
    respuestas: dict[str, Any]
    revision: int


class RespuestaOnboarding(ModeloEntrada):
    codigo: Annotated[str, Field(pattern=r"^OB(0[1-9]|1[0-5])$")]
    valor: dict[str, str | int | bool | list[str] | None]


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


async def _asegurar(sesion: AsyncSession, revision: int) -> None:
    """Crea la fila si falta y comprueba la revisión que vio la persona."""
    await sesion.execute(_ASEGURAR)
    comprobar_revision((await sesion.execute(_BLOQUEAR)).scalar_one(), revision)


@enrutador.get("", response_model=Onboarding, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER))
async def ver(solicitud: Request) -> Onboarding:
    """En qué va el arranque. Sin fila, no se ha iniciado."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        fila = (await sesion.execute(_LEER)).first()
    return Onboarding(estado="no_iniciado", respuestas={}, revision=1) if fila is None else Onboarding(**fila._mapping)


@enrutador.put("/respuestas", status_code=204, dependencies=dependencias_de_empresa(Accion.EMPRESA_EDITAR))
async def responder(solicitud: Request, revision: Annotated[int, Depends(exigir_if_match)], cuerpo: RespuestaOnboarding) -> None:
    """Guarda una respuesta confirmada."""
    valor = json.dumps(cuerpo.valor, ensure_ascii=False)
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await _asegurar(sesion, revision)
        await sesion.execute(_RETOMAR)
        await sesion.execute(_GUARDAR, {"codigo": cuerpo.codigo, "valor": valor})


@enrutador.post("/omitir", status_code=204, dependencies=dependencias_de_empresa(Accion.EMPRESA_EDITAR))
async def omitir(
    solicitud: Request,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(con_idempotencia(contexto_de_empresa))],
) -> None:
    """La persona deja el arranque para después."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await _asegurar(sesion, revision)
        await sesion.execute(_OMITIR)


@enrutador.post("/completar", status_code=204, dependencies=dependencias_de_empresa(Accion.EMPRESA_EDITAR))
async def completar(solicitud: Request) -> None:
    """Marca el arranque como completado."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await sesion.execute(_ASEGURAR)
        await sesion.execute(_RETOMAR)
        await sesion.execute(_COMPLETAR)
