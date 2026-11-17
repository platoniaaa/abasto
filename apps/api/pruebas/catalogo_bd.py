"""Batería de catálogo de Postgres: reglas de estructura que todo esquema `abasto` migrado debe cumplir.

Cada función lee el catálogo con la conexión que recibe y devuelve la lista (ordenada) de `Hallazgo`: vacía si la regla se cumple.
Cumple 06 RF-PRU-001 (CA1 a CA7) y 07 RNF-BD-002 (CA1 a CA4), RF-BD-001 (CA1, CA3, CA7 y CA8)
y RF-BD-003 (CA2, CA3, CA5, CA6 y CA8); desde B1, también RF-BD-002 (CA2 y CA4: toda tabla con `estado` valida su máquina) y 06
RF-SEG-004.CA5 (ningún disparador cambia `empresa_id`).
La segunda mitad del módulo es la batería de roles, privilegios y superficie de Supabase (Tarea 6): compara los roles y sus
privilegios efectivos con `ROLES_ESPERADOS` y con la matriz de `infra/sql/matriz_grants.csv`.
"""

import csv
import re
from collections.abc import Mapping, Sequence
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
_TABLAS_CON_EMPRESA_NULA = frozenset({"auditoria", "clave_idempotencia", "alerta_plataforma", "envio_correo"})
_TABLA_EMPRESA = "empresa"

# 07 §3.3.5 (Esp): tablas con `empresa_id` cuyas políticas no son las del patrón E y Sp; el catálogo exige sus nombres en lugar
# de `<t>_empresa`, `<t>_soporte` y `<t>_soporte_borra`. `auditoria` y `clave_idempotencia` son Esp (Tarea 4 de B1).
POLITICAS_ESPECIALES: Mapping[str, tuple[str, ...]] = {
    "alerta_plataforma": ("alerta_plataforma_lectura", "alerta_plataforma_cambia", "alerta_plataforma_inserta"),
    "auditoria": ("auditoria_empresa", "auditoria_plataforma", "auditoria_cuenta", "auditoria_soporte"),
    "clave_idempotencia": ("clave_idempotencia_usuario",),
    "integracion_plan_pago": ("integracion_plan_pago_plataforma",),  # B2: solo de la plataforma, nunca de la empresa
}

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
    (contexto de plataforma). Las tablas de `POLITICAS_ESPECIALES` (Esp de 07 §3.3.5) llevan los nombres de ese mapa en lugar de
    los tres del patrón. Solo comprueba que existan: el texto lo compara `politica_de` en las pruebas (decisión 6).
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
        requeridas = list(POLITICAS_ESPECIALES.get(tabla, (f"{tabla}_empresa", f"{tabla}_soporte", f"{tabla}_soporte_borra")))
        if tabla not in POLITICAS_ESPECIALES and any(_COLUMNA_DE_SUCURSAL.match(c) for c in columnas_por_tabla[tabla]):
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


def politica_de(
    con: psycopg.Connection[Any], tabla: str, nombre: str
) -> tuple[str, bool, tuple[str, ...], str | None, str | None]:
    """`(cmd, permisiva, roles, qual, with_check)` de la política `nombre` de `abasto.<tabla>`, como los normaliza Postgres.

    El nombre de la tabla que Postgres imprime delante de una columna de la fila (`usuario.id`) se reemplaza por `<tabla>.`, para
    comparar una política con la de una tabla de referencia de otro nombre. Lanza `LookupError` si la política no existe.
    """
    fila = con.execute(
        "SELECT cmd, permissive = 'PERMISSIVE', roles::text[], qual, with_check FROM pg_policies "
        "WHERE schemaname = %s AND tablename = %s AND policyname = %s",
        (ESQUEMA, tabla, nombre),
    ).fetchone()
    if fila is None:
        raise LookupError(f"{ESQUEMA}.{tabla} no tiene la política {nombre}")
    cmd, permisiva, roles, qual, con_chequeo = fila
    calificador = re.compile(rf"(?<![\w.]){re.escape(tabla)}\.")
    return (
        cmd,
        permisiva,
        tuple(roles),
        calificador.sub("<tabla>.", qual) if qual is not None else None,
        calificador.sub("<tabla>.", con_chequeo) if con_chequeo is not None else None,
    )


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


# ================================================================ roles, privilegios y superficie de Supabase (Tarea 6)

ESQUEMAS_ABASTO = ("abasto", "app", "better_auth", "procrastinate")
ROL_DUENO = "abasto_owner"
ROL_MIGRACIONES = "abasto_migraciones"
ROL_PUERTA = "abasto_puerta"
ROLES_SUPABASE = ("anon", "authenticated")
# 07 RF-BD-003.CA8 (los siete roles de Abasto) más los dos roles de la Data API de Supabase.
ROLES_COMPARADOS = (
    ROL_DUENO,
    ROL_MIGRACIONES,
    "abasto_api",
    "abasto_worker",
    "abasto_auth",
    ROL_PUERTA,
    "abasto_respaldo",
    *ROLES_SUPABASE,
)
_ROLES_DE_ABASTO = ROLES_COMPARADOS[:7]

