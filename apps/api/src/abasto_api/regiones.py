"""Las 16 regiones de Chile con su código ISO 3166-2:CL (01 RF-PLAT-020.CA2)."""

from collections.abc import Mapping
from types import MappingProxyType

REGIONES_DE_CHILE: Mapping[str, str] = MappingProxyType(
    {
        "CL-AP": "Arica y Parinacota",
        "CL-TA": "Tarapacá",
        "CL-AN": "Antofagasta",
        "CL-AT": "Atacama",
        "CL-CO": "Coquimbo",
        "CL-VS": "Valparaíso",
        "CL-RM": "Metropolitana de Santiago",
        "CL-LI": "Libertador General Bernardo O'Higgins",
        "CL-ML": "Maule",
        "CL-NB": "Ñuble",
        "CL-BI": "Biobío",
        "CL-AR": "La Araucanía",
        "CL-LR": "Los Ríos",
        "CL-LL": "Los Lagos",
        "CL-AI": "Aysén del General Carlos Ibáñez del Campo",
        "CL-MA": "Magallanes y de la Antártica Chilena",
    }
)
