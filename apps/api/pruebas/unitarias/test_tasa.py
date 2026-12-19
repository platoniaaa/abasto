"""Los límites de tasa de la API: ventana móvil en memoria y claves de la tabla de 06 (Tarea 8 de B1; RF-SEG-017)."""

import re

import pytest
from utiles_auth import RelojFalso
from utiles_especificacion import claves_tasa_de_06, tabla_markdown

from abasto_api.autenticacion.tasa import SUJETO_POR_CLAVE, LimitadorTasa, LimiteTasa, claves_tasa_de_la_api
from abasto_api.claves import ClavesSolicitud
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.semilla import valores_configuracion_semilla
from infra.rutas import RUTA_06


@pytest.mark.criterio("RF-SEG-017.CA2", "RF-SEG-017.CA3")
def test_limitador_en_memoria_con_retry_after() -> None:
    reloj = RelojFalso(1000.0)
    limitador = LimitadorTasa(reloj=reloj)
    limite = LimiteTasa(clave="tasa_api_escritura_por_minuto", limite=60, ventana_segundos=60)
    for _ in range(60):
        limitador.consumir(limite, "u1")
    with pytest.raises(ErrorAbasto) as error:
        limitador.consumir(limite, "u1")
    assert (error.value.codigo, error.value.reintentar_en_segundos, error.value.detalle) == (
        CodigoError.DEMASIADAS_SOLICITUDES,
        60,
        {},
    )
    assert error.value.texto("") == "Hiciste muchas solicitudes seguidas. Espera 60 segundos y vuelve a intentar."
    limitador.consumir(limite, "u2")  # cada usuario tiene su contador
    reloj.avanzar(59.5)
    with pytest.raises(ErrorAbasto) as error:
        limitador.consumir(limite, "u1")
    assert error.value.reintentar_en_segundos == 1
    reloj.avanzar(0.5)
    limitador.consumir(limite, "u1")
    assert LimitadorTasa(reloj=reloj) is not limitador  # un contador por proceso (una sola instancia en B1, D2 de B0)


@pytest.mark.criterio("RF-SEG-017.CA2", "RF-SEG-017.CA4")
def test_claves_de_tasa_de_la_api() -> None:
    claves = claves_tasa_de_la_api(valores_configuracion_semilla())
    assert set(claves) == set(claves_tasa_de_06(RUTA_06)) - {"tasa_correo_cuenta_por_destinatario_hora"}
    assert len(claves) == 25 and claves["tasa_api_lectura_por_minuto"] == 300 and claves["tasa_invitaciones_por_dia"] == 20
    conteo = {
        f: fila["Clave del conteo"]
        for fila in tabla_markdown(RUTA_06, "RF-SEG-017 · Límites de tasa")
        for f in re.findall(r"`(tasa_[a-z_]+)`", fila["Clave de configuración"])
    }
    assert {c: SUJETO_POR_CLAVE[c] for c in claves} == {
        c: {
            "Usuario": "usuario",
            "Empresa": "empresa",
            "Origen": "origen",
            "Remitente": "remitente",
            "Destino": "destino",
            "Plataforma": "plataforma",
        }[conteo[c]]
        for c in claves
    }
    assert {
        ClavesSolicitud.por_defecto().limite(c).ventana_segundos
        for c in ("tasa_api_lectura_por_minuto", "tasa_cargas_por_hora", "tasa_invitaciones_por_dia")
    } == {60, 3600, 86400}


@pytest.mark.criterio("RF-SEG-017.CA5")
def test_tasa_no_reemplaza_el_tope_de_ia() -> None:
    assert "ia_tope_mensual_usd" not in claves_tasa_de_la_api(valores_configuracion_semilla())
    assert all(
        c.startswith("tasa_") for c in SUJETO_POR_CLAVE
    )  # el tope de IA lo aplica C6 (Tarea 9 y B7), además de estos límites


@pytest.mark.criterio("RF-SEG-017.CA3")
def test_limite_en_cero_responde_429_y_no_500() -> None:
    limitador = LimitadorTasa(reloj=RelojFalso(1000.0))
    limite = LimiteTasa(clave="tasa_api_lectura_por_minuto", limite=0, ventana_segundos=60)
    with pytest.raises(ErrorAbasto) as error:
        limitador.consumir(limite, "u1")
    assert (error.value.codigo, error.value.reintentar_en_segundos) == (CodigoError.DEMASIADAS_SOLICITUDES, 60)


def test_limitador_olvida_sujetos_vencidos_y_tiene_tope() -> None:
    """Revisión 12-12-2026 (#15, #18): tokens o IP inventados no pueden hacer crecer la memoria sin fin."""
    from abasto_api.autenticacion.tasa import BARRIDO_CADA_SEGUNDOS

    reloj = RelojFalso(1000.0)
    limitador = LimitadorTasa(reloj=reloj, max_sujetos=50)
    limite = LimiteTasa(clave="tasa_enlace_proveedor_token_por_minuto", limite=5, ventana_segundos=60)
    for n in range(500):
        limitador.consumir(limite, f"token-{n}")
        assert len(limitador) <= 50
    reloj.avanzar(60 + BARRIDO_CADA_SEGUNDOS)
    limitador.consumir(limite, "otro")
    assert len(limitador) == 1  # las colas vencidas se barrieron
    # El tope no rompe el conteo de un sujeto que sigue activo.
    for _ in range(5):
        limitador.consumir(limite, "u1")
    with pytest.raises(ErrorAbasto):
        limitador.consumir(limite, "u1")
