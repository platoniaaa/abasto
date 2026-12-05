"""El encargado de compras: la persona a la que Abasto le habla primero, y su reemplazo (05 RF-ABA-150).

Decisión del fundador del 05-12-2026 («Abasto como compañero»). El Administrador elige en la configuración de la empresa quién
es el encargado de compras (una persona activa con rol Administrador o Comprador) y, si quiere, un reemplazo. Sin elección, el
encargado es quien creó la empresa (si sigue activa con uno de esos roles) y, si no, el Administrador activo más antiguo.

No es un rol ni da permisos: es a quién van el mensaje de la mañana, las preguntas por orden y los atrasos. Las columnas no se
limpian cuando la persona cambia de rol o deja la empresa: se filtra al leer (igual que `abastin_aprobadores`).

`destinatarios_de_compras` es el único punto de unión para otras partes de Abasto que le preguntan algo a quien compra (por
ejemplo, las preguntas «¿llegó el pedido?» de la recepción insistente). Este módulo es neutro: no importa comprador, canales ni
rutas.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Final
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.permisos import MATRIZ, Accion
from abasto_api.revision_fila import comprobar_revision

ROLES_ENCARGADO: Final = tuple(sorted(r.value for r in MATRIZ[Accion.ORDENES_COMPRA_EDITAR]))
"""Quienes trabajan con OC (Administrador y Comprador, según la matriz de 00 §9)."""
ROLES_QUE_APRUEBAN: Final = frozenset(r.value for r in MATRIZ[Accion.ORDENES_COMPRA_APROBAR])
TEXTO_ROL_INVALIDO: Final = "El encargado de compras y su reemplazo deben ser personas activas con rol Administrador o Comprador."
TEXTO_REEMPLAZO_IGUAL: Final = "El reemplazo debe ser otra persona."


@dataclass(frozen=True)
class Miembro:
    """Una persona activa de la empresa que puede ser encargada de compras."""

    id: UUID
    nombre: str
    correo: str
    rol: str
    desde: datetime


@dataclass(frozen=True)
class DestinatariosCompras:
    """A quién le habla Abasto de compras: el encargado (siempre) y su reemplazo (si hay uno válido)."""

    principal: Miembro
    reemplazo: Miembro | None = None
    por_defecto: bool = False
    """`True` si nadie eligió al encargado: es quien creó la empresa o el Administrador más antiguo."""

    @property
    def ids(self) -> tuple[UUID, ...]:
        return (self.principal.id,) if self.reemplazo is None else (self.principal.id, self.reemplazo.id)


def resolver(
    elegido: UUID | None, reemplazo: UUID | None, creado_por: UUID | None, miembros: Sequence[Miembro]
) -> DestinatariosCompras | None:
    """La regla, sin base de datos. `miembros` son las personas activas con rol Administrador o Comprador.

    El elegido si sigue siendo válido; si no, quien creó la empresa; si no, el Administrador activo más antiguo. El reemplazo se
    ignora si ya no es válido o si es el mismo encargado. `None` solo si no hay ningún miembro válido (no debería pasar: una
    empresa siempre tiene un Administrador activo).
    """
    por_id = {m.id: m for m in miembros}
    principal = por_id.get(elegido) if elegido is not None else None
    por_defecto = principal is None
    if principal is None and creado_por is not None:
        principal = por_id.get(creado_por)
    if principal is None:
        administradores = sorted((m for m in miembros if m.rol in ROLES_QUE_APRUEBAN), key=lambda m: (m.desde, str(m.id)))
        principal = administradores[0] if administradores else None
    if principal is None:
        return None
    otro = por_id.get(reemplazo) if reemplazo is not None else None
    if otro is not None and otro.id == principal.id:
        otro = None
    return DestinatariosCompras(principal, otro, por_defecto)


_MIEMBROS = text(
    """
    SELECT u.id, coalesce(u.nombre, u.correo) AS nombre, u.correo, m.rol, m.creado_en AS desde
      FROM abasto.membresia m JOIN abasto.usuario u ON u.id = m.usuario_id
     WHERE m.estado = 'activa' AND m.rol = ANY(CAST(:roles AS text[])) AND u.eliminado_en IS NULL
     ORDER BY m.creado_en, u.id
    """
)
_EMPRESA = text(
    "SELECT encargado_compras_id, encargado_reemplazo_id, creado_por, abastin_aprobacion_revision AS revision "
    "FROM abasto.empresa WHERE id = app.empresa_actual()"
)


_EMPRESA_BLOQUEADA = text(str(_EMPRESA) + " FOR UPDATE")
"""Para guardar: la fila de la empresa se bloquea antes de comparar la revisión, así dos guardados a la vez no pasan los dos."""


async def miembros(sesion: AsyncSession) -> list[Miembro]:
    """Las personas activas que pueden ser encargadas de compras (la RLS deja solo las de la empresa del contexto)."""
    return [
        Miembro(f.id, f.nombre, f.correo, f.rol, f.desde)
        for f in await sesion.execute(_MIEMBROS, {"roles": list(ROLES_ENCARGADO)})
    ]


async def destinatarios_de_compras(sesion: AsyncSession) -> DestinatariosCompras | None:
    """El encargado de compras y su reemplazo de la empresa del contexto, ya filtrados (membresía activa y rol válido)."""
    f = (await sesion.execute(_EMPRESA)).one()
    return resolver(f.encargado_compras_id, f.encargado_reemplazo_id, f.creado_por, await miembros(sesion))


async def revision(sesion: AsyncSession) -> int:
    return int((await sesion.execute(_EMPRESA)).one().revision)


async def guardar(
    sesion: AsyncSession, principal: UUID, reemplazo: UUID | None, revision_vista: int | None
) -> DestinatariosCompras:
    """Guarda la elección del Administrador, auditada. Comparte la revisión (`If-Match`) con la configuración de aprobación."""
    if reemplazo is not None and reemplazo == principal:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=TEXTO_REEMPLAZO_IGUAL)
    validos = {m.id for m in await miembros(sesion)}
    if principal not in validos or (reemplazo is not None and reemplazo not in validos):
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=TEXTO_ROL_INVALIDO)
    antes = (await sesion.execute(_EMPRESA_BLOQUEADA)).one()
    if revision_vista is not None:
        comprobar_revision(antes.revision, revision_vista)
    await sesion.execute(
        text(
            "UPDATE abasto.empresa SET abastin_aprobacion_revision = abastin_aprobacion_revision + 1, "
            "encargado_compras_id = :p, encargado_reemplazo_id = :r WHERE id = app.empresa_actual()"
        ),
        {"p": principal, "r": reemplazo},
    )
    await registrar_auditoria(
        sesion,
        AccionAuditada.EMPRESA_ENCARGADO_COMPRAS_CAMBIADO,
        "empresa",
        None,
        _ids(antes.encargado_compras_id, antes.encargado_reemplazo_id),
        _ids(principal, reemplazo),
    )
    nuevos = await destinatarios_de_compras(sesion)
    assert nuevos is not None  # el principal recién validado es miembro activo
    return nuevos


def _ids(principal: UUID | None, reemplazo: UUID | None) -> dict[str, object]:
    """Solo ids en la auditoría, nunca nombres ni correos (06 RF-SEG-023)."""
    return {
        "encargado_compras_id": None if principal is None else str(principal),
        "encargado_reemplazo_id": None if reemplazo is None else str(reemplazo),
    }
