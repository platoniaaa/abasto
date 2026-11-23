### Task 13: Auditoría, bandeja de avisos y barrido de permisos por ruta

**Revisión de Alembic (D43):** solo si su Step 0 lo pide (`grants_bandeja_y_preferencias`, T13-10). En la cadena, después de la 11 y antes de la 16; `down_revision` = la cabeza que da `uv run alembic -c apps/api/alembic.ini heads` justo antes de unir; si cambió al rebasar, se vuelve a apuntar `down_revision` (D43).

Cumple 06 RF-SEG-024.CA1 (`GET /api/v1/auditoria` completo y `GET /api/v1/plataforma/auditoria` con las filas de plataforma; el resumen de las acciones del super-admin en empresas con `app.auditoria_soporte_resumen` es RF-SEG-024.CA4, en "Diferidos con motivo", B2), CA3 (la respuesta de la API; que la web no muestre la opción lo cierra el menú de la Tarea 15, que sale de la misma matriz, decisión T13-8) y CA5; 01 RF-PLAT-101.CA3 (Administrador sí; Comprador y Encargado 403 `SIN_PERMISO`; el super-admin con acceso de soporte está en "Diferidos con motivo", B2); 01 RNF-PLAT-003.CA2 (con los actores de B1: Administrador, Comprador, Encargado, usuario sin empresa, super-admin sin acceso y sin sesión; Soporte L y Soporte LE llegan con el soporte, B2); 06 RF-PRU-003.CA1 y CA2 (salvo "o por el super-admin con `mfa = false`", C3, que pasa a "Diferidos con motivo" con B10, decisión T13-8); 07 RF-API-008.CA1 (las filas que construye B1 según D31) y CA6. Aporta, sin cerrarlos, a 01 RF-PLAT-101.CA1, CA2 y CA4 y a RF-PLAT-110 y RF-PLAT-111.CA2: la API entrega quién en palabras, la acción en palabras, sobre qué, los filtros, la bandeja y las preferencias; las pantallas que los muestran son de la Tarea 17.

No requiere del fundador: todo corre en el PC con datos sintéticos y sin cuentas.

Rama y worktree: `b1/t13-auditoria-avisos-y-barrido`, desde `main` con las Tareas 11 y 12 unidas.

**Files:**
- Create: `apps/api/src/abasto_api/auditoria/consulta.py`, `apps/api/src/abasto_api/avisos/bandeja.py`, `apps/api/src/abasto_api/avisos/preferencias.py`, `apps/api/src/abasto_api/esquemas/auditoria.py`, `apps/api/src/abasto_api/esquemas/avisos.py`, `apps/api/src/abasto_api/rutas/auditoria.py`, `apps/api/src/abasto_api/rutas/notificaciones.py`, `apps/api/src/abasto_api/rutas/preferencias_aviso.py`
- Create (pruebas): `apps/api/pruebas/utiles_cuentas.py`, `apps/api/pruebas/aislamiento/casos_rutas.py`, `apps/api/pruebas/aislamiento/escenario_rutas.py`
- Modify: `apps/api/src/abasto_api/rutas/plataforma.py` (`GET /auditoria` en `enrutador_de_plataforma()`); `apps/api/src/abasto_api/aplicacion.py` (incluye `auditoria.enrutador`, `notificaciones.enrutador` y `preferencias_aviso.enrutador`); `apps/api/src/abasto_api/rutas/invitaciones.py` (solo si hace falta por la decisión T13-7); `apps/api/pruebas/conftest.py` (la fixture `cuentas`, decisión T13-9); `apps/api/pruebas/cuentas/conftest.py` (deja de definir `cuentas`); `apps/api/pruebas/aislamiento/conftest.py` (fixture `escenario_rutas`); `apps/api/pruebas/utiles_especificacion.py` (`normalizar_ruta`, `roles_de_rutas_07`); `apps/api/openapi.json` y `apps/web/src/api/esquema.d.ts` (regenerados); `docs/requerimientos/07-modelo-de-datos-y-api.md` (filas de RF-API-008 y RF-API-016, Step 7)
- Modify (solo si el Step 0 lo pide): revisión nueva `apps/api/migraciones/versions/<AAAAMMDD_HHMM>_<rev>_grants_bandeja_y_preferencias.py` al final de la cadena e `infra/sql/matriz_grants.csv`
- Test: `apps/api/pruebas/auditoria/test_consulta_auditoria.py`, `apps/api/pruebas/avisos/test_bandeja.py`, `apps/api/pruebas/avisos/test_preferencias.py`, `apps/api/pruebas/aislamiento/test_rutas.py`

**Decisiones de la tarea** (al unir las partes pasan a la tabla "Desviaciones y decisiones del plan" del encabezado con el número que siga):

| # | Qué dice el requisito | Qué hace el plan | Por qué | Costo si me equivoco |
|---|---|---|---|---|
| T13-1 | 06 RF-SEG-024.CA1 nombra `GET /api/v1/plataforma/auditoria`; 07 RF-API-016 le da el filtro `empresa_id` y el resumen de `app.auditoria_soporte_resumen`, que está en `FUNCIONES_PENDIENTES` (B2, D22) | Decisión del plan: B1 construye la ruta con las filas de plataforma (`empresa_id` nulo, completas, como manda 01 RF-ADM-050.CA1) y los filtros `accion`, `entidad_id`, `instante_desde` e `instante_hasta`; `empresa_id` responde 422 `CAMPO_NO_PERMITIDO` hasta B2. Se anota en la fila de 07 RF-API-016 | Es el CA1 de B1, y el barrido de RF-PRU-003.CA2 necesita al menos una ruta de `/api/v1/plataforma/` real | B2 agrega el filtro y las filas de resumen a la misma ruta; si el dueño de 07 prefiere no tenerla hasta B2, se borra la ruta y el barrido usa la de prueba de la Tarea 8 (media tarea) |
| T13-2 | 01 RF-PLAT-110: una bandeja "de todas sus empresas"; la RLS E de `notificacion` solo deja ver la empresa del contexto, y la permisiva de plataforma es solo del super-admin (Tarea 4) | Decisión del plan: la bandeja abre una transacción `sesion_de_empresa` por cada empresa de `app.empresas_del_usuario` (membresía `activa`, empresa no `eliminada`, en cualquier estado) y, para el super-admin, una `sesion_de_plataforma`; pide en cada una `limite + 1` filas con el mismo cursor, las une por `(creado_en, id)` descendente y arma la página. Los avisos de una empresa donde la membresía está desactivada no se listan. Un usuario sin empresas recibe la lista vacía (200), no 403 | Sin función de puerta nueva (solo las Tareas 1 a 5 crean revisiones) y con la RLS de siempre; el cursor de B0 es global por `(creado_en, id)`, así que unir páginas no salta ni repite filas | Con muchas empresas por persona, N transacciones por petición; si llega a pesar, una función de puerta `app.bandeja_del_usuario` (1 revisión, 1 tarea). La Tarea 17 muestra "Ya no tienes acceso a este elemento." solo para avisos que todavía se listan |
| T13-3 | 07 RF-API-008: `marcar_leida` y `marcar_todas_leidas` sin control ("—") | Decisión del plan: marcar un aviso ya leído responde 200 con el aviso sin cambiar `leida_en`; un id que no es un aviso propio en ninguna empresa activa del usuario (ni en la bandeja de plataforma, si es super-admin) responde 404 `NO_ENCONTRADO`. `marcar_todas_leidas` recorre las mismas transacciones de T13-2 y devuelve la suma | Repetir no cambia nada, así que no hace falta `Idempotency-Key` | Ninguno |
| T13-4 | 07 RF-API-008: `GET /api/v1/preferencias_aviso` con "los eventos que su rol puede recibir en alguna de sus empresas"; `PUT` rechaza un obligatorio | Decisión del plan: los roles que reciben cada `Destino` del catálogo de la Tarea 7 salen de `ROLES_POR_DESTINO` (administradores → Administrador; compradores → Comprador; encargados de sucursales → Encargado; usuarios de la empresa y "personas" (quien subió, la creó, la envió, invitó) → los tres roles; super-admin → super-admin). La lista sigue el orden del catálogo y deja fuera los eventos [E2] de 01 §7.2 y los que `verificar_destinos` marca `DestinoNoDisponible` (llegan con B2 y B10). `PUT` guarda solo los eventos enviados (los demás no cambian) y rechaza todo el cuerpo, sin guardar nada, con 422 `VALIDACION` y `VALOR_NO_PERMITIDO` en `[i].evento` si un evento es obligatorio (mensaje "Este aviso siempre llega por correo.", el de 01 RF-PLAT-111.CA2), desconocido, de otro rol o repetido | "Personas" no dice el rol; mostrar la preferencia de más es inofensivo y mostrarla de menos dejaría un aviso sin forma de apagarlo | Si el fundador quiere afinar "personas" por evento, una tabla más en `preferencias.py` y su prueba (sin migración) |
| T13-5 | 01 RF-PLAT-101.CA1 y CA4 (quién en palabras, acción en palabras, sobre qué, antes → después) | Decisión del plan: cada fila sale como `{id, instante, actor {tipo, usuario_id, nombre, rol}, acceso_soporte_id, accion, accion_texto, entidad, entidad_id, entidad_nombre, antes, despues, detalle}`. `actor.nombre` es "Equipo de Abasto (soporte)" (`super_admin`), "Abasto (automático)" (`sistema`), "Abastin" (`abastin`) o el nombre de la persona; "Usuario eliminado" si su fila tiene `eliminado_en` o no se ve. `actor.rol` es el rol actual de su membresía en esa empresa (nulo si no es `usuario` o si fue eliminado). `accion_texto` = `texto_de(accion)` de la Tarea 4. `entidad_nombre` sale de `NOMBRE_DE_ENTIDAD` (empresa, sucursal, usuario, membresía → nombre de la persona, invitación → correo invitado) y es nulo para las demás. Sin `traza_id`, `canal` ni `solicitud_id`. El orden admite solo `instante` (por defecto `-instante`). La ventana de `retencion_auditoria_meses` se lee de `configuracion_plataforma` en cada consulta | El rol a la fecha de la acción no se guarda; leerlo de la membresía es lo único que hay. La web no debe ir a buscar nombres por id | Si se pide el rol a la fecha, va en `detalle` desde el registro (Tarea 4), sin migración |
| T13-6 | 01 RNF-PLAT-003.CA2 ("la respuesta coincide con §3.5"); 06 RF-PRU-003.CA1 ("ruta que reciba un id") | Decisión del plan: en el barrido, "permitido" es una respuesta que no es 401, 403 ni 5xx (ni 404 en una ruta sin id); "denegado" es exactamente 401 `NO_AUTENTICADO` o 403 con el código esperado, sin `datos` y sin cambios en la base. El cuerpo no necesita ser válido: por 07 RF-API-007.CA1 los 403 van antes que el 422. "Recibe un id" es un id en la ruta; los ids en el cuerpo los prueba la tarea de cada ruta. Cada caso guarda la celda "Roles" de 07 tal cual, y una prueba la compara con 07 y con `MATRIZ` | Así la prueba mide el permiso y no la validación del cuerpo, y una ruta nueva sin caso falla sola | Un id de otra empresa en un cuerpo se escapa del barrido; lo frena la prueba de la tarea dueña |
| T13-7 | 01 RF-ADM-001.CA4 (el super-admin no acepta invitaciones) y 07 RF-API-007.CA1 (rol antes de existencia y de estado) | Decisión del plan: `POST /api/v1/invitaciones/aceptar` rechaza al super-admin con 403 `SIN_PERMISO` y el mensaje de RF-ADM-001.CA4 antes de buscar la invitación. Si la Tarea 12 lo dejó después de `app.buscar_invitacion`, esta tarea mueve esa comprobación al principio de la ruta, sin cambiar su texto | Con un token cualquiera, el super-admin vería 409 `INVITACION_NO_VIGENTE` y el barrido no podría afirmar el rechazo | Ninguno: el mismo código y el mismo texto, antes |
| T13-8 | 06 RF-PRU-003.CA2 ("o por el super-admin con `mfa = false`"); 06 RF-SEG-024.CA3 ("la web no debe mostrar la opción"); 07 RF-API-002.CA6 (el Administrador de una empresa suspendida conserva `GET /api/v1/auditoria` filtrada por `acceso_soporte_id`) | Decisión del plan: la parte de `mfa` va a "Diferidos con motivo" (fila nueva: "06 RF-PRU-003.CA2 (super-admin con `mfa = false`) · C3 · B10"); la prueba del menú por rol de la Tarea 15 nombra también `RF-SEG-024.CA3`; la excepción de la empresa suspendida va con RF-PLAT-080.CA7 (B2): en B1 `GET /api/v1/auditoria` responde 403 `EMPRESA_SUSPENDIDA` como toda ruta de empresa | Sin 2FA no hay `mfa` (C3); el menú es de la Tarea 15; la suspensión es de B2 | Si la Tarea 15 no nombra el CA, el controlador lo agrega al unir (una línea) |
| T13-9 | Global Constraints (pruebas que reutilizan los ayudantes) | Decisión del plan: la fixture `cuentas` de la Tarea 10 pasa de `apps/api/pruebas/cuentas/conftest.py` al `conftest.py` raíz de las pruebas de la API, con su clase en `apps/api/pruebas/utiles_cuentas.py`, sin cambiar su conducta, y suma `membresia_de`, `invitacion`, `notificacion` y `acceso_soporte`. Si en `main` ya está fuera de esa carpeta, solo se agregan los métodos | La barrera de aislamiento vive en `aislamiento/` y necesita las mismas personas y empresas | Mover un archivo |
| T13-10 | Global Constraints, "Migraciones" (D43) | Decisión del plan: el Step 0 comprueba los grants que usa esta tarea; si falta alguno, la tarea agrega una sola revisión `grants_bandeja_y_preferencias` al final de la cadena con lo que falte y su fila en `matriz_grants.csv` | `UPDATE (leida_en)` de `notificacion` y `INSERT`/`UPDATE (por_correo)` de `preferencia_aviso` son de las Tareas 3 y 4 | Una revisión que rebasar si otra tarea creó la cabeza antes |
| T13-11 | Global Constraints: C7 nunca sale de la petición | Decisión del plan: la bandeja del super-admin (ruta de usuario) arma en el servidor `ContextoC7(empresa_id=None, usuario_id=<el de la sesión>, rol="plataforma", sucursal_ids="todas", acceso_soporte_id=None, es_plataforma=True, actor_tipo="super_admin", solicitud_id=<el de la solicitud>)` solo cuando `ContextoSolicitud.es_super_admin` es verdadero; `app.fijar_contexto` vuelve a comprobar la marca en la base | La permisiva de plataforma de `notificacion` (Tarea 4) exige contexto de plataforma | Ninguno |

