### Task 5: Espejos de Better Auth, funciones de puerta y comando de super-admin

**Revisión de Alembic (D43):** sí: `espejos_y_funciones_de_puerta` sobre la de la Tarea 4, con `app.sesion_vigente` ya con `usuario_id` (D33, decisión 5.11).

Cumple 07 RF-BD-026.CA2 (sin `tiene_2fa` desde Better Auth, C3), CA3, CA4, CA6 y CA7 (la parte de la base; la respuesta 403 `SIN_EMPRESA_ACTIVA` la arma la Tarea 8 con `app.empresas_del_usuario` y su prueba también nombra el CA); 07 RF-BD-007.CA1 a CA5; 06 RF-SEG-004.CA4; 06 RF-SEG-009.CA3 (la parte de la base; la ruta `POST /api/v1/registro` es de la Tarea 10), CA5 y CA6; 06 RF-SEG-033.CA5 (las funciones de B1: `app.revocar_sesiones_usuario`, `app.cambiar_nombre_usuario` y `app.borrar_cuenta_usuario`); 06 RF-PRU-001.CA5 (igualdad exacta, D14 de B0 y D22); 01 RF-ADM-001.CA1 (otorgar la marca; restablecer la 2FA del super-admin es de B10, C3), CA2 y CA5 (solo el registro de `super_admin.inicio_sesion`; exigir la 2FA está diferido a B10); 01 RF-PLAT-004.CA8; 01 RF-PLAT-007.CA2 (al registrarse; la aceptación posterior por la API es de la Tarea 10). 07 RF-BD-007.CA6 no se cumple aquí: `app.eliminar_datos_empresa_lote` es de B2 (D22, decisión 5.9).

Es la última de las Tareas 1 a 5: su revisión queda después de la de la Tarea 4, y ninguna otra tarea crea revisiones mientras corre (D43).

**Decisiones del plan de esta tarea** (cada una se suma a la tabla "Desviaciones y decisiones del plan" al unir el plan; aprueba el dueño de 07 salvo que se diga otra cosa):

- **5.1** Decisión del plan: `app.espejo_usuario` deja `usuario.tiene_2fa = false` siempre, porque sin el plugin `twoFactor` (C3) la columna `"twoFactorEnabled"` no existe en el DDL de la Tarea 1; la tarea corrige 07 RF-BD-026.CA2 citando C3 — por qué: copiar una columna que no existe rompe el disparador — costo si me equivoco: B10 cambia una línea del disparador con una revisión.
- **5.2** Decisión del plan: `app.espejo_usuario` aborta con SQLSTATE `P0001` y mensaje `SUPER_ADMIN_SOLO_POR_COMANDO` si una inserción trae `role = 'admin'` o una actualización cambia `role` hacia o desde `'admin'` y `session_user` no es `abasto_migraciones` — por qué: 07 RF-BD-026.CA6 y 06 RF-SEG-009.CA6 piden que solo el comando fije la marca, y `abasto_auth` tiene `UPDATE` sobre `better_auth."user"` (una web comprometida o una ruta mal cerrada podrían escribir `role`); con el disparador la base lo impide y no solo la lista de rutas — costo si me equivoco: una restauración que inserta `user` con `role = 'admin'` debe correr con `pg_restore --disable-triggers` (se anota en el runbook de B10).
- **5.3** Decisión del plan: el espejo copia `terminos_version` y `terminos_aceptados_en` de `better_auth."user"` al insertar, y al actualizar solo si esas dos columnas cambiaron en `user`; cuando copia una aceptación no nula escribe `usuario.terminos_aceptados` en `auditoria` (`empresa_id` nulo, `actor_tipo = 'usuario'`, `canal = 'web'`) — por qué: el registro manda la aceptación en los `additionalFields` de Better Auth (D29), pero la aceptación posterior la escribe la API en `abasto.usuario` (Tarea 10), y un cambio de nombre no debe pisarla — costo si me equivoco: si la web también escribe la aceptación posterior en `user`, queda una fila de auditoría por fuente; se corrige en el disparador.
- **5.4** Decisión del plan: `app.registrar_ingreso` corre `AFTER INSERT OR UPDATE OF "activeOrganizationId"` sobre `better_auth.session`. Al insertar una sesión fija siempre `usuario.ultimo_acceso_en = now()` y, si la sesión trae organización activa y la persona no es super-admin y tiene ahí una membresía `activa`, `empresa.ultima_actividad_en = now()`; al cambiar la organización activa (el selector y la activación después de entrar) fija solo la de la empresa nueva, y solo si su valor tiene más de `actividad_resolucion_minutos` (15). Si la persona es super-admin escribe `super_admin.inicio_sesion` con `detalle = {"resultado": "exitoso"}` — por qué: en Better Auth la sesión suele nacer sin organización y la web la activa enseguida con `set-active` (Tarea 14), y 07 RF-API-002.CA8 da la regla de resolución — costo si me equivoco: el cambio de `ultima_actividad_en` sube `empresa.revision` por `app.marcar_actualizacion`, así que un `PATCH /api/v1/empresa` con un `If-Match` leído antes de que otra persona entrara puede dar 412 `REVISION_DESACTUALIZADA` (la web relee y repite; Tarea 17).
- **5.5** Decisión del plan: `app.registrar_bloqueo_ingreso` corre `AFTER INSERT OR UPDATE OF intentos, bloqueado_hasta` sobre `better_auth.bloqueo_ingreso`. Si `bloqueado_hasta` pasa a un instante futuro, escribe `sesion.bloqueo_por_intentos` con `actor_tipo = 'sistema'`, `entidad = 'usuario'` y `detalle = {"intentos": <n>}`: una fila con `empresa_id` nulo si la persona es super-admin y una por cada empresa en que es Administrador activo. Si la persona es super-admin y `intentos` sube, escribe además `super_admin.inicio_sesion` con `detalle = {"resultado": "fallido", "intentos": <n>}`, `actor_tipo = 'sistema'` y `actor_usuario_id` nulo (06 RF-SEG-023.CA6 pide el exitoso y el fallido) — por qué: cada empresa ve en su auditoría el bloqueo de sus Administradores, y un intento fallido no es una acción del super-admin — costo si me equivoco: cambiar a quién se atribuye es una línea del disparador. El CA de bloqueo (06 RF-SEG-013.CA3) lo cierra la Tarea 14, que escribe `bloqueo_ingreso`.
- **5.6** Decisión del plan: `app.cambiar_nombre_usuario` exige `p_usuario_id = app.usuario_actual()`, y `app.revocar_sesiones_usuario` y `app.borrar_cuenta_usuario` exigen eso, o `app.es_plataforma()`, o `app.rol_actual() = 'sistema'`; si no, abortan con `P0001` `CONTEXTO_INVALIDO`. `app.cambiar_nombre_usuario` rechaza un nombre sin espacios sobrantes de menos de 2 o más de 80 caracteres con SQLSTATE `23514` — por qué: una función `SECURITY DEFINER` salta la RLS, y un error de la API no debe poder renombrar ni borrar a otra persona; la plataforma (B2, RF-ADM-045) y el borrado de una empresa (trabajador, sistema) sí las necesitan sobre otros — costo si me equivoco: si B2 necesita otra combinación, se cambia la condición en una revisión.
- **5.7** Decisión del plan: `app.borrar_cuenta_usuario` borra las filas de `better_auth.verification` cuyo `identifier` es el correo o termina en `:<correo>` (Better Auth usa formas como `reset-password:<token>`) o cuyo `value` es el id de la cuenta, las sesiones, las cuentas y el `user` (el espejo marca `eliminado_en` y desactiva las membresías), borra las filas de `preferencia_aviso` de la persona y deja `usuario.nombre = 'Usuario eliminado'` y `usuario.correo = 'eliminado-<usuario_id>@anonimo.abasto.invalid'` (único y válido para el dominio `abasto.correo`); devuelve `false` si el usuario no existe o ya estaba eliminado — por qué: 01 RF-PLAT-008.CA1 y 07 RF-BD-030.CA4; `.invalid` es un dominio reservado que nunca recibe correo — costo si me equivoco: cambiar el formato del correo anónimo es una línea, sin migrar datos (en la versión 1 no hay cuentas reales, C1).
- **5.8** Decisión del plan: los disparadores de puerta no tienen `EXECUTE` para ningún rol (07 §3.3.4 dice "(trigger)"): la revisión crea la función como `abasto_owner`, crea el disparador mientras `abasto_owner` todavía es dueño, y recién después la pasa a `abasto_puerta` con el ayudante `dar_a_la_puerta`, que da `CREATE` sobre `app` a `abasto_puerta` solo durante el `ALTER FUNCTION ... OWNER TO` y lo quita enseguida — por qué: `CREATE TRIGGER` exige `EXECUTE` a quien lo crea y `ALTER ... OWNER TO` exige que el dueño nuevo tenga `CREATE` en el esquema; así no queda ningún privilegio extra — costo si me equivoco: si la Tarea 2 ya dejó un ayudante equivalente para `app.es_super_admin`, se usa ese y `dar_a_la_puerta` no se crea (una línea en Desviaciones).
- **5.9** Decisión del plan: 07 RF-BD-007.CA6 (`app.eliminar_datos_empresa_lote`) y la parte de 01 RF-ADM-001.CA1 que restablece la 2FA del super-admin no se cierran en B1: la primera es de B2 (D22) y la segunda de B10 (C3). Las dos ya están en la tabla "Diferidos con motivo" del encabezado, y la cobertura asigna a esta tarea "07 RF-BD-007 (salvo CA6)" — por qué: la función y la 2FA no existen en B1 — costo si me equivoco: ninguno; la Tarea 18 lo detectaría con `test_cada_criterio_de_b1_tiene_prueba_o_diferido`.
- **5.11** Decisión del plan (D33, movida aquí desde la Tarea 8 en la revisión del plan): `app.sesion_vigente` devuelve también `usuario_id` (el `abasto.usuario.id` de ese `auth_user_id`, nulo si el usuario tiene `eliminado_en`) desde su primera versión, y esta tarea corrige en 07 §3.3.4 su fila ("… `reautenticado_en` y `usuario_id` (D33 del plan B1) …") — por qué: la Tarea 8 lo necesita para fijar el contexto (la RLS de `usuario` solo deja ver la fila del usuario del contexto) y, si lo agregara ella, crearía una revisión más fuera de las Tareas 1 a 5 y cambiaría una función de puerta que es de esta tarea — costo si me equivoco: si el dueño de 07 rechaza la columna, una función de puerta propia `app.usuario_de_sesion(p_sid text)` la reemplaza (una revisión y el cuerpo de `resolver_sesion` en la Tarea 8). Aprueba 07.
- **5.10** Decisión del plan: el comando `abasto-admin otorgar-super-admin` rechaza también una cuenta con una membresía `activa` o con `usuario.eliminado_en`, toma un candado consultivo de transacción (`pg_advisory_xact_lock(hashtext('abasto.otorgar_super_admin'))`) antes de contar, es idempotente (una cuenta que ya es super-admin no cambia ni se vuelve a auditar) y audita con `canal = 'script'`. Si `registrar_auditoria` de la Tarea 4 no recibe el canal, esta tarea le agrega el argumento con nombre `canal: str | None = None` (`None` = la regla de la Tarea 4) y lo anota en Desviaciones — por qué: 01 RF-ADM-001.CA4 prohíbe que un super-admin tenga membresías, el candado evita pasar `super_admin_max` con dos comandos a la vez, y 07 RF-BD-021 tiene `canal = 'script'` para esto — costo si me equivoco: bajo, el comando lo corre solo el fundador.

