### Task 17: Pantallas de empresa, sucursales, equipo, auditoría y avisos

**Revisión de Alembic (D43):** no.

Cumple 01 RF-PLAT-063.CA2, CA3 y CA4 (los mensajes de límite según rol y plan; CA4 se prueba con la función de mensajes porque en B1 ningún Comprador ni Encargado tiene una pantalla que choque con un límite); RF-PLAT-101.CA1, CA2 y CA4; RF-PLAT-110.CA1 a CA5 (el ícono de la barra es de la Tarea 15; aquí están su contador, su ruta y su refresco); RF-PLAT-111.CA2; RF-PLAT-012.CA5. Aporta la mitad visible, sin cerrarla (la cierra la tarea que la declara, y esta lleva su propia prueba con el mismo ID), de 01 RF-PLAT-011.CA1, CA3, CA5 y CA6 (Tarea 11); RF-PLAT-020.CA1, CA3, CA4 y CA5 (Tarea 11); RF-PLAT-030.CA1, CA3, CA5 y CA6 (Tarea 12); RF-PLAT-032.CA1 y CA4 (Tarea 12); RF-PLAT-033.CA1 sin la columna de 2FA, que es de B10 (Tarea 12); RF-PLAT-034.CA5 (Tarea 12); RF-PLAT-101.CA3 (Tarea 13). La reautenticación con contraseña o con Google (D15) se usa aquí y se define en las Tareas 8, 12 y 14. 01 RF-PLAT-021 y sus textos de bodega central no se dibujan: son de B5.

No requiere del fundador: todo corre en el PC con datos sintéticos y sin cuentas. La entrada real con Google para reautenticar se comprueba en la Tarea 18; aquí se prueba con funciones inyectadas (D17).

Rama y worktree: `b1/t17-pantallas-de-configuracion-y-avisos`, desde `main` con las Tareas 11, 12, 13 y 16 unidas.

**Files:**
- Create (lógica pura, sin React; cada archivo con su prueba): `apps/web/src/lib/pantallas/llamada.ts`, `servidor.ts` (solo servidor), `rutas_api.ts`, `sesion.ts`, `formato.ts`, `guardia.ts`, `limites.ts`, `errores.ts`, `ejecutar.ts`, `pendiente.ts`, `idempotencia.ts`, `empresa.ts`, `sucursales.ts`, `usuarios.ts`, `auditoria.ts`, `avisos.ts`, `avisos_etiquetas.ts`, `preferencias.ts`, `contador.ts`, `pendiente.servidor.ts`
- Create (solo pruebas): `apps/web/src/lib/pantallas/utiles_pantallas.ts`, `apps/web/src/lib/pantallas/utiles_dom.ts`
- Create (pantallas): `apps/web/src/app/(app)/configuracion/empresa/page.tsx`, `configuracion/sucursales/page.tsx`, `configuracion/usuarios/page.tsx`, `configuracion/plan/page.tsx`, `apps/web/src/app/(app)/auditoria/page.tsx`, `apps/web/src/app/(app)/avisos/page.tsx`, `avisos/contador/route.ts`, `apps/web/src/app/(app)/perfil/avisos/page.tsx`, y en cada carpeta de configuración su `acciones.ts` (`"use server"`, solo cablea `dependenciasReales()` y llama al ejecutor)
- Create (componentes): `apps/web/src/componentes/configuracion/FormularioEmpresa.tsx`, `PantallaSucursales.tsx`, `FormularioSucursal.tsx`, `PantallaUsuarios.tsx`, `DialogoReautenticar.tsx`, `TablaAuditoria.tsx`, `FiltrosAuditoria.tsx`, `ListaAvisos.tsx`, `FormularioPreferencias.tsx`, `PaginaPlanPago.tsx`
- Create (infraestructura de pruebas): `infra/seeds/avisos_de_prueba.py` (cuatro subcomandos, ver Interfaces), `pruebas_e2e/pruebas/ayudas/equipo.ts`, `pruebas_e2e/pruebas/b1_configuracion.spec.ts`
- Modify: `apps/web/src/componentes/Campana.tsx` (Tarea 15: el contador pasa a `iniciarRefresco`); el módulo del menú de la Tarea 15 (solo si le falta una de las seis rutas de esta tarea); `apps/web/src/lib/claves_auth.generado.ts` y su generador (solo si le falta `correo_contacto_plataforma`; ver Step 0); `pruebas_e2e/playwright.config.ts` (solo si no pasa `ABASTO_BUZON_DIR` a la API y a la web)
- Test: `apps/web/src/lib/pantallas/*.test.ts` y `*.dom.test.ts` (uno por módulo, nombres en el Step 1), `apps/web/src/api/esquema.pantallas.test-d.ts`, `apps/api/pruebas/calidad/test_pantallas_web.py`, `apps/api/pruebas/bd/test_avisos_de_prueba.py`, `pruebas_e2e/pruebas/b1_configuracion.spec.ts`

**Decisiones del plan de esta tarea** (el controlador las copia a "Desviaciones y decisiones del plan" del encabezado al unir las partes):

- Decisión del plan (T17-1): las pantallas se parten en tres capas. (a) `lib/pantallas/*`: cargadores (`cargarX(llamar, sesion)`) y ejecutores (`ejecutarX(deps, datos)`) puros, que reciben la llamada a la API y la reautenticación como parámetros. (b) Componentes de `componentes/configuracion/` que solo dibujan lo que reciben. (c) `page.tsx` y `acciones.ts`, que cablean `llamarApiReal` y no tienen lógica. — por qué: Vitest no renderiza Server Components asíncronos ni Server Actions, y esta división deja cada regla de 01 con una prueba que corre en segundos; Playwright prueba el cableado. — costo si me equivoco: mover funciones entre archivos.
- Decisión del plan (T17-2): la web llama a la API solo a través del tipo `LlamarApi` de `llamada.ts`, y `servidor.ts` lo implementa sobre `apps/web/src/lib/api.ts` de la Tarea 14 en menos de 30 líneas. — por qué: la Tarea 14 todavía no está en `main` cuando se escribe este plan y no fija la firma exacta de su función; así solo cambia un archivo si su nombre difiere. — costo si me equivoco: ajustar `servidor.ts` (el Step 0 lo comprueba).
- Decisión del plan (T17-3): los cuerpos y las salidas de las Tareas 11, 12 y 13 se leen con los nombres de campo de 07 §3.4.1 y RF-API-008, más estos campos que 07 no lista y que se asumen por 01 (el Step 0 los compara con `apps/api/openapi.json` y la prueba de tipos `esquema.pantallas.test-d.ts` los vigila): `membresia.usuario.ultimo_acceso_en` (RF-PLAT-033.CA1), `invitacion.invitada_por_nombre` (RF-PLAT-032.CA1), `notificacion.empresa_id` y `notificacion.empresa_nombre` (RF-PLAT-110.CA2), `auditoria.actor_nombre`, `actor_rol` y `accion_texto` (RF-PLAT-101.CA1 y CA4), y `DELETE /api/v1/sucursales/{id}` con `If-Match` y 204 (patrón de RF-API-009.CA2). — por qué: esos requisitos las exigen y 07 no las nombra. — costo si me equivoco: renombrar una propiedad en `tipos` y en `rutas_api.ts`; la Tarea que las produce se corrige si no las trae.
- Decisión del plan (T17-4): la `Idempotency-Key` la genera el servidor de la web (`crypto.randomUUID()` en `idempotencia.ts`) al dibujar cada formulario y la lleva en un campo oculto `clave`; después de cada resultado, sea éxito o error, el ejecutor devuelve en el estado una clave nueva y el formulario la usa. Dos clics sobre el mismo envío mandan la misma clave y la API responde una sola vez (Tarea 9); un reintento después de un error manda una clave nueva porque la API guarda también las respuestas 4xx. — por qué: "una clave por envío" sin que el navegador invente identificadores. — costo si me equivoco: un envío duplicado que la API igual rechaza por unicidad.
- Decisión del plan (T17-5, corregida en la revisión del plan): cuando la API responde 403 `REAUTENTICACION_REQUERIDA`, el ejecutor guarda la operación en la cookie `abasto_pendiente` sellada por `sellarPendiente` (`lib/pantallas/pendiente.ts`): el valor es `<iv>.<cifrado>.<etiqueta>` en base64url, con AES-256-GCM sobre el JSON `{v: 1, sid, vence, op}` (`sid` = el id de la sesión de Better Auth de `sesionActual()`, `vence` = ahora + `CLAVES_AUTH.reautenticacion_vigencia_minutos` minutos), el `sid` también como dato asociado y la clave derivada de `BETTER_AUTH_SECRET` con HKDF-SHA256 (`info = "abasto_pendiente/v1"`; el secreto nunca se usa directo). La etiqueta de GCM cumple el papel de la firma HMAC que pidió la revisión y además deja el correo de la persona invitada fuera de la vista. Atributos: HttpOnly, SameSite=Lax, `Secure` según `cookiesSeguras` (Tarea 14), `Path=/configuracion/usuarios` y `Max-Age = reautenticacion_vigencia_minutos × 60`. `abrirPendiente` devuelve `null` (y `leerPendiente` borra la cookie) si no descifra, si `v` no es 1, si el `sid` no es el de la sesión actual o si venció. Cancelar el diálogo llama a la acción de servidor `cancelarPendiente`, que la borra. Abrir `/configuracion/usuarios?reanudar=1` (un GET, la vuelta de Google) no ejecuta nada: la página llama a `cargarPendiente` y, si hay una operación válida, muestra el aviso "Volviste de confirmar con Google. ¿Seguimos con la acción que dejaste a medias?" con los botones "Confirmar" (envía por POST la acción de servidor `reanudar`) y "Cancelar" (`cancelarPendiente`). La API vuelve a decidir permisos, límites y reautenticación al repetir. — por qué: el enlace de retorno de Google no puede llevar el correo en la URL (privacidad: nada personal en la consulta), y una cookie sin sellar, sin vencimiento y ejecutada por un GET dejaría que un enlace o otro servidor de `localhost` (las cookies no se aíslan por puerto) repitiera una mutación sensible dentro de los 10 minutos de cualquier ingreso nuevo. — costo si me equivoco: si la persona tarda más de `reautenticacion_vigencia_minutos` en volver de Google, la operación se pierde y la vuelve a pedir.
- Decisión del plan (T17-6): en "Usuarios" el botón "Invitar" no se deshabilita en el límite: la API es la que decide (409 `LIMITE_PLAN_EXCEDIDO`) y la pantalla muestra el mensaje de 063 con la lista tal como la dejó la API. En "Sucursales", en cambio, "Agregar sucursal" sí se deshabilita cuando `uso >= limite` (RF-PLAT-020.CA5). — por qué: la demo de B1 exige que la segunda invitación choque con el límite y muestre el mensaje de Gratis; el límite de usuarios cuenta invitaciones y vence solo. — costo si me equivoco: deshabilitar también ese botón (1 condición).
- Decisión del plan (T17-7): "Quiero el plan Pago" lleva a `/configuracion/plan`, que en B1 dice "Muy pronto podrás pedir el plan Pago desde aquí. Mientras tanto, escríbenos a <correo_contacto_plataforma>." (B2 la reemplaza con "Plan y uso"). El correo de contacto se lee de `CLAVES_AUTH.correo_contacto_plataforma` (D23: la web no lee `abasto`). — por qué: 01 RF-PLAT-070 es de B2 y la Tarea 16 necesita la misma clave para el mensaje de empresa suspendida. — costo si me equivoco: agregar la clave a la lista del generador (Step 0).
- Decisión del plan (T17-8): el filtro "Acción" de la auditoría es un `<select>` con los 18 códigos que emite B1 (`ACCIONES_DE_AUDITORIA`, con su rótulo) y el de "Sobre qué" con 5 entidades; cada bloque que agrega una acción agrega su opción, y una prueba de `calidad` exige que cada código de la lista exista en el `StrEnum` de `abasto_api/auditoria/acciones.py`. Las filas, en cambio, muestran siempre el texto de la API (`accion_texto`) y, si falta, el código (RF-PLAT-101.CA4). El filtro "Acceso de soporte" no tiene lista en B1 (las rutas de accesos son de B2): cada fila hecha en modo soporte muestra un enlace "Acceso de soporte" a `?acceso_soporte_id=<id>` y la pantalla muestra el filtro activo con "Quitar". — por qué: la API acepta el filtro y B1 no tiene de dónde listar accesos. — costo si me equivoco: agregar el `select` cuando exista la ruta (B2).
- Decisión del plan (T17-9): las fechas del filtro se envían como instantes con el desfase de America/Santiago vigente a mediodía de ese día (`2026-11-01` → `…T00:00:00-03:00` y `…T23:59:59-03:00`). En los dos domingos de cambio de hora el inicio o el fin puede quedar desfasado una hora. — por qué: 00 §3 manda el desfase en toda entrada. — costo si me equivoco: una hora de más o de menos en dos días del año.
- Decisión del plan (T17-10): `pagina.total` de `notificaciones` es nulo (07 RF-API-004.CA2), así que el contador de la campana cuenta las filas de `GET /api/v1/notificaciones?no_leidas=true` y muestra `N+` si la API trae `siguiente_cursor`; no hay tope inventado. La campana de la Tarea 15 recibe `inicial` y `leer`, y esta tarea cambia su temporizador interno por `iniciarRefresco(leer, aplicar, avisos_refresco_segundos)` y su lectura por `GET /avisos/contador` (la ruta de esta tarea). — por qué: ningún número suelto (00 §0, regla 3). — costo si me equivoco: el número exacto pasa a venir de la API.
- Decisión del plan (T17-11): al abrir un aviso el orden es: cambiar la empresa activa si el aviso es de otra (la acción de la Tarea 15 `cambiarEmpresa`), volver a leer la sesión, `POST /notificaciones/{id}/marcar_leida`, y recién entonces decidir el destino por la entidad y el rol de esa empresa (`destinoDeAviso`). Si el cambio de empresa falla (membresía desactivada o sin membresía), no se marca como leído y se muestra "Ya no tienes acceso a este elemento."; si el rol ya no permite ver la entidad, se marca como leído y se muestra el mismo texto. Un aviso sin entidad solo se marca como leído. — por qué: RF-PLAT-110.CA3 y CA5, y `marcar_leida` es una ruta de empresa (Tarea 13). — costo si me equivoco: marcar también el aviso inaccesible, con una ruta de usuario que no existe en B1.
- Decisión del plan (T17-12): `avisos_etiquetas.ts` trae el rótulo en palabras de los 42 eventos de 01 §7.2, porque `GET /api/v1/preferencias_aviso` devuelve el código del evento. Una prueba de `calidad` compara las claves con la tabla de 01 §7.2. — por qué: RF-PLAT-111.CA2 muestra los eventos que el rol puede recibir, y casi todos son de bloques que aún no existen. — costo si me equivoco: un rótulo mal escrito.
- Decisión del plan (T17-13): ninguna pantalla compara un rol con un literal: `formato.ts` exporta `ROL` (`ROL.administrador`, `ROL.comprador`, `ROL.encargado_sucursal`) y los permisos salen de `puede(accion, rol)` de `lib/permisos.ts` (Tarea 8); una prueba de `calidad` falla si otro archivo de `lib/pantallas` o de `componentes/configuracion` trae esos literales. Los mensajes de límite se eligen con `puede("usuarios.gestionar", rol)`, que hoy solo cumple el Administrador. — por qué: Global Constraints ("ninguna pantalla escribe una regla de permiso fuera de esa matriz"). — costo si me equivoco: ninguno.
- Decisión del plan (T17-14): los ejemplos de RUT de las pruebas son `76.000.006-k` (guardado `76000006-K`, dígito K por módulo 11) y `76.123.456-0`; `76123456-K`, el ejemplo de 01 RF-PLAT-011.CA2, no pasa el módulo 11 (daría 0) y la Tarea 11 debe usar otro en su prueba de normalización. — por qué: una prueba con un RUT inválido como válido falla en la API. — costo si me equivoco: cambiar el valor de dos pruebas.

**Interfaces:**
- Consumes:
  - Tarea 8: `permisos.generado.json` y `apps/web/src/lib/permisos.ts` (`puede(accion: Accion, actor: Actor): boolean`, `textoDeAccion(accion: Accion): string`, con las acciones `empresa.ver`, `empresa.editar`, `sucursales.ver`, `sucursales.gestionar`, `usuarios.ver`, `usuarios.gestionar`, `auditoria.ver`, `cuenta.propia`); `CLAVES_AUTH.reautenticacion_vigencia_minutos` de `apps/web/src/lib/auth/claves_auth.generado.ts` (Tarea 14; la web no lee `ClavesPlataforma`, que es de Python).
  - Tarea 9: el comportamiento de `Idempotency-Key` (428, `Idempotency-Replayed`, 409 `IDEMPOTENCIA_EN_CURSO`), de `If-Match` y `ETag` (428 `REVISION_REQUERIDA`, 412 `REVISION_DESACTUALIZADA` con `detalle.revision_actual`) y 409 `LIMITE_PLAN_EXCEDIDO` con `detalle` = `{clave, limite, uso}`.
  - Tarea 10: `GET /api/v1/sesion` → `components["schemas"]["RespuestaSesion"]` (campos exactos en la Tarea 10) y `POST /api/v1/sesion/empresa_activa`.
  - Tarea 11: `GET` y `PATCH /api/v1/empresa`, y `GET`, `POST`, `PATCH` y `DELETE /api/v1/sucursales` (T17-3).
  - Tarea 12: `GET` y `POST /api/v1/invitaciones`, `POST /api/v1/invitaciones/{id}/reenviar` y `/revocar`, `GET /api/v1/membresias`, `PATCH /api/v1/membresias/{id}`, `POST /api/v1/membresias/{id}/desactivar` y `/activar`.
  - Tarea 13: `GET /api/v1/auditoria`, `GET /api/v1/notificaciones`, `POST /api/v1/notificaciones/{id}/marcar_leida`, `POST /api/v1/notificaciones/marcar_todas_leidas`, `GET` y `PUT /api/v1/preferencias_aviso`.
  - Tarea 14: `apps/web/src/lib/api.ts` (servidor: pide el token y hace la petición); `auth` exportado por `apps/web/src/lib/auth/servidor.ts`; la acción de servidor `reautenticar(contrasena: string)` que fija `session.reautenticado_en`; `CLAVES_AUTH` de `claves_auth.generado.ts`.
  - Tarea 15: los componentes `Boton`, `Campo`, `Formulario`, `Aviso`, `Dialogo` y `Tabla` de `apps/web/src/componentes/`, el layout `(app)/layout.tsx`, `Campana.tsx`, la acción de servidor `cambiarEmpresa(empresaId: string)` del selector de empresa, y las variables CSS de la paleta.
  - Tarea 16: las páginas `/registro`, `/entrar` y `/crear-empresa` y sus nombres accesibles, que las ayudas de Playwright usan.
  - Tarea 7: el formato del buzón (D16): por correo un `.json` con `destinatario`, `asunto`, `tipo` y `enlaces`.
  - B0: `ModeloSalida`, formato de error `{"error": {"codigo", "mensaje", "detalle", "campos", "traza_id"}}` con `campos` = `[{campo, codigo, mensaje}]`, listas `{"datos": [...], "pagina": {"limite", "siguiente_cursor", "total"}}`, `npm run tipos:api -w apps/web`, `vitest run --typecheck`, el patrón `// @vitest-environment jsdom` con `createRoot` y `act` de `error.dom.test.ts`.
