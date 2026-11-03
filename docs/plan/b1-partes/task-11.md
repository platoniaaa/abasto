### Task 11: Datos de la empresa y sucursales

**Revisión de Alembic (D43):** solo si su Step 0 lo pide (`grants_empresa_sucursal`, T11-11). En la cadena, después de la 12 y antes de la 13: empieza con la 12 unida; `down_revision` = la cabeza que da `uv run alembic -c apps/api/alembic.ini heads` justo antes de unir; si cambió al rebasar, se vuelve a apuntar `down_revision` (D43).

Cumple 01 RF-PLAT-011.CA1, CA2, CA3, CA4, CA5 (Administrador, Comprador y Encargado; el super-admin con soporte de lectura y escritura está en "Diferidos con motivo", B2), CA6 y CA7; RF-PLAT-020.CA1, CA2, CA3, CA4 y CA5 (la API entrega los datos y la confirmación; las filas, la advertencia y el botón los dibuja la Tarea 17); RF-PLAT-022.CA1 (fija `activa`, conserva los datos, deja de contarla en `limite_sucursales` y audita `sucursal.desactivada`; el rechazo de cargas y la exclusión del motor están en "Diferidos con motivo"), CA2, CA3 y CA6. De RF-PLAT-022.CA7 y CA8 construye la ruta, el marcado de `eliminado_en` y el registro de comprobaciones de datos, y los prueba con una comprobación de prueba; los CA completos están en "Diferidos con motivo" (B3 y B4 a B6) porque `carga_archivo`, `foto_stock`, `venta`, `comprometido`, `orden_compra`, `recepcion` y `traslado` no existen todavía. De RF-PLAT-022.CA4 deja solo el gancho vacío (`COMPROBACIONES_DE_PENDIENTES`); el CA es de B4 a B6. Aporta, sin cerrarlo, a RF-PLAT-020.CA6: escribe `sucursal.actualizada` con antes y después; el efecto sobre el motor es del bloque 03. Usa, sin cerrarlos, 07 RF-API-007.CA3 y CA6 (`verificar_cupo` de `limite_sucursales` al crear y al reactivar), RF-API-005 y RF-API-006 (Tarea 9), y RF-API-003.CA4 para `CONFLICTO_UNICIDAD`.

No requiere del fundador: todo corre en el PC con datos sintéticos y sin cuentas.

Rama y worktree: `b1/t11-empresa-y-sucursales`, desde `main` con la Tarea 10 unida.

**Files:**
- Create: `apps/api/src/abasto_api/rut.py`, `apps/api/src/abasto_api/regiones.py`
- Create: `apps/api/src/abasto_api/esquemas/empresa.py`, `apps/api/src/abasto_api/esquemas/sucursales.py`
- Create: `apps/api/src/abasto_api/empresas/datos.py` (cambios de la empresa y su RUT), `apps/api/src/abasto_api/empresas/dependencias.py` (`con_permiso`, `sucursal_existente`)
- Create: `apps/api/src/abasto_api/sucursales/__init__.py`, `apps/api/src/abasto_api/sucursales/servicio.py` (candado, unicidad, reglas de desactivar y eliminar), `apps/api/src/abasto_api/sucursales/comprobaciones.py` (los registros que crecen por bloque)
- Create: `apps/api/src/abasto_api/rutas/empresa.py`, `apps/api/src/abasto_api/rutas/sucursales.py`
- Create: `apps/api/pruebas/utiles_empresa.py` (ayudantes sobre la fixture `cuentas` de la Tarea 10)
- Modify: `apps/api/src/abasto_api/aplicacion.py` (incluye los dos enrutadores); `apps/api/openapi.json` y `apps/web/src/api/esquema.d.ts` (regenerados); `apps/web/src/api/esquema.test-d.ts`
- Modify: `docs/requerimientos/01-plataforma-y-planes.md` (ejemplo de RUT de RF-PLAT-011.CA2); `docs/requerimientos/07-modelo-de-datos-y-api.md` (filas de sucursales y de `PATCH /api/v1/empresa` de RF-API-008, fila nueva `POST /api/v1/sucursales/{id}/eliminar`, `detalle.restriccion` de `CONFLICTO_UNICIDAD`, nota bajo `sucursal`), citando las decisiones T11-1, T11-2, T11-3 y T11-4
- Conditional (solo si el Step 0 lo pide): revisión nueva `apps/api/migraciones/versions/<AAAAMMDD_HHMM>_<rev>_grants_empresa_sucursal.py` al final de la cadena, con las filas de `infra/sql/matriz_grants.csv` que falten
- Test: `apps/api/pruebas/unitarias/test_rut.py`, `apps/api/pruebas/unitarias/test_regiones.py`, `apps/api/pruebas/cuentas/test_empresa.py`, `apps/api/pruebas/cuentas/test_sucursales.py`, `apps/api/pruebas/cuentas/test_sucursales_estado.py`, `apps/api/pruebas/calidad/test_comprobaciones_de_sucursal.py`, `apps/api/pruebas/bd/test_grants_empresa_sucursal.py`, `apps/web/src/api/esquema.test-d.ts`

Las pruebas HTTP van en `apps/api/pruebas/cuentas/` porque usan la fixture `cuentas` de la Tarea 10 (`apps/api/pruebas/cuentas/conftest.py`), que esta tarea no toca.

**Decisiones del plan de esta tarea** (al unir las partes pasan a la tabla "Desviaciones y decisiones del plan" del encabezado con el número que siga):

| # | Qué dice el requisito | Qué hace el plan | Por qué | Costo si me equivoco |
|---|---|---|---|---|
| T11-1 | 01 RF-PLAT-011.CA2: "por ejemplo, `76123456-K`" | Decisión del plan: ese RUT no es válido (su dígito verificador por módulo 11 es `0`, no `K`). Las pruebas usan `76123451-K` (válido, con `K`) y `76123456-0` (válido, con `0`), y la tarea corrige el ejemplo de 01. Aprueba 01 | Un ejemplo que la propia validación rechaza haría fallar a quien lo copie | Ninguno: es un texto |
| T11-2 | 07 RF-API-008: `POST` y `PATCH /api/v1/sucursales` reciben `rol`, `prioridad_reparto`, `comuna`, `fecha_apertura` y `direccion`, y `GET` filtra por `rol` | Decisión del plan: en B1 la API acepta solo `codigo`, `nombre`, `region_codigo`, `vende_al_publico` y, en `PATCH`, `activa` y `confirmar_cambio_codigo`; lo demás responde 422 `CAMPO_NO_PERMITIDO`, y el filtro de lista es solo `activa`. Se corrige 07. El rol `bodega_central` (RF-PLAT-021, B5) no se puede dar en B1; cuando llegue, el campo `rol` de la sucursal choca con `CAMPOS_DE_CONTEXTO` de `esquemas/base.py` y con `rechazar_parametros_de_contexto` (que hoy rechazan `rol` en cualquier cuerpo y parámetro), así que RF-PLAT-021 tendrá que exentar esas rutas o llamar al campo de otro modo. La mitad de bodega central de la decisión T9-7 de la Tarea 9 ("la agrega la Tarea 11") pasa a B5 con RF-PLAT-021 | `rol` es de RF-PLAT-021 (no está en la fila B1 de 08); `prioridad_reparto`, `comuna`, `fecha_apertura` y `direccion` los usan 02, 03 y 04, y sin ellos la pantalla no tendría para qué pedirlos | Si el dueño de 07 prefiere aceptarlos ya, son campos opcionales sin lógica (1 hora) y hay que resolver el choque con `CAMPOS_DE_CONTEXTO` en esta tarea |
| T11-3 | 07 `sucursal`: único `(empresa_id, codigo) WHERE eliminado_en IS NULL` distingue mayúsculas; 01 RF-PLAT-020.CA3 pide no distinguirlas y también para el nombre | Decisión del plan: la API comprueba código y nombre comparando con `str.casefold()` entre las sucursales no eliminadas (activas e inactivas) de la empresa, bajo el candado `SELECT id FROM abasto.empresa WHERE id = app.empresa_actual() FOR UPDATE` que toman crear, editar y eliminar, y responde `CONFLICTO_UNICIDAD` con `detalle.restriccion` = `sucursal_codigo` o `sucursal_nombre`. El único exacto de la base queda de respaldo y no se toca. Se anota en 07 | Sin cambiar las revisiones de las Tareas 1 a 5 y sin depender de la configuración regional de la base (`lower()` no pliega la `Ñ` en una base con regla de ordenación `C`) | Si la base necesita el respaldo sin mayúsculas, una revisión con dos únicos sobre `lower()` (1 tarea); la API no cambia |
| T11-4 | 07 no tiene ruta para eliminar una sucursal y 00 §3.1 manda acciones como `POST` de subrecurso en infinitivo | Decisión del plan: `POST /api/v1/sucursales/{id}/eliminar` (Idem, Rev; A, S-E) responde 200 `{id, eliminada_en}`; no hay `DELETE`. Se agrega la fila a 07 | RF-PLAT-022.CA7 la exige, y un `DELETE` sin cuerpo no encaja con la repetición idempotente (RF-API-005.CA3 guarda código y cuerpo) | Renombrar una ruta y su tipo en la web |
| T11-5 | 01 RF-PLAT-020.CA4: advertir del cambio de código y "guardar el cambio solo con confirmación" | Decisión del plan: la confirmación se exige en la API: `PATCH` con un `codigo` distinto del actual y sin `confirmar_cambio_codigo: true` responde 409 `CONFIRMACION_REQUERIDA` con `detalle = {confirmacion: "cambio_codigo", codigo_actual, codigo_nuevo}` y el texto de CA4; la Tarea 17 muestra el diálogo y repite con la confirmación | Una advertencia solo en la pantalla no impide el cambio por quien llama la API | Ninguno: el campo se quita sin migración |
| T11-6 | 01 RF-PLAT-022 no fija el orden de los rechazos | Decisión del plan: al desactivar, `SUCURSAL_UNICA`, luego `ENCARGADO_SIN_SUCURSAL`, luego `SUCURSAL_CON_PENDIENTES`; al eliminar, `SUCURSAL_CON_DATOS`, luego (solo si está activa) `SUCURSAL_UNICA` y `ENCARGADO_SIN_SUCURSAL`. Eliminar una sucursal ya inactiva no revisa esas dos reglas, porque no cuenta. Los datos que bloquean la eliminación son un registro `COMPROBACIONES_DE_DATOS` por tabla y los pendientes un registro `COMPROBACIONES_DE_PENDIENTES`, vacíos en B1; una prueba de `calidad` exige que las claves registradas sean exactamente las tablas de `TABLAS_CON_DATOS_DE_SUCURSAL` que ya existen (el mismo patrón de D21 y D22) | Cada bloque agrega su comprobación junto con su tabla y esa prueba le avisa si la olvida | Cambiar el orden de dos errores |
| T11-7 | 01 RF-PLAT-020.CA1: mostrar "1 de 1"; 07: `GET /api/v1/sucursales` devuelve la lista de `sucursal` | Decisión del plan: la lista suma `uso_sucursales` y `limite_sucursales` (de C6) y los devuelve `null` al Encargado, que no ve el plan (T9-2) | La web decide el botón "Agregar sucursal" (CA5) sin otra llamada | Un campo más |
| T11-8 | 07: `PATCH /api/v1/empresa` recibe `dolor_principal` | Decisión del plan: se cambian solo los campos que vienen en el cuerpo; `null` limpia `razon_social`, `rut`, `rubro`, `sistema_ventas` y `sistema_ventas_detalle` (no `nombre_fantasia`); si `sistema_ventas` deja de ser `otro` se limpia `sistema_ventas_detalle` y, si el cuerpo trae un detalle con un sistema que no es `otro`, responde 422 `VALOR_NO_PERMITIDO` en `sistema_ventas_detalle`; un RUT con ceros a la izquierda o de 9 dígitos es `RUT_INVALIDO`. `dolor_principal` no se acepta (lo llena 05, B7). La salida trae `moneda` = `CLP`, `zona_horaria` = `America/Santiago` e `idioma` = `es-CL` como constantes y ningún campo de borrado, suspensión ni contrato | CA1 y CA6 de RF-PLAT-011 y 07 RF-API-008.CA6 | Un campo más o menos en la salida |
| T11-9 | 07 RF-API-006.CA3 no dice qué hacer con un `PATCH` que no cambia nada | Decisión del plan: se comprueba la revisión (412 si no coincide) y, si no hay cambios, responde 200 con la fila actual sin escribir, sin subir la `revision` y sin auditar | Un guardado repetido no debe ensuciar la auditoría ni invalidar la pantalla de otra persona | Una fila de auditoría de más |
| T11-10 | 07 RF-BD-005: `sucursal` solo tiene las políticas E y Sp (no hay política por sucursal) | Decisión del plan: el alcance del Encargado lo aplica la API (`id IN contexto.sucursal_ids`), igual en la lista, en `GET {id}` y en las dependencias de existencia: lo ajeno responde 404 `NO_ENCONTRADO` (01 RF-PLAT-042.CA3). Los permisos por rol salen de la matriz de la Tarea 8 | Si fuera la base la que filtra, `uso()` contaría mal (T9-2) | Si 07 agrega una política S a `sucursal`, la API sigue igual y la base suma una defensa |
| T11-11 | 06 RF-SEG-002: `abasto_api` con los privilegios mínimos de la matriz | Decisión del plan: el Step 0 comprueba que `abasto_api` pueda hacer lo que estas rutas escriben (`UPDATE` de las seis columnas editables de `empresa`, `SELECT`, `INSERT` y `UPDATE` de las columnas editables de `sucursal`, y ningún `DELETE` sobre `sucursal`). Si falta algo, la tarea agrega una sola revisión `grants_empresa_sucursal` al final de la cadena (lo permiten las Global Constraints) y lo anota aquí | Sin esos privilegios el `PATCH` fallaría con 42501 y se vería como 404 | Una revisión de más que rebasar si otra tarea creó la cabeza antes |

