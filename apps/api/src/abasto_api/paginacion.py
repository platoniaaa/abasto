"""Paginación por cursor firmado, filtros, rangos, orden y búsqueda de las listas (07 RF-API-004).

Cada ruta de lista declara una `EspecificacionLista` y usa estas funciones, en este orden:

1. `leer_parametros` valida la consulta HTTP (422 `VALIDACION` con todos los campos malos).
2. `aplicar` agrega a la consulta los filtros, el orden y el cursor, y pide una fila más que el límite (422 `CURSOR_INVALIDO`
   si el cursor es ajeno).
3. `consulta_total` arma el conteo con los mismos filtros (salvo que la lista no cuente: `total_nulo`).
4. `armar_pagina` calcula `pagina` y `filas_de_la_pagina` recorta la fila de sobra.

Una lista que además suma todo el filtro puede reemplazar 2 y 3 por `filtrada` en una CTE y `aplicar_a_filtradas` sobre ella,
para que la página y las sumas salgan de las mismas filas en una sola sentencia.

La consulta que se pasa a `aplicar` debe traer, entre sus columnas, la columna de cada campo de orden y `columna_id`, y los
campos de orden no deben admitir NULL: el cursor guarda el último valor de orden y el último id.

El cursor es `base64url(json)` + `"."` + `base64url(hmac_sha256(clave, json))`. El json lleva un resumen de los filtros, los
rangos, la búsqueda y el orden de la consulta (`h`) y el último valor de orden y el último id (`v`): un cursor alterado, de otra
consulta o firmado con otra clave se rechaza. El límite no entra en el resumen, así que puede cambiar entre páginas.
"""

import base64
import binascii
import hashlib
import hmac
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import ColumnElement, FromClause, Row, Select, Text, cast, func, literal, select, tuple_

from abasto_api.claves import ClavesPlataforma
from abasto_api.errores import CampoInvalido, CodigoCampo, CodigoError, ErrorAbasto
from abasto_api.errores.catalogo import MENSAJE_POR_CAMPO
from abasto_api.esquemas.base import ModeloSalida

MAX_VALORES_POR_FILTRO = 100
"""Valores separados por coma que admite un filtro (07 RF-API-004.CA6). El requisito fija el número; no es una clave de 00 §8."""

MIN_LARGO_BUSQUEDA = 2
"""Largo mínimo de `q` (07 RF-API-004.CA6). El requisito fija el número; no es una clave de 00 §8."""

_PARAMETROS_PROPIOS = ("limite", "cursor", "orden", "q")
_ESCAPE_ILIKE = "\\"
_BYTE_NULO = chr(0)
"""PostgreSQL no lo admite en un texto: sin rechazarlo aquí, la consulta falla con un 500."""


@dataclass(frozen=True)
class EspecificacionLista:
    """Qué admite una ruta de lista: por qué campos se ordena, filtra, rangea y busca, y cómo se desempata.

    Cada mapa va de nombre público (el de la consulta HTTP) a la columna que lo respalda. `total_nulo` es para `auditoria`,
    `notificaciones` y los mensajes de una conversación, donde `pagina.total` es nulo (07 RF-API-004.CA2).
    """

    campos_orden: Mapping[str, ColumnElement[Any]]
    orden_defecto: str
    filtros: Mapping[str, ColumnElement[Any]]
    rangos: Mapping[str, ColumnElement[Any]]
    campos_q: Sequence[ColumnElement[Any]]
    columna_id: ColumnElement[Any]
    total_nulo: bool = False
    campo_numero: ColumnElement[Any] | None = None
    """Un número entero que también se busca con `q`: un número más corto que `MIN_LARGO_BUSQUEDA` (la orden 7) se busca
    exacto en esta columna, sin calzar con otros que lo contengan (la 17)."""


def numero_corto(q: str, especificacion: EspecificacionLista) -> bool:
    return especificacion.campo_numero is not None and len(q) < MIN_LARGO_BUSQUEDA and q.isascii() and q.isdigit()


