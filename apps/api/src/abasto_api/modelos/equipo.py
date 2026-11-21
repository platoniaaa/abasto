"""Sucursales, equipo, invitaciones, preferencias de aviso y cambio de correo (07 §3.4.1, RF-BD-010; Tarea 3 de B1)."""

from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    ARRAY,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    PrimaryKeyConstraint,
    SmallInteger,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TIMESTAMP

from abasto_api.modelos.base import Base
from abasto_api.modelos.bloques import (
    BloqueAutoriaEditable,
    BloqueAutoriaInsercion,
    BloqueBorradoLogico,
    BloqueEmpresa,
)
from abasto_api.modelos.enumeraciones import (
    CausaCancelacionCambioCorreo,
    EstadoCambioCorreo,
    EstadoInvitacion,
    EstadoMembresia,
    RolMembresia,
    RolSucursal,
    en_lista,
)
from abasto_api.modelos.tipos import CORREO

_UUID_AUTOMATICO = text("gen_random_uuid()")
_USUARIO_ACTUAL = text("app.usuario_actual()")
_AHORA = text("now()")


class Sucursal(BloqueEmpresa, BloqueAutoriaEditable, BloqueBorradoLogico, Base):
    """Un local de la empresa. La unicidad de `codigo` y `nombre` no distingue mayúsculas (decisión 3d)."""

    __tablename__ = "sucursal"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        CheckConstraint(en_lista("rol", RolSucursal), name="rol_valido"),
        CheckConstraint("prioridad_reparto >= 1", name="prioridad_reparto_positiva"),
        CheckConstraint("region_codigo ~ '^CL-[A-Z]{2,3}$'", name="region_codigo_valido"),
        CheckConstraint(
            "cardinality(dias_semana_atencion) > 0 AND dias_semana_atencion <@ '{1,2,3,4,5,6,7}'::smallint[]",
            name="dias_semana_atencion_validos",
        ),
        Index(
            "uq_sucursal_codigo", "empresa_id", text("lower(codigo)"), unique=True, postgresql_where=text("eliminado_en IS NULL")
        ),
        Index(
            "uq_sucursal_nombre", "empresa_id", text("lower(nombre)"), unique=True, postgresql_where=text("eliminado_en IS NULL")
        ),
        Index(
            "uq_sucursal_bodega_central",
            "empresa_id",
            unique=True,
            postgresql_where=text("rol = 'bodega_central' AND eliminado_en IS NULL"),
        ),
        Index("ix_sucursal_empresa_id_activa", "empresa_id", "activa"),
        {"info": {"modulo": "plataforma"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    codigo: Mapped[str] = mapped_column(Text)
    nombre: Mapped[str] = mapped_column(Text)
    rol: Mapped[str] = mapped_column(Text, server_default=text("'sucursal'"))
    vende_al_publico: Mapped[bool] = mapped_column(server_default=text("true"))
    activa: Mapped[bool] = mapped_column(server_default=text("true"))
    prioridad_reparto: Mapped[int | None] = mapped_column(SmallInteger)
    region_codigo: Mapped[str | None] = mapped_column(Text)
    comuna: Mapped[str | None] = mapped_column(Text)
    fecha_apertura: Mapped[date | None]
    direccion: Mapped[str | None] = mapped_column(Text)
    dias_semana_atencion: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger), server_default=text("'{1,2,3,4,5}'"))
    """Días de atención, ISO (1 = lunes): la base del calendario hábil de 03 §3.2."""
    abre_feriados: Mapped[bool] = mapped_column(server_default=text("false"))