**Interfaces:**
- Consumes:
  - De la Tarea 2: `ContextoC7` (`empresa_id`, `usuario_id`, `rol`, `sucursal_ids`, `acceso_soporte_id`, `es_plataforma`, `actor_tipo`, `solicitud_id`) y `sesion_de_empresa(motor, contexto)` de `abasto_api/bd/adaptador.py`, un administrador de contexto asíncrono que entrega una `AsyncSession` y confirma al salir; los modelos `Empresa` y `Usuario`; la política de `usuario` que deja al contexto de una empresa leer el nombre y el correo de los miembros de esa empresa. El plan supone que `Empresa` y `Sucursal` están en `abasto_api/modelos/plataforma.py`; si las Tareas 2 y 3 los dejaron en otro módulo, cambia solo el `import`.
  - De la Tarea 3: las tablas `sucursal` (con `revision`, `eliminado_en` y `app.marcar_actualizacion`), `membresia` y `membresia_sucursal`, el único parcial `(empresa_id, codigo) WHERE eliminado_en IS NULL` y el modelo `Sucursal` (`id`, `empresa_id`, `codigo`, `nombre`, `rol`, `vende_al_publico`, `activa`, `region_codigo`, `creado_en`, `revision`, `eliminado_en`).
  - De la Tarea 4: `registrar_auditoria(sesion, accion, entidad, entidad_id, antes, despues, detalle)` de `abasto_api/auditoria/registro.py` y el `StrEnum` de `abasto_api/auditoria/acciones.py`, que esta tarea importa como `AccionAuditoria` y usa por valor (`AccionAuditoria("sucursal.creada")`), para no depender del nombre de sus miembros.
  - De la Tarea 8: `contexto_de_empresa` (dependencia que devuelve `ContextoSolicitud`, con los controles de sesión, términos, empresa activa y estado de la empresa; el C7 va en su atributo `.contexto`); `verificar_permiso(contexto: ContextoC7, accion: Accion) -> None` y `permisos.Accion`, que esta tarea importa como `AccionPermiso`. De la lista cerrada de la Tarea 8 usa `EMPRESA_VER`, `EMPRESA_EDITAR`, `SUCURSALES_VER` y `SUCURSALES_GESTIONAR` (filas "Ver datos de la empresa", "Editar datos de la empresa", "Ver sucursales" y "Crear, editar, desactivar, reactivar o eliminar sucursales"); `emisor_de_tokens` y `crear_sesion_ba` los usa la fixture `cuentas`.
  - De la Tarea 9: `planes.verificar_cupo(sesion, clave, n=1)`, `planes.uso(sesion, clave)`, `planes.limite(sesion, clave)` y `ClaveLimite.LIMITE_SUCURSALES`; `idempotencia.con_idempotencia(dependencia_contexto)` y `ClaveRegistrada` (con `.contexto`); `revision_fila.exigir_if_match`, `comprobar_revision(actual, pedida)`, `actualizar_con_revision(sesion, tabla, id_fila, revision, valores)`, `ModeloEditable` y `RespuestaEditable`. La convención de la Tarea 9 manda el orden de parámetros: contexto, existencia, `If-Match`, `Idempotency-Key`, cuerpo.
  - De la Tarea 10: la fixture `cuentas` (`persona`, `empresa`, `miembro`, `sucursal`, `sucursal_principal`, `cabeceras`, `cliente`, `valor`, `fila`, `ejecutar`, `auditoria`); `POST /api/v1/registro`, que deja la empresa en Gratis con la sucursal `principal` / "Sucursal principal"; y el disparador `app.marcar_actualizacion_empresa`, por el que auditar no sube la `revision` de `empresa`.
  - De B0: `ModeloEntrada`, `ModeloSalida`, `Instante`, `EspecificacionLista`, `leer_parametros`, `aplicar`, `consulta_total`, `filas_de_la_pagina`, `armar_pagina` y `RespuestaLista` de `paginacion.py`; `ErrorAbasto`, `CodigoError`, `CampoInvalido` y `CodigoCampo`; `crear_aplicacion`; `app.state.motores`, `app.state.claves` y `app.state.config.cursor_clave_hmac`; las fixtures `base_desechable`, `conexion_migrada`; `hypothesis`.
- Produces:
  - `abasto_api/rut.py`: `class RutInvalido(ValueError)`; `digito_verificador(cuerpo: str) -> str` (módulo 11: se multiplican los dígitos de derecha a izquierda por 2, 3, 4, 5, 6, 7, 2, 3…, `r = 11 - suma % 11`, `11` → `"0"`, `10` → `"K"`); `normalizar_rut(texto: str) -> str` (acepta con o sin puntos y con o sin guion, `K` o `k`, 7 u 8 dígitos de cuerpo, devuelve `"76123451-K"`; lanza `RutInvalido` si la forma o el dígito no sirven); `rut_valido(texto: str) -> bool`.
  - `abasto_api/regiones.py`: `REGIONES_DE_CHILE: Mapping[str, str]` (solo lectura) con las 16 regiones: `CL-AP`, `CL-TA`, `CL-AN`, `CL-AT`, `CL-CO`, `CL-VS`, `CL-RM`, `CL-LI`, `CL-ML`, `CL-NB`, `CL-BI`, `CL-AR`, `CL-LR`, `CL-LL`, `CL-AI`, `CL-MA` y su nombre.
  - `esquemas/empresa.py`: `class EmpresaSalida(ModeloEditable)` (`id: UUID`, `nombre_fantasia`, `razon_social`, `rut`, `rubro`, `sistema_ventas`, `sistema_ventas_detalle`, `estado`, `origen_alta`, `moneda: Literal["CLP"] = "CLP"`, `zona_horaria: Literal["America/Santiago"] = "America/Santiago"`, `idioma: Literal["es-CL"] = "es-CL"`, `creado_en: Instante`, más `revision`); `Rubro = Literal["distribuidora", "ferreteria", "repuestos", "otro"]`; `SistemaVentas = Literal["bsale", "defontana", "nubox", "laudus", "softland", "random", "manager", "odoo", "otro", "solo_excel"]`; `class ActualizarEmpresa(ModeloEntrada)` (`nombre_fantasia` de 2 a 80, `razon_social` de 2 a 120, `rut` de hasta 20 caracteres, `rubro`, `sistema_ventas`, `sistema_ventas_detalle` de hasta 80; todos opcionales y, salvo `nombre_fantasia`, anulables; un validador `mode="before"` rechaza el `null` explícito de `nombre_fantasia`).
  - `esquemas/sucursales.py`: `CodigoRegion = Literal[<las 16 claves de REGIONES_DE_CHILE>]`; `CodigoSucursal` (`^[A-Za-z0-9_-]{1,20}$`, con espacios de los extremos recortados) y `NombreSucursal` (2 a 80); `class CrearSucursal(ModeloEntrada)` (`codigo`, `nombre`, `region_codigo: CodigoRegion | None = None`, `vende_al_publico: bool = True`); `class ActualizarSucursal(ModeloEntrada)` (todos opcionales: `codigo`, `nombre`, `region_codigo` anulable, `vende_al_publico`, `activa`, `confirmar_cambio_codigo: bool = False`; un validador `mode="before"` por campo rechaza el `null` explícito de los no anulables); `class SucursalSalida(ModeloEditable)` (`id`, `codigo`, `nombre`, `rol: Literal["sucursal", "bodega_central"]`, `vende_al_publico`, `activa`, `region_codigo: str | None`, `creado_en: Instante`, más `revision`); `class RespuestaSucursales(RespuestaLista[SucursalSalida])` (`uso_sucursales: int | None`, `limite_sucursales: int | None`); `class SucursalEliminada(ModeloSalida)` (`id: UUID`, `eliminada_en: Instante`).
  - `empresas/datos.py`: `CAMPOS_EDITABLES_DE_EMPRESA: tuple[str, ...]` (`nombre_fantasia`, `razon_social`, `rut`, `rubro`, `sistema_ventas`, `sistema_ventas_detalle`); `rut_o_error(texto: str) -> str` (lanza `ErrorAbasto(RUT_INVALIDO, mensaje="El RUT no es válido. Revisa el dígito verificador.", detalle={"campo": "rut"})`); `cambios_de_empresa(actual: Mapping[str, object], cuerpo: ActualizarEmpresa, rut: str | None) -> dict[str, object]`.
  - `empresas/dependencias.py`: `con_permiso(accion: AccionPermiso) -> Callable[..., Awaitable[ContextoC7]]` (con `functools.cache`, así FastAPI reutiliza la misma dependencia en la solicitud); `sucursal_existente(accion: AccionPermiso) -> Callable[..., Awaitable[UUID]]` (dependencia que abre una transacción corta de solo lectura y responde 404 `NO_ENCONTRADO` si la sucursal no existe, está eliminada o, para el Encargado, no está en `contexto.sucursal_ids`).
  - `sucursales/comprobaciones.py`: `ComprobacionDeDatos = Callable[[AsyncSession, UUID], Awaitable[bool]]`; `ComprobacionDePendientes = Callable[[AsyncSession, UUID], Awaitable[Mapping[str, Sequence[str]]]]` (claves `ordenes_compra` y `traslados`); `COMPROBACIONES_DE_DATOS: dict[str, ComprobacionDeDatos]` y `COMPROBACIONES_DE_PENDIENTES: dict[str, ComprobacionDePendientes]` (vacíos en B1); `registrar_comprobacion_de_datos(tabla: str, comprobar: ComprobacionDeDatos, *, reemplazar: bool = False) -> None` y `registrar_comprobacion_de_pendientes(nombre: str, comprobar: ComprobacionDePendientes, *, reemplazar: bool = False) -> None` (`ValueError` si ya existe y `reemplazar` es falso, o si `tabla` no está en `TABLAS_CON_DATOS_DE_SUCURSAL`); `TABLAS_CON_DATOS_DE_SUCURSAL: Mapping[str, str]` = `carga_archivo`, `foto_stock`, `venta`, `comprometido` → `"B3"`, `traslado` → `"B5"`, `orden_compra`, `recepcion` → `"B6"` (el bloque que registra la comprobación junto con su tabla).
  - `sucursales/servicio.py`: `bloquear_empresa(sesion: AsyncSession) -> None`; `comprobar_unicidad(sesion, *, codigo: str | None, nombre: str | None, excepto_id: UUID | None) -> None` (409 `CONFLICTO_UNICIDAD`); `comprobar_que_queda_una_activa(sesion, sucursal_id) -> None` (409 `SUCURSAL_UNICA`); `comprobar_encargados(sesion, sucursal_id) -> None` (422 `ENCARGADO_SIN_SUCURSAL`); `comprobar_pendientes(sesion, sucursal_id) -> None` (409 `SUCURSAL_CON_PENDIENTES`); `comprobar_sin_datos(sesion, sucursal_id) -> None` (409 `SUCURSAL_CON_DATOS`); `CAMPOS_AUDITADOS_DE_SUCURSAL = ("codigo", "nombre", "rol", "vende_al_publico", "activa", "region_codigo")`.
  - Rutas bajo `/api/v1`:
    - `GET /empresa` (A, C, S-L) → 200 `EmpresaSalida` con `ETag`.
    - `PATCH /empresa` (A, S-E; Rev) → 200 `EmpresaSalida` con el `ETag` nuevo; 422 `RUT_INVALIDO`.
    - `GET /sucursales` (A, C, E, S-L) → 200 `RespuestaSucursales`; filtro `activa`, orden `codigo` (por defecto), `nombre` y `creado_en`, y búsqueda `q` sobre código y nombre.
    - `POST /sucursales` (A, S-E; Idem) → 201 `SucursalSalida` con `Location: /api/v1/sucursales/{id}` y `ETag`.
    - `GET /sucursales/{id}` (A, C, E, S-L) → 200 `SucursalSalida` con `ETag`.
    - `PATCH /sucursales/{id}` (A, S-E; Rev) → 200 `SucursalSalida`.
    - `POST /sucursales/{id}/eliminar` (A, S-E; Idem, Rev) → 200 `SucursalEliminada`.
  - Mensajes (se pasan al lanzar el error): `CONFLICTO_UNICIDAD`: "Ya hay una sucursal con ese código." o "Ya hay una sucursal con ese nombre."; `CONFIRMACION_REQUERIDA`: "Desde ahora tus archivos tienen que usar el código nuevo para esta sucursal. Lo que ya cargaste se mantiene."; `SUCURSAL_UNICA`: "Tu empresa necesita al menos una sucursal activa."; `ENCARGADO_SIN_SUCURSAL`: "Antes asigna otra sucursal a: {nombres}." (nombres en orden alfabético, separados por coma; el correo si el nombre es nulo); `SUCURSAL_CON_PENDIENTES`: "Esta sucursal tiene documentos pendientes: {lista}. Recíbelos o ciérralos antes de desactivar la sucursal." con `detalle = {ordenes_compra, traslados}` sin las listas vacías; `SUCURSAL_CON_DATOS`: "Esta sucursal tiene datos: puedes desactivarla.".
  - Ayudantes en `apps/api/pruebas/utiles_empresa.py` (Step 1): `NOMBRE_A`, `NOMBRE_B`, `con_revision`, `nueva_empresa`, `empresa_con_limite_de_tres`, `ver_empresa`, `actualizar_empresa`, `listar`, `crear`, `nueva_sucursal`, `revision_de`, `cambiar`, `eliminar`, `auditoria_de`, `error_de` y `campos_de`. Las Tareas 12 y 13 pueden reutilizarlos.

