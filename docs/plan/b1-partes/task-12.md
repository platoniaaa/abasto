### Task 12: Invitaciones y membresías

**Revisión de Alembic (D43):** sí: `buscar_invitacion_con_datos_de_la_pagina` (T12-1). En la cadena, después de la 10 y antes de la 11; `down_revision` = la cabeza que da `uv run alembic -c apps/api/alembic.ini heads` justo antes de unir; si cambió al rebasar, se vuelve a apuntar `down_revision` (D43).

Cumple 01 RF-PLAT-030.CA1 (la reautenticación de D15 en lugar del código 2FA, C3), CA2, CA3, CA4, CA5, CA6 y CA7 (salvo la excepción del alta asistida, RF-ADM-004, que es de B2); RF-PLAT-031.CA1 (la parte de la API: los datos de la página de la invitación; la pantalla con "Crear cuenta", "Entrar" y "Continuar con Google" la dibuja la Tarea 16), CA2, CA3 (la parte de la API: membresía, sucursales, auditoría, aviso y `usuario.ultima_empresa_id`; activar la organización en Better Auth lo hace la web en la Tarea 16), CA5, CA6 y CA7; RF-PLAT-032.CA1 (la parte de la API: la lista con sus datos; la pantalla es de la Tarea 17), CA2, CA3, CA4 (el vencimiento lógico; el cambio de estado por la tarea diaria está en los diferidos, B3) y CA5 (salvo la excepción del alta asistida, B2); RF-PLAT-033.CA1 (sin "si tiene 2FA", C3), CA2, CA3, CA4 y CA5; RF-PLAT-034.CA1, CA2, CA3, CA4 (sin la parte de la 2FA, C3), CA5 y CA6; RF-ADM-001.CA4; RNF-PLAT-002.CA2; 06 RF-SEG-012.CA1 (dar o quitar el rol Administrador, al invitar, al cambiar el rol y al reactivar; y la baja de la cuenta, cuya ruta hizo la Tarea 10); RF-SEG-033.CA3; 07 RF-API-008.CA4. Aporta, sin cerrarlo, a 01 RF-PLAT-031.CA8: `POST /api/v1/invitaciones/consultar` entrega el correo invitado solo con un token vigente y aceptar no crea ninguna empresa; dar el correo por verificado en Better Auth y no ofrecer `/crear-empresa` lo hace la web (Tarea 16, decisión T12-11).

**Files:**
- Create: `apps/api/src/abasto_api/equipo/__init__.py`, `apps/api/src/abasto_api/equipo/reautenticacion.py`, `apps/api/src/abasto_api/equipo/sucursales.py`, `apps/api/src/abasto_api/equipo/invitaciones.py`, `apps/api/src/abasto_api/equipo/membresias.py`, `apps/api/src/abasto_api/equipo/cola.py`, `apps/api/src/abasto_api/equipo/mensajes.py`, `apps/api/src/abasto_api/esquemas/equipo.py`, `apps/api/src/abasto_api/rutas/invitaciones.py`, `apps/api/src/abasto_api/rutas/membresias.py`; la revisión de Alembic `apps/api/migraciones/versions/<AAAAMMDD_HHMM>_<id>_buscar_invitacion_con_datos_de_la_pagina.py` (generada con `uv run alembic revision`, al final de la cadena)
- Modify: `apps/api/src/abasto_api/aplicacion.py` (incluye los dos enrutadores); `apps/api/src/abasto_api/planes.py` (`contar_membresias_con_bloqueo`); `apps/api/src/abasto_api/errores/catalogo.py` (`MENSAJE_POR_DEFECTO` de `ULTIMO_ADMINISTRADOR` y `ENCARGADO_SIN_SUCURSAL`); `apps/api/pruebas/cuentas/conftest.py` (la fixture `cuentas` expone `config` y arranca la API con `TRABAJADOR_EN_PROCESO=false`); `apps/api/openapi.json` y `apps/web/src/api/esquema.d.ts` (regenerados); `apps/web/src/api/esquema.test-d.ts`; `docs/requerimientos/01-plataforma-y-planes.md` (textos de reautenticación de RF-PLAT-030.CA1, RF-PLAT-033.CA2 y RF-PLAT-034.CA4, "si tiene 2FA" de RF-PLAT-033.CA1, la celda de §3.5 y el mensaje de RF-PLAT-031.CA5, citando C3, D15 y las decisiones de esta tarea); `docs/requerimientos/07-modelo-de-datos-y-api.md` (fila de `app.buscar_invitacion` en §3.3.4, fila `limite_usuarios` de la tabla de RF-API-007 y filas de membresías e invitaciones de RF-API-008, con las dos rutas nuevas)
- Test: `apps/api/pruebas/cuentas/utiles_equipo.py`, `apps/api/pruebas/cuentas/test_invitaciones.py`, `apps/api/pruebas/cuentas/test_aceptar_invitacion.py`, `apps/api/pruebas/cuentas/test_membresias.py`, `apps/api/pruebas/cuentas/test_reautenticacion_equipo.py`, `apps/api/pruebas/cuentas/test_carreras_equipo.py`, `apps/api/pruebas/calidad/test_equipo.py`, `apps/web/src/api/esquema.test-d.ts`

**Decisiones del plan de esta tarea** (el controlador las copia a "Desviaciones y decisiones del plan" del encabezado al unir las partes):

- T12-1. Decisión del plan: esta tarea agrega una revisión de Alembic en la cadena de revisiones (Global Constraints, "Migraciones", D43) que redefine `app.buscar_invitacion(p_token_hash text)` para devolver, además de `invitacion_id`, `empresa_id`, `correo` y `rol`, las columnas `empresa_nombre`, `invitada_por_nombre` y `vence_en`, con el mismo filtro (`estado = 'pendiente' AND vence_en > now()`), dueño `abasto_puerta`, `search_path` vacío y `EXECUTE` solo a `abasto_api`; y suma la ruta pública `POST /api/v1/invitaciones/consultar` (token en el cuerpo, sin `Idempotency-Key` porque no escribe), que abre una `sesion_de_empresa` con un contexto anónimo (rol `usuario`, sin empresa ni usuario, `actor_tipo` = `sistema`) y solo llama a esa función. Se corrigen la fila de §3.3.4 y RF-API-008 de 07. Aprueba 07. — por qué: RF-PLAT-031.CA1 pide mostrar empresa, rol, quién invitó y vencimiento a quien aún no tiene cuenta, y 07 RF-BD-004.CA7 no deja cambiar a contexto `sistema` fuera del registro, la aceptación y el alta asistida; el token va en el cuerpo y no en la URL de la API para que no quede en ningún registro. — costo si me equivoco: una revisión que deshacer y la página de la Tarea 16 sin datos.
- T12-2. Decisión del plan: `INVITACION_NO_VIGENTE` dice "Esta invitación ya no sirve. Pídele a un Administrador de la empresa que te invite de nuevo." sin el nombre de la empresa, y se corrige el texto de 01 RF-PLAT-031.CA5. — por qué: `app.buscar_invitacion` devuelve 0 filas sin distinguir si el hash existe en otro estado (07 RF-BD-007.CA3), así que la API no sabe de qué empresa era. — costo si me equivoco: cambiar un texto.
- T12-3. Decisión del plan: la reautenticación (403 `REAUTENTICACION_REQUERIDA`, D15) se exige al invitar con rol `administrador`, al cambiar el rol hacia o desde `administrador` y al reactivar una membresía de rol `administrador`; no al desactivar a un Administrador, al reenviar ni al revocar. Como depende del cuerpo y del rol actual de la membresía, se evalúa dentro del servicio, con las filas ya bloqueadas, después de la existencia (404), los encabezados (428) y el cuerpo (422), y antes de la revisión (412) y de los 409. La ruta solo calcula `Reautenticacion(vigente, en)` con la regla de la Tarea 10 y se la pasa al servicio; la fila de auditoría de esas acciones lleva `detalle.reautenticado_en`. — por qué: RF-SEG-012.CA1 nombra "dar o quitar el rol Administrador"; desactivar no da ni quita el rol, y evaluarlo con las filas bloqueadas evita que un cambio de rol concurrente lo salte. — costo si me equivoco: sumar la exigencia a desactivar (una línea y su prueba).
- T12-4. Decisión del plan: invitar a un correo con membresía `desactivada` responde 409 `YA_ES_MIEMBRO` con `detalle = {"membresia_id", "estado": "desactivada"}` y "<correo> ya es parte de <empresa>, pero su acceso está desactivado. Puedes reactivarlo en la lista de usuarios."; con membresía `activa`, el mismo código con `estado = "activa"` y el texto de RF-PLAT-030.CA3. La web ofrece "Reactivar" con `detalle` (Tarea 17). — por qué: CA3 pide ofrecer "Reactivar" en vez de invitar y el catálogo no tiene otro código. — costo si me equivoco: un texto.
- T12-5. Decisión del plan: las sucursales de una invitación o de un cambio de membresía se validan así: rol `encargado_sucursal` sin ninguna sucursal activa y no eliminada de la empresa entre las pedidas → 422 `ENCARGADO_SIN_SUCURSAL` (una sucursal de otra empresa no se ve por RLS y cuenta como no elegida, sin revelar que existe); con alguna activa y otra que no lo es, o con sucursales para un rol que no es Encargado → 422 `VALIDACION` con `VALOR_NO_PERMITIDO` en `sucursal_ids`. — por qué: CA5 de RF-PLAT-030 y RF-PLAT-033 hablan de "ninguna sucursal activa"; mezclar en silencio guardaría algo distinto de lo pedido. — costo si me equivoco: cambiar el código de un caso de 422.
- T12-6. Decisión del plan: el vencimiento lógico (RF-PLAT-032.CA4) es la expresión `ESTADO_EFECTIVO` (`vencida` si `estado = 'pendiente'` y `vence_en <= clock_timestamp()`), que usan la lista, el filtro `estado`, `GET /api/v1/invitaciones/{id}`, revocar y reenviar; el conteo de C6 ya la usa (Tarea 9). Invitar de nuevo a un correo con una pendiente vencida la pasa a `vencida` en la misma transacción (el único parcial de `invitacion` lo exige). Reenviar una pendiente vencida verifica cupo y renueva la misma fila; reenviar una fila ya `vencida` en la base (lo que hará la tarea diaria de B3) crea una invitación nueva con el mismo correo, rol y sucursales y responde 201 con su `Location`, porque 00 §6.8 no tiene `vencida → pendiente`. Revocar una vencida responde 409 `TRANSICION_NO_PERMITIDA`. — por qué: CA4 manda tratarla como vencida desde ese instante, y la máquina de estados de 00 no se toca. — costo si me equivoco: si B3 prefiere reabrir la fila, una transición nueva en `transicion_permitida` y 00 §6.8.
- T12-7. Decisión del plan: la API encola `correo.enviar(tipo='invitacion', referencia_id, empresa_id)` después de confirmar la transacción (D25: la fila nace con un `token_hash` provisional aleatorio y el trabajador pone el definitivo). Reenviar y revocar ponen otro `token_hash` provisional en la misma transacción, con lo que el enlace anterior deja de servir en ese instante; reenviar además deja `correo_enviado_en` y `correo_error` nulos y encola con `encolar_correo(cola, tipo="invitacion", ...)` de la Tarea 7, sin cancelar nada: si ya hay un trabajo de la misma `queueing_lock` (`correo:invitacion:<id>`) esperando (un reintento programado de un envío fallido), `encolar_correo` devuelve `False` y ese mismo trabajo, al correr, genera el token nuevo y manda el correo (el token lo crea el trabajador, D25 y T7-c, y `correo_enviado_en` nulo hace que no se omita). La API nunca cancela trabajos: la revisión `encolado_api` de la Tarea 7 solo le da `SELECT` e `INSERT` sobre las tablas de Procrastinate y `EXECUTE` de `procrastinate_defer_jobs_v1` (T7-f). Si encolar falla después de confirmar, la respuesta igual es la de éxito: la invitación queda con `correo_estado = "pendiente"` y el Administrador puede reenviarla. — por qué: Procrastinate usa su propia conexión y no entra en la transacción de la ruta, y cancelar exigiría `EXECUTE` de `procrastinate_cancel_job_v1` para `abasto_api`, que T7-f no da (corrección de la revisión del plan). — costo si me equivoco: si había un reintento en espera, el correo del reenvío sale cuando ese reintento corre (a lo más la espera que le tocaba, hasta 240 min por 06 RF-ARQ-010.CA4), no al instante; ninguna fila mal escrita. Si eso no basta, se agrega una revisión con `EXECUTE` de `procrastinate_cancel_job_v1` para `abasto_api`, su fila en `matriz_grants.csv` y la aprobación del dueño de 06.
- T12-8. Decisión del plan: al aceptar, una empresa `suspendida` o `por_eliminar` responde 403 `EMPRESA_SUSPENDIDA` o `EMPRESA_POR_ELIMINAR` con `detalle.estado`, y las membresías activas en el límite responden 409 `LIMITE_PLAN_EXCEDIDO` con `detalle = {"clave": "limite_usuarios", "limite", "uso"}` (uso = membresías activas, sin contar la propia invitación), ambos con "Por ahora no puedes unirte a <empresa>. Habla con quien te invitó."; un Encargado sin sucursales activas responde 409 `INVITACION_NO_VIGENTE` con `detalle.motivo = "sucursales_inactivas"` y el texto de RF-PLAT-031.CA7. En los tres casos la invitación sigue `pendiente`. El conteo bloquea la fila vigente de `plan_asignado` con la función nueva `planes.contar_membresias_con_bloqueo`, y la tabla de RF-API-007 de 07 suma `POST /api/v1/invitaciones/aceptar` a la fila `limite_usuarios`. Aprueba 07. — por qué: CA6 y CA7 no dan código; los elegidos son los del catálogo que dicen lo mismo, y la aceptación convierte una pendiente que ya contaba, así que `verificar_cupo` (que suma `n`) daría un rechazo falso. — costo si me equivoco: cambiar dos códigos.
- T12-9. Decisión del plan: el super-admin que acepta una invitación recibe 403 `SIN_PERMISO` con el texto de RF-ADM-001.CA4, antes de buscar la invitación; el que pide una ruta de equipo de una empresa sin acceso de soporte recibe 403 `SIN_PERMISO` (RF-PLAT-030.CA7). Si `contexto_de_empresa` de la Tarea 8 le responde otro código antes, esta tarea lo cambia a `SIN_PERMISO` para el super-admin sin acceso de soporte vigente. — por qué: CA7 y RF-ADM-001.CA4 piden ese código, y 07 RF-BD-004.CA4 ya prohíbe que el super-admin tenga contexto de empresa con un rol de empresa. — costo si me equivoco: un código en la Tarea 8.
- T12-10. Decisión del plan: toda operación que puede dejar a la empresa sin Administrador (quitar el rol, desactivar) bloquea primero con `SELECT id FROM abasto.membresia WHERE rol = 'administrador' AND estado = 'activa' ORDER BY id FOR UPDATE` todas las membresías de Administrador activas de la empresa, después la fila objetivo, y cuenta los otros Administradores activos con lo bloqueado. El disparador diferido `app.exigir_administrador` queda de respaldo y su error al confirmar se traduce a 409 `ULTIMO_ADMINISTRADOR`. — por qué: con `READ COMMITTED`, la segunda transacción relee las filas al obtener el bloqueo y ya ve al otro desactivado; bloquear en el mismo orden (por `id`) evita el abrazo mortal que darían dos desactivaciones cruzadas si cada una bloqueara antes su fila objetivo. — costo si me equivoco: dos desactivaciones a la vez esperan una a la otra unos milisegundos; ninguna regla se rompe.
- T12-11. Decisión del plan: 01 RF-PLAT-031.CA8 (dar el correo por verificado al aceptar y no crear empresa propia) se cierra en la Tarea 16, que con la respuesta de `POST /api/v1/invitaciones/consultar` marca `emailVerified` en Better Auth al crear la cuenta desde el enlace y no ofrece `/crear-empresa`; esta tarea solo aporta la consulta y que aceptar no crea empresa. Además, la excepción del alta asistida de RF-PLAT-030.CA7 y RF-PLAT-032.CA5 (RF-ADM-004.CA5) pasa a la tabla "Diferidos con motivo" con bloque B2. El controlador agrega RF-PLAT-031.CA8 a los requisitos de la Tarea 16 y la fila de diferidos al unir las partes. — por qué: la API no puede escribir en `better_auth` sin una función de puerta, y con `requireEmailVerification` la persona no tiene sesión para aceptar antes de que su correo esté verificado; el alta asistida es de B2. — costo si me equivoco: si no se mueve, la prueba `test_cada_criterio_de_b1_tiene_prueba_o_diferido` de la Tarea 18 falla y lo recuerda.
- T12-12. Decisión del plan: `tasa_invitaciones_por_dia` (por empresa, con el limitador en memoria de la Tarea 8) se consume solo cuando una creación o un reenvío ya pasó todos los controles, justo antes de escribir; un 4xx anterior no gasta cupo y revocar no lo devuelve (06 RF-SEG-017). — por qué: un Administrador que se equivoca en el formulario no debe perder invitaciones del día. — costo si me equivoco: mover una línea.
- T12-13. Decisión del plan: la auditoría de las invitaciones no guarda el correo invitado (`despues` = `rol`, `sucursal_ids`, `estado` y `vence_en`); el correo está en la fila de `invitacion`, que la retención anonimiza a los 30 días (06 RF-SEG-031). — por qué: la auditoría dura 24 meses y no debe conservar un correo que la tabla dueña ya borró. — costo si me equivoco: agregar el campo.
- T12-14. Decisión del plan: se agrega `GET /api/v1/invitaciones/{id}` (A), para que el 201 de crear y de reenviar tenga `Location` (07 RF-API-001.CA5); `POST /api/v1/invitaciones/aceptar` responde 201 con `Location: /api/v1/sesion` y fija `usuario.ultima_empresa_id`. Se cambia o se lee el rol y las sucursales de una membresía `desactivada` (para preparar su reactivación), sin reautenticación salvo hacia o desde `administrador`. — por qué: la persona que acepta no puede leer `/api/v1/membresias`, y reactivar un Encargado cuyas sucursales se desactivaron exige corregirlas antes (decisión de `activar`). — costo si me equivoco: una ruta de lectura de más.
- T12-15. Decisión del plan: además de los tres CA que nombra D15, se corrigen en 01 la celda "con código 2FA" de la fila "Invitar, reenviar, revocar…" de §3.5 y "si tiene 2FA" de RF-PLAT-033.CA1 ("desde B10, C3"). — por qué: la matriz de permisos de la Tarea 8 se compara con §3.5 y la lista de membresías no trae ese dato en B1. — costo si me equivoco: ninguno.

