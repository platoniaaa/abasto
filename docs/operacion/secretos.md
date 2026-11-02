# Secretos y cuentas del fundador

Registro de cada secreto de Abasto y de las cuentas del fundador (06 RF-SEG-014.CA2 y RF-SEG-008.CA7). Este archivo no lleva ningún valor: solo nombres, piezas, ambientes, dueños y fechas. Los valores los escribe el fundador directamente en el panel del servicio, en `gh secret set` desde su propia terminal o en su gestor de contraseñas; los agentes no los ven ni los escriben (08 RF-MET-020.CA3).

La rotación sigue `docs/runbooks/rotar-secreto.md`: cada `secreto_rotacion_meses` (12) sin sospecha y en 24 h ante una sospecha de exposición. «Sin rotar» significa que el secreto aún no existe fuera del equipo del fundador: en B0 solo hay valores falsos de desarrollo.

## Secretos

| Nombre | Pieza | Ambiente | Dueño | Última rotación |
|---|---|---|---|---|
| `BD_API_URL` | API | Pruebas, producción | Fundador | Sin rotar |
| `BD_TRABAJADOR_URL` | Trabajador | Pruebas, producción | Fundador | Sin rotar |
| `CURSOR_CLAVE_HMAC` | API | Pruebas, producción | Fundador | Sin rotar |
| `SENTRY_DSN_API` | API | Pruebas, producción | Fundador | Sin rotar |
| `CLIENTE_REF_CLAVE_HMAC` | Trabajador | Pruebas, producción | Fundador | Sin rotar |
| `BD_MIGRACIONES_PRUEBAS_URL` | GitHub (secreto del repositorio) | Pruebas | Fundador | Sin rotar |
| `BD_RESPALDO_PRUEBAS_URL` | GitHub (secreto del repositorio) | Pruebas | Fundador | Sin rotar |
| `RENDER_GANCHO_PRUEBAS` | GitHub (secreto del repositorio) | Pruebas | Fundador | Sin rotar |
| `VERCEL_TOKEN` | GitHub (secreto del repositorio) | Pruebas | Fundador | Sin rotar |
| `HASHES_PROHIBIDOS` | GitHub (secreto del repositorio en Actions y en Dependabot) | CI | Fundador | Cargado por el fundador el 02-11-2026 con `gh secret set HASHES_PROHIBIDOS` y `gh secret set HASHES_PROHIBIDOS --app dependabot` (Tarea 24) |
| `BD_CLAVE_ABASTO_MIGRACIONES` | Clave del rol abasto_migraciones | Local, pruebas | Fundador | Sin rotar |
| `BD_CLAVE_ABASTO_API` | Clave del rol abasto_api | Local, pruebas | Fundador | Sin rotar |
| `BD_CLAVE_ABASTO_WORKER` | Clave del rol abasto_worker | Local, pruebas | Fundador | Sin rotar |
| `BD_CLAVE_ABASTO_AUTH` | Clave del rol abasto_auth | Local, pruebas | Fundador | Sin rotar |
| `BD_CLAVE_ABASTO_RESPALDO` | Clave del rol abasto_respaldo | Local, pruebas | Fundador | Sin rotar |

Notas:

- `BD_API_URL` y `BD_TRABAJADOR_URL` llevan la clave de su rol dentro de la URL, así que se rotan junto con `BD_CLAVE_ABASTO_API` y `BD_CLAVE_ABASTO_WORKER`.
- `ABASTO_VERSION` no se define en el proyecto de Vercel: una variable del proyecto mandaría sobre la versión del despliegue y la dejaría fija y vieja. `desplegar_pruebas` la pasa en cada despliegue con `vercel deploy --prebuilt --prod --env ABASTO_VERSION=<sha>` (la web la lee en cada petición, no al construir). `VERCEL_GIT_COMMIT_SHA` queda solo como respaldo.
- `CLIENTE_REF_CLAVE_HMAC` queda fuera de la rotación anual: se rota solo ante sospecha (06 RF-SEG-014.CA6).
- `HASHES_PROHIBIDOS` vive en dos almacenes de GitHub: el de Actions y el de Dependabot, porque las corridas que dispara Dependabot no reciben los secretos de Actions. Al rotarlo se cambian los dos. Son huellas del nombre de la empresa ficticia del prototipo (Tarea 17), no credenciales.
- Las claves de Claude, del almacenamiento y del correo, el secreto de Better Auth y las credenciales de Google se agregan a esta tabla en el bloque que las introduce (B1, B3 y B7).