_RELKINDS_DE_TABLA = ("r", "p", "v", "m", "f")
_PRIVILEGIOS_DE_TABLA = ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER", "MAINTAIN")
_PRIVILEGIOS_DE_COLUMNA = ("SELECT", "INSERT", "UPDATE", "REFERENCES")
_PRIVILEGIOS_DE_SECUENCIA = ("USAGE", "SELECT", "UPDATE")
_PRIVILEGIOS_DE_ESQUEMA = ("USAGE", "CREATE")
_TIPOS_DE_MATRIZ = frozenset({"esquema", "tabla", "secuencia", "funcion", "defecto"})
_COLUMNAS_DE_MATRIZ = ("rol", "esquema", "objeto", "tipo", "privilegio")
# Los esquemas de Abasto y `public`: dónde se busca quién es dueño de qué.
_ESQUEMAS_DE_DUENOS = (*ESQUEMAS_ABASTO, "public")


_TABLAS_TECNICAS_DE_ESTADO = frozenset({"respaldo_ejecucion", "clave_idempotencia", "resumen_empresa"})
# `resumen_empresa.estado` es la copia del estado de la empresa para el panel (07 §3.4; B2), no una máquina propia.
"""Tablas con `estado` técnico que no son una máquina de 00 §6 (07 RF-BD-002; `clave_idempotencia`: Tarea 4 de B1)."""
_ASIGNA_EMPRESA_ID = re.compile(r'\bNEW\s*\.\s*"?empresa_id"?\s*:=|INTO\s+NEW\s*\.\s*"?empresa_id"?', re.IGNORECASE)


def tablas_con_validar_transicion(con: psycopg.Connection[Any]) -> set[str]:
    """Las tablas de `abasto` con un disparador que ejecuta `app.validar_transicion` (07 RF-BD-002).

    Fuente única de la detección: la regla de catálogo y la prueba del CHECK de estados la comparten.
    """
    filas = con.execute(
        "SELECT c.relname FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid "
        "JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE NOT t.tgisinternal AND n.nspname = %s AND t.tgfoid = to_regprocedure('app.validar_transicion()')",
        (ESQUEMA,),
    ).fetchall()
    return {str(fila[0]) for fila in filas}


def tablas_de_estado_sin_validar_transicion(con: psycopg.Connection[Any]) -> list[Hallazgo]:
    """Tabla de `abasto` con columna `estado` sin disparador `app.validar_transicion`, o cuyo nombre no es una máquina sembrada.

    Reglas: `sin_validar_transicion` (la tabla no tiene un disparador que ejecute `app.validar_transicion`) y
    `maquina_sin_sembrar` (el nombre de la tabla no es una `entidad` de `abasto.transicion_permitida`). Exentas
    `respaldo_ejecucion` y `clave_idempotencia`, de estado técnico (07 RF-BD-002; decisión T2-8 del plan B1).
    """
    con_estado = {tabla for _, tabla, _, columna in _columnas(con) if columna == "estado"} - _TABLAS_TECNICAS_DE_ESTADO
    con_disparador = tablas_con_validar_transicion(con)
    sembradas = {fila[0] for fila in con.execute("SELECT DISTINCT entidad FROM abasto.transicion_permitida").fetchall()}
    hallazgos: list[Hallazgo] = []
    for tabla in con_estado:
        objeto = f"{ESQUEMA}.{tabla}"
        if tabla not in con_disparador:
            hallazgos.append(
                Hallazgo("sin_validar_transicion", objeto, "la tabla tiene estado y no ejecuta app.validar_transicion")
            )
        if tabla not in sembradas:
            hallazgos.append(
                Hallazgo("maquina_sin_sembrar", objeto, "el nombre de la tabla no es una entidad de transicion_permitida")
            )
    return sorted(hallazgos)


def disparadores_que_cambian_empresa_id(con: psycopg.Connection[Any]) -> list[Hallazgo]:
    """Disparador no interno sobre `abasto` cuya función asigna `NEW.empresa_id` (06 RF-SEG-004.CA5).

    Regla `cambia_empresa_id`, objeto `abasto.<tabla>.<disparador>`. Mira el cuerpo de la función del disparador.
    """
    filas = con.execute(
        "SELECT c.relname, t.tgname, p.prosrc FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid "
        "JOIN pg_namespace n ON n.oid = c.relnamespace JOIN pg_proc p ON p.oid = t.tgfoid "
        "WHERE NOT t.tgisinternal AND n.nspname = %s",
        (ESQUEMA,),
    ).fetchall()
    return sorted(
        Hallazgo("cambia_empresa_id", f"{ESQUEMA}.{tabla}.{disparador}", "la función del disparador asigna NEW.empresa_id")
        for tabla, disparador, cuerpo in filas
        if _ASIGNA_EMPRESA_ID.search(cuerpo)
    )


@dataclass(frozen=True)
class AtributosRol:
    """Cómo debe estar un rol de 06 RF-SEG-002: atributos de `pg_roles`, membresías (también heredadas) y modo de solo lectura."""

    inicia_sesion: bool
    bypass: bool
    superusuario: bool = False
    crea_roles: bool = False
    crea_bases: bool = False
    miembro_de: frozenset[str] = frozenset()
    solo_lectura: bool = False


