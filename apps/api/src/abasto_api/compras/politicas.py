"""Políticas asignadas por alcance (03 RF-MOT-075 y RF-MOT-076): crear, cambiar y borrar, con motivo y auditoría.

Alcances: `empresa`, `segmento` (con `segmento_codigo` `F?_V?` o `CRITICO`), `proveedor` y `producto`; los dos últimos pueden ir
con sucursal. Gana la más específica, campo por campo (lo resuelve el motor). El proveedor y el producto llegan por su código.
Las reglas de RF-MOT-076.CA2 se revisan aquí con el mensaje del campo que falla; la base las vuelve a revisar con sus CHECK.

Cuando se guarda un piso o un mínimo fijo de un producto que cubre más de `alerta_cobertura_max_dias_habiles` con la DD de la
corrida vigente, se pide confirmarlo con «Ojo: {M} unidades son {días} días hábiles de venta» (CA3).
TODO(definitiva): encolar la corrida `manual` al guardar (CA4; hoy se pide con «Calcular») y el buscador de origen.
"""

import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Final
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.compras import motor_entrada
from abasto_api.compras.configuracion_motor import completos
from abasto_api.errores import CampoInvalido, CodigoCampo, CodigoError, ErrorAbasto
from abasto_api.revision_fila import comprobar_revision
from abasto_motor.explicacion import n as numero_es

ALCANCES: Final = ("empresa", "segmento", "proveedor", "producto")
MODOS: Final = ("periodico", "minimo_maximo", "minimo_fijo", "contra_pedido", "no_comprar")
SEGMENTO: Final = re.compile(r"^(F[A-D]_V[A-C]|CRITICO)$")
_CAMPOS_EDITABLES: Final = ("modo", "csl_objetivo", "piso", "minimo_fijo", "revisar_en", "motivo")


@dataclass
class DatosPolitica:
    alcance: str
    sucursal_id: UUID | None = None
    segmento_codigo: str | None = None
    proveedor_codigo: str | None = None
    producto_codigo: str | None = None
    modo: str | None = None
    csl_objetivo: Decimal | None = None
    piso: Decimal | None = None
    minimo_fijo: Decimal | None = None
    revisar_en: datetime | None = None
    motivo: str = ""
    confirmar_cobertura: bool = False


def _error(campo: str, mensaje: str, codigo: CodigoCampo = CodigoCampo.VALOR_NO_PERMITIDO) -> ErrorAbasto:
    return ErrorAbasto(
        CodigoError.VALIDACION, mensaje=mensaje, campos=[CampoInvalido(campo=campo, codigo=codigo, mensaje=mensaje)]
    )


def _validar_valores(d: DatosPolitica) -> None:
    """RF-MOT-076.CA2: motivo, modo, CSL, piso y mínimo fijo."""
    if not d.motivo.strip():
        raise _error("motivo", "Escribe el motivo de la regla.", CodigoCampo.REQUERIDO)
    if d.modo is not None and d.modo not in MODOS:
        raise _error("modo", "Ese modo no existe.")
    if d.modo is None and d.csl_objetivo is None and d.piso is None and d.minimo_fijo is None:
        raise _error("modo", "La regla tiene que definir al menos el modo, el nivel de servicio, el piso o el mínimo fijo.")
    if d.modo == "minimo_fijo" and (d.minimo_fijo is None or d.minimo_fijo <= 0):
        raise _error("minimo_fijo", "Con modo mínimo fijo, el mínimo debe ser mayor que cero.", CodigoCampo.DEBE_SER_POSITIVO)
    if d.csl_objetivo is not None and not Decimal("0.5") <= d.csl_objetivo <= Decimal("0.995"):
        raise _error("csl_objetivo", "El nivel de servicio debe estar entre 0,50 y 0,995.", CodigoCampo.FUERA_DE_RANGO)
    if d.piso is not None and d.piso < 0:
        raise _error("piso", "El piso no puede ser negativo.", CodigoCampo.FUERA_DE_RANGO)
    if d.minimo_fijo is not None and d.minimo_fijo < 0:
        raise _error("minimo_fijo", "El mínimo fijo no puede ser negativo.", CodigoCampo.FUERA_DE_RANGO)


