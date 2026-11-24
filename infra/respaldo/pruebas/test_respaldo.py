"""Respaldo cifrado con clave pública y simulacro de restauración (B10; 06 RF-OPS-007 y RF-OPS-008).

Las pruebas con base crean una desechable, migrada y con dos empresas sintéticas, la respaldan, la cifran, la descifran y la
restauran en otra del mismo clúster. En CI corren en el job `migraciones`, con los binarios 17 de `infra/respaldo/pg_docker`.
"""

import hashlib
import io
import json
import os
import secrets
import shutil
import tarfile
import tomllib
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import psycopg
import pytest
from psycopg import sql

from infra.local.bd_local import aplicar_migraciones, borrar_base, carpeta_binarios_pg, crear_base, url_de_rol
from infra.pruebas_comunes import saltar_salvo_en_ci
from infra.respaldo.respaldo import (
    SUFIJO_MANIFIESTO,
    TAMANO_TROZO,
    ErrorRespaldo,
    cifrar,
    comprobar_entorno,
    descifrar,
    entorno_pg,
    generar_claves,
    principal,
    probar_restauracion,
    registrar_ejecucion,
    registrar_exito,
    registrar_falla,
    respaldar,
    respaldar_archivos,
    respaldar_y_registrar,
    restaurar,
    url_segura,
)
from infra.rutas import RAIZ_REPO
from infra.seeds.sinteticos import correo_sintetico

PUBLICA, PRIVADA = generar_claves()


def _ida_y_vuelta(datos: bytes, privada: str = PRIVADA) -> bytes:
    cifrado = io.BytesIO()
    cifrar(io.BytesIO(datos), cifrado, PUBLICA)
    salida = io.BytesIO()
    descifrar(io.BytesIO(cifrado.getvalue()), salida, privada)
    return salida.getvalue()


@pytest.mark.criterio("RF-OPS-007.CA2")
def test_cifrado_ida_y_vuelta() -> None:
    for datos in (b"", b"hola", secrets.token_bytes(TAMANO_TROZO * 2 + 7)):
        assert _ida_y_vuelta(datos) == datos


@pytest.mark.criterio("RF-OPS-007.CA5")
def test_solo_la_privada_descifra_y_se_detecta_corte_o_alteracion() -> None:
    datos = secrets.token_bytes(TAMANO_TROZO + 10)
    cifrado = io.BytesIO()
    cifrar(io.BytesIO(datos), cifrado, PUBLICA)
    crudo = cifrado.getvalue()
    with pytest.raises(ErrorRespaldo):
        _ida_y_vuelta(datos, generar_claves()[1])
    for malo in (crudo[: TAMANO_TROZO + 60], crudo[:-1] + bytes([crudo[-1] ^ 1]), b"otro archivo"):
        with pytest.raises(ErrorRespaldo):
            descifrar(io.BytesIO(malo), io.BytesIO(), PRIVADA)
    with pytest.raises(ErrorRespaldo, match="32 bytes"):
        cifrar(io.BytesIO(b"x"), io.BytesIO(), "Y29ydGE=")


EMPRESAS = {
    UUID("0a0a0a0a-0000-4000-8000-00000000000a"): "Ferretería Prueba Uno SpA",
    UUID("0b0b0b0b-0000-4000-8000-00000000000b"): "Distribuidora Prueba Dos SpA",
}
USUARIO = UUID("1a1a1a1a-0000-4000-8000-0000000000a1")
USUARIO_AUTH = UUID("4d4d4d4d-0000-4000-8000-000000000001")
MARCA_EN_CLARO = "Ferretería Prueba Uno SpA"


@dataclass(frozen=True)
class BaseDePrueba:
    nombre: str
    entorno: dict[str, str]

    def url(self, rol: str) -> str:
        clave = os.environ["BD_CLAVE_" + rol.upper()]
        return url_de_rol(rol, clave, os.environ["BD_HOST"], os.environ["BD_PUERTO"], self.nombre)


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


