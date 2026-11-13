"""La red del plan Pago en la corrida: traslados sugeridos desde la bodega central (03 RF-MOT-110 y RF-MOT-115; 04 RF-TRA-001).

`servicio.correr_calculo` llama a `aplicar_red` entre el cálculo y el guardado, y a `guardar_traslados` después de insertar los
resultados. Sin `red_multisucursal` o sin bodega central activa no hace nada: la corrida queda sin filas de
`resultado_traslado` (RF-MOT-110.CA1 y CA2).

TODO(definitiva): el documento `traslado` (04 RF-TRA-002 a 007: borrador, envío, recepción) y la lógica completa de red.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.planes import ClaveFuncion, funcion_habilitada
from abasto_motor.red import TIPO_ENTRE_SUCURSALES, TrasladoSugerido, explicar_traslado, numero, traslados_desde_central

_SUCURSALES = text("SELECT id, codigo, nombre, rol FROM abasto.sucursal WHERE activa AND eliminado_en IS NULL ORDER BY codigo")


@dataclass
class Red:
    """Lo que la corrida sabe de la red: la central, los nombres y los traslados que sugirió."""

    central_id: str | None = None
    nombres: dict[str, str] = field(default_factory=dict)
    traslados: list[TrasladoSugerido] = field(default_factory=list)


async def aplicar_red(sesion: AsyncSession, filas: list[dict[str, Any]]) -> Red:
    """Sugiere los traslados y ajusta la compra de los destinos en `filas` (las de `reposicion.calcular`)."""
    red = Red()
    if not await funcion_habilitada(sesion, ClaveFuncion.RED_MULTISUCURSAL):
        return red
    sucursales = (await sesion.execute(_SUCURSALES)).all()
    central = next((s for s in sucursales if s.rol == "bodega_central"), None)
    if central is None:
        return red
    red.central_id = str(central.id)
    red.nombres = {str(s.id): s.nombre for s in sucursales}
    codigos = {str(s.id): s.codigo for s in sucursales}
    red.traslados = traslados_desde_central(filas, red.central_id, codigos)
    return red


def pasos_de_red(fila: dict[str, Any], red: Red) -> list[str]:
    """Las líneas que la red agrega a la explicación de una fila."""
    pasos: list[str] = []
    for traslado in red.traslados:
        if traslado.destino_id == fila["sucursal_id"] and traslado.producto_id == fila["producto_id"]:
            pasos.extend(explicar_traslado(traslado, red.nombres.get(traslado.origen_id, "la bodega central")))
            pasos.append(
                f"Con eso te faltan {numero(fila['cantidad_bruta'])} u y la compra queda en {numero(fila['sugerido'])} u."
            )
    if fila.get("traslado_enviado"):
        pasos.append(f"Desde aquí se sugiere enviar {numero(fila['traslado_enviado'])} u a las sucursales a las que les falta.")
    return pasos


async def guardar_traslados(sesion: AsyncSession, corrida_id: UUID, red: Red, ids_producto: dict[str, UUID]) -> None:
    if not red.traslados:
        return
    await sesion.execute(
        text(
            """
            INSERT INTO abasto.resultado_traslado
                (corrida_id, producto_id, sucursal_origen_id, sucursal_destino_id, tipo, cantidad, motivo, explicacion)
            VALUES (:corrida, :producto, :origen, :destino, :tipo, :cantidad, :motivo, CAST(:explicacion AS text[]))
            """
        ),
        [
            {
                "corrida": corrida_id,
                "producto": ids_producto[t.producto_id],
                "origen": UUID(t.origen_id),
                "destino": UUID(t.destino_id),
                "tipo": TIPO_ENTRE_SUCURSALES,
                "cantidad": t.cantidad,
                "motivo": t.motivo,
                "explicacion": explicar_traslado(t, red.nombres.get(t.origen_id, "la bodega central")),
            }
            for t in red.traslados
        ],
    )


_TRASLADOS = text(
    """
    SELECT t.id, p.codigo, p.descripcion, o.nombre AS origen, d.nombre AS destino, t.sucursal_origen_id,
           t.sucursal_destino_id, t.tipo, t.cantidad, t.motivo, t.explicacion
      FROM abasto.resultado_traslado t
      JOIN abasto.producto p ON p.id = t.producto_id
      JOIN abasto.sucursal o ON o.id = t.sucursal_origen_id
      JOIN abasto.sucursal d ON d.id = t.sucursal_destino_id
     WHERE t.corrida_id = :corrida
     ORDER BY d.nombre, p.codigo
    """
)


async def traslados_de_la_corrida(sesion: AsyncSession, corrida_id: UUID) -> Sequence[Any]:
    return (await sesion.execute(_TRASLADOS, {"corrida": corrida_id})).all()