**Interfaces:**
- Consumes:
  - Tarea 2: `ContextoC7`, `sesion_de_empresa(motor, contexto)` y `cambiar_contexto_a_sistema(sesion, empresa_id)` (conserva `usuario_id`, `actor_tipo` y `solicitud_id`; con el parámetro `actor_tipo` que pudo agregarle la Tarea 10).
  - Tarea 3: las tablas y modelos SQLAlchemy de `sucursal`, `membresia`, `membresia_sucursal` e `invitacion` (con el único parcial `(empresa_id, correo) WHERE estado = 'pendiente'`, el CHECK de `sucursal_ids` del Encargado y sus disparadores), `app.exigir_administrador` diferido y `validar_transicion` en `membresia` e `invitacion` (filas de `transiciones.csv`: `invitacion` `_nueva → pendiente`, `pendiente → aceptada | revocada | vencida`; `membresia` `_nueva → activa`, `activa ↔ desactivada`).
  - Tarea 4: `registrar_auditoria(sesion, accion, entidad, entidad_id, antes, despues, detalle)` y `acciones.Accion` (por valor: `"invitacion.creada"`, `"invitacion.reenviada"`, `"invitacion.revocada"`, `"invitacion.aceptada"`, `"membresia.rol_cambiado"`, `"membresia.sucursales_cambiadas"`, `"membresia.desactivada"`, `"membresia.reactivada"`).
  - Tarea 5: `app.buscar_invitacion(p_token_hash text)` (su cuerpo de `main` se copia en la revisión) y `app.espejo_miembro` (membresía activa → `better_auth.member`; desactivada → se borra).
  - Tarea 7: `encolar_correo(cola, *, tipo, referencia_id, empresa_id, disparado_por=None, revision=None) -> bool` de `abasto_api/trabajos/encolado.py` (la única forma en que esta tarea encola); la tarea de Procrastinate `correo.enviar(tipo, referencia_id, empresa_id)` con `queueing_lock` `correo:{tipo}:{referencia_id}`, que para `tipo = "invitacion"` genera el token, envía con el asunto "<nombre de quien invitó> te invitó a <empresa> en Abasto como <Administrador | Comprador | Encargado de sucursal>" y el enlace `<ABASTO_WEB_URL>/invitacion/<token>`, guarda `token_hash` y `correo_enviado_en`, y en un intento fallido escribe `invitacion.correo_error`; la aplicación de Procrastinate que la API abre en `app.state.cola` y el registro de tareas que usa el trabajador; `BuzonArchivos` (con su `enviar`), el formateador de fechas de las plantillas (aquí `plantillas.fecha_para_correo(instante) -> str`) y `emitir_evento(sesion, evento, contenido)`, que para `invitacion.aceptada` avisa a "Quien invitó" leyendo `contenido["invitada_por"]` y solo si tiene membresía activa (01 §7.2, RF-PLAT-113). Si en `main` algún nombre difiere, se usa el de `main` sin cambiar estas interfaces; si `emitir_evento` no resuelve "Quien invitó", esta tarea agrega esa regla a su traductor.
  - Tarea 8: `contexto_de_usuario`, `contexto_de_empresa` y el `ContextoSolicitud` de `request.state.contexto_solicitud` (`usuario_id`, `auth_user_id`, `reauth_en`, `es_super_admin` y `contexto.empresa_id`; no tiene atributos `emp` ni `sa`); `exigir_permiso` y `permisos.Accion` de las filas "Ver usuarios e invitaciones" y "Invitar, reenviar, revocar; cambiar rol o sucursales; desactivar o reactivar membresías" de 01 §3.5 (`Accion.USUARIOS_VER` y `Accion.USUARIOS_GESTIONAR` de la lista cerrada de la Tarea 8); `ErrorAbasto(CodigoError.REAUTENTICACION_REQUERIDA)` con el mensaje por defecto que dejó la Tarea 8; el limitador de tasa de `autenticacion/tasa.py` (`LimitadorTasa.consumir(limite, sujeto)`, que lanza 429 `DEMASIADAS_SOLICITUDES` con `Retry-After`, en `request.app.state.limitador`, y `exigir_tasa(clave)`, que solo existe como dependencia de ruta; la 8 no ofrece `consumir_tasa(solicitud, clave, empresa_id)`: la ruta lee `claves = await request.app.state.claves_solicitud.vigentes(request.app.state.motores.api)` y llama a `request.app.state.limitador.consumir(claves.limite(clave), str(empresa_id))`, el mismo sujeto `empresa` de `SUJETO_POR_CLAVE`), y `ClavesSolicitud` de `claves.py` con `reautenticacion_vigencia_minutos` (la recarga de claves es `request.app.state.claves_solicitud.vigentes(...)`; `ClavesPlataforma` no la trae); `verificar_reautenticacion` y `detalle_reautenticacion` de `autenticacion/reautenticacion.py`.
  - Tarea 9: `ClaveLimite.LIMITE_USUARIOS`, `verificar_cupo(sesion, clave, n)`, `limite(sesion, clave)` y el bloqueo de la fila vigente de `plan_asignado` que usa por dentro; `con_idempotencia`, `exigir_if_match`, `comprobar_revision`, `actualizar_con_revision`, `ModeloEditable`, `RespuestaEditable` y `etag_de`; `llamadas_a_verificar_cupo(raiz)` de `infra/ci/importaciones.py`.
  - Tarea 10: la fixture `cuentas` y `Persona` de `apps/api/pruebas/cuentas/conftest.py` (`persona`, `empresa`, `miembro`, `sucursal`, `sucursal_principal`, `cabeceras(persona, empresa_id=None, *, reautenticado_hace=timedelta(minutes=1), con_clave=True)`, `valor`, `fila`, `filas`, `ejecutar`, `auditoria`, `correos`, `contexto`, `motor_api`, `cliente` y `cliente_sin_relanzar`); `reautenticacion_vigente(reauth_en, claves, ahora)` de `cuentas/sesion.py`; `GET /api/v1/sesion` (con `empresa_activa.uso.limite_usuarios`) y `POST /api/v1/usuarios/yo/eliminar`; la traducción del error del disparador diferido de `app.exigir_administrador` a 409 `ULTIMO_ADMINISTRADOR` de `cuentas/baja.py` (si es privada, se mueve a `equipo/membresias.py` como `traducir_ultimo_administrador(error) -> ErrorAbasto | None` y la baja la importa de ahí).
  - B0: `ModeloEntrada`, `ModeloSalida`, `Instante`, `EspecificacionLista`, `leer_parametros`, `aplicar`, `consulta_total`, `filas_de_la_pagina`, `armar_pagina`, `RespuestaLista`, `ErrorAbasto`, `CampoInvalido`, `CodigoCampo`, `CodigoError`, `MENSAJE_POR_DEFECTO`, `crear_app_procrastinate`, `ejecutar_trabajador(app, concurrencia, esperar)`, `fabrica_de_bucle`, `eventos_sentry`, `criterio_de(ruta, id_, ca)` de `utiles_especificacion.py`, `RAIZ_REPO` y `RUTAS_CAPITULOS` de `infra/rutas.py`, `generar_contrato` y `npm run tipos:api -w apps/web`.
