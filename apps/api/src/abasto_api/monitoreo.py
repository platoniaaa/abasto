"""Monitoreo de errores con Sentry: opciones del SDK y filtro de datos personales (06 RF-OPS-003).

Sin DSN no se envía nada (local y CI). Un monitoreo caído nunca detiene la API (06 RF-ARQ-001.CA6): el SDK envía desde un hilo
aparte y una falla al iniciarlo solo queda en el registro. El filtro hace lo mismo que `limpiarEventoWeb` de la web, con los
mismos casos de prueba para el enmascarado.
"""

import logging
import re
from collections.abc import Callable
from typing import Any, cast

import sentry_sdk
from sentry_sdk.integrations.logging import LoggingIntegration

from abasto_api.config import Configuracion
from abasto_api.privacidad import enmascarar_texto
from abasto_api.registros import empresa_actual, usuario_actual

_REGISTRO = logging.getLogger("abasto_api.monitoreo")

ETIQUETAS_PERMITIDAS = frozenset({"empresa_id", "usuario_id", "solicitud_id", "trabajo", "ruta"})
"""Etiquetas que un evento puede llevar (06 RF-OPS-003.CA2)."""

# Muestreo de trazas: 10 % en producción y 100 % en el resto (06 RF-OPS-003.CA3, [PROPUESTA]).
_TASA_TRAZAS_PRODUCCION = 0.1
_TASA_TRAZAS_OTROS_AMBIENTES = 1.0

_CAMPOS_DE_SOLICITUD = frozenset({"url", "method"})
_CLAVES_SIN_TOCAR = frozenset(
    {"type", "sdk", "modules", "debug_meta", "event_id", "timestamp", "start_timestamp", "platform", "level", "_meta"}
)
_CLAVES_PROHIBIDAS = frozenset(
    {
        "authorization",
        "cookie",
        "cookies",
        "set-cookie",
        "x-api-key",
        "x-goog-api-key",
        "query_string",
        "http.query",
        "url.query",
        "extra",
    }
)
"""Claves que no salen en ningún lugar del evento. `extra` es de datos que agrega el código, que aquí no se necesitan."""
_CLAVES_DE_TRAMO_PROHIBIDAS = frozenset({"db.params", "db.query.parameters"})

_NADA: Any = {"mode": "off"}
_RECOLECCION_DE_DATOS: Any = {
    "user_info": False,
    "cookies": _NADA,
    "http_headers": {"request": _NADA},
    "http_bodies": [],
    "url_query_params": _NADA,
    "gen_ai": {"inputs": False, "outputs": False},
    "database_query_data": False,
    "queues": False,
    "stack_frame_variables": False,
}
"""Lo que el SDK recoge por su cuenta: nada de personas, cookies, cabeceras, cuerpos, consultas ni variables locales."""

_FORMA_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE)
_FORMA_CODIGO = re.compile(r"^[A-Z][A-Z0-9_.-]{1,63}$")
_TIPOS_DE_VALIDACION = frozenset({"RequestValidationError", "ResponseValidationError", "ValidationError"})


def _limpiar_valor(valor: Any) -> Any:
    """Copia de `valor` con todo texto enmascarado y sin las claves prohibidas."""
    if isinstance(valor, str):
        return enmascarar_texto(valor)
    if isinstance(valor, dict):
        return {k: _limpiar_valor(v) for k, v in valor.items() if str(k).lower() not in _CLAVES_PROHIBIDAS}
    if isinstance(valor, list | tuple):
        return [_limpiar_valor(v) for v in valor]
    return valor


def _solo(objeto: dict[str, Any], permitidos: frozenset[str]) -> dict[str, Any]:
    return {k: v for k, v in objeto.items() if k in permitidos}


def _limpiar_solicitud(solicitud: Any) -> Any:
    """De la solicitud quedan `url` y `method`, sin consulta ni fragmento."""
    return _limpiar_valor(_solo(solicitud, _CAMPOS_DE_SOLICITUD)) if isinstance(solicitud, dict) else _limpiar_valor(solicitud)