- Produces:
  - `llamada.ts`: `type MetodoHttp = "GET" | "POST" | "PATCH" | "PUT" | "DELETE"`; `interface PeticionApi { metodo: MetodoHttp; ruta: string; consulta?: Readonly<Record<string, string | undefined>>; cuerpo?: unknown; ifMatch?: number; claveIdempotencia?: string }`; `interface CampoConError { campo: string; codigo: string; mensaje: string }`; `interface ErrorApi { estado: number; codigo: string; mensaje: string; detalle: Readonly<Record<string, unknown>>; campos: readonly CampoConError[]; trazaId: string | null }`; `type RespuestaApi<T> = { ok: true; estado: number; datos: T; etag: number | null } | { ok: false; error: ErrorApi }`; `type LlamarApi = <T>(peticion: PeticionApi) => Promise<RespuestaApi<T>>`; `aErrorApi(estado: number, cuerpo: unknown): ErrorApi`.
  - `servidor.ts`: `llamarApiReal: LlamarApi`; `dependenciasReales(): Promise<DependenciasAccion & DependenciasPendiente>`.
  - `rutas_api.ts`: `RUTAS_API` con `sesion`, `empresa`, `sucursales`, `sucursal(id)`, `membresias`, `membresia(id)`, `membresiaAccion(id, "desactivar" | "activar")`, `invitaciones`, `invitacionAccion(id, "reenviar" | "revocar")`, `auditoria`, `notificaciones`, `marcarLeida(id)`, `marcarTodasLeidas`, `preferencias`.
  - `sesion.ts`: `type VistaSesion = components["schemas"]["RespuestaSesion"]`; `type Rol = "administrador" | "comprador" | "encargado_sucursal"`; `type PlanCodigo = "gratis" | "pago"`; `leerSesion(llamar: LlamarApi): Promise<VistaSesion>`; `empresaActivaOFalla(sesion: VistaSesion): EmpresaActiva`.
  - `formato.ts`: `ROL`; `etiquetaDeRol(rol: string): string` ("Administrador", "Comprador", "Encargado de sucursal"); `etiquetaDeEstado(estado: string): string` ("Activa", "Desactivada", "Pendiente", "Vencida", "Revocada", "Aceptada"); `formatearInstante(iso: string): string` (`dd-MM-yyyy HH:mm` en America/Santiago); `formatearFecha(iso: string): string` (`dd-MM-yyyy`); `instanteDeSantiago(fecha: string, momento: "inicio" | "fin"): string | null` (T17-9); `formatearCantidad(n: number): string` (puntos de miles: `5000` → `"5.000"`).
  - `guardia.ts`: `type Acceso<T> = { permitido: false; mensaje: string } | { permitido: true; datos: T }`; `mensajeSinPermiso(accion: Accion): string` (`No tienes permiso para ${textoDeAccion(accion)}. Pídeselo a un Administrador de tu empresa.`; si la Tarea 15 ya exporta una función con ese texto, esta se borra y las pruebas importan la de la Tarea 15).
  - `limites.ts`: `type ClaveLimite = "limite_sucursales" | "limite_usuarios" | "limite_productos"`; `interface MensajeLimite { texto: string; ofrecerPlanPago: boolean }`; `mensajeDeLimite(entrada: { clave: ClaveLimite; limite: number; rol: Rol; plan: PlanCodigo; correoContacto: string }): MensajeLimite`; `RUTA_PLAN_PAGO = "/configuracion/plan"`.
  - `errores.ts`: `interface EstadoFormulario { ok: boolean; mensaje: string | null; campos: Readonly<Record<string, string>>; reautenticar: "contrasena" | "google" | null; ofrecerPlanPago: boolean; revisionActual: number | null; clave: string }`; `estadoInicial(clave: string): EstadoFormulario`; `estadoDeExito(mensaje: string, clave: string): EstadoFormulario`; `interface ContextoDeError { rol: Rol; plan: PlanCodigo; correoContacto: string; claveNueva: () => string }`; `estadoDeFallo(error: ErrorApi, contexto: ContextoDeError): EstadoFormulario`; `type AccionDeFormulario = (anterior: EstadoFormulario, datos: FormData) => Promise<EstadoFormulario>`.
  - `ejecutar.ts`: `interface DependenciasAccion { llamar: LlamarApi; claveNueva: () => string; sesion: VistaSesion; correoContacto: string }`; `interface OperacionPendiente { peticion: Omit<PeticionApi, "claveIdempotencia">; conClave: boolean; mensajeOk: string }`; `interface DependenciasPendiente { guardarPendiente(p: OperacionPendiente): Promise<void>; leerPendiente(): Promise<OperacionPendiente | null>; borrarPendiente(): Promise<void>; metodosDeEntrada(): Promise<{ contrasena: boolean; google: boolean }>; reautenticar(contrasena: string): Promise<{ ok: true } | { ok: false; motivo: "contrasena_incorrecta" | "sin_contrasena" | "demasiados_intentos" }>; iniciarGoogle(retorno: string): Promise<string> }`; `ejecutarOperacion(deps: DependenciasAccion & Partial<DependenciasPendiente>, op: OperacionPendiente & { clave: string }): Promise<EstadoFormulario>`; `ejecutarConfirmarContrasena(deps: DependenciasAccion & DependenciasPendiente, datos: FormData): Promise<EstadoFormulario>`; `ejecutarConfirmarConGoogle(deps: DependenciasAccion & DependenciasPendiente): Promise<string>` (devuelve la URL de Google); `ejecutarReanudar(deps: DependenciasAccion & DependenciasPendiente): Promise<EstadoFormulario | null>` (solo desde la acción POST `reanudar`); `cargarPendiente(deps: DependenciasPendiente): Promise<{ pendiente: boolean }>` (para el GET de `?reanudar=1`: lee, nunca llama a la API ni borra); `ejecutarCancelarPendiente(deps: DependenciasPendiente): Promise<void>` (borra lo guardado).
  - `pendiente.ts` (lógica pura con `node:crypto`, T17-5): `sellarPendiente(op: OperacionPendiente, o: { sid: string; ahora: Date; secreto: string; vigenciaMinutos: number }): { valor: string; maxAge: number }` y `abrirPendiente(valor: string, o: { sid: string; ahora: Date; secreto: string }): OperacionPendiente | null`.
  - `empresa.ts`: `OPCIONES_RUBRO`, `OPCIONES_SISTEMA_VENTAS`; `type VistaEmpresa = { modo: "edicion" | "lectura"; empresa: EmpresaVista }`; `cargarEmpresa(llamar: LlamarApi, sesion: VistaSesion): Promise<Acceso<VistaEmpresa>>`; `ejecutarGuardarEmpresa(deps: DependenciasAccion, datos: FormData): Promise<EstadoFormulario>`.
  - `sucursales.ts`: `REGIONES: readonly { codigo: string; nombre: string }[]` (16); `ADVERTENCIA_CAMBIO_DE_CODIGO`; `necesitaConfirmarCodigo(original: string, nuevo: string): boolean`; `textoDeUso(uso: number, limite: number): string`; `cargarSucursales(llamar, sesion): Promise<Acceso<VistaSucursales>>` con `VistaSucursales = { sucursales: SucursalVista[]; textoDeUso: string; puedeGestionar: boolean; agregarDeshabilitado: boolean; limite: MensajeLimite | null }`; `ejecutarCrearSucursal`, `ejecutarEditarSucursal`, `ejecutarCambiarActivaSucursal`, `ejecutarEliminarSucursal` (todos `(deps: DependenciasAccion, datos: FormData) => Promise<EstadoFormulario>`).
  - `usuarios.ts`: `estadoVisibleDeInvitacion(inv: { estado: string; vence_en: string }, ahora: Date): string`; `estadoDelCorreo(inv: { correo_enviado_en: string | null; correo_error: string | null }): { clave: "error" | "enviado" | "enviando"; texto: string }`; `membresiaDesactivadaDe(correo: string, membresias: readonly MembresiaVista[]): MembresiaVista | null`; `cargarUsuarios(llamar, sesion): Promise<Acceso<VistaUsuarios>>`; `ejecutarInvitar`, `ejecutarReenviar`, `ejecutarRevocar`, `ejecutarCambiarRol`, `ejecutarDesactivarMembresia`, `ejecutarActivarMembresia` (todos `(deps: DependenciasAccion & Partial<DependenciasPendiente>, datos: FormData) => Promise<EstadoFormulario>`).
  - `auditoria.ts`: `ACCIONES_DE_AUDITORIA: readonly { codigo: string; rotulo: string }[]` (18), `ENTIDADES_DE_AUDITORIA` (5), `TIPOS_DE_ACTOR`; `textoDeActor(fila): string`; `textoDeEntidad(fila): string`; `textoDeAccionDeFila(fila): string`; `cambiosDe(antes, despues): { campo: string; antes: string; despues: string }[]`; `consultaDeAuditoria(params: URLSearchParams): Readonly<Record<string, string>>`; `cargarAuditoria(llamar, sesion, params): Promise<Acceso<VistaAuditoria>>`.
  - `avisos.ts` y `contador.ts`: `type DependenciasAvisos = DependenciasAccion & { cambiarEmpresa(empresaId: string): Promise<{ ok: boolean }>; leerSesion(): Promise<VistaSesion> }`; `type DestinoDeAviso = { tipo: "ruta"; ruta: string } | { tipo: "sin_acceso"; mensaje: string } | { tipo: "sin_destino" }`; `type ResultadoAbrir = DestinoDeAviso`; `destinoDeAviso(aviso: { entidad: string | null }, rol: Rol): DestinoDeAviso`; `cargarAvisos(llamar, soloNoLeidos: boolean, cursor: string | null): Promise<VistaAvisos>`; `ejecutarAbrirAviso(deps: DependenciasAvisos, aviso: { id: string; empresa_id: string; entidad: string | null }): Promise<ResultadoAbrir>`; `ejecutarMarcarTodo(deps: DependenciasAccion): Promise<EstadoFormulario>`; `contarNoLeidos(llamar): Promise<{ cantidad: number; hayMas: boolean }>`; `textoDelContador(c): string`; `iniciarRefresco(leer: () => Promise<number>, aplicar: (n: number) => void, segundos: number, temporizadores?: Temporizadores): () => void`.
  - `preferencias.ts` y `avisos_etiquetas.ts`: `ETIQUETAS_DE_EVENTO: Readonly<Record<string, string>>`; `cargarPreferencias(llamar)`; `ejecutarGuardarPreferencias(deps: DependenciasAccion, datos: FormData)`.
  - `infra/seeds/avisos_de_prueba.py` (solo herramientas locales, lee `BD_ADMIN_URL`): `python -m infra.seeds.avisos_de_prueba aviso --correo C --empresa NOMBRE --evento E --texto T [--entidad X] [--entidad-id UUID]` (imprime el id del aviso); `membresia --correo C --empresa NOMBRE --rol R --estado activa|desactivada` (crea o actualiza la membresía de un usuario existente); `limites --empresa NOMBRE --limite-sucursales N --limite-usuarios N` (escribe `plan_asignado.limites_propios` de la fila vigente); `vencer-reautenticacion --correo C` (fija `better_auth.session.reautenticado_en` 11 minutos atrás en las sesiones de ese usuario). Cada función pública recibe la conexión: `insertar_aviso(conexion, correo, empresa, evento, texto, entidad, entidad_id) -> UUID`, `fijar_membresia(conexion, correo, empresa, rol, estado) -> UUID`, `fijar_limites(conexion, empresa, sucursales, usuarios) -> None`, `vencer_reautenticacion(conexion, correo) -> int`.
  - Ayudas de Playwright `ayudas/equipo.ts`: `ETIQUETAS_CUENTA` (único lugar con los nombres accesibles de la Tarea 16), `sufijoUnico(): string`, `contrasenaDePrueba(): string` (`"Prueba-" + crypto.randomUUID()`), `leerCorreo(destinatario: string, tipo: string): Promise<{ asunto: string; enlaces: string[] }>` (lee `ABASTO_BUZON_DIR` hasta 15 s), `registrarYCrearEmpresa(page: Page, datos: { nombre: string; correo: string; contrasena: string; empresa: string }): Promise<void>`, `entrar(page: Page, correo: string, contrasena: string): Promise<void>` y `avisosDePrueba(argumentos: string[]): string` (corre el módulo de `infra/seeds` con `uv run --env-file .env python -m`).
  - Convención de nombres accesibles que las pruebas fijan (y la Tarea 15 debe respetar): `Campana` pinta el número en un elemento con `data-testid="contador-avisos"` y la barra el nombre de la empresa en `data-testid="empresa-activa"`.

- [ ] **Step 0: Comprobar lo que la tarea consume de `main`**

Run (Git Bash, desde la raíz del worktree):
```bash
git log --oneline -1 && for t in 11 12 13 16; do git branch --merged main --list "b1/t${t}-*" | grep -q . && echo "T$t unida" || echo "T$t FALTA"; done
grep -n '"/api/v1/sucursales/{id}"' -A3 apps/api/openapi.json | grep -n delete ; grep -c "ultimo_acceso_en\|invitada_por_nombre\|empresa_nombre\|accion_texto\|actor_rol" apps/api/openapi.json
grep -n "export" apps/web/src/lib/api.ts apps/web/src/lib/permisos.ts | head -20
grep -rn "export const auth\b\|export async function reautenticar\|export async function cambiarEmpresa\|correo_contacto_plataforma" apps/web/src | head
grep -rn "contador-avisos\|empresa-activa" apps/web/src/componentes | head -4
grep -rn "configuracion/usuarios\|/auditoria\|/avisos" apps/web/src --include=*.ts --include=*.tsx -l | head
```
Expected: las cuatro tareas "unida"; el `DELETE` de sucursales presente; el conteo de campos de T17-3 mayor que cero para los cinco nombres; las exportaciones que nombran las Interfaces. Para cada diferencia: (1) ruta o campo con otro nombre → se cambia en `rutas_api.ts` o en `tipos` y se anota en "Desviaciones"; (2) si falta `correo_contacto_plataforma` en `claves_auth.generado.ts`, se agrega a la lista de claves de su generador (`grep -rl "claves_auth.generado" infra apps/api/src` lo encuentra) y se regenera; (3) si la Tarea 15 no pone `data-testid="contador-avisos"` y `"empresa-activa"`, esta tarea los agrega en `Campana.tsx` y en la barra; (4) si el menú no trae alguna de las rutas `/configuracion/empresa`, `/configuracion/sucursales`, `/configuracion/usuarios`, `/auditoria`, `/avisos`, `/perfil/avisos`, se agrega allí con su `Accion`. Si falta alguna tarea unida o el `DELETE`, la Tarea 11 se corrige antes de seguir; esta tarea no crea rutas de API.

- [ ] **Step 1: Escribir las pruebas que fallan**

Ayudas de las pruebas (no son pruebas; no coinciden con `*.test.ts`):

```ts
// apps/web/src/lib/pantallas/utiles_pantallas.ts
import type { LlamarApi, PeticionApi, RespuestaApi } from "./llamada";
import type { PlanCodigo, Rol, VistaSesion } from "./sesion";

export const ok = <T,>(datos: T, etag: number | null = null, estado = 200): RespuestaApi<T> => ({ ok: true, estado, datos, etag });
export const lista = <T,>(datos: T[], siguienteCursor: string | null = null) => ok({ datos, pagina: { limite: 50, siguiente_cursor: siguienteCursor, total: null } });
export const fallo = (estado: number, codigo: string, mensaje: string, extra: { detalle?: Record<string, unknown>; campos?: { campo: string; codigo: string; mensaje: string }[] } = {}): RespuestaApi<never> =>
  ({ ok: false, error: { estado, codigo, mensaje, detalle: extra.detalle ?? {}, campos: extra.campos ?? [], trazaId: "t-1" } });

type Respuesta = RespuestaApi<unknown> | ((p: PeticionApi) => RespuestaApi<unknown>);
/** Doble de la API: la clave es "METODO /ruta"; una llamada sin respuesta registrada falla la prueba. */
export function apiFalsa(respuestas: Record<string, Respuesta>): { llamar: LlamarApi; llamadas: PeticionApi[] } {
  const llamadas: PeticionApi[] = [];
  const llamar = (async (p: PeticionApi) => {
    llamadas.push(p);
    const r = respuestas[`${p.metodo} ${p.ruta}`];
    if (r === undefined) throw new Error(`Sin respuesta para ${p.metodo} ${p.ruta}`);
    return typeof r === "function" ? r(p) : r;
  }) as LlamarApi;
  return { llamar, llamadas };
}
export function formulario(valores: Record<string, string | string[]>): FormData {
  const d = new FormData();
  for (const [k, v] of Object.entries(valores)) for (const x of [v].flat()) d.append(k, x);
  return d;
}
export const claves = (prefijo = "clave-nueva"): (() => string) => { let n = 0; return () => `${prefijo}-${++n}`; };
const sinFunciones = { red_multisucursal: false, abastin_permanente: false, conectores: false, canales_mensajeria: false, cobro_en_linea: false, onboarding_conversacional: true };
export function sesionDe(rol: Rol, o: { plan?: PlanCodigo; empresaId?: string; sucursalIds?: string[]; limites?: Partial<Record<string, number>>; uso?: Partial<Record<string, number>> } = {}): VistaSesion {
  const id = o.empresaId ?? "e-1";
  return {
    usuario: { id: "u-ana", correo: "ana@abasto.test", nombre: "Ana Prueba", es_super_admin: false, revision: 1 },
    empresa_activa: { id, nombre_fantasia: "Ferretería Prueba Uno SpA", estado: "activa", rol, sucursal_ids: o.sucursalIds ?? ["s-1"], plan_codigo: o.plan ?? "gratis", funciones: sinFunciones,
      limites: { limite_sucursales: 1, limite_usuarios: 2, limite_productos: 5000, ...o.limites }, uso: { limite_sucursales: 1, limite_usuarios: 1, limite_productos: 0, ...o.uso } },
    empresa_sugerida_id: null, empresa_no_disponible: null, empresas: [{ empresa_id: id, nombre_fantasia: "Ferretería Prueba Uno SpA", estado: "activa", rol }],
    terminos_pendientes: false, terminos_version_vigente: "1", requiere_reautenticacion: false,
  };
}
export const CONTACTO = "contacto@abasto.test";
export const deps = (api: { llamar: LlamarApi }, sesion: VistaSesion, claveNueva = claves()) => ({ llamar: api.llamar, claveNueva, sesion, correoContacto: CONTACTO });
```

```ts
// apps/web/src/lib/pantallas/utiles_dom.ts
import { act, createElement, type ReactElement } from "react";
import { createRoot } from "react-dom/client";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
export async function montar(elemento: ReactElement): Promise<HTMLElement> {
  const contenedor = document.body.appendChild(document.createElement("div"));
  await act(async () => { createRoot(contenedor).render(elemento); });
  return contenedor;
}
export const limpiar = (): void => { document.body.innerHTML = ""; };
export async function clic(el: Element | null): Promise<void> { await act(async () => { (el as HTMLElement).click(); }); }
export async function escribir(el: Element | null, valor: string): Promise<void> {
  await act(async () => {
    const entrada = el as HTMLInputElement | HTMLSelectElement;
    const proto = entrada instanceof HTMLSelectElement ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, "value")!.set!.call(entrada, valor);
    entrada.dispatchEvent(new Event(entrada instanceof HTMLSelectElement ? "change" : "input", { bubbles: true }));
  });
}
export const texto = (c: HTMLElement): string => (c.textContent ?? "").replace(/\s+/g, " ").trim();
export { createElement };
```

