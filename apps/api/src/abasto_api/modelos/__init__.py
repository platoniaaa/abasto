"""Modelos de SQLAlchemy de `abasto`. Cada módulo de modelos se importa aquí para registrarse en `Base.metadata`."""

from abasto_api.modelos import maestros, plataforma, tecnicas
from abasto_api.modelos.base import Base
from abasto_api.modelos.maestros import Feriado
from abasto_api.modelos.plataforma import ConfiguracionPlataforma, Plan
from abasto_api.modelos.tecnicas import TransicionPermitida

__all__ = ["Base", "ConfiguracionPlataforma", "Feriado", "Plan", "TransicionPermitida", "maestros", "plataforma", "tecnicas"]