- [ ] **Step 0: Comprobar lo que esta tarea consume**

Las Tareas 2 a 10 ya están unidas. Primero, una prueba de privilegios (con la fixture `conexion_migrada`) y un chequeo de nombres.

`apps/api/pruebas/bd/test_grants_empresa_sucursal.py`:

```python
"""`abasto_api` puede hacer lo que escriben las rutas de empresa y sucursales, y nada más sobre `sucursal` (decisión T11-11)."""

import pytest

COLUMNAS_DE_EMPRESA = ("razon_social", "nombre_fantasia", "rut", "rubro", "sistema_ventas", "sistema_ventas_detalle")
COLUMNAS_DE_SUCURSAL = ("codigo", "nombre", "region_codigo", "vende_al_publico", "activa", "eliminado_en")


@pytest.mark.bd
def test_abasto_api_tiene_lo_que_escriben_las_rutas_de_empresa_y_sucursales(conexion_migrada) -> None:
    def puede(consulta: str, *args: str) -> bool:
        return bool(conexion_migrada.execute(consulta, args).fetchone()[0])

    for columna in COLUMNAS_DE_EMPRESA:
        assert puede("SELECT has_column_privilege('abasto_api', 'abasto.empresa', %s, 'UPDATE')", columna), columna
    for columna in COLUMNAS_DE_SUCURSAL:
        assert puede("SELECT has_column_privilege('abasto_api', 'abasto.sucursal', %s, 'UPDATE')", columna), columna
    assert puede("SELECT has_table_privilege('abasto_api', 'abasto.sucursal', 'SELECT')")
    assert puede("SELECT has_table_privilege('abasto_api', 'abasto.sucursal', 'INSERT')")
    assert not puede("SELECT has_table_privilege('abasto_api', 'abasto.sucursal', 'DELETE')")
```

Run: `uv run pytest apps/api/pruebas/bd/test_grants_empresa_sucursal.py -v && uv run python -c "import abasto_api.planes, abasto_api.idempotencia, abasto_api.revision_fila, abasto_api.auditoria.registro, abasto_api.permisos as p; print([a for a in dir(p.Accion) if a.startswith(('EMPRESA_', 'SUCURSALES_'))])"`
Expected: `1 passed` y la lista `['EMPRESA_EDITAR', 'EMPRESA_VER', 'SUCURSALES_GESTIONAR', 'SUCURSALES_VER']` (en cualquier orden). Si la prueba falla, se agrega una revisión `grants_empresa_sucursal` (`down_revision` = la cabeza que da `uv run alembic -c apps/api/alembic.ini heads` justo antes de unir; si cambió al rebasar, se vuelve a apuntar `down_revision` (D43)) con los `GRANT` que falten (`GRANT SELECT, INSERT ON abasto.sucursal TO abasto_api`; `GRANT UPDATE (<columnas>) ON abasto.sucursal TO abasto_api`; `GRANT UPDATE (razon_social, nombre_fantasia, rut, rubro, sistema_ventas, sistema_ventas_detalle) ON abasto.empresa TO abasto_api`), sus filas en `infra/sql/matriz_grants.csv` y su bajada, y se anota en la decisión T11-11.

- [ ] **Step 1: Escribir las pruebas que fallan**

`apps/api/pruebas/utiles_empresa.py`:

```python
"""Ayudantes de las pruebas HTTP de empresa y sucursales (Tarea 11) sobre la fixture `cuentas` de la Tarea 10."""

from typing import Any
from uuid import UUID

from httpx import Response

NOMBRE_A = "Ferretería Prueba Uno SpA"
NOMBRE_B = "Ferretería Prueba Dos SpA"


def con_revision(cabeceras: dict[str, str], revision: int) -> dict[str, str]:
    return {**cabeceras, "If-Match": f'"{revision}"'}


def nueva_empresa(cuentas: Any, nombre: str = NOMBRE_A, correo: str = "ana@abasto.test") -> tuple[Any, UUID]:
    persona = cuentas.persona(correo, "Ana Prueba")
    return persona, cuentas.empresa(persona, nombre)


def empresa_con_limite_de_tres(cuentas: Any) -> tuple[Any, UUID]:
    """Una empresa en Gratis con `limites_propios = {"limite_sucursales": 3}` (D28)."""
    persona, empresa_id = nueva_empresa(cuentas)
    cuentas.ejecutar(
        "UPDATE abasto.plan_asignado SET limites_propios = jsonb_build_object('limite_sucursales', 3) "
        "WHERE empresa_id = %(e)s AND hasta IS NULL",
        e=empresa_id,
    )
    return persona, empresa_id


def ver_empresa(cuentas: Any, persona: Any, empresa_id: UUID) -> Response:
    return cuentas.cliente.get("/api/v1/empresa", headers=cuentas.cabeceras(persona, empresa_id, con_clave=False))


def actualizar_empresa(cuentas: Any, persona: Any, empresa_id: UUID, revision: int, cuerpo: dict[str, Any]) -> Response:
    cabeceras = con_revision(cuentas.cabeceras(persona, empresa_id, con_clave=False), revision)
    return cuentas.cliente.patch("/api/v1/empresa", json=cuerpo, headers=cabeceras)


def listar(cuentas: Any, persona: Any, empresa_id: UUID, **consulta: str) -> Response:
    return cuentas.cliente.get("/api/v1/sucursales", params=consulta, headers=cuentas.cabeceras(persona, empresa_id, con_clave=False))


def crear(cuentas: Any, persona: Any, empresa_id: UUID, **cuerpo: Any) -> Response:
    return cuentas.cliente.post("/api/v1/sucursales", json=cuerpo, headers=cuentas.cabeceras(persona, empresa_id))


def nueva_sucursal(cuentas: Any, persona: Any, empresa_id: UUID, codigo: str, nombre: str, **cuerpo: Any) -> UUID:
    respuesta = crear(cuentas, persona, empresa_id, codigo=codigo, nombre=nombre, **cuerpo)
    assert respuesta.status_code == 201, respuesta.text
    return UUID(respuesta.json()["id"])


def revision_de(cuentas: Any, sucursal_id: UUID | str) -> int:
    return int(cuentas.valor("SELECT revision FROM abasto.sucursal WHERE id = %(s)s", s=UUID(str(sucursal_id))))


def cambiar(
    cuentas: Any, persona: Any, empresa_id: UUID, sucursal_id: UUID | str, cuerpo: dict[str, Any], *, revision: int | None = None
) -> Response:
    pedida = revision_de(cuentas, sucursal_id) if revision is None else revision
    cabeceras = con_revision(cuentas.cabeceras(persona, empresa_id, con_clave=False), pedida)
    return cuentas.cliente.patch(f"/api/v1/sucursales/{sucursal_id}", json=cuerpo, headers=cabeceras)


def eliminar(cuentas: Any, persona: Any, empresa_id: UUID, sucursal_id: UUID | str, *, revision: int | None = None) -> Response:
    pedida = revision_de(cuentas, sucursal_id) if revision is None else revision
    cabeceras = con_revision(cuentas.cabeceras(persona, empresa_id), pedida)
    return cuentas.cliente.post(f"/api/v1/sucursales/{sucursal_id}/eliminar", headers=cabeceras)


def auditoria_de(cuentas: Any, empresa_id: UUID, accion: str) -> list[Any]:
    return [fila for fila in cuentas.auditoria(empresa_id) if fila.accion == accion]


def error_de(respuesta: Response) -> dict[str, Any]:
    return respuesta.json()["error"]


def campos_de(respuesta: Response) -> list[tuple[str, str]]:
    return [(campo["campo"], campo["codigo"]) for campo in error_de(respuesta)["campos"]]
```

`apps/api/pruebas/unitarias/test_rut.py`:

```python
"""RUT chileno: módulo 11 y forma normalizada (01 RF-PLAT-011.CA2 y CA3)."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from abasto_api.rut import RutInvalido, digito_verificador, normalizar_rut, rut_valido


@pytest.mark.criterio("RF-PLAT-011.CA2")
@pytest.mark.parametrize(
    ("cuerpo", "esperado"),
    [
        ("76123456", "0"), ("76123451", "K"), ("12345678", "5"), ("12345670", "K"),
        ("1000000", "9"), ("11111111", "1"), ("99999999", "9"), ("77654321", "7"),
    ],
)
def test_digito_verificador_por_modulo_11(cuerpo: str, esperado: str) -> None:
    assert digito_verificador(cuerpo) == esperado


@pytest.mark.criterio("RF-PLAT-011.CA2")
@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("76.123.451-k", "76123451-K"), ("76123451K", "76123451-K"), ("76123451-K", "76123451-K"),
        (" 12.345.678-5 ", "12345678-5"), ("1.000.000-9", "1000000-9"), ("12345670-k", "12345670-K"),
        ("76.123.456-0", "76123456-0"),
    ],
)
def test_normaliza_con_o_sin_puntos_y_guion(texto: str, esperado: str) -> None:
    assert normalizar_rut(texto) == esperado
    assert rut_valido(texto) is True


@pytest.mark.criterio("RF-PLAT-011.CA3")
@pytest.mark.parametrize(
    "texto",
    ["76123456-K", "76.123.456-1", "12345678-9", "", "abc", "123456-5", "123456789-0", "76-123-451-K", "76123451--K"],
)
def test_rechaza_digito_incorrecto_y_formas_raras(texto: str) -> None:
    assert rut_valido(texto) is False
    with pytest.raises(RutInvalido):
        normalizar_rut(texto)


@pytest.mark.criterio("RF-PLAT-011.CA2", "RF-PLAT-011.CA3")
@given(cuerpo=st.integers(min_value=1_000_000, max_value=99_999_999))
def test_el_digito_calculado_siempre_valida_y_cualquier_otro_no(cuerpo: int) -> None:
    dv = digito_verificador(str(cuerpo))
    con_puntos = f"{cuerpo:,}".replace(",", ".")
    assert normalizar_rut(f"{con_puntos}-{dv.lower()}") == f"{cuerpo}-{dv}"
    otro = next(d for d in "0123456789K" if d != dv)
    assert rut_valido(f"{cuerpo}-{otro}") is False
```

