"""Claves de configuración que usa Better Auth, generadas desde la semilla (D23 y decisión 14.15 del plan B1)."""

import pytest

from infra.local.claves_auth import CLAVES, contenido_generado


@pytest.mark.criterio("RF-SEG-013.CA1", "RF-SEG-010.CA1")
def test_claves_auth_son_las_de_d23_mas_la_version_de_terminos() -> None:
    assert set(CLAVES) == {
        "contrasena_largo_min", "verificacion_correo_vigencia_horas", "recuperacion_contrasena_vigencia_minutos",
        "sesion_vigencia_dias_corridos", "sesion_super_admin_vigencia_horas", "login_bloqueo_intentos", "login_bloqueo_minutos",
        "jwt_api_vigencia_minutos", "tasa_correo_cuenta_por_destinatario_hora", "terminos_version_vigente",
        "reautenticacion_vigencia_minutos",
    }  # fmt: skip
    assert list(CLAVES) == sorted(CLAVES)


@pytest.mark.criterio("RF-SEG-013.CA1", "RF-SEG-010.CA1")
def test_contenido_generado_con_los_valores_de_la_semilla() -> None:
    texto = contenido_generado()
    assert texto.startswith("// Generado por `uv run python -m infra.local.claves_auth --escribir`. No editar a mano.\n")
    esperadas = (
        "  contrasena_largo_min: 10,",
        "  sesion_vigencia_dias_corridos: 7,",
        "  sesion_super_admin_vigencia_horas: 12,",
        "  jwt_api_vigencia_minutos: 5,",
        "  login_bloqueo_intentos: 10,",
        "  login_bloqueo_minutos: 15,",
        '  terminos_version_vigente: "2",',
        "  tasa_correo_cuenta_por_destinatario_hora: 3,",
    )
    for linea in esperadas:
        assert linea in texto.splitlines(), linea
    assert texto.endswith("} as const;\n")
    with pytest.raises(KeyError):
        contenido_generado({"contrasena_largo_min": 10})
