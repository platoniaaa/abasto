# Versiones fijadas

Registro de las versiones que usa Abasto, con su fecha de fijación y la regla que las rige (06 RF-ARQ-003). Cada tarea que fija piezas nuevas agrega su sección aquí.

## Regla de los 14 días

- Una dependencia se adopta con 14 o más días corridos de publicada (`dependencia_antiguedad_min_dias_corridos` = 14, 00 §8), salvo un parche de seguridad con la etiqueta `parche-seguridad` que cite el aviso (RF-ARQ-003.CA3). La excepción es por paquete: el cuerpo del PR trae una línea `<paquete> <versión>: <aviso>` (GHSA, CVE o PYSEC) por cada versión joven, y solo esos pares quedan eximidos; cualquier otra versión joven del PR, también una dependencia transitiva, se rechaza (`infra/ci/antiguedad.py`).
- Decisión 8 del plan: la regla rige desde B0. `exclude-newer` de uv vale la fecha de fijación menos 14 días: el corte de la línea «Segunda fijación» de esta página (fijación del 02-11-2026, `exclude-newer = "2026-10-19T00:00:00Z"` en el `pyproject.toml` de la raíz). La primera fijación (01-11-2026) usó el corte 18-10-2026.
- `uv.lock` deja cada versión exacta (RF-ARQ-003.CA1). Ningún paquete del bloqueo, directo o indirecto, se publicó después del corte (18-10-2026 en la primera fijación, 19-10-2026 desde la segunda); desde la segunda fijación no hay parches de seguridad con techo propio.
- En npm, el `.npmrc` de la raíz fija `before=<corte>` (la misma fecha) y `engine-strict=true`, y los `package.json` llevan versiones exactas, sin `^` ni `~`. `before` rige `npm install`, no `npm ci`. `package-lock.json` deja cada versión exacta; `before` hace que `npm install` solo resuelva versiones publicadas antes del corte.

## Python (Tarea 1) · fijado el 01-11-2026

| Pieza | Versión fijada | Publicada | Días al fijar | Nota |
|---|---|---|---|---|
| Python | 3.14.10 | 25-10-2026 | 7 | Runtime: `.python-version` y `requires-python = ">=3.14,<3.15"`. Por decisión 8 se mantiene el valor de la tabla de 06; cumple los 14 días el 08-11-2026, antes de B1 |
| uv | 0.13.6 | 27-10-2026 | 5 | Runtime, instalado en la Tarea 0. Cumple los 14 días el 10-11-2026 (decisión 8) |
| uv_build | 0.13.1 | 14-10-2026 | 18 | Backend de los dos paquetes del workspace: `uv_build>=0.13.1,<0.14`. Es la última publicada antes del 18-10-2026 (la 0.13.2 salió el 19-10-2026). La plantilla de uv 0.13.6 pide `>=0.13.6`, que `exclude-newer` deja fuera |
| pytest | 9.1.1 | 19-06-2026 | 135 | 06 trae 9.2.0 (27-10-2026, con menos de 14 días): la regla manda sobre el techo |
| hypothesis | 6.170.1 | 16-10-2026 | 16 | 06 trae 6.170.14 (30-10-2026) |
| ruff | 0.17.1 | 15-10-2026 | 17 | 06 trae 0.17.3 (27-10-2026) |
| mypy | 2.4.0 | 01-10-2026 | 31 | 06 trae 2.4.1 (28-10-2026) |
| pip-audit | 2.10.1 | 10-06-2026 | 144 | Igual a 06 |
| anyio | 4.15.1 | 05-09-2026 | 57 | Complemento de pytest para las pruebas `async def` (`infra/pruebas_comunes.py`). No está en la tabla de 06 |
| httpx | 0.28.1 | 06-12-2024 | 695 | Cliente HTTP de las pruebas y de la comprobación del despliegue. Desde la Tarea 8 de B1 es también dependencia de ejecución de `apps/api` (`httpx>=0.28.1`): la API pide el JWKS de la web (06 RF-ARQ-005.CA3). Misma versión, sin descarga nueva. No está en la tabla de 06 |
| pyyaml | 6.0.3 | 25-09-2025 | 402 | Lectura de los archivos YAML de configuración (flujos de CI, Dependabot, Render) en las pruebas. No está en la tabla de 06 |

Las demás piezas de la tabla de 06 (FastAPI, SQLAlchemy, Pydantic, Alembic, Procrastinate, psycopg y el resto) las fija la tarea que las usa por primera vez, con la misma regla.

