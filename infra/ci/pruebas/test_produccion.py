"""Herramientas de puesta en línea: generador de secretos, SQL de roles para Supabase, revisión de variables y Blueprint."""

import base64
import re
from pathlib import Path

import pytest
import yaml  # type: ignore[import-untyped]

from abasto_api.adaptadores.ia import PROVEEDORES
from abasto_api.push.vapid import ClavesVapid
from infra.produccion import revisar_entorno, secretos
from infra.rutas import RAIZ_REPO


def _valores(texto: str) -> dict[str, list[str]]:
    valores: dict[str, list[str]] = {}
    for linea in texto.splitlines():
        nombre, igual, valor = linea.partition("=")
        if igual and re.fullmatch(r"[A-Z_0-9]+", nombre):
            valores.setdefault(nombre, []).append(valor)
    return valores


def test_roles_iguales_a_roles_sql() -> None:
    texto = (RAIZ_REPO / "infra/sql/roles.sql").read_text(encoding="utf-8")
    filas = re.findall(r"\('(abasto_\w+)', (true|false), (true|false), (?:NULL|:'\w+')\)", texto)
    esperado = {(rol, sesion == "true", salta == "true") for rol, sesion, salta in filas}
    assert len(esperado) == 7
    assert {(r.nombre, r.sesion, r.salta_rls) for r in secretos.ROLES} == esperado


def test_generar_da_secretos_validos_y_sql_sin_claves() -> None:
    txt, sql = secretos.generar()
    valores = _valores(txt)
    claves_rol = {n: v[0] for n, v in valores.items() if n.startswith("BD_CLAVE_")}
    assert len(claves_rol) == 5
    for clave in claves_rol.values():
        assert clave not in sql  # el SQL solo lleva verificadores
    assert sql.count("SCRAM-SHA-256$") == 10  # CREATE y ALTER de cada rol con sesión
    assert "SUPERUSER" not in sql.replace("superusuario", "")
    assert len(base64.b64decode(valores["CONECTORES_CLAVE_CIFRADO"][0])) == 32
    for nombre in ("CURSOR_CLAVE_HMAC", "ABASTO_ENLACES_CLAVE", "BETTER_AUTH_SECRET"):
        assert len(valores[nombre][0]) >= 32
    assert valores["ABASTO_ENLACES_CLAVE"] != valores["CURSOR_CLAVE_HMAC"]
    assert len(set(valores["ABASTO_IP_CLAVE_WEB"])) == 1  # la misma en Render y Vercel
    ClavesVapid(valores["ABASTO_VAPID_PUBLICA"][0], valores["ABASTO_VAPID_PRIVADA"][0]).validar()
    for nombre in ("BD_API_URL", "BD_TRABAJADOR_URL", "BD_MIGRACIONES_URL", "BD_WEB_URL", "BD_RESPALDO_URL"):
        assert valores[nombre][0].endswith(":5432/postgres?sslmode=verify-full")
    # Dos corridas no repiten valores.
    assert _valores(secretos.generar()[0])["CURSOR_CLAVE_HMAC"] != valores["CURSOR_CLAVE_HMAC"]


def test_main_exige_carpeta_fuera_del_repositorio_y_no_pisa(tmp_path: Path) -> None:
    assert secretos.main(["--carpeta", str(RAIZ_REPO / "secretos")]) == 2
    assert not (RAIZ_REPO / "secretos").exists()
    assert secretos.main(["--carpeta", str(tmp_path)]) == 0
    assert (tmp_path / "secretos-produccion.txt").exists() and (tmp_path / "roles-supabase.sql").exists()
    assert secretos.main(["--carpeta", str(tmp_path)]) == 2


