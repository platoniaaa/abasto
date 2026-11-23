"""Genera, en el equipo del fundador, los secretos de producción y el SQL de roles para Supabase (proto/despliegue).

Uso (desde la raíz del repositorio):

    uv run python -m infra.produccion.secretos --carpeta C:/Users/<tu-usuario>/Documents/abasto-secretos

Escribe dos archivos en esa carpeta (que debe quedar FUERA del repositorio):

- `secretos-produccion.txt`: cada variable con su valor y dónde pegarla (Vercel, Render API, Render trabajador).
  Las claves de los roles van dentro de las URL de conexión, con `<REF>` y `<REGION>` para completar con los datos de Supabase.
- `roles-supabase.sql`: para pegar en el SQL Editor de Supabase. Crea los siete roles como `infra/sql/roles.sql`, pero en SQL
  plano (el editor no entiende la orden gexec de psql) y solo con verificadores SCRAM: la clave no llega al servidor.

Nada sale por la red y en la pantalla solo aparecen las rutas de los dos archivos. Después de pegar cada valor en su panel,
guarda `secretos-produccion.txt` en tu gestor de contraseñas y bórralo. Otra corrida genera valores NUEVOS: no lo corras
sobre un sistema ya en línea salvo para rotar (docs/runbooks/rotar-secreto.md).
"""

import argparse
import base64
import secrets
import sys
from dataclasses import dataclass
from pathlib import Path

from abasto_api.push.vapid import generar_claves
from infra.local.scram import verificador_scram
from infra.rutas import RAIZ_REPO

DOMINIO = "abastoapp.cl"
CONTACTO_VAPID = f"mailto:soporte@{DOMINIO}"


@dataclass(frozen=True)
class Rol:
    nombre: str
    sesion: bool
    salta_rls: bool


# La misma tabla que el paso 5 de infra/sql/roles.sql (lo prueba infra/ci/pruebas/test_produccion.py).
ROLES: tuple[Rol, ...] = (
    Rol("abasto_owner", sesion=False, salta_rls=False),
    Rol("abasto_puerta", sesion=False, salta_rls=True),
    Rol("abasto_migraciones", sesion=True, salta_rls=True),
    Rol("abasto_api", sesion=True, salta_rls=False),
    Rol("abasto_worker", sesion=True, salta_rls=False),
    Rol("abasto_auth", sesion=True, salta_rls=False),
    Rol("abasto_respaldo", sesion=True, salta_rls=True),
)


def clave_al_azar(bytes_: int = 48) -> str:
    """Texto URL-safe (sirve dentro de una URL de conexión sin escaparlo)."""
    return secrets.token_urlsafe(bytes_)


def url_supabase(rol: str, clave: str) -> str:
    """URL del pooler de Supabase en modo sesión (puerto 5432, IPv4). El usuario va como `<rol>.<REF>` (así lo pide Supavisor)."""
    return f"postgresql://{rol}.<REF>:{clave}@aws-1-<REGION>.pooler.supabase.com:5432/postgres?sslmode=verify-full"


def sql_roles(verificadores: dict[str, str]) -> str:
    """SQL plano e idempotente para el SQL Editor de Supabase (corre como `postgres`, sin SUPERUSER)."""
    nombres = ", ".join(f"'{r.nombre}'" for r in ROLES)
    lineas = [
        "-- Roles de Abasto para Supabase (generado por infra/produccion/secretos.py). Pégalo entero en SQL Editor y Run.",
        "-- Solo trae verificadores SCRAM, nunca las claves. Es equivalente a infra/sql/roles.sql.",
        "BEGIN;",
        "DO $$ BEGIN",
        f"  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname IN ({nombres}) AND rolsuper) THEN",
        "    RAISE EXCEPTION 'Un rol de Abasto es superusuario: no se sigue';",
        "  END IF;",
        "END $$;",
    ]
    for rol in ROLES:
        atributos = " ".join(
            parte
            for parte in (
                "LOGIN" if rol.sesion else "NOLOGIN",
                "BYPASSRLS" if rol.salta_rls else "",
                f"PASSWORD '{verificadores[rol.nombre]}'" if rol.sesion else "",
            )
            if parte
        )
        # Como el paso 5 de roles.sql: si el rol ya existía, se le fijan otra vez sesión y RLS. CREATEDB/CREATEROLE no se nombran:
        # cambiarlos exige tenerlos, y el CREATE de aquí nunca los da.
        ajuste = " ".join(
            parte
            for parte in (
                "LOGIN" if rol.sesion else "NOLOGIN",
                "BYPASSRLS" if rol.salta_rls else "NOBYPASSRLS",
                f"PASSWORD '{verificadores[rol.nombre]}'" if rol.sesion else "",
            )
            if parte
        )
        cambio = f"ALTER ROLE {rol.nombre} WITH {ajuste};"
        lineas += [
            "DO $$ BEGIN",
            f"  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{rol.nombre}') THEN",
            f"    CREATE ROLE {rol.nombre} {atributos};",
            "  ELSE",
            f"    {cambio}",
            "  END IF;",
            "END $$;",
        ]
    lineas += [
        "ALTER ROLE abasto_respaldo SET default_transaction_read_only = on;",
        "-- La web pide search_path=better_auth al conectarse; si el pooler no reenvía la opción, esto la cubre.",
        "ALTER ROLE abasto_auth SET search_path = better_auth;",
        "GRANT abasto_owner TO abasto_migraciones;",
        "GRANT abasto_puerta TO abasto_migraciones;",
        "DO $$ BEGIN EXECUTE format('GRANT CREATE ON DATABASE %I TO abasto_owner', current_database()); END $$;",
        "DO $$ BEGIN",
        "  IF NOT has_database_privilege('abasto_owner', current_database(), 'CREATE') THEN",
        "    RAISE EXCEPTION 'abasto_owner no quedó con CREATE sobre la base';",
        "  END IF;",
        "END $$;",
        "COMMIT;",
        "",
    ]
    return "\n".join(lineas)