# 06 RF-SEG-002 (la tabla de roles) y la decisión 10 del plan: `abasto_migraciones` es también miembro de `abasto_puerta`.
ROLES_ESPERADOS: dict[str, AtributosRol] = {
    ROL_DUENO: AtributosRol(inicia_sesion=False, bypass=False),
    ROL_MIGRACIONES: AtributosRol(inicia_sesion=True, bypass=True, miembro_de=frozenset({ROL_DUENO, ROL_PUERTA})),
    ROL_PUERTA: AtributosRol(inicia_sesion=False, bypass=True),
    "abasto_api": AtributosRol(inicia_sesion=True, bypass=False),
    "abasto_worker": AtributosRol(inicia_sesion=True, bypass=False),
    "abasto_auth": AtributosRol(inicia_sesion=True, bypass=False),
    "abasto_respaldo": AtributosRol(inicia_sesion=True, bypass=True, solo_lectura=True),
}


@dataclass(frozen=True, order=True)
class FilaMatriz:
    """Una fila de `infra/sql/matriz_grants.csv`: el `rol` tiene el `privilegio` sobre el `objeto` de ese `tipo` del `esquema`.

    `objeto = *` vale para todos los objetos de ese tipo del esquema (en `esquema`, el esquema mismo). Una fila `defecto` lleva
    en `rol` al beneficiario y en `objeto` al rol del `FOR ROLE`. En una `funcion`, `objeto` es `nombre(tipos)`; un privilegio de
    columna se escribe `UPDATE(columna)`.
    """

    rol: str
    esquema: str
    objeto: str
    tipo: str
    privilegio: str


def leer_matriz(ruta: Path) -> set[FilaMatriz]:
    """Las filas de la matriz de grants. Lanza `ValueError` ante una columna, una fila o un tipo inválidos."""
    with ruta.open(encoding="utf-8", newline="") as archivo:
        lector = csv.DictReader(archivo)
        if tuple(lector.fieldnames or ()) != _COLUMNAS_DE_MATRIZ:
            raise ValueError(f"{ruta.name} debe empezar con la fila {','.join(_COLUMNAS_DE_MATRIZ)}")
        filas: set[FilaMatriz] = set()
        for numero, fila in enumerate(lector, start=2):
            if None in fila or any(not fila[c] for c in _COLUMNAS_DE_MATRIZ):
                raise ValueError(f"{ruta.name}, línea {numero}: faltan o sobran columnas")
            if fila["tipo"] not in _TIPOS_DE_MATRIZ:
                raise ValueError(f"{ruta.name}, línea {numero}: el tipo «{fila['tipo']}» no es de {sorted(_TIPOS_DE_MATRIZ)}")
            filas.add(FilaMatriz(**{c: fila[c].strip() for c in _COLUMNAS_DE_MATRIZ}))
    return filas


def _nombre_de_privilegio(fila: FilaMatriz) -> str:
    """Cómo se escribe una fila de la matriz en un hallazgo (plan, Tarea 6)."""
    if fila.tipo == "esquema":
        return f"{fila.rol}:{fila.esquema}:{fila.privilegio}"
    if fila.tipo == "defecto":
        return f"{fila.rol}:{fila.esquema}:defecto({fila.objeto}):{fila.privilegio}"
    return f"{fila.rol}:{fila.esquema}.{fila.objeto}:{fila.privilegio}"


def roles_con_atributos_indebidos(con: psycopg.Connection[Any], esperados: Mapping[str, AtributosRol]) -> list[Hallazgo]:
    """Rol cuyos atributos, membresías o modo de lectura difieren de `esperados`, o que no existe (06 RF-PRU-001.CA4).

    Las membresías incluyen las heredadas: un rol miembro de un rol que es miembro de `abasto_owner` también es miembro de él.
    """
    filas = {
        nombre: (login, bypass, super_, crea_roles, crea_bases, config)
        for nombre, login, bypass, super_, crea_roles, crea_bases, config in con.execute(
            "SELECT rolname, rolcanlogin, rolbypassrls, rolsuper, rolcreaterole, rolcreatedb, coalesce(rolconfig, '{}') "
            "FROM pg_roles WHERE rolname = ANY(%s)",
            (list(esperados),),
        ).fetchall()
    }
    membresias: dict[str, set[str]] = {}
    for miembro, rol in con.execute(
        "WITH RECURSIVE m (miembro, rol) AS (SELECT member, roleid FROM pg_auth_members "
        "UNION SELECT m.miembro, a.roleid FROM m JOIN pg_auth_members a ON a.member = m.rol) "
        "SELECT pg_get_userbyid(miembro), pg_get_userbyid(rol) FROM m"
    ).fetchall():
        membresias.setdefault(miembro, set()).add(rol)
    hallazgos: list[Hallazgo] = []
    for nombre, esperado in esperados.items():
        if nombre not in filas:
            hallazgos.append(Hallazgo("rol_faltante", nombre, "el rol no existe en el clúster"))
            continue
        login, bypass, super_, crea_roles, crea_bases, config = filas[nombre]
        reales = {
            "inicia_sesion": (login, esperado.inicia_sesion),
            "bypass": (bypass, esperado.bypass),
            "superusuario": (super_, esperado.superusuario),
            "crea_roles": (crea_roles, esperado.crea_roles),
            "crea_bases": (crea_bases, esperado.crea_bases),
            "solo_lectura": ("default_transaction_read_only=on" in config, esperado.solo_lectura),
        }
        hallazgos.extend(
            Hallazgo("atributo_rol", f"{nombre}.{atributo}", f"se esperaba {debe} y es {es}")
            for atributo, (es, debe) in reales.items()
            if es != debe
        )
        miembro_de = membresias.get(nombre, set())
        hallazgos.extend(
            Hallazgo("miembro_indebido", f"{nombre}.{otro}", "es miembro de un rol del que no debe serlo")
            for otro in sorted(miembro_de - esperado.miembro_de)
        )
        hallazgos.extend(
            Hallazgo("miembro_faltante", f"{nombre}.{otro}", "debe ser miembro de ese rol y no lo es")
            for otro in sorted(esperado.miembro_de - miembro_de)
        )
    return sorted(hallazgos)


