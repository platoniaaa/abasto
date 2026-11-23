### Task 8: Autenticación de la API, contexto por solicitud, permisos y tasa

**Revisión de Alembic (D43):** no. `usuario_id` de `app.sesion_vigente` ya viene de la Tarea 5 (D33, decisión 5.11); esta tarea no está en la cadena y puede correr junto a otras.

Cumple 06 RF-ARQ-005.CA3, CA4, CA5 y CA6 (la parte de la API: aceptar las dos claves; la rotación programada la configura la Tarea 14); 07 RF-API-002.CA1, CA2, CA5 (solo términos pendientes; el segundo factor está en "Diferidos con motivo", C3), CA6 y CA8 (la parte de `usuario.ultimo_acceso_en`; la regla de `empresa.ultima_actividad_en` la aplica y la prueba la Tarea 10 con 01 RF-PLAT-013, con la misma marca); 07 RF-API-007.CA1; 06 RF-SEG-003.CA2 (cierra el adelanto de B0), RF-SEG-003.CA3, RF-SEG-012.CA2 (la parte de la API; la web repite la acción en la Tarea 17) y CA3, RF-SEG-017.CA2 a CA5, RF-SEG-026.CA4; 01 RF-PLAT-007.CA3 y CA4, RF-PLAT-012.CA4, RF-PLAT-040.CA1, CA3, CA4 y CA5, RF-PLAT-042.CA1 a CA3, RF-ADM-001.CA3 (la parte de la API; la página la hace la Tarea 15) y RNF-PLAT-003.CA1; y las entradas 3 y 5 del Review Focus (`test_token_vigente_de_sesion_cerrada`, `test_rotacion_acepta_las_dos_claves`, `test_reautenticacion_vencida`).

Esta tarea no requiere al fundador: no usa cuentas externas. La desviación D33 la aprueba el dueño de 07 antes de unir la Tarea 5, que es la que crea `app.sesion_vigente` con `usuario_id`. Esta tarea no crea revisiones de Alembic.

**Decisiones del plan de esta tarea.** El controlador las copia a la tabla "Desviaciones y decisiones del plan" del encabezado al unir las partes (D33 a D35 son números propuestos; si ya están tomados, toma los siguientes).

- **D33** · 07 §3.3.4 dice que `app.sesion_vigente` devuelve "solo `auth_user_id`, `organizacion_activa_id`, `expira_en` y" `reautenticado_en` (D15). Decisión del plan: devuelve además `usuario_id` (el `abasto.usuario.id` de ese `auth_user_id`, nulo si el usuario tiene `eliminado_en`). La función la crea así la Tarea 5 (decisión 5.11, corrección de la revisión del plan) y esta tarea no crea ninguna revisión de Alembic. — Por qué: la API recibe `sub` = `auth_user_id`, pero la RLS de `usuario` (07 RF-BD-006.CA5) solo deja ver la fila del usuario del contexto, y para fijar ese contexto hace falta su `id`; sin empresa activa (registro, invitación, `GET /api/v1/sesion`) no hay otra forma de resolverlo sin una función de puerta nueva. Aprueba 07. — Costo si me equivoco: si el dueño de 07 la rechaza, una función de puerta propia `app.usuario_de_sesion(p_sid text)` reemplaza la columna: una revisión y el cuerpo de `resolver_sesion` (medio día). La prueba de la columna es `test_sesion_vigente_entrega_solo_cinco_columnas` de la Tarea 5.
- **D34** · 06 RF-ARQ-005.CA4 dice que toda falla de CA3 responde 401 `NO_AUTENTICADO`; 07 RF-API-002.CA1 y el catálogo de 07 RF-API-003 dicen `NO_AUTENTICADO` solo sin token y `SESION_INVALIDA` con un token que falla. Decisión del plan: rige 07 (sin token, `NO_AUTENTICADO`; con token que falla en firma, `kid`, algoritmo, `iss`, `aud`, `exp`, datos que faltan, JWKS inalcanzable o `app.sesion_vigente`, `SESION_INVALIDA`), siempre con `detalle = {}` y el mismo mensaje, que cumple el "sin detalle de cuál falló" de 06. Esta tarea corrige el texto de 06 RF-ARQ-005.CA4 citando 07 RF-API-002.CA1. — Por qué: 07 es el dueño del catálogo, y la web necesita distinguir "entra" de "tu sesión terminó". — Costo si me equivoco: cambiar un código en `token.py` y 4 aserciones.
- **D35** · 07 RF-API-007.CA1 no ubica el límite de tasa (429) ni la reautenticación (403) en el orden. Decisión del plan: la tasa general por usuario (`tasa_api_lectura_por_minuto`, `tasa_api_escritura_por_minuto`) va justo después de la sesión, porque necesita al usuario y debe frenar antes de cualquier lectura de la base; las tasas por empresa (`tasa_invitaciones_por_dia` y las de B3 a B7) van como dependencia de su ruta, después del permiso; la reautenticación incondicional va después del permiso y la que depende del cuerpo (dar el rol Administrador, Tarea 12) se comprueba en cuanto se conoce, después del cuerpo (422) y antes de la revisión (412). — Por qué: así la misma situación da siempre el mismo error, que es lo que pide RF-API-007. — Costo si me equivoco: mover dos entradas de `ORDEN_DE_CONTROLES` y regenerar 21 casos.
- Decisión del plan: el token lleva `reauth_en` como NumericDate (segundos Unix, como `iat`) o `null`, y `emp` como texto uuid o `null`; la Tarea 14 lo emite así. `exigir_reautenticacion` usa el `reauth_en` del token (06 RF-SEG-012.CA3: "debe viajar en el token") y lo guarda en el `detalle` de la auditoría de la acción como `reautenticado_en`. — Por qué: el token es la única fuente firmada que llega con la petición, y la web pide un token nuevo en cada llamada (Tarea 14). — Costo si me equivoco: si la web reutiliza tokens, una reautenticación recién hecha tarda hasta 5 min en valer; se corrige leyendo `reautenticado_en` de `app.sesion_vigente` (1 línea y 1 prueba).
- Decisión del plan: el contexto se resuelve con dos transacciones de solo lectura, sin datos de negocio, antes de la transacción de la ruta: (1) "sesión", con `rol = 'usuario'`, sin empresa ni usuario, que solo llama a `app.sesion_vigente`; (2) "membresía", con el usuario ya resuelto y, si hay `emp`, con `empresa_id = emp`, `rol = 'encargado_sucursal'` y `sucursal_ids = ()`, el contexto de menos privilegio del catálogo, que lee la fila propia de `usuario`, la `membresia`, sus `membresia_sucursal` con sucursal activa, la `empresa` y `terminos_version_vigente`. Ninguna de las dos escribe. — Por qué: 06 RF-SEG-003.CA3 pide leer "con ese contexto la membresía del usuario y el estado de la empresa", y `rol = 'usuario'` solo vale sin empresa (07 RF-BD-004.CA4). — Costo si me equivoco: dos idas a la base más por petición; si el monitoreo muestra que pesan, se unen en una función de puerta (1 tarea).
- Decisión del plan: los números de 06 que no tienen clave en 00 §8 van como constantes con nombre que citan su CA, como `CUERPO_MAX_BYTES` en B0: `JWKS_EN_MEMORIA_MAX_SEGUNDOS = 600` y `TOLERANCIA_RELOJ_SEGUNDOS = 30` (RF-ARQ-005.CA3), `RECARGA_CLAVES_SEGUNDOS = 300` (RF-SEG-017.CA4). Se agregan dos tiempos técnicos, como `ESPERA_CONEXION_SEGUNDOS` en B0: `JWKS_REFRESCO_MIN_SEGUNDOS = 30` (un `kid` desconocido vuelve a pedir el JWKS a lo más una vez cada 30 s, para que un token inventado no haga que la API golpee a la web en cada petición) y `ESPERA_JWKS_SEGUNDOS = 5`. — Costo si me equivoco: si 00 quiere claves, se mueven a `configuracion_plataforma` (una fila por clave y una línea en `ClavesSolicitud`).
- Decisión del plan: si el JWKS no responde y no hay claves en memoria vigentes, la petición responde 401 `SESION_INVALIDA` y el error va al monitoreo. — Por qué: el catálogo de `SERVICIO_NO_DISPONIBLE` no tiene `servicio = 'web'`, y si la web está caída tampoco puede llamar a la API. — Costo si me equivoco: un código nuevo en 07 y una rama en `token.py`.
- Decisión del plan: los contadores de tasa son ventanas móviles en memoria (una cola de instantes por clave y sujeto, de largo ≤ límite); `_por_minuto` son 60 s, `_por_hora` 3.600 s y `_por_dia` 86.400 s móviles, no el día calendario de Santiago. Solo cuentan los consumos aceptados. `Retry-After` es `ceil(instante más antiguo + ventana − ahora)`. — Por qué: es exacto, se prueba con un reloj falso y la memoria queda acotada; B1 corre una sola instancia (D2 de B0), que es la condición de RF-SEG-017.CA2 para el contador en memoria. — Costo si me equivoco: si el fundador quiere el día calendario, cambia `ventana_de` (1 función, 2 pruebas); el contador compartido en Postgres llega con la segunda instancia (B10).
- Decisión del plan: `httpx` pasa de dependencia de desarrollo a dependencia de `apps/api` con la misma versión fijada (0.28.1, con más de 14 días); no se descarga nada nuevo. — Por qué: la API pide el JWKS por HTTP de forma asíncrona.
- Decisión del plan: dos variables nuevas, no secretas, en `Configuracion` y `.env.example`: `ABASTO_WEB_ORIGEN` (el `iss` esperado, el mismo valor que `BETTER_AUTH_URL` de la web) y `ABASTO_WEB_JWKS_URL`; en `pruebas` y `produccion` deben ser `https://`. En local, `infra.local.preparar_env` escribe `http://localhost:3000` y `http://localhost:3000/api/auth/jwks`.
- Decisión del plan: `abasto_api/permisos.py` se llama `Accion` como dice D24, aunque `abasto_api/auditoria/acciones.py` (Tarea 4) también tiene un `Accion`; quien use los dos importa el de la auditoría como `AccionAuditoria`. Las celdas parciales del super-admin en 01 §3.5 ("Resumen de la ficha", "Solo los Administradores", "En el panel", "Registrarla y moverla", "A pedido escrito", "Pedirlo y terminarlo antes", "Solo acciones de plataforma", "Solo la invitación del primer Administrador de un alta asistida") no dan la acción de empresa: se modelan como seis acciones de plataforma (`PARCIALES_SA`). Para 01 RF-PLAT-042.CA2 la matriz trae ya cuatro acciones de 00 §9 (`productos.ver`, `productos.editar`, `proveedores.ver`, `proveedores.editar`); el resto de 00 §9 lo agrega cada bloque con su fila. — Costo si me equivoco: renombrar una acción es regenerar `permisos.generado.json`.

**Files:**
- Create: `apps/api/src/abasto_api/autenticacion/__init__.py`, `token.py`, `contexto.py`, `reautenticacion.py`, `tasa.py`, `actividad.py`, `alcance.py`; `apps/api/src/abasto_api/controles.py`; `apps/api/src/abasto_api/permisos.py`; `apps/api/src/abasto_api/rutas/plataforma.py`; `apps/web/src/lib/permisos.generado.json` (generado, no se edita a mano); `apps/web/src/lib/permisos.ts`
- Modify: `apps/api/pyproject.toml` (`httpx` a `dependencies`); `uv.lock`; `apps/api/src/abasto_api/config.py` (`web_origen`, `web_jwks_url`); `apps/api/src/abasto_api/contrato.py` (valores sintéticos de las dos variables); `apps/api/src/abasto_api/claves.py` (`ClavesSolicitud`); `apps/api/src/abasto_api/aplicacion.py` (estado, `MiddlewareActividad`, enrutador de plataforma, parámetro `reloj`); `apps/api/src/abasto_api/errores/catalogo.py` (mensajes por defecto de los códigos que emite esta tarea); `infra/ci/importaciones.py` (`reglas_de_permiso_fuera_de_la_matriz`); `.env.example` e `infra/local/preparar_env.py` (`ABASTO_WEB_ORIGEN`, `ABASTO_WEB_JWKS_URL`); `apps/api/pruebas/conftest.py` (fixtures nuevas; `config_migrada` y `config_pruebas` agregan `ABASTO_WEB_ORIGEN` y `ABASTO_WEB_JWKS_URL`); `apps/api/pruebas/unitarias/test_config.py` (las dos variables obligatorias y el `https://` fuera de local y CI); `docs/requerimientos/06-arquitectura-seguridad-y-rnf.md` (RF-ARQ-005.CA4, D34); `docs/runbooks/rotar-secreto.md` (sección "Clave de firma del token"); `docs/operacion/versiones.md` (`httpx` en ejecución)
- Test: `apps/api/pruebas/utiles_auth.py`; `apps/api/pruebas/unitarias/test_verificador_token.py`, `unitarias/test_permisos.py`, `unitarias/test_controles.py`, `unitarias/test_tasa.py`; `apps/api/pruebas/calidad/test_permisos_exportados.py`, `calidad/test_entradas_sin_contexto.py`; `apps/api/pruebas/api/test_autenticacion.py`, `api/test_contexto.py`, `api/test_controles.py`, `api/test_reautenticacion.py`, `api/test_tasa.py`, `api/test_actividad.py`; `apps/web/src/lib/permisos.test.ts`

