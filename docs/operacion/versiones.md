# Versiones fijadas

Registro de las versiones que usa Abasto, con su fecha de fijación y la regla que las rige (06 RF-ARQ-003). Cada tarea que fija piezas nuevas agrega su sección aquí.

## Regla de los 14 días

- Una dependencia se adopta con 14 o más días corridos de publicada (`dependencia_antiguedad_min_dias_corridos` = 14, 00 §8), salvo un parche de seguridad con la etiqueta `parche-seguridad` que cite el aviso (RF-ARQ-003.CA3). La excepción es por paquete: el cuerpo del PR trae una línea `<paquete> <versión>: <aviso>` (GHSA, CVE o PYSEC) por cada versión joven, y solo esos pares quedan eximidos; cualquier otra versión joven del PR, también una dependencia transitiva, se rechaza (`infra/ci/antiguedad.py`).
- Decisión 8 del plan: la regla rige desde B0. `exclude-newer` de uv vale la fecha de fijación menos 14 días. Fijación del 01-11-2026, entonces `exclude-newer = "2026-10-18T00:00:00Z"` en el `pyproject.toml` de la raíz.
- `uv.lock` deja cada versión exacta (RF-ARQ-003.CA1). Ningún paquete del bloqueo, directo o indirecto, se publicó después del 17-10-2026, salvo los parches de seguridad de la sección "Parches de seguridad", cada uno con su techo propio en `exclude-newer-package`.
- En npm, el `.npmrc` de la raíz fija `before=2026-10-18` (la misma fecha) y `engine-strict=true`, y los `package.json` llevan versiones exactas, sin `^` ni `~`. `before` rige `npm install`, no `npm ci`. `package-lock.json` deja cada versión exacta: los 917 paquetes del bloqueo, directos e indirectos, se publicaron antes del 18-10-2026 (el más nuevo, el 17-10-2026 a las 18:36 UTC).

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
| httpx | 0.28.1 | 06-12-2024 | 695 | Cliente HTTP de las pruebas y de la comprobación del despliegue. No está en la tabla de 06 |
| pyyaml | 6.0.3 | 25-09-2025 | 402 | Lectura de los archivos YAML de configuración (flujos de CI, Dependabot, Render) en las pruebas. No está en la tabla de 06 |

Las demás piezas de la tabla de 06 (FastAPI, SQLAlchemy, Pydantic, Alembic, Procrastinate, psycopg y el resto) las fija la tarea que las usa por primera vez, con la misma regla.

## Node y la web (Tarea 15) · fijado el 01-11-2026

| Pieza | Versión fijada | Publicada | Días al fijar | Nota |
|---|---|---|---|---|
| Node.js | 24.22.2 | 27-10-2026 | 5 | Runtime: `.nvmrc` y `"engines": {"node": "24.x"}` en la raíz. Igual a 06. Por decisión 8 se mantiene el valor de la tabla de 06; cumple los 14 días el 10-11-2026, antes de B1 |
| npm | 11.19.1 | 26-08-2026 | 66 | Viene en el zip de Node. Desde esta versión npm no ejecuta los scripts de instalación de las dependencias sin una aprobación en `allowScripts`: la raíz deniega `esbuild` y `unrs-resolver`, que no los necesitan (traen su binario por dependencias opcionales) |
| next | 16.4.2 | 15-10-2026 | 16 | 06 trae 16.4.3 (23-10-2026, con menos de 14 días): la regla manda sobre el techo. El `proxy.ts` de Next 16 reemplaza a `middleware.ts` y lo reconoce esta versión |
| react, react-dom | 19.3.1 | 14-10-2026 | 17 | Igual a 06 |
| @sentry/nextjs | 11.8.0 | 15-10-2026 | 16 | 06 trae 11.10.0. La serie 11 ya no lee `sendDefaultPii` y recoge cookies, cabeceras, cuerpos y variables locales si no se le dice lo contrario: la web lo apaga con `dataCollection` (`opcionesSentryWeb`) |
| typescript | 7.0.2 | 08-07-2026 | 115 | Igual a 06. Resultado con Next 16.4.2 y typescript-eslint: ver abajo |
| vitest | 5.0.5 | 15-10-2026 | 16 | Igual a 06 |
| jsdom | 30.1.3 | 15-10-2026 | 16 | Ambiente DOM de las pruebas de Vitest. No está en la tabla de 06 |
| eslint | 10.13.0 | 16-10-2026 | 15 | No está en la tabla de 06. Los complementos de eslint-config-next declaran compatibilidad hasta ESLint 9, y npm les resuelve la 9.39.5 (marcada como sin soporte) en la raíz; `eslint .` de la web corre con la 10.13.0, carga la configuración y detecta errores (comprobado con un error a propósito el 01-11-2026) |
| eslint-config-next | 16.4.2 | 15-10-2026 | 16 | Misma versión que `next`. Trae typescript-eslint 8.71.2 (12-10-2026) y los complementos de React |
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

Las fechas salen de `upload-time` en `uv.lock`; los días son la diferencia de fechas con el 01-11-2026. Ninguna sube el techo de `exclude-newer` (18-10-2026).

## API y formato de error (Tarea 10) · fijado el 01-11-2026