```ts
// apps/web/src/lib/pantallas/limites.test.ts
import { expect, test } from "vitest";
import { formatearCantidad } from "./formato";
import { mensajeDeLimite } from "./limites";

const base = { rol: "administrador", plan: "gratis", correoContacto: "contacto@abasto.test" } as const;

test("RF-PLAT-063.CA2 · el Administrador de Gratis ve el límite y se le ofrece el plan Pago", () => {
  expect(mensajeDeLimite({ ...base, clave: "limite_sucursales", limite: 1 })).toEqual({ texto: "Llegaste al límite de tu plan Gratis: 1 sucursal. Con el plan Pago puedes tener más.", ofrecerPlanPago: true });
  expect(mensajeDeLimite({ ...base, clave: "limite_usuarios", limite: 2 }).texto).toBe("Llegaste al límite de tu plan Gratis: 2 usuarios. Con el plan Pago puedes tener más.");
  expect(mensajeDeLimite({ ...base, clave: "limite_productos", limite: 5000 }).texto).toBe("Llegaste al límite de tu plan Gratis: 5.000 productos. Con el plan Pago puedes tener más.");
});
test("RF-PLAT-063.CA3 · el Administrador de Pago ve cómo ampliar el límite", () => {
  expect(mensajeDeLimite({ ...base, plan: "pago", clave: "limite_sucursales", limite: 3 })).toEqual({ texto: "Llegaste al límite de tu plan: 3 sucursales. Escríbenos a contacto@abasto.test para ampliarlo.", ofrecerPlanPago: false });
});
test("RF-PLAT-063.CA4 · el Comprador y el Encargado piden a un Administrador que lo revise, en cualquier plan", () => {
  for (const rol of ["comprador", "encargado_sucursal"] as const)
    for (const plan of ["gratis", "pago"] as const)
      expect(mensajeDeLimite({ ...base, rol, plan, clave: "limite_usuarios", limite: 2 })).toEqual({ texto: "Tu empresa llegó al límite de usuarios de su plan. Pídele a un Administrador que lo revise.", ofrecerPlanPago: false });
  expect(mensajeDeLimite({ ...base, rol: "comprador", clave: "limite_sucursales", limite: 1 }).texto).toBe("Tu empresa llegó al límite de sucursales de su plan. Pídele a un Administrador que lo revise.");
});
test("T17 · las cantidades llevan punto de miles", () => {
  expect([formatearCantidad(1), formatearCantidad(999), formatearCantidad(5000), formatearCantidad(1234567)]).toEqual(["1", "999", "5.000", "1.234.567"]);
});
```

```ts
// apps/web/src/lib/pantallas/formato.test.ts
test("RF-PLAT-101.CA1 · los instantes se muestran en hora de Santiago", () => {
  expect(formatearInstante("2026-11-01T14:05:00-03:00")).toBe("01-11-2026 14:05");
  expect(formatearInstante("2026-07-15T18:30:00Z")).toBe("15-07-2026 14:30");   // invierno: -04:00
  expect(formatearFecha("2026-11-09T10:00:00-03:00")).toBe("09-11-2026");
});
test("RF-PLAT-101.CA2 · una fecha del filtro pasa a instante con el desfase de Santiago", () => {
  expect(instanteDeSantiago("2026-11-01", "inicio")).toBe("2026-11-01T00:00:00-03:00");
  expect(instanteDeSantiago("2026-07-15", "fin")).toBe("2026-07-15T23:59:59-04:00");
  expect(instanteDeSantiago("ayer", "inicio")).toBeNull();
  expect(instanteDeSantiago("2026-02-30", "inicio")).toBeNull();
});
test("T17 · rótulos de rol y estado", () => {
  expect([ROL.administrador, ROL.comprador, ROL.encargado_sucursal].map(etiquetaDeRol)).toEqual(["Administrador", "Comprador", "Encargado de sucursal"]);
  expect(["activa", "desactivada", "pendiente", "vencida", "revocada", "aceptada"].map(etiquetaDeEstado)).toEqual(["Activa", "Desactivada", "Pendiente", "Vencida", "Revocada", "Aceptada"]);
});
```

```ts
// apps/web/src/lib/pantallas/guardia.test.ts
test("RF-PLAT-011.CA5 · RF-PLAT-101.CA3 · el mensaje de permiso usa el texto de la matriz, sin ruta ni código HTTP", () => {
  expect(mensajeSinPermiso("empresa.ver")).toBe("No tienes permiso para ver los datos de la empresa. Pídeselo a un Administrador de tu empresa.");
  expect(mensajeSinPermiso("auditoria.ver")).toBe("No tienes permiso para ver la auditoría. Pídeselo a un Administrador de tu empresa.");
});
```

```ts
// apps/web/src/lib/pantallas/errores.test.ts
const contexto = { rol: "administrador", plan: "gratis", correoContacto: "contacto@abasto.test", claveNueva: () => "clave-9" } as const;

test("RF-PLAT-011.CA3 · RUT_INVALIDO se muestra en el campo del RUT", () => {
  const e = estadoDeFallo(fallo(422, "RUT_INVALIDO", "El RUT no es válido. Revisa el dígito verificador.").error, contexto);
  expect(e).toEqual({ ok: false, mensaje: null, campos: { rut: "El RUT no es válido. Revisa el dígito verificador." }, reautenticar: null, ofrecerPlanPago: false, revisionActual: null, clave: "clave-9" });
});
test("RF-PLAT-020.CA3 · CONFLICTO_UNICIDAD marca el campo según la restricción", () => {
  const msg = "Ya hay una sucursal con ese código (o nombre).";
  expect(estadoDeFallo(fallo(409, "CONFLICTO_UNICIDAD", msg, { detalle: { restriccion: "sucursal_codigo_unico" } }).error, contexto).campos).toEqual({ codigo: msg });
  expect(estadoDeFallo(fallo(409, "CONFLICTO_UNICIDAD", msg, { detalle: { restriccion: "sucursal_nombre_unico" } }).error, contexto).campos).toEqual({ nombre: msg });
});
test("RF-PLAT-063.CA2 · LIMITE_PLAN_EXCEDIDO usa el mensaje del rol y el plan, no el texto genérico", () => {
  const e = estadoDeFallo(fallo(409, "LIMITE_PLAN_EXCEDIDO", "genérico", { detalle: { clave: "limite_usuarios", limite: 2, uso: 2 } }).error, contexto);
  expect([e.mensaje, e.ofrecerPlanPago]).toEqual(["Llegaste al límite de tu plan Gratis: 2 usuarios. Con el plan Pago puedes tener más.", true]);
  expect(estadoDeFallo(fallo(409, "LIMITE_PLAN_EXCEDIDO", "x", { detalle: { clave: "limite_usuarios", limite: 2, uso: 2 } }).error, { ...contexto, rol: "comprador" }).mensaje)
    .toBe("Tu empresa llegó al límite de usuarios de su plan. Pídele a un Administrador que lo revise.");
});
test("T17 · una revisión vieja pide recargar y trae la revisión actual", () => {
  const e = estadoDeFallo(fallo(412, "REVISION_DESACTUALIZADA", "x", { detalle: { revision_actual: 5 } }).error, contexto);
  expect([e.mensaje, e.revisionActual]).toEqual(["Alguien más cambió esto mientras lo editabas. Carga la página de nuevo para ver los datos actuales.", 5]);
});
test("T17 · una validación pone cada mensaje en su campo y una operación en curso espera", () => {
  const v = estadoDeFallo(fallo(422, "VALIDACION", "Revisa los datos marcados.", { campos: [{ campo: "nombre", codigo: "REQUERIDO", mensaje: "Este dato es obligatorio." }] }).error, contexto);
  expect([v.mensaje, v.campos]).toEqual(["Revisa los datos marcados.", { nombre: "Este dato es obligatorio." }]);
  expect(estadoDeFallo(fallo(409, "IDEMPOTENCIA_EN_CURSO", "x").error, contexto).mensaje).toBe("Estamos procesando este envío. Espera unos segundos y revisa la lista.");
});
test("T17 · cualquier otro error muestra el mensaje de la API y entrega una clave nueva", () => {
  const e = estadoDeFallo(fallo(409, "ULTIMO_ADMINISTRADOR", "Tu empresa necesita al menos un Administrador activo.").error, contexto);
  expect([e.ok, e.mensaje, e.clave]).toEqual([false, "Tu empresa necesita al menos un Administrador activo.", "clave-9"]);
});
```

```ts
// apps/web/src/lib/pantallas/ejecutar.test.ts
const op = { peticion: { metodo: "POST" as const, ruta: "/api/v1/invitaciones", cuerpo: { correo: "beto@abasto.test", rol: "administrador", sucursal_ids: [] } }, conClave: true, mensajeOk: "Enviamos la invitación a beto@abasto.test." };
function pendientes(metodos = { contrasena: true, google: false }) {
  let guardada: OperacionPendiente | null = null;
  const llamadas: string[] = [];
  return { llamadas, guardada: () => guardada,
    d: { guardarPendiente: async (p: OperacionPendiente) => { guardada = p; llamadas.push("guardar"); }, leerPendiente: async () => guardada,
      borrarPendiente: async () => { guardada = null; llamadas.push("borrar"); }, metodosDeEntrada: async () => metodos,
      reautenticar: async (c: string) => { llamadas.push(`reautenticar:${c}`); return c === "correcta" ? { ok: true as const } : { ok: false as const, motivo: "contrasena_incorrecta" as const }; },
      iniciarGoogle: async (retorno: string) => { llamadas.push(`google:${retorno}`); return "https://accounts.google.test/auth"; } } };
}

test("T17 · cada envío lleva su Idempotency-Key y el estado trae una clave nueva", async () => {
  const api = apiFalsa({ "POST /api/v1/invitaciones": ok({ id: "i-1" }, 1, 201) });
  const e = await ejecutarOperacion(deps(api, sesionDe("administrador")), { ...op, clave: "clave-form-1" });
  expect(api.llamadas.map((l) => l.claveIdempotencia)).toEqual(["clave-form-1"]);
  expect(e).toEqual({ ok: true, mensaje: "Enviamos la invitación a beto@abasto.test.", campos: {}, reautenticar: null, ofrecerPlanPago: false, revisionActual: null, clave: "clave-nueva-1" });
  await ejecutarOperacion(deps(api, sesionDe("administrador")), { ...op, clave: "clave-form-1" });
  expect(api.llamadas.map((l) => l.claveIdempotencia)).toEqual(["clave-form-1", "clave-form-1"]);   // doble clic: misma clave, la API responde una vez
});
test("T17 · una operación sin clave (PATCH o DELETE) no manda Idempotency-Key y sí If-Match", async () => {
  const api = apiFalsa({ "PATCH /api/v1/membresias/m-1": ok({}, 4) });
  await ejecutarOperacion(deps(api, sesionDe("administrador")), { peticion: { metodo: "PATCH", ruta: "/api/v1/membresias/m-1", cuerpo: { rol: "comprador", sucursal_ids: [] }, ifMatch: 3 }, conClave: false, mensajeOk: "Listo.", clave: "x" });
  expect(api.llamadas).toEqual([{ metodo: "PATCH", ruta: "/api/v1/membresias/m-1", cuerpo: { rol: "comprador", sucursal_ids: [] }, ifMatch: 3 }]);
});
test("T17 · 403 REAUTENTICACION_REQUERIDA guarda la operación y pide la contraseña si la cuenta la tiene", async () => {
  const api = apiFalsa({ "POST /api/v1/invitaciones": fallo(403, "REAUTENTICACION_REQUERIDA", "Vuelve a escribir tu contraseña para confirmar esta acción.") });
  const p = pendientes();
  const e = await ejecutarOperacion({ ...deps(api, sesionDe("administrador")), ...p.d }, { ...op, clave: "k1" });
  expect([e.ok, e.reautenticar, e.mensaje]).toEqual([false, "contrasena", null]);
  expect(p.guardada()).toEqual(op);
});
test("T17 · una cuenta solo con Google se reautentica volviendo a entrar con Google", async () => {
  const api = apiFalsa({ "POST /api/v1/invitaciones": fallo(403, "REAUTENTICACION_REQUERIDA", "x") });
  const p = pendientes({ contrasena: false, google: true });
  expect((await ejecutarOperacion({ ...deps(api, sesionDe("administrador")), ...p.d }, { ...op, clave: "k1" })).reautenticar).toBe("google");
  expect(await ejecutarConfirmarConGoogle({ ...deps(api, sesionDe("administrador")), ...p.d })).toBe("https://accounts.google.test/auth");
  expect(p.llamadas).toEqual(["guardar", "google:/configuracion/usuarios?reanudar=1"]);
});
test("T17 · con la contraseña correcta se reautentica y se repite la operación con clave nueva", async () => {
  const api = apiFalsa({ "POST /api/v1/invitaciones": ok({ id: "i-1" }, 1, 201) });
  const p = pendientes(); await p.d.guardarPendiente(op); p.llamadas.length = 0;
  const e = await ejecutarConfirmarContrasena({ ...deps(api, sesionDe("administrador")), ...p.d }, formulario({ contrasena: "correcta" }));
  expect([e.ok, e.mensaje]).toEqual([true, "Enviamos la invitación a beto@abasto.test."]);
  expect(p.llamadas).toEqual(["reautenticar:correcta", "borrar"]);
  expect(api.llamadas).toHaveLength(1);
  expect(api.llamadas[0]!.claveIdempotencia).toBe("clave-nueva-1");
});
test("T17 · con una contraseña incorrecta no se repite nada y el diálogo sigue abierto", async () => {
  const api = apiFalsa({});
  const p = pendientes(); await p.d.guardarPendiente(op);
  const e = await ejecutarConfirmarContrasena({ ...deps(api, sesionDe("administrador")), ...p.d }, formulario({ contrasena: "mala" }));
  expect([e.ok, e.mensaje, e.reautenticar]).toEqual([false, "La contraseña no es correcta.", "contrasena"]);
  expect(api.llamadas).toEqual([]);
  expect(p.guardada()).toEqual(op);
});
test("T17 · al volver de Google se repite la operación guardada una sola vez", async () => {
  const api = apiFalsa({ "POST /api/v1/invitaciones": ok({ id: "i-1" }, 1, 201) });
  const p = pendientes(); await p.d.guardarPendiente(op);
  expect((await ejecutarReanudar({ ...deps(api, sesionDe("administrador")), ...p.d }))?.ok).toBe(true);
  expect(await ejecutarReanudar({ ...deps(api, sesionDe("administrador")), ...p.d })).toBeNull();
  expect(api.llamadas).toHaveLength(1);
});
test("T17-5 · abrir ?reanudar=1 solo dice que hay algo pendiente: no llama a la API ni borra", async () => {
  const api = apiFalsa({});
  const p = pendientes(); await p.d.guardarPendiente(op); p.llamadas.length = 0;
  expect(await cargarPendiente(p.d)).toEqual({ pendiente: true });
  expect([api.llamadas, p.llamadas, p.guardada()]).toEqual([[], [], op]);   // 0 filas cambiadas: la API ni se llama
});
test("T17-5 · cancelar el diálogo borra la operación pendiente", async () => {
  const p = pendientes(); await p.d.guardarPendiente(op); p.llamadas.length = 0;
  await ejecutarCancelarPendiente(p.d);
  expect([p.guardada(), p.llamadas]).toEqual([null, ["borrar"]]);
  expect(await cargarPendiente(p.d)).toEqual({ pendiente: false });
});
```

```ts
// apps/web/src/lib/pantallas/pendiente.test.ts
const SECRETO = "secreto-de-prueba-de-32-caracteres-o-mas-0000";  // gitleaks:allow (valor sintético de prueba)
const ahora = new Date("2026-11-02T10:00:00-03:00");
const op = { peticion: { metodo: "POST" as const, ruta: "/api/v1/invitaciones", cuerpo: { correo: "beto@abasto.test", rol: "administrador", sucursal_ids: [] } }, conClave: true, mensajeOk: "Enviamos la invitación a beto@abasto.test." };

test("T17-5 · la operación pendiente va cifrada, atada a la sesión y dura lo que la reautenticación", () => {
  const { valor, maxAge } = sellarPendiente(op, { sid: "s-1", ahora, secreto: SECRETO, vigenciaMinutos: 10 });
  expect(maxAge).toBe(600);
  expect(valor.split(".").map((parte) => Buffer.from(parte, "base64url").toString("latin1")).join("")).not.toContain("beto");
  expect(abrirPendiente(valor, { sid: "s-1", ahora, secreto: SECRETO })).toEqual(op);
});
test("T17-5 · una cookie de otra sesión, alterada, vencida o sellada con otro secreto se descarta", () => {
  const { valor } = sellarPendiente(op, { sid: "s-1", ahora, secreto: SECRETO, vigenciaMinutos: 10 });
  const [iv, cifrado, etiqueta] = valor.split(".") as [string, string, string];
  const otroByte = Buffer.from(cifrado, "base64url"); otroByte[0] = otroByte[0]! ^ 1;
  expect(abrirPendiente(valor, { sid: "s-2", ahora, secreto: SECRETO })).toBeNull();
  expect(abrirPendiente(`${iv}.${otroByte.toString("base64url")}.${etiqueta}`, { sid: "s-1", ahora, secreto: SECRETO })).toBeNull();
  expect(abrirPendiente(valor, { sid: "s-1", ahora: new Date(ahora.getTime() + 600_000), secreto: SECRETO })).toBeNull();
  expect(abrirPendiente(valor, { sid: "s-1", ahora, secreto: `${SECRETO}x` })).toBeNull();
  expect(abrirPendiente("no-es-una-cookie", { sid: "s-1", ahora, secreto: SECRETO })).toBeNull();
});
```

```ts
// apps/web/src/lib/pantallas/empresa.test.ts
const fila = { id: "e-1", nombre_fantasia: "Ferretería Prueba Uno SpA", razon_social: null, rut: null, rubro: null, sistema_ventas: null, sistema_ventas_detalle: null, estado: "activa", revision: 4 };

test("RF-PLAT-011.CA5 · el Encargado no ve la pantalla y no se llama a la API; el Comprador solo lee; el Administrador edita", async () => {
  const api = apiFalsa({ "GET /api/v1/empresa": ok(fila, 4) });
  expect(await cargarEmpresa(api.llamar, sesionDe("encargado_sucursal"))).toEqual({ permitido: false, mensaje: "No tienes permiso para ver los datos de la empresa. Pídeselo a un Administrador de tu empresa." });
  expect(api.llamadas).toEqual([]);
  expect(await cargarEmpresa(api.llamar, sesionDe("comprador"))).toEqual({ permitido: true, datos: { modo: "lectura", empresa: fila } });
  expect(await cargarEmpresa(api.llamar, sesionDe("administrador"))).toEqual({ permitido: true, datos: { modo: "edicion", empresa: fila } });
});
test("RF-PLAT-011.CA1 · RF-PLAT-011.CA2 · el formulario manda los datos recortados, vacíos como nulos, con If-Match", async () => {
  const api = apiFalsa({ "PATCH /api/v1/empresa": ok({ ...fila, revision: 5 }, 5) });
  const e = await ejecutarGuardarEmpresa(deps(api, sesionDe("administrador")), formulario({ nombre_fantasia: "  Ferretería Prueba Uno SpA ", razon_social: "", rut: "76.000.006-k", rubro: "ferreteria", sistema_ventas: "otro", sistema_ventas_detalle: "Sistema propio", revision: "4", clave: "k" }));
  expect(api.llamadas).toEqual([{ metodo: "PATCH", ruta: "/api/v1/empresa", ifMatch: 4,
    cuerpo: { nombre_fantasia: "Ferretería Prueba Uno SpA", razon_social: null, rut: "76.000.006-k", rubro: "ferreteria", sistema_ventas: "otro", sistema_ventas_detalle: "Sistema propio" } }]);
  expect([e.ok, e.mensaje]).toEqual([true, "Guardamos los datos de la empresa."]);
});
test("RF-PLAT-011.CA1 · el detalle del sistema de ventas solo viaja si el sistema es 'otro'", async () => {
  const api = apiFalsa({ "PATCH /api/v1/empresa": ok(fila, 5) });
  await ejecutarGuardarEmpresa(deps(api, sesionDe("administrador")), formulario({ nombre_fantasia: "Ferretería Prueba Uno SpA", rubro: "", sistema_ventas: "bsale", sistema_ventas_detalle: "ignorado", revision: "4", clave: "k" }));
  expect(api.llamadas[0]!.cuerpo).toMatchObject({ rubro: null, sistema_ventas: "bsale", sistema_ventas_detalle: null });
});
test("RF-PLAT-011.CA3 · un RUT con mal dígito se muestra en su campo y no se pierde lo escrito", async () => {
  const api = apiFalsa({ "PATCH /api/v1/empresa": fallo(422, "RUT_INVALIDO", "El RUT no es válido. Revisa el dígito verificador.") });
  const e = await ejecutarGuardarEmpresa(deps(api, sesionDe("administrador")), formulario({ nombre_fantasia: "Ferretería Prueba Uno SpA", rut: "76.123.456-K", revision: "4", clave: "k" }));
  expect([e.ok, e.campos]).toEqual([false, { rut: "El RUT no es válido. Revisa el dígito verificador." }]);
});
test("T17 · opciones de rubro y de sistema de ventas (RF-PLAT-011.CA1)", () => {
  expect(OPCIONES_RUBRO.map((o) => o.valor)).toEqual(["distribuidora", "ferreteria", "repuestos", "otro"]);
  expect(OPCIONES_SISTEMA_VENTAS.map((o) => o.valor)).toEqual(["bsale", "defontana", "nubox", "laudus", "softland", "random", "manager", "odoo", "otro", "solo_excel"]);
});
```