- Produces:
  - `esquemas/equipo.py`:
    - `Rol = Literal["administrador", "comprador", "encargado_sucursal"]`.
    - `CorreoInvitado = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]` (254 es el largo máximo de una dirección de RFC 5321, no una clave de 00 §8; el dominio `abasto.correo` exige minúsculas).
    - `class CrearInvitacion(ModeloEntrada)`: `correo: CorreoInvitado`, `rol: Rol`, `sucursal_ids: list[UUID] = []`.
    - `class TokenInvitacion(ModeloEntrada)`: `token: Annotated[str, StringConstraints(min_length=1, pattern=r"^[A-Za-z0-9_-]+$")]`.
    - `class PersonaBreve(ModeloSalida)`: `id: UUID`, `nombre: str | None`.
    - `class InvitacionSalida(ModeloEditable)`: `id: UUID`, `correo: str`, `rol: Rol`, `sucursal_ids: list[UUID]`, `estado: Literal["pendiente", "aceptada", "vencida", "revocada"]` (el efectivo), `vence_en: Instante`, `invitada_por: PersonaBreve | None`, `correo_estado: Literal["pendiente", "enviado", "fallido"]` (`enviado` si `correo_enviado_en` no es nulo; `fallido` si no y `correo_error` no es nulo; si no, `pendiente`), `correo_enviado_en: Instante | None`, `aceptada_en: Instante | None`, `revocada_en: Instante | None`, `creado_en: Instante`. Sin `token_hash` ni `correo_error` (RF-API-008.CA6).
    - `class InvitacionPublica(ModeloSalida)`: `correo: str`, `rol: Rol`, `empresa_nombre: str`, `invitada_por_nombre: str | None`, `vence_en: Instante`.
    - `class UsuarioDeMembresia(ModeloSalida)`: `id: UUID`, `nombre: str | None`, `correo: str`, `ultimo_acceso_en: Instante | None` (sin `tiene_2fa`, C3).
    - `class MembresiaSalida(ModeloEditable)`: `id: UUID`, `usuario: UsuarioDeMembresia`, `rol: Rol`, `estado: Literal["activa", "desactivada"]`, `sucursal_ids: list[UUID]` (las de `membresia_sucursal` no eliminadas, por `sucursal.codigo`), `desactivada_en: Instante | None`, `creado_en: Instante`.
    - `class CambiarMembresia(ModeloEntrada)`: `rol: Rol | None = None`, `sucursal_ids: list[UUID] | None = None`; sin ninguno de los dos → 422 `VALIDACION` con `REQUERIDO` en `rol` y en `sucursal_ids`.
    - `class InvitacionAceptada(ModeloSalida)`: `membresia: MembresiaSalida`, `empresa_id: UUID`.
  - `equipo/reautenticacion.py`: `@dataclass(frozen=True) class Reautenticacion`: `vigente: bool`, `en: datetime | None`; `@classmethod de(cls, identidad: ContextoSolicitud, claves: ClavesSolicitud, ahora: datetime) -> Reautenticacion` (`vigente = reautenticacion_vigente(identidad, claves, ahora)` de la Tarea 10 y `en = identidad.reauth_en`); `def exigir(self) -> None` → 403 `REAUTENTICACION_REQUERIDA`; `def detalle(self) -> dict[str, str]` → `detalle_reautenticacion(self.en)` de la Tarea 8 (America/Santiago, con segundos; nunca `en.isoformat()`, que sale en UTC y contradice 06 RF-SEG-012.CA3; `en` no es `None` cuando se audita).
  - `equipo/sucursales.py`: `async def validar_sucursales(sesion: AsyncSession, rol: str, pedidas: Sequence[UUID]) -> list[UUID]` (decisión T12-5; devuelve las activas ordenadas por `codigo`) y `async def sucursales_activas(sesion: AsyncSession, ids: Sequence[UUID]) -> list[UUID]` (`SELECT id FROM abasto.sucursal WHERE id = ANY(:ids) AND activa AND eliminado_en IS NULL ORDER BY codigo`, que la RLS filtra a la empresa).
  - `equipo/mensajes.py` (los textos que llevan datos; los fijos van en `MENSAJE_POR_DEFECTO`):
    - `YA_ES_MIEMBRO_ACTIVA = "{correo} ya es parte de {empresa}."`, `YA_ES_MIEMBRO_DESACTIVADA = "{correo} ya es parte de {empresa}, pero su acceso está desactivado. Puedes reactivarlo en la lista de usuarios."`.
    - `INVITACION_PENDIENTE = "Ya hay una invitación pendiente para {correo}. Puedes reenviarla."`.
    - `INVITACION_NO_VIGENTE = "Esta invitación ya no sirve. Pídele a un Administrador de la empresa que te invite de nuevo."`.
    - `CORREO_NO_COINCIDE = "Esta invitación es para {correo}. Entra con ese correo."`.
    - `EMPRESA_NO_DISPONIBLE = "Por ahora no puedes unirte a {empresa}. Habla con quien te invitó."`.
    - `SUCURSALES_INACTIVAS = "Las sucursales de tu invitación ya no están activas. Pide una invitación nueva."`.
    - `SUPER_ADMIN_SIN_MEMBRESIAS = "Esta cuenta administra la plataforma. Usa otro correo para entrar a una empresa."`.
    - `PROPIO_ROL = "No puedes cambiar tu propio rol. Pídeselo a otro Administrador."`, `DESACTIVARSE = "No puedes desactivarte a ti mismo. Pídeselo a otro Administrador."`.
    - `CUENTA_ELIMINADA = "Esta persona eliminó su cuenta, así que no se puede reactivar."`.
    - `TRANSICION = "Esta invitación ya está {estado}."` (invitaciones) y `"Esta membresía ya está {estado}."` (membresías), con `detalle = {"estado_actual", "accion"}` como la ruta de prueba de la Tarea 9.
  - `errores/catalogo.py`: `MENSAJE_POR_DEFECTO[ULTIMO_ADMINISTRADOR] = "Tu empresa necesita al menos un Administrador activo."` y `MENSAJE_POR_DEFECTO[ENCARGADO_SIN_SUCURSAL] = "Elige al menos una sucursal para este Encargado."` (la baja de la Tarea 10 sigue pasando su propio texto).
  - `planes.py`: `@dataclass(frozen=True) class CupoMembresias`: `limite: int`, `activas: int`; `async def contar_membresias_con_bloqueo(sesion: AsyncSession) -> CupoMembresias` (bloquea la fila vigente de `plan_asignado` como `verificar_cupo` y cuenta solo las membresías `activa`; `UsoNoDisponible` en los mismos casos).
  - `equipo/invitaciones.py`:
    - `def hash_de_token(token: str) -> str` (SHA-256 hexadecimal del texto UTF-8) y `def token_hash_provisional() -> str` (`secrets.token_hex(32)`).
    - `ESTADO_EFECTIVO: ColumnElement[str]` (decisión T12-6).
    - `ESPECIFICACION_INVITACIONES = EspecificacionLista(campos_orden={"creado_en", "vence_en"}, orden_defecto="-creado_en", filtros={"estado": ESTADO_EFECTIVO, "rol": invitacion.rol}, rangos={}, campos_q=[invitacion.correo], columna_id=invitacion.id)`.
    - `async def leer_invitacion(sesion, invitacion_id: UUID) -> InvitacionSalida` (404 `NO_ENCONTRADO`).
    - `async def crear_invitacion(sesion, datos: CrearInvitacion, reautenticacion: Reautenticacion, consumir_tasa: Callable[[], None]) -> UUID`.
    - `async def reenviar_invitacion(sesion, invitacion_id: UUID, revision: int, consumir_tasa: Callable[[], None]) -> tuple[UUID, bool]` (id y si es una fila nueva).
    - `async def revocar_invitacion(sesion, invitacion_id: UUID, revision: int) -> None`.
    - `async def consultar_invitacion(sesion, token: str) -> InvitacionPublica` (409 `INVITACION_NO_VIGENTE` sin fila).
    - `async def aceptar_invitacion(sesion, token: str, correo_de_la_sesion: str, es_super_admin: bool) -> InvitacionAceptada`; las piezas que la prueba de carrera reemplaza son `_insertar_invitacion(sesion, valores) -> UUID` (en un `SAVEPOINT`, traduce el 23505 del único parcial a 409 `INVITACION_PENDIENTE_EXISTE`) y `verificar_cupo` importado en el módulo.
  - `equipo/membresias.py`:
    - `ESPECIFICACION_MEMBRESIAS = EspecificacionLista(campos_orden={"creado_en"}, orden_defecto="creado_en", filtros={"rol": membresia.rol, "estado": membresia.estado}, rangos={}, campos_q=[usuario.nombre, usuario.correo], columna_id=membresia.id)`.
    - `async def leer_membresia(sesion, membresia_id: UUID) -> MembresiaSalida` (404).
    - `async def _bloquear_administradores(sesion) -> list[UUID]` (decisión T12-10).
    - `async def cambiar_membresia(sesion, membresia_id: UUID, revision: int, datos: CambiarMembresia, reautenticacion: Reautenticacion) -> MembresiaSalida`.
    - `async def desactivar_membresia(sesion, membresia_id: UUID, revision: int) -> MembresiaSalida`.
    - `async def activar_membresia(sesion, membresia_id: UUID, revision: int, reautenticacion: Reautenticacion) -> MembresiaSalida`.
  - `equipo/cola.py`: `async def encolar_correo_invitacion(cola: procrastinate.App, invitacion_id: UUID, empresa_id: UUID, disparado_por: UUID | None) -> bool` (llama a `encolar_correo(cola, tipo="invitacion", referencia_id=invitacion_id, empresa_id=empresa_id, disparado_por=disparado_por)` de `abasto_api/trabajos/encolado.py`, Tarea 7, y devuelve lo que ella devuelve: `False` si ya hay un trabajo esperando con la misma `queueing_lock`, que es el que enviará; nunca cancela trabajos (T12-7); un fallo se registra con `obtener_registrador("api")` sin el correo, devuelve `False` y no se relanza).
  - Rutas (todas bajo `/api/v1`; las de equipo con `contexto_de_empresa` y `exigir_permiso`; orden de parámetros de la convención de la Tarea 9):
    - `GET /invitaciones` (`USUARIOS_VER`; filtros `estado` y `rol`, `q`) → 200 `RespuestaLista[InvitacionSalida]` con `pagina.total`.
    - `GET /invitaciones/{id}` (`USUARIOS_VER`) → 200 `InvitacionSalida` con `ETag`; 404.
    - `POST /invitaciones` (`USUARIOS_GESTIONAR`; Idem; `CrearInvitacion`) → 201 `InvitacionSalida` con `Location: /api/v1/invitaciones/{id}` y `ETag`; encola el correo después de confirmar.
    - `POST /invitaciones/{id}/reenviar` (`USUARIOS_GESTIONAR`; Idem, Rev) → 200 `InvitacionSalida` (misma fila) o 201 con `Location` (fila nueva, decisión T12-6).
    - `POST /invitaciones/{id}/revocar` (`USUARIOS_GESTIONAR`; Idem, Rev) → 200 `InvitacionSalida`.
    - `POST /invitaciones/consultar` (público; `TokenInvitacion`) → 200 `InvitacionPublica`; 409 `INVITACION_NO_VIGENTE`.
    - `POST /invitaciones/aceptar` (`contexto_de_usuario`; Idem; `TokenInvitacion`) → 201 `InvitacionAceptada` con `Location: /api/v1/sesion`.
    - `GET /membresias` (`USUARIOS_VER`; filtros `rol` y `estado`, `q`) → 200 `RespuestaLista[MembresiaSalida]`.
    - `PATCH /membresias/{id}` (`USUARIOS_GESTIONAR`; Rev; `CambiarMembresia`) → 200 `MembresiaSalida`.
    - `POST /membresias/{id}/desactivar` y `POST /membresias/{id}/activar` (`USUARIOS_GESTIONAR`; Idem, Rev) → 200 `MembresiaSalida`.
    - Ninguna ruta `DELETE` bajo `/membresias` ni `/invitaciones` (RF-PLAT-034.CA5).
  - Ayudantes de las pruebas en `apps/api/pruebas/cuentas/utiles_equipo.py`: `admin_y_empresa(cuentas) -> tuple[Persona, UUID]` (Ana Prueba, `ana@abasto.test`, Administradora de "Ferretería Prueba Uno SpA" en Gratis); `@dataclass(frozen=True) class Invitado`: `admin: Persona`, `empresa_id: UUID`, `persona: Persona`, `id: UUID`, `token: str`, `vence_en: str`; `invitado(cuentas, admin_empresa=None, *, correo="beto@abasto.test", rol="comprador", sucursal_ids=()) -> Invitado` (invita, vacía la cola y lee el token; `persona` es Beto Prueba con ese correo); `invitar(cuentas, admin, empresa_id, correo="beto@abasto.test", rol="comprador", sucursal_ids=(), **opciones)`, `obtener`, `listar_invitaciones(cuentas, admin, empresa_id, **filtros)`, `reenviar(cuentas, admin, empresa_id, invitacion_id, revision=None, **opciones)` y `revocar(...)` (con `revision=None` leen la revisión actual de la base), `consultar(cuentas, token)` (sin `Authorization`), `aceptar(cuentas, persona, token, **opciones)` (cabeceras sin empresa), `listar_membresias`, `cambiar(cuentas, admin, empresa_id, membresia_id, cuerpo, revision=None, **opciones)`, `desactivar` y `activar` (mismo patrón), todas devuelven la `Response`; `error(r) -> tuple[int, str]`; `vaciar_cola(cuentas) -> None` (en un bucle de `fabrica_de_bucle`: abre `crear_app_procrastinate(cuentas.config, ClavesPlataforma.por_defecto())` con las tareas de la Tarea 7, corre `ejecutar_trabajador(app, 1, esperar=False)` y la cierra); `trabajos_de_correo(cuentas) -> list[Row]` (`task_name`, `args`, `queueing_lock`, `status` de `procrastinate.procrastinate_jobs` con `task_name = 'correo.enviar'`, por `id`); `token_de(cuentas, correo) -> str` (del último `.json` de tipo `invitacion` a ese destinatario: lo que sigue a `/invitacion/` en su primer enlace); `texto_del_correo(cuentas, correo_json) -> str` (la parte `text/plain` del `.eml` hermano); `membresia_de(cuentas, empresa_id, persona) -> UUID`; `revision_de(cuentas, tabla, id) -> int`; `con_limite_usuarios(cuentas, empresa_id, n) -> None` (`limites_propios` del plan vigente, C6); `vencer(cuentas, invitacion_id, *, en_la_base=False) -> None` (`vence_en = now() - interval '1 second'` y, con `en_la_base`, `estado = 'vencida'`); `poner_en_estado(cuentas, empresa_id, estado) -> None` (`suspendida`: `motivo_suspension = 'falta_de_pago'`, `suspendida_en = now()`; `por_eliminar`: `estado_antes_de_eliminar = 'activa'`, `eliminacion_pedida_en = now()`, `eliminacion_pedida_por_tipo = 'administrador'`, `eliminacion_programada_en = now() + interval '30 days'`); `uso_de_usuarios(cuentas, persona, empresa_id) -> int` (de `GET /api/v1/sesion`); `fijar_tasa(cuentas, clave, valor) -> None` (inserta la fila vigente de `configuracion_plataforma` con la conexión admin y fuerza la recarga del limitador de la Tarea 8); `buzon_que_falla` (misma firma que `BuzonArchivos.enviar`, lanza `OSError("buzón no disponible")`). Las preparaciones usan la conexión admin solo para preparar y leer; ninguna comprobación de permisos o aislamiento pasa por ella.

- [ ] **Step 0: Comprobar lo que la tarea consume**

Run: `uv run python -m infra.local.levantar` y, en `psql` con `BD_ADMIN_URL` sobre la base migrada a la cabeza: `SELECT pg_get_function_result('app.buscar_invitacion(text)'::regprocedure), pg_get_functiondef('app.buscar_invitacion(text)'::regprocedure) LIKE '%vence_en > now()%';` y `uv run python -c "from abasto_api import planes, idempotencia, revision_fila, permisos; print(hasattr(planes, 'verificar_cupo'))"`
Expected: `TABLE(invitacion_id uuid, empresa_id uuid, correo text, rol text) | t` (con el tipo de `correo` que use `main`) y `True`. Si `buscar_invitacion` ya trae `empresa_nombre`, `invitada_por_nombre` y `vence_en`, la revisión de la decisión T12-1 no se crea y se borra de "Files". Además se lee en `main` cómo la Tarea 7 marca `invitacion.correo_error` en un intento fallido y dónde deja la aplicación de Procrastinate de la API; si no marca `correo_error`, esta tarea lo agrega al trabajo (la columna existe desde la Tarea 3).

- [ ] **Step 1: Escribir las pruebas que fallan**