def _limpiar_usuario(usuario: Any) -> Any:
    """Del usuario solo queda su id, y solo si es un UUID: el correo, el nombre y la IP salen."""
    identificador = usuario.get("id") if isinstance(usuario, dict) else None
    return {"id": identificador} if isinstance(identificador, str) and _FORMA_UUID.match(identificador) else None


def _limpiar_etiquetas(etiquetas: Any) -> Any:
    """De las etiquetas quedan las permitidas; `usuario_id` solo si es un UUID."""
    if not isinstance(etiquetas, dict):
        return None
    permitidas = _solo(etiquetas, ETIQUETAS_PERMITIDAS)
    usuario = permitidas.get("usuario_id")
    if usuario is not None and not (isinstance(usuario, str) and _FORMA_UUID.match(usuario)):
        del permitidas["usuario_id"]
    return _limpiar_valor(permitidas) or None


def _sin_variables(traza: Any) -> Any:
    """La traza sin las variables locales de cada marco, aunque el SDK las llegara a recoger: podrían llevar una clave."""
    if not isinstance(traza, dict) or not isinstance(traza.get("frames"), list):
        return traza
    marcos = [{k: v for k, v in m.items() if k != "vars"} if isinstance(m, dict) else m for m in traza["frames"]]
    return {**traza, "frames": marcos}


def _limpiar_excepcion(excepcion: Any) -> Any:
    """Una excepción con el texto reemplazado por su tipo (y su código, si el texto es uno); la traza de pila no cambia."""
    if not isinstance(excepcion, dict):
        return _limpiar_valor(excepcion)
    traza = excepcion.get("stacktrace")
    resto = {k: v for k, v in excepcion.items() if k != "stacktrace"}
    tipo = enmascarar_texto(resto["type"]) if isinstance(resto.get("type"), str) and resto["type"] else "Error"
    if "value" in resto:
        valor = resto["value"]
        if tipo in _TIPOS_DE_VALIDACION:
            resto["value"] = f"VALIDACION · {tipo}"
        else:
            resto["value"] = f"{tipo} [{valor}]" if isinstance(valor, str) and _FORMA_CODIGO.match(valor) else tipo
    limpio: dict[str, Any] = _limpiar_valor(resto)
    if traza is not None:
        limpio["stacktrace"] = _sin_variables(traza)
    return limpio


def _limpiar_excepciones(excepciones: Any) -> Any:
    if not isinstance(excepciones, dict) or not isinstance(excepciones.get("values"), list):
        return _limpiar_valor(excepciones)
    resto = {k: v for k, v in excepciones.items() if k != "values"}
    return {**_limpiar_valor(resto), "values": [_limpiar_excepcion(e) for e in excepciones["values"]]}


def _limpiar_hilos(hilos: Any) -> Any:
    """Los hilos del proceso, con la traza de cada uno sin variables locales."""
    if not isinstance(hilos, dict) or not isinstance(hilos.get("values"), list):
        return _limpiar_valor(hilos)
    valores = [{**h, "stacktrace": _sin_variables(h["stacktrace"])} if "stacktrace" in h else h for h in hilos["values"]]
    return _limpiar_valor({**hilos, "values": valores})


_LIMPIEZA_POR_CLAVE: dict[str, Callable[[Any], Any]] = {
    "request": _limpiar_solicitud,
    "user": _limpiar_usuario,
    "tags": _limpiar_etiquetas,
    "threads": _limpiar_hilos,
    "exception": _limpiar_excepciones,
}