**Interfaces:**
- Consumes:
  - Tarea 1: `PyJWT[crypto]` (EdDSA con `cryptography`); el esquema `better_auth` con `user`, `session` (con `reautenticado_en`, D15) y los nombres de columna del DDL `apps/api/migraciones/datos/better_auth_<v>_esquema.sql`, que `utiles_auth.py` usa tal cual.
  - Tarea 2: `ContextoC7` (`empresa_id`, `usuario_id`, `rol`, `sucursal_ids`, `acceso_soporte_id`, `es_plataforma`, `actor_tipo`, `solicitud_id`, con los tipos que fija la Tarea 2; `sucursal_ids` es `"todas"` o una tupla de uuid), `sesion_de_empresa(motor, contexto)` y `sesion_de_plataforma(motor, contexto)` de `abasto_api/bd/adaptador.py` (con `empresa_id = None` y `rol = 'usuario'` para las rutas U sin empresa, 07 §3.12), que esta tarea llama siempre como `adaptador.sesion_de_empresa(...)` (atributo del módulo, para que las pruebas lo espíen); `app.fijar_contexto` con `CONTEXTO_INVALIDO` (P0001); `app.sucursal_permitida`.
  - Tarea 3: `abasto.sucursal`, `abasto.membresia`, `abasto.membresia_sucursal` con sus columnas de 07 §3.4.1.
  - Tarea 4: `registrar_auditoria(sesion, accion, entidad, entidad_id, antes, despues, detalle)` y `abasto_api.auditoria.acciones.Accion` (se usa `Accion("membresia.rol_cambiado")`).
  - Tarea 5: `app.sesion_vigente(p_sid text)` con las columnas `auth_user_id`, `organizacion_activa_id`, `expira_en`, `reautenticado_en` y `usuario_id` (D33, decisión 5.11), `app.revocar_sesiones_usuario(p_usuario_id uuid)`, `app.espejo_usuario` (insertar en `better_auth."user"` crea `abasto.usuario`) y `app.espejo_miembro`.
  - B0: `Configuracion`, `cargar_configuracion`, `ClavesPlataforma`, `leer_claves_plataforma`, `ErrorAbasto`, `CodigoError`, `ESTADO_HTTP`, `MENSAJE_POR_DEFECTO` (`reintentar_en_segundos` sale como `Retry-After`), `solicitud_actual`, `ModeloEntrada`, `CAMPOS_DE_CONTEXTO`, `Instante`, `ZONA_SANTIAGO`, `crear_aplicacion`, `PREFIJO_API`, `capturar_excepcion`, `cliente_de`, `base_desechable`, `config_migrada`, `conexion_admin`, `UrlsBase` (con `.auth` y `.admin`), `tabla_markdown`, `criterio_de`, `claves_tasa_de_06`, `RUTA_06`, `RUTA_07`, `RUTAS_CAPITULOS`.