## Node y la web (Tarea 15) · fijado el 01-11-2026

| Pieza | Versión fijada | Publicada | Días al fijar | Nota |
|---|---|---|---|---|
| Node.js | 24.22.2 | 27-10-2026 | 5 | Runtime: `.nvmrc` y `"engines": {"node": "24.x"}` en la raíz. Igual a 06. Por decisión 8 se mantiene el valor de la tabla de 06; cumple los 14 días el 10-11-2026, antes de B1 |
| npm | 11.19.1 | 26-08-2026 | 66 | Viene en el zip de Node. Desde esta versión npm no ejecuta los scripts de instalación de las dependencias sin una aprobación en `allowScripts`: la raíz deniega `esbuild` y `unrs-resolver`, que no los necesitan (traen su binario por dependencias opcionales) |
| next | 16.4.5 | 03-11-2026 | 15 | 06 trae 16.4.3. Subida el 18-11-2026 por los avisos GHSA-mfr8-8qww-v76h (16.3.0 a 16.4.4) y GHSA-vc7v-qv4w-wrv8 (16.2.0 a 16.4.4), ambos moderados y parchados en 16.4.5; la web no usa `unstable_cache` ni `use cache`. Es una excepción de seguridad a la regla de 14 días: `.npmrc` queda en `before=2026-10-19`, el corte de uv (ver «Excepciones»); solo cambiaron los paquetes `next` y `@next/*`. Verificado: `next build`, `eslint .`, `tsc --noEmit` y vitest (39 archivos, 176 pruebas). El `proxy.ts` de Next 16 reemplaza a `middleware.ts` |
| react, react-dom | 19.3.1 | 14-10-2026 | 17 | Igual a 06 |
| @sentry/nextjs | 11.12.0 | 10-11-2026 | 18 | 06 trae 11.10.0. Subida desde 11.8.0 el 28-11-2026 por GHSA-3g3m-2fjr-6pw4 (ver «Segunda fijación»). La serie 11 ya no lee `sendDefaultPii` y recoge cookies, cabeceras, cuerpos y variables locales si no se le dice lo contrario: la web lo apaga con `dataCollection` (`opcionesSentryWeb`) |
| typescript | 7.0.2 | 08-07-2026 | 115 | Igual a 06. Resultado con Next 16.4.2 y typescript-eslint: ver abajo |
| vitest | 5.0.5 | 15-10-2026 | 16 | Igual a 06 |
| jsdom | 30.1.3 | 15-10-2026 | 16 | Ambiente DOM de las pruebas de Vitest. No está en la tabla de 06 |
| eslint | 10.15.0 | 13-11-2026 | 15 | No está en la tabla de 06. Subida desde 10.13.0 el 28-11-2026 por GHSA-g3hv-75wg-m249 (ver «Segunda fijación»). Los complementos de eslint-config-next declaran compatibilidad hasta ESLint 9, y npm les resuelve la 9.39.5 (marcada como sin soporte) en la raíz; `eslint .` de la web corre con la 10.15.0 (la de `apps/web/node_modules/eslint`), carga la configuración y detecta errores (comprobado con un error a propósito el 01-11-2026 con la 10.13.0, que era la fijada entonces) |
| eslint-config-next | 16.4.5 | 03-11-2026 | 15 | Misma versión que `next`. Trae typescript-eslint 8.71.2 (12-10-2026) y los complementos de React |
| @types/node | 24.19.2 | 09-10-2026 | 22 | De la rama 24, como el runtime |
| @types/react, @types/react-dom | 19.3.0 | 09-09-2026 | 52 | |
| vercel | 64.5.0 | 16-10-2026 | 15 | CLI de despliegue, `devDependency` de la raíz. Se usa con `npx --no-install` (Tarea 22). No está en la tabla de 06 |

**TypeScript 7.0.2 con Next 16 y typescript-eslint (RF-ARQ-003).** Probado el 01-11-2026 en Windows 11 con Node 24.22.2: `next build` (Turbopack) termina con "Compiled successfully" y "Finished TypeScript"; `tsc --noEmit` y `eslint .` pasan, y `vitest run --typecheck` también. No hubo falla, así que no se baja a 6.0.3 (`6.0.3` queda como respaldo, publicado el 16-04-2026). Fuente: las salidas de esas cuatro órdenes, en el informe de la Tarea 15. Una salvedad: typescript-eslint 8.71.2 declara `typescript >=4.8.4 <6.1.0`, así que npm le resuelve una copia de TypeScript 5.9.3, en la raíz de `node_modules`, mientras `apps/web` usa la 7.0.2: ESLint no usa TypeScript 7. La configuración de la web no usa reglas con información de tipos; si una tarea posterior las agrega, hay que volver a probar esta combinación.

