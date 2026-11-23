### Task 9: Límites del plan (C6), idempotencia y revisión de filas

**Revisión de Alembic (D43):** solo si su Step 0 lo pide (`c6_plan_vigente`, T9-1). En la cadena, después de la 7a (por su dependencia de la 7b) y antes de la 10; `down_revision` = la cabeza que da `uv run alembic -c apps/api/alembic.ini heads` justo antes de unir; si cambió al rebasar, se vuelve a apuntar `down_revision` (D43).

Cumple RF-PLAT-060.CA1, CA2 y CA3; RF-PLAT-061.CA1 a CA8; RF-PLAT-062.CA1 y CA2; RF-PLAT-063.CA1, CA5 (el aviso a los Administradores; la alerta al super-admin está en "Diferidos con motivo", B2) y CA6; RNF-PLAT-001.CA1 y CA2; RNF-PLAT-002.CA1; 07 RF-API-007.CA2, CA3 y CA6; RF-API-005.CA1 a CA4 y CA6; RF-API-006.CA1 a CA3; y la entrada 2 del Review Focus (parte del límite). RF-API-005.CA5 y CA7, RF-API-006.CA4 y CA5 y RF-PLAT-062.CA3 y CA4 están en "Diferidos con motivo" (D32 para los contadores).

No requiere del fundador: todo corre en el PC con datos sintéticos y sin cuentas.

Rama y worktree: `b1/t09-limites-c6-idempotencia-revision`, desde `main` con la Tarea 8 unida.

**Files:**
- Create: `apps/api/src/abasto_api/planes.py` (C6), `apps/api/src/abasto_api/idempotencia.py`, `apps/api/src/abasto_api/revision_fila.py` (el nombre evita confundirse con `bd/revision.py`, que es la revisión de Alembic)
- Create: `apps/api/pruebas/utiles_planes.py` (empresas de prueba para C6 y cabeceras de autenticación), `apps/api/pruebas/utiles_rutas_c6.py` (enrutador de prueba `/api/v1/pruebas_c6`, solo para las pruebas)
- Modify: `apps/api/src/abasto_api/errores/catalogo.py` (`MENSAJE_POR_DEFECTO` de los códigos nuevos que emite esta tarea); `apps/api/src/abasto_api/errores/manejadores.py` (`Retry-After` también cuando el error trae `reintentar_en_segundos`, no solo en 503); `apps/api/src/abasto_api/aplicacion.py` (`registrar_idempotencia(app)`); `infra/ci/importaciones.py` (`usos_de_plan_fuera_de_c6`, `llamadas_a_verificar_cupo`); `apps/api/pruebas/conftest.py` (`_config_hacia` pasa a `utiles_bd.config_hacia`, pública, y las fixtures `entorno_c6` y `cliente_c6`); `apps/api/pruebas/utiles_bd.py` (`config_hacia`)
- Modify (solo si el Step 0 lo pide): revisión nueva `apps/api/migraciones/versions/<AAAAMMDD_HHMM>_<rev>_c6_plan_vigente.py` al final de la cadena
- Modify: `docs/requerimientos/07-modelo-de-datos-y-api.md` (RF-BD-019, fila `hash_cuerpo` de `clave_idempotencia`: "SHA-256 del cuerpo canónico y del `If-Match`", citando la decisión T9-3)
- Test: `apps/api/pruebas/planes/test_c6.py`, `apps/api/pruebas/planes/test_cupo_concurrente.py`, `apps/api/pruebas/api/test_c6_http.py`, `apps/api/pruebas/api/test_idempotencia.py`, `apps/api/pruebas/api/test_revision_fila.py`, `apps/api/pruebas/calidad/test_controles_por_ruta.py`, `apps/api/pruebas/calidad/test_c6_estatico.py`

**Interfaces:**
- Consumes:
  - De la Tarea 2: `ContextoC7` (`empresa_id`, `usuario_id`, `rol`, `sucursal_ids`, `acceso_soporte_id`, `es_plataforma`, `actor_tipo`, `solicitud_id`), `sesion_de_empresa(motor, contexto)` y `sesion_de_plataforma(motor, contexto)` de `abasto_api/bd/adaptador.py`, que abren una transacción en `READ COMMITTED` (el defecto de Postgres) y ejecutan `app.fijar_contexto` como primera sentencia.
  - De la Tarea 3: las tablas `sucursal`, `membresia`, `invitacion`, `plan_asignado` (con el único parcial `(empresa_id) WHERE hasta IS NULL` y `app.limites_validos`), `solicitud_plan_pago` y `acceso_soporte`, con `revision` y `app.marcar_actualizacion` en las [AE]; el `GRANT UPDATE` de `abasto_api` sobre `plan_asignado` y `empresa` (fila de `infra/sql/matriz_grants.csv`), que `SELECT … FOR UPDATE` necesita.
  - De la Tarea 4: `clave_idempotencia` (único `(usuario_id, clave)`, RLS Esp de §3.3.5, `GRANT SELECT, INSERT, UPDATE, DELETE` a `abasto_api`), `notificacion`, y `app.plan_vigente(codigo text)` (RF-BD-020.CA3; devuelve la fila vigente de `abasto.plan` o ninguna).
  - De la Tarea 7: `emitir_evento(sesion: AsyncSession, evento: str, contenido: Mapping[str, object]) -> None` de `abasto_api/avisos/`, que traduce "Administradores" a las membresías activas (RF-PLAT-113.CA1) y no avisa al causante de la petición (RF-PLAT-113.CA2).
  - De la Tarea 8: `ContextoSolicitud` y las dependencias `contexto_de_usuario`, `contexto_de_empresa` y `contexto_de_plataforma`, que devuelven `ContextoSolicitud` (el C7 va en su atributo `.contexto`); `emisor_de_tokens` y `crear_sesion_ba(usuario, empresa)` de `apps/api/pruebas/utiles_auth.py`.
  - De B0: `ErrorAbasto`, `CodigoError`, `ESTADO_HTTP`, `MENSAJE_POR_DEFECTO`, `traducir_error_bd` y `respuesta_de_error` (Tarea 10 de B0); `ModeloSalida` (Tarea 11 de B0); `Motores`, `crear_motores`, `leer_claves_plataforma` y `fabrica_de_bucle` (Tarea 9 de B0); `ClavesPlataforma.api_reintento_despues_segundos` (30); `capturar_excepcion` y `obtener_registrador("api")`; las fixtures `base_desechable`, `config_migrada`, `eventos_sentry`; `importaciones_prohibidas` y `llamadas_a` de `infra/ci/importaciones.py`; `RAIZ_REPO` y `RUTAS_CAPITULOS` de `utiles_especificacion.py`.
