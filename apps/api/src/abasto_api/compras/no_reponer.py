"""«No reponer» un producto (decisión del fundador del bloque 4): la regla `no_comprar` de alcance producto, con motivo y fecha.

Una sola vía visible: la política asignada de alcance producto (sin sucursal = toda la empresa). El motor sugiere 0 desde
`vigente_desde`, aunque el producto tenga piso o sea crítico, y la explicación dice por qué; la historia de ventas no se borra.
Deshacer es un borrado lógico de la regla. Todo queda en la auditoría (sin el texto libre: puede traer nombres).
"""

from datetime import date
from typing import Any, Final
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.errores import CampoInvalido, CodigoCampo, CodigoError, ErrorAbasto

MOTIVOS: Final = {
    "descontinuado_proveedor": "Descontinuado por el proveedor",
    "sale_de_linea": "Sale de la línea",
    "otro": "Otro",
}
TEXTO_OTRA_REGLA: Final = (
    "Este producto ya tiene una regla en esa sucursal. Revísala en Configuración > Reglas antes de marcarlo como No reponer."
)
TEXTO_FALTA_MOTIVO: Final = "Cuéntanos en pocas palabras por qué no lo repones."

ES_NO_REPONER: Final = "alcance = 'producto' AND modo = 'no_comprar' AND eliminado_en IS NULL"
"""Filtro SQL de las reglas «No reponer» vigentes. Incluye las `no_comprar` de producto creadas antes en Configuración > Reglas
(con su motivo, sin código ni fecha): el motor ya las trata como «No reponer», así que la pantalla las muestra igual y se
pueden completar."""


class NoReponerMarca(BaseModel):
    """La marca vigente de un producto: el motivo, desde cuándo y dónde (sin sucursal = toda la empresa)."""

    politica_id: UUID | None = None
    motivo: str
    motivo_codigo: str | None = None
    desde: date | None
    sucursal_id: UUID | None
    sucursal: str | None = None
    aviso: str | None = None
    """Solo en la marca de toda la empresa: las sucursales donde otra regla del producto manda y Abasto lo sigue reponiendo."""


def marca_de(fila: Any) -> NoReponerMarca | None:
    """La marca desde las columnas `no_reponer_*` de una consulta de sugerencias o productos."""
    motivo = getattr(fila, "no_reponer_motivo", None)
    if motivo is None:
        return None
    return NoReponerMarca(
        motivo=motivo, desde=getattr(fila, "no_reponer_desde", None), sucursal_id=getattr(fila, "no_reponer_sucursal_id", None)
    )


def motivo_de_la_regla(motivo_codigo: str, motivo_texto: str | None) -> str:
    """El `motivo` que guarda la regla: el texto del código, más lo que escribió la persona; con «Otro», solo lo escrito."""
    if motivo_codigo not in MOTIVOS:
        raise _error("motivo_codigo", "Elige por qué no lo repones.")
    libre = (motivo_texto or "").strip()
    if motivo_codigo == "otro":
        if not libre:
            raise _error("motivo_texto", TEXTO_FALTA_MOTIVO, CodigoCampo.REQUERIDO)
        return libre[:300]
    return f"{MOTIVOS[motivo_codigo]}: {libre}"[:300] if libre else MOTIVOS[motivo_codigo]


def _error(campo: str, mensaje: str, codigo: CodigoCampo = CodigoCampo.VALOR_NO_PERMITIDO) -> ErrorAbasto:
    return ErrorAbasto(
        CodigoError.VALIDACION, mensaje=mensaje, campos=[CampoInvalido(campo=campo, codigo=codigo, mensaje=mensaje)]
    )


_MARCAS = f"""
    SELECT pa.id AS politica_id, pa.motivo, pa.motivo_codigo, pa.vigente_desde AS desde, pa.sucursal_id, s.nombre AS sucursal
      FROM abasto.politica_asignada pa LEFT JOIN abasto.sucursal s ON s.id = pa.sucursal_id
     WHERE pa.producto_id = :producto AND pa.{ES_NO_REPONER.replace(" AND ", " AND pa.")}
     ORDER BY pa.sucursal_id NULLS FIRST, s.nombre
"""  # noqa: S608 -- el filtro es una constante del módulo


async def _producto_existente(sesion: AsyncSession, producto_id: UUID) -> None:
    existe = (
        await sesion.execute(text("SELECT 1 FROM abasto.producto WHERE id = :id AND eliminado_en IS NULL"), {"id": producto_id})
    ).first()
    if existe is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)


_REGLAS_DE_SUCURSAL_QUE_MANDAN = text(
    """
    SELECT s.nombre FROM abasto.politica_asignada pa JOIN abasto.sucursal s ON s.id = pa.sucursal_id
     WHERE pa.eliminado_en IS NULL AND pa.alcance = 'producto' AND pa.producto_id = :producto
       AND pa.sucursal_id IS NOT NULL AND pa.modo IS NOT NULL AND pa.modo <> 'no_comprar'
     ORDER BY s.nombre
    """
)


