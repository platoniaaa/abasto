### Task 7: Correo, buzón local, trabajo correo.enviar y emisión de avisos (sub-tareas 7a y 7b)

Cumple 06 RF-ARQ-010.CA4, CA6 y CA7; RF-SEG-005.CA1 (el contexto de `correo.enviar`; el de `cargas.procesar` y `documentos.exportar` va con el diferido a B3), CA2, CA4 y CA5; RF-SEG-003.CA7 (trabajos y registros; Abastin va en B7); RF-ARQ-001.CA5 (la clave de correo de la web, D14 de B0); RF-PRU-003.CA4 (para `correo.enviar`; los demás trabajos con su bloque); 01 RF-PLAT-111.CA1, CA3, CA4 y CA5; RF-PLAT-112.CA1 a CA4; RF-PLAT-113.CA1 (sin los eventos de cuenta de 2FA y de cambio de correo, que están en "Diferidos con motivo"), CA2, CA3, CA4 y CA5; RF-PLAT-114.CA1 (verificación del correo, "Ya tienes una cuenta", recuperación, contraseña cambiada, invitación y cuenta eliminada; los de solicitud de plan, borrado y cambio de correo están diferidos), CA2 y CA3. No son de esta tarea RF-ARQ-010.CA1, CA2, CA3, CA5, CA8 y CA9 (diferidos), RF-PLAT-111.CA2 (Tarea 13) ni RF-SEG-033.CA3 (Tarea 12, que usa el trabajo de aquí).

Adelanta (se cierra en su bloque dueño; D20): 07 RF-API-021.CA1, CA5 y CA6 y RF-BD-031.CA2 (B6); RF-API-018.CA4 y CA5, para este trabajo (B3); y la fila `abasto_api` de 06 RF-SEG-002, "uso de `procrastinate` para encolar", que B0 dejó para B3. Corrige la D1 del plan de B0 y la fila Local de 06 RF-ARQ-011 por D16. No requiere nada del fundador.

**Orden de trabajo.** Se divide en 7a y 7b (D44; bloque "Sub-tareas" de abajo). La 7a empieza con la Tarea 5 unida (corrección de la revisión del plan: la tabla de dependencias decía 4) y su revisión (Step 3, bloque F) va en la cadena de Alembic justo después de la de la Tarea 5 (D43). La 7b empieza con la 7a unida y usa `app.preferencias_correo` de la Tarea 5 (`test_requiere_correo_segun_catalogo_y_preferencias`).

**Sub-tareas (D44).** Cada una tiene su worktree, su rama, su revisión por otra sesión sin contexto y su unión. Las decisiones, Files, Interfaces y Steps de abajo son el detalle común; cada sub-tarea escribe y ejecuta solo lo que este bloque le asigna, en el orden de los Steps.

- **Tarea 7a · Correo, buzón local, plantillas, trabajo `correo.enviar` y catálogo de avisos.** Rama `b1/t07a-correo-y-trabajo`; depende de la Tarea 5. **Revisión de Alembic (D43):** sí, `encolado_api` (bloque F), en la cadena justo después de la Tarea 5; `down_revision` = la cabeza que da `uv run alembic -c apps/api/alembic.ini heads` justo antes de unir; si cambió al rebasar, se vuelve a apuntar `down_revision` (D43).
  - Decisiones: T7-c a T7-j y T7-l.
  - Files: todo lo de "Files" salvo `avisos/destinatarios.py`, `avisos/emision.py` y `apps/api/pruebas/avisos/test_emision.py`; de `avisos/` crea solo `__init__.py` y `catalogo.py` (el trabajo necesita saber si un evento es obligatorio, T7-h).
  - Step 1: todas las pruebas y ayudantes salvo `apps/api/pruebas/avisos/test_emision.py`. Step 2: las mismas corridas sin `test_emision.py` (sin el error de colección de `abasto_api.avisos.emision`). Step 3: bloques A, B, C solo con `catalogo.py` (y `verificar_destinos`), D, E y F. Step 4: todas las corridas, con `uv run pytest apps/api/pruebas/avisos/test_catalogo.py -v` → `2 passed` en lugar de la de `apps/api/pruebas/avisos`. Step 5: los commits de correo, trabajos, web y documentos de la lista, y uno más para el catálogo: `git add apps/api/src/abasto_api/avisos apps/api/pruebas/avisos/test_catalogo.py` y `git commit -m "feat(avisos): catálogo de eventos de 01 §7.2 con destinos, correo por defecto y obligatorios"`.
  - Cumple: los CA de 06 de esta tarea y 01 RF-PLAT-114 (salvo lo diferido), según la tabla de cobertura.
- **Tarea 7b · Destinatarios y emisión de avisos.** Rama `b1/t07b-emision-de-avisos`; depende de la Tarea 7a. **Revisión de Alembic (D43):** no.
  - Decisiones: T7-a, T7-b y T7-k (T7-j en `destinatarios.py`).
  - Files: `apps/api/src/abasto_api/avisos/destinatarios.py`, `apps/api/src/abasto_api/avisos/emision.py`, `apps/api/pruebas/avisos/test_emision.py`.
  - Step 1: `test_emision.py`. Step 2: `uv run pytest apps/api/pruebas/avisos/test_emision.py -v` → `ModuleNotFoundError: No module named 'abasto_api.avisos.emision'`. Step 3: bloque C sin `catalogo.py`. Step 4: `uv run pytest apps/api/pruebas/avisos -v` → `13 passed` (2 del catálogo y 11 de la emisión) y `uv run python -m infra.ci.verificar_local` en verde. Step 5: el commit de avisos de la lista (`feat(avisos): catálogo de 01 §7.2, destinatarios por rol y emisión con agrupación`, que pasa a `feat(avisos): destinatarios por rol y emisión con agrupación`).
  - Cumple: 01 RF-PLAT-111 (salvo CA2), RF-PLAT-112 y RF-PLAT-113 (salvo lo diferido), según la tabla de cobertura.

**Decisiones del plan de esta tarea.** Cada una dice quién la aprueba y el controlador las numera D33 en adelante al unir las partes. Aprueba el controlador del plan, salvo T7-f, que también pasa por el dueño de 06.

| # | Qué dice el requisito | Qué hace el plan | Por qué | Costo si me equivoco |
|---|---|---|---|---|
| T7-a | 01 RF-PLAT-113 y esquema: `emitir_evento(sesion, evento, contenido)` crea los avisos; 07 §3.3.5: `notificacion` solo admite filas de otro usuario con rol `sistema` (política U); 07 RF-BD-004.CA7: solo el registro, la aceptación de una invitación y el alta asistida cambian de contexto a mitad de una transacción | `emitir_evento` escribe en la transacción del emisor si su rol es `sistema` (trabajadores, registro, aceptar invitación). Si el emisor es una persona, abre una transacción aparte con `sesion_de_empresa` y rol `sistema`, tomando la empresa del contexto del emisor, y encola al terminar | Con rol de persona la política U rechaza el aviso para otro usuario; cambiar de contexto en la misma transacción no está permitido fuera de las tres operaciones | Un aviso puede quedar sin que el cambio del emisor se confirme (la transacción propia ya se confirmó); mitigado porque los emisores de persona llaman al final de su operación. Si es un problema, esos emisores pasan a ejecutar el cambio en rol `sistema` (1 tarea) |
| T7-b | 07 RF-API-018.CA3: encolar solo después de confirmar la transacción | `emitir_evento` registra el encolado en el `after_commit` de la sesión y lo ejecuta como tarea de asyncio; con `rollback` no se encola. Si el encolado falla, el aviso queda con `requiere_correo` y sin `enviada_por_correo_en` (el índice parcial de 07) para que lo recoja la reconciliación de B3 | Un trabajo encolado antes de confirmar buscaría una fila que aún no se ve y terminaría con `ENTIDAD_NO_ENCONTRADA`, sin reintento | Hasta B3 un encolado perdido deja un aviso sin correo; la bandeja siempre lo muestra |
| T7-c | D25: el trabajador genera el token, envía y después guarda su hash | El trabajador guarda el hash antes de enviar (transacción A) y marca `correo_enviado_en` después (transacción B) | Así un correo entregado nunca queda con un enlace que no sirve, y RF-ARQ-010.CA7 vale también para invitaciones | Si el envío falla del todo, queda un hash de un token que nadie conoce (inofensivo). Si el proceso muere entre el proveedor y la transacción B, el reintento manda un segundo correo y solo sirve el último |
| T7-d | Esquema: "fila en envio_correo por intento"; 07 RF-BD-031.CA2: "insertar o actualizar la fila del envío" | Una fila por envío, que cada intento actualiza (`intentos`, `ultimo_error`); un reenvío manual abre otra fila | La tabla tiene `intentos` y `ultimo_error`, y una fila por intento los dejaría sin uso | Cambiar a una fila por intento es un `INSERT` en lugar de un `UPDATE` |
| T7-e | D20: tipos `invitacion` y `aviso`; 07 RF-API-018: `invitacion`, `notificacion`, `oc_proveedor` | Los tipos son los de 07: `invitacion` y `notificacion`. `oc_proveedor` es válido en los argumentos y termina sin reintento con `TIPO_DE_CORREO_NO_SOPORTADO` hasta B6 | 07 manda sobre el resumen de D20 | Ninguno |
| T7-f | 06 RF-SEG-002: `abasto_api` usa `procrastinate` para encolar (B0 lo dejó para B3); encabezado, "Migraciones" (D43) | La tarea agrega una revisión mínima `encolado_api` al final de la cadena: `USAGE` del esquema `procrastinate`, `SELECT` e `INSERT` en `procrastinate_jobs` y `procrastinate_events`, `USAGE` de sus dos secuencias y `EXECUTE` solo de `procrastinate_defer_jobs_v1`. La API no puede tomar, cerrar ni borrar trabajos | La Tarea 12 encola `correo.enviar` desde la API en B1 | Una revisión más; si el dueño de 06 la rechaza, la API encola por una función de puerta (2 tareas) |
| T7-g | 06 RF-ARQ-010.CA4: esperas de 1, 5, 15, 60 y 240 min; "ningún número suelto" | Las esperas son la constante `ESPERAS_CORREO_MINUTOS` y una prueba las compara con el texto de 06 y con `correo_reintentos_max` (5); el máximo se lee de `configuracion_plataforma` al arrancar el trabajador | Una clave nueva para cinco valores atados a un texto de 06 sería más ceremonia que protección | Cambiar las esperas exige publicar; la prueba lo avisa |
| T7-h | 06 RF-SEG-005.CA2: con la empresa no activa el trabajo termina sin efecto; 01 RF-PLAT-113.CA3: los avisos obligatorios a los Administradores siguen saliendo | `correo.enviar` omite (`omitido_empresa_no_disponible`) con la empresa `suspendida`, `por_eliminar` o `eliminada`, salvo un `notificacion` de un evento obligatorio de 01 §7.2 | Sin la excepción, el correo "tu cuenta está suspendida" nunca saldría | Un aviso obligatorio más que sale en una empresa no activa |
| T7-i | 07 RF-API-021.CA5: al agotar los reintentos, avisar en la bandeja a quien pidió el envío; 00 §10.3: lista cerrada de eventos | Para una invitación, al agotar los reintentos se fija `invitacion.correo_error` (la lista muestra "No pudimos enviar el correo", 01 RF-PLAT-030.CA6) y no se crea un aviso; para un aviso se suma `correo_intentos` y queda en la bandeja (01 RF-PLAT-111.CA5) | No hay un evento de 00 §10.3 para "la invitación no salió", y un evento nuevo se pide al dueño de 00 | Pedir el evento y emitirlo es una fila en 00 y 01 §7.2 y 10 líneas |
| T7-j | 01 RF-PLAT-113.CA4 y 07 RF-BD-006.CA5: el super-admin no es miembro y su fila de `usuario` solo se ve en contexto de plataforma | Los destinatarios "super-admin" se leen en una sesión de plataforma de solo lectura y el aviso se escribe en el contexto de la empresa; su correo se lee igual al enviar. Sus preferencias de correo no se aplican en B1 (rige el defecto y lo obligatorio) | `app.preferencias_correo` solo devuelve miembros de la empresa del contexto | El super-admin no puede apagar un correo de aviso hasta B2 |
| T7-k | 01 RF-PLAT-112: nada dice qué pasa con un aviso agrupado ya leído | Un aviso agrupado que recibe otra ocurrencia vuelve a quedar no leído (`leida_en = NULL`) y suma `cantidad_agrupada` | Si no, la persona no vería que siguen llegando atrasos del mismo proceso | El aviso reaparece como no leído; cambiarlo es quitar una línea |
| T7-l | 06 RF-ARQ-010.CA2, CA5 y CA8 (Resend): fase nube de B1 (D18) | Solo existe el buzón de archivos. `crear_adaptador_correo` falla con `PROVEEDOR_NO_DISPONIBLE` fuera de `local` y `ci`; la lectura de la clave del proveedor (`CORREO_CLAVE_TRABAJADOR`, `CORREO_CLAVE_WEB`) queda programada y probada | Nada se despliega en B1 | El proveedor real se escribe en la fase nube contra la interfaz `AdaptadorCorreo` |

**Files:**
- Create: `apps/api/src/abasto_api/correo/__init__.py`, `mensaje.py`, `lista_permitida.py`, `plantillas.py`, `opciones.py`, `buzon.py`, `adaptador.py`
- Create: `apps/api/src/abasto_api/trabajos/__init__.py`, `contexto.py`, `correo.py`, `encolado.py`
- Create: `apps/api/src/abasto_api/avisos/__init__.py`, `catalogo.py`, `destinatarios.py`, `emision.py`
- Create: `apps/api/migraciones/versions/<AAAAMMDD_HHMM>_<rev>_encolado_api.py`
- Create: `infra/local/buzon.py`
- Create: `apps/web/src/lib/correo.ts`, `apps/web/src/lib/correo.plantillas.generado.json`
- Create (pruebas): `apps/api/pruebas/utiles_correo.py`, `apps/api/pruebas/datos/correo_casos.json`, `apps/api/pruebas/correo/conftest.py`, `apps/api/pruebas/correo/test_adaptador.py`, `apps/api/pruebas/correo/test_trabajo_correo.py`, `apps/api/pruebas/avisos/test_catalogo.py`, `apps/api/pruebas/avisos/test_emision.py`, `apps/api/pruebas/migraciones/test_encolado_api.py`, `apps/api/pruebas/calidad/test_buzon_documentado.py`, `infra/local/pruebas/test_buzon.py`, `apps/web/src/lib/correo.test.ts`
- Modify: `apps/api/src/abasto_api/claves.py` (`correo_reintentos_max: int`), `apps/api/src/abasto_api/bd/adaptador.py` (`crear_conector_de_encolado`), `apps/api/src/abasto_api/trabajador.py` (`crear_app_procrastinate` registra `correo.enviar`), `apps/api/src/abasto_api/aplicacion.py` y `principal.py` (el motor del trabajador se pasa a `crear_app_procrastinate`; la API abre su cola de encolado en el lifespan)
- Modify: `infra/sql/matriz_grants.csv` (filas de `abasto_api` sobre `procrastinate`), `apps/api/pruebas/migraciones/test_privilegios_y_dominios.py` (`USO_DE_ESQUEMAS`: `abasto_api` ahora usa `procrastinate`), `apps/api/pruebas/unitarias/test_claves_plataforma.py`
- Modify: `.env.example` (`ABASTO_BUZON_DIR`, `ABASTO_WEB_URL`, `ABASTO_CORREO_REMITENTE`, `CORREO_CLAVE_TRABAJADOR`, `CORREO_CLAVE_WEB`, solo nombres), `infra/local/preparar_env.py` y `infra/local/pruebas/test_preparar_env.py` (`ABASTO_BUZON_DIR` y `ABASTO_WEB_URL` locales), `.gitignore` (`.buzon/`), `docs/operacion/secretos.md` (los dos nombres de clave de correo, vacíos de valor)
- Modify: `docs/plan/2026-11-01-b0-cimientos.md` (D1: el buzón local es una carpeta de archivos, no Mailpit), `docs/requerimientos/06-arquitectura-seguridad-y-rnf.md` (RF-ARQ-011, fila Local). Se citan D16 y esta tarea.

