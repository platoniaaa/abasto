"""Enrutador de prueba `/api/v1/pruebas_c6`: rutas mínimas que ejercen C6, la idempotencia y la revisión de filas (Tarea 9 de B1).

Solo existe en las pruebas. Sigue el orden de controles de 07 RF-API-007.CA1: contexto, permiso, existencia, `If-Match`,
`Idempotency-Key`, cuerpo, y dentro de la ruta la revisión (412), el estado de la entidad (409) y el límite del plan (409).
"""

from typing import Annotated, Any, cast
from uuid import UUID, uuid4

from fastapi import APIRouter, Body, Depends, Request
from sqlalchemy import Table, func, select, text

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion, contexto_de_empresa
from abasto_api.controles import dependencias_de_empresa
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada, ModeloSalida
from abasto_api.idempotencia import ClaveRegistrada, con_idempotencia
from abasto_api.modelos import Invitacion, Sucursal
from abasto_api.permisos import Accion
from abasto_api.planes import ClaveLimite, ResumenC6, resumen_c6, verificar_cupo
from abasto_api.revision_fila import (
    ModeloEditable,
    RespuestaEditable,
    actualizar_con_revision,
    comprobar_revision,
    exigir_if_match,
)

VECES: dict[str, int] = {}
"""Cuántas veces corrió `POST /contador` por cada `Idempotency-Key`; la prueba lo vacía antes de cada caso."""
FALLAS: dict[str, int] = {}
"""Cuántas veces corrió `POST /contador_que_falla` por cada `Idempotency-Key`."""

_INSERTAR_INVITACION = text(
    "INSERT INTO abasto.invitacion (empresa_id, correo, rol, vence_en, token_hash, invitada_por) "
    "VALUES (app.empresa_actual(), :correo, 'comprador', now() + interval '7 days', :token_hash, app.usuario_actual()) "
    "RETURNING id, correo, estado, revision"
)


def reiniciar() -> None:
    """Vacía los contadores en memoria."""
    VECES.clear()
    FALLAS.clear()


class CuerpoInvitacion(ModeloEntrada):
    correo: str


class CuerpoSucursal(ModeloEntrada):
    nombre: str


class InvitacionPrueba(ModeloEditable):
    id: UUID
    correo: str
    estado: str


class SucursalPrueba(ModeloEditable):
    id: UUID
    nombre: str


class EstadoC6(ModeloSalida):
    plan_codigo: str
    funciones: dict[str, bool]
    limites: dict[str, int | float | str]
    uso: dict[str, int | float | str] | None


class Veces(ModeloSalida):
    veces: int


def _estado(resumen: ResumenC6) -> EstadoC6:
    def numeros(valores: Any) -> dict[str, int | float | str]:
        return {str(clave): (valor if isinstance(valor, int) else str(valor)) for clave, valor in valores.items()}

    return EstadoC6(
        plan_codigo=resumen.plan_codigo,
        funciones={str(clave): valor for clave, valor in resumen.funciones.items()},
        limites=numeros(resumen.limites),
        uso=None if resumen.uso is None else numeros(resumen.uso),
    )


async def _existe_invitacion(invitacion_id: UUID, solicitud: Request) -> None:
    contexto: ContextoSolicitud = solicitud.state.contexto_solicitud
    async with abrir_transaccion(solicitud, contexto) as sesion:
        fila = (await sesion.execute(select(Invitacion.id).where(Invitacion.id == invitacion_id))).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)


async def _existe_sucursal(sucursal_id: UUID, solicitud: Request) -> None:
    contexto: ContextoSolicitud = solicitud.state.contexto_solicitud
    async with abrir_transaccion(solicitud, contexto) as sesion:
        fila = (await sesion.execute(select(Sucursal.id).where(Sucursal.id == sucursal_id))).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)


enrutador_de_prueba = APIRouter(prefix="/api/v1/pruebas_c6")

_control_invitar = con_idempotencia(contexto_de_empresa)
_control_revocar = con_idempotencia(contexto_de_empresa)
_control_contador = con_idempotencia(contexto_de_empresa)
_control_falla = con_idempotencia(contexto_de_empresa)


@enrutador_de_prueba.get("/estado", response_model=EstadoC6, dependencies=dependencias_de_empresa(Accion.SUCURSALES_VER))
async def estado(solicitud: Request) -> EstadoC6:
    async with abrir_transaccion(solicitud, solicitud.state.contexto_solicitud) as sesion:
        return _estado(await resumen_c6(sesion))


