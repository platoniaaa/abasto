"""Abastin en la API: una pregunta entra y una respuesta sale.

TODO(definitiva): 05 guarda conversaciones, propuestas y uso de IA con su tope; aquí la historia viaja desde el navegador.
"""

from typing import Annotated, Any, Final, Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from abasto_api.abastin import herramientas
from abasto_api.abastin.instrucciones import SISTEMA
from abasto_api.adaptadores.claude.conversacion import ClaudeNoDisponibleError, ClienteClaude, conversar, crear_cliente, hay_clave
from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion
from abasto_api.controles import dependencias_de_empresa
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.permisos import Accion

enrutador = APIRouter(prefix="/abastin", tags=["abastin"])

AVISO_SIN_CLAVE: Final = (
    "Abastin no está disponible: falta configurar ANTHROPIC_API_KEY en el servidor. El resto de Abasto funciona igual."
)


class MensajeAbastin(ModeloEntrada):
    autor: Literal["persona", "abastin"]
    texto: Annotated[str, Field(min_length=1, max_length=4000)]


class PreguntaAbastin(ModeloEntrada):
    mensajes: Annotated[list[MensajeAbastin], Field(min_length=1, max_length=40)]
    producto: Annotated[str | None, Field(max_length=120)] = None
    """El código del producto que la persona está mirando, si está en un detalle."""


class EstadoAbastin(BaseModel):
    disponible: bool
    aviso: str | None


class RespuestaAbastin(BaseModel):
    disponible: bool
    texto: str
    herramientas: list[str]


# TODO(definitiva): usar las acciones y la función del plan propias de Abastin (05 RF-ABA-001), no `productos.ver`.
def _cliente(solicitud: Request) -> ClienteClaude | None:
    """El cliente falso de las pruebas, si lo hay; si no, el real cuando hay clave."""
    falso: ClienteClaude | None = getattr(solicitud.app.state, "cliente_claude", None)
    if falso is not None:
        return falso
    return crear_cliente() if hay_clave() else None


@enrutador.get("/estado", response_model=EstadoAbastin, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER))
async def estado(solicitud: Request) -> EstadoAbastin:
    disponible = getattr(solicitud.app.state, "cliente_claude", None) is not None or hay_clave()
    return EstadoAbastin(disponible=disponible, aviso=None if disponible else AVISO_SIN_CLAVE)


@enrutador.post("/mensajes", response_model=RespuestaAbastin, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER))
async def preguntar(solicitud: Request, cuerpo: PreguntaAbastin) -> RespuestaAbastin:
    """Responde con las herramientas de solo lectura. Sin clave responde 200 con `disponible: false`: no es un error de la app."""
    cliente = _cliente(solicitud)
    if cliente is None:
        return RespuestaAbastin(disponible=False, texto=AVISO_SIN_CLAVE, herramientas=[])
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud

    async def ejecutar(nombre: str, entrada: dict[str, Any]) -> Any:
        # Una transacción por herramienta: ninguna queda abierta mientras se espera a Claude.
        async with abrir_transaccion(solicitud, identidad) as sesion:
            return await herramientas.ejecutar(sesion, nombre, entrada)

    mensajes: list[dict[str, Any]] = [
        {"role": "user" if m.autor == "persona" else "assistant", "content": m.texto} for m in cuerpo.mensajes
    ]
    sistema = SISTEMA if cuerpo.producto is None else f"{SISTEMA}\n\nLa persona está mirando el producto {cuerpo.producto}."
    try:
        respuesta = await conversar(cliente, sistema, herramientas.DEFINICIONES, mensajes, ejecutar)
    except ClaudeNoDisponibleError as error:
        return RespuestaAbastin(disponible=False, texto=error.motivo, herramientas=[])
    return RespuestaAbastin(disponible=True, texto=respuesta.texto, herramientas=list(respuesta.herramientas))