- Produces:
  - `abasto_api/planes.py` (C6; es el único módulo de `abasto_api` que lee `plan`, `plan_asignado` o llama a `app.plan_vigente`):
    - `class ClaveFuncion(StrEnum)`: `RED_MULTISUCURSAL = "red_multisucursal"`, `ABASTIN_PERMANENTE = "abastin_permanente"`, `ONBOARDING_CONVERSACIONAL = "onboarding_conversacional"`, `CONECTORES = "conectores"`, `CANALES_MENSAJERIA = "canales_mensajeria"`, `COBRO_EN_LINEA = "cobro_en_linea"`.
    - `class ClaveLimite(StrEnum)`: `LIMITE_SUCURSALES = "limite_sucursales"`, `LIMITE_USUARIOS = "limite_usuarios"`, `LIMITE_PRODUCTOS = "limite_productos"`, `IA_TOPE_MENSUAL_USD = "ia_tope_mensual_usd"`.
    - `CLAVES_DE_CUPO: frozenset[ClaveLimite]` = sucursales, usuarios y productos (las que suman unidades; el tope de IA es de B7 con `TOPE_IA_ALCANZADO`).
    - `Valor = int | Decimal`; `Contador = Callable[[AsyncSession], Awaitable[Valor]]`.
    - `CONTADORES: Mapping[ClaveLimite, Contador]` (vista de solo lectura del registro) y `registrar_contador(clave: ClaveLimite, contador: Contador, *, reemplazar: bool = False) -> None` (lanza `ValueError` si la clave ya tiene contador y `reemplazar` es falso). En B1: sucursales y usuarios cuentan de verdad; `limite_productos` e `ia_tope_mensual_usd` registran `contador_cero` (D32), que B3 y B7 reemplazan con `reemplazar=True`.
    - `@dataclass(frozen=True) class PlanEfectivo`: `codigo: str` (el del plan con que responde C6: `pago` si hay solicitud en `integrando`), `codigo_asignado: str | None`, `limites: Mapping[ClaveLimite, Valor]`, `funciones: Mapping[ClaveFuncion, bool]`, `plan_asignado_id: UUID | None`, `por_integracion: bool`.
    - `async def plan_efectivo(sesion: AsyncSession) -> PlanEfectivo`.
    - `async def funcion_habilitada(sesion: AsyncSession, clave: ClaveFuncion) -> bool`.
    - `async def limite(sesion: AsyncSession, clave: ClaveLimite) -> Valor`.
    - `async def uso(sesion: AsyncSession, clave: ClaveLimite) -> Valor`.
    - `async def exigir_funcion(sesion: AsyncSession, clave: ClaveFuncion) -> None` → 403 `FUNCION_NO_HABILITADA` con `detalle = {"funcion": clave}` y el mensaje "Tu plan no incluye esta función.".
    - `async def verificar_cupo(sesion: AsyncSession, clave: ClaveLimite, n: int = 1) -> None` → 409 `LIMITE_PLAN_EXCEDIDO` con `detalle = {"clave", "limite", "uso"}`; `ValueError` si `clave` no está en `CLAVES_DE_CUPO` o `n < 1`.
    - `@dataclass(frozen=True) class ResumenC6`: `plan_codigo: str`, `funciones: Mapping[ClaveFuncion, bool]`, `limites: Mapping[ClaveLimite, Valor]`, `uso: Mapping[ClaveLimite, Valor] | None`; y `async def resumen_c6(sesion: AsyncSession) -> ResumenC6` (lo usa `GET /api/v1/sesion` de la Tarea 10; `uso` es `None` para el rol `encargado_sucursal`, decisión T9-2).
    - `async def asignar_plan(sesion: AsyncSession, empresa_id: UUID, codigo: str, motivo: str, *, limites_propios: Mapping[str, Valor] | None = None, activado_por: UUID | None = None, precio_acordado_clp: Decimal | None = None, forma_cobro: str | None = None, solicitud_plan_pago_id: UUID | None = None) -> UUID`: cierra el `plan_asignado` vigente de `empresa_id` con `hasta = now()` (si hay) y crea el nuevo con `plan_id` = `app.plan_vigente(codigo)`, `desde = now()` y `motivo`, en la transacción de `sesion`. Es la única escritura de `plan_asignado` de `abasto_api`: la Tarea 10 la llama al crear la empresa (`codigo = "gratis"`, `motivo = "Alta por autoservicio"`) y B2 al cambiar de plan.
    - `class PlanAsignadoFaltante(Exception)` (lo que va al monitoreo, RF-PLAT-061.CA7) y `class UsoNoDisponible(ValueError)` (contexto que no ve toda la empresa).
    - `TEXTO_LIMITE_ALCANZADO = "Tu empresa llegó al límite de {recurso} de su plan: {uso} de {limite}."` y `RECURSO: Mapping[ClaveLimite, tuple[str, str]]` = `limite_sucursales` → (`"sucursal activa"`, `"sucursales activas"`), `limite_usuarios` → (`"usuario"`, `"usuarios"`), `limite_productos` → (`"producto"`, `"productos"`).
  - `abasto_api/idempotencia.py`:
    - `CABECERA_IDEMPOTENCIA = "Idempotency-Key"`, `CABECERA_REPETIDA = "Idempotency-Replayed"`.
    - `@dataclass(frozen=True) class ClaveRegistrada`: `id: UUID`, `contexto: ContextoC7`.
    - `def con_idempotencia(dependencia_contexto: Callable[..., Awaitable[ContextoSolicitud | ContextoC7]]) -> Callable[..., Awaitable[ClaveRegistrada]]` (acepta las dependencias de la Tarea 8, que devuelven `ContextoSolicitud`, y las que ya devuelven el C7, como `con_permiso` de la Tarea 11; `ClaveRegistrada.contexto` es siempre un `ContextoC7`: el `.contexto` de la `ContextoSolicitud`, o el valor tal cual): fábrica de la dependencia; se usa como `Depends(con_idempotencia(contexto_de_empresa))`. La función devuelta lleva el atributo `es_control_idempotencia = True` (lo lee la prueba de controles por ruta).
    - `def hash_de_solicitud(cuerpo: bytes, if_match: str | None) -> str`.
    - `class RespuestaRepetida(Exception)` (`codigo_http: int`, `respuesta: object`) y `class MiddlewareIdempotencia` (ASGI).
    - `def registrar_idempotencia(app: FastAPI) -> None`: agrega el manejador de `RespuestaRepetida` y `MiddlewareIdempotencia`.
  - `abasto_api/revision_fila.py`:
    - `CABECERA_IF_MATCH = "If-Match"`; `SIN_IF_MATCH: frozenset[tuple[str, str]] = frozenset({("PUT", "/api/v1/preferencias_aviso")})`.
    - `class ModeloEditable(ModeloSalida)`: `revision: int`.
    - `class RespuestaEditable(JSONResponse)`: agrega `ETag: "<revision>"` cuando el contenido es un objeto con `revision` entera.
    - `def etag_de(revision: int) -> str` (`3` → `'"3"'`).
    - `async def exigir_if_match(if_match: Annotated[str | None, Header(alias="If-Match")] = None) -> int` → 428 `REVISION_REQUERIDA` si falta o no es `"<entero>"` ni `<entero>`.
    - `def comprobar_revision(actual: int, pedida: int) -> None` → 412 `REVISION_DESACTUALIZADA` con `detalle = {"revision_actual": actual}`.
    - `async def actualizar_con_revision(sesion: AsyncSession, tabla: Table, id_fila: UUID, revision: int, valores: Mapping[str, object]) -> RowMapping`: `UPDATE … WHERE id = :id AND revision = :revision RETURNING *`; con 0 filas lee la fila: si no existe → 404 `NO_ENCONTRADO`, si existe → 412 con su `revision_actual`.
  - Convención de las rutas (la usan las Tareas 10 a 13): los parámetros van en el orden de 07 RF-API-007.CA1: contexto → existencia (dependencia que carga la fila o responde 404) → `exigir_if_match` → `con_idempotencia(...)` → cuerpo. Una ruta "Rev" compara la revisión con `comprobar_revision` antes de mirar el estado de la entidad (412 antes de 409) y escribe con `actualizar_con_revision`; una ruta con límite llama a `verificar_cupo` después de los controles de estado y antes de escribir, en la misma transacción.
  - `infra/ci/importaciones.py`: `usos_de_plan_fuera_de_c6(raiz: Path) -> list[tuple[str, int]]` (fuera de `planes.py` y `modelos/`: importar `Plan` o `PlanAsignado` de `abasto_api.modelos`, un texto que nombre `abasto.plan`, `plan_asignado` o `app.plan_vigente`, o una comparación con el literal `"gratis"` o `"pago"`) y `llamadas_a_verificar_cupo(raiz: Path) -> list[tuple[str, str]]` (archivo y valor de `ClaveLimite` de cada llamada a `verificar_cupo` o `exigir_funcion`).
  - Ayudantes de prueba en `apps/api/pruebas/utiles_planes.py`:
    - `crear_usuario(base: UrlsBase, correo: str, *, es_super_admin: bool = False) -> UUID`: inserta en `better_auth."user"` con la conexión `base.auth` (el camino real de la web), correo verificado, y devuelve el `abasto.usuario.id` que deja `app.espejo_usuario`.
    - `@dataclass(frozen=True) class EmpresaC6`: `id`, `administradores: tuple[UUID, ...]`, `sucursal_principal_id`, `plan_asignado_id: UUID | None`, `solicitud_id: UUID | None`, y `contexto(self, usuario_id: UUID | None = None, rol: str = "administrador", sucursal_ids: tuple[UUID, ...] = ()) -> ContextoC7` (por defecto el primer Administrador, `actor_tipo = "usuario"`).
    - `crear_empresa_c6(base: UrlsBase, *, limites_propios: Mapping[str, object] | None = None, administradores: int = 1, sin_plan_asignado: bool = False, solicitud: str | None = None) -> EmpresaC6`: con `base.admin` (solo prepara datos, como dice `UrlsBase`) y los disparadores activos, crea `empresa` ("Ferretería Prueba Uno SpA", `activa`, `autoservicio`), su sucursal principal, sus Administradores con membresía activa y, salvo `sin_plan_asignado`, el `plan_asignado` Gratis; con `solicitud = "integrando"` inserta la `solicitud_plan_pago` en `llamada_agendada` y la pasa a `integrando` (el camino de `transicion_permitida`).
    - `agregar_sucursal(base, empresa, *, activa=True, eliminada=False, rol="sucursal") -> UUID`, `agregar_membresia(base, empresa, *, rol="comprador", estado="activa") -> UUID`, `agregar_invitacion(base, empresa, *, estado="pendiente", vence_en: datetime | None = None) -> UUID` (por defecto `now() + 7 días`), `agregar_acceso_soporte(base, empresa) -> UUID` (en `solicitado`), `nueva_version_de_plan(base, codigo, *, vigente_desde: datetime, **valores) -> None` (copia la versión vigente con `valores` encima), `cambiar_limites_propios(base, empresa, limites) -> None`, `pasar_solicitud_a(base, solicitud_id, estado) -> None`, `insertar_clave(base, empresa, usuario_id, clave, *, estado, ruta, hash_cuerpo, vence_en=None) -> None`, `contar(base, sql, *args) -> int`, `filas_de(base, sql, *args) -> list[tuple[Any, ...]]`, `ahora() -> datetime` (el `now()` de la base), `insertar_plan_asignado_vigente(base, empresa) -> None` (inserta un segundo vigente para ver el 23505) y `cabeceras_de(emisor, usuario_id, empresa_id) -> dict[str, str]` (`Authorization: Bearer <token>` con `crear_sesion_ba` y `emisor_de_tokens` de la Tarea 8).
  - Fixtures nuevas de `conftest.py`: `entorno_c6` (sobre `base_desechable`: `.base`, `.motores` = `crear_motores(config_hacia(config_migrada, base_desechable), ClavesPlataforma.por_defecto())`, cerrados al terminar) y `cliente_c6` (un `TestClient` de `crear_aplicacion(config_hacia(...))` con `enrutador_de_prueba` incluido, la configuración de JWKS de la Tarea 8 y `backend_options={"loop_factory": fabrica_de_bucle}`).
  - `apps/api/pruebas/utiles_rutas_c6.py`: `enrutador_de_prueba = APIRouter(prefix="/api/v1/pruebas_c6")` con `GET /estado` (devuelve `resumen_c6`), `POST /invitaciones` (Idem; cuerpo `{correo}`; `verificar_cupo(LIMITE_USUARIOS, 1)` e inserta una invitación `comprador`; 201 `InvitacionPrueba(ModeloEditable)` con `id`, `correo`, `estado`), `POST /invitaciones/{id}/revocar` (Rev e Idem; 412 antes de 409; `TRANSICION_NO_PERMITIDA` con `detalle = {"estado_actual", "accion": "revocar"}` si no está `pendiente`), `PATCH /sucursales/{id}` (Rev; cuerpo `{nombre}`), `POST /contador` (Idem; suma 1 a `VECES[clave_de_prueba]` en memoria y responde 201 `{"veces": n}`) y `POST /contador_que_falla` (Idem; la primera vez lanza `RuntimeError`, la segunda responde 201).

