-- Roles de Abasto (06 RF-SEG-002). Guion de psql idempotente: crea los roles que faltan y en cada corrida les aplica sus atributos.
--
-- Recibe solo los verificadores SCRAM de las claves (BD_VERIFICADOR_<ROL>, calculados por infra/local/scram.py), nunca las claves:
-- así una clave no queda en el registro del servidor ni siquiera con log_statement = all o con pgaudit.
-- Se corre en una sola transacción:
--   psql -v ON_ERROR_STOP=1 --single-transaction -f infra/sql/roles.sql
-- Las sentencias con nombres o verificadores se arman con format(...) \gexec, porque psql no expande sus variables dentro de DO.

\set ON_ERROR_STOP on

SET client_min_messages = warning;

-- 1. Los cinco verificadores deben venir en el entorno; si falta uno, se aborta nombrándolo y antes de cambiar nada.
\getenv verificador_migraciones BD_VERIFICADOR_ABASTO_MIGRACIONES
\getenv verificador_api BD_VERIFICADOR_ABASTO_API
\getenv verificador_worker BD_VERIFICADOR_ABASTO_WORKER
\getenv verificador_auth BD_VERIFICADOR_ABASTO_AUTH
\getenv verificador_respaldo BD_VERIFICADOR_ABASTO_RESPALDO

\if :{?verificador_migraciones}
\else
  DO $falta$ BEGIN RAISE EXCEPTION 'Falta la variable BD_VERIFICADOR_ABASTO_MIGRACIONES'; END $falta$;
\endif
\if :{?verificador_api}
\else
  DO $falta$ BEGIN RAISE EXCEPTION 'Falta la variable BD_VERIFICADOR_ABASTO_API'; END $falta$;
\endif
\if :{?verificador_worker}
\else
  DO $falta$ BEGIN RAISE EXCEPTION 'Falta la variable BD_VERIFICADOR_ABASTO_WORKER'; END $falta$;
\endif
\if :{?verificador_auth}
\else
  DO $falta$ BEGIN RAISE EXCEPTION 'Falta la variable BD_VERIFICADOR_ABASTO_AUTH'; END $falta$;
\endif
\if :{?verificador_respaldo}
\else
  DO $falta$ BEGIN RAISE EXCEPTION 'Falta la variable BD_VERIFICADOR_ABASTO_RESPALDO'; END $falta$;
\endif

-- 2. Que cada valor sea de verdad un verificador SCRAM y no una clave en claro, que PostgreSQL aceptaría y registraría tal cual.
SELECT format('DO $malo$ BEGIN RAISE EXCEPTION %L; END $malo$',
              'El verificador de ' || rol || ' no tiene el formato SCRAM-SHA-256, iteraciones:sal, StoredKey:ServerKey')
  FROM (VALUES ('abasto_migraciones', :'verificador_migraciones'),
               ('abasto_api', :'verificador_api'),
               ('abasto_worker', :'verificador_worker'),
               ('abasto_auth', :'verificador_auth'),
               ('abasto_respaldo', :'verificador_respaldo')) AS v (rol, verificador)
 WHERE verificador !~ '^SCRAM-SHA-256\$[0-9]+:[A-Za-z0-9+/]+=*\$[A-Za-z0-9+/]+=*:[A-Za-z0-9+/]+=*$'
\gexec

-- 3. Crea los roles que no existan.
SELECT format('CREATE ROLE %I', rol)
  FROM (VALUES ('abasto_owner'), ('abasto_migraciones'), ('abasto_puerta'), ('abasto_api'),
               ('abasto_worker'), ('abasto_auth'), ('abasto_respaldo')) AS r (rol)
 WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r.rol)
\gexec

-- 4. Atributos, en cada corrida. Los dos roles sin sesión: el dueño de los objetos y el de las funciones de puerta.
ALTER ROLE abasto_owner WITH NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
ALTER ROLE abasto_puerta WITH NOLOGIN NOSUPERUSER BYPASSRLS NOCREATEDB NOCREATEROLE;

-- Los cinco roles con sesión, con su verificador. Solo migraciones y respaldo saltan RLS.
SELECT format('ALTER ROLE %I WITH LOGIN NOSUPERUSER %s NOCREATEDB NOCREATEROLE PASSWORD %L', rol, bypass, verificador)
  FROM (VALUES ('abasto_migraciones', 'BYPASSRLS', :'verificador_migraciones'),
               ('abasto_api', 'NOBYPASSRLS', :'verificador_api'),
               ('abasto_worker', 'NOBYPASSRLS', :'verificador_worker'),
               ('abasto_auth', 'NOBYPASSRLS', :'verificador_auth'),
               ('abasto_respaldo', 'BYPASSRLS', :'verificador_respaldo')) AS v (rol, bypass, verificador)
\gexec

-- El respaldo solo lee.
ALTER ROLE abasto_respaldo SET default_transaction_read_only = on;

-- 5. Membresías: migraciones cambia el esquema con SET ROLE abasto_owner y deja las funciones de puerta a nombre de abasto_puerta
--    (decisión 10 del plan B0).
GRANT abasto_owner TO abasto_migraciones;
GRANT abasto_puerta TO abasto_migraciones;

-- 6. El dueño crea los esquemas en la base actual.
SELECT format('GRANT CREATE ON DATABASE %I TO abasto_owner', current_database())
\gexec