**Files:**
- Create: `apps/api/migraciones/versions/<AAAAMMDD_HHMM>_<rev>_espejos_y_funciones_de_puerta.py` (hija de la revisión de la Tarea 4; con el prefijo de su fecha de creación)
- Create: `apps/api/src/abasto_api/admin/__init__.py`, `apps/api/src/abasto_api/admin/comando.py`
- Create: `apps/api/pruebas/utiles_puerta.py`
- Create: `docs/runbooks/otorgar-super-admin.md`
- Modify: `apps/api/migraciones/utiles.py` (`dar_a_la_puerta`, decisión 5.8)
- Modify: `apps/api/src/abasto_api/bd/adaptador.py` (`crear_motor_de_comando`, `verificar_rol_de_comando`)
- Modify: `apps/api/src/abasto_api/auditoria/registro.py` (solo si hace falta el argumento `canal`, decisión 5.10)
- Modify: `apps/api/pyproject.toml` (`[project.scripts]`: `abasto-admin = "abasto_api.admin.comando:iniciar"`)
- Modify: `apps/api/pruebas/catalogo_bd.py` (`FUNCIONES_PENDIENTES`, `funciones_definer_faltantes`, `execute_de_puerta_indebido`)
- Modify: `apps/api/pruebas/utiles_especificacion.py` (`execute_de_funciones_puerta`)
- Modify: `infra/sql/matriz_grants.csv` (filas de `abasto_puerta`, y `EXECUTE` de `abasto_api` y `abasto_worker` sobre las funciones nuevas)
- Modify: `docs/requerimientos/07-modelo-de-datos-y-api.md`: §3.3.4 (filas de `app.registrar_ingreso()` y `app.registrar_bloqueo_ingreso()` con "(trigger)", citando D22; fila de `app.sesion_vigente` con `usuario_id`, D33 y decisión 5.11; en `app.borrar_cuenta_usuario`, "y 2FA" pasa a "(la 2FA, desde B10, C3)"); RF-BD-026.CA2 (`tiene_2fa` queda `false` hasta B10 por C3, y la copia de `terminos_version` y `terminos_aceptados_en` de la decisión 5.3); RF-BD-026.CA6 (el comando exige correo verificado, ninguna membresía activa y a lo más `super_admin_max` cuentas, y la base rechaza `role = 'admin'` fuera de `abasto_migraciones`, decisiones 5.2 y 5.10)
- Modify: `apps/api/pruebas/aislamiento/test_roles_y_privilegios.py` (igualdad exacta y `EXECUTE`)
- Test: `apps/api/pruebas/puerta/test_espejos.py`, `apps/api/pruebas/puerta/test_funciones_de_puerta.py`, `apps/api/pruebas/puerta/test_ingreso.py`, `apps/api/pruebas/admin/test_otorgar_super_admin.py`, `apps/api/pruebas/calidad/test_super_admin_solo_por_comando.py`

**Interfaces:**
- Consumes:
  - Tarea 1: el esquema `better_auth` con el DDL de la versión fijada y estas columnas (si la Tarea 1 encontró otros nombres, 07 RF-BD-026.CA8, se usan los de `apps/api/migraciones/datos/better_auth_<v>_esquema.sql`): `"user"` (`id`, `name`, `email`, `"emailVerified"`, `role`, `"createdAt"`, `"updatedAt"`, `terminos_version`, `terminos_aceptados_en`), `session` (`id`, `token`, `"userId"`, `"expiresAt"`, `"activeOrganizationId"`, `reautenticado_en`, `"createdAt"`, `"updatedAt"`), `account` (`id`, `"accountId"`, `"providerId"`, `"userId"`, `password`, `"createdAt"`, `"updatedAt"`), `verification` (`id`, `identifier`, `value`, `"expiresAt"`), `organization` (`id`, `name`, `slug`, `"createdAt"`), `member` (`id`, `"organizationId"`, `"userId"`, `role`, `"createdAt"`) y `bloqueo_ingreso` (`auth_user_id`, `intentos`, `bloqueado_hasta`).
  - Tarea 2: `app.fijar_contexto(p_empresa_id, p_usuario_id, p_rol, p_sucursal_ids, p_acceso_soporte_id, p_es_plataforma, p_actor_tipo, p_solicitud_id)`, `app.es_super_admin(p_usuario_id uuid)`, `abasto.usuario`, `abasto.empresa`, `app.validar_transicion`, `ContextoC7` y `sesion_de_plataforma(motor, contexto)` de `abasto_api/bd/adaptador.py`.
  - Tarea 3: `abasto.membresia`, `abasto.invitacion`, `abasto.acceso_soporte`, `abasto.preferencia_aviso`, `app.soporte_vigente()`, `app.exigir_administrador` y `app.validar_autorizacion_soporte`.
  - Tarea 4: `abasto.auditoria`, `Accion` de `abasto_api/auditoria/acciones.py` (con `usuario.super_admin_otorgado`, `usuario.terminos_aceptados`, `super_admin.inicio_sesion` y `sesion.bloqueo_por_intentos`) y `registrar_auditoria(sesion, accion, entidad, entidad_id, antes, despues, detalle)` de `abasto_api/auditoria/registro.py`.
  - B0: las fixtures `base_desechable`, `conexion_migrada` y `conexion_desechable`, `UrlsBase` (`admin`, `migraciones`, `api`, `trabajador`, `auth`); de `catalogo_bd.py`, `Hallazgo`, `funciones_definer_indebidas`, `leer_matriz` y `ROLES_COMPARADOS`; `funciones_puerta` y `tabla_markdown` de `utiles_especificacion.py`; `RUTA_07` y `RAIZ_REPO` de `infra.rutas`; `url_sqlalchemy` de `abasto_api/url_conexion.py`; `leer_claves_plataforma`, `fabrica_de_bucle` y `ErrorRolIndebido` de `abasto_api/bd/adaptador.py`; la clave `super_admin_max` (2) y `actividad_resolucion_minutos` (15) sembradas en `configuracion_plataforma`.