**Decisiones de la tarea** (al unir las partes pasan a la tabla "Desviaciones y decisiones del plan" del encabezado con el número que siga):

| # | Qué dice el requisito | Qué hace el plan | Por qué | Costo si me equivoco |
|---|---|---|---|---|
| T9-1 | 07 RF-BD-020.CA3 (`app.plan_vigente`) es de la Tarea 4, pero su alcance no la nombra; Global Constraints, "Migraciones" (D43) | Decisión del plan: el Step 0 comprueba que existan `app.plan_vigente` y el `GRANT UPDATE` de `abasto_api` sobre `plan_asignado`. Si falta alguno, la tarea agrega una sola revisión `c6_plan_vigente` al final de la cadena con lo que falte (SQL del Step 0), y lo anota aquí | Sin la función, C6 reimplementaría la regla de "lo vigente"; sin el grant, `FOR UPDATE` falla con 42501 | Una revisión de más que hay que rebasar si otra tarea creó la cabeza antes (una tarde) |
| T9-2 | 01 RF-PLAT-062 cuenta "de la empresa"; la RLS Sp de `sucursal`, `membresia` e `invitacion` deja al Encargado ver solo lo suyo, y el contexto de plataforma ve todas las empresas | Decisión del plan: `uso` y `verificar_cupo` exigen un contexto con `app.empresa_actual()` no nulo y rol distinto de `encargado_sucursal`; si no, lanzan `UsoNoDisponible`. `resumen_c6` devuelve `uso = None` al Encargado. Ninguna ruta de B1 que cuenta cupo es del Encargado (07 §3.12) | Contar con la RLS del que pregunta daría un número falso; una función de puerta nueva saltaría RLS sin necesidad | Si la Tarea 10 o B2 necesitan mostrar el uso al Encargado, una función de puerta `app.uso_empresa` (1 revisión, 1 tarea) |
| T9-3 | 07 RF-BD-019: `hash_cuerpo` = "SHA-256 del cuerpo canónico" | Decisión del plan: el hash cubre el cuerpo canónico (JSON con claves ordenadas, sin espacios; el texto crudo si no es JSON) y el valor de `If-Match`. Se corrige la fila de 07. Aprueba 07 | Sin el `If-Match`, un 412 guardado se repetiría aunque la web reintente con la revisión nueva y la misma clave | Si 07 lo rechaza, se quita el `If-Match` del hash y la web debe generar una clave nueva tras un 412 (cambio de 1 línea y su prueba) |
| T9-4 | 07 RF-API-005.CA2: "al terminar, guardar `codigo_http` y `respuesta`" | Decisión del plan: tres transacciones: la clave `en_curso` (corta, propia), la acción (la de la ruta) y el cierre (`completada` o borrado en 5xx), hecho por `MiddlewareIdempotencia` antes de enviar el cuerpo. Se guarda el cuerpo, no las cabeceras: la repetición trae el mismo código y cuerpo, `Idempotency-Replayed: true` y el `ETag` recalculado del cuerpo, pero no `Location`. Una clave vencida y aún no purgada (la purga es de B3) se borra y se trata como nueva | Es el texto de CA2; dejar el cierre en la transacción de la ruta obligaría a cada ruta a recordarlo | Si el proceso cae entre la acción y el cierre, la clave queda `en_curso` hasta `vence_en` (24 h) y la web ve 409 `IDEMPOTENCIA_EN_CURSO`; se arregla con un tiempo máximo en curso (clave nueva en 00 §8, 1 tarea) |
| T9-5 | 01 RF-PLAT-063.CA5 ("una sola vez hasta que el uso vuelva a quedar bajo el límite") | Decisión del plan: `verificar_cupo` emite `empresa.limite_alcanzado` en la transacción de la escritura solo cuando `uso < limite ≤ uso + n`, bajo el bloqueo de la fila vigente de `plan_asignado`. No guarda estado: como al quedar en el límite toda suma se rechaza, el cruce solo puede ocurrir de nuevo después de volver bajo él. Por RF-PLAT-113.CA2, el Administrador que causó el cruce no recibe el aviso; si es el único, nadie lo recibe y ve el 409 al intentar el siguiente | Un estado guardado tendría que limpiarse en cada baja de uso (revocar, desactivar, vencer), y el vencimiento de invitaciones es lógico | Si el fundador quiere el aviso también al causante, una excepción en el catálogo de 01 §7.2 (Tarea 7) |
| T9-6 | 07 RF-API-007.CA3 (bloquear la fila vigente de `plan_asignado`) y 01 RF-PLAT-061.CA7 (empresa sin plan asignado) | Decisión del plan: sin fila vigente, `verificar_cupo` bloquea con `SELECT … FOR UPDATE` la fila de `empresa` | Sin fila que bloquear, dos solicitudes pasarían juntas | Ninguno: es un caso de error que ya va al monitoreo |
| T9-7 | 07 RF-API-007, fila "Solicitud en `integrando`": la prueba crea una bodega central y una ruta de traslado | Decisión del plan: en la Tarea 9 la prueba es de C6 (`funcion_habilitada(red_multisucursal)` y los límites de Pago durante `integrando`, y de vuelta al descartar). La de la bodega central la agrega la Tarea 11 y la de la ruta de traslado B5, con el mismo ayudante `crear_empresa_c6(solicitud="integrando")` | Esas rutas no existen todavía | Ninguno |
| T9-8 | 07 RF-API-006.CA2 (sin `If-Match` → 428) no dice qué hacer con un `If-Match` mal formado ni con `*` | Decisión del plan: se acepta `"7"` y `7`; cualquier otra forma (`W/"7"`, `*`, texto) responde 428 `REVISION_REQUERIDA` | No hay revisión que comparar | La web siempre manda el `ETag` que recibió; ninguno |
| T9-9 | 01 RF-PLAT-063.CA2 a CA4 (textos según rol y plan) | Decisión del plan: el `mensaje` de la API es neutro: "Tu plan permite hasta {limite} {recurso} y ya tienes {uso}." (con ", contando las invitaciones pendientes" en usuarios); los textos por rol y plan los arma la web con `detalle` y `GET /api/v1/sesion` (Tarea 17) | La API no debe decidir por el código del plan (RF-PLAT-061.CA6) | Ninguno |

- [ ] **Step 0: Comprobar lo que la tarea consume de la base**

Run: `uv run python -m infra.local.levantar` y, en `psql` con `BD_ADMIN_URL` sobre la base migrada a la cabeza: `SELECT to_regprocedure('app.plan_vigente(text)'), has_table_privilege('abasto_api', 'abasto.plan_asignado', 'UPDATE'), has_table_privilege('abasto_api', 'abasto.clave_idempotencia', 'DELETE');`
Expected: `app.plan_vigente(text) | t | t`. Si sale nulo o `f`, se crea la revisión `c6_plan_vigente` (decisión T9-1) con `down_revision` = la cabeza que da `uv run alembic -c apps/api/alembic.ini heads` justo antes de unir; si cambió al rebasar, se vuelve a apuntar `down_revision` (D43) con solo lo que falte:

```sql
CREATE FUNCTION app.plan_vigente(p_codigo text) RETURNS SETOF abasto.plan
    LANGUAGE sql STABLE SET search_path = ''
    AS $$ SELECT p.* FROM abasto.plan p WHERE p.codigo = p_codigo AND p.vigente_desde <= now() ORDER BY p.vigente_desde DESC LIMIT 1 $$;
ALTER FUNCTION app.plan_vigente(text) OWNER TO abasto_owner;
REVOKE EXECUTE ON FUNCTION app.plan_vigente(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.plan_vigente(text) TO abasto_api, abasto_worker;
GRANT UPDATE (hasta) ON abasto.plan_asignado TO abasto_api;   -- con su fila en infra/sql/matriz_grants.csv
```

Es `SECURITY INVOKER` (la lectura de `plan` es global), así que no entra en 07 §3.3.4 ni en la prueba de funciones de puerta. `planes.py` trata tanto "ninguna fila" como "una fila con `id` nulo" como falta de versión vigente (`RuntimeError("No hay versión vigente del plan <codigo>")`), para servir con cualquiera de las dos formas que use la Tarea 4.

- [ ] **Step 1: Escribir las pruebas que fallan**

Todas las pruebas de base usan `entorno_c6` (una base desechable por prueba, porque varias agregan versiones de `plan`). `S` es `sesion_de_empresa(entorno_c6.motores.api, empresa.contexto())`. `GRATIS` y `PAGO` son los valores de `apps/api/migraciones/datos/20261101_referencia/planes.json`.

