# ruff: noqa: E501 -- cada sentencia SQL va completa
"""Lo que se compara entre la base respaldada y la restaurada: filas, revisión y una foto del catálogo.

La foto cubre tablas (columnas, RLS, dueño, políticas y permisos), vistas, secuencias, índices, restricciones, disparadores,
funciones, tipos, esquemas y privilegios por defecto. Va dentro del respaldo cifrado, nunca aparte.
"""

from collections.abc import Mapping
from typing import Any, Final

import psycopg
from psycopg import sql

ESQUEMAS: Final = ("abasto", "app", "better_auth", "procrastinate")
ESQUEMAS_DE_LA_PLATAFORMA: Final = frozenset(
    {
        "auth",
        "cron",
        "extensions",
        "graphql",
        "graphql_public",
        "information_schema",
        "net",
        "pgbouncer",
        "pgsodium",
        "pgsodium_masks",
        "public",
        "realtime",
        "_realtime",
        "storage",
        "supabase_functions",
        "supabase_migrations",
        "vault",
    }
)
"""Los que trae Supabase (o PostgreSQL) y Abasto no usa. Cualquier otro hace fallar el respaldo: podría tener datos que no copia."""
DUENOS: Final = ("abasto_owner", "abasto_puerta")
GRUPOS: Final = ("filas", "catalogo", "secuencias")

# Las definiciones van en su forma corta (`true`): al volver a leerse, PostgreSQL agrupa distinto los paréntesis de un mismo `AND`.
_ACL: Final = """(SELECT md5(string_agg(concat_ws(',', CASE a.grantee WHEN 0 THEN 'PUBLIC' ELSE a.grantee::regrole::text END,
  a.privilege_type, a.is_grantable), ';' ORDER BY a.grantee::regrole::text, a.privilege_type, a.is_grantable))
  FROM aclexplode({acl}) a)"""


def _acl(expresion: str) -> str:
    return _ACL.format(acl=expresion)


