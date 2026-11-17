"""Modo soporte: el super-admin entra a una empresa con un acceso autorizado por ella (01 RF-ADM-041; 07 RF-API-002.CA3).

La web manda `X-Abasto-Acceso-Soporte: <acceso_soporte_id>`. La API lo resuelve con la función de puerta
`app.resolver_acceso_soporte` (vigente, autorizado por un Administrador activo, pedido por este super-admin o directo) y fija el
contexto con rol `soporte_lectura` o `soporte_escritura`: la base aplica `app.soporte_vigente` y `app.puede_escribir` en cada
política, así que aunque una ruta se equivoque el modo solo lectura no puede escribir. Cada lectura deja `soporte.lectura` en la
auditoría de la empresa con el acceso (RF-ADM-041.CA5).
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Final
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from abasto_api.auditoria.acciones import Accion
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.bd.adaptador import TODAS, ActorTipo, ContextoC7, RolContexto, sesion_de_empresa, sesion_de_plataforma
from abasto_api.errores import CodigoError, ErrorAbasto

CABECERA: Final = "X-Abasto-Acceso-Soporte"

_RESOLVER = text("SELECT empresa_id, alcance, vence_en FROM app.resolver_acceso_soporte(CAST(:a AS uuid), CAST(:u AS uuid))")
_ACCESO = text("SELECT estado, vence_en <= now() AS vencido FROM abasto.acceso_soporte WHERE id = CAST(:a AS uuid)")
_EMPRESA = text("SELECT estado FROM abasto.empresa WHERE id = :e")


@dataclass(frozen=True)
class AccesoResuelto:
    acceso_id: UUID
    empresa_id: UUID
    alcance: str
    vence_en: datetime


def _id(valor: str) -> UUID:
    try:
        return UUID(valor.strip())
    except ValueError:
        raise ErrorAbasto(
            CodigoError.ACCESO_SOPORTE_INVALIDO,
            mensaje="Este acceso de soporte no sirve: no existe, no es tuyo o todavía no lo autorizan.",
        ) from None


async def resolver(motor: AsyncEngine, contexto_plataforma: ContextoC7, usuario_id: UUID, valor: str) -> AccesoResuelto:
    """El acceso vigente; 403 `ACCESO_SOPORTE_TERMINADO` si venció o lo cortaron, `ACCESO_SOPORTE_INVALIDO` si no es suyo."""
    acceso_id = _id(valor)
    async with sesion_de_plataforma(motor, contexto_plataforma) as sesion:
        fila = (await sesion.execute(_RESOLVER, {"a": acceso_id, "u": usuario_id})).first()
        if fila is None:
            existente = (await sesion.execute(_ACCESO, {"a": acceso_id})).first()
            if existente is not None and (existente.estado in ("vencido", "revocado", "rechazado") or existente.vencido):
                raise ErrorAbasto(CodigoError.ACCESO_SOPORTE_TERMINADO, mensaje="Tu acceso de soporte a esta empresa terminó.")
            raise ErrorAbasto(
                CodigoError.ACCESO_SOPORTE_INVALIDO,
                mensaje="Este acceso de soporte no sirve: no existe, no es tuyo o todavía no lo autorizan.",
            )
        estado = (await sesion.execute(_EMPRESA, {"e": fila.empresa_id})).scalar()
    if estado != "activa":  # 01 RF-PLAT-080.CA4: sin modo soporte en una empresa suspendida o por eliminar
        raise ErrorAbasto(CodigoError.ACCESO_SOPORTE_TERMINADO, mensaje="Tu acceso de soporte a esta empresa terminó.")
    return AccesoResuelto(acceso_id, UUID(str(fila.empresa_id)), str(fila.alcance), fila.vence_en)


def contexto_de_soporte(acceso: AccesoResuelto, usuario_id: UUID, solicitud_id: str) -> ContextoC7:
    rol = RolContexto.SOPORTE_ESCRITURA if acceso.alcance == "lectura_escritura" else RolContexto.SOPORTE_LECTURA
    return ContextoC7(
        empresa_id=acceso.empresa_id,
        usuario_id=usuario_id,
        rol=rol,
        sucursal_ids=TODAS,
        acceso_soporte_id=acceso.acceso_id,
        es_plataforma=False,
        actor_tipo=ActorTipo.SUPER_ADMIN,
        solicitud_id=solicitud_id,
    )


async def registrar_lectura(motor: AsyncEngine, contexto: ContextoC7, metodo: str, ruta: str) -> None:
    """Una fila `soporte.lectura` por petición de lectura, con método y ruta y sin el contenido (RF-ADM-041.CA5)."""
    async with sesion_de_empresa(motor, contexto) as sesion:
        await registrar_auditoria(
            sesion,
            Accion.SOPORTE_LECTURA,
            "acceso_soporte",
            contexto.acceso_soporte_id,
            None,
            None,
            {"metodo": metodo, "ruta": ruta},
        )
