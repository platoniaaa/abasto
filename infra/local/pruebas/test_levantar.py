"""Ambiente local repetido o interrumpido en Windows: `levantar` reusa el clúster y cada worktree tiene su puerto.

Estas pruebas se saltan enteras si el equipo no tiene el binario de `[postgres.windows].destino` (Linux y CI).
"""

import pytest

from infra.local.bd_local import crear_base, leer_env
from infra.local.levantar import bases_del_cluster, detener, levantar
from infra.local.preparar_env import URL_DE_ROL, reescribir_puerto


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_levantar_dos_veces_reusa_el_cluster(cluster_temporal) -> None:
    raiz = cluster_temporal("a")
    primero = levantar(raiz)
    crear_base(leer_env(raiz / ".env")["BD_ADMIN_URL"], "marca")
    segundo = levantar(raiz)
    assert primero.inicializado and not segundo.inicializado and primero.puerto == segundo.puerto
    assert "marca" in bases_del_cluster(raiz)
    # `levantar` deja las migraciones al día (Tarea 3): la revisión de Alembic es la misma en las dos corridas y no queda vacía.
    assert primero.revision is not None and primero.revision == segundo.revision


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_levantar_tras_pid_huerfano(cluster_temporal) -> None:
    raiz = cluster_temporal("a")
    levantar(raiz)
    crear_base(leer_env(raiz / ".env")["BD_ADMIN_URL"], "marca")
    detener(raiz)
    (raiz / ".local/pg/datos/postmaster.pid").write_text("999999\n")
    assert levantar(raiz).inicializado is False and "marca" in bases_del_cluster(raiz)


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_dos_worktrees_puertos_distintos(cluster_temporal) -> None:
    a, b = cluster_temporal("a"), cluster_temporal("b")
    assert levantar(a).puerto != levantar(b).puerto


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_dos_worktrees_con_el_mismo_puerto_en_el_env_arrancan_en_puertos_distintos(cluster_temporal) -> None:
    a, b = cluster_temporal("a"), cluster_temporal("b")
    # Fuerza la colisión de `crc32 % 1000` (1 en 1000): ambos .env piden el mismo puerto y los dos clústeres están apagados.
    reescribir_puerto(b, int(leer_env(a / ".env")["BD_PUERTO"]))
    assert leer_env(a / ".env")["BD_PUERTO"] == leer_env(b / ".env")["BD_PUERTO"]
    estado_a = levantar(a)
    estado_b = levantar(b)
    assert estado_a.puerto != estado_b.puerto
    # El .env de quien tuvo que moverse quedó coherente (puerto y URL), y el de quien arrancó primero no se tocó.
    env_a, env_b = leer_env(a / ".env"), leer_env(b / ".env")
    assert env_a["BD_PUERTO"] == str(estado_a.puerto) and env_b["BD_PUERTO"] == str(estado_b.puerto)
    assert all(f"@127.0.0.1:{estado_b.puerto}/" in env_b[variable] for variable in URL_DE_ROL)
    # `bases_del_cluster` usa BD_ADMIN_URL: con el puerto viejo conectaría al clúster de `a` con una clave que no es suya.
    assert "abasto" in bases_del_cluster(a) and "abasto" in bases_del_cluster(b)
    assert estado_a.inicializado and estado_b.inicializado