- Produces:
  - Disparadores de puerta (todos `RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = ''`, dueños `abasto_puerta`, sin `EXECUTE` para nadie): `app.espejo_usuario()` en `user_espejo_usuario AFTER INSERT OR UPDATE OR DELETE ON better_auth."user" FOR EACH ROW`; `app.espejo_organizacion()` en `empresa_espejo_organizacion AFTER INSERT OR UPDATE OF nombre_fantasia, estado ON abasto.empresa FOR EACH ROW`; `app.espejo_miembro()` en `membresia_espejo_miembro AFTER INSERT OR UPDATE OF rol, estado OR DELETE ON abasto.membresia FOR EACH ROW`; `app.registrar_ingreso()` en `session_registrar_ingreso AFTER INSERT OR UPDATE OF "activeOrganizationId" ON better_auth.session FOR EACH ROW`; `app.registrar_bloqueo_ingreso()` en `bloqueo_ingreso_registrar AFTER INSERT OR UPDATE OF intentos, bloqueado_hasta ON better_auth.bloqueo_ingreso FOR EACH ROW`.
  - Funciones de puerta (todas `SECURITY DEFINER SET search_path = ''`, dueñas `abasto_puerta`, `EXECUTE` revocado a `PUBLIC` y otorgado solo a los roles indicados):
    - `app.sesion_vigente(p_sid text) RETURNS TABLE (auth_user_id text, organizacion_activa_id text, expira_en timestamptz, reautenticado_en timestamptz, usuario_id uuid) LANGUAGE sql STABLE` → `abasto_api` (`usuario_id` por D33, decisión 5.11).
    - `app.empresas_del_usuario(p_usuario_id uuid) RETURNS TABLE (empresa_id uuid, nombre_fantasia text, estado text, rol text) LANGUAGE sql STABLE`, ordenada por `nombre_fantasia` e `id` → `abasto_api`.
    - `app.buscar_invitacion(p_token_hash text) RETURNS TABLE (invitacion_id uuid, empresa_id uuid, correo abasto.correo, rol text) LANGUAGE sql STABLE` → `abasto_api`.
    - `app.resolver_acceso_soporte(p_acceso_id uuid, p_usuario_id uuid) RETURNS TABLE (empresa_id uuid, alcance text, vence_en timestamptz) LANGUAGE sql VOLATILE` → `abasto_api`.
    - `app.preferencias_correo(p_evento text, p_usuario_ids uuid[]) RETURNS TABLE (usuario_id uuid, por_correo boolean) LANGUAGE sql STABLE` → `abasto_api`, `abasto_worker`.
    - `app.cambiar_nombre_usuario(p_usuario_id uuid, p_nombre text) RETURNS void LANGUAGE plpgsql VOLATILE` → `abasto_api`.
    - `app.revocar_sesiones_usuario(p_usuario_id uuid) RETURNS integer LANGUAGE plpgsql VOLATILE` (sesiones borradas) → `abasto_api`.
    - `app.borrar_cuenta_usuario(p_usuario_id uuid) RETURNS boolean LANGUAGE plpgsql VOLATILE` → `abasto_api`, `abasto_worker`.
  - `apps/api/migraciones/utiles.py`: `dar_a_la_puerta(conexion: sqlalchemy.engine.Connection, firmas: Sequence[str]) -> None` (cada firma como `app.sesion_vigente(text)`: `RESET ROLE`, `GRANT CREATE ON SCHEMA app TO abasto_puerta`, `ALTER FUNCTION <firma> OWNER TO abasto_puerta`, `REVOKE EXECUTE ON FUNCTION <firma> FROM PUBLIC`, `REVOKE CREATE ON SCHEMA app FROM abasto_puerta` y `SET ROLE abasto_owner`).
  - `abasto_api/bd/adaptador.py`: `crear_motor_de_comando(url_migraciones: str) -> AsyncEngine` (`NullPool`, `connect_timeout = ESPERA_CONEXION_SEGUNDOS`) y `async def verificar_rol_de_comando(motor: AsyncEngine) -> None` (lanza `ErrorRolIndebido` si `session_user` no es `abasto_migraciones`). Es el único lugar de `abasto_api` que abre esa conexión; la API y el trabajador no lo llaman.
  - `abasto_api/admin/comando.py`: `@dataclass(frozen=True) class ResultadoOtorgamiento: usuario_id: UUID; correo: str; ya_lo_era: bool; total: int; maximo: int`; `class ErrorOtorgamiento(Exception)` con `codigo: Literal["CUENTA_NO_EXISTE", "CORREO_NO_VERIFICADO", "CUENTA_ELIMINADA", "TIENE_MEMBRESIAS", "SUPER_ADMIN_MAX"]` y `mensaje: str`; `async def otorgar_super_admin(url_migraciones: str, correo: str) -> ResultadoOtorgamiento`; `def principal(argv: Sequence[str] | None = None, entorno: Mapping[str, str] = os.environ) -> int` (0 listo o ya lo era, 1 rechazo, 2 uso o rol indebido); `def iniciar() -> None` (`sys.exit(principal())`, punto de entrada `abasto-admin`).
  - `apps/api/pruebas/catalogo_bd.py`: `FUNCIONES_PENDIENTES: Mapping[str, str]` (nombre → bloque que la crea, exactamente la lista de D22: `app.auditoria_soporte_resumen`, `app.administradores_de_empresa`, `app.buscar_usuario_por_correo`, `app.bloquear_usuario`, `app.cambiar_correo_usuario` y `app.eliminar_datos_empresa_lote` → `"B2"`; `app.empresas_para_mantencion`, `app.purgar_idempotencia`, `app.purgar_auditoria` y `app.purgar_better_auth` → `"B3"`; `app.restablecer_segundo_factor` → `"B10"`); `funciones_definer_faltantes(con, esperadas: set[str]) -> list[Hallazgo]` (regla `definer_faltante`); `execute_de_puerta_indebido(con, esperado: Mapping[str, frozenset[str]]) -> list[Hallazgo]` (reglas `execute_indebido` y `execute_faltante`, objeto `<función>:<rol>`; mira `abasto_api`, `abasto_worker`, `abasto_auth`, `abasto_respaldo` y `PUBLIC`, este último con `aclexplode(proacl)` y contando `proacl` nulo como `EXECUTE` para `PUBLIC`; las funciones que no están en la base no dan hallazgo, eso lo dice `funciones_definer_faltantes`).
  - `apps/api/pruebas/utiles_especificacion.py`: `execute_de_funciones_puerta(ruta_07: Path) -> dict[str, frozenset[str]]` (la columna EXECUTE de 07 §3.3.4: los roles entre comillas invertidas; "(trigger)" da `frozenset()`).
  - `apps/api/pruebas/utiles_puerta.py` (la Tarea 8 los reusa en `utiles_auth.py`):
    - `INSTANTE_TERMINOS = datetime(2026, 11, 2, 10, 0, tzinfo=ZoneInfo("America/Santiago"))` y `INSTANTE_REAUTENTICACION = datetime(2026, 11, 2, 10, 5, tzinfo=ZoneInfo("America/Santiago"))`.
    - `@dataclass(frozen=True) class Conexiones: admin; migraciones; api; trabajador; auth` (todas `psycopg.Connection[Any]` con `autocommit=True` sobre `base_desechable`) y la fixture `conexiones(base_desechable) -> Iterator[Conexiones]`, que las cierra al terminar. `admin` (`postgres`) solo prepara datos; lo que la prueba comprueba lo hace el rol que corresponde.
    - `insertar_usuario_ba(auth, correo: str, *, nombre: str = "Ana Prueba", verificado: bool = True, terminos_version: str | None = "1", terminos_aceptados_en: datetime | None = INSTANTE_TERMINOS) -> str` (como `abasto_auth`, igual que Better Auth: `id = uuid4().hex`; devuelve el `id`).
    - `usuario_por_auth(con, auth_user_id: str) -> SimpleNamespace` y `usuario_por_id(con, usuario_id: UUID) -> SimpleNamespace` (todas las columnas de `abasto.usuario`).
    - `marcar_super_admin(migraciones, auth_user_id: str) -> None` (`UPDATE better_auth."user" SET role = 'admin'` con la conexión de `abasto_migraciones`, la única que la decisión 5.2 deja pasar).
    - `fijar_contexto(con, *, empresa_id: UUID | None = None, usuario_id: UUID | None = None, rol: str = "sistema", es_plataforma: bool = False, actor_tipo: str = "sistema", acceso_soporte_id: UUID | None = None, sucursal_ids: str = "todas") -> None` (`SELECT app.fijar_contexto(...)` con parámetros enlazados y `p_solicitud_id = uuid4()`; se llama dentro de `with con.transaction():`).
    - `crear_empresa(admin, nombre: str, administrador_id: UUID, *, estado: str = "activa") -> UUID` (en una transacción con contexto `sistema` de esa empresa: inserta `empresa` en `activa` y la membresía `administrador` de `administrador_id`; con `estado = "suspendida"` la pasa a `suspendida` con `motivo_suspension = 'pedido_del_cliente'`; con `"eliminada"`, por `por_eliminar` con `estado_antes_de_eliminar = 'activa'`).
    - `agregar_membresia(admin, empresa_id: UUID, usuario_id: UUID, rol: str) -> UUID` y `desactivar_membresia(admin, membresia_id: UUID) -> None`.
    - `insertar_sesion_ba(auth, auth_user_id: str, *, organizacion: UUID | None = None, expira_en: datetime | None = None, reautenticado_en: datetime | None = None) -> str` (`expira_en` por defecto, `now() + 7 días`; `token = secrets.token_urlsafe(32)`; devuelve el `id`).
    - `insertar_invitacion(admin, empresa_id: UUID, correo: str, *, token_hash: str, rol: str = "comprador", estado: str = "pendiente", vence_en: datetime | None = None) -> UUID` (inserta `pendiente` y, si `estado` es otro, la pasa por `transicion_permitida`).
    - `insertar_acceso_soporte(admin, empresa_id: UUID, *, autorizado_por: UUID, solicitado_por: UUID | None, estado: str = "autorizado", vence_en: datetime | None = None, alcance: str = "lectura") -> UUID` (con `solicitado_por`, inserta `solicitado` con contexto de plataforma y lo autoriza con el contexto de Administrador que exige `app.validar_autorizacion_soporte`; sin `solicitado_por`, autorización directa; después fija `vence_en` si se pidió y pasa a `estado` si no es `autorizado`).
    - `auditoria_de(con, accion: str) -> list[SimpleNamespace]` (filas de `abasto.auditoria` con esa acción, por `instante`).
    - `CORREO_ANONIMO = "eliminado-{usuario_id}@anonimo.abasto.invalid"` (decisión 5.7).

- [ ] **Step 1: Escribir las pruebas de los espejos que fallan**

`apps/api/pruebas/puerta/test_espejos.py`:

```python
@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA2", "RF-PLAT-007.CA2")
def test_espejo_usuario_crea_usuario_con_correo_en_minusculas(conexiones) -> None:
    auth_id = insertar_usuario_ba(conexiones.auth, "Ana.Compras@Abasto.TEST", nombre="Ana Compras")
    u = usuario_por_auth(conexiones.admin, auth_id)
    assert (u.correo, u.nombre, u.es_super_admin, u.tiene_2fa, u.terminos_version, u.terminos_aceptados_en, u.eliminado_en) == (
        "ana.compras@abasto.test", "Ana Compras", False, False, "1", INSTANTE_TERMINOS, None)

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA2", "RF-PLAT-007.CA2")
def test_aceptar_terminos_al_registrarse_queda_en_auditoria(conexiones) -> None:
    u = usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, "beto@abasto.test"))
    [fila] = auditoria_de(conexiones.admin, "usuario.terminos_aceptados")
    assert (fila.empresa_id, fila.actor_tipo, fila.actor_usuario_id, fila.entidad, fila.entidad_id, fila.canal) == (
        None, "usuario", u.id, "usuario", u.id, "web")
    assert (fila.despues["id"], fila.despues["terminos_version"]) == (str(u.id), "1")
    assert datetime.fromisoformat(fila.despues["terminos_aceptados_en"]) == INSTANTE_TERMINOS

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA2")
def test_usuario_sin_terminos_no_audita(conexiones) -> None:
    auth_id = insertar_usuario_ba(conexiones.auth, "google@abasto.test", terminos_version=None, terminos_aceptados_en=None)
    assert usuario_por_auth(conexiones.admin, auth_id).terminos_version is None
    assert auditoria_de(conexiones.admin, "usuario.terminos_aceptados") == []

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA2", "RF-PLAT-007.CA2")
def test_espejo_no_pisa_terminos_aceptados_por_la_api(conexiones) -> None:
    auth_id = insertar_usuario_ba(conexiones.auth, "carla@abasto.test")
    conexiones.admin.execute("UPDATE abasto.usuario SET terminos_version = '2', terminos_aceptados_en = '2026-12-01T09:00:00-03:00' WHERE auth_user_id = %s", (auth_id,))
    conexiones.auth.execute('UPDATE better_auth."user" SET name = %s, "updatedAt" = now() WHERE id = %s', ("Carla Bodega", auth_id))
    u = usuario_por_auth(conexiones.admin, auth_id)
    assert (u.nombre, u.terminos_version) == ("Carla Bodega", "2")

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA2", "RF-BD-026.CA4")
def test_borrar_user_marca_eliminado_y_desactiva_membresias(conexiones) -> None:
    ana = usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, "ana@abasto.test"))
    beto_auth = insertar_usuario_ba(conexiones.auth, "beto@abasto.test")
    empresa = crear_empresa(conexiones.admin, "Ferretería Prueba Uno SpA", ana.id)
    membresia = agregar_membresia(conexiones.admin, empresa, usuario_por_auth(conexiones.admin, beto_auth).id, "comprador")
    conexiones.admin.execute('DELETE FROM better_auth."user" WHERE id = %s', (beto_auth,))
    assert usuario_por_auth(conexiones.admin, beto_auth).eliminado_en is not None
    assert conexiones.admin.execute("SELECT estado, desactivada_en IS NOT NULL FROM abasto.membresia WHERE id = %s", (membresia,)).fetchone() == ("desactivada", True)
    assert conexiones.admin.execute("SELECT count(*) FROM better_auth.member WHERE id = %s", (str(membresia),)).fetchone() == (0,)

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA6", "RF-SEG-009.CA6", "RF-ADM-001.CA2")
@pytest.mark.parametrize("caso", ["web_actualiza", "admin_actualiza", "web_inserta"])
def test_rol_admin_solo_con_el_rol_de_migraciones(conexiones, caso: str) -> None:
    auth_id = insertar_usuario_ba(conexiones.auth, "dani@abasto.test")
    con = conexiones.admin if caso == "admin_actualiza" else conexiones.auth
    sentencia = (
        ('INSERT INTO better_auth."user" (id, name, email, "emailVerified", role, "createdAt", "updatedAt") VALUES (%s, %s, %s, true, %s, now(), now())', (uuid4().hex, "Eva", "eva@abasto.test", "admin"))
        if caso == "web_inserta" else ('UPDATE better_auth."user" SET role = %s WHERE id = %s', ("admin", auth_id))
    )
    with pytest.raises(psycopg.errors.RaiseException, match="SUPER_ADMIN_SOLO_POR_COMANDO"):
        con.execute(*sentencia)
    assert usuario_por_auth(conexiones.admin, auth_id).es_super_admin is False
    assert conexiones.admin.execute("SELECT count(*) FROM abasto.usuario WHERE correo = 'eva@abasto.test'").fetchone() == (0,)

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA3", "RF-SEG-009.CA3")
def test_empresa_creada_por_la_api_tiene_su_organizacion(conexiones) -> None:
    empresa_id = uuid4()
    with conexiones.api.transaction():
        fijar_contexto(conexiones.api, empresa_id=empresa_id)
        conexiones.api.execute("INSERT INTO abasto.empresa (id, nombre_fantasia) VALUES (%s, %s)", (empresa_id, "Ferretería Prueba Uno SpA"))
    assert conexiones.admin.execute("SELECT id, slug, name FROM better_auth.organization").fetchall() == [
        (str(empresa_id), str(empresa_id), "Ferretería Prueba Uno SpA")]

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA3")
def test_organizacion_sigue_el_nombre_y_se_borra_al_eliminar(conexiones) -> None:
    ana = usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, "ana@abasto.test"))
    empresa = crear_empresa(conexiones.admin, "Ferretería Prueba Uno SpA", ana.id)
    conexiones.admin.execute("UPDATE abasto.empresa SET nombre_fantasia = 'Ferretería Prueba Dos SpA' WHERE id = %s", (empresa,))
    assert conexiones.admin.execute("SELECT name FROM better_auth.organization WHERE id = %s", (str(empresa),)).fetchone() == ("Ferretería Prueba Dos SpA",)
    otra = crear_empresa(conexiones.admin, "Repuestos Prueba Tres SpA", ana.id, estado="eliminada")
    assert conexiones.admin.execute('SELECT count(*) FROM better_auth.organization WHERE id = %s', (str(otra),)).fetchone() == (0,)
    assert conexiones.admin.execute('SELECT count(*) FROM better_auth.member WHERE "organizationId" = %s', (str(otra),)).fetchone() == (0,)

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA4", "RF-SEG-009.CA3")
def test_membresia_activa_tiene_su_miembro_y_desactivada_no(conexiones) -> None:
    ana = usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, "ana@abasto.test"))
    beto_auth = insertar_usuario_ba(conexiones.auth, "beto@abasto.test")
    empresa = crear_empresa(conexiones.admin, "Ferretería Prueba Uno SpA", ana.id)
    m = agregar_membresia(conexiones.admin, empresa, usuario_por_auth(conexiones.admin, beto_auth).id, "comprador")
    consulta = 'SELECT id, "organizationId", "userId", role FROM better_auth.member WHERE id = %s'
    assert conexiones.admin.execute(consulta, (str(m),)).fetchall() == [(str(m), str(empresa), beto_auth, "comprador")]
    conexiones.admin.execute("UPDATE abasto.membresia SET rol = 'administrador' WHERE id = %s", (m,))
    assert conexiones.admin.execute(consulta, (str(m),)).fetchone()[3] == "administrador"
    desactivar_membresia(conexiones.admin, m)
    assert conexiones.admin.execute(consulta, (str(m),)).fetchall() == []
    conexiones.admin.execute("UPDATE abasto.membresia SET estado = 'activa', desactivada_en = NULL WHERE id = %s", (m,))
    assert len(conexiones.admin.execute(consulta, (str(m),)).fetchall()) == 1
    conexiones.admin.execute("DELETE FROM abasto.membresia WHERE id = %s", (m,))
    assert conexiones.admin.execute(consulta, (str(m),)).fetchall() == []

ACCIONES_DE_LA_PUERTA = {"usuario.terminos_aceptados", "super_admin.inicio_sesion", "sesion.bloqueo_por_intentos"}

@pytest.mark.criterio("RF-BD-007.CA1")
def test_acciones_de_los_disparadores_estan_en_el_catalogo() -> None:
    [revision] = (RUTA_MIGRACIONES / "versions").glob("*_espejos_y_funciones_de_puerta.py")
    assert set(re.findall(r"'([a-z_]+\.[a-z0-9_]+)'", revision.read_text(encoding="utf-8"))) == ACCIONES_DE_LA_PUERTA
    assert ACCIONES_DE_LA_PUERTA <= {a.value for a in Accion}
```

- [ ] **Step 2: Escribir las pruebas de las funciones de puerta y del ingreso que fallan**

`apps/api/pruebas/puerta/test_funciones_de_puerta.py`:

```python
@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-009.CA5", "RF-BD-007.CA1")
def test_sesion_vigente_entrega_solo_cinco_columnas(conexiones) -> None:
    ana_auth = insertar_usuario_ba(conexiones.auth, "ana@abasto.test")
    ana = usuario_por_auth(conexiones.admin, ana_auth)
    empresa = crear_empresa(conexiones.admin, "Ferretería Prueba Uno SpA", ana.id)
    sid = insertar_sesion_ba(conexiones.auth, ana_auth, organizacion=empresa, reautenticado_en=INSTANTE_REAUTENTICACION)
    cursor = conexiones.api.execute("SELECT * FROM app.sesion_vigente(%s)", (sid,))
    assert [c.name for c in cursor.description] == ["auth_user_id", "organizacion_activa_id", "expira_en", "reautenticado_en", "usuario_id"]
    auth_user_id, organizacion, _, reautenticado_en, usuario_id = cursor.fetchone()
    assert (auth_user_id, organizacion, reautenticado_en, usuario_id) == (ana_auth, str(empresa), INSTANTE_REAUTENTICACION, ana.id)

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-009.CA5")
def test_sesion_vencida_o_inexistente_da_0_filas(conexiones) -> None:
    ana_auth = insertar_usuario_ba(conexiones.auth, "ana@abasto.test")
    vencida = insertar_sesion_ba(conexiones.auth, ana_auth, expira_en=datetime.now(UTC) - timedelta(minutes=1))
    for sid in (vencida, "no-existe"):
        assert conexiones.api.execute("SELECT * FROM app.sesion_vigente(%s)", (sid,)).fetchall() == []

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-009.CA5")
@pytest.mark.parametrize("rol", ["api", "trabajador"])
@pytest.mark.parametrize("tabla", ["user", "session", "account", "verification", "organization", "member", "jwks", "bloqueo_ingreso"])
def test_api_y_trabajador_no_leen_better_auth(conexiones, rol: str, tabla: str) -> None:
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        getattr(conexiones, rol).execute(f'SELECT 1 FROM better_auth."{tabla}" LIMIT 1')

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA7", "RF-BD-007.CA5")
def test_empresas_del_usuario_ignora_miembros_que_better_auth_aun_tenga(conexiones) -> None:
    ana_auth = insertar_usuario_ba(conexiones.auth, "ana@abasto.test")
    ana = usuario_por_auth(conexiones.admin, ana_auth)
    otro = usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, "otro@abasto.test"))
    uno = crear_empresa(conexiones.admin, "Ferretería Prueba Uno SpA", ana.id)
    dos = crear_empresa(conexiones.admin, "Distribuidora Prueba Dos SpA", otro.id, estado="suspendida")
    agregar_membresia(conexiones.admin, dos, ana.id, "comprador")
    tres = crear_empresa(conexiones.admin, "Repuestos Prueba Tres SpA", otro.id)
    desactivar_membresia(conexiones.admin, agregar_membresia(conexiones.admin, tres, ana.id, "comprador"))
    conexiones.admin.execute('INSERT INTO better_auth.member (id, "organizationId", "userId", role, "createdAt") VALUES (%s, %s, %s, %s, now())', (uuid4().hex, str(tres), ana_auth, "comprador"))
    cuatro = crear_empresa(conexiones.admin, "Bodega Prueba Cuatro SpA", otro.id)
    agregar_membresia(conexiones.admin, cuatro, ana.id, "comprador")
    conexiones.admin.execute("UPDATE abasto.empresa SET estado = 'por_eliminar', estado_antes_de_eliminar = 'activa', eliminacion_programada_en = now() WHERE id = %s", (cuatro,))
    conexiones.admin.execute("UPDATE abasto.empresa SET estado = 'eliminada', eliminacion_programada_en = NULL, eliminada_en = now() WHERE id = %s", (cuatro,))
    cursor = conexiones.api.execute("SELECT * FROM app.empresas_del_usuario(%s)", (ana.id,))
    assert [c.name for c in cursor.description] == ["empresa_id", "nombre_fantasia", "estado", "rol"]
    assert cursor.fetchall() == [(dos, "Distribuidora Prueba Dos SpA", "suspendida", "comprador"), (uno, "Ferretería Prueba Uno SpA", "activa", "administrador")]

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-007.CA3")
def test_buscar_invitacion_devuelve_la_pendiente_vigente(conexiones) -> None:
    ana = usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, "ana@abasto.test"))
    empresa = crear_empresa(conexiones.admin, "Ferretería Prueba Uno SpA", ana.id)
    invitacion = insertar_invitacion(conexiones.admin, empresa, "eva@abasto.test", token_hash=sha256(b"vigente").hexdigest())
    assert conexiones.api.execute("SELECT * FROM app.buscar_invitacion(%s)", (sha256(b"vigente").hexdigest(),)).fetchall() == [
        (invitacion, empresa, "eva@abasto.test", "comprador")]

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-007.CA3")
@pytest.mark.parametrize("caso", ["revocada", "vencida", "pendiente_vencida", "inexistente"])
def test_buscar_invitacion_no_distingue_otros_estados(conexiones, caso: str) -> None:
    ana = usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, "ana@abasto.test"))
    empresa = crear_empresa(conexiones.admin, "Ferretería Prueba Uno SpA", ana.id)
    token_hash = sha256(caso.encode()).hexdigest()
    if caso == "pendiente_vencida":
        insertar_invitacion(conexiones.admin, empresa, "eva@abasto.test", token_hash=token_hash, vence_en=datetime.now(UTC) - timedelta(minutes=1))
    elif caso != "inexistente":
        insertar_invitacion(conexiones.admin, empresa, "eva@abasto.test", token_hash=token_hash, estado=caso)
    assert conexiones.api.execute("SELECT * FROM app.buscar_invitacion(%s)", (token_hash,)).fetchall() == []
```

