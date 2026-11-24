"""Respaldo cifrado con clave pública, registro de cada corrida y flujo de GitHub (B10; 06 RF-OPS-007).

Las pruebas con base usan una desechable, migrada y con datos sintéticos (conftest.py). En CI corren en el job `migraciones`,
con los binarios 17 de `infra/respaldo/pg_docker`.
"""

import hashlib
import io
import os
import secrets
import shutil
import subprocess
import sys
import tarfile
import time
import tomllib
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import psycopg
import pytest
from psycopg import sql

from infra.respaldo.pruebas.comun import PRIVADA, PUBLICA, REMOTA, BaseDePrueba
from infra.respaldo.respaldo import (
    TAMANO_TROZO,
    ErrorRespaldo,
    cifrar,
    comprobar_entorno,
    descifrar,
    entorno_pg,
    generar_claves,
    huella_de_clave,
    principal,
    registrar_ejecucion,
    registrar_exito,
    registrar_falla,
    respaldar,
    respaldar_archivos,
    respaldar_y_registrar,
    url_segura,
)
from infra.rutas import RAIZ_REPO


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


EXITO: dict[str, Any] = {
    "tipo": "dump_bd",
    "exitoso": True,
    "segundos": 5,
    "tamano_bytes": 10,
    "sha256": "a" * 64,
    "archivo": "abasto_20261124T062300Z.dump.cifrado",
    "ubicacion": "s3://dep/bd",
}


@pytest.mark.criterio("RF-OPS-007.CA6")
def test_sin_url_de_registro_no_registra() -> None:
    assert registrar_ejecucion({}, tipo="dump_bd", exitoso=False) is False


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
        assert registrar_ejecucion(entorno, **EXITO)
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
        assert registrar_exito(entorno) == (nombre, hashlib.sha256(cifrado.read_bytes()).hexdigest())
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
                "app.registrar_corrida_respaldo(text,boolean,integer,bigint,text,text,text)",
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
        registrar_ejecucion(origen.entorno, **EXITO)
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
        # La función ancha (hora, jsonb y textos libres) sigue siendo solo del trabajador.
        "SELECT app.registrar_respaldo('dump_bd', 'exitoso', now(), now(), 1, NULL, NULL, '{}')",
    )
    for orden in intentos:
        with psycopg.connect(origen.url("abasto_respaldo")) as con:
            con.read_only = False
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                con.execute(orden)
    with psycopg.connect(origen.url("abasto_respaldo")) as con, pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
        con.execute("SELECT app.registrar_corrida_respaldo('dump_bd', false, 0, NULL, NULL, NULL, NULL)")


@pytest.mark.bd
@pytest.mark.criterio("RF-OPS-007.CA6", "RF-SEG-002.CA3")
@pytest.mark.parametrize(
    "malo",
    [
        {"tipo": "simulacro"},
        {"tipo": None},
        {"exitoso": None},
        {"tamano_bytes": 0},
        {"tamano_bytes": 10**13},
        {"tamano_bytes": None},
        {"sha256": "a" * 63},
        {"sha256": "A" * 64},
        {"sha256": None},
        {"archivo": "otro.txt"},
        {"archivo": "abasto_20261124T062300Z.dump.cifrado" + "x" * 500},
        {"archivo": None},
        {"ubicacion": "https://usuario:clave@github.com/o/r"},
        {"ubicacion": "https://github.com/" + "a" * 300},
        {"ubicacion": "https://otro.sitio/o/r"},
        {"ubicacion": "s3://dep/<script>"},
        {"exitoso": False},
    ],
)
def test_el_registro_solo_acepta_campos_de_forma_y_largo_fijos(origen: BaseDePrueba, malo: dict[str, Any]) -> None:
    with pytest.raises(psycopg.errors.RaiseException, match="CORRIDA_INVALIDA"):
        registrar_ejecucion(origen.entorno, **(EXITO | malo))
    with psycopg.connect(origen.url("postgres")) as con:
        assert con.execute("SELECT count(*) FROM abasto.respaldo_ejecucion").fetchone() == (0,)


