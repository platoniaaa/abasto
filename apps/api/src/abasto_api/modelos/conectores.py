"""Tablas de los conectores (02 RF-DAT-200 a RF-DAT-204): el sistema de ventas y stock del cliente y la bitácora de lo que trajo.

`conector` guarda la configuración (sin secretos) y las credenciales cifradas con AES-GCM (`conectores.cifrado`): nunca en texto
plano. `conector_ejecucion` es la bitácora visible de cada sincronización. La migración `a9d4c2e7f1b3` las crea con su RLS.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    SmallInteger,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TIMESTAMP

from abasto_api.modelos.base import Base
from abasto_api.modelos.bloques import BloqueAutoriaEditable, BloqueAutoriaInsercion, BloqueEmpresa

_UUID_AUTOMATICO = text("gen_random_uuid()")
_AHORA = text("now()")
_VACIO = text("'{}'::jsonb")
_CONECTORES = {"info": {"modulo": "conectores"}}


class Conector(BloqueEmpresa, BloqueAutoriaEditable, Base):
    """El sistema del cliente conectado: tipo, credenciales cifradas, sucursales mapeadas y la última sincronización."""

    __tablename__ = "conector"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        UniqueConstraint("empresa_id", "tipo"),
        CheckConstraint("tipo IN ('bsale', 'defontana', 'archivo', 'webhook')", name="tipo_valido"),
        CheckConstraint("char_length(nombre) BETWEEN 1 AND 80", name="nombre_largo"),
        CheckConstraint("char_length(credenciales_pista) <= 20", name="credenciales_pista_largo"),
        CheckConstraint("frecuencia_minutos BETWEEN 15 AND 1440", name="frecuencia_valida"),
        CheckConstraint("fallas_seguidas >= 0", name="fallas_no_negativas"),
        CheckConstraint("char_length(ultimo_error) <= 500", name="ultimo_error_largo"),
        Index("ix_conector_proxima_ejecucion_en", "proxima_ejecucion_en", postgresql_where=text("activo")),
        _CONECTORES,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    tipo: Mapped[str] = mapped_column(Text)
    nombre: Mapped[str] = mapped_column(Text)
    activo: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    credenciales_cifradas: Mapped[bytes | None] = mapped_column(LargeBinary)
    """AES-GCM con la empresa y el conector como datos asociados; solo `conectores.cifrado` lo abre."""
    credenciales_pista: Mapped[str | None] = mapped_column(Text)
    """Los últimos caracteres de la credencial principal, para reconocerla sin mostrarla (RF-DAT-202.CA2)."""
    configuracion: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=_VACIO)
    """Opciones sin secretos: tipos de dato a traer, fuentes de archivo, días de historia."""
    mapeo_sucursales: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=_VACIO)
    """Id de la sucursal (oficina o bodega) en el sistema del cliente → código de la sucursal en Abasto."""
    avance: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=_VACIO)
    """Cursor de la sincronización incremental por tipo de dato (por ejemplo, la última fecha de ventas traída)."""
    frecuencia_minutos: Mapped[int] = mapped_column(Integer, server_default=text("60"))
    proxima_ejecucion_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    ultima_ejecucion_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    ultima_exitosa_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    conexion_probada_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    fallas_seguidas: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    ultimo_error: Mapped[str | None] = mapped_column(Text)


class ConectorEjecucion(BloqueEmpresa, BloqueAutoriaInsercion, Base):
    """Una sincronización: cuándo, cómo se disparó, cuántos intentos, qué trajo por tipo de dato y el error en palabras."""

    __tablename__ = "conector_ejecucion"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id"),
        UniqueConstraint("conector_id", "clave_idempotencia"),
        ForeignKeyConstraint(
            ["empresa_id", "conector_id"], ["abasto.conector.empresa_id", "abasto.conector.id"], ondelete="CASCADE"
        ),
        CheckConstraint("disparo IN ('programada', 'manual', 'webhook', 'prueba')", name="disparo_valido"),
        CheckConstraint("resultado IN ('en_curso', 'exitosa', 'parcial', 'fallida', 'esperando_mapeo')", name="resultado_valido"),
        CheckConstraint("intentos >= 1", name="intentos_positivos"),
        CheckConstraint("char_length(clave_idempotencia) <= 200", name="clave_idempotencia_largo"),
        CheckConstraint("char_length(mensaje_error) <= 500", name="mensaje_error_largo"),
        Index(
            "ix_conector_ejecucion_empresa_id_conector_id_iniciada_en",
            "empresa_id",
            "conector_id",
            text("iniciada_en DESC"),
        ),
        _CONECTORES,
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=_UUID_AUTOMATICO)
    conector_id: Mapped[UUID]
    disparo: Mapped[str] = mapped_column(Text)
    resultado: Mapped[str] = mapped_column(Text, server_default=text("'en_curso'"))
    intentos: Mapped[int] = mapped_column(SmallInteger, server_default=text("1"))
    clave_idempotencia: Mapped[str | None] = mapped_column(Text)
    iniciada_en: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=_AHORA)
    terminada_en: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    detalle: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=_VACIO)
    """Por tipo de dato: filas leídas, guardadas, errores (los primeros) y avisos."""
    mensaje_error: Mapped[str | None] = mapped_column(Text)
