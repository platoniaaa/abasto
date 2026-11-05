### Task 10: Sesión, cuenta del usuario y registro de la empresa

**Revisión de Alembic (D43):** sí: `revision_usuario_y_actividad_empresa`. En la cadena, después de la 9 y antes de la 12; `down_revision` = la cabeza que da `uv run alembic -c apps/api/alembic.ini heads` justo antes de unir; si cambió al rebasar, se vuelve a apuntar `down_revision` (D43).

Cumple 01 RF-PLAT-006.CA2; RF-PLAT-008.CA1 (salvo los mensajes y títulos de Abastin, B7, y el secreto y los códigos de la 2FA, C3; la confirmación es la reautenticación de D15), CA2, CA3, CA4 y CA5; RF-PLAT-010.CA2, CA4, CA5 y CA6; RF-PLAT-012.CA1 (la parte de la API: la lista de empresas con su rol y la empresa que se abre al entrar; el selector lo dibuja la Tarea 15) y CA2; RF-PLAT-013.CA1 (acciones auditadas; el inicio de sesión lo cubre `app.registrar_ingreso` de la Tarea 5, y las cargas y Abastin llegan en B3 y B7 por el mismo `registrar_auditoria`), CA2 y CA3; 07 RF-API-008.CA2 y CA3. Aporta, sin cerrarlo, a 01 RF-PLAT-010.CA3: emite `empresa.creada`; fijar la empresa activa en Better Auth lo hace la web (Tarea 16), y la 2FA y el onboarding están en los diferidos.

**Files:**
- Create: `apps/api/src/abasto_api/rutas/sesion.py`, `apps/api/src/abasto_api/rutas/usuarios.py`, `apps/api/src/abasto_api/rutas/registro.py`, `apps/api/src/abasto_api/empresas/__init__.py`, `apps/api/src/abasto_api/empresas/crear.py`, `apps/api/src/abasto_api/cuentas/__init__.py`, `apps/api/src/abasto_api/cuentas/sesion.py`, `apps/api/src/abasto_api/cuentas/baja.py`, `apps/api/src/abasto_api/esquemas/cuentas.py`; la revisión de Alembic `apps/api/migraciones/versions/<AAAAMMDD_HHMM>_<id>_revision_usuario_y_actividad_empresa.py` (generada con `uv run alembic revision`, al final de la cadena)
- Modify: `apps/api/src/abasto_api/aplicacion.py` (incluye los tres enrutadores); `apps/api/src/abasto_api/auditoria/registro.py` (regla de `ultima_actividad_en`); `apps/api/src/abasto_api/errores/catalogo.py` (`MENSAJE_POR_DEFECTO` de `YA_TIENE_EMPRESA`); el modelo SQLAlchemy de `usuario` de la Tarea 2 (`revision`); `apps/api/pruebas/catalogo/campos_requeridos.txt` (`usuario.revision`); `infra/sql/matriz_grants.csv` (solo si la Tarea 2 no dejó el `UPDATE (ultima_actividad_en)` de `abasto_api` sobre `abasto.empresa`); `apps/api/openapi.json` y `apps/web/src/api/esquema.d.ts` (regenerados); `apps/web/src/api/esquema.test-d.ts`; `docs/requerimientos/07-modelo-de-datos-y-api.md` (columna `usuario.revision`, nota del disparador de `empresa`, y las filas de `GET /api/v1/sesion`, `POST /api/v1/registro`, `POST /api/v1/usuarios/yo/eliminar` y la fila nueva de `POST /api/v1/sesion/empresa_activa` de RF-API-008, citando C3, C7 y las decisiones de esta tarea)
- Test: `apps/api/pruebas/cuentas/conftest.py`, `apps/api/pruebas/cuentas/test_sesion.py`, `apps/api/pruebas/cuentas/test_usuarios.py`, `apps/api/pruebas/cuentas/test_eliminar_cuenta.py`, `apps/api/pruebas/cuentas/test_registro.py`, `apps/api/pruebas/cuentas/test_ultima_actividad.py`, `apps/api/pruebas/migraciones/test_revision_usuario_y_actividad.py`, `apps/web/src/api/esquema.test-d.ts`

**Decisiones del plan de esta tarea** (el controlador las copia a "Desviaciones y decisiones del plan" del encabezado al unir las partes):

- Decisión del plan: esta tarea agrega una revisión de Alembic en la cadena de revisiones (Global Constraints, "Migraciones", D43) que (a) suma `usuario.revision integer NOT NULL DEFAULT 1` y el disparador `app.subir_revision_usuario()` (`BEFORE UPDATE`, no `SECURITY DEFINER`) que suma 1 solo si cambia `nombre` o `correo`; (b) cambia en `abasto.empresa` el disparador de `app.marcar_actualizacion()` por `app.marcar_actualizacion_empresa()`, igual salvo que, si la única columna que cambia es `ultima_actividad_en`, devuelve `NEW` sin tocar `actualizado_en`, `actualizado_por` ni `revision`; (c) si en `main` `app.espejo_usuario` copia `terminos_version` y `terminos_aceptados_en` en todo `UPDATE` de `better_auth."user"`, la redefine (mismo dueño `abasto_puerta`, `search_path` vacío y mismo cuerpo) para copiarlos solo cuando cambian en `user`. — por qué: `PATCH /api/v1/usuarios/yo` es "Rev" y `usuario` no tiene `revision` en 07; sin (b), cada acción auditada y cada ingreso (`app.registrar_ingreso`) suben la revisión de la empresa y el siguiente `PATCH /api/v1/empresa` del Administrador falla con 412 sin que nadie haya editado; sin (c), cambiar el nombre después de aceptar los términos con la API los devolvería a la versión antigua guardada en Better Auth. — costo si me equivoco: una revisión que deshacer y el `PATCH` de la Tarea 11 vuelve a ver 412 espurios.
- Decisión del plan: `GET /api/v1/sesion` no trae `usuario.tiene_2fa` ni `requiere_2fa` (C3; B10 los agrega sin romper el contrato) ni `acceso_soporte` (B2, D31), y suma `usuario.revision` (para el `If-Match` del perfil), `empresa_sugerida_id`, `empresa_no_disponible`, `terminos_version_vigente` y `requiere_reautenticacion`. `empresa_activa.sucursal_ids` son las sucursales activas que la RLS deja ver en ese contexto (todas para el Administrador y el Comprador, las suyas para el Encargado). — por qué: la web necesita saber qué empresa abrir al entrar (RF-PLAT-012.CA1) sin que la API escriba en Better Auth, y mostrar el mensaje de membresía desactivada (RF-PLAT-004.CA6, Tarea 16); el nombre de esa empresa lo lee la web de la organización espejo. — costo si me equivoco: cambiar campos de salida y los tipos de la web.
- Decisión del plan: `limites` y `uso` de la sesión traen `limite_sucursales`, `limite_usuarios` y `limite_productos`, no `ia_tope_mensual_usd`. — por qué: 07 RF-API-003 manda "sin USD para la empresa" (`TOPE_IA_ALCANZADO`); B7 agrega la fracción usada. — costo si me equivoco: un campo más en B7.
- Decisión del plan: `POST /api/v1/sesion/empresa_activa` no tiene cuerpo: la web activa la organización con `/organization/set-active` de Better Auth, pide un token nuevo (con el `emp` nuevo) y llama a esta ruta, que valida la membresía activa de ese `emp`, guarda `usuario.ultima_empresa_id` y responde la sesión. No es "Idem": repetirla no cambia nada. Acepta empresas `suspendida` y `por_eliminar` (solo guarda la preferencia; la sesión trae el `estado` para el mensaje). — por qué: C7 y RF-PLAT-012.CA4 (el `empresa_id` nunca sale del cliente; `ModeloEntrada` además rechaza el campo). — costo si me equivoco: ninguno en la base; una ruta que ajustar.
- Decisión del plan: `POST /api/v1/registro` recibe solo `nombre_fantasia`; `razon_social`, `rut`, `rubro` y `sucursal_nombre` de la fila de 07 se rechazan con 422 `CAMPO_NO_PERMITIDO`, y la sucursal se llama "Sucursal principal". Un super-admin recibe 403 `SIN_PERMISO`. — por qué: RF-PLAT-010.CA2 y CA6 mandan sobre la fila de 07, que se corrige; RF-PLAT-010.CA1 excluye al super-admin y `app.fijar_contexto` no le permite ser Administrador (07 RF-BD-004.CA4). — costo si me equivoco: volver a aceptar campos opcionales (sin migración).
- Decisión del plan: `usuario.nombre_cambiado`, `usuario.terminos_aceptados` y `usuario.eliminado` que escribe la API van en la auditoría de cada empresa donde el usuario tiene una membresía activa (una transacción `sesion_de_empresa` por empresa, con su rol y `actor_tipo` = `usuario`); además, `usuario.eliminado` queda en la auditoría de plataforma (`empresa_id` nulo), y esa fila la escribe `app.borrar_cuenta_usuario` de la Tarea 5 (así como `app.espejo_usuario` escribe `usuario.terminos_aceptados` en el registro). Si en `main` la función no la escribe, la revisión de esta tarea la redefine para hacerlo, con el mismo cuerpo más ese `INSERT`. — por qué: la API en contexto de usuario sin empresa no puede insertar en `auditoria` (07 RF-BD-006.CA6) y no debe usar el contexto de plataforma. Una persona sin empresas que cambia su nombre no deja fila: nadie lee esa auditoría. — costo si me equivoco: si una de las transacciones de auditoría pasa y el borrado falla, el reintento escribe otra fila `usuario.eliminado` en esa empresa (filas repetidas, sin pérdida).
- Decisión del plan: el correo "Tu cuenta de Abasto fue eliminada" se envía en la misma solicitud, con el adaptador de la Tarea 7 y antes de `app.borrar_cuenta_usuario`, y no por `correo.enviar`: si el envío falla, responde 503 `SERVICIO_NO_DISPONIBLE` con `detalle.servicio = "correo"` y no cambia nada. — por qué: RF-PLAT-008.CA5 exige que salga antes, y un trabajo en cola correría después del borrado, con el correo ya anonimizado. — costo si me equivoco: si el borrado falla después del envío, la persona recibe el aviso y su cuenta sigue; el reintento lo manda otra vez.
- Decisión del plan: el orden de controles de `POST /api/v1/usuarios/yo/eliminar` es sesión (401) → rol: super-admin (403 `SIN_PERMISO`) → reautenticación (403 `REAUTENTICACION_REQUERIDA`) → `Idempotency-Key` (428) → último Administrador (409 `ULTIMO_ADMINISTRADOR`) → correo (503) → borrado. Responde 202 con `{usuario_id, eliminado_en}` y sin `Location`: la baja ya terminó y no hay recurso que consultar. — por qué: RF-API-007.CA1 agrupa los 403 antes de los 428 y los 409. — costo si me equivoco: el orden de dos errores.
- Decisión del plan: `POST /api/v1/usuarios/yo/aceptar_terminos` con la versión que el usuario ya tiene responde 200 sin escribir ni auditar. El orden alfabético de RF-PLAT-012.CA1 compara `nombre_fantasia` sin tildes ni mayúsculas (NFKD sin marcas y `casefold`), con desempate por `empresa_id`. — por qué: que "Árbol" vaya antes que "Bodega", como lo lee una persona. — costo si me equivoco: ninguno.
- Decisión del plan: la plantilla del correo se llama `cuenta_eliminada` en `abasto_api/correo/`, y la API recibe el adaptador por la dependencia de FastAPI que dejó la Tarea 7; si la Tarea 7 no dejó plantilla o dependencia, esta tarea agrega la plantilla con el mismo formato que las demás y `adaptador_de_correo(solicitud: Request) -> AdaptadorCorreo` en `abasto_api/correo/dependencias.py` (lee `solicitud.app.state.correo`, que `crear_aplicacion` arma una vez). — costo si me equivoco: mover dos funciones.

