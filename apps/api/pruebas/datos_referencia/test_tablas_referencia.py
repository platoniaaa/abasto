"""Forma de las tablas de referencia: RLS, privilegios, trigger, listado de plataforma y lectores de la especificación."""

import psycopg
import pytest
from utiles_bd import urls_base
from utiles_especificacion import claves_p_de_00, entidades_canonicas, secciones_de_tablas_07, transiciones_de_00

from abasto_api.modelos import Base
from infra.rutas import RAIZ_REPO, RUTA_00, RUTA_07

TABLAS = ("plan", "configuracion_plataforma", "feriado", "transicion_permitida")
_ESCRITURA_DE_PLATAFORMA = {
    "plan": [("plan_plataforma_inserta", "INSERT", "{abasto_api}")],
    "configuracion_plataforma": [("configuracion_plataforma_plataforma_inserta", "INSERT", "{abasto_api}")],
    "feriado": [
        ("feriado_plataforma_inserta", "INSERT", "{abasto_api}"),
        ("feriado_plataforma_cambia", "UPDATE", "{abasto_api}"),
    ],
}


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-027.CA3")
# Atada a la cabeza: la rama agregó a propósito las políticas de escritura de plataforma para `abasto_api` (B1 Tarea 3,
# 07 RF-BD-006.CA1); una referencia anterior que solo espera la de lectura no mide compatibilidad del código viejo.
@pytest.mark.cabeza_propia
@pytest.mark.parametrize("tabla", TABLAS)
def test_rls_forzada_y_lectura_global(conexion_migrada, tabla: str) -> None:
    activada, forzada = conexion_migrada.execute(
        "SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE oid = to_regclass(%s)", (f"abasto.{tabla}",)
    ).fetchone()
    assert (activada, forzada) == (True, True)
    politicas = conexion_migrada.execute(
        "SELECT policyname, cmd, roles::text FROM pg_policies WHERE schemaname = 'abasto' AND tablename = %s", (tabla,)
    ).fetchall()
    # Desde la Tarea 3 de B1 (07 RF-BD-006.CA1) la escritura de plataforma es de `abasto_api`: `plan` y `configuracion_plataforma`
    # solo insertan (versiones), `feriado` también cambia, y `transicion_permitida` solo la cambian las migraciones.
    esperadas = [(f"{tabla}_lectura_global", "SELECT", "{abasto_api,abasto_worker}"), *_ESCRITURA_DE_PLATAFORMA.get(tabla, [])]
    assert sorted(politicas) == sorted(esperadas)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-027.CA3")
@pytest.mark.parametrize("tabla", TABLAS)
def test_la_api_lee_y_no_escribe(base_migrada, tabla: str) -> None:
    with psycopg.connect(base_migrada.api, autocommit=True) as conexion:
        filas = conexion.execute(f"SELECT count(*) FROM abasto.{tabla}").fetchone()
        assert filas is not None and filas[0] > 0
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conexion.execute(f"DELETE FROM abasto.{tabla}")


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-001.CA7")
def test_tipos_de_fecha_e_instante_de_las_tablas(conexion_migrada) -> None:
    filas = conexion_migrada.execute(
        "SELECT table_name, column_name, data_type FROM information_schema.columns "
        "WHERE table_schema = 'abasto' AND table_name = ANY(%s)",
        (list(TABLAS),),
    ).fetchall()
    por_columna = {(tabla, columna): tipo for tabla, columna, tipo in filas}
    assert por_columna[("feriado", "fecha")] == "date"
    instantes = {"vigente_desde", "creado_en", "actualizado_en"}
    presentes = {k: v for k, v in por_columna.items() if k[1] in instantes}
    # Toda columna de instante es timestamptz; `transicion_permitida` (07 §3.4.8) no lleva columnas de instante.
    assert {t for t, c in presentes if c == "creado_en"} == {"plan", "configuracion_plataforma", "feriado"}
    assert {("plan", "vigente_desde"), ("configuracion_plataforma", "vigente_desde")} <= set(presentes)
    assert set(presentes.values()) == {"timestamp with time zone"}
    # Ninguna columna de las cuatro tablas usa `timestamp` sin zona.
    assert "timestamp without time zone" not in set(por_columna.values())


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-001.CA5")
def test_feriado_marca_la_actualizacion(conexion_desechable) -> None:
    antes = conexion_desechable.execute("SELECT revision FROM abasto.feriado WHERE fecha = '2026-09-18'").fetchone()
    conexion_desechable.execute("UPDATE abasto.feriado SET nombre = 'Fiestas Patrias' WHERE fecha = '2026-09-18'")
    despues = conexion_desechable.execute("SELECT revision FROM abasto.feriado WHERE fecha = '2026-09-18'").fetchone()
    assert (antes, despues) == ((1,), (2,))


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-029.CA3")
def test_revision_de_datos_deja_el_rol_del_dueno(base_migrada) -> None:
    with psycopg.connect(urls_base(base_migrada.nombre).migraciones, autocommit=True) as conexion:
        assert conexion.execute("SELECT version_num FROM abasto.alembic_version").fetchone() is not None


@pytest.mark.criterio("RF-BD-006.CA8")
def test_tablas_sin_empresa_figuran_en_tablas_plataforma() -> None:
    listadas = {
        linea.split("\t")[0]
        for linea in (RAIZ_REPO / "infra" / "sql" / "tablas_plataforma.txt").read_text(encoding="utf-8").splitlines()
        if linea.strip()
    }
    assert {t.name for t in Base.metadata.tables.values() if "empresa_id" not in t.c} <= listadas
    assert {"alembic_version", *TABLAS} <= listadas


