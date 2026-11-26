"""Aislamiento de la exportación completa: lo de B nunca sale en el ZIP de A, con todas las tablas sembradas (06 RF-SEG-032)."""

import asyncio
import io
import re
import zipfile
from collections.abc import Iterator
from uuid import UUID, uuid4

import psycopg
import pytest
from datos.dos_empresas import DosEmpresas, EmpresaDelConjunto, construir_dos_empresas
from utiles_bd import UrlsBase, config_hacia

from abasto_api.bd import adaptador
from abasto_api.bd.adaptador import TODAS, ActorTipo, ContextoC7, Motores, RolContexto, crear_motores
from abasto_api.claves import ClavesPlataforma
from abasto_api.config import Configuracion
from abasto_api.empresas.exportacion import (
    TABLAS_EXPORTADAS,
    TABLAS_FUERA,
    Columna,
    columnas_que_salen,
    exportar_empresa,
    expresion_de_celda,
)
from abasto_api.errores import ErrorAbasto

_TABLAS = (
    "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace JOIN pg_attribute a ON a.attrelid = c.oid "
    "WHERE n.nspname = 'abasto' AND c.relkind IN ('r', 'p') AND a.attname = 'empresa_id' AND NOT a.attisdropped"
)


@pytest.fixture
def dos(base_desechable: UrlsBase, config_migrada: Configuracion) -> Iterator[tuple[UrlsBase, DosEmpresas, Motores]]:
    motores = crear_motores(config_hacia(config_migrada, base_desechable), ClavesPlataforma.por_defecto())
    yield base_desechable, construir_dos_empresas(base_desechable), motores

    async def cerrar() -> None:
        await motores.api.dispose()
        await motores.trabajador.dispose()

    with asyncio.Runner(loop_factory=adaptador.fabrica_de_bucle) as ejecutor:
        ejecutor.run(cerrar())


def _contexto(empresa_id: UUID | None, usuario_id: UUID, *, plataforma: bool = False) -> ContextoC7:
    return ContextoC7(
        empresa_id=empresa_id,
        usuario_id=usuario_id,
        rol=RolContexto.PLATAFORMA if plataforma else RolContexto.ADMINISTRADOR,
        sucursal_ids=TODAS,
        acceso_soporte_id=None,
        es_plataforma=plataforma,
        actor_tipo=ActorTipo.SUPER_ADMIN if plataforma else ActorTipo.USUARIO,
        solicitud_id=str(uuid4()),
    )


