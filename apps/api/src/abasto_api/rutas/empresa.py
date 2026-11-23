"""Rutas de los datos de la empresa (07 RF-API-008; 01 RF-PLAT-011; Tarea 11 de B1).

La empresa es la de la sesión; nunca sale de la ruta ni del cuerpo.
"""

from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import Table, select

from abasto_api.auditoria.acciones import Accion as AccionAuditoria
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion
from abasto_api.controles import dependencias_de_empresa
from abasto_api.empresas.datos import CAMPOS_EDITABLES_DE_EMPRESA, cambios_de_empresa, rut_o_error
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.empresa import ActualizarEmpresa, EmpresaSalida
from abasto_api.modelos import Empresa
from abasto_api.permisos import Accion
from abasto_api.revision_fila import RespuestaEditable, actualizar_con_revision, comprobar_revision, exigir_if_match

enrutador = APIRouter(prefix="/empresa", tags=["empresa"])

empresa = cast(Table, Empresa.__table__)


def _id_de_la_empresa(identidad: ContextoSolicitud) -> UUID:
    empresa_id = identidad.contexto.empresa_id
    if empresa_id is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return empresa_id


@enrutador.get(
    "",
    status_code=200,
    response_model=EmpresaSalida,
    response_class=RespuestaEditable,
    dependencies=dependencias_de_empresa(Accion.EMPRESA_VER),
)
async def ver(solicitud: Request) -> EmpresaSalida:
    """Los datos de la empresa de la sesión."""
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    async with abrir_transaccion(solicitud, identidad) as sesion:
        fila = (await sesion.execute(select(empresa).where(empresa.c.id == _id_de_la_empresa(identidad)))).mappings().first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return EmpresaSalida.model_validate(dict(fila))


@enrutador.patch(
    "",
    status_code=200,
    response_model=EmpresaSalida,
    response_class=RespuestaEditable,
    dependencies=dependencias_de_empresa(Accion.EMPRESA_EDITAR),
)
async def actualizar(
    solicitud: Request, revision: Annotated[int, Depends(exigir_if_match)], cuerpo: ActualizarEmpresa
) -> EmpresaSalida:
    """Cambia solo los campos que vienen (T11-8); sin cambios no escribe, no sube la revisión ni audita (T11-9)."""
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    empresa_id = _id_de_la_empresa(identidad)
    rut = rut_o_error(cuerpo.rut) if "rut" in cuerpo.model_fields_set and cuerpo.rut is not None else None
    async with abrir_transaccion(solicitud, identidad) as sesion:
        fila = (await sesion.execute(select(empresa).where(empresa.c.id == empresa_id).with_for_update())).mappings().first()
        if fila is None:
            raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
        comprobar_revision(fila["revision"], revision)
        cambios = cambios_de_empresa(dict(fila), cuerpo, rut)
        if not cambios:
            return EmpresaSalida.model_validate(dict(fila))
        nueva = await actualizar_con_revision(sesion, empresa, empresa_id, revision, cambios)
        await registrar_auditoria(
            sesion,
            AccionAuditoria("empresa.datos_actualizados"),
            "empresa",
            empresa_id,
            {campo: fila[campo] for campo in CAMPOS_EDITABLES_DE_EMPRESA},
            {campo: nueva[campo] for campo in CAMPOS_EDITABLES_DE_EMPRESA},
            None,
        )
    return EmpresaSalida.model_validate(dict(nueva))
