# B0 · Cimientos Implementation Plan

**Versión 1 · aprobada por el fundador el 01-11-2026.** Ninguna tarea, ni siquiera la Tarea 0, empieza antes de que esa fecha quede escrita aquí y en `docs/plan/README.md` (08 RF-MET-001.CA2). Desde la Tarea 1, el plan vive en `docs/plan/2026-11-01-b0-cimientos.md` (RF-MET-001.CA1).

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dejar listo el monorepo de Abasto con su base Postgres 17 reproducible (roles, esquemas, dominios y datos de referencia), la batería de aislamiento, el esqueleto de la API, del trabajador y de la web, las 9 verificaciones de CI y la publicación solo en pruebas a costo base 0 USD, más el informe de las verificaciones técnicas de arranque.

**Architecture:** Un monorepo con un workspace de uv (`apps/api` con `abasto_api`, `packages/engine` con `abasto_motor`) y workspaces de npm (`apps/web`, `pruebas_e2e`). En local, cada worktree levanta su propio PostgreSQL 17 portátil con un comando, y en CI los runners Linux usan `postgres:17.N`. En pruebas (versión 1, C2), un solo servicio web gratis de Render en Virginia corre la API FastAPI y, dentro del mismo proceso, el trabajador Procrastinate, cada uno con su rol y su pool hacia Supabase Free (`us-east-1`, pooler en modo sesión). La web Next.js corre en Vercel Hobby (`iad1`). La unión a `main` pasa por un script con `gh`, y la publicación espera las 9 verificaciones en verde.

**Tech Stack:** Python 3.14.10 con uv 0.13.6, FastAPI, SQLAlchemy 2 (async) con psycopg 3, Pydantic v2 y pydantic-settings, Alembic, Procrastinate, sentry-sdk, tzdata, pytest e hypothesis, ruff, mypy y pip-audit. Node 24.22.2 con npm 11, Next.js 16 (App Router), React 19.3.1, TypeScript 7.0.2 (6.0.3 como respaldo), ESLint, Vitest, Playwright, openapi-typescript y @sentry/nextjs. PostgreSQL 17 (zip de EDB en local, `postgres:17.N` en CI, Supabase Free en pruebas). GitHub Actions, Dependabot, gitleaks, Render (plan gratis) y Vercel Hobby. Cada versión es la más nueva con 14 días o más de publicada, y la tabla de 06 RF-ARQ-003 es el techo.

**Spec:** `docs/superpowers/specs/2026-10-31-abasto-requerimientos-design.md` (su sección "Cambios del fundador del 01-11-2026", C1 a C6, manda sobre los capítulos); `docs/requerimientos/00-convenciones-y-glosario.md` (§3.1, §5, §6, §7.2, §8); `docs/requerimientos/06-arquitectura-seguridad-y-rnf.md`; `docs/requerimientos/07-modelo-de-datos-y-api.md`; `docs/requerimientos/08-etapas-y-construccion.md` (§3.2, fila B0 y verificaciones de arranque; §3.5 y §3.6). La investigación de planes gratis del 01-11-2026 (temas supabase, hosting y resto) está en `C:\Users\ignac\AppData\Local\Temp\claude\C--Users-ignac-AppData-Local-Claude-Data-claude-pzs8sxrjxfjjc-scratch-workspaces-f5512c9a-d2f7-4ee8-8220-b5ba45397ce7-7940e492-48e6-478c-a21b-190002273cef-scratch-2026-10-31-6dbfe9\94a42afa-094a-437f-8141-1776a63efee4\scratchpad\planes-gratis.json`.

## Global Constraints

- Idioma: todo en español de Chile. Los identificadores siguen 00 §3.1: en Python, snake_case en español para módulos, funciones y variables, y PascalCase en español para las clases; solo ASCII, sin tildes ni ñ (`dueno`, `anio`); `empresa_id` y "nunca `tenant_id`".
- Nombres en la base: booleanos con `es_`, `tiene_` o `permite_`; fechas `fecha_<hecho>` e instantes `<hecho>_en`. "Prohibido `_dias` solo": se usa `_dias_habiles` o `_dias_corridos`.
- Rutas de la API: `/api/v1/<recurso_en_plural>` en snake_case, con las acciones como `POST` de subrecurso en infinitivo. La empresa nunca va en la ruta ni en el cuerpo. Las rutas de páginas web van en kebab-case.
- Esquemas, exactos: `abasto`, `app`, `better_auth` y `procrastinate`. Roles, exactos: `abasto_owner`, `abasto_migraciones`, `abasto_puerta`, `abasto_api`, `abasto_worker`, `abasto_auth` y `abasto_respaldo`. "Ya no se usan los nombres `autenticacion`, `cola` ni `abasto_app`".
- Ningún número suelto: todo umbral nuevo lleva su clave en 00 §8 (08 RF-ETP-020.CA6; 00 §0, regla 3).
- Ejecución: Python 3.14 (`3.14.10`) y Node 24 (`24.22.2`). Una dependencia se adopta con ≥ `dependencia_antiguedad_min_dias_corridos` (14) días de publicada, salvo un PR con la etiqueta `parche-seguridad` que cite el aviso.
- Regiones: Supabase `us-east-1`, Vercel `iad1` y Render `Virginia` (06 RF-ARQ-004.CA1). No se despliega en otra región sin la aprobación del fundador (CA5).
- Datos: solo sintéticos (C1). Los correos usan `@abasto.test` y los productos se nombran como "Producto 0001 · Tornillo 6 mm". "Nada del prototipo salvo su conocimiento" (00 §0, regla 9).
- Secretos: nunca en el repositorio, los registros, el monitoreo ni el chat. Los agentes no crean cuentas, no aceptan términos y no escriben contraseñas (08 RF-MET-020.CA3). El fundador escribe cada valor directamente en el panel del servicio, en `gh secret set` desde su propia terminal o en su gestor de contraseñas.
- Equipo del fundador (Windows 11 con Claude como MSIX): no se usan instaladores MSI ni EXE, ni `npm install -g`, ni `uv tool`. Los binarios son zips oficiales con su SHA256 y se descomprimen en `%LOCALAPPDATA%\Programs\abasto\`; cada descarga va a una carpeta nueva y vacía en `~\.cache\abasto-descargas\`. Los comandos del plan son de Git Bash, salvo los marcados (PowerShell). Claude desktop no ve una variable de entorno de usuario nueva hasta que se cierra y se vuelve a abrir.
- `npx` va siempre con `--no-install`: sin TTY, `npx` instala sin preguntar la última versión publicada, fuera del lockfile y de la regla de 14 días.
- En Windows, todo bucle asyncio que use psycopg en modo async es un `asyncio.SelectorEventLoop` (`fabrica_de_bucle`, Tarea 9): psycopg no funciona con el `ProactorEventLoop` que Windows usa por defecto.
- `.env` nunca se lee desde `Configuracion`: las pruebas lo cargan con `os.environ.setdefault` desde `infra/pruebas_comunes.py` (plugin del `conftest.py` raíz), y los procesos locales se arrancan con `uv run --env-file .env ...` (Render no tiene `.env`).
- Costo: 0 USD al mes (C2). Todo pago se hace solo con la aprobación del fundador anotada en `docs/operacion/costos.md`.
- C3: sin 2FA de Abasto. C5: nada llama a Claude; local y CI usan solo respuestas grabadas (06 RF-ARQ-011.CA4).
- Formatos de la API: fechas ISO `2026-10-31`; instantes con el desfase de America/Santiago (`2026-10-31T14:05:00-03:00`); cantidades y montos como números JSON con hasta 4 decimales, nunca como texto.
- Textos al usuario: tuteo, español de Chile y sin jerga (00 §3.7). Error en pantalla: "Algo falló de nuestro lado. Código de referencia: {solicitud_id}."
- Pruebas: cada CA tiene al menos una prueba que lo nombra (08 RF-ETP-020.CA1). En pytest se marca con `@pytest.mark.criterio("RF-XXX-NNN.CAn", ...)`; en Vitest y Playwright, el título empieza con el ID. Se usa TDD: la prueba se ve fallar antes de escribir el código.
- Método: cada tarea tiene su worktree y su rama `b0/tNN-<slug>`, creados desde `main` (08 RF-MET-003), y el agente que le asigna la tabla de Fases. Nadie usa `--no-verify` ni empuja a `main`. La revisión independiente la hace otra sesión, sin acceso a la conversación del autor (RF-MET-004.CA1). Hasta la Tarea 24, una tarea se une a `main` local con `git merge --ff-only` solo después de esa revisión y, sobre la rama al día con `main`, con esto en verde (D13): `uv run pytest` completo (incluidas las pruebas `objetos_rotos`), `uv run ruff format --check .`, `uv run ruff check .` y `uv run mypy`; desde la Tarea 15, además `npm run prueba -w apps/web`, `npm run lint -w apps/web` y `npm run tipos -w apps/web`; desde la Tarea 21, `uv run python -m infra.ci.verificar_local` en lugar de la lista. Desde la Tarea 24, se une solo con `uv run python -m infra.ci.unir <pr>`.
- Cambios a capítulos: se hacen en la tarea que toca el requisito y citan el cambio del maestro (C1 a C6) o la desviación (D1 a D14) que los motiva.
- Alcance: una tarea que cumple un CA de un ID de otro bloque lo dice como "Adelanta (ID de Bn; se cierra allá)". Ese ID se cierra en su bloque dueño (08 RF-ETP-010.CA1).
- Commits: el mensaje sigue el formato `tipo(ámbito): resumen en español` y termina con la línea de atribución que indique la sesión que crea el commit.

## Review Focus

- **Base inalcanzable al arrancar** (Supabase Free pausado tras 7 días, pooler frío o red caída): la API arranca igual; `GET /api/v1/salud` responde 200 sin consultar la base; `GET /api/v1/salud/lista` responde 503 `SERVICIO_NO_DISPONIBLE` con `detalle.servicio = "base"` y `Retry-After`; la comprobación se reintenta sola cada `api_reintento_despues_segundos`. El proceso solo termina si la comprobación corre y falla: rol distinto, rol con bypass o rol dueño de tablas. Prueba en la Tarea 12 (`test_base_inalcanzable_no_bota_la_api`).
- **Arranque en frío de Render** (unos 60 s tras 15 min sin tráfico): la comprobación posterior al despliegue tolera respuestas 502, 503 y tiempos agotados tempranos. Vuelve atrás solo si en 300 s no ve la versión nueva en `/api/v1/salud` o un 200 en `/api/v1/salud/lista`. Prueba en la Tarea 22 (`test_arranque_en_frio_no_dispara_vuelta_atras`).
- **Instantes en invierno de Chile y entradas con otro desfase**: la salida usa `-04:00` en invierno y `-03:00` en verano; se acepta una entrada con `Z` o con cualquier desfase, y se rechaza una sin desfase con 422 `VALIDACION` y `FORMATO_INVALIDO`. Prueba en la Tarea 11 (`test_instantes_con_desfase_de_santiago`).
- **Peticiones que FastAPI contesta por su cuenta** (ruta inexistente, método no permitido, JSON mal formado, cuerpo de más de 1 MB sin `Content-Length`): siempre responden en el formato único (404 `NO_ENCONTRADO`, 422 `VALIDACION`, 413 `ARCHIVO_DEMASIADO_GRANDE`), nunca con `{"detail": ...}` ni con 405. Pruebas en la Tarea 10 (`test_respuestas_por_defecto_usan_el_formato_unico`) y en la Tarea 12 (`test_cuerpo_sin_largo_mayor_a_1_mb`).
- **Ambiente local repetido o interrumpido en Windows**: `levantar` dos veces seguidas, después de un reinicio con `postmaster.pid` huérfano o en dos worktrees a la vez reusa el clúster sin borrar datos, y cada worktree tiene su propio puerto libre. Pruebas en la Tarea 2 (`test_levantar_dos_veces_reusa_el_cluster`, `test_levantar_tras_pid_huerfano`, `test_dos_worktrees_puertos_distintos`).
- **Código anterior con la base adelantada** (durante un despliegue y en la vuelta atrás sin bajar migraciones): una revisión que el código no conoce se trata como adelantada y la API queda lista; solo una revisión conocida y anterior a la cabeza da 503 `base atrasada`. Prueba en la Tarea 12 (`test_lista_con_base_adelantada`) y ensayo en la Tarea 27, Step 4.

## Desviaciones de la versión 1

| # | Qué dice el requisito | Qué hace el plan | Por qué | Cuándo se vuelve a lo escrito |
|---|---|---|---|---|
| D1 | 06 RF-ARQ-011, fila Local: "Postgres 17 en Docker"; CA3: "`docker compose up`". El árbol de RF-ARQ-002 incluye "docker compose local" | En local, PostgreSQL 17 desde un zip verificado y un clúster por worktree con `uv run python -m infra.local.levantar`. En CI se usa `postgres:17.N`, que cumple el texto. El almacenamiento local (B3) y el buzón local (B1: una carpeta de archivos; D16 del plan de B1 y Tarea 7a) llegan con su bloque. La corrección de 06 va en la Tarea 2 | El equipo no tiene Docker, y los instaladores MSI y EXE se cuelgan esperando UAC | Cuando el fundador instale Docker, si lo decide |
| D2 | 06 RF-ARQ-001.CA1 ("cada una con su propio servicio") y la fila Trabajador ("Render, servicio de fondo"); RF-ARQ-012.CA2 (orden API → trabajador → web) | La API y el trabajador corren en un solo servicio web gratis, con el trabajador en el lifespan de FastAPI. Cada uno conserva su rol, su pool y su cadena de conexión, y el trabajador mantiene un punto de entrada propio para local. El orden queda migraciones → servicio de Render → web. Las correcciones van en la Tarea 14 | C2: Render gratis no tiene trabajadores de fondo, y sus 750 h al mes alcanzan para un solo servicio | B10 |
| D3 | 08 RF-MET-020.CA1 y §3.6 ("Organización en GitHub"); 06 RF-PRU-006.CA7 (organización con Team) | El repositorio es privado, en la cuenta personal del fundador, con GitHub Free. Las correcciones van en la Tarea 24 | C2 y C6, y Vercel Hobby no se conecta a repositorios de una organización | B10: se transfiere a una organización con Team y Vercel pasa a Pro |
| D4 | 06 RF-PRU-006.CA1 a CA3 (reglas de rama obligatorias, sin empujes directos); 08 RF-MET-005.CA1; demo: "queda bloqueado" | Se usan ganchos locales, un único camino de unión (`infra/ci/unir.py`, que exige la rama al día según la API de comparación y un comentario de revisión que nombra la cabeza actual del PR con `Cabeza: <sha>`, además de la etiqueta), el comentario de revisión con una línea propia `Cabeza: <sha>`, igual al `headRefOid` del PR (el sha completo o un prefijo de 7 o más caracteres), porque la hora de un commit la fija quien lo hace, la publicación condicionada a las 9 verificaciones del mismo árbol y la detección de empujes directos o forzados, que abre un aviso y deja `principal.yml` en rojo sin publicar. La demo muestra que no se une ni se publica. Se cumple por disciplina, no por el sistema | C2: GitHub Free con repositorio privado no aplica reglas de rama ni rulesets | B10 (Team). Antes, si el fundador aprueba GitHub Pro (unos 4 USD al mes, sin verificar) o un repositorio público |
| D5 | 06 RF-SEG-014.CA1 y CA3 ("ambientes de GitHub"; una rama no accede a secretos); RF-SEG-002.CA4 | Los secretos de despliegue a pruebas son secretos del repositorio. GitHub se los entrega a cualquier flujo que dispare un `push` en cualquier rama, con el archivo de flujo de esa rama. Para acotarlo: solo `principal.yml` los cita, ningún flujo se dispara con `push` fuera de `main`, nunca se usa `pull_request_target` (lo prueba `test_flujos.py`), y el gancho `pre-push` rechaza empujar una rama que agregue o cambie un flujo con `push` en otra rama. Hay un segundo vector: un flujo que cambia en una rama de este mismo repositorio y se dispara con `pull_request` recibe los secretos del repositorio y usa el archivo de flujo de la rama. Por eso, fuera de `principal.yml`, ningún flujo puede citar secretos salvo `HASHES_PROHIBIDOS` (y `GITHUB_TOKEN`, que emite GitHub por ejecución): lo rechaza el gancho de la Tarea 20 y lo prueba `test_flujos.py` de la Tarea 21. El riesgo que queda (un agente que se salte el gancho) se acepta por escrito en `docs/operacion/secretos.md` | C2: los ambientes y sus secretos exigen Pro, Team o Enterprise en un repositorio privado. Solo hay datos sintéticos (C1) | B10: ambientes `pruebas` y `produccion` |
| D6 | Lo que cita producción: 06 RF-ARQ-012.CA4 y CA7, RF-ARQ-003.CA4, RF-PRU-008.CA3, RNF-BD-001.CA3 y RF-SEG-008.CA1; 07 RF-BD-028.CA2, CA5 y CA7 | Se aplica a pruebas o queda inactivo: los plazos de corrección valen para `main` y pruebas; la compatibilidad se prueba contra `origin/main` mientras no haya una etiqueta `v*`; la vuelta atrás va al último commit desplegado en verde; la comprobación de esquema corre contra pruebas en cada despliegue | C2 y C4: no hay producción hasta B10 | B10 |
| D7 | 06 RF-ARQ-011, fila Pruebas ("Micro", G1 y P15); RF-ARQ-001, fila Base ("Supabase Pro"); RF-ARQ-006.CA1 (IPv4 dedicada); RF-SEG-008.CA6 (revisión mensual del registro) | Supabase Free en `us-east-1`, siempre por el pooler en modo sesión (5432). P15 se usa solo en local. El registro de pgaudit dura 1 día, así que la revisión mensual se anota como imposible en Free. Antes de migrar pruebas se hace un volcado, porque Free no tiene respaldos | C2 y C4 | B10 |
| D8 | 06 RF-PRU-006, fila `construccion`: "imagen de la API y el trabajador" | `construccion` corre `next build`, `uv sync --frozen --no-dev` y la carga de los dos puntos de entrada | C2: Render gratis usa el runtime nativo de Python, y no hay imagen que construir | B10, si el servicio pagado usa una imagen |
| D9 | 06 RF-ARQ-011, fila Pruebas: clave de Claude con `ia_limite_gasto_pruebas_usd` (60) | Nada en B0 llama a Claude. Una prueba de `calidad` limita `anthropic` a `abasto_api/adaptadores/claude/` | C5: el pago de la IA está pendiente (pregunta 73) | Cuando se resuelva la pregunta 73 (B3 o B7) |
| D10 | 06 RF-OPS-003.CA5 (un monitor por tarea periódica y por el cron de respaldo) | B0 no tiene tareas periódicas. El único monitor cron de Sentry Developer se reserva para el trabajador. El monitor externo es de B10 (RF-OPS-005) | C2 | B3, con la primera tarea periódica; el monitor del cron de respaldo, en B10 |
| D11 | 06 RNF-SEG-001.CA1 ("entre piezas") y RF-ARQ-006.CA4 (`verify-full`) | En local y en CI, la conexión a `localhost` va sin TLS. En pruebas, `Configuracion` exige `sslmode=verify-full` con el certificado raíz de Supabase | Equipo y CI | Rige completo en pruebas desde la Tarea 25 |
| D12 | 06 RNF-ARQ-001.CA1 (Safari y Edge reales) | En CI se usan WebKit y Chromium de Playwright. Antes de B10 se revisa a mano en un Safari real, si el fundador tiene un equipo Apple | No hay macOS, y sus minutos cuestan unas 10 veces los de Linux | B10 |
| D13 | 08 RF-MET-020.CA1: B0 no empieza sin correo exclusivo, gestor con 2FA y organización de GitHub. Sin GitHub tampoco se cumplen por el pipeline 08 RF-ETP-020.CA3, RF-MET-005.CA1 a CA3 ni 06 RF-PRU-006.CA1 y CA2 | Las Tareas 0 a 23 (Fase A) corren en el equipo sin cuentas, y las cuentas base se piden antes de la Tarea 24. En la Fase A, cada unión exige en local la lista de verificaciones de las Global Constraints sobre la rama al día con `main` | Lo pidió el fundador el 01-11-2026 ("empieces a programar la app"). Tiene que confirmarlo él, y 08 debe anotarlo en la Tarea 24 | Desde la Tarea 24 |
| D14 | 08 §3.2 asigna a B0 los IDs completos | Los CA de la tabla siguiente se cierran en otro bloque. La Tarea 28 corrige la fila B0 de 08 §3.2 con esta lista | C1 a C5 o la decisión que cita cada fila; aprueba el editor jefe (RF-ETP-010.CA1) | El bloque de cada fila |

**CA de IDs de B0 que se cierran en otro bloque (D14).** La prueba `test_cada_criterio_de_b0_tiene_prueba_o_paso` (Tarea 28) lee esta tabla.

| CA | Motivo | Bloque |
|---|---|---|
| RF-ARQ-001.CA1 (cada pieza con su propio servicio) | D2, C2 | B10 |
| RF-ARQ-001.CA2 (subida y descarga directas al almacenamiento) | El almacenamiento llega con las cargas | B3 |
| RF-ARQ-001.CA4 (trabajos encolados por la API) | La primera ruta que encola es de RF-API-018 | B3 |
| RF-ARQ-001.CA5 (claves de Claude, del almacenamiento y del correo) | Cada pieza llega con su bloque; Claude, C5 y D9 | B1 (correo de la web), B3 (almacenamiento), B7 (Claude) |
| RF-ARQ-003.CA2 (segunda fijación de versiones) | Decisión 8 | B1 |
| RF-ARQ-003.CA4 (plazos de corrección en producción) | D6, C4; en B0 los vigilan las alertas y `aviso-seguridad` | B10 |
| RF-ARQ-006.CA2 (la web por el puerto 6543 con `abasto_auth`) | La web no se conecta a la base hasta Better Auth | B1 |
| RF-ARQ-006.CA5 (`motor_lectura_timeout_minutos` en la lectura del motor) | La lectura del motor es de B4; la parte de la API y los pools se cumple en B0 | B4 |
| RF-API-003.CA6 (errores por fila de una carga) | Las cargas son de B3 | B3 |
| RF-BD-001.CA6 (unicidad parcial de códigos con `empresa_id`) | B0 no tiene tablas con códigos del cliente | B3 |
| RF-BD-003.CA7 (tablas que solo escribe `abasto_worker`) | Esas tablas son del motor | B4 |
| RF-BD-027.CA8 (DDL de Better Auth) | Better Auth llega en B1; Procrastinate se cumple en B0 | B1 |
| RF-BD-028.CA3 (auditar las migraciones de datos) | Decisión 16 | B1 |
| RF-OPS-003.CA5 (monitor por tarea periódica y del cron de respaldo) | D10, C2 | B3 y B10 |
| RF-PRU-001.CA1 (texto de las políticas) y CA5 (lista exacta de SECURITY DEFINER) | Decisión 6 | B1 |
| RF-PRU-008.CA4 (5 min sobre P15) | C4: P15 es de RF-PRU-005 y se mide en local | B4 |
| RF-PRU-010.CA3 (respuestas grabadas con datos sintéticos) | D9, C5: no hay adaptador de Claude | B7 |
| RF-SEG-008.CA6 (revisión mensual del registro) | D7: Free guarda el registro 1 día | B10 |
| RF-SEG-018.CA2 (`Origin` y origen confiable de Better Auth) | B0 no tiene acciones que cambien datos | B1 |
| RF-SEG-018.CA3 (CORS del contenedor de archivos) | El contenedor llega con las cargas; la API sin CORS se cumple en B0 | B3 |
| RNF-SEG-001.CA4 (sin secretos en claro en la base) | En B0 la base no guarda secretos | B1 |

La fila `abasto_api` de 06 RF-SEG-002 ("uso de `procrastinate` para encolar") tampoco se da en B0: ninguna ruta encola. Llega en B3 con su prueba, y es un adelanto de RF-SEG-002 (B1), no un CA de B0.

## Decisiones del plan donde la especificación calla o se contradice

Cada decisión indica quién la aprueba. Si el dueño rechaza una, se corrige la tarea antes de unirla.

1. Las rutas de 06 RF-ARQ-002 mandan sobre las de 07: los modelos van en `apps/api/src/abasto_api/modelos/`, el catálogo en `apps/api/pruebas/catalogo/campos_requeridos.txt`, los datos de prueba en `apps/api/pruebas/datos/` y los runbooks en `docs/runbooks/`. 07 se corrige en la Tarea 7. Aprueba 07.
2. B0 crea y siembra `plan`, `configuracion_plataforma`, `feriado` y `transicion_permitida` (de RF-BD-010, RF-BD-011 y RF-BD-019) solo con políticas de lectura; la escritura en contexto de plataforma llega con RF-BD-006, en B1. B0 crea también las funciones de lectura de contexto de RF-BD-004 y `app.marcar_actualizacion`. La FK `creado_por → usuario` la agrega B1. RF-BD-029.CA2 (crear una empresa) pasa a B1, junto con RF-API-008. B0 adelanta, porque sus cimientos los necesitan, estos CA de otros bloques, que se cierran allá: 06 RF-SEG-002.CA1 a CA6 (roles y catálogo, B1), RF-SEG-003.CA2 y CA4 (campos de contexto rechazados y regla de sesiones, B1), RF-PRU-003.CA7 (aislamiento sin saltos, B1), RF-SEG-025.CA3 (inventario de datos personales, B2) y 07 RF-API-018.CA2 (argumentos de trabajo, B3). Aprueba el editor jefe (RF-ETP-010.CA1).
3. `GET /api/v1/salud` y `GET /api/v1/salud/lista` van en B0, porque las usan RF-ARQ-012.CA5, RF-BD-027.CA5 y la demo: adelantan 07 RF-API-008 (B1) y 06 RF-OPS-005.CA1 y CA2 (B10), que se cierran allá. También se adelanta RF-PRU-004.CA3 (artefactos de los recorridos, B10). `/api/v1/salud/trabajador` y el monitor externo quedan en B10. Aprueba el editor jefe.
4. `transicion_permitida` es la séptima excepción a `id uuid` de RF-BD-001.CA2, por su PK de 07 §3.4.8. Se siembra sin `canal`, porque RF-BD-002 lo cita pero la tabla no lo tiene. Aprueba 07.
5. RF-PRU-001.CA3 ("tiene valor por defecto") se interpreta como "un valor por defecto distinto de `app.empresa_actual()`", que es lo que exigen 06 RF-SEG-001.CA2 y el bloque [T]. Aprueba 06.
6. Para las funciones SECURITY DEFINER, B0 comprueba que no haya ninguna fuera de 07 §3.3.4; la igualdad exacta (RF-PRU-001.CA5, RF-BD-007.CA1) se exige desde B1. La comparación del texto de las políticas (RF-PRU-001.CA1) también rige desde B1, con RF-BD-005.
7. `campos_requeridos.txt` crece por bloque: cada revisión que crea una tabla agrega sus campos de 00 §5 y de la §5 del capítulo dueño. Aprueba 07.
8. La regla de 14 días rige desde B0: `exclude-newer` de uv y `before` de npm valen la fecha de fijación menos 14 días. Los runtimes quedan en Python 3.14.10, Node 24.22.2 y uv 0.13.6, de la tabla; tienen menos de 14 días hoy, pero los cumplen el 08-11 y el 10-11, antes de B1. Todo se vuelve a fijar al comenzar B1 (RF-ARQ-003.CA2). Si B1 fija una versión de `better-auth` distinta de 1.7.10, vuelve a correr `infra/verificaciones/rutas_better_auth.mjs` con esa versión antes de la tarea de RF-SEG-033. Aprueba 06.
9. Hay tres claves nuevas [PROPUESTA] en 00 §8.6, que necesitan la aprobación del fundador antes de unir su tarea: `migracion_lock_timeout_segundos` = 5, porque 07 RF-BD-028.CA4 cita un "valor de 06" que no existe; `api_reintento_despues_segundos` = 30, que sirve para `Retry-After`, para reintentar las comprobaciones de arranque y como intervalo de la comprobación de despliegue; y `ci_minutos_mes_max` = 2000 (minutos Linux de GitHub Free en un repositorio privado, investigación del 01-11-2026), que la Tarea 24 compara con la proyección mensual. El fundador aprobó `migracion_lock_timeout_segundos` el 01-11-2026; `api_reintento_despues_segundos` queda como valor provisional aprobado por el controlador el 02-11-2026, y el fundador la confirma al cerrar la fase A; `ci_minutos_mes_max` sigue [PROPUESTA] hasta la Tarea 24.
10. `abasto_migraciones` también es miembro de `abasto_puerta`, porque sin eso no puede dejar las funciones de puerta con ese dueño. Aprueban 06 y 07.
11. `abasto.alembic_version` tiene RLS forzada, una política para `abasto_owner` y lectura para `abasto_api` y `abasto_worker`, y figura en `infra/sql/tablas_plataforma.txt`.
12. Nombres que la especificación no fija y que el plan decide: la cabecera `X-Abasto-Solicitud`; los puntos de entrada `abasto-api` y `abasto-trabajador`; el interruptor `TRABAJADOR_EN_PROCESO`; los valores de `pieza` (`api`, `trabajador`, `web`), de `nivel` (`debug`, `info`, `aviso`, `error`) y de `resultado` (`ok`, `rechazado`, `error`); el `estado` de las rutas de salud (`ok`, `lista`); las etiquetas `revision-aprobada`, `main-en-rojo`, `despliegue-fallido`, `empuje-directo` y `aviso-seguridad`; el informe en `docs/operacion/verificaciones-arranque.md`; las variables de `.env.example` (Tarea 2: `ABASTO_*`, `BD_*`, `BD_CLAVE_<ROL>`, `BD_<PIEZA>_URL`, `ABASTO_PG_BIN`, `ABASTO_GITLEAKS`, `PLAYWRIGHT_BROWSERS_PATH`, `TRABAJADOR_EN_PROCESO`, `SENTRY_DSN_API`, `NEXT_PUBLIC_SENTRY_DSN` y `HASHES_PROHIBIDOS`); el secreto `CURSOR_CLAVE_HMAC` (firma del cursor de 07 RF-API-004.CA4, mínimo 32 caracteres, que la Tarea 8 agrega a 06 RF-SEG-014); los secretos de GitHub `BD_MIGRACIONES_PRUEBAS_URL`, `BD_RESPALDO_PRUEBAS_URL`, `RENDER_GANCHO_PRUEBAS`, `VERCEL_TOKEN` y `HASHES_PROHIBIDOS`; y las variables de repositorio `API_PRUEBAS_URL`, `WEB_PRUEBAS_URL`, `VERCEL_ORG_ID`, `VERCEL_PROJECT_ID` y `DESPLIEGUE_PRUEBAS_ACTIVO`.
13. Un cuerpo de más de 1 MB responde 413 `ARCHIVO_DEMASIADO_GRANDE` con `detalle.maximo_mb = 1`. Una ruta o un método inexistentes responden 404 `NO_ENCONTRADO`, porque el catálogo no tiene un código para 405.
14. El contrato OpenAPI se comprueba en `calidad` (CA1 y CA2) y en `web` (CA3), con un comparador propio, sin una herramienta nueva. En B0, `recorridos` corre solo la prueba mínima, porque RF-PRU-004 es de B10.
15. pip-audit no informa la gravedad: toda vulnerabilidad de Python con corrección bloquea, y una sin corrección deja un aviso (RF-PRU-009.CA2 y CA3).
16. RF-BD-028.CA3 (auditar las migraciones de datos) rige desde B1, cuando existe `auditoria`. Aprueba 07.
17. Los códigos de 2FA quedan fuera del catálogo hasta B10 (C3): `SEGUNDO_FACTOR_REQUERIDO` y `CODIGO_2FA_INVALIDO`. `REAUTENTICACION_REQUERIDA` se mantiene con el sentido de C3.
18. Las claves concretas `tasa_*` de 06 RF-SEG-017 se siembran en B0 (CA4 de RF-SEG-017: los límites se leen de `configuracion_plataforma`). La fila `tasa_*` de 00 §8.6 es un patrón, así que `claves_p_de_00` no la devuelve; `claves_tasa_de_06` lee las claves y los límites por defecto de la tabla de 06 y `test_configuracion_con_todas_las_claves_p` exige que estén sembradas (13 claves, con `tasa_correos_oc_nueva_por_dia` de 00 §8.4). Las filas "(regla de Better Auth)" no son configuración de plataforma. Aprueba 06.

## Decisiones que esperan al fundador

- La aprobación de este plan, con fecha, antes de la Tarea 0 (RF-MET-001.CA2).
- D4: la unión sin imposición técnica (0 USD), GitHub Pro (unos 4 USD al mes) o un repositorio público. El plan sigue con la primera mientras él no decida otra cosa.
- D5: aceptar por escrito el riesgo de los secretos de repositorio, o pagar GitHub Pro.
- D13: confirmar que la Fase A empieza sin las cuentas base.
- Decisión 9: confirmar `api_reintento_despues_segundos` (30, provisional) al cerrar la fase A y fijar `ci_minutos_mes_max` (2000). `migracion_lock_timeout_segundos` (5) ya la aprobó el 01-11-2026.
- Si la proyección de minutos de CI de la Tarea 24 supera `ci_minutos_mes_max`: repositorio público o GitHub Pro, antes de B1.
- La fuente oficial de los feriados de Chile (02 RF-DAT-021.CA3), que necesita la Tarea 4.
- El nombre de la empresa ficticia del prototipo y sus marcas: él mismo calcula su huella en su terminal (Tarea 17).
- Instalar el redistribuible de Visual C++ si el zip de PostgreSQL no trae sus DLL (Tarea 0), y aprobar que los navegadores de Playwright se bajen sin suma publicada (Tarea 18).
- Las decisiones 1 a 7, 10 y 16 y la tabla D14, que pasan por el editor jefe y los dueños de 06, 07 y 08.

## Fases

- **Fase A, en el equipo y sin cuentas.** Tareas 0 a 23. Una tarea empieza solo cuando todas las de su columna "Depende de" están unidas a `main`. Cada agente toma, de las suyas, la primera cuyas dependencias ya estén unidas, y dos tareas que tocan el mismo archivo nunca corren a la vez (08 RF-MET-003.CA3).
- **Fase B, con las cuentas del fundador.** Tareas 24 a 28, en orden y con el agente A1. Cada una empieza con "Requiere del fundador:".

| Tarea | Depende de | Agente |
|---|---|---|
| 0 | aprobación del plan | A1 |
| 1 | 0 | A1 |
| 2 | 1 | A1 |
| 3 | 2 | A1 |
| 4 | 3 | A1 |
| 5 | 4 | A2 |
| 6 | 5 | A2 |
| 7 | 4 | A3 |
| 8 | 2, 3, 4 | A1 |
| 9 | 4, 8 | A1 |
| 10 | 9 | A1 |
| 11 | 10 | A1 |
| 12 | 11 | A1 |
| 13 | 12 | A1 |
| 14 | 13 | A1 |
| 15 | 1 | A2 |
| 16 | 12, 15 | A2 |
| 17 | 3 | A3 |
| 18 | 16 | A2 |
| 19 | 4, 8 | A3 |
| 20 | 2 | A3 |
| 21 | 14, 16, 17, 18, 19, 20 | A3 |
| 22 | 21 | A3 |
| 23 | 14, 15, 18 | A2 |
| 24 a 28 | 0 a 23 | A1 |

---

### Task 0: Preparar el equipo

**Files:**
- Create: `infra/local/binarios.toml`
- Test: verificaciones por comando (esta tarea no escribe código)

**Interfaces:**
- Consumes: —
- Produces: `infra/local/binarios.toml` con las tablas `[postgres.windows]` (`version`, `url`, `sha256`, `firma`, `requiere_vcredist`, `destino`), `[postgres.ci]` (`imagen = "postgres:17.N@sha256:<digest>"`), `[gitleaks.windows]` y `[gitleaks.linux]` (`version`, `url`, `sha256`, `destino`) y `[playwright]` (`navegadores_sin_suma = true`, con la fecha de la aprobación del fundador). Además: Python 3.14.10 instalado por uv, `%LOCALAPPDATA%\Programs\abasto\postgresql-17.N\pgsql\bin\` y `%LOCALAPPDATA%\Programs\abasto\gitleaks-<v>\gitleaks.exe`.

**Requiere del fundador:** aprobar cada descarga de la tabla antes de que el agente la haga. El agente informa el nombre, el origen y el tamaño exacto.

| Pieza | Origen oficial | Tamaño aprox. | Verificación |
|---|---|---|---|
| Python 3.14.10 | `uv python install 3.14.10` (python-build-standalone) | 35 MB | uv comprueba el SHA256 que trae incorporado |
| PostgreSQL 17.N, binarios zip Windows x86-64 | Página de binarios de EDB (enterprisedb.com/download-postgresql-binaries). N es la versión menor más nueva con ≥ 14 días | 300 MB | EDB no publica una suma (comprobado el 01-11-2026): el SHA256 de la primera descarga queda en `binarios.toml` y solo detecta cambios posteriores. Por eso se exige la firma Authenticode válida de EnterpriseDB en todos los `.exe` y `.dll` de `pgsql\bin` |
| gitleaks 8.x, Windows x64 y Linux x64 | Releases de github.com/gitleaks/gitleaks, la versión más nueva con ≥ 14 días | 7 MB cada uno | `gitleaks_<v>_checksums.txt` del mismo release |
| Navegadores de Playwright (Tarea 18) | `npx --no-install playwright install chromium firefox webkit` | 500 MB | Playwright no publica sumas: se bajan desde su CDN sin suma, con la aprobación del fundador anotada en `[playwright]` |

- [ ] **Step 1: Comprobar que falta todo**

Run (PowerShell): `uv python find 3.14.10; Test-Path "$env:LOCALAPPDATA\Programs\abasto"`
Expected: `error: No interpreter found for Python 3.14.10` y `False`.

- [ ] **Step 2: Instalar Python 3.14.10**

Run: `uv python install 3.14.10 && uv python find 3.14.10`
Expected: una ruta bajo `~/.local/share/uv/python/cpython-3.14.10-windows-x86_64-none/`.

- [ ] **Step 3: Descargar PostgreSQL 17.N y anotar su huella**

Se descarga en una carpeta nueva y vacía, `~\.cache\abasto-descargas\postgresql-17.N\`. Después se corre `(Get-FileHash -Algorithm SHA256 <zip>).Hash` y se anota el resultado en `[postgres.windows].sha256`. Se extrae sin pgAdmin ni StackBuilder (PowerShell 5.1 no maneja sus rutas largas): `tar.exe -xf <zip> --exclude "pgsql/pgAdmin 4" --exclude "pgsql/StackBuilder" -C "$env:LOCALAPPDATA\Programs\abasto\postgresql-17.N"`, sobre esa carpeta vacía.

- [ ] **Step 4: Verificar PostgreSQL**

Run (PowerShell): `$bin = "$env:LOCALAPPDATA\Programs\abasto\postgresql-17.N\pgsql\bin"; Test-Path "$bin\vcruntime140.dll", "$bin\msvcp140.dll"; Get-ChildItem "$bin\*.exe", "$bin\*.dll" | Get-AuthenticodeSignature | Where-Object { $_.Status -ne "Valid" -or $_.SignerCertificate.Subject -notmatch "EnterpriseDB" } | Select-Object Path, Status; & "$bin\postgres.exe" --version; $LASTEXITCODE`
Expected: `True` dos veces, ninguna fila en la lista de firmas, `postgres (PostgreSQL) 17.N` y `0`. Si la lista de firmas trae filas, se le muestran al fundador y la tarea se detiene. Si falta alguna DLL o `$LASTEXITCODE` es `-1073741515` (DLL no encontrada; este equipo no trae el runtime de Visual C++ x64), la tarea se detiene con **Requiere del fundador:** instalar, desde su propia sesión, el redistribuible oficial (aka.ms/vs/17/release/vc_redist.x64.exe). Se anota `requiere_vcredist = true` y se repite el Step 4. No se copian DLL sueltas de otras aplicaciones.

- [ ] **Step 5: Descargar y verificar gitleaks (Windows y Linux)**

Run (PowerShell): `(Get-FileHash -Algorithm SHA256 <zip>).Hash.ToLower()` y se compara con la línea del zip en `gitleaks_<v>_checksums.txt`; después, `& "$env:LOCALAPPDATA\Programs\abasto\gitleaks-<v>\gitleaks.exe" version`.
Expected: las sumas son iguales y el comando muestra `8.x.y`. La suma del zip de Linux se anota sin descargarlo, porque CI lo descarga.

- [ ] **Step 6: Fijar la imagen de CI con la misma versión menor**

Se comprueba en hub.docker.com/_/postgres/tags que existe la etiqueta `17.N` y se anota con el digest de su manifiesto para `linux/amd64`: `[postgres.ci] imagen = "postgres:17.N@sha256:<digest>"`. Los flujos usan ese valor exacto.

- [ ] **Step 7: Commit**

Si `C:\dev\abasto` todavía no es un repositorio: `git init -b main && git add docs && git commit -m "docs: especificación y plan B0 aprobados"`. Después:

```bash
git switch -c b0/t00-equipo main
git add infra/local/binarios.toml
git commit -m "chore(equipo): binarios portátiles verificados para B0"
```

### Task 1: Monorepo Python y reglas de calidad

Cumple RF-ARQ-002.CA1 (Python), CA2 y CA5 (Python); RF-ARQ-003.CA1 (Python) y CA2 (registro); RF-ARQ-011.CA4 (regla de importación, D9).

**Files:**
- Create: `pyproject.toml` (raíz virtual con `[tool.uv.workspace] members = ["apps/api", "packages/engine"]`, `[tool.uv] exclude-newer = "2026-10-18T00:00:00Z"`, `[dependency-groups] dev` con pytest, anyio, hypothesis, ruff, mypy, pip-audit, httpx y pyyaml, y `[tool.ruff]`, `[tool.mypy]` y `[tool.pytest.ini_options]`, con los valores de Interfaces)
- Create: `conftest.py` (raíz, fuera de `files` de mypy: `pytest_plugins = ["pytester", "infra.pruebas_comunes"]`), `infra/pruebas_comunes.py`
- Create: `.python-version` (`3.14.10`), `.gitattributes` (`* text=auto eol=lf`), `.gitignore`, `uv.lock`
- Create: `apps/api/pyproject.toml` (`name = "abasto-api"`, `requires-python = ">=3.14,<3.15"`, depende de `abasto-motor` del workspace), `apps/api/src/abasto_api/__init__.py`, `apps/api/src/abasto_api/py.typed`
- Create: `packages/engine/pyproject.toml` (`name = "abasto-motor"`, `requires-python = ">=3.14,<3.15"`, sin dependencias), `packages/engine/src/abasto_motor/__init__.py`
- Create: `infra/__init__.py`, `infra/rutas.py`, `infra/ci/__init__.py`, `infra/ci/importaciones.py`
- Create: `docs/operacion/versiones.md`, `docs/plan/README.md` (índice del plan aprobado, con fecha y versión: 08 RF-MET-001.CA1 y CA2)
- Move: `docs/superpowers/plans/2026-11-01-b0-cimientos.md` → `docs/plan/2026-11-01-b0-cimientos.md` (con `git mv`; una sola copia)
- Test: `packages/engine/pruebas/test_pureza.py`, `apps/api/pruebas/calidad/test_importaciones.py`, `apps/api/pruebas/calidad/test_versiones.py`

**Interfaces:**
- Consumes: Python 3.14.10 (Tarea 0).
- Produces:
  - `infra/rutas.py`: `RAIZ_REPO: Path`, `RUTA_00`, `RUTA_06`, `RUTA_07`, `RUTA_08`, `RUTA_PLAN: Path` y `RUTAS_CAPITULOS: dict[str, Path]` (`"01"` a `"08"`).
  - `infra/ci/importaciones.py`: `MODULOS_PROHIBIDOS_EN_MOTOR: tuple[str, ...]` e `importaciones_prohibidas(raiz: Path, prohibidos: Sequence[str], excluir: Sequence[str] = ()) -> list[tuple[str, str]]`, que devuelve pares (ruta relativa en POSIX, módulo de primer nivel) ordenados.
  - `infra/pruebas_comunes.py`: un `pytest_collection_modifyitems` que marca con `pytest.mark.anyio` toda prueba corrutina, y la fixture de sesión `anyio_backend`, que devuelve `("asyncio", {"loop_factory": asyncio.SelectorEventLoop})` en `win32` y `"asyncio"` en los demás sistemas. Desde pytest 8.4, una prueba `async def` sin plugin falla.
  - `[tool.pytest.ini_options]`: `pythonpath = [".", "apps/api/pruebas"]`, `--import-mode=importlib`, `--strict-markers` y los marcadores `criterio(*ids)`, `bd`, `esquema_vigente`, `objetos_rotos`, `cabeza_propia` (prueba atada a la cabeza o a los archivos de la propia rama; `compatibilidad_anterior` la deja fuera) y `cuarentena(aviso, desde, vence)`.
  - `[tool.mypy]`: `strict = true`, `files = ["apps/api", "packages/engine", "infra"]`, `explicit_package_bases = true`, `mypy_path = ["apps/api/src", "packages/engine/src", "apps/api/pruebas", "."]` y un `[[tool.mypy.overrides]]` con `disallow_untyped_defs = false` y `disallow_incomplete_defs = false` (las fixtures van sin anotar en las firmas de prueba) para `module = ["conftest", "*.conftest", "*.pruebas.*"]` más el nombre de cada carpeta de prueba de `apps/api/pruebas` con `.*` (`"calidad.*"`, `"bd.*"`, etc.). mypy solo acepta `*` como componente completo del nombre del módulo, así que `test_*` y `*.test_*` se descartan con ruido en stderr y no relajan nada. Una carpeta nueva de `apps/api/pruebas` se agrega a esa lista; si se olvida, falla fuerte con `no-untyped-def`
  - En los dos `pyproject.toml` de los miembros: `[build-system] requires = ["uv_build>=X,<0.14"]` y `build-backend = "uv_build"`, donde X es la última `uv_build` publicada antes del 18-10-2026 (se consulta en PyPI y se anota en `versiones.md`). La plantilla de uv 0.13.6 pide `>=0.13.6`, que `exclude-newer` deja fuera.

- [ ] **Step 1: Escribir las pruebas que fallan**

```python
# packages/engine/pruebas/test_pureza.py
@pytest.mark.criterio("RF-ARQ-002.CA2")
def test_prohibidos_son_los_de_la_especificacion() -> None:
    assert MODULOS_PROHIBIDOS_EN_MOTOR == ("sqlalchemy", "psycopg", "fastapi", "httpx", "anthropic", "boto3", "procrastinate", "abasto_api")