def texto_aviso_sucursales(sucursales: list[str]) -> str | None:
    """El aviso de la marca de toda la empresa cuando en alguna sucursal manda otra regla más específica del producto."""
    if not sucursales:
        return None
    if len(sucursales) == 1:
        donde = f"En {sucursales[0]} manda otra regla de este producto"
    else:
        donde = f"En {', '.join(sucursales[:-1])} y {sucursales[-1]} mandan otras reglas de este producto"
    return f"{donde}: ahí Abasto lo sigue reponiendo. Cámbiala en Configuración > Reglas o marca No reponer en esa sucursal."


async def _aviso_empresa(sesion: AsyncSession, producto_id: UUID) -> str | None:
    filas = await sesion.execute(_REGLAS_DE_SUCURSAL_QUE_MANDAN, {"producto": producto_id})
    return texto_aviso_sucursales([f.nombre for f in filas])


async def marcas(sesion: AsyncSession, producto_id: UUID) -> list[NoReponerMarca]:
    """Las marcas «No reponer» vigentes del producto: la de toda la empresa primero y luego las de cada sucursal."""
    await _producto_existente(sesion, producto_id)
    salida = [NoReponerMarca(**f._mapping) for f in await sesion.execute(text(_MARCAS), {"producto": producto_id})]
    if salida and salida[0].sucursal_id is None:
        salida[0].aviso = await _aviso_empresa(sesion, producto_id)
    return salida


def _auditable(fila: Any) -> dict[str, Any]:
    campos = ("producto_id", "sucursal_id", "modo", "motivo_codigo", "vigente_desde")
    return {c: getattr(fila, c) for c in campos}


async def marcar(
    sesion: AsyncSession,
    producto_id: UUID,
    sucursal_id: UUID | None,
    motivo_codigo: str,
    motivo_texto: str | None = None,
    vigente_desde: date | None = None,
) -> NoReponerMarca:
    """Marca el producto como «No reponer» en toda la empresa o en una sucursal.

    Si ya está marcado en ese alcance (también con una `no_comprar` de antes, sin código), la reutiliza: actualiza el motivo y
    la fecha. Si en ese alcance hay otra regla (otro modo, CSL o piso), responde 409: no se pisa una regla que la persona armó
    con otro fin. Si se marca en toda la empresa y en alguna sucursal manda otra regla del producto, la marca lo avisa.
    """
    motivo = motivo_de_la_regla(motivo_codigo, motivo_texto)
    from abasto_api.compras.servicio import hoy  # noqa: PLC0415 -- servicio importa productos, que importa este módulo

    desde = vigente_desde or hoy()
    await _producto_existente(sesion, producto_id)
    if sucursal_id is not None:
        sucursal = (await sesion.execute(text("SELECT 1 FROM abasto.sucursal WHERE id = :s"), {"s": sucursal_id})).first()
        if sucursal is None:
            raise _error("sucursal_id", "Esa sucursal no existe.")
    actual = (
        await sesion.execute(
            text(
                "SELECT * FROM abasto.politica_asignada WHERE eliminado_en IS NULL AND alcance = 'producto' "
                "AND producto_id = :p AND sucursal_id IS NOT DISTINCT FROM CAST(:s AS uuid) FOR UPDATE"
            ),
            {"p": producto_id, "s": sucursal_id},
        )
    ).first()
    if actual is not None and actual.modo != "no_comprar":
        raise ErrorAbasto(CodigoError.CONFLICTO_UNICIDAD, mensaje=TEXTO_OTRA_REGLA)
    datos = {"p": producto_id, "s": sucursal_id, "motivo": motivo, "codigo": motivo_codigo, "desde": desde}
    if actual is None:
        fila = (
            await sesion.execute(
                text(
                    "INSERT INTO abasto.politica_asignada (alcance, producto_id, sucursal_id, modo, motivo, motivo_codigo, "
                    "vigente_desde) VALUES ('producto', :p, :s, 'no_comprar', :motivo, :codigo, :desde) RETURNING *"
                ),
                datos,
            )
        ).one()
        antes = None
    else:
        fila = (
            await sesion.execute(
                text(
                    "UPDATE abasto.politica_asignada SET motivo = :motivo, motivo_codigo = :codigo, vigente_desde = :desde "
                    "WHERE id = :id RETURNING *"
                ),
                {**datos, "id": actual.id},
            )
        ).one()
        antes = _auditable(actual)
    await registrar_auditoria(sesion, AccionAuditada.NO_REPONER_MARCADO, "politica_asignada", fila.id, antes, _auditable(fila))
    aviso = await _aviso_empresa(sesion, producto_id) if sucursal_id is None else None
    return NoReponerMarca(
        politica_id=fila.id, motivo=motivo, motivo_codigo=motivo_codigo, desde=desde, sucursal_id=sucursal_id, aviso=aviso
    )


async def deshacer(sesion: AsyncSession, politica_id: UUID) -> None:
    """«Volver a reponer»: borrado lógico de la marca; el próximo cálculo vuelve a considerar el producto."""
    fila = (
        await sesion.execute(
            text(f"SELECT * FROM abasto.politica_asignada WHERE id = :id AND {ES_NO_REPONER} FOR UPDATE"),  # noqa: S608
            {"id": politica_id},
        )
    ).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    await sesion.execute(text("UPDATE abasto.politica_asignada SET eliminado_en = now() WHERE id = :id"), {"id": politica_id})
    await registrar_auditoria(
        sesion, AccionAuditada.NO_REPONER_DESHECHO, "politica_asignada", politica_id, _auditable(fila), {"eliminada": True}
    )
