### Task 16: Pantallas de cuenta: registro, entrada, correo, contraseña, empresa e invitación

**Revisión de Alembic (D43):** sí: `invitaciones_del_usuario` (T16-3). En la cadena, después de la 13 y antes de la 6: empieza con la 13 unida; `down_revision` = la cabeza que da `uv run alembic -c apps/api/alembic.ini heads` justo antes de unir; si cambió al rebasar, se vuelve a apuntar `down_revision` (D43).

Cumple 01 RF-PLAT-001.CA1 a CA7; RF-PLAT-002.CA1, CA2, CA3, CA4, CA6 y CA7 (la salvedad de CA2 sobre un correo o una 2FA cambiados en los últimos 30 días queda en "Diferidos que agrega esta tarea", T16-14; la entrada con el Google real es de la Tarea 18, D17); RF-PLAT-003.CA1 a CA5 y CA6 (donde la persona ya sabe que su cuenta existe, T16-4); RF-PLAT-004.CA1 (sin el segundo factor, C3), CA2, CA3, CA4, CA5 (sin la parte del Administrador, T16-9), CA6 y CA7; RF-PLAT-005.CA1, CA2, CA3 y CA5; RF-PLAT-006.CA1 (sin el estado de la 2FA ni los códigos de respaldo, C3), CA3, CA4 y CA6; RF-PLAT-010.CA1; RF-PLAT-031.CA8 (lo agrega el controlador a esta tarea, decisión T12-11); 06 RF-SEG-026.CA3 (la casilla y el envío de la aceptación; la fila `usuario.terminos_aceptados` la escribe el espejo de la Tarea 5). Aporta, sin cerrarlos: 01 RF-PLAT-007.CA3 (la pantalla "Actualizamos nuestros términos"; la API es de la Tarea 8), RF-PLAT-008.CA1 (el botón "Eliminar mi cuenta" con su reautenticación; la ruta es de la Tarea 10), RF-PLAT-010.CA2 a CA4 y CA6 (el formulario y el mensaje de falla; la creación es de la Tarea 10; la 2FA y el onboarding de CA3 están en los diferidos), RF-PLAT-012.CA1 (activar la empresa sugerida al entrar; el selector es de la Tarea 15) y RF-PLAT-031.CA1 a CA3 y CA5 a CA7 (la pantalla de la invitación; la API es de la Tarea 12).

No requiere del fundador: todo corre en el PC con el buzón de archivos (D16) y el Google simulado de la Tarea 14 (D17). Nadie crea cuentas reales ni escribe secretos.

Rama y worktree: `b1/t16-pantallas-de-cuenta`, desde `main` con las Tareas 10, 12 y 15 unidas (y por ellas la 14).

**Files:**
- Create (API): `apps/api/src/abasto_api/rutas/invitaciones_del_usuario.py`, `apps/api/src/abasto_api/esquemas/invitaciones_del_usuario.py`; la revisión de Alembic `apps/api/migraciones/versions/<AAAAMMDD_HHMM>_<id>_invitaciones_del_usuario.py` (generada con `uv run alembic revision`, al final de la cadena)
- Modify (API): `apps/api/src/abasto_api/aplicacion.py` (incluye el enrutador nuevo); `apps/api/openapi.json` y `apps/web/src/api/esquema.d.ts` (regenerados); `apps/web/src/api/esquema.test-d.ts`; `infra/sql/matriz_grants.csv` (solo si `abasto_puerta` no tiene `UPDATE (token_hash)` sobre `abasto.invitacion`); `docs/requerimientos/07-modelo-de-datos-y-api.md` (§3.3.4: dos filas; RF-API-008: dos filas)
- Create (lógica de la web, solo servidor salvo donde se dice): `apps/web/src/lib/cuenta/dependencias.ts`, `api_publica.ts`, `mensajes.ts`, `reglas.ts`, `destino.ts`, `clasificar.ts`, `acceso.ts`, `contacto.ts`, `sesion_web.ts`, `registro.ts`, `entrada.ts`, `recuperacion.ts`, `terminos.ts`, `empresa.ts`, `invitacion.ts`, `perfil.ts`
- Create (ayudas de prueba): `apps/web/src/lib/cuenta/pruebas/entorno.ts`, `next_falso.ts`, `api_falsa.ts`
- Create (Better Auth): `apps/web/src/lib/auth/enlaces_de_un_solo_uso.ts`, `apps/web/src/lib/auth/google_vinculos.ts`, `apps/web/src/lib/auth/contrasena_cambiada.ts`
- Modify (pruebas con base): `infra/local/base_para_vitest.py` (`crear` devuelve también `BD_ADMIN_URL`, la URL de migraciones apuntada a la base nueva), `infra/local/pruebas/test_base_para_vitest.py` y `apps/web/vitest.bd.global.ts` (`provide("bdAdminUrl", …)` y su tipo en `ProvidedContext`)
- Modify (Better Auth): `apps/web/src/lib/auth/servidor.ts` (ganchos de T16-5 y T16-6; `onPasswordReset`); `apps/web/src/lib/auth/claves_auth.generado.ts` e `infra/local/claves_auth.py` (solo si la Tarea 17 aún no sumó `correo_contacto_plataforma`; la semilla lo trae nulo)
- Create (páginas, todas con acciones de servidor): `apps/web/src/app/(cuenta)/layout.tsx`, `cuenta.css`; `registro/{page.tsx,vista.tsx,formulario.tsx,acciones.ts}`; `entrar/{page.tsx,vista.tsx,formulario.tsx,acciones.ts}` y `entrar/continuar/page.tsx`; `verificar-correo/{page.tsx,vista.tsx,acciones.ts}`; `recuperar-contrasena/{page.tsx,vista.tsx,formulario.tsx,acciones.ts}`; `terminos-pendientes/{page.tsx,vista.tsx,acciones.ts}`; `crear-empresa/{page.tsx,vista.tsx,acciones.ts}`; `sin-acceso/{page.tsx,vista.tsx,acciones.ts}`; `invitacion/[token]/{page.tsx,vista.tsx,acciones.ts}`; `apps/web/src/app/(app)/perfil/{page.tsx,vista.tsx,acciones.ts}`
- Modify (Playwright): `pruebas_e2e/playwright.config.ts` (`workers: 1`, la carpeta del buzón en el entorno de los dos servidores)
- Create (Playwright): `pruebas_e2e/pruebas/utiles_cuenta.ts`, `pruebas_e2e/pruebas/cuenta.spec.ts`
- Test (pytest): `apps/api/pruebas/cuentas/test_invitaciones_del_usuario.py`, `apps/api/pruebas/migraciones/test_invitaciones_del_usuario.py`
- Test (Vitest sin base): `apps/web/src/lib/cuenta/contrato.test.ts`, `reglas.test.ts`, `destino.test.ts`, `clasificar.test.ts`, `acceso.test.ts`, `terminos.test.ts`, `invitacion.test.ts`, `vistas.test.tsx`
- Test (Vitest con base, `*.bd.test.ts`, `npm run prueba:bd -w apps/web`): `apps/web/src/lib/cuenta/registro.bd.test.ts`, `entrada.bd.test.ts`, `recuperacion.bd.test.ts`, `google.bd.test.ts`, `empresa.bd.test.ts`, `invitacion.bd.test.ts`, `perfil.bd.test.ts`

**Decisiones del plan de esta tarea** (el controlador las copia a "Desviaciones y decisiones del plan" del encabezado al unir las partes):

- T16-1. Decisión del plan: las Tareas 14 y 15 se escribieron en paralelo a esta; los nombres de sus interfaces que esta tarea usa están en un solo archivo, `lib/cuenta/dependencias.ts`, que re-exporta lo de `main` (`llamarAuth`, `copiarCookies`, `obtenerAuth`, `sesionActual`, `llamarApi`, `reautenticar`, `CLAVES_AUTH`, `enviarCorreoDeCuenta` y `ErrorEnvioCorreo`). Ningún otro archivo de esta tarea importa de `lib/auth`, `lib/api` ni `lib/correo`, y los componentes de la Tarea 15 se importan solo desde las vistas. El Step 1 lo comprueba contra `main` y, si un nombre difiere, se cambia en ese archivo (o en la vista, para una prop) sin tocar la prueba. — por qué: evita que un cambio de nombre en 14 o 15 rompa quince archivos. — costo si me equivoco: media hora en el Step 1.
- T16-2. Decisión del plan: las pantallas de cuenta que no llevan la barra (`/registro`, `/entrar`, `/verificar-correo`, `/recuperar-contrasena`, `/terminos-pendientes`, `/crear-empresa`, `/sin-acceso`, `/invitacion/[token]`) viven en el grupo `(cuenta)` con su propio layout (tarjeta centrada y el pie legal de la Tarea 15, RF-SEG-026.CA1); `/perfil` vive en `(app)`. Se agregan dos rutas que el esquema no nombra: `/entrar/continuar` (calcula el destino después de Google o de verificar el correo y redirige) y `/sin-acceso` (los mensajes de empresa suspendida, por eliminar y membresía desactivada). — por qué: el destino depende de la sesión de la API y Better Auth solo sabe redirigir a una URL fija; los tres mensajes de estado no pueden mostrarse dentro de `(app)`, que llama a rutas de empresa que responden 403. — costo si me equivoco: mover dos páginas.
- T16-3. Decisión del plan: dos rutas nuevas de la API, `GET /api/v1/usuarios/yo/invitaciones` (invitaciones `pendiente` y vigentes al correo de la persona, de empresas `activa`) y `POST /api/v1/usuarios/yo/invitaciones/{invitacion_id}/aceptar` (Idem), con una revisión de Alembic al final de la cadena (lo permiten las Global Constraints, con esta nota) que crea dos funciones de puerta: `app.invitaciones_del_usuario()` (usa `app.usuario_actual()`, no recibe el usuario) y `app.reservar_invitacion_del_usuario(p_invitacion_id uuid, p_token_hash text) RETURNS boolean` (pone ese `token_hash` solo si la invitación es del correo de `app.usuario_actual()`, `pendiente` y vigente). La ruta de aceptar reserva un token aleatorio nuevo y llama a `aceptar_invitacion(sesion, token, correo, es_super_admin)` de la Tarea 12 con él, en la misma transacción: si la aceptación falla (límite, empresa suspendida) todo se deshace y el enlace del correo sigue sirviendo; si pasa, el enlace del correo deja de servir. Ambas funciones se suman a 07 §3.3.4 con `EXECUTE` solo para `abasto_api`. Aprueba 07. — por qué: 01 RF-PLAT-010.CA1 manda mostrar las invitaciones pendientes con "Aceptar" y la Tarea 12 solo acepta por token, que la base guarda como hash; sin esto la persona tendría que volver a su correo. — costo si me equivoco: una revisión que deshacer y "Aceptar" desaparece de `/crear-empresa` (la invitación se acepta desde el correo).
- T16-4. Decisión del plan: 01 RF-PLAT-003.CA6 ("No pudimos enviarte el correo…") se muestra donde la persona ya sabe que su cuenta existe: "Reenviar correo" de la pantalla "Revisa tu correo" y "Reenviar" de la entrada, que responden 500 `ERROR_INTERNO` de `/send-verification-email` cuando el adaptador lanza. En el registro y en la recuperación la pantalla es siempre la misma (RF-PLAT-001.CA3, RF-PLAT-005.CA1; la Tarea 14, decisión 14.4, responde igual) y la falla solo va al monitoreo. — por qué: avisar de una falla de envío en el registro o en la recuperación diría si la cuenta existe. — costo si me equivoco: ninguno en código; si el dueño de 01 quiere el mensaje en el registro, la Tarea 14 debe esperar el envío (una tarea).
- T16-5. Decisión del plan: esta tarea agrega a `servidor.ts` los ganchos de Google que la Tarea 14 le deja (su descripción y la decisión 14.13): (a) `socialProviders.google.mapProfileToUser` devuelve `{ emailVerified: false }` cuando el correo de Google es de un super-admin (`user.role = 'admin'`), con lo que Better Auth no vincula y redirige a `/entrar?error=account_not_linked` (RF-PLAT-002.CA7); `account.accountLinking` queda con su valor por defecto y sin `trustedProviders`, porque un proveedor de confianza vincularía aunque `emailVerified` sea falso; (b) `databaseHooks.account.create.before` (la Tarea 14 ya lo usa para anular los tokens; aquí se compone) llama a `alVincularGoogle`: si el proveedor es `google` y el usuario no tiene el correo verificado, borra su cuenta de contraseña y todas sus sesiones antes de vincular (RF-PLAT-002.CA3), y si es super-admin lanza el error que Better Auth traduce a `unable_to_link_account` (defensa en profundidad de (a)); (c) la vinculación del Google de un correo ya verificado es el comportamiento por defecto (RF-PLAT-002.CA2). `mensajeDeErrorGoogle("account_not_linked")` es el texto de CA7 y todo otro código es el de CA4. — por qué: la Tarea 14 dejó explícito que CA2, CA3 y CA7 son de esta tarea, y `mapProfileToUser` es la única forma de distinguir el rechazo del super-admin en el redirect. — costo si me equivoco: si la versión fijada no deja que `mapProfileToUser` pise `emailVerified`, `google.bd.test.ts` falla en CA7 con `unable_to_link_account`; entonces se muestra el texto de CA7 para ese código y se anota (una línea).
- T16-6. Decisión del plan: los enlaces de verificación son de un solo uso y el último que se pidió invalida los anteriores (RF-PLAT-003.CA3 y CA5), cosa que el token firmado de Better Auth no hace por sí solo. `enlaces_de_un_solo_uso.ts` guarda, al enviar, `sha256(token)` en `better_auth.verification` con `identifier = 'enlace-verificacion:<correo>'` (borrando el anterior) y `expiresAt = ahora + verificacion_correo_vigencia_horas`; el gancho `before` de `GET /verify-email` lo consume y, si no está o no coincide, redirige a `<callbackURL>?error=invalid_token` sin llamar a la verificación. `servidor.ts` envuelve `emailVerification.sendVerificationEmail` para registrar el enlace antes de enviar. — por qué: sin esto, un enlace usado o reemplazado seguiría verificando. — costo si me equivoco: quitar dos ganchos y los enlaces vuelven a ser válidos hasta vencer.
- T16-7. Decisión del plan: la contraseña de "Tu contraseña de Abasto cambió" se envía desde el servidor: tras restablecer, por `emailAndPassword.onPasswordReset` (que además marca `"emailVerified" = true`, RF-PLAT-005.CA2); tras cambiarla en el perfil, por `cambiarContrasena`. Los dos usan `enviarContrasenaCambiada(usuario)` de `contrasena_cambiada.ts` con la plantilla `contrasena_cambiada` de la Tarea 7 (`nombre`, `enlace_recuperar`). La contraseña actual se comprueba con `reautenticar(actual)` de la Tarea 14, no con `/change-password`, porque 14.3 traduce "contraseña incorrecta" a un 422 sin código propio y porque `reautenticar` cuenta el intento fallido hacia el bloqueo (14.8). — por qué: 06 RF-SEG-013.CA4 y RF-PLAT-006.CA4. — costo si me equivoco: si Better Auth no llama a `onPasswordReset`, `recuperacion.bd.test.ts` falla en el correo; se envía desde la acción (una función).
- T16-8. Decisión del plan: el registro desde una invitación (RF-PLAT-031.CA8, decisión T12-11) hace, en este orden: `POST /api/v1/invitaciones/consultar` (correo invitado, estado vigente); si ya existe un usuario con ese correo, responde `cuenta_existente` sin llamar a Better Auth ("No pudimos crear tu cuenta con ese correo. Si ya tienes una, usa «Entrar».", que no confirma nada a quien no tiene el enlace); `POST /sign-up/email`; `UPDATE better_auth."user" SET "emailVerified" = true` por el pool de `abasto_auth`; `POST /sign-in/email`; `POST /api/v1/invitaciones/aceptar`; activar la empresa. No llama a `POST /api/v1/registro`: la persona no recibe empresa propia. El correo de verificación que Better Auth envía con el registro (`sendOnSignUp`) sale igual y su enlace sirve una sola vez sobre un correo ya verificado. — por qué: sin sesión no se puede aceptar y la entrada exige correo verificado; el enlace de la invitación llegó a ese correo. — costo si me equivoco: un correo de verificación de más en ese flujo.
- T16-9. Decisión del plan: `/sin-acceso` lee `GET /api/v1/sesion` y muestra el texto de RF-PLAT-004.CA4, CA5 o CA6 según `empresa_activa.estado` o `empresa_no_disponible`, más "Abrir <empresa>" para cada otra empresa activa y "Cerrar sesión". Para `por_eliminar` la fecha `dd-mm-aaaa` sale del `detalle.eliminacion_programada_en` del 403 `EMPRESA_POR_ELIMINAR` de `GET /api/v1/membresias?limite=1`, porque `RespuestaSesion` no la trae. El nombre de una empresa de membresía desactivada sale de `better_auth.organization`. A los Administradores de una empresa `por_eliminar` se les muestra el mismo texto que a los demás; la pantalla de RF-PLAT-082.CA1 y "Seguridad › Acceso de soporte" son de B2 (T16-14). — por qué: CA4 a CA6 piden esos textos y RF-PLAT-080 y 082 aún no existen. — costo si me equivoco: cuando B2 agregue la fecha a la sesión, se cambia el origen del dato (una función).
- T16-10. Decisión del plan: `correo_contacto_plataforma` se lee de `CLAVES_AUTH.correo_contacto_plataforma` (D23; la Tarea 17 usa la misma clave y suma la clave al generador si falta; la semilla la trae nula por ser del fundador, 00 §8.6). `correoDeContacto()` devuelve ese valor y, si es nulo, `contacto@abasto.test` en los ambientes `local` y `ci`; en `pruebas` y `produccion` lanza `Falta la clave correo_contacto_plataforma en la configuración de la plataforma`. — por qué: ningún texto de cuenta puede decir "escríbenos a null", y en pruebas y producción el correo real lo carga el fundador por el panel de plataforma (B2). — costo si me equivoco: cambiar el valor local.
- T16-11. Decisión del plan: las cookies de las respuestas de Better Auth pasan a Next.js con `copiarCookies(respuesta, await cookies())` de la Tarea 14; las acciones de servidor llaman siempre a Better Auth con `llamarAuth` (14.5, la tasa corre solo en su enrutador) y a la API con `llamarApi`. Ninguna página ni acción devuelve un token al navegador; el `Idempotency-Key` se genera al dibujar el formulario (`crypto.randomUUID()` en el servidor, campo oculto `clave`), así que repetir el envío es el mismo intento; el token de invitación solo está en la URL que llegó por correo y ningún correo ni nombre va en una URL. — por qué: RF-ARQ-005.CA2, 07 RF-API-005 y 06 RF-SEG-025. — costo si me equivoco: ninguno.
- T16-12. Decisión del plan: el super-admin que entra va a `/plataforma`, como manda RF-PLAT-004.CA1; esa página es de B2, así que en B1 muestra el 404 de la web base. Nadie en B1 usa esa ruta. — por qué: no inventar una pantalla que B2 reemplazará. — costo si me equivoco: una línea en `destino.ts`.
- T16-13. Decisión del plan: textos que la especificación no fija y que esta tarea elige: "Te enviamos un enlace nuevo a <correo>." (reenviar), "Tu contraseña cambió. Ya puedes entrar con la nueva." (después de recuperar, en `/entrar?aviso=contrasena_cambiada`), "Escribe tu nombre, de 2 a 80 caracteres.", "Escribe un correo válido.", "Escribe el nombre de tu empresa, de 2 a 80 caracteres.", "Tu perfil cambió desde otra ventana. Recarga la página y vuelve a intentarlo." (412) y "Confirma tu identidad para eliminar tu cuenta." (reautenticación pedida). Los errores de la API con texto fijo en 01 (invitación, límite, baja) se muestran tal cual llegan en `error.mensaje`. — por qué: tuteo y sin jerga (00 §3.7). — costo si me equivoco: cambiar un texto.
- T16-14. Diferidos que agrega esta tarea (ya están en "Diferidos con motivo" del encabezado, marcados `(solo …)` porque esta tarea cumple el resto del CA; RF-PLAT-003.CA6 no es un diferido sino una decisión de 01 y no va en esa tabla): 01 RF-PLAT-002.CA2 (la salvedad de los últimos `recuperacion_reciente_dias_corridos` días tras un cambio de correo o un restablecimiento de 2FA; `usuario.correo_cambiado_en` y `segundo_factor_restablecido_en` los fijan RF-ADM-043 y 044, que son de B2 y B10) → B2; 01 RF-PLAT-004.CA4 y CA5 (ofrecer a los Administradores "Seguridad › Acceso de soporte" y la pantalla de RF-PLAT-082.CA1) → B2; 01 RF-PLAT-003.CA6 en el registro y la recuperación (T16-4) → decisión de 01, sin bloque. — por qué: dependen de funciones que nacen después. — costo si me equivoco: la prueba `test_cada_criterio_de_b1_tiene_prueba_o_diferido` de la Tarea 18 lo recuerda.
- T16-15. Decisión del plan: las pruebas de Vitest con base usan Better Auth de verdad (la instancia perezosa `obtenerAuth()` con el entorno que arma `levantarEntorno`), el buzón en una carpeta temporal y el Google simulado de la Tarea 14; la API se reemplaza por `crearApiFalsa()` (solo se simulan sus respuestas, con la forma de `RespuestaApi`). Playwright corre la pila real (web, API y Postgres local) con `workers: 1` y, por prueba, una IP simulada en `X-Forwarded-For`, porque las reglas de tasa de la Tarea 14 son por IP (5 registros por hora, 5 entradas por minuto) y el local no tiene proxy (14.7). El host de las pruebas es `http://localhost:3000` (`WEB_URL` y `BETTER_AUTH_URL`), el mismo de los enlaces del buzón, para que la cookie de la verificación sirva en la misma pestaña. — por qué: una corrida de tres navegadores supera el límite por IP. — costo si me equivoco: una cabecera de más en las pruebas.