```python
# apps/api/pruebas/planes/test_c6.py
@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-060.CA1", "RF-PLAT-060.CA3")
async def test_catalogo_de_dos_planes_con_sus_valores_iniciales(entorno_c6) -> None:
    assert contar(entorno_c6.base, "SELECT count(DISTINCT codigo) FROM abasto.plan") == 2
    empresa = crear_empresa_c6(entorno_c6.base)
    async with S(empresa) as s:
        efectivo = await plan_efectivo(s)
    assert (efectivo.codigo, dict(efectivo.limites)) == ("gratis", {ClaveLimite.LIMITE_SUCURSALES: 1, ClaveLimite.LIMITE_USUARIOS: 2, ClaveLimite.LIMITE_PRODUCTOS: 5000, ClaveLimite.IA_TOPE_MENSUAL_USD: Decimal("2.00")})
    assert {c for c, v in efectivo.funciones.items() if v} == {ClaveFuncion.ONBOARDING_CONVERSACIONAL}
    pago = crear_empresa_c6(entorno_c6.base, solicitud="integrando")
    async with S(pago) as s:
        efectivo = await plan_efectivo(s)
    assert (efectivo.limites[ClaveLimite.LIMITE_SUCURSALES], efectivo.limites[ClaveLimite.LIMITE_USUARIOS], efectivo.limites[ClaveLimite.LIMITE_PRODUCTOS], efectivo.limites[ClaveLimite.IA_TOPE_MENSUAL_USD]) == (16, 30, 50000, Decimal("30.00"))
    assert {c for c, v in efectivo.funciones.items() if v} == {ClaveFuncion.RED_MULTISUCURSAL, ClaveFuncion.ABASTIN_PERMANENTE}
    assert contar(entorno_c6.base, "SELECT count(*) FROM abasto.plan WHERE codigo = 'gratis' AND precio_mensual_clp = 0") == 1
    assert contar(entorno_c6.base, "SELECT count(*) FROM abasto.plan WHERE codigo = 'pago' AND precio_mensual_clp IS NULL") == 1

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-060.CA2")
async def test_version_vigente_es_la_mayor_no_futura(entorno_c6) -> None:
    empresa = crear_empresa_c6(entorno_c6.base)
    nueva_version_de_plan(entorno_c6.base, "gratis", vigente_desde=ahora() + timedelta(days=1), limite_usuarios=9)
    async with S(empresa) as s:
        assert await limite(s, ClaveLimite.LIMITE_USUARIOS) == 2
    nueva_version_de_plan(entorno_c6.base, "gratis", vigente_desde=ahora() - timedelta(minutes=1), limite_usuarios=4)
    async with S(empresa) as s:
        assert await limite(s, ClaveLimite.LIMITE_USUARIOS) == 4

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-061.CA2", "RF-API-007.CA2")
async def test_limite_usa_limites_propios_sobre_el_plan(entorno_c6) -> None:
    empresa = crear_empresa_c6(entorno_c6.base, limites_propios={"limite_sucursales": 3})
    async with S(empresa) as s:
        assert (await limite(s, ClaveLimite.LIMITE_SUCURSALES), await limite(s, ClaveLimite.LIMITE_USUARIOS)) == (3, 2)

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-061.CA3")
async def test_funcion_sale_de_la_version_vigente_y_no_del_plan_id(entorno_c6) -> None:
    empresa = crear_empresa_c6(entorno_c6.base)          # su plan_asignado.plan_id es la versión inicial
    async with S(empresa) as s:
        assert await funcion_habilitada(s, ClaveFuncion.RED_MULTISUCURSAL) is False
    nueva_version_de_plan(entorno_c6.base, "gratis", vigente_desde=ahora() - timedelta(minutes=1), red_multisucursal=True)
    async with S(empresa) as s:
        assert await funcion_habilitada(s, ClaveFuncion.RED_MULTISUCURSAL) is True
        with pytest.raises(ErrorAbasto) as error:
            await exigir_funcion(s, ClaveFuncion.CONECTORES)
    assert (error.value.codigo, error.value.detalle) == (CodigoError.FUNCION_NO_HABILITADA, {"funcion": "conectores"})

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-061.CA5", "RF-API-007.CA2")
async def test_integrando_responde_con_pago_sin_cambiar_el_plan_asignado(entorno_c6) -> None:
    empresa = crear_empresa_c6(entorno_c6.base, limites_propios={"limite_usuarios": 5}, solicitud="integrando")
    async with S(empresa) as s:
        efectivo = await plan_efectivo(s)
        assert (efectivo.codigo, efectivo.codigo_asignado, efectivo.por_integracion) == ("pago", "gratis", True)
        assert (await funcion_habilitada(s, ClaveFuncion.RED_MULTISUCURSAL), await limite(s, ClaveLimite.LIMITE_SUCURSALES), await limite(s, ClaveLimite.LIMITE_USUARIOS)) == (True, 16, 5)
    assert contar(entorno_c6.base, "SELECT count(*) FROM abasto.plan_asignado WHERE empresa_id = %s AND hasta IS NULL", empresa.id) == 1
    pasar_solicitud_a(entorno_c6.base, empresa.solicitud_id, "descartada")
    async with S(empresa) as s:
        assert (await funcion_habilitada(s, ClaveFuncion.RED_MULTISUCURSAL), await limite(s, ClaveLimite.LIMITE_SUCURSALES)) == (False, 1)

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-061.CA7")
async def test_sin_plan_asignado_responde_gratis_y_va_al_monitoreo(entorno_c6, eventos_sentry) -> None:
    empresa = crear_empresa_c6(entorno_c6.base, sin_plan_asignado=True, limites_propios=None)
    async with S(empresa) as s:
        assert ((await plan_efectivo(s)).codigo, await limite(s, ClaveLimite.LIMITE_USUARIOS)) == ("gratis", 2)
    sentry_sdk.flush()
    assert [e["exception"]["values"][0]["type"] for e in eventos_sentry] == ["PlanAsignadoFaltante"]
    assert eventos_sentry[0]["tags"]["empresa_id"] == str(empresa.id)

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-061.CA1")
async def test_un_plan_asignado_vigente_y_el_cambio_cierra_el_anterior(entorno_c6) -> None:
    empresa = crear_empresa_c6(entorno_c6.base)
    async with S(empresa) as s:
        nuevo = await asignar_plan(s, empresa.id, "gratis", "Límite propio de prueba", limites_propios={"limite_usuarios": 4})
    filas = filas_de(entorno_c6.base, "SELECT id, hasta IS NULL, motivo FROM abasto.plan_asignado WHERE empresa_id = %s ORDER BY desde", empresa.id)
    assert [(f[1], f[2]) for f in filas][-1] == (True, "Límite propio de prueba") and filas[-1][0] == nuevo
    assert sum(1 for f in filas if f[1]) == 1
    with pytest.raises(psycopg.errors.UniqueViolation):
        insertar_plan_asignado_vigente(entorno_c6.base, empresa)   # segundo vigente: 23505

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-061.CA8", "RNF-PLAT-001.CA2")
async def test_cambios_rigen_en_la_consulta_siguiente_sin_cache(entorno_c6) -> None:
    empresa = crear_empresa_c6(entorno_c6.base)
    async with S(empresa) as s:
        assert await limite(s, ClaveLimite.LIMITE_SUCURSALES) == 1
    cambiar_limites_propios(entorno_c6.base, empresa, {"limite_sucursales": 3})   # sin llamar a nada de planes.py
    async with S(empresa) as s:
        assert await limite(s, ClaveLimite.LIMITE_SUCURSALES) == 3
    fuente = (RAIZ_REPO / "apps/api/src/abasto_api/planes.py").read_text(encoding="utf-8")
    assert not any(t in fuente for t in ("lru_cache", "functools.cache", "@cache", "TTLCache", "_cache"))

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-062.CA1")
async def test_uso_de_sucursales(entorno_c6) -> None:
    empresa = crear_empresa_c6(entorno_c6.base, limites_propios={"limite_sucursales": 5})
    agregar_sucursal(entorno_c6.base, empresa, rol="bodega_central")
    agregar_sucursal(entorno_c6.base, empresa, activa=False)
    agregar_sucursal(entorno_c6.base, empresa, eliminada=True)
    async with S(empresa) as s:
        assert await uso(s, ClaveLimite.LIMITE_SUCURSALES) == 2   # la principal y la bodega central

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-062.CA2", "RF-PLAT-061.CA4")
async def test_uso_de_usuarios(entorno_c6) -> None:
    empresa = crear_empresa_c6(entorno_c6.base, limites_propios={"limite_usuarios": 10})   # 1 Administrador activo
    agregar_membresia(entorno_c6.base, empresa, rol="comprador")
    agregar_membresia(entorno_c6.base, empresa, rol="comprador", estado="desactivada")
    agregar_invitacion(entorno_c6.base, empresa)                                          # pendiente y vigente
    agregar_invitacion(entorno_c6.base, empresa, vence_en=ahora() - timedelta(seconds=1)) # pendiente pero vencida
    agregar_invitacion(entorno_c6.base, empresa, estado="revocada")
    crear_usuario(entorno_c6.base, "soporte@abasto.test", es_super_admin=True)
    agregar_acceso_soporte(entorno_c6.base, empresa)
    async with S(empresa) as s:
        assert await uso(s, ClaveLimite.LIMITE_USUARIOS) == 3
        agregar_invitacion(entorno_c6.base, empresa)
        assert await uso(s, ClaveLimite.LIMITE_USUARIOS) == 4   # en el momento de la consulta (READ COMMITTED)

@pytest.mark.bd
async def test_productos_e_ia_cuentan_cero_en_b1(entorno_c6) -> None:   # D32: B3 y B7 registran su contador
    empresa = crear_empresa_c6(entorno_c6.base)
    async with S(empresa) as s:
        assert (await uso(s, ClaveLimite.LIMITE_PRODUCTOS), await uso(s, ClaveLimite.IA_TOPE_MENSUAL_USD)) == (0, 0)
    assert CONTADORES[ClaveLimite.LIMITE_PRODUCTOS] is contador_cero
    with pytest.raises(ValueError, match="ya tiene contador"):
        registrar_contador(ClaveLimite.LIMITE_USUARIOS, contador_cero)

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-063.CA1")
async def test_verificar_cupo_suma_n(entorno_c6) -> None:
    empresa = crear_empresa_c6(entorno_c6.base)   # usuarios: uso 1, límite 2
    async with S(empresa) as s:
        with pytest.raises(ErrorAbasto) as error:
            await verificar_cupo(s, ClaveLimite.LIMITE_USUARIOS, 2)
        await verificar_cupo(s, ClaveLimite.LIMITE_USUARIOS, 1)
    assert (error.value.codigo, error.value.detalle) == (CodigoError.LIMITE_PLAN_EXCEDIDO, {"clave": "limite_usuarios", "limite": 2, "uso": 1})
    with pytest.raises(ValueError):
        async with S(empresa) as s:
            await verificar_cupo(s, ClaveLimite.IA_TOPE_MENSUAL_USD, 1)

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-063.CA5")
async def test_limite_alcanzado_se_avisa_una_vez_hasta_volver_bajo(entorno_c6) -> None:
    empresa = crear_empresa_c6(entorno_c6.base, administradores=2, limites_propios={"limite_usuarios": 3})   # uso 2
    otro = empresa.administradores[1]
    avisos = lambda: contar(entorno_c6.base, "SELECT count(*) FROM abasto.notificacion WHERE evento = 'empresa.limite_alcanzado' AND usuario_id = %s", otro)
    causante = lambda: contar(entorno_c6.base, "SELECT count(*) FROM abasto.notificacion WHERE evento = 'empresa.limite_alcanzado' AND usuario_id = %s", empresa.administradores[0])
    invitacion = await invitar_con_cupo(entorno_c6, empresa, "comprador1@abasto.test")      # uso 3 = límite: cruza
    assert (avisos(), causante()) == (1, 0)
    with pytest.raises(ErrorAbasto):
        await invitar_con_cupo(entorno_c6, empresa, "comprador2@abasto.test")              # ya en el límite: 409, sin aviso
    assert avisos() == 1
    revocar(entorno_c6.base, invitacion)                                                     # vuelve bajo el límite
    await invitar_con_cupo(entorno_c6, empresa, "comprador3@abasto.test")                   # cruza otra vez
    assert avisos() == 2
    texto = filas_de(entorno_c6.base, "SELECT texto FROM abasto.notificacion WHERE usuario_id = %s ORDER BY creado_en LIMIT 1", otro)[0][0]
    assert texto == "Tu empresa llegó al límite de usuarios de su plan: 3 de 3."

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-063.CA6")
async def test_llegar_o_pasar_el_limite_no_borra_ni_esconde(entorno_c6) -> None:
    empresa = crear_empresa_c6(entorno_c6.base)
    agregar_membresia(entorno_c6.base, empresa, rol="comprador")                 # uso 2 = límite 2
    cambiar_limites_propios(entorno_c6.base, empresa, {"limite_usuarios": 1})    # queda sobre el límite
    antes = filas_de(entorno_c6.base, "SELECT id, estado FROM abasto.membresia WHERE empresa_id = %s ORDER BY id", empresa.id)
    async with S(empresa) as s:
        assert (await uso(s, ClaveLimite.LIMITE_USUARIOS), await limite(s, ClaveLimite.LIMITE_USUARIOS)) == (2, 1)
        with pytest.raises(ErrorAbasto) as error:
            await verificar_cupo(s, ClaveLimite.LIMITE_USUARIOS, 1)
        assert error.value.detalle == {"clave": "limite_usuarios", "limite": 1, "uso": 2}
        assert len((await s.execute(text("SELECT id FROM abasto.membresia"))).all()) == 2   # el Administrador las sigue viendo
    assert filas_de(entorno_c6.base, "SELECT id, estado FROM abasto.membresia WHERE empresa_id = %s ORDER BY id", empresa.id) == antes

@pytest.mark.bd
async def test_uso_exige_un_contexto_que_vea_toda_la_empresa(entorno_c6) -> None:   # decisión T9-2
    empresa = crear_empresa_c6(entorno_c6.base)
    encargado = agregar_membresia(entorno_c6.base, empresa, rol="encargado_sucursal")
    async with sesion_de_empresa(entorno_c6.motores.api, empresa.contexto(encargado, "encargado_sucursal", (empresa.sucursal_principal_id,))) as s:
        with pytest.raises(UsoNoDisponible):
            await uso(s, ClaveLimite.LIMITE_SUCURSALES)
        assert (await resumen_c6(s)).uso is None
```

