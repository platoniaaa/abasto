"""Batería de aislamiento con dos empresas (Tarea 6 de B1, adaptada al prototipo).

Siembra A y B con filas en todas las tablas de `abasto` con `empresa_id` (`datos/dos_empresas.py`) y prueba, tabla por tabla y con
los dos roles en ejecución, que en contexto de A no se lee, inserta, actualiza ni borra nada de B; que el Encargado de A1 no ve
ni toca filas de A2; y que el soporte de solo lectura en A lee pero no escribe. La lista de tablas sale del catálogo: una tabla
nueva con `empresa_id` sin fábrica hace fallar `test_cada_tabla_con_empresa_tiene_fabrica`.
"""

import os
import uuid
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import psycopg
import pytest
from datos.dos_empresas import FABRICAS, DosEmpresas, construir_dos_empresas
from psycopg import sql
from psycopg.types.json import Jsonb
from utiles_bd import UrlsBase, urls_base

from infra.local.bd_local import borrar_base, crear_base

_FIJAR = (
    "SELECT app.fijar_contexto(%(empresa_id)s::uuid, %(usuario_id)s::uuid, %(rol)s::text, %(sucursal_ids)s::text, "
    "%(acceso_soporte_id)s::uuid, %(es_plataforma)s::boolean, %(actor_tipo)s::text, 'bateria')"
)
_COLUMNA_SUCURSAL = r"^sucursal(_[a-z]+)?_id$"

# Tablas hijas sin columna de sucursal que heredan la restricción del Encargado por su padre (política `<t>_padre`).
_HIJAS_DE_SUCURSAL = {
    "orden_compra_linea": "SELECT l.id FROM abasto.orden_compra_linea l JOIN abasto.orden_compra o ON o.id = l.orden_compra_id "
    "WHERE o.sucursal_destino_id = %s",
    "recepcion_linea": "SELECT l.id FROM abasto.recepcion_linea l JOIN abasto.recepcion r ON r.id = l.recepcion_id "
    "WHERE r.sucursal_id = %s",
    "ajuste_manual": "SELECT a.id FROM abasto.ajuste_manual a JOIN abasto.resultado_motor r ON r.id = a.resultado_motor_id "
    "WHERE r.sucursal_id = %s",
}
# Filas de plataforma: ni el Administrador ni el soporte de la empresa las leen (solo `plataforma`).
_SOLO_PLATAFORMA = {"alerta_plataforma", "integracion_plan_pago"}
# Filas por usuario: el soporte no las lee aunque sean de la empresa que lo autorizó.
_SOLO_DEL_USUARIO = {"clave_idempotencia", "notificacion", "suscripcion_push"}

TABLAS = tuple(sorted(FABRICAS))


@dataclass(frozen=True)
class Resultado:
    filas: int | None
    valor: object
    sqlstate: str | None


@dataclass(frozen=True)
class Contexto:
    empresa_id: UUID
    usuario_id: UUID | None
    rol: str
    sucursal_ids: str = "todas"
    acceso_soporte_id: UUID | None = None
    actor_tipo: str = "usuario"


@dataclass(frozen=True)
class Mundo:
    urls: UrlsBase
    datos: DosEmpresas

    def url(self, rol_bd: str) -> str:
        return self.urls.api if rol_bd == "api" else self.urls.trabajador


@pytest.fixture(scope="session")
def mundo(base_migrada: UrlsBase, conexion_admin: psycopg.Connection[Any]) -> Iterator[Mundo]:
    """Una copia de la plantilla migrada con las dos empresas sembradas; todas las pruebas deshacen lo que hacen."""
    nombre = f"abasto_dos_{uuid.uuid4().hex[:8]}"
    url_admin = os.environ["BD_ADMIN_URL"]
    crear_base(url_admin, nombre, plantilla=base_migrada.nombre)
    try:
        urls = urls_base(nombre)
        yield Mundo(urls, construir_dos_empresas(urls))
    finally:
        borrar_base(url_admin, nombre)