async def _zip(motores: Motores, empresa: EmpresaDelConjunto) -> tuple[str, dict[str, int]]:
    lista = await exportar_empresa(motores.api, _contexto(empresa.id, empresa.administrador))
    with zipfile.ZipFile(io.BytesIO(b"".join(lista.trozos()))) as z:
        return "\n".join(z.read(n).decode("utf-8-sig") for n in z.namelist()), lista.filas


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-032.CA1")
def test_cada_tabla_con_empresa_sale_o_queda_fuera_con_motivo(conexion_migrada) -> None:
    catalogo = {str(t) for (t,) in conexion_migrada.execute(_TABLAS).fetchall()}
    assert {t.tabla for t in TABLAS_EXPORTADAS} - {"empresa"} | set(TABLAS_FUERA) == catalogo


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-032.CA4")
def test_las_columnas_que_salen_no_tienen_nombre_de_secreto(conexion_migrada) -> None:
    sospechosa = re.compile(r"token|hash|secret|credencial|cifrad|contrase|passw|p256|endpoint|huella")
    salen = set()
    for tabla in TABLAS_EXPORTADAS:
        columnas = [
            Columna(str(n), str(t), "U")
            for n, t in conexion_migrada.execute(
                "SELECT attname, format_type(atttypid, atttypmod) FROM pg_attribute WHERE attrelid = %s::regclass "
                "AND attnum > 0 AND NOT attisdropped",
                (f"abasto.{tabla.tabla}",),
            ).fetchall()
        ]
        assert set(tabla.sin) <= {c.nombre for c in columnas}, tabla.tabla
        salen |= {f"{tabla.tabla}.{c.nombre}" for c in columnas_que_salen(columnas, tabla)}
    assert {c for c in salen if sospechosa.search(c)} == set()


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-032.CA4")
async def test_el_zip_de_a_no_trae_ningun_id_de_b(dos: tuple[UrlsBase, DosEmpresas, Motores]) -> None:
    base, datos, motores = dos
    with psycopg.connect(base.admin, autocommit=True) as con:
        ids = {}
        for empresa in (datos.a, datos.b):
            ids[empresa.id] = {str(empresa.id), str(empresa.administrador)}
            for tabla in (t.tabla for t in TABLAS_EXPORTADAS if t.tabla not in ("empresa", "membresia_sucursal")):
                filas = con.execute(f"SELECT id FROM abasto.{tabla} WHERE empresa_id = %s", (empresa.id,)).fetchall()  # noqa: S608
                ids[empresa.id] |= {str(f[0]) for f in filas}
    for propia, ajena in ((datos.a, datos.b), (datos.b, datos.a)):
        contenido, conteo = await _zip(motores, propia)
        assert str(propia.id) in contenido and conteo["empresa.csv"] == 1
        for nombre in ("producto.csv", "venta.csv", "orden_compra.csv", "recepcion_linea.csv", "traslado.csv", "auditoria.csv"):
            assert conteo[nombre] > 0, nombre
        assert {i for i in ids[ajena.id] if i in contenido} == set()


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-032.CA4")
async def test_sin_empresa_o_desde_la_plataforma_no_hay_exportacion(dos: tuple[UrlsBase, DosEmpresas, Motores]) -> None:
    _base, datos, motores = dos
    with pytest.raises(ErrorAbasto):
        await exportar_empresa(motores.api, _contexto(None, datos.semilla.super_admin, plataforma=True))
    with pytest.raises(ErrorAbasto):  # una empresa que no existe: la RLS no muestra ni su fila
        await exportar_empresa(motores.api, _contexto(uuid4(), datos.a.administrador))


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-016.CA1", "RF-SEG-016.CA6")
def test_las_celdas_neutralizan_formulas_y_conservan_los_numeros(conexion_migrada) -> None:
    def celda(valor: object, columna: Columna, tipo: str) -> object:
        fila = conexion_migrada.execute(
            f"SELECT {expresion_de_celda(columna)} FROM (SELECT CAST(%s AS {tipo}) AS x) t".replace("%s", "{v}").format(v="%s"),
            (valor,),
        ).fetchone()
        assert fila is not None
        return fila[0]

    texto = Columna("x", "text", "S")
    formulas = (
        '=HYPERLINK("http://x","y")',
        "+1",
        "-1+2",
        "@SUM(A1)",
        "\t=1",
        "\r=1",
        "\n=1",
        "  =1+1",
        "＝1",
        "＋1",
        "－1",
        "＠x",
    )
    for formula in formulas:
        neutra = celda(formula, texto, "text")
        assert isinstance(neutra, str) and neutra.startswith("'") and neutra.replace("'", "") == formula, formula
    # Dentro de una celda, después de un separador o de un salto: si la planilla parte mal el CSV, ese trozo es otra celda.
    for incrustada, segura in (
        ("a;=1+1", "a;'=1+1"),
        ("a,+1", "a,'+1"),
        ("a\t@x", "a\t'@x"),
        ("a\r\n=1", "a\r\n'=1"),
        ("a\n  -1", "a\n  '-1"),
        ('x";"=cmd|/c calc', 'x";"\'=cmd|/c calc'),
        ('"=1', "'\"=1"),
        ("a;=1;=2", "a;'=1;'=2"),
        ("a;;=1", "a;;'=1"),
    ):
        assert celda(incrustada, texto, "text") == segura, incrustada
    for normal in ("Clavo 2-1", "http://x", "", "a\tb"):
        assert celda(normal, texto, "text") == normal
    assert celda("=1", Columna("x", "correo", "S"), "text") == "'=1"  # un tipo desconocido se trata como texto libre
    assert celda(["-1"], Columna("x", "_text", "A"), "text[]") == "{-1}"
    assert celda("-5.50", Columna("x", "numeric", "N"), "numeric") == "-5,50"
    assert celda(True, Columna("x", "bool", "B"), "boolean") == "sí"
    assert celda(None, Columna("x", "bool", "B"), "boolean") is None
    instante = celda("2026-11-24T15:00:00Z", Columna("x", "timestamptz", "D"), "timestamptz")
    assert instante == "2026-11-24 12:00:00"