`apps/api/pruebas/unitarias/test_regiones.py`:

```python
"""Las 16 regiones de Chile con su código ISO 3166-2:CL (01 RF-PLAT-020.CA2)."""

import re
from typing import get_args

import pytest

from abasto_api.esquemas.sucursales import CodigoRegion
from abasto_api.regiones import REGIONES_DE_CHILE


@pytest.mark.criterio("RF-PLAT-020.CA2")
def test_son_las_16_regiones_con_su_codigo_iso() -> None:
    assert set(REGIONES_DE_CHILE) == {
        "CL-AP", "CL-TA", "CL-AN", "CL-AT", "CL-CO", "CL-VS", "CL-RM", "CL-LI",
        "CL-ML", "CL-NB", "CL-BI", "CL-AR", "CL-LR", "CL-LL", "CL-AI", "CL-MA",
    }
    assert len(set(REGIONES_DE_CHILE.values())) == 16 and all(REGIONES_DE_CHILE.values())
    assert all(re.fullmatch(r"CL-[A-Z]{2}", codigo) for codigo in REGIONES_DE_CHILE)  # cabe en el CHECK de 07: ^CL-[A-Z]{2,3}$


@pytest.mark.criterio("RF-PLAT-020.CA2")
def test_el_tipo_de_la_entrada_acepta_exactamente_esas_regiones() -> None:
    assert set(get_args(CodigoRegion)) == set(REGIONES_DE_CHILE)
```

`apps/api/pruebas/cuentas/test_empresa.py`:

```python
"""GET y PATCH /api/v1/empresa: datos, RUT, auditoría y permisos (01 RF-PLAT-011)."""

import pytest
from utiles_empresa import NOMBRE_A, NOMBRE_B, actualizar_empresa, auditoria_de, campos_de, error_de, nueva_empresa, ver_empresa

CLAVES_DE_EMPRESA = {
    "id", "nombre_fantasia", "razon_social", "rut", "rubro", "sistema_ventas", "sistema_ventas_detalle",
    "estado", "origen_alta", "moneda", "zona_horaria", "idioma", "creado_en", "revision",
}


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-011.CA1")
def test_administrador_lee_la_empresa(cuentas) -> None:
    ana, a = nueva_empresa(cuentas)
    r = ver_empresa(cuentas, ana, a)
    assert (r.status_code, r.headers["ETag"]) == (200, '"1"')
    datos = r.json()
    assert set(datos) == CLAVES_DE_EMPRESA and datos["id"] == str(a)
    assert {k: datos[k] for k in CLAVES_DE_EMPRESA - {"id", "creado_en"}} == {
        "nombre_fantasia": NOMBRE_A, "razon_social": None, "rut": None, "rubro": None, "sistema_ventas": None,
        "sistema_ventas_detalle": None, "estado": "activa", "origen_alta": "autoservicio",
        "moneda": "CLP", "zona_horaria": "America/Santiago", "idioma": "es-CL", "revision": 1,
    }


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-011.CA1", "RF-PLAT-011.CA2", "RF-PLAT-011.CA4")
def test_actualizar_datos_normaliza_el_rut_y_audita_antes_y_despues(cuentas) -> None:
    ana, a = nueva_empresa(cuentas)
    r = actualizar_empresa(cuentas, ana, a, 1, {
        "razon_social": "Ferretería Prueba Uno SpA", "rut": "76.123.451-k", "rubro": "ferreteria",
        "sistema_ventas": "otro", "sistema_ventas_detalle": "Sistema propio",
    })
    assert (r.status_code, r.headers["ETag"]) == (200, '"2"')
    assert (r.json()["rut"], r.json()["rubro"], r.json()["sistema_ventas_detalle"], r.json()["revision"]) == ("76123451-K", "ferreteria", "Sistema propio", 2)
    assert cuentas.valor("SELECT rut FROM abasto.empresa WHERE id = %(e)s", e=a) == "76123451-K"
    (fila,) = auditoria_de(cuentas, a, "empresa.datos_actualizados")
    assert (fila.entidad, fila.entidad_id, fila.actor_tipo) == ("empresa", a, "usuario")
    assert fila.antes["rut"] is None and fila.despues["rut"] == "76123451-K"
    assert fila.despues["rubro"] == "ferreteria" and "nombre_fantasia" not in fila.despues


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-011.CA3")
@pytest.mark.parametrize("rut", ["76123456-K", "76.123.451-0", "abc"])
def test_rut_invalido(cuentas, rut: str) -> None:
    ana, a = nueva_empresa(cuentas)
    r = actualizar_empresa(cuentas, ana, a, 1, {"rut": rut})
    e = error_de(r)
    assert (r.status_code, e["codigo"], e["detalle"], e["mensaje"]) == (
        422, "RUT_INVALIDO", {"campo": "rut"}, "El RUT no es válido. Revisa el dígito verificador.",
    )
    assert cuentas.valor("SELECT revision FROM abasto.empresa WHERE id = %(e)s", e=a) == 1
    assert auditoria_de(cuentas, a, "empresa.datos_actualizados") == []


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-011.CA1")
@pytest.mark.parametrize(
    ("cuerpo", "campo"),
    [
        ({"rubro": "joyeria"}, "rubro"),
        ({"sistema_ventas": "excel"}, "sistema_ventas"),
        ({"nombre_fantasia": "A"}, "nombre_fantasia"),
        ({"razon_social": "R" * 121}, "razon_social"),
        ({"sistema_ventas": "otro", "sistema_ventas_detalle": "D" * 81}, "sistema_ventas_detalle"),
    ],
)
def test_enums_y_largos(cuentas, cuerpo: dict, campo: str) -> None:
    ana, a = nueva_empresa(cuentas)
    r = actualizar_empresa(cuentas, ana, a, 1, cuerpo)
    assert (r.status_code, error_de(r)["codigo"]) == (422, "VALIDACION")
    assert [c for c, _ in campos_de(r)] == [campo]
    if campo in ("rubro", "sistema_ventas"):
        assert campos_de(r) == [(campo, "VALOR_NO_PERMITIDO")]
    assert cuentas.valor("SELECT revision FROM abasto.empresa WHERE id = %(e)s", e=a) == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-011.CA1")
def test_el_detalle_del_sistema_de_ventas_solo_va_con_otro(cuentas) -> None:
    ana, a = nueva_empresa(cuentas)
    r = actualizar_empresa(cuentas, ana, a, 1, {"sistema_ventas": "bsale", "sistema_ventas_detalle": "Algo"})
    assert (r.status_code, campos_de(r)) == (422, [("sistema_ventas_detalle", "VALOR_NO_PERMITIDO")])
    r = actualizar_empresa(cuentas, ana, a, 1, {"sistema_ventas": "otro", "sistema_ventas_detalle": "Sistema propio"})
    assert (r.status_code, r.json()["revision"]) == (200, 2)
    r = actualizar_empresa(cuentas, ana, a, 2, {"sistema_ventas": "bsale"})
    assert (r.status_code, r.json()["sistema_ventas"], r.json()["sistema_ventas_detalle"], r.json()["revision"]) == (200, "bsale", None, 3)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-011.CA6")
def test_moneda_zona_horaria_e_idioma_son_fijos(cuentas) -> None:
    ana, a = nueva_empresa(cuentas)
    datos = ver_empresa(cuentas, ana, a).json()
    assert (datos["moneda"], datos["zona_horaria"], datos["idioma"]) == ("CLP", "America/Santiago", "es-CL")
    for campo, valor in (("moneda", "USD"), ("zona_horaria", "UTC"), ("idioma", "en-US")):
        r = actualizar_empresa(cuentas, ana, a, 1, {campo: valor})
        assert (r.status_code, campos_de(r)) == (422, [(campo, "CAMPO_NO_PERMITIDO")])


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-011.CA5")
def test_el_comprador_lee_y_no_edita(cuentas) -> None:
    ana, a = nueva_empresa(cuentas)
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    cuentas.miembro(a, carla, "comprador")
    assert ver_empresa(cuentas, carla, a).status_code == 200
    r = actualizar_empresa(cuentas, carla, a, 1, {"rubro": "ferreteria"})
    assert (r.status_code, error_de(r)["codigo"]) == (403, "SIN_PERMISO")
    assert cuentas.valor("SELECT rubro FROM abasto.empresa WHERE id = %(e)s", e=a) is None


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-011.CA5")
def test_el_encargado_no_ve_ni_edita(cuentas) -> None:
    ana, a = nueva_empresa(cuentas)
    assert ver_empresa(cuentas, ana, a).status_code == 200
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos")
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, "encargado_sucursal", [s2])
    for r in (ver_empresa(cuentas, beto, a), actualizar_empresa(cuentas, beto, a, 1, {"rubro": "ferreteria"})):
        assert (r.status_code, error_de(r)["codigo"]) == (403, "SIN_PERMISO")
    assert cuentas.valor("SELECT rubro FROM abasto.empresa WHERE id = %(e)s", e=a) is None


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-011.CA7")
def test_dos_empresas_pueden_tener_el_mismo_rut(cuentas) -> None:
    ana, a = nueva_empresa(cuentas)
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    b = cuentas.empresa(carla, NOMBRE_B)
    for persona, empresa_id in ((ana, a), (carla, b)):
        assert actualizar_empresa(cuentas, persona, empresa_id, 1, {"rut": "76123451-K"}).status_code == 200
    assert cuentas.valor("SELECT count(*) FROM abasto.empresa WHERE rut = '76123451-K'") == 2
    assert cuentas.valor("SELECT nombre_fantasia FROM abasto.empresa WHERE id = %(e)s", e=a) == NOMBRE_A


@pytest.mark.bd
def test_if_match_es_obligatorio_y_se_compara_con_la_revision(cuentas) -> None:
    ana, a = nueva_empresa(cuentas)
    r = cuentas.cliente.patch("/api/v1/empresa", json={"rubro": "otro"}, headers=cuentas.cabeceras(ana, a, con_clave=False))
    assert (r.status_code, error_de(r)["codigo"]) == (428, "REVISION_REQUERIDA")
    assert actualizar_empresa(cuentas, ana, a, 1, {"rubro": "otro"}).status_code == 200
    r = actualizar_empresa(cuentas, ana, a, 1, {"rubro": "ferreteria"})
    assert (r.status_code, error_de(r)["codigo"], error_de(r)["detalle"]) == (412, "REVISION_DESACTUALIZADA", {"revision_actual": 2})
    assert cuentas.valor("SELECT rubro FROM abasto.empresa WHERE id = %(e)s", e=a) == "otro"


@pytest.mark.bd
def test_guardar_sin_cambios_no_escribe_ni_audita(cuentas) -> None:
    ana, a = nueva_empresa(cuentas)
    r = actualizar_empresa(cuentas, ana, a, 1, {"nombre_fantasia": NOMBRE_A})
    assert (r.status_code, r.json()["revision"]) == (200, 1)
    assert auditoria_de(cuentas, a, "empresa.datos_actualizados") == []
```

`apps/api/pruebas/cuentas/test_sucursales.py`:

```python
"""GET, POST y PATCH /api/v1/sucursales: lista, alta, validación, unicidad, límite y alcance (01 RF-PLAT-020)."""

import threading
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from utiles_empresa import (
    NOMBRE_B, auditoria_de, cambiar, campos_de, crear, empresa_con_limite_de_tres, eliminar, error_de, listar, nueva_sucursal,
)


def contar(cuentas, empresa_id, donde: str = "TRUE") -> int:
    return cuentas.valor(f"SELECT count(*) FROM abasto.sucursal WHERE empresa_id = %(e)s AND eliminado_en IS NULL AND {donde}", e=empresa_id)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-020.CA1", "RF-PLAT-020.CA5")
def test_la_lista_trae_las_sucursales_con_uso_y_limite(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    principal = cuentas.sucursal_principal(a)
    r = listar(cuentas, ana, a)
    assert r.status_code == 200
    (fila,) = r.json()["datos"]
    assert set(fila) == {"id", "codigo", "nombre", "rol", "vende_al_publico", "activa", "region_codigo", "creado_en", "revision"}
    assert {k: v for k, v in fila.items() if k != "creado_en"} == {
        "id": str(principal), "codigo": "principal", "nombre": "Sucursal principal", "rol": "sucursal",
        "vende_al_publico": True, "activa": True, "region_codigo": None, "revision": 1,
    }
    assert (r.json()["uso_sucursales"], r.json()["limite_sucursales"]) == (1, 3)
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    b = cuentas.empresa(carla, NOMBRE_B)
    en_gratis = listar(cuentas, carla, b).json()
    assert (en_gratis["uso_sucursales"], en_gratis["limite_sucursales"]) == (1, 1)  # el botón "Agregar sucursal" va deshabilitado


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-020.CA2")
def test_crear_sucursal(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    r = crear(cuentas, ana, a, codigo="S2", nombre="Sucursal Dos", region_codigo="CL-RM", vende_al_publico=False)
    assert r.status_code == 201 and r.headers["ETag"] == '"1"'
    nueva = r.json()
    assert r.headers["Location"] == f"/api/v1/sucursales/{nueva['id']}"
    assert {k: nueva[k] for k in ("codigo", "nombre", "rol", "vende_al_publico", "activa", "region_codigo", "revision")} == {
        "codigo": "S2", "nombre": "Sucursal Dos", "rol": "sucursal", "vende_al_publico": False, "activa": True,
        "region_codigo": "CL-RM", "revision": 1,
    }
    assert cuentas.fila("SELECT codigo, rol, activa, empresa_id FROM abasto.sucursal WHERE id = %(s)s", s=nueva["id"]) == ("S2", "sucursal", True, a)
    (fila,) = auditoria_de(cuentas, a, "sucursal.creada")
    assert (fila.entidad, str(fila.entidad_id), fila.antes, fila.actor_tipo) == ("sucursal", nueva["id"], None, "usuario")
    assert fila.despues["codigo"] == "S2" and fila.despues["region_codigo"] == "CL-RM"
    assert listar(cuentas, ana, a).json()["uso_sucursales"] == 2


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-020.CA2")
def test_crear_con_los_valores_por_defecto(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    r = crear(cuentas, ana, a, codigo="s-3_x", nombre="Sucursal Tres")
    assert (r.status_code, r.json()["vende_al_publico"], r.json()["region_codigo"], r.json()["activa"], r.json()["rol"]) == (201, True, None, True, "sucursal")


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-020.CA2")
@pytest.mark.parametrize(
    ("cuerpo", "campo", "codigo"),
    [
        ({"codigo": "", "nombre": "Sucursal Dos"}, "codigo", "FORMATO_INVALIDO"),
        ({"codigo": "A" * 21, "nombre": "Sucursal Dos"}, "codigo", "FORMATO_INVALIDO"),
        ({"codigo": "con espacio", "nombre": "Sucursal Dos"}, "codigo", "FORMATO_INVALIDO"),
        ({"codigo": "ñandú", "nombre": "Sucursal Dos"}, "codigo", "FORMATO_INVALIDO"),
        ({"codigo": "a/b", "nombre": "Sucursal Dos"}, "codigo", "FORMATO_INVALIDO"),
        ({"nombre": "Sucursal Dos"}, "codigo", "REQUERIDO"),
        ({"codigo": "S2", "nombre": "A"}, "nombre", "FORMATO_INVALIDO"),
        ({"codigo": "S2", "nombre": "Sucursal Dos", "region_codigo": "CL-XX"}, "region_codigo", "VALOR_NO_PERMITIDO"),
        ({"codigo": "S2", "nombre": "Sucursal Dos", "region_codigo": "RM"}, "region_codigo", "VALOR_NO_PERMITIDO"),
    ],
)
def test_crear_valida_codigo_nombre_y_region(cuentas, cuerpo: dict, campo: str, codigo: str) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    r = crear(cuentas, ana, a, **cuerpo)
    assert (r.status_code, error_de(r)["codigo"], campos_de(r)) == (422, "VALIDACION", [(campo, codigo)])
    assert contar(cuentas, a) == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-020.CA3")
def test_codigo_y_nombre_repetidos_sin_distinguir_mayusculas(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    n1 = nueva_sucursal(cuentas, ana, a, "N1", "Sucursal Norte")
    r = crear(cuentas, ana, a, codigo="n1", nombre="Otra Sucursal")
    e = error_de(r)
    assert (r.status_code, e["codigo"], e["detalle"], e["mensaje"]) == (409, "CONFLICTO_UNICIDAD", {"restriccion": "sucursal_codigo"}, "Ya hay una sucursal con ese código.")
    r = crear(cuentas, ana, a, codigo="N2", nombre="SUCURSAL norte")
    e = error_de(r)
    assert (r.status_code, e["codigo"], e["detalle"], e["mensaje"]) == (409, "CONFLICTO_UNICIDAD", {"restriccion": "sucursal_nombre"}, "Ya hay una sucursal con ese nombre.")
    nueva_sucursal(cuentas, ana, a, "N3", "Ñandú Centro")  # con ella la empresa llega a 3 de 3
    r = crear(cuentas, ana, a, codigo="N4", nombre="ñANDÚ centro")
    assert (r.status_code, error_de(r)["codigo"], error_de(r)["detalle"]) == (409, "CONFLICTO_UNICIDAD", {"restriccion": "sucursal_nombre"})  # antes que el límite
    assert cambiar(cuentas, ana, a, n1, {"activa": False}).status_code == 200
    r = crear(cuentas, ana, a, codigo="n1", nombre="Sucursal Nueva")  # una inactiva sigue ocupando su código
    assert (r.status_code, error_de(r)["detalle"]) == (409, {"restriccion": "sucursal_codigo"})
    assert contar(cuentas, a) == 3


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-020.CA2")
def test_gratis_no_permite_otra_sucursal(cuentas) -> None:
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    b = cuentas.empresa(carla, NOMBRE_B)
    r = crear(cuentas, carla, b, codigo="S2", nombre="Sucursal Dos")
    assert (r.status_code, error_de(r)["codigo"], error_de(r)["detalle"]) == (
        409, "LIMITE_PLAN_EXCEDIDO", {"clave": "limite_sucursales", "limite": 1, "uso": 1},
    )
    assert contar(cuentas, b) == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-020.CA2")
def test_con_limite_de_tres_la_cuarta_choca(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    for codigo in ("S2", "S3"):
        nueva_sucursal(cuentas, ana, a, codigo, f"Sucursal {codigo}")
    r = crear(cuentas, ana, a, codigo="S4", nombre="Sucursal S4")
    assert (r.status_code, error_de(r)["detalle"]) == (409, {"clave": "limite_sucursales", "limite": 3, "uso": 3})
    assert contar(cuentas, a) == 3


@pytest.mark.bd
def test_crear_exige_idempotency_key_y_la_repetida_no_duplica(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    cuerpo = {"codigo": "S2", "nombre": "Sucursal Dos"}
    sin_clave = cuentas.cliente.post("/api/v1/sucursales", json=cuerpo, headers=cuentas.cabeceras(ana, a, con_clave=False))
    assert (sin_clave.status_code, error_de(sin_clave)["codigo"]) == (428, "IDEMPOTENCIA_REQUERIDA")
    cabeceras = cuentas.cabeceras(ana, a)
    primera = cuentas.cliente.post("/api/v1/sucursales", json=cuerpo, headers=cabeceras)
    segunda = cuentas.cliente.post("/api/v1/sucursales", json=cuerpo, headers=cabeceras)
    assert (primera.status_code, segunda.status_code, segunda.headers["Idempotency-Replayed"]) == (201, 201, "true")
    assert segunda.json() == primera.json() and contar(cuentas, a) == 2


@pytest.mark.bd
def test_el_encargado_ve_solo_sus_sucursales(cuentas) -> None:
    """Alcance por sucursal del Encargado (01 §3.5); RF-PLAT-042.CA3 lo cierra la Tarea 8."""
    ana, a = empresa_con_limite_de_tres(cuentas)
    principal = cuentas.sucursal_principal(a)
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos")
    s3 = cuentas.sucursal(a, "s3", "Sucursal Tres")
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, "encargado_sucursal", [s2])
    r = listar(cuentas, beto, a)
    assert [f["id"] for f in r.json()["datos"]] == [str(s2)]
    assert (r.json()["uso_sucursales"], r.json()["limite_sucursales"]) == (None, None)
    propia = cuentas.cliente.get(f"/api/v1/sucursales/{s2}", headers=cuentas.cabeceras(beto, a, con_clave=False))
    assert (propia.status_code, propia.headers["ETag"]) == (200, '"1"')
    for ajena in (principal, s3):
        r = cuentas.cliente.get(f"/api/v1/sucursales/{ajena}", headers=cuentas.cabeceras(beto, a, con_clave=False))
        assert (r.status_code, error_de(r)["codigo"]) == (404, "NO_ENCONTRADO")
    r = crear(cuentas, beto, a, codigo="S9", nombre="Sucursal Nueve")
    assert (r.status_code, error_de(r)["codigo"]) == (403, "SIN_PERMISO")


@pytest.mark.bd
def test_el_comprador_ve_y_no_administra(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    principal = cuentas.sucursal_principal(a)
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    cuentas.miembro(a, carla, "comprador")
    r = listar(cuentas, carla, a)
    assert (r.status_code, len(r.json()["datos"]), r.json()["uso_sucursales"], r.json()["limite_sucursales"]) == (200, 1, 1, 3)
    respuestas = (
        crear(cuentas, carla, a, codigo="S2", nombre="Sucursal Dos"),
        cambiar(cuentas, carla, a, principal, {"nombre": "Otro Nombre"}),
        eliminar(cuentas, carla, a, principal),
    )
    for r in respuestas:
        assert (r.status_code, error_de(r)["codigo"]) == (403, "SIN_PERMISO")
    assert cuentas.valor("SELECT nombre FROM abasto.sucursal WHERE id = %(s)s", s=principal) == "Sucursal principal"
    assert contar(cuentas, a) == 1


@pytest.mark.bd
def test_una_sucursal_ajena_o_inexistente_da_404_sin_cambios(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    b = cuentas.empresa(carla, NOMBRE_B)
    de_b = cuentas.sucursal_principal(b)
    propia = cuentas.cliente.get(f"/api/v1/sucursales/{cuentas.sucursal_principal(a)}", headers=cuentas.cabeceras(ana, a, con_clave=False))
    assert propia.status_code == 200
    for ajena in (de_b, uuid4()):
        r = cuentas.cliente.get(f"/api/v1/sucursales/{ajena}", headers=cuentas.cabeceras(ana, a, con_clave=False))
        assert (r.status_code, error_de(r)["codigo"]) == (404, "NO_ENCONTRADO")
        assert cambiar(cuentas, ana, a, ajena, {"nombre": "Cambiada"}, revision=1).status_code == 404
        assert eliminar(cuentas, ana, a, ajena, revision=1).status_code == 404
    assert cuentas.fila("SELECT nombre, eliminado_en FROM abasto.sucursal WHERE id = %(s)s", s=de_b) == ("Sucursal principal", None)


@pytest.mark.bd
def test_filtro_activa_orden_y_busqueda(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    principal = cuentas.sucursal_principal(a)
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos")
    cuentas.ejecutar("UPDATE abasto.sucursal SET activa = false WHERE id = %(s)s", s=s2)
    assert [f["id"] for f in listar(cuentas, ana, a, activa="true").json()["datos"]] == [str(principal)]
    assert [f["id"] for f in listar(cuentas, ana, a, activa="false").json()["datos"]] == [str(s2)]
    assert [f["codigo"] for f in listar(cuentas, ana, a, q="DOS").json()["datos"]] == ["s2"]
    assert [f["codigo"] for f in listar(cuentas, ana, a).json()["datos"]] == ["principal", "s2"]
    assert [f["codigo"] for f in listar(cuentas, ana, a, orden="-codigo").json()["datos"]] == ["s2", "principal"]
    r = listar(cuentas, ana, a, rol="sucursal")
    assert (r.status_code, campos_de(r)) == (422, [("rol", "CAMPO_NO_PERMITIDO")])  # el filtro por rol llega con RF-PLAT-021 (T11-2)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-020.CA6")
def test_actualizar_nombre_region_y_venta_audita_antes_y_despues(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos", region_codigo="CL-RM", vende_al_publico=False)
    r = cambiar(cuentas, ana, a, s2, {"nombre": "Sucursal Dos Norte", "region_codigo": "CL-VS", "vende_al_publico": True})
    assert (r.status_code, r.headers["ETag"]) == (200, '"2"')
    assert (r.json()["nombre"], r.json()["region_codigo"], r.json()["vende_al_publico"], r.json()["revision"]) == ("Sucursal Dos Norte", "CL-VS", True, 2)
    (fila,) = auditoria_de(cuentas, a, "sucursal.actualizada")
    assert (fila.antes["nombre"], fila.despues["nombre"]) == ("Sucursal Dos", "Sucursal Dos Norte")
    assert (fila.antes["region_codigo"], fila.despues["region_codigo"]) == ("CL-RM", "CL-VS")
    assert (fila.antes["vende_al_publico"], fila.despues["vende_al_publico"]) == (False, True)
    assert "codigo" not in fila.despues
    r = cambiar(cuentas, ana, a, s2, {"region_codigo": None})
    assert (r.status_code, r.json()["region_codigo"], r.json()["revision"]) == (200, None, 3)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-020.CA4")
def test_cambiar_el_codigo_pide_confirmacion(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    r = cambiar(cuentas, ana, a, s2, {"codigo": "S9"})
    e = error_de(r)
    assert (r.status_code, e["codigo"], e["detalle"], e["mensaje"]) == (
        409, "CONFIRMACION_REQUERIDA",
        {"confirmacion": "cambio_codigo", "codigo_actual": "S2", "codigo_nuevo": "S9"},
        "Desde ahora tus archivos tienen que usar el código nuevo para esta sucursal. Lo que ya cargaste se mantiene.",
    )
    assert cuentas.valor("SELECT codigo FROM abasto.sucursal WHERE id = %(s)s", s=s2) == "S2"
    r = cambiar(cuentas, ana, a, s2, {"codigo": "S9", "confirmar_cambio_codigo": True})
    assert (r.status_code, r.json()["codigo"], r.json()["revision"]) == (200, "S9", 2)
    (fila,) = auditoria_de(cuentas, a, "sucursal.actualizada")
    assert (fila.antes["codigo"], fila.despues["codigo"]) == ("S2", "S9") and "confirmar_cambio_codigo" not in fila.despues


@pytest.mark.bd
@pytest.mark.parametrize("extra", [{"rol": "bodega_central"}, {"prioridad_reparto": 1}, {"direccion": "Calle 1"}])
def test_los_campos_de_otros_bloques_no_se_aceptan_todavia(cuentas, extra: dict) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    campo = next(iter(extra))
    r = crear(cuentas, ana, a, codigo="S3", nombre="Sucursal Tres", **extra)
    assert (r.status_code, campos_de(r)) == (422, [(campo, "CAMPO_NO_PERMITIDO")])
    r = cambiar(cuentas, ana, a, s2, extra)
    assert (r.status_code, campos_de(r)) == (422, [(campo, "CAMPO_NO_PERMITIDO")])
    assert contar(cuentas, a) == 2


@pytest.mark.bd
def test_dos_altas_a_la_vez_en_el_limite(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")  # 2 de 3: cabe una
    barrera = threading.Barrier(2)
    cabeceras = {codigo: cuentas.cabeceras(ana, a) for codigo in ("S3", "S4")}

    def alta(codigo: str) -> tuple[int, str | None]:
        barrera.wait()
        r = cuentas.cliente.post("/api/v1/sucursales", json={"codigo": codigo, "nombre": f"Sucursal {codigo}"}, headers=cabeceras[codigo])
        return r.status_code, r.json().get("error", {}).get("codigo")

    with ThreadPoolExecutor(2) as pool:
        resultados = sorted(pool.map(alta, ["S3", "S4"]))
    assert resultados == [(201, None), (409, "LIMITE_PLAN_EXCEDIDO")]
    assert contar(cuentas, a, "activa") == 3


@pytest.mark.bd
def test_dos_altas_con_el_mismo_nombre_a_la_vez(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    barrera = threading.Barrier(2)
    pedidos = {"S2": ("S2", "Sucursal Norte", cuentas.cabeceras(ana, a)), "S3": ("S3", "SUCURSAL NORTE", cuentas.cabeceras(ana, a))}

    def alta(clave: str) -> tuple[int, str | None]:
        codigo, nombre, cabeceras = pedidos[clave]
        barrera.wait()
        r = cuentas.cliente.post("/api/v1/sucursales", json={"codigo": codigo, "nombre": nombre}, headers=cabeceras)
        return r.status_code, r.json().get("error", {}).get("codigo")

    with ThreadPoolExecutor(2) as pool:
        resultados = sorted(pool.map(alta, ["S2", "S3"]))
    assert resultados == [(201, None), (409, "CONFLICTO_UNICIDAD")]
    assert contar(cuentas, a, "lower(nombre) = 'sucursal norte'") == 1


@pytest.mark.bd
def test_if_match_obligatorio_y_revision_desactualizada(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    sin = cuentas.cliente.patch(f"/api/v1/sucursales/{s2}", json={"nombre": "Otro Nombre"}, headers=cuentas.cabeceras(ana, a, con_clave=False))
    assert (sin.status_code, error_de(sin)["codigo"]) == (428, "REVISION_REQUERIDA")
    assert cambiar(cuentas, ana, a, s2, {"nombre": "Otro Nombre"}).status_code == 200
    r = cambiar(cuentas, ana, a, s2, {"nombre": "Tercero"}, revision=1)
    assert (r.status_code, error_de(r)["codigo"], error_de(r)["detalle"]) == (412, "REVISION_DESACTUALIZADA", {"revision_actual": 2})
    assert cuentas.valor("SELECT nombre FROM abasto.sucursal WHERE id = %(s)s", s=s2) == "Otro Nombre"
```