def generar() -> tuple[str, str]:
    """(texto de secretos-produccion.txt, texto de roles-supabase.sql)."""
    claves_rol = {r.nombre: clave_al_azar(32) for r in ROLES if r.sesion}
    verificadores = {nombre: verificador_scram(clave) for nombre, clave in claves_rol.items()}
    vapid = generar_claves(CONTACTO_VAPID)
    comunes = {
        "CURSOR_CLAVE_HMAC": clave_al_azar(),
        # Firma los enlaces del proveedor; config.py la exige en producción y distinta de CURSOR_CLAVE_HMAC.
        "ABASTO_ENLACES_CLAVE": clave_al_azar(),
        "CONECTORES_CLAVE_CIFRADO": base64.b64encode(secrets.token_bytes(32)).decode("ascii"),
        "ABASTO_VAPID_PUBLICA": vapid.publica,
        "ABASTO_VAPID_PRIVADA": vapid.privada,
        "ABASTO_VAPID_CONTACTO": vapid.contacto,
    }
    ip_web = clave_al_azar()
    bloques: list[tuple[str, dict[str, str]]] = [
        (
            "RENDER > grupo de variables abasto-produccion-comun (lo usan la API y el trabajador)",
            {
                "BD_API_URL": url_supabase("abasto_api", claves_rol["abasto_api"]),
                "BD_TRABAJADOR_URL": url_supabase("abasto_worker", claves_rol["abasto_worker"]),
                **comunes,
            },
        ),
        (
            "RENDER > abasto-api (solo la API)",
            {
                "BD_MIGRACIONES_URL": url_supabase("abasto_migraciones", claves_rol["abasto_migraciones"]),
                "ABASTO_IP_CLAVE_WEB": ip_web,
                "WHATSAPP_TOKEN_VERIFICACION": clave_al_azar(24),
            },
        ),
        (
            "RENDER > abasto-respaldo (cron de respaldo)",
            {
                "BD_RESPALDO_URL": url_supabase("abasto_respaldo", claves_rol["abasto_respaldo"]),
                "BD_RESPALDO_REGISTRO_URL": url_supabase("abasto_worker", claves_rol["abasto_worker"]),
            },
        ),
        (
            "VERCEL > Settings > Environment Variables (Production)",
            {
                "BETTER_AUTH_SECRET": clave_al_azar(),
                "BD_WEB_URL": url_supabase("abasto_auth", claves_rol["abasto_auth"]),
                "ABASTO_IP_CLAVE_WEB": ip_web,
            },
        ),
    ]
    partes = [
        "SECRETOS DE PRODUCCION DE ABASTO. No lo compartas ni lo subas a ningun lado. Al terminar de pegarlos, guardalo en",
        "tu gestor de contrasenas y borra este archivo.",
        "",
        "En cada URL reemplaza <REF> por el Reference ID del proyecto de Supabase (Project Settings > General) y <REGION> por la",
        "region del pooler que muestra Supabase en Connect > Session pooler (por ejemplo us-east-1). Si Supabase muestra otro",
        "servidor (aws-1-...), usa exactamente el que muestra.",
        "",
    ]
    for titulo, valores in bloques:
        partes.append(f"== {titulo} ==")
        partes += [f"{nombre}={valor}" for nombre, valor in valores.items()]
        partes.append("")
    partes += [
        "== Claves de los roles (ya van dentro de las URL; guardalas igual en el gestor) ==",
        *[f"BD_CLAVE_{nombre.upper()}={clave}" for nombre, clave in claves_rol.items()],
        "",
    ]
    return "\n".join(partes), sql_roles(verificadores)


def main(argv: list[str] | None = None) -> int:
    lector = argparse.ArgumentParser(description="Secretos de producción de Abasto y SQL de roles para Supabase")
    lector.add_argument("--carpeta", type=Path, required=True, help="carpeta FUERA del repositorio donde dejar los dos archivos")
    args = lector.parse_args(argv)
    carpeta: Path = args.carpeta.resolve()
    if carpeta.is_relative_to(RAIZ_REPO.resolve()):
        print("La carpeta debe quedar fuera del repositorio.", file=sys.stderr)  # noqa: T201
        return 2
    carpeta.mkdir(parents=True, exist_ok=True)
    destinos = (carpeta / "secretos-produccion.txt", carpeta / "roles-supabase.sql")
    if any(d.exists() for d in destinos):
        print("Ya hay archivos de una corrida anterior en esa carpeta: bórralos o elige otra.", file=sys.stderr)  # noqa: T201
        return 2
    secretos_txt, roles_sql = generar()
    for destino, texto in zip(destinos, (secretos_txt, roles_sql), strict=True):
        with destino.open("x", encoding="utf-8", newline="\n") as archivo:
            archivo.write(texto)
    print(f"Listo:\n  {destinos[0]}\n  {destinos[1]}")  # noqa: T201
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
