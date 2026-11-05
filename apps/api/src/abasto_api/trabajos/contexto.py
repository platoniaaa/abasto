"""El contexto C7 con que corre un trabajo de una empresa (07 RF-BD-004.CA6, 06 RF-SEG-005.CA1; Tarea 7 de B1)."""

from uuid import UUID

from abasto_api.bd.adaptador import TODAS, ActorTipo, ContextoC7, RolContexto


def contexto_de_trabajo(empresa_id: UUID, trabajo_id: str, disparado_por: UUID | None) -> ContextoC7:
    """Rol `sistema`, todas las sucursales, actor `sistema` y el id del trabajo como `solicitud_id`.

    `disparado_por` queda como `usuario_id` para que la auditoría y `creado_por` sepan quién lo originó.
    """
    return ContextoC7.de_trabajo(empresa_id, trabajo_id, disparado_por)


def contexto_de_plataforma_de_trabajo(trabajo_id: str) -> ContextoC7:
    """El contexto de plataforma para leer a un super-admin, que no es miembro de la empresa (T7-j). Solo se usa para leer."""
    return ContextoC7(
        empresa_id=None,
        usuario_id=None,
        rol=RolContexto.PLATAFORMA,
        sucursal_ids=TODAS,
        acceso_soporte_id=None,
        es_plataforma=True,
        actor_tipo=ActorTipo.SISTEMA,
        solicitud_id=trabajo_id,
    )
