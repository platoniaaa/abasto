### Task 14: Better Auth en la web: rutas cerradas, sesión, token y reautenticación (sub-tareas 14a, 14b y 14c)

Cumple 06 RF-SEG-009.CA1 (sin `twoFactor`, C3); 06 RF-SEG-009.CA4; 06 RF-SEG-010.CA1, CA2 (programado y probado por configuración: el prefijo `__Secure-` medido contra el host de pruebas es de la fase nube, D18), CA3 y CA4 (cambio y restablecimiento de contraseña; desactivar la 2FA es de B10, C3); 06 RF-SEG-013.CA1 a CA6 (la fila de auditoría `sesion.bloqueo_por_intentos` la escribe el disparador de la Tarea 5 cuando esta tarea escribe `bloqueo_ingreso`); 06 RF-SEG-017.CA1; 06 RF-SEG-033.CA1 (sin las rutas de `two-factor`, C3, y con `/token` y `/verify-password` solo del servidor, decisión 14.1) y CA2; 06 RF-ARQ-005.CA1 (con `reauth_en` en lugar de `mfa` y `mfa_en`, D15) y CA2; 06 RF-ARQ-006.CA2 (conexión local de `abasto_auth` sin sentencias preparadas con nombre; el pooler en modo transacción es de la fase nube, D18); 06 RF-SEG-018.CA2 (D14 de B0); 06 RNF-SEG-001.CA4 (D14 de B0; alcance de la decisión 14.12); 07 RF-BD-026.CA5. Corrige 06 RF-SEG-033.CA1 y 07 RF-BD-026.CA5 citando C3 y la decisión 14.1, y suma a 06 RF-SEG-014 los nombres de los secretos nuevos.

Entrega el mecanismo que usan las pantallas de la Tarea 16, sin cerrar sus CA: el aviso "Ya tienes una cuenta en Abasto" (01 RF-PLAT-001.CA3), la aceptación de términos al registrarse (01 RF-PLAT-007.CA2, cuya parte de la base cerró la Tarea 5) y la salida de Google sin correo verificado (01 RF-PLAT-002.CA4). Las reglas de vínculo de Google de 01 RF-PLAT-002.CA2, CA3 y CA7 las agrega la Tarea 16 en los ganchos de `servidor.ts`. No adelanta ningún ID de otro bloque.

No requiere del fundador: corre entera en el PC con el proveedor de Google simulado (D17). La entrada con la cuenta real de Google es de la Tarea 18.

**Sub-tareas (D44).** Tres ramas, tres revisiones por otra sesión sin contexto y tres uniones, en orden (14a → 14b → 14c). Las decisiones, Files, Interfaces y Steps de abajo son el detalle común; cada sub-tarea escribe y ejecuta solo lo que este bloque le asigna, en el orden de los Steps. **Revisión de Alembic (D43):** ninguna de las tres.

- **Tarea 14a · Base de pruebas con Postgres, entorno, configuración y token EdDSA.** Rama `b1/t14a-base-y-token`; depende de las Tareas 5 y 7a.
  - Decisiones: 14.1 (solo la parte de servidor: `/token` se usa por `auth.api` desde `api.ts`), 14.14, 14.16, 14.17, 14.19, 14.20 y 14.23, y D15 en `session.create.before` (`reautenticado_en`).
  - Files: `campos.ts` y `esquema.ts`; `claves_auth.generado.ts` e `infra/local/claves_auth.py`; `configuracion_auth.ts` (con `cookiesSeguras`); `servidor.ts` con `crearPoolAuth`, `obtenerAuth`, `payloadDelToken` y un `crearAuth` con `baseURL`, `secret`, `database`, `trustedOrigins`, `emailAndPassword` (sin `sendResetPassword`), `emailVerification` (con `sendVerificationEmail` sin tasa), `session`, los `additionalFields`, `databaseHooks.user.create.before` (solo el correo en minúsculas), `databaseHooks.session.create.before` (solo `reautenticado_en`, D15) y `plugins` con `jwt` y `definePayload`; `sesion.ts`; `apps/web/src/lib/api.ts`; `infra/local/base_para_vitest.py`, `vitest.bd.config.ts`, `vitest.bd.global.ts`, `server-only-vacio.ts`, `vitest.config.ts`, `package.json`, `package-lock.json` y `versiones.md`; `pruebas/utiles.ts` (con `manejar = auth.handler` hasta la 14b); `.env.example`, `preparar_env.py`, `levantar.py` y `test_preparar_env.py`; `verificar_local.py`, su prueba y el flujo de CI; en 06 la tabla de RF-SEG-014 y `docs/operacion/secretos.md` (tercer párrafo del Step 7).
  - Pruebas: `configuracion_auth.test.ts` (4), `api.test.ts` (3), de `servidor.test.ts` los casos `RF-SEG-009.CA1 organization, admin, jwt…`, `RF-SEG-010.CA1 RF-SEG-010.CA3 sesión de 7 días…`, `RF-SEG-018.CA2 el único origen confiable…` y `RF-ARQ-005.CA1 el token lleva…` (4); con base, de `token.bd.test.ts` todos salvo `RF-ARQ-005.CA2 get-session no entrega el token y /token no existe por HTTP` (4) y `conexion.bd.test.ts` (2); pytest: `test_claves_auth.py`, `test_claves_auth_generadas.py`, `test_base_para_vitest.py`, `test_preparar_env.py` y `test_verificar_local.py`.
  - Steps: 1 y 2 con esas pruebas; 3 completo (la última comprobación, solo la línea de `disableSettingJwtHeader`); de 4, los puntos 1, 2 (solo `configuracion_auth.ts`), 4 (lo de arriba), 6 (solo `sesion.ts` y `api.ts`), 7 y 8 (solo `utiles.ts`); 5 con `6 passed`; 6 solo con el primer `curl` (`/api/auth/jwks` responde 200 por el manejador directo de Better Auth); 8 y 9 con su lista de archivos y el mensaje `feat(web): base de pruebas con Postgres y token EdDSA de Better Auth para la API (D15, D23)`.
- **Tarea 14b · Manejador de `/api/auth`: lista cerrada, `Origin`, formato de errores y tasa.** Rama `b1/t14b-manejador-y-lista-cerrada`; depende de la 14a.
  - Decisiones: 14.1 (la ruta HTTP cerrada y la corrección de 06 y 07), 14.2 a 14.7 y 14.18.
  - Files: `manejador.ts`, `rutas.ts`, `errores.ts`, `tasa.ts` y `apps/web/src/app/api/auth/[...todo]/route.ts`; Modify: `servidor.ts` (`rateLimit` con `REGLAS_TASA_BETTER_AUTH` y la tasa por destinatario en `sendVerificationEmail`) y `pruebas/utiles.ts` (`manejar = crearManejador(...)`); 06 RF-SEG-033.CA1 y 07 RF-BD-026.CA5 (primeros dos párrafos del Step 7).
  - Pruebas: `rutas.test.ts` (4), `estatico.test.ts` (4) y de `servidor.test.ts` el caso `RF-SEG-017.CA1 límite de tasa en la base…` (1); con base, `rutas.bd.test.ts` (3), `tasa.bd.test.ts` (3), el caso de `token.bd.test.ts` que quedó (1) y de `cuenta.bd.test.ts` los casos `RF-SEG-013.CA2 el registro exige verificar el correo…` y `RF-SEG-013.CA4 test_registro_con_correo_existente_no_revela_la_cuenta` (2); pytest: `test_codigos_de_error_de_la_web.py` y `test_rutas_better_auth_en_la_especificacion.py`.
  - Steps: 1 y 2 con esas pruebas; de 4, los puntos 2 (`errores.ts`, `rutas.ts`, `tasa.ts` y `traducirRespuestaAuth` sin los campos de contraseña), 4 (el `sendVerificationEmail` con `puedeEnviarCorreoCuenta`), 5 y 6 (solo `route.ts`); 5 con `9 passed`; 6 completo; 7 (06 RF-SEG-033.CA1 y 07 RF-BD-026.CA5); 8 y 9 con el mensaje `feat(web): manejador de Better Auth con lista cerrada, Origin, formato de errores y tasa (C3, decisión 14.1)`.
- **Tarea 14c · Contraseña, bloqueo, reautenticación, sesiones del super-admin, cookies y Google.** Rama `b1/t14c-credenciales`; depende de la 14b.
  - Decisiones: 14.8 a 14.13, 14.15, 14.21 y 14.22.
  - Files: `contrasena.ts`, `bloqueo.ts`, `reautenticacion.ts`, `acciones.ts` y `pruebas/google_simulado.ts`; Modify: `servidor.ts` (`sendResetPassword`, `user.create.before` con los términos, el super-admin de `session.create.before` y `session.update.before`, `account.create.before` y `update.before`, `socialProviders`, `advanced`, `autoSignInAfterVerification`, `hooks.before` y `hooks.after`), `manejador.ts` (`acepta_terminos` de 14.15 y la validación de la contraseña en `/sign-up/email`), `errores.ts` (los campos de contraseña de `traducirRespuestaAuth`) y `pruebas/utiles.ts` (`registrarYVerificar` manda `acepta_terminos: true`).
  - Pruebas: `contrasena.test.ts` (2) y de `servidor.test.ts` los casos `RF-SEG-009.CA1 Google solo con sus variables…`, `RF-SEG-010.CA2 cookie HttpOnly…` y `RF-SEG-013.CA2 RF-SEG-013.CA5 verificación obligatoria…` (3); con base, los otros 6 casos de `cuenta.bd.test.ts`, `sesion.bd.test.ts` (5) y `google.bd.test.ts` (3).
  - Steps: 1 y 2 con esas pruebas; de 3, las dos primeras comprobaciones (`reset-password:` y `storeIdentifier`); de 4, los puntos 2 (`contrasena.ts` y los campos de contraseña de `traducirRespuestaAuth`), 3, 4 (lo de arriba), 6 (`reautenticacion.ts` y `acciones.ts`) y 8 (`google_simulado.ts`); 5 con `14 passed`, que con las de 14a y 14b suman los `29 passed` del Step 5; 8 y 9 con el mensaje `feat(web): contraseña, bloqueo por cuenta, reautenticación, sesiones del super-admin, cookies y Google sin tokens (C3, D15, D17)`.

**Decisiones del plan de esta tarea** (el controlador las copia a "Desviaciones y decisiones del plan" del encabezado al unir las partes; aprueba el dueño de 06 salvo que se diga otra cosa):