**Interfaces:**
- Consumes:
  - Tarea 2: `ContextoC7` (dataclass congelada: `empresa_id`, `usuario_id`, `rol`, `sucursal_ids`, `acceso_soporte_id`, `es_plataforma`, `actor_tipo`, `solicitud_id`), `sesion_de_empresa(motor: AsyncEngine, contexto: ContextoC7)` y `sesion_de_plataforma(motor, contexto)`: context managers asíncronos que entregan una `AsyncSession` con el contexto ya fijado, confirman al salir sin error y deshacen si hay una excepción. `sucursal_ids` vale el texto `"todas"` para el rol `sistema` (07 RF-BD-004.CA5); si la Tarea 2 lo representó de otra forma, `contexto_de_trabajo` (más abajo) es el único lugar que se ajusta.
  - Tareas 2 a 4: tablas `empresa`, `usuario`, `sucursal`, `membresia`, `membresia_sucursal`, `invitacion`, `preferencia_aviso`, `notificacion` y `envio_correo` con las columnas de 07. Las consultas de esta tarea son SQL con `text()` y parámetros enlazados, para no depender de los nombres de clase de los modelos.
  - Tarea 5: `app.preferencias_correo(p_evento text, p_usuario_ids uuid[])` (`usuario_id`, `por_correo`).
  - B0: `Configuracion`, `ErrorConfiguracion`, `ClavesPlataforma`, `crear_motores`, `Motores`, `crear_app_procrastinate`, `ejecutar_trabajador`, `envolver_trabajo`, `obtener_registrador`, `empresa_actual`, `usuario_actual`, `solicitud_actual`, `solicitud_o_nueva`, `capturar_excepcion`; fixtures `base_desechable`, `config_pruebas`, `capturar_lineas`; `cliente_de`, `criterio_de`, `tabla_markdown`, `RUTAS_CAPITULOS`, `RUTA_00`, `RUTA_06`, `RUTA_PLAN`, `RAIZ_REPO`, `leer_env`, `preparar_env`, `RUTA_ENV_EJEMPLO`.
- Produces:
  - `correo/mensaje.py`: `MensajeCorreo` (dataclass congelada: `plantilla: str`, `destinatario: str`, `asunto: str`, `texto: str`, `html: str`, `enlaces: tuple[str, ...] = ()`, `entidad: str | None = None`, `entidad_id: UUID | None = None`, `empresa_id: UUID | None = None`, `clave_idempotencia: str | None = None`); `ResultadoEnvio` (`estado: Literal["enviado", "suprimido_en_pruebas"]`, `proveedor_mensaje_id: str | None`); `ErrorCorreo(Exception)` con `.codigo: str` como único dato del mensaje (nunca una dirección, un enlace ni un texto del proveedor) y `__init__(self, codigo: str | None = None)`; subclases `ErrorDestinatario` (`DESTINATARIO_INVALIDO`), `ErrorEnvioTemporal` (`ENVIO_TEMPORAL`), `ErrorEnvioPermanente` (`ENVIO_PERMANENTE`), `ErrorProveedorNoDisponible(ErrorEnvioPermanente)` (`PROVEEDOR_NO_DISPONIBLE`) y `ErrorBuzon(ErrorEnvioTemporal)` (`BUZON_NO_ESCRIBIBLE`).
  - `correo/lista_permitida.py`: `SUFIJOS_PERMITIDOS = ("@abasto.test",)`; `AMBIENTES_CON_LISTA = ("local", "ci", "pruebas")`; `validar_destinatario(texto: str) -> str` (recorta y pasa a minúsculas; lanza `ErrorDestinatario` si no es una sola dirección simple, sin `<`, `>`, `,`, `;`, comillas, espacios ni caracteres de control); `destinatario_permitido(destinatario: str, ambiente: str) -> bool`.
  - `correo/plantillas.py`: `Plantilla` (`codigo`, `asunto`, `texto`, `html`, `campos: frozenset[str]`); `PLANTILLAS: Mapping[str, Plantilla]` con exactamente `invitacion`, `aviso`, `aviso_obligatorio`, `verificacion`, `recuperacion`, `ya_tienes_cuenta`, `contrasena_cambiada`, `cuenta_eliminada` y `bloqueo_por_intentos`; `ETIQUETA_DE_ROL = {"administrador": "Administrador", "comprador": "Comprador", "encargado_sucursal": "Encargado de sucursal"}`; `limpiar_linea(valor: str) -> str`; `renderizar(codigo: str, datos: Mapping[str, str]) -> tuple[str, str, str]` (asunto, texto, html); `texto_de_instante(instante: datetime) -> str` (`dd-mm-aaaa HH:MM` en America/Santiago); `exportar_plantillas() -> dict[str, dict[str, object]]`; `ErrorPlantilla(KeyError)`. Comando: `uv run python -m abasto_api.correo.plantillas --exportar` (escribe `apps/web/src/lib/correo.plantillas.generado.json`) y `--casos` (escribe `apps/api/pruebas/datos/correo_casos.json`).
  - `correo/opciones.py`: `OpcionesCorreo` (dataclass congelada: `ambiente: str`, `carpeta_buzon: Path`, `web_url_base: str`, `remitente: str`, `clave_proveedor: SecretStr | None`); `opciones_de_correo(config: Configuracion, entorno: Mapping[str, str] = os.environ) -> OpcionesCorreo`. Defectos: `RAIZ_REPO / ".buzon"`, `http://localhost:3000`, `Abasto <no-responder@abasto.test>`. `ABASTO_WEB_URL` pierde la barra final y debe ser `http` o `https`. Fuera de `local` y `ci`, falta `CORREO_CLAVE_TRABAJADOR` lanza `ErrorConfiguracion` que nombra la variable.
  - `correo/buzon.py`: `BuzonArchivos(carpeta: Path, remitente: str, ambiente: str, pieza: str = "api", ahora: Callable[[], datetime] = ahora_en_santiago)` con `async def enviar(self, mensaje: MensajeCorreo) -> ResultadoEnvio`; `RegistroBuzon` (dataclass congelada: `id: UUID`, `creado_en: datetime`, `pieza: str`, `tipo: str`, `destinatario: str`, `remitente: str`, `asunto: str`, `enlaces: tuple[str, ...]`, `entidad: str | None`, `entidad_id: UUID | None`, `empresa_id: UUID | None`, `ruta_eml: Path`, y las propiedades `texto` y `html`); `listar_mensajes(carpeta: Path, *, ultimos: int | None = None, para: str | None = None) -> list[RegistroBuzon]` (el más nuevo primero).
  - `correo/adaptador.py`: `AdaptadorCorreo` (`Protocol`: `async def enviar(self, mensaje: MensajeCorreo) -> ResultadoEnvio`); `crear_adaptador_correo(opciones: OpcionesCorreo) -> AdaptadorCorreo` (`BuzonArchivos` en `local` y `ci`; `ErrorProveedorNoDisponible` en los demás, T7-l).
  - `trabajos/contexto.py`: `contexto_de_trabajo(empresa_id: UUID, trabajo_id: str, disparado_por: UUID | None) -> ContextoC7` (rol `sistema`, sucursales `todas`, `actor_tipo = "sistema"`, `solicitud_id = trabajo_id`, 07 RF-BD-004.CA6).
  - `trabajos/correo.py`: `NOMBRE_TRABAJO = "correo.enviar"`, `COLA_CORREO = "correo"`, `ESPERAS_CORREO_MINUTOS = (1, 5, 15, 60, 240)`; `espera_en_minutos(intentos_previos: int, max_reintentos: int) -> int | None`; `EstrategiaReintentoCorreo(max_reintentos: int)` (subclase de `BaseRetryStrategy`); `ArgumentosCorreo` (modelo Pydantic congelado, `extra="forbid"`: `v: Literal[1]`, `empresa_id: UUID`, `tipo: Literal["invitacion", "notificacion", "oc_proveedor"]`, `referencia_id: UUID`, `revision: int | None = None`, `disparado_por: UUID | None = None`, `traza_id: str`); `ResultadoTrabajoCorreo` (`StrEnum`: `ENVIADO = "enviado"`, `SUPRIMIDO_EN_PRUEBAS = "suprimido_en_pruebas"`, `OMITIDO_YA_ENVIADO = "omitido_ya_enviado"`, `OMITIDO_YA_NO_VIGENTE = "omitido_ya_no_vigente"`, `OMITIDO_SIN_CORREO = "omitido_sin_correo"`, `OMITIDO_EMPRESA_NO_DISPONIBLE = "omitido_empresa_no_disponible"`); `ErrorTrabajoNoReintentable(ErrorCorreo)` y sus subclases `ErrorEntidadNoEncontrada` (`ENTIDAD_NO_ENCONTRADA`), `ErrorTipoDeCorreoNoSoportado` (`TIPO_DE_CORREO_NO_SOPORTADO`) y `ErrorArgumentosDeCorreo` (`ARGUMENTOS_INVALIDOS`); `async def marcar_fila_de_dominio(sesion, tipo: str, referencia_id: UUID, resultado: ResultadoEnvio) -> None`; `async def enviar_correo(motor: AsyncEngine, adaptador: AdaptadorCorreo, opciones: OpcionesCorreo, argumentos: ArgumentosCorreo, *, trabajo_id: str, es_ultimo_intento: bool) -> ResultadoTrabajoCorreo`; `registrar_correo_enviar(app: procrastinate.App, motor: AsyncEngine, claves: ClavesPlataforma, *, opciones: OpcionesCorreo, adaptador: AdaptadorCorreo | None = None) -> None`, que declara la tarea `correo.enviar` en la cola `correo` con `pass_context=True` y la estrategia de reintento.
  - `trabajos/encolado.py`: `Encolador` (`Protocol`: `async def encolar_correo(self, *, tipo: str, referencia_id: UUID, empresa_id: UUID, disparado_por: UUID | None = None, revision: int | None = None) -> bool`); `EncoladorProcrastinate(cola: procrastinate.App)`; `async def encolar_correo(cola, *, tipo, referencia_id, empresa_id, disparado_por=None, revision=None) -> bool` (devuelve `False` si ya hay un trabajo esperando con el mismo candado de encolado); `crear_cola_de_encolado(config: Configuracion, claves: ClavesPlataforma) -> procrastinate.App` (rol `abasto_api`); `configurar_encolador(encolador: Encolador | None) -> None` y `encolador_configurado() -> Encolador | None`. Argumentos del trabajo: `{"v": 1, "empresa_id", "tipo", "referencia_id", "revision", "disparado_por", "traza_id"}`; `lock` y `queueing_lock` = `correo:{tipo}:{referencia_id}` (07 RF-API-018).
  - `bd/adaptador.py`: `crear_conector_de_encolado(config: Configuracion, claves: ClavesPlataforma) -> procrastinate.PsycopgConnector` (URL de `abasto_api`, `ENCOLADO_POOL_MAX = 2` conexiones: un tamaño técnico del pool, no un umbral de negocio).
  - `avisos/catalogo.py`: `Destino` (`StrEnum`: `administradores`, `compradores`, `usuarios_de_la_empresa`, `encargados_de_sucursales`, `personas`, `super_admin`, y los no disponibles en B1: `administradores_de_empresas_del_usuario`, `demas_administradores_de_empresas_del_usuario`, `segun_quien_movio`); `EventoAviso` (`evento`, `destinos: tuple[Destino, ...]`, `correo_por_defecto: bool`, `obligatorio: bool`); `CATALOGO: Mapping[str, EventoAviso]` con los 42 eventos de 01 §7.2; `ErrorEventoDesconocido`, `DestinoNoDisponible`; `verificar_destinos(evento: str) -> EventoAviso`.
  - `avisos/destinatarios.py`: `async def resolver_destinatarios(sesion, definicion: EventoAviso, contenido: ContenidoEvento, empresa_id: UUID) -> dict[UUID, str | None]` (usuario → rol de su membresía activa, o `None` para un super-admin); `async def listar_super_admins(motor: AsyncEngine) -> list[UUID]` (sesión de plataforma, solo lectura).
  - `avisos/emision.py`: `ContenidoEvento` (dataclass congelada: `proceso_id: str`, `texto: str`, `entidad: str | None = None`, `entidad_id: UUID | None = None`, `personas: tuple[UUID, ...] = ()`, `sucursal_ids: tuple[UUID, ...] = ()`, `causante_id: UUID | None = None`, `cantidad: int = 1`, `texto_agrupado: str | None = None`; `proceso_id` y `texto` no pueden ir vacíos y `cantidad >= 1`, si no `ValueError`); `AvisoCreado` (`notificacion_id: UUID`, `usuario_id: UUID`, `nueva: bool`, `requiere_correo: bool`); `ResultadoEmision` (`avisos: tuple[AvisoCreado, ...]` y la propiedad `usuarios: frozenset[UUID]`); `async def emitir_evento(sesion: AsyncSession, evento: str, contenido: ContenidoEvento, *, encolador: Encolador | None = None) -> ResultadoEmision`; `async def esperar_encolados() -> None`; `enlace_de_aviso(web_url_base: str, notificacion_id: UUID) -> str` (`{base}/avisos?aviso={id}`, que la Tarea 17 abre) y el enlace a las preferencias `{base}/perfil/avisos`.
  - `infra/local/buzon.py`: `principal(argv: Sequence[str] | None = None) -> int`, con `--carpeta`, `--ultimos N` (10 por defecto) y `--para <correo>`. Formato de cada mensaje, el más nuevo primero: `{creado_en}  {tipo}  {destinatario}  {asunto}` y, por cada enlace, `  enlace: {url}`. Sin mensajes: `El buzón está vacío ({carpeta}).`
  - Formato del buzón (versión 1, el mismo en la API y en la web): `<AAAAMMDDTHHMMSSffffffZ>_<8 hex>.eml` y `.json` con las claves, en este orden, `v` (1), `id`, `creado_en` (con el desfase de America/Santiago), `pieza` (`api` o `web`), `tipo` (el código de la plantilla), `destinatario`, `remitente`, `asunto`, `enlaces`, `referencia` (`entidad`, `entidad_id`, `empresa_id`, nulos si no hay) y `archivo` (el nombre del `.eml`). El `.json` se escribe después del `.eml`, de modo que un `.json` siempre tiene su par.
  - `apps/web/src/lib/correo.ts`: `PlantillaDeCuenta = "verificacion" | "recuperacion" | "ya_tienes_cuenta" | "contrasena_cambiada" | "bloqueo_por_intentos"`; `MensajeDeCuenta = { plantilla: PlantillaDeCuenta; destinatario: string; datos: Record<string, string> }`; `ResultadoEnvio = { estado: "enviado" | "suprimido_en_pruebas"; proveedorMensajeId: string | null }`; `class ErrorEnvioCorreo extends Error { readonly codigo: string }`; `ConfiguracionCorreo = { ambiente: Ambiente; carpetaBuzon: string; remitente: string; claveProveedor: string | null }`; `leerConfiguracionCorreo(entorno: Record<string, string | undefined>): ConfiguracionCorreo` (lee `ABASTO_AMBIENTE`, `ABASTO_BUZON_DIR`, `ABASTO_CORREO_REMITENTE` y `CORREO_CLAVE_WEB`, y ninguna otra); `destinatarioPermitido(destinatario: string, ambiente: Ambiente): boolean`; `renderizarPlantilla(codigo: string, datos: Record<string, string>): { asunto: string; texto: string; html: string }`; `enviarCorreoDeCuenta(mensaje: MensajeDeCuenta, config?: ConfiguracionCorreo): Promise<ResultadoEnvio>`. La Tarea 14 lo usa para los correos de Better Auth y la Tarea 16 muestra el mensaje de falla cuando lanza `ErrorEnvioCorreo`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Ayudantes y fixtures nuevos (`apps/api/pruebas/utiles_correo.py` y `apps/api/pruebas/correo/conftest.py`):

