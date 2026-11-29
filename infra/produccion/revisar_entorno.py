"""Revisa las variables de un servicio de producción antes de pegarlas en su panel (proto/despliegue).

    uv run python -m infra.produccion.revisar_entorno api      C:/ruta/api.env
    uv run python -m infra.produccion.revisar_entorno trabajador C:/ruta/trabajador.env
    uv run python -m infra.produccion.revisar_entorno web      C:/ruta/web.env
    uv run python -m infra.produccion.revisar_entorno api-gratis C:/ruta/api.env   # prueba con planes gratis (render.prueba.yaml)

El archivo es `NOMBRE=valor` por línea (como `.env`). Nunca muestra un valor: solo el nombre de la variable y el problema.
Complementa las guardas del propio código (la web no arranca con `ABASTO_OAUTH_SIMULADO` fuera de local; la API exige
`sslmode=verify-full` y `https://`; el buzón de archivos y Abastín simulado solo existen en local): aquí se ven todos los
problemas juntos y antes del despliegue, no uno por arranque fallido.
"""

import re
import sys
from collections.abc import Mapping
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit

COMUNES_RENDER = (
    "CURSOR_CLAVE_HMAC",
    "ABASTO_ENLACES_CLAVE",
    "SENTRY_DSN_API",
    "ABASTO_WEB_URL",
    "CORREO_CLAVE_TRABAJADOR",
    "ABASTO_CORREO_REMITENTE",
    "CONECTORES_CLAVE_CIFRADO",
    "ABASTO_VAPID_PUBLICA",
    "ABASTO_VAPID_PRIVADA",
    "ABASTO_VAPID_CONTACTO",
    "PGSSLROOTCERT",
)
OBLIGATORIAS: dict[str, tuple[str, ...]] = {
    "api": (
        *COMUNES_RENDER,
        "BD_API_URL",
        "BD_TRABAJADOR_URL",
        "BD_MIGRACIONES_URL",
        "ABASTO_WEB_ORIGEN",
        "ABASTO_WEB_JWKS_URL",
        "ABASTO_IP_CLAVE_WEB",
    ),
    "trabajador": (*COMUNES_RENDER, "BD_API_URL", "BD_TRABAJADOR_URL"),
    "web": (
        "BETTER_AUTH_URL",
        "BETTER_AUTH_SECRET",
        "BD_WEB_URL",
        "BD_WEB_CA",
        "API_URL",
        "CORREO_CLAVE_WEB",
        "ABASTO_CORREO_REMITENTE",
        "ABASTO_IP_CLAVE_WEB",
    ),
}
FIJAS: dict[str, dict[str, str]] = {
    "api": {
        "ABASTO_AMBIENTE": "produccion",
        "TRABAJADOR_EN_PROCESO": "no",
        "ABASTO_CORREO_PROVEEDOR": "resend",
        "ABASTO_IP_CABECERA": "x-forwarded-for",
        "ABASTO_IP_SALTOS": "1",
    },
    "trabajador": {"ABASTO_AMBIENTE": "produccion", "TRABAJADOR_EN_PROCESO": "no", "ABASTO_CORREO_PROVEEDOR": "resend"},
    "web": {"ABASTO_AMBIENTE": "produccion", "ABASTO_CORREO_PROVEEDOR": "resend", "ABASTO_WEB_IP_CABECERA": "x-forwarded-for"},
}
# Prueba con planes gratis (infra/render.prueba.yaml): un solo servicio con el trabajador dentro. Exige lo mismo que la API de
# producción (https, verify-full, roles propios, claves largas y distintas, nada simulado); solo cambia TRABAJADOR_EN_PROCESO y
# suma las del trabajador. Lo que el plan gratis no permite (respaldo nocturno, servicio siempre despierto) es un aviso.
OBLIGATORIAS["api-gratis"] = OBLIGATORIAS["api"]
FIJAS["api-gratis"] = FIJAS["api"] | {"TRABAJADOR_EN_PROCESO": "si"}
AVISOS_GRATIS = (
    "plan gratis: no hay respaldo nocturno (Render Free no tiene cron) y la alerta respaldo_fallido quedará abierta;"
    " saca un respaldo a mano (docs/operacion/respaldos.md) antes de cargar datos reales",
    "plan gratis: la API se duerme tras 15 min sin visitas y mientras duerme no corren correos ni avisos programados;"
    " apunta un pinger gratis a /api/v1/salud cada 10 min",
    "plan gratis: Supabase Free pausa el proyecto tras 7 días sin actividad",
)

