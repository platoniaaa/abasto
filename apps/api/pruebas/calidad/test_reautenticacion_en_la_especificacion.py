"""06 y 07 dicen lo que B1 construye: reautenticación con la contraseña (C3, D15) y las tablas de Better Auth de la v1 (D29)."""

import pytest
from utiles_especificacion import criterio_de, tabla_markdown

from infra.rutas import RUTA_06, RUTA_07

TITULO_3_3_4 = "3.3.4 Funciones `SECURITY DEFINER` permitidas (normativa)"


@pytest.mark.criterio("RF-SEG-009.CA2", "RF-BD-026.CA1")
def test_06_y_07_listan_las_tablas_de_better_auth_de_la_v1() -> None:
    for texto in (criterio_de(RUTA_06, "RF-SEG-009", "CA2"), criterio_de(RUTA_07, "RF-BD-026", "CA1")):
        for tabla in ("`jwks`", "`rateLimit`", "`bloqueo_ingreso`"):
            assert tabla in texto, tabla
        assert "`twoFactor`" not in texto and "C3" in texto and "D29" in texto


@pytest.mark.criterio("RF-BD-026.CA8", "RF-BD-026.CA1")
def test_07_no_cita_la_columna_de_la_2fa_en_la_v1() -> None:
    ca2 = criterio_de(RUTA_07, "RF-BD-026", "CA2")
    ca8 = criterio_de(RUTA_07, "RF-BD-026", "CA8")
    assert "tiene_2fa = false" in ca2 and 'coalesce("twoFactorEnabled"' not in ca2
    assert '"twoFactorEnabled"' not in ca8 and "reautenticado_en" in ca8


@pytest.mark.criterio("RF-SEG-012.CA1", "RF-SEG-012.CA2", "RF-SEG-012.CA3")
def test_06_pide_la_contrasena_y_no_el_codigo_totp_en_la_v1() -> None:
    for ca in ("CA1", "CA2", "CA3"):
        texto = criterio_de(RUTA_06, "RF-SEG-012", ca)
        assert "TOTP" not in texto or "B10" in texto, ca
    assert "contraseña" in criterio_de(RUTA_06, "RF-SEG-012", "CA1")
    assert "REAUTENTICACION_REQUERIDA" in criterio_de(RUTA_06, "RF-SEG-012", "CA2")
    ca3 = criterio_de(RUTA_06, "RF-SEG-012", "CA3")
    assert "`reauth_en`" in ca3 and "`mfa_en`" not in ca3 and "D15" in ca3


@pytest.mark.criterio("RF-ARQ-005.CA1")
def test_06_el_token_lleva_reauth_en_en_lugar_de_mfa() -> None:
    ca1 = criterio_de(RUTA_06, "RF-ARQ-005", "CA1")
    assert "`reauth_en`" in ca1 and "D15" in ca1
    assert "`mfa` (segundo factor verificado en esta sesión)" not in ca1
    assert "iss" in ca1 and "aud" in ca1 and "jti" in ca1  # el resto del token no cambia
    assert "B10" in criterio_de(RUTA_06, "RF-SEG-011", "CA9")


@pytest.mark.criterio("RF-SEG-009.CA2")
def test_07_sesion_vigente_devuelve_reautenticado_en() -> None:
    filas = [f for f in tabla_markdown(RUTA_07, TITULO_3_3_4) if f["Función"].startswith("`app.sesion_vigente(")]
    assert len(filas) == 1
    devuelve = filas[0]["Devuelve o hace"]
    assert "`reautenticado_en`" in devuelve and "segundo_factor_verificado_en" not in devuelve and "D15" in devuelve