## Base de datos y migraciones (Tarea 3) · fijado el 01-11-2026

| Pieza | Versión fijada | Publicada | Días al fijar | Nota |
|---|---|---|---|---|
| sqlalchemy | 2.1.5 | 16-10-2026 | 16 | Serie 2.x. 06 trae 2.1.6 (21-10-2026, con 11 días): la regla manda sobre el techo |
| alembic | 1.20.0 | 11-09-2026 | 51 | 06 trae 1.20.1 (22-10-2026, con 10 días). Usa `%(here)s`, `path_separator` y `prepend_sys_path` de `alembic.ini` |
| mako | 1.4.3 | 22-09-2026 | 40 | Dependencia de alembic (plantilla `script.py.mako`) |
| markupsafe | 3.0.4 | 02-10-2026 | 30 | Dependencia de mako |
| psycopg, psycopg-binary | 3.3.6 | 18-09-2026 | 44 | Igual a 06. Ya estaba en el grupo `dev`; ahora también es dependencia de `apps/api` (SQLAlchemy usa `postgresql+psycopg://`) |

Las fechas salen de `upload-time` en `uv.lock`; los días son la diferencia de fechas con el 01-11-2026. Ninguna sube el techo de `exclude-newer` vigente cuando se fijó (18-10-2026).

## API y formato de error (Tarea 10) · fijado el 01-11-2026

| Pieza | Versión fijada | Publicada | Días al fijar | Nota |
|---|---|---|---|---|
| fastapi | 0.143.3 | 16-10-2026 | 16 | `apps/api/pyproject.toml` pide `>=0.143.3`. 06 trae 0.162.0 (23-10-2026, con 9 días): la regla manda sobre el techo |
| starlette | 1.8.0 | 13-10-2026 | 19 | Dependencia de fastapi: el `TestClient`, `HTTPException` y el middleware ASGI de la solicitud. Con httpx instalado, su `TestClient` avisa que httpx quedó en desuso a favor de `httpx2`; el aviso no afecta las pruebas y se silencia con un `filterwarnings` acotado en `pyproject.toml` (no se agrega httpx2) |
| annotated-doc | 0.0.5 | 28-07-2026 | 96 | Dependencia de fastapi |
| opentelemetry-api | 1.45.2 | 29-10-2026 | 25 | Dependencia de fastapi. Excepción de seguridad (23-11-2026): CVE-2026-126360 (1.45.1), parchado en 1.45.2; techo `exclude-newer-package` = 2026-10-30. Los días se cuentan al 23-11-2026 |

Las fechas salen de `upload-time` en `uv.lock`; los días son la diferencia de fechas con el 01-11-2026. Ninguna sube el techo de `exclude-newer` vigente cuando se fijó (18-10-2026).

## Aplicación, salud y protección (Tarea 12) · fijado el 02-11-2026

| Pieza | Versión fijada | Publicada | Días al fijar | Nota |
|---|---|---|---|---|
| uvicorn | 0.54.0 | 25-09-2026 | 38 | `apps/api/pyproject.toml` pide `>=0.54.0`. Servidor de `abasto-api` (`abasto_api.principal:iniciar_api`), con `proxy_headers` detrás de Render |
| click | 8.5.0 | 26-08-2026 | 68 | Dependencia de uvicorn |

Las fechas salen de `upload-time` en `uv.lock`; los días son la diferencia de fechas con el 02-11-2026. Ninguna sube el techo de `exclude-newer` vigente cuando se fijó (18-10-2026). `h11` (dependencia de uvicorn) ya estaba en el bloqueo por httpx.

## Parches de seguridad (RF-ARQ-003.CA3, decisión 15)

Excepciones explícitas y acotadas a la regla de 14 días: cada una sube un solo paquete a la versión que corrige un aviso, con su techo en `exclude-newer-package` del `pyproject.toml` de la raíz; `exclude-newer` y las demás versiones no se mueven. El PR lleva la etiqueta `parche-seguridad` y la línea `<paquete> <versión>: <aviso>` en su cuerpo (`infra/ci/antiguedad.py`). Lo prueba `apps/api/pruebas/calidad/test_versiones.py`.

