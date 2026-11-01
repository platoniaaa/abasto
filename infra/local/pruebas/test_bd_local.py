"""Utilidades de la base local que no necesitan un servidor: lectura del `.env`, URL por rol y validaciones previas."""

from pathlib import Path

import pytest

from abasto_api.ubicaciones import RUTA_ALEMBIC_INI, RUTA_MIGRACIONES
from infra.local.bd_local import (
    ErrorRoles,
    aplicar_roles,
    borrar_base,
    config_de_alembic,
    crear_base,
    entorno_del_hijo,
    leer_env,
    sin_verificadores,
    url_con_base,
    url_con_puerto,
    url_de_rol,
    url_sqlalchemy,
    variables_de_conexion,
)

CLAVES = {
    "BD_CLAVE_ABASTO_MIGRACIONES": "m",
    "BD_CLAVE_ABASTO_API": "a",
    "BD_CLAVE_ABASTO_WORKER": "w",
    "BD_CLAVE_ABASTO_AUTH": "u",
    "BD_CLAVE_ABASTO_RESPALDO": "r",
}
# Nadie escucha aquí: si algún código intenta conectarse, falla con otro error y la prueba lo delata.
URL_SIN_SERVIDOR = "postgresql://postgres:x@127.0.0.1:1/abasto"


@pytest.mark.criterio("RF-MET-010.CA1")
def test_leer_env_ignora_comentarios_y_conserva_los_signos_igual(tmp_path: Path) -> None:
    ruta = tmp_path / ".env"
    ruta.write_text(
        '# comentario\n\nA=1\nB = dos \nC=postgresql://u:p@h:1/b?x=y\nD="entre comillas"\nE=\nexport F=7\n', encoding="utf-8"
    )
    assert leer_env(ruta) == {"A": "1", "B": "dos", "C": "postgresql://u:p@h:1/b?x=y", "D": "entre comillas", "E": "", "F": "7"}


@pytest.mark.criterio("RF-MET-010.CA1")
def test_url_de_rol_codifica_el_usuario_y_la_clave() -> None:
    assert (
        url_de_rol("abasto_api", "a/b+c@d", "127.0.0.1", 20001, "abasto")
        == "postgresql://abasto_api:a%2Fb%2Bc%40d@127.0.0.1:20001/abasto"
    )


@pytest.mark.criterio("RF-SEG-002.CA1")
@pytest.mark.parametrize("variable", sorted(CLAVES))
def test_aplicar_roles_exige_todas_las_claves_antes_de_tocar_la_base(variable: str) -> None:
    entorno = {k: v for k, v in CLAVES.items() if k != variable}
    with pytest.raises(ErrorRoles, match=f"Falta la variable {variable}"):
        aplicar_roles(URL_SIN_SERVIDOR, entorno, simular_supabase=True)


@pytest.mark.criterio("RF-SEG-002.CA1")
def test_aplicar_roles_trata_una_clave_vacia_como_faltante() -> None:
    with pytest.raises(ErrorRoles, match="Falta la variable BD_CLAVE_ABASTO_AUTH"):
        aplicar_roles(URL_SIN_SERVIDOR, CLAVES | {"BD_CLAVE_ABASTO_AUTH": ""}, simular_supabase=False)


@pytest.mark.criterio("RF-ARQ-011.CA3")
@pytest.mark.parametrize("nombre", ["", "Marca", "con espacio", 'a"; DROP DATABASE abasto; --', "x" * 64, "1abc"])
def test_crear_y_borrar_base_rechazan_nombres_peligrosos(nombre: str) -> None:
    with pytest.raises(ValueError, match="nombre de base"):
        crear_base(URL_SIN_SERVIDOR, nombre)
    with pytest.raises(ValueError, match="nombre de base"):
        borrar_base(URL_SIN_SERVIDOR, nombre)
    with pytest.raises(ValueError, match="nombre de base"):
        crear_base(URL_SIN_SERVIDOR, "valido", plantilla=nombre)


