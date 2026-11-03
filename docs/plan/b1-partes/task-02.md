### Task 2: Contexto C7 en la base, tablas raíz y sesiones con contexto

**Revisión de Alembic (D43):** sí: `contexto_c7_y_tablas_raiz` sobre la de la Tarea 1.

Cumple 07 RF-BD-004.CA1 a CA5 y CA7, y CA6 en la parte del contexto `sistema` del trabajador (la variante que relee el rol de quien pidió el trabajo es de 06 RF-SEG-005.CA1 para `cargas.procesar` y `documentos.exportar`, diferida a B3 en el encabezado); 07 RF-BD-002.CA1 a CA5; 06 RF-SEG-003.CA1, CA4 (cierra el adelanto de B0, Tarea 9 de B0), CA5 y CA6; 06 RF-SEG-004.CA1, CA2, CA3 y CA5. Sus pruebas también nombran 07 RF-BD-006.CA2, RF-BD-006.CA5 (sin la política por membresía), RF-BD-010.CA8 y 06 RF-SEG-001.CA1 y CA5, porque `empresa` y `usuario` nacen aquí; esos CA los declara cumplidos la Tarea 3, dueña de RF-BD-006, RF-BD-010 y RF-SEG-001, que agrega lo que falta y no repite estas pruebas (decisión T2-9).

Rama `b1/t02-contexto-c7-y-tablas-raiz`, desde `main` con la Tarea 1 unida.

**Files:**
- Create: `apps/api/migraciones/versions/20261102_1210_<rev>_contexto_c7_y_tablas_raiz.py` (`down_revision` = la revisión `better_auth_<v>` de la Tarea 1; es la cabeza al terminar)
- Modify: `apps/api/src/abasto_api/bd/adaptador.py` (contexto C7 y sesiones), `apps/api/src/abasto_api/modelos/plataforma.py` (`Usuario`, `Empresa`; FK `creado_por` de `Plan` y `ConfiguracionPlataforma`), `apps/api/src/abasto_api/modelos/maestros.py` (FK `creado_por` y `actualizado_por` de `Feriado`), `apps/api/src/abasto_api/modelos/__init__.py`
- Modify: `infra/ci/importaciones.py` (regla de sesiones ampliada)
- Modify: `infra/sql/matriz_grants.csv`, `infra/sql/tablas_plataforma.txt`, `apps/api/pruebas/catalogo/campos_requeridos.txt`, `docs/privacidad/inventario.md`
- Create: `apps/api/pruebas/utiles_contexto.py` (solo esta tarea lo crea; las Tareas 3 y 4 le suman funciones sin cambiar las de aquí); Modify: `apps/api/pruebas/conftest.py` (fixtures; `motores_de_una_conexion` se define solo aquí), `apps/api/pruebas/utiles_bd.py` (ayudantes de máquinas de estado), `apps/api/pruebas/catalogo_bd.py` (dos reglas)
- Modify: `docs/requerimientos/07-modelo-de-datos-y-api.md` (RF-BD-002, RF-BD-004, RF-BD-006, RF-BD-010 y §3.3.5) y `docs/requerimientos/06-arquitectura-seguridad-y-rnf.md` (fila `p_sucursal_ids` de RF-SEG-003), citando las decisiones T2-1 a T2-8
- Test: `apps/api/pruebas/bd/test_contexto_c7.py`, `apps/api/pruebas/bd/test_tablas_raiz.py`, `apps/api/pruebas/bd/test_transiciones.py`, `apps/api/pruebas/bd/test_sesiones.py`; Modify: `apps/api/pruebas/calidad/test_regla_sesiones.py`, `apps/api/pruebas/aislamiento/test_estructura.py`, `apps/api/pruebas/aislamiento/test_roles_y_privilegios.py` (solo marcas)

**Decisiones del plan (Tarea 2).** El controlador del plan las pasa a la tabla "Desviaciones y decisiones del plan" del encabezado al unir las partes.

- T2-1. Decisión del plan: `usuario` se crea sin `tiene_2fa` ni `segundo_factor_restablecido_en`, y `campos_requeridos.txt` no los lista — por qué: C3 y la Global Constraint "no se crean campos que existen solo para la 2FA" mandan sobre el "exactamente" de RF-BD-010.CA1 — costo si me equivoco: una revisión de B10 que agrega dos columnas con defecto (`false` y nulo), sin migración de datos. La tarea anota en 07 RF-BD-010, en las dos filas, "(B10, C3)". Aprueba 07.
- T2-2. Decisión del plan: `empresa.corrida_vigente_id` nace sin su FK compuesta a `corrida_motor`, que llega en B4 con esa tabla y su revisión — por qué: `corrida_motor` no existe y una FK no puede apuntar a una tabla futura — costo si me equivoco: ninguno mientras nadie escriba la columna; B4 agrega `fk_empresa_id_corrida_vigente_id_corrida_motor DEFERRABLE INITIALLY DEFERRED` y debe validar que la columna esté nula. Se anota en 07 RF-BD-010 ("FK desde B4").
- T2-3. Decisión del plan: la política de `usuario` "tiene una membresía visible en la empresa del contexto" (`usuario_de_mi_empresa`) la crea la Tarea 3, con `membresia`; aquí quedan `usuario_propio`, `usuario_plataforma` y `usuario_actualiza_propio`. Las cuatro se escriben ya en 07 RF-BD-006 con su texto exacto (Step 7) — por qué: la política lee `abasto.membresia`, que nace en la Tarea 3 — costo si me equivoco: entre la Tarea 2 y la 3 un Administrador no ve a sus compañeros; nada lo usa todavía.
- T2-4. Decisión del plan: `empresa` lleva, además de las dos políticas de RF-BD-006.CA2, dos restrictivas de solo lectura del soporte (`empresa_soporte_inserta`, `empresa_soporte_cambia`, con `app.puede_escribir()`), y la Tarea 3 decide la de vigencia del soporte con `app.soporte_vigente()` cuidando que no tape el contexto de plataforma (por ejemplo, `USING ((SELECT app.es_plataforma()) OR (SELECT app.soporte_vigente()))`) — por qué: sin ellas un acceso `soporte_lectura` podría cambiar los datos de la empresa (07 RF-BD-005.CA5 rige para las [T], y `empresa` es Esp) — costo si me equivoco: borrar dos políticas con una revisión. Aprueba 07.
- T2-5. Decisión del plan: `app.fijar_contexto` rechaza con `CONTEXTO_INVALIDO`, además de los casos de RF-BD-004.CA4: `p_es_plataforma` nulo; rol `plataforma` sin `p_es_plataforma`; `p_es_plataforma` con un rol que no sea `plataforma` ni `sistema`; un `p_acceso_soporte_id` con un rol que no es de soporte; un rol de empresa (Administrador, Comprador, Encargado, soporte) sin empresa; rol `sistema` sin empresa ni `p_es_plataforma`; `p_actor_tipo` fuera de `usuario`, `super_admin`, `sistema`, `abastin`; `p_solicitud_id` nulo o vacío; y `p_sucursal_ids` nulo, mal formado (no `todas` ni un arreglo `uuid[]` de una dimensión sin nulos), `todas` para el Encargado o una lista para otro rol (RF-BD-004.CA5 dice qué lleva cada rol; `usuario` lleva `todas`) — por qué: cada combinación es un error de la API, y fallar cerrado es lo de 06 §3.2 — costo si me equivoco: un contexto válido que no se previó falla con 500 y se ve en la primera prueba que lo use; se quita una condición en una revisión. Aprueba 07.
- T2-6. Decisión del plan: `sesion_de_empresa` abre también el contexto de rol `usuario` sin empresa (las rutas U de 07 RF-API-008, "sin empresa", RF-BD-004.CA4), y `sesion_de_plataforma` solo el de `p_es_plataforma = true` sin empresa — por qué: RF-SEG-003.CA4 admite solo esas dos funciones, y el contexto U no es de plataforma — costo si me equivoco: renombrar una función en las rutas U (Tareas 8 y 10).
- T2-7. Decisión del plan: la sesión fija el contexto con un evento `after_begin` de SQLAlchemy, que ejecuta `app.fijar_contexto` como primera sentencia de cada transacción de la sesión, también después de un `commit` intermedio; `cambiar_contexto_a_sistema` vale solo hasta el fin de esa transacción, y la siguiente vuelve al contexto con que se abrió la sesión — por qué: RF-SEG-003.CA1 dice "cada transacción", y un `commit` intermedio dejaría una transacción sin contexto — costo si me equivoco: bajo; un `commit` intermedio de un registro debe volver a cambiar de contexto.
- T2-8. Decisión del plan: `app.validar_transicion()` es un disparador genérico `SECURITY INVOKER` que toma la entidad de `TG_TABLE_NAME` (la entidad de `transicion_permitida` es el nombre de la tabla de 07, decisión de la Tarea 4 de B0), y cada tabla con máquina lleva el disparador `<tabla>_validar_transicion BEFORE INSERT OR UPDATE OF estado` y el CHECK `ck_<tabla>_estado_valido`. La prueba de RF-BD-002.CA4 recorre todos los pares de todas las entidades sembradas sobre tablas sombra `prueba_maquinas.<entidad>` (sin los CHECK de cada tabla, que harían imposible armar una fila válida por par), y una regla de catálogo exige el disparador en toda tabla de `abasto` con `estado` y que su CHECK tenga exactamente los estados de su máquina — por qué: así el recorrido de pares cubre desde hoy las máquinas de las tablas que llegan después, sin fábricas de filas por tabla — costo si me equivoco: si una tabla futura no se llama como su entidad, necesita un argumento del disparador; se agrega `TG_ARGV[0]` en una revisión.
- T2-9. Decisión del plan: las pruebas de RF-BD-006.CA2, RF-BD-006.CA5, RF-BD-010.CA8 y RF-SEG-001.CA1 y CA5 sobre `empresa` y `usuario` viven en esta tarea y llevan su marca `criterio`, pero el CA se declara en la Tarea 3 (regla de cobertura del esquema: un CA en una sola tarea) — por qué: las tablas nacen aquí y su prueba debe nacer con ellas (Global Constraint de migraciones) — costo si me equivoco: ninguno; la prueba de la Tarea 18 cuenta marcas, no tareas.
- T2-10. Decisión del plan: el CHECK "`eliminacion_programada_en` no nulo si y solo si `estado = 'por_eliminar'`" de 07 RF-BD-010 se escribe como dos restricciones: `ck_empresa_por_eliminar_completa` (por eliminar exige `eliminacion_programada_en` y `estado_antes_de_eliminar`) y `ck_empresa_programada_solo_por_eliminar` (`eliminacion_programada_en` nulo salvo en `por_eliminar` o `eliminada`) — por qué: 06 RF-SEG-028.CA3 conserva `eliminacion_programada_en` en la fila `eliminada`, y el "si y solo si" lo prohibiría — costo si me equivoco: cambiar un CHECK con `NOT VALID` y `VALIDATE` (07 RF-BD-028.CA6). La tarea corrige el texto de 07 citando RF-SEG-028.CA3. Aprueba 07.
- T2-11. Decisión del plan: `abasto_puerta` recibe `CREATE` y `USAGE` sobre el esquema `app` solo mientras la revisión crea sus funciones, y la revisión se los quita al terminar; queda solo con `USAGE` sobre `abasto` y `SELECT` por columna de lo que lee — por qué: PostgreSQL exige `CREATE` en el esquema para que un rol sea dueño de una función nueva, y en ejecución no lo necesita (mínimo privilegio, 06 RF-SEG-002) — costo si me equivoco: ninguno; la Tarea 5 repite el mismo patrón.
- T2-12. Decisión del plan: `CONTEXTO_INVALIDO` no entra al catálogo de errores de la API: `traducir_error_bd` ya lo deja en 500 `ERROR_INTERNO` con alerta — por qué: es un error de programación del servidor, nunca de la persona, y 07 RF-API-003 no lo lista — costo si me equivoco: una fila del catálogo.
- T2-13. Decisión del plan: solo `abasto_api/empresas/crear.py` (Tarea 10) y `abasto_api/invitaciones/aceptar.py` (Tarea 12, que debe usar ese módulo) pueden llamar a `cambiar_contexto_a_sistema`; el alta asistida de B2 suma su módulo a `MODULOS_QUE_CAMBIAN_CONTEXTO` — por qué: RF-BD-004.CA7 dice que esas operaciones son las únicas que cambian de contexto, y una regla estática lo hace verificable — costo si me equivoco: mover una línea de la lista.
- T2-14. Decisión del plan: las funciones de B0 que viven en el adaptador (`verificar_rol`, `revision_actual`, `base_responde`, `leer_claves_plataforma`) siguen abriendo conexiones sin `fijar_contexto`, porque solo leen catálogos y tablas sin empresa (`alembic_version`, `configuracion_plataforma`); fuera del adaptador nadie abre una — por qué: corren antes de existir una sesión (arranque, salud) y no tocan datos de empresas — costo si me equivoco: ninguno para el aislamiento; la RLS les da 0 filas de cualquier tabla [T].
- T2-15. Decisión del plan: `usuario` no lleva `app.marcar_actualizacion` (no tiene `actualizado_por` ni `revision` en 07); su `actualizado_en` lo fija el espejo de la Tarea 5. `abasto_worker` recibe solo `SELECT` sobre `empresa` y `usuario` en B1; B3 suma `UPDATE` de `empresa` con la mantención y el borrado — por qué: mínimo privilegio — costo si me equivoco: una fila de la matriz y un GRANT en una revisión.
- T2-16. Decisión del plan: esta revisión agrega las FK simples a `usuario` que la decisión 2 de B0 dejó para B1 (`plan.creado_por`, `configuracion_plataforma.creado_por`, `feriado.creado_por` y `feriado.actualizado_por`) — por qué: `usuario` nace aquí — costo si me equivoco: ninguno; las columnas hoy son nulas.