- Produces:
  - `autenticacion/token.py`:
    - `AUDIENCIA_API = "abasto-api"`; `ALGORITMO = "EdDSA"`; `TOLERANCIA_RELOJ_SEGUNDOS = 30`; `JWKS_EN_MEMORIA_MAX_SEGUNDOS = 600`; `JWKS_REFRESCO_MIN_SEGUNDOS = 30`; `ESPERA_JWKS_SEGUNDOS = 5`; `DATOS_OBLIGATORIOS = ("iss", "aud", "sub", "sid", "emp", "sa", "iat", "exp", "jti")`.
    - `@dataclass(frozen=True) class ClaimsToken: sub: str; sid: str; emp: UUID | None; sa: bool; reauth_en: datetime | None; iat: datetime; exp: datetime; jti: str` (instantes con zona UTC).
    - `class VerificadorToken: def __init__(self, jwks_url: str, emisor: str, cliente: httpx.AsyncClient, reloj: Callable[[], float] = time.monotonic) -> None; async def verificar(self, token: str) -> ClaimsToken`. Acepta solo `alg = EdDSA` con una clave OKP Ed25519 del JWKS por su `kid`, con `iss == emisor`, `aud == AUDIENCIA_API`, `exp` con `leeway = TOLERANCIA_RELOJ_SEGUNDOS` y todos los `DATOS_OBLIGATORIOS`. Guarda el JWKS a lo más `JWKS_EN_MEMORIA_MAX_SEGUNDOS`; un `kid` desconocido lo vuelve a pedir si el último pedido tiene `JWKS_REFRESCO_MIN_SEGUNDOS` o más. Cualquier falla lanza `ErrorAbasto(CodigoError.SESION_INVALIDA)` con `detalle = {}`, y escribe en el registro el motivo (sin el token) con nivel `aviso`; el JWKS inalcanzable además va a `capturar_excepcion`.
    - `def token_de_la_solicitud(solicitud: Request) -> str`: el valor de `Authorization: Bearer <token>`; sin cabecera, con otro esquema o vacío, lanza `ErrorAbasto(CodigoError.NO_AUTENTICADO)`. Nunca lee cookies.
  - `autenticacion/contexto.py`:
    - `ROL_RESOLUCION_MEMBRESIA = "encargado_sucursal"`; `EstadoEmpresa = Literal["activa", "suspendida", "por_eliminar", "eliminada"]`.
    - `RUTAS_PUBLICAS: frozenset[tuple[str, str]]` = `{("GET", "/api/v1/salud"), ("GET", "/api/v1/salud/lista"), ("GET", "/api/v1/salud/trabajador"), ("GET", "/api/v1/openapi.json"), ("GET", "/api/v1/docs"), ("GET", "/api/v1/docs/oauth2-redirect")}` y `def registrar_ruta_publica_con_token(metodo: str, ruta: str) -> None` (las rutas "Público (token)" de 07 §3.12 se agregan desde la tarea que las crea).
    - `RUTAS_CON_TERMINOS_PENDIENTES: frozenset[tuple[str, str]]` = `{("GET", "/api/v1/sesion"), ("POST", "/api/v1/usuarios/yo/aceptar_terminos"), ("POST", "/api/v1/usuarios/yo/eliminar")}` (07 RF-API-002.CA5).
    - `@dataclass(frozen=True) class ContextoSolicitud: contexto: ContextoC7; usuario_id: UUID; auth_user_id: str; sid: str; es_super_admin: bool; terminos_pendientes: bool; terminos_version_vigente: str; reauth_en: datetime | None; ultimo_acceso_en: datetime | None; membresia_id: UUID | None; empresa_estado: EstadoEmpresa | None; eliminacion_programada_en: datetime | None`.
    - Dependencias de FastAPI, que dejan el resultado en `solicitud.state.contexto_solicitud`: `async def contexto_de_usuario(solicitud: Request) -> ContextoSolicitud` (rol `usuario`, sin empresa; sesión → tasa general → términos); `async def contexto_de_usuario_con_terminos_pendientes(solicitud: Request) -> ContextoSolicitud` (igual, sin el control de términos; solo para `RUTAS_CON_TERMINOS_PENDIENTES`); `async def contexto_de_sesion(solicitud: Request) -> ContextoSolicitud` (solo `GET /api/v1/sesion`: no rechaza por términos, por empresa activa ni por estado; deja `empresa_estado` y `membresia_id` en `None` si no hay membresía activa); `async def contexto_de_empresa(solicitud: Request) -> ContextoSolicitud` (sesión → tasa → términos → empresa activa → estado `activa`); `def contexto_de_empresa_admitiendo(estados: Mapping[EstadoEmpresa, frozenset[str]]) -> Callable[[Request], Awaitable[ContextoSolicitud]]` (admite además esos estados para esos roles; para las excepciones de 07 RF-API-002.CA6, que llegan en B2); `async def contexto_de_plataforma(solicitud: Request) -> ContextoSolicitud` (sesión → tasa → términos → `usuario.es_super_admin`; si no, 403 `SIN_PERMISO` con `mensaje = "No tienes permiso para ver esta página."` y `detalle = {"accion": "plataforma.panel"}`; si sí, `ContextoC7(empresa_id=None, rol="plataforma", sucursal_ids="todas", es_plataforma=True, actor_tipo="super_admin", ...)`).
    - Los rechazos: sin membresía en `emp`, con la empresa `eliminada`, o con un super-admin que trae `emp` (por `sa` del token o por `CONTEXTO_INVALIDO` de `app.fijar_contexto`), 403 `SIN_EMPRESA_ACTIVA`; membresía `desactivada`, 403 `MEMBRESIA_DESACTIVADA`; empresa `suspendida`, 403 `EMPRESA_SUSPENDIDA` con `detalle = {"estado": "suspendida"}`; `por_eliminar`, 403 `EMPRESA_POR_ELIMINAR` con `detalle = {"estado": "por_eliminar", "eliminacion_programada_en": <Instante>}`; términos, 403 `TERMINOS_PENDIENTES` con `detalle = {"terminos_version_vigente": <texto>}`. `terminos_version_vigente` se lee en cada petición, sin caché (01 RF-PLAT-007.CA4).
    - `C7` que arma: `empresa_id = emp`; `usuario_id` de `app.sesion_vigente`; `rol` de la membresía; `sucursal_ids = "todas"` salvo el Encargado, que lleva la tupla ordenada de sus `membresia_sucursal` cuya sucursal tiene `activa` y `eliminado_en IS NULL` (vacía si no hay ninguna, nunca `"todas"`); `acceso_soporte_id = None` (B2); `es_plataforma = False`; `actor_tipo = "super_admin"` si `es_super_admin`, si no `"usuario"`; `solicitud_id = solicitud_actual.get()`.
    - `def abrir_transaccion(solicitud: Request, contexto: ContextoSolicitud) -> AbstractAsyncContextManager[AsyncSession]`: `adaptador.sesion_de_plataforma` si `contexto.contexto.es_plataforma`, si no `adaptador.sesion_de_empresa`, con `solicitud.app.state.motores.api`. Es como abren su transacción las rutas de las Tareas 9 a 13.
  - `autenticacion/reautenticacion.py`: `def verificar_reautenticacion(contexto: ContextoSolicitud, vigencia_minutos: int, ahora: datetime | None = None) -> datetime` (devuelve `reauth_en`; si es `None` o `ahora − reauth_en > vigencia_minutos`, lanza 403 `REAUTENTICACION_REQUERIDA`); `def exigir_reautenticacion() -> Callable[[Request], Awaitable[datetime]]` (dependencia con `reautenticacion_vigencia_minutos` de `ClavesSolicitud`); `def detalle_reautenticacion(instante: datetime) -> dict[str, str]` = `{"reautenticado_en": <isoformat en America/Santiago con segundos>}`, que se suma al `detalle` de `registrar_auditoria` (06 RF-SEG-012.CA3).
  - `autenticacion/tasa.py`: `RECARGA_CLAVES_SEGUNDOS = 300`; `VENTANA_POR_SUFIJO: Mapping[str, int] = {"_por_minuto": 60, "_por_hora": 3600, "_por_dia": 86400}`; `SUJETO_POR_CLAVE: Mapping[str, Literal["usuario", "empresa", "origen"]]` con la columna "Clave del conteo" de 06 RF-SEG-017; `@dataclass(frozen=True) class LimiteTasa: clave: str; limite: int; ventana_segundos: int`; `class LimitadorTasa: def __init__(self, reloj: Callable[[], float] = time.monotonic) -> None; def consumir(self, limite: LimiteTasa, sujeto: str) -> None` (429 `DEMASIADAS_SOLICITUDES` con `reintentar_en_segundos = n` y `mensaje = "Hiciste muchas solicitudes seguidas. Espera {n} segundos y vuelve a intentar."`, `detalle = {}`); `def claves_tasa_de_la_api(valores: Mapping[str, object]) -> dict[str, int]` (las `tasa_*` con sufijo de `VENTANA_POR_SUFIJO`; deja fuera `tasa_correo_cuenta_por_destinatario_hora`, que cuenta la web); `class CacheClavesSolicitud: def __init__(self, reloj: Callable[[], float] = time.monotonic) -> None; async def vigentes(self, motor: AsyncEngine) -> ClavesSolicitud` (carga en la primera llamada y relee con `leer_claves_plataforma` cuando pasaron `RECARGA_CLAVES_SEGUNDOS` o más desde la última carga; si la base falla, sigue con lo último y lo registra); `def exigir_tasa(clave: str) -> Callable[[Request], Awaitable[None]]` (sujeto `usuario_id` o `empresa_id` según `SUJETO_POR_CLAVE`).
  - `claves.py`: `class ClavesSolicitud(BaseModel)` (`frozen`): `tasas: Mapping[str, int]`, `reautenticacion_vigencia_minutos: int`, `actividad_resolucion_minutos: int`; `ClavesSolicitud.por_defecto()` (semilla) y `def limite(self, clave: str) -> LimiteTasa`.
  - `autenticacion/actividad.py`: `class MiddlewareActividad` (ASGI, dentro de `MiddlewareSolicitud`): si la respuesta empezó con estado < 400 y `scope["state"]` trae `contexto_solicitud` cuyo `ultimo_acceso_en` es nulo o tiene más de `actividad_resolucion_minutos`, ejecuta, después de enviar el cuerpo y en una transacción con `ContextoC7(empresa_id=None, usuario_id=<id>, rol="usuario", sucursal_ids=(), actor_tipo=<el de la solicitud>)`, `UPDATE abasto.usuario SET ultimo_acceso_en = now() WHERE id = app.usuario_actual() AND (ultimo_acceso_en IS NULL OR ultimo_acceso_en < now() - make_interval(mins => :minutos))`. Una falla se registra y va al monitoreo; nunca cambia la respuesta.
  - `autenticacion/alcance.py`: `def sucursal_permitida(columna: ColumnElement[UUID]) -> ColumnElement[bool]` (= `func.app.sucursal_permitida(columna)`), que usan las rutas con sucursal para el Encargado (01 RF-PLAT-042.CA1 y CA3; la lista de sucursales de la Tarea 11).
  - `controles.py`: `class Control(StrEnum)` con `SESION = "sesion"`, `TASA = "tasa"`, `SEGUNDO_FACTOR = "segundo_factor"`, `TERMINOS = "terminos"`, `EMPRESA_ACTIVA = "empresa_activa"`, `ESTADO_EMPRESA = "estado_empresa"`, `FUNCION_PLAN = "funcion_plan"`, `PERMISO = "permiso"`, `REAUTENTICACION = "reautenticacion"`, `EXISTENCIA = "existencia"`, `ENCABEZADOS = "encabezados"`, `CUERPO = "cuerpo"`, `REVISION = "revision"`, `ESTADO_ENTIDAD = "estado_entidad"`, `LIMITE_PLAN = "limite_plan"`; `ORDEN_DE_CONTROLES: tuple[Control, ...]` en ese orden; `ETIQUETA_07: Mapping[Control, str]` con el texto de cada tramo de 07 RF-API-007.CA1 (`"sesión (401)"`, `"segundo factor (403)"`, `"términos pendientes (403)"`, `"empresa activa o acceso de soporte (403)"`, `"estado de la empresa (403)"`, `"función del plan (403)"`, `"rol, sucursal y solo lectura (403)"`, `"existencia (404)"`, ``"encabezados `Idempotency-Key` e `If-Match` (428)"``, `"cuerpo (422)"`, `"revisión (412)"`, `"estado de la entidad (409)"`, `"límite del plan (409)"`; sin `TASA` ni `REAUTENTICACION`, D35); `CONTROLES_DIFERIDOS: Mapping[Control, str] = {Control.SEGUNDO_FACTOR: "B10 (C3)"}`; `def dependencias_de_empresa(accion: Accion, *, admitir: Mapping[EstadoEmpresa, frozenset[str]] | None = None, funcion: Callable[..., Awaitable[None]] | None = None, reautenticar: bool = False, existencia: Callable[..., Awaitable[object]] | None = None, encabezados: Sequence[Callable[..., Awaitable[object]]] = ()) -> list[params.Depends]` (en el orden de `ORDEN_DE_CONTROLES`; `funcion` y `encabezados` los entrega la Tarea 9); `def dependencias_de_usuario(*, terminos_pendientes: bool = False) -> list[params.Depends]`; `def dependencias_de_plataforma(accion: Accion, *, reautenticar: bool = False) -> list[params.Depends]`. El cuerpo (422) lo valida FastAPI después de todas las dependencias; revisión, estado de la entidad y límite van dentro de la ruta.
  - `permisos.py`: `class Actor(StrEnum)`: `SUPER_ADMIN = "super_admin"`, `SOPORTE_L = "soporte_lectura"`, `SOPORTE_LE = "soporte_escritura"`, `ADMINISTRADOR = "administrador"`, `COMPRADOR = "comprador"`, `ENCARGADO = "encargado_sucursal"`; `class Accion(StrEnum)` y `class TipoAccion(StrEnum)` (`APROBACION`, `GESTION_USUARIOS`, `AUTORIZACION_SOPORTE`, `BORRADO`, `OTRA`); `FILA_DE_01: Mapping[Accion, str]`; `PARCIALES_SA: Mapping[Accion, Accion]`; `TIPO: Mapping[Accion, TipoAccion]`; `TEXTO_DE_ACCION: Mapping[Accion, str]`; `def construir_matriz(acciones: type[StrEnum], explicitas: Mapping[Any, frozenset[Actor]], tipos: Mapping[Any, TipoAccion]) -> Mapping[Any, frozenset[Actor]]` (01 RF-PLAT-040.CA4: sin fila, `{ADMINISTRADOR, SOPORTE_LE}`, y solo `{ADMINISTRADOR}` si el tipo es aprobación, gestión de usuarios, autorización de soporte o borrado); `MATRIZ: Mapping[Accion, frozenset[Actor]]`; `def actor_de(contexto: ContextoC7) -> Actor | None` (`plataforma` → `SUPER_ADMIN`; los roles de empresa y de soporte por su valor; `usuario` y `sistema` → `None`); `def permitido(accion: Accion, actor: Actor | None) -> bool`; `def verificar_permiso(contexto: ContextoC7, accion: Accion) -> None` (403 `SIN_PERMISO`, `detalle = {"accion": accion.value}`, `mensaje = f"No tienes permiso para {TEXTO_DE_ACCION[accion]}. Pídeselo a un Administrador de tu empresa."`, sin datos del recurso); `def exigir_permiso(accion: Accion) -> Callable[[Request], Awaitable[None]]`; `RUTA_EXPORTACION = RAIZ_REPO / "apps/web/src/lib/permisos.generado.json"`; `def exportar_matriz() -> str`; `uv run python -m abasto_api.permisos --exportar` (escribe) y `--verificar` (sale con 1 y el mensaje `apps/web/src/lib/permisos.generado.json está desactualizado: corre "uv run python -m abasto_api.permisos --exportar"`).
  - La matriz (exacta; columnas SA, Soporte L, Soporte LE, Administrador, Comprador, Encargado; "·" = no):

    | `Accion` (valor) | Fila de 01 §3.5 (o de 00 §9) | SA | S-L | S-LE | A | C | E | `TEXTO_DE_ACCION` |
    |---|---|---|---|---|---|---|---|---|
    | `empresa.ver` | Ver datos de la empresa | · | sí | sí | sí | sí | · | ver los datos de la empresa |
    | `empresa.editar` | Editar datos de la empresa | · | · | sí | sí | · | · | editar los datos de la empresa |
    | `sucursales.ver` | Ver sucursales | · | sí | sí | sí | sí | sí | ver las sucursales |
    | `sucursales.gestionar` | Crear, editar, desactivar, reactivar o eliminar sucursales; asignar bodega central | · | · | sí | sí | · | · | cambiar las sucursales |
    | `usuarios.ver` | Ver usuarios e invitaciones | · | sí | sí | sí | · | · | ver los usuarios y las invitaciones |
    | `usuarios.gestionar` | Invitar, reenviar, revocar; cambiar rol o sucursales; desactivar o reactivar membresías | · | · | · | sí | · | · | gestionar los usuarios y las invitaciones |
    | `usuarios.confirmar_cambio_correo` | Confirmar o rechazar el cambio de correo asistido de otro Administrador de la empresa | · | · | · | sí | · | · | confirmar el cambio de correo |
    | `plan.ver` | Ver "Plan y uso" | · | sí | sí | sí | · | · | ver el plan y su uso |
    | `solicitud_plan.gestionar` | Pedir o retirar la solicitud de plan Pago | · | · | · | sí | · | · | pedir el plan Pago |
    | `plataforma.planes_gestionar` | Activar Pago, cambiar condiciones, bajar a Gratis | sí | · | · | · | · | · | cambiar el plan de una empresa |
    | `plataforma.empresas_suspender` | Suspender o reactivar la empresa | sí | · | · | · | · | · | suspender o reactivar una empresa |
    | `empresa.borrado_pedir` | Pedir el borrado de la empresa | · | · | · | sí | · | · | pedir el borrado de la empresa |
    | `empresa.borrado_cancelar` | Cancelar el borrado | sí | · | · | sí | · | · | cancelar el borrado de la empresa |
    | `soporte.autorizar` | Autorizar, rechazar o revocar un acceso de soporte | · | · | · | sí | · | · | autorizar el acceso de soporte |
    | `auditoria.ver` | Ver la auditoría de la empresa | · | sí | sí | sí | · | · | ver la auditoría |
    | `cuenta.propia` | Bandeja, preferencias y perfil propios | sí | · | · | sí | sí | sí | ver tus avisos y tu perfil |
    | `plataforma.panel` | Panel, planes, configuración de plataforma, alertas, alta asistida, restablecer 2FA, cambio de correo asistido | sí | · | · | · | · | · | ver esta página |
    | `abastin.usar` | Usar Abastin y confirmar propuestas | · | · | · | sí | sí | sí | usar Abastin |
    | `plataforma.empresas_ver` | (parcial SA de `empresa.ver`, `sucursales.ver`, `usuarios.ver` y `plan.ver`) | sí | · | · | · | · | · | ver las empresas en el panel |
    | `plataforma.alta_asistida` | (parcial SA de `usuarios.gestionar`) | sí | · | · | · | · | · | hacer un alta asistida |
    | `plataforma.solicitudes_gestionar` | (parcial SA de `solicitud_plan.gestionar`) | sí | · | · | · | · | · | gestionar las solicitudes de plan |
    | `plataforma.borrado_programar` | (parcial SA de `empresa.borrado_pedir`) | sí | · | · | · | · | · | programar el borrado de una empresa |
    | `plataforma.soporte_pedir` | (parcial SA de `soporte.autorizar`) | sí | · | · | · | · | · | pedir un acceso de soporte |
    | `plataforma.auditoria_ver` | (parcial SA de `auditoria.ver`) | sí | · | · | · | · | · | ver la auditoría de plataforma |
    | `productos.ver` | 00 §9 "Editar datos de productos…" (columna Ver) | · | sí | sí | sí | sí | sí | ver los productos |
    | `productos.editar` | 00 §9 "Editar datos de productos…" | · | · | sí | sí | sí | · | editar los productos |
    | `proveedores.ver` | 01 RF-PLAT-042.CA2 | · | sí | sí | sí | sí | sí | ver los proveedores |
    | `proveedores.editar` | 00 §9 "Configurar empresa, sucursales, calendario, proveedores…" | · | · | sí | sí | · | · | editar los proveedores |

    Miembros de `permisos.Accion` (lista cerrada; el nombre es el valor en mayúsculas con `.` cambiado por `_`, y ninguna otra tarea agrega ni renombra miembros sin cambiar esta lista): `EMPRESA_VER = "empresa.ver"`, `EMPRESA_EDITAR = "empresa.editar"`, `SUCURSALES_VER = "sucursales.ver"`, `SUCURSALES_GESTIONAR = "sucursales.gestionar"`, `USUARIOS_VER = "usuarios.ver"`, `USUARIOS_GESTIONAR = "usuarios.gestionar"`, `USUARIOS_CONFIRMAR_CAMBIO_CORREO = "usuarios.confirmar_cambio_correo"`, `PLAN_VER = "plan.ver"`, `SOLICITUD_PLAN_GESTIONAR = "solicitud_plan.gestionar"`, `PLATAFORMA_PLANES_GESTIONAR = "plataforma.planes_gestionar"`, `PLATAFORMA_EMPRESAS_SUSPENDER = "plataforma.empresas_suspender"`, `EMPRESA_BORRADO_PEDIR = "empresa.borrado_pedir"`, `EMPRESA_BORRADO_CANCELAR = "empresa.borrado_cancelar"`, `SOPORTE_AUTORIZAR = "soporte.autorizar"`, `AUDITORIA_VER = "auditoria.ver"`, `CUENTA_PROPIA = "cuenta.propia"`, `PLATAFORMA_PANEL = "plataforma.panel"`, `ABASTIN_USAR = "abastin.usar"`, `PLATAFORMA_EMPRESAS_VER = "plataforma.empresas_ver"`, `PLATAFORMA_ALTA_ASISTIDA = "plataforma.alta_asistida"`, `PLATAFORMA_SOLICITUDES_GESTIONAR = "plataforma.solicitudes_gestionar"`, `PLATAFORMA_BORRADO_PROGRAMAR = "plataforma.borrado_programar"`, `PLATAFORMA_SOPORTE_PEDIR = "plataforma.soporte_pedir"`, `PLATAFORMA_AUDITORIA_VER = "plataforma.auditoria_ver"`, `PRODUCTOS_VER = "productos.ver"`, `PRODUCTOS_EDITAR = "productos.editar"`, `PROVEEDORES_VER = "proveedores.ver"` y `PROVEEDORES_EDITAR = "proveedores.editar"` (28, uno por fila de la tabla de arriba y en su orden). Las Tareas 9 a 18 usan solo estos nombres.

    `TIPO`: `usuarios.gestionar` y `usuarios.confirmar_cambio_correo` → `GESTION_USUARIOS`; `soporte.autorizar` → `AUTORIZACION_SOPORTE`; `empresa.borrado_pedir` y `empresa.borrado_cancelar` → `BORRADO`; las demás → `OTRA`.
  - `permisos.generado.json`: `{"actores": [<Actor en orden de declaración>], "matriz": {<accion>: [<actores en orden de declaración>]}, "textos": {<accion>: <TEXTO_DE_ACCION>}}`, con claves ordenadas, sangría de 2, `ensure_ascii=False` y salto de línea final.
  - `apps/web/src/lib/permisos.ts`: `export type Accion = keyof typeof generado.matriz`; `export type Actor = (typeof generado.actores)[number]`; `export function puede(accion: Accion, actor: Actor): boolean`; `export function textoDeAccion(accion: Accion): string`. Es lo único de la web que lee la matriz; el menú de la Tarea 15 la usa.
  - `rutas/plataforma.py`: `def enrutador_de_plataforma() -> APIRouter` (`prefix="/plataforma"`, `dependencies=[Depends(contexto_de_plataforma)]`); toda ruta bajo `/api/v1/plataforma/` se monta con él.
  - `aplicacion.py`: `crear_aplicacion(config: Configuracion | None = None, *, reloj: Callable[[], float] = time.monotonic) -> FastAPI`, que deja en `app.state` `verificador: VerificadorToken`, `limitador: LimitadorTasa`, `claves_solicitud: CacheClavesSolicitud` y `cliente_http: httpx.AsyncClient` (con `timeout=ESPERA_JWKS_SEGUNDOS`, abierto en el lifespan y cerrado al apagar), y agrega `MiddlewareActividad` entre `MiddlewareSolicitud` y `LimiteCuerpo`.
  - `infra/ci/importaciones.py`: `def reglas_de_permiso_fuera_de_la_matriz(raiz: Path) -> list[tuple[str, int]]`: una comparación (`==`, `!=`, `in`, `not in`) con un literal `"administrador"`, `"comprador"`, `"encargado_sucursal"`, `"soporte_lectura"` o `"soporte_escritura"` fuera de `permisos.py` y `autenticacion/contexto.py` (que arma C7 por rol, 07 RF-BD-004.CA5).
  - `errores/catalogo.py`, `MENSAJE_POR_DEFECTO` agrega: `NO_AUTENTICADO`: "Entra a Abasto para seguir."; `SESION_INVALIDA`: "Tu sesión terminó. Vuelve a entrar."; `TERMINOS_PENDIENTES`: "Actualizamos nuestros términos. Acéptalos para seguir."; `SIN_EMPRESA_ACTIVA`: "No tienes acceso a esta empresa. Elige otra o crea la tuya."; `MEMBRESIA_DESACTIVADA`: "Tu acceso a esta empresa está desactivado. Pídeselo a un Administrador de tu empresa."; `REAUTENTICACION_REQUERIDA`: "Vuelve a escribir tu contraseña para confirmar esta acción."; `EMPRESA_SUSPENDIDA`: "La cuenta de esta empresa en Abasto está suspendida."; `EMPRESA_POR_ELIMINAR`: "Esta empresa está programada para eliminarse.". `SIN_PERMISO` y `DEMASIADAS_SOLICITUDES` siempre llevan su `mensaje`.
  - `apps/api/pruebas/utiles_auth.py` (para las Tareas 9 a 13):
    - `ORIGEN_PRUEBA = "http://localhost:3000"`; `KID_INICIAL = "prueba-1"`; `def bearer(token: str) -> dict[str, str]`; `def ahora() -> datetime` (UTC, truncado al segundo); `class RelojFalso` (`__init__(inicio: float = 0.0)`, `__call__() -> float`, `avanzar(segundos: float) -> None`); `def solicitud_con(cabeceras: Mapping[str, str]) -> Request` (un `Request` de Starlette sin cuerpo); `def contexto_c7_de_prueba(*, rol: str, empresa_id: UUID | None = None) -> ContextoC7`; `def rutas_de(app: FastAPI) -> list[tuple[str, str]]`; `def usa_dependencia(app: FastAPI, metodo: str, ruta: str, *dependencias: Callable[..., object]) -> bool`; `def montar_ruta_con_cuerpo(app: FastAPI, ruta: str, modelo: type[BaseModel]) -> None`.
    - `class EmisorDeTokens`: claves Ed25519 de prueba por `kid`, `kid_activo` y las publicadas; `emitir(*, sub: str, sid: str, emp: UUID | None, sa: bool = False, reauth_en: datetime | None = None, iat: datetime | None = None, vigencia: timedelta = timedelta(minutes=5), kid: str | None = None, iss: str = ORIGEN_PRUEBA, aud: str = AUDIENCIA_API, quitar: Sequence[str] = (), alg: str = "EdDSA", firmar_con_otra_clave: bool = False) -> str` (con `"kid"` en `quitar` el encabezado no lo trae; `alg="none"` sin firma; `alg="HS256"` firmado con los bytes de la clave pública como secreto); `jwks() -> dict[str, list[dict[str, str]]]`; `rotar() -> str` (crea `prueba-<n>`, la deja activa y conserva publicada la anterior); `retirar(kid: str) -> None`.
    - `class ServidorJwks`: `url: str`, `pedidos: int`, `caido: bool`; un `ThreadingHTTPServer` en `127.0.0.1:0` que sirve `GET /api/auth/jwks` con `emisor.jwks()` (503 si `caido`).
    - `@dataclass(frozen=True) class UsuarioBA: auth_user_id: str; usuario_id: UUID; correo: str` y `@dataclass(frozen=True) class SesionBA: sid: str; usuario: UsuarioBA; empresa_id: UUID | None; expira_en: datetime; reautenticado_en: datetime | None`.
    - `def crear_usuario_ba(conexion_auth: psycopg.Connection[Any], correo: str, *, nombre: str = "Persona Prueba", es_super_admin: bool = False, terminos_version: str | None = "1") -> UsuarioBA` (inserta en `better_auth."user"` con `abasto_auth`; el espejo crea `abasto.usuario`, cuyo `id` lee con la conexión de administración).
    - `def crear_sesion_ba(conexion_auth: psycopg.Connection[Any], usuario: UsuarioBA, empresa_id: UUID | None, *, vigencia: timedelta = timedelta(days=7), reautenticado_en: datetime | None = None) -> SesionBA` (inserta en `better_auth.session` con `activeOrganizationId = str(empresa_id)` o nulo, como lo deja Better Auth).
    - `def crear_empresa_prueba(conexion_admin: psycopg.Connection[Any], nombre: str, *, estado: EstadoEmpresa = "activa") -> UUID` (la inserta `activa` y la lleva a `suspendida`, `por_eliminar` o `eliminada` con `app.fijar_contexto` de plataforma y las transiciones de 00 §6.7, llenando lo que exige el CHECK de 07 RF-BD-010.CA8: `motivo_suspension = 'otro'` y su texto, `estado_antes_de_eliminar = 'activa'`, `eliminacion_programada_en = now() + interval '30 days'`); `def crear_sucursal_prueba(conexion_admin, empresa_id: UUID, codigo: str, *, activa: bool = True) -> UUID`; `def crear_membresia_prueba(conexion_admin, empresa_id: UUID, usuario: UsuarioBA, rol: str, *, estado: Literal["activa", "desactivada"] = "activa", sucursal_ids: Sequence[UUID] = ()) -> UUID` (con un Administrador ya presente si la empresa lo exige, por el disparador diferido `app.exigir_administrador`).
    - `class MundoAuth` y la fixture `mundo_auth`: una `base_desechable`, `EmisorDeTokens`, `ServidorJwks`, `RelojFalso` y un `TestClient` de `crear_aplicacion(config_hacia_la_base, reloj=reloj)` con las rutas de prueba montadas; la empresa A ("Ferretería Prueba Uno SpA") con las sucursales A1, A2 y A3 (`activa = false`); los atributos `app`, `cliente`, `emisor`, `reloj`, `empresa_a`, `a1`, `a2`, `a3`, `empresa_suspendida`, `empresa_por_eliminar`, `empresa_eliminada` y `eliminacion_programada_en_texto` (el `eliminacion_programada_en` de `empresa_por_eliminar` con el formato de `Instante`); los actores (cada uno `usuario: UsuarioBA`, `sesion: SesionBA` y `membresia_id: UUID | None`) `administrador`, `comprador`, `encargado` (A1 y A3), `encargado_sin_sucursales`, `desactivado` (membresía `desactivada`), `sin_empresa` (sesión con `emp = A` y sin membresía), `super_admin` (sesión sin `emp`), `super_admin_con_empresa` (sesión con `emp = A`), `admin_suspendida`, `admin_por_eliminar`, `comprador_por_eliminar` y `admin_eliminada`, cada uno en su empresa; y los métodos `token(actor, **cambios) -> str`, `get(ruta, actor=None, token=None, **kw)`, `post(...)`, `crear_actor(*, terminos: Literal["al_dia", "pendientes"], empresa: Literal["activa", "suspendida", "ajena"], rol: str) -> Actor`, `pedir_orden(fallas: set[str]) -> httpx.Response`, `cerrar_sesion(actor)` (`DELETE` de su fila de `better_auth.session`, como el cierre de Better Auth), `revocar_sesiones(actor)` (`SELECT app.revocar_sesiones_usuario(...)`), `vencer_sesion(actor)`, `desactivar(actor)`, `cambiar_rol(actor, rol)`, `fijar_configuracion(clave, valor)` (inserta la fila vigente en `configuracion_plataforma` con contexto de plataforma), `fijar_ultimo_acceso(actor, hace_minutos: int | None) -> datetime | None`, `ultimo_acceso(actor) -> datetime | None` y `auditoria(accion: str) -> list[Row]`.
    - Rutas de prueba (`enrutador_de_pruebas()` bajo `/api/v1/pruebas_auth` y `enrutador_de_plataforma()` con `GET /pruebas`), que solo existen en las pruebas: `GET /usuario` y `POST /usuario` (`contexto_de_usuario`); `POST /terminos` (`contexto_de_usuario_con_terminos_pendientes`); `GET /sesion` (`contexto_de_sesion`, devuelve `{"empresa_estado", "terminos_pendientes"}`); `GET /empresa` (`dependencias_de_empresa(Accion.EMPRESA_VER)`; abre `abrir_transaccion`, ejecuta `SELECT app.empresa_actual()` y devuelve C7 como `{"empresa_id", "usuario_id", "rol", "sucursal_ids", "acceso_soporte_id", "es_plataforma", "actor_tipo", "empresa_en_bd"}`, con `sucursal_ids` = `"todas"` o la lista de uuid en texto); `GET /empresa_por_eliminar` (`admitir={"por_eliminar": frozenset({"administrador"})}`); `POST /empresa/editar` (`Accion.EMPRESA_EDITAR`, cuerpo `Nombre(ModeloEntrada)` con `nombre: str` de 2 a 80); `POST /orden/{destino}` (`Accion.EMPRESA_EDITAR`, existencia: 404 `NO_ENCONTRADO` si `destino != "existe"`, cuerpo `Nombre`); `GET /sucursales/{sucursal_id}` (`Accion.SUCURSALES_VER`; `SELECT id FROM abasto.sucursal WHERE id = :id AND <sucursal_permitida(sucursal.id)>`, 404 si no hay fila); `POST /accion_sensible` (`Accion.USUARIOS_GESTIONAR`, `reautenticar=True`; audita `membresia.rol_cambiado` sobre la membresía del actor con `detalle_reautenticacion(instante)`); `POST /invitar` (`Accion.USUARIOS_GESTIONAR` + `exigir_tasa("tasa_invitaciones_por_dia")`).
    - Fixtures nuevas de `conftest.py`: `reloj_falso`, `emisor_de_tokens`, `servidor_jwks`, `verificador` (un `VerificadorToken` hacia `servidor_jwks` con `reloj_falso`), `mundo_auth` y `transacciones` (espía `adaptador.sesion_de_empresa` y `adaptador.sesion_de_plataforma` y anota `(contexto.rol, contexto.empresa_id)` de cada transacción abierta).