# Ayudas de local que no deben existir en producción, aunque el código ya las ignore o se niegue a arrancar.
PROHIBIDAS = (
    "ABASTO_OAUTH_SIMULADO",
    "ABASTO_ABASTIN_SIMULADO",
    "ABASTO_BUZON_DIR",
    "ABASTO_WHATSAPP_DIR",
    "ABASTO_CONECTORES_CARPETA",
    "ABASTO_PY_BASE",
    "BD_ADMIN_URL",
    "BD_CLAVE_POSTGRES",
    "RESPALDO_CLAVE_PRIVADA",
    "ABASTO_VERSION",
)
HTTPS = ("ABASTO_WEB_URL", "ABASTO_WEB_ORIGEN", "ABASTO_WEB_JWKS_URL", "BETTER_AUTH_URL", "API_URL")
URLS_BD = {
    "BD_API_URL": "abasto_api",
    "BD_TRABAJADOR_URL": "abasto_worker",
    "BD_MIGRACIONES_URL": "abasto_migraciones",
    "BD_WEB_URL": "abasto_auth",
}
LARGAS = ("CURSOR_CLAVE_HMAC", "ABASTO_ENLACES_CLAVE", "BETTER_AUTH_SECRET", "ABASTO_IP_CLAVE_WEB")
# Pares que deben ser distintos: filtrar una clave no debe dejar falsificar lo que firma la otra (config.py).
DISTINTAS = (("ABASTO_ENLACES_CLAVE", "CURSOR_CLAVE_HMAC"),)
LARGO_MINIMO = 32
# IA de Abastín (`abasto_api/adaptadores/ia.py`): se exige la clave del proveedor elegido; vacío = claude. La prueba
# `test_revisar_entorno_conoce_los_proveedores_de_la_api` la compara con los de la API.
IA: dict[str, tuple[str, frozenset[str]]] = {
    "claude": ("ANTHROPIC_API_KEY", frozenset({"claude-sonnet-5-5", "claude-opus-5-5"})),
    "gemini": ("GEMINI_API_KEY", frozenset({"gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"})),
}
# Fuera de local y CI la API no usa Gemini sin su modo: `pagado` (el fundador confirma que el proyecto tiene facturación activa) o
# `solo_simulados` (cuota gratis: solo las empresas de la lista, con datos inventados).
MODOS = {"gemini": ("ABASTO_GEMINI_MODO", "ABASTO_GEMINI_EMPRESAS_SIMULADAS")}
ID_EMPRESA = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")
AVISO_GEMINI = (
    "gemini: con empresas reales, modo pagado y una clave de un proyecto con facturación activa. Con la cuota gratis"
    " Google usa lo enviado para mejorar sus"
    " productos y puede revisarlo una persona: solo datos inventados (docs/operacion/puesta-en-linea.md §9 bis)"
)
DOMINIO_CORREO = "abastoapp.cl"
# Direcciones de correo: si están, deben ser del dominio verificado en Resend (correo/remitentes.py).
CORREOS = (
    "ABASTO_CORREO_REMITENTE",
    "ABASTO_CORREO_REMITENTE_ABASTIN",
    "ABASTO_CORREO_REMITENTE_FACTURACION",
    "ABASTO_CORREO_PEDIDOS",
    "ABASTO_CORREO_RESPONDER_A",
)