**Interfaces:**
- Consumes: `Base`, `CORREO` y `RUT` (Tareas 3 y 4 de B0); `app.empresa_actual`, `app.usuario_actual`, `app.rol_actual`, `app.es_plataforma`, `app.acceso_soporte_actual` y `app.marcar_actualizacion()` (Tarea 3 de B0); `abasto.transicion_permitida` sembrada y `transiciones_de_00(RUTA_00)` (Tarea 4 de B0); `Motores`, `crear_motores`, `ClavesPlataforma.por_defecto().con_valores(...)` (Tarea 9 de B0); `traducir_error_bd`, `CodigoError` y `ESTADO_HTTP` (Tarea 10 de B0); `Hallazgo`, `funciones_definer_indebidas` y `privilegios_fuera_de_matriz` (Tareas 5 y 6 de B0); `usos_de_conexion_fuera_del_adaptador` y `contexto_de_sesion` (`infra/ci/importaciones.py`); las fixtures `base_desechable`, `conexion_desechable`, `conexion_migrada`, `config_migrada` y el ayudante `_config_hacia` de `conftest.py`; `correo_sintetico` de `infra/seeds/sinteticos.py`; `RAIZ_REPO`, `RUTA_00` y `RUTA_07` de `infra/rutas.py`; la cabeza `better_auth_<v>` de la Tarea 1.
- Produces:
  - `abasto_api/bd/adaptador.py`:
    - `TODAS: Final = "todas"`.
    - `class RolContexto(StrEnum)`: `ADMINISTRADOR = "administrador"`, `COMPRADOR = "comprador"`, `ENCARGADO_SUCURSAL = "encargado_sucursal"`, `SOPORTE_LECTURA = "soporte_lectura"`, `SOPORTE_ESCRITURA = "soporte_escritura"`, `SISTEMA = "sistema"`, `PLATAFORMA = "plataforma"`, `USUARIO = "usuario"`.
    - `class ActorTipo(StrEnum)`: `USUARIO = "usuario"`, `SUPER_ADMIN = "super_admin"`, `SISTEMA = "sistema"`, `ABASTIN = "abastin"`.
    - `class ErrorContexto(Exception)`: el código pidió una sesión con un contexto que no le corresponde; nunca llega a la persona (500).
    - `@dataclass(frozen=True) class ContextoC7: empresa_id: UUID | None; usuario_id: UUID | None; rol: RolContexto; sucursal_ids: Literal["todas"] | tuple[UUID, ...]; acceso_soporte_id: UUID | None; es_plataforma: bool; actor_tipo: ActorTipo; solicitud_id: str`. `__post_init__` lanza `ErrorContexto` si `sucursal_ids` no es `TODAS` ni una tupla de `UUID`, o si `solicitud_id` está vacío; las reglas de CA4 las juzga solo la base. `parametros(self) -> dict[str, object]` devuelve las ocho claves `empresa_id`, `usuario_id`, `rol`, `sucursal_ids`, `acceso_soporte_id`, `es_plataforma`, `actor_tipo`, `solicitud_id`, con `rol` y `actor_tipo` como `str`, y `sucursal_ids` como `"todas"` o `"{<uuid>,<uuid>}"` en el orden dado (`"{}"` si la tupla está vacía). `@classmethod de_trabajo(cls, empresa_id: UUID, trabajo_id: int | str, disparado_por: UUID | None) -> ContextoC7` (rol `sistema`, `todas`, sin acceso de soporte, no plataforma, actor `sistema`, `solicitud_id = str(trabajo_id)`; RF-BD-004.CA6).
    - `@asynccontextmanager async def sesion_de_empresa(motor: AsyncEngine, contexto: ContextoC7) -> AsyncIterator[AsyncSession]`: `ErrorContexto("sesion_de_empresa no abre un contexto de plataforma")` si `contexto.es_plataforma`; `ErrorContexto("sin empresa solo se abre el rol usuario")` si `empresa_id` es nulo y el rol no es `USUARIO`.
    - `@asynccontextmanager async def sesion_de_plataforma(motor: AsyncEngine, contexto: ContextoC7) -> AsyncIterator[AsyncSession]`: `ErrorContexto("sesion_de_plataforma exige es_plataforma y ninguna empresa")` si no se cumple.
    - `async def cambiar_contexto_a_sistema(sesion: AsyncSession, empresa_id: UUID) -> ContextoC7`: vuelve a ejecutar `app.fijar_contexto` en la transacción en curso con rol `sistema`, `todas`, sin acceso de soporte, no plataforma y la `empresa_id` dada, conservando `usuario_id`, `actor_tipo` y `solicitud_id`; devuelve el contexto nuevo. `ErrorContexto` si la sesión no la abrió `sesion_de_empresa` o si su contexto es de plataforma.
    - `def contexto_vigente(sesion: AsyncSession) -> ContextoC7`: el contexto que rige la transacción en curso de la sesión (lo usan la auditoría de la Tarea 4 y los controles de la Tarea 8). `ErrorContexto` si la sesión no la abrió el adaptador.
  - Funciones SQL (esquema `app`): `app.fijar_contexto(p_empresa_id uuid, p_usuario_id uuid, p_rol text, p_sucursal_ids text, p_acceso_soporte_id uuid, p_es_plataforma boolean, p_actor_tipo text, p_solicitud_id text) RETURNS void` (plpgsql, `VOLATILE`, `SECURITY INVOKER`, dueño `abasto_owner`); `app.sucursal_permitida(p uuid) RETURNS boolean` y `app.puede_escribir() RETURNS boolean` (sql, `STABLE`, `SECURITY INVOKER`); `app.es_super_admin(p_usuario_id uuid) RETURNS boolean` (sql, `STABLE`, `SECURITY DEFINER`, dueño `abasto_puerta`); `app.validar_transicion() RETURNS trigger` (plpgsql, `SECURITY INVOKER`). Todas con `SET search_path = ''`, `EXECUTE` revocado a `PUBLIC`; las cuatro primeras, ejecutables por `abasto_api` y `abasto_worker`. Variables nuevas de la transacción: `app.sucursal_ids`, `app.actor_tipo` y `app.solicitud_id`.
  - Tablas `abasto.usuario` y `abasto.empresa` con lo de Step 3, y los modelos `Usuario` y `Empresa` en `abasto_api/modelos/plataforma.py` (`{"info": {"modulo": "plataforma"}}`).
  - Convenciones que siguen las Tareas 3 a 5: el CHECK de una máquina se llama `ck_<tabla>_estado_valido`; los disparadores, `<tabla>_validar_transicion` (`BEFORE INSERT OR UPDATE OF estado`) y `<tabla>_marcar_actualizacion` (`BEFORE UPDATE`); una función de puerta se crea con `SET ROLE abasto_puerta` dentro del permiso temporal de T2-11.
  - Texto normativo de las políticas Esp de `empresa` y `usuario` en 07 RF-BD-006, incluida `usuario_de_mi_empresa`, que crea la Tarea 3 tal cual.
  - `infra/ci/importaciones.py`: `MODULOS_QUE_CAMBIAN_CONTEXTO: frozenset[str] = frozenset({"empresas/crear.py", "invitaciones/aceptar.py"})`; `transacciones_fuera_del_adaptador(raiz: Path) -> list[tuple[str, str]]` (fuera de `bd/adaptador.py`: llamadas a un método `.begin(`, `.begin_nested(`, `.connect(` o `.raw_connection(`, y todo texto literal que contenga `fijar_contexto`, que se informa como `app.fijar_contexto`; pares sin repetir y ordenados); `cambios_de_contexto_fuera_de_lugar(raiz: Path) -> list[tuple[str, str]]` (llamadas a `cambiar_contexto_a_sistema` fuera de `MODULOS_QUE_CAMBIAN_CONTEXTO` y del adaptador).
  - `apps/api/pruebas/catalogo_bd.py`: `tablas_de_estado_sin_validar_transicion(con) -> list[Hallazgo]` (reglas `sin_validar_transicion`, para una tabla de `abasto` con columna `estado` sin un disparador que ejecute `app.validar_transicion`, y `maquina_sin_sembrar`, para una con `estado` cuyo nombre no es entidad de `transicion_permitida`; exenta `respaldo_ejecucion`, de estado técnico según 07 RF-BD-002) y `disparadores_que_cambian_empresa_id(con) -> list[Hallazgo]` (regla `cambia_empresa_id`, objeto `abasto.<tabla>.<disparador>`, cuando el cuerpo de la función de un disparador no interno sobre `abasto` calza con `\bNEW\s*\.\s*"?empresa_id"?\s*:=` o `INTO\s+NEW\s*\.\s*"?empresa_id"?`).
  - `apps/api/pruebas/utiles_bd.py`: `tablas_con_validar_transicion(con) -> set[str]` y `estados_del_check(con, tabla: str) -> set[str]` (los literales `'<estado>'::text` de `pg_get_constraintdef` de `ck_<tabla>_estado_valido`).
  - `apps/api/pruebas/utiles_contexto.py`: `EMPRESA_A = UUID("0a0a0a0a-0000-4000-8000-00000000000a")`, `EMPRESA_B = UUID("0b0b0b0b-0000-4000-8000-00000000000b")`, `EMPRESA_NUEVA = UUID("0c0c0c0c-0000-4000-8000-00000000000c")`, `USUARIO_A = UUID("1a1a1a1a-0000-4000-8000-0000000000a1")` (`correo_sintetico(1)`, `auth_user_id = "ba-0001"`), `USUARIO_B = UUID("1b1b1b1b-0000-4000-8000-0000000000b1")` (`correo_sintetico(2)`, `"ba-0002"`), `SUPER_ADMIN = UUID("5a5a5a5a-0000-4000-8000-0000000000aa")` (`correo_sintetico(3)`, `"ba-0003"`, `es_super_admin = true`), `SUCURSAL_1 = UUID("2a2a2a2a-0000-4000-8000-000000000001")`, `SUCURSAL_2 = UUID("2a2a2a2a-0000-4000-8000-000000000002")`, `ACCESO = UUID("3a3a3a3a-0000-4000-8000-000000000001")`, `SOLICITUD = "sol-prueba-1"`, `NOMBRE_A = "Ferretería Prueba Uno SpA"`, `NOMBRE_B = "Distribuidora Prueba Dos SpA"`; `VALORES_ADMIN_A: dict[str, object]` (`empresa_id` A, `usuario_id` A, `rol` `"administrador"`, `sucursal_ids` `"todas"`, `acceso_soporte_id` `None`, `es_plataforma` `False`, `actor_tipo` `"usuario"`, `solicitud_id` `SOLICITUD`); los cambios `PLATAFORMA = {"empresa_id": None, "usuario_id": SUPER_ADMIN, "rol": "plataforma", "es_plataforma": True, "actor_tipo": "super_admin"}`, `SOPORTE_LECTURA = {"usuario_id": SUPER_ADMIN, "rol": "soporte_lectura", "acceso_soporte_id": ACCESO, "actor_tipo": "super_admin"}` y `SIN_EMPRESA = {"empresa_id": None, "rol": "usuario"}`; `sembrar_raices(url_admin: str) -> None` (los tres usuarios y las empresas A y B, como `postgres`); `fijar_sql(con: psycopg.Connection[Any], **cambios: object) -> None` (ejecuta `app.fijar_contexto` con `{**VALORES_ADMIN_A, **cambios}` como parámetros enlazados); `@contextmanager en_contexto(con, **cambios) -> Iterator[psycopg.Connection[Any]]` (abre `con.transaction()` y fija el contexto); `contexto(**cambios: object) -> ContextoC7` (`dataclasses.replace` sobre el Administrador de A con `RolContexto` y `ActorTipo`); `ids(con, consulta: str = "SELECT id FROM abasto.empresa ORDER BY id") -> list[UUID]`.
  - Fixtures nuevas de `conftest.py` (todas por prueba, sobre `base_desechable`): `raices` (llama a `sembrar_raices`); `conexion_api` y `conexion_worker` (psycopg como `abasto_api` y `abasto_worker`, `autocommit=True`, después de `raices`); `motores_de_una_conexion` (async: `crear_motores(_config_hacia(config_migrada, base_desechable), ClavesPlataforma.por_defecto().con_valores({"bd_pool_api_max": 1, "bd_pool_trabajador_max": 1}))`, que al terminar cierra los dos pools); `tabla_demo_de_empresa` (la tabla [T] `abasto.demo_t` de Step 1, con una fila de A y una de B). La Tarea 6 reemplaza `raices` por `dos_empresas` en la batería.

