"""Configuración del proceso, leída solo de las variables de entorno (06 RF-SEG-014.CA4, RF-SEG-002.CA5, RF-ARQ-006.CA4).

`cargar_configuracion(None)` lee únicamente `os.environ`; nunca un archivo `.env`: las pruebas lo cargan desde
`infra/pruebas_comunes.py` y los procesos locales se arrancan con `uv run --env-file .env ...`. Un secreto que falta, o que vale
lo mismo que en `.env.example`, termina el proceso con un error que nombra la variable y nunca copia su valor.
"""

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal
from urllib.parse import parse_qsl, unquote, urlsplit

from pydantic import Field, SecretStr, ValidationError
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

from abasto_api.ubicaciones import RUTA_ENV_EJEMPLO

LARGO_MINIMO_CURSOR_CLAVE = 32
AMBIENTES_CON_VERIFICACION_COMPLETA = ("pruebas", "produccion")
AMBIENTES_CON_MONITOREO = ("pruebas", "produccion")
PARAMETROS_PROHIBIDOS = frozenset({"user", "host", "hostaddr", "options", "service"})
"""Parámetros de la consulta que libpq usa para sobrescribir usuario, destino o sesión de la URL."""
USUARIOS_PROHIBIDOS = frozenset({"postgres", "service_role", "anon", "authenticated"})


class ErrorConfiguracion(Exception):  # noqa: N818 -- el nombre lo fija la interfaz de la Tarea 8
    """La configuración no es válida. Nombra la variable y el motivo, nunca su valor."""

    def __init__(self, variable: str, motivo: str) -> None:
        super().__init__(motivo)
        self.variable = variable
        self.motivo = motivo


class Configuracion(BaseSettings):
    """Valores del proceso. Los secretos no tienen valor por defecto."""

    model_config = SettingsConfigDict(extra="ignore", populate_by_name=True, frozen=True)

    ambiente: Literal["local", "ci", "pruebas", "produccion"] = Field(validation_alias="ABASTO_AMBIENTE")
    version: str = Field(min_length=1, validation_alias="ABASTO_VERSION")
    bd_api_url: SecretStr = Field(validation_alias="BD_API_URL")
    bd_trabajador_url: SecretStr = Field(validation_alias="BD_TRABAJADOR_URL")
    cursor_clave_hmac: SecretStr = Field(min_length=LARGO_MINIMO_CURSOR_CLAVE, validation_alias="CURSOR_CLAVE_HMAC")
    sentry_dsn: SecretStr | None = Field(default=None, validation_alias="SENTRY_DSN_API")
    enlaces_clave: SecretStr | None = Field(
        default=None, min_length=LARGO_MINIMO_CURSOR_CLAVE, validation_alias="ABASTO_ENLACES_CLAVE"
    )
    """Firma los enlaces públicos del proveedor. Obligatoria y distinta de `CURSOR_CLAVE_HMAC` en pruebas y producción;
    en local y CI, si falta, se deriva de `CURSOR_CLAVE_HMAC` con una etiqueta propia (`enlace_proveedor.clave_de`)."""
    trabajador_en_proceso: bool = Field(default=False, validation_alias="TRABAJADOR_EN_PROCESO")
    web_origen: str | None = Field(default=None, min_length=1, validation_alias="ABASTO_WEB_ORIGEN")
    web_jwks_url: str | None = Field(default=None, min_length=1, validation_alias="ABASTO_WEB_JWKS_URL")
    segunda_clave_obligatoria: bool = Field(default=False, validation_alias="ABASTO_2FA_OBLIGATORIA")
    """B10: la API exige `mfa` en el token a Administradores y al panel. Vacía: `si` en pruebas y producción (como la web)."""

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (init_settings,)  # ni el entorno ni `.env`: `cargar_configuracion` pasa el mapa explícito

    @property
    def clave_enlaces_proveedor(self) -> SecretStr:
        """La clave de los enlaces del proveedor: `ABASTO_ENLACES_CLAVE` si está; si no (solo local y CI), la del cursor."""
        return self.enlaces_clave or self.cursor_clave_hmac


SECRETOS: frozenset[str] = frozenset(
    str(campo.validation_alias)
    for campo in Configuracion.model_fields.values()
    if campo.annotation in (SecretStr, SecretStr | None)
)
"""Nombres de las variables de entorno con `SecretStr`."""

