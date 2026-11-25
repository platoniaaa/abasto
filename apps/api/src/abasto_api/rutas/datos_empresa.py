"""Descargar los datos de la empresa y pedir o cancelar su borrado (06 RF-SEG-032; 01 RF-PLAT-081, RF-PLAT-082 y RF-ADM-021).

Las de la empresa son del Administrador y, salvo pedir el borrado, también valen con la empresa `por_eliminar` (07
RF-API-002.CA6). Ver, cancelar y exportar no exigen los términos al día (CA5).
Todas las que escriben o descargan exigen reautenticación (06 RF-SEG-012.CA1). Las del panel son del super-admin.
"""

import asyncio
from collections.abc import Mapping
from datetime import datetime
from typing import Annotated, Any, Final, Literal, Self
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import Field, model_validator
from starlette.types import Receive, Scope, Send

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.autenticacion.contexto import (
    ContextoSolicitud,
    EstadoEmpresa,
    abrir_transaccion,
    contexto_de_empresa,
    contexto_de_empresa_admitiendo,
    contexto_de_plataforma,
)
from abasto_api.autenticacion.reautenticacion import detalle_reautenticacion
from abasto_api.autenticacion.tasa import exigir_tasa
from abasto_api.controles import dependencias_de_empresa, dependencias_de_plataforma
from abasto_api.empresas import eliminacion
from abasto_api.empresas.exportacion import TIEMPO_DESCARGA, ExportacionLista, exigir_permiso_vigente, exportar_empresa
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.esquemas.tipos import Instante
from abasto_api.idempotencia import ClaveRegistrada, con_idempotencia
from abasto_api.ip_cliente import ip_del_cliente
from abasto_api.permisos import Accion
from abasto_api.privacidad import contiene_correo
from abasto_api.registros import obtener_registrador
from abasto_api.revision_fila import ModeloEditable, RespuestaEditable, exigir_if_match
from abasto_api.trabajos.correos_ciclo import avisar_evento

enrutador = APIRouter(prefix="/empresa", tags=["empresa"])
enrutador_panel = APIRouter(prefix="/plataforma", tags=["plataforma"])

POR_ELIMINAR: Final[Mapping[EstadoEmpresa, frozenset[str]]] = {"por_eliminar": frozenset({"administrador"})}

_idem = con_idempotencia(contexto_de_empresa)
_idem_por_eliminar = con_idempotencia(contexto_de_empresa_admitiendo(POR_ELIMINAR, terminos_pendientes=True))
_idem_panel = con_idempotencia(contexto_de_plataforma)

_Nombre = Annotated[str, Field(min_length=1, max_length=80)]


class EliminacionSalida(ModeloEditable):
    """El borrado de la empresa: su estado, los plazos y, si está programado, cuándo."""

    id: UUID
    nombre_fantasia: str
    estado: Literal["activa", "suspendida", "por_eliminar"]
    eliminacion_pedida_en: Instante | None
    eliminacion_programada_en: Instante | None
    gracia_dias: int
    respaldo_dias: int
    fecha_si_se_pide_ahora: Instante
    puede_cancelar: bool
    """Falso si el plazo ya venció o si la empresa estaba suspendida (esa la cancela solo el equipo de Abasto)."""


class SolicitarEliminacion(ModeloEntrada):
    confirmacion_nombre: _Nombre


class SolicitarEliminacionPanel(ModeloEntrada):
    confirmacion_nombre: _Nombre
    motivo: Annotated[str, Field(min_length=3, max_length=300)]
    referencia_pedido_escrito: Annotated[str, Field(pattern=r"^PED-[0-9]{8}-[0-9]{2,4}$")]
    """Código sin nombres (PED-AAAAMMDD-NN) del pedido archivado: es lo único que se conserva después del borrado."""

    @model_validator(mode="after")
    def _sin_correos(self) -> Self:
        if contiene_correo(self.motivo):
            raise ValueError("La auditoría no guarda correos: di quién y cuándo lo pidió, sin la dirección.")
        return self