**Interfaces:**
- Consumes:
  - Tarea 5: `app.buscar_invitacion`, la regla de que las funciones `SECURITY DEFINER` son exactamente 07 §3.3.4 (menos `FUNCIONES_PENDIENTES`), `app.espejo_usuario` (copia `terminos_version` y audita `usuario.terminos_aceptados`) y `app.registrar_ingreso`.
  - Tarea 7: `apps/web/src/lib/correo.ts` (`enviarCorreoDeCuenta(mensaje, config?)`, `ErrorEnvioCorreo`, plantillas `verificacion`, `recuperacion`, `ya_tienes_cuenta` y `contrasena_cambiada` con los campos `nombre` y `enlace_recuperar`); el formato del buzón (`.json` con `asunto`, `destinatario`, `enlaces`); los asuntos "Confirma tu correo en Abasto", "Crea una contraseña nueva en Abasto", "Ya tienes una cuenta en Abasto" y "Tu contraseña de Abasto cambió".
  - Tarea 8: `contexto_de_usuario`, `exigir_permiso` con la acción `cuenta.propia` (aquí `Accion.CUENTA_PROPIA`; se usa el nombre de `main`), la exención de `TERMINOS_PENDIENTES` de `GET /api/v1/sesion`, `aceptar_terminos` y `eliminar`.
  - Tarea 9: `con_idempotencia(contexto_de_usuario)`.
  - Tarea 10: `GET /api/v1/sesion` (`RespuestaSesion`, sus campos exactos), `POST /api/v1/sesion/empresa_activa`, `POST /api/v1/usuarios/yo/aceptar_terminos`, `PATCH /api/v1/usuarios/yo`, `POST /api/v1/usuarios/yo/eliminar`, `POST /api/v1/registro` (`nombre_fantasia`), la fixture `cuentas` y `Persona`.
  - Tarea 12: `POST /api/v1/invitaciones/consultar` (`TokenInvitacion` → `InvitacionPublica`: `correo`, `rol`, `empresa_nombre`, `invitada_por_nombre`, `vence_en`; 409 `INVITACION_NO_VIGENTE`), `POST /api/v1/invitaciones/aceptar` (201 `InvitacionAceptada`: `membresia`, `empresa_id`), `aceptar_invitacion(sesion, token, correo_de_la_sesion, es_super_admin)` de `equipo/invitaciones.py`, `InvitacionAceptada` de `esquemas/equipo.py`, los textos de `equipo/mensajes.py`, y `GET /api/v1/membresias` (para el sondeo de T16-9).
  - Tarea 14: `llamarAuth(ruta, { metodo?, cuerpo?, cabeceras })` y `copiarCookies(respuesta, destino)` de `lib/auth/manejador.ts`; `obtenerAuth()` de `servidor.ts` (`{ auth, config, dependencias: { pool } }`, con `config.google` nulo o no); `sesionActual(): Promise<SesionWeb | null>` de `sesion.ts` (`authUserId`, `correo`, `nombre`, `empresaActivaId`, `esSuperAdmin`); `reautenticar(contrasena)` de `acciones.ts` (`ResultadoReautenticacion`); `llamarApi(ruta, { metodo, cuerpo, idempotencia, revision })` de `lib/api.ts` (`RespuestaApi<T>` con `ok`, `estado`, `datos` o `error: { codigo, mensaje, detalle, campos }`); `CLAVES_AUTH`; `problemaDeContrasena(contrasena, correo)` de `contrasena.ts`; las rutas de `RUTAS_PERMITIDAS` (`/sign-up/email`, `/sign-in/email`, `/sign-in/social`, `/callback/google`, `/sign-out`, `/verify-email`, `/send-verification-email`, `/request-password-reset`, `/reset-password/:token`, `/reset-password`, `/organization/set-active`); el registro que responde siempre `{"estado": "revisa_tu_correo"}` y exige `acepta_terminos: true` (14.4, 14.15); el formato único de error con `CREDENCIALES_INVALIDAS`, `CORREO_NO_VERIFICADO`, `DEMASIADAS_SOLICITUDES` y `VALIDACION`; `autoSignInAfterVerification` (14.21); el cierre de las otras sesiones al cambiar la contraseña (14.22); `onAPIError.errorURL` = `<web>/entrar` (14.2); y los ayudantes `instanciaDePrueba`, `pedir`, `cookieDe`, `registrarYVerificar`, `superAdmin`, `consulta`, `ipDePrueba` y `simularGoogle` de `lib/auth/pruebas/`, con `npm run prueba:bd`.
  - Tarea 15: `Boton`, `Campo`, `Formulario`, `Aviso` y `Dialogo` de `apps/web/src/componentes/`; el pie legal (`PieLegal`, o el layout raíz si ahí lo puso); las variables CSS de la paleta de `globals.css`; las páginas `/terminos`, `/privacidad` e `/inicio`; la barra con el nombre de la empresa activa.
  - B0: `RespuestaLista` y `Pagina` de `abasto_api/paginacion.py`, `ErrorAbasto`, `CodigoError`, `Instante`, `ModeloSalida`, `generar_contrato` y `npm run tipos:api -w apps/web`, el patrón de pruebas de Playwright de `pruebas_e2e/pruebas/base.spec.ts`.
- Produces:
  - `esquemas/invitaciones_del_usuario.py`: `class InvitacionDelUsuario(ModeloSalida)`: `id: UUID`, `empresa_id: UUID`, `empresa_nombre: str`, `rol: Literal["administrador", "comprador", "encargado_sucursal"]`, `invitada_por_nombre: str | None`, `vence_en: Instante`.
  - Rutas (bajo `/api/v1`, `exigir_permiso(Accion.CUENTA_PROPIA)`, `contexto_de_usuario`): `GET /usuarios/yo/invitaciones` → 200 `RespuestaLista[InvitacionDelUsuario]` (`pagina = {limite: n, siguiente_cursor: None, total: n}`; ordenadas por `creado_en`); `POST /usuarios/yo/invitaciones/{invitacion_id}/aceptar` (Idem) → 201 `InvitacionAceptada` con `Location: /api/v1/sesion`; 409 `INVITACION_NO_VIGENTE` si no es de su correo o no está vigente.
  - Funciones de puerta: `app.invitaciones_del_usuario() RETURNS TABLE (invitacion_id uuid, empresa_id uuid, empresa_nombre text, rol text, invitada_por_nombre text, vence_en timestamptz)` y `app.reservar_invitacion_del_usuario(p_invitacion_id uuid, p_token_hash text) RETURNS boolean`; dueño `abasto_puerta`, `SECURITY DEFINER`, `SET search_path = ''`, `EXECUTE` revocado a `PUBLIC` y otorgado solo a `abasto_api`.
  - `lib/cuenta/dependencias.ts`: `urlWeb(): string`, `correoDeContacto(): string`, `registrarError(error: unknown, contexto: string): void` (a Sentry sin datos personales), `cabecerasActuales(): Promise<Headers>`, `llamarApiPublica<T>(ruta: string, cuerpo: unknown): Promise<RespuestaApi<T>>` (de `api_publica.ts`: `fetch` a `config.urlApi + ruta` sin `Authorization`, con `X-Abasto-Solicitud`, `cache: "no-store"`) y los re-exports de T16-1; `type SesionApi = components["schemas"]["RespuestaSesion"]`.
  - `lib/cuenta/mensajes.ts`: `MENSAJES` con todos los textos de este capítulo (los literales están en las pruebas); `etiquetaDeRol(rol: string): string` ("Administrador", "Comprador", "Encargado de sucursal").
  - `lib/cuenta/reglas.ts`: `normalizarCorreo(valor: string): string`; `type ErroresCampos = Partial<Record<string, string>>`; `validarRegistro(datos: { nombre: string; correo: string; contrasena: string; terminos: boolean }): ErroresCampos` (campos `nombre`, `correo`, `contrasena`, `terminos`; usa `problemaDeContrasena`); `validarNombre(valor: string): string | null`; `validarNombreEmpresa(valor: string): string | null`; `LARGO_NOMBRE = { min: 2, max: 80 }`.
  - `lib/cuenta/destino.ts`: `destinoTrasEntrar(sesion: SesionApi): string`. `lib/cuenta/clasificar.ts`: `clasificarErrorDeEntrada(estado: number, codigo: string | undefined): "credenciales_invalidas" | "correo_no_verificado" | "demasiadas_solicitudes" | "error"`; `mensajeDeErrorGoogle(codigo: string | null): string`; `mensajeDeErrorDeInvitacion(error: { codigo: string; mensaje: string }): string | null`. `lib/cuenta/acceso.ts`: `formatoFecha(iso: string): string`; `mensajeDeAcceso(entrada: { tipo: "suspendida" | "por_eliminar" | "membresia_desactivada"; empresa: string; contacto: string; fechaEliminacion?: string }): string`; `leerAcceso(): Promise<{ mensaje: string; otrasEmpresas: Array<{ empresa_id: string; nombre_fantasia: string }> } | null>`.
  - `lib/cuenta/contacto.ts`: `elegirCorreoDeContacto(opciones: { ambiente: Ambiente; valor: string | null }): string` (T16-10).
  - Vistas (componentes puros, sin hooks; las pruebas de `vistas.test.tsx` fijan sus props): `VistaRegistro({ estado, clave, googleConfigurado, accion, correoInvitado?, tokenInvitacion? })`, `VistaRevisaTuCorreo({ correo, mensaje, accion })`, `VistaEntrar({ estado, clave, googleConfigurado, accion, accionReenviar?, accionGoogle?, aviso, errorGoogle })`, `VistaVerificarCorreo({ mensaje, accion })`, `VistaRecuperar({ modo: "pedir" | "nueva" | "invalido", estado, clave, accion, token })`, `VistaTerminosPendientes({ clave, mensaje, accion, accionSalir })`, `VistaCrearEmpresa({ invitaciones, estado, clave, accionCrear, accionAceptar, accionSalir })`, `VistaSinAcceso({ mensaje, otrasEmpresas, accionAbrir, accionSalir })`, `VistaInvitacion({ token, invitacion, sesion, googleConfigurado, accionGoogle, accionAceptar, accionSalir, mensaje, clave })` y `VistaPerfil({ perfil, claves: { nombre, contrasena, eliminar }, estados, acciones: { nombre, contrasena, eliminar, crearContrasena, volverAEntrarConGoogle, salir }, confirmandoEliminar })`; `estado` es `{ errores: ErroresCampos; valores: Record<string, string>; mensaje: string | null; reenviarA?: string }`.
  - `lib/cuenta/sesion_web.ts`: `leerSesionWeb(): Promise<SesionApi | null>`; `activarEmpresa(empresaId: string): Promise<SesionApi>` (`/organization/set-active` y `POST /api/v1/sesion/empresa_activa`); `resolverDestino(): Promise<string>` (sin sesión `"/entrar"`; con términos pendientes `"/terminos-pendientes"` sin activar nada; si no hay empresa activa y hay sugerida, la activa; después `destinoTrasEntrar`; si activar falla con un 403 de la API, `"/sin-acceso"`).
  - `lib/cuenta/registro.ts`: `type EntradaRegistro = { nombre: string; correo: string; contrasena: string; terminos: boolean }`; `type ResultadoRegistro = { estado: "revisa_tu_correo"; correo: string } | { estado: "errores"; errores: ErroresCampos } | { estado: "demasiadas_solicitudes"; mensaje: string }`; `registrarConCorreo(entrada: EntradaRegistro): Promise<ResultadoRegistro>`; `reenviarVerificacion(correo: string): Promise<{ estado: "enviado"; mensaje: string } | { estado: "correo_no_enviado"; mensaje: string } | { estado: "demasiadas_solicitudes"; mensaje: string }>`.
  - `lib/cuenta/entrada.ts`: `type ResultadoEntrada = { estado: "ok"; destino: string } | { estado: "credenciales_invalidas"; mensaje: string } | { estado: "correo_no_verificado"; correo: string; mensaje: string } | { estado: "demasiadas_solicitudes"; mensaje: string }`; `entrarConCorreo(entrada: { correo: string; contrasena: string }): Promise<ResultadoEntrada>`; `cerrarSesion(): Promise<void>`; `iniciarGoogle(destino: string): Promise<string>` (URL de Google que devuelve `/sign-in/social`, con `errorCallbackURL = "/entrar"`).
  - `lib/cuenta/recuperacion.ts`: `pedirRecuperacion(correo: string): Promise<{ mensaje: string }>` (siempre el mismo texto); `type ResultadoRecuperacion = { estado: "ok" } | { estado: "errores"; errores: ErroresCampos } | { estado: "enlace_invalido"; mensaje: string }`; `aplicarRecuperacion(entrada: { token: string; contrasena: string }): Promise<ResultadoRecuperacion>`.
  - `lib/cuenta/terminos.ts`: `aceptarTerminos(clave: string): Promise<{ estado: "ok"; destino: string } | { estado: "error"; mensaje: string }>`.
  - `lib/cuenta/empresa.ts`: `type InvitacionPendiente = components["schemas"]["InvitacionDelUsuario"]`; `invitacionesPendientes(): Promise<InvitacionPendiente[]>`; `crearMiEmpresa(entrada: { nombre: string; clave: string }): Promise<{ estado: "ok"; destino: string } | { estado: "errores"; errores: ErroresCampos } | { estado: "ya_tiene_empresa"; destino: string } | { estado: "error"; mensaje: string }>`; `aceptarInvitacionPendiente(entrada: { invitacionId: string; clave: string }): Promise<{ estado: "ok"; destino: string } | { estado: "error"; mensaje: string }>`.
  - `lib/cuenta/invitacion.ts`: `type VistaInvitacion = { estado: "vigente"; invitacion: components["schemas"]["InvitacionPublica"] } | { estado: "no_sirve"; mensaje: string }`; `verInvitacion(token: string): Promise<VistaInvitacion>`; `estadoParaSesion(invitacion: InvitacionPublica, correoDeLaSesion: string | null): { estado: "sin_sesion" } | { estado: "puede_aceptar" } | { estado: "correo_no_coincide"; mensaje: string }`; `aceptarConSesion(entrada: { token: string; clave: string }): Promise<{ estado: "ok"; destino: string } | { estado: "error"; mensaje: string }>`; `registrarDesdeInvitacion(entrada: { token: string; nombre: string; contrasena: string; terminos: boolean }): Promise<{ estado: "ok"; destino: string } | { estado: "errores"; errores: ErroresCampos } | { estado: "cuenta_existente"; mensaje: string } | { estado: "error"; mensaje: string }>`.
  - `lib/cuenta/perfil.ts`: `type Perfil = { nombre: string; correo: string; revision: number; textoCorreo: string; metodos: string[]; tieneContrasena: boolean; empresas: Array<{ nombre: string; rol: string }>; enlaceAvisos: string }`; `cargarPerfil(): Promise<Perfil | null>`; `cambiarNombre(entrada: { nombre: string; revision: number; clave: string }): Promise<{ estado: "ok"; nombre: string; revision: number } | { estado: "errores"; errores: ErroresCampos } | { estado: "desactualizado"; mensaje: string }>`; `cambiarContrasena(entrada: { actual: string; nueva: string }): Promise<{ estado: "ok" } | { estado: "errores"; errores: ErroresCampos } | { estado: "contrasena_actual_incorrecta"; mensaje: string } | { estado: "bloqueada"; mensaje: string }>`; `eliminarMiCuenta(entrada: { contrasena: string | null; clave: string }): Promise<{ estado: "eliminada" } | { estado: "contrasena_incorrecta"; mensaje: string } | { estado: "reautenticacion_requerida"; mensaje: string } | { estado: "rechazada"; mensaje: string }>`; `crearContrasenaPorCorreo(): Promise<{ mensaje: string }>`.
  - `lib/auth/enlaces_de_un_solo_uso.ts`: `registrarEnlaceDeVerificacion(pool: Pool, correo: string, token: string, vigenciaHoras: number): Promise<void>`; `consumirEnlaceDeVerificacion(pool: Pool, token: string): Promise<"vigente" | "no_sirve">` (decodifica sin verificar el `email` del JWT de Better Auth, que verifica él después). `lib/auth/google_vinculos.ts`: `esSuperAdminPorCorreo(pool: Pool, correo: string): Promise<boolean>`; `alVincularGoogle(pool: Pool, cuenta: { userId: string; providerId: string }): Promise<void>`. `lib/auth/contrasena_cambiada.ts`: `enviarContrasenaCambiada(usuario: { email: string; name: string }): Promise<void>`.
  - Nombres accesibles que usan las pruebas de Playwright de esta y de la Tarea 17: `/registro`: campos "Nombre", "Correo", "Contraseña", casilla "Acepto los Términos y la Política de privacidad" y botón "Crear cuenta"; `/entrar`: "Correo", "Contraseña" y botón "Entrar"; `/crear-empresa`: campo "Nombre de tu empresa" y botón "Crear mi empresa"; `/recuperar-contrasena`: "Correo" y "Enviar enlace", y con `?token=` "Contraseña nueva" y "Guardar contraseña"; en `/perfil`, el botón "Cerrar sesión".

