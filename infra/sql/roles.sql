-- Roles de Abasto (06 RF-SEG-002). Guion de psql idempotente: crea los roles que faltan y en cada corrida les aplica sus atributos.
--
-- Recibe solo los verificadores SCRAM de las claves (BD_VERIFICADOR_<ROL>, calculados por infra/local/scram.py), nunca las claves:
-- así una clave no queda en el registro del servidor ni siquiera con log_statement = all o con pgaudit.
-- Se corre en una sola transacción:
--   psql -v ON_ERROR_STOP=1 --single-transaction -f infra/sql/roles.sql
-- Las sentencias con nombres o verificadores se arman con format(...) \gexec, porque psql no expande sus variables dentro de DO.
--
-- Corre igual como superusuario (el clúster local) que como un rol sin SUPERUSER pero con CREATEROLE y BYPASSRLS (el `postgres` de
-- Supabase alojado, Tarea 25). Por eso:
--   * Nunca nombra SUPERUSER ni NOSUPERUSER: desde PostgreSQL 16 solo un superusuario puede nombrar ese atributo en ALTER ROLE,
--     aunque sea para dejarlo en falso. Un rol creado con CREATE ROLE nace sin SUPERUSER y quien no es superusuario no puede
--     dárselo; una guarda aborta si alguno de los siete roles ya es superusuario.
--   * Solo nombra un atributo cuando el rol no lo tiene como se pide: nombrar NOCREATEDB, NOCREATEROLE o NOBYPASSRLS exige al
--     que corre el guion tener ese mismo atributo, aunque el rol ya esté como se quiere.
--   * Aborta, en vez de seguir con un WARNING, si abasto_owner no queda con CREATE sobre la base.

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

-- 4. Ninguno de los siete puede ser superusuario. Este guion no lo arregla: quien no es superusuario no puede cambiar ese atributo.
SELECT format('DO $falla$ BEGIN RAISE EXCEPTION ''%%'', %L; END $falla$',
              'Son superusuarios y no deben serlo: ' || string_agg(rolname, ', ' ORDER BY rolname)
              || '. Un superusuario debe quitarles el atributo (ALTER ROLE <rol> NOSUPERUSER) antes de volver a correr este guion.')
  FROM pg_roles
 WHERE rolname IN ('abasto_owner', 'abasto_migraciones', 'abasto_puerta', 'abasto_api', 'abasto_worker', 'abasto_auth', 'abasto_respaldo')
   AND rolsuper
HAVING count(*) > 0
\gexec

-- 5. Atributos, en cada corrida, solo los que hoy difieren de lo pedido (ver el encabezado). Los dos roles sin sesión son el dueño de
--    los objetos (abasto_owner) y el de las funciones de puerta (abasto_puerta); los cinco con sesión reciben su verificador y solo
--    migraciones y respaldo saltan RLS. Ninguno crea bases ni roles.
SELECT format('ALTER ROLE %I WITH %s', rol, cambios)
  FROM (SELECT d.rol,
               concat_ws(' ',
                         CASE WHEN r.rolcanlogin <> d.sesion THEN CASE WHEN d.sesion THEN 'LOGIN' ELSE 'NOLOGIN' END END,
                         CASE WHEN r.rolbypassrls <> d.salta_rls THEN CASE WHEN d.salta_rls THEN 'BYPASSRLS' ELSE 'NOBYPASSRLS' END END,
                         CASE WHEN r.rolcreatedb THEN 'NOCREATEDB' END,
                         CASE WHEN r.rolcreaterole THEN 'NOCREATEROLE' END,
                         CASE WHEN d.verificador IS NOT NULL THEN format('PASSWORD %L', d.verificador) END) AS cambios
          FROM (VALUES ('abasto_owner', false, false, NULL),
                       ('abasto_puerta', false, true, NULL),
                       ('abasto_migraciones', true, true, :'verificador_migraciones'),
                       ('abasto_api', true, false, :'verificador_api'),
                       ('abasto_worker', true, false, :'verificador_worker'),
                       ('abasto_auth', true, false, :'verificador_auth'),
                       ('abasto_respaldo', true, true, :'verificador_respaldo')) AS d (rol, sesion, salta_rls, verificador)
          JOIN pg_roles r ON r.rolname = d.rol) AS c
 WHERE cambios <> ''
\gexec

-- El respaldo solo lee.
ALTER ROLE abasto_respaldo SET default_transaction_read_only = on;
-- La web pide search_path=better_auth al conectarse; si el pooler no reenvía la opción, esto la cubre (igual que roles-supabase.sql).
ALTER ROLE abasto_auth SET search_path = better_auth;

-- 6. Membresías: migraciones cambia el esquema con SET ROLE abasto_owner y deja las funciones de puerta a nombre de abasto_puerta
--    (decisión 10 del plan B0).
GRANT abasto_owner TO abasto_migraciones;
GRANT abasto_puerta TO abasto_migraciones;

-- 7. El dueño crea los esquemas en la base actual.
SELECT format('GRANT CREATE ON DATABASE %I TO abasto_owner', current_database())
\gexec

-- GRANT no falla cuando quien lo corre no es dueño de la base ni tiene CREATE con GRANT OPTION: solo da un WARNING y no otorga nada.
-- Sin esta guarda el guion terminaría bien y abasto_owner no podría crear su esquema.
SELECT format('DO $falla$ BEGIN RAISE EXCEPTION ''%%'', %L; END $falla$',
              'abasto_owner no tiene CREATE sobre la base ' || current_database() || ' porque ' || current_user
              || ' no es su dueño ni tiene CREATE con GRANT OPTION sobre ella. Corre este guion con el dueño de la base'
              || ' o dale ese permiso, y vuelve a correr.')
 WHERE NOT has_database_privilege('abasto_owner', current_database(), 'CREATE')
\gexec