class DescargaAcotada(StreamingResponse):
    """La descarga del ZIP, con un tope de tiempo: un cliente que no lee no retiene el archivo ni el lugar de su empresa."""

    def __init__(self, lista: ExportacionLista, maximo_segundos: float = TIEMPO_DESCARGA) -> None:
        self._lista = lista
        self._maximo_segundos = maximo_segundos
        super().__init__(
            lista.trozos(),
            media_type="application/zip",
            headers={
                "Content-Disposition": f'attachment; filename="{lista.nombre}"',
                "Content-Length": str(lista.tamano),
                "Cache-Control": "no-store",
            },
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            async with asyncio.timeout(self._maximo_segundos):
                await super().__call__(scope, receive, send)
        except TimeoutError:
            # La respuesta ya empezó: el servidor corta la conexión y el navegador ve la descarga incompleta.
            obtener_registrador("api").warning("descarga de datos de empresa cortada por lenta")
        finally:
            self._lista.cerrar()


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


def _empresa_de(identidad: ContextoSolicitud) -> UUID:
    if identidad.contexto.empresa_id is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return identidad.contexto.empresa_id


def _reautenticacion(solicitud: Request) -> dict[str, Any]:
    en: datetime = solicitud.state.reautenticado_en
    return dict(detalle_reautenticacion(en))


async def _salida(solicitud: Request, empresa_id: UUID) -> EliminacionSalida:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        fila = await eliminacion.leer(sesion, empresa_id)
    cancelable = fila["estado"] == "por_eliminar" and not fila["plazo_vencido"]
    if not _identidad(solicitud).contexto.es_plataforma:
        cancelable = cancelable and fila["estado_antes_de_eliminar"] == "activa"
    return EliminacionSalida.model_validate({**fila, "puede_cancelar": cancelable})


async def _despues(
    solicitud: Request, empresa_id: UUID, evento: Literal["borrado_programado", "borrado_cancelado"]
) -> EliminacionSalida:
    """Tras confirmar: la alerta y los accesos, el correo a los Administradores (por la cola, con reintentos) y la salida."""
    await eliminacion.ajustar_sin_fallar(solicitud.app.state.motores.api, empresa_id, _identidad(solicitud).contexto.solicitud_id)
    cola = getattr(solicitud.app.state, "cola", None)
    await avisar_evento(cola, evento, empresa_id=empresa_id, referencia_id=empresa_id)
    return await _salida(solicitud, empresa_id)


@enrutador.get(
    "/eliminacion",
    status_code=200,
    response_model=EliminacionSalida,
    response_class=RespuestaEditable,
    dependencies=dependencias_de_empresa(Accion.EMPRESA_BORRADO_CANCELAR, admitir=POR_ELIMINAR, terminos_pendientes=True),
)
async def ver(solicitud: Request) -> EliminacionSalida:
    """El borrado programado, o cuándo ocurriría si se pidiera ahora (01 RF-PLAT-081.CA1 y 082.CA1)."""
    return await _salida(solicitud, _empresa_de(_identidad(solicitud)))


@enrutador.post(
    "/solicitar_eliminacion",
    status_code=200,
    response_model=EliminacionSalida,
    response_class=RespuestaEditable,
    dependencies=dependencias_de_empresa(Accion.EMPRESA_BORRADO_PEDIR, reautenticar=True),
)
async def solicitar(
    solicitud: Request,
    cuerpo: SolicitarEliminacion,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem)],
) -> EliminacionSalida:
    """01 RF-PLAT-081.CA2: programa el borrado con el nombre escrito exactamente."""
    identidad = _identidad(solicitud)
    empresa_id = _empresa_de(identidad)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await eliminacion.programar(
            sesion,
            empresa_id,
            cuerpo.confirmacion_nombre,
            revision,
            tipo="administrador",
            detalle=_reautenticacion(solicitud),
        )
    return await _despues(solicitud, empresa_id, "borrado_programado")