**Interfaces:**
- Consumes:
  - De la Tarea 2: `ContextoC7`, `sesion_de_empresa(motor, contexto)` y `sesion_de_plataforma(motor, contexto)`.
  - De la Tarea 3: los modelos `Sucursal`, `Membresia`, `Invitacion` y `PreferenciaAviso` (`modelos/equipo.py`) y `RolMembresia` (`modelos/enumeraciones.py`); el único `(usuario_id, evento)` de `preferencia_aviso` y su política Esp (Up).
  - De la Tarea 4: los modelos `Auditoria` (`modelos/auditoria.py`) y `Notificacion` (`modelos/notificaciones.py`); `Accion` y `texto_de(accion: str) -> str` de `abasto_api/auditoria/acciones.py` (el texto, o el código si la acción no está en el catálogo); la política `notificacion_plataforma` y el `GRANT UPDATE (leida_en, texto, cantidad_agrupada)` de `abasto_api`; las políticas Esp de `auditoria` (RF-BD-006.CA6: plataforma ve solo `empresa_id` nulo).
  - De la Tarea 5: `app.empresas_del_usuario(p_usuario_id uuid) RETURNS TABLE (empresa_id uuid, nombre_fantasia text, estado text, rol text)`.
  - De la Tarea 7: `CATALOGO: Mapping[str, EventoAviso]` (`evento`, `destinos: tuple[Destino, ...]`, `correo_por_defecto`, `obligatorio`), `Destino`, `verificar_destinos(evento) -> EventoAviso` y `DestinoNoDisponible` de `abasto_api/avisos/catalogo.py`.
  - De la Tarea 8: `ContextoSolicitud` (`contexto`, `usuario_id`, `es_super_admin`, …), `dependencias_de_empresa(accion, …)`, `dependencias_de_usuario()`, `dependencias_de_plataforma(accion)`, `abrir_transaccion(solicitud, contexto)` y `enrutador_de_plataforma()`; de `permisos.py`: `Actor` (`SUPER_ADMIN`, `SOPORTE_L`, `SOPORTE_LE`, `ADMINISTRADOR`, `COMPRADOR`, `ENCARGADO`), `Accion` (aquí por valor: `auditoria.ver`, `plataforma.auditoria_ver`, `cuenta.propia`, `empresa.ver`, `empresa.editar`, `sucursales.ver`, `sucursales.gestionar`, `usuarios.ver`, `usuarios.gestionar`), `MATRIZ` y `TEXTO_DE_ACCION`; los mensajes de `SIN_PERMISO` ("No tienes permiso para {texto}. Pídeselo a un Administrador de tu empresa." y "No tienes permiso para ver esta página." de `contexto_de_plataforma`). La prueba de `MATRIZ` contra 01 §3.5 (`FILA_DE_01`) es de la Tarea 8; este barrido la encadena con las respuestas HTTP.
  - De la Tarea 9: `SIN_IF_MATCH` (incluye `("PUT", "/api/v1/preferencias_aviso")`) y la convención de orden de dependencias de las rutas.
  - De la Tarea 10: la fixture `cuentas` y su `Persona`; `armar_contexto_de_empresa(motor, identidad, empresa_id) -> ContextoC7` (lanza `SIN_EMPRESA_ACTIVA` o `MEMBRESIA_DESACTIVADA`); la forma en que sus rutas de usuario aplican `Accion.CUENTA_PROPIA` (las rutas de esta tarea hacen lo mismo); las rutas de sesión, cuenta y registro.
  - De las Tareas 11 y 12: sus rutas en el contrato (el barrido las llama; no importa su código).
  - De B0: `EspecificacionLista`, `ParametrosLista`, `RespuestaLista`, `leer_parametros`, `aplicar`, `armar_pagina` y `filas_de_la_pagina` de `paginacion.py`; `ModeloEntrada`, `ModeloSalida`, `Instante`; `ErrorAbasto`, `CodigoError`, `CampoInvalido`, `CodigoCampo`, `MENSAJE_POR_CAMPO`; `RUTA_CONTRATO` de `abasto_api/contrato.py`; `ClavesPlataforma` (`app.state.claves`) y `cursor_clave_hmac` de `Configuracion` (`app.state.config`); `tabla_markdown` de `utiles_especificacion.py`; `RUTA_07` y `RUTAS_CAPITULOS` de `infra/rutas.py`; el `conftest.py` de `aislamiento/` que no admite saltos (RF-PRU-003.CA7).
