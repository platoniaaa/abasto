"""Carga de las rutas principales con usuarios concurrentes (asyncio + httpx), contra una API propia de la prueba.

Uso: `py -m infra.escala.medir_rutas --usuarios 50 --segundos 180 [--puerto 8090]`.

1. Prepara un usuario Administrador sintético (`escala-NN@abasto.test`) con su sesión de Better Auth en cada empresa elegida.
2. Sirve un JWKS propio en 127.0.0.1 con una clave Ed25519 que nace y muere con el proceso (nunca se guarda).
3. Levanta `abasto-api` en `--puerto` con ese JWKS (nunca en 8010) y espera `/api/v1/salud/lista`.
4. Cada usuario virtual recorre las pantallas (sesión, inicio, sugerencias, órdenes, proveedores, bandeja) con una pausa de
   `--pausa` segundos entre pedidos, y se mide la latencia de cada ruta.
5. Apaga la API y deja el resumen (p50, p95, p99, errores, pedidos por segundo) en JSON.
"""

import argparse
import asyncio
import base64
import json
import os
import random
import secrets
import statistics
import subprocess
import sys
import threading
import time
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
import jwt
import psycopg
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from abasto_api.bd.adaptador import fabrica_de_bucle
from infra.escala.flota import SEMILLA_DEFECTO, EmpresaSintetica, armar_flota
from infra.escala.resguardo import exigir_base_propia, exigir_puerto_propio
from infra.rutas import RAIZ_REPO

ORIGEN = "http://127.0.0.1:3990"
KID = "escala-1"
RUTAS: tuple[tuple[str, int], ...] = (
    ("/api/v1/sesion", 3),
    ("/api/v1/indicadores/tablero", 3),
    ("/api/v1/cargas/resumen", 2),
    ("/api/v1/sugerencias", 2),
    ("/api/v1/ordenes", 2),
    ("/api/v1/proveedores", 1),
    ("/api/v1/abastin/propuestas", 2),
)
"""Ruta y peso: la sesión y el inicio se piden más (cada pantalla los vuelve a leer)."""


def _b64url(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode("ascii")


class Jwks(BaseHTTPRequestHandler):
    publico: dict[str, Any] = {}

    def do_GET(self) -> None:  # noqa: N802 -- nombre de http.server
        cuerpo = json.dumps(self.publico).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def log_message(self, *_: Any) -> None:
        return None


def servir_jwks(clave: Ed25519PrivateKey) -> tuple[ThreadingHTTPServer, str]:
    x = _b64url(clave.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw))
    Jwks.publico = {"keys": [{"kty": "OKP", "crv": "Ed25519", "alg": "EdDSA", "kid": KID, "x": x}]}
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), Jwks)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    return servidor, f"http://127.0.0.1:{servidor.server_address[1]}/api/auth/jwks"


def preparar_usuarios(url_admin: str, empresas: list[EmpresaSintetica]) -> list[dict[str, Any]]:
    """Un Administrador con sesión vigente por empresa (reusa los que ya existen)."""
    usuarios = []
    # En una transacción: si algo falla a medio camino (por ejemplo, el disparador no dejó el usuario de Abasto), no quedan
    # usuarios ni sesiones a medias en better_auth.
    with psycopg.connect(url_admin) as con:
        vigente = con.execute("SELECT coalesce(app.configuracion_vigente('terminos_version_vigente') #>> '{}', '')").fetchone()
        assert vigente is not None
        for e in empresas:
            # El espejo de la empresa en Better Auth (lo deja el disparador; una carga vieja de generar.py lo saltaba).
            con.execute(
                'INSERT INTO better_auth.organization (id, name, slug, "createdAt") '
                "SELECT id::text, nombre_fantasia, id::text, creado_en FROM abasto.empresa WHERE id = %s "
                "ON CONFLICT (id) DO NOTHING",
                (e.id,),
            )
            correo = f"escala-{e.numero:03d}@abasto.test"
            fila = con.execute('SELECT id FROM better_auth."user" WHERE email = %s', (correo,)).fetchone()
            if fila is None:
                auth_id = uuid4().hex
                ahora = datetime.now(UTC)
                con.execute(
                    'INSERT INTO better_auth."user" (id, name, email, "emailVerified", "createdAt", "updatedAt", '
                    "terminos_version, terminos_aceptados_en) VALUES (%s, %s, %s, true, %s, %s, %s, %s)",
                    (auth_id, f"Escala {e.numero:03d}", correo, ahora, ahora, vigente[0], ahora),
                )
            else:
                auth_id = fila[0]
            usuario = con.execute("SELECT id FROM abasto.usuario WHERE auth_user_id = %s", (auth_id,)).fetchone()
            assert usuario is not None
            con.execute(
                "INSERT INTO abasto.membresia (empresa_id, usuario_id, rol, estado) VALUES (%s, %s, 'administrador', 'activa') "
                "ON CONFLICT DO NOTHING",
                (e.id, usuario[0]),
            )
            sid = uuid4().hex
            con.execute(
                'INSERT INTO better_auth.session (id, "expiresAt", token, "createdAt", "updatedAt", "userId", '
                '"activeOrganizationId") VALUES (%s, %s, %s, now(), now(), %s, %s)',
                (sid, datetime.now(UTC) + timedelta(days=1), secrets.token_urlsafe(32), auth_id, str(e.id)),
            )
            usuarios.append({"numero": e.numero, "tramo": e.tramo, "sub": auth_id, "sid": sid, "emp": str(e.id)})
    return usuarios