async def _resolver_alcance(sesion: AsyncSession, d: DatosPolitica) -> dict[str, Any]:
    """Las columnas del alcance, con el proveedor y el producto buscados por código (404 de campo si no existen)."""
    if d.alcance not in ALCANCES:
        raise _error("alcance", "Ese alcance no existe.")
    if d.sucursal_id is not None and d.alcance in ("empresa", "segmento"):
        raise _error("sucursal_id", "Una regla para toda la empresa o para un segmento no lleva sucursal.")
    columnas: dict[str, Any] = {"segmento_codigo": None, "proveedor_id": None, "producto_id": None, "sucursal_id": d.sucursal_id}
    if d.alcance == "segmento":
        codigo = (d.segmento_codigo or "").strip().upper()
        if not SEGMENTO.match(codigo):
            raise _error("segmento_codigo", "El segmento es CRITICO o F?_V? (por ejemplo FA_VA).", CodigoCampo.FORMATO_INVALIDO)
        columnas["segmento_codigo"] = codigo
    elif d.alcance in ("proveedor", "producto"):
        tabla, campo = ("proveedor", "proveedor_codigo") if d.alcance == "proveedor" else ("producto", "producto_codigo")
        codigo = (getattr(d, campo) or "").strip()
        fila = (
            await sesion.execute(
                text(f"SELECT id FROM abasto.{tabla} WHERE lower(codigo) = lower(:c) AND eliminado_en IS NULL"),  # noqa: S608
                {"c": codigo},
            )
        ).first()
        if fila is None:
            raise _error(campo, f"No encontramos el {tabla} {codigo or '(sin código)'}.", CodigoCampo.REQUERIDO)
        columnas[f"{tabla}_id"] = fila.id
    if d.sucursal_id is not None:
        existe = (
            await sesion.execute(
                text("SELECT 1 FROM abasto.sucursal WHERE id = :s AND eliminado_en IS NULL"), {"s": d.sucursal_id}
            )
        ).first()
        if existe is None:
            raise _error("sucursal_id", "Esa sucursal no existe.")
    return columnas


async def _revisar_cobertura(sesion: AsyncSession, producto_id: UUID | None, sucursal_id: UUID | None, d: DatosPolitica) -> None:
    """RF-MOT-076.CA3, con la DD que dejó el motor en la corrida vigente y el tope de la configuración vigente."""
    unidades = max(d.piso or 0, d.minimo_fijo or 0)
    if producto_id is None or unidades <= 0 or d.confirmar_cobertura:
        return
    vigente = await motor_entrada.configuracion_vigente(sesion)
    tope = float(completos(None if vigente is None else vigente[1]).get("alerta_cobertura_max_dias_habiles", 90))
    filas = await sesion.execute(
        text(
            "SELECT r.dd FROM abasto.resultado_motor r WHERE r.corrida_id = (SELECT id FROM abasto.corrida_motor "
            "ORDER BY creado_en DESC, id LIMIT 1) AND r.producto_id = :p AND (CAST(:s AS uuid) IS NULL OR r.sucursal_id = :s)"
        ),
        {"p": producto_id, "s": sucursal_id},
    )
    # Sin sucursal, la regla rige en todas: se mira la sucursal que menos vende, y una que no vende nunca termina el mínimo.
    dds = [float(f.dd) for f in filas if f.dd is not None]
    if not dds:
        return
    dd = min(dds)
    if dd <= 0:
        raise ErrorAbasto(
            CodigoError.CONFIRMACION_REQUERIDA,
            mensaje=f"Ojo: {numero_es(float(unidades))} unidades no se alcanzan a vender: este producto no tiene venta"
            + (" en esa sucursal." if sucursal_id is not None else " en alguna sucursal."),
            detalle={"dias_habiles": None},
        )
    if float(unidades) / dd > tope:
        dias = float(unidades) / dd
        raise ErrorAbasto(
            CodigoError.CONFIRMACION_REQUERIDA,
            mensaje=f"Ojo: {numero_es(float(unidades))} unidades son {numero_es(dias, 0)} días hábiles de venta.",
            detalle={"dias_habiles": round(dias, 1)},
        )