def _columna(tabla: str) -> str:
    return "id" if tabla == "empresa" else "empresa_id"


def intentar(url: str, ctx: Contexto, sentencia: sql.Composable | str, parametros: Sequence[object] = ()) -> Resultado:
    """Ejecuta `sentencia` en el contexto `ctx` y siempre deshace; un error de la base vuelve como `sqlstate`."""
    with psycopg.connect(url) as con:
        try:
            con.execute(_FIJAR, {**ctx.__dict__, "es_plataforma": False})
            cursor = con.execute(sentencia, parametros)  # type: ignore[arg-type]
            valor = cursor.fetchone()[0] if cursor.description else None  # type: ignore[index]
            return Resultado(cursor.rowcount, valor, None)
        except psycopg.Error as error:
            return Resultado(None, None, error.sqlstate)
        finally:
            con.rollback()


def _admin(mundo: Mundo, consulta: str, *parametros: object) -> list[Any]:
    with psycopg.connect(mundo.urls.admin) as con:
        return [f[0] for f in con.execute(consulta, parametros).fetchall()]


def _ids_de(mundo: Mundo, tabla: str, empresa: UUID) -> list[Any]:
    clave = {
        "integracion_plan_pago": "empresa_id",
        "resumen_empresa": "empresa_id",
        "membresia_sucursal": "membresia_id",
        "matutino_persona": "usuario_id",  # PK (empresa_id, usuario_id, dia): sin columna id
    }.get(tabla, "id")
    return _admin(mundo, f"SELECT {clave} FROM abasto.{tabla} WHERE {_columna(tabla)} = %s", empresa)  # noqa: S608


def _ctx_admin_a(mundo: Mundo) -> Contexto:
    s = mundo.datos.semilla
    return Contexto(s.empresa_a, s.admin_a, "administrador")


def _ctx_soporte_a(mundo: Mundo) -> Contexto:
    s = mundo.datos.semilla
    return Contexto(s.empresa_a, s.super_admin, "soporte_lectura", acceso_soporte_id=s.acceso_a, actor_tipo="super_admin")


def _ctx_encargado_a1(mundo: Mundo) -> Contexto:
    s = mundo.datos.semilla
    return Contexto(s.empresa_a, s.encargado_a1, "encargado_sucursal", sucursal_ids="{" + str(s.sucursal_a1) + "}")


def _copia(mundo: Mundo, tabla: str, empresa: UUID) -> sql.Composed:
    """Un `INSERT` que copia una fila de `empresa` con `id` nuevo (si la tabla tiene `id`)."""
    fila = _admin(mundo, f"SELECT to_jsonb(t) FROM abasto.{tabla} t WHERE {_columna(tabla)} = %s LIMIT 1", empresa)[0]  # noqa: S608
    generadas = _admin(
        mundo,
        "SELECT attname FROM pg_attribute WHERE attrelid = %s::regclass AND (attgenerated <> '' OR attidentity = 'a')",
        f"abasto.{tabla}",
    )
    for columna in generadas:
        fila.pop(columna, None)
    if "id" in fila:
        fila["id"] = str(uuid.uuid4())
    columnas = sql.SQL(", ").join(sql.Identifier(c) for c in fila)
    return sql.SQL("INSERT INTO abasto.{t} ({c}) SELECT {c} FROM jsonb_populate_record(NULL::abasto.{t}, {v})").format(
        t=sql.Identifier(tabla), c=columnas, v=sql.Literal(Jsonb(fila))
    )


def _sin_efecto(r: Resultado) -> bool:
    """La escritura falló o no tocó filas."""
    return r.sqlstate is not None or r.filas == 0


# ---------------------------------------------------------------- cobertura