- [ ] **Step 1: Escribir las pruebas que fallan del verificador y de `app.sesion_vigente`**

```python
# apps/api/pruebas/unitarias/test_verificador_token.py (sin base; ServidorJwks local y RelojFalso)
SUB, SID = "ba-usuario-1", "ba-sesion-1"

@pytest.mark.criterio("RF-ARQ-005.CA3")
async def test_token_valido(verificador, emisor_de_tokens) -> None:
    empresa, instante = uuid4(), ahora() - timedelta(minutes=2)
    claims = await verificador.verificar(emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=empresa, reauth_en=instante))
    assert (claims.sub, claims.sid, claims.emp, claims.sa, claims.reauth_en) == (SUB, SID, empresa, False, instante)

@pytest.mark.criterio("RF-ARQ-005.CA3", "RF-ARQ-005.CA4", "RF-API-002.CA1")
@pytest.mark.parametrize("cambio", [
    {"iss": "https://otra.example"}, {"aud": "otra-api"}, {"vigencia": timedelta(seconds=-31)},
    {"quitar": ("sid",)}, {"quitar": ("emp",)}, {"quitar": ("kid",)},
    {"firmar_con_otra_clave": True}, {"alg": "HS256"}, {"alg": "none"},
])
async def test_token_rechazado(verificador, emisor_de_tokens, cambio) -> None:
    with pytest.raises(ErrorAbasto) as error:
        await verificador.verificar(emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=None, **cambio))
    assert (error.value.codigo, error.value.detalle, error.value.texto("")) == (CodigoError.SESION_INVALIDA, {}, "Tu sesión terminó. Vuelve a entrar.")

@pytest.mark.criterio("RF-ARQ-005.CA3")
async def test_tolerancia_de_reloj_de_30_segundos(verificador, emisor_de_tokens) -> None:
    assert (await verificador.verificar(emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=None, vigencia=timedelta(seconds=-29)))).sid == SID

@pytest.mark.criterio("RF-ARQ-005.CA3")
async def test_jwks_en_memoria_hasta_10_minutos(verificador, emisor_de_tokens, servidor_jwks, reloj_falso) -> None:
    token = emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=None)
    await verificador.verificar(token); await verificador.verificar(token)
    assert servidor_jwks.pedidos == 1
    reloj_falso.avanzar(599); await verificador.verificar(token); assert servidor_jwks.pedidos == 1
    reloj_falso.avanzar(1); await verificador.verificar(token); assert servidor_jwks.pedidos == 2

@pytest.mark.criterio("RF-ARQ-005.CA6")
async def test_rotacion_acepta_las_dos_claves(verificador, emisor_de_tokens, reloj_falso) -> None:
    viejo = emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=None)          # kid prueba-1
    await verificador.verificar(viejo)
    assert emisor_de_tokens.rotar() == "prueba-2"                       # prueba-1 sigue publicada
    reloj_falso.avanzar(JWKS_REFRESCO_MIN_SEGUNDOS)
    nuevo = emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=None)          # kid prueba-2
    assert (await verificador.verificar(nuevo)).sid == SID and (await verificador.verificar(viejo)).sid == SID

@pytest.mark.criterio("RF-ARQ-005.CA6")
async def test_clave_retirada_deja_de_valer_al_refrescar(verificador, emisor_de_tokens, reloj_falso) -> None:
    viejo = emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=None)
    await verificador.verificar(viejo)
    emisor_de_tokens.rotar(); emisor_de_tokens.retirar(KID_INICIAL)
    reloj_falso.avanzar(JWKS_EN_MEMORIA_MAX_SEGUNDOS)
    with pytest.raises(ErrorAbasto) as error:
        await verificador.verificar(viejo)
    assert error.value.codigo is CodigoError.SESION_INVALIDA

@pytest.mark.criterio("RF-ARQ-005.CA6")
async def test_kid_desconocido_refresca_a_lo_mas_cada_30_segundos(verificador, emisor_de_tokens, servidor_jwks, reloj_falso) -> None:
    await verificador.verificar(emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=None))
    for _ in range(2):
        with pytest.raises(ErrorAbasto):
            await verificador.verificar(emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=None, kid="inventado"))
    assert servidor_jwks.pedidos == 1                                   # el último pedido tiene 0 s: no se repite
    reloj_falso.avanzar(29)
    with pytest.raises(ErrorAbasto):
        await verificador.verificar(emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=None, kid="inventado"))
    assert servidor_jwks.pedidos == 1
    reloj_falso.avanzar(1)
    with pytest.raises(ErrorAbasto):
        await verificador.verificar(emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=None, kid="inventado"))
    assert servidor_jwks.pedidos == 2

@pytest.mark.criterio("RF-ARQ-005.CA4")
async def test_jwks_inalcanzable_es_sesion_invalida(verificador, emisor_de_tokens, servidor_jwks) -> None:
    servidor_jwks.caido = True
    with pytest.raises(ErrorAbasto) as error:
        await verificador.verificar(emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=None))
    assert (error.value.codigo, error.value.detalle) == (CodigoError.SESION_INVALIDA, {})

@pytest.mark.criterio("RF-API-002.CA1")
@pytest.mark.parametrize("cabeceras", [{}, {"Authorization": "Basic dXNlcjpjbGF2ZQ=="}, {"Authorization": "Bearer "}, {"Cookie": "better-auth.session_token=abc"}])
def test_cabecera_sin_token_es_no_autenticado(cabeceras) -> None:
    with pytest.raises(ErrorAbasto) as error:
        token_de_la_solicitud(solicitud_con(cabeceras))     # ayudante: un Request de Starlette con esas cabeceras
    assert (error.value.codigo, error.value.texto("")) == (CodigoError.NO_AUTENTICADO, "Entra a Abasto para seguir.")
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/unitarias/test_verificador_token.py -v`
Expected: `ModuleNotFoundError: No module named 'abasto_api.autenticacion'` (`utiles_auth.py` importa `AUDIENCIA_API`).

