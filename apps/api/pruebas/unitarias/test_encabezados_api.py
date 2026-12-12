"""Encabezados de seguridad de la API y tope de avisos de dispositivo nuevo (lista de seguridad del 12-12-2026), sin base."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from abasto_api.autenticacion.tasa import LimitadorTasa
from abasto_api.rutas.correos_persona import AVISOS_DISPOSITIVO_POR_DIA, aviso_de_dispositivo_cabe
from abasto_api.solicitud import CSP_API, ENCABEZADOS_SEGURIDAD, MiddlewareSolicitud


def _cliente() -> TestClient:
    app = FastAPI(docs_url="/docs")

    @app.get("/api/v1/algo")
    def algo() -> dict[str, int]:
        return {"ok": 1}

    app.add_middleware(MiddlewareSolicitud)
    return TestClient(app)


def test_cada_respuesta_trae_los_encabezados_de_seguridad() -> None:
    r = _cliente().get("/api/v1/algo")
    for clave, valor in ENCABEZADOS_SEGURIDAD.items():
        assert r.headers[clave] == valor
    assert r.headers["Content-Security-Policy"] == CSP_API
    assert _cliente().get("/no-existe").headers["X-Content-Type-Options"] == "nosniff"


def test_la_documentacion_local_no_lleva_csp() -> None:
    assert "Content-Security-Policy" not in _cliente().get("/docs").headers


def test_el_aviso_de_dispositivo_nuevo_tiene_tope_diario() -> None:
    """Revisión 12-12-2026 #30: inventar navegadores ya no gasta la cuota de correos de la plataforma."""
    limitador = LimitadorTasa()
    avisos = [aviso_de_dispositivo_cabe(limitador, "u1") for _ in range(AVISOS_DISPOSITIVO_POR_DIA.limite + 3)]
    assert avisos.count(True) == AVISOS_DISPOSITIVO_POR_DIA.limite
    assert aviso_de_dispositivo_cabe(limitador, "u2")


def test_quien_activo_la_segunda_clave_la_pone_aunque_no_sea_obligatoria() -> None:
    """Revisión 12-12-2026 #12: entrar con Google no pide el código; la API sí lo exige a quien activó la segunda clave."""
    from types import SimpleNamespace
    from typing import Any

    import pytest

    from abasto_api.autenticacion.contexto import _exigir_segundo_factor, segundo_factor_exigible
    from abasto_api.errores import ErrorAbasto

    def solicitud(obligatoria: bool) -> Any:
        return SimpleNamespace(
            app=SimpleNamespace(state=SimpleNamespace(config=SimpleNamespace(segunda_clave_obligatoria=obligatoria)))
        )

    assert not segundo_factor_exigible(solicitud(False), activo=False)
    assert segundo_factor_exigible(solicitud(False), activo=True)
    assert segundo_factor_exigible(solicitud(True), activo=False)
    with pytest.raises(ErrorAbasto):
        _exigir_segundo_factor(solicitud(False), mfa=False, activo=True)
    _exigir_segundo_factor(solicitud(False), mfa=True, activo=True)
    _exigir_segundo_factor(solicitud(False), mfa=False, activo=False)