**Interfaces:**
- Consumes:
  - Tarea 2: `ContextoC7`, `sesion_de_empresa(motor, contexto)`, `cambiar_contexto_a_sistema(sesion, empresa_id)` (conserva `usuario_id`, `actor_tipo` y `solicitud_id` del contexto anterior; si en `main` fija `actor_tipo` = `sistema`, esta tarea le agrega el parámetro opcional `actor_tipo: str | None = None` sin cambiar su conducta por defecto) y los modelos de `usuario` y `empresa`.
  - Tarea 3: los modelos de `sucursal`, `membresia` y `plan_asignado`; el disparador diferido `app.exigir_administrador`; `validar_transicion` en `membresia`.
  - Tarea 4: `registrar_auditoria(sesion, accion, entidad, entidad_id, antes, despues, detalle)` y el `StrEnum` de `abasto_api/auditoria/acciones.py` (aquí `acciones.Accion`, por valor: `"empresa.creada"`, `"usuario.nombre_cambiado"`, `"usuario.terminos_aceptados"`, `"usuario.eliminado"`).
  - Tarea 5: `app.empresas_del_usuario`, `app.cambiar_nombre_usuario`, `app.borrar_cuenta_usuario` (borra `better_auth."user"` con sus `account` y `session`, con lo que `app.espejo_usuario` fija `eliminado_en` y desactiva sus membresías, RF-BD-026.CA2, y anonimiza nombre y correo conservando el `id`), y los espejos `app.espejo_organizacion` y `app.espejo_miembro`.
  - Tarea 7: `AdaptadorCorreo`, `MensajeCorreo`, `ResultadoEnvio` (con `estado` en `enviado`, `suprimido_en_pruebas` o `fallido`), `BuzonArchivos` y `emitir_evento(sesion, evento, contenido)`.
  - Tarea 8: las dependencias `contexto_de_usuario` (entrega el `ContextoC7` de rol `usuario` sin empresa y el `ContextoSolicitud` que la 8 deja en `request.state.contexto_solicitud`: `usuario_id`, `auth_user_id`, `reauth_en`, `es_super_admin` (el `sa` del token) y `contexto.empresa_id` (el `emp` ya resuelto; es `None` en `contexto_de_usuario` y en `contexto_de_sesion`); `ContextoSolicitud` no tiene atributos `emp` ni `sa`, y el `emp` del token queda en `registros.empresa_actual.get()` (`str | None`, que la 8 fija en cada petición) para quien lo necesite sin membresía resuelta) y `contexto_de_empresa`; la resolución de membresía que `contexto_de_empresa` usa por dentro (si no está separada, esta tarea la extrae como `armar_contexto_de_empresa(motor, identidad, empresa_id) -> ContextoC7`, que lanza `SIN_EMPRESA_ACTIVA` o `MEMBRESIA_DESACTIVADA` pero no los errores de estado de la empresa, sin cambiar la conducta de `contexto_de_empresa`); `exigir_reautenticacion()`, `verificar_reautenticacion(contexto, vigencia_minutos, ahora)` y `detalle_reautenticacion(instante)` de `autenticacion/reautenticacion.py`; `exigir_permiso` y `permisos.Accion` (fila "Bandeja, preferencias y perfil propios" de 01 §3.5); `ClavesSolicitud` de `claves.py` con `reautenticacion_vigencia_minutos` (se lee con `await request.app.state.claves_solicitud.vigentes(request.app.state.motores.api)`; `ClavesPlataforma` no la trae, ni `terminos_version_vigente`, que sale de `ContextoSolicitud.terminos_version_vigente`, leído en cada petición); `emisor_de_tokens` y `crear_sesion_ba(usuario, empresa)` de `apps/api/pruebas/utiles_auth.py`.
  - Tarea 9: `funcion_habilitada(sesion, clave)`, `limite(sesion, clave)` y `uso(sesion, clave)` de `abasto_api/planes.py`; la dependencia `con_idempotencia`; la lectura de `If-Match` (428 `REVISION_REQUERIDA`) y el ayudante de `ETag`.
  - B0: `ModeloEntrada`, `ModeloSalida`, `Instante`, `ZONA_SANTIAGO`, `respuesta_creada`, `ErrorAbasto`, `CodigoError`, `fabrica_de_bucle`, `cliente_de`, `base_desechable`, `eventos_sentry`, `generar_contrato` y `npm run tipos:api -w apps/web`.