def _entorno_api() -> dict[str, str]:
    txt, _ = secretos.generar()
    base = {n: v[0].replace("<REF>", "abcd").replace("<REGION>", "us-east-1") for n, v in _valores(txt).items()}
    return base | {
        "ABASTO_AMBIENTE": "produccion",
        "TRABAJADOR_EN_PROCESO": "no",
        "ABASTO_CORREO_PROVEEDOR": "resend",
        "ABASTO_IP_CABECERA": "x-forwarded-for",
        "ABASTO_IP_SALTOS": "1",
        "SENTRY_DSN_API": "https://x@o1.ingest.sentry.io/1",
        "ABASTO_WEB_URL": "https://abastoapp.cl",
        "ABASTO_WEB_ORIGEN": "https://abastoapp.cl",
        "ABASTO_WEB_JWKS_URL": "https://abastoapp.cl/api/auth/jwks",
        "CORREO_CLAVE_TRABAJADOR": "re_falsa",
        "ABASTO_CORREO_REMITENTE": "Abasto <avisos@abastoapp.cl>",
        "ANTHROPIC_API_KEY": "sk-falsa",
        "PGSSLROOTCERT": "/etc/secrets/supabase-ca.crt",
    }


def test_revisar_entorno_acepta_un_entorno_completo() -> None:
    assert revisar_entorno.problemas("api", _entorno_api()) == []


@pytest.mark.parametrize(
    ("cambio", "esperado"),
    [
        ({"ABASTO_OAUTH_SIMULADO": "1"}, "ABASTO_OAUTH_SIMULADO no va en producción"),
        ({"ABASTO_BUZON_DIR": "C:/buzon"}, "ABASTO_BUZON_DIR no va en producción"),
        ({"ABASTO_ABASTIN_SIMULADO": "1"}, "ABASTO_ABASTIN_SIMULADO no va en producción"),
        ({"ABASTO_AMBIENTE": "local"}, "ABASTO_AMBIENTE debe valer produccion"),
        ({"ABASTO_WEB_ORIGEN": "http://abastoapp.cl"}, "ABASTO_WEB_ORIGEN debe empezar con https://"),
        ({"ANTHROPIC_API_KEY": "<PEGAR_AQUI>"}, "ANTHROPIC_API_KEY todavía tiene un marcador"),
        ({"ABASTO_2FA_OBLIGATORIA": "quizas"}, "ABASTO_2FA_OBLIGATORIA debe valer si o no"),
        ({"CURSOR_CLAVE_HMAC": "corta"}, "CURSOR_CLAVE_HMAC es muy corta"),
        ({"ABASTO_ENLACES_CLAVE": ""}, "falta ABASTO_ENLACES_CLAVE"),
        ({"ABASTO_ENLACES_CLAVE": "corta"}, "ABASTO_ENLACES_CLAVE es muy corta"),
        ({"ABASTO_CORREO_PEDIDOS": "pedidos@envios.otro.cl"}, "ABASTO_CORREO_PEDIDOS debe ser una dirección @abastoapp.cl"),
        ({"ABASTO_CORREO_REMITENTE": "Abasto <x@gmail.com>"}, "ABASTO_CORREO_REMITENTE debe ser una dirección @abastoapp.cl"),
    ],
)
def test_revisar_entorno_detecta(cambio: dict[str, str], esperado: str) -> None:
    hallados = revisar_entorno.problemas("api", _entorno_api() | cambio)
    assert any(h.startswith(esperado) for h in hallados), hallados


def test_revisar_entorno_conoce_los_proveedores_de_la_api() -> None:
    assert {n: (o.variable_clave, o.modelos) for n, o in PROVEEDORES.items()} == revisar_entorno.IA
    modos = {n: (o.variable_modo, o.variable_empresas) for n, o in PROVEEDORES.items() if o.variable_modo}
    assert modos == revisar_entorno.MODOS