```python
# apps/api/pruebas/cuentas/test_invitaciones.py
@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA1")
def test_invitar_crea_la_invitacion_pendiente(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    r = invitar(cuentas, ana, a, correo="  Beto@Abasto.TEST ")
    i = r.json()
    assert (r.status_code, r.headers["Location"], r.headers["ETag"]) == (201, f"/api/v1/invitaciones/{i['id']}", '"1"')
    assert {k: i[k] for k in ("correo", "rol", "sucursal_ids", "estado", "correo_estado", "correo_enviado_en", "invitada_por", "revision")} == {
        "correo": "beto@abasto.test", "rol": "comprador", "sucursal_ids": [], "estado": "pendiente", "correo_estado": "pendiente",
        "correo_enviado_en": None, "invitada_por": {"id": str(ana.usuario_id), "nombre": "Ana Prueba"}, "revision": 1}
    assert not {"token", "token_hash", "correo_error"} & set(i)
    creado_en, vence_en, invitada_por = cuentas.fila("SELECT creado_en, vence_en, invitada_por FROM abasto.invitacion WHERE id = %(i)s", i=i["id"])
    assert (vence_en - creado_en, invitada_por) == (timedelta(days=7), ana.usuario_id)
    [fila] = [f for f in cuentas.auditoria(a) if f.accion == "invitacion.creada"]
    assert (fila.actor_tipo, fila.actor_usuario_id, fila.entidad, fila.entidad_id) == ("usuario", ana.usuario_id, "invitacion", UUID(i["id"]))
    assert "beto@abasto.test" not in json.dumps([fila.antes, fila.despues, fila.detalle])

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA2", "RF-SEG-033.CA3")
def test_invitar_encola_correo_enviar_y_el_correo_lleva_el_enlace(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    i = invitar(cuentas, ana, a).json()
    assert [(t.task_name, t.args, t.queueing_lock) for t in trabajos_de_correo(cuentas)] == [
        ("correo.enviar", {"tipo": "invitacion", "referencia_id": i["id"], "empresa_id": str(a)}, f"correo:invitacion:{i['id']}")]
    assert cuentas.correos() == []                                     # nada sale dentro de la solicitud
    vaciar_cola(cuentas)
    [correo] = [c for c in cuentas.correos() if c["tipo"] == "invitacion"]
    assert (correo["destinatario"], correo["asunto"]) == ("beto@abasto.test", "Ana Prueba te invitó a Ferretería Prueba Uno SpA en Abasto como Comprador")
    token = token_de(cuentas, "beto@abasto.test")
    token_hash, enviado_en, vence_en = cuentas.fila("SELECT token_hash, correo_enviado_en, vence_en FROM abasto.invitacion WHERE id = %(i)s", i=i["id"])
    assert token_hash == hashlib.sha256(token.encode()).hexdigest() and enviado_en is not None
    assert plantillas.fecha_para_correo(vence_en) in texto_del_correo(cuentas, correo)
    assert token not in json.dumps([t.args for t in trabajos_de_correo(cuentas)])

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA2")
@pytest.mark.parametrize(("rol", "palabra"), [("administrador", "Administrador"), ("encargado_sucursal", "Encargado de sucursal")])
def test_asunto_segun_el_rol(cuentas, rol: str, palabra: str) -> None:
    ana, a = admin_y_empresa(cuentas)
    sucursales = [cuentas.sucursal_principal(a)] if rol == "encargado_sucursal" else []
    assert invitar(cuentas, ana, a, rol=rol, sucursal_ids=sucursales).status_code == 201
    vaciar_cola(cuentas)
    assert [c["asunto"] for c in cuentas.correos() if c["tipo"] == "invitacion"] == [f"Ana Prueba te invitó a Ferretería Prueba Uno SpA en Abasto como {palabra}"]

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA3")
def test_invitar_a_quien_ya_es_miembro(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba"); cuentas.miembro(a, beto, "comprador")
    m = membresia_de(cuentas, a, beto)
    r = invitar(cuentas, ana, a, correo="Beto@abasto.test")
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"], r.json()["error"]["detalle"]) == (
        409, "YA_ES_MIEMBRO", "beto@abasto.test ya es parte de Ferretería Prueba Uno SpA.", {"membresia_id": str(m), "estado": "activa"})
    cuentas.ejecutar("UPDATE abasto.membresia SET estado = 'desactivada', desactivada_en = now() WHERE id = %(m)s", m=m)
    r = invitar(cuentas, ana, a)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (409, "YA_ES_MIEMBRO", {"membresia_id": str(m), "estado": "desactivada"})
    assert r.json()["error"]["mensaje"] == "beto@abasto.test ya es parte de Ferretería Prueba Uno SpA, pero su acceso está desactivado. Puedes reactivarlo en la lista de usuarios."
    assert cuentas.valor("SELECT count(*) FROM abasto.invitacion") == 0

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA4")
def test_invitacion_pendiente_repetida(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    primera = invitar(cuentas, ana, a).json()
    r = invitar(cuentas, ana, a, correo="BETO@abasto.test")         # uso = 2 = límite: el 409 de estado va antes que el de límite
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"], r.json()["error"]["detalle"]) == (
        409, "INVITACION_PENDIENTE_EXISTE", "Ya hay una invitación pendiente para beto@abasto.test. Puedes reenviarla.", {"invitacion_id": primera["id"]})
    assert cuentas.valor("SELECT count(*) FROM abasto.invitacion") == 1

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-032.CA4")
def test_invitacion_vencida_no_cuenta_y_se_puede_invitar_de_nuevo(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    vieja = invitar(cuentas, ana, a).json()
    assert uso_de_usuarios(cuentas, ana, a) == 2
    vencer(cuentas, vieja["id"])
    assert uso_de_usuarios(cuentas, ana, a) == 1
    assert [(x["id"], x["estado"]) for x in listar_invitaciones(cuentas, ana, a).json()["datos"]] == [(vieja["id"], "vencida")]
    assert listar_invitaciones(cuentas, ana, a, estado="pendiente").json()["datos"] == []
    assert cuentas.valor("SELECT estado FROM abasto.invitacion WHERE id = %(i)s", i=vieja["id"]) == "pendiente"   # sin la tarea diaria (B3)
    r = revocar(cuentas, ana, a, vieja["id"])
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (409, "TRANSICION_NO_PERMITIDA", {"estado_actual": "vencida", "accion": "revocar"})
    nueva = invitar(cuentas, ana, a)
    assert nueva.status_code == 201
    assert cuentas.filas("SELECT id, estado FROM abasto.invitacion ORDER BY creado_en, id") == [(UUID(vieja["id"]), "vencida"), (UUID(nueva.json()["id"]), "pendiente")]

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA5")
@pytest.mark.parametrize("caso", ["ninguna", "inactiva", "de_otra_empresa"])
def test_encargado_sin_sucursal_activa(cuentas, caso: str) -> None:
    ana, a = admin_y_empresa(cuentas)
    if caso == "ninguna":
        pedidas = []
    elif caso == "inactiva":
        s2 = cuentas.sucursal(a, "s2", "Sucursal Dos"); cuentas.ejecutar("UPDATE abasto.sucursal SET activa = false WHERE id = %(s)s", s=s2)
        pedidas = [s2]
    else:
        pedidas = [cuentas.sucursal_principal(cuentas.empresa(cuentas.persona("carla@abasto.test", "Carla Prueba"), "Comercial Prueba SpA"))]
    r = invitar(cuentas, ana, a, rol="encargado_sucursal", sucursal_ids=pedidas)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (422, "ENCARGADO_SIN_SUCURSAL", "Elige al menos una sucursal para este Encargado.")
    assert cuentas.valor("SELECT count(*) FROM abasto.invitacion WHERE empresa_id = %(a)s", a=a) == 0

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA5")
@pytest.mark.parametrize("rol", ["encargado_sucursal", "comprador"])
def test_sucursales_que_no_corresponden(cuentas, rol: str) -> None:
    ana, a = admin_y_empresa(cuentas)
    principal = cuentas.sucursal_principal(a)
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos"); cuentas.ejecutar("UPDATE abasto.sucursal SET activa = false WHERE id = %(s)s", s=s2)
    r = invitar(cuentas, ana, a, rol=rol, sucursal_ids=[principal, s2] if rol == "encargado_sucursal" else [principal])
    assert (r.status_code, r.json()["error"]["codigo"]) == (422, "VALIDACION")
    assert {k: r.json()["error"]["campos"][0][k] for k in ("campo", "codigo")} == {"campo": "sucursal_ids", "codigo": "VALOR_NO_PERMITIDO"}

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA6")
def test_correo_que_no_sale_deja_la_invitacion_pendiente(cuentas, monkeypatch) -> None:
    ana, a = admin_y_empresa(cuentas)
    i = invitar(cuentas, ana, a).json()
    with monkeypatch.context() as parche:
        parche.setattr(BuzonArchivos, "enviar", buzon_que_falla)
        vaciar_cola(cuentas)
    [fila] = listar_invitaciones(cuentas, ana, a).json()["datos"]
    assert (fila["id"], fila["estado"], fila["correo_estado"]) == (i["id"], "pendiente", "fallido")
    assert cuentas.correos() == []
    r = reenviar(cuentas, ana, a, i["id"])
    assert (r.status_code, r.json()["correo_estado"]) == (200, "pendiente")
    vaciar_cola(cuentas)
    assert listar_invitaciones(cuentas, ana, a).json()["datos"][0]["correo_estado"] == "enviado"
    assert [c["destinatario"] for c in cuentas.correos() if c["tipo"] == "invitacion"] == ["beto@abasto.test"]

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA7", "RF-PLAT-032.CA5")
@pytest.mark.parametrize("rol", ["comprador", "encargado_sucursal"])
@pytest.mark.parametrize("accion", ["listar", "invitar", "reenviar", "revocar"])
def test_solo_el_administrador_gestiona_invitaciones(cuentas, rol: str, accion: str) -> None:
    ana, a = admin_y_empresa(cuentas); con_limite_usuarios(cuentas, a, 5)
    i = invitar(cuentas, ana, a, correo="carla@abasto.test").json()
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, rol, [cuentas.sucursal_principal(a)] if rol == "encargado_sucursal" else [])
    llamadas = {
        "listar": lambda: listar_invitaciones(cuentas, beto, a),
        "invitar": lambda: invitar(cuentas, beto, a, correo="dario@abasto.test"),
        "reenviar": lambda: reenviar(cuentas, beto, a, i["id"]),
        "revocar": lambda: revocar(cuentas, beto, a, i["id"]),
    }
    assert error(llamadas[accion]()) == (403, "SIN_PERMISO")
    assert cuentas.filas("SELECT correo, estado, revision FROM abasto.invitacion") == [("carla@abasto.test", "pendiente", 1)]

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA7", "RF-PLAT-032.CA5")
def test_super_admin_no_invita(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    fundador = cuentas.persona("fundador@abasto.test", "Fundador Prueba", super_admin=True)
    assert error(invitar(cuentas, fundador, a)) == (403, "SIN_PERMISO")
    assert cuentas.valor("SELECT count(*) FROM abasto.invitacion") == 0

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-032.CA1")
def test_lista_de_invitaciones(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas); con_limite_usuarios(cuentas, a, 5)
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos")
    beto = invitar(cuentas, ana, a).json()
    carla = invitar(cuentas, ana, a, correo="carla@abasto.test", rol="encargado_sucursal", sucursal_ids=[s2]).json()
    revocar(cuentas, ana, a, beto["id"])
    r = listar_invitaciones(cuentas, ana, a, estado="pendiente")
    [fila] = r.json()["datos"]
    assert {k: fila[k] for k in ("id", "correo", "rol", "sucursal_ids", "estado", "correo_estado", "invitada_por", "vence_en")} == {
        "id": carla["id"], "correo": "carla@abasto.test", "rol": "encargado_sucursal", "sucursal_ids": [str(s2)], "estado": "pendiente",
        "correo_estado": "pendiente", "invitada_por": {"id": str(ana.usuario_id), "nombre": "Ana Prueba"}, "vence_en": carla["vence_en"]}
    assert r.json()["pagina"]["total"] == 1
    assert [x["estado"] for x in listar_invitaciones(cuentas, ana, a).json()["datos"]] == ["pendiente", "revocada"]   # lo más nuevo primero
    assert obtener(cuentas, ana, a, carla["id"]).json() == fila
    otra = cuentas.empresa(cuentas.persona("dario@abasto.test", "Darío Prueba"), "Comercial Prueba SpA")
    assert error(obtener(cuentas, ana, otra, carla["id"])) == (403, "SIN_EMPRESA_ACTIVA")
    assert error(obtener(cuentas, ana, a, uuid4())) == (404, "NO_ENCONTRADO")

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-032.CA2")
def test_reenviar_invalida_el_enlace_anterior_y_corre_el_vencimiento(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    i = invitar(cuentas, ana, a).json(); vaciar_cola(cuentas)
    token_viejo = token_de(cuentas, "beto@abasto.test")
    cuentas.ejecutar("UPDATE abasto.invitacion SET vence_en = now() + interval '1 day' WHERE id = %(i)s", i=i["id"])
    revision = revision_de(cuentas, "invitacion", i["id"])
    r = reenviar(cuentas, ana, a, i["id"], revision=revision)
    assert (r.status_code, r.json()["id"], r.json()["revision"], r.headers["ETag"]) == (200, i["id"], revision + 1, f'"{revision + 1}"')
    vence_en, enviado_en, ahora = cuentas.fila("SELECT vence_en, correo_enviado_en, now() FROM abasto.invitacion WHERE id = %(i)s", i=i["id"])
    assert timedelta(days=6, hours=23) < vence_en - ahora <= timedelta(days=7) and enviado_en is None
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    assert error(aceptar(cuentas, beto, token_viejo)) == (409, "INVITACION_NO_VIGENTE")       # deja de servir al reenviar
    vaciar_cola(cuentas)
    token_nuevo = token_de(cuentas, "beto@abasto.test")
    assert token_nuevo != token_viejo and aceptar(cuentas, beto, token_nuevo).status_code == 201
    assert [f.accion for f in cuentas.auditoria(a) if f.accion.startswith("invitacion.")] == ["invitacion.creada", "invitacion.reenviada", "invitacion.aceptada"]

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-032.CA2")
def test_reenviar_exige_if_match_y_la_revision_al_dia(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    i = invitar(cuentas, ana, a).json()
    r = cuentas.cliente.post(f"/api/v1/invitaciones/{i['id']}/reenviar", headers=cuentas.cabeceras(ana, a))
    assert error(r) == (428, "REVISION_REQUERIDA")
    r = reenviar(cuentas, ana, a, i["id"], revision=7)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (412, "REVISION_DESACTUALIZADA", {"revision_actual": 1})
    assert trabajos_de_correo(cuentas)[-1].args["referencia_id"] == i["id"] and len(trabajos_de_correo(cuentas)) == 1

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-032.CA2")
def test_reenviar_con_un_trabajo_en_espera_no_cancela_ni_encola_otro(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    i = invitar(cuentas, ana, a).json()                    # sin vaciar la cola: su trabajo sigue esperando
    assert reenviar(cuentas, ana, a, i["id"]).status_code == 200
    trabajos = trabajos_de_correo(cuentas)
    assert [(t.args["referencia_id"], t.queueing_lock) for t in trabajos] == [(i["id"], f"correo:invitacion:{i['id']}")]  # el mismo trabajo enviará el token nuevo (D25)
    assert cuentas.valor("SELECT correo_enviado_en IS NULL FROM abasto.invitacion WHERE id = %(i)s", i=i["id"]) is True

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-032.CA2", "RF-PLAT-032.CA4")
def test_reenviar_una_vencida_vuelve_a_contar_en_el_limite(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    vieja = invitar(cuentas, ana, a).json(); vencer(cuentas, vieja["id"])
    otra = invitar(cuentas, ana, a, correo="carla@abasto.test").json()          # uso = 2 = límite de Gratis
    r = reenviar(cuentas, ana, a, vieja["id"])
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (409, "LIMITE_PLAN_EXCEDIDO", {"clave": "limite_usuarios", "limite": 2, "uso": 2})
    revocar(cuentas, ana, a, otra["id"])
    r = reenviar(cuentas, ana, a, vieja["id"])
    assert (r.status_code, r.json()["id"], r.json()["estado"]) == (200, vieja["id"], "pendiente")

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-032.CA2")
def test_reenviar_una_vencida_por_la_tarea_diaria_crea_otra(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    vieja = invitar(cuentas, ana, a).json(); vencer(cuentas, vieja["id"], en_la_base=True)
    r = reenviar(cuentas, ana, a, vieja["id"])
    nueva = r.json()
    assert (r.status_code, r.headers["Location"]) == (201, f"/api/v1/invitaciones/{nueva['id']}")
    assert nueva["id"] != vieja["id"] and (nueva["correo"], nueva["rol"], nueva["estado"]) == ("beto@abasto.test", "comprador", "pendiente")
    assert cuentas.valor("SELECT estado FROM abasto.invitacion WHERE id = %(i)s", i=vieja["id"]) == "vencida"

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-032.CA2")
@pytest.mark.parametrize("estado", ["revocada", "aceptada"])
def test_no_se_reenvia_una_invitacion_terminada(cuentas, estado: str) -> None:
    inv = invitado(cuentas)
    if estado == "revocada":
        revocar(cuentas, inv.admin, inv.empresa_id, inv.id)
    else:
        assert aceptar(cuentas, inv.persona, inv.token).status_code == 201
    r = reenviar(cuentas, inv.admin, inv.empresa_id, inv.id)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (409, "TRANSICION_NO_PERMITIDA", {"estado_actual": estado, "accion": "reenviar"})

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-032.CA3")
def test_revocar_libera_el_cupo_e_invalida_el_enlace(cuentas) -> None:
    inv = invitado(cuentas)
    assert uso_de_usuarios(cuentas, inv.admin, inv.empresa_id) == 2
    r = revocar(cuentas, inv.admin, inv.empresa_id, inv.id)
    assert (r.status_code, r.json()["estado"]) == (200, "revocada") and r.json()["revocada_en"] is not None
    assert cuentas.valor("SELECT revocada_por FROM abasto.invitacion WHERE id = %(i)s", i=inv.id) == inv.admin.usuario_id
    assert uso_de_usuarios(cuentas, inv.admin, inv.empresa_id) == 1
    assert error(consultar(cuentas, inv.token)) == (409, "INVITACION_NO_VIGENTE")
    assert [(f.accion, f.entidad_id) for f in cuentas.auditoria(inv.empresa_id) if f.accion == "invitacion.revocada"] == [("invitacion.revocada", inv.id)]
    r = revocar(cuentas, inv.admin, inv.empresa_id, inv.id)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (409, "TRANSICION_NO_PERMITIDA", {"estado_actual": "revocada", "accion": "revocar"})

@pytest.mark.bd
def test_tasa_de_invitaciones_por_dia(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas); con_limite_usuarios(cuentas, a, 10); fijar_tasa(cuentas, "tasa_invitaciones_por_dia", 2)
    assert error(invitar(cuentas, ana, a, rol="encargado_sucursal")) == (422, "ENCARGADO_SIN_SUCURSAL")   # un rechazo no gasta cupo
    uno = invitar(cuentas, ana, a).json()
    assert reenviar(cuentas, ana, a, uno["id"]).status_code == 200                                     # reenviar también cuenta
    assert revocar(cuentas, ana, a, uno["id"]).status_code == 200                                      # revocar no devuelve cupo
    r = invitar(cuentas, ana, a, correo="carla@abasto.test")
    assert (r.status_code, r.json()["error"]["codigo"], "Retry-After" in r.headers) == (429, "DEMASIADAS_SOLICITUDES", True)
    assert cuentas.valor("SELECT count(*) FROM abasto.invitacion WHERE correo = 'carla@abasto.test'") == 0
```

