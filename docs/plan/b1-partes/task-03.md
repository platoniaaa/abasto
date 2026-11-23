### Task 3: Tablas de sucursales, equipo, plan y soporte con RLS

**Revisión de Alembic (D43):** sí: `tablas_equipo_plan_soporte` sobre la de la Tarea 2.

Cumple 07 RF-BD-010.CA1 a CA8 (CA8 sobre los CHECK de `empresa` que crea la Tarea 2); 07 RF-BD-005.CA1 a CA8 (en las tablas de esta tarea; la comparación de todas las tablas contra 07 la generaliza la Tarea 6); 07 RF-BD-006.CA1, CA2, CA3, CA4, CA5, CA7 y CA8 (CA2 y CA5 sobre las políticas de `empresa` y `usuario` de la Tarea 2, más la que esta tarea agrega a `usuario`; de CA8, `preferencia_aviso` y `tablas_plataforma.txt`: `envio_correo` trae sus políticas en la Tarea 4 y las tablas Pu llegan con su bloque); 07 RF-BD-008.CA1 a CA4; 06 RF-SEG-001.CA1 a CA7 (en las tablas de esta tarea; que ningún proceso use un rol dueño o con bypass ya lo prueba B0, Tarea 12); 01 RNF-PLAT-002.CA3. RF-BD-006.CA6 va en la Tarea 4. Las cuatro tablas de B2 (`solicitud_plan_pago`, `acceso_soporte`, `alerta_plataforma` y `cambio_correo`) se crean aquí completas y sin rutas (D19).

Sin "Requiere del fundador": la tarea no necesita cuentas ni decisiones suyas. Las correcciones de 06 y 07 de abajo las aprueban los dueños de esos capítulos antes de unir la tarea.

**Decisiones del plan de esta tarea** (el controlador las pasa a la tabla del encabezado al juntar las partes):

- **Decisión del plan (3a):** `app.soporte_vigente()` devuelve `true` también en contexto de plataforma (`app.es_plataforma()`, que por RF-BD-004.CA4 ya trae `empresa_id` nulo). Se corrige su fila en 07 §3.2. — Por qué: con el texto de 07, el super-admin en el panel tiene `acceso_soporte_id` nulo y es super-admin, así que `soporte_vigente()` da `false`, y la restrictiva Sp anula las permisivas Pl y Pl-L que exige RF-BD-006.CA3: el panel no vería `membresia`, `plan_asignado` ni `solicitud_plan_pago`. En plataforma la permisiva E sigue sin dar filas (empresa nula), así que RF-BD-006.CA7 se mantiene. — Costo si me equivoco: si el dueño de 07 prefiere otra forma (por ejemplo, Sp con `OR app.es_plataforma()` en cada tabla), se cambia el cuerpo de una función y el texto de 7 políticas en una revisión nueva.
- **Decisión del plan (3b):** `app.soporte_vigente()` exige además `alcance = 'lectura_escritura'` cuando el rol del contexto es `soporte_escritura`. — Por qué: `app.puede_escribir()` solo mira el rol; sin esto, un error de la API que fije `soporte_escritura` con un acceso de lectura dejaría escribir. Endurece sin cambiar ningún caso válido. — Costo si me equivoco: ninguno funcional; quitarlo es cambiar el cuerpo de la función.
- **Decisión del plan (3c):** `membresia_sucursal` lleva también la política S (`membresia_sucursal_sucursal`). Se corrige su fila en 07 §3.3.5 a "E, Sp, S". — Por qué: 06 RF-SEG-001.CA4 (ubicuo) la exige en toda tabla con columna de sucursal, y la regla de catálogo `politicas_de_empresa_faltantes` de B0 ya la pide; 07 §3.3.5 la omitió. — Costo si me equivoco: un Encargado solo ve sus propias filas de `membresia_sucursal` (no las de otras sucursales), lo que no cambia ningún flujo de B1; quitarla es una revisión con un `DROP POLICY`.
- **Decisión del plan (3d):** la unicidad del código de sucursal no distingue mayúsculas y se suma la del nombre: `uq_sucursal_codigo (empresa_id, lower(codigo))` y `uq_sucursal_nombre (empresa_id, lower(nombre))`, ambas `WHERE eliminado_en IS NULL`. Se corrige 07 §3.4.1 (`sucursal`). — Por qué: 01 RF-PLAT-020.CA3 rechaza código o nombre repetidos "sin distinguir mayúsculas" con `CONFLICTO_UNICIDAD` y `detalle.restriccion`, y RNF-PLAT-002 pide que esas reglas no tengan carreras; un índice es la única técnica sin carreras. — Costo si me equivoco: dos sucursales "A1" y "a1" no pueden convivir; volver a la regla de 07 es reemplazar un índice.
- **Decisión del plan (3e):** `alerta_plataforma.empresa_id` es `uuid NULL DEFAULT app.empresa_actual()`, figura junto a `auditoria` y `clave_idempotencia` en la excepción de nulos de `catalogo_bd.py` y de 06 RF-SEG-001.CA2, tiene el índice `ix_alerta_plataforma_empresa_id_abierta_en (empresa_id, abierta_en DESC)` y su enumeración `tipo` suma `correo_oc_pausado` (00 §5.1). Se corrigen 06 RF-SEG-001.CA2 y la tabla de 07 §3.4.1. — Por qué: 07 la define nula (Ref), 06 RF-SEG-001.CA7 pide un índice con `empresa_id` primero en toda tabla con `empresa_id`, y 00 §5.1 ya lista `correo_oc_pausado` (04 RF-COM-024.CA4, etapa 1). Con el valor por defecto, el trabajador crea la alerta sin nombrar la empresa (RF-BD-006.CA4). — Costo si me equivoco: un índice de más o un valor de enumeración que B6 no use; se retiran con una revisión.
- **Decisión del plan (3f):** el texto de las políticas que no son del patrón de RF-BD-005 (Pl, Pl-L, la escritura de plataforma de G y las Esp de `usuario`, `preferencia_aviso`, `acceso_soporte`, `alerta_plataforma` y `cambio_correo`) pasa a 07 como bloque normativo bajo §3.3.5, con las 17 sentencias de esta tarea. Las Pl, Pl-L y la escritura de G son solo para `abasto_api` (el trabajador no escribe en plataforma). — Por qué: 07 nombra esas políticas pero no da su texto, y RF-BD-005.CA1 y 06 RF-PRU-001.CA1 comparan el texto; sin un texto en 07 la prueba compararía la revisión consigo misma. — Costo si me equivoco: si el dueño de 07 cambia una expresión, una revisión nueva con el `DROP POLICY` y el `CREATE POLICY` de esa política.
- **Decisión del plan (3g):** esta tarea agrega a `usuario` la política `usuario_de_la_empresa` (visible si tiene una membresía visible en la empresa del contexto, RF-BD-006.CA5). — Por qué: la Tarea 2 crea `usuario` antes de que exista `membresia`, así que no puede escribirla. — Costo si me equivoco: ninguno; si la Tarea 2 ya la creó con otro nombre, esta tarea la reemplaza en su revisión y conserva el nombre de aquí.
- **Decisión del plan (3h):** `app.exigir_administrador()` toma la fila de la empresa con `FOR NO KEY UPDATE` antes de contar Administradores, y aborta con `P0001` y mensaje `ULTIMO_ADMINISTRADOR`; `traducir_error_bd` traduce ese mensaje a 409 `ULTIMO_ADMINISTRADOR`. — Por qué: un disparador diferido sin bloqueo deja pasar dos desactivaciones cruzadas confirmadas a la vez (cada una ve activo al otro); con el bloqueo, la segunda espera a la primera y, en `READ COMMITTED`, su consulta siguiente ve el cambio confirmado. `FOR NO KEY UPDATE` no choca con los `FOR KEY SHARE` de las claves foráneas hacia `empresa`. El código ya está en el catálogo de 07. — Costo si me equivoco: las actualizaciones de membresías de una misma empresa se serializan al confirmar (pocas por día); quitar el bloqueo es cambiar el cuerpo de la función.
- **Decisión del plan (3i):** los disparadores de validación usan el SQLSTATE que la API ya traduce: sucursal ajena en `invitacion.sucursal_ids` → `23503` (restricción `fk_invitacion_sucursal_ids_sucursal`, 422 `REFERENCIA_INVALIDA`); `membresia_sucursal` de una membresía que no es de Encargado → `23514` (`ck_membresia_sucursal_rol_encargado`, 422 `VALIDACION`); `cambio_correo.correo_nuevo` de otro usuario → `23505` (`uq_cambio_correo_correo_nuevo_libre`, 409 `CONFLICTO_UNICIDAD`); autorización de soporte fuera de las reglas → `42501` (`AUTORIZACION_SOPORTE_NO_PERMITIDA`, 404 `NO_ENCONTRADO` con alerta). Las sucursales de una invitación deben ser de la empresa y no estar eliminadas. — Por qué: ningún código de error nuevo y la misma respuesta que daría una clave foránea o un CHECK. — Costo si me equivoco: cambiar un `ERRCODE` en una función.
- **Decisión del plan (3j):** `app.limites_validos(jsonb)` exige además que `limite_sucursales`, `limite_usuarios` y `limite_productos` sean enteros. — Por qué: 1,5 sucursales no tiene sentido y C6 los compara con conteos. — Costo si me equivoco: ninguno; quitar una condición.
- **Decisión del plan (3k):** `app.validar_transicion` va también en `cambio_correo`, que 07 RF-BD-002 lista entre las tablas con estado aunque el alcance de esta tarea no la nombraba. — Por qué: RF-BD-002.CA2 es ubicuo para toda tabla con máquina de 00 §6. — Costo si me equivoco: ninguno.
- **Decisión del plan (3l):** las pruebas de base de esta tarea fijan el contexto con SQL (`utiles_contexto.en_contexto_url`, psycopg síncrono), llamando a `app.fijar_contexto(p_empresa_id uuid, p_usuario_id uuid, p_rol text, p_sucursal_ids text, p_acceso_soporte_id uuid, p_es_plataforma boolean, p_actor_tipo text, p_solicitud_id text)` con `p_sucursal_ids` = `'todas'` o un literal de arreglo `'{<uuid>,...}'`, tal como lo fija 07 RF-BD-004. — Por qué: las pruebas de carreras necesitan dos conexiones reales en hilos, y así no dependen de `sesion_de_empresa`, que prueba la Tarea 2. — Costo si me equivoco: si la Tarea 2 fija otros tipos de parámetros, se ajusta una sola función de `utiles_contexto.py`.