@pytest.mark.criterio("RF-ARQ-002.CA2")
def test_motor_no_importa_paquetes_prohibidos() -> None:
    assert importaciones_prohibidas(RAIZ_REPO / "packages/engine/src/abasto_motor", MODULOS_PROHIBIDOS_EN_MOTOR) == []

@pytest.mark.criterio("RF-ARQ-002.CA2")
def test_detecta_importacion_prohibida(tmp_path: Path) -> None:
    (tmp_path / "m.py").write_text("from sqlalchemy import select\nimport abasto_api.config\nimport polars\n")
    assert importaciones_prohibidas(tmp_path, MODULOS_PROHIBIDOS_EN_MOTOR) == [("m.py", "abasto_api"), ("m.py", "sqlalchemy")]

# apps/api/pruebas/calidad/test_importaciones.py
@pytest.mark.criterio("RF-ARQ-011.CA4")
def test_anthropic_solo_en_el_adaptador_de_claude() -> None:
    assert importaciones_prohibidas(RAIZ_REPO / "apps/api/src/abasto_api", ("anthropic",), excluir=("adaptadores/claude",)) == []

# apps/api/pruebas/calidad/test_versiones.py
@pytest.mark.criterio("RF-ARQ-003.CA1")
def test_versiones_de_ejecucion_python() -> None:
    assert (RAIZ_REPO / ".python-version").read_text().strip() == "3.14.10"
    for ruta in ("apps/api/pyproject.toml", "packages/engine/pyproject.toml"):
        assert tomllib.loads((RAIZ_REPO / ruta).read_text())["project"]["requires-python"] == ">=3.14,<3.15"
    assert tomllib.loads((RAIZ_REPO / "pyproject.toml").read_text())["tool"]["uv"]["exclude-newer"] == "2026-10-18T00:00:00Z"
    assert (RAIZ_REPO / "uv.lock").is_file()
    for ruta in ("apps/api/pyproject.toml", "packages/engine/pyproject.toml"):
        sistema = tomllib.loads((RAIZ_REPO / ruta).read_text())["build-system"]
        assert sistema["build-backend"] == "uv_build" and re.fullmatch(r"uv_build>=0\.\d+\.\d+,<0\.14", sistema["requires"][0])
```

- [ ] **Step 2: Crear el andamiaje sin código**

Los `pyproject.toml` (raíz y miembros), `conftest.py`, `infra/pruebas_comunes.py`, `.python-version`, los `__init__.py` e `infra/rutas.py`. Después: `uv lock && uv sync`, y el `git mv` del plan.

- [ ] **Step 3: Ver que fallan**

Run: `uv run pytest packages/engine/pruebas apps/api/pruebas/calidad -v`
Expected: un error de colección `ModuleNotFoundError: No module named 'infra.ci.importaciones'`.

- [ ] **Step 4: Implementar `importaciones_prohibidas`**

Recorre `ast.Import` y `ast.ImportFrom` (con `level == 0`) de cada `.py`, se queda con el primer segmento del módulo y salta las rutas que contienen alguno de los textos de `excluir`.

- [ ] **Step 5: Ver que pasan, junto con las reglas de calidad**

Run: `uv run pytest packages/engine/pruebas apps/api/pruebas/calidad -v && uv run ruff format --check . && uv run ruff check . && uv run mypy`
Expected: `6 passed`, `All checks passed!` y `Success: no issues found`.

- [ ] **Step 6: Registrar las versiones**

En `docs/operacion/versiones.md` se escribe la tabla (pieza | versión fijada | publicada | días al fijar | nota), con la fecha 01-11-2026, la regla de 14 días, la decisión 8, la versión de `uv_build` y la nota "segunda fijación al comenzar B1 (RF-ARQ-003.CA2)". En `docs/plan/README.md` van el enlace a este plan, su versión, la fecha de aprobación del fundador y, por bloque, su estado (`abierto` o `cerrado el <fecha>`).

- [ ] **Step 7: Commit**

```bash
git add pyproject.toml uv.lock conftest.py .python-version .gitattributes .gitignore apps/api packages/engine infra docs/operacion/versiones.md docs/plan
git commit -m "feat(repo): workspace de uv con reglas de calidad y pureza del motor"
```

### Task 2: PostgreSQL local de un comando y roles

Cumple RF-ARQ-011.CA3 (ajustado por D1); 08 RF-MET-010.CA1; y la entrada 5 del Review Focus. Adelanta RF-SEG-002.CA1 (ID de B1; se cierra allá).

**Files:**
- Create: `.env.example`, `infra/local/__init__.py`, `infra/local/preparar_env.py`, `infra/local/bd_local.py`, `infra/local/levantar.py`, `infra/local/scram.py`
- Create: `infra/sql/roles.sql`, `infra/sql/roles_supabase_simulados.sql`
- Create: `apps/api/pruebas/utiles_bd.py`, `apps/api/pruebas/conftest.py`, `infra/local/pruebas/conftest.py`
- Modify: `.gitignore` (`.env`, `.local/`); `infra/pruebas_comunes.py` (carga `.env`)
- Modify: `docs/requerimientos/06-arquitectura-seguridad-y-rnf.md`: RF-ARQ-011, fila Local y CA3 ("con un solo comando: `uv run python -m infra.local.levantar`"); en el árbol de RF-ARQ-002, `infra/` pasa a "PostgreSQL 17 portátil (`infra/local/`), SQL de roles, render.yaml" y los runbooks pasan a `docs/runbooks/`. Se cita D1
- Modify: `pyproject.toml` y `uv.lock` (`psycopg[binary]` en el grupo `dev`, que el `conftest.py` necesita)
- Test: `apps/api/pruebas/bd/test_roles_sql.py`, `infra/local/pruebas/test_preparar_env.py`, `infra/local/pruebas/test_levantar.py`, `infra/local/pruebas/test_roles_sin_superusuario.py` y `apps/api/pruebas/calidad/test_bd_admin_fuera_de_la_app.py`

**Interfaces:**
- Consumes: `infra/local/binarios.toml` (Tarea 0) y `infra.rutas.RAIZ_REPO` (Tarea 1).
- Produces:
  - Alcance de `BD_ADMIN_URL` y `BD_CLAVE_POSTGRES`: son del superusuario `postgres` del clúster local y de CI. Solo los usan las herramientas locales (`infra/local`), CI y la preparación de fixtures y de catálogo (`conexion_admin`, `UrlsBase.admin`); nunca se usan para comprobar lo que ve una empresa (para eso van `api`, `trabajador` o `auth`, que no saltan la RLS) ni dentro de `apps/api/src` o `apps/web`. Los docstrings de `UrlsBase`, `urls_base`, `conexion_admin` y `preparar_env` lo dicen, y la prueba de calidad `test_bd_admin_fuera_de_la_app.py` (RF-SEG-001.CA1) falla si algún archivo de `apps/api/src` o de `apps/web` nombra `BD_ADMIN_URL` o `BD_CLAVE_POSTGRES` (y falla si `apps/api/src` no existe, para que una ruta mal escrita no cuente como "sin coincidencias").
  - `.env.example` con todos los valores vacíos: `ABASTO_AMBIENTE`, `ABASTO_VERSION`, `PORT`, `BD_HOST`, `BD_PUERTO`, `BD_NOMBRE`, `BD_CLAVE_POSTGRES`, `BD_CLAVE_ABASTO_MIGRACIONES`, `BD_CLAVE_ABASTO_API`, `BD_CLAVE_ABASTO_WORKER`, `BD_CLAVE_ABASTO_AUTH`, `BD_CLAVE_ABASTO_RESPALDO`, `BD_ADMIN_URL`, `BD_MIGRACIONES_URL`, `BD_API_URL`, `BD_TRABAJADOR_URL`, `ABASTO_PG_BIN`, `ABASTO_GITLEAKS`, `PLAYWRIGHT_BROWSERS_PATH`, `TRABAJADOR_EN_PROCESO`, `CURSOR_CLAVE_HMAC`, `SENTRY_DSN_API`, `NEXT_PUBLIC_SENTRY_DSN` y `HASHES_PROHIBIDOS`. Las URL usan el formato libpq `postgresql://usuario:clave@host:puerto/base?...`.
  - `infra/local/scram.py`: `verificador_scram(clave: str, sal: bytes | None = None, iteraciones: int = 4096) -> str`, que devuelve `SCRAM-SHA-256$4096:<sal>$<StoredKey>:<ServerKey>` calculado en el cliente con `hashlib.pbkdf2_hmac` y `hmac`. La CLI `uv run python -m infra.local.scram` lee la clave de la entrada estándar (nunca como argumento) e imprime el verificador.
  - `infra/local/bd_local.py`: `leer_env(ruta: Path) -> dict[str, str]`; `class ErrorRoles(Exception)`; `aplicar_roles(url_admin: str, entorno: Mapping[str, str], simular_supabase: bool) -> None`, que lanza `ErrorRoles("Falta la variable BD_CLAVE_<ROL>")` antes de tocar la base si falta una clave en `entorno`, y que pasa a psql solo los verificadores (`BD_VERIFICADOR_<ROL>`), nunca la clave; `crear_base(url_admin: str, nombre: str, plantilla: str | None = None) -> None`, que corre `GRANT CREATE ON DATABASE <nombre> TO abasto_owner` justo después de `CREATE DATABASE` (una base creada desde una plantilla no copia su ACL); `borrar_base(url_admin: str, nombre: str) -> None`. Todo `subprocess` de `infra/local` usa `env={**os.environ, **entorno}` (psql necesita `SYSTEMROOT` y `PATH` en Windows) y `stdin=subprocess.DEVNULL`.
  - `infra/local/preparar_env.py`: `puerto_libre(puerto: int) -> bool` (`socket.bind(("127.0.0.1", puerto))`); `puerto_de_worktree(raiz: Path, libre: Callable[[int], bool] = puerto_libre) -> int`, que parte de `20000 + zlib.crc32(str(raiz.resolve()).lower().encode()) % 1000` (fuera de los puertos dinámicos de Windows, 49152 a 65535) y avanza al siguiente mientras `libre` sea falso; y `preparar_env(raiz: Path) -> bool` (devuelve `False` si `.env` ya existe), que guarda en `.env` el puerto elegido.
  - `infra/local/levantar.py`: `@dataclass(frozen=True) class EstadoLocal: puerto: int; inicializado: bool; revision: str | None`, `levantar(raiz: Path) -> EstadoLocal`, `detener(raiz: Path) -> None` y `bases_del_cluster(raiz: Path) -> set[str]`. `raiz` es la carpeta del worktree para `.env` y `.local/pg/`; los SQL se leen de `RAIZ_REPO`.
  - `infra/pruebas_comunes.py`: al importarse, si existe `RAIZ_REPO / ".env"`, aplica `os.environ.setdefault` con cada valor de `leer_env`.
  - `apps/api/pruebas/utiles_bd.py`: `@dataclass(frozen=True) class UrlsBase: nombre: str; admin: str; migraciones: str; api: str; trabajador: str; auth: str` y `urls_base(nombre: str, entorno: Mapping[str, str] = os.environ) -> UrlsBase`.
  - Fixtures de `conftest.py`: `conexion_admin` (de sesión, `psycopg.Connection` con autocommit a `BD_ADMIN_URL`; si la base no responde, primero llama a `levantar(RAIZ_REPO)`) y `base_vacia` (por prueba, devuelve un `UrlsBase` de una base `abasto_prueba_<hex8>` que se borra al terminar). En `infra/local/pruebas/conftest.py`: `cluster_temporal`, una fábrica `(nombre: str) -> Path` que crea `tmp_path / nombre`, corre `preparar_env` y llama a `detener` sobre cada carpeta creada al terminar, y un salto de todo el archivo `test_levantar.py` si no existe el binario de `[postgres.windows].destino` (en Linux y en CI).

- [ ] **Step 1: Escribir las pruebas que fallan**

```python
# apps/api/pruebas/bd/test_roles_sql.py
ROLES_ABASTO = {"abasto_owner", "abasto_migraciones", "abasto_puerta", "abasto_api", "abasto_worker", "abasto_auth", "abasto_respaldo"}

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-002.CA1")
def test_roles_sql_crea_los_siete_roles(conexion_admin) -> None:
    assert ROLES_ABASTO <= {f[0] for f in conexion_admin.execute("SELECT rolname FROM pg_roles")}

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-002.CA1")
def test_roles_sql_es_idempotente() -> None:
    aplicar_roles(os.environ["BD_ADMIN_URL"], os.environ, simular_supabase=True)
    aplicar_roles(os.environ["BD_ADMIN_URL"], os.environ, simular_supabase=True)

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-002.CA1")
def test_roles_sql_falla_sin_clave_y_sin_cambiar_nada(conexion_admin) -> None:
    antes = conexion_admin.execute("SELECT rolname, rolpassword FROM pg_authid WHERE rolname LIKE 'abasto_%' ORDER BY 1").fetchall()
    entorno = {k: v for k, v in os.environ.items() if k != "BD_CLAVE_ABASTO_API"}
    with pytest.raises(ErrorRoles, match="Falta la variable BD_CLAVE_ABASTO_API"):
        aplicar_roles(os.environ["BD_ADMIN_URL"], entorno, simular_supabase=False)
    assert conexion_admin.execute("SELECT rolname, rolpassword FROM pg_authid WHERE rolname LIKE 'abasto_%' ORDER BY 1").fetchall() == antes

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-002.CA1")
def test_roles_sql_no_envia_claves_en_claro(conexion_admin) -> None:
    registro = RAIZ_REPO / ".local/pg/postgres.log"; inicio = registro.stat().st_size
    aplicar_roles(os.environ["BD_ADMIN_URL"], os.environ | {"PGOPTIONS": "-c log_statement=all"}, simular_supabase=True)
    nuevo = registro.read_bytes()[inicio:].decode(errors="replace")
    assert "ALTER ROLE" in nuevo and not any(v in nuevo for k, v in os.environ.items() if k.startswith("BD_CLAVE_"))
    assert all(p.startswith("SCRAM-SHA-256$4096:") for (p,) in conexion_admin.execute("SELECT rolpassword FROM pg_authid WHERE rolcanlogin AND rolname LIKE 'abasto_%'"))

@pytest.mark.bd
def test_roles_de_supabase_simulados(conexion_admin) -> None:
    filas = dict(conexion_admin.execute("SELECT rolname, rolcanlogin FROM pg_roles WHERE rolname IN ('anon','authenticated','service_role')").fetchall())
    assert filas == {"anon": False, "authenticated": False, "service_role": False}

# infra/local/pruebas/test_preparar_env.py
@pytest.mark.criterio("RF-MET-010.CA1")
def test_preparar_env_crea_valores_locales(tmp_path: Path) -> None:
    assert preparar_env(tmp_path) is True
    env = leer_env(tmp_path / ".env")
    assert env["ABASTO_AMBIENTE"] == "local" and env["BD_HOST"] == "127.0.0.1"
    assert env["BD_PUERTO"] == str(puerto_de_worktree(tmp_path))
    assert all(env[k] for k in env if k.startswith("BD_CLAVE_")) and env["BD_CLAVE_ABASTO_API"] != env["BD_CLAVE_ABASTO_WORKER"]
    assert not any(d in v for v in env.values() for d in ("supabase", "onrender", "vercel", "sentry.io"))

def test_preparar_env_no_sobrescribe(tmp_path: Path) -> None:
    preparar_env(tmp_path); antes = (tmp_path / ".env").read_text()
    assert preparar_env(tmp_path) is False and (tmp_path / ".env").read_text() == antes

# infra/local/pruebas/test_levantar.py: se salta entero si no existe el binario de binarios.toml (solo corre en el equipo local)
@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_levantar_dos_veces_reusa_el_cluster(cluster_temporal) -> None:
    raiz = cluster_temporal("a"); primero = levantar(raiz)
    crear_base(leer_env(raiz / ".env")["BD_ADMIN_URL"], "marca")
    segundo = levantar(raiz)
    assert primero.inicializado and not segundo.inicializado and primero.puerto == segundo.puerto
    assert "marca" in bases_del_cluster(raiz)

@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_levantar_tras_pid_huerfano(cluster_temporal) -> None:
    raiz = cluster_temporal("a"); levantar(raiz)
    crear_base(leer_env(raiz / ".env")["BD_ADMIN_URL"], "marca"); detener(raiz)
    (raiz / ".local/pg/datos/postmaster.pid").write_text("999999\n")
    assert levantar(raiz).inicializado is False and "marca" in bases_del_cluster(raiz)

@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_dos_worktrees_puertos_distintos(cluster_temporal) -> None:
    a, b = cluster_temporal("a"), cluster_temporal("b")
    assert levantar(a).puerto != levantar(b).puerto
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/bd/test_roles_sql.py infra/local/pruebas -v`
Expected: un error de importación del `conftest.py` de `apps/api/pruebas`: `ModuleNotFoundError: No module named 'infra.local.bd_local'`. `infra/local/` ya existe (tiene `binarios.toml`) y Python lo toma como paquete de espacios de nombres, así que lo que falta es el módulo, no el paquete.

- [ ] **Step 3: Escribir `infra/sql/roles.sql`**

Es un guion de psql idempotente que recibe solo los verificadores SCRAM (`BD_VERIFICADOR_<ROL>`), nunca las claves: así una clave no queda en el registro del servidor, ni siquiera con pgaudit (Tarea 25). Si falta un verificador, aborta con un mensaje que lo nombra. Las sentencias con nombres o verificadores se arman con `format(...) \gexec`, porque psql no expande sus variables dentro de `DO`. Crea los roles que no existan y en cada corrida les aplica estos atributos (06 RF-SEG-002), solo los que hoy difieren de lo pedido:

- `abasto_owner`: `NOLOGIN NOBYPASSRLS`.
- `abasto_migraciones`: `LOGIN BYPASSRLS`, miembro de `abasto_owner` y de `abasto_puerta` (decisión 10).
- `abasto_puerta`: `NOLOGIN BYPASSRLS`.
- `abasto_api`, `abasto_worker` y `abasto_auth`: `LOGIN NOBYPASSRLS NOCREATEDB NOCREATEROLE`.
- `abasto_respaldo`: `LOGIN BYPASSRLS` con `ALTER ROLE ... SET default_transaction_read_only = on`.

El guion nunca nombra `SUPERUSER` ni `NOSUPERUSER`: desde PostgreSQL 16 solo un superusuario puede nombrar ese atributo en `ALTER ROLE`, aunque sea para dejarlo en falso, y el guion debe correr también como el `postgres` de Supabase (`CREATEROLE` y `BYPASSRLS`, sin `SUPERUSER`; Tarea 25). Un rol nuevo nace sin `SUPERUSER`, y una guarda aborta si alguno de los siete ya es superusuario. Tampoco nombra `NOCREATEDB`, `NOCREATEROLE` ni `NOBYPASSRLS` cuando el rol ya los tiene como se pide, porque nombrarlos exige tener ese mismo atributo. Además corre `GRANT CREATE ON DATABASE <current_database()> TO abasto_owner` y aborta, en vez de seguir con un `WARNING`, si `abasto_owner` no queda con `CREATE` sobre la base. `roles_supabase_simulados.sql` crea `anon`, `authenticated` y `service_role` con `NOLOGIN`, y se usa solo en local y en CI.

- [ ] **Step 4: Implementar `scram`, `bd_local`, `preparar_env` y `levantar`**

- `levantar` arranca el servidor con `pg_ctl start -w -D <datos> -l .local/pg/postgres.log -o "-p <puerto>"` y `stdin`, `stdout` y `stderr` en `subprocess.DEVNULL`: sin `-l`, en Windows el postmaster hereda la salida de quien lo llama y el proceso que espera no termina nunca. Corre `initdb --auth=scram-sha-256` solo si falta `PG_VERSION`, y aplica los roles en cada corrida. Su última línea es `Abasto local listo en 127.0.0.1:<puerto> (base abasto, revisión <rev|ninguna>)`.
- `preparar_env` copia `.env.example`. Le pone `ABASTO_AMBIENTE=local`, `ABASTO_VERSION=local`, `PORT=8000`, `TRABAJADOR_EN_PROCESO=no`, `ABASTO_PG_BIN` y `ABASTO_GITLEAKS` desde `binarios.toml` y `PLAYWRIGHT_BROWSERS_PATH=<~>/.cache/ms-playwright`, genera las claves con `secrets.token_urlsafe(32)` y arma las URL por rol contra `127.0.0.1:<puerto>/abasto`.

- [ ] **Step 5: Ver que pasan**

Run: `uv run python -m infra.local.preparar_env && uv run python -m infra.local.levantar && uv run pytest apps/api/pruebas/bd/test_roles_sql.py infra/local/pruebas -v`
Expected: la línea `Abasto local listo en 127.0.0.1:20xxx (base abasto, revisión ninguna)` y `59 passed` (las 10 de este paso y las de `test_bd_local.py`, `test_scram.py`, `test_roles_sin_superusuario.py` y las ampliaciones de `test_levantar.py` y `test_preparar_env.py` que lo completan). `levantar` ya corre `preparar_env`, así que el primer comando solo es necesario para ver el `.env` antes de arrancar.

- [ ] **Step 6: Commit**

```bash
git add .env.example .gitignore pyproject.toml uv.lock infra/local infra/sql infra/pruebas_comunes.py apps/api/pruebas/utiles_bd.py apps/api/pruebas/conftest.py apps/api/pruebas/bd apps/api/pruebas/calidad/test_bd_admin_fuera_de_la_app.py docs/requerimientos/06-arquitectura-seguridad-y-rnf.md
git commit -m "feat(local): PostgreSQL 17 portátil por worktree y roles idempotentes"
```

### Task 3: Primera migración: esquemas, dominios y contexto

Cumple RF-BD-001.CA2 (respaldo `gen_random_uuid()`), CA4 y CA5 (dominios); RF-BD-003.CA1 y CA2; RF-BD-027.CA1; RF-BD-028.CA1 y CA4; RF-ARQ-012.CA6. RF-BD-001.CA7 se prueba en la Tarea 5; RF-BD-027.CA3, RF-BD-027.CA7 y RF-ARQ-012.CA1, en la Tarea 7.

**Files:**
- Create: `apps/api/alembic.ini` (`script_location = migraciones`, `file_template = %%(year)d%%(month).2d%%(day).2d_%%(hour).2d%%(minute).2d_%%(rev)s_%%(slug)s`)
- Create: `apps/api/migraciones/env.py`, `apps/api/migraciones/script.py.mako`, `apps/api/migraciones/utiles.py`
- Create: `apps/api/migraciones/versions/20261101_1200_<rev>_esquemas_dominios_contexto.py`
- Create: `apps/api/migraciones/datos/20261101_referencia/configuracion_plataforma.json` (por ahora solo con `migracion_lock_timeout_segundos`)
- Create: `apps/api/src/abasto_api/ubicaciones.py`, `apps/api/src/abasto_api/semilla.py`
- Create: `apps/api/src/abasto_api/modelos/__init__.py` y `apps/api/src/abasto_api/modelos/base.py` (`class Base(DeclarativeBase): metadata = MetaData(schema="abasto", naming_convention=...)`, sin modelos todavía)
- Modify: `infra/local/bd_local.py` (migraciones), `infra/local/levantar.py` (aplica `upgrade head`), `apps/api/pruebas/conftest.py` (fixtures de base migrada), `apps/api/pruebas/utiles_bd.py` (ayudantes)
- Modify: `docs/requerimientos/00-convenciones-y-glosario.md` §8.6 (agrega `migracion_lock_timeout_segundos` = 5 [PROPUESTA], segundos, P, 07 RF-BD-028.CA4) y `docs/requerimientos/07-modelo-de-datos-y-api.md` RF-BD-028.CA4 ("valor de 06" pasa a `migracion_lock_timeout_segundos`)
- Test: `apps/api/pruebas/migraciones/test_primera_revision.py`

**Interfaces:**
- Consumes: `aplicar_roles`, `crear_base`, `borrar_base`, `UrlsBase`, `urls_base` y `base_vacia` (Tarea 2).
- Produces:
  - `abasto_api/ubicaciones.py`: `RAIZ_API: Path` (`apps/api`), `RUTA_MIGRACIONES`, `RUTA_DATOS_MIGRACIONES`, `RUTA_ALEMBIC_INI` y `RUTA_ENV_EJEMPLO`.
  - `abasto_api/semilla.py`: `valores_configuracion_semilla() -> dict[str, object]`, que une `datos/*/configuracion_plataforma.json` en orden de carpeta (la última gana; cada archivo es `{"<clave>": {"valor": <json>, "motivo": "<texto>"}}`).
  - `infra/local/bd_local.py`: `aplicar_migraciones(url_migraciones: str, objetivo: str = "head") -> None` y `bajar_migraciones(url_migraciones: str, objetivo: str) -> None` (con `alembic.config.Config(RUTA_ALEMBIC_INI)` y `config.attributes["url"]`).
  - `apps/api/migraciones/utiles.py`: `preparar_conexion(conexion: sqlalchemy.engine.Connection, lock_timeout_segundos: int) -> None` (`SET ROLE abasto_owner` y `SET lock_timeout = '<n>s'`).
  - `infra/local/bd_local.py`: `url_sqlalchemy(url: str) -> str` (cambia `postgresql://` por `postgresql+psycopg://`; la Tarea 9 la mueve al adaptador sin cambiar su firma).
  - Fixtures: `base_migrada` (de sesión; migra una plantilla `abasto_plantilla_<hex8>` que no vuelve a conectarse y devuelve su `UrlsBase`); `base_desechable` (por prueba; `CREATE DATABASE ... TEMPLATE` de la plantilla); `conexion_migrada` (de sesión, psycopg como `abasto_migraciones` con `autocommit=True` y `default_transaction_read_only = on`, sobre la copia `abasto_lectura_<hex8>` de la plantilla; así un error esperado no deja abortada la transacción de las pruebas siguientes); y `conexion_desechable` (por prueba, psycopg como `postgres` con `autocommit=True` sobre `base_desechable`).
  - Ayudantes en `apps/api/pruebas/utiles_bd.py`: `USUARIO: UUID` (fijo); `revision_de(url: str) -> str | None` (lee `abasto.alembic_version`); `config_alembic(url: str, ubicacion: Path = RUTA_MIGRACIONES) -> alembic.config.Config`; `aplicar_migraciones_desde(ubicacion: Path, url: str) -> None`; y la fixture `migraciones_con_revision_que_falla(tmp_path)`, que copia `migraciones/` a `tmp_path`, agrega una revisión hija de la cabeza con `op.execute("SELECT 1/0")` y devuelve `(ubicacion, cabeza_original)`.
  - Funciones SQL: `app.empresa_actual() -> uuid`, `app.usuario_actual() -> uuid`, `app.rol_actual() -> text`, `app.es_plataforma() -> boolean`, `app.acceso_soporte_actual() -> uuid` y la función de trigger `app.marcar_actualizacion()`.
  - Dominios: `abasto.cantidad`, `abasto.monto_clp`, `abasto.fraccion`, `abasto.dias_habiles`, `abasto.dias_semana`, `abasto.rut` y `abasto.correo`.

- [ ] **Step 1: Escribir las pruebas que fallan**

```python
ESQUEMAS = {"abasto", "app", "better_auth", "procrastinate"}

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-003.CA1", "RF-BD-003.CA2")
def test_existen_los_cuatro_esquemas_de_abasto_owner(conexion_migrada) -> None:
    filas = dict(conexion_migrada.execute("SELECT nspname, pg_get_userbyid(nspowner) FROM pg_namespace").fetchall())
    assert {e: filas[e] for e in ESQUEMAS} == dict.fromkeys(ESQUEMAS, "abasto_owner")

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-027.CA1")
def test_alembic_version_vive_en_abasto(conexion_migrada) -> None:
    assert conexion_migrada.execute("SELECT to_regclass('abasto.alembic_version'), to_regclass('public.alembic_version')").fetchone() == ("abasto.alembic_version", None)

@pytest.mark.criterio("RF-BD-027.CA1")
def test_nombres_de_archivo_de_revisiones() -> None:
    for archivo in (RUTA_MIGRACIONES / "versions").glob("*.py"):
        assert re.fullmatch(r"\d{8}_\d{4}_[0-9a-z]+_[a-z0-9_]+\.py", archivo.name), archivo.name

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-001.CA4")
@pytest.mark.parametrize("expresion", ["1.5::abasto.fraccion", "(-1)::abasto.dias_habiles", "'12.345.678-5'::abasto.rut", "'Ana@abasto.test'::abasto.correo", "ARRAY[8]::smallint[]::abasto.dias_semana"])
def test_dominio_fuera_de_rango_da_23514(conexion_migrada, expresion: str) -> None:
    with pytest.raises(psycopg.errors.CheckViolation) as error:
        conexion_migrada.execute(f"SELECT {expresion}")
    assert error.value.sqlstate == "23514"

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-001.CA4")
def test_dominios_aceptan_valores_validos(conexion_migrada) -> None:
    assert conexion_migrada.execute("SELECT '12345678-5'::abasto.rut, 'ana@abasto.test'::abasto.correo, 0.25::abasto.fraccion, ARRAY[1,7]::smallint[]::abasto.dias_semana").fetchone() is not None

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-001.CA2")
def test_gen_random_uuid_sin_extensiones(conexion_migrada) -> None:
    assert conexion_migrada.execute("SELECT gen_random_uuid()").fetchone()[0] is not None

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-001.CA5")
def test_marcar_actualizacion_fija_auditoria_y_revision(conexion_desechable) -> None:
    conexion_desechable.execute("CREATE TABLE abasto.demo (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), x int, creado_en timestamptz NOT NULL DEFAULT now(), actualizado_en timestamptz NOT NULL DEFAULT now(), actualizado_por uuid, revision integer NOT NULL DEFAULT 1); CREATE TRIGGER demo_marcar BEFORE UPDATE ON abasto.demo FOR EACH ROW EXECUTE FUNCTION app.marcar_actualizacion(); INSERT INTO abasto.demo (x) VALUES (1)")
    with conexion_desechable.transaction():
        conexion_desechable.execute("SELECT set_config('app.usuario_id', %s, true)", (str(USUARIO),))
        conexion_desechable.execute("UPDATE abasto.demo SET x = 2")
    assert conexion_desechable.execute("SELECT revision, actualizado_por, actualizado_en >= creado_en FROM abasto.demo").fetchone() == (2, USUARIO, True)

@pytest.mark.bd
def test_funciones_de_contexto_sin_contexto(conexion_migrada) -> None:
    assert conexion_migrada.execute("SELECT app.empresa_actual(), app.usuario_actual(), app.rol_actual(), app.es_plataforma(), app.acceso_soporte_actual()").fetchone() == (None, None, "ninguno", False, None)

@pytest.mark.bd
def test_marcar_actualizacion_sin_execute_publico(conexion_migrada) -> None:
    assert conexion_migrada.execute("SELECT has_function_privilege('anon', 'app.marcar_actualizacion()', 'EXECUTE')").fetchone() == (False,)

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-028.CA1")
def test_ida_y_vuelta_completa(base_vacia) -> None:
    aplicar_migraciones(base_vacia.migraciones); bajar_migraciones(base_vacia.migraciones, "base"); aplicar_migraciones(base_vacia.migraciones)

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-028.CA4")
def test_conexion_de_migraciones_fija_lock_timeout(base_vacia) -> None:
    with create_engine(url_sqlalchemy(base_vacia.migraciones)).connect() as conexion:
        preparar_conexion(conexion, int(valores_configuracion_semilla()["migracion_lock_timeout_segundos"]))
        assert conexion.exec_driver_sql("SELECT current_user, current_setting('lock_timeout')").one() == ("abasto_owner", "5s")

@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-012.CA6")
def test_migracion_que_falla_deja_la_revision_anterior(base_vacia, migraciones_con_revision_que_falla) -> None:
    ubicacion, cabeza_original = migraciones_con_revision_que_falla
    with pytest.raises(sqlalchemy.exc.DataError):
        aplicar_migraciones_desde(ubicacion, base_vacia.migraciones)
    assert revision_de(base_vacia.migraciones) == cabeza_original
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/migraciones/test_primera_revision.py -v`
Expected: un error de colección `ModuleNotFoundError: No module named 'abasto_api.ubicaciones'`.

- [ ] **Step 3: Escribir `env.py` y la primera revisión**

`env.py` toma la URL de `config.attributes["url"]` o de `BD_MIGRACIONES_URL` y crea el esquema `abasto AUTHORIZATION abasto_owner` si falta, porque Alembic crea su tabla antes de la primera revisión. Llama a `preparar_conexion(conexion, migracion_lock_timeout_segundos)` y configura `context.configure(version_table_schema="abasto", transaction_per_migration=True, include_schemas=True, include_object=<solo abasto>, compare_type=True, target_metadata=Base.metadata)`, con `from abasto_api.modelos import Base`.