def emitir(clave: Ed25519PrivateKey, usuario: dict[str, Any], minutos: int = 60) -> str:
    ahora = int(time.time())
    cuerpo = {
        "iss": ORIGEN,
        "aud": "abasto-api",
        "sub": usuario["sub"],
        "sid": usuario["sid"],
        "emp": usuario["emp"],
        "sa": False,
        "reauth_en": None,
        "iat": ahora,
        "exp": ahora + minutos * 60,
        "jti": uuid4().hex,
    }
    return jwt.encode(cuerpo, clave, algorithm="EdDSA", headers={"kid": KID})


def levantar_api(puerto: int, jwks_url: str, registro: Path) -> subprocess.Popen[bytes]:
    exigir_puerto_propio(puerto)
    entorno = {**os.environ, "PORT": str(puerto), "ABASTO_WEB_ORIGEN": ORIGEN, "ABASTO_WEB_JWKS_URL": jwks_url}
    entorno["TRABAJADOR_EN_PROCESO"] = "no"
    codigo = "from abasto_api.principal import iniciar_api; iniciar_api()"
    salida = registro.open("wb")
    return subprocess.Popen([sys.executable, "-c", codigo], env=entorno, stdout=salida, stderr=subprocess.STDOUT)


async def esperar_api(base: str, plazo: float = 90) -> None:
    limite = time.monotonic() + plazo
    async with httpx.AsyncClient() as cliente:
        while time.monotonic() < limite:
            try:
                if (await cliente.get(f"{base}/api/v1/salud/lista")).status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            await asyncio.sleep(0.5)
    raise RuntimeError("La API no quedó lista a tiempo.")


async def usuario_virtual(
    cliente: httpx.AsyncClient, token: str, fin: float, pausa: float, azar: random.Random, medidas: dict[str, list[Any]]
) -> None:
    rutas = [r for r, _ in RUTAS]
    pesos = [p for _, p in RUTAS]
    cabeceras = {"Authorization": f"Bearer {token}"}
    await asyncio.sleep(azar.uniform(0, pausa))
    while time.monotonic() < fin:
        ruta = azar.choices(rutas, pesos)[0]
        inicio = time.perf_counter()
        try:
            respuesta = await cliente.get(ruta, headers=cabeceras)
            estado: int | str = respuesta.status_code
            tamano = len(respuesta.content)
        except httpx.HTTPError as error:
            estado, tamano = type(error).__name__, 0
        medidas[ruta].append((time.perf_counter() - inicio, estado, tamano))
        await asyncio.sleep(azar.uniform(0.5 * pausa, 1.5 * pausa))


def _percentil(valores: list[float], p: float) -> float:
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    return ordenados[min(len(ordenados) - 1, int(p * len(ordenados)))]