class ParametrosLista(BaseModel):
    """Los parámetros de una lista ya validados. `orden` lleva el signo `-` si es descendente."""

    limite: int
    cursor: str | None
    orden: str
    filtros: dict[str, list[str]]
    desde: dict[str, str]
    hasta: dict[str, str]
    q: str | None
    propios: dict[str, list[str]] = {}
    """Los parámetros que la ruta lee y aplica a la consulta ella misma (`leer_parametros` no los conoce): van en el
    resumen del cursor para que uno de otra consulta no sirva."""


class Pagina(ModeloSalida):
    """El bloque `pagina` de la respuesta de una lista."""

    limite: int
    siguiente_cursor: str | None
    total: int | None


class RespuestaLista[T](ModeloSalida):
    """`{"datos": [...], "pagina": {...}}` (07 RF-API-001.CA5)."""

    datos: list[T]
    pagina: Pagina


# ---------------------------------------------------------------------------------------------------------------------------
# Valores de texto <-> valores de columna
# ---------------------------------------------------------------------------------------------------------------------------


def _tipo_python(columna: ColumnElement[Any]) -> type:
    try:
        return columna.type.python_type
    except NotImplementedError:
        return str


def _convertir(columna: ColumnElement[Any], texto: str) -> Any:
    """El valor de `texto` en el tipo de `columna`. Lanza `ValueError` si no tiene el formato del tipo."""
    tipo = _tipo_python(columna)
    try:
        if tipo is bool:
            if texto.lower() in ("true", "1"):
                return True
            if texto.lower() in ("false", "0"):
                return False
            raise ValueError(texto)
        if tipo is UUID:
            return UUID(texto)
        if tipo is int:
            return int(texto)
        if tipo is Decimal:
            valor = Decimal(texto)
            if not valor.is_finite():
                raise ValueError(texto)
            return valor
        if tipo is datetime:
            instante = datetime.fromisoformat(texto)
            if getattr(columna.type, "timezone", False) and instante.tzinfo is None:
                raise ValueError(texto)
            return instante
        if tipo is date:
            return date.fromisoformat(texto)
    except ArithmeticError as error:  # Decimal inválido
        raise ValueError(texto) from error
    return texto


def _a_texto(valor: Any) -> str:
    if isinstance(valor, bool):
        return "true" if valor else "false"
    if isinstance(valor, datetime | date):
        return valor.isoformat()
    return str(valor)


# ---------------------------------------------------------------------------------------------------------------------------
# Lectura de la consulta HTTP
# ---------------------------------------------------------------------------------------------------------------------------


def _invalido(campo: str, codigo: CodigoCampo) -> CampoInvalido:
    return CampoInvalido(campo=campo, codigo=codigo, mensaje=MENSAJE_POR_CAMPO[codigo])


def _nombre_de_orden(orden: str) -> tuple[str, bool]:
    """`("nombre", descendente)` a partir de `"nombre"` o `"-nombre"`."""
    return (orden[1:], True) if orden.startswith("-") else (orden, False)