```ts
// apps/web/src/lib/pantallas/empresa.dom.test.ts   (// @vitest-environment jsdom)
const accion: AccionDeFormulario = async (e) => e;
const fila = { id: "e-1", nombre_fantasia: "Ferretería Prueba Uno SpA", razon_social: "Ferretería Prueba Uno SpA", rut: "76000006-K", rubro: "ferreteria", sistema_ventas: "otro", sistema_ventas_detalle: "Sistema propio", estado: "activa", revision: 4 };
afterEach(limpiar);

test("RF-PLAT-011.CA1 · el formulario trae los campos, sus largos y el detalle solo con 'Otro'", async () => {
  const c = await montar(createElement(FormularioEmpresa, { empresa: fila, soloLectura: false, accion, estadoInicial: estadoInicial("k") }));
  expect([...c.querySelectorAll("label")].map((l) => l.textContent)).toEqual(expect.arrayContaining(["Nombre de fantasía", "Razón social", "RUT", "Rubro", "Sistema de ventas", "Detalle del sistema de ventas"]));
  expect(c.querySelector<HTMLInputElement>("[name=nombre_fantasia]")!.maxLength).toBe(80);
  expect(c.querySelector<HTMLInputElement>("[name=razon_social]")!.maxLength).toBe(120);
  expect(c.querySelector<HTMLInputElement>("[name=sistema_ventas_detalle]")!.maxLength).toBe(80);
  await escribir(c.querySelector("[name=sistema_ventas]"), "bsale");
  expect(c.querySelector("[name=sistema_ventas_detalle]")).toBeNull();
});
test("RF-PLAT-011.CA6 · moneda, zona horaria e idioma son texto fijo, sin controles", async () => {
  const c = await montar(createElement(FormularioEmpresa, { empresa: fila, soloLectura: false, accion, estadoInicial: estadoInicial("k") }));
  expect(texto(c)).toContain("Moneda: pesos chilenos (CLP), sin IVA. Zona horaria: America/Santiago. Idioma: español de Chile.");
  expect(c.querySelector("[name=moneda], [name=zona_horaria], [name=idioma]")).toBeNull();
});
test("RF-PLAT-011.CA5 · en solo lectura no hay formulario ni botón de guardar", async () => {
  const c = await montar(createElement(FormularioEmpresa, { empresa: fila, soloLectura: true, accion, estadoInicial: estadoInicial("k") }));
  expect(c.querySelector("form")).toBeNull();
  expect(texto(c)).toContain("76000006-K");
  expect(texto(c)).not.toContain("Guardar cambios");
});
```

```ts
// apps/web/src/lib/pantallas/sucursales.test.ts
const sucursal = (id: string, codigo: string, nombre: string, extra = {}) => ({ id, codigo, nombre, rol: "sucursal", region_codigo: "CL-RM", vende_al_publico: true, activa: true, revision: 1, ...extra });

test("RF-PLAT-020.CA1 · el uso y el límite van como '1 de 1' y la lista conserva el orden de la API", async () => {
  const api = apiFalsa({ "GET /api/v1/sucursales": lista([sucursal("s-1", "principal", "Sucursal principal"), sucursal("s-2", "centro", "Sucursal Centro", { activa: false })]) });
  const r = await cargarSucursales(api.llamar, sesionDe("administrador"));
  expect(r.permitido && r.datos.sucursales.map((s) => s.codigo)).toEqual(["principal", "centro"]);
  expect(r.permitido && r.datos.textoDeUso).toBe("1 de 1");
  expect(textoDeUso(2, 3)).toBe("2 de 3");
});
test("RF-PLAT-020.CA5 · RF-PLAT-063.CA2 · en el límite 'Agregar sucursal' queda deshabilitado con el mensaje de Gratis", async () => {
  const api = apiFalsa({ "GET /api/v1/sucursales": lista([sucursal("s-1", "principal", "Sucursal principal")]) });
  const r = await cargarSucursales(api.llamar, sesionDe("administrador"));
  expect(r.permitido && [r.datos.puedeGestionar, r.datos.agregarDeshabilitado, r.datos.limite]).toEqual([true, true, { texto: "Llegaste al límite de tu plan Gratis: 1 sucursal. Con el plan Pago puedes tener más.", ofrecerPlanPago: true }]);
});
test("RF-PLAT-020.CA5 · RF-PLAT-063.CA3 · con cupo se habilita y en Pago el mensaje manda a escribir", async () => {
  const api = apiFalsa({ "GET /api/v1/sucursales": lista([sucursal("s-1", "principal", "Sucursal principal")]) });
  const conCupo = await cargarSucursales(api.llamar, sesionDe("administrador", { limites: { limite_sucursales: 3 } }));
  expect(conCupo.permitido && [conCupo.datos.agregarDeshabilitado, conCupo.datos.limite]).toEqual([false, null]);
  const pago = await cargarSucursales(api.llamar, sesionDe("administrador", { plan: "pago", limites: { limite_sucursales: 1 } }));
  expect(pago.permitido && pago.datos.limite?.texto).toBe("Llegaste al límite de tu plan: 1 sucursal. Escríbenos a contacto@abasto.test para ampliarlo.");
});
test("RF-PLAT-020.CA1 · el Comprador y el Encargado ven la lista sin acciones", async () => {
  const api = apiFalsa({ "GET /api/v1/sucursales": lista([sucursal("s-1", "principal", "Sucursal principal")]) });
  for (const rol of ["comprador", "encargado_sucursal"] as const) {
    const r = await cargarSucursales(api.llamar, sesionDe(rol));
    expect(r.permitido && [r.datos.puedeGestionar, r.datos.agregarDeshabilitado, r.datos.limite]).toEqual([false, false, null]);
  }
});
test("RF-PLAT-020.CA2 · crear manda el cuerpo exacto con la clave del formulario", async () => {
  const api = apiFalsa({ "POST /api/v1/sucursales": ok(sucursal("s-2", "CENTRO", "Sucursal Centro"), 1, 201) });
  const e = await ejecutarCrearSucursal(deps(api, sesionDe("administrador", { limites: { limite_sucursales: 3 } })), formulario({ codigo: " CENTRO ", nombre: "Sucursal Centro", region_codigo: "CL-RM", vende_al_publico: "on", clave: "k-1" }));
  expect(api.llamadas).toEqual([{ metodo: "POST", ruta: "/api/v1/sucursales", claveIdempotencia: "k-1", cuerpo: { codigo: "CENTRO", nombre: "Sucursal Centro", region_codigo: "CL-RM", vende_al_publico: true } }]);
  expect([e.ok, e.mensaje]).toEqual([true, "Creamos la sucursal Sucursal Centro."]);
  await ejecutarCrearSucursal(deps(api, sesionDe("administrador")), formulario({ codigo: "N", nombre: "Norte", region_codigo: "", clave: "k-2" }));
  expect(api.llamadas[1]!.cuerpo).toEqual({ codigo: "N", nombre: "Norte", region_codigo: null, vende_al_publico: false });
});
test("RF-PLAT-020.CA4 · cambiar el código exige confirmación, también en el servidor", async () => {
  expect([necesitaConfirmarCodigo("principal", "CENTRO"), necesitaConfirmarCodigo("principal", " principal ")]).toEqual([true, false]);
  expect(ADVERTENCIA_CAMBIO_DE_CODIGO).toBe("Desde ahora tus archivos tienen que usar el código nuevo para esta sucursal. Lo que ya cargaste se mantiene.");
  const api = apiFalsa({ "PATCH /api/v1/sucursales/s-1": ok(sucursal("s-1", "CENTRO", "Sucursal principal"), 2) });
  const datos = { id: "s-1", revision: "1", codigo_original: "principal", codigo: "CENTRO", nombre: "Sucursal principal", region_codigo: "CL-RM", vende_al_publico: "on", clave: "k" };
  const sin = await ejecutarEditarSucursal(deps(api, sesionDe("administrador")), formulario(datos));
  expect([sin.ok, sin.mensaje, api.llamadas.length]).toEqual([false, "Confirma el cambio de código para guardar.", 0]);
  const con = await ejecutarEditarSucursal(deps(api, sesionDe("administrador")), formulario({ ...datos, confirmar_codigo: "si" }));
  expect([con.ok, api.llamadas[0]]).toEqual([true, { metodo: "PATCH", ruta: "/api/v1/sucursales/s-1", ifMatch: 1, cuerpo: { codigo: "CENTRO", nombre: "Sucursal principal", region_codigo: "CL-RM", vende_al_publico: true } }]);
});
test("RF-PLAT-020.CA3 · RF-PLAT-063.CA1 · desactivar, reactivar y eliminar usan PATCH y DELETE con If-Match y muestran el error de la API", async () => {
  const api = apiFalsa({
    "PATCH /api/v1/sucursales/s-1": (p) => ((p.cuerpo as { activa: boolean }).activa ? fallo(409, "LIMITE_PLAN_EXCEDIDO", "x", { detalle: { clave: "limite_sucursales", limite: 1, uso: 1 } }) : fallo(409, "SUCURSAL_UNICA", "Tu empresa necesita al menos una sucursal activa.")),
    "DELETE /api/v1/sucursales/s-1": fallo(409, "SUCURSAL_CON_DATOS", "Esta sucursal tiene datos: puedes desactivarla."),
  });
  const d = deps(api, sesionDe("administrador"));
  expect((await ejecutarCambiarActivaSucursal(d, formulario({ id: "s-1", revision: "2", activa: "false", clave: "k" }))).mensaje).toBe("Tu empresa necesita al menos una sucursal activa.");
  expect((await ejecutarCambiarActivaSucursal(d, formulario({ id: "s-1", revision: "2", activa: "true", clave: "k" }))).mensaje).toBe("Llegaste al límite de tu plan Gratis: 1 sucursal. Con el plan Pago puedes tener más.");
  expect((await ejecutarEliminarSucursal(d, formulario({ id: "s-1", revision: "2", clave: "k" }))).mensaje).toBe("Esta sucursal tiene datos: puedes desactivarla.");
  expect(api.llamadas.map((l) => [l.metodo, l.ifMatch])).toEqual([["PATCH", 2], ["PATCH", 2], ["DELETE", 2]]);
});
test("T17 · las 16 regiones de Chile con su código ISO 3166-2:CL", () => {
  expect(REGIONES.map((r) => r.codigo)).toEqual(["CL-AP", "CL-TA", "CL-AN", "CL-AT", "CL-CO", "CL-VS", "CL-RM", "CL-LI", "CL-ML", "CL-NB", "CL-BI", "CL-AR", "CL-LR", "CL-LL", "CL-AI", "CL-MA"]);
  expect(REGIONES.find((r) => r.codigo === "CL-NB")!.nombre).toBe("Ñuble");
});
```

```ts
// apps/web/src/lib/pantallas/sucursales.dom.test.ts   (// @vitest-environment jsdom)
const accion: AccionDeFormulario = async (e) => e;
const acciones = { crear: accion, editar: accion, cambiarActiva: accion, eliminar: accion };
const vista = (extra = {}) => ({ sucursales: [{ id: "s-1", codigo: "principal", nombre: "Sucursal principal", rol: "sucursal", region_codigo: "CL-RM", vende_al_publico: true, activa: true, revision: 1 }],
  textoDeUso: "1 de 1", puedeGestionar: true, agregarDeshabilitado: true, limite: { texto: "Llegaste al límite de tu plan Gratis: 1 sucursal. Con el plan Pago puedes tener más.", ofrecerPlanPago: true }, ...extra });
afterEach(limpiar);

test("RF-PLAT-020.CA1 · la tabla muestra código, nombre, rol, región, si vende al público y estado, y '1 de 1'", async () => {
  const c = await montar(createElement(PantallaSucursales, { vista: vista(), acciones, estadoInicial: estadoInicial("k") }));
  expect([...c.querySelectorAll("th")].map((t) => t.textContent)).toEqual(["Código", "Nombre", "Rol", "Región", "Vende al público", "Estado", "Acciones"]);
  expect(texto(c.querySelector("tbody tr")!)).toContain("principal Sucursal principal Sucursal Región Metropolitana de Santiago Sí Activa");
  expect(texto(c)).toContain("Sucursales activas: 1 de 1");
});
test("RF-PLAT-020.CA5 · RF-PLAT-063.CA2 · el botón está deshabilitado, con el mensaje y el enlace al plan Pago", async () => {
  const c = await montar(createElement(PantallaSucursales, { vista: vista(), acciones, estadoInicial: estadoInicial("k") }));
  expect(c.querySelector<HTMLButtonElement>("button[data-agregar]")!.disabled).toBe(true);
  expect(texto(c)).toContain("Llegaste al límite de tu plan Gratis: 1 sucursal. Con el plan Pago puedes tener más.");
  expect(c.querySelector<HTMLAnchorElement>("a")!.getAttribute("href")).toBe("/configuracion/plan");
  expect(texto(c.querySelector("a")!)).toBe("Quiero el plan Pago");
});
test("RF-PLAT-020.CA4 · al cambiar el código se muestra la advertencia y no se guarda hasta confirmar", async () => {
  const llamadas: FormData[] = [];
  const editar: AccionDeFormulario = async (e, d) => { llamadas.push(d); return e; };
  const c = await montar(createElement(PantallaSucursales, { vista: vista({ agregarDeshabilitado: false, limite: null }), acciones: { ...acciones, editar }, estadoInicial: estadoInicial("k") }));
  await clic(c.querySelector("button[data-editar='s-1']"));
  await escribir(c.querySelector("form[data-editar] [name=codigo]"), "CENTRO");
  await clic(c.querySelector("form[data-editar] button[type=submit]"));
  expect(texto(c)).toContain("Desde ahora tus archivos tienen que usar el código nuevo para esta sucursal. Lo que ya cargaste se mantiene.");
  expect(llamadas).toHaveLength(0);
  await clic(c.querySelector("button[data-confirmar-codigo]"));
  expect(llamadas).toHaveLength(1);
  expect(llamadas[0]!.get("confirmar_codigo")).toBe("si");
});
```

