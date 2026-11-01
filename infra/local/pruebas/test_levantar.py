"""Ambiente local repetido o interrumpido en Windows: `levantar` reusa el clúster y cada worktree tiene su puerto.

Estas pruebas se saltan enteras si el equipo no tiene el binario de `[postgres.windows].destino` (Linux y CI).
"""

import pytest

from infra.local.bd_local import crear_base, leer_env
from infra.local.levantar import bases_del_cluster, detener, levantar


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_levantar_dos_veces_reusa_el_cluster(cluster_temporal) -> None:
    raiz = cluster_temporal("a")
    primero = levantar(raiz)
    crear_base(leer_env(raiz / ".env")["BD_ADMIN_URL"], "marca")
    segundo = levantar(raiz)
    assert primero.inicializado and not segundo.inicializado and primero.puerto == segundo.puerto
    assert "marca" in bases_del_cluster(raiz)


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
