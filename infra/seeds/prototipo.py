"""Siembra local del prototipo: 3 empresas ficticias con un Administrador cada una, y sus planillas sintéticas.

Uso: `uv run --env-file .env python -m infra.seeds.prototipo`. Solo corre con `ABASTO_AMBIENTE=local`. Es repetible: reusa las
empresas y cuentas, y conserva las contraseñas ya generadas.

`--limpiar` borra además lo cargado (maestros, ventas, stock, cálculos y órdenes) para partir de cero.

- Las contraseñas se generan al azar y quedan en `.local/credenciales_prueba.json`, fuera de git.
- Las planillas quedan en `docs/datos_prueba/`: se suben a mano. Las ventas terminan ayer y el stock es de ayer, según la fecha en
  que se generen. Se generan con semilla fija por empresa, así que solo cambian las fechas.
"""

import hashlib
import json
import os
import random
import secrets
import sys
import unicodedata
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import psycopg
from openpyxl import Workbook
from psycopg.types.json import Jsonb

from abasto_api.compras.configuracion_motor import valores_iniciales
from infra.rutas import RAIZ_REPO

RUTA_CREDENCIALES = RAIZ_REPO / ".local/credenciales_prueba.json"
CARPETA_PLANILLAS = RAIZ_REPO / "docs/datos_prueba"
DIAS_DE_HISTORIA = 120


@dataclass(frozen=True)
class Ficticia:
    carpeta: str
    nombre: str
    correo: str
    sucursales: tuple[tuple[str, str], ...]
    proveedores: tuple[tuple[str, str, int, int, int], ...]  # código, nombre, plazo, mínimo, múltiplo
    productos: tuple[str, ...]
    prefijo: str
    semilla: int


EMPRESAS = (
    Ficticia(
        "ferreteria_los_aromos",
        "Ferretería Los Aromos de Prueba",
        "admin.aromos@abasto.test",
        (),
        (
            ("FER-01", "Pernos del Sur Ficticia", 7, 50, 25),
            ("FER-02", "Pinturas Prueba Ltda", 12, 0, 4),
            ("FER-03", "Eléctrica Demo", 5, 10, 10),
        ),
        (
            "Tornillo 6 mm",
            "Clavo 2 pulgadas",
            "Tuerca 8 mm",
            "Pintura látex 1 galón",
            "Brocha 3 pulgadas",
            "Rodillo de espuma",
            "Cable 2,5 mm",
            "Enchufe doble",
            "Ampolleta LED 9 W",
            "Candado 40 mm",
            "Bisagra 3 pulgadas",
            "Guante de trabajo",
        ),
        "AR",
        101,
    ),
    Ficticia(
        "minimarket_el_boldo",
        "Minimarket El Boldo de Prueba",
        "admin.boldo@abasto.test",
        (),
        (("MIN-01", "Abarrotes Ficticia SpA", 3, 12, 12), ("MIN-02", "Lácteos Demo", 2, 6, 6)),
        (
            "Arroz 1 kg",
            "Fideos 400 g",
            "Aceite 1 L",
            "Azúcar 1 kg",
            "Leche 1 L",
            "Yogur 120 g",
            "Mantequilla 250 g",
            "Queso 500 g",
        ),
        "BO",
        202,
    ),
    Ficticia(
        "repuestos_cordillera",
        "Repuestos Cordillera de Prueba",
        "admin.cordillera@abasto.test",
        (("norte", "Sucursal Norte"),),
        (("REP-01", "Importadora Demo", 30, 20, 10), ("REP-02", "Lubricantes Ficticia", 10, 12, 12)),
        (
            "Filtro de aceite",
            "Filtro de aire",
            "Pastilla de freno",
            "Bujía",
            "Aceite 5W30 1 L",
            "Correa de distribución",
            "Amortiguador",
            "Batería 12 V",
        ),
        "CO",
        303,
    ),
)


def _exigir_local() -> None:
    if os.environ.get("ABASTO_AMBIENTE") != "local":
        sys.exit("Esta siembra solo corre con ABASTO_AMBIENTE=local.")