```ts
// apps/web/src/lib/pantallas/usuarios.test.ts
const ahora = new Date("2026-11-02T13:00:00Z");
const miembro = (id: string, usuarioId: string, nombre: string, correo: string, rol: string, estado = "activa", extra = {}) => ({ id, usuario: { id: usuarioId, nombre, correo, ultimo_acceso_en: null }, rol, estado, sucursal_ids: [], revision: 3, ...extra });
const inv = (extra = {}) => ({ id: "i-1", correo: "beto@abasto.test", rol: "comprador", sucursal_ids: [], estado: "pendiente", vence_en: "2026-11-09T10:00:00-03:00", invitada_por_nombre: "Ana Prueba", correo_enviado_en: "2026-11-02T09:00:00-03:00", correo_error: null, revision: 1, ...extra });

test("RF-PLAT-032.CA4 · una invitación pendiente cuyo vence_en pasó se muestra vencida", () => {
  const i = { estado: "pendiente", vence_en: "2026-11-02T10:00:00-03:00" };   // 13:00:00Z
  expect(estadoVisibleDeInvitacion(i, new Date("2026-11-02T12:59:59Z"))).toBe("pendiente");
  expect(estadoVisibleDeInvitacion(i, new Date("2026-11-02T13:00:01Z"))).toBe("vencida");
  expect(estadoVisibleDeInvitacion({ estado: "revocada", vence_en: "2020-01-01T00:00:00-03:00" }, ahora)).toBe("revocada");
});
test("RF-PLAT-030.CA6 · el correo que no salió se marca 'No pudimos enviar el correo'", () => {
  expect(estadoDelCorreo({ correo_enviado_en: null, correo_error: "SMTP_RECHAZADO" })).toEqual({ clave: "error", texto: "No pudimos enviar el correo" });
  expect(estadoDelCorreo({ correo_enviado_en: "2026-11-02T09:00:00-03:00", correo_error: null })).toEqual({ clave: "enviado", texto: "Correo enviado" });
  expect(estadoDelCorreo({ correo_enviado_en: null, correo_error: null })).toEqual({ clave: "enviando", texto: "Enviando el correo" });
});
test("RF-PLAT-030.CA3 · si el correo ya tiene una membresía desactivada se ofrece reactivarla", () => {
  const ms = [miembro("m-1", "u-ana", "Ana Prueba", "ana@abasto.test", "administrador"), miembro("m-2", "u-beto", "Beto Prueba", "beto@abasto.test", "comprador", "desactivada")];
  expect(membresiaDesactivadaDe(" BETO@abasto.test ", ms)?.id).toBe("m-2");
  expect(membresiaDesactivadaDe("ana@abasto.test", ms)).toBeNull();
});
test("RF-PLAT-033.CA1 · RF-PLAT-032.CA1 · el Administrador ve membresías, invitaciones pendientes y 'uso de limite_usuarios'; los demás roles no", async () => {
  const api = apiFalsa({
    "GET /api/v1/membresias": lista([miembro("m-1", "u-ana", "Ana Prueba", "ana@abasto.test", "administrador")]),
    "GET /api/v1/invitaciones": lista([inv()]),
    "GET /api/v1/sucursales": lista([{ id: "s-1", codigo: "principal", nombre: "Sucursal principal", rol: "sucursal", region_codigo: null, vende_al_publico: true, activa: true, revision: 1 }]),
  });
  const r = await cargarUsuarios(api.llamar, sesionDe("administrador", { uso: { limite_usuarios: 2 } }));
  expect(r.permitido && [r.datos.textoDeUso, r.datos.miUsuarioId, r.datos.invitaciones.map((i) => i.id)]).toEqual(["2 de 2", "u-ana", ["i-1"]]);
  expect(api.llamadas.find((l) => l.ruta === "/api/v1/invitaciones")!.consulta).toEqual({ estado: "pendiente" });
  const c = await cargarUsuarios(api.llamar, sesionDe("comprador"));
  expect(c).toEqual({ permitido: false, mensaje: "No tienes permiso para ver los usuarios y las invitaciones. Pídeselo a un Administrador de tu empresa." });
});
test("RF-PLAT-030.CA1 · invitar manda el correo en minúsculas, el rol y las sucursales con la clave del formulario", async () => {
  const api = apiFalsa({ "POST /api/v1/invitaciones": ok(inv(), 1, 201) });
  const e = await ejecutarInvitar({ ...deps(api, sesionDe("administrador")) }, formulario({ correo: "  Beto@Abasto.test ", rol: "encargado_sucursal", sucursal_ids: ["s-1", "s-2"], clave: "k-1" }));
  expect(api.llamadas).toEqual([{ metodo: "POST", ruta: "/api/v1/invitaciones", claveIdempotencia: "k-1", cuerpo: { correo: "beto@abasto.test", rol: "encargado_sucursal", sucursal_ids: ["s-1", "s-2"] } }]);
  expect([e.ok, e.mensaje]).toEqual([true, "Enviamos la invitación a beto@abasto.test."]);
});
test("RF-PLAT-063.CA2 · la segunda invitación en el límite de Gratis muestra el mensaje y el plan Pago", async () => {
  const api = apiFalsa({ "POST /api/v1/invitaciones": fallo(409, "LIMITE_PLAN_EXCEDIDO", "x", { detalle: { clave: "limite_usuarios", limite: 2, uso: 2 } }) });
  const e = await ejecutarInvitar(deps(api, sesionDe("administrador")), formulario({ correo: "carla@abasto.test", rol: "comprador", clave: "k" }));
  expect([e.mensaje, e.ofrecerPlanPago]).toEqual(["Llegaste al límite de tu plan Gratis: 2 usuarios. Con el plan Pago puedes tener más.", true]);
});
test("RF-PLAT-030.CA5 · los errores de la API (YA_ES_MIEMBRO, INVITACION_PENDIENTE_EXISTE, ENCARGADO_SIN_SUCURSAL) llegan tal cual", async () => {
  for (const [codigo, mensaje] of [["YA_ES_MIEMBRO", "ana@abasto.test ya es parte de Ferretería Prueba Uno SpA."], ["INVITACION_PENDIENTE_EXISTE", "Ya hay una invitación pendiente para beto@abasto.test. Puedes reenviarla."], ["ENCARGADO_SIN_SUCURSAL", "Elige al menos una sucursal para este Encargado."]] as const) {
    const api = apiFalsa({ "POST /api/v1/invitaciones": fallo(409, codigo, mensaje) });
    expect((await ejecutarInvitar(deps(api, sesionDe("administrador")), formulario({ correo: "x@abasto.test", rol: "comprador", clave: "k" }))).mensaje).toBe(mensaje);
  }
});
test("RF-PLAT-032.CA1 · reenviar y revocar usan Idempotency-Key e If-Match de la invitación", async () => {
  const api = apiFalsa({ "POST /api/v1/invitaciones/i-1/reenviar": ok(inv({ revision: 2 }), 2), "POST /api/v1/invitaciones/i-1/revocar": ok(inv({ estado: "revocada" }), 2) });
  const d = deps(api, sesionDe("administrador"));
  expect((await ejecutarReenviar(d, formulario({ id: "i-1", revision: "1", correo: "beto@abasto.test", clave: "k-1" }))).mensaje).toBe("Reenviamos la invitación a beto@abasto.test.");
  expect((await ejecutarRevocar(d, formulario({ id: "i-1", revision: "1", correo: "beto@abasto.test", clave: "k-2" }))).mensaje).toBe("Revocamos la invitación a beto@abasto.test.");
  expect(api.llamadas.map((l) => [l.metodo, l.ruta, l.ifMatch, l.claveIdempotencia])).toEqual([["POST", "/api/v1/invitaciones/i-1/reenviar", 1, "k-1"], ["POST", "/api/v1/invitaciones/i-1/revocar", 1, "k-2"]]);
});
test("RF-PLAT-033.CA1 · RF-PLAT-034.CA5 · cambiar rol, desactivar y activar mandan If-Match; el límite al activar usa el mensaje de Gratis", async () => {
  const api = apiFalsa({
    "PATCH /api/v1/membresias/m-2": ok(miembro("m-2", "u-beto", "Beto Prueba", "beto@abasto.test", "comprador"), 4),
    "POST /api/v1/membresias/m-2/desactivar": ok({}, 5),
    "POST /api/v1/membresias/m-2/activar": fallo(409, "LIMITE_PLAN_EXCEDIDO", "x", { detalle: { clave: "limite_usuarios", limite: 2, uso: 2 } }),
  });
  const d = deps(api, sesionDe("administrador"));
  await ejecutarCambiarRol(d, formulario({ id: "m-2", revision: "3", rol: "comprador", nombre: "Beto Prueba" }));
  await ejecutarDesactivarMembresia(d, formulario({ id: "m-2", revision: "4", nombre: "Beto Prueba", clave: "k-1" }));
  const e = await ejecutarActivarMembresia(d, formulario({ id: "m-2", revision: "5", nombre: "Beto Prueba", clave: "k-2" }));
  expect(api.llamadas.map((l) => [l.metodo, l.ruta, l.ifMatch, l.claveIdempotencia])).toEqual([["PATCH", "/api/v1/membresias/m-2", 3, undefined], ["POST", "/api/v1/membresias/m-2/desactivar", 4, "k-1"], ["POST", "/api/v1/membresias/m-2/activar", 5, "k-2"]]);
  expect(api.llamadas[0]!.cuerpo).toEqual({ rol: "comprador", sucursal_ids: [] });
  expect(e.mensaje).toBe("Llegaste al límite de tu plan Gratis: 2 usuarios. Con el plan Pago puedes tener más.");
});
test("T17 · dar el rol Administrador sin reautenticación vigente pide la contraseña y, al escribirla, cambia el rol (Review Focus 5)", async () => {
  let reautenticado = false;
  const api = apiFalsa({ "PATCH /api/v1/membresias/m-2": () => (reautenticado ? ok({}, 4) : fallo(403, "REAUTENTICACION_REQUERIDA", "Vuelve a escribir tu contraseña para confirmar esta acción.")) });
  let guardada: OperacionPendiente | null = null;
  const d = { ...deps(api, sesionDe("administrador")), guardarPendiente: async (p: OperacionPendiente) => { guardada = p; }, leerPendiente: async () => guardada, borrarPendiente: async () => { guardada = null; },
    metodosDeEntrada: async () => ({ contrasena: true, google: true }), reautenticar: async () => { reautenticado = true; return { ok: true as const }; }, iniciarGoogle: async () => "" };
  const primero = await ejecutarCambiarRol(d, formulario({ id: "m-2", revision: "3", rol: "administrador", nombre: "Beto Prueba" }));
  expect([primero.ok, primero.reautenticar]).toEqual([false, "contrasena"]);
  const segundo = await ejecutarConfirmarContrasena(d, formulario({ contrasena: "correcta" }));
  expect([segundo.ok, segundo.mensaje]).toEqual([true, "Cambiamos el rol de Beto Prueba a Administrador."]);
  expect(api.llamadas.map((l) => l.cuerpo)).toEqual([{ rol: "administrador", sucursal_ids: [] }, { rol: "administrador", sucursal_ids: [] }]);
});
```

```ts
// apps/web/src/lib/pantallas/usuarios.dom.test.ts   (// @vitest-environment jsdom)
const vacia: AccionDeFormulario = async (e) => e;
const acciones = { invitar: vacia, reenviar: vacia, revocar: vacia, cambiarRol: vacia, desactivar: vacia, activar: vacia, confirmarContrasena: vacia, confirmarConGoogle: async () => undefined };
const vista = { membresias: [
    { id: "m-1", usuario: { id: "u-ana", nombre: "Ana Prueba", correo: "ana@abasto.test", ultimo_acceso_en: "2026-11-01T14:05:00-03:00" }, rol: "administrador", estado: "activa", sucursal_ids: [], revision: 1 },
    { id: "m-2", usuario: { id: "u-beto", nombre: "Beto Prueba", correo: "beto@abasto.test", ultimo_acceso_en: null }, rol: "encargado_sucursal", estado: "activa", sucursal_ids: ["s-1"], revision: 3 },
    { id: "m-3", usuario: { id: "u-carla", nombre: "Carla Prueba", correo: "carla@abasto.test", ultimo_acceso_en: null }, rol: "comprador", estado: "desactivada", sucursal_ids: [], revision: 2 }],
  invitaciones: [{ id: "i-1", correo: "dario@abasto.test", rol: "comprador", sucursal_ids: [], estado: "pendiente", vence_en: "2026-11-09T10:00:00-03:00", invitada_por_nombre: "Ana Prueba", correo_enviado_en: null, correo_error: "SMTP_RECHAZADO", revision: 1 }],
  sucursales: [{ id: "s-1", nombre: "Sucursal principal" }], textoDeUso: "3 de 3", miUsuarioId: "u-ana", ahora: "2026-11-02T13:00:00Z" };
afterEach(limpiar);

test("RF-PLAT-033.CA1 · la tabla de membresías trae nombre, correo, rol, sucursales, estado y último acceso", async () => {
  const c = await montar(createElement(PantallaUsuarios, { vista, acciones, estadoInicial: estadoInicial("k"), soloGoogle: false }));
  expect([...c.querySelectorAll("table[data-membresias] th")].map((t) => t.textContent)).toEqual(["Nombre", "Correo", "Rol", "Sucursales", "Estado", "Último acceso", "Acciones"]);
  const filas = [...c.querySelectorAll("table[data-membresias] tbody tr")].map(texto);
  expect(filas[0]).toContain("Ana Prueba ana@abasto.test Administrador — Activa 01-11-2026 14:05");
  expect(filas[1]).toContain("Beto Prueba beto@abasto.test Encargado de sucursal Sucursal principal Activa Nunca");
});
test("RF-PLAT-033.CA1 · tu propia fila no ofrece cambiar rol ni desactivar", async () => {
  const c = await montar(createElement(PantallaUsuarios, { vista, acciones, estadoInicial: estadoInicial("k"), soloGoogle: false }));
  const propia = c.querySelector("table[data-membresias] tbody tr")!;
  expect(texto(propia)).toContain("Eres tú");
  expect(propia.querySelectorAll("button")).toHaveLength(0);
});
test("RF-PLAT-034.CA5 · una membresía desactivada ofrece 'Reactivar' y ninguna pantalla ofrece borrar", async () => {
  const c = await montar(createElement(PantallaUsuarios, { vista, acciones, estadoInicial: estadoInicial("k"), soloGoogle: false }));
  const filas = [...c.querySelectorAll("table[data-membresias] tbody tr")];
  expect([...filas[2]!.querySelectorAll("button")].map((b) => b.textContent)).toEqual(["Reactivar"]);
  expect(texto(c).toLowerCase()).not.toMatch(/eliminar|borrar/);
});
test("RF-PLAT-032.CA1 · RF-PLAT-030.CA6 · la invitación muestra quién invitó, el vencimiento, 'No pudimos enviar el correo', Reenviar y Revocar", async () => {
  const c = await montar(createElement(PantallaUsuarios, { vista, acciones, estadoInicial: estadoInicial("k"), soloGoogle: false }));
  const fila = texto(c.querySelector("table[data-invitaciones] tbody tr")!);
  expect(fila).toContain("dario@abasto.test Comprador");
  expect(fila).toContain("Invitó: Ana Prueba");
  expect(fila).toContain("Vence el 09-11-2026");
  expect(fila).toContain("No pudimos enviar el correo");
  expect([...c.querySelectorAll("table[data-invitaciones] button")].map((b) => b.textContent)).toEqual(["Reenviar", "Revocar"]);
});
test("RF-PLAT-030.CA5 · el formulario de invitar pide sucursales solo si el rol es Encargado", async () => {
  const c = await montar(createElement(PantallaUsuarios, { vista, acciones, estadoInicial: estadoInicial("k"), soloGoogle: false }));
  expect(c.querySelector("form[data-invitar] [name=sucursal_ids]")).toBeNull();
  await escribir(c.querySelector("form[data-invitar] [name=rol]"), "encargado_sucursal");
  expect([...c.querySelectorAll("form[data-invitar] [name=sucursal_ids]")].map((i) => (i as HTMLInputElement).value)).toEqual(["s-1"]);
});
test("T17 · cuando la API pide reautenticar se abre el diálogo de contraseña, o el de Google si la cuenta no tiene contraseña", async () => {
  const pide = { ...estadoInicial("k"), reautenticar: "contrasena" as const };
  let c = await montar(createElement(PantallaUsuarios, { vista, acciones, estadoInicial: pide, soloGoogle: false }));
  expect(texto(c.querySelector("dialog")!)).toContain("Confirma que eres tú");
  expect(c.querySelector("dialog input[type=password]")!.getAttribute("autocomplete")).toBe("current-password");
  expect(texto(c.querySelector("dialog button[type=submit]")!)).toBe("Confirmar y continuar");
  limpiar();
  c = await montar(createElement(PantallaUsuarios, { vista, acciones, estadoInicial: { ...pide, reautenticar: "google" }, soloGoogle: true }));
  expect(texto(c.querySelector("dialog")!)).toContain("Tu cuenta entra con Google. Vuelve a entrar con Google para confirmar.");
  expect(c.querySelector("dialog input[type=password]")).toBeNull();
  expect(texto(c.querySelector("dialog button[data-google]")!)).toBe("Volver a entrar con Google");
});
```

```ts
// apps/web/src/lib/pantallas/auditoria.test.ts
const fila = (extra = {}) => ({ id: "a-1", instante: "2026-11-01T14:05:00-03:00", actor_usuario_id: "u-ana", actor_tipo: "usuario", actor_nombre: "Ana Prueba", actor_rol: "administrador", acceso_soporte_id: null,
  accion: "sucursal.creada", accion_texto: "Creó la sucursal", entidad: "sucursal", entidad_id: "3f2a9c1e-0000-4000-8000-000000000001", antes: null, despues: { codigo: "CENTRO", nombre: "Sucursal Centro" }, ...extra });

test("RF-PLAT-101.CA1 · quién, en palabras", () => {
  expect(textoDeActor(fila())).toBe("Ana Prueba (Administrador)");
  expect(textoDeActor(fila({ actor_tipo: "super_admin", actor_nombre: null, actor_rol: null }))).toBe("Equipo de Abasto (soporte)");
  expect(textoDeActor(fila({ actor_tipo: "sistema", actor_nombre: null, actor_rol: null }))).toBe("Abasto (automático)");
  expect(textoDeActor(fila({ actor_tipo: "abastin", actor_nombre: null, actor_rol: null }))).toBe("Abastin");
  expect(textoDeActor(fila({ actor_nombre: null, actor_rol: null }))).toBe("Usuario eliminado");
  expect(textoDeActor(fila({ actor_nombre: "Usuario eliminado", actor_rol: null }))).toBe("Usuario eliminado");
});
test("RF-PLAT-101.CA1 · sobre qué: entidad con su nombre o, si no hay, con su número corto", () => {
  expect(textoDeEntidad(fila())).toBe("Sucursal «Sucursal Centro»");
  expect(textoDeEntidad(fila({ entidad: "invitacion", antes: { correo: "beto@abasto.test" }, despues: { estado: "revocada" } }))).toBe("Invitación «beto@abasto.test»");
  expect(textoDeEntidad(fila({ despues: { activa: false }, antes: { activa: true } }))).toBe("Sucursal 3f2a9c1e");
});
test("RF-PLAT-101.CA1 · los cambios van como antes → después, solo los campos que cambiaron", () => {
  expect(cambiosDe({ nombre: "Casa Matriz", activa: true }, { nombre: "Sucursal Centro", activa: true })).toEqual([{ campo: "Nombre", antes: "Casa Matriz", despues: "Sucursal Centro" }]);
  expect(cambiosDe(null, { id: "x", codigo: "CENTRO", vende_al_publico: true, rol: "comprador" })).toEqual([{ campo: "Código", antes: "—", despues: "CENTRO" }, { campo: "Vende al público", antes: "—", despues: "Sí" }, { campo: "Rol", antes: "—", despues: "Comprador" }]);
});
test("RF-PLAT-101.CA4 · la acción va con el texto de la API y, si falta, con su código", () => {
  expect(textoDeAccionDeFila(fila())).toBe("Creó la sucursal");
  expect(textoDeAccionDeFila(fila({ accion: "demo.nueva_accion", accion_texto: null }))).toBe("demo.nueva_accion");
});
test("RF-PLAT-101.CA2 · los filtros de la dirección pasan a la consulta de la API y lo inválido se descarta", () => {
  const q = new URLSearchParams("persona=u-ana&actor=usuario&accion=sucursal.creada&entidad=sucursal&desde=2026-11-01&hasta=2026-11-02&acceso_soporte_id=a-9&cursor=abc");
  expect(consultaDeAuditoria(q)).toEqual({ actor_usuario_id: "u-ana", actor_tipo: "usuario", accion: "sucursal.creada", entidad: "sucursal", instante_desde: "2026-11-01T00:00:00-03:00", instante_hasta: "2026-11-02T23:59:59-03:00", acceso_soporte_id: "a-9", cursor: "abc" });
  expect(consultaDeAuditoria(new URLSearchParams("actor=hacker&entidad=tabla_x&accion=otra&desde=ayer"))).toEqual({});
});
test("RF-PLAT-101.CA1 · RF-PLAT-101.CA3 · la lista conserva el orden de la API y solo la ve quien puede", async () => {
  const api = apiFalsa({ "GET /api/v1/auditoria": lista([fila({ id: "a-2" }), fila({ id: "a-1" })], "cursor-2"), "GET /api/v1/membresias": lista([]) });
  const r = await cargarAuditoria(api.llamar, sesionDe("administrador"), new URLSearchParams("entidad=sucursal"));
  expect(r.permitido && [r.datos.filas.map((f) => f.id), r.datos.siguienteCursor]).toEqual([["a-2", "a-1"], "cursor-2"]);
  expect(api.llamadas[0]!.consulta).toEqual({ entidad: "sucursal" });
  expect(await cargarAuditoria(api.llamar, sesionDe("comprador"), new URLSearchParams())).toEqual({ permitido: false, mensaje: "No tienes permiso para ver la auditoría. Pídeselo a un Administrador de tu empresa." });
});
```

```ts
// apps/web/src/lib/pantallas/auditoria.dom.test.ts   (// @vitest-environment jsdom)
afterEach(limpiar);
test("RF-PLAT-101.CA1 · RF-PLAT-101.CA4 · la tabla muestra cada columna y el código cuando falta el texto", async () => {
  const filas = [
    { id: "a-2", instante: "2026-11-01T14:06:00-03:00", actor_usuario_id: "u-ana", actor_tipo: "usuario", actor_nombre: "Ana Prueba", actor_rol: "administrador", acceso_soporte_id: null, accion: "demo.nueva_accion", accion_texto: null, entidad: "empresa", entidad_id: "e-1", antes: { nombre_fantasia: "Ferretería Uno" }, despues: { nombre_fantasia: "Ferretería Prueba Uno SpA" } },
    { id: "a-1", instante: "2026-11-01T14:05:00-03:00", actor_usuario_id: null, actor_tipo: "super_admin", actor_nombre: null, actor_rol: null, acceso_soporte_id: "a-9", accion: "sucursal.creada", accion_texto: "Creó la sucursal", entidad: "sucursal", entidad_id: "3f2a9c1e-0000-4000-8000-000000000001", antes: null, despues: { codigo: "CENTRO" } }];
  const c = await montar(createElement(TablaAuditoria, { filas, consulta: {}, personas: [{ id: "u-ana", nombre: "Ana Prueba" }], siguienteCursor: "cursor-2" }));
  expect([...c.querySelectorAll("th")].map((t) => t.textContent)).toEqual(["Fecha y hora", "Quién", "Qué hizo", "Sobre qué", "Cambios"]);
  const f = [...c.querySelectorAll("tbody tr")].map(texto);
  expect(f[0]).toBe("01-11-2026 14:06 Ana Prueba (Administrador) demo.nueva_accion Empresa «Ferretería Prueba Uno SpA» Nombre de fantasía: Ferretería Uno → Ferretería Prueba Uno SpA");
  expect(f[1]).toContain("Equipo de Abasto (soporte) Creó la sucursal");
  expect(c.querySelector<HTMLAnchorElement>("a[data-acceso-soporte]")!.getAttribute("href")).toBe("/auditoria?acceso_soporte_id=a-9");
  expect(c.querySelector<HTMLAnchorElement>("a[data-mas]")!.getAttribute("href")).toBe("/auditoria?cursor=cursor-2");
});
test("RF-PLAT-101.CA2 · el formulario de filtros trae fechas, persona, tipo de actor, acción y entidad, y muestra el acceso de soporte activo", async () => {
  const c = await montar(createElement(TablaAuditoria, { filas: [], consulta: { acceso_soporte_id: "a-9", entidad: "sucursal" }, personas: [{ id: "u-ana", nombre: "Ana Prueba" }], siguienteCursor: null }));
  expect([...c.querySelectorAll("form[data-filtros] [name]")].map((e) => e.getAttribute("name"))).toEqual(["desde", "hasta", "persona", "actor", "accion", "entidad"]);
  expect(c.querySelector<HTMLSelectElement>("[name=entidad]")!.value).toBe("sucursal");
  expect([...c.querySelectorAll("[name=actor] option")].map((o) => o.textContent)).toEqual(["Todos", "Una persona", "Equipo de Abasto (soporte)", "Abasto (automático)", "Abastin"]);
  expect(texto(c.querySelector("[data-filtro-soporte]")!)).toContain("Solo lo hecho con un acceso de soporte");
  expect(c.querySelector<HTMLAnchorElement>("[data-filtro-soporte] a")!.getAttribute("href")).toBe("/auditoria?entidad=sucursal");
  expect(texto(c)).toContain("No hay movimientos con esos filtros.");
});
```

