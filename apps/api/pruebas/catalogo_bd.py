"""Batería de catálogo de Postgres: reglas de estructura que todo esquema `abasto` migrado debe cumplir.

Cada función lee el catálogo con la conexión que recibe y devuelve la lista (ordenada) de `Hallazgo`: vacía si la regla se cumple.
Cumple 06 RF-PRU-001 (CA1, CA2, CA3 y CA7) y 07 RNF-BD-002 (CA1, CA3 y CA4), RF-BD-001 (CA1, CA3, CA7 y CA8) y RF-BD-003.CA8.
La batería de roles y privilegios (Tarea 6) agrega sus funciones en este mismo módulo.
"""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import psycopg
from sqlalchemy.dialects.postgresql import JSONB

from abasto_api.modelos import Base

ESQUEMA = "abasto"

# 07 RF-BD-001.CA1: las tablas y columnas del esquema se escriben solo con estos caracteres.
_NOMBRE_VALIDO = re.compile(r"^[a-z0-9_]+$")
# 07 RF-BD-001.CA3: "Prohibido `_dias` solo": se usa `_dias_habiles` o `_dias_corridos`.
_DIAS_SOLO = re.compile(r"_dias$")
# 06 RF-SEG-001.CA4: `sucursal_id`, `sucursal_destino_id`, `sucursal_origen_id`.
_COLUMNA_DE_SUCURSAL = re.compile(r"^sucursal(_[a-z]+)?_id$")
_MESES = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)
_MES_EN_NOMBRE = re.compile(rf"(^|_)({'|'.join(_MESES)})(_|$)")
_EMPRESA_ACTUAL = re.compile(r"^(app\.)?empresa_actual\(\)$")

# 06 RF-PRU-001.CA3: únicas tablas cuyo `empresa_id` admite nulos.
_TABLAS_CON_EMPRESA_NULA = frozenset({"auditoria", "clave_idempotencia"})
_TABLA_EMPRESA = "empresa"

_TABLAS_Y_VISTAS = ("r", "p", "v", "m", "f")


@dataclass(frozen=True, order=True)
class Hallazgo:
    """Una infracción: la regla, el objeto (`abasto.tabla[.columna|.política|.restricción]`) y el porqué."""

    regla: str
    objeto: str
    detalle: str


def _tablas(con: psycopg.Connection[Any], relkinds: tuple[str, ...] = ("r", "p")) -> list[tuple[int, str, bool, bool]]:
    """`(oid, nombre, RLS activada, RLS forzada)` de cada tabla (o vista) del esquema `abasto`."""
    filas = con.execute(
        "SELECT c.oid::int, c.relname, c.relrowsecurity, c.relforcerowsecurity FROM pg_class c "
        "JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = %s AND c.relkind = ANY(%s) ORDER BY c.relname",
        (ESQUEMA, list(relkinds)),
    ).fetchall()
    return [(oid, nombre, activada, forzada) for oid, nombre, activada, forzada in filas]


def _columnas(con: psycopg.Connection[Any], relkinds: tuple[str, ...] = ("r", "p")) -> list[tuple[int, str, int, str]]:
    """`(oid de la tabla, tabla, número de columna, columna)` de cada columna viva del esquema `abasto`."""
    filas = con.execute(
        "SELECT c.oid::int, c.relname, a.attnum::int, a.attname FROM pg_attribute a "
        "JOIN pg_class c ON c.oid = a.attrelid JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE n.nspname = %s AND c.relkind = ANY(%s) AND a.attnum > 0 AND NOT a.attisdropped ORDER BY c.relname, a.attnum",
        (ESQUEMA, list(relkinds)),
    ).fetchall()
    return [(oid, tabla, numero, columna) for oid, tabla, numero, columna in filas]


