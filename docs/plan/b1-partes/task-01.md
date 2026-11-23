### Task 1: Dependencias de B1 y DDL de Better Auth

**Revisión de Alembic (D43):** sí: `better_auth_<v>` sobre la de Procrastinate de B0. Primera de la cadena.

Cumple 06 RF-ARQ-003.CA2 (segunda fijación, D14 de B0); 06 RF-SEG-009.CA2; 07 RF-BD-026.CA1; 07 RF-BD-026.CA8 (los nombres de columna de Better Auth se ajustan al DDL real y ninguna prueba define sus propias tablas; las pruebas de los disparadores son de la Tarea 5 y corren sobre este DDL); 07 RF-BD-027.CA8 (D14 de B0; la parte de Procrastinate ya quedó en la Tarea 14 de B0). Corrige, citando C3, D15 y D29: 06 RF-SEG-012, RF-ARQ-005.CA1, RF-SEG-011.CA9, RF-SEG-009.CA2 y la fila "Identidad (Better Auth)" de §10; 07 §3.3.4 (`app.sesion_vigente`), RF-BD-026.CA1, CA2 y CA8, y la fila `tiene_2fa` de `usuario`. No adelanta ningún ID de otro bloque. No hay nada que deba hacer el fundador: ninguna cuenta ni decisión suya entra en esta tarea.

**Files:**
- Create: `infra/ci/fijacion.py` (corte de la regla de 14 días, versión elegible y tabla de `versiones.md`), `infra/ci/pruebas/test_fijacion.py`
- Create: `infra/local/ddl_better_auth.py` (genera el DDL con la CLI contra una base vacía y desechable), `infra/local/pruebas/test_ddl_better_auth.py`
- Create: `apps/web/src/lib/auth/esquema.ts` (solo para generar el DDL; no lo importa ninguna pantalla ni ruta), `apps/web/src/lib/auth/esquema.test.ts`
- Create: `apps/api/migraciones/datos/better_auth_<v>_esquema.sql` (la salida de la CLI de la versión fijada; con `better-auth` 1.7.10, `better_auth_1.7.10_esquema.sql`)
- Create: `apps/api/migraciones/versions/20261102_1500_c8d41f6a0e92_better_auth_1_7_10.py` (con otra versión de `better-auth`, el slug lleva esa versión con guiones bajos)
- Create: `apps/api/pruebas/migraciones/test_better_auth.py`, `apps/api/pruebas/calidad/test_reautenticacion_en_la_especificacion.py`
- Modify: `.npmrc` (`before=<corte>`), `pyproject.toml` de la raíz (`exclude-newer` y fuera `exclude-newer-package`), `apps/api/pyproject.toml` (`pyjwt[crypto]`), `apps/web/package.json` (`better-auth`, `pg`; dev: `@better-auth/cli`, `@types/pg`), `package.json` de la raíz y de `apps/web` y `pruebas_e2e/package.json` (solo las versiones que el corte nuevo cambie), `package-lock.json`, `uv.lock`
- Modify: `docs/operacion/versiones.md` (sección "Segunda fijación" nueva, reemplaza a la anterior; viñetas de la regla; sección de parches), `docs/operacion/verificaciones-arranque.md` y el encabezado de `infra/verificaciones/rutas_better_auth.mjs` (la fecha de `--before` pasa a ser "el corte vigente de `versiones.md`")
- Modify: `infra/sql/matriz_grants.csv` (cuatro filas de `abasto_auth` sobre `better_auth`)
- Modify: `apps/api/pruebas/utiles_bd.py` (`version_en_package_lock`, `ultima_revision_de_better_auth`), `apps/api/pruebas/calidad/test_versiones.py` (corte leído de `versiones.md`; ya no hay excepciones de seguridad)
- Modify: `docs/requerimientos/06-arquitectura-seguridad-y-rnf.md` (RF-ARQ-005.CA1, RF-SEG-009.CA2, RF-SEG-011.CA9, RF-SEG-012 y la fila "Identidad (Better Auth)"), `docs/requerimientos/07-modelo-de-datos-y-api.md` (§3.3.4 fila `app.sesion_vigente`, RF-BD-026.CA1, CA2 y CA8, fila `tiene_2fa`)
- Conditional: `apps/web/pruebas/rutas_better_auth_<v>.txt` (solo si `better-auth` no queda en 1.7.10)
- Test: los seis archivos de prueba nuevos de arriba, más `apps/api/pruebas/calidad/test_versiones.py`

**Decisiones del plan de esta tarea.** Cada una dice qué se decidió, por qué y cuánto cuesta equivocarse. La controladora del plan las pasa a la tabla de "Desviaciones y decisiones" del encabezado con su número.

- **T1-a · Los runtimes no se bajan.** Decisión del plan: Python 3.14.10, uv 0.13.6 y Node 24.22.2 (ya instalados desde la Tarea 0 de B0) se quedan aunque al 02-11-2026 tengan 8, 6 y 6 días: la decisión 8 de B0 los aceptó porque cumplirían los 14 días "antes de B1", y B1 empieza antes por pedido del fundador del 02-11-2026. Entran en la tabla de la segunda fijación con la nota "Excepción de runtime: cumple los 14 días el 08-11-2026 (Python) y el 10-11-2026 (uv y Node)". Todas las dependencias de bibliotecas sí cumplen la regla. Por qué: bajar de versión un runtime ya probado obliga a repetir la Tarea 0 sin ganancia real de seguridad. Costo si me equivoco: reinstalar las versiones anteriores del runtime (menos de una hora) y volver a correr la suite.
- **T1-b · El corte sale de la fecha de fijación y la leen las pruebas.** Decisión del plan: la fecha de fijación F es el día en que se ejecuta esta tarea y el corte es F menos `dependencia_antiguedad_min_dias_corridos` (14). Con F = 02-11-2026 el corte es 19-10-2026 (en B0 fue 18-10-2026 para F = 01-11-2026). `versiones.md` guarda la línea `Segunda fijación: <F> · corte <corte>` en formato ISO y las pruebas comparan contra ella `exclude-newer` y `before=`, en vez de repetir la fecha en cada prueba. Por qué: así el plan no se vuelve falso si la tarea corre un día distinto. Costo si me equivoco: cambiar un literal en dos archivos y en la línea de `versiones.md`.
- **T1-c · Se retira la excepción de seguridad de certifi.** Decisión del plan: `certifi 2026.10.18` (publicada el 18-10-2026) queda cubierta por el corte nuevo, así que `exclude-newer-package` se borra de `pyproject.toml` y `EXCEPCIONES_DE_SEGURIDAD` queda vacío. Por qué: una excepción que el corte ya cubre es ruido y deja una puerta abierta si otra versión de certifi sale. Costo si me equivoco: volver a escribir la excepción (cinco líneas).
- **T1-d · El DDL se genera contra una base vacía, sin esquema `better_auth`, y se aplica con `SET LOCAL search_path TO better_auth`.** Decisión del plan: la CLI (`generate` con el adaptador de `pg`) compara contra la base a la que apunta `BD_GENERAR_URL`, así que `infra.local.ddl_better_auth` crea una base `abasto_ba_<hex8>` en el clúster local, corre la CLI y la borra. El SQL guardado no califica sus objetos y la revisión lo corre con `SET LOCAL search_path TO better_auth`, igual que el de Procrastinate: nada queda en `public`. Por qué: la CLI no se conecta a la base de B1 ni necesita rol alguno de Abasto. Costo si me equivoco: si la CLI de la versión fijada no admite este modo, se genera con `getMigrations(auth.options).compileMigrations()` desde un guion `.mjs` que escribe el mismo archivo (una hora); el contrato de `generar_ddl` no cambia.
- **T1-e · `rateLimit` en la base.** Decisión del plan: `esquema.ts` declara `rateLimit: { storage: "database" }`, porque la CLI solo genera la tabla `rateLimit` con ese ajuste y 07 RF-BD-026.CA1 (corregido aquí) la exige. Por qué: sin almacenamiento compartido el límite de tasa no sirve con varias instancias de la web. Costo si me equivoco: una revisión que borre la tabla.
- **T1-f · `@types/pg` y scripts de instalación.** Decisión del plan: `pg` no trae tipos y `strict` de TypeScript falla sin ellos, así que se agrega `@types/pg` como dependencia de desarrollo (en la serie de `pg`). Si `npm install` avisa que un paquete nuevo pide un script de instalación, se agrega a `allowScripts` de la raíz con valor `false`, como `esbuild`; la CLI no los necesita para `generate` con `pg`. Costo si me equivoco: ver T1-d.
- **T1-g · Forma de `better_auth.bloqueo_ingreso` (D29).** Decisión del plan: exactamente tres columnas, `auth_user_id text` (clave primaria y clave foránea a `better_auth."user"(id)` con `ON DELETE CASCADE`), `intentos integer NOT NULL DEFAULT 0` con `CHECK (intentos >= 0)` y `bloqueado_hasta timestamptz` nula. Sin RLS (no tiene `empresa_id` y solo `abasto_auth` la toca). El disparador `app.registrar_bloqueo_ingreso()` y el permiso de `abasto_puerta` para leerla son de la Tarea 5. Por qué: es lo mínimo que pide D29 para el bloqueo por cuenta de 06 RF-SEG-013.CA3; el reinicio del contador y el instante del último intento los lleva la lógica de la Tarea 14 con estas tres columnas. Costo si me equivoco: una revisión que agregue una columna.
- **T1-h · Con la 2FA fuera, `usuario.tiene_2fa` queda en `false`.** Decisión del plan: la columna `"twoFactorEnabled"` no existe en el DDL (sin plugin `twoFactor`, C3), así que 07 RF-BD-026.CA2 pasa a decir que `app.espejo_usuario` fija `tiene_2fa = false` hasta B10. Lo implementa la Tarea 5; aquí solo se corrige el texto. Por qué: dejar `coalesce("twoFactorEnabled", false)` haría fallar el disparador. Costo si me equivoco: ninguno, B10 lo cambia al agregar el plugin.
- **T1-i · Piezas de 06 que aún no se usan.** Decisión del plan: `polars`, `anthropic`, `python-calamine`, `xlsxwriter`, `reportlab` y `@playwright/test` (ya instalado, y sí entra) siguen la costumbre de B0: las fija la tarea que las usa por primera vez con la misma regla. La segunda fijación cubre toda dependencia directa que hoy está en `pyproject.toml` o `package.json`, y lo prueba `test_segunda_fijacion_registrada_en_versiones`. Costo si me equivoco: ninguno, la prueba se amplía.
- **T1-j · La lista de rutas de Better Auth conserva el plugin `twoFactor`.** Decisión del plan: si `better-auth` no queda en 1.7.10, `rutas_better_auth.mjs` se corre tal cual (con `twoFactor`) y su resultado es un superconjunto de las rutas de B1; la Tarea 14 resta las de `two-factor`. Por qué: el guion es la verificación (2) de 08 §3.2 y no se reescribe aquí. Costo si me equivoco: ninguno.

