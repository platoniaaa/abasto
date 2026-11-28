"""El producto desde la app, sin planilla (especificación del 27-11-2026): verlo, listarlo, crearlo y cambiarlo.

Los campos y las reglas son los de la planilla de productos (`compras.planillas`, `CAMPOS["productos"]`), incluida la marca de
temporada (`es_estacional_declarado`, que el motor pide confirmar con la bandera `ESTACIONAL_CANDIDATO`). El mínimo, el múltiplo,
el factor y la unidad de compra son del proveedor principal (`producto_proveedor` con `es_principal`), el único que usa el
motor. La empresa sale de la sesión y la RLS la aísla: un producto o un proveedor de otra empresa es 404 o «no encontré».

Crear nunca se bloquea por el plan (T2 del 25-11-2026): `cupo_suave` deja el aviso del mes y la respuesta trae `aviso_plan`.
El código no se cambia una vez creado: la planilla identifica los productos por código.
"""

from collections.abc import Mapping
from decimal import Decimal
from typing import Annotated, Any, Final, Literal
from uuid import UUID

from pydantic import Field, field_validator
from sqlalchemy import Boolean, Integer, Numeric, RowMapping, Text, Uuid, cast, column, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api import planes
from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada, ModeloSalida
from abasto_api.esquemas.tipos import CANTIDAD_MAXIMA, ENTERO_MAXIMO, MONTO_CLP_MAXIMO
from abasto_api.paginacion import (
    EspecificacionLista,
    ParametrosLista,
    RespuestaLista,
    aplicar,
    armar_pagina,
    consulta_total,
    filas_de_la_pagina,
)
from abasto_api.revision_fila import ModeloEditable

TEXTO_CONFLICTO: Final = "Alguien cambió este producto mientras tanto. Revisa los datos nuevos."
TEXTO_REPETIDO: Final = "Ya tienes un producto con el código {codigo}. Búscalo en Productos para cambiarlo."
TEXTO_SIN_PROVEEDOR: Final = "No encontré ese proveedor. Elige uno de tu lista de proveedores."
TEXTO_FALTA_PROVEEDOR: Final = "El mínimo, el múltiplo y la unidad de compra van con su proveedor: elige primero el proveedor."
TEXTO_QUITAR_PROVEEDOR: Final = "Para dejarlo sin proveedor, quítalo desde la ficha del proveedor."
TEXTO_VACIO: Final = "Ese dato no se puede dejar vacío."
ESTADOS: Final = ("activo", "descontinuado", "liquidacion", "solo_a_pedido")
"""Los de la planilla (`leer_estado_ciclo_vida`); `reemplazado` lo pone una equivalencia, no la persona."""
LARGO_CODIGO: Final = 120
LARGO_DESCRIPCION: Final = 500
LARGO_UNIDAD: Final = 40

Estado = Literal["activo", "descontinuado", "liquidacion", "solo_a_pedido"]

_COLUMNAS_PRODUCTO: Final[tuple[str, ...]] = (
    "descripcion",
    "unidad_base",
    "costo_unitario_clp",
    "es_critico",
    "estado_ciclo_vida",
    "vida_util_dias_corridos",
    "es_fraccionable",
    "es_estacional_declarado",
)
_COLUMNAS_PRINCIPAL: Final[tuple[str, ...]] = ("moq", "multiplo", "factor", "unidad_compra")
_NO_NULAS: Final = frozenset(
    {"descripcion", "unidad_base", "costo_unitario_clp", "es_critico", "estado_ciclo_vida", "es_fraccionable",
     "es_estacional_declarado", "proveedor_id"}
)  # fmt: skip


# ------------------------------------------------------------------------------------------------------------- modelos


class ProductoSalida(ModeloEditable):
    id: UUID
    codigo: str
    descripcion: str | None
    unidad_base: str
    costo_unitario_clp: float | None
    es_critico: bool
    estado_ciclo_vida: str
    vida_util_dias_corridos: int | None
    es_fraccionable: bool
    es_estacional_declarado: bool
    proveedor_id: UUID | None
    """El proveedor principal: a quien Abasto le sugiere pedirlo."""
    proveedor_codigo: str | None
    proveedor_nombre: str | None
    moq: float | None
    """`null` = el mínimo por defecto del proveedor."""
    multiplo: float | None
    factor: float | None
    """Unidades que trae la unidad de compra; `null` = 1."""
    unidad_compra: str | None
    aviso_plan: str | None = None
    """Al crear, si el producto pasó el límite del plan: se guarda igual y el plan dice cuántos calcula."""