@pytest.mark.parametrize("servicio", ["api", "trabajador", "api-gratis"])
def test_revisar_entorno_exige_la_clave_del_proveedor_elegido(servicio: str) -> None:
    base = _entorno_api() | {"TRABAJADOR_EN_PROCESO": "si" if servicio == "api-gratis" else "no", "ANTHROPIC_API_KEY": ""}
    assert revisar_entorno.problemas(servicio, base) == ["falta ANTHROPIC_API_KEY"]
    gemini = base | {"ABASTO_IA_PROVEEDOR": "gemini"}
    pagado = gemini | {"ABASTO_GEMINI_MODO": "pagado"}
    assert revisar_entorno.problemas(servicio, pagado) == ["falta GEMINI_API_KEY"]
    assert revisar_entorno.problemas(servicio, pagado | {"GEMINI_API_KEY": "clave-falsa"}) == []
    con_clave = gemini | {"GEMINI_API_KEY": "clave-falsa"}
    for modo in ("", "si", "gratis"):
        [problema] = revisar_entorno.problemas(servicio, con_clave | {"ABASTO_GEMINI_MODO": modo})
        assert problema.startswith("ABASTO_GEMINI_MODO debe valer pagado")
    simulados = con_clave | {"ABASTO_GEMINI_MODO": "solo_simulados"}
    empresa = "11111111-1111-4111-8111-111111111111"
    for lista in ("", "empresa-mal-puesta", f"{empresa},", f"{empresa};{empresa}"):
        [problema] = revisar_entorno.problemas(servicio, simulados | {"ABASTO_GEMINI_EMPRESAS_SIMULADAS": lista})
        assert problema.startswith("ABASTO_GEMINI_EMPRESAS_SIMULADAS debe llevar") and empresa not in problema
    for lista in (empresa, f"{empresa}, {empresa}"):
        assert revisar_entorno.problemas(servicio, simulados | {"ABASTO_GEMINI_EMPRESAS_SIMULADAS": lista}) == []