- Produces:
  - `esquemas/auditoria.py`:
    - `class ActorAuditoria(ModeloSalida)`: `tipo: Literal["usuario", "super_admin", "sistema", "abastin"]`, `usuario_id: UUID | None`, `nombre: str`, `rol: Literal["administrador", "comprador", "encargado_sucursal"] | None`.
    - `class FilaAuditoria(ModeloSalida)`: `id: UUID`, `instante: Instante`, `actor: ActorAuditoria`, `acceso_soporte_id: UUID | None`, `accion: str`, `accion_texto: str`, `entidad: str`, `entidad_id: UUID | None`, `entidad_nombre: str | None`, `antes: dict[str, Any] | None`, `despues: dict[str, Any] | None`, `detalle: dict[str, Any] | None`.
  - `auditoria/consulta.py`:
    - `NOMBRE_SOPORTE = "Equipo de Abasto (soporte)"`, `NOMBRE_SISTEMA = "Abasto (automático)"`, `NOMBRE_ABASTIN = "Abastin"`, `NOMBRE_USUARIO_ELIMINADO = "Usuario eliminado"`.
    - `ESPECIFICACION_AUDITORIA: EspecificacionLista` (`campos_orden = {"instante": Auditoria.instante}`, `orden_defecto = "-instante"`, `filtros` = `entidad`, `entidad_id`, `accion`, `actor_usuario_id`, `actor_tipo` y `acceso_soporte_id` sobre sus columnas, `rangos = {"instante": Auditoria.instante}`, `campos_q = ()`, `columna_id = Auditoria.id`, `total_nulo = True`).
    - `ESPECIFICACION_AUDITORIA_PLATAFORMA: EspecificacionLista` (igual, con `filtros` = `accion` y `entidad_id`).
    - `NOMBRE_DE_ENTIDAD: Mapping[str, Callable[[ColumnElement[UUID]], ScalarSelect[str]]]` con `empresa` (`nombre_fantasia`), `sucursal` (`nombre`), `usuario` (`nombre`), `membresia` (`usuario.nombre` de esa membresía) e `invitacion` (`correo`); cada bloque agrega sus entidades.
    - `def dentro_de_la_retencion() -> ColumnElement[bool]`: `Auditoria.instante >= now() - make_interval(months => (SELECT (valor #>> '{}')::int FROM abasto.configuracion_plataforma WHERE clave = 'retencion_auditoria_meses' AND vigente_desde <= now() ORDER BY vigente_desde DESC LIMIT 1))`.
    - `def nombre_del_actor(actor_tipo: str, nombre: str | None, eliminado: bool) -> str`.
    - `def consulta_auditoria() -> Select[Any]`: `auditoria` con `LEFT JOIN usuario` (actor) y `LEFT JOIN membresia` (`usuario_id = actor_usuario_id AND empresa_id = auditoria.empresa_id`), la columna `entidad_nombre` (un `CASE` sobre `entidad` con `NOMBRE_DE_ENTIDAD`) y `WHERE dentro_de_la_retencion()`. La RLS de cada tabla decide qué se ve.
    - `async def listar_auditoria(sesion: AsyncSession, parametros: ParametrosLista, especificacion: EspecificacionLista, clave_hmac: bytes) -> RespuestaLista[FilaAuditoria]`.
  - `esquemas/avisos.py`:
    - `class NotificacionSalida(ModeloSalida)`: `id: UUID`, `empresa_id: UUID`, `empresa_nombre: str`, `evento: str`, `texto: str`, `entidad: str | None`, `entidad_id: UUID | None`, `cantidad_agrupada: int`, `leida_en: Instante | None`, `creado_en: Instante`.
    - `class AvisosMarcados(ModeloSalida)`: `marcadas: int`.
    - `class PreferenciaSalida(ModeloSalida)`: `evento: str`, `por_correo: bool`, `es_obligatorio: bool`, `por_defecto: bool`.
    - `class PreferenciaEntrada(ModeloEntrada)`: `evento: str`, `por_correo: StrictBool`.
    - `TEXTO_AVISO_OBLIGATORIO = "Este aviso siempre llega por correo."`.
  - `avisos/bandeja.py`:
    - `ESPECIFICACION_BANDEJA: EspecificacionLista` (`campos_orden = {"creado_en": Notificacion.creado_en}`, `orden_defecto = "-creado_en"`, `filtros = {"no_leidas": Notificacion.leida_en.is_(None)}`, `rangos = {}`, `campos_q = ()`, `columna_id = Notificacion.id`, `total_nulo = True`).
    - `async def contextos_de_la_bandeja(motor: AsyncEngine, identidad: ContextoSolicitud) -> list[ContextoC7]` (T13-2 y T13-11; una membresía que deja de estar activa entre la lista y su transacción se salta).
    - `async def listar_bandeja(motor: AsyncEngine, identidad: ContextoSolicitud, parametros: ParametrosLista, clave_hmac: bytes) -> RespuestaLista[NotificacionSalida]`.
    - `async def marcar_leida(motor: AsyncEngine, identidad: ContextoSolicitud, notificacion_id: UUID) -> NotificacionSalida` (404 `NO_ENCONTRADO`).
    - `async def marcar_todas_leidas(motor: AsyncEngine, identidad: ContextoSolicitud) -> int`.
  - `avisos/preferencias.py`:
    - `ROLES_POR_DESTINO: Mapping[Destino, frozenset[str]]` (T13-4, con `RolMembresia` y `"super_admin"`; una entrada por cada miembro de `Destino`).
    - `EVENTOS_ETAPA_2: frozenset[str] = frozenset({"carga.esperando_mapeo", "conector.correo_rechazado"})` (las filas [E2] de 01 §7.2).
    - `def roles_que_pueden_recibir(evento: str) -> frozenset[str]`.
    - `def eventos_para(roles: frozenset[str]) -> list[EventoAviso]` (orden de `CATALOGO`, sin `EVENTOS_ETAPA_2` ni los de `DestinoNoDisponible`).
    - `async def roles_del_usuario(motor: AsyncEngine, identidad: ContextoSolicitud) -> frozenset[str]` (los `rol` de `app.empresas_del_usuario` y `"super_admin"` si `es_super_admin`).
    - `async def leer_preferencias(motor: AsyncEngine, identidad: ContextoSolicitud) -> list[PreferenciaSalida]`.
    - `async def guardar_preferencias(motor: AsyncEngine, identidad: ContextoSolicitud, entradas: Sequence[PreferenciaEntrada]) -> list[PreferenciaSalida]`.
  - Rutas (todas bajo `/api/v1`):
    - `GET /auditoria` (`dependencias_de_empresa(Accion.AUDITORIA_VER)`; consulta con `ESPECIFICACION_AUDITORIA`) → 200 `RespuestaLista[FilaAuditoria]`.
    - `GET /plataforma/auditoria` (en `enrutador_de_plataforma()`, `dependencias_de_plataforma(Accion.PLATAFORMA_AUDITORIA_VER)`; `ESPECIFICACION_AUDITORIA_PLATAFORMA`) → 200 `RespuestaLista[FilaAuditoria]`.
    - `GET /notificaciones` (filtro `no_leidas`) → 200 `RespuestaLista[NotificacionSalida]`; `POST /notificaciones/{notificacion_id}/marcar_leida` → 200 `NotificacionSalida`; `POST /notificaciones/marcar_todas_leidas` → 200 `AvisosMarcados`. Las tres con `dependencias_de_usuario()` y `Accion.CUENTA_PROPIA` como las rutas de usuario de la Tarea 10, sin `Idempotency-Key` ni `If-Match`.
    - `GET /preferencias_aviso` → 200 `list[PreferenciaSalida]`; `PUT /preferencias_aviso` (cuerpo `list[PreferenciaEntrada]`, sin `If-Match` por `SIN_IF_MATCH`) → 200 `list[PreferenciaSalida]`. Ninguna ruta de esta tarea edita ni borra `auditoria`.
  - `apps/api/pruebas/utiles_cuentas.py`: `class Cuentas` (lo que era la fixture de la Tarea 10, con los mismos métodos) más `membresia_de(empresa_id, persona) -> UUID`; `invitacion(empresa_id, correo, *, invitada_por: Persona, rol="comprador") -> UUID` (con la conexión admin: `pendiente`, `vence_en = now() + interval '7 days'`, `token_hash` = SHA-256 de 32 bytes aleatorios y las columnas obligatorias de la Tarea 3); `notificacion(empresa_id, persona, *, evento="invitacion.aceptada", texto="Aviso de prueba", hace=timedelta(0), leida=False) -> UUID` (con `creado_en = now() - hace` y `leida_en = creado_en` si `leida`); `acceso_soporte(empresa_id, solicitado_por: Persona) -> UUID` (en `solicitado`, alcance `lectura`, con las columnas que exige la Tarea 3). La fixture `cuentas` va en `apps/api/pruebas/conftest.py`.
  - `apps/api/pruebas/utiles_especificacion.py`: `def normalizar_ruta(ruta: str) -> str` (cada `{...}` → `{id}`) y `def roles_de_rutas_07(ruta: Path) -> dict[tuple[str, str], str]` ((método, ruta normalizada) → celda "Roles", de las tablas bajo "RF-API-008 · Recursos de sesión, empresa, equipo, plan y soporte" y "RF-API-016 · Recursos del panel de plataforma"; una celda con varias rutas entre comillas invertidas da una entrada por ruta).
  - `apps/api/pruebas/aislamiento/casos_rutas.py`: `ActorPrueba`, `CasoRuta`, `CASOS`, `esperado`, `orden_de_llamada`, `CAMPOS_PROHIBIDOS`, `CAMPOS_INTERNOS`, `campos_prohibidos`, `campos_de_salida`, `rutas_del_contrato` y `rutas_sin_caso` (Step 1).
  - `apps/api/pruebas/aislamiento/escenario_rutas.py`: `Escenario`, `armar_escenario(cuentas) -> Escenario`, `foto_de_la_base(cuentas) -> dict[str, list[str]]`, `preparar(e, ruta, caso, actor, *, id_=None) -> Peticion` y `enviar(e, peticion) -> httpx.Response`; fixture `escenario_rutas` en `aislamiento/conftest.py`.

- [ ] **Step 0: Comprobar lo que la tarea consume de la base**

Run: `uv run python -m infra.local.levantar` y, en `psql` con `BD_ADMIN_URL` sobre la base migrada a la cabeza: `SELECT has_column_privilege('abasto_api', 'abasto.notificacion', 'leida_en', 'UPDATE'), has_table_privilege('abasto_api', 'abasto.preferencia_aviso', 'INSERT'), has_column_privilege('abasto_api', 'abasto.preferencia_aviso', 'por_correo', 'UPDATE'), to_regprocedure('app.empresas_del_usuario(uuid)') IS NOT NULL;`
Expected: `t | t | t | t`. Si sale algún `f`, se crea la revisión `grants_bandeja_y_preferencias` (T13-10) con `down_revision` = la cabeza que da `uv run alembic -c apps/api/alembic.ini heads` justo antes de unir; si cambió al rebasar, se vuelve a apuntar `down_revision` (D43) con solo lo que falte (`GRANT UPDATE (leida_en) ON abasto.notificacion TO abasto_api;`, `GRANT INSERT ON abasto.preferencia_aviso TO abasto_api;`, `GRANT UPDATE (por_correo) ON abasto.preferencia_aviso TO abasto_api;`) y su fila en `infra/sql/matriz_grants.csv`; un `f` en la última columna es un defecto de la Tarea 5 y se corrige allá.

- [ ] **Step 1: Mover la fixture `cuentas` y escribir los casos del barrido**

Se mueve la clase de la fixture `cuentas` a `apps/api/pruebas/utiles_cuentas.py` y la fixture al `conftest.py` raíz (T13-9), y se agregan los cuatro métodos nuevos de Interfaces.
Run: `uv run pytest apps/api/pruebas/cuentas -q`
Expected: el mismo número de casos que en `main`, todos en verde (el traslado no cambia conducta).