Excepción vigente en npm (18-11-2026): `next` y `eslint-config-next` 16.4.5 por GHSA-mfr8-8qww-v76h y GHSA-vc7v-qv4w-wrv8 (moderados, 16.2.0 a 16.4.4). npm no tiene un techo por paquete como `exclude-newer-package`, así que `.npmrc` sigue en `before=2026-10-19`, el mismo corte de uv, y la excepción vive en las versiones exactas de los `package.json` y en `package-lock.json` (solo cambiaron `next` y `@next/*`). `npm ci` instala lo bloqueado sin mirar `before`; un `npm install` que necesite resolver `next` de nuevo hay que correrlo con `--before=2026-11-04` y revisar que el bloqueo no cambie otra cosa. Lo prueba `EXCEPCIONES_NPM` en `apps/api/pruebas/calidad/test_versiones.py`. TODO(definitiva): sacar la excepción en la próxima fijación, cuando 16.4.5 quede antes del corte.

Excepción vigente en uv (23-11-2026): `opentelemetry-api` 1.45.2 por CVE-2026-126360, con techo `exclude-newer-package = 2026-10-30`; solo cambió ese paquete en `uv.lock`. TODO(definitiva): sacarla en la próxima fijación.

Excepción vigente en npm por `overrides` del `package.json` raíz (23-11-2026): `zod` 4.6.7 bajo `better-call` por GHSA-mrhx-c7xc-m3w5 (versión ya presente en el bloqueo, publicada antes del corte) y `drizzle-orm` forzado a 0.45.2 por GHSA-gpj5-g38j-94v9; con el override npm deja de instalar drizzle-orm (lo pedía `@better-auth/cli`, retirada el 28-11-2026). Hoy nadie lo pide: solo es una dependencia par opcional de `better-auth` 1.7.10, y el override se mantiene para que, si alguna vez se instala, no sea una versión vulnerable.

Excepción vigente en npm por `overrides` del `package.json` raíz (28-11-2026), para la CLI de `vercel` 64.5.0 (solo desarrollo y el trabajo de despliegue): cada una sube una transitiva dentro de su misma serie mayor, a una versión con 14 o más días de publicada; ninguna de las versiones de `vercel` con 14 días (hasta 65.15.0) cambia esas dependencias, y ni la 68.0.0 cambia `undici` ni `path-to-regexp` de `@vercel/node`. `tar` 7.5.22 (GHSA-23hp-3jrh-7fpw, crítico, y GHSA-r292-9mhp-454m), `smol-toml` 1.9.0 (GHSA-7w5x-hrqm-74c2), `js-yaml@4` 4.3.2 (GHSA-2883-xcg3-v3hh), `path-to-regexp@6` 6.3.0 (GHSA-9wv6-86v2-598j), `path-to-regexp@8` 8.4.2 (GHSA-j3q9-mxjg-w52f), `ajv@8` 8.18.0 (GHSA-2g4f-4pwh-qvx6), `zod@4` 4.6.7 (GHSA-mrhx-c7xc-m3w5), `minimatch@10` 10.2.6 (GHSA-23c5-xmqv-rm74) y `undici@5` 5.29.0 (GHSA-c76h-2ccp-4975 y GHSA-cxrh-j4jr-qwg3). Verificado: `vercel --version`, `vercel build --prod` con un proyecto sintético en `.vercel/project.json` corre `next build` y el constructor `@vercel/next` (en Windows termina en EPERM al crear los enlaces simbólicos de las funciones, cosa del equipo y no de las versiones), `eslint .` de la web y `npm run tipos:api`. Lo que queda vulnerable está en «Avisos aceptados».

Retirada (28-11-2026): `@better-auth/cli` 1.4.22, que traía su propia `better-auth` 1.4.22 con GHSA-965c-763c-88jm y GHSA-pw9m-5jxm-xr6h (críticos) y no arrancaba con la 1.7.10. El DDL de Better Auth lo compila ahora `apps/web/scripts/ddl-better-auth.mjs` con `getMigrations` de la `better-auth` 1.7.10 que corre la web, contra la misma base vacía y desechable de `infra.local.ddl_better_auth` (no aplica la migración). Es el DDL de la CLI salvo el índice único redundante `organization_slug_uidx` (`slug` ya es `unique`), que la CLI emitía y quedó en la revisión `c8d41f6a0e92`: `test_el_ddl_fijado_es_el_que_genera_get_migrations` compara lo generado con `better_auth_1.7.10_esquema_mfa.sql` menos esa línea. Con la CLI salieron del bloqueo 101 entradas (entre ellas `chevrotain`, `@mrleebo/prisma-ast`, `@prisma/client` y `lodash`) sin cambiar ni agregar ninguna otra versión, y el override de `lodash` 4.18.1 (GHSA-r5fr-rjxr-66jc y GHSA-xxjr-mmjv-4gpg), que solo servía a la CLI, se quitó. Verificado: `test_better_auth.py` completo y `test_versiones.py`.