La revisión hace esto, en este orden, con las sentencias escritas en `op.execute` (RF-BD-027.CA3 y CA7). Esta lista de GRANT es la fuente de la matriz inicial de la Tarea 6:

- Corre primero `ALTER DEFAULT PRIVILEGES FOR ROLE abasto_owner REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC`, para que ninguna función que cree después quede con `EXECUTE` para PUBLIC.
- Crea `app`, `better_auth` y `procrastinate` con `AUTHORIZATION abasto_owner` y corre `REVOKE ALL ON SCHEMA ... FROM PUBLIC`.
- Da `GRANT USAGE ON SCHEMA abasto, app` a `abasto_api` y `abasto_worker`, y `USAGE` sobre `better_auth` a `abasto_auth`.
- Da a `abasto_respaldo` (06 RF-SEG-002: "lectura de todo") `USAGE` sobre los cuatro esquemas y `SELECT` sobre todas sus tablas y secuencias, también por defecto (`ALTER DEFAULT PRIVILEGES FOR ROLE abasto_owner IN SCHEMA ... GRANT SELECT ON TABLES TO abasto_respaldo`, y lo mismo `ON SEQUENCES`). Lo usa el volcado de la Tarea 22.
- Crea los 7 dominios con el texto exacto de RF-BD-001.
- Crea las 5 funciones de contexto con el cuerpo exacto de la tabla de 07 RF-BD-004 (`LANGUAGE sql STABLE SET search_path = ''`, SECURITY INVOKER), les corre `REVOKE EXECUTE ... FROM PUBLIC` y les da `EXECUTE` a `abasto_api` y `abasto_worker`.
- Crea `app.marcar_actualizacion()` en plpgsql con `SET search_path = ''`, y le corre `REVOKE EXECUTE ... FROM PUBLIC`. Fija `actualizado_en = now()` y `actualizado_por = app.usuario_actual()`, y suma 1 a `revision`.
- Sobre `abasto.alembic_version` aplica `ENABLE` y `FORCE ROW LEVEL SECURITY`, con las políticas `alembic_version_migraciones` (`FOR ALL TO abasto_owner USING (true) WITH CHECK (true)`) y `alembic_version_lectura` (`FOR SELECT TO abasto_api, abasto_worker USING (true)`), y da `SELECT` a `abasto_api` y `abasto_worker` (decisión 11).

`downgrade` quita todo lo anterior salvo el esquema `abasto`, que guarda la versión.

- [ ] **Step 4: Agregar las migraciones a `bd_local` y a `levantar`, y las fixtures y ayudantes de Interfaces**

- [ ] **Step 5: Ver que pasan**

Run: `uv run python -m infra.local.levantar && uv run pytest apps/api/pruebas/migraciones/test_primera_revision.py -v`
Expected: `... (base abasto, revisión <rev>)` y `16 passed`.

- [ ] **Step 6: Commit**

**Aprobada por el fundador el 01-11-2026:** `migracion_lock_timeout_segundos` = 5 (decisión 9).

```bash
git add apps/api/alembic.ini apps/api/migraciones apps/api/src/abasto_api/ubicaciones.py apps/api/src/abasto_api/semilla.py apps/api/src/abasto_api/modelos infra/local apps/api/pruebas docs/requerimientos/00-convenciones-y-glosario.md docs/requerimientos/07-modelo-de-datos-y-api.md
git commit -m "feat(bd): primera migración con esquemas, dominios y funciones de contexto"
```

### Task 4: Tablas de referencia y su siembra

Cumple RF-BD-029.CA1, CA3 y CA4; RF-BD-001.CA2 (decisión 4), CA4 y CA7; RF-BD-027.CA3; RF-BD-028.CA3 (revisión aparte; decisión 16).

**Files:**
- Create: `apps/api/src/abasto_api/modelos/tipos.py`, `plataforma.py` (`Plan`, `ConfiguracionPlataforma`), `maestros.py` (`Feriado`) y `tecnicas.py` (`TransicionPermitida`); Modify: `modelos/__init__.py` (importa los modelos para registrarlos en `Base.metadata`)
- Create: `apps/api/migraciones/versions/20261101_1210_<rev>_tablas_referencia.py`, `apps/api/migraciones/versions/20261101_1220_<rev>_datos_referencia.py`
- Create: `apps/api/migraciones/datos/20261101_referencia/planes.json`, `transiciones.csv`, `feriados_cl.csv`; Modify: `configuracion_plataforma.json` (todas las claves)
- Create: `infra/sql/tablas_plataforma.txt` (una línea por tabla: `tabla<TAB>justificación`)
- Create: `apps/api/pruebas/utiles_especificacion.py`
- Modify: `apps/api/migraciones/utiles.py`; `apps/api/pruebas/utiles_bd.py` (ayudantes); `docs/requerimientos/00-convenciones-y-glosario.md` §8.6 (en `codigos_respaldo_2fa_cantidad`: "se siembra en B10 (C3)")
- Test: `apps/api/pruebas/datos_referencia/test_siembra.py`

**Interfaces:**
- Consumes: `base_migrada`, `base_desechable`, `conexion_migrada`, `conexion_desechable`, `aplicar_migraciones`, `url_sqlalchemy`, `Base` y `valores_configuracion_semilla` (Tarea 3).
- Produces:
  - Tipos de columna en `abasto_api/modelos/tipos.py`: `CANTIDAD`, `MONTO_CLP`, `FRACCION`, `DIAS_HABILES`, `DIAS_SEMANA`, `RUT` y `CORREO`, con la forma `postgresql.DOMAIN("<nombre>", <tipo base>, schema="abasto", create_type=False)`. Así `alembic check` no marca diferencias falsas.
  - Modelos con los nombres y columnas exactos de 07 §3.4.1 (`plan`, `configuracion_plataforma`), §3.4.2 (`feriado`) y §3.4.8 (`transicion_permitida`), con los bloques [AI] o [AE] que indica cada tabla. Cada modelo fija `__table_args__` como tupla, con sus CHECK (los de `feriado`) y al final `{"info": {"modulo": "plataforma" | "maestros" | "tecnicas"}}`; la Tarea 7 lo comprueba.
  - `apps/api/migraciones/utiles.py` (todas con `sqlalchemy.engine.Connection`): `insertar_si_no_existe(conexion, tabla: str, filas: Sequence[Mapping[str, object]]) -> int`, con `INSERT ... ON CONFLICT DO NOTHING`, que devuelve cuántas filas insertó; `sembrar_referencia(conexion) -> int`, la siembra que llama la revisión de datos con `op.get_bind()`; y `huella_de_referencia(conexion) -> str`, un `md5(string_agg(...))` ordenado de las cuatro tablas, sin las columnas de instante. El archivo de la revisión empieza con dígitos y no se puede importar.
  - `apps/api/pruebas/utiles_especificacion.py`: `CLAVES_EXCLUIDAS_C3 = frozenset({"codigos_respaldo_2fa_cantidad"})`; `claves_p_de_00(ruta: Path) -> set[str]`, que toma las filas de las tablas de §8.1 a §8.6 con "Dónde" = `P`, separa su primera celda en los tokens entre comillas invertidas (una fila puede traer varias claves) y suma todas las claves de §8.7, que son P por la regla de su párrafo; `transiciones_de_00(ruta: Path) -> set[tuple[str, str, str]]`, `entidades_canonicas(ruta: Path) -> set[str]` y `secciones_de_tablas_07(ruta: Path) -> dict[str, str]` (tabla → "3.4.N").
  - Ayudantes en `apps/api/pruebas/utiles_bd.py`: `plan_vigente(con: psycopg.Connection, codigo: str) -> SimpleNamespace` (la fila de mayor `vigente_desde`); `valores_vigentes(con: psycopg.Connection) -> dict[str, object]` (clave → valor vigente de `configuracion_plataforma`); y `tablas_insertadas_por_revisiones(ruta: Path) -> set[str]` (las tablas que nombran los `insertar_si_no_existe` y los `INSERT INTO abasto.<t>` de las revisiones).

- [ ] **Step 1: Escribir las pruebas que fallan**

```python
@pytest.mark.bd
@pytest.mark.criterio("RF-BD-029.CA1")
def test_planes_sembrados(conexion_migrada) -> None:
    gratis, pago = plan_vigente(conexion_migrada, "gratis"), plan_vigente(conexion_migrada, "pago")
    assert (gratis.limite_sucursales, gratis.limite_usuarios, gratis.limite_productos, gratis.ia_tope_mensual_usd, gratis.precio_mensual_clp) == (1, 2, 5000, Decimal("2.00"), Decimal("0"))
    assert gratis.onboarding_conversacional and not any((gratis.red_multisucursal, gratis.abastin_permanente, gratis.conectores, gratis.canales_mensajeria, gratis.cobro_en_linea))
    assert (pago.limite_sucursales, pago.limite_usuarios, pago.limite_productos, pago.ia_tope_mensual_usd, pago.precio_mensual_clp) == (16, 30, 50000, Decimal("30.00"), None)
    assert pago.red_multisucursal and pago.abastin_permanente and not any((pago.onboarding_conversacional, pago.conectores, pago.canales_mensajeria, pago.cobro_en_linea))

@pytest.mark.bd
@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-BD-029.CA1")
def test_configuracion_con_todas_las_claves_p(conexion_migrada) -> None:
    sembradas = valores_vigentes(conexion_migrada)
    assert {"bd_pool_api_max", "bd_pool_trabajador_max", "retencion_auditoria_meses"} <= claves_p_de_00(RUTA_00)
    assert set(sembradas) == claves_p_de_00(RUTA_00) - CLAVES_EXCLUIDAS_C3
    assert {k: sembradas[k] for k in ("api_pagina_defecto", "api_pagina_max", "bd_pool_api_max", "bd_pool_trabajador_max", "bd_timeout_api_segundos", "dependencia_antiguedad_min_dias_corridos")} == {"api_pagina_defecto": 50, "api_pagina_max": 500, "bd_pool_api_max": 10, "bd_pool_trabajador_max": 5, "bd_timeout_api_segundos": 15, "dependencia_antiguedad_min_dias_corridos": 14}

@pytest.mark.bd
@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-BD-029.CA1")
def test_transiciones_de_00(conexion_migrada) -> None:
    sembradas = set(conexion_migrada.execute("SELECT entidad, desde, hacia FROM abasto.transicion_permitida").fetchall())
    assert sembradas == transiciones_de_00(RUTA_00)
    assert {("orden_compra", "_nueva", "borrador"), ("orden_compra", "por_aprobar", "aprobada"), ("envio_correo", "en_cola", "suprimido_en_pruebas")} <= sembradas

@pytest.mark.bd
@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-BD-029.CA1")
def test_feriados_cubren_el_rango(conexion_migrada) -> None:
    minimo, maximo = conexion_migrada.execute("SELECT min(fecha), max(fecha) FROM abasto.feriado").fetchone()
    assert minimo == date(2024, 1, 1) and date(2027, 12, 25) <= maximo <= date(2027, 12, 31)
    assert conexion_migrada.execute("SELECT tipo FROM abasto.feriado WHERE fecha = '2026-09-18'").fetchone() == ("irrenunciable",)

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-029.CA3")
def test_siembra_dos_veces_da_lo_mismo(base_desechable) -> None:
    with create_engine(url_sqlalchemy(base_desechable.migraciones)).begin() as conexion:
        antes = huella_de_referencia(conexion)
        assert sembrar_referencia(conexion) == 0
        assert huella_de_referencia(conexion) == antes

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-001.CA4")
@pytest.mark.parametrize("sentencia", ["INSERT INTO abasto.feriado (fecha, nombre, tipo) VALUES ('2026-01-02', 'x', 'otro')", "INSERT INTO abasto.feriado (fecha, nombre, tipo, region_codigo) VALUES ('2026-01-02', 'x', 'nacional', 'CL-RM')"])
def test_restricciones_de_feriado(conexion_desechable, sentencia: str) -> None:
    with pytest.raises(psycopg.errors.CheckViolation):
        conexion_desechable.execute(sentencia)

@pytest.mark.criterio("RF-BD-029.CA4")
def test_migraciones_solo_siembran_referencia() -> None:
    assert tablas_insertadas_por_revisiones(RUTA_MIGRACIONES) <= {"plan", "configuracion_plataforma", "transicion_permitida", "feriado"}
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/datos_referencia -v`
Expected: `ModuleNotFoundError: No module named 'utiles_especificacion'`.

- [ ] **Step 3: Escribir los modelos y la revisión de tablas**

Cada tabla tiene las columnas de su especificación, `ENABLE` y `FORCE ROW LEVEL SECURITY`, la política `<tabla>_lectura_global FOR SELECT TO abasto_api, abasto_worker USING (true)` y `GRANT SELECT` a esos dos roles (decisión 2). `feriado` lleva su trigger `BEFORE UPDATE` de `app.marcar_actualizacion`. Todo va en la misma revisión (RF-BD-027.CA3). `tablas_plataforma.txt` recibe `alembic_version`, `plan`, `configuracion_plataforma`, `feriado` y `transicion_permitida`, cada una con su justificación.

- [ ] **Step 4: Compilar los datos y escribir la revisión de datos**

- `planes.json` lleva los valores de la prueba, con `vigente_desde = "2026-11-01T00:00:00-03:00"` y el motivo `"Versión inicial (07 RF-BD-029.CA1)"`.
- `configuracion_plataforma.json` lleva las claves de `claves_p_de_00(RUTA_00) - CLAVES_EXCLUIDAS_C3`, con su valor por defecto como JSON (una fila con varias claves trae sus valores separados por `;`, en el mismo orden). `correo_contacto_plataforma` y `enlace_agenda_externa` van con `null` y el motivo "pendiente del fundador".
- `transiciones.csv` se compila desde 00 §6.1 a §6.8. `(nueva)` se escribe `_nueva`, y la entidad es el nombre de la tabla de 07: `orden_compra`, `traslado`, `carga_archivo`, `corrida_motor`, `solicitud_plan_pago`, `acceso_soporte`, `empresa` y las de §6.8.
- `feriados_cl.csv` lleva las columnas `fecha,nombre,tipo,region_codigo,comuna`, desde el 2024-01-01 hasta el 2027-12-31 (`historia_ideal_meses` = 24 desde el 01-11-2026), compilado desde la fuente que elija el fundador.
- La revisión de datos ejecuta `RESET ROLE`, para insertar como `abasto_migraciones` con BYPASSRLS, y llama a `sembrar_referencia(op.get_bind())`. `transiciones_de_00` interpreta las tablas Desde/Hacia de §6.1 a §6.7 y la columna Estados de §6.8 (`→`, `↔`, `|`); las frases que no siguen ese patrón (la creación de `onboarding`) se listan a mano en la propia función.

**Requiere del fundador:** nombrar la fuente oficial de los feriados (02 RF-DAT-021.CA3). Hasta entonces, esta tarea no se une.

- [ ] **Step 5: Ver que pasan**

Run: `uv run python -m infra.local.levantar && uv run pytest apps/api/pruebas/datos_referencia apps/api/pruebas/migraciones -v`
Expected: `24 passed`.

- [ ] **Step 6: Commit**

```bash
git add apps/api/src/abasto_api/modelos apps/api/migraciones infra/sql/tablas_plataforma.txt apps/api/pruebas docs/requerimientos/00-convenciones-y-glosario.md
git commit -m "feat(bd): tablas de referencia con su siembra idempotente"
```

### Task 5: Batería de catálogo, estructura

Cumple RF-PRU-001.CA1 (RLS forzada y presencia de políticas; la expresión exacta va en D14), CA2, CA3 y CA7; RNF-BD-002.CA1, CA3 y CA4; RF-BD-001.CA1, CA3, CA7 y CA8; RF-BD-003.CA8 (RLS forzada en todo `abasto`). Adelanta 06 RF-PRU-003.CA7 (sin saltos ni inestables en `aislamiento`; ID de B1, se cierra allá).

**Files:**
- Create: `apps/api/pruebas/catalogo_bd.py`, `infra/sql/ids_externos.txt` (encabezado, sin filas)
- Create: `apps/api/pruebas/aislamiento/conftest.py` (convierte en falla toda prueba saltada, `xfail` o en `cuarentena` de esta carpeta)
- Test: `apps/api/pruebas/aislamiento/test_estructura.py`

**Interfaces:**
- Consumes: `conexion_migrada` y `conexion_desechable` (Tarea 3); `entidades_canonicas` y los modelos registrados en `Base.metadata` (Tarea 4); el plugin `pytester` (Tarea 1).
- Produces: `@dataclass(frozen=True, order=True) class Hallazgo: regla: str; objeto: str; detalle: str` y estas funciones, todas de la forma `(con: psycopg.Connection, ...) -> list[Hallazgo]`: `tablas_sin_rls_forzada(con)`, `tablas_sin_empresa_no_listadas(con, lista: Path)`, `empresa_id_mal_definida(con)`, `politicas_de_empresa_faltantes(con)`, `fks_sin_empresa(con)`, `columnas_id_sin_fk(con, entidades: set[str], externos: Path)`, `nombres_invalidos(con)`, `tipos_invalidos(con)` y `listas_en_texto(con, jsonb_declaradas: set[str])`. Además, `columnas_jsonb_de_modelos() -> set[str]` (`"tabla.columna"`).

- [ ] **Step 1: Escribir las pruebas que fallan**

Cada fila de la tabla da dos pruebas: `test_<funcion>_esquema_vigente`, con las marcas `bd` y `esquema_vigente`, que comprueba `== []` sobre `conexion_migrada`, y `test_<funcion>_detecta_<caso>`, con las marcas `bd` y `objetos_rotos`, que crea el objeto roto en `conexion_desechable` y comprueba los pares `(regla, objeto)` exactos.

```python
@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA1", "RNF-BD-002.CA1", "RF-BD-003.CA8")
def test_tablas_sin_rls_forzada_detecta_tabla_solo_activada(conexion_desechable) -> None:
    conexion_desechable.execute("CREATE TABLE abasto.demo_sin_rls (id uuid PRIMARY KEY); ALTER TABLE abasto.demo_sin_rls ENABLE ROW LEVEL SECURITY")
    assert [(h.regla, h.objeto) for h in tablas_sin_rls_forzada(conexion_desechable)] == [("rls_forzada", "abasto.demo_sin_rls")]
```

| Función | Objeto roto que crea la prueba | Pares esperados | Criterios |
|---|---|---|---|
| `tablas_sin_rls_forzada` | `abasto.demo_sin_rls` solo con `ENABLE` | `("rls_forzada", "abasto.demo_sin_rls")` | RF-PRU-001.CA1, RNF-BD-002.CA1, RF-BD-003.CA8 |
| `tablas_sin_empresa_no_listadas` | `abasto.demo_suelta (id uuid)` sin listar; una línea `plan` sin justificación en una lista temporal | `("tabla_sin_justificar", "abasto.demo_suelta")`, `("tabla_sin_justificar", "abasto.plan")` | RF-PRU-001.CA2, RNF-BD-002.CA1 |
| `empresa_id_mal_definida` | `abasto.empresa (id uuid PRIMARY KEY)` y `abasto.demo (id uuid PRIMARY KEY, empresa_id uuid DEFAULT gen_random_uuid())` | `("empresa_id_defecto", "abasto.demo")`, `("empresa_id_nulo", "abasto.demo")`, `("empresa_id_sin_fk", "abasto.demo")` | RF-PRU-001.CA3 (decisión 5) |
| `politicas_de_empresa_faltantes` | `abasto.demo (empresa_id uuid NOT NULL, sucursal_id uuid)` con RLS forzada y solo `demo_empresa`; en una segunda prueba (`..._detecta_sucursal_destino`), `abasto.demo (empresa_id uuid NOT NULL, sucursal_destino_id uuid)` con `demo_empresa`, `demo_soporte` y `demo_soporte_borra` | `("politica_faltante", "abasto.demo.demo_soporte")`, `("politica_faltante", "abasto.demo.demo_soporte_borra")`, `("politica_faltante", "abasto.demo.demo_sucursal")`; en la segunda, `("politica_faltante", "abasto.demo.demo_sucursal")` | RF-PRU-001.CA1, CA7 |
| `fks_sin_empresa` | `abasto.a` y `abasto.b` con `empresa_id`, y una FK `b(a_id) → a(id)` sin `empresa_id` | `("fk_sin_empresa", "abasto.b.b_a_id_fkey")` | RF-PRU-001.CA7, RNF-BD-002.CA1 |
| `columnas_id_sin_fk` | `abasto.demo (sucursal_id uuid)` sin FK; repetida con `demo.sucursal_id` en una `ids_externos.txt` temporal, que debe dar `[]` | `("id_sin_fk", "abasto.demo.sucursal_id")` | RF-PRU-001.CA7 |
| `nombres_invalidos` | `abasto."Demo"` y `abasto.demo (plazo_dias integer, "costoClp" integer)` | `("nombre_invalido", "abasto.Demo")`, `("nombre_invalido", "abasto.demo.costoClp")`, `("sufijo_dias_solo", "abasto.demo.plazo_dias")` | RF-BD-001.CA1, RNF-BD-002.CA3 |
| `tipos_invalidos` | `abasto.demo (costo_clp numeric, fecha_envio text, enviado_en timestamp)` | `("tipo_invalido", "abasto.demo.costo_clp")`, `("tipo_invalido", "abasto.demo.enviado_en")`, `("tipo_invalido", "abasto.demo.fecha_envio")` | RF-BD-001.CA3, CA7, RNF-BD-002.CA3 |
| `listas_en_texto` | `abasto.demo (datos json, extra jsonb, ventas_enero integer)` | `("jsonb_no_declarado", "abasto.demo.extra")`, `("lista_en_texto", "abasto.demo.datos")`, `("nombre_con_mes", "abasto.demo.ventas_enero")` | RF-BD-001.CA8, RNF-BD-002.CA3 |

```python
@pytest.mark.criterio("RF-PRU-003.CA7", "RNF-BD-002.CA4")
def test_aislamiento_no_admite_saltos(pytester) -> None:
    pytester.makeconftest((RAIZ_REPO / "apps/api/pruebas/aislamiento/conftest.py").read_text(encoding="utf-8"))
    pytester.makepyfile("import pytest\ndef test_x(): pytest.skip('x')\n")
    pytester.runpytest().assert_outcomes(failed=1)
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/aislamiento -v`
Expected: `ModuleNotFoundError: No module named 'catalogo_bd'`.

- [ ] **Step 3: Implementar `catalogo_bd.py` (estructura) y la `conftest.py` de aislamiento**

La `conftest.py` de aislamiento convierte en falla toda prueba bajo su carpeta que termine saltada, en `xfail` o en `cuarentena`, sin mirar el nombre de la carpeta (así funciona también copiada por `pytester`). Las consultas leen `pg_class` (`relrowsecurity`, `relforcerowsecurity`), `pg_policies`, `pg_constraint` (`contype = 'f'`, `conkey`), `pg_attribute` y `pg_attrdef` (`pg_get_expr`), e `information_schema.columns` (`domain_name`, `data_type`). Las reglas de tipo son: `_clp` → dominio `monto_clp`; `fecha_%` → `date`; `%_en` → `timestamp with time zone`; `_dias_habiles` → `dias_habiles` o `integer`; `_dias_corridos` → `integer`; `json` nunca. Los meses son `enero` a `diciembre` como palabra entre guiones bajos. `politicas_de_empresa_faltantes` exige `<t>_empresa`, `<t>_soporte` y `<t>_soporte_borra` cuando hay `empresa_id`, y `<t>_sucursal` cuando alguna columna calza con `^sucursal(_[a-z]+)?_id$` (06 RF-SEG-001.CA4: `sucursal_destino_id`, `sucursal_origen_id`).

- [ ] **Step 4: Ver que pasan**

Run: `uv run pytest apps/api/pruebas/aislamiento -v`
Expected: `20 passed` (9 funciones × 2, la segunda prueba de sucursal y la de saltos).

- [ ] **Step 5: Commit**

```bash
git add apps/api/pruebas/catalogo_bd.py apps/api/pruebas/aislamiento infra/sql/ids_externos.txt
git commit -m "test(aislamiento): batería de catálogo de estructura con objetos rotos"
```

### Task 6: Batería de catálogo, roles y privilegios

Cumple RF-PRU-001.CA1 (procesos sin rol dueño ni bypass), CA4, CA5 (ninguna fuera de §3.3.4; decisión 6) y CA6; RNF-BD-002.CA2; RF-BD-003.CA2, CA3, CA5, CA6 y CA8 (los siete roles); RF-SEG-008.CA2 y CA3; RF-ARQ-001.CA3. Adelanta RF-SEG-002.CA2, CA3 y CA6 (ID de B1; se cierra allá).

**Files:**
- Create: `infra/sql/matriz_grants.csv` (`rol,esquema,objeto,tipo,privilegio`, donde `tipo` es `esquema`, `tabla`, `secuencia`, `funcion` o `defecto`, y `objeto = *` vale para todos los objetos de ese tipo del esquema)
- Modify: `apps/api/pruebas/catalogo_bd.py`, `apps/api/pruebas/utiles_especificacion.py` (`funciones_puerta(ruta_07: Path) -> set[str]`, desde la primera columna de 07 §3.3.4)
- Test: `apps/api/pruebas/aislamiento/test_roles_y_privilegios.py`

**Interfaces:**
- Consumes: `Hallazgo`, las fixtures de la Tarea 3 y los objetos de las Tareas 3 y 4.
- Produces:
  - `@dataclass(frozen=True) class AtributosRol: inicia_sesion: bool; bypass: bool; superusuario: bool = False; crea_roles: bool = False; crea_bases: bool = False; miembro_de: frozenset[str] = frozenset(); solo_lectura: bool = False`.
  - `ROLES_ESPERADOS: dict[str, AtributosRol]` (la tabla de 06 RF-SEG-002, más la decisión 10).
  - `@dataclass(frozen=True) class FilaMatriz: rol: str; esquema: str; objeto: str; tipo: str; privilegio: str` y `leer_matriz(ruta: Path) -> set[FilaMatriz]`.
  - Funciones: `roles_con_atributos_indebidos(con, esperados: Mapping[str, AtributosRol])`, `objetos_de_roles(con, roles: Sequence[str])`, `privilegios_fuera_de_matriz(con, matriz: set[FilaMatriz], roles: Sequence[str])`, `funciones_definer_indebidas(con, permitidas: set[str])`, `vistas_indebidas(con)`, `privilegios_de_roles_supabase(con)` y `objetos_en_public(con)`, que ignora los objetos que dependen de una extensión (`pg_depend.deptype = 'e'`). `ROLES_COMPARADOS = ("abasto_owner", "abasto_migraciones", "abasto_api", "abasto_worker", "abasto_auth", "abasto_puerta", "abasto_respaldo", "anon", "authenticated")` (07 RF-BD-003.CA8). Para `abasto_owner` y `abasto_migraciones`, dueños por diseño, se comparan solo los privilegios sobre objetos que no son de `abasto_owner` ni de `abasto_puerta` y los privilegios por defecto `FOR ROLE` de cada uno. En la matriz, una fila `defecto` lleva en `rol` el beneficiario y en `objeto` el rol del `FOR ROLE`; su hallazgo se escribe `<beneficiario>:<esquema>:defecto(<rol dueño>):<privilegio>`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Siguen el mismo patrón de la Tarea 5. Los roles son globales del clúster, así que las pruebas de roles rotos crean un rol temporal `prueba_<hex8>` y lo borran al terminar, sin tocar nunca los roles de Abasto.

| Función | Objeto roto | Pares esperados | Criterios |
|---|---|---|---|
| `roles_con_atributos_indebidos` | Rol temporal `LOGIN BYPASSRLS`, evaluado con `{temporal: ROLES_ESPERADOS["abasto_api"]}`; otro, miembro de `abasto_owner` | `("atributo_rol", "<temporal>.bypass")`, `("miembro_indebido", "<temporal>.abasto_owner")` | RF-PRU-001.CA4, RF-SEG-002.CA2, RF-BD-003.CA3 |
| `objetos_de_roles` | Rol temporal dueño de `abasto.demo` | `("dueno_indebido", "abasto.demo")` | RF-PRU-001.CA4, RF-BD-003.CA2 |
| `privilegios_fuera_de_matriz` | `GRANT DELETE ON abasto.plan TO abasto_api`; `REVOKE SELECT ON abasto.feriado FROM abasto_worker`. En una segunda prueba (`..._detecta_defecto_de_migraciones`): `ALTER DEFAULT PRIVILEGES FOR ROLE abasto_migraciones IN SCHEMA abasto GRANT SELECT ON TABLES TO abasto_api` | `("privilegio_fuera_de_matriz", "abasto_api:abasto.plan:DELETE")`, `("privilegio_faltante", "abasto_worker:abasto.feriado:SELECT")`; en la segunda, `("privilegio_fuera_de_matriz", "abasto_api:abasto:defecto(abasto_migraciones):SELECT")` | RF-BD-003.CA5, CA8, RNF-BD-002.CA2, RF-SEG-002.CA3 |
| `funciones_definer_indebidas` | `app.demo()` `SECURITY DEFINER` sin `search_path` y de `abasto_owner` | `("definer_dueno", "app.demo")`, `("definer_no_permitida", "app.demo")`, `("definer_sin_search_path", "app.demo")` | RF-PRU-001.CA5, RNF-BD-002.CA2 |
| `vistas_indebidas` | `abasto.v_demo` sin `security_invoker`; `abasto.mv_demo` materializada | `("vista_materializada", "abasto.mv_demo")`, `("vista_sin_security_invoker", "abasto.v_demo")` | RF-PRU-001.CA5, RNF-BD-002.CA2 |
| `privilegios_de_roles_supabase` | `GRANT USAGE ON SCHEMA abasto TO anon`; `ALTER DEFAULT PRIVILEGES FOR ROLE abasto_owner IN SCHEMA app GRANT EXECUTE ON FUNCTIONS TO authenticated` | `("privilegio_supabase", "anon:abasto:USAGE")`, `("privilegio_supabase", "authenticated:app:defecto:EXECUTE")` | RF-PRU-001.CA6, RF-BD-003.CA6, RF-SEG-008.CA3 |
| `objetos_en_public` | `public.demo (id int)`; en una segunda prueba (`..._ignora_extensiones`), además `CREATE EXTENSION citext WITH SCHEMA public` | `("objeto_en_public", "public.demo")` en las dos | RF-SEG-008.CA2 |

```python
@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-003.CA5", "RF-SEG-002.CA3", "RF-ARQ-001.CA3")
def test_roles_en_ejecucion_no_cruzan_esquemas(conexion_migrada) -> None:
    filas = leer_matriz(RAIZ_REPO / "infra/sql/matriz_grants.csv")
    assert not {f for f in filas if f.rol in ("abasto_api", "abasto_worker") and f.esquema == "better_auth"}
    assert not {f for f in filas if f.rol == "abasto_auth" and f.esquema in ("abasto", "app")}
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/aislamiento/test_roles_y_privilegios.py -v`
Expected: `ImportError: cannot import name 'roles_con_atributos_indebidos'`.

- [ ] **Step 3: Implementar las reglas y escribir la matriz**

Los privilegios efectivos se calculan con `has_schema_privilege`, `has_table_privilege`, `has_sequence_privilege` y `has_function_privilege`, que cuentan PUBLIC y la herencia, sobre todos los objetos de `abasto`, `app`, `better_auth` y `procrastinate` para `ROLES_COMPARADOS`; `pg_default_acl` da las filas `defecto`. La matriz inicial tiene exactamente los GRANT que escriben las revisiones de las Tareas 3 y 4, sin repetirlos aquí.

- [ ] **Step 4: Ver que pasan**

Run: `uv run pytest apps/api/pruebas/aislamiento -v`
Expected: `37 passed` (los 20 de la Tarea 5, 7 funciones × 2, las dos segundas pruebas y `test_roles_en_ejecucion_no_cruzan_esquemas`).

- [ ] **Step 5: Commit**

```bash
git add infra/sql/matriz_grants.csv apps/api/pruebas
git commit -m "test(aislamiento): batería de roles, privilegios y superficie de Supabase"
```

### Task 7: Pruebas de migraciones y deriva

Cumple RF-PRU-008.CA1, CA2 y CA3 (ajustado por D6); RNF-BD-001.CA1, CA2 y CA4 (decisión 7); RF-BD-027.CA2, CA3, CA4, CA6 y CA7; RF-BD-028.CA6; RF-ARQ-012.CA1 y CA3. RF-PRU-008.CA4 va en D14.

**Files:**
- Create: `apps/api/pruebas/catalogo/campos_requeridos.txt` (`tabla.columna`, con los campos de 00 §5 de las cuatro tablas de referencia)
- Create: `infra/ci/compatibilidad_anterior.py`, `infra/ci/revisiones.py`
- Modify: `infra/ci/importaciones.py` (`llamadas_a`); `apps/api/pruebas/utiles_bd.py` (ayudantes); `apps/api/pruebas/conftest.py` (modo `BD_OBJETIVO_URL`)
- Modify: `docs/requerimientos/07-modelo-de-datos-y-api.md`: RNF-BD-001.CA2 (`apps/api/src/abasto_api/modelos/`), CA4 (`apps/api/pruebas/catalogo/campos_requeridos.txt`, más la regla de crecimiento por bloque) y RF-BD-029.CA4 (`apps/api/pruebas/datos/`). Se citan las decisiones 1 y 7
- Test: `apps/api/pruebas/migraciones/test_deriva.py`, `infra/ci/pruebas/test_compatibilidad_anterior.py`

**Interfaces:**
- Consumes: `aplicar_migraciones`, `bajar_migraciones`, `crear_base`, `urls_base`, `revision_de`, `config_alembic`, `base_vacia`, `base_migrada`, `conexion_migrada`, `Base.metadata` y `secciones_de_tablas_07`.
- Produces:
  - `infra/ci/compatibilidad_anterior.py`: `referencia_anterior(etiquetas: Sequence[str], base: str) -> str`, que devuelve la etiqueta más nueva que calza con `^v\d{4}\.\d{2}\.\d+$`, o `base` si no hay ninguna (D6); `preparar_base_objetivo(url_admin: str, ubicacion: Path = RUTA_MIGRACIONES) -> UrlsBase`, que crea `abasto_compat_<hex8>` y la migra con las migraciones de la rama; `comando_de_compatibilidad(worktree: Path, urls: UrlsBase) -> tuple[list[str], dict[str, str]]`, que arma `uv run pytest apps/api/pruebas --ignore=apps/api/pruebas/aislamiento --ignore=apps/api/pruebas/migraciones -m "not objetos_rotos and not cabeza_propia"` (las pruebas de la API de la referencia, RF-PRU-008.CA3) con `BD_OBJETIVO_URL=urls.migraciones` en el entorno; y la CLI `uv run python -m infra.ci.compatibilidad_anterior --base <ref>`, que crea un worktree de esa referencia en una carpeta temporal y corre ese comando. Si la `conftest.py` de la referencia no menciona `BD_OBJETIVO_URL`, sale con 1 y `La referencia <ref> no admite BD_OBJETIVO_URL`.
  - Modo `BD_OBJETIVO_URL` de `apps/api/pruebas/conftest.py`: con esa variable (una URL de `abasto_migraciones`), `base_migrada` toma esa base como plantilla, sin crearla ni migrarla, y se deseleccionan las pruebas `objetos_rotos`. Si la URL no es de `127.0.0.1` (Tarea 22), `conexion_migrada` se conecta directo a ella y solo corren las pruebas `esquema_vigente`.
  - `infra/ci/revisiones.py`: `revisiones_sin_ddl_explicito(ruta: Path) -> list[tuple[str, str]]` (una revisión con el borrador del autogenerado, o que crea una tabla con `empresa_id` sin `ENABLE` y `FORCE ROW LEVEL SECURITY`, `CREATE POLICY` y `GRANT` en sus `op.execute`) y `checks_reemplazados_sin_not_valid(ruta: Path) -> list[tuple[str, str]]` (una revisión que borra y vuelve a crear un CHECK sin `NOT VALID` y `VALIDATE CONSTRAINT`).
  - Ayudantes en `apps/api/pruebas/utiles_bd.py`: `ultima_revision() -> ModuleType` (el módulo de la cabeza); `campos_requeridos(ruta: Path) -> set[str]`; `columnas_de_abasto(con: psycopg.Connection) -> set[str]` (`tabla.columna`).
  - El atributo de módulo `IRREVERSIBLE: str` (la justificación) en una revisión que no se puede bajar.

- [ ] **Step 1: Escribir las pruebas que fallan**

```python
@pytest.mark.bd
@pytest.mark.cabeza_propia
@pytest.mark.criterio("RNF-BD-001.CA1", "RF-PRU-008.CA1")
def test_alembic_check_sin_diferencias(base_migrada) -> None:
    command.check(config_alembic(base_migrada.migraciones))  # lanza AutogenerateDiffsDetected si hay deriva

@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-BD-027.CA2")
def test_una_sola_cabeza_y_sin_revisiones_de_union() -> None:
    guion = ScriptDirectory.from_config(Config(str(RUTA_ALEMBIC_INI)))
    assert len(guion.get_heads()) == 1
    assert all(not isinstance(r.down_revision, tuple) for r in guion.walk_revisions())

@pytest.mark.criterio("RF-BD-027.CA6", "RF-BD-027.CA4", "RF-ARQ-012.CA1")
def test_create_all_y_upgrade_solo_fuera_del_codigo() -> None:
    assert llamadas_a(RAIZ_REPO / "apps/api/src", ("create_all", "upgrade")) == []
    assert llamadas_a(RAIZ_REPO / "packages/engine/src", ("create_all",)) == []

@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-008.CA2")
def test_baja_y_sube_la_ultima(base_vacia) -> None:
    aplicar_migraciones(base_vacia.migraciones)
    if not getattr(ultima_revision(), "IRREVERSIBLE", None):
        bajar_migraciones(base_vacia.migraciones, "-1"); aplicar_migraciones(base_vacia.migraciones)

@pytest.mark.bd
@pytest.mark.criterio("RNF-BD-001.CA4")
def test_campos_requeridos_existen(conexion_migrada) -> None:
    assert campos_requeridos(RAIZ_REPO / "apps/api/pruebas/catalogo/campos_requeridos.txt") - columnas_de_abasto(conexion_migrada) == set()

@pytest.mark.criterio("RNF-BD-001.CA2")
def test_modelos_por_grupo_de_07() -> None:
    grupos = {"3.4.1": "plataforma", "3.4.2": "maestros", "3.4.3": "cargas", "3.4.4": "compras", "3.4.5": "motor", "3.4.6": "abastin", "3.4.7": "indicadores", "3.4.8": "tecnicas", "3.4.9": "operacion"}
    secciones = secciones_de_tablas_07(RUTA_07)
    for tabla in Base.metadata.sorted_tables:
        assert tabla.info["modulo"] == grupos[secciones[tabla.name]], tabla.name

@pytest.mark.criterio("RF-BD-027.CA3", "RF-BD-027.CA7")
def test_revisiones_con_ddl_explicito(tmp_path: Path) -> None:
    assert revisiones_sin_ddl_explicito(RUTA_MIGRACIONES / "versions") == []
    (tmp_path / "r.py").write_text('op.execute("CREATE TABLE abasto.demo (id uuid PRIMARY KEY, empresa_id uuid NOT NULL); ALTER TABLE abasto.demo ENABLE ROW LEVEL SECURITY")\n')
    (tmp_path / "s.py").write_text("# ### commands auto generated by Alembic - please adjust! ###\n")
    assert revisiones_sin_ddl_explicito(tmp_path) == [("r.py", "abasto.demo: falta FORCE ROW LEVEL SECURITY, CREATE POLICY y GRANT"), ("s.py", "trae el borrador del autogenerado")]

@pytest.mark.criterio("RF-BD-028.CA6")
def test_ampliar_enumeracion_usa_not_valid(tmp_path: Path) -> None:
    assert checks_reemplazados_sin_not_valid(RUTA_MIGRACIONES / "versions") == []
    (tmp_path / "r.py").write_text('op.execute("ALTER TABLE abasto.feriado DROP CONSTRAINT feriado_tipo_check, ADD CONSTRAINT feriado_tipo_check CHECK (tipo IN (\'nacional\', \'regional\', \'irrenunciable\', \'otro\'))")\n')
    assert checks_reemplazados_sin_not_valid(tmp_path) == [("r.py", "feriado_tipo_check: falta NOT VALID y VALIDATE CONSTRAINT")]

# infra/ci/pruebas/test_compatibilidad_anterior.py
@pytest.mark.criterio("RF-PRU-008.CA3")
def test_referencia_anterior() -> None:
    assert referencia_anterior([], "origin/main") == "origin/main"
    assert referencia_anterior(["v2027.01.1", "v2027.02.1", "otra"], "origin/main") == "v2027.02.1"

@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-008.CA3", "RF-ARQ-012.CA3")
def test_compatibilidad_usa_el_esquema_nuevo(tmp_path: Path) -> None:
    urls = preparar_base_objetivo(os.environ["BD_ADMIN_URL"])
    assert revision_de(urls.migraciones) == ScriptDirectory.from_config(Config(str(RUTA_ALEMBIC_INI))).get_current_head()
    argumentos, entorno = comando_de_compatibilidad(tmp_path, urls)
    assert entorno["BD_OBJETIVO_URL"] == urls.migraciones and "not objetos_rotos and not cabeza_propia" in argumentos
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/migraciones/test_deriva.py infra/ci/pruebas/test_compatibilidad_anterior.py -v`
Expected: `ImportError: cannot import name 'llamadas_a'` y `ModuleNotFoundError: No module named 'infra.ci.compatibilidad_anterior'`.