```python
# apps/api/pruebas/aislamiento/casos_rutas.py
"""Un caso por ruta del contrato: quién la puede llamar según 07 y la matriz de permisos, y qué ids de A y de B usa."""

class ActorPrueba(StrEnum):
    SIN_SESION = "sin_sesion"
    SIN_EMPRESA = "sin_empresa"
    SUPER_ADMIN = "super_admin"
    ENCARGADO = "encargado"
    COMPRADOR = "comprador"
    ADMINISTRADOR = "administrador"

ACTOR_DE_MATRIZ: Mapping[ActorPrueba, Actor] = {ActorPrueba.ADMINISTRADOR: Actor.ADMINISTRADOR, ActorPrueba.COMPRADOR: Actor.COMPRADOR, ActorPrueba.ENCARGADO: Actor.ENCARGADO, ActorPrueba.SUPER_ADMIN: Actor.SUPER_ADMIN}
ORDEN_PERMITIDOS = (ActorPrueba.SIN_EMPRESA, ActorPrueba.SUPER_ADMIN, ActorPrueba.ENCARGADO, ActorPrueba.COMPRADOR, ActorPrueba.ADMINISTRADOR)
Alcance = Literal["publica", "usuario", "empresa", "plataforma"]

@dataclass(frozen=True)
class CasoRuta:
    roles_07: str                                                   # la celda "Roles" de 07, tal cual
    alcance: Alcance
    accion: Accion | None                                           # fila de la matriz; None solo en las públicas
    cuerpo: Callable[["Escenario"], object] | None = None
    id_de_a: Callable[["Escenario", ActorPrueba], UUID] | None = None
    id_de_b: Callable[["Escenario"], UUID] | None = None
    rev: bool = False                                               # manda If-Match '"1"'
    denegados: Mapping[ActorPrueba, str] = field(default_factory=dict)   # reglas propias de la ruta, con su CA

U, E, P = "usuario", "empresa", "plataforma"
SIN_EMPRESA_NI_SA = {ActorPrueba.SIN_EMPRESA: "SIN_EMPRESA_ACTIVA", ActorPrueba.SUPER_ADMIN: "SIN_EMPRESA_ACTIVA"}
NO_SUPER_ADMIN = {ActorPrueba.SUPER_ADMIN: "SIN_PERMISO"}

CASOS: Mapping[tuple[str, str], CasoRuta] = {
    ("GET", "/api/v1/salud"): CasoRuta("Público", "publica", None),
    ("GET", "/api/v1/salud/lista"): CasoRuta("Público", "publica", None),
    ("GET", "/api/v1/sesion"): CasoRuta("U", U, Accion.CUENTA_PROPIA),
    ("POST", "/api/v1/sesion/empresa_activa"): CasoRuta("U", U, Accion.CUENTA_PROPIA, denegados=SIN_EMPRESA_NI_SA),   # Tarea 10
    ("POST", "/api/v1/usuarios/yo/aceptar_terminos"): CasoRuta("U", U, Accion.CUENTA_PROPIA, cuerpo=lambda e: {"terminos_version": "1"}),
    ("PATCH", "/api/v1/usuarios/yo"): CasoRuta("U", U, Accion.CUENTA_PROPIA, cuerpo=lambda e: {"nombre": "Nombre Cambiado"}, rev=True),
    ("POST", "/api/v1/usuarios/yo/eliminar"): CasoRuta("U (no super-admin)", U, Accion.CUENTA_PROPIA, denegados=NO_SUPER_ADMIN),   # RF-PLAT-008.CA3
    ("POST", "/api/v1/registro"): CasoRuta("U", U, Accion.CUENTA_PROPIA, cuerpo=lambda e: {"nombre_fantasia": "Empresa Nueva Prueba SpA"}, denegados=NO_SUPER_ADMIN),   # RF-PLAT-010.CA1
    ("GET", "/api/v1/empresa"): CasoRuta("A, C, S-L", E, Accion.EMPRESA_VER),
    ("PATCH", "/api/v1/empresa"): CasoRuta("A, S-E", E, Accion.EMPRESA_EDITAR, cuerpo=lambda e: {"nombre_fantasia": "Ferretería Prueba Uno Ltda"}, rev=True),
    ("GET", "/api/v1/sucursales"): CasoRuta("A, C, E, S-L", E, Accion.SUCURSALES_VER),
    ("POST", "/api/v1/sucursales"): CasoRuta("A, S-E", E, Accion.SUCURSALES_GESTIONAR, cuerpo=lambda e: {"codigo": "s9", "nombre": "Sucursal Nueve", "rol": "sucursal", "vende_al_publico": True, "region_codigo": "13", "comuna": "Santiago"}),
    ("GET", "/api/v1/sucursales/{id}"): CasoRuta("A, C, E, S-L", E, Accion.SUCURSALES_VER, id_de_a=lambda e, _a: e.sucursal_a2, id_de_b=lambda e: e.sucursal_b),
    ("PATCH", "/api/v1/sucursales/{id}"): CasoRuta("A, S-E", E, Accion.SUCURSALES_GESTIONAR, cuerpo=lambda e: {"nombre": "Sucursal Dos Cambiada"}, id_de_a=lambda e, _a: e.sucursal_a2, id_de_b=lambda e: e.sucursal_b, rev=True),
    ("GET", "/api/v1/membresias"): CasoRuta("A, S-L", E, Accion.USUARIOS_VER),
    ("PATCH", "/api/v1/membresias/{id}"): CasoRuta("A", E, Accion.USUARIOS_GESTIONAR, cuerpo=lambda e: {"rol": "comprador"}, id_de_a=lambda e, _a: e.membresia_a, id_de_b=lambda e: e.membresia_b, rev=True),
    ("POST", "/api/v1/membresias/{id}/desactivar"): CasoRuta("A", E, Accion.USUARIOS_GESTIONAR, id_de_a=lambda e, _a: e.membresia_a, id_de_b=lambda e: e.membresia_b, rev=True),
    ("POST", "/api/v1/membresias/{id}/activar"): CasoRuta("A", E, Accion.USUARIOS_GESTIONAR, id_de_a=lambda e, _a: e.membresia_a, id_de_b=lambda e: e.membresia_b, rev=True),
    ("GET", "/api/v1/invitaciones"): CasoRuta("A", E, Accion.USUARIOS_VER),
    ("POST", "/api/v1/invitaciones"): CasoRuta("A", E, Accion.USUARIOS_GESTIONAR, cuerpo=lambda e: {"correo": "nueva@abasto.test", "rol": "comprador"}),
    ("POST", "/api/v1/invitaciones/{id}/revocar"): CasoRuta("A", E, Accion.USUARIOS_GESTIONAR, id_de_a=lambda e, _a: e.invitacion_a, id_de_b=lambda e: e.invitacion_b, rev=True),
    ("POST", "/api/v1/invitaciones/{id}/reenviar"): CasoRuta("A", E, Accion.USUARIOS_GESTIONAR, id_de_a=lambda e, _a: e.invitacion_a, id_de_b=lambda e: e.invitacion_b, rev=True),
    ("POST", "/api/v1/invitaciones/aceptar"): CasoRuta("U", U, Accion.CUENTA_PROPIA, cuerpo=lambda e: {"token": "token-sin-invitacion-" + "x" * 24}, denegados=NO_SUPER_ADMIN),   # RF-ADM-001.CA4, T13-7
    ("GET", "/api/v1/notificaciones"): CasoRuta("A, C, E; P (su bandeja)", U, Accion.CUENTA_PROPIA),
    ("POST", "/api/v1/notificaciones/{id}/marcar_leida"): CasoRuta("A, C, E, P (la suya)", U, Accion.CUENTA_PROPIA, id_de_a=lambda e, a: e.notificacion_de.get(a, e.notificacion_b), id_de_b=lambda e: e.notificacion_b),
    ("POST", "/api/v1/notificaciones/marcar_todas_leidas"): CasoRuta("A, C, E, P", U, Accion.CUENTA_PROPIA),
    ("GET", "/api/v1/preferencias_aviso"): CasoRuta("U (incluido P)", U, Accion.CUENTA_PROPIA),
    ("PUT", "/api/v1/preferencias_aviso"): CasoRuta("U (incluido P)", U, Accion.CUENTA_PROPIA, cuerpo=lambda e: [{"evento": "corrida.exitosa", "por_correo": True}]),
    ("GET", "/api/v1/auditoria"): CasoRuta("A, S-L", E, Accion.AUDITORIA_VER),
    ("GET", "/api/v1/plataforma/auditoria"): CasoRuta("P", P, Accion.PLATAFORMA_AUDITORIA_VER),
}

def esperado(caso: CasoRuta, actor: ActorPrueba) -> str | None:
    """None si el actor pasa los controles de permiso; si no, el código de error esperado (401 o 403)."""
    if caso.alcance == "publica":
        return None
    if actor is ActorPrueba.SIN_SESION:
        return "NO_AUTENTICADO"
    if actor in caso.denegados:
        return caso.denegados[actor]
    if caso.alcance == "usuario":
        return None
    if caso.alcance == "plataforma":
        return None if actor is ActorPrueba.SUPER_ADMIN and Actor.SUPER_ADMIN in MATRIZ[caso.accion] else "SIN_PERMISO"
    if actor in (ActorPrueba.SIN_EMPRESA, ActorPrueba.SUPER_ADMIN):
        return "SIN_EMPRESA_ACTIVA"                                  # 07 RF-API-002.CA2: sin membresía en la empresa
    return None if ACTOR_DE_MATRIZ[actor] in MATRIZ[caso.accion] else "SIN_PERMISO"

def orden_de_llamada(caso: CasoRuta) -> list[ActorPrueba]:
    """Primero los que deben ser rechazados (así la foto de la base es la del escenario), luego los permitidos."""
    negados = [a for a in ActorPrueba if esperado(caso, a) is not None]
    return negados + [a for a in ORDEN_PERMITIDOS if a not in negados]

CAMPOS_PROHIBIDOS = frozenset({"token_hash", "token", "notas", "motivo_suspension_texto"})       # 07 RF-API-008.CA6
CAMPOS_INTERNOS = frozenset({"hash_cuerpo", "respuesta", "correo_intentos", "agrupacion_clave", "requiere_correo", "auth_user_id", "traza_id",
                             "eliminacion_pedida_por", "eliminacion_pedida_por_tipo", "estado_antes_de_eliminar", "eliminada_en", "corrida_vigente_id"})

def campos_prohibidos(cuerpo: object) -> set[str]:
    """Las claves de CAMPOS_PROHIBIDOS | CAMPOS_INTERNOS que aparecen a cualquier nivel de un cuerpo JSON."""

def campos_de_salida(contrato: Mapping[str, Any]) -> dict[tuple[str, str], set[str]]:
    """(método, ruta) → nombres de las propiedades de sus respuestas 2xx en JSON, siguiendo $ref, items, allOf, anyOf,
    oneOf y additionalProperties con esquema (cada $ref se visita una vez por ruta)."""

METODOS_HTTP = frozenset({"get", "post", "put", "patch", "delete"})

def rutas_del_contrato(contrato: Mapping[str, Any]) -> set[tuple[str, str]]:
    return {(m.upper(), normalizar_ruta(p)) for p, ops in contrato["paths"].items() for m in ops if m in METODOS_HTTP}

def rutas_sin_caso(contrato: Mapping[str, Any], casos: Mapping[tuple[str, str], CasoRuta]) -> list[tuple[str, str]]:
    return sorted(rutas_del_contrato(contrato) - set(casos))
```

`Escenario` (`escenario_rutas.py`, armado con `cuentas` sobre una `base_desechable` nueva por prueba): `fundador` (super-admin, "Fundador Prueba"); A = "Ferretería Prueba Uno SpA" registrada por Ana (Administradora, `ana@abasto.test`), con `plan_asignado.limites_propios = {"limite_sucursales": 3, "limite_usuarios": 6}`, la sucursal principal (A1) y `sucursal_a2` ("Sucursal Dos", código `a2`), Carla (Comprador), Darío (Encargado de A1), Elena (Comprador; `membresia_a` es la suya) e `invitacion_a` (`ines@abasto.test`, invitada por Ana); Héctor (`hector@abasto.test`, sin empresa); B = "Comercial Prueba Dos SpA" registrada por Beto, con los mismos límites, `sucursal_b` ("Sucursal Dos B", `b2`), Gabriela (Comprador; `membresia_b`) e `invitacion_b` (`jose@abasto.test`); `notificacion_de` = un aviso `invitacion.aceptada` en A para Ana, Carla y Darío y, para el fundador, el `empresa.creada` de A que dejó el registro; `notificacion_b` = un aviso de Beto en B. `Escenario.cabeceras(actor, *, rev)` da `{}` a `SIN_SESION`, `cuentas.cabeceras(persona, A)` a los roles de A y `cuentas.cabeceras(persona, None)` a Héctor y al fundador (con `reautenticado_hace` de 1 min e `Idempotency-Key` nueva), más `If-Match: "1"` si `rev`. `preparar` arma método, URL (con el id de `id_de_a`, o `id_` si viene), cuerpo y cabeceras *antes* de la foto, porque crear la sesión de Better Auth escribe filas; `enviar` usa `cuentas.cliente_sin_relanzar`. `foto_de_la_base` lee, con la conexión admin, `SELECT (to_jsonb(t) - %(fuera)s::text[])::text FROM <tabla> t ORDER BY 1` de cada tabla de `abasto` y `better_auth` y de `procrastinate.procrastinate_jobs`, sin `abasto.usuario.ultimo_acceso_en` ni `better_auth.session.updatedAt` (las mueve `MiddlewareActividad` y Better Auth, no la ruta).

- [ ] **Step 2: Escribir las pruebas que fallan**

