"""Rutas de sucursales (07 RF-API-008; 01 RF-PLAT-020 y RF-PLAT-022; Tarea 11 de B1).

No hay ruta `DELETE`: eliminar es `POST /{id}/eliminar` (T11-4) y marca `eliminado_en`. Aquí, y solo aquí, se comprueba el límite
`limite_sucursales` (07 RF-API-007.CA6). Todo lo que cambia sucursales toma primero el candado de la empresa (T11-3).
"""

from datetime import datetime
from typing import Annotated, Any, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import RowMapping, Select, Table, func, insert, select
from sqlalchemy import Text as TextoSql
from sqlalchemy import cast as convertir
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditoria
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion, contexto_de_empresa
from abasto_api.bd.adaptador import RolContexto
from abasto_api.controles import dependencias_de_empresa
from abasto_api.empresas.dependencias import alcance_del_encargado, sucursal_existente
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.sucursales import (
    ActualizarSucursal,
    CrearSucursal,
    RespuestaSucursales,
    SucursalEliminada,
    SucursalSalida,
)
from abasto_api.idempotencia import ClaveRegistrada, con_idempotencia
from abasto_api.modelos import Sucursal
from abasto_api.paginacion import (
    EspecificacionLista,
    aplicar,
    armar_pagina,
    consulta_total,
    filas_de_la_pagina,
    leer_parametros,
)
from abasto_api.permisos import Accion
from abasto_api.planes import ClaveFuncion, ClaveLimite, exigir_funcion, limite, uso, verificar_cupo
from abasto_api.respuestas import respuesta_creada
from abasto_api.revision_fila import RespuestaEditable, actualizar_con_revision, comprobar_revision, etag_de, exigir_if_match
from abasto_api.sucursales.red import exigir_bodega_central_disponible
from abasto_api.sucursales.servicio import (
    MENSAJE_CONFIRMAR_CODIGO,
    bloquear_empresa,
    comprobar_encargados,
    comprobar_pendientes,
    comprobar_que_queda_una_activa,
    comprobar_sin_datos,
    comprobar_unicidad,
    valores_auditados,
)

enrutador = APIRouter(prefix="/sucursales", tags=["sucursales"])

sucursal = cast(Table, Sucursal.__table__)

ESPECIFICACION_SUCURSALES = EspecificacionLista(
    campos_orden={"codigo": sucursal.c.codigo, "nombre": sucursal.c.nombre, "creado_en": sucursal.c.creado_en},
    orden_defecto="codigo",
    filtros={"activa": convertir(sucursal.c.activa, TextoSql)},
    rangos={},
    campos_q=[sucursal.c.codigo, sucursal.c.nombre],
    columna_id=sucursal.c.id,
)

_COLUMNAS = (
    sucursal.c.id,
    sucursal.c.codigo,
    sucursal.c.nombre,
    sucursal.c.rol,
    sucursal.c.vende_al_publico,
    sucursal.c.activa,
    sucursal.c.region_codigo,
    sucursal.c.creado_en,
    sucursal.c.revision,
)
_CAMPOS_EDITABLES = ("codigo", "nombre", "region_codigo", "vende_al_publico")

_control_crear = con_idempotencia(contexto_de_empresa)
_control_eliminar = con_idempotencia(contexto_de_empresa)


def _con_etag(salida: SucursalSalida, ubicacion: str) -> JSONResponse:
    """La sucursal recién creada: 201 con `Location` y el `ETag` de su revisión."""
    respuesta = respuesta_creada(salida, ubicacion)
    respuesta.headers["ETag"] = etag_de(salida.revision)
    return respuesta


def _consulta_de_sucursales(identidad: ContextoSolicitud) -> Select[Any]:
    """Las sucursales no eliminadas de la empresa; el Encargado solo ve las suyas (T11-10)."""
    consulta = select(*_COLUMNAS).where(sucursal.c.eliminado_en.is_(None))
    if identidad.contexto.rol is RolContexto.ENCARGADO_SUCURSAL:
        consulta = consulta.where(sucursal.c.id.in_(alcance_del_encargado(identidad)))
    return consulta


async def _bloquear_fila(sesion: AsyncSession, id_sucursal: UUID) -> RowMapping:
    fila = (
        (
            await sesion.execute(
                select(sucursal).where(sucursal.c.id == id_sucursal, sucursal.c.eliminado_en.is_(None)).with_for_update()
            )
        )
        .mappings()
        .first()
    )
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return fila