**Interfaces:**
- Consumes: `valores_configuracion_semilla() -> dict[str, object]` de `abasto_api.semilla` (clave `dependencia_antiguedad_min_dias_corridos` = 14); de `infra.local.bd_local`, `crear_base(url_admin: str, nombre: str, plantilla: str | None = None) -> None`, `borrar_base(url_admin: str, nombre: str) -> None` y `url_con_base(url: str, base: str) -> str`; `migraciones.utiles.RUTA_DATOS`; `abasto_api.ubicaciones.RUTA_DATOS_MIGRACIONES` y `RUTA_MIGRACIONES`; `infra.rutas.RAIZ_REPO`, `RUTA_06` y `RUTA_07`; `utiles_especificacion.criterio_de(ruta, id_, ca) -> str` y `tabla_markdown(ruta, titulo) -> list[dict[str, str]]`; de `utiles_bd`, `base_vacia`, `conexion_migrada`, `conexion_desechable`, `revision_de` y `version_en_uv_lock`, y `aplicar_migraciones` y `bajar_migraciones` de `infra.local.bd_local`; matriz de privilegios de la Tarea 6 de B0 (`privilegios_fuera_de_matriz`).
- Produces:
  - `infra.ci.fijacion`:
    - `antiguedad_min_dias() -> int` (la clave de la semilla, 14).
    - `corte_de(fecha_fijacion: date, antiguedad_dias: int | None = None) -> date`: `fecha_fijacion - timedelta(days=antiguedad_dias or antiguedad_min_dias())`.
    - `mas_nueva_elegible(tiempos: Mapping[str, str], corte: date, mayor: int | None = None) -> str | None`: `tiempos` es el objeto `time` de `npm view <paquete> time --json` (versión → instante ISO; se ignoran `created`, `modified` y las versiones con `-`). Elige la mayor versión (comparación numérica por componente) publicada estrictamente antes de las 00:00 UTC del corte y, si `mayor` no es `None`, de esa serie mayor; `None` si no hay ninguna.
    - `dependencias_directas(raiz: Path) -> dict[tuple[str, str], str]`: clave `("pypi" | "npm", nombre)`, valor la versión fijada. Python: nombres de `[dependency-groups]` de la raíz y de `dependencies` de cada miembro del workspace de uv (sin extras ni condiciones, nombre normalizado en minúsculas y con `-`, sin los miembros mismos), con la versión de `uv.lock`. npm: `dependencies` y `devDependencies` de la raíz y de cada carpeta de `workspaces`, con la versión exacta de su `package.json`.
    - `fila_de_tabla(nombre: str, version: str, publicada: datetime, fecha_fijacion: date, nota: str = "") -> str`: `| next | 16.4.2 | 15-10-2026 | 18 | |`.
    - `main(argv: Sequence[str] | None = None) -> int` con tres subcomandos: `corte --fecha AAAA-MM-DD` (imprime el corte); `npm --fecha AAAA-MM-DD` (para cada dependencia npm directa imprime `nombre actual elegible` con `CAMBIA` si difieren, consultando `npm view <nombre> time --json`; sale con 1 si alguna cambia, con 0 si no); `tabla --fecha AAAA-MM-DD` (imprime la fila de cada dependencia directa, con la fecha de `upload-time` de `uv.lock` o de `npm view`).
  - `infra.local.ddl_better_auth`:
    - `normalizar_ddl(texto: str) -> str`: saltos `\n`, sin espacios al final de línea y exactamente un `\n` final.
    - `generar_ddl(url_admin: str, entorno: Mapping[str, str] | None = None) -> str`: crea `abasto_ba_<hex8>`, corre `npx --no-install @better-auth/cli generate --config src/lib/auth/esquema.ts --output <tmp>/ddl.sql --yes` con `cwd=apps/web` y `BD_GENERAR_URL` apuntando a esa base (del entorno del hijo se quitan todas las variables `BD_*`; solo `BD_GENERAR_URL` pasa), devuelve `normalizar_ddl(<tmp>/ddl.sql)` y siempre borra la base. `python -m infra.local.ddl_better_auth` imprime el DDL; con `--escribir` lo guarda en `RUTA_DATOS_MIGRACIONES / f"better_auth_{version}_esquema.sql"`, con la versión de `better-auth` de `package-lock.json`.
  - `apps/web/src/lib/auth/esquema.ts`: `export const CAMPOS_ADICIONALES` (`user`: `terminos_version`, `terminos_aceptados_en`; `session`: `reautenticado_en`), `export const SECRETO_SOLO_PARA_GENERAR: string` (marca de posición, no es un secreto) y `export const auth = betterAuth({...})` con los plugins `organization()`, `admin()` y `jwt()`, en ese orden.
  - `utiles_bd.version_en_package_lock(ruta: Path, paquete: str) -> str` (versión de `node_modules/<paquete>` en `package-lock.json`; `LookupError` si no está) y `utiles_bd.ultima_revision_de_better_auth(ruta: Path) -> Path` (la revisión más nueva de `ruta/versions` que cita un `better_auth_*_esquema.sql`).
  - Revisión `c8d41f6a0e92` (`down_revision = "9c4e2a7f1b53"`, la de Procrastinate): el esquema `better_auth` con `user`, `session`, `account`, `verification`, `organization`, `member`, `invitation`, `jwks`, `rateLimit` (de la CLI) y `bloqueo_ingreso` (propia), todas de `abasto_owner`, con `SELECT`, `INSERT`, `UPDATE` y `DELETE` para `abasto_auth` y, por los privilegios por defecto de la primera revisión, `SELECT` para `abasto_respaldo`; ni `abasto_api` ni `abasto_worker` reciben nada. Columnas que las otras tareas usan, con los nombres del DDL real: `"user"` (`id`, `name`, `email`, `"emailVerified"`, `role`, `banned`, `"banReason"`, `"banExpires"`, `terminos_version`, `terminos_aceptados_en`), `session` (`id`, `token`, `"userId"`, `"expiresAt"`, `"activeOrganizationId"`, `"impersonatedBy"`, `reautenticado_en`), `organization` (`id`, `name`, `slug`), `member` (`id`, `"organizationId"`, `"userId"`, `role`), `jwks`, `"rateLimit"` y `bloqueo_ingreso` (`auth_user_id`, `intentos`, `bloqueado_hasta`). Sin `"twoFactorEnabled"` ni tabla `"twoFactor"`.
  - Textos corregidos de 06 y 07 (los de Step 6), que la Tarea 5 (disparadores y `app.sesion_vigente` con `reautenticado_en`), la Tarea 8 (`reauth_en` del token) y la Tarea 14 (emisor del token) citan.