- `AdaptadorFalso(resultados: Sequence[ResultadoEnvio | Exception | None] = ())`: implementa `AdaptadorCorreo`; guarda cada mensaje en `.mensajes`; en cada llamada toma el siguiente de `resultados` (lanza si es una excepción) y, si no queda ninguno o es `None`, responde `ResultadoEnvio("enviado", f"falso-{n}")`.
- `EncoladorFalso(error: Exception | None = None)`: implementa `Encolador`; guarda en `.llamadas` un diccionario por llamada (`tipo`, `referencia_id`, `empresa_id`, `disparado_por`, `revision`) y lanza `error` si lo tiene.
- `fila(url, sql, *params)`, `filas(url, sql, *params)` y `ejecutar_sql(url, sql, *params)`: con `psycopg` y la URL de administración de `base_desechable` (sirve para sembrar y para comprobar que una fila de B no cambió, nunca para lo que ve la aplicación).
- `instantanea(url) -> list[tuple]`: todas las filas de `invitacion`, `notificacion` y `envio_correo`, ordenadas por `id`, con sus columnas de estado.
- `token_de_enlace(enlace: str) -> str` (el último tramo de la ruta).
- `sembrar_empresa(url_admin, etiqueta: str, nombre: str, comprador: UUID | None) -> EmpresaSembrada`: crea la empresa, sus sucursales `S1` y `S2`, y los usuarios `admin1` ("Ana Prueba" en la empresa `a`, "Beto Prueba" en la `b`), `admin2`, `encargado1` (solo `S1`), `encargado2` (solo `S2`), `desactivado` (comprador con la membresía desactivada) y, compartido por las dos empresas, el comprador (`compradora@abasto.test`); una invitación pendiente de rol comprador a `nueva.<etiqueta>@abasto.test` y un aviso `carga.rechazada` con `requiere_correo = true` para el comprador. Inserta primero el usuario en `better_auth."user"` y, solo si el espejo de la Tarea 5 no lo creó, la fila de `abasto.usuario`; la administradora va primero (`app.exigir_administrador`). Correos `<rol>.<etiqueta>@abasto.test`.
- `EmpresaSembrada` (dataclass congelada): `id`, `nombre`, `nombre_admin1`, `admin1`, `admin2`, `comprador`, `encargado1`, `encargado2`, `desactivado`, `sucursal1`, `sucursal2`, `invitacion`, `correo_invitado`, `notificacion`, `correo_comprador`.
- `sembrar_invitacion(url_admin, empresa, correo, rol="comprador", vence="7 days") -> UUID` y `sembrar_notificacion(url_admin, empresa, usuario, evento, texto, requiere_correo=True) -> UUID`.
- `espiar_contexto(monkeypatch)`: cambia `sesion_de_empresa` y `sesion_de_plataforma` de `abasto_api.trabajos.correo` por envoltorios que guardan en `.contextos` cada `ContextoC7` y en `.ajustes` la tupla `(current_setting('app.empresa_id', true), current_setting('app.usuario_id', true), current_setting('app.rol', true), current_setting('app.actor_tipo', true), current_setting('app.solicitud_id', true))` leída justo después de fijar el contexto.
- `contexto_de_persona(empresa_id, usuario_id, rol) -> ContextoC7` (`actor_tipo = "usuario"`, sucursales `todas`, `solicitud_id = "peticion"`).
- Fixture `escenario` (en `apps/api/pruebas/correo/conftest.py`, asíncrona): sobre `base_desechable`, arma una `Configuracion` local con las URL de la API y del trabajador de esa base, los `Motores` de `crear_motores`, una carpeta `tmp_path / "buzon"` con su `BuzonArchivos(ambiente="local")` y sus `OpcionesCorreo`, siembra la empresa `a` ("Ferretería Prueba Uno SpA") y la `b` ("Ferretería Prueba Dos SpA") y dos super-admin (`super1@abasto.test` y `super2@abasto.test`, sin membresía). Entrega un `Escenario` con `.admin` (URL de administración), `.urls`, `.config`, `.claves`, `.motores`, `.carpeta`, `.buzon`, `.opciones`, `.a`, `.b` y `.super_admins`; al terminar cierra los dos motores.

Bloque A, el adaptador, el buzón y las plantillas (`apps/api/pruebas/correo/test_adaptador.py`):

```python
import email
import json
import re
from datetime import datetime
from email import policy
from pathlib import Path
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest

from abasto_api.config import ErrorConfiguracion
from abasto_api.correo.adaptador import crear_adaptador_correo
from abasto_api.correo.buzon import BuzonArchivos, listar_mensajes
from abasto_api.correo.lista_permitida import destinatario_permitido
from abasto_api.correo.mensaje import ErrorDestinatario, ErrorProveedorNoDisponible, MensajeCorreo, ResultadoEnvio
from abasto_api.correo.opciones import opciones_de_correo
from abasto_api.correo.plantillas import ETIQUETA_DE_ROL, PLANTILLAS, exportar_plantillas, renderizar, texto_de_instante
from abasto_api.ubicaciones import RAIZ_API, RUTA_ENV_EJEMPLO
from infra.local.bd_local import leer_env
from infra.rutas import RAIZ_REPO

REMITENTE = "Abasto <no-responder@abasto.test>"
EMPRESA = UUID("11111111-1111-4111-8111-111111111111")
INVITACION = UUID("22222222-2222-4222-8222-222222222222")
ENLACE = "http://localhost:3000/invitacion/TOKEN123"
ASUNTO = "Ana Prueba te invitó a Ferretería Prueba Uno SpA en Abasto como Comprador"


def mensaje(destinatario: str = "ana@abasto.test", **cambios: object) -> MensajeCorreo:
    base = {
        "plantilla": "invitacion", "destinatario": destinatario, "asunto": ASUNTO,
        "texto": f"Hola\n\nAcepta aquí: {ENLACE}\n", "html": f'<p>Hola</p><p><a href="{ENLACE}">Aceptar</a></p>',
        "enlaces": (ENLACE,), "entidad": "invitacion", "entidad_id": INVITACION, "empresa_id": EMPRESA,
    }
    return MensajeCorreo(**(base | cambios))


@pytest.mark.criterio("RF-ARQ-010.CA6")
def test_lista_permitida_solo_abasto_test() -> None:
    permitidos = ["ana@abasto.test", "ANA@Abasto.Test"]
    bloqueados = ["ana@gmail.com", "ana@evil.abasto.test", "ana@abasto.test.cl", "abasto.test@gmail.com"]
    assert all(destinatario_permitido(c, a) for c in permitidos for a in ("local", "ci", "pruebas"))
    assert not any(destinatario_permitido(c, a) for c in bloqueados for a in ("local", "ci", "pruebas"))
    assert destinatario_permitido("ana@gmail.com", "produccion")  # la lista rige solo en local, ci y pruebas (06 RF-ARQ-010.CA6)


@pytest.mark.criterio("RF-ARQ-010.CA6")
async def test_buzon_escribe_eml_y_json(tmp_path: Path) -> None:
    buzon = BuzonArchivos(tmp_path, remitente=REMITENTE, ambiente="local")
    resultado = await buzon.enviar(mensaje())
    emls, jsons = sorted(tmp_path.glob("*.eml")), sorted(tmp_path.glob("*.json"))
    assert len(emls) == len(jsons) == 1 and emls[0].stem == jsons[0].stem
    registro = json.loads(jsons[0].read_text(encoding="utf-8"))
    assert list(registro) == ["v", "id", "creado_en", "pieza", "tipo", "destinatario", "remitente", "asunto", "enlaces", "referencia", "archivo"]
    assert registro == {
        "v": 1, "id": registro["id"], "creado_en": registro["creado_en"], "pieza": "api", "tipo": "invitacion",
        "destinatario": "ana@abasto.test", "remitente": REMITENTE, "asunto": ASUNTO, "enlaces": [ENLACE],
        "referencia": {"entidad": "invitacion", "entidad_id": str(INVITACION), "empresa_id": str(EMPRESA)}, "archivo": emls[0].name,
    }
    assert registro["creado_en"].endswith(("-03:00", "-04:00"))
    assert resultado == ResultadoEnvio("enviado", f"buzon-{registro['id']}")
    correo = email.message_from_bytes(emls[0].read_bytes(), policy=policy.default)
    assert (correo["To"], correo["From"], correo["Subject"]) == ("ana@abasto.test", REMITENTE, ASUNTO)
    assert "TOKEN123" in correo.get_body(("plain",)).get_content() and "<a href" in correo.get_body(("html",)).get_content()
    assert list(correo.iter_attachments()) == []
    assert [m.destinatario for m in listar_mensajes(tmp_path)] == ["ana@abasto.test"]


@pytest.mark.criterio("RF-ARQ-010.CA6")
async def test_destinatario_fuera_de_la_lista_queda_suprimido(tmp_path: Path) -> None:
    buzon = BuzonArchivos(tmp_path, remitente=REMITENTE, ambiente="pruebas")
    assert await buzon.enviar(mensaje("ana@gmail.com")) == ResultadoEnvio("suprimido_en_pruebas", None)
    assert list(tmp_path.iterdir()) == []


async def test_destinatario_invalido_se_rechaza(tmp_path: Path) -> None:
    buzon = BuzonArchivos(tmp_path, remitente=REMITENTE, ambiente="local")
    for malo in ("ana@abasto.test\r\nBcc: x@abasto.test", "a@abasto.test, b@abasto.test", "Ana <ana@abasto.test>", "", "sin-arroba"):
        with pytest.raises(ErrorDestinatario) as error:
            await buzon.enviar(mensaje(malo))
        assert "@" not in str(error.value) and error.value.codigo == "DESTINATARIO_INVALIDO"
    assert list(tmp_path.iterdir()) == []


def test_datos_con_saltos_de_linea_no_inyectan_cabeceras() -> None:
    datos = {"invitador": "Ana\r\nBcc: x@abasto.test", "empresa": "Empresa <b>X</b>", "rol": "Comprador", "enlace": ENLACE, "vence": "09-11-2026 10:00"}
    asunto, _texto, html = renderizar("invitacion", datos)
    assert asunto == "Ana Bcc: x@abasto.test te invitó a Empresa <b>X</b> en Abasto como Comprador"
    assert "&lt;b&gt;X&lt;/b&gt;" in html and "<b>X</b>" not in html


@pytest.mark.criterio("RF-PLAT-114.CA2")
def test_plantilla_de_invitacion() -> None:
    vence = texto_de_instante(datetime(2026, 11, 9, 10, 0, tzinfo=ZoneInfo("America/Santiago")))
    datos = {"invitador": "Ana Prueba", "empresa": "Ferretería Prueba Uno SpA", "rol": ETIQUETA_DE_ROL["comprador"], "enlace": ENLACE, "vence": vence}
    asunto, texto, html = renderizar("invitacion", datos)
    assert asunto == ASUNTO and vence == "09-11-2026 10:00"
    assert ENLACE in texto and "vence el 09-11-2026 10:00" in texto and f'href="{ENLACE}"' in html
    assert not re.search(r"\b(usted|ustedes)\b", texto, re.IGNORECASE)


@pytest.mark.criterio("RF-PLAT-111.CA4")
def test_plantilla_de_aviso() -> None:
    datos = {"texto": "Tu carga fue rechazada.", "empresa": "Ferretería Prueba Uno SpA", "enlace": "http://localhost:3000/avisos?aviso=AAA", "enlace_preferencias": "http://localhost:3000/perfil/avisos"}
    asunto, texto, html = renderizar("aviso", datos)
    assert asunto == "[Abasto] Tu carga fue rechazada."
    assert "Ferretería Prueba Uno SpA" in texto and "Ver en Abasto: http://localhost:3000/avisos?aviso=AAA" in texto
    assert "http://localhost:3000/perfil/avisos" in texto and ">Ver en Abasto</a>" in html
    sin_pie = {k: v for k, v in datos.items() if k != "enlace_preferencias"}
    asunto2, texto2, _ = renderizar("aviso_obligatorio", sin_pie)  # los obligatorios no llevan el enlace a las preferencias
    assert asunto2 == asunto and "perfil/avisos" not in texto2


@pytest.mark.criterio("RF-PLAT-114.CA1", "RF-PLAT-114.CA2")
def test_plantillas_de_cuenta() -> None:
    entrar, recuperar, verificar = "http://localhost:3000/entrar", "http://localhost:3000/recuperar-contrasena", "http://localhost:3000/api/auth/verify-email?token=T1"
    esperados = {
        "verificacion": ("Confirma tu correo en Abasto", {"nombre": "Ana", "enlace": verificar, "vigencia": "24 horas"}),
        "recuperacion": ("Crea una contraseña nueva en Abasto", {"nombre": "Ana", "enlace": recuperar, "vigencia": "60 minutos"}),
        "ya_tienes_cuenta": ("Ya tienes una cuenta en Abasto", {"enlace_entrar": entrar, "enlace_recuperar": recuperar}),
        "contrasena_cambiada": ("Tu contraseña de Abasto cambió", {"nombre": "Ana", "enlace_recuperar": recuperar}),
        "cuenta_eliminada": ("Tu cuenta de Abasto fue eliminada", {"nombre": "Ana"}),
        "bloqueo_por_intentos": ("Bloqueamos tu entrada a Abasto por unos minutos", {"minutos": "15", "enlace_recuperar": recuperar}),
    }
    assert set(esperados) | {"invitacion", "aviso", "aviso_obligatorio"} == set(PLANTILLAS)
    for codigo, (asunto_esperado, datos) in esperados.items():
        asunto, texto, _html = renderizar(codigo, datos)
        assert asunto == asunto_esperado and all(valor in texto for valor in datos.values())  # cada plantilla usa todos sus campos
        assert not re.search(r"\b(usted|ustedes)\b|CLP|\$", texto)  # tuteo y sin datos comerciales
        assert PLANTILLAS[codigo].campos == frozenset(datos)


def test_casos_dorados_comunes_con_la_web() -> None:
    for caso in json.loads((RAIZ_API / "pruebas/datos/correo_casos.json").read_text(encoding="utf-8")):
        asunto, texto, html = renderizar(caso["plantilla"], caso["datos"])
        assert {"asunto": asunto, "texto": texto, "html": html} == caso["esperado"], caso["nombre"]


def test_exportacion_de_plantillas_al_dia() -> None:
    exportada = json.loads((RAIZ_REPO / "apps/web/src/lib/correo.plantillas.generado.json").read_text(encoding="utf-8"))
    assert exportada == json.loads(json.dumps(exportar_plantillas()))


def test_opciones_de_correo(config_pruebas, tmp_path: Path) -> None:
    local = config_pruebas.model_copy(update={"ambiente": "local"})
    o = opciones_de_correo(local, {})
    assert (o.carpeta_buzon, o.web_url_base, o.remitente, o.clave_proveedor) == (RAIZ_REPO / ".buzon", "http://localhost:3000", REMITENTE, None)
    o = opciones_de_correo(local, {"ABASTO_BUZON_DIR": str(tmp_path), "ABASTO_WEB_URL": "http://localhost:3100/", "CORREO_CLAVE_TRABAJADOR": "x"})
    assert (o.carpeta_buzon, o.web_url_base) == (tmp_path, "http://localhost:3100")
    assert isinstance(crear_adaptador_correo(o), BuzonArchivos)
    with pytest.raises(ErrorConfiguracion, match="CORREO_CLAVE_TRABAJADOR"):
        opciones_de_correo(config_pruebas, {})
    with pytest.raises(ErrorProveedorNoDisponible):  # el proveedor real llega en la fase nube (D18)
        crear_adaptador_correo(opciones_de_correo(config_pruebas, {"CORREO_CLAVE_TRABAJADOR": "x"}))


@pytest.mark.criterio("RF-ARQ-001.CA5")
def test_la_api_no_lee_la_clave_de_correo_de_la_web() -> None:
    fuentes = "\n".join(p.read_text(encoding="utf-8") for p in (RAIZ_API / "src").rglob("*.py"))
    assert "CORREO_CLAVE_WEB" not in fuentes and "CORREO_CLAVE_TRABAJADOR" in fuentes
    assert {"CORREO_CLAVE_WEB", "CORREO_CLAVE_TRABAJADOR"} <= set(leer_env(RUTA_ENV_EJEMPLO))
```

