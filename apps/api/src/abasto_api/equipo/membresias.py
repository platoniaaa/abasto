"""Membresías: listar, cambiar rol o sucursales, desactivar y reactivar (01 RF-PLAT-033 y RF-PLAT-034; 07 RF-API-008; Tarea 12).

Ninguna membresía se borra (RF-PLAT-034.CA5): se desactiva. Toda operación que puede dejar a la empresa sin Administrador
(quitar el rol, desactivar) bloquea primero a todos los Administradores activos, por `id`, y después la fila objetivo (T12-10):
con `READ COMMITTED`, la segunda transacción relee las filas al obtener el bloqueo y ya ve al otro desactivado, y bloquear en el
mismo orden evita el abrazo mortal de dos desactivaciones cruzadas. El disparador diferido `app.exigir_administrador` queda de
respaldo.
"""

from typing import Any, cast
from uuid import UUID

from sqlalchemy import Label, Row, Select, Table, func, literal_column, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.equipo import mensajes
from abasto_api.equipo.reautenticacion import Reautenticacion
from abasto_api.equipo.sucursales import ROL_ENCARGADO, sucursales_activas, validar_sucursales
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.errores.base_datos import traducir_error_bd
from abasto_api.esquemas.equipo import CambiarMembresia, MembresiaSalida, UsuarioDeMembresia
from abasto_api.modelos import Membresia, Usuario
from abasto_api.paginacion import EspecificacionLista
from abasto_api.planes import ClaveLimite, verificar_cupo
from abasto_api.revision_fila import actualizar_con_revision, comprobar_revision

membresia = cast(Table, Membresia.__table__)
usuario = cast(Table, Usuario.__table__)

ROL_ADMINISTRADOR = "administrador"

ESPECIFICACION_MEMBRESIAS = EspecificacionLista(
    campos_orden={"creado_en": membresia.c.creado_en},
    orden_defecto="creado_en",
    filtros={"rol": membresia.c.rol, "estado": membresia.c.estado},
    rangos={},
    campos_q=[usuario.c.nombre, usuario.c.correo],
    columna_id=membresia.c.id,
)

_SUCURSALES_DE_LA_MEMBRESIA: Label[Any] = literal_column(
    "ARRAY(SELECT ms.sucursal_id FROM abasto.membresia_sucursal ms JOIN abasto.sucursal s ON s.id = ms.sucursal_id "
    "WHERE ms.membresia_id = abasto.membresia.id AND s.eliminado_en IS NULL ORDER BY s.codigo, s.id)"
).label("sucursal_ids")

_COLUMNAS = (
    membresia.c.id,
    membresia.c.usuario_id,
    usuario.c.nombre,
    usuario.c.correo,
    usuario.c.ultimo_acceso_en,
    membresia.c.rol,
    membresia.c.estado,
    _SUCURSALES_DE_LA_MEMBRESIA,
    membresia.c.desactivada_en,
    membresia.c.creado_en,
    membresia.c.revision,
)

_BLOQUEAR_ADMINISTRADORES = text(
    "SELECT id FROM abasto.membresia WHERE empresa_id = app.empresa_actual() AND rol = 'administrador' AND estado = 'activa' "
    "ORDER BY id FOR UPDATE"
)
_BLOQUEAR_FILA = text(
    "SELECT m.id, m.usuario_id, m.rol, m.estado, m.revision, u.eliminado_en IS NOT NULL AS cuenta_eliminada "
    "FROM abasto.membresia m JOIN abasto.usuario u ON u.id = m.usuario_id WHERE m.id = :id FOR UPDATE OF m"
)
_SUCURSALES_ACTUALES = text(
    "SELECT ms.sucursal_id FROM abasto.membresia_sucursal ms JOIN abasto.sucursal s ON s.id = ms.sucursal_id "
    "WHERE ms.membresia_id = :id AND s.eliminado_en IS NULL ORDER BY s.codigo, s.id"
)
_BORRAR_SUCURSALES = text("DELETE FROM abasto.membresia_sucursal WHERE membresia_id = :id")
_INSERTAR_SUCURSAL = text(
    "INSERT INTO abasto.membresia_sucursal (empresa_id, membresia_id, sucursal_id) "
    "VALUES (app.empresa_actual(), :membresia_id, :sucursal_id)"
)


