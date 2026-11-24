# Rotar un secreto

Cumple 06 RF-SEG-014.CA6. Quien ejecuta el procedimiento es el fundador: escribe cada valor nuevo directamente en el panel del servicio, en `gh secret set` desde su propia terminal o en su gestor de contraseñas. Ningún valor pasa por el chat, un archivo del repositorio ni un agente.

## Cuándo

- **Sospecha de exposición.** Desde que el fundador registra la sospecha, el secreto queda rotado en 24 h como máximo (≤ 24 h). Primero se rota, después se investiga.
- **Sin sospecha.** Cada `secreto_rotacion_meses` (12 meses, 00 §8). Se anota la fecha en la tabla «Secretos» de `docs/operacion/secretos.md`.

## Pasos generales

1. Genera el valor nuevo en el gestor de contraseñas (32 caracteres aleatorios o más; el mínimo de `CURSOR_CLAVE_HMAC` es 32).
2. Si el valor tiene otro extremo (la base, un proveedor), cámbialo allá primero; después, en el servicio que lo usa (tabla siguiente).
3. Despliega o reinicia la pieza para que lea el valor nuevo. Si falta o vale lo mismo que en `.env.example`, el proceso termina nombrando la variable (RF-SEG-014.CA4).
4. Comprueba `GET /api/v1/salud/lista`: debe responder 200.
5. Revoca el valor anterior en el proveedor.
6. Anota la fecha en `docs/operacion/secretos.md`.

## Pasos por secreto

| Secreto | Dónde se cambia | Cómo |
|---|---|---|
| `BD_API_URL` | Render | Rota la clave del rol abasto_api (ver «Claves de los roles de la base»), arma la URL con la clave nueva, usuario `abasto_api.<project_ref>` y `sslmode=verify-full`, y reemplázala en Render |
| `BD_TRABAJADOR_URL` | Render | Igual, con el rol abasto_worker |
| `CURSOR_CLAVE_HMAC` | Render | Valor nuevo de 32 caracteres o más. Los cursores en vuelo dejan de valer: quien los use pide la página de nuevo |
| `ABASTO_ENLACES_CLAVE` | Render (API y trabajador) | Valor nuevo de 32 caracteres o más, distinto de `CURSOR_CLAVE_HMAC`. Los enlaces del proveedor ya enviados dejan de valer: reenvía la OC para mandar uno nuevo |
| `SENTRY_DSN_API` | Render | Genera una clave nueva en el proyecto de Sentry, reemplaza el DSN y borra la clave anterior |
| `CLIENTE_REF_CLAVE_HMAC` | Render | Solo ante sospecha; ver «El caso de CLIENTE_REF_CLAVE_HMAC» |
| `BD_MIGRACIONES_PRUEBAS_URL` | Secreto del repositorio en GitHub | Rota la clave del rol abasto_migraciones y ejecuta `gh secret set BD_MIGRACIONES_PRUEBAS_URL` desde tu terminal |
| `BD_RESPALDO_PRUEBAS_URL` | Secreto del repositorio en GitHub | Igual, con el rol abasto_respaldo |
| `BD_RESPALDO_PRODUCCION_URL` | Secreto del repositorio en GitHub | Rota la clave del rol abasto_respaldo de producción y ejecuta `gh secret set BD_RESPALDO_PRODUCCION_URL` |
| `BD_RESPALDO_REGISTRO_PRODUCCION_URL` | Secreto del repositorio en GitHub | Se rota junto con `BD_TRABAJADOR_URL` de producción (mismo rol abasto_worker) y ejecuta `gh secret set BD_RESPALDO_REGISTRO_PRODUCCION_URL` |
| `RESPALDO_CLAVE_PRIVADA` | Gestor de contraseñas | Genera otro par (`respaldos.md`), reemplaza la variable `RESPALDO_CLAVE_PUBLICA` en GitHub y guarda la privada anterior 30 días: los respaldos viejos solo se abren con ella |
| `RENDER_GANCHO_PRUEBAS` | Secreto del repositorio en GitHub | Regenera el gancho de despliegue en Render (invalida el anterior) y ejecuta `gh secret set RENDER_GANCHO_PRUEBAS` |
| `VERCEL_TOKEN` | Secreto del repositorio en GitHub | Crea un token nuevo en Vercel, ejecuta `gh secret set VERCEL_TOKEN` y borra el token anterior |
| `HASHES_PROHIBIDOS` | Secreto del repositorio en GitHub | Calcula las huellas de nuevo en tu terminal, ejecuta `gh secret set HASHES_PROHIBIDOS` y actualiza tu `.env` local |
| `BD_CLAVE_ABASTO_MIGRACIONES` | Base y gestor de contraseñas | Ver «Claves de los roles de la base» |
| `BD_CLAVE_ABASTO_API` | Base y gestor de contraseñas | Ídem |
| `BD_CLAVE_ABASTO_WORKER` | Base y gestor de contraseñas | Ídem |
| `BD_CLAVE_ABASTO_AUTH` | Base y gestor de contraseñas | Ídem |
| `BD_CLAVE_ABASTO_RESPALDO` | Base y gestor de contraseñas | Ídem |

