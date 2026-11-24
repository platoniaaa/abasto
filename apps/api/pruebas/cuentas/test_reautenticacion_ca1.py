"""Las acciones de 06 RF-SEG-012.CA1 piden una reautenticación reciente (revisión de la unión, hallazgos 2 y 3).

Con una sesión cuya última reautenticación es más vieja que `reautenticacion_vigencia_minutos`, cada ruta responde 403
`REAUTENTICACION_REQUERIDA` antes de tocar nada; con una reciente, el control deja pasar (la ruta puede fallar después por otra
cosa, como un id que no existe, pero nunca por la reautenticación).
"""

from datetime import timedelta
from typing import Any
from uuid import uuid4

import pytest

VIEJA = timedelta(minutes=30)
_ID = str(uuid4())
_IF_MATCH = {"If-Match": '"1"'}

RUTAS_DEL_PANEL: list[tuple[str, str, dict[str, Any] | None]] = [
    ("POST", f"/api/v1/plataforma/solicitudes_plan_pago/{_ID}/activar", {"forma_cobro": "transferencia"}),
    ("POST", f"/api/v1/plataforma/solicitudes_plan_pago/{_ID}/corregir_transferencia", {"motivo": "prueba"}),
    ("POST", f"/api/v1/plataforma/solicitudes_plan_pago/{_ID}/integrar", None),
    ("POST", f"/api/v1/plataforma/empresas/{_ID}/plan", {"codigo": "pago"}),
    ("POST", f"/api/v1/plataforma/empresas/{_ID}/suspender", {"motivo": "prueba"}),
    ("POST", f"/api/v1/plataforma/empresas/{_ID}/reactivar", {"motivo": "prueba"}),
    ("POST", "/api/v1/plataforma/accesos_soporte", {"empresa_id": _ID, "alcance": "lectura", "duracion_horas": 2, "motivo": "x"}),
    ("PUT", "/api/v1/plataforma/topes_ia", {"codigo": "pago", "ia_tope_mensual_usd": 31, "motivo": "prueba"}),
    ("PUT", "/api/v1/plataforma/precios", {}),
    ("PUT", f"/api/v1/plataforma/empresas/{_ID}/integracion", {"estado": "pendiente"}),
]
RUTAS_DE_EMPRESA: list[tuple[str, str, dict[str, Any] | None]] = [
    ("POST", "/api/v1/accesos_soporte", {"alcance": "lectura", "duracion_horas": 2, "motivo": "prueba"}),
    ("POST", f"/api/v1/accesos_soporte/{_ID}/autorizar", {"alcance": "lectura", "duracion_horas": 2}),
    ("POST", "/api/v1/conectores", {"tipo": "bsale", "credenciales": {"access_token": "token-sintetico"}}),
    ("POST", "/api/v1/conectores", {"tipo": "webhook"}),
    ("POST", f"/api/v1/conectores/{_ID}/credenciales", {"credenciales": {"access_token": "token-sintetico"}}),
    ("POST", f"/api/v1/conectores/{_ID}/rotar_secreto", None),
]


def _llamar(cuentas: Any, metodo: str, ruta: str, cuerpo: dict[str, Any] | None, cab: dict[str, str]) -> Any:
    return cuentas.cliente_sin_relanzar.request(metodo, ruta, json=cuerpo, headers={**cab, **_IF_MATCH})


def _codigo(r: Any) -> str | None:
    try:
        return r.json().get("error", {}).get("codigo")  # type: ignore[no-any-return]
    except ValueError:
        return None


def _revisar(cuentas: Any, rutas: list[tuple[str, str, dict[str, Any] | None]], vieja: Any, reciente: Any) -> list[str]:
    errores = []
    for metodo, ruta, cuerpo in rutas:
        r = _llamar(cuentas, metodo, ruta, cuerpo, vieja())
        if (r.status_code, _codigo(r)) != (403, "REAUTENTICACION_REQUERIDA"):
            errores.append(f"{metodo} {ruta} con reautenticación vieja: {r.status_code} {r.text[:160]}")
        r = _llamar(cuentas, metodo, ruta, cuerpo, reciente())
        if _codigo(r) == "REAUTENTICACION_REQUERIDA" or r.status_code >= 500:
            errores.append(f"{metodo} {ruta} con reautenticación reciente: {r.status_code} {r.text[:160]}")
    return errores


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-012.CA1", "RF-SEG-012.CA2")
def test_las_rutas_del_panel_de_ca1_piden_reautenticacion(cuentas: Any) -> None:
    sa = cuentas.persona("sara.ca1@abasto.test", "Sara Prueba", super_admin=True)
    errores = _revisar(
        cuentas,
        RUTAS_DEL_PANEL,
        lambda: cuentas.cabeceras(sa, reautenticado_hace=VIEJA),
        lambda: cuentas.cabeceras(sa),
    )
    assert errores == []


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-012.CA1", "RF-SEG-012.CA2")
def test_soporte_y_credenciales_de_integraciones_piden_reautenticacion(cuentas: Any) -> None:
    ana = cuentas.persona("ana.ca1@abasto.test", "Ana Prueba")
    empresa = cuentas.empresa(ana, "Reautenticación Uno", plan="pago")
    errores = _revisar(
        cuentas,
        RUTAS_DE_EMPRESA,
        lambda: cuentas.cabeceras(ana, empresa, reautenticado_hace=VIEJA),
        lambda: cuentas.cabeceras(ana, empresa),
    )
    assert errores == []
    # Crear un conector por archivo, sin credenciales ni secreto, no la pide.
    r = cuentas.cliente.post(
        "/api/v1/conectores", json={"tipo": "archivo"}, headers=cuentas.cabeceras(ana, empresa, reautenticado_hace=VIEJA)
    )
    assert _codigo(r) != "REAUTENTICACION_REQUERIDA", r.text