```ts
// apps/web/src/lib/pantallas/avisos.test.ts
import { vi } from "vitest";
const aviso = (extra = {}) => ({ id: "n-1", evento: "invitacion.aceptada", texto: "Beto aceptó tu invitación", entidad: "invitacion", entidad_id: "i-1", empresa_id: "e-1", empresa_nombre: "Ferretería Prueba Uno SpA", creado_en: "2026-11-01T14:05:00-03:00", leida_en: null, ...extra });
function abrir(api: ReturnType<typeof apiFalsa>, sesionInicial: ReturnType<typeof sesionDe>, sesionLuego: ReturnType<typeof sesionDe> | null, cambio: { ok: boolean }) {
  const orden: string[] = [];
  const llamar = (async (p: PeticionApi) => { orden.push(`${p.metodo} ${p.ruta}`); return api.llamar(p); }) as LlamarApi;
  return { orden, deps: { ...deps({ llamar }, sesionInicial), cambiarEmpresa: async (id: string) => { orden.push(`cambiar:${id}`); return cambio; }, leerSesion: async () => { orden.push("sesion"); return sesionLuego ?? sesionInicial; } } };
}

test("RF-PLAT-110.CA1 · el contador cuenta los no leídos y marca 'N+' si hay más", async () => {
  const api = apiFalsa({ "GET /api/v1/notificaciones": lista([aviso(), aviso({ id: "n-2" }), aviso({ id: "n-3" })]) });
  expect(await contarNoLeidos(api.llamar)).toEqual({ cantidad: 3, hayMas: false });
  expect(api.llamadas[0]!.consulta).toEqual({ no_leidas: "true" });
  expect([textoDelContador({ cantidad: 3, hayMas: false }), textoDelContador({ cantidad: 3, hayMas: true }), textoDelContador({ cantidad: 0, hayMas: false })]).toEqual(["3", "3+", ""]);
});
test("RF-PLAT-110.CA1 · el contador se refresca cada avisos_refresco_segundos sin recargar la página", async () => {
  vi.useFakeTimers();
  const valores = [5, 7]; const leer = vi.fn(async () => valores.shift() ?? 0); const aplicar = vi.fn();
  const detener = iniciarRefresco(leer, aplicar, 60);
  await vi.advanceTimersByTimeAsync(59_999); expect(leer).toHaveBeenCalledTimes(0);
  await vi.advanceTimersByTimeAsync(1); expect(aplicar).toHaveBeenLastCalledWith(5);
  await vi.advanceTimersByTimeAsync(60_000); expect(aplicar).toHaveBeenLastCalledWith(7);
  detener(); await vi.advanceTimersByTimeAsync(120_000); expect(leer).toHaveBeenCalledTimes(2);
  vi.useRealTimers();
});
test("RF-PLAT-110.CA2 · la bandeja conserva el orden de la API y 'Solo no leídos' pide no_leidas=true", async () => {
  const api = apiFalsa({ "GET /api/v1/notificaciones": lista([aviso({ id: "n-2" }), aviso({ id: "n-1" })], "c-2") });
  const todos = await cargarAvisos(api.llamar, false, null);
  expect([todos.avisos.map((a) => a.id), todos.siguienteCursor]).toEqual([["n-2", "n-1"], "c-2"]);
  expect(api.llamadas[0]!.consulta).toEqual({});
  await cargarAvisos(api.llamar, true, "c-2");
  expect(api.llamadas[1]!.consulta).toEqual({ no_leidas: "true", cursor: "c-2" });
});
test("RF-PLAT-110.CA3 · abrir un aviso de la empresa activa lo marca como leído y lleva a la entidad", async () => {
  const api = apiFalsa({ "POST /api/v1/notificaciones/n-1/marcar_leida": ok({}) });
  const { deps: d, orden } = abrir(api, sesionDe("administrador"), null, { ok: true });
  expect(await ejecutarAbrirAviso(d, { id: "n-1", empresa_id: "e-1", entidad: "invitacion" })).toEqual({ tipo: "ruta", ruta: "/configuracion/usuarios" });
  expect(orden).toEqual(["POST /api/v1/notificaciones/n-1/marcar_leida"]);
});
test("RF-PLAT-110.CA3 · RF-PLAT-012.CA2 · un aviso de otra empresa cambia la empresa activa, relee el rol y recién ahí marca y decide", async () => {
  const api = apiFalsa({ "POST /api/v1/notificaciones/n-1/marcar_leida": ok({}) });
  const { deps: d, orden } = abrir(api, sesionDe("administrador"), sesionDe("comprador", { empresaId: "e-2" }), { ok: true });
  expect(await ejecutarAbrirAviso(d, { id: "n-1", empresa_id: "e-2", entidad: "sucursal" })).toEqual({ tipo: "ruta", ruta: "/configuracion/sucursales" });
  expect(orden).toEqual(["cambiar:e-2", "sesion", "POST /api/v1/notificaciones/n-1/marcar_leida"]);
});
test("RF-PLAT-110.CA5 · si ya no hay acceso a la empresa, se muestra el aviso de acceso y no se abre nada", async () => {
  const api = apiFalsa({});
  const { deps: d, orden } = abrir(api, sesionDe("administrador"), null, { ok: false });
  expect(await ejecutarAbrirAviso(d, { id: "n-1", empresa_id: "e-2", entidad: "invitacion" })).toEqual({ tipo: "sin_acceso", mensaje: "Ya no tienes acceso a este elemento." });
  expect(orden).toEqual(["cambiar:e-2"]);
});
test("RF-PLAT-110.CA5 · si el rol ya no permite ver la entidad, se marca como leído y se muestra el mismo texto", async () => {
  const api = apiFalsa({ "POST /api/v1/notificaciones/n-1/marcar_leida": ok({}) });
  const { deps: d } = abrir(api, sesionDe("encargado_sucursal"), null, { ok: true });
  expect(await ejecutarAbrirAviso(d, { id: "n-1", empresa_id: "e-1", entidad: "membresia" })).toEqual({ tipo: "sin_acceso", mensaje: "Ya no tienes acceso a este elemento." });
  expect(api.llamadas.map((l) => l.ruta)).toContain("/api/v1/notificaciones/n-1/marcar_leida");
});
test("RF-PLAT-110.CA3 · destino por entidad y un aviso sin entidad solo se marca", () => {
  expect([["empresa", "administrador"], ["sucursal", "encargado_sucursal"], ["invitacion", "administrador"], ["membresia", "administrador"], ["carga", "administrador"], [null, "administrador"]]
    .map(([entidad, rol]) => destinoDeAviso({ entidad }, rol as Rol))).toEqual([{ tipo: "ruta", ruta: "/configuracion/empresa" }, { tipo: "ruta", ruta: "/configuracion/sucursales" }, { tipo: "ruta", ruta: "/configuracion/usuarios" }, { tipo: "ruta", ruta: "/configuracion/usuarios" }, { tipo: "sin_destino" }, { tipo: "sin_destino" }]);
  expect(destinoDeAviso({ entidad: "empresa" }, "encargado_sucursal")).toEqual({ tipo: "sin_acceso", mensaje: "Ya no tienes acceso a este elemento." });
});
test("RF-PLAT-110.CA4 · 'Marcar todo como leído' llama a la ruta y cuenta lo marcado", async () => {
  const api = apiFalsa({ "POST /api/v1/notificaciones/marcar_todas_leidas": ok({ marcadas: 4 }) });
  expect((await ejecutarMarcarTodo(deps(api, sesionDe("administrador")))).mensaje).toBe("Marcaste 4 avisos como leídos.");
  const una = apiFalsa({ "POST /api/v1/notificaciones/marcar_todas_leidas": ok({ marcadas: 1 }) });
  expect((await ejecutarMarcarTodo(deps(una, sesionDe("administrador")))).mensaje).toBe("Marcaste 1 aviso como leído.");
  const nada = apiFalsa({ "POST /api/v1/notificaciones/marcar_todas_leidas": ok({ marcadas: 0 }) });
  expect((await ejecutarMarcarTodo(deps(nada, sesionDe("administrador")))).mensaje).toBe("No tenías avisos sin leer.");
});
```

```ts
// apps/web/src/lib/pantallas/avisos.dom.test.ts   (// @vitest-environment jsdom)
afterEach(limpiar);
const avisos = [
  { id: "n-2", evento: "invitacion.aceptada", texto: "Beto aceptó tu invitación", entidad: "invitacion", entidad_id: "i-1", empresa_id: "e-1", empresa_nombre: "Ferretería Prueba Uno SpA", creado_en: "2026-11-02T09:00:00-03:00", leida_en: null },
  { id: "n-1", evento: "empresa.limite_alcanzado", texto: "Tu empresa llegó al límite de usuarios", entidad: "empresa", entidad_id: "e-2", empresa_id: "e-2", empresa_nombre: "Ferretería Prueba Dos SpA", creado_en: "2026-11-01T14:05:00-03:00", leida_en: "2026-11-01T15:00:00-03:00" }];
const abrirAviso = async () => undefined; const marcarTodo = async () => undefined;

test("RF-PLAT-110.CA2 · RF-PLAT-012.CA5 · cada aviso muestra texto, empresa, fecha y hora, y marca de no leído, en el orden recibido", async () => {
  const c = await montar(createElement(ListaAvisos, { avisos, soloNoLeidos: false, siguienteCursor: null, abrir: abrirAviso, marcarTodo }));
  const items = [...c.querySelectorAll("li[data-aviso]")];
  expect(items.map(texto)).toEqual(["No leído Beto aceptó tu invitación Ferretería Prueba Uno SpA 02-11-2026 09:00", "Tu empresa llegó al límite de usuarios Ferretería Prueba Dos SpA 01-11-2026 14:05"]);
  expect(items.map((i) => i.getAttribute("data-no-leido"))).toEqual(["true", "false"]);
});
test("RF-PLAT-110.CA2 · RF-PLAT-110.CA4 · 'Solo no leídos' refleja el filtro y 'Marcar todo como leído' está disponible", async () => {
  const c = await montar(createElement(ListaAvisos, { avisos: [], soloNoLeidos: true, siguienteCursor: null, abrir: abrirAviso, marcarTodo }));
  expect(c.querySelector<HTMLInputElement>("input[name=no_leidas]")!.checked).toBe(true);
  expect(texto(c)).toContain("Solo no leídos");
  expect(texto(c.querySelector("button[data-marcar-todo]")!)).toBe("Marcar todo como leído");
  expect(texto(c)).toContain("No tienes avisos sin leer.");
});
test("RF-PLAT-110.CA5 · el aviso de acceso se muestra en la bandeja", async () => {
  const c = await montar(createElement(ListaAvisos, { avisos, soloNoLeidos: false, siguienteCursor: null, abrir: abrirAviso, marcarTodo, mensaje: "Ya no tienes acceso a este elemento." }));
  expect(c.querySelector("[role=alert]")!.textContent).toBe("Ya no tienes acceso a este elemento.");
});
```

```ts
// apps/web/src/lib/pantallas/preferencias.test.ts
const prefs = [
  { evento: "carga.rechazada", por_correo: true, es_obligatorio: false, por_defecto: true },
  { evento: "corrida.exitosa", por_correo: false, es_obligatorio: false, por_defecto: false },
  { evento: "empresa.suspendida", por_correo: true, es_obligatorio: true, por_defecto: true }];

test("RF-PLAT-111.CA2 · se guardan solo los eventos no obligatorios, con el valor de cada casilla", async () => {
  const api = apiFalsa({ "PUT /api/v1/preferencias_aviso": ok(prefs) });
  const e = await ejecutarGuardarPreferencias(deps(api, sesionDe("administrador")), formulario({ evento: ["carga.rechazada", "corrida.exitosa"], "por_correo:carga.rechazada": "on" }));
  expect(api.llamadas).toEqual([{ metodo: "PUT", ruta: "/api/v1/preferencias_aviso", cuerpo: [{ evento: "carga.rechazada", por_correo: true }, { evento: "corrida.exitosa", por_correo: false }] }]);
  expect([e.ok, e.mensaje]).toEqual([true, "Guardamos tus preferencias."]);
});
test("RF-PLAT-111.CA2 · el listado conserva el orden de la API y cada evento lleva su rótulo", async () => {
  const api = apiFalsa({ "GET /api/v1/preferencias_aviso": ok(prefs) });
  const r = await cargarPreferencias(api.llamar);
  expect(r.map((p) => [p.evento, p.rotulo])).toEqual([["carga.rechazada", "Se rechazó una carga de archivos"], ["corrida.exitosa", "Se calcularon las sugerencias de compra"], ["empresa.suspendida", "Suspendieron la cuenta de tu empresa"]]);
  expect(Object.keys(ETIQUETAS_DE_EVENTO)).toHaveLength(42);
});
```

```ts
// apps/web/src/lib/pantallas/preferencias.dom.test.ts   (// @vitest-environment jsdom)
afterEach(limpiar);
const filas = [
  { evento: "carga.rechazada", rotulo: "Se rechazó una carga de archivos", por_correo: true, es_obligatorio: false, por_defecto: true },
  { evento: "empresa.suspendida", rotulo: "Suspendieron la cuenta de tu empresa", por_correo: true, es_obligatorio: true, por_defecto: true }];

test("RF-PLAT-111.CA2 · cada evento tiene la casilla 'También por correo'; el obligatorio sale marcado, bloqueado y con su texto", async () => {
  const c = await montar(createElement(FormularioPreferencias, { preferencias: filas, accion: async (e: EstadoFormulario) => e, estadoInicial: estadoInicial("k") }));
  const grupos = [...c.querySelectorAll("fieldset")];
  expect(grupos.map((g) => g.querySelector("legend")!.textContent)).toEqual(["Se rechazó una carga de archivos", "Suspendieron la cuenta de tu empresa"]);
  const libre = grupos[0]!.querySelector<HTMLInputElement>("input[type=checkbox]")!;
  const fijo = grupos[1]!.querySelector<HTMLInputElement>("input[type=checkbox]")!;
  expect([libre.checked, libre.disabled, texto(grupos[0]!.querySelector("label")!)]).toEqual([true, false, "También por correo"]);
  expect([fijo.checked, fijo.disabled]).toEqual([true, true]);
  expect(texto(grupos[1]!)).toContain("Este aviso siempre llega por correo.");
  expect(c.querySelectorAll("input[name=evento]")).toHaveLength(1);
});
test("T17 · la página del plan Pago de B1 explica que llega pronto y da el correo de contacto", async () => {
  const c = await montar(createElement(PaginaPlanPago, { correoContacto: "contacto@abasto.test" }));
  expect(texto(c)).toContain("Muy pronto podrás pedir el plan Pago desde aquí. Mientras tanto, escríbenos a contacto@abasto.test.");
});
```

```ts
// apps/web/src/api/esquema.pantallas.test-d.ts
import { expectTypeOf, test } from "vitest";
import type { paths } from "./esquema";
import type { SucursalVista, MembresiaVista, InvitacionVista, FilaAuditoria, AvisoVista, EmpresaVista } from "../lib/pantallas/tipos";

type Cuerpo<R> = R extends { content: { "application/json": infer T } } ? T : never;
type Elemento<T> = T extends { datos: (infer E)[] } ? E : never;
type Ok<P extends { get: { responses: { 200: unknown } } }> = Cuerpo<P["get"]["responses"][200]>;

test("T17 · lo que las pantallas leen de la API existe en el contrato (T17-3)", () => {
  expectTypeOf<Ok<paths["/api/v1/sucursales"]>>().toExtend<{ datos: SucursalVista[] }>();
  expectTypeOf<Elemento<Ok<paths["/api/v1/membresias"]>>>().toExtend<MembresiaVista>();
  expectTypeOf<Elemento<Ok<paths["/api/v1/invitaciones"]>>>().toExtend<InvitacionVista>();
  expectTypeOf<Elemento<Ok<paths["/api/v1/auditoria"]>>>().toExtend<FilaAuditoria>();
  expectTypeOf<Elemento<Ok<paths["/api/v1/notificaciones"]>>>().toExtend<AvisoVista>();
  expectTypeOf<Ok<paths["/api/v1/empresa"]>>().toExtend<EmpresaVista>();
});
```

(`tipos.ts` declara a mano `EmpresaVista`, `SucursalVista`, `MembresiaVista`, `InvitacionVista`, `FilaAuditoria`, `AvisoVista` y `PreferenciaVista` con exactamente los campos que usan las pruebas de arriba; los tipos del contrato deben poder asignarse a ellos.)

```python
# apps/api/pruebas/calidad/test_pantallas_web.py
import re
from pathlib import Path

import pytest

from abasto_api.auditoria.acciones import Accion as AccionAuditoria
from apps.api.pruebas.utiles_especificacion import RAIZ_REPO

PANTALLAS = RAIZ_REPO / "apps/web/src/lib/pantallas"
B1 = {"empresa.creada", "empresa.datos_actualizados", "sucursal.creada", "sucursal.actualizada", "sucursal.desactivada", "sucursal.reactivada", "sucursal.eliminada",
      "invitacion.creada", "invitacion.reenviada", "invitacion.revocada", "invitacion.aceptada", "membresia.rol_cambiado", "membresia.sucursales_cambiadas",
      "membresia.desactivada", "membresia.reactivada", "usuario.nombre_cambiado", "usuario.terminos_aceptados", "usuario.eliminado"}


def _codigos(archivo: str, nombre: str) -> list[str]:
    texto = (PANTALLAS / archivo).read_text(encoding="utf-8")
    cuerpo = re.search(rf"export const {nombre}\b.*?\n\];?|export const {nombre}\b.*?\n\}};?", texto, re.S)
    assert cuerpo, f"{archivo} no declara {nombre}"
    return re.findall(r'(?:codigo: |^\s*)"([a-z0-9_.]+)"', cuerpo.group(0), re.M)


@pytest.mark.criterio("RF-PLAT-111.CA2")
def test_etiquetas_de_evento_cubren_la_tabla_7_2_de_01() -> None:
    texto = (RAIZ_REPO / "docs/requerimientos/01-plataforma-y-planes.md").read_text(encoding="utf-8")
    tabla = texto.split("### 7.2 ", 1)[1].split("\n---", 1)[0]
    eventos: set[str] = set()
    for linea in tabla.splitlines():
        if linea.startswith("| `"):
            eventos |= set(re.findall(r"`([a-z0-9_.]+)`", linea.split("|")[1]))
    assert len(eventos) == 42
    etiquetas = set(_codigos("avisos_etiquetas.ts", "ETIQUETAS_DE_EVENTO"))
    assert etiquetas == eventos


@pytest.mark.criterio("RF-PLAT-101.CA2")
def test_filtro_de_acciones_de_la_web_son_acciones_del_catalogo_y_cubren_b1() -> None:
    web = set(_codigos("auditoria.ts", "ACCIONES_DE_AUDITORIA"))
    assert web <= {a.value for a in AccionAuditoria}
    assert B1 <= web