```python
# apps/api/pruebas/aislamiento/test_rutas.py
CONTRATO = json.loads(RUTA_CONTRATO.read_text(encoding="utf-8"))
RUTAS_CON_ID = ["GET /api/v1/sucursales/{id}", "PATCH /api/v1/sucursales/{id}", "PATCH /api/v1/membresias/{id}", "POST /api/v1/membresias/{id}/desactivar",
                "POST /api/v1/membresias/{id}/activar", "POST /api/v1/invitaciones/{id}/revocar", "POST /api/v1/invitaciones/{id}/reenviar",
                "POST /api/v1/notificaciones/{id}/marcar_leida"]
LETRA = {Actor.ADMINISTRADOR: "A", Actor.COMPRADOR: "C", Actor.ENCARGADO: "E", Actor.SUPER_ADMIN: "P"}
COLUMNAS_B1 = frozenset({"A", "C", "E", "P"})

def letras(celda: str) -> set[str]:
    return set(re.findall(r"S-L|S-E|\b[ACEPU]\b", celda))

@pytest.mark.criterio("RF-PRU-003.CA1", "RNF-PLAT-003.CA2")
def test_cada_ruta_del_contrato_tiene_su_caso() -> None:
    assert rutas_sin_caso(CONTRATO, CASOS) == []
    assert sorted(set(CASOS) - rutas_del_contrato(CONTRATO)) == []
    assert sorted(r for r, c in CASOS.items() if "{id}" in r[1] and (c.id_de_a is None or c.id_de_b is None)) == []
    assert sorted(f"{m} {r}" for m, r in CASOS if "{id}" in r) == sorted(RUTAS_CON_ID)

@pytest.mark.criterio("RF-PRU-003.CA1")
def test_una_ruta_sin_caso_hace_fallar_la_cobertura() -> None:
    contrato = {"paths": {"/api/v1/salud": {"get": {}}, "/api/v1/cosas/{cosa_id}": {"get": {}, "delete": {}, "parameters": []}}}
    assert rutas_sin_caso(contrato, {("GET", "/api/v1/salud"): CASOS[("GET", "/api/v1/salud")]}) == [("DELETE", "/api/v1/cosas/{id}"), ("GET", "/api/v1/cosas/{id}")]

@pytest.mark.criterio("RF-API-008.CA1", "RNF-PLAT-003.CA2")
def test_los_casos_coinciden_con_07_y_con_la_matriz() -> None:
    tabla = roles_de_rutas_07(RUTA_07)
    assert tabla[("POST", "/api/v1/invitaciones/{id}/revocar")] == "A" and tabla[("GET", "/api/v1/plataforma/auditoria")] == "P"
    for ruta, caso in CASOS.items():
        assert tabla[ruta] == caso.roles_07, ruta
        if caso.alcance in ("empresa", "plataforma"):
            assert {LETRA[a] for a in MATRIZ[caso.accion] if a in LETRA} == letras(caso.roles_07) & COLUMNAS_B1, ruta
        if caso.alcance == "usuario":
            assert {Actor.SUPER_ADMIN, Actor.ADMINISTRADOR, Actor.COMPRADOR, Actor.ENCARGADO} <= MATRIZ[caso.accion], ruta
            assert "U" in letras(caso.roles_07) or {"A", "C", "E", "P"} <= letras(caso.roles_07), ruta

@pytest.mark.bd
@pytest.mark.criterio("RNF-PLAT-003.CA2", "RF-API-008.CA1", "RF-API-008.CA6")
@pytest.mark.parametrize("ruta", sorted(CASOS), ids=lambda r: f"{r[0]} {r[1]}")
def test_cada_ruta_con_cada_actor(escenario_rutas, ruta) -> None:
    e, caso = escenario_rutas, CASOS[ruta]
    for actor in orden_de_llamada(caso):
        peticion = preparar(e, ruta, caso, actor)
        codigo = esperado(caso, actor)
        antes = foto_de_la_base(e.cuentas) if codigo is not None else None
        r = enviar(e, peticion)
        cuerpo = r.json() if r.content else None
        assert campos_prohibidos(cuerpo) == set(), (ruta, actor)
        if codigo is None:
            assert r.status_code not in (401, 403) and r.status_code < 500, (ruta, actor, r.status_code, cuerpo)
            assert "{id}" in ruta[1] or r.status_code != 404, (ruta, actor)   # una ruta sin id que da 404 no existe
        else:
            assert (r.status_code, cuerpo["error"]["codigo"], set(cuerpo)) == (401 if codigo == "NO_AUTENTICADO" else 403, codigo, {"error"}), (ruta, actor)
            assert foto_de_la_base(e.cuentas) == antes, (ruta, actor)

@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-003.CA1")
@pytest.mark.parametrize("ruta", sorted(r for r in CASOS if "{id}" in r[1]), ids=lambda r: f"{r[0]} {r[1]}")
def test_id_de_otra_empresa_da_404_sin_cambios(escenario_rutas, ruta) -> None:
    e, caso = escenario_rutas, CASOS[ruta]
    llamados = 0
    for actor in (ActorPrueba.ADMINISTRADOR, ActorPrueba.COMPRADOR, ActorPrueba.ENCARGADO):
        if esperado(caso, actor) is not None:
            continue                                           # ese rol ya recibe 403 en el barrido
        peticion = preparar(e, ruta, caso, actor, id_=caso.id_de_b(e))
        antes = foto_de_la_base(e.cuentas)
        r = enviar(e, peticion)
        assert (r.status_code, r.json()["error"]["codigo"]) == (404, "NO_ENCONTRADO"), (ruta, actor)
        assert foto_de_la_base(e.cuentas) == antes, (ruta, actor)
        llamados += 1
    assert llamados >= 1

@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-003.CA2")
def test_plataforma_con_quien_no_es_super_admin_da_403(escenario_rutas) -> None:
    rutas = sorted(r for r in CASOS if r[1].startswith("/api/v1/plataforma/"))
    assert ("GET", "/api/v1/plataforma/auditoria") in rutas and all(CASOS[r].alcance == "plataforma" for r in rutas)
    for ruta in rutas:
        for actor in (ActorPrueba.ADMINISTRADOR, ActorPrueba.COMPRADOR, ActorPrueba.ENCARGADO, ActorPrueba.SIN_EMPRESA):
            r = enviar(escenario_rutas, preparar(escenario_rutas, ruta, CASOS[ruta], actor))
            assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (403, "SIN_PERMISO", "No tienes permiso para ver esta página."), (ruta, actor)

@pytest.mark.criterio("RF-API-008.CA6")
def test_ninguna_salida_del_contrato_trae_campos_internos() -> None:
    hallados = {r: n & (CAMPOS_PROHIBIDOS | CAMPOS_INTERNOS) for r, n in campos_de_salida(CONTRATO).items()}
    assert {r: n for r, n in hallados.items() if n} == {}
    sintetico = {"paths": {"/api/v1/x": {"get": {"responses": {"200": {"content": {"application/json": {"schema": {"$ref": "#/components/schemas/X"}}}}}}}},
                 "components": {"schemas": {"X": {"properties": {"datos": {"type": "array", "items": {"$ref": "#/components/schemas/Y"}}}},
                                            "Y": {"properties": {"token_hash": {"type": "string"}}}}}}
    assert campos_de_salida(sintetico) == {("GET", "/api/v1/x"): {"datos", "token_hash"}}
    assert campos_prohibidos({"datos": [{"id": "1", "invitacion": {"token": "x"}}]}) == {"token"}
```

