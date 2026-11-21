"""Siembra local del recorrido de traslados: una empresa Premium con dos sucursales, su Administradora y una Encargada en
cada una.

Uso: `uv run --env-file .env python -m infra.seeds.traslados_local`. Solo corre con `ABASTO_AMBIENTE=local`. Es repetible:
borra lo cargado y los traslados de esa empresa y vuelve a dejar los datos del caso a mano de
`apps/api/pruebas/cuentas/test_traslados.py`
(A1 vende 4 u/día en las dos; la principal tiene 30 y Norte 120: el cálculo sugiere trasladar 39 de Norte a la principal).
Las cuentas se agregan a `.local/credenciales_prueba.json` sin tocar las de `infra.seeds.prototipo`; sus nombres en
`/entrar-local` dicen quién es cada una. Lo usa `pruebas_e2e/recorrido_traslados.mjs`.
"""

import json
import os
import secrets
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb

from abasto_api.compras.configuracion_motor import valores_iniciales
from infra.seeds.prototipo import RUTA_CREDENCIALES, _exigir_local, hash_better_auth

RESTABLECER = "ABASTO_SIEMBRA_RESTABLECER_CLAVES"
"""Con `=1`, una cuenta que ya existe y no está en `.local/credenciales_prueba.json` recibe una clave nueva al azar (si el
archivo se perdió). Sin ella, la siembra nunca cambia la clave de una cuenta existente que no conoce: en el worktree del
fundador, correrla sin el archivo no debe dejarlo fuera de su cuenta (revisión de la unión)."""

EMPRESA = "Ferretería Red de Prueba"
CUENTAS = (
    ("admin.red@abasto.test", "Ana Red", "administrador", None, f"{EMPRESA} · Administradora"),
    ("norte.red@abasto.test", "Elsa Norte", "encargado_sucursal", "N1", f"{EMPRESA} · Encargada de Norte"),
    ("principal.red@abasto.test", "Dora Principal", "encargado_sucursal", "principal", f"{EMPRESA} · Encargada de la principal"),
)


def _usuario(con: psycopg.Connection[Any], correo: str, nombre: str, contrasena: str, conocida: bool = True) -> tuple[UUID, bool]:
    """El usuario de la cuenta y si su clave quedó en `contrasena`. La crea con ella si no existe; si existe, se la deja solo si
    es la del archivo de credenciales (`conocida`) o si se pidió `ABASTO_SIEMBRA_RESTABLECER_CLAVES=1`; si no, no la toca."""
    cambiada = True
    vigente = con.execute("SELECT coalesce(app.configuracion_vigente('terminos_version_vigente') #>> '{}', '')").fetchone()
    assert vigente is not None
    fila = con.execute('SELECT id FROM better_auth."user" WHERE email = %s', (correo,)).fetchone()
    if fila is None:
        auth_id = uuid4().hex
        ahora = datetime.now(UTC)
        con.execute(
            'INSERT INTO better_auth."user" (id, name, email, "emailVerified", "createdAt", "updatedAt", terminos_version, '
            "terminos_aceptados_en) VALUES (%s, %s, %s, true, %s, %s, %s, %s)",
            (auth_id, nombre, correo, ahora, ahora, vigente[0], ahora),
        )
        con.execute(
            'INSERT INTO better_auth.account (id, "accountId", "providerId", "userId", password, "createdAt", "updatedAt") '
            "VALUES (%s, %s, 'credential', %s, %s, now(), now())",
            (uuid4().hex, auth_id, auth_id, hash_better_auth(contrasena)),
        )
    else:
        auth_id = fila[0]
        if not conocida and os.environ.get(RESTABLECER) != "1":
            print(f"Aviso: {correo} ya existía y su clave no está en {RUTA_CREDENCIALES}; no se cambia (usa {RESTABLECER}=1).")
            cambiada = False
        else:
            # La cuenta ya existe: su clave queda igual a la del archivo de credenciales, o /entrar-local da 401.
            con.execute(
                'UPDATE better_auth.account SET password = %s, "updatedAt" = now() '
                """WHERE "userId" = %s AND "providerId" = 'credential'""",
                (hash_better_auth(contrasena), auth_id),
            )
    usuario = con.execute("SELECT id FROM abasto.usuario WHERE auth_user_id = %s", (auth_id,)).fetchone()
    assert usuario is not None
    return UUID(str(usuario[0])), cambiada


def _empresa(con: psycopg.Connection[Any]) -> tuple[UUID, dict[str, UUID]]:
    fila = con.execute("SELECT id FROM abasto.empresa WHERE nombre_fantasia = %s", (EMPRESA,)).fetchone()
    if fila is None:
        empresa_id = uuid4()
        con.execute(
            "INSERT INTO abasto.empresa (id, nombre_fantasia, estado, origen_alta, ultima_actividad_en) "
            "VALUES (%s, %s, 'activa', 'asistida', now())",
            (empresa_id, EMPRESA),
        )
        for codigo, nombre in (("principal", "Sucursal principal"), ("N1", "Sucursal Norte")):
            con.execute(
                "INSERT INTO abasto.sucursal (empresa_id, codigo, nombre) VALUES (%s, %s, %s)", (empresa_id, codigo, nombre)
            )
        con.execute(
            "INSERT INTO abasto.plan_asignado (empresa_id, plan_id, desde) SELECT %s, id, now() FROM app.plan_vigente('pago')",
            (empresa_id,),
        )
    else:
        empresa_id = UUID(str(fila[0]))
    sucursales = {
        c: UUID(str(i)) for c, i in con.execute("SELECT codigo, id FROM abasto.sucursal WHERE empresa_id = %s", (empresa_id,))
    }
    return empresa_id, sucursales