def leer_parametros(
    consulta: Mapping[str, str], especificacion: EspecificacionLista, claves: ClavesPlataforma
) -> ParametrosLista:
    """Valida la consulta HTTP de una lista (07 RF-API-004.CA1, CA3, CA5 y CA6).

    Lanza `ErrorAbasto(VALIDACION)` con un `CampoInvalido` por cada parámetro malo: `limite` fuera de `1..api_pagina_max`,
    `orden` que no es un campo de la ruta, un parámetro que la ruta no conoce, `q` de menos de 2 caracteres, más de 100 valores en
    un filtro o un valor que no tiene el formato de su columna.
    """
    errores: list[CampoInvalido] = []
    permitidos = set(_PARAMETROS_PROPIOS) | set(especificacion.filtros)
    for nombre in especificacion.rangos:
        permitidos |= {f"{nombre}_desde", f"{nombre}_hasta"}
    for nombre in consulta:
        if nombre not in permitidos or (nombre == "q" and not especificacion.campos_q):
            errores.append(_invalido(nombre, CodigoCampo.CAMPO_NO_PERMITIDO))

    limite = claves.api_pagina_defecto
    if "limite" in consulta:
        try:
            limite = int(consulta["limite"])
        except ValueError:
            errores.append(_invalido("limite", CodigoCampo.FORMATO_INVALIDO))
        else:
            if not 1 <= limite <= claves.api_pagina_max:
                errores.append(_invalido("limite", CodigoCampo.FUERA_DE_RANGO))

    orden = consulta.get("orden", especificacion.orden_defecto)
    if _nombre_de_orden(orden)[0] not in especificacion.campos_orden:
        errores.append(_invalido("orden", CodigoCampo.VALOR_NO_PERMITIDO))

    q: str | None = None
    if "q" in consulta and especificacion.campos_q:
        q = consulta["q"].strip()
        if len(q) < MIN_LARGO_BUSQUEDA and not numero_corto(q, especificacion):
            errores.append(_invalido("q", CodigoCampo.FUERA_DE_RANGO))
        elif _BYTE_NULO in q:
            errores.append(_invalido("q", CodigoCampo.FORMATO_INVALIDO))

    filtros: dict[str, list[str]] = {}
    for nombre, columna in especificacion.filtros.items():
        if nombre not in consulta:
            continue
        valores = consulta[nombre].split(",")
        if len(valores) > MAX_VALORES_POR_FILTRO:
            errores.append(_invalido(nombre, CodigoCampo.FUERA_DE_RANGO))
        elif _hay_valor_invalido(columna, valores):
            errores.append(_invalido(nombre, CodigoCampo.FORMATO_INVALIDO))
        else:
            filtros[nombre] = valores

    limites: dict[str, dict[str, str]] = {"desde": {}, "hasta": {}}
    for nombre, columna in especificacion.rangos.items():
        for sentido in ("desde", "hasta"):
            parametro = f"{nombre}_{sentido}"
            if parametro not in consulta:
                continue
            if _hay_valor_invalido(columna, [consulta[parametro]]):
                errores.append(_invalido(parametro, CodigoCampo.FORMATO_INVALIDO))
            else:
                limites[sentido][nombre] = consulta[parametro]

    if errores:
        raise ErrorAbasto(CodigoError.VALIDACION, campos=errores)
    return ParametrosLista(
        limite=limite,
        cursor=consulta.get("cursor"),
        orden=orden,
        filtros=filtros,
        desde=limites["desde"],
        hasta=limites["hasta"],
        q=q,
    )


def _hay_valor_invalido(columna: ColumnElement[Any], valores: Sequence[str]) -> bool:
    try:
        for valor in valores:
            if valor == "" or _BYTE_NULO in valor:
                return True
            _convertir(columna, valor)
    except ValueError:
        return True
    return False


# ---------------------------------------------------------------------------------------------------------------------------
# Cursor firmado
# ---------------------------------------------------------------------------------------------------------------------------


def _b64(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).decode("ascii").rstrip("=")


def _desde_b64(texto: str) -> bytes:
    """Decodifica base64url sin relleno; lanza `ValueError` si el texto no es la forma canónica de esos bytes."""
    try:
        datos = base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))
    except (binascii.Error, ValueError) as error:
        raise ValueError(texto) from error
    if _b64(datos) != texto:  # rechaza variantes que decodifican a los mismos bytes
        raise ValueError(texto)
    return datos