`correo_casos.json` es una lista de `{"nombre", "plantilla", "datos", "esperado": {"asunto", "texto", "html"}}` con cuatro casos: `verificacion` normal, `invitacion` con `\r\n` y `<b>` en los datos, `aviso` con `"`, `'` y `&` en el texto, y `bloqueo_por_intentos`. Lo genera `uv run python -m abasto_api.correo.plantillas --casos` una sola vez (Step 3) y se revisa a ojo antes de commitearlo.

Bloque B, el trabajo `correo.enviar` (`apps/api/pruebas/correo/test_trabajo_correo.py`; todas las que tocan la base llevan `@pytest.mark.bd`):

```python
import hashlib
import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import psycopg
import pytest
from procrastinate.jobs import Job
from utiles_api import cliente_de
from utiles_correo import AdaptadorFalso, ejecutar_sql, espiar_contexto, fila, instantanea, sembrar_invitacion, sembrar_notificacion, token_de_enlace
from utiles_especificacion import criterio_de

from abasto_api.aplicacion import crear_aplicacion
from abasto_api.claves import ClavesPlataforma
from abasto_api.correo.buzon import listar_mensajes
from abasto_api.correo.mensaje import ErrorEnvioPermanente, ErrorEnvioTemporal
from abasto_api.trabajador import crear_app_procrastinate, ejecutar_trabajador
from abasto_api.trabajos.correo import (
    ESPERAS_CORREO_MINUTOS, ArgumentosCorreo, ErrorEntidadNoEncontrada, ErrorTipoDeCorreoNoSoportado, EstrategiaReintentoCorreo,
    enviar_correo, espera_en_minutos, registrar_correo_enviar,
)
from abasto_api.trabajos.correo import ResultadoTrabajoCorreo as R
from abasto_api.trabajos.encolado import crear_cola_de_encolado, encolar_correo
from infra.rutas import RUTA_06


def args(empresa, tipo: str, referencia, **extra: object) -> ArgumentosCorreo:
    return ArgumentosCorreo(v=1, empresa_id=empresa.id, tipo=tipo, referencia_id=referencia, traza_id=str(uuid4()), **extra)


async def ejecutar(esc, argumentos, *, adaptador=None, ultimo: bool = False, trabajo_id: str = "42") -> R:
    return await enviar_correo(esc.motores.trabajador, adaptador or esc.buzon, esc.opciones, argumentos, trabajo_id=trabajo_id, es_ultimo_intento=ultimo)


def trabajo(intentos: int) -> Job:
    return Job(id=1, queue="correo", lock=None, queueing_lock=None, task_name="correo.enviar", attempts=intentos)


@pytest.mark.criterio("RF-ARQ-010.CA4")
def test_reintentos_con_las_esperas_de_06() -> None:
    claves = ClavesPlataforma.por_defecto()
    assert ESPERAS_CORREO_MINUTOS == (1, 5, 15, 60, 240) and len(ESPERAS_CORREO_MINUTOS) == claves.correo_reintentos_max == 5
    assert "1, 5, 15, 60 y 240 min" in criterio_de(RUTA_06, "RF-ARQ-010", "CA4")
    assert [espera_en_minutos(i, claves.correo_reintentos_max) for i in range(7)] == [1, 5, 15, 60, 240, None, None]
    estrategia, ahora = EstrategiaReintentoCorreo(claves.correo_reintentos_max), datetime.now(UTC)
    for intentos, minutos in enumerate(ESPERAS_CORREO_MINUTOS):
        decision = estrategia.get_retry_decision(exception=ErrorEnvioTemporal("TIEMPO_AGOTADO"), job=trabajo(intentos))
        assert decision is not None and abs((decision.retry_at - ahora) - timedelta(minutes=minutos)) < timedelta(seconds=5)
    assert estrategia.get_retry_decision(exception=ErrorEnvioTemporal("TIEMPO_AGOTADO"), job=trabajo(5)) is None
    assert estrategia.get_retry_decision(exception=RuntimeError("falla de la base"), job=trabajo(0)) is not None


def test_errores_sin_reintento() -> None:
    estrategia = EstrategiaReintentoCorreo(5)
    for error in (ErrorEntidadNoEncontrada(), ErrorTipoDeCorreoNoSoportado(), ErrorEnvioPermanente("DESTINATARIO_RECHAZADO")):
        assert estrategia.get_retry_decision(exception=error, job=trabajo(0)) is None
    assert ErrorEntidadNoEncontrada().codigo == "ENTIDAD_NO_ENCONTRADA"


@pytest.mark.bd
@pytest.mark.criterio("RF-API-021.CA6", "RF-BD-031.CA2")
async def test_invitacion_se_envia_y_se_marca(escenario) -> None:
    a = escenario.a
    assert await ejecutar(escenario, args(a, "invitacion", a.invitacion)) == R.ENVIADO
    [m] = listar_mensajes(escenario.carpeta)
    assert (m.destinatario, m.tipo, m.asunto) == (a.correo_invitado, "invitacion", f"{a.nombre_admin1} te invitó a {a.nombre} en Abasto como Comprador")
    token = token_de_enlace(m.enlaces[0])
    assert m.enlaces == (f"http://localhost:3000/invitacion/{token}",)
    consulta = "SELECT token_hash, correo_enviado_en IS NOT NULL, correo_error FROM abasto.invitacion WHERE id = %s"
    assert fila(escenario.admin, consulta, a.invitacion) == (hashlib.sha256(token.encode()).hexdigest(), True, None)
    envio = "SELECT plantilla, entidad, entidad_id, destinatario, estado, intentos, ultimo_error, proveedor_mensaje_id IS NOT NULL FROM abasto.envio_correo WHERE empresa_id = %s"
    assert fila(escenario.admin, envio, a.id) == ("invitacion", "invitacion", a.invitacion, a.correo_invitado, "enviado", 1, None, True)


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-010.CA7", "RF-API-021.CA1")
async def test_correo_confirmado_no_se_reenvia(escenario) -> None:
    a, falso = escenario.a, AdaptadorFalso()
    primero = await ejecutar(escenario, args(a, "invitacion", a.invitacion), adaptador=falso)
    segundo = await ejecutar(escenario, args(a, "invitacion", a.invitacion), adaptador=falso)
    assert (primero, segundo) == (R.ENVIADO, R.OMITIDO_YA_ENVIADO) and len(falso.mensajes) == 1
    assert fila(escenario.admin, "SELECT count(*) FROM abasto.envio_correo")[0] == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-010.CA7", "RF-ARQ-010.CA4")
async def test_se_reintenta_solo_si_no_hay_id_de_envio(escenario) -> None:
    a, falso = escenario.a, AdaptadorFalso([ErrorEnvioTemporal("TIEMPO_AGOTADO"), None])
    with pytest.raises(ErrorEnvioTemporal):
        await ejecutar(escenario, args(a, "invitacion", a.invitacion), adaptador=falso)
    envio = "SELECT estado, intentos, ultimo_error FROM abasto.envio_correo WHERE entidad_id = %s"
    assert fila(escenario.admin, envio, a.invitacion) == ("en_cola", 1, "TIEMPO_AGOTADO")
    assert fila(escenario.admin, "SELECT correo_enviado_en FROM abasto.invitacion WHERE id = %s", a.invitacion) == (None,)
    assert await ejecutar(escenario, args(a, "invitacion", a.invitacion), adaptador=falso) == R.ENVIADO
    assert len(falso.mensajes) == 2 and fila(escenario.admin, envio, a.invitacion) == ("enviado", 2, None)
    assert fila(escenario.admin, "SELECT count(*) FROM abasto.envio_correo")[0] == 1  # una fila por envío, actualizada en cada intento
    primero, segundo = (token_de_enlace(m.enlaces[0]) for m in falso.mensajes)
    hash_guardado = fila(escenario.admin, "SELECT token_hash FROM abasto.invitacion WHERE id = %s", a.invitacion)[0]
    assert hash_guardado == hashlib.sha256(segundo.encode()).hexdigest() != hashlib.sha256(primero.encode()).hexdigest()


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-010.CA4", "RF-API-021.CA5")
async def test_al_agotar_los_reintentos_queda_fallido(escenario, monkeypatch) -> None:
    capturados: list[BaseException] = []
    monkeypatch.setattr("abasto_api.trabajos.correo.capturar_excepcion", lambda error, *_a, **_k: capturados.append(error))
    a, falso = escenario.a, AdaptadorFalso([ErrorEnvioTemporal("TIEMPO_AGOTADO")] * 2)
    with pytest.raises(ErrorEnvioTemporal):
        await ejecutar(escenario, args(a, "invitacion", a.invitacion), adaptador=falso, ultimo=False)
    with pytest.raises(ErrorEnvioTemporal):
        await ejecutar(escenario, args(a, "invitacion", a.invitacion), adaptador=falso, ultimo=True)
    assert fila(escenario.admin, "SELECT estado, intentos, ultimo_error FROM abasto.envio_correo WHERE entidad_id = %s", a.invitacion) == ("fallido", 2, "TIEMPO_AGOTADO")
    assert fila(escenario.admin, "SELECT estado, correo_enviado_en, correo_error FROM abasto.invitacion WHERE id = %s", a.invitacion) == ("pendiente", None, "TIEMPO_AGOTADO")
    assert len(capturados) == 1 and isinstance(capturados[0], ErrorEnvioTemporal) and "@" not in str(capturados[0])


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-010.CA6")
async def test_destinatario_fuera_de_la_lista_queda_suprimido_en_el_registro(escenario) -> None:
    a = escenario.a
    fuera = sembrar_invitacion(escenario.admin, a, "gente@gmail.com")
    assert await ejecutar(escenario, args(a, "invitacion", fuera)) == R.SUPRIMIDO_EN_PRUEBAS
    assert listar_mensajes(escenario.carpeta) == []
    assert fila(escenario.admin, "SELECT estado, proveedor_mensaje_id, intentos FROM abasto.envio_correo WHERE entidad_id = %s", fuera) == ("suprimido_en_pruebas", None, 1)
    assert fila(escenario.admin, "SELECT correo_enviado_en, correo_error FROM abasto.invitacion WHERE id = %s", fuera) == (None, "SUPRIMIDO_EN_PRUEBAS")


@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-003.CA4", "RF-SEG-005.CA5")
async def test_trabajo_de_a_con_un_id_de_b_no_cambia_nada(escenario) -> None:
    a, b = escenario.a, escenario.b
    antes = instantanea(escenario.admin)
    for tipo, ajena in (("invitacion", b.invitacion), ("notificacion", b.notificacion)):
        with pytest.raises(ErrorEntidadNoEncontrada):
            await ejecutar(escenario, args(a, tipo, ajena), adaptador=AdaptadorFalso())
    with pytest.raises(ErrorEntidadNoEncontrada):  # y al revés: el contexto de B no ve lo de A
        await ejecutar(escenario, args(b, "invitacion", a.invitacion), adaptador=AdaptadorFalso())
    assert instantanea(escenario.admin) == antes and listar_mensajes(escenario.carpeta) == []


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-005.CA1", "RF-SEG-005.CA4")
async def test_corre_con_contexto_de_sistema(escenario, monkeypatch) -> None:
    a, vistos = escenario.a, espiar_contexto(monkeypatch)
    await ejecutar(escenario, args(a, "invitacion", a.invitacion, disparado_por=a.admin1), trabajo_id="777")
    assert {(c.empresa_id, c.usuario_id, c.rol, c.actor_tipo, c.sucursal_ids, c.es_plataforma, c.solicitud_id) for c in vistos.contextos} == {
        (a.id, a.admin1, "sistema", "sistema", "todas", False, "777")
    }
    assert vistos.ajustes == {(str(a.id), str(a.admin1), "sistema", "sistema", "777")}
    assert fila(escenario.admin, "SELECT count(*) FROM abasto.auditoria WHERE actor_tipo <> 'sistema'")[0] == 0


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-005.CA2")
async def test_empresa_no_activa_omite_el_correo(escenario) -> None:
    a, falso = escenario.a, AdaptadorFalso()
    ejecutar_sql(escenario.admin, "UPDATE abasto.empresa SET estado = 'suspendida', motivo_suspension = 'pedido_del_cliente' WHERE id = %s", a.id)
    assert await ejecutar(escenario, args(a, "invitacion", a.invitacion), adaptador=falso) == R.OMITIDO_EMPRESA_NO_DISPONIBLE
    ejecutar_sql(escenario.admin, "UPDATE abasto.empresa SET estado = 'por_eliminar', motivo_suspension = NULL, estado_antes_de_eliminar = 'activa', eliminacion_programada_en = now() + interval '14 days' WHERE id = %s", a.id)
    assert await ejecutar(escenario, args(a, "invitacion", a.invitacion), adaptador=falso) == R.OMITIDO_EMPRESA_NO_DISPONIBLE
    assert falso.mensajes == [] and fila(escenario.admin, "SELECT count(*) FROM abasto.envio_correo")[0] == 0


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-003.CA7")
async def test_contexto_en_el_trabajo_y_en_los_registros(escenario, capturar_lineas, monkeypatch) -> None:
    a, vistos = escenario.a, espiar_contexto(monkeypatch)
    await ejecutar(escenario, args(a, "invitacion", a.invitacion), trabajo_id="777")
    lineas = [l for l in capturar_lineas() if l.get("trabajo") == "correo.enviar"]
    assert len(lineas) >= 2  # inicio y fin del trabajo
    assert {(l["empresa_id"], l["solicitud_id"], l["pieza"]) for l in lineas} == {(str(a.id), "777", "trabajador")}
    assert {(e, s) for e, _u, _r, _t, s in vistos.ajustes} == {(str(a.id), "777")}  # los mismos valores en la sesión y en el registro


@pytest.mark.bd
@pytest.mark.criterio("RF-API-021.CA6")
async def test_ningun_registro_lleva_cuerpo_ni_enlace_ni_correo(escenario, capturar_lineas) -> None:
    a = escenario.a
    await ejecutar(escenario, args(a, "invitacion", a.invitacion))
    [m] = listar_mensajes(escenario.carpeta)
    salida = json.dumps(capturar_lineas(), ensure_ascii=False)
    for secreto in (m.destinatario, token_de_enlace(m.enlaces[0]), m.enlaces[0], m.asunto, "Acepta"):
        assert secreto not in salida


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-031.CA2")
async def test_envio_correo_y_fila_de_dominio_en_la_misma_transaccion(escenario, monkeypatch) -> None:
    async def falla(*_a: object, **_k: object) -> None:
        raise RuntimeError("falla al marcar")

    a = escenario.a
    monkeypatch.setattr("abasto_api.trabajos.correo.marcar_fila_de_dominio", falla)
    with pytest.raises(RuntimeError):
        await ejecutar(escenario, args(a, "invitacion", a.invitacion), adaptador=AdaptadorFalso())
    assert fila(escenario.admin, "SELECT estado, intentos FROM abasto.envio_correo WHERE entidad_id = %s", a.invitacion) == ("en_cola", 1)  # el cierre se deshizo completo
    assert fila(escenario.admin, "SELECT correo_enviado_en FROM abasto.invitacion WHERE id = %s", a.invitacion) == (None,)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-111.CA1", "RF-PLAT-111.CA4")
async def test_aviso_se_envia_por_correo_y_se_marca(escenario) -> None:
    a = escenario.a
    assert await ejecutar(escenario, args(a, "notificacion", a.notificacion)) == R.ENVIADO
    [m] = listar_mensajes(escenario.carpeta)
    assert (m.destinatario, m.tipo, m.asunto) == (a.correo_comprador, "aviso", "[Abasto] Tu carga fue rechazada.")
    assert "perfil/avisos" in m.texto and a.nombre in m.texto
    assert fila(escenario.admin, "SELECT enviada_por_correo_en IS NOT NULL, correo_intentos FROM abasto.notificacion WHERE id = %s", a.notificacion) == (True, 0)


@pytest.mark.bd
async def test_aviso_sin_requiere_correo_no_se_envia(escenario) -> None:
    a = escenario.a
    ejecutar_sql(escenario.admin, "UPDATE abasto.notificacion SET requiere_correo = false WHERE id = %s", a.notificacion)
    assert await ejecutar(escenario, args(a, "notificacion", a.notificacion)) == R.OMITIDO_SIN_CORREO
    assert listar_mensajes(escenario.carpeta) == []


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-111.CA5", "RF-API-021.CA5")
async def test_aviso_agotado_queda_en_la_bandeja(escenario, monkeypatch) -> None:
    monkeypatch.setattr("abasto_api.trabajos.correo.capturar_excepcion", lambda *_a, **_k: None)
    a, falso = escenario.a, AdaptadorFalso([ErrorEnvioTemporal("TIEMPO_AGOTADO")] * 6)
    for intento in range(6):
        with pytest.raises(ErrorEnvioTemporal):
            await ejecutar(escenario, args(a, "notificacion", a.notificacion), adaptador=falso, ultimo=intento == 5)
    assert fila(escenario.admin, "SELECT enviada_por_correo_en, correo_intentos FROM abasto.notificacion WHERE id = %s", a.notificacion) == (None, 6)
    assert fila(escenario.admin, "SELECT estado, intentos FROM abasto.envio_correo WHERE entidad_id = %s", a.notificacion) == ("fallido", 6)


@pytest.mark.bd
async def test_aviso_para_el_super_admin(escenario) -> None:
    a = escenario.a  # el super-admin no es miembro: su correo se lee en contexto de plataforma
    aviso = sembrar_notificacion(escenario.admin, a, escenario.super_admins[0], "empresa.creada", "Se creó una empresa.")
    assert await ejecutar(escenario, args(a, "notificacion", aviso)) == R.ENVIADO
    [m] = listar_mensajes(escenario.carpeta)
    assert (m.destinatario, m.asunto) == ("super1@abasto.test", "[Abasto] Se creó una empresa.")


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-113.CA3")
async def test_aviso_obligatorio_sale_con_la_empresa_suspendida(escenario) -> None:
    a = escenario.a
    ejecutar_sql(escenario.admin, "UPDATE abasto.empresa SET estado = 'suspendida', motivo_suspension = 'pedido_del_cliente' WHERE id = %s", a.id)
    obligatorio = sembrar_notificacion(escenario.admin, a, a.admin1, "empresa.suspendida", "Tu empresa está suspendida.")
    assert await ejecutar(escenario, args(a, "notificacion", obligatorio)) == R.ENVIADO
    [m] = listar_mensajes(escenario.carpeta)
    assert m.asunto == "[Abasto] Tu empresa está suspendida." and "perfil/avisos" not in m.texto
    assert await ejecutar(escenario, args(a, "notificacion", a.notificacion)) == R.OMITIDO_EMPRESA_NO_DISPONIBLE  # carga.rechazada no es obligatorio


@pytest.mark.bd
@pytest.mark.criterio("RF-API-018.CA4")
async def test_invitacion_revocada_o_vencida_no_se_envia(escenario) -> None:
    a, falso = escenario.a, AdaptadorFalso()
    ejecutar_sql(escenario.admin, "UPDATE abasto.invitacion SET estado = 'revocada', revocada_en = now() WHERE id = %s", a.invitacion)
    assert await ejecutar(escenario, args(a, "invitacion", a.invitacion), adaptador=falso) == R.OMITIDO_YA_NO_VIGENTE
    vencida = sembrar_invitacion(escenario.admin, a, "otra@abasto.test", vence="-1 hour")
    assert await ejecutar(escenario, args(a, "invitacion", vencida), adaptador=falso) == R.OMITIDO_YA_NO_VIGENTE
    assert falso.mensajes == [] and fila(escenario.admin, "SELECT count(*) FROM abasto.envio_correo")[0] == 0


@pytest.mark.bd
@pytest.mark.criterio("RF-API-018.CA5", "RF-ARQ-007.CA2")
async def test_trabajo_registrado_se_ejecuta_en_el_trabajador(escenario) -> None:
    a = escenario.a
    cola = crear_app_procrastinate(escenario.config, escenario.claves)
    registrar_correo_enviar(cola, escenario.motores.trabajador, escenario.claves, opciones=escenario.opciones, adaptador=escenario.buzon)
    async with cola.open_async():
        assert await encolar_correo(cola, tipo="invitacion", referencia_id=a.invitacion, empresa_id=a.id, disparado_por=a.admin1)
        assert not await encolar_correo(cola, tipo="invitacion", referencia_id=a.invitacion, empresa_id=a.id)  # candado de encolado
        cola_, tarea, candado, candado_encolado, argumentos = fila(
            escenario.admin, "SELECT queue_name, task_name, lock, queueing_lock, args FROM procrastinate.procrastinate_jobs"
        )
        assert (cola_, tarea) == ("correo", "correo.enviar")
        assert candado == candado_encolado == f"correo:invitacion:{a.invitacion}"
        assert set(argumentos) == {"v", "empresa_id", "tipo", "referencia_id", "revision", "disparado_por", "traza_id"}
        assert "@" not in json.dumps(argumentos) and "token" not in json.dumps(argumentos)  # solo ids
        await ejecutar_trabajador(cola, concurrencia=1, esperar=False)
    assert [m.destinatario for m in listar_mensajes(escenario.carpeta)] == [a.correo_invitado]


@pytest.mark.bd
async def test_la_api_encola_con_su_rol(escenario) -> None:
    a = escenario.a
    cola = crear_cola_de_encolado(escenario.config, escenario.claves)
    async with cola.open_async():
        assert await encolar_correo(cola, tipo="invitacion", referencia_id=a.invitacion, empresa_id=a.id)
    assert fila(escenario.admin, "SELECT count(*) FROM procrastinate.procrastinate_jobs WHERE task_name = 'correo.enviar'")[0] == 1
    with psycopg.connect(escenario.urls.api, autocommit=True) as conexion:  # la API encola pero no toma, cierra ni borra trabajos
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conexion.execute("UPDATE procrastinate.procrastinate_jobs SET status = 'failed'")
    with cliente_de(crear_aplicacion(escenario.config)) as cliente:
        assert cliente.app.state.cola is not None
```