- Produces:
  - `esquemas/cuentas.py`:
    - `NombrePersona = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]` y `NombreEmpresa` igual.
    - `class UsuarioSalida(ModeloSalida)`: `id: UUID`, `correo: str`, `nombre: str | None`, `es_super_admin: bool`, `revision: int`.
    - `class FuncionesPlan(ModeloSalida)`: `red_multisucursal`, `abastin_permanente`, `conectores`, `canales_mensajeria`, `cobro_en_linea`, `onboarding_conversacional`, todas `bool`.
    - `class CifrasPlan(ModeloSalida)`: `limite_sucursales`, `limite_usuarios`, `limite_productos`, todas `int` (la usan `limites` y `uso`).
    - `class EmpresaActiva(ModeloSalida)`: `id: UUID`, `nombre_fantasia: str`, `estado: Literal["activa", "suspendida", "por_eliminar"]`, `rol: Literal["administrador", "comprador", "encargado_sucursal"]`, `sucursal_ids: list[UUID]`, `plan_codigo: Literal["gratis", "pago"]`, `funciones: FuncionesPlan`, `limites: CifrasPlan`, `uso: CifrasPlan`.
    - `class EmpresaDelUsuario(ModeloSalida)`: `empresa_id: UUID`, `nombre_fantasia: str`, `estado: str`, `rol: str`.
    - `class EmpresaNoDisponible(ModeloSalida)`: `empresa_id: UUID`, `motivo: Literal["membresia_desactivada", "sin_membresia"]`.
    - `class RespuestaSesion(ModeloSalida)`: `usuario: UsuarioSalida`, `empresa_activa: EmpresaActiva | None`, `empresa_sugerida_id: UUID | None`, `empresa_no_disponible: EmpresaNoDisponible | None`, `empresas: list[EmpresaDelUsuario]`, `terminos_pendientes: bool`, `terminos_version_vigente: str`, `requiere_reautenticacion: bool`.
    - `class AceptarTerminos(ModeloEntrada)`: `terminos_version: str`. `class CambiarNombre(ModeloEntrada)`: `nombre: NombrePersona`. `class DatosRegistro(ModeloEntrada)`: `nombre_fantasia: NombreEmpresa`.
    - `class EmpresaRegistrada(ModeloSalida)`: `id: UUID`, `nombre_fantasia: str`, `razon_social: str | None`, `rut: str | None`, `rubro: str | None`, `sistema_ventas: str | None`, `estado: str`, `origen_alta: str`, `creado_en: Instante`, `revision: int` (sin columnas de borrado ni `motivo_suspension_texto`, RF-API-008.CA6).
    - `class CuentaEliminada(ModeloSalida)`: `usuario_id: UUID`, `eliminado_en: Instante`.
  - `cuentas/sesion.py`: `async def armar_sesion(motor: AsyncEngine, identidad: ContextoSolicitud, emp: UUID | None, claves: ClavesSolicitud) -> RespuestaSesion` (una transacción de usuario para `usuario` y `app.empresas_del_usuario`, y, si `emp` es una membresía activa, una `sesion_de_empresa` para `sucursal_ids`, `plan_codigo` y C6); `clave_alfabetica(nombre: str) -> str`; `empresa_sugerida(empresas: Sequence[EmpresaDelUsuario], ultima_empresa_id: UUID | None) -> UUID | None`; `reautenticacion_vigente(identidad: ContextoSolicitud, claves: ClavesSolicitud, ahora: datetime) -> bool` (llama a `verificar_reautenticacion(identidad, claves.reautenticacion_vigencia_minutos, ahora)` y devuelve `False` si lanza `REAUTENTICACION_REQUERIDA`; no repite la regla); `async def auditar_en_cada_empresa(motor, identidad, empresas, accion, entidad_id, antes, despues) -> None`.
  - `cuentas/baja.py`: `async def eliminar_cuenta(motor: AsyncEngine, identidad, correo: AdaptadorCorreo) -> CuentaEliminada`.
  - `empresas/crear.py`:
    - `@dataclass(frozen=True) class DatosEmpresaNueva`: `nombre_fantasia: str`, `origen_alta: Literal["autoservicio", "asistida"]`, `administrador_id: UUID | None` (B2 usa `asistida` y `None`).
    - `@dataclass(frozen=True) class EmpresaNueva`: `id: UUID`, `creada_en: datetime`, `datos: DatosEmpresaNueva`.
    - `@dataclass(frozen=True) class PasoAlCrearEmpresa`: `nombre: str`, `fila: str` (la tabla de RF-BD-029.CA2 que crea), `ejecutar: Callable[[AsyncSession, EmpresaNueva], Awaitable[None]]`.
    - `PASOS_AL_CREAR_EMPRESA: tuple[PasoAlCrearEmpresa, ...]` con, en orden, `plan_asignado`, `sucursal_principal` y `membresia_administrador` (este último no hace nada si `administrador_id` es `None`), y `FILAS_PENDIENTES: Mapping[str, str] = {"resumen_empresa": "B2", "calendario": "B3", "configuracion_motor": "B4", "correlativo": "B6", "onboarding": "B7"}` (D21).
    - `async def crear_empresa(sesion: AsyncSession, datos: DatosEmpresaNueva) -> EmpresaNueva`: dentro de una `sesion_de_empresa` con el contexto de rol `usuario` del que registra, bloquea su fila con `SELECT … FROM abasto.usuario WHERE id = app.usuario_actual() FOR UPDATE` (en `_bloquear_usuario(sesion)`), responde 409 `YA_TIENE_EMPRESA` si `app.empresas_del_usuario` devuelve alguna fila, genera el `id` en el servidor, llama a `cambiar_contexto_a_sistema(sesion, id)`, inserta la `empresa` (`estado` = `activa`, `origen_alta`, `ultima_actividad_en` = `now()`, que es igual a `creado_en` en la misma transacción), recorre `PASOS_AL_CREAR_EMPRESA`, fija `usuario.ultima_empresa_id`, registra `empresa.creada` y emite `empresa.creada` con `{"empresa_id": id}`. No hace `commit`: lo hace quien abrió la sesión.
  - `auditoria/registro.py`: después de insertar la fila, `registrar_auditoria` ejecuta `UPDATE abasto.empresa SET ultima_actividad_en = now() WHERE id = app.empresa_actual() AND current_setting('app.actor_tipo', true) = 'usuario' AND (ultima_actividad_en IS NULL OR ultima_actividad_en < now() - make_interval(mins => (SELECT (valor #>> '{}')::int FROM abasto.configuracion_plataforma WHERE clave = 'actividad_resolucion_minutos' AND vigente_desde <= now() ORDER BY vigente_desde DESC LIMIT 1)))`. Sin empresa en el contexto no hace nada. La firma no cambia.
  - Rutas (todas bajo `/api/v1`, con `exigir_permiso` de la fila "perfil propio" salvo `registro`):
    - `GET /sesion` → 200 `RespuestaSesion` (Tarea 8 la exime de `TERMINOS_PENDIENTES`, `EMPRESA_SUSPENDIDA` y `EMPRESA_POR_ELIMINAR`).
    - `POST /sesion/empresa_activa` (sin cuerpo) → 200 `RespuestaSesion`; 403 `SIN_EMPRESA_ACTIVA` o `MEMBRESIA_DESACTIVADA`.
    - `POST /usuarios/yo/aceptar_terminos` (Idem; `AceptarTerminos`) → 200 `UsuarioSalida`; 422 `VALIDACION` con `VALOR_NO_PERMITIDO` en `terminos_version` si no es `terminos_version_vigente`.
    - `PATCH /usuarios/yo` (Rev; `CambiarNombre`) → 200 `UsuarioSalida` con `ETag`; usa `SELECT revision FROM abasto.usuario WHERE id = app.usuario_actual() FOR UPDATE`, 412 `REVISION_DESACTUALIZADA` si no coincide, y `SELECT app.cambiar_nombre_usuario(:usuario_id, :nombre)`.
    - `POST /usuarios/yo/eliminar` (Idem; reautenticación) → 202 `CuentaEliminada`.
    - `POST /registro` (Idem; `DatosRegistro`) → 201 `EmpresaRegistrada` con `Location: /api/v1/empresa`.
  - `CodigoError.YA_TIENE_EMPRESA` en `MENSAJE_POR_DEFECTO`: "Ya eres parte de una empresa en Abasto, así que no puedes crear otra.".
  - Mensaje de `ULTIMO_ADMINISTRADOR` en la baja (se pasa al lanzar): "Antes de eliminar tu cuenta, nombra a otro Administrador en {nombre_fantasia} o pide el borrado de la empresa.", con `detalle = {"empresa_id": "<id>"}` de la primera empresa por `clave_alfabetica`. `SIN_PERMISO` del super-admin: "Una cuenta de super-admin no se elimina desde el perfil." con `detalle.accion` de la matriz.
  - Ayudantes de las pruebas en `apps/api/pruebas/cuentas/conftest.py`: `@dataclass(frozen=True) class Persona` (`usuario_id: UUID`, `auth_user_id: str`, `correo: str`, `nombre: str`) y la fixture `cuentas` (sobre `base_desechable`, con `ABASTO_BUZON_DIR` en `tmp_path` y el JWKS de `emisor_de_tokens`) que expone: `cliente` y `cliente_sin_relanzar` (con `cliente_de`); `motor_api`; `persona(correo, nombre="Ana Prueba", *, super_admin=False, terminos_version="1") -> Persona` (inserta `better_auth."user"` y su `account` de contraseña con la conexión admin; el espejo crea `abasto.usuario`); `empresa(admin, nombre, *, estado="activa") -> UUID` (por `POST /api/v1/registro`; `suspendida` o `por_eliminar` se fijan después con la conexión admin y las columnas que exige el CHECK); `miembro(empresa_id, persona, rol, sucursal_ids=(), *, estado="activa")`, `sucursal(empresa_id, codigo, nombre) -> UUID` y `sucursal_principal(empresa_id) -> UUID` (conexión admin); `cabeceras(persona, empresa_id=None, *, reautenticado_hace=timedelta(minutes=1), con_clave=True) -> dict[str, str]` (sesión con `crear_sesion_ba`, token con `reauth_en` = ahora − `reautenticado_hace` o sin `reauth_en` si es `None`, e `Idempotency-Key` nueva si `con_clave`); `valor(sql, **p)`, `fila(sql, **p)`, `filas(sql, **p)` y `ejecutar(sql, **p)` (conexión admin, solo para preparar y leer, nunca para comprobar aislamiento); `auditoria(empresa_id) -> list[Row]`; `correos() -> list[dict]` (los `.json` del buzón, en orden); `espiar_correo(al_enviar: Callable[[MensajeCorreo], None])` y `correo_que_falla()` (cambian el adaptador por `app.dependency_overrides`); `contexto(persona, empresa_id, *, rol, actor_tipo) -> ContextoC7`.