## Cuentas del fundador

Cada cuenta debe tener 2FA activada y la fecha de la última comprobación anotada aquí (06 RF-SEG-008.CA7). Según C3, la 2FA de los usuarios de Abasto llega en B10; esto se refiere a las cuentas del fundador en los proveedores. Se llena en la Fase B, cuando el fundador crea las cuentas.

Pendientes del fundador (pospuestos el 02-11-2026, sin fecha fijada): el correo exclusivo de Abasto con 2FA, que también es `correo_contacto_plataforma`; el gestor de contraseñas con 2FA (sirve Bitwarden gratis); y pasar la cuenta de GitHub a ese correo, con 2FA y sus códigos de respaldo en el gestor. Hasta entonces la fila de GitHub queda pendiente y no se anota fecha de comprobación.

En el repositorio, las alertas de Dependabot y sus actualizaciones de seguridad quedaron activadas el 02-11-2026 (`gh api -X PUT repos/platoniaaa/abasto/vulnerability-alerts` y `.../automated-security-fixes`; 06 RF-PRU-009.CA4).

| Servicio | 2FA | Fecha de comprobación |
|---|---|---|
| Supabase | Pendiente | Pendiente |
| Vercel | Pendiente | Pendiente |
| Render | Pendiente | Pendiente |
| GitHub (cuenta personal `platoniaaa`, repositorio privado `platoniaaa/abasto`, GitHub Free; D3) | Pendiente: la cuenta aún no usa el correo exclusivo de Abasto ni guarda sus códigos de respaldo en un gestor de contraseñas; el fundador lo pospuso el 02-11-2026 (08 RF-MET-020.CA2) | Pendiente |
| AWS | Pendiente | Pendiente |
| Anthropic | Pendiente | Pendiente |
| Resend | Pendiente | Pendiente |
| Sentry | Pendiente | Pendiente |
| Google Cloud | Pendiente | Pendiente |

## Riesgo aceptado (D5)

Cualquier flujo de cualquier rama puede leer los secretos de repositorio. Con GitHub Free en un repositorio privado no existen los ambientes de GitHub, así que los secretos de despliegue a pruebas son secretos del repositorio, y GitHub se los entrega a cualquier flujo que dispare un `push` en cualquier rama, con el archivo de flujo de esa rama.

Para acotarlo: solo `principal.yml` los cita, ningún flujo se dispara con `push` fuera de `main`, nunca se usa `pull_request_target` (lo prueba `test_flujos.py`), y el gancho `pre-push` rechaza empujar una rama que agregue o cambie un flujo con `push` en otra rama. Hay un segundo vector: un flujo que cambia en una rama de este mismo repositorio y se dispara con `pull_request` recibe los secretos del repositorio y usa el archivo de flujo de la rama. Por eso, fuera de `principal.yml`, ningún flujo cita secretos salvo `HASHES_PROHIBIDOS` (huellas, no credenciales) y `GITHUB_TOKEN` (lo emite GitHub por ejecución): lo rechaza el gancho `pre-push` y lo prueba `test_flujos.py`. El tercer vector es el propio `principal.yml` cambiado en una rama: (a) si agrega otro disparador (`pull_request`, `issue_comment`, `workflow_run`, ...), el PR de la rama correría ese archivo con los secretos; (b) con su `workflow_dispatch`, `gh workflow run principal.yml --ref <rama>` corre la versión de la rama. Por eso el gancho `pre-push` exige que `principal.yml` se dispare exactamente con `push` a `main` y `workflow_dispatch`, y que todo job suyo que cite secretos lleve `github.ref == 'refs/heads/main'` en su `if` (como operando de `&&`, sin `||`), y que nada fuera de sus `jobs` cite secretos (el `env` del flujo llega a todo job, también al que no lleva ese `if`), así que un `--ref <rama>` no corre ninguno. El riesgo que queda es un agente que se salte el gancho (y después dispare la rama con `pull_request` o `--ref`). Se acepta porque en pruebas solo hay datos sintéticos (C1).

- Estado de la aceptación: aceptado por escrito por el fundador en el chat de la sesión de B0 (D5, sin pagar GitHub Pro).
- Fecha de aceptación: 02-11-2026.
- Se vuelve a lo escrito en B10, con los ambientes `pruebas` y `produccion` de GitHub.
