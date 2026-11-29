"""Traducción de los errores de la base a errores del catálogo (07 RF-API-003.CA4; 06 RF-ARQ-006.CA6).

Se traduce por `sqlstate`, nunca por el texto del error, salvo el prefijo `TRANSICION_NO_PERMITIDA` de `P0001`, que fija 07
(RF-BD-002.CA2), y el mensaje `ULTIMO_ADMINISTRADOR` de `P0001` (RF-BD-010.CA2). Ningún texto de la base llega a la persona:
los mensajes de aquí son propios.
"""

import psycopg
from sqlalchemy.exc import DBAPIError
from sqlalchemy.exc import TimeoutError as TiempoDePoolAgotado

from abasto_api.errores.catalogo import CodigoError
from abasto_api.errores.excepciones import ErrorAbasto

PREFIJO_TRANSICION = "TRANSICION_NO_PERMITIDA"
MENSAJE_ULTIMO_ADMINISTRADOR = "ULTIMO_ADMINISTRADOR"
EMPRESA_ELIMINADA = "EMPRESA_ELIMINADA"
"""`app.rechazar_empresa_eliminada`: una escritura que llegó después de eliminada la empresa."""

_SQLSTATE_UNICIDAD = "23505"
_SQLSTATE_REFERENCIA = "23503"
_SQLSTATE_CHECK = "23514"
_SQLSTATE_FUERA_DE_RANGO = "22003"  # un número que no cabe en la columna (numeric(16,4), integer…)
_SQLSTATE_PRIVILEGIO = "42501"  # la política RLS rechaza la fila
_SQLSTATE_RAISE = "P0001"
_SQLSTATE_CONSULTA_CANCELADA = "57014"
_SQLSTATE_CRUCE = frozenset({"40P01", "40001"})
"""Dos transacciones se esperaban (deadlock) o no se pudieron ordenar (serialización): repetir la acción la resuelve."""
_SQLSTATE_BASE_NO_ACEPTA = frozenset({"57P01", "57P02", "57P03", "53300"})
"""Apagado del servidor, caída y "aún no acepta conexiones", y demasiadas conexiones."""
_CLASE_FALLA_DE_CONEXION = "08"

TEXTO_NUMERO_GRANDE = "Uno de los números es demasiado grande. Revisa los montos y las cantidades."
"""El respaldo de 22003: las entradas ya traen su tope (`esquemas.tipos`), pero un número que se escape no da un 500."""

_SERVICIO_BASE = {"servicio": "base"}
_CONSULTA_CANCELADA = {**_SERVICIO_BASE, "motivo": "tiempo"}
_CRUCE = {**_SERVICIO_BASE, "motivo": "concurrencia"}
"""La sentencia se pasó del límite de tiempo: las pantallas de solo lectura piden entonces acotar la consulta."""


def _original(exc: BaseException) -> BaseException:
    """El error del controlador, si `exc` es un envoltorio de SQLAlchemy."""
    if isinstance(exc, DBAPIError) and exc.orig is not None:
        return exc.orig
    return exc


def _servicio_no_disponible() -> ErrorAbasto:
    return ErrorAbasto(CodigoError.SERVICIO_NO_DISPONIBLE, detalle=_SERVICIO_BASE, alertar=True)


def _restriccion(original: BaseException) -> dict[str, object]:
    nombre = original.diag.constraint_name if isinstance(original, psycopg.Error) else None
    return {"restriccion": nombre} if nombre else {}


def traducir_error_bd(exc: BaseException) -> ErrorAbasto:
    """El `ErrorAbasto` que corresponde a un error de la base (o del pool).

    23505 → 409 `CONFLICTO_UNICIDAD`; 23503 → 422 `REFERENCIA_INVALIDA` (403 si es `EMPRESA_ELIMINADA`);
    23514 y 22003 (número fuera de rango) → 422 `VALIDACION`; `P0001` con prefijo
    `TRANSICION_NO_PERMITIDA` → 409; `P0001` con mensaje `ULTIMO_ADMINISTRADOR` → 409; 42501 → 404 `NO_ENCONTRADO` con alerta;
    consulta cancelada o base inalcanzable → 503 `SERVICIO_NO_DISPONIBLE` con `detalle.servicio = "base"` y alerta (la
    cancelada lleva además `detalle.motivo = "tiempo"`);
    40P01 (deadlock) y 40001 (serialización) → 503 `SERVICIO_NO_DISPONIBLE` con `detalle.motivo = "concurrencia"`, sin
    alerta: repetir la acción la resuelve;
    cualquier otro → 500 `ERROR_INTERNO` con alerta.
    """
    original = _original(exc)
    sqlstate = original.sqlstate if isinstance(original, psycopg.Error) else None
    if sqlstate == _SQLSTATE_UNICIDAD:
        return ErrorAbasto(
            CodigoError.CONFLICTO_UNICIDAD, mensaje="Ya existe un registro con esos datos.", detalle=_restriccion(original)
        )
    if sqlstate == _SQLSTATE_REFERENCIA:
        if isinstance(original, psycopg.Error) and original.diag.message_primary == EMPRESA_ELIMINADA:
            return ErrorAbasto(CodigoError.SIN_EMPRESA_ACTIVA)
        return ErrorAbasto(
            CodigoError.REFERENCIA_INVALIDA, mensaje="Uno de los datos que elegiste ya no existe o no está disponible."
        )
    if sqlstate == _SQLSTATE_CHECK:
        return ErrorAbasto(CodigoError.VALIDACION)
    if sqlstate == _SQLSTATE_FUERA_DE_RANGO:
        return ErrorAbasto(CodigoError.VALIDACION, mensaje=TEXTO_NUMERO_GRANDE)
    if sqlstate == _SQLSTATE_PRIVILEGIO:
        return ErrorAbasto(CodigoError.NO_ENCONTRADO, alertar=True)
    if sqlstate == _SQLSTATE_RAISE and isinstance(original, psycopg.Error):
        texto = original.diag.message_primary or str(original)
        if texto.startswith(PREFIJO_TRANSICION):
            return ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Esta acción no está disponible en el estado actual.")
        if texto == MENSAJE_ULTIMO_ADMINISTRADOR:
            return ErrorAbasto(CodigoError.ULTIMO_ADMINISTRADOR, mensaje="Tu empresa necesita al menos un Administrador activo.")
    if sqlstate in _SQLSTATE_CRUCE:
        return ErrorAbasto(
            CodigoError.SERVICIO_NO_DISPONIBLE,
            mensaje="Otra acción estaba usando los mismos datos. Inténtalo de nuevo.",
            detalle=_CRUCE,
        )
    if sqlstate == _SQLSTATE_CONSULTA_CANCELADA:
        return ErrorAbasto(CodigoError.SERVICIO_NO_DISPONIBLE, detalle=_CONSULTA_CANCELADA, alertar=True)
    if sqlstate in _SQLSTATE_BASE_NO_ACEPTA or (sqlstate is not None and sqlstate.startswith(_CLASE_FALLA_DE_CONEXION)):
        return _servicio_no_disponible()
    if isinstance(original, psycopg.OperationalError) and sqlstate is None:
        return _servicio_no_disponible()  # no hubo conexión: no hay SQLSTATE
    if isinstance(exc, TiempoDePoolAgotado):
        return _servicio_no_disponible()  # el pool no entregó una conexión a tiempo
    return ErrorAbasto(CodigoError.ERROR_INTERNO, alertar=True)