class Membresia(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """La pertenencia de una persona a una empresa con un rol. Un trigger diferido exige un Administrador activo (CA2)."""

    __tablename__ = "membresia"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        UniqueConstraint("empresa_id", "usuario_id"),
        # El ciclo con `invitacion` obliga a crear esta clave foránea aparte (`use_alter`).
        ForeignKeyConstraint(
            ["empresa_id", "invitacion_id"], ["abasto.invitacion.empresa_id", "abasto.invitacion.id"], use_alter=True
        ),
        CheckConstraint(en_lista("rol", RolMembresia), name="rol_valido"),
        CheckConstraint(en_lista("estado", EstadoMembresia), name="estado_valido"),
        Index("ix_membresia_usuario_id", "usuario_id"),
        Index("ix_membresia_empresa_id_rol_estado", "empresa_id", "rol", "estado"),
        {"info": {"modulo": "plataforma"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    usuario_id: Mapped[UUID] = mapped_column(ForeignKey("abasto.usuario.id"))
    rol: Mapped[str] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(Text, server_default=text("'activa'"))
    invitacion_id: Mapped[UUID | None]
    desactivada_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))


class MembresiaSucursal(BloqueEmpresa, BloqueAutoriaInsercion, Base):
    """Las sucursales de un Encargado. Un trigger exige que la membresía tenga rol `encargado_sucursal`."""

    __tablename__ = "membresia_sucursal"
    __table_args__ = (
        PrimaryKeyConstraint("membresia_id", "sucursal_id"),
        ForeignKeyConstraint(["empresa_id", "membresia_id"], ["abasto.membresia.empresa_id", "abasto.membresia.id"]),
        ForeignKeyConstraint(["empresa_id", "sucursal_id"], ["abasto.sucursal.empresa_id", "abasto.sucursal.id"]),
        Index("ix_membresia_sucursal_empresa_id_sucursal_id", "empresa_id", "sucursal_id"),
        {"info": {"modulo": "plataforma"}},
    )

    membresia_id: Mapped[UUID]
    sucursal_id: Mapped[UUID]


class Invitacion(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """Invitación a unirse a una empresa. El token solo viaja en el correo; aquí queda su hash (D25)."""

    __tablename__ = "invitacion"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        UniqueConstraint("token_hash"),
        ForeignKeyConstraint(["empresa_id", "membresia_id"], ["abasto.membresia.empresa_id", "abasto.membresia.id"]),
        CheckConstraint(en_lista("rol", RolMembresia), name="rol_valido"),
        CheckConstraint(en_lista("estado", EstadoInvitacion), name="estado_valido"),
        CheckConstraint("rol <> 'encargado_sucursal' OR cardinality(sucursal_ids) >= 1", name="encargado_con_sucursal"),
        Index(
            "uq_invitacion_correo_pendiente",
            "empresa_id",
            "correo",
            unique=True,
            postgresql_where=text("estado = 'pendiente'"),
        ),
        {"info": {"modulo": "plataforma"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    correo: Mapped[str] = mapped_column(CORREO)
    rol: Mapped[str] = mapped_column(Text)
    sucursal_ids: Mapped[list[UUID]] = mapped_column(ARRAY(PG_UUID(as_uuid=True)), server_default=text("'{}'"))
    estado: Mapped[str] = mapped_column(Text, server_default=text("'pendiente'"))
    vence_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True))
    token_hash: Mapped[str] = mapped_column(Text)
    invitada_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    aceptada_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    revocada_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    correo_enviado_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    aceptada_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    revocada_por: Mapped[UUID | None] = mapped_column(ForeignKey("abasto.usuario.id"))
    correo_error: Mapped[str | None] = mapped_column(Text)
    membresia_id: Mapped[UUID | None]


class PreferenciaAviso(BloqueAutoriaEditable, Base):
    """Si una persona recibe un aviso por correo. Vale para todas sus empresas, así que no lleva `empresa_id`."""

    __tablename__ = "preferencia_aviso"
    __table_args__ = (UniqueConstraint("usuario_id", "evento"), {"info": {"modulo": "plataforma"}})

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    usuario_id: Mapped[UUID] = mapped_column(ForeignKey("abasto.usuario.id"))
    evento: Mapped[str] = mapped_column(Text)
    por_correo: Mapped[bool]


class DispositivoConocido(BloqueAutoriaEditable, Base):
    """La huella HMAC (con clave) de un navegador con que entró la persona. Sin IP ni user agent en claro (Ley 21.719).

    Es de la persona, no de una empresa: el correo «entraste desde un dispositivo nuevo» compara contra estas huellas.
    """

    __tablename__ = "dispositivo_conocido"
    __table_args__ = (
        UniqueConstraint("usuario_id", "huella"),
        CheckConstraint("huella ~ '^[0-9a-f]{64}$'", name="huella_formato"),
        Index("ix_dispositivo_conocido_visto_en", "visto_en"),
        {"info": {"modulo": "plataforma"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    usuario_id: Mapped[UUID] = mapped_column(ForeignKey("abasto.usuario.id", ondelete="CASCADE"))
    huella: Mapped[str] = mapped_column(Text)
    visto_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=text("now()"))


class CambioCorreo(Base):
    """Cambio de correo asistido de una cuenta, que gestiona el super-admin (01 RF-ADM-044). Sin `empresa_id`."""

    __tablename__ = "cambio_correo"
    __table_args__ = (
        CheckConstraint(en_lista("estado", EstadoCambioCorreo), name="estado_valido"),
        CheckConstraint(en_lista("causa_cancelacion", CausaCancelacionCambioCorreo), name="causa_cancelacion_valida"),
        Index("uq_cambio_correo_pendiente", "usuario_id", unique=True, postgresql_where=text("estado = 'pendiente'")),
        {"info": {"modulo": "plataforma"}},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    usuario_id: Mapped[UUID] = mapped_column(ForeignKey("abasto.usuario.id"))
    correo_nuevo: Mapped[str] = mapped_column(CORREO)
    motivo: Mapped[str] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(Text)
    token_nuevo_hash: Mapped[str] = mapped_column(Text)
    token_objecion_hash: Mapped[str] = mapped_column(Text)
    confirmado_nuevo_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    confirmaciones: Mapped[Any] = mapped_column(JSONB, server_default=text("'[]'"))
    causa_cancelacion: Mapped[str | None] = mapped_column(Text)
    aplicado_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    creado_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)
    creado_por: Mapped[UUID] = mapped_column(ForeignKey("abasto.usuario.id"), server_default=_USUARIO_ACTUAL)