- [ ] **Step 1: Escribir las pruebas que fallan**

```python
# apps/api/pruebas/cuentas/test_sesion.py
FUNCIONES_GRATIS = {"red_multisucursal": False, "abastin_permanente": False, "conectores": False, "canales_mensajeria": False, "cobro_en_linea": False, "onboarding_conversacional": True}

def sesion(cuentas, persona, empresa_id=None, **opciones):
    return cuentas.cliente.get("/api/v1/sesion", headers=cuentas.cabeceras(persona, empresa_id, **opciones))

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-012.CA1")
def test_sesion_de_usuario_sin_empresa(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    r = sesion(cuentas, ana)
    assert r.status_code == 200
    assert r.json() == {
        "usuario": {"id": str(ana.usuario_id), "correo": "ana@abasto.test", "nombre": "Ana Prueba", "es_super_admin": False, "revision": 1},
        "empresa_activa": None, "empresa_sugerida_id": None, "empresa_no_disponible": None, "empresas": [],
        "terminos_pendientes": False, "terminos_version_vigente": "1", "requiere_reautenticacion": False,
    }

@pytest.mark.bd
@pytest.mark.criterio("RF-API-008.CA3")
def test_sesion_con_empresa_activa_trae_c6(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    activa = sesion(cuentas, ana, a).json()["empresa_activa"]
    assert activa == {
        "id": str(a), "nombre_fantasia": "Ferretería Prueba Uno SpA", "estado": "activa", "rol": "administrador",
        "sucursal_ids": [str(cuentas.sucursal_principal(a))], "plan_codigo": "gratis", "funciones": FUNCIONES_GRATIS,
        "limites": {"limite_sucursales": 1, "limite_usuarios": 2, "limite_productos": 5000},
        "uso": {"limite_sucursales": 1, "limite_usuarios": 1, "limite_productos": 0},
    }
    cuentas.ejecutar("UPDATE abasto.plan_asignado SET limites_propios = '{\"limite_sucursales\": 3}' WHERE empresa_id = %(e)s AND hasta IS NULL", e=a)
    assert sesion(cuentas, ana, a).json()["empresa_activa"]["limites"]["limite_sucursales"] == 3

@pytest.mark.bd
@pytest.mark.criterio("RF-API-008.CA3")
def test_sesion_del_encargado_solo_sus_sucursales(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos")
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, "encargado_sucursal", [s2])
    activa = sesion(cuentas, beto, a).json()["empresa_activa"]
    assert (activa["rol"], activa["sucursal_ids"]) == ("encargado_sucursal", [str(s2)])

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-012.CA1")
def test_empresa_sugerida_es_la_ultima_usada_o_la_primera_alfabetica(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    dario = cuentas.persona("dario@abasto.test", "Darío Prueba")
    b = cuentas.empresa(ana, "Bodega Prueba SpA")              # el registro fija usuario.ultima_empresa_id = b
    a = cuentas.empresa(carla, "Árbol Prueba SpA"); cuentas.miembro(a, ana, "comprador")
    c = cuentas.empresa(dario, "Comercial Prueba SpA"); cuentas.miembro(c, ana, "comprador", estado="desactivada")
    s = sesion(cuentas, ana).json()
    assert [(e["nombre_fantasia"], e["rol"]) for e in s["empresas"]] == [("Árbol Prueba SpA", "comprador"), ("Bodega Prueba SpA", "administrador")]
    assert s["empresa_sugerida_id"] == str(b)
    cuentas.ejecutar("UPDATE abasto.usuario SET ultima_empresa_id = %(c)s WHERE id = %(u)s", c=c, u=ana.usuario_id)
    assert sesion(cuentas, ana).json()["empresa_sugerida_id"] == str(a)   # c ya no está activa para ella

@pytest.mark.bd
def test_sesion_con_membresia_desactivada_o_empresa_suspendida(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    c = cuentas.empresa(carla, "Comercial Prueba SpA"); cuentas.miembro(c, ana, "comprador", estado="desactivada")
    s = sesion(cuentas, ana, c).json()
    assert (s["empresa_activa"], s["empresa_no_disponible"]) == (None, {"empresa_id": str(c), "motivo": "membresia_desactivada"})
    cuentas.ejecutar("UPDATE abasto.empresa SET estado = 'suspendida', motivo_suspension = 'falta_de_pago', suspendida_en = now() WHERE id = %(c)s", c=c)
    r = sesion(cuentas, carla, c)
    assert (r.status_code, r.json()["empresa_activa"]["estado"]) == (200, "suspendida")

@pytest.mark.bd
@pytest.mark.parametrize(("hace", "requiere"), [(timedelta(minutes=9), False), (timedelta(minutes=11), True), (None, True)])
def test_requiere_reautenticacion(cuentas, hace, requiere: bool) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    assert sesion(cuentas, ana, reautenticado_hace=hace).json()["requiere_reautenticacion"] is requiere

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-012.CA2")
def test_cambiar_empresa_activa_guarda_la_ultima_empresa(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    cuentas.empresa(ana, "Bodega Prueba SpA")
    a = cuentas.empresa(carla, "Árbol Prueba SpA"); cuentas.miembro(a, ana, "comprador")
    r = cuentas.cliente.post("/api/v1/sesion/empresa_activa", headers=cuentas.cabeceras(ana, a, con_clave=False))
    assert (r.status_code, r.json()["empresa_activa"]["id"], r.json()["empresa_activa"]["rol"]) == (200, str(a), "comprador")
    assert cuentas.valor("SELECT ultima_empresa_id FROM abasto.usuario WHERE id = %(u)s", u=ana.usuario_id) == a
    assert sesion(cuentas, ana, a).json()["empresa_activa"]["nombre_fantasia"] == "Árbol Prueba SpA"

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-012.CA2")
def test_empresa_activa_sin_membresia_no_cambia_nada(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    a = cuentas.empresa(carla, "Árbol Prueba SpA")
    r = cuentas.cliente.post("/api/v1/sesion/empresa_activa", headers=cuentas.cabeceras(ana, a, con_clave=False))
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "SIN_EMPRESA_ACTIVA")
    assert cuentas.valor("SELECT ultima_empresa_id FROM abasto.usuario WHERE id = %(u)s", u=ana.usuario_id) is None

def test_clave_alfabetica() -> None:
    assert sorted(["Bodega Prueba SpA", "árbol Prueba SpA", "Ñandú Prueba SpA"], key=clave_alfabetica) == ["árbol Prueba SpA", "Bodega Prueba SpA", "Ñandú Prueba SpA"]
```

