"""Modelos de SQLAlchemy de `abasto`. Cada módulo de modelos se importa aquí para registrarse en `Base.metadata`."""

from abasto_api.modelos import (
    abastin,
    agenda,
    auditoria,
    canales,
    cargas,
    companero,
    compras,
    conectores,
    equipo,
    maestros,
    motor_entradas,
    notificaciones,
    operacion,
    panel_y_red,
    planes_y_soporte,
    plataforma,
    tecnicas,
)
from abasto_api.modelos.auditoria import Auditoria
from abasto_api.modelos.base import Base
from abasto_api.modelos.equipo import (
    CambioCorreo,
    DispositivoConocido,
    Invitacion,
    Membresia,
    MembresiaSucursal,
    PreferenciaAviso,
    Sucursal,
)
from abasto_api.modelos.maestros import Feriado
from abasto_api.modelos.notificaciones import Notificacion, SuscripcionPush
from abasto_api.modelos.operacion import EnvioCorreo
from abasto_api.modelos.planes_y_soporte import AccesoSoporte, AlertaPlataforma, PlanAsignado, SolicitudPlanPago
from abasto_api.modelos.plataforma import ConfiguracionPlataforma, Empresa, Plan, Usuario
from abasto_api.modelos.tecnicas import ClaveIdempotencia, TransicionPermitida

__all__ = [
    "AccesoSoporte",
    "AlertaPlataforma",
    "Auditoria",
    "Base",
    "CambioCorreo",
    "ClaveIdempotencia",
    "ConfiguracionPlataforma",
    "DispositivoConocido",
    "Empresa",
    "EnvioCorreo",
    "Feriado",
    "Invitacion",
    "Membresia",
    "MembresiaSucursal",
    "Notificacion",
    "SuscripcionPush",
    "Plan",
    "PlanAsignado",
    "PreferenciaAviso",
    "SolicitudPlanPago",
    "Sucursal",
    "TransicionPermitida",
    "Usuario",
    "abastin",
    "agenda",
    "auditoria",
    "canales",
    "companero",
    "cargas",
    "conectores",
    "compras",
    "equipo",
    "maestros",
    "motor_entradas",
    "panel_y_red",
    "notificaciones",
    "operacion",
    "planes_y_soporte",
    "plataforma",
    "tecnicas",
]
