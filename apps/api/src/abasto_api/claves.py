"""Claves de plataforma que la API lee de `configuracion_plataforma` (00 §8.6): pools, tiempos y concurrencia.

`por_defecto()` toma los valores de la semilla de las migraciones (nunca un número suelto en el código); `con_valores` aplica
encima los que la base tiene vigentes.
"""

from collections.abc import Mapping
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict

from abasto_api.semilla import valores_configuracion_semilla

if TYPE_CHECKING:
    from abasto_api.autenticacion.tasa import LimiteTasa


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


class ClavesSolicitud(BaseModel):
    """Los valores de plataforma que la API lee en cada solicitud: límites de tasa, reautenticación y actividad (00 §8.6).

    Se releen de la base a lo más cada `RECARGA_CLAVES_SEGUNDOS` (`CacheClavesSolicitud`): un cambio rige en 5 min o menos.
    """

    model_config = ConfigDict(frozen=True, strict=True, extra="ignore")

    tasas: Mapping[str, int]
    reautenticacion_vigencia_minutos: int
    actividad_resolucion_minutos: int

    @classmethod
    def por_defecto(cls) -> ClavesSolicitud:
        """Los valores de la semilla de las migraciones."""
        from abasto_api.autenticacion.tasa import claves_tasa_de_la_api

        valores = valores_configuracion_semilla()
        return cls.model_validate({**_enteros_propios(valores), "tasas": claves_tasa_de_la_api(valores)})

    @classmethod
    def nombres(cls) -> tuple[str, ...]:
        """Las claves de `configuracion_plataforma` que esta clase lee: los límites de tasa y las dos propias."""
        from abasto_api.autenticacion.tasa import claves_tasa_de_la_api

        return (*sorted(claves_tasa_de_la_api(valores_configuracion_semilla())), *_NOMBRES_PROPIOS)

    def con_valores(self, valores: Mapping[str, object]) -> ClavesSolicitud:
        """Una copia con `valores` encima. Ignora las claves que no son de esta clase; un tipo erróneo lanza `ValidationError`."""
        from abasto_api.autenticacion.tasa import claves_tasa_de_la_api

        tasas = {**self.tasas, **claves_tasa_de_la_api(valores)}
        return type(self).model_validate({**self.model_dump(), **_enteros_propios(valores), "tasas": tasas})

    def limite(self, clave: str) -> LimiteTasa:
        """El `LimiteTasa` de `clave`; `KeyError` si no es un límite de la API."""
        from abasto_api.autenticacion.tasa import LimiteTasa, ventana_de

        return LimiteTasa(clave=clave, limite=self.tasas[clave], ventana_segundos=ventana_de(clave))


_NOMBRES_PROPIOS = ("reautenticacion_vigencia_minutos", "actividad_resolucion_minutos")


def _enteros_propios(valores: Mapping[str, object]) -> dict[str, object]:
    return {nombre: valores[nombre] for nombre in _NOMBRES_PROPIOS if nombre in valores}