- [ ] **Step 1: Confirmar las interfaces de las Tareas 7, 14 y 15 y crear el adaptador**

Run: `grep -n "export" apps/web/src/lib/auth/manejador.ts apps/web/src/lib/auth/sesion.ts apps/web/src/lib/auth/acciones.ts apps/web/src/lib/api.ts apps/web/src/lib/correo.ts | grep -E "llamarAuth|copiarCookies|sesionActual|reautenticar|llamarApi|enviarCorreoDeCuenta|ErrorEnvioCorreo"; grep -n "export" apps/web/src/lib/auth/servidor.ts | grep obtenerAuth; grep -n "correo_contacto_plataforma\|terminos_version_vigente" apps/web/src/lib/auth/claves_auth.generado.ts; ls apps/web/src/componentes; grep -n "\-\-" apps/web/src/app/globals.css | head -20`

Se anotan los nombres reales. Si alguno difiere de T16-1, se corrige solo `dependencias.ts` (y las props en las vistas). Si `claves_auth.generado.ts` no trae `correo_contacto_plataforma` y la Tarea 17 aún no lo sumó, se agrega la clave a `CLAVES` de `infra/local/claves_auth.py` y se corre `uv run python -m infra.local.claves_auth --escribir` (queda `correo_contacto_plataforma: null as string | null`; la prueba de `calidad` de la Tarea 14 sigue exigiendo que coincida con la semilla).

`apps/web/src/lib/cuenta/contrato.test.ts`:

```ts
import { expect, test } from "vitest";

import * as dependencias from "./dependencias";

test("RF-PLAT-001.CA1 · el adaptador exporta lo que usan las pantallas de cuenta", () => {
  expect(Object.keys(dependencias).sort()).toEqual([
    "CLAVES_AUTH", "ErrorEnvioCorreo", "cabecerasActuales", "copiarCookies", "correoDeContacto", "enviarCorreoDeCuenta", "llamarApi",
    "llamarApiPublica", "llamarAuth", "obtenerAuth", "reautenticar", "registrarError", "sesionActual", "urlWeb",
  ]);
  for (const [nombre, valor] of Object.entries(dependencias)) expect(valor, nombre).toBeDefined();
  expect(dependencias.CLAVES_AUTH).toMatchObject({ contrasena_largo_min: 10, terminos_version_vigente: "1", verificacion_correo_vigencia_horas: 24, recuperacion_contrasena_vigencia_minutos: 60 });
});
```

- [ ] **Step 2: Ver que falla**

Run: `npm run prueba -w apps/web -- src/lib/cuenta/contrato.test.ts`
Expected: `Failed to resolve import "./dependencias"`.

- [ ] **Step 3: Escribir `dependencias.ts`**

Re-exporta de `main` lo de T16-1 y define `urlWeb()` (`obtenerAuth().config.urlWeb`), `correoDeContacto()` (T16-10), `registrarError(error, contexto)` (`Sentry.captureException(error, { tags: { contexto } })` de `@sentry/nextjs`, sin cuerpo ni correos), `cabecerasActuales()` (`await headers()` de `next/headers`) y `llamarApiPublica` (en `api_publica.ts`). Después: `npm run prueba -w apps/web -- src/lib/cuenta/contrato.test.ts` en verde (1 passed).

**Parte A · API de las invitaciones de la persona**

- [ ] **Step 4: Escribir las pruebas que fallan**

`apps/api/pruebas/cuentas/test_invitaciones_del_usuario.py`:

```python
import hashlib

import pytest

def hash_de(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()

def invitar(cuentas, empresa_id, quien, correo: str, rol: str = "comprador", *, token: str):
    return cuentas.valor(
        "INSERT INTO abasto.invitacion (empresa_id, correo, rol, vence_en, token_hash, invitada_por) "
        "VALUES (%(e)s, %(c)s, %(r)s, now() + interval '7 days', %(h)s, %(q)s) RETURNING id",
        e=empresa_id, c=correo, r=rol, h=hash_de(token), q=quien.usuario_id)

RUTA = "/api/v1/usuarios/yo/invitaciones"

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-010.CA1")
def test_lista_solo_las_invitaciones_vigentes_a_mi_correo(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba"); a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba"); c = cuentas.empresa(carla, "Comercial Prueba SpA")
    dario = cuentas.persona("dario@abasto.test", "Darío Prueba"); d = cuentas.empresa(dario, "Distribuidora Prueba SpA")
    eva = cuentas.persona("eva@abasto.test", "Eva Prueba"); e = cuentas.empresa(eva, "Eléctrica Prueba SpA")
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    primera = invitar(cuentas, a, ana, "beto@abasto.test", "comprador", token="t-a")
    segunda = invitar(cuentas, c, carla, "beto@abasto.test", "administrador", token="t-c")
    invitar(cuentas, a, ana, "otra@abasto.test", token="t-otra")                                  # de otra persona
    vencida = invitar(cuentas, d, dario, "beto@abasto.test", token="t-d")
    cuentas.ejecutar("UPDATE abasto.invitacion SET vence_en = now() - interval '1 minute' WHERE id = %(i)s", i=vencida)
    invitar(cuentas, e, eva, "beto@abasto.test", token="t-e")
    cuentas.ejecutar("UPDATE abasto.empresa SET estado = 'suspendida', motivo_suspension = 'falta_de_pago', suspendida_en = now() WHERE id = %(e)s", e=e)
    r = cuentas.cliente.get(RUTA, headers=cuentas.cabeceras(beto))
    assert r.status_code == 200
    assert [(d["id"], d["empresa_nombre"], d["rol"], d["invitada_por_nombre"]) for d in r.json()["datos"]] == [
        (str(primera), "Ferretería Prueba Uno SpA", "comprador", "Ana Prueba"), (str(segunda), "Comercial Prueba SpA", "administrador", "Carla Prueba")]
    assert set(r.json()["datos"][0]) == {"id", "empresa_id", "empresa_nombre", "rol", "invitada_por_nombre", "vence_en"}
    assert r.json()["pagina"] == {"limite": 2, "siguiente_cursor": None, "total": 2}

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-010.CA1")
def test_la_lista_exige_sesion(cuentas) -> None:
    r = cuentas.cliente.get(RUTA)
    assert (r.status_code, r.json()["error"]["codigo"]) == (401, "NO_AUTENTICADO")

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-031.CA3")
def test_aceptar_por_id_crea_la_membresia_y_gasta_el_enlace(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba"); a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    inv = invitar(cuentas, a, ana, "beto@abasto.test", "comprador", token="t-a")
    r = cuentas.cliente.post(f"{RUTA}/{inv}/aceptar", headers=cuentas.cabeceras(beto))
    assert (r.status_code, r.json()["empresa_id"], r.headers["Location"]) == (201, str(a), "/api/v1/sesion")
    assert tuple(cuentas.fila("SELECT rol, estado FROM abasto.membresia WHERE empresa_id = %(e)s AND usuario_id = %(u)s", e=a, u=beto.usuario_id)) == ("comprador", "activa")
    assert cuentas.valor("SELECT estado FROM abasto.invitacion WHERE id = %(i)s", i=inv) == "aceptada"
    assert cuentas.valor("SELECT token_hash FROM abasto.invitacion WHERE id = %(i)s", i=inv) != hash_de("t-a")
    assert cuentas.cliente.post("/api/v1/invitaciones/consultar", json={"token": "t-a"}).status_code == 409

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-031.CA2")
def test_aceptar_la_invitacion_de_otra_persona_no_cambia_nada(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba"); a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    cuentas.persona("beto@abasto.test", "Beto Prueba"); carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    inv = invitar(cuentas, a, ana, "beto@abasto.test", "comprador", token="t-a")
    r = cuentas.cliente.post(f"{RUTA}/{inv}/aceptar", headers=cuentas.cabeceras(carla))
    assert (r.status_code, r.json()["error"]["codigo"]) == (409, "INVITACION_NO_VIGENTE")
    assert tuple(cuentas.fila("SELECT estado, token_hash FROM abasto.invitacion WHERE id = %(i)s", i=inv)) == ("pendiente", hash_de("t-a"))
    assert cuentas.valor("SELECT count(*) FROM abasto.membresia WHERE empresa_id = %(e)s", e=a) == 1

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-031.CA6")
def test_aceptar_con_el_cupo_lleno_deja_el_enlace_del_correo_sirviendo(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba"); a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    cuentas.miembro(a, cuentas.persona("carla@abasto.test", "Carla Prueba"), "comprador")          # Gratis: limite_usuarios = 2
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    inv = invitar(cuentas, a, ana, "beto@abasto.test", "comprador", token="t-a")
    r = cuentas.cliente.post(f"{RUTA}/{inv}/aceptar", headers=cuentas.cabeceras(beto))
    assert (r.status_code, r.json()["error"]["codigo"]) == (409, "LIMITE_PLAN_EXCEDIDO")
    assert tuple(cuentas.fila("SELECT estado, token_hash FROM abasto.invitacion WHERE id = %(i)s", i=inv)) == ("pendiente", hash_de("t-a"))
    assert cuentas.cliente.post("/api/v1/invitaciones/consultar", json={"token": "t-a"}).status_code == 200
```

`apps/api/pruebas/migraciones/test_invitaciones_del_usuario.py`:

```python
@pytest.mark.bd
@pytest.mark.criterio("RF-BD-007.CA1")
@pytest.mark.parametrize("firma", ["app.invitaciones_del_usuario()", "app.reservar_invitacion_del_usuario(uuid, text)"])
def test_funcion_de_puerta_de_invitaciones_del_usuario(cuentas, firma: str) -> None:
    fila = cuentas.fila(
        "SELECT p.prosecdef, pg_get_userbyid(p.proowner), p.proconfig, has_function_privilege('public', p.oid, 'EXECUTE'), "
        "has_function_privilege('abasto_api', p.oid, 'EXECUTE'), has_function_privilege('abasto_worker', p.oid, 'EXECUTE'), "
        "has_function_privilege('abasto_auth', p.oid, 'EXECUTE') FROM pg_proc p WHERE p.oid = %(f)s::regprocedure", f=firma)
    assert tuple(fila) == (True, "abasto_puerta", ['search_path=""'], False, True, False, False)
```

(El archivo importa `pytest`, `hashlib` y la fixture `cuentas` como los demás de `apps/api/pruebas/`.)

- [ ] **Step 5: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/cuentas/test_invitaciones_del_usuario.py apps/api/pruebas/migraciones/test_invitaciones_del_usuario.py -v`
Expected: los cinco de rutas con `404` (la ruta no existe) y los dos de migración con `psycopg.errors.UndefinedFunction` (`function app.invitaciones_del_usuario() does not exist`).

- [ ] **Step 6: Escribir la revisión, las rutas y los textos de 07**

- Revisión de Alembic `invitaciones_del_usuario` (`down_revision` = la cabeza que da `uv run alembic -c apps/api/alembic.ini heads` justo antes de unir; si cambió al rebasar, se vuelve a apuntar `down_revision` (D43)). `upgrade`: `app.invitaciones_del_usuario()` `LANGUAGE sql STABLE` = `SELECT i.id, i.empresa_id, e.nombre_fantasia, i.rol, u.nombre, i.vence_en FROM abasto.usuario yo JOIN abasto.invitacion i ON lower(i.correo::text) = lower(yo.correo::text) JOIN abasto.empresa e ON e.id = i.empresa_id LEFT JOIN abasto.usuario u ON u.id = i.invitada_por WHERE yo.id = app.usuario_actual() AND i.estado = 'pendiente' AND i.vence_en > now() AND e.estado = 'activa' ORDER BY i.creado_en, i.id`; `app.reservar_invitacion_del_usuario` `LANGUAGE plpgsql` con `UPDATE abasto.invitacion i SET token_hash = p_token_hash FROM abasto.usuario yo WHERE yo.id = app.usuario_actual() AND i.id = p_invitacion_id AND lower(i.correo::text) = lower(yo.correo::text) AND i.estado = 'pendiente' AND i.vence_en > now() AND (SELECT estado FROM abasto.empresa WHERE id = i.empresa_id) = 'activa'; RETURN FOUND;`. Las dos `SECURITY DEFINER`, `OWNER TO abasto_puerta`, `SET search_path = ''`, `REVOKE ALL … FROM PUBLIC` y `GRANT EXECUTE … TO abasto_api`; `GRANT UPDATE (token_hash) ON abasto.invitacion TO abasto_puerta` con su fila en `infra/sql/matriz_grants.csv` solo si `main` no la tiene. `downgrade` borra las funciones (y el `GRANT` si lo puso).
- `esquemas/invitaciones_del_usuario.py` y `rutas/invitaciones_del_usuario.py` (Interfaces). La lista abre `abrir_transaccion(solicitud, contexto)` y llama a `app.invitaciones_del_usuario()`. La ruta de aceptar copia el patrón de `POST /invitaciones/aceptar` de la Tarea 12 (mismas dependencias de contexto e idempotencia, mismo `Location`, misma lectura de `correo` del usuario y de `es_super_admin`) y solo cambia el origen del token: antes de `aceptar_invitacion` genera `secrets.token_urlsafe(32)`, ejecuta `SELECT app.reservar_invitacion_del_usuario(:id, :hash)` con `hash_de_token(token)` y, si devuelve falso, lanza `ErrorAbasto(CodigoError.INVITACION_NO_VIGENTE)` con el mensaje de la Tarea 12. `aplicacion.py` incluye el enrutador.
- En 07: §3.3.4, dos filas (`app.invitaciones_del_usuario()`: "Pantalla «Crear mi empresa» (01 RF-PLAT-010.CA1)", `abasto_api`; `app.reservar_invitacion_del_usuario(p_invitacion_id uuid, p_token_hash text)`: "Aceptar una invitación sin su token (01 RF-PLAT-010.CA1)", `abasto_api`); RF-API-008, dos filas (`GET /api/v1/usuarios/yo/invitaciones` U y `POST /api/v1/usuarios/yo/invitaciones/{id}/aceptar` U, Idem), citando T16-3.
- Después: `uv run python -m abasto_api.contrato exportar` y `npm run tipos:api -w apps/web`, y en `esquema.test-d.ts` un `expectTypeOf<components["schemas"]["InvitacionDelUsuario"]["rol"]>().toEqualTypeOf<"administrador" | "comprador" | "encargado_sucursal">()`.

- [ ] **Step 7: Ver que pasan**

Run: `uv run pytest apps/api/pruebas/cuentas/test_invitaciones_del_usuario.py apps/api/pruebas/migraciones/test_invitaciones_del_usuario.py -v && uv run python -m abasto_api.contrato verificar && npm run tipos:api -w apps/web && git diff --exit-code apps/web/src/api/esquema.d.ts && uv run alembic -c apps/api/alembic.ini heads`
Expected: `7 passed`, `verificar` sin mensaje, el diff vacío y una sola cabeza de Alembic. La prueba de igualdad de funciones `SECURITY DEFINER` de la Tarea 5 sigue en verde porque 07 §3.3.4 trae las dos filas.

- [ ] **Step 8: Commit de la parte A**

```bash
git add apps/api apps/web/src/api infra/sql/matriz_grants.csv docs/requerimientos/07-modelo-de-datos-y-api.md apps/web/src/lib/cuenta/dependencias.ts apps/web/src/lib/cuenta/api_publica.ts apps/web/src/lib/cuenta/contrato.test.ts apps/web/src/lib/auth/claves_auth.generado.ts infra/local/claves_auth.py
git commit -m "feat(api): invitaciones pendientes de la persona y aceptación por id"
```

**Parte B · Reglas, textos y destinos (sin base)**

- [ ] **Step 9: Escribir las pruebas que fallan**

`apps/web/src/lib/cuenta/pruebas/api_falsa.ts` (ayuda de pruebas, se escribe junto con las pruebas): `type LlamadaApi = { metodo: string; ruta: string; cuerpo: unknown; idempotencia?: string; revision?: number }`; `ok<T>(datos: T, estado = 200): RespuestaApi<T>`; `falla(estado: number, codigo: string, mensaje: string, detalle: Record<string, unknown> = {}): RespuestaApi<never>`; `empresaActiva(estado: "activa" | "suspendida" | "por_eliminar", rol = "administrador")` (la `EmpresaActiva` de la Tarea 10 de "Ferretería Prueba Uno SpA", id `11111111-1111-4111-8111-111111111111`, plan `gratis`, `limites` 1/2/5000 y `uso` 1/1/0); `sesionDeApi(cambios: Partial<SesionApi> = {}): SesionApi` (usuario "ana@abasto.test", sin empresa, `terminos_version_vigente: "1"`); `crearApiFalsa()` con `llamadas: LlamadaApi[]`, `errores: unknown[]`, `reautenticacion: "ok" | "contrasena_incorrecta" | "bloqueada" | "sin_contrasena"`, y `reautenticaciones: string[]` (las contraseñas que recibió `reautenticar`), `reautenticar(contrasena)` (devuelve `{ ok: true, reautenticadoEn: new Date() }` o `{ ok: false, motivo }` según `reautenticacion`, y guarda la contraseña), `responder(metodo, ruta, respuesta | ((cuerpo) => respuesta | Promise<respuesta>) | Array<respuesta>)` (un arreglo se consume en orden y repite el último; una ruta sin respuesta lanza `Error("Sin respuesta para <metodo> <ruta>")`), y `llamarApi` y `llamarApiPublica` que guardan cada llamada. `crearApiFalsa()` deja la instancia como la actual (`apiActual()`). `next_falso.ts`: `crearJar()` con `get(nombre)`, `set(nombre, valor, opciones)`, `delete(nombre)`, `nombres()`, `tieneSesion()` (algún nombre que termina en `session_token`) y `cabecera()` (`cookie:`), e `instalarNextFalso(jar, ip)` que da el módulo falso de `next/headers` (`cookies()` el jar; `headers()` con `cookie`, `x-forwarded-for` = `ip` y `origin`). Cada archivo de prueba importa de `vitest`, de `./pruebas/api_falsa`, `./pruebas/next_falso` y `./pruebas/entorno` lo que usa, y del módulo que prueba; los de lógica con llamadas a la API empiezan con:

```ts
vi.mock("./dependencias", async (importOriginal) => {
  const real = await importOriginal<typeof import("./dependencias")>();
  const { apiActual } = await import("./pruebas/api_falsa");
  return { ...real, llamarApi: (...a: Parameters<typeof real.llamarApi>) => apiActual().llamarApi(...a), llamarApiPublica: (...a: Parameters<typeof real.llamarApiPublica>) => apiActual().llamarApiPublica(...a), reautenticar: (c: string) => apiActual().reautenticar(c), registrarError: (e: unknown) => apiActual().errores.push(e) };
});
vi.mock("next/headers", async () => (await import("./pruebas/next_falso")).moduloNextHeaders());
```

`apps/web/src/lib/cuenta/reglas.test.ts`:

```ts
import { describe, expect, test } from "vitest";