`invitar_con_cupo(entorno, empresa, correo)` abre `S(empresa)`, llama a `verificar_cupo(s, LIMITE_USUARIOS, 1)` e inserta la invitación pendiente; `revocar(base, id)` la pasa a `revocada` con `base.admin`.

```python
# apps/api/pruebas/planes/test_cupo_concurrente.py
PAUSA_CARRERA_SEGUNDOS = 0.2   # entre contar y escribir: sin bloqueo, la otra transacción cuenta en ese lapso

async def _invitar(entorno, empresa, correo: str, barrera: asyncio.Barrier) -> int:
    async with sesion_de_empresa(entorno.motores.api, empresa.contexto()) as s:
        pid = (await s.execute(text("SELECT pg_backend_pid()"))).scalar_one()
        entorno.pids.append(pid)   # antes de la barrera: queda aunque esta transacción termine en 409
        await barrera.wait()
        await verificar_cupo(s, ClaveLimite.LIMITE_USUARIOS, 1)
        await asyncio.sleep(PAUSA_CARRERA_SEGUNDOS)
        await s.execute(text(INSERTAR_INVITACION), {"correo": correo})
    return pid

@pytest.mark.bd
@pytest.mark.criterio("RNF-PLAT-002.CA1", "RF-API-007.CA3")
async def test_dos_invitaciones_a_la_vez_en_el_limite(entorno_c6) -> None:
    empresa = crear_empresa_c6(entorno_c6.base)   # uso 1 = límite 2 − 1
    barrera = asyncio.Barrier(2)
    resultados = await asyncio.gather(_invitar(entorno_c6, empresa, "uno@abasto.test", barrera), _invitar(entorno_c6, empresa, "dos@abasto.test", barrera), return_exceptions=True)
    pids = [r for r in resultados if isinstance(r, int)]
    errores = [r for r in resultados if isinstance(r, ErrorAbasto)]
    assert len(pids) == 1 and len(errores) == 1
    assert (errores[0].codigo, errores[0].detalle) == (CodigoError.LIMITE_PLAN_EXCEDIDO, {"clave": "limite_usuarios", "limite": 2, "uso": 2})
    assert contar(entorno_c6.base, "SELECT count(*) FROM abasto.invitacion WHERE empresa_id = %s AND estado = 'pendiente'", empresa.id) == 1
    assert len(set(entorno_c6.pids)) == 2   # dos conexiones reales del pool, no una compartida

@pytest.mark.bd
@pytest.mark.criterio("RF-API-007.CA3")
async def test_sin_bloqueo_la_carrera_deja_pasar_las_dos(entorno_c6, monkeypatch) -> None:
    # Control de la prueba anterior: sin el FOR UPDATE las dos pasan, así que la anterior sí mide el bloqueo.
    monkeypatch.setattr(planes, "_bloquear_fila_de_cupo", _sin_bloqueo)
    empresa = crear_empresa_c6(entorno_c6.base)
    barrera = asyncio.Barrier(2)
    resultados = await asyncio.gather(_invitar(entorno_c6, empresa, "uno@abasto.test", barrera), _invitar(entorno_c6, empresa, "dos@abasto.test", barrera), return_exceptions=True)
    assert all(isinstance(r, int) for r in resultados)
    assert contar(entorno_c6.base, "SELECT count(*) FROM abasto.invitacion WHERE empresa_id = %s AND estado = 'pendiente'", empresa.id) == 2
```

`entorno_c6.pids` es una lista vacía por prueba; el pool de la API tiene `bd_pool_api_max` = 10, así que dos sesiones abiertas a la vez toman dos conexiones. `INSERTAR_INVITACION` inserta una invitación `comprador` pendiente con `vence_en = now() + interval '7 days'` y un `token_hash` aleatorio, con `empresa_id = app.empresa_actual()`.

```python
# apps/api/pruebas/api/test_c6_http.py
@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-063.CA1")
def test_limite_excedido_responde_409_con_detalle(cliente_c6, entorno_c6) -> None:
    empresa = crear_empresa_c6(entorno_c6.base); agregar_membresia(entorno_c6.base, empresa)   # uso 2 = límite 2
    r = cliente_c6.post("/api/v1/pruebas_c6/invitaciones", json={"correo": "tercero@abasto.test"}, headers={**cabeceras_de(cliente_c6.emisor, empresa.administradores[0], empresa.id), "Idempotency-Key": str(uuid4())})
    assert r.status_code == 409
    assert r.json()["error"] | {"traza_id": None} == {"codigo": "LIMITE_PLAN_EXCEDIDO", "mensaje": "Tu plan permite hasta 2 usuarios y ya tienes 2, contando las invitaciones pendientes.", "detalle": {"clave": "limite_usuarios", "limite": 2, "uso": 2}, "campos": [], "traza_id": None}

@pytest.mark.bd
@pytest.mark.criterio("RNF-PLAT-001.CA1", "RF-PLAT-061.CA8")
def test_subir_el_limite_de_gratis_rige_en_la_peticion_siguiente(cliente_c6, entorno_c6) -> None:
    empresa = crear_empresa_c6(entorno_c6.base); agregar_membresia(entorno_c6.base, empresa)   # Gratis sin límite propio, uso 2
    cab = cabeceras_de(cliente_c6.emisor, empresa.administradores[0], empresa.id)
    assert cliente_c6.post("/api/v1/pruebas_c6/invitaciones", json={"correo": "tercero@abasto.test"}, headers={**cab, "Idempotency-Key": str(uuid4())}).status_code == 409
    nueva_version_de_plan(entorno_c6.base, "gratis", vigente_desde=ahora() - timedelta(seconds=1), limite_usuarios=3)   # lo que hace el panel (B2)
    assert cliente_c6.get("/api/v1/pruebas_c6/estado", headers=cab).json()["limites"]["limite_usuarios"] == 3
    assert cliente_c6.post("/api/v1/pruebas_c6/invitaciones", json={"correo": "tercero@abasto.test"}, headers={**cab, "Idempotency-Key": str(uuid4())}).status_code == 201
```

