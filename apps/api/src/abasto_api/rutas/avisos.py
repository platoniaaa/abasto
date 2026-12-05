"""La bandeja de avisos de la persona y sus preferencias de correo por evento (07 RF-API-008; 01 RF-PLAT-110 y RF-PLAT-111).

- `GET /notificaciones` y `POST /notificaciones/...`: los avisos propios en la empresa activa. La RLS de `notificacion` deja ver y
  cambiar solo las filas de la persona en la empresa del contexto: un aviso ajeno o de otra empresa responde 404.
- `GET`/`PUT /preferencias_aviso`: rutas "U", sin empresa. Escriben `preferencia_aviso` con su RLS y valen en todas las empresas.

TODO(definitiva): la bandeja reúne los avisos de todas las empresas y cambia de empresa al abrir uno (RF-PLAT-110.CA3).
"""

from typing import Annotated, Any, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import Field
from sqlalchemy import Table, func, select, text, update

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion, contexto_de_usuario
from abasto_api.avisos.catalogo import CATALOGO, SOLO_BANDEJA, Destino
from abasto_api.controles import dependencias_de_empresa
from abasto_api.cuentas.sesion import leer_empresas
from abasto_api.errores import CampoInvalido, CodigoCampo, CodigoError, ErrorAbasto
from abasto_api.errores.catalogo import MENSAJE_POR_CAMPO
from abasto_api.esquemas.base import ModeloEntrada, ModeloSalida
from abasto_api.esquemas.tipos import Instante
from abasto_api.modelos import Notificacion
from abasto_api.paginacion import (
    EspecificacionLista,
    RespuestaLista,
    aplicar,
    armar_pagina,
    filas_de_la_pagina,
    leer_parametros,
)
from abasto_api.permisos import Accion

enrutador = APIRouter(tags=["avisos"])

notificacion = cast(Table, Notificacion.__table__)

ESPECIFICACION_NOTIFICACIONES = EspecificacionLista(
    campos_orden={"creado_en": notificacion.c.creado_en},
    orden_defecto="-creado_en",
    filtros={"no_leidas": notificacion.c.leida_en.is_(None)},
    rangos={},
    campos_q=[],
    columna_id=notificacion.c.id,
    total_nulo=True,
)

_CONSULTA = select(
    notificacion.c.id,
    notificacion.c.evento,
    notificacion.c.texto,
    notificacion.c.entidad,
    notificacion.c.entidad_id,
    notificacion.c.leida_en,
    notificacion.c.creado_en,
)


class NotificacionSalida(ModeloSalida):
    id: UUID
    evento: str
    texto: str
    entidad: str | None
    entidad_id: UUID | None
    leida_en: Instante | None
    creado_en: Instante


class AvisosMarcados(ModeloSalida):
    marcadas: int


class PreferenciaAviso(ModeloSalida):
    evento: str
    por_correo: bool
    es_obligatorio: bool
    por_defecto: bool


class CambiarPreferenciaAviso(ModeloEntrada):
    evento: Annotated[str, Field(max_length=60)]
    por_correo: bool


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


def _a_salida(fila: Any) -> NotificacionSalida:
    return NotificacionSalida.model_validate(fila, from_attributes=True)


_PROPIAS = (
    notificacion.c.usuario_id == func.app.usuario_actual(),
    notificacion.c.empresa_id == func.app.empresa_actual(),
)
"""Lo mismo que ya exige la RLS (y lo que usa el índice): también frena a un contexto que la RLS dejaría ver de más."""


@enrutador.get(
    "/notificaciones",
    response_model=RespuestaLista[NotificacionSalida],
    dependencies=dependencias_de_empresa(Accion.CUENTA_PROPIA),
)
async def listar_notificaciones(solicitud: Request) -> RespuestaLista[NotificacionSalida]:
    """Los avisos de la persona en la empresa activa, del más nuevo al más antiguo; `no_leidas=true` deja solo los pendientes."""
    consulta = dict(solicitud.query_params)
    if consulta.get("no_leidas") == "false":
        del consulta["no_leidas"]
    parametros = leer_parametros(consulta, ESPECIFICACION_NOTIFICACIONES, solicitud.app.state.claves)
    clave_hmac = solicitud.app.state.config.cursor_clave_hmac.get_secret_value().encode("utf-8")
    base = _CONSULTA.where(*_PROPIAS)
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        filas = (await sesion.execute(aplicar(base, parametros, ESPECIFICACION_NOTIFICACIONES, clave_hmac))).all()
    return RespuestaLista[NotificacionSalida](
        datos=[_a_salida(f) for f in filas_de_la_pagina(filas, parametros)],
        pagina=armar_pagina(filas, parametros, ESPECIFICACION_NOTIFICACIONES, clave_hmac, None),
    )