def _tablas_con_empresa(con: psycopg.Connection[Any]) -> dict[int, tuple[str, int]]:
    """`oid → (tabla, número de la columna empresa_id)` de las tablas de `abasto` que la tienen."""
    return {oid: (tabla, numero) for oid, tabla, numero, columna in _columnas(con) if columna == "empresa_id"}


def tablas_sin_rls_forzada(con: psycopg.Connection[Any]) -> list[Hallazgo]:
    """Tabla de `abasto` sin `relrowsecurity` y `relforcerowsecurity` verdaderos (06 RF-PRU-001.CA1; 07 RF-BD-003.CA8)."""
    return sorted(
        Hallazgo("rls_forzada", f"{ESQUEMA}.{nombre}", f"activada={activada}, forzada={forzada}")
        for _, nombre, activada, forzada in _tablas(con)
        if not (activada and forzada)
    )


def _leer_lista(ruta: Path) -> dict[str, str]:
    """`nombre → justificación` de un archivo de líneas `nombre<TAB>justificación`; ignora las vacías y las que parten con `#`."""
    lista: dict[str, str] = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        if not linea.strip() or linea.lstrip().startswith("#"):
            continue
        nombre, _, justificacion = linea.partition("\t")
        lista[nombre.strip()] = justificacion.strip()
    return lista


def tablas_sin_empresa_no_listadas(con: psycopg.Connection[Any], lista: Path) -> list[Hallazgo]:
    """Tabla de `abasto` sin `empresa_id` que no figura en `lista` o figura sin justificación (06 RF-PRU-001.CA2)."""
    listadas = _leer_lista(lista)
    con_empresa = {tabla for tabla, _ in _tablas_con_empresa(con).values()}
    return sorted(
        Hallazgo(
            "tabla_sin_justificar",
            f"{ESQUEMA}.{nombre}",
            "no figura en la lista" if nombre not in listadas else "sin justificación",
        )
        for _, nombre, _, _ in _tablas(con)
        if nombre not in con_empresa and not listadas.get(nombre)
    )


def empresa_id_mal_definida(con: psycopg.Connection[Any]) -> list[Hallazgo]:
    """`empresa_id` con otro valor por defecto, que admite nulos o sin FK a `empresa` (06 RF-PRU-001.CA3).

    Decisión 5 del plan: "tiene valor por defecto" se lee como "tiene uno distinto de `app.empresa_actual()`" (el de 07 [T]).
    """
    hallazgos: list[Hallazgo] = []
    filas = con.execute(
        "SELECT c.oid::int, c.relname, a.attnum::int, a.attnotnull, pg_get_expr(d.adbin, d.adrelid) FROM pg_attribute a "
        "JOIN pg_class c ON c.oid = a.attrelid JOIN pg_namespace n ON n.oid = c.relnamespace "
        "LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum "
        "WHERE n.nspname = %s AND c.relkind IN ('r', 'p') AND a.attname = 'empresa_id' AND NOT a.attisdropped",
        (ESQUEMA,),
    ).fetchall()
    # FK de una sola columna hacia `abasto.empresa (id)`: (tabla hija, número de columna).
    con_fk_a_empresa = {
        (hija, columnas[0])
        for hija, columnas in con.execute(
            "SELECT k.conrelid::int, k.conkey FROM pg_constraint k JOIN pg_attribute a ON a.attrelid = k.confrelid "
            "AND a.attname = 'id' AND NOT a.attisdropped WHERE k.contype = 'f' AND k.confrelid = to_regclass(%s) "
            "AND k.confkey = ARRAY[a.attnum]",
            (f"{ESQUEMA}.{_TABLA_EMPRESA}",),
        ).fetchall()
        if len(columnas) == 1
    }
    for oid, tabla, numero, no_nula, defecto in filas:
        objeto = f"{ESQUEMA}.{tabla}"
        if defecto is not None and not _EMPRESA_ACTUAL.match(defecto.replace(" ", "")):
            hallazgos.append(Hallazgo("empresa_id_defecto", objeto, f"valor por defecto: {defecto}"))
        if not no_nula and tabla not in _TABLAS_CON_EMPRESA_NULA:
            hallazgos.append(Hallazgo("empresa_id_nulo", objeto, "empresa_id admite nulos"))
        if (oid, numero) not in con_fk_a_empresa:
            hallazgos.append(Hallazgo("empresa_id_sin_fk", objeto, f"sin clave foránea a {ESQUEMA}.{_TABLA_EMPRESA}"))
    return sorted(hallazgos)