Bloque C, el catálogo y la emisión de avisos:

```python
# apps/api/pruebas/avisos/test_catalogo.py
import re

import pytest
from utiles_especificacion import tabla_markdown

from abasto_api.avisos.catalogo import CATALOGO, Destino, DestinoNoDisponible, ErrorEventoDesconocido, verificar_destinos
from infra.rutas import RUTA_00, RUTAS_CAPITULOS

EVENTO = re.compile(r"`([a-z0-9_]+\.[a-z0-9_]+)`")


@pytest.mark.criterio("RF-PLAT-111.CA1")
def test_catalogo_igual_a_01_7_2() -> None:
    esperado: dict[str, tuple[bool, bool]] = {}
    for f in tabla_markdown(RUTAS_CAPITULOS["01"], "7.2 Catálogo de avisos y entrega por defecto"):
        if f["Evento"].startswith("Apertura"):
            continue  # las alertas de plataforma no son un evento de aviso
        for evento in EVENTO.findall(f["Evento"]):
            esperado[evento] = (f["Correo por defecto"] == "Sí", f["Obligatorio"] == "Sí")
    assert {e: (d.correo_por_defecto, d.obligatorio) for e, d in CATALOGO.items()} == esperado
    eventos_00 = {e for f in tabla_markdown(RUTA_00, "10.3 Eventos de dominio y avisos") for e in EVENTO.findall(f["Evento"])}
    assert set(CATALOGO) == eventos_00 and len(CATALOGO) == 42


@pytest.mark.criterio("RF-PLAT-113.CA1")
def test_destinos_de_cuenta_llegan_en_b2_y_b10() -> None:
    for evento in ("usuario.2fa_restablecida", "usuario.cambio_correo_pedido", "usuario.correo_cambiado", "solicitud_plan.actualizada"):
        with pytest.raises(DestinoNoDisponible, match=evento):
            verificar_destinos(evento)
    with pytest.raises(ErrorEventoDesconocido):
        verificar_destinos("oc.inventada")
    assert verificar_destinos("oc.por_aprobar").destinos == (Destino.ADMINISTRADORES,)
```