**Files:**
- Create: `apps/api/migraciones/versions/<AAAAMMDD_HHMM>_<rev>_tablas_equipo_plan_soporte.py` (fecha y hora de creación; `down_revision` = la cabeza que deja la Tarea 2)
- Create: `apps/api/src/abasto_api/modelos/bloques.py`, `apps/api/src/abasto_api/modelos/enumeraciones.py`, `apps/api/src/abasto_api/modelos/equipo.py`, `apps/api/src/abasto_api/modelos/planes_y_soporte.py`; Modify: `apps/api/src/abasto_api/modelos/__init__.py`
- Modify: `apps/api/src/abasto_api/errores/base_datos.py` (`P0001` `ULTIMO_ADMINISTRADOR`)
- Modify: `infra/sql/matriz_grants.csv`, `infra/sql/tablas_plataforma.txt`, `apps/api/pruebas/catalogo/campos_requeridos.txt`, `docs/privacidad/inventario.md`
- Modify: `apps/api/pruebas/catalogo_bd.py` (`alerta_plataforma` en `_TABLAS_CON_EMPRESA_NULA`; `POLITICAS_ESPECIALES`; `politica_de`), `apps/api/pruebas/utiles_especificacion.py` (`columnas_de_07`, `patron_rls_07`, `politicas_especiales_07`)
- Modify: `apps/api/pruebas/utiles_contexto.py` (de la Tarea 2: suma las funciones de Interfaces sin cambiar `en_contexto`, `contexto`, `fijar_sql` ni `sembrar_raices`); Create: `apps/api/pruebas/bd/conftest.py` (fixtures `semilla_ab` y `empresa_vacia`)
- Modify: `docs/requerimientos/07-modelo-de-datos-y-api.md` (§3.2 fila `app.soporte_vigente`, 3a y 3b; §3.3.5 fila `membresia_sucursal`, 3c, y el bloque nuevo "Texto de las políticas de plataforma y especiales (normativo)", 3f; §3.4.1 `sucursal`, 3d, y `alerta_plataforma`, 3e) y `docs/requerimientos/06-arquitectura-seguridad-y-rnf.md` (RF-SEG-001.CA2, 3e), citando esta tarea
- Modify (pruebas de B0 cuya expectativa cambia): `apps/api/pruebas/datos_referencia/test_tablas_referencia.py` (`test_rls_forzada_y_lectura_global`, `test_modelos_declaran_su_modulo`), `apps/api/pruebas/aislamiento/test_estructura.py` (prueba nueva de `POLITICAS_ESPECIALES`), `apps/api/pruebas/unitarias/test_errores.py` (prueba nueva de `ULTIMO_ADMINISTRADOR`)
- Test: `apps/api/pruebas/bd/test_tablas_equipo_plan_soporte.py`, `apps/api/pruebas/bd/test_politicas_equipo_plan_soporte.py`

**Interfaces:**
- Consumes:
  - De B0: `Base`, `ESQUEMA` y la convención de nombres de `abasto_api/modelos/base.py`; `MONTO_CLP` y `CORREO` de `modelos/tipos.py`; `app.empresa_actual()`, `app.usuario_actual()`, `app.rol_actual()`, `app.es_plataforma()`, `app.acceso_soporte_actual()` y `app.marcar_actualizacion()`; las tablas `plan`, `configuracion_plataforma`, `feriado` y `transicion_permitida` con sus transiciones sembradas (`membresia`, `invitacion`, `solicitud_plan_pago`, `acceso_soporte`, `alerta_plataforma` y `cambio_correo` ya están en `transiciones.csv`); las fixtures `base_desechable`, `conexion_desechable` y `conexion_migrada`; `UrlsBase` (`admin`, `migraciones`, `api`, `trabajador`); `Hallazgo`, `empresa_id_mal_definida`, `politicas_de_empresa_faltantes`, `fks_sin_empresa`, `vistas_indebidas`, `leer_matriz`, `privilegios_fuera_de_matriz` de `catalogo_bd.py`; `tabla_markdown` de `utiles_especificacion.py`; `traducir_error_bd` de `abasto_api/errores/base_datos.py`; `correo_sintetico` de `infra/seeds/sinteticos.py`; `RUTA_07` y `RAIZ_REPO` de `infra/rutas.py`.
  - De la Tarea 2: las tablas `abasto.empresa` (con sus CHECK de RF-BD-010.CA8, su política `empresa_empresa` y `empresa_plataforma`, sin `DELETE` para los roles en ejecución y con `UPDATE` para `abasto_api`) y `abasto.usuario` (con su RLS Esp, el grant por columna de RF-BD-006.CA5 y `SELECT` para `abasto_puerta`); `app.fijar_contexto(...)` con la firma de la decisión 3l; `app.sucursal_permitida(p uuid)`, `app.puede_escribir()`, `app.es_super_admin(p_usuario_id uuid)`; la función de disparador `app.validar_transicion()`, que toma la entidad de `TG_TABLE_NAME` y valida `_nueva → estado` en la inserción; los modelos `Empresa` y `Usuario` registrados en `abasto_api.modelos`.
- Produces:
  - Tablas `abasto.sucursal`, `membresia`, `membresia_sucursal`, `invitacion`, `plan_asignado`, `preferencia_aviso`, `solicitud_plan_pago`, `acceso_soporte`, `alerta_plataforma` y `cambio_correo`, con las columnas exactas de 07 §3.4.1 y las restricciones, índices, políticas y disparadores del Step 4.
  - Funciones SQL: `app.soporte_vigente() RETURNS boolean` (`SECURITY DEFINER`, `VOLATILE`, dueña `abasto_puerta`, `SET search_path = ''`, `EXECUTE` solo a `abasto_api` y `abasto_worker`); `app.limites_validos(p jsonb) RETURNS boolean` (`IMMUTABLE`, `SECURITY INVOKER`, `EXECUTE` a `abasto_api` y `abasto_worker`); las funciones de disparador `SECURITY INVOKER` de `abasto_owner`, con `EXECUTE` revocado a PUBLIC: `app.exigir_administrador()`, `app.validar_autorizacion_soporte()`, `app.validar_membresia_sucursal()`, `app.validar_sucursales_invitacion()` y `app.validar_correo_nuevo()`.
  - `abasto_api/modelos/bloques.py`: los mixins `BloqueEmpresa` ([T]: `empresa_id` con `ForeignKey("abasto.empresa.id")` y `server_default=text("app.empresa_actual()")`), `BloqueAutoriaEditable` ([AE], con `creado_por` → `ForeignKey("abasto.usuario.id")`), `BloqueAutoriaInsercion` ([AI]) y `BloqueBorradoLogico` ([BL]), con `declared_attr` para las claves foráneas. Si la Tarea 2 definió el bloque [AE] dentro de `Empresa`, se mueve aquí y `Empresa` lo usa.
  - `abasto_api/modelos/enumeraciones.py` (`StrEnum`, cada una igual a su CHECK): `RolSucursal` (`sucursal`, `bodega_central`), `RolMembresia` (`administrador`, `comprador`, `encargado_sucursal`), `EstadoMembresia` (`activa`, `desactivada`), `EstadoInvitacion` (`pendiente`, `aceptada`, `vencida`, `revocada`), `FormaCobro` (`transferencia`, `factura`, `en_linea`), `EstadoSolicitudPlanPago` (`solicitada`, `llamada_agendada`, `integrando`, `activo`, `descartada`), `OrigenSolicitudPlanPago` (`desde_abasto`, `contacto_directo`), `MotivoDescarte` (`no_responde`, `no_califica`, `precio`, `prefiere_gratis`, `retirada_por_cliente`, `otro`), `EstadoAccesoSoporte` (`solicitado`, `autorizado`, `rechazado`, `vencido`, `revocado`), `AlcanceSoporte` (`lectura`, `lectura_escritura`), `TipoAlerta` (los 13 de 07 más `correo_oc_pausado`), `EstadoAlerta` (`abierta`, `atendida`), `EstadoCambioCorreo` (`pendiente`, `aplicado`, `cancelado`), `CausaCancelacionCambioCorreo` (`no_fui_yo`, `rechazado_administrador`, `enlace_vencido`, `cancelado_super_admin`); y `CLAVES_LIMITES_PROPIOS: tuple[str, ...] = ("limite_sucursales", "limite_usuarios", "limite_productos", "ia_tope_mensual_usd")`, que usa la Tarea 9.
  - Modelos con `{"info": {"modulo": "plataforma"}}` (todas son de 07 §3.4.1): `Sucursal`, `Membresia`, `MembresiaSucursal`, `Invitacion`, `PreferenciaAviso` y `CambioCorreo` en `modelos/equipo.py`; `PlanAsignado`, `SolicitudPlanPago`, `AccesoSoporte` y `AlertaPlataforma` en `modelos/planes_y_soporte.py`. Cada CHECK se arma desde su enumeración.
  - `catalogo_bd.py`: `POLITICAS_ESPECIALES: Mapping[str, tuple[str, ...]] = {"alerta_plataforma": ("alerta_plataforma_lectura", "alerta_plataforma_cambia", "alerta_plataforma_inserta")}` (la Tarea 4 suma `auditoria`), que `politicas_de_empresa_faltantes` exige en lugar del patrón E y Sp para esas tablas; y `politica_de(con, tabla: str, nombre: str) -> tuple[str, bool, tuple[str, ...], str | None, str | None]` (`cmd`, permisiva, roles, `qual` y `with_check` de `pg_policies`, tal como los normaliza Postgres).
  - `utiles_especificacion.py`: `columnas_de_07(ruta: Path, tabla: str) -> dict[str, tuple[str, bool]]` (columna → (tipo, admite nulos) de la tabla de 07 §3.4 que abre `**`<tabla>`** ·`, con los bloques [T], [AE], [AI] y [BL] de la línea de título o de una fila expandidos según RF-BD-001, `id uuid` no nulo salvo que el título diga "PK `(...)`", y una celda con varios nombres y un tipo, o tantos tipos como nombres, repartida); `patron_rls_07(ruta: Path) -> dict[str, str]` (sufijo `empresa`, `soporte`, `soporte_borra`, `sucursal`, `padre`, `usuario`… → la sentencia `CREATE POLICY` del bloque SQL de RF-BD-005, escrita sobre la tabla `t`); `politicas_especiales_07(ruta: Path) -> dict[str, tuple[str, str]]` (nombre de política → (tabla, sentencia) del bloque nuevo de §3.3.5).
  - `apps/api/pruebas/utiles_contexto.py` (lo suma al archivo de la Tarea 2, que ya tiene `en_contexto(con, **cambios)` sobre una conexión abierta; esta abre la suya desde una URL y por eso se llama distinto):
    - `@contextmanager def en_contexto_url(url: str, *, empresa_id: UUID | None, usuario_id: UUID | None, rol: str, sucursal_ids: str | Sequence[UUID] = "todas", acceso_soporte_id: UUID | None = None, es_plataforma: bool = False, actor_tipo: str = "usuario") -> Iterator[psycopg.Connection[Any]]`: abre una conexión con `url` (sin autocommit), llama a `app.fijar_contexto` como primera sentencia con `p_solicitud_id = "prueba"` y cede la conexión; al salir confirma si no hubo error (un disparador diferido falla ahí) y si no, revierte.
    - `con_tabla(sentencia: str, de: str, a: str) -> str`: reemplaza `abasto.<de>` por `abasto.<a>` y el calificador `<de>.` por `<a>.`, sin tocar los nombres de las políticas.
    - `esperar_bloqueo(url_admin: str, pid: int, segundos: float = 10.0) -> None`: espera hasta que `pg_stat_activity` muestre el `pid` con `wait_event_type = 'Lock'`; lanza `TimeoutError` si no ocurre.
    - `@dataclass(frozen=True) class SemillaAB` con `empresa_a`, `empresa_b`, `sucursal_a1`, `sucursal_a2`, `sucursal_b1`, `admin_a`, `encargado_a1`, `encargado_a2`, `admin_b`, `encargado_b1`, `super_admin` (ids de `usuario`), `membresia_admin_a`, `membresia_encargado_a1`, `membresia_encargado_a2`, `membresia_admin_b`, `membresia_encargado_b1`, `plan_gratis`, `invitacion_a`, `invitacion_b`, `solicitud_a`, `solicitud_b`, `acceso_a` y `acceso_b` (todos `UUID`).
    - `sembrar_dos_empresas(urls: UrlsBase) -> SemillaAB`: con `urls.migraciones` crea seis usuarios (`correo_sintetico(1)` a `(6)`: `admin_a`, `encargado_a1`, `encargado_a2`, `admin_b`, `encargado_b1` y `super_admin` con `es_super_admin = true`; nombres "Usuario 0001"… y `auth_user_id` "ba-0001"…), las empresas "Ferretería Prueba Uno SpA" (A) y "Distribuidora Prueba Dos SpA" (B), las sucursales A1 ("Casa matriz"), A2 ("Sucursal Maipú") y B1 ("Casa matriz"), las cinco membresías activas, las tres filas de `membresia_sucursal` (cada Encargado con su sucursal), un `plan_asignado` vigente de Gratis por empresa, una invitación `pendiente` de Comprador por empresa (`correo_sintetico(101)` en A y `(102)` en B, `vence_en = now() + interval '7 days'`, `token_hash` = SHA-256 de 32 bytes aleatorios), una `solicitud_plan_pago` `solicitada` por empresa y `acceso_b` `solicitado` (lectura, `solicitado_por = super_admin`); y con `urls.api`, en el contexto del Administrador de A, `acceso_a` `autorizado` (alcance `lectura`, motivo "Revisión de la carga de prueba", `duracion_horas = 1`, `autorizado_por = admin_a`, `autorizado_en = now()`, `vence_en = now() + interval '1 hour'`). La Tarea 5 la cambia para crear los usuarios en `better_auth."user"` y dejar que `app.espejo_usuario` los copie, sin cambiar su firma.
    - `crear_empresa_vacia(url_migraciones: str) -> tuple[UUID, UUID]`: crea "Comercial Prueba Tres SpA" con un usuario `correo_sintetico(9)` sin membresía y devuelve `(empresa_id, usuario_id)`.
    - `agregar_administrador(url_migraciones: str, empresa_id: UUID, correo: str) -> tuple[UUID, UUID]`: crea un usuario y su membresía activa de Administrador; devuelve `(usuario_id, membresia_id)`.
  - `apps/api/pruebas/bd/conftest.py`: fixtures `semilla_ab(base_desechable) -> SemillaAB` y `empresa_vacia(base_desechable) -> tuple[UUID, UUID]`.
  - La Tarea 6 reutiliza `en_contexto_url` y `politica_de`; sus fábricas reemplazan `sembrar_dos_empresas` en la batería, pero esta función queda para estas pruebas.