def test_revisar_entorno_no_repite_un_proveedor_ni_un_modelo_mal_puesto(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for variable, esperado in (("ABASTO_IA_PROVEEDOR", "claude, gemini"), ("ABASTO_IA_MODELO", "claude-sonnet-5-5")):
        archivo = tmp_path / "api.env"
        archivo.write_text(f"{variable}=clave-pegada-por-error\n", encoding="utf-8")
        assert revisar_entorno.main(["api", str(archivo)]) == 1
        salida = capsys.readouterr().out
        assert variable in salida and esperado in salida and "clave-pegada-por-error" not in salida


def test_revisar_entorno_avisa_de_los_datos_con_gemini() -> None:
    assert revisar_entorno.avisos("api", {"ABASTO_IA_PROVEEDOR": "gemini"}) == (revisar_entorno.AVISO_GEMINI,)
    assert revisar_entorno.avisos("api", {}) == ()


@pytest.mark.parametrize("archivo", ["render.produccion.yaml", "render.prueba.yaml"])
def test_los_blueprints_declaran_la_ia_sin_claves(archivo: str) -> None:
    datos = yaml.safe_load((RAIZ_REPO / "infra" / archivo).read_text(encoding="utf-8"))
    grupos = [g["envVars"] for g in datos.get("envVarGroups", [])] + [s["envVars"] for s in datos["services"]]
    variables = {v["key"]: v for grupo in grupos for v in grupo if "key" in v}
    for nombre in (
        "ABASTO_IA_PROVEEDOR",
        "ABASTO_IA_MODELO",
        *(v for v, _ in revisar_entorno.IA.values()),
        *revisar_entorno.MODOS["gemini"],
    ):
        assert variables[nombre].get("sync") is False and "value" not in variables[nombre]


def test_revisar_entorno_exige_clave_de_enlaces_distinta_del_cursor() -> None:
    entorno = _entorno_api()
    entorno["ABASTO_ENLACES_CLAVE"] = entorno["CURSOR_CLAVE_HMAC"]
    assert "ABASTO_ENLACES_CLAVE debe ser distinta de CURSOR_CLAVE_HMAC" in revisar_entorno.problemas("api", entorno)
    assert "ABASTO_ENLACES_CLAVE debe ser distinta de CURSOR_CLAVE_HMAC" in revisar_entorno.problemas("trabajador", entorno)


def test_revisar_entorno_web_exige_cabecera_ip_de_vercel() -> None:
    hallados = revisar_entorno.problemas("web", {"ABASTO_WEB_IP_CABECERA": "x-real-ip"})
    assert "ABASTO_WEB_IP_CABECERA debe valer x-forwarded-for" in hallados


def test_revisar_entorno_revisa_las_urls_de_la_base() -> None:
    entorno = _entorno_api()
    entorno["BD_API_URL"] = entorno["BD_API_URL"].replace("abasto_api.", "postgres.").replace(":5432", ":6543")
    entorno["BD_TRABAJADOR_URL"] = entorno["BD_TRABAJADOR_URL"].replace("?sslmode=verify-full", "?sslmode=require")
    hallados = revisar_entorno.problemas("api", entorno)
    assert "BD_API_URL debe conectarse con el rol abasto_api" in hallados
    assert any("modo transacción" in h for h in hallados)
    assert "BD_TRABAJADOR_URL debe terminar en ?sslmode=verify-full" in hallados


def test_revisar_entorno_no_muestra_valores(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    secreto = "x" * 40 + "fin"
    archivo = tmp_path / "web.env"
    archivo.write_text(f"BETTER_AUTH_SECRET={secreto}\nABASTO_OAUTH_SIMULADO=1\n", encoding="utf-8")
    assert revisar_entorno.main(["web", str(archivo)]) == 1
    assert secreto not in capsys.readouterr().out


def test_blueprint_de_produccion_declara_las_variables_que_revisa() -> None:
    datos = yaml.safe_load((RAIZ_REPO / "infra/render.produccion.yaml").read_text(encoding="utf-8"))
    grupo = {v["key"] for v in datos["envVarGroups"][0]["envVars"]}
    servicios = {s["name"]: s for s in datos["services"]}
    for nombre, servicio in (("abasto-api", "api"), ("abasto-trabajador", "trabajador")):
        propias = {v["key"] for v in servicios[nombre]["envVars"] if "key" in v}
        declaradas = grupo | propias
        faltan = set(revisar_entorno.OBLIGATORIAS[servicio]) - declaradas
        assert not faltan, f"{nombre}: faltan en el Blueprint {sorted(faltan)}"
        assert not declaradas & set(revisar_entorno.PROHIBIDAS)
    # Ningún valor secreto escrito en el Blueprint.
    for variable in [*datos["envVarGroups"][0]["envVars"], *(v for s in datos["services"] for v in s["envVars"] if "key" in v)]:
        assert "value" not in variable or variable["key"] not in revisar_entorno.LARGAS
    assert servicios["abasto-api"]["preDeployCommand"].endswith("apps/api/migraciones/desplegar.py")


def _entorno_gratis() -> dict[str, str]:
    return _entorno_api() | {"TRABAJADOR_EN_PROCESO": "si"}


def test_revisar_entorno_gratis_acepta_el_trabajador_dentro_y_avisa(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    assert revisar_entorno.problemas("api-gratis", _entorno_gratis()) == []
    archivo = tmp_path / "api.env"
    archivo.write_text("\n".join(f"{n}={v}" for n, v in _entorno_gratis().items()), encoding="utf-8")
    assert revisar_entorno.main(["api-gratis", str(archivo)]) == 0
    salida = capsys.readouterr().out
    assert "respaldo" in salida and "/api/v1/salud" in salida and "Todo en orden." in salida
    assert revisar_entorno.avisos("api") == ()  # producción no cambia


@pytest.mark.parametrize(
    ("cambio", "esperado"),
    [
        ({"TRABAJADOR_EN_PROCESO": "no"}, "TRABAJADOR_EN_PROCESO debe valer si"),
        ({"ABASTO_AMBIENTE": "pruebas"}, "ABASTO_AMBIENTE debe valer produccion"),
        ({"ABASTO_WEB_ORIGEN": "http://abastoapp.cl"}, "ABASTO_WEB_ORIGEN debe empezar con https://"),
        ({"ABASTO_OAUTH_SIMULADO": "1"}, "ABASTO_OAUTH_SIMULADO no va en producción: bórrala"),
        ({"BD_MIGRACIONES_URL": ""}, "falta BD_MIGRACIONES_URL"),
    ],
)
def test_revisar_entorno_gratis_no_afloja_la_seguridad(cambio: dict[str, str], esperado: str) -> None:
    assert esperado in revisar_entorno.problemas("api-gratis", _entorno_gratis() | cambio)


def test_revisar_entorno_gratis_exige_verify_full_y_claves_distintas() -> None:
    entorno = _entorno_gratis()
    entorno["BD_TRABAJADOR_URL"] = entorno["BD_TRABAJADOR_URL"].replace("verify-full", "require")
    entorno["ABASTO_ENLACES_CLAVE"] = entorno["CURSOR_CLAVE_HMAC"]
    hallados = revisar_entorno.problemas("api-gratis", entorno)
    assert "BD_TRABAJADOR_URL debe terminar en ?sslmode=verify-full" in hallados
    assert "ABASTO_ENLACES_CLAVE debe ser distinta de CURSOR_CLAVE_HMAC" in hallados


def test_blueprint_de_prueba_gratis() -> None:
    """Render Free: un solo web service en Virginia que migra al iniciar y lleva el trabajador dentro; ningún secreto escrito."""
    datos = yaml.safe_load((RAIZ_REPO / "infra/render.prueba.yaml").read_text(encoding="utf-8"))
    [servicio] = datos["services"]
    assert (servicio["type"], servicio["plan"], servicio["region"]) == ("web", "free", "virginia")
    assert "preDeployCommand" not in servicio
    assert servicio["startCommand"] == ".venv/bin/python apps/api/migraciones/arrancar_gratis.py"
    assert servicio["healthCheckPath"] == "/api/v1/salud"
    assert "--require-hashes" in servicio["buildCommand"]
    variables = {v["key"]: v for v in servicio["envVars"]}
    for nombre, valor in revisar_entorno.FIJAS["api-gratis"].items():
        assert variables[nombre]["value"] == valor, nombre
    faltan = set(revisar_entorno.OBLIGATORIAS["api-gratis"]) - set(variables)
    assert not faltan, f"faltan en el Blueprint {sorted(faltan)}"
    assert not set(variables) & set(revisar_entorno.PROHIBIDAS)
    for nombre, variable in variables.items():
        if nombre in {
            *revisar_entorno.URLS_BD,
            *revisar_entorno.LARGAS,
            "CORREO_CLAVE_TRABAJADOR",
            "ANTHROPIC_API_KEY",
            "GEMINI_API_KEY",
        }:
            assert variable.get("sync") is False and "value" not in variable, nombre
    assert variables["PYTHON_VERSION"]["value"] == (RAIZ_REPO / ".python-version").read_text(encoding="utf-8").strip()


def test_la_segunda_clave_vale_lo_mismo_en_la_web_y_en_la_api() -> None:
    """Decisión del 28-11-2026: voluntaria. Los tres Blueprints de Render declaran `no`, el revisor lo acepta, la API vacía vale
    `no` y la web también (`apps/web/src/lib/auth/segunda_clave.ts` termina en `return false`; su prueba lo fija)."""
    for archivo in ("render.yaml", "render.prueba.yaml", "render.produccion.yaml"):
        datos = yaml.safe_load((RAIZ_REPO / "infra" / archivo).read_text(encoding="utf-8"))
        grupos = [g["envVars"] for g in datos.get("envVarGroups", [])] + [s["envVars"] for s in datos["services"]]
        valores = {v.get("value") for grupo in grupos for v in grupo if v.get("key") == "ABASTO_2FA_OBLIGATORIA"}
        assert valores == {"no"}, archivo
    for servicio in ("api", "web"):
        assert not any(
            "ABASTO_2FA_OBLIGATORIA" in h for h in revisar_entorno.problemas(servicio, {"ABASTO_2FA_OBLIGATORIA": "no"})
        )
    web = (RAIZ_REPO / "apps/web/src/lib/auth/segunda_clave.ts").read_text(encoding="utf-8")
    cuerpo = web.split("export function segundaClaveObligatoria", 1)[1].split("\n}\n", 1)[0]
    assert cuerpo.rstrip().endswith("return false;"), "la web debe valer no con la variable vacía, como la API"


def test_revisar_entorno_avisa_si_falta_el_whatsapp_de_ayuda_de_la_web() -> None:
    assert revisar_entorno.AVISO_WHATSAPP in revisar_entorno.avisos("web", {})
    assert revisar_entorno.AVISO_WHATSAPP in revisar_entorno.avisos("web", {"ABASTO_WHATSAPP_AYUDA": "912345678"})  # sin código
    assert revisar_entorno.avisos("web", {"ABASTO_WHATSAPP_AYUDA": "+56 9 1234 5678"}) == ()
    assert revisar_entorno.AVISO_WHATSAPP not in revisar_entorno.avisos("api", {})
    assert "ABASTO_WHATSAPP_AYUDA=" in (RAIZ_REPO / ".env.example").read_text(encoding="utf-8")
