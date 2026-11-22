"""`cargar_configuracion`: secretos obligatorios, roles por pieza y documentos de secretos (06 RF-SEG-014)."""

import re
from pathlib import Path

import pytest
from utiles_especificacion import tabla_markdown

from abasto_api.aplicacion import crear_aplicacion
from abasto_api.config import SECRETOS, Configuracion, ErrorConfiguracion, cargar_configuracion
from abasto_api.ubicaciones import RUTA_ENV_EJEMPLO
from infra.local.bd_local import leer_env
from infra.rutas import RAIZ_REPO

BASE = {
    "ABASTO_AMBIENTE": "local",
    "ABASTO_VERSION": "abc1234",
    "BD_API_URL": "postgresql://abasto_api:x@127.0.0.1:5432/abasto",
    "BD_TRABAJADOR_URL": "postgresql://abasto_worker:y@127.0.0.1:5432/abasto",
    "CURSOR_CLAVE_HMAC": "k" * 40,
    "ABASTO_ENLACES_CLAVE": "e" * 40,
    "TRABAJADOR_EN_PROCESO": "no",
    "ABASTO_WEB_ORIGEN": "http://localhost:3000",
    "ABASTO_WEB_JWKS_URL": "http://localhost:3000/api/auth/jwks",
}

NOMBRES_DE_DESPLIEGUE = {
    "BD_MIGRACIONES_PRUEBAS_URL",
    "BD_RESPALDO_PRUEBAS_URL",
    "RENDER_GANCHO_PRUEBAS",
    "VERCEL_TOKEN",
    "HASHES_PROHIBIDOS",
    "BD_CLAVE_ABASTO_MIGRACIONES",
    "BD_CLAVE_ABASTO_API",
    "BD_CLAVE_ABASTO_WORKER",
    "BD_CLAVE_ABASTO_AUTH",
    "BD_CLAVE_ABASTO_RESPALDO",
}


def ejemplo_vacio(tmp_path: Path) -> Path:
    """Un `.env.example` con los mismos nombres que el real y todos los valores vacíos."""
    ruta = tmp_path / ".env.example"
    ruta.write_text("".join(f"{nombre}=\n" for nombre in leer_env(RUTA_ENV_EJEMPLO)), encoding="utf-8")
    return ruta


@pytest.mark.criterio("RF-SEG-014.CA4")
def test_falta_un_secreto(tmp_path: Path) -> None:
    with pytest.raises(ErrorConfiguracion, match="Falta la variable de entorno CURSOR_CLAVE_HMAC"):
        cargar_configuracion({k: v for k, v in BASE.items() if k != "CURSOR_CLAVE_HMAC"}, ejemplo_vacio(tmp_path))


@pytest.mark.criterio("RF-ARQ-005.CA3")
@pytest.mark.parametrize("variable", ["ABASTO_WEB_ORIGEN", "ABASTO_WEB_JWKS_URL"])
def test_origen_de_la_web_y_su_jwks_son_obligatorios(tmp_path: Path, variable: str) -> None:
    with pytest.raises(ErrorConfiguracion, match=f"Falta la variable de entorno {variable}"):
        cargar_configuracion({k: v for k, v in BASE.items() if k != variable}, ejemplo_vacio(tmp_path))
    configuracion = cargar_configuracion(BASE, ejemplo_vacio(tmp_path))
    assert (configuracion.web_origen, configuracion.web_jwks_url) == (BASE["ABASTO_WEB_ORIGEN"], BASE["ABASTO_WEB_JWKS_URL"])


@pytest.mark.criterio("RF-ARQ-005.CA3")
def test_el_trabajador_aparte_no_exige_las_variables_de_la_web(tmp_path: Path) -> None:
    sin_web = {k: v for k, v in BASE.items() if k not in ("ABASTO_WEB_ORIGEN", "ABASTO_WEB_JWKS_URL")}
    configuracion = cargar_configuracion(sin_web, ejemplo_vacio(tmp_path), verifica_tokens=False)
    assert (configuracion.web_origen, configuracion.web_jwks_url) == (None, None)
    with pytest.raises(ErrorConfiguracion, match="Falta la variable de entorno ABASTO_WEB_ORIGEN"):
        cargar_configuracion(sin_web, ejemplo_vacio(tmp_path))
    with pytest.raises(ErrorConfiguracion, match="Falta la variable de entorno ABASTO_WEB_ORIGEN"):
        crear_aplicacion(configuracion)  # la API sí verifica tokens: no se arma sin la web


