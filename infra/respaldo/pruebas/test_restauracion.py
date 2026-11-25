"""Simulacro en un clúster aparte, restauración de verdad, comparación y pasos posteriores (06 RF-OPS-008 y RF-OPS-009)."""

import hashlib
import io
import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, BinaryIO, cast
from uuid import UUID

import psycopg
import pytest

import infra.respaldo.cluster_desechable as desechable
import infra.respaldo.restauracion as modulo
from infra.local.bd_local import ErrorBdLocal, binario_pg
from infra.respaldo import catalogo
from infra.respaldo.cluster_desechable import cluster_desechable, limpiar_restos
from infra.respaldo.pruebas.comun import (
    EMPRESA_A,
    EMPRESA_B,
    EMPRESAS,
    PRIVADA,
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
        modulo.restaurar(entorno, host, "local")
    externo = json.loads((carpeta / (nombre + SUFIJO_MANIFIESTO)).read_text(encoding="utf-8"))
    externo["sha256"] = hashlib.sha256(verdadero + b"x").hexdigest()
    (carpeta / (nombre + SUFIJO_MANIFIESTO)).write_text(json.dumps(externo), encoding="utf-8")
    with pytest.raises(ErrorRespaldo, match="registro independiente"):
        modulo.restaurar(entorno, host, "local")
    # Un respaldo viejo con el nombre de otro: el nombre va cifrado adentro.
    otro = "abasto_20990101T000000Z.dump.cifrado"
    (carpeta / otro).write_bytes(verdadero)
    externo |= {"archivo": otro, "sha256": hashlib.sha256(verdadero).hexdigest()}
    (carpeta / (otro + SUFIJO_MANIFIESTO)).write_text(json.dumps(externo), encoding="utf-8")
    with pytest.raises(ErrorRespaldo, match="dice ser otro archivo"):
        modulo.restaurar(entorno, host, "local", otro, sha256=externo["sha256"])


# -------------------------------------------------------------------------------------------------- restauración de verdad


@pytest.mark.criterio("RF-OPS-008.CA2", "RF-OPS-009.CA2")
def test_restauracion_de_verdad_sin_superusuario_y_con_rls(origen: BaseDePrueba, nueva_base: Callable[..., BaseDePrueba]) -> None:
    nombre, _ = respaldar(origen.entorno)
    huella = _huella(origen.entorno, nombre)
    nueva = nueva_base()
    entorno = nueva.entorno | {"RESPALDO_CLAVE_PRIVADA": PRIVADA}
    host = os.environ["BD_HOST"]
    with pytest.raises(ErrorRespaldo, match="--confirmar-host"):
        modulo.restaurar(entorno, "otro.servidor", "local", sha256=huella)
    with pytest.raises(ErrorRespaldo, match="abasto_migraciones"):
        modulo.restaurar(entorno | {"RESTAURACION_URL": nueva.url("postgres")}, host, "local", sha256=huella)
    with psycopg.connect(nueva.url("postgres")) as con, pytest.raises(ErrorRespaldo, match="superusuario"):
        modulo._exigir_base_restaurable(con, "marca")
    # Con otra clave no queda nada a medias y se puede reintentar.
    with pytest.raises(ErrorRespaldo, match="clave no corresponde"):
        modulo.restaurar(entorno | {"RESPALDO_CLAVE_PRIVADA": generar_claves()[1]}, host, "local", sha256=huella)
    resultado = modulo.restaurar(entorno, host, "local", sha256=huella)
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
            modulo.restaurar(base.entorno | {"RESPALDO_CLAVE_PRIVADA": PRIVADA}, host, "local", sha256=huella)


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
        modulo.restaurar(entorno, host, "local", sha256=huella)
    # Sin cerrar, los pasos posteriores no corren.
    with pytest.raises(ErrorRespaldo, match="no es una base recién restaurada"):
        modulo.despues_de_restaurar(entorno, host, "local", None)
    monkeypatch.setattr(modulo, "_cerrar", verdadero)
    # Si lo cargado no calza, el cierre no se confirma: ni quita la marca ni el permiso de paso.
    with psycopg.connect(nueva.url("postgres"), autocommit=True) as con:
        con.execute(
            "INSERT INTO better_auth.jwks (id, \"publicKey\", \"privateKey\", \"createdAt\") VALUES ('k', 'p', 'x', now())"
        )
    assert set(modulo.restaurar(entorno, host, "local", sha256=huella).diferencias) == {"better_auth.jwks"}
    with psycopg.connect(nueva.url("postgres"), autocommit=True) as con:
        assert con.execute("SELECT has_schema_privilege('abasto_puerta', 'app', 'CREATE')").fetchone() == (True,)
        con.execute("DELETE FROM better_auth.jwks")
    assert modulo.restaurar(entorno, host, "local", sha256=huella).aprobada
    with psycopg.connect(nueva.url("postgres"), autocommit=True) as con:
        assert con.execute("SELECT has_schema_privilege('abasto_puerta', 'app', 'CREATE')").fetchone() == (False,)
    # Otro respaldo no retoma una restauración ajena (ni una cerrada).
    with pytest.raises(ErrorRespaldo, match="base nueva"):
        modulo.restaurar(entorno, host, "local", sha256=huella)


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


U1, U2, U3 = (f"4d4d4d4d-0000-4000-8000-00000000000{n}" for n in (1, 2, 3))
VACIO: dict[str, list[str]] = {"usuarios": [], "empresas": [], "membresias": []}


@dataclass(frozen=True)
class Restaurada:
    """Un origen respaldado y su copia restaurada y cerrada de verdad."""

    origen: BaseDePrueba
    base: BaseDePrueba
    archivo: str
    usuarios: dict[str, UUID]
    membresia_u3: UUID


@pytest.fixture
def restaurada(origen: BaseDePrueba, nueva_base: Callable[..., BaseDePrueba]) -> Restaurada:
    """U1 es el único Administrador de B; U2, el de A; U3 compra en A. Los tres con sesión y un dispositivo conocido."""
    with psycopg.connect(origen.url("postgres"), autocommit=True) as con:
        for n, id_ in ((2, U2), (3, U3)):
            con.execute(
                'INSERT INTO better_auth."user" (id, name, email, "emailVerified") VALUES (%s, %s, %s, true)',
                (id_, f"Usuario 000{n}", correo_sintetico(n)),
            )
        usuarios: dict[str, UUID] = dict(con.execute("SELECT auth_user_id, id FROM abasto.usuario").fetchall())
        for id_, empresa, rol in (
            (U1, EMPRESA_B, "administrador"),
            (U2, EMPRESA_A, "administrador"),
            (U3, EMPRESA_A, "comprador"),
        ):
            con.execute(
                "INSERT INTO abasto.membresia (empresa_id, usuario_id, rol) VALUES (%s, %s, %s)", (empresa, usuarios[id_], rol)
            )
            con.execute(
                'INSERT INTO better_auth.session (id, "expiresAt", token, "updatedAt", "userId") '
                "VALUES (%s, now(), %s, now(), %s)",
                (id_, id_, id_),
            )
            con.execute("INSERT INTO abasto.dispositivo_conocido (usuario_id, huella) VALUES (%s, %s)", (usuarios[id_], "a" * 64))
        con.execute(
            "INSERT INTO better_auth.jwks (id, \"publicKey\", \"privateKey\", \"createdAt\") VALUES ('k', 'p', 'x', now())"
        )
        fila = con.execute("SELECT id FROM abasto.membresia WHERE usuario_id = %s", (usuarios[U3],)).fetchone()
        assert fila is not None
    nombre, _ = respaldar(origen.entorno)
    base = nueva_base()
    resultado = modulo.restaurar(
        base.entorno | {"RESPALDO_CLAVE_PRIVADA": PRIVADA},
        os.environ["BD_HOST"],
        "local",
        sha256=_huella(origen.entorno, nombre),
    )
    assert resultado.aprobada, resultado.diferencias
    return Restaurada(origen, base, nombre, usuarios, fila[0])


def _despues(base: BaseDePrueba, borrados: Path | None) -> dict[str, int]:
    return modulo.despues_de_restaurar(base.entorno, os.environ["BD_HOST"], "local", borrados)


def _archivo(tmp_path: Path, **listas: list[Any]) -> Path:
    ruta = tmp_path / "borrados.json"
    ruta.write_text(json.dumps(VACIO | {k: [str(x) for x in v] for k, v in listas.items()}), encoding="utf-8")
    return ruta


def _estado(base: BaseDePrueba) -> list[Any]:
    with psycopg.connect(base.url("postgres")) as con:
        return [
            con.execute("SELECT id, estado FROM abasto.empresa ORDER BY 1").fetchall(),
            con.execute("SELECT id, estado FROM abasto.membresia ORDER BY 1").fetchall(),
            con.execute("SELECT id, eliminado_en IS NULL FROM abasto.usuario ORDER BY 1").fetchall(),
            *(
                con.execute(cast(Any, f"SELECT count(*) FROM {t}")).fetchone()
                for t in ("better_auth.session", "better_auth.jwks", "better_auth.account", "abasto.dispositivo_conocido")
            ),
        ]


@pytest.mark.criterio("RF-OPS-009.CA2")
def test_los_pasos_posteriores_solo_corren_en_una_base_recien_restaurada(
    restaurada: Restaurada, nueva_base: Callable[..., BaseDePrueba], plantilla_migrada: str, tmp_path: Path
) -> None:
    # Una producción sana (migrada, sin la marca) no se toca: ni la de origen ni una recién migrada ni una vacía.
    for sana in (restaurada.origen, nueva_base(plantilla_migrada), nueva_base()):
        with pytest.raises(ErrorRespaldo, match="no es una base recién restaurada"):
            _despues(sana, None)
    antes = _estado(restaurada.origen)
    with pytest.raises(ErrorRespaldo, match="no es una base recién restaurada"):
        _despues(restaurada.origen, _archivo(tmp_path, empresas=[EMPRESA_B]))
    assert _estado(restaurada.origen) == antes
    # Una marca a medias (no en los cuatro esquemas) o de otra etapa tampoco sirve.
    with psycopg.connect(restaurada.base.url("postgres"), autocommit=True) as con:
        fila = con.execute("SELECT obj_description('app'::regnamespace, 'pg_namespace')").fetchone()
        assert fila is not None and fila[0].startswith("abasto: restaurada, pendiente de pasos")
        con.execute("COMMENT ON SCHEMA app IS NULL")
        with pytest.raises(ErrorRespaldo, match="no es una base recién restaurada"):
            _despues(restaurada.base, None)
        con.execute(cast(Any, f"COMMENT ON SCHEMA app IS '{fila[0]}'"))
    assert _despues(restaurada.base, None)["sesiones"] == 3  # noqa: PLR2004
    # Al terminar se quita la marca: no se puede volver a correr sobre la base ya en uso.
    with pytest.raises(ErrorRespaldo, match="no es una base recién restaurada"):
        _despues(restaurada.base, None)


@pytest.mark.criterio("RF-OPS-009.CA2")
def test_el_proyecto_y_el_servidor_se_confirman_a_mano(restaurada: Restaurada) -> None:
    host = os.environ["BD_HOST"]
    for servidor, proyecto in (("otro", "local"), (host, "otro"), (host, ""), (host, "LOCAL")):
        with pytest.raises(ErrorRespaldo, match="--confirmar-"):
            modulo.despues_de_restaurar(restaurada.base.entorno, servidor, proyecto, None)
    remota = "postgresql://abasto_migraciones.{}:c@aws-1-us-east-1.pooler.supabase.com:5432/postgres?sslmode=verify-full"
    raiz = {"PGSSLROOTCERT": __file__, "RESPALDO_CLAVE_PRIVADA": PRIVADA, "RESPALDO_DESTINO": "x"}
    servidor = "aws-1-us-east-1.pooler.supabase.com"
    entorno = raiz | {"RESTAURACION_URL": remota.format("proyectoviejo")}
    # El servidor del pooler es el mismo para todos los proyectos: solo el REF distingue el nuevo de producción.
    for accion in (
        lambda: modulo.restaurar(entorno, servidor, "proyectonuevo", sha256="a" * 64),
        lambda: modulo.despues_de_restaurar(entorno, servidor, "proyectonuevo", None),
    ):
        with pytest.raises(ErrorRespaldo, match="--confirmar-proyecto"):
            accion()
    sin_ref = raiz | {"RESTAURACION_URL": remota.replace(".{}", "")}
    with pytest.raises(ErrorRespaldo, match="--confirmar-proyecto"):
        modulo.despues_de_restaurar(sin_ref, servidor, "local", None)
    otro_rol = raiz | {"RESTAURACION_URL": remota.format("ref").replace("abasto_migraciones", "postgres")}
    with pytest.raises(ErrorRespaldo, match="abasto_migraciones"):
        modulo.despues_de_restaurar(otro_rol, servidor, "ref", None)


@pytest.mark.criterio("RF-OPS-009.CA2")
def test_los_pasos_posteriores_repiten_lo_borrado_despues_del_respaldo(restaurada: Restaurada, tmp_path: Path) -> None:
    """En la base vieja, después del respaldo: se pidió borrar B, se dio de baja U1 (su único Administrador) y se desactivó U3."""
    with psycopg.connect(restaurada.origen.url("postgres"), autocommit=True) as con:
        con.execute(
            "UPDATE abasto.empresa SET estado_antes_de_eliminar = estado, estado = 'por_eliminar', "
            "eliminacion_pedida_en = now(), eliminacion_pedida_por_tipo = 'administrador', "
            "eliminacion_programada_en = now() WHERE id = %s",
            (EMPRESA_B,),
        )
        con.execute(
            "UPDATE abasto.membresia SET estado = 'desactivada', desactivada_en = now() WHERE id = %s", (restaurada.membresia_u3,)
        )
        con.execute('DELETE FROM better_auth."user" WHERE id = %s', (U1,))
    datos = modulo.exportar_borrados(restaurada.origen.entorno, restaurada.archivo)
    u1 = restaurada.usuarios[U1]
    assert datos["usuarios"] == [str(u1)] and datos["empresas"] == [str(EMPRESA_B)]
    assert str(restaurada.membresia_u3) in datos["membresias"]
    ruta = _archivo(tmp_path, **datos)
    # U1 es el único Administrador de B: si se diera de baja antes que la empresa, todo se desharía.
    cuentas = _despues(restaurada.base, ruta)
    assert (cuentas["sesiones"], cuentas["dispositivos"], cuentas["usuarios"], cuentas["empresas"]) == (3, 3, 1, 1)
    with psycopg.connect(restaurada.base.url("postgres")) as con:
        assert con.execute("SELECT id FROM abasto.usuario WHERE eliminado_en IS NOT NULL").fetchall() == [(u1,)]
        assert dict(con.execute("SELECT id, estado FROM abasto.empresa").fetchall()) == {
            EMPRESA_A: "activa",
            EMPRESA_B: "por_eliminar",
        }
        assert con.execute("SELECT estado FROM abasto.membresia WHERE id = %s", (restaurada.membresia_u3,)).fetchone() == (
            "desactivada",
        )
        for tabla in ("better_auth.session", "better_auth.jwks", "better_auth.verification", "abasto.dispositivo_conocido"):
            assert con.execute(cast(Any, f"SELECT count(*) FROM {tabla}")).fetchone() == (0,)
        assert con.execute("SELECT obj_description('app'::regnamespace, 'pg_namespace')").fetchone() == (None,)
    assert modulo.exportar_borrados(restaurada.origen.entorno, "abasto_20990101T000000Z.dump.cifrado") == VACIO
    # Lo creado después del respaldo no está en la copia y no se lista.
    assert modulo.exportar_borrados(restaurada.origen.entorno, "abasto_20200101T000000Z.dump.cifrado") == VACIO
    with pytest.raises(ErrorRespaldo, match="--desde"):
        modulo.exportar_borrados(restaurada.origen.entorno, "cualquiera")


@pytest.mark.criterio("RF-OPS-009.CA2")
def test_un_pedido_que_no_calza_no_cambia_nada(restaurada: Restaurada, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    antes = _estado(restaurada.base)
    ajeno = UUID("9f9f9f9f-0000-4000-8000-000000000009")
    for grupo in VACIO:
        ruta = _archivo(tmp_path, **{"empresas": [EMPRESA_B], grupo: [ajeno]})
        with pytest.raises(ErrorRespaldo, match=f"{grupo}.*{ajeno}"):
            _despues(restaurada.base, ruta)
    malo = tmp_path / "malo.json"
    for texto in ("{}", "[]", "no es json", '{"usuarios": [], "empresas": []}', json.dumps(VACIO | {"usuarios": ["x"]})):
        malo.write_text(texto, encoding="utf-8")
        with pytest.raises(ErrorRespaldo, match="archivo de borrados"):
            _despues(restaurada.base, malo)
    # El único Administrador de una empresa que sigue: se dice cuál y no se cambia nada.
    with pytest.raises(ErrorRespaldo, match="Administrador") as error:
        _despues(restaurada.base, _archivo(tmp_path, usuarios=[restaurada.usuarios[U2]]))
    assert str(restaurada.usuarios[U2]) in str(error.value)
    # Si una baja no queda hecha (aunque la función no falle), se deshace todo.
    monkeypatch.setattr(modulo, "_DAR_DE_BAJA", "SELECT %s::uuid IS NOT NULL")
    with pytest.raises(ErrorRespaldo, match="no quedaron borrados"):
        _despues(restaurada.base, _archivo(tmp_path, empresas=[EMPRESA_B], usuarios=[restaurada.usuarios[U1]]))
    assert _estado(restaurada.base) == antes
    # La marca sigue: se corrige el archivo y se repite.
    monkeypatch.undo()
    assert _despues(restaurada.base, None)["sesiones"] == 3  # noqa: PLR2004


@pytest.mark.criterio("RF-OPS-009.CA2")
def test_el_respaldo_de_una_base_con_la_marca_se_restaura_igual(
    restaurada: Restaurada, nueva_base: Callable[..., BaseDePrueba], tmp_path: Path
) -> None:
    """`pg_dump` copia el comentario del esquema: no puede pisar la marca de la restauración nueva."""
    entorno = restaurada.base.entorno | {"RESPALDO_DESTINO": str(tmp_path / "segundo")}
    nombre, _ = respaldar(entorno)
    otra = nueva_base()
    destino = otra.entorno | {"RESPALDO_CLAVE_PRIVADA": PRIVADA, "RESPALDO_DESTINO": str(tmp_path / "segundo")}
    resultado = modulo.restaurar(destino, os.environ["BD_HOST"], "local", sha256=_huella(entorno, nombre))
    assert resultado.aprobada, resultado.diferencias
    assert _despues(otra, None)["sesiones"] == 3  # noqa: PLR2004


def test_despues_de_restaurar_exige_decir_que_paso_con_los_borrados() -> None:
    for falta in (["--confirmar-host", "x", "--confirmar-proyecto", "y"], ["--confirmar-host", "x", "--sin-borrados"]):
        with pytest.raises(SystemExit):
            principal(["despues-de-restaurar", *falta])
    with pytest.raises(SystemExit):
        principal(["restaurar", "--confirmar-host", "x"])


# ------------------------------------------------------------------------------------------------- borrado del clúster


def test_la_carpeta_del_simulacro_se_borra_aunque_no_se_pueda_detener(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    entorno = {"RESPALDO_SIMULACRO_CARPETA": str(tmp_path / "simulacros")}

    def sin_binario(*_a: Any) -> Path:
        raise ErrorBdLocal("no encuentro pg_ctl")

    def lento(*_a: Any) -> int:
        raise ErrorRespaldo("pg_ctl no terminó en 120 s")

    for nombre, falso in (("binario_pg", sin_binario), ("_correr", lento)):
        with monkeypatch.context() as parche:
            parche.setattr(desechable, nombre, falso)
            if nombre == "_correr":
                parche.setattr(desechable, "binario_pg", lambda *_a: Path("pg_ctl"))
            carpetas = [tmp_path / "simulacros" / f"simulacro-{n}" for n in "ab"]
            for carpeta in carpetas:
                (carpeta / "datos").mkdir(parents=True)
                (carpeta / "datos" / "PG_VERSION").write_text("17", encoding="utf-8")
            # Todas se intentan, se borran y el error dice cuáles no se pudieron detener.
            with pytest.raises(ErrorRespaldo) as error:
                limpiar_restos(entorno)
            assert all(str(c) in str(error.value) and not c.exists() for c in carpetas)
    # Si ni siquiera se puede borrar, también dice la ruta.
    carpeta = tmp_path / "simulacros" / "simulacro-c"
    carpeta.mkdir()
    monkeypatch.setattr(desechable, "INTENTOS_DE_BORRADO", 1)
    monkeypatch.setattr("infra.respaldo.cluster_desechable.shutil.rmtree", lambda *_a, **_k: None)
    with pytest.raises(ErrorRespaldo, match="NO se pudo borrar") as error:
        limpiar_restos(entorno)
    assert str(carpeta) in str(error.value)