- [ ] **Step 1: Escribir las pruebas que fallan**

`apps/api/pruebas/utiles_contexto.py` y las fixtures de Interfaces se escriben en este paso. `sembrar_raices` inserta, como `postgres` (salta la RLS; los disparadores corren igual): los tres usuarios con su `id`, `auth_user_id`, `correo` y `nombre` (`"Usuario 0001"` a `"Usuario 0003"`), y las empresas A y B con `id` y `nombre_fantasia` (`NOMBRE_A`, `NOMBRE_B`), en `activa` por defecto. `tabla_demo_de_empresa` crea, como `postgres`:

```sql
CREATE TABLE abasto.demo_t (id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    empresa_id uuid NOT NULL DEFAULT app.empresa_actual() REFERENCES abasto.empresa (id), nota text);
ALTER TABLE abasto.demo_t ENABLE ROW LEVEL SECURITY;
ALTER TABLE abasto.demo_t FORCE ROW LEVEL SECURITY;
CREATE POLICY demo_t_empresa ON abasto.demo_t FOR ALL TO abasto_api, abasto_worker
    USING (empresa_id = (SELECT app.empresa_actual())) WITH CHECK (empresa_id = (SELECT app.empresa_actual()));
GRANT SELECT, INSERT, UPDATE, DELETE ON abasto.demo_t TO abasto_api, abasto_worker;
INSERT INTO abasto.demo_t (empresa_id, nota) VALUES ('<EMPRESA_A>', 'a'), ('<EMPRESA_B>', 'b');
```

`apps/api/pruebas/bd/test_contexto_c7.py`:

```python
VARIABLES = ("empresa_id", "usuario_id", "rol", "sucursal_ids", "acceso_soporte_id", "es_plataforma", "actor_tipo", "solicitud_id")
LEER_VARIABLES = "SELECT " + ", ".join(f"current_setting('app.{v}', true)" for v in VARIABLES)
FUNCIONES_DE_CONTEXTO = ("fijar_contexto", "empresa_actual", "usuario_actual", "rol_actual", "es_plataforma", "acceso_soporte_actual", "sucursal_permitida", "puede_escribir")

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-004.CA1", "RF-BD-004.CA2", "RF-SEG-003.CA1")
def test_fijar_contexto_fija_las_ocho_variables_solo_en_la_transaccion(conexion_api) -> None:
    with en_contexto(conexion_api, rol="encargado_sucursal", sucursal_ids=f"{{{SUCURSAL_2}, {SUCURSAL_1}}}") as c:
        assert c.execute(LEER_VARIABLES).fetchone() == (str(EMPRESA_A), str(USUARIO_A), "encargado_sucursal", f"{{{SUCURSAL_2},{SUCURSAL_1}}}", "", "", "usuario", SOLICITUD)
    with conexion_api.transaction():
        assert conexion_api.execute(LEER_VARIABLES).fetchone() == ("",) * 8
        assert conexion_api.execute("SELECT app.empresa_actual(), app.usuario_actual(), app.rol_actual()").fetchone() == (None, None, "ninguno")

INVALIDOS: dict[str, dict[str, object]] = {
    "plataforma_con_empresa": {"usuario_id": SUPER_ADMIN, "rol": "plataforma", "es_plataforma": True, "actor_tipo": "super_admin"},
    "soporte_sin_acceso": {"usuario_id": SUPER_ADMIN, "rol": "soporte_lectura", "actor_tipo": "super_admin"},
    "super_admin_con_rol_de_empresa": {"usuario_id": SUPER_ADMIN},
    "rol_desconocido": {"rol": "dueno"},
    "rol_nulo": {"rol": None},
    "usuario_con_empresa": {"rol": "usuario"},
    "plataforma_sin_marca": {"empresa_id": None, "usuario_id": SUPER_ADMIN, "rol": "plataforma", "actor_tipo": "super_admin"},
    "marca_de_plataforma_con_rol_de_empresa": {"empresa_id": None, "rol": "comprador", "es_plataforma": True},
    "rol_de_empresa_sin_empresa": {"empresa_id": None, "rol": "comprador"},
    "sistema_sin_empresa_ni_plataforma": {"empresa_id": None, "usuario_id": None, "rol": "sistema", "actor_tipo": "sistema"},
    "encargado_con_todas": {"rol": "encargado_sucursal"},
    "administrador_con_lista": {"sucursal_ids": "{}"},
    "lista_mal_formada": {"rol": "encargado_sucursal", "sucursal_ids": "[1]"},
    "sucursales_nulas": {"sucursal_ids": None},
    "actor_desconocido": {"actor_tipo": "robot"},
    "acceso_con_rol_de_empresa": {"acceso_soporte_id": ACCESO},
    "sin_solicitud": {"solicitud_id": ""},
}

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-004.CA4", "RF-BD-004.CA5", "RF-SEG-003.CA5")
@pytest.mark.parametrize("cambios", INVALIDOS.values(), ids=INVALIDOS.keys())
def test_fijar_contexto_rechaza_contextos_invalidos(conexion_api, cambios: dict[str, object]) -> None:
    with pytest.raises(psycopg.errors.RaiseException) as error, en_contexto(conexion_api, **cambios):
        pass
    assert (error.value.sqlstate, error.value.diag.message_primary) == ("P0001", "CONTEXTO_INVALIDO")

VALIDOS: dict[str, dict[str, object]] = {
    "administrador": {},
    "encargado_con_lista": {"rol": "encargado_sucursal", "sucursal_ids": f"{{{SUCURSAL_1}}}"},
    "encargado_con_lista_vacia": {"rol": "encargado_sucursal", "sucursal_ids": "{}"},
    "soporte_de_lectura": SOPORTE_LECTURA,
    "super_admin_como_sistema": {"usuario_id": SUPER_ADMIN, "rol": "sistema"},  # RF-BD-004.CA7 para un registro del super-admin
    "trabajo": {"usuario_id": None, "rol": "sistema", "actor_tipo": "sistema"},
    "usuario_sin_empresa": SIN_EMPRESA,
    "plataforma": PLATAFORMA,
    "mantencion_sin_empresa": {"empresa_id": None, "usuario_id": None, "rol": "sistema", "es_plataforma": True, "actor_tipo": "sistema"},
}

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-004.CA4", "RF-BD-004.CA5")
@pytest.mark.parametrize("cambios", VALIDOS.values(), ids=VALIDOS.keys())
def test_fijar_contexto_acepta_contextos_validos(conexion_api, cambios: dict[str, object]) -> None:
    with en_contexto(conexion_api, **cambios) as c:
        assert c.execute("SELECT app.rol_actual()").fetchone() == (cambios.get("rol", "administrador"),)

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-004.CA5", "RF-SEG-003.CA5")
@pytest.mark.parametrize(("rol", "sucursal_ids", "sucursal", "esperado"), [
    ("administrador", "todas", SUCURSAL_1, True),
    ("administrador", "todas", None, True),
    ("encargado_sucursal", f"{{{SUCURSAL_1}}}", SUCURSAL_1, True),
    ("encargado_sucursal", f"{{{SUCURSAL_1}}}", SUCURSAL_2, False),
    ("encargado_sucursal", f"{{{SUCURSAL_1}}}", None, False),
    ("encargado_sucursal", "{}", SUCURSAL_1, False),
    ("encargado_sucursal", "{}", None, False),
])
def test_sucursal_permitida(conexion_api, rol: str, sucursal_ids: str, sucursal: UUID | None, esperado: bool) -> None:
    with en_contexto(conexion_api, rol=rol, sucursal_ids=sucursal_ids) as c:
        assert c.execute("SELECT app.sucursal_permitida(%s::uuid)", (sucursal,)).fetchone() == (esperado,)

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-004.CA3", "RF-SEG-003.CA5")
def test_sucursal_permitida_sin_contexto(conexion_api) -> None:
    with conexion_api.transaction():
        assert conexion_api.execute("SELECT app.sucursal_permitida(%s), app.sucursal_permitida(NULL)", (SUCURSAL_1,)).fetchone() == (False, False)

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-004.CA3")
@pytest.mark.parametrize(("cambios", "esperado"), [(SOPORTE_LECTURA, False), ({**SOPORTE_LECTURA, "rol": "soporte_escritura"}, True), ({}, True)])
def test_puede_escribir(conexion_api, cambios: dict[str, object], esperado: bool) -> None:
    with en_contexto(conexion_api, **cambios) as c:
        assert c.execute("SELECT app.puede_escribir()").fetchone() == (esperado,)

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-004.CA4")
@pytest.mark.parametrize(("usuario", "esperado"), [(SUPER_ADMIN, True), (USUARIO_A, False), (UUID("ffffffff-0000-4000-8000-000000000000"), False), (None, False)])
def test_es_super_admin(conexion_api, usuario: UUID | None, esperado: bool) -> None:
    assert conexion_api.execute("SELECT app.es_super_admin(%s::uuid)", (usuario,)).fetchone() == (esperado,)

@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-SEG-004.CA3")
def test_funciones_de_contexto_son_invoker_con_search_path_vacio(conexion_migrada) -> None:
    filas = {n: (d, c) for n, d, c in conexion_migrada.execute(
        "SELECT proname, prosecdef, coalesce(proconfig, '{}') FROM pg_proc WHERE pronamespace = 'app'::regnamespace AND proname = ANY(%s)",
        (list(FUNCIONES_DE_CONTEXTO),)).fetchall()}
    assert filas == dict.fromkeys(FUNCIONES_DE_CONTEXTO, (False, ['search_path=""']))
    assert conexion_migrada.execute(
        "SELECT prosecdef, pg_get_userbyid(proowner), proconfig FROM pg_proc WHERE oid = 'app.es_super_admin(uuid)'::regprocedure"
    ).fetchone() == (True, "abasto_puerta", ['search_path=""'])
```