@pytest.mark.criterio("RF-ARQ-005.CA3")
@pytest.mark.parametrize("variable", ["ABASTO_WEB_ORIGEN", "ABASTO_WEB_JWKS_URL"])
def test_origen_de_la_web_exige_https_en_pruebas_y_produccion(tmp_path: Path, variable: str) -> None:
    seguras = {
        k: BASE[k] + "?sslmode=verify-full&sslrootcert=infra/certificados/supabase-pruebas.crt"
        for k in ("BD_API_URL", "BD_TRABAJADOR_URL")
    }
    https = {"ABASTO_WEB_ORIGEN": "https://web.abasto.test", "ABASTO_WEB_JWKS_URL": "https://web.abasto.test/api/auth/jwks"}
    base = BASE | seguras | {"SENTRY_DSN_API": "https://k@o1.ingest.us.sentry.io/1"}
    una_con_http = base | {k: v for k, v in https.items() if k != variable}  # la otra variable ya es https://
    for ambiente in ("pruebas", "produccion"):
        with pytest.raises(ErrorConfiguracion, match=f"{variable} debe empezar con https:// en el ambiente {ambiente}"):
            cargar_configuracion(una_con_http | {"ABASTO_AMBIENTE": ambiente}, ejemplo_vacio(tmp_path))
    assert cargar_configuracion(base | https | {"ABASTO_AMBIENTE": "pruebas"}, ejemplo_vacio(tmp_path)).ambiente == "pruebas"
    for ambiente in ("local", "ci"):  # en local y en CI vale http://localhost
        assert cargar_configuracion(BASE | {"ABASTO_AMBIENTE": ambiente}, ejemplo_vacio(tmp_path)).ambiente == ambiente


@pytest.mark.criterio("RF-SEG-014.CA4")
def test_secreto_igual_al_ejemplo(tmp_path: Path) -> None:
    ejemplo = tmp_path / ".env.example"
    ejemplo.write_text("CURSOR_CLAVE_HMAC=" + "k" * 40 + "\n")
    with pytest.raises(ErrorConfiguracion, match="CURSOR_CLAVE_HMAC tiene el valor de ejemplo de .env.example"):
        cargar_configuracion(BASE, ejemplo)


@pytest.mark.criterio("RF-SEG-014.CA4")
def test_secretos_sin_valor_por_defecto() -> None:
    assert all(Configuracion.model_fields[c].is_required() for c in ("bd_api_url", "bd_trabajador_url", "cursor_clave_hmac"))


@pytest.mark.criterio("RNF-SEG-001.CA2", "RF-ARQ-006.CA4")
def test_pruebas_exige_verify_full(tmp_path: Path) -> None:
    entorno = BASE | {
        "ABASTO_AMBIENTE": "pruebas",
        "SENTRY_DSN_API": "https://k@o1.ingest.us.sentry.io/1",
        "ABASTO_WEB_ORIGEN": "https://web.abasto.test",
        "ABASTO_WEB_JWKS_URL": "https://web.abasto.test/api/auth/jwks",
    }
    with pytest.raises(ErrorConfiguracion, match="BD_API_URL debe usar sslmode=verify-full en el ambiente pruebas"):
        cargar_configuracion(entorno, ejemplo_vacio(tmp_path))
    seguras = {
        k: entorno[k] + "?sslmode=verify-full&sslrootcert=infra/certificados/supabase-pruebas.crt"
        for k in ("BD_API_URL", "BD_TRABAJADOR_URL")
    }
    assert cargar_configuracion(entorno | seguras, ejemplo_vacio(tmp_path)).ambiente == "pruebas"


@pytest.mark.criterio("RF-SEG-014.CA5", "RF-SEG-002.CA5")
def test_cada_pieza_con_su_rol(tmp_path: Path) -> None:
    with pytest.raises(ErrorConfiguracion, match="BD_TRABAJADOR_URL debe conectarse con abasto_worker"):
        cargar_configuracion(BASE | {"BD_TRABAJADOR_URL": BASE["BD_API_URL"]}, ejemplo_vacio(tmp_path))
    for usuario in ("postgres", "service_role", "anon", "authenticated"):
        with pytest.raises(ErrorConfiguracion, match="BD_API_URL debe conectarse con abasto_api"):
            cargar_configuracion(
                BASE | {"BD_API_URL": f"postgresql://{usuario}:x@127.0.0.1:5432/abasto"}, ejemplo_vacio(tmp_path)
            )
    pooler = BASE | {
        "BD_API_URL": "postgresql://abasto_api.ref123:x@h:5432/postgres",
        "BD_TRABAJADOR_URL": "postgresql://abasto_worker.ref123:y@h:5432/postgres",
    }
    assert cargar_configuracion(pooler, ejemplo_vacio(tmp_path))


@pytest.mark.criterio("RF-SEG-014.CA5", "RF-SEG-002.CA5")
@pytest.mark.parametrize(
    "consulta",
    [
        "?user=postgres",
        "?sslmode=verify-full&USER=postgres",
        "?host=otro.example",
        "?hostaddr=10.0.0.1",
        "?options=-c%20role%3Dpostgres",
        "?service=x",
    ],
)
def test_consulta_no_sobrescribe_rol_ni_destino(tmp_path: Path, consulta: str) -> None:
    with pytest.raises(ErrorConfiguracion, match="BD_API_URL no admite el parámetro") as error:
        cargar_configuracion(BASE | {"BD_API_URL": BASE["BD_API_URL"] + consulta}, ejemplo_vacio(tmp_path))
    assert error.value.variable == "BD_API_URL"
    assert "postgres" not in str(error.value)