_LISTA = text(
    """
    SELECT a.id, a.revision, a.alcance, a.sucursal_id, s.nombre AS sucursal, a.segmento_codigo,
           pv.codigo AS proveedor_codigo, pv.nombre AS proveedor, p.codigo AS producto_codigo, p.descripcion AS producto,
           a.modo, a.csl_objetivo, a.piso, a.minimo_fijo, a.revisar_en, a.motivo, a.origen, u.nombre AS actualizado_por,
           a.actualizado_en
      FROM abasto.politica_asignada a
      LEFT JOIN abasto.sucursal s ON s.id = a.sucursal_id
      LEFT JOIN abasto.proveedor pv ON pv.id = a.proveedor_id
      LEFT JOIN abasto.producto p ON p.id = a.producto_id
      LEFT JOIN abasto.usuario u ON u.id = coalesce(a.actualizado_por, a.creado_por)
     WHERE a.eliminado_en IS NULL AND (CAST(:alcance AS text) IS NULL OR a.alcance = :alcance)
     ORDER BY array_position(ARRAY['producto', 'proveedor', 'segmento', 'empresa'], a.alcance), p.codigo, pv.codigo,
              a.segmento_codigo, s.nombre NULLS FIRST, a.creado_en
    """
)


async def listar(sesion: AsyncSession, alcance: str | None = None) -> list[Any]:
    return list(await sesion.execute(_LISTA, {"alcance": alcance}))


def _auditable(fila: Any) -> dict[str, Any]:
    # Sin el motivo: es texto libre y la auditoría no guarda correos ni nombres (06 RF-SEG-023.CA4).
    campos = ("alcance", "segmento_codigo", "proveedor_id", "producto_id", "sucursal_id", *_CAMPOS_EDITABLES[:-1])
    return {c: getattr(fila, c) for c in campos}


_MISMO_ALCANCE = text(
    """
    SELECT 1 FROM abasto.politica_asignada
     WHERE eliminado_en IS NULL AND alcance = :alcance AND segmento_codigo IS NOT DISTINCT FROM CAST(:segmento_codigo AS text)
       AND proveedor_id IS NOT DISTINCT FROM CAST(:proveedor_id AS uuid)
       AND producto_id IS NOT DISTINCT FROM CAST(:producto_id AS uuid)
       AND sucursal_id IS NOT DISTINCT FROM CAST(:sucursal_id AS uuid)
    """
)


def _a_quien(d: DatosPolitica) -> str:
    if d.alcance == "empresa":
        return "toda la empresa"
    if d.alcance == "segmento":
        return f"el segmento {(d.segmento_codigo or '').strip().upper()}"
    codigo = (d.proveedor_codigo if d.alcance == "proveedor" else d.producto_codigo) or ""
    return f"el {d.alcance} {codigo.strip()}" + (" en esa sucursal" if d.sucursal_id is not None else "")