`apps/api/pruebas/bd/test_tablas_raiz.py`:

```python
NUEVA = "INSERT INTO abasto.empresa (id, nombre_fantasia) VALUES (%s, 'Comercial Prueba Tres SpA')"
CAMBIAR_NOMBRE = "UPDATE abasto.empresa SET nombre_fantasia = 'Cambiada SpA' WHERE id = %s"

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-006.CA2", "RF-SEG-001.CA1")
def test_empresa_visible_solo_en_su_contexto_o_en_plataforma(conexion_api) -> None:
    assert conexion_api.execute("SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE oid = 'abasto.empresa'::regclass").fetchone() == (True, True)
    with en_contexto(conexion_api) as c:
        assert ids(c) == [EMPRESA_A]
    with en_contexto(conexion_api, empresa_id=EMPRESA_B, usuario_id=USUARIO_B) as c:
        assert ids(c) == [EMPRESA_B]
    with en_contexto(conexion_api, **PLATAFORMA) as c:
        assert ids(c) == sorted([EMPRESA_A, EMPRESA_B])
    with en_contexto(conexion_api, **SIN_EMPRESA) as c:
        assert ids(c) == []

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-006.CA2")
def test_ningun_rol_en_ejecucion_borra_empresas(conexion_api) -> None:
    assert conexion_api.execute(
        "SELECT has_table_privilege(r, 'abasto.empresa', 'DELETE') FROM unnest(ARRAY['abasto_api', 'abasto_worker', 'abasto_auth']) AS r"
    ).fetchall() == [(False,), (False,), (False,)]
    with pytest.raises(psycopg.errors.InsufficientPrivilege), en_contexto(conexion_api) as c:
        c.execute("DELETE FROM abasto.empresa WHERE id = %s", (EMPRESA_A,))

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-006.CA2", "RF-BD-004.CA7")
def test_empresa_se_inserta_solo_con_su_id_o_en_plataforma(conexion_api) -> None:
    with en_contexto(conexion_api, empresa_id=EMPRESA_NUEVA, rol="sistema") as c:
        c.execute(NUEVA, (EMPRESA_NUEVA,))
        assert ids(c) == [EMPRESA_NUEVA]
    for cambios in ({}, SIN_EMPRESA):
        with pytest.raises(psycopg.errors.InsufficientPrivilege), en_contexto(conexion_api, **cambios) as c:
            c.execute(NUEVA, (uuid4(),))
    with en_contexto(conexion_api, **PLATAFORMA) as c:
        c.execute(NUEVA, (uuid4(),))

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-006.CA2")
def test_actualizar_otra_empresa_no_afecta_filas(conexion_api) -> None:
    with en_contexto(conexion_api) as c:
        assert c.execute(CAMBIAR_NOMBRE, (EMPRESA_B,)).rowcount == 0
        assert c.execute(CAMBIAR_NOMBRE, (EMPRESA_A,)).rowcount == 1

@pytest.mark.bd
def test_soporte_de_lectura_no_escribe_la_empresa(conexion_api) -> None:  # decisión T2-4
    with en_contexto(conexion_api, **SOPORTE_LECTURA) as c:
        assert ids(c) == [EMPRESA_A]
        assert c.execute(CAMBIAR_NOMBRE, (EMPRESA_A,)).rowcount == 0
    with pytest.raises(psycopg.errors.InsufficientPrivilege), en_contexto(conexion_api, **{**SOPORTE_LECTURA, "empresa_id": EMPRESA_NUEVA}) as c:
        c.execute(NUEVA, (EMPRESA_NUEVA,))

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA8")
@pytest.mark.parametrize(("cambio", "restriccion"), [
    ("estado = 'por_eliminar', estado_antes_de_eliminar = 'activa'", "ck_empresa_por_eliminar_completa"),
    ("estado = 'por_eliminar', eliminacion_programada_en = now() + interval '30 days'", "ck_empresa_por_eliminar_completa"),
    ("estado = 'suspendida'", "ck_empresa_suspendida_con_motivo"),
    ("estado = 'suspendida', motivo_suspension = 'otro'", "ck_empresa_motivo_otro_con_texto"),
    ("eliminacion_programada_en = now()", "ck_empresa_programada_solo_por_eliminar"),
    ("sistema_ventas = 'bsale', sistema_ventas_detalle = 'Planilla propia'", "ck_empresa_detalle_solo_con_otro"),
])
def test_checks_de_empresa_rechazan(conexion_desechable, raices, cambio: str, restriccion: str) -> None:
    with pytest.raises(psycopg.errors.CheckViolation) as error:
        conexion_desechable.execute(f"UPDATE abasto.empresa SET {cambio} WHERE id = %s", (EMPRESA_A,))
    assert (error.value.sqlstate, error.value.diag.constraint_name) == ("23514", restriccion)

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-010.CA8")
@pytest.mark.parametrize("cambio", [
    "estado = 'suspendida', motivo_suspension = 'falta_de_pago', suspendida_en = now()",
    "estado = 'por_eliminar', estado_antes_de_eliminar = 'activa', eliminacion_pedida_en = now(), eliminacion_programada_en = now() + interval '30 days'",
])
def test_checks_de_empresa_aceptan(conexion_desechable, raices, cambio: str) -> None:
    assert conexion_desechable.execute(f"UPDATE abasto.empresa SET {cambio} WHERE id = %s", (EMPRESA_A,)).rowcount == 1

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-006.CA5", "RF-SEG-003.CA6")
def test_usuario_visible_para_si_mismo_y_en_plataforma(conexion_api) -> None:
    consulta = "SELECT id FROM abasto.usuario ORDER BY id"
    with en_contexto(conexion_api, **SIN_EMPRESA) as c:
        assert ids(c, consulta) == [USUARIO_A]
    with en_contexto(conexion_api) as c:
        assert ids(c, consulta) == [USUARIO_A]  # sus compañeros los suma la política de la Tarea 3 (T2-3)
    with en_contexto(conexion_api, **PLATAFORMA) as c:
        assert ids(c, consulta) == sorted([USUARIO_A, USUARIO_B, SUPER_ADMIN])
    with conexion_api.transaction():
        assert ids(conexion_api, consulta) == []

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-006.CA5")
def test_la_api_actualiza_solo_sus_columnas_de_su_fila(conexion_api, conexion_worker) -> None:
    with en_contexto(conexion_api, **SIN_EMPRESA) as c:
        assert c.execute(
            "UPDATE abasto.usuario SET ultimo_acceso_en = now(), ultima_empresa_id = %s, terminos_version = '2026-11-01', terminos_aceptados_en = now() WHERE id = %s",
            (EMPRESA_A, USUARIO_A)).rowcount == 1
        assert c.execute("UPDATE abasto.usuario SET ultimo_acceso_en = now() WHERE id = %s", (USUARIO_B,)).rowcount == 0
    for columna in ("correo = 'otro@abasto.test'", "es_super_admin = true", "nombre = 'Otra Persona'"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege), en_contexto(conexion_api, **SIN_EMPRESA) as c:
            c.execute(f"UPDATE abasto.usuario SET {columna} WHERE id = %s", (USUARIO_A,))
    with pytest.raises(psycopg.errors.InsufficientPrivilege), en_contexto(conexion_api, **SIN_EMPRESA) as c:
        c.execute("INSERT INTO abasto.usuario (auth_user_id, correo) VALUES ('ba-9999', %s)", (correo_sintetico(9999),))
    with pytest.raises(psycopg.errors.InsufficientPrivilege), en_contexto(conexion_worker, usuario_id=None, rol="sistema", actor_tipo="sistema") as c:
        c.execute("UPDATE abasto.usuario SET ultimo_acceso_en = now() WHERE id = %s", (USUARIO_A,))

@pytest.mark.bd
@pytest.mark.esquema_vigente
def test_autoria_apunta_a_usuario(conexion_migrada) -> None:  # decisión T2-16 y decisión 2 de B0
    hacia_usuario = {f[0] for f in conexion_migrada.execute(
        "SELECT k.conrelid::regclass::text || '.' || a.attname FROM pg_constraint k "
        "JOIN pg_attribute a ON a.attrelid = k.conrelid AND a.attnum = k.conkey[1] "
        "WHERE k.contype = 'f' AND k.confrelid = 'abasto.usuario'::regclass").fetchall()}
    assert {"abasto.plan.creado_por", "abasto.configuracion_plataforma.creado_por", "abasto.feriado.creado_por", "abasto.feriado.actualizado_por",
            "abasto.empresa.creado_por", "abasto.empresa.actualizado_por", "abasto.empresa.eliminacion_pedida_por",
            "abasto.empresa.contrato_encargo_aceptado_por"} <= hacia_usuario
```