- [ ] **Step 3: Implementar el verificador**

`VerificadorToken.verificar` lee el encabezado sin verificar solo para tomar `alg` y `kid`; si `alg != "EdDSA"` o falta `kid`, rechaza sin pedir el JWKS. Busca la clave en la caché (refrescándola si pasaron `JWKS_EN_MEMORIA_MAX_SEGUNDOS`, o si el `kid` no está y el último pedido tiene `JWKS_REFRESCO_MIN_SEGUNDOS` o más), la carga con `jwt.PyJWK(jwk, algorithm="EdDSA")` (solo `kty = "OKP"` y `crv = "Ed25519"`) y llama a `jwt.decode(token, clave, algorithms=["EdDSA"], audience=AUDIENCIA_API, issuer=emisor, leeway=TOLERANCIA_RELOJ_SEGUNDOS, options={"require": list(DATOS_OBLIGATORIOS)})`. Cualquier `jwt.PyJWTError`, `httpx.HTTPError`, `ValueError` o `KeyError` se convierte en `SESION_INVALIDA`. `emp` se convierte con `UUID(...)` (un texto que no es uuid también es `SESION_INVALIDA`) y `reauth_en` con `datetime.fromtimestamp(..., UTC)`.

Corrige en 06 RF-ARQ-005.CA4 el código (D34). La columna `usuario_id` de `app.sesion_vigente` ya viene de la Tarea 5 (D33); esta tarea no crea revisión.

- [ ] **Step 4: Ver que pasan**

Run: `uv run pytest apps/api/pruebas/unitarias/test_verificador_token.py apps/api/pruebas/migraciones -v`
Expected: `20 passed` en el archivo nuevo (con los 9 casos de rechazo y los 4 de cabecera), y las pruebas de migraciones y deriva de B0 y de las Tareas 1 a 5 en verde, con la misma cabeza que dejó la Tarea 5.

- [ ] **Step 5: Commit**

```bash
git add apps/api/src/abasto_api/autenticacion apps/api/pyproject.toml uv.lock apps/api/pruebas docs/requerimientos/06-arquitectura-seguridad-y-rnf.md docs/operacion/versiones.md
git commit -m "feat(api): verificador del token de la web con JWKS en memoria"
```

- [ ] **Step 6: Escribir las pruebas que fallan de la matriz, el orden y la exportación**