## Avisos aceptados (28-11-2026)

Copias de `package-lock.json` que quedan con avisos abiertos de Dependabot porque su corrección exige un salto de versión mayor que el paquete que las pide no declara, o una versión con menos de 14 días. Ninguna va a producción (`npm audit --omit=dev` da 0) y Python no tiene avisos (`pip-audit`). Lo prueba `AVISOS_ACEPTADOS` en `apps/api/pruebas/calidad/test_versiones.py`, que falla si aparece otra copia vulnerable o si una de estas deja de serlo. TODO(definitiva): revisarlas en la próxima fijación.

| Copia en el bloqueo | Aviso que la mantiene | Por qué no se corrige | Riesgo real |
|---|---|---|---|
| `node_modules/undici` (5.29.0, la de `vercel` y `@vercel/node`, unificadas por el override) | GHSA-2m5v-pch6-74hx, GHSA-qrxm-fqhp-jwvm, GHSA-v9p9-hfj2-hcw8 y los demás de undici 6.x | La corrección está solo en la serie 6; `vercel` 64.5.0 pide la 5 y `@vercel/node` fija 5.28.4 aun en su última versión. Forzar la 6 podría romper `vercel build`/`deploy`, que no se pueden probar sin la cuenta | Bajo: la CLI corre solo en el trabajo de despliegue de CI, habla solo con la API de Vercel por TLS y no usa WebSocket, el interceptor de reintentos ni opciones TLS propias |
| `node_modules/@fastify/busboy` (2.1.1) | GHSA-x8mw-p69m-v3mx, GHSA-gxm5-99cw-xjw9 | Lo trae undici 5; la corrección está en la serie 3 | Bajo: solo procesa cuerpos multipart que reciba la CLI, y la CLI no recibe formularios |
| `node_modules/@vercel/backends/node_modules/zod`, `node_modules/@vercel/express/node_modules/zod`, `node_modules/@vercel/hono/node_modules/zod`, `node_modules/@vercel/python-analysis/node_modules/zod` (3.22.4) | GHSA-mrhx-c7xc-m3w5 | La corrección está solo en zod 4 y esos paquetes piden la 3 | Bajo: validan la configuración del propio proyecto al construir, no datos de terceros |
| `node_modules/glob` (13.0.6) | GHSA-3g3m-2fjr-6pw4 | Lo pide `@vercel/nft` 1.10.0 con `^13`; la corrección es la 14 | Bajo: la anulación por `AbortSignal` no se usa al rastrear archivos del propio repositorio |
| `node_modules/minimatch` (10.2.6, la de `@vercel/python-analysis` y `typescript-eslint` 8.71.2, unificadas por el override) | GHSA-g3hv-75wg-m249 (moderado) | La corrección es la 11.0.1; typescript-eslint 8.73.0, que la trae, salió el 16-11-2026 (menos de 14 días) | Bajo: los patrones los escribe el propio repositorio |

Antes, en uv, sin excepciones desde la segunda fijación: certifi 2026.10.18 (aviso PYSEC-2026-4320, publicada el 18-10-2026) ya cumple los 14 días con el corte del 19-10-2026, así que se borró su techo `exclude-newer-package` (T1-c).

## Segunda fijación

Segunda fijación al comenzar B1 (RF-ARQ-003.CA2): cada dependencia directa pasa a la versión más nueva de su serie con 14 o más días de publicada a la fecha de fijación, y esta sección reemplaza a la anterior. Las bibliotecas cumplen la regla; los tres runtimes son la excepción de T1-a. La línea siguiente es la que leen las pruebas (`test_corte_de_la_regla_de_14_dias_es_el_mismo_en_uv_y_npm`): `exclude-newer` y `before=` valen el corte.

Segunda fijación: 2026-11-02 · corte 2026-10-19