```python
# apps/api/pruebas/cuentas/test_usuarios.py
@pytest.mark.bd
def test_aceptar_terminos(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba", terminos_version="0")
    assert cuentas.cliente.get("/api/v1/sesion", headers=cuentas.cabeceras(ana)).json()["terminos_pendientes"] is True
    r = cuentas.cliente.post("/api/v1/usuarios/yo/aceptar_terminos", json={"terminos_version": "1"}, headers=cuentas.cabeceras(ana))
    assert (r.status_code, r.json()["id"]) == (200, str(ana.usuario_id))
    version, aceptados_en = cuentas.fila("SELECT terminos_version, terminos_aceptados_en FROM abasto.usuario WHERE id = %(u)s", u=ana.usuario_id)
    assert version == "1" and aceptados_en is not None
    assert cuentas.cliente.get("/api/v1/sesion", headers=cuentas.cabeceras(ana)).json()["terminos_pendientes"] is False

@pytest.mark.bd
def test_aceptar_otra_version_de_los_terminos(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba", terminos_version="0")
    r = cuentas.cliente.post("/api/v1/usuarios/yo/aceptar_terminos", json={"terminos_version": "0"}, headers=cuentas.cabeceras(ana))
    assert (r.status_code, r.json()["error"]["codigo"]) == (422, "VALIDACION")
    assert {k: r.json()["error"]["campos"][0][k] for k in ("campo", "codigo")} == {"campo": "terminos_version", "codigo": "VALOR_NO_PERMITIDO"}

@pytest.mark.bd
def test_aceptar_terminos_audita_en_cada_empresa(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    cuentas.ejecutar("UPDATE abasto.usuario SET terminos_version = '0' WHERE id = %(u)s", u=ana.usuario_id)
    cuentas.cliente.post("/api/v1/usuarios/yo/aceptar_terminos", json={"terminos_version": "1"}, headers=cuentas.cabeceras(ana, a))
    assert [(f.accion, f.actor_tipo, f.entidad_id) for f in cuentas.auditoria(a) if f.accion == "usuario.terminos_aceptados"] == [("usuario.terminos_aceptados", "usuario", ana.usuario_id)]

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-006.CA2")
def test_cambiar_nombre_se_ve_en_todas_las_empresas(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    c = cuentas.empresa(carla, "Comercial Prueba SpA"); cuentas.miembro(c, ana, "comprador")
    r = cuentas.cliente.patch("/api/v1/usuarios/yo", json={"nombre": "  Ana María Prueba "}, headers={**cuentas.cabeceras(ana, a), "If-Match": '"1"'})
    assert (r.status_code, r.json()["nombre"], r.json()["revision"], r.headers["ETag"]) == (200, "Ana María Prueba", 2, '"2"')
    assert cuentas.valor('SELECT name FROM better_auth."user" WHERE id = %(a)s', a=ana.auth_user_id) == "Ana María Prueba"
    assert cuentas.cliente.get("/api/v1/sesion", headers=cuentas.cabeceras(ana, c)).json()["usuario"]["nombre"] == "Ana María Prueba"
    for empresa_id in (a, c):
        assert ("usuario.nombre_cambiado", ana.usuario_id) in [(f.accion, f.entidad_id) for f in cuentas.auditoria(empresa_id)]

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-006.CA2")
def test_cambiar_nombre_sin_if_match_o_con_revision_vieja(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    r = cuentas.cliente.patch("/api/v1/usuarios/yo", json={"nombre": "Ana María"}, headers=cuentas.cabeceras(ana))
    assert (r.status_code, r.json()["error"]["codigo"]) == (428, "REVISION_REQUERIDA")
    r = cuentas.cliente.patch("/api/v1/usuarios/yo", json={"nombre": "Ana María"}, headers={**cuentas.cabeceras(ana), "If-Match": '"7"'})
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (412, "REVISION_DESACTUALIZADA", {"revision_actual": 1})
    assert cuentas.valor("SELECT nombre FROM abasto.usuario WHERE id = %(u)s", u=ana.usuario_id) == "Ana Prueba"

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-006.CA2")
@pytest.mark.parametrize("nombre", ["A", "   ", "x" * 81])
def test_nombre_fuera_de_largo(cuentas, nombre: str) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    r = cuentas.cliente.patch("/api/v1/usuarios/yo", json={"nombre": nombre}, headers={**cuentas.cabeceras(ana), "If-Match": '"1"'})
    assert (r.status_code, r.json()["error"]["campos"][0]["campo"], r.json()["error"]["campos"][0]["codigo"]) == (422, "nombre", "FORMATO_INVALIDO")

@pytest.mark.bd
def test_cambiar_nombre_no_revierte_los_terminos_aceptados(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba", terminos_version="0")
    cuentas.cliente.post("/api/v1/usuarios/yo/aceptar_terminos", json={"terminos_version": "1"}, headers=cuentas.cabeceras(ana))
    cuentas.cliente.patch("/api/v1/usuarios/yo", json={"nombre": "Ana María"}, headers={**cuentas.cabeceras(ana), "If-Match": '"1"'})
    assert cuentas.valor("SELECT terminos_version FROM abasto.usuario WHERE id = %(u)s", u=ana.usuario_id) == "1"
```

```python
# apps/api/pruebas/cuentas/test_eliminar_cuenta.py
def eliminar(cuentas, persona, empresa_id=None, **opciones):
    return cuentas.cliente.post("/api/v1/usuarios/yo/eliminar", headers=cuentas.cabeceras(persona, empresa_id, **opciones))

def intacta(cuentas, persona) -> bool:
    nombre, eliminado_en = cuentas.fila("SELECT nombre, eliminado_en FROM abasto.usuario WHERE id = %(u)s", u=persona.usuario_id)
    cuentas_ba = cuentas.valor('SELECT count(*) FROM better_auth.account WHERE "userId" = %(a)s', a=persona.auth_user_id)
    return (nombre, eliminado_en, cuentas_ba) == (persona.nombre, None, 1)

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-008.CA1", "RF-PLAT-008.CA4")
def test_baja_completa_conserva_el_id(cuentas) -> None:
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    c = cuentas.empresa(carla, "Comercial Prueba SpA")
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba"); cuentas.miembro(c, ana, "comprador")
    cabeceras = cuentas.cabeceras(ana, c)
    r = cuentas.cliente.post("/api/v1/usuarios/yo/eliminar", headers=cabeceras)
    assert (r.status_code, r.json()["usuario_id"], "Location" in r.headers) == (202, str(ana.usuario_id), False)
    nombre, correo, eliminado_en = cuentas.fila("SELECT nombre, correo, eliminado_en FROM abasto.usuario WHERE id = %(u)s", u=ana.usuario_id)
    assert nombre == "Usuario eliminado" and "ana@abasto.test" not in correo and eliminado_en is not None
    assert cuentas.valor("SELECT estado FROM abasto.membresia WHERE empresa_id = %(c)s AND usuario_id = %(u)s", c=c, u=ana.usuario_id) == "desactivada"
    for tabla in ("account", "session", "member"):
        assert cuentas.valor(f'SELECT count(*) FROM better_auth.{tabla} WHERE "userId" = %(a)s', a=ana.auth_user_id) == 0
    r = cuentas.cliente.get("/api/v1/sesion", headers={k: v for k, v in cabeceras.items() if k != "Idempotency-Key"})
    assert (r.status_code, r.json()["error"]["codigo"]) == (401, "SESION_INVALIDA")
    assert ("usuario.eliminado", "usuario", ana.usuario_id) in [(f.accion, f.actor_tipo, f.actor_usuario_id) for f in cuentas.auditoria(c)]
    assert cuentas.valor("SELECT count(*) FROM abasto.auditoria WHERE empresa_id IS NULL AND accion = 'usuario.eliminado' AND entidad_id = %(u)s", u=ana.usuario_id) == 1

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-008.CA5")
def test_baja_avisa_antes_al_correo_original(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    al_enviar: list[object] = []
    cuentas.espiar_correo(lambda _m: al_enviar.append(cuentas.valor("SELECT eliminado_en FROM abasto.usuario WHERE id = %(u)s", u=ana.usuario_id)))
    assert eliminar(cuentas, ana).status_code == 202
    assert al_enviar == [None]
    [correo] = [c for c in cuentas.correos() if c["tipo"] == "cuenta_eliminada"]
    assert (correo["destinatario"], correo["asunto"]) == ("ana@abasto.test", "Tu cuenta de Abasto fue eliminada")

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-008.CA5")
def test_baja_sin_correo_no_cambia_nada(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    cuentas.correo_que_falla()
    r = eliminar(cuentas, ana)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (503, "SERVICIO_NO_DISPONIBLE", {"servicio": "correo"})
    assert intacta(cuentas, ana)

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-008.CA2")
@pytest.mark.parametrize("estado", ["activa", "suspendida", "por_eliminar"])
def test_ultimo_administrador_no_se_da_de_baja(cuentas, estado: str) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA", estado=estado)
    r = eliminar(cuentas, ana)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (409, "ULTIMO_ADMINISTRADOR", {"empresa_id": str(a)})
    assert r.json()["error"]["mensaje"] == "Antes de eliminar tu cuenta, nombra a otro Administrador en Ferretería Prueba Uno SpA o pide el borrado de la empresa."
    assert intacta(cuentas, ana) and cuentas.correos() == []

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-008.CA2")
def test_con_otro_administrador_la_baja_pasa(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    cuentas.miembro(a, cuentas.persona("beto@abasto.test", "Beto Prueba"), "administrador")
    assert eliminar(cuentas, ana).status_code == 202

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-008.CA3")
def test_super_admin_no_se_da_de_baja(cuentas) -> None:
    fundador = cuentas.persona("fundador@abasto.test", "Fundador Prueba", super_admin=True)
    r = eliminar(cuentas, fundador)
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "SIN_PERMISO")
    assert intacta(cuentas, fundador)

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-008.CA1")
@pytest.mark.parametrize("hace", [timedelta(minutes=11), None])
def test_baja_exige_reautenticacion(cuentas, hace) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    r = eliminar(cuentas, ana, reautenticado_hace=hace)
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "REAUTENTICACION_REQUERIDA")
    assert intacta(cuentas, ana) and cuentas.correos() == []
```