- **14.1 · `/token` y `/verify-password` no se exponen por HTTP.** Decisión del plan: la lista cerrada de 06 RF-SEG-033.CA1 nombra "las del plugin `jwt` (token y `jwks`)", pero 06 RF-ARQ-005.CA2 prohíbe que un token para la API llegue al navegador, y `GET /api/auth/token` se lo entregaría a cualquier guion de la página con la cookie. Manda RF-ARQ-005.CA2: por HTTP solo sale `/jwks`; el token se pide en el servidor con `auth.api.getToken`. `/verify-password` tampoco (Review Focus 4): la reautenticación es una acción de servidor. El plugin `jwt` se configura con `disableSettingJwtHeader: true` para que `get-session` no devuelva la cabecera `set-auth-jwt`. La tarea corrige 06 RF-SEG-033.CA1 y 07 RF-BD-026.CA5 — por qué: un token de 5 min robado por un guion vale para la API — costo si me equivoco: si 06 exige la ruta, se suma una fila a `RUTAS_PERMITIDAS` (una línea), pero el riesgo vuelve.
- **14.2 · `/error` y `/ok` quedan fuera.** Decisión del plan: Better Auth redirige sus errores de OAuth a `/api/auth/error`; aquí `onAPIError.errorURL` es `<web>/entrar` (Better Auth agrega `?error=<código>`) y la Tarea 16 muestra el texto de 01 RF-PLAT-002.CA4. `/ok` es un latido que nadie usa — por qué: la lista es cerrada y ninguna de las dos está en RF-SEG-033.CA1 — costo si me equivoco: una fila en `RUTAS_PERMITIDAS`.
- **14.3 · El manejador traduce las respuestas de Better Auth al formato único de error.** Decisión del plan: toda respuesta 4xx o 5xx de `/api/auth/*` sale con el cuerpo de 07 RF-API-003.CA1 (`{"error": {codigo, mensaje, detalle, campos, traza_id}}`, `traza_id` = `X-Abasto-Solicitud` del proxy) con los códigos del catálogo de la API: `INVALID_EMAIL_OR_PASSWORD` → 401 `CREDENCIALES_INVALIDAS`; `EMAIL_NOT_VERIFIED` → 403 `CORREO_NO_VERIFICADO`; 429 → `DEMASIADAS_SOLICITUDES` con `Retry-After`; validaciones (`VALIDATION_ERROR` e `INVALID_EMAIL` de Better Auth) → 422 `VALIDACION` con `campos` (`REQUERIDO` o `FORMATO_INVALIDO`, sin copiar su `message`); lo demás 4xx → 422 `VALIDACION` sin campos y 5xx → 500 `ERROR_INTERNO`. Una prueba de `calidad` exige que cada código que emite la web esté en `CodigoError` — por qué: la web y la API muestran errores con la misma forma (07 RF-API-003.CA8) — costo si me equivoco: el cliente de Better Auth para el navegador no entiende estos cuerpos; no se usa (todo va por acciones de servidor, Tarea 16).
- **14.4 · El registro responde siempre lo mismo.** Decisión del plan: `POST /sign-up/email` responde 200 `{"estado": "revisa_tu_correo"}` sin cookie, exista o no el correo. Con un correo existente (comparado en minúsculas y sin espacios) el manejador no llama a Better Auth, envía "Ya tienes una cuenta en Abasto" si el contador por destinatario lo deja (14.6) y responde igual. Antes de mirar si existe, valida la contraseña (14.10) y que venga `acepta_terminos: true`, para que los errores tampoco distingan — por qué: Better Auth devuelve el `user` creado o `USER_ALREADY_EXISTS`, y las dos cosas revelan la cuenta (Review Focus 4) — costo si me equivoco: la diferencia de tiempo entre las dos ramas sigue existiendo; si el dueño de 06 la considera fuga, se iguala con una espera (media hora).
- **14.5 · Las pantallas llaman a las rutas con tasa por `llamarAuth`, no por `auth.api`.** Decisión del plan: el límite de tasa de Better Auth corre solo en su enrutador HTTP, y una llamada directa a `auth.api.signInEmail` lo salta. `llamarAuth(ruta, opciones)` arma una `Request` con el `Origin` de la web y la IP de la petición original y la pasa por el mismo manejador (lista cerrada, `Origin`, tasa, traducción de errores, registro normalizado). Una prueba estática falla si algún archivo fuera de `apps/web/src/lib/auth/` llama a `auth.api.signUpEmail`, `signInEmail`, `requestPasswordReset`, `sendVerificationEmail`, `resetPassword` o `changePassword` — por qué: 06 RF-SEG-017.CA1 pide las reglas por ruta y la Tarea 16 trabaja con acciones de servidor — costo si me equivoco: si `auth.api` sí aplica la tasa en la versión fijada, `llamarAuth` sobra pero no daña.
- **14.6 · Contador por destinatario de los correos de cuenta en la base de la web.** Decisión del plan: `tasa_correo_cuenta_por_destinatario_hora` (3) se cuenta en `better_auth."rateLimit"` con la clave `correo-cuenta:<sha256 del correo en minúsculas>` (ningún correo en claro), con ventana fija de 1 h y un candado `pg_advisory_xact_lock(hashtext(clave))`. Cuentan el reenvío de la verificación y "Ya tienes una cuenta"; la verificación que sale con el registro no cuenta. El restablecimiento de contraseña, cuya regla de 06 es "3 por hora, correo e IP, regla de Better Auth", cuenta la IP con la regla de Better Auth y el correo con la clave `correo-recuperacion:<sha256>`. Al pasarse, no se envía nada y la respuesta es la misma — por qué: 06 RF-SEG-017 dice "contador en base de la web", y la tabla ya existe (T1-e) — costo si me equivoco: si Better Auth limpia filas de `rateLimit` que no reconoce, se mueve a una tabla propia con una revisión nueva al final de la cadena.
- **14.7 · Una petición sin IP cuenta en un solo cubo (Better Auth, no el manejador).** Decisión del plan (corregida en la ronda 1 de la 14b): el manejador no pone ninguna IP. Better Auth 1.7.10 nunca salta la tasa: sin una IP que pueda resolver (sin `x-forwarded-for`, valor inválido como `sin-ip`, o varios valores sin `trustedProxies`) cuenta la petición en el cubo compartido `no-trusted-ip|<ruta>` (con `NODE_ENV` de test o desarrollo, en `127.0.0.1|<ruta>`) — por qué: falla cerrado sin código nuestro; `ip.test.ts` lo comprueba en un proceso con `NODE_ENV=production` — costo si me equivoco: en local, dos pestañas sin proxy comparten el límite de 5 por minuto. Para la fase nube: comprobar qué cabecera de IP entrega el proveedor (una sola IP en `x-forwarded-for`, o un valor con varios saltos) y, si trae varios, fijar `advanced.ipAddress.ipAddressHeaders` o `trustedProxies`; si no, todos los clientes compartirían un solo límite.
- **14.8 · Bloqueo por cuenta.** Decisión del plan: el gancho `before` de `/sign-in/email` busca la cuenta por correo; si `bloqueo_ingreso.bloqueado_hasta` es futuro, responde 401 `CREDENCIALES_INVALIDAS` con el mismo cuerpo que un correo inexistente, aunque la contraseña sea correcta. El gancho `after` suma un intento si la respuesta fue `INVALID_EMAIL_OR_PASSWORD` y la cuenta existe; al llegar a `login_bloqueo_intentos` (10) fija `bloqueado_hasta = now() + login_bloqueo_minutos` (15) y envía el correo `bloqueo_ingreso`; un ingreso correcto borra la fila. Un intento fallido después de vencido el bloqueo vuelve a contar desde 1. La contraseña errada de `reautenticar` también suma — por qué: 06 RF-SEG-013.CA3 y CA4; una sesión robada no debe permitir adivinar la contraseña — costo si me equivoco: una persona bloqueada por intentos de reautenticación tampoco puede entrar 15 min; si molesta, `reautenticar` deja de sumar (una línea).
- **14.9 · Cookie `Secure` y prefijo `__Secure-` solo en pruebas y producción.** Decisión del plan: `advanced.useSecureCookies` es verdadero solo con `ABASTO_AMBIENTE` `pruebas` o `produccion` (HTTPS). En `local` y `ci` la web corre en `http://localhost:3000` y la cookie va `HttpOnly`, `SameSite=Lax`, sin `Domain` y sin `Secure` — por qué: WebKit de Playwright no guarda cookies `Secure` sobre `http://localhost`, y los recorridos corren en tres navegadores (D12 de B0) — costo si me equivoco: ninguno fuera de local; la medición en el host real es de la fase nube (D18).
- **14.10 · Contraseña: largo, máximo y "no igual al correo" en un solo módulo.** Decisión del plan: `problemaDeContrasena(contrasena, correo)` aplica 06 RF-SEG-013.CA1 en `/sign-up/email`, `/change-password` y `/reset-password` (para esta última el gancho busca el correo con el token, en `verification.identifier = 'reset-password:<token>'`, forma sin verificar que confirma el Step 3), además de `minPasswordLength` y `maxPasswordLength` de Better Auth. El tope 128 es el de 06 RF-SEG-013.CA1 (`LARGO_MAX_CONTRASENA`) — costo si me equivoco: si el token de restablecimiento se guarda de otra forma, el gancho cambia su consulta (una línea).
- **14.11 · Super-admin: 12 h sin renovación.** Decisión del plan: el gancho `databaseHooks.session.create.before` fija `expiresAt = now + sesion_super_admin_vigencia_horas` si `user.role = 'admin'`, y `session.update.before` quita `expiresAt` de la actualización de esas sesiones — por qué: Better Auth renueva cuando `expiresAt − expiresIn + updateAge ≤ ahora`, y con 12 h eso pasa en la primera lectura — costo si me equivoco: si la versión fijada no pasa la actualización por el gancho, la sesión del super-admin duraría 7 días; lo detecta `test_super_admin_dura_12_horas_sin_renovar`.
- **14.12 · Alcance de 06 RNF-SEG-001.CA4 en Better Auth.** Decisión del plan: la clave privada de `jwks` va cifrada con `BETTER_AUTH_SECRET` (opción por defecto del plugin; no hay variable aparte para "la clave de cifrado de `jwks`" del encabezado), las contraseñas solo como hash, y los tokens de Google no se guardan (14.13). El token de la sesión y el identificador de restablecimiento, que Better Auth guarda tal cual, son estado de autenticación que solo `abasto_auth` lee (RF-SEG-009.CA5); si la versión fijada tiene `verification.storeIdentifier: "hashed"` (nombre sin verificar), se activa. Aprueba 06 — por qué: Better Auth no ofrece guardar el token de sesión como hash — costo si me equivoco: un adaptador propio que guarde `sha256(token)` (1 a 2 tareas).
- **14.13 · Google sin tokens.** Decisión del plan: el proveedor se registra solo si existen `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET`, con `accessType: "online"` (sin token de refresco) y alcances `openid`, `email` y `profile`. Los ganchos `databaseHooks.account.create.before` y `update.before` dejan en `null` `accessToken`, `refreshToken`, `idToken`, `accessTokenExpiresAt` y `refreshTokenExpiresAt`. Una cuenta de Google sin `email_verified` no entra (06 RF-SEG-013.CA2) — por qué: 06 RF-SEG-009.CA4 prefiere no guardarlos a guardarlos cifrados — costo si me equivoco: si Better Auth necesita el token de identidad después del ingreso, se guarda cifrado con `account.encryptOAuthTokens` (nombre sin verificar).
- **14.14 · `reauth_en` y `jti` del token.** Decisión del plan: `reauth_en` es un NumericDate (segundos Unix enteros, RFC 7519, como `iat`) o `null`; `jti` es un UUID v4 que pone `definePayload`. La Tarea 8 lo lee con esa forma — costo si me equivoco: cambiar el formato en dos funciones (aquí y en el verificador de la Tarea 8).
- **14.15 · Términos al registrarse.** Decisión del plan: el manejador exige `acepta_terminos: true` en `/sign-up/email` (si no, 422 `VALIDACION` con el texto de 01 RF-PLAT-001.CA5), lo quita del cuerpo, y `databaseHooks.user.create.before` fija `terminos_version = terminos_version_vigente` y `terminos_aceptados_en = ahora` solo cuando la ruta es `/sign-up/email`; el disparador de la Tarea 5 (decisión 5.3) los copia y audita. Con Google los términos quedan pendientes (01 RF-PLAT-002.CA1, Tarea 16). `terminos_version_vigente` se suma a las claves de D23 — por qué: los campos son `input: false` (T1, `esquema.ts`), y un registro sin términos no debe existir — costo si me equivoco: si el super-admin cambia la versión (B2), las cuentas nuevas quedan con la anterior hasta publicar la web y ven "Actualizamos nuestros términos" al entrar (la API lee la versión vigente de la base).
- **14.16 · Pruebas con base en un script aparte.** Decisión del plan: las pruebas que necesitan Postgres se llaman `*.bd.test.ts` y corren con `npm run prueba:bd -w apps/web` (`vitest.bd.config.ts`); `npm run prueba` las excluye. Su `globalSetup` pide a `uv run python -m infra.local.base_para_vitest crear` una base `abasto_vitest_<hex8>` migrada a la cabeza y la borra al final; las pruebas reciben por `inject` solo su `BD_WEB_URL` (`abasto_auth`). La verificación `web` de `verificar_local` pasa a necesitar base, y el job `web` de `verificaciones.yml` suma el servicio `postgres` como el de `aislamiento` — por qué: el job `web` de B0 no tiene base, y las pruebas no deben escribir en la base de desarrollo del fundador — costo si me equivoco: unos 30 s más por corrida del job `web`.
- **14.17 · Sin dependencias nuevas salvo `server-only`.** Decisión del plan: las pruebas firman y verifican JWS con `node:crypto` (Ed25519 y RS256 desde JWK) en vez de sumar `jose`. Se agrega `server-only` (0.0.1, publicado en 2023, cumple la regla de 14 días) con su fila en `versiones.md`, y Vitest lo resuelve a un módulo vacío — costo si me equivoco: ninguno.
- **14.18 · `Origin` obligatorio en todo lo que no es `GET`.** Decisión del plan: el manejador responde 403 `SIN_PERMISO` con `detalle.accion = "origen_no_permitido"` a toda petición que no sea `GET` y cuyo `Origin` falte o no sea el de la web, sin llamar a Better Auth; `trustedOrigins` es solo el origen de la web. Las acciones de servidor quedan con el control de origen propio de Next.js (sin `serverActions.allowedOrigins`) — por qué: 06 RF-SEG-018.CA2 y el catálogo no tiene un código propio para esto — costo si me equivoco: un cliente sin `Origin` (curl) no entra; no hay ninguno legítimo.
- **14.19 · Las variables nuevas llegan a un `.env` ya creado.** Decisión del plan: `infra.local.preparar_env` gana `completar_env(raiz)`, que agrega al `.env` existente las variables de `.env.example` que le faltan con su valor local, sin tocar las que ya están, y `levantar` la llama. Si la Tarea 7 ya la creó (para `ABASTO_BUZON_DIR`), se usa esa y aquí solo se suman los valores — por qué: `preparar_env` no hace nada si `.env` existe — costo si me equivoco: el fundador copia cuatro líneas a mano.
- **14.20 · El esquema `better_auth` por la conexión.** Decisión del plan: el pool se crea con `options: "-c search_path=better_auth"` y `application_name = "abasto-web"`; no es un dato de contexto (06 RF-ARQ-006.CA3 no aplica). node-postgres solo usa sentencias preparadas con nombre cuando la consulta trae `name`, y el adaptador de Better Auth no lo pone; una prueba espía el pool — costo si me equivoco: si el pooler en modo transacción no acepta `options` (fase nube, D18), se pasa a `ALTER ROLE abasto_auth SET search_path = better_auth` en `infra/sql/roles.sql`.
- **14.21 · Verificar el correo abre la sesión.** Decisión del plan: `emailVerification.autoSignInAfterVerification = true` y `callbackURL` a la página que diga la Tarea 16 — por qué: 01 RF-PLAT-003 lleva a crear la empresa justo después — costo si me equivoco: una línea; la Tarea 16 puede apagarla.
- **14.22 · Cambiar la contraseña siempre cierra las otras sesiones.** Decisión del plan: el gancho `before` de `/change-password` fuerza `revokeOtherSessions = true` sea cual sea el cuerpo, y `revokeSessionsOnPasswordReset = true` — por qué: 06 RF-SEG-010.CA4 y RF-SEG-013.CA5 no dejan elegir — costo si me equivoco: ninguno.
- **14.23 · `CAMPOS_ADICIONALES` pasa a `campos.ts`.** Decisión del plan: `esquema.ts` (Tarea 1) crea su propio `betterAuth` con un `Pool` al importarse; para no importarlo, los campos adicionales se mueven a `apps/web/src/lib/auth/campos.ts` y los dos archivos los importan de ahí, y una prueba exige que `servidor.ts` y `esquema.ts` carguen los mismos plugins de base — costo si me equivoco: ninguno.