def a_salida(fila: Row[Any]) -> MembresiaSalida:
    return MembresiaSalida(
        id=fila.id,
        usuario=UsuarioDeMembresia(
            id=fila.usuario_id, nombre=fila.nombre, correo=fila.correo, ultimo_acceso_en=fila.ultimo_acceso_en
        ),
        rol=fila.rol,
        estado=fila.estado,
        sucursal_ids=list(fila.sucursal_ids),
        desactivada_en=fila.desactivada_en,
        creado_en=fila.creado_en,
        revision=fila.revision,
    )


def consulta_de_membresias() -> Select[Any]:
    """Las membresías de la empresa del contexto con los datos de su persona y sus sucursales (por `codigo`)."""
    return select(*_COLUMNAS).select_from(membresia.join(usuario, usuario.c.id == membresia.c.usuario_id))


async def leer_membresia(sesion: AsyncSession, membresia_id: UUID) -> MembresiaSalida:
    """La membresía; 404 `NO_ENCONTRADO` si no existe en la empresa."""
    fila = (await sesion.execute(consulta_de_membresias().where(membresia.c.id == membresia_id))).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return a_salida(fila)


def traducir_ultimo_administrador(error: DBAPIError) -> ErrorAbasto | None:
    """El 409 `ULTIMO_ADMINISTRADOR` si `error` es el del disparador diferido `app.exigir_administrador`; si no, `None`."""
    traducido = traducir_error_bd(error)
    return traducido if traducido.codigo is CodigoError.ULTIMO_ADMINISTRADOR else None


async def _bloquear_administradores(sesion: AsyncSession) -> list[UUID]:
    """Bloquea, por `id`, a todos los Administradores activos de la empresa y devuelve sus membresías (T12-10)."""
    return [UUID(str(f[0])) for f in (await sesion.execute(_BLOQUEAR_ADMINISTRADORES)).all()]


async def _bloquear_fila(sesion: AsyncSession, membresia_id: UUID) -> Row[Any]:
    fila = (await sesion.execute(_BLOQUEAR_FILA, {"id": membresia_id})).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return fila


def _transicion_no_permitida(estado: str, accion: str) -> ErrorAbasto:
    return ErrorAbasto(
        CodigoError.TRANSICION_NO_PERMITIDA,
        mensaje=mensajes.TRANSICION_MEMBRESIA.format(estado=estado),
        detalle={"estado_actual": estado, "accion": accion},
    )


def _es_la_propia(sesion_usuario: UUID | None, fila: Row[Any]) -> bool:
    return sesion_usuario is not None and fila.usuario_id == sesion_usuario


async def _usuario_actual(sesion: AsyncSession) -> UUID | None:
    valor = (await sesion.execute(select(func.app.usuario_actual()))).scalar_one_or_none()
    return None if valor is None else UUID(str(valor))


async def _sucursales_actuales(sesion: AsyncSession, membresia_id: UUID) -> list[UUID]:
    return [UUID(str(f[0])) for f in (await sesion.execute(_SUCURSALES_ACTUALES, {"id": membresia_id})).all()]


async def cambiar_membresia(
    sesion: AsyncSession, membresia_id: UUID, revision: int, datos: CambiarMembresia, reautenticacion: Reautenticacion
) -> MembresiaSalida:
    """Cambia el rol, las sucursales o ambos. Rige desde la siguiente petición de esa persona (RF-PLAT-033.CA2).

    La reautenticación se exige si el rol cambia hacia o desde `administrador` (T12-3). Se puede cambiar una membresía
    `desactivada` para dejarla lista antes de reactivarla (T12-14).
    """
    administradores = await _bloquear_administradores(sesion)
    fila = await _bloquear_fila(sesion, membresia_id)
    rol_nuevo = datos.rol or fila.rol
    if (fila.rol == ROL_ADMINISTRADOR) != (rol_nuevo == ROL_ADMINISTRADOR):
        reautenticacion.exigir()
    comprobar_revision(fila.revision, revision)
    cambia_el_rol = rol_nuevo != fila.rol
    if cambia_el_rol and _es_la_propia(await _usuario_actual(sesion), fila):
        raise ErrorAbasto(CodigoError.ACCION_SOBRE_SI_MISMO, mensaje=mensajes.PROPIO_ROL)

    actuales = await _sucursales_actuales(sesion, membresia_id)
    if rol_nuevo == ROL_ENCARGADO:
        pedidas = datos.sucursal_ids if datos.sucursal_ids is not None else actuales
        nuevas = await validar_sucursales(sesion, rol_nuevo, pedidas)
    else:
        nuevas = await validar_sucursales(sesion, rol_nuevo, datos.sucursal_ids or [])
    if (
        cambia_el_rol
        and fila.rol == ROL_ADMINISTRADOR
        and fila.estado == "activa"
        and not [otra for otra in administradores if otra != fila.id]
    ):
        raise ErrorAbasto(CodigoError.ULTIMO_ADMINISTRADOR)

    await actualizar_con_revision(sesion, membresia, membresia_id, revision, {"rol": rol_nuevo})
    await sesion.execute(_BORRAR_SUCURSALES, {"id": membresia_id})
    for sucursal_id in nuevas:  # después del UPDATE: el disparador exige el rol de Encargado al insertar
        await sesion.execute(_INSERTAR_SUCURSAL, {"membresia_id": membresia_id, "sucursal_id": sucursal_id})

    # Solo un cambio de rol hacia o desde `administrador` pasó por `exigir()`, así que solo ese tiene `reautenticado_en` (T12-3).
    toca_administrador = cambia_el_rol and ROL_ADMINISTRADOR in (fila.rol, rol_nuevo)
    detalle = reautenticacion.detalle() if toca_administrador else None
    if cambia_el_rol:
        await registrar_auditoria(
            sesion, Accion.MEMBRESIA_ROL_CAMBIADO, "membresia", membresia_id, {"rol": fila.rol}, {"rol": rol_nuevo}, detalle
        )
    if set(nuevas) != set(actuales):
        await registrar_auditoria(
            sesion,
            Accion.MEMBRESIA_SUCURSALES_CAMBIADAS,
            "membresia",
            membresia_id,
            {"sucursal_ids": actuales},
            {"sucursal_ids": nuevas},
        )
    return await leer_membresia(sesion, membresia_id)