_VARIABLES_OBLIGATORIAS = (
    "ABASTO_AMBIENTE",
    "BD_API_URL",
    "BD_TRABAJADOR_URL",
    "CURSOR_CLAVE_HMAC",
)
_VARIABLES_HTTPS = ("ABASTO_WEB_ORIGEN", "ABASTO_WEB_JWKS_URL")
"""Variables no secretas de la web: solo las exige quien verifica tokens (la API); en `pruebas` y `produccion` son `https://`."""
_ROL_POR_VARIABLE = (("BD_API_URL", "abasto_api"), ("BD_TRABAJADOR_URL", "abasto_worker"))
_BOOLEANOS = {"si": True, "no": False}


def _valor(entorno: Mapping[str, str], nombre: str) -> str | None:
    valor = entorno.get(nombre)
    return valor if valor else None


def _usuario_de(url: str) -> str | None:
    """El usuario de la URL, sin el sufijo `.<project_ref>` del pooler de Supabase."""
    try:
        usuario = urlsplit(url).username
    except ValueError:
        return None
    return unquote(usuario).partition(".")[0] if usuario else None


def _parametros_de(url: str) -> list[tuple[str, str]]:
    try:
        return parse_qsl(urlsplit(url).query, keep_blank_values=True)
    except ValueError:
        return []


def _problema_de_consulta(url: str) -> str | None:
    """Motivo por el que la consulta de la URL permitiría saltar la guarda de rol o de sslmode, o `None`."""
    nombres = [nombre.lower() for nombre, _ in _parametros_de(url)]
    if prohibido := sorted(set(nombres) & PARAMETROS_PROHIBIDOS):
        return f"no admite el parámetro {prohibido[0]} en la consulta"
    if repetido := sorted(n for n in set(nombres) if nombres.count(n) > 1):
        return f"no admite el parámetro {repetido[0]} repetido"
    return None


def _sslmode_de(url: str) -> str | None:
    """El único `sslmode` de la URL; `None` si falta o está repetido."""
    valores = [valor for nombre, valor in _parametros_de(url) if nombre.lower() == "sslmode"]
    return valores[0] if len(valores) == 1 else None


def _leer_ejemplo(ruta: Path) -> dict[str, str]:
    """`NOMBRE=valor` por línea de `.env.example`; sin el archivo (Render) no hay ejemplos que comparar."""
    if not ruta.is_file():
        return {}
    valores: dict[str, str] = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        nombre, igual, valor = linea.strip().partition("=")
        if igual and not nombre.startswith("#"):
            valores[nombre.strip()] = valor.strip().strip("\"'")
    return valores


def cargar_configuracion(
    entorno: Mapping[str, str] | None = None, ruta_ejemplo: Path = RUTA_ENV_EJEMPLO, *, verifica_tokens: bool = True
) -> Configuracion:
    """Construye la configuración; lanza `ErrorConfiguracion` si falta un secreto, vale lo del ejemplo o la URL no corresponde.

    `ABASTO_WEB_ORIGEN` y `ABASTO_WEB_JWKS_URL` solo se exigen con `verifica_tokens` (la API). El trabajador aparte no verifica
    tokens y las pasa en `False`; si vienen, igual se validan.
    """
    entorno = os.environ if entorno is None else entorno
    ejemplo = _leer_ejemplo(ruta_ejemplo)
    entrada: dict[str, Any] = {}
    for nombre in (*_VARIABLES_OBLIGATORIAS, *(_VARIABLES_HTTPS if verifica_tokens else ())):
        if _valor(entorno, nombre) is None:
            raise ErrorConfiguracion(nombre, f"Falta la variable de entorno {nombre}.")
    version = _valor(entorno, "ABASTO_VERSION") or _valor(entorno, "RENDER_GIT_COMMIT")
    if version is None:
        raise ErrorConfiguracion("ABASTO_VERSION", "Falta la variable de entorno ABASTO_VERSION.")
    entrada["ABASTO_VERSION"] = version
    for nombre in (
        "ABASTO_AMBIENTE",
        "BD_API_URL",
        "BD_TRABAJADOR_URL",
        "CURSOR_CLAVE_HMAC",
        "SENTRY_DSN_API",
        "ABASTO_ENLACES_CLAVE",
        *_VARIABLES_HTTPS,
    ):
        if (valor := _valor(entorno, nombre)) is not None:
            entrada[nombre] = valor
    for nombre in sorted(SECRETOS & entrada.keys()):
        if ejemplo.get(nombre) and entrada[nombre] == ejemplo[nombre]:
            raise ErrorConfiguracion(nombre, f"{nombre} tiene el valor de ejemplo de .env.example.")
    obligatoria = _valor(entorno, "ABASTO_2FA_OBLIGATORIA")
    if obligatoria is not None and obligatoria.strip().lower() not in _BOOLEANOS:
        raise ErrorConfiguracion("ABASTO_2FA_OBLIGATORIA", "ABASTO_2FA_OBLIGATORIA debe valer si o no.")
    # Voluntaria desde el 28-11-2026 (decisión del fundador): vacía vale `no` en todos los ambientes, como en la web.
    entrada["ABASTO_2FA_OBLIGATORIA"] = _BOOLEANOS[obligatoria.strip().lower()] if obligatoria is not None else False
    if (en_proceso := _valor(entorno, "TRABAJADOR_EN_PROCESO")) is not None:
        if en_proceso not in _BOOLEANOS:
            raise ErrorConfiguracion("TRABAJADOR_EN_PROCESO", "TRABAJADOR_EN_PROCESO debe valer si o no.")
        entrada["TRABAJADOR_EN_PROCESO"] = _BOOLEANOS[en_proceso]
    try:
        configuracion = Configuracion(**entrada)
    except ValidationError as error:
        primero = error.errors(include_input=False, include_url=False)[0]
        variable = str(primero["loc"][0])
        raise ErrorConfiguracion(variable, f"{variable} no es válida: {primero['msg']}.") from None
    _validar_conexiones(configuracion)
    _validar_origen_de_la_web(configuracion)
    _validar_clave_de_enlaces(configuracion)
    if configuracion.ambiente in AMBIENTES_CON_MONITOREO and configuracion.sentry_dsn is None:
        raise ErrorConfiguracion(
            "SENTRY_DSN_API", f"Falta la variable de entorno SENTRY_DSN_API en el ambiente {configuracion.ambiente}."
        )
    return configuracion