def limpiar_evento(evento: dict[str, Any], pista: dict[str, Any]) -> dict[str, Any] | None:
    """`before_send`: devuelve una copia del evento sin datos personales (06 RF-OPS-003.CA2). No modifica el recibido.

    - La solicitud conserva solo `url` y `method`, sin consulta ni fragmento; las cookies, cabeceras y cuerpo salen.
    - Todo texto (mensaje, migas de pan, contextos, etiquetas) sale con los correos, RUT y teléfonos enmascarados; `extra` sale.
    - El texto de cada excepción es su tipo (`VALIDACION · <tipo>` en un error de validación); la traza de pila se conserva
      sin variables locales.
    - `user` solo lleva `id` (UUID) y las etiquetas solo las de `ETIQUETAS_PERMITIDAS`.
    """
    limpio: dict[str, Any] = {}
    for clave, contenido in evento.items():
        if clave in _CLAVES_SIN_TOCAR:
            valor = contenido
        elif clave in _LIMPIEZA_POR_CLAVE:
            valor = _LIMPIEZA_POR_CLAVE[clave](contenido)
        elif clave.lower() in _CLAVES_PROHIBIDAS:
            continue
        else:
            valor = _limpiar_valor(contenido)
        if valor is not None:
            limpio[clave] = valor
    return limpio


def limpiar_transaccion(evento: dict[str, Any], pista: dict[str, Any]) -> dict[str, Any] | None:
    """`before_send_transaction`: como `limpiar_evento` y, además, sin los parámetros SQL de los tramos ni `query_string`.

    Quita de cada tramo las claves `db.params` y `db.query.parameters`, y deja en `None` el `query_string` de la solicitud.
    """
    limpio = limpiar_evento(evento, pista)
    if limpio is None:
        return None
    for tramo in limpio.get("spans") or []:
        if isinstance(tramo, dict):
            for datos in (tramo, tramo.get("data")):
                if isinstance(datos, dict):
                    for clave in _CLAVES_DE_TRAMO_PROHIBIDAS & datos.keys():
                        del datos[clave]
    if isinstance(limpio.get("request"), dict):
        limpio["request"]["query_string"] = None
    return limpio


def iniciar_monitoreo(config: Configuracion) -> bool:
    """Inicia Sentry con las opciones de privacidad de la API. `False` si no hay DSN o si el SDK no pudo iniciar.

    Sin datos personales ni comerciales: sin PII por defecto, sin variables locales, sin cuerpos de petición. Los errores se
    capturan a propósito (`capturar_excepcion`), así que los registros no generan eventos por su cuenta.
    """
    if config.sentry_dsn is None:
        return False
    try:
        sentry_sdk.init(
            dsn=config.sentry_dsn.get_secret_value(),
            environment=config.ambiente,
            release=config.version,
            send_default_pii=False,
            include_local_variables=False,
            max_request_body_size="never",
            data_collection=_RECOLECCION_DE_DATOS,
            traces_sample_rate=_TASA_TRAZAS_PRODUCCION if config.ambiente == "produccion" else _TASA_TRAZAS_OTROS_AMBIENTES,
            before_send=cast("Any", limpiar_evento),  # el SDK tipa el evento como TypedDict; el filtro lo trata como dict
            before_send_transaction=cast("Any", limpiar_transaccion),
            integrations=[LoggingIntegration(level=None, event_level=None)],
        )
    except Exception as error:  # noqa: BLE001 -- un monitoreo que no inicia no puede detener la API
        _REGISTRO.warning("El monitoreo no inició (%s); la API sigue sin él.", type(error).__name__)
        return False
    return True


def capturar_excepcion(error: BaseException, solicitud_id: str | None = None, ruta: str | None = None) -> None:
    """Envía `error` al monitoreo con las etiquetas de la solicitud (`solicitud_id`, `ruta`, y empresa y usuario si se conocen).

    No hace nada si el monitoreo no está iniciado, y nunca lanza: capturar un error no puede causar otro.
    """
    if not sentry_sdk.is_initialized():
        return
    try:
        with sentry_sdk.new_scope() as escena:
            etiquetas = {
                "solicitud_id": solicitud_id,
                "ruta": ruta,
                "empresa_id": empresa_actual.get(),
                "usuario_id": usuario_actual.get(),
            }
            for nombre, valor in etiquetas.items():
                if valor:
                    escena.set_tag(nombre, valor)
            sentry_sdk.capture_exception(error)
    except Exception:  # noqa: BLE001 -- capturar un error no puede causar otro
        _REGISTRO.warning("No se pudo enviar un error al monitoreo.")
