# Abasto

Abasto le dice a una pyme chilena qué comprar, cuánto y cuándo. Este repositorio tiene la API (`apps/api`), el motor (`packages`), la web (`apps/web`), los recorridos de extremo a extremo (`pruebas_e2e`) y las herramientas de CI y de arranque local (`infra`). Los requerimientos están en `docs/requerimientos/` y el plan del bloque B0 en `docs/plan/`.

Esta guía deja un equipo Windows 11 con Git Bash listo para levantar todo en local, sin Docker, sin cuentas y sin secretos. Nada de lo que se describe aquí llama a servicios externos ni a Claude.

## 1. Requisitos

| Herramienta | Versión | Dónde se fija |
|---|---|---|
| Git y Git Bash | cualquiera reciente | |
| uv | 0.13.6 | `docs/operacion/versiones.md` |
| Python | 3.14.10 | `.python-version`; `uv sync` lo baja solo |
| Node.js (trae npm 11.19.1) | 24.22.2 | `.nvmrc` y `docs/operacion/versiones.md` |
| PostgreSQL portátil | 17.11 | `infra/local/binarios.toml` |
| gitleaks | 8.30.1 | `infra/local/binarios.toml` |
| Runtime de Visual C++ x64 | el vigente | lo necesita PostgreSQL en Windows |

uv se instala según docs.astral.sh/uv y Node con el zip de Windows x64 de `nodejs.org/dist/v24.22.2/`, comprobando su suma contra `SHASUMS256.txt` de esa misma carpeta. Para que Git Bash los encuentre, el `PATH` de cada sesión lleva sus carpetas; por ejemplo:

```bash
export PATH="$LOCALAPPDATA/Programs/uv:$LOCALAPPDATA/Programs/node:$HOME/.local/bin:$PATH"
```

### Binarios portátiles (instalación manual)

No hay instalador automático (queda para el bloque B10). PostgreSQL y gitleaks se bajan a mano, a una carpeta nueva y vacía de `~/.cache/abasto-descargas`, se comprueba su suma sha256 y se extraen a `%LOCALAPPDATA%\Programs\abasto`. Las URL y las sumas que siguen son las de `infra/local/binarios.toml`; si ese archivo cambia, manda él.

Todo este bloque va en PowerShell. No se usan instaladores MSI ni EXE.

**PostgreSQL 17.11**

```powershell
$d = "$HOME\.cache\abasto-descargas\postgresql-17.11"
New-Item -ItemType Directory $d
Invoke-WebRequest "https://get.enterprisedb.com/postgresql/postgresql-17.11-2-windows-x64-binaries.zip" -OutFile "$d\postgresql.zip"
(Get-FileHash -Algorithm SHA256 "$d\postgresql.zip").Hash.ToLower()
# Debe ser exactamente: 2f868d77832f5cbc62182a0ca57f02df14d33d85ce0d0bbaaeb0de3a7029bd2b
$destino = "$env:LOCALAPPDATA\Programs\abasto\postgresql-17.11"
New-Item -ItemType Directory $destino
tar.exe -xf "$d\postgresql.zip" --exclude "pgsql/pgAdmin 4" --exclude "pgsql/StackBuilder" -C $destino
& "$destino\pgsql\bin\postgres.exe" --version
```

Se excluyen pgAdmin y StackBuilder porque PowerShell 5.1 no maneja sus rutas largas. EDB no publica una suma ni firma los programas del zip: la suma de arriba es la huella de la primera descarga que aceptó el fundador el 01-11-2026. El zip pesa 340.722.468 bytes. Si la suma no coincide, se borra la descarga y no se sigue.

**Runtime de Visual C++ x64.** PostgreSQL lo necesita (`requiere_vcredist = true`). Si falta, `postgres.exe --version` termina con `-1073741515` y `levantar` falla en `initdb` con el código `3221225781` y sin mensaje. Se instala, desde la propia sesión del usuario, el redistribuible oficial de Microsoft: `https://aka.ms/vs/17/release/vc_redist.x64.exe` (`vc_redist.x64.exe`). No se copian DLL sueltas de otras aplicaciones.

**gitleaks 8.30.1**

```powershell
$d = "$HOME\.cache\abasto-descargas\gitleaks-8.30.1"
New-Item -ItemType Directory $d
Invoke-WebRequest "https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_windows_x64.zip" -OutFile "$d\gitleaks.zip"
(Get-FileHash -Algorithm SHA256 "$d\gitleaks.zip").Hash.ToLower()
# Debe ser exactamente: d29144deff3a68aa93ced33dddf84b7fdc26070add4aa0f4513094c8332afc4e
$destino = "$env:LOCALAPPDATA\Programs\abasto\gitleaks-8.30.1"
New-Item -ItemType Directory $destino
Expand-Archive "$d\gitleaks.zip" -DestinationPath $destino
& "$destino\gitleaks.exe" version
```