def hash_better_auth(contrasena: str) -> str:
    """El formato `sal:clave` de Better Auth: scrypt N=16384, r=16, p=1, 64 bytes, con la sal en hexadecimal como texto."""
    sal = secrets.token_hex(16)
    clave = hashlib.scrypt(
        unicodedata.normalize("NFKC", contrasena).encode(),
        salt=sal.encode(),
        n=16384,
        r=16,
        p=1,
        dklen=64,
        maxmem=128 * 1024 * 1024,
    )
    return f"{sal}:{clave.hex()}"


def _credenciales() -> dict[str, Any]:
    return json.loads(RUTA_CREDENCIALES.read_text(encoding="utf-8")) if RUTA_CREDENCIALES.exists() else {}


def _sembrar(con: psycopg.Connection[Any], ficticia: Ficticia, guardadas: dict[str, Any]) -> dict[str, str]:
    contrasena = guardadas.get(ficticia.correo, {}).get("contrasena") or secrets.token_urlsafe(18)
    vigente = con.execute("SELECT coalesce(app.configuracion_vigente('terminos_version_vigente') #>> '{}', '')").fetchone()
    assert vigente is not None
    fila = con.execute('SELECT id FROM better_auth."user" WHERE email = %s', (ficticia.correo,)).fetchone()
    if fila is None:
        auth_id = uuid4().hex
        ahora = datetime.now(UTC)
        con.execute(
            'INSERT INTO better_auth."user" (id, name, email, "emailVerified", "createdAt", "updatedAt", terminos_version, '
            "terminos_aceptados_en) VALUES (%s, %s, %s, true, %s, %s, %s, %s)",
            (auth_id, f"Administración {ficticia.carpeta}", ficticia.correo, ahora, ahora, vigente[0], ahora),
        )
        con.execute(
            'INSERT INTO better_auth.account (id, "accountId", "providerId", "userId", password, "createdAt", "updatedAt") '
            "VALUES (%s, %s, 'credential', %s, %s, now(), now())",
            (uuid4().hex, auth_id, auth_id, hash_better_auth(contrasena)),
        )
    else:
        auth_id = fila[0]
    usuario = con.execute("SELECT id FROM abasto.usuario WHERE auth_user_id = %s", (auth_id,)).fetchone()
    assert usuario is not None
    empresa = con.execute("SELECT id FROM abasto.empresa WHERE nombre_fantasia = %s", (ficticia.nombre,)).fetchone()
    if empresa is None:
        empresa_id = uuid4()
        con.execute(
            "INSERT INTO abasto.empresa (id, nombre_fantasia, estado, origen_alta, ultima_actividad_en) "
            "VALUES (%s, %s, 'activa', 'asistida', now())",
            (empresa_id, ficticia.nombre),
        )
        con.execute(
            "INSERT INTO abasto.sucursal (empresa_id, codigo, nombre) VALUES (%s, 'principal', 'Sucursal principal')",
            (empresa_id,),
        )
        for codigo, nombre in ficticia.sucursales:
            con.execute(
                "INSERT INTO abasto.sucursal (empresa_id, codigo, nombre) VALUES (%s, %s, %s)", (empresa_id, codigo, nombre)
            )
        con.execute(
            "INSERT INTO abasto.plan_asignado (empresa_id, plan_id, desde) SELECT %s, id, now() FROM app.plan_vigente('gratis')",
            (empresa_id,),
        )
        con.execute(
            "INSERT INTO abasto.membresia (empresa_id, usuario_id, rol, estado) VALUES (%s, %s, 'administrador', 'activa')",
            (empresa_id, usuario[0]),
        )
    else:
        empresa_id = empresa[0]
    # 03 RF-MOT-140.CA1: toda empresa tiene su versión 1 de la configuración (la API la crea al registrarla).
    con.execute(
        "INSERT INTO abasto.configuracion_motor (empresa_id, version, parametros, motivo) SELECT %s, 1, %s, 'valores iniciales' "
        "WHERE NOT EXISTS (SELECT 1 FROM abasto.configuracion_motor WHERE empresa_id = %s)",
        (empresa_id, Jsonb(valores_iniciales()), empresa_id),
    )
    return {"empresa": ficticia.nombre, "empresa_id": str(empresa_id), "correo": ficticia.correo, "contrasena": contrasena}


def _guardar(ruta: Path, encabezados: list[str], filas: list[list[Any]]) -> None:
    libro = Workbook()
    hoja = libro.active
    assert hoja is not None
    hoja.append(encabezados)
    for fila in filas:
        hoja.append(fila)
    libro.save(ruta)