```python
# apps/api/pruebas/api/test_idempotencia.py — `cab` = cabeceras del primer Administrador de una empresa Gratis nueva
@pytest.mark.bd
@pytest.mark.criterio("RF-API-005.CA1")
@pytest.mark.parametrize("clave", [None, "no-es-un-uuid"])
def test_sin_clave_o_clave_no_uuid_428(cliente_c6, cab, clave) -> None:
    r = cliente_c6.post("/api/v1/pruebas_c6/contador", json={}, headers=cab | ({"Idempotency-Key": clave} if clave else {}))
    assert (r.status_code, r.json()["error"]["codigo"]) == (428, "IDEMPOTENCIA_REQUERIDA")
    assert VECES == {}

@pytest.mark.bd
@pytest.mark.criterio("RF-API-005.CA2")
def test_clave_nueva_ejecuta_y_queda_completada(cliente_c6, cab, entorno_c6) -> None:
    clave = str(uuid4())
    r = cliente_c6.post("/api/v1/pruebas_c6/contador", json={"a": 1}, headers=cab | {"Idempotency-Key": clave})
    assert (r.status_code, r.json(), "Idempotency-Replayed" in r.headers) == (201, {"veces": 1}, False)
    fila = filas_de(entorno_c6.base, "SELECT estado, codigo_http, respuesta, metodo, ruta, vence_en - creado_en FROM abasto.clave_idempotencia WHERE clave = %s", clave)[0]
    assert fila == ("completada", 201, {"veces": 1}, "POST", "/api/v1/pruebas_c6/contador", timedelta(hours=24))

@pytest.mark.bd
@pytest.mark.criterio("RF-API-005.CA3")
def test_repeticion_devuelve_lo_guardado_sin_repetir_el_efecto(cliente_c6, cab) -> None:
    clave = str(uuid4())
    primera = cliente_c6.post("/api/v1/pruebas_c6/contador", json={"b": [2, 1], "a": 1}, headers=cab | {"Idempotency-Key": clave})
    segunda = cliente_c6.post("/api/v1/pruebas_c6/contador", content=b'{"a": 1, "b": [2, 1]}', headers=cab | {"Idempotency-Key": clave, "Content-Type": "application/json"})
    assert (segunda.status_code, segunda.json(), segunda.headers["Idempotency-Replayed"]) == (201, primera.json(), "true")
    assert sum(VECES.values()) == 1
    r = cliente_c6.post("/api/v1/pruebas_c6/invitaciones", json={"correo": "x@abasto.test"}, headers=cab | {"Idempotency-Key": (k := str(uuid4()))})
    repetida = cliente_c6.post("/api/v1/pruebas_c6/invitaciones", json={"correo": "x@abasto.test"}, headers=cab | {"Idempotency-Key": k})
    assert (repetida.status_code, repetida.headers["ETag"]) == (201, r.headers["ETag"])

@pytest.mark.bd
@pytest.mark.criterio("RF-API-005.CA4")
@pytest.mark.parametrize(("ruta", "cuerpo"), [("/api/v1/pruebas_c6/contador_que_falla", {"a": 1}), ("/api/v1/pruebas_c6/contador", {"a": 2})])
def test_misma_clave_con_otra_ruta_u_otro_cuerpo_422(cliente_c6, cab, ruta, cuerpo) -> None:
    clave = str(uuid4())
    assert cliente_c6.post("/api/v1/pruebas_c6/contador", json={"a": 1}, headers=cab | {"Idempotency-Key": clave}).status_code == 201
    r = cliente_c6.post(ruta, json=cuerpo, headers=cab | {"Idempotency-Key": clave})
    assert (r.status_code, r.json()["error"]["codigo"], sum(VECES.values())) == (422, "IDEMPOTENCIA_CONFLICTO", 1)

@pytest.mark.bd
@pytest.mark.criterio("RF-API-005.CA4")
def test_clave_en_curso_409_con_retry_after(cliente_c6, cab, entorno_c6, empresa_de_cab) -> None:
    clave = str(uuid4())
    insertar_clave(entorno_c6.base, empresa_de_cab, empresa_de_cab.administradores[0], clave, estado="en_curso", ruta="/api/v1/pruebas_c6/contador", hash_cuerpo=hash_de_solicitud(b'{"a":1}', None))
    r = cliente_c6.post("/api/v1/pruebas_c6/contador", json={"a": 1}, headers=cab | {"Idempotency-Key": clave})
    assert (r.status_code, r.json()["error"]["codigo"], r.headers["Retry-After"], VECES) == (409, "IDEMPOTENCIA_EN_CURSO", "30", {})

@pytest.mark.bd
@pytest.mark.criterio("RF-API-005.CA2")
def test_5xx_borra_la_clave_y_el_reintento_ejecuta(cliente_c6_sin_relanzar, cab, entorno_c6) -> None:
    clave = str(uuid4())
    assert cliente_c6_sin_relanzar.post("/api/v1/pruebas_c6/contador_que_falla", json={}, headers=cab | {"Idempotency-Key": clave}).status_code == 500
    assert contar(entorno_c6.base, "SELECT count(*) FROM abasto.clave_idempotencia WHERE clave = %s", clave) == 0
    r = cliente_c6_sin_relanzar.post("/api/v1/pruebas_c6/contador_que_falla", json={}, headers=cab | {"Idempotency-Key": clave})
    assert (r.status_code, "Idempotency-Replayed" in r.headers) == (201, False)

@pytest.mark.bd
@pytest.mark.criterio("RF-API-005.CA6")
def test_clave_nueva_no_salta_el_control_de_estado(cliente_c6, cab, invitacion_pendiente) -> None:
    ruta = f"/api/v1/pruebas_c6/invitaciones/{invitacion_pendiente.id}/revocar"
    assert cliente_c6.post(ruta, headers=cab | {"Idempotency-Key": str(uuid4()), "If-Match": '"1"'}).status_code == 200
    r = cliente_c6.post(ruta, headers=cab | {"Idempotency-Key": str(uuid4()), "If-Match": '"2"'})
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (409, "TRANSICION_NO_PERMITIDA", {"estado_actual": "revocada", "accion": "revocar"})

@pytest.mark.bd
@pytest.mark.criterio("RF-API-005.CA3")
def test_la_misma_clave_de_otro_usuario_no_choca(cliente_c6, cab, cab_otro_usuario) -> None:
    clave = str(uuid4())
    assert cliente_c6.post("/api/v1/pruebas_c6/contador", json={}, headers=cab | {"Idempotency-Key": clave}).json() == {"veces": 1}
    r = cliente_c6.post("/api/v1/pruebas_c6/contador", json={}, headers=cab_otro_usuario | {"Idempotency-Key": clave})
    assert (r.status_code, r.json(), "Idempotency-Replayed" in r.headers) == (201, {"veces": 2}, False)

@pytest.mark.bd
def test_clave_vencida_se_trata_como_nueva(cliente_c6, cab, entorno_c6, empresa_de_cab) -> None:   # decisión T9-4; la purga es de B3
    clave = str(uuid4())
    insertar_clave(entorno_c6.base, empresa_de_cab, empresa_de_cab.administradores[0], clave, estado="completada", ruta="/api/v1/pruebas_c6/contador", hash_cuerpo=hash_de_solicitud(b"{}", None), vence_en=ahora() - timedelta(seconds=1))
    assert cliente_c6.post("/api/v1/pruebas_c6/contador", json={}, headers=cab | {"Idempotency-Key": clave}).json() == {"veces": 1}
```

`VECES` es el contador en memoria de `utiles_rutas_c6.py`, que una fixture `autouse` del archivo vacía antes de cada prueba. `cab_otro_usuario` son las cabeceras del segundo Administrador de la misma empresa; `invitacion_pendiente` la crea `agregar_invitacion` (`revision` = 1).

```python
# apps/api/pruebas/api/test_revision_fila.py
@pytest.mark.bd
@pytest.mark.criterio("RF-API-006.CA1")
def test_salida_editable_trae_revision_y_etag(cliente_c6, cab, empresa_de_cab) -> None:
    r = cliente_c6.patch(f"/api/v1/pruebas_c6/sucursales/{empresa_de_cab.sucursal_principal_id}", json={"nombre": "Casa Matriz"}, headers=cab | {"If-Match": '"1"'})
    assert (r.status_code, r.json()["revision"], r.headers["ETag"]) == (200, 2, '"2"')

@pytest.mark.bd
@pytest.mark.criterio("RF-API-006.CA2")
@pytest.mark.parametrize("if_match", [None, "W/\"1\"", "*"])
def test_sin_if_match_utilizable_428(cliente_c6, cab, empresa_de_cab, entorno_c6, if_match) -> None:
    r = cliente_c6.patch(f"/api/v1/pruebas_c6/sucursales/{empresa_de_cab.sucursal_principal_id}", json={"nombre": "Otra"}, headers=cab | ({"If-Match": if_match} if if_match else {}))
    assert (r.status_code, r.json()["error"]["codigo"]) == (428, "REVISION_REQUERIDA")
    assert contar(entorno_c6.base, "SELECT revision FROM abasto.sucursal WHERE id = %s", empresa_de_cab.sucursal_principal_id) == 1

@pytest.mark.bd
@pytest.mark.criterio("RF-API-006.CA3")
def test_revision_vieja_412_sin_cambiar_nada(cliente_c6, cab, empresa_de_cab, entorno_c6) -> None:
    ruta = f"/api/v1/pruebas_c6/sucursales/{empresa_de_cab.sucursal_principal_id}"
    assert cliente_c6.patch(ruta, json={"nombre": "Primera"}, headers=cab | {"If-Match": '"1"'}).status_code == 200
    r = cliente_c6.patch(ruta, json={"nombre": "Segunda"}, headers=cab | {"If-Match": '"1"'})
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (412, "REVISION_DESACTUALIZADA", {"revision_actual": 2})
    assert filas_de(entorno_c6.base, "SELECT nombre, revision FROM abasto.sucursal WHERE id = %s", empresa_de_cab.sucursal_principal_id) == [("Primera", 2)]

@pytest.mark.bd
@pytest.mark.criterio("RF-API-006.CA3")
async def test_dos_escrituras_con_la_misma_revision(entorno_c6) -> None:
    empresa = crear_empresa_c6(entorno_c6.base)
    async def escribir(nombre: str, barrera: asyncio.Barrier) -> object:
        async with sesion_de_empresa(entorno_c6.motores.api, empresa.contexto()) as s:
            await barrera.wait()
            return await actualizar_con_revision(s, Sucursal.__table__, empresa.sucursal_principal_id, 1, {"nombre": nombre})
    barrera = asyncio.Barrier(2)
    resultados = await asyncio.gather(escribir("A", barrera), escribir("B", barrera), return_exceptions=True)
    errores = [r for r in resultados if isinstance(r, ErrorAbasto)]
    assert len(errores) == 1 and (errores[0].codigo, errores[0].detalle) == (CodigoError.REVISION_DESACTUALIZADA, {"revision_actual": 2})

@pytest.mark.bd
def test_revision_se_compara_antes_que_el_estado(cliente_c6, cab, invitacion_pendiente) -> None:   # 412 antes de 409 (RF-API-007.CA1, Tarea 8)
    ruta = f"/api/v1/pruebas_c6/invitaciones/{invitacion_pendiente.id}/revocar"
    cliente_c6.post(ruta, headers=cab | {"Idempotency-Key": str(uuid4()), "If-Match": '"1"'})
    assert cliente_c6.post(ruta, headers=cab | {"Idempotency-Key": str(uuid4()), "If-Match": '"1"'}).status_code == 412
```