@enrutador.post(
    "/cancelar_eliminacion",
    status_code=200,
    response_model=EliminacionSalida,
    response_class=RespuestaEditable,
    dependencies=dependencias_de_empresa(
        Accion.EMPRESA_BORRADO_CANCELAR, admitir=POR_ELIMINAR, terminos_pendientes=True, reautenticar=True
    ),
)
async def cancelar(
    solicitud: Request,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem_por_eliminar)],
) -> EliminacionSalida:
    """01 RF-PLAT-082.CA2: dentro del plazo, la empresa vuelve a como estaba."""
    identidad = _identidad(solicitud)
    empresa_id = _empresa_de(identidad)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await eliminacion.cancelar(sesion, empresa_id, revision, _reautenticacion(solicitud))
    return await _despues(solicitud, empresa_id, "borrado_cancelado")


@enrutador.post(
    "/exportar",
    status_code=200,
    response_class=StreamingResponse,
    responses={200: {"content": {"application/zip": {}}, "description": "ZIP con un CSV por tabla"}},
    dependencies=[
        *dependencias_de_empresa(Accion.EMPRESA_EXPORTAR, admitir=POR_ELIMINAR, terminos_pendientes=True, reautenticar=True),
        Depends(exigir_tasa("tasa_exportaciones_por_hora")),
    ],
)
async def exportar(solicitud: Request) -> StreamingResponse:
    """06 RF-SEG-032: todos los datos de la empresa de la sesión, en un ZIP. Queda `exportacion.generada` antes de entregarlo."""
    identidad = _identidad(solicitud)
    empresa_id = _empresa_de(identidad)
    lista = await exportar_empresa(solicitud.app.state.motores.api, identidad.contexto, identidad.sid)
    try:
        async with abrir_transaccion(solicitud, identidad) as sesion:
            await exigir_permiso_vigente(sesion, identidad.sid)  # armarla pudo tardar minutos
            await registrar_auditoria(
                sesion,
                AccionAuditada.EXPORTACION_GENERADA,
                "empresa",
                empresa_id,
                None,
                None,
                {"tipo": "empresa_completa", "filas": lista.filas, "bytes": lista.tamano} | _reautenticacion(solicitud),
                ip_origen=ip_del_cliente(solicitud),
            )
        return DescargaAcotada(lista)
    except BaseException:
        lista.cerrar()
        raise


@enrutador_panel.get(
    "/empresas/{empresa_id}/eliminacion",
    status_code=200,
    response_model=EliminacionSalida,
    response_class=RespuestaEditable,
    dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_EMPRESAS_VER),
)
async def ver_desde_el_panel(solicitud: Request, empresa_id: UUID) -> EliminacionSalida:
    return await _salida(solicitud, empresa_id)


@enrutador_panel.post(
    "/empresas/{empresa_id}/solicitar_eliminacion",
    status_code=200,
    response_model=EliminacionSalida,
    response_class=RespuestaEditable,
    dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_BORRADO_PROGRAMAR, reautenticar=True),
)
async def solicitar_desde_el_panel(
    solicitud: Request,
    empresa_id: UUID,
    cuerpo: SolicitarEliminacionPanel,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem_panel)],
) -> EliminacionSalida:
    """01 RF-ADM-021: a pedido escrito, con su motivo y la referencia del pedido en la auditoría."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await eliminacion.programar(
            sesion,
            empresa_id,
            cuerpo.confirmacion_nombre,
            revision,
            tipo="super_admin",
            detalle={"motivo": cuerpo.motivo, "referencia_pedido_escrito": cuerpo.referencia_pedido_escrito}
            | _reautenticacion(solicitud),
        )
    return await _despues(solicitud, empresa_id, "borrado_programado")


@enrutador_panel.post(
    "/empresas/{empresa_id}/cancelar_eliminacion",
    status_code=200,
    response_model=EliminacionSalida,
    response_class=RespuestaEditable,
    dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_BORRADO_PROGRAMAR, reautenticar=True),
)
async def cancelar_desde_el_panel(
    solicitud: Request,
    empresa_id: UUID,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_idem_panel)],
) -> EliminacionSalida:
    """01 RF-PLAT-082.CA2 y CA3: si estaba suspendida, vuelve suspendida."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await eliminacion.cancelar(sesion, empresa_id, revision, _reautenticacion(solicitud))
    return await _despues(solicitud, empresa_id, "borrado_cancelado")