@pytest.mark.criterio("RF-PLAT-101.CA2")
def test_entidades_del_filtro_de_auditoria() -> None:
    assert set(_codigos("auditoria.ts", "ENTIDADES_DE_AUDITORIA")) == {"empresa", "sucursal", "invitacion", "membresia", "usuario"}


def test_pantallas_sin_reglas_de_rol_fuera_de_la_matriz() -> None:
    """T17-13: los roles se nombran con ROL (formato.ts); los permisos salen de puede() de lib/permisos.ts."""
    archivos = [p for carpeta in (PANTALLAS, RAIZ_REPO / "apps/web/src/componentes/configuracion") for p in carpeta.rglob("*.ts*")]
    sospechosos = [
        str(p.relative_to(RAIZ_REPO))
        for p in archivos
        if p.name not in {"formato.ts"} and ".test" not in p.name and not p.name.startswith("utiles_")
        and re.search(r"""["'](administrador|comprador|encargado_sucursal)["']""", p.read_text(encoding="utf-8"))
    ]
    assert sospechosos == []
```

```python
# apps/api/pruebas/bd/test_avisos_de_prueba.py  (herramienta local de las pruebas de Playwright; usa la base desechable)
@pytest.mark.bd
def test_aviso_de_prueba_llega_a_la_bandeja_del_usuario(base_desechable) -> None:
    empresa = crear_empresa_c6(base_desechable)
    correo = "ana.t17@abasto.test"
    crear_usuario(base_desechable, correo)
    with psycopg.connect(base_desechable.admin) as c:
        aviso_id = insertar_aviso(c, correo, "Ferretería Prueba Uno SpA", "invitacion.aceptada", "Beto aceptó tu invitación", "invitacion", None)
        assert c.execute("SELECT texto, leida_en, empresa_id FROM abasto.notificacion WHERE id = %s", (aviso_id,)).fetchone() == ("Beto aceptó tu invitación", None, empresa.id)

@pytest.mark.bd
def test_fijar_membresia_limites_y_vencer_reautenticacion(base_desechable) -> None:
    empresa = crear_empresa_c6(base_desechable)
    correo = "beto.t17@abasto.test"
    crear_usuario(base_desechable, correo)
    with psycopg.connect(base_desechable.admin) as c:
        fijar_membresia(c, correo, "Ferretería Prueba Uno SpA", "comprador", "desactivada")
        assert c.execute("SELECT rol, estado FROM abasto.membresia WHERE empresa_id = %s AND usuario_id = (SELECT id FROM abasto.usuario WHERE correo = %s)", (empresa.id, correo)).fetchone() == ("comprador", "desactivada")
        fijar_limites(c, "Ferretería Prueba Uno SpA", 3, 3)
        assert c.execute("SELECT limites_propios FROM abasto.plan_asignado WHERE empresa_id = %s AND hasta IS NULL", (empresa.id,)).fetchone()[0] == {"limite_sucursales": 3, "limite_usuarios": 3}
        assert vencer_reautenticacion(c, correo) == 0   # sin sesiones, ninguna fila
```

```ts
// pruebas_e2e/pruebas/b1_configuracion.spec.ts   (chromium, firefox y webkit)
import { expect, test, type Page } from "@playwright/test";
import { avisosDePrueba, contrasenaDePrueba, entrar, registrarYCrearEmpresa, sufijoUnico } from "./ayudas/equipo";

const UNO = "Ferretería Prueba Uno SpA";
async function nuevoAdministrador(page: Page, empresa = UNO) {
  const s = sufijoUnico(); const datos = { nombre: "Ana Prueba", correo: `ana.${s}@abasto.test`, contrasena: contrasenaDePrueba(), empresa: `${empresa} ${s}` };
  await registrarYCrearEmpresa(page, datos);
  return datos;
}

test("RF-PLAT-011.CA1 · RF-PLAT-011.CA3 · RF-PLAT-011.CA6 · /configuracion/empresa guarda los datos y rechaza un RUT con mal dígito", async ({ page }) => {
  await nuevoAdministrador(page);
  await page.goto("/configuracion/empresa");
  await expect(page.getByText("Moneda: pesos chilenos (CLP), sin IVA. Zona horaria: America/Santiago. Idioma: español de Chile.")).toBeVisible();
  await page.getByLabel("RUT").fill("76.123.456-K");
  await page.getByLabel("Rubro").selectOption("ferreteria");
  await page.getByRole("button", { name: "Guardar cambios" }).click();
  await expect(page.getByText("El RUT no es válido. Revisa el dígito verificador.")).toBeVisible();
  await page.getByLabel("RUT").fill("76.000.006-k");
  await page.getByRole("button", { name: "Guardar cambios" }).click();
  await expect(page.getByText("Guardamos los datos de la empresa.")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("RUT")).toHaveValue("76000006-K");
});

test("RF-PLAT-020.CA1 · RF-PLAT-020.CA4 · RF-PLAT-020.CA5 · RF-PLAT-063.CA2 · /configuracion/sucursales: 1 de 1, botón deshabilitado, crear, cambiar código, desactivar, reactivar y eliminar", async ({ page }) => {
  const a = await nuevoAdministrador(page);
  await page.goto("/configuracion/sucursales");
  await expect(page.getByText("Sucursales activas: 1 de 1")).toBeVisible();
  await expect(page.getByRole("button", { name: "Agregar sucursal" })).toBeDisabled();
  await expect(page.getByText("Llegaste al límite de tu plan Gratis: 1 sucursal. Con el plan Pago puedes tener más.")).toBeVisible();
  await page.getByRole("link", { name: "Quiero el plan Pago" }).click();
  await expect(page).toHaveURL(/\/configuracion\/plan$/);
  await expect(page.getByText(/Muy pronto podrás pedir el plan Pago desde aquí\. Mientras tanto, escríbenos a .+@.+\./)).toBeVisible();
  avisosDePrueba(["limites", "--empresa", a.empresa, "--limite-sucursales", "3", "--limite-usuarios", "3"]);
  await page.goto("/configuracion/sucursales");
  await page.getByRole("button", { name: "Agregar sucursal" }).click();
  await page.getByLabel("Código").fill("CENTRO"); await page.getByLabel("Nombre").fill("Sucursal Centro");
  await page.getByLabel("Región").selectOption("CL-RM");
  await page.getByRole("button", { name: "Crear sucursal" }).click();
  const fila = page.getByRole("row", { name: /CENTRO/ });
  await expect(fila).toContainText("Sucursal Centro");
  await fila.getByRole("button", { name: "Editar" }).click();
  await page.getByLabel("Código").fill("CENTRO2");
  await page.getByRole("button", { name: "Guardar cambios" }).click();
  await expect(page.getByText("Desde ahora tus archivos tienen que usar el código nuevo para esta sucursal. Lo que ya cargaste se mantiene.")).toBeVisible();
  await page.getByRole("button", { name: "Confirmar cambio" }).click();
  await expect(page.getByRole("row", { name: /CENTRO2/ })).toBeVisible();
  await page.getByRole("row", { name: /CENTRO2/ }).getByRole("button", { name: "Desactivar" }).click();
  await page.getByRole("button", { name: "Sí, desactivar" }).click();
  await expect(page.getByRole("row", { name: /CENTRO2/ })).toContainText("Desactivada");
  await page.getByRole("row", { name: /CENTRO2/ }).getByRole("button", { name: "Reactivar" }).click();
  await expect(page.getByRole("row", { name: /CENTRO2/ })).toContainText("Activa");
  await page.getByRole("row", { name: /CENTRO2/ }).getByRole("button", { name: "Eliminar" }).click();
  await page.getByRole("button", { name: "Sí, eliminar" }).click();
  await expect(page.getByRole("row", { name: /CENTRO2/ })).toHaveCount(0);
});

test("RF-PLAT-032.CA1 · RF-PLAT-030.CA6 · RF-PLAT-063.CA2 · /configuracion/usuarios: invitar, límite de 2 usuarios de Gratis, reenviar y revocar", async ({ page }) => {
  const a = await nuevoAdministrador(page);
  const s = sufijoUnico();
  await page.goto("/configuracion/usuarios");
  await expect(page.getByText("Usuarios: 1 de 2")).toBeVisible();
  await page.getByLabel("Correo").fill(`beto.${s}@abasto.test`); await page.getByLabel("Rol").selectOption("comprador");
  await page.getByRole("button", { name: "Invitar" }).click();
  const invitacion = page.getByRole("row", { name: new RegExp(`beto\\.${s}@abasto\\.test`) });
  await expect(invitacion).toContainText("Comprador"); await expect(invitacion).toContainText(`Invitó: ${a.nombre}`);
  await expect(invitacion.getByRole("button", { name: "Reenviar" })).toBeVisible();
  await expect(page.getByText("Usuarios: 2 de 2")).toBeVisible();
  await page.getByLabel("Correo").fill(`carla.${s}@abasto.test`); await page.getByLabel("Rol").selectOption("encargado_sucursal");
  await page.getByLabel("Sucursal principal").check();
  await page.getByRole("button", { name: "Invitar" }).click();
  await expect(page.getByText("Llegaste al límite de tu plan Gratis: 2 usuarios. Con el plan Pago puedes tener más.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Quiero el plan Pago" })).toBeVisible();
  await invitacion.getByRole("button", { name: "Reenviar" }).click();
  await expect(page.getByText(`Reenviamos la invitación a beto.${s}@abasto.test.`)).toBeVisible();
  await invitacion.getByRole("button", { name: "Revocar" }).click();
  await expect(page.getByText("Usuarios: 1 de 2")).toBeVisible();
  await expect(invitacion).toHaveCount(0);
});

test("T17 · dar el rol Administrador con la reautenticación vencida pide la contraseña en un diálogo y repite la invitación", async ({ page }) => {
  const a = await nuevoAdministrador(page);
  avisosDePrueba(["limites", "--empresa", a.empresa, "--limite-sucursales", "1", "--limite-usuarios", "3"]);
  avisosDePrueba(["vencer-reautenticacion", "--correo", a.correo]);
  const s = sufijoUnico();
  await page.goto("/configuracion/usuarios");
  await page.getByLabel("Correo").fill(`dario.${s}@abasto.test`); await page.getByLabel("Rol").selectOption("administrador");
  await page.getByRole("button", { name: "Invitar" }).click();
  const dialogo = page.getByRole("dialog", { name: "Confirma que eres tú" });
  await expect(dialogo).toBeVisible();
  await dialogo.getByLabel("Tu contraseña").fill("no-es-la-contrasena");
  await dialogo.getByRole("button", { name: "Confirmar y continuar" }).click();
  await expect(dialogo.getByText("La contraseña no es correcta.")).toBeVisible();
  await expect(page.getByRole("row", { name: new RegExp(`dario\\.${s}`) })).toHaveCount(0);
  await dialogo.getByLabel("Tu contraseña").fill(a.contrasena);
  await dialogo.getByRole("button", { name: "Confirmar y continuar" }).click();
  await expect(page.getByRole("row", { name: new RegExp(`dario\\.${s}@abasto\\.test`) })).toContainText("Administrador");
});

test("RF-PLAT-101.CA1 · RF-PLAT-101.CA2 · RF-PLAT-101.CA4 · /auditoria muestra lo hecho, lo más nuevo primero, y filtra por entidad", async ({ page }) => {
  const a = await nuevoAdministrador(page);
  avisosDePrueba(["limites", "--empresa", a.empresa, "--limite-sucursales", "3", "--limite-usuarios", "3"]);
  await page.goto("/configuracion/sucursales");
  await page.getByRole("button", { name: "Agregar sucursal" }).click();
  await page.getByLabel("Código").fill("NORTE"); await page.getByLabel("Nombre").fill("Sucursal Norte");
  await page.getByRole("button", { name: "Crear sucursal" }).click();
  await expect(page.getByRole("row", { name: /NORTE/ })).toBeVisible();
  await page.goto("/auditoria");
  const filas = page.locator("tbody tr");
  await expect(filas.first()).toContainText(`${a.nombre} (Administrador)`);
  await expect(filas.first()).toContainText("Sucursal «Sucursal Norte»");
  await expect(filas.first()).toContainText("Código: — → NORTE");
  await expect(filas.last()).toContainText(`Empresa «${a.empresa}»`);
  await page.getByLabel("Sobre qué").selectOption("empresa");
  await page.getByRole("button", { name: "Filtrar" }).click();
  await expect(page).toHaveURL(/entidad=empresa/);
  await expect(page.locator("tbody tr")).toHaveCount(1);
  await expect(page.getByText("Sucursal «Sucursal Norte»")).toHaveCount(0);
});

test("RF-PLAT-110.CA1 · RF-PLAT-110.CA2 · RF-PLAT-110.CA3 · RF-PLAT-110.CA4 · RF-PLAT-110.CA5 · RF-PLAT-012.CA5 · /avisos: bandeja, solo no leídos, abrir con cambio de empresa, acceso perdido y marcar todo", async ({ page, browser }) => {
  const a = await nuevoAdministrador(page, UNO);
  const otro = await browser.newPage();
  const b = await nuevoAdministrador(otro, "Ferretería Prueba Dos SpA");
  await otro.close();
  avisosDePrueba(["membresia", "--correo", a.correo, "--empresa", b.empresa, "--rol", "comprador", "--estado", "desactivada"]);
  avisosDePrueba(["aviso", "--correo", a.correo, "--empresa", a.empresa, "--evento", "invitacion.aceptada", "--texto", "Beto aceptó tu invitación", "--entidad", "invitacion"]);
  avisosDePrueba(["aviso", "--correo", a.correo, "--empresa", b.empresa, "--evento", "empresa.limite_alcanzado", "--texto", "Tu empresa llegó al límite de usuarios", "--entidad", "sucursal"]);
  await page.goto("/avisos");
  await expect(page.getByTestId("contador-avisos")).toHaveText("2");
  const items = page.locator("li[data-aviso]");
  await expect(items).toHaveCount(2);
  await expect(items.filter({ hasText: b.empresa })).toBeVisible();
  await items.filter({ hasText: b.empresa }).getByRole("button").click();
  await expect(page.getByRole("alert")).toHaveText("Ya no tienes acceso a este elemento.");
  await items.filter({ hasText: "Beto aceptó" }).getByRole("button").click();
  await expect(page).toHaveURL(/\/configuracion\/usuarios$/);
  await page.goto("/avisos?no_leidas=true");
  await expect(page.locator("li[data-aviso]")).toHaveCount(1);
  avisosDePrueba(["membresia", "--correo", a.correo, "--empresa", b.empresa, "--rol", "comprador", "--estado", "activa"]);
  await page.locator("li[data-aviso]").getByRole("button").click();
  await expect(page).toHaveURL(/\/configuracion\/sucursales$/);
  await expect(page.getByTestId("empresa-activa")).toHaveText(b.empresa);
  avisosDePrueba(["aviso", "--correo", a.correo, "--empresa", b.empresa, "--evento", "invitacion.aceptada", "--texto", "Otro aviso", "--entidad", "invitacion"]);
  await page.goto("/avisos");
  await page.getByRole("button", { name: "Marcar todo como leído" }).click();
  await expect(page.getByText("Marcaste 1 aviso como leído.")).toBeVisible();
  await expect(page.getByTestId("contador-avisos")).toHaveCount(0);
});

test("RF-PLAT-111.CA2 · /perfil/avisos: casillas 'También por correo' y avisos obligatorios bloqueados", async ({ page }) => {
  await nuevoAdministrador(page);
  await page.goto("/perfil/avisos");
  const suspension = page.getByRole("group", { name: "Suspendieron la cuenta de tu empresa" });
  await expect(suspension.getByRole("checkbox")).toBeDisabled(); await expect(suspension.getByRole("checkbox")).toBeChecked();
  await expect(suspension.getByText("Este aviso siempre llega por correo.")).toBeVisible();
  const rechazada = page.getByRole("group", { name: "Se rechazó una carga de archivos" }).getByLabel("También por correo");
  await expect(rechazada).toBeChecked();
  await rechazada.uncheck();
  await page.getByRole("button", { name: "Guardar preferencias" }).click();
  await expect(page.getByText("Guardamos tus preferencias.")).toBeVisible();
  await page.reload();
  await expect(page.getByRole("group", { name: "Se rechazó una carga de archivos" }).getByLabel("También por correo")).not.toBeChecked();
});