```python
# apps/api/pruebas/avisos/test_emision.py
import itertools
from uuid import UUID

import pytest
from utiles_correo import EncoladorFalso, contexto_de_persona, ejecutar_sql, fila, filas

from abasto_api.avisos.emision import ContenidoEvento, ResultadoEmision, emitir_evento, esperar_encolados
from abasto_api.bd.adaptador import sesion_de_empresa
from abasto_api.correo.buzon import listar_mensajes
from abasto_api.trabajador import crear_app_procrastinate, ejecutar_trabajador
from abasto_api.trabajos.contexto import contexto_de_trabajo
from abasto_api.trabajos.correo import registrar_correo_enviar
from abasto_api.trabajos.encolado import EncoladorProcrastinate

_PROCESO = itertools.count(1)


def contenido(**cambios: object) -> ContenidoEvento:
    return ContenidoEvento(**({"proceso_id": f"proceso-{next(_PROCESO)}", "texto": "Texto de prueba."} | cambios))


async def emitir(esc, empresa, evento: str, *, encolador=None, contexto=None, **cambios: object) -> ResultadoEmision:
    ctx = contexto or contexto_de_trabajo(empresa.id, "prueba", None)
    motor = esc.motores.trabajador if ctx.rol == "sistema" else esc.motores.api
    async with sesion_de_empresa(motor, ctx) as sesion:
        resultado = await emitir_evento(sesion, evento, contenido(**cambios), encolador=EncoladorFalso() if encolador is None else encolador)
    await esperar_encolados()
    return resultado


def total_avisos(esc) -> int:
    return fila(esc.admin, "SELECT count(*) FROM abasto.notificacion")[0]


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-113.CA1")
async def test_destinatarios_por_rol(escenario) -> None:
    a = escenario.a
    assert (await emitir(escenario, a, "oc.por_aprobar")).usuarios == {a.admin1, a.admin2}
    assert (await emitir(escenario, a, "oc.atrasada", sucursal_ids=(a.sucursal1,))).usuarios == {a.comprador, a.admin1, a.admin2, a.encargado1}
    assert (await emitir(escenario, a, "corrida.exitosa")).usuarios == {a.admin1, a.admin2, a.comprador, a.encargado1, a.encargado2}
    assert (await emitir(escenario, a, "carga.aceptada", personas=(a.comprador,))).usuarios == {a.comprador}
    assert (await emitir(escenario, a, "carga.aceptada", personas=(a.desactivado,))).usuarios == frozenset()  # su membresía no está activa
    assert fila(escenario.admin, "SELECT count(*) FROM abasto.notificacion WHERE empresa_id = %s AND evento = 'oc.por_aprobar'", escenario.b.id)[0] == 0


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-113.CA2")
async def test_no_avisa_al_causante(escenario) -> None:
    a, encolador = escenario.a, EncoladorFalso()
    assert (await emitir(escenario, a, "oc.por_aprobar", causante_id=a.admin1)).usuarios == {a.admin2}
    # emitido desde la petición de una persona: esa persona es el causante y el aviso nace en una transacción propia con rol sistema (T7-a)
    contexto = contexto_de_persona(a.id, a.admin1, "administrador")
    resultado = await emitir(escenario, a, "oc.por_aprobar", contexto=contexto, encolador=encolador)
    assert resultado.usuarios == {a.admin2}
    assert [(l["tipo"], l["referencia_id"]) for l in encolador.llamadas] == [("notificacion", resultado.avisos[0].notificacion_id)]


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-113.CA3")
async def test_empresa_no_activa_solo_obligatorios_a_administradores(escenario) -> None:
    a = escenario.a
    suspender = "UPDATE abasto.empresa SET estado = 'suspendida', motivo_suspension = 'pedido_del_cliente' WHERE id = %s"
    programar = "UPDATE abasto.empresa SET estado = 'por_eliminar', motivo_suspension = NULL, estado_antes_de_eliminar = 'activa', eliminacion_programada_en = now() + interval '14 days' WHERE id = %s"
    for sql in (suspender, programar):
        ejecutar_sql(escenario.admin, "UPDATE abasto.empresa SET estado = 'activa', motivo_suspension = NULL, estado_antes_de_eliminar = NULL, eliminacion_programada_en = NULL WHERE id = %s", a.id)
        ejecutar_sql(escenario.admin, sql, a.id)
        assert (await emitir(escenario, a, "corrida.exitosa")).usuarios == frozenset()
        assert (await emitir(escenario, a, "oc.por_aprobar")).usuarios == frozenset()
        assert (await emitir(escenario, a, "empresa.suspendida")).usuarios == {a.admin1, a.admin2}
        assert (await emitir(escenario, a, "empresa.plan_cambiado")).usuarios == {a.admin1, a.admin2}


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-113.CA4")
async def test_eventos_al_super_admin(escenario) -> None:
    a = escenario.a
    resultado = await emitir(escenario, a, "empresa.creada")
    assert resultado.usuarios == set(escenario.super_admins)
    assert fila(escenario.admin, "SELECT count(*) FROM abasto.notificacion WHERE evento = 'empresa.creada' AND empresa_id = %s", a.id)[0] == 2


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-113.CA5")
async def test_sin_destinatarios_no_se_crea_ningun_aviso(escenario) -> None:
    antes, encolador = total_avisos(escenario), EncoladorFalso()
    resultado = await emitir(escenario, escenario.a, "carga.aceptada", personas=(), encolador=encolador)
    assert resultado.avisos == () and total_avisos(escenario) == antes and encolador.llamadas == []


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-112.CA1", "RF-PLAT-112.CA2", "RF-PLAT-112.CA4")
async def test_agrupa_los_avisos_de_un_mismo_proceso(escenario) -> None:
    a = escenario.a
    grupo = dict(proceso_id="corrida-1", texto="1 línea de OC quedó atrasada.", texto_agrupado="{cantidad} líneas de OC quedaron atrasadas", sucursal_ids=(a.sucursal1,))
    for _ in range(12):
        await emitir(escenario, a, "oc.atrasada", **grupo)
    consulta = "SELECT usuario_id, cantidad_agrupada, texto, agrupacion_clave FROM abasto.notificacion WHERE empresa_id = %s AND evento = 'oc.atrasada'"
    avisos = filas(escenario.admin, consulta, a.id)
    assert {f[0] for f in avisos} == {a.comprador, a.admin1, a.admin2, a.encargado1}  # un aviso por destinatario: nunca uno por producto
    assert {(f[1], f[2], f[3]) for f in avisos} == {(12, "12 líneas de OC quedaron atrasadas", "corrida-1")}
    ejecutar_sql(escenario.admin, "UPDATE abasto.notificacion SET leida_en = now() WHERE evento = 'oc.atrasada'")
    await emitir(escenario, a, "oc.atrasada", **grupo)
    assert {(f[1], f[2]) for f in filas(escenario.admin, consulta, a.id)} == {(13, "13 líneas de OC quedaron atrasadas")}
    assert fila(escenario.admin, "SELECT count(*) FROM abasto.notificacion WHERE evento = 'oc.atrasada' AND leida_en IS NOT NULL")[0] == 0  # T7-k
    await emitir(escenario, a, "oc.atrasada", **(grupo | {"proceso_id": "corrida-2"}))
    assert len(filas(escenario.admin, consulta, a.id)) == 8
    with pytest.raises(ValueError):
        ContenidoEvento(proceso_id="", texto="Texto de prueba.")  # todo emisor trae el id de su proceso (C8)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-112.CA3")
async def test_un_solo_correo_por_aviso_agrupado(escenario) -> None:
    a, encolador = escenario.a, EncoladorFalso()
    for _ in range(12):
        await emitir(escenario, a, "oc.atrasada", proceso_id="corrida-1", sucursal_ids=(a.sucursal1,), encolador=encolador)
    assert [l["tipo"] for l in encolador.llamadas] == ["notificacion"] * 4
    assert len({l["referencia_id"] for l in encolador.llamadas}) == 4


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-111.CA1", "RF-PLAT-111.CA3")
async def test_requiere_correo_segun_catalogo_y_preferencias(escenario) -> None:
    a, b = escenario.a, escenario.b
    ejecutar_sql(
        escenario.admin,
        "INSERT INTO abasto.preferencia_aviso (usuario_id, evento, por_correo) VALUES (%s, 'carga.aceptada', true), (%s, 'carga.rechazada', false), (%s, 'empresa.suspendida', false)",
        a.comprador, a.comprador, a.admin2,
    )

    async def requiere(empresa, evento: str, usuario: UUID) -> bool:
        resultado = await emitir(escenario, empresa, evento, personas=(usuario,))
        return next(x.requiere_correo for x in resultado.avisos if x.usuario_id == usuario)

    # sin preferencia manda el "Correo por defecto" de 01 §7.2
    assert (await requiere(a, "carga.aceptada", a.encargado1), await requiere(a, "carga.rechazada", a.encargado1)) == (False, True)
    # la preferencia manda sobre el defecto y vale en todas las empresas de la persona (CA3)
    assert [await requiere(e, ev, e.comprador) for e in (a, b) for ev in ("carga.aceptada", "carga.rechazada")] == [True, False, True, False]
    # lo obligatorio sale por correo aunque la persona lo haya apagado
    resultado = await emitir(escenario, a, "empresa.suspendida")
    assert {x.usuario_id: x.requiere_correo for x in resultado.avisos} == {a.admin1: True, a.admin2: True}


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-111.CA1")
async def test_el_correo_se_encola_solo_despues_de_confirmar(escenario) -> None:
    a, encolador, antes = escenario.a, EncoladorFalso(), total_avisos(escenario)
    contexto = contexto_de_trabajo(a.id, "prueba", None)
    async with sesion_de_empresa(escenario.motores.trabajador, contexto) as sesion:
        await emitir_evento(sesion, "carga.rechazada", contenido(personas=(a.comprador,)), encolador=encolador)
        await esperar_encolados()
        assert encolador.llamadas == []  # la transacción aún no se confirma
    await esperar_encolados()
    assert [l["tipo"] for l in encolador.llamadas] == ["notificacion"] and total_avisos(escenario) == antes + 1
    with pytest.raises(RuntimeError):
        async with sesion_de_empresa(escenario.motores.trabajador, contexto) as sesion:
            await emitir_evento(sesion, "carga.rechazada", contenido(personas=(a.comprador,)), encolador=encolador)
            raise RuntimeError("deshacer")
    await esperar_encolados()
    assert len(encolador.llamadas) == 1 and total_avisos(escenario) == antes + 1  # con rollback no queda el aviso ni se encola


@pytest.mark.bd
async def test_si_falla_el_encolado_el_aviso_queda_para_la_reconciliacion(escenario) -> None:
    a = escenario.a
    await emitir(escenario, a, "carga.rechazada", personas=(a.comprador,), encolador=EncoladorFalso(error=ConnectionError("cola caída")))
    consulta = "SELECT requiere_correo, enviada_por_correo_en IS NULL FROM abasto.notificacion WHERE usuario_id = %s AND evento = 'carga.rechazada' ORDER BY creado_en DESC"
    assert fila(escenario.admin, consulta, a.comprador) == (True, True)
    async with sesion_de_empresa(escenario.motores.trabajador, contexto_de_trabajo(a.id, "prueba", None)) as sesion:
        await emitir_evento(sesion, "carga.rechazada", contenido(personas=(a.comprador,)))  # sin encolador y sin ninguno configurado: ni encola ni falla
    await esperar_encolados()
    assert len(filas(escenario.admin, consulta, a.comprador)) == 3  # el aviso sembrado y los dos de la prueba


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-111.CA1")
async def test_aviso_de_extremo_a_extremo(escenario) -> None:
    a = escenario.a
    cola = crear_app_procrastinate(escenario.config, escenario.claves)
    registrar_correo_enviar(cola, escenario.motores.trabajador, escenario.claves, opciones=escenario.opciones, adaptador=escenario.buzon)
    async with cola.open_async():
        resultado = await emitir(escenario, a, "carga.rechazada", personas=(a.comprador,), encolador=EncoladorProcrastinate(cola))
        await ejecutar_trabajador(cola, concurrencia=1, esperar=False)
    [m] = [m for m in listar_mensajes(escenario.carpeta) if m.asunto == "[Abasto] Texto de prueba."]
    assert m.destinatario == a.correo_comprador
    assert fila(escenario.admin, "SELECT enviada_por_correo_en IS NOT NULL FROM abasto.notificacion WHERE id = %s", resultado.avisos[0].notificacion_id) == (True,)
```

Bloque D, la web (`apps/web/src/lib/correo.test.ts`):

```ts
import { mkdtemp, readdir, readFile, writeFile } from "node:fs/promises";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { expect, test } from "vitest";

import plantillas from "./correo.plantillas.generado.json";
import { destinatarioPermitido, enviarCorreoDeCuenta, ErrorEnvioCorreo, leerConfiguracionCorreo, renderizarPlantilla } from "./correo";

const CASOS = JSON.parse(readFileSync(new URL("../../../api/pruebas/datos/correo_casos.json", import.meta.url), "utf8")) as Array<{
  nombre: string; plantilla: string; datos: Record<string, string>; esperado: { asunto: string; texto: string; html: string };
}>;
const ENLACE = "http://localhost:3000/api/auth/verify-email?token=T1";
const VERIFICACION = { plantilla: "verificacion", destinatario: "ana@abasto.test", datos: { nombre: "Ana", enlace: ENLACE, vigencia: "24 horas" } } as const;

test("RF-ARQ-010.CA6 · la web entrega solo a la lista permitida", async () => {
  for (const ambiente of ["local", "ci", "pruebas"] as const) {
    expect(["ana@abasto.test", "ANA@Abasto.Test"].every((c) => destinatarioPermitido(c, ambiente))).toBe(true);
    expect(["ana@gmail.com", "ana@evil.abasto.test", "ana@abasto.test.cl"].some((c) => destinatarioPermitido(c, ambiente))).toBe(false);
  }
  expect(destinatarioPermitido("ana@gmail.com", "produccion")).toBe(true);
  const carpeta = await mkdtemp(join(tmpdir(), "buzon-"));
  const config = leerConfiguracionCorreo({ ABASTO_AMBIENTE: "pruebas", ABASTO_BUZON_DIR: carpeta, CORREO_CLAVE_WEB: "x" });
  expect(await enviarCorreoDeCuenta({ ...VERIFICACION, destinatario: "ana@gmail.com" }, config)).toEqual({ estado: "suprimido_en_pruebas", proveedorMensajeId: null });
  expect(await readdir(carpeta)).toEqual([]);
});

test("RF-PLAT-114.CA1 · la verificación del correo se escribe en el buzón con el formato de la API", async () => {
  const carpeta = await mkdtemp(join(tmpdir(), "buzon-"));
  const config = leerConfiguracionCorreo({ ABASTO_AMBIENTE: "local", ABASTO_BUZON_DIR: carpeta });
  const resultado = await enviarCorreoDeCuenta(VERIFICACION, config);
  const archivos = await readdir(carpeta);
  const [json] = archivos.filter((n) => n.endsWith(".json"));
  const registro = JSON.parse(await readFile(join(carpeta, json), "utf8"));
  expect(archivos).toHaveLength(2);
  expect(Object.keys(registro)).toEqual(["v", "id", "creado_en", "pieza", "tipo", "destinatario", "remitente", "asunto", "enlaces", "referencia", "archivo"]);
  expect(registro).toMatchObject({
    v: 1, pieza: "web", tipo: "verificacion", destinatario: "ana@abasto.test", asunto: "Confirma tu correo en Abasto", enlaces: [ENLACE],
    referencia: { entidad: null, entidad_id: null, empresa_id: null }, archivo: json.replace(/\.json$/, ".eml"),
  });
  expect(resultado).toEqual({ estado: "enviado", proveedorMensajeId: `buzon-${registro.id}` });
  const eml = await readFile(join(carpeta, registro.archivo), "utf8");
  expect(eml).toMatch(/^To: ana@abasto\.test\r?$/m);
  expect(eml).toMatch(/^Subject: Confirma tu correo en Abasto\r?$/m);
  const cuerpos = [...eml.matchAll(/Content-Transfer-Encoding: base64\r?\n\r?\n([A-Za-z0-9+/=\r\n]+)/g)].map((m) => Buffer.from(m[1].replace(/\s/g, ""), "base64").toString("utf8"));
  expect(cuerpos).toHaveLength(2);
  expect(cuerpos.every((c) => c.includes(ENLACE))).toBe(true);
});

test("RF-PLAT-114.CA2 · las plantillas de cuenta salen en español con tuteo", () => {
  const cuenta = ["verificacion", "recuperacion", "ya_tienes_cuenta", "contrasena_cambiada", "bloqueo_por_intentos"];
  expect(cuenta.every((c) => c in plantillas)).toBe(true);
  for (const codigo of cuenta) {
    const datos = Object.fromEntries((plantillas as unknown as Record<string, { campos: string[] }>)[codigo].campos.map((c) => [c, `valor-${c}`]));
    const { asunto, texto } = renderizarPlantilla(codigo, datos);
    expect(asunto.length).toBeGreaterThan(0);
    expect(Object.values(datos).every((v) => texto.includes(v))).toBe(true);
    expect(texto).not.toMatch(/\b(usted|ustedes)\b/i);
  }
  expect(renderizarPlantilla("verificacion", { nombre: "Ana", enlace: ENLACE, vigencia: "24 horas" }).asunto).toBe("Confirma tu correo en Abasto");
});

test("RF-ARQ-001.CA5 · la web lee solo su clave de correo y no tiene las de Claude ni las del almacenamiento", () => {
  const entorno = { ABASTO_AMBIENTE: "pruebas", CORREO_CLAVE_WEB: "clave-web", CORREO_CLAVE_TRABAJADOR: "otra", ANTHROPIC_API_KEY: "x", SUPABASE_SERVICE_ROLE_KEY: "y", ABASTO_BUZON_DIR: "/tmp/b" };
  const config = leerConfiguracionCorreo(entorno);
  expect(config.claveProveedor).toBe("clave-web");
  expect(Object.keys(config).sort()).toEqual(["ambiente", "carpetaBuzon", "claveProveedor", "remitente"]);
  expect(JSON.stringify(config)).not.toMatch(/otra|ANTHROPIC|SUPABASE/);
  expect(() => leerConfiguracionCorreo({ ABASTO_AMBIENTE: "pruebas" })).toThrow("CORREO_CLAVE_WEB");
  const fuentes = (carpeta: string): string[] =>
    readdirSync(carpeta).flatMap((n) => (statSync(join(carpeta, n)).isDirectory() ? fuentes(join(carpeta, n)) : /\.(ts|tsx)$/.test(n) && !/\.test(-d)?\.tsx?$/.test(n) ? [join(carpeta, n)] : []));
  for (const ruta of fuentes(fileURLToPath(new URL("..", import.meta.url)))) {
    expect(readFileSync(ruta, "utf8"), ruta).not.toMatch(/ANTHROPIC|SUPABASE_SERVICE|STORAGE_|CORREO_CLAVE_TRABAJADOR/);
  }
});

test("RF-PLAT-114.CA2 · los casos dorados dan lo mismo que en Python", () => {
  expect(CASOS.length).toBeGreaterThanOrEqual(4);
  for (const caso of CASOS) expect(renderizarPlantilla(caso.plantilla, caso.datos), caso.nombre).toEqual(caso.esperado);
});

test("RF-PLAT-114.CA3 · si el buzón no se puede escribir, el error no lleva dirección ni enlace", async () => {
  const ocupado = join(await mkdtemp(join(tmpdir(), "buzon-")), "ocupado");
  await writeFile(ocupado, "x"); // una carpeta que en realidad es un archivo
  const config = leerConfiguracionCorreo({ ABASTO_AMBIENTE: "local", ABASTO_BUZON_DIR: ocupado });
  const error = await enviarCorreoDeCuenta(VERIFICACION, config).catch((e: unknown) => e);
  expect(error).toBeInstanceOf(ErrorEnvioCorreo);
  expect((error as ErrorEnvioCorreo).codigo).toBe("BUZON_NO_ESCRIBIBLE");
  expect((error as ErrorEnvioCorreo).message).not.toMatch(/@|http|token/i);
});

test("los destinatarios con saltos de línea o varias direcciones se rechazan", async () => {
  const carpeta = await mkdtemp(join(tmpdir(), "buzon-"));
  const config = leerConfiguracionCorreo({ ABASTO_AMBIENTE: "local", ABASTO_BUZON_DIR: carpeta });
  for (const malo of ["ana@abasto.test\r\nBcc: x@abasto.test", "a@abasto.test, b@abasto.test", "Ana <ana@abasto.test>", ""]) {
    const error = await enviarCorreoDeCuenta({ ...VERIFICACION, destinatario: malo }, config).catch((e: unknown) => e);
    expect((error as ErrorEnvioCorreo).codigo).toBe("DESTINATARIO_INVALIDO");
  }
  expect(await readdir(carpeta)).toEqual([]);
});
```