class ProductoFila(ModeloSalida):
    """Una fila de la lista de productos."""

    id: UUID
    revision: int
    codigo: str
    descripcion: str | None
    unidad_base: str
    costo_unitario_clp: float | None
    es_critico: bool
    estado_ciclo_vida: str
    es_estacional_declarado: bool
    proveedor_id: UUID | None
    proveedor_nombre: str | None


def _texto_obligatorio(valor: str | None) -> str | None:
    if valor is None:
        return None
    limpio = valor.strip()
    if not limpio:
        raise ValueError("No puede quedar vacío.")
    return limpio


def _texto_opcional(valor: str | None) -> str | None:
    return (valor.strip() or None) if valor is not None else None


class _DatosProducto(ModeloEntrada):
    """Lo común de crear y cambiar. En un cambio, lo que no viene queda igual."""

    descripcion: Annotated[str | None, Field(max_length=LARGO_DESCRIPCION)] = None
    unidad_base: Annotated[str | None, Field(max_length=LARGO_UNIDAD)] = None
    costo_unitario_clp: Annotated[Decimal | None, Field(ge=0, le=MONTO_CLP_MAXIMO)] = None
    """CLP sin IVA, por unidad."""
    es_critico: bool | None = None
    estado_ciclo_vida: Estado | None = None
    vida_util_dias_corridos: Annotated[int | None, Field(ge=1, le=ENTERO_MAXIMO)] = None
    """Días corridos que dura; `null` si no vence."""
    es_fraccionable: bool | None = None
    es_estacional_declarado: bool | None = None
    proveedor_id: UUID | None = None
    moq: Annotated[Decimal | None, Field(ge=0, le=CANTIDAD_MAXIMA)] = None
    multiplo: Annotated[Decimal | None, Field(gt=0, le=CANTIDAD_MAXIMA)] = None
    factor: Annotated[Decimal | None, Field(gt=0, le=CANTIDAD_MAXIMA)] = None
    unidad_compra: Annotated[str | None, Field(max_length=LARGO_UNIDAD)] = None

    @field_validator("descripcion", "unidad_base")
    @classmethod
    def _sin_vacio(cls, valor: str | None) -> str | None:
        return _texto_obligatorio(valor)

    @field_validator("unidad_compra")
    @classmethod
    def _opcional(cls, valor: str | None) -> str | None:
        return _texto_opcional(valor)


class NuevoProducto(_DatosProducto):
    """Un producto nuevo: código, descripción y costo, como en la planilla; lo demás toma los valores de partida."""

    codigo: Annotated[str, Field(max_length=LARGO_CODIGO)]
    descripcion: Annotated[str, Field(max_length=LARGO_DESCRIPCION)]
    costo_unitario_clp: Annotated[Decimal, Field(ge=0, le=MONTO_CLP_MAXIMO)]

    @field_validator("codigo")
    @classmethod
    def _codigo(cls, valor: str) -> str:
        limpio = valor.strip().upper()
        if not limpio:
            raise ValueError("No puede quedar vacío.")
        return limpio


class CambioProducto(_DatosProducto):
    """Los datos que cambian; `null` borra la vida útil o un dato del proveedor principal (vuelve al del proveedor)."""


# ------------------------------------------------------------------------------------------------------------- lectura

_PRODUCTO: Final = """
    SELECT p.id, p.revision, p.codigo, p.descripcion, p.unidad_base, p.costo_unitario_clp, p.es_critico, p.estado_ciclo_vida,
           p.vida_util_dias_corridos, p.es_fraccionable, p.es_estacional_declarado,
           pp.id AS principal_id, pp.proveedor_id, pv.codigo AS proveedor_codigo, pv.nombre AS proveedor_nombre,
           pp.moq, pp.multiplo, pp.factor, pp.unidad_compra
      FROM abasto.producto p
      LEFT JOIN abasto.producto_proveedor pp ON pp.producto_id = p.id AND pp.es_principal AND pp.eliminado_en IS NULL
      LEFT JOIN abasto.proveedor pv ON pv.id = pp.proveedor_id
     WHERE p.id = :id AND p.eliminado_en IS NULL
"""


