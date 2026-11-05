"""Manejadores de excepciones: toda respuesta 4xx o 5xx de la API sale con el cuerpo único (07 RF-API-003.CA1).

`registrar_manejadores` cubre los errores del código (`ErrorAbasto`), los de validación de FastAPI, los que Starlette contesta
por su cuenta (ruta o método inexistentes, cuerpo muy grande), los de la base y todo lo no previsto. Ninguna respuesta lleva
trazas, SQL ni nombres de tablas (CA2; 06 RF-SEG-018.CA5).
"""

import logging
from collections.abc import Mapping, Sequence
from typing import Any

import psycopg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from abasto_api.claves import ClavesPlataforma
from abasto_api.errores.base_datos import traducir_error_bd
from abasto_api.errores.catalogo import ESTADO_HTTP, MENSAJE_POR_CAMPO, CodigoCampo, CodigoError
from abasto_api.errores.excepciones import CampoInvalido, ErrorAbasto
from abasto_api.monitoreo import capturar_excepcion
from abasto_api.solicitud import CABECERA_SOLICITUD, ruta_de, solicitud_o_nueva

_REGISTRO = logging.getLogger("abasto_api.errores")

CUERPO_MAX_MB = 1
"""Tamaño máximo de un cuerpo (06 RF-SEG-018.CA4), en el `detalle.maximo_mb` del 413 que Starlette levanta (decisión 13)."""

_ORIGENES_DE_PARAMETRO = frozenset({"body", "query", "path", "header", "cookie"})
_CAMPO_DEL_CUERPO = "cuerpo"


def campo_de_ubicacion(loc: Sequence[str | int]) -> str:
    """La ruta JSON de un campo a partir de la ubicación de Pydantic.

    `("body", "lineas", 2, "cantidad_unidades_compra")` → `"lineas[2].cantidad_unidades_compra"`. Se quita el origen
    (`body`, `query`, …); si no queda nada, el error es del cuerpo completo y el campo es `"cuerpo"`.
    """
    partes = list(loc)
    if partes and partes[0] in _ORIGENES_DE_PARAMETRO:
        partes = partes[1:]
    texto = ""
    for parte in partes:
        if isinstance(parte, int):
            texto += f"[{parte}]"
        else:
            texto += f".{parte}" if texto else str(parte)
    return texto or _CAMPO_DEL_CUERPO


def _codigo_de_campo(error: Mapping[str, Any]) -> CodigoCampo:
    tipo = str(error.get("type", ""))
    contexto = error.get("ctx") or {}
    if tipo == "missing":
        return CodigoCampo.REQUERIDO
    if tipo in ("greater_than", "greater_than_equal"):
        limite = contexto.get("gt" if tipo == "greater_than" else "ge")
        return CodigoCampo.DEBE_SER_POSITIVO if limite == 0 else CodigoCampo.FUERA_DE_RANGO
    if tipo.startswith(("greater_", "less_")):
        return CodigoCampo.FUERA_DE_RANGO
    if tipo in ("literal_error", "enum"):
        return CodigoCampo.VALOR_NO_PERMITIDO
    if tipo in ("extra_forbidden", "campo_no_permitido"):
        return CodigoCampo.CAMPO_NO_PERMITIDO
    return CodigoCampo.FORMATO_INVALIDO


def campos_de_validacion(errores: Sequence[Mapping[str, Any]]) -> list[CampoInvalido]:
    """Los `CampoInvalido` de los errores de Pydantic. El mensaje es nuestro: el de Pydantic va en inglés y puede traer datos."""
    campos: list[CampoInvalido] = []
    for error in errores:
        codigo = _codigo_de_campo(error)
        # Un JSON mal formado se ubica por posición dentro del texto: no es un campo, es el cuerpo completo.
        loc = () if error.get("type") == "json_invalid" else tuple(error.get("loc", ()))
        campos.append(CampoInvalido(campo=campo_de_ubicacion(loc), codigo=codigo, mensaje=MENSAJE_POR_CAMPO[codigo]))
    return campos


def cuerpo_de_error(error: ErrorAbasto, traza_id: str) -> dict[str, object]:
    """El cuerpo `{"error": {"codigo", "mensaje", "detalle", "campos", "traza_id"}}` de un error."""
    return {
        "error": {
            "codigo": error.codigo.value,
            "mensaje": error.texto(traza_id),
            "detalle": error.detalle,
            "campos": [campo.model_dump(mode="json") for campo in error.campos],
            "traza_id": traza_id,
        }
    }


def _alertar(causa: BaseException, solicitud: Request, traza_id: str) -> None:
    """Envía al monitoreo la causa de un error interno o de uno que pidió `alertar`, con el id de la solicitud como etiqueta."""
    capturar_excepcion(causa, traza_id, ruta_de(solicitud.scope))