- [ ] **Step 1: Escribir las pruebas que fallan**

`apps/api/pruebas/bd/test_tablas_equipo_plan_soporte.py` (todas con `@pytest.mark.bd`):

```python
TABLAS = ("sucursal", "membresia", "membresia_sucursal", "invitacion", "plan_asignado", "preferencia_aviso",
          "solicitud_plan_pago", "acceso_soporte", "alerta_plataforma", "cambio_correo")

@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-010.CA1")
@pytest.mark.parametrize("tabla", TABLAS)
def test_columnas_como_en_07(conexion_migrada, tabla: str) -> None:
    filas = conexion_migrada.execute(
        "SELECT a.attname, format_type(a.atttypid, a.atttypmod), NOT a.attnotnull FROM pg_attribute a "
        "WHERE a.attrelid = to_regclass(%s) AND a.attnum > 0 AND NOT a.attisdropped", (f"abasto.{tabla}",)).fetchall()
    assert {c: (_tipo_de_07(t), n) for c, t, n in filas} == columnas_de_07(RUTA_07, tabla)

def _tipo_de_07(tipo: str) -> str:
    """El tipo como lo escribe 07: sin el esquema de los dominios y `timestamptz` en lugar del nombre largo."""
    return tipo.removeprefix("abasto.").replace("timestamp with time zone", "timestamptz")

@pytest.mark.criterio("RF-BD-010.CA2")
@pytest.mark.parametrize("via", ["desactivar_con_la_api", "borrar_con_migraciones"])
def test_ultimo_administrador_no_se_desactiva(base_desechable, semilla_ab, via: str) -> None:
    s = semilla_ab
    with pytest.raises(psycopg.errors.RaiseException) as error:
        if via == "desactivar_con_la_api":
            with en_contexto_url(base_desechable.api, empresa_id=s.empresa_a, usuario_id=s.admin_a, rol="administrador") as con:
                con.execute("UPDATE abasto.membresia SET estado = 'desactivada', desactivada_en = now() WHERE id = %s", (s.membresia_admin_a,))
        else:
            with psycopg.connect(base_desechable.migraciones) as con:
                con.execute("DELETE FROM abasto.membresia WHERE id = %s", (s.membresia_admin_a,))
    assert error.value.diag.message_primary == "ULTIMO_ADMINISTRADOR"
    with psycopg.connect(base_desechable.migraciones) as con:
        assert con.execute("SELECT estado FROM abasto.membresia WHERE id = %s", (s.membresia_admin_a,)).fetchone() == ("activa",)

@pytest.mark.criterio("RF-BD-010.CA2")
def test_dos_administradores_se_desactivan_a_la_vez_en_la_base(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    otro_usuario, otra_membresia = agregar_administrador(base_desechable.migraciones, s.empresa_a, correo_sintetico(7))
    barrera, errores = threading.Barrier(2), []
    def desactivar(actor: UUID, membresia: UUID) -> None:
        try:
            with en_contexto_url(base_desechable.api, empresa_id=s.empresa_a, usuario_id=actor, rol="administrador") as con:
                con.execute("UPDATE abasto.membresia SET estado = 'desactivada' WHERE id = %s", (membresia,))
                barrera.wait(timeout=10)  # las dos confirman a la vez
        except psycopg.Error as e:
            errores.append(e)
    hilos = [threading.Thread(target=desactivar, args=(s.admin_a, otra_membresia)),
             threading.Thread(target=desactivar, args=(otro_usuario, s.membresia_admin_a))]
    for h in hilos: h.start()
    for h in hilos: h.join(timeout=20)
    assert [e.diag.message_primary for e in errores] == ["ULTIMO_ADMINISTRADOR"]
    with psycopg.connect(base_desechable.migraciones) as con:
        assert con.execute("SELECT count(*) FROM abasto.membresia WHERE empresa_id = %s AND rol = 'administrador' "
                           "AND estado = 'activa'", (s.empresa_a,)).fetchone() == (1,)

@pytest.mark.criterio("RF-BD-010.CA3")
def test_dos_planes_vigentes_rechazados(base_desechable, semilla_ab) -> None:
    s = semilla_ab
    with pytest.raises(psycopg.errors.UniqueViolation) as error:
        with en_contexto_url(base_desechable.api, empresa_id=s.empresa_a, usuario_id=s.admin_a, rol="administrador") as con:
            con.execute("INSERT INTO abasto.plan_asignado (plan_id, desde) VALUES (%s, now())", (s.plan_gratis,))
    assert error.value.diag.constraint_name == "uq_plan_asignado_vigente"

@pytest.mark.criterio("RF-BD-010.CA7")
@pytest.mark.parametrize("limites", ['{"limite_bodegas": 2}', '{"limite_usuarios": -1}', '{"ia_tope_mensual_usd": "5"}',
                                     '{"limite_sucursales": 1.5}', '[3]'])
def test_limites_propios_invalidos(base_desechable, semilla_ab, limites: str) -> None:
    with pytest.raises(psycopg.errors.CheckViolation) as error:
        with psycopg.connect(base_desechable.migraciones) as con:
            con.execute("UPDATE abasto.plan_asignado SET limites_propios = %s::jsonb WHERE empresa_id = %s",
                        (limites, semilla_ab.empresa_a))
    assert error.value.diag.constraint_name == "ck_plan_asignado_limites_validos"

@pytest.mark.criterio("RNF-PLAT-002.CA3")
@pytest.mark.parametrize("caso", CASOS_SIN_CARRERA, ids=lambda c: c.nombre)
def test_unicidad_sin_carreras(base_desechable, semilla_ab, empresa_vacia, caso: CasoSinCarrera) -> None:
    empresa, usuario = empresa_vacia
    valores = {"empresa": empresa, "usuario": usuario, "super_admin": semilla_ab.super_admin}
    primera = psycopg.connect(base_desechable.migraciones)
    primera.execute(caso.primera, valores)                      # queda sin confirmar
    pid: queue.Queue[int] = queue.Queue()
    errores: list[psycopg.Error] = []
    def segunda() -> None:
        try:
            with psycopg.connect(base_desechable.migraciones) as con:
                pid.put(con.info.backend_pid)
                con.execute(caso.segunda, valores)
        except psycopg.Error as e:
            errores.append(e)
    hilo = threading.Thread(target=segunda)
    hilo.start()
    esperar_bloqueo(base_desechable.admin, pid.get(timeout=10))  # la segunda espera a la primera
    primera.commit()
    primera.close()
    hilo.join(timeout=10)
    assert [(type(e), e.diag.constraint_name) for e in errores] == [(psycopg.errors.UniqueViolation, caso.restriccion)]
```

`CasoSinCarrera` es `@dataclass(frozen=True)` con `nombre`, `primera`, `segunda` y `restriccion`. Los cuatro casos (las sentencias van completas en el archivo de pruebas):

| `nombre` | Primera y segunda inserción (como `abasto_migraciones`, en la empresa vacía) | `restriccion` |
|---|---|---|
| `bodega_central` | `sucursal` con `rol = 'bodega_central'`: códigos `BC1` y `BC2`, nombres "Bodega central 1" y "Bodega central 2" | `uq_sucursal_bodega_central` |
| `solicitud_plan_pago` | `solicitud_plan_pago` `solicitada`, origen `desde_abasto`, contacto "Usuario 0009" / `correo_sintetico(9)`, las dos iguales | `uq_solicitud_plan_pago_abierta` |
| `acceso_soporte` | `acceso_soporte` `solicitado`, alcance `lectura`, motivo "Revisar la carga de ventas", `duracion_horas = 4`, `solicitado_por = %(super_admin)s`, `solicitud_vence_en = now() + interval '48 hours'` | `uq_acceso_soporte_abierto` |
| `cambio_correo` | `cambio_correo` `pendiente` del usuario de la empresa vacía, `correo_nuevo` `correo_sintetico(301)` y `(302)`, motivo "Verificado por videollamada", hashes `repeat('a', 64)` y `repeat('b', 64)`, `creado_por = %(super_admin)s` | `uq_cambio_correo_pendiente` |

Las demás pruebas de este archivo:

| Prueba | Qué hace | Qué afirma | Criterios |
|---|---|---|---|
| `test_indices_y_unicidades` (`esquema_vigente`) | Lee `pg_indexes` de las 10 tablas | Los nombres son exactamente `INDICES` (abajo); `pg_get_indexdef` de `uq_alerta_plataforma_abierta` contiene `NULLS NOT DISTINCT` y `WHERE (estado = 'abierta'::text)`; el de `uq_sucursal_codigo`, `lower(codigo)` y `WHERE (eliminado_en IS NULL)` | RF-BD-010.CA1 |
| `test_disparadores_de_las_tablas` (`esquema_vigente`) | Lee `pg_trigger` (sin `tgisinternal`) de las 10 tablas | Exactamente `DISPARADORES` (abajo); `membresia_exigir_administrador` con `tgdeferrable` y `tginitdeferred` | RF-BD-010.CA1, CA2 |
| `test_enumeraciones_como_los_check` (`esquema_vigente`) | Para cada par (tabla.columna, enumeración) de `enumeraciones.py`, extrae los literales `'…'` de `pg_get_constraintdef` del CHECK de esa columna | El conjunto es igual a los valores de la enumeración (14 pares) | RF-BD-010.CA1 |
| `test_transiciones_validadas_en_las_tablas_nuevas` | En el contexto del Administrador de A, `UPDATE abasto.invitacion SET estado = 'pendiente'` tras pasarla a `revocada`; aparte, `INSERT` de una invitación con `estado = 'aceptada'` | Las dos: `RaiseException` cuyo mensaje empieza con `TRANSICION_NO_PERMITIDA` | RF-BD-010.CA1 |
| `test_cambio_de_administrador_en_una_transaccion` | En una sola transacción del Administrador de A, `UPDATE` de la membresía de `encargado_a2` a `rol = 'administrador'` (borrando antes su `membresia_sucursal`) y desactivación de `membresia_admin_a` | Confirma sin error; queda 1 Administrador activo (el diferido mira el estado final) | RF-BD-010.CA2 |
| `test_empresa_por_eliminar_puede_quedar_sin_administrador` | Con `abasto_migraciones`, A pasa a `por_eliminar` (`estado_antes_de_eliminar = 'activa'`, `eliminacion_programada_en = now() + interval '30 days'`); luego se desactiva `membresia_admin_a` en su contexto | Confirma sin error; 0 Administradores activos | RF-BD-010.CA2 |
| `test_cambio_de_plan_cierra_el_vigente` | En el contexto del Administrador de A: `UPDATE abasto.plan_asignado SET hasta = now() WHERE hasta IS NULL` e `INSERT` del nuevo con `limites_propios = '{"limite_sucursales": 3}'` en la misma transacción | 2 filas de A, 1 con `hasta IS NULL` y `limites_propios = {"limite_sucursales": 3}` | RF-BD-010.CA3 |
| `test_segunda_solicitud_abierta_rechazada` | `INSERT` de otra `solicitud_plan_pago` `solicitada` en A; después, `solicitud_a` pasa a `descartada` (`motivo_descarte = 'prefiere_gratis'`, `descartada_en = now()`) y se repite el `INSERT` | `UniqueViolation` con `uq_solicitud_plan_pago_abierta`; la segunda vez, 1 fila nueva | RF-BD-010.CA4 |
| `test_segundo_acceso_abierto_rechazado` | En plataforma, `INSERT` de otro `acceso_soporte` `solicitado` en B (B ya tiene `acceso_b`) | `UniqueViolation` con `uq_acceso_soporte_abierto` | RF-BD-010.CA4 |
| `test_segunda_bodega_central_rechazada` | En A: `INSERT` de `BC1` con `rol = 'bodega_central'`, luego `BC2` igual; después `UPDATE ... SET eliminado_en = now()` sobre `BC1` y otra vez `BC2` | `UniqueViolation` con `uq_sucursal_bodega_central`; la tercera, aceptada | RF-BD-010.CA5 |
| `test_codigo_y_nombre_repetidos_sin_mayusculas` | En A: `INSERT` de una sucursal con código `a1`; otra con nombre "CASA MATRIZ" | `UniqueViolation` con `uq_sucursal_codigo` y con `uq_sucursal_nombre` | RF-BD-010.CA1 |
| `test_invitacion_pendiente_duplicada` | En A, `INSERT` de una invitación `pendiente` para `correo_sintetico(101)` (ya invitada) | `UniqueViolation` con `uq_invitacion_correo_pendiente` | RF-BD-010.CA6 |
| `test_invitacion_de_encargado_sin_sucursal` | En A, invitación `encargado_sucursal` con `sucursal_ids = '{}'` | `CheckViolation` con `ck_invitacion_encargado_con_sucursal` | RF-BD-010.CA6 |
| `test_invitacion_con_sucursal_ajena` | En A, invitación `encargado_sucursal` con `sucursal_ids = ARRAY[sucursal_b1]` | `ForeignKeyViolation` con `fk_invitacion_sucursal_ids_sucursal` | RF-BD-010.CA6 |
| `test_limites_propios_validos` | `UPDATE` de A con `{"limite_sucursales": 3, "ia_tope_mensual_usd": 5.5}` | Aceptado | RF-BD-010.CA7 |
| `test_restricciones_de_empresa[...]` (4 casos) | `UPDATE` de A con `abasto_migraciones`: `por_eliminar` sin `eliminacion_programada_en`; `por_eliminar` sin `estado_antes_de_eliminar`; `suspendida` sin `motivo_suspension`; `suspendida` con `motivo_suspension = 'otro'` sin `motivo_suspension_texto` | `CheckViolation` en cada uno | RF-BD-010.CA8 |
| `test_membresia_sucursal_solo_de_encargado` | En A, `INSERT` en `membresia_sucursal` con `membresia_admin_a` y `sucursal_a1` | `CheckViolation` con `ck_membresia_sucursal_rol_encargado` | RF-BD-010.CA1 |
| `test_correo_nuevo_no_repite_un_usuario` | En plataforma, `cambio_correo` de `encargado_a1` con `correo_nuevo = correo_sintetico(4)` (de `admin_b`) | `UniqueViolation` con `uq_cambio_correo_correo_nuevo_libre` | RF-BD-010.CA1 |
| `test_fks_compuestas_con_empresa` (`esquema_vigente`) | `fks_sin_empresa(conexion_migrada)` y las FK de `pg_constraint` entre las 7 tablas [T] | `[]`; y exactamente `FKS_COMPUESTAS` (abajo), cada una de 2 columnas que empiezan con `empresa_id` | RF-BD-008.CA1 |
| `test_referencia_a_otra_empresa_da_23503[...]` (2 casos) | En A: `membresia_sucursal` con `membresia_encargado_a1` y `sucursal_b1`; `plan_asignado` cerrado (`hasta = now()`) con `solicitud_plan_pago_id = solicitud_b` | `ForeignKeyViolation` (`sqlstate == "23503"`) | RF-BD-008.CA2 |
| `test_error_de_referencia_no_revela_la_otra_empresa` | Pasa el error del primer caso por `traducir_error_bd` | `codigo == CodigoError.REFERENCIA_INVALIDA`, estado 422, y ni el mensaje ni `detalle` contienen `str(sucursal_b1)` ni `str(empresa_b)` | RF-BD-008.CA2 |
| `test_fk_compuesta_anulable_es_match_simple` (`esquema_vigente`) | Lee `confmatchtype` de `fk_membresia_empresa_id_invitacion_id_invitacion`, `fk_invitacion_empresa_id_membresia_id_membresia` y `fk_plan_asignado_empresa_id_solicitud_plan_pago_id_solicitud_plan_pago`; además, la semilla tiene membresías con `invitacion_id` nulo | Las tres `'s'` | RF-BD-008.CA3 |
| `test_fks_a_usuario_y_plan_son_simples` (`esquema_vigente`) | Las FK de las 10 tablas hacia `abasto.usuario` y `abasto.plan` | Todas de 1 columna y sin `empresa_id` | RF-BD-008.CA4 |

```python
INDICES = {
    "sucursal": {"pk_sucursal", "uq_sucursal_empresa_id_id", "uq_sucursal_codigo", "uq_sucursal_nombre",
                 "uq_sucursal_bodega_central", "ix_sucursal_empresa_id_activa"},
    "membresia": {"pk_membresia", "uq_membresia_empresa_id_id", "uq_membresia_empresa_id_usuario_id", "ix_membresia_usuario_id",
                  "ix_membresia_empresa_id_rol_estado"},
    "membresia_sucursal": {"pk_membresia_sucursal", "ix_membresia_sucursal_empresa_id_sucursal_id"},
    "invitacion": {"pk_invitacion", "uq_invitacion_empresa_id_id", "uq_invitacion_token_hash", "uq_invitacion_correo_pendiente"},
    "plan_asignado": {"pk_plan_asignado", "uq_plan_asignado_empresa_id_id", "uq_plan_asignado_vigente"},
    "preferencia_aviso": {"pk_preferencia_aviso", "uq_preferencia_aviso_usuario_id_evento"},
    "solicitud_plan_pago": {"pk_solicitud_plan_pago", "uq_solicitud_plan_pago_empresa_id_id", "uq_solicitud_plan_pago_abierta",
                            "ix_solicitud_plan_pago_estado_creado_en"},
    "acceso_soporte": {"pk_acceso_soporte", "uq_acceso_soporte_empresa_id_id", "uq_acceso_soporte_abierto",
                       "ix_acceso_soporte_estado_vence_en"},
    "alerta_plataforma": {"pk_alerta_plataforma", "uq_alerta_plataforma_abierta", "ix_alerta_plataforma_empresa_id_abierta_en"},
    "cambio_correo": {"pk_cambio_correo", "uq_cambio_correo_pendiente"},
}
DISPARADORES = {
    "sucursal": {"sucursal_marcar_actualizacion"},
    "membresia": {"membresia_marcar_actualizacion", "membresia_validar_transicion", "membresia_exigir_administrador"},
    "membresia_sucursal": {"membresia_sucursal_validar_encargado"},
    "invitacion": {"invitacion_marcar_actualizacion", "invitacion_validar_transicion", "invitacion_validar_sucursales"},
    "plan_asignado": {"plan_asignado_marcar_actualizacion"},
    "preferencia_aviso": {"preferencia_aviso_marcar_actualizacion"},
    "solicitud_plan_pago": {"solicitud_plan_pago_marcar_actualizacion", "solicitud_plan_pago_validar_transicion"},
    "acceso_soporte": {"acceso_soporte_marcar_actualizacion", "acceso_soporte_validar_transicion",
                       "acceso_soporte_validar_autorizacion"},
    "alerta_plataforma": {"alerta_plataforma_validar_transicion"},
    "cambio_correo": {"cambio_correo_validar_transicion", "cambio_correo_correo_nuevo_libre"},
}
FKS_COMPUESTAS = {
    "fk_membresia_empresa_id_invitacion_id_invitacion", "fk_membresia_sucursal_empresa_id_membresia_id_membresia",
    "fk_membresia_sucursal_empresa_id_sucursal_id_sucursal", "fk_invitacion_empresa_id_membresia_id_membresia",
    "fk_plan_asignado_empresa_id_solicitud_plan_pago_id_solicitud_plan_pago",
}
```

`apps/api/pruebas/bd/test_politicas_equipo_plan_soporte.py` (todas con `@pytest.mark.bd`):