def objetos_de_roles(con: psycopg.Connection[Any]) -> list[Hallazgo]:
    """Objeto de los esquemas de Abasto o de `public` cuyo dueño no es `abasto_owner` (06 RF-PRU-001.CA4; 07 RF-BD-003.CA2).

    Es una regla en positivo: cualquier otro dueño (`postgres`, `supabase_admin`, un rol de ejecución, uno que no existía al
    escribir la prueba) es hallazgo. Cubre tablas, vistas, secuencias, funciones, dominios y tipos, y los esquemas mismos, e
    ignora lo que pertenece a una extensión (`pg_depend.deptype = 'e'`). La única excepción es la función `SECURITY DEFINER`
    de `abasto_puerta`: que esté en 07 §3.3.4 lo comprueba `funciones_definer_indebidas`. El esquema `public` de PostgreSQL
    (y de Supabase) es de `pg_database_owner`, un rol predefinido sin sesión ni miembros: no es hallazgo.
    """
    filas = con.execute(
        "SELECT n.nspname || '.' || c.relname, pg_get_userbyid(c.relowner), CASE c.relkind WHEN 'S' THEN 'secuencia' "
        "WHEN 'v' THEN 'vista' WHEN 'm' THEN 'vista materializada' ELSE 'tabla' END FROM pg_class c "
        "JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = ANY(%(esquemas)s) "
        "AND c.relkind IN ('r', 'p', 'v', 'm', 'f', 'S') AND pg_get_userbyid(c.relowner) <> %(dueno)s "
        "AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.classid = 'pg_class'::regclass AND d.objid = c.oid "
        "AND d.deptype = 'e') "
        "UNION ALL "
        "SELECT n.nspname || '.' || p.proname, pg_get_userbyid(p.proowner), 'función' FROM pg_proc p "
        "JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = ANY(%(esquemas)s) "
        "AND pg_get_userbyid(p.proowner) <> %(dueno)s "
        "AND NOT (p.prosecdef AND pg_get_userbyid(p.proowner) = %(puerta)s) "
        "AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.classid = 'pg_proc'::regclass AND d.objid = p.oid "
        "AND d.deptype = 'e') "
        "UNION ALL "
        "SELECT n.nspname || '.' || t.typname, pg_get_userbyid(t.typowner), 'tipo' FROM pg_type t "
        "JOIN pg_namespace n ON n.oid = t.typnamespace LEFT JOIN pg_class c ON c.oid = t.typrelid "
        "WHERE n.nspname = ANY(%(esquemas)s) AND pg_get_userbyid(t.typowner) <> %(dueno)s "
        "AND (t.typtype IN ('d', 'e', 'r') OR (t.typtype = 'c' AND c.relkind = 'c')) "
        "AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.classid = 'pg_type'::regclass AND d.objid = t.oid "
        "AND d.deptype = 'e') "
        "UNION ALL "
        "SELECT s.nspname, pg_get_userbyid(s.nspowner), 'esquema' FROM pg_namespace s "
        "WHERE s.nspname = ANY(%(esquemas)s) AND pg_get_userbyid(s.nspowner) <> %(dueno)s "
        "AND NOT (s.nspname = 'public' AND pg_get_userbyid(s.nspowner) = 'pg_database_owner') "
        "AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.classid = 'pg_namespace'::regclass AND d.objid = s.oid "
        "AND d.deptype = 'e')",
        {"esquemas": list(_ESQUEMAS_DE_DUENOS), "dueno": ROL_DUENO, "puerta": ROL_PUERTA},
    ).fetchall()
    return sorted(Hallazgo("dueno_indebido", objeto, f"{rol} es dueño de {clase}") for objeto, rol, clase in filas)


@dataclass(frozen=True)
class _Objeto:
    esquema: str
    nombre: str
    dueno: str


def _inventario(con: psycopg.Connection[Any]) -> dict[str, list[_Objeto]]:
    """Tablas (y vistas), secuencias y funciones de los esquemas de Abasto con su dueño; las funciones, como `nombre(tipos)`."""
    clases = {"tabla": _RELKINDS_DE_TABLA, "secuencia": ("S",)}
    inventario: dict[str, list[_Objeto]] = {}
    for tipo, relkinds in clases.items():
        inventario[tipo] = [
            _Objeto(esquema, nombre, dueno)
            for esquema, nombre, dueno in con.execute(
                "SELECT n.nspname, c.relname, pg_get_userbyid(c.relowner) FROM pg_class c "
                "JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = ANY(%s) AND c.relkind = ANY(%s) ORDER BY 1, 2",
                (list(ESQUEMAS_ABASTO), list(relkinds)),
            ).fetchall()
        ]
    inventario["funcion"] = [
        _Objeto(esquema, nombre, dueno)
        for esquema, nombre, dueno in con.execute(
            "SELECT n.nspname, p.proname || '(' || oidvectortypes(p.proargtypes) || ')', pg_get_userbyid(p.proowner) "
            "FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = ANY(%s) ORDER BY 1, 2",
            (list(ESQUEMAS_ABASTO),),
        ).fetchall()
    ]
    return inventario


