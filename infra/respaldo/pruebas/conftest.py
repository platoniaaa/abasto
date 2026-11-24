"""Bases desechables para las pruebas del respaldo, en el clúster de pruebas y con los roles de Abasto."""

import os
import secrets
import shutil
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import psycopg
import pytest

import infra.respaldo.respaldo as modulo
from infra.local.bd_local import aplicar_migraciones, borrar_base, carpeta_binarios_pg, crear_base
from infra.pruebas_comunes import saltar_salvo_en_ci
from infra.respaldo.pruebas.comun import EMPRESAS, PUBLICA, USUARIO_AUTH, BaseDePrueba
from infra.seeds.sinteticos import correo_sintetico


@pytest.fixture(autouse=True)
def huella_fijada(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """La huella de la clave de las pruebas, en lugar de la del repositorio (que escribe el fundador)."""
    ruta = tmp_path / "clave_publica.huella"
    ruta.write_text(f"# de prueba\n{modulo.huella_de_clave(PUBLICA)}\n", encoding="utf-8")
    monkeypatch.setattr(modulo, "RUTA_HUELLA", ruta)
    return ruta


@pytest.fixture(scope="session")
def plantilla_migrada(conexion_admin: psycopg.Connection[Any]) -> Iterator[str]:
    """Una base migrada a la cabeza, de la que se copian las de cada prueba."""
    nombre = f"abasto_respaldo_plantilla_{secrets.token_hex(4)}"
    crear_base(os.environ["BD_ADMIN_URL"], nombre)
    try:
        aplicar_migraciones(BaseDePrueba(nombre, {}).url("abasto_migraciones"))
        yield nombre
    finally:
        borrar_base(os.environ["BD_ADMIN_URL"], nombre)


@pytest.fixture
def nueva_base(conexion_admin: psycopg.Connection[Any], tmp_path: Path) -> Iterator[Callable[..., BaseDePrueba]]:
    """Fábrica de bases desechables (vacías, con los roles del clúster), con el entorno de respaldo listo."""
    url_admin = os.environ["BD_ADMIN_URL"]
    creadas: list[str] = []
    binarios = carpeta_binarios_pg(os.environ)
    if binarios is None and not all(shutil.which(n) for n in ("pg_dump", "pg_restore")):
        saltar_salvo_en_ci("hacen falta pg_dump y pg_restore 17")

    def crear(plantilla: str | None = None) -> BaseDePrueba:
        nombre = f"abasto_respaldo_prueba_{secrets.token_hex(4)}"
        crear_base(url_admin, nombre, plantilla=plantilla)
        creadas.append(nombre)
        base = BaseDePrueba(nombre, {})
        base.entorno.update(
            {k: v for k, v in os.environ.items() if not k.startswith(("RESPALDO_", "RESTAURACION_", "PG"))}
            | {
                "ABASTO_PG_BIN": "" if binarios is None else str(binarios),
                "BD_RESPALDO_URL": base.url("abasto_respaldo"),
                "RESTAURACION_URL": base.url("abasto_migraciones"),
                "RESPALDO_CLAVE_PUBLICA": PUBLICA,
                "RESPALDO_DESTINO": str(tmp_path / "respaldos"),
                "RESPALDO_SIMULACRO_CARPETA": str(tmp_path / "simulacros"),
            }
        )
        return base

    try:
        yield crear
    finally:
        for nombre in creadas:
            borrar_base(url_admin, nombre)


@pytest.fixture
def origen(nueva_base: Callable[..., BaseDePrueba], plantilla_migrada: str) -> BaseDePrueba:
    """Una base migrada a la cabeza con dos empresas, un usuario y su cuenta de Better Auth, todo sintético."""
    base = nueva_base(plantilla_migrada)
    with psycopg.connect(base.url("postgres"), autocommit=True) as con:
        con.execute(  # un disparador copia el usuario a `abasto.usuario`
            'INSERT INTO better_auth."user" (id, name, email, "emailVerified") VALUES (%s, %s, %s, true)',
            (USUARIO_AUTH, "Usuario 0001", correo_sintetico(1)),
        )
        for id_, nombre in EMPRESAS.items():
            con.execute("INSERT INTO abasto.empresa (id, nombre_fantasia) VALUES (%s, %s)", (id_, nombre))
    return base
