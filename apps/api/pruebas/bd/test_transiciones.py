"""Máquinas de estado en la base: `app.validar_transicion` (07 RF-BD-002)."""

import psycopg
import psycopg.errors
import pytest
from catalogo_bd import tablas_con_validar_transicion
from psycopg import sql
from utiles_bd import estados_del_check
from utiles_contexto import EMPRESA_A
from utiles_especificacion import transiciones_de_00

from infra.rutas import RUTA_00


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-002.CA1", "RF-BD-002.CA2", "RF-BD-002.CA3", "RF-BD-002.CA4")
# Atada a su versión (transiciones de su 00); la compatibilidad anterior no la corre (28-11-2026: transiciones del cobro).
@pytest.mark.cabeza_propia
def test_validar_transicion_acepta_exactamente_los_pares_sembrados(conexion_desechable) -> None:
    sembradas = set(conexion_desechable.execute("SELECT entidad, desde, hacia FROM abasto.transicion_permitida").fetchall())
    assert sembradas == transiciones_de_00(RUTA_00)
    conexion_desechable.execute("CREATE SCHEMA prueba_maquinas")
    aceptadas: set[tuple[str, str, str]] = set()
    for entidad in sorted({e for e, _, _ in sembradas}):
        estados = sorted({x for e, d, h in sembradas if e == entidad for x in (d, h)} - {"_nueva"})
        tabla = sql.Identifier("prueba_maquinas", entidad)
        conexion_desechable.execute(sql.SQL("CREATE TABLE {} (id integer PRIMARY KEY, estado text NOT NULL)").format(tabla))
        conexion_desechable.execute(
            sql.SQL(
                "CREATE TRIGGER validar BEFORE INSERT OR UPDATE OF estado ON {} "
                "FOR EACH ROW EXECUTE FUNCTION app.validar_transicion()"
            ).format(tabla)
        )
        for desde in ["_nueva", *estados]:
            for hacia in (h for h in estados if h != desde):
                try:
                    with conexion_desechable.transaction():
                        if desde == "_nueva":
                            conexion_desechable.execute(sql.SQL("INSERT INTO {} VALUES (1, %s)").format(tabla), (hacia,))
                        else:
                            conexion_desechable.execute(
                                "SET LOCAL session_replication_role = replica"
                            )  # la fila de partida sin pasar por el disparador
                            conexion_desechable.execute(sql.SQL("INSERT INTO {} VALUES (1, %s)").format(tabla), (desde,))
                            conexion_desechable.execute("SET LOCAL session_replication_role = origin")
                            conexion_desechable.execute(sql.SQL("UPDATE {} SET estado = %s").format(tabla), (hacia,))
                        aceptadas.add((entidad, desde, hacia))
                        raise psycopg.Rollback()
                except psycopg.errors.RaiseException as error:
                    assert (error.sqlstate, error.diag.message_primary) == ("P0001", "TRANSICION_NO_PERMITIDA")
    assert aceptadas == sembradas


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-002.CA4")
def test_el_check_de_estado_tiene_los_estados_de_su_maquina(conexion_migrada) -> None:
    sembradas = set(conexion_migrada.execute("SELECT entidad, desde, hacia FROM abasto.transicion_permitida").fetchall())
    tablas = tablas_con_validar_transicion(conexion_migrada)
    assert "empresa" in tablas
    for tabla in tablas:
        assert estados_del_check(conexion_migrada, tabla) == {x for e, d, h in sembradas if e == tabla for x in (d, h)} - {
            "_nueva"
        }, tabla


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-002.CA5")
def test_update_que_no_cambia_el_estado_no_se_valida(conexion_desechable, raices) -> None:
    assert (
        conexion_desechable.execute(
            "UPDATE abasto.empresa SET estado = 'activa', nombre_fantasia = 'Otra SpA' WHERE id = %s", (EMPRESA_A,)
        ).rowcount
        == 1
    )
