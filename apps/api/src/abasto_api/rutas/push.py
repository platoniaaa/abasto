"""Rutas de las notificaciones push de la app instalable (proto/pwa). Todas con `cuenta.propia`: son de la persona.

- `GET /push/clave`: la clave pública VAPID con que el navegador se suscribe y si el envío está simulado (local).
- `GET /usuarios/yo/push`: cuántas suscripciones tiene la persona en la empresa activa (nunca los endpoints).
- `POST /usuarios/yo/push`: guarda (o renueva) la suscripción del navegador. Una persona tiene a lo más `MAXIMO_POR_PERSONA` por
  empresa: la más vieja sale.
- `POST /usuarios/yo/push/consultar` y `POST /usuarios/yo/push/quitar`: si este navegador ya está suscrito, y desactivarlo. El
  endpoint va en el cuerpo, nunca en la URL: es una dirección de capacidad.
- `GET /dev/push`: los push simulados de la persona en su empresa. Solo existe en el ambiente local (404 en los demás).

La RLS hace el aislamiento: `suscripcion_push` deja ver y cambiar solo las filas de la persona en la empresa del contexto.
"""

from datetime import datetime
from typing import Annotated, Final

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field
from sqlalchemy import text

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion
from abasto_api.controles import dependencias_de_empresa
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.permisos import Accion
from abasto_api.push.envio import PushSimulado, carpeta_push, endpoint_permitido, es_simulado
from abasto_api.push.vapid import claves_del_entorno

enrutador = APIRouter(tags=["push"])

MAXIMO_POR_PERSONA: Final = 10
_ENDPOINT = Annotated[str, Field(min_length=12, max_length=1000, pattern=r"^https://\S+$")]


class ClavePush(BaseModel):
    disponible: bool
    """Si este ambiente puede mandar push (claves VAPID configuradas, o simulado)."""
    simulada: bool
    """`True` en local, CI y pruebas: lo enviado queda en `/dev/push` y no pasa por ningún servicio externo."""
    clave_publica: str | None


class ClavesSuscripcion(ModeloEntrada):
    p256dh: Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{80,100}$")]
    auth: Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{16,32}$")]


class NuevaSuscripcion(ModeloEntrada):
    endpoint: _ENDPOINT
    claves: ClavesSuscripcion
    expira_en: datetime | None = None
    navegador: Annotated[str | None, Field(max_length=80)] = None


class EndpointSuscripcion(ModeloEntrada):
    endpoint: _ENDPOINT


class EstadoPush(BaseModel):
    activas: int
    """Suscripciones de la persona en la empresa activa (en todos sus navegadores)."""
    esta: bool | None = None
    """Si el navegador que pregunta está suscrito (solo en `consultar`, guardar y `quitar`)."""


class PushEnviado(BaseModel):
    id: str
    creado_en: str
    titulo: str
    cuerpo: str
    url: str


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


def _ambiente(solicitud: Request) -> str:
    return str(solicitud.app.state.config.ambiente)


_CONTAR = text("SELECT count(*) FROM abasto.suscripcion_push")
_EXISTE = text("SELECT EXISTS (SELECT 1 FROM abasto.suscripcion_push WHERE endpoint = :e)")
_GUARDAR = text(
    """
    INSERT INTO abasto.suscripcion_push (usuario_id, endpoint, clave_p256dh, clave_auth, expira_en, navegador)
    VALUES (app.usuario_actual(), :e, :p, :a, :x, :n)
    ON CONFLICT (empresa_id, usuario_id, endpoint)
    DO UPDATE SET clave_p256dh = EXCLUDED.clave_p256dh, clave_auth = EXCLUDED.clave_auth, expira_en = EXCLUDED.expira_en,
                  navegador = EXCLUDED.navegador
    """
)
_RECORTAR = text(
    """
    DELETE FROM abasto.suscripcion_push WHERE id IN (
      SELECT id FROM abasto.suscripcion_push ORDER BY actualizado_en DESC, creado_en DESC OFFSET :maximo)
    """
)
_QUITAR = text("DELETE FROM abasto.suscripcion_push WHERE endpoint = :e")


@enrutador.get("/push/clave", response_model=ClavePush, dependencies=dependencias_de_empresa(Accion.CUENTA_PROPIA))
async def clave_push(solicitud: Request) -> ClavePush:
    simulada = es_simulado(_ambiente(solicitud))
    try:
        claves = claves_del_entorno()
    except ValueError:
        claves = None
    return ClavePush(
        disponible=simulada or claves is not None, simulada=simulada, clave_publica=None if claves is None else claves.publica
    )


@enrutador.get("/usuarios/yo/push", response_model=EstadoPush, dependencies=dependencias_de_empresa(Accion.CUENTA_PROPIA))
async def estado_push(solicitud: Request) -> EstadoPush:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return EstadoPush(activas=int((await sesion.execute(_CONTAR)).scalar_one()))


@enrutador.post(
    "/usuarios/yo/push/consultar", response_model=EstadoPush, dependencies=dependencias_de_empresa(Accion.CUENTA_PROPIA)
)
async def consultar_push(solicitud: Request, cuerpo: EndpointSuscripcion) -> EstadoPush:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        esta = bool((await sesion.execute(_EXISTE, {"e": cuerpo.endpoint})).scalar_one())
        return EstadoPush(activas=int((await sesion.execute(_CONTAR)).scalar_one()), esta=esta)


@enrutador.post("/usuarios/yo/push", response_model=EstadoPush, dependencies=dependencias_de_empresa(Accion.CUENTA_PROPIA))
async def guardar_push(solicitud: Request, cuerpo: NuevaSuscripcion) -> EstadoPush:
    # Fuera de local solo se guardan endpoints de servicios de push conocidos (SSRF); el envío lo vuelve a revisar.
    if not es_simulado(_ambiente(solicitud)) and not endpoint_permitido(cuerpo.endpoint):
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Este navegador no entregó una suscripción válida.")
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await sesion.execute(
            _GUARDAR,
            {
                "e": cuerpo.endpoint,
                "p": cuerpo.claves.p256dh,
                "a": cuerpo.claves.auth,
                "x": cuerpo.expira_en,
                "n": cuerpo.navegador,
            },
        )
        await sesion.execute(_RECORTAR, {"maximo": MAXIMO_POR_PERSONA})
        return EstadoPush(activas=int((await sesion.execute(_CONTAR)).scalar_one()), esta=True)


@enrutador.post("/usuarios/yo/push/quitar", response_model=EstadoPush, dependencies=dependencias_de_empresa(Accion.CUENTA_PROPIA))
async def quitar_push(solicitud: Request, cuerpo: EndpointSuscripcion) -> EstadoPush:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await sesion.execute(_QUITAR, {"e": cuerpo.endpoint})
        return EstadoPush(activas=int((await sesion.execute(_CONTAR)).scalar_one()), esta=False)


@enrutador.get("/dev/push", response_model=list[PushEnviado], dependencies=dependencias_de_empresa(Accion.CUENTA_PROPIA))
async def bandeja_push(solicitud: Request) -> list[PushEnviado]:
    """Solo en local: lo que el trabajador «mandó» por push a esta persona en esta empresa."""
    if _ambiente(solicitud) != "local":
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    identidad = _identidad(solicitud)
    empresa_id = identidad.contexto.empresa_id
    if empresa_id is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return [
        PushEnviado(
            id=str(m["id"]), creado_en=str(m["creado_en"]), titulo=str(m["titulo"]), cuerpo=str(m["cuerpo"]), url=str(m["url"])
        )
        for m in PushSimulado(carpeta_push()).leer(empresa_id, identidad.usuario_id)
    ]