Las rutas finales son las que `preparar_env` escribe en `.env` como `ABASTO_PG_BIN` y `ABASTO_GITLEAKS`. Si instalas en otro lado, cambia esas dos variables de `.env`. En Linux (CI) el PostgreSQL sale del `PATH` y gitleaks lo instala `infra/ci/instalar_gitleaks.sh`.

## 2. Preparar el repositorio

Desde la raíz, en Git Bash y en este orden:

```bash
uv sync --frozen
npm ci
uv run python -m infra.local.preparar_env
uv run python -m infra.local.levantar
```

- `uv sync --frozen` crea `.venv` con las versiones exactas de `uv.lock`.
- `npm ci` instala las dependencias de la web y de los recorridos con las versiones exactas de `package-lock.json`.
- `preparar_env` copia `.env.example` a `.env` con valores locales, claves propias y un puerto libre para PostgreSQL, y activa los ganchos de git de `.githooks`. No sobrescribe un `.env` que ya existe. `.env` nunca se sube al repositorio.
- `levantar` inicia (o reusa) el PostgreSQL 17 de este worktree en `.local/pg/`, deja la base `abasto` con sus roles y las migraciones al día, y carga los datos sintéticos. Es repetible. Termina con `Abasto local listo en 127.0.0.1:<puerto> (base abasto, revisión <cabeza>)`.

Para parar la base: `uv run python -m infra.local.levantar --detener`.

## 3. Correr las piezas

Cada pieza va en su propia terminal, con la base ya levantada.

**API** (puerto 8000, el `PORT` de `.env`):

```bash
uv run --env-file .env abasto-api
```

**Trabajador** (Procrastinate, rol `abasto_worker`; en `.env`, `TRABAJADOR_EN_PROCESO=no` porque corre aparte de la API):

```bash
uv run --env-file .env abasto-trabajador
```

**Web** (puerto 3000). La web no lee `.env`: necesita `ABASTO_AMBIENTE` y `ABASTO_VERSION` en el entorno, y sin ellos no arranca. Primero se construye:

```bash
export ABASTO_AMBIENTE=local ABASTO_VERSION=local
npm run build -w apps/web
npm run start -w apps/web -- -p 3000
```

La web muestra el pie `Versión local` y la franja `Ambiente local`.

**Salud.** La API de salud vive bajo `/api/v1`; `/salud` sin el prefijo responde 404.

| URL | Responde |
|---|---|
| `http://localhost:8000/api/v1/salud` | 200 con `{"estado":"ok","version":"local","esquema":"<cabeza>"}`, sin consultar la base |
| `http://localhost:8000/api/v1/salud/lista` | 200 `{"estado":"lista",...}` cuando la base está al día; 503 si no |
| `http://localhost:3000/` | 200 |

Cada servicio se detiene con Ctrl+C en su terminal.

## 4. Verificar antes de unir

```bash
uv run python -m infra.ci.verificar_local
uv run python -m infra.ci.verificar_local --recorridos
```

Corre en local el equivalente de las 9 verificaciones de `verificaciones.yml`, sobre la rama al día con `main`. Levanta la base si no estaba y la detiene al terminar. Termina con `Verificaciones locales en verde` solo si corrieron las 9 y ninguna falló. `--recorridos` suma los recorridos en tres navegadores (unos 2 minutos, puertos 3000 y 8000, y los navegadores de Playwright de `PLAYWRIGHT_BROWSERS_PATH`). `--solo calidad,motor` corre solo las verificaciones nombradas y `--base <ref>` cambia la referencia de comparación.

Las pruebas sueltas: `uv run pytest`, `uv run ruff format --check .`, `uv run ruff check .`, `uv run mypy`, y para la web `npm run prueba -w apps/web`, `npm run lint -w apps/web` y `npm run tipos -w apps/web`.

**Si Windows bloquea el Python del `.venv`.** En el equipo del fundador, el Control inteligente de aplicaciones de Windows bloquea `.venv/Scripts/python.exe` y `uv run python` falla con «Una directiva de Control de aplicaciones bloqueó este archivo». No se toca esa protección: `infra/local/py.sh` (Git Bash) y `infra/local/py.ps1` (PowerShell) corren el intérprete base de uv que nombra `.venv/pyvenv.cfg`, con los paquetes del `.venv` por `PYTHONPATH`, y usan el del `.venv` cuando sí corre. Reemplazan a `uv run python` (antes, `uv sync --frozen`):

```bash
sh infra/local/py.sh -m pytest -p no:xdist apps/api/tests/cuentas   # una carpeta, sin paralelismo
sh infra/local/py.sh -m infra.local.levantar
```

Los ganchos de Git, `levantar_3010.ps1` y `levantar_abasto.ps1` ya lo usan. `ABASTO_PY_BASE=1` fuerza el intérprete base.

## Prototipo del flujo de compra (solo local)

