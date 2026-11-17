"""Tablas de solo inserción: ni los roles en ejecución ni el dueño las cambian (07 RF-BD-020; 06 RF-SEG-023.CA3)."""

import psycopg
import pytest
from catalogo_bd import TABLAS_SOLO_INSERCION, Hallazgo, tablas_solo_insercion_sin_disparador

TABLAS = ("auditoria", "plan", "configuracion_plataforma")
COLUMNA = {"auditoria": "accion", "plan": "nombre", "configuracion_plataforma": "motivo"}


def _es_solo_insercion(error: pytest.ExceptionInfo[psycopg.Error]) -> bool:
    return (error.value.sqlstate, error.value.diag.message_primary) == ("P0001", "TABLA_SOLO_INSERCION")


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-020.CA1", "RF-SEG-023.CA3")
@pytest.mark.parametrize("tabla", TABLAS)
@pytest.mark.parametrize("rol", ["abasto_api", "abasto_worker"])
def test_roles_en_ejecucion_sin_update_ni_delete(conexion_migrada, rol: str, tabla: str) -> None:
    fila = conexion_migrada.execute(
        "SELECT has_table_privilege(%(r)s, %(t)s, 'UPDATE'), has_table_privilege(%(r)s, %(t)s, 'DELETE'), "
        "has_table_privilege(%(r)s, %(t)s, 'TRUNCATE')",
        {"r": rol, "t": f"abasto.{tabla}"},
    ).fetchone()
    assert fila == (False, False, False)


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-023.CA3")
@pytest.mark.parametrize("rol", ["abasto_api", "abasto_worker"])
def test_auditoria_solo_lectura_e_insercion(conexion_migrada, rol: str) -> None:
    privilegios = {
        p
        for p in ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER")
        if conexion_migrada.execute("SELECT has_table_privilege(%s, 'abasto.auditoria', %s)", (rol, p)).fetchone()[0]
    }
    assert privilegios == {"SELECT", "INSERT"}


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-020.CA1", "RF-BD-020.CA4", "RF-SEG-023.CA3")
@pytest.mark.parametrize("como", ["abasto_migraciones", "postgres"])
@pytest.mark.parametrize("tabla", TABLAS)
@pytest.mark.parametrize("sentencia", ["UPDATE abasto.{t} SET {c} = {c}", "DELETE FROM abasto.{t}"])
def test_update_y_delete_rechazados_incluso_al_dueno(conexion_como, una_fila_de_auditoria, como, tabla, sentencia) -> None:
    con = conexion_como(como)
    antes = con.execute(f"SELECT count(*) FROM abasto.{tabla}").fetchone()[0]
    with pytest.raises(psycopg.errors.RaiseException) as error:
        con.execute(sentencia.format(t=tabla, c=COLUMNA[tabla]))
    assert _es_solo_insercion(error)
    assert con.execute(f"SELECT count(*) FROM abasto.{tabla}").fetchone()[0] == antes > 0


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-020.CA1")
@pytest.mark.parametrize("tabla", ["auditoria", "configuracion_plataforma"])
def test_truncate_rechazado_al_dueno(conexion_como, una_fila_de_auditoria, tabla: str) -> None:
    con = conexion_como("abasto_migraciones")
    con.execute("SET ROLE abasto_owner")
    with pytest.raises(psycopg.errors.RaiseException) as error:
        con.execute(f"TRUNCATE abasto.{tabla}")
    assert _es_solo_insercion(error)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-020.CA5")
def test_delete_permitido_solo_a_abasto_puerta(conexion_desechable, una_fila_de_auditoria) -> None:
    conexion_desechable.execute("GRANT SELECT, UPDATE, DELETE ON abasto.auditoria TO abasto_puerta")
    conexion_desechable.execute("SET ROLE abasto_puerta")
    with pytest.raises(psycopg.errors.RaiseException) as error:
        conexion_desechable.execute("UPDATE abasto.auditoria SET accion = accion")
    assert _es_solo_insercion(error)
    assert conexion_desechable.execute("DELETE FROM abasto.auditoria WHERE id = %s", (una_fila_de_auditoria,)).rowcount == 1
    conexion_desechable.execute("RESET ROLE")


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-020.CA1")
def test_tablas_solo_insercion_con_disparador(conexion_migrada) -> None:
    assert tablas_solo_insercion_sin_disparador(conexion_migrada, TABLAS_SOLO_INSERCION) == []


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-BD-020.CA1")
def test_tablas_solo_insercion_sin_disparador_detecta_tabla(conexion_desechable) -> None:
    conexion_desechable.execute("DROP TABLE abasto.consumo_ia CASCADE")  # la real ya tiene sus disparadores
    conexion_desechable.execute("CREATE TABLE abasto.consumo_ia (id uuid PRIMARY KEY)")
    assert tablas_solo_insercion_sin_disparador(conexion_desechable, TABLAS_SOLO_INSERCION) == [
        Hallazgo("solo_insercion_sin_disparador", "abasto.consumo_ia", "falta consumo_ia_prohibir_cambio"),
        Hallazgo("solo_insercion_sin_disparador", "abasto.consumo_ia", "falta consumo_ia_prohibir_vaciado"),
    ]


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-020.CA2", "RF-BD-020.CA3")
def test_version_vigente_por_vigente_desde(conexion_desechable) -> None:
    conexion_desechable.execute(
        "INSERT INTO abasto.configuracion_plataforma (clave, valor, vigente_desde, motivo) VALUES "
        "('api_pagina_max', '400', now() - interval '1 hour', 'Prueba: versión pasada'), "
        "('api_pagina_max', '300', now() + interval '1 day', 'Prueba: versión futura')"
    )
    assert conexion_desechable.execute(
        "SELECT app.configuracion_vigente('api_pagina_max'), app.configuracion_vigente('no_existe')"
    ).fetchone() == (400, None)
    conexion_desechable.execute(
        "INSERT INTO abasto.plan (codigo, nombre, limite_sucursales, limite_usuarios, limite_productos, ia_tope_mensual_usd, "
        "red_multisucursal, abastin_permanente, conectores, canales_mensajeria, cobro_en_linea, onboarding_conversacional, "
        "precio_mensual_clp, vigente_desde, motivo) SELECT codigo, nombre, limite_sucursales, 3, limite_productos, "
        "ia_tope_mensual_usd, red_multisucursal, abastin_permanente, conectores, canales_mensajeria, cobro_en_linea, "
        "onboarding_conversacional, precio_mensual_clp, now() - interval '1 hour', 'Prueba: versión nueva' "
        "FROM app.plan_vigente('gratis')"
    )
    assert conexion_desechable.execute("SELECT codigo, limite_usuarios FROM app.plan_vigente('gratis')").fetchall() == [
        ("gratis", 3)
    ]
    assert conexion_desechable.execute("SELECT count(*) FROM app.plan_vigente('otro')").fetchone() == (0,)