| Pieza | Versión fijada | Publicada | Días al fijar | Nota |
|---|---|---|---|---|
| fastapi | 0.143.3 | 16-10-2026 | 16 | `apps/api/pyproject.toml` pide `>=0.143.3`. 06 trae 0.162.0 (23-10-2026, con 9 días): la regla manda sobre el techo |
| starlette | 1.8.0 | 13-10-2026 | 19 | Dependencia de fastapi: el `TestClient`, `HTTPException` y el middleware ASGI de la solicitud. Con httpx instalado, su `TestClient` avisa que httpx quedó en desuso a favor de `httpx2`; el aviso no afecta las pruebas y se silencia con un `filterwarnings` acotado en `pyproject.toml` (no se agrega httpx2) |
| annotated-doc | 0.0.5 | 28-07-2026 | 96 | Dependencia de fastapi |
| opentelemetry-api | 1.45.1 | 06-10-2026 | 26 | Dependencia de fastapi |

Las fechas salen de `upload-time` en `uv.lock`; los días son la diferencia de fechas con el 01-11-2026. Ninguna sube el techo de `exclude-newer` (18-10-2026).

## Aplicación, salud y protección (Tarea 12) · fijado el 02-11-2026

| Pieza | Versión fijada | Publicada | Días al fijar | Nota |
|---|---|---|---|---|
| uvicorn | 0.54.0 | 25-09-2026 | 38 | `apps/api/pyproject.toml` pide `>=0.54.0`. Servidor de `abasto-api` (`abasto_api.principal:iniciar_api`), con `proxy_headers` detrás de Render |
| click | 8.5.0 | 26-08-2026 | 68 | Dependencia de uvicorn |

Las fechas salen de `upload-time` en `uv.lock`; los días son la diferencia de fechas con el 02-11-2026. Ninguna sube el techo de `exclude-newer` (18-10-2026). `h11` (dependencia de uvicorn) ya estaba en el bloqueo por httpx.

## Parches de seguridad (RF-ARQ-003.CA3, decisión 15)

Excepciones explícitas y acotadas a la regla de 14 días: cada una sube un solo paquete a la versión que corrige un aviso, con su techo en `exclude-newer-package` del `pyproject.toml` de la raíz; `exclude-newer` y las demás versiones no se mueven. El PR lleva la etiqueta `parche-seguridad` y la línea `<paquete> <versión>: <aviso>` en su cuerpo (`infra/ci/antiguedad.py`). Lo prueba `apps/api/pruebas/calidad/test_versiones.py`.

| Pieza | Versión fijada | Publicada | Días al fijar | Nota |
|---|---|---|---|---|
| certifi | 2026.10.18 | 18-10-2026 | 15 | Aviso PYSEC-2026-4320 de certifi 2026.7.22, corregido en 2026.10.18. Fijado el 02-11-2026 (revisión final de B0, hallazgos 4 y 5). Es dependencia de producción (llega por sentry-sdk y abasto-api) y dejaba en rojo `pip-audit` del job `seguridad`. Techo `exclude-newer-package` `certifi = "2026-10-19T00:00:00Z"`: entra la 2026.10.18 (16:21 UTC) y no la 2026.10.19 (20-10-2026). Línea del PR: `certifi 2026.10.18: PYSEC-2026-4320` |

## Segunda fijación

Segunda fijación al comenzar B1 (RF-ARQ-003.CA2): cada pieza de la tabla de 06 pasa a la versión más nueva con 14 o más días de publicada a esa fecha, y la lista nueva con su fecha reemplaza a esta. Si B1 fija una versión de `better-auth` distinta de 1.7.10, vuelve a correr `infra/verificaciones/rutas_better_auth.mjs` (decisión 8).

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

Las fechas salen de `upload-time` en `uv.lock`; los días son la diferencia de fechas con el 02-11-2026. Ninguna sube el techo de `exclude-newer` (18-10-2026).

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

## Duración del CI en GitHub (Tarea 24) · medido el 02-11-2026

06 RF-PRU-006.CA4 pide que el pipeline completo tarde ≤ 20 min p95. Duración de la corrida, de `gh run view <id> --json createdAt,updatedAt,jobs`; los minutos cobrados (cada job redondeado al minuto) y la proyección del mes están en `docs/operacion/costos.md`.

| Corrida | Evento | Duración | Job más lento | Minutos cobrados |
|---|---|---|---|---|
| [41537989034](https://github.com/platoniaaa/abasto/actions/runs/41537989034) | `push` a `main` (primer empuje, `principal.yml`) | 4 min 12 s | `recorridos`, 3 min 42 s | 22 |
| [41538238073](https://github.com/platoniaaa/abasto/actions/runs/41538238073) | `pull_request` (Dependabot, `verificaciones.yml`) | 4 min 15 s | `recorridos`, 2 min 39 s | 18 |
| [41545260829](https://github.com/platoniaaa/abasto/actions/runs/41545260829) | `pull_request` (PR #6 de la Tarea 24, `verificaciones.yml`, 9 en verde) | 2 min 50 s | `recorridos`, 2 min 46 s | 17 |
| [41541518742](https://github.com/platoniaaa/abasto/actions/runs/41541518742) | `workflow_dispatch` (`verificar_edge.yml`, V-PW-EDGE) | 2 min 12 s | `verificar_edge`, unos 2 min 5 s según su registro (la API no informa el fin del job) | 3 |

La corrida más lenta tarda unos 4 min con la caché vacía y menos de 3 min con caché, muy por debajo de los 20 min de CA4. El p95 se recalcula con más corridas en la Tarea 25.
