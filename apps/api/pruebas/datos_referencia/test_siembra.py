"""Tablas de referencia y su siembra (07 RF-BD-029.CA1, CA3 y CA4; RF-BD-001.CA4)."""

from datetime import date
from decimal import Decimal

import psycopg
import pytest
from migraciones.utiles import huella_de_referencia, sembrar_referencia
from sqlalchemy import create_engine
from utiles_bd import plan_vigente, tablas_insertadas_por_revisiones, valores_vigentes
from utiles_especificacion import CLAVES_EXCLUIDAS_C3, claves_p_de_00, claves_tasa_de_06, transiciones_de_00

from abasto_api.ubicaciones import RUTA_MIGRACIONES
from abasto_api.url_conexion import url_sqlalchemy
from infra.rutas import RUTA_00, RUTA_06

RUTAS_00 = RUTA_00


@pytest.mark.bd
# Atada a la cabeza: los planes de referencia cambiaron a propósito (decisiones del 18 y 20-11-2026). La referencia B0
# (origin/main) nunca se desplegó; desde el primer despliegue la compatibilidad se mide contra una etiqueta v*.
@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-BD-029.CA1")
def test_planes_sembrados(conexion_migrada) -> None:
    gratis, pago = plan_vigente(conexion_migrada, "gratis"), plan_vigente(conexion_migrada, "pago")
    assert (
        gratis.limite_sucursales,
        gratis.limite_usuarios,
        gratis.limite_productos,
        gratis.ia_tope_mensual_usd,
        gratis.precio_mensual_clp,
    ) == (1, 2, 5000, Decimal("5.00"), Decimal("0"))
    # Gratis para siempre (25-11-2026): límites suaves y Abasto incluido; el envío al proveedor y los avisos externos son de
    # Premium.
    assert (gratis.limite_proveedores, gratis.limite_cargas_mes, gratis.limite_mensajes_abastin_mes, gratis.historial_meses) == (
        10,
        4,
        100,
        3,
    )
    assert gratis.onboarding_conversacional and gratis.abastin_permanente
    assert not any(
        (
            gratis.red_multisucursal,
            gratis.conectores,
            gratis.canales_mensajeria,
            gratis.cobro_en_linea,
            gratis.portal_b2b,
            gratis.envio_pedidos_proveedor,
            gratis.avisos_externos,
        )
    )
    assert (
        pago.limite_sucursales,
        pago.limite_usuarios,
        pago.limite_productos,
        pago.ia_tope_mensual_usd,
        pago.precio_mensual_clp,
    ) == (16, 30, 50000, Decimal("30.00"), None)
    # Premium del 18-11-2026: aprobaciones por WhatsApp o Teams (canales). Desde el 02-12-2026 deja el archivo listo para el
    # portal B2B del proveedor (`portal_b2b`); Corporativo además lo carga en el portal.
    assert (
        pago.red_multisucursal
        and pago.abastin_permanente
        and pago.canales_mensajeria
        and pago.conectores  # 20-11-2026: Premium integra el sistema de ventas del cliente (conectores)
        and pago.portal_b2b
        and not any((pago.onboarding_conversacional, pago.cobro_en_linea))
    )
    assert pago.envio_pedidos_proveedor and pago.avisos_externos and pago.limite_cargas_mes is None
    corporativo = plan_vigente(conexion_migrada, "corporativo")
    assert corporativo.portal_b2b and corporativo.canales_mensajeria and corporativo.conectores
    assert corporativo.envio_pedidos_proveedor and corporativo.avisos_externos and corporativo.historial_meses is None