def leer(ruta: Path) -> dict[str, str]:
    valores: dict[str, str] = {}
    for linea in ruta.read_text(encoding="utf-8-sig").splitlines():
        nombre, igual, valor = linea.partition("=")
        if igual and not nombre.lstrip().startswith("#"):
            valores[nombre.strip()] = valor.strip().strip('"').strip("'")
    return valores


def _es_marcador(valor: str) -> bool:
    return re.search(r"<[A-Z_]{2,}>", valor) is not None or "PEGAR" in valor.upper()


def proveedor_ia(entorno: Mapping[str, str]) -> str:
    return entorno.get("ABASTO_IA_PROVEEDOR", "").strip().lower() or "claude"


def _problemas_ia(entorno: Mapping[str, str]) -> list[str]:
    elegido = IA.get(proveedor_ia(entorno))
    if elegido is None:
        return [f"ABASTO_IA_PROVEEDOR debe ser uno de: {', '.join(sorted(IA))}"]
    variable, modelos = elegido
    hallados: list[str] = []
    clave = entorno.get(variable, "").strip()
    if not clave:
        hallados.append(f"falta {variable}")
    elif _es_marcador(clave):
        hallados.append(f"{variable} todavía tiene un marcador (<...>): pega el valor real")
    elif not (clave.isascii() and clave.isprintable()):
        hallados.append(f"{variable} tiene caracteres que no van en una clave: vuelve a copiarla")
    if proveedor_ia(entorno) in MODOS:
        variable_modo, variable_empresas = MODOS[proveedor_ia(entorno)]
        modo = entorno.get(variable_modo, "").strip().lower()
        ids = [x.strip().lower() for x in entorno.get(variable_empresas, "").split(",")]
        if modo not in ("pagado", "solo_simulados"):
            hallados.append(
                f"{variable_modo} debe valer pagado (proyecto con facturación activa) o solo_simulados (cuota gratis)"
            )
        elif modo == "solo_simulados" and not all(ID_EMPRESA.fullmatch(x) for x in ids):
            hallados.append(f"{variable_empresas} debe llevar los ids de las empresas de prueba, separados por comas")
    modelo = entorno.get("ABASTO_IA_MODELO", "").strip()
    if modelo and modelo not in modelos:
        hallados.append(f"ABASTO_IA_MODELO debe quedar vacía o ser uno de: {', '.join(sorted(modelos))}")
    return hallados