```python
# apps/api/pruebas/cuentas/test_aceptar_invitacion.py
@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-031.CA1")
def test_consultar_la_invitacion_sin_sesion(cuentas) -> None:
    inv = invitado(cuentas)
    r = consultar(cuentas, inv.token)
    assert (r.status_code, r.json()) == (200, {"correo": "beto@abasto.test", "rol": "comprador", "empresa_nombre": "Ferretería Prueba Uno SpA",
                                              "invitada_por_nombre": "Ana Prueba", "vence_en": inv.vence_en})
    assert error(consultar(cuentas, "x" * 43)) == (409, "INVITACION_NO_VIGENTE")
    assert cuentas.valor("SELECT estado FROM abasto.invitacion WHERE id = %(i)s", i=inv.id) == "pendiente"

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-031.CA1")
def test_buscar_invitacion_trae_los_datos_de_la_pagina(cuentas) -> None:
    inv = invitado(cuentas)
    vence_en = cuentas.valor("SELECT vence_en FROM abasto.invitacion WHERE id = %(i)s", i=inv.id)
    fila = cuentas.fila("SELECT * FROM app.buscar_invitacion(%(h)s)", h=hashlib.sha256(inv.token.encode()).hexdigest())
    assert tuple(fila) == (inv.id, inv.empresa_id, "beto@abasto.test", "comprador", "Ferretería Prueba Uno SpA", "Ana Prueba", vence_en)
    assert cuentas.valor("SELECT has_function_privilege('abasto_api', 'app.buscar_invitacion(text)', 'EXECUTE')") is True
    assert cuentas.valor("SELECT has_function_privilege('abasto_worker', 'app.buscar_invitacion(text)', 'EXECUTE')") is False

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-031.CA2", "RF-API-008.CA4")
def test_aceptar_con_otro_correo(cuentas) -> None:
    inv = invitado(cuentas)
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    r = aceptar(cuentas, carla, inv.token)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (403, "CORREO_NO_COINCIDE", "Esta invitación es para beto@abasto.test. Entra con ese correo.")
    assert cuentas.valor("SELECT estado FROM abasto.invitacion WHERE id = %(i)s", i=inv.id) == "pendiente"
    assert cuentas.valor("SELECT count(*) FROM abasto.membresia WHERE usuario_id = %(u)s", u=carla.usuario_id) == 0

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-031.CA3", "RF-API-008.CA4")
def test_aceptar_crea_la_membresia_en_una_transaccion(cuentas) -> None:
    inv = invitado(cuentas); a, beto = inv.empresa_id, inv.persona
    r = aceptar(cuentas, beto, inv.token)
    assert (r.status_code, r.headers["Location"], r.json()["empresa_id"]) == (201, "/api/v1/sesion", str(a))
    m = r.json()["membresia"]
    assert {k: m[k] for k in ("rol", "estado", "sucursal_ids", "revision")} == {"rol": "comprador", "estado": "activa", "sucursal_ids": [], "revision": 1}
    assert {k: m["usuario"][k] for k in ("id", "nombre", "correo")} == {"id": str(beto.usuario_id), "nombre": "Beto Prueba", "correo": "beto@abasto.test"}
    estado, aceptada_en, aceptada_por, membresia_id = cuentas.fila("SELECT estado, aceptada_en, aceptada_por, membresia_id FROM abasto.invitacion WHERE id = %(i)s", i=inv.id)
    assert (estado, aceptada_por, membresia_id) == ("aceptada", beto.usuario_id, UUID(m["id"])) and aceptada_en is not None
    assert cuentas.valor("SELECT invitacion_id FROM abasto.membresia WHERE id = %(m)s", m=m["id"]) == inv.id
    assert [(f.actor_tipo, f.actor_usuario_id, f.entidad_id) for f in cuentas.auditoria(a) if f.accion == "invitacion.aceptada"] == [("usuario", beto.usuario_id, inv.id)]
    assert cuentas.filas("SELECT evento FROM abasto.notificacion WHERE usuario_id = %(u)s", u=inv.admin.usuario_id) == [("invitacion.aceptada",)]
    assert cuentas.valor('SELECT count(*) FROM better_auth.member WHERE "organizationId" = %(a)s AND "userId" = %(b)s', a=str(a), b=beto.auth_user_id) == 1
    assert cuentas.valor("SELECT ultima_empresa_id FROM abasto.usuario WHERE id = %(u)s", u=beto.usuario_id) == a
    assert cuentas.valor("SELECT count(*) FROM abasto.empresa") == 1                            # aceptar no crea empresa (aporta a RF-PLAT-031.CA8)
    assert cuentas.cliente.get("/api/v1/sesion", headers=cuentas.cabeceras(beto, a, con_clave=False)).json()["empresa_activa"]["rol"] == "comprador"

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-031.CA3")
def test_aceptar_que_falla_no_deja_nada(cuentas, monkeypatch, eventos_sentry) -> None:
    inv = invitado(cuentas)
    async def falla(*_a, **_k) -> None:
        raise RuntimeError("falla simulada")
    monkeypatch.setattr(invitaciones, "emitir_evento", falla)
    r = aceptar(cuentas, inv.persona, inv.token, cliente=cuentas.cliente_sin_relanzar)
    assert error(r) == (500, "ERROR_INTERNO")
    assert cuentas.valor("SELECT estado FROM abasto.invitacion WHERE id = %(i)s", i=inv.id) == "pendiente"
    for tabla in ("abasto.membresia WHERE rol = 'comprador'", "abasto.notificacion", "better_auth.member WHERE \"userId\" = %(b)s"):
        assert cuentas.valor(f"SELECT count(*) FROM {tabla}", b=inv.persona.auth_user_id) == 0, tabla
    assert [f for f in cuentas.auditoria(inv.empresa_id) if f.accion == "invitacion.aceptada"] == [] and len(eventos_sentry) == 1

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-031.CA3", "RF-PLAT-031.CA7")
def test_encargado_queda_con_las_sucursales_que_siguen_activas(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos"); s3 = cuentas.sucursal(a, "s3", "Sucursal Tres")
    inv = invitado(cuentas, (ana, a), rol="encargado_sucursal", sucursal_ids=[s2, s3])
    cuentas.ejecutar("UPDATE abasto.sucursal SET activa = false WHERE id = %(s)s", s=s3)
    m = aceptar(cuentas, inv.persona, inv.token).json()["membresia"]
    assert (m["rol"], m["sucursal_ids"]) == ("encargado_sucursal", [str(s2)])
    assert cuentas.filas("SELECT sucursal_id FROM abasto.membresia_sucursal WHERE membresia_id = %(m)s", m=m["id"]) == [(s2,)]

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-031.CA7")
def test_encargado_sin_sucursales_activas_no_acepta(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos")
    inv = invitado(cuentas, (ana, a), rol="encargado_sucursal", sucursal_ids=[s2])
    cuentas.ejecutar("UPDATE abasto.sucursal SET activa = false WHERE id = %(s)s", s=s2)
    r = aceptar(cuentas, inv.persona, inv.token)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"], r.json()["error"]["detalle"]) == (
        409, "INVITACION_NO_VIGENTE", "Las sucursales de tu invitación ya no están activas. Pide una invitación nueva.", {"motivo": "sucursales_inactivas"})
    assert cuentas.valor("SELECT estado FROM abasto.invitacion WHERE id = %(i)s", i=inv.id) == "pendiente"
    assert cuentas.valor("SELECT count(*) FROM abasto.membresia WHERE usuario_id = %(u)s", u=inv.persona.usuario_id) == 0

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-031.CA5", "RF-API-008.CA4", "RF-PLAT-032.CA4")
@pytest.mark.parametrize("estado", ["revocada", "vencida", "vencida_en_la_base", "aceptada"])
def test_invitacion_que_ya_no_sirve(cuentas, estado: str) -> None:
    inv = invitado(cuentas)
    if estado == "revocada":
        revocar(cuentas, inv.admin, inv.empresa_id, inv.id)
    elif estado.startswith("vencida"):
        vencer(cuentas, inv.id, en_la_base=estado == "vencida_en_la_base")
    else:
        assert aceptar(cuentas, inv.persona, inv.token).status_code == 201
    r = aceptar(cuentas, inv.persona, inv.token)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (
        409, "INVITACION_NO_VIGENTE", "Esta invitación ya no sirve. Pídele a un Administrador de la empresa que te invite de nuevo.")
    assert cuentas.valor("SELECT count(*) FROM abasto.membresia WHERE usuario_id = %(u)s", u=inv.persona.usuario_id) == (1 if estado == "aceptada" else 0)

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-031.CA6")
@pytest.mark.parametrize(("estado", "codigo"), [("suspendida", "EMPRESA_SUSPENDIDA"), ("por_eliminar", "EMPRESA_POR_ELIMINAR")])
def test_empresa_no_disponible_no_acepta(cuentas, estado: str, codigo: str) -> None:
    inv = invitado(cuentas)
    poner_en_estado(cuentas, inv.empresa_id, estado)
    r = aceptar(cuentas, inv.persona, inv.token)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"], r.json()["error"]["detalle"]) == (
        403, codigo, "Por ahora no puedes unirte a Ferretería Prueba Uno SpA. Habla con quien te invitó.", {"estado": estado})
    assert cuentas.valor("SELECT estado FROM abasto.invitacion WHERE id = %(i)s", i=inv.id) == "pendiente"
    assert cuentas.valor("SELECT count(*) FROM abasto.membresia WHERE usuario_id = %(u)s", u=inv.persona.usuario_id) == 0

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-031.CA6")
def test_limite_bajado_despues_de_invitar(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas); con_limite_usuarios(cuentas, a, 3)
    inv = invitado(cuentas, (ana, a))
    cuentas.miembro(a, cuentas.persona("carla@abasto.test", "Carla Prueba"), "comprador")       # activas: 2
    con_limite_usuarios(cuentas, a, 2)
    r = aceptar(cuentas, inv.persona, inv.token)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"], r.json()["error"]["detalle"]) == (
        409, "LIMITE_PLAN_EXCEDIDO", "Por ahora no puedes unirte a Ferretería Prueba Uno SpA. Habla con quien te invitó.",
        {"clave": "limite_usuarios", "limite": 2, "uso": 2})
    assert cuentas.valor("SELECT estado FROM abasto.invitacion WHERE id = %(i)s", i=inv.id) == "pendiente"

@pytest.mark.bd
@pytest.mark.criterio("RF-ADM-001.CA4")
def test_super_admin_no_acepta_invitaciones(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    fundador = cuentas.persona("fundador@abasto.test", "Fundador Prueba", super_admin=True)
    i = invitar(cuentas, ana, a, correo="fundador@abasto.test").json(); vaciar_cola(cuentas)
    r = aceptar(cuentas, fundador, token_de(cuentas, "fundador@abasto.test"))
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (
        403, "SIN_PERMISO", "Esta cuenta administra la plataforma. Usa otro correo para entrar a una empresa.")
    assert cuentas.valor("SELECT count(*) FROM abasto.membresia WHERE usuario_id = %(u)s", u=fundador.usuario_id) == 0
    assert cuentas.valor("SELECT estado FROM abasto.invitacion WHERE id = %(i)s", i=i["id"]) == "pendiente"
```

`aceptar(..., cliente=...)` acepta un cliente opcional (por defecto `cuentas.cliente`). En `test_lista_de_invitaciones`, la llamada con las cabeceras de Ana y el `emp` de otra empresa prueba que el id de una invitación nunca se resuelve fuera del contexto: la Tarea 8 responde 403 `SIN_EMPRESA_ACTIVA` antes de mirar la ruta; el caso de un id de B en el contexto de A con 404 lo barre la Tarea 13.

