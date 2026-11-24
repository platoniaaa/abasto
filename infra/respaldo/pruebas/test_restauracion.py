"""Simulacro en un clúster aparte, restauración de verdad, comparación y pasos posteriores (06 RF-OPS-008 y RF-OPS-009)."""

import hashlib
import io
import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any, BinaryIO, cast

import psycopg
import pytest

import infra.respaldo.restauracion as modulo
from infra.local.bd_local import ErrorBdLocal, binario_pg
from infra.respaldo import catalogo
from infra.respaldo.cluster_desechable import cluster_desechable, limpiar_restos
from infra.respaldo.pruebas.comun import (
    EMPRESA_A,
    EMPRESA_B,
    EMPRESAS,
    PRIVADA,
    USUARIO_AUTH,
    BaseDePrueba,
    empresas_que_ve_la_api,
)
from infra.respaldo.respaldo import (
    SUFIJO_MANIFIESTO,
    ErrorRespaldo,
    SeparadorDeManifiesto,
    descifrar,
    generar_claves,
    principal,
    respaldar,
    respaldar_y_registrar,
)
from infra.seeds.sinteticos import correo_sintetico

pytestmark = pytest.mark.bd


def _sin_cluster_local() -> str | None:
    """El simulacro necesita un PostgreSQL 17 completo (initdb). El runner de CI solo tiene el servicio y los clientes: ahí la
    restauración se prueba con `restaurar`, sin superusuario, en el mismo servicio."""
    try:
        binario_pg("initdb", os.environ)
        binario_pg("pg_ctl", os.environ)
    except ErrorBdLocal as error:
        return str(error)
    return "el initdb del runner no es el 17" if os.environ.get("CI") else None


con_cluster_local = pytest.mark.skipif(_sin_cluster_local() is not None, reason=str(_sin_cluster_local()))


def _huella(entorno: dict[str, str], nombre: str) -> str:
    return hashlib.sha256((Path(entorno["RESPALDO_DESTINO"]) / nombre).read_bytes()).hexdigest()


def _simular(entorno: dict[str, str], **opciones: Any) -> modulo.Restauracion:
    return modulo.probar_restauracion(entorno | {"RESPALDO_CLAVE_PRIVADA": PRIVADA}, **({"acepta_copia_local": True} | opciones))


def _restos(entorno: dict[str, str]) -> list[Path]:
    carpeta = Path(entorno["RESPALDO_SIMULACRO_CARPETA"])
    return list(carpeta.iterdir()) if carpeta.is_dir() else []


# ------------------------------------------------------------------------------------------------------- lo que se sube


@pytest.mark.criterio("RF-OPS-007.CA2", "RF-OPS-007.CA5")
def test_los_conteos_y_el_catalogo_van_dentro_de_lo_cifrado(origen: BaseDePrueba) -> None:
    nombre, tamano = respaldar(origen.entorno)
    carpeta = Path(origen.entorno["RESPALDO_DESTINO"])
    assert sorted(p.name for p in carpeta.iterdir()) == [nombre, nombre + SUFIJO_MANIFIESTO]
    externo = json.loads((carpeta / (nombre + SUFIJO_MANIFIESTO)).read_text(encoding="utf-8"))
    assert set(externo) == {"archivo", "sha256", "bytes", "segundos"} and externo["bytes"] == tamano
    crudo = (carpeta / nombre).read_bytes()
    for texto in (*EMPRESAS.values(), correo_sintetico(1), "PGDMP", "abasto.empresa", "alembic_version"):
        assert texto.encode() not in crudo
    volcado = io.BytesIO()
    separador = SeparadorDeManifiesto(volcado)
    descifrar(io.BytesIO(crudo), cast(BinaryIO, separador), PRIVADA)
    assert volcado.getvalue().startswith(b"PGDMP")
    assert separador.manifiesto["archivo"] == nombre and separador.manifiesto["filas"]["abasto.empresa"] == len(EMPRESAS)
    assert separador.manifiesto["filas"]["better_auth.user"] == 1