```python
TABLAS_T = ("sucursal", "membresia", "membresia_sucursal", "invitacion", "plan_asignado", "solicitud_plan_pago", "acceso_soporte")
FILAS_DE_A = {"sucursal": 2, "membresia": 3, "membresia_sucursal": 2, "invitacion": 1, "plan_asignado": 1,
              "solicitud_plan_pago": 1, "acceso_soporte": 1}

@pytest.mark.criterio("RF-BD-005.CA1", "RF-SEG-001.CA3", "RF-SEG-001.CA4")
@pytest.mark.parametrize("tabla", TABLAS_T)
def test_politicas_del_patron_como_en_07(conexion_desechable, tabla: str) -> None:
    patron, referencia = patron_rls_07(RUTA_07), f"ref_{tabla}"
    sufijos = ["empresa", "soporte", "soporte_borra"] + (["sucursal"] if tabla == "membresia_sucursal" else [])
    conexion_desechable.execute(f"CREATE TABLE abasto.{referencia} (LIKE abasto.{tabla})")
    for sufijo in sufijos:
        conexion_desechable.execute(con_tabla(patron[sufijo], "t", referencia))
        assert politica_de(conexion_desechable, tabla, f"{tabla}_{sufijo}") == politica_de(conexion_desechable, referencia, f"t_{sufijo}")
    especiales = {n for n, (t, _) in politicas_especiales_07(RUTA_07).items() if t == tabla}
    nombres = {n for (n,) in conexion_desechable.execute(
        "SELECT policyname FROM pg_policies WHERE schemaname = 'abasto' AND tablename = %s", (tabla,)).fetchall()}
    assert nombres == {f"{tabla}_{s}" for s in sufijos} | especiales

@pytest.mark.criterio("RF-BD-006.CA1", "RF-BD-006.CA3", "RF-BD-006.CA4", "RF-BD-006.CA5", "RF-BD-006.CA8")
@pytest.mark.parametrize("nombre", sorted(politicas_especiales_07(RUTA_07)))
def test_politicas_especiales_como_en_07(conexion_desechable, nombre: str) -> None:
    tabla, sentencia = politicas_especiales_07(RUTA_07)[nombre]
    referencia = f"ref_{tabla}"
    conexion_desechable.execute(f"CREATE TABLE abasto.{referencia} (LIKE abasto.{tabla})")
    conexion_desechable.execute(con_tabla(sentencia, tabla, referencia))
    assert politica_de(conexion_desechable, tabla, nombre) == politica_de(conexion_desechable, referencia, nombre)

@pytest.mark.criterio("RF-BD-005.CA2")
@pytest.mark.parametrize("tabla", TABLAS_T)
def test_empresa_a_no_ve_filas_de_b(base_desechable, semilla_ab, tabla: str) -> None:
    s = semilla_ab
    with en_contexto_url(base_desechable.api, empresa_id=s.empresa_a, usuario_id=s.admin_a, rol="administrador") as con:
        assert con.execute(f"SELECT count(*) FILTER (WHERE empresa_id = %s), count(*) FROM abasto.{tabla}",
                           (s.empresa_b,)).fetchone() == (0, FILAS_DE_A[tabla])

@pytest.mark.criterio("RF-BD-005.CA6")
@pytest.mark.parametrize("sentencia", ["UPDATE abasto.acceso_soporte SET vence_en = now() - interval '1 minute' WHERE id = %s",
                                       "UPDATE abasto.acceso_soporte SET estado = 'revocado', terminado_en = now() WHERE id = %s"],
                         ids=["vencido", "revocado"])
def test_soporte_que_termina_a_mitad_de_la_transaccion(base_desechable, semilla_ab, sentencia: str) -> None:
    s = semilla_ab
    with en_contexto_url(base_desechable.api, empresa_id=s.empresa_a, usuario_id=s.super_admin, rol="soporte_lectura",
                     acceso_soporte_id=s.acceso_a, actor_tipo="super_admin") as con:
        assert con.execute("SELECT count(*) FROM abasto.sucursal").fetchone() == (2,)
        with psycopg.connect(base_desechable.migraciones) as otra:
            otra.execute(sentencia, (s.acceso_a,))
        assert con.execute("SELECT count(*) FROM abasto.sucursal").fetchone() == (0,)

@pytest.mark.criterio("RF-BD-006.CA7")
def test_plataforma_no_ve_tablas_comerciales(base_desechable, semilla_ab) -> None:
    with en_contexto_url(base_desechable.api, empresa_id=None, usuario_id=semilla_ab.super_admin, rol="plataforma",
                     es_plataforma=True, actor_tipo="super_admin") as con:
        cuenta = {t: con.execute(f"SELECT count(*) FROM abasto.{t}").fetchone()[0] for t in TABLAS_T}
    assert cuenta == {"sucursal": 0, "membresia": 5, "membresia_sucursal": 0, "invitacion": 0, "plan_asignado": 2,
                      "solicitud_plan_pago": 2, "acceso_soporte": 2}
```

Las demás pruebas de este archivo:

| Prueba | Qué hace | Qué afirma | Criterios |
|---|---|---|---|
| `test_rls_forzada_en_las_tablas_nuevas` (`esquema_vigente`) | `relrowsecurity` y `relforcerowsecurity` de las 10 tablas y de `empresa`; `tablas_sin_rls_forzada(conexion_migrada)` | Todas `(True, True)`; `[]` | RF-SEG-001.CA1, RF-BD-005.CA1 |
| `test_empresa_id_bien_definida` (`esquema_vigente`) | `empresa_id_mal_definida(conexion_migrada)` y, de las 7 tablas [T], `attnotnull` y `pg_get_expr` del valor por defecto de `empresa_id` | `[]`; las 7 `NOT NULL` con `app.empresa_actual()`; `alerta_plataforma.empresa_id` admite nulos con el mismo valor por defecto | RF-SEG-001.CA2 |
| `test_sin_politicas_que_no_dependen_del_contexto` (`esquema_vigente`) | `qual` y `with_check` de las políticas de las 10 tablas | Ninguna es `true` ni deja de nombrar una función `app.*` | RF-SEG-001.CA6 |
| `test_indice_empresa_primero_y_funciones_en_select` (`esquema_vigente`) | Para las 7 tablas [T] y `alerta_plataforma`, el primer atributo de algún índice; el `qual` de cada `<t>_empresa`, `<t>_soporte` y `<t>_soporte_borra` | Siempre hay uno con `empresa_id` primero; cada llamada a `app.empresa_actual()`, `app.soporte_vigente()` y `app.puede_escribir()` aparece como `( SELECT app.…` | RF-BD-005.CA7, RF-SEG-001.CA7 |
| `test_vistas_con_security_invoker` (`esquema_vigente`) | `vistas_indebidas(conexion_migrada)` | `[]` | RF-BD-005.CA8 |
| `test_insertar_o_mover_a_otra_empresa_da_42501[...]` (2 casos) | En A: `INSERT INTO abasto.sucursal (empresa_id, codigo, nombre) VALUES (empresa_b, 'X1', 'Sucursal X')`; `UPDATE abasto.sucursal SET empresa_id = empresa_b WHERE id = sucursal_a1` | `InsufficientPrivilege`, `sqlstate == "42501"` | RF-BD-005.CA3 |
| `test_encargado_ve_solo_su_sucursal` | Contexto de `encargado_a1` (`encargado_sucursal`, `sucursal_ids = [sucursal_a1]`): `SELECT sucursal_id FROM abasto.membresia_sucursal`; `SELECT count(*) FROM abasto.sucursal`; aparte, `INSERT` en `membresia_sucursal` de `membresia_encargado_a1` con `sucursal_a2`; aparte, con `sucursal_ids = []` | `[(sucursal_a1,)]`; 2 (la API filtra `sucursal`, §3.3.5); la inserción, `42501`; con la lista vacía, 0 filas de `membresia_sucursal` | RF-BD-005.CA4, RF-SEG-001.CA4 |
| `test_soporte_lectura_no_escribe` | Contexto `soporte_lectura` con `acceso_a`, una transacción por sentencia: `SELECT count(*) FROM abasto.sucursal`; `INSERT` de una sucursal; `UPDATE abasto.sucursal SET nombre = 'Otra'`; `DELETE FROM abasto.membresia_sucursal` | 2; `42501`; `42501`; `rowcount == 0` | RF-BD-005.CA5 |
| `test_soporte_escritura_exige_alcance` | Contexto `soporte_escritura` con `acceso_a` (alcance `lectura`) | `SELECT count(*) FROM abasto.sucursal` da 0 (decisión 3b) | RF-BD-005.CA5 |
| `test_sin_contexto_cero_filas_e_insercion_fallida[...]` (7 casos) | Como `abasto_api`, sin `app.fijar_contexto`: `SELECT count(*)` de la tabla y la inserción mínima de `INSERCION_MINIMA[tabla]` | 0 filas; la inserción falla con `sqlstate` en `{"42501", "23502", "23514"}` (RLS, `empresa_id` nulo o el disparador de `membresia_sucursal`, que no ve la membresía) | RF-SEG-001.CA5 |
| `test_referencia_escrita_solo_en_plataforma` | En plataforma: `INSERT` de una versión de `plan` (`gratis`, "Gratis", 1, 2, 5000, 2.00, `vigente_desde = now() + interval '1 day'`, funciones de Gratis), de una fila de `configuracion_plataforma` (`api_pagina_defecto`, `50`, `now() + interval '1 day'`, "Prueba") y de un `feriado` (`2027-12-30`, "Feriado de prueba", `nacional`) y su `UPDATE`; en el contexto del Administrador de A, la misma inserción de `plan`; como `abasto_api`, `INSERT` en `transicion_permitida` y `UPDATE abasto.plan SET nombre = 'x'` | Las de plataforma, aceptadas; las demás, `42501` | RF-BD-006.CA1 |
| `test_empresa_visible_y_sin_delete` | Contexto de A: `SELECT id FROM abasto.empresa`; plataforma: `SELECT count(*)`; `DELETE FROM abasto.empresa` en A | `[(empresa_a,)]`; 2; `InsufficientPrivilege` | RF-BD-006.CA2 |
| `test_plataforma_lee_y_escribe_plan_y_solicitudes` | Plataforma: `UPDATE abasto.solicitud_plan_pago SET estado = 'llamada_agendada', agendada_en = now() WHERE id = solicitud_b`; `UPDATE abasto.plan_asignado SET hasta = now()` de B e `INSERT` del nuevo de B en la misma transacción | Aceptadas; B queda con 2 `plan_asignado` y 1 vigente | RF-BD-006.CA3 |
| `test_plataforma_solicita_y_revoca_acceso` | Plataforma: `UPDATE` de `acceso_a` a `revocado`; `INSERT` en A de uno `solicitado` con `solicitado_por = super_admin`; aparte, `INSERT` en A con `solicitado_por = admin_a`; aparte, `INSERT` en A con `estado = 'autorizado'`; aparte, `UPDATE` de `acceso_b` a `rechazado` | Las dos primeras, aceptadas; las tres siguientes, `42501` | RF-BD-006.CA3 |
| `test_autorizar_soporte_solo_administrador[...]` (3 casos) | Tras dejar `acceso_a` en `revocado` y crear en plataforma uno `solicitado` en A, se intenta pasarlo a `autorizado` (`autorizado_en = now()`, `vence_en = now() + interval '1 hour'`): en el contexto de `encargado_a1` con `autorizado_por = encargado_a1`; en contexto `sistema` de A con `autorizado_por = admin_a`; en el contexto de `admin_a` con `autorizado_por = encargado_a1` | `InsufficientPrivilege` con mensaje `AUTORIZACION_SOPORTE_NO_PERMITIDA` y la fila sigue `solicitado`; en la variante del Encargado, la prueba repite después el `UPDATE` en el contexto de `admin_a` con `autorizado_por = admin_a` y se acepta | RF-BD-006.CA3 |
| `test_alerta_plataforma_por_contexto` | Como `abasto_worker` en contexto `sistema` de A: `INSERT` de `sin_carga` (`detalle = '{"dias_habiles": 5}'`) sin `empresa_id`, `UPDATE ... SET ocurrencias = ocurrencias + 1`; en contexto `sistema` de B, `SELECT count(*)`; en el contexto del Administrador de A, `INSERT` de `limite_alcanzado` y `SELECT count(*)`; en plataforma, `SELECT count(*)` y `UPDATE` de la de A a `atendida` (`atendida_por = super_admin`, `atendida_en = now()`) | La alerta de A queda con `empresa_id = empresa_a` y `ocurrencias = 2`; B ve 0; el Administrador inserta y ve 0; plataforma ve 2 y la atiende | RF-BD-006.CA4 |
| `test_usuario_visible_por_membresia` | Contexto del Administrador de A: `SELECT correo FROM abasto.usuario ORDER BY correo`; `UPDATE ... SET ultimo_acceso_en = now()` de `admin_a` y de `encargado_a1`; `UPDATE ... SET nombre = 'x'` de `admin_a`; contexto `usuario` sin empresa de `admin_b`; plataforma | `["usuario0001@abasto.test", "usuario0002@abasto.test", "usuario0003@abasto.test"]`; `rowcount` 1 y 0; `InsufficientPrivilege`; `["usuario0004@abasto.test"]`; 6 filas | RF-BD-006.CA5 |
| `test_preferencias_solo_propias` | Contexto del Administrador de A: `INSERT INTO abasto.preferencia_aviso (usuario_id, evento, por_correo) VALUES (admin_a, 'invitacion.aceptada', false)` y la misma con `encargado_a1`; contexto de `encargado_a1`, `SELECT count(*)` | La primera, aceptada; la segunda, `42501`; el Encargado ve 0 | RF-BD-006.CA8 |
| `test_tablas_sin_empresa_listadas` | Lee `infra/sql/tablas_plataforma.txt` y `tablas_sin_empresa_no_listadas(conexion_migrada, …)` | Contiene `preferencia_aviso` y `cambio_correo`, cada una con justificación; `[]` | RF-BD-006.CA8 |
| `test_cambio_correo_visible_para_administradores` | En plataforma, `cambio_correo` `pendiente` de `encargado_a1`; contexto del Administrador de A y de B y de `encargado_a1`: `SELECT count(*) FROM abasto.cambio_correo` | 1, 0 y 0 | RF-BD-010.CA1 |

