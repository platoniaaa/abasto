"""`POST /api/v1/registro`: la persona crea su empresa en el plan Gratis (07 RF-API-008.CA2; 01 RF-PLAT-010; Tarea 10 de B1)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion, contexto_de_usuario
from abasto_api.empresas.crear import DatosEmpresaNueva, crear_empresa
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.cuentas import DatosRegistro, EmpresaRegistrada
from abasto_api.idempotencia import ClaveRegistrada, con_idempotencia
from abasto_api.permisos import Accion
from abasto_api.respuestas import respuesta_creada
from abasto_api.revision_fila import RespuestaEditable, etag_de
from abasto_api.trabajos.correos_ciclo import avisar_evento

enrutador = APIRouter(tags=["registro"])

UBICACION_EMPRESA = "/api/v1/empresa"

_LEER = text(
    "SELECT id, nombre_fantasia, razon_social, rut, rubro, sistema_ventas, estado, origen_alta, creado_en, revision "
    "FROM abasto.empresa WHERE id = :id"
)


async def exigir_que_no_sea_super_admin(solicitud: Request) -> None:
    """403 `SIN_PERMISO` si la cuenta es de super-admin: no crea empresas por el registro (01 RF-PLAT-010.CA1)."""
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    if identidad.es_super_admin:
        raise ErrorAbasto(
            CodigoError.SIN_PERMISO,
            mensaje="Una cuenta de super-admin no crea empresas desde el registro.",
            detalle={"accion": Accion.CUENTA_PROPIA.value},
        )


@enrutador.post(
    "/registro",
    status_code=201,
    response_model=EmpresaRegistrada,
    response_class=RespuestaEditable,
    dependencies=[Depends(contexto_de_usuario), Depends(exigir_que_no_sea_super_admin)],
)
async def registrar(
    solicitud: Request,
    identidad: Annotated[ContextoSolicitud, Depends(contexto_de_usuario)],
    _clave: Annotated[ClaveRegistrada, Depends(con_idempotencia(contexto_de_usuario))],
    datos: DatosRegistro,
) -> JSONResponse:
    """Crea la empresa, su plan Gratis, su sucursal principal y la membresía de Administrador de quien se registra."""
    async with abrir_transaccion(solicitud, identidad) as sesion:
        nueva = await crear_empresa(sesion, DatosEmpresaNueva(datos.nombre_fantasia, "autoservicio", identidad.usuario_id))
        fila = (await sesion.execute(_LEER, {"id": nueva.id})).one()
    empresa = EmpresaRegistrada.model_validate(fila)
    await avisar_evento(
        getattr(solicitud.app.state, "cola", None),
        "prueba_iniciada",
        empresa_id=nueva.id,
        referencia_id=nueva.id,
        usuario_id=identidad.usuario_id,
    )
    respuesta = respuesta_creada(empresa, UBICACION_EMPRESA)
    respuesta.headers["ETag"] = etag_de(empresa.revision)
    return respuesta