```python
# apps/api/pruebas/unitarias/test_permisos.py
COLUMNAS_01 = {"SA sin acceso": Actor.SUPER_ADMIN, "Soporte L": Actor.SOPORTE_L, "Soporte LE": Actor.SOPORTE_LE,
               "Administrador": Actor.ADMINISTRADOR, "Comprador": Actor.COMPRADOR, "Encargado": Actor.ENCARGADO}

def _celda_permite(columna: str, celda: str) -> bool | None:
    """True/False, o None si es una celda parcial del super-admin."""
    if celda.startswith("No") or celda == "—":
        return False
    if columna == "SA sin acceso" and celda not in ("Sí", "Los suyos"):
        return None
    return True        # "Sí", "Ver", "Solo las suyas", "Los suyos", "Sí, con …", "Según 00 §9" (00 §9 "Usar Abastin": Sí, Sí, Sí)

@pytest.mark.criterio("RNF-PLAT-003.CA1", "RF-PLAT-040.CA1")
def test_matriz_igual_a_la_tabla_de_01() -> None:
    filas = tabla_markdown(RUTAS_CAPITULOS["01"], "3.5 Roles y permisos")
    assert sorted(f["Acción"] for f in filas) == sorted(FILA_DE_01.values())
    accion_de = {texto: accion for accion, texto in FILA_DE_01.items()}
    for fila in filas:
        accion = accion_de[fila["Acción"]]
        for columna, actor in COLUMNAS_01.items():
            permite = _celda_permite(columna, fila[columna])
            assert permitido(accion, actor) is bool(permite), (accion, columna, fila[columna])
            if permite is None:
                assert permitido(PARCIALES_SA[accion], Actor.SUPER_ADMIN)

@pytest.mark.criterio("RNF-PLAT-003.CA1")
def test_celdas_parciales_del_super_admin() -> None:
    assert set(PARCIALES_SA) == {Accion.EMPRESA_VER, Accion.SUCURSALES_VER, Accion.USUARIOS_VER, Accion.USUARIOS_GESTIONAR, Accion.PLAN_VER,
                                 Accion.SOLICITUD_PLAN_GESTIONAR, Accion.EMPRESA_BORRADO_PEDIR, Accion.SOPORTE_AUTORIZAR, Accion.AUDITORIA_VER}
    assert {MATRIZ[a] for a in set(PARCIALES_SA.values())} == {frozenset({Actor.SUPER_ADMIN})}

@pytest.mark.criterio("RF-PLAT-042.CA2")
def test_encargado_lee_maestros_y_no_los_cambia() -> None:
    assert permitido(Accion.PRODUCTOS_VER, Actor.ENCARGADO) and permitido(Accion.PROVEEDORES_VER, Actor.ENCARGADO)
    assert not permitido(Accion.PRODUCTOS_EDITAR, Actor.ENCARGADO) and not permitido(Accion.PROVEEDORES_EDITAR, Actor.ENCARGADO)
    assert MATRIZ[Accion.PRODUCTOS_EDITAR] == frozenset({Actor.SOPORTE_LE, Actor.ADMINISTRADOR, Actor.COMPRADOR})   # 00 §9

@pytest.mark.criterio("RF-PLAT-040.CA4")
def test_regla_por_defecto() -> None:
    class Nueva(StrEnum):
        APROBAR = "x.aprobar"; BORRAR = "x.borrar"; OTRA = "x.otra"
    matriz = construir_matriz(Nueva, explicitas={}, tipos={Nueva.APROBAR: TipoAccion.APROBACION, Nueva.BORRAR: TipoAccion.BORRADO})
    assert matriz[Nueva.OTRA] == frozenset({Actor.ADMINISTRADOR, Actor.SOPORTE_LE})
    assert matriz[Nueva.APROBAR] == matriz[Nueva.BORRAR] == frozenset({Actor.ADMINISTRADOR})
    assert set(MATRIZ) == set(Accion)

@pytest.mark.criterio("RF-PLAT-040.CA1", "RF-PLAT-040.CA5")
@pytest.mark.parametrize("accion", list(Accion))
def test_un_solo_control_de_permiso(accion) -> None:      # la confirmación de propuestas de B7 llama a verificar_permiso con la acción del cambio
    for rol, actor in (("administrador", Actor.ADMINISTRADOR), ("comprador", Actor.COMPRADOR), ("encargado_sucursal", Actor.ENCARGADO), ("plataforma", Actor.SUPER_ADMIN)):
        contexto = contexto_c7_de_prueba(rol=rol)          # ayudante de utiles_auth: ContextoC7 con ese rol
        assert actor_de(contexto) is actor
        if permitido(accion, actor):
            verificar_permiso(contexto, accion)
        else:
            with pytest.raises(ErrorAbasto) as error:
                verificar_permiso(contexto, accion)
            assert (error.value.codigo, error.value.detalle) == (CodigoError.SIN_PERMISO, {"accion": accion.value})

# apps/api/pruebas/unitarias/test_controles.py
@pytest.mark.criterio("RF-API-007.CA1")
def test_orden_igual_a_07() -> None:
    texto = criterio_de(RUTA_07, "RF-API-007", "CA1")
    tramos = [t.strip().rstrip(".") for t in texto.split(": ", 1)[1].split("→")]
    assert [ETIQUETA_07[c] for c in ORDEN_DE_CONTROLES if c in ETIQUETA_07] == tramos
    assert set(ORDEN_DE_CONTROLES) - set(ETIQUETA_07) == {Control.TASA, Control.REAUTENTICACION}       # D35
    assert ORDEN_DE_CONTROLES.index(Control.TASA) == 1 and CONTROLES_DIFERIDOS == {Control.SEGUNDO_FACTOR: "B10 (C3)"}

# apps/api/pruebas/calidad/test_permisos_exportados.py
@pytest.mark.criterio("RNF-PLAT-003.CA1")
def test_exportacion_igual_a_la_matriz() -> None:
    guardado = json.loads(RUTA_EXPORTACION.read_text(encoding="utf-8"))
    assert guardado["actores"] == [a.value for a in Actor]
    assert guardado["matriz"] == {a.value: [x.value for x in Actor if x in MATRIZ[a]] for a in Accion}
    assert guardado["textos"]["empresa.editar"] == "editar los datos de la empresa"
    assert RUTA_EXPORTACION.read_text(encoding="utf-8") == exportar_matriz()

@pytest.mark.criterio("RNF-PLAT-003.CA1")
def test_verificar_sale_con_1_si_esta_desactualizada(tmp_path) -> None:
    viejo = tmp_path / "permisos.generado.json"; viejo.write_text("{}\n", encoding="utf-8")
    r = subprocess.run([sys.executable, "-m", "abasto_api.permisos", "--verificar", "--ruta", str(viejo)], capture_output=True, text=True, encoding="utf-8", check=False)
    assert r.returncode == 1 and 'corre "uv run python -m abasto_api.permisos --exportar"' in r.stderr

@pytest.mark.criterio("RNF-PLAT-003.CA1")
def test_sin_reglas_de_permiso_fuera_de_la_matriz(tmp_path) -> None:
    assert reglas_de_permiso_fuera_de_la_matriz(RAIZ_REPO / "apps/api/src/abasto_api") == []
    (tmp_path / "x.py").write_text("def f(rol):\n    return rol == 'administrador'\n", encoding="utf-8")
    assert reglas_de_permiso_fuera_de_la_matriz(tmp_path) == [("x.py", 2)]

# apps/api/pruebas/calidad/test_entradas_sin_contexto.py
@pytest.mark.criterio("RF-SEG-003.CA2")
def test_ninguna_entrada_acepta_campos_de_contexto(config_pruebas) -> None:
    assert modelos_que_aceptan_contexto(crear_aplicacion(config_pruebas)) == []

@pytest.mark.criterio("RF-SEG-003.CA2")
def test_el_detector_encuentra_una_entrada_indebida(config_pruebas) -> None:
    class Indebida(BaseModel):                       # no hereda de ModeloEntrada y trae empresa_id
        empresa_id: UUID
    app = crear_aplicacion(config_pruebas)
    montar_ruta_con_cuerpo(app, "/api/v1/indebida", Indebida)     # ayudante de la prueba: un POST cuyo cuerpo es `Indebida`
    assert modelos_que_aceptan_contexto(app) == [("POST", "/api/v1/indebida", "Indebida")]
```

`modelos_que_aceptan_contexto(app) -> list[tuple[str, str, str]]` (en la prueba) recorre las rutas fuera de `/api/v1/plataforma/`, y por cada modelo de cuerpo marca el que no hereda de `ModeloEntrada` o cuyos campos, a cualquier profundidad, incluyen `CAMPOS_DE_CONTEXTO`; y por cada parámetro de ruta, consulta o cabecera, el que se llama como uno de `CAMPOS_DE_CONTEXTO`.

```ts
// apps/web/src/lib/permisos.test.ts
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "vitest";
import { puede, textoDeAccion } from "./permisos";

test("RNF-PLAT-003.CA1 · la web lee los permisos de la matriz generada", () => {
  expect(puede("empresa.editar", "administrador")).toBe(true);
  expect(puede("empresa.editar", "comprador")).toBe(false);
  expect(puede("productos.ver", "encargado_sucursal")).toBe(true);
  expect(puede("plataforma.panel", "super_admin")).toBe(true);
  expect(textoDeAccion("auditoria.ver")).toBe("ver la auditoría");
});

test("RNF-PLAT-003.CA1 · ninguna otra parte de la web compara roles", () => {
  const regla = /[!=]==?\s*["'](administrador|comprador|encargado_sucursal|soporte_lectura|soporte_escritura)["']/;
  const archivos = (dir: string): string[] => readdirSync(dir).flatMap((n) => (statSync(join(dir, n)).isDirectory() ? archivos(join(dir, n)) : [join(dir, n)]));
  const culpables = archivos("src").filter((a) => /\.(ts|tsx)$/.test(a) && !a.includes("permisos.") && !a.startsWith(join("src", "api")) && regla.test(readFileSync(a, "utf-8")));
  expect(culpables).toEqual([]);
});
```

- [ ] **Step 7: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/unitarias/test_permisos.py apps/api/pruebas/unitarias/test_controles.py apps/api/pruebas/calidad/test_permisos_exportados.py apps/api/pruebas/calidad/test_entradas_sin_contexto.py -v; npm run prueba -w apps/web -- src/lib/permisos.test.ts`
Expected: `ModuleNotFoundError: No module named 'abasto_api.permisos'` y `No module named 'abasto_api.controles'`; en Vitest, `Failed to resolve import "./permisos"`. `test_entradas_sin_contexto.py` pasa ya (la aplicación aún no tiene rutas de empresa): se deja así porque protege a las Tareas 10 a 13, y el detector se ve fallar con la ruta indebida.

- [ ] **Step 8: Implementar la matriz, los controles y la exportación**

`permisos.py` declara `Accion` con los 28 valores de la tabla de Interfaces, `EXPLICITAS` con sus actores, `MATRIZ = construir_matriz(Accion, EXPLICITAS, TIPO)` (falla al importar si una `Accion` no tiene fila explícita ni tipo), `FILA_DE_01` con el texto exacto de la primera celda de las 18 filas de 01 §3.5, y `principal(argumentos)` con `--exportar`, `--verificar` y `--ruta` (por defecto `RUTA_EXPORTACION`), igual que `abasto_api.contrato`. Después corre `uv run python -m abasto_api.permisos --exportar` para crear `apps/web/src/lib/permisos.generado.json`. `permisos.ts` importa el JSON (`resolveJsonModule` ya está en `tsconfig.json`) y no repite ninguna regla. `controles.py` declara el orden y arma las listas de `Depends`; `dependencias_de_*` importa `abasto_api.autenticacion.contexto` dentro de la función, porque ese módulo llega en el Step 13, y sus pruebas son las del Step 11.

- [ ] **Step 9: Ver que pasan**

Run: `uv run pytest apps/api/pruebas/unitarias/test_permisos.py apps/api/pruebas/unitarias/test_controles.py apps/api/pruebas/calidad/test_permisos_exportados.py apps/api/pruebas/calidad/test_entradas_sin_contexto.py -v && npm run prueba -w apps/web -- src/lib/permisos.test.ts`
Expected: `38 passed` (32 de `test_permisos.py`: 4 pruebas más los 28 casos de `test_un_solo_control_de_permiso`; 1 de controles; 3 de exportación; 2 de entradas) y en Vitest `2 passed`.

- [ ] **Step 10: Commit**

```bash
git add apps/api/src/abasto_api/permisos.py apps/api/src/abasto_api/controles.py apps/web/src/lib/permisos.generado.json apps/web/src/lib/permisos.ts apps/web/src/lib/permisos.test.ts infra/ci/importaciones.py apps/api/pruebas
git commit -m "feat(api): matriz única de permisos exportada a la web y orden único de controles"
```

- [ ] **Step 11: Escribir las pruebas que fallan de la autenticación, el contexto, el orden, la reautenticación, la tasa y la actividad**

```python
# apps/api/pruebas/api/test_autenticacion.py (mundo_auth: base desechable, JWKS local y reloj falso)
@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA1", "RF-ARQ-005.CA4")
def test_sin_token_no_toca_la_base(mundo_auth, transacciones) -> None:
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa")
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (401, "NO_AUTENTICADO", {})
    assert transacciones == []

@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA1", "RF-ARQ-005.CA4")
def test_token_invalido_no_toca_la_base(mundo_auth, transacciones) -> None:
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa", token=mundo_auth.token(mundo_auth.administrador, aud="otra-api"))
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (401, "SESION_INVALIDA", "Tu sesión terminó. Vuelve a entrar.")
    assert transacciones == []

@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-005.CA5", "RF-ARQ-005.CA3", "RF-API-002.CA1")
def test_token_vigente_de_sesion_cerrada(mundo_auth, transacciones) -> None:
    token = mundo_auth.token(mundo_auth.administrador)
    assert mundo_auth.get("/api/v1/pruebas_auth/empresa", token=token).status_code == 200
    mundo_auth.cerrar_sesion(mundo_auth.administrador)
    transacciones.clear()
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa", token=token)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (401, "SESION_INVALIDA", {})
    assert transacciones == [("usuario", None)]          # solo la consulta de la sesión: ninguna transacción de negocio

@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-005.CA3", "RF-API-002.CA1")
@pytest.mark.parametrize("caso", ["vencida", "otra_empresa", "otro_sub"])
def test_sesion_que_no_corresponde_al_token(mundo_auth, caso) -> None:
    actor = mundo_auth.administrador
    if caso == "vencida":
        mundo_auth.vencer_sesion(actor); token = mundo_auth.token(actor)
    elif caso == "otra_empresa":
        token = mundo_auth.token(actor, emp=mundo_auth.empresa_suspendida)          # la sesión tiene activa la empresa A
    else:
        token = mundo_auth.token(actor, sub=mundo_auth.comprador.usuario.auth_user_id)
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa", token=token)
    assert (r.status_code, r.json()["error"]["codigo"]) == (401, "SESION_INVALIDA")

@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-005.CA5")
def test_sesiones_revocadas_por_el_super_admin(mundo_auth) -> None:
    token = mundo_auth.token(mundo_auth.comprador)
    mundo_auth.revocar_sesiones(mundo_auth.comprador)
    assert mundo_auth.get("/api/v1/pruebas_auth/empresa", token=token).json()["error"]["codigo"] == "SESION_INVALIDA"

@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-005.CA5", "RF-API-002.CA2", "RF-SEG-003.CA3")
def test_membresia_desactivada_con_token_vivo(mundo_auth, transacciones) -> None:
    token = mundo_auth.token(mundo_auth.comprador)
    mundo_auth.desactivar(mundo_auth.comprador); transacciones.clear()
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa", token=token)
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "MEMBRESIA_DESACTIVADA")
    assert transacciones == [("usuario", None), ("encargado_sucursal", mundo_auth.empresa_a)]   # sesión y membresía, nada más