- [ ] **Step 1: Escribir las pruebas que fallan**

`infra/ci/pruebas/test_fijacion.py`:

```python
"""Corte de la regla de 14 días y elección de la versión más nueva que la cumple (06 RF-ARQ-003.CA2)."""

import json
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from infra.ci.fijacion import antiguedad_min_dias, corte_de, dependencias_directas, fila_de_tabla, main, mas_nueva_elegible

TIEMPOS = {
    "created": "2026-01-01T00:00:00.000Z",
    "modified": "2026-10-30T00:00:00.000Z",
    "1.7.9": "2026-10-10T12:00:00.000Z",
    "1.7.10": "2026-10-15T09:30:00.000Z",
    "1.7.11": "2026-10-18T23:59:59.000Z",
    "1.7.12": "2026-10-19T00:00:00.000Z",
    "1.7.14": "2026-10-26T08:00:00.000Z",
    "1.8.0-beta.1": "2026-10-05T00:00:00.000Z",
    "2.0.0": "2026-10-01T00:00:00.000Z",
}


@pytest.mark.criterio("RF-ARQ-003.CA2")
def test_la_antiguedad_minima_sale_de_la_semilla() -> None:
    assert antiguedad_min_dias() == 14


@pytest.mark.criterio("RF-ARQ-003.CA2")
@pytest.mark.parametrize(
    ("fecha", "esperado"),
    [(date(2026, 11, 1), date(2026, 10, 18)), (date(2026, 11, 2), date(2026, 10, 19)), (date(2026, 3, 1), date(2026, 2, 15))],
)
def test_el_corte_es_la_fecha_de_fijacion_menos_14_dias(fecha: date, esperado: date) -> None:
    assert corte_de(fecha) == esperado


@pytest.mark.criterio("RF-ARQ-003.CA2")
def test_mas_nueva_elegible_respeta_el_corte_la_serie_y_las_prereleases() -> None:
    corte = date(2026, 10, 19)
    assert mas_nueva_elegible(TIEMPOS, corte, mayor=1) == "1.7.11"  # 1.7.12 sale a las 00:00 del corte: no entra
    assert mas_nueva_elegible(TIEMPOS, corte, mayor=2) == "2.0.0"
    assert mas_nueva_elegible(TIEMPOS, corte) == "2.0.0"  # 1.8.0-beta.1 es prerelease: nunca
    assert mas_nueva_elegible(TIEMPOS, date(2026, 10, 9), mayor=1) is None
    assert mas_nueva_elegible(TIEMPOS, corte, mayor=3) is None


@pytest.mark.criterio("RF-ARQ-003.CA2")
def test_dependencias_directas_de_python_y_npm(tmp_path: Path) -> None:
    (tmp_path / "apps/api").mkdir(parents=True)
    (tmp_path / "packages/engine").mkdir(parents=True)
    (tmp_path / "apps/web").mkdir(parents=True)
    (tmp_path / "pyproject.toml").write_text(
        '[tool.uv.workspace]\nmembers = ["apps/api", "packages/engine"]\n[dependency-groups]\ndev = ["pytest", "psycopg[binary]>=3.3.6"]\n',
        encoding="utf-8",
    )
    (tmp_path / "apps/api/pyproject.toml").write_text(
        '[project]\nname = "abasto-api"\ndependencies = ["abasto-motor", "fastapi>=0.143.3", "PyJWT[crypto]>=2.15.1", "sqlalchemy[asyncio]>=2,<3"]\n',
        encoding="utf-8",
    )
    (tmp_path / "packages/engine/pyproject.toml").write_text('[project]\nname = "abasto-motor"\ndependencies = []\n', encoding="utf-8")
    paquetes = {"pytest": "9.1.1", "psycopg": "3.3.6", "fastapi": "0.143.3", "pyjwt": "2.15.1", "sqlalchemy": "2.1.5", "abasto-motor": "0.1.0"}
    (tmp_path / "uv.lock").write_text(
        "".join(f'[[package]]\nname = "{n}"\nversion = "{v}"\n\n' for n, v in paquetes.items()), encoding="utf-8"
    )
    (tmp_path / "package.json").write_text(json.dumps({"workspaces": ["apps/web"], "devDependencies": {"vercel": "64.5.0"}}), encoding="utf-8")
    (tmp_path / "apps/web/package.json").write_text(
        json.dumps({"dependencies": {"next": "16.4.2", "better-auth": "1.7.10"}, "devDependencies": {"@types/pg": "8.15.5"}}),
        encoding="utf-8",
    )
    assert dependencias_directas(tmp_path) == {
        ("pypi", "pytest"): "9.1.1",
        ("pypi", "psycopg"): "3.3.6",
        ("pypi", "fastapi"): "0.143.3",
        ("pypi", "pyjwt"): "2.15.1",
        ("pypi", "sqlalchemy"): "2.1.5",
        ("npm", "vercel"): "64.5.0",
        ("npm", "next"): "16.4.2",
        ("npm", "better-auth"): "1.7.10",
        ("npm", "@types/pg"): "8.15.5",
    }


@pytest.mark.criterio("RF-ARQ-003.CA2")
def test_fila_de_tabla_de_versiones() -> None:
    publicada = datetime(2026, 10, 15, 9, 30, tzinfo=UTC)
    assert fila_de_tabla("next", "16.4.2", publicada, date(2026, 11, 2)) == "| next | 16.4.2 | 15-10-2026 | 18 | |"
    assert fila_de_tabla("uv", "0.13.6", datetime(2026, 10, 27, tzinfo=UTC), date(2026, 11, 2), "Runtime") == "| uv | 0.13.6 | 27-10-2026 | 6 | Runtime |"


@pytest.mark.criterio("RF-ARQ-003.CA2")
def test_subcomando_corte_imprime_la_fecha(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["corte", "--fecha", "2026-11-02"]) == 0
    assert capsys.readouterr().out == "2026-10-19\n"
```

`infra/local/pruebas/test_ddl_better_auth.py`:

```python
"""Normalización del DDL que genera la CLI de Better Auth (07 RF-BD-027.CA8)."""

import pytest

from infra.local.ddl_better_auth import normalizar_ddl


@pytest.mark.criterio("RF-BD-027.CA8")
def test_normalizar_ddl_unifica_saltos_y_espacios_finales() -> None:
    crudo = 'create table "a" (id text)  \r\n\r\ncreate index "i" on "a" (id)\r\n\r\n'
    assert normalizar_ddl(crudo) == 'create table "a" (id text)\n\ncreate index "i" on "a" (id)\n'
```