`INSERCION_MINIMA` (con `%(...)s` de la semilla):

| Tabla | Sentencia |
|---|---|
| `sucursal` | `INSERT INTO abasto.sucursal (codigo, nombre) VALUES ('X1', 'Sucursal X')` |
| `membresia` | `INSERT INTO abasto.membresia (usuario_id, rol) VALUES (%(super_admin)s, 'comprador')` |
| `membresia_sucursal` | `INSERT INTO abasto.membresia_sucursal (membresia_id, sucursal_id) VALUES (%(membresia_encargado_a1)s, %(sucursal_a1)s)` |
| `invitacion` | `INSERT INTO abasto.invitacion (correo, rol, vence_en, token_hash) VALUES ('usuario0200@abasto.test', 'comprador', now() + interval '7 days', md5('x'))` |
| `plan_asignado` | `INSERT INTO abasto.plan_asignado (plan_id, desde) VALUES (%(plan_gratis)s, now())` |
| `solicitud_plan_pago` | `INSERT INTO abasto.solicitud_plan_pago (estado, origen, contacto_nombre, contacto_correo) VALUES ('solicitada', 'desde_abasto', 'Usuario 0201', 'usuario0201@abasto.test')` |
| `acceso_soporte` | `INSERT INTO abasto.acceso_soporte (estado, alcance, motivo, duracion_horas) VALUES ('solicitado', 'lectura', 'Revisar la carga de ventas', 4)` |

En `apps/api/pruebas/aislamiento/test_estructura.py`:

```python
@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA1", "RF-BD-006.CA4")
def test_politicas_de_empresa_faltantes_detecta_especial(conexion_desechable) -> None:
    conexion_desechable.execute("DROP POLICY alerta_plataforma_cambia ON abasto.alerta_plataforma")
    assert pares(politicas_de_empresa_faltantes(conexion_desechable)) == [
        ("politica_faltante", "abasto.alerta_plataforma.alerta_plataforma_cambia")]
```

En `apps/api/pruebas/unitarias/test_errores.py`:

```python
@pytest.mark.criterio("RF-BD-010.CA2")
def test_ultimo_administrador() -> None:
    error = traducir_error_bd(errors.RaiseException("ULTIMO_ADMINISTRADOR"))
    assert (error.codigo, error.estado) == (CodigoError.ULTIMO_ADMINISTRADOR, 409)
```

(con los nombres de atributos de `ErrorAbasto` que ya usan las pruebas vecinas de ese archivo). En `apps/api/pruebas/datos_referencia/test_tablas_referencia.py`, `test_rls_forzada_y_lectura_global` pasa a esperar, además de `<t>_lectura_global`: en `plan` y `configuracion_plataforma`, `(<t>_plataforma_inserta, INSERT, {abasto_api})`; en `feriado`, también `(feriado_plataforma_cambia, UPDATE, {abasto_api})`; `transicion_permitida` no cambia. `test_modelos_declaran_su_modulo` suma las 10 tablas nuevas con `{"modulo": "plataforma"}` (además de `empresa` y `usuario`, de la Tarea 2).

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/bd/test_tablas_equipo_plan_soporte.py apps/api/pruebas/bd/test_politicas_equipo_plan_soporte.py -v`
Expected: un error de colección `ImportError: cannot import name 'sembrar_dos_empresas' from 'utiles_contexto'` (el archivo ya existe desde la Tarea 2; con las funciones escritas y sin los modelos, `ModuleNotFoundError: No module named 'abasto_api.modelos.equipo'`).

- [ ] **Step 3: Escribir los modelos y las enumeraciones**

`bloques.py`, `enumeraciones.py`, `equipo.py` y `planes_y_soporte.py` según Interfaces, con exactamente las columnas de 07 §3.4.1. Cada modelo [T] declara en `__table_args__` su `UniqueConstraint("empresa_id", "id")` (salvo `MembresiaSucursal`, cuya PK es `(membresia_id, sucursal_id)`), sus `ForeignKeyConstraint` compuestas hacia `abasto.<padre>.empresa_id` y `abasto.<padre>.id` (con `use_alter=True` en `fk_membresia_empresa_id_invitacion_id_invitacion`, por el ciclo con `invitacion`), sus CHECK armados con las enumeraciones (`f"rol IN ({', '.join(repr(v.value) for v in RolMembresia)})"`), sus índices con los nombres de `INDICES` (los parciales con `postgresql_where=text(...)`, `uq_alerta_plataforma_abierta` con `postgresql_nulls_not_distinct=True`, los de `lower(...)` como expresiones; Alembic no compara los funcionales y no marca diferencias) y al final `{"info": {"modulo": "plataforma"}}`. `jsonb` solo en `plan_asignado.limites_propios`, `alerta_plataforma.detalle` y `cambio_correo.confirmaciones`. `modelos/__init__.py` importa los dos módulos nuevos y exporta las 10 clases.

- [ ] **Step 4: Escribir la revisión**

Todo con `op.execute` y SQL escrito a mano (RF-BD-027.CA3 y CA7), en este orden:

1. Las funciones auxiliares, con `REVOKE EXECUTE ... FROM PUBLIC`:

```sql
CREATE FUNCTION app.limites_validos(p jsonb) RETURNS boolean
  LANGUAGE sql IMMUTABLE SET search_path = '' AS $$
  SELECT jsonb_typeof(p) = 'object' AND NOT EXISTS (
    SELECT 1 FROM jsonb_each(p) AS e(clave, valor)
    WHERE e.clave NOT IN ('limite_sucursales', 'limite_usuarios', 'limite_productos', 'ia_tope_mensual_usd')
       OR jsonb_typeof(e.valor) <> 'number'
       OR (e.valor)::numeric < 0
       OR (e.clave <> 'ia_tope_mensual_usd' AND (e.valor)::numeric <> trunc((e.valor)::numeric)))