Bloque E, el lector del buzón y los documentos (`infra/local/pruebas/test_buzon.py`, `apps/api/pruebas/calidad/test_buzon_documentado.py`, una prueba nueva en `infra/local/pruebas/test_preparar_env.py` y `apps/api/pruebas/migraciones/test_encolado_api.py`):

```python
# infra/local/pruebas/test_buzon.py
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from abasto_api.correo.buzon import BuzonArchivos
from abasto_api.correo.mensaje import MensajeCorreo
from infra.local.buzon import principal

SANTIAGO = ZoneInfo("America/Santiago")


async def enviar_tres(carpeta: Path) -> None:
    for n, (hora, tipo, para) in enumerate([(0, "invitacion", "ana@abasto.test"), (5, "aviso", "ana@abasto.test"), (10, "invitacion", "luis@abasto.test")], start=1):
        reloj = lambda hora=hora: datetime(2026, 11, 2, 10, hora, tzinfo=SANTIAGO)
        buzon = BuzonArchivos(carpeta, remitente="Abasto <no-responder@abasto.test>", ambiente="local", ahora=reloj)
        enlace = f"http://localhost:3000/{'invitacion/TOKEN' if tipo == 'invitacion' else 'avisos?aviso='}{n}"
        await buzon.enviar(MensajeCorreo(plantilla=tipo, destinatario=para, asunto=f"Asunto {n}", texto=enlace, html=f"<p>{enlace}</p>", enlaces=(enlace,)))


@pytest.mark.criterio("RF-ARQ-011.CA3")
async def test_lista_los_ultimos_con_sus_enlaces(tmp_path: Path, capsys) -> None:
    await enviar_tres(tmp_path)
    assert principal(["--carpeta", str(tmp_path), "--ultimos", "2"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "2026-11-02T10:10:00-03:00  invitacion  luis@abasto.test  Asunto 3",
        "  enlace: http://localhost:3000/invitacion/TOKEN3",
        "2026-11-02T10:05:00-03:00  aviso  ana@abasto.test  Asunto 2",
        "  enlace: http://localhost:3000/avisos?aviso=2",
    ]
    assert principal(["--carpeta", str(tmp_path), "--para", "luis@abasto.test"]) == 0
    assert capsys.readouterr().out.splitlines()[0].endswith("luis@abasto.test  Asunto 3")


def test_buzon_vacio(tmp_path: Path, capsys) -> None:
    assert principal(["--carpeta", str(tmp_path / "no-existe")]) == 0
    assert capsys.readouterr().out == f"El buzón está vacío ({tmp_path / 'no-existe'}).\n"


async def test_ignora_archivos_a_medias(tmp_path: Path, capsys) -> None:
    await enviar_tres(tmp_path)
    (tmp_path / "suelto.eml").write_text("sin par", encoding="utf-8")
    (tmp_path / "roto.json").write_text("{no es json", encoding="utf-8")
    (tmp_path / "viejo.json").write_text('{"v": 2}', encoding="utf-8")
    principal(["--carpeta", str(tmp_path)])
    assert capsys.readouterr().out.count("Asunto") == 3


def test_carpeta_por_defecto_es_la_del_entorno(tmp_path: Path, capsys, monkeypatch) -> None:
    monkeypatch.setenv("ABASTO_BUZON_DIR", str(tmp_path))
    principal([])
    assert str(tmp_path) in capsys.readouterr().out
```

```python
# apps/api/pruebas/calidad/test_buzon_documentado.py
from abasto_api.ubicaciones import RUTA_ENV_EJEMPLO
from infra.local.bd_local import leer_env
from infra.rutas import RAIZ_REPO, RUTA_06, RUTA_PLAN


def test_d1_y_la_fila_local_dicen_buzon_de_archivos() -> None:
    d1 = next(l for l in RUTA_PLAN.read_text(encoding="utf-8").splitlines() if l.startswith("| D1 |"))
    assert "Mailpit" not in d1 and "carpeta de archivos" in d1 and "D16" in d1
    local = next(l for l in RUTA_06.read_text(encoding="utf-8").splitlines() if l.startswith("| Local |"))
    assert "ABASTO_BUZON_DIR" in local and "infra.local.buzon" in local and "Mailpit" not in local


def test_variables_y_carpeta_del_buzon() -> None:
    nombres = {"ABASTO_BUZON_DIR", "ABASTO_WEB_URL", "ABASTO_CORREO_REMITENTE", "CORREO_CLAVE_TRABAJADOR", "CORREO_CLAVE_WEB"}
    assert nombres <= set(leer_env(RUTA_ENV_EJEMPLO))
    assert ".buzon/" in (RAIZ_REPO / ".gitignore").read_text(encoding="utf-8").splitlines()
    secretos = (RAIZ_REPO / "docs/operacion/secretos.md").read_text(encoding="utf-8")
    assert "`CORREO_CLAVE_WEB`" in secretos and "`CORREO_CLAVE_TRABAJADOR`" in secretos
```

```python
# agregada a infra/local/pruebas/test_preparar_env.py
def test_preparar_env_fija_el_buzon_y_la_web(tmp_path) -> None:
    assert preparar_env(tmp_path)
    valores = leer_env(tmp_path / ".env")
    assert valores["ABASTO_BUZON_DIR"] == (tmp_path / ".buzon").as_posix()
    assert valores["ABASTO_WEB_URL"] == "http://localhost:3000" and valores["CORREO_CLAVE_WEB"] == ""
```

```python
# apps/api/pruebas/migraciones/test_encolado_api.py
import pytest


@pytest.mark.bd
def test_la_api_solo_encola(conexion_migrada) -> None:
    c = conexion_migrada
    assert c.execute("SELECT has_schema_privilege('abasto_api', 'procrastinate', 'USAGE')").fetchone() == (True,)
    for tabla in ("procrastinate_jobs", "procrastinate_events"):
        privilegios = {
            p: c.execute("SELECT has_table_privilege('abasto_api', %s, %s)", (f"procrastinate.{tabla}", p)).fetchone()[0]
            for p in ("SELECT", "INSERT", "UPDATE", "DELETE")
        }
        assert privilegios == {"SELECT": True, "INSERT": True, "UPDATE": False, "DELETE": False}, tabla
    ejecutables = {
        nombre
        for nombre, ok in c.execute(
            "SELECT p.proname, has_function_privilege('abasto_api', p.oid, 'EXECUTE') FROM pg_proc p "
            "JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'procrastinate' AND p.prokind = 'f'"
        ).fetchall()
        if ok
    }
    assert ejecutables == {"procrastinate_defer_jobs_v1"}
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/correo apps/api/pruebas/avisos infra/local/pruebas/test_buzon.py apps/api/pruebas/calidad/test_buzon_documentado.py apps/api/pruebas/migraciones/test_encolado_api.py -v`
Expected: errores de colección `ModuleNotFoundError: No module named 'abasto_api.correo'` (`abasto_api.avisos` y `abasto_api.trabajos.correo` en sus archivos) y `No module named 'infra.local.buzon'`; `test_d1_y_la_fila_local_dicen_buzon_de_archivos` falla con `assert 'Mailpit' not in ...`, `test_variables_y_carpeta_del_buzon` con la falta de `ABASTO_BUZON_DIR`, y `test_la_api_solo_encola` con `assert (False,) == (True,)`.
Run: `npm run prueba -w apps/web -- src/lib/correo.test.ts`
Expected: `Failed to resolve import "./correo.plantillas.generado.json"` (el archivo no existe).

- [ ] **Step 3: Implementar por bloques**

Orden: A, B, C, D, E y F. Después de cada bloque corre sus pruebas (Step 4) antes de seguir. Los cuerpos quedan para quien implementa; lo que sigue fija lo que la firma no determina.

**A. `abasto_api/correo/`.**
- `plantillas.py`: `{campo}` se reemplaza por el valor ya pasado por `limpiar_linea` (toda secuencia de espacios Unicode y de caracteres de control pasa a un espacio y se recorta), en el asunto y en el texto, y además escapado en el HTML con `&`→`&amp;`, `<`→`&lt;`, `>`→`&gt;`, `"`→`&quot;` y `'`→`&#x27;` (la web aplica lo mismo, carácter por carácter). Un campo que falta o que sobra lanza `ErrorPlantilla`. Textos en español de Chile con tuteo, sin datos comerciales, y cada plantilla usa todos sus campos. Asuntos fijos: `invitacion` = `{invitador} te invitó a {empresa} en Abasto como {rol}` (campos `invitador`, `empresa`, `rol`, `enlace`, `vence`; el texto dice "El enlace sirve una sola vez y vence el {vence}."); `aviso` y `aviso_obligatorio` = `[Abasto] {texto}` (campos `texto`, `empresa`, `enlace` y, solo en `aviso`, `enlace_preferencias`; el texto lleva la empresa, la línea `Ver en Abasto: {enlace}` y, en `aviso`, el pie con el enlace a las preferencias; el HTML lleva el botón `>Ver en Abasto</a>`); `verificacion` = `Confirma tu correo en Abasto` (`nombre`, `enlace`, `vigencia`); `recuperacion` = `Crea una contraseña nueva en Abasto` (`nombre`, `enlace`, `vigencia`); `ya_tienes_cuenta` = `Ya tienes una cuenta en Abasto` (`enlace_entrar`, `enlace_recuperar`); `contrasena_cambiada` = `Tu contraseña de Abasto cambió` (`nombre`, `enlace_recuperar`); `cuenta_eliminada` = `Tu cuenta de Abasto fue eliminada` (`nombre`); `bloqueo_por_intentos` = `Bloqueamos tu entrada a Abasto por unos minutos` (`minutos`, `enlace_recuperar`). El HTML usa solo estilos en línea con la paleta (botón azul petróleo `#0E5A74`, fondo crema `#F7F3EA`, texto `#12262E`) y ninguna imagen remota. `exportar_plantillas()` entrega `{codigo: {"asunto", "texto", "html", "campos": [ordenados]}}` con las claves ordenadas; los comandos `--exportar` y `--casos` escriben los dos archivos con `ensure_ascii=False`, sangría de 2 y una línea final. Genera los dos archivos, revisa `correo_casos.json` a ojo y commitéalos.
- `buzon.py`: `BuzonArchivos.enviar` valida el destinatario (los errores llevan solo el código); si el ambiente está en `AMBIENTES_CON_LISTA` y no está permitido, devuelve `ResultadoEnvio("suprimido_en_pruebas", None)` sin escribir nada. Arma un `EmailMessage` con `From`, `To`, `Subject`, `Date`, `Message-ID` (`<uuid@abasto.test>`) y `X-Abasto-Tipo`, el texto con `set_content(texto, charset="utf-8", cte="base64")` y el HTML con `add_alternative(..., subtype="html", charset="utf-8", cte="base64")`, sin adjuntos. El nombre es la hora UTC de `ahora()` más 8 hex del id. Escribe el `.eml` y después el `.json` (UTF-8, `ensure_ascii=False`, sangría de 2, claves en el orden del formato), cada uno a un temporal y con `os.replace`, dentro de `asyncio.to_thread`; un `OSError` se convierte en `ErrorBuzon`. `listar_mensajes` ignora los `.json` sin `.eml`, los que no se pueden leer y los de `v != 1`, y ordena por `creado_en` descendente.
- `opciones.py` y `adaptador.py` como en Interfaces. Ningún módulo de `correo/` registra una dirección, un enlace o un cuerpo.

**B. `abasto_api/trabajos/`.**
- `contexto.py`: `contexto_de_trabajo` arma el `ContextoC7` de sistema de 07 RF-BD-004.CA6.
- `correo.py`, `enviar_correo`: (1) valida el tipo (`oc_proveedor` lanza `ErrorTipoDeCorreoNoSoportado`); (2) fija `empresa_actual`, `usuario_actual` y `solicitud_actual` (= `trabajo_id`) y los restablece al salir, para que los registros lleven los mismos valores que la sesión (RF-SEG-003.CA7), y delega en una función interna decorada con `envolver_trabajo("correo.enviar")`; (3) transacción A con `sesion_de_empresa(motor, contexto_de_trabajo(...))`: lee la empresa (sin fila, `ErrorEntidadNoEncontrada`; no activa, omite salvo un `notificacion` de evento obligatorio, T7-h), lee la fila de referencia con `SELECT … FOR UPDATE` (sin fila, `ErrorEntidadNoEncontrada` antes de crear o tocar nada), termina sin efecto si ya está marcada (`OMITIDO_YA_ENVIADO`), si la invitación ya no está `pendiente` o venció (`OMITIDO_YA_NO_VIGENTE`) o si el aviso no `requiere_correo` (`OMITIDO_SIN_CORREO`); si sigue, toma o crea la fila abierta de `envio_correo` (`estado = 'en_cola'`, misma `entidad` y `entidad_id`) y le suma un intento y, para una invitación, genera el token (`secrets.token_urlsafe(32)`) y guarda su hash SHA-256 en hexadecimal (T7-c); confirma. El destinatario de un aviso se lee de `usuario` y, si esa fila no se ve (un super-admin), en una sesión de plataforma de solo lectura. (4) Fuera de la transacción arma el `MensajeCorreo` (enlace `{web_url_base}/invitacion/{token}` o `enlace_de_aviso`, `clave_idempotencia = f"{tipo}:{referencia_id}:{revision}"`, vencimiento con `texto_de_instante`, rol con `ETIQUETA_DE_ROL`, `aviso` o `aviso_obligatorio` según el evento) y llama al adaptador. (5) Transacción B: re-lee la fila con `FOR UPDATE` y, en la misma transacción, deja `envio_correo` en `enviado` (con el id del proveedor y `ultimo_error = NULL`) o en `suprimido_en_pruebas` y llama a `marcar_fila_de_dominio` (`correo_enviado_en = now()` y `correo_error = NULL` en la invitación, solo si sigue `pendiente`; `enviada_por_correo_en = now()` en el aviso; si el resultado es `suprimido_en_pruebas`, la invitación queda con `correo_error = 'SUPRIMIDO_EN_PRUEBAS'` y sin `correo_enviado_en`). (6) Si el adaptador lanza `ErrorCorreo`: transacción de falla que guarda `ultimo_error = error.codigo` y, para un aviso, suma `correo_intentos`; si el error es permanente o `es_ultimo_intento`, deja `envio_correo` en `fallido`, la invitación con `correo_error = error.codigo` (T7-i) y llama a `capturar_excepcion(error)`; en los dos casos vuelve a lanzar el error. Cualquier otra excepción (por ejemplo de la base) se propaga sin tocar `envio_correo`. La línea de registro final lleva solo el nombre del resultado y la `traza_id`.
- `registrar_correo_enviar`: `app.task(name="correo.enviar", queue="correo", retry=EstrategiaReintentoCorreo(claves.correo_reintentos_max), pass_context=True)`; la tarea valida los argumentos (`ArgumentosCorreo`, un error de validación es `ErrorArgumentosDeCorreo` sin reintento), calcula `es_ultimo_intento = contexto.job.attempts >= claves.correo_reintentos_max`, usa `trabajo_id = str(contexto.job.id)` y crea el adaptador la primera vez (`crear_adaptador_correo(opciones)`) si no se le pasó uno. `EstrategiaReintentoCorreo.get_retry_decision` devuelve `None` para un `ErrorTrabajoNoReintentable` o un `ErrorEnvioPermanente`, y `RetryDecision(retry_in={"minutes": espera})` en los demás casos mientras `espera_en_minutos` no sea `None`.
- `trabajador.py`: `crear_app_procrastinate(config, claves, motor_trabajador=None)`; con motor, llama a `registrar_correo_enviar(app, motor, claves, opciones=opciones_de_correo(config))`. `aplicacion.py` (`_servir_trabajador`) y `principal.py` (`_correr_trabajador`) pasan `motores.trabajador`.
- `encolado.py`: `encolar_correo` usa `cola.configure_task(name="correo.enviar", queue="correo", lock=clave, queueing_lock=clave).defer_async(**argumentos)` con `traza_id = solicitud_o_nueva()`, y devuelve `False` ante `AlreadyEnqueued`. `crear_cola_de_encolado` usa `crear_conector_de_encolado` (en `bd/adaptador.py`, el único módulo que crea conectores). En el lifespan de `aplicacion.py`, después de `comprobar_arranque`: `cola = crear_cola_de_encolado(...)`, `await cola.open_async()`, `app.state.cola = cola` y `configurar_encolador(EncoladorProcrastinate(cola))`; al terminar, `await esperar_encolados()` y `await cola.close_async()`. Abrir el pool no conecta, así que una base inalcanzable no cambia el arranque (`test_base_inalcanzable_no_bota_la_api` sigue en verde). `_correr_trabajador` hace `configurar_encolador` con su propia cola.
- `claves.py`: agrega `correo_reintentos_max: int` y actualiza `test_claves_plataforma.py`.

