# Secretos y cuentas del fundador

Registro de cada secreto de Abasto y de las cuentas del fundador (06 RF-SEG-014.CA2 y RF-SEG-008.CA7). Este archivo no lleva ningún valor: solo nombres, piezas, ambientes, dueños y fechas. Los valores los escribe el fundador directamente en el panel del servicio, en `gh secret set` desde su propia terminal o en su gestor de contraseñas; los agentes no los ven ni los escriben (08 RF-MET-020.CA3).

La rotación sigue `docs/runbooks/rotar-secreto.md`: cada `secreto_rotacion_meses` (12) sin sospecha y en 24 h ante una sospecha de exposición. «Sin rotar» significa que el secreto aún no existe fuera del equipo del fundador: en B0 solo hay valores falsos de desarrollo.

## Secretos

| Nombre | Pieza | Ambiente | Dueño | Última rotación |
|---|---|---|---|---|
| `BD_API_URL` | API | Pruebas, producción | Fundador | Sin rotar |
| `BD_TRABAJADOR_URL` | Trabajador | Pruebas, producción | Fundador | Sin rotar |
| `CURSOR_CLAVE_HMAC` | API | Pruebas, producción | Fundador | Sin rotar |
| `ABASTO_ENLACES_CLAVE` | API y trabajador (firma los enlaces del proveedor; distinta de `CURSOR_CLAVE_HMAC`; en local y CI, si falta, se usa la del cursor) | Pruebas, producción | Fundador | Sin rotar |
| `SENTRY_DSN_API` | API | Pruebas, producción | Fundador | Sin rotar |
| `CLIENTE_REF_CLAVE_HMAC` | Trabajador | Pruebas, producción | Fundador | Sin rotar |
| `BD_MIGRACIONES_PRUEBAS_URL` | GitHub (secreto del repositorio) | Pruebas | Fundador | Sin rotar |
| `BD_RESPALDO_PRUEBAS_URL` | GitHub (secreto del repositorio) | Pruebas | Fundador | Sin rotar |
| `BD_RESPALDO_PRODUCCION_URL` | GitHub (secreto del repositorio; solo `respaldo.yml`; no se llena si el respaldo corre en Render) | Producción | Fundador | Sin rotar |
| `RESPALDO_CLAVE_PRIVADA` | Solo el gestor de contraseñas del fundador y su copia fuera de línea; nunca en un servicio | Producción | Fundador | Sin rotar |
| `RENDER_GANCHO_PRUEBAS` | GitHub (secreto del repositorio) | Pruebas | Fundador | Sin rotar |
| `VERCEL_TOKEN` | GitHub (secreto del repositorio) | Pruebas | Fundador | Sin rotar |
| `HASHES_PROHIBIDOS` | GitHub (secreto del repositorio) | CI | Fundador | Sin rotar |
| `CORREO_CLAVE_WEB` | Web | Pruebas, producción | Fundador | Sin rotar |
| `CORREO_CLAVE_TRABAJADOR` | API y trabajador | Pruebas, producción | Fundador | Sin rotar |
| `BD_CLAVE_ABASTO_MIGRACIONES` | Clave del rol abasto_migraciones | Local, pruebas | Fundador | Sin rotar |
| `BD_CLAVE_ABASTO_API` | Clave del rol abasto_api | Local, pruebas | Fundador | Sin rotar |
| `BD_CLAVE_ABASTO_WORKER` | Clave del rol abasto_worker | Local, pruebas | Fundador | Sin rotar |
| `BD_CLAVE_ABASTO_AUTH` | Web (clave del rol abasto_auth) | Local, pruebas, producción | `preparar_env` (local), fundador (pruebas y producción) | Sin rotar |
| `BD_WEB_URL` | Web (conexión de abasto_auth) | Local, pruebas, producción | `preparar_env` (local), fundador (pruebas y producción) | Sin rotar |
| `BETTER_AUTH_SECRET` | Web (también cifra la clave privada de `jwks`) | Local, pruebas, producción | `preparar_env` (local), fundador (pruebas y producción) | Sin rotar |
| `GOOGLE_CLIENT_SECRET` | Web (con `GOOGLE_CLIENT_ID`, que no es secreto) | Pruebas, producción | Fundador | Sin rotar |
| `MICROSOFT_CLIENT_SECRET` | Web (con `MICROSOFT_CLIENT_ID` y `MICROSOFT_TENANT_ID`, que no son secretos) | Pruebas, producción | Fundador | Vence a los 24 meses como máximo (lo fija Entra) |
| `ABASTO_VAPID_PRIVADA` | API y trabajador (notificaciones push; con `ABASTO_VAPID_PUBLICA`, que no es secreta) | Pruebas, producción | Fundador | Sin rotar (rotarla obliga a cada persona a reactivar las notificaciones) |
| `BD_CLAVE_ABASTO_RESPALDO` | Clave del rol abasto_respaldo | Local, pruebas | Fundador | Sin rotar |
| `CONECTORES_CLAVE_CIFRADO` | API y trabajador (cifra las credenciales de los conectores; en local y CI se deriva de `CURSOR_CLAVE_HMAC`) | Pruebas, producción | Fundador | Sin rotar |

Notas:

- `BD_API_URL` y `BD_TRABAJADOR_URL` llevan la clave de su rol dentro de la URL, así que se rotan junto con `BD_CLAVE_ABASTO_API` y `BD_CLAVE_ABASTO_WORKER`.
- `ABASTO_VERSION` no se define en el proyecto de Vercel: una variable del proyecto mandaría sobre la versión del despliegue y la dejaría fija y vieja. `desplegar_pruebas` la pasa en cada despliegue con `vercel deploy --prebuilt --prod --env ABASTO_VERSION=<sha>` (la web la lee en cada petición, no al construir). `VERCEL_GIT_COMMIT_SHA` queda solo como respaldo.
- `CLIENTE_REF_CLAVE_HMAC` queda fuera de la rotación anual: se rota solo ante sospecha (06 RF-SEG-014.CA6).
- `BD_WEB_URL` lleva la clave de `abasto_auth` dentro de la URL, así que se rota junto con `BD_CLAVE_ABASTO_AUTH`. Rotar `BETTER_AUTH_SECRET` invalida la clave privada de `jwks` guardada cifrada: hay que rotar también las claves de `jwks`. `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET` quedan vacíos hasta que el fundador crea el cliente OAuth (Tarea 18, D17). Lo mismo `MICROSOFT_CLIENT_ID` y `MICROSOFT_CLIENT_SECRET` (`MICROSOFT_TENANT_ID=common` por defecto). Cómo crearlos: `docs/operacion/entrar-con-google-y-microsoft.md`. `ABASTO_OAUTH_SIMULADO=1` es solo para local: en pruebas y producción la web se niega a arrancar.
- Las claves de Claude y del almacenamiento se agregan a esta tabla en el bloque que las introduce (B3 y B7).

## Cuentas del fundador

Cada cuenta debe tener 2FA activada y la fecha de la última comprobación anotada aquí (06 RF-SEG-008.CA7). Según C3, la 2FA de los usuarios de Abasto llega en B10; esto se refiere a las cuentas del fundador en los proveedores. Se llena en la Fase B, cuando el fundador crea las cuentas.

| Servicio | 2FA | Fecha de comprobación |
|---|---|---|
| Supabase | Pendiente | Pendiente |
| Vercel | Pendiente | Pendiente |
| Render | Pendiente | Pendiente |
| GitHub | Pendiente | Pendiente |
| AWS | Pendiente | Pendiente |
| Anthropic | Pendiente | Pendiente |
| Resend | Pendiente | Pendiente |
| Sentry | Pendiente | Pendiente |
| Google Cloud | Pendiente | Pendiente |

## Riesgo aceptado (D5)

Cualquier flujo de cualquier rama puede leer los secretos de repositorio. Con GitHub Free en un repositorio privado no existen los ambientes de GitHub, así que los secretos de despliegue a pruebas son secretos del repositorio, y GitHub se los entrega a cualquier flujo que dispare un `push` en cualquier rama, con el archivo de flujo de esa rama.

Para acotarlo: solo `principal.yml` los cita (y `respaldo.yml`, solo `BD_RESPALDO_PRODUCCION_URL`, que es de producción: `abasto_respaldo` lee toda la base y no escribe ninguna tabla), ningún flujo se dispara con `push` fuera de `main`, nunca se usa `pull_request_target` (lo prueba `test_flujos.py`), y el gancho `pre-push` rechaza empujar una rama que agregue o cambie un flujo con `push` en otra rama. Hay un segundo vector: un flujo que cambia en una rama de este mismo repositorio y se dispara con `pull_request` recibe los secretos del repositorio y usa el archivo de flujo de la rama. Por eso, fuera de `principal.yml`, ningún flujo cita secretos salvo `HASHES_PROHIBIDOS` (huellas, no credenciales) y `GITHUB_TOKEN` (lo emite GitHub por ejecución): lo rechaza el gancho `pre-push` y lo prueba `test_flujos.py`. El tercer vector es el propio `principal.yml` cambiado en una rama: (a) si agrega otro disparador (`pull_request`, `issue_comment`, `workflow_run`, ...), el PR de la rama correría ese archivo con los secretos; (b) con su `workflow_dispatch`, `gh workflow run principal.yml --ref <rama>` corre la versión de la rama. Por eso el gancho `pre-push` exige que `principal.yml` se dispare exactamente con `push` a `main` y `workflow_dispatch`, y que todo job suyo que cite secretos lleve `github.ref == 'refs/heads/main'` en su `if` (como operando de `&&`, sin `||`), y que nada fuera de sus `jobs` cite secretos (el `env` del flujo llega a todo job, también al que no lleva ese `if`), así que un `--ref <rama>` no corre ninguno. El riesgo que queda es un agente que se salte el gancho (y después dispare la rama con `pull_request` o `--ref`). Se acepta porque en pruebas solo hay datos sintéticos (C1).

Desde el 24-11-2026 el gancho exige además el `if` exacto (sin `${{ }}`), un primer paso que compara `$GITHUB_REF` en bash antes de recibir un secreto y que no se empujen ramas que solo difieran de `main` en mayúsculas. **Nada de eso detiene a quien pueda escribir en el repositorio y se salte el gancho local:** puede cambiar el flujo en su rama y correrlo. En este repositorio (privado, GitHub Free) la protección de ramas y los conjuntos de reglas responden 403 («Upgrade to GitHub Pro», comprobado el 24-11-2026) y los ambientes con secretos en repositorios privados exigen GitHub Pro o Team según la documentación de GitHub. La única defensa hoy es que solo el fundador tenga acceso de escritura (hoy, un colaborador) y 2FA.

- Estado de la aceptación: pendiente de la firma del fundador.
- Fecha de aceptación: pendiente.
- Se vuelve a lo escrito en B10, con los ambientes `pruebas` y `produccion` de GitHub.