`apps/api/pruebas/bd/test_transiciones.py`:

```python
@pytest.mark.bd
@pytest.mark.criterio("RF-BD-002.CA1", "RF-BD-002.CA2", "RF-BD-002.CA3", "RF-BD-002.CA4")
def test_validar_transicion_acepta_exactamente_los_pares_sembrados(conexion_desechable) -> None:
    sembradas = set(conexion_desechable.execute("SELECT entidad, desde, hacia FROM abasto.transicion_permitida").fetchall())
    assert sembradas == transiciones_de_00(RUTA_00)
    conexion_desechable.execute("CREATE SCHEMA prueba_maquinas")
    aceptadas: set[tuple[str, str, str]] = set()
    for entidad in sorted({e for e, _, _ in sembradas}):
        estados = sorted({x for e, d, h in sembradas if e == entidad for x in (d, h)} - {"_nueva"})
        tabla = sql.Identifier("prueba_maquinas", entidad)
        conexion_desechable.execute(sql.SQL("CREATE TABLE {} (id integer PRIMARY KEY, estado text NOT NULL)").format(tabla))
        conexion_desechable.execute(sql.SQL(
            "CREATE TRIGGER validar BEFORE INSERT OR UPDATE OF estado ON {} FOR EACH ROW EXECUTE FUNCTION app.validar_transicion()").format(tabla))
        for desde in ["_nueva", *estados]:
            for hacia in (h for h in estados if h != desde):
                try:
                    with conexion_desechable.transaction():
                        if desde == "_nueva":
                            conexion_desechable.execute(sql.SQL("INSERT INTO {} VALUES (1, %s)").format(tabla), (hacia,))
                        else:
                            conexion_desechable.execute("SET LOCAL session_replication_role = replica")  # la fila de partida sin pasar por el disparador
                            conexion_desechable.execute(sql.SQL("INSERT INTO {} VALUES (1, %s)").format(tabla), (desde,))
                            conexion_desechable.execute("SET LOCAL session_replication_role = origin")
                            conexion_desechable.execute(sql.SQL("UPDATE {} SET estado = %s").format(tabla), (hacia,))
                        aceptadas.add((entidad, desde, hacia))
                        raise psycopg.Rollback()
                except psycopg.errors.RaiseException as error:
                    assert (error.sqlstate, error.diag.message_primary) == ("P0001", "TRANSICION_NO_PERMITIDA")
    assert aceptadas == sembradas

@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-002.CA4")
def test_el_check_de_estado_tiene_los_estados_de_su_maquina(conexion_migrada) -> None:
    sembradas = set(conexion_migrada.execute("SELECT entidad, desde, hacia FROM abasto.transicion_permitida").fetchall())
    tablas = tablas_con_validar_transicion(conexion_migrada)
    assert "empresa" in tablas
    for tabla in tablas:
        assert estados_del_check(conexion_migrada, tabla) == {x for e, d, h in sembradas if e == tabla for x in (d, h)} - {"_nueva"}, tabla

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-002.CA5")
def test_update_que_no_cambia_el_estado_no_se_valida(conexion_desechable, raices) -> None:
    assert conexion_desechable.execute("UPDATE abasto.empresa SET estado = 'activa', nombre_fantasia = 'Otra SpA' WHERE id = %s", (EMPRESA_A,)).rowcount == 1
```

En `apps/api/pruebas/aislamiento/test_estructura.py`, con el patrón de la Tarea 5 de B0 (una prueba `esquema_vigente` que espera `[]` y una `objetos_rotos` con los pares exactos):

| Función | Objeto roto que crea la prueba | Pares esperados | Criterios |
|---|---|---|---|
| `tablas_de_estado_sin_validar_transicion` | `abasto.traslado (id uuid PRIMARY KEY, estado text)` sin disparador y `abasto.demo_estado (id uuid PRIMARY KEY, estado text)` | `("maquina_sin_sembrar", "abasto.demo_estado")`, `("sin_validar_transicion", "abasto.demo_estado")`, `("sin_validar_transicion", "abasto.traslado")` | RF-BD-002.CA2, CA4 |
| `disparadores_que_cambian_empresa_id` | `abasto.demo (id uuid PRIMARY KEY, empresa_id uuid)` con la función `app.demo_mueve()` en plpgsql (`BEGIN NEW.empresa_id := gen_random_uuid(); RETURN NEW; END`) y el disparador `demo_mueve BEFORE UPDATE` | `("cambia_empresa_id", "abasto.demo.demo_mueve")` | RF-SEG-004.CA5 |

En `apps/api/pruebas/aislamiento/test_roles_y_privilegios.py`, `test_vistas_indebidas_esquema_vigente` y `test_vistas_indebidas_detecta_vista_sin_security_invoker_y_materializada` suman `"RF-SEG-004.CA1", "RF-SEG-004.CA2"` a su marca `criterio`; no cambia su código.

`apps/api/pruebas/bd/test_sesiones.py`:

```python
@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-003.CA1", "RF-BD-004.CA1")
async def test_fijar_contexto_es_la_primera_sentencia_de_cada_transaccion(motores_de_una_conexion, raices) -> None:
    capturadas: list[tuple[str, Any]] = []
    def capturar(_conexion: Any, _cursor: Any, sentencia: str, parametros: Any, _contexto: Any, _varias: bool) -> None:
        capturadas.append((sentencia, parametros))
    motor = motores_de_una_conexion.api
    event.listen(motor.sync_engine, "before_cursor_execute", capturar)
    try:
        async with sesion_de_empresa(motor, contexto()) as sesion:
            await sesion.execute(text("SELECT 1"))
            await sesion.commit()
            await sesion.execute(text("SELECT 2"))
    finally:
        event.remove(motor.sync_engine, "before_cursor_execute", capturar)
    assert [s.split("(")[0] for s, _ in capturadas] == ["SELECT app.fijar_contexto", "SELECT 1", "SELECT app.fijar_contexto", "SELECT 2"]
    assert capturadas[0][1] == {"empresa_id": EMPRESA_A, "usuario_id": USUARIO_A, "rol": "administrador", "sucursal_ids": "todas",
                                "acceso_soporte_id": None, "es_plataforma": False, "actor_tipo": "usuario", "solicitud_id": SOLICITUD}
    assert str(EMPRESA_A) not in capturadas[0][0] and str(USUARIO_A) not in capturadas[0][0]

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-004.CA2", "RF-SEG-003.CA6", "RF-SEG-001.CA5")
async def test_contexto_no_pasa_a_la_transaccion_siguiente(motores_de_una_conexion, raices) -> None:
    motor = motores_de_una_conexion.api  # una sola conexión en el pool: la segunda transacción la reutiliza
    async with sesion_de_empresa(motor, contexto()) as sesion:
        pid = (await sesion.execute(text("SELECT pg_backend_pid()"))).scalar_one()
        assert (await sesion.execute(text("SELECT id FROM abasto.empresa"))).scalars().all() == [EMPRESA_A]
    async with motor.connect() as conexion:  # una transacción abierta sin sesion_de_empresa
        assert (await conexion.execute(text("SELECT pg_backend_pid()"))).scalar_one() == pid
        assert (await conexion.execute(text("SELECT coalesce(current_setting('app.empresa_id', true), ''), app.rol_actual()"))).one() == ("", "ninguno")
        assert (await conexion.execute(text("SELECT count(*) FROM abasto.empresa"))).scalar_one() == 0
    async with sesion_de_empresa(motor, contexto(empresa_id=EMPRESA_B, usuario_id=USUARIO_B)) as sesion:
        assert (await sesion.execute(text("SELECT pg_backend_pid()"))).scalar_one() == pid
        assert (await sesion.execute(text("SELECT id FROM abasto.empresa"))).scalars().all() == [EMPRESA_B]

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-004.CA3", "RF-SEG-001.CA5", "RF-SEG-003.CA6")
async def test_sin_sesion_de_empresa_cero_filas_e_insercion_fallida(motores_de_una_conexion, tabla_demo_de_empresa) -> None:
    motor = motores_de_una_conexion.api
    async with motor.connect() as conexion:
        assert (await conexion.execute(text("SELECT count(*) FROM abasto.demo_t"))).scalar_one() == 0
        assert (await conexion.execute(text("SELECT count(*) FROM abasto.empresa"))).scalar_one() == 0
        with pytest.raises(DBAPIError) as error:
            await conexion.execute(text("INSERT INTO abasto.demo_t (nota) VALUES ('sin contexto')"))
    # El WITH CHECK de la RLS corre antes que NOT NULL: con empresa_id nulo falla con 42501; si no, con 23502. Las dos son CA3.
    assert error.value.orig.sqlstate in {"42501", "23502"}
    async with sesion_de_empresa(motor, contexto()) as sesion:
        assert (await sesion.execute(text("SELECT empresa_id FROM abasto.demo_t"))).scalars().all() == [EMPRESA_A]

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-003.CA4")
async def test_cada_sesion_exige_su_tipo_de_contexto(motores_de_una_conexion, raices) -> None:
    motor = motores_de_una_conexion.api
    plataforma = contexto(empresa_id=None, usuario_id=SUPER_ADMIN, rol=RolContexto.PLATAFORMA, es_plataforma=True, actor_tipo=ActorTipo.SUPER_ADMIN)
    with pytest.raises(ErrorContexto, match="sesion_de_empresa no abre un contexto de plataforma"):
        async with sesion_de_empresa(motor, plataforma):
            pass
    with pytest.raises(ErrorContexto, match="sin empresa solo se abre el rol usuario"):
        async with sesion_de_empresa(motor, contexto(empresa_id=None)):
            pass
    with pytest.raises(ErrorContexto, match="sesion_de_plataforma exige es_plataforma y ninguna empresa"):
        async with sesion_de_plataforma(motor, contexto()):
            pass
    async with sesion_de_plataforma(motor, plataforma) as sesion:
        assert set((await sesion.execute(text("SELECT id FROM abasto.empresa"))).scalars()) == {EMPRESA_A, EMPRESA_B}

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-003.CA5", "RF-BD-004.CA5")
async def test_lista_vacia_no_es_todas(motores_de_una_conexion, raices) -> None:
    encargado = contexto(rol=RolContexto.ENCARGADO_SUCURSAL, sucursal_ids=())
    assert encargado.parametros()["sucursal_ids"] == "{}"
    assert contexto(rol=RolContexto.ENCARGADO_SUCURSAL, sucursal_ids=(SUCURSAL_1,)).parametros()["sucursal_ids"] == f"{{{SUCURSAL_1}}}"
    with pytest.raises(ErrorContexto):
        contexto(sucursal_ids="")
    async with sesion_de_empresa(motores_de_una_conexion.api, encargado) as sesion:
        assert (await sesion.execute(
            text("SELECT current_setting('app.sucursal_ids'), app.sucursal_permitida(:s), app.sucursal_permitida(NULL)"), {"s": SUCURSAL_1}
        )).one() == ("{}", False, False)

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-004.CA7")
async def test_cambiar_contexto_a_sistema_vale_hasta_el_fin_de_la_transaccion(motores_de_una_conexion, raices) -> None:
    sin_empresa = contexto(empresa_id=None, rol=RolContexto.USUARIO)
    async with sesion_de_empresa(motores_de_una_conexion.api, sin_empresa) as sesion:
        nuevo = await cambiar_contexto_a_sistema(sesion, EMPRESA_NUEVA)
        assert (nuevo.empresa_id, nuevo.usuario_id, nuevo.rol, nuevo.sucursal_ids, nuevo.actor_tipo, nuevo.solicitud_id) == (
            EMPRESA_NUEVA, USUARIO_A, "sistema", "todas", "usuario", SOLICITUD)
        assert contexto_vigente(sesion) == nuevo
        await sesion.execute(text("INSERT INTO abasto.empresa (id, nombre_fantasia) VALUES (:id, 'Comercial Prueba Tres SpA')"), {"id": EMPRESA_NUEVA})
        await sesion.commit()
        assert (await sesion.execute(text("SELECT coalesce(current_setting('app.empresa_id', true), ''), app.rol_actual()"))).one() == ("", "usuario")
        assert contexto_vigente(sesion) == sin_empresa
    async with sesion_de_empresa(motores_de_una_conexion.api, contexto(empresa_id=EMPRESA_NUEVA, rol=RolContexto.SISTEMA)) as sesion:
        assert (await sesion.execute(text("SELECT id FROM abasto.empresa"))).scalars().all() == [EMPRESA_NUEVA]

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-004.CA6")
async def test_contexto_de_trabajo(motores_de_una_conexion, raices) -> None:
    trabajo = ContextoC7.de_trabajo(empresa_id=EMPRESA_A, trabajo_id=42, disparado_por=USUARIO_A)
    assert (trabajo.rol, trabajo.sucursal_ids, trabajo.actor_tipo, trabajo.solicitud_id, trabajo.usuario_id, trabajo.acceso_soporte_id, trabajo.es_plataforma) == (
        "sistema", "todas", "sistema", "42", USUARIO_A, None, False)
    async with sesion_de_empresa(motores_de_una_conexion.trabajador, trabajo) as sesion:
        assert (await sesion.execute(text(
            "SELECT current_user, app.empresa_actual(), app.rol_actual(), current_setting('app.actor_tipo'), current_setting('app.solicitud_id')"
        ))).one() == ("abasto_worker", EMPRESA_A, "sistema", "sistema", "42")

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-002.CA2")
async def test_transicion_no_permitida_responde_409(motores_de_una_conexion, raices) -> None:
    with pytest.raises(DBAPIError) as error:
        async with sesion_de_empresa(motores_de_una_conexion.api, contexto()) as sesion:
            await sesion.execute(text("UPDATE abasto.empresa SET estado = 'eliminada' WHERE id = :id"), {"id": EMPRESA_A})
    traducido = traducir_error_bd(error.value)
    assert (traducido.codigo, ESTADO_HTTP[traducido.codigo]) == (CodigoError.TRANSICION_NO_PERMITIDA, 409)

@pytest.mark.bd
@pytest.mark.criterio("RF-BD-004.CA4")
async def test_contexto_invalido_es_error_interno(motores_de_una_conexion, raices) -> None:  # decisión T2-12
    with pytest.raises(DBAPIError) as error:
        async with sesion_de_empresa(motores_de_una_conexion.api, contexto(rol=RolContexto.USUARIO)) as sesion:
            await sesion.execute(text("SELECT 1"))
    assert error.value.orig.diag.message_primary == "CONTEXTO_INVALIDO"
    traducido = traducir_error_bd(error.value)
    assert (traducido.codigo, traducido.alertar) == (CodigoError.ERROR_INTERNO, True)
```

En `apps/api/pruebas/calidad/test_regla_sesiones.py` se agregan:

```python
@pytest.mark.criterio("RF-SEG-003.CA4", "RF-SEG-003.CA1")
def test_solo_el_adaptador_abre_transacciones_y_fija_el_contexto(tmp_path: Path) -> None:
    assert transacciones_fuera_del_adaptador(RAIZ_REPO / "apps/api/src/abasto_api") == []
    (tmp_path / "x.py").write_text(
        "async def f(motor, sesion):\n"
        "    async with motor.begin() as c:\n"
        "        pass\n"
        "    async with motor.connect() as c:\n"
        "        pass\n"
        "    await sesion.begin_nested()\n"
        "q = 'SELECT app.fijar_contexto(:e)'\n"
    )
    assert transacciones_fuera_del_adaptador(tmp_path) == [
        ("x.py", ".begin("), ("x.py", ".begin_nested("), ("x.py", ".connect("), ("x.py", "app.fijar_contexto")]
    (tmp_path / "bd").mkdir()
    (tmp_path / "bd" / "adaptador.py").write_text("async def g(motor):\n    async with motor.connect() as c:\n        pass\n")
    assert ("bd/adaptador.py", ".connect(") not in transacciones_fuera_del_adaptador(tmp_path)

@pytest.mark.criterio("RF-BD-004.CA7")
def test_solo_registro_e_invitacion_cambian_de_contexto(tmp_path: Path) -> None:
    assert cambios_de_contexto_fuera_de_lugar(RAIZ_REPO / "apps/api/src/abasto_api") == []
    for ruta in ("empresas/crear.py", "invitaciones/aceptar.py", "rutas/sucursales.py"):
        (tmp_path / ruta).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / ruta).write_text(
            "from abasto_api.bd.adaptador import cambiar_contexto_a_sistema\n"
            "async def f(s, e):\n    await cambiar_contexto_a_sistema(s, e)\n")
    assert cambios_de_contexto_fuera_de_lugar(tmp_path) == [("rutas/sucursales.py", "cambiar_contexto_a_sistema")]
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/bd/test_contexto_c7.py apps/api/pruebas/bd/test_tablas_raiz.py apps/api/pruebas/bd/test_transiciones.py apps/api/pruebas/bd/test_sesiones.py apps/api/pruebas/calidad/test_regla_sesiones.py apps/api/pruebas/aislamiento/test_estructura.py -v`
Expected: errores de colección `ImportError: cannot import name 'ContextoC7' from 'abasto_api.bd.adaptador'` (por `utiles_contexto.py`) y `ImportError: cannot import name 'transacciones_fuera_del_adaptador' from 'infra.ci.importaciones'`.

- [ ] **Step 3: Escribir la revisión**

Todo va en `op.execute`, cada sentencia escrita completa (07 RF-BD-027.CA3 y CA7; `revisiones_sin_ddl_explicito` la revisa). Los nombres de restricciones e índices siguen `CONVENCION_DE_NOMBRES` de `modelos/base.py`, para que `alembic check` no vea diferencias. Corre como `abasto_owner` (env.py) y, en este orden:

1. Funciones de contexto nuevas, con el cuerpo de la tabla de 07 RF-BD-004 (`LANGUAGE sql STABLE SET search_path = ''`, invoker), `REVOKE EXECUTE ... FROM PUBLIC` y `GRANT EXECUTE ... TO abasto_api, abasto_worker`:

```sql
CREATE FUNCTION app.sucursal_permitida(p uuid) RETURNS boolean LANGUAGE sql STABLE SET search_path = ''
AS $cuerpo$ SELECT CASE
    WHEN current_setting('app.sucursal_ids', true) = 'todas' THEN true
    WHEN p IS NULL THEN false
    ELSE coalesce(p = ANY (nullif(current_setting('app.sucursal_ids', true), '')::uuid[]), false)
END $cuerpo$;
CREATE FUNCTION app.puede_escribir() RETURNS boolean LANGUAGE sql STABLE SET search_path = ''
AS $cuerpo$ SELECT app.rol_actual() <> 'soporte_lectura' $cuerpo$;
```