@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA1")
def test_toda_ruta_exige_token_salvo_las_publicas(mundo_auth) -> None:
    for metodo, ruta in rutas_de(mundo_auth.app):          # ayudante: (método, plantilla) de cada APIRoute, con "{x}" → un uuid
        if (metodo, ruta) in RUTAS_PUBLICAS:
            continue
        r = mundo_auth.cliente.request(metodo, ruta.replace("{", "").replace("}", ""), json={})
        assert (r.status_code, r.json()["error"]["codigo"]) == (401, "NO_AUTENTICADO"), (metodo, ruta)

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-012.CA4", "RF-SEG-003.CA2", "RF-API-002.CA1")
def test_la_empresa_sale_solo_del_token(mundo_auth) -> None:
    cabeceras = {**bearer(mundo_auth.token(mundo_auth.administrador)), "X-Abasto-Empresa": str(mundo_auth.empresa_suspendida)}
    r = mundo_auth.cliente.get("/api/v1/pruebas_auth/empresa", headers=cabeceras, cookies={"better-auth.session_token": "x"})
    assert r.json()["empresa_id"] == r.json()["empresa_en_bd"] == str(mundo_auth.empresa_a)
    r = mundo_auth.cliente.get(f"/api/v1/pruebas_auth/empresa?empresa_id={mundo_auth.empresa_suspendida}", headers=cabeceras)
    assert (r.status_code, r.json()["error"]["campos"][0]["codigo"]) == (422, "CAMPO_NO_PERMITIDO")
    r = mundo_auth.cliente.get("/api/v1/pruebas_auth/empresa", cookies={"better-auth.session_token": "x"})
    assert r.json()["error"]["codigo"] == "NO_AUTENTICADO"          # la API nunca lee la cookie de Better Auth

# apps/api/pruebas/api/test_contexto.py
@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA2", "RF-SEG-003.CA3", "RF-PLAT-042.CA1", "RF-PLAT-040.CA1")
@pytest.mark.parametrize(("nombre", "rol", "sucursales"), [
    ("administrador", "administrador", "todas"), ("comprador", "comprador", "todas"),
    ("encargado", "encargado_sucursal", ["a1"]), ("encargado_sin_sucursales", "encargado_sucursal", []),
])
def test_contexto_por_rol(mundo_auth, nombre, rol, sucursales) -> None:
    actor = getattr(mundo_auth, nombre)
    esperado = sucursales if sucursales == "todas" else [str(mundo_auth.a1)] if sucursales else []     # A3 está inactiva: no entra
    assert mundo_auth.get("/api/v1/pruebas_auth/empresa", actor).json() == {
        "empresa_id": str(mundo_auth.empresa_a), "usuario_id": str(actor.usuario.usuario_id), "rol": rol, "sucursal_ids": esperado,
        "acceso_soporte_id": None, "es_plataforma": False, "actor_tipo": "usuario", "empresa_en_bd": str(mundo_auth.empresa_a)}

@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA2", "RF-SEG-003.CA3")
@pytest.mark.parametrize(("nombre", "codigo"), [("sin_empresa", "SIN_EMPRESA_ACTIVA"), ("desactivado", "MEMBRESIA_DESACTIVADA"), ("admin_eliminada", "SIN_EMPRESA_ACTIVA")])
def test_sin_membresia_activa(mundo_auth, nombre, codigo) -> None:
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa", getattr(mundo_auth, nombre))
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (403, codigo, {})

@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA2")
def test_super_admin_con_empresa_en_el_token(mundo_auth) -> None:     # el modo soporte (X-Abasto-Acceso-Soporte) llega en B2
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa", token=mundo_auth.token(mundo_auth.super_admin_con_empresa))
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "SIN_EMPRESA_ACTIVA")

@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA6", "RF-SEG-003.CA3")
def test_empresa_suspendida_o_por_eliminar(mundo_auth) -> None:
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa", mundo_auth.admin_suspendida)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (403, "EMPRESA_SUSPENDIDA", {"estado": "suspendida"})
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa", mundo_auth.admin_por_eliminar)
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "EMPRESA_POR_ELIMINAR")
    assert r.json()["error"]["detalle"] == {"estado": "por_eliminar", "eliminacion_programada_en": mundo_auth.eliminacion_programada_en_texto}

@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA6")
def test_estados_admitidos_por_ruta(mundo_auth) -> None:
    assert mundo_auth.get("/api/v1/pruebas_auth/empresa_por_eliminar", mundo_auth.admin_por_eliminar).status_code == 200
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa_por_eliminar", mundo_auth.comprador_por_eliminar)
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "EMPRESA_POR_ELIMINAR")

@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA6", "RF-API-002.CA5")
def test_sesion_ve_la_empresa_suspendida(mundo_auth) -> None:
    assert mundo_auth.get("/api/v1/pruebas_auth/sesion", mundo_auth.admin_suspendida).json() == {"empresa_estado": "suspendida", "terminos_pendientes": False}

@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA5", "RF-PLAT-007.CA3")
def test_terminos_pendientes(mundo_auth) -> None:
    actor = mundo_auth.crear_actor(terminos="pendientes", empresa="activa", rol="comprador")
    for metodo, ruta in (("GET", "/api/v1/pruebas_auth/empresa"), ("GET", "/api/v1/pruebas_auth/usuario"), ("POST", "/api/v1/pruebas_auth/usuario")):
        r = mundo_auth.cliente.request(metodo, ruta, headers=bearer(mundo_auth.token(actor)))
        assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (403, "TERMINOS_PENDIENTES", {"terminos_version_vigente": "1"})
    assert mundo_auth.post("/api/v1/pruebas_auth/terminos", actor).status_code == 200
    assert mundo_auth.get("/api/v1/pruebas_auth/sesion", actor).json()["terminos_pendientes"] is True

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-007.CA4", "RF-SEG-026.CA4")
def test_version_nueva_rige_desde_la_siguiente_peticion(mundo_auth) -> None:
    token = mundo_auth.token(mundo_auth.administrador)
    assert mundo_auth.get("/api/v1/pruebas_auth/empresa", token=token).status_code == 200
    mundo_auth.fijar_configuracion("terminos_version_vigente", "2")
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa", token=token)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (403, "TERMINOS_PENDIENTES", {"terminos_version_vigente": "2"})

@pytest.mark.criterio("RF-API-002.CA5")
def test_solo_tres_rutas_admiten_terminos_pendientes(config_pruebas) -> None:
    app = crear_aplicacion(config_pruebas)
    con_pendientes = {(m, r) for m, r in rutas_de(app) if usa_dependencia(app, m, r, contexto_de_usuario_con_terminos_pendientes, contexto_de_sesion)}
    assert con_pendientes <= RUTAS_CON_TERMINOS_PENDIENTES and len(RUTAS_CON_TERMINOS_PENDIENTES) == 3

@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA4", "RF-ADM-001.CA3")
@pytest.mark.parametrize("nombre", ["administrador", "comprador", "encargado", "sin_empresa"])
def test_plataforma_sin_permiso(mundo_auth, nombre) -> None:
    r = mundo_auth.get("/api/v1/plataforma/pruebas", getattr(mundo_auth, nombre))
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (403, "SIN_PERMISO", "No tienes permiso para ver esta página.")

@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA4", "RF-ADM-001.CA3")
def test_plataforma_para_el_super_admin(mundo_auth) -> None:
    c = mundo_auth.get("/api/v1/plataforma/pruebas", mundo_auth.super_admin).json()
    assert (c["empresa_id"], c["rol"], c["sucursal_ids"], c["es_plataforma"], c["actor_tipo"]) == (None, "plataforma", "todas", True, "super_admin")

@pytest.mark.bd
@pytest.mark.criterio("RF-ADM-001.CA3")
def test_toda_ruta_de_plataforma_exige_super_admin(mundo_auth) -> None:
    rutas = [(m, r) for m, r in rutas_de(mundo_auth.app) if r.startswith("/api/v1/plataforma/")]
    assert rutas and all(usa_dependencia(mundo_auth.app, m, r, contexto_de_plataforma) for m, r in rutas)

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-042.CA3", "RF-PLAT-042.CA1")
def test_encargado_no_ve_otra_sucursal(mundo_auth) -> None:
    assert mundo_auth.get(f"/api/v1/pruebas_auth/sucursales/{mundo_auth.a1}", mundo_auth.encargado).status_code == 200
    r = mundo_auth.get(f"/api/v1/pruebas_auth/sucursales/{mundo_auth.a2}", mundo_auth.encargado)
    assert (r.status_code, r.json()["error"]["codigo"]) == (404, "NO_ENCONTRADO")
    assert mundo_auth.get(f"/api/v1/pruebas_auth/sucursales/{mundo_auth.a2}", mundo_auth.administrador).status_code == 200

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-040.CA3")
def test_permisos_nuevos_desde_la_siguiente_peticion(mundo_auth) -> None:
    token, cuerpo = mundo_auth.token(mundo_auth.comprador), {"nombre": "Ferretería Prueba Uno SpA"}
    assert mundo_auth.post("/api/v1/pruebas_auth/empresa/editar", token=token, json=cuerpo).status_code == 403
    mundo_auth.cambiar_rol(mundo_auth.comprador, "administrador")
    assert mundo_auth.post("/api/v1/pruebas_auth/empresa/editar", token=token, json=cuerpo).status_code == 200