def politicas_de_empresa_faltantes(con: psycopg.Connection[Any]) -> list[Hallazgo]:
    """Política del patrón de 07 RF-BD-005 que le falta a una tabla con `empresa_id` o a `empresa` (06 RF-PRU-001.CA1 y CA7).

    A toda tabla con `empresa_id` le exige `<t>_empresa`, `<t>_soporte` y `<t>_soporte_borra`, y `<t>_sucursal` si alguna
    columna es de sucursal (`sucursal_id`, `sucursal_destino_id`...). A `empresa`, que no tiene `empresa_id` sino `id`
    (07 §3.3.5, Esp de RF-BD-006.CA2), le exige `empresa_empresa` (`id = app.empresa_actual()`) y `empresa_plataforma`
    (contexto de plataforma). Solo comprueba que existan: el texto se compara desde B1 (decisión 6).
    """
    existentes: dict[str, set[str]] = {}
    for tabla, politica in con.execute(
        "SELECT tablename, policyname FROM pg_policies WHERE schemaname = %s", (ESQUEMA,)
    ).fetchall():
        existentes.setdefault(tabla, set()).add(politica)
    columnas_por_tabla: dict[str, list[str]] = {}
    for _, tabla, _, columna in _columnas(con):
        columnas_por_tabla.setdefault(tabla, []).append(columna)
    requeridas_por_tabla: dict[str, list[str]] = {}
    for tabla, _ in _tablas_con_empresa(con).values():
        requeridas = [f"{tabla}_empresa", f"{tabla}_soporte", f"{tabla}_soporte_borra"]
        if any(_COLUMNA_DE_SUCURSAL.match(c) for c in columnas_por_tabla[tabla]):
            requeridas.append(f"{tabla}_sucursal")
        requeridas_por_tabla[tabla] = requeridas
    if any(nombre == _TABLA_EMPRESA for _, nombre, _, _ in _tablas(con)):
        requeridas_por_tabla[_TABLA_EMPRESA] = [f"{_TABLA_EMPRESA}_empresa", f"{_TABLA_EMPRESA}_plataforma"]
    hallazgos: list[Hallazgo] = []
    for tabla, requeridas in requeridas_por_tabla.items():
        hallazgos.extend(
            Hallazgo("politica_faltante", f"{ESQUEMA}.{tabla}.{politica}", "la tabla no la tiene")
            for politica in requeridas
            if politica not in existentes.get(tabla, set())
        )
    return sorted(hallazgos)


def fks_sin_empresa(con: psycopg.Connection[Any]) -> list[Hallazgo]:
    """FK entre dos tablas con `empresa_id` que no lleva `empresa_id` en ambos lados (07 RF-BD-008.CA1; 06 RF-PRU-001.CA7)."""
    con_empresa = _tablas_con_empresa(con)
    filas = con.execute(
        "SELECT k.conrelid::int, k.confrelid::int, c.relname, k.conname, k.conkey, k.confkey FROM pg_constraint k "
        "JOIN pg_class c ON c.oid = k.conrelid JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE k.contype = 'f' AND n.nspname = %s",
        (ESQUEMA,),
    ).fetchall()
    hallazgos: list[Hallazgo] = []
    for hija, padre, tabla, restriccion, columnas_hija, columnas_padre in filas:
        if hija not in con_empresa or padre not in con_empresa:
            continue
        pares_de_columnas = set(zip(columnas_hija, columnas_padre, strict=True))
        if (con_empresa[hija][1], con_empresa[padre][1]) not in pares_de_columnas:
            hallazgos.append(
                Hallazgo("fk_sin_empresa", f"{ESQUEMA}.{tabla}.{restriccion}", "la clave foránea no incluye empresa_id")
            )
    return sorted(hallazgos)