@enrutador.get("", response_model=RespuestaSucursales, dependencies=dependencias_de_empresa(Accion.SUCURSALES_VER))
async def listar(solicitud: Request) -> RespuestaSucursales:
    """Las sucursales de la empresa con el uso y el límite del plan (`null` para el Encargado, que no ve el plan)."""
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    parametros = leer_parametros(dict(solicitud.query_params), ESPECIFICACION_SUCURSALES, solicitud.app.state.claves)
    clave_hmac = solicitud.app.state.config.cursor_clave_hmac.get_secret_value().encode("utf-8")
    base = _consulta_de_sucursales(identidad)
    ve_el_plan = identidad.contexto.rol is not RolContexto.ENCARGADO_SUCURSAL
    async with abrir_transaccion(solicitud, identidad) as sesion:
        filas = (await sesion.execute(aplicar(base, parametros, ESPECIFICACION_SUCURSALES, clave_hmac))).all()
        total = (await sesion.execute(consulta_total(base, parametros, ESPECIFICACION_SUCURSALES))).scalar_one()
        en_uso = int(await uso(sesion, ClaveLimite.LIMITE_SUCURSALES)) if ve_el_plan else None
        tope_plan = await limite(sesion, ClaveLimite.LIMITE_SUCURSALES) if ve_el_plan else None
        tope = None if tope_plan is None else int(tope_plan)
    return RespuestaSucursales(
        datos=[SucursalSalida.model_validate(f._mapping) for f in filas_de_la_pagina(filas, parametros)],
        pagina=armar_pagina(filas, parametros, ESPECIFICACION_SUCURSALES, clave_hmac, int(total)),
        uso_sucursales=en_uso,
        limite_sucursales=tope,
    )


@enrutador.post(
    "",
    status_code=201,
    response_model=SucursalSalida,
    response_class=RespuestaEditable,
    dependencies=dependencias_de_empresa(Accion.SUCURSALES_GESTIONAR),
)
async def crear(
    solicitud: Request, _clave: Annotated[ClaveRegistrada, Depends(_control_crear)], cuerpo: CrearSucursal
) -> JSONResponse:
    """Crea una sucursal activa; el límite del plan cuenta las activas (RF-PLAT-020.CA2)."""
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await bloquear_empresa(sesion)
        await comprobar_unicidad(sesion, codigo=cuerpo.codigo, nombre=cuerpo.nombre, excepto_id=None)
        if cuerpo.rol == "bodega_central":
            await exigir_funcion(sesion, ClaveFuncion.RED_MULTISUCURSAL)
            await exigir_bodega_central_disponible(sesion)
        await verificar_cupo(sesion, ClaveLimite.LIMITE_SUCURSALES)
        nueva = (
            (
                await sesion.execute(
                    insert(sucursal)
                    .values(
                        empresa_id=identidad.contexto.empresa_id,
                        codigo=cuerpo.codigo,
                        nombre=cuerpo.nombre,
                        region_codigo=cuerpo.region_codigo,
                        vende_al_publico=cuerpo.vende_al_publico,
                        rol=cuerpo.rol,
                    )
                    .returning(*sucursal.c)
                )
            )
            .mappings()
            .one()
        )
        await registrar_auditoria(
            sesion, AccionAuditoria("sucursal.creada"), "sucursal", nueva["id"], None, valores_auditados(dict(nueva)), None
        )
    salida = SucursalSalida.model_validate(dict(nueva))
    return _con_etag(salida, f"/api/v1/sucursales/{salida.id}")


@enrutador.get(
    "/{id_sucursal}",
    status_code=200,
    response_model=SucursalSalida,
    response_class=RespuestaEditable,
    dependencies=dependencias_de_empresa(Accion.SUCURSALES_VER, existencia=sucursal_existente),
)
async def ver(id_sucursal: UUID, solicitud: Request) -> SucursalSalida:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    async with abrir_transaccion(solicitud, identidad) as sesion:
        fila = (await sesion.execute(_consulta_de_sucursales(identidad).where(sucursal.c.id == id_sucursal))).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return SucursalSalida.model_validate(fila._mapping)