def _es_implicito(rol: str, dueno: str) -> bool:
    """`True` si `rol` tiene sus privilegios sobre un objeto de `dueno` por diseño y no por un GRANT.

    `abasto_owner` y `abasto_migraciones` (miembro del primero) son dueños de lo que crean las migraciones, y `abasto_puerta` lo
    es de sus funciones: de esos objetos no se compara nada (plan, Tarea 6). Se compara todo lo demás, incluido lo que tienen
    sobre objetos de otros.
    """
    if rol in (ROL_DUENO, ROL_MIGRACIONES):
        return dueno in (ROL_DUENO, ROL_PUERTA)
    return rol == ROL_PUERTA and dueno == ROL_PUERTA


def _privilegios_efectivos(con: psycopg.Connection[Any], roles: Sequence[str]) -> set[FilaMatriz]:
    """Los privilegios que cada rol de `roles` tiene hoy en los esquemas de Abasto, con PUBLIC y la herencia (`has_*_privilege`).

    Más los privilegios de columna que no vienen de un privilegio de tabla (`UPDATE(columna)`) y los privilegios por defecto de
    los roles de Abasto (`pg_default_acl`) que benefician a uno de `roles` o a PUBLIC. Un rol que no existe no aporta filas.
    """
    parametros = {"roles": list(roles), "esquemas": list(ESQUEMAS_ABASTO)}
    efectivos: set[FilaMatriz] = set()

    def agregar(rol: str, esquema: str, objeto: str, dueno: str, tipo: str, privilegio: str) -> None:
        if not _es_implicito(rol, dueno):
            efectivos.add(FilaMatriz(rol, esquema, objeto, tipo, privilegio))

    for rol, esquema, dueno, privilegio in con.execute(
        "SELECT r.rolname, n.nspname, pg_get_userbyid(n.nspowner), p FROM pg_roles r CROSS JOIN pg_namespace n "
        "CROSS JOIN unnest(%(privilegios)s::text[]) AS p WHERE r.rolname = ANY(%(roles)s) AND n.nspname = ANY(%(esquemas)s) "
        "AND has_schema_privilege(r.oid, n.oid, p)",
        {**parametros, "privilegios": list(_PRIVILEGIOS_DE_ESQUEMA)},
    ).fetchall():
        agregar(rol, esquema, "*", dueno, "esquema", privilegio)
    for rol, esquema, objeto, dueno, privilegio in con.execute(
        "SELECT r.rolname, n.nspname, c.relname, pg_get_userbyid(c.relowner), p FROM pg_roles r CROSS JOIN pg_class c "
        "JOIN pg_namespace n ON n.oid = c.relnamespace CROSS JOIN unnest(%(privilegios)s::text[]) AS p "
        "WHERE r.rolname = ANY(%(roles)s) AND n.nspname = ANY(%(esquemas)s) AND c.relkind = ANY(%(relkinds)s) "
        "AND has_table_privilege(r.oid, c.oid, p)",
        {**parametros, "privilegios": list(_PRIVILEGIOS_DE_TABLA), "relkinds": list(_RELKINDS_DE_TABLA)},
    ).fetchall():
        agregar(rol, esquema, objeto, dueno, "tabla", privilegio)
    for rol, esquema, objeto, dueno, privilegio in con.execute(
        "SELECT r.rolname, n.nspname, c.relname, pg_get_userbyid(c.relowner), p || '(' || a.attname || ')' FROM pg_roles r "
        "CROSS JOIN pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
        "JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped "
        "CROSS JOIN unnest(%(privilegios)s::text[]) AS p WHERE r.rolname = ANY(%(roles)s) AND n.nspname = ANY(%(esquemas)s) "
        "AND c.relkind = ANY(%(relkinds)s) AND has_column_privilege(r.oid, c.oid, a.attnum, p) "
        "AND NOT has_table_privilege(r.oid, c.oid, p)",
        {**parametros, "privilegios": list(_PRIVILEGIOS_DE_COLUMNA), "relkinds": list(_RELKINDS_DE_TABLA)},
    ).fetchall():
        agregar(rol, esquema, objeto, dueno, "tabla", privilegio)
    for rol, esquema, objeto, dueno, privilegio in con.execute(
        "SELECT r.rolname, n.nspname, c.relname, pg_get_userbyid(c.relowner), p FROM pg_roles r CROSS JOIN pg_class c "
        "JOIN pg_namespace n ON n.oid = c.relnamespace CROSS JOIN unnest(%(privilegios)s::text[]) AS p "
        "WHERE r.rolname = ANY(%(roles)s) AND n.nspname = ANY(%(esquemas)s) AND c.relkind = 'S' "
        "AND has_sequence_privilege(r.oid, c.oid, p)",
        {**parametros, "privilegios": list(_PRIVILEGIOS_DE_SECUENCIA)},
    ).fetchall():
        agregar(rol, esquema, objeto, dueno, "secuencia", privilegio)
    for rol, esquema, objeto, dueno in con.execute(
        "SELECT r.rolname, n.nspname, p.proname || '(' || oidvectortypes(p.proargtypes) || ')', pg_get_userbyid(p.proowner) "
        "FROM pg_roles r CROSS JOIN pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
        "WHERE r.rolname = ANY(%(roles)s) AND n.nspname = ANY(%(esquemas)s) AND has_function_privilege(r.oid, p.oid, 'EXECUTE')",
        parametros,
    ).fetchall():
        agregar(rol, esquema, objeto, dueno, "funcion", "EXECUTE")
    efectivos |= {
        FilaMatriz(beneficiario, esquema, dueno, "defecto", privilegio)
        for beneficiario, esquema, dueno, privilegio in _privilegios_por_defecto(con)
        if beneficiario in roles or beneficiario == "PUBLIC"
    }
    return efectivos