Para el acceso de soporte, una fixture `soporte(conexiones) -> SimpleNamespace` deja la empresa "Ferretería Prueba Uno SpA" (`soporte.empresa`) con su Administradora `soporte.ana` (membresía `soporte.membresia_ana`), el super-admin `soporte.sa` (`marcar_super_admin`) y `soporte.vence = datetime.now(UTC) + timedelta(hours=2)`:

```python
@pytest.mark.bd
@pytest.mark.criterio("RF-BD-007.CA4")
def test_resolver_acceso_soporte_autorizado(conexiones, soporte) -> None:
    acceso = insertar_acceso_soporte(conexiones.admin, soporte.empresa, autorizado_por=soporte.ana.id, solicitado_por=soporte.sa.id, vence_en=soporte.vence)
    assert conexiones.api.execute("SELECT * FROM app.resolver_acceso_soporte(%s, %s)", (acceso, soporte.sa.id)).fetchall() == [(soporte.empresa, "lectura", soporte.vence)]

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-007.CA4")
@pytest.mark.parametrize("caso", ["vencido", "revocado", "otro_usuario", "directa_sin_super_admin", "administrador_desactivado"])
def test_resolver_acceso_soporte_rechaza(conexiones, soporte, caso: str) -> None:
    datos = {"autorizado_por": soporte.ana.id, "solicitado_por": soporte.sa.id, "vence_en": soporte.vence}
    pide = soporte.sa.id
    if caso == "vencido":
        datos["vence_en"] = datetime.now(UTC) - timedelta(minutes=1)
    elif caso == "revocado":
        datos["estado"] = "revocado"
    elif caso == "otro_usuario":
        pide = soporte.ana.id
    elif caso == "directa_sin_super_admin":
        datos["solicitado_por"], pide = None, soporte.ana.id
    acceso = insertar_acceso_soporte(conexiones.admin, soporte.empresa, **datos)
    if caso == "administrador_desactivado":
        otra = usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, "otra@abasto.test"))
        agregar_membresia(conexiones.admin, soporte.empresa, otra.id, "administrador")
        desactivar_membresia(conexiones.admin, soporte.membresia_ana)
    assert conexiones.api.execute("SELECT * FROM app.resolver_acceso_soporte(%s, %s)", (acceso, pide)).fetchall() == []

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-007.CA4")
def test_resolver_acceso_soporte_directo_del_super_admin(conexiones, soporte) -> None:
    acceso = insertar_acceso_soporte(conexiones.admin, soporte.empresa, autorizado_por=soporte.ana.id, solicitado_por=None, vence_en=soporte.vence)
    assert len(conexiones.api.execute("SELECT * FROM app.resolver_acceso_soporte(%s, %s)", (acceso, soporte.sa.id)).fetchall()) == 1

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-007.CA1")
def test_preferencias_correo_solo_de_miembros_de_la_empresa_del_contexto(conexiones) -> None:
    ana, beto, carla = (usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, f"{n}@abasto.test")) for n in ("ana", "beto", "carla"))
    uno = crear_empresa(conexiones.admin, "Ferretería Prueba Uno SpA", ana.id)
    agregar_membresia(conexiones.admin, uno, beto.id, "comprador")
    crear_empresa(conexiones.admin, "Distribuidora Prueba Dos SpA", carla.id)
    for usuario, por_correo in ((ana, False), (beto, True), (carla, True)):
        conexiones.admin.execute("INSERT INTO abasto.preferencia_aviso (usuario_id, evento, por_correo) VALUES (%s, 'invitacion.aceptada', %s)", (usuario.id, por_correo))
    with conexiones.trabajador.transaction():
        fijar_contexto(conexiones.trabajador, empresa_id=uno)
        filas = conexiones.trabajador.execute("SELECT * FROM app.preferencias_correo('invitacion.aceptada', %s)", ([ana.id, beto.id, carla.id],)).fetchall()
    assert set(filas) == {(ana.id, False), (beto.id, True)}

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-007.CA1")
def test_preferencias_correo_en_plataforma_solo_de_super_admins(conexiones) -> None:
    sa_auth = insertar_usuario_ba(conexiones.auth, "fundador@abasto.test")
    marcar_super_admin(conexiones.migraciones, sa_auth)
    sa, ana = usuario_por_auth(conexiones.admin, sa_auth), usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, "ana@abasto.test"))
    for usuario in (sa, ana):
        conexiones.admin.execute("INSERT INTO abasto.preferencia_aviso (usuario_id, evento, por_correo) VALUES (%s, 'empresa.creada', true)", (usuario.id,))
    with conexiones.api.transaction():
        fijar_contexto(conexiones.api, usuario_id=sa.id, rol="plataforma", es_plataforma=True, actor_tipo="super_admin")
        assert conexiones.api.execute("SELECT * FROM app.preferencias_correo('empresa.creada', %s)", ([sa.id, ana.id],)).fetchall() == [(sa.id, True)]

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-033.CA5")
def test_cambiar_nombre_toca_solo_el_nombre(conexiones) -> None:
    ana_auth = insertar_usuario_ba(conexiones.auth, "ana@abasto.test")
    ana = usuario_por_auth(conexiones.admin, ana_auth)
    fila = """SELECT to_jsonb(u) - ARRAY['name', 'updatedAt'] FROM better_auth."user" u WHERE id = %s"""
    antes = conexiones.admin.execute(fila, (ana_auth,)).fetchone()
    with conexiones.api.transaction():
        fijar_contexto(conexiones.api, usuario_id=ana.id, rol="usuario", actor_tipo="usuario")
        conexiones.api.execute("SELECT app.cambiar_nombre_usuario(%s, %s)", (ana.id, "Ana María Compras"))
    assert conexiones.admin.execute(fila, (ana_auth,)).fetchone() == antes
    assert usuario_por_auth(conexiones.admin, ana_auth).nombre == "Ana María Compras"

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-033.CA5")
@pytest.mark.parametrize("nombre", ["A", "x" * 81])
def test_cambiar_nombre_fuera_de_largo(conexiones, nombre: str) -> None:
    ana = usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, "ana@abasto.test"))
    with pytest.raises(psycopg.errors.CheckViolation), conexiones.api.transaction():
        fijar_contexto(conexiones.api, usuario_id=ana.id, rol="usuario", actor_tipo="usuario")
        conexiones.api.execute("SELECT app.cambiar_nombre_usuario(%s, %s)", (ana.id, nombre))

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-033.CA5")
def test_revocar_sesiones_borra_solo_las_de_esa_persona(conexiones) -> None:
    ana_auth, beto_auth = (insertar_usuario_ba(conexiones.auth, c) for c in ("ana@abasto.test", "beto@abasto.test"))
    ana = usuario_por_auth(conexiones.admin, ana_auth)
    for auth_id in (ana_auth, ana_auth, beto_auth):
        insertar_sesion_ba(conexiones.auth, auth_id)
    with conexiones.api.transaction():
        fijar_contexto(conexiones.api, usuario_id=ana.id, rol="usuario", actor_tipo="usuario")
        assert conexiones.api.execute("SELECT app.revocar_sesiones_usuario(%s)", (ana.id,)).fetchone() == (2,)
    assert conexiones.admin.execute('SELECT "userId" FROM better_auth.session').fetchall() == [(beto_auth,)]

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-033.CA5")
def test_borrar_cuenta_borra_better_auth_y_anonimiza(conexiones) -> None:
    ana = usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, "ana@abasto.test"))
    beto_auth = insertar_usuario_ba(conexiones.auth, "beto@abasto.test")
    beto = usuario_por_auth(conexiones.admin, beto_auth)
    empresa = crear_empresa(conexiones.admin, "Ferretería Prueba Uno SpA", ana.id)
    membresia = agregar_membresia(conexiones.admin, empresa, beto.id, "comprador")
    insertar_sesion_ba(conexiones.auth, beto_auth)
    conexiones.auth.execute('INSERT INTO better_auth.account (id, "accountId", "providerId", "userId", password, "createdAt", "updatedAt") VALUES (%s, %s, %s, %s, %s, now(), now())', (uuid4().hex, beto_auth, "credential", beto_auth, "hash-sintetico"))
    conexiones.auth.execute('INSERT INTO better_auth.verification (id, identifier, value, "expiresAt") VALUES (%s, %s, %s, now() + interval \'1 day\')', (uuid4().hex, "beto@abasto.test", "valor-sintetico"))
    conexiones.admin.execute("INSERT INTO abasto.preferencia_aviso (usuario_id, evento, por_correo) VALUES (%s, 'invitacion.aceptada', true)", (beto.id,))
    with conexiones.api.transaction():
        fijar_contexto(conexiones.api, usuario_id=beto.id, rol="usuario", actor_tipo="usuario")
        assert conexiones.api.execute("SELECT app.borrar_cuenta_usuario(%s)", (beto.id,)).fetchone() == (True,)
    for consulta in ('SELECT count(*) FROM better_auth."user" WHERE id = %(a)s', 'SELECT count(*) FROM better_auth.session WHERE "userId" = %(a)s',
                     'SELECT count(*) FROM better_auth.account WHERE "userId" = %(a)s', "SELECT count(*) FROM better_auth.verification WHERE identifier = 'beto@abasto.test'",
                     'SELECT count(*) FROM better_auth.member WHERE "userId" = %(a)s', "SELECT count(*) FROM abasto.preferencia_aviso WHERE usuario_id = %(u)s"):
        assert conexiones.admin.execute(consulta, {"a": beto_auth, "u": beto.id}).fetchone() == (0,)
    eliminado = usuario_por_id(conexiones.admin, beto.id)
    assert (eliminado.nombre, eliminado.correo, eliminado.eliminado_en is not None) == ("Usuario eliminado", CORREO_ANONIMO.format(usuario_id=beto.id), True)
    assert conexiones.admin.execute("SELECT estado FROM abasto.membresia WHERE id = %s", (membresia,)).fetchone() == ("desactivada",)
    with conexiones.api.transaction():
        fijar_contexto(conexiones.api, usuario_id=beto.id, rol="usuario", actor_tipo="usuario")
        assert conexiones.api.execute("SELECT app.borrar_cuenta_usuario(%s)", (beto.id,)).fetchone() == (False,)

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-033.CA5")
@pytest.mark.parametrize("sentencia", ["SELECT app.cambiar_nombre_usuario(%(otro)s, 'Nombre Ajeno')", "SELECT app.revocar_sesiones_usuario(%(otro)s)", "SELECT app.borrar_cuenta_usuario(%(otro)s)"])
def test_funciones_de_cuenta_sobre_otra_persona_abortan(conexiones, sentencia: str) -> None:
    ana, beto = (usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, c)) for c in ("ana@abasto.test", "beto@abasto.test"))
    with pytest.raises(psycopg.errors.RaiseException, match="CONTEXTO_INVALIDO"), conexiones.api.transaction():
        fijar_contexto(conexiones.api, usuario_id=ana.id, rol="usuario", actor_tipo="usuario")
        conexiones.api.execute(sentencia, {"otro": beto.id})
    assert usuario_por_id(conexiones.admin, beto.id).nombre == "Ana Prueba"
```