for (const ancho of [1280, 360]) {
  test(`T17 · sin desplazamiento horizontal a ${ancho} px en las seis pantallas`, async ({ page }) => {
    await nuevoAdministrador(page);
    await page.setViewportSize({ width: ancho, height: 800 });
    for (const ruta of ["/configuracion/empresa", "/configuracion/sucursales", "/configuracion/usuarios", "/auditoria", "/avisos", "/perfil/avisos"]) {
      await page.goto(ruta);
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth), ruta).toBe(true);
    }
  });
}
```

- [ ] **Step 2: Ver que fallan**

Run: `npm run prueba -w apps/web; uv run pytest apps/api/pruebas/calidad/test_pantallas_web.py apps/api/pruebas/bd/test_avisos_de_prueba.py -v`
Expected: Vitest `Failed to resolve import "./limites"` (y los demás módulos de `lib/pantallas`) y `Type Errors` por `../lib/pantallas/tipos`; pytest `FileNotFoundError: .../lib/pantallas/avisos_etiquetas.ts` y `ModuleNotFoundError: No module named 'infra.seeds.avisos_de_prueba'`. Playwright se ve fallar en el Step 5 con la web armada.

- [ ] **Step 3: Implementar la lógica pura de `lib/pantallas`**

- `llamada.ts` y `rutas_api.ts`: los tipos de Interfaces y `RUTAS_API` (`/api/v1/sucursales/${id}`, etc.). `aErrorApi` lee el cuerpo `{error: {codigo, mensaje, detalle, campos, traza_id}}` y, si el cuerpo no es ese (corte de red, HTML de un proxy), devuelve `{estado, codigo: "SERVICIO_NO_DISPONIBLE", mensaje: "El servicio no está disponible en este momento. Vuelve a intentarlo en unos segundos."}`.
- `formato.ts`: `formatearInstante` y `formatearFecha` con `Intl.DateTimeFormat("es-CL", {timeZone: "America/Santiago", hourCycle: "h23", …}).formatToParts` armados a mano como `dd-MM-yyyy HH:mm` (el formato de `Intl` para es-CL cambia entre versiones de ICU); `instanteDeSantiago` valida con `Date.UTC` que la fecha exista (rechaza `2026-02-30`), calcula el desfase de mediodía con `timeZoneName: "longOffset"` y devuelve `fecha + "T00:00:00" | "T23:59:59" + desfase`; `formatearCantidad` con `String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ".")` (no `Intl`: es-CL no agrupa los números de cuatro cifras). `ROL` es `{administrador: "administrador", comprador: "comprador", encargado_sucursal: "encargado_sucursal"} as const`.
- `guardia.ts`, `limites.ts`: `mensajeDeLimite` elige por `puede("usuarios.gestionar", rol)` (Administrador) y `plan`; el recurso sale de una tabla `{limite_sucursales: ["sucursal", "sucursales"], limite_usuarios: ["usuario", "usuarios"], limite_productos: ["producto", "productos"]}`; en los textos 2 y 3 va "`<límite> <recurso>`" con el singular solo si el límite es 1, y en el 4 va "límite de `<recurso en plural>`".
- `errores.ts`: `estadoDeFallo` por `codigo`: `RUT_INVALIDO` → `campos.rut`; `CONFLICTO_UNICIDAD` → `campos.codigo` si `detalle.restriccion` contiene "codigo", `campos.nombre` si contiene "nombre", y el mensaje general si no; `LIMITE_PLAN_EXCEDIDO` → `mensajeDeLimite({clave: detalle.clave, limite: detalle.limite, …contexto})`; `REVISION_DESACTUALIZADA` → texto de la prueba y `revisionActual = detalle.revision_actual`; `IDEMPOTENCIA_EN_CURSO` → su texto; `VALIDACION` → `campos` por `campo` (el último segmento del nombre, `cuerpo.nombre` → `nombre`); `REAUTENTICACION_REQUERIDA` no pasa por aquí (lo trata `ejecutarOperacion`); el resto → `error.mensaje`. Toda salida lleva `clave: contexto.claveNueva()`.
- `ejecutar.ts`: `ejecutarOperacion` agrega `claveIdempotencia = op.clave` si `op.conClave`, llama, y: éxito → `estadoDeExito(op.mensajeOk, deps.claveNueva())`; 403 `REAUTENTICACION_REQUERIDA` con `guardarPendiente` presente → guarda `op` (sin la clave), consulta `metodosDeEntrada()` y devuelve `reautenticar` = `"contrasena"` si la cuenta tiene contraseña y, si no, `"google"`; el resto → `estadoDeFallo`. `ejecutarConfirmarContrasena` lee la operación guardada, llama a `reautenticar(contrasena)`: si falla devuelve `mensaje` "La contraseña no es correcta." (o "Demasiados intentos. Espera unos minutos." para `demasiados_intentos`) con `reautenticar: "contrasena"` y deja la operación guardada; si pasa, la repite con `claveNueva()` y la borra. `ejecutarConfirmarConGoogle` devuelve `iniciarGoogle("/configuracion/usuarios?reanudar=1")`. `ejecutarReanudar` repite y borra lo guardado, o devuelve `null` si no hay nada; `cargarPendiente` solo dice si hay algo guardado y `ejecutarCancelarPendiente` lo borra (T17-5).
- `pendiente.ts`: `sellarPendiente` deriva la clave con `hkdfSync("sha256", secreto, "", "abasto_pendiente/v1", 32)`, usa un `iv` de 12 bytes de `randomBytes`, `createCipheriv("aes-256-gcm", ...)` con `setAAD(Buffer.from(sid))` y `maxAge = vigenciaMinutos * 60`; `abrirPendiente` envuelve el descifrado en `try` y devuelve `null` ante cualquier error, `v !== 1`, `sid` distinto o `vence <= ahora`.
- `empresa.ts`, `sucursales.ts`, `usuarios.ts`, `auditoria.ts`, `avisos.ts`, `contador.ts`, `preferencias.ts`: cada cargador empieza por `puede(accion, sesion.empresa_activa.rol)` (en `cargarSucursales` el mensaje de límite y `agregarDeshabilitado` solo se calculan si `puedeGestionar`) y, si no, devuelve `{permitido: false, mensaje: mensajeSinPermiso(accion)}` sin llamar a la API; cada ejecutor lee los campos del `FormData` (recorta, pasa el vacío a `null`, convierte las casillas a booleano), arma la `OperacionPendiente` y llama a `ejecutarOperacion`. Los mensajes de éxito son los de las pruebas ("Creamos la sucursal {nombre}.", "Enviamos la invitación a {correo}.", "Cambiamos el rol de {nombre} a {rol}.", etc.). `ejecutarEditarSucursal` rechaza sin llamar a la API si `necesitaConfirmarCodigo(codigo_original, codigo)` y falta `confirmar_codigo=si`. `destinoDeAviso` mapea `empresa` → `/configuracion/empresa` (`empresa.ver`), `sucursal` → `/configuracion/sucursales` (`sucursales.ver`), `invitacion` y `membresia` → `/configuracion/usuarios` (`usuarios.ver`); una entidad conocida sin permiso → `sin_acceso`; las demás entidades y `null` → `sin_destino`. `iniciarRefresco` usa `setInterval` (inyectable con `temporizadores`) y no deja dos lecturas en vuelo. `avisos_etiquetas.ts` trae los 42 rótulos:

```ts
export const ETIQUETAS_DE_EVENTO: Readonly<Record<string, string>> = {
  "carga.aceptada": "Se aceptó una carga de archivos", "carga.rechazada": "Se rechazó una carga de archivos", "carga.en_cuarentena": "Una carga quedó en cuarentena",
  "carga.inicial_completa": "Se completó la carga inicial", "datos.antiguos": "Hay datos desactualizados", "carga.esperando_mapeo": "Una carga espera que confirmes las columnas",
  "conector.correo_rechazado": "Se rechazó un correo recibido por el conector", "corrida.exitosa": "Se calcularon las sugerencias de compra", "corrida.fallida": "Falló el cálculo de las sugerencias",
  "oc.por_aprobar": "Una orden de compra espera tu aprobación", "oc.aprobada": "Se aprobó una orden de compra", "oc.rechazada": "Se rechazó una orden de compra",
  "oc.atrasada": "Una orden de compra está atrasada", "oc.envio_fallido": "No pudimos enviar una orden de compra", "oc.correo_pausado": "Se pausó el envío de órdenes de compra por correo",
  "oc.recepcion_registrada": "Se registró una recepción", "traslado.enviado": "Te enviaron un traslado", "traslado.con_diferencia": "Un traslado llegó con diferencias",
  "traslado.atrasado": "Un traslado está atrasado", "linea_base.lista_para_congelar": "La línea base está lista para congelar", "propuesta.creada": "Hay una propuesta de Abastin por resolver",
  "proveedor.plazo_mayor": "Un proveedor demora más de lo habitual", "ia.tope_cercano": "Te acercas al tope mensual de Abastin", "ia.tope_alcanzado": "Llegaste al tope mensual de Abastin",
  "empresa.creada": "Se creó una empresa nueva", "empresa.sin_carga": "Una empresa lleva días sin cargar datos", "empresa.limite_alcanzado": "Tu empresa llegó al límite de su plan",
  "empresa.plan_cambiado": "Cambió el plan de tu empresa", "empresa.suspendida": "Suspendieron la cuenta de tu empresa", "empresa.reactivada": "Reactivaron la cuenta de tu empresa",
  "empresa.borrado_programado": "Se programó el borrado de tu empresa", "empresa.borrado_cancelado": "Se canceló el borrado de tu empresa", "empresa.borrado_fallido": "Falló el borrado de una empresa",
  "invitacion.aceptada": "Aceptaron una invitación que enviaste", "solicitud_plan.creada": "Llegó una solicitud del plan Pago", "solicitud_plan.actualizada": "Cambió el estado de una solicitud del plan Pago",
  "acceso_soporte.solicitado": "Pidieron acceso de soporte a tu empresa", "acceso_soporte.autorizado": "Se autorizó un acceso de soporte", "acceso_soporte.terminado": "Terminó un acceso de soporte",
  "usuario.2fa_restablecida": "Restablecieron la verificación en dos pasos de una cuenta", "usuario.cambio_correo_pedido": "Pidieron cambiar el correo de una cuenta", "usuario.correo_cambiado": "Cambió el correo de una cuenta",
};
```

`auditoria.ts` declara `ACCIONES_DE_AUDITORIA` con las 18 acciones de B1 (`{ codigo: "empresa.creada", rotulo: "Empresa creada" }`, `empresa.datos_actualizados` "Datos de la empresa actualizados", `sucursal.creada` "Sucursal creada", `sucursal.actualizada` "Sucursal actualizada", `sucursal.desactivada` "Sucursal desactivada", `sucursal.reactivada` "Sucursal reactivada", `sucursal.eliminada` "Sucursal eliminada", `invitacion.creada` "Invitación creada", `invitacion.reenviada` "Invitación reenviada", `invitacion.revocada` "Invitación revocada", `invitacion.aceptada` "Invitación aceptada", `membresia.rol_cambiado` "Rol cambiado", `membresia.sucursales_cambiadas` "Sucursales cambiadas", `membresia.desactivada` "Membresía desactivada", `membresia.reactivada` "Membresía reactivada", `usuario.nombre_cambiado` "Nombre cambiado", `usuario.terminos_aceptados` "Términos aceptados", `usuario.eliminado` "Cuenta eliminada") y `ENTIDADES_DE_AUDITORIA` (`empresa` "Empresa", `sucursal` "Sucursal", `invitacion` "Invitación", `membresia` "Membresía", `usuario` "Usuario"); cada una con el formato `{ codigo: "…", rotulo: "…" }` que lee la prueba de `calidad`. `cambiosDe` ignora `id` y usa los rótulos de campo `nombre` "Nombre", `nombre_fantasia` "Nombre de fantasía", `codigo` "Código", `rol` "Rol", `activa` "Activa", `vende_al_publico` "Vende al público", `region_codigo` "Región", `estado` "Estado", `correo` "Correo" (el resto, el nombre del campo); los valores `true` y `false` salen "Sí" y "No", `null` "—" y los roles con `etiquetaDeRol`.
- `servidor.ts` (`import "server-only"`): `llamarApiReal` envuelve la función de `lib/api.ts` (Step 0), arma la URL con `consulta`, `If-Match: "<n>"`, `Idempotency-Key`, `Content-Type: application/json`, convierte la respuesta con `aErrorApi` o `{ok: true, datos, etag}` (el `ETag` sin comillas, 204 sin cuerpo → `datos: null`); `dependenciasReales()` arma `{llamar, claveNueva: crypto.randomUUID, sesion: await leerSesion(llamarApiReal), correoContacto: CLAVES_AUTH.correo_contacto_plataforma, …pendientes}`. `pendiente.servidor.ts` implementa `guardarPendiente`, `leerPendiente` y `borrarPendiente` con `cookies()` de `next/headers`, `sellarPendiente` y `abrirPendiente` (con `process.env.BETTER_AUTH_SECRET`, el `sesionId` de `sesionActual()` de la Tarea 14 y `CLAVES_AUTH.reautenticacion_vigencia_minutos`; T17-5), `metodosDeEntrada` con `auth.api.listUserAccounts` (`providerId === "credential"` → contraseña, `"google"` → Google), `reautenticar` con la acción de la Tarea 14 y `iniciarGoogle` con `auth.api.signInSocial({body: {provider: "google", callbackURL}})`.
- `tipos.ts`: los siete tipos de vista de T17-3.

- [ ] **Step 4: Implementar componentes, páginas y herramientas de prueba**

- Componentes (`componentes/configuracion/`), todos presentacionales, con `Boton`, `Campo`, `Formulario`, `Aviso`, `Dialogo` y `Tabla` de la Tarea 15 y `useActionState` de React 19: `FormularioEmpresa` (con `soloLectura`, lista de definición sin `<form>` ni botón), `PantallaSucursales` (tabla con el orden de columnas de la prueba, `button[data-agregar]` deshabilitado con `agregarDeshabilitado`, el mensaje de límite en `Aviso` y el enlace "Quiero el plan Pago" a `RUTA_PLAN_PAGO`; edición en fila con `form[data-editar]` y `FormularioSucursal`; el `onSubmit` cliente llama a `necesitaConfirmarCodigo` y, si es verdadero, hace `preventDefault()` y abre el `Dialogo` con `ADVERTENCIA_CAMBIO_DE_CODIGO` y los botones "Confirmar cambio" (`data-confirmar-codigo`, que pone `confirmar_codigo=si` y reenvía) y "Cancelar"; confirmaciones "Sí, desactivar" y "Sí, eliminar"), `PantallaUsuarios` (dos tablas con `data-membresias` y `data-invitaciones`, `form[data-invitar]` con `rol` y, solo para Encargado, una casilla `sucursal_ids` por sucursal activa; "Eres tú" en la fila propia; el botón "Reactivar" para una membresía desactivada; estado del correo con `estadoDelCorreo`; `DialogoReautenticar` abierto cuando `estado.reautenticar` no es nulo; si la clave de `YA_ES_MIEMBRO` coincide con `membresiaDesactivadaDe`, ofrece "Reactivar"), `DialogoReautenticar` (`<dialog>` con título "Confirma que eres tú"; para `"contrasena"`, campo "Tu contraseña" con `autocomplete="current-password"` y botón "Confirmar y continuar"; para `"google"`, el texto "Tu cuenta entra con Google. Vuelve a entrar con Google para confirmar." y el botón `data-google` "Volver a entrar con Google"), `TablaAuditoria` (encabezados "Fecha y hora", "Quién", "Qué hizo", "Sobre qué", "Cambios"; `FiltrosAuditoria` como `form[data-filtros]` por GET con `desde`, `hasta`, `persona`, `actor`, `accion`, `entidad` y botón "Filtrar"; opciones de `actor`: "Todos", "Una persona", "Equipo de Abasto (soporte)", "Abasto (automático)", "Abastin" con valores `""`, `usuario`, `super_admin`, `sistema`, `abastin`; `a[data-acceso-soporte]` en las filas con acceso; `[data-filtro-soporte]` con "Solo lo hecho con un acceso de soporte" y "Quitar"; `a[data-mas]` con "Ver más" al `siguienteCursor`; vacío: "No hay movimientos con esos filtros."), `ListaAvisos` (`li[data-aviso]` con `data-no-leido`, texto "No leído" visible solo para lectores de pantalla, un botón por aviso que envía `abrir`, `input[name=no_leidas]` "Solo no leídos" que envía el formulario GET al cambiar, `button[data-marcar-todo]`, `[role=alert]` para `mensaje`, vacío "No tienes avisos." o "No tienes avisos sin leer."), `FormularioPreferencias` (un `fieldset` por evento con `legend` = rótulo; el obligatorio con la casilla marcada, deshabilitada y el texto "Este aviso siempre llega por correo."; el resto con `input[name=evento]` oculto y `input[name="por_correo:<evento>"]` "También por correo"; botón "Guardar preferencias") y `PaginaPlanPago`.
- Páginas (Server Components, sin lógica): cada `page.tsx` arma `llamarApiReal`, lee la sesión, llama a su cargador y dibuja el componente o el `Aviso` de permiso; `acciones.ts` de cada carpeta exporta una acción por ejecutor con `"use server"`, que llama a `dependenciasReales()` y al ejecutor y, en `configuracion/usuarios/acciones.ts`, además `reanudar` (la envía el botón "Confirmar" del aviso de operación pendiente, siempre por POST; abrir `?reanudar=1` solo llama a `cargarPendiente`), `cancelarPendiente` (el botón "Cancelar" del aviso y el del diálogo) y `confirmarConGoogle` (que hace `redirect` a la URL que devuelve el ejecutor). `avisos/page.tsx` pasa `abrir` como acción que lee `aviso_id`, `empresa_id` y `entidad` de campos ocultos del aviso, ejecuta `ejecutarAbrirAviso` y, según `tipo`, hace `redirect(ruta)`, redirige a `/avisos?acceso=0` (la página muestra el mensaje) o vuelve a `/avisos`. `avisos/contador/route.ts` responde `{cantidad, hay_mas}` con `contarNoLeidos`. `Campana.tsx` llama a `iniciarRefresco(leerContador, aplicar, CLAVES_AUTH.avisos_refresco_segundos)` y pinta `textoDelContador` en `data-testid="contador-avisos"` solo si no es vacío.
- `infra/seeds/avisos_de_prueba.py`: `argparse` con los cuatro subcomandos, conexión `psycopg.connect(os.environ["BD_ADMIN_URL"])` (rechaza ejecutarse si `ABASTO_AMBIENTE` no es `local` ni `ci`), cada subcomando en una transacción; `insertar_aviso` resuelve el usuario por correo y la empresa por `nombre_fantasia`, y escribe `notificacion` con `requiere_correo = false` y `entidad_id` aleatorio si no se da; `fijar_membresia` hace `INSERT … ON CONFLICT (empresa_id, usuario_id) DO UPDATE SET rol, estado` (con `desactivada_en` coherente con el `CHECK`), y para `encargado_sucursal` agrega la sucursal principal; `fijar_limites` hace `UPDATE abasto.plan_asignado SET limites_propios = %s WHERE empresa_id = … AND hasta IS NULL`; `vencer_reautenticacion` hace `UPDATE better_auth.session SET reautenticado_en = now() - interval '11 minutes' WHERE user_id = …` y devuelve las filas tocadas.
- `pruebas_e2e/pruebas/ayudas/equipo.ts`: las funciones de Interfaces. `ETIQUETAS_CUENTA` copia, del código y de las pruebas de la Tarea 16, los nombres accesibles del registro, la entrada y la creación de empresa (el Step 0 los verifica); `registrarYCrearEmpresa` registra, lee el correo de verificación con `leerCorreo(correo, "verificacion_correo")`, abre el primer enlace, entra y crea la empresa; `avisosDePrueba` usa `execFileSync("uv", ["run", "--env-file", ".env", "python", "-m", "infra.seeds.avisos_de_prueba", ...argumentos], {cwd: raíz, encoding: "utf8"})`.
- `pruebas_e2e/playwright.config.ts`: si hace falta, `ABASTO_BUZON_DIR` apunta a una carpeta de la corrida (`test-results/buzon`) y la reciben los dos servidores.

Después: `npm run tipos:api -w apps/web` (sin cambios si las Tareas 11 a 13 dejaron el contrato al día) y, si el Step 0 corrigió algún nombre, se actualiza `rutas_api.ts` y `tipos.ts` antes de seguir.

- [ ] **Step 5: Ver que pasan**

Run:
```bash
npm run prueba -w apps/web && npm run lint -w apps/web && npm run tipos -w apps/web && npm run build -w apps/web
uv run pytest apps/api/pruebas/calidad/test_pantallas_web.py apps/api/pruebas/bd/test_avisos_de_prueba.py -v
PLAYWRIGHT_BROWSERS_PATH="$HOME/.cache/ms-playwright" ABASTO_AMBIENTE=ci ABASTO_VERSION=$(git rev-parse HEAD) ABASTO_BUZON_DIR="$PWD/pruebas_e2e/test-results/buzon" API_URL=http://127.0.0.1:8000 npx --no-install playwright test -c pruebas_e2e pruebas/b1_configuracion.spec.ts --project=chromium
```
Expected: Vitest con `Type Errors: no errors` y estas pruebas nuevas en verde: `limites` 4, `formato` 3, `guardia` 1, `errores` 6, `ejecutar` 9, `pendiente` 2, `empresa` 5 y `empresa.dom` 3, `sucursales` 8 y `sucursales.dom` 3, `usuarios` 10 y `usuarios.dom` 6, `auditoria` 6 y `auditoria.dom` 2, `avisos` 9 y `avisos.dom` 3, `preferencias` 2 y `preferencias.dom` 2, y la de tipos `esquema.pantallas` 1 (en total 85, además de las de B0 y de las Tareas 8 a 16); ESLint y `tsc` sin errores y `✓ Compiled successfully`; pytest `6 passed` (4 de `calidad`, 2 de `bd`); Playwright `9 passed` (7 recorridos y 2 anchos) en Chromium. La corrida en los tres navegadores es la de `verificar_local` del Step 6.

- [ ] **Step 6: Verificación completa**

Run: `uv run python -m infra.ci.verificar_local`
Expected: todo en verde, incluidas la regla de permisos (ninguna pantalla compara un rol con un literal), la del contrato al día (esta tarea no cambia `openapi.json`), `npm run prueba`, `lint` y `tipos` de la web, y Playwright en Chromium, Firefox y WebKit (`27 passed`: 9 por navegador). La demo completa de B1 (dos pymes, invitaciones aceptadas, rol Administrador con contraseña, aislamiento y Google) es de la Tarea 18; aquí basta que cada pantalla funcione sola.

- [ ] **Step 7: Commit**

```bash
git add apps/web/src/lib/pantallas apps/web/src/app apps/web/src/componentes apps/web/src/api/esquema.pantallas.test-d.ts apps/web/src/lib/claves_auth.generado.ts apps/api/pruebas/calidad/test_pantallas_web.py apps/api/pruebas/bd/test_avisos_de_prueba.py infra/seeds/avisos_de_prueba.py pruebas_e2e
git commit -m "feat(web): pantallas de empresa, sucursales, equipo, auditoría y avisos"
```