async def producto(sesion: AsyncSession, producto_id: UUID, *, bloquear: bool = False) -> RowMapping:
    """La fila del producto vigente con su proveedor principal; 404 `NO_ENCONTRADO` si no existe en la empresa o está borrado."""
    consulta = _PRODUCTO + (" FOR UPDATE OF p" if bloquear else "")
    fila = (await sesion.execute(text(consulta), {"id": producto_id})).mappings().first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return fila


def _numero(valor: Any) -> float | None:
    return float(valor) if valor is not None else None


def salida(fila: RowMapping | Mapping[str, Any], aviso_plan: str | None = None) -> ProductoSalida:
    datos = {c: fila[c] for c in ProductoSalida.model_fields if c != "aviso_plan"}
    for c in ("costo_unitario_clp", "moq", "multiplo", "factor"):
        datos[c] = _numero(datos[c])
    return ProductoSalida.model_validate({**datos, "aviso_plan": aviso_plan})


_LISTA: Final = (
    text(
        """
        SELECT p.id, p.revision, p.codigo, p.descripcion, p.unidad_base, p.costo_unitario_clp, p.es_critico,
               p.estado_ciclo_vida, p.es_estacional_declarado, pp.proveedor_id, pv.nombre AS proveedor_nombre
          FROM abasto.producto p
          LEFT JOIN abasto.producto_proveedor pp ON pp.producto_id = p.id AND pp.es_principal AND pp.eliminado_en IS NULL
          LEFT JOIN abasto.proveedor pv ON pv.id = pp.proveedor_id
         WHERE p.eliminado_en IS NULL
        """
    )
    .columns(
        column("id", Uuid),
        column("revision", Integer),
        column("codigo", Text),
        column("descripcion", Text),
        column("unidad_base", Text),
        column("costo_unitario_clp", Numeric),
        column("es_critico", Boolean),
        column("estado_ciclo_vida", Text),
        column("es_estacional_declarado", Boolean),
        column("proveedor_id", Uuid),
        column("proveedor_nombre", Text),
    )
    .subquery("catalogo")
)

ESPECIFICACION_PRODUCTOS: Final = EspecificacionLista(
    campos_orden={"codigo": _LISTA.c.codigo},
    orden_defecto="codigo",
    filtros={
        "estado_ciclo_vida": _LISTA.c.estado_ciclo_vida,
        "es_critico": cast(_LISTA.c.es_critico, Text),
        "proveedor_id": _LISTA.c.proveedor_id,
    },
    rangos={},
    campos_q=(_LISTA.c.codigo, _LISTA.c.descripcion),
    columna_id=_LISTA.c.id,
)
"""07 RF-API-009: `q` (código y descripción), `estado_ciclo_vida`, `es_critico` y `proveedor_id` (el principal); por código."""


async def listar(sesion: AsyncSession, parametros: ParametrosLista, clave_hmac: bytes) -> RespuestaLista[ProductoFila]:
    base = select(_LISTA)
    filas = (await sesion.execute(aplicar(base, parametros, ESPECIFICACION_PRODUCTOS, clave_hmac))).all()
    total = (await sesion.execute(consulta_total(base, parametros, ESPECIFICACION_PRODUCTOS))).scalar_one()
    datos = [
        ProductoFila.model_validate({**f._mapping, "costo_unitario_clp": _numero(f.costo_unitario_clp)})
        for f in filas_de_la_pagina(filas, parametros)
    ]
    return RespuestaLista[ProductoFila](
        datos=datos, pagina=armar_pagina(filas, parametros, ESPECIFICACION_PRODUCTOS, clave_hmac, int(total))
    )


# ------------------------------------------------------------------------------------------------------------ escritura


async def marcar_cambio(sesion: AsyncSession, producto_id: UUID) -> None:
    """Sube la revisión del producto cuando cambia su proveedor por otra vía (la ficha del proveedor).

    La pantalla del producto muestra el proveedor principal con su mínimo, múltiplo, factor y unidad de compra, y su `If-Match`
    es la revisión del producto: si otra persona cambia esos datos desde la ficha, quien tenía el producto abierto debe recibir
    412 y no pisarlos sin aviso (07 RF-API-006). La planilla ya la sube: reescribe la fila de cada producto que trae.
    """
    await sesion.execute(text("UPDATE abasto.producto SET actualizado_en = now() WHERE id = :id"), {"id": producto_id})


