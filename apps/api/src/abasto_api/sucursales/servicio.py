"""Reglas de las sucursales: candado, unicidad, última activa, Encargados, pendientes y datos (01 RF-PLAT-020 y RF-PLAT-022).

Cada función corre dentro de la `sesion_de_empresa` de la ruta y no confirma. Crear, editar y eliminar toman primero
`bloquear_empresa`; el orden de candados es siempre empresa y después `plan_asignado` (que toma `verificar_cupo`), así que no
hay ciclos con las invitaciones.
"""

from collections.abc import Mapping
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.sucursales import comprobaciones

CAMPOS_AUDITADOS_DE_SUCURSAL = ("codigo", "nombre", "rol", "vende_al_publico", "activa", "region_codigo")

MENSAJE_CODIGO_REPETIDO = "Ya hay una sucursal con ese código."
MENSAJE_NOMBRE_REPETIDO = "Ya hay una sucursal con ese nombre."
MENSAJE_CONFIRMAR_CODIGO = (
    "Desde ahora tus archivos tienen que usar el código nuevo para esta sucursal. Lo que ya cargaste se mantiene."
)
MENSAJE_SUCURSAL_UNICA = "Tu empresa necesita al menos una sucursal activa."
MENSAJE_SUCURSAL_CON_DATOS = "Esta sucursal tiene datos: puedes desactivarla."

_BLOQUEAR_EMPRESA = text("SELECT id FROM abasto.empresa WHERE id = app.empresa_actual() FOR UPDATE")
_NO_ELIMINADAS = text("SELECT id, codigo, nombre FROM abasto.sucursal WHERE eliminado_en IS NULL")
_OTRAS_ACTIVAS = text("SELECT count(*) FROM abasto.sucursal WHERE activa AND eliminado_en IS NULL AND id <> :id")
_ENCARGADOS_SIN_OTRA = text(
    "SELECT coalesce(u.nombre, u.correo) AS nombre FROM abasto.membresia m "
    "JOIN abasto.usuario u ON u.id = m.usuario_id "
    "JOIN abasto.membresia_sucursal ms ON ms.membresia_id = m.id AND ms.sucursal_id = :id "
    "WHERE m.rol = 'encargado_sucursal' AND m.estado = 'activa' AND NOT EXISTS ("
    "SELECT 1 FROM abasto.membresia_sucursal otra JOIN abasto.sucursal s ON s.id = otra.sucursal_id "
    "WHERE otra.membresia_id = m.id AND otra.sucursal_id <> :id AND s.activa AND s.eliminado_en IS NULL) "
    "ORDER BY nombre"
)


async def bloquear_empresa(sesion: AsyncSession) -> None:
    """Toma el candado de la fila de `empresa`: serializa las altas, ediciones y eliminaciones de sucursales (T11-3)."""
    await sesion.execute(_BLOQUEAR_EMPRESA)


async def comprobar_unicidad(sesion: AsyncSession, *, codigo: str | None, nombre: str | None, excepto_id: UUID | None) -> None:
    """409 `CONFLICTO_UNICIDAD` si otra sucursal no eliminada (activa o no) tiene el mismo código o nombre sin distinguir
    mayúsculas (`casefold`). Solo mira lo que viene; el código se revisa antes que el nombre (T11-3)."""
    existentes = (await sesion.execute(_NO_ELIMINADAS)).all()
    otras = [fila for fila in existentes if fila.id != excepto_id]
    if codigo is not None and any(fila.codigo.casefold() == codigo.casefold() for fila in otras):
        raise ErrorAbasto(
            CodigoError.CONFLICTO_UNICIDAD, mensaje=MENSAJE_CODIGO_REPETIDO, detalle={"restriccion": "sucursal_codigo"}
        )
    if nombre is not None and any(fila.nombre.casefold() == nombre.casefold() for fila in otras):
        raise ErrorAbasto(
            CodigoError.CONFLICTO_UNICIDAD, mensaje=MENSAJE_NOMBRE_REPETIDO, detalle={"restriccion": "sucursal_nombre"}
        )


async def comprobar_que_queda_una_activa(sesion: AsyncSession, sucursal_id: UUID) -> None:
    """409 `SUCURSAL_UNICA` si no hay otra sucursal activa y no eliminada distinta de `sucursal_id`."""
    otras = (await sesion.execute(_OTRAS_ACTIVAS, {"id": sucursal_id})).scalar_one()
    if int(otras) == 0:
        raise ErrorAbasto(CodigoError.SUCURSAL_UNICA, mensaje=MENSAJE_SUCURSAL_UNICA)


async def comprobar_encargados(sesion: AsyncSession, sucursal_id: UUID) -> None:
    """422 `ENCARGADO_SIN_SUCURSAL` si algún Encargado activo se quedaría sin ninguna otra sucursal activa."""
    nombres = [str(fila[0]) for fila in (await sesion.execute(_ENCARGADOS_SIN_OTRA, {"id": sucursal_id})).all()]
    if nombres:
        raise ErrorAbasto(CodigoError.ENCARGADO_SIN_SUCURSAL, mensaje=f"Antes asigna otra sucursal a: {', '.join(nombres)}.")


async def comprobar_pendientes(sesion: AsyncSession, sucursal_id: UUID) -> None:
    """409 `SUCURSAL_CON_PENDIENTES` si algún registro de pendientes dice que hay documentos por recibir o cerrar."""
    unidos: dict[str, list[str]] = {}
    for comprobar in list(comprobaciones.COMPROBACIONES_DE_PENDIENTES.values()):
        for clave, documentos in (await comprobar(sesion, sucursal_id)).items():
            if documentos:
                unidos.setdefault(clave, []).extend(documentos)
    if unidos:
        lista = ", ".join(documento for documentos in unidos.values() for documento in documentos)
        raise ErrorAbasto(
            CodigoError.SUCURSAL_CON_PENDIENTES,
            mensaje=(
                f"Esta sucursal tiene documentos pendientes: {lista}. Recíbelos o ciérralos antes de desactivar la sucursal."
            ),
            detalle=unidos,
        )


async def comprobar_sin_datos(sesion: AsyncSession, sucursal_id: UUID) -> None:
    """409 `SUCURSAL_CON_DATOS` si alguna tabla registrada tiene datos de la sucursal."""
    for comprobar in list(comprobaciones.COMPROBACIONES_DE_DATOS.values()):
        if await comprobar(sesion, sucursal_id):
            raise ErrorAbasto(CodigoError.SUCURSAL_CON_DATOS, mensaje=MENSAJE_SUCURSAL_CON_DATOS)


def valores_auditados(fila: Mapping[str, object]) -> dict[str, object]:
    """Los campos de `CAMPOS_AUDITADOS_DE_SUCURSAL` de una fila de sucursal."""
    return {campo: fila[campo] for campo in CAMPOS_AUDITADOS_DE_SUCURSAL}