@pytest.mark.criterio("RF-OPS-007.CA2")
@pytest.mark.parametrize(
    ("orden", "nombrado"),
    [
        ("CREATE SCHEMA otro", "otro"),
        ("CREATE TABLE public.suelta (id int)", "public"),
        ("CREATE SEQUENCE public.suelta_seq", "public"),
    ],
)
def test_un_esquema_que_no_se_copia_hace_fallar_el_respaldo(origen: BaseDePrueba, orden: str, nombrado: str) -> None:
    with psycopg.connect(origen.url("postgres"), autocommit=True) as con:
        con.execute(cast(Any, orden))
    with pytest.raises(ErrorRespaldo, match=f"no copia \\({nombrado}\\)"):
        respaldar(origen.entorno)
    assert not Path(origen.entorno["RESPALDO_DESTINO"]).exists()


@pytest.mark.criterio("RF-OPS-007.CA2")
def test_si_pg_dump_falla_o_la_base_esta_vacia_no_queda_respaldo(
    origen: BaseDePrueba, nueva_base: Callable[..., BaseDePrueba], monkeypatch: pytest.MonkeyPatch
) -> None:
    import infra.respaldo.respaldo as respaldo  # noqa: PLC0415

    with pytest.raises(ErrorRespaldo, match="vacío"):
        respaldar(nueva_base().entorno)
    # `pg_restore` no conoce las opciones de `pg_dump` y termina con error.
    verdadero = respaldo.binario
    monkeypatch.setattr(respaldo, "binario", lambda _nombre, entorno: verdadero("pg_restore", entorno))
    with pytest.raises(ErrorRespaldo, match="pg_dump terminó"):
        respaldar(origen.entorno)
    assert not Path(origen.entorno["RESPALDO_DESTINO"]).exists()


# ------------------------------------------------------------------------------------------------------------ simulacro