```python
# apps/api/pruebas/cuentas/test_registro.py
def registrar(cuentas, persona, nombre="Ferretería Prueba Uno SpA", cliente=None):
    return (cliente or cuentas.cliente).post("/api/v1/registro", json={"nombre_fantasia": nombre}, headers=cuentas.cabeceras(persona))

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-010.CA2", "RF-PLAT-010.CA6", "RF-API-008.CA2", "RF-PLAT-013.CA3")
def test_registro_crea_todo_en_una_transaccion(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    r = registrar(cuentas, ana)
    assert (r.status_code, r.headers["Location"]) == (201, "/api/v1/empresa")
    e = r.json(); empresa_id = UUID(e["id"])
    assert set(e) == {"id", "nombre_fantasia", "razon_social", "rut", "rubro", "sistema_ventas", "estado", "origen_alta", "creado_en", "revision"}
    assert {k: e[k] for k in ("nombre_fantasia", "razon_social", "rut", "rubro", "sistema_ventas", "estado", "origen_alta", "revision")} == {
        "nombre_fantasia": "Ferretería Prueba Uno SpA", "razon_social": None, "rut": None, "rubro": None, "sistema_ventas": None,
        "estado": "activa", "origen_alta": "autoservicio", "revision": 1}
    creado_en, ultima = cuentas.fila("SELECT creado_en, ultima_actividad_en FROM abasto.empresa WHERE id = %(e)s", e=empresa_id)
    assert ultima == creado_en
    plan = cuentas.fila("SELECT p.codigo, pa.desde, pa.hasta, pa.precio_acordado_clp, pa.forma_cobro, pa.limites_propios FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id WHERE pa.empresa_id = %(e)s", e=empresa_id)
    assert tuple(plan) == ("gratis", creado_en, None, Decimal("0"), None, {})
    assert cuentas.filas("SELECT codigo, nombre, rol, vende_al_publico, activa FROM abasto.sucursal WHERE empresa_id = %(e)s", e=empresa_id) == [("principal", "Sucursal principal", "sucursal", True, True)]
    assert cuentas.filas("SELECT usuario_id, rol, estado FROM abasto.membresia WHERE empresa_id = %(e)s", e=empresa_id) == [(ana.usuario_id, "administrador", "activa")]
    assert cuentas.valor("SELECT ultima_empresa_id FROM abasto.usuario WHERE id = %(u)s", u=ana.usuario_id) == empresa_id

@pytest.mark.bd
@pytest.mark.criterio("RF-API-008.CA2")
def test_registro_deja_la_organizacion_y_el_miembro_en_better_auth(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    empresa_id = registrar(cuentas, ana).json()["id"]
    assert cuentas.valor("SELECT name FROM better_auth.organization WHERE id = %(e)s", e=empresa_id) == "Ferretería Prueba Uno SpA"
    assert cuentas.valor('SELECT count(*) FROM better_auth.member WHERE "organizationId" = %(e)s AND "userId" = %(a)s', e=empresa_id, a=ana.auth_user_id) == 1

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-010.CA2")
def test_registro_audita_y_avisa_al_super_admin(cuentas) -> None:
    fundador = cuentas.persona("fundador@abasto.test", "Fundador Prueba", super_admin=True)
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    empresa_id = UUID(registrar(cuentas, ana).json()["id"])
    assert [(f.actor_tipo, f.actor_usuario_id, f.entidad, f.entidad_id) for f in cuentas.auditoria(empresa_id) if f.accion == "empresa.creada"] == [("usuario", ana.usuario_id, "empresa", empresa_id)]
    assert cuentas.filas("SELECT evento, requiere_correo FROM abasto.notificacion WHERE usuario_id = %(s)s", s=fundador.usuario_id) == [("empresa.creada", False)]

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-010.CA4")
def test_registro_que_falla_no_deja_ninguna_fila(cuentas, monkeypatch, eventos_sentry) -> None:
    async def falla(_sesion, _empresa) -> None:
        raise RuntimeError("falla simulada")
    monkeypatch.setattr(crear, "PASOS_AL_CREAR_EMPRESA", (*crear.PASOS_AL_CREAR_EMPRESA, crear.PasoAlCrearEmpresa("falla", "prueba", falla)))
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    r = registrar(cuentas, ana, cliente=cuentas.cliente_sin_relanzar)
    assert (r.status_code, r.json()["error"]["codigo"]) == (500, "ERROR_INTERNO")
    for tabla in ("abasto.empresa", "abasto.plan_asignado", "abasto.sucursal", "abasto.membresia", "abasto.auditoria", "abasto.notificacion", "better_auth.organization", "better_auth.member"):
        assert cuentas.valor(f"SELECT count(*) FROM {tabla}") == 0, tabla
    assert cuentas.valor("SELECT ultima_empresa_id FROM abasto.usuario WHERE id = %(u)s", u=ana.usuario_id) is None
    assert len(eventos_sentry) == 1

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-010.CA5")
def test_ya_tiene_empresa(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    c = cuentas.empresa(carla, "Comercial Prueba SpA"); cuentas.miembro(c, ana, "comprador")
    r = registrar(cuentas, ana)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (409, "YA_TIENE_EMPRESA", "Ya eres parte de una empresa en Abasto, así que no puedes crear otra.")
    assert cuentas.valor("SELECT count(*) FROM abasto.empresa") == 1
    cuentas.ejecutar("UPDATE abasto.membresia SET estado = 'desactivada', desactivada_en = now() WHERE usuario_id = %(u)s", u=ana.usuario_id)
    assert registrar(cuentas, ana).status_code == 201   # una membresía desactivada no cuenta

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-010.CA5")
async def test_dos_registros_a_la_vez_dejan_una_empresa(cuentas, monkeypatch) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    barrera = asyncio.Barrier(2); original = crear._bloquear_usuario
    async def bloquear_tras_la_barrera(sesion) -> None:
        await barrera.wait(); await original(sesion)
    monkeypatch.setattr(crear, "_bloquear_usuario", bloquear_tras_la_barrera)
    async def uno(nombre: str) -> str:
        try:
            async with sesion_de_empresa(cuentas.motor_api, cuentas.contexto(ana, None, rol="usuario", actor_tipo="usuario")) as sesion:
                await crear.crear_empresa(sesion, crear.DatosEmpresaNueva(nombre, "autoservicio", ana.usuario_id))
            return "creada"
        except ErrorAbasto as error:
            return error.codigo.value
    assert sorted(await asyncio.gather(uno("Ferretería Prueba Uno SpA"), uno("Ferretería Prueba Dos SpA"))) == ["YA_TIENE_EMPRESA", "creada"]
    assert cuentas.valor("SELECT count(*) FROM abasto.membresia WHERE usuario_id = %(u)s", u=ana.usuario_id) == 1

@pytest.mark.bd
def test_super_admin_no_registra_empresa(cuentas) -> None:
    fundador = cuentas.persona("fundador@abasto.test", "Fundador Prueba", super_admin=True)
    r = registrar(cuentas, fundador)
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "SIN_PERMISO")
    assert cuentas.valor("SELECT count(*) FROM abasto.empresa") == 0

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-010.CA2", "RF-PLAT-010.CA6")
@pytest.mark.parametrize(("cuerpo", "campo", "codigo"), [
    ({"nombre_fantasia": "F"}, "nombre_fantasia", "FORMATO_INVALIDO"),
    ({"nombre_fantasia": "x" * 81}, "nombre_fantasia", "FORMATO_INVALIDO"),
    ({"nombre_fantasia": "Ferretería Prueba Uno SpA", "rut": "76123456-K"}, "rut", "CAMPO_NO_PERMITIDO"),
    ({"nombre_fantasia": "Ferretería Prueba Uno SpA", "sucursal_nombre": "Casa matriz"}, "sucursal_nombre", "CAMPO_NO_PERMITIDO"),
])
def test_registro_con_datos_no_validos(cuentas, cuerpo, campo: str, codigo: str) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    r = cuentas.cliente.post("/api/v1/registro", json=cuerpo, headers=cuentas.cabeceras(ana))
    assert (r.status_code, r.json()["error"]["campos"][0]["campo"], r.json()["error"]["campos"][0]["codigo"]) == (422, campo, codigo)

FILAS_RF_BD_029_CA2 = frozenset({"empresa", "configuracion_motor", "calendario", "correlativo", "resumen_empresa", "onboarding", "plan_asignado", "sucursal", "membresia"})
"""Las filas que 07 RF-BD-029.CA2 manda crear con la empresa ("la sucursal inicial" y "la membresía" van sin comillas en 07)."""

def test_pasos_al_crear_empresa_y_filas_pendientes() -> None:
    assert [(p.nombre, p.fila) for p in crear.PASOS_AL_CREAR_EMPRESA] == [("plan_asignado", "plan_asignado"), ("sucursal_principal", "sucursal"), ("membresia_administrador", "membresia")]
    assert crear.FILAS_PENDIENTES == {"resumen_empresa": "B2", "calendario": "B3", "configuracion_motor": "B4", "correlativo": "B6", "onboarding": "B7"}
    assert {"empresa"} | {p.fila for p in crear.PASOS_AL_CREAR_EMPRESA} | set(crear.FILAS_PENDIENTES) == FILAS_RF_BD_029_CA2
    assert tablas_entre_comillas(texto_del_criterio(RUTA_07, "RF-BD-029", "CA2")) <= FILAS_RF_BD_029_CA2
```