def resumir(medidas: dict[str, list[Any]], segundos: float) -> dict[str, Any]:
    salida: dict[str, Any] = {}
    total = 0
    for ruta, filas in sorted(medidas.items()):
        tiempos = [t * 1000 for t, _, _ in filas]
        estados: dict[str, int] = defaultdict(int)
        for _, e, _ in filas:
            estados[str(e)] += 1
        total += len(filas)
        salida[ruta] = {
            "pedidos": len(filas),
            "p50_ms": round(_percentil(tiempos, 0.50)),
            "p95_ms": round(_percentil(tiempos, 0.95)),
            "p99_ms": round(_percentil(tiempos, 0.99)),
            "max_ms": round(max(tiempos, default=0)),
            "media_kb": round(statistics.fmean([b for _, _, b in filas]) / 1024, 1) if filas else 0,
            "estados": dict(estados),
        }
    salida["_total"] = {"pedidos": total, "por_segundo": round(total / segundos, 1)}
    return salida


async def correr(argumentos: argparse.Namespace) -> dict[str, Any]:
    flota = armar_flota(300, argumentos.semilla)
    azar = random.Random(argumentos.semilla)
    with psycopg.connect(os.environ["BD_ADMIN_URL"]) as con:  # solo las empresas que la carga dejó en la base
        cargadas = {f[0] for f in con.execute("SELECT id FROM abasto.empresa").fetchall()}
    por_tramo = {t: [e for e in flota if e.tramo == t and e.id in cargadas] for t in ("pequena", "mediana", "grande")}
    n = argumentos.usuarios
    cupos = {"grande": max(1, round(n * 0.05)), "mediana": round(n * 0.25)}
    cupos["pequena"] = n - cupos["grande"] - cupos["mediana"]
    elegidas = []
    for tramo, cupo in cupos.items():
        preferidas = [e for e in por_tramo[tramo] if e.numero in argumentos.preferir]
        resto = [e for e in por_tramo[tramo] if e.numero not in argumentos.preferir]
        elegidas += (preferidas + azar.sample(resto, len(resto)))[:cupo]
    usuarios = preparar_usuarios(os.environ["BD_ADMIN_URL"], elegidas)
    clave = Ed25519PrivateKey.generate()
    jwks, jwks_url = servir_jwks(clave)
    base = f"http://127.0.0.1:{argumentos.puerto}"
    registro = RAIZ_REPO / ".local" / "escala_api.log"
    registro.parent.mkdir(exist_ok=True)
    api = levantar_api(argumentos.puerto, jwks_url, registro)
    try:
        await esperar_api(base)
        medidas: dict[str, list[Any]] = defaultdict(list)
        limites = httpx.Limits(max_connections=n, max_keepalive_connections=n)
        async with httpx.AsyncClient(base_url=base, timeout=120, limits=limites) as cliente:
            # Un pedido de calentamiento por usuario (JWKS, claves y pool de conexiones), que no se cuenta.
            await asyncio.gather(*(cliente.get("/api/v1/sesion", headers={"Authorization": f"Bearer {emitir(clave, u)}"})
                                   for u in usuarios))  # fmt: skip
            inicio = time.monotonic()
            fin = inicio + argumentos.segundos
            await asyncio.gather(
                *(
                    usuario_virtual(cliente, emitir(clave, u), fin, argumentos.pausa, random.Random(i), medidas)
                    for i, u in enumerate(usuarios)
                )
            )
            duracion = time.monotonic() - inicio
    finally:
        api.terminate()
        try:
            api.wait(20)
        except subprocess.TimeoutExpired:
            api.kill()
        jwks.shutdown()
    resumen = resumir(medidas, duracion)
    resumen["_parametros"] = {
        "usuarios": n,
        "segundos": argumentos.segundos,
        "pausa_s": argumentos.pausa,
        "empresas": {t: [e.numero for e in elegidas if e.tramo == t] for t in cupos},
    }
    return resumen


def principal() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--usuarios", type=int, default=50)
    parser.add_argument("--segundos", type=int, default=180)
    parser.add_argument("--pausa", type=float, default=1.0, help="segundos medios entre pedidos de un mismo usuario")
    parser.add_argument("--puerto", type=int, default=8090)
    parser.add_argument("--semilla", type=int, default=SEMILLA_DEFECTO)
    parser.add_argument("--preferir", type=lambda s: {int(x) for x in s.split(",")}, default=set(),
                        help="números de empresa que conviene incluir (las que ya tienen cálculo)")  # fmt: skip
    argumentos = parser.parse_args()
    exigir_base_propia()  # también las URL que leerá la API que levanta
    exigir_puerto_propio(argumentos.puerto)
    resultado = asyncio.run(correr(argumentos), loop_factory=fabrica_de_bucle)
    print(json.dumps(resultado, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    principal()