@pytest.mark.criterio("RF-BD-001.CA2")
def test_modelos_declaran_su_modulo() -> None:
    assert {t.name: t.info for t in Base.metadata.tables.values()} == {
        "compra_calzada": {"modulo": "compras"},
        "solicitud_sucursal": {"modulo": "compras"},
        "plan": {"modulo": "plataforma"},
        "configuracion_plataforma": {"modulo": "plataforma"},
        "feriado": {"modulo": "maestros"},
        "transicion_permitida": {"modulo": "tecnicas"},
        "usuario": {"modulo": "plataforma"},
        "empresa": {"modulo": "plataforma"},
        **{
            tabla: {"modulo": "plataforma"}
            for tabla in (
                "sucursal",
                "membresia",
                "membresia_sucursal",
                "invitacion",
                "plan_asignado",
                "preferencia_aviso",
                "solicitud_plan_pago",
                "agenda_configuracion",
                "agenda_franja",
                "agenda_bloqueo",
                "plantilla_whatsapp_aprobada",
                "reunion",
                "cobro",
                "acceso_soporte",
                "alerta_plataforma",
                "cambio_correo",
                "auditoria",
                "notificacion",
            )
        },
        "clave_idempotencia": {"modulo": "tecnicas"},
        "envio_correo": {"modulo": "operacion"},
        # Flujo de compra y Abasto (prototipo que pasa a la definitiva).
        "consumo_ia": {"modulo": "abastin"},
        "conversacion": {"modulo": "abastin"},
        "mensaje": {"modulo": "abastin"},
        "onboarding": {"modulo": "abastin"},
        "integracion_plan_pago": {"modulo": "plataforma"},
        "resultado_traslado": {"modulo": "motor"},
        "resumen_empresa": {"modulo": "tecnicas"},
        "foto_stock": {"modulo": "cargas"},
        "venta": {"modulo": "cargas"},
        "orden_compra": {"modulo": "compras"},
        "orden_compra_linea": {"modulo": "compras"},
        "orden_compra_pregunta_recepcion": {"modulo": "compras"},
        "recepcion": {"modulo": "compras"},
        "recepcion_linea": {"modulo": "compras"},
        "producto": {"modulo": "maestros"},
        "producto_proveedor": {"modulo": "maestros"},
        "proveedor": {"modulo": "maestros"},
        "ajuste_manual": {"modulo": "motor"},
        "corrida_motor": {"modulo": "motor"},
        "resultado_motor": {"modulo": "motor"},
        "traslado": {"modulo": "compras"},
        "traslado_linea": {"modulo": "compras"},
        "carga_previa": {"modulo": "cargas"},
        "carga_parte": {"modulo": "cargas"},
        "reserva_ia": {"modulo": "abastin"},
        "canal_persona": {"modulo": "plataforma"},
        "dispositivo_conocido": {"modulo": "plataforma"},
        "suscripcion_push": {"modulo": "plataforma"},
        "aviso_canal": {"modulo": "abastin"},
        "canal_preferido": {"modulo": "abastin"},
        "pregunta_compra": {"modulo": "abastin"},
        "matutino_persona": {"modulo": "abastin"},
        "respaldo_ejecucion": {"modulo": "operacion"},
        "mapeo_columna": {"modulo": "cargas"},
        "conector": {"modulo": "cargas"},
        "conector_ejecucion": {"modulo": "cargas"},
        "traslado_recepcion": {"modulo": "compras"},
        "comprometido": {"modulo": "cargas"},
        "producto_equivalencia": {"modulo": "maestros"},
        "politica_asignada": {"modulo": "motor"},
        "configuracion_motor": {"modulo": "motor"},
    }


@pytest.mark.criterio("RF-BD-002.CA1")
def test_lector_de_transiciones_cubre_00() -> None:
    transiciones = transiciones_de_00(RUTA_00)
    assert ("onboarding", "_nueva", "no_aplica") in transiciones
    assert ("onboarding", "no_aplica", "en_curso") in transiciones
    assert ("carga_archivo", "recibida", "rechazada") in transiciones
    assert ("membresia", "desactivada", "activa") in transiciones
    assert ("empresa", "por_eliminar", "activa") in transiciones
    assert {t[0] for t in transiciones} >= {
        "orden_compra",
        "traslado",
        "carga_archivo",
        "corrida_motor",
        "empresa",
        "exportacion",
    }
    # Cada entidad tiene al menos un estado inicial (RF-BD-002.CA3).
    assert {t[0] for t in transiciones} == {t[0] for t in transiciones if t[1] == "_nueva"}


@pytest.mark.criterio("RF-BD-029.CA1")
def test_lectores_de_00_y_07() -> None:
    claves = claves_p_de_00(RUTA_00)
    assert "tasa_*" not in claves
    assert {
        "iva_tasa",
        "retencion_incidente_anios",
        "codigos_respaldo_2fa_cantidad",
        "correo_oc_quejas_ventana_dias_corridos",
    } <= claves
    assert {"plan", "feriado", "transicion_permitida", "orden_compra"} <= entidades_canonicas(RUTA_00)
    secciones = secciones_de_tablas_07(RUTA_07)
    assert (secciones["plan"], secciones["feriado"], secciones["transicion_permitida"]) == ("3.4.1", "3.4.2", "3.4.8")