@pytest.mark.criterio("RF-SEG-002.CA1")
def test_entorno_del_hijo_no_lleva_claves_ni_url_con_clave(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BD_CLAVE_POSTGRES", "secreto-del-proceso")
    entorno = {
        "BD_CLAVE_ABASTO_API": "secreto",
        "BD_API_URL": "postgresql://abasto_api:secreto@127.0.0.1:1/abasto",
        "BD_VERIFICADOR_ABASTO_API": "SCRAM-SHA-256$4096:c2Fs$a2V5:a2V5",
        "ABASTO_PG_BIN": "C:/pg/bin",
        "PGOPTIONS": "-c log_statement=all",
    }
    hijo = entorno_del_hijo(entorno)
    assert not any(k.startswith("BD_CLAVE_") or (k.startswith("BD_") and k.endswith("_URL")) for k in hijo)
    assert "secreto-del-proceso" not in hijo.values()
    assert hijo["BD_VERIFICADOR_ABASTO_API"].startswith("SCRAM-SHA-256$")
    assert (
        hijo["ABASTO_PG_BIN"] == "C:/pg/bin"
        and hijo["PGOPTIONS"] == "-c log_statement=all"
        and "PATH" in {k.upper() for k in hijo}
    )


@pytest.mark.criterio("RF-SEG-002.CA1")
def test_variables_de_conexion_saca_la_clave_de_la_linea_de_comandos() -> None:
    url = "postgresql://abasto_api:a%2Fb%2Bc@127.0.0.1:20001/abasto?sslmode=disable&application_name=pruebas"
    assert variables_de_conexion(url) == {
        "PGHOST": "127.0.0.1",
        "PGPORT": "20001",
        "PGUSER": "abasto_api",
        "PGPASSWORD": "a/b+c",
        "PGDATABASE": "abasto",
        "PGSSLMODE": "disable",
        "PGAPPNAME": "pruebas",
    }


@pytest.mark.criterio("RF-SEG-002.CA1")
@pytest.mark.parametrize("url", ["mysql://u:p@h/b", "postgresql://u:p@h/b?parametro_raro=1"])
def test_variables_de_conexion_rechaza_lo_que_no_conoce(url: str) -> None:
    with pytest.raises(ValueError, match="postgresql://|no está soportado"):
        variables_de_conexion(url)


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_url_con_base_cambia_solo_la_base() -> None:
    assert (
        url_con_base("postgresql://postgres:x%2Fy@127.0.0.1:20001/abasto", "postgres")
        == "postgresql://postgres:x%2Fy@127.0.0.1:20001/postgres"
    )


@pytest.mark.criterio("RF-SEG-002.CA1")
def test_sin_verificadores_oculta_el_verificador_en_los_mensajes() -> None:
    mensaje = "ERROR en ALTER ROLE x PASSWORD 'SCRAM-SHA-256$4096:c2Fs$a2V5:a2V5' y más"
    assert sin_verificadores(mensaje) == "ERROR en ALTER ROLE x PASSWORD 'SCRAM-SHA-256$***' y más"


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_url_con_puerto_solo_cambia_el_puerto() -> None:
    url = "postgresql://abasto_api:a%2Fb%2Bc%40d@127.0.0.1:20001/abasto?sslmode=disable"
    assert url_con_puerto(url, 20777) == "postgresql://abasto_api:a%2Fb%2Bc%40d@127.0.0.1:20777/abasto?sslmode=disable"
    assert url_con_puerto("postgresql://postgres@[::1]:5432/postgres", 20777) == "postgresql://postgres@[::1]:20777/postgres"


@pytest.mark.parametrize(
    ("entrada", "salida"),
    [
        ("postgresql://u:p%40x@127.0.0.1:5432/abasto", "postgresql+psycopg://u:p%40x@127.0.0.1:5432/abasto"),
        ("postgres://u:p@h/b", "postgresql+psycopg://u:p@h/b"),
        ("postgresql+psycopg://u:p@h/b", "postgresql+psycopg://u:p@h/b"),
    ],
)
def test_url_sqlalchemy_cambia_el_prefijo_y_deja_el_resto(entrada: str, salida: str) -> None:
    assert url_sqlalchemy(entrada) == salida


def test_url_sqlalchemy_rechaza_otros_motores() -> None:
    with pytest.raises(ValueError, match="postgresql://"):
        url_sqlalchemy("sqlite:///x.db")


@pytest.mark.criterio("RF-BD-027.CA1")
def test_config_de_alembic_lleva_la_url_de_migraciones_y_la_ubicacion(tmp_path: Path) -> None:
    config = config_de_alembic("postgresql://abasto_migraciones:x@127.0.0.1:5432/abasto")
    assert config.attributes["url"] == "postgresql+psycopg://abasto_migraciones:x@127.0.0.1:5432/abasto"
    assert config.config_file_name == str(RUTA_ALEMBIC_INI)
    assert Path(config.get_main_option("script_location") or "") == RUTA_MIGRACIONES
    copia = tmp_path / "con%porcentaje"
    assert Path(config_de_alembic("postgresql://u:x@h/b", copia).get_main_option("script_location") or "") == copia
