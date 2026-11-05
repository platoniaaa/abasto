"""A quiénes llega un aviso: los destinos de 00 §10.3 convertidos en personas (01 RF-PLAT-113; Tarea 7b de B1).

Se resuelve dentro de la transacción de la empresa, con el contexto que ya trae la sesión: la RLS decide qué filas se ven. El
super-admin no es miembro de la empresa y su fila de `usuario` solo se ve en contexto de plataforma, así que se lee aparte (T7-j).
"""

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import TextClause, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from abasto_api.avisos.catalogo import Destino, DestinoNoDisponible, EventoAviso
from abasto_api.bd.adaptador import sesion_de_plataforma
from abasto_api.solicitud import solicitud_o_nueva
from abasto_api.trabajos.contexto import contexto_de_plataforma_de_trabajo

if TYPE_CHECKING:
    from abasto_api.avisos.emision import ContenidoEvento

ROL_ADMINISTRADOR = "administrador"
ROL_COMPRADOR = "comprador"
ROL_ENCARGADO = "encargado_sucursal"

_MIEMBROS = """
    SELECT m.usuario_id, m.rol
      FROM abasto.membresia m
      JOIN abasto.usuario u ON u.id = m.usuario_id AND u.eliminado_en IS NULL
     WHERE m.empresa_id = :empresa_id AND m.estado = 'activa'
"""
_ADMINISTRADORES = text(_MIEMBROS + " AND m.rol = 'administrador'")
_COMPRADORES = text(_MIEMBROS + " AND m.rol = 'comprador'")
_TODOS = text(_MIEMBROS)
_PERSONAS = text(_MIEMBROS + " AND m.usuario_id = ANY (CAST(:personas AS uuid[]))")
_ENCARGADOS = text(
    _MIEMBROS
    + """
       AND m.rol = 'encargado_sucursal'
       AND EXISTS (SELECT 1 FROM abasto.membresia_sucursal ms
                    WHERE ms.empresa_id = m.empresa_id AND ms.membresia_id = m.id
                      AND ms.sucursal_id = ANY (CAST(:sucursales AS uuid[])))
    """
)
_ESTADO_EMPRESA = text("SELECT estado FROM abasto.empresa WHERE id = :empresa_id")
_USUARIO_ACTUAL = text("SELECT app.usuario_actual()")
_SUPER_ADMINS = text("SELECT id FROM abasto.usuario WHERE es_super_admin AND eliminado_en IS NULL ORDER BY id")


async def listar_super_admins(motor: AsyncEngine) -> list[UUID]:
    """Los ids de los super-admin, en una sesión de plataforma de solo lectura (01 RF-PLAT-113.CA4, T7-j)."""
    async with sesion_de_plataforma(motor, contexto_de_plataforma_de_trabajo(solicitud_o_nueva())) as plataforma:
        return [UUID(str(fila[0])) for fila in (await plataforma.execute(_SUPER_ADMINS)).all()]


async def _miembros(sesion: AsyncSession, consulta: TextClause, **parametros: object) -> dict[UUID, str | None]:
    filas = (await sesion.execute(consulta, parametros)).all()
    return {UUID(str(usuario)): str(rol) for usuario, rol in filas}


async def resolver_destinatarios(
    sesion: AsyncSession, definicion: EventoAviso, contenido: ContenidoEvento, empresa_id: UUID
) -> dict[UUID, str | None]:
    """Usuario -> rol de su membresía activa (`None` para un super-admin), ordenado por id.

    Une los destinos del evento, quita a quien causó el evento (`contenido.causante_id` o, si no viene, la persona del contexto,
    01 RF-PLAT-113.CA2) y, si la empresa no está `activa`, deja solo a los Administradores y solo si el evento es obligatorio
    (CA3); los super-admin no se filtran. Los Encargados se eligen por las sucursales del contenido: sin sucursales, ninguno.
    """
    encontrados: dict[UUID, str | None] = {}
    for destino in definicion.destinos:
        match destino:
            case Destino.ADMINISTRADORES:
                encontrados |= await _miembros(sesion, _ADMINISTRADORES, empresa_id=empresa_id)
            case Destino.COMPRADORES:
                encontrados |= await _miembros(sesion, _COMPRADORES, empresa_id=empresa_id)
            case Destino.USUARIOS_DE_LA_EMPRESA:
                encontrados |= await _miembros(sesion, _TODOS, empresa_id=empresa_id)
            case Destino.ENCARGADOS_DE_SUCURSALES:
                if contenido.sucursal_ids:
                    encontrados |= await _miembros(
                        sesion, _ENCARGADOS, empresa_id=empresa_id, sucursales=list(contenido.sucursal_ids)
                    )
            case Destino.PERSONAS:
                if contenido.personas:
                    encontrados |= await _miembros(sesion, _PERSONAS, empresa_id=empresa_id, personas=list(contenido.personas))
            case Destino.SUPER_ADMIN:
                pass  # más abajo: no son miembros y se leen en otra sesión
            case _:
                raise DestinoNoDisponible(f"El destino {destino} no se puede resolver en B1.")
    estado = (await sesion.execute(_ESTADO_EMPRESA, {"empresa_id": empresa_id})).scalar_one_or_none()
    if estado != "activa":
        encontrados = {u: r for u, r in encontrados.items() if r == ROL_ADMINISTRADOR} if definicion.obligatorio else {}
    if Destino.SUPER_ADMIN in definicion.destinos:
        bind = sesion.bind
        if not isinstance(bind, AsyncEngine):
            raise TypeError("La sesión de emisión no tiene un motor asíncrono.")
        for super_admin in await listar_super_admins(bind):
            encontrados.setdefault(super_admin, None)
    causante = contenido.causante_id
    if causante is None:
        actual = (await sesion.execute(_USUARIO_ACTUAL)).scalar_one_or_none()
        causante = None if actual is None else UUID(str(actual))
    if causante is not None:
        encontrados.pop(causante, None)
    return dict(sorted(encontrados.items(), key=lambda par: par[0]))