## Claves de los roles de la base

La clave de un rol no viaja en claro hacia la base: `infra/sql/roles.sql` recibe solo el verificador SCRAM.

1. En tu terminal, calcula el verificador sin dejar la clave en la historia ni en un argumento: `uv run python -m infra.local.scram` y escribe la clave nueva por la entrada estándar.
2. Fija el verificador del rol con `ALTER ROLE <rol> PASSWORD '<verificador>'`, o vuelve a aplicar `roles.sql` con `BD_VERIFICADOR_<ROL>` en el entorno de tu terminal.
3. Actualiza `BD_CLAVE_<ROL>` en tu gestor y, si aplica, la URL que la contiene (`BD_API_URL`, `BD_TRABAJADOR_URL`, `BD_MIGRACIONES_PRUEBAS_URL`, `BD_RESPALDO_PRUEBAS_URL`).
4. Reinicia las piezas que usan ese rol y comprueba la salud.

## Clave de firma del token

La web firma con EdDSA (Ed25519) el token que manda a la API (06 RF-ARQ-005); la API comprueba la firma con las claves públicas de `ABASTO_WEB_JWKS_URL`. No es un secreto de `.env`: la clave privada vive cifrada en la base de la web y la rota Better Auth (Tarea 14).

1. Se rota cada `clave_firma_rotacion_meses` (12) y ante cualquier sospecha.
2. La web publica la clave nueva junto a la anterior en su JWKS. La API la toma en 10 minutos o menos (`JWKS_EN_MEMORIA_MAX_SEGUNDOS`) y en 30 segundos o menos ante un `kid` nuevo (`JWKS_REFRESCO_MIN_SEGUNDOS`); durante ese tiempo acepta las dos.
3. La clave anterior se retira del JWKS después de `jwt_api_vigencia_minutos` (5) más esos 10 minutos: para entonces ya venció todo token firmado con ella y la API ya no la tiene en memoria.
4. Ante una sospecha de exposición, retira la clave anterior de inmediato: los tokens que ella firmó dejan de valer en cuanto la API relea el JWKS (10 minutos o menos) y la web pide uno nuevo en la siguiente llamada.
5. Comprueba que `GET /api/v1/salud/lista` responde 200 y que una persona con sesión viva sigue entrando.

## El caso de CLIENTE_REF_CLAVE_HMAC

`CLIENTE_REF_CLAVE_HMAC` firma el seudónimo `cliente_ref`. No entra en la rotación anual: se rota solo ante sospecha de exposición. Rotarla cambia todos los seudónimos nuevos, así que quedan sin relación posible con la historia anterior. El registro de la rotación debe dejar constancia de ese corte: anota en `docs/operacion/secretos.md` la fecha y la frase «los seudónimos nuevos ya no se pueden relacionar con la historia anterior».
