# Librerías con vulnerabilidades: avisos de Dependabot en `main`

- Fecha: 2026-11-27 (trabajo del 28-11-2026).
- Rama: `cliente/g-librerias` (worktree `C:/dev/abasto-wt/g-librerias`), desde `c2d6c07`.
- Requisitos de partida: 06 RF-ARQ-003 (versiones fijadas, regla de 14 días, CA3 parche de seguridad, CA4 plazo de corrección:
  7 días una crítica y 30 una alta con parche disponible en una dependencia en uso) y RF-PRU-009 (análisis de dependencias).
  Registro: `docs/operacion/versiones.md`; pruebas: `apps/api/pruebas/calidad/test_versiones.py`.

## 0. Lo que hay hoy (comprobado)

| Hecho | Fuente |
|---|---|
| 57 avisos abiertos de Dependabot (3 críticos, 27 altos); todos de npm, en `package-lock.json` | `gh api repos/…/dependabot/alerts` (solo lectura) |
| Python (`uv.lock`, con y sin grupos de desarrollo): `pip-audit` no encuentra vulnerabilidades | `uv export` + `pip-audit --no-deps` |
| Lo que corre en producción (`npm audit --omit=dev`): solo `glob` 13.0.6 y su `minimatch` 10.2.6, que trae `@sentry/nextjs` 11.8.0 por `@sentry/bundler-plugins` (se usa al construir la web). Moderados: GHSA-3g3m-2fjr-6pw4 y GHSA-g3hv-75wg-m249 | `npm audit --omit=dev` |
| `better-auth` 1.7.10, el que corre la web, no está afectado. Los 14 avisos de `better-auth` (2 críticos) son de la copia 1.4.22 que trae `@better-auth/cli`, que solo genera el DDL en desarrollo | `npm ls better-auth` |
| El resto es de desarrollo: la CLI de `vercel` 64.5.0 (tar, undici, smol-toml, js-yaml, path-to-regexp, ajv, zod, @fastify/busboy), ESLint (minimatch) y `@better-auth/cli` (better-auth, lodash por chevrotain) | `npm ls` |
| Las versiones de `vercel` con 14 o más días (hasta 65.15.0) siguen trayendo las mismas dependencias vulnerables; la que npm propone (68.0.0) salió el 27-11-2026 y ni siquiera ella cambia `undici` 5.28.4 ni `path-to-regexp` 6.1.0 de `@vercel/node` | `npm view` |

## 1. Reglas que se mantienen

1. Regla de 14 días (RF-ARQ-003): toda versión nueva del bloqueo, directa o indirecta, tiene 14 o más días de publicada al
   28-11-2026. Los `npm install` se corren con `--before=2026-11-14`; `.npmrc` sigue en `before=2026-10-19` (el corte de la
   segunda fijación). Cada versión directa que pasa el corte queda como «Excepción de seguridad» en `versiones.md` y en
   `EXCEPCIONES_NPM`, como `next` 16.4.5. Lo revisa también `infra.ci.antiguedad --base <base>`.
2. Sin saltos de versión mayor que rompan código: las transitivas se suben con `overrides` del `package.json` raíz dentro de
   su misma serie mayor (patrón ya usado con `zod` y `drizzle-orm`). Lo que solo se corrige con un salto mayor o con una
   versión de menos de 14 días queda pendiente con su riesgo real.
3. Python no se toca: no tiene avisos.

## 2. Qué se hace, por grupo (un commit cada uno)

| Grupo | Cambio | Avisos que cierra |
|---|---|---|
| Producción (web) | `@sentry/nextjs` 11.8.0 → 11.12.0 (10-11-2026; la 11.13.0 tiene 12 días). Trae `glob` 14.0.6 y `minimatch` 11.0.8 | GHSA-3g3m-2fjr-6pw4, GHSA-g3hv-75wg-m249 en lo que va a producción: `npm audit --omit=dev` queda en 0 |
| Desarrollo: ESLint | `eslint` 10.13.0 → 10.15.0 (13-11-2026), que pasa a `minimatch` 11 | minimatch de ESLint 10 |
| Desarrollo: CLI de Vercel | `overrides` en la misma serie: `tar` 7.5.22, `smol-toml` 1.9.0, `js-yaml` 4.3.2, `path-to-regexp` 6.3.0 y 8.4.2, `ajv` 8.18.0 (serie 8), `zod` 4.6.7 (serie 4), `minimatch` 10.2.6 (serie 10), `undici` 5.29.0 (serie 5) | tar (crítico), js-yaml, smol-toml, path-to-regexp, ajv, zod 4, minimatch 10 altos |
| Desarrollo: `@better-auth/cli` | `lodash` 4.18.1 bajo chevrotain; `better-auth` de la CLI a 1.7.10 (la misma de la web) solo si el DDL que genera sigue siendo el fijado (`test_el_ddl_fijado_es_el_que_genera_la_cli`) | lodash; better-auth (2 críticos) si la prueba pasa |

## 3. La prueba que falla primero

`test_bloqueo_npm_sin_versiones_con_avisos_corregidos` en `apps/api/pruebas/calidad/test_versiones.py`: una lista
`AVISOS_NPM` con cada aviso (paquete, rango afectado, versión que lo corrige, GHSA) y otra `AVISOS_ACEPTADOS` con cada copia del
bloqueo que se deja vulnerable a propósito (ruta en `package-lock.json`, aviso y motivo). La prueba recorre `package-lock.json`
sin red y falla si alguna copia cae en un rango sin estar aceptada, o si una aceptada ya no está vulnerable (para que la lista no
se quede vieja). Cada aceptada tiene su fila en la sección «Avisos aceptados» de `versiones.md`.

## 4. Lo que queda sin corregir (decisión: lo más seguro es no forzarlo)

- `undici` 5.x de la CLI de Vercel (y su `@fastify/busboy` 2.1.1): la corrección está solo en la serie 6 y `@vercel/node` fija
  5.28.4 incluso en su última versión. Forzar la 6 podría romper `vercel build`/`deploy`, que no se pueden probar sin la cuenta.
  Riesgo real bajo: la CLI corre solo en el trabajo de despliegue de CI, habla solo con la API de Vercel por TLS y no usa
  WebSocket, interceptor de reintentos ni opciones TLS propias.
- `zod` 3.22.4 de paquetes de Vercel: la corrección está solo en la 4 (salto mayor). Riesgo real bajo: valida configuración
  propia del proyecto, no datos de terceros.
- `minimatch` 10.2.6 de `typescript-eslint` 8.71.2 (moderado GHSA-g3hv-75wg-m249): la 8.73.0 que lo corrige tiene 12 días. Los
  patrones los escribe el propio repositorio. Se cierra en la próxima fijación.
- `better-auth` 1.4.22 de la CLI, si el DDL cambia con 1.7.10: la CLI nunca levanta un servidor de identidad; los avisos son de
  flujos OAuth, enlace mágico y organización en un servidor en marcha. Riesgo real nulo en desarrollo.
- Lo que Dependabot siga mostrando de estos paquetes se cierra a mano en GitHub como «riesgo aceptado» (lo hace el fundador).