async def crear(sesion: AsyncSession, d: DatosPolitica) -> UUID:
    _validar_valores(d)
    columnas = await _resolver_alcance(sesion, d)
    # Una sola regla vigente por alcance: con dos, cuál gana dependería del orden en que el motor las lee. El índice único
    # uq_politica_asignada_alcance_vigente cubre dos altas a la vez; esto da el mensaje.
    if (await sesion.execute(_MISMO_ALCANCE, {**columnas, "alcance": d.alcance})).first() is not None:
        raise ErrorAbasto(
            CodigoError.CONFLICTO_UNICIDAD, mensaje=f"Ya hay una regla para {_a_quien(d)}: cámbiala en vez de crear otra."
        )
    await _revisar_cobertura(sesion, columnas["producto_id"], columnas["sucursal_id"], d)
    fila = (
        await sesion.execute(
            text(
                """
                INSERT INTO abasto.politica_asignada (alcance, sucursal_id, segmento_codigo, proveedor_id, producto_id, modo,
                                                      csl_objetivo, piso, minimo_fijo, revisar_en, motivo)
                VALUES (:alcance, :sucursal_id, :segmento_codigo, :proveedor_id, :producto_id, :modo, :csl, :piso, :minimo,
                        :revisar_en, :motivo)
                RETURNING *
                """
            ),
            {
                **columnas,
                "alcance": d.alcance,
                "modo": d.modo,
                "csl": d.csl_objetivo,
                "piso": d.piso,
                "minimo": d.minimo_fijo,
                "revisar_en": d.revisar_en,
                "motivo": d.motivo.strip()[:300],
            },
        )
    ).one()
    await registrar_auditoria(
        sesion, AccionAuditada.POLITICA_ASIGNADA_CREADA, "politica_asignada", fila.id, None, _auditable(fila)
    )
    return UUID(str(fila.id))


async def _bloquear(sesion: AsyncSession, politica_id: UUID, revision: int) -> Any:
    fila = (
        await sesion.execute(
            text("SELECT * FROM abasto.politica_asignada WHERE id = :id AND eliminado_en IS NULL FOR UPDATE"),
            {"id": politica_id},
        )
    ).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    comprobar_revision(int(fila.revision), revision)
    return fila


async def cambiar(sesion: AsyncSession, politica_id: UUID, revision: int, cambios: dict[str, Any]) -> None:
    """Cambia los campos que vienen; el alcance no cambia (otra regla es otra fila)."""
    antes = await _bloquear(sesion, politica_id, revision)
    valores = {c: cambios.get(c, getattr(antes, c)) for c in _CAMPOS_EDITABLES}
    d = DatosPolitica(
        alcance=antes.alcance,
        sucursal_id=antes.sucursal_id,
        modo=valores["modo"],
        csl_objetivo=valores["csl_objetivo"],
        piso=valores["piso"],
        minimo_fijo=valores["minimo_fijo"],
        revisar_en=valores["revisar_en"],
        motivo=valores["motivo"] or "",
        confirmar_cobertura=bool(cambios.get("confirmar_cobertura")),
    )
    _validar_valores(d)
    # CA3 mira las unidades: si el piso y el mínimo fijo no cambian (por ejemplo, solo el motivo), no se vuelve a preguntar.
    if any(valores[c] != getattr(antes, c) for c in ("piso", "minimo_fijo")):
        await _revisar_cobertura(sesion, antes.producto_id, antes.sucursal_id, d)
    valores["motivo"] = d.motivo.strip()[:300]
    despues = (
        await sesion.execute(
            text(
                "UPDATE abasto.politica_asignada SET modo = :modo, csl_objetivo = :csl_objetivo, piso = :piso, "
                "minimo_fijo = :minimo_fijo, revisar_en = :revisar_en, motivo = :motivo WHERE id = :id RETURNING *"
            ),
            {**valores, "id": politica_id},
        )
    ).one()
    await registrar_auditoria(
        sesion,
        AccionAuditada.POLITICA_ASIGNADA_CAMBIADA,
        "politica_asignada",
        politica_id,
        _auditable(antes),
        _auditable(despues),
    )


async def borrar(sesion: AsyncSession, politica_id: UUID, revision: int) -> None:
    """Borrado lógico (la API nunca hace `DELETE`), auditado con lo que había."""
    antes = await _bloquear(sesion, politica_id, revision)
    await sesion.execute(text("UPDATE abasto.politica_asignada SET eliminado_en = now() WHERE id = :id"), {"id": politica_id})
    await registrar_auditoria(
        sesion, AccionAuditada.POLITICA_ASIGNADA_BORRADA, "politica_asignada", politica_id, _auditable(antes), {"eliminada": True}
    )