_CATALOGO: Final = f"""
SELECT 'tabla ' || c.oid::regclass,
       concat_ws('|', c.relkind, c.relrowsecurity, c.relforcerowsecurity, pg_get_userbyid(c.relowner), c.reloptions::text,
         pg_get_partkeydef(c.oid), pg_get_expr(c.relpartbound, c.oid, true),
         (SELECT md5(string_agg(concat_ws(',', a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull, a.attidentity,
                  a.attgenerated, pg_get_expr(d.adbin, d.adrelid, true), a.attcollation::regcollation), ';' ORDER BY a.attnum))
            FROM pg_attribute a LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
           WHERE a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped),
         (SELECT md5(string_agg(concat_ws(',', p.polname, p.polcmd, p.polpermissive,
                  (SELECT string_agg(CASE x WHEN 0 THEN 'PUBLIC' ELSE x::regrole::text END, '+' ORDER BY x::regrole::text)
                     FROM unnest(p.polroles) x),
                  pg_get_expr(p.polqual, p.polrelid, true), pg_get_expr(p.polwithcheck, p.polrelid, true)), ';' ORDER BY p.polname))
            FROM pg_policy p WHERE p.polrelid = c.oid),
         {_acl("coalesce(c.relacl, acldefault('r', c.relowner))")},
         (SELECT md5(string_agg(concat_ws(',', t.attname, a.grantee::regrole, a.privilege_type), ';'
                                ORDER BY t.attname, a.grantee::regrole::text, a.privilege_type))
            FROM pg_attribute t CROSS JOIN LATERAL aclexplode(t.attacl) a WHERE t.attrelid = c.oid AND t.attacl IS NOT NULL))
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
 WHERE c.relkind IN ('r', 'p', 'f') AND n.nspname = ANY (%(esquemas)s)
UNION ALL
SELECT 'vista ' || c.oid::regclass,
       concat_ws('|', c.relkind, pg_get_userbyid(c.relowner), c.reloptions::text, md5(pg_get_viewdef(c.oid, true)),
         {_acl("coalesce(c.relacl, acldefault('r', c.relowner))")})
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
 WHERE c.relkind IN ('v', 'm') AND n.nspname = ANY (%(esquemas)s)
UNION ALL
SELECT 'secuencia ' || c.oid::regclass,
       concat_ws('|', pg_get_userbyid(c.relowner), s.seqtypid::regtype, s.seqstart, s.seqincrement, s.seqmin, s.seqmax, s.seqcycle,
         (SELECT concat_ws('.', d.refobjid::regclass, d.refobjsubid, d.deptype) FROM pg_depend d
           WHERE d.classid = 'pg_class'::regclass AND d.objid = c.oid AND d.refclassid = 'pg_class'::regclass
             AND d.deptype IN ('a', 'i')),
         {_acl("coalesce(c.relacl, acldefault('s', c.relowner))")})
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace JOIN pg_sequence s ON s.seqrelid = c.oid
 WHERE n.nspname = ANY (%(esquemas)s)
UNION ALL
SELECT 'indice ' || i.indexrelid::regclass,
       concat_ws('|', pg_get_indexdef(i.indexrelid, 0, true), i.indisvalid, i.indisready, i.indisprimary, i.indisclustered, i.indisreplident)
  FROM pg_index i JOIN pg_class c ON c.oid = i.indrelid JOIN pg_namespace n ON n.oid = c.relnamespace
 WHERE n.nspname = ANY (%(esquemas)s)
UNION ALL
SELECT 'restriccion ' || r.connamespace::regnamespace || '.' || r.conname || ' ' || r.conrelid::regclass || ' ' || r.contypid::regtype,
       concat_ws('|', pg_get_constraintdef(r.oid, true), r.convalidated, r.condeferrable, r.condeferred)
  FROM pg_constraint r JOIN pg_namespace n ON n.oid = r.connamespace WHERE n.nspname = ANY (%(esquemas)s)
UNION ALL
SELECT 'disparador ' || t.tgrelid::regclass || '.' || t.tgname, concat_ws('|', pg_get_triggerdef(t.oid, true), t.tgenabled)
  FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid JOIN pg_namespace n ON n.oid = c.relnamespace
 WHERE NOT t.tgisinternal AND n.nspname = ANY (%(esquemas)s)
UNION ALL
SELECT 'regla ' || r.ev_class::regclass || '.' || r.rulename, pg_get_ruledef(r.oid, true)
  FROM pg_rewrite r JOIN pg_class c ON c.oid = r.ev_class JOIN pg_namespace n ON n.oid = c.relnamespace
 WHERE r.rulename <> '_RETURN' AND n.nspname = ANY (%(esquemas)s)
UNION ALL
SELECT 'funcion ' || f.oid::regprocedure,
       concat_ws('|', pg_get_userbyid(f.proowner), f.prosecdef, f.proconfig::text,
         CASE WHEN f.prokind IN ('f', 'p') THEN md5(pg_get_functiondef(f.oid)) ELSE f.prokind::text END,
         {_acl("coalesce(f.proacl, acldefault('f', f.proowner))")})
  FROM pg_proc f JOIN pg_namespace n ON n.oid = f.pronamespace WHERE n.nspname = ANY (%(esquemas)s)
UNION ALL
SELECT 'tipo ' || t.oid::regtype,
       concat_ws('|', t.typtype, pg_get_userbyid(t.typowner), format_type(t.typbasetype, t.typtypmod), t.typnotnull, t.typdefault,
         (SELECT string_agg(e.enumlabel, ',' ORDER BY e.enumsortorder) FROM pg_enum e WHERE e.enumtypid = t.oid),
         {_acl("coalesce(t.typacl, acldefault('T', t.typowner))")})
  FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace
 WHERE n.nspname = ANY (%(esquemas)s)
   AND (t.typtype IN ('d', 'e', 'r')
        OR (t.typtype = 'c' AND EXISTS (SELECT 1 FROM pg_class c WHERE c.oid = t.typrelid AND c.relkind = 'c')))
UNION ALL
SELECT 'esquema ' || n.nspname,
       concat_ws('|', pg_get_userbyid(n.nspowner), {_acl("coalesce(n.nspacl, acldefault('n', n.nspowner))")})
  FROM pg_namespace n WHERE n.nspname = ANY (%(esquemas)s)
UNION ALL
SELECT concat_ws(' ', 'por_defecto', pg_get_userbyid(d.defaclrole), coalesce(n.nspname, '(todos)'), d.defaclobjtype),
       {_acl("d.defaclacl")}
  FROM pg_default_acl d LEFT JOIN pg_namespace n ON n.oid = d.defaclnamespace
 WHERE n.nspname = ANY (%(esquemas)s) OR (d.defaclnamespace = 0 AND pg_get_userbyid(d.defaclrole) = ANY (%(duenos)s))
"""

