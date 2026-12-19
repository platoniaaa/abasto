"""Los límites de tasa que existían en la configuración pero ninguna ruta usaba (revisión 12-12-2026 #1, #16 y #37), sin base."""

from typing import Any

import pytest
from fastapi import APIRouter
from fastapi.routing import APIRoute

from abasto_api.rutas import cargas, cobro, comprador, compras


def _capturado(enrutador: APIRouter, camino: str, metodo: str = "POST") -> list[Any]:
    for ruta in enrutador.routes:
        if isinstance(ruta, APIRoute) and ruta.path == camino and metodo in (ruta.methods or set()):
            valores: list[Any] = []
            for dependencia in ruta.dependant.dependencies:
                for celda in getattr(dependencia.call, "__closure__", None) or ():
                    valores.append(celda.cell_contents)
            return valores
    raise AssertionError(f"No está la ruta {metodo} {camino}")


@pytest.mark.parametrize(
    ("enrutador", "camino", "clave"),
    [
        (cargas.enrutador, "/cargas/previas", "tasa_cargas_por_hora"),
        (compras.enrutador, "/cargas/productos", "tasa_cargas_por_hora"),
        (compras.enrutador, "/cargas/ventas", "tasa_cargas_por_hora"),
        (compras.enrutador, "/cargas/stock", "tasa_cargas_por_hora"),
        (compras.enrutador, "/cargas/proveedores", "tasa_cargas_por_hora"),
        (compras.enrutador, "/calculos", "tasa_recalculo_por_hora"),
        (comprador.enrutador, "/abastin/revision", "tasa_recalculo_por_hora"),
        (cobro.enrutador, "/plan/seguir", "tasa_solicitudes_plan_por_dia"),
    ],
)
def test_la_ruta_cuenta_en_su_limite(enrutador: APIRouter, camino: str, clave: str) -> None:
    assert clave in _capturado(enrutador, camino)


@pytest.mark.parametrize("camino", ["/solicitudes_plan_pago", "/solicitudes_plan_pago/contratar"])
def test_pedir_o_contratar_plan_cuenta_en_su_limite(camino: str) -> None:
    from abasto_api.rutas import plan_y_soporte

    assert "tasa_solicitudes_plan_por_dia" in _capturado(plan_y_soporte.enrutador, camino)


def test_consultar_invitacion_cuenta_por_ip() -> None:
    from abasto_api.rutas import invitaciones

    # Tercera vuelta (N12): su propia clave, no la del enlace del proveedor.
    assert "tasa_consulta_invitacion_por_minuto" in _capturado(invitaciones.enrutador, "/invitaciones/consultar")


def test_una_sucursal_no_se_contrata_sola() -> None:
    """Revisión 12-12-2026 #29: se rechaza antes de tocar la base."""
    import asyncio

    from abasto_api.errores import ErrorAbasto
    from abasto_api.plataforma import de_la_empresa

    async def contratar() -> None:
        await de_la_empresa.contratar(
            None,  # type: ignore[arg-type]
            None,  # type: ignore[arg-type]
            plan_codigo="una_sucursal",
            periodicidad="mensual",
            contacto_nombre="Ana",
            contacto_correo="ana@abasto.test",
            contacto_telefono=None,
            sucursales_estimadas=None,
            fecha_puesta_en_marcha=None,
            notas_cliente=None,
        )

    with pytest.raises(ErrorAbasto) as error:
        asyncio.run(contratar(), loop_factory=asyncio.SelectorEventLoop)
    assert error.value.codigo.value == "VALIDACION"


def test_el_espacio_sin_confirmar_tiene_tope() -> None:
    """Revisión 12-12-2026 #1 y #5: lo pendiente más lo nuevo no pasa `PENDIENTE_MAX_MB`."""
    from abasto_api.compras import cargas_previas
    from abasto_api.errores import ErrorAbasto

    mb = 1024 * 1024
    cargas_previas.exigir_espacio(40 * mb, 60 * mb)
    with pytest.raises(ErrorAbasto) as error:
        cargas_previas.exigir_espacio(40 * mb + 1, 60 * mb)
    assert error.value.codigo.value == "ARCHIVO_DEMASIADO_GRANDE"


def test_un_pedido_de_soporte_vence_en_su_plazo() -> None:
    """Revisión 12-12-2026 #32: un pedido sin respuesta ya no se puede autorizar días después."""
    from datetime import UTC, datetime, timedelta

    from abasto_api.plataforma.de_la_empresa import pedido_vencido
    from abasto_api.plataforma.panel import VENCER_ACCESOS_SOPORTE

    ahora = datetime(2026, 12, 12, 12, tzinfo=UTC)
    assert pedido_vencido(ahora - timedelta(seconds=1), ahora)
    assert not pedido_vencido(ahora + timedelta(hours=1), ahora)
    assert not pedido_vencido(None, ahora)
    assert "solicitud_vence_en <= now()" in str(VENCER_ACCESOS_SOPORTE)


def test_reenviar_la_invitacion_pasa_la_reautenticacion() -> None:
    """Revisión 12-12-2026 #38: la ruta ya no descarta la reautenticación que calcula."""
    import inspect

    from abasto_api.equipo.invitaciones import reenviar_invitacion
    from abasto_api.rutas import invitaciones

    assert "reautenticacion" in inspect.signature(reenviar_invitacion).parameters
    assert "claves, _reautenticacion" not in inspect.getsource(invitaciones.reenviar)