| Pieza | Versión fijada | Publicada | Días al fijar | Nota |
|---|---|---|---|---|
| @playwright/test | 1.64.1 | 14-10-2026 | 19 | |
| @sentry/nextjs | 11.12.0 | 10-11-2026 | 18 | Excepción de seguridad (28-11-2026): GHSA-3g3m-2fjr-6pw4 y GHSA-g3hv-75wg-m249 (moderados) en `glob` 13.0.6 y `minimatch` 10.2.6 de `@sentry/bundler-plugins`, que corre al construir la web; la 11.12.0 trae `glob` 14.0.6 y `minimatch` 11.0.8, y `npm audit --omit=dev` queda en 0. Es la más nueva con 14 días (la 11.13.0 salió el 16-11-2026). Publicada después del corte; los días se cuentan al 28-11-2026. Verificado: `next build`, `tsc --noEmit` y las pruebas de Sentry de la web |
| @types/node | 24.19.2 | 09-10-2026 | 24 | |
| @types/pg | 8.23.1 | 17-08-2026 | 77 | Nueva en B1, `devDependency`: `pg` no trae tipos (T1-f). Misma serie que `pg` |
| @types/react | 19.3.0 | 09-09-2026 | 54 | |
| @types/react-dom | 19.3.0 | 09-09-2026 | 54 | |
| better-auth | 1.7.10 | 15-10-2026 | 18 | Nueva en B1. Identidad de la web (06 RF-SEG-009): plugins `organization`, `admin` y `jwt`, sin `twoFactor` (C3). Verificación de rutas: `apps/web/pruebas/rutas_better_auth_1.7.10.txt`. Su `getMigrations` compila el DDL (`apps/web/scripts/ddl-better-auth.mjs`, desde el 28-11-2026; antes lo generaba `@better-auth/cli` 1.4.22, ya retirada) |
| eslint | 10.15.0 | 13-11-2026 | 15 | Excepción de seguridad (28-11-2026): GHSA-3ppc-4f35-3m26, GHSA-23c5-xmqv-rm74, GHSA-7r86-cg39-jmmj y GHSA-g3hv-75wg-m249 en su `minimatch` 10; la 10.15.0 pasa a `minimatch` 11.0.8 (`@eslint/config-array` 0.23.6). Publicada después del corte; los días se cuentan al 28-11-2026. Verificado: `eslint .` de la web |
| eslint-config-next | 16.4.5 | 03-11-2026 | 15 | Excepción de seguridad (18-11-2026): va con `next`, por GHSA-mfr8-8qww-v76h y GHSA-vc7v-qv4w-wrv8. Los días se cuentan al 18-11-2026 |
| jsdom | 30.1.3 | 15-10-2026 | 18 | |
| lucide-react | 1.59.0 | 17-10-2026 | 16 | Nueva el 28-11-2026: íconos de la web (rediseño del alta, la portada y la app). Licencia ISC, sin dependencias propias, solo pide `react` como par. Publicada antes del corte del 19-10-2026 |
| next | 16.4.5 | 03-11-2026 | 15 | Excepción de seguridad (18-11-2026): GHSA-mfr8-8qww-v76h y GHSA-vc7v-qv4w-wrv8, parchados en 16.4.5. Publicada después del corte; los días se cuentan al 18-11-2026 |
| openapi-typescript | 7.13.0 | 11-02-2026 | 264 | |
| pg | 8.23.1 | 30-09-2026 | 33 | Nueva en B1. Cliente de PostgreSQL de Better Auth y de la CLI |
| react | 19.3.1 | 14-10-2026 | 19 | |
| react-dom | 19.3.1 | 14-10-2026 | 19 | |
| server-only | 0.0.1 | 03-09-2022 | 1524 | Nueva en B1 (Tarea 14a, decisión 14.17), dependencia de `apps/web`. Marca de módulo solo del servidor: `servidor.ts`, `manejador.ts`, `sesion.ts` y `api.ts` la importan para que ningún componente de cliente las empaquete (06 RF-ARQ-005.CA2). Vitest la resuelve a un módulo vacío. La única versión publicada es de 2022 y no tiene dependencias |
| typescript | 7.0.2 | 08-07-2026 | 117 | |
| vercel | 64.5.0 | 16-10-2026 | 17 | |
| vitest | 5.0.5 | 15-10-2026 | 18 | |
| alembic | 1.20.0 | 11-09-2026 | 52 | |
| anyio | 4.15.1 | 05-09-2026 | 58 | |
| fastapi | 0.146.0 | 18-10-2026 | 15 | Sube de 0.143.3 a 0.146.0 con `uv lock --upgrade`; `apps/api/pyproject.toml` sigue pidiendo `>=0.143.3` |
| anthropic | 1.15.0 | 15-10-2026 | 21 | SDK de Claude para Abastin (`adaptadores/claude`); trae httpx2 |
| openpyxl | 3.1.5 | 28-06-2024 | 857 | Prototipo del flujo de compra: lee y escribe las planillas |
| defusedxml | 0.7.1 | 08-03-2021 | 2066 | Revisión de seguridad A1: openpyxl lo usa solo para leer el XML del .xlsx sin entidades externas |
| polars | 2.0.0 | 06-10-2026 | 27 | Prototipo del flujo de compra: cálculo del motor (06, stack del motor) |
| httpx | 0.28.1 | 06-12-2024 | 696 | Dependencia de ejecución de `apps/api` desde la Tarea 8 de B1 (JWKS de la web); mismo bloqueo |
| hypothesis | 6.170.1 | 16-10-2026 | 17 | |
| mypy | 2.4.0 | 01-10-2026 | 32 | |
| pip-audit | 2.10.1 | 10-06-2026 | 145 | |
| procrastinate | 3.10.0 | 23-09-2026 | 40 | |
| psycopg | 3.3.6 | 18-09-2026 | 45 | |
| pydantic-settings | 2.16.0 | 14-10-2026 | 19 | |
| pyjwt | 2.15.1 | 28-09-2026 | 35 | Nueva en B1: `pyjwt[crypto]>=2.15.1` en `apps/api`, verifica el token que emite Better Auth (06 RF-ARQ-005). Queda el mínimo declarado |
| pytest | 9.1.1 | 19-06-2026 | 136 | |
| pyyaml | 6.0.3 | 25-09-2025 | 403 | |
| ruff | 0.17.1 | 15-10-2026 | 18 | |
| sentry-sdk | 2.72.0 | 12-10-2026 | 21 | |
| sqlalchemy | 2.1.5 | 16-10-2026 | 17 | |
| tzdata | 2026.5 | 03-10-2026 | 30 | |
| uvicorn | 0.54.0 | 25-09-2026 | 38 | |
| cryptography | 50.0.2 | 30-09-2026 | 33 | Llega por el extra `crypto` de pyjwt |
| cffi | 2.1.1 | 03-08-2026 | 91 | Dependencia de cryptography |
| pycparser | 3.11 | 09-10-2026 | 24 | Dependencia de cffi |
| starlette | 1.9.0 | 18-10-2026 | 15 | Sube de 1.8.0 con `uv lock --upgrade`; dependencia de fastapi |
| filelock | 4.2.2 | 18-10-2026 | 15 | Sube de 4.2.1 con `uv lock --upgrade`; dependencia de pytest y de pip-audit |
| Python | 3.14.10 | 25-10-2026 | 8 | Excepción de runtime: cumple los 14 días el 08-11-2026. B1 empieza antes por pedido del fundador del 02-11-2026 y no se baja de versión un runtime ya probado (T1-a) |
| uv | 0.13.6 | 27-10-2026 | 6 | Excepción de runtime: cumple los 14 días el 10-11-2026 (T1-a) |
| Node.js | 24.22.2 | 27-10-2026 | 6 | Excepción de runtime: cumple los 14 días el 10-11-2026 (T1-a) |

