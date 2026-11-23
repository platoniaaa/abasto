"""Equivalencias de productos (02 RF-DAT-012, uso en 03 RF-MOT-031): un código antiguo que reemplaza a otro con su factor.

Una equivalencia que cerraría un ciclo (a → b → a, o una cadena más larga) se rechaza al crearla con la cadena en el mensaje. Si
la base ya tiene un ciclo (por ejemplo, de una carga o de antes de esta revisión), la lista lo marca con REEMPLAZO_CICLO, la
misma bandera que el motor pone en la fila de esos productos mientras no se corrija (RF-MOT-031.CA4). La detección es la del
motor (`abasto_motor.equivalencias.productos_en_ciclo`), no una copia.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Final
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.errores import CampoInvalido, CodigoCampo, CodigoError, ErrorAbasto
from abasto_api.revision_fila import comprobar_revision
from abasto_motor.equivalencias import Equivalencia, productos_en_ciclo

BANDERA_CICLO: Final = "REEMPLAZO_CICLO"


@dataclass
class DatosEquivalencia:
    producto_antiguo_codigo: str
    producto_nuevo_codigo: str
    factor: Decimal = Decimal(1)
    es_intercambiable: bool = False
    fecha_desde: date | None = None


def _error(campo: str, mensaje: str, codigo: CodigoCampo = CodigoCampo.VALOR_NO_PERMITIDO) -> ErrorAbasto:
    return ErrorAbasto(
        CodigoError.VALIDACION, mensaje=mensaje, campos=[CampoInvalido(campo=campo, codigo=codigo, mensaje=mensaje)]
    )


_VIGENTES = text(
    """
    SELECT e.id, e.revision, e.producto_antiguo_id, e.producto_nuevo_id, e.factor, e.es_intercambiable, e.fecha_desde,
           a.codigo AS antiguo_codigo, a.descripcion AS antiguo, b.codigo AS nuevo_codigo, b.descripcion AS nuevo,
           u.nombre AS actualizado_por, e.actualizado_en
      FROM abasto.producto_equivalencia e
      JOIN abasto.producto a ON a.id = e.producto_antiguo_id
      JOIN abasto.producto b ON b.id = e.producto_nuevo_id
      LEFT JOIN abasto.usuario u ON u.id = coalesce(e.actualizado_por, e.creado_por)
     WHERE e.eliminado_en IS NULL
     ORDER BY a.codigo
    """
)


def _relaciones(filas: list[Any]) -> list[Equivalencia]:
    return [Equivalencia(str(f.producto_antiguo_id), str(f.producto_nuevo_id), float(f.factor)) for f in filas]


async def listar(sesion: AsyncSession) -> list[dict[str, Any]]:
    """Las equivalencias vigentes, cada una con `en_ciclo` y sus banderas."""
    filas = list(await sesion.execute(_VIGENTES))
    ciclo = productos_en_ciclo(_relaciones(filas))
    salida = []
    for f in filas:
        en_ciclo = str(f.producto_antiguo_id) in ciclo
        salida.append({**f._mapping, "en_ciclo": en_ciclo, "banderas": [BANDERA_CICLO] if en_ciclo else []})
    return salida


async def _producto(sesion: AsyncSession, campo: str, codigo: str) -> Any:
    fila = (
        await sesion.execute(
            text("SELECT id, codigo FROM abasto.producto WHERE lower(codigo) = lower(:c) AND eliminado_en IS NULL"),
            {"c": codigo.strip()},
        )
    ).first()
    if fila is None:
        raise _error(campo, f"No encontramos el producto {codigo.strip() or '(sin código)'}.", CodigoCampo.REQUERIDO)
    return fila


async def crear(sesion: AsyncSession, d: DatosEquivalencia) -> UUID:
    if d.factor <= 0:
        raise _error("factor", "El factor debe ser mayor que cero.", CodigoCampo.DEBE_SER_POSITIVO)
    antiguo = await _producto(sesion, "producto_antiguo_codigo", d.producto_antiguo_codigo)
    nuevo = await _producto(sesion, "producto_nuevo_codigo", d.producto_nuevo_codigo)
    if antiguo.id == nuevo.id:
        raise _error("producto_nuevo_codigo", "Un producto no puede reemplazarse a sí mismo.")
    # El candado de la tabla serializa las altas de equivalencias: dos altas a la vez no pueden cerrar un ciclo sin verlo.
    await sesion.execute(text("SELECT pg_advisory_xact_lock(hashtext('producto_equivalencia' || app.empresa_actual()::text))"))
    filas = list(await sesion.execute(_VIGENTES))
    if any(f.producto_antiguo_id == antiguo.id for f in filas):
        raise ErrorAbasto(
            CodigoError.CONFLICTO_UNICIDAD,
            mensaje=f"{antiguo.codigo} ya tiene un reemplazo vigente. Bórralo antes de crear otro.",
        )
    relaciones = [*_relaciones(filas), Equivalencia(str(antiguo.id), str(nuevo.id), float(d.factor))]
    if str(antiguo.id) in productos_en_ciclo(relaciones):
        codigos = {str(f.producto_antiguo_id): f.antiguo_codigo for f in filas}
        codigos |= {str(f.producto_nuevo_id): f.nuevo_codigo for f in filas} | {str(nuevo.id): nuevo.codigo}
        siguiente = {r.antiguo_id: r.nuevo_id for r in relaciones}
        actual: str | None = str(nuevo.id)
        cadena, vistos = [antiguo.codigo], {str(antiguo.id)}
        while actual is not None:
            cadena.append(codigos.get(actual, actual))
            if actual in vistos:
                break
            vistos.add(actual)
            actual = siguiente.get(actual)
        raise _error(
            "producto_nuevo_codigo",
            f"Esta equivalencia cierra un ciclo ({' → '.join(cadena)}): el motor no podría saber cuál es el código vigente.",
        )
    fila = (
        await sesion.execute(
            text(
                "INSERT INTO abasto.producto_equivalencia (producto_antiguo_id, producto_nuevo_id, factor, es_intercambiable, "
                "fecha_desde) VALUES (:a, :b, :f, :i, :d) RETURNING id"
            ),
            {"a": antiguo.id, "b": nuevo.id, "f": d.factor, "i": d.es_intercambiable, "d": d.fecha_desde},
        )
    ).one()
    await registrar_auditoria(
        sesion,
        AccionAuditada.PRODUCTO_EQUIVALENCIA_CREADA,
        "producto_equivalencia",
        fila.id,
        None,
        {
            "producto_antiguo_id": antiguo.id,
            "producto_nuevo_id": nuevo.id,
            "factor": d.factor,
            "es_intercambiable": d.es_intercambiable,
            "fecha_desde": d.fecha_desde,
        },
    )
    return UUID(str(fila.id))


async def borrar(sesion: AsyncSession, equivalencia_id: UUID, revision: int) -> None:
    fila = (
        await sesion.execute(
            text("SELECT * FROM abasto.producto_equivalencia WHERE id = :id AND eliminado_en IS NULL FOR UPDATE"),
            {"id": equivalencia_id},
        )
    ).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    comprobar_revision(int(fila.revision), revision)
    await sesion.execute(
        text("UPDATE abasto.producto_equivalencia SET eliminado_en = now() WHERE id = :id"), {"id": equivalencia_id}
    )
    await registrar_auditoria(
        sesion,
        AccionAuditada.PRODUCTO_EQUIVALENCIA_BORRADA,
        "producto_equivalencia",
        equivalencia_id,
        {
            "producto_antiguo_id": fila.producto_antiguo_id,
            "producto_nuevo_id": fila.producto_nuevo_id,
            "factor": fila.factor,
            "es_intercambiable": fila.es_intercambiable,
            "fecha_desde": fila.fecha_desde,
        },
        {"eliminada": True},
    )