```python
# apps/api/pruebas/cuentas/test_ultima_actividad.py
async def auditar(cuentas, persona, empresa_id, *, rol: str, actor_tipo: str) -> None:
    async with sesion_de_empresa(cuentas.motor_api, cuentas.contexto(persona, empresa_id, rol=rol, actor_tipo=actor_tipo)) as sesion:
        await registrar_auditoria(sesion, Accion("usuario.nombre_cambiado"), "usuario", persona.usuario_id, None, None, None)

def con_actividad_de_hace(cuentas, empresa_id, minutos: int):
    cuentas.ejecutar("UPDATE abasto.empresa SET ultima_actividad_en = now() - make_interval(mins => %(m)s) WHERE id = %(e)s", m=minutos, e=empresa_id)
    return cuentas.fila("SELECT ultima_actividad_en, revision FROM abasto.empresa WHERE id = %(e)s", e=empresa_id)

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-013.CA1")
async def test_accion_de_usuario_fija_la_ultima_actividad_sin_subir_la_revision(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba"); a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    antes, revision = con_actividad_de_hace(cuentas, a, 60)
    await auditar(cuentas, ana, a, rol="administrador", actor_tipo="usuario")
    despues, revision_despues = cuentas.fila("SELECT ultima_actividad_en, revision FROM abasto.empresa WHERE id = %(e)s", e=a)
    assert despues > antes and revision_despues == revision == 1

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-013.CA1")
async def test_ultima_actividad_respeta_la_resolucion(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba"); a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    antes, _ = con_actividad_de_hace(cuentas, a, 14)     # actividad_resolucion_minutos = 15
    await auditar(cuentas, ana, a, rol="administrador", actor_tipo="usuario")
    assert cuentas.valor("SELECT ultima_actividad_en FROM abasto.empresa WHERE id = %(e)s", e=a) == antes

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-013.CA2")
@pytest.mark.parametrize(("rol", "actor_tipo"), [("sistema", "sistema"), ("administrador", "abastin"), ("soporte_escritura", "super_admin")])
async def test_super_admin_sistema_y_abastin_no_cambian_la_ultima_actividad(cuentas, rol: str, actor_tipo: str) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba"); a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    actor = cuentas.persona("fundador@abasto.test", "Fundador Prueba", super_admin=True) if actor_tipo == "super_admin" else ana
    antes, _ = con_actividad_de_hace(cuentas, a, 60)
    await auditar(cuentas, actor, a, rol=rol, actor_tipo=actor_tipo)
    assert cuentas.valor("SELECT ultima_actividad_en FROM abasto.empresa WHERE id = %(e)s", e=a) == antes
```

Para el caso del super-admin, `cuentas.contexto` pone un `acceso_soporte_id` = `uuid4()`: `app.fijar_contexto` solo exige que no sea nulo con rol de soporte (07 RF-BD-004.CA4), y ni el `UPDATE` de `empresa` (política Esp, `id = app.empresa_actual()`) ni el `INSERT` en `auditoria` dependen de `app.soporte_vigente()`. Así la prueba no depende de la fixture `dos_empresas` de la Tarea 6, que puede unirse después.

```python
# apps/api/pruebas/migraciones/test_revision_usuario_y_actividad.py
@pytest.mark.bd
def test_revision_del_usuario_sube_solo_con_nombre_o_correo(conexion_desechable) -> None:
    auth_id = insertar_usuario_ba(conexion_desechable, "ana@abasto.test", "Ana Prueba")    # el espejo crea abasto.usuario
    leer = lambda: conexion_desechable.execute("SELECT revision FROM abasto.usuario WHERE auth_user_id = %s", (auth_id,)).fetchone()[0]
    assert leer() == 1
    conexion_desechable.execute("UPDATE abasto.usuario SET ultimo_acceso_en = now() WHERE auth_user_id = %s", (auth_id,)); assert leer() == 1
    conexion_desechable.execute('UPDATE better_auth."user" SET name = %s WHERE id = %s', ("Ana María", auth_id)); assert leer() == 2

@pytest.mark.bd
def test_empresa_no_sube_la_revision_por_la_ultima_actividad(conexion_desechable) -> None:
    empresa_id = insertar_empresa(conexion_desechable, "Ferretería Prueba Uno SpA")
    leer = lambda: conexion_desechable.execute("SELECT revision, actualizado_en FROM abasto.empresa WHERE id = %s", (empresa_id,)).fetchone()
    revision, actualizado_en = leer()
    conexion_desechable.execute("UPDATE abasto.empresa SET ultima_actividad_en = now() + interval '1 second' WHERE id = %s", (empresa_id,))
    assert leer() == (revision, actualizado_en)
    conexion_desechable.execute("UPDATE abasto.empresa SET nombre_fantasia = %s WHERE id = %s", ("Ferretería Prueba Dos SpA", empresa_id))
    assert leer()[0] == revision + 1
```

`insertar_usuario_ba` e `insertar_empresa` son ayudantes del módulo que usan la conexión `postgres` de `conexion_desechable` solo para preparar filas; `texto_del_criterio(ruta, id, ca)` y `tablas_entre_comillas(texto)` leen la línea del CA en 07 y los nombres entre comillas invertidas que son tablas de `abasto` en `Base.metadata` (van en `apps/api/pruebas/utiles_especificacion.py`, junto a los lectores de B0).

```ts
// apps/web/src/api/esquema.test-d.ts (se agrega a la prueba de B0)
test("RF-API-008.CA3 · la sesión trae funciones, límites y uso de C6", () => {
  type Activa = NonNullable<components["schemas"]["RespuestaSesion"]["empresa_activa"]>;
  expectTypeOf<keyof Activa["limites"]>().toEqualTypeOf<"limite_sucursales" | "limite_usuarios" | "limite_productos">();
  expectTypeOf<Activa["uso"]>().toEqualTypeOf<Activa["limites"]>();
  expectTypeOf<Activa["funciones"]["onboarding_conversacional"]>().toEqualTypeOf<boolean>();
  expectTypeOf<components["schemas"]["RespuestaSesion"]["terminos_pendientes"]>().toEqualTypeOf<boolean>();
});
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/cuentas apps/api/pruebas/migraciones/test_revision_usuario_y_actividad.py -v; npm run prueba -w apps/web`
Expected: `ModuleNotFoundError: No module named 'abasto_api.empresas'` al recoger `apps/api/pruebas/cuentas` (el `conftest.py` importa `abasto_api.empresas.crear`), los dos casos de migración en rojo (`column "revision" does not exist` y un `AssertionError`, porque hoy cambiar `ultima_actividad_en` sube la revisión de la empresa), y en Vitest `Property 'RespuestaSesion' does not exist`.

- [ ] **Step 3: Escribir la revisión de Alembic**

`uv run alembic revision -m "revision_usuario_y_actividad_empresa"` con `down_revision` = la cabeza que da `uv run alembic -c apps/api/alembic.ini heads` justo antes de unir; si cambió al rebasar, se vuelve a apuntar `down_revision` (D43). `upgrade`: `ALTER TABLE abasto.usuario ADD COLUMN revision integer NOT NULL DEFAULT 1`; `CREATE FUNCTION app.subir_revision_usuario() RETURNS trigger LANGUAGE plpgsql SET search_path = ''` (si `NEW.nombre IS DISTINCT FROM OLD.nombre OR NEW.correo IS DISTINCT FROM OLD.correo`, `NEW.revision := OLD.revision + 1`), con `EXECUTE` revocado a `PUBLIC` y el disparador `usuario_subir_revision BEFORE UPDATE ON abasto.usuario FOR EACH ROW`; `CREATE FUNCTION app.marcar_actualizacion_empresa()` (devuelve `NEW` sin cambios si `(to_jsonb(NEW) - 'ultima_actividad_en') = (to_jsonb(OLD) - 'ultima_actividad_en')`; si no, lo mismo que `app.marcar_actualizacion()`), y el reemplazo del disparador de actualización de `abasto.empresa` por uno que la llama; `GRANT UPDATE (ultima_actividad_en) ON abasto.empresa TO abasto_api` con su fila en `infra/sql/matriz_grants.csv`, solo si la Tarea 2 no lo dio; y, solo si hace falta (ver las decisiones), `CREATE OR REPLACE` de `app.espejo_usuario` y de `app.borrar_cuenta_usuario` con el mismo dueño, `search_path` y `EXECUTE`, copiando su cuerpo de `main` y cambiando solo lo que dice la decisión. Ninguna de las dos funciones nuevas es `SECURITY DEFINER`, así que `FUNCIONES_PENDIENTES` y §3.3.4 no cambian. `downgrade` deshace todo en el orden inverso y vuelve a poner `app.marcar_actualizacion()` en `empresa`. Se agregan `usuario.revision` a `campos_requeridos.txt` y `revision: Mapped[int]` al modelo de `usuario`, para que la prueba de deriva de B0 siga en verde.

