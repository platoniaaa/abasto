"""Ayudantes de las pruebas HTTP de empresa y sucursales (Tarea 11) sobre la fixture `cuentas` de la Tarea 10."""

from typing import Any
from uuid import UUID

from httpx import Response

NOMBRE_A = "Ferretería Prueba Uno SpA"
NOMBRE_B = "Ferretería Prueba Dos SpA"


def con_revision(cabeceras: dict[str, str], revision: int) -> dict[str, str]:
    return {**cabeceras, "If-Match": f'"{revision}"'}


def nueva_empresa(cuentas: Any, nombre: str = NOMBRE_A, correo: str = "ana@abasto.test") -> tuple[Any, UUID]:
    persona = cuentas.persona(correo, "Ana Prueba")
    return persona, cuentas.empresa(persona, nombre)


def empresa_con_limite_de_tres(cuentas: Any) -> tuple[Any, UUID]:
    """Una empresa en Gratis con `limites_propios = {"limite_sucursales": 3}` (D28)."""
    persona, empresa_id = nueva_empresa(cuentas)
    cuentas.ejecutar(
        "UPDATE abasto.plan_asignado SET limites_propios = jsonb_build_object('limite_sucursales', 3) "
        "WHERE empresa_id = %(e)s AND hasta IS NULL",
        e=empresa_id,
    )
    return persona, empresa_id


def ver_empresa(cuentas: Any, persona: Any, empresa_id: UUID) -> Response:
    respuesta: Response = cuentas.cliente.get("/api/v1/empresa", headers=cuentas.cabeceras(persona, empresa_id, con_clave=False))
    return respuesta


def actualizar_empresa(cuentas: Any, persona: Any, empresa_id: UUID, revision: int, cuerpo: dict[str, Any]) -> Response:
    cabeceras = con_revision(cuentas.cabeceras(persona, empresa_id, con_clave=False), revision)
    respuesta: Response = cuentas.cliente.patch("/api/v1/empresa", json=cuerpo, headers=cabeceras)
    return respuesta


def listar(cuentas: Any, persona: Any, empresa_id: UUID, **consulta: str) -> Response:
    respuesta: Response = cuentas.cliente.get(
        "/api/v1/sucursales", params=consulta, headers=cuentas.cabeceras(persona, empresa_id, con_clave=False)
    )
    return respuesta


def crear(cuentas: Any, persona: Any, empresa_id: UUID, **cuerpo: Any) -> Response:
    respuesta: Response = cuentas.cliente.post("/api/v1/sucursales", json=cuerpo, headers=cuentas.cabeceras(persona, empresa_id))
    return respuesta


def nueva_sucursal(cuentas: Any, persona: Any, empresa_id: UUID, codigo: str, nombre: str, **cuerpo: Any) -> UUID:
    respuesta = crear(cuentas, persona, empresa_id, codigo=codigo, nombre=nombre, **cuerpo)
    assert respuesta.status_code == 201, respuesta.text
    return UUID(respuesta.json()["id"])


def revision_de(cuentas: Any, sucursal_id: UUID | str) -> int:
    return int(cuentas.valor("SELECT revision FROM abasto.sucursal WHERE id = %(s)s", s=UUID(str(sucursal_id))))


def cambiar(
    cuentas: Any,
    persona: Any,
    empresa_id: UUID,
    sucursal_id: UUID | str,
    cuerpo: dict[str, Any],
    *,
    revision: int | None = None,
) -> Response:
    pedida = revision_de(cuentas, sucursal_id) if revision is None else revision
    cabeceras = con_revision(cuentas.cabeceras(persona, empresa_id, con_clave=False), pedida)
    respuesta: Response = cuentas.cliente.patch(f"/api/v1/sucursales/{sucursal_id}", json=cuerpo, headers=cabeceras)
    return respuesta


def eliminar(cuentas: Any, persona: Any, empresa_id: UUID, sucursal_id: UUID | str, *, revision: int | None = None) -> Response:
    pedida = revision_de(cuentas, sucursal_id) if revision is None else revision
    cabeceras = con_revision(cuentas.cabeceras(persona, empresa_id), pedida)
    respuesta: Response = cuentas.cliente.post(f"/api/v1/sucursales/{sucursal_id}/eliminar", headers=cabeceras)
    return respuesta


def auditoria_de(cuentas: Any, empresa_id: UUID, accion: str) -> list[Any]:
    return [fila for fila in cuentas.auditoria(empresa_id) if fila.accion == accion]


def error_de(respuesta: Response) -> dict[str, Any]:
    resultado: dict[str, Any] = respuesta.json()["error"]
    return resultado


def campos_de(respuesta: Response) -> list[tuple[str, str]]:
    return [(campo["campo"], campo["codigo"]) for campo in error_de(respuesta)["campos"]]