`apps/api/pruebas/cuentas/test_sucursales_estado.py`:

```python
"""Desactivar, reactivar y eliminar sucursales (01 RF-PLAT-022)."""

import pytest
from utiles_empresa import (
    auditoria_de, cambiar, con_revision, empresa_con_limite_de_tres, eliminar, error_de, listar, nueva_sucursal, crear,
)

from abasto_api.sucursales.comprobaciones import COMPROBACIONES_DE_DATOS, COMPROBACIONES_DE_PENDIENTES


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-022.CA1")
def test_desactivar_una_sucursal(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    assert listar(cuentas, ana, a).json()["uso_sucursales"] == 2
    r = cambiar(cuentas, ana, a, s2, {"activa": False})
    assert (r.status_code, r.json()["activa"], r.json()["revision"]) == (200, False, 2)
    assert listar(cuentas, ana, a).json()["uso_sucursales"] == 1  # deja de contar para el límite
    (fila,) = auditoria_de(cuentas, a, "sucursal.desactivada")
    assert (fila.antes["activa"], fila.despues["activa"]) == (True, False)
    assert auditoria_de(cuentas, a, "sucursal.actualizada") == []  # solo cambió el estado
    assert cuentas.fila("SELECT codigo, nombre, eliminado_en FROM abasto.sucursal WHERE id = %(s)s", s=s2) == ("S2", "Sucursal Dos", None)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-022.CA2")
def test_no_se_desactiva_la_unica_sucursal_activa(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    principal = cuentas.sucursal_principal(a)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    assert cambiar(cuentas, ana, a, s2, {"activa": False}).status_code == 200  # ahora la principal es la única activa
    r = cambiar(cuentas, ana, a, principal, {"activa": False})
    assert (r.status_code, error_de(r)["codigo"], error_de(r)["mensaje"]) == (409, "SUCURSAL_UNICA", "Tu empresa necesita al menos una sucursal activa.")
    assert cuentas.valor("SELECT activa FROM abasto.sucursal WHERE id = %(s)s", s=principal) is True
    assert len(auditoria_de(cuentas, a, "sucursal.desactivada")) == 1  # solo la de S2


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-022.CA3")
def test_no_se_desactiva_la_ultima_sucursal_de_un_encargado(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    cuentas.miembro(a, beto, "encargado_sucursal", [s2])
    cuentas.miembro(a, carla, "encargado_sucursal", [s2])
    r = cambiar(cuentas, ana, a, s2, {"activa": False})
    assert (r.status_code, error_de(r)["codigo"], error_de(r)["mensaje"]) == (
        422, "ENCARGADO_SIN_SUCURSAL", "Antes asigna otra sucursal a: Beto Prueba, Carla Prueba.",
    )
    assert cuentas.valor("SELECT activa FROM abasto.sucursal WHERE id = %(s)s", s=s2) is True


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-022.CA3")
def test_un_encargado_con_otra_sucursal_activa_o_desactivado_no_bloquea(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    principal = cuentas.sucursal_principal(a)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    cuentas.miembro(a, beto, "encargado_sucursal", [s2, principal])
    cuentas.miembro(a, carla, "encargado_sucursal", [s2], estado="desactivada")
    assert cambiar(cuentas, ana, a, s2, {"activa": False}).status_code == 200


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-022.CA6")
def test_reactivar_una_sucursal(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    assert cambiar(cuentas, ana, a, s2, {"activa": False}).status_code == 200
    r = cambiar(cuentas, ana, a, s2, {"activa": True})
    assert (r.status_code, r.json()["activa"], r.json()["revision"]) == (200, True, 3)
    (fila,) = auditoria_de(cuentas, a, "sucursal.reactivada")
    assert (fila.antes["activa"], fila.despues["activa"]) == (False, True)
    assert listar(cuentas, ana, a).json()["uso_sucursales"] == 2


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-022.CA6")
def test_reactivar_choca_con_el_limite(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    nueva_sucursal(cuentas, ana, a, "S3", "Sucursal Tres")
    assert cambiar(cuentas, ana, a, s2, {"activa": False}).status_code == 200
    nueva_sucursal(cuentas, ana, a, "S4", "Sucursal Cuatro")  # 3 activas de 3
    r = cambiar(cuentas, ana, a, s2, {"activa": True})
    assert (r.status_code, error_de(r)["codigo"], error_de(r)["detalle"]) == (
        409, "LIMITE_PLAN_EXCEDIDO", {"clave": "limite_sucursales", "limite": 3, "uso": 3},
    )
    assert cuentas.valor("SELECT activa FROM abasto.sucursal WHERE id = %(s)s", s=s2) is False
    assert auditoria_de(cuentas, a, "sucursal.reactivada") == []


@pytest.mark.bd
def test_repetir_el_estado_no_escribe_ni_audita(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    r = cambiar(cuentas, ana, a, s2, {"activa": True})  # ya estaba activa
    assert (r.status_code, r.json()["revision"]) == (200, 1)
    assert auditoria_de(cuentas, a, "sucursal.reactivada") == []
    assert cambiar(cuentas, ana, a, s2, {"activa": False}).status_code == 200
    r = cambiar(cuentas, ana, a, s2, {"activa": False})  # ya estaba inactiva
    assert (r.status_code, r.json()["revision"]) == (200, 2)
    assert len(auditoria_de(cuentas, a, "sucursal.desactivada")) == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-022.CA7")
def test_eliminar_una_sucursal_sin_datos(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    principal = cuentas.sucursal_principal(a)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    r = eliminar(cuentas, ana, a, s2)
    assert r.status_code == 200 and set(r.json()) == {"id", "eliminada_en"} and r.json()["id"] == str(s2)
    assert cuentas.valor("SELECT eliminado_en IS NOT NULL FROM abasto.sucursal WHERE id = %(s)s", s=s2) is True
    (fila,) = auditoria_de(cuentas, a, "sucursal.eliminada")
    assert (fila.entidad, fila.entidad_id) == ("sucursal", s2)
    lista = listar(cuentas, ana, a).json()
    assert [f["id"] for f in lista["datos"]] == [str(principal)] and lista["uso_sucursales"] == 1
    assert cuentas.cliente.get(f"/api/v1/sucursales/{s2}", headers=cuentas.cabeceras(ana, a, con_clave=False)).status_code == 404


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-022.CA8")
def test_no_se_elimina_una_sucursal_con_datos(cuentas, monkeypatch) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")

    async def con_datos(sesion, sucursal_id) -> bool:
        return True

    monkeypatch.setitem(COMPROBACIONES_DE_DATOS, "prueba", con_datos)
    r = eliminar(cuentas, ana, a, s2)
    assert (r.status_code, error_de(r)["codigo"], error_de(r)["mensaje"]) == (409, "SUCURSAL_CON_DATOS", "Esta sucursal tiene datos: puedes desactivarla.")
    assert cuentas.valor("SELECT eliminado_en FROM abasto.sucursal WHERE id = %(s)s", s=s2) is None
    assert auditoria_de(cuentas, a, "sucursal.eliminada") == []


@pytest.mark.bd
def test_eliminar_respeta_la_unica_y_a_los_encargados(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    principal = cuentas.sucursal_principal(a)
    r = eliminar(cuentas, ana, a, principal)
    assert (r.status_code, error_de(r)["codigo"]) == (409, "SUCURSAL_UNICA")
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, "encargado_sucursal", [s2])
    r = eliminar(cuentas, ana, a, s2)
    assert (r.status_code, error_de(r)["codigo"], error_de(r)["mensaje"]) == (422, "ENCARGADO_SIN_SUCURSAL", "Antes asigna otra sucursal a: Beto Prueba.")
    assert cuentas.valor("SELECT count(*) FROM abasto.sucursal WHERE empresa_id = %(e)s AND eliminado_en IS NOT NULL", e=a) == 0


@pytest.mark.bd
def test_eliminar_exige_if_match_y_clave_y_compara_la_revision(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    ruta = f"/api/v1/sucursales/{s2}/eliminar"
    sin_revision = cuentas.cliente.post(ruta, headers=cuentas.cabeceras(ana, a))
    assert (sin_revision.status_code, error_de(sin_revision)["codigo"]) == (428, "REVISION_REQUERIDA")
    sin_clave = cuentas.cliente.post(ruta, headers=con_revision(cuentas.cabeceras(ana, a, con_clave=False), 1))
    assert (sin_clave.status_code, error_de(sin_clave)["codigo"]) == (428, "IDEMPOTENCIA_REQUERIDA")
    vieja = eliminar(cuentas, ana, a, s2, revision=9)
    assert (vieja.status_code, error_de(vieja)["codigo"], error_de(vieja)["detalle"]) == (412, "REVISION_DESACTUALIZADA", {"revision_actual": 1})
    assert cuentas.valor("SELECT eliminado_en FROM abasto.sucursal WHERE id = %(s)s", s=s2) is None


@pytest.mark.bd
def test_el_codigo_de_una_sucursal_eliminada_se_puede_usar_de_nuevo(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    assert eliminar(cuentas, ana, a, s2).status_code == 200
    r = crear(cuentas, ana, a, codigo="s2", nombre="SUCURSAL DOS")
    assert r.status_code == 201 and r.json()["id"] != str(s2)


@pytest.mark.bd
def test_gancho_de_pendientes_para_los_bloques_siguientes(cuentas, monkeypatch) -> None:
    """El CA4 de RF-PLAT-022 es de B4 a B6; aquí solo se prueba que el registro se consulta y arma el error."""
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")

    async def pendientes(sesion, sucursal_id) -> dict[str, list[str]]:
        return {"ordenes_compra": ["OC-0001"], "traslados": ["TR-0002"]}

    monkeypatch.setitem(COMPROBACIONES_DE_PENDIENTES, "prueba", pendientes)
    r = cambiar(cuentas, ana, a, s2, {"activa": False})
    e = error_de(r)
    assert (r.status_code, e["codigo"], e["detalle"]) == (409, "SUCURSAL_CON_PENDIENTES", {"ordenes_compra": ["OC-0001"], "traslados": ["TR-0002"]})
    assert e["mensaje"] == "Esta sucursal tiene documentos pendientes: OC-0001, TR-0002. Recíbelos o ciérralos antes de desactivar la sucursal."
    assert cuentas.valor("SELECT activa FROM abasto.sucursal WHERE id = %(s)s", s=s2) is True


@pytest.mark.bd
def test_la_revision_se_comprueba_antes_que_el_estado(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    principal = cuentas.sucursal_principal(a)  # la única sucursal activa
    vieja = cambiar(cuentas, ana, a, principal, {"activa": False}, revision=7)
    assert (vieja.status_code, error_de(vieja)["codigo"]) == (412, "REVISION_DESACTUALIZADA")
    vigente = cambiar(cuentas, ana, a, principal, {"activa": False})
    assert (vigente.status_code, error_de(vigente)["codigo"]) == (409, "SUCURSAL_UNICA")
```

