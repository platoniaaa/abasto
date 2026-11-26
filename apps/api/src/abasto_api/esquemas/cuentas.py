"""Esquemas de la sesión, la cuenta del usuario y el registro de la empresa (07 RF-API-008; Tarea 10 de B1)."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, StringConstraints

from abasto_api.esquemas.base import ModeloEntrada, ModeloSalida
from abasto_api.esquemas.tipos import Instante
from abasto_api.revision_fila import ModeloEditable

NombrePersona = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
NombreEmpresa = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]


class UsuarioSalida(ModeloEditable):
    """La persona. `revision` sube solo si cambia su nombre o su correo y es la del `If-Match` de `PATCH /usuarios/yo`."""

    id: UUID
    correo: str
    nombre: str | None
    es_super_admin: bool


class FuncionesPlan(ModeloSalida):
    """Las funciones que enciende el plan de la empresa (00 §7)."""

    red_multisucursal: bool
    abastin_permanente: bool
    conectores: bool
    canales_mensajeria: bool
    cobro_en_linea: bool
    onboarding_conversacional: bool
    portal_b2b: bool
    envio_pedidos_proveedor: bool = False
    avisos_externos: bool = False


class CifrasPlan(ModeloSalida):
    """Los límites del plan (o lo usado de cada uno). Sin USD: el tope de IA es de B7 (07 RF-API-003, `TOPE_IA_ALCANZADO`)."""

    limite_sucursales: int
    limite_usuarios: int
    limite_productos: int


class CupoPlan(ModeloSalida):
    """Un límite suave del plan (Gratis para siempre, 25-11-2026): `limite` nulo es sin límite; `texto` solo si se alcanzó."""

    clave: Literal[
        "limite_sucursales",
        "limite_usuarios",
        "limite_productos",
        "limite_proveedores",
        "limite_cargas_mes",
        "limite_mensajes_abastin_mes",
        "historial_meses",
    ]
    limite: int | None
    usado: int
    alcanzado: bool
    texto: str | None


class EmpresaActiva(ModeloSalida):
    """Lo que la sesión dice de la empresa activa. `uso` es nulo para el Encargado, que no ve toda la empresa."""

    id: UUID
    nombre_fantasia: str
    estado: Literal["activa", "suspendida", "por_eliminar"]
    rol: Literal["administrador", "comprador", "encargado_sucursal"]
    sucursal_ids: list[UUID]
    plan_codigo: Literal["gratis", "prueba", "una_sucursal", "pago", "corporativo"]
    funciones: FuncionesPlan
    limites: CifrasPlan
    uso: CifrasPlan | None
    # La prueba de 30 días ya no existe (25-11-2026): `prueba_vencida` es siempre falso; los dos campos quedan una versión por
    # compatibilidad con la web vieja.
    prueba_vence_en: Instante | None = None
    prueba_vencida: bool = False
    cupos: list[CupoPlan] = Field(default_factory=list)
    """Los siete límites suaves con su uso; vacío para el Encargado."""


class EmpresaDelUsuario(ModeloSalida):
    """Una empresa donde la persona tiene una membresía activa."""

    empresa_id: UUID
    nombre_fantasia: str
    estado: str
    rol: str


class EmpresaNoDisponible(ModeloSalida):
    """La empresa del token que la persona ya no puede abrir."""

    empresa_id: UUID
    motivo: Literal["membresia_desactivada", "sin_membresia"]


class RespuestaSesion(ModeloSalida):
    """`GET /api/v1/sesion`: quién es, qué empresa abre y si debe aceptar términos o reautenticarse."""

    usuario: UsuarioSalida
    empresa_activa: EmpresaActiva | None
    empresa_sugerida_id: UUID | None
    empresa_no_disponible: EmpresaNoDisponible | None
    empresas: list[EmpresaDelUsuario]
    terminos_pendientes: bool
    terminos_version_vigente: str
    requiere_reautenticacion: bool


class AceptarTerminos(ModeloEntrada):
    terminos_version: str


class CambiarNombre(ModeloEntrada):
    nombre: NombrePersona


class DatosRegistro(ModeloEntrada):
    """Solo el nombre de fantasía: los demás datos de la empresa se completan después (01 RF-PLAT-010.CA2 y CA6)."""

    nombre_fantasia: NombreEmpresa


class EmpresaRegistrada(ModeloEditable):
    """La empresa recién creada. Sin columnas de borrado ni `motivo_suspension_texto` (07 RF-API-008.CA6)."""

    id: UUID
    nombre_fantasia: str
    razon_social: str | None
    rut: str | None
    rubro: str | None
    sistema_ventas: str | None
    estado: str
    origen_alta: str
    creado_en: Instante


class CuentaEliminada(ModeloSalida):
    usuario_id: UUID
    eliminado_en: Instante
