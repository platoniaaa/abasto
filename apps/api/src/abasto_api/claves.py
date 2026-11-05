"""Claves de plataforma que la API lee de `configuracion_plataforma` (00 §8.6): pools, tiempos y concurrencia.

`por_defecto()` toma los valores de la semilla de las migraciones (nunca un número suelto en el código); `con_valores` aplica
encima los que la base tiene vigentes.
"""

from collections.abc import Mapping

from pydantic import BaseModel, ConfigDict

from abasto_api.semilla import valores_configuracion_semilla


class ClavesPlataforma(BaseModel):
    """Los valores de plataforma que usa la API al arrancar. Todos son enteros."""

    model_config = ConfigDict(frozen=True, strict=True, extra="ignore")

    api_pagina_defecto: int
    api_pagina_max: int
    api_reintento_despues_segundos: int
    bd_pool_api_max: int
    bd_pool_trabajador_max: int
    bd_timeout_api_segundos: int
    motor_concurrencia_por_instancia: int
    cargas_concurrencia_por_instancia: int
    correo_reintentos_max: int

    @classmethod
    def por_defecto(cls) -> ClavesPlataforma:
        """Los valores de la semilla de las migraciones."""
        return cls.model_validate(valores_configuracion_semilla())

    def con_valores(self, valores: Mapping[str, object]) -> ClavesPlataforma:
        """Una copia con `valores` encima. Ignora las claves que no son de esta clase; un tipo erróneo lanza `ValidationError`."""
        propios = {nombre: valor for nombre, valor in valores.items() if nombre in type(self).model_fields}
        return type(self).model_validate({**self.model_dump(), **propios})