@con_cluster_local
@pytest.mark.criterio("RF-OPS-008.CA2", "RF-OPS-008.CA4")
def test_el_simulacro_corre_en_un_cluster_aparte_y_lo_borra(
    origen: BaseDePrueba, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    entorno = origen.entorno
    with psycopg.connect(os.environ["BD_ADMIN_URL"]) as con:
        bases = con.execute("SELECT datname FROM pg_database ORDER BY 1").fetchall()
    respaldar_y_registrar(entorno)
    nombre = next(p.name for p in Path(entorno["RESPALDO_DESTINO"]).glob("*.cifrado"))
    usados: list[int] = []
    verdadero = modulo.restaurar_en

    def espiar(url: str, *resto: Any) -> Any:
        with psycopg.connect(url) as con:
            fila = con.execute(
                "SELECT current_user, rolsuper, current_setting('port')::int, current_setting('log_statement') "
                "FROM pg_roles WHERE rolname = current_user"
            ).fetchone()
        assert fila is not None and fila[:2] == ("abasto_migraciones", False) and fila[3] == "none"
        usados.append(fila[2])
        return verdadero(url, *resto)

    monkeypatch.setattr(modulo, "restaurar_en", espiar)
    # La huella sale de respaldo_ejecucion (BD_RESPALDO_URL).
    resultado = _simular(entorno)
    assert resultado.aprobada, resultado.diferencias
    assert resultado.archivo == nombre and resultado.tablas_abasto > 20
    assert usados and usados[0] != int(os.environ["BD_PUERTO"])
    assert _restos(entorno) == []
    # Por la línea de comandos, con la huella a mano.
    for variable in ("RESPALDO_DESTINO", "RESPALDO_SIMULACRO_CARPETA"):
        monkeypatch.setenv(variable, entorno[variable])
    monkeypatch.setenv("RESPALDO_CLAVE_PRIVADA", PRIVADA)
    monkeypatch.delenv("BD_RESPALDO_URL", raising=False)
    orden = ["probar-restauracion", "--acepto-copia-local", "--sha256", _huella(entorno, nombre)]
    assert principal(orden) == 0
    salida = capsys.readouterr()
    assert salida.out.startswith(f"Simulacro APROBADO: {nombre}") and PRIVADA not in salida.out + salida.err
    assert _restos(entorno) == []
    with psycopg.connect(os.environ["BD_ADMIN_URL"]) as con:
        assert con.execute("SELECT datname FROM pg_database ORDER BY 1").fetchall() == bases


@con_cluster_local
@pytest.mark.criterio("RF-OPS-008.CA4")
def test_el_cluster_del_simulacro_se_borra_aunque_falle(origen: BaseDePrueba, monkeypatch: pytest.MonkeyPatch) -> None:
    entorno = origen.entorno
    nombre, _ = respaldar(entorno)
    huella = _huella(entorno, nombre)
    with pytest.raises(ErrorRespaldo, match="clave no corresponde"):
        modulo.probar_restauracion(
            entorno | {"RESPALDO_CLAVE_PRIVADA": generar_claves()[1]}, sha256=huella, acepta_copia_local=True
        )
    assert _restos(entorno) == []

    def cortar(*_a: Any) -> Any:
        raise KeyboardInterrupt

    monkeypatch.setattr(modulo, "restaurar_en", cortar)
    with pytest.raises(KeyboardInterrupt):
        _simular(entorno, sha256=huella)
    assert _restos(entorno) == []


@con_cluster_local
@pytest.mark.criterio("RF-OPS-008.CA4")
def test_los_restos_de_un_simulacro_cortado_se_borran(tmp_path: Path) -> None:
    entorno = dict(os.environ) | {"RESPALDO_SIMULACRO_CARPETA": str(tmp_path / "simulacros")}
    contexto = cluster_desechable(entorno)
    cluster = contexto.__enter__()  # nunca se cierra: como si se hubiera cortado la luz con el servidor corriendo
    assert psycopg.connect(cluster.url("abasto_migraciones")).closed == 0
    assert limpiar_restos(entorno) == 1
    assert _restos(entorno) == []
    with pytest.raises(psycopg.OperationalError):
        psycopg.connect(cluster.url("abasto_migraciones"), connect_timeout=5)
    contexto.gen.close()


@pytest.mark.criterio("RF-OPS-008.CA2")
def test_el_simulacro_exige_aceptar_la_copia_local_y_una_huella_independiente(origen: BaseDePrueba) -> None:
    entorno = origen.entorno | {"RESPALDO_CLAVE_PRIVADA": PRIVADA}
    nombre, _ = respaldar(entorno)
    with pytest.raises(ErrorRespaldo, match="--acepto-copia-local"):
        modulo.probar_restauracion(entorno)
    with pytest.raises(ErrorRespaldo, match="RESPALDO_CLAVE_PRIVADA"):
        modulo.probar_restauracion(origen.entorno, acepta_copia_local=True)
    sin_registro = {k: v for k, v in entorno.items() if k != "BD_RESPALDO_URL"}
    with pytest.raises(ErrorRespaldo, match="huella independiente"):
        _simular(sin_registro)
    with pytest.raises(ErrorRespaldo, match="64 dígitos"):
        _simular(sin_registro, sha256="abc")
    # Se respaldó pero no se registró: no hay con qué comparar.
    with pytest.raises(ErrorRespaldo, match="huella única"):
        _simular(entorno)
    assert nombre and _restos(entorno) == []


@pytest.mark.criterio("RF-OPS-007.CA5", "RF-OPS-008.CA2")
def test_un_artefacto_cambiado_con_su_manifiesto_no_se_restaura(
    origen: BaseDePrueba, nueva_base: Callable[..., BaseDePrueba]
) -> None:
    respaldar_y_registrar(origen.entorno)
    carpeta = Path(origen.entorno["RESPALDO_DESTINO"])
    nombre = next(p.name for p in carpeta.glob("*.cifrado"))
    verdadero = (carpeta / nombre).read_bytes()
    entorno = nueva_base().entorno | {"RESPALDO_CLAVE_PRIVADA": PRIVADA, "BD_RESPALDO_URL": origen.entorno["BD_RESPALDO_URL"]}
    host = os.environ["BD_HOST"]
    # Quien cambia el archivo cambia también el manifiesto de al lado: solo lo delata el registro de la base.
    (carpeta / nombre).write_bytes(verdadero + b"x")
    with pytest.raises(ErrorRespaldo, match="no coincide con su manifiesto"):
        modulo.restaurar(entorno, host)
    externo = json.loads((carpeta / (nombre + SUFIJO_MANIFIESTO)).read_text(encoding="utf-8"))
    externo["sha256"] = hashlib.sha256(verdadero + b"x").hexdigest()
    (carpeta / (nombre + SUFIJO_MANIFIESTO)).write_text(json.dumps(externo), encoding="utf-8")
    with pytest.raises(ErrorRespaldo, match="registro independiente"):
        modulo.restaurar(entorno, host)
    # Un respaldo viejo con el nombre de otro: el nombre va cifrado adentro.
    otro = "abasto_20990101T000000Z.dump.cifrado"
    (carpeta / otro).write_bytes(verdadero)
    externo |= {"archivo": otro, "sha256": hashlib.sha256(verdadero).hexdigest()}
    (carpeta / (otro + SUFIJO_MANIFIESTO)).write_text(json.dumps(externo), encoding="utf-8")
    with pytest.raises(ErrorRespaldo, match="dice ser otro archivo"):
        modulo.restaurar(entorno, host, otro, sha256=externo["sha256"])


# -------------------------------------------------------------------------------------------------- restauración de verdad


@pytest.mark.criterio("RF-OPS-008.CA2", "RF-OPS-009.CA2")
def test_restauracion_de_verdad_sin_superusuario_y_con_rls(origen: BaseDePrueba, nueva_base: Callable[..., BaseDePrueba]) -> None:
    nombre, _ = respaldar(origen.entorno)
    huella = _huella(origen.entorno, nombre)
    nueva = nueva_base()
    entorno = nueva.entorno | {"RESPALDO_CLAVE_PRIVADA": PRIVADA}
    host = os.environ["BD_HOST"]
    with pytest.raises(ErrorRespaldo, match="--confirmar-host"):
        modulo.restaurar(entorno, "otro.servidor", sha256=huella)
    with pytest.raises(ErrorRespaldo, match="superusuario"):
        modulo.restaurar(entorno | {"RESTAURACION_URL": nueva.url("postgres")}, host, sha256=huella)
    # Con otra clave no queda nada a medias y se puede reintentar.
    with pytest.raises(ErrorRespaldo, match="clave no corresponde"):
        modulo.restaurar(entorno | {"RESPALDO_CLAVE_PRIVADA": generar_claves()[1]}, host, sha256=huella)
    resultado = modulo.restaurar(entorno, host, sha256=huella)
    assert resultado.aprobada, resultado.diferencias
    for base in (origen, nueva):
        assert empresas_que_ve_la_api(base, None) == []
        for id_ in EMPRESAS:
            assert empresas_que_ve_la_api(base, id_) == [id_]
    with psycopg.connect(nueva.url("postgres")) as con:
        assert dict(con.execute("SELECT id, nombre_fantasia FROM abasto.empresa").fetchall()) == EMPRESAS
        assert con.execute("SELECT has_schema_privilege('abasto_puerta', 'app', 'CREATE')").fetchone() == (False,)
        # Los privilegios por defecto globales no los copia pg_dump: sin ellos, una función nueva nacería abierta a PUBLIC.
        con.execute("SET ROLE abasto_owner; CREATE FUNCTION app.nueva() RETURNS int LANGUAGE sql AS 'SELECT 1'")
        assert con.execute("SELECT has_function_privilege('abasto_respaldo', 'app.nueva()', 'EXECUTE')").fetchone() == (False,)
    # Una base que ya tiene Abasto no se toca: ni la recién restaurada ni la de origen.
    for base in (nueva, origen):
        with pytest.raises(ErrorRespaldo, match="base nueva"):
            modulo.restaurar(base.entorno | {"RESPALDO_CLAVE_PRIVADA": PRIVADA}, host, sha256=huella)


@pytest.mark.criterio("RF-OPS-009.CA2")
def test_una_restauracion_cortada_antes_del_cierre_se_retoma(
    origen: BaseDePrueba, nueva_base: Callable[..., BaseDePrueba], monkeypatch: pytest.MonkeyPatch
) -> None:
    nombre, _ = respaldar(origen.entorno)
    huella = _huella(origen.entorno, nombre)
    nueva = nueva_base()
    entorno = nueva.entorno | {"RESPALDO_CLAVE_PRIVADA": PRIVADA}
    host = os.environ["BD_HOST"]
    verdadero = modulo._cerrar

    def cortar(*_a: Any) -> Any:
        raise psycopg.OperationalError("se cortó la conexión")

    monkeypatch.setattr(modulo, "_cerrar", cortar)
    with pytest.raises(psycopg.OperationalError):
        modulo.restaurar(entorno, host, sha256=huella)
    # Sin cerrar, los pasos posteriores no corren.
    with pytest.raises(ErrorRespaldo, match="no está cerrada"):
        modulo.despues_de_restaurar(entorno, host, None)
    monkeypatch.setattr(modulo, "_cerrar", verdadero)
    # Si lo cargado no calza, el cierre no se confirma: ni quita la marca ni el permiso de paso.
    with psycopg.connect(nueva.url("postgres"), autocommit=True) as con:
        con.execute(
            "INSERT INTO better_auth.jwks (id, \"publicKey\", \"privateKey\", \"createdAt\") VALUES ('k', 'p', 'x', now())"
        )
    assert set(modulo.restaurar(entorno, host, sha256=huella).diferencias) == {"better_auth.jwks"}
    with psycopg.connect(nueva.url("postgres"), autocommit=True) as con:
        assert con.execute("SELECT has_schema_privilege('abasto_puerta', 'app', 'CREATE')").fetchone() == (True,)
        con.execute("DELETE FROM better_auth.jwks")
    assert modulo.restaurar(entorno, host, sha256=huella).aprobada
    with psycopg.connect(nueva.url("postgres"), autocommit=True) as con:
        assert con.execute("SELECT has_schema_privilege('abasto_puerta', 'app', 'CREATE')").fetchone() == (False,)
    # Otro respaldo no retoma una restauración ajena (ni una cerrada).
    with pytest.raises(ErrorRespaldo, match="base nueva"):
        modulo.restaurar(entorno, host, sha256=huella)


@pytest.mark.criterio("RF-OPS-008.CA2")
@pytest.mark.parametrize(
    ("cambio", "grupo"),
    [
        ("ALTER TABLE abasto.empresa NO FORCE ROW LEVEL SECURITY", "tabla abasto.empresa"),
        ("ALTER TABLE abasto.empresa ADD COLUMN extra int", "tabla abasto.empresa"),
        ("GRANT DELETE ON abasto.empresa TO abasto_api", "tabla abasto.empresa"),
        ("CREATE POLICY extra ON abasto.empresa USING (true)", "tabla abasto.empresa"),
        ("CREATE RULE extra AS ON DELETE TO abasto.plan DO INSTEAD NOTHING", "regla "),
        ("DROP INDEX abasto.ix_empresa_estado", "indice "),
        ("ALTER TABLE abasto.empresa DROP CONSTRAINT ck_empresa_rubro_valido", "restriccion "),
        ("ALTER TABLE abasto.empresa DISABLE TRIGGER empresa_validar_transicion", "disparador "),
        ("CREATE VIEW abasto.v_extra AS SELECT 1 AS uno", "vista "),
        ("CREATE SEQUENCE abasto.s_extra", "secuencia "),
        ("SELECT setval('procrastinate.procrastinate_jobs_id_seq', 1, false)", "secuencia procrastinate"),
        ("ALTER FUNCTION app.es_super_admin(uuid) SECURITY INVOKER", "funcion "),
        ("CREATE TYPE abasto.t_extra AS ENUM ('a')", "tipo "),
        ("GRANT CREATE ON SCHEMA app TO abasto_api", "esquema app"),
        ("ALTER DEFAULT PRIVILEGES FOR ROLE abasto_owner GRANT EXECUTE ON FUNCTIONS TO PUBLIC", "por_defecto abasto_owner"),
        ("ALTER DEFAULT PRIVILEGES FOR ROLE abasto_owner IN SCHEMA abasto GRANT SELECT ON TABLES TO abasto_api", "por_defecto"),
        ("DELETE FROM abasto.empresa", "abasto.empresa"),
        ("UPDATE abasto.alembic_version SET version_num = 'otra'", "revision"),
    ],
)
def test_la_comparacion_ve_cada_clase_de_cambio(
    nueva_base: Callable[..., BaseDePrueba], plantilla_migrada: str, cambio: str, grupo: str
) -> None:
    base = nueva_base(plantilla_migrada)
    with psycopg.connect(base.url("postgres"), autocommit=True) as con:
        con.execute("INSERT INTO abasto.empresa (nombre_fantasia) VALUES ('Uno SpA')")
        con.execute("SELECT setval('procrastinate.procrastinate_jobs_id_seq', 7)")
    with psycopg.connect(base.url("postgres")) as con:
        antes = catalogo.leer(con)
        con.rollback()
        assert catalogo.diferencias(antes, catalogo.leer(con)) == {}
        con.rollback()
        con.execute(cast(Any, cambio))
        hallazgos = catalogo.diferencias(antes, catalogo.leer(con))
        con.rollback()
    assert any(h.startswith(grupo) for h in hallazgos), hallazgos
    # Una secuencia que avanzó entre el manifiesto y el volcado no es una diferencia.
    adelantada = antes | {"secuencias": {k: v + 1 for k, v in antes["secuencias"].items()}}
    assert catalogo.diferencias(antes, adelantada) == {}
    assert set(catalogo.diferencias({}, antes)) >= {"filas", "catalogo", "secuencias"}


# ----------------------------------------------------------------------------------------------------- después de restaurar


@pytest.mark.criterio("RF-OPS-009.CA2")
def test_despues_de_restaurar_cierra_sesiones_y_repite_los_borrados(origen: BaseDePrueba, tmp_path: Path) -> None:
    host = os.environ["BD_HOST"]
    with psycopg.connect(origen.url("postgres"), autocommit=True) as con:
        con.execute(
            'INSERT INTO better_auth.session (id, "expiresAt", token, "updatedAt", "userId") VALUES (%s, now(), %s, now(), %s)',
            ("s1", "t1", USUARIO_AUTH),
        )
        con.execute(
            "INSERT INTO better_auth.jwks (id, \"publicKey\", \"privateKey\", \"createdAt\") VALUES ('k', 'p', 'x', now())"
        )
        usuario = con.execute("SELECT id FROM abasto.usuario").fetchone()
        assert usuario is not None
        borrados = tmp_path / "borrados.json"
        borrados.write_text(json.dumps({"usuarios": [str(usuario[0])], "empresas": [str(EMPRESA_B)]}), encoding="utf-8")
        with pytest.raises(ErrorRespaldo, match="--confirmar-host"):
            modulo.despues_de_restaurar(origen.entorno, "otro", borrados)
        malo = tmp_path / "malo.json"
        for texto in ("{}", "[]", "no es json", '{"usuarios": ["x"], "empresas": []}'):
            malo.write_text(texto, encoding="utf-8")
            with pytest.raises(ErrorRespaldo, match="archivo de borrados"):
                modulo.despues_de_restaurar(origen.entorno, host, malo)
        assert con.execute("SELECT count(*) FROM better_auth.session").fetchone() == (1,)
        assert modulo.despues_de_restaurar(origen.entorno, host, borrados) == {"sesiones": 1, "usuarios": 1, "empresas": 1}
        for tabla in ("session", "jwks", "verification", '"user"'):
            assert con.execute(cast(Any, f"SELECT count(*) FROM better_auth.{tabla}")).fetchone() == (0,)
        assert con.execute("SELECT eliminado_en IS NOT NULL FROM abasto.usuario").fetchall() == [(True,)]
        assert dict(con.execute("SELECT id, estado FROM abasto.empresa").fetchall()) == {
            EMPRESA_A: "activa",
            EMPRESA_B: "por_eliminar",
        }
        # Se puede repetir, y la lista también sale de la base vieja si todavía responde.
        assert modulo.despues_de_restaurar(origen.entorno, host, borrados) == {"sesiones": 0, "usuarios": 0, "empresas": 0}
    assert modulo.exportar_borrados(origen.entorno, "abasto_20200101T000000Z.dump.cifrado") == {
        "usuarios": [str(usuario[0])],
        "empresas": [str(EMPRESA_B)],
    }
    assert modulo.exportar_borrados(origen.entorno, "abasto_20990101T000000Z.dump.cifrado") == {"usuarios": [], "empresas": []}
    with pytest.raises(ErrorRespaldo, match="--desde"):
        modulo.exportar_borrados(origen.entorno, "cualquiera")


def test_despues_de_restaurar_exige_decir_que_paso_con_los_borrados() -> None:
    with pytest.raises(SystemExit):
        principal(["despues-de-restaurar", "--confirmar-host", "x"])