- [ ] **Step 3: Implementar los utilitarios, el archivo de campos, el modo `BD_OBJETIVO_URL` y `compatibilidad_anterior`**

`llamadas_a(raiz, nombres) -> list[tuple[str, str]]` recorre el AST buscando llamadas `<algo>.<nombre>(`. Va en `infra/ci/importaciones.py`, junto a `importaciones_prohibidas`.

- [ ] **Step 4: Ver que pasan**

Run: `uv run pytest apps/api/pruebas/migraciones infra/ci/pruebas/test_compatibilidad_anterior.py -v`
Expected: `26 passed` (16 de la Tarea 3, 8 de `test_deriva.py` y 2 de compatibilidad).

- [ ] **Step 5: Commit**

```bash
git add apps/api/pruebas infra/ci docs/requerimientos/07-modelo-de-datos-y-api.md
git commit -m "test(migraciones): deriva, cabeza única, ida y vuelta y compatibilidad"
```

- [ ] **Step 6: Ensayar la compatibilidad con el commit de la rama**

`main` todavía no trae el modo `BD_OBJETIVO_URL`, así que el primer ensayo usa la propia rama. Una vez unida esta tarea, la referencia es `main`.
Run: `uv run python -m infra.ci.compatibilidad_anterior --base HEAD`
Expected: la última línea `Compatibilidad con HEAD: pruebas en verde contra el esquema nuevo`.

### Task 8: Configuración y secretos

Cumple RF-SEG-014.CA2, CA4, CA5 y CA6 (runbook); RF-ARQ-002.CA4; RNF-SEG-001.CA2 (D11); RF-SEG-008.CA7 (tabla de cuentas, que se llena en la Fase B). Adelanta RF-SEG-002.CA5 (ningún proceso se conecta con `postgres`, `service_role`, `anon` ni `authenticated`; ID de B1, se cierra allá).

**Files:**
- Create: `apps/api/src/abasto_api/config.py`
- Create: `docs/operacion/secretos.md` (dos tablas: "Secretos", con nombre, pieza, ambiente, dueño y última rotación, sin valores; y "Cuentas del fundador", con servicio, 2FA y fecha de comprobación; más el riesgo aceptado de D5, con el texto de D5: cualquier flujo de cualquier rama puede leer los secretos de repositorio), `docs/runbooks/rotar-secreto.md` (pasos para cada secreto, plazo ≤ 24 h ante sospecha, rotación cada `secreto_rotacion_meses` (12), el caso de `CLIENTE_REF_CLAVE_HMAC` y, para las claves de los roles, el verificador SCRAM de `infra/local/scram.py`)
- Modify: `apps/api/pyproject.toml` (pydantic-settings); `apps/api/pruebas/utiles_especificacion.py` (`tabla_markdown`)
- Modify: `docs/requerimientos/06-arquitectura-seguridad-y-rnf.md` RF-SEG-014: fila "`CURSOR_CLAVE_HMAC`: firma del cursor de 07 RF-API-004.CA4 · API · Pruebas, producción" (rota cada `secreto_rotacion_meses`). Se cita la decisión 12
- Test: `apps/api/pruebas/unitarias/test_config.py`

**Interfaces:**
- Consumes: `RUTA_ENV_EJEMPLO` (Tarea 3) y `.env.example` (Tarea 2).
- Produces:
  - `class Configuracion(BaseSettings)`, con `ambiente: Literal["local", "ci", "pruebas", "produccion"]` (`ABASTO_AMBIENTE`), `version: str` (`ABASTO_VERSION` o `RENDER_GIT_COMMIT`), `bd_api_url: SecretStr` (`BD_API_URL`), `bd_trabajador_url: SecretStr` (`BD_TRABAJADOR_URL`), `cursor_clave_hmac: SecretStr` (`CURSOR_CLAVE_HMAC`, mínimo 32 caracteres), `sentry_dsn: SecretStr | None` (`SENTRY_DSN_API`, obligatorio en `pruebas` y `produccion`) y `trabajador_en_proceso: bool` (`TRABAJADOR_EN_PROCESO`, `si` o `no`).
  - `class ErrorConfiguracion(Exception)`, con los atributos `variable: str` y `motivo: str`.
  - `cargar_configuracion(entorno: Mapping[str, str] | None = None, ruta_ejemplo: Path = RUTA_ENV_EJEMPLO) -> Configuracion`.
  - `SECRETOS: frozenset[str]`, los nombres de las variables con `SecretStr`.
  - `cargar_configuracion(None)` lee solo `os.environ`; nunca un archivo `.env`.
  - `apps/api/pruebas/utiles_especificacion.py`: `tabla_markdown(ruta: Path, titulo: str) -> list[dict[str, str]]` (la primera tabla bajo el encabezado `titulo`); y en `test_config.py`, el ayudante `ejemplo_vacio(tmp_path) -> Path` (un `.env.example` con todos los valores vacíos).

- [ ] **Step 1: Escribir las pruebas que fallan**

```python
BASE = {"ABASTO_AMBIENTE": "local", "ABASTO_VERSION": "abc1234", "BD_API_URL": "postgresql://abasto_api:x@127.0.0.1:5432/abasto", "BD_TRABAJADOR_URL": "postgresql://abasto_worker:y@127.0.0.1:5432/abasto", "CURSOR_CLAVE_HMAC": "k" * 40, "TRABAJADOR_EN_PROCESO": "no"}

@pytest.mark.criterio("RF-SEG-014.CA4")
def test_falta_un_secreto(tmp_path: Path) -> None:
    with pytest.raises(ErrorConfiguracion, match="Falta la variable de entorno CURSOR_CLAVE_HMAC"):
        cargar_configuracion({k: v for k, v in BASE.items() if k != "CURSOR_CLAVE_HMAC"}, ejemplo_vacio(tmp_path))

@pytest.mark.criterio("RF-SEG-014.CA4")
def test_secreto_igual_al_ejemplo(tmp_path: Path) -> None:
    ejemplo = tmp_path / ".env.example"; ejemplo.write_text("CURSOR_CLAVE_HMAC=" + "k" * 40 + "\n")
    with pytest.raises(ErrorConfiguracion, match="CURSOR_CLAVE_HMAC tiene el valor de ejemplo de .env.example"):
        cargar_configuracion(BASE, ejemplo)

@pytest.mark.criterio("RF-SEG-014.CA4")
def test_secretos_sin_valor_por_defecto() -> None:
    assert all(Configuracion.model_fields[c].is_required() for c in ("bd_api_url", "bd_trabajador_url", "cursor_clave_hmac"))

@pytest.mark.criterio("RNF-SEG-001.CA2", "RF-ARQ-006.CA4")
def test_pruebas_exige_verify_full(tmp_path: Path) -> None:
    entorno = BASE | {"ABASTO_AMBIENTE": "pruebas", "SENTRY_DSN_API": "https://k@o1.ingest.us.sentry.io/1"}
    with pytest.raises(ErrorConfiguracion, match="BD_API_URL debe usar sslmode=verify-full en el ambiente pruebas"):
        cargar_configuracion(entorno, ejemplo_vacio(tmp_path))
    seguras = {k: entorno[k] + "?sslmode=verify-full&sslrootcert=infra/certificados/supabase-pruebas.crt" for k in ("BD_API_URL", "BD_TRABAJADOR_URL")}
    assert cargar_configuracion(entorno | seguras, ejemplo_vacio(tmp_path)).ambiente == "pruebas"

@pytest.mark.criterio("RF-SEG-014.CA5", "RF-SEG-002.CA5")
def test_cada_pieza_con_su_rol(tmp_path: Path) -> None:
    with pytest.raises(ErrorConfiguracion, match="BD_TRABAJADOR_URL debe conectarse con abasto_worker"):
        cargar_configuracion(BASE | {"BD_TRABAJADOR_URL": BASE["BD_API_URL"]}, ejemplo_vacio(tmp_path))
    for usuario in ("postgres", "service_role", "anon", "authenticated"):
        with pytest.raises(ErrorConfiguracion, match="BD_API_URL debe conectarse con abasto_api"):
            cargar_configuracion(BASE | {"BD_API_URL": f"postgresql://{usuario}:x@127.0.0.1:5432/abasto"}, ejemplo_vacio(tmp_path))
    pooler = BASE | {"BD_API_URL": "postgresql://abasto_api.ref123:x@h:5432/postgres", "BD_TRABAJADOR_URL": "postgresql://abasto_worker.ref123:y@h:5432/postgres"}
    assert cargar_configuracion(pooler, ejemplo_vacio(tmp_path))

@pytest.mark.criterio("RF-ARQ-002.CA4")
def test_env_ejemplo_sin_valores() -> None:
    assert {k: v for k, v in leer_env(RUTA_ENV_EJEMPLO).items() if v} == {}

@pytest.mark.criterio("RF-SEG-014.CA2")
def test_secretos_md_lista_todo_sin_valores() -> None:
    filas = tabla_markdown(RAIZ_REPO / "docs/operacion/secretos.md", "Secretos")
    nombres = {f["Nombre"].strip("`") for f in filas}
    assert SECRETOS | NOMBRES_DE_DESPLIEGUE <= nombres
    assert not any(re.search(r"://|[A-Za-z0-9_\-]{24,}", c) for f in filas for c in f.values())

NOMBRES_DE_DESPLIEGUE = {"BD_MIGRACIONES_PRUEBAS_URL", "BD_RESPALDO_PRUEBAS_URL", "RENDER_GANCHO_PRUEBAS", "VERCEL_TOKEN", "HASHES_PROHIBIDOS", "BD_CLAVE_ABASTO_MIGRACIONES", "BD_CLAVE_ABASTO_API", "BD_CLAVE_ABASTO_WORKER", "BD_CLAVE_ABASTO_AUTH", "BD_CLAVE_ABASTO_RESPALDO"}

