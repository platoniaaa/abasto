"""Esquemas de invitaciones y membresías (07 RF-API-008; 01 RF-PLAT-030 a RF-PLAT-034; Tarea 12 de B1).

`rol` y `sucursal_ids` de `CrearInvitacion` y de `CambiarMembresia` son datos de negocio (el rol y las sucursales de la persona
que se invita o cuya membresía se cambia), no el contexto de quien llama: por eso se declaran en `CAMPOS_DE_NEGOCIO`, la única
excepción a 06 RF-SEG-003.CA2.
"""

from typing import Annotated, ClassVar, Literal
from uuid import UUID

from pydantic import StringConstraints, ValidationError, model_validator
from pydantic_core import InitErrorDetails

from abasto_api.esquemas.base import ModeloEntrada, ModeloSalida
from abasto_api.esquemas.tipos import Instante
from abasto_api.revision_fila import ModeloEditable

Rol = Literal["administrador", "comprador", "encargado_sucursal"]

CorreoInvitado = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_lower=True, min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"),
]
"""254 es el largo máximo de una dirección de RFC 5321, no una clave de 00 §8; el dominio `abasto.correo` exige minúsculas."""


class CrearInvitacion(ModeloEntrada):
    """`POST /api/v1/invitaciones`."""

    CAMPOS_DE_NEGOCIO: ClassVar[frozenset[str]] = frozenset({"rol", "sucursal_ids"})

    correo: CorreoInvitado
    rol: Rol
    sucursal_ids: list[UUID] = []


class TokenInvitacion(ModeloEntrada):
    """`POST /api/v1/invitaciones/consultar` y `/aceptar`: el token va en el cuerpo y no en la URL, para que no quede en un
    registro."""

    token: Annotated[str, StringConstraints(min_length=1, pattern=r"^[A-Za-z0-9_-]+$")]


class PersonaBreve(ModeloSalida):
    id: UUID
    nombre: str | None


class InvitacionSalida(ModeloEditable):
    """Una invitación. Sin `token_hash` ni `correo_error` (07 RF-API-008.CA6). `estado` es el efectivo (T12-6)."""

    id: UUID
    correo: str
    rol: Rol
    sucursal_ids: list[UUID]
    estado: Literal["pendiente", "aceptada", "vencida", "revocada"]
    vence_en: Instante
    invitada_por: PersonaBreve | None
    correo_estado: Literal["pendiente", "enviado", "fallido"]
    correo_enviado_en: Instante | None
    aceptada_en: Instante | None
    revocada_en: Instante | None
    creado_en: Instante


class InvitacionPublica(ModeloSalida):
    """Lo que ve quien abre el enlace sin tener cuenta: nada que no esté en el correo que recibió."""

    correo: str
    rol: Rol
    empresa_nombre: str
    invitada_por_nombre: str | None
    vence_en: Instante


class UsuarioDeMembresia(ModeloSalida):
    """La persona de una membresía. Sin `tiene_2fa` hasta B10 (C3)."""

    id: UUID
    nombre: str | None
    correo: str
    ultimo_acceso_en: Instante | None


class MembresiaSalida(ModeloEditable):
    id: UUID
    usuario: UsuarioDeMembresia
    rol: Rol
    estado: Literal["activa", "desactivada"]
    sucursal_ids: list[UUID]
    desactivada_en: Instante | None
    creado_en: Instante


class CambiarMembresia(ModeloEntrada):
    """`PATCH /api/v1/membresias/{id}`: el rol, las sucursales o ambos."""

    CAMPOS_DE_NEGOCIO: ClassVar[frozenset[str]] = frozenset({"rol", "sucursal_ids"})

    rol: Rol | None = None
    sucursal_ids: list[UUID] | None = None

    @model_validator(mode="after")
    def _al_menos_uno(self) -> CambiarMembresia:
        if self.rol is None and self.sucursal_ids is None:  # 422 `VALIDACION` con `REQUERIDO` en los dos campos
            raise ValidationError.from_exception_data(
                type(self).__name__,
                [InitErrorDetails(type="missing", loc=(campo,), input=None) for campo in ("rol", "sucursal_ids")],
            )
        return self


class InvitacionAceptada(ModeloSalida):
    membresia: MembresiaSalida
    empresa_id: UUID