@enrutador_de_prueba.post(
    "/invitaciones",
    status_code=201,
    response_model=InvitacionPrueba,
    response_class=RespuestaEditable,
    dependencies=dependencias_de_empresa(Accion.USUARIOS_GESTIONAR),
)
async def invitar(
    cuerpo: CuerpoInvitacion, solicitud: Request, registrada: Annotated[ClaveRegistrada, Depends(_control_invitar)]
) -> InvitacionPrueba:
    async with abrir_transaccion(solicitud, solicitud.state.contexto_solicitud) as sesion:
        await verificar_cupo(sesion, ClaveLimite.LIMITE_USUARIOS, 1)
        fila = (
            await sesion.execute(_INSERTAR_INVITACION, {"correo": cuerpo.correo, "token_hash": uuid4().hex + uuid4().hex})
        ).one()
    return InvitacionPrueba(id=fila[0], correo=fila[1], estado=fila[2], revision=fila[3])


@enrutador_de_prueba.post(
    "/invitaciones/{invitacion_id}/revocar",
    response_model=InvitacionPrueba,
    response_class=RespuestaEditable,
    dependencies=dependencias_de_empresa(Accion.USUARIOS_GESTIONAR, existencia=_existe_invitacion),
)
async def revocar(
    invitacion_id: UUID,
    solicitud: Request,
    revision: Annotated[int, Depends(exigir_if_match)],
    registrada: Annotated[ClaveRegistrada, Depends(_control_revocar)],
) -> InvitacionPrueba:
    async with abrir_transaccion(solicitud, solicitud.state.contexto_solicitud) as sesion:
        actual = (
            await sesion.execute(select(Invitacion.revision, Invitacion.estado).where(Invitacion.id == invitacion_id))
        ).one()
        comprobar_revision(actual.revision, revision)
        if actual.estado != "pendiente":
            raise ErrorAbasto(
                CodigoError.TRANSICION_NO_PERMITIDA,
                mensaje="Esta invitación ya no está pendiente.",
                detalle={"estado_actual": actual.estado, "accion": "revocar"},
            )
        fila = await actualizar_con_revision(
            sesion, cast(Table, Invitacion.__table__), invitacion_id, revision, {"estado": "revocada", "revocada_en": func.now()}
        )
    return InvitacionPrueba(id=fila["id"], correo=fila["correo"], estado=fila["estado"], revision=fila["revision"])


@enrutador_de_prueba.patch(
    "/sucursales/{sucursal_id}",
    response_model=SucursalPrueba,
    response_class=RespuestaEditable,
    dependencies=dependencias_de_empresa(Accion.SUCURSALES_GESTIONAR, existencia=_existe_sucursal),
)
async def renombrar_sucursal(
    sucursal_id: UUID, cuerpo: CuerpoSucursal, solicitud: Request, revision: Annotated[int, Depends(exigir_if_match)]
) -> SucursalPrueba:
    async with abrir_transaccion(solicitud, solicitud.state.contexto_solicitud) as sesion:
        fila = await actualizar_con_revision(
            sesion, cast(Table, Sucursal.__table__), sucursal_id, revision, {"nombre": cuerpo.nombre}
        )
    return SucursalPrueba(id=fila["id"], nombre=fila["nombre"], revision=fila["revision"])


@enrutador_de_prueba.post(
    "/contador", status_code=201, response_model=Veces, dependencies=dependencias_de_empresa(Accion.USUARIOS_GESTIONAR)
)
async def contador(
    solicitud: Request,
    registrada: Annotated[ClaveRegistrada, Depends(_control_contador)],
    cuerpo: Annotated[dict[str, Any] | None, Body()] = None,
) -> Veces:
    clave = solicitud.headers["Idempotency-Key"]
    VECES[clave] = VECES.get(clave, 0) + 1
    return Veces(veces=VECES[clave])


@enrutador_de_prueba.post(
    "/contador_que_falla", status_code=201, response_model=Veces, dependencies=dependencias_de_empresa(Accion.USUARIOS_GESTIONAR)
)
async def contador_que_falla(
    solicitud: Request,
    registrada: Annotated[ClaveRegistrada, Depends(_control_falla)],
    cuerpo: Annotated[dict[str, Any] | None, Body()] = None,
) -> Veces:
    clave = solicitud.headers["Idempotency-Key"]
    FALLAS[clave] = FALLAS.get(clave, 0) + 1
    if FALLAS[clave] == 1:
        raise RuntimeError("falla de prueba")
    return Veces(veces=FALLAS[clave])