def _nombra_entidad(columna: str, entidades: set[str]) -> bool:
    """`True` si lo que antecede a `_id` es una entidad de 00 §5 o empieza con una (`sucursal_destino_id` nombra a `sucursal`)."""
    partes = columna.removesuffix("_id").split("_")
    return any("_".join(partes[:i]) in entidades for i in range(1, len(partes) + 1))


def columnas_id_sin_fk(con: psycopg.Connection[Any], entidades: set[str], externos: Path) -> list[Hallazgo]:
    """Columna `*_id` que nombra una entidad de 00 §5 y no tiene clave foránea, salvo las de `externos` (06 RF-PRU-001.CA7).

    `externos` lista `tabla.columna` por línea, con su justificación tras un tabulador (por ejemplo, el id de mensaje del correo);
    una fila sin justificación no exime la columna y además se reporta.
    """
    justificadas = _leer_lista(externos)
    exentas = {clave for clave, justificacion in justificadas.items() if justificacion}
    con_fk = {
        (oid, numero)
        for oid, columnas in con.execute(
            "SELECT k.conrelid::int, k.conkey FROM pg_constraint k JOIN pg_class c ON c.oid = k.conrelid "
            "JOIN pg_namespace n ON n.oid = c.relnamespace WHERE k.contype = 'f' AND n.nspname = %s",
            (ESQUEMA,),
        ).fetchall()
        for numero in columnas
    }
    hallazgos = [
        Hallazgo("id_sin_fk", f"{ESQUEMA}.{tabla}.{columna}", "nombra una entidad y no tiene clave foránea")
        for oid, tabla, numero, columna in _columnas(con)
        if columna.endswith("_id")
        and _nombra_entidad(columna, entidades)
        and (oid, numero) not in con_fk
        and f"{tabla}.{columna}" not in exentas
    ]
    # Una fila de `externos` sin justificación no exime nada: se reporta ella misma.
    hallazgos.extend(
        Hallazgo("exencion_sin_justificar", clave, f"fila de {externos.name} sin justificación")
        for clave, justificacion in justificadas.items()
        if not justificacion
    )
    return sorted(hallazgos)


def nombres_invalidos(con: psycopg.Connection[Any]) -> list[Hallazgo]:
    """Tabla o columna con caracteres fuera de `[a-z0-9_]` y columna con sufijo `_dias` solo (07 RF-BD-001.CA1 y CA3)."""
    hallazgos = [
        Hallazgo("nombre_invalido", f"{ESQUEMA}.{nombre}", "solo se admiten [a-z0-9_]")
        for _, nombre, _, _ in _tablas(con, _TABLAS_Y_VISTAS)
        if not _NOMBRE_VALIDO.match(nombre)
    ]
    for _, tabla, _, columna in _columnas(con, _TABLAS_Y_VISTAS):
        objeto = f"{ESQUEMA}.{tabla}.{columna}"
        if not _NOMBRE_VALIDO.match(columna):
            hallazgos.append(Hallazgo("nombre_invalido", objeto, "solo se admiten [a-z0-9_]"))
        elif _DIAS_SOLO.search(columna):
            hallazgos.append(Hallazgo("sufijo_dias_solo", objeto, "usa _dias_habiles o _dias_corridos"))
    return sorted(hallazgos)