def _privilegios_por_defecto(con: psycopg.Connection[Any]) -> list[tuple[str, str, str, str]]:
    """`(beneficiario, esquema, rol del FOR ROLE, privilegio)` de `pg_default_acl` para los roles de Abasto.

    El esquema es `*` en los privilegios por defecto sin `IN SCHEMA`. Se omite lo que el rol se da a sí mismo, que es el
    estado normal de un rol con `ALTER DEFAULT PRIVILEGES ... REVOKE`. Tablas, secuencias, funciones y tipos comparten nombre
    de privilegio: la matriz no distingue a cuál objeto nuevo se aplica.
    """
    filas = con.execute(
        "SELECT CASE WHEN a.grantee = 0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END, coalesce(n.nspname, '*'), "
        "pg_get_userbyid(d.defaclrole), a.privilege_type FROM pg_default_acl d "
        "LEFT JOIN pg_namespace n ON n.oid = d.defaclnamespace CROSS JOIN LATERAL aclexplode(d.defaclacl) a "
        "WHERE pg_get_userbyid(d.defaclrole) = ANY(%s) AND a.grantee <> d.defaclrole "
        "AND (d.defaclnamespace = 0 OR n.nspname = ANY(%s))",
        (list(_ROLES_DE_ABASTO), list(ESQUEMAS_ABASTO)),
    ).fetchall()
    return [(str(b), str(e), str(d), str(p)) for b, e, d, p in filas]


def _expandir_matriz(matriz: set[FilaMatriz], inventario: dict[str, list[_Objeto]]) -> set[FilaMatriz]:
    """Cada fila `objeto = *` de tabla, secuencia o función se vuelve una fila por objeto del esquema; las demás pasan igual."""
    esperadas: set[FilaMatriz] = set()
    for fila in matriz:
        if fila.objeto == "*" and fila.tipo in inventario:
            esperadas.update(
                FilaMatriz(fila.rol, fila.esquema, o.nombre, fila.tipo, fila.privilegio)
                for o in inventario[fila.tipo]
                if o.esquema == fila.esquema and not _es_implicito(fila.rol, o.dueno)
            )
        else:
            esperadas.add(fila)
    return esperadas


def privilegios_fuera_de_matriz(con: psycopg.Connection[Any], matriz: set[FilaMatriz], roles: Sequence[str]) -> list[Hallazgo]:
    """Privilegio efectivo de un rol de `roles` que la matriz no da, o que da y el rol no tiene (07 RF-BD-003.CA5 y CA8).

    Compara en los dos sentidos los privilegios sobre los esquemas, tablas y vistas (también por columna), secuencias y
    funciones de `abasto`, `app`, `better_auth` y `procrastinate`, y los privilegios por defecto de los roles de Abasto. Cuenta
    PUBLIC y la herencia. De `abasto_owner` y `abasto_migraciones` solo mira lo que no es de `abasto_owner` ni de `abasto_puerta`.
    """
    actuales = _privilegios_efectivos(con, roles)
    esperadas = _expandir_matriz({f for f in matriz if f.rol in roles}, _inventario(con))
    hallazgos = [
        Hallazgo("privilegio_fuera_de_matriz", _nombre_de_privilegio(f), "el rol lo tiene y la matriz no lo da")
        for f in actuales - esperadas
    ]
    hallazgos.extend(
        Hallazgo("privilegio_faltante", _nombre_de_privilegio(f), "la matriz lo da y el rol no lo tiene")
        for f in esperadas - actuales
    )
    return sorted(hallazgos)


def funciones_definer_indebidas(con: psycopg.Connection[Any], permitidas: set[str]) -> list[Hallazgo]:
    """Función `SECURITY DEFINER` de otro dueño que `abasto_puerta`, fuera de `permitidas` o sin `search_path = ''`.

    `permitidas` son los nombres `esquema.nombre` de 07 §3.3.4 (`funciones_puerta`). Decisión 6 del plan: en B0 se exige que no
    haya ninguna fuera de la lista; la igualdad exacta rige desde B1.
    """
    filas = con.execute(
        "SELECT n.nspname || '.' || p.proname, pg_get_userbyid(p.proowner), coalesce(p.proconfig, '{}') FROM pg_proc p "
        "JOIN pg_namespace n ON n.oid = p.pronamespace WHERE p.prosecdef AND n.nspname = ANY(%s) "
        "AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.classid = 'pg_proc'::regclass AND d.objid = p.oid "
        "AND d.deptype = 'e')",
        (list(_ESQUEMAS_DE_DUENOS),),
    ).fetchall()
    hallazgos: list[Hallazgo] = []
    for funcion, dueno, config in filas:
        if dueno != ROL_PUERTA:
            hallazgos.append(Hallazgo("definer_dueno", funcion, f"el dueño es {dueno} y debe ser {ROL_PUERTA}"))
        if funcion not in permitidas:
            hallazgos.append(Hallazgo("definer_no_permitida", funcion, "no figura en 07 §3.3.4"))
        # PostgreSQL guarda `SET search_path = ''` como `search_path=""`.
        rutas = [c.partition("=")[2] for c in config if c.startswith("search_path=")]
        if not rutas:
            hallazgos.append(Hallazgo("definer_sin_search_path", funcion, "no fija search_path"))
        elif rutas != ['""']:
            hallazgos.append(Hallazgo("definer_sin_search_path", funcion, f"search_path debe ser '' y es {rutas[0]}"))
    return sorted(hallazgos)