@enrutador.patch(
    "/{id_sucursal}",
    status_code=200,
    response_model=SucursalSalida,
    response_class=RespuestaEditable,
    dependencies=dependencias_de_empresa(Accion.SUCURSALES_GESTIONAR, existencia=sucursal_existente),
)
async def actualizar(
    id_sucursal: UUID, solicitud: Request, revision: Annotated[int, Depends(exigir_if_match)], cuerpo: ActualizarSucursal
) -> SucursalSalida:
    """Cambia datos, activa o desactiva. Orden: revisión (412), unicidad, confirmación del código y estado (T11-5 y T11-6)."""
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await bloquear_empresa(sesion)
        fila = await _bloquear_fila(sesion, id_sucursal)
        comprobar_revision(fila["revision"], revision)
        cambios: dict[str, object] = {
            campo: getattr(cuerpo, campo)
            for campo in _CAMPOS_EDITABLES
            if campo in cuerpo.model_fields_set and getattr(cuerpo, campo) != fila[campo]
        }
        await comprobar_unicidad(
            sesion,
            codigo=cast(str | None, cambios.get("codigo")),
            nombre=cast(str | None, cambios.get("nombre")),
            excepto_id=id_sucursal,
        )
        if "codigo" in cambios and not cuerpo.confirmar_cambio_codigo:
            raise ErrorAbasto(
                CodigoError.CONFIRMACION_REQUERIDA,
                mensaje=MENSAJE_CONFIRMAR_CODIGO,
                detalle={"confirmacion": "cambio_codigo", "codigo_actual": fila["codigo"], "codigo_nuevo": cambios["codigo"]},
            )
        cambia_el_estado = cuerpo.activa is not None and cuerpo.activa != fila["activa"]
        if cambia_el_estado and cuerpo.activa is False:
            await comprobar_que_queda_una_activa(sesion, id_sucursal)
            await comprobar_encargados(sesion, id_sucursal)
            await comprobar_pendientes(sesion, id_sucursal)
        elif cambia_el_estado:
            await verificar_cupo(sesion, ClaveLimite.LIMITE_SUCURSALES)
        valores = {**cambios, "activa": cuerpo.activa} if cambia_el_estado else cambios
        if not valores:
            return SucursalSalida.model_validate(dict(fila))
        nueva = await actualizar_con_revision(sesion, sucursal, id_sucursal, revision, valores)
        if cambios:
            await registrar_auditoria(
                sesion,
                AccionAuditoria("sucursal.actualizada"),
                "sucursal",
                id_sucursal,
                {campo: fila[campo] for campo in cambios},
                {campo: nueva[campo] for campo in cambios},
                None,
            )
        if cambia_el_estado:
            accion = "sucursal.reactivada" if cuerpo.activa else "sucursal.desactivada"
            await registrar_auditoria(
                sesion,
                AccionAuditoria(accion),
                "sucursal",
                id_sucursal,
                {"activa": fila["activa"]},
                {"activa": nueva["activa"]},
                None,
            )
    return SucursalSalida.model_validate(dict(nueva))


@enrutador.post(
    "/{id_sucursal}/eliminar",
    status_code=200,
    response_model=SucursalEliminada,
    dependencies=dependencias_de_empresa(Accion.SUCURSALES_GESTIONAR, existencia=sucursal_existente),
)
async def eliminar(
    id_sucursal: UUID,
    solicitud: Request,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_control_eliminar)],
) -> SucursalEliminada:
    """Marca `eliminado_en` si la sucursal no tiene datos (RF-PLAT-022.CA7 y CA8); las filas de `membresia_sucursal` se dejan."""
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await bloquear_empresa(sesion)
        fila = await _bloquear_fila(sesion, id_sucursal)
        comprobar_revision(fila["revision"], revision)
        await comprobar_sin_datos(sesion, id_sucursal)
        if fila["activa"]:
            await comprobar_que_queda_una_activa(sesion, id_sucursal)
            await comprobar_encargados(sesion, id_sucursal)
        nueva = await actualizar_con_revision(sesion, sucursal, id_sucursal, revision, {"eliminado_en": func.now()})
        eliminada_en: datetime = nueva["eliminado_en"]
        await registrar_auditoria(
            sesion,
            AccionAuditoria("sucursal.eliminada"),
            "sucursal",
            id_sucursal,
            {"eliminado_en": None},
            {"eliminado_en": eliminada_en.isoformat()},
            {"codigo": fila["codigo"], "nombre": fila["nombre"]},
        )
    return SucursalEliminada(id=id_sucursal, eliminada_en=eliminada_en)