$$;
GRANT EXECUTE ON FUNCTION app.limites_validos(jsonb) TO abasto_api, abasto_worker;
```

2. Las 10 tablas, en este orden: `sucursal`, `membresia` (sin la FK a `invitacion`), `membresia_sucursal`, `invitacion`, `ALTER TABLE abasto.membresia ADD CONSTRAINT fk_membresia_empresa_id_invitacion_id_invitacion ...`, `solicitud_plan_pago`, `plan_asignado`, `preferencia_aviso`, `acceso_soporte`, `alerta_plataforma` y `cambio_correo`. Cada una con `id uuid NOT NULL DEFAULT gen_random_uuid()` como PK (salvo `membresia_sucursal`), los bloques de su título y estas restricciones con nombre (el resto de las reglas de 07 §3.4.1 también como `ck_<tabla>_<regla>`):
   - Toda tabla [T]: `empresa_id uuid NOT NULL DEFAULT app.empresa_actual()` con `fk_<t>_empresa_id_empresa`, y `uq_<t>_empresa_id_id UNIQUE (empresa_id, id)`. Las FK compuestas de `FKS_COMPUESTAS` son `FOREIGN KEY (empresa_id, <col>) REFERENCES abasto.<padre> (empresa_id, id)` con el `MATCH SIMPLE` por defecto (RF-BD-008.CA3). Las FK a `usuario` (`creado_por`, `invitada_por`, `aceptada_por`, `revocada_por`, `activado_por`, `descartada_por`, `solicitado_por`, `autorizado_por`, `terminado_por`, `atendida_por`, `usuario_id`) y a `plan` son simples (RF-BD-008.CA4).
   - `sucursal`: `ck_sucursal_rol_valido`, `ck_sucursal_prioridad_reparto_positiva` (`prioridad_reparto >= 1`), `ck_sucursal_region_codigo_valido` (`region_codigo ~ '^CL-[A-Z]{2,3}$'`); índices `uq_sucursal_codigo ON abasto.sucursal (empresa_id, lower(codigo)) WHERE eliminado_en IS NULL`, `uq_sucursal_nombre ... (empresa_id, lower(nombre)) WHERE eliminado_en IS NULL`, `uq_sucursal_bodega_central ... (empresa_id) WHERE rol = 'bodega_central' AND eliminado_en IS NULL` y `ix_sucursal_empresa_id_activa (empresa_id, activa)`.
   - `membresia`: `ck_membresia_rol_valido`, `ck_membresia_estado_valido`, `uq_membresia_empresa_id_usuario_id`, `ix_membresia_usuario_id`, `ix_membresia_empresa_id_rol_estado`.
   - `invitacion`: `ck_invitacion_rol_valido`, `ck_invitacion_estado_valido`, `ck_invitacion_encargado_con_sucursal` (`rol <> 'encargado_sucursal' OR cardinality(sucursal_ids) >= 1`), `uq_invitacion_token_hash`, `uq_invitacion_correo_pendiente ... (empresa_id, correo) WHERE estado = 'pendiente'`.
   - `plan_asignado`: `ck_plan_asignado_hasta_posterior` (`hasta > desde`), `ck_plan_asignado_limites_validos` (`app.limites_validos(limites_propios)`), `ck_plan_asignado_forma_cobro_valida`, `ck_plan_asignado_sin_cobro_en_linea` (`forma_cobro IS DISTINCT FROM 'en_linea'`), `uq_plan_asignado_vigente ... (empresa_id) WHERE hasta IS NULL`.
   - `solicitud_plan_pago`: enumeraciones de `estado`, `origen` y `motivo_descarte`; `ck_solicitud_plan_pago_sucursales_estimadas_positivas`, `ck_solicitud_plan_pago_notas_cliente_largo` (`char_length(notas_cliente) <= 1000`), `ck_solicitud_plan_pago_descarte_con_motivo` (`estado <> 'descartada' OR motivo_descarte IS NOT NULL`), `ck_solicitud_plan_pago_otro_con_texto` (`motivo_descarte IS DISTINCT FROM 'otro' OR motivo_descarte_texto IS NOT NULL`); `uq_solicitud_plan_pago_abierta ... (empresa_id) WHERE estado IN ('solicitada', 'llamada_agendada', 'integrando')`, `ix_solicitud_plan_pago_estado_creado_en (estado, creado_en)`.
   - `acceso_soporte`: enumeraciones de `estado` y `alcance`; `ck_acceso_soporte_motivo_largo` (`char_length(motivo) BETWEEN 10 AND 500`), `ck_acceso_soporte_duracion_positiva` (`duracion_horas >= 1`), `ck_acceso_soporte_vence_si_autorizado` (`autorizado_en IS NULL OR vence_en IS NOT NULL`); `uq_acceso_soporte_abierto ... (empresa_id) WHERE estado IN ('solicitado', 'autorizado')`, `ix_acceso_soporte_estado_vence_en (estado, vence_en)`.
   - `alerta_plataforma` (Ref, sin [T]): `empresa_id uuid NULL DEFAULT app.empresa_actual()` con `fk_alerta_plataforma_empresa_id_empresa`; enumeraciones de `tipo` (14 valores, decisión 3e) y `estado`; `ck_alerta_plataforma_ocurrencias_positivas`; `uq_alerta_plataforma_abierta ON abasto.alerta_plataforma (empresa_id, tipo) NULLS NOT DISTINCT WHERE estado = 'abierta'` e `ix_alerta_plataforma_empresa_id_abierta_en (empresa_id, abierta_en DESC)`.
   - `cambio_correo`: enumeraciones de `estado` y `causa_cancelacion`; `creado_por uuid NOT NULL DEFAULT app.usuario_actual()`; `confirmaciones jsonb NOT NULL DEFAULT '[]'`; `uq_cambio_correo_pendiente ... (usuario_id) WHERE estado = 'pendiente'`.
3. `ENABLE` y `FORCE ROW LEVEL SECURITY` en las 10 tablas. En las 7 tablas [T], `<t>_empresa`, `<t>_soporte` y `<t>_soporte_borra` con el texto exacto del patrón de 07 RF-BD-005; en `membresia_sucursal`, además `membresia_sucursal_sucursal` (la variante S con `sucursal_id`). Las 17 políticas del bloque nuevo de 07 §3.3.5, con su texto exacto (abajo).
4. `app.soporte_vigente()`, con `ALTER FUNCTION app.soporte_vigente() OWNER TO abasto_puerta`, `REVOKE EXECUTE ... FROM PUBLIC` y `GRANT EXECUTE ... TO abasto_api, abasto_worker`, más `GRANT SELECT ON abasto.acceso_soporte, abasto.membresia TO abasto_puerta`. Lee el contexto con `current_setting`, porque `abasto_puerta` no tiene `EXECUTE` sobre las funciones de contexto:

```sql
CREATE FUNCTION app.soporte_vigente() RETURNS boolean
  LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
  WITH c AS (
    SELECT nullif(current_setting('app.empresa_id', true), '')::uuid AS empresa_id,
           nullif(current_setting('app.usuario_id', true), '')::uuid AS usuario_id,
           coalesce(nullif(current_setting('app.rol', true), ''), 'ninguno') AS rol,
           coalesce(current_setting('app.es_plataforma', true) = 'si', false) AS es_plataforma,
           nullif(current_setting('app.acceso_soporte_id', true), '')::uuid AS acceso_id)
  SELECT CASE
    WHEN c.es_plataforma THEN true                                                   -- decisión 3a
    WHEN c.acceso_id IS NULL THEN
      c.rol = 'sistema' OR NOT coalesce((SELECT u.es_super_admin FROM abasto.usuario u WHERE u.id = c.usuario_id), false)
    ELSE
      coalesce((SELECT u.es_super_admin FROM abasto.usuario u WHERE u.id = c.usuario_id), false)
      AND EXISTS (
        SELECT 1 FROM abasto.acceso_soporte a
        WHERE a.id = c.acceso_id AND a.empresa_id = c.empresa_id AND a.estado = 'autorizado'
          AND a.vence_en > clock_timestamp()
          AND (c.rol <> 'soporte_escritura' OR a.alcance = 'lectura_escritura')            -- decisión 3b
          AND EXISTS (SELECT 1 FROM abasto.membresia m
                      WHERE m.empresa_id = a.empresa_id AND m.usuario_id = a.autorizado_por
                        AND m.estado = 'activa' AND m.rol = 'administrador'))
  END FROM c
$$;
```

5. Los disparadores (funciones plpgsql de `abasto_owner`, `SECURITY INVOKER`, `SET search_path = ''`, `EXECUTE` revocado a PUBLIC):
   - `<t>_marcar_actualizacion BEFORE UPDATE ... EXECUTE FUNCTION app.marcar_actualizacion()` en las 7 tablas con [AE]: `sucursal`, `membresia`, `invitacion`, `plan_asignado`, `preferencia_aviso`, `solicitud_plan_pago` y `acceso_soporte`.
   - `<t>_validar_transicion BEFORE INSERT OR UPDATE OF estado ... EXECUTE FUNCTION app.validar_transicion()` en `membresia`, `invitacion`, `solicitud_plan_pago`, `acceso_soporte`, `alerta_plataforma` y `cambio_correo`.
   - `app.exigir_administrador()` y `CREATE CONSTRAINT TRIGGER membresia_exigir_administrador AFTER UPDATE OR DELETE ON abasto.membresia DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION app.exigir_administrador()`:

```sql
DECLARE v_estado text;
BEGIN
  SELECT e.estado INTO v_estado FROM abasto.empresa e WHERE e.id = OLD.empresa_id FOR NO KEY UPDATE;  -- decisión 3h
  IF v_estado IS NULL OR v_estado NOT IN ('activa', 'suspendida') THEN RETURN NULL; END IF;          -- por_eliminar o eliminada
  IF NOT EXISTS (SELECT 1 FROM abasto.membresia m WHERE m.empresa_id = OLD.empresa_id
                 AND m.estado = 'activa' AND m.rol = 'administrador') THEN
    RAISE EXCEPTION 'ULTIMO_ADMINISTRADOR' USING ERRCODE = 'raise_exception';
  END IF;
  RETURN NULL;
END
```

   - `app.validar_autorizacion_soporte()` con `acceso_soporte_validar_autorizacion BEFORE INSERT OR UPDATE OF estado`: si `NEW.estado = 'autorizado'` y (`TG_OP = 'INSERT'` o `OLD.estado IS DISTINCT FROM 'autorizado'`), exige `NOT app.es_plataforma()`, `app.empresa_actual() = NEW.empresa_id`, `app.rol_actual() = 'administrador'`, `NEW.autorizado_por = app.usuario_actual()` y `NEW.autorizado_en IS NOT NULL`; si no, `RAISE EXCEPTION 'AUTORIZACION_SOPORTE_NO_PERMITIDA' USING ERRCODE = 'insufficient_privilege'`. (`NOT app.es_plataforma()` va aquí dentro de un `IF`, nunca en una política.)
   - `app.validar_membresia_sucursal()` con `membresia_sucursal_validar_encargado BEFORE INSERT OR UPDATE`: si no existe `abasto.membresia` con `empresa_id = NEW.empresa_id`, `id = NEW.membresia_id` y `rol = 'encargado_sucursal'`, `RAISE ... USING ERRCODE = 'check_violation', CONSTRAINT = 'ck_membresia_sucursal_rol_encargado'`.
   - `app.validar_sucursales_invitacion()` con `invitacion_validar_sucursales BEFORE INSERT OR UPDATE OF sucursal_ids, empresa_id`: si algún elemento de `NEW.sucursal_ids` no es una `abasto.sucursal` de `NEW.empresa_id` con `eliminado_en IS NULL`, `RAISE ... USING ERRCODE = 'foreign_key_violation', CONSTRAINT = 'fk_invitacion_sucursal_ids_sucursal'`.
   - `app.validar_correo_nuevo()` con `cambio_correo_correo_nuevo_libre BEFORE INSERT OR UPDATE OF correo_nuevo`: si existe `abasto.usuario` con `correo = NEW.correo_nuevo`, `RAISE ... USING ERRCODE = 'unique_violation', CONSTRAINT = 'uq_cambio_correo_correo_nuevo_libre'`.
6. Las políticas de escritura de plataforma de RF-BD-006.CA1 y la de `usuario` (decisión 3g), del mismo bloque de 07, y los GRANT. Esta lista es la fuente de las filas nuevas de `matriz_grants.csv` (una fila por privilegio):

| Tabla o función | `abasto_api` | `abasto_worker` | `abasto_puerta` |
|---|---|---|---|
| `sucursal`, `membresia`, `invitacion`, `plan_asignado`, `solicitud_plan_pago` | SELECT, INSERT, UPDATE | SELECT (y UPDATE en `invitacion`, por D25) | SELECT en `membresia` |
| `membresia_sucursal` | SELECT, INSERT, DELETE | SELECT | — |
| `preferencia_aviso` | SELECT, INSERT, UPDATE, DELETE | — | — |
| `acceso_soporte`, `cambio_correo` | SELECT, INSERT, UPDATE | SELECT, UPDATE | SELECT en `acceso_soporte` |
| `alerta_plataforma` | SELECT, INSERT, UPDATE | SELECT, INSERT, UPDATE | — |
| `plan`, `configuracion_plataforma` | + INSERT | — | — |
| `feriado` | + INSERT, UPDATE | — | — |
| `app.soporte_vigente()`, `app.limites_validos(jsonb)` | EXECUTE | EXECUTE | (dueña de la primera) |

`downgrade` deshace todo en orden inverso: quita `usuario_de_la_empresa` y las políticas de escritura de `plan`, `configuracion_plataforma` y `feriado`, revoca sus `INSERT` y `UPDATE` y los `SELECT` de `abasto_puerta`, borra las 10 tablas y las 7 funciones. `test_baja_y_sube_la_ultima` (B0) exige que deje el esquema igual.

El bloque nuevo de 07, bajo la tabla de §3.3.5, con el título **Texto de las políticas de plataforma y especiales (normativo)** y una sola sentencia por política (lo lee `politicas_especiales_07`):

```sql
CREATE POLICY plan_plataforma_inserta ON abasto.plan FOR INSERT TO abasto_api
  WITH CHECK ((SELECT app.es_plataforma()));
CREATE POLICY configuracion_plataforma_plataforma_inserta ON abasto.configuracion_plataforma FOR INSERT TO abasto_api
  WITH CHECK ((SELECT app.es_plataforma()));
