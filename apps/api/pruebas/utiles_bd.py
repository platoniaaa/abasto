"""Utilidades de las pruebas con base de datos: las URL de cada rol contra una base del clúster del ambiente."""

import os
from collections.abc import Mapping
from dataclasses import dataclass

from infra.local.bd_local import url_de_rol


@dataclass(frozen=True)
class UrlsBase:
    """Una URL libpq por rol contra la base `nombre`.

    `admin` conecta como `postgres`, el superusuario del clúster, y salta toda RLS: es solo para preparar fixtures y leer el
    catálogo (crear bases y roles, `pg_authid`). Nunca sirve para comprobar lo que ve la aplicación ni una prueba de aislamiento
    entre empresas: esas usan `api`, `trabajador` o `auth`, que no saltan RLS.
    """

    nombre: str
    admin: str
    migraciones: str
    api: str
    trabajador: str
    auth: str


def urls_base(nombre: str, entorno: Mapping[str, str] = os.environ) -> UrlsBase:
    """Una URL libpq por rol contra la base `nombre`. Lanza `KeyError` con el nombre de la variable que falte en `entorno`.

    Ver `UrlsBase.admin` para el alcance de la URL de administración.
    """
    host, puerto = entorno["BD_HOST"], entorno["BD_PUERTO"]

    def url(usuario: str, variable: str) -> str:
        return url_de_rol(usuario, entorno[variable], host, puerto, nombre)

    return UrlsBase(
        nombre=nombre,
        admin=url("postgres", "BD_CLAVE_POSTGRES"),
        migraciones=url("abasto_migraciones", "BD_CLAVE_ABASTO_MIGRACIONES"),
        api=url("abasto_api", "BD_CLAVE_ABASTO_API"),
        trabajador=url("abasto_worker", "BD_CLAVE_ABASTO_WORKER"),
        auth=url("abasto_auth", "BD_CLAVE_ABASTO_AUTH"),
    )