@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-002.CA1")
def test_cada_tabla_con_empresa_tiene_fabrica(mundo: Mundo) -> None:
    del_catalogo = set(
        _admin(
            mundo,
            "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace JOIN pg_attribute a "
            "ON a.attrelid = c.oid WHERE n.nspname = 'abasto' AND c.relkind IN ('r', 'p') AND a.attname = 'empresa_id' "
            "AND NOT a.attisdropped",
        )
    )
    assert set(FABRICAS) == del_catalogo | {"empresa"}


@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-002.CA1")
@pytest.mark.parametrize("tabla", TABLAS)
def test_el_conjunto_tiene_filas_de_las_dos_empresas(mundo: Mundo, tabla: str) -> None:
    assert _ids_de(mundo, tabla, mundo.datos.a.id)
    assert _ids_de(mundo, tabla, mundo.datos.b.id)


@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-002.CA3")
def test_cada_tabla_con_sucursal_esta_en_la_bateria_del_encargado(mundo: Mundo) -> None:
    con_sucursal = set(
        _admin(
            mundo,
            "SELECT DISTINCT table_name FROM information_schema.columns WHERE table_schema = 'abasto' "
            "AND column_name ~ %s AND table_name <> 'sucursal'",
            _COLUMNA_SUCURSAL,
        )
    )
    assert con_sucursal <= set(TABLAS)
    assert con_sucursal == set(_tablas_de_sucursal(mundo))


def _tablas_de_sucursal(mundo: Mundo) -> dict[str, str]:
    """Por tabla, la consulta (como `postgres`) de los ids de una sucursal; las de una columna directa salen del catálogo."""
    filas = _admin(
        mundo,
        "SELECT table_name || ':' || string_agg(column_name, ',') FROM information_schema.columns WHERE table_schema = 'abasto' "
        "AND column_name ~ %s AND table_name <> 'sucursal' GROUP BY table_name",
        _COLUMNA_SUCURSAL,
    )
    consultas: dict[str, str] = {}
    for fila in filas:
        tabla, columnas = fila.split(":")
        clave = "membresia_id" if tabla == "membresia_sucursal" else "id"
        condicion = " AND ".join(f"{c} = %s" for c in columnas.split(","))
        consultas[tabla] = f"SELECT {clave} FROM abasto.{tabla} WHERE {condicion}"  # noqa: S608
    return consultas


# ---------------------------------------------------------------- A no toca B


@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-002.CA2")
@pytest.mark.parametrize("rol_bd", ["api", "trabajador"])
@pytest.mark.parametrize("tabla", TABLAS)
def test_a_no_lee_filas_de_b(mundo: Mundo, tabla: str, rol_bd: str) -> None:
    consulta = sql.SQL("SELECT count(*) FILTER (WHERE {c} <> %s) FROM abasto.{t}").format(
        t=sql.Identifier(tabla), c=sql.Identifier(_columna(tabla))
    )
    r = intentar(mundo.url(rol_bd), _ctx_admin_a(mundo), consulta, (mundo.datos.a.id,))
    assert r.sqlstate in (None, "42501")
    assert r.valor in (0, None)


@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-002.CA2")
@pytest.mark.parametrize("rol_bd", ["api", "trabajador"])
@pytest.mark.parametrize("tabla", TABLAS)
def test_a_no_actualiza_ni_borra_filas_de_b(mundo: Mundo, tabla: str, rol_bd: str) -> None:
    c, t = sql.Identifier(_columna(tabla)), sql.Identifier(tabla)
    b = (mundo.datos.b.id,)
    actualiza = intentar(
        mundo.url(rol_bd), _ctx_admin_a(mundo), sql.SQL("UPDATE abasto.{t} SET {c} = {c} WHERE {c} = %s").format(t=t, c=c), b
    )
    borra = intentar(mundo.url(rol_bd), _ctx_admin_a(mundo), sql.SQL("DELETE FROM abasto.{t} WHERE {c} = %s").format(t=t, c=c), b)
    assert _sin_efecto(actualiza), actualiza
    assert _sin_efecto(borra), borra