@pytest.mark.criterio("RNF-SEG-001.CA2", "RF-ARQ-006.CA4")
@pytest.mark.parametrize(
    "consulta",
    ["?sslmode=disable&sslmode=verify-full", "?sslmode=verify-full&sslmode=disable"],
)
def test_sslmode_repetido_se_rechaza(tmp_path: Path, consulta: str) -> None:
    entorno = BASE | {"ABASTO_AMBIENTE": "pruebas", "SENTRY_DSN_API": "https://k@o1.ingest.us.sentry.io/1"}
    with pytest.raises(ErrorConfiguracion, match="BD_API_URL no admite el parámetro sslmode repetido"):
        cargar_configuracion(entorno | {"BD_API_URL": BASE["BD_API_URL"] + consulta}, ejemplo_vacio(tmp_path))


@pytest.mark.criterio("RF-SEG-014.CA4")
def test_cursor_clave_corta(tmp_path: Path) -> None:
    with pytest.raises(ErrorConfiguracion) as error:
        cargar_configuracion(BASE | {"CURSOR_CLAVE_HMAC": "k" * 31}, ejemplo_vacio(tmp_path))
    assert error.value.variable == "CURSOR_CLAVE_HMAC"
    assert "k" * 31 not in str(error.value)
    assert cargar_configuracion(BASE | {"CURSOR_CLAVE_HMAC": "k" * 32}, ejemplo_vacio(tmp_path))


@pytest.mark.criterio("RF-ARQ-002.CA4")
def test_env_ejemplo_sin_valores() -> None:
    assert {k: v for k, v in leer_env(RUTA_ENV_EJEMPLO).items() if v} == {}


@pytest.mark.criterio("RF-SEG-014.CA2")
def test_secretos_md_lista_todo_sin_valores() -> None:
    filas = tabla_markdown(RAIZ_REPO / "docs/operacion/secretos.md", "Secretos")
    nombres = {f["Nombre"].strip("`") for f in filas}
    assert SECRETOS | NOMBRES_DE_DESPLIEGUE <= nombres
    # Una celda de «Nombre» es un nombre de variable (hasta 27 letras); en las demás columnas no puede haber un valor.
    assert not any(re.search(r"://|[A-Za-z0-9_\-]{24,}", c) for f in filas for k, c in f.items() if k != "Nombre")
    assert not any("://" in f["Nombre"] for f in filas)


@pytest.mark.criterio("RF-SEG-014.CA6")
def test_runbook_cubre_cada_secreto() -> None:
    runbook = (RAIZ_REPO / "docs/runbooks/rotar-secreto.md").read_text(encoding="utf-8")
    assert all(
        n in runbook for n in SECRETOS | NOMBRES_DE_DESPLIEGUE | {"CLIENTE_REF_CLAVE_HMAC", "secreto_rotacion_meses", "24 h"}
    )


@pytest.mark.criterio("RF-SEG-014.CA4")
def test_clave_de_enlaces_propia_en_pruebas_y_produccion(tmp_path: Path) -> None:
    seguras = {
        k: BASE[k] + "?sslmode=verify-full&sslrootcert=infra/certificados/supabase-pruebas.crt"
        for k in ("BD_API_URL", "BD_TRABAJADOR_URL")
    }
    https = {"ABASTO_WEB_ORIGEN": "https://web.abasto.test", "ABASTO_WEB_JWKS_URL": "https://web.abasto.test/api/auth/jwks"}
    base = BASE | seguras | https | {"SENTRY_DSN_API": "https://k@o1.ingest.us.sentry.io/1"}
    sin_clave = {k: v for k, v in base.items() if k != "ABASTO_ENLACES_CLAVE"}
    for ambiente in ("pruebas", "produccion"):
        with pytest.raises(ErrorConfiguracion, match="Falta la variable de entorno ABASTO_ENLACES_CLAVE"):
            cargar_configuracion(sin_clave | {"ABASTO_AMBIENTE": ambiente}, ejemplo_vacio(tmp_path))
        with pytest.raises(ErrorConfiguracion, match="distinta de CURSOR_CLAVE_HMAC"):
            cargar_configuracion(base | {"ABASTO_AMBIENTE": ambiente, "ABASTO_ENLACES_CLAVE": "k" * 40}, ejemplo_vacio(tmp_path))
        config = cargar_configuracion(base | {"ABASTO_AMBIENTE": ambiente}, ejemplo_vacio(tmp_path))
        assert config.clave_enlaces_proveedor.get_secret_value() == "e" * 40
    # En local, sin la variable, los enlaces usan la clave del cursor (con su etiqueta propia en `enlace_proveedor.clave_de`).
    local = cargar_configuracion({k: v for k, v in BASE.items() if k != "ABASTO_ENLACES_CLAVE"}, ejemplo_vacio(tmp_path))
    assert local.clave_enlaces_proveedor.get_secret_value() == "k" * 40
