-- Roles que Supabase trae de fábrica, para que las migraciones y las pruebas locales y de CI vean los mismos nombres.
-- Se usa solo en local y en CI (nunca en pruebas ni en producción, donde existen de verdad). Idempotente.
-- Se corre junto con roles.sql:
--   psql -v ON_ERROR_STOP=1 --single-transaction -f infra/sql/roles.sql -f infra/sql/roles_supabase_simulados.sql

\set ON_ERROR_STOP on

SET client_min_messages = warning;

SELECT format('CREATE ROLE %I', rol)
  FROM (VALUES ('anon'), ('authenticated'), ('service_role')) AS r (rol)
 WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r.rol)
\gexec

ALTER ROLE anon WITH NOLOGIN;
ALTER ROLE authenticated WITH NOLOGIN;
ALTER ROLE service_role WITH NOLOGIN;