CREATE POLICY feriado_plataforma_inserta ON abasto.feriado FOR INSERT TO abasto_api
  WITH CHECK ((SELECT app.es_plataforma()));
CREATE POLICY feriado_plataforma_cambia ON abasto.feriado FOR UPDATE TO abasto_api
  USING ((SELECT app.es_plataforma())) WITH CHECK ((SELECT app.es_plataforma()));
CREATE POLICY usuario_de_la_empresa ON abasto.usuario FOR SELECT TO abasto_api, abasto_worker
  USING (EXISTS (SELECT 1 FROM abasto.membresia m WHERE m.usuario_id = usuario.id));
CREATE POLICY preferencia_aviso_usuario ON abasto.preferencia_aviso FOR ALL TO abasto_api
  USING (usuario_id = (SELECT app.usuario_actual())) WITH CHECK (usuario_id = (SELECT app.usuario_actual()));
CREATE POLICY membresia_plataforma_lectura ON abasto.membresia FOR SELECT TO abasto_api
  USING ((SELECT app.es_plataforma()));
CREATE POLICY plan_asignado_plataforma ON abasto.plan_asignado FOR ALL TO abasto_api
  USING ((SELECT app.es_plataforma())) WITH CHECK ((SELECT app.es_plataforma()));
CREATE POLICY solicitud_plan_pago_plataforma ON abasto.solicitud_plan_pago FOR ALL TO abasto_api
  USING ((SELECT app.es_plataforma())) WITH CHECK ((SELECT app.es_plataforma()));
CREATE POLICY acceso_soporte_plataforma_lee ON abasto.acceso_soporte FOR SELECT TO abasto_api
  USING ((SELECT app.es_plataforma()));
CREATE POLICY acceso_soporte_plataforma_solicita ON abasto.acceso_soporte FOR INSERT TO abasto_api
  WITH CHECK ((SELECT app.es_plataforma()) AND estado = 'solicitado' AND solicitado_por = (SELECT app.usuario_actual()));
CREATE POLICY acceso_soporte_plataforma_revoca ON abasto.acceso_soporte FOR UPDATE TO abasto_api
  USING ((SELECT app.es_plataforma())) WITH CHECK ((SELECT app.es_plataforma()) AND estado = 'revocado');
CREATE POLICY alerta_plataforma_lectura ON abasto.alerta_plataforma FOR SELECT TO abasto_api, abasto_worker
  USING ((SELECT app.es_plataforma())
         OR ((SELECT app.rol_actual()) = 'sistema' AND empresa_id = (SELECT app.empresa_actual())));
CREATE POLICY alerta_plataforma_cambia ON abasto.alerta_plataforma FOR UPDATE TO abasto_api, abasto_worker
  USING ((SELECT app.es_plataforma())
         OR ((SELECT app.rol_actual()) = 'sistema' AND empresa_id = (SELECT app.empresa_actual())))
  WITH CHECK ((SELECT app.es_plataforma())
              OR ((SELECT app.rol_actual()) = 'sistema' AND empresa_id = (SELECT app.empresa_actual())));
CREATE POLICY alerta_plataforma_inserta ON abasto.alerta_plataforma FOR INSERT TO abasto_api, abasto_worker
  WITH CHECK ((SELECT app.es_plataforma()) OR empresa_id = (SELECT app.empresa_actual()));
CREATE POLICY cambio_correo_plataforma ON abasto.cambio_correo FOR ALL TO abasto_api, abasto_worker
  USING ((SELECT app.es_plataforma())) WITH CHECK ((SELECT app.es_plataforma()));
CREATE POLICY cambio_correo_administrador ON abasto.cambio_correo FOR SELECT TO abasto_api
  USING ((SELECT app.rol_actual()) = 'administrador'
         AND EXISTS (SELECT 1 FROM abasto.membresia m WHERE m.usuario_id = cambio_correo.usuario_id));
```

Los `EXISTS` sobre `abasto.membresia` respetan la RLS de `membresia` (E y Sp), así que solo cuentan las membresías de la empresa del contexto, o todas en plataforma por la Pl-L.

- [ ] **Step 5: Catálogos, ayudantes, inventario, errores y correcciones de 06 y 07**

- `matriz_grants.csv`: las filas de la tabla del Step 4, sin repetir las de B0 ni las de la Tarea 2 (`abasto_puerta,abasto,usuario,tabla,SELECT` ya es de la Tarea 2).
- `tablas_plataforma.txt`: `preferencia_aviso<TAB>Preferencias de correo de una persona: valen para todas sus empresas, así que no son de una empresa (07 §3.4.1; 01 RF-PLAT-111.CA3)` y `cambio_correo<TAB>Cambio de correo asistido de una cuenta, que puede estar en varias empresas; lo gestiona el super-admin (07 §3.4.1; 01 RF-ADM-044)`.
- `campos_requeridos.txt`: un bloque por tabla con el encabezado `# 00 §5.1 (<tabla>)` y una línea `tabla.columna` por cada campo que nombra su fila de 00 §5.1: `sucursal` (codigo, nombre, rol, vende_al_publico, activa, prioridad_reparto, region_codigo, comuna, fecha_apertura, direccion); `membresia` (usuario_id, rol, estado); `membresia_sucursal` (membresia_id, sucursal_id); `invitacion` (correo, rol, sucursal_ids, estado, vence_en, token_hash, invitada_por, aceptada_en, aceptada_por, revocada_en, revocada_por, correo_enviado_en, correo_error); `plan_asignado` (plan_id, desde, hasta, limites_propios, precio_acordado_clp, forma_cobro, activado_por, solicitud_plan_pago_id, motivo); `solicitud_plan_pago` (estado, origen, contacto_nombre, contacto_correo, contacto_telefono, sucursales_estimadas, fecha_llamada, notas, motivo_descarte, estado_cambiado_en, notas_cliente, motivo_descarte_texto, creado_por); `acceso_soporte` (estado, alcance, motivo, solicitado_por, autorizado_por, vence_en, duracion_horas, solicitud_vence_en, autorizado_en, terminado_en, terminado_por); `preferencia_aviso` (usuario_id, evento, por_correo); `alerta_plataforma` (empresa_id, tipo, detalle, estado, atendida_por, abierta_en, ultima_ocurrencia_en, ocurrencias, atendida_en, nota); `cambio_correo` (usuario_id, correo_nuevo, motivo, estado, confirmado_nuevo_en, confirmaciones, causa_cancelacion, aplicado_en, creado_por).
- `docs/privacidad/inventario.md`: filas para `sucursal.nombre`, `sucursal.direccion`, `invitacion.correo`, `invitacion.correo_enviado_en`, `invitacion.correo_error`, `solicitud_plan_pago.contacto_nombre`, `solicitud_plan_pago.contacto_correo`, `solicitud_plan_pago.contacto_telefono`, `preferencia_aviso.por_correo` y `cambio_correo.correo_nuevo`, con dato, finalidad y retención (los de la empresa: "Mientras la empresa exista; se borran con ella (06 RF-SEG-028)"; `cambio_correo`: "Mientras la cuenta exista"), y el párrafo de entrada sin la frase "En B0 no hay datos de personas".
- `catalogo_bd.py`: `alerta_plataforma` en `_TABLAS_CON_EMPRESA_NULA`; `POLITICAS_ESPECIALES` y su uso en `politicas_de_empresa_faltantes` (para esas tablas exige sus nombres en lugar de `<t>_empresa`, `<t>_soporte` y `<t>_soporte_borra`); `politica_de`.
- `utiles_especificacion.py`: `columnas_de_07`, `patron_rls_07` y `politicas_especiales_07`, que lanzan `ValueError` si no encuentran su tabla o su bloque.
- `utiles_contexto.py` (solo lo que suma esta tarea) y `bd/conftest.py` según Interfaces.
- `errores/base_datos.py`: en la rama `P0001`, si el mensaje es `ULTIMO_ADMINISTRADOR`, `ErrorAbasto(CodigoError.ULTIMO_ADMINISTRADOR, mensaje="Tu empresa necesita al menos un Administrador activo.")`.
- 07: fila `app.soporte_vigente()` de §3.2 (casos (c) plataforma y alcance de escritura; decisiones 3a y 3b); fila `membresia_sucursal` de §3.3.5 a "E, Sp, S" (3c); el bloque normativo nuevo (3f); en §3.4.1, la regla de `codigo` y `nombre` de `sucursal` sin mayúsculas (3d) y en `alerta_plataforma` el valor `correo_oc_pausado`, la fila `empresa_id` con su valor por defecto y la línea `Índices: (empresa_id, abierta_en DESC)` (3e). 06: en RF-SEG-001.CA2, "salvo en `auditoria`, `clave_idempotencia` y `alerta_plataforma`" (3e). Cada cambio cita "plan B1, Tarea 3".

- [ ] **Step 6: Ver que pasan**

Run: `uv run python -m infra.local.levantar && uv run pytest apps/api/pruebas/bd/test_tablas_equipo_plan_soporte.py apps/api/pruebas/bd/test_politicas_equipo_plan_soporte.py -v`
Expected: `... (base abasto, revisión <rev>)` y `113 passed` (50 del primer archivo: 10 de columnas, 1 de índices, 1 de disparadores, 1 de enumeraciones, 1 de transiciones, 2 + 1 + 1 + 1 de CA2, 2 de CA3, 2 de CA4, 1 de CA5, 1 de mayúsculas, 3 de CA6, 6 de CA7, 4 de CA8, 2 de disparadores de validación, 1 + 2 + 1 + 1 + 1 de RF-BD-008 y 4 sin carreras; 63 del segundo: 7 del patrón, 17 especiales, 5 de catálogo, 7 de A sin B, 2 de 42501, 1 de Encargado, 2 de soporte, 2 de vencimiento, 7 sin contexto y 13 de RF-BD-006 y `cambio_correo`).

Run: `uv run pytest apps/api/pruebas/datos_referencia apps/api/pruebas/aislamiento apps/api/pruebas/migraciones apps/api/pruebas/unitarias/test_errores.py apps/api/pruebas/seguridad -v`
Expected: todo en verde, incluidas `test_alembic_check_sin_diferencias`, `test_baja_y_sube_la_ultima`, `test_privilegios_fuera_de_matriz_esquema_vigente`, `test_funciones_definer_indebidas_esquema_vigente`, `test_politicas_de_empresa_faltantes_esquema_vigente`, `test_fks_sin_empresa_esquema_vigente`, `test_columnas_personales_en_inventario` y las nuevas `test_politicas_de_empresa_faltantes_detecta_especial` y `test_ultimo_administrador`.

- [ ] **Step 7: Verificación completa**

Run: `uv run python -m infra.ci.verificar_local`
Expected: todas las verificaciones en verde sobre la rama `b1/t03-tablas-equipo-plan-soporte` al día con `main` (D30), sin pruebas saltadas en `aislamiento`.

- [ ] **Step 8: Commit**

```bash
git add apps/api/migraciones/versions apps/api/src/abasto_api/modelos apps/api/src/abasto_api/errores/base_datos.py infra/sql/matriz_grants.csv infra/sql/tablas_plataforma.txt apps/api/pruebas docs/privacidad/inventario.md docs/requerimientos/06-arquitectura-seguridad-y-rnf.md docs/requerimientos/07-modelo-de-datos-y-api.md
git commit -m "feat(bd): tablas de sucursales, equipo, plan y soporte con RLS"
```