def respuesta_de_error(error: ErrorAbasto, claves: ClavesPlataforma) -> JSONResponse:
    """La respuesta JSON de `error`, con el id de la solicitud y `Retry-After` en un 503 y en un error que dice cuánto esperar."""
    traza_id = solicitud_o_nueva()
    estado = ESTADO_HTTP[error.codigo]
    cabeceras = {CABECERA_SOLICITUD: traza_id}
    if estado == 503:
        espera = error.reintentar_en_segundos or claves.api_reintento_despues_segundos
        cabeceras["Retry-After"] = str(espera)
    elif error.reintentar_en_segundos is not None:  # el 429 de la tasa dice cuánto esperar (06 RF-SEG-017.CA3)
        cabeceras["Retry-After"] = str(error.reintentar_en_segundos)
    return JSONResponse(cuerpo_de_error(error, traza_id), status_code=estado, headers=cabeceras)


def _error_de_http(exc: StarletteHTTPException) -> ErrorAbasto:
    """Lo que Starlette contesta por su cuenta: 404 y 405 → `NO_ENCONTRADO` (decisión 13); 413 → `ARCHIVO_DEMASIADO_GRANDE`."""
    if exc.status_code in (404, 405):
        return ErrorAbasto(CodigoError.NO_ENCONTRADO)
    if exc.status_code == 413:
        return ErrorAbasto(CodigoError.ARCHIVO_DEMASIADO_GRANDE, detalle={"maximo_mb": CUERPO_MAX_MB})
    if exc.status_code in (400, 422):
        return ErrorAbasto(
            CodigoError.VALIDACION,
            campos=[
                CampoInvalido(
                    campo=_CAMPO_DEL_CUERPO,
                    codigo=CodigoCampo.FORMATO_INVALIDO,
                    mensaje=MENSAJE_POR_CAMPO[CodigoCampo.FORMATO_INVALIDO],
                )
            ],
        )
    return ErrorAbasto(CodigoError.ERROR_INTERNO, alertar=True)


def registrar_manejadores(app: FastAPI, claves: ClavesPlataforma) -> None:
    """Instala los manejadores del formato único de error en `app`.

    `claves` da el `Retry-After` por defecto de un 503; si `app.state.claves` existe (la aplicación las relee de la base),
    manda esa.
    """

    def vigentes(solicitud: Request) -> ClavesPlataforma:
        propias = getattr(solicitud.app.state, "claves", None)
        return propias if isinstance(propias, ClavesPlataforma) else claves

    async def al_fallar_abasto(solicitud: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, ErrorAbasto)
        if exc.alertar:
            _alertar(exc, solicitud, solicitud_o_nueva())
        return respuesta_de_error(exc, vigentes(solicitud))

    async def al_fallar_validacion(solicitud: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, RequestValidationError)
        return respuesta_de_error(
            ErrorAbasto(CodigoError.VALIDACION, campos=campos_de_validacion(exc.errors())), vigentes(solicitud)
        )

    async def al_fallar_http(solicitud: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, StarletteHTTPException)
        error = _error_de_http(exc)
        if error.alertar:
            _alertar(exc, solicitud, solicitud_o_nueva())
        return respuesta_de_error(error, vigentes(solicitud))

    async def al_fallar_la_base(solicitud: Request, exc: Exception) -> JSONResponse:
        error = traducir_error_bd(exc)
        if error.alertar:
            # Solo el tipo y el SQLSTATE: el texto de la base puede traer SQL y datos. El monitoreo tampoco lleva el texto.
            original = getattr(exc, "orig", exc)
            _REGISTRO.error(
                "Error de base traducido a %s (%s, sqlstate %s)",
                error.codigo.value,
                type(original).__name__,
                getattr(original, "sqlstate", None),
            )
            _alertar(exc, solicitud, solicitud_o_nueva())
        return respuesta_de_error(error, vigentes(solicitud))

    async def al_fallar_lo_no_previsto(solicitud: Request, exc: Exception) -> JSONResponse:
        # Starlette vuelve a lanzar la excepción tras responder: el servidor registra su traza, que no sale en el cuerpo.
        _alertar(exc, solicitud, solicitud_o_nueva())
        return respuesta_de_error(ErrorAbasto(CodigoError.ERROR_INTERNO, alertar=True), vigentes(solicitud))

    app.add_exception_handler(ErrorAbasto, al_fallar_abasto)
    app.add_exception_handler(RequestValidationError, al_fallar_validacion)
    app.add_exception_handler(StarletteHTTPException, al_fallar_http)
    app.add_exception_handler(psycopg.Error, al_fallar_la_base)
    app.add_exception_handler(SQLAlchemyError, al_fallar_la_base)
    app.add_exception_handler(Exception, al_fallar_lo_no_previsto)
