"""Datos y utilidades de las pruebas del respaldo. Todo sintético."""

import os
from dataclasses import dataclass
from uuid import UUID

import psycopg

from infra.local.bd_local import url_de_rol
from infra.respaldo.respaldo import generar_claves

PUBLICA, PRIVADA = generar_claves()
EMPRESAS = {
    UUID("0a0a0a0a-0000-4000-8000-00000000000a"): "Ferretería Prueba Uno SpA",
    UUID("0b0b0b0b-0000-4000-8000-00000000000b"): "Distribuidora Prueba Dos SpA",
}
EMPRESA_A, EMPRESA_B = EMPRESAS
USUARIO = UUID("1a1a1a1a-0000-4000-8000-0000000000a1")
USUARIO_AUTH = "4d4d4d4d-0000-4000-8000-000000000001"
REMOTA = "postgresql://abasto_respaldo.ref:clave@aws-1-us-east-1.pooler.supabase.com:5432/postgres"


@dataclass(frozen=True)
class BaseDePrueba:
    nombre: str
    entorno: dict[str, str]

    def url(self, rol: str) -> str:
        clave = os.environ["BD_CLAVE_" + rol.upper()]
        return url_de_rol(rol, clave, os.environ["BD_HOST"], os.environ["BD_PUERTO"], self.nombre)


def empresas_que_ve_la_api(base: BaseDePrueba, empresa: UUID | None) -> list[UUID]:
    with psycopg.connect(base.url("abasto_api")) as con:
        if empresa is not None:
            con.execute(
                "SELECT app.fijar_contexto(%s, %s, 'administrador', 'todas', NULL, false, 'usuario', 'prueba')",
                (empresa, USUARIO),
            )
        return [f[0] for f in con.execute("SELECT id FROM abasto.empresa ORDER BY id").fetchall()]