@pytest.mark.criterio("RF-SEG-014.CA6")
def test_runbook_cubre_cada_secreto() -> None:
    runbook = (RAIZ_REPO / "docs/runbooks/rotar-secreto.md").read_text(encoding="utf-8")
    assert all(n in runbook for n in SECRETOS | NOMBRES_DE_DESPLIEGUE | {"CLIENTE_REF_CLAVE_HMAC", "secreto_rotacion_meses", "24 h"})
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/unitarias/test_config.py -v`
Expected: `ModuleNotFoundError: No module named 'abasto_api.config'`.

- [ ] **Step 3: Implementar `cargar_configuracion`, `secretos.md` y el runbook**

Los mensajes se escriben exactamente como en las pruebas. El usuario se lee de la URL con `urllib.parse`, sin el sufijo `.<project_ref>`.

- [ ] **Step 4: Ver que pasan**

Run: `uv run pytest apps/api/pruebas/unitarias/test_config.py -v`
Expected: `8 passed`.

- [ ] **Step 5: Commit**

```bash
git add apps/api/src/abasto_api/config.py apps/api/pyproject.toml uv.lock docs/operacion/secretos.md docs/runbooks/rotar-secreto.md apps/api/pruebas docs/requerimientos/06-arquitectura-seguridad-y-rnf.md
git commit -m "feat(api): configuración que rechaza secretos faltantes o de ejemplo"
```

### Task 9: Adaptador de base

Cumple RF-ARQ-006.CA1 (rol por pieza; el pooler se prueba en la Tarea 25), CA3 y CA5 (la parte de la API y de los pools; la lectura del motor va en D14); RF-BD-003.CA4; RF-BD-027.CA5 (lectura de la revisión); RF-ARQ-002.CA3 (adaptador compartido). Adelanta RF-SEG-003.CA4 (regla de análisis estático; ID de B1, se cierra allá).

**Files:**
- Create: `apps/api/src/abasto_api/bd/__init__.py`, `apps/api/src/abasto_api/bd/adaptador.py`, `apps/api/src/abasto_api/bd/revision.py`, `apps/api/src/abasto_api/claves.py`
- Modify: `apps/api/pyproject.toml` (sqlalchemy[asyncio], psycopg[binary], alembic); `infra/local/bd_local.py` (importa `url_sqlalchemy` del adaptador); `apps/api/pruebas/conftest.py` (fixtures)
- Test: `apps/api/pruebas/bd/test_adaptador.py`, `apps/api/pruebas/calidad/test_regla_sesiones.py`

**Interfaces:**
- Consumes: `Configuracion` (Tarea 8); `valores_configuracion_semilla` (Tarea 3) y las claves que la Tarea 4 siembra en `configuracion_plataforma`; `base_migrada` y `base_desechable` (Tarea 3).
- Produces:
  - `url_sqlalchemy(url: str) -> str`.
  - `fabrica_de_bucle() -> asyncio.AbstractEventLoop`, que devuelve `asyncio.SelectorEventLoop()` si `sys.platform == "win32"` y `asyncio.new_event_loop()` en los demás. Todo `asyncio.run` del proyecto usa `loop_factory=fabrica_de_bucle`, y todo `TestClient` de las pruebas se crea con `backend_options={"loop_factory": fabrica_de_bucle}`.
  - `@dataclass(frozen=True) class Motores: api: AsyncEngine; trabajador: AsyncEngine` y `crear_motores(config: Configuracion, claves: ClavesPlataforma) -> Motores`. Usa `pool_size` = `bd_pool_api_max` y `bd_pool_trabajador_max`, `max_overflow=0` y un evento `connect` que ejecuta `SET statement_timeout = '<bd_timeout_api_segundos>s'` (solo en la API) y `SET idle_in_transaction_session_timeout = '60s'` (en ambos). Son tiempos de espera, no datos de contexto (RF-ARQ-006.CA3).
  - `class ErrorRolIndebido(Exception)` y `class ErrorBaseInalcanzable(Exception)`.
  - `async def verificar_rol(motor: AsyncEngine, rol_esperado: str) -> None`.
  - `async def revision_actual(motor: AsyncEngine) -> str | None`.
  - `async def base_responde(motor: AsyncEngine) -> bool`.
  - `async def leer_claves_plataforma(motor: AsyncEngine, nombres: Sequence[str]) -> dict[str, object]` (la fila de mayor `vigente_desde` ≤ `now()`).
  - `bd/revision.py`: `cabeza_esperada() -> str`.
  - `claves.py`: `class ClavesPlataforma(BaseModel)` con `api_pagina_defecto`, `api_pagina_max`, `bd_pool_api_max`, `bd_pool_trabajador_max`, `bd_timeout_api_segundos`, `motor_concurrencia_por_instancia` y `cargas_concurrencia_por_instancia`, todos `int`; `ClavesPlataforma.por_defecto() -> ClavesPlataforma` (desde la semilla) y `con_valores(self, valores: Mapping[str, object]) -> ClavesPlataforma`.
  - Regla: solo `abasto_api/bd/adaptador.py` puede usar `create_async_engine`, `create_engine`, `async_sessionmaker`, `sessionmaker`, `AsyncSession(`, `Session(`, `psycopg.connect`, `AsyncConnection.connect` y `PsycopgConnector`. La Tarea 14 agrega allí el conector del trabajador. B1 agrega `sesion_de_empresa(contexto)` y `sesion_de_plataforma(contexto)` en el mismo módulo. `usos_de_conexion_fuera_del_adaptador(raiz: Path) -> list[tuple[str, str]]` y `contexto_de_sesion(raiz: Path) -> list[tuple[str, int]]` (un `SET app.` o un `set_config(..., false)` en el código de `abasto_api`) van en `infra/ci/importaciones.py`.
  - Fixtures nuevas de `conftest.py`: `config_migrada` (una `Configuracion` hacia `base_migrada`); `motores_migrados` (async y de sesión: `crear_motores(config_migrada, ClavesPlataforma.por_defecto())`, que al terminar llama a `await motor.dispose()` en los dos); `rol_temporal_dueno` (un rol de inicio de sesión temporal, dueño de `abasto.demo` en `base_desechable`, con `.nombre` y `.url`); y el ayudante `motor_de(rol) -> AsyncEngine`.

- [ ] **Step 1: Escribir las pruebas que fallan**

```python
@pytest.mark.bd
@pytest.mark.criterio("RF-BD-003.CA4")
async def test_verificar_rol_acepta_el_rol_esperado(motores_migrados) -> None:
    await verificar_rol(motores_migrados.api, "abasto_api"); await verificar_rol(motores_migrados.trabajador, "abasto_worker")

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-003.CA4")
async def test_verificar_rol_rechaza_otro_rol(base_migrada) -> None:
    with pytest.raises(ErrorRolIndebido, match="se esperaba abasto_api y la conexión es abasto_migraciones"):
        await verificar_rol(create_async_engine(url_sqlalchemy(base_migrada.migraciones)), "abasto_api")

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-003.CA4")
async def test_verificar_rol_rechaza_rol_dueno(base_desechable, rol_temporal_dueno) -> None:
    with pytest.raises(ErrorRolIndebido, match="es dueño de abasto.demo"):
        await verificar_rol(motor_de(rol_temporal_dueno), rol_temporal_dueno.nombre)

@pytest.mark.criterio("RF-BD-003.CA4")
async def test_base_inalcanzable_es_otro_error() -> None:
    with pytest.raises(ErrorBaseInalcanzable):
        await verificar_rol(create_async_engine("postgresql+psycopg://abasto_api:x@127.0.0.1:1/abasto"), "abasto_api")

@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-006.CA1")
async def test_bucle_compatible_con_psycopg(base_migrada) -> None:
    assert sys.platform != "win32" or isinstance(asyncio.get_running_loop(), asyncio.SelectorEventLoop)
    async with await psycopg.AsyncConnection.connect(base_migrada.api) as c:
        assert (await (await c.execute("SELECT current_user")).fetchone()) == ("abasto_api",)

@pytest.mark.bd
@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-BD-027.CA5")
async def test_revision_actual_igual_a_la_cabeza(motores_migrados) -> None:
    assert await revision_actual(motores_migrados.api) == cabeza_esperada()

@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-006.CA5")
async def test_tiempos_y_pools(motores_migrados) -> None:
    async with motores_migrados.api.connect() as c:
        assert (await c.exec_driver_sql("SELECT current_setting('statement_timeout'), current_setting('idle_in_transaction_session_timeout')")).one() == ("15s", "1min")
    assert (motores_migrados.api.pool.size(), motores_migrados.trabajador.pool.size()) == (10, 5)

@pytest.mark.bd
async def test_leer_claves_plataforma(motores_migrados) -> None:
    assert await leer_claves_plataforma(motores_migrados.api, ["api_pagina_max"]) == {"api_pagina_max": 500}

@pytest.mark.criterio("RF-SEG-003.CA4")
def test_solo_el_adaptador_crea_conexiones(tmp_path: Path) -> None:
    assert usos_de_conexion_fuera_del_adaptador(RAIZ_REPO / "apps/api/src/abasto_api") == []
    (tmp_path / "x.py").write_text("from sqlalchemy.ext.asyncio import create_async_engine\nm = create_async_engine('x')\n")
    assert usos_de_conexion_fuera_del_adaptador(tmp_path) == [("x.py", "create_async_engine")]

@pytest.mark.criterio("RF-ARQ-006.CA3")
def test_sin_contexto_de_sesion(tmp_path: Path) -> None:
    assert contexto_de_sesion(RAIZ_REPO / "apps/api/src/abasto_api") == []
    (tmp_path / "x.py").write_text("q = \"SET app.empresa_id = '1'\"\nr = \"SELECT set_config('app.rol', 'x', false)\"\n")
    assert contexto_de_sesion(tmp_path) == [("x.py", 1), ("x.py", 2)]
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/bd/test_adaptador.py apps/api/pruebas/calidad/test_regla_sesiones.py -v`
Expected: `ModuleNotFoundError: No module named 'abasto_api.bd'`.

- [ ] **Step 3: Implementar el adaptador, la revisión y las claves**

`verificar_rol` consulta `current_user`, `pg_roles.rolbypassrls` y los dueños de las tablas de `abasto` (`pg_tables.tableowner`). Cualquier `OSError` o `psycopg.OperationalError` de conexión lo convierte en `ErrorBaseInalcanzable`.

- [ ] **Step 4: Ver que pasan**

Run: `uv run pytest apps/api/pruebas/bd/test_adaptador.py apps/api/pruebas/calidad/test_regla_sesiones.py -v && uv run pytest`
Expected: `10 passed` (8 del adaptador y 2 de la regla), y la suite completa en verde.

- [ ] **Step 5: Commit**

```bash
git add apps/api/src/abasto_api/bd apps/api/src/abasto_api/claves.py apps/api/pyproject.toml uv.lock infra/local/bd_local.py apps/api/pruebas
git commit -m "feat(api): adaptador único de base con comprobación de rol y revisión"
```

### Task 10: Formato único de error

Cumple RF-API-003.CA1 a CA5, CA7 y CA8 (con las exclusiones de C3); RF-SEG-018.CA5 y CA6; RF-ARQ-006.CA6; y la entrada 4 del Review Focus (parte de los manejadores).

**Files:**
- Create: `apps/api/src/abasto_api/errores/__init__.py`, `catalogo.py`, `excepciones.py`, `base_datos.py`, `manejadores.py`; `apps/api/src/abasto_api/solicitud.py`
- Modify: `apps/api/src/abasto_api/claves.py` (agrega `api_reintento_despues_segundos: int`); `apps/api/migraciones/datos/20261101_referencia/configuracion_plataforma.json` (la clave, con valor 30); `docs/requerimientos/00-convenciones-y-glosario.md` §8.6 (`api_reintento_despues_segundos` = 30 [PROPUESTA], segundos, P, 07 RF-API-003.CA7); `docs/requerimientos/07-modelo-de-datos-y-api.md` RF-API-003 (los códigos de 2FA se crean en B10 y la descripción de `REAUTENTICACION_REQUERIDA` sigue C3)
- Modify: `apps/api/pyproject.toml` (fastapi); `infra/ci/importaciones.py` (`llamadas_a_error_sin_enum`)
- Test: `apps/api/pruebas/unitarias/test_errores.py`, `apps/api/pruebas/calidad/test_catalogo_errores.py`

**Interfaces:**
- Consumes: `ClavesPlataforma` (Tarea 9).
- Produces:
  - `class CodigoError(StrEnum)`, con todos los códigos de las tablas de 07 RF-API-003 salvo `EXCLUIDOS_C3 = frozenset({"SEGUNDO_FACTOR_REQUERIDO", "CODIGO_2FA_INVALIDO"})`.
  - `ESTADO_HTTP: Mapping[CodigoError, int]`.
  - `MENSAJE_POR_DEFECTO: Mapping[CodigoError, str]`, solo para los códigos que emite B0:
    - `VALIDACION`: "Revisa los datos marcados."
    - `NO_ENCONTRADO`: "No encontramos lo que buscas."
    - `ERROR_INTERNO`: "Algo falló de nuestro lado. Código de referencia: {solicitud_id}."
    - `SERVICIO_NO_DISPONIBLE`: "El servicio no está disponible en este momento. Vuelve a intentarlo en unos segundos."
    - `ARCHIVO_DEMASIADO_GRANDE`: "La solicitud supera el máximo de {maximo_mb} MB."
    - `CURSOR_INVALIDO`: "Esa página ya no es válida. Vuelve a la primera página."
  - `class CodigoCampo(StrEnum)`: `REQUERIDO`, `FORMATO_INVALIDO`, `DEBE_SER_POSITIVO`, `FUERA_DE_RANGO`, `VALOR_NO_PERMITIDO`, `CAMPO_NO_PERMITIDO`.
  - `class CampoInvalido(BaseModel)`: `campo: str`, `codigo: CodigoCampo`, `mensaje: str`.
  - `class ErrorAbasto(Exception)`: `__init__(self, codigo: CodigoError, mensaje: str | None = None, detalle: Mapping[str, object] | None = None, campos: Sequence[CampoInvalido] = (), reintentar_en_segundos: int | None = None, alertar: bool = False)`. Lanza `ValueError` si no recibe `mensaje` y el código no tiene uno por defecto.
  - `traducir_error_bd(exc: BaseException) -> ErrorAbasto`.
  - `cuerpo_de_error(error: ErrorAbasto, traza_id: str) -> dict[str, object]`.
  - `registrar_manejadores(app: FastAPI, claves: ClavesPlataforma) -> None`.
  - `campo_de_ubicacion(loc: Sequence[str | int]) -> str` (`("body", "lineas", 2, "cantidad_unidades_compra")` → `"lineas[2].cantidad_unidades_compra"`).
  - `solicitud.py`: `CABECERA_SOLICITUD = "X-Abasto-Solicitud"`; `solicitud_actual: ContextVar[str]`; `class MiddlewareSolicitud` (middleware ASGI que toma la cabecera si es un UUID válido o genera un uuid4, fija `solicitud_actual` y devuelve la cabecera en la respuesta). Los manejadores toman `traza_id` de `solicitud_actual`. La Tarea 13 le agrega la línea de registro por petición.
  - `llamadas_a_error_sin_enum(raiz: Path) -> list[tuple[str, int]]`, en `infra/ci/importaciones.py`: fuera de `errores/`, marca un `ErrorAbasto(` cuyo primer argumento es un literal `str`, todo `HTTPException(` y todo `JSONResponse(status_code=<n>)` con `n >= 400`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Las pruebas usan la fixture `cliente`: un `TestClient` (con `backend_options={"loop_factory": fabrica_de_bucle}`) de una app mínima con `MiddlewareSolicitud`, `registrar_manejadores` y rutas `/prueba/...` que lanzan cada caso; `cliente_sin_relanzar` es la misma con `raise_server_exceptions=False`. `traza_id` es la cabecera `X-Abasto-Solicitud`, o un uuid4 cuando la petición no la trae.

```python
@pytest.mark.criterio("RF-API-003.CA1")
def test_cuerpo_unico(cliente) -> None:
    r = cliente.get("/prueba/no_encontrado", headers={"X-Abasto-Solicitud": SOLICITUD})
    assert r.status_code == 404 and set(r.json()) == {"error"}
    assert set(r.json()["error"]) == {"codigo", "mensaje", "detalle", "campos", "traza_id"}
    assert r.json()["error"] == {"codigo": "NO_ENCONTRADO", "mensaje": "No encontramos lo que buscas.", "detalle": {}, "campos": [], "traza_id": SOLICITUD}

@pytest.mark.criterio("RF-API-003.CA3")
def test_validacion_con_ruta_json(cliente) -> None:
    r = cliente.post("/prueba/lineas", json={"lineas": [{"cantidad_unidades_compra": 1}, {"cantidad_unidades_compra": 2}, {"cantidad_unidades_compra": -1}]})
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "VALIDACION"
    assert {"campo": "lineas[2].cantidad_unidades_compra", "codigo": "DEBE_SER_POSITIVO"} == {k: r.json()["error"]["campos"][0][k] for k in ("campo", "codigo")}

@pytest.mark.criterio("RF-API-003.CA4", "RF-ARQ-006.CA6")
@pytest.mark.parametrize(("clase", "estado", "codigo"), [(errors.UniqueViolation, 409, "CONFLICTO_UNICIDAD"), (errors.ForeignKeyViolation, 422, "REFERENCIA_INVALIDA"), (errors.CheckViolation, 422, "VALIDACION"), (errors.InsufficientPrivilege, 404, "NO_ENCONTRADO"), (errors.QueryCanceled, 503, "SERVICIO_NO_DISPONIBLE"), (errors.InternalError_, 500, "ERROR_INTERNO")])
def test_traduccion_por_sqlstate(clase, estado: int, codigo: str) -> None:
    error = traducir_error_bd(clase("texto con abasto.plan"))
    assert (ESTADO_HTTP[error.codigo], error.codigo.value) == (estado, codigo)

def test_transicion_no_permitida() -> None:
    assert traducir_error_bd(errors.RaiseException("TRANSICION_NO_PERMITIDA: borrador → cerrada")).codigo is CodigoError.TRANSICION_NO_PERMITIDA

@pytest.mark.criterio("RF-API-003.CA4")
def test_rls_alerta_al_monitoreo() -> None:
    assert traducir_error_bd(errors.InsufficientPrivilege("policy")).alertar is True

@pytest.mark.criterio("RF-API-003.CA2", "RF-SEG-018.CA5")
def test_error_interno_sin_detalles(cliente_sin_relanzar) -> None:
    r = cliente_sin_relanzar.get("/prueba/explota")  # lanza RuntimeError("SELECT * FROM abasto.plan")
    assert r.status_code == 500 and r.json()["error"]["codigo"] == "ERROR_INTERNO"
    assert not any(t in r.text for t in ("SELECT", "abasto.", "Traceback", "RuntimeError"))

@pytest.mark.criterio("RF-API-003.CA7")
def test_503_con_retry_after(cliente) -> None:
    r = cliente.get("/prueba/base_caida")
    assert (r.status_code, r.headers["Retry-After"], r.json()["error"]["detalle"]) == (503, "30", {"servicio": "base"})

@pytest.mark.criterio("RF-API-003.CA5", "RF-SEG-018.CA6")
def test_no_encontrado_nunca_403(cliente) -> None:
    assert cliente.get("/prueba/de_otra_empresa").status_code == 404

@pytest.mark.criterio("RF-API-003.CA1")
def test_respuestas_por_defecto_usan_el_formato_unico(cliente) -> None:
    assert cliente.get("/api/v1/no_existe").json()["error"]["codigo"] == "NO_ENCONTRADO"
    r = cliente.delete("/prueba/no_encontrado"); assert (r.status_code, r.json()["error"]["codigo"]) == (404, "NO_ENCONTRADO")
    r = cliente.post("/prueba/lineas", content=b'{"lineas":', headers={"Content-Type": "application/json"})
    assert (r.status_code, r.json()["error"]["campos"][0]["codigo"]) == (422, "FORMATO_INVALIDO")
    assert "detail" not in r.json()

# apps/api/pruebas/calidad/test_catalogo_errores.py
@pytest.mark.criterio("RF-API-003.CA8")
def test_catalogo_igual_a_07() -> None:
    assert {c.value for c in CodigoError} == codigos_del_catalogo_07(RUTA_07) - EXCLUIDOS_C3

@pytest.mark.criterio("RF-API-003.CA8")
def test_codigos_citados_existen() -> None:
    citados = codigos_citados([RUTAS_CAPITULOS[n] for n in ("01", "02", "03", "04", "05", "06")])
    assert citados - EXCLUIDOS_C3 - NO_SON_CODIGOS - {c.value for c in CodigoError} == set()

@pytest.mark.criterio("RF-API-003.CA8")
def test_errores_se_emiten_solo_con_el_enum() -> None:
    assert llamadas_a_error_sin_enum(RAIZ_REPO / "apps/api/src/abasto_api") == []
```

`codigos_citados` toma los tokens entre comillas invertidas que calzan con `^[A-Z][A-Z0-9]*(_[A-Z0-9]+)*$` y tienen 4 caracteres o más, en las líneas que contienen "respond" o "rechaz" (sin distinguir mayúsculas) y en la fila "Códigos de error" de 01 §6.1. `NO_SON_CODIGOS` es un `frozenset` de la prueba, con un comentario que justifica cada entrada (por ejemplo `POST`). `codigos_del_catalogo_07` lee la primera columna de las tablas que están entre `#### RF-API-003` y `#### RF-API-004`.

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/unitarias/test_errores.py apps/api/pruebas/calidad/test_catalogo_errores.py -v`
Expected: `ModuleNotFoundError: No module named 'abasto_api.errores'`.

- [ ] **Step 3: Implementar el catálogo, la traducción y los manejadores**

Los errores de Pydantic se traducen así: `missing` → `REQUERIDO`; `greater_than` o `greater_than_equal` con límite 0 → `DEBE_SER_POSITIVO`; los demás `greater_*` y `less_*` → `FUERA_DE_RANGO`; `literal_error` y `enum` → `VALOR_NO_PERMITIDO`; `extra_forbidden` y `campo_no_permitido` → `CAMPO_NO_PERMITIDO`; todo lo demás (`*_parsing`, `*_type`, `json_invalid`, `timezone_aware`) → `FORMATO_INVALIDO`. `StarletteHTTPException` da 404 o 405 → `NO_ENCONTRADO` y 413 → `ARCHIVO_DEMASIADO_GRANDE` (decisión 13). Los errores de base se traducen por `sqlstate`, nunca por el texto, salvo el prefijo `TRANSICION_NO_PERMITIDA` de P0001, que fija 07. Un `psycopg.OperationalError` de conexión da 503 `base`.

**Valor provisional aprobado por el controlador el 02-11-2026:** `api_reintento_despues_segundos` = 30 (decisión 9); el fundador la confirma al cerrar la fase A.

- [ ] **Step 4: Ver que pasan**

Run: `uv run pytest apps/api/pruebas/unitarias/test_errores.py apps/api/pruebas/calidad/test_catalogo_errores.py -v`
Expected: `17 passed` (14 de `test_errores.py`, con los 6 casos de `sqlstate`, y 3 del catálogo).

- [ ] **Step 5: Commit**

```bash
git add apps/api/src/abasto_api/errores apps/api/src/abasto_api/solicitud.py infra/ci/importaciones.py apps/api/src/abasto_api/claves.py apps/api/migraciones/datos apps/api/pyproject.toml uv.lock apps/api/pruebas docs/requerimientos/00-convenciones-y-glosario.md docs/requerimientos/07-modelo-de-datos-y-api.md
git commit -m "feat(api): formato único de error con catálogo de 07"
```

### Task 11: Convenciones de entrada y salida, y paginación

Cumple RF-API-001.CA2 a CA5; RF-API-004.CA1 a CA6; y la entrada 3 del Review Focus. Adelanta RF-SEG-003.CA2 (ID de B1; se cierra allá).

**Files:**
- Create: `apps/api/src/abasto_api/esquemas/__init__.py`, `apps/api/src/abasto_api/esquemas/base.py`, `apps/api/src/abasto_api/esquemas/tipos.py`, `apps/api/src/abasto_api/paginacion.py`, `apps/api/src/abasto_api/respuestas.py`
- Modify: `apps/api/pyproject.toml` (`tzdata`, porque Windows no trae base de zonas horarias)
- Test: `apps/api/pruebas/unitarias/test_esquemas.py`, `apps/api/pruebas/bd/test_paginacion.py`

**Interfaces:**
- Consumes: `ErrorAbasto`, `CodigoError`, `CodigoCampo`, `CampoInvalido` y `registrar_manejadores` (Tarea 10); `ClavesPlataforma` (Tarea 9).
- Produces:
  - `esquemas/base.py`: `CAMPOS_DE_CONTEXTO = frozenset({"empresa_id", "usuario_id", "rol", "sucursal_ids"})`; `class ModeloEntrada(BaseModel)` (`extra="forbid"`, con un validador `mode="before"` que rechaza `CAMPOS_DE_CONTEXTO` en cualquier nivel usando el tipo de error `campo_no_permitido`); `class ModeloSalida(BaseModel)`; y la dependencia `rechazar_parametros_de_contexto(request: Request) -> None`, que se salta las rutas bajo `/api/v1/plataforma/`.
  - `esquemas/tipos.py`: `Cantidad` (14,4), `MontoClp` (16,4), `Fraccion` (7,6; 0 a 1) y `DiasHabiles` (8,2; ≥ 0), como `Annotated[Decimal, ...]` que salen como número JSON; `Instante = Annotated[AwareDatetime, ...]`, que sale en America/Santiago con `isoformat(timespec="seconds")`; `ZONA_SANTIAGO = ZoneInfo("America/Santiago")`.
  - `respuestas.py`: `respuesta_creada(recurso: ModeloSalida, ubicacion: str) -> JSONResponse` (201 con `Location`) y `respuesta_aceptada(recurso: ModeloSalida, ubicacion: str) -> JSONResponse` (202 con `Location`).
  - `paginacion.py`: `@dataclass(frozen=True) class EspecificacionLista: campos_orden: Mapping[str, ColumnElement[Any]]; orden_defecto: str; filtros: Mapping[str, ColumnElement[Any]]; rangos: Mapping[str, ColumnElement[Any]]; campos_q: Sequence[ColumnElement[Any]]; columna_id: ColumnElement[Any]; total_nulo: bool = False`; `class ParametrosLista(BaseModel)` (`limite: int`, `cursor: str | None`, `orden: str`, `filtros: dict[str, list[str]]`, `desde: dict[str, str]`, `hasta: dict[str, str]`, `q: str | None`); `leer_parametros(consulta: Mapping[str, str], especificacion: EspecificacionLista, claves: ClavesPlataforma) -> ParametrosLista`; `aplicar(consulta: Select[Any], parametros: ParametrosLista, especificacion: EspecificacionLista, clave_hmac: bytes) -> Select[Any]`; `armar_pagina(filas: Sequence[Row[Any]], parametros: ParametrosLista, especificacion: EspecificacionLista, clave_hmac: bytes, total: int | None) -> Pagina`; `class Pagina(ModeloSalida)` (`limite: int`, `siguiente_cursor: str | None`, `total: int | None`); `class RespuestaLista(ModeloSalida, Generic[T])` (`datos: list[T]`, `pagina: Pagina`).
  - Ayudantes de las pruebas: `Entrada(ModeloEntrada)` y `Salida(ModeloSalida)` con campos `en: Instante`, `monto_clp: MontoClp` y `cantidad: Cantidad` (opcionales); la fixture `cliente`, con la ruta `POST/GET /api/v1/pruebas_entrada` que recibe `Entrada`; la fixture `lista` (la tabla `abasto.demo_lista` con 7 filas en `base_desechable`, su `especificacion`, `insertar`, `ids_originales`, `nombres` e `instantes`); `CLAVES = ClavesPlataforma.por_defecto()`; y `pagina`, `recorrer`, `aplicar_desde` y `nombres`, que llaman a `leer_parametros`, `aplicar` y `armar_pagina` sobre `lista`.

- [ ] **Step 1: Escribir las pruebas que fallan**

```python
@pytest.mark.criterio("RF-API-001.CA2", "RF-SEG-003.CA2")
@pytest.mark.parametrize(("cuerpo", "campo"), [({"empresa_id": UUID_X}, "empresa_id"), ({"lineas": [{"rol": "administrador"}]}, "lineas[0].rol"), ({"desconocido": 1}, "desconocido")])
def test_campos_no_permitidos(cliente, cuerpo: dict, campo: str) -> None:
    r = cliente.post("/api/v1/pruebas_entrada", json=cuerpo)
    assert r.status_code == 422 and {"campo": campo, "codigo": "CAMPO_NO_PERMITIDO"}.items() <= r.json()["error"]["campos"][0].items()

@pytest.mark.criterio("RF-API-001.CA2")
def test_empresa_id_en_parametros(cliente) -> None:
    r = cliente.get(f"/api/v1/pruebas_entrada?empresa_id={UUID_X}")
    assert (r.status_code, r.json()["error"]["campos"][0]["codigo"]) == (422, "CAMPO_NO_PERMITIDO")

@pytest.mark.criterio("RF-API-001.CA3")
def test_instantes_con_desfase_de_santiago(cliente) -> None:
    assert Salida(en=datetime(2026, 7, 1, 12, 0, tzinfo=UTC)).model_dump(mode="json")["en"] == "2026-07-01T08:00:00-04:00"
    assert Salida(en=datetime(2026, 10, 31, 17, 5, tzinfo=UTC)).model_dump(mode="json")["en"] == "2026-10-31T14:05:00-03:00"
    assert Entrada.model_validate({"en": "2026-10-31T17:05:00Z"}).en == datetime(2026, 10, 31, 17, 5, tzinfo=UTC)
    assert Entrada.model_validate({"en": "2026-10-31T19:05:00+02:00"}).en == datetime(2026, 10, 31, 17, 5, tzinfo=UTC)
    r = cliente.post("/api/v1/pruebas_entrada", json={"en": "2026-10-31T14:05:00"})
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["campos"][0]["codigo"]) == (422, "VALIDACION", "FORMATO_INVALIDO")

@pytest.mark.criterio("RF-API-001.CA4")
def test_montos_como_numero() -> None:
    datos = json.loads(Salida(monto_clp=Decimal("1234.5600"), cantidad=Decimal("9999999999.9999")).model_dump_json())
    assert (datos["monto_clp"], datos["cantidad"]) == (1234.56, 9999999999.9999) and isinstance(datos["monto_clp"], float)
    assert '"monto_clp":1234.56' in Salida(monto_clp=Decimal("1234.5600")).model_dump_json()

@pytest.mark.criterio("RF-API-001.CA5")
def test_creada_y_aceptada() -> None:
    assert (respuesta_creada(Salida(), "/api/v1/x/1").status_code, respuesta_creada(Salida(), "/api/v1/x/1").headers["Location"]) == (201, "/api/v1/x/1")
    assert respuesta_aceptada(Salida(), "/api/v1/x/1").status_code == 202

# apps/api/pruebas/bd/test_paginacion.py (tabla abasto.demo_lista con 7 filas en base_desechable)
@pytest.mark.criterio("RF-API-004.CA1", "RF-API-004.CA2")
async def test_paginas_sin_saltos_ni_repetidos(lista) -> None:
    assert leer_parametros({}, lista.especificacion, CLAVES).limite == 50
    paginas = await recorrer(lista, limite=3)
    assert [len(p.datos) for p in paginas] == [3, 3, 1] and paginas[-1].pagina.siguiente_cursor is None
    assert paginas[0].pagina.total == 7

@pytest.mark.criterio("RF-API-004.CA1")
async def test_fila_nueva_entre_paginas_no_repite(lista) -> None:
    primera = await pagina(lista, limite=3); await lista.insertar(antes_de=primera.datos[-1])
    ids = [d.id for d in primera.datos] + [d.id for p in await recorrer(lista, limite=3, desde=primera.pagina.siguiente_cursor) for d in p.datos]
    assert len(ids) == len(set(ids)) and set(lista.ids_originales) <= set(ids)

@pytest.mark.criterio("RF-API-004.CA3")
@pytest.mark.parametrize(("consulta", "campo", "codigo"), [({"limite": "501"}, "limite", "FUERA_DE_RANGO"), ({"limite": "0"}, "limite", "FUERA_DE_RANGO"), ({"orden": "color"}, "orden", "VALOR_NO_PERMITIDO"), ({"color": "rojo"}, "color", "CAMPO_NO_PERMITIDO"), ({"q": "a"}, "q", "FUERA_DE_RANGO"), ({"nombre": ",".join(["x"] * 101)}, "nombre", "FUERA_DE_RANGO")])
def test_parametros_invalidos(lista, consulta, campo, codigo) -> None:
    with pytest.raises(ErrorAbasto) as error:
        leer_parametros(consulta, lista.especificacion, CLAVES)
    assert (error.value.codigo, error.value.campos[0].campo, error.value.campos[0].codigo.value) == (CodigoError.VALIDACION, campo, codigo)

@pytest.mark.criterio("RF-API-004.CA4")
async def test_cursor_alterado_o_de_otra_consulta(lista) -> None:
    cursor = (await pagina(lista, limite=3)).pagina.siguiente_cursor
    for consulta in ({"cursor": cursor[:-2] + "xx"}, {"cursor": cursor, "nombre": "a"}, {"cursor": cursor, "orden": "-nombre"}):
        with pytest.raises(ErrorAbasto) as error:
            aplicar_desde(lista, consulta)
        assert error.value.codigo is CodigoError.CURSOR_INVALIDO

@pytest.mark.criterio("RF-API-004.CA5", "RF-API-004.CA6")
async def test_orden_filtros_rangos_y_busqueda(lista) -> None:
    assert nombres(await pagina(lista, orden="-nombre")) == sorted(lista.nombres, reverse=True)   # empates por id
    assert set(nombres(await pagina(lista, nombre="Ana,Beto"))) == {"Ana", "Beto"}
    assert len((await pagina(lista, creado_en_desde=lista.instantes[1], creado_en_hasta=lista.instantes[3])).datos) == 3
    assert nombres(await pagina(lista, q="AN")) == ["Ana", "Juan"]
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/unitarias/test_esquemas.py apps/api/pruebas/bd/test_paginacion.py -v`
Expected: `ModuleNotFoundError: No module named 'abasto_api.esquemas'`.

- [ ] **Step 3: Implementar las convenciones y la paginación**

El cursor es `base64url(json(contenido, sort_keys=True))` + `"."` + `base64url(hmac_sha256(clave, json))`. El contenido es `{"h": sha256(filtros, rangos, q y orden normalizados), "v": [último valor del campo de orden, último id]}`, y la comparación se hace con `hmac.compare_digest`. El keyset es `(campo, id) > (v0, v1)`, o `<` si el orden es descendente. `q` usa `ILIKE '%' || q || '%'` con los comodines escapados.

- [ ] **Step 4: Ver que pasan**

Run: `uv run pytest apps/api/pruebas/unitarias/test_esquemas.py apps/api/pruebas/bd/test_paginacion.py -v`
Expected: `17 passed` (7 de esquemas y 10 de paginación).

- [ ] **Step 5: Commit**

```bash
git add apps/api/src/abasto_api/esquemas apps/api/src/abasto_api/paginacion.py apps/api/src/abasto_api/respuestas.py apps/api/pyproject.toml uv.lock apps/api/pruebas
git commit -m "feat(api): convenciones de entrada y salida y paginación por cursor firmado"
```

### Task 12: Aplicación, salud y protección

Cumple RF-API-001.CA1 y CA6; RF-SEG-018.CA3 (la API sin CORS), CA4 y CA7; RF-BD-003.CA4 (al arrancar); RF-BD-027.CA5; RF-ARQ-012.CA5 (rutas que comprueba la Tarea 22) y CA7 (el código anterior arranca con la base adelantada); RF-ARQ-002.CA3 (punto de entrada de la API); y las entradas 1, 4 y 6 del Review Focus. Adelanta las rutas de salud de 07 RF-API-008 (B1) y 06 RF-OPS-005.CA1 y CA2 (B10), que se cierran allá (decisión 3).

**Files:**
- Create: `apps/api/src/abasto_api/aplicacion.py`, `apps/api/src/abasto_api/arranque.py`, `apps/api/src/abasto_api/limites.py`, `apps/api/src/abasto_api/rutas/__init__.py`, `apps/api/src/abasto_api/rutas/salud.py`, `apps/api/src/abasto_api/principal.py`
- Modify: `apps/api/src/abasto_api/bd/revision.py` (`estado_de_revision`); `apps/api/pyproject.toml` (uvicorn; `[project.scripts] abasto-api = "abasto_api.principal:iniciar_api"`); `apps/api/pruebas/conftest.py` (fixtures)
- Test: `apps/api/pruebas/api/test_salud.py`, `apps/api/pruebas/api/test_proteccion.py`, `apps/api/pruebas/api/test_arranque.py`

**Interfaces:**
- Consumes: `Configuracion` y `cargar_configuracion` (Tarea 8); `Motores`, `crear_motores`, `verificar_rol`, `revision_actual`, `leer_claves_plataforma`, `ErrorRolIndebido`, `ErrorBaseInalcanzable`, `cabeza_esperada`, `fabrica_de_bucle`, `config_migrada` y `motores_migrados` (Tarea 9); `registrar_manejadores`, `ErrorAbasto` y `MiddlewareSolicitud` (Tarea 10); `ModeloSalida` y `rechazar_parametros_de_contexto` (Tarea 11).
- Produces:
  - `crear_aplicacion(config: Configuracion | None = None) -> FastAPI` (fábrica de uvicorn), con el enrutador `/api/v1`, `FastAPI(..., openapi_url="/api/v1/openapi.json", docs_url="/api/v1/docs", redoc_url=None, swagger_ui_oauth2_redirect_url="/api/v1/docs/oauth2-redirect")`, los tres en `None` si `ambiente == "produccion"`, y sin middleware de CORS. Monta `MiddlewareSolicitud` (Tarea 10).
  - `bd/revision.py`: `estado_de_revision(revision_bd: str | None) -> Literal["al_dia", "atrasada", "adelantada"]`, que compara con el `ScriptDirectory` del propio código: igual a la cabeza, `al_dia`; `None` o una revisión conocida (ancestro de la cabeza), `atrasada`; una revisión que el código no conoce, `adelantada`.
  - `arranque.py`: `@dataclass class EstadoArranque: lista: bool = False; motivo: str | None = None; revision_bd: str | None = None`; `async def comprobar_arranque(motores: Motores, estado: EstadoArranque, con_trabajador: bool) -> None`, que propaga `ErrorRolIndebido`, convierte `ErrorBaseInalcanzable` en `lista=False, motivo="base inalcanzable"`, marca `motivo="base atrasada"` solo si `estado_de_revision` da `atrasada`, y deja `lista=True` con `revision_bd` = la de la base si da `al_dia` o `adelantada` (07 RF-BD-027.CA5: se niega solo con la base atrasada; 06 RF-ARQ-012.CA3 y CA7: el código anterior convive con las migraciones nuevas); `async def vigilar_arranque(motores: Motores, estado: EstadoArranque, con_trabajador: bool, intervalo_segundos: int, dormir: Callable[[float], Awaitable[None]] = asyncio.sleep) -> None` (reintenta mientras `not estado.lista`).
  - `limites.py`: `CUERPO_MAX_BYTES = 1_048_576` (06 RF-SEG-018.CA4) y `class LimiteCuerpo` (middleware ASGI que cuenta `Content-Length` y los bytes reales del flujo).
  - `rutas/salud.py`: `class RespuestaSalud(ModeloSalida)` (`estado: Literal["ok"]`, `version: str`, `esquema: str`) y `class RespuestaSaludLista(ModeloSalida)` (`estado: Literal["lista"]`, `esquema: str`); `GET /api/v1/salud` y `GET /api/v1/salud/lista`.
  - `principal.py`: `iniciar_api() -> None`, que corre `asyncio.run(uvicorn.Server(uvicorn.Config("abasto_api.aplicacion:crear_aplicacion", factory=True, host="0.0.0.0", port=int(os.environ["PORT"]), proxy_headers=True)).serve(), loop_factory=fabrica_de_bucle)`. En Windows, `uvicorn.run` sin subproceso usaría el `ProactorEventLoop`.
  - `app.state.arranque: EstadoArranque` y `app.state.motores: Motores`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fixtures y ayudantes nuevos en `apps/api/pruebas/conftest.py`: `cliente_de(app: FastAPI) -> TestClient` (con `backend_options={"loop_factory": fabrica_de_bucle}`; toda prueba crea su cliente así); `cliente_migrado` (`cliente_de(crear_aplicacion(config_migrada))`); `cliente_atrasado` (con una base desechable bajada a `-1`); `cliente_adelantado` (con una base desechable cuya `abasto.alembic_version` vale `ffffffffffff`, una revisión que el código no conoce); `config_puerto_cerrado` (URLs a `127.0.0.1:1`) y `config_api_con_rol_worker`. `dormir_falso` es un `async def` que no espera.

```python
@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-ARQ-012.CA5")
def test_salud_responde_version_y_esquema(cliente_migrado, config_migrada) -> None:
    assert cliente_migrado.get("/api/v1/salud").json() == {"estado": "ok", "version": config_migrada.version, "esquema": cabeza_esperada()}

@pytest.mark.bd
@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-BD-027.CA5", "RF-ARQ-012.CA5")
def test_lista_con_base_al_dia(cliente_migrado) -> None:
    assert cliente_migrado.get("/api/v1/salud/lista").json() == {"estado": "lista", "esquema": cabeza_esperada()}

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-027.CA5")
def test_lista_con_base_atrasada(cliente_atrasado) -> None:
    r = cliente_atrasado.get("/api/v1/salud/lista")
    assert (r.status_code, r.headers["Retry-After"], r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (503, "30", "SERVICIO_NO_DISPONIBLE", {"servicio": "base"})

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-027.CA5", "RF-ARQ-012.CA7")
def test_lista_con_base_adelantada(cliente_adelantado) -> None:
    r = cliente_adelantado.get("/api/v1/salud/lista")
    assert (r.status_code, r.json()) == (200, {"estado": "lista", "esquema": "ffffffffffff"})

@pytest.mark.criterio("RF-BD-027.CA5")
def test_base_inalcanzable_no_bota_la_api(config_puerto_cerrado, monkeypatch) -> None:
    intervalos: list[int] = []
    async def vigilar_registrando(*args, intervalo_segundos: int, **kwargs) -> None: intervalos.append(intervalo_segundos)
    monkeypatch.setattr("abasto_api.aplicacion.vigilar_arranque", vigilar_registrando)
    with cliente_de(crear_aplicacion(config_puerto_cerrado)) as cliente:
        assert cliente.get("/api/v1/salud").status_code == 200
        r = cliente.get("/api/v1/salud/lista")
        assert (r.status_code, r.headers["Retry-After"], r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (503, "30", "SERVICIO_NO_DISPONIBLE", {"servicio": "base"})
    assert intervalos == [30]

@pytest.mark.cabeza_propia
async def test_vigilar_arranque_queda_lista_cuando_vuelve_la_base(motores_migrados) -> None:
    estado = EstadoArranque(lista=False, motivo="base inalcanzable")
    await vigilar_arranque(motores_migrados, estado, con_trabajador=False, intervalo_segundos=30, dormir=dormir_falso)
    assert estado.lista and estado.revision_bd == cabeza_esperada()

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-003.CA4")
def test_rol_equivocado_no_arranca(config_api_con_rol_worker) -> None:
    with pytest.raises(ErrorRolIndebido):
        with cliente_de(crear_aplicacion(config_api_con_rol_worker)):
            pass

@pytest.mark.criterio("RF-SEG-018.CA3")
def test_sin_cabeceras_cors(cliente_migrado) -> None:
    for r in (cliente_migrado.get("/api/v1/salud", headers={"Origin": "https://malo.example"}), cliente_migrado.options("/api/v1/salud", headers={"Origin": "https://malo.example", "Access-Control-Request-Method": "GET"})):
        assert not any(h.lower().startswith("access-control-") for h in r.headers)

@pytest.mark.criterio("RF-SEG-018.CA4")
def test_cuerpo_mayor_a_1_mb(cliente_migrado) -> None:
    r = cliente_migrado.post("/api/v1/salud", content=b"x" * (CUERPO_MAX_BYTES + 1))
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (413, "ARCHIVO_DEMASIADO_GRANDE", {"maximo_mb": 1})

@pytest.mark.criterio("RF-SEG-018.CA4")
def test_cuerpo_sin_largo_mayor_a_1_mb(cliente_migrado) -> None:
    trozos = (b"x" * 65_536 for _ in range(17))
    r = cliente_migrado.post("/api/v1/salud", content=trozos)
    assert (r.status_code, r.json()["error"]["codigo"]) == (413, "ARCHIVO_DEMASIADO_GRANDE") and "detail" not in r.json()

@pytest.mark.criterio("RF-API-001.CA6", "RF-SEG-018.CA7")
def test_contrato_publicado_salvo_en_produccion(cliente_migrado, config_migrada) -> None:
    assert cliente_migrado.get("/api/v1/openapi.json").status_code == 200
    with cliente_de(crear_aplicacion(config_migrada.model_copy(update={"ambiente": "produccion"}))) as c:
        assert (c.get("/api/v1/openapi.json").status_code, c.get("/api/v1/docs").status_code) == (404, 404)

@pytest.mark.criterio("RF-API-001.CA1")
def test_todas_las_rutas_bajo_api_v1(config_migrada) -> None:
    assert all(r.path.startswith("/api/v1/") for r in crear_aplicacion(config_migrada).routes)
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/api -v`
Expected: `ModuleNotFoundError: No module named 'abasto_api.aplicacion'`.

- [ ] **Step 3: Implementar la aplicación**

El lifespan de `crear_aplicacion` hace esto, en orden:

1. Carga la configuración y toma `ClavesPlataforma.por_defecto()`.
2. Crea los motores.
3. Lee las claves de la base si responde.
4. Corre `comprobar_arranque`. Si lanza `ErrorRolIndebido`, registra el error y lo propaga.
5. Si `not estado.lista`, lanza `vigilar_arranque` como tarea, con `api_reintento_despues_segundos`.
6. Al apagar, cancela las tareas y cierra los motores.

`/salud` no toca la base. `/salud/lista` responde 503 con `ErrorAbasto(SERVICIO_NO_DISPONIBLE, detalle={"servicio": "base"}, reintentar_en_segundos=...)` mientras `not estado.lista`; si está lista, consulta `revision_actual`.

- [ ] **Step 4: Ver que pasan**

Run: `uv run pytest apps/api/pruebas/api -v && (timeout 20 uv run --env-file .env abasto-api > /dev/null 2>&1 &) ; curl -s --retry 10 --retry-connrefused --retry-delay 1 http://127.0.0.1:8000/api/v1/salud`
Expected: `12 passed` y `{"estado":"ok","version":"local","esquema":"<rev>"}`.

- [ ] **Step 5: Commit**

```bash
git add apps/api/src/abasto_api apps/api/pyproject.toml uv.lock apps/api/pruebas
git commit -m "feat(api): aplicación con salud, arranque vigilado y límite de cuerpo"
```

### Task 13: Registros y monitoreo

Cumple RF-OPS-004.CA1 a CA3; RF-OPS-003.CA1 a CA4 (parte API; la web va en la Tarea 15 y el trabajador en la 14); RF-BD-003.CA4 (el rechazo queda en el monitoreo); RF-ARQ-001.CA6 (un monitoreo caído no detiene la API). RF-OPS-003.CA5 va en D14 (D10). Adelanta 07 RF-API-018.CA2 (argumentos de trabajo; ID de B3, se cierra allá).

**Files:**
- Create: `apps/api/src/abasto_api/registros.py`, `apps/api/src/abasto_api/monitoreo.py`
- Modify: `apps/api/src/abasto_api/solicitud.py` (una línea de registro por petición), `apps/api/src/abasto_api/aplicacion.py` (`iniciar_monitoreo` y `configurar_registros` como paso 0 del lifespan, antes de `comprobar_arranque`), `apps/api/src/abasto_api/errores/manejadores.py` (captura en Sentry el 500 y los errores con `alertar`), `apps/api/pyproject.toml` (sentry-sdk)
- Test: `apps/api/pruebas/unitarias/test_registros.py`, `apps/api/pruebas/unitarias/test_monitoreo.py`

**Interfaces:**
- Consumes: `Configuracion`, `crear_aplicacion`, `ErrorAbasto`, `solicitud_actual` y `MiddlewareSolicitud` (Tarea 10).
- Produces:
  - `registros.py`: `CAMPOS_REGISTRO = ("instante", "nivel", "pieza", "ambiente", "version", "solicitud_id", "empresa_id", "usuario_id", "ruta", "trabajo", "duracion_ms", "resultado")`; `configurar_registros(config: Configuracion) -> None`; `obtener_registrador(pieza: Literal["api", "trabajador"]) -> logging.LoggerAdapter[logging.Logger]`; `envolver_trabajo(nombre: str) -> Callable[[F], F]` (una línea al inicio y otra al fin); `argumentos_de_trabajo(entidad: str, entidad_id: UUID, empresa_id: UUID, disparado_por: UUID | None) -> dict[str, object]` (`{"v": 1, "empresa_id", "<entidad>_id", "disparado_por", "traza_id"}`, 07 RF-API-018.CA2).
  - `monitoreo.py`: `iniciar_monitoreo(config: Configuracion) -> bool` (`False` sin DSN); `limpiar_evento(evento: dict[str, Any], pista: dict[str, Any]) -> dict[str, Any] | None`; `limpiar_transaccion(evento: dict[str, Any], pista: dict[str, Any]) -> dict[str, Any] | None`; `ETIQUETAS_PERMITIDAS = frozenset({"empresa_id", "usuario_id", "solicitud_id", "trabajo", "ruta"})`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fixtures y ayudantes nuevos: `capturar_lineas` (devuelve las líneas JSON emitidas, ya interpretadas), `capturar_init` (cambia `sentry_sdk.init` con monkeypatch y devuelve sus argumentos), `config_pruebas`, `config_dsn_inalcanzable` (DSN a `https://k@127.0.0.1:1/1`), `eventos_sentry` (cambia el transporte de Sentry por uno que guarda los eventos en la lista que devuelve) y `cliente_con_sentry_capturado` (un `cliente_migrado` con ese transporte, con los eventos en `.eventos`).

```python
@pytest.mark.criterio("RF-OPS-004.CA1", "RF-OPS-004.CA3")
def test_una_linea_json_por_peticion(cliente_migrado, capturar_lineas) -> None:
    cliente_migrado.get("/api/v1/salud?correo=ana@abasto.test")
    [linea] = [l for l in capturar_lineas() if l.get("ruta")]
    assert tuple(k for k in CAMPOS_REGISTRO if k in linea) == tuple(k for k in CAMPOS_REGISTRO if k != "trabajo")
    assert (linea["pieza"], linea["nivel"], linea["ruta"], linea["resultado"]) == ("api", "info", "/api/v1/salud", "ok")
    assert isinstance(linea["duracion_ms"], int) and "ana@abasto.test" not in json.dumps(linea)

@pytest.mark.criterio("RF-OPS-004.CA2")
def test_solicitud_id_viaja(cliente_migrado, capturar_lineas) -> None:
    r = cliente_migrado.get("/api/v1/no_existe", headers={"X-Abasto-Solicitud": SOLICITUD})
    assert r.headers["X-Abasto-Solicitud"] == SOLICITUD == r.json()["error"]["traza_id"] == capturar_lineas()[-1]["solicitud_id"]
    assert UUID(cliente_migrado.get("/api/v1/salud", headers={"X-Abasto-Solicitud": "no-es-uuid"}).headers["X-Abasto-Solicitud"]).version == 4

@pytest.mark.criterio("RF-OPS-004.CA2")
def test_argumentos_de_trabajo_llevan_la_traza() -> None:
    solicitud_actual.set(SOLICITUD)
    assert argumentos_de_trabajo("carga", UUID_C, UUID_E, None) == {"v": 1, "empresa_id": str(UUID_E), "carga_id": str(UUID_C), "disparado_por": None, "traza_id": SOLICITUD}

@pytest.mark.criterio("RF-OPS-004.CA3")
async def test_trabajo_con_inicio_y_fin(capturar_lineas) -> None:
    @envolver_trabajo("prueba.eco")
    async def eco() -> None: ...
    await eco()
    assert [(l["trabajo"], l["resultado"]) for l in capturar_lineas()] == [("prueba.eco", None), ("prueba.eco", "ok")]

@pytest.mark.criterio("RF-OPS-003.CA2")
def test_limpiar_evento() -> None:
    evento = {"message": "falló para ana@abasto.test, RUT 12.345.678-5, fono +56 9 1234 5678", "request": {"url": "https://x/api/v1/a?b=1", "method": "GET", "cookies": {"s": "1"}, "headers": {"Authorization": "Bearer t", "Cookie": "s=1"}, "query_string": "b=1", "data": "{}"}, "tags": {"solicitud_id": "s", "correo": "x"}, "user": {"id": "u", "email": "ana@abasto.test"}, "extra": {"a": 1}}
    limpio = limpiar_evento(evento, {})
    assert limpio["request"] == {"url": "https://x/api/v1/a", "method": "GET"}
    assert limpio["tags"] == {"solicitud_id": "s"} and limpio["user"] == {"id": "u"} and "extra" not in limpio
    assert not re.search(r"@|\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]|\+?56", limpio["message"])

@pytest.mark.criterio("RF-OPS-003.CA2")
def test_excepcion_de_validacion_sin_texto() -> None:
    evento = {"exception": {"values": [{"type": "RequestValidationError", "value": "ana@abasto.test no válido"}]}}
    assert limpiar_evento(evento, {})["exception"]["values"][0]["value"] == "VALIDACION · RequestValidationError"

@pytest.mark.criterio("RF-OPS-003.CA1", "RF-OPS-003.CA2", "RF-OPS-003.CA3")
def test_opciones_del_sdk(monkeypatch, config_pruebas) -> None:
    opciones = capturar_init(monkeypatch, config_pruebas)
    assert {k: opciones[k] for k in ("send_default_pii", "include_local_variables", "max_request_body_size", "traces_sample_rate", "environment", "release")} == {"send_default_pii": False, "include_local_variables": False, "max_request_body_size": "never", "traces_sample_rate": 1.0, "environment": "pruebas", "release": config_pruebas.version}
    assert opciones["before_send"] is limpiar_evento and opciones["before_send_transaction"] is limpiar_transaccion
    assert capturar_init(monkeypatch, config_pruebas.model_copy(update={"ambiente": "produccion"}))["traces_sample_rate"] == 0.1

@pytest.mark.criterio("RF-OPS-003.CA4")
def test_error_interno_y_evento_comparten_id(cliente_con_sentry_capturado) -> None:
    r = cliente_con_sentry_capturado.get("/prueba/explota")
    assert cliente_con_sentry_capturado.eventos[-1]["tags"]["solicitud_id"] == r.json()["error"]["traza_id"]

@pytest.mark.criterio("RF-ARQ-001.CA6")
def test_monitoreo_caido_no_detiene_la_api(config_dsn_inalcanzable) -> None:
    with cliente_de(crear_aplicacion(config_dsn_inalcanzable)) as c:
        assert c.get("/api/v1/salud").status_code == 200

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-003.CA4")
def test_rol_equivocado_queda_en_monitoreo(config_api_con_rol_worker, eventos_sentry) -> None:
    with pytest.raises(ErrorRolIndebido):
        with cliente_de(crear_aplicacion(config_api_con_rol_worker)):
            pass
    assert eventos_sentry[-1]["exception"]["values"][0]["type"] == "ErrorRolIndebido"
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/unitarias/test_registros.py apps/api/pruebas/unitarias/test_monitoreo.py -v`
Expected: `ModuleNotFoundError: No module named 'abasto_api.registros'`.

- [ ] **Step 3: Implementar los registros y el monitoreo**

`ruta` es la plantilla de la ruta (`request.scope["route"].path`), nunca la ruta concreta ni su consulta. `resultado` vale `ok` si el estado es menor que 400, `rechazado` si es 4xx y `error` si es 5xx. `limpiar_transaccion` quita las claves `db.params` y `db.query.parameters` de cada tramo, y deja en `None` el `query_string` de la petición.

- [ ] **Step 4: Ver que pasan**

Run: `uv run pytest apps/api/pruebas/unitarias/test_registros.py apps/api/pruebas/unitarias/test_monitoreo.py -v && uv run pytest`
Expected: `10 passed` (4 de registros y 6 de monitoreo), y la suite completa en verde.

- [ ] **Step 5: Commit**

```bash
git add apps/api/src/abasto_api apps/api/pyproject.toml uv.lock apps/api/pruebas
git commit -m "feat(api): registros JSON con solicitud_id y monitoreo sin datos personales"
```

### Task 14: Trabajador

Cumple RF-ARQ-002.CA3; RF-ARQ-001 (ajustado por D2, citando C2); RF-ARQ-006.CA1 (trabajador); RF-BD-027.CA8 (Procrastinate); RF-OPS-003.CA1 (trabajador); RF-ARQ-003.CA5 (la compatibilidad de Procrastinate con 3.14 queda probada o informada).

**Files:**
- Create: `apps/api/src/abasto_api/trabajador.py`
- Create: `apps/api/migraciones/versions/20261101_1230_<rev>_procrastinate.py`, `apps/api/migraciones/datos/procrastinate_<version>_esquema.sql` (la salida de `procrastinate schema --read` de la versión fijada)
- Modify: `apps/api/src/abasto_api/bd/adaptador.py` (conector), `apps/api/src/abasto_api/principal.py` (`iniciar_trabajador`), `apps/api/src/abasto_api/aplicacion.py` (trabajador en el proceso), `apps/api/pyproject.toml` (procrastinate; `abasto-trabajador = "abasto_api.principal:iniciar_trabajador"`), `infra/sql/matriz_grants.csv` (`abasto_worker` sobre `procrastinate`: `USAGE` del esquema; `SELECT`, `INSERT`, `UPDATE` y `DELETE` sobre `*`; `USAGE` de secuencias sobre `*`; `EXECUTE` de funciones sobre `*`), `apps/api/pruebas/utiles_bd.py` y `conftest.py` (ayudantes)
- Modify: `docs/requerimientos/06-arquitectura-seguridad-y-rnf.md`: RF-ARQ-001 (fila Trabajador y CA1), RF-ARQ-002.CA3 y RF-ARQ-012.CA2 (orden). Se citan C2 y D2
- Test: `apps/api/pruebas/trabajos/test_trabajador.py`

**Interfaces:**
- Consumes: `Configuracion`, `ClavesPlataforma`, `verificar_rol`, `fabrica_de_bucle`, `config_migrada`, `comprobar_arranque`, `vigilar_arranque`, `cliente_de`, `crear_aplicacion`, `envolver_trabajo`, `iniciar_monitoreo`, `configurar_registros` y `config_pruebas` (Tareas 9, 12 y 13).
- Produces:
  - `adaptador.crear_conector_procrastinate(config: Configuracion, claves: ClavesPlataforma) -> procrastinate.PsycopgConnector`, con la URL de `bd_trabajador_url`, `max_size=bd_pool_trabajador_max` y un `configure` del pool que ejecuta `SET search_path TO procrastinate, pg_catalog`.
  - `trabajador.py`: `crear_app_procrastinate(config: Configuracion, claves: ClavesPlataforma) -> procrastinate.App`; `concurrencia_en_proceso(claves: ClavesPlataforma) -> int`, que vale `min(motor_concurrencia_por_instancia, cargas_concurrencia_por_instancia)` (1, 06 RF-ARQ-007.CA5); `async def ejecutar_trabajador(app: procrastinate.App, concurrencia: int, esperar: bool = True) -> None`.
  - `ejecutar_trabajador` llama a `app.run_worker_async(concurrency=concurrencia, wait=esperar, install_signal_handlers=False)`: dentro del proceso de la API, los manejadores de SIGINT y SIGTERM son los de uvicorn. El lifespan lo detiene con `tarea.cancel()` y espera su cierre.
  - `principal.iniciar_trabajador() -> None`, que corre con `asyncio.run(..., loop_factory=fabrica_de_bucle)`: primero `iniciar_monitoreo(config)` y `configurar_registros(config)`, después comprueba el rol `abasto_worker` y la revisión con el mismo mecanismo de la Tarea 12, y al final ejecuta el trabajador (con sus propios manejadores de señales, porque ahí no hay uvicorn).
  - `app.state.tarea_trabajador: asyncio.Task[None] | None`, creada en el lifespan si `config.trabajador_en_proceso`.
  - Ayudantes de las pruebas: `usuario_de_conexion(app: procrastinate.App) -> str` (el `current_user` de una conexión del conector) y la fixture `config_trabajador_con_rol_api` (`config_migrada` con `BD_TRABAJADOR_URL` apuntando al rol `abasto_api` y `trabajador_en_proceso=True`).

- [ ] **Step 1: Escribir las pruebas que fallan**

```python
@pytest.mark.criterio("RF-ARQ-002.CA3")
def test_puntos_de_entrada_distintos() -> None:
    scripts = {e.name: e.value for e in entry_points(group="console_scripts") if e.name.startswith("abasto-")}
    assert scripts == {"abasto-api": "abasto_api.principal:iniciar_api", "abasto-trabajador": "abasto_api.principal:iniciar_trabajador"}

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-027.CA8")
def test_esquema_de_procrastinate_fuera_de_public(conexion_migrada) -> None:
    assert conexion_migrada.execute("SELECT to_regclass('procrastinate.procrastinate_jobs'), to_regclass('public.procrastinate_jobs')").fetchone() == ("procrastinate.procrastinate_jobs", None)

@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-006.CA1", "RF-ARQ-003.CA5")
async def test_trabajador_procesa_un_trabajo_con_su_rol(config_migrada) -> None:
    app = crear_app_procrastinate(config_migrada, ClavesPlataforma.por_defecto()); vistos: list[str] = []
    @app.task(name="prueba.eco")
    @envolver_trabajo("prueba.eco")
    async def eco(texto: str) -> None: vistos.append(texto)
    async with app.open_async():
        await eco.defer_async(texto="hola")
        await ejecutar_trabajador(app, concurrencia=1, esperar=False)
        assert vistos == ["hola"] and await usuario_de_conexion(app) == "abasto_worker"

def test_concurrencia_en_proceso() -> None:
    assert concurrencia_en_proceso(ClavesPlataforma.por_defecto()) == 1

@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-002.CA3")
def test_trabajador_dentro_de_la_api(config_migrada) -> None:
    with cliente_de(crear_aplicacion(config_migrada.model_copy(update={"trabajador_en_proceso": True}))) as c:
        tarea = c.app.state.tarea_trabajador
        assert tarea is not None and not tarea.done()
    assert tarea.cancelled() or tarea.exception() is None

@pytest.mark.bd
def test_trabajador_en_proceso_no_toca_senales(config_migrada) -> None:
    antes = signal.getsignal(signal.SIGTERM)
    with cliente_de(crear_aplicacion(config_migrada.model_copy(update={"trabajador_en_proceso": True}))):
        assert signal.getsignal(signal.SIGTERM) == antes

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-003.CA4")
def test_trabajador_con_rol_equivocado_no_arranca(config_trabajador_con_rol_api) -> None:
    with pytest.raises(ErrorRolIndebido):
        with cliente_de(crear_aplicacion(config_trabajador_con_rol_api)):
            pass

@pytest.mark.criterio("RF-OPS-003.CA1")
def test_trabajador_inicia_monitoreo(monkeypatch, config_pruebas) -> None:
    llamadas: list[str] = []
    monkeypatch.setattr("abasto_api.principal.cargar_configuracion", lambda *a, **k: config_pruebas)
    monkeypatch.setattr("abasto_api.principal.iniciar_monitoreo", lambda c: llamadas.append("monitoreo") or True)
    monkeypatch.setattr("abasto_api.principal.configurar_registros", lambda c: llamadas.append("registros"))
    monkeypatch.setattr("abasto_api.principal.comprobar_arranque", detener_aqui)   # lanza RuntimeError("alto")
    with pytest.raises(RuntimeError, match="alto"):
        iniciar_trabajador()
    assert llamadas == ["monitoreo", "registros"]

@pytest.mark.criterio("RF-BD-027.CA8")
def test_esquema_procrastinate_de_la_version_fijada() -> None:
    version = version_en_uv_lock(RAIZ_REPO / "uv.lock", "procrastinate")
    assert f"procrastinate_{version}_esquema.sql" in ultima_revision_de_procrastinate(RUTA_MIGRACIONES).read_text()
    leido = subprocess.run(["uv", "run", "procrastinate", "schema", "--read"], capture_output=True, text=True, check=True).stdout
    assert leido == (RUTA_DATOS_MIGRACIONES / f"procrastinate_{version}_esquema.sql").read_text()
```

`version_en_uv_lock(ruta, paquete) -> str` y `ultima_revision_de_procrastinate(ruta) -> Path` (la revisión más nueva que cita un `procrastinate_*_esquema.sql`) van en `utiles_bd.py`; `detener_aqui` es un `async def` que lanza `RuntimeError("alto")`. Así, si Dependabot sube `procrastinate` en `uv.lock` sin una revisión nueva, la prueba falla.

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/trabajos -v`
Expected: `ModuleNotFoundError: No module named 'abasto_api.trabajador'`.

- [ ] **Step 3: Escribir la revisión e implementar el trabajador**

La revisión, como `abasto_owner`, ejecuta `SET LOCAL search_path TO procrastinate` y el SQL del archivo de datos. Después escribe, con `op.execute`, los GRANT de la matriz para `abasto_worker`: `GRANT USAGE ON SCHEMA procrastinate`, `GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA procrastinate`, `GRANT USAGE ON ALL SEQUENCES IN SCHEMA procrastinate` y `GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA procrastinate`. El `ALTER DEFAULT PRIVILEGES` de la Tarea 3 ya deja sus funciones sin `EXECUTE` para PUBLIC, y da `SELECT` a `abasto_respaldo`. Su `downgrade` borra los objetos con `DROP SCHEMA procrastinate CASCADE` y vuelve a crear el esquema vacío de `abasto_owner`. En el lifespan, el trabajador se lanza después de que `comprobar_arranque` valida los dos roles. Si Procrastinate falla con 3.14 o no admite el esquema `procrastinate`, se para la tarea y la prueba que falla se lleva al informe (06 RF-ARQ-003.CA5). Se mantiene 3.14 hasta que el fundador decida.

- [ ] **Step 4: Ver que pasan**

Run: `uv run python -m infra.local.levantar && uv run pytest apps/api/pruebas/trabajos -v && uv run pytest`
Expected: `9 passed`, y la suite completa en verde (incluida la batería de aislamiento con la matriz nueva).

- [ ] **Step 5: Commit**

```bash
git add apps/api/src/abasto_api apps/api/migraciones apps/api/pyproject.toml uv.lock infra/sql/matriz_grants.csv apps/api/pruebas docs/requerimientos/06-arquitectura-seguridad-y-rnf.md
git commit -m "feat(trabajador): Procrastinate en su esquema y dentro del servicio de la API (C2)"
```

### Task 15: Web base

Cumple RF-ARQ-011.CA5 y CA6; RF-SEG-018.CA1 y CA7 (web); RF-SEG-014.CA4 (web); RF-OPS-003.CA1 a CA4 (web); RF-OPS-004.CA2 (la web genera el `solicitud_id`); RNF-ARQ-001.CA1; RF-ARQ-002.CA1 (npm) y CA5 (TypeScript); RF-ARQ-003.CA1 (Node). RF-SEG-018.CA2 (`Origin`) va en D14.

**Files:**
- Create: `package.json` (raíz: `"private": true`, `"workspaces": ["apps/web", "pruebas_e2e"]`, `"engines": {"node": "24.x"}`, y `vercel` como devDependency fijada), `package-lock.json`, `.nvmrc` (`24.22.2`), `.npmrc` (`before=2026-10-18`, `engine-strict=true`)
- Create: `apps/web/package.json` (scripts `dev`, `build`, `start`, `lint`, `tipos` = `tsc --noEmit`, `prueba` = `vitest run --typecheck`, con `typecheck.include = ["src/**/*.test-d.ts"]` en `vitest.config.ts`; `browserslist`), `apps/web/tsconfig.json`, `apps/web/next.config.ts`, `apps/web/eslint.config.mjs`, `apps/web/vitest.config.ts`, `apps/web/vercel.json` (`{"regions": ["iad1"], "git": {"deploymentEnabled": false}}`)
- Create: `apps/web/src/app/layout.tsx`, `apps/web/src/app/page.tsx`, `apps/web/src/app/error.tsx`, `apps/web/src/proxy.ts` (en Next 16, el antiguo `middleware.ts` se llama `proxy.ts`; si la versión fijada no lo reconoce, se usa `middleware.ts`), `apps/web/instrumentation.ts`, `apps/web/instrumentation-client.ts`
- Create: `apps/web/src/lib/seguridad.ts`, `apps/web/src/lib/ambiente.ts`, `apps/web/src/lib/configuracion.ts`, `apps/web/src/lib/monitoreo.ts`
- Modify: `docs/operacion/versiones.md` (versiones de npm; resultado de TS 7 con Next 16 y typescript-eslint)
- Test: `apps/web/src/lib/seguridad.test.ts`, `ambiente.test.ts`, `configuracion.test.ts`, `monitoreo.test.ts`, `monitoreo.dom.test.ts`, `apps/web/src/proxy.test.ts`, `apps/web/src/navegadores.test.ts` (navegadores y `vercel.json`), `apps/api/pruebas/calidad/test_versiones.py` (agrega Node)

**Interfaces:**
- Consumes: —
- Produces:
  - `cabecerasSeguridad(opciones: { nonce: string; origenesConexion: string[] }): Record<string, string>`.
  - `textoPie(version: string): string`; `textoFranja(ambiente: Ambiente): string | null`; `type Ambiente = "local" | "ci" | "pruebas" | "produccion"`.
  - `leerConfiguracionWeb(entorno: Record<string, string | undefined>): { ambiente: Ambiente; version: string; sentryDsn: string | null }`, con `version` desde `ABASTO_VERSION` o `VERCEL_GIT_COMMIT_SHA`.
  - `mensajeError(solicitudId: string): string`; `nuevaSolicitud(): string` (`crypto.randomUUID()`).
  - `opcionesSentryWeb(ambiente: Ambiente, dsn: string | null, version: string): Record<string, unknown> | null`, con `release: version`, `tracesSampleRate` 1 fuera de producción y 0,1 en `produccion`, y `beforeSend: etiquetarSolicitud`.
  - `etiquetarSolicitud(evento: ErrorEvent, documento: ParentNode = document): ErrorEvent`, que fija la etiqueta `solicitud_id` desde `<meta name="abasto-solicitud">`.
  - `proxy.ts` exporta `proxy(peticion: NextRequest): NextResponse`, que agrega `X-Abasto-Solicitud` a la petición (para el servidor de la web y sus llamadas a la API) y a la respuesta, y las cabeceras de seguridad con el nonce. `layout.tsx` muestra la franja y el pie, y publica el id en `<meta name="abasto-solicitud">`, que leen `error.tsx` y `etiquetarSolicitud`. `instrumentation.ts` e `instrumentation-client.ts` llaman a `opcionesSentryWeb` con la versión de `leerConfiguracionWeb`.

- [ ] **Step 1: Escribir las pruebas que fallan**

```ts
test("RF-SEG-018.CA1 · RF-SEG-018.CA7 · cabeceras de seguridad, sin guiones de terceros", () => {
  const c = cabecerasSeguridad({ nonce: "abc", origenesConexion: ["https://o1.ingest.us.sentry.io"] });
  for (const parte of ["default-src 'self'", "script-src 'self' 'nonce-abc'", "connect-src 'self' https://o1.ingest.us.sentry.io", "img-src 'self' data: blob:", "frame-ancestors 'none'", "form-action 'self'"])
    expect(c["Content-Security-Policy"]).toContain(parte);
  expect(c).toMatchObject({ "Strict-Transport-Security": "max-age=31536000; includeSubDomains", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "strict-origin-when-cross-origin", "Permissions-Policy": "camera=(), microphone=(), geolocation=()" });
});
test("RF-ARQ-011.CA5 · pie y franja", () => {
  expect(textoPie("1a2b3c4d5e6f")).toBe("Versión 1a2b3c4");
  expect([textoFranja("local"), textoFranja("ci"), textoFranja("pruebas"), textoFranja("produccion")]).toEqual(["Ambiente local", "Ambiente de CI", "Ambiente de pruebas", null]);
});
test("RF-SEG-014.CA4 · la web no arranca sin su configuración", () => {
  expect(() => leerConfiguracionWeb({})).toThrow("Falta la variable de entorno ABASTO_AMBIENTE");
  expect(() => leerConfiguracionWeb({ ABASTO_AMBIENTE: "pruebas" })).toThrow("Falta la variable de entorno ABASTO_VERSION");
  expect(leerConfiguracionWeb({ ABASTO_AMBIENTE: "pruebas", VERCEL_GIT_COMMIT_SHA: "abc" })).toEqual({ ambiente: "pruebas", version: "abc", sentryDsn: null });
});
test("RF-OPS-003.CA4 · mensaje de error con código de referencia", () => {
  expect(mensajeError("3f2a")).toBe("Algo falló de nuestro lado. Código de referencia: 3f2a.");
  expect(nuevaSolicitud()).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
});
test("RF-OPS-003.CA2 · RF-OPS-003.CA3 · opciones de Sentry en la web", () => {
  expect(opcionesSentryWeb("local", null, "abc")).toBeNull();
  expect(opcionesSentryWeb("pruebas", DSN, "abc")).toMatchObject({ sendDefaultPii: false, replaysSessionSampleRate: 0, replaysOnErrorSampleRate: 0, tracesSampleRate: 1, environment: "pruebas" });
  expect(opcionesSentryWeb("produccion", DSN, "abc")).toMatchObject({ tracesSampleRate: 0.1 });
});
test("RF-OPS-003.CA1 · release en la web", () => {
  expect(opcionesSentryWeb("pruebas", DSN, "1a2b3c4d")).toMatchObject({ release: "1a2b3c4d", environment: "pruebas" });
});
test("RF-OPS-003.CA4 · el evento lleva el código", () => {
  const documento = new DOMParser().parseFromString('<meta name="abasto-solicitud" content="3f2a">', "text/html");
  expect(etiquetarSolicitud({ type: undefined } as ErrorEvent, documento).tags).toMatchObject({ solicitud_id: "3f2a" });
});
test("RF-OPS-004.CA2 · proxy agrega X-Abasto-Solicitud", () => {
  const r = proxy(new NextRequest("https://web.test/"));
  expect(r.headers.get("X-Abasto-Solicitud")).toMatch(UUID4);
  expect(r.headers.get("x-middleware-request-x-abasto-solicitud")).toBe(r.headers.get("X-Abasto-Solicitud"));
});
test("RF-ARQ-011.CA6 · sin vistas previas por rama", () => {
  expect(vercelJson.git.deploymentEnabled).toBe(false);
});
test("RNF-ARQ-001.CA1 · navegadores", () => {
  expect(paqueteWeb.browserslist).toEqual(["last 2 Chrome major versions", "last 2 Edge major versions", "last 2 Firefox major versions", "last 2 Safari major versions"]);
});
```

`DSN = "https://k@o1.ingest.us.sentry.io/1"` y `UUID4` (la expresión de la prueba de `nuevaSolicitud`) son constantes de las pruebas. La de `etiquetarSolicitud` va en su propio archivo con `// @vitest-environment jsdom` (devDependency `jsdom`); la del proxy corre en el ambiente `node`.

```python
@pytest.mark.criterio("RF-ARQ-003.CA1")
def test_versiones_de_ejecucion_node() -> None:
    assert (RAIZ_REPO / ".nvmrc").read_text().strip() == "24.22.2"
    assert json.loads((RAIZ_REPO / "package.json").read_text())["engines"]["node"] == "24.x"
    assert (RAIZ_REPO / "package-lock.json").is_file()
```

- [ ] **Step 2: Crear el andamiaje sin código**

Los `package.json` (raíz y `apps/web`), `.npmrc`, `vitest.config.ts` y `tsconfig.json`. Después: `npm install`.

- [ ] **Step 3: Ver que fallan**

Run: `npm run prueba -w apps/web; uv run pytest apps/api/pruebas/calidad/test_versiones.py -v`
Expected: Vitest `Failed to resolve import "./seguridad"` y pytest `FileNotFoundError: .nvmrc`.

- [ ] **Step 4: Implementar la web base**

La página `/` muestra `<h1>Abasto</h1>` y "Esta es la base de la web. El inicio de sesión llega en el bloque B1." Sentry va empaquetado (no como guion de terceros), sin integración de grabación. Se prueba `next build` con TypeScript 7.0.2: si `next build` o typescript-eslint fallan, se fija 6.0.3 y se anotan la falla y la fuente en `versiones.md` (RF-ARQ-003).

- [ ] **Step 5: Ver que pasan**

Run: `npm run prueba -w apps/web && npm run lint -w apps/web && npm run tipos -w apps/web && npm run build -w apps/web && uv run pytest apps/api/pruebas/calidad/test_versiones.py -v`
Expected: `10 passed` (Vitest), ESLint y tsc sin errores, `✓ Compiled successfully` y `2 passed`.

- [ ] **Step 6: Commit**

```bash
git add package.json package-lock.json .nvmrc .npmrc apps/web docs/operacion/versiones.md apps/api/pruebas/calidad/test_versiones.py
git commit -m "feat(web): base Next.js con pie de versión, franja de ambiente y cabeceras"
```

### Task 16: Contrato OpenAPI y tipos de la web

Cumple RNF-API-001.CA1 a CA3; RF-API-001.CA6 (contrato publicado; ya probado en la Tarea 12); decisión 14.

**Files:**
- Create: `apps/api/src/abasto_api/contrato.py`, `apps/api/openapi.json`, `infra/ci/contrato_compatible.py`, `apps/web/src/api/esquema.d.ts` (generado)
- Modify: `apps/web/package.json` (script `tipos:api` = `openapi-typescript ../api/openapi.json -o src/api/esquema.d.ts`; devDependency `openapi-typescript`)
- Test: `apps/api/pruebas/calidad/test_contrato.py`, `infra/ci/pruebas/test_contrato_compatible.py`, `apps/web/src/api/esquema.test-d.ts` (prueba de tipos: la corre `vitest run --typecheck`; `expectTypeOf` no hace nada sin `--typecheck`)

**Interfaces:**
- Consumes: `crear_aplicacion` (Tarea 12).
- Produces: `generar_contrato() -> str` (con `json.dumps(app.openapi(), sort_keys=True, indent=2, ensure_ascii=False) + "\n"`, sin levantar el servidor y con una configuración de ambiente `ci`); la CLI `uv run python -m abasto_api.contrato exportar|verificar` (`verificar` sale con 1 y el mensaje `apps/api/openapi.json está desactualizado: corre "uv run python -m abasto_api.contrato exportar"`); `rupturas(base: dict[str, Any], cabeza: dict[str, Any]) -> list[str]`; y la CLI `uv run python -m infra.ci.contrato_compatible <base.json> <cabeza.json>`.
- Ayudantes de `test_contrato_compatible.py`, que arman contratos OpenAPI mínimos: `get(ruta: str, respuesta: dict[str, Any]) -> tuple[str, str, dict[str, Any]]` y `post(ruta: str, entrada: dict[str, Any], obligatorios: list[str])` (un campo es `"string"`, `"integer"` o `{"enum": [...]}`); `contrato(*operaciones) -> dict[str, Any]`; y `cambiar(base: dict[str, Any], **cambio) -> dict[str, Any]`, que copia `base` y aplica uno de los cambios de la tabla (`quitar_campo`, `tipo_de_a`, `obligatorios_post`, `enum_e`, `agregar_campo_opcional`, `quitar_campo_v2`).

- [ ] **Step 1: Escribir las pruebas que fallan**

```python
@pytest.mark.criterio("RNF-API-001.CA1")
def test_contrato_guardado_al_dia() -> None:
    assert generar_contrato() == (RAIZ_REPO / "apps/api/openapi.json").read_text(encoding="utf-8")
    assert generar_contrato() == generar_contrato()

BASE = contrato(get("/api/v1/x", respuesta={"a": "string", "e": {"enum": ["v1", "v2"]}}), post("/api/v1/x", entrada={"b": "string"}, obligatorios=[]), get("/api/v2/x", respuesta={"a": "string"}))

@pytest.mark.criterio("RNF-API-001.CA2")
@pytest.mark.parametrize(("cabeza", "esperado"), [
    (contrato(post("/api/v1/x", entrada={"b": "string"}, obligatorios=[]), get("/api/v2/x", respuesta={"a": "string"})), ["Se quitó la ruta GET /api/v1/x"]),
    (cambiar(BASE, quitar_campo="a"), ["Se quitó el campo de respuesta a en GET /api/v1/x"]),
    (cambiar(BASE, tipo_de_a="integer"), ["Cambió el tipo de a en GET /api/v1/x"]),
    (cambiar(BASE, obligatorios_post=["b"]), ["Se volvió obligatorio el campo de entrada b en POST /api/v1/x"]),
    (cambiar(BASE, enum_e=["v1"]), ["Se quitó el valor v2 de la enumeración e en GET /api/v1/x"]),
    (cambiar(BASE, agregar_campo_opcional="c"), []),
    (cambiar(BASE, quitar_campo_v2="a"), []),   # /api/v2/ queda fuera de la comparación
])
def test_rupturas(cabeza, esperado) -> None:
    assert rupturas(BASE, cabeza) == esperado
```

```ts
// apps/web/src/api/esquema.test-d.ts
test("RNF-API-001.CA3 · tipos generados conservan snake_case", () => {
  expectTypeOf<components["schemas"]["RespuestaSalud"]>().toEqualTypeOf<{ estado: "ok"; version: string; esquema: string }>();
});
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/calidad/test_contrato.py infra/ci/pruebas/test_contrato_compatible.py -v; npm run prueba -w apps/web`
Expected: `ModuleNotFoundError: No module named 'abasto_api.contrato'` y el error de tipos de Vitest `Cannot find module './esquema'`.

- [ ] **Step 3: Implementar el contrato y el comparador, y generar los tipos**

`rupturas` resuelve las `$ref` de `components/schemas`, recorre las propiedades de las respuestas 2xx en forma recursiva y los `required` de las entradas, y deja fuera las rutas `/api/v2/`. Los mensajes son exactamente los de la prueba. Después se corren `uv run python -m abasto_api.contrato exportar` y `npm run tipos:api -w apps/web`.

- [ ] **Step 4: Ver que pasan**

Run: `uv run pytest apps/api/pruebas/calidad/test_contrato.py infra/ci/pruebas/test_contrato_compatible.py -v && npm run prueba -w apps/web && npm run tipos:api -w apps/web && git diff --exit-code apps/web/src/api/esquema.d.ts`
Expected: `8 passed` (pytest), `11 passed` y `Type Errors: no errors` (Vitest), y un diff vacío.

- [ ] **Step 5: Commit**

```bash
git add apps/api/src/abasto_api/contrato.py apps/api/openapi.json infra/ci apps/web package-lock.json apps/api/pruebas
git commit -m "feat(contrato): OpenAPI guardado, detección de rupturas y tipos de la web"
```

### Task 17: Datos sintéticos y ausencia de datos del prototipo

Cumple RF-PRU-010.CA1 y CA2; RF-ARQ-011.CA2; RF-ARQ-002.CA4 (nombre de la empresa ficticia); RF-ARQ-011.CA3 (paso de datos sintéticos de `levantar`). RF-PRU-010.CA3 llega con el adaptador de Claude (D9).

**Files:**
- Create: `infra/seeds/__init__.py`, `infra/seeds/sinteticos.py`, `infra/seeds/cargar.py`, `infra/ci/sin_datos_prototipo.py`, `apps/api/pruebas/datos/README.md` (aquí van los datos de las pruebas automáticas, nunca por migración: 07 RF-BD-029.CA4 y decisión 1)
- Modify: `infra/local/levantar.py` (después de migrar, corre `cargar(url, "local", semilla=20261101)`)
- Test: `infra/seeds/pruebas/test_sinteticos.py`, `infra/ci/pruebas/test_sin_datos_prototipo.py`

**Interfaces:**
- Consumes: `levantar` (Tarea 2) y la URL de migraciones.
- Produces:
  - `sinteticos.py`: `digito_verificador(numero: int) -> str`; `generar_rut(azar: random.Random) -> str` (`"NNNNNNNN-D"`, 7 u 8 dígitos); `correo_sintetico(n: int) -> str` (`f"usuario{n:04d}@abasto.test"`); `nombre_producto(n: int, azar: random.Random) -> str` (`f"Producto {n:04d} · {genérico}"`, de una lista fija de nombres genéricos de ferretería).
  - `cargar.py`: `CONJUNTOS: dict[str, Callable[[psycopg.Connection, random.Random], int]]`, vacío en B0, al que cada bloque registra sus conjuntos (B1, la empresa; B4, G1 y P15); `cargar(url: str, conjunto: str, semilla: int) -> int`, que devuelve 0 sin conectarse si `conjunto` no está en `CONJUNTOS`. `levantar` imprime `Datos sintéticos: {len(CONJUNTOS)} conjuntos registrados en B0`.
  - `sin_datos_prototipo.py`: `normalizar(texto: str) -> str` (minúsculas, sin tildes, todo lo que no es alfanumérico pasa a un espacio); `ngramas(texto: str, maximo: int = 4) -> set[str]`; `coincidencias(raiz: Path, huellas: set[str], archivos: Iterable[Path] | None = None) -> list[tuple[str, int]]` (archivo relativo a `raiz` y línea; con `archivos=None` revisa los que sigue git, con `git ls-files`); la CLI `--huella`, que pide los nombres con `getpass` y muestra sus SHA-256 normalizados separados por comas; y la CLI sin argumentos, que lee `HASHES_PROHIBIDOS` y sale con 1 si hay coincidencias.

- [ ] **Step 1: Escribir las pruebas que fallan**

```python
@pytest.mark.criterio("RF-PRU-010.CA1")
@pytest.mark.parametrize(("numero", "dv"), [(12345678, "5"), (11111111, "1"), (23, "K"), (14, "0")])
def test_digito_verificador(numero: int, dv: str) -> None:
    assert digito_verificador(numero) == dv

@pytest.mark.criterio("RF-PRU-010.CA1")
@given(st.integers(min_value=0, max_value=2**32))
def test_rut_generado_valido(semilla: int) -> None:
    rut = generar_rut(random.Random(semilla))
    assert re.fullmatch(r"[0-9]{7,8}-[0-9K]", rut) and digito_verificador(int(rut[:-2])) == rut[-1]

@pytest.mark.criterio("RF-PRU-010.CA1", "RF-ARQ-011.CA2")
def test_correos_y_productos() -> None:
    assert correo_sintetico(1) == "usuario0001@abasto.test"
    assert nombre_producto(1, random.Random(0)).startswith("Producto 0001 · ")
    assert nombre_producto(7, random.Random(3)) == nombre_producto(7, random.Random(3))

@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_cargar_sin_conjuntos_devuelve_0() -> None:
    assert CONJUNTOS == {} and cargar("postgresql://x@127.0.0.1:1/x", "local", 20261101) == 0

@pytest.mark.criterio("RF-PRU-010.CA2", "RF-ARQ-002.CA4")
def test_detecta_nombre_prohibido(tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_text("hola\nVisita Ferretería  Ejemplo hoy\n")
    assert coincidencias(tmp_path, {hashlib.sha256(b"ferreteria ejemplo").hexdigest()}, [tmp_path / "a.txt"]) == [("a.txt", 2)]

@pytest.mark.criterio("RF-PRU-010.CA2", "RF-ARQ-002.CA4")
def test_repositorio_sin_nombres_del_prototipo() -> None:
    huellas = {h for h in os.environ.get("HASHES_PROHIBIDOS", "").split(",") if h}
    if not huellas and os.environ.get("ABASTO_EXIGIR_HASHES") != "si":
        pytest.skip("HASHES_PROHIBIDOS no está en este equipo")
    assert huellas and coincidencias(RAIZ_REPO, huellas) == []
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest infra/seeds/pruebas infra/ci/pruebas/test_sin_datos_prototipo.py -v`
Expected: `ModuleNotFoundError: No module named 'infra.seeds'`.

- [ ] **Step 3: Implementar los generadores, el cargador y el detector**

El dígito verificador es el módulo 11 de la especificación: los dígitos se multiplican desde la derecha por 2, 3, 4, 5, 6, 7, 2, 3 y así; el resultado es `11 - suma % 11`, donde 11 → `0` y 10 → `K`.

- [ ] **Step 4: Ver que pasan**

Run: `uv run pytest infra/seeds/pruebas infra/ci/pruebas/test_sin_datos_prototipo.py -v && uv run python -m infra.local.levantar`
Expected: `8 passed, 1 skipped` (el salto es el de `HASHES_PROHIBIDOS`, vacío en el `.env` del equipo) y la línea `Datos sintéticos: 0 conjuntos registrados en B0`.

**Requiere del fundador:** correr `uv run python -m infra.ci.sin_datos_prototipo --huella` en su propia terminal de PowerShell (en la mintty de Git Bash, `getpass` no recibe el teclado y se cuelga), escribir el nombre de la empresa ficticia del prototipo y sus marcas, y guardar el resultado en su `.env` local como `HASHES_PROHIBIDOS` (en la Tarea 24 lo guarda además como secreto de GitHub). Los agentes nunca ven los nombres.

- [ ] **Step 5: Commit**

```bash
git add infra/seeds infra/ci/sin_datos_prototipo.py infra/ci/pruebas infra/local/levantar.py apps/api/pruebas/datos/README.md
git commit -m "feat(seeds): generadores sintéticos y detector de datos del prototipo"
```

### Task 18: Recorrido mínimo con Playwright

Cumple RNF-ARQ-001.CA1 (proyectos de navegadores; D12) y CA2 (estructura base); RF-ARQ-011.CA5 (en el navegador); y lo que corre `recorridos` en B0 (decisión 14).

**Files:**
- Create: `pruebas_e2e/package.json` (`@playwright/test`), `pruebas_e2e/playwright.config.ts`, `pruebas_e2e/pruebas/base.spec.ts`
- Modify: `package-lock.json`; `infra/local/binarios.toml` (`[playwright]`, con la fecha de la aprobación)
- Test: `pruebas_e2e/pruebas/base.spec.ts`

**Interfaces:**
- Consumes: la web (Tarea 15) y `abasto-api` (Tarea 12).
- Produces: la configuración `projects` con `chromium`, `firefox` y `webkit`; `webServer` con `npm run start -w apps/web -- -p 3000` y `uv run --env-file .env abasto-api` (`PORT=8000`; las variables del entorno de la corrida mandan sobre las de `.env`); `use.trace = "retain-on-failure"`, capturas en las fallas y `outputDir = "test-results"`. Las variables `WEB_URL`, `API_URL`, `ABASTO_VERSION` y `ABASTO_ESQUEMA_ESPERADO` se leen del entorno.

**Requiere del fundador:** aprobar la descarga de los navegadores de Playwright (unos 500 MB, desde el CDN de Playwright, sin suma publicada), en `PLAYWRIGHT_BROWSERS_PATH=~/.cache/ms-playwright`, y anotar la fecha en `[playwright]` de `binarios.toml`.

- [ ] **Step 1: Escribir la prueba que falla**

```ts
for (const ancho of [1280, 360]) {
  test(`RNF-ARQ-001.CA2 · sin desplazamiento horizontal a ${ancho} px`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: 800 }); await page.goto("/");
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
  });
}
test("RF-ARQ-011.CA5 · pie con la versión y franja del ambiente", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("contentinfo")).toContainText(`Versión ${process.env.ABASTO_VERSION!.slice(0, 7)}`);
  await expect(page.getByText("Ambiente de CI")).toBeVisible();
});
test("RF-ARQ-012.CA5 · salud muestra versión y revisión del esquema", async ({ request }) => {
  const r = await request.get(`${process.env.API_URL}/api/v1/salud`);
  expect(await r.json()).toEqual({ estado: "ok", version: process.env.ABASTO_VERSION, esquema: process.env.ABASTO_ESQUEMA_ESPERADO });
});
```

- [ ] **Step 2: Ver que falla**

Run: `npx --no-install playwright test -c pruebas_e2e --project=chromium`
Expected: `npx canceled due to missing packages and no YES option`.

- [ ] **Step 3: Configurar Playwright e instalar los navegadores**

Run: `npm install && PLAYWRIGHT_BROWSERS_PATH="$HOME/.cache/ms-playwright" npx --no-install playwright install chromium firefox webkit && npm run build -w apps/web`

- [ ] **Step 4: Ver que pasa**

Run: `PLAYWRIGHT_BROWSERS_PATH="$HOME/.cache/ms-playwright" ABASTO_AMBIENTE=ci ABASTO_VERSION=$(git rev-parse HEAD) ABASTO_ESQUEMA_ESPERADO=$(uv run python -c "from abasto_api.bd.revision import cabeza_esperada; print(cabeza_esperada())") API_URL=http://127.0.0.1:8000 npx --no-install playwright test -c pruebas_e2e`
Expected: `12 passed` (4 pruebas × 3 navegadores).

- [ ] **Step 5: Commit**

```bash
git add pruebas_e2e package-lock.json infra/local/binarios.toml
git commit -m "test(recorridos): recorrido mínimo en tres navegadores a 1.280 y 360 px"
```

### Task 19: Seguridad de dependencias y datos personales

Cumple RF-PRU-009.CA1 a CA4; RF-ARQ-003.CA3 (CA4 va en D14: en B0 los plazos se vigilan con las alertas de Dependabot y los avisos `aviso-seguridad`); RF-SEG-014.CA1 (gitleaks). Adelanta RF-SEG-025.CA3 (la prueba que corre en `seguridad`; ID de B2, se cierra allá).

**Files:**
- Create: `.gitleaks.toml` (extiende las reglas por defecto), `.github/dependabot.yml`, `infra/ci/antiguedad.py`, `infra/ci/auditar.py`, `docs/privacidad/inventario.md` (sección `## Inventario` con la tabla `Columna | Dato | Finalidad | Retención`, donde `Columna` va como `tabla.columna`, con `plan.nombre`, `feriado.nombre` y `configuracion_plataforma.valor`)
- Test: `infra/ci/pruebas/test_antiguedad.py`, `infra/ci/pruebas/test_auditar.py`, `infra/ci/pruebas/test_dependabot.py`, `infra/ci/pruebas/seguridad/test_gitleaks.py` (la fixture `binario_gitleaks` toma el binario de `binarios.toml` y falla si no existe), `apps/api/pruebas/seguridad/test_inventario_datos_personales.py`

**Interfaces:**
- Consumes: `valores_configuracion_semilla` (Tarea 3), `conexion_migrada` (Tarea 3) y `tabla_markdown` (Tarea 8).
- Produces:
  - `antiguedad.py`: `@dataclass(frozen=True) class Paquete: ecosistema: Literal["pypi", "npm"]; nombre: str; version: str`; `versiones_nuevas(base: str | None, cabeza: str, ecosistema: Literal["pypi", "npm"]) -> list[Paquete]` (`base` y `cabeza` son el contenido del archivo de bloqueo, no referencias de git; la CLI los lee con `git show <ref>:uv.lock`; para `uv.lock`, los `[[package]]` sin `source` editable ni virtual; para `package-lock.json`, las entradas `node_modules/...` sin `link`); `async def fecha_publicacion(cliente: httpx.AsyncClient, paquete: Paquete) -> datetime` (PyPI: `https://pypi.org/pypi/<n>/<v>/json`, el mínimo de `upload_time_iso_8601`; npm: `https://registry.npmjs.org/<n>`, `time[<v>]`); `rechazadas(fechas: Mapping[Paquete, datetime], hoy: datetime, minimo_dias: int, etiquetas: set[str], cuerpo_pr: str) -> list[str]`; y la CLI `uv run python -m infra.ci.antiguedad --base <ref>`.
  - `auditar.py`: `@dataclass(frozen=True) class Clasificacion: bloquean: list[str]; avisos: list[str]`; `clasificar_npm(reporte: dict[str, Any]) -> Clasificacion`; `clasificar_pip(reporte: dict[str, Any]) -> Clasificacion`; y la CLI `uv run python -m infra.ci.auditar --npm <json> --pip <json> --avisos <salida.md>`, que sale con 1 si `bloquean`.
  - `columnas_personales(con: psycopg.Connection) -> set[str]` (columnas de `abasto` con un token separado por `_` en `correo`, `email`, `telefono`, `rut`, `nombre`, `contacto`, `direccion`, `ip`, `valor`, `etiqueta` o `respuesta`).
  - En `test_antiguedad.py`: `LOCK_UV_BASE` y `LOCK_UV_CABEZA`, dos textos de `uv.lock` mínimos con `abasto-api` (editable) y `fastapi` 0.161.0 y 0.162.0.

- [ ] **Step 1: Escribir las pruebas que fallan**

```python
FASTAPI = Paquete("pypi", "fastapi", "0.162.0")

@pytest.mark.criterio("RF-ARQ-003.CA3")
def test_rechaza_version_reciente() -> None:
    assert rechazadas({FASTAPI: datetime(2026, 10, 23, tzinfo=UTC)}, datetime(2026, 11, 1, tzinfo=UTC), 14, set(), "") == ["fastapi 0.162.0 tiene 9 días de publicada (mínimo 14)"]
    assert rechazadas({FASTAPI: datetime(2026, 10, 18, tzinfo=UTC)}, datetime(2026, 11, 1, tzinfo=UTC), 14, set(), "") == []

@pytest.mark.criterio("RF-ARQ-003.CA3")
def test_parche_de_seguridad_exige_aviso() -> None:
    reciente = {FASTAPI: datetime(2026, 10, 30, tzinfo=UTC)}; hoy = datetime(2026, 11, 1, tzinfo=UTC)
    assert rechazadas(reciente, hoy, 14, {"parche-seguridad"}, "Corrige GHSA-abcd-efgh-ijkl") == []
    assert rechazadas(reciente, hoy, 14, {"parche-seguridad"}, "sin cita") == ["La etiqueta parche-seguridad exige citar el aviso (GHSA, CVE o PYSEC)"]

@pytest.mark.criterio("RF-ARQ-003.CA3")
def test_versiones_nuevas_de_uv_lock() -> None:
    assert versiones_nuevas(LOCK_UV_BASE, LOCK_UV_CABEZA, "pypi") == [FASTAPI]  # sube fastapi 0.161.0 → 0.162.0; abasto-api queda fuera
    assert valores_configuracion_semilla()["dependencia_antiguedad_min_dias_corridos"] == 14

@pytest.mark.criterio("RF-PRU-009.CA2", "RF-PRU-009.CA3")
def test_clasificar_npm() -> None:
    reporte = {"vulnerabilities": {"a": {"severity": "high", "fixAvailable": True}, "b": {"severity": "critical", "fixAvailable": False}, "c": {"severity": "moderate", "fixAvailable": True}}}
    assert clasificar_npm(reporte) == Clasificacion(bloquean=["a (high)"], avisos=["b (critical): sin corrección disponible"])

@pytest.mark.criterio("RF-PRU-009.CA2", "RF-PRU-009.CA3")
def test_clasificar_pip() -> None:
    reporte = {"dependencies": [{"name": "x", "version": "1", "vulns": [{"id": "PYSEC-1", "fix_versions": ["2"]}]}, {"name": "y", "version": "1", "vulns": [{"id": "PYSEC-2", "fix_versions": []}]}]}
    assert clasificar_pip(reporte) == Clasificacion(bloquean=["x 1 (PYSEC-1): corregido en 2"], avisos=["y 1 (PYSEC-2): sin corrección disponible"])

@pytest.mark.criterio("RF-PRU-009.CA4")
def test_dependabot_semanal_con_espera_de_14_dias() -> None:
    actualizaciones = yaml.safe_load((RAIZ_REPO / ".github/dependabot.yml").read_text())["updates"]
    assert {u["package-ecosystem"] for u in actualizaciones} == {"uv", "npm", "github-actions"}
    assert all(u["schedule"]["interval"] == "weekly" and u["cooldown"]["default-days"] == 14 for u in actualizaciones)

@pytest.mark.criterio("RF-PRU-009.CA1", "RF-SEG-014.CA1")
def test_gitleaks_detecta_un_secreto(tmp_path: Path, binario_gitleaks: Path) -> None:
    (tmp_path / "x.env").write_text("token = " + "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8" + "\n")
    assert subprocess.run([binario_gitleaks, "dir", str(tmp_path), "--no-banner"], capture_output=True).returncode == 1

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-025.CA3")
def test_columnas_personales_en_inventario(conexion_migrada) -> None:
    inventario = {f["Columna"].strip("`") for f in tabla_markdown(RAIZ_REPO / "docs/privacidad/inventario.md", "Inventario")}
    assert columnas_personales(conexion_migrada) - inventario == set()
    assert "feriado.tipo" not in columnas_personales(conexion_migrada)   # "ip" se compara por token
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest infra/ci/pruebas/test_antiguedad.py infra/ci/pruebas/test_auditar.py infra/ci/pruebas/test_dependabot.py infra/ci/pruebas/seguridad apps/api/pruebas/seguridad -v`
Expected: `ModuleNotFoundError: No module named 'infra.ci.antiguedad'`.

- [ ] **Step 3: Implementar los scripts, Dependabot, gitleaks y el inventario**

pip-audit revisa la exportación de `uv.lock` sin el grupo dev ni el workspace, con `--no-deps --disable-pip --format json`; npm audit corre con `--omit=dev --json` y sin cortar el paso, porque la decisión la toma `auditar`. Las opciones exactas se confirman con `--help` y se anotan en `versiones.md`.

- [ ] **Step 4: Ver que pasan**

Run: `uv run pytest infra/ci/pruebas/test_antiguedad.py infra/ci/pruebas/test_auditar.py infra/ci/pruebas/test_dependabot.py infra/ci/pruebas/seguridad apps/api/pruebas/seguridad -v && "$(grep '^ABASTO_GITLEAKS=' .env | cut -d= -f2-)" git --no-banner --redact`
Expected: `8 passed`, y `no leaks found`. Se revisa el historial versionado, no el árbol: `.env`, `.local/` y `.venv/` tienen claves locales que no se versionan.

- [ ] **Step 5: Commit**

```bash
git add .gitleaks.toml .github/dependabot.yml infra/ci docs/privacidad/inventario.md apps/api/pruebas/seguridad
git commit -m "feat(seguridad): antigüedad de dependencias, auditoría con aviso e inventario"
```

### Task 20: Ganchos locales, cuarentena y unión

Cumple RF-PRU-006.CA2, CA3 y CA5 (ajustado por D4); RF-PRU-009.CA1 (gancho previo al commit); RF-SEG-014.CA3 (ajustado por D5: el gancho rechaza flujos con `push` fuera de `main`); 08 RF-MET-004.CA1 y RF-MET-005.CA1 a CA3 (ajustados por D4).

**Files:**
- Create: `.githooks/pre-commit` y `.githooks/pre-push` (envoltorios de sh que llaman a `uv run python -m infra.ci.ganchos previo-commit|previo-empuje`), `infra/ci/ganchos.py`, `infra/ci/verificaciones.py`, `infra/ci/unir.py`, `infra/ci/cuarentena.py`
- Modify: `infra/local/preparar_env.py` (`git config core.hooksPath .githooks`); `apps/api/pruebas/conftest.py` (una prueba en `cuarentena` vigente se corre como `xfail(strict=False)`)
- Test: `infra/ci/pruebas/test_ganchos.py`, `infra/ci/pruebas/test_unir.py`, `infra/ci/pruebas/test_cuarentena.py`

**Interfaces:**
- Consumes: el gitleaks de `binarios.toml` y `.local/` (Tarea 0).
- Produces:
  - `verificaciones.py`: `VERIFICACIONES = ("calidad", "motor", "api", "migraciones", "aislamiento", "web", "recorridos", "seguridad", "construccion")`.
  - `ganchos.py`: `previo_al_commit() -> int` (gitleaks `git --pre-commit --staged --redact --no-banner`, más `ruff format --check` y `ruff check`); `previo_al_empuje(lineas: Iterable[str], es_ancestro: Callable[[str, str], bool], flujos_de: Callable[[str, str], Mapping[str, str]]) -> tuple[int, str]`, donde `flujos_de(remoto, local)` devuelve el contenido de cada `.github/workflows/*.yml` que cambia entre los dos commits; rechaza el empuje si alguno se dispara con `push` en una rama distinta de `main`, usa `pull_request_target` o, siendo distinto de `principal.yml`, cita secretos del repositorio que no sean `HASHES_PROHIBIDOS` ni `GITHUB_TOKEN` (D5).
  - `unir.py`: `@dataclass(frozen=True) class EstadoPr: numero: int; sha: str; es_borrador: bool; verificaciones: Mapping[str, str]; al_dia: bool; etiquetas: frozenset[str]; revision_posterior: bool; principal_en_rojo: bool; cabeza_revisada: str | None = None`; `motivos_para_no_unir(estado: EstadoPr) -> list[str]`; `leer_estado_pr(numero: int, gh: Callable[[Sequence[str]], str] = correr_gh) -> EstadoPr`, que lee `gh pr view <n> --json headRefOid,isDraft,labels,comments,commits`, `gh pr checks <n> --json name,state`, `gh issue list --label main-en-rojo --state open --json number` y `gh api repos/{owner}/{repo}/compare/main...<headRefOid>`. `al_dia` es `behind_by == 0` de esa comparación, porque sin reglas de rama (D4) GitHub no garantiza el estado `BEHIND` de `mergeStateStatus`. `revision_posterior` es verdadero si hay un comentario que empieza con `## Revisión independiente` y trae una única línea `Cabeza: <sha>` cuyo sha (de 7 a 40 caracteres hexadecimales) es el `headRefOid` del PR o un prefijo suyo; `cabeza_revisada` guarda la cabeza que nombra el comentario más reciente, para decir de cuál es una revisión que no es la actual. La revisión se ata al commit y no a la hora, porque la hora de un commit la fija quien lo hace. La CLI `uv run python -m infra.ci.unir <pr>` une con `gh pr merge <pr> --squash --match-head-commit <sha> --delete-branch`. Los flags se confirman con `gh pr checks --help` antes de usarlos.
  - `cuarentena.py`: `revisar_cuarentenas(raiz: Path, hoy: date, avisos_abiertos: set[int]) -> list[str]`. La cuarentena dura a lo más 7 días corridos con `desde` y `vence` incluidos: `(vence - desde).days + 1 <= 7`.

- [ ] **Step 1: Escribir las pruebas que fallan**

```python
CERO = "0" * 40

@pytest.mark.criterio("RF-PRU-006.CA3")
@pytest.mark.parametrize(("linea", "ancestro", "esperado"), [
    (f"refs/heads/b0/t01 {'a'*40} refs/heads/main {'b'*40}", True, (1, "No se empuja a main: abre un PR y únelo con infra/ci/unir.py")),
    (f"refs/heads/main {'a'*40} refs/heads/main {CERO}", True, (0, "")),   # primer empuje: main aún no existe en GitHub
    (f"refs/heads/b0/t01 {'a'*40} refs/heads/b0/t01 {'b'*40}", False, (1, "No se permiten empujes forzados")),
    (f"refs/heads/b0/t01 {'a'*40} refs/heads/b0/t01 {'b'*40}", True, (0, "")),
])
def test_previo_al_empuje(linea: str, ancestro: bool, esperado: tuple[int, str]) -> None:
    assert previo_al_empuje([linea], lambda base, cabeza: ancestro, lambda base, cabeza: {}) == esperado

@pytest.mark.criterio("RF-SEG-014.CA3")
def test_previo_al_empuje_rechaza_flujo_con_push_fuera_de_main() -> None:
    flujos = {".github/workflows/x.yml": "on:\n  push:\n    branches: [b0/t01]\n"}
    linea = f"refs/heads/b0/t01 {'a'*40} refs/heads/b0/t01 {'b'*40}"
    assert previo_al_empuje([linea], lambda base, cabeza: True, lambda base, cabeza: flujos) == (1, "El flujo .github/workflows/x.yml se dispara con push fuera de main")

VERDE = EstadoPr(7, "a" * 40, False, dict.fromkeys(VERIFICACIONES, "SUCCESS"), True, frozenset({"revision-aprobada"}), True, False)

@pytest.mark.criterio("RF-PRU-006.CA1", "RF-PRU-006.CA2", "RF-MET-005.CA1", "RF-MET-005.CA2", "RF-MET-005.CA3")
@pytest.mark.parametrize(("cambio", "motivo"), [
    ({}, None),
    ({"verificaciones": dict.fromkeys(VERIFICACIONES, "SUCCESS") | {"aislamiento": "FAILURE"}}, "La verificación aislamiento no está en verde (FAILURE)"),
    ({"verificaciones": {k: "SUCCESS" for k in VERIFICACIONES if k != "web"}}, "Falta la verificación web"),
    ({"al_dia": False}, "La rama no está al día con main"),
    ({"etiquetas": frozenset()}, "Falta la revisión aprobada (etiqueta revision-aprobada)"),
    ({"revision_posterior": False}, "Falta el comentario de revisión independiente de la cabeza actual (línea Cabeza: <sha>)"),
    ({"revision_posterior": False, "cabeza_revisada": "b" * 40}, f"La revisión es de otra cabeza: {'b' * 40} y el PR está en {'a' * 40}"),
    ({"principal_en_rojo": True}, "main está en rojo: primero se corrige o se revierte"),
    ({"es_borrador": True}, "El PR es un borrador"),
])
def test_motivos_para_no_unir(cambio: dict, motivo: str | None) -> None:
    assert motivos_para_no_unir(replace(VERDE, **cambio)) == ([] if motivo is None else [motivo])

@pytest.mark.criterio("RF-PRU-006.CA2", "RF-MET-005.CA3", "RF-MET-004.CA1")
def test_leer_estado_pr_con_rama_atrasada_y_clean() -> None:
    gh = GhFalso(merge_state="CLEAN", behind_by=2, comentarios=[revision_de("a" * 40)])
    estado = leer_estado_pr(7, gh)
    assert (estado.al_dia, estado.revision_posterior) == (False, True)
    assert motivos_para_no_unir(estado) == ["La rama no está al día con main"]
```

`GhFalso` es un doble de `gh` que devuelve el JSON de cada comando (con las 9 verificaciones en `SUCCESS`, la etiqueta y ningún aviso `main-en-rojo`, salvo lo que se le pase); `revision_de(cabeza)` arma un comentario `## Revisión independiente` que termina con la línea `Cabeza: <sha>`.

```python

@pytest.mark.criterio("RF-PRU-006.CA5")
def test_cuarentena(tmp_path: Path) -> None:
    escribir(tmp_path / "apps/api/pruebas/aislamiento/test_a.py", '@pytest.mark.cuarentena(aviso=3, desde="2026-11-01", vence="2026-11-05")\ndef test_x(): ...\n')
    escribir(tmp_path / "apps/api/pruebas/api/test_b.py", '@pytest.mark.cuarentena(aviso=4, desde="2026-11-01", vence="2026-11-09")\ndef test_y(): ...\n')
    escribir(tmp_path / "apps/web/src/c.test.ts", 'test.skip("z", () => {});\n')
    assert revisar_cuarentenas(tmp_path, date(2026, 11, 2), {3}) == [
        "apps/api/pruebas/aislamiento/test_a.py: la verificación aislamiento no admite cuarentena (RF-PRU-006.CA5)",
        "apps/api/pruebas/api/test_b.py: la cuarentena dura más de 7 días",
        "apps/api/pruebas/api/test_b.py: el aviso #4 no está abierto",
        "apps/web/src/c.test.ts: en B0 no se admite .skip ni .fixme en pruebas TypeScript",
    ]
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest infra/ci/pruebas/test_ganchos.py infra/ci/pruebas/test_unir.py infra/ci/pruebas/test_cuarentena.py -v`
Expected: `ModuleNotFoundError: No module named 'infra.ci.ganchos'`.

- [ ] **Step 3: Implementar los ganchos, la unión y la cuarentena**

`previo_al_empuje` lee las líneas `<ref local> <sha local> <ref remota> <sha remota>`. Rechaza un empuje a `refs/heads/main`, salvo que el sha remoto sea cero. Con un sha remoto distinto de cero, exige `es_ancestro(remoto, local)`. Los envoltorios de sh pasan `git merge-base --is-ancestor` como `es_ancestro` y `git diff --name-only` más `git show` como `flujos_de`.

- [ ] **Step 4: Ver que pasan, y activar los ganchos**

Run: `uv run pytest infra/ci/pruebas/test_ganchos.py infra/ci/pruebas/test_unir.py infra/ci/pruebas/test_cuarentena.py -v && git config core.hooksPath .githooks`
Expected: `15 passed` (5 de ganchos, 9 de unión y 1 de cuarentena). El gancho `pre-push` se prueba de verdad en la Tarea 24, Step 5, cuando ya hay `origin`.

- [ ] **Step 5: Commit**

```bash
git add .githooks infra/ci infra/local/preparar_env.py apps/api/pruebas/conftest.py
git commit -m "feat(ci): ganchos locales, cuarentena acotada y único camino de unión"
```

### Task 21: Flujos de CI y regiones

Cumple RF-PRU-006.CA1, CA4 (se mide en la Tarea 24), CA5 y CA6; RF-ARQ-002.CA1 y CA5; RF-ARQ-004.CA2 (la prueba de regiones corre en `calidad`; el ID cierra en B7); RF-ARQ-003.CA1 (Render usa la misma versión de Python); RF-SEG-014.CA3 (ajustado por D5); D8. Adelanta RF-PRU-004.CA3 (artefactos por 7 días; ID de B10, se cierra allá).

**Files:**
- Create: `.github/workflows/verificaciones.yml` (`on: pull_request` con `opened`, `synchronize`, `reopened` y `ready_for_review`, y `workflow_call` con la entrada `base`), `.github/workflows/principal.yml` (`on: push` a `main`), `infra/render.yaml`, `infra/render/requisitos-uv.txt` (`uv==0.13.6` con su hash de PyPI), `infra/ci/instalar_gitleaks.sh`, `infra/ci/verificar_local.py`
- Modify: `docs/requerimientos/06-arquitectura-seguridad-y-rnf.md`: RF-PRU-006, filas `construccion` y `recorridos`. Se citan C2, D8 y la decisión 14
- Test: `infra/ci/pruebas/test_flujos.py`, `apps/api/pruebas/calidad/test_regiones.py`, `apps/api/pruebas/calidad/test_estructura.py`

**Interfaces:**
- Consumes: `VERIFICACIONES` (Tarea 20), `binarios.toml` (Tarea 0) y todos los comandos de las Tareas 1 a 19.
- Produces:
  - Los dos flujos, con `permissions: {contents: read}` a nivel de flujo. Un job que llama a `gh` declara sus `permissions` (`issues: write`, `pull-requests: read` o `checks: read`, según lo que use), y cada paso que llama a `gh` lleva `env: {GH_TOKEN: ${{ github.token }}}`: Actions no exporta el token, y en un repositorio nuevo es de solo lectura.
  - `verificaciones.yml`: 9 jobs, cada uno con el nombre de su verificación, en `ubuntu-24.04`, saltados en un PR borrador y con `concurrency: {group: ${{ github.workflow }}-${{ github.ref }}, cancel-in-progress: true}`. La base de las comparaciones es `inputs.base || 'origin/main'`, y todo job que la usa hace el checkout con `fetch-depth: 0`. Uv, npm y `~/.cache/ms-playwright` se guardan con `actions/cache`, con la llave del archivo de bloqueo.
  - `principal.yml`, con `concurrency: {group: principal-main, cancel-in-progress: false}` (un despliegue nunca se corta a la mitad), y estos jobs:
    - `origen` (`issues: write`, `pull-requests: read`): si el commit no viene de un PR unido (`gh api repos/{repo}/commits/{sha}/pulls`) o si `github.event.forced`, abre un issue `empuje-directo` y termina con `exit 1`, así que no se publica. El primer empuje (`github.event.before` con 40 ceros) pasa, igual que en el gancho.
    - `ya_verificado` (`pull-requests: read`, `checks: read`): da `resultado=si` cuando el árbol del commit (`git rev-parse HEAD^{tree}`) es igual al de la cabeza del PR unido y las 9 verificaciones de esa cabeza están en `SUCCESS`. Es el caso normal, porque `unir.py` exige la rama al día, y ahorra minutos de GitHub Free.
    - `verificaciones` (`uses: ./.github/workflows/verificaciones.yml`, con `base` = `github.event.before`, o el propio commit en el primer empuje), solo si `ya_verificado` no dio `si`.
    - `avisar_rojo` (`if: failure()`, `issues: write`): abre un issue `main-en-rojo`.
    - `desplegar_pruebas`, que se completa en la Tarea 22.
  - `infra/render.yaml`: un servicio `abasto-api-pruebas` con `type: web`, `runtime: python`, `plan: free`, `region: virginia`, `buildCommand: pip install --require-hashes -r infra/render/requisitos-uv.txt && uv sync --frozen --no-dev --package abasto-api`, `startCommand: .venv/bin/abasto-api`, `healthCheckPath: /api/v1/salud`, el despliegue automático apagado (el nombre del campo se confirma en la documentación de Blueprint) y estas `envVars`: `PYTHON_VERSION=3.14.10`, `ABASTO_AMBIENTE=pruebas`, `TRABAJADOR_EN_PROCESO=si`, y `BD_API_URL`, `BD_TRABAJADOR_URL`, `CURSOR_CLAVE_HMAC` y `SENTRY_DSN_API` con `sync: false`. El arranque no usa uv (`uv sync --frozen` desinstala del mismo `.venv` el `uv` que puso `pip`), y el chequeo de salud no toca la base (con Supabase pausado, Render reiniciaría la API en bucle; la condición de lista la vigila `esperar_version`).
  - `uv run python -m infra.ci.verificar_local [--recorridos]` corre en local el equivalente de los jobs y termina con `Verificaciones locales en verde`.
  - Ayudantes de `test_flujos.py`: `cargar_flujo(nombre: str) -> dict[str, Any]` (lee `.github/workflows/<nombre>` y convierte la clave `True`, que PyYAML lee de `on:`, en `"on"`); `pasos_con_gh(flujo) -> list[tuple[str, dict[str, Any]]]`; `carpetas_de_prueba(raiz: Path) -> set[str]` (las carpetas con `test_*.py`, sin `node_modules` ni `.venv`); y `carpetas_en_jobs(flujo) -> set[str]` (las carpetas que nombra algún `run`, con sus subcarpetas). En `apps/api/pruebas/utiles_especificacion.py`: `criterio_de(ruta: Path, id_: str, ca: str) -> str` (el texto de ese CA).

Lo que corre cada job (el servicio `postgres` de todo job usa la imagen exacta de `[postgres.ci]`):

| Job | Corre |
|---|---|
| `calidad` | `uv sync --frozen`; `ruff format --check`, `ruff check` y `mypy`; `pytest -m "not bd" packages/engine/pruebas/test_pureza.py apps/api/pruebas/calidad infra/ci/pruebas infra/seeds/pruebas infra/local/pruebas --ignore=infra/ci/pruebas/seguridad`; `npm ci`; `npm run lint` y `npm run tipos` de `apps/web`; `python -m abasto_api.contrato verificar`; `python -m infra.ci.contrato_compatible` contra el `apps/api/openapi.json` de la base; `python -m infra.ci.cuarentena` |
| `motor` | `pytest packages/engine/pruebas` |
| `api` | Servicio `postgres`; roles con `aplicar_roles` y claves falsas de CI; `pytest apps/api/pruebas -m "not objetos_rotos"`, sin `aislamiento`, `migraciones`, `calidad` ni `seguridad` |
| `migraciones` | Servicio `postgres`; `pytest apps/api/pruebas/migraciones infra/ci/pruebas/test_compatibilidad_anterior.py`; `python -m infra.ci.compatibilidad_anterior --base <base>` |
| `aislamiento` | Servicio `postgres`; `pytest apps/api/pruebas/aislamiento`, sin `continue-on-error` |
| `web` | `npm ci`; `npm run prueba -w apps/web`; `npm run tipos:api -w apps/web && git diff --exit-code apps/web/src/api/esquema.d.ts` |
| `recorridos` | Servicio `postgres`; migraciones; `npm run build -w apps/web`; `npx --no-install playwright install --with-deps chromium firefox webkit`; `npx --no-install playwright test -c pruebas_e2e`; `actions/upload-artifact` de `test-results` con `retention-days: 7` si falla |
| `seguridad` | `issues: write`; servicio `postgres`; `infra/ci/instalar_gitleaks.sh` (verifica el SHA256 de `binarios.toml`); `gitleaks git --log-opts=<base>..<cabeza>`; pip-audit y npm audit con `infra.ci.auditar` (si hay avisos, `gh issue create --label aviso-seguridad`); `python -m infra.ci.antiguedad --base <base>`; `pytest apps/api/pruebas/seguridad infra/ci/pruebas/seguridad infra/ci/pruebas/test_sin_datos_prototipo.py` con `ABASTO_EXIGIR_HASHES=si` y `HASHES_PROHIBIDOS: ${{ secrets.HASHES_PROHIBIDOS }}` |
| `construccion` | `npm run build -w apps/web`; `uv sync --frozen --no-dev --package abasto-api`; `.venv/bin/python -c "from abasto_api.principal import iniciar_api, iniciar_trabajador"` y `test -x .venv/bin/abasto-api` |

- [ ] **Step 1: Escribir las pruebas que fallan**

```python
@pytest.mark.criterio("RF-PRU-006.CA1")
def test_nueve_verificaciones_en_linux() -> None:
    flujo = cargar_flujo("verificaciones.yml")
    assert tuple(flujo["jobs"]) == VERIFICACIONES
    assert all(j["runs-on"] == "ubuntu-24.04" and "draft == false" in j["if"] for j in flujo["jobs"].values())
    assert flujo["concurrency"]["cancel-in-progress"] is True

@pytest.mark.criterio("RF-PRU-006.CA5", "RF-PRU-003.CA7")
def test_aislamiento_sin_tolerancia() -> None:
    job = cargar_flujo("verificaciones.yml")["jobs"]["aislamiento"]
    assert "continue-on-error" not in job and any("apps/api/pruebas/aislamiento" in p.get("run", "") for p in job["steps"])

def test_misma_version_menor_de_postgres() -> None:
    imagen = tomllib.loads((RAIZ_REPO / "infra/local/binarios.toml").read_text())["postgres"]["ci"]["imagen"]
    assert "@sha256:" in imagen
    assert {j["services"]["postgres"]["image"] for j in cargar_flujo("verificaciones.yml")["jobs"].values() if "services" in j} == {imagen}

@pytest.mark.criterio("RF-PRU-004.CA3")
def test_artefactos_de_recorridos_por_7_dias() -> None:
    pasos = cargar_flujo("verificaciones.yml")["jobs"]["recorridos"]["steps"]
    assert [p["with"]["retention-days"] for p in pasos if p.get("uses", "").startswith("actions/upload-artifact")] == [7]

@pytest.mark.criterio("RF-PRU-006.CA6", "RF-SEG-014.CA3")
def test_secretos_de_despliegue_solo_en_principal() -> None:
    for ruta in (RAIZ_REPO / ".github/workflows").glob("*.yml"):
        texto, flujo = ruta.read_text(), cargar_flujo(ruta.name)
        usados = set(re.findall(r"secrets\.([A-Z_]+)", texto))
        assert usados <= ({"HASHES_PROHIBIDOS"} | (SECRETOS_DE_DESPLIEGUE if ruta.name == "principal.yml" else set())), ruta.name
        assert "pull_request_target" not in flujo["on"], ruta.name
        assert not isinstance(flujo["on"], dict) or flujo["on"].get("push", {}).get("branches", ["main"]) == ["main"], ruta.name

SECRETOS_DE_DESPLIEGUE = {"BD_MIGRACIONES_PRUEBAS_URL", "BD_RESPALDO_PRUEBAS_URL", "RENDER_GANCHO_PRUEBAS", "VERCEL_TOKEN"}

def test_principal_reverifica_y_detecta_empujes() -> None:
    jobs = cargar_flujo("principal.yml")["jobs"]
    assert jobs["verificaciones"]["uses"] == "./.github/workflows/verificaciones.yml"
    assert {"origen", "ya_verificado", "avisar_rojo"} <= set(jobs)
    assert any("exit 1" in p.get("run", "") for p in jobs["origen"]["steps"])
    assert cargar_flujo("principal.yml")["concurrency"]["cancel-in-progress"] is False

@pytest.mark.criterio("RF-ARQ-002.CA5")
def test_calidad_corre_ruff_mypy_eslint_tsc() -> None:
    corre = " ; ".join(p.get("run", "") for p in cargar_flujo("verificaciones.yml")["jobs"]["calidad"]["steps"])
    assert all(c in corre for c in ("ruff format --check", "ruff check", "mypy", "npm run lint -w apps/web", "npm run tipos -w apps/web"))

def test_gh_con_token_y_permisos() -> None:
    for nombre in ("verificaciones.yml", "principal.yml"):
        flujo = cargar_flujo(nombre)
        assert flujo["permissions"] == {"contents": "read"}
        for job, paso in pasos_con_gh(flujo):
            assert paso["env"]["GH_TOKEN"] == "${{ github.token }}" and "permissions" in flujo["jobs"][job], (nombre, job)

def test_base_con_historia_completa() -> None:
    for nombre, job in cargar_flujo("verificaciones.yml")["jobs"].items():
        if any(t in p.get("run", "") for p in job["steps"] for t in ("origin/main", "inputs.base", "<base>")):
            assert any(p.get("uses", "").startswith("actions/checkout") and p["with"]["fetch-depth"] == 0 for p in job["steps"]), nombre

def test_cache_de_uv_npm_y_navegadores() -> None:
    jobs = cargar_flujo("verificaciones.yml")["jobs"]
    rutas = {n: " ".join(str(p["with"]["path"]) for p in j["steps"] if p.get("uses", "").startswith("actions/cache")) for n, j in jobs.items()}
    assert all("~/.cache/uv" in rutas[n] for n, j in jobs.items() if any("uv sync" in p.get("run", "") for p in j["steps"]))
    assert all("~/.npm" in rutas[n] for n, j in jobs.items() if any("npm ci" in p.get("run", "") for p in j["steps"]))
    assert "~/.cache/ms-playwright" in rutas["recorridos"]

@pytest.mark.criterio("RF-ETP-020.CA3")
def test_cada_carpeta_de_pruebas_corre_en_algun_job() -> None:
    assert carpetas_de_prueba(RAIZ_REPO) <= carpetas_en_jobs(cargar_flujo("verificaciones.yml"))

# apps/api/pruebas/calidad/test_regiones.py
@pytest.mark.criterio("RF-ARQ-004.CA2")
def test_regiones_escritas_como_en_el_requisito() -> None:
    texto = criterio_de(RUTA_06, "RF-ARQ-004", "CA2")
    assert '"regions": ["iad1"]' in texto and "region: virginia" in texto
    assert json.loads((RAIZ_REPO / "apps/web/vercel.json").read_text())["regions"] == ["iad1"]
    assert {s["region"] for s in yaml.safe_load((RAIZ_REPO / "infra/render.yaml").read_text())["services"]} == {"virginia"}

@pytest.mark.criterio("RF-ARQ-003.CA1")
def test_render_usa_la_python_del_repositorio() -> None:
    [servicio] = yaml.safe_load((RAIZ_REPO / "infra/render.yaml").read_text())["services"]
    variables = {v["key"]: v for v in servicio["envVars"]}
    assert variables["PYTHON_VERSION"]["value"] == (RAIZ_REPO / ".python-version").read_text().strip()
    assert servicio["plan"] == "free" and all(variables[k].get("sync") is False for k in ("BD_API_URL", "BD_TRABAJADOR_URL", "CURSOR_CLAVE_HMAC", "SENTRY_DSN_API"))
    assert (servicio["healthCheckPath"], servicio["startCommand"]) == ("/api/v1/salud", ".venv/bin/abasto-api")
    assert "--require-hashes" in servicio["buildCommand"]

# apps/api/pruebas/calidad/test_estructura.py
@pytest.mark.criterio("RF-ARQ-002.CA1")
def test_estructura_del_repositorio() -> None:
    for ruta in ("apps/web", "apps/api/src/abasto_api", "apps/api/migraciones", "apps/api/pruebas", "packages/engine/src/abasto_motor", "packages/engine/pruebas", "pruebas_e2e", "infra", "docs", ".github/workflows"):
        assert (RAIZ_REPO / ruta).is_dir(), ruta
    for ruta in ("pyproject.toml", "uv.lock", "package-lock.json"):
        assert (RAIZ_REPO / ruta).is_file(), ruta
    assert not (RAIZ_REPO / "apps/web/package-lock.json").exists()   # un solo lockfile de npm, en la raíz del workspace
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest infra/ci/pruebas/test_flujos.py apps/api/pruebas/calidad/test_regiones.py apps/api/pruebas/calidad/test_estructura.py -v`
Expected: `FileNotFoundError: ... .github/workflows/verificaciones.yml`.

- [ ] **Step 3: Escribir los flujos, `render.yaml` y `verificar_local`**

Los datos son los del bloque Interfaces. Las acciones de terceros se fijan por SHA, y Dependabot (`github-actions`) las propone.

- [ ] **Step 4: Ver que pasan, y correr todo en local**

Run: `uv run pytest infra/ci/pruebas/test_flujos.py apps/api/pruebas/calidad/test_regiones.py apps/api/pruebas/calidad/test_estructura.py -v && uv run python -m infra.ci.verificar_local --recorridos`
Expected: `14 passed` (11 de flujos, 2 de regiones y 1 de estructura) y la última línea `Verificaciones locales en verde`.

- [ ] **Step 5: Commit**

```bash
git add .github/workflows infra/render.yaml infra/render infra/ci apps/api/pruebas/calidad docs/requerimientos/06-arquitectura-seguridad-y-rnf.md
git commit -m "feat(ci): las 9 verificaciones, flujo de main y prueba de regiones"
```

### Task 22: Despliegue a pruebas con comprobación y vuelta atrás

Cumple RF-ARQ-012.CA2 (con el orden de D2), CA4 (solo pruebas, D6), CA5, CA6 y CA7 (la medición va en la Tarea 27); RF-PRU-006 (la publicación espera las 9 verificaciones del mismo árbol, D4); RNF-BD-001.CA3 y RF-SEG-008.CA3 contra pruebas (D6); RF-BD-028.CA7; 08 RF-MET-010.CA2; y la entrada 2 del Review Focus.

**Files:**
- Create: `infra/ci/desplegar_pruebas.py`
- Modify: `.github/workflows/principal.yml` (job `desplegar_pruebas`, disparador `workflow_dispatch` y job `republicar`)
- Test: `infra/ci/pruebas/test_desplegar_pruebas.py`, y en `infra/ci/pruebas/test_flujos.py` se agregan `test_despliegue_espera_las_verificaciones`, `test_despliegue_fija_el_commit` y `test_republicar_sin_migrar`

**Interfaces:**
- Consumes: el flujo `principal.yml` y `VERIFICACIONES` (Tareas 20 y 21); `valores_configuracion_semilla` (Tarea 3); el modo `BD_OBJETIVO_URL` de `conftest.py` (Tarea 7); `vercel` fijado en `package-lock.json` (Tarea 15).
- Produces:
  - `PLAZO_COMPROBACION_SEGUNDOS = 300` (06 RF-ARQ-012.CA5, "antes de 5 min").
  - `@dataclass(frozen=True) class ResultadoComprobacion: exito: bool; intentos: int; motivo: str | None`.
  - `async def esperar_version(cliente: httpx.AsyncClient, url_api: str, version: str, *, plazo_segundos: float, intervalo_segundos: float, reloj: Callable[[], float] = time.monotonic, dormir: Callable[[float], Awaitable[None]] = asyncio.sleep) -> ResultadoComprobacion`.
  - `async def esperar_web(cliente: httpx.AsyncClient, url_web: str, version: str, *, plazo_segundos: float, intervalo_segundos: float, reloj: Callable[[], float] = time.monotonic, dormir: Callable[[float], Awaitable[None]] = asyncio.sleep) -> ResultadoComprobacion` (busca `Versión <7 caracteres>` en `/`).
  - `piezas_a_revertir(fallo_en: Literal["migraciones", "api", "web"]) -> list[str]`.
  - `async def publicar_api(cliente: httpx.AsyncClient, gancho: str, sha: str) -> None`, que hace `POST <gancho>&ref=<sha>` (el gancho ya trae `?key=`; sin `ref`, Render toma la punta de la rama).
  - `publicar_web(directorio: Path, correr: Callable[[Sequence[str]], str] = correr_npx) -> str`, que publica exactamente el checkout de `directorio` con la CLI fijada: `npx --no-install vercel pull --yes --environment=production`, `npx --no-install vercel build --prod` y `npx --no-install vercel deploy --prebuilt --prod`, con `VERCEL_TOKEN`, `VERCEL_ORG_ID` y `VERCEL_PROJECT_ID` del entorno; devuelve la URL (un gancho de Vercel construiría la punta de `main`).
  - La CLI `uv run python -m infra.ci.desplegar_pruebas --version <sha> --anterior <sha>` (publica y comprueba) y `--revertir --anterior <sha> --piezas api[,web]` (publica `<sha>` con `publicar_api` y, si se pide, `publicar_web` sobre el checkout de ese commit, sin migrar).
  - Ayudante de las pruebas: `ApiFalsa(responde_502_hasta: float, version: str, lista: int, tiempos_agotados: bool = False)`, con `.cliente` (un `httpx.AsyncClient` sobre un `MockTransport`), `.reloj` y `.dormir` (un reloj simulado que avanza lo que se duerme) y `.pedidas` (las URL recibidas).
  - El job `desplegar_pruebas`, con `needs: [origen, ya_verificado, verificaciones]`, `if: always() && vars.DESPLIEGUE_PRUEBAS_ACTIVO == 'si' && needs.origen.result == 'success' && (needs.verificaciones.result == 'success' || needs.ya_verificado.outputs.resultado == 'si')`, `permissions: {contents: read, issues: write, actions: write}`, `VERCEL_ORG_ID` y `VERCEL_PROJECT_ID` desde `vars`, y estos pasos:
    1. "Volcar pruebas": `docker run --rm -v "$PWD:/w" -w /w <imagen de [postgres.ci]> pg_dump "$BD_RESPALDO_PRUEBAS_URL" -n abasto -n app -n better_auth -n procrastinate -Fc -f volcado.dump` (el volumen lleva el certificado raíz; sin `-n`, pg_dump aborta en los esquemas de Supabase), como artefacto por 7 días (D7).
    2. "Migrar pruebas": `alembic upgrade head` con `BD_MIGRACIONES_PRUEBAS_URL`.
    3. `pytest -m esquema_vigente apps/api/pruebas/aislamiento apps/api/pruebas/migraciones/test_deriva.py::test_alembic_check_sin_diferencias` con `BD_OBJETIVO_URL`.
    4. "Publicar API": `publicar_api` con `${{ github.sha }}`.
    5. `esperar_version`.
    6. "Publicar web": `publicar_web` sobre el checkout del job.
    7. `esperar_web`.
    8. Si algo falla: `gh workflow run principal.yml -f ref=<anterior> -f piezas=<piezas_a_revertir>` y `gh issue create --label despliegue-fallido`.

    `--anterior` es el `headSha` de la última corrida exitosa (`gh run list --workflow principal.yml --branch main --status success --limit 1 --json headSha`).
  - El disparador `workflow_dispatch` de `principal.yml`, con las entradas `ref` y `piezas`, y el job `republicar` (`if: github.event_name == 'workflow_dispatch'`): falla si `ref` no es el `headSha` de una corrida verde de `principal.yml`; si lo es, hace el checkout de `ref` y corre `desplegar_pruebas --revertir --anterior <ref> --piezas <piezas>`, sin migrar ni bajar migraciones (RF-ARQ-012.CA7). Lo usan la vuelta atrás automática y las Tareas 26 y 27, porque los secretos no salen de GitHub.

- [ ] **Step 1: Escribir las pruebas que fallan**

```python
@pytest.mark.criterio("RF-ARQ-012.CA5")
async def test_arranque_en_frio_no_dispara_vuelta_atras() -> None:
    api = ApiFalsa(responde_502_hasta=90.0, version="nueva", lista=200)
    resultado = await esperar_version(api.cliente, "https://api", "nueva", plazo_segundos=300, intervalo_segundos=30, reloj=api.reloj, dormir=api.dormir)
    assert resultado.exito and resultado.intentos == 4   # intentos en t = 0, 30, 60 (502) y 90 (ok)

@pytest.mark.criterio("RF-ARQ-012.CA5")
async def test_version_vieja_hasta_el_plazo() -> None:
    api = ApiFalsa(responde_502_hasta=0.0, version="vieja", lista=200)
    assert await esperar_version(api.cliente, "https://api", "nueva", plazo_segundos=300, intervalo_segundos=30, reloj=api.reloj, dormir=api.dormir) == ResultadoComprobacion(False, 11, "La API no respondió la versión nueva antes de 300 s")

@pytest.mark.criterio("RF-ARQ-012.CA5")
async def test_lista_en_503_hasta_el_plazo() -> None:
    api = ApiFalsa(responde_502_hasta=0.0, version="nueva", lista=503, tiempos_agotados=True)
    assert (await esperar_version(api.cliente, "https://api", "nueva", plazo_segundos=300, intervalo_segundos=30, reloj=api.reloj, dormir=api.dormir)).motivo == "/api/v1/salud/lista no respondió 200 antes de 300 s"

@pytest.mark.criterio("RF-ARQ-012.CA5", "RF-ARQ-012.CA6")
def test_piezas_a_revertir() -> None:
    assert (piezas_a_revertir("migraciones"), piezas_a_revertir("api"), piezas_a_revertir("web")) == ([], ["api"], ["api", "web"])

@pytest.mark.criterio("RF-ARQ-012.CA7")
async def test_revertir_publica_el_sha_anterior() -> None:
    api = ApiFalsa(responde_502_hasta=0.0, version="b" * 40, lista=200)
    await publicar_api(api.cliente, "https://api.render.com/deploy/srv-x?key=k", "b" * 40)
    assert api.pedidas == ["https://api.render.com/deploy/srv-x?key=k&ref=" + "b" * 40]

# infra/ci/pruebas/test_flujos.py
@pytest.mark.criterio("RF-ARQ-012.CA2", "RF-ARQ-012.CA4", "RF-BD-028.CA7", "RF-MET-010.CA2")
def test_despliegue_espera_las_verificaciones() -> None:
    job = cargar_flujo("principal.yml")["jobs"]["desplegar_pruebas"]
    assert set(job["needs"]) == {"origen", "ya_verificado", "verificaciones"} and "vars.DESPLIEGUE_PRUEBAS_ACTIVO == 'si'" in job["if"] and "needs.origen.result == 'success'" in job["if"]
    nombres = [p["name"] for p in job["steps"] if "name" in p]
    assert nombres.index("Volcar pruebas") < nombres.index("Migrar pruebas") < nombres.index("Publicar API") < nombres.index("Publicar web")
    volcado = next(p for p in job["steps"] if p.get("name") == "Volcar pruebas")["run"]
    assert "-n abasto" in volcado and "BD_RESPALDO_PRUEBAS_URL" in volcado
    assert "produccion" not in json.dumps(cargar_flujo("principal.yml"))

def test_despliegue_fija_el_commit() -> None:
    pasos = {p.get("name"): p for p in cargar_flujo("principal.yml")["jobs"]["desplegar_pruebas"]["steps"]}
    assert "${{ github.sha }}" in pasos["Publicar API"]["run"] and "publicar_web" in pasos["Publicar web"]["run"]
    assert "GANCHO" not in pasos["Publicar web"]["run"]

@pytest.mark.criterio("RF-ARQ-012.CA7")
def test_republicar_sin_migrar() -> None:
    flujo = cargar_flujo("principal.yml")
    assert set(flujo["on"]["workflow_dispatch"]["inputs"]) == {"ref", "piezas"}
    job = flujo["jobs"]["republicar"]
    assert "workflow_dispatch" in job["if"] and not any(p.get("name") == "Migrar pruebas" for p in job["steps"])
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest infra/ci/pruebas/test_desplegar_pruebas.py infra/ci/pruebas/test_flujos.py -v`
Expected: `ModuleNotFoundError: No module named 'infra.ci.desplegar_pruebas'`.

- [ ] **Step 3: Implementar el despliegue y los jobs**

Las respuestas 5xx, `httpx.TimeoutException` y `httpx.ConnectError` cuentan como "todavía no". El intervalo es `api_reintento_despues_segundos` de la semilla. Si las migraciones fallan, el job se detiene antes de publicar, y la base queda en la revisión anterior porque cada migración corre en su propia transacción (CA6). La vuelta atrás vuelve a publicar el commit anterior y no baja migraciones: el código anterior arranca igual con la base adelantada (Tarea 12).

- [ ] **Step 4: Ver que pasan**

Run: `uv run pytest infra/ci/pruebas/test_desplegar_pruebas.py infra/ci/pruebas/test_flujos.py -v`
Expected: `19 passed` (5 de despliegue y 14 de flujos).

- [ ] **Step 5: Commit**

```bash
git add infra/ci .github/workflows/principal.yml
git commit -m "feat(ci): despliegue solo a pruebas con comprobación y vuelta atrás"
```

### Task 23: Verificaciones de arranque sin cuentas

Cumple la parte local y documental de las verificaciones técnicas de arranque de 08 §3.2 ((2), (3) y (4)) y 08 RF-ETP-010.CA3.

**Files:**
- Create: `docs/operacion/verificaciones-arranque.md` (tabla: ID | verificación | resultado (`cumple`, `no_cumple`, `parcial` o `pendiente_cuentas`) | fuente con URL y fecha | consecuencia | dueño)
- Create: `infra/verificaciones/rutas_better_auth.mjs` (se corre en una carpeta temporal fuera del repositorio, instalada con `npm install --before=2026-10-18 --ignore-scripts better-auth@1.7.10`, porque ahí no rige el `.npmrc` del repositorio; solo se versionan el guion y su resultado), `apps/web/pruebas/rutas_better_auth_1.7.10.txt` (insumo de 06 RF-SEG-033.CA2, en B1)
- Create: `.github/workflows/verificar_edge.yml` (`on: workflow_dispatch`; en `ubuntu-24.04`, `npx --no-install playwright install --with-deps msedge`; se corre en la Tarea 24)
- Test: `apps/api/pruebas/calidad/test_verificaciones_arranque.py`

**Interfaces:**
- Consumes: los resultados de las Tareas 11 (Decimal), 14 (Procrastinate y 3.14) y 15 (Next 16, TS 7 y typescript-eslint), y el `package-lock.json` de la Tarea 18.
- Produces: `OBLIGATORIAS = {"1", "2", "3-DOC-SENTRY-PY", "3-DOC-XLSXWRITER", "3-DOC-SUPA-SUBIDA", "3-DOC-AWS-S3", "3-DOC-SUPA-PGAUDIT", "4-RENDER", "4-CLAUDE"}`; `TECNICAS = {"V-PROC-314", "V-PROC-ESQUEMA", "V-NEXT-TS7", "V-TSESLINT-TS7", "V-UUID7", "V-PYD-DECIMAL", "V-PW-EDGE", "V-RENDER-VIRGINIA", "V-RENDER-BLUEPRINT", "V-RENDER-GANCHO-REF", "V-VERCEL-CLI", "V-VERCEL-MONOREPO", "V-SUPA-LISTEN", "V-SUPA-VERIFY-FULL", "V-SUPA-DATA-API-SSL"}`; `PENDIENTES_CON_CUENTAS: set[str]`, que las Tareas 24 a 26 dejan vacío; y `filas_informe(ruta: Path) -> dict[str, dict[str, str]]`.

- [ ] **Step 1: Escribir la prueba que falla**

```python
PENDIENTES_CON_CUENTAS = {"1", "3-DOC-SUPA-PGAUDIT", "V-PW-EDGE", "V-RENDER-VIRGINIA", "V-RENDER-BLUEPRINT", "V-RENDER-GANCHO-REF", "V-VERCEL-CLI", "V-VERCEL-MONOREPO", "V-SUPA-LISTEN", "V-SUPA-VERIFY-FULL", "V-SUPA-DATA-API-SSL"}

@pytest.mark.criterio("RF-ETP-010.CA3")
def test_informe_completo() -> None:
    filas = filas_informe(RAIZ_REPO / "docs/operacion/verificaciones-arranque.md")
    assert OBLIGATORIAS | TECNICAS <= set(filas)
    for id_, f in filas.items():
        assert f["resultado"] in {"cumple", "no_cumple", "parcial", "pendiente_cuentas"}, id_
        assert f["resultado"] == "pendiente_cuentas" or re.search(r"https?://\S+ \(\d{2}-\d{2}-\d{4}\)", f["fuente"]), id_
        if f["resultado"] in {"no_cumple", "parcial"}:
            assert f["consecuencia"].strip() and f["dueño"].strip() and re.search(r"RF-[A-Z]{2,4}-\d{3}", f["consecuencia"]), id_
    assert {i for i, f in filas.items() if f["resultado"] == "pendiente_cuentas"} <= PENDIENTES_CON_CUENTAS
```

- [ ] **Step 2: Ver que falla**

Run: `uv run pytest apps/api/pruebas/calidad/test_verificaciones_arranque.py -v`
Expected: `FileNotFoundError: ... verificaciones-arranque.md`.

- [ ] **Step 3: Hacer las verificaciones y escribir el informe**

Cada fila se comprueba de esta forma:

- (2): el guion crea `betterAuth({...})` con un adaptador de memoria, lista las rutas que registra y guarda el resultado en `rutas_better_auth_1.7.10.txt`.
- (3) DOC-SENTRY-PY: los nombres de `send_default_pii`, `include_local_variables`, `max_request_body_size`, `before_send` y `before_send_transaction` en la firma de `sentry_sdk.init` de la versión fijada, y cómo apagar los parámetros de SQL.
- (3) DOC-XLSXWRITER: `strings_to_formulas`, `strings_to_urls` y `write_string` en una venv temporal con la versión que fijará B6.
- (3) DOC-SUPA-SUBIDA y DOC-AWS-S3: la documentación oficial.
- (4): las páginas de precios de Render y de Claude. Para Claude se usa la skill `claude-api`, nunca la memoria.
- `V-UUID7`: `python -c "import uuid; print(uuid.uuid7())"` con 3.14.10.
- `V-PYD-DECIMAL`: el resultado de la Tarea 11.
- `V-PW-EDGE`: queda `pendiente_cuentas`. No se corre `playwright install msedge` en Windows: ahí ejecuta el instalador de Edge con elevación (UAC). Se resuelve en la Tarea 24 con `verificar_edge.yml`.

Si una fila da `no_cumple` o `parcial`, se escriben su consecuencia (con el ID del requisito que el capítulo debe cambiar) y su dueño, y se avisa al fundador. B1 no empieza hasta que el capítulo dueño cambie el requisito (RF-ETP-010.CA3).

- [ ] **Step 4: Ver que pasa**

Run: `uv run pytest apps/api/pruebas/calidad/test_verificaciones_arranque.py -v`
Expected: `1 passed`.

- [ ] **Step 5: Commit**

```bash
git add docs/operacion/verificaciones-arranque.md infra/verificaciones apps/web/pruebas apps/api/pruebas/calidad/test_verificaciones_arranque.py .github/workflows/verificar_edge.yml
git commit -m "docs(arranque): verificaciones técnicas sin cuentas con sus fuentes"
```

### Task 24: GitHub y primer PR en verde

Cumple RF-PRU-006.CA1 (las 9 verificaciones corren de verdad en GitHub) y CA4 (minutos y duración p95); RF-PRU-009.CA4 (Dependabot activado); 08 RF-MET-020 y RF-MET-021.CA3 (ajustados por D3 y D13); RF-SEG-008.CA7 (fila de GitHub); y la verificación `V-PW-EDGE`.

**Requiere del fundador:**
1. Confirmar D13, y decidir D4 y D5 por escrito en `docs/operacion/costos.md`.
2. Tener el correo exclusivo de Abasto con 2FA y el gestor de contraseñas con 2FA (sirve Bitwarden gratis), y entregar el correo para `correo_contacto_plataforma`.
3. Tener su cuenta personal de GitHub con el correo exclusivo y 2FA (GitHub permite una cuenta gratis por persona).
4. En su terminal (PowerShell): `[Environment]::SetEnvironmentVariable("GH_CONFIG_DIR", "$env:USERPROFILE\.config\gh", "User")`; después, en una terminal nueva, `gh auth login --web --git-protocol https` y `gh auth setup-git` (sin eso, el `git push` del agente abre la ventana de Git Credential Manager). Al final, cerrar y volver a abrir Claude desktop, que no ve la variable nueva hasta reiniciarse.
5. Crear el repositorio privado `abasto` en su cuenta, o autorizar por escrito que el agente corra `gh repo create abasto --private --source C:\dev\abasto`.
6. Correr en su terminal `gh secret set HASHES_PROHIBIDOS` y `gh secret set HASHES_PROHIBIDOS --app dependabot` (las corridas de Dependabot no reciben los secretos de Actions), y pegar ahí el valor de la Tarea 17, nunca en el chat.
7. En la configuración del repositorio, activar las alertas y las actualizaciones de seguridad de Dependabot.
8. Aprobar `ci_minutos_mes_max` = 2000 (decisión 9).

**Files:**
- Create: `docs/operacion/costos.md` (servicio | plan | precio mensual | aprobado por | fecha; GitHub Free 0 USD, las decisiones D4 y D5, y los minutos de CI: por PR, por unión, uniones esperadas al mes y proyección contra `ci_minutos_mes_max`)
- Modify: `docs/operacion/secretos.md` (GitHub con 2FA y fecha; `HASHES_PROHIBIDOS` en Actions y en Dependabot); `docs/requerimientos/08-etapas-y-construccion.md` (RF-MET-020.CA1 y §3.6: repositorio en la cuenta personal en la versión 1 y Fase A sin cuentas; se citan C2, C6, D3 y D13); `docs/requerimientos/06-arquitectura-seguridad-y-rnf.md` (RF-PRU-006.CA7, con D3 y D4); `docs/requerimientos/00-convenciones-y-glosario.md` §8.6 (`ci_minutos_mes_max` = 2000 [PROPUESTA], minutos, P, 06 RF-PRU-006.CA4); `docs/operacion/versiones.md` (minutos y duración por PR); `docs/operacion/verificaciones-arranque.md` (`V-PW-EDGE`) y `apps/api/pruebas/calidad/test_verificaciones_arranque.py` (quita `V-PW-EDGE` de `PENDIENTES_CON_CUENTAS`)
- Test: verificaciones con `gh` y `test_verificaciones_arranque.py`

**Interfaces:**
- Consumes: todo lo de la Fase A.
- Produces: `origin` apuntando a `github.com/<usuario>/abasto`; las etiquetas `parche-seguridad`, `revision-aprobada`, `main-en-rojo`, `despliegue-fallido`, `empuje-directo` y `aviso-seguridad`.

- [ ] **Step 1: Comprobar que falta la sesión y que el entorno quedó listo**

Run: `gh auth status; echo "$GH_CONFIG_DIR"; git config --get-all credential.https://github.com.helper`
Expected: antes de los pasos del fundador, `You are not logged into any GitHub hosts`. Después: `Logged in to github.com`, la ruta `...\.config\gh` y una línea que contiene `gh auth git-credential`.

- [ ] **Step 2: Después de los pasos del fundador, conectar y empujar `main` por primera vez**

Run: `git remote add origin https://github.com/<usuario>/abasto.git && git push -u origin main`
Expected: el gancho `pre-push` deja pasar el primer empuje porque el sha remoto es cero, y `principal.yml` corre con `origen` en verde (primer empuje) y sin publicar, porque `DESPLIEGUE_PRUEBAS_ACTIVO` no existe.

- [ ] **Step 3: Crear las etiquetas**

Run: `for e in parche-seguridad revision-aprobada main-en-rojo despliegue-fallido empuje-directo aviso-seguridad; do gh label create "$e"; done`
Expected: `✓ Label "<e>" created` seis veces.

- [ ] **Step 4: Correr `verificar_edge.yml` y cerrar `V-PW-EDGE`**

`workflow_dispatch` exige el flujo en la rama por defecto, y ya llegó con el Step 2.
Run: `gh workflow run verificar_edge.yml && gh run watch $(gh run list --workflow verificar_edge.yml --limit 1 --json databaseId -q '.[0].databaseId')`
Expected: la corrida termina, y su resultado (con la URL de la corrida y la fecha) queda en la fila `V-PW-EDGE` del informe. `uv run pytest apps/api/pruebas/calidad/test_verificaciones_arranque.py -v` da `1 passed`.

- [ ] **Step 5: Comprobar el gancho con un commit nuevo y abrir el primer PR**

Run: `git switch -c b0/t24-cuentas && git add docs apps/api/pruebas/calidad/test_verificaciones_arranque.py && git commit -m "docs(operacion): cuentas de GitHub, costos y desviaciones D3 y D13" && git push --dry-run origin HEAD:main 2>&1 | tail -1; git push -u origin b0/t24-cuentas && gh pr create --fill`
Expected: `No se empuja a main: abre un PR y únelo con infra/ci/unir.py`, y después la URL del PR. (Con `HEAD` igual a `origin/main` no probaría nada: git no le pasa al gancho las referencias al día.)

- [ ] **Step 6: Ver las 9 verificaciones en verde, revisar y unir**

Run: `gh pr checks --watch`
Expected: 9 líneas `pass`.

Después, una sesión distinta de la autora (RF-MET-004.CA1) revisa el PR y deja su informe como comentario que empieza con `## Revisión independiente`. Solo entonces esa sesión agrega la etiqueta (`gh pr edit <pr> --add-label revision-aprobada`).
Run: `uv run python -m infra.ci.unir <pr>`
Expected: `PR #<n> unido en <sha>`, y en `principal.yml` el job `ya_verificado` da `si` y `verificaciones` queda saltado.

- [ ] **Step 7: Medir los minutos y proyectar el mes**

Desde `gh run view <id> --json jobs` de la corrida del PR se calculan la duración de la corrida más lenta (CA4: ≤ 20 min p95) y los minutos cobrados por PR (cada job se redondea al minuto) y por unión, multiplicados por las uniones esperadas al mes con 3 a 5 agentes. La duración va a `versiones.md` y la proyección contra `ci_minutos_mes_max` a `costos.md`, en el PR de la Tarea 25. Si la proyección supera `ci_minutos_mes_max`, el fundador decide antes de B1 entre un repositorio público y GitHub Pro, y su aprobación queda en `costos.md`.

- [ ] **Step 8: Comprobar el primer PR de Dependabot**

Expected: `seguridad` en verde en el primer PR de Dependabot (recibe `HASHES_PROHIBIDOS` desde su propio almacén). El resultado se anota en `secretos.md`, en el PR de la Tarea 25.

### Task 25: Supabase de pruebas

Cumple la verificación de arranque (1); RF-SEG-008.CA1, CA3 (contra Supabase), CA4, CA5 y CA7 (CA6 va en D14); RF-ARQ-006.CA1 y CA4 en el pooler; RNF-SEG-001.CA2 y CA3 (documentado). Adelanta RF-SEG-002.CA1 y CA4 (ID de B1; se cierra allá).

**Requiere del fundador:**
1. Crear la cuenta de Supabase con el correo exclusivo y 2FA, una organización Free y el proyecto `abasto-pruebas` en East US (North Virginia), `us-east-1`. La contraseña de `postgres` va solo a su gestor.
2. En el panel: desactivar la Data API (REST y GraphQL), activar "Enforce SSL", descargar el certificado raíz (no es secreto) y entregar el `project_ref` y el host del pooler (tampoco son secretos).
3. Pegar `infra/sql/verificar_bypassrls.sql` en el editor SQL y entregar el resultado (no contiene secretos).
4. Generar en su gestor las 5 contraseñas de los roles y correr `infra/local/aplicar_roles_remoto.ps1` en su terminal. El guion las pide con `Read-Host -AsSecureString`, junto con la URI de `postgres`, calcula cada verificador SCRAM con `infra/local/scram.py` (la clave va por la entrada estándar) y solo envía los verificadores: ninguna clave queda en el registro de pgaudit.
5. Pegar `infra/sql/pgaudit.sql` en el editor SQL (el orden con el paso 4 da lo mismo).
6. Correr en su terminal `gh secret set BD_MIGRACIONES_PRUEBAS_URL` y `gh secret set BD_RESPALDO_PRUEBAS_URL`, con las URI del pooler en modo sesión: usuarios `abasto_migraciones.<project_ref>` y `abasto_respaldo.<project_ref>`, puerto 5432 y `sslmode=verify-full&sslrootcert=infra/certificados/supabase-pruebas.crt`.
7. Correr `infra/verificaciones/conexion_pooler.py` con su URI de `abasto_worker` en una variable de su terminal.
8. En el editor SQL: `select count(*) from auth.users;` (RF-SEG-008.CA4) y `select extnamespace::regnamespace from pg_extension where extname = 'pgaudit';`, y entregar los dos resultados.

**Files:**
- Create: `infra/sql/verificar_bypassrls.sql` (`CREATE ROLE abasto_prueba_bypass NOLOGIN BYPASSRLS; SELECT rolname, rolbypassrls FROM pg_roles WHERE rolname = 'abasto_prueba_bypass'; DROP ROLE abasto_prueba_bypass;`), `infra/local/aplicar_roles_remoto.ps1`, `infra/sql/pgaudit.sql` (`create extension if not exists pgaudit with schema extensions;` y `alter role <r> set pgaudit.log to 'all'` para `postgres`, `abasto_migraciones` y `abasto_respaldo`), `infra/verificaciones/conexion_pooler.py` (con `verify-full`, `LISTEN` y `NOTIFY` por el modo sesión, y `select count(*) from auth.users`, que como `abasto_worker` debe dar `InsufficientPrivilege`: Supabase no da `USAGE` sobre `auth` a los roles propios), `infra/certificados/supabase-pruebas.crt`, `docs/operacion/revisiones-acceso.md`
- Modify: `docs/operacion/verificaciones-arranque.md` (filas 1, 3-DOC-SUPA-PGAUDIT, con el esquema en que quedó pgaudit, y V-SUPA-*), `docs/operacion/secretos.md` (Supabase con 2FA; secretos de los roles y `BD_RESPALDO_PRUEBAS_URL`; el resultado del primer PR de Dependabot), `docs/operacion/costos.md` (Supabase Free, 0 USD; la proyección de minutos de la Tarea 24), `docs/operacion/versiones.md` (duración de la Tarea 24), `apps/api/pruebas/calidad/test_verificaciones_arranque.py` (quita de `PENDIENTES_CON_CUENTAS` lo de Supabase)
- Test: el resultado de los guiones y `test_verificaciones_arranque.py`

- [ ] **Step 1: Ver que la prueba exige las filas de Supabase**

Se quitan de `PENDIENTES_CON_CUENTAS` `"1"`, `"3-DOC-SUPA-PGAUDIT"`, `"V-SUPA-LISTEN"`, `"V-SUPA-VERIFY-FULL"` y `"V-SUPA-DATA-API-SSL"`.
Run: `uv run pytest apps/api/pruebas/calidad/test_verificaciones_arranque.py -v`
Expected: FAIL, y la aserción lista esas cinco filas.

- [ ] **Step 2: Interpretar la verificación (1)**

Expected: `abasto_prueba_bypass | t`. Si sale `must be superuser` o `permission denied`, la fila 1 queda `no_cumple`, la tarea se detiene y el fundador decide la alternativa antes de B1 (06 RF-SEG-002.CA4).

- [ ] **Step 3: Comprobar los roles, la conexión y la superficie**

Expected: `aplicar_roles_remoto.ps1` termina con `Roles de Abasto aplicados`. `conexion_pooler.py` muestra `verify-full: ok`, `LISTEN/NOTIFY: ok` (o `sondeo`, que se anota como parcial: Procrastinate sigue funcionando por sondeo) y `auth: sin acceso (ok)`, que es la evidencia de aislamiento. Los resultados del paso 8 del fundador son `0` y `extensions`. Si pgaudit quedó en otro esquema, `objetos_en_public` igual ignora sus objetos (Tarea 6), y el esquema se anota en el informe.

- [ ] **Step 4: Completar el informe y los registros**

`revisiones-acceso.md` deja anotado que en Free el registro dura 1 día y que la revisión mensual de RF-SEG-008.CA6 no se puede hacer hasta B10 (D7).
Run: `uv run pytest apps/api/pruebas/calidad/test_verificaciones_arranque.py -v`
Expected: `1 passed`.

- [ ] **Step 5: Commit y PR**

```bash
git add infra/sql infra/local/aplicar_roles_remoto.ps1 infra/verificaciones infra/certificados docs apps/api/pruebas/calidad/test_verificaciones_arranque.py
git commit -m "feat(pruebas): proyecto Supabase con roles, superficie cerrada y verificación 1"
```

### Task 26: Render, Vercel y Sentry

Cumple RF-ARQ-001 (piezas desplegadas, D2); RF-ARQ-004.CA1 y CA5 (las regiones se comprueban en los paneles); RF-ARQ-011.CA1 (los secretos de pruebas no se repiten) y CA6; RF-OPS-003.CA1 y CA3 (Sentry real); RNF-SEG-001.CA1 (HTTPS y redirección); RF-SEG-008.CA7; y las verificaciones de arranque restantes.

**Requiere del fundador:**
1. Render: cuenta con el correo exclusivo y 2FA; autorizar la app de GitHub solo para `abasto`; crear el Blueprint desde `infra/render.yaml`, confirmando que ofrece la instancia gratis en Virginia (si no, se detiene: RF-ARQ-004.CA5); cargar `BD_API_URL` y `BD_TRABAJADOR_URL` (pooler en modo sesión con `abasto_api.<ref>` y `abasto_worker.<ref>` y `verify-full`), `CURSOR_CLAVE_HMAC` (generado en su terminal con `python -c "import secrets; print(secrets.token_urlsafe(48))"`) y `SENTRY_DSN_API`; crear el Deploy Hook y guardarlo con `gh secret set RENDER_GANCHO_PRUEBAS`.
2. Vercel: cuenta Hobby con 2FA; proyecto desde `abasto` con directorio raíz `apps/web` y Node 24.x; las variables `ABASTO_AMBIENTE=pruebas` y `NEXT_PUBLIC_SENTRY_DSN`; un token (`gh secret set VERCEL_TOKEN`); y las variables de repositorio, no secretas, `VERCEL_ORG_ID` y `VERCEL_PROJECT_ID` (`gh variable set`), que la CLI necesita para no pedir vincular el proyecto. No se crea un Deploy Hook: la web se publica con la CLI desde el commit verificado.
3. Sentry: organización Developer con región de datos de EE.UU. y 2FA; los proyectos `abasto-api` y `abasto-web`, sin grabación de sesiones; entregar los DSN en los paneles de Render y de Vercel.
4. Crear las variables de repositorio (no secretas) `API_PRUEBAS_URL` y `WEB_PRUEBAS_URL`.

**Files:**
- Modify: `docs/operacion/verificaciones-arranque.md` (V-RENDER-*, V-VERCEL-*), `docs/operacion/secretos.md` (Render, Vercel y Sentry con 2FA; la fecha de creación de cada secreto), `docs/operacion/costos.md` (Render gratis, Vercel Hobby y Sentry Developer, a 0 USD), `apps/api/pruebas/calidad/test_verificaciones_arranque.py` (`PENDIENTES_CON_CUENTAS = set()`)
- Test: `test_verificaciones_arranque.py` y comprobaciones con `gh` y `curl`

- [ ] **Step 1: Dejar el informe sin pendientes y ver que falla**

Run: `uv run pytest apps/api/pruebas/calidad/test_verificaciones_arranque.py -v`
Expected: FAIL, y la aserción lista las filas V-RENDER-* y V-VERCEL-*.

- [ ] **Step 2: Publicar `main` por primera vez desde GitHub**

Los secretos no salen de GitHub, así que la primera publicación corre en el job `republicar`.
Run: `gh workflow run principal.yml -f ref=$(git rev-parse origin/main) -f piezas=api,web && gh run watch $(gh run list --workflow principal.yml --event workflow_dispatch --limit 1 --json databaseId -q '.[0].databaseId')`
Expected: el job `republicar` en verde.

- [ ] **Step 3: Verificar los ganchos, el monorepo y HTTPS**

Run: `API=$(gh variable get API_PRUEBAS_URL); WEB=$(gh variable get WEB_PRUEBAS_URL); curl -s "$API/api/v1/salud"; curl -s "$WEB" | grep -o "Versión [0-9a-f]\{7\}"; curl -sI "${WEB/https:/http:}" | head -1; curl -sI "${API/https:/http:}/api/v1/salud" | head -1`
Expected: la `version` y el pie con el sha de `origin/main`, y una redirección `308` o `301` a `https://` en los dos casos (RNF-SEG-001.CA1).

Además, tras `deploy --prebuilt` (el paso 2 publica con `--env ABASTO_VERSION=<sha>`): `curl -s "$WEB" | grep -o "Versión [0-9a-f]\{7\}"` muestra los 7 primeros caracteres del sha desplegado y no uno fijo; si no, `esperar_web` agotaría el plazo y dispararía una vuelta atrás falsa. Se confirma también que `ABASTO_VERSION` no existe en las variables del proyecto de Vercel (`docs/operacion/secretos.md`). Y con `actionlint` (Tarea 24) sobre `principal.yml`.

Cada resultado se anota en el informe con su fuente: (a) el gancho de Render con `&ref=<sha>` despliega ese commit (V-RENDER-GANCHO-REF); (b) `vercel deploy --prebuilt --prod` publica el checkout exacto (V-VERCEL-CLI); (c) `vercel build` instala el workspace de npm desde el `package-lock.json` de la raíz (V-VERCEL-MONOREPO); (d) Render lee `infra/render.yaml` fuera de la raíz, y en el registro del build `echo $VIRTUAL_ENV` da `/opt/render/project/src/.venv` y existe `.venv/bin/abasto-api` (V-RENDER-BLUEPRINT). Si (d) falla, el archivo pasa a la raíz y se corrige 06 RF-ARQ-004.CA2 en esta misma tarea.

- [ ] **Step 4: Ver que pasa**

Run: `uv run pytest apps/api/pruebas/calidad/test_verificaciones_arranque.py -v`
Expected: `1 passed`.

- [ ] **Step 5: Commit y PR**

```bash
git add docs apps/api/pruebas/calidad/test_verificaciones_arranque.py
git commit -m "docs(pruebas): servicios de Render, Vercel y Sentry con verificaciones cerradas"
```

### Task 27: Primer despliegue en verde a pruebas

Cumple RF-ARQ-012.CA4, CA5 y CA7 (medido, con una migración de por medio); 08 RF-MET-010.CA2; RF-ETP-021.CA2 (el bloque queda publicado en pruebas desde `main` en verde); y la entrada 6 del Review Focus.

**Requiere del fundador:** crear la variable de repositorio `DESPLIEGUE_PRUEBAS_ACTIVO=si`.

**Files:**
- Create: `apps/api/migraciones/versions/20261101_1300_<rev>_comentario_esquema.py` (solo `COMMENT ON SCHEMA abasto IS 'Abasto: datos de negocio'`, y en `downgrade` el comentario vacío; existe para ensayar la vuelta atrás con la base adelantada)
- Modify: `docs/operacion/versiones.md` (duración del despliegue y de la vuelta atrás)
- Test: comprobaciones con `gh` y `curl`

Todos los `curl` de esta tarea usan antes `API=$(gh variable get API_PRUEBAS_URL); WEB=$(gh variable get WEB_PRUEBAS_URL)`.

- [ ] **Step 1: Ver que el despliegue todavía no corrió**

Run: `curl -s "$API/api/v1/salud"`
Expected: una `version` distinta del último commit de `main`, o un error de conexión.

- [ ] **Step 2: Unir un PR en verde (A) y seguir `principal.yml`**

Run: `uv run python -m infra.ci.unir <pr> && gh run watch $(gh run list --workflow principal.yml --limit 1 --json databaseId -q '.[0].databaseId')`
Expected: los jobs `origen`, `ya_verificado` y `desplegar_pruebas` en verde.

- [ ] **Step 3: Comprobar la salud en pruebas**

Run: `curl -s "$API/api/v1/salud"; curl -s "$WEB" | grep -o "Versión [0-9a-f]\{7\}"`
Expected: `{"estado":"ok","version":"<sha A>","esquema":"<cabeza>"}` y `Versión <7 primeros>`.

- [ ] **Step 4: Ensayar la vuelta atrás con la base adelantada y medirla**

Se une con `unir.py` un PR (B) que trae solo la revisión `comentario_esquema` (commit `feat(bd): comentario del esquema para ensayar la vuelta atrás`), y se espera su despliegue en verde. Después se vuelve a A sin bajar la migración:
Run: `date +%s; gh workflow run principal.yml -f ref=<sha A> -f piezas=api,web && gh run watch $(gh run list --workflow principal.yml --event workflow_dispatch --limit 1 --json databaseId -q '.[0].databaseId'); curl -s "$API/api/v1/salud"; curl -s "$API/api/v1/salud/lista"; date +%s`
Expected: en menos de 15 min (CA7), `/api/v1/salud` responde `<sha A>` y `/api/v1/salud/lista` responde 200 con `esquema` = la revisión de B, porque el código de A trata la revisión desconocida como base adelantada. Después se vuelve a publicar B con `gh workflow run principal.yml -f ref=<sha B> -f piezas=api,web`, y los dos tiempos van a `versiones.md`.

- [ ] **Step 5: Commit y PR**

```bash
git add docs/operacion/versiones.md
git commit -m "docs(pruebas): primer despliegue en verde y ensayo de vuelta atrás"
```

### Task 28: Demo de cierre de B0

Cumple 08 RF-ETP-011.CA1 a CA4, RF-ETP-021.CA1 y CA4, y la demo de la fila B0 de 08 §3.2. Cubre también los CA que solo se comprueban en la demo (RF-ETP-020.CA1).

**Requiere del fundador:** revisar la demo en pruebas y aprobarla, o dejar observaciones, con fecha.

**Requiere del editor jefe:** aprobar la corrección de la fila B0 de 08 §3.2 con la tabla D14 (RF-ETP-010.CA1), antes del Step 2.

**Files:**
- Create: `docs/demos/2026-11-<dd>-b0-cimientos.md` (fecha, guion, datos, resultado esperado y obtenido por paso, los CA que cubre cada paso, observaciones, y la aprobación con fecha)
- Create: `apps/api/pruebas/calidad/test_cobertura_b0.py`
- Modify: `apps/api/pruebas/utiles_especificacion.py` (`criterios_de_bloque`, `criterios_citados`, `criterios_diferidos`)
- Modify: `docs/requerimientos/08-etapas-y-construccion.md` §3.2, fila B0: los CA de la tabla D14 con su bloque de destino, citando C1 a C5 o la decisión del plan de cada uno
- Modify: `docs/plan/README.md` (B0 cerrado, con la fecha de la aprobación)
- Test: `test_cobertura_b0.py` y el propio guion, paso por paso

**Interfaces:**
- Consumes: `RUTA_08`, `RUTA_PLAN`, `RUTAS_CAPITULOS` (Tarea 1) y `criterio_de` (Tarea 21).
- Produces, en `utiles_especificacion.py`: `criterios_de_bloque(ruta_08: Path, bloque: str, capitulos: Mapping[str, Path]) -> set[str]` (lee la fila del bloque en 08 §3.2, expande los rangos como `RF-ARQ-001 a 003` y, para cada ID, sus CA desde 06 o 07, como `RF-ARQ-001.CA1`); `criterios_citados(raiz: Path) -> set[str]` (los de los `criterio(...)` de pytest, los títulos de Vitest y Playwright que empiezan con un ID, y la columna "CA" de `docs/demos/*-b0-*.md`); y `criterios_diferidos(ruta_plan: Path) -> set[str]` (solo los CA de las filas de la tabla "CA de IDs de B0 que se cierran en otro bloque (D14)", es decir, las filas que siguen a ese encabezado, con los rangos `CAn a CAm` expandidos; no lee las filas D1 a D13, porque nombran también CA que B0 sí cumple, como los que D6 ajusta a pruebas).

En el guion se usan solo los datos sintéticos de B0: los planes, las claves y los feriados sembrados, y un RUT y un correo de ejemplo de `infra/seeds` (`12345678-5`, `usuario0001@abasto.test`). No se usan datos del prototipo (CA4). Los `curl` usan antes `API=$(gh variable get API_PRUEBAS_URL); WEB=$(gh variable get WEB_PRUEBAS_URL)`.

| Paso | Acción | Resultado esperado | CA |
|---|---|---|---|
| 1 | Rama `demo/aislamiento-rojo` con una revisión que solo ejecuta `ALTER TABLE abasto.feriado NO FORCE ROW LEVEL SECURITY` (en `downgrade`, `FORCE`), sin tocar modelos. Se abre el PR, y la sesión revisora deja su comentario y la etiqueta, para que lo único pendiente sea la prueba | `aislamiento` en rojo con `("rls_forzada", "abasto.feriado")`; las otras 8 en verde | RF-PRU-006.CA1 |
| 2 | `uv run python -m infra.ci.unir <pr>` | Un solo motivo, `La verificación aislamiento no está en verde (FAILURE)`, y no se une | RF-PRU-006.CA2 |
| 3 | Se muestra que no corrió `principal.yml` ni `desplegar_pruebas` para ese commit | No hay corrida, y `/api/v1/salud` sigue con la versión anterior | RF-PRU-006.CA3 |
| 4 | Se cierra el PR sin unir; un PR en verde se une con `unir.py` | Las 9 verificaciones `pass` y `principal.yml` en verde, con la publicación en pruebas | RF-ETP-021.CA2 |
| 5 | Se muestra que solo existe el ambiente de pruebas (la lista de servicios en Render y Vercel) | No hay un servicio ni un ambiente `produccion` (C2) | RF-ARQ-012.CA4 |
| 6 | `curl "$API/api/v1/salud"` | `{"estado":"ok","version":"<sha>","esquema":"<cabeza>"}` | RF-ARQ-012.CA5 |
| 7 | La web de pruebas | Pie `Versión <sha7>` y franja "Ambiente de pruebas" | RF-ARQ-011.CA5 |
| 8 | Se abre `docs/operacion/verificaciones-arranque.md` | Todas las filas resueltas con su fuente; los `no_cumple` y `parcial`, con su consecuencia y su dueño | RF-ETP-010.CA3 |
| 9 | Se muestran `docs/operacion/costos.md` y `secretos.md` | 0 USD al mes; secretos sin valores y ninguno repetido entre local y pruebas; las cuentas con 2FA y su fecha | RF-ARQ-011.CA1, RF-SEG-008.CA5, RF-SEG-008.CA7 |
| 10 | `curl -s -o /dev/null -w "%{http_code}" https://<project_ref>.supabase.co/rest/v1/` | `404`: la Data API está desactivada | RF-SEG-008.CA1 |
| 11 | El fundador corre `select count(*) from auth.users;` en el editor SQL | `0` | RF-SEG-008.CA4 |
| 12 | `curl -sI "${WEB/https:/http:}" \| head -1` | Una redirección `308` o `301` a `https://` | RNF-SEG-001.CA1 |
| 13 | Se muestra en `versiones.md` la duración de las corridas del pipeline de B0 | p95 ≤ 20 min | RF-PRU-006.CA4 |
| 14 | Se muestra en `versiones.md` la vuelta atrás de la Tarea 27 | ≤ 15 min, sin bajar migraciones | RF-ARQ-012.CA7 |

- [ ] **Step 1: Escribir la prueba de cobertura y verla fallar**

```python
@pytest.mark.criterio("RF-ETP-020.CA1", "RF-ETP-021.CA1")
def test_cada_criterio_de_b0_tiene_prueba_o_paso() -> None:
    faltan = criterios_de_bloque(RUTA_08, "B0", RUTAS_CAPITULOS) - criterios_citados(RAIZ_REPO) - criterios_diferidos(RUTA_PLAN)
    assert faltan == set()
```

Se agrega en el mismo archivo una prueba con un plan de juguete (`tmp_path`) que tiene una fila D6 que nombra `RF-BD-028.CA2` y una tabla D14 con una sola fila, `RF-ARQ-001.CA1`:

```python
@pytest.mark.criterio("RF-ETP-020.CA1")
def test_un_ca_citado_en_una_fila_d_no_cuenta_como_diferido(tmp_path: Path) -> None:
    plan = tmp_path / "plan.md"
    plan.write_text(PLAN_DE_JUGUETE, encoding="utf-8")  # D6 cita RF-BD-028.CA2; la tabla D14 solo tiene RF-ARQ-001.CA1
    assert criterios_diferidos(plan) == {"RF-ARQ-001.CA1"}
```

Run: `uv run pytest apps/api/pruebas/calidad/test_cobertura_b0.py -v`
Expected: FAIL, y la aserción lista los CA que solo cubre la demo (los de la columna "CA" del guion, que todavía no existe).

- [ ] **Step 2: Corregir 08 §3.2 y escribir el guion con los resultados esperados (todavía sin los obtenidos)**

Con la aprobación del editor jefe, la fila B0 de 08 §3.2 queda con la lista de D14. Después:
Run: `uv run pytest apps/api/pruebas/calidad/test_cobertura_b0.py -v`
Expected: `1 passed`. Si falta un CA que no está en el guion ni en D14, se agrega su prueba en la tarea dueña antes de seguir.

- [ ] **Step 3: Correr los pasos 1 a 14 en pruebas y anotar lo obtenido**

Expected: cada paso coincide con lo esperado. Si uno falla, el bloque sigue abierto, y el cambio pasa por el capítulo dueño antes de corregirse (RF-ETP-011.CA3).

- [ ] **Step 4: Revisar la demo con el fundador y anotar su aprobación y sus observaciones**

- [ ] **Step 5: Marcar B0 cerrado, commit y PR**

En `docs/plan/README.md`, B0 pasa a `cerrado el <fecha de la aprobación>` (RF-ETP-021.CA4).

```bash
git add docs/demos docs/plan/README.md docs/requerimientos/08-etapas-y-construccion.md apps/api/pruebas/calidad/test_cobertura_b0.py apps/api/pruebas/utiles_especificacion.py
git commit -m "docs(demos): demo de cierre de B0 aprobada por el fundador"
```

---

## Autorrevisión

**Cobertura de los IDs de B0 (08 §3.2).** La comprueba `test_cada_criterio_de_b0_tiene_prueba_o_paso` (Tarea 28): todo CA de la fila B0 está en un `criterio(...)`, en un título de Vitest o Playwright, en la columna "CA" del guion de la demo o en la tabla D14 de CA que se cierran en otro bloque. Las filas D1 a D13 no cuentan como diferidos: los CA que D6 ajusta a pruebas (por ejemplo RF-BD-028.CA2 y CA5) tienen que tener su prueba o su paso.

| ID | Tareas |
|---|---|
| RF-ARQ-001 | 6 (CA3), 13 (CA6), 14 (D2), 25 y 26; CA1, CA2, CA4 y CA5 en D14 |
| RF-ARQ-002 | 1 (CA2), 8 (CA4), 9 y 14 (CA3), 17 (CA4) y 21 (CA1 y CA5) |
| RF-ARQ-003 | 1 y 15 (CA1), 14 (CA5), 19 (CA3), 21 (CA1 en Render) y 23; CA2 y CA4 en D14 |
| RF-ARQ-006 | 8 (CA4), 9 (CA1, CA3 y CA5), 10 (CA6) y 25; CA2 y parte de CA5 en D14 |
| RF-ARQ-011 | 1 (CA4), 2 y 17 (CA3), 15 (CA5 y CA6), 17 (CA2) y 28 (CA1) |
| RF-ARQ-012 | 3 (CA1 y CA6), 7 (CA1 y CA3), 12 (CA5 y CA7), 22 (CA2, CA4, CA5 y CA7) y 27 y 28 (CA7 medido) |
| RF-SEG-008 | 6 (CA2 y CA3), 8 (CA7), 22 (CA3 en pruebas), 25 y 28 (CA1, CA4, CA5 y CA7); CA6 en D14 |
| RF-SEG-014 | 8 (CA2, CA4 a CA6), 15 (CA4 web), 19 (CA1) y 20 y 21 (CA3, D5) |
| RF-SEG-018 | 10 (CA5 y CA6), 12 (CA3, CA4 y CA7) y 15 (CA1 y CA7); CA2 y parte de CA3 en D14 |
| RF-OPS-003 | 13 (CA1 a CA4), 14 (CA1 trabajador), 15 (CA1 a CA4 web) y 26; CA5 en D14 |
| RF-OPS-004 | 10, 13 y 15 (CA2 web) |
| RF-PRU-001 | 5 y 6; parte de CA1 y CA5 en D14 |
| RF-PRU-006 | 20, 21, 22, 24 y 28 |
| RF-PRU-008 | 7; CA4 en D14 |
| RF-PRU-009 | 19 y 20 |
| RF-PRU-010 | 17; CA3 en D14 |
| RF-BD-001 | 3, 4 y 5; CA6 en D14 |
| RF-BD-003 | 3, 6 (CA8 con los siete roles), 9, 12 y 13 (CA4); CA7 en D14 |
| RF-BD-027 | 3, 7 (CA2 a CA4, CA6 y CA7), 9 y 12 (CA5) y 14 (CA8 Procrastinate); parte de CA8 en D14 |
| RF-BD-028 | 3 (CA1 y CA4), 7 (CA2, CA5 y CA6) y 22 (CA7); CA3 en D14 |
| RF-BD-029 | 4; CA2 en D14 |
| RF-API-001 | 11, 12 y 16 |
| RF-API-003 | 10; CA6 en D14 |
| RF-API-004 | 11 |
| RNF-BD-001 | 7 y 22 |
| RNF-BD-002 | 5 y 6 |
| RNF-API-001 | 16 |
| RNF-ARQ-001 | 15 y 18 |
| RNF-SEG-001 | 8 (CA2), 25 (CA2 y CA3 documentado) y 26 y 28 (CA1); CA4 en D14 |
| Verificaciones de arranque | 23 a 26 |
| Demo (RF-ETP-011) | 28 |

**Lo que queda fuera de B0:** los CA de la tabla D14, con su bloque; RF-ARQ-011, fila Local (almacenamiento y buzón), en B3 y B1 (D1); y el uso de `procrastinate` por `abasto_api` para encolar, en B3.

**Adelantos (CA de otros bloques que B0 cumple y que se cierran en su bloque dueño; decisiones 2 y 3):**

| CA | Tarea | Bloque dueño |
|---|---|---|
| 06 RF-SEG-002.CA1 a CA6 | 2, 6, 8 y 25 | B1 |
| 06 RF-SEG-003.CA2 y CA4 | 11 y 9 | B1 |
| 06 RF-PRU-003.CA7 | 5 | B1 |
| 07 RF-API-008 (rutas de salud) | 12 | B1 |
| 06 RF-SEG-025.CA3 | 19 | B2 |
| 07 RF-API-018.CA2 | 13 | B3 |
| 06 RF-OPS-005.CA1 y CA2 | 12 | B10 |
| 06 RF-PRU-004.CA3 | 21 | B10 |

**Consistencia de nombres:**

- `UrlsBase`, `urls_base`, `aplicar_migraciones`, `bajar_migraciones` y `url_sqlalchemy` (que pasa de `bd_local` al adaptador sin cambiar de firma) se usan igual en las Tareas 2, 3, 7 y 9.
- `Base` nace vacía en la Tarea 3 (`modelos/base.py`) y la Tarea 4 le registra los modelos.
- `ClavesPlataforma` se define en la Tarea 9, crece en la Tarea 10 con `api_reintento_despues_segundos` y la usan las Tareas 11, 12, 14 y 22.
- `fabrica_de_bucle` es de la Tarea 9 y la usan `iniciar_api` (12), `iniciar_trabajador` (14), `cliente_de` (12) y `infra/pruebas_comunes.py` (1, con `asyncio.SelectorEventLoop`).
- `solicitud_actual` y `MiddlewareSolicitud` son de la Tarea 10; la Tarea 13 solo les agrega el registro.
- `VERIFICACIONES` se define una sola vez (Tarea 20) y la usan las Tareas 21 y 22.
- `Hallazgo` y las fixtures `conexion_migrada` y `conexion_desechable` se usan con el mismo nombre en las Tareas 5, 6 y 19; `config_migrada` y `motores_migrados` nacen en la Tarea 9.
- El modo `BD_OBJETIVO_URL` y el marcador `cabeza_propia` nacen en las Tareas 7 y 1, y los usan la compatibilidad (7) y el despliegue (22).
- `CodigoError`, `ErrorAbasto` y `CampoInvalido` son de la Tarea 10 y los consumen las Tareas 11 y 12.
- `cabeza_esperada` es de la Tarea 9, y `estado_de_revision` de la Tarea 12; los usan las Tareas 12, 18 y 22.
- Sin ñ en los identificadores (00 §3.1): `rol_temporal_dueno`, `dueno_indebido`.

**Review Focus:** cada una de las 6 entradas tiene su prueba en la tarea dueña: la 1 en la Tarea 12, la 2 en la Tarea 22, la 3 en la Tarea 11, la 4 en las Tareas 10 y 12, la 5 en la Tarea 2 y la 6 en la Tarea 12, con su ensayo en la Tarea 27.

**Proporción:** el plan fija firmas, valores, nombres, comandos y pruebas. Los cuerpos quedan para quien implementa, salvo lo que la firma no determina y en Windows o en los planes gratis cambia el resultado: el dígito verificador, el cursor firmado, la detección de rupturas del contrato, las reglas del catálogo, el orden del arranque vigilado, el arranque de `pg_ctl` sin heredar la salida, los verificadores SCRAM y el bucle selector de asyncio.