@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-002.CA2")
@pytest.mark.parametrize("rol_bd", ["api", "trabajador"])
@pytest.mark.parametrize("tabla", TABLAS)
def test_a_no_inserta_en_b_ni_mueve_sus_filas_a_b(mundo: Mundo, tabla: str, rol_bd: str) -> None:
    url, ctx = mundo.url(rol_bd), _ctx_admin_a(mundo)
    inserta = intentar(url, ctx, _copia(mundo, tabla, mundo.datos.b.id))
    assert inserta.sqlstate is not None, f"{tabla}: A insertó una fila de B"
    mueve = intentar(
        url,
        ctx,
        sql.SQL("UPDATE abasto.{t} SET {c} = %s WHERE {c} = %s").format(
            t=sql.Identifier(tabla), c=sql.Identifier(_columna(tabla))
        ),
        (mundo.datos.b.id, mundo.datos.a.id),
    )
    assert _sin_efecto(mueve), f"{tabla}: A movió {mueve.filas} filas a B"


# ---------------------------------------------------------------- Encargado limitado a su sucursal


def _ids_de_sucursal(mundo: Mundo, tabla: str, sucursal: UUID) -> list[Any]:
    consulta = {**_tablas_de_sucursal(mundo), **_HIJAS_DE_SUCURSAL}[tabla]
    return _admin(mundo, consulta, *([sucursal] * consulta.count("%s")))


_TABLAS_ENCARGADO = (
    "comprometido",
    "foto_stock",
    "membresia_sucursal",
    "orden_compra",
    "orden_compra_pregunta_recepcion",
    "politica_asignada",
    "recepcion",
    "resultado_motor",
    "venta",
    *sorted(_HIJAS_DE_SUCURSAL),
)


@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-002.CA3")
@pytest.mark.parametrize("tabla", _TABLAS_ENCARGADO)
def test_encargado_de_a1_no_ve_ni_toca_a2(mundo: Mundo, tabla: str) -> None:
    s = mundo.datos.semilla
    clave = sql.Identifier("membresia_id" if tabla == "membresia_sucursal" else "id")
    t = sql.Identifier(tabla)
    propias, ajenas = _ids_de_sucursal(mundo, tabla, s.sucursal_a1), _ids_de_sucursal(mundo, tabla, s.sucursal_a2)
    assert propias and ajenas
    url, ctx = mundo.urls.api, _ctx_encargado_a1(mundo)
    contar = sql.SQL("SELECT count(*) FROM abasto.{t} WHERE {k} = ANY(%s)").format(t=t, k=clave)
    assert intentar(url, ctx, contar, (propias,)).valor == len(propias)
    assert intentar(url, ctx, contar, (ajenas,)).valor == 0
    actualiza = intentar(
        url, ctx, sql.SQL("UPDATE abasto.{t} SET empresa_id = empresa_id WHERE {k} = ANY(%s)").format(t=t, k=clave), (ajenas,)
    )
    borra = intentar(url, ctx, sql.SQL("DELETE FROM abasto.{t} WHERE {k} = ANY(%s)").format(t=t, k=clave), (ajenas,))
    assert _sin_efecto(actualiza) and _sin_efecto(borra)


@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-002.CA3")
def test_encargado_de_a1_ve_el_traslado_que_lo_toca(mundo: Mundo) -> None:
    """Un traslado entre A1 y A2 lo ven las dos sucursales (política `resultado_traslado_sucursal`)."""
    r = intentar(mundo.urls.api, _ctx_encargado_a1(mundo), "SELECT count(*) FROM abasto.resultado_traslado")
    assert r.valor == len(_ids_de(mundo, "resultado_traslado", mundo.datos.a.id))