def _empresas_que_ve_la_api(base: BaseDePrueba, empresa: UUID | None) -> list[UUID]:
    with psycopg.connect(base.url("abasto_api")) as con:
        if empresa is not None:
            con.execute(
                "SELECT app.fijar_contexto(%s, %s, 'administrador', 'todas', NULL, false, 'usuario', 'prueba')",
                (empresa, USUARIO),
            )
        return [f[0] for f in con.execute("SELECT id FROM abasto.empresa ORDER BY id").fetchall()]


@pytest.mark.bd
@pytest.mark.criterio("RF-OPS-007.CA2", "RF-OPS-007.CA5", "RF-OPS-008.CA2")
def test_respaldo_y_simulacro_de_restauracion(
    origen: BaseDePrueba, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    entorno = origen.entorno
    destino = Path(entorno["RESPALDO_DESTINO"])
    nombre, tamano = respaldar(entorno)
    assert sorted(p.name for p in destino.iterdir()) == [nombre, nombre + SUFIJO_MANIFIESTO]
    crudo = (destino / nombre).read_bytes()
    assert MARCA_EN_CLARO.encode() not in crudo and b"PGDMP" not in crudo
    texto = (destino / (nombre + SUFIJO_MANIFIESTO)).read_text(encoding="utf-8")
    assert not any(dato in texto for dato in (*EMPRESAS.values(), correo_sintetico(1), *map(str, EMPRESAS)))
    manifiesto = json.loads(texto)
    assert tamano > 0 and manifiesto["sha256"] and manifiesto["filas"]["empresa"] == len(EMPRESAS)
    assert manifiesto["filas_otros"]["better_auth.user"] == 1
    # El respaldo no se puede leer sin la privada, que quien lo hace no tiene; con otra, tampoco.
    with pytest.raises(ErrorRespaldo, match="RESPALDO_CLAVE_PRIVADA"):
        probar_restauracion(entorno)
    with pytest.raises(ErrorRespaldo, match="clave no corresponde"):
        probar_restauracion(entorno | {"RESPALDO_CLAVE_PRIVADA": generar_claves()[1]})
    resultado = probar_restauracion(entorno | {"RESPALDO_CLAVE_PRIVADA": PRIVADA})
    assert resultado.aprobada, resultado.diferencias
    assert resultado.archivo == nombre and resultado.tablas_abasto > 20
    assert resultado.revision == manifiesto["revision"]
    # Igual por la línea de comandos, que encuentra sola los binarios y el clúster local, y no muestra datos.
    for variable in ("RESPALDO_DESTINO", "ABASTO_PG_BIN"):
        monkeypatch.setenv(variable, entorno[variable])
    monkeypatch.setenv("RESPALDO_CLAVE_PRIVADA", PRIVADA)
    if not entorno["ABASTO_PG_BIN"]:
        monkeypatch.delenv("ABASTO_PG_BIN")
    assert principal(["probar-restauracion"]) == 0
    salida = capsys.readouterr()
    assert salida.out.startswith(f"Simulacro APROBADO: {nombre}") and PRIVADA not in salida.out + salida.err
    # Un manifiesto con otra cantidad de filas, otra RLS u otra revisión no aprueba.
    manifiesto["filas"]["empresa"] += 1
    manifiesto["revision"] = "otra"
    manifiesto["seguridad"]["tabla abasto.empresa"] = "f|f"
    (destino / (nombre + SUFIJO_MANIFIESTO)).write_text(json.dumps(manifiesto), encoding="utf-8")
    malo = probar_restauracion(entorno | {"RESPALDO_CLAVE_PRIVADA": PRIVADA})
    assert set(malo.diferencias) == {"empresa", "revision", "tabla abasto.empresa"}
    with psycopg.connect(os.environ["BD_ADMIN_URL"]) as con:
        assert con.execute("SELECT count(*) FROM pg_database WHERE datname LIKE 'abasto_restauracion_%'").fetchone() == (0,)
    # Un respaldo alterado no pasa la huella del manifiesto.
    (destino / nombre).write_bytes(crudo + b"x")
    with pytest.raises(ErrorRespaldo, match="SHA-256"):
        probar_restauracion(entorno | {"RESPALDO_CLAVE_PRIVADA": PRIVADA})
    salida = capsys.readouterr()
    assert os.environ["BD_CLAVE_ABASTO_RESPALDO"] not in salida.out + salida.err


@pytest.mark.bd
@pytest.mark.criterio("RF-OPS-008.CA2")
def test_restauracion_de_verdad_sin_superusuario_y_con_rls(origen: BaseDePrueba, nueva_base: Callable[..., BaseDePrueba]) -> None:
    respaldar(origen.entorno)
    nueva = nueva_base()
    entorno = nueva.entorno | {"RESPALDO_CLAVE_PRIVADA": PRIVADA}
    host = os.environ["BD_HOST"]
    with pytest.raises(ErrorRespaldo, match="--confirmar-host"):
        restaurar(entorno, "otro.servidor")
    # Con otra clave no queda nada a medias y se puede reintentar.
    with pytest.raises(ErrorRespaldo, match="clave no corresponde"):
        restaurar(entorno | {"RESPALDO_CLAVE_PRIVADA": generar_claves()[1]}, host)
    resultado = restaurar(entorno, host)
    assert resultado.aprobada, resultado.diferencias
    # Los datos volvieron y la RLS separa las empresas con el rol de la API, igual que en el origen.
    for base in (origen, nueva):
        assert _empresas_que_ve_la_api(base, None) == []
        for id_ in EMPRESAS:
            assert _empresas_que_ve_la_api(base, id_) == [id_]
    with psycopg.connect(nueva.url("postgres")) as con:
        assert dict(con.execute("SELECT id, nombre_fantasia FROM abasto.empresa").fetchall()) == EMPRESAS
        assert con.execute("SELECT has_schema_privilege('abasto_puerta', 'app', 'CREATE')").fetchone() == (False,)
        duenos = con.execute(
            "SELECT DISTINCT pg_get_userbyid(proowner) FROM pg_proc WHERE prosecdef AND pronamespace = 'app'::regnamespace"
        ).fetchall()
        assert duenos == [("abasto_puerta",)]
    # Una base que ya tiene Abasto no se toca: ni la recién restaurada ni la de origen.
    for base in (nueva, origen):
        with pytest.raises(ErrorRespaldo, match="base nueva"):
            restaurar(base.entorno | {"RESPALDO_CLAVE_PRIVADA": PRIVADA}, host)
    assert _empresas_que_ve_la_api(origen, next(iter(EMPRESAS))) == [next(iter(EMPRESAS))]


@pytest.mark.bd
@pytest.mark.criterio("RF-OPS-007.CA2")
def test_si_pg_dump_falla_o_la_base_esta_vacia_no_queda_respaldo(
    origen: BaseDePrueba, nueva_base: Callable[..., BaseDePrueba], monkeypatch: pytest.MonkeyPatch
) -> None:
    import infra.respaldo.respaldo as modulo  # noqa: PLC0415

    # Una base recién creada no tiene tablas: no es un respaldo.
    with pytest.raises(ErrorRespaldo, match="vacío"):
        respaldar(nueva_base().entorno)
    # `pg_restore` no conoce las opciones de `pg_dump` y termina con error.
    verdadero = modulo.binario
    monkeypatch.setattr(modulo, "binario", lambda _nombre, entorno: verdadero("pg_restore", entorno))
    with pytest.raises(ErrorRespaldo, match="pg_dump terminó"):
        respaldar(origen.entorno)
    assert not Path(origen.entorno["RESPALDO_DESTINO"]).exists()


@pytest.mark.criterio("RF-OPS-007.CA6")
def test_sin_variables_falla_sin_mostrar_valores(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.delenv("BD_RESPALDO_URL", raising=False)
    assert principal(["respaldar"]) == 1
    assert "BD_RESPALDO_URL" in capsys.readouterr().err


@pytest.mark.criterio("RF-OPS-007.CA3")
def test_archivos_del_almacenamiento_cifrados_y_sin_copia_en_claro(tmp_path: Path) -> None:
    origen = tmp_path / "almacenamiento"
    (origen / "cargas" / "e1").mkdir(parents=True)
    (origen / "cargas" / "e1" / "ventas.csv").write_bytes(b"codigo;cantidad\nA1;3\n")
    (origen / "documentos.txt").write_text("oc", encoding="utf-8")
    destino = tmp_path / "bd"
    entorno = {"RESPALDO_CLAVE_PUBLICA": PUBLICA, "RESPALDO_DESTINO": str(destino), "RESPALDO_ARCHIVOS_ORIGEN": str(origen)}
    resultado = respaldar_archivos(entorno)
    assert resultado is not None
    nombre, tamano, huella, cantidad = resultado
    subido = tmp_path / "archivos" / nombre  # prefijo hermano `archivos/` del de la base
    assert cantidad == 2 and subido.stat().st_size == tamano and hashlib.sha256(subido.read_bytes()).hexdigest() == huella
    assert b"codigo;cantidad" not in subido.read_bytes()
    claro = io.BytesIO()
    descifrar(io.BytesIO(subido.read_bytes()), claro, PRIVADA)
    with tarfile.open(fileobj=io.BytesIO(claro.getvalue())) as tar:
        assert sorted(n for n in tar.getnames() if n.endswith((".csv", ".txt"))) == [
            "archivos/cargas/e1/ventas.csv",
            "archivos/documentos.txt",
        ]
    assert respaldar_archivos({"RESPALDO_CLAVE_PUBLICA": PUBLICA, "RESPALDO_DESTINO": str(destino)}) is None


@pytest.mark.criterio("RF-OPS-007.CA6")
def test_sin_url_de_registro_no_registra() -> None:
    assert registrar_ejecucion({}, tipo="dump_bd", estado="exitoso", iniciado_en=datetime.now(UTC)) is False


@pytest.mark.bd
@pytest.mark.criterio("RF-OPS-007.CA6", "RF-OPS-007.CA7")
def test_registro_de_la_ejecucion_y_alerta_respaldo_fallido(origen: BaseDePrueba, tmp_path: Path) -> None:
    url_admin, url_trabajador = origen.url("postgres"), origen.url("abasto_worker")
    entorno = {
        "BD_RESPALDO_URL": origen.url("abasto_respaldo"),
        "RESPALDO_CLAVE_PUBLICA": "",
        "RESPALDO_DESTINO": str(tmp_path / "bd"),
        "ABASTO_PG_BIN": origen.entorno["ABASTO_PG_BIN"],
    }
    with psycopg.connect(url_admin, autocommit=True) as con:
        desde = con.execute("SELECT now()").fetchone()[0]  # type: ignore[index]
        # Falla el respaldo (no hay clave pública): queda `fallido` y se abre la alerta; un segundo fallo la suma.
        for _ in range(2):
            with pytest.raises(ErrorRespaldo, match="base"):
                respaldar_y_registrar(entorno)
        filas = con.execute(
            "SELECT tipo, estado, detalle::text FROM abasto.respaldo_ejecucion WHERE iniciado_en >= %s ORDER BY iniciado_en",
            (desde,),
        ).fetchall()
        assert [(t, e) for t, e, _ in filas] == [("dump_bd", "fallido"), ("dump_bd", "fallido")]
        assert all("postgresql://" not in d for _, _, d in filas)
        alerta = con.execute(
            "SELECT estado, ocurrencias FROM abasto.alerta_plataforma WHERE empresa_id IS NULL AND tipo = 'respaldo_fallido'"
        ).fetchall()
        assert alerta == [("abierta", 2)]
        # Un respaldo de la base exitoso cierra la alerta (06 RF-OPS-006.CA4).
        assert registrar_ejecucion(
            entorno, tipo="dump_bd", estado="exitoso", iniciado_en=datetime.now(UTC), tamano_bytes=10, ubicacion="s3://dep/bd/x"
        )
        assert con.execute(
            "SELECT estado FROM abasto.alerta_plataforma WHERE empresa_id IS NULL AND tipo = 'respaldo_fallido'"
        ).fetchall() == [("atendida",)]
        # El trabajador vigila la ausencia (CA7): con un exitoso reciente no abre nada; sin uno en la ventana, sí.
        with psycopg.connect(url_trabajador, autocommit=True) as trabajador:
            assert trabajador.execute("SELECT app.revisar_respaldo_ausente(26)").fetchone() == (False,)
            assert trabajador.execute("SELECT app.revisar_respaldo_ausente(0)").fetchone() == (True,)
        assert con.execute(
            "SELECT count(*) FROM abasto.alerta_plataforma "
            "WHERE empresa_id IS NULL AND tipo = 'respaldo_fallido' AND estado = 'abierta'"
        ).fetchone() == (1,)
        # El trabajador no lee la tabla: solo ejecuta la función de registro.
        with psycopg.connect(url_trabajador) as trabajador, pytest.raises(psycopg.errors.InsufficientPrivilege):
            trabajador.execute("SELECT count(*) FROM abasto.respaldo_ejecucion")


@pytest.mark.bd
@pytest.mark.criterio("RF-OPS-007.CA6", "RF-OPS-007.CA7")
def test_flujo_registra_la_falla_y_despues_el_exito(origen: BaseDePrueba) -> None:
    """Los pasos del flujo `respaldo.yml`: falla registrada, respaldo a una carpeta y éxito recién después de la subida."""
    ubicacion = "https://github.com/o/r/actions/runs/1"
    entorno = origen.entorno | {"RESPALDO_UBICACION": ubicacion}
    comprobar_entorno(entorno)
    with (
        psycopg.connect(origen.url("postgres"), autocommit=True) as con,
        psycopg.connect(origen.url("abasto_worker"), autocommit=True) as trabajador,
    ):
        registrar_falla(entorno)
        assert con.execute("SELECT estado FROM abasto.alerta_plataforma WHERE tipo = 'respaldo_fallido'").fetchall() == [
            ("abierta",)
        ]
        assert trabajador.execute("SELECT app.revisar_respaldo_ausente(26)").fetchone() == (True,)
        respaldar_y_registrar(entorno, registrar=False)
        assert con.execute("SELECT count(*) FROM abasto.respaldo_ejecucion WHERE estado = 'exitoso'").fetchone() == (0,)
        cifrado = next(Path(entorno["RESPALDO_DESTINO"]).glob("*.cifrado"))
        nombre, tamano = cifrado.name, cifrado.stat().st_size
        with pytest.raises(ErrorRespaldo, match="esta corrida"):
            registrar_exito(entorno, datetime.now(UTC) + timedelta(hours=3))
        assert registrar_exito(entorno) == nombre
        assert con.execute("SELECT estado FROM abasto.alerta_plataforma WHERE tipo = 'respaldo_fallido'").fetchall() == [
            ("atendida",)
        ]
        assert trabajador.execute("SELECT app.revisar_respaldo_ausente(26)").fetchone() == (False,)
        fila = con.execute(
            "SELECT tamano_bytes, ubicacion, length(sha256) FROM abasto.respaldo_ejecucion WHERE estado = 'exitoso'"
        ).fetchall()
        assert fila == [(tamano, ubicacion, 64)]


@pytest.mark.bd
@pytest.mark.criterio("RF-OPS-007.CA5", "RF-OPS-007.CA6", "RF-SEG-002.CA3")
def test_el_rol_de_respaldo_solo_escribe_por_la_funcion_de_registro(origen: BaseDePrueba) -> None:
    with psycopg.connect(origen.url("postgres"), autocommit=True) as con:
        # La única función SECURITY DEFINER que ejecuta, con dueño y `search_path` seguros y sin SQL dinámico.
        assert con.execute(
            "SELECT p.oid::regprocedure::text, pg_get_userbyid(p.proowner), p.proconfig, p.prosrc ~* '\\yexecute\\y' "
            "FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
            "WHERE p.prosecdef AND n.nspname = ANY (%s) AND has_function_privilege('abasto_respaldo', p.oid, 'EXECUTE')",
            (["abasto", "app", "better_auth", "procrastinate"],),
        ).fetchall() == [
            (
                "app.registrar_respaldo(text,text,timestamp with time zone,timestamp with time zone,bigint,text,text,jsonb)",
                "abasto_puerta",
                ['search_path=""'],
                False,
            )
        ]
        # Ningún permiso de escritura en tablas, columnas ni secuencias, ni de crear objetos.
        assert (
            con.execute(
                "SELECT c.oid::regclass::text FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                "WHERE n.nspname = ANY (%s) AND CASE WHEN c.relkind = 'S' "
                "THEN has_sequence_privilege('abasto_respaldo', c.oid, 'USAGE, UPDATE') "
                "WHEN c.relkind IN ('r', 'p', 'v') THEN "
                "has_table_privilege('abasto_respaldo', c.oid, 'INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER') "
                "OR has_any_column_privilege('abasto_respaldo', c.oid, 'INSERT, UPDATE, REFERENCES') ELSE false END",
                (["abasto", "app", "better_auth", "procrastinate"],),
            ).fetchall()
            == []
        )
        assert (
            con.execute(
                "SELECT nspname FROM pg_namespace WHERE nspname = ANY (%s) "
                "AND has_schema_privilege('abasto_respaldo', oid, 'CREATE')",
                (["abasto", "app", "better_auth", "procrastinate", "public"],),
            ).fetchall()
            == []
        )

        def estado() -> dict[str, object]:
            """Huella de las filas de cada tabla."""
            tablas = con.execute("SELECT schemaname, tablename FROM pg_tables WHERE schemaname IN ('abasto', 'better_auth')")
            return {
                f"{e}.{t}": con.execute(
                    sql.SQL("SELECT md5(string_agg(x::text, ';' ORDER BY x::text)) FROM {} x").format(sql.Identifier(e, t))
                ).fetchone()
                for e, t in tablas.fetchall()
            }

        antes = estado()
        registrar_falla(origen.entorno)
        registrar_ejecucion(origen.entorno, tipo="dump_bd", estado="exitoso", iniciado_en=datetime.now(UTC))
        despues = estado()
        cambiadas = {t for t in antes if antes[t] != despues[t]}
        assert cambiadas == {"abasto.respaldo_ejecucion", "abasto.alerta_plataforma"}
        assert con.execute("SELECT DISTINCT tipo, empresa_id FROM abasto.alerta_plataforma").fetchall() == [
            ("respaldo_fallido", None)
        ]
    # Ni pidiendo lectura y escritura escribe una tabla, ni siquiera la del registro; y por defecto todo es de solo lectura.
    intentos = (
        "INSERT INTO abasto.respaldo_ejecucion (tipo, estado, iniciado_en) VALUES ('dump_bd', 'exitoso', now())",
        "UPDATE abasto.respaldo_ejecucion SET estado = 'exitoso'",
        "DELETE FROM abasto.alerta_plataforma",
        "UPDATE abasto.empresa SET nombre_fantasia = 'x'",
        'DELETE FROM better_auth."user"',
        "SELECT app.revisar_respaldo_ausente(26)",
    )
    for orden in intentos:
        with psycopg.connect(origen.url("abasto_respaldo")) as con:
            con.read_only = False
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                con.execute(orden)
    with psycopg.connect(origen.url("abasto_respaldo")) as con, pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
        con.execute("SELECT app.registrar_respaldo('dump_bd', 'exitoso', now(), now(), 1, NULL, NULL, '{}')")


REMOTA = "postgresql://abasto_respaldo.ref:clave@aws-1-us-east-1.pooler.supabase.com:5432/postgres"


@pytest.mark.criterio("RF-ARQ-006.CA4", "RF-OPS-007.CA5")
def test_un_servidor_remoto_exige_verify_full_con_certificado(tmp_path: Path) -> None:
    raiz = tmp_path / "raiz.crt"
    raiz.write_text("certificado de prueba", encoding="utf-8")
    con_raiz = {"PGSSLROOTCERT": str(raiz)}
    for url in (REMOTA, REMOTA + "?sslmode=require", REMOTA + "?sslmode=verify-ca"):
        with pytest.raises(ErrorRespaldo, match="verify-full") as error:
            url_segura(con_raiz | {"BD_RESPALDO_URL": url}, "BD_RESPALDO_URL")
        assert "clave" not in str(error.value)
    for entorno in ({}, {"PGSSLROOTCERT": str(tmp_path / "no_existe")}, {"PGSSLROOTCERT": "system"}):
        with pytest.raises(ErrorRespaldo, match="certificado raíz"):
            url_segura(entorno | {"BD_RESPALDO_URL": REMOTA + "?sslmode=verify-full"}, "BD_RESPALDO_URL")
    for extra in ("&hostaddr=10.0.0.1", "&service=otro", "&host=127.0.0.1&sslcert=x"):
        with pytest.raises(ErrorRespaldo):
            url_segura(con_raiz | {"BD_RESPALDO_URL": REMOTA + "?sslmode=verify-full" + extra}, "BD_RESPALDO_URL")
    for url in ("postgresql:///abasto", "postgresql://u:c@127.0.0.1,otro.cl/abasto", "no es url"):
        with pytest.raises(ErrorRespaldo):
            url_segura(con_raiz | {"BD_RESPALDO_URL": url}, "BD_RESPALDO_URL")
    # El certificado llega también a pg_dump (antes `entorno_pg` lo perdía).
    hijo = entorno_pg(url_segura(con_raiz | {"BD_RESPALDO_URL": REMOTA + "?sslmode=verify-full"}, "BD_RESPALDO_URL"))
    assert (hijo["PGSSLMODE"], hijo["PGSSLROOTCERT"]) == ("verify-full", str(raiz))


@pytest.mark.criterio("RF-OPS-007.CA5", "RF-OPS-007.CA6")
def test_comprobar_falla_cerrado(tmp_path: Path) -> None:
    completo = {
        "BD_RESPALDO_URL": "postgresql://abasto_respaldo:c@127.0.0.1/abasto",
        "RESPALDO_CLAVE_PUBLICA": PUBLICA,
        "RESPALDO_DESTINO": str(tmp_path),
    }
    comprobar_entorno(completo)
    for falta in completo:
        for valor in ("", "  "):
            with pytest.raises(ErrorRespaldo, match=falta):
                comprobar_entorno(completo | {falta: valor})
    malos = (
        {"RESPALDO_CLAVE_PRIVADA": PRIVADA},
        {"RESPALDO_CLAVE_PUBLICA": "Y29ydGE="},
        {"BD_RESPALDO_URL": "postgresql://postgres:c@127.0.0.1/abasto"},
        {"BD_RESPALDO_URL": "postgresql://abasto_respaldo2:c@127.0.0.1/abasto"},
        {"BD_RESPALDO_URL": "postgresql://abasto_worker:c@127.0.0.1/abasto"},
    )
    for malo in malos:
        with pytest.raises(ErrorRespaldo) as error:
            comprobar_entorno(completo | malo)
        assert PRIVADA not in str(error.value) and "postgresql://" not in str(error.value)
    with pytest.raises(ErrorRespaldo, match="BD_RESPALDO_URL"):
        registrar_exito({})


def test_los_envoltorios_usan_la_imagen_de_postgres_de_ci() -> None:
    imagen = tomllib.loads((RAIZ_REPO / "infra/local/binarios.toml").read_text(encoding="utf-8"))["postgres"]["ci"]["imagen"]
    for nombre in ("pg_dump", "pg_restore"):
        texto = (RAIZ_REPO / "infra/respaldo/pg_docker" / nombre).read_text(encoding="utf-8")
        assert imagen in texto and f" {nombre} " in texto and "\r" not in texto
        assert "-e PGPASSWORD " in texto and "PGPASSWORD=" not in texto  # la clave no va en la línea de comandos


@pytest.mark.criterio("RF-OPS-007.CA2")
def test_el_sync_del_almacenamiento_usa_su_propia_credencial(monkeypatch: pytest.MonkeyPatch) -> None:
    """Revisión A10: la credencial que escribe los respaldos (`AWS_*`) no llega al sync de producción, y sin una propia falla."""
    from infra.respaldo.respaldo import entorno_almacenamiento  # noqa: PLC0415

    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "escribe-respaldos")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "secreto-que-escribe")
    monkeypatch.setenv("AWS_PROFILE", "respaldos")
    with pytest.raises(ErrorRespaldo, match="ALMACENAMIENTO_AWS_") as error:
        entorno_almacenamiento({})
    assert "escribe" not in str(error.value)
    hijo = entorno_almacenamiento(
        {"ALMACENAMIENTO_AWS_ACCESS_KEY_ID": "solo-lee", "ALMACENAMIENTO_AWS_SECRET_ACCESS_KEY": "secreto-que-lee"}
    )
    assert (hijo["AWS_ACCESS_KEY_ID"], hijo["AWS_SECRET_ACCESS_KEY"]) == ("solo-lee", "secreto-que-lee")
    assert "AWS_PROFILE" not in hijo and "PATH" in {k.upper() for k in hijo}
    assert entorno_almacenamiento({"ALMACENAMIENTO_AWS_PROFILE": "lectura"})["AWS_PROFILE"] == "lectura"
    assert "AWS_ACCESS_KEY_ID" not in entorno_almacenamiento({"ALMACENAMIENTO_AWS_PROFILE": "lectura"})