Las fechas salen de `uv run python -m infra.ci.fijacion tabla --fecha 2026-11-02` (`upload-time` de `uv.lock` y `time` de `npm view`); los días son la diferencia de fechas con el 02-11-2026. `uv lock --upgrade` subió además fastapi, starlette y filelock (filas arriba); `npm` no cambió ninguna versión de la primera fijación (`uv run python -m infra.ci.fijacion npm --fecha 2026-11-02` no marca ninguna). `better-auth` quedó en 1.7.10, así que la lista de rutas `apps/web/pruebas/rutas_better_auth_1.7.10.txt` sigue vigente (T1-j). Si una versión de `better-auth` distinta de 1.7.10 se fija después, `infra/verificaciones/rutas_better_auth.mjs` se vuelve a correr con ella (decisión 8).

## Auditoría de dependencias (Tarea 19) · confirmada el 01-11-2026

Las opciones salen de `--help` de cada herramienta y se probaron contra el repositorio (0 bloquean, 0 avisos); la decisión la toma `uv run python -m infra.ci.auditar` (decisión 15 del plan).

| Herramienta | Orden | Nota |
|---|---|---|
| uv | `uv export --frozen --no-dev --no-emit-workspace --no-hashes --format requirements.txt -o requisitos.txt` | La exportación de `uv.lock` sin el grupo `dev` ni los miembros del workspace |
| pip-audit 2.10.1 | `uv run pip-audit -r requisitos.txt --no-deps --disable-pip --format json > pip.json` | Sin resolver nada ni usar `pip`. Avisa que los requisitos no llevan hash: es esperado, porque `uv.lock` ya fija los hashes |
| npm 11.19.1 | `npm audit --omit=dev --json > npm.json` | Sale con 1 si encuentra algo; el paso no debe cortarse (`\|\| true`), porque decide `auditar` |
| auditar | `uv run python -m infra.ci.auditar --npm npm.json --pip pip.json --avisos avisos.md` | Sale con 1 si algo bloquea y con 2 si un reporte falta, está vacío o es un error de la herramienta (por ejemplo `npm audit` sin red); escribe `avisos.md` solo si hay avisos, para `gh issue create --label aviso-seguridad` |
| antigüedad | `uv run python -m infra.ci.antiguedad --base <ref>` | Lee `ETIQUETAS_PR` (separadas por comas) y `CUERPO_PR` del entorno |