def _json(contenido: object) -> bytes:
    return json.dumps(contenido, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def _resumen_de_consulta(parametros: ParametrosLista) -> str:
    """Huella de lo que define la consulta: filtros, rangos, búsqueda y orden, normalizados (el límite y el cursor no entran)."""
    contenido = {
        "filtros": {nombre: sorted(valores) for nombre, valores in parametros.filtros.items()},
        "desde": parametros.desde,
        "hasta": parametros.hasta,
        "q": parametros.q.casefold() if parametros.q else None,
        "orden": parametros.orden,
    }
    if parametros.propios:
        contenido["propios"] = {nombre: sorted(valores) for nombre, valores in parametros.propios.items()}
    return hashlib.sha256(_json(contenido)).hexdigest()


def _firma(clave_hmac: bytes, contenido: bytes) -> bytes:
    return hmac.new(clave_hmac, contenido, hashlib.sha256).digest()


def _crear_cursor(parametros: ParametrosLista, ultimo_orden: Any, ultimo_id: Any, clave_hmac: bytes) -> str:
    contenido = _json({"h": _resumen_de_consulta(parametros), "v": [_a_texto(ultimo_orden), _a_texto(ultimo_id)]})
    return f"{_b64(contenido)}.{_b64(_firma(clave_hmac, contenido))}"


def _leer_cursor(cursor: str, parametros: ParametrosLista, clave_hmac: bytes) -> tuple[str, str]:
    """El último valor de orden y el último id del cursor; `ErrorAbasto(CURSOR_INVALIDO)` si no es de esta consulta."""
    try:
        cuerpo, firma = cursor.split(".")
        contenido, firma_recibida = _desde_b64(cuerpo), _desde_b64(firma)
        if not hmac.compare_digest(_firma(clave_hmac, contenido), firma_recibida):
            raise ValueError("firma")
        datos = json.loads(contenido)
        valores = datos["v"]
        if datos["h"] != _resumen_de_consulta(parametros) or len(valores) != 2 or not all(isinstance(v, str) for v in valores):
            raise ValueError("consulta")
    except (ValueError, KeyError, TypeError) as error:
        raise ErrorAbasto(CodigoError.CURSOR_INVALIDO) from error
    return valores[0], valores[1]


# ---------------------------------------------------------------------------------------------------------------------------
# Consulta
# ---------------------------------------------------------------------------------------------------------------------------


def _escapar_like(texto: str) -> str:
    return texto.replace(_ESCAPE_ILIKE, _ESCAPE_ILIKE * 2).replace("%", f"{_ESCAPE_ILIKE}%").replace("_", f"{_ESCAPE_ILIKE}_")


def _valor_de(columna: ColumnElement[Any], texto: str, campo: str) -> Any:
    try:
        return _convertir(columna, texto)
    except ValueError as error:
        raise ErrorAbasto(CodigoError.VALIDACION, campos=[_invalido(campo, CodigoCampo.FORMATO_INVALIDO)]) from error


def filtrada(consulta: Select[Any], parametros: ParametrosLista, especificacion: EspecificacionLista) -> Select[Any]:
    """`consulta` con los filtros, rangos y búsqueda, sin cursor, orden ni límite: la base de los totales de todo el
    filtro."""
    for nombre, valores in parametros.filtros.items():
        columna = especificacion.filtros[nombre]
        consulta = consulta.where(columna.in_([_valor_de(columna, valor, nombre) for valor in valores]))
    for nombre, texto in parametros.desde.items():
        columna = especificacion.rangos[nombre]
        consulta = consulta.where(columna >= _valor_de(columna, texto, f"{nombre}_desde"))
    for nombre, texto in parametros.hasta.items():
        columna = especificacion.rangos[nombre]
        consulta = consulta.where(columna <= _valor_de(columna, texto, f"{nombre}_hasta"))
    if parametros.q and especificacion.campo_numero is not None and numero_corto(parametros.q, especificacion):
        consulta = consulta.where(especificacion.campo_numero == int(parametros.q))
    elif parametros.q:
        patron = f"%{_escapar_like(parametros.q)}%"
        consulta = consulta.where(
            _unir_con_o([cast(columna, Text).ilike(patron, escape=_ESCAPE_ILIKE) for columna in especificacion.campos_q])
        )
    return consulta


def _unir_con_o(condiciones: Sequence[ColumnElement[bool]]) -> ColumnElement[bool]:
    resultado = condiciones[0]
    for condicion in condiciones[1:]:
        resultado = resultado | condicion
    return resultado


def orden_de(
    origen: FromClause, parametros: ParametrosLista, especificacion: EspecificacionLista
) -> tuple[ColumnElement[Any], ColumnElement[Any]]:
    """El orden de la lista (el campo pedido y, para desempatar, el id) con las columnas de `origen`, una subconsulta o CTE de
    la consulta de la especificación."""
    nombre, descendente = _nombre_de_orden(parametros.orden)
    columnas = (origen.c[str(especificacion.campos_orden[nombre].key)], origen.c[str(especificacion.columna_id.key)])
    return (columnas[0].desc(), columnas[1].desc()) if descendente else (columnas[0].asc(), columnas[1].asc())


def aplicar(
    consulta: Select[Any], parametros: ParametrosLista, especificacion: EspecificacionLista, clave_hmac: bytes
) -> Select[Any]:
    """Agrega a `consulta` filtros, rangos, búsqueda, cursor, orden (desempate por id) y `limite + 1` filas.

    Lanza `ErrorAbasto(CURSOR_INVALIDO)` si `parametros.cursor` fue alterado, se firmó con otra clave o es de otra consulta.
    """
    consulta = filtrada(consulta, parametros, especificacion)
    nombre, descendente = _nombre_de_orden(parametros.orden)
    columnas = (especificacion.campos_orden[nombre], especificacion.columna_id)
    return _cortar(consulta, columnas, descendente, parametros, clave_hmac)


def aplicar_a_filtradas(
    filtradas: FromClause, parametros: ParametrosLista, especificacion: EspecificacionLista, clave_hmac: bytes
) -> Select[Any]:
    """El cursor, el orden y `limite + 1` filas de `aplicar` sobre `filtradas`, una CTE de lo que devuelve `filtrada`: así la
    página y los totales de todo el filtro pueden salir de las mismas filas, calculadas una sola vez."""
    nombre, descendente = _nombre_de_orden(parametros.orden)
    columnas = (
        filtradas.c[str(especificacion.campos_orden[nombre].key)],
        filtradas.c[str(especificacion.columna_id.key)],
    )
    return _cortar(select(filtradas), columnas, descendente, parametros, clave_hmac)


def _cortar(
    consulta: Select[Any],
    columnas: tuple[ColumnElement[Any], ColumnElement[Any]],
    descendente: bool,
    parametros: ParametrosLista,
    clave_hmac: bytes,
) -> Select[Any]:
    """Desde el cursor, en orden y hasta la fila de más; `columnas` son la del campo de orden y la del id."""
    columna, columna_id = columnas
    if parametros.cursor is not None:
        texto_orden, texto_id = _leer_cursor(parametros.cursor, parametros, clave_hmac)
        try:
            ultimo = tuple_(
                literal(_convertir(columna, texto_orden), columna.type),
                literal(_convertir(columna_id, texto_id), columna_id.type),
            )
        except ValueError as error:
            raise ErrorAbasto(CodigoError.CURSOR_INVALIDO) from error
        actual = tuple_(columna, columna_id)
        consulta = consulta.where(actual < ultimo if descendente else actual > ultimo)
    if descendente:
        consulta = consulta.order_by(columna.desc(), columna_id.desc())
    else:
        consulta = consulta.order_by(columna.asc(), columna_id.asc())
    return consulta.limit(parametros.limite + 1)


def consulta_total(consulta: Select[Any], parametros: ParametrosLista, especificacion: EspecificacionLista) -> Select[Any]:
    """El conteo de filas con los mismos filtros, rangos y búsqueda, sin cursor, orden ni límite (07 RF-API-004.CA2)."""
    return select(func.count()).select_from(filtrada(consulta, parametros, especificacion).order_by(None).subquery())


def filas_de_la_pagina[F](filas: Sequence[F], parametros: ParametrosLista) -> Sequence[F]:
    """Las filas de la página: quita la fila de más que pidió `aplicar` para saber si hay otra página."""
    return filas[: parametros.limite]


def armar_pagina(
    filas: Sequence[Row[Any]],
    parametros: ParametrosLista,
    especificacion: EspecificacionLista,
    clave_hmac: bytes,
    total: int | None,
) -> Pagina:
    """El bloque `pagina` de las `filas` que devolvió la consulta de `aplicar` (hasta `limite + 1`).

    Hay otra página si llegó la fila de más: el cursor se firma con el último valor de orden y el último id de la última fila
    de la página. `total` es nulo si la lista no cuenta (`total_nulo`).
    """
    siguiente: str | None = None
    if len(filas) > parametros.limite:
        ultima = filas[parametros.limite - 1]._mapping
        columna = especificacion.campos_orden[_nombre_de_orden(parametros.orden)[0]]
        # Las filas de `aplicar_a_filtradas` pueden pasar por más subconsultas: ahí la columna se busca por su nombre.
        valores = [ultima[c if c in ultima else str(c.key)] for c in (columna, especificacion.columna_id)]
        siguiente = _crear_cursor(parametros, valores[0], valores[1], clave_hmac)
    return Pagina(limite=parametros.limite, siguiente_cursor=siguiente, total=None if especificacion.total_nulo else total)