`apps/api/pruebas/calidad/test_comprobaciones_de_sucursal.py`:

```python
"""Los registros de datos que bloquean eliminar una sucursal crecen con su tabla (decisión T11-6; mismo patrón de D21 y D22)."""

import pytest

from abasto_api.sucursales import comprobaciones
from abasto_api.sucursales.comprobaciones import (
    COMPROBACIONES_DE_DATOS,
    TABLAS_CON_DATOS_DE_SUCURSAL,
    registrar_comprobacion_de_datos,
)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-022.CA7", "RF-PLAT-022.CA8")
def test_cada_tabla_con_datos_de_sucursal_tiene_comprobacion_cuando_existe(conexion_migrada) -> None:
    existentes = {
        tabla
        for tabla in TABLAS_CON_DATOS_DE_SUCURSAL
        if conexion_migrada.execute("SELECT to_regclass(%s)", (f"abasto.{tabla}",)).fetchone()[0] is not None
    }
    assert set(COMPROBACIONES_DE_DATOS) == existentes, (
        "Cada bloque registra su comprobación junto con su tabla: faltan "
        f"{sorted(existentes - set(COMPROBACIONES_DE_DATOS))} y sobran {sorted(set(COMPROBACIONES_DE_DATOS) - existentes)}."
    )


def test_registrar_comprobaciones(monkeypatch) -> None:
    monkeypatch.setattr(comprobaciones, "COMPROBACIONES_DE_DATOS", {})

    async def sin_datos(sesion, sucursal_id) -> bool:
        return False

    registrar_comprobacion_de_datos("venta", sin_datos)
    with pytest.raises(ValueError):
        registrar_comprobacion_de_datos("venta", sin_datos)
    registrar_comprobacion_de_datos("venta", sin_datos, reemplazar=True)
    with pytest.raises(ValueError):
        registrar_comprobacion_de_datos("tabla_inventada", sin_datos)
```

`apps/web/src/api/esquema.test-d.ts` (se agrega al final, después de regenerar los tipos en el Step 6):

```ts
test("RF-PLAT-020 · tipos generados de la sucursal", () => {
  expectTypeOf<components["schemas"]["SucursalSalida"]["rol"]>().toEqualTypeOf<"sucursal" | "bodega_central">();
  expectTypeOf<components["schemas"]["RespuestaSucursales"]["uso_sucursales"]>().toEqualTypeOf<number | null>();
});
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/unitarias/test_rut.py apps/api/pruebas/unitarias/test_regiones.py apps/api/pruebas/cuentas/test_empresa.py apps/api/pruebas/cuentas/test_sucursales.py apps/api/pruebas/cuentas/test_sucursales_estado.py apps/api/pruebas/calidad/test_comprobaciones_de_sucursal.py -v`
Expected: errores de recolección `ModuleNotFoundError: No module named 'abasto_api.rut'` (`test_rut.py`), `No module named 'abasto_api.regiones'` (`test_regiones.py`) y `No module named 'abasto_api.sucursales'` (`test_sucursales_estado.py` y `test_comprobaciones_de_sucursal.py`); las 45 pruebas de `test_empresa.py` y `test_sucursales.py` se recolectan y fallan por `assert 404 == ...`, porque las rutas no existen (cada una afirma primero algo que solo se cumple con la ruta puesta).

- [ ] **Step 3: Implementar el RUT y las regiones**

`abasto_api/rut.py`: `digito_verificador` recorre el cuerpo de derecha a izquierda con la serie 2, 3, 4, 5, 6, 7 que se repite. `normalizar_rut` recorta los espacios de los extremos y hace `re.fullmatch(r"(\d{1,2}(?:\.\d{3}){2}|\d{7,8})-?([0-9kK])", texto)` (los puntos, todos o ninguno), quita los puntos del cuerpo, pasa la `k` a mayúscula, compara con `digito_verificador(cuerpo)` y devuelve `f"{cuerpo}-{dv}"`; sin coincidencia o con otro dígito lanza `RutInvalido`. `rut_valido` captura `RutInvalido`. `abasto_api/regiones.py`: el `MappingProxyType` con las 16 regiones y sus nombres ("Arica y Parinacota", "Tarapacá", "Antofagasta", "Atacama", "Coquimbo", "Valparaíso", "Metropolitana de Santiago", "Libertador General Bernardo O'Higgins", "Maule", "Ñuble", "Biobío", "La Araucanía", "Los Ríos", "Los Lagos", "Aysén del General Carlos Ibáñez del Campo", "Magallanes y de la Antártica Chilena").

`abasto_api/esquemas/sucursales.py` se escribe ahora solo con `CodigoRegion` (las 16 claves, en el orden de `REGIONES_DE_CHILE`) y los dos `Annotated`, para que `test_regiones.py` importe; el resto del módulo va en el Step 5.

Run: `uv run pytest apps/api/pruebas/unitarias/test_rut.py apps/api/pruebas/unitarias/test_regiones.py -v`
Expected: `27 passed` (8 de dígito verificador, 7 de normalización, 9 de rechazos, 1 de propiedad y 2 de regiones).

- [ ] **Step 4: Implementar `GET` y `PATCH /api/v1/empresa`**

`esquemas/empresa.py`: los tipos de Produces. En `ActualizarEmpresa`, `nombre_fantasia` se recorta y exige 2 a 80; `razon_social`, 2 a 120; `rut`, hasta 20 caracteres; `sistema_ventas_detalle`, hasta 80. Los campos anulables aceptan `null` para limpiarse; un `@field_validator("nombre_fantasia", mode="before")` lanza `ValueError` si llega `None` (el campo omitido no se valida, así que no molesta).

`empresas/datos.py`: `rut_o_error(texto)` llama a `normalizar_rut` y convierte `RutInvalido` en el `ErrorAbasto` de Produces. `cambios_de_empresa(actual, cuerpo, rut)` recorre `cuerpo.model_fields_set`, toma el valor del cuerpo (con `rut` ya normalizado) y conserva los campos cuyo valor difiere del actual; después aplica la regla del detalle: si el sistema de ventas resultante no es `otro` y el cuerpo trajo un detalle no nulo, lanza `ErrorAbasto(VALIDACION, campos=[CampoInvalido(campo="sistema_ventas_detalle", codigo=VALOR_NO_PERMITIDO, ...)])`; si no lo trajo y el detalle actual no es nulo, agrega `sistema_ventas_detalle: None` a los cambios.

`empresas/dependencias.py`: `con_permiso(accion)` (decorada con `functools.cache`) devuelve `async def dependencia(identidad: Annotated[ContextoSolicitud, Depends(contexto_de_empresa)]) -> ContextoC7` que llama a `verificar_permiso(identidad.contexto, accion)` y devuelve `identidad.contexto`, el `ContextoC7` que reciben `sesion_de_empresa` y las rutas. La permisión va en una dependencia, y no en el cuerpo de la ruta, para que responda 403 antes que cualquier 422 del cuerpo (07 RF-API-007.CA1).

`rutas/empresa.py`: `enrutador = APIRouter(prefix="/empresa", tags=["empresa"])` con
- `GET ""` con `response_class=RespuestaEditable`: `contexto = Depends(con_permiso(AccionPermiso.EMPRESA_VER))`; abre `sesion_de_empresa(request.app.state.motores.api, contexto)`, lee la fila de `Empresa` por `contexto.empresa_id` y responde `EmpresaSalida.model_validate(fila)`.
- `PATCH ""` con `response_class=RespuestaEditable`: parámetros en el orden `contexto = Depends(con_permiso(AccionPermiso.EMPRESA_EDITAR))`, `revision = Depends(exigir_if_match)`, `cuerpo: ActualizarEmpresa`. Primero `rut = rut_o_error(cuerpo.rut)` si `"rut"` está en `cuerpo.model_fields_set` y no es `None` (el 422 del RUT va antes que el 412). Dentro de la sesión: lee la fila con `.with_for_update()`, `comprobar_revision(fila.revision, revision)`, `cambios = cambios_de_empresa(...)`; sin cambios devuelve la fila sin escribir; con cambios llama a `actualizar_con_revision(sesion, Empresa.__table__, fila.id, revision, cambios)` y a `registrar_auditoria(sesion, AccionAuditoria("empresa.datos_actualizados"), "empresa", fila.id, antes, despues, None)`, donde `antes` y `despues` son los diccionarios de `CAMPOS_EDITABLES_DE_EMPRESA` antes y después (la Tarea 4 guarda solo los que cambiaron más el `id`). Responde `EmpresaSalida.model_validate(dict(nueva))`.

`aplicacion.py` incluye `empresa.enrutador` en el enrutador `/api/v1`.

Run: `uv run pytest apps/api/pruebas/cuentas/test_empresa.py -v`
Expected: `17 passed`.

- [ ] **Step 5: Implementar las rutas de sucursales**