```python
# apps/api/pruebas/cuentas/test_membresias.py
@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-033.CA1")
def test_lista_de_membresias(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas); con_limite_usuarios(cuentas, a, 5)
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos")
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba"); cuentas.miembro(a, beto, "encargado_sucursal", [s2])
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba"); cuentas.miembro(a, carla, "comprador", estado="desactivada")
    cuentas.ejecutar("UPDATE abasto.usuario SET ultimo_acceso_en = '2026-11-02T10:00:00-03:00' WHERE id = %(u)s", u=beto.usuario_id)
    r = listar_membresias(cuentas, ana, a)
    datos = r.json()["datos"]
    assert [(d["usuario"]["nombre"], d["usuario"]["correo"], d["rol"], d["estado"], d["sucursal_ids"]) for d in datos] == [
        ("Ana Prueba", "ana@abasto.test", "administrador", "activa", []),
        ("Beto Prueba", "beto@abasto.test", "encargado_sucursal", "activa", [str(s2)]),
        ("Carla Prueba", "carla@abasto.test", "comprador", "desactivada", [])]
    assert datos[1]["usuario"]["ultimo_acceso_en"] == "2026-11-02T10:00:00-03:00" and "tiene_2fa" not in datos[1]["usuario"]
    assert (r.json()["pagina"]["total"], r.headers.get("ETag")) == (3, None)
    assert [d["usuario"]["nombre"] for d in listar_membresias(cuentas, ana, a, rol="encargado_sucursal").json()["datos"]] == ["Beto Prueba"]
    assert [d["usuario"]["nombre"] for d in listar_membresias(cuentas, ana, a, estado="desactivada").json()["datos"]] == ["Carla Prueba"]
    assert error(listar_membresias(cuentas, beto, a)) == (403, "SIN_PERMISO")

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-033.CA2")
def test_cambiar_rol_y_sucursales_rige_desde_la_siguiente_peticion(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    principal, s2 = cuentas.sucursal_principal(a), cuentas.sucursal(a, "s2", "Sucursal Dos")
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba"); cuentas.miembro(a, beto, "comprador"); m = membresia_de(cuentas, a, beto)
    r = cambiar(cuentas, ana, a, m, {"rol": "encargado_sucursal", "sucursal_ids": [str(s2)]})
    assert (r.status_code, r.json()["rol"], r.json()["sucursal_ids"], r.json()["revision"], r.headers["ETag"]) == (200, "encargado_sucursal", [str(s2)], 2, '"2"')
    activa = cuentas.cliente.get("/api/v1/sesion", headers=cuentas.cabeceras(beto, a, con_clave=False)).json()["empresa_activa"]
    assert (activa["rol"], activa["sucursal_ids"]) == ("encargado_sucursal", [str(s2)])
    sin_id = lambda d: {k: v for k, v in d.items() if k != "id"}
    assert [(f.accion, sin_id(f.antes), sin_id(f.despues)) for f in cuentas.auditoria(a) if f.accion.startswith("membresia.")] == [
        ("membresia.rol_cambiado", {"rol": "comprador"}, {"rol": "encargado_sucursal"}),
        ("membresia.sucursales_cambiadas", {"sucursal_ids": []}, {"sucursal_ids": [str(s2)]})]
    r = cambiar(cuentas, ana, a, m, {"sucursal_ids": [str(s2), str(principal)]})
    assert (r.json()["sucursal_ids"], r.json()["revision"]) == ([str(principal), str(s2)], 3)          # por código
    assert [f.accion for f in cuentas.auditoria(a) if f.accion.startswith("membresia.")][-1] == "membresia.sucursales_cambiadas"
    r = cambiar(cuentas, ana, a, m, {"rol": "comprador"})
    assert (r.json()["rol"], r.json()["sucursal_ids"]) == ("comprador", [])
    assert cuentas.valor("SELECT count(*) FROM abasto.membresia_sucursal WHERE membresia_id = %(m)s", m=m) == 0

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-033.CA2")
def test_cambiar_exige_if_match_revision_y_cuerpo(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba"); cuentas.miembro(a, beto, "comprador"); m = membresia_de(cuentas, a, beto)
    r = cuentas.cliente.patch(f"/api/v1/membresias/{m}", json={"rol": "encargado_sucursal"}, headers=cuentas.cabeceras(ana, a))
    assert error(r) == (428, "REVISION_REQUERIDA")
    r = cambiar(cuentas, ana, a, m, {})
    assert (error(r), sorted(c["campo"] for c in r.json()["error"]["campos"])) == ((422, "VALIDACION"), ["rol", "sucursal_ids"])
    r = cambiar(cuentas, ana, a, m, {"rol": "encargado_sucursal", "sucursal_ids": [str(cuentas.sucursal_principal(a))]}, revision=5)
    assert (r.status_code, r.json()["error"]["detalle"]) == (412, {"revision_actual": 1})
    assert error(cambiar(cuentas, ana, a, uuid4(), {"rol": "comprador"}, revision=1)) == (404, "NO_ENCONTRADO")

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-033.CA3")
def test_no_puedes_cambiar_tu_propio_rol(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    cuentas.miembro(a, cuentas.persona("beto@abasto.test", "Beto Prueba"), "administrador")
    propia = membresia_de(cuentas, a, ana)
    r = cambiar(cuentas, ana, a, propia, {"rol": "comprador"})
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (409, "ACCION_SOBRE_SI_MISMO", "No puedes cambiar tu propio rol. Pídeselo a otro Administrador.")
    assert cuentas.valor("SELECT rol FROM abasto.membresia WHERE id = %(m)s", m=propia) == "administrador"

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-033.CA5")
@pytest.mark.parametrize("caso", ["comprador_sin_sucursales", "lista_vacia", "solo_inactiva"])
def test_encargado_sin_sucursal_al_cambiar(cuentas, caso: str) -> None:
    ana, a = admin_y_empresa(cuentas)
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos"); s3 = cuentas.sucursal(a, "s3", "Sucursal Tres")
    cuentas.ejecutar("UPDATE abasto.sucursal SET activa = false WHERE id = %(s)s", s=s3)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    if caso == "comprador_sin_sucursales":
        cuentas.miembro(a, beto, "comprador"); cuerpo = {"rol": "encargado_sucursal"}
    else:
        cuentas.miembro(a, beto, "encargado_sucursal", [s2]); cuerpo = {"sucursal_ids": [] if caso == "lista_vacia" else [str(s3)]}
    m = membresia_de(cuentas, a, beto)
    r = cambiar(cuentas, ana, a, m, cuerpo)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (422, "ENCARGADO_SIN_SUCURSAL", "Elige al menos una sucursal para este Encargado.")
    assert cuentas.valor("SELECT revision FROM abasto.membresia WHERE id = %(m)s", m=m) == 1

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-034.CA1")
def test_desactivar_corta_el_acceso_desde_la_siguiente_peticion(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba"); cuentas.miembro(a, beto, "comprador"); m = membresia_de(cuentas, a, beto)
    assert error(listar_invitaciones(cuentas, beto, a)) == (403, "SIN_PERMISO") and uso_de_usuarios(cuentas, ana, a) == 2
    r = desactivar(cuentas, ana, a, m)
    assert (r.status_code, r.json()["estado"], r.json()["revision"]) == (200, "desactivada", 2) and r.json()["desactivada_en"] is not None
    assert error(listar_invitaciones(cuentas, beto, a)) == (403, "MEMBRESIA_DESACTIVADA")
    assert uso_de_usuarios(cuentas, ana, a) == 1
    assert cuentas.valor('SELECT count(*) FROM better_auth.member WHERE "userId" = %(b)s', b=beto.auth_user_id) == 0
    assert [(f.accion, f.entidad_id) for f in cuentas.auditoria(a) if f.accion == "membresia.desactivada"] == [("membresia.desactivada", m)]
    r = desactivar(cuentas, ana, a, m)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (409, "TRANSICION_NO_PERMITIDA", {"estado_actual": "desactivada", "accion": "desactivar"})

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-034.CA2")
def test_no_puedes_desactivarte(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    cuentas.miembro(a, cuentas.persona("beto@abasto.test", "Beto Prueba"), "administrador")
    r = desactivar(cuentas, ana, a, membresia_de(cuentas, a, ana))
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (409, "ACCION_SOBRE_SI_MISMO", "No puedes desactivarte a ti mismo. Pídeselo a otro Administrador.")

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-034.CA4")
def test_reactivar_verifica_el_cupo(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba"); cuentas.miembro(a, beto, "comprador", estado="desactivada"); m = membresia_de(cuentas, a, beto)
    otra = invitar(cuentas, ana, a, correo="carla@abasto.test").json()                    # uso = 2
    r = activar(cuentas, ana, a, m)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (409, "LIMITE_PLAN_EXCEDIDO", {"clave": "limite_usuarios", "limite": 2, "uso": 2})
    revocar(cuentas, ana, a, otra["id"])
    r = activar(cuentas, ana, a, m)
    assert (r.status_code, r.json()["estado"], r.json()["desactivada_en"]) == (200, "activa", None)
    assert cuentas.valor('SELECT count(*) FROM better_auth.member WHERE "userId" = %(b)s', b=beto.auth_user_id) == 1
    assert [f.entidad_id for f in cuentas.auditoria(a) if f.accion == "membresia.reactivada"] == [m]
    r = activar(cuentas, ana, a, m)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (409, "TRANSICION_NO_PERMITIDA", {"estado_actual": "activa", "accion": "activar"})

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-034.CA4")
def test_reactivar_un_encargado_sin_sucursales_activas(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos")
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba"); cuentas.miembro(a, beto, "encargado_sucursal", [s2], estado="desactivada")
    cuentas.ejecutar("UPDATE abasto.sucursal SET activa = false WHERE id = %(s)s", s=s2)
    assert error(activar(cuentas, ana, a, membresia_de(cuentas, a, beto))) == (422, "ENCARGADO_SIN_SUCURSAL")

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-034.CA4")
def test_no_se_reactiva_una_cuenta_eliminada(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba"); cuentas.miembro(a, beto, "comprador"); m = membresia_de(cuentas, a, beto)
    assert cuentas.cliente.post("/api/v1/usuarios/yo/eliminar", headers=cuentas.cabeceras(beto)).status_code == 202
    r = activar(cuentas, ana, a, m)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (409, "TRANSICION_NO_PERMITIDA", "Esta persona eliminó su cuenta, así que no se puede reactivar.")

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-034.CA5")
def test_no_hay_forma_de_borrar_una_membresia(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba"); cuentas.miembro(a, beto, "comprador"); m = membresia_de(cuentas, a, beto)
    assert error(cuentas.cliente.delete(f"/api/v1/membresias/{m}", headers=cuentas.cabeceras(ana, a))) == (404, "NO_ENCONTRADO")
    contrato = json.loads((RAIZ_REPO / "apps" / "api" / "openapi.json").read_text(encoding="utf-8"))
    assert [(ruta, metodo) for ruta, ops in contrato["paths"].items() if ruta.startswith(("/api/v1/membresias", "/api/v1/invitaciones")) for metodo in ops if metodo == "delete"] == []
    desactivar(cuentas, ana, a, m)
    assert [d["usuario"]["nombre"] for d in listar_membresias(cuentas, ana, a, estado="desactivada").json()["datos"]] == ["Beto Prueba"]
    assert cuentas.valor("SELECT count(*) FROM abasto.membresia WHERE id = %(m)s", m=m) == 1

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-034.CA6")
def test_membresia_desactivada_no_recibe_avisos(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas); con_limite_usuarios(cuentas, a, 5)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba"); cuentas.miembro(a, beto, "administrador")
    i = invitar(cuentas, beto, a, correo="carla@abasto.test").json(); vaciar_cola(cuentas)
    desactivar(cuentas, ana, a, membresia_de(cuentas, a, beto))
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    assert aceptar(cuentas, carla, token_de(cuentas, "carla@abasto.test")).status_code == 201
    assert cuentas.valor("SELECT invitada_por FROM abasto.invitacion WHERE id = %(i)s", i=i["id"]) == beto.usuario_id
    assert cuentas.valor("SELECT count(*) FROM abasto.notificacion WHERE usuario_id = %(u)s", u=beto.usuario_id) == 0
```

```python
# apps/api/pruebas/cuentas/test_reautenticacion_equipo.py
VENCIDAS = [timedelta(minutes=11), None]   # reautenticacion_vigencia_minutos = 10

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-033.CA2", "RF-SEG-012.CA1")
@pytest.mark.parametrize("hace", VENCIDAS)
def test_dar_rol_administrador_exige_reautenticacion(cuentas, hace) -> None:
    ana, a = admin_y_empresa(cuentas)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba"); cuentas.miembro(a, beto, "comprador"); m = membresia_de(cuentas, a, beto)
    r = cambiar(cuentas, ana, a, m, {"rol": "administrador"}, reautenticado_hace=hace)
    assert error(r) == (403, "REAUTENTICACION_REQUERIDA")
    assert tuple(cuentas.fila("SELECT rol, revision FROM abasto.membresia WHERE id = %(m)s", m=m)) == ("comprador", 1)
    assert [f for f in cuentas.auditoria(a) if f.accion == "membresia.rol_cambiado"] == []
    r = cambiar(cuentas, ana, a, m, {"rol": "administrador"}, reautenticado_hace=timedelta(minutes=9))
    assert (r.status_code, r.json()["rol"]) == (200, "administrador")
    [fila] = [f for f in cuentas.auditoria(a) if f.accion == "membresia.rol_cambiado"]
    assert set(fila.detalle) >= {"reautenticado_en"}
    assert len(fila.detalle["reautenticado_en"]) == 25 and fila.detalle["reautenticado_en"][-6:] in ("-03:00", "-04:00")  # Santiago, con segundos

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-033.CA2", "RF-SEG-012.CA1")
def test_quitar_rol_administrador_exige_reautenticacion(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas); con_limite_usuarios(cuentas, a, 5)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba"); cuentas.miembro(a, beto, "administrador"); m = membresia_de(cuentas, a, beto)
    assert error(cambiar(cuentas, ana, a, m, {"rol": "comprador"}, reautenticado_hace=timedelta(minutes=11))) == (403, "REAUTENTICACION_REQUERIDA")
    assert cuentas.valor("SELECT rol FROM abasto.membresia WHERE id = %(m)s", m=m) == "administrador"
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos")
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba"); cuentas.miembro(a, carla, "encargado_sucursal", [cuentas.sucursal_principal(a)])
    r = cambiar(cuentas, ana, a, membresia_de(cuentas, a, carla), {"sucursal_ids": [str(s2)]}, reautenticado_hace=timedelta(minutes=11))
    assert r.status_code == 200                                                    # cambiar sucursales no la pide

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA1", "RF-SEG-012.CA1")
@pytest.mark.parametrize("hace", VENCIDAS)
def test_invitar_como_administrador_exige_reautenticacion(cuentas, hace) -> None:
    ana, a = admin_y_empresa(cuentas)
    assert error(invitar(cuentas, ana, a, rol="administrador", reautenticado_hace=hace)) == (403, "REAUTENTICACION_REQUERIDA")
    assert (cuentas.valor("SELECT count(*) FROM abasto.invitacion"), trabajos_de_correo(cuentas)) == (0, [])
    assert invitar(cuentas, ana, a, rol="comprador", reautenticado_hace=hace).status_code == 201

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-034.CA4", "RF-SEG-012.CA1")
def test_reactivar_un_administrador_exige_reautenticacion(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba"); cuentas.miembro(a, beto, "administrador", estado="desactivada"); m = membresia_de(cuentas, a, beto)
    assert error(activar(cuentas, ana, a, m, reautenticado_hace=timedelta(minutes=11))) == (403, "REAUTENTICACION_REQUERIDA")
    assert cuentas.valor("SELECT estado FROM abasto.membresia WHERE id = %(m)s", m=m) == "desactivada"
    assert activar(cuentas, ana, a, m).status_code == 200

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-012.CA1")
def test_baja_de_la_cuenta_exige_reautenticacion(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    r = cuentas.cliente.post("/api/v1/usuarios/yo/eliminar", headers=cuentas.cabeceras(ana, reautenticado_hace=timedelta(minutes=11)))
    assert error(r) == (403, "REAUTENTICACION_REQUERIDA")
    assert cuentas.valor("SELECT eliminado_en FROM abasto.usuario WHERE id = %(u)s", u=ana.usuario_id) is None
```