def _error(mensaje: str) -> ErrorAbasto:
    return ErrorAbasto(CodigoError.VALIDACION, mensaje=mensaje)


async def _proveedor_vigente(sesion: AsyncSession, proveedor_id: UUID) -> None:
    """422 si el proveedor no existe en la empresa (la RLS oculta los de otra) o está borrado."""
    fila = (
        await sesion.execute(text("SELECT 1 FROM abasto.proveedor WHERE id = :id AND eliminado_en IS NULL"), {"id": proveedor_id})
    ).first()
    if fila is None:
        raise _error(TEXTO_SIN_PROVEEDOR)


def _para_auditoria(valores: Mapping[str, Any]) -> dict[str, Any]:
    return {c: float(v) if isinstance(v, Decimal) else str(v) if isinstance(v, UUID) else v for c, v in valores.items()}


async def _poner_principal(sesion: AsyncSession, producto_id: UUID, proveedor_id: UUID, datos: Mapping[str, Any]) -> None:
    """El proveedor pasa a principal: si ya provee el producto, esa asociación; si no, una nueva. El anterior queda como
    secundario (no se pierde la relación) y el motor usa solo el principal."""
    await sesion.execute(
        text(
            "UPDATE abasto.producto_proveedor SET es_principal = false WHERE producto_id = :p AND es_principal "
            "AND eliminado_en IS NULL"
        ),
        {"p": producto_id},
    )
    existente = (
        await sesion.execute(
            text(
                "SELECT id FROM abasto.producto_proveedor WHERE producto_id = :p AND proveedor_id = :pv "
                "AND eliminado_en IS NULL ORDER BY creado_en LIMIT 1 FOR UPDATE"
            ),
            {"p": producto_id, "pv": proveedor_id},
        )
    ).first()
    if existente is None:
        await sesion.execute(
            text(
                "INSERT INTO abasto.producto_proveedor (producto_id, proveedor_id, es_principal, moq, multiplo, factor, "
                "unidad_compra) VALUES (:p, :pv, true, :moq, :multiplo, :factor, :unidad_compra)"
            ),
            {"p": producto_id, "pv": proveedor_id, **{c: datos.get(c) for c in _COLUMNAS_PRINCIPAL}},
        )
        return
    asignaciones = "".join(f", {c} = :{c}" for c in datos)
    await sesion.execute(
        text(f"UPDATE abasto.producto_proveedor SET es_principal = true{asignaciones} WHERE id = :id"),  # noqa: S608 -- columnas fijas
        {"id": existente.id, **datos},
    )


async def crear(sesion: AsyncSession, nuevo: NuevoProducto) -> ProductoSalida:
    """Crea el producto (y su proveedor principal, si viene). 409 si el código ya existe; nunca se bloquea por el plan."""
    repetido = (
        await sesion.execute(
            text("SELECT 1 FROM abasto.producto WHERE codigo_normalizado = :c AND eliminado_en IS NULL"), {"c": nuevo.codigo}
        )
    ).first()
    if repetido is not None:
        raise ErrorAbasto(CodigoError.CONFLICTO_UNICIDAD, mensaje=TEXTO_REPETIDO.format(codigo=nuevo.codigo))
    datos_principal = {c: getattr(nuevo, c) for c in _COLUMNAS_PRINCIPAL if getattr(nuevo, c) is not None}
    if datos_principal and nuevo.proveedor_id is None:
        raise _error(TEXTO_FALTA_PROVEEDOR)
    if nuevo.proveedor_id is not None:
        await _proveedor_vigente(sesion, nuevo.proveedor_id)
    cupo = await planes.cupo_suave(sesion, planes.ClaveLimite.LIMITE_PRODUCTOS, 1)
    valores: dict[str, Any] = {
        "codigo": nuevo.codigo,
        "descripcion": nuevo.descripcion,
        "unidad_base": nuevo.unidad_base or "unidad",
        "costo_unitario_clp": nuevo.costo_unitario_clp,
        "es_critico": bool(nuevo.es_critico),
        "estado_ciclo_vida": nuevo.estado_ciclo_vida or "activo",
        "vida_util_dias_corridos": nuevo.vida_util_dias_corridos,
        "es_fraccionable": bool(nuevo.es_fraccionable),
        "es_estacional_declarado": bool(nuevo.es_estacional_declarado),
    }
    columnas = ", ".join(valores)
    marcas = ", ".join(f":{c}" for c in valores)
    producto_id: UUID = (
        await sesion.execute(
            text(f"INSERT INTO abasto.producto ({columnas}) VALUES ({marcas}) RETURNING id"),  # noqa: S608 -- columnas fijas
            valores,
        )
    ).scalar_one()
    if nuevo.proveedor_id is not None:
        await _poner_principal(sesion, producto_id, nuevo.proveedor_id, datos_principal)
    await registrar_auditoria(
        sesion,
        AccionAuditada.PRODUCTO_CREADO,
        "producto",
        producto_id,
        None,
        _para_auditoria({**valores, "proveedor_id": nuevo.proveedor_id, **datos_principal}),
    )
    return salida(await producto(sesion, producto_id), cupo.texto if cupo.alcanzado else None)