`esquemas/sucursales.py`: completa con `CrearSucursal`, `ActualizarSucursal`, `SucursalSalida`, `RespuestaSucursales` y `SucursalEliminada` (Produces). En `ActualizarSucursal`, `@field_validator("codigo", "nombre", "vende_al_publico", "activa", mode="before")` lanza `ValueError` si el valor es `None`; `region_codigo` sí acepta `None` (limpia la región).

`sucursales/comprobaciones.py`: los dos diccionarios, `TABLAS_CON_DATOS_DE_SUCURSAL` y las dos funciones de registro de Produces. Lee los diccionarios por el módulo (`comprobaciones.COMPROBACIONES_DE_DATOS`) y no copia las referencias, para que las pruebas puedan cambiarlos.

`sucursales/servicio.py`:
- `bloquear_empresa(sesion)`: `SELECT id FROM abasto.empresa WHERE id = app.empresa_actual() FOR UPDATE`. Es el primer paso de todo lo que cambia sucursales; el orden de candados es siempre empresa y luego `plan_asignado` (que toma `verificar_cupo`), así que no hay ciclos con las invitaciones.
- `comprobar_unicidad(sesion, *, codigo, nombre, excepto_id)`: lee `(id, codigo, nombre)` de las sucursales con `eliminado_en IS NULL` (activas e inactivas) y compara con `casefold()` solo lo que viene; el código se revisa antes que el nombre. Lanza `ErrorAbasto(CONFLICTO_UNICIDAD, mensaje=..., detalle={"restriccion": "sucursal_codigo" | "sucursal_nombre"})`.
- `comprobar_que_queda_una_activa(sesion, sucursal_id)`: cuenta las sucursales activas no eliminadas distintas de `sucursal_id`; si son 0, `SUCURSAL_UNICA`.
- `comprobar_encargados(sesion, sucursal_id)`: nombres de las membresías `encargado_sucursal` `activa` que tienen `sucursal_id` en `membresia_sucursal` y ninguna otra sucursal activa y no eliminada; ordenados por nombre (`coalesce(nombre, correo)`); si hay alguno, `ENCARGADO_SIN_SUCURSAL` con "Antes asigna otra sucursal a: …".
- `comprobar_pendientes` y `comprobar_sin_datos`: recorren los registros; la primera arma el `detalle` uniendo las listas no vacías y los textos de Produces; la segunda lanza `SUCURSAL_CON_DATOS` si alguna comprobación devuelve `True`.

`empresas/dependencias.py` suma `sucursal_existente(accion)`: `async def dependencia(request: Request, id_sucursal: UUID, contexto: Annotated[ContextoC7, Depends(con_permiso(accion))]) -> UUID`, que en una `sesion_de_empresa` busca `Sucursal.id` con `eliminado_en IS NULL` y, si `contexto.rol == "encargado_sucursal"`, con `id IN contexto.sucursal_ids`; si no hay fila, `ErrorAbasto(NO_ENCONTRADO)`.

`rutas/sucursales.py`: `enrutador = APIRouter(prefix="/sucursales", tags=["sucursales"])` y `ESPECIFICACION_SUCURSALES = EspecificacionLista(campos_orden={"codigo": Sucursal.codigo, "nombre": Sucursal.nombre, "creado_en": Sucursal.creado_en}, orden_defecto="codigo", filtros={"activa": cast(Sucursal.activa, Text)}, rangos={}, campos_q=[Sucursal.codigo, Sucursal.nombre], columna_id=Sucursal.id)`. Aquí van, y solo aquí, las llamadas a `verificar_cupo(sesion, ClaveLimite.LIMITE_SUCURSALES)` (RF-API-007.CA6).
- `GET ""`: `contexto = Depends(con_permiso(AccionPermiso.SUCURSALES_VER))`; arma `leer_parametros(dict(request.query_params), ESPECIFICACION_SUCURSALES, request.app.state.claves)`, la consulta con las columnas de `SucursalSalida`, `eliminado_en IS NULL` y, para el Encargado, `id IN contexto.sucursal_ids`, la pasa por `aplicar`, `consulta_total` y `armar_pagina` con `request.app.state.config.cursor_clave_hmac.get_secret_value().encode()`, y suma `uso_sucursales = int(await uso(sesion, ClaveLimite.LIMITE_SUCURSALES))` y `limite_sucursales = int(await limite(...))`, o ambos `None` si el rol es `encargado_sucursal`.
- `POST ""` (status 201, `RespuestaEditable`): `clave = Depends(con_idempotencia(con_permiso(AccionPermiso.SUCURSALES_GESTIONAR)))` y `cuerpo: CrearSucursal`. En una sesión: `bloquear_empresa`, `comprobar_unicidad`, `verificar_cupo`, `INSERT` de `Sucursal` con `empresa_id=contexto.empresa_id` (explícito, sin valor por defecto), `RETURNING`, `registrar_auditoria(sesion, AccionAuditoria("sucursal.creada"), "sucursal", fila.id, None, <CAMPOS_AUDITADOS_DE_SUCURSAL de la fila>, None)`. Responde 201 con `Location`.
- `GET "/{id_sucursal}"` (`RespuestaEditable`): `id_sucursal = Depends(sucursal_existente(AccionPermiso.SUCURSALES_VER))`; lee y devuelve `SucursalSalida`.
- `PATCH "/{id_sucursal}"` (`RespuestaEditable`): `contexto = Depends(con_permiso(SUCURSALES_GESTIONAR))`, `id_sucursal = Depends(sucursal_existente(SUCURSALES_GESTIONAR))`, `revision = Depends(exigir_if_match)`, `cuerpo: ActualizarSucursal`. En una sesión: `bloquear_empresa`; lee la fila con `.with_for_update()` y `eliminado_en IS NULL` (404 si ya no está); `comprobar_revision`; `cambios` = los campos de `model_fields_set` (salvo `activa` y `confirmar_cambio_codigo`) cuyo valor difiere; `comprobar_unicidad` para el `codigo` y el `nombre` que cambian; si cambia el `codigo` y `confirmar_cambio_codigo` es falso, `CONFIRMACION_REQUERIDA` con el detalle y el texto de Produces; si `activa` cambia a falso, `comprobar_que_queda_una_activa`, `comprobar_encargados` y `comprobar_pendientes`, en ese orden; si cambia a verdadero, `verificar_cupo`; sin ningún cambio devuelve la fila sin escribir; con cambios, una sola `actualizar_con_revision(sesion, Sucursal.__table__, id, revision, valores)` y las filas de auditoría: `sucursal.actualizada` (antes y después de los campos que cambiaron, si cambió alguno distinto de `activa`) y `sucursal.desactivada` o `sucursal.reactivada` (antes y después de `activa`, si cambió).
- `POST "/{id_sucursal}/eliminar"`: `clave = Depends(con_idempotencia(con_permiso(SUCURSALES_GESTIONAR)))` va después de `id_sucursal = Depends(sucursal_existente(...))` y de `revision = Depends(exigir_if_match)`. En una sesión: `bloquear_empresa`, lee la fila con `.with_for_update()`, `comprobar_revision`, `comprobar_sin_datos`, y solo si `activa`, `comprobar_que_queda_una_activa` y `comprobar_encargados`; escribe `eliminado_en = func.now()` con `actualizar_con_revision`; audita `sucursal.eliminada` (`antes={"eliminado_en": None}`, `despues={"eliminado_en": <instante ISO>}`, `detalle={"codigo": ..., "nombre": ...}`) y responde `SucursalEliminada`. Las filas de `membresia_sucursal` de una sucursal eliminada se dejan (borrado lógico).

`aplicacion.py` incluye `sucursales.enrutador` en el enrutador `/api/v1`.

Run: `uv run pytest apps/api/pruebas/cuentas/test_sucursales.py apps/api/pruebas/cuentas/test_sucursales_estado.py apps/api/pruebas/calidad/test_comprobaciones_de_sucursal.py apps/api/pruebas/bd/test_grants_empresa_sucursal.py -v`
Expected: `45 passed` (28 de alta, lista y edición; 14 de estado; 2 de comprobaciones y 1 de privilegios).

- [ ] **Step 6: Contrato, tipos de la web y textos de la especificación**

Run: `uv run python -m abasto_api.contrato exportar && npm run tipos:api -w apps/web`, y se agrega la prueba de tipos de más arriba a `apps/web/src/api/esquema.test-d.ts`.

Textos de 01 y 07 (con el cambio que cita cada decisión):
- 01 RF-PLAT-011.CA2: "(por ejemplo, `76123456-K`)" pasa a "(por ejemplo, `76123451-K`)" (T11-1).
- 07 RF-API-008, `PATCH /api/v1/empresa`: la entrada principal pierde `dolor_principal` y agrega "(`dolor_principal` lo llena 05, B7)" (T11-8).
- 07 RF-API-008, `GET /api/v1/sucursales`: "Filtros `activa`, `rol`" pasa a "Filtro `activa`; el filtro `rol` llega con RF-PLAT-021 (B5)"; la salida agrega `uso_sucursales` y `limite_sucursales` (`null` para el Encargado) (T11-2 y T11-7).
- 07 RF-API-008, `POST /api/v1/sucursales` y `PATCH /api/v1/sucursales/{id}`: la entrada pasa a `codigo`, `nombre`, `region_codigo`, `vende_al_publico` y, en el `PATCH`, `activa` y `confirmar_cambio_codigo` (409 `CONFIRMACION_REQUERIDA` con `detalle.confirmacion = 'cambio_codigo'`); `rol`, `prioridad_reparto`, `comuna`, `fecha_apertura` y `direccion` llegan con RF-PLAT-021 y los bloques 02 a 06 (T11-2 y T11-5).
- 07 RF-API-008: fila nueva `POST /api/v1/sucursales/{id}/eliminar` | A, S-E | — | — | `{id, eliminada_en}`; 409 `SUCURSAL_CON_DATOS`, `SUCURSAL_UNICA`; 422 `ENCARGADO_SIN_SUCURSAL` | Idem, Rev (T11-4).
- 07 catálogo de errores, fila `CONFLICTO_UNICIDAD`: `restriccion` agrega "en las sucursales, `sucursal_codigo` o `sucursal_nombre`" (T11-3).
- 07 `sucursal`, bajo "Índices": "La unicidad de `codigo` y de `nombre` sin distinguir mayúsculas la comprueba la API bajo el candado de la fila de `empresa` (T11-3); el único de esta tabla es su respaldo exacto."

Run: `uv run python -m abasto_api.contrato verificar && npm run prueba -w apps/web && npm run tipos -w apps/web && npm run tipos:api -w apps/web && git diff --exit-code apps/web/src/api/esquema.d.ts`
Expected: sin salida del verificador, `Test Files` y `Tests` de Vitest en verde con `Type Errors: no errors`, y diff vacío. La prueba de rupturas de la Tarea 16 de B0 acepta las rutas nuevas (agregar no rompe).

- [ ] **Step 7: Verificación completa**

Run: `uv run ruff format apps/api infra && uv run ruff check --fix apps/api infra && uv run pytest && uv run ruff format --check . && uv run ruff check . && uv run mypy && npm run lint -w apps/web && uv run python -m infra.ci.verificar_local` (el código de este plan va compacto: `ruff format` y `ruff check --fix` lo reflujan y ordenan sus importaciones antes de comprobar)
Expected: la suite completa en verde (89 pruebas nuevas: 27 unitarias, 17 de empresa, 28 de sucursales, 14 de estado, 2 de comprobaciones y 1 de privilegios), ruff y mypy limpios (las pruebas de `apps/api/pruebas/cuentas/` ya calzan con la regla de mypy que dejó la Tarea 10; `utiles_empresa.py` va con tipos completos), lint de la web sin avisos y las 9 verificaciones de `verificar_local` en verde sobre la rama al día con `main`.

- [ ] **Step 8: Commit**

```bash
git add apps/api/src/abasto_api/rut.py apps/api/src/abasto_api/regiones.py apps/api/src/abasto_api/esquemas apps/api/src/abasto_api/empresas apps/api/src/abasto_api/sucursales apps/api/src/abasto_api/rutas apps/api/src/abasto_api/aplicacion.py apps/api/openapi.json apps/web/src/api apps/api/pruebas docs/requerimientos/01-plataforma-y-planes.md docs/requerimientos/07-modelo-de-datos-y-api.md
git commit -m "feat(api): datos de la empresa, RUT por módulo 11 y sucursales con límite y reglas de desactivación"
```