FUNCIONES_PENDIENTES: Mapping[str, str] = {
    "app.auditoria_soporte_resumen": "B2",
    "app.administradores_de_empresa": "B2",
    "app.buscar_usuario_por_correo": "B2",
    "app.bloquear_usuario": "B2",
    "app.cambiar_correo_usuario": "B2",
    "app.eliminar_datos_empresa_lote": "B2",
    "app.empresas_para_mantencion": "B3",
    "app.purgar_idempotencia": "B3",
    "app.purgar_auditoria": "B3",
    "app.purgar_better_auth": "B3",
    "app.restablecer_segundo_factor": "B10",
}
"""Funciones de 07 §3.3.4 que aún no existen: nombre -> bloque que la crea (D22 del plan B1).

Desde B1 el conjunto de funciones `SECURITY DEFINER` de la base es exactamente §3.3.4 menos estas; cada bloque borra las suyas
de aquí al crearlas, y B3 deja la lista vacía de B2 y B3.
"""

_ROLES_CON_EXECUTE_COMPARADO = ("abasto_api", "abasto_worker", "abasto_auth", "abasto_respaldo")


def funciones_definer_faltantes(con: psycopg.Connection[Any], esperadas: set[str]) -> list[Hallazgo]:
    """Función de `esperadas` (`esquema.nombre`, de 07 §3.3.4) que no existe como `SECURITY DEFINER`.

    La regla es `definer_faltante`.
    """
    existentes = {
        nombre
        for (nombre,) in con.execute(
            "SELECT n.nspname || '.' || p.proname FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
            "WHERE p.prosecdef AND n.nspname = ANY(%s) "
            "AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.classid = 'pg_proc'::regclass AND d.objid = p.oid "
            "AND d.deptype = 'e')",
            (list(_ESQUEMAS_DE_DUENOS),),
        ).fetchall()
    }
    return sorted(
        Hallazgo("definer_faltante", funcion, "figura en 07 §3.3.4 y no existe como SECURITY DEFINER")
        for funcion in esperadas - existentes
    )


def execute_de_puerta_indebido(con: psycopg.Connection[Any], esperado: Mapping[str, frozenset[str]]) -> list[Hallazgo]:
    """`EXECUTE` de una función de `esperado` (nombre -> roles de la columna EXECUTE de 07 §3.3.4) distinto del esperado.

    Mira `abasto_api`, `abasto_worker`, `abasto_auth`, `abasto_respaldo` y `PUBLIC`. `PUBLIC` cuenta también cuando `proacl` es
    nulo (el defecto de PostgreSQL da `EXECUTE` a `PUBLIC`); si lo tiene, el hallazgo es solo de `PUBLIC`, que es la causa,
    y no de cada rol que lo hereda. Reglas `execute_indebido` y `execute_faltante`, objeto `<función>:<rol>`. Una función
    que no está en la base no da hallazgo: eso lo dice `funciones_definer_faltantes`.
    """
    hallazgos: list[Hallazgo] = []
    for funcion, roles_esperados in esperado.items():
        esquema, _, nombre = funcion.partition(".")
        funciones = con.execute(
            "SELECT p.oid, EXISTS (SELECT 1 FROM aclexplode(coalesce(p.proacl, acldefault('f', p.proowner))) a "
            "WHERE a.grantee = 0 AND a.privilege_type = 'EXECUTE') FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
            "WHERE n.nspname = %s AND p.proname = %s",
            (esquema, nombre),
        ).fetchall()
        for oid, publico in funciones:
            if publico:
                hallazgos.append(Hallazgo("execute_indebido", f"{funcion}:PUBLIC", "PUBLIC tiene EXECUTE y 07 §3.3.4 no lo da"))
            for rol in _ROLES_CON_EXECUTE_COMPARADO:
                fila = con.execute("SELECT has_function_privilege(%s, %s, 'EXECUTE')", (rol, oid)).fetchone()
                assert fila is not None
                tiene = bool(fila[0])
                if tiene and rol not in roles_esperados and not publico:
                    hallazgos.append(
                        Hallazgo("execute_indebido", f"{funcion}:{rol}", f"{rol} tiene EXECUTE y 07 §3.3.4 no lo da")
                    )
                elif not tiene and rol in roles_esperados:
                    hallazgos.append(
                        Hallazgo("execute_faltante", f"{funcion}:{rol}", f"{rol} no tiene EXECUTE y 07 §3.3.4 lo da")
                    )
    return sorted(hallazgos)