```python
# apps/api/pruebas/cuentas/test_carreras_equipo.py
async def _a_la_vez(cuentas, monkeypatch, operacion) -> tuple[list[str], UUID]:
    ana, a = admin_y_empresa(cuentas)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba"); cuentas.miembro(a, beto, "administrador")
    m_ana, m_beto = membresia_de(cuentas, a, ana), membresia_de(cuentas, a, beto)
    barrera = asyncio.Barrier(2); original = membresias._bloquear_administradores
    async def bloquear_tras_la_barrera(sesion):
        await barrera.wait(); return await original(sesion)
    monkeypatch.setattr(membresias, "_bloquear_administradores", bloquear_tras_la_barrera)
    async def uno(quien, objetivo) -> str:
        try:
            async with sesion_de_empresa(cuentas.motor_api, cuentas.contexto(quien, a, rol="administrador", actor_tipo="usuario")) as sesion:
                await operacion(sesion, objetivo)
            return "hecho"
        except ErrorAbasto as error:
            return error.codigo.value
    return sorted(await asyncio.gather(uno(ana, m_beto), uno(beto, m_ana))), a

@pytest.mark.bd
@pytest.mark.criterio("RNF-PLAT-002.CA2", "RF-PLAT-034.CA3")
async def test_dos_administradores_se_desactivan_a_la_vez(cuentas, monkeypatch) -> None:
    resultados, a = await _a_la_vez(cuentas, monkeypatch, lambda s, m: membresias.desactivar_membresia(s, m, 1))
    assert resultados == ["ULTIMO_ADMINISTRADOR", "hecho"]
    assert cuentas.valor("SELECT count(*) FROM abasto.membresia WHERE empresa_id = %(a)s AND rol = 'administrador' AND estado = 'activa'", a=a) == 1
    assert MENSAJE_POR_DEFECTO[CodigoError.ULTIMO_ADMINISTRADOR] == "Tu empresa necesita al menos un Administrador activo."

@pytest.mark.bd
@pytest.mark.criterio("RNF-PLAT-002.CA2", "RF-PLAT-033.CA4")
async def test_dos_administradores_se_quitan_el_rol_a_la_vez(cuentas, monkeypatch) -> None:
    vigente = Reautenticacion(vigente=True, en=datetime.now(UTC))
    cambio = lambda s, m: membresias.cambiar_membresia(s, m, 1, CambiarMembresia(rol="comprador"), vigente)
    resultados, a = await _a_la_vez(cuentas, monkeypatch, cambio)
    assert resultados == ["ULTIMO_ADMINISTRADOR", "hecho"]
    assert cuentas.valor("SELECT count(*) FROM abasto.membresia WHERE empresa_id = %(a)s AND rol = 'administrador' AND estado = 'activa'", a=a) == 1

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA4")
async def test_dos_invitaciones_al_mismo_correo_a_la_vez(cuentas, monkeypatch) -> None:
    ana, a = admin_y_empresa(cuentas); con_limite_usuarios(cuentas, a, 10)
    barrera = asyncio.Barrier(2); original = invitaciones.verificar_cupo
    async def cupo_tras_la_barrera(*args, **kwargs):
        await barrera.wait(); return await original(*args, **kwargs)
    monkeypatch.setattr(invitaciones, "verificar_cupo", cupo_tras_la_barrera)
    vigente = Reautenticacion(vigente=True, en=datetime.now(UTC))
    async def uno() -> str:
        try:
            async with sesion_de_empresa(cuentas.motor_api, cuentas.contexto(ana, a, rol="administrador", actor_tipo="usuario")) as sesion:
                await invitaciones.crear_invitacion(sesion, CrearInvitacion(correo="beto@abasto.test", rol="comprador"), vigente, lambda: None)
            return "creada"
        except ErrorAbasto as error:
            return error.codigo.value
    assert sorted(await asyncio.gather(uno(), uno())) == ["INVITACION_PENDIENTE_EXISTE", "creada"]
    assert cuentas.valor("SELECT count(*) FROM abasto.invitacion WHERE correo = 'beto@abasto.test'") == 1
```

En las dos carreras de Administradores, las dos transacciones pasan la barrera antes de bloquear; la primera bloquea las dos filas de Administrador, cambia la suya y confirma; la segunda, al obtener el bloqueo, relee las filas (`READ COMMITTED`) y ya no ve activo al otro, así que no hay otro Administrador activo y responde `ULTIMO_ADMINISTRADOR`. Con el bloqueo de la fila objetivo primero (lo que la decisión T12-10 evita), esta prueba terminaría en un abrazo mortal (40P01) y no en `ErrorAbasto`.

```python
# apps/api/pruebas/calidad/test_equipo.py
PROHIBIDAS_EN_LA_WEB = re.compile(
    r"\b(inviteMember|acceptInvitation|createInvitation|cancelInvitation|rejectInvitation|addMember|removeMember|updateMemberRole|createOrganization)\b"
    r"|/organization/(invite-member|accept-invitation|cancel-invitation|reject-invitation|add-member|remove-member|update-member-role|create)")

@pytest.mark.criterio("RF-SEG-033.CA3")
def test_invitaciones_y_membresias_solo_por_la_api() -> None:
    fuentes = [p for p in (RAIZ_REPO / "apps" / "web" / "src").rglob("*") if p.suffix in {".ts", ".tsx"}]
    assert [(p.relative_to(RAIZ_REPO).as_posix(), m.group(0)) for p in fuentes for m in PROHIBIDAS_EN_LA_WEB.finditer(p.read_text(encoding="utf-8"))] == []
    usuarios = {(Path(archivo).name, clave) for archivo, clave in llamadas_a_verificar_cupo(RAIZ_REPO / "apps" / "api" / "src") if clave == "limite_usuarios"}
    assert usuarios == {("invitaciones.py", "limite_usuarios"), ("membresias.py", "limite_usuarios")}

def test_01_pide_la_contrasena_y_no_el_codigo_2fa() -> None:
    for id_, ca in (("RF-PLAT-030", "CA1"), ("RF-PLAT-033", "CA2"), ("RF-PLAT-034", "CA4")):
        texto = criterio_de(RUTAS_CAPITULOS["01"], id_, ca)
        assert "código 2FA" not in texto and "reautenticacion_vigencia_minutos" in texto and "C3" in texto, (id_, ca)
```

```ts
// apps/web/src/api/esquema.test-d.ts (se agrega a la prueba de B0)
test("RF-PLAT-032.CA1 · la invitación trae el estado del correo y nunca el token", () => {
  type Invitacion = components["schemas"]["InvitacionSalida"];
  expectTypeOf<Invitacion["correo_estado"]>().toEqualTypeOf<"pendiente" | "enviado" | "fallido">();
  expectTypeOf<Invitacion["estado"]>().toEqualTypeOf<"pendiente" | "aceptada" | "vencida" | "revocada">();
  expectTypeOf<"token_hash" extends keyof Invitacion ? true : false>().toEqualTypeOf<false>();
  expectTypeOf<"tiene_2fa" extends keyof components["schemas"]["UsuarioDeMembresia"] ? true : false>().toEqualTypeOf<false>();
});
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/cuentas/test_invitaciones.py apps/api/pruebas/cuentas/test_aceptar_invitacion.py apps/api/pruebas/cuentas/test_membresias.py apps/api/pruebas/cuentas/test_reautenticacion_equipo.py apps/api/pruebas/cuentas/test_carreras_equipo.py apps/api/pruebas/calidad/test_equipo.py -v; npm run prueba -w apps/web`
Expected: `ModuleNotFoundError: No module named 'abasto_api.equipo'` al recoger los cinco archivos de `cuentas/` (`utiles_equipo.py` importa `abasto_api.equipo.invitaciones`), `test_invitaciones_y_membresias_solo_por_la_api` con `AssertionError` porque `llamadas_a_verificar_cupo` no encuentra ninguna llamada con `limite_usuarios` (`set()` distinto del esperado) y `test_01_pide_la_contrasena_y_no_el_codigo_2fa` con `AssertionError: ('RF-PLAT-030', 'CA1')`; en Vitest, `Property 'InvitacionSalida' does not exist`. `test_baja_de_la_cuenta_exige_reautenticacion` no llega a correr por el error de recolección; al pasar el resto debe quedar en verde sin cambios en la baja (la ruta es de la Tarea 10).

- [ ] **Step 3: Escribir la revisión de Alembic**

`uv run alembic revision -m "buscar_invitacion_con_datos_de_la_pagina"` con `down_revision` = la cabeza que da `uv run alembic -c apps/api/alembic.ini heads` justo antes de unir; si cambió al rebasar, se vuelve a apuntar `down_revision` (D43). `upgrade`: `DROP FUNCTION app.buscar_invitacion(text)` y

```sql
CREATE FUNCTION app.buscar_invitacion(p_token_hash text)
    RETURNS TABLE (invitacion_id uuid, empresa_id uuid, correo text, rol text, empresa_nombre text, invitada_por_nombre text, vence_en timestamptz)
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path = ''
    AS $$
        SELECT i.id, i.empresa_id, i.correo::text, i.rol, e.nombre_fantasia, u.nombre, i.vence_en
        FROM abasto.invitacion i
        JOIN abasto.empresa e ON e.id = i.empresa_id
        LEFT JOIN abasto.usuario u ON u.id = i.invitada_por
        WHERE i.token_hash = p_token_hash AND i.estado = 'pendiente' AND i.vence_en > now()
    $$;
ALTER FUNCTION app.buscar_invitacion(text) OWNER TO abasto_puerta;
REVOKE EXECUTE ON FUNCTION app.buscar_invitacion(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.buscar_invitacion(text) TO abasto_api;
```

con el tipo de `correo` y el filtro copiados del cuerpo de `main` (si `main` devuelve `abasto.correo`, se conserva). `downgrade` borra la función y vuelve a crear la de `main`, copiada tal cual, con el mismo dueño y `EXECUTE`. La función sigue en §3.3.4 con el mismo nombre, así que la prueba de igualdad de `SECURITY DEFINER` (Tarea 5) y `FUNCIONES_PENDIENTES` no cambian; su prueba de catálogo (`search_path` vacío, dueño, `EXECUTE`) la cubre.

- [ ] **Step 4: Implementar los servicios, las rutas y las correcciones de 01 y 07**