```python
# apps/api/pruebas/calidad/test_controles_por_ruta.py — `app_con_pruebas` es crear_aplicacion(config_pruebas) con enrutador_de_prueba
@pytest.mark.criterio("RF-API-006.CA2")
def test_rutas_de_escritura_exigen_if_match_salvo_preferencias(app_con_pruebas) -> None:
    assert SIN_IF_MATCH == excepciones_de_if_match_en_07(RUTAS_CAPITULOS["07"])   # == {("PUT", "/api/v1/preferencias_aviso")}
    faltan = [(m, r) for m, r, deps in rutas_de(app_con_pruebas) if m in {"PATCH", "PUT", "DELETE"} and (m, r) not in SIN_IF_MATCH and exigir_if_match not in deps]
    assert faltan == []

@pytest.mark.criterio("RF-API-005.CA1", "RF-API-006.CA2")
def test_rutas_marcadas_idem_y_rev_en_07_las_exigen(app_con_pruebas) -> None:
    mapa = controles_de_07(RUTAS_CAPITULOS["07"])   # {("POST", "/api/v1/invitaciones/{}/revocar"): {"Idem", "Rev"}, ...}
    assert len(mapa) >= 40 and mapa[("POST", "/api/v1/membresias/{}/activar")] == {"Idem", "Rev"}
    for metodo, ruta, deps in rutas_de(app_con_pruebas):
        pedidos = mapa.get((metodo, normalizar(ruta)), set())
        assert ("Idem" not in pedidos or any(getattr(d, "es_control_idempotencia", False) for d in deps)), (metodo, ruta)
        assert ("Rev" not in pedidos or exigir_if_match in deps), (metodo, ruta)

@pytest.mark.criterio("RF-API-006.CA1")
def test_salidas_editables_usan_respuesta_editable(app_con_pruebas) -> None:
    editables = [r for r in app_con_pruebas.routes if isinstance(r, APIRoute) and isinstance(r.response_model, type) and issubclass(r.response_model, ModeloEditable)]
    assert editables and all(r.response_class is RespuestaEditable for r in editables)

def test_if_match_va_antes_que_la_idempotencia(app_con_pruebas) -> None:   # una 428 de If-Match no deja una clave guardada
    for _metodo, ruta, deps in rutas_de(app_con_pruebas):
        if exigir_if_match in deps and any(getattr(d, "es_control_idempotencia", False) for d in deps):
            assert deps.index(exigir_if_match) < next(i for i, d in enumerate(deps) if getattr(d, "es_control_idempotencia", False)), ruta
```

`rutas_de(app)` devuelve `(método, ruta, [dependencias en orden])` de cada `APIRoute`, aplanando `route.dependant.dependencies`. `controles_de_07` lee las tablas de §3.12 (desde `#### RF-API-008`) cuya última columna es "Control" y normaliza `{...}` a `{}`; `excepciones_de_if_match_en_07` toma de RF-API-006.CA2 las rutas que siguen a "se exceptúa". Estas pruebas recorren las rutas que existan: las de las Tareas 10 a 13 quedan cubiertas al unirse.

```python
# apps/api/pruebas/calidad/test_c6_estatico.py
@pytest.mark.criterio("RF-API-007.CA2", "RF-PLAT-061.CA6")
def test_nadie_lee_el_plan_fuera_de_c6(tmp_path: Path) -> None:
    assert usos_de_plan_fuera_de_c6(RAIZ_REPO / "apps/api/src/abasto_api") == []
    (tmp_path / "x.py").write_text('from abasto_api.modelos.plataforma import Plan\nq = "SELECT * FROM abasto.plan_asignado"\nif codigo == "pago":\n    pass\n', encoding="utf-8")
    assert usos_de_plan_fuera_de_c6(tmp_path) == [("x.py", 1), ("x.py", 2), ("x.py", 3)]

@pytest.mark.criterio("RF-API-007.CA6")
def test_limites_y_funciones_solo_donde_dice_07(tmp_path: Path) -> None:
    lugares = lugares_de_07(RUTAS_CAPITULOS["07"])   # clave → módulos de rutas, de la tabla "Dónde se comprueba cada límite o función"
    assert lugares["limite_sucursales"] == {"rutas/sucursales.py"} and lugares["limite_usuarios"] == {"rutas/invitaciones.py", "rutas/membresias.py"}
    for archivo, clave in llamadas_a_verificar_cupo(RAIZ_REPO / "apps/api/src/abasto_api"):
        assert archivo == "planes.py" or archivo in lugares[clave], (archivo, clave)
    (tmp_path / "rutas").mkdir(); (tmp_path / "rutas/empresa.py").write_text("await verificar_cupo(s, ClaveLimite.LIMITE_USUARIOS, 1)\n", encoding="utf-8")
    assert llamadas_a_verificar_cupo(tmp_path) == [("rutas/empresa.py", "limite_usuarios")]
```