def vistas_indebidas(con: psycopg.Connection[Any]) -> list[Hallazgo]:
    """Vista de `abasto` sin `security_invoker = true` y vista materializada (06 RF-PRU-001.CA5; 07 RNF-BD-002.CA2)."""
    filas = con.execute(
        "SELECT c.relname, c.relkind, coalesce(c.reloptions, '{}') FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE n.nspname = %s AND c.relkind IN ('v', 'm')",
        (ESQUEMA,),
    ).fetchall()
    hallazgos: list[Hallazgo] = []
    for nombre, clase, opciones in filas:
        objeto = f"{ESQUEMA}.{nombre}"
        if clase == "m":
            hallazgos.append(Hallazgo("vista_materializada", objeto, "ninguna vista materializada en abasto: no respeta RLS"))
        elif not any(o.replace(" ", "").lower() in ("security_invoker=true", "security_invoker=on") for o in opciones):
            hallazgos.append(Hallazgo("vista_sin_security_invoker", objeto, "la vista no tiene security_invoker = true"))
    return sorted(hallazgos)


def privilegios_de_roles_supabase(con: psycopg.Connection[Any]) -> list[Hallazgo]:
    """Cualquier privilegio de `anon` o `authenticated` sobre los esquemas de Abasto, sus objetos o por defecto.

    Cuenta PUBLIC y la herencia. Los privilegios por defecto son los de los roles de Abasto, que son quienes crean objetos allí.
    Se escriben `<rol>:<esquema>[.<objeto>]:<privilegio>` y `<rol>:<esquema>:defecto:<privilegio>`.
    """
    hallazgos = [
        Hallazgo(
            "privilegio_supabase", _nombre_de_privilegio(f), "los roles de la Data API de Supabase no deben tener privilegios"
        )
        for f in _privilegios_efectivos(con, ROLES_SUPABASE)
        if f.tipo != "defecto"
    ]
    hallazgos.extend(
        Hallazgo(
            "privilegio_supabase",
            f"{rol}:{esquema}:defecto:{privilegio}",
            f"privilegio por defecto de {dueno} para objetos nuevos",
        )
        for rol, esquema, dueno, privilegio in _privilegios_por_defecto(con)
        if rol in ROLES_SUPABASE
    )
    return sorted(hallazgos)


def objetos_en_public(con: psycopg.Connection[Any]) -> list[Hallazgo]:
    """Objeto del esquema `public` que no pertenece a una extensión (06 RF-SEG-008.CA2).

    Revisa tablas, vistas, secuencias propias, funciones, dominios, enumerados, rangos y tipos compuestos; ignora los objetos con
    una dependencia de extensión (`pg_depend.deptype = 'e'`), como los de `citext`.
    """
    filas = con.execute(
        "SELECT 'public.' || c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p', 'v', 'm', 'f', 'S') "
        "AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.classid = 'pg_class'::regclass AND d.objid = c.oid "
        "AND (d.deptype = 'e' OR (c.relkind = 'S' AND d.deptype IN ('a', 'i') AND d.refclassid = 'pg_class'::regclass))) "
        "UNION ALL "
        "SELECT 'public.' || p.proname FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
        "WHERE n.nspname = 'public' AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.classid = 'pg_proc'::regclass "
        "AND d.objid = p.oid AND d.deptype = 'e') "
        "UNION ALL "
        "SELECT 'public.' || t.typname FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace "
        "LEFT JOIN pg_class c ON c.oid = t.typrelid WHERE n.nspname = 'public' "
        "AND (t.typtype IN ('d', 'e', 'r') OR (t.typtype = 'c' AND c.relkind = 'c')) "
        "AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.classid = 'pg_type'::regclass AND d.objid = t.oid AND d.deptype = 'e')"
    ).fetchall()
    return sorted(
        Hallazgo("objeto_en_public", objeto, "las tablas y funciones de Abasto no van en public") for (objeto,) in filas
    )


# --- Tablas de solo inserción (07 RF-BD-020.CA1; Tarea 4 de B1) -------------------------------------------------------------

TABLAS_SOLO_INSERCION: tuple[str, ...] = (
    "auditoria",
    "configuracion_motor",
    "configuracion_plataforma",
    "plan",
    "consumo_ia",
    "linea_base_panel",
)
"""Las tablas de solo inserción de 07 RF-BD-020.CA1. Las que su bloque aún no crea se saltan hasta que existan."""


def tablas_solo_insercion_sin_disparador(con: psycopg.Connection[Any], tablas: Sequence[str]) -> list[Hallazgo]:
    """A cada tabla de `tablas` que existe en `abasto` le exige `<t>_prohibir_cambio` y `<t>_prohibir_vaciado`, habilitados y con
    `app.prohibir_cambio` (07 RF-BD-020.CA1). Regla `solo_insercion_sin_disparador`, detalle `falta <disparador>`."""
    hallazgos: list[Hallazgo] = []
    for tabla in tablas:
        if con.execute("SELECT to_regclass(%s)", (f"{ESQUEMA}.{tabla}",)).fetchone() == (None,):
            continue
        presentes = {
            str(nombre)
            for (nombre,) in con.execute(
                "SELECT t.tgname FROM pg_trigger t WHERE t.tgrelid = to_regclass(%s) AND NOT t.tgisinternal "
                "AND t.tgenabled <> 'D' AND t.tgfoid = to_regprocedure('app.prohibir_cambio()')",
                (f"{ESQUEMA}.{tabla}",),
            ).fetchall()
        }
        hallazgos.extend(
            Hallazgo("solo_insercion_sin_disparador", f"{ESQUEMA}.{tabla}", f"falta {disparador}")
            for disparador in (f"{tabla}_prohibir_cambio", f"{tabla}_prohibir_vaciado")
            if disparador not in presentes
        )
    return sorted(hallazgos)