2. `abasto.usuario` (sin `empresa_id`; T2-1): `id uuid PRIMARY KEY DEFAULT gen_random_uuid()` (`pk_usuario`), `auth_user_id text NOT NULL` (`uq_usuario_auth_user_id`), `correo abasto.correo NOT NULL` (`uq_usuario_correo`), `nombre text`, `es_super_admin boolean NOT NULL DEFAULT false`, `ultimo_acceso_en timestamptz`, `terminos_version text`, `terminos_aceptados_en timestamptz`, `ultima_empresa_id uuid`, `creado_en timestamptz NOT NULL DEFAULT now()`, `actualizado_en timestamptz NOT NULL DEFAULT now()`, `eliminado_en timestamptz`, `correo_cambiado_en timestamptz`. Sin disparador de autoría (T2-15).
3. `abasto.empresa`, con las columnas de 07 RF-BD-010 y [AE] (`creado_por uuid DEFAULT app.usuario_actual()`, `actualizado_por uuid`, `revision integer NOT NULL DEFAULT 1`); `estado text NOT NULL DEFAULT 'activa'`, `origen_alta text NOT NULL DEFAULT 'autoservicio'`; `corrida_vigente_id uuid` sin FK (T2-2). FK simples `fk_empresa_creado_por_usuario`, `fk_empresa_actualizado_por_usuario`, `fk_empresa_eliminacion_pedida_por_usuario` y `fk_empresa_contrato_encargo_aceptado_por_usuario` hacia `abasto.usuario (id)` (07 RF-BD-008.CA4). CHECK:
   - enumeraciones `ck_empresa_rubro_valido`, `ck_empresa_estado_valido` (`activa`, `suspendida`, `por_eliminar`, `eliminada`), `ck_empresa_motivo_suspension_valido`, `ck_empresa_sistema_ventas_valido`, `ck_empresa_dolor_principal_valido`, `ck_empresa_origen_alta_valido`, `ck_empresa_estado_antes_de_eliminar_valido` (`activa`, `suspendida`) y `ck_empresa_eliminacion_pedida_por_tipo_valido` (`administrador`, `super_admin`), con las listas de 07 RF-BD-010;
   - largos `ck_empresa_razon_social_largo` (`char_length` 2 a 120), `ck_empresa_nombre_fantasia_largo` (2 a 80) y `ck_empresa_sistema_ventas_detalle_largo` (≤ 80);
   - `ck_empresa_por_eliminar_completa`: `estado <> 'por_eliminar' OR (eliminacion_programada_en IS NOT NULL AND estado_antes_de_eliminar IS NOT NULL)`;
   - `ck_empresa_programada_solo_por_eliminar`: `eliminacion_programada_en IS NULL OR estado IN ('por_eliminar', 'eliminada')` (T2-10);
   - `ck_empresa_suspendida_con_motivo`: `estado <> 'suspendida' OR motivo_suspension IS NOT NULL`;
   - `ck_empresa_motivo_otro_con_texto`: `motivo_suspension IS DISTINCT FROM 'otro' OR motivo_suspension_texto IS NOT NULL`;
   - `ck_empresa_detalle_solo_con_otro`: `sistema_ventas_detalle IS NULL OR sistema_ventas = 'otro'`.
   Índices `ix_empresa_estado (estado)`, `ix_empresa_ultima_actividad_en (ultima_actividad_en)` e `ix_empresa_rut (rut) WHERE estado <> 'eliminada'`.
4. `ALTER TABLE abasto.usuario ADD CONSTRAINT fk_usuario_ultima_empresa_id_empresa FOREIGN KEY (ultima_empresa_id) REFERENCES abasto.empresa (id)`, y las FK de T2-16: `fk_plan_creado_por_usuario`, `fk_configuracion_plataforma_creado_por_usuario`, `fk_feriado_creado_por_usuario` y `fk_feriado_actualizado_por_usuario`.
5. RLS: `ENABLE` y `FORCE ROW LEVEL SECURITY` en las dos tablas, y las políticas con el texto exacto que Step 7 copia en 07 (sin `usuario_de_mi_empresa`, que es de la Tarea 3):

```sql
CREATE POLICY empresa_empresa ON abasto.empresa FOR ALL TO abasto_api, abasto_worker
  USING (id = (SELECT app.empresa_actual())) WITH CHECK (id = (SELECT app.empresa_actual()));
CREATE POLICY empresa_plataforma ON abasto.empresa FOR ALL TO abasto_api, abasto_worker
  USING ((SELECT app.es_plataforma())) WITH CHECK ((SELECT app.es_plataforma()));
CREATE POLICY empresa_soporte_inserta ON abasto.empresa AS RESTRICTIVE FOR INSERT TO abasto_api, abasto_worker
  WITH CHECK ((SELECT app.puede_escribir()));
CREATE POLICY empresa_soporte_cambia ON abasto.empresa AS RESTRICTIVE FOR UPDATE TO abasto_api, abasto_worker
  USING ((SELECT app.puede_escribir())) WITH CHECK ((SELECT app.puede_escribir()));
CREATE POLICY usuario_propio ON abasto.usuario FOR SELECT TO abasto_api, abasto_worker
  USING (id = (SELECT app.usuario_actual()));
CREATE POLICY usuario_plataforma ON abasto.usuario FOR SELECT TO abasto_api, abasto_worker
  USING ((SELECT app.es_plataforma()));
CREATE POLICY usuario_actualiza_propio ON abasto.usuario FOR UPDATE TO abasto_api
  USING (id = (SELECT app.usuario_actual())) WITH CHECK (id = (SELECT app.usuario_actual()));
```

6. Grants: `GRANT SELECT, INSERT, UPDATE ON abasto.empresa TO abasto_api`; `GRANT SELECT ON abasto.empresa TO abasto_worker`; `GRANT SELECT ON abasto.usuario TO abasto_api, abasto_worker`; `GRANT UPDATE (ultimo_acceso_en, ultima_empresa_id, terminos_version, terminos_aceptados_en) ON abasto.usuario TO abasto_api` (RF-BD-006.CA5, grant por columna). Ningún `DELETE` (RF-BD-006.CA2). `abasto_respaldo` ya los lee por los privilegios por defecto de B0.
7. Función de puerta `app.es_super_admin` (07 §3.3.4; T2-11), en este orden: `GRANT USAGE ON SCHEMA abasto TO abasto_puerta`; `GRANT SELECT (id, es_super_admin, eliminado_en) ON abasto.usuario TO abasto_puerta`; `GRANT USAGE, CREATE ON SCHEMA app TO abasto_puerta`; `RESET ROLE`; `SET ROLE abasto_puerta`; `ALTER DEFAULT PRIVILEGES FOR ROLE abasto_puerta REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC` (lo heredan las funciones de la Tarea 5); `CREATE FUNCTION app.es_super_admin(p_usuario_id uuid) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $cuerpo$ SELECT coalesce((SELECT u.es_super_admin FROM abasto.usuario u WHERE u.id = p_usuario_id AND u.eliminado_en IS NULL), false) $cuerpo$`; `REVOKE EXECUTE ON FUNCTION app.es_super_admin(uuid) FROM PUBLIC`; `GRANT EXECUTE ON FUNCTION app.es_super_admin(uuid) TO abasto_api, abasto_worker`; `SET ROLE abasto_owner`; `REVOKE USAGE, CREATE ON SCHEMA app FROM abasto_puerta`.
8. `app.fijar_contexto` (plpgsql, `SET search_path = ''`, invoker), `REVOKE EXECUTE ... FROM PUBLIC` y `GRANT EXECUTE ... TO abasto_api, abasto_worker`. Valida en este orden y, ante la primera falla, `RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'CONTEXTO_INVALIDO', DETAIL = '<motivo>'` (el motivo nombra la regla, nunca un valor): rol nulo o fuera de los ocho de CA4; `p_es_plataforma` nulo; `p_es_plataforma` con empresa (CA4); rol `plataforma` sin `p_es_plataforma` y `p_es_plataforma` con un rol que no sea `plataforma` ni `sistema` (T2-5); rol de soporte sin `p_acceso_soporte_id` (CA4) y acceso con otro rol (T2-5); rol `usuario` con empresa (CA4); rol de empresa sin empresa y `sistema` sin empresa ni plataforma (T2-5); `p_empresa_id` no nulo con `app.es_super_admin(p_usuario_id)` y un rol que no sea `soporte_lectura`, `soporte_escritura` ni `sistema` (CA4); `p_actor_tipo` y `p_solicitud_id` (T2-5); y las sucursales (CA5 y T2-5): nulas, `todas` para `encargado_sucursal`, una lista para otro rol, o una lista que no se puede convertir a `uuid[]` (se captura `invalid_text_representation` en un bloque propio), con más de una dimensión o con un nulo. Después ejecuta las ocho `PERFORM set_config('app.<variable>', <valor>, true)`: `empresa_id`, `usuario_id` y `acceso_soporte_id` como texto o `''`; `rol`; `sucursal_ids` como `'todas'` o `v_lista::text` (normalizada: `{a,b}` en minúsculas y sin espacios); `es_plataforma` como `'si'` o `''`; `actor_tipo`; `solicitud_id`.
9. `app.validar_transicion()` (plpgsql, `SET search_path = ''`, invoker; `REVOKE EXECUTE ... FROM PUBLIC`, nadie la llama):

```sql
CREATE FUNCTION app.validar_transicion() RETURNS trigger LANGUAGE plpgsql SET search_path = ''
AS $cuerpo$
DECLARE
    v_desde text := CASE WHEN TG_OP = 'INSERT' THEN '_nueva' ELSE OLD.estado END;
BEGIN
    IF TG_OP = 'UPDATE' AND OLD.estado IS NOT DISTINCT FROM NEW.estado THEN
        RETURN NEW;  -- 07 RF-BD-002.CA5
    END IF;
    IF NOT EXISTS (SELECT 1 FROM abasto.transicion_permitida t
                    WHERE t.entidad = TG_TABLE_NAME AND t.desde = v_desde AND t.hacia = NEW.estado) THEN
        RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'TRANSICION_NO_PERMITIDA',
            DETAIL = format('%s: %s → %s', TG_TABLE_NAME, v_desde, NEW.estado);
    END IF;
    RETURN NEW;
END
$cuerpo$;
```

10. Disparadores de `empresa`: `CREATE TRIGGER empresa_marcar_actualizacion BEFORE UPDATE ON abasto.empresa FOR EACH ROW EXECUTE FUNCTION app.marcar_actualizacion()` y `CREATE TRIGGER empresa_validar_transicion BEFORE INSERT OR UPDATE OF estado ON abasto.empresa FOR EACH ROW EXECUTE FUNCTION app.validar_transicion()`.

`downgrade` deshace todo en orden inverso, con `RESET ROLE` para borrar `app.es_super_admin` (es de `abasto_puerta`; `abasto_migraciones` es miembro, decisión 10 de B0), `ALTER DEFAULT PRIVILEGES FOR ROLE abasto_puerta GRANT EXECUTE ON FUNCTIONS TO PUBLIC`, los `REVOKE` de `abasto_puerta` y `SET ROLE abasto_owner` antes de seguir; quita las FK de T2-16 y deja el esquema igual que antes del `upgrade` (lo exige `test_baja_y_sube_la_ultima`).

- [ ] **Step 4: Escribir los modelos, la matriz y los catálogos**

- `Usuario` y `Empresa` en `modelos/plataforma.py` con las columnas, tipos (`CORREO`, `RUT`), nulos, defectos de servidor, `UniqueConstraint`, `Index` (el de `rut` con `postgresql_where=text("estado <> 'eliminada'")`) y FK de Step 3 (la de `ultima_empresa_id` con `use_alter=True`, por el ciclo con `empresa`); los CHECK también, aunque `alembic check` no los compara. `Plan.creado_por`, `ConfiguracionPlataforma.creado_por`, `Feriado.creado_por` y `Feriado.actualizado_por` pasan a `ForeignKey("abasto.usuario.id")`, y se borran los comentarios "la agrega B1". `modelos/__init__.py` exporta `Usuario` y `Empresa`.
- `infra/sql/matriz_grants.csv` suma estas 22 filas (el objeto de una función con varios argumentos va entre comillas, porque lleva comas):