## Cola de trabajos (Tarea 14) · fijado el 02-11-2026

| Pieza | Versión fijada | Publicada | Días al fijar | Nota |
|---|---|---|---|---|
| procrastinate | 3.10.0 | 23-09-2026 | 40 | Corre con Python 3.14.10 (06 RF-ARQ-003.CA5: probado por `test_trabajador_procesa_un_trabajo_con_su_rol`). Su esquema se instala en `procrastinate`, nunca en `public`: `migraciones/datos/procrastinate_3.10.0_esquema.sql`. Si sube la versión, la prueba `test_esquema_procrastinate_de_la_version_fijada` exige una revisión nueva con el esquema de esa versión |
| psycopg-pool | 3.3.3 | 22-09-2026 | 41 | Dependencia de procrastinate (pool asíncrono del conector) |
| croniter | 6.2.4 | 10-07-2026 | 115 | Dependencia de procrastinate (tareas periódicas) |
| asgiref | 3.12.1 | 14-07-2026 | 111 | Dependencia de procrastinate |
| attrs | 26.1.0 | 19-03-2026 | 228 | Dependencia de procrastinate |
| python-dateutil, six | 2.9.0.post0, 1.17.0 | 01-03-2024, 04-12-2024 | más de 700 | Dependencias de croniter |

Las fechas salen de `upload-time` en `uv.lock`; los días son la diferencia de fechas con el 02-11-2026. Ninguna sube el techo de `exclude-newer` vigente cuando se fijó (18-10-2026).

## Flujos de CI (Tarea 21) · fijado el 02-11-2026

Las acciones de terceros se fijan por el SHA del commit de su etiqueta (`git ls-remote`), con la etiqueta en el comentario del flujo; Dependabot (`github-actions`) propone los cambios. Se tomó la versión más nueva con 14 o más días de publicada (fechas de la API de releases de GitHub).

| Pieza | Versión fijada | Publicada | Días al fijar | Nota |
|---|---|---|---|---|
| actions/checkout | v7.0.1 | 20-07-2026 | 105 | `persist-credentials: false` en todos los jobs |
| actions/cache | v6.1.0 | 26-06-2026 | 129 | Caché de `~/.cache/uv`, `~/.npm` y `~/.cache/ms-playwright`, con la llave del archivo de bloqueo |
| actions/setup-python | v7.0.0 | 20-07-2026 | 105 | `python-version-file: .python-version`; la v7.1.0 (22-10-2026) tiene menos de 14 días |
| actions/setup-node | v7.0.0 | 14-07-2026 | 111 | `node-version-file: .nvmrc`; la v7.1.0 (08-10-2026) tiene 25 días, pero no es necesaria |
| actions/upload-artifact | v7.0.2 | 07-10-2026 | 26 | Resultados de los recorridos, 7 días |
| uv (en CI y en Render) | 0.13.6 | 27-10-2026 | 6 | `infra/render/requisitos-uv.txt`, con los SHA256 de los 19 archivos de PyPI; se instala con `pip install --require-hashes`. Cumple los 14 días el 10-11-2026 (decisión 8) |
| postgres (servicio de CI) | 17.11 | 28-10-2026 | 5 | Imagen fijada por digest en `binarios.toml`; en CI se crea con la intercalación `C.UTF-8` propia de PostgreSQL, igual que el clúster local |
| gitleaks (Linux) | 8.30.1 | | | `infra/ci/instalar_gitleaks.sh`: baja el tar.gz de `binarios.toml` y verifica su SHA256 antes de abrirlo |

Campo de Render para apagar el despliegue automático: `autoDeployTrigger: off` (confirmado en la especificación de Blueprint de Render; `autoDeploy` está obsoleto).