```python
# apps/api/pruebas/auditoria/test_consulta_auditoria.py
def listar(cuentas, persona, empresa_id, **consulta):
    return cuentas.cliente.get("/api/v1/auditoria", params=consulta, headers=cuentas.cabeceras(persona, empresa_id, con_clave=False))

def fila(cuentas, empresa_id, accion, *, hace=timedelta(0), actor=None, actor_tipo="usuario", entidad="empresa", entidad_id=None,
         antes=None, despues=None, acceso_soporte_id=None) -> UUID:
    """Inserta una fila con la conexión admin (solo para preparar; `app.prohibir_cambio` deja insertar)."""
    return cuentas.valor(
        "INSERT INTO abasto.auditoria (empresa_id, instante, actor_usuario_id, actor_tipo, acceso_soporte_id, accion, entidad, entidad_id, antes, despues, canal) "
        "VALUES (%(e)s, now() - %(h)s, %(u)s, %(t)s, %(s)s, %(a)s, %(en)s, %(ei)s, %(an)s, %(de)s, 'web') RETURNING id",
        e=empresa_id, h=hace, u=actor, t=actor_tipo, s=acceso_soporte_id, a=accion, en=entidad, ei=entidad_id,
        an=Jsonb(antes) if antes else None, de=Jsonb(despues) if despues else None)

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-024.CA1")
def test_auditoria_de_la_mas_nueva_a_la_mas_antigua_y_sin_total(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")                  # deja empresa.creada con instante = ahora
    principal = cuentas.sucursal_principal(a)
    for accion, minutos in (("sucursal.creada", 10), ("sucursal.actualizada", 20), ("sucursal.desactivada", 30)):
        fila(cuentas, a, accion, hace=timedelta(minutes=minutos), actor=ana.usuario_id, entidad="sucursal", entidad_id=principal)
    r = listar(cuentas, ana, a, limite="2")
    assert r.status_code == 200
    assert [f["accion"] for f in r.json()["datos"]] == ["empresa.creada", "sucursal.creada"]
    pagina = r.json()["pagina"]
    assert (pagina["limite"], pagina["total"], pagina["siguiente_cursor"] is not None) == (2, None, True)
    r = listar(cuentas, ana, a, limite="2", cursor=pagina["siguiente_cursor"])
    assert [f["accion"] for f in r.json()["datos"]] == ["sucursal.actualizada", "sucursal.desactivada"]
    assert r.json()["pagina"] == {"limite": 2, "siguiente_cursor": None, "total": None}

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-024.CA1")
def test_auditoria_solo_dentro_de_la_retencion(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")                  # retencion_auditoria_meses = 24
    fila(cuentas, a, "sucursal.creada", hace=timedelta(days=23 * 30), actor=ana.usuario_id)
    fila(cuentas, a, "sucursal.eliminada", hace=timedelta(days=25 * 30), actor=ana.usuario_id)
    datos = listar(cuentas, ana, a, instante_desde="2000-01-01T00:00:00-03:00").json()["datos"]
    assert [f["accion"] for f in datos] == ["empresa.creada", "sucursal.creada"]

@pytest.mark.bd
def test_filtros_de_la_auditoria(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba"); cuentas.miembro(a, beto, "administrador")
    fundador = cuentas.persona("fundador@abasto.test", "Fundador Prueba", super_admin=True)
    principal, acceso = cuentas.sucursal_principal(a), cuentas.acceso_soporte(a, fundador)
    fila(cuentas, a, "sucursal.creada", hace=timedelta(minutes=10), actor=fundador.usuario_id, actor_tipo="super_admin", acceso_soporte_id=acceso, entidad="sucursal", entidad_id=principal)
    fila(cuentas, a, "sucursal.actualizada", hace=timedelta(minutes=20), actor=beto.usuario_id, entidad="sucursal", entidad_id=principal)
    fila(cuentas, a, "membresia.desactivada", hace=timedelta(minutes=30), actor_tipo="sistema", entidad="membresia", entidad_id=cuentas.membresia_de(a, beto))
    ahora = cuentas.valor("SELECT now()")
    def acciones(**consulta) -> list[str]:
        return [f["accion"] for f in listar(cuentas, ana, a, **consulta).json()["datos"]]
    assert acciones(entidad="sucursal") == ["sucursal.creada", "sucursal.actualizada"]
    assert acciones(entidad_id=str(principal)) == ["sucursal.creada", "sucursal.actualizada"]
    assert acciones(accion="empresa.creada,membresia.desactivada") == ["empresa.creada", "membresia.desactivada"]
    assert acciones(actor_usuario_id=str(beto.usuario_id)) == ["sucursal.actualizada"]
    assert acciones(actor_tipo="sistema") == ["membresia.desactivada"]
    assert acciones(acceso_soporte_id=str(acceso)) == ["sucursal.creada"]
    assert acciones(instante_desde=(ahora - timedelta(minutes=25)).isoformat(), instante_hasta=(ahora - timedelta(minutes=5)).isoformat()) == ["sucursal.creada", "sucursal.actualizada"]
    assert acciones(orden="instante") == ["membresia.desactivada", "sucursal.actualizada", "sucursal.creada", "empresa.creada"]
    for consulta, campo, codigo in (({"q": "sucursal"}, "q", "CAMPO_NO_PERMITIDO"), ({"orden": "accion"}, "orden", "VALOR_NO_PERMITIDO"), ({"empresa_id": str(a)}, "empresa_id", "CAMPO_NO_PERMITIDO")):
        r = listar(cuentas, ana, a, **consulta)
        assert (r.status_code, r.json()["error"]["campos"][0]["campo"], r.json()["error"]["campos"][0]["codigo"]) == (422, campo, codigo)

@pytest.mark.bd
def test_quien_y_que_en_palabras(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba"); cuentas.miembro(a, carla, "comprador")
    fundador = cuentas.persona("fundador@abasto.test", "Fundador Prueba", super_admin=True)
    principal, invitacion = cuentas.sucursal_principal(a), cuentas.invitacion(a, "ines@abasto.test", invitada_por=ana)
    fila(cuentas, a, "sucursal.creada", hace=timedelta(minutes=1), actor=ana.usuario_id, entidad="sucursal", entidad_id=principal)
    fila(cuentas, a, "invitacion.creada", hace=timedelta(minutes=2), actor=fundador.usuario_id, actor_tipo="super_admin", acceso_soporte_id=cuentas.acceso_soporte(a, fundador), entidad="invitacion", entidad_id=invitacion)
    fila(cuentas, a, "membresia.desactivada", hace=timedelta(minutes=3), actor_tipo="sistema", entidad="membresia", entidad_id=cuentas.membresia_de(a, carla))
    fila(cuentas, a, "sucursal.actualizada", hace=timedelta(minutes=4), actor=ana.usuario_id, actor_tipo="abastin", entidad="sucursal", entidad_id=principal)
    fila(cuentas, a, "empresa.datos_actualizados", hace=timedelta(minutes=5), actor=carla.usuario_id, entidad="empresa", entidad_id=a,
         antes={"id": str(a), "nombre_fantasia": "Ferretería Prueba Uno SpA"}, despues={"id": str(a), "nombre_fantasia": "Ferretería Uno"})
    fila(cuentas, a, "prueba.sin_texto", hace=timedelta(minutes=6), actor=ana.usuario_id, entidad="plan_asignado")
    assert cuentas.cliente.post("/api/v1/usuarios/yo/eliminar", headers=cuentas.cabeceras(carla, a)).status_code == 202
    por_accion = {f["accion"]: f for f in listar(cuentas, ana, a).json()["datos"]}
    assert por_accion["sucursal.creada"]["actor"] == {"tipo": "usuario", "usuario_id": str(ana.usuario_id), "nombre": "Ana Prueba", "rol": "administrador"}
    assert por_accion["invitacion.creada"]["actor"] == {"tipo": "super_admin", "usuario_id": str(fundador.usuario_id), "nombre": "Equipo de Abasto (soporte)", "rol": None}
    assert por_accion["membresia.desactivada"]["actor"] == {"tipo": "sistema", "usuario_id": None, "nombre": "Abasto (automático)", "rol": None}
    assert por_accion["sucursal.actualizada"]["actor"] == {"tipo": "abastin", "usuario_id": str(ana.usuario_id), "nombre": "Abastin", "rol": None}
    assert por_accion["empresa.datos_actualizados"]["actor"] == {"tipo": "usuario", "usuario_id": str(carla.usuario_id), "nombre": "Usuario eliminado", "rol": None}
    assert por_accion["usuario.eliminado"]["actor"]["nombre"] == "Usuario eliminado"
    assert {k: por_accion[k]["accion_texto"] for k in ("empresa.creada", "sucursal.creada", "prueba.sin_texto")} == {
        "empresa.creada": "Creó la empresa", "sucursal.creada": texto_de("sucursal.creada"), "prueba.sin_texto": "prueba.sin_texto"}
    assert {k: por_accion[k]["entidad_nombre"] for k in ("empresa.datos_actualizados", "sucursal.creada", "invitacion.creada", "membresia.desactivada", "prueba.sin_texto")} == {
        "empresa.datos_actualizados": "Ferretería Prueba Uno SpA", "sucursal.creada": "Sucursal principal", "invitacion.creada": "ines@abasto.test",
        "membresia.desactivada": "Usuario eliminado", "prueba.sin_texto": None}
    cambio = por_accion["empresa.datos_actualizados"]
    assert (cambio["antes"]["nombre_fantasia"], cambio["despues"]["nombre_fantasia"]) == ("Ferretería Prueba Uno SpA", "Ferretería Uno")
    assert set(cambio) == {"id", "instante", "actor", "acceso_soporte_id", "accion", "accion_texto", "entidad", "entidad_id", "entidad_nombre", "antes", "despues", "detalle"}

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-024.CA3", "RF-PLAT-101.CA3")
@pytest.mark.parametrize("rol", ["comprador", "encargado_sucursal"])
def test_comprador_y_encargado_no_ven_la_auditoria(cuentas, rol: str) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    cuentas.miembro(a, carla, rol, [cuentas.sucursal_principal(a)] if rol == "encargado_sucursal" else ())
    r = listar(cuentas, carla, a)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (403, "SIN_PERMISO", {"accion": "auditoria.ver"})
    assert r.json()["error"]["mensaje"] == "No tienes permiso para ver la auditoría. Pídeselo a un Administrador de tu empresa."
    assert set(r.json()) == {"error"}
    assert listar(cuentas, ana, a).status_code == 200

@pytest.mark.bd
def test_auditoria_solo_de_la_empresa_activa(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba"); a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba"); b = cuentas.empresa(beto, "Comercial Prueba Dos SpA")
    de_b = {str(i) for (i,) in cuentas.filas("SELECT id FROM abasto.auditoria WHERE empresa_id = %(b)s", b=b)}
    datos = listar(cuentas, ana, a).json()["datos"]
    assert de_b and datos and not de_b & {f["id"] for f in datos}
    assert listar(cuentas, ana, a, entidad_id=str(b)).json()["datos"] == []

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-024.CA1")
def test_auditoria_de_plataforma_solo_filas_sin_empresa(cuentas) -> None:
    fundador = cuentas.persona("fundador@abasto.test", "Fundador Prueba", super_admin=True)
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba"); a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    otorgada = fila(cuentas, None, "usuario.super_admin_otorgado", actor_tipo="sistema", entidad="usuario", entidad_id=fundador.usuario_id, despues={"id": str(fundador.usuario_id), "es_super_admin": True})
    ver = lambda **c: cuentas.cliente.get("/api/v1/plataforma/auditoria", params=c, headers=cuentas.cabeceras(fundador, con_clave=False))
    r = ver()
    assert (r.status_code, r.json()["pagina"]["total"]) == (200, None)
    de_a = {str(i) for (i,) in cuentas.filas("SELECT id FROM abasto.auditoria WHERE empresa_id = %(a)s", a=a)}
    por_id = {f["id"]: f for f in r.json()["datos"]}
    assert str(otorgada) in por_id and not de_a & set(por_id)
    assert {f["accion"] for f in por_id.values()} <= {"usuario.super_admin_otorgado", "super_admin.inicio_sesion"}
    fila_otorgada = por_id[str(otorgada)]
    assert (fila_otorgada["actor"]["nombre"], fila_otorgada["entidad_nombre"], fila_otorgada["despues"]["es_super_admin"]) == ("Abasto (automático)", "Fundador Prueba", True)
    assert [f["id"] for f in ver(accion="usuario.super_admin_otorgado").json()["datos"]] == [str(otorgada)]
    r = ver(empresa_id=str(a))                                          # T13-1: llega en B2
    assert (r.status_code, r.json()["error"]["campos"][0]["campo"], r.json()["error"]["campos"][0]["codigo"]) == (422, "empresa_id", "CAMPO_NO_PERMITIDO")

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-024.CA5")
def test_ninguna_ruta_edita_ni_borra_la_auditoria(cuentas) -> None:
    contrato = json.loads(RUTA_CONTRATO.read_text(encoding="utf-8"))
    assert {(p, m) for p, ops in contrato["paths"].items() if "auditoria" in p for m in ops if m in METODOS_HTTP} == {("/api/v1/auditoria", "get"), ("/api/v1/plataforma/auditoria", "get")}
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba"); a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    fila_id = cuentas.valor("SELECT id FROM abasto.auditoria WHERE empresa_id = %(a)s AND accion = 'empresa.creada'", a=a)
    antes = cuentas.filas("SELECT to_jsonb(t)::text FROM abasto.auditoria t ORDER BY 1")
    for metodo, ruta in [*((m, "/api/v1/auditoria") for m in ("POST", "PUT", "PATCH", "DELETE")), *((m, f"/api/v1/auditoria/{fila_id}") for m in ("GET", "POST", "PUT", "PATCH", "DELETE"))]:
        r = cuentas.cliente.request(metodo, ruta, json={"accion": "empresa.eliminada"}, headers={**cuentas.cabeceras(ana, a), "If-Match": '"1"'})
        assert (r.status_code, r.json()["error"]["codigo"]) == (404, "NO_ENCONTRADO"), (metodo, ruta)
    assert cuentas.filas("SELECT to_jsonb(t)::text FROM abasto.auditoria t ORDER BY 1") == antes
```

`Jsonb` es `psycopg.types.json.Jsonb`; `METODOS_HTTP` se importa de `casos_rutas.py` (el módulo está en `aislamiento/`, que el `pyproject` de pruebas ya pone en la ruta de importación como las demás utilidades; si no, se mueve la constante a `utiles_especificacion.py`). `"prueba.sin_texto"` cumple la forma `<entidad>.<hecho>` y no está en `Accion`, así que muestra el código (RF-PLAT-101.CA4). La baja de Carla deja su fila de `usuario` anonimizada ("Usuario eliminado", `eliminado_en`), y por eso la `membresia.desactivada` de su membresía también se nombra así.

```python
# apps/api/pruebas/avisos/test_bandeja.py
def bandeja(cuentas, persona, empresa_id=None, **consulta):
    return cuentas.cliente.get("/api/v1/notificaciones", params=consulta, headers=cuentas.cabeceras(persona, empresa_id, con_clave=False))

def marcar(cuentas, persona, empresa_id, sufijo: str):
    return cuentas.cliente.post(f"/api/v1/notificaciones/{sufijo}", headers=cuentas.cabeceras(persona, empresa_id, con_clave=False))

def dos_empresas_de_ana(cuentas):
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba"); a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba"); c = cuentas.empresa(carla, "Comercial Prueba SpA"); cuentas.miembro(c, ana, "comprador")
    n1 = cuentas.notificacion(a, ana, texto="Aviso uno", hace=timedelta(minutes=3))
    n2 = cuentas.notificacion(c, ana, texto="Aviso dos", hace=timedelta(minutes=2))
    n3 = cuentas.notificacion(a, ana, texto="Aviso tres", hace=timedelta(minutes=1), leida=True)
    ajeno = cuentas.notificacion(c, carla, texto="Aviso de otra persona")
    return ana, a, carla, c, (n1, n2, n3, ajeno)

@pytest.mark.bd
def test_bandeja_de_todas_las_empresas_de_la_mas_nueva_a_la_mas_antigua(cuentas) -> None:
    ana, a, _carla, c, (n1, n2, n3, _ajeno) = dos_empresas_de_ana(cuentas)
    dario = cuentas.persona("dario@abasto.test", "Darío Prueba"); d = cuentas.empresa(dario, "Distribuidora Prueba SpA")
    cuentas.miembro(d, ana, "comprador", estado="desactivada"); cuentas.notificacion(d, ana, texto="Aviso de una membresía desactivada")
    r = bandeja(cuentas, ana, a)
    assert r.status_code == 200
    assert [(f["id"], f["empresa_id"], f["empresa_nombre"], f["texto"], f["leida_en"] is None) for f in r.json()["datos"]] == [
        (str(n3), str(a), "Ferretería Prueba Uno SpA", "Aviso tres", False),
        (str(n2), str(c), "Comercial Prueba SpA", "Aviso dos", True),
        (str(n1), str(a), "Ferretería Prueba Uno SpA", "Aviso uno", True)]
    assert set(r.json()["datos"][0]) == {"id", "empresa_id", "empresa_nombre", "evento", "texto", "entidad", "entidad_id", "cantidad_agrupada", "leida_en", "creado_en"}
    assert r.json()["pagina"] == {"limite": 50, "siguiente_cursor": None, "total": None}
    assert [f["id"] for f in bandeja(cuentas, ana, a, no_leidas="true").json()["datos"]] == [str(n2), str(n1)]
    assert [f["id"] for f in bandeja(cuentas, ana, c).json()["datos"]] == [str(n3), str(n2), str(n1)]   # no depende de la empresa activa

@pytest.mark.bd
def test_bandeja_pagina_entre_empresas(cuentas) -> None:
    ana, a, _carla, _c, (n1, n2, n3, _ajeno) = dos_empresas_de_ana(cuentas)
    vistos, cursor = [], None
    for _ in range(3):
        pagina = bandeja(cuentas, ana, a, limite="1", **({"cursor": cursor} if cursor else {})).json()
        vistos += [f["id"] for f in pagina["datos"]]
        cursor = pagina["pagina"]["siguiente_cursor"]
    assert (vistos, cursor) == ([str(n3), str(n2), str(n1)], None)

@pytest.mark.bd
def test_bandeja_del_super_admin_y_de_quien_no_tiene_empresa(cuentas) -> None:
    fundador = cuentas.persona("fundador@abasto.test", "Fundador Prueba", super_admin=True)
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba"); a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")   # emite empresa.creada al super-admin
    hector = cuentas.persona("hector@abasto.test", "Héctor Prueba")
    datos = bandeja(cuentas, fundador).json()["datos"]
    assert [(f["evento"], f["empresa_id"], f["empresa_nombre"]) for f in datos] == [("empresa.creada", str(a), "Ferretería Prueba Uno SpA")]
    assert bandeja(cuentas, hector).json() == {"datos": [], "pagina": {"limite": 50, "siguiente_cursor": None, "total": None}}
    assert bandeja(cuentas, ana, a).json()["datos"] == []

@pytest.mark.bd
def test_marcar_leida_un_aviso_propio_de_otra_empresa(cuentas) -> None:
    ana, a, _carla, c, (_n1, n2, _n3, ajeno) = dos_empresas_de_ana(cuentas)
    r = marcar(cuentas, ana, a, f"{n2}/marcar_leida")
    assert (r.status_code, r.json()["id"], r.json()["empresa_id"], r.json()["leida_en"] is not None) == (200, str(n2), str(c), True)
    leida_en = cuentas.valor("SELECT leida_en FROM abasto.notificacion WHERE id = %(n)s", n=n2)
    assert marcar(cuentas, ana, a, f"{n2}/marcar_leida").status_code == 200
    assert cuentas.valor("SELECT leida_en FROM abasto.notificacion WHERE id = %(n)s", n=n2) == leida_en
    r = marcar(cuentas, ana, a, f"{ajeno}/marcar_leida")
    assert (r.status_code, r.json()["error"]["codigo"]) == (404, "NO_ENCONTRADO")
    assert cuentas.valor("SELECT leida_en FROM abasto.notificacion WHERE id = %(n)s", n=ajeno) is None

@pytest.mark.bd
def test_marcar_todas_leidas_en_todas_las_empresas(cuentas) -> None:
    ana, a, _carla, _c, (_n1, _n2, n3, ajeno) = dos_empresas_de_ana(cuentas)
    leida_n3 = cuentas.valor("SELECT leida_en FROM abasto.notificacion WHERE id = %(n)s", n=n3)
    r = marcar(cuentas, ana, a, "marcar_todas_leidas")
    assert (r.status_code, r.json()) == (200, {"marcadas": 2})
    assert cuentas.valor("SELECT count(*) FROM abasto.notificacion WHERE usuario_id = %(u)s AND leida_en IS NULL", u=ana.usuario_id) == 0
    assert cuentas.valor("SELECT leida_en FROM abasto.notificacion WHERE id = %(n)s", n=n3) == leida_n3
    assert cuentas.valor("SELECT leida_en FROM abasto.notificacion WHERE id = %(n)s", n=ajeno) is None
    assert marcar(cuentas, ana, a, "marcar_todas_leidas").json() == {"marcadas": 0}
```