PRIVILEGIOS_POR_DEFECTO_GLOBALES: Final = tuple(
    f"ALTER DEFAULT PRIVILEGES FOR ROLE {rol} REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC" for rol in DUENOS
)
"""Los que ponen las migraciones sin esquema. `pg_dump -n` no los copia: sin ellos, toda función nueva nacería abierta a PUBLIC."""


def esquemas_desconocidos(con: psycopg.Connection[Any]) -> list[str]:
    """Esquemas que no son de Abasto, de PostgreSQL ni de Supabase, y `public` si tiene tablas propias."""
    filas = con.execute("SELECT nspname FROM pg_namespace WHERE nspname !~ '^pg_' ORDER BY 1").fetchall()
    ajenos = [str(f[0]) for f in filas if f[0] not in ESQUEMAS and f[0] not in ESQUEMAS_DE_LA_PLATAFORMA]
    en_public = con.execute(
        "SELECT 1 FROM pg_class c WHERE c.relnamespace = to_regnamespace('public') AND c.relkind IN ('r', 'p', 'f', 'm', 'S') "
        "AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.classid = 'pg_class'::regclass AND d.objid = c.oid AND d.deptype = 'e')"
    ).fetchone()
    return [*ajenos, *(["public"] if en_public else [])]


def leer(con: psycopg.Connection[Any]) -> dict[str, Any]:
    """Revisión de Alembic, filas por tabla, catálogo y valor de las secuencias, con un rol que ve todas las filas."""
    tablas = con.execute(
        "SELECT schemaname, tablename FROM pg_tables WHERE schemaname = ANY (%s) ORDER BY 1, 2", (list(ESQUEMAS),)
    ).fetchall()
    filas: dict[str, int] = {}
    for esquema, tabla in tablas:
        fila = con.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(esquema, tabla))).fetchone()
        filas[f"{esquema}.{tabla}"] = int(fila[0]) if fila else 0
    revision = None
    if "abasto.alembic_version" in filas:
        revision = con.execute("SELECT version_num FROM abasto.alembic_version").fetchone()
    # Sin ningún esquema en el camino, los nombres que arma el catálogo salen siempre completos.
    con.execute("SET LOCAL search_path = ''")
    catalogo = {str(k): str(v) for k, v in con.execute(_CATALOGO, {"esquemas": list(ESQUEMAS), "duenos": list(DUENOS)})}
    secuencias = {
        f"{e}.{s}": int(v or 0)
        for e, s, v in con.execute(
            "SELECT schemaname, sequencename, last_value FROM pg_sequences WHERE schemaname = ANY (%s)", (list(ESQUEMAS),)
        )
    }
    return {"revision": revision[0] if revision else None, "filas": filas, "catalogo": catalogo, "secuencias": secuencias}


def diferencias(esperado: Mapping[str, Any], obtenido: Mapping[str, Any]) -> dict[str, tuple[object, object]]:
    """Lo que no calza, por nombre: (esperado, obtenido). Vacío = iguales. Un grupo que falta en `esperado` es una diferencia."""
    hallazgos: dict[str, tuple[object, object]] = {}
    for grupo in GRUPOS:
        if grupo not in esperado:
            hallazgos[grupo] = (None, "presente")
            continue
        antes, despues = esperado[grupo], obtenido[grupo]
        for clave in sorted(set(antes) | set(despues)):
            previo, nuevo = antes.get(clave), despues.get(clave)
            if grupo == "secuencias" and previo is not None and nuevo is not None and nuevo >= previo:
                continue  # las secuencias no respetan la foto: pueden avanzar entre el manifiesto y el volcado, nunca retroceder
            if previo != nuevo:
                hallazgos[f"secuencia {clave}" if grupo == "secuencias" else clave] = (previo, nuevo)
    if obtenido["revision"] != esperado.get("revision"):
        hallazgos["revision"] = (esperado.get("revision"), obtenido["revision"])
    return hallazgos