def _miembro(con: psycopg.Connection[Any], empresa_id: UUID, usuario_id: UUID, rol: str, sucursal: UUID | None) -> None:
    fila = con.execute(
        "SELECT id FROM abasto.membresia WHERE empresa_id = %s AND usuario_id = %s", (empresa_id, usuario_id)
    ).fetchone()
    if fila is not None:
        return
    membresia = con.execute(
        "INSERT INTO abasto.membresia (empresa_id, usuario_id, rol, estado) VALUES (%s, %s, %s, 'activa') RETURNING id",
        (empresa_id, usuario_id, rol),
    ).fetchone()
    assert membresia is not None
    if sucursal is not None:
        con.execute(
            "INSERT INTO abasto.membresia_sucursal (empresa_id, membresia_id, sucursal_id) VALUES (%s, %s, %s)",
            (empresa_id, membresia[0], sucursal),
        )


def _datos(con: psycopg.Connection[Any], e: UUID, sucursales: dict[str, UUID]) -> None:
    for tabla in (
        "traslado_recepcion",
        "traslado_linea",
        "traslado",
        "resultado_traslado",
        "orden_compra_linea",
        "orden_compra",
        "ajuste_manual",
        "resultado_motor",
        "corrida_motor",
        "foto_stock",
        "venta",
        "comprometido",
        "politica_asignada",
        "producto_equivalencia",
        "producto_proveedor",
        "producto",
        "proveedor",
    ):
        con.execute(f"DELETE FROM abasto.{tabla} WHERE empresa_id = %s", (e,))  # noqa: S608 -- nombres fijos
    proveedor = con.execute(
        "INSERT INTO abasto.proveedor (empresa_id, codigo, nombre, plazo_declarado_dias_corridos, moq_defecto, multiplo_defecto) "
        "VALUES (%s, 'PV1', 'Proveedor Uno', 9, 24, 12) RETURNING id",
        (e,),
    ).fetchone()
    producto = con.execute(
        "INSERT INTO abasto.producto (empresa_id, codigo, descripcion, costo_unitario_clp, unidad_base) "
        "VALUES (%s, 'A1', 'Producto A', 1000, 'unidad') RETURNING id",
        (e,),
    ).fetchone()
    assert proveedor is not None and producto is not None
    con.execute(
        "INSERT INTO abasto.producto_proveedor (empresa_id, producto_id, proveedor_id, moq, multiplo) "
        "VALUES (%s, %s, %s, 24, 12)",
        (e, producto[0], proveedor[0]),
    )
    ayer = date.today() - timedelta(days=1)  # noqa: DTZ011 -- fecha local del equipo
    for codigo, stock in (("principal", 30), ("N1", 120)):
        for i in range(10):
            con.execute(
                "INSERT INTO abasto.venta (empresa_id, producto_id, sucursal_id, fecha, cantidad) VALUES (%s, %s, %s, %s, %s)",
                (e, producto[0], sucursales[codigo], ayer - timedelta(days=i), 3 if i % 2 == 0 else 5),
            )
        con.execute(
            "INSERT INTO abasto.foto_stock (empresa_id, producto_id, sucursal_id, fecha_datos, stock_fisico) "
            "VALUES (%s, %s, %s, %s, %s)",
            (e, producto[0], sucursales[codigo], ayer, stock),
        )


def principal() -> None:
    _exigir_local()
    guardadas: dict[str, Any] = json.loads(RUTA_CREDENCIALES.read_text(encoding="utf-8")) if RUTA_CREDENCIALES.exists() else {}
    with psycopg.connect(os.environ["BD_ADMIN_URL"]) as con:
        empresa_id, sucursales = _empresa(con)
        # 03 RF-MOT-140.CA1: toda empresa tiene su versión 1 de la configuración (la API la crea al registrarla).
        con.execute(
            "INSERT INTO abasto.configuracion_motor (empresa_id, version, parametros, motivo) "
            "SELECT %s, 1, %s, 'valores iniciales' "
            "WHERE NOT EXISTS (SELECT 1 FROM abasto.configuracion_motor WHERE empresa_id = %s)",
            (empresa_id, Jsonb(valores_iniciales()), empresa_id),
        )
        for correo, nombre, rol, sucursal, etiqueta in CUENTAS:
            conocida = guardadas.get(correo, {}).get("contrasena")
            contrasena = conocida or secrets.token_urlsafe(18)
            usuario_id, cambiada = _usuario(con, correo, nombre, contrasena, conocida=bool(conocida))
            _miembro(con, empresa_id, usuario_id, rol, None if sucursal is None else sucursales[sucursal])
            if cambiada:
                guardadas[correo] = {
                    "empresa": etiqueta,
                    "empresa_id": str(empresa_id),
                    "correo": correo,
                    "contrasena": contrasena,
                }
        _datos(con, empresa_id, sucursales)
    RUTA_CREDENCIALES.parent.mkdir(exist_ok=True)
    RUTA_CREDENCIALES.write_text(json.dumps(guardadas, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Listo: {EMPRESA} con {len(CUENTAS)} cuentas en {RUTA_CREDENCIALES}.")


if __name__ == "__main__":
    principal()