async def desactivar_membresia(sesion: AsyncSession, membresia_id: UUID, revision: int) -> MembresiaSalida:
    """Desactiva la membresía: la persona pierde el acceso desde su siguiente petición y el cupo se libera (RF-PLAT-034.CA1)."""
    administradores = await _bloquear_administradores(sesion)
    fila = await _bloquear_fila(sesion, membresia_id)
    comprobar_revision(fila.revision, revision)
    if _es_la_propia(await _usuario_actual(sesion), fila):
        raise ErrorAbasto(CodigoError.ACCION_SOBRE_SI_MISMO, mensaje=mensajes.DESACTIVARSE)
    if fila.estado != "activa":
        raise _transicion_no_permitida(fila.estado, "desactivar")
    if fila.rol == ROL_ADMINISTRADOR and not [otra for otra in administradores if otra != fila.id]:
        raise ErrorAbasto(CodigoError.ULTIMO_ADMINISTRADOR)
    await actualizar_con_revision(
        sesion, membresia, membresia_id, revision, {"estado": "desactivada", "desactivada_en": func.now()}
    )
    await registrar_auditoria(
        sesion, Accion.MEMBRESIA_DESACTIVADA, "membresia", membresia_id, {"estado": "activa"}, {"estado": "desactivada"}
    )
    return await leer_membresia(sesion, membresia_id)


async def activar_membresia(
    sesion: AsyncSession, membresia_id: UUID, revision: int, reautenticacion: Reautenticacion
) -> MembresiaSalida:
    """Reactiva una membresía `desactivada` si hay cupo (RF-PLAT-034.CA4). La de un Administrador pide reautenticación."""
    fila = await _bloquear_fila(sesion, membresia_id)
    if fila.rol == ROL_ADMINISTRADOR:
        reautenticacion.exigir()
    comprobar_revision(fila.revision, revision)
    if fila.estado != "desactivada":
        raise _transicion_no_permitida(fila.estado, "activar")
    if fila.cuenta_eliminada:
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje=mensajes.CUENTA_ELIMINADA)
    if fila.rol == ROL_ENCARGADO and not await sucursales_activas(sesion, await _sucursales_actuales(sesion, membresia_id)):
        raise ErrorAbasto(CodigoError.ENCARGADO_SIN_SUCURSAL)
    await verificar_cupo(sesion, ClaveLimite.LIMITE_USUARIOS, 1)
    await actualizar_con_revision(sesion, membresia, membresia_id, revision, {"estado": "activa", "desactivada_en": None})
    await registrar_auditoria(
        sesion,
        Accion.MEMBRESIA_REACTIVADA,
        "membresia",
        membresia_id,
        {"estado": "desactivada"},
        {"estado": "activa"},
        reautenticacion.detalle() if fila.rol == ROL_ADMINISTRADOR else None,
    )
    return await leer_membresia(sesion, membresia_id)