```python
# apps/api/pruebas/avisos/test_preferencias.py
def leer(cuentas, persona, empresa_id=None):
    return cuentas.cliente.get("/api/v1/preferencias_aviso", headers=cuentas.cabeceras(persona, empresa_id, con_clave=False))

def guardar(cuentas, persona, cuerpo, empresa_id=None):
    return cuentas.cliente.put("/api/v1/preferencias_aviso", json=cuerpo, headers=cuentas.cabeceras(persona, empresa_id, con_clave=False))

def mapa(respuesta) -> dict[str, tuple[bool, bool, bool]]:
    return {f["evento"]: (f["por_correo"], f["es_obligatorio"], f["por_defecto"]) for f in respuesta.json()}

@pytest.mark.bd
def test_preferencias_segun_el_rol_en_alguna_empresa(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba"); a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    dario = cuentas.persona("dario@abasto.test", "Darío Prueba"); cuentas.miembro(a, dario, "encargado_sucursal", [cuentas.sucursal_principal(a)])
    fundador = cuentas.persona("fundador@abasto.test", "Fundador Prueba", super_admin=True)
    hector = cuentas.persona("hector@abasto.test", "Héctor Prueba")
    de_ana = mapa(leer(cuentas, ana, a))
    assert (de_ana["invitacion.aceptada"], de_ana["empresa.limite_alcanzado"], de_ana["empresa.plan_cambiado"]) == ((False, False, False), (True, False, True), (True, True, True))
    assert not {"empresa.creada", "traslado.enviado", "carga.esperando_mapeo", "usuario.correo_cambiado"} & set(de_ana)
    assert list(de_ana) == [e for e in CATALOGO if e in de_ana]                       # el orden de 01 §7.2
    de_dario = mapa(leer(cuentas, dario, a))
    assert {"traslado.enviado", "datos.antiguos", "corrida.exitosa"} <= set(de_dario) and not {"oc.por_aprobar", "empresa.limite_alcanzado"} & set(de_dario)
    de_fundador = mapa(leer(cuentas, fundador))
    assert (de_fundador["empresa.creada"], de_fundador["solicitud_plan.creada"]) == ((False, False, False), (True, True, True))
    assert "invitacion.aceptada" not in de_fundador
    assert (leer(cuentas, hector).status_code, leer(cuentas, hector).json()) == (200, [])

@pytest.mark.bd
def test_guardar_preferencias_solo_cambia_lo_enviado(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba"); a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    r = guardar(cuentas, ana, [{"evento": "invitacion.aceptada", "por_correo": True}, {"evento": "empresa.limite_alcanzado", "por_correo": False}], a)
    assert r.status_code == 200                                                        # sin If-Match: SIN_IF_MATCH (RF-API-006.CA2)
    assert {k: mapa(r)[k][0] for k in ("invitacion.aceptada", "empresa.limite_alcanzado", "empresa.plan_cambiado")} == {"invitacion.aceptada": True, "empresa.limite_alcanzado": False, "empresa.plan_cambiado": True}
    filas = lambda: cuentas.filas("SELECT evento, por_correo FROM abasto.preferencia_aviso WHERE usuario_id = %(u)s ORDER BY evento", u=ana.usuario_id)
    assert filas() == [("empresa.limite_alcanzado", False), ("invitacion.aceptada", True)]
    guardar(cuentas, ana, [{"evento": "invitacion.aceptada", "por_correo": False}], a)
    assert filas() == [("empresa.limite_alcanzado", False), ("invitacion.aceptada", False)]
    assert mapa(leer(cuentas, ana))["invitacion.aceptada"][0] is False                  # vale sin empresa activa: es del usuario

@pytest.mark.bd
@pytest.mark.parametrize(("cuerpo", "campo", "mensaje"), [
    ([{"evento": "empresa.plan_cambiado", "por_correo": False}], "[0].evento", "Este aviso siempre llega por correo."),
    ([{"evento": "invitacion.aceptada", "por_correo": True}, {"evento": "empresa.suspendida", "por_correo": True}], "[1].evento", "Este aviso siempre llega por correo."),
    ([{"evento": "evento.inventado", "por_correo": True}], "[0].evento", "Este valor no está permitido."),
    ([{"evento": "empresa.creada", "por_correo": True}], "[0].evento", "Este valor no está permitido."),
    ([{"evento": "invitacion.aceptada", "por_correo": True}, {"evento": "invitacion.aceptada", "por_correo": False}], "[1].evento", "Este valor no está permitido."),
])
def test_preferencias_no_validas_no_guardan_nada(cuentas, cuerpo, campo: str, mensaje: str) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba"); a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    r = guardar(cuentas, ana, cuerpo, a)
    assert (r.status_code, r.json()["error"]["codigo"]) == (422, "VALIDACION")
    assert r.json()["error"]["campos"] == [{"campo": campo, "codigo": "VALOR_NO_PERMITIDO", "mensaje": mensaje}]
    assert cuentas.valor("SELECT count(*) FROM abasto.preferencia_aviso") == 0

@pytest.mark.bd
def test_preferencias_rechazan_campos_de_contexto(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    r = guardar(cuentas, ana, [{"evento": "invitacion.aceptada", "por_correo": True, "usuario_id": str(uuid4())}])
    assert (r.status_code, r.json()["error"]["campos"][0]["campo"], r.json()["error"]["campos"][0]["codigo"]) == (422, "[0].usuario_id", "CAMPO_NO_PERMITIDO")

def test_roles_por_destino_cubren_todo_el_catalogo() -> None:
    assert set(ROLES_POR_DESTINO) == set(Destino)
    assert roles_que_pueden_recibir("traslado.enviado") == {"encargado_sucursal"}
    assert roles_que_pueden_recibir("empresa.limite_alcanzado") == {"administrador", "super_admin"}
    assert roles_que_pueden_recibir("corrida.exitosa") == {"administrador", "comprador", "encargado_sucursal"}

def test_eventos_de_etapa_2_son_los_de_01() -> None:
    marcados = {e for f in tabla_markdown(RUTAS_CAPITULOS["01"], "7.2 Catálogo de avisos y entrega por defecto") if "[E2]" in f["Evento"] for e in re.findall(r"`([a-z0-9_]+\.[a-z0-9_]+)`", f["Evento"])}
    assert EVENTOS_ETAPA_2 == marcados
```