```csv
abasto_api,app,"fijar_contexto(uuid, uuid, text, text, uuid, boolean, text, text)",funcion,EXECUTE
abasto_worker,app,"fijar_contexto(uuid, uuid, text, text, uuid, boolean, text, text)",funcion,EXECUTE
abasto_api,app,sucursal_permitida(uuid),funcion,EXECUTE
abasto_worker,app,sucursal_permitida(uuid),funcion,EXECUTE
abasto_api,app,puede_escribir(),funcion,EXECUTE
abasto_worker,app,puede_escribir(),funcion,EXECUTE
abasto_api,app,es_super_admin(uuid),funcion,EXECUTE
abasto_worker,app,es_super_admin(uuid),funcion,EXECUTE
abasto_api,abasto,empresa,tabla,SELECT
abasto_api,abasto,empresa,tabla,INSERT
abasto_api,abasto,empresa,tabla,UPDATE
abasto_worker,abasto,empresa,tabla,SELECT
abasto_api,abasto,usuario,tabla,SELECT
abasto_worker,abasto,usuario,tabla,SELECT
abasto_api,abasto,usuario,tabla,UPDATE(ultimo_acceso_en)
abasto_api,abasto,usuario,tabla,UPDATE(ultima_empresa_id)
abasto_api,abasto,usuario,tabla,UPDATE(terminos_version)
abasto_api,abasto,usuario,tabla,UPDATE(terminos_aceptados_en)
abasto_puerta,abasto,*,esquema,USAGE
abasto_puerta,abasto,usuario,tabla,SELECT(id)
abasto_puerta,abasto,usuario,tabla,SELECT(es_super_admin)
abasto_puerta,abasto,usuario,tabla,SELECT(eliminado_en)
```

- `infra/sql/tablas_plataforma.txt` suma `usuario` ("Persona que entra a Abasto: puede estar en varias empresas, así que no lleva empresa_id (07 §3.4.1, RF-BD-006.CA5)") y `empresa` ("Raíz del aislamiento: su id es el empresa_id de las demás tablas (07 §3.4.1, RF-BD-006.CA2)"), separados por tabulador.
- `campos_requeridos.txt` suma los campos de 00 §5.1: `empresa.` `razon_social`, `nombre_fantasia`, `rut`, `rubro`, `estado`, `sistema_ventas`, `sistema_ventas_detalle`, `corrida_vigente_id`, `ultima_actividad_en`, `origen_alta`, `motivo_suspension`, `motivo_suspension_texto`, `suspendida_en`, `eliminacion_programada_en`, `eliminacion_pedida_en`, `eliminacion_pedida_por`, `eliminacion_pedida_por_tipo`, `estado_antes_de_eliminar`, `eliminada_en`, `correo_oc_pausado_en`, `dolor_principal`, `contrato_encargo_version`, `contrato_encargo_aceptado_en` y `contrato_encargo_aceptado_por`; `usuario.` `correo`, `nombre`, `es_super_admin`, `ultimo_acceso_en`, `auth_user_id`, `terminos_version`, `terminos_aceptados_en`, `ultima_empresa_id`, `eliminado_en` y `correo_cambiado_en`, con el comentario "`tiene_2fa` y `segundo_factor_restablecido_en`: B10 (C3, decisión T2-1 del plan B1)".
- `docs/privacidad/inventario.md` suma `usuario.correo`, `usuario.nombre` y `usuario.correo_cambiado_en` (dato de la persona; para entrar, avisar y mostrar quién hizo qué; se anonimiza al borrar la cuenta o la empresa, 01 RF-PLAT-008 y 06 RF-SEG-028), y `empresa.razon_social`, `empresa.nombre_fantasia` y `empresa.rut` (dato de la pyme; para identificarla y facturar en el plan Pago; se anula al quedar `eliminada`, 06 RF-SEG-028.CA3); el párrafo "En B0 no hay datos de personas" pasa a "Desde B1 hay datos de personas en `usuario`".
- `catalogo_bd.py`, `utiles_bd.py` e `infra/ci/importaciones.py`: las funciones de Interfaces. `transacciones_fuera_del_adaptador` y `cambios_de_contexto_fuera_de_lugar` recorren el AST como `usos_de_conexion_fuera_del_adaptador` (`_archivos_python`, rutas POSIX relativas, `FileNotFoundError` si la raíz no existe).

- [ ] **Step 5: Implementar el contexto y las sesiones en el adaptador**

- `_FIJAR_CONTEXTO = text("SELECT app.fijar_contexto(CAST(:empresa_id AS uuid), CAST(:usuario_id AS uuid), :rol, :sucursal_ids, CAST(:acceso_soporte_id AS uuid), :es_plataforma, :actor_tipo, :solicitud_id)")`: los ocho valores van siempre como parámetros enlazados (RF-SEG-003.CA1).
- Un `_abrir(motor, contexto)` común crea `AsyncSession(motor, expire_on_commit=False)`, guarda el contexto en `sesion.info` (claves privadas `_CONTEXTO_INICIAL` y `_CONTEXTO_VIGENTE`) y registra en `sesion.sync_session` un `after_begin` que ejecuta `_FIJAR_CONTEXTO` con `contexto.parametros()` sobre la conexión que empieza la transacción y deja `_CONTEXTO_VIGENTE = _CONTEXTO_INICIAL` (T2-7). No usa `sesion.begin()` como administrador de contexto, para admitir un `commit` intermedio: entrega la sesión, al salir sin error hace `await sesion.commit()`, ante cualquier excepción `await sesion.rollback()` y la vuelve a lanzar, y siempre `await sesion.close()`. `sesion_de_empresa` y `sesion_de_plataforma` validan su tipo de contexto (T2-6) y delegan en `_abrir`.
- `cambiar_contexto_a_sistema` arma el contexto nuevo con `dataclasses.replace`, ejecuta `_FIJAR_CONTEXTO` con él en la transacción en curso (si aún no había, el `after_begin` fija primero el inicial) y lo deja en `_CONTEXTO_VIGENTE`.
- El docstring del módulo agrega que el contexto se fija por transacción y nunca por sesión, y que solo este módulo nombra `app.fijar_contexto`.

- [ ] **Step 6: Ver que pasan**

Run: `uv run python -m infra.local.levantar && uv run pytest apps/api/pruebas/bd/test_contexto_c7.py apps/api/pruebas/bd/test_tablas_raiz.py apps/api/pruebas/bd/test_transiciones.py apps/api/pruebas/bd/test_sesiones.py -v`
Expected: `... (base abasto, revisión <rev>)` y `71 passed` (43 de contexto: 1 + 17 inválidos + 9 válidos + 7 de sucursal + 1 sin contexto + 3 de escritura + 4 de super-admin + 1 de catálogo; 16 de tablas raíz, 3 de transiciones y 9 de sesiones).

Run: `uv run pytest apps/api/pruebas/calidad/test_regla_sesiones.py apps/api/pruebas/aislamiento apps/api/pruebas/migraciones apps/api/pruebas/seguridad -v`
Expected: todo en verde, con las 2 pruebas nuevas de la regla, las 4 nuevas de `test_estructura.py`, `test_privilegios_fuera_de_matriz_esquema_vigente` (matriz con las 22 filas), `test_funciones_definer_indebidas_esquema_vigente` (`app.es_super_admin` está en 07 §3.3.4 y es de `abasto_puerta`), `test_alembic_check_sin_diferencias`, `test_baja_y_sube_la_ultima`, `test_campos_requeridos_existen`, `test_modelos_por_grupo_de_07` y `test_columnas_personales_en_inventario`.

- [ ] **Step 7: Corregir 07 y 06**

- 07 RF-BD-002: tras CA5, "**`app.validar_transicion()` (normativa).** Disparador genérico `BEFORE INSERT OR UPDATE OF estado`, `SECURITY INVOKER`; la entidad es el nombre de la tabla (`TG_TABLE_NAME`); el CHECK de la enumeración se llama `ck_<tabla>_estado_valido` (decisión T2-8 del plan B1)".
- 07 RF-BD-004: un párrafo normativo "**`app.fijar_contexto` (normativa)**" con la firma, `plpgsql VOLATILE SECURITY INVOKER`, el formato de `p_sucursal_ids` (`todas` o un arreglo `{uuid,…}`; `{}` no da acceso) y la lista completa de rechazos de Step 3.8, marcando los de T2-5 como "decisión del plan B1, Tarea 2".
- 07 RF-BD-006: un bloque "**Políticas Esp de `empresa` y `usuario` (normativa)**" con el SQL de Step 3.5 más `usuario_de_mi_empresa`, que crea la Tarea 3: `CREATE POLICY usuario_de_mi_empresa ON abasto.usuario FOR SELECT TO abasto_api, abasto_worker USING (EXISTS (SELECT 1 FROM abasto.membresia m WHERE m.usuario_id = usuario.id));` (el `EXISTS` respeta la RLS de `membresia`, que limita a la empresa del contexto). La fila `empresa` de §3.3.5 pasa a "Esp (RF-BD-006.CA2) y restrictivas de solo lectura del soporte (T2-4)".
- 07 RF-BD-010: `tiene_2fa` y `segundo_factor_restablecido_en` con "(B10, C3; decisión T2-1 del plan B1)"; `corrida_vigente_id` con "FK desde B4 (T2-2)"; la regla de `eliminacion_programada_en` pasa a "CHECK: no nulo si `estado = 'por_eliminar'`; nulo salvo en `por_eliminar` o `eliminada` (06 RF-SEG-028.CA3; T2-10)".
- 06 RF-SEG-003, fila `p_sucursal_ids`: "Texto `todas` o un arreglo `{uuid,…}` (07 RF-BD-004); una lista vacía (`{}`) no da acceso a ninguna sucursal".

- [ ] **Step 8: Verificar**

Run: `uv run python -m infra.ci.verificar_local`
Expected: todas las verificaciones locales en verde (la suite completa de pytest con `objetos_rotos`, ruff, mypy y lo de la web), sobre la rama al día con `main`.

- [ ] **Step 9: Commit**

```bash
git add apps/api/migraciones/versions apps/api/src/abasto_api/bd/adaptador.py apps/api/src/abasto_api/modelos apps/api/pruebas infra/ci/importaciones.py infra/sql/matriz_grants.csv infra/sql/tablas_plataforma.txt docs/privacidad/inventario.md docs/requerimientos/06-arquitectura-seguridad-y-rnf.md docs/requerimientos/07-modelo-de-datos-y-api.md
git commit -m "feat(bd): contexto C7 con fijar_contexto, tablas raíz y sesiones con contexto"
```