@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-040.CA1")
def test_sin_permiso_sin_datos(mundo_auth) -> None:
    r = mundo_auth.post("/api/v1/pruebas_auth/empresa/editar", mundo_auth.encargado, json={"nombre": "Ferretería Prueba Uno SpA"})
    assert r.status_code == 403 and set(r.json()) == {"error"}
    assert (r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == ("SIN_PERMISO", {"accion": "empresa.editar"})
    assert r.json()["error"]["mensaje"] == "No tienes permiso para editar los datos de la empresa. Pídeselo a un Administrador de tu empresa."

# apps/api/pruebas/api/test_controles.py
FALLAS = ("sesion", "terminos", "empresa_activa", "estado_empresa", "permiso", "existencia", "cuerpo")    # en el orden de ORDEN_DE_CONTROLES
ESPERADO = {"sesion": (401, "NO_AUTENTICADO"), "terminos": (403, "TERMINOS_PENDIENTES"), "empresa_activa": (403, "SIN_EMPRESA_ACTIVA"),
            "estado_empresa": (403, "EMPRESA_SUSPENDIDA"), "permiso": (403, "SIN_PERMISO"), "existencia": (404, "NO_ENCONTRADO"), "cuerpo": (422, "VALIDACION")}

@pytest.mark.bd
@pytest.mark.criterio("RF-API-007.CA1")
@pytest.mark.parametrize(("primera", "segunda"), list(itertools.combinations(FALLAS, 2)))
def test_gana_el_primer_control_que_falla(mundo_auth, primera, segunda) -> None:
    assert list(FALLAS) == [c.value for c in ORDEN_DE_CONTROLES if c.value in FALLAS]
    r = mundo_auth.pedir_orden({primera, segunda})
    assert (r.status_code, r.json()["error"]["codigo"]) == ESPERADO[primera]

# apps/api/pruebas/api/test_reautenticacion.py
@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-012.CA2")
@pytest.mark.parametrize("hace", [None, timedelta(minutes=10, seconds=1), timedelta(hours=2)])
def test_reautenticacion_vencida(mundo_auth, hace) -> None:
    token = mundo_auth.token(mundo_auth.administrador, reauth_en=None if hace is None else ahora() - hace)
    r = mundo_auth.post("/api/v1/pruebas_auth/accion_sensible", token=token)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (403, "REAUTENTICACION_REQUERIDA", "Vuelve a escribir tu contraseña para confirmar esta acción.")
    assert mundo_auth.auditoria("membresia.rol_cambiado") == []

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-012.CA3")
def test_reautenticacion_reciente_queda_en_la_auditoria(mundo_auth) -> None:
    instante = ahora() - timedelta(minutes=9)
    assert mundo_auth.post("/api/v1/pruebas_auth/accion_sensible", token=mundo_auth.token(mundo_auth.administrador, reauth_en=instante)).status_code == 200
    [fila] = mundo_auth.auditoria("membresia.rol_cambiado")
    assert fila.detalle["reautenticado_en"] == instante.astimezone(ZONA_SANTIAGO).isoformat(timespec="seconds")

# apps/api/pruebas/unitarias/test_tasa.py
@pytest.mark.criterio("RF-SEG-017.CA2", "RF-SEG-017.CA3")
def test_limitador_en_memoria_con_retry_after() -> None:
    reloj = RelojFalso(1000.0); limitador = LimitadorTasa(reloj=reloj)
    limite = LimiteTasa(clave="tasa_api_escritura_por_minuto", limite=60, ventana_segundos=60)
    for _ in range(60):
        limitador.consumir(limite, "u1")
    with pytest.raises(ErrorAbasto) as error:
        limitador.consumir(limite, "u1")
    assert (error.value.codigo, error.value.reintentar_en_segundos, error.value.detalle) == (CodigoError.DEMASIADAS_SOLICITUDES, 60, {})
    assert error.value.texto("") == "Hiciste muchas solicitudes seguidas. Espera 60 segundos y vuelve a intentar."
    limitador.consumir(limite, "u2")                                   # cada usuario tiene su contador
    reloj.avanzar(59.5)
    with pytest.raises(ErrorAbasto) as error:
        limitador.consumir(limite, "u1")
    assert error.value.reintentar_en_segundos == 1
    reloj.avanzar(0.5); limitador.consumir(limite, "u1")
    assert LimitadorTasa(reloj=reloj) is not limitador                 # un contador por proceso (una sola instancia en B1, D2 de B0)

@pytest.mark.criterio("RF-SEG-017.CA2", "RF-SEG-017.CA4")
def test_claves_de_tasa_de_la_api() -> None:
    claves = claves_tasa_de_la_api(valores_configuracion_semilla())
    assert set(claves) == set(claves_tasa_de_06(RUTA_06)) - {"tasa_correo_cuenta_por_destinatario_hora"}
    assert len(claves) == 12 and claves["tasa_api_lectura_por_minuto"] == 300 and claves["tasa_invitaciones_por_dia"] == 20
    conteo = {f: fila["Clave del conteo"] for fila in tabla_markdown(RUTA_06, "RF-SEG-017 · Límites de tasa") for f in re.findall(r"`(tasa_[a-z_]+)`", fila["Clave de configuración"])}
    assert {c: SUJETO_POR_CLAVE[c] for c in claves} == {c: {"Usuario": "usuario", "Empresa": "empresa", "Origen": "origen"}[conteo[c]] for c in claves}
    assert {ClavesSolicitud.por_defecto().limite(c).ventana_segundos for c in ("tasa_api_lectura_por_minuto", "tasa_cargas_por_hora", "tasa_invitaciones_por_dia")} == {60, 3600, 86400}

@pytest.mark.criterio("RF-SEG-017.CA5")
def test_tasa_no_reemplaza_el_tope_de_ia() -> None:
    assert "ia_tope_mensual_usd" not in claves_tasa_de_la_api(valores_configuracion_semilla())
    assert all(c.startswith("tasa_") for c in SUJETO_POR_CLAVE)     # el tope de IA lo aplica C6 (Tarea 9 y B7), además de estos límites

# apps/api/pruebas/api/test_tasa.py
@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-017.CA3", "RF-SEG-017.CA4")
def test_tasa_de_escritura_y_lectura_por_usuario(mundo_auth) -> None:
    mundo_auth.fijar_configuracion("tasa_api_escritura_por_minuto", 2)
    for _ in range(2):
        assert mundo_auth.post("/api/v1/pruebas_auth/usuario", mundo_auth.comprador).status_code == 200
    r = mundo_auth.post("/api/v1/pruebas_auth/usuario", mundo_auth.comprador)
    assert (r.status_code, r.headers["Retry-After"], r.json()["error"]["codigo"]) == (429, "60", "DEMASIADAS_SOLICITUDES")
    assert r.json()["error"]["mensaje"] == "Hiciste muchas solicitudes seguidas. Espera 60 segundos y vuelve a intentar."
    assert mundo_auth.get("/api/v1/pruebas_auth/usuario", mundo_auth.comprador).status_code == 200          # lecturas: su propio contador
    assert mundo_auth.post("/api/v1/pruebas_auth/usuario", mundo_auth.administrador).status_code == 200     # otro usuario

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-017.CA4")
def test_cambio_de_tasa_rige_en_5_minutos(mundo_auth) -> None:
    assert mundo_auth.post("/api/v1/pruebas_auth/usuario", mundo_auth.comprador).status_code == 200        # carga 60
    mundo_auth.fijar_configuracion("tasa_api_escritura_por_minuto", 1)
    mundo_auth.reloj.avanzar(299)
    assert mundo_auth.post("/api/v1/pruebas_auth/usuario", mundo_auth.comprador).status_code == 200        # aún rige 60
    mundo_auth.reloj.avanzar(1)
    r = mundo_auth.post("/api/v1/pruebas_auth/usuario", mundo_auth.comprador)
    assert (r.status_code, r.headers["Retry-After"]) == (429, "59")

@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-017.CA3")
def test_tasa_por_empresa_la_comparten_sus_usuarios(mundo_auth) -> None:
    mundo_auth.fijar_configuracion("tasa_invitaciones_por_dia", 1)
    otro_admin = mundo_auth.crear_actor(terminos="al_dia", empresa="activa", rol="administrador")
    assert mundo_auth.post("/api/v1/pruebas_auth/invitar", mundo_auth.administrador).status_code == 200
    r = mundo_auth.post("/api/v1/pruebas_auth/invitar", otro_admin)
    assert (r.status_code, r.headers["Retry-After"]) == (429, "86400")

# apps/api/pruebas/api/test_actividad.py
@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA8")
@pytest.mark.parametrize(("hace_minutos", "se_actualiza"), [(16, True), (14, False), (None, True)])
def test_ultimo_acceso_segun_resolucion(mundo_auth, hace_minutos, se_actualiza) -> None:
    antes = mundo_auth.fijar_ultimo_acceso(mundo_auth.comprador, hace_minutos)
    assert mundo_auth.get("/api/v1/pruebas_auth/empresa", mundo_auth.comprador).status_code == 200
    despues = mundo_auth.ultimo_acceso(mundo_auth.comprador)
    assert (despues != antes) is se_actualiza
    assert not se_actualiza or despues >= ahora() - timedelta(seconds=TOLERANCIA_RELOJ_SEGUNDOS)

@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA8")
def test_ultimo_acceso_no_cambia_si_la_solicitud_falla(mundo_auth) -> None:
    antes = mundo_auth.fijar_ultimo_acceso(mundo_auth.encargado, 16)
    assert mundo_auth.post("/api/v1/pruebas_auth/empresa/editar", mundo_auth.encargado, json={"nombre": "Ferretería Prueba Uno SpA"}).status_code == 403
    assert mundo_auth.ultimo_acceso(mundo_auth.encargado) == antes
```

`rutas_de(app)` y `usa_dependencia(app, metodo, ruta, *dependencias)` (en `utiles_auth.py`) recorren `app.routes` y el árbol `route.dependant` completo. En `test_toda_ruta_exige_token_salvo_las_publicas` la aplicación tiene montadas las rutas de prueba, que deben responder 401 como cualquier ruta futura.

- [ ] **Step 12: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/api/test_autenticacion.py apps/api/pruebas/api/test_contexto.py apps/api/pruebas/api/test_controles.py apps/api/pruebas/api/test_reautenticacion.py apps/api/pruebas/unitarias/test_tasa.py apps/api/pruebas/api/test_tasa.py apps/api/pruebas/api/test_actividad.py -v`
Expected: `ImportError: cannot import name 'contexto_de_empresa' from 'abasto_api.autenticacion.contexto'` (y `No module named 'abasto_api.autenticacion.tasa'`).

- [ ] **Step 13: Implementar el contexto, la reautenticación, la tasa, la actividad y el montaje**

`contexto.py` tiene un solo camino, `_resolver(solicitud, ambito, terminos_pendientes, admitir)`, que las cinco dependencias llaman con su ámbito, y lo guarda en `solicitud.state.contexto_solicitud` (una segunda llamada en la misma petición devuelve el guardado). En orden:

1. `token_de_la_solicitud` y `app.state.verificador.verificar` (401, sin base).
2. Transacción "sesión" (`adaptador.sesion_de_empresa` con `ContextoC7(empresa_id=None, usuario_id=None, rol="usuario", sucursal_ids=(), acceso_soporte_id=None, es_plataforma=False, actor_tipo="usuario", solicitud_id=...)`): `SELECT * FROM app.sesion_vigente(:sid)`. Sin fila, `auth_user_id != sub`, `usuario_id` nulo u `organizacion_activa_id` distinto de `str(emp)` (o no nulo con `emp` nulo): 401 `SESION_INVALIDA`.
3. Tasa general: `app.state.limitador.consumir(claves.limite("tasa_api_lectura_por_minuto" si el método es GET o HEAD, si no "tasa_api_escritura_por_minuto"), str(usuario_id))`, con `claves = await app.state.claves_solicitud.vigentes(motores.api)`.
4. Transacción "membresía": sin `emp`, con `rol = 'usuario'` y el usuario; con `emp`, si `sa` es verdadero, 403 `SIN_EMPRESA_ACTIVA` sin abrirla; si no, `empresa_id = emp`, `usuario_id`, `rol = ROL_RESOLUCION_MEMBRESIA` y `sucursal_ids = ()`, y un `CONTEXTO_INVALIDO` de `app.fijar_contexto` también es `SIN_EMPRESA_ACTIVA`. Lee en una sentencia la fila propia de `usuario` (`es_super_admin`, `terminos_version`, `ultimo_acceso_en`), `terminos_version_vigente` vigente de `configuracion_plataforma` y, con `emp`, la `membresia` del usuario, el `estado` y `eliminacion_programada_en` de la empresa y las `membresia_sucursal` con sucursal `activa` y sin `eliminado_en`, ordenadas.
5. Términos (salvo `terminos_pendientes=True`), empresa activa y estado según el ámbito, con los códigos y detalles de Interfaces. El instante de `eliminacion_programada_en` sale con el formato de `Instante`.

`exigir_reautenticacion` toma la vigencia de `ClavesSolicitud` y llama a `verificar_reautenticacion` con `datetime.now(UTC)`. `controles.dependencias_de_empresa` arma `[Depends(contexto_de_empresa o contexto_de_empresa_admitiendo(admitir)), Depends(funcion)?, Depends(exigir_permiso(accion)), Depends(exigir_reautenticacion())?, Depends(existencia)?, *encabezados]`. `aplicacion.py` crea el `VerificadorToken` con `config.web_jwks_url` y `config.web_origen`, el `LimitadorTasa(reloj)` y la `CacheClavesSolicitud(reloj)`, monta `enrutador_de_plataforma()` (sin rutas propias en B1) y agrega `MiddlewareActividad`. `Configuracion` exige `ABASTO_WEB_ORIGEN` y `ABASTO_WEB_JWKS_URL` (con `https://` en `pruebas` y `produccion`); `contrato.py` usa `http://localhost:3000` y `http://localhost:3000/api/auth/jwks` como valores sintéticos. `docs/runbooks/rotar-secreto.md` suma "Clave de firma del token": cada `clave_firma_rotacion_meses` (12) y ante sospecha, la web publica la clave nueva junto a la anterior (Tarea 14), la API la toma en ≤ 10 min o en ≤ 30 s ante un `kid` nuevo, y la anterior se retira después de `jwt_api_vigencia_minutos` (5) más esos 10 min.

- [ ] **Step 14: Ver que pasan**

Run: `uv run pytest apps/api/pruebas/api/test_autenticacion.py apps/api/pruebas/api/test_contexto.py apps/api/pruebas/api/test_controles.py apps/api/pruebas/api/test_reautenticacion.py apps/api/pruebas/unitarias/test_tasa.py apps/api/pruebas/api/test_tasa.py apps/api/pruebas/api/test_actividad.py -v`
Expected: `68 passed`: 10 de autenticación (con 3 casos de sesión que no corresponde), 23 de contexto (4 por rol, 3 sin membresía y 4 de plataforma sin permiso), 21 del orden, 4 de reautenticación, 3 + 3 de tasa y 4 de actividad (3 casos de resolución y 1 de solicitud fallida). En total la tarea agrega 128 pruebas de pytest (22 + 38 + 68) y 2 de Vitest.

- [ ] **Step 15: Verificación completa**

Run: `uv run python -m abasto_api.permisos --verificar && uv run python -m abasto_api.contrato verificar && uv run python -m infra.ci.verificar_local`
Expected: los dos comandos salen con 0 (el contrato no cambia: las rutas de prueba no se montan en la aplicación y `/api/v1/plataforma` aún no tiene rutas); `verificar_local` en verde con la suite completa de pytest (incluidas `objetos_rotos`, las de las Tareas 1 a 5 y `test_solo_el_adaptador_crea_conexiones`), `ruff`, `mypy`, `npm run prueba`, `npm run lint` y `npm run tipos` de la web.

- [ ] **Step 16: Commit**

```bash
git add apps/api/src/abasto_api apps/api/pruebas .env.example infra/local/preparar_env.py docs/runbooks/rotar-secreto.md
git commit -m "feat(api): contexto C7 por solicitud con términos, estado de empresa, reautenticación, tasa y último acceso"
```
