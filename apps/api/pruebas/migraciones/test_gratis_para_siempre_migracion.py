"""La revisión `d3f5b7c9e1a2` (Gratis para siempre, T2 de confianza): esquema, siembra, límites propios y bajada.

Gratis sale de la semilla versionada; Premium y Corporativo reciben una copia de su versión vigente (con lo que el fundador haya
cambiado) con las dos funciones nuevas encendidas. La migración no mueve empresas: eso lo hace `pasar-prueba-a-gratis`.
"""

from decimal import Decimal
from typing import Any

import psycopg
import pytest

from infra.local.bd_local import aplicar_migraciones, bajar_migraciones

REVISION = "d3f5b7c9e1a2"
ANTERIOR = "b5c7e9a1d3f4"
_TOPE_DEL_FUNDADOR = """
    INSERT INTO abasto.plan (codigo, nombre, limite_sucursales, limite_usuarios, limite_productos, ia_tope_mensual_usd,
      red_multisucursal, abastin_permanente, conectores, canales_mensajeria, cobro_en_linea, onboarding_conversacional,
      portal_b2b, precio_mensual_clp, vigente_desde, motivo)
    SELECT codigo, nombre, limite_sucursales, 33, limite_productos, 55.00, red_multisucursal, abastin_permanente, conectores,
      canales_mensajeria, cobro_en_linea, onboarding_conversacional, portal_b2b, precio_mensual_clp,
      now(), 'tope cambiado por el fundador hoy (prueba)'
    FROM app.plan_vigente('pago')
"""
_GRATIS = (
    "SELECT limite_sucursales, limite_usuarios, limite_productos, limite_proveedores, limite_cargas_mes, "
    "limite_mensajes_abastin_mes, historial_meses, ia_tope_mensual_usd, abastin_permanente, onboarding_conversacional, "
    "red_multisucursal, conectores, canales_mensajeria, portal_b2b, envio_pedidos_proveedor, avisos_externos "
    "FROM app.plan_vigente('gratis')"
)
_PAGO = (
    "SELECT limite_usuarios, ia_tope_mensual_usd, limite_proveedores, limite_cargas_mes, limite_mensajes_abastin_mes, "
    "historial_meses, envio_pedidos_proveedor, avisos_externos, conectores FROM app.plan_vigente(%(codigo)s)"
)


def _fila(con: psycopg.Connection[Any], consulta: str, **parametros: object) -> tuple[Any, ...]:
    fila = con.execute(consulta, parametros or None).fetchone()
    assert fila is not None
    return tuple(fila)


@pytest.mark.bd
def test_gratis_para_siempre_sube_siembra_y_baja(base_vacia) -> None:
    aplicar_migraciones(base_vacia.migraciones, ANTERIOR)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        con.execute(_TOPE_DEL_FUNDADOR)
    aplicar_migraciones(base_vacia.migraciones, REVISION)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        assert _fila(con, _GRATIS) == (
            1, 2, 5000, 10, 4, 100, 3, Decimal("5.00"), True, True, False, False, False, False, False, False,
        )  # fmt: skip
        # Premium conserva el tope y el límite del fundador; los límites nuevos quedan sin tope y se encienden las funciones.
        assert _fila(con, _PAGO, codigo="pago") == (33, Decimal("55.00"), None, None, None, None, True, True, True)
        corporativo = _fila(con, _PAGO, codigo="corporativo")
        assert corporativo[2:8] == (None, None, None, None, True, True)
        # `una_sucursal` no recibe versión nueva: sus columnas nuevas quedan NULL y apagadas.
        assert _fila(con, _PAGO, codigo="una_sucursal")[2:8] == (None, None, None, None, False, False)
        # `prueba` sigue en el CHECK (main da de alta en ella) y, hasta el comando, conserva todo lo que tenía.
        assert _fila(con, _PAGO, codigo="prueba")[2:8] == (None, None, None, None, True, True)
        valida = con.execute(
            'SELECT app.limites_validos(\'{"limite_cargas_mes": 8, "historial_meses": 12, "limite_proveedores": 20, '
            '"limite_mensajes_abastin_mes": 500, "limite_sucursales": 3}\'::jsonb), '
            "app.limites_validos('{\"limite_inventado\": 1}'::jsonb), app.limites_validos('{\"limite_cargas_mes\": 1.5}'::jsonb)"
        ).fetchone()
        assert valida == (True, False, False)
        with pytest.raises(psycopg.errors.CheckViolation):
            con.execute(
                "INSERT INTO abasto.plan (codigo, nombre, limite_sucursales, limite_usuarios, limite_productos, "
                "ia_tope_mensual_usd, red_multisucursal, abastin_permanente, conectores, canales_mensajeria, cobro_en_linea, "
                "onboarding_conversacional, vigente_desde, limite_cargas_mes) "
                "VALUES ('gratis', 'x', 1, 1, 1, 0, false, false, false, false, false, false, now() + interval '1 day', -1)"
            )
    aplicar_migraciones(base_vacia.migraciones, REVISION)  # repetir no inserta otra versión
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        assert con.execute("SELECT count(*) FROM abasto.plan WHERE envio_pedidos_proveedor").fetchone() == (3,)
    bajar_migraciones(base_vacia.migraciones, ANTERIOR)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        columnas = con.execute(
            "SELECT count(*) FROM information_schema.columns WHERE table_schema = 'abasto' AND table_name = 'plan' "
            "AND column_name IN ('limite_proveedores', 'limite_cargas_mes', 'limite_mensajes_abastin_mes', 'historial_meses', "
            "'envio_pedidos_proveedor', 'avisos_externos')"
        ).fetchone()
        assert columnas == (0,)
        assert _fila(con, "SELECT limite_productos, ia_tope_mensual_usd FROM app.plan_vigente('gratis')") == (
            5000,
            Decimal("2.00"),
        )
        assert _fila(con, "SELECT limite_usuarios, ia_tope_mensual_usd FROM app.plan_vigente('pago')") == (33, Decimal("55.00"))
        assert con.execute("SELECT app.limites_validos('{\"limite_cargas_mes\": 8}'::jsonb)").fetchone() == (False,)
    aplicar_migraciones(base_vacia.migraciones, REVISION)


@pytest.mark.bd
def test_una_version_de_gratis_guardada_despues_de_la_fecha_fija_no_tapa_la_sembrada(base_vacia) -> None:
    """El fundador cambió Gratis (otro tope de IA) entre la fecha fija de la siembra y el despliegue: la sembrada rige igual."""
    aplicar_migraciones(base_vacia.migraciones, ANTERIOR)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        con.execute(_TOPE_DEL_FUNDADOR.replace("app.plan_vigente('pago')", "app.plan_vigente('gratis')"))
        assert _fila(con, "SELECT limite_usuarios, ia_tope_mensual_usd FROM app.plan_vigente('gratis')") == (33, Decimal("55.00"))
    aplicar_migraciones(base_vacia.migraciones, REVISION)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        assert _fila(con, _GRATIS) == (
            1, 2, 5000, 10, 4, 100, 3, Decimal("5.00"), True, True, False, False, False, False, False, False,
        )  # fmt: skip
    bajar_migraciones(base_vacia.migraciones, ANTERIOR)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        assert _fila(con, "SELECT limite_usuarios, ia_tope_mensual_usd FROM app.plan_vigente('gratis')") == (33, Decimal("55.00"))