`apps/api/pruebas/puerta/test_ingreso.py` (la fixture `ingreso(conexiones) -> SimpleNamespace` deja a `ana` Administradora de "Ferretería Prueba Uno SpA" y de "Distribuidora Prueba Dos SpA", a `beto` Comprador de la primera, al super-admin `sa`, y las dos empresas con `ultima_actividad_en = '2026-10-01T09:00:00-03:00'`; sus atributos son `ana`, `ana_auth`, `beto_auth`, `sa`, `sa_auth`, `uno`, `dos` y `actividad_inicial`):

```python
@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-004.CA8")
def test_iniciar_sesion_fija_ultimo_acceso_y_actividad_de_la_empresa(conexiones, ingreso) -> None:
    antes = conexiones.admin.execute("SELECT clock_timestamp()").fetchone()[0]
    insertar_sesion_ba(conexiones.auth, ingreso.beto_auth, organizacion=ingreso.uno)
    assert usuario_por_auth(conexiones.admin, ingreso.beto_auth).ultimo_acceso_en >= antes
    assert conexiones.admin.execute("SELECT ultima_actividad_en >= %s FROM abasto.empresa WHERE id = %s", (antes, ingreso.uno)).fetchone() == (True,)
    assert conexiones.admin.execute("SELECT ultima_actividad_en FROM abasto.empresa WHERE id = %s", (ingreso.dos,)).fetchone() == (ingreso.actividad_inicial,)

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-004.CA8")
def test_sesion_sin_organizacion_solo_fija_ultimo_acceso(conexiones, ingreso) -> None:
    insertar_sesion_ba(conexiones.auth, ingreso.ana_auth)
    assert usuario_por_auth(conexiones.admin, ingreso.ana_auth).ultimo_acceso_en is not None
    assert conexiones.admin.execute("SELECT count(*) FROM abasto.empresa WHERE ultima_actividad_en <> %s", (ingreso.actividad_inicial,)).fetchone() == (0,)

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-004.CA8")
def test_elegir_la_empresa_activa_fija_su_actividad(conexiones, ingreso) -> None:
    sid = insertar_sesion_ba(conexiones.auth, ingreso.ana_auth)
    conexiones.auth.execute('UPDATE better_auth.session SET "activeOrganizationId" = %s WHERE id = %s', (str(ingreso.dos), sid))
    assert conexiones.admin.execute("SELECT id FROM abasto.empresa WHERE ultima_actividad_en <> %s", (ingreso.actividad_inicial,)).fetchall() == [(ingreso.dos,)]

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-004.CA8")
def test_super_admin_no_mueve_la_actividad_de_empresas(conexiones, ingreso) -> None:
    insertar_sesion_ba(conexiones.auth, ingreso.sa_auth, organizacion=ingreso.uno)
    assert conexiones.admin.execute("SELECT count(*) FROM abasto.empresa WHERE ultima_actividad_en <> %s", (ingreso.actividad_inicial,)).fetchone() == (0,)

@pytest.mark.bd
@pytest.mark.criterio("RF-ADM-001.CA5")
def test_inicio_de_sesion_del_super_admin_queda_en_auditoria(conexiones, ingreso) -> None:
    insertar_sesion_ba(conexiones.auth, ingreso.sa_auth)
    [fila] = auditoria_de(conexiones.admin, "super_admin.inicio_sesion")
    assert (fila.empresa_id, fila.actor_tipo, fila.actor_usuario_id, fila.entidad, fila.entidad_id, fila.detalle, fila.canal) == (
        None, "super_admin", ingreso.sa.id, "usuario", ingreso.sa.id, {"resultado": "exitoso"}, "web")

@pytest.mark.bd
@pytest.mark.criterio("RF-ADM-001.CA5")
def test_inicio_de_sesion_de_otra_persona_no_se_audita(conexiones, ingreso) -> None:
    insertar_sesion_ba(conexiones.auth, ingreso.ana_auth, organizacion=ingreso.uno)
    assert auditoria_de(conexiones.admin, "super_admin.inicio_sesion") == []

@pytest.mark.bd
@pytest.mark.criterio("RF-ADM-001.CA5")
def test_intento_fallido_del_super_admin_queda_en_auditoria(conexiones, ingreso) -> None:
    conexiones.auth.execute("INSERT INTO better_auth.bloqueo_ingreso (auth_user_id, intentos) VALUES (%s, 1)", (ingreso.sa_auth,))
    conexiones.auth.execute("UPDATE better_auth.bloqueo_ingreso SET intentos = 2 WHERE auth_user_id = %s", (ingreso.sa_auth,))
    filas = auditoria_de(conexiones.admin, "super_admin.inicio_sesion")
    assert [(f.actor_tipo, f.actor_usuario_id, f.entidad_id, f.detalle) for f in filas] == [
        ("sistema", None, ingreso.sa.id, {"resultado": "fallido", "intentos": 1}),
        ("sistema", None, ingreso.sa.id, {"resultado": "fallido", "intentos": 2})]

@pytest.mark.bd
def test_bloqueo_por_intentos_de_un_administrador_queda_en_cada_empresa(conexiones, ingreso) -> None:
    for auth_id in (ingreso.ana_auth, ingreso.beto_auth):
        conexiones.auth.execute("INSERT INTO better_auth.bloqueo_ingreso (auth_user_id, intentos, bloqueado_hasta) VALUES (%s, 10, now() + interval '15 minutes')", (auth_id,))
    filas = auditoria_de(conexiones.admin, "sesion.bloqueo_por_intentos")
    assert sorted((f.empresa_id, f.actor_tipo, f.entidad, f.entidad_id, f.detalle) for f in filas) == sorted([
        (ingreso.uno, "sistema", "usuario", ingreso.ana.id, {"intentos": 10}),
        (ingreso.dos, "sistema", "usuario", ingreso.ana.id, {"intentos": 10})])
```

`test_bloqueo_por_intentos_de_un_administrador_queda_en_cada_empresa` no nombra un CA: el bloqueo (06 RF-SEG-013.CA3) lo cierra la Tarea 14, que escribe `bloqueo_ingreso` (decisión 5.5).

- [ ] **Step 3: Escribir las pruebas del comando y del catálogo que fallan**

`apps/api/pruebas/admin/test_otorgar_super_admin.py` (todas con `@pytest.mark.bd`; `entorno = {"BD_MIGRACIONES_URL": base_desechable.migraciones}`):