`lugares_de_07` lleva cada ruta de la tabla a su módulo por el primer segmento después de `/api/v1/` (`/api/v1/membresias/{id}/activar` → `rutas/membresias.py`) y cada trabajo a `trabajos/<nombre>.py` (`cargas.procesar` → `trabajos/cargas.py`).

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/planes apps/api/pruebas/api/test_c6_http.py apps/api/pruebas/api/test_idempotencia.py apps/api/pruebas/api/test_revision_fila.py apps/api/pruebas/calidad/test_controles_por_ruta.py apps/api/pruebas/calidad/test_c6_estatico.py -v`
Expected: errores de colección `ModuleNotFoundError: No module named 'abasto_api.planes'` (y `abasto_api.idempotencia`, `abasto_api.revision_fila`), y `ImportError: cannot import name 'usos_de_plan_fuera_de_c6' from 'infra.ci.importaciones'`.

- [ ] **Step 3: Implementar C6 en `planes.py`**

`plan_efectivo(sesion)`:
1. `SELECT app.empresa_actual(), app.rol_actual()`; si la empresa es nula lanza `UsoNoDisponible("C6 exige un contexto de empresa")`.
2. `SELECT pa.id, pa.limites_propios, p.codigo FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id WHERE pa.empresa_id = app.empresa_actual() AND pa.hasta IS NULL`. El `codigo` sale de la versión con que se creó la fila; los valores salen siempre de la vigente (RF-PLAT-061.CA2 y CA3).
3. Sin fila: `capturar_excepcion(PlanAsignadoFaltante(f"La empresa {empresa_id} no tiene plan asignado vigente"))`, una línea de registro `nivel=error` con `empresa_id`, y sigue con `codigo = "gratis"` y límites propios vacíos (CA7).
4. `SELECT EXISTS (SELECT 1 FROM abasto.solicitud_plan_pago WHERE empresa_id = app.empresa_actual() AND estado = 'integrando')`; si es verdadero, el código efectivo es `pago` y `por_integracion = True` (CA5).
5. `SELECT * FROM app.plan_vigente(:codigo)`; `limites` = los cuatro de la versión, con `limites_propios[clave]` encima para las claves presentes; `funciones` = las seis de la versión (los límites propios nunca cambian una función).

Nada se guarda entre llamadas: cada función de C6 vuelve a consultar (RNF-PLAT-001.CA2, RF-PLAT-061.CA8). `funcion_habilitada` y `limite` llaman a `plan_efectivo`; `uso` comprueba el contexto (paso 1 y rol distinto de `encargado_sucursal`, decisión T9-2) y llama a `CONTADORES[clave](sesion)`:
- `limite_sucursales`: `SELECT count(*) FROM abasto.sucursal WHERE empresa_id = app.empresa_actual() AND activa AND eliminado_en IS NULL` (RF-PLAT-062.CA1).
- `limite_usuarios`: `SELECT (SELECT count(*) FROM abasto.membresia WHERE empresa_id = app.empresa_actual() AND estado = 'activa') + (SELECT count(*) FROM abasto.invitacion WHERE empresa_id = app.empresa_actual() AND estado = 'pendiente' AND vence_en > clock_timestamp())` (RF-PLAT-062.CA2: "posterior al instante de la consulta", por eso `clock_timestamp()` y no `now()`).
- `limite_productos` e `ia_tope_mensual_usd`: `contador_cero` (D32).

`verificar_cupo(sesion, clave, n)`: valida `clave in CLAVES_DE_CUPO` y `n >= 1`; `await _bloquear_fila_de_cupo(sesion)` (`SELECT id FROM abasto.plan_asignado WHERE empresa_id = app.empresa_actual() AND hasta IS NULL FOR UPDATE`; sin fila, `SELECT id FROM abasto.empresa WHERE id = app.empresa_actual() FOR UPDATE`, decisión T9-6); después lee `limite` y `uso` (en `READ COMMITTED` cada sentencia ve lo confirmado por quien soltó el bloqueo); si `uso + n > limite` lanza `ErrorAbasto(CodigoError.LIMITE_PLAN_EXCEDIDO, mensaje=<T9-9>, detalle={"clave": clave.value, "limite": limite, "uso": uso})`; si `uso < limite <= uso + n` llama a `emitir_evento(sesion, "empresa.limite_alcanzado", {"clave": clave.value, "limite": limite, "uso": uso + n, "recurso": <plural de RECURSO>, "texto": TEXTO_LIMITE_ALCANZADO.format(...), "entidad": "plan_asignado", "entidad_id": <id bloqueado>})` (decisión T9-5). Los `Decimal` del detalle salen como número JSON (Global Constraints de B0). `_bloquear_fila_de_cupo` es una función del módulo para que la prueba de control la reemplace.

`asignar_plan`: `UPDATE abasto.plan_asignado SET hasta = now() WHERE empresa_id = :empresa_id AND hasta IS NULL` y `INSERT … (empresa_id, plan_id, desde, limites_propios, …) SELECT :empresa_id, p.id, now(), :limites, … FROM app.plan_vigente(:codigo) p RETURNING id`. Si la fila cerrada se creó en la misma transacción (`desde = now()`), el CHECK `hasta > desde` la rechaza: se responde `ValueError("El plan asignado se creó en esta misma transacción")`, que nadie debe provocar.

Los textos de `ErrorAbasto` se agregan a `MENSAJE_POR_DEFECTO` en `errores/catalogo.py`:
- `IDEMPOTENCIA_REQUERIDA`: "Falta la clave de la solicitud. Vuelve a intentarlo desde la pantalla."
- `IDEMPOTENCIA_EN_CURSO`: "Tu solicitud anterior todavía se está procesando. Espera unos segundos y vuelve a intentarlo."
- `IDEMPOTENCIA_CONFLICTO`: "Esta solicitud no coincide con la anterior. Vuelve a cargar la pantalla e inténtalo de nuevo."
- `REVISION_REQUERIDA`: "Falta la versión de lo que estás editando. Vuelve a cargar la pantalla."
- `REVISION_DESACTUALIZADA`: "Alguien cambió esto mientras lo editabas. Vuelve a cargarlo para ver los cambios."
- `FUNCION_NO_HABILITADA`: "Tu plan no incluye esta función."

`LIMITE_PLAN_EXCEDIDO` y `TRANSICION_NO_PERMITIDA` no llevan texto por defecto: quien los lanza pasa el suyo.

- [ ] **Step 4: Implementar la idempotencia y la revisión**

`con_idempotencia(dependencia_contexto)` devuelve `async def control(request: Request, identidad: ContextoSolicitud | ContextoC7 = Depends(dependencia_contexto), clave: Annotated[str | None, Header(alias="Idempotency-Key")] = None) -> ClaveRegistrada`, con `control.es_control_idempotencia = True`; dentro usa `contexto = identidad.contexto if isinstance(identidad, ContextoSolicitud) else identidad` (siempre un `ContextoC7`):
1. Sin clave, o una que no es un UUID: 428 `IDEMPOTENCIA_REQUERIDA` (CA1).
2. `huella = hash_de_solicitud(await request.body(), request.headers.get("If-Match"))`: SHA-256 en hexadecimal de `json.dumps({"cuerpo": <JSON del cuerpo, o su texto si no es JSON, o None si está vacío>, "if_match": <valor o None>}, sort_keys=True, separators=(",", ":"), ensure_ascii=False)` (decisión T9-3).
3. Transacción corta propia (`sesion_de_plataforma` si `contexto.es_plataforma`, si no `sesion_de_empresa`, sobre `request.app.state.motores.api`): `horas = (await leer_claves_plataforma(motor, ["idempotencia_vigencia_horas"]))["idempotencia_vigencia_horas"]` (se lee en cada solicitud, sin caché); `INSERT INTO abasto.clave_idempotencia (empresa_id, usuario_id, clave, metodo, ruta, hash_cuerpo, estado, vence_en) VALUES (app.empresa_actual(), app.usuario_actual(), :clave, :metodo, :ruta, :huella, 'en_curso', now() + make_interval(hours => :horas)) ON CONFLICT (usuario_id, clave) DO NOTHING RETURNING id`. `ruta` es la ruta real con sus ids (`request.url.path`).
4. Sin fila nueva, lee la existente (la RLS Esp solo deja ver las del usuario): si `vence_en <= now()`, la borra y repite el paso 3 una vez; si `empresa_id`, `metodo`, `ruta` o `hash_cuerpo` difieren → 422 `IDEMPOTENCIA_CONFLICTO`; si está `en_curso` → 409 `IDEMPOTENCIA_EN_CURSO` con `reintentar_en_segundos = request.app.state.claves.api_reintento_despues_segundos`; si está `completada` → `raise RespuestaRepetida(codigo_http, respuesta)` (CA3, CA4).
5. Con fila nueva: `request.state.idempotencia = ClaveRegistrada(id, contexto)` y la devuelve.

`registrar_idempotencia(app)` registra el manejador de `RespuestaRepetida` (responde `codigo_http` y `respuesta`, con `Idempotency-Replayed: true` y el `ETag` de `respuesta["revision"]` si existe; un 204 vuelve sin cuerpo) y agrega `MiddlewareIdempotencia` antes que `GuardaDeRol`, para que sea el más interno de los middlewares propios. El middleware deja pasar la solicitud; si al responder `scope["state"]` tiene `idempotencia`, junta el inicio y el cuerpo de la respuesta, y antes de enviarlos: con estado ≥ 500, borra la fila; si no, `UPDATE … SET estado = 'completada', codigo_http = :codigo, respuesta = :cuerpo::jsonb WHERE id = :id` (cuerpo vacío → `NULL`). Si la aplicación lanza una excepción, borra la fila y la relanza. Si su propia escritura falla, registra el error, lo manda al monitoreo y envía igual la respuesta (decisión T9-4). En `errores/manejadores.py`, `respuesta_de_error` agrega `Retry-After` cuando `error.reintentar_en_segundos` no es nulo, además del caso 503 de B0. En `aplicacion.py`, `registrar_idempotencia(app)` va después de `registrar_manejadores(app, claves_iniciales)`.

`revision_fila.py`: `exigir_if_match` acepta `^"(\d+)"$` o `^\d+$` y devuelve el entero; `RespuestaEditable.render` es el de `JSONResponse`, y su `__init__` fija `self.headers["ETag"] = etag_de(content["revision"])` cuando `content` es un `Mapping` con `revision` entera. `actualizar_con_revision` arma `update(tabla).where(tabla.c.id == id_fila, tabla.c.revision == revision).values(**valores).returning(*tabla.c)`; el disparador `app.marcar_actualizacion` suma 1 a `revision` (07 RF-BD-001.CA5). Con 0 filas: `select(tabla.c.revision).where(tabla.c.id == id_fila)` → `NO_ENCONTRADO` o `comprobar_revision(actual, revision)`.

`infra/ci/importaciones.py`: `usos_de_plan_fuera_de_c6` recorre el AST de cada `.py` salvo `planes.py` y `modelos/`, y marca las importaciones de `Plan` o `PlanAsignado` desde `abasto_api.modelos…`, las constantes de texto que calzan con `\babasto\.plan\b|\bplan_asignado\b|\bapp\.plan_vigente\b` y los `ast.Compare` con una constante `"gratis"` o `"pago"`; devuelve `(archivo, línea)` ordenados. `llamadas_a_verificar_cupo` marca cada `ast.Call` a `verificar_cupo` o `exigir_funcion` y toma el atributo de su segundo argumento (`ClaveLimite.LIMITE_USUARIOS` → `"limite_usuarios"`). Ambas lanzan `FileNotFoundError` si la raíz no existe, como `importaciones_prohibidas`.

Se corrige en 07 RF-BD-019 la fila `hash_cuerpo`: "SHA-256 del cuerpo canónico y del `If-Match` (decisión T9-3 del plan B1)".

- [ ] **Step 5: Ver que pasan**

Run: `uv run pytest apps/api/pruebas/planes apps/api/pruebas/api/test_c6_http.py apps/api/pruebas/api/test_idempotencia.py apps/api/pruebas/api/test_revision_fila.py apps/api/pruebas/calidad/test_controles_por_ruta.py apps/api/pruebas/calidad/test_c6_estatico.py -v`
Expected: `43 passed`: 15 de `test_c6.py`, 2 de `test_cupo_concurrente.py`, 2 de `test_c6_http.py`, 11 de `test_idempotencia.py` (con los 2 casos de clave y los 2 de conflicto), 7 de `test_revision_fila.py` (con los 3 casos de `If-Match`), 4 de `test_controles_por_ruta.py` y 2 de `test_c6_estatico.py`. Además, la prueba de la carrera se corre 20 veces seguidas para descartar que pase por suerte (sin agregar `pytest-repeat`): `for i in $(seq 20); do uv run pytest apps/api/pruebas/planes/test_cupo_concurrente.py -k a_la_vez -q || break; done`, y se esperan 20 líneas `1 passed`.

- [ ] **Step 6: Verificación completa**

Run: `uv run python -m infra.ci.verificar_local`
Expected: las 9 verificaciones en verde. El contrato OpenAPI no cambia (`apps/api/openapi.json` igual a `main`): la tarea no agrega rutas a la aplicación real, solo al enrutador de prueba; las Tareas 10 a 13 regeneran el contrato al usar `con_idempotencia` y `exigir_if_match`. `uv run alembic -c apps/api/alembic.ini heads` muestra una sola cabeza.

- [ ] **Step 7: Commit**

```bash
git add apps/api/src/abasto_api/planes.py apps/api/src/abasto_api/idempotencia.py apps/api/src/abasto_api/revision_fila.py apps/api/src/abasto_api/errores apps/api/src/abasto_api/aplicacion.py infra/ci/importaciones.py apps/api/pruebas docs/requerimientos/07-modelo-de-datos-y-api.md
git add apps/api/migraciones/versions infra/sql/matriz_grants.csv   # solo si el Step 0 creó la revisión c6_plan_vigente
git commit -m "feat(api): límites y funciones del plan (C6), idempotencia y revisión de filas"
```

El mensaje termina con la línea de atribución que indique la sesión que crea el commit.
