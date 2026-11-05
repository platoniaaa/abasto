"""El enrutador del panel del fundador (07 RF-API-001.CA1, RF-API-002.CA4, 01 RF-ADM-001.CA3).

Toda ruta bajo `/api/v1/plataforma/` se monta con él: exige un super-admin con contexto de plataforma antes que otra cosa.
En B1 no tiene rutas propias; las agregan los bloques siguientes.
"""

from fastapi import APIRouter, Depends

from abasto_api.autenticacion.contexto import contexto_de_plataforma


def enrutador_de_plataforma() -> APIRouter:
    """Un enrutador `/plataforma` cuyas rutas exigen `contexto_de_plataforma`."""
    return APIRouter(prefix="/plataforma", dependencies=[Depends(contexto_de_plataforma)])