```python
@pytest.mark.criterio("RF-BD-026.CA6", "RF-ADM-001.CA1", "RF-SEG-009.CA6")
def test_otorgar_super_admin_marca_la_cuenta_y_audita(conexiones, base_desechable, capsys) -> None:
    auth_id = insertar_usuario_ba(conexiones.auth, "fundador@abasto.test", nombre="Fundador Prueba")
    u = usuario_por_auth(conexiones.admin, auth_id)
    assert principal(["otorgar-super-admin", "Fundador@Abasto.test"], {"BD_MIGRACIONES_URL": base_desechable.migraciones}) == 0
    assert capsys.readouterr().out.strip() == "Listo: fundador@abasto.test ahora es super-admin (1 de 2)."
    assert conexiones.admin.execute('SELECT role FROM better_auth."user" WHERE id = %s', (auth_id,)).fetchone() == ("admin",)
    assert usuario_por_auth(conexiones.admin, auth_id).es_super_admin is True
    [fila] = auditoria_de(conexiones.admin, "usuario.super_admin_otorgado")
    assert (fila.empresa_id, fila.actor_tipo, fila.actor_usuario_id, fila.entidad, fila.entidad_id, fila.canal) == (None, "sistema", None, "usuario", u.id, "script")
    assert (fila.antes, fila.despues) == ({"id": str(u.id), "es_super_admin": False}, {"id": str(u.id), "es_super_admin": True})

@pytest.mark.criterio("RF-BD-026.CA6", "RF-ADM-001.CA1")
@pytest.mark.parametrize(("caso", "mensaje"), [
    ("sin_cuenta", "No hay una cuenta con nadie@abasto.test."),
    ("no_verificada", "La cuenta nadie@abasto.test todavía no verifica su correo. Pídele que use el enlace que le llegó."),
    ("con_membresia", "La cuenta nadie@abasto.test pertenece a una empresa, y un super-admin no puede tener membresías. Usa otro correo."),
])
def test_otorgar_super_admin_rechaza(conexiones, base_desechable, capsys, caso: str, mensaje: str) -> None:
    if caso != "sin_cuenta":
        auth_id = insertar_usuario_ba(conexiones.auth, "nadie@abasto.test", verificado=caso != "no_verificada")
        if caso == "con_membresia":
            crear_empresa(conexiones.admin, "Ferretería Prueba Uno SpA", usuario_por_auth(conexiones.admin, auth_id).id)
    assert principal(["otorgar-super-admin", "nadie@abasto.test"], {"BD_MIGRACIONES_URL": base_desechable.migraciones}) == 1
    assert capsys.readouterr().err.strip() == mensaje
    assert conexiones.admin.execute("SELECT count(*) FROM abasto.usuario WHERE es_super_admin").fetchone() == (0,)
    assert auditoria_de(conexiones.admin, "usuario.super_admin_otorgado") == []

@pytest.mark.criterio("RF-SEG-009.CA6")
def test_otorgar_super_admin_respeta_super_admin_max(conexiones, base_desechable, capsys) -> None:
    for correo in ("uno@abasto.test", "dos@abasto.test", "tres@abasto.test"):
        insertar_usuario_ba(conexiones.auth, correo)
    entorno = {"BD_MIGRACIONES_URL": base_desechable.migraciones}
    assert [principal(["otorgar-super-admin", c], entorno) for c in ("uno@abasto.test", "dos@abasto.test", "tres@abasto.test")] == [0, 0, 1]
    assert capsys.readouterr().err.strip() == "Ya hay 2 cuentas de super-admin, el máximo que permite super_admin_max."
    assert conexiones.admin.execute("SELECT correo FROM abasto.usuario WHERE es_super_admin ORDER BY correo").fetchall() == [("dos@abasto.test",), ("uno@abasto.test",)]
    assert len(auditoria_de(conexiones.admin, "usuario.super_admin_otorgado")) == 2

@pytest.mark.criterio("RF-BD-026.CA6")
def test_otorgar_super_admin_dos_veces_no_duplica(conexiones, base_desechable, capsys) -> None:
    insertar_usuario_ba(conexiones.auth, "fundador@abasto.test")
    entorno = {"BD_MIGRACIONES_URL": base_desechable.migraciones}
    assert (principal(["otorgar-super-admin", "fundador@abasto.test"], entorno), principal(["otorgar-super-admin", "fundador@abasto.test"], entorno)) == (0, 0)
    assert capsys.readouterr().out.strip().splitlines()[-1] == "La cuenta fundador@abasto.test ya era super-admin. No cambié nada."
    assert len(auditoria_de(conexiones.admin, "usuario.super_admin_otorgado")) == 1

@pytest.mark.criterio("RF-BD-026.CA6", "RF-SEG-009.CA6")
@pytest.mark.parametrize(("url", "mensaje"), [
    (None, "Falta BD_MIGRACIONES_URL. Corre: uv run --env-file .env abasto-admin otorgar-super-admin <correo>"),
    ("api", "Este comando corre solo con el rol abasto_migraciones (BD_MIGRACIONES_URL)."),
])
def test_otorgar_super_admin_exige_el_rol_de_migraciones(conexiones, base_desechable, capsys, url: str | None, mensaje: str) -> None:
    insertar_usuario_ba(conexiones.auth, "fundador@abasto.test")
    entorno = {} if url is None else {"BD_MIGRACIONES_URL": base_desechable.api}
    assert principal(["otorgar-super-admin", "fundador@abasto.test"], entorno) == 2
    assert capsys.readouterr().err.strip() == mensaje
    assert conexiones.admin.execute("SELECT count(*) FROM abasto.usuario WHERE es_super_admin").fetchone() == (0,)
```

`apps/api/pruebas/calidad/test_super_admin_solo_por_comando.py`:

```python
@pytest.mark.criterio("RF-BD-026.CA6", "RF-ADM-001.CA2")
def test_solo_el_comando_de_administracion_nombra_la_url_de_migraciones() -> None:
    raiz = RAIZ_REPO / "apps/api/src/abasto_api"
    nombran = sorted(p.relative_to(raiz).as_posix() for p in raiz.rglob("*.py") if b"BD_MIGRACIONES_URL" in p.read_bytes())
    assert nombran == ["admin/comando.py"]

@pytest.mark.criterio("RF-ADM-001.CA2", "RF-BD-026.CA6")
def test_ninguna_ruta_recibe_la_marca_de_super_admin() -> None:
    contrato = json.loads((RAIZ_REPO / "apps/api/openapi.json").read_text(encoding="utf-8"))
    assert propiedades_de_entrada(contrato) & {"es_super_admin", "role"} == set()

@pytest.mark.bd
@pytest.mark.criterio("RF-ADM-001.CA2", "RF-BD-026.CA6")
def test_la_api_y_el_trabajador_no_escriben_es_super_admin(conexion_migrada) -> None:
    consulta = "SELECT has_column_privilege(%s, 'abasto.usuario', 'es_super_admin', %s)"
    assert [conexion_migrada.execute(consulta, (r, p)).fetchone()[0] for r in ("abasto_api", "abasto_worker") for p in ("INSERT", "UPDATE")] == [False] * 4
```

`propiedades_de_entrada(contrato: dict[str, Any]) -> set[str]` vive en el mismo archivo: junta los nombres de `properties` de cada esquema que alcanza un `requestBody` o un parámetro, siguiendo `$ref`, `allOf`, `anyOf`, `oneOf`, `items` y `additionalProperties`.

En `apps/api/pruebas/aislamiento/test_roles_y_privilegios.py`:

```python
@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-PRU-001.CA5", "RF-BD-007.CA1", "RF-SEG-004.CA4")
def test_funciones_definer_son_exactamente_las_de_07_menos_pendientes(conexion_migrada) -> None:
    esperadas = funciones_puerta(RUTA_07) - FUNCIONES_PENDIENTES.keys()
    assert len(esperadas) == 15
    assert funciones_definer_faltantes(conexion_migrada, esperadas) == []
    assert funciones_definer_indebidas(conexion_migrada, esperadas) == []

@pytest.mark.criterio("RF-PRU-001.CA5", "RF-BD-007.CA1")
def test_funciones_pendientes_son_de_07_y_de_un_bloque_posterior() -> None:
    assert FUNCIONES_PENDIENTES.keys() <= funciones_puerta(RUTA_07)
    assert (len(FUNCIONES_PENDIENTES), set(FUNCIONES_PENDIENTES.values())) == (11, {"B2", "B3", "B10"})
    assert FUNCIONES_PENDIENTES["app.restablecer_segundo_factor"] == "B10"

@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA5", "RF-BD-007.CA1")
def test_funciones_definer_faltantes_detecta_una_que_falta(conexion_desechable) -> None:
    conexion_desechable.execute("DROP FUNCTION app.buscar_invitacion(text)")
    assert pares(funciones_definer_faltantes(conexion_desechable, {"app.buscar_invitacion", "app.sesion_vigente"})) == [("definer_faltante", "app.buscar_invitacion")]

@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA5", "RF-BD-007.CA1")
def test_funciones_definer_indebidas_detecta_una_pendiente_que_ya_existe(conexion_desechable) -> None:
    conexion_desechable.execute("CREATE FUNCTION app.purgar_idempotencia() RETURNS integer LANGUAGE sql SECURITY DEFINER SET search_path = '' AS 'SELECT 0'; ALTER FUNCTION app.purgar_idempotencia() OWNER TO abasto_puerta")
    esperadas = funciones_puerta(RUTA_07) - FUNCIONES_PENDIENTES.keys()
    assert pares(funciones_definer_indebidas(conexion_desechable, esperadas)) == [("definer_no_permitida", "app.purgar_idempotencia")]

@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-007.CA2", "RF-SEG-004.CA4", "RF-PRU-001.CA5")
def test_execute_de_las_funciones_de_puerta_es_el_de_07(conexion_migrada) -> None:
    assert execute_de_puerta_indebido(conexion_migrada, execute_de_funciones_puerta(RUTA_07)) == []

@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-BD-007.CA2", "RF-SEG-004.CA4")
def test_execute_de_puerta_indebido_detecta_grants_de_mas_y_de_menos(conexion_desechable) -> None:
    conexion_desechable.execute("GRANT EXECUTE ON FUNCTION app.sesion_vigente(text) TO abasto_worker; GRANT EXECUTE ON FUNCTION app.espejo_usuario() TO PUBLIC; REVOKE EXECUTE ON FUNCTION app.buscar_invitacion(text) FROM abasto_api")
    assert pares(execute_de_puerta_indebido(conexion_desechable, execute_de_funciones_puerta(RUTA_07))) == [
        ("execute_faltante", "app.buscar_invitacion:abasto_api"),
        ("execute_indebido", "app.espejo_usuario:PUBLIC"),
        ("execute_indebido", "app.sesion_vigente:abasto_worker")]

@pytest.mark.criterio("RF-BD-007.CA2")
def test_execute_de_funciones_puerta_lee_la_columna_de_07() -> None:
    execute = execute_de_funciones_puerta(RUTA_07)
    assert (execute["app.sesion_vigente"], execute["app.borrar_cuenta_usuario"], execute["app.registrar_ingreso"]) == (
        frozenset({"abasto_api"}), frozenset({"abasto_api", "abasto_worker"}), frozenset())
```

`test_funciones_puerta_lee_la_primera_columna_de_07` suma `"app.registrar_ingreso"` y `"app.registrar_bloqueo_ingreso"` a su conjunto (D22).