@pytest.mark.criterio("RF-OPS-007.CA6")
def test_si_falla_el_registro_no_se_pierden_las_fallas(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Revisión A10: una base de registro caída no hace escapar la excepción ni esconde la falla de la base o los archivos."""
    import infra.respaldo.respaldo as modulo  # noqa: PLC0415

    def registro_caido(*_a: object, **_k: object) -> bool:
        raise psycopg.OperationalError("sin conexión")

    monkeypatch.setattr(modulo, "registrar_ejecucion", registro_caido)
    entorno = {
        "BD_RESPALDO_URL": "postgresql://abasto_respaldo@127.0.0.1:1/no_existe",
        "RESPALDO_CLAVE_PUBLICA": PUBLICA,
        "RESPALDO_DESTINO": str(tmp_path / "bd"),
        "RESPALDO_ARCHIVOS_ORIGEN": str(tmp_path / "no_es_carpeta"),
        "ABASTO_PG_BIN": os.environ.get("ABASTO_PG_BIN", ""),
    }
    with pytest.raises(ErrorRespaldo) as error:
        respaldar_y_registrar(entorno)
    texto = str(error.value)
    assert "base:" in texto and "archivos:" in texto and "registro de dump_bd: OperationalError" in texto
    assert "registro de archivos: OperationalError" in texto and "postgresql://" not in texto