- [ ] **Step 3: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/auditoria/test_consulta_auditoria.py apps/api/pruebas/avisos/test_bandeja.py apps/api/pruebas/avisos/test_preferencias.py apps/api/pruebas/aislamiento/test_rutas.py -v`
Expected: error de colección `ModuleNotFoundError: No module named 'abasto_api.avisos.preferencias'` en `test_preferencias.py`; en `test_consulta_auditoria.py` y `test_bandeja.py`, `404 NO_ENCONTRADO` donde se esperaba 200 o 403 (las rutas no existen); en `test_rutas.py`, `test_cada_ruta_del_contrato_tiene_su_caso` falla con las 7 rutas sobrantes (`GET /api/v1/auditoria`, `GET /api/v1/plataforma/auditoria`, las 3 de `notificaciones` y las 2 de `preferencias_aviso`), `test_plataforma_con_quien_no_es_super_admin_da_403` y `test_ninguna_ruta_edita_ni_borra_la_auditoria` fallan, y `test_cada_ruta_con_cada_actor` falla en esas 7 rutas (404 donde se esperaba 401 o 403) y pasa en las 23 de las Tareas 10 a 12. Si una de esas 23 falla, es un defecto de su tarea: se corrige en esta rama y se anota en "Desviaciones" (como la T13-7).

- [ ] **Step 4: Implementar la consulta de la auditoría y sus rutas**

- `esquemas/auditoria.py`: los dos modelos de Interfaces.
- `auditoria/consulta.py`: `consulta_auditoria()` selecciona de `Auditoria` `id`, `instante`, `actor_tipo`, `actor_usuario_id`, `acceso_soporte_id`, `accion`, `entidad`, `entidad_id`, `antes`, `despues` y `detalle`, más `usuario.nombre`, `usuario.eliminado_en IS NOT NULL` (`eliminado`), `membresia.rol` y `entidad_nombre` (`case(*((Auditoria.entidad == nombre, subconsulta(Auditoria.entidad_id)) for nombre, subconsulta in NOMBRE_DE_ENTIDAD.items()), else_=None)`), con `WHERE dentro_de_la_retencion()`. `NOMBRE_DE_ENTIDAD["membresia"]` es `select(Usuario.nombre).join(Membresia, Membresia.usuario_id == Usuario.id).where(Membresia.id == id_).scalar_subquery()`; las demás son `select(<columna>).where(<Tabla>.id == id_).scalar_subquery()`. `listar_auditoria` aplica `aplicar(consulta_auditoria(), parametros, especificacion, clave_hmac)`, ejecuta, toma `filas_de_la_pagina`, arma cada `FilaAuditoria` con `nombre_del_actor(actor_tipo, nombre, eliminado)` (`super_admin` → `NOMBRE_SOPORTE`; `sistema` → `NOMBRE_SISTEMA`; `abastin` → `NOMBRE_ABASTIN`; `usuario` con `eliminado` o `nombre` nulo → `NOMBRE_USUARIO_ELIMINADO`; si no, el nombre), `rol` = `membresia.rol` solo si `actor_tipo == "usuario"` y no `eliminado`, y `accion_texto = texto_de(accion)`, y devuelve `RespuestaLista(datos=..., pagina=armar_pagina(filas, parametros, especificacion, clave_hmac, None))`.
- `rutas/auditoria.py`: `enrutador = APIRouter(prefix="/auditoria")`; `GET ""` con `dependencies=dependencias_de_empresa(Accion.AUDITORIA_VER)`, `response_model=RespuestaLista[FilaAuditoria]`: `parametros = leer_parametros(solicitud.query_params, ESPECIFICACION_AUDITORIA, solicitud.app.state.claves)`, abre `abrir_transaccion(solicitud, solicitud.state.contexto_solicitud)` y llama a `listar_auditoria` con `solicitud.app.state.config.cursor_clave_hmac.get_secret_value().encode()`.
- `rutas/plataforma.py`: `GET /auditoria` en `enrutador_de_plataforma()` con `dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_AUDITORIA_VER)` y `ESPECIFICACION_AUDITORIA_PLATAFORMA`; la política Esp de `auditoria` deja ver solo `empresa_id` nulo en contexto de plataforma (RF-BD-006.CA6), así que la consulta es la misma.
- Ni una ruta `POST`, `PUT`, `PATCH` ni `DELETE` bajo `/auditoria` (RF-SEG-024.CA5): las peticiones con esos métodos caen en el 404 `NO_ENCONTRADO` de B0.

Run: `uv run pytest apps/api/pruebas/auditoria/test_consulta_auditoria.py -v`
Expected: `9 passed` (con los 2 casos de `test_comprador_y_encargado_no_ven_la_auditoria`).

- [ ] **Step 5: Implementar la bandeja y las preferencias**

- `esquemas/avisos.py`: los modelos de Interfaces.
- `avisos/bandeja.py`: `contextos_de_la_bandeja` devuelve, si `identidad.es_super_admin`, el contexto de plataforma de T13-11; si no, en una transacción de usuario (`abrir_transaccion`) lee `SELECT empresa_id FROM app.empresas_del_usuario(:usuario_id)` y, por cada una, `armar_contexto_de_empresa(motor, identidad, empresa_id)` (salta las que lanzan `SIN_EMPRESA_ACTIVA` o `MEMBRESIA_DESACTIVADA`). La consulta base es `select(Notificacion.id, Notificacion.empresa_id, Empresa.nombre_fantasia.label("empresa_nombre"), Notificacion.evento, Notificacion.texto, Notificacion.entidad, Notificacion.entidad_id, Notificacion.cantidad_agrupada, Notificacion.leida_en, Notificacion.creado_en).join(Empresa, Empresa.id == Notificacion.empresa_id).where(Notificacion.usuario_id == identidad.usuario_id)`. `listar_bandeja` corre `aplicar(base, parametros, ESPECIFICACION_BANDEJA, clave_hmac)` en cada contexto, une las filas, las ordena por `(creado_en, id)` descendente (o ascendente con `orden=creado_en`), se queda con `limite + 1` y arma la página con `armar_pagina(..., None)`; sin contextos, no abre transacciones y devuelve la lista vacía (después de `leer_parametros`, para que un parámetro malo siga dando 422). `marcar_leida` recorre los contextos y en cada uno ejecuta `UPDATE abasto.notificacion SET leida_en = now() WHERE id = :id AND usuario_id = :usuario_id AND leida_en IS NULL`; después, `SELECT` de la fila con la consulta base y `Notificacion.id == :id`; la primera transacción que la ve la devuelve; si ninguna, 404 `NO_ENCONTRADO`. `marcar_todas_leidas` ejecuta en cada contexto `UPDATE abasto.notificacion SET leida_en = now() WHERE usuario_id = :usuario_id AND leida_en IS NULL` y suma `rowcount`.
- `avisos/preferencias.py`: `ROLES_POR_DESTINO` con `RolMembresia` (los tres roles para `usuarios_de_la_empresa` y `personas`; `administrador` para `administradores`, `administradores_de_empresas_del_usuario` y `demas_administradores_de_empresas_del_usuario`; `administrador` y `"super_admin"` para `segun_quien_movio`). `roles_que_pueden_recibir(evento)` une los roles de `CATALOGO[evento].destinos`. `eventos_para(roles)` recorre `CATALOGO` en orden y deja los que no están en `EVENTOS_ETAPA_2`, no lanzan `DestinoNoDisponible` en `verificar_destinos` y comparten algún rol con `roles`. `leer_preferencias` lee en una transacción de usuario `SELECT evento, por_correo FROM abasto.preferencia_aviso WHERE usuario_id = app.usuario_actual()` y devuelve por cada evento de `eventos_para(roles_del_usuario(...))` `PreferenciaSalida(evento, por_correo = obligatorio or <fila> or correo_por_defecto, es_obligatorio = obligatorio, por_defecto = correo_por_defecto)` (la fila manda sobre el defecto). `guardar_preferencias` valida primero todas las entradas (en orden: evento fuera de `eventos_para` → `VALOR_NO_PERMITIDO` con el mensaje de `MENSAJE_POR_CAMPO`, salvo que sea obligatorio, que lleva `TEXTO_AVISO_OBLIGATORIO`; evento repetido → `VALOR_NO_PERMITIDO`), lanza un solo `ErrorAbasto(CodigoError.VALIDACION, campos=[...])` con el primer error por entrada, y si no hay errores hace, en una transacción de usuario, `INSERT INTO abasto.preferencia_aviso (usuario_id, evento, por_correo) VALUES (app.usuario_actual(), :evento, :por_correo) ON CONFLICT (usuario_id, evento) DO UPDATE SET por_correo = EXCLUDED.por_correo` por entrada, y devuelve `leer_preferencias`.
- `rutas/notificaciones.py` y `rutas/preferencias_aviso.py`: las rutas de Interfaces con `dependencias_de_usuario()` y el permiso de `Accion.CUENTA_PROPIA` como en `rutas/usuarios.py` de la Tarea 10, y `solicitud.app.state.motores.api`. `PUT /preferencias_aviso` declara `entradas: list[PreferenciaEntrada]` como cuerpo.
- `aplicacion.py`: incluye `auditoria.enrutador`, `notificaciones.enrutador` y `preferencias_aviso.enrutador` en el enrutador de `/api/v1`.
- `rutas/invitaciones.py`: solo si en `main` el rechazo del super-admin de `POST /invitaciones/aceptar` va después de `app.buscar_invitacion`, se mueve al principio (T13-7).

Run: `uv run pytest apps/api/pruebas/avisos/test_bandeja.py apps/api/pruebas/avisos/test_preferencias.py -v`
Expected: `15 passed`: `test_bandeja.py` 5 y `test_preferencias.py` 10 (con los 5 casos de `test_preferencias_no_validas_no_guardan_nada`).

- [ ] **Step 6: Regenerar el contrato y ver pasar el barrido**

Run: `uv run python -m abasto_api.contrato exportar && npm run tipos:api -w apps/web && uv run pytest apps/api/pruebas/aislamiento/test_rutas.py apps/api/pruebas/auditoria/test_consulta_auditoria.py apps/api/pruebas/avisos -v`
Expected: en `test_rutas.py`, `43 passed`: `test_cada_ruta_con_cada_actor` 30 (una por caso), `test_id_de_otra_empresa_da_404_sin_cambios` 8, `test_plataforma_con_quien_no_es_super_admin_da_403` 1 y las 4 que no tocan la base; junto con las de los Steps 4 y 5, `67 passed` (y las demás de `apps/api/pruebas/avisos` de la Tarea 7, en verde). Si el contrato trae además `GET /api/v1/salud/trabajador` u otra ruta pública de B0, se agrega su caso `CasoRuta("Público", "publica", None)` y el total sube en 1 por ruta.

- [ ] **Step 7: Corregir 07**

En `docs/requerimientos/07-modelo-de-datos-y-api.md`, RF-API-008 (la columna "Roles" no cambia):
- `GET /api/v1/auditoria`: entrada "Filtros `entidad`, `entidad_id`, `accion`, `actor_usuario_id`, `actor_tipo`, `acceso_soporte_id`, `instante_desde`, `instante_hasta` (01 RF-PLAT-101.CA2); orden `instante` (por defecto `-instante`); solo filas dentro de `retencion_auditoria_meses` (06 RF-SEG-024.CA1)"; salida "Lista sin total de `{id, instante, actor {tipo, usuario_id, nombre, rol}, acceso_soporte_id, accion, accion_texto, entidad, entidad_id, entidad_nombre, antes, despues, detalle}` (01 RF-PLAT-101.CA1 y CA4)".
- `GET /api/v1/notificaciones`: salida "Lista sin total, de la más nueva a la más antigua, de los avisos propios en todas las empresas con membresía activa (y la bandeja de plataforma del super-admin): `{id, empresa_id, empresa_nombre, evento, texto, entidad, entidad_id, cantidad_agrupada, leida_en, creado_en}`; sin empresas, la lista vacía".
- `POST /api/v1/notificaciones/{id}/marcar_leida`: salida "Notificación; si ya estaba leída, la misma sin cambios; 404 `NO_ENCONTRADO` si no es un aviso propio".
- `PUT /api/v1/preferencias_aviso`: salida "Igual. Guarda solo los eventos enviados. Rechaza todo el cuerpo con 422 `VALIDACION` (`VALOR_NO_PERMITIDO` en `[i].evento`) si un evento es obligatorio en 01 §7.2 («Este aviso siempre llega por correo.»), su rol no puede recibirlo o va repetido".

En RF-API-016, a la salida de `GET /api/v1/plataforma/auditoria` se le agrega: "En B1, solo las filas de plataforma con los filtros `accion`, `entidad_id`, `instante_desde` e `instante_hasta`; el filtro `empresa_id` y el resumen de `app.auditoria_soporte_resumen` llegan en B2 (06 RF-SEG-024.CA4)". Cada cambio cita la decisión de esta tarea (T13-1 a T13-5). `test_los_casos_coinciden_con_07_y_con_la_matriz` sigue en verde porque las celdas "Roles" no cambian.

- [ ] **Step 8: Verificación completa**

Run: `uv run python -m abasto_api.contrato verificar && git diff --exit-code apps/web/src/api/esquema.d.ts; uv run python -m infra.ci.verificar_local`
Expected: `verificar` sin mensaje (el contrato ya se exportó en el Step 6 y está en el commit), el diff de los tipos vacío después de regenerarlos, y todo en verde: la verificación `aislamiento` corre `test_rutas.py` sin saltos ni `xfail` (el `conftest.py` de la carpeta los convierte en fallas, RF-PRU-003.CA7), la de controles por ruta de la Tarea 9 ve `PUT /api/v1/preferencias_aviso` sin `If-Match` como excepción permitida, la de reglas de permiso de la Tarea 8 no encuentra literales de rol fuera de la matriz (`ROLES_POR_DESTINO` usa `RolMembresia`), la regla de sesiones no ve transacciones fuera del adaptador, y `permisos.generado.json` y el contrato al día.

- [ ] **Step 9: Commit**

```bash
git add apps/api/src/abasto_api/auditoria/consulta.py apps/api/src/abasto_api/avisos apps/api/src/abasto_api/esquemas apps/api/src/abasto_api/rutas apps/api/src/abasto_api/aplicacion.py apps/api/pruebas apps/api/openapi.json apps/web/src/api docs/requerimientos/07-modelo-de-datos-y-api.md
git commit -m "feat(api): auditoría, bandeja de avisos y barrido de permisos por ruta"
```

Si el Step 0 creó la revisión, se agregan también `apps/api/migraciones/versions` e `infra/sql/matriz_grants.csv`.