- [ ] **Step 4: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/puerta apps/api/pruebas/admin apps/api/pruebas/calidad/test_super_admin_solo_por_comando.py apps/api/pruebas/aislamiento/test_roles_y_privilegios.py -v`
Expected: un error de colección `ModuleNotFoundError: No module named 'utiles_puerta'`.

- [ ] **Step 5: Corregir 07 §3.3.4 y RF-BD-026, y escribir la revisión**

Primero 07 (los cambios de Files), porque `funciones_puerta` y `execute_de_funciones_puerta` leen esa tabla: las filas nuevas son `app.registrar_ingreso()` ("Trigger sobre `better_auth.session`" · "Fija `usuario.ultimo_acceso_en` y `empresa.ultima_actividad_en`, y escribe `super_admin.inicio_sesion` (D22 del plan B1)" · "(trigger)") y `app.registrar_bloqueo_ingreso()` ("Trigger sobre `better_auth.bloqueo_ingreso`" · "Escribe `sesion.bloqueo_por_intentos` y los intentos fallidos del super-admin (D22 del plan B1)" · "(trigger)"). En la fila de `app.sesion_vigente`, "… `expira_en` y `reautenticado_en`" pasa a "… `expira_en`, `reautenticado_en` y `usuario_id` (el `abasto.usuario.id` de esa cuenta, nulo si está eliminada; D33 del plan B1)" (decisión 5.11).

La revisión hace esto, con las sentencias en `op.execute`, en este orden (como `abasto_owner`, salvo lo que hace `dar_a_la_puerta`):

1. Los cinco disparadores de puerta con los cuerpos de abajo, cada uno con su `CREATE TRIGGER` de Interfaces, y después `dar_a_la_puerta(op.get_bind(), [...])` con sus firmas (decisión 5.8).
   - `app.espejo_usuario()`: aplica primero la guardia de la decisión 5.2 (`session_user <> 'abasto_migraciones'` y `role = 'admin'` en la inserción, o `OLD.role IS DISTINCT FROM NEW.role` con uno de los dos igual a `'admin'`). En `INSERT` hace `INSERT INTO abasto.usuario (auth_user_id, correo, nombre, es_super_admin, terminos_version, terminos_aceptados_en) ... ON CONFLICT (auth_user_id) DO UPDATE`, con `correo = lower(NEW.email)` y `es_super_admin = (NEW.role = 'admin')`. En `UPDATE` actualiza `correo`, `nombre` y `es_super_admin`, y los términos solo si cambiaron (decisión 5.3). Si copió una aceptación no nula, inserta en `abasto.auditoria` la fila `usuario.terminos_aceptados` con `despues = jsonb_build_object('id', u.id, 'terminos_version', ..., 'terminos_aceptados_en', ...)`. En `DELETE` fija `eliminado_en = now()` y pasa a `desactivada` (con `desactivada_en = now()`) las membresías `activa` de ese usuario. Devuelve `NULL`.
   - `app.espejo_organizacion()`: si `NEW.estado = 'eliminada'`, borra los `member` y la `organization` con `id = NEW.id::text`; si no, `INSERT INTO better_auth.organization (id, name, slug, "createdAt") VALUES (NEW.id::text, NEW.nombre_fantasia, NEW.id::text, NEW.creado_en) ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name`.
   - `app.espejo_miembro()`: en `DELETE` o con `NEW.estado = 'desactivada'`, borra el `member` con `id = membresia.id::text`; si queda `activa`, `INSERT ... ON CONFLICT (id) DO UPDATE SET role = EXCLUDED.role` con `"organizationId" = NEW.empresa_id::text`, `"userId"` = `usuario.auth_user_id` y `role = NEW.rol`. Nunca toca `empresa_id` (06 RF-SEG-004.CA5).
   - `app.registrar_ingreso()` y `app.registrar_bloqueo_ingreso()`: con las reglas de las decisiones 5.4 y 5.5. Leen `actividad_resolucion_minutos` de `abasto.configuracion_plataforma` (la fila vigente, como `leer_claves_plataforma`). Toda fila de auditoría que escriben lleva `canal = 'web'`, porque la dispara el servidor de la web.
2. Las ocho funciones de puerta con las firmas de Interfaces, cada una con su `REVOKE EXECUTE ... FROM PUBLIC` y su `GRANT EXECUTE ... TO` (los roles de la columna EXECUTE de 07 §3.3.4), y después `dar_a_la_puerta(op.get_bind(), [...])` con sus firmas:
   - `app.sesion_vigente`: `SELECT s."userId", s."activeOrganizationId", s."expiresAt", s.reautenticado_en, u.id FROM better_auth.session s LEFT JOIN abasto.usuario u ON u.auth_user_id = s."userId" AND u.eliminado_en IS NULL WHERE s.id = p_sid AND s."expiresAt" > now()` (D33, decisión 5.11).
   - `app.empresas_del_usuario`: las membresías `activa` de `p_usuario_id` unidas a `abasto.empresa` con `estado <> 'eliminada'`, ordenadas por `nombre_fantasia, id` (RF-BD-007.CA5; RF-BD-026.CA7).
   - `app.buscar_invitacion`: `WHERE token_hash = p_token_hash AND estado = 'pendiente' AND vence_en > now()` (RF-BD-007.CA3).
   - `app.resolver_acceso_soporte`: `estado = 'autorizado' AND vence_en > clock_timestamp()`, `p_usuario_id` super-admin y además `solicitado_por = p_usuario_id` o `solicitado_por IS NULL`, y `autorizado_por` con una membresía `activa` de rol `administrador` en la empresa del acceso (RF-BD-007.CA4).
   - `app.preferencias_correo`: filas de `abasto.preferencia_aviso` con `evento = p_evento` y `usuario_id = ANY(p_usuario_ids)` de usuarios con una membresía `activa` en `app.empresa_actual()`, o, si `app.es_plataforma()`, de super-admins.
   - `app.cambiar_nombre_usuario`, `app.revocar_sesiones_usuario` y `app.borrar_cuenta_usuario`: con las condiciones de las decisiones 5.6 y 5.7. `cambiar_nombre_usuario` hace `UPDATE better_auth."user" SET name = btrim(p_nombre), "updatedAt" = now()` y deja que el espejo copie el nombre.
3. Los privilegios de `abasto_puerta`, solo los que usan esas funciones (07 RF-BD-003.CA2), cada uno con su fila en `infra/sql/matriz_grants.csv`: `USAGE` sobre `abasto`, `app` y `better_auth`; `EXECUTE` sobre `app.empresa_actual()`, `app.usuario_actual()`, `app.rol_actual()` y `app.es_plataforma()` (las llaman `app.marcar_actualizacion` y las funciones de cuenta bajo la puerta); en `abasto`: `usuario` `SELECT`, `INSERT` y `UPDATE` de `correo`, `nombre`, `es_super_admin`, `terminos_version`, `terminos_aceptados_en`, `ultimo_acceso_en` y `eliminado_en`; `empresa` `SELECT` y `UPDATE(ultima_actividad_en)`; `membresia` `SELECT`, `UPDATE(estado)` y `UPDATE(desactivada_en)`; `invitacion`, `acceso_soporte`, `configuracion_plataforma` y `transicion_permitida` `SELECT`; `preferencia_aviso` `SELECT` y `DELETE`; `auditoria` `INSERT`; en `better_auth`: `user` `SELECT`, `DELETE`, `UPDATE(name)` y `UPDATE("updatedAt")`; `session`, `account` y `verification` `SELECT` y `DELETE`; `organization` y `member` `SELECT`, `INSERT`, `UPDATE` y `DELETE`. Si un disparador de las Tareas 2 o 3 que corre bajo la puerta llama a otra función de contexto, la prueba de los espejos falla con `permission denied for function`: se agrega ese `GRANT` y su fila en esta misma revisión.

`downgrade` borra los cinco disparadores y las trece funciones (como `abasto_migraciones`, que es miembro de `abasto_puerta`) y revoca los privilegios del punto 3.

- [ ] **Step 6: Escribir los ayudantes de prueba y las reglas de catálogo**

`utiles_puerta.py`, `FUNCIONES_PENDIENTES`, `funciones_definer_faltantes`, `execute_de_puerta_indebido` y `execute_de_funciones_puerta`, con las firmas de Interfaces. `execute_de_puerta_indebido` calcula el `EXECUTE` efectivo con `has_function_privilege` para los cuatro roles y con `aclexplode(coalesce(proacl, acldefault('f', proowner)))` para `PUBLIC`.

- [ ] **Step 7: Escribir el comando `abasto-admin`**

`principal` usa `argparse` con el subcomando `otorgar-super-admin` y el argumento `correo`, lee `BD_MIGRACIONES_URL` de `entorno` (nunca de `Configuracion`, que la API carga) y corre `otorgar_super_admin` con `asyncio.run(..., loop_factory=fabrica_de_bucle)`. Escribe los mensajes de las pruebas: el de éxito en la salida estándar y los de rechazo en la de errores; un `ErrorRolIndebido` da el mensaje del rol y el código 2.

`otorgar_super_admin` crea el motor con `crear_motor_de_comando`, llama a `verificar_rol_de_comando` y abre una sola transacción con `sesion_de_plataforma(motor, ContextoC7(empresa_id=None, usuario_id=None, rol="plataforma", sucursal_ids="todas", acceso_soporte_id=None, es_plataforma=True, actor_tipo="sistema", solicitud_id=uuid4()))`. Dentro: el candado de la decisión 5.10; `SELECT ... FROM better_auth."user" WHERE lower(email) = lower(:correo) FOR UPDATE`; los rechazos en el orden `CUENTA_NO_EXISTE`, `CUENTA_ELIMINADA`, `CORREO_NO_VERIFICADO`, `TIENE_MEMBRESIAS` y `SUPER_ADMIN_MAX` (cuenta `usuario.es_super_admin AND eliminado_en IS NULL` contra `super_admin_max`, leída de `configuracion_plataforma` en la misma transacción); si ya es super-admin, devuelve `ya_lo_era=True` sin escribir; si no, `UPDATE better_auth."user" SET role = 'admin', "updatedAt" = now()` (el espejo copia la marca) y `registrar_auditoria(sesion, Accion("usuario.super_admin_otorgado"), "usuario", usuario_id, {"id": ..., "es_super_admin": False}, {"id": ..., "es_super_admin": True}, None)` con `canal = 'script'`. Ninguna ruta de la API importa `abasto_api.admin` (RF-ADM-001.CA2).

`docs/runbooks/otorgar-super-admin.md` tiene, en Git Bash: `uv run --env-file .env abasto-admin otorgar-super-admin <correo>`, qué hace cada mensaje y que la cuenta la crea y verifica el fundador en la web antes (06 RF-SEG-009.CA6: ningún agente la crea ni escribe su contraseña).

- [ ] **Step 8: Ver que pasan**

Run: `uv run python -m infra.local.levantar && uv run pytest apps/api/pruebas/puerta apps/api/pruebas/admin apps/api/pruebas/calidad/test_super_admin_solo_por_comando.py -v`
Expected: `69 passed` (12 de los espejos, 41 de las funciones de puerta, 8 del ingreso, 8 del comando y 3 de calidad).

Run: `uv run pytest apps/api/pruebas/aislamiento apps/api/pruebas/migraciones -v`
Expected: todas pasan, con 7 más en `test_roles_y_privilegios.py` que al empezar la tarea (incluidas `test_privilegios_fuera_de_matriz_esquema_vigente` con las filas nuevas de `abasto_puerta`, la ida y vuelta de la revisión y la deriva).

- [ ] **Step 9: Verificar la rama completa**

Run: `uv run python -m infra.ci.verificar_local`
Expected: las 9 verificaciones en verde sobre la rama al día con `main` (D30).

- [ ] **Step 10: Commit**

```bash
git add apps/api/migraciones apps/api/src/abasto_api/admin apps/api/src/abasto_api/bd/adaptador.py apps/api/src/abasto_api/auditoria apps/api/pyproject.toml uv.lock apps/api/pruebas infra/sql/matriz_grants.csv docs/requerimientos/07-modelo-de-datos-y-api.md docs/runbooks/otorgar-super-admin.md
git commit -m "feat(bd): espejos de Better Auth, funciones de puerta y comando abasto-admin"
```