@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-002.CA3")
@pytest.mark.parametrize("tabla", ["traslado", "traslado_linea", "traslado_recepcion"])
def test_encargado_de_a1_ve_los_traslados_que_lo_tocan_y_nada_de_b(mundo: Mundo, tabla: str) -> None:
    """El traslado y sus hijas los ven el origen y el destino (política `traslado_sucursal` y `padre`), nunca otra empresa.

    Qué hace cada Encargado sobre el traslado (despachar el origen, recibir el destino) lo revisa la API
    (cuentas/test_traslados.py).
    """
    r = intentar(
        mundo.urls.api, _ctx_encargado_a1(mundo), sql.SQL("SELECT count(*) FROM abasto.{t}").format(t=sql.Identifier(tabla))
    )
    assert r.valor == len(_ids_de(mundo, tabla, mundo.datos.a.id)) > 0


# ---------------------------------------------------------------- soporte de solo lectura


@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-002.CA5")
@pytest.mark.parametrize("tabla", TABLAS)
def test_soporte_de_lectura_lee_a_pero_no_b(mundo: Mundo, tabla: str) -> None:
    t, c = sql.Identifier(tabla), sql.Identifier(_columna(tabla))
    contar = sql.SQL("SELECT count(*) FROM abasto.{t} WHERE {c} = %s").format(t=t, c=c)
    url, ctx = mundo.urls.api, _ctx_soporte_a(mundo)
    de_b = intentar(url, ctx, contar, (mundo.datos.b.id,))
    assert de_b.sqlstate in (None, "42501") and de_b.valor in (0, None)
    if tabla not in _SOLO_PLATAFORMA | _SOLO_DEL_USUARIO:
        assert intentar(url, ctx, contar, (mundo.datos.a.id,)).valor, f"{tabla}: el soporte no lee A"


@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-002.CA5")
@pytest.mark.parametrize("tabla", TABLAS)
def test_soporte_de_lectura_no_escribe_en_a(mundo: Mundo, tabla: str) -> None:
    t, c = sql.Identifier(tabla), sql.Identifier(_columna(tabla))
    url, ctx, a = mundo.urls.api, _ctx_soporte_a(mundo), (mundo.datos.a.id,)
    inserta = intentar(url, ctx, _copia(mundo, tabla, mundo.datos.a.id))
    if tabla != "auditoria":  # el soporte registra `soporte.lectura` (07 RF-BD-021.CA8)
        assert inserta.sqlstate is not None, f"{tabla}: el soporte de lectura insertó"
    assert _sin_efecto(intentar(url, ctx, sql.SQL("UPDATE abasto.{t} SET {c} = {c} WHERE {c} = %s").format(t=t, c=c), a))
    assert _sin_efecto(intentar(url, ctx, sql.SQL("DELETE FROM abasto.{t} WHERE {c} = %s").format(t=t, c=c), a))


# ------------------------------------------------- enlace público del proveedor (rol `sistema` sin persona, en la API)


def _ctx_enlace_proveedor_a(mundo: Mundo) -> Contexto:
    """El contexto de `rutas/proveedor_publico.py`: la empresa del enlace firmado, rol `sistema`, sin persona."""
    return Contexto(mundo.datos.semilla.empresa_a, None, "sistema", actor_tipo="sistema")


@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-002.CA2")
@pytest.mark.parametrize("tabla", TABLAS)
def test_enlace_del_proveedor_de_a_no_lee_ni_toca_b(mundo: Mundo, tabla: str) -> None:
    c, t = sql.Identifier(_columna(tabla)), sql.Identifier(tabla)
    ctx = _ctx_enlace_proveedor_a(mundo)
    lee = intentar(
        mundo.url("api"),
        ctx,
        sql.SQL("SELECT count(*) FILTER (WHERE {c} <> %s) FROM abasto.{t}").format(t=t, c=c),
        (mundo.datos.a.id,),
    )
    assert lee.sqlstate in (None, "42501") and lee.valor in (0, None)
    actualiza = intentar(
        mundo.url("api"), ctx, sql.SQL("UPDATE abasto.{t} SET {c} = {c} WHERE {c} = %s").format(t=t, c=c), (mundo.datos.b.id,)
    )
    assert _sin_efecto(actualiza), actualiza
