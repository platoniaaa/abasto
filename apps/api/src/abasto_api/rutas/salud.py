"""Rutas de salud: viva (`/salud`) y lista (`/salud/lista`). Adelantan 07 RF-API-008 (B1) y 06 RF-OPS-005.CA1 y CA2 (B10).

`/salud` no toca la base: responde aunque esté caída o pausada. `/salud/lista` responde 503 mientras la API no esté lista para
atender (base inalcanzable o atrasada) y consulta la revisión de la base cada vez que está lista.
"""

from typing import Literal

from fastapi import APIRouter, Request

from abasto_api.arranque import EstadoArranque
from abasto_api.bd.adaptador import ErrorBaseInalcanzable, ErrorConfiguracionBase, Motores, revision_actual
from abasto_api.bd.revision import cabeza_esperada, estado_de_revision
from abasto_api.claves import ClavesPlataforma
from abasto_api.config import Configuracion
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloSalida

enrutador = APIRouter(prefix="/salud", tags=["salud"])


class RespuestaSalud(ModeloSalida):
    """La API está viva: su versión y la revisión de esquema que espera."""

    estado: Literal["ok"]
    version: str
    esquema: str


class RespuestaSaludLista(ModeloSalida):
    """La API está lista para atender: la revisión de esquema que tiene la base."""

    estado: Literal["lista"]
    esquema: str


def _base_no_disponible(claves: ClavesPlataforma) -> ErrorAbasto:
    return ErrorAbasto(
        CodigoError.SERVICIO_NO_DISPONIBLE,
        detalle={"servicio": "base"},
        reintentar_en_segundos=claves.api_reintento_despues_segundos,
    )


@enrutador.get("", response_model=RespuestaSalud)
async def salud(solicitud: Request) -> RespuestaSalud:
    """La API responde. No consulta la base."""
    config: Configuracion = solicitud.app.state.config
    return RespuestaSalud(estado="ok", version=config.version, esquema=cabeza_esperada())


@enrutador.get("/lista", response_model=RespuestaSaludLista)
async def salud_lista(solicitud: Request) -> RespuestaSaludLista:
    """La API puede atender: la base responde y no está atrasada. 503 `SERVICIO_NO_DISPONIBLE` (base) si no."""
    estado: EstadoArranque = solicitud.app.state.arranque
    motores: Motores = solicitud.app.state.motores
    claves: ClavesPlataforma = solicitud.app.state.claves
    if not estado.lista:
        raise _base_no_disponible(claves)
    try:
        revision = await revision_actual(motores.api)
    except ErrorBaseInalcanzable, ErrorConfiguracionBase:
        raise _base_no_disponible(claves) from None
    if revision is None or estado_de_revision(revision) == "atrasada":
        raise _base_no_disponible(claves)
    return RespuestaSaludLista(estado="lista", esquema=revision)