`apps/web/src/lib/auth/esquema.test.ts`:

```ts
import { describe, expect, it } from "vitest";
import { auth, CAMPOS_ADICIONALES, SECRETO_SOLO_PARA_GENERAR } from "./esquema";

describe("RF-SEG-009.CA2 · esquema de Better Auth, solo para generar el DDL", () => {
  it("RF-SEG-009.CA2 carga solo organization, admin y jwt, sin twoFactor (C3)", () => {
    expect(auth.options.plugins?.map((plugin) => plugin.id)).toEqual(["organization", "admin", "jwt"]);
  });

  it("RF-BD-026.CA1 declara los campos adicionales de D15 y D29 y ninguno más", () => {
    expect(Object.keys(CAMPOS_ADICIONALES.user)).toEqual(["terminos_version", "terminos_aceptados_en"]);
    expect(Object.keys(CAMPOS_ADICIONALES.session)).toEqual(["reautenticado_en"]);
    expect(CAMPOS_ADICIONALES.user.terminos_aceptados_en.type).toBe("date");
    expect(CAMPOS_ADICIONALES.session.reautenticado_en.type).toBe("date");
    expect(CAMPOS_ADICIONALES.user.terminos_version.required).toBe(false);
  });

  it("RF-BD-026.CA1 guarda el límite de tasa en la base, que crea la tabla rateLimit", () => {
    expect(auth.options.rateLimit?.storage).toBe("database");
  });

  it("RF-SEG-009.CA2 usa una marca de posición como secreto: este archivo no firma nada real", () => {
    expect(auth.options.secret).toBe(SECRETO_SOLO_PARA_GENERAR);
    expect(SECRETO_SOLO_PARA_GENERAR).toMatch(/^marca-de-posicion-/);
  });
});
```

`apps/api/pruebas/migraciones/test_better_auth.py`:

```python
"""El DDL de Better Auth en el esquema `better_auth` y la tabla propia `bloqueo_ingreso` (D15, D29; C3)."""

import os
import re
from pathlib import Path

import psycopg
import pytest
from utiles_bd import revision_de, ultima_revision_de_better_auth, version_en_package_lock

from abasto_api.ubicaciones import RUTA_DATOS_MIGRACIONES, RUTA_MIGRACIONES
from infra.local.bd_local import aplicar_migraciones, bajar_migraciones
from infra.local.ddl_better_auth import generar_ddl
from infra.rutas import RAIZ_REPO

TABLAS = {
    "account", "bloqueo_ingreso", "invitation", "jwks", "member",
    "organization", "rateLimit", "session", "user", "verification",
}  # fmt: skip
TS = "timestamp with time zone"
REVISION_ANTERIOR = "9c4e2a7f1b53"

# Columnas que Abasto usa, con el tipo del DDL real. Si la CLI de la versión fijada difiere, se corrige aquí y en la revisión
# que lo aplica, como manda 07 RF-BD-026.CA8 (los nombres de 07 son los de la documentación de Better Auth).
COLUMNAS_QUE_USA_ABASTO = {
    "user": {
        "id": "text", "name": "text", "email": "text", "emailVerified": "boolean", "role": "text", "banned": "boolean",
        "banReason": "text", "banExpires": TS, "terminos_version": "text", "terminos_aceptados_en": TS,
    },
    "session": {
        "id": "text", "token": "text", "userId": "text", "expiresAt": TS, "activeOrganizationId": "text",
        "impersonatedBy": "text", "reautenticado_en": TS,
    },
    "account": {"id": "text", "accountId": "text", "providerId": "text", "userId": "text", "password": "text"},
    "verification": {"id": "text", "identifier": "text", "value": "text", "expiresAt": TS},
    "organization": {"id": "text", "name": "text", "slug": "text"},
    "member": {"id": "text", "organizationId": "text", "userId": "text", "role": "text"},
    "jwks": {"id": "text", "publicKey": "text", "privateKey": "text", "createdAt": TS},
    "rateLimit": {"key": "text", "count": "integer", "lastRequest": "bigint"},
}  # fmt: skip


def _columnas(con: psycopg.Connection, tabla: str) -> dict[str, tuple[str, str]]:
    filas = con.execute(
        "SELECT column_name, data_type, is_nullable FROM information_schema.columns "
        "WHERE table_schema = 'better_auth' AND table_name = %s",
        (tabla,),
    ).fetchall()
    return {str(nombre): (str(tipo), str(nulo)) for nombre, tipo, nulo in filas}


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-SEG-009.CA2", "RF-BD-026.CA1")
def test_tablas_de_better_auth_en_su_esquema(conexion_migrada) -> None:
    filas = conexion_migrada.execute(
        "SELECT c.relname, pg_get_userbyid(c.relowner) FROM pg_class c WHERE c.relnamespace = 'better_auth'::regnamespace "
        "AND c.relkind IN ('r', 'p')"
    ).fetchall()
    assert {str(f[0]) for f in filas} == TABLAS  # sin la tabla de la 2FA (C3) y con jwks, rateLimit y bloqueo_ingreso
    assert {str(f[1]) for f in filas} == {"abasto_owner"}
    assert conexion_migrada.execute(
        "SELECT count(*) FROM pg_class WHERE relnamespace = 'better_auth'::regnamespace AND relkind = 'S'"
    ).fetchone() == (0,)
    assert conexion_migrada.execute(
        "SELECT count(*) FROM pg_class WHERE relnamespace = 'public'::regnamespace AND relname = ANY(%s)", (sorted(TABLAS),)
    ).fetchone() == (0,)


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-026.CA8", "RF-SEG-009.CA2")
def test_columnas_de_better_auth_que_citan_los_requisitos(conexion_migrada) -> None:
    for tabla, esperadas in COLUMNAS_QUE_USA_ABASTO.items():
        reales = _columnas(conexion_migrada, tabla)
        assert {c: reales.get(c, ("falta", ""))[0] for c in esperadas} == esperadas, tabla
    assert "twoFactorEnabled" not in _columnas(conexion_migrada, "user")  # C3: sin el plugin twoFactor


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-026.CA1")
def test_campos_adicionales_de_d15_y_d29_son_opcionales(conexion_migrada) -> None:
    usuario = _columnas(conexion_migrada, "user")
    sesion = _columnas(conexion_migrada, "session")
    assert usuario["terminos_version"] == ("text", "YES")
    assert usuario["terminos_aceptados_en"] == (TS, "YES")
    assert sesion["reautenticado_en"] == (TS, "YES")


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA1")
def test_bloqueo_ingreso_forma_y_restricciones(conexion_desechable) -> None:
    con = conexion_desechable
    assert {c: v[0] for c, v in _columnas(con, "bloqueo_ingreso").items()} == {
        "auth_user_id": "text",
        "intentos": "integer",
        "bloqueado_hasta": TS,
    }
    assert _columnas(con, "bloqueo_ingreso")["auth_user_id"][0] == _columnas(con, "user")["id"][0]
    con.execute(
        'INSERT INTO better_auth."user" (id, name, email, "emailVerified", "createdAt", "updatedAt") '
        "VALUES ('u1', 'Persona Prueba', 'persona@abasto.test', true, now(), now())"
    )
    con.execute("INSERT INTO better_auth.bloqueo_ingreso (auth_user_id) VALUES ('u1')")
    assert con.execute("SELECT intentos, bloqueado_hasta FROM better_auth.bloqueo_ingreso").fetchone() == (0, None)
    with pytest.raises(psycopg.errors.UniqueViolation):
        con.execute("INSERT INTO better_auth.bloqueo_ingreso (auth_user_id) VALUES ('u1')")
    with pytest.raises(psycopg.errors.CheckViolation):
        con.execute("UPDATE better_auth.bloqueo_ingreso SET intentos = -1 WHERE auth_user_id = 'u1'")
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        con.execute("INSERT INTO better_auth.bloqueo_ingreso (auth_user_id) VALUES ('no-existe')")
    con.execute("DELETE FROM better_auth.\"user\" WHERE id = 'u1'")  # ON DELETE CASCADE
    assert con.execute("SELECT count(*) FROM better_auth.bloqueo_ingreso").fetchone() == (0,)


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-SEG-009.CA2")
def test_abasto_auth_opera_las_tablas_y_los_demas_roles_no(conexion_migrada) -> None:
    def tiene(rol: str, tabla: str, privilegio: str) -> bool:
        fila = conexion_migrada.execute("SELECT has_table_privilege(%s, %s, %s)", (rol, f'better_auth."{tabla}"', privilegio)).fetchone()
        return bool(fila and fila[0])

    for tabla in TABLAS:
        assert all(tiene("abasto_auth", tabla, p) for p in ("SELECT", "INSERT", "UPDATE", "DELETE")), tabla
        assert not tiene("abasto_auth", tabla, "TRUNCATE"), tabla
        assert tiene("abasto_respaldo", tabla, "SELECT") and not tiene("abasto_respaldo", tabla, "INSERT"), tabla
        for rol in ("abasto_api", "abasto_worker"):
            assert not tiene(rol, tabla, "SELECT"), (rol, tabla)


@pytest.mark.criterio("RF-BD-027.CA8")
def test_esquema_better_auth_de_la_version_fijada() -> None:
    version = version_en_package_lock(RAIZ_REPO / "package-lock.json", "better-auth")
    archivo = f"better_auth_{version}_esquema.sql"
    assert (RUTA_DATOS_MIGRACIONES / archivo).is_file()
    assert archivo in ultima_revision_de_better_auth(RUTA_MIGRACIONES).read_text(encoding="utf-8")
    web = (RAIZ_REPO / "apps/web/package.json").read_text(encoding="utf-8")
    for paquete in ("better-auth", "pg", "@better-auth/cli", "@types/pg"):
        assert re.search(rf'"{re.escape(paquete)}": "\d+\.\d+\.\d+"', web), paquete  # versión exacta, sin ^ ni ~


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-027.CA8", "RF-BD-026.CA1")
def test_el_ddl_fijado_es_el_que_genera_la_cli(conexion_admin) -> None:
    version = version_en_package_lock(RAIZ_REPO / "package-lock.json", "better-auth")
    fijado = (RUTA_DATOS_MIGRACIONES / f"better_auth_{version}_esquema.sql").read_text(encoding="utf-8")
    assert generar_ddl(os.environ["BD_ADMIN_URL"]) == fijado
    assert len(re.findall(r"create table", fijado, flags=re.IGNORECASE)) == 9  # TABLAS menos bloqueo_ingreso
    assert "twoFactor" not in fijado


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA1")
def test_ida_y_vuelta_de_la_revision_de_better_auth(base_vacia) -> None:
    aplicar_migraciones(base_vacia.migraciones)
    bajar_migraciones(base_vacia.migraciones, REVISION_ANTERIOR)
    assert revision_de(base_vacia.migraciones) == REVISION_ANTERIOR
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        assert con.execute("SELECT count(*) FROM pg_class WHERE relnamespace = 'better_auth'::regnamespace").fetchone() == (0,)
        assert con.execute("SELECT has_schema_privilege('abasto_auth', 'better_auth', 'USAGE')").fetchone() == (True,)
        assert con.execute("SELECT pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname = 'better_auth'").fetchone() == ("abasto_owner",)
    aplicar_migraciones(base_vacia.migraciones)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        assert con.execute(
            "SELECT count(*) FROM pg_class WHERE relnamespace = 'better_auth'::regnamespace AND relkind IN ('r', 'p')"
        ).fetchone() == (len(TABLAS),)


_PROPIA_DE_BETTER_AUTH = re.compile(r"(better-auth|@better-auth/cli)\s+migrate|runMigrations|getMigrations")
_NO_ES_CODIGO_DE_PRODUCCION = ("test_better_auth.py", ".test.ts", "node_modules", "package-lock.json")


@pytest.mark.criterio("RF-BD-026.CA1")
def test_la_migracion_propia_de_better_auth_no_corre() -> None:
    raices = [RAIZ_REPO / "apps/web/src", RAIZ_REPO / "apps/api/src", RAIZ_REPO / "infra", RAIZ_REPO / ".github"]
    fuentes = [RAIZ_REPO / "apps/web/package.json", RAIZ_REPO / "package.json"]
    for raiz in raices:
        fuentes.extend(p for p in raiz.rglob("*") if p.is_file() and p.suffix in {".py", ".ts", ".tsx", ".mjs", ".yml", ".yaml", ".sh"})
    hallazgos = [
        str(p.relative_to(RAIZ_REPO))
        for p in fuentes
        if not any(marca in str(p) for marca in _NO_ES_CODIGO_DE_PRODUCCION) and _PROPIA_DE_BETTER_AUTH.search(p.read_text(encoding="utf-8"))
    ]
    assert hallazgos == []


# Las pruebas usan el DDL migrado, nunca una copia propia (07 RF-BD-026.CA8). Una prueba que crea un objeto roto a propósito
# figura aquí con su motivo.
CREAN_TABLAS_A_PROPOSITO = {"apps/api/pruebas/aislamiento/test_roles_y_privilegios.py": "crea better_auth.demo con otro dueño"}


@pytest.mark.criterio("RF-BD-026.CA8")
def test_ninguna_prueba_define_tablas_de_better_auth() -> None:
    patron = re.compile(r"CREATE\s+TABLE\s+(IF\s+NOT\s+EXISTS\s+)?\"?better_auth\"?\.", re.IGNORECASE)
    propios = {"apps/api/pruebas/migraciones/test_better_auth.py"}
    pruebas: list[Path] = [*(RAIZ_REPO / "apps/api/pruebas").rglob("*.py"), *(RAIZ_REPO / "infra").rglob("test_*.py")]
    hallazgos = []
    for ruta in pruebas:
        relativa = ruta.relative_to(RAIZ_REPO).as_posix()
        if relativa in propios or relativa in CREAN_TABLAS_A_PROPOSITO:
            continue
        if patron.search(ruta.read_text(encoding="utf-8")):
            hallazgos.append(relativa)
    assert hallazgos == []
    assert all(motivo for motivo in CREAN_TABLAS_A_PROPOSITO.values())
```

`apps/api/pruebas/calidad/test_reautenticacion_en_la_especificacion.py`:

```python
"""06 y 07 dicen lo que B1 construye: reautenticación con la contraseña (C3, D15) y las tablas de Better Auth de la v1 (D29)."""

import pytest
from utiles_especificacion import criterio_de, tabla_markdown

from infra.rutas import RUTA_06, RUTA_07

TITULO_3_3_4 = "3.3.4 Funciones `SECURITY DEFINER` permitidas (normativa)"


@pytest.mark.criterio("RF-SEG-009.CA2", "RF-BD-026.CA1")
def test_06_y_07_listan_las_tablas_de_better_auth_de_la_v1() -> None:
    for texto in (criterio_de(RUTA_06, "RF-SEG-009", "CA2"), criterio_de(RUTA_07, "RF-BD-026", "CA1")):
        for tabla in ("`jwks`", "`rateLimit`", "`bloqueo_ingreso`"):
            assert tabla in texto, tabla
        assert "`twoFactor`" not in texto and "C3" in texto and "D29" in texto


@pytest.mark.criterio("RF-BD-026.CA8", "RF-BD-026.CA1")
def test_07_no_cita_la_columna_de_la_2fa_en_la_v1() -> None:
    ca2 = criterio_de(RUTA_07, "RF-BD-026", "CA2")
    ca8 = criterio_de(RUTA_07, "RF-BD-026", "CA8")
    assert "tiene_2fa = false" in ca2 and "coalesce(\"twoFactorEnabled\"" not in ca2
    assert "\"twoFactorEnabled\"" not in ca8 and "reautenticado_en" in ca8


@pytest.mark.criterio("RF-SEG-012.CA1", "RF-SEG-012.CA2", "RF-SEG-012.CA3")
def test_06_pide_la_contrasena_y_no_el_codigo_totp_en_la_v1() -> None:
    for ca in ("CA1", "CA2", "CA3"):
        texto = criterio_de(RUTA_06, "RF-SEG-012", ca)
        assert "TOTP" not in texto or "B10" in texto, ca
    assert "contraseña" in criterio_de(RUTA_06, "RF-SEG-012", "CA1")
    assert "REAUTENTICACION_REQUERIDA" in criterio_de(RUTA_06, "RF-SEG-012", "CA2")
    ca3 = criterio_de(RUTA_06, "RF-SEG-012", "CA3")
    assert "`reauth_en`" in ca3 and "`mfa_en`" not in ca3 and "D15" in ca3


@pytest.mark.criterio("RF-ARQ-005.CA1")
def test_06_el_token_lleva_reauth_en_en_lugar_de_mfa() -> None:
    ca1 = criterio_de(RUTA_06, "RF-ARQ-005", "CA1")
    assert "`reauth_en`" in ca1 and "D15" in ca1
    assert "`mfa` (segundo factor verificado en esta sesión)" not in ca1
    assert "iss" in ca1 and "aud" in ca1 and "jti" in ca1  # el resto del token no cambia
    assert "B10" in criterio_de(RUTA_06, "RF-SEG-011", "CA9")


@pytest.mark.criterio("RF-SEG-009.CA2")
def test_07_sesion_vigente_devuelve_reautenticado_en() -> None:
    filas = [f for f in tabla_markdown(RUTA_07, TITULO_3_3_4) if f["Función"].startswith("`app.sesion_vigente(")]
    assert len(filas) == 1
    devuelve = filas[0]["Devuelve o hace"]
    assert "`reautenticado_en`" in devuelve and "segundo_factor_verificado_en" not in devuelve and "D15" in devuelve
```

`apps/api/pruebas/calidad/test_versiones.py`: en `test_versiones_de_ejecucion_python`, cambiar la línea del `exclude-newer` por `assert tomllib.loads(...)["tool"]["uv"]["exclude-newer"].endswith("T00:00:00Z")`. Cambiar `EXCEPCIONES_DE_SEGURIDAD` a `{}` (dejando el comentario que explica por qué y la regla de agregar una por parche). Agregar:

```python
from datetime import date

from infra.ci.fijacion import antiguedad_min_dias, corte_de, dependencias_directas

VERSIONES_MD = RAIZ_REPO / "docs/operacion/versiones.md"


def _segunda_fijacion() -> tuple[date, date]:
    coincidencia = re.search(r"^Segunda fijación: (\d{4}-\d{2}-\d{2}) · corte (\d{4}-\d{2}-\d{2})$", VERSIONES_MD.read_text(encoding="utf-8"), re.M)
    assert coincidencia is not None, "falta la línea «Segunda fijación: AAAA-MM-DD · corte AAAA-MM-DD» en versiones.md"
    return date.fromisoformat(coincidencia.group(1)), date.fromisoformat(coincidencia.group(2))


@pytest.mark.criterio("RF-ARQ-003.CA2")
def test_corte_de_la_regla_de_14_dias_es_el_mismo_en_uv_y_npm() -> None:
    fijacion, corte = _segunda_fijacion()
    assert corte == corte_de(fijacion)
    assert fijacion <= date.today()
    uv = tomllib.loads((RAIZ_REPO / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["uv"]
    assert uv["exclude-newer"] == f"{corte.isoformat()}T00:00:00Z"
    assert f"before={corte.isoformat()}" in (RAIZ_REPO / ".npmrc").read_text(encoding="utf-8").splitlines()


def _filas_de_la_segunda_fijacion() -> dict[str, tuple[str, int, str]]:
    seccion = VERSIONES_MD.read_text(encoding="utf-8").split("## Segunda fijación", 1)[1].split("\n## ", 1)[0]
    filas: dict[str, tuple[str, int, str]] = {}
    for linea in seccion.splitlines():
        celdas = [c.strip() for c in linea.strip().strip("|").split("|")]
        if linea.startswith("|") and len(celdas) == 5 and re.fullmatch(r"\d+", celdas[3]):
            for nombre in celdas[0].split(","):
                filas[nombre.strip()] = (celdas[1], int(celdas[3]), celdas[4])
    return filas


@pytest.mark.criterio("RF-ARQ-003.CA2")
def test_segunda_fijacion_registrada_en_versiones() -> None:
    filas = _filas_de_la_segunda_fijacion()
    for (ecosistema, nombre), version in dependencias_directas(RAIZ_REPO).items():
        assert nombre in filas, f"{ecosistema}:{nombre} no está en la tabla de la segunda fijación"
        assert filas[nombre][0] == version, nombre
        assert filas[nombre][1] >= antiguedad_min_dias() or filas[nombre][2].startswith("Excepción"), nombre
    for runtime in ("Python", "uv", "Node.js"):
        assert filas[runtime][2].startswith("Excepción de runtime"), runtime  # T1-a
    for nuevo in ("better-auth", "pg", "@better-auth/cli", "@types/pg", "pyjwt"):
        assert nuevo in filas, nuevo
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest infra/ci/pruebas/test_fijacion.py infra/local/pruebas/test_ddl_better_auth.py apps/api/pruebas/calidad/test_versiones.py apps/api/pruebas/calidad/test_reautenticacion_en_la_especificacion.py apps/api/pruebas/migraciones/test_better_auth.py -q`
Expected: errores de colección `ModuleNotFoundError: No module named 'infra.ci.fijacion'`, `No module named 'infra.local.ddl_better_auth'` e `ImportError: cannot import name 'ultima_revision_de_better_auth' from 'utiles_bd'`; ninguna prueba nueva pasa.

Run: `npm run prueba -w apps/web -- src/lib/auth`
Expected: `Error: Failed to resolve import "./esquema" from "src/lib/auth/esquema.test.ts"`.

- [ ] **Step 3: Segunda fijación y dependencias nuevas**

Implementar `infra/ci/fijacion.py` con las firmas de Interfaces y agregar a `utiles_bd.py` `version_en_package_lock` (lee `packages["node_modules/<paquete>"]["version"]` del JSON) y `ultima_revision_de_better_auth` (igual que la de Procrastinate, con el patrón `better_auth_[0-9][0-9.]*_esquema\.sql`). Correr:

```bash
uv run pytest infra/ci/pruebas/test_fijacion.py -v
```
Expected: `8 passed`.

Fijar las versiones, en Git Bash y sobre la rama de la tarea al día con `main`. `F` es el día en que se ejecuta la tarea (`2026-11-02` al escribir este plan):

```bash
F=2026-11-02
uv run python -m infra.ci.fijacion corte --fecha "$F"          # 2026-10-19
```
1. Escribir ese corte: `.npmrc` (`before=2026-10-19`, con el comentario "la fecha de fijación menos 14 días; ver versiones.md") y `exclude-newer = "2026-10-19T00:00:00Z"` en `pyproject.toml`, borrando el bloque y el comentario de `exclude-newer-package` (T1-c). En `apps/api/pyproject.toml`, agregar `"pyjwt[crypto]>=2.15.1"` a `dependencies`.
2. Python: `uv lock --upgrade`. Leer `git diff uv.lock` y anotar cada cambio de versión. La versión de `pyjwt` que quedó en `uv.lock` pasa a ser el mínimo declarado en `apps/api/pyproject.toml`. `cryptography` llega por el extra `crypto`.
3. npm, con el corte ya escrito en `.npmrc`: `uv run python -m infra.ci.fijacion npm --fecha "$F"` lista cada dependencia con su versión elegible de la misma serie. Por cada fila `CAMBIA` correr `npm install --save-exact -w <carpeta> <nombre>@<elegible>` (`--save-dev` si es de desarrollo; sin `-w` para las de la raíz). Después agregar las nuevas: `npm install --save-exact -w apps/web better-auth pg` y `npm install --save-exact --save-dev -w apps/web @better-auth/cli @types/pg` (`before` hace que npm elija la más nueva con 14 días o más). Si npm avisa de un script de instalación de un paquete nuevo, agregarlo a `allowScripts` de la raíz con `false` (T1-f).
4. Comprobar: `uv run python -m infra.ci.fijacion npm --fecha "$F"; echo $?`
   Expected: ninguna fila `CAMBIA` y `0`.
5. Si `npm ls better-auth` no muestra `1.7.10`: seguir el encabezado de `infra/verificaciones/rutas_better_auth.mjs` con la versión nueva, guardar `apps/web/pruebas/rutas_better_auth_<v>.txt`, `git rm apps/web/pruebas/rutas_better_auth_1.7.10.txt` y cambiar `1.7.10` por `<v>` en `verificaciones-arranque.md` (T1-j). En el encabezado del guion y en `verificaciones-arranque.md`, el `--before=2026-10-18` pasa a decir "`--before=<corte de la línea «Segunda fijación» de versiones.md>`".
6. Reemplazar en `docs/operacion/versiones.md` la sección "## Segunda fijación" por: una frase que explica la regla; la línea `Segunda fijación: 2026-11-02 · corte 2026-10-19`; y la tabla `| Pieza | Versión fijada | Publicada | Días al fijar | Nota |` armada con `uv run python -m infra.ci.fijacion tabla --fecha "$F"` (una fila por dependencia directa, más las de `cryptography` y los runtimes). Las tres filas de runtime van a mano, con la nota "Excepción de runtime: cumple los 14 días el 08-11-2026" para Python (publicado el 25-10-2026) y "... el 10-11-2026" para uv y Node.js (T1-a). En las viñetas de "Regla de los 14 días" cambiar la fecha fija por "el corte de la línea «Segunda fijación»" y, en "Parches de seguridad", dejar "Sin excepciones vigentes desde la segunda fijación: certifi 2026.10.18 ya cumple los 14 días (T1-c)".

- [ ] **Step 4: El esquema de Better Auth y el DDL generado**

Crear `apps/web/src/lib/auth/esquema.ts`:

```ts
// Solo para generar el DDL con `uv run python -m infra.local.ddl_better_auth` (07 RF-BD-026.CA1). Ninguna pantalla ni ruta importa
// este archivo: la configuración que corre es `servidor.ts` (Tarea 14). Los plugins y los campos adicionales de aquí y de allá deben
// ser los mismos; sin `twoFactor` por C3.
import { betterAuth } from "better-auth";
import { admin, jwt, organization } from "better-auth/plugins";
import { Pool } from "pg";

// Marca de posición: este archivo no firma ni cifra nada real. El secreto de verdad lo genera `infra.local.preparar_env`.
export const SECRETO_SOLO_PARA_GENERAR = "marca-de-posicion-solo-para-generar-el-ddl-sin-valor-real";

// D15 y D29: la columna `session.reautenticado_en` y los dos campos de términos de `user`. Opcionales en la base: las fija el código.
export const CAMPOS_ADICIONALES = {
  user: {
    terminos_version: { type: "string", required: false, input: false },
    terminos_aceptados_en: { type: "date", required: false, input: false },
  },
  session: {
    reautenticado_en: { type: "date", required: false, input: false },
  },
} as const;

export const auth = betterAuth({
  baseURL: "http://localhost:3000",
  secret: SECRETO_SOLO_PARA_GENERAR,
  database: new Pool({ connectionString: process.env.BD_GENERAR_URL }),
  emailAndPassword: { enabled: true },
  user: { additionalFields: CAMPOS_ADICIONALES.user },
  session: { additionalFields: CAMPOS_ADICIONALES.session },
  rateLimit: { storage: "database" },
  plugins: [organization(), admin(), jwt()],
});
```

Implementar `infra/local/ddl_better_auth.py` (`normalizar_ddl`, `generar_ddl` y el `main` con `--escribir`; el `npx` se resuelve con `shutil.which("npx")` y se corre con `--no-install`, `stdin=subprocess.DEVNULL` y un plazo de `PLAZO_PSQL_SEGUNDOS`). Ver que pasa la prueba unitaria y que las del web ya compilan:

```bash
uv run pytest infra/local/pruebas/test_ddl_better_auth.py -v
npm run prueba -w apps/web -- src/lib/auth
```
Expected: `1 passed` y `4 passed`.

Generar el DDL y leerlo entero antes de guardarlo:

```bash
uv run python -m infra.local.levantar
uv run python -m infra.local.ddl_better_auth | grep -ic 'create table'     # 9
uv run python -m infra.local.ddl_better_auth | grep -ic 'twoFactor'        # 0
uv run python -m infra.local.ddl_better_auth --escribir
```
Expected: `9`, `0` y el archivo `apps/api/migraciones/datos/better_auth_1.7.10_esquema.sql`. Revisar que traiga las columnas de `COLUMNAS_QUE_USA_ABASTO` (nombres y tipos); si la CLI de la versión fijada difiere (por ejemplo `lastRequest` como `integer`), se corrige `COLUMNAS_QUE_USA_ABASTO` y la tabla de "Interfaces" en el mismo commit y se deja la diferencia anotada en el docstring de la revisión (07 RF-BD-026.CA8). Si la CLI no escribe el archivo de `--output` o no se conecta, ver T1-d.

- [ ] **Step 5: Revisión de Alembic y privilegios**

Crear `apps/api/migraciones/versions/20261102_1500_c8d41f6a0e92_better_auth_1_7_10.py`. Docstring: qué instala, la versión de `better-auth` y de `@better-auth/cli`, que el SQL se corre con `SET LOCAL search_path TO better_auth` como el de Procrastinate y que "la migración propia de Better Auth (`migrate`) no se ejecuta nunca" (07 RF-BD-026.CA1), más la lista de diferencias con la documentación (RF-BD-026.CA8) si las hubo. Cuando suba `better-auth`, la prueba `test_esquema_better_auth_de_la_version_fijada` obliga a agregar una revisión nueva con la diferencia de DDL (no se reemplaza este archivo).

```python
from collections.abc import Sequence

from alembic import op
from migraciones.utiles import RUTA_DATOS

revision: str = "c8d41f6a0e92"
down_revision: str | Sequence[str] | None = "9c4e2a7f1b53"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ESQUEMA_SQL = "better_auth_1.7.10_esquema.sql"

# D29: el conteo de intentos por cuenta que Better Auth no trae (06 RF-SEG-013.CA3). Sin RLS: no tiene empresa_id y solo abasto_auth la toca.
SQL_BLOQUEO_INGRESO = """
CREATE TABLE better_auth.bloqueo_ingreso (
    auth_user_id text PRIMARY KEY REFERENCES better_auth."user" (id) ON DELETE CASCADE,
    intentos integer NOT NULL DEFAULT 0 CONSTRAINT bloqueo_ingreso_intentos_no_negativos CHECK (intentos >= 0),
    bloqueado_hasta timestamptz
)
"""


def upgrade() -> None:
    sql = (RUTA_DATOS / ESQUEMA_SQL).read_text(encoding="utf-8")
    op.execute("SET LOCAL search_path TO better_auth")
    cursor = op.get_bind().connection.cursor()  # cursor del driver y sin parámetros: el SQL trae `%` y comillas
    try:
        cursor.execute(sql)
    finally:
        cursor.close()
    op.execute(SQL_BLOQUEO_INGRESO)
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA better_auth TO abasto_auth")


def downgrade() -> None:
    # Borrar el esquema borra también su ACL y sus privilegios por defecto: se deja como lo dejó la primera revisión,
    # que luego lo borra vacío.
    op.execute("DROP SCHEMA better_auth CASCADE")
    op.execute("CREATE SCHEMA better_auth AUTHORIZATION abasto_owner")
    op.execute("REVOKE ALL ON SCHEMA better_auth FROM PUBLIC")
    op.execute("GRANT USAGE ON SCHEMA better_auth TO abasto_auth, abasto_respaldo")
    op.execute("ALTER DEFAULT PRIVILEGES FOR ROLE abasto_owner IN SCHEMA better_auth GRANT SELECT ON TABLES TO abasto_respaldo")
    op.execute("ALTER DEFAULT PRIVILEGES FOR ROLE abasto_owner IN SCHEMA better_auth GRANT SELECT ON SEQUENCES TO abasto_respaldo")
```

Agregar al final de `infra/sql/matriz_grants.csv`:

```
abasto_auth,better_auth,*,tabla,SELECT
abasto_auth,better_auth,*,tabla,INSERT
abasto_auth,better_auth,*,tabla,UPDATE
abasto_auth,better_auth,*,tabla,DELETE
```
No se agrega nada a `campos_requeridos.txt` ni a `tablas_plataforma.txt`: esas listas son del esquema `abasto` (las tablas de Better Auth no tienen `empresa_id` ni RLS, y solo `abasto_auth` las toca). Los disparadores sobre estas tablas, sus funciones de puerta y el permiso de `abasto_puerta` para leerlas son de la Tarea 5.

- [ ] **Step 6: Corregir 06 y 07 (C3, D15, D29)**

Cada texto se cambia con `Edit` sobre el requisito indicado, sin tocar el resto. Los textos nuevos:

`06` RF-ARQ-005.CA1: en la lista de datos del token, reemplazar "`mfa` (segundo factor verificado en esta sesión), `mfa_en` (instante de la última verificación del segundo factor, RF-SEG-012.CA3)" por "`reauth_en` (instante de la última reautenticación de la sesión: su ingreso o la última vez que volvió a escribir su contraseña, RF-SEG-012.CA3; sin 2FA en la versión 1, C3 y D15. En B10 se suman `mfa` y `mfa_en`)".

`06` RF-SEG-012, descripción: "Algunas acciones son tan delicadas que no basta con tener la sesión abierta: hay que volver a escribir la contraseña (o volver a entrar con Google, si la cuenta no tiene contraseña). Así, una sesión olvidada en un computador no permite borrar la empresa ni abrir un acceso de soporte. En la versión 1 no hay 2FA (C3, D15); en B10 la reautenticación pasa a ser el código TOTP." CA1: reemplazar "un código TOTP verificado hace ≤ `reautenticacion_vigencia_minutos` (10) minutos" por "una reautenticación hecha hace ≤ `reautenticacion_vigencia_minutos` (10) minutos (la contraseña escrita de nuevo o un ingreso nuevo con Google)", quitar "desactivar la propia 2FA" y "restablecer la 2FA de otra persona" de las listas y agregar al final "Desactivar la propia 2FA y restablecer la 2FA de otra persona llegan en B10 (C3)." CA2: "Si la reautenticación es más antigua o no existe, entonces la API debe responder 403 `REAUTENTICACION_REQUERIDA` y la web debe pedir la contraseña (o llevar a entrar de nuevo con Google) y repetir la acción al verificarla." CA3: "El instante de la última reautenticación debe viajar en el token (dato `reauth_en`, RF-ARQ-005.CA1) y quedar en la fila de `auditoria` de la acción. Toda sesión nueva y toda verificación de contraseña fijan `better_auth.session.reautenticado_en` (D15)."

`06` RF-SEG-011.CA9: anteponer "**Desde B10 (C3).**" y agregar al final "En la versión 1 no existe esa columna: `app.sesion_vigente` entrega `reautenticado_en` (RF-ARQ-005.CA1, D15)."

`06` RF-SEG-009.CA2 y la fila "Identidad (Better Auth)" de §10: la lista pasa a "`user`, `session`, `account`, `verification`, `organization`, `member`, `invitation`, `jwks`, `rateLimit` y la tabla propia `bloqueo_ingreso` (D29)", agregando "Sin la tabla de la 2FA hasta B10 (C3)" y, en CA2, "`jwks` y `rateLimit` los suma la CLI con `rateLimit.storage = "database"`".

`07` §3.3.4, fila `app.sesion_vigente`: columna "Devuelve o hace": "Solo `auth_user_id`, `organizacion_activa_id`, `expira_en` y `reautenticado_en` de la fila vigente de `better_auth.session` con ese id (D15; en B10 se suma el instante del segundo factor); 0 filas si no existe o venció".

`07` RF-BD-026.CA1: la lista pasa a "`user`, `session`, `account`, `verification`, `organization`, `member`, `invitation`, `jwks` y `rateLimit`, 00 §3.2, más la tabla propia `better_auth.bloqueo_ingreso` (D29), y sin la tabla de la 2FA hasta B10 (C3)". CA2: "`tiene_2fa = false` (hasta B10 no existe `"twoFactorEnabled"`, C3)". CA8: quitar `"twoFactorEnabled"` de la lista de columnas y agregar "`reautenticado_en`, `terminos_version` y `terminos_aceptados_en` son columnas adicionales (D15, D29)". Fila `tiene_2fa` de `usuario`: "Defecto `false`. Hasta B10 siempre `false`; desde B10 espejo de `user."twoFactorEnabled"`".

Registrar en la tabla de correcciones de 07 y 06 (la de "Cambios que este capítulo pide") una línea con "C3, D15 y D29, B1 Tarea 1".

- [ ] **Step 7: Ver que pasan**

Run:
```bash
uv run python -m infra.local.levantar
uv run pytest infra/ci/pruebas/test_fijacion.py infra/local/pruebas/test_ddl_better_auth.py apps/api/pruebas/calidad/test_versiones.py apps/api/pruebas/calidad/test_reautenticacion_en_la_especificacion.py apps/api/pruebas/migraciones/test_better_auth.py -v
npm run prueba -w apps/web
uv run pytest
```
Expected: `8 passed` en `test_fijacion.py`, `1 passed` en `test_ddl_better_auth.py`, `5 passed` en la prueba de especificación, `10 passed` en `test_better_auth.py` y los de `test_versiones.py` en verde (con `test_corte_de_la_regla_de_14_dias_es_el_mismo_en_uv_y_npm` y `test_segunda_fijacion_registrada_en_versiones`); `npm run prueba -w apps/web` con las pruebas de `esquema.test.ts` en verde; y la suite completa en verde, incluidas `test_alembic_check_sin_diferencias`, `test_ida_y_vuelta_completa`, `test_bajar_a_base_deja_solo_el_esquema_abasto_con_su_tabla_de_version` y la comparación de privilegios con la matriz. Si `test_bajar_a_base...` falla porque `better_auth` no queda vacío, el `downgrade` de esta revisión no restauró el esquema.

Verificación de unión (D30), sobre la rama al día con `main`:
```bash
uv run ruff format --check . && uv run ruff check . && uv run mypy
npm run lint -w apps/web && npm run tipos -w apps/web
uv run python -m infra.ci.verificar_local
```
Expected: todo en verde, sin avisos nuevos de `pip-audit` ni de `npm audit` sobre `better-auth`, `pg`, `@better-auth/cli` ni `pyjwt`. Si una de las reglas de estructura de `calidad` rechaza un archivo nuevo (por ejemplo, la lista de módulos con mypy estricto), se agrega ahí y se anota en el commit.

- [ ] **Step 8: Commit**

```bash
git add .npmrc pyproject.toml uv.lock package.json package-lock.json pruebas_e2e/package.json apps/api/pyproject.toml apps/web/package.json apps/web/src/lib/auth apps/web/pruebas apps/api/migraciones apps/api/pruebas infra docs/operacion docs/requerimientos/06-arquitectura-seguridad-y-rnf.md docs/requerimientos/07-modelo-de-datos-y-api.md
git commit -m "feat(auth): segunda fijación de versiones y esquema better_auth con su DDL y bloqueo_ingreso (C3, D15, D29)"
```