@pytest.mark.bd
@pytest.mark.criterio("RF-OPS-007.CA6")
def test_el_registro_pone_la_hora_del_servidor_y_limita_las_corridas(origen: BaseDePrueba) -> None:
    for _ in range(20):
        registrar_ejecucion(origen.entorno, **EXITO)
    with pytest.raises(psycopg.errors.RaiseException, match="DEMASIADAS_CORRIDAS"):
        registrar_ejecucion(origen.entorno, **EXITO)
    with psycopg.connect(origen.url("postgres")) as con:
        assert con.execute(
            "SELECT bool_and(terminado_en BETWEEN now() - interval '5 minutes' AND now()), "
            "bool_and(terminado_en - iniciado_en = interval '5 seconds'), min(detalle::text), max(detalle::text) "
            "FROM abasto.respaldo_ejecucion"
        ).fetchone() == (True, True, *(['{"archivo": "abasto_20261124T062300Z.dump.cifrado"}'] * 2))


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


@pytest.mark.criterio("RF-OPS-007.CA5")
def test_la_clave_publica_debe_ser_la_fijada_en_el_repositorio(
    tmp_path: Path, huella_fijada: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    completo = {
        "BD_RESPALDO_URL": "postgresql://abasto_respaldo:c@127.0.0.1:1/abasto",
        "RESPALDO_CLAVE_PUBLICA": PUBLICA,
        "RESPALDO_DESTINO": str(tmp_path / "bd"),
        "RESPALDO_ARCHIVOS_ORIGEN": str(tmp_path),
    }
    comprobar_entorno(completo)
    ajena = completo | {"RESPALDO_CLAVE_PUBLICA": generar_claves()[0]}
    for accion in (comprobar_entorno, respaldar, respaldar_archivos):
        with pytest.raises(ErrorRespaldo, match="no es la clave fijada"):
            accion(ajena)
    buena = huella_fijada.read_text(encoding="utf-8")
    for texto in ("PENDIENTE\n", "", "# nada\n", buena + buena.splitlines()[-1] + "\n", buena.upper()):
        huella_fijada.write_text(texto, encoding="utf-8")
        for accion in (comprobar_entorno, respaldar, respaldar_archivos):
            with pytest.raises(ErrorRespaldo, match="no tiene la huella"):
                accion(completo)
    huella_fijada.unlink()
    with pytest.raises(ErrorRespaldo, match="falta clave_publica.huella"):
        comprobar_entorno(completo)
    # La del repositorio es la que escribe el fundador: o está pendiente o es una huella bien formada.
    lineas = (RAIZ_REPO / "infra/respaldo/clave_publica.huella").read_text(encoding="utf-8").splitlines()
    (fijada,) = [x for x in lineas if not x.startswith("#")]
    assert fijada == "PENDIENTE" or len(bytes.fromhex(fijada)) == 32  # noqa: PLR2004
    assert principal(["generar-claves"]) == 0
    salida = dict(x.split("=", 1) for x in capsys.readouterr().out.splitlines() if "=" in x[:30])
    assert huella_de_clave(salida["RESPALDO_CLAVE_PUBLICA"])


ENVOLTORIOS = RAIZ_REPO / "infra/respaldo/pg_docker"


def test_los_envoltorios_no_guardan_el_volcado_y_usan_la_imagen_de_ci() -> None:
    imagen = tomllib.loads((RAIZ_REPO / "infra/local/binarios.toml").read_text(encoding="utf-8"))["postgres"]["ci"]["imagen"]
    for nombre in ("pg_dump", "pg_restore"):
        texto = (ENVOLTORIOS / nombre).read_text(encoding="utf-8")
        corrida = " ".join(texto[texto.index("docker run") :].replace("\\\n", " ").split())
        assert imagen in corrida and f" {nombre} " in corrida and "\r" not in texto
        # El registro por omisión de Docker (json-file) guardaría la salida estándar: el volcado en claro.
        assert "--log-driver none" in corrida and "--rm" in corrida and "--label abasto-respaldo" in corrida
        assert "-e PGPASSWORD " in corrida and "PGPASSWORD=" not in texto  # la clave no va en la línea de comandos


DOCKER_FALSO = """#!/bin/sh
echo "$*" >> "$FALSO_LOG"
if [ "$1" = run ]; then
  if [ "$FALSO_MODO" = eco ]; then cat; exit 0; fi
  if [ "$FALSO_MODO" = falla ]; then exit 7; fi
  echo listo >> "$FALSO_LOG"
  sleep 30
fi
"""


def _sh() -> str:
    git = Path(r"C:\Program Files\Git\bin\bash.exe")
    encontrado = str(git) if git.exists() else shutil.which("sh") if sys.platform != "win32" else None
    if encontrado is None:
        pytest.skip("hace falta sh")
    return encontrado


def _entorno_falso(tmp_path: Path, modo: str) -> dict[str, str]:
    carpeta = tmp_path / "bin"
    carpeta.mkdir()
    docker = carpeta / "docker"
    docker.write_text(DOCKER_FALSO, encoding="utf-8", newline="\n")
    docker.chmod(0o755)
    return dict(os.environ) | {
        "PATH": f"{carpeta}{os.pathsep}{os.environ['PATH']}",
        "FALSO_LOG": (tmp_path / "log").as_posix(),
        "FALSO_MODO": modo,
    }


@pytest.mark.parametrize("nombre", ["pg_dump", "pg_restore"])
def test_el_envoltorio_pasa_datos_y_codigo_y_mata_el_contenedor_si_falla(tmp_path: Path, nombre: str) -> None:
    guion = (ENVOLTORIOS / nombre).as_posix()
    entorno = _entorno_falso(tmp_path, "eco")
    datos = secrets.token_bytes(300_000)
    corrida = subprocess.run([_sh(), guion, "-Fc"], input=datos, env=entorno, capture_output=True, check=False, timeout=60)
    assert (corrida.returncode, corrida.stdout) == (0, datos)
    assert "kill" not in (tmp_path / "log").read_text(encoding="utf-8")
    corrida = subprocess.run(
        [_sh(), guion], input=b"", env=entorno | {"FALSO_MODO": "falla"}, capture_output=True, check=False, timeout=60
    )
    registro = (tmp_path / "log").read_text(encoding="utf-8").splitlines()
    creado = registro[-2].split("--name ")[1].split()[0]
    assert corrida.returncode == 7 and registro[-1] == f"kill {creado}"  # noqa: PLR2004


def test_el_envoltorio_mata_el_contenedor_al_recibir_la_senal_de_termino(tmp_path: Path) -> None:
    entorno = _entorno_falso(tmp_path, "espera")
    guion = (ENVOLTORIOS / "pg_dump").as_posix()
    # Desde un sh: en Windows `terminate` de Python no entrega señales a los procesos de Git Bash.
    orden = f'sh "{guion}" & p=$!; for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do '
    orden += 'grep -q listo "$FALSO_LOG" 2>/dev/null && break; sleep 0.5; done; kill -TERM $p; wait $p; echo "codigo $?"'
    inicio = time.monotonic()
    corrida = subprocess.run(
        [_sh(), "-c", orden],
        stdin=subprocess.DEVNULL,
        env=entorno,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=False,
        timeout=90,
    )
    registro = (tmp_path / "log").read_text(encoding="utf-8").splitlines()
    creado = registro[0].split("--name ")[1].split()[0]
    assert f"kill {creado}" in registro and b"codigo 143" in corrida.stdout
    assert time.monotonic() - inicio < 90  # noqa: PLR2004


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