@pytest.mark.bd
@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-BD-029.CA1")
def test_configuracion_con_todas_las_claves_p(conexion_migrada) -> None:
    sembradas = valores_vigentes(conexion_migrada)
    assert {"bd_pool_api_max", "bd_pool_trabajador_max", "retencion_auditoria_meses"} <= claves_p_de_00(RUTAS_00)
    tasas = claves_tasa_de_06(RUTA_06)
    # Las claves `tasa_*` concretas de 06 RF-SEG-017 se siembran con su límite por defecto (decisión 18 del plan).
    assert set(sembradas) == (claves_p_de_00(RUTAS_00) - CLAVES_EXCLUIDAS_C3) | set(tasas)
    assert {"tasa_api_lectura_por_minuto", "tasa_abastin_por_dia", "tasa_webhooks_por_minuto"} <= set(tasas)
    assert {k: sembradas[k] for k in tasas} == tasas
    assert {
        k: sembradas[k]
        for k in (
            "api_pagina_defecto",
            "api_pagina_max",
            "bd_pool_api_max",
            "bd_pool_trabajador_max",
            "bd_timeout_api_segundos",
            "dependencia_antiguedad_min_dias_corridos",
        )
    } == {
        "api_pagina_defecto": 50,
        "api_pagina_max": 500,
        "bd_pool_api_max": 10,
        "bd_pool_trabajador_max": 5,
        "bd_timeout_api_segundos": 15,
        "dependencia_antiguedad_min_dias_corridos": 14,
    }


@pytest.mark.bd
@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-BD-029.CA1")
def test_transiciones_de_00(conexion_migrada) -> None:
    sembradas = set(conexion_migrada.execute("SELECT entidad, desde, hacia FROM abasto.transicion_permitida").fetchall())
    assert sembradas == transiciones_de_00(RUTAS_00)
    assert {
        ("orden_compra", "_nueva", "borrador"),
        ("orden_compra", "por_aprobar", "aprobada"),
        ("envio_correo", "en_cola", "suprimido_en_pruebas"),
    } <= sembradas


@pytest.mark.bd
@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-BD-029.CA1")
def test_feriados_cubren_el_rango(conexion_migrada) -> None:
    minimo, maximo = conexion_migrada.execute("SELECT min(fecha), max(fecha) FROM abasto.feriado").fetchone()
    assert minimo == date(2024, 1, 1)
    assert date(2027, 12, 25) <= maximo <= date(2027, 12, 31)
    assert conexion_migrada.execute("SELECT tipo FROM abasto.feriado WHERE fecha = '2026-09-18'").fetchone() == ("irrenunciable",)


@pytest.mark.bd
# Atada a la cabeza: el sembrador de B0 (origin/main) re-insertaría la transición `traslado` borrador → enviado, que la
# revisión b7e2c4a9d351 (traslados) quitó a propósito (ahora pasa por aprobado). Esa referencia nunca se desplegó, así que
# no hay código viejo en producción que re-siembre; desde el primer despliegue la compatibilidad se mide contra una etiqueta v*.
@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-BD-029.CA3")
def test_siembra_dos_veces_da_lo_mismo(base_desechable) -> None:
    with create_engine(url_sqlalchemy(base_desechable.migraciones)).begin() as conexion:
        antes = huella_de_referencia(conexion)
        assert sembrar_referencia(conexion) == 0
        assert huella_de_referencia(conexion) == antes


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-001.CA4")
@pytest.mark.parametrize(
    "sentencia",
    [
        "INSERT INTO abasto.feriado (fecha, nombre, tipo) VALUES ('2026-01-02', 'x', 'otro')",
        "INSERT INTO abasto.feriado (fecha, nombre, tipo, region_codigo) VALUES ('2026-01-02', 'x', 'nacional', 'CL-RM')",
    ],
)
def test_restricciones_de_feriado(conexion_desechable, sentencia: str) -> None:
    with pytest.raises(psycopg.errors.CheckViolation):
        conexion_desechable.execute(sentencia)


@pytest.mark.criterio("RF-BD-029.CA4")
def test_migraciones_solo_siembran_referencia() -> None:
    assert tablas_insertadas_por_revisiones(RUTA_MIGRACIONES) <= {
        "plan",
        "configuracion_plataforma",
        "transicion_permitida",
        "feriado",
        "agenda_configuracion",  # su única fila con los valores por defecto (01 RF-PLAT-074)
    }