def problemas(servicio: str, entorno: Mapping[str, str]) -> list[str]:
    """Los problemas de `entorno` para `servicio` (`api`, `trabajador` o `web`), sin mostrar valores."""
    if servicio not in OBLIGATORIAS:
        return [f"servicio desconocido: {servicio} (usa api, trabajador, web o api-gratis)"]
    hallados: list[str] = []
    for nombre, esperado in FIJAS[servicio].items():
        if entorno.get(nombre, "").strip().lower() != esperado:
            hallados.append(f"{nombre} debe valer {esperado}")
    for nombre in OBLIGATORIAS[servicio]:
        valor = entorno.get(nombre, "").strip()
        if not valor:
            hallados.append(f"falta {nombre}")
        elif _es_marcador(valor):
            hallados.append(f"{nombre} todavía tiene un marcador (<...>): pega el valor real")
    if servicio != "web":
        hallados += _problemas_ia(entorno)
    hallados += [f"{nombre} no va en producción: bórrala" for nombre in PROHIBIDAS if entorno.get(nombre, "").strip()]
    if entorno.get("ABASTO_2FA_OBLIGATORIA", "").strip().lower() not in {"", "si", "no"}:
        hallados.append("ABASTO_2FA_OBLIGATORIA debe valer si o no (vacía = no, segunda clave voluntaria)")
    for nombre in HTTPS:
        valor = entorno.get(nombre, "").strip()
        if valor and not _es_marcador(valor) and not valor.startswith("https://"):
            hallados.append(f"{nombre} debe empezar con https://")
    for nombre, rol in URLS_BD.items():
        valor = entorno.get(nombre, "").strip()
        if not valor or _es_marcador(valor):
            continue
        partes = urlsplit(valor)
        usuario = unquote(partes.username or "").split(".", 1)[0]  # Supavisor: <rol>.<ref>
        if usuario != rol:
            hallados.append(f"{nombre} debe conectarse con el rol {rol}")
        if dict(parse_qsl(partes.query)).get("sslmode") != "verify-full":
            hallados.append(f"{nombre} debe terminar en ?sslmode=verify-full")
        if partes.port == 6543:
            hallados.append(f"{nombre} usa el pooler en modo transacción (6543): usa el modo sesión (5432)")
    for nombre in LARGAS:
        valor = entorno.get(nombre, "").strip()
        if valor and not _es_marcador(valor) and len(valor) < LARGO_MINIMO:
            hallados.append(f"{nombre} es muy corta: usa la de infra/produccion/secretos.py")
    for nombre, otra in DISTINTAS:
        valor = entorno.get(nombre, "").strip()
        if valor and valor == entorno.get(otra, "").strip():
            hallados.append(f"{nombre} debe ser distinta de {otra}")
    for nombre in CORREOS:
        valor = entorno.get(nombre, "").strip()
        if valor and not _es_marcador(valor) and not valor.rstrip(">").lower().endswith("@" + DOMINIO_CORREO):
            hallados.append(f"{nombre} debe ser una dirección @{DOMINIO_CORREO}")
    return hallados


AVISO_WHATSAPP = (
    "ABASTO_WHATSAPP_AYUDA está vacía o no parece un número con código de país (solo dígitos, 10 a 15, como 56912345678): "
    "sin ella no aparece la ayuda por WhatsApp en «Revisa tu correo» ni en el Inicio vacío. Usa un número que alguien atienda."
)


def _whatsapp_valido(valor: str) -> bool:
    """La misma regla que `apps/web/src/lib/ayuda.ts`: tolera «+», espacios, puntos, guiones y paréntesis."""
    digitos = re.sub(r"[\s().-]", "", valor.strip().removeprefix("+"))
    return re.fullmatch(r"[1-9]\d{9,14}", digitos) is not None


def avisos(servicio: str, entorno: Mapping[str, str] | None = None) -> tuple[str, ...]:
    """Lo que no es un error pero hay que saber antes de publicar: los planes gratis, los datos que recibe Gemini y la ayuda
    por WhatsApp de la web (opcional: sin ella la web funciona, pero desaparece la ayuda)."""
    gemini = servicio != "web" and entorno is not None and proveedor_ia(entorno) == "gemini"
    whatsapp = servicio == "web" and entorno is not None and not _whatsapp_valido(entorno.get("ABASTO_WHATSAPP_AYUDA", ""))
    return (
        *(AVISOS_GRATIS if servicio == "api-gratis" else ()),
        *((AVISO_GEMINI,) if gemini else ()),
        *((AVISO_WHATSAPP,) if whatsapp else ()),
    )


def main(argv: list[str] | None = None) -> int:
    argumentos = sys.argv[1:] if argv is None else argv
    if len(argumentos) != 2:
        print(__doc__)  # noqa: T201
        return 2
    servicio, ruta = argumentos
    entorno = leer(Path(ruta))
    hallados = problemas(servicio, entorno)
    for aviso in avisos(servicio, entorno):
        print(f"* aviso: {aviso}")  # noqa: T201
    for problema in hallados:
        print(f"- {problema}")  # noqa: T201
    print("Todo en orden." if not hallados else f"{len(hallados)} problema(s).")  # noqa: T201
    return 1 if hallados else 0


if __name__ == "__main__":
    raise SystemExit(main())