def tipos_invalidos(con: psycopg.Connection[Any]) -> list[Hallazgo]:
    """Columna cuyo tipo no corresponde a su nombre (07 RF-BD-001.CA3 y CA7).

    `*_clp` es del dominio `monto_clp`; `fecha_*` es `date`; `*_en` es `timestamptz` (y ningún `timestamp` sin zona);
    `*_dias_habiles` es `dias_habiles` o `integer`; `*_dias_corridos` es `integer`; `json` nunca.
    """
    filas = con.execute(
        "SELECT table_name, column_name, data_type, domain_schema, domain_name FROM information_schema.columns "
        "WHERE table_schema = %s ORDER BY table_name, ordinal_position",
        (ESQUEMA,),
    ).fetchall()
    hallazgos: list[Hallazgo] = []
    for tabla, columna, tipo, esquema_dominio, dominio in filas:
        propio = dominio if esquema_dominio == ESQUEMA else None
        esperado: str | None = None
        if columna.endswith("_clp") and propio != "monto_clp":
            esperado = f"dominio {ESQUEMA}.monto_clp"
        elif (columna == "fecha" or columna.startswith("fecha_")) and tipo != "date":
            esperado = "date"
        elif columna.endswith("_en") and tipo != "timestamp with time zone":
            esperado = "timestamp with time zone"
        elif columna.endswith("_dias_habiles") and not (propio == "dias_habiles" or (dominio is None and tipo == "integer")):
            esperado = f"dominio {ESQUEMA}.dias_habiles o integer"
        elif columna.endswith("_dias_corridos") and not (dominio is None and tipo == "integer"):
            esperado = "integer"
        elif tipo == "timestamp without time zone":
            esperado = "timestamp with time zone"
        elif tipo == "json":
            esperado = "ningún json (listas en arreglos tipados o tablas hijas; jsonb solo donde la especificación lo marca)"
        if esperado is not None:
            actual = f"{esquema_dominio}.{dominio}" if dominio is not None else tipo
            hallazgos.append(Hallazgo("tipo_invalido", f"{ESQUEMA}.{tabla}.{columna}", f"se esperaba {esperado} y es {actual}"))
    return sorted(hallazgos)


def columnas_jsonb_de_modelos() -> set[str]:
    """`tabla.columna` de cada columna `jsonb` de los modelos registrados en `Base.metadata`: las únicas que `jsonb` permite.

    Importar `abasto_api.modelos` registra sus tablas en `Base.metadata`.
    """
    return {
        f"{tabla.name}.{columna.name}"
        for tabla in Base.metadata.tables.values()
        for columna in tabla.c
        if isinstance(columna.type, JSONB)
    }


def listas_en_texto(con: psycopg.Connection[Any], jsonb_declaradas: set[str]) -> list[Hallazgo]:
    """Columna `json`, `jsonb` no declarada en los modelos o con el nombre de un mes (07 RF-BD-001.CA8).

    `jsonb_declaradas` es el conjunto `tabla.columna` de `columnas_jsonb_de_modelos()`.
    """
    filas = con.execute(
        "SELECT c.relname, a.attname, format_type(a.atttypid, NULL) FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid "
        "JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = %s AND c.relkind IN ('r', 'p', 'v', 'm', 'f') "
        "AND a.attnum > 0 AND NOT a.attisdropped",
        (ESQUEMA,),
    ).fetchall()
    hallazgos: list[Hallazgo] = []
    for tabla, columna, tipo in filas:
        objeto = f"{ESQUEMA}.{tabla}.{columna}"
        if tipo == "json":
            hallazgos.append(Hallazgo("lista_en_texto", objeto, "json: usa un arreglo tipado o una tabla hija"))
        elif tipo == "jsonb" and f"{tabla}.{columna}" not in jsonb_declaradas:
            hallazgos.append(Hallazgo("jsonb_no_declarado", objeto, "jsonb que los modelos no declaran"))
        if _MES_EN_NOMBRE.search(columna):
            hallazgos.append(Hallazgo("nombre_con_mes", objeto, "el nombre lleva un mes: el mes es un dato, no una columna"))
    return sorted(hallazgos)