import { normalizarCorreo, validarNombre, validarNombreEmpresa, validarRegistro } from "./reglas";

const BASE = { nombre: "Ana Prueba", correo: "ana@abasto.test", contrasena: "clave-de-prueba-1", terminos: true };
const CONTRASENA = "Tu contraseña debe tener al menos 10 caracteres y no puede ser tu correo.";

test("RF-PLAT-001.CA1 · el correo va en minúsculas y sin espacios y un registro válido no trae errores", () => {
  expect(normalizarCorreo("  Ana@Abasto.Test ")).toBe("ana@abasto.test");
  expect(validarRegistro({ ...BASE, correo: " Ana@Abasto.Test " })).toEqual({});
});

test.each([
  ["nueve caracteres", { contrasena: "abcdefghi" }, CONTRASENA],
  ["igual al correo", { correo: "pablo.perez@abasto.test", contrasena: "pablo.perez@abasto.test" }, CONTRASENA],
  ["igual al correo con otras mayúsculas", { correo: "pablo.perez@abasto.test", contrasena: "PABLO.PEREZ@abasto.test" }, CONTRASENA],
  ["más de 128 caracteres", { contrasena: "a".repeat(129) }, "Tu contraseña puede tener hasta 128 caracteres."],
])("RF-PLAT-001.CA4 · contraseña rechazada: %s", (_caso, cambio, mensaje) => {
  expect(validarRegistro({ ...BASE, ...cambio })).toEqual({ contrasena: mensaje });
});

test.each([["A", false], ["Ab", true], ["a".repeat(80), true], ["a".repeat(81), false], ["   ", false], [" Ana ", true]])(
  "RF-PLAT-001.CA1 · largo del nombre %j → válido: %s", (nombre, valido) => {
    expect(validarNombre(nombre)).toBe(valido ? null : "Escribe tu nombre, de 2 a 80 caracteres.");
  });

test("RF-PLAT-001.CA5 · sin la casilla de términos", () => {
  expect(validarRegistro({ ...BASE, terminos: false })).toEqual({ terminos: "Para crear tu cuenta tienes que aceptar los Términos y la Política de privacidad." });
});

test("RF-PLAT-001.CA1 · un correo sin formato y varios errores a la vez", () => {
  expect(validarRegistro({ nombre: "A", correo: "ana@", contrasena: "corta", terminos: false })).toEqual({
    nombre: "Escribe tu nombre, de 2 a 80 caracteres.", correo: "Escribe un correo válido.", contrasena: CONTRASENA,
    terminos: "Para crear tu cuenta tienes que aceptar los Términos y la Política de privacidad." });
});

test("RF-PLAT-010.CA2 · el nombre de la empresa tiene de 2 a 80 caracteres", () => {
  expect([validarNombreEmpresa("A"), validarNombreEmpresa("Ferretería Prueba Uno SpA"), validarNombreEmpresa("e".repeat(81))]).toEqual([
    "Escribe el nombre de tu empresa, de 2 a 80 caracteres.", null, "Escribe el nombre de tu empresa, de 2 a 80 caracteres."]);
});
```

`apps/web/src/lib/cuenta/destino.test.ts`:

```ts
import { expect, test } from "vitest";

import { destinoTrasEntrar } from "./destino";
import { empresaActiva, sesionDeApi } from "./pruebas/api_falsa";

const E1 = "11111111-1111-4111-8111-111111111111";
const SUPER = { id: "u1", correo: "admin@abasto.test", nombre: "Admin Prueba", es_super_admin: true, revision: 1 };

test.each([
  ["RF-PLAT-007.CA3", "términos pendientes antes que todo", sesionDeApi({ terminos_pendientes: true, empresa_activa: empresaActiva("activa") }), "/terminos-pendientes"],
  ["RF-PLAT-004.CA1", "el super-admin a /plataforma", sesionDeApi({ usuario: SUPER }), "/plataforma"],
  ["RF-PLAT-004.CA1", "empresa activa a /inicio", sesionDeApi({ empresa_activa: empresaActiva("activa") }), "/inicio"],
  ["RF-PLAT-004.CA4", "empresa suspendida", sesionDeApi({ empresa_activa: empresaActiva("suspendida") }), "/sin-acceso"],
  ["RF-PLAT-004.CA5", "empresa por eliminar", sesionDeApi({ empresa_activa: empresaActiva("por_eliminar") }), "/sin-acceso"],
  ["RF-PLAT-004.CA6", "membresía desactivada", sesionDeApi({ empresa_no_disponible: { empresa_id: E1, motivo: "membresia_desactivada" } }), "/sin-acceso"],
  ["RF-PLAT-004.CA3", "sin membresías ni invitaciones", sesionDeApi(), "/crear-empresa"],
  ["RF-PLAT-010.CA1", "con empresas pero ninguna activa en la sesión", sesionDeApi({ empresa_sugerida_id: E1, empresas: [{ empresa_id: E1, nombre_fantasia: "Ferretería Prueba Uno SpA", estado: "activa", rol: "administrador" }] }), "/sin-acceso"],
])("%s · %s", (_id, _caso, sesion, destino) => {
  expect(destinoTrasEntrar(sesion)).toBe(destino);
});
```

`apps/web/src/lib/cuenta/clasificar.test.ts`:

```ts
import { expect, test } from "vitest";

import { clasificarErrorDeEntrada, mensajeDeErrorDeInvitacion, mensajeDeErrorGoogle } from "./clasificar";

test.each([
  [401, "CREDENCIALES_INVALIDAS", "credenciales_invalidas"], [403, "CORREO_NO_VERIFICADO", "correo_no_verificado"],
  [429, "DEMASIADAS_SOLICITUDES", "demasiadas_solicitudes"], [422, "VALIDACION", "error"], [500, "ERROR_INTERNO", "error"],
])("RF-PLAT-004.CA2 · RF-PLAT-003.CA4 · la web %i %s se trata como %s", (estado, codigo, esperado) => {
  expect(clasificarErrorDeEntrada(estado, codigo)).toBe(esperado);
});

test.each([
  [null, "No pudimos entrar con Google. Prueba de nuevo o usa tu correo y contraseña."],
  ["access_denied", "No pudimos entrar con Google. Prueba de nuevo o usa tu correo y contraseña."],
  ["unable_to_get_user_info", "No pudimos entrar con Google. Prueba de nuevo o usa tu correo y contraseña."],
  ["account_not_linked", "Esta cuenta entra solo con correo, contraseña y segunda clave."],
])("RF-PLAT-002.CA4 · RF-PLAT-002.CA7 · error de Google %s", (codigo, mensaje) => {
  expect(mensajeDeErrorGoogle(codigo)).toBe(mensaje);
});

const OTRO = "Esta invitación es para beto@abasto.test. Entra con ese correo.";
const NO_SIRVE = "Esta invitación ya no sirve. Pídele a un Administrador de la empresa que te invite de nuevo.";
const SUCURSALES = "Las sucursales de tu invitación ya no están activas. Pide una invitación nueva.";
const NO_PUEDES = "Por ahora no puedes unirte a Ferretería Prueba Uno SpA. Habla con quien te invitó.";
test.each([
  ["CORREO_NO_COINCIDE", OTRO, OTRO], ["INVITACION_NO_VIGENTE", NO_SIRVE, NO_SIRVE], ["INVITACION_NO_VIGENTE", SUCURSALES, SUCURSALES],
  ["EMPRESA_SUSPENDIDA", NO_PUEDES, NO_PUEDES], ["LIMITE_PLAN_EXCEDIDO", NO_PUEDES, NO_PUEDES], ["ERROR_INTERNO", "Algo falló.", null],
])("RF-PLAT-031.CA2 · RF-PLAT-031.CA5 · RF-PLAT-031.CA6 · RF-PLAT-031.CA7 · el error %s de aceptar con el texto %j", (codigo, mensaje, esperado) => {
  expect(mensajeDeErrorDeInvitacion({ codigo, mensaje })).toBe(esperado);
});
```

`apps/web/src/lib/cuenta/acceso.test.ts`:

```ts
import { expect, test } from "vitest";

import { formatoFecha, mensajeDeAcceso } from "./acceso";
import { elegirCorreoDeContacto } from "./contacto";

const base = { empresa: "Ferretería Prueba Uno SpA", contacto: "contacto@abasto.test" };

test("RF-PLAT-004.CA4 · empresa suspendida", () => {
  expect(mensajeDeAcceso({ ...base, tipo: "suspendida" })).toBe("La cuenta de Ferretería Prueba Uno SpA en Abasto está suspendida. Para más información escríbenos a contacto@abasto.test.");
});
test("RF-PLAT-004.CA5 · empresa por eliminar, con la fecha dd-mm-aaaa", () => {
  expect(mensajeDeAcceso({ ...base, tipo: "por_eliminar", fechaEliminacion: "2026-12-15T10:00:00-03:00" })).toBe("Ferretería Prueba Uno SpA está programada para eliminarse el 15-12-2026. Habla con tu Administrador.");
});
test("RF-PLAT-004.CA6 · membresía desactivada", () => {
  expect(mensajeDeAcceso({ ...base, tipo: "membresia_desactivada" })).toBe("Tu acceso a Ferretería Prueba Uno SpA fue desactivado. Habla con un Administrador de tu empresa.");
});
test("RF-PLAT-004.CA5 · la fecha toma el día de Santiago tal como llega", () => {
  expect([formatoFecha("2026-12-15T23:30:00-03:00"), formatoFecha("2026-07-01T00:10:00-04:00")]).toEqual(["15-12-2026", "01-07-2026"]);
});
test("RF-PLAT-006.CA6 · el correo de contacto sale de la configuración y, sin valor, solo en local y ci tiene uno de prueba", () => {
  expect(elegirCorreoDeContacto({ ambiente: "local", valor: null })).toBe("contacto@abasto.test");
  expect(elegirCorreoDeContacto({ ambiente: "pruebas", valor: "ayuda@ejemplo.test" })).toBe("ayuda@ejemplo.test");
  expect(() => elegirCorreoDeContacto({ ambiente: "produccion", valor: null })).toThrow("Falta la clave correo_contacto_plataforma en la configuración de la plataforma");
});
```

(`contacto.ts` exporta `elegirCorreoDeContacto(opciones: { ambiente: Ambiente; valor: string | null }): string`; el `correoDeContacto()` de `dependencias.ts` lo llama con `obtenerAuth().config.ambiente` y `CLAVES_AUTH.correo_contacto_plataforma`.)

`apps/web/src/lib/cuenta/terminos.test.ts` (con el bloque de `vi.mock` de arriba, `vi.mock("./sesion_web", () => ({ leerSesionWeb: vi.fn(), resolverDestino: vi.fn() }))` y `let api: ApiFalsa; beforeEach(() => { api = crearApiFalsa(); })`):

```ts
test("RF-PLAT-007.CA3 · «Acepto» manda la versión vigente con su clave y sigue al destino", async () => {
  api.responder("POST", "/api/v1/usuarios/yo/aceptar_terminos", ok({ id: "u1", correo: "ana@abasto.test", nombre: "Ana Prueba", es_super_admin: false, revision: 1 }));
  vi.mocked(leerSesionWeb).mockResolvedValueOnce(sesionDeApi({ terminos_pendientes: true, terminos_version_vigente: "2" }));
  vi.mocked(resolverDestino).mockResolvedValueOnce("/crear-empresa");
  expect(await aceptarTerminos("clave-1")).toEqual({ estado: "ok", destino: "/crear-empresa" });
  expect(api.llamadas).toEqual([{ metodo: "POST", ruta: "/api/v1/usuarios/yo/aceptar_terminos", cuerpo: { terminos_version: "2" }, idempotencia: "clave-1" }]);
});
test("RF-PLAT-007.CA3 · si la API rechaza, muestra su texto", async () => {
  api.responder("POST", "/api/v1/usuarios/yo/aceptar_terminos", falla(422, "VALIDACION", "Revisa los datos marcados."));
  vi.mocked(leerSesionWeb).mockResolvedValueOnce(sesionDeApi({ terminos_pendientes: true }));
  expect(await aceptarTerminos("clave-2")).toEqual({ estado: "error", mensaje: "Revisa los datos marcados." });
});
```

`apps/web/src/lib/cuenta/invitacion.test.ts` (mismo bloque de `vi.mock`, sin el de `sesion_web`):

```ts
let api: ApiFalsa;
beforeEach(() => { api = crearApiFalsa(); });
const INV = { correo: "beto@abasto.test", rol: "comprador", empresa_nombre: "Ferretería Prueba Uno SpA", invitada_por_nombre: "Ana Prueba", vence_en: "2026-11-09T10:00:00-03:00" } as const;

test("RF-PLAT-031.CA1 · el enlace vigente muestra empresa, rol, quién invitó y vencimiento, sin sesión", async () => {
  api.responder("POST", "/api/v1/invitaciones/consultar", ok(INV));
  expect(await verInvitacion("tok-1")).toEqual({ estado: "vigente", invitacion: INV });
  expect(api.llamadas).toEqual([{ metodo: "POST", ruta: "/api/v1/invitaciones/consultar", cuerpo: { token: "tok-1" } }]);
});
test("RF-PLAT-031.CA5 · una invitación que ya no sirve muestra el texto de la API", async () => {
  api.responder("POST", "/api/v1/invitaciones/consultar", falla(409, "INVITACION_NO_VIGENTE", "Esta invitación ya no sirve. Pídele a un Administrador de la empresa que te invite de nuevo."));
  expect(await verInvitacion("tok-2")).toEqual({ estado: "no_sirve", mensaje: "Esta invitación ya no sirve. Pídele a un Administrador de la empresa que te invite de nuevo." });
});
test("RF-PLAT-031.CA2 · con la sesión de otro correo no se acepta y se dice cuál es el invitado", () => {
  expect(estadoParaSesion(INV, "carla@abasto.test")).toEqual({ estado: "correo_no_coincide", mensaje: "Esta invitación es para beto@abasto.test. Entra con ese correo." });
});
test("RF-PLAT-031.CA1 · sin sesión o con el correo invitado (en cualquier mayúscula) sigue el flujo", () => {
  expect([estadoParaSesion(INV, null), estadoParaSesion(INV, "Beto@Abasto.Test")]).toEqual([{ estado: "sin_sesion" }, { estado: "puede_aceptar" }]);
});
```

`apps/web/src/lib/cuenta/vistas.test.tsx` (Vitest, `renderToStaticMarkup` de `react-dom/server`; importa las vistas puras de `../../app/(cuenta)/...`):

```tsx
const campos = (html: string) => [...html.matchAll(/<input[^>]*\bname="([^"]+)"[^>]*>/g)].filter((m) => !/type="hidden"/.test(m[0])).map((m) => m[1]);
const etiqueta = (html: string, nombre: string) => html.match(new RegExp(`<input[^>]*\\bname="${nombre}"[^>]*>`))![0];
const VACIO = { errores: {}, valores: {}, mensaje: null };