- [ ] **Step 4: Implementar los esquemas, la sesión, la baja, la creación de la empresa y las rutas**

- `cuentas/sesion.py`: `armar_sesion` lee en una transacción de usuario `id, correo, nombre, es_super_admin, revision, terminos_version, ultima_empresa_id` de `abasto.usuario` (fila del contexto) y `app.empresas_del_usuario(usuario_id)`, ordenadas con `clave_alfabetica` (NFKD, sin caracteres de la categoría `Mn`, `casefold`). Si `emp` (el parámetro, que la ruta toma de `registros.empresa_actual.get()`; `contexto_de_sesion` deja `contexto.empresa_id` en `None`) es una de esas empresas, arma el contexto de esa membresía (la resolución de la Tarea 8) y, en una `sesion_de_empresa`, lee `sucursal_ids` (`SELECT id FROM abasto.sucursal WHERE activa AND eliminado_en IS NULL ORDER BY codigo`, que la RLS filtra), `plan_codigo` (el `codigo` del plan de la fila de `plan_asignado` con `hasta IS NULL`) y C6 con `funcion_habilitada`, `limite` y `uso` para cada campo de `FuncionesPlan` y `CifrasPlan`. Si `emp` no es una membresía activa, `empresa_activa` es nula y `empresa_no_disponible` lleva `membresia_desactivada` o `sin_membresia` según el error de la resolución. `empresa_sugerida_id` se llena solo cuando `empresa_activa` es nula y hay empresas: `ultima_empresa_id` si está entre ellas, si no la primera. `terminos_pendientes` y `terminos_version_vigente` son los de `identidad` (la 8 los lee en cada petición, sin caché); `requiere_reautenticacion` = no `reautenticacion_vigente(identidad, claves, ahora)` (la misma regla que `exigir_reautenticacion`: `reauth_en` nulo o más antiguo que `reautenticacion_vigencia_minutos`).
- `rutas/usuarios.py`: `aceptar_terminos`, en una transacción de usuario, valida la versión, escribe `terminos_version` y `terminos_aceptados_en = now()` solo si cambian, y luego `auditar_en_cada_empresa`; `cambiar_nombre` bloquea y compara la revisión, llama a `app.cambiar_nombre_usuario`, relee el usuario (el espejo ya copió el nombre y el disparador subió la revisión) y audita en cada empresa con `antes = {"nombre": ...}` y `despues = {"nombre": ...}`; `eliminar` llama a `eliminar_cuenta`.
- `cuentas/baja.py`: `eliminar_cuenta` (1) lee las empresas del usuario; (2) por cada una en estado `activa`, `suspendida` o `por_eliminar` donde es Administrador, cuenta en su `sesion_de_empresa` las membresías `activa` de rol `administrador` con `FOR UPDATE` y, si es la única, lanza `ULTIMO_ADMINISTRADOR` con el mensaje y el `detalle` de Interfaces (la primera por `clave_alfabetica`); (3) envía `MensajeCorreo` de tipo `cuenta_eliminada` al correo actual y, si `ResultadoEnvio.estado` es `fallido` o el adaptador lanza, responde 503 `SERVICIO_NO_DISPONIBLE` (`correo`); (4) escribe `usuario.eliminado` en cada empresa con `auditar_en_cada_empresa`; (5) en una transacción de usuario, `SELECT app.borrar_cuenta_usuario(:usuario_id)` y lee `eliminado_en`. Si el disparador diferido `app.exigir_administrador` rechaza el último paso (dos Administradores que se dan de baja a la vez), el error se traduce a 409 `ULTIMO_ADMINISTRADOR` con el mismo texto.
- `empresas/crear.py` y `rutas/registro.py`: la ruta exige que el usuario no sea super-admin (403 `SIN_PERMISO`), pasa por `con_idempotencia`, abre una `sesion_de_empresa` con el contexto de usuario de `contexto_de_usuario`, llama a `crear_empresa(sesion, DatosEmpresaNueva(datos.nombre_fantasia, "autoservicio", identidad.usuario_id))`, confirma y responde `respuesta_creada(EmpresaRegistrada(...), "/api/v1/empresa")`. Los pasos: `plan_asignado` con `plan_id` = la fila de `app.plan_vigente('gratis')`, `desde` = `now()`, `precio_acordado_clp` = 0, `forma_cobro` nula y `limites_propios` = `{}`; `sucursal_principal` con `codigo` = `principal`, `nombre` = `Sucursal principal`, `rol` = `sucursal`, `vende_al_publico` y `activa` verdaderos; `membresia_administrador` con `rol` = `administrador` y `estado` = `activa`. La auditoría `empresa.creada` lleva en `despues` `nombre_fantasia`, `estado` y `origen_alta`.
- `auditoria/registro.py`: la sentencia de `ultima_actividad_en` de Interfaces. Como el actor es `usuario` también en el registro (contexto `sistema` con `actor_tipo` = `usuario`), el `UPDATE` corre ahí pero no cambia nada: `ultima_actividad_en` ya es `creado_en`, dentro de la resolución.
- `aplicacion.py`: incluye `sesion.enrutador`, `usuarios.enrutador` y `registro.enrutador` en el enrutador de `/api/v1`.

Después: `uv run python -m abasto_api.contrato exportar` y `npm run tipos:api -w apps/web`. En 07 se corrigen: la tabla de `usuario` (columna `revision`, "sube solo con `nombre` o `correo`; la lee el `If-Match` de `PATCH /api/v1/usuarios/yo`"); la nota bajo `empresa` ("cambiar solo `ultima_actividad_en` no sube `revision` ni `actualizado_en`"); y en RF-API-008, las filas de `GET /api/v1/sesion` (salida de esta tarea; `tiene_2fa` y `requiere_2fa` desde B10 por C3, `acceso_soporte` desde B2), `POST /api/v1/registro` (entrada `nombre_fantasia`, por RF-PLAT-010.CA2 y CA6), `POST /api/v1/usuarios/yo/eliminar` (202 `{usuario_id, eliminado_en}`; 503 `SERVICIO_NO_DISPONIBLE` `correo` si el aviso no sale) y la fila nueva `POST /api/v1/sesion/empresa_activa` (U, sin cuerpo, `RespuestaSesion`, sin control; C7).

- [ ] **Step 5: Ver que pasan**

Run: `uv run pytest apps/api/pruebas/cuentas apps/api/pruebas/migraciones/test_revision_usuario_y_actividad.py -v && npm run prueba -w apps/web && uv run python -m abasto_api.contrato verificar && npm run tipos:api -w apps/web && git diff --exit-code apps/web/src/api/esquema.d.ts`
Expected: `49 passed` en pytest: `test_sesion.py` 11 (con 3 casos de `test_requiere_reautenticacion`), `test_usuarios.py` 9 (con 3 de largo), `test_eliminar_cuenta.py` 10 (con 3 estados y 2 de reautenticación), `test_registro.py` 12 (con 4 de datos no válidos), `test_ultima_actividad.py` 5 (con 3 actores) y 2 de migración. Vitest con `Type Errors: no errors` y la prueba nueva en verde, `verificar` sin mensaje y el diff vacío.

- [ ] **Step 6: Verificación completa**

Run: `uv run python -m infra.ci.verificar_local`
Expected: todo en verde, incluidas la prueba de deriva y la de igualdad de `SECURITY DEFINER` (sin cambios en `FUNCIONES_PENDIENTES`), la regla de sesiones (ninguna transacción fuera del adaptador; las lecturas de `current_setting('app.actor_tipo', true)` no son escrituras de contexto), la de errores con el enum y la del contrato al día. La prueba de punta a punta con la web (registrarse, crear la empresa y verla en la barra) es de las Tareas 16 y 18; aquí basta la API.

- [ ] **Step 7: Commit**

```bash
git add apps/api/src/abasto_api/rutas apps/api/src/abasto_api/empresas apps/api/src/abasto_api/cuentas apps/api/src/abasto_api/esquemas/cuentas.py apps/api/src/abasto_api/auditoria/registro.py apps/api/src/abasto_api/errores/catalogo.py apps/api/src/abasto_api/aplicacion.py apps/api/src/abasto_api/modelos apps/api/migraciones/versions apps/api/pruebas apps/api/openapi.json apps/web/src/api infra/sql/matriz_grants.csv docs/requerimientos/07-modelo-de-datos-y-api.md
git commit -m "feat(api): sesión, cuenta del usuario y registro de la empresa en Gratis"
```
