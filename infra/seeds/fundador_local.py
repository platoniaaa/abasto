"""Cuenta local del fundador para probar el panel (B2). Solo `ABASTO_AMBIENTE=local`.

Uso: `uv run --env-file .env python -m infra.seeds.fundador_local` y después
`uv run --env-file .env abasto-admin otorgar-super-admin fundador@abasto.test`.

Deja una cuenta de Better Auth con el correo verificado, los términos vigentes aceptados y ninguna empresa, y la
contraseña al azar en `.local/credenciales_prueba.json` (fuera de git), sin `empresa_id`: `/entrar-local` la muestra
y entra directo al panel.
La marca de super-admin no la pone esta siembra: solo el comando `abasto-admin` (01 RF-ADM-001.CA1). Es repetible.
"""

import json
import os
import secrets
from datetime import UTC, datetime
from uuid import uuid4

import psycopg

from infra.seeds.prototipo import RUTA_CREDENCIALES, _credenciales, _exigir_local, hash_better_auth

CORREO = "fundador@abasto.test"


def principal() -> None:
    _exigir_local()
    guardadas = _credenciales()
    contrasena = guardadas.get(CORREO, {}).get("contrasena") or secrets.token_urlsafe(18)
    with psycopg.connect(os.environ["BD_ADMIN_URL"]) as con:
        vigente = con.execute("SELECT coalesce(app.configuracion_vigente('terminos_version_vigente') #>> '{}', '')").fetchone()
        assert vigente is not None
        existente = con.execute('SELECT id FROM better_auth."user" WHERE email = %s', (CORREO,)).fetchone()
        if existente is not None:
            # Ya existe: su clave queda igual a la del archivo de credenciales (que pudo perderse), o /entrar-local da 401.
            con.execute(
                'UPDATE better_auth.account SET password = %s, "updatedAt" = now() '
                """WHERE "userId" = %s AND "providerId" = 'credential'""",
                (hash_better_auth(contrasena), existente[0]),
            )
        else:
            auth_id = uuid4().hex
            ahora = datetime.now(UTC)
            con.execute(
                'INSERT INTO better_auth."user" (id, name, email, "emailVerified", "createdAt", "updatedAt", terminos_version, '
                "terminos_aceptados_en) VALUES (%s, 'Fundador de Prueba', %s, true, %s, %s, %s, %s)",
                (auth_id, CORREO, ahora, ahora, vigente[0], ahora),
            )
            con.execute(
                'INSERT INTO better_auth.account (id, "accountId", "providerId", "userId", password, "createdAt", "updatedAt") '
                "VALUES (%s, %s, 'credential', %s, %s, now(), now())",
                (uuid4().hex, auth_id, auth_id, hash_better_auth(contrasena)),
            )
    guardadas[CORREO] = {"empresa": "Panel del fundador", "empresa_id": None, "correo": CORREO, "contrasena": contrasena}
    RUTA_CREDENCIALES.parent.mkdir(exist_ok=True)
    RUTA_CREDENCIALES.write_text(json.dumps(guardadas, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Listo: {CORREO}. Ahora: uv run --env-file .env abasto-admin otorgar-super-admin {CORREO}")


if __name__ == "__main__":
    principal()