test("RF-PLAT-001.CA6 · el registro pide solo nombre, correo, contraseña y la casilla de términos", () => {
  const html = renderToStaticMarkup(<VistaRegistro estado={VACIO} clave="k1" googleConfigurado={false} accion={() => {}} />);
  expect(campos(html)).toEqual(["nombre", "correo", "contrasena", "terminos"]);
});
test("RF-PLAT-001.CA5 · RF-SEG-026.CA3 · la casilla nunca viene marcada y enlaza los Términos y la Política", () => {
  const html = renderToStaticMarkup(<VistaRegistro estado={VACIO} clave="k1" googleConfigurado={false} accion={() => {}} />);
  expect(etiqueta(html, "terminos")).toContain('type="checkbox"');
  expect(etiqueta(html, "terminos")).not.toContain("checked");
  expect(html).toContain('href="/terminos"'); expect(html).toContain('href="/privacidad"');
  expect(html).toContain("Acepto los Términos y la Política de privacidad");
});
test("RF-PLAT-001.CA7 · desde una invitación el correo viene escrito y no se puede cambiar", () => {
  const html = renderToStaticMarkup(<VistaRegistro estado={VACIO} clave="k1" googleConfigurado={false} accion={() => {}} correoInvitado="beto@abasto.test" />);
  expect(etiqueta(html, "correo")).toContain('value="beto@abasto.test"'); expect(etiqueta(html, "correo")).toMatch(/readonly/i);
});
test("RF-PLAT-001.CA1 · cada campo tiene su etiqueta y los errores se anuncian", () => {
  const html = renderToStaticMarkup(<VistaRegistro estado={{ ...VACIO, errores: { contrasena: "Tu contraseña debe tener al menos 10 caracteres y no puede ser tu correo." } }} clave="k1" googleConfigurado={false} accion={() => {}} />);
  for (const id of [...html.matchAll(/<input[^>]*\bid="([^"]+)"/g)].map((m) => m[1])) expect(html).toContain(`for="${id}"`);
  expect(html).toMatch(/role="alert"[^>]*>[^<]*Tu contraseña debe tener al menos 10 caracteres/);
});
test("RF-PLAT-001.CA2 · «Revisa tu correo» con «Reenviar correo»", () => {
  const html = renderToStaticMarkup(<VistaRevisaTuCorreo correo="ana@abasto.test" mensaje={null} accion={() => {}} />);
  expect(html).toContain("Revisa tu correo: te enviamos un enlace a ana@abasto.test para continuar.");
  expect(html).toContain("Reenviar correo");
});
test("RF-PLAT-002.CA1 · «Continuar con Google» solo aparece con Google configurado (D17)", () => {
  const sin = renderToStaticMarkup(<VistaEntrar estado={VACIO} clave="k1" googleConfigurado={false} accion={() => {}} aviso={null} errorGoogle={null} />);
  const con = renderToStaticMarkup(<VistaEntrar estado={VACIO} clave="k1" googleConfigurado={true} accion={() => {}} aviso={null} errorGoogle={null} />);
  expect(sin).not.toContain("Continuar con Google"); expect(con).toContain("Continuar con Google");
  expect(sin).toContain('href="/recuperar-contrasena"'); expect(sin).toContain('href="/registro"');
});
test("RF-PLAT-002.CA4 · RF-PLAT-002.CA7 · RF-PLAT-005.CA2 · los avisos de la entrada", () => {
  const v = (aviso: string | null, errorGoogle: string | null) => renderToStaticMarkup(<VistaEntrar estado={VACIO} clave="k1" googleConfigurado={true} accion={() => {}} aviso={aviso} errorGoogle={errorGoogle} />);
  expect(v(null, "access_denied")).toContain("No pudimos entrar con Google. Prueba de nuevo o usa tu correo y contraseña.");
  expect(v(null, "account_not_linked")).toContain("Esta cuenta entra solo con correo, contraseña y segunda clave.");
  expect(v("contrasena_cambiada", null)).toContain("Tu contraseña cambió. Ya puedes entrar con la nueva.");
});
test("RF-PLAT-003.CA4 · el correo sin verificar ofrece «Reenviar»", () => {
  const html = renderToStaticMarkup(<VistaEntrar estado={{ ...VACIO, mensaje: "Confirma tu correo para entrar. ¿No te llegó?", reenviarA: "ana@abasto.test" }} clave="k1" googleConfigurado={false} accion={() => {}} accionReenviar={() => {}} aviso={null} errorGoogle={null} />);
  expect(html).toContain("Confirma tu correo para entrar. ¿No te llegó?"); expect(html).toContain("Reenviar");
});
test("RF-PLAT-003.CA3 · enlace de verificación que ya no sirve", () => {
  const html = renderToStaticMarkup(<VistaVerificarCorreo mensaje={null} accion={() => {}} />);
  expect(html).toContain("Este enlace ya no sirve."); expect(html).toContain("Enviar un enlace nuevo");
});
test("RF-PLAT-005.CA1 · se pide el correo y el aviso no revela la cuenta", () => {
  const html = renderToStaticMarkup(<VistaRecuperar modo="pedir" estado={{ ...VACIO, mensaje: "Si hay una cuenta con ana@abasto.test, te enviamos un enlace para crear una contraseña nueva." }} clave="k1" accion={() => {}} token={null} />);
  expect(html).toContain("Si hay una cuenta con ana@abasto.test, te enviamos un enlace para crear una contraseña nueva.");
  expect(campos(html)).toEqual(["correo"]);
});
test("RF-PLAT-005.CA2 · RF-PLAT-005.CA3 · el enlace vigente pide la contraseña nueva y el vencido vuelve a pedir el correo", () => {
  const nueva = renderToStaticMarkup(<VistaRecuperar modo="nueva" estado={VACIO} clave="k1" accion={() => {}} token="tok" />);
  expect(campos(nueva)).toEqual(["contrasena"]); expect(nueva).toContain("Contraseña nueva"); expect(nueva).toContain("Guardar contraseña");
  const vencido = renderToStaticMarkup(<VistaRecuperar modo="invalido" estado={VACIO} clave="k1" accion={() => {}} token={null} />);
  expect(vencido).toContain("Este enlace ya no sirve. Pide uno nuevo."); expect(campos(vencido)).toEqual(["correo"]);
});
test("RF-PLAT-007.CA3 · «Actualizamos nuestros términos» con los dos enlaces y «Acepto»", () => {
  const html = renderToStaticMarkup(<VistaTerminosPendientes clave="k1" mensaje={null} accion={() => {}} accionSalir={() => {}} />);
  expect(html).toContain("Actualizamos nuestros términos"); expect(html).toContain('href="/terminos"'); expect(html).toContain('href="/privacidad"'); expect(html).toContain(">Acepto<");
});
const ENTRADA = { id: "i1", empresa_id: "e1", empresa_nombre: "Ferretería Prueba Uno SpA", rol: "comprador" as const, invitada_por_nombre: "Ana Prueba", vence_en: "2026-11-09T10:00:00-03:00" };
test("RF-PLAT-010.CA1 · las invitaciones con «Aceptar» van antes de «Crear mi empresa»", () => {
  const html = renderToStaticMarkup(<VistaCrearEmpresa invitaciones={[ENTRADA]} estado={VACIO} clave="k1" accionCrear={() => {}} accionAceptar={() => {}} accionSalir={() => {}} />);
  expect(html.indexOf(">Aceptar<")).toBeGreaterThan(-1);
  expect(html.indexOf(">Aceptar<")).toBeLessThan(html.indexOf("Crear mi empresa"));
  expect(html).toContain("Ferretería Prueba Uno SpA"); expect(html).toContain("Comprador"); expect(html).toContain("Ana Prueba"); expect(html).toContain("09-11-2026");
});
test("RF-PLAT-010.CA1 · sin invitaciones solo se ofrece crear la empresa", () => {
  const html = renderToStaticMarkup(<VistaCrearEmpresa invitaciones={[]} estado={VACIO} clave="k1" accionCrear={() => {}} accionAceptar={() => {}} accionSalir={() => {}} />);
  expect(html).not.toContain(">Aceptar<"); expect(html).toContain("Nombre de tu empresa"); expect(html).toContain("Crear mi empresa");
});
test("RF-PLAT-004.CA4 · RF-PLAT-004.CA6 · «Sin acceso» con el texto, las otras empresas y la salida", () => {
  const html = renderToStaticMarkup(<VistaSinAcceso mensaje="Tu acceso a Ferretería Prueba Uno SpA fue desactivado. Habla con un Administrador de tu empresa." otrasEmpresas={[{ empresa_id: "e2", nombre_fantasia: "Bodega Prueba SpA" }]} accionAbrir={() => {}} accionSalir={() => {}} />);
  expect(html).toContain("Tu acceso a Ferretería Prueba Uno SpA fue desactivado."); expect(html).toContain("Abrir Bodega Prueba SpA"); expect(html).toContain("Cerrar sesión");
});
test("RF-PLAT-031.CA1 · la invitación vigente ofrece «Crear cuenta», «Entrar» y «Continuar con Google»", () => {
  const html = renderToStaticMarkup(<VistaInvitacion token="tok" invitacion={{ correo: "beto@abasto.test", rol: "comprador", empresa_nombre: "Ferretería Prueba Uno SpA", invitada_por_nombre: "Ana Prueba", vence_en: "2026-11-09T10:00:00-03:00" }} sesion={{ estado: "sin_sesion" }} googleConfigurado={true} accionGoogle={() => {}} accionAceptar={() => {}} accionSalir={() => {}} mensaje={null} clave="k1" />);
  for (const t of ["Ferretería Prueba Uno SpA", "Comprador", "Ana Prueba", "09-11-2026", "Crear cuenta", "Entrar", "Continuar con Google"]) expect(html).toContain(t);
  expect(html).toContain('href="/registro?invitacion=tok"'); expect(html).toContain('href="/entrar?invitacion=tok"');
});
test("RF-PLAT-031.CA2 · RF-PLAT-031.CA5 · el correo que no coincide y la invitación que no sirve", () => {
  const dentro = renderToStaticMarkup(<VistaInvitacion token="tok" invitacion={{ correo: "beto@abasto.test", rol: "comprador", empresa_nombre: "Ferretería Prueba Uno SpA", invitada_por_nombre: null, vence_en: "2026-11-09T10:00:00-03:00" }} sesion={{ estado: "correo_no_coincide", mensaje: "Esta invitación es para beto@abasto.test. Entra con ese correo." }} googleConfigurado={false} accionGoogle={() => {}} accionAceptar={() => {}} accionSalir={() => {}} mensaje={null} clave="k1" />);
  expect(dentro).toContain("Esta invitación es para beto@abasto.test. Entra con ese correo."); expect(dentro).toContain("Cerrar sesión"); expect(dentro).not.toContain("Aceptar invitación");
  const nada = renderToStaticMarkup(<VistaInvitacion token="tok" invitacion={null} sesion={{ estado: "sin_sesion" }} googleConfigurado={false} accionGoogle={() => {}} accionAceptar={() => {}} accionSalir={() => {}} mensaje="Esta invitación ya no sirve. Pídele a un Administrador de la empresa que te invite de nuevo." clave="k1" />);
  expect(nada).toContain("Esta invitación ya no sirve."); expect(nada).not.toContain("Crear cuenta");
});
const PERFIL = { nombre: "Ana Prueba", correo: "ana@abasto.test", revision: 1, textoCorreo: "Para cambiar tu correo escríbenos a contacto@abasto.test.", metodos: ["Contraseña", "Google"], tieneContrasena: true, empresas: [{ nombre: "Ferretería Prueba Uno SpA", rol: "Administrador" }], enlaceAvisos: "/perfil/avisos" };
test("RF-PLAT-006.CA1 · RF-PLAT-006.CA6 · el perfil muestra nombre, correo de solo lectura, métodos, empresas y avisos", () => {
  const html = renderToStaticMarkup(<VistaPerfil perfil={PERFIL} claves={{ nombre: "k1", contrasena: "k2", eliminar: "k3" }} estados={{}} acciones={{ nombre: () => {}, contrasena: () => {}, eliminar: () => {}, crearContrasena: () => {}, volverAEntrarConGoogle: () => {}, salir: () => {} }} confirmandoEliminar={false} />);
  expect(etiqueta(html, "correo")).toMatch(/readonly/i); expect(etiqueta(html, "correo")).toContain('value="ana@abasto.test"');
  for (const t of ["Contraseña", "Google", "Ferretería Prueba Uno SpA", "Administrador", "Para cambiar tu correo escríbenos a contacto@abasto.test.", "Cambiar contraseña", "Eliminar mi cuenta", "Cerrar sesión"]) expect(html).toContain(t);
  expect(html).toContain('href="/perfil/avisos"'); expect(html).not.toMatch(/2FA|código de respaldo/i);
});
test("RF-PLAT-002.CA6, RF-PLAT-005.CA5 · quien solo tiene Google crea su contraseña por el correo y no ve «Cambiar contraseña»", () => {
  const html = renderToStaticMarkup(<VistaPerfil perfil={{ ...PERFIL, metodos: ["Google"], tieneContrasena: false }} claves={{ nombre: "k1", contrasena: "k2", eliminar: "k3" }} estados={{}} acciones={{ nombre: () => {}, contrasena: () => {}, eliminar: () => {}, crearContrasena: () => {}, volverAEntrarConGoogle: () => {}, salir: () => {} }} confirmandoEliminar={false} />);
  expect(html).toContain("Crear una contraseña"); expect(html).not.toContain("Cambiar contraseña"); expect(html).toContain("Volver a entrar con Google");
});
```

(Cabeceras de los archivos de prueba: `import { renderToStaticMarkup } from "react-dom/server"; import { expect, test } from "vitest";` y los imports relativos de cada vista; las props de cada vista son las que usan estas pruebas y son las Interfaces de las vistas: `estado: { errores: ErroresCampos; valores: Record<string, string>; mensaje: string | null; reenviarA?: string }`, `clave: string`, `accion` y similares son funciones de `<form action>`.)

- [ ] **Step 10: Ver que fallan**

Run: `npm run prueba -w apps/web -- src/lib/cuenta`
Expected: `Failed to resolve import "./reglas"` (y `./destino`, `./clasificar`, `./acceso`, `./contacto`, `./terminos`, `./invitacion`, `../../app/(cuenta)/registro/vista`) y `Type Errors` por los módulos que no existen.

- [ ] **Step 11: Implementar la lógica pura y las vistas**

- `mensajes.ts`: `MENSAJES` con cada texto de las pruebas y de T16-13, como funciones cuando llevan datos; `etiquetaDeRol`.
- `reglas.ts`: `validarRegistro` junta `validarNombre` (recorta, 2 a 80, `LARGO_NOMBRE`), un formato de correo `^[^@\s]+@[^@\s]+\.[^@\s]+$`, `problemaDeContrasena(contrasena, correo)` de la Tarea 14 y la casilla; `validarNombreEmpresa` igual que `validarNombre` con su texto.
- `destino.ts`: en este orden, términos pendientes → `/terminos-pendientes`; super-admin → `/plataforma`; `empresa_activa` activa → `/inicio`; `empresa_activa` en otro estado o `empresa_no_disponible` o `empresas` con elementos → `/sin-acceso`; si no → `/crear-empresa`.
- `clasificar.ts`, `acceso.ts` (`formatoFecha` toma `iso.slice(0, 10)` y lo da vuelta, porque la API ya entrega el desfase de Santiago; `mensajeDeAcceso`; `leerAcceso` según T16-9) y `contacto.ts`.
- `sesion_web.ts` (Interfaces: `leerSesionWeb` con `sesionActual()` y `llamarApi<SesionApi>("/api/v1/sesion")`, 401 → nulo, otro error se lanza; `activarEmpresa` con `llamarAuth("/organization/set-active", { metodo: "POST", cuerpo: { organizationId: empresaId }, cabeceras: await cabecerasActuales() })`, `copiarCookies(respuesta, await cookies())` y `POST /api/v1/sesion/empresa_activa`, y un error de cualquiera de los dos se lanza; `resolverDestino`), `terminos.ts` (lee `leerSesionWeb()`, manda `POST /api/v1/usuarios/yo/aceptar_terminos` con `{ terminos_version: sesion.terminos_version_vigente }` e `idempotencia: clave`, y luego `resolverDestino()`) y `invitacion.ts` (`verInvitacion` con `llamarApiPublica("/api/v1/invitaciones/consultar", { token })`, 409 → `no_sirve` con `error.mensaje`; `estadoParaSesion` compara el correo en minúsculas; `aceptarConSesion` y `registrarDesdeInvitacion` se completan en el Step 17). `empresa.ts`, `registro.ts`, `entrada.ts`, `recuperacion.ts` y `perfil.ts` también quedan para el Step 17.
- Vistas puras (sin `"use client"`, sin hooks, solo `Formulario`, `Campo`, `Boton` y `Aviso` de la Tarea 15) y estilos en `cuenta.css` con las variables de la paleta (tarjeta de 28 rem como máximo, 16 px de margen lateral, foco visible; el ámbar no se usa como texto ni borde): `registro/vista.tsx` (`VistaRegistro`, campos `nombre`, `correo`, `contrasena`, `terminos` y el campo oculto `clave`; texto de la casilla "Acepto los Términos y la Política de privacidad" con los dos enlaces; sin `checked`), `VistaRevisaTuCorreo`, `entrar/vista.tsx` (`VistaEntrar`; "Continuar con Google" solo si `googleConfigurado`; enlaces a `/recuperar-contrasena` y `/registro`; el aviso `contrasena_cambiada` y el código de error de Google se traducen con `MENSAJES` y `mensajeDeErrorGoogle`), `verificar-correo/vista.tsx`, `recuperar-contrasena/vista.tsx` (modos `pedir`, `nueva` e `invalido`), `terminos-pendientes/vista.tsx`, `crear-empresa/vista.tsx` (lista de invitaciones con "Aceptar" antes del formulario "Crear mi empresa"; la fecha con `formatoFecha`), `sin-acceso/vista.tsx`, `invitacion/[token]/vista.tsx` (`VistaInvitacion`: "Crear cuenta" → `/registro?invitacion=<token>`, "Entrar" → `/entrar?invitacion=<token>`, "Continuar con Google" como botón de formulario; con sesión y correo coincidente, "Aceptar invitación"; con otro correo, el texto y "Cerrar sesión") y `(app)/perfil/vista.tsx` (`VistaPerfil`; el correo en un campo `readonly`; nombre editable; "Cambiar contraseña" con la actual y la nueva solo si `tieneContrasena`; si no, "Crear una contraseña"; "Volver a entrar con Google" para quien eliminará su cuenta sin contraseña; "Eliminar mi cuenta" abre un `Dialogo` que pide la contraseña, o muestra el botón de confirmar si `confirmandoEliminar`; "Cerrar sesión"; enlace "Preferencias de avisos" a `/perfil/avisos`).

- [ ] **Step 12: Ver que pasan**

Run: `npm run prueba -w apps/web -- src/lib/cuenta && npm run tipos -w apps/web && npm run lint -w apps/web`
Expected: `68 passed` (1 de `contrato`, 14 de `reglas`, 8 de `destino`, 15 de `clasificar`, 5 de `acceso`, 2 de `terminos`, 4 de `invitacion` y 19 de `vistas`; los `*.bd.test.ts` los excluye la configuración normal) con `Type Errors: no errors`, y `tsc` y ESLint sin errores.

**Parte C · Better Auth: enlaces de un solo uso y vínculos de Google**

- [ ] **Step 13: Escribir las pruebas que fallan y ver que fallan**

`apps/web/src/lib/cuenta/pruebas/entorno.ts` (se escribe con las pruebas): `levantarEntorno(): Promise<Entorno>` pone en `process.env` los valores de prueba (`ABASTO_AMBIENTE=ci`, `BETTER_AUTH_URL=http://localhost:3000`, `BETTER_AUTH_SECRET` de 32 caracteres o más, `BD_WEB_URL=inject("bdWebUrl")`, `API_URL=http://127.0.0.1:8000`, `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET` falsos, `ABASTO_BUZON_DIR` en una carpeta nueva), instala `next_falso` con un jar nuevo y una IP de `ipDePrueba()`, y arma la `Instancia` de la Tarea 14 con `obtenerAuth()`. Devuelve `Entorno`: `jar`, `api` (de `crearApiFalsa()`), `inst`, `admin.consultar(sql, params)` y `admin.valor(sql, params)` (un `Pool` de `pg` con `inject("bdAdminUrl")`, la URL de migraciones de la base de la corrida, que lee `better_auth` y `abasto`; solo para sembrar y comprobar, nunca para lo que ve la aplicación), `correos(): Promise<CorreoBuzon[]>` (lee los `.json` de `ABASTO_BUZON_DIR` en orden: `{ asunto, destinatario, enlaces }`), `crearUsuario({ correo, nombre?, contrasena?, verificado?, superAdmin? }): Promise<string>` (con `registrarYVerificar` o por SQL si `verificado: false`; `superAdmin` con `superAdmin(id)`), `crearSesion(userId): Promise<string>` (fila de `session` por SQL), `vincularGoogle(userId, sub)`, `sembrarEmpresa({ empresaId, nombre, usuarioId, rol? })` (`organization` y `member` de Better Auth por SQL, como las deja el espejo), `sembrarEmpresaDeCorreo(correo, { empresaId, nombre, rol? })` (busca el `id` del usuario por correo y llama a la anterior), `abrirEnlace(enlace, jar?)` (`GET` al manejador con el `Origin` de la web; aplica las `Set-Cookie` al jar; devuelve `{ estado, ubicacion }` con la ubicación relativa a la web), `entrarConGoogle(claims | "cancelar", jar?)` (usa `simularGoogle`: `POST /sign-in/social` con `callbackURL: "/entrar/continuar"`, lee el `state` de la URL y llama a `GET /callback/google?code=codigo-simulado&state=…` con las cookies; devuelve `{ estado, ubicacion }`) y `cerrar()`.

`apps/web/src/lib/cuenta/google.bd.test.ts`:

```ts
const BETO = { sub: "g-1", email: "beto@abasto.test", email_verified: true, name: "Beto Prueba" };
let env: Entorno;
beforeEach(async () => { env = await levantarEntorno(); });
afterEach(async () => { await env.cerrar(); });

const usuarios = () => env.admin.consultar(`SELECT email, name, "emailVerified" AS verificado, terminos_version FROM better_auth."user" ORDER BY email`);
const proveedores = () => env.admin.consultar<{ p: string }>(`SELECT "providerId" AS p FROM better_auth.account ORDER BY 1`).then((f) => f.map((x) => x.p));

test("RF-PLAT-002.CA1 · Google con un correo nuevo crea el usuario verificado, sin términos aceptados, y abre la sesión", async () => {
  expect(await env.entrarConGoogle(BETO)).toEqual({ estado: 302, ubicacion: "/entrar/continuar" });
  expect(await usuarios()).toEqual([{ email: "beto@abasto.test", name: "Beto Prueba", verificado: true, terminos_version: null }]);
  expect(env.jar.tieneSesion()).toBe(true);
  env.api.responder("GET", "/api/v1/sesion", ok(sesionDeApi({ terminos_pendientes: true })));
  expect(await resolverDestino()).toBe("/terminos-pendientes");
  expect(env.api.llamadas.map((l) => `${l.metodo} ${l.ruta}`)).toEqual(["GET /api/v1/sesion"]);
});
test("RF-PLAT-002.CA2 · Google con un correo que ya existe verificado vincula la cuenta, sin usuario nuevo", async () => {
  await env.crearUsuario({ correo: "beto@abasto.test", nombre: "Beto Prueba", contrasena: "clave-de-prueba-1" });
  await env.entrarConGoogle(BETO);
  expect((await usuarios()).length).toBe(1);
  expect(await proveedores()).toEqual(["credential", "google"]);
  expect(env.jar.tieneSesion()).toBe(true);
});
test("RF-PLAT-002.CA3 · Google con un correo sin verificar lo verifica, borra la contraseña y cierra las otras sesiones", async () => {
  const id = await env.crearUsuario({ correo: "beto@abasto.test", nombre: "Beto Prueba", contrasena: "clave-del-intruso-1", verificado: false });
  await env.crearSesion(id); await env.crearSesion(id);
  await env.entrarConGoogle(BETO);
  expect(await usuarios()).toEqual([{ email: "beto@abasto.test", name: "Beto Prueba", verificado: true, terminos_version: null }]);
  expect(await proveedores()).toEqual(["google"]);
  expect(await env.admin.valor(`SELECT count(*)::int FROM better_auth.session`)).toBe(1);
});
test("RF-PLAT-002.CA4 · Google sin correo verificado no crea nada y vuelve a la entrada", async () => {
  const r = await env.entrarConGoogle({ ...BETO, email_verified: false });
  expect(r.ubicacion).toMatch(/^\/entrar\?error=unable_to_get_user_info/);
  expect(await usuarios()).toEqual([]); expect(env.jar.tieneSesion()).toBe(false);
});
test("RF-PLAT-002.CA4 · si la persona cancela en Google no se crea nada", async () => {
  const r = await env.entrarConGoogle("cancelar");
  expect(r.ubicacion).toMatch(/^\/entrar\?error=access_denied/);
  expect(await usuarios()).toEqual([]); expect(env.jar.tieneSesion()).toBe(false);
});
test("RF-PLAT-002.CA7 · el correo de un super-admin no entra con Google ni se vincula", async () => {
  await env.crearUsuario({ correo: "admin@abasto.test", nombre: "Admin Prueba", contrasena: "clave-de-prueba-1", superAdmin: true });
  const r = await env.entrarConGoogle({ ...BETO, email: "admin@abasto.test" });
  expect(r.ubicacion).toMatch(/^\/entrar\?error=account_not_linked/);
  expect(await proveedores()).toEqual(["credential"]);
  expect(await env.admin.valor(`SELECT count(*)::int FROM better_auth.session`)).toBe(0);
});
```

`apps/web/src/lib/cuenta/registro.bd.test.ts` (verificación y enlaces de un solo uso incluidos):

```ts
const WEB = "http://localhost:3000";
const DATOS = { nombre: "Ana Prueba", correo: " Ana@Abasto.Test ", contrasena: "clave-de-prueba-1", terminos: true };
const ASUNTO_VERIFICACION = "Confirma tu correo en Abasto";
const INVALIDO = "/verificar-correo?error=invalid_token";
let env: Entorno;
beforeEach(async () => { env = await levantarEntorno(); });
afterEach(async () => { await env.cerrar(); });

test("RF-PLAT-001.CA1 · RF-PLAT-001.CA6 · RF-SEG-026.CA3 · el registro crea el usuario sin verificar, guarda los términos y manda la verificación", async () => {
  expect(await registrarConCorreo(DATOS)).toEqual({ estado: "revisa_tu_correo", correo: "ana@abasto.test" });
  expect(await env.admin.consultar(`SELECT email, name, "emailVerified" AS verificado, terminos_version, terminos_aceptados_en IS NOT NULL AS acepto FROM better_auth."user"`)).toEqual([
    { email: "ana@abasto.test", name: "Ana Prueba", verificado: false, terminos_version: "1", acepto: true }]);
  expect(await env.admin.consultar(`SELECT correo, terminos_version FROM abasto.usuario`)).toEqual([{ correo: "ana@abasto.test", terminos_version: "1" }]);
  expect(await env.admin.valor(`SELECT count(*)::int FROM abasto.auditoria WHERE accion = 'usuario.terminos_aceptados'`)).toBe(1);
  const [correo, ...otros] = await env.correos();
  expect(otros).toEqual([]);
  expect(correo).toMatchObject({ asunto: ASUNTO_VERIFICACION, destinatario: "ana@abasto.test" });
  expect(correo.enlaces).toHaveLength(1);
  expect(correo.enlaces[0]).toMatch(new RegExp(`^${WEB}/api/auth/verify-email\\?token=`));
});
test("RF-PLAT-001.CA3 · con un correo que ya existe la respuesta es la misma, no hay otro usuario y llega «Ya tienes una cuenta»", async () => {
  const primero = await registrarConCorreo(DATOS);
  const segundo = await registrarConCorreo({ ...DATOS, nombre: "Otra Persona", contrasena: "otra-clave-larga-9" });
  expect(segundo).toEqual(primero);
  expect(await env.admin.consultar(`SELECT name FROM better_auth."user"`)).toEqual([{ name: "Ana Prueba" }]);
  const correos = await env.correos();
  expect(correos.map((c) => c.asunto)).toEqual([ASUNTO_VERIFICACION, "Ya tienes una cuenta en Abasto"]);
  expect(new Set(correos[1].enlaces)).toEqual(new Set([`${WEB}/entrar`, `${WEB}/recuperar-contrasena`]));
});
test.each([
  ["RF-PLAT-001.CA4", "contraseña de nueve caracteres", { contrasena: "abcdefghi" }, { contrasena: "Tu contraseña debe tener al menos 10 caracteres y no puede ser tu correo." }],
  ["RF-PLAT-001.CA4", "contraseña igual al correo", { correo: "ana@abasto.test", contrasena: "ana@abasto.test" }, { contrasena: "Tu contraseña debe tener al menos 10 caracteres y no puede ser tu correo." }],
  ["RF-PLAT-001.CA5", "sin la casilla de términos", { terminos: false }, { terminos: "Para crear tu cuenta tienes que aceptar los Términos y la Política de privacidad." }],
  ["RF-PLAT-001.CA1", "nombre de un carácter", { nombre: "A" }, { nombre: "Escribe tu nombre, de 2 a 80 caracteres." }],
])("%s · %s: no se crea el usuario ni sale un correo", async (_id, _caso, cambio, errores) => {
  expect(await registrarConCorreo({ ...DATOS, ...cambio })).toEqual({ estado: "errores", errores });
  expect(await env.admin.valor(`SELECT count(*)::int FROM better_auth."user"`)).toBe(0);
  expect(await env.correos()).toEqual([]);
});
test("RF-PLAT-003.CA2 · el enlace vigente verifica el correo, abre la sesión y lleva a «Crear mi empresa»", async () => {
  await registrarConCorreo(DATOS);
  const [correo] = await env.correos();
  expect(await env.abrirEnlace(correo.enlaces[0])).toEqual({ estado: 302, ubicacion: "/verificar-correo" });
  expect(await env.admin.valor(`SELECT "emailVerified" FROM better_auth."user"`)).toBe(true);
  expect(env.jar.tieneSesion()).toBe(true);
  env.api.responder("GET", "/api/v1/sesion", ok(sesionDeApi()));
  expect(await resolverDestino()).toBe("/crear-empresa");
});
test("RF-PLAT-003.CA3 · un enlace ya usado no sirve: vuelve a «Este enlace ya no sirve.» y no abre sesión", async () => {
  await registrarConCorreo(DATOS);
  const [correo] = await env.correos();
  await env.abrirEnlace(correo.enlaces[0]);
  const otro = crearJar();
  expect(await env.abrirEnlace(correo.enlaces[0], otro)).toEqual({ estado: 302, ubicacion: INVALIDO });
  expect(otro.tieneSesion()).toBe(false);
});
test("RF-PLAT-003.CA5 · reenviar invalida el enlace anterior y manda uno nuevo; un correo desconocido recibe la misma respuesta sin enviar nada", async () => {
  await registrarConCorreo(DATOS);
  const [primero] = await env.correos();
  expect(await reenviarVerificacion("ana@abasto.test")).toEqual({ estado: "enviado", mensaje: "Te enviamos un enlace nuevo a ana@abasto.test." });
  const correos = await env.correos();
  expect(correos.map((c) => c.asunto)).toEqual([ASUNTO_VERIFICACION, ASUNTO_VERIFICACION]);
  expect(await env.abrirEnlace(primero.enlaces[0], crearJar())).toEqual({ estado: 302, ubicacion: INVALIDO });
  expect((await env.abrirEnlace(correos[1].enlaces[0])).ubicacion).toBe("/verificar-correo");
  expect(await reenviarVerificacion("nadie@abasto.test")).toEqual({ estado: "enviado", mensaje: "Te enviamos un enlace nuevo a nadie@abasto.test." });
  expect(await env.correos()).toHaveLength(2);
});
test("RF-PLAT-003.CA6 · si el correo no sale al reenviar, se dice y se registra el error", async () => {
  await env.crearUsuario({ correo: "ana@abasto.test", verificado: false, contrasena: "clave-de-prueba-1" });
  vi.spyOn(obtenerAuth().dependencias.correo, "enviar").mockRejectedValueOnce(new Error("buzón sin espacio"));
  expect(await reenviarVerificacion("ana@abasto.test")).toEqual({
    estado: "correo_no_enviado", mensaje: "No pudimos enviarte el correo. Prueba de nuevo más tarde o escríbenos a contacto@abasto.test." });
  expect(env.api.errores).toHaveLength(1);
});
```

Run: `npm run prueba:bd -w apps/web -- src/lib/cuenta/google.bd.test.ts src/lib/cuenta/registro.bd.test.ts`
Expected: `Failed to resolve import "./registro"` (y `./sesion_web`, `./pruebas/entorno`).

- [ ] **Step 14: Implementar Better Auth y los flujos de registro, entrada y sesión**

- `lib/auth/enlaces_de_un_solo_uso.ts` y el cambio de `servidor.ts` de T16-6: `emailVerification.sendVerificationEmail` pasa a `async (datos) => { await registrarEnlaceDeVerificacion(pool, datos.user.email, datos.token, CLAVES_AUTH.verificacion_correo_vigencia_horas); await enviar(datos); }` (la Tarea 14 ya tiene `enviar`), y `hooks.before` agrega la rama `ctx.path === "/verify-email"`: `consumirEnlaceDeVerificacion(pool, ctx.query.token)`; si es `"no_sirve"`, `throw ctx.redirect(\`${callbackURL ?? "/verificar-correo"}?error=invalid_token\`)`. `registrarEnlaceDeVerificacion` borra `identifier = 'enlace-verificacion:<correo>'` y guarda el hash; `consumirEnlaceDeVerificacion` decodifica el `email` del JWT (`token.split(".")[1]` en base64url, sin verificar la firma, que Better Auth verifica después), busca la fila, compara el hash y el vencimiento, la borra y responde.
- `lib/auth/google_vinculos.ts` y los ganchos de T16-5 en `servidor.ts` (`mapProfileToUser`, composición en `databaseHooks.account.create.before`). `enviarContrasenaCambiada` y `emailAndPassword.onPasswordReset` de T16-7 (en una sola sentencia marca el correo verificado: `UPDATE better_auth."user" SET "emailVerified" = true, "updatedAt" = now() WHERE id = $1`).
- `registro.ts`: `registrarConCorreo` valida con `validarRegistro`, manda `llamarAuth("/sign-up/email", { metodo: "POST", cuerpo: { name, email, password, acepta_terminos: true, callbackURL: "/verificar-correo" }, cabeceras })` con el nombre recortado y el correo normalizado, y traduce: 200 → `revisa_tu_correo`; 422 con `campos` → `errores` (campos `name`→`nombre`, `email`→`correo`, `password`→`contrasena`, `acepta_terminos`→`terminos`); 429 → `demasiadas_solicitudes`; otro error → lanza (la página de error de B0 muestra el código de referencia). `reenviarVerificacion` llama a `/send-verification-email` con `{ email, callbackURL: "/verificar-correo" }`: 2xx o 4xx distinto de 429 → `enviado`; 429 → `demasiadas_solicitudes`; 5xx → `registrarError` y `correo_no_enviado` (T16-4).

- [ ] **Step 15: Ver que pasan**

Run: `npm run prueba:bd -w apps/web -- src/lib/cuenta/google.bd.test.ts src/lib/cuenta/registro.bd.test.ts`
Expected: `16 passed` (6 de Google y 10 de registro). Si `google.bd.test.ts` falla solo en CA7 con `unable_to_link_account`, se aplica el costo de T16-5.

**Parte D · Entrada, recuperación, empresa, invitación y perfil**

- [ ] **Step 16: Escribir las pruebas que fallan y ver que fallan**

`apps/web/src/lib/cuenta/entrada.bd.test.ts`:

```ts
const CLAVE = "clave-de-prueba-1";
const E1 = "11111111-1111-4111-8111-111111111111";

test("RF-PLAT-004.CA1 · entra con correo y contraseña, activa la empresa sugerida y va a /inicio", async () => {
  const id = await env.crearUsuario({ correo: "ana@abasto.test", contrasena: CLAVE });
  await env.sembrarEmpresa({ empresaId: E1, nombre: "Ferretería Prueba Uno SpA", usuarioId: id });
  env.api.responder("GET", "/api/v1/sesion", ok(sesionDeApi({ empresa_sugerida_id: E1, empresas: [{ empresa_id: E1, nombre_fantasia: "Ferretería Prueba Uno SpA", estado: "activa", rol: "administrador" }] })));
  env.api.responder("POST", "/api/v1/sesion/empresa_activa", ok(sesionDeApi({ empresa_activa: empresaActiva("activa") })));
  expect(await entrarConCorreo({ correo: " Ana@Abasto.Test ", contrasena: CLAVE })).toEqual({ estado: "ok", destino: "/inicio" });
  expect(env.jar.tieneSesion()).toBe(true);
  expect(await env.admin.valor(`SELECT "activeOrganizationId" FROM better_auth.session`)).toBe(E1);
  expect(env.api.llamadas.map((l) => `${l.metodo} ${l.ruta}`)).toEqual(["GET /api/v1/sesion", "POST /api/v1/sesion/empresa_activa"]);
});
test.each([["contraseña equivocada", "ana@abasto.test", "otra-clave-larga-9"], ["correo inexistente", "nadie@abasto.test", CLAVE]])(
  "RF-PLAT-004.CA2 · %s: el mismo mensaje y ninguna sesión", async (_caso, correo, contrasena) => {
    await env.crearUsuario({ correo: "ana@abasto.test", contrasena: CLAVE });
    expect(await entrarConCorreo({ correo, contrasena })).toEqual({ estado: "credenciales_invalidas", mensaje: "El correo o la contraseña no son correctos." });
    expect(env.jar.tieneSesion()).toBe(false);
  });
test("RF-PLAT-003.CA4 · con el correo sin verificar no entra y ofrece reenviar", async () => {
  await env.crearUsuario({ correo: "ana@abasto.test", contrasena: CLAVE, verificado: false });
  expect(await entrarConCorreo({ correo: "ana@abasto.test", contrasena: CLAVE })).toEqual({
    estado: "correo_no_verificado", correo: "ana@abasto.test", mensaje: "Confirma tu correo para entrar. ¿No te llegó?" });
  expect(env.jar.tieneSesion()).toBe(false);
});
test("RF-PLAT-004.CA7 · al cerrar sesión se borra en el servidor y la siguiente lectura ya no tiene sesión", async () => {
  await env.crearUsuario({ correo: "ana@abasto.test", contrasena: CLAVE });
  env.api.responder("GET", "/api/v1/sesion", ok(sesionDeApi()));
  await entrarConCorreo({ correo: "ana@abasto.test", contrasena: CLAVE });
  expect(await env.admin.valor(`SELECT count(*)::int FROM better_auth.session`)).toBe(1);
  await cerrarSesion();
  expect(await env.admin.valor(`SELECT count(*)::int FROM better_auth.session`)).toBe(0);
  expect(env.jar.tieneSesion()).toBe(false);
  expect(await leerSesionWeb()).toBeNull();
});
```

`apps/web/src/lib/cuenta/recuperacion.bd.test.ts`:

```ts
const CLAVE = "clave-de-prueba-1", NUEVA = "clave-nueva-2026";
const ASUNTO = "Crea una contraseña nueva en Abasto";
const tokenDe = async (correo: { enlaces: string[] }) => new URL((await env.abrirEnlace(correo.enlaces[0], crearJar())).ubicacion!, "http://localhost:3000").searchParams.get("token")!;

test("RF-PLAT-005.CA1 · siempre el mismo aviso; solo si la cuenta existe sale el enlace, que vence a los 60 minutos", async () => {
  await env.crearUsuario({ correo: "ana@abasto.test", contrasena: CLAVE });
  const aviso = (c: string) => `Si hay una cuenta con ${c}, te enviamos un enlace para crear una contraseña nueva.`;
  expect(await pedirRecuperacion(" Ana@Abasto.Test ")).toEqual({ mensaje: aviso("ana@abasto.test") });
  expect(await pedirRecuperacion("nadie@abasto.test")).toEqual({ mensaje: aviso("nadie@abasto.test") });
  const correos = await env.correos();
  expect(correos.map((c) => [c.asunto, c.destinatario])).toEqual([[ASUNTO, "ana@abasto.test"]]);
  const segundos = await env.admin.valor<number>(`SELECT extract(epoch FROM ("expiresAt" - now()))::int FROM better_auth.verification WHERE identifier LIKE 'reset-password:%'`);
  expect(segundos).toBeGreaterThan(3500); expect(segundos).toBeLessThanOrEqual(3600);
});
test("RF-PLAT-005.CA2 · con el enlace vigente guarda la contraseña, cierra todas las sesiones y avisa que cambió", async () => {
  const id = await env.crearUsuario({ correo: "ana@abasto.test", contrasena: CLAVE });
  await env.crearSesion(id); await env.crearSesion(id);
  const antes = await env.admin.valor(`SELECT password FROM better_auth.account WHERE "providerId" = 'credential'`);
  await pedirRecuperacion("ana@abasto.test");
  const token = await tokenDe((await env.correos())[0]);
  expect(await aplicarRecuperacion({ token, contrasena: NUEVA })).toEqual({ estado: "ok" });
  expect(await env.admin.valor(`SELECT password FROM better_auth.account WHERE "providerId" = 'credential'`)).not.toBe(antes);
  expect(await env.admin.valor(`SELECT count(*)::int FROM better_auth.session`)).toBe(0);
  expect((await env.correos()).map((c) => c.asunto)).toEqual([ASUNTO, "Tu contraseña de Abasto cambió"]);
  env.api.responder("GET", "/api/v1/sesion", ok(sesionDeApi()));
  expect(await entrarConCorreo({ correo: "ana@abasto.test", contrasena: NUEVA })).toMatchObject({ estado: "ok" });
  expect(await entrarConCorreo({ correo: "ana@abasto.test", contrasena: CLAVE })).toMatchObject({ estado: "credenciales_invalidas" });
});
test("RF-PLAT-005.CA2 · recuperar la contraseña también marca el correo como verificado", async () => {
  await env.crearUsuario({ correo: "ana@abasto.test", contrasena: CLAVE, verificado: false });
  await pedirRecuperacion("ana@abasto.test");
  await aplicarRecuperacion({ token: await tokenDe((await env.correos())[0]), contrasena: NUEVA });
  expect(await env.admin.valor(`SELECT "emailVerified" FROM better_auth."user"`)).toBe(true);
});
test("RF-PLAT-005.CA3 · un enlace ya usado no sirve y pide uno nuevo", async () => {
  await env.crearUsuario({ correo: "ana@abasto.test", contrasena: CLAVE });
  await pedirRecuperacion("ana@abasto.test");
  const [correo] = await env.correos();
  const token = await tokenDe(correo);
  await aplicarRecuperacion({ token, contrasena: NUEVA });
  expect(await aplicarRecuperacion({ token, contrasena: "otra-clave-larga-9" })).toEqual({ estado: "enlace_invalido", mensaje: "Este enlace ya no sirve. Pide uno nuevo." });
  expect((await env.abrirEnlace(correo.enlaces[0], crearJar())).ubicacion).toBe("/recuperar-contrasena?error=INVALID_TOKEN");
});
test("RF-PLAT-005.CA2 · una contraseña que no cumple se rechaza y el enlace sigue sirviendo", async () => {
  await env.crearUsuario({ correo: "ana@abasto.test", contrasena: CLAVE });
  await pedirRecuperacion("ana@abasto.test");
  const token = await tokenDe((await env.correos())[0]);
  expect(await aplicarRecuperacion({ token, contrasena: "corta" })).toEqual({ estado: "errores", errores: { contrasena: "Tu contraseña debe tener al menos 10 caracteres y no puede ser tu correo." } });
  expect(await aplicarRecuperacion({ token, contrasena: "ana@abasto.test" })).toMatchObject({ estado: "errores" });
  expect(await aplicarRecuperacion({ token, contrasena: NUEVA })).toEqual({ estado: "ok" });
});
test("RF-PLAT-002.CA6, RF-PLAT-005.CA5 · quien solo tiene Google crea su contraseña con este mismo flujo", async () => {
  await env.entrarConGoogle({ sub: "g-1", email: "beto@abasto.test", email_verified: true, name: "Beto Prueba" });
  await pedirRecuperacion("beto@abasto.test");
  await aplicarRecuperacion({ token: await tokenDe((await env.correos())[0]), contrasena: NUEVA });
  expect(await env.admin.consultar<{ p: string }>(`SELECT "providerId" AS p FROM better_auth.account ORDER BY 1`)).toEqual([{ p: "credential" }, { p: "google" }]);
});
```

`apps/web/src/lib/cuenta/empresa.bd.test.ts`:

```ts
const E1 = "11111111-1111-4111-8111-111111111111";
const I1 = "22222222-2222-4222-8222-222222222222";
const PENDIENTE = { id: I1, empresa_id: E1, empresa_nombre: "Ferretería Prueba Uno SpA", rol: "comprador", invitada_por_nombre: "Ana Prueba", vence_en: "2026-11-09T10:00:00-03:00" };
async function conUsuario() {
  const id = await env.crearUsuario({ correo: "ana@abasto.test", contrasena: "clave-de-prueba-1" });
  env.api.responder("GET", "/api/v1/sesion", ok(sesionDeApi()));
  await entrarConCorreo({ correo: "ana@abasto.test", contrasena: "clave-de-prueba-1" });
  return id;
}

test("RF-PLAT-010.CA1 · pide a la API las invitaciones pendientes de la persona", async () => {
  await conUsuario();
  env.api.responder("GET", "/api/v1/usuarios/yo/invitaciones", ok({ datos: [PENDIENTE], pagina: { limite: 1, siguiente_cursor: null, total: 1 } }));
  expect(await invitacionesPendientes()).toEqual([PENDIENTE]);
});
test("RF-PLAT-010.CA2 · crea la empresa con solo el nombre, la activa y lleva a /inicio", async () => {
  const id = await conUsuario();
  env.api.responder("POST", "/api/v1/registro", async () => { await env.sembrarEmpresa({ empresaId: E1, nombre: "Ferretería Prueba Uno SpA", usuarioId: id }); return ok({ id: E1, nombre_fantasia: "Ferretería Prueba Uno SpA", estado: "activa" }, 201); });
  env.api.responder("POST", "/api/v1/sesion/empresa_activa", ok(sesionDeApi({ empresa_activa: empresaActiva("activa") })));
  expect(await crearMiEmpresa({ nombre: " Ferretería Prueba Uno SpA ", clave: "k1" })).toEqual({ estado: "ok", destino: "/inicio" });
  expect(env.api.llamadas.find((l) => l.ruta === "/api/v1/registro")).toMatchObject({ metodo: "POST", cuerpo: { nombre_fantasia: "Ferretería Prueba Uno SpA" }, idempotencia: "k1" });
  expect(await env.admin.valor(`SELECT "activeOrganizationId" FROM better_auth.session`)).toBe(E1);
});
test("RF-PLAT-010.CA2 · un nombre de un carácter no llega a la API", async () => {
  await conUsuario();
  expect(await crearMiEmpresa({ nombre: "A", clave: "k1" })).toEqual({ estado: "errores", errores: { nombre: "Escribe el nombre de tu empresa, de 2 a 80 caracteres." } });
  expect(env.api.llamadas.some((l) => l.ruta === "/api/v1/registro")).toBe(false);
});
test("RF-PLAT-010.CA5 · si la API dice que ya tiene empresa, va a /inicio", async () => {
  await conUsuario();
  env.api.responder("POST", "/api/v1/registro", falla(409, "YA_TIENE_EMPRESA", "Ya eres parte de una empresa en Abasto, así que no puedes crear otra."));
  expect(await crearMiEmpresa({ nombre: "Ferretería Prueba Uno SpA", clave: "k1" })).toEqual({ estado: "ya_tiene_empresa", destino: "/inicio" });
});
test("RF-PLAT-010.CA4 · si la creación falla, dice «No pudimos crear tu empresa. Prueba de nuevo.» y registra el error", async () => {
  await conUsuario();
  env.api.responder("POST", "/api/v1/registro", falla(500, "ERROR_INTERNO", "Algo falló de nuestro lado. Código de referencia: abc."));
  expect(await crearMiEmpresa({ nombre: "Ferretería Prueba Uno SpA", clave: "k1" })).toEqual({ estado: "error", mensaje: "No pudimos crear tu empresa. Prueba de nuevo." });
  expect(env.api.errores).toHaveLength(1);
});
test("RF-PLAT-010.CA1 · «Aceptar» una invitación pendiente la acepta por su id y activa esa empresa", async () => {
  const id = await conUsuario();
  env.api.responder("POST", `/api/v1/usuarios/yo/invitaciones/${I1}/aceptar`, async () => { await env.sembrarEmpresa({ empresaId: E1, nombre: "Ferretería Prueba Uno SpA", usuarioId: id, rol: "comprador" }); return ok({ membresia: {}, empresa_id: E1 }, 201); });
  env.api.responder("POST", "/api/v1/sesion/empresa_activa", ok(sesionDeApi({ empresa_activa: empresaActiva("activa", "comprador") })));
  expect(await aceptarInvitacionPendiente({ invitacionId: I1, clave: "k2" })).toEqual({ estado: "ok", destino: "/inicio" });
  expect(env.api.llamadas[env.api.llamadas.length - 2]).toMatchObject({ metodo: "POST", ruta: `/api/v1/usuarios/yo/invitaciones/${I1}/aceptar`, idempotencia: "k2" });
});
```

`apps/web/src/lib/cuenta/invitacion.bd.test.ts`:

```ts
const INV = { correo: "beto@abasto.test", rol: "comprador", empresa_nombre: "Ferretería Prueba Uno SpA", invitada_por_nombre: "Ana Prueba", vence_en: "2026-11-09T10:00:00-03:00" };
const E1 = "11111111-1111-4111-8111-111111111111";

test("RF-PLAT-031.CA3 · con la sesión del correo invitado, aceptar crea el acceso y activa la empresa", async () => {
  const id = await env.crearUsuario({ correo: "beto@abasto.test", contrasena: "clave-de-prueba-1" });
  env.api.responder("GET", "/api/v1/sesion", ok(sesionDeApi()));
  await entrarConCorreo({ correo: "beto@abasto.test", contrasena: "clave-de-prueba-1" });
  env.api.responder("POST", "/api/v1/invitaciones/aceptar", async () => { await env.sembrarEmpresa({ empresaId: E1, nombre: INV.empresa_nombre, usuarioId: id, rol: "comprador" }); return ok({ membresia: {}, empresa_id: E1 }, 201); });
  env.api.responder("POST", "/api/v1/sesion/empresa_activa", ok(sesionDeApi({ empresa_activa: empresaActiva("activa", "comprador") })));
  expect(await aceptarConSesion({ token: "tok-1", clave: "k1" })).toEqual({ estado: "ok", destino: "/inicio" });
  expect(env.api.llamadas.find((l) => l.ruta === "/api/v1/invitaciones/aceptar")).toMatchObject({ cuerpo: { token: "tok-1" }, idempotencia: "k1" });
  expect(await env.admin.valor(`SELECT "activeOrganizationId" FROM better_auth.session`)).toBe(E1);
});
test("RF-PLAT-031.CA8 · crear la cuenta desde el enlace da el correo por verificado, acepta y no crea una empresa propia", async () => {
  env.api.responder("POST", "/api/v1/invitaciones/consultar", ok(INV));
  env.api.responder("GET", "/api/v1/sesion", ok(sesionDeApi()));
  env.api.responder("POST", "/api/v1/invitaciones/aceptar", async () => { await env.sembrarEmpresaDeCorreo("beto@abasto.test", { empresaId: E1, nombre: INV.empresa_nombre, rol: "comprador" }); return ok({ membresia: {}, empresa_id: E1 }, 201); });
  env.api.responder("POST", "/api/v1/sesion/empresa_activa", ok(sesionDeApi({ empresa_activa: empresaActiva("activa", "comprador") })));
  const r = await registrarDesdeInvitacion({ token: "tok-1", nombre: "Beto Prueba", contrasena: "clave-de-prueba-1", terminos: true });
  expect(r).toEqual({ estado: "ok", destino: "/inicio" });
  expect(await env.admin.consultar(`SELECT email, "emailVerified" AS verificado, terminos_version FROM better_auth."user"`)).toEqual([{ email: "beto@abasto.test", verificado: true, terminos_version: "1" }]);
  expect(env.jar.tieneSesion()).toBe(true);
  const rutas = env.api.llamadas.map((l) => `${l.metodo} ${l.ruta}`);
  expect(rutas).toEqual(expect.arrayContaining(["POST /api/v1/invitaciones/consultar", "POST /api/v1/invitaciones/aceptar", "POST /api/v1/sesion/empresa_activa"]));
  expect(rutas).not.toContain("POST /api/v1/registro");
});
test("RF-PLAT-001.CA3 · RF-PLAT-031.CA8 · si ya existe una cuenta con el correo invitado no se crea otra ni se confirma nada", async () => {
  await env.crearUsuario({ correo: "beto@abasto.test", contrasena: "clave-ajena-larga-1", verificado: false });
  env.api.responder("POST", "/api/v1/invitaciones/consultar", ok(INV));
  expect(await registrarDesdeInvitacion({ token: "tok-1", nombre: "Beto Prueba", contrasena: "clave-de-prueba-1", terminos: true })).toEqual({
    estado: "cuenta_existente", mensaje: "No pudimos crear tu cuenta con ese correo. Si ya tienes una, usa «Entrar»." });
  expect(await env.admin.consultar(`SELECT "emailVerified" AS verificado FROM better_auth."user"`)).toEqual([{ verificado: false }]);
  expect(env.jar.tieneSesion()).toBe(false);
});
```

(`sembrarEmpresaDeCorreo(correo, datos)` busca el `id` de `better_auth."user"` por correo y llama a `sembrarEmpresa`.)

`apps/web/src/lib/cuenta/perfil.bd.test.ts`:

```ts
const CLAVE = "clave-de-prueba-1", NUEVA = "clave-nueva-2026";
const E1 = "11111111-1111-4111-8111-111111111111", E2 = "33333333-3333-4333-8333-333333333333";
async function conSesion(opciones: { google?: boolean } = {}) {
  const id = await env.crearUsuario({ correo: "ana@abasto.test", nombre: "Ana Prueba", contrasena: CLAVE });
  if (opciones.google) await env.vincularGoogle(id, "g-1");
  env.api.responder("GET", "/api/v1/sesion", ok(sesionDeApi({
    empresas: [{ empresa_id: E1, nombre_fantasia: "Ferretería Prueba Uno SpA", estado: "activa", rol: "administrador" }, { empresa_id: E2, nombre_fantasia: "Bodega Prueba SpA", estado: "activa", rol: "comprador" }] })));
  await entrarConCorreo({ correo: "ana@abasto.test", contrasena: CLAVE });
  return id;
}
const hash = () => env.admin.valor(`SELECT password FROM better_auth.account WHERE "providerId" = 'credential'`);

test("RF-PLAT-006.CA1 · RF-PLAT-006.CA6 · el perfil trae nombre, correo, métodos, empresas con su rol y el texto del correo de contacto", async () => {
  await conSesion({ google: true });
  expect(await cargarPerfil()).toEqual({
    nombre: "Ana Prueba", correo: "ana@abasto.test", revision: 1, textoCorreo: "Para cambiar tu correo escríbenos a contacto@abasto.test.",
    metodos: ["Contraseña", "Google"], tieneContrasena: true,
    empresas: [{ nombre: "Ferretería Prueba Uno SpA", rol: "Administrador" }, { nombre: "Bodega Prueba SpA", rol: "Comprador" }], enlaceAvisos: "/perfil/avisos" });
});
test("RF-PLAT-006.CA2 · el nombre se guarda por la API con la revisión del perfil", async () => {
  await conSesion();
  env.api.responder("PATCH", "/api/v1/usuarios/yo", ok({ id: "u1", correo: "ana@abasto.test", nombre: "Ana María Prueba", es_super_admin: false, revision: 2 }));
  expect(await cambiarNombre({ nombre: " Ana María Prueba ", revision: 1, clave: "k1" })).toEqual({ estado: "ok", nombre: "Ana María Prueba", revision: 2 });
  expect(env.api.llamadas.find((l) => l.metodo === "PATCH")).toMatchObject({ ruta: "/api/v1/usuarios/yo", cuerpo: { nombre: "Ana María Prueba" }, revision: 1 });
});
test("RF-PLAT-006.CA2 · un nombre de un carácter no llega a la API", async () => {
  await conSesion();
  expect(await cambiarNombre({ nombre: "A", revision: 1, clave: "k1" })).toEqual({ estado: "errores", errores: { nombre: "Escribe tu nombre, de 2 a 80 caracteres." } });
  expect(env.api.llamadas.some((l) => l.metodo === "PATCH")).toBe(false);
});
test("RF-PLAT-006.CA2 · si el perfil cambió en otra ventana, pide recargar", async () => {
  await conSesion();
  env.api.responder("PATCH", "/api/v1/usuarios/yo", falla(412, "REVISION_DESACTUALIZADA", "La información cambió.", { revision_actual: 2 }));
  expect(await cambiarNombre({ nombre: "Ana María Prueba", revision: 1, clave: "k1" })).toEqual({ estado: "desactualizado", mensaje: "Tu perfil cambió desde otra ventana. Recarga la página y vuelve a intentarlo." });
});
test("RF-PLAT-006.CA3 · cambiar la contraseña la guarda, cierra las otras sesiones y avisa por correo", async () => {
  const id = await conSesion();
  await env.crearSesion(id);
  const antes = await hash();
  expect(await cambiarContrasena({ actual: CLAVE, nueva: NUEVA })).toEqual({ estado: "ok" });
  expect(await hash()).not.toBe(antes);
  expect(await env.admin.valor(`SELECT count(*)::int FROM better_auth.session`)).toBe(1);
  expect((await env.correos()).map((c) => [c.asunto, c.destinatario])).toEqual([["Tu contraseña de Abasto cambió", "ana@abasto.test"]]);
});
test("RF-PLAT-006.CA4 · con la contraseña actual equivocada no cambia nada", async () => {
  const id = await conSesion();
  await env.crearSesion(id);
  const antes = await hash();
  env.api.reautenticacion = "contrasena_incorrecta";
  expect(await cambiarContrasena({ actual: "otra-clave-larga-9", nueva: NUEVA })).toEqual({ estado: "contrasena_actual_incorrecta", mensaje: "Tu contraseña actual no es correcta." });
  expect(await hash()).toBe(antes);
  expect(await env.admin.valor(`SELECT count(*)::int FROM better_auth.session`)).toBe(2);
  expect(await env.correos()).toEqual([]);
});
test("RF-PLAT-006.CA3 · una contraseña nueva que no cumple se rechaza antes de tocar nada", async () => {
  await conSesion();
  expect(await cambiarContrasena({ actual: CLAVE, nueva: "corta" })).toEqual({ estado: "errores", errores: { nueva: "Tu contraseña debe tener al menos 10 caracteres y no puede ser tu correo." } });
});
test("RF-PLAT-008.CA1 · eliminar la cuenta con la contraseña manda la baja a la API con su clave", async () => {
  await conSesion();
  env.api.responder("POST", "/api/v1/usuarios/yo/eliminar", ok({ usuario_id: "u1", eliminado_en: "2026-11-02T10:00:00-03:00" }, 202));
  expect(await eliminarMiCuenta({ contrasena: CLAVE, clave: "k9" })).toEqual({ estado: "eliminada" });
  expect(env.api.llamadas.find((l) => l.ruta === "/api/v1/usuarios/yo/eliminar")).toMatchObject({ metodo: "POST", idempotencia: "k9" });
  expect(env.jar.tieneSesion()).toBe(false);
});
test("RF-PLAT-008.CA1 · con la contraseña equivocada no se llama a la API", async () => {
  await conSesion();
  env.api.reautenticacion = "contrasena_incorrecta";
  expect(await eliminarMiCuenta({ contrasena: "otra-clave-larga-9", clave: "k9" })).toEqual({ estado: "contrasena_incorrecta", mensaje: "Tu contraseña actual no es correcta." });
  expect(env.api.llamadas.some((l) => l.ruta === "/api/v1/usuarios/yo/eliminar")).toBe(false);
});
test("RF-PLAT-008.CA2 · si es el único Administrador, muestra el texto de la API y no cambia nada", async () => {
  await conSesion();
  const texto = "Antes de eliminar tu cuenta, nombra a otro Administrador en Ferretería Prueba Uno SpA o pide el borrado de la empresa.";
  env.api.responder("POST", "/api/v1/usuarios/yo/eliminar", falla(409, "ULTIMO_ADMINISTRADOR", texto, { empresa_id: E1 }));
  expect(await eliminarMiCuenta({ contrasena: CLAVE, clave: "k9" })).toEqual({ estado: "rechazada", mensaje: texto });
  expect(env.jar.tieneSesion()).toBe(true);
});
test("RF-PLAT-008.CA1 · quien solo tiene Google vuelve a entrar y la API exige la reautenticación vigente", async () => {
  await conSesion({ google: true });
  env.api.responder("POST", "/api/v1/usuarios/yo/eliminar", falla(403, "REAUTENTICACION_REQUERIDA", "Confirma tu identidad."));
  expect(await eliminarMiCuenta({ contrasena: null, clave: "k9" })).toEqual({ estado: "reautenticacion_requerida", mensaje: "Confirma tu identidad para eliminar tu cuenta." });
  expect(env.api.reautenticaciones).toEqual([]);
});
test("RF-PLAT-005.CA5 · «Crear una contraseña» manda el enlace de recuperación al correo", async () => {
  await env.entrarConGoogle({ sub: "g-1", email: "ana@abasto.test", email_verified: true, name: "Ana Prueba" });
  env.api.responder("GET", "/api/v1/sesion", ok(sesionDeApi()));
  expect(await crearContrasenaPorCorreo()).toEqual({ mensaje: "Si hay una cuenta con ana@abasto.test, te enviamos un enlace para crear una contraseña nueva." });
  expect((await env.correos()).map((c) => c.asunto)).toEqual(["Crea una contraseña nueva en Abasto"]);
});
```

(Los seis archivos `*.bd.test.ts` empiezan con el bloque de `vi.mock` del Step 9, importan lo que usan y declaran `let env: Entorno` con `beforeEach(levantarEntorno)` y `afterEach(cerrar)` como el de Google; `api.reautenticaciones` guarda las contraseñas que recibió `reautenticar`.)

Run: `npm run prueba:bd -w apps/web -- src/lib/cuenta`
Expected: `Failed to resolve import "./entrada"` (y `./recuperacion`, `./empresa`, `./perfil`).

- [ ] **Step 17: Implementar entrada, recuperación, empresa, invitación y perfil**

- `entrada.ts`: `entrarConCorreo` normaliza el correo, llama a `llamarAuth("/sign-in/email", { metodo: "POST", cuerpo: { email, password }, cabeceras })`; si es 200, `copiarCookies(respuesta, await cookies())` y `{ estado: "ok", destino: await resolverDestino() }`; si no, `clasificarErrorDeEntrada(estado, error.codigo)` decide entre los otros tres estados (con `MENSAJES`) o lanza. `cerrarSesion` llama a `/sign-out` con `cuerpo: {}`, copia las cookies (que vienen vencidas) y borra además las cookies de sesión que queden; `iniciarGoogle(destino)` llama a `/sign-in/social` con `{ provider: "google", callbackURL: destino, errorCallbackURL: "/entrar" }` y devuelve la `url`.
- `recuperacion.ts`: `pedirRecuperacion` normaliza, llama a `/request-password-reset` con `{ email, redirectTo: "/recuperar-contrasena" }`, ignora el resultado (registra un 5xx con `registrarError`) y devuelve siempre `MENSAJES.recuperacionEnviada(correo)`. `aplicarRecuperacion`: contraseña vacía o de menos de `CLAVES_AUTH.contrasena_largo_min` → `errores` sin llamar; llama a `/reset-password` con `{ newPassword, token }`; 200 → `ok`; 422 cuyo error trae un campo de contraseña o un `mensaje` que empieza con "Tu contraseña" → `errores.contrasena`; cualquier otro 4xx → `enlace_invalido` con `MENSAJES.recuperacionNoSirve`.
- `empresa.ts` (`crearMiEmpresa`: `validarNombreEmpresa`; `POST /api/v1/registro` con `{ nombre_fantasia }` e `idempotencia`; 201 → `destinoTrasEntrar(await activarEmpresa(datos.id))`, que da `"/inicio"`; 409 `YA_TIENE_EMPRESA` → `ya_tiene_empresa`; otro error → `registrarError` y `error` con `MENSAJES.noPudimosCrearEmpresa`. `aceptarInvitacionPendiente` igual con la ruta por id. `invitacionesPendientes` devuelve `datos`), `invitacion.ts` (`aceptarConSesion`: `POST /api/v1/invitaciones/aceptar`; error → `mensajeDeErrorDeInvitacion(error) ?? error.mensaje`; éxito → `destinoTrasEntrar(await activarEmpresa(datos.empresa_id))`; `registrarDesdeInvitacion` según T16-8, con `validarRegistro` salvo el correo, y el UPDATE de `emailVerified` por `obtenerAuth().dependencias.pool`).
- `perfil.ts`: `cargarPerfil` (`sesionActual()` y `leerSesionWeb()`; métodos con `SELECT "providerId" FROM better_auth.account WHERE "userId" = $1` y la etiqueta `credential` → "Contraseña", `google` → "Google"; empresas con `etiquetaDeRol`; `textoCorreo` con `correoDeContacto()`), `cambiarNombre` (valida; `PATCH /api/v1/usuarios/yo` con `revision`; 412 → `desactualizado`), `cambiarContrasena` (valida la nueva con `problemaDeContrasena(nueva, correo)`; `reautenticar(actual)`: `contrasena_incorrecta` → `contrasena_actual_incorrecta`, `bloqueada` → `bloqueada`; `/change-password` con `{ currentPassword, newPassword, revokeOtherSessions: true }`; copia las cookies; `enviarContrasenaCambiada`), `eliminarMiCuenta` (con contraseña: `reautenticar` y los mismos dos fallos; con `null` no la llama; `POST /api/v1/usuarios/yo/eliminar` con `idempotencia`; 202 → borra las cookies de sesión y `eliminada`; 403 `REAUTENTICACION_REQUERIDA` → `reautenticacion_requerida`; otro error → `rechazada` con `error.mensaje`) y `crearContrasenaPorCorreo` (`pedirRecuperacion(sesion.correo)`).

- [ ] **Step 18: Ver que pasan**

Run: `npm run prueba:bd -w apps/web -- src/lib/cuenta && npm run prueba -w apps/web -- src/lib/cuenta`
Expected: `48 passed` con base (10 de registro, 5 de entrada, 6 de recuperación, 6 de Google, 6 de empresa, 3 de invitación y 12 de perfil) y `68 passed` sin base (los mismos del Step 12, ahora con `terminos` e `invitacion` completos), con `Type Errors: no errors`.

**Parte E · Recorridos de Playwright y páginas**

- [ ] **Step 19: Escribir el recorrido de Playwright**

`pruebas_e2e/playwright.config.ts`: `workers: 1`, `fullyParallel: false`, y en el `env` de los dos `webServer` `ABASTO_BUZON_DIR` (la variable del entorno de la corrida o `test-results/buzon` junto a la configuración, creada al cargar la configuración, que también la fija en `process.env` para los procesos de prueba).

`pruebas_e2e/pruebas/utiles_cuenta.ts`: `carpetaBuzon()`; `correoUnico(prefijo: string): string` (`<prefijo>.<instante en base 36><contador>@abasto.test`); `esperarCorreo(destinatario: string, asunto: RegExp, opciones?: { indice?: number }): Promise<{ asunto: string; enlaces: string[] }>` (lee los `.json` cada 200 ms hasta 15 s); `ipUnica(): string` (`198.51.100.<n>`, una distinta por prueba); `CLAVE = "clave-de-prueba-1"` y `NUEVA = "clave-nueva-2026"`.

`pruebas_e2e/pruebas/cuenta.spec.ts`:

```ts
import { expect, test, type Page } from "@playwright/test";

import { CLAVE, NUEVA, correoUnico, esperarCorreo, ipUnica } from "./utiles_cuenta";

test.beforeEach(async ({ context }) => { await context.setExtraHTTPHeaders({ "x-forwarded-for": ipUnica() }); });

async function registrarYCrearEmpresa(page: Page): Promise<string> {
  const correo = correoUnico("ana");
  await page.goto("/registro");
  await page.getByLabel("Nombre").fill("Ana Prueba");
  await page.getByLabel("Correo").fill(correo);
  await page.getByLabel("Contraseña").fill(CLAVE);
  await page.getByLabel("Acepto los Términos y la Política de privacidad").check();
  await page.getByRole("button", { name: "Crear cuenta" }).click();
  await expect(page.getByText(`Revisa tu correo: te enviamos un enlace a ${correo} para continuar.`)).toBeVisible();
  const { enlaces } = await esperarCorreo(correo, /Confirma tu correo en Abasto/);
  await page.goto(enlaces[0]);
  await expect(page).toHaveURL(/\/crear-empresa$/);
  await page.getByLabel("Nombre de tu empresa").fill("Ferretería Prueba Uno SpA");
  await page.getByRole("button", { name: "Crear mi empresa" }).click();
  await expect(page).toHaveURL(/\/inicio$/);
  return correo;
}
async function salir(page: Page) {
  await page.goto("/perfil");
  await page.getByRole("button", { name: "Cerrar sesión" }).click();
  await expect(page).toHaveURL(/\/entrar/);
}

test("RF-PLAT-001.CA1 · RF-PLAT-003.CA2 · RF-PLAT-010.CA1 · registro, verificación y creación de la empresa", async ({ page, browser }) => {
  const correo = correoUnico("ana");
  await page.goto("/registro");
  await page.getByLabel("Nombre").fill("Ana Prueba"); await page.getByLabel("Correo").fill(correo); await page.getByLabel("Contraseña").fill(CLAVE);
  await page.getByLabel("Acepto los Términos y la Política de privacidad").check();
  await page.getByRole("button", { name: "Crear cuenta" }).click();
  await expect(page.getByText(`Revisa tu correo: te enviamos un enlace a ${correo} para continuar.`)).toBeVisible();
  const { enlaces } = await esperarCorreo(correo, /Confirma tu correo en Abasto/);
  await page.goto(enlaces[0]);
  await expect(page).toHaveURL(/\/crear-empresa$/);
  const otro = await browser.newContext({ extraHTTPHeaders: { "x-forwarded-for": ipUnica() } });
  const segunda = await otro.newPage();
  await segunda.goto(enlaces[0]);
  await expect(segunda.getByText("Este enlace ya no sirve.")).toBeVisible();
  await expect(segunda.getByRole("button", { name: "Enviar un enlace nuevo" })).toBeVisible();
  await otro.close();
  await page.getByLabel("Nombre de tu empresa").fill("Ferretería Prueba Uno SpA");
  await page.getByRole("button", { name: "Crear mi empresa" }).click();
  await expect(page).toHaveURL(/\/inicio$/);
  await expect(page.getByText("Ferretería Prueba Uno SpA").first()).toBeVisible();
});

test("RF-PLAT-004.CA1 · RF-PLAT-004.CA2 · RF-PLAT-004.CA7 · entrada, error de credenciales y salida", async ({ page }) => {
  const correo = await registrarYCrearEmpresa(page);
  await salir(page);
  await page.goto("/perfil");
  await expect(page).toHaveURL(/\/entrar/);
  await page.getByLabel("Correo").fill(correo); await page.getByLabel("Contraseña").fill("otra-clave-larga-9");
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect(page.getByText("El correo o la contraseña no son correctos.")).toBeVisible();
  await page.getByLabel("Contraseña").fill(CLAVE);
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect(page).toHaveURL(/\/inicio$/);
});

test("RF-PLAT-005.CA1 · RF-PLAT-005.CA2 · RF-PLAT-005.CA3 · recuperación de la contraseña", async ({ page }) => {
  const correo = await registrarYCrearEmpresa(page);
  await salir(page);
  await page.goto("/recuperar-contrasena");
  await page.getByLabel("Correo").fill(correo);
  await page.getByRole("button", { name: "Enviar enlace" }).click();
  await expect(page.getByText(`Si hay una cuenta con ${correo}, te enviamos un enlace para crear una contraseña nueva.`)).toBeVisible();
  const { enlaces } = await esperarCorreo(correo, /Crea una contraseña nueva en Abasto/);
  await page.goto(enlaces[0]);
  await expect(page).toHaveURL(/\/recuperar-contrasena\?token=/);
  await page.getByLabel("Contraseña nueva").fill(NUEVA);
  await page.getByRole("button", { name: "Guardar contraseña" }).click();
  await expect(page).toHaveURL(/\/entrar/);
  await expect(page.getByText("Tu contraseña cambió. Ya puedes entrar con la nueva.")).toBeVisible();
  await esperarCorreo(correo, /Tu contraseña de Abasto cambió/);
  await page.getByLabel("Correo").fill(correo); await page.getByLabel("Contraseña").fill(NUEVA);
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect(page).toHaveURL(/\/inicio$/);
  await salir(page);
  await page.goto(enlaces[0]);
  await expect(page.getByText("Este enlace ya no sirve. Pide uno nuevo.")).toBeVisible();
});

test("RF-PLAT-003.CA4 · RF-PLAT-003.CA5 · sin verificar no entra, y «Reenviar» invalida el enlace anterior", async ({ page }) => {
  const correo = correoUnico("beto");
  await page.goto("/registro");
  await page.getByLabel("Nombre").fill("Beto Prueba"); await page.getByLabel("Correo").fill(correo); await page.getByLabel("Contraseña").fill(CLAVE);
  await page.getByLabel("Acepto los Términos y la Política de privacidad").check();
  await page.getByRole("button", { name: "Crear cuenta" }).click();
  const primero = await esperarCorreo(correo, /Confirma tu correo en Abasto/);
  await page.goto("/entrar");
  await page.getByLabel("Correo").fill(correo); await page.getByLabel("Contraseña").fill(CLAVE);
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect(page.getByText("Confirma tu correo para entrar. ¿No te llegó?")).toBeVisible();
  await page.getByRole("button", { name: "Reenviar" }).click();
  const segundo = await esperarCorreo(correo, /Confirma tu correo en Abasto/, { indice: 1 });
  await page.goto(primero.enlaces[0]);
  await expect(page.getByText("Este enlace ya no sirve.")).toBeVisible();
  await page.goto(segundo.enlaces[0]);
  await expect(page).toHaveURL(/\/crear-empresa$/);
});

for (const ancho of [1280, 360]) {
  for (const ruta of ["/registro", "/entrar", "/recuperar-contrasena"]) {
    test(`RNF-ARQ-001.CA2 · ${ruta} sin desplazamiento horizontal a ${ancho} px`, async ({ page }) => {
      await page.setViewportSize({ width: ancho, height: 800 });
      await page.goto(ruta);
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
    });
  }
}
```

- [ ] **Step 20: Ver que falla**

Run: `set -a && . ./.env && set +a && npm run build -w apps/web && WEB_URL=http://localhost:3000 BETTER_AUTH_URL=http://localhost:3000 ABASTO_AMBIENTE=ci PLAYWRIGHT_BROWSERS_PATH="$HOME/.cache/ms-playwright" npx --no-install playwright test -c pruebas_e2e --project=chromium pruebas/cuenta.spec.ts`
Expected: `4 failed, 6 passed`: los cuatro recorridos fallan con `Timeout … getByLabel('Nombre')` (las rutas dan el 404 de la web base) y las seis de ancho pasan porque el 404 no desborda.

- [ ] **Step 21: Escribir las acciones y las páginas**

Cada `page.tsx` es un componente de servidor que carga con `lib/cuenta`, genera la `clave` con `crypto.randomUUID()` y entrega a la vista; cada `acciones.ts` (`"use server"`) valida el `FormData`, llama a la función de `lib/cuenta` y devuelve el estado (para `useActionState` en `formulario.tsx`) o hace `redirect(destino)`. Ninguna acción devuelve datos de sesión ni tokens, y ninguna página pone un correo o un nombre en la URL.

- `/registro`: `?invitacion=<token>` llama a `verInvitacion` y pasa `correoInvitado` a la vista; la acción manda a `registrarDesdeInvitacion` y a `redirect`. Si ya hay sesión, `redirect(await resolverDestino())`.
- `/entrar`: `?aviso=` y `?error=` a la vista; `?invitacion=<token>` hace que, tras entrar, el destino sea `/invitacion/<token>`. La acción de Google llama a `iniciarGoogle` y `redirect(url)`; "Reenviar" llama a `reenviarVerificacion`.
- `/recuperar-contrasena`: sin parámetros, `pedir`; con `?token=`, `nueva`; con `?error=`, `invalido`. La acción de la contraseña nueva termina en `redirect("/entrar?aviso=contrasena_cambiada")`.
- `/terminos-pendientes`, `/crear-empresa` (si la sesión ya tiene `empresa_activa`, `redirect("/inicio")`, RF-PLAT-010.CA5), `/sin-acceso` (con `leerAcceso()`; si es nulo, `redirect("/entrar")`) y `/invitacion/[token]` (`verInvitacion`, la sesión de Better Auth y `estadoParaSesion`; "Continuar con Google" usa `iniciarGoogle("/invitacion/<token>")`; "Aceptar invitación" llama a `aceptarConSesion`). Cada una sin sesión redirige a `/entrar` salvo `/registro`, `/entrar`, `/verificar-correo`, `/recuperar-contrasena` e invitación.
- `/perfil` (en `(app)`): `cargarPerfil()` o `redirect("/entrar")`; `?confirmar=eliminar` pone `confirmandoEliminar`; "Volver a entrar con Google" usa `iniciarGoogle("/perfil?confirmar=eliminar")`; tras `eliminada`, `redirect("/")`.

- [ ] **Step 22: Ver que pasan**

Run: `set -a && . ./.env && set +a && npm run build -w apps/web && WEB_URL=http://localhost:3000 BETTER_AUTH_URL=http://localhost:3000 ABASTO_AMBIENTE=ci PLAYWRIGHT_BROWSERS_PATH="$HOME/.cache/ms-playwright" npx --no-install playwright test -c pruebas_e2e pruebas/cuenta.spec.ts`
Expected: `30 passed` (10 pruebas × 3 navegadores). Si una falla por tasa (429), se revisa que `ipUnica()` se esté enviando en `X-Forwarded-For` (decisión 14.7).

**Verificación y commits**

- [ ] **Step 23: Verificación completa**

Run: `uv run python -m infra.ci.verificar_local`
Expected: todo en verde: las 9 verificaciones de B0 más `npm run prueba:bd -w apps/web` (decisión 14.16), incluidas la prueba de igualdad de funciones `SECURITY DEFINER` con §3.3.4, la regla estática de la Tarea 14 (ningún archivo fuera de `lib/auth/` llama a `auth.api.signUpEmail`, `signInEmail`, `requestPasswordReset`, `sendVerificationEmail`, `resetPassword` ni `changePassword`: esta tarea solo usa `llamarAuth`), la deriva del contrato y de los tipos, y las pruebas de `calidad` de que cada título de Vitest y Playwright empieza con un ID de criterio existente. La entrada con la cuenta real de Google y la demostración de las dos pymes son de la Tarea 18.

- [ ] **Step 24: Commits**

```bash
git add apps/web/src/lib/cuenta apps/web/src/lib/auth
git commit -m "feat(web): reglas, destinos y flujos de cuenta con Better Auth y Google simulado"
git add apps/web/src/app pruebas_e2e
git commit -m "feat(web): pantallas de registro, entrada, correo, contraseña, empresa, invitación y perfil"
```