Con la base levantada (sección 2), en Git Bash:

```bash
uv run --env-file .env python -m infra.seeds.prototipo            # 3 empresas ficticias y planillas; --limpiar parte de cero
uv run --env-file .env abasto-api                                 # terminal 1
set -a; . ./.env; set +a; export ABASTO_VERSION=local             # terminal 2
npm run build -w apps/web && npm run start -w apps/web -- -p 3000
```

Abre `http://localhost:3000/entrar-local` (404 fuera del ambiente local) y sube, en orden, las planillas de `docs/datos_prueba/<empresa>/`. Las cuentas generadas quedan en `.local/credenciales_prueba.json`, fuera de git. El recorrido en navegador es `pruebas_e2e/recorrido_cliente_local.mjs` (abajo); las descargas en Excel y PDF las prueba `apps/api/pruebas/cuentas/test_flujo_compra.py`.

## Recorrido de un cliente nuevo (solo local)

Con la base levantada, en PowerShell: `powershell -ExecutionPolicy Bypass -File infra/local/levantar_3010.ps1 -Construir` deja la API en 8010 y la web en 3010 (`BETTER_AUTH_URL` coherente). Abre `http://localhost:3010/registro`. En local, el enlace de verificación aparece en pantalla. `/entrar-local` sigue como atajo.

**Lanzador de doble clic.** `infra/local/levantar_abasto.cmd` abre su propia ventana y levanta, en orden, el PostgreSQL de este worktree (`postgres.exe` directo, en el `BD_PUERTO` de `.env`), la API en 8010, el trabajador y la web en 3010; compila la web si no hay compilación. Lo que ya escucha no se vuelve a levantar. Como no dependen de la sesión de Claude ni de otra terminal, siguen corriendo al cerrar la ventana. Para recompilar: `levantar_abasto.cmd -Construir` desde una terminal. Registros en `.local/logs` y `.local/pg`.

**Abastin.** Usa Claude o Gemini según `ABASTO_IA_PROVEEDOR` (vacía = Claude; `docs/operacion/puesta-en-linea.md` §9 bis). Lee `ANTHROPIC_API_KEY` (o `GEMINI_API_KEY`) del entorno de la API; la clave nunca va en un archivo. En esa misma terminal: `$env:ANTHROPIC_API_KEY = "<tu clave>"`, detén el proceso de 8010 y vuelve a correr el script. Sin clave, el panel muestra un aviso y el resto funciona.

`node pruebas_e2e/recorrido_cliente_local.mjs` recorre todo en un navegador (`BASE`, `CAPTURAS`).

## Panel del fundador (solo local)

La marca de super-admin no se da desde la web ni la API: solo con el comando `abasto-admin`, que corre con `BD_MIGRACIONES_URL` y exige una cuenta que ya existe, con el correo verificado y sin empresas (01 RF-ADM-001.CA1).

1. Crea la cuenta del fundador. Con tu correo real: regístrate en `/registro`, abre el enlace de verificación (en local aparece en pantalla) y **no** crees una empresa. Para una cuenta de prueba: `uv run --env-file .env python -m infra.seeds.fundador_local` deja `fundador@abasto.test` verificada y su contraseña en `.local/credenciales_prueba.json`.
2. Dale la marca: `uv run --env-file .env abasto-admin otorgar-super-admin <correo>`. Responde `Listo: <correo> ahora es super-admin (n de m).`; repetirlo no cambia nada.
3. Entra en `/entrar` con esa cuenta (o en `/entrar-local`, botón «Entrar a Panel del fundador»): vas directo a `/plataforma`.

El panel muestra empresas, solicitudes de plan Pago (agendar, integrar, activar a mano, descartar), la integración del sistema de ventas y el acceso de soporte. Para ver datos de una empresa, pide el acceso en su ficha; un Administrador lo autoriza en «Plan y soporte» y recién ahí aparece «Entrar en modo soporte». `powershell -ExecutionPolicy Bypass -File infra/local/levantar_3030.ps1 -Construir` levanta esta rama en 8030 y 3030.

Comprador digital (05 §3.15): `powershell -ExecutionPolicy Bypass -File infra/local/levantar_3040.ps1 -Construir` levanta la API en 8040, el trabajador (revisión diaria de Abastin y correos de OC) y la web en 3040. La bandeja está en `/abastin`; el recorrido es `CANAL=msedge BASE=http://localhost:3040 node pruebas_e2e/recorrido_comprador_digital.mjs`.

## 5. Más documentación

- `docs/operacion/versiones.md`: versiones fijadas y la regla de los 14 días.
- `docs/operacion/secretos.md`: qué secretos existen y dónde viven.
- `docs/operacion/verificaciones-arranque.md`: verificaciones de arranque y su estado.
- `docs/operacion/feriados.md`: de dónde salen los feriados.
- `docs/plan/2026-11-01-b0-cimientos.md`: el plan del bloque B0.