async def cambiar(sesion: AsyncSession, producto_id: UUID, revision: int, cambio: CambioProducto) -> ProductoSalida:
    """Cambia los datos del producto y de su proveedor principal con la revisión que vio la persona.

    Sin cambio real no toca la fila (la revisión no sube) ni audita. Cambiar solo el proveedor principal o sus datos también
    sube la revisión del producto: son datos del producto en la pantalla. La marca de temporada sola se audita con su acción.
    """
    actual = await producto(sesion, producto_id, bloquear=True)
    if int(actual["revision"]) != revision:
        raise ErrorAbasto(
            CodigoError.REVISION_DESACTUALIZADA, mensaje=TEXTO_CONFLICTO, detalle={"revision_actual": int(actual["revision"])}
        )
    pedidos = cambio.model_fields_set
    for campo in sorted(pedidos & _NO_NULAS):
        if getattr(cambio, campo) is None:
            raise _error(TEXTO_QUITAR_PROVEEDOR if campo == "proveedor_id" else TEXTO_VACIO)
    cambios = {c: getattr(cambio, c) for c in _COLUMNAS_PRODUCTO if c in pedidos and getattr(cambio, c) != actual[c]}
    nuevo_proveedor = cambio.proveedor_id if "proveedor_id" in pedidos and cambio.proveedor_id != actual["proveedor_id"] else None
    destino = nuevo_proveedor or actual["proveedor_id"]
    datos_principal = {c: getattr(cambio, c) for c in _COLUMNAS_PRINCIPAL if c in pedidos}
    if destino is None and any(v is not None for v in datos_principal.values()):
        raise _error(TEXTO_FALTA_PROVEEDOR)
    if nuevo_proveedor is not None:
        await _proveedor_vigente(sesion, nuevo_proveedor)
        cambios_principal = datos_principal
    elif destino is not None:
        cambios_principal = {c: v for c, v in datos_principal.items() if v != actual[c]}
    else:
        cambios_principal = {}
    if not cambios and nuevo_proveedor is None and not cambios_principal:
        return salida(actual)
    asignaciones = ", ".join(f"{c} = :{c}" for c in cambios) or "actualizado_en = now()"
    await sesion.execute(
        text(f"UPDATE abasto.producto SET {asignaciones} WHERE id = :id"),  # noqa: S608 -- columnas de la lista fija
        {"id": producto_id, **cambios},
    )
    if nuevo_proveedor is not None:
        await _poner_principal(sesion, producto_id, nuevo_proveedor, cambios_principal)
    elif cambios_principal:
        asignaciones_pp = ", ".join(f"{c} = :{c}" for c in cambios_principal)
        await sesion.execute(
            text(f"UPDATE abasto.producto_proveedor SET {asignaciones_pp} WHERE id = :id"),  # noqa: S608 -- columnas fijas
            {"id": actual["principal_id"], **cambios_principal},
        )
    antes = {c: actual[c] for c in cambios} | {c: actual[c] for c in cambios_principal}
    despues = cambios | cambios_principal
    if nuevo_proveedor is not None:
        antes["proveedor_id"], despues["proveedor_id"] = actual["proveedor_id"], nuevo_proveedor
    solo_temporada = set(despues) == {"es_estacional_declarado"}
    await registrar_auditoria(
        sesion,
        AccionAuditada.PRODUCTO_TEMPORADA_CAMBIADA if solo_temporada else AccionAuditada.PRODUCTO_CAMBIADO,
        "producto",
        producto_id,
        _para_auditoria(antes),
        _para_auditoria(despues),
    )
    return salida(await producto(sesion, producto_id))