**C. `abasto_api/avisos/`.**
- `catalogo.py`: `CATALOGO` copia de 01 §7.2 las columnas "Correo por defecto" y "Obligatorio" de los 42 eventos (`test_catalogo_igual_a_01_7_2` falla si difiere). Destinos, tomados de 01 §7.2 y 00 §10.3 (todos los demás eventos de una fila con dos nombres comparten los destinos de la fila):

| Destinos | Eventos |
|---|---|
| `personas` | `carga.aceptada`, `carga.rechazada`, `oc.aprobada`, `oc.rechazada`, `oc.envio_fallido`, `oc.recepcion_registrada`, `propuesta.creada`, `invitacion.aceptada` |
| `personas`, `administradores`, `compradores` | `carga.en_cuarentena` |
| `administradores` | `carga.inicial_completa`, `conector.correo_rechazado`, `oc.por_aprobar`, `linea_base.lista_para_congelar`, `ia.tope_cercano`, `empresa.plan_cambiado`, `empresa.suspendida`, `empresa.reactivada`, `acceso_soporte.solicitado` |
| `administradores`, `compradores` | `carga.esperando_mapeo`, `traslado.con_diferencia`, `proveedor.plazo_mayor` |
| `administradores`, `compradores`, `encargados_de_sucursales` | `datos.antiguos`, `oc.atrasada`, `traslado.atrasado` |
| `encargados_de_sucursales` | `traslado.enviado` |
| `usuarios_de_la_empresa` | `corrida.exitosa` |
| `usuarios_de_la_empresa`, `super_admin` | `corrida.fallida` |
| `administradores`, `super_admin` | `oc.correo_pausado`, `ia.tope_alcanzado`, `empresa.limite_alcanzado`, `empresa.borrado_programado`, `empresa.borrado_cancelado`, `acceso_soporte.autorizado`, `acceso_soporte.terminado` |
| `super_admin` | `empresa.creada`, `empresa.sin_carga`, `empresa.borrado_fallido`, `solicitud_plan.creada` |
| `segun_quien_movio` (B2) | `solicitud_plan.actualizada` |
| `administradores_de_empresas_del_usuario` (B2 y B10) | `usuario.2fa_restablecida`, `usuario.correo_cambiado` |
| `demas_administradores_de_empresas_del_usuario` (B2) | `usuario.cambio_correo_pedido` |

  `verificar_destinos` lanza `ErrorEventoDesconocido` si el evento no está y `DestinoNoDisponible` (con el nombre del evento en el mensaje) si alguno de sus destinos es de los tres últimos; `emitir_evento` lo llama antes de abrir nada.
- `destinatarios.py`: una consulta por destino sobre `membresia` activa (y `membresia_sucursal` para los Encargados de `contenido.sucursal_ids`), `personas` solo si su membresía sigue activa, y `super_admin` con `listar_super_admins(sesion.bind)`. Une los destinos, quita al causante (`contenido.causante_id` o `app.usuario_actual()`) y, si la empresa no está `activa`, deja solo a los miembros que son Administradores cuando el evento es obligatorio (los super-admin no se filtran). Ordena por id para que dos emisores simultáneos tomen los candados en el mismo orden.
- `emision.py`: `emitir_evento` (1) valida el evento y lee en una sola consulta `app.rol_actual()`, `app.usuario_actual()` y `app.empresa_actual()` (sin empresa, `ErrorContextoDeEmision`); (2) si el rol es `sistema`, escribe en la sesión del emisor; si no, abre `sesion_de_empresa(sesion.bind, contexto_de_trabajo(empresa_id, solicitud_o_nueva(), usuario))` y escribe ahí (T7-a); (3) lee las preferencias con `SELECT usuario_id, por_correo FROM app.preferencias_correo(:evento, :usuarios)` y calcula `requiere_correo = obligatorio OR coalesce(por_correo, correo_por_defecto)`; (4) inserta con `INSERT … ON CONFLICT (empresa_id, usuario_id, evento, agrupacion_clave) WHERE agrupacion_clave IS NOT NULL DO UPDATE SET cantidad_agrupada = notificacion.cantidad_agrupada + EXCLUDED.cantidad_agrupada, leida_en = NULL, texto = <el texto agrupado con la cantidad nueva si hay `texto_agrupado`, si no el que ya tenía> RETURNING id, requiere_correo, (xmax = 0) AS nueva`, con `agrupacion_clave = contenido.proceso_id`; (5) encola `correo.enviar` (`tipo="notificacion"`, `revision=None`, `disparado_por` = el usuario del contexto) solo por los avisos `nueva` con `requiere_correo`, después de confirmar (T7-b): en la sesión del emisor, con un `after_commit` de `sesion.sync_session` que crea una tarea de asyncio por llamada y la guarda en un conjunto de módulo, y un `after_rollback` que descarta las pendientes; en la transacción propia, apenas sale del `async with`. Una falla del encolador se registra (sin datos personales), va al monitoreo y no se propaga. `esperar_encolados` espera esas tareas. Sin `encolador` y sin ninguno configurado, no encola y escribe una línea de aviso.

**D. `apps/web/src/lib/correo.ts`.**
- `renderizarPlantilla` usa `correo.plantillas.generado.json` con las mismas reglas de limpieza y de escape que Python (la prueba de casos dorados las compara); un campo que falta lanza un `Error` con el código de la plantilla.
- `leerConfiguracionCorreo` lee solo `ABASTO_AMBIENTE`, `ABASTO_BUZON_DIR` (por defecto `join(process.cwd(), "..", "..", ".buzon")`), `ABASTO_CORREO_REMITENTE` (por defecto `Abasto <no-responder@abasto.test>`) y `CORREO_CLAVE_WEB`, que en `pruebas` y `produccion` es obligatoria y su falta lanza un error que nombra la variable.
- `enviarCorreoDeCuenta` valida el destinatario (`ErrorEnvioCorreo` con `DESTINATARIO_INVALIDO`), suprime fuera de la lista en `local`, `ci` y `pruebas`, arma el `.eml` a mano (cabeceras `From`, `To`, `Subject` con RFC 2047 en base64 si no es ASCII, `Date`, `Message-ID`, `MIME-Version: 1.0`, `multipart/alternative` con las dos partes en base64 UTF-8 y líneas de 76 caracteres) y el `.json` en el orden del formato (`pieza: "web"`, `referencia` con tres nulos), y escribe como Python: el `.eml` y después el `.json`, cada uno a un temporal y con `rename`. `mkdir` o `writeFile` que fallan lanzan `ErrorEnvioCorreo("BUZON_NO_ESCRIBIBLE")` sin dirección, enlace ni texto del sistema. Fuera de `local` y `ci`, sin proveedor, lanza `ErrorEnvioCorreo("PROVEEDOR_NO_DISPONIBLE")` (T7-l).

**E. Lector y documentos.**
- `infra/local/buzon.py`: `principal` lee la carpeta de `--carpeta`, si no de `ABASTO_BUZON_DIR` y, si no, de `RAIZ_REPO / ".buzon"`, y llama a `listar_mensajes`. No imprime cuerpos.
- `.env.example` (los cinco nombres, vacíos), `preparar_env` (`ABASTO_BUZON_DIR = <raíz>/.buzon` y `ABASTO_WEB_URL = http://localhost:3000`), `.gitignore` (`.buzon/`) y `docs/operacion/secretos.md` (filas `CORREO_CLAVE_WEB` en la web y `CORREO_CLAVE_TRABAJADOR` en la API y el trabajador, ambos en pruebas y producción, dueño Fundador, "Sin rotar", y sacar del párrafo de notas la mención del correo).
- D1 del plan de B0: reemplazar "el buzón local (B1, Mailpit en zip)" por "el buzón local (B1: una carpeta de archivos, D16 del plan de B1)", y la fila Local de 06 RF-ARQ-011: "correo a un buzón local" por "correo a un buzón de archivos (una carpeta, `ABASTO_BUZON_DIR`, que `uv run python -m infra.local.buzon` lista; D16 del plan de B1)". Ambas citan D16 y esta tarea.

**F. Revisión `encolado_api`** (`down_revision` = la cabeza que da `uv run alembic -c apps/api/alembic.ini heads` justo antes de unir; si cambió al rebasar, se vuelve a apuntar `down_revision` (D43); `uv run alembic -c apps/api/alembic.ini revision -m encolado_api` y renombrar a `<AAAAMMDD_HHMM>_<rev>_encolado_api.py`). Como `abasto_owner`: `GRANT USAGE ON SCHEMA procrastinate TO abasto_api`; `GRANT SELECT, INSERT ON procrastinate.procrastinate_jobs, procrastinate.procrastinate_events TO abasto_api`; `GRANT USAGE ON SEQUENCE procrastinate.procrastinate_jobs_id_seq, procrastinate.procrastinate_events_id_seq TO abasto_api`; `GRANT EXECUTE ON FUNCTION procrastinate.procrastinate_defer_jobs_v1(procrastinate.procrastinate_job_to_defer_v1[]) TO abasto_api`. Su `downgrade` revoca lo mismo. Agrega a `infra/sql/matriz_grants.csv`, con el formato de las filas que ya hay, una fila por privilegio de esa lista, y cambia en `test_privilegios_y_dominios.USO_DE_ESQUEMAS` la fila de `abasto_api` a `esquema in ("abasto", "app", "procrastinate")`.

- [ ] **Step 4: Ver que pasan**

Run: `uv run pytest apps/api/pruebas/correo/test_adaptador.py -v`
Expected: `12 passed`.
Run: `uv run python -m infra.local.levantar && uv run pytest apps/api/pruebas/correo/test_trabajo_correo.py -v`
Expected: `21 passed`.
Run: `uv run pytest apps/api/pruebas/avisos -v`
Expected: `13 passed` (2 del catálogo y 11 de la emisión).
Run: `uv run pytest infra/local/pruebas/test_buzon.py apps/api/pruebas/calidad/test_buzon_documentado.py apps/api/pruebas/migraciones/test_encolado_api.py -v && uv run pytest infra/local/pruebas/test_preparar_env.py -k fija_el_buzon -v`
Expected: `7 passed` (4 del lector, 2 de documentos y 1 de la revisión) y `1 passed` (`preparar_env`).
Run: `npm run prueba -w apps/web -- src/lib/correo.test.ts`
Expected: `7 passed`.
Run: `uv run python -m infra.local.levantar && uv run python -m infra.ci.verificar_local`
Expected: todas las verificaciones en verde (D30): `uv run pytest` completo, incluida la batería de aislamiento y las pruebas de catálogo con la matriz de grants nueva, `ruff format --check`, `ruff check`, `mypy`, y `npm run prueba`, `npm run lint` y `npm run tipos` en `apps/web`.
Run (a mano, para mirar el resultado): `uv run python -m infra.local.buzon --ultimos 3`
Expected: `El buzón está vacío (<raíz del worktree>/.buzon).` en un worktree que no ha enviado correos.

- [ ] **Step 5: Commit**

Un commit por bloque, en este orden, cada uno con sus pruebas:

```bash
git add apps/api/src/abasto_api/correo apps/api/pruebas/correo/test_adaptador.py apps/api/pruebas/datos apps/api/pruebas/utiles_correo.py apps/web/src/lib/correo.plantillas.generado.json .env.example .gitignore infra/local/preparar_env.py infra/local/pruebas/test_preparar_env.py docs/operacion/secretos.md
git commit -m "feat(correo): adaptador único, buzón de archivos, lista permitida y plantillas de cuenta e invitación (D16)"
git add apps/api/src/abasto_api/trabajos apps/api/src/abasto_api/trabajador.py apps/api/src/abasto_api/aplicacion.py apps/api/src/abasto_api/principal.py apps/api/src/abasto_api/claves.py apps/api/src/abasto_api/bd/adaptador.py apps/api/migraciones/versions infra/sql/matriz_grants.csv apps/api/pruebas
git commit -m "feat(trabajos): correo.enviar con reintentos, envio_correo y encolado de la API"
git add apps/api/src/abasto_api/avisos apps/api/pruebas/avisos
git commit -m "feat(avisos): catálogo de 01 §7.2, destinatarios por rol y emisión con agrupación"
git add apps/web/src/lib/correo.ts apps/web/src/lib/correo.test.ts
git commit -m "feat(web): correo de cuenta de la web con el formato del buzón"
git add infra/local/buzon.py infra/local/pruebas/test_buzon.py apps/api/pruebas/calidad/test_buzon_documentado.py docs/plan/2026-11-01-b0-cimientos.md docs/requerimientos/06-arquitectura-seguridad-y-rnf.md
git commit -m "docs(correo): D1 de B0, fila Local de 06 y lector del buzón (D16)"
```

**Aporta al encabezado.** Entrada para el Review Focus: **correo enviado dos veces o con un enlace que no sirve** (`correo.enviar`): con un reintento tras un fallo del proveedor, la invitación guarda el hash del token antes de enviar y marca `correo_enviado_en` en la misma transacción que `envio_correo`; dos ejecuciones del mismo trabajo mandan un solo correo y el enlace del primer intento fallido deja de servir. Pruebas en la Tarea 7 (`test_correo_confirmado_no_se_reenvia`, `test_se_reintenta_solo_si_no_hay_id_de_envio`, `test_envio_correo_y_fila_de_dominio_en_la_misma_transaccion`). Las filas T7-a a T7-l van a "Desviaciones y decisiones del plan". En "Diferidos con motivo" ya están las partes diferidas de esta tarea (RF-PLAT-113.CA1 y RF-PLAT-114.CA1 en la fila de B2, RF-SEG-005.CA1 y CA3 en la de B3, RF-ARQ-010.CA1 a CA3, CA5, CA8 y CA9 en las suyas), y 01 RF-PLAT-114.CA1 (correos de 2FA activada, desactivada y restablecida) ya está en la primera fila de esa tabla (C3, B10).
