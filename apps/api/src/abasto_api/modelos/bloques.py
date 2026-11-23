"""Bloques de columnas comunes de 07 RF-BD-001 como mixins: [T] empresa, [AE] autoría editable, [AI] de inserción y [BL] borrado.

Cada clave foránea va en un `declared_attr` para que cada modelo reciba su propia columna.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import ForeignKey, Integer, text
from sqlalchemy.orm import Mapped, declared_attr, mapped_column
from sqlalchemy.types import TIMESTAMP

_AHORA = text("now()")
_USUARIO_ACTUAL = text("app.usuario_actual()")


class BloqueEmpresa:
    """[T] Empresa: `empresa_id` con la empresa del contexto por defecto; sin contexto queda nula y la inserción falla."""

    @declared_attr
    def empresa_id(cls) -> Mapped[UUID]:  # noqa: N805 -- `declared_attr` recibe la clase
        return mapped_column(ForeignKey("abasto.empresa.id"), server_default=text("app.empresa_actual()"))


class BloqueAutoriaEditable:
    """[AE] Autoría editable: `creado_*`, `actualizado_*` (los fija `app.marcar_actualizacion`) y `revision`."""

    creado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)
    actualizado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)
    revision: Mapped[int] = mapped_column(Integer, server_default=text("1"))

    @declared_attr
    def creado_por(cls) -> Mapped[UUID | None]:  # noqa: N805
        return mapped_column(ForeignKey("abasto.usuario.id"), server_default=_USUARIO_ACTUAL)

    @declared_attr
    def actualizado_por(cls) -> Mapped[UUID | None]:  # noqa: N805
        return mapped_column(ForeignKey("abasto.usuario.id"))


class BloqueAutoriaInsercion:
    """[AI] Autoría de solo inserción: `creado_en` y `creado_por`."""

    creado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)

    @declared_attr
    def creado_por(cls) -> Mapped[UUID | None]:  # noqa: N805
        return mapped_column(ForeignKey("abasto.usuario.id"), server_default=_USUARIO_ACTUAL)


class BloqueBorradoLogico:
    """[BL] Borrado lógico: la API nunca hace `DELETE`, fija `eliminado_en`."""

    eliminado_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