def escribir_planillas(ficticia: Ficticia, ayer: date) -> None:
    """Encabezados distintos a los de la plantilla a propósito en ventas y stock, para ejercer los alias."""
    azar = random.Random(ficticia.semilla)
    carpeta = CARPETA_PLANILLAS / ficticia.carpeta
    carpeta.mkdir(parents=True, exist_ok=True)
    _guardar(
        carpeta / "1_proveedores.xlsx",
        ["Código proveedor", "Nombre", "Plazo (días)", "Mínimo de compra", "Múltiplo"],
        [list(p) for p in ficticia.proveedores],
    )
    sucursales = ["Sucursal principal", *(nombre for _, nombre in ficticia.sucursales)]
    productos, ventas, stock = [], [], []
    for numero, descripcion in enumerate(ficticia.productos, start=1):
        codigo = f"{ficticia.prefijo}-{numero:03d}"
        proveedor = ficticia.proveedores[numero % len(ficticia.proveedores)]
        productos.append([codigo, descripcion, azar.randrange(500, 25_000, 10), "unidad", proveedor[0]])
        for sucursal in sucursales:
            media = azar.choice((0.4, 1.5, 3, 6, 12))
            for atras in range(DIAS_DE_HISTORIA):
                dia = ayer - timedelta(days=atras)
                cantidad = max(0, round(azar.gauss(media, media * 0.5)))
                if cantidad:
                    ventas.append([codigo, sucursal, dia, cantidad])
            # Cobertura variada: quiebres, punto justo, holgura y sobrestock.
            dias_de_stock = azar.choice((0, 3, 8, 15, 30, 90))
            stock.append([codigo, sucursal, round(media * dias_de_stock), ayer])
    _guardar(carpeta / "2_productos.xlsx", ["Código producto", "Descripción", "Costo unitario", "Unidad", "Proveedor"], productos)
    _guardar(carpeta / "3_ventas.xlsx", ["SKU", "Local", "Fecha documento", "Unidades"], ventas)
    _guardar(carpeta / "4_stock.xlsx", ["Producto", "Sucursal", "Existencia", "Fecha"], stock)


_TABLAS_CARGADAS = (
    "orden_compra_linea", "orden_compra", "ajuste_manual", "resultado_motor", "corrida_motor", "foto_stock", "venta",
    "producto_proveedor", "producto", "proveedor",
)  # fmt: skip


def _limpiar(con: psycopg.Connection[Any]) -> None:
    """Borra lo cargado y todo lo que cuelga de ello por llave foránea (recepciones, traslados...), sin CASCADE a ciegas."""
    filas = con.execute(
        """
        WITH RECURSIVE r(tabla) AS (
            SELECT ('abasto.' || t)::regclass FROM unnest(%s::text[]) AS t
            UNION
            SELECT c.conrelid::regclass FROM pg_constraint c JOIN r ON c.confrelid = r.tabla WHERE c.contype = 'f'
        )
        SELECT tabla::text FROM r
        """,
        (list(_TABLAS_CARGADAS),),
    ).fetchall()
    con.execute("TRUNCATE " + ", ".join(f[0] for f in filas))


def principal() -> None:
    _exigir_local()
    guardadas = _credenciales()
    with psycopg.connect(os.environ["BD_ADMIN_URL"]) as con:
        cuentas = [_sembrar(con, ficticia, guardadas) for ficticia in EMPRESAS]
        if "--limpiar" in sys.argv:
            _limpiar(con)
    RUTA_CREDENCIALES.parent.mkdir(exist_ok=True)
    # Conserva las cuentas de las otras siembras (traslados_local, fundador_local): si se borraran del archivo, la siguiente
    # corrida de esas siembras inventaría otra contraseña y la entrada local fallaría con 401.
    RUTA_CREDENCIALES.write_text(
        json.dumps({**guardadas, **{c["correo"]: c for c in cuentas}}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    ayer = date.today() - timedelta(days=1)  # noqa: DTZ011 -- fecha local del equipo
    for ficticia in EMPRESAS:
        escribir_planillas(ficticia, ayer)
    print(f"Listo: {len(cuentas)} empresas. Credenciales en {RUTA_CREDENCIALES}; planillas en {CARPETA_PLANILLAS}.")


if __name__ == "__main__":
    principal()
