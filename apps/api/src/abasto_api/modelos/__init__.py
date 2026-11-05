"""Modelos de SQLAlchemy de `abasto`. Cada módulo de modelos se importa aquí para registrarse en `Base.metadata`."""

from abasto_api.modelos import equipo, maestros, planes_y_soporte, plataforma, tecnicas
from abasto_api.modelos.base import Base
from abasto_api.modelos.equipo import CambioCorreo, Invitacion, Membresia, MembresiaSucursal, PreferenciaAviso, Sucursal
from abasto_api.modelos.maestros import Feriado
from abasto_api.modelos.planes_y_soporte import AccesoSoporte, AlertaPlataforma, PlanAsignado, SolicitudPlanPago
from abasto_api.modelos.plataforma import ConfiguracionPlataforma, Empresa, Plan, Usuario
from abasto_api.modelos.tecnicas import TransicionPermitida

__all__ = [
    "AccesoSoporte",
    "AlertaPlataforma",
    "Base",
    "CambioCorreo",
    "ConfiguracionPlataforma",
    "Empresa",
    "Feriado",
    "Invitacion",
    "Membresia",
    "MembresiaSucursal",
    "Plan",
    "PlanAsignado",
    "PreferenciaAviso",
    "SolicitudPlanPago",
    "Sucursal",
    "TransicionPermitida",
    "Usuario",
    "equipo",
    "maestros",
    "planes_y_soporte",
    "plataforma",
    "tecnicas",
]
