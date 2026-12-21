"""Respaldo cifrado con clave pública y simulacro de restauración (B10; 06 RF-OPS-007 y RF-OPS-008).

La prueba completa respalda la base local `abasto` (que `levantar` deja migrada; el respaldo solo la lee) y la restaura en una
base desechable del mismo clúster local.
"""

import hashlib
import io
import json
import os
import secrets
import tarfile
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

import psycopg
import pytest

from infra.respaldo import respaldo
from infra.respaldo.respaldo import (
    SUFIJO_MANIFIESTO,
    TAMANO_TROZO,
    ErrorRespaldo,
    cifrar,
    cifrar_volcado,
    descifrar,
    descifrar_volcado,
    generar_claves,
    principal,
    probar_restauracion,
    registrar_ejecucion,
    respaldar,
    respaldar_archivos,
    respaldar_y_registrar,
)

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


def test_cifrar_volcado_borra_la_copia_en_claro(tmp_path: Path) -> None:
    entrada, salida = tmp_path / "v.dump", tmp_path / "v.cifrado"
    entrada.write_bytes(b"datos")
    cifrar_volcado(entrada, salida, PUBLICA)
    claro = io.BytesIO()
    with salida.open("rb") as origen:
        descifrar(origen, claro, PRIVADA)
    assert claro.getvalue() == b"datos" and not entrada.exists()
    entrada.write_bytes(b"datos")
    with pytest.raises(ErrorRespaldo):
        cifrar_volcado(entrada, salida, "Y29ydGE=")
    assert not entrada.exists() and not salida.exists()


def test_descifrar_volcado_devuelve_el_original_y_no_deja_restos(tmp_path: Path) -> None:
    entrada, cifrado, vuelta = tmp_path / "v.dump", tmp_path / "v.cifrado", tmp_path / "vuelta.dump"
    entrada.write_bytes(b"datos" * 1000)
    cifrar_volcado(entrada, cifrado, PUBLICA)
    descifrar_volcado(cifrado, vuelta, PRIVADA)
    assert vuelta.read_bytes() == b"datos" * 1000 and cifrado.exists()
    with pytest.raises(ErrorRespaldo):  # no pisa un archivo que ya está
        descifrar_volcado(cifrado, vuelta, PRIVADA)
    vuelta.unlink()
    cifrado.write_bytes(cifrado.read_bytes()[:-5])
    with pytest.raises(Exception):  # noqa: B017 -- cortado: el tipo lo pone la librería de cifrado
        descifrar_volcado(cifrado, vuelta, PRIVADA)
    assert not vuelta.exists()


def _url_con_rol(url_admin: str, rol: str, clave: str) -> str:
    partes = urlsplit(url_admin)
    return urlunsplit(partes._replace(netloc=f"{rol}:{quote(clave, safe='')}@{partes.hostname}:{partes.port}"))


@pytest.mark.bd
@pytest.mark.criterio("RF-OPS-008.CA2")
def test_respaldo_y_simulacro_de_restauracion(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    url_admin = os.environ.get("BD_ADMIN_URL", "")
    clave_respaldo = os.environ.get("BD_CLAVE_ABASTO_RESPALDO", "")
    if not url_admin or not clave_respaldo or not os.environ.get("ABASTO_PG_BIN"):
        pytest.skip("sin el clúster local de pruebas (BD_ADMIN_URL, BD_CLAVE_ABASTO_RESPALDO y ABASTO_PG_BIN)")
    destino = tmp_path / "respaldos"
    entorno = dict(os.environ) | {
        "BD_RESPALDO_URL": _url_con_rol(url_admin, "abasto_respaldo", clave_respaldo),
        "RESPALDO_CLAVE_PUBLICA": PUBLICA,
        "RESPALDO_DESTINO": str(destino),
    }
    entorno.pop("RESPALDO_CLAVE_PRIVADA", None)
    nombre, tamano = respaldar(entorno)
    manifiesto = json.loads((destino / (nombre + SUFIJO_MANIFIESTO)).read_text(encoding="utf-8"))
    assert tamano > 0 and manifiesto["sha256"] and manifiesto["filas"]
    # El respaldo no se puede leer sin la privada, que el cron no tiene.
    with pytest.raises(ErrorRespaldo):
        probar_restauracion(entorno)
    resultado = probar_restauracion(entorno | {"RESPALDO_CLAVE_PRIVADA": PRIVADA})
    assert resultado.aprobada, resultado.diferencias
    # Los permisos vuelven con el respaldo; si alguno no volviera, el simulacro no se aprueba (16-12-2026).
    with monkeypatch.context() as m:
        m.setattr(respaldo, "_permisos_que_faltan", lambda _url: 3)
        sin_permisos = probar_restauracion(entorno | {"RESPALDO_CLAVE_PRIVADA": PRIVADA})
    assert not sin_permisos.aprobada and sin_permisos.diferencias == {"permisos": (0, 3)}
    assert resultado.archivo == nombre and resultado.tablas_abasto > 20
    assert resultado.revision == manifiesto["revision"]
    with psycopg.connect(url_admin) as con:
        assert con.execute("SELECT count(*) FROM pg_database WHERE datname LIKE 'abasto_restauracion_%'").fetchone() == (0,)
    # Un respaldo alterado no pasa la huella del manifiesto.
    archivo = destino / nombre
    archivo.write_bytes(archivo.read_bytes() + b"x")
    with pytest.raises(ErrorRespaldo, match="SHA-256"):
        probar_restauracion(entorno | {"RESPALDO_CLAVE_PRIVADA": PRIVADA})
    salida = capsys.readouterr()
    assert clave_respaldo not in salida.out + salida.err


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
def test_registro_de_la_ejecucion_y_alerta_respaldo_fallido(tmp_path: Path) -> None:
    url_admin, url_trabajador = os.environ.get("BD_ADMIN_URL", ""), os.environ.get("BD_TRABAJADOR_URL", "")
    if not url_admin or not url_trabajador:
        pytest.skip("sin el clúster local (BD_ADMIN_URL y BD_TRABAJADOR_URL)")
    entorno = {
        "BD_RESPALDO_REGISTRO_URL": url_trabajador,
        "BD_RESPALDO_URL": "postgresql://abasto_respaldo@127.0.0.1:1/no_existe",
        "RESPALDO_CLAVE_PUBLICA": PUBLICA,
        "RESPALDO_DESTINO": str(tmp_path / "bd"),
        "ABASTO_PG_BIN": os.environ.get("ABASTO_PG_BIN", ""),
    }
    with psycopg.connect(url_admin, autocommit=True) as con:
        desde = con.execute("SELECT now()").fetchone()[0]  # type: ignore[index]
        con.execute("DELETE FROM abasto.alerta_plataforma WHERE empresa_id IS NULL AND tipo = 'respaldo_fallido'")
        # Falla la base (no hay servidor en el puerto 1): queda `fallido` y se abre la alerta; un segundo fallo la suma.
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
        con.execute("DELETE FROM abasto.respaldo_ejecucion WHERE iniciado_en >= %s", (desde,))
        con.execute("DELETE FROM abasto.alerta_plataforma WHERE empresa_id IS NULL AND tipo = 'respaldo_fallido'")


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