@enrutador.post(
    "/notificaciones/marcar_todas_leidas",
    response_model=AvisosMarcados,
    dependencies=dependencias_de_empresa(Accion.CUENTA_PROPIA),
)
async def marcar_todas_leidas(solicitud: Request) -> AvisosMarcados:
    """Marca leídos los avisos pendientes de la persona en la empresa activa. Repetible."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        marcadas = await sesion.execute(
            update(notificacion)
            .where(*_PROPIAS, notificacion.c.leida_en.is_(None))
            .values(leida_en=func.now())
            .returning(notificacion.c.id)
        )
        return AvisosMarcados(marcadas=len(marcadas.all()))


@enrutador.post(
    "/notificaciones/{notificacion_id}/marcar_leida",
    response_model=NotificacionSalida,
    dependencies=dependencias_de_empresa(Accion.CUENTA_PROPIA),
)
async def marcar_leida(solicitud: Request, notificacion_id: UUID) -> NotificacionSalida:
    """Marca leído un aviso propio y lo devuelve. Repetible: conserva el primer `leida_en`."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await sesion.execute(
            update(notificacion)
            .where(*_PROPIAS, notificacion.c.id == notificacion_id, notificacion.c.leida_en.is_(None))
            .values(leida_en=func.now())
        )
        fila = (await sesion.execute(_CONSULTA.where(*_PROPIAS, notificacion.c.id == notificacion_id))).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return _a_salida(fila)


# ------------------------------------------------------------------------------------------------ preferencias por evento

_DESTINOS_POR_ROL = {
    "administrador": frozenset({Destino.ADMINISTRADORES}),
    "comprador": frozenset({Destino.COMPRADORES}),
    "encargado_sucursal": frozenset({Destino.ENCARGADOS_DE_SUCURSALES}),
}
_DESTINOS_DE_CUALQUIERA = frozenset({Destino.PERSONAS, Destino.USUARIOS_DE_LA_EMPRESA})

_PREFERENCIAS = text("SELECT evento, por_correo FROM abasto.preferencia_aviso WHERE usuario_id = app.usuario_actual()")
_GUARDAR = text(
    "INSERT INTO abasto.preferencia_aviso (usuario_id, evento, por_correo) VALUES (app.usuario_actual(), :evento, :activo) "
    "ON CONFLICT (usuario_id, evento) DO UPDATE SET por_correo = EXCLUDED.por_correo "
    "WHERE abasto.preferencia_aviso.por_correo IS DISTINCT FROM EXCLUDED.por_correo"
)


async def _eventos_de(solicitud: Request, identidad: ContextoSolicitud) -> list[str]:
    """Los eventos que la persona puede recibir con el rol que tiene en alguna de sus empresas (RF-PLAT-111.CA2)."""
    destinos: set[Destino] = {Destino.SUPER_ADMIN} if identidad.es_super_admin else set()
    for empresa in await leer_empresas(solicitud.app.state.motores.api, identidad):
        destinos |= _DESTINOS_DE_CUALQUIERA | _DESTINOS_POR_ROL.get(empresa.rol, frozenset())
    return [
        evento
        for evento, definicion in CATALOGO.items()
        if evento not in SOLO_BANDEJA and destinos.intersection(definicion.destinos)
    ]


async def _leer_preferencias(sesion: Any, eventos: list[str]) -> list[PreferenciaAviso]:
    guardadas = {str(f.evento): bool(f.por_correo) for f in await sesion.execute(_PREFERENCIAS)}
    return [
        PreferenciaAviso(
            evento=evento,
            por_correo=CATALOGO[evento].obligatorio or guardadas.get(evento, CATALOGO[evento].correo_por_defecto),
            es_obligatorio=CATALOGO[evento].obligatorio,
            por_defecto=CATALOGO[evento].correo_por_defecto,
        )
        for evento in eventos
    ]


@enrutador.get("/preferencias_aviso", response_model=list[PreferenciaAviso])
async def ver_preferencias(
    solicitud: Request, identidad: Annotated[ContextoSolicitud, Depends(contexto_de_usuario)]
) -> list[PreferenciaAviso]:
    """Qué avisos llegan también por correo a la persona."""
    eventos = await _eventos_de(solicitud, identidad)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        return await _leer_preferencias(sesion, eventos)


@enrutador.put("/preferencias_aviso", response_model=list[PreferenciaAviso])
async def cambiar_preferencias(
    solicitud: Request,
    identidad: Annotated[ContextoSolicitud, Depends(contexto_de_usuario)],
    datos: Annotated[list[CambiarPreferenciaAviso], Field(max_length=len(CATALOGO))],
) -> list[PreferenciaAviso]:
    """Prende o apaga el correo de cada evento. Un evento obligatorio o que no es de la persona responde 422 sin cambiar nada."""
    eventos = await _eventos_de(solicitud, identidad)
    campos = [
        CampoInvalido(
            campo=f"{indice}.evento",
            codigo=CodigoCampo.VALOR_NO_PERMITIDO,
            mensaje=MENSAJE_POR_CAMPO[CodigoCampo.VALOR_NO_PERMITIDO],
        )
        for indice, cambio in enumerate(datos)
        if cambio.evento not in eventos or CATALOGO[cambio.evento].obligatorio
    ]
    if campos:
        raise ErrorAbasto(CodigoError.VALIDACION, campos=campos)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        for cambio in datos:
            await sesion.execute(_GUARDAR, {"evento": cambio.evento, "activo": cambio.por_correo})
        return await _leer_preferencias(sesion, eventos)