def _validar_clave_de_enlaces(configuracion: Configuracion) -> None:
    """En pruebas y producción los enlaces del proveedor tienen su propia clave: filtrar una no deja falsificar la otra."""
    if configuracion.ambiente not in AMBIENTES_CON_VERIFICACION_COMPLETA:
        return
    if configuracion.enlaces_clave is None:
        raise ErrorConfiguracion(
            "ABASTO_ENLACES_CLAVE", f"Falta la variable de entorno ABASTO_ENLACES_CLAVE en el ambiente {configuracion.ambiente}."
        )
    if configuracion.enlaces_clave.get_secret_value() == configuracion.cursor_clave_hmac.get_secret_value():
        raise ErrorConfiguracion("ABASTO_ENLACES_CLAVE", "ABASTO_ENLACES_CLAVE debe ser distinta de CURSOR_CLAVE_HMAC.")


def _validar_conexiones(configuracion: Configuracion) -> None:
    urls = {"BD_API_URL": configuracion.bd_api_url, "BD_TRABAJADOR_URL": configuracion.bd_trabajador_url}
    for variable, rol in _ROL_POR_VARIABLE:
        if (problema := _problema_de_consulta(urls[variable].get_secret_value())) is not None:
            raise ErrorConfiguracion(variable, f"{variable} {problema}.")
        usuario = _usuario_de(urls[variable].get_secret_value())
        if usuario != rol or usuario in USUARIOS_PROHIBIDOS:
            raise ErrorConfiguracion(variable, f"{variable} debe conectarse con {rol}.")
        if (
            configuracion.ambiente in AMBIENTES_CON_VERIFICACION_COMPLETA
            and _sslmode_de(urls[variable].get_secret_value()) != "verify-full"
        ):
            raise ErrorConfiguracion(
                variable, f"{variable} debe usar sslmode=verify-full en el ambiente {configuracion.ambiente}."
            )


def _validar_origen_de_la_web(configuracion: Configuracion) -> None:
    """En `pruebas` y `produccion`, el origen de la web y su JWKS van por `https://` (06 RF-ARQ-005.CA3)."""
    if configuracion.ambiente not in AMBIENTES_CON_VERIFICACION_COMPLETA:
        return
    valores = {"ABASTO_WEB_ORIGEN": configuracion.web_origen, "ABASTO_WEB_JWKS_URL": configuracion.web_jwks_url}
    for variable in _VARIABLES_HTTPS:
        if (valor := valores[variable]) is not None and not valor.startswith("https://"):
            raise ErrorConfiguracion(variable, f"{variable} debe empezar con https:// en el ambiente {configuracion.ambiente}.")