- `equipo/sucursales.py`: `validar_sucursales` con la regla de T12-5: si `rol` no es `encargado_sucursal` y `pedidas` no está vacía → `ErrorAbasto(VALIDACION, campos=[CampoInvalido(campo="sucursal_ids", codigo=VALOR_NO_PERMITIDO, mensaje="Solo un Encargado lleva sucursales.")])`; si es Encargado, `activas = sucursales_activas(sesion, pedidas)`; vacía → `ErrorAbasto(ENCARGADO_SIN_SUCURSAL)`; `set(activas) != set(pedidas)` → el mismo `VALIDACION` con "Elige solo sucursales activas de tu empresa."; si no, devuelve `activas`.
- `equipo/invitaciones.py`, `crear_invitacion` (la ruta ya pasó contexto, permiso, `Idempotency-Key` y cuerpo): (1) si `datos.rol == "administrador"`, `reautenticacion.exigir()`; (2) `validar_sucursales`; (3) `SELECT m.id, m.estado, e.nombre_fantasia FROM abasto.membresia m JOIN abasto.usuario u ON u.id = m.usuario_id JOIN abasto.empresa e ON e.id = m.empresa_id WHERE u.correo = :correo` → 409 `YA_ES_MIEMBRO` (T12-4); (4) `SELECT id, vence_en > clock_timestamp() AS vigente FROM abasto.invitacion WHERE correo = :correo AND estado = 'pendiente' FOR UPDATE`: vigente → 409 `INVITACION_PENDIENTE_EXISTE` con `detalle.invitacion_id`; vencida → `UPDATE … SET estado = 'vencida'`; (5) `await verificar_cupo(sesion, ClaveLimite.LIMITE_USUARIOS, 1)`; (6) `consumir_tasa()`; (7) `_insertar_invitacion` con `correo`, `rol`, `sucursal_ids`, `token_hash = token_hash_provisional()`, `invitada_por = app.usuario_actual()` y `vence_en = now() + make_interval(days => (SELECT (valor #>> '{}')::int FROM abasto.configuracion_plataforma WHERE clave = 'invitacion_vigencia_dias_corridos' AND vigente_desde <= now() ORDER BY vigente_desde DESC LIMIT 1))`, dentro de `sesion.begin_nested()`; un `IntegrityError` con SQLSTATE 23505 del único parcial se traduce a 409 `INVITACION_PENDIENTE_EXISTE` leyendo el id de la pendiente que ganó; (8) `registrar_auditoria(sesion, Accion("invitacion.creada"), "invitacion", id, None, {"rol", "sucursal_ids", "estado": "pendiente", "vence_en"}, reautenticacion.detalle() if datos.rol == "administrador" else None)`.
- `reenviar_invitacion`: `SELECT … FOR UPDATE` (la dependencia de existencia ya dio 404), `comprobar_revision`, `estado` efectivo: `aceptada` o `revocada` → 409 `TRANSICION_NO_PERMITIDA` con `{"estado_actual", "accion": "reenviar"}`; `vencida` en la base → misma secuencia que crear desde el paso (4) con los datos de la fila (sin reautenticación: el rol ya se autorizó al invitar) y devuelve `(id_nuevo, True)`; pendiente vencida → `verificar_cupo(LIMITE_USUARIOS, 1)`; luego `consumir_tasa()` y `actualizar_con_revision(sesion, invitacion, id, revision, {"token_hash": token_hash_provisional(), "vence_en": <misma expresión>, "correo_enviado_en": None, "correo_error": None})` y `invitacion.reenviada` (con `antes` y `despues` de `vence_en`). `revocar_invitacion`: igual hasta la revisión; efectivo distinto de `pendiente` → 409 con `accion = "revocar"`; si no, `estado = 'revocada'`, `revocada_en = now()`, `revocada_por = app.usuario_actual()`, `token_hash` provisional, e `invitacion.revocada`.
- `consultar_invitacion`: `SELECT * FROM app.buscar_invitacion(:h)` con `h = hash_de_token(token)`; sin fila → 409 `INVITACION_NO_VIGENTE` (`mensajes.INVITACION_NO_VIGENTE`). La ruta la abre con `sesion_de_empresa(motor, ContextoC7(empresa_id=None, usuario_id=None, rol="usuario", sucursal_ids=(), acceso_soporte_id=None, es_plataforma=False, actor_tipo="sistema", solicitud_id=<de la solicitud>))` (T12-1).
- `aceptar_invitacion`, en una `sesion_de_empresa` con el contexto de `contexto_de_usuario`: (1) `es_super_admin` → 403 `SIN_PERMISO` con `mensajes.SUPER_ADMIN_SIN_MEMBRESIAS` y `detalle.accion` de la matriz; (2) `app.buscar_invitacion` → sin fila, 409 `INVITACION_NO_VIGENTE`; (3) `correo` distinto del de la sesión (ambos en minúsculas) → 403 `CORREO_NO_COINCIDE` con el correo invitado; (4) `cambiar_contexto_a_sistema(sesion, empresa_id)`; (5) `SELECT … FROM abasto.invitacion WHERE id = :id FOR UPDATE` y vuelve a exigir `estado = 'pendiente' AND vence_en > clock_timestamp()` (una revocación o una aceptación que confirmó mientras tanto) → 409; (6) `estado` de la empresa `suspendida` o `por_eliminar` → 403 `EMPRESA_SUSPENDIDA` o `EMPRESA_POR_ELIMINAR` con `mensajes.EMPRESA_NO_DISPONIBLE` y `detalle.estado`; (7) una membresía del usuario en la empresa → 409 `YA_ES_MIEMBRO` (con su `estado`); (8) Encargado: `sucursales_activas(sesion, invitacion.sucursal_ids)` vacía → 409 `INVITACION_NO_VIGENTE` con `mensajes.SUCURSALES_INACTIVAS` y `detalle.motivo`; (9) `cupo = await contar_membresias_con_bloqueo(sesion)`; `cupo.activas >= cupo.limite` → 409 `LIMITE_PLAN_EXCEDIDO` con `mensajes.EMPRESA_NO_DISPONIBLE` y `detalle = {"clave": "limite_usuarios", "limite": cupo.limite, "uso": cupo.activas}`; (10) `INSERT` de `membresia` (`rol`, `estado = 'activa'`, `usuario_id = app.usuario_actual()`, `invitacion_id`) y de sus `membresia_sucursal` con las activas; `UPDATE` de la invitación a `aceptada` con `aceptada_en = now()`, `aceptada_por` y `membresia_id`; `UPDATE abasto.usuario SET ultima_empresa_id = :empresa WHERE id = app.usuario_actual()`; `registrar_auditoria(… "invitacion.aceptada", "invitacion", id, {"estado": "pendiente"}, {"estado": "aceptada", "membresia_id"}, None)`; `emitir_evento(sesion, "invitacion.aceptada", {"invitacion_id", "membresia_id", "usuario_id", "invitada_por"})`; (11) devuelve `InvitacionAceptada(membresia=await membresias.leer_membresia(sesion, membresia_id), empresa_id=...)`. El `actor_tipo` sigue siendo `usuario` después del cambio de contexto (Tarea 10).
- `equipo/membresias.py`: `leer_membresia` y la lista con `ARRAY(SELECT ms.sucursal_id FROM abasto.membresia_sucursal ms JOIN abasto.sucursal s ON s.id = ms.sucursal_id WHERE ms.membresia_id = m.id AND s.eliminado_en IS NULL ORDER BY s.codigo)`. `cambiar_membresia`: (1) `administradores = await _bloquear_administradores(sesion)`; (2) la fila objetivo `FOR UPDATE` (404 si no está); (3) `rol_nuevo = datos.rol or fila.rol`; si `(fila.rol == "administrador") != (rol_nuevo == "administrador")`, `reautenticacion.exigir()`; (4) `comprobar_revision(fila.revision, revision)`; (5) cambia el rol y `fila.usuario_id == app.usuario_actual()` → 409 `ACCION_SOBRE_SI_MISMO` con `mensajes.PROPIO_ROL`; (6) si `rol_nuevo` es Encargado, `validar_sucursales(sesion, rol_nuevo, datos.sucursal_ids if datos.sucursal_ids is not None else <las actuales>)`; si no lo es y `datos.sucursal_ids` no está vacía → 422 `VALOR_NO_PERMITIDO`; (7) quita el rol a un Administrador activo y `[x for x in administradores if x != fila.id]` está vacía → 409 `ULTIMO_ADMINISTRADOR`; (8) `actualizar_con_revision(sesion, membresia, id, revision, {"rol": rol_nuevo})` (sube la revisión también cuando solo cambian las sucursales), `DELETE FROM abasto.membresia_sucursal WHERE membresia_id = :id` y, si es Encargado, el `INSERT` de las nuevas después del `UPDATE` (el disparador de la Tarea 3 exige el rol al insertar); (9) `membresia.rol_cambiado` si cambió el rol (con `reautenticacion.detalle()` si tocó `administrador`) y `membresia.sucursales_cambiadas` si cambió el conjunto, cada una con `antes` y `despues` del campo. `desactivar_membresia`: (1) bloquea los Administradores; (2) la fila `FOR UPDATE`; (3) revisión; (4) propia → `ACCION_SOBRE_SI_MISMO` con `mensajes.DESACTIVARSE`; (5) no `activa` → 409 `TRANSICION_NO_PERMITIDA` con `{"estado_actual", "accion": "desactivar"}`; (6) Administrador sin otro activo → `ULTIMO_ADMINISTRADOR`; (7) `estado = 'desactivada'`, `desactivada_en = now()` y `membresia.desactivada`. `activar_membresia`: la fila `FOR UPDATE`; si su rol es `administrador`, `reautenticacion.exigir()`; revisión; no `desactivada` → 409 con `accion = "activar"`; `usuario.eliminado_en` no nulo → 409 `TRANSICION_NO_PERMITIDA` con `mensajes.CUENTA_ELIMINADA`; Encargado sin sucursales activas → 422 `ENCARGADO_SIN_SUCURSAL`; `verificar_cupo(sesion, ClaveLimite.LIMITE_USUARIOS, 1)`; `estado = 'activa'`, `desactivada_en = NULL` y `membresia.reactivada` (con `reautenticacion.detalle()` si es Administrador). El error del disparador diferido al confirmar se traduce con `traducir_ultimo_administrador`. `app.espejo_miembro` mantiene `better_auth.member` en los tres casos.
- `planes.py`: `contar_membresias_con_bloqueo` reutiliza el bloqueo privado de `verificar_cupo` (la fila vigente de `plan_asignado`, o la de `empresa` si falta, T9-6) y `limite(sesion, ClaveLimite.LIMITE_USUARIOS)`, y cuenta `SELECT count(*) FROM abasto.membresia WHERE empresa_id = app.empresa_actual() AND estado = 'activa'`.
- `equipo/cola.py`: `encolar_correo_invitacion` delega en `encolar_correo` de la Tarea 7 (que ya maneja el candado de encolado y `AlreadyEnqueued`); no usa `cola.job_manager` ni ninguna función de Procrastinate que no sea encolar (T12-7).
- `rutas/invitaciones.py` y `rutas/membresias.py`: listas con `leer_parametros`, `aplicar`, `consulta_total` y `armar_pagina` sobre `ESPECIFICACION_*` y la clave HMAC del cursor de B0; dependencias de existencia que cargan la fila en una transacción corta y responden 404; `Reautenticacion.de(request.state.contexto_solicitud, await request.app.state.claves_solicitud.vigentes(request.app.state.motores.api), datetime.now(UTC))`; `claves = await request.app.state.claves_solicitud.vigentes(request.app.state.motores.api)` (la ruta lo lee una vez, antes del servicio, para `Reautenticacion.de` y para la tasa) y `consumir = lambda: request.app.state.limitador.consumir(claves.limite("tasa_invitaciones_por_dia"), str(contexto.empresa_id))` (sin `await` dentro del servicio, que recibe un `Callable[[], None]`); en crear y reenviar, después de salir del `async with sesion_de_empresa(...)` (la confirmación), `await encolar_correo_invitacion(request.app.state.cola, id, contexto.empresa_id, contexto.usuario_id)`; respuestas con `RespuestaEditable` (201 con `Location` y `ETag` en crear y en el reenvío que crea otra fila; 200 con `ETag` en el resto); la de aceptar con `respuesta_creada(..., "/api/v1/sesion")`.
- `aplicacion.py`: incluye `invitaciones.enrutador` y `membresias.enrutador` en el enrutador de `/api/v1`, con `/invitaciones/consultar` y `/invitaciones/aceptar` declaradas antes de `/invitaciones/{id}`.

Después: `uv run python -m abasto_api.contrato exportar` y `npm run tipos:api -w apps/web`.

Correcciones de 01 (citando C3 y D15): en RF-PLAT-030.CA1, "da el código 2FA de RF-PLAT-051.CA4 si el rol es `administrador`" pasa a "si el rol es `administrador`, vuelve a escribir su contraseña (o vuelve a entrar con Google si su cuenta no tiene contraseña) dentro de `reautenticacion_vigencia_minutos` (10) minutos (C3, D15; el código 2FA de RF-PLAT-051.CA4 vuelve en B10)"; el mismo reemplazo en RF-PLAT-033.CA2 ("si el rol cambia hacia o desde `administrador`") y en RF-PLAT-034.CA4 ("si su rol es `administrador`"), donde además "y, si el rol es `administrador` y el usuario no tiene 2FA, aplicar RF-PLAT-050.CA1" queda "(desde B10, C3)"; en RF-PLAT-033.CA1, "si tiene 2FA" queda "si tiene 2FA (desde B10, C3)"; en la fila "Invitar, reenviar, revocar…" de §3.5, "Sí, con código 2FA si da o quita el rol Administrador (RF-PLAT-051.CA4)" pasa a "Sí, con reautenticación si da o quita el rol Administrador (D15; código 2FA desde B10, C3)"; y en RF-PLAT-031.CA5, "de <empresa>" pasa a "de la empresa" (07 RF-BD-007.CA3, decisión T12-2).

Correcciones de 07: la fila de `app.buscar_invitacion` de §3.3.4 ("Aceptar una invitación y mostrar su página (01 RF-PLAT-031.CA1)"; devuelve además `empresa_nombre`, `invitada_por_nombre` y `vence_en`); la fila `limite_usuarios` de la tabla de RF-API-007 (suma "`POST /api/v1/invitaciones/aceptar`, solo con las membresías activas (01 RF-PLAT-031.CA6)"); y en RF-API-008, las filas de `GET /api/v1/membresias` (salida `MembresiaSalida`: `{id, usuario {id, nombre, correo, ultimo_acceso_en}, rol, estado, sucursal_ids, desactivada_en, creado_en, revision}`), `GET /api/v1/invitaciones` (filtros `estado` efectivo y `rol`; salida sin `token_hash`), `POST /api/v1/invitaciones/{id}/reenviar` (200 o, si estaba `vencida` en la base, 201 con la invitación nueva), `POST /api/v1/invitaciones/aceptar` (201 con `Location: /api/v1/sesion`) y dos filas nuevas: `GET /api/v1/invitaciones/{id}` (A, `InvitacionSalida`) y `POST /api/v1/invitaciones/consultar` (Público (token), `token` en el cuerpo, `{correo, rol, empresa_nombre, invitada_por_nombre, vence_en}`, sin control).

- [ ] **Step 5: Ver que pasan**

Run: `uv run pytest apps/api/pruebas/cuentas/test_invitaciones.py apps/api/pruebas/cuentas/test_aceptar_invitacion.py apps/api/pruebas/cuentas/test_membresias.py apps/api/pruebas/cuentas/test_reautenticacion_equipo.py apps/api/pruebas/cuentas/test_carreras_equipo.py apps/api/pruebas/calidad/test_equipo.py -v && npm run prueba -w apps/web && uv run python -m abasto_api.contrato verificar && npm run tipos:api -w apps/web && git diff --exit-code apps/web/src/api/esquema.d.ts`
Expected: `73 passed`: `test_invitaciones.py` 32 (con 2 de asunto, 3 de Encargado sin sucursal, 2 de sucursales que no corresponden, 8 de roles por acción y 2 de invitaciones terminadas), `test_aceptar_invitacion.py` 15 (con 4 estados que ya no sirven y 2 estados de empresa), `test_membresias.py` 14 (con 3 casos de Encargado sin sucursal), `test_reautenticacion_equipo.py` 7 (con 2 y 2 vencidas), `test_carreras_equipo.py` 3 y `test_equipo.py` 2. Vitest con `Type Errors: no errors` y la prueba nueva en verde, `verificar` sin mensaje y el diff vacío.

- [ ] **Step 6: Verificación completa**

Run: `uv run python -m infra.ci.verificar_local`
Expected: todo en verde, incluidas la prueba de deriva y la de catálogo de funciones `SECURITY DEFINER` (la redefinición de `app.buscar_invitacion` conserva nombre, dueño, `search_path` y `EXECUTE`), la regla de sesiones (el cambio de contexto a mitad de transacción solo en `aceptar_invitacion`, que es una de las tres operaciones de 07 RF-BD-004.CA7, y en `crear_empresa` de la Tarea 10), `usos_de_plan_fuera_de_c6` (el conteo de membresías vive en `planes.py`), la de llamadas a error (cada `ErrorAbasto` sin texto por defecto lleva su mensaje de `equipo/mensajes.py`), la de igualdad de la matriz de permisos con su exportación y la del contrato al día. Las pantallas de usuarios e invitación y la demo con el límite de 2 usuarios son de las Tareas 16, 17 y 18; aquí basta la API.

- [ ] **Step 7: Commit**

```bash
git add apps/api/src/abasto_api/equipo apps/api/src/abasto_api/esquemas/equipo.py apps/api/src/abasto_api/rutas/invitaciones.py apps/api/src/abasto_api/rutas/membresias.py apps/api/src/abasto_api/planes.py apps/api/src/abasto_api/errores/catalogo.py apps/api/src/abasto_api/aplicacion.py apps/api/migraciones/versions apps/api/pruebas apps/api/openapi.json apps/web/src/api docs/requerimientos/01-plataforma-y-planes.md docs/requerimientos/07-modelo-de-datos-y-api.md
git commit -m "feat(api): invitaciones, aceptación y membresías con reautenticación y último Administrador"
```