**Files:**
- Create: `apps/web/src/lib/auth/servidor.ts` (`crearAuth`, `crearPoolAuth`, `obtenerAuth`, `payloadDelToken`), `apps/web/src/lib/auth/manejador.ts` (`crearManejador`, `manejarAuth`, `llamarAuth`), `apps/web/src/lib/auth/rutas.ts` (lista cerrada), `apps/web/src/lib/auth/errores.ts` (formato único), `apps/web/src/lib/auth/configuracion_auth.ts`, `apps/web/src/lib/auth/contrasena.ts`, `apps/web/src/lib/auth/bloqueo.ts`, `apps/web/src/lib/auth/tasa.ts`, `apps/web/src/lib/auth/reautenticacion.ts`, `apps/web/src/lib/auth/acciones.ts` (`"use server"`: `reautenticar`), `apps/web/src/lib/auth/sesion.ts` (`sesionActual`), `apps/web/src/lib/auth/campos.ts` (decisión 14.23)
- Create: `apps/web/src/lib/auth/claves_auth.generado.ts` (generado, D23 y decisión 14.15), `infra/local/claves_auth.py`
- Create: `apps/web/src/app/api/auth/[...todo]/route.ts`
- Create: `apps/web/src/lib/api.ts` (solo servidor)
- Create: `infra/local/base_para_vitest.py`, `apps/web/vitest.bd.config.ts`, `apps/web/vitest.bd.global.ts`, `apps/web/src/lib/pruebas/server-only-vacio.ts`, `apps/web/src/lib/auth/pruebas/utiles.ts`, `apps/web/src/lib/auth/pruebas/google_simulado.ts`
- Modify: `apps/web/src/lib/auth/esquema.ts` (importa `CAMPOS_ADICIONALES` de `campos.ts`), `apps/web/vitest.config.ts` (excluye `*.bd.test.ts`; alias de `server-only`), `apps/web/package.json` (`server-only`; script `prueba:bd`), `package-lock.json`, `docs/operacion/versiones.md` (fila de `server-only`)
- Modify: `.env.example` (`BD_WEB_URL`, `BETTER_AUTH_URL`, `BETTER_AUTH_SECRET`, `API_URL`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`), `infra/local/preparar_env.py` (`BD_WEB_URL` en `URL_DE_ROL`, valores locales, `completar_env`), `infra/local/levantar.py` (llama a `completar_env`), `infra/local/pruebas/test_preparar_env.py` (cinco URL en vez de cuatro; `completar_env`)
- Modify: `infra/ci/verificar_local.py` (`web` en `NECESITAN_BASE`; orden `vitest con base`), `infra/ci/pruebas/test_verificar_local.py` (la orden nueva), `.github/workflows/verificaciones.yml` (variables `BD_WEB_URL`, `BETTER_AUTH_URL`, `BETTER_AUTH_SECRET` y `API_URL` falsas de CI; servicio `postgres`, `preparar_bd` y `npm run prueba:bd -w apps/web` en el job `web`)
- Modify: `docs/requerimientos/06-arquitectura-seguridad-y-rnf.md` (RF-SEG-033.CA1; tabla de RF-SEG-014 con `BETTER_AUTH_SECRET`, `GOOGLE_CLIENT_SECRET`, `BD_CLAVE_ABASTO_AUTH` y `BD_WEB_URL`), `docs/requerimientos/07-modelo-de-datos-y-api.md` (RF-BD-026.CA5), `docs/operacion/secretos.md` (las mismas filas, sin valores)
- Test (Vitest sin base): `apps/web/src/lib/auth/configuracion_auth.test.ts`, `apps/web/src/lib/auth/rutas.test.ts`, `apps/web/src/lib/auth/servidor.test.ts`, `apps/web/src/lib/auth/contrasena.test.ts`, `apps/web/src/lib/auth/estatico.test.ts`, `apps/web/src/lib/api.test.ts`
- Test (Vitest con base): `apps/web/src/lib/auth/rutas.bd.test.ts`, `apps/web/src/lib/auth/cuenta.bd.test.ts`, `apps/web/src/lib/auth/sesion.bd.test.ts`, `apps/web/src/lib/auth/token.bd.test.ts`, `apps/web/src/lib/auth/google.bd.test.ts`, `apps/web/src/lib/auth/tasa.bd.test.ts`, `apps/web/src/lib/auth/conexion.bd.test.ts`
- Test (pytest): `infra/local/pruebas/test_claves_auth.py`, `infra/local/pruebas/test_base_para_vitest.py`, `apps/api/pruebas/calidad/test_claves_auth_generadas.py`, `apps/api/pruebas/calidad/test_codigos_de_error_de_la_web.py`, `apps/api/pruebas/calidad/test_rutas_better_auth_en_la_especificacion.py`

**Interfaces:**
- Consumes:
  - Tarea 1: el esquema `better_auth` con las columnas de `COLUMNAS_QUE_USA_ABASTO` (`"user"` con `role`, `"emailVerified"`, `terminos_version`, `terminos_aceptados_en`; `session` con `token`, `"userId"`, `"expiresAt"`, `"activeOrganizationId"`, `reautenticado_en`, `"createdAt"`, `"updatedAt"`; `account` con `"providerId"`, `"accountId"`, `password`, `"accessToken"`, `"refreshToken"`, `"idToken"`; `verification`; `organization`; `member`; `jwks` con `"publicKey"` y `"privateKey"`; `"rateLimit"` con `id`, `key`, `count`, `"lastRequest"`; `bloqueo_ingreso`), con `SELECT`, `INSERT`, `UPDATE` y `DELETE` para `abasto_auth`; `apps/web/src/lib/auth/esquema.ts` (`auth.options.plugins` en el orden `organization`, `admin`, `jwt`); `apps/web/pruebas/rutas_better_auth_<v>.txt` con la versión de `better-auth` de `package-lock.json`; `better-auth` y `pg` fijados en `apps/web/package.json`.
  - Tarea 5: los disparadores `app.espejo_usuario` (copia `terminos_*`; rechaza `role = 'admin'` fuera de `abasto_migraciones`, decisión 5.2), `app.registrar_ingreso` (sobre `session`) y `app.registrar_bloqueo_ingreso` (sobre `bloqueo_ingreso`, decisión 5.5).
  - Tarea 7 (`apps/web/src/lib/correo.ts`): `type TipoCorreoCuenta = "verificacion_correo" | "recuperacion_contrasena" | "ya_tienes_cuenta" | "bloqueo_ingreso"`; `type MensajeCorreo = { destinatario: string; asunto: string; tipo: string; texto: string; enlaces: string[] }`; `interface AdaptadorCorreoWeb { enviar(mensaje: MensajeCorreo): Promise<{ estado: "enviado" | "suprimido_en_pruebas"; id: string | null }> }`; `crearBuzonArchivos(carpeta: string): AdaptadorCorreoWeb`; `adaptadorCorreoDelEntorno(entorno: Record<string, string | undefined>): AdaptadorCorreoWeb`; `correoDeCuenta(tipo: TipoCorreoCuenta, destinatario: string, datos: { url?: string; urlEntrar?: string; urlRecuperar?: string; minutos?: number }): MensajeCorreo`; `leerBuzon(carpeta: string): Promise<Array<{ destinatario: string; asunto: string; tipo: string; enlaces: string[] }>>` (lee los `.json`). Si la Tarea 7 los publicó con otro nombre o forma, se usan los de `correo.ts` y se anota en el commit. Si falta el tipo `bloqueo_ingreso`, esta tarea lo agrega a `correoDeCuenta` con asunto "Bloqueamos por {minutos} minutos la entrada a tu cuenta de Abasto" y texto "Hubo {intentos} intentos seguidos con una contraseña equivocada en tu cuenta. Por seguridad, nadie puede entrar durante {minutos} minutos. Si no fuiste tú, cambia tu contraseña aquí: {urlRecuperar}".
  - B0: `CABECERA_SOLICITUD` y `nuevaSolicitud()` de `apps/web/src/lib/monitoreo.ts`; `AMBIENTES`, `type Ambiente` y `esAmbiente` de `apps/web/src/lib/ambiente.ts`; el proxy de `apps/web/src/proxy.ts` (pone `X-Abasto-Solicitud` también en `/api/auth/*`); `valores_configuracion_semilla()` de `abasto_api.semilla`; de `infra.local.bd_local`, `crear_base`, `borrar_base`, `url_con_base`, `validar_nombre_de_base`, `aplicar_migraciones`, `leer_env` y `url_de_rol`; `cargar_env()` de `infra.pruebas_comunes`; `CodigoError` de `abasto_api.errores.catalogo`; `RAIZ_REPO` y `RUTA_06` de `infra.rutas`; `criterio_de(ruta, id_, ca)` de `utiles_especificacion`.
- Produces:
  - `apps/web/src/lib/auth/claves_auth.generado.ts`: `export const CLAVES_AUTH = { contrasena_largo_min: 10, jwt_api_vigencia_minutos: 5, login_bloqueo_intentos: 10, login_bloqueo_minutos: 15, reautenticacion_vigencia_minutos: 10, recuperacion_contrasena_vigencia_minutos: 60, sesion_super_admin_vigencia_horas: 12, sesion_vigencia_dias_corridos: 7, tasa_correo_cuenta_por_destinatario_hora: 3, terminos_version_vigente: "1", verificacion_correo_vigencia_horas: 24 } as const;` (orden alfabético, con la cabecera "Generado por `uv run python -m infra.local.claves_auth --escribir`. No editar a mano.").
  - `infra.local.claves_auth`: `CLAVES: tuple[str, ...]` (las nueve de D23 más `terminos_version_vigente`, decisión 14.15, y `reautenticacion_vigencia_minutos`, que fija el `Max-Age` de la operación pendiente de la Tarea 17, T17-5); `RUTA_GENERADA: Path` (`apps/web/src/lib/auth/claves_auth.generado.ts`); `contenido_generado(valores: Mapping[str, object] | None = None) -> str` (con `valores_configuracion_semilla()` por defecto; `KeyError` si falta una clave); `main(argv: Sequence[str] | None = None) -> int` (`--escribir` guarda el archivo; `--verificar` sale con 1 si difiere).
  - `infra.local.base_para_vitest`: `PREFIJO = "abasto_vitest"`; `crear(entorno: Mapping[str, str] | None = None) -> dict[str, str]` (crea `abasto_vitest_<hex8>` con `crear_base`, aplica las migraciones con `BD_MIGRACIONES_URL` apuntada a ella y devuelve `{"nombre": ..., "BD_WEB_URL": url_con_base(entorno["BD_WEB_URL"], nombre)}`); `borrar(nombre: str, entorno: Mapping[str, str] | None = None) -> None` (rechaza un nombre sin el prefijo); `marcar_super_admin(nombre: str, auth_user_id: str, entorno: Mapping[str, str] | None = None) -> None` (`UPDATE better_auth."user" SET role = 'admin'` con `BD_MIGRACIONES_URL` en esa base, la única conexión que la decisión 5.2 deja pasar); `main(argv) -> int` con `crear` (imprime el JSON), `borrar --base <nombre>` y `super-admin --base <nombre> --usuario <id>`.
  - `apps/web/src/lib/auth/campos.ts`: `export const CAMPOS_ADICIONALES` (el mismo objeto de la Tarea 1).
  - `apps/web/src/lib/auth/configuracion_auth.ts`:
    - `export type ConfiguracionAuth = { ambiente: Ambiente; urlWeb: string; secreto: string; bdWebUrl: string; urlApi: string; google: { clientId: string; clientSecret: string } | null }`.
    - `export const LARGO_MIN_SECRETO = 32` (mínimo de Better Auth para `secret`).
    - `export function leerConfiguracionAuth(entorno: Record<string, string | undefined>): ConfiguracionAuth` (variables `ABASTO_AMBIENTE`, `BETTER_AUTH_URL`, `BETTER_AUTH_SECRET`, `BD_WEB_URL`, `API_URL`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`; los errores nombran la variable y nunca su valor: "Falta la variable de entorno BETTER_AUTH_SECRET", "La variable de entorno BETTER_AUTH_SECRET debe tener al menos 32 caracteres", "Las variables GOOGLE_CLIENT_ID y GOOGLE_CLIENT_SECRET van juntas: falta GOOGLE_CLIENT_SECRET", "La variable de entorno BETTER_AUTH_URL debe usar https en pruebas y producción").
    - `export function cookiesSeguras(ambiente: Ambiente): boolean` (verdadero en `pruebas` y `produccion`, decisión 14.9).
  - `apps/web/src/lib/auth/contrasena.ts`: `export const LARGO_MAX_CONTRASENA = 128`; `export function mensajeContrasena(): string` ("Tu contraseña debe tener al menos 10 caracteres y no puede ser tu correo.", con `contrasena_largo_min`); `export function problemaDeContrasena(contrasena: string, correo: string): string | null` (mensaje de 01 RF-PLAT-001.CA4 si es corta o igual al correo sin mayúsculas ni espacios; "Tu contraseña puede tener hasta 128 caracteres." si es larga; `null` si sirve).
  - `apps/web/src/lib/auth/rutas.ts`:
    - `export type RutaPermitida = { metodo: "GET" | "POST"; ruta: string; nombre: string; soloConGoogle: boolean }`.
    - `export const RUTAS_PERMITIDAS: readonly RutaPermitida[]`, exactamente: `POST /sign-up/email` (`signUpEmail`), `POST /sign-in/email` (`signInEmail`), `POST /sign-in/social` (`signInSocial`, solo con Google), `GET /callback/google` (`callbackOAuth`, solo con Google), `POST /sign-out` (`signOut`), `GET /get-session` (`getSession`), `GET /verify-email` (`verifyEmail`), `POST /send-verification-email` (`sendVerificationEmail`), `POST /request-password-reset` (`requestPasswordReset`), `GET /reset-password/:token` (`requestPasswordResetCallback`), `POST /reset-password` (`resetPassword`), `POST /change-password` (`changePassword`), `POST /organization/set-active` (`setActiveOrganization`), `GET /list-sessions` (`listSessions`), `POST /revoke-session` (`revokeSession`), `POST /revoke-other-sessions` (`revokeOtherSessions`), `POST /revoke-sessions` (`revokeSessions`), `GET /jwks` (`getJwks`): 18 rutas, 16 sin Google.
    - `export const RUTAS_SOLO_SERVIDOR = ["/token", "/verify-password"] as const` (decisión 14.1).
    - `export function rutaPermitida(metodo: string, ruta: string, opciones: { google: boolean }): RutaPermitida | null` (comparación exacta; `:token` acepta un segmento `^[A-Za-z0-9._-]+$`; nada de mayúsculas distintas, barras finales, barras dobles ni segmentos vacíos).
  - `apps/web/src/lib/auth/errores.ts`: `export type CodigoErrorAuth = "NO_ENCONTRADO" | "CREDENCIALES_INVALIDAS" | "CORREO_NO_VERIFICADO" | "DEMASIADAS_SOLICITUDES" | "SIN_PERMISO" | "VALIDACION" | "NO_AUTENTICADO" | "ERROR_INTERNO"`; `export const CODIGOS_AUTH: readonly CodigoErrorAuth[]`; `export const MENSAJES_AUTH: Record<CodigoErrorAuth, string>` ("No encontramos lo que buscas.", "El correo o la contraseña no son correctos.", "Antes de entrar, confirma tu correo con el enlace que te enviamos.", "Hiciste muchas solicitudes seguidas. Espera {n} segundos y vuelve a intentar.", "No pudimos procesar esta solicitud. Vuelve a abrir Abasto e inténtalo de nuevo.", "Revisa los datos marcados.", "Tu sesión terminó. Vuelve a entrar.", "Algo falló de nuestro lado. Código de referencia: {solicitud_id}."); `export type CampoInvalido = { campo: string; codigo: "REQUERIDO" | "FORMATO_INVALIDO" | "FUERA_DE_RANGO" | "VALOR_NO_PERMITIDO"; mensaje: string }`; `export function respuestaError(estado: number, codigo: CodigoErrorAuth, opciones: { solicitudId: string; mensaje?: string; detalle?: Record<string, unknown>; campos?: CampoInvalido[]; cabeceras?: HeadersInit }): Response`; `export async function traducirRespuestaAuth(respuesta: Response, solicitudId: string): Promise<Response>` (2xx y 3xx pasan intactas; 4xx y 5xx según la decisión 14.3).
  - `apps/web/src/lib/auth/tasa.ts`: `export const REGLAS_TASA_BETTER_AUTH = { "/sign-in/email": { window: 60, max: 5 }, "/sign-up/email": { window: 3600, max: 5 }, "/request-password-reset": { window: 3600, max: 3 } } as const` (la tabla de 06 RF-SEG-017 sin la fila de 2FA, C3); `export const VENTANA_CORREO_CUENTA_SEGUNDOS = 3600`; `export type ClaseCorreoCuenta = "correo-cuenta" | "correo-recuperacion"`; `export async function puedeEnviarCorreoCuenta(pool: Pool, clase: ClaseCorreoCuenta, correo: string, ahora?: Date): Promise<boolean>` (cuenta y dice si cabe; máximo `tasa_correo_cuenta_por_destinatario_hora` para `correo-cuenta` y 3 de la tabla de 06 para `correo-recuperacion`); `export function claveCorreoCuenta(clase: ClaseCorreoCuenta, correo: string): string` (`<clase>:<sha256 hex de lower(trim(correo))>`).
  - `apps/web/src/lib/auth/bloqueo.ts`: `export async function cuentaBloqueada(pool: Pool, authUserId: string): Promise<boolean>`; `export async function registrarIntentoFallido(pool: Pool, authUserId: string): Promise<{ intentos: number; bloqueadoHasta: Date | null; recienBloqueada: boolean }>` (un solo `INSERT … ON CONFLICT (auth_user_id) DO UPDATE … RETURNING`, decisión 14.8); `export async function limpiarIntentos(pool: Pool, authUserId: string): Promise<void>`.
  - `apps/web/src/lib/auth/servidor.ts` (`import "server-only"`):
    - `export type DependenciasAuth = { pool: Pool; correo: AdaptadorCorreoWeb }`.
    - `export const AUDIENCIA_API = "abasto-api"`.
    - `export type PayloadToken = { sid: string; emp: string | null; sa: boolean; reauth_en: number | null; jti: string }`; `export function payloadDelToken(usuario: { role?: string | null }, sesion: { id: string; activeOrganizationId?: string | null; reautenticado_en?: Date | null }): PayloadToken`.
    - `export function crearPoolAuth(config: ConfiguracionAuth): Pool` (`connectionString = config.bdWebUrl`, `options = "-c search_path=better_auth"`, `application_name = "abasto-web"`).
    - `export function crearAuth(config: ConfiguracionAuth, dependencias: DependenciasAuth)`: `betterAuth({...})` con `baseURL: config.urlWeb`, `secret: config.secreto`, `database: dependencias.pool`, `trustedOrigins: [config.urlWeb]`, `emailAndPassword` (`enabled`, `requireEmailVerification: true`, `minPasswordLength: CLAVES_AUTH.contrasena_largo_min`, `maxPasswordLength: LARGO_MAX_CONTRASENA`, `resetPasswordTokenExpiresIn: recuperacion_contrasena_vigencia_minutos × 60`, `revokeSessionsOnPasswordReset: true`, `sendResetPassword`), `emailVerification` (`sendOnSignUp: true`, `expiresIn: verificacion_correo_vigencia_horas × 3600`, `autoSignInAfterVerification: true`, `sendVerificationEmail`), `socialProviders` (solo `google` con `config.google`, decisión 14.13), `user.additionalFields` y `session.additionalFields` de `CAMPOS_ADICIONALES`, `session` (`expiresIn: sesion_vigencia_dias_corridos × 86400`, `updateAge: 86400`, `cookieCache: { enabled: false }`), `rateLimit` (`enabled: true`, `storage: "database"`, `customRules: REGLAS_TASA_BETTER_AUTH`), `advanced` (`useSecureCookies: cookiesSeguras(config.ambiente)`, `defaultCookieAttributes: { httpOnly: true, sameSite: "lax" }`, `crossSubDomainCookies: { enabled: false }`), `onAPIError: { errorURL: config.urlWeb + "/entrar" }`, `databaseHooks` (`user.create.before` de 14.15, `session.create.before` y `update.before` de D15 y 14.11, `account.create.before` y `update.before` de 14.13), `hooks.before` y `hooks.after` (14.8, 14.10, 14.22), y `plugins: [organization({ allowUserToCreateOrganization: false, disableOrganizationDeletion: true }), admin({ adminRoles: ["admin"], defaultRole: "user" }), jwt({ jwks: { keyPairConfig: { alg: "EdDSA", crv: "Ed25519" } }, jwt: { issuer: config.urlWeb, audience: AUDIENCIA_API, expirationTime: "<jwt_api_vigencia_minutos>m", definePayload: ({ user, session }) => payloadDelToken(user, session) }, disableSettingJwtHeader: true }), nextCookies()]`. Si `tsc` rechaza el nombre de una opción en la versión fijada, se busca en `node_modules/better-auth/dist/*.d.ts`, se usa el real y se anota en el commit.
    - `export type AuthAbasto = ReturnType<typeof crearAuth>`; `export function obtenerAuth(): { auth: AuthAbasto; config: ConfiguracionAuth; dependencias: DependenciasAuth }` (perezosa: lee `process.env` en la primera llamada, nunca al importar, para que `next build` no necesite base).
  - `apps/web/src/lib/auth/manejador.ts` (`import "server-only"`):
    - `export const RESPUESTA_REGISTRO = { estado: "revisa_tu_correo" } as const`.
    - `export function crearManejador(auth: AuthAbasto, config: ConfiguracionAuth, dependencias: DependenciasAuth): (peticion: Request) => Promise<Response>`: en orden, (1) `rutaPermitida` o 404 `NO_ENCONTRADO` sin llamar a Better Auth; (2) si no es `GET`, `Origin` igual a `config.urlWeb` o 403 `SIN_PERMISO` (14.18); (3) sin tocar la IP: Better Auth cuenta las peticiones sin IP en un cubo compartido (14.7); (4) en `/sign-up/email`, la validación y la rama de correo existente de 14.4 y 14.15; (5) `auth.handler(peticion)`; (6) `traducirRespuestaAuth`; (7) en `/sign-up/email` exitoso, el cuerpo `RESPUESTA_REGISTRO` sin cookie.
    - `export async function manejarAuth(peticion: Request): Promise<Response>` (con `obtenerAuth()`).
    - `export async function llamarAuth(ruta: string, opciones: { metodo?: "GET" | "POST"; cuerpo?: unknown; cabeceras: Headers }): Promise<Response>` (decisión 14.5: copia `cookie`, `x-forwarded-for` y `X-Abasto-Solicitud` de `cabeceras`, pone `Origin = config.urlWeb` y `Content-Type: application/json` si hay cuerpo).
    - `export function copiarCookies(respuesta: Response, destino: { set(nombre: string, valor: string, opciones: Record<string, unknown>): void }): void` (para que una acción de servidor pase las `Set-Cookie` a `cookies()` de Next.js).
  - `apps/web/src/app/api/auth/[...todo]/route.ts`: `export const GET = manejarAuth;` y lo mismo para `POST`, `PUT`, `PATCH`, `DELETE` y `OPTIONS` (un método no exportado daría 405 en Next.js; aquí todo lo que no está en la lista da 404); `export const dynamic = "force-dynamic"; export const runtime = "nodejs";`.
  - `apps/web/src/lib/auth/reautenticacion.ts`: `export type ResultadoReautenticacion = { ok: true; reautenticadoEn: Date } | { ok: false; motivo: "sin_sesion" | "contrasena_incorrecta" | "sin_contrasena" | "bloqueada" }`; `export async function reautenticarConCabeceras(auth: AuthAbasto, pool: Pool, cabeceras: Headers, contrasena: string): Promise<ResultadoReautenticacion>` (sesión con `auth.api.getSession`; cuenta bloqueada → `bloqueada`; sin fila `account` con `"providerId" = 'credential'` → `sin_contrasena` y la Tarea 17 ofrece volver a entrar con Google; `auth.api.verifyPassword({ body: { password }, headers })`; si falla, `registrarIntentoFallido` y `contrasena_incorrecta`; si pasa, `UPDATE better_auth.session SET reautenticado_en = now() WHERE id = $1 RETURNING reautenticado_en` y `limpiarIntentos`).
  - `apps/web/src/lib/auth/acciones.ts`: `"use server"; export async function reautenticar(contrasena: string): Promise<ResultadoReautenticacion>` (con `await headers()` de `next/headers` y `obtenerAuth()`).
  - `apps/web/src/lib/auth/sesion.ts` (`import "server-only"`): `export type SesionWeb = { authUserId: string; sesionId: string; correo: string; nombre: string; correoVerificado: boolean; empresaActivaId: string | null; esSuperAdmin: boolean }`; `export async function sesionActual(): Promise<SesionWeb | null>`.
  - `apps/web/src/lib/api.ts` (`import "server-only"`):
    - `export type ErrorApi = { codigo: string; mensaje: string; detalle?: Record<string, unknown>; campos?: Array<{ campo: string; codigo: string; mensaje: string }>; traza_id?: string }`.
    - `export type RespuestaApi<T> = { ok: true; estado: number; datos: T; cabeceras: Headers } | { ok: false; estado: number; error: ErrorApi; cabeceras: Headers }`.
    - `export type OpcionesLlamada = { metodo?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE"; cuerpo?: unknown; idempotencia?: string; revision?: number; solicitudId?: string }`.
    - `export function crearClienteApi(dependencias: { urlApi: string; obtenerToken: () => Promise<string | null>; fetch?: typeof fetch }): <T>(ruta: string, opciones?: OpcionesLlamada) => Promise<RespuestaApi<T>>` (la ruta debe empezar con `/api/v1/`, si no lanza `Error("La ruta de la API debe empezar con /api/v1/")`; sin token responde `{ ok: false, estado: 401, error: { codigo: "NO_AUTENTICADO", mensaje: "Tu sesión terminó. Vuelve a entrar." } }` sin llamar a la API; cabeceras `Authorization: Bearer <token>`, `Accept: application/json`, `X-Abasto-Solicitud`, `Idempotency-Key` e `If-Match: "<revision>"` (la forma de ETag de la Tarea 9) cuando se piden, y `Content-Type: application/json` con cuerpo; `cache: "no-store"`; nunca devuelve ni registra el token).
    - `export async function llamarApi<T>(ruta: string, opciones?: OpcionesLlamada): Promise<RespuestaApi<T>>` (`obtenerToken` = `auth.api.getToken({ headers: await headers() })`; la usan las Tareas 15 a 17).
  - `apps/web/src/lib/auth/pruebas/utiles.ts` (solo pruebas): `URL_WEB_DE_PRUEBA = "http://localhost:3000"`; `configDePrueba(cambios?: Partial<ConfiguracionAuth>): ConfiguracionAuth`; `type Instancia = { auth: AuthAbasto; manejar: (p: Request) => Promise<Response>; pool: Pool; buzon: string; config: ConfiguracionAuth }`; `instanciaDePrueba(cambios?: Partial<ConfiguracionAuth>): Promise<Instancia>` (pool con `inject("bdWebUrl")` y `crearBuzonArchivos` en una carpeta temporal nueva); `correoDePrueba(etiqueta: string): string` (`t14-<etiqueta>-<hex8>@abasto.test`); `ipDePrueba(): string` (una `198.51.100.x` distinta por llamada); `pedir(inst, ruta: string, opciones?: { metodo?: string; cuerpo?: unknown; cookie?: string; origen?: string | null; ip?: string }): Promise<Response>` (`Origin` de la web por defecto; `null` lo omite); `cookieDe(respuesta: Response): string` (`nombre=valor` de cada `Set-Cookie`); `registrarYVerificar(inst, correo: string, contrasena: string): Promise<string>` (registro por el manejador y verificación con el enlace del buzón; devuelve el `id` de `user`); `entrar(inst, correo: string, contrasena: string): Promise<{ respuesta: Response; cookie: string }>`; `huellaBetterAuth(pool: Pool): Promise<Record<string, string>>` (`md5` de las filas ordenadas de cada tabla de `better_auth`); `consulta<T>(pool: Pool, sql: string, parametros?: unknown[]): Promise<T[]>`; `superAdmin(authUserId: string): Promise<void>` (corre `uv run python -m infra.local.base_para_vitest super-admin`); `borrarCuentas(pool: Pool, prefijo: string): Promise<void>` (borra `user` con `email LIKE prefijo || '%'`).
  - `apps/web/src/lib/auth/pruebas/google_simulado.ts`: `CLAIMS_POR_DEFECTO = { sub: "1000000000001", email_verified: true, name: "Persona Google Prueba" }`; `TOKENS_SIMULADOS = { access_token: "token-de-acceso-simulado-t14", refresh_token: "token-de-refresco-simulado-t14" }`; `simularGoogle(claims: { email: string } & Partial<typeof CLAIMS_POR_DEFECTO>): { restaurar(): void; idToken: string }` (espía `globalThis.fetch` y responde `https://oauth2.googleapis.com/token`, `https://www.googleapis.com/oauth2/v3/certs` y `https://openidconnect.googleapis.com/v1/userinfo` con un `id_token` RS256 firmado con una clave generada por `node:crypto`; deja pasar todo lo demás).
  - Corrección de 06 RF-SEG-033.CA1 y 07 RF-BD-026.CA5 (Step 7), que la Tarea 18 lee para la tabla de diferidos.

- [ ] **Step 1: Escribir las pruebas que fallan**

`apps/web/src/lib/auth/configuracion_auth.test.ts`:

```ts
import { describe, expect, it } from "vitest";
import { cookiesSeguras, leerConfiguracionAuth } from "./configuracion_auth";

const BASE = {
  ABASTO_AMBIENTE: "local",
  BETTER_AUTH_URL: "http://localhost:3000",
  BETTER_AUTH_SECRET: "marca-de-posicion-de-prueba-0123456789abcdef",  // gitleaks:allow (valor sintético de prueba)
  BD_WEB_URL: "postgresql://abasto_auth:x@127.0.0.1:55432/abasto",
  API_URL: "http://127.0.0.1:8000",
};

describe("RF-SEG-009.CA1 · configuración de Better Auth desde el entorno", () => {
  it("RF-SEG-009.CA1 lee la configuración y deja Google apagado sin sus dos variables (D17)", () => {
    const config = leerConfiguracionAuth(BASE);
    expect(config).toEqual({
      ambiente: "local",
      urlWeb: "http://localhost:3000",
      secreto: BASE.BETTER_AUTH_SECRET,
      bdWebUrl: BASE.BD_WEB_URL,
      urlApi: "http://127.0.0.1:8000",
      google: null,
    });
    expect(leerConfiguracionAuth({ ...BASE, GOOGLE_CLIENT_ID: "id", GOOGLE_CLIENT_SECRET: "s" }).google).toEqual({
      clientId: "id",
      clientSecret: "s",
    });
  });

  it("RF-SEG-009.CA1 Google va con sus dos variables o con ninguna", () => {
    expect(() => leerConfiguracionAuth({ ...BASE, GOOGLE_CLIENT_ID: "id" })).toThrow(
      "Las variables GOOGLE_CLIENT_ID y GOOGLE_CLIENT_SECRET van juntas: falta GOOGLE_CLIENT_SECRET",
    );
  });

  it("RF-SEG-009.CA1 falta o es corto el secreto: el error nombra la variable y no su valor", () => {
    expect(() => leerConfiguracionAuth({ ...BASE, BETTER_AUTH_SECRET: "" })).toThrow("Falta la variable de entorno BETTER_AUTH_SECRET");
    const corto = "corto-de-31-caracteres-00000000";
    expect(() => leerConfiguracionAuth({ ...BASE, BETTER_AUTH_SECRET: corto })).toThrow(
      "La variable de entorno BETTER_AUTH_SECRET debe tener al menos 32 caracteres",
    );
    try {
      leerConfiguracionAuth({ ...BASE, BETTER_AUTH_SECRET: corto });
    } catch (error) {
      expect(String(error)).not.toContain(corto);
    }
    for (const nombre of ["BETTER_AUTH_URL", "BD_WEB_URL", "API_URL", "ABASTO_AMBIENTE"]) {
      expect(() => leerConfiguracionAuth({ ...BASE, [nombre]: undefined })).toThrow(`Falta la variable de entorno ${nombre}`);
    }
  });

  it("RF-SEG-010.CA2 en pruebas y producción la web es https y la cookie lleva Secure y __Secure-", () => {
    expect(() => leerConfiguracionAuth({ ...BASE, ABASTO_AMBIENTE: "pruebas" })).toThrow(
      "La variable de entorno BETTER_AUTH_URL debe usar https en pruebas y producción",
    );
    expect([cookiesSeguras("local"), cookiesSeguras("ci"), cookiesSeguras("pruebas"), cookiesSeguras("produccion")]).toEqual([
      false, false, true, true,
    ]);
  });
});
```

`apps/web/src/lib/auth/contrasena.test.ts`:

```ts
import { describe, expect, it } from "vitest";
import { LARGO_MAX_CONTRASENA, problemaDeContrasena } from "./contrasena";

const CORTA = "Tu contraseña debe tener al menos 10 caracteres y no puede ser tu correo.";

describe("RF-SEG-013.CA1 · reglas de la contraseña", () => {
  it("RF-SEG-013.CA1 entre 10 y 128 caracteres, sin reglas de composición", () => {
    expect(problemaDeContrasena("123456789", "ana@abasto.test")).toBe(CORTA);
    expect(problemaDeContrasena("1234567890", "ana@abasto.test")).toBeNull();
    expect(problemaDeContrasena("solo minusculas sin numeros", "ana@abasto.test")).toBeNull();
    expect(problemaDeContrasena("a".repeat(LARGO_MAX_CONTRASENA), "ana@abasto.test")).toBeNull();
    expect(problemaDeContrasena("a".repeat(LARGO_MAX_CONTRASENA + 1), "ana@abasto.test")).toBe(
      "Tu contraseña puede tener hasta 128 caracteres.",
    );
    expect(LARGO_MAX_CONTRASENA).toBe(128);
  });

  it("RF-SEG-013.CA1 no puede ser igual al correo, sin importar mayúsculas ni espacios", () => {
    expect(problemaDeContrasena("Ana.Prueba@Abasto.test", "ana.prueba@abasto.test")).toBe(CORTA);
    expect(problemaDeContrasena(" ana.prueba@abasto.test ", "ana.prueba@abasto.test")).toBe(CORTA);
    expect(problemaDeContrasena("ana.prueba@abasto.test1", "ana.prueba@abasto.test")).toBeNull();
  });
});
```

`apps/web/src/lib/auth/rutas.test.ts`:

```ts
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { RUTAS_PERMITIDAS, RUTAS_SOLO_SERVIDOR, rutaPermitida } from "./rutas";

const version = JSON.parse(readFileSync(new URL("../../../../../package-lock.json", import.meta.url), "utf8")).packages[
  "node_modules/better-auth"
].version as string;
const listado = readFileSync(new URL(`../../../pruebas/rutas_better_auth_${version}.txt`, import.meta.url), "utf8");
const DEL_LISTADO = listado
  .split("\n")
  .map((linea) => linea.split("\t"))
  .filter((celdas) => celdas.length === 3 && celdas[1].startsWith("/"))
  .map(([metodos, ruta, nombre]) => ({ metodos: metodos.split(","), ruta, nombre }));

describe("RF-SEG-033.CA1 · lista cerrada de rutas de Better Auth (sin two-factor, C3)", () => {
  it("RF-SEG-033.CA1 RF-BD-026.CA5 son exactamente estas 18 rutas", () => {
    expect(RUTAS_PERMITIDAS.map((r) => `${r.metodo} ${r.ruta}`)).toEqual([
      "POST /sign-up/email", "POST /sign-in/email", "POST /sign-in/social", "GET /callback/google", "POST /sign-out",
      "GET /get-session", "GET /verify-email", "POST /send-verification-email", "POST /request-password-reset",
      "GET /reset-password/:token", "POST /reset-password", "POST /change-password", "POST /organization/set-active",
      "GET /list-sessions", "POST /revoke-session", "POST /revoke-other-sessions", "POST /revoke-sessions", "GET /jwks",
    ]);
    expect(RUTAS_PERMITIDAS.filter((r) => r.soloConGoogle).map((r) => r.ruta)).toEqual(["/sign-in/social", "/callback/google"]);
  });

  it("RF-SEG-033.CA2 cada ruta permitida existe en la versión fijada con su método y su nombre", () => {
    for (const permitida of RUTAS_PERMITIDAS) {
      const ruta = permitida.ruta === "/callback/google" ? "/callback/:id" : permitida.ruta;
      const fila = DEL_LISTADO.find((f) => f.ruta === ruta);
      expect(fila, permitida.ruta).toBeDefined();
      expect(fila?.metodos).toContain(permitida.metodo);
      expect(fila?.nombre).toBe(permitida.nombre);
    }
    for (const ruta of RUTAS_SOLO_SERVIDOR) expect(DEL_LISTADO.some((f) => f.ruta === ruta), ruta).toBe(true);
  });

  it("RF-SEG-033.CA1 nada de admin, organizaciones salvo set-active, cuenta ni 2FA", () => {
    const prohibidas = /^\/(admin\/|two-factor\/|change-email|update-user|delete-user|verify-password|token$|link-social|unlink-account|update-session|get-access-token|refresh-token|account-info|list-accounts)/;
    for (const r of RUTAS_PERMITIDAS) expect(prohibidas.test(r.ruta), r.ruta).toBe(false);
    expect(RUTAS_PERMITIDAS.filter((r) => r.ruta.startsWith("/organization/")).map((r) => r.ruta)).toEqual(["/organization/set-active"]);
  });

  it("RF-SEG-033.CA1 la comparación es exacta", () => {
    const con = { google: true };
    expect(rutaPermitida("POST", "/sign-in/email", con)?.nombre).toBe("signInEmail");
    expect(rutaPermitida("GET", "/reset-password/abc_DEF-123", con)?.nombre).toBe("requestPasswordResetCallback");
    for (const [metodo, ruta] of [
      ["GET", "/sign-in/email"], ["PUT", "/sign-in/email"], ["POST", "/Sign-In/Email"], ["POST", "/sign-in/email/"],
      ["POST", "//sign-in/email"], ["GET", "/reset-password/"], ["GET", "/reset-password/a/b"], ["GET", "/callback/github"],
      ["GET", "/token"], ["POST", "/verify-password"], ["POST", "/two-factor/enable"], ["POST", "/organization/create"],
    ]) {
      expect(rutaPermitida(metodo, ruta, con), `${metodo} ${ruta}`).toBeNull();
    }
    expect(rutaPermitida("POST", "/sign-in/social", { google: false })).toBeNull();
    expect(rutaPermitida("GET", "/callback/google", { google: false })).toBeNull();
  });
});
```

`apps/web/src/lib/auth/servidor.test.ts`:

```ts
import { readFileSync } from "node:fs";
import { Pool } from "pg";
import { describe, expect, it } from "vitest";
import { CAMPOS_ADICIONALES } from "./campos";
import { CLAVES_AUTH } from "./claves_auth.generado";
import { auth as esquema } from "./esquema";
import { AUDIENCIA_API, crearAuth, payloadDelToken } from "./servidor";
import { REGLAS_TASA_BETTER_AUTH } from "./tasa";
import { configDePrueba } from "./pruebas/utiles";

const sinBase = () => new Pool({ connectionString: "postgresql://nadie@127.0.0.1:1/nada" }); // nunca se conecta en estas pruebas
const buzonNulo = { enviar: async () => ({ estado: "suprimido_en_pruebas" as const, id: null }) };
const instancia = (cambios = {}) => crearAuth(configDePrueba(cambios), { pool: sinBase(), correo: buzonNulo });

describe("RF-SEG-009.CA1 · opciones de Better Auth en el servidor de la web", () => {
  it("RF-SEG-009.CA1 organization, admin, jwt y next-cookies, sin twoFactor (C3), igual que esquema.ts", () => {
    const ids = instancia().options.plugins?.map((p) => p.id);
    expect(ids).toEqual(["organization", "admin", "jwt", "next-cookies"]);
    expect(esquema.options.plugins?.map((p) => p.id)).toEqual(ids?.slice(0, 3));
    expect(instancia().options.user?.additionalFields).toEqual(CAMPOS_ADICIONALES.user);
    expect(instancia().options.session?.additionalFields).toEqual(CAMPOS_ADICIONALES.session);
  });

  it("RF-SEG-009.CA1 Google solo con sus variables (D17), sin token de refresco", () => {
    expect(instancia().options.socialProviders ?? {}).toEqual({});
    const google = instancia({ google: { clientId: "id", clientSecret: "s" } }).options.socialProviders?.google;
    expect(google?.clientId).toBe("id");
    expect(google?.accessType).toBe("online");
    expect(google?.scope).toEqual(["openid", "email", "profile"]);
  });

  it("RF-SEG-010.CA1 RF-SEG-010.CA3 sesión de 7 días renovada a diario y sin caché en cookie", () => {
    const sesion = instancia().options.session;
    expect(sesion?.expiresIn).toBe(CLAVES_AUTH.sesion_vigencia_dias_corridos * 86400);
    expect(sesion?.expiresIn).toBe(604800);
    expect(sesion?.updateAge).toBe(86400);
    expect(sesion?.cookieCache?.enabled).toBe(false);
  });

  it("RF-SEG-010.CA2 cookie HttpOnly, SameSite=Lax, sin Domain y con __Secure- fuera de local", () => {
    const local = instancia().options.advanced;
    expect(local?.useSecureCookies).toBe(false);
    expect(local?.defaultCookieAttributes).toEqual({ httpOnly: true, sameSite: "lax" });
    expect(local?.crossSubDomainCookies?.enabled).toBe(false);
    expect(instancia({ ambiente: "pruebas", urlWeb: "https://pruebas.abasto.test" }).options.advanced?.useSecureCookies).toBe(true);
  });

  it("RF-SEG-013.CA2 RF-SEG-013.CA5 verificación obligatoria por 24 h y enlace de restablecimiento de 1 h", () => {
    const o = instancia().options;
    expect(o.emailAndPassword?.requireEmailVerification).toBe(true);
    expect(o.emailAndPassword?.minPasswordLength).toBe(10);
    expect(o.emailAndPassword?.maxPasswordLength).toBe(128);
    expect(o.emailAndPassword?.resetPasswordTokenExpiresIn).toBe(3600);
    expect(o.emailAndPassword?.revokeSessionsOnPasswordReset).toBe(true);
    expect(o.emailVerification?.expiresIn).toBe(86400);
  });

  it("RF-SEG-017.CA1 límite de tasa en la base con las reglas de la tabla de 06 (sin 2FA, C3)", () => {
    const tasa = instancia().options.rateLimit;
    expect(tasa?.enabled).toBe(true);
    expect(tasa?.storage).toBe("database");
    expect(tasa?.customRules).toEqual(REGLAS_TASA_BETTER_AUTH);
    const tabla = readFileSync(new URL("../../../../../docs/requerimientos/06-arquitectura-seguridad-y-rnf.md", import.meta.url), "utf8");
    expect(tabla).toContain("| Inicio de sesión con correo | 5 por minuto | IP | (regla de Better Auth) |");
    expect(tabla).toContain("| Registro con correo (`/sign-up/email`) | 5 por hora | IP | (regla de Better Auth) |");
    expect(tabla).toContain("| Restablecer contraseña | 3 por hora | Correo e IP | (regla de Better Auth) |");
    expect(REGLAS_TASA_BETTER_AUTH).toEqual({
      "/sign-in/email": { window: 60, max: 5 },
      "/sign-up/email": { window: 3600, max: 5 },
      "/request-password-reset": { window: 3600, max: 3 },
    });
  });

  it("RF-SEG-018.CA2 el único origen confiable es el de la web", () => {
    expect(instancia().options.trustedOrigins).toEqual(["http://localhost:3000"]);
  });

  it("RF-ARQ-005.CA1 el token lleva sid, emp, sa, reauth_en y jti, y nada de correo, nombre ni rol", () => {
    const reautenticado = new Date("2026-11-02T13:05:00.000Z");
    const payload = payloadDelToken({ role: "admin" }, { id: "s1", activeOrganizationId: "e1", reautenticado_en: reautenticado });
    expect(Object.keys(payload).sort()).toEqual(["emp", "jti", "reauth_en", "sa", "sid"]);
    expect(payload).toMatchObject({ sid: "s1", emp: "e1", sa: true, reauth_en: 1793624700 });
    expect(payload.jti).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
    expect(payloadDelToken({ role: "user" }, { id: "s2" })).toMatchObject({ emp: null, sa: false, reauth_en: null });
    expect(AUDIENCIA_API).toBe("abasto-api");
  });
});
```

`apps/web/src/lib/auth/estatico.test.ts`:

```ts
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { describe, expect, it } from "vitest";

const SRC = new URL("../../", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1");
function archivos(carpeta: string): string[] {
  return readdirSync(carpeta).flatMap((n) => {
    const ruta = join(carpeta, n);
    return statSync(ruta).isDirectory() ? archivos(ruta) : /\.(ts|tsx)$/.test(n) ? [ruta] : [];
  });
}
const FUENTES = archivos(SRC).filter((r) => !/\.test(-d)?\.tsx?$/.test(r) && !r.includes(`${join("lib", "auth", "pruebas")}`));
const rel = (r: string) => relative(SRC, r).replaceAll("\\", "/");

describe("RF-ARQ-005.CA2 · el token para la API solo vive en el servidor", () => {
  it("RF-ARQ-005.CA2 api.ts, servidor.ts, manejador.ts y sesion.ts empiezan con import \"server-only\"", () => {
    for (const r of ["lib/api.ts", "lib/auth/servidor.ts", "lib/auth/manejador.ts", "lib/auth/sesion.ts"]) {
      expect(readFileSync(join(SRC, r), "utf8").split("\n").find((l) => l.startsWith("import")), r).toBe('import "server-only";');
    }
    expect(readFileSync(join(SRC, "lib/auth/acciones.ts"), "utf8").startsWith('"use server";')).toBe(true);
  });

  it("RF-ARQ-005.CA2 ningún componente de cliente importa la autenticación ni la API", () => {
    const deCliente = FUENTES.filter((r) => /^\s*["']use client["']/.test(readFileSync(r, "utf8")));
    const hallazgos = deCliente.filter((r) => /from\s+["'][^"']*(lib\/api|lib\/auth\/(servidor|manejador|sesion|reautenticacion))["']/.test(readFileSync(r, "utf8")));
    expect(hallazgos.map(rel)).toEqual([]);
  });

  it("RF-SEG-017.CA1 las rutas con tasa solo se llaman por llamarAuth (decisión 14.5)", () => {
    const directo = /auth\.api\.(signUpEmail|signInEmail|requestPasswordReset|sendVerificationEmail|resetPassword|changePassword)\b/;
    expect(FUENTES.filter((r) => !rel(r).startsWith("lib/auth/") && directo.test(readFileSync(r, "utf8"))).map(rel)).toEqual([]);
  });

  it("RF-SEG-009.CA1 Better Auth se configura solo en servidor.ts", () => {
    expect(FUENTES.filter((r) => /\bbetterAuth\(/.test(readFileSync(r, "utf8"))).map(rel).sort()).toEqual([
      "lib/auth/esquema.ts", "lib/auth/servidor.ts",
    ]);
    expect(FUENTES.filter((r) => /from\s+["'][^"']*lib\/auth\/esquema["']/.test(readFileSync(r, "utf8"))).map(rel)).toEqual([]);
  });
});
```

`apps/web/src/lib/api.test.ts`:

```ts
import { describe, expect, it, vi } from "vitest";
import { crearClienteApi } from "./api";

const TOKEN = "eyJhbGciOiJFZERTQSJ9.e30.firma-de-prueba";  // gitleaks:allow (valor sintético de prueba)
function falsoFetch(estado: number, cuerpo: unknown) {
  return vi.fn(async () => new Response(JSON.stringify(cuerpo), { status: estado, headers: { "Content-Type": "application/json" } }));
}

describe("RF-ARQ-005.CA2 · la web llama a la API desde su servidor con el token", () => {
  it("RF-ARQ-005.CA2 envía el token, la solicitud, la idempotencia y la revisión, y no devuelve el token", async () => {
    const fetch = falsoFetch(200, { id: "x" });
    const llamar = crearClienteApi({ urlApi: "http://127.0.0.1:8000", obtenerToken: async () => TOKEN, fetch });
    const r = await llamar<{ id: string }>("/api/v1/empresa", {
      metodo: "PATCH", cuerpo: { nombre: "Ferretería Prueba Uno SpA" }, idempotencia: "0b0c3a52-6d8e-4c35-9a1f-2f3e4d5c6b7a", revision: 4, solicitudId: "sol-1",
    });
    expect(r).toMatchObject({ ok: true, estado: 200, datos: { id: "x" } });
    expect(JSON.stringify(r)).not.toContain(TOKEN);
    const [url, init] = fetch.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("http://127.0.0.1:8000/api/v1/empresa");
    const cab = new Headers(init.headers);
    expect(cab.get("Authorization")).toBe(`Bearer ${TOKEN}`);
    expect(cab.get("X-Abasto-Solicitud")).toBe("sol-1");
    expect(cab.get("Idempotency-Key")).toBe("0b0c3a52-6d8e-4c35-9a1f-2f3e4d5c6b7a");
    expect(cab.get("If-Match")).toBe('"4"');
    expect(cab.get("Content-Type")).toBe("application/json");
    expect(init.cache).toBe("no-store");
  });

  it("RF-ARQ-005.CA2 sin sesión no llama a la API y responde NO_AUTENTICADO", async () => {
    const fetch = falsoFetch(200, {});
    const r = await crearClienteApi({ urlApi: "http://127.0.0.1:8000", obtenerToken: async () => null, fetch })("/api/v1/sesion");
    expect(r).toMatchObject({ ok: false, estado: 401, error: { codigo: "NO_AUTENTICADO", mensaje: "Tu sesión terminó. Vuelve a entrar." } });
    expect(fetch).not.toHaveBeenCalled();
  });

  it("RF-ARQ-005.CA2 devuelve el error de la API con su formato y solo llama a /api/v1/", async () => {
    const error = { codigo: "SIN_PERMISO", mensaje: "No tienes permiso.", detalle: { accion: "empresa.editar" }, traza_id: "t" };
    const llamar = crearClienteApi({ urlApi: "http://127.0.0.1:8000", obtenerToken: async () => TOKEN, fetch: falsoFetch(403, { error }) });
    expect(await llamar("/api/v1/empresa")).toMatchObject({ ok: false, estado: 403, error });
    await expect(llamar("https://otro.test/api/v1/x")).rejects.toThrow("La ruta de la API debe empezar con /api/v1/");
  });
});
```

`apps/web/src/lib/auth/rutas.bd.test.ts`:

```ts
import { readFileSync } from "node:fs";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { RUTAS_PERMITIDAS } from "./rutas";
import { borrarCuentas, correoDePrueba, entrar, huellaBetterAuth, instanciaDePrueba, pedir, registrarYVerificar, type Instancia } from "./pruebas/utiles";

let inst: Instancia;
let cookie: string;
const PREFIJO = "t14-rutas-";

beforeAll(async () => {
  inst = await instanciaDePrueba({ google: { clientId: "id-simulado", clientSecret: "secreto-simulado" } });
  const correo = correoDePrueba("rutas");
  await registrarYVerificar(inst, correo, "contrasena-de-prueba-01");
  cookie = (await entrar(inst, correo, "contrasena-de-prueba-01")).cookie;
});
afterAll(async () => {
  await borrarCuentas(inst.pool, PREFIJO);
  await inst.pool.end();
});

function rutasRegistradas(): Array<{ metodo: string; ruta: string }> {
  const desdeApi = Object.values(inst.auth.api as Record<string, { path?: string; options?: { method?: string | string[] } }>)
    .filter((e) => e.path)
    .flatMap((e) => [e.options?.method ?? "GET"].flat().map((metodo) => ({ metodo, ruta: e.path as string })));
  const version = JSON.parse(readFileSync(new URL("../../../../../package-lock.json", import.meta.url), "utf8")).packages["node_modules/better-auth"].version;
  const desdeListado = readFileSync(new URL(`../../../pruebas/rutas_better_auth_${version}.txt`, import.meta.url), "utf8")
    .split("\n").map((l) => l.split("\t")).filter((c) => c.length === 3 && c[1].startsWith("/"))
    .flatMap(([metodos, ruta]) => metodos.split(",").map((metodo) => ({ metodo, ruta })));
  return [...desdeApi, ...desdeListado];
}
const concreta = (ruta: string) => ruta.replace(":id", "github").replace(":token", "x");
const permitida = (metodo: string, ruta: string) =>
  RUTAS_PERMITIDAS.some((r) => r.metodo === metodo && concreta(r.ruta) === concreta(ruta) && ruta !== "/callback/:id");

describe("RF-SEG-033.CA1 · lo que no está en la lista responde 404 sin cambiar filas", () => {
  it("RF-SEG-033.CA1 RF-SEG-033.CA2 RF-BD-026.CA5 test_rutas_fuera_de_la_lista_responden_404", async () => {
    const extra = ["/admin/ban-user", "/admin/impersonate-user", "/admin/set-role", "/organization/create", "/organization/invite-member",
      "/organization/accept-invitation", "/update-user", "/change-email", "/delete-user", "/verify-password", "/two-factor/enable",
      "/token", "/error", "/ok", "/Sign-In/Email", "/sign-in/email/", "//sign-in/email", "/sign-in/%65mail"];
    const casos = [...rutasRegistradas().filter((r) => !permitida(r.metodo, r.ruta)), ...extra.flatMap((ruta) => ["GET", "POST"].map((metodo) => ({ metodo, ruta })))];
    for (const ruta of ["/sign-in/email", "/jwks", "/get-session"]) for (const metodo of ["PUT", "PATCH", "DELETE"]) casos.push({ metodo, ruta });
    expect(casos.length).toBeGreaterThan(60);
    const antes = await huellaBetterAuth(inst.pool);
    for (const { metodo, ruta } of casos) {
      const r = await pedir(inst, concreta(ruta), { metodo, cookie, cuerpo: metodo === "GET" ? undefined : { userId: "x", role: "admin", name: "Otra", email: "otra@abasto.test" } });
      expect(r.status, `${metodo} ${ruta}`).toBe(404);
      expect((await r.json()).error.codigo, `${metodo} ${ruta}`).toBe("NO_ENCONTRADO");
    }
    expect(await huellaBetterAuth(inst.pool)).toEqual(antes);
  });

  it("RF-SEG-033.CA1 las rutas de la lista llegan a Better Auth", async () => {
    expect((await pedir(inst, "/jwks")).status).toBe(200);
    expect((await pedir(inst, "/get-session", { cookie })).status).toBe(200);
    expect((await pedir(inst, "/list-sessions", { cookie })).status).toBe(200);
    expect((await pedir(inst, "/sign-in/email", { metodo: "POST", cuerpo: {} })).status).not.toBe(404);
  });

  it("RF-SEG-018.CA2 una escritura con otro Origin o sin Origin responde 403 sin cambiar filas", async () => {
    const antes = await huellaBetterAuth(inst.pool);
    for (const origen of ["https://otro.test", "http://localhost:3001", null]) {
      const r = await pedir(inst, "/sign-out", { metodo: "POST", cookie, origen });
      expect(r.status).toBe(403);
      expect((await r.json()).error).toMatchObject({ codigo: "SIN_PERMISO", detalle: { accion: "origen_no_permitido" } });
    }
    expect(await huellaBetterAuth(inst.pool)).toEqual(antes);
    expect((await pedir(inst, "/get-session", { cookie, origen: "https://otro.test" })).status).toBe(200); // GET no escribe
  });
});
```

`apps/web/src/lib/auth/cuenta.bd.test.ts`:

```ts
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { leerBuzon } from "../correo";
import { RESPUESTA_REGISTRO } from "./manejador";
import { borrarCuentas, consulta, cookieDe, correoDePrueba, entrar, instanciaDePrueba, ipDePrueba, pedir, registrarYVerificar, type Instancia } from "./pruebas/utiles";

let inst: Instancia;
const CLAVE = "contrasena-de-prueba-01";
const PREFIJO = "t14-cuenta-";
beforeAll(async () => { inst = await instanciaDePrueba(); });
afterAll(async () => { await borrarCuentas(inst.pool, PREFIJO); await inst.pool.end(); });

const registrar = (correo: string, password = CLAVE, extra: Record<string, unknown> = { acepta_terminos: true }) =>
  pedir(inst, "/sign-up/email", { metodo: "POST", ip: ipDePrueba(), cuerpo: { name: "Ana Prueba", email: correo, password, ...extra } });
const usuarios = async (correo: string) => consulta<{ id: string }>(inst.pool, 'SELECT id FROM "user" WHERE email = $1', [correo]);

describe("RF-SEG-013 · registro, verificación, bloqueo y restablecimiento", () => {
  it("RF-SEG-013.CA2 el registro exige verificar el correo con un enlace de 24 h antes de entrar", async () => {
    const correo = correoDePrueba("cuenta-verifica");
    const r = await registrar(correo);
    expect(r.status).toBe(200);
    expect(await r.json()).toEqual(RESPUESTA_REGISTRO);
    expect(r.headers.get("set-cookie")).toBeNull();
    const fila = (await consulta<{ emailVerified: boolean; terminos_version: string }>(inst.pool, 'SELECT "emailVerified", terminos_version FROM "user" WHERE email = $1', [correo]))[0];
    expect(fila).toEqual({ emailVerified: false, terminos_version: "1" });
    const entrada = await entrar(inst, correo, CLAVE);
    expect(entrada.respuesta.status).toBe(403);
    expect((await entrada.respuesta.json()).error.codigo).toBe("CORREO_NO_VERIFICADO");
    const [enlace] = (await leerBuzon(inst.buzon)).filter((c) => c.destinatario === correo && c.tipo === "verificacion_correo")[0].enlaces;
    const token = new URL(enlace).searchParams.get("token") as string;
    const datos = JSON.parse(Buffer.from(token.split(".")[1], "base64url").toString("utf8"));
    expect(datos.exp - datos.iat).toBe(86400);
    expect((await pedir(inst, new URL(enlace).pathname + new URL(enlace).search)).status).toBe(302);
    expect((await entrar(inst, correo, CLAVE)).respuesta.status).toBe(200);
  });

  it("RF-SEG-013.CA4 test_registro_con_correo_existente_no_revela_la_cuenta", async () => {
    const correo = correoDePrueba("cuenta-existe");
    const nueva = await registrar(correo);
    const repetida = await registrar(` ${correo.toUpperCase()} `);
    expect([repetida.status, await repetida.text()]).toEqual([nueva.status, JSON.stringify(RESPUESTA_REGISTRO)]);
    expect([...repetida.headers.keys()].filter((k) => k !== "date").sort()).toEqual([...nueva.headers.keys()].filter((k) => k !== "date").sort());
    expect(await usuarios(correo)).toHaveLength(1);
    const aviso = (await leerBuzon(inst.buzon)).filter((c) => c.destinatario === correo && c.tipo === "ya_tienes_cuenta");
    expect(aviso).toHaveLength(1);
    expect(aviso[0].asunto).toBe("Ya tienes una cuenta en Abasto");
    expect(aviso[0].enlaces).toEqual(["http://localhost:3000/entrar", "http://localhost:3000/recuperar-contrasena"]);
  });

  it("RF-SEG-013.CA1 la contraseña corta, larga o igual al correo no crea la cuenta y no distingue si existe", async () => {
    const correo = correoDePrueba("cuenta-clave");
    for (const password of ["123456789", correo, "a".repeat(129)]) {
      const r = await registrar(correo, password);
      expect(r.status).toBe(422);
      expect((await r.json()).error.campos[0].campo).toBe("password");
    }
    expect(await usuarios(correo)).toHaveLength(0);
    const sinTerminos = await registrar(correo, CLAVE, {});
    expect(sinTerminos.status).toBe(422);
    expect((await sinTerminos.json()).error.campos[0]).toMatchObject({
      campo: "acepta_terminos", mensaje: "Para crear tu cuenta tienes que aceptar los Términos y la Política de privacidad.",
    });
  });

  it("RF-SEG-013.CA3 RF-SEG-013.CA4 diez contraseñas erradas bloquean 15 minutos con el mismo mensaje y un correo", async () => {
    const correo = correoDePrueba("cuenta-bloqueo");
    const id = await registrarYVerificar(inst, correo, CLAVE);
    const errada = { codigo: "CREDENCIALES_INVALIDAS", mensaje: "El correo o la contraseña no son correctos." };
    for (let i = 1; i <= 10; i++) {
      const r = await entrar(inst, correo, `equivocada-${i}-000`);
      expect(r.respuesta.status).toBe(401);
      expect((await r.respuesta.json()).error).toMatchObject(errada);
    }
    const [fila] = await consulta<{ intentos: number; minutos: number }>(inst.pool,
      "SELECT intentos, extract(epoch FROM bloqueado_hasta - now()) / 60 AS minutos FROM bloqueo_ingreso WHERE auth_user_id = $1", [id]);
    expect(fila.intentos).toBe(10);
    expect(fila.minutos).toBeGreaterThan(14.9);
    expect(fila.minutos).toBeLessThanOrEqual(15);
    const correcta = await entrar(inst, correo, CLAVE);
    expect(correcta.respuesta.status).toBe(401);
    expect((await correcta.respuesta.json()).error).toMatchObject(errada);
    const inexistente = await entrar(inst, correoDePrueba("cuenta-no-existe"), CLAVE);
    expect((await inexistente.respuesta.json()).error).toMatchObject(errada);
    const avisos = (await leerBuzon(inst.buzon)).filter((c) => c.destinatario === correo && c.tipo === "bloqueo_ingreso");
    expect(avisos).toHaveLength(1);
    expect(avisos[0].asunto).toBe("Bloqueamos por 15 minutos la entrada a tu cuenta de Abasto");
    await consulta(inst.pool, "UPDATE bloqueo_ingreso SET bloqueado_hasta = now() - interval '1 second' WHERE auth_user_id = $1", [id]);
    expect((await entrar(inst, correo, CLAVE)).respuesta.status).toBe(200);
    expect(await consulta(inst.pool, "SELECT 1 FROM bloqueo_ingreso WHERE auth_user_id = $1", [id])).toHaveLength(0);
  });

  it("RF-SEG-013.CA3 un correo sin cuenta no crea filas de bloqueo", async () => {
    const correo = correoDePrueba("cuenta-fantasma");
    for (let i = 0; i < 10; i++) await entrar(inst, correo, `equivocada-${i}-000`);
    expect(await consulta(inst.pool, "SELECT count(*)::int AS n FROM bloqueo_ingreso b JOIN \"user\" u ON u.id = b.auth_user_id WHERE u.email = $1", [correo])).toEqual([{ n: 0 }]);
  });

  it("RF-SEG-013.CA5 RF-SEG-010.CA4 el enlace de restablecimiento dura 1 h, sirve una vez y cierra todas las sesiones", async () => {
    const correo = correoDePrueba("cuenta-recupera");
    await registrarYVerificar(inst, correo, CLAVE);
    const vieja = (await entrar(inst, correo, CLAVE)).cookie;
    const pedido = await pedir(inst, "/request-password-reset", { metodo: "POST", ip: ipDePrueba(), cuerpo: { email: correo, redirectTo: "/recuperar-contrasena/nueva" } });
    const fantasma = await pedir(inst, "/request-password-reset", { metodo: "POST", ip: ipDePrueba(), cuerpo: { email: correoDePrueba("cuenta-no-hay"), redirectTo: "/recuperar-contrasena/nueva" } });
    expect([fantasma.status, await fantasma.text()]).toEqual([pedido.status, await pedido.text()]);
    const enlace = (await leerBuzon(inst.buzon)).filter((c) => c.destinatario === correo && c.tipo === "recuperacion_contrasena")[0].enlaces[0];
    const token = new URL(enlace).pathname.split("/").at(-1) as string;
    const [vence] = await consulta<{ minutos: number }>(inst.pool, "SELECT extract(epoch FROM \"expiresAt\" - now()) / 60 AS minutos FROM verification WHERE identifier = $1", [`reset-password:${token}`]);
    expect(vence.minutos).toBeGreaterThan(59.9);
    expect(vence.minutos).toBeLessThanOrEqual(60);
    expect((await pedir(inst, "/reset-password", { metodo: "POST", cuerpo: { token, newPassword: correo } })).status).toBe(422);
    expect((await pedir(inst, "/reset-password", { metodo: "POST", cuerpo: { token, newPassword: "contrasena-nueva-0002" } })).status).toBe(200);  // gitleaks:allow (valor sintético de prueba)
    expect(await (await pedir(inst, "/get-session", { cookie: vieja })).json()).toBeNull();
    expect((await pedir(inst, "/reset-password", { metodo: "POST", cuerpo: { token, newPassword: "contrasena-nueva-0003" } })).status).toBe(422);  // gitleaks:allow (valor sintético de prueba)
  });

  it("RF-SEG-010.CA4 cambiar la contraseña cierra las otras sesiones aunque el cuerpo diga que no", async () => {
    const correo = correoDePrueba("cuenta-cambia");
    await registrarYVerificar(inst, correo, CLAVE);
    const a = (await entrar(inst, correo, CLAVE)).cookie;
    const b = (await entrar(inst, correo, CLAVE)).cookie;
    const igualAlCorreo = await pedir(inst, "/change-password", { metodo: "POST", cookie: a, cuerpo: { currentPassword: CLAVE, newPassword: correo } });
    expect(igualAlCorreo.status).toBe(422);
    const r = await pedir(inst, "/change-password", { metodo: "POST", cookie: a, cuerpo: { currentPassword: CLAVE, newPassword: "contrasena-nueva-0002", revokeOtherSessions: false } });  // gitleaks:allow (valor sintético de prueba)
    expect(r.status).toBe(200);
    const nueva = cookieDe(r) || a;
    expect(await (await pedir(inst, "/get-session", { cookie: b })).json()).toBeNull();
    expect(await (await pedir(inst, "/get-session", { cookie: nueva })).json()).not.toBeNull();
  });

  it("RF-SEG-013.CA6 la contraseña se guarda solo como hash scrypt y no aparece en el buzón", async () => {
    const correo = correoDePrueba("cuenta-hash");
    await registrarYVerificar(inst, correo, CLAVE);
    const [fila] = await consulta<{ password: string }>(inst.pool,
      "SELECT a.password FROM account a JOIN \"user\" u ON u.id = a.\"userId\" WHERE u.email = $1 AND a.\"providerId\" = 'credential'", [correo]);
    expect(fila.password).toMatch(/^[0-9a-f]+:[0-9a-f]+$/);
    expect(fila.password).not.toContain(CLAVE);
    expect(JSON.stringify(await leerBuzon(inst.buzon))).not.toContain(CLAVE);
  });
});
```

`apps/web/src/lib/auth/sesion.bd.test.ts`:

```ts
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { reautenticarConCabeceras } from "./reautenticacion";
import { borrarCuentas, consulta, correoDePrueba, entrar, instanciaDePrueba, pedir, registrarYVerificar, superAdmin, type Instancia } from "./pruebas/utiles";

let inst: Instancia;
const CLAVE = "contrasena-de-prueba-01";
const PREFIJO = "t14-sesion-";
beforeAll(async () => { inst = await instanciaDePrueba(); });
afterAll(async () => { await borrarCuentas(inst.pool, PREFIJO); await inst.pool.end(); });

const sesionDe = async (cookie: string) =>
  (await consulta<{ id: string; horas: number; reauth: number }>(inst.pool,
    `SELECT s.id, extract(epoch FROM s."expiresAt" - s."createdAt") / 3600 AS horas, extract(epoch FROM now() - s.reautenticado_en) AS reauth
       FROM session s WHERE s.token = $1`, [decodeURIComponent(cookie.split("=")[1]).split(".")[0]]))[0];

describe("RF-SEG-010 · sesiones y cookies", () => {
  it("RF-SEG-010.CA1 dura 7 días y se renueva una vez al día con el uso", async () => {
    const correo = correoDePrueba("sesion-normal");
    await registrarYVerificar(inst, correo, CLAVE);
    const { cookie } = await entrar(inst, correo, CLAVE);
    const s = await sesionDe(cookie);
    expect(s.horas).toBeCloseTo(168, 2);
    await consulta(inst.pool, "UPDATE session SET \"expiresAt\" = now() + interval '6 days 12 hours' WHERE id = $1", [s.id]);
    await pedir(inst, "/get-session", { cookie });
    const [sin] = await consulta<{ dias: number }>(inst.pool, "SELECT extract(epoch FROM \"expiresAt\" - now()) / 86400 AS dias FROM session WHERE id = $1", [s.id]);
    expect(sin.dias).toBeCloseTo(6.5, 2); // menos de un día de uso: no se renueva
    await consulta(inst.pool, "UPDATE session SET \"expiresAt\" = now() + interval '5 days' WHERE id = $1", [s.id]);
    await pedir(inst, "/get-session", { cookie });
    const [con] = await consulta<{ dias: number }>(inst.pool, "SELECT extract(epoch FROM \"expiresAt\" - now()) / 86400 AS dias FROM session WHERE id = $1", [s.id]);
    expect(con.dias).toBeCloseTo(7, 2);
  });

  it("RF-SEG-010.CA1 test_super_admin_dura_12_horas_sin_renovar", async () => {
    const correo = correoDePrueba("sesion-super");
    const id = await registrarYVerificar(inst, correo, CLAVE);
    await superAdmin(id);
    const { cookie } = await entrar(inst, correo, CLAVE);
    const s = await sesionDe(cookie);
    expect(s.horas).toBeCloseTo(12, 2);
    await pedir(inst, "/get-session", { cookie });
    await pedir(inst, "/get-session", { cookie });
    expect((await sesionDe(cookie)).horas).toBeCloseTo(12, 2);
  });

  it("RF-SEG-010.CA2 la cookie es HttpOnly, SameSite=Lax y sin Domain; en pruebas lleva Secure y __Secure-", async () => {
    const correo = correoDePrueba("sesion-cookie");
    await registrarYVerificar(inst, correo, CLAVE);
    const local = (await entrar(inst, correo, CLAVE)).respuesta.headers.getSetCookie().find((c) => c.includes("session_token")) as string;
    expect(local).toMatch(/^better-auth\.session_token=/);
    expect(local).toMatch(/HttpOnly/i);
    expect(local).toMatch(/SameSite=Lax/i);
    expect(local).not.toMatch(/Domain=/i);
    expect(local).not.toMatch(/session_data/);
    const enPruebas = await instanciaDePrueba({ ambiente: "pruebas", urlWeb: "https://pruebas.abasto.test" });
    const r = await enPruebas.manejar(new Request("https://pruebas.abasto.test/api/auth/sign-in/email", {
      method: "POST", headers: { Origin: "https://pruebas.abasto.test", "Content-Type": "application/json", "x-forwarded-for": "198.51.100.250" },
      body: JSON.stringify({ email: correo, password: CLAVE }),
    }));
    const segura = r.headers.getSetCookie().find((c) => c.includes("session_token")) as string;
    expect(segura).toMatch(/^__Secure-better-auth\.session_token=/);
    expect(segura).toMatch(/; Secure/i);
    await enPruebas.pool.end();
  });

  it("RF-SEG-010.CA3 una sesión cerrada o borrada deja de valer en la petición siguiente", async () => {
    const correo = correoDePrueba("sesion-revocada");
    await registrarYVerificar(inst, correo, CLAVE);
    const a = (await entrar(inst, correo, CLAVE)).cookie;
    expect(await (await pedir(inst, "/get-session", { cookie: a })).json()).not.toBeNull();
    expect((await pedir(inst, "/sign-out", { metodo: "POST", cookie: a, cuerpo: {} })).status).toBe(200);
    expect(await (await pedir(inst, "/get-session", { cookie: a })).json()).toBeNull();
    await expect(inst.auth.api.getToken({ headers: new Headers({ cookie: a }) })).rejects.toThrow();
    const b = (await entrar(inst, correo, CLAVE)).cookie;
    await consulta(inst.pool, "DELETE FROM session WHERE id = $1", [(await sesionDe(b)).id]); // como app.revocar_sesiones_usuario
    expect(await (await pedir(inst, "/get-session", { cookie: b })).json()).toBeNull();
  });
});

describe("RF-ARQ-005.CA1 · reautenticación con la contraseña (D15)", () => {
  it("RF-ARQ-005.CA1 test_reautenticar_con_contrasena_fija_reauth_en", async () => {
    const correo = correoDePrueba("sesion-reauth");
    const id = await registrarYVerificar(inst, correo, CLAVE);
    const { cookie } = await entrar(inst, correo, CLAVE);
    expect((await sesionDe(cookie)).reauth).toBeLessThan(5); // toda sesión nueva la fija
    await consulta(inst.pool, "UPDATE session SET reautenticado_en = now() - interval '20 minutes' WHERE token = $1", [decodeURIComponent(cookie.split("=")[1]).split(".")[0]]);
    const cabeceras = new Headers({ cookie });
    expect(await reautenticarConCabeceras(inst.auth, inst.pool, cabeceras, "equivocada-000")).toEqual({ ok: false, motivo: "contrasena_incorrecta" });
    expect((await sesionDe(cookie)).reauth).toBeGreaterThan(1199);
    expect(await consulta(inst.pool, "SELECT intentos FROM bloqueo_ingreso WHERE auth_user_id = $1", [id])).toEqual([{ intentos: 1 }]);
    const ok = await reautenticarConCabeceras(inst.auth, inst.pool, cabeceras, CLAVE);
    expect(ok.ok).toBe(true);
    expect((await sesionDe(cookie)).reauth).toBeLessThan(5);
    expect(await consulta(inst.pool, "SELECT 1 FROM bloqueo_ingreso WHERE auth_user_id = $1", [id])).toHaveLength(0);
    const { token } = await inst.auth.api.getToken({ headers: cabeceras });
    const payload = JSON.parse(Buffer.from(token.split(".")[1], "base64url").toString("utf8"));
    expect(payload.reauth_en).toBe(Math.floor((ok as { reautenticadoEn: Date }).reautenticadoEn.getTime() / 1000));
    expect(await reautenticarConCabeceras(inst.auth, inst.pool, new Headers(), CLAVE)).toEqual({ ok: false, motivo: "sin_sesion" });
  });
});
```

`apps/web/src/lib/auth/token.bd.test.ts`:

```ts
import { createPublicKey, verify } from "node:crypto";
import { randomUUID } from "node:crypto";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { borrarCuentas, consulta, correoDePrueba, entrar, instanciaDePrueba, pedir, registrarYVerificar, type Instancia } from "./pruebas/utiles";

let inst: Instancia;
let cookie: string;
let userId: string;
const CORREO = correoDePrueba("token");
beforeAll(async () => {
  inst = await instanciaDePrueba();
  userId = await registrarYVerificar(inst, CORREO, "contrasena-de-prueba-01");
  cookie = (await entrar(inst, CORREO, "contrasena-de-prueba-01")).cookie;
});
afterAll(async () => { await borrarCuentas(inst.pool, "t14-token-"); await inst.pool.end(); });

const partes = (token: string) => token.split(".").map((p, i) => (i < 2 ? JSON.parse(Buffer.from(p, "base64url").toString("utf8")) : p));

describe("RF-ARQ-005.CA1 · el token EdDSA de 5 min para la API", () => {
  it("RF-ARQ-005.CA1 trae exactamente iss, aud, sub, sid, emp, sa, reauth_en, iat, exp y jti", async () => {
    const { token } = await inst.auth.api.getToken({ headers: new Headers({ cookie }) });
    const [cabecera, payload] = partes(token);
    expect(cabecera.alg).toBe("EdDSA");
    expect(Object.keys(payload).sort()).toEqual(["aud", "emp", "exp", "iat", "iss", "jti", "reauth_en", "sa", "sid", "sub"]);
    expect(payload).toMatchObject({ iss: "http://localhost:3000", aud: "abasto-api", sub: userId, emp: null, sa: false });
    expect(payload.exp - payload.iat).toBe(300);
    expect(token).not.toContain(Buffer.from(CORREO).toString("base64url").slice(0, 12));
    expect(JSON.stringify(payload)).not.toMatch(/t14-token|Ana Prueba|"role"|"email"|"name"/);
  });

  it("RF-ARQ-005.CA1 la firma se verifica con la clave pública de /jwks (Ed25519)", async () => {
    const { token } = await inst.auth.api.getToken({ headers: new Headers({ cookie }) });
    const { keys } = await (await pedir(inst, "/jwks")).json();
    const clave = keys.find((k: { kid: string }) => k.kid === partes(token)[0].kid);
    expect(clave).toMatchObject({ kty: "OKP", crv: "Ed25519" });
    expect(clave.d).toBeUndefined();
    const [c, p, firma] = token.split(".");
    expect(verify(null, Buffer.from(`${c}.${p}`), createPublicKey({ key: clave, format: "jwk" }), Buffer.from(firma, "base64url"))).toBe(true);
  });

  it("RF-ARQ-005.CA1 emp es la organización activa después de set-active", async () => {
    const empresa = randomUUID();
    await consulta(inst.pool, "INSERT INTO organization (id, name, slug, \"createdAt\") VALUES ($1, 'Ferretería Prueba Uno SpA', $1, now())", [empresa]);
    await consulta(inst.pool, "INSERT INTO member (id, \"organizationId\", \"userId\", role, \"createdAt\") VALUES ($1, $2, $3, 'administrador', now())", [randomUUID(), empresa, userId]);
    expect((await pedir(inst, "/organization/set-active", { metodo: "POST", cookie, cuerpo: { organizationId: empresa } })).status).toBe(200);
    const { token } = await inst.auth.api.getToken({ headers: new Headers({ cookie }) });
    expect(partes(token)[1].emp).toBe(empresa);
    await consulta(inst.pool, "DELETE FROM organization WHERE id = $1", [empresa]);
  });

  it("RF-ARQ-005.CA2 get-session no entrega el token y /token no existe por HTTP", async () => {
    const r = await pedir(inst, "/get-session", { cookie });
    expect(r.headers.get("set-auth-jwt")).toBeNull();
    expect(await r.text()).not.toMatch(/eyJ[\w-]+\.[\w-]+\.[\w-]+/);
    expect((await pedir(inst, "/token", { cookie })).status).toBe(404);
  });

  it("RF-SEG-009.CA4 RNF-SEG-001.CA4 la clave privada de jwks está cifrada en la base", async () => {
    const filas = await consulta<{ publicKey: string; privateKey: string }>(inst.pool, 'SELECT "publicKey", "privateKey" FROM jwks');
    expect(filas.length).toBeGreaterThan(0);
    for (const f of filas) {
      expect(JSON.parse(f.publicKey).crv).toBe("Ed25519");
      expect(() => JSON.parse(f.privateKey)).toThrow();
      expect(f.privateKey).not.toMatch(/"d"|"kty"|PRIVATE KEY/);
    }
  });
});
```

`apps/web/src/lib/auth/google.bd.test.ts`:

```ts
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";
import { simularGoogle, TOKENS_SIMULADOS } from "./pruebas/google_simulado";
import { borrarCuentas, consulta, cookieDe, correoDePrueba, huellaBetterAuth, instanciaDePrueba, pedir, type Instancia } from "./pruebas/utiles";

let con: Instancia;
let sin: Instancia;
let simulado: ReturnType<typeof simularGoogle> | null = null;
beforeAll(async () => {
  con = await instanciaDePrueba({ google: { clientId: "id-simulado", clientSecret: "secreto-simulado" } });
  sin = await instanciaDePrueba();
});
afterEach(() => { simulado?.restaurar(); simulado = null; });
afterAll(async () => { await borrarCuentas(con.pool, "t14-google-"); await con.pool.end(); await sin.pool.end(); });

async function entrarConGoogle(correo: string, verificado = true) {
  simulado = simularGoogle({ email: correo, email_verified: verificado });
  const inicio = await pedir(con, "/sign-in/social", { metodo: "POST", cuerpo: { provider: "google", callbackURL: "/inicio" } });
  expect(inicio.status).toBe(200);
  const { url } = await inicio.json();
  const estado = new URL(url).searchParams.get("state") as string;
  return pedir(con, `/callback/google?code=codigo-simulado&state=${encodeURIComponent(estado)}`, { cookie: cookieDe(inicio) });
}

describe("RF-SEG-009.CA4 · ingreso con Google simulado (D17)", () => {
  it("RF-SEG-009.CA4 RNF-SEG-001.CA4 entra y no guarda tokens de Google en account", async () => {
    const correo = correoDePrueba("google-entra");
    const r = await entrarConGoogle(correo);
    expect(r.status).toBe(302);
    expect(r.headers.get("location")).toBe("/inicio");
    const [cuenta] = await consulta<Record<string, unknown>>(con.pool,
      'SELECT a.* FROM account a JOIN "user" u ON u.id = a."userId" WHERE u.email = $1 AND a."providerId" = \'google\'', [correo]);
    expect(cuenta).toMatchObject({ accessToken: null, refreshToken: null, idToken: null, accessTokenExpiresAt: null, refreshTokenExpiresAt: null, password: null });
    const texto = JSON.stringify(cuenta);
    for (const t of [TOKENS_SIMULADOS.access_token, TOKENS_SIMULADOS.refresh_token, simulado?.idToken as string]) expect(texto).not.toContain(t);
    expect(await consulta(con.pool, 'SELECT "emailVerified", terminos_version FROM "user" WHERE email = $1', [correo])).toEqual([{ emailVerified: true, terminos_version: null }]);
  });

  it("RF-SEG-013.CA2 sin correo verificado por Google no entra ni crea nada", async () => {
    const correo = correoDePrueba("google-sin-verificar");
    const r = await entrarConGoogle(correo, false);
    expect(r.status).toBe(302);
    expect(r.headers.get("location")).toMatch(/^http:\/\/localhost:3000\/entrar\?error=/);
    expect(await consulta(con.pool, 'SELECT 1 FROM "user" WHERE email = $1', [correo])).toHaveLength(0);
  });

  it("RF-SEG-009.CA1 sin GOOGLE_CLIENT_ID ni GOOGLE_CLIENT_SECRET las rutas de Google responden 404 (D17)", async () => {
    const antes = await huellaBetterAuth(sin.pool);
    expect((await pedir(sin, "/sign-in/social", { metodo: "POST", cuerpo: { provider: "google", callbackURL: "/inicio" } })).status).toBe(404);
    expect((await pedir(sin, "/callback/google?code=x&state=y")).status).toBe(404);
    expect(await huellaBetterAuth(sin.pool)).toEqual(antes);
  });
});
```

`apps/web/src/lib/auth/tasa.bd.test.ts`:

```ts
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { leerBuzon } from "../correo";
import { claveCorreoCuenta } from "./tasa";
import { borrarCuentas, consulta, correoDePrueba, instanciaDePrueba, ipDePrueba, pedir, registrarYVerificar, type Instancia } from "./pruebas/utiles";

let inst: Instancia;
beforeAll(async () => { inst = await instanciaDePrueba(); });
afterAll(async () => { await borrarCuentas(inst.pool, "t14-tasa-"); await inst.pool.end(); });

describe("RF-SEG-017.CA1 · límites de tasa de Better Auth en la base", () => {
  it("RF-SEG-017.CA1 el sexto ingreso del minuto desde la misma IP responde 429 con Retry-After", async () => {
    const ip = ipDePrueba();
    const correo = correoDePrueba("tasa-ingreso");
    for (let i = 0; i < 5; i++) {
      expect((await pedir(inst, "/sign-in/email", { metodo: "POST", ip, cuerpo: { email: correo, password: `equivocada-${i}-000` } })).status).toBe(401);
    }
    const r = await pedir(inst, "/sign-in/email", { metodo: "POST", ip, cuerpo: { email: correo, password: "equivocada-6-000" } });
    expect(r.status).toBe(429);
    const espera = Number(r.headers.get("Retry-After"));
    expect(espera).toBeGreaterThan(0);
    expect(espera).toBeLessThanOrEqual(60);
    expect((await r.json()).error).toMatchObject({
      codigo: "DEMASIADAS_SOLICITUDES", mensaje: `Hiciste muchas solicitudes seguidas. Espera ${espera} segundos y vuelve a intentar.`,
    });
    expect(await consulta(inst.pool, 'SELECT count(*)::int AS n FROM "rateLimit" WHERE key LIKE $1', [`%${ip}%`])).not.toEqual([{ n: 0 }]);
    expect((await pedir(inst, "/sign-in/email", { metodo: "POST", ip: ipDePrueba(), cuerpo: { email: correo, password: "x-000000000" } })).status).toBe(401);
  });

  it("RF-SEG-017.CA1 una petición sin IP también cuenta (decisión 14.7)", async () => {
    const correo = correoDePrueba("tasa-sin-ip");
    const estados: number[] = [];
    for (let i = 0; i < 6; i++) estados.push((await pedir(inst, "/sign-in/email", { metodo: "POST", ip: "", cuerpo: { email: correo, password: `x-${i}-0000000` } })).status);
    expect(estados.at(-1)).toBe(429);
  });

  it("RF-SEG-017.CA1 el reenvío de la verificación y 'Ya tienes una cuenta' cuentan 3 por hora por destinatario, sin delatarlo", async () => {
    const correo = correoDePrueba("tasa-correo");
    await registrarYVerificar(inst, correo, "contrasena-de-prueba-01");
    const respuestas: string[] = [];
    for (let i = 0; i < 5; i++) {
      const r = await pedir(inst, "/sign-up/email", { metodo: "POST", ip: ipDePrueba(), cuerpo: { name: "Ana Prueba", email: correo, password: "contrasena-de-prueba-01", acepta_terminos: true } });  // gitleaks:allow (valor sintético de prueba)
      respuestas.push(`${r.status} ${await r.text()}`);
    }
    expect(new Set(respuestas).size).toBe(1);
    expect((await leerBuzon(inst.buzon)).filter((c) => c.destinatario === correo && c.tipo === "ya_tienes_cuenta")).toHaveLength(3);
    const [fila] = await consulta<{ key: string; count: number }>(inst.pool, 'SELECT key, count FROM "rateLimit" WHERE key = $1', [claveCorreoCuenta("correo-cuenta", correo)]);
    expect(fila.count).toBe(5);
    expect(fila.key).toMatch(/^correo-cuenta:[0-9a-f]{64}$/);
    expect(fila.key).not.toContain("abasto.test");
  });
});
```

`apps/web/src/lib/auth/conexion.bd.test.ts`:

```ts
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import { borrarCuentas, consulta, correoDePrueba, entrar, instanciaDePrueba, registrarYVerificar, type Instancia } from "./pruebas/utiles";

let inst: Instancia;
beforeAll(async () => { inst = await instanciaDePrueba(); });
afterAll(async () => { await borrarCuentas(inst.pool, "t14-conexion-"); await inst.pool.end(); });

describe("RF-ARQ-006.CA2 · la web se conecta con abasto_auth y sin sentencias preparadas con nombre", () => {
  it("RF-ARQ-006.CA2 el pool es de abasto_auth, con search_path better_auth y application_name abasto-web", async () => {
    expect(await consulta(inst.pool, "SELECT current_user AS rol, current_setting('search_path') AS ruta, current_setting('application_name') AS app"))
      .toEqual([{ rol: "abasto_auth", ruta: "better_auth", app: "abasto-web" }]);
  });

  it("RF-ARQ-006.CA2 un registro, una verificación y un ingreso no usan sentencias preparadas con nombre", async () => {
    const espia = vi.spyOn(inst.pool, "query");
    const conexion = vi.spyOn(Object.getPrototypeOf(await inst.pool.connect().then((c) => { c.release(); return c; })), "query");
    const correo = correoDePrueba("conexion");
    await registrarYVerificar(inst, correo, "contrasena-de-prueba-01");
    await entrar(inst, correo, "contrasena-de-prueba-01");
    const configs = [...espia.mock.calls, ...conexion.mock.calls].map((c) => c[0]).filter((c) => typeof c === "object" && c !== null);
    expect(configs.length + espia.mock.calls.length).toBeGreaterThan(0);
    expect(configs.filter((c) => "name" in (c as object) && (c as { name?: string }).name)).toEqual([]);
    espia.mockRestore();
    conexion.mockRestore();
  });
});
```

`infra/local/pruebas/test_claves_auth.py`:

```python
"""Claves de configuración que usa Better Auth, generadas desde la semilla (D23 y decisión 14.15 del plan B1)."""

import pytest

from infra.local.claves_auth import CLAVES, contenido_generado


@pytest.mark.criterio("RF-SEG-013.CA1", "RF-SEG-010.CA1")
def test_claves_auth_son_las_de_d23_mas_la_version_de_terminos() -> None:
    assert set(CLAVES) == {
        "contrasena_largo_min", "verificacion_correo_vigencia_horas", "recuperacion_contrasena_vigencia_minutos",
        "sesion_vigencia_dias_corridos", "sesion_super_admin_vigencia_horas", "login_bloqueo_intentos", "login_bloqueo_minutos",
        "jwt_api_vigencia_minutos", "tasa_correo_cuenta_por_destinatario_hora", "terminos_version_vigente",
        "reautenticacion_vigencia_minutos",
    }  # fmt: skip
    assert list(CLAVES) == sorted(CLAVES)


@pytest.mark.criterio("RF-SEG-013.CA1", "RF-SEG-010.CA1")
def test_contenido_generado_con_los_valores_de_la_semilla() -> None:
    texto = contenido_generado()
    assert texto.startswith("// Generado por `uv run python -m infra.local.claves_auth --escribir`. No editar a mano.\n")
    for linea in ("  contrasena_largo_min: 10,", "  sesion_vigencia_dias_corridos: 7,", "  sesion_super_admin_vigencia_horas: 12,",
                  "  jwt_api_vigencia_minutos: 5,", "  login_bloqueo_intentos: 10,", "  login_bloqueo_minutos: 15,",
                  '  terminos_version_vigente: "1",', "  tasa_correo_cuenta_por_destinatario_hora: 3,"):  # fmt: skip
        assert linea in texto.splitlines(), linea
    assert texto.endswith("} as const;\n")
    with pytest.raises(KeyError):
        contenido_generado({"contrasena_largo_min": 10})
```

`apps/api/pruebas/calidad/test_claves_auth_generadas.py`:

```python
"""La web y la base usan los mismos valores de Better Auth (D23): el archivo generado no se edita a mano."""

import pytest

from infra.local.claves_auth import RUTA_GENERADA, contenido_generado


@pytest.mark.criterio("RF-SEG-013.CA1", "RF-SEG-010.CA1", "RF-SEG-017.CA1")
def test_claves_auth_generado_esta_al_dia_con_la_semilla() -> None:
    assert RUTA_GENERADA.read_text(encoding="utf-8") == contenido_generado(), (
        "Corre `uv run python -m infra.local.claves_auth --escribir` y publica la web (D23)."
    )
```

`apps/api/pruebas/calidad/test_codigos_de_error_de_la_web.py`:

```python
"""La web emite solo códigos del catálogo único de la API (07 RF-API-003.CA8; decisión 14.3 del plan B1)."""

import re

import pytest

from abasto_api.errores.catalogo import CodigoError
from infra.rutas import RAIZ_REPO

ERRORES_WEB = RAIZ_REPO / "apps/web/src/lib/auth/errores.ts"


@pytest.mark.criterio("RF-SEG-013.CA4")
def test_los_codigos_de_la_web_estan_en_el_catalogo() -> None:
    texto = ERRORES_WEB.read_text(encoding="utf-8")
    tipo = re.search(r"export type CodigoErrorAuth =([^;]+);", texto)
    assert tipo is not None
    codigos = set(re.findall(r'"([A-Z_]+)"', tipo.group(1)))
    assert codigos == {"NO_ENCONTRADO", "CREDENCIALES_INVALIDAS", "CORREO_NO_VERIFICADO", "DEMASIADAS_SOLICITUDES", "SIN_PERMISO",
                       "VALIDACION", "NO_AUTENTICADO", "ERROR_INTERNO"}  # fmt: skip
    assert codigos <= {c.value for c in CodigoError}
    assert '"El correo o la contraseña no son correctos."' in texto
```

`apps/api/pruebas/calidad/test_rutas_better_auth_en_la_especificacion.py`:

```python
"""06 y 07 dicen la lista cerrada que construye B1: sin two-factor (C3) y con /token y /verify-password solo del servidor (14.1)."""

import pytest
from utiles_especificacion import criterio_de

from infra.rutas import RUTA_06, RUTA_07


@pytest.mark.criterio("RF-SEG-033.CA1", "RF-BD-026.CA5")
def test_06_y_07_listan_las_rutas_de_la_version_1() -> None:
    ca1 = criterio_de(RUTA_06, "RF-SEG-033", "CA1")
    assert "C3" in ca1 and "B10" in ca1 and "`jwks`" in ca1
    assert "solo desde el servidor" in ca1 and "`/token`" in ca1 and "`/verify-password`" in ca1
    ca5 = criterio_de(RUTA_07, "RF-BD-026", "CA5")
    assert "RF-SEG-033.CA1" in ca5 and "404" in ca5 and "2FA" not in ca5.split("B10")[0]
```

`infra/local/pruebas/test_base_para_vitest.py`:

```python
"""La base desechable de las pruebas de Vitest con base (decisión 14.16 del plan B1)."""

import psycopg
import pytest

from infra.local.base_para_vitest import PREFIJO, borrar, crear


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-006.CA2")
def test_crear_entrega_una_base_migrada_solo_con_la_url_de_abasto_auth(conexion_admin) -> None:
    datos = crear()
    try:
        assert set(datos) == {"nombre", "BD_WEB_URL"}
        assert datos["nombre"].startswith(f"{PREFIJO}_")
        with psycopg.connect(datos["BD_WEB_URL"]) as con:
            assert con.execute("SELECT current_user").fetchone() == ("abasto_auth",)
            assert con.execute("SELECT count(*) FROM better_auth.jwks").fetchone() == (0,)
    finally:
        borrar(datos["nombre"])
    with pytest.raises(ValueError):
        borrar("abasto")
```

En `infra/local/pruebas/test_preparar_env.py`: `test_preparar_env_crea_valores_locales` también exige `BD_WEB_URL` (de `abasto_auth`), `BETTER_AUTH_URL = http://localhost:3000`, `API_URL = http://127.0.0.1:8000`, `BETTER_AUTH_SECRET` de 32 caracteres o más y `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET` vacíos; `test_reescribir_puerto_cambia_solo_el_puerto_y_las_cuatro_url` pasa a `..._las_cinco_url`; y una prueba nueva:

```python
@pytest.mark.criterio("RF-ARQ-006.CA2")
def test_completar_env_agrega_lo_que_falta_sin_tocar_lo_demas(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("ABASTO_AMBIENTE=local\nBD_CLAVE_ABASTO_AUTH=clave-que-ya-estaba\n", encoding="utf-8")
    agregadas = completar_env(tmp_path)
    env = leer_env(tmp_path / ".env")
    assert {"BD_WEB_URL", "BETTER_AUTH_URL", "BETTER_AUTH_SECRET", "API_URL", "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"} <= set(agregadas)
    assert env["BD_CLAVE_ABASTO_AUTH"] == "clave-que-ya-estaba"
    assert "clave-que-ya-estaba" in env["BD_WEB_URL"]  # la URL nueva usa la clave del rol que ya existía
    assert env["GOOGLE_CLIENT_ID"] == "" and env["GOOGLE_CLIENT_SECRET"] == ""  # D17: los escribe el fundador
    assert completar_env(tmp_path) == []
```

En `infra/ci/pruebas/test_verificar_local.py`: `"web" in NECESITAN_BASE` y la lista de órdenes de `web` es `["vitest", "vitest con base", "tipos de la API", "tipos de la API sin cambios"]`.

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest infra/local/pruebas/test_claves_auth.py infra/local/pruebas/test_base_para_vitest.py infra/local/pruebas/test_preparar_env.py infra/ci/pruebas/test_verificar_local.py apps/api/pruebas/calidad/test_claves_auth_generadas.py apps/api/pruebas/calidad/test_codigos_de_error_de_la_web.py apps/api/pruebas/calidad/test_rutas_better_auth_en_la_especificacion.py -q`
Expected: errores de colección `ModuleNotFoundError: No module named 'infra.local.claves_auth'` y `No module named 'infra.local.base_para_vitest'`, `ImportError: cannot import name 'completar_env'`, y fallas en `test_verificar_local.py` y `test_rutas_better_auth_en_la_especificacion.py`; ninguna prueba nueva pasa.

Run: `npm run prueba -w apps/web -- src/lib/auth src/lib/api.test.ts`
Expected: `Failed to resolve import "./configuracion_auth"`, `"./contrasena"`, `"./rutas"`, `"./servidor"` y `"./api"`; `estatico.test.ts` falla con `ENOENT` sobre `lib/api.ts`.

Run: `npm run prueba:bd -w apps/web`
Expected: `npm error Missing script: "prueba:bd"`.

- [ ] **Step 3: Generador de claves, base para Vitest y entorno**

1. `infra/local/claves_auth.py` con las firmas de Interfaces; el archivo generado escribe una línea por clave, en orden alfabético, con `json.dumps` del valor. Correr `uv run python -m infra.local.claves_auth --escribir` y leer `apps/web/src/lib/auth/claves_auth.generado.ts` entero.
2. `infra/local/base_para_vitest.py`: `crear` carga el entorno con `cargar_env()`, arma el nombre con `PREFIJO` y `secrets.token_hex(4)`, `crear_base(BD_ADMIN_URL, nombre)`, `aplicar_migraciones(url_con_base(BD_MIGRACIONES_URL, nombre))` y, si la migración falla, borra la base antes de propagar; `borrar` lanza `ValueError("Solo se borran bases abasto_vitest_*")` con otro nombre; `marcar_super_admin` usa `psycopg.connect(url_con_base(BD_MIGRACIONES_URL, nombre))`. El `main` imprime JSON en una sola línea por la salida estándar y nada más.
3. `.env.example`: bajo "Base de datos", `BD_WEB_URL=` (comentario: "URL de `abasto_auth`: la única que lee la web, 06 RF-ARQ-006.CA2"); sección nueva "Web y Better Auth" con `BETTER_AUTH_URL=`, `BETTER_AUTH_SECRET=`, `API_URL=`, `GOOGLE_CLIENT_ID=` y `GOOGLE_CLIENT_SECRET=` (comentario: "Google queda apagado sin las dos; las escribe el fundador en su `.env` en la Tarea 18, D17").
4. `infra/local/preparar_env.py`: `"BD_WEB_URL": "abasto_auth"` en `URL_DE_ROL`; valores `BETTER_AUTH_URL = "http://localhost:3000"`, `BETTER_AUTH_SECRET = _clave()`, `API_URL = f"http://127.0.0.1:{PUERTO_DE_LA_API}"`, `GOOGLE_CLIENT_ID = ""` y `GOOGLE_CLIENT_SECRET = ""`; `completar_env(raiz: Path) -> list[str]` (decisión 14.19: lee `.env`, calcula los valores con las claves que ya están, agrega al final las variables de `.env.example` que faltan bajo un comentario `# Agregadas por completar_env (<fecha>)` y devuelve sus nombres). `levantar` la llama justo después de `preparar_env`.
5. `infra/ci/verificar_local.py`: `"web"` en `NECESITAN_BASE` y la orden `Orden("vitest con base", _npm("run", "prueba:bd", "-w", "apps/web"))` después de `vitest`. `.github/workflows/verificaciones.yml`: en `env` global, `BD_WEB_URL: postgresql://abasto_auth:clave-falsa-ci-auth@127.0.0.1:5432/abasto`, `BETTER_AUTH_URL: http://localhost:3000`, `BETTER_AUTH_SECRET: clave-falsa-de-ci-para-better-auth-0000000001` y `API_URL: http://127.0.0.1:8000`; en el job `web`, el mismo bloque `services.postgres` y los mismos pasos de Python (`setup-uv`, `uv sync --frozen`, `uv run python -m infra.ci.preparar_bd`) que el job `aislamiento`, y `- run: npm run prueba:bd -w apps/web` después de `npm run prueba`. Si `test_flujos.py` de B0 exige algo de cada job con base (por ejemplo, la imagen fijada por sha), se cumple igual que en `aislamiento`.

```bash
uv run pytest infra/local/pruebas/test_claves_auth.py infra/local/pruebas/test_preparar_env.py infra/ci/pruebas/test_verificar_local.py infra/ci/pruebas/test_flujos.py apps/api/pruebas/calidad/test_claves_auth_generadas.py -v
uv run python -m infra.local.levantar
uv run pytest infra/local/pruebas/test_base_para_vitest.py -v
```
Expected: `2 passed` en `test_claves_auth.py`, `1 passed` en `test_claves_auth_generadas.py`, `test_preparar_env.py`, `test_verificar_local.py` y `test_flujos.py` en verde, y `1 passed` en `test_base_para_vitest.py`. `levantar` informa las seis variables agregadas al `.env` del worktree.

Confirmar lo que la versión fijada guarda, antes de escribir los ganchos (decisiones 14.10 y 14.12):

```bash
grep -rn "reset-password:" apps/web/node_modules/better-auth/dist/ ../../node_modules/better-auth/dist/ 2>/dev/null | head -3
grep -rln "storeIdentifier" ../../node_modules/better-auth/dist/ 2>/dev/null | head -1
grep -rn "disableSettingJwtHeader\|disablePrivateKeyEncryption" ../../node_modules/better-auth/dist/plugins/ 2>/dev/null | head -3
```
Expected: el prefijo `reset-password:` en el código del restablecimiento (si es otro, se usa ese en el gancho y en `cuenta.bd.test.ts`); `storeIdentifier` existe o no (si existe, `verification: { storeIdentifier: "hashed" }` y la prueba de restablecimiento busca por el hash); las dos opciones del plugin `jwt`.

- [ ] **Step 4: La configuración de Better Auth**

1. `apps/web/src/lib/auth/campos.ts` con `CAMPOS_ADICIONALES` tal cual estaba en `esquema.ts`, y `esquema.ts` lo importa de ahí (14.23). Regenerar el DDL y comprobar que no cambia: `uv run python -m infra.local.ddl_better_auth | diff - apps/api/migraciones/datos/better_auth_<v>_esquema.sql` sin salida.
2. `configuracion_auth.ts`, `contrasena.ts`, `errores.ts`, `rutas.ts` y `tasa.ts` con las firmas de Interfaces. `traducirRespuestaAuth` lee el JSON de Better Auth (`{ code, message }`) y arma el cuerpo con `respuestaError`; en 429 toma los segundos de `X-Retry-After` (o `Retry-After`), los pone en `Retry-After` y en el mensaje; en `PASSWORD_TOO_SHORT`, `PASSWORD_TOO_LONG` y el error de "igual al correo" que lanza el gancho, `campos = [{ campo: "password", codigo: "FUERA_DE_RANGO", mensaje: problemaDeContrasena(...) }]`; nunca copia el `message` de Better Auth (está en inglés).
3. `bloqueo.ts` con este SQL (todos los parámetros enlazados; `$2` = `login_bloqueo_intentos`, `$3` = `login_bloqueo_minutos`):

```sql
INSERT INTO bloqueo_ingreso AS b (auth_user_id, intentos, bloqueado_hasta)
VALUES ($1, 1, CASE WHEN 1 >= $2 THEN now() + make_interval(mins => $3) END)
ON CONFLICT (auth_user_id) DO UPDATE SET
    intentos = CASE WHEN b.bloqueado_hasta IS NOT NULL AND b.bloqueado_hasta <= now() THEN 1 ELSE b.intentos + 1 END,
    bloqueado_hasta = CASE
        WHEN b.bloqueado_hasta > now() THEN b.bloqueado_hasta
        WHEN (CASE WHEN b.bloqueado_hasta IS NOT NULL AND b.bloqueado_hasta <= now() THEN 1 ELSE b.intentos + 1 END) >= $2
            THEN now() + make_interval(mins => $3)
        ELSE NULL
    END
RETURNING intentos, bloqueado_hasta
```
`recienBloqueada` es `intentos === $2`.

4. `servidor.ts` con `crearAuth` según Interfaces:
   - `emailVerification.sendVerificationEmail({ user, url }, request)`: si `request` es de `/send-verification-email`, pasa por `puedeEnviarCorreoCuenta(pool, "correo-cuenta", user.email)` y no envía si no cabe; después `dependencias.correo.enviar(correoDeCuenta("verificacion_correo", user.email, { url }))`.
   - `emailAndPassword.sendResetPassword({ user, url })`: `puedeEnviarCorreoCuenta(pool, "correo-recuperacion", user.email)` y `correoDeCuenta("recuperacion_contrasena", ...)`.
   - `databaseHooks.user.create.before(usuario, ctx)`: correo en minúsculas y sin espacios; si `ctx?.path === "/sign-up/email"`, `terminos_version = CLAVES_AUTH.terminos_version_vigente` y `terminos_aceptados_en = new Date()` (14.15).
   - `databaseHooks.session.create.before(sesion)`: `reautenticado_en = new Date()` (D15) y, si `SELECT role FROM "user" WHERE id = $1` es `admin`, `expiresAt = ahora + sesion_super_admin_vigencia_horas` (14.11). `session.update.before(datos, ctx)`: si la sesión es de un super-admin, devuelve los datos sin `expiresAt`.
   - `databaseHooks.account.create.before` y `update.before`: los cinco campos de token en `null` (14.13).
   - `hooks.before` (`createAuthMiddleware`): `/sign-in/email` (bloqueo, 14.8; correo en minúsculas), `/change-password` (`problemaDeContrasena` con el correo de la sesión; `revokeOtherSessions = true`, 14.22), `/reset-password` (`problemaDeContrasena` con el correo de la cuenta del token, 14.10). Cada rechazo lanza `APIError` con el código que `traducirRespuestaAuth` conoce.
   - `hooks.after`: `/sign-in/email` cuenta o limpia (14.8) y envía `correoDeCuenta("bloqueo_ingreso", correo, { minutos, urlRecuperar })` cuando `recienBloqueada`; un callback de Google cuyo perfil traiga `emailVerified` falso no llega a crear nada porque `socialProviders.google.mapProfileToUser` lanza `APIError("UNAUTHORIZED", { code: "CORREO_GOOGLE_NO_VERIFICADO" })`, que Better Auth convierte en la redirección a `errorURL`.
   - `obtenerAuth()` crea el pool, el adaptador `adaptadorCorreoDelEntorno(process.env)` y la instancia una sola vez.
5. `manejador.ts` con `crearManejador`, `manejarAuth`, `llamarAuth` y `copiarCookies`; en la rama de correo existente de `/sign-up/email` (consulta `SELECT 1 FROM "user" WHERE email = $1` con el correo normalizado) envía `correoDeCuenta("ya_tienes_cuenta", correo, { urlEntrar: config.urlWeb + "/entrar", urlRecuperar: config.urlWeb + "/recuperar-contrasena" })` si `puedeEnviarCorreoCuenta(pool, "correo-cuenta", correo)`; la respuesta de las dos ramas se arma con la misma función (`Response.json(RESPUESTA_REGISTRO, { status: 200, headers: { "Cache-Control": "no-store" } })`).
6. `apps/web/src/app/api/auth/[...todo]/route.ts`, `reautenticacion.ts`, `acciones.ts`, `sesion.ts` y `apps/web/src/lib/api.ts` con las firmas de Interfaces.
7. `apps/web/package.json`: `npm install --save-exact -w apps/web server-only` (14.17; fila en `versiones.md` con su fecha de publicación) y el script `"prueba:bd": "vitest run -c vitest.bd.config.ts"`. `vitest.config.ts`: `exclude: [...configDefaults.exclude, "src/**/*.bd.test.{ts,tsx}"]` y `resolve.alias["server-only"]` al módulo vacío `src/lib/pruebas/server-only-vacio.ts` (`export {};`). `vitest.bd.config.ts`: `include: ["src/**/*.bd.test.ts"]`, el mismo alias, `globalSetup: ["./vitest.bd.global.ts"]`, `fileParallelism: false` y `testTimeout: 30_000`. `vitest.bd.global.ts`: corre `uv run python -m infra.local.base_para_vitest crear` con `cwd` en la raíz del repositorio, hace `project.provide("bdWebUrl", datos.BD_WEB_URL)` y en el `teardown` corre `borrar --base <nombre>`; si `crear` falla, la corrida falla con su salida de error (nunca se salta).
8. `pruebas/utiles.ts` y `pruebas/google_simulado.ts` con las firmas de Interfaces. `simularGoogle` firma el `id_token` (`iss: "https://accounts.google.com"`, `aud: "id-simulado"`, `sub`, `email`, `email_verified`, `name`, `iat`, `exp` a 1 h) con `generateKeyPairSync("rsa", { modulusLength: 2048 })` y `sign("sha256", ...)`, y publica la clave pública en el JWKS simulado con su `kid`.

```bash
npm run prueba -w apps/web -- src/lib/auth src/lib/api.test.ts
npm run tipos -w apps/web
```
Expected: `4 passed` en `configuracion_auth.test.ts`, `2 passed` en `contrasena.test.ts`, `4 passed` en `rutas.test.ts`, `8 passed` en `servidor.test.ts`, `4 passed` en `estatico.test.ts`, `3 passed` en `api.test.ts` y las de `esquema.test.ts` de la Tarea 1 en verde; `tsc` sin errores. Si `tsc` rechaza una opción de Better Auth, se corrige con el nombre de `node_modules/better-auth/dist/*.d.ts` y se anota en el commit.

- [ ] **Step 5: Ver que pasan las pruebas con base**

```bash
uv run python -m infra.local.levantar
npm run prueba:bd -w apps/web
```
Expected: `3 passed` en `rutas.bd.test.ts` (con `test_rutas_fuera_de_la_lista_responden_404`), `8 passed` en `cuenta.bd.test.ts` (con `test_registro_con_correo_existente_no_revela_la_cuenta`), `5 passed` en `sesion.bd.test.ts` (con `test_super_admin_dura_12_horas_sin_renovar` y `test_reautenticar_con_contrasena_fija_reauth_en`), `5 passed` en `token.bd.test.ts`, `3 passed` en `google.bd.test.ts`, `3 passed` en `tasa.bd.test.ts` y `2 passed` en `conexion.bd.test.ts`: `29 passed`. Al terminar no queda ninguna base `abasto_vitest_*`:

```bash
uv run python -c "from infra.local.levantar import bases_del_cluster; from infra.rutas import RAIZ_REPO; print(sorted(b for b in bases_del_cluster(RAIZ_REPO) if b.startswith('abasto_vitest_')))"
```
Expected: `[]`.

Si `test_super_admin_dura_12_horas_sin_renovar` falla con 168 h, la versión fijada no pasa la renovación por `session.update.before`: se usa el gancho `hooks.after` de `/get-session` que vuelve a fijar `expiresAt` con una consulta y se anota en el commit (14.11). Si el bloqueo de 06 RF-SEG-013.CA3 escribe `bloqueo_ingreso` pero el disparador de la Tarea 5 falla por permisos, el error es de la Tarea 5 y se corrige allá antes de unir esta.

- [ ] **Step 6: Probar en el navegador**

```bash
uv run --env-file .env npm run dev -w apps/web
```
En otra terminal de Git Bash:
```bash
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:3000/api/auth/jwks                          # 200
curl -s -o /dev/null -w "%{http_code}\n" -X POST -H "Origin: http://localhost:3000" http://localhost:3000/api/auth/admin/ban-user  # 404
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:3000/api/auth/token                         # 404
curl -s -o /dev/null -w "%{http_code}\n" -X POST http://localhost:3000/api/auth/sign-out              # 403 (sin Origin)
curl -s -X POST -H "Origin: http://localhost:3000" -H "Content-Type: application/json" \
  -d '{"email":"nadie@abasto.test","password":"equivocada-000"}' http://localhost:3000/api/auth/sign-in/email
```
Expected: `200`, `404`, `404`, `403` y `{"error":{"codigo":"CREDENCIALES_INVALIDAS","mensaje":"El correo o la contraseña no son correctos.",...}}` con `traza_id` igual a la cabecera `X-Abasto-Solicitud` de la respuesta. Con `ABASTO_AMBIENTE=local` la consola de `next dev` no muestra contraseñas, tokens ni enlaces con token (06 RF-SEG-013.CA6).

- [ ] **Step 7: Corregir 06 y 07 (C3, decisión 14.1)**

`06` RF-SEG-033.CA1: reemplazar "las del plugin `twoFactor` (activar, obtener la URI TOTP, verificar TOTP, verificar un código de respaldo, generar códigos de respaldo, y desactivar solo según 01 RF-PLAT-050.CA5 y CA6); cambiar la organización activa; listar y revocar las propias sesiones; y las del plugin `jwt` (token y `jwks`)" por "cambiar la organización activa; listar y revocar las propias sesiones; y `jwks` del plugin `jwt`. El token para la API (`/token`) y la verificación de la contraseña (`/verify-password`) se usan solo desde el servidor de la web y no se exponen (RF-ARQ-005.CA2, D15). Las rutas del plugin `twoFactor` llegan en B10 (C3)". El resto del CA no cambia.

`07` RF-BD-026.CA5: reemplazar "solo deben quedar habilitadas las de registro, ingreso, sesión, 2FA y cambio de organización activa" por "solo deben quedar habilitadas las de 06 RF-SEG-033.CA1 (registro, ingreso, sesión, contraseña, cambio de organización activa y `jwks`; la 2FA, desde B10, C3)".

`06` RF-SEG-014: en la tabla, la fila de la web pasa a "Conexión de `abasto_auth` (`BD_WEB_URL`, con `BD_CLAVE_ABASTO_AUTH`), secreto de Better Auth (`BETTER_AUTH_SECRET`, mínimo 32 caracteres; cifra también la clave privada de `jwks`), credenciales de Google (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`), clave de correo de la web". `docs/operacion/secretos.md`: las mismas cuatro filas con pieza Web, ambientes local, pruebas y producción, dueño el fundador (Google, pruebas y producción) o `preparar_env` (local), sin valores.

Registrar en las tablas de cambios pedidos de 06 y 07 una línea "C3 y decisión 14.1, B1 Tarea 14".

```bash
uv run pytest apps/api/pruebas/calidad/test_rutas_better_auth_en_la_especificacion.py apps/api/pruebas/calidad/test_codigos_de_error_de_la_web.py apps/api/pruebas/calidad/test_reautenticacion_en_la_especificacion.py -v
```
Expected: `1 passed`, `1 passed` y las 5 de la Tarea 1 en verde.

- [ ] **Step 8: Verificación completa**

Sobre la rama al día con `main` (D30):
```bash
uv run ruff format --check . && uv run ruff check . && uv run mypy
npm run lint -w apps/web && npm run tipos -w apps/web
npm run prueba -w apps/web && npm run prueba:bd -w apps/web
npm run build -w apps/web
uv run pytest
uv run python -m infra.ci.verificar_local
```
Expected: todo en verde; `next build` termina sin variables de Better Auth en su entorno (la instancia es perezosa); en `uv run pytest`, `test_la_api_y_la_web_no_nombran_la_conexion_de_administracion` (B0) y `test_la_web_solo_conoce_su_url_de_base` (Tarea 6, si ya está unida) siguen en verde, porque `apps/web` solo nombra `BD_WEB_URL` y ningún otro rol; `verificar_local` muestra `== web: vitest con base` en verde y termina con "Verificaciones locales en verde". `npm audit --omit=dev` sin avisos nuevos sobre `server-only`.

- [ ] **Step 9: Commit**

```bash
git add apps/web/src/lib/auth apps/web/src/lib/api.ts apps/web/src/lib/api.test.ts apps/web/src/lib/pruebas "apps/web/src/app/api/auth/[...todo]/route.ts" apps/web/vitest.config.ts apps/web/vitest.bd.config.ts apps/web/vitest.bd.global.ts apps/web/package.json package-lock.json infra/local/claves_auth.py infra/local/base_para_vitest.py infra/local/preparar_env.py infra/local/levantar.py infra/local/pruebas infra/ci/verificar_local.py infra/ci/pruebas/test_verificar_local.py .github/workflows/verificaciones.yml .env.example apps/api/pruebas/calidad docs/operacion/versiones.md docs/operacion/secretos.md docs/requerimientos/06-arquitectura-seguridad-y-rnf.md docs/requerimientos/07-modelo-de-datos-y-api.md
git commit -m "feat(web): Better Auth en el servidor con rutas cerradas, sesión, token EdDSA y reautenticación (C3, D15, D17, D23)"
```
