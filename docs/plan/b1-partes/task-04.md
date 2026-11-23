### Task 4: Auditoría, avisos, idempotencia y envíos de correo en la base

**Revisión de Alembic (D43):** sí: `auditoria_avisos_idempotencia` y la de datos `datos_avisos_refresco` sobre la de la Tarea 3.

Cumple 07 RF-BD-020.CA1 a CA5 (CA1, CA2 y CA4 en `auditoria`, `plan` y `configuracion_plataforma`; las otras tablas de CA1, `configuracion_motor`, `consumo_ia` y `linea_base_panel`, las exige la misma prueba de catálogo `tablas_solo_insercion_sin_disparador` cuando su bloque las crea; CA3 con `app.configuracion_vigente` y `app.plan_vigente`; CA5 con el permiso de borrado que el disparador da solo a `abasto_puerta`: `app.purgar_auditoria` y `app.eliminar_datos_empresa_lote` están en `FUNCIONES_PENDIENTES`, D22); 07 RF-BD-021.CA1 a CA5, CA6 (la parte del trabajador por regla) y CA7; 07 RF-BD-006.CA6; 07 RF-BD-028.CA3 (D14 de B0); 06 RF-SEG-023.CA1, CA2, CA3, CA4 y CA6 (el catálogo de las acciones de seguridad; cada acción la escribe la tarea que la produce); 01 RF-PLAT-100.CA1 a CA4. Completa 07 RF-BD-010.CA1 (Tarea 3) con `notificacion`. Adelanta 07 RF-BD-019.CA1 y CA2 (`clave_idempotencia`; B2, se cierra allá) y RF-BD-031.CA1 y CA3 (`envio_correo`; B2, se cierra allá), por D20. Siembra `avisos_refresco_segundos` (D26).

Las dos filas que siguen ya están en "Diferidos con motivo" del encabezado (corrección de la revisión del plan): 07 RF-BD-021.CA6 (la parte de una propuesta de Abastin aplicada, igual que 06 RF-SEG-023.CA5) → B7; 07 RF-BD-021.CA8 (una fila `soporte.lectura` o `soporte.descarga` por petición en modo soporte, que nace con 01 RF-ADM-041) → B2. La política que deja al soporte de lectura escribir esa fila se prueba aquí (`test_soporte_lectura_registra_su_lectura`).

**Requiere del fundador:** aprobar `avisos_refresco_segundos` = 60 (D26). Hasta entonces, esta tarea no se une.

**Decisiones de esta tarea** (el controlador las copia a "Desviaciones y decisiones del plan" al juntar las partes):

- Decisión del plan: 01 RF-PLAT-100.CA4 pide `empresa_id` vacío en las acciones de cuenta, y 07 RF-BD-006.CA6 solo deja insertar filas sin empresa en contexto de plataforma. La política extra `auditoria_cuenta` deja insertar, en cualquier contexto y sin acceso de soporte, una fila sin empresa con `entidad = 'usuario'` y `entidad_id = app.usuario_actual()`; leerla sigue siendo solo de la plataforma. La tarea corrige RF-BD-006.CA6 citando RF-PLAT-100.CA4 — porque los cambios de nombre, de términos y la baja de una cuenta (Tarea 10) ocurren sin empresa y sin plataforma — costo si me equivoco: quitar una política y mover esas filas a la empresa activa (1 revisión).
- Decisión del plan: la política Sp de `auditoria` (`auditoria_soporte`) exige `app.soporte_vigente()` en `USING` y en `WITH CHECK`, sin `app.puede_escribir()`, porque 07 RF-BD-021.CA8 manda escribir `soporte.lectura` justo cuando el rol es `soporte_lectura`; `auditoria` no tiene `UPDATE` ni `DELETE` para nadie en ejecución, así que no se abre ninguna escritura de datos — costo si me equivoco: el texto de una política.
- Decisión del plan: `app.prohibir_cambio` también rechaza `TRUNCATE` (disparador `BEFORE TRUNCATE` por sentencia), porque `TRUNCATE` no dispara los disparadores por fila y el dueño lo tiene. La bajada de esta revisión quita esos disparadores antes de que la bajada de B0 vacíe `plan` y `configuracion_plataforma` — costo si me equivoco: un disparador.
- Decisión del plan: `registrar_auditoria` no recibe actor ni traza: los lee en el mismo `INSERT` de la transacción (`app.usuario_actual()`, `app.acceso_soporte_actual()`, `app.empresa_actual()` y las variables `app.actor_tipo` y `app.solicitud_id` que fija `app.fijar_contexto`, 06 RF-SEG-003), deja `actor_usuario_id` nulo si el actor es `sistema` (07 RF-BD-021, columna `actor_usuario_id`) y deduce `canal` de `current_user` (`abasto_api` → `web`, `abasto_worker` → `trabajador`, otro → `script`). El `solicitud_id` de 06 RF-SEG-023.CA1 se guarda en la columna `traza_id` de 07 — porque así ningún llamador puede escribir otro actor y no hay un parámetro que olvidar — costo si me equivoco: una consulta en un solo archivo.
- Decisión del plan: 06 RF-SEG-023.CA1 pide la IP de origen en las acciones de seguridad y 07 no tiene columna para ella: va en `detalle.ip_origen`, y `registrar_auditoria` la rechaza en una acción que no está en `ACCIONES_DE_SEGURIDAD` — porque la tabla de 07 manda — costo si me equivoco: una columna nueva y copiar el dato (1 revisión de expansión).
- Decisión del plan: el catálogo `Accion` tiene las acciones de 01 §7.1, de 06 RF-SEG-023.CA6 y las propias de 07 (§10, "Acciones auditadas propias de este capítulo", sin el patrón `mantencion.<script>`), menos las de la 2FA (`usuario.2fa_activada`, `usuario.2fa_desactivada`, `usuario.2fa_restablecida`, `usuario.2fa_bloqueo`, `usuario.codigos_respaldo_regenerados`) por C3. 06 RF-SEG-023.CA6 escribe `sesiones.revocadas` y dice que usa "los nombres de 01 cuando 01 también las registra": la tarea corrige 06 a `usuario.sesiones_revocadas`. Cada bloque que agrega acciones (02 a 05) suma sus miembros y la prueba lee su capítulo — costo si me equivoco: renombrar un miembro.
- Decisión del plan: "con ids en vez de correos o nombres" (06 RF-SEG-023.CA4) se hace cumplir así: `registrar_auditoria` rechaza una clave de `antes`, `despues` o `detalle` que tenga como palabra (separada por `_`) `contrasena`, `password`, `token` o `secreto`, a cualquier profundidad, y todo texto que contenga un correo (`abasto_api.privacidad.contiene_correo`). El nombre de una persona no se puede detectar: la regla queda en el docstring de `registrar_auditoria` y en la revisión de cada tarea que audita — porque el RUT y el nombre de una empresa o sucursal sí se auditan (01 RF-PLAT-011) — costo si me equivoco: una regla más en un solo módulo.
- Decisión del plan: 07 RF-BD-020.CA3 nombra `app.configuracion_vigente(clave)` y `app.plan_vigente(codigo)` y ninguna tarea anterior las crea: las crea esta revisión (`SECURITY INVOKER`, `STABLE`, `SET search_path = ''`), `leer_claves_plataforma` del adaptador y los ayudantes de prueba `valores_vigentes` y `plan_vigente` pasan a usarlas, y una regla de `calidad` rechaza otra lectura de `vigente_desde` con orden o comparación. La Tarea 9 consume `app.plan_vigente` — costo si me equivoco: el cuerpo de dos funciones.
- Decisión del plan: `envio_correo.empresa_id` admite nulos (07 RF-BD-031), y 06 RF-PRU-001.CA3 solo exime a `auditoria` y `clave_idempotencia`: la tarea corrige 06 sumando `envio_correo` y lo suma a `_TABLAS_CON_EMPRESA_NULA` de la batería. En B1 ningún rol en ejecución inserta filas sin empresa en `envio_correo` (la política Pl-L solo lee); el primer correo de plataforma (B2) trae su política — costo si me equivoco: una política.
- Decisión del plan: `envio_correo.proveedor_mensaje_id` nombra la entidad `proveedor` sin serlo: entra a `infra/sql/ids_externos.txt` con su justificación, y la prueba `test_ids_externos_parte_sin_filas` de B0 pasa a exigir exactamente esa fila — costo si me equivoco: ninguno.
- Decisión del plan: la batería de B0 exige `<t>_empresa`, `<t>_soporte` y `<t>_soporte_borra` a toda tabla con `empresa_id`; `auditoria` y `clave_idempotencia` son Esp y no las llevan. `catalogo_bd.py` gana el mapa `POLITICAS_ESP` (tabla → nombres exactos de sus políticas; si la Tarea 3 ya lo creó, se agregan las dos filas) — costo si me equivoco: ninguno.
- Decisión del plan: la permisiva de plataforma de `notificacion` es `(SELECT app.es_plataforma()) AND usuario_id = (SELECT app.usuario_actual())`: 07 §3.3.5 dice solo `usuario_id = app.usuario_actual()`, que dentro de una empresa abriría al usuario sus avisos de otras empresas sin pasar por E. Se corrige la fila de 07 §3.3.5 — costo si me equivoco: el texto de una política.
- Decisión del plan: la bandeja de plataforma y las políticas Pl y Pl-L de la Tarea 3 necesitan que `app.soporte_vigente()` sea verdadero en contexto de plataforma (rol `plataforma`, sin empresa, sin acceso de soporte). La prueba `test_soporte_vigente_en_plataforma` lo comprueba primero; si falla, esta revisión reemplaza la función (con `RESET ROLE`, `SET ROLE abasto_puerta` y `CREATE OR REPLACE`, posible porque `abasto_migraciones` es miembro de `abasto_puerta`, decisión 10 de B0) sumando la rama `(c) app.es_plataforma() AND app.empresa_actual() IS NULL AND app.acceso_soporte_actual() IS NULL`, y corrige el texto de la función en 07 §3.2 — porque sin eso ninguna política de plataforma sobre una tabla con Sp devuelve filas — costo si me equivoco: el cuerpo de una función.
- Decisión del plan: `clave_idempotencia.vence_en` tiene por defecto `now() + make_interval(hours => (app.configuracion_vigente('idempotencia_vigencia_horas'))::integer)`, para que ningún número suelto viva en la API (Tarea 9) — costo si me equivoco: quitar un valor por defecto.
- Decisión del plan: `notificacion` tiene `UPDATE` por columna: `abasto_api` en `leida_en`, `texto` y `cantidad_agrupada` (marcar leída y agrupar); `abasto_worker` en esas tres más `enviada_por_correo_en` y `correo_intentos`. Nadie la borra en B1 (la purga, si 06 la pide, llega con B3). Por la política U, crear un aviso para otra persona exige rol `sistema`: lo hace `emitir_evento` de la Tarea 7 — costo si me equivoco: una fila de la matriz de grants.
- Decisión del plan: la fila `mantencion.migracion_datos` se escribe en cada `upgrade` de una revisión de datos, aunque inserte 0 filas, con `detalle = {"revision": <id>, "filas": <n>}`: es la evidencia de que corrió. "Por lotes" (07 RF-BD-028.CA3) usa `purga_lote_filas` (10.000) como tamaño, y la tarea corrige su descripción en 00 §8.6 ("y en las migraciones de datos") en lugar de crear otra clave — costo si me equivoco: una clave nueva en 00 §8.6.
- Decisión del plan: el catálogo de acciones se llama `Accion` (lo fija el esquema del plan), igual que la matriz de permisos de la Tarea 8 (`abasto_api.permisos.Accion`). Se importan por módulo (`from abasto_api.auditoria.acciones import Accion`; en un archivo que use las dos, `from abasto_api.auditoria import acciones` y `acciones.Accion`) — costo si me equivoco: renombrar una clase.

**Files:**
- Create: `apps/api/migraciones/versions/<AAAAMMDD_HHMM>_<rev>_auditoria_avisos_idempotencia.py` (fecha y hora de creación, posterior a la revisión de la Tarea 3; `down_revision` = la cabeza que dejó la Tarea 3)
- Create: `apps/api/migraciones/versions/<AAAAMMDD_HHMM>_<rev>_datos_avisos_refresco.py` (hija de la anterior)
- Create: `apps/api/migraciones/datos/20261102_b1_avisos/configuracion_plataforma.json` (`{"avisos_refresco_segundos": {"valor": 60, "motivo": "Frecuencia de la campana de avisos (D26 del plan B1, 01 RF-PLAT-110.CA1)"}}`)
- Create: `apps/api/src/abasto_api/auditoria/__init__.py`, `apps/api/src/abasto_api/auditoria/acciones.py`, `apps/api/src/abasto_api/auditoria/registro.py`
- Create: `apps/api/src/abasto_api/modelos/auditoria.py` (`Auditoria`), `apps/api/src/abasto_api/modelos/notificaciones.py` (`Notificacion`), `apps/api/src/abasto_api/modelos/operacion.py` (`EnvioCorreo`); Modify: `apps/api/src/abasto_api/modelos/tecnicas.py` (`ClaveIdempotencia`) y `apps/api/src/abasto_api/modelos/__init__.py`
- Modify: `apps/api/migraciones/utiles.py`; `apps/api/src/abasto_api/bd/adaptador.py` (`leer_claves_plataforma`); `apps/api/src/abasto_api/privacidad.py` (`contiene_correo`)
- Create: `apps/api/pruebas/datos/minimos.py`, `apps/api/pruebas/auditoria/conftest.py`
- Modify: `apps/api/pruebas/utiles_contexto.py` (de las Tareas 2 y 3: suma `SOLICITUD_A`, `contexto_de`, `contexto_de_plataforma`, `contexto_de_cuenta`, `abrir` y `crear_acceso_soporte` sin cambiar lo que ya está), `apps/api/pruebas/conftest.py` (`motores_desechables`, que se define solo aquí), `apps/api/pruebas/utiles_bd.py`, `apps/api/pruebas/utiles_especificacion.py`, `apps/api/pruebas/catalogo_bd.py`, `apps/api/pruebas/aislamiento/test_estructura.py`, `apps/api/pruebas/catalogo/campos_requeridos.txt`
- Modify: `infra/sql/matriz_grants.csv`, `infra/sql/ids_externos.txt`, `infra/ci/importaciones.py`, `infra/rutas.py` (`RUTA_01`), `docs/privacidad/inventario.md`
- Modify: `docs/requerimientos/00-convenciones-y-glosario.md` §8.6 (agrega `avisos_refresco_segundos` = 60 [PROPUESTA], segundos, P, 01 RF-PLAT-110.CA1; en `purga_lote_filas`: "Filas por lote en las purgas de retención y en las migraciones de datos"); `docs/requerimientos/01-plataforma-y-planes.md` RF-PLAT-110.CA1 ("frecuencia fijada por 06" pasa a "cada `avisos_refresco_segundos` (00 §8.6)", D26); `docs/requerimientos/06-arquitectura-seguridad-y-rnf.md` RF-SEG-023.CA6 (`sesiones.revocadas` pasa a `usuario.sesiones_revocadas`) y RF-PRU-001.CA3 ("salvo en `auditoria`, `clave_idempotencia` y `envio_correo`", 07 RF-BD-031); `docs/requerimientos/07-modelo-de-datos-y-api.md` RF-BD-006.CA6 (filas de cuenta), §3.3.5 (fila `notificacion` y el bloque "Texto de las políticas Esp (normativa)": si la Tarea 3 ya lo abrió, se agrega debajo; si no, se crea al final de §3.3.5), RF-BD-020 (bloque "Especificación (normativa)" con `app.prohibir_cambio`, que también rechaza `TRUNCATE`, `app.configuracion_vigente` y `app.plan_vigente`) y, solo si `test_soporte_vigente_en_plataforma` falla al empezar, la fila de `app.soporte_vigente()` en §3.2. Cada cambio cita esta tarea y la decisión que lo motiva.
- Test: `apps/api/pruebas/auditoria/test_solo_insercion.py`, `apps/api/pruebas/auditoria/test_tablas.py`, `apps/api/pruebas/auditoria/test_registro.py`, `apps/api/pruebas/unitarias/test_acciones.py`, `apps/api/pruebas/unitarias/test_campos_cambiados.py`, `apps/api/pruebas/calidad/test_reglas_de_auditoria_y_vigencia.py`, `apps/api/pruebas/migraciones/test_migracion_datos_auditada.py`

**Interfaces:**
- Consumes:
  - Tarea 2: `ContextoC7` (`empresa_id`, `usuario_id`, `rol`, `sucursal_ids`, `acceso_soporte_id`, `es_plataforma`, `actor_tipo`, `solicitud_id`), `sesion_de_empresa(motor, contexto)` y `sesion_de_plataforma(motor, contexto)` de `abasto_api/bd/adaptador.py` (context managers async que entregan un `AsyncSession` con la transacción abierta, confirman al salir y revierten ante una excepción); `app.fijar_contexto`, que guarda `p_actor_tipo` en `app.actor_tipo` y `p_solicitud_id` en `app.solicitud_id` (06 RF-SEG-003, tabla de C7); el disparador genérico `app.validar_transicion`, con la forma con que la Tarea 2 lo puso en `empresa`; las tablas `usuario` y `empresa`.
  - Tarea 3: `sucursal`, `membresia` y `acceso_soporte` (con `UNIQUE (empresa_id, id)`); `app.soporte_vigente()` y `app.puede_escribir()`; las políticas de escritura de `plan` y `configuracion_plataforma` en contexto de plataforma (RF-BD-006.CA1); la cabeza de Alembic; `POLITICAS_ESP`, si la creó.
  - B0: `base_desechable`, `conexion_desechable`, `conexion_migrada`, `config_migrada`, `_config_hacia`, `crear_motores`, `Motores`, `ClavesPlataforma.por_defecto()`, `url_sqlalchemy`; de `migraciones/utiles.py`, `ROL_DUENO`, `RUTA_DATOS`, `insertar_si_no_existe`; `valores_configuracion_semilla`; `tabla_markdown`, `criterio_de` y `_TOKEN_ENTRE_COMILLAS` de `utiles_especificacion.py`; `Hallazgo` y `politicas_de_empresa_faltantes` de `catalogo_bd.py`; `ZONA_SANTIAGO` de `abasto_api/esquemas/tipos.py`; `RAIZ_REPO`, `RUTA_06` y `RUTA_07` de `infra/rutas.py`; `ultima_revision` y `valores_vigentes` de `utiles_bd.py`.
- Produces:
  - Funciones SQL: `app.prohibir_cambio() RETURNS trigger` (plpgsql, `SET search_path = ''`, SECURITY INVOKER, `EXECUTE` revocado a PUBLIC y sin otorgar: solo la usan disparadores); `app.configuracion_vigente(p_clave text) RETURNS jsonb` y `app.plan_vigente(p_codigo text) RETURNS SETOF abasto.plan ROWS 1` (sql, `STABLE`, `SET search_path = ''`, SECURITY INVOKER, `EXECUTE` a `abasto_api` y `abasto_worker`). Disparadores `<t>_prohibir_cambio` (`BEFORE UPDATE OR DELETE ... FOR EACH ROW`) y `<t>_prohibir_vaciado` (`BEFORE TRUNCATE ... FOR EACH STATEMENT`) en `auditoria`, `plan` y `configuracion_plataforma`.
  - Tablas `abasto.auditoria`, `abasto.notificacion`, `abasto.clave_idempotencia` y `abasto.envio_correo` con las columnas, restricciones, índices, políticas y grants del Step 4. Las consumen la Tarea 5 (disparadores que auditan), la 7 (`notificacion`, `envio_correo`), la 9 (`clave_idempotencia`, `app.plan_vigente`), la 10 a la 12 (`registrar_auditoria`) y la 13 (lectura de `auditoria` y `notificacion`).
  - `abasto_api/auditoria/acciones.py`: `class Accion(StrEnum)` (un miembro por acción; el nombre es el valor en mayúsculas con `.` cambiado por `_`, por ejemplo `EMPRESA_CREADA = "empresa.creada"`, `MANTENCION_MIGRACION_DATOS = "mantencion.migracion_datos"`); `ACCIONES_DE_SEGURIDAD: frozenset[Accion]` (las 17 de 06 RF-SEG-023.CA6 sin la 2FA); `TEXTOS: Mapping[Accion, str]` (la acción en palabras, en pasado y en tercera persona: "Creó la empresa"); `texto_de(accion: str) -> str` (el texto, o el código si la acción no está en el catálogo, 01 RF-PLAT-101).
  - `abasto_api/auditoria/registro.py`: `class DatoProhibidoEnAuditoria(ValueError)`; `PALABRAS_PROHIBIDAS = frozenset({"contrasena", "password", "token", "secreto"})`; `a_json(valor: object) -> object` (UUID → texto, `datetime` → ISO en America/Santiago sin fracción, `date` → ISO, `Decimal` → número, `Enum` → su valor, recorre mapas y secuencias); `validar_sin_datos_prohibidos(valor: object) -> None`; `campos_cambiados(antes: Mapping[str, object] | None, despues: Mapping[str, object] | None, entidad_id: UUID | None) -> tuple[dict[str, object] | None, dict[str, object] | None]`; `async def registrar_auditoria(sesion: AsyncSession, accion: Accion, entidad: str, entidad_id: UUID | None, antes: Mapping[str, object] | None = None, despues: Mapping[str, object] | None = None, detalle: Mapping[str, object] | None = None, *, sin_empresa: bool = False, ip_origen: str | None = None) -> UUID`. Toda escritura de `auditoria` desde `apps/api/src` pasa por aquí (regla de `calidad`).
  - `abasto_api/privacidad.py`: `contiene_correo(texto: str) -> bool` (con el `_CORREO` existente).
  - `apps/api/migraciones/utiles.py`: `CARPETA_B1_AVISOS = RUTA_DATOS / "20261102_b1_avisos"`; `VIGENTE_DESDE_B1 = "2026-11-02T00:00:00-03:00"`; `lotes(filas: Sequence[T], tamano: int) -> Iterator[Sequence[T]]`; `sembrar_configuracion(conexion: Connection, carpeta: Path, vigente_desde: str) -> int` (lee `carpeta/configuracion_plataforma.json` e inserta por lotes de `purga_lote_filas` con `insertar_si_no_existe`; devuelve las filas insertadas); `registrar_migracion_datos(conexion: Connection, revision: str, tabla: str, filas: int) -> None` (fila de `auditoria` con `empresa_id` y `actor_usuario_id` nulos, `actor_tipo = 'sistema'`, `accion = Accion.MANTENCION_MIGRACION_DATOS`, `entidad = tabla`, `detalle = {"revision": revision, "filas": filas}`, `traza_id = revision` y `canal = 'script'`). Toda revisión de datos posterior a esta llama a `registrar_migracion_datos` (lo exige `test_revisiones_de_datos_auditan`).
  - `infra/ci/importaciones.py`: `reimplementaciones_de_vigencia(raiz: Path, excluir: Sequence[str] = ()) -> list[tuple[str, int]]` (archivo y línea con `vigente_desde` seguido de `<`, `<=`, `>`, `>=` o `DESC`, o con `ORDER BY` y `vigente_desde` en la misma línea) e `inserciones_en_auditoria(raiz: Path) -> list[str]` (archivos con `INSERT INTO abasto.auditoria`, sin importar mayúsculas).
  - Pruebas: `apps/api/pruebas/datos/minimos.py` con `@dataclass(frozen=True) class EmpresaMinima: empresa_id: UUID; administrador_id: UUID; comprador_id: UUID; sucursal_id: UUID`, `sembrar_empresa_minima(con: psycopg.Connection, nombre: str, correo_administrador: str, correo_comprador: str) -> EmpresaMinima` (en una transacción: dos `usuario`, la `empresa` en `activa`, la sucursal principal "Casa matriz" con código `CM`, las membresías `administrador` y `comprador` activas y el `plan_asignado` Gratis, con las columnas obligatorias de 07 §3.4.1) y `sembrar_super_admin(con: psycopg.Connection, correo: str) -> UUID`; lo que suma a `apps/api/pruebas/utiles_contexto.py` (de las Tareas 2 y 3): `SOLICITUD_A = "5f0c1d2e-3a4b-4c5d-8e6f-00000000000a"`, `contexto_de(empresa: EmpresaMinima, usuario_id: UUID | None, rol: str = "administrador", *, actor_tipo: str = "usuario", acceso_soporte_id: UUID | None = None) -> ContextoC7` (sucursales `todas`), `contexto_de_plataforma(super_admin_id: UUID) -> ContextoC7` (rol `plataforma`, actor `super_admin`), `contexto_de_cuenta(usuario_id: UUID) -> ContextoC7` (sin empresa, rol `usuario`, actor `usuario`), `abrir(motor: AsyncEngine, contexto: ContextoC7)` (`sesion_de_plataforma` si `contexto.es_plataforma`, si no `sesion_de_empresa`) y `async def crear_acceso_soporte(motor: AsyncEngine, empresa: EmpresaMinima, alcance: str) -> UUID` (el Administrador lo autoriza directo: `_nueva → autorizado`, 2 horas). Fixtures: `motores_desechables` (async y por prueba: `crear_motores(_config_hacia(config_migrada, base_desechable), ClavesPlataforma.por_defecto())`, que al terminar llama a `dispose()` en los dos; se define solo aquí, y es distinta de `motores_de_una_conexion` de la Tarea 2), y en `pruebas/auditoria/conftest.py`: `empresas_ab` (`EmpresasAB(a, b, super_admin_id)`: "Ferretería Prueba Uno SpA" con `ana@abasto.test` y `bruno@abasto.test`, "Ferretería Prueba Dos SpA" con `carla@abasto.test` y `diego@abasto.test`, y el super-admin `fundador@abasto.test`, sembrados con `conexion_desechable`), `una_fila_de_auditoria` (inserta una fila de plataforma y devuelve su id) y `conexion_como` (`conexion_como("postgres")` es `conexion_desechable`; `conexion_como("abasto_migraciones")` abre psycopg con `autocommit=True` sobre `base_desechable.migraciones` y la cierra al terminar). El nombre `empresas_ab` no choca con `dos_empresas` de la Tarea 6.
  - `utiles_bd.py`: `columnas_de(con: psycopg.Connection, tabla: str) -> dict[str, tuple[str, bool]]` (columna → `format_type` y si admite nulos); `indices_de(con: psycopg.Connection, tabla: str) -> set[str]` (`indexdef` sin lo anterior a `USING btree `); `revision_por_slug(slug: str) -> str`; `REVISIONES_DE_DATOS_ANTERIORES_A_LA_AUDITORIA = frozenset({"20261101_1220_7b2d4e6a8c10_datos_referencia.py"})`; `revisiones_de_datos_sin_auditoria(versiones: Path, anteriores: frozenset[str]) -> list[str]` (archivos con `_datos_` en el nombre, fuera de `anteriores`, que no llaman a `registrar_migracion_datos(`); `plan_vigente` y `valores_vigentes` pasan a leer `app.plan_vigente` y `app.configuracion_vigente`.
  - `utiles_especificacion.py`: `ACCIONES_EXCLUIDAS_C3 = frozenset({"usuario.2fa_activada", "usuario.2fa_desactivada", "usuario.2fa_restablecida", "usuario.2fa_bloqueo", "usuario.codigos_respaldo_regenerados"})`; `acciones_de_la_especificacion(ruta_01: Path, ruta_06: Path, ruta_07: Path) -> set[str]` (los tokens entre comillas invertidas de la columna `` `accion` `` de "7.1 Acciones auditadas de este capítulo" de 01, de `criterio_de(ruta_06, "RF-SEG-023", "CA6")` y de la línea "Acciones auditadas propias de este capítulo" de 07, sin los que traen `<`); `acciones_de_seguridad_de_06(ruta_06: Path) -> set[str]`.
  - `catalogo_bd.py`: `_TABLAS_CON_EMPRESA_NULA` suma `envio_correo`; `POLITICAS_ESP: Mapping[str, tuple[str, ...]]` con `"auditoria": ("auditoria_empresa", "auditoria_plataforma", "auditoria_cuenta", "auditoria_soporte")` y `"clave_idempotencia": ("clave_idempotencia_usuario",)`, que `politicas_de_empresa_faltantes` usa en lugar de las tres del patrón; `TABLAS_SOLO_INSERCION = ("auditoria", "configuracion_motor", "configuracion_plataforma", "plan", "consumo_ia", "linea_base_panel")` (07 RF-BD-020.CA1); `tablas_solo_insercion_sin_disparador(con: psycopg.Connection, tablas: Sequence[str]) -> list[Hallazgo]` (a cada tabla de `tablas` que existe en `abasto` le exige `<t>_prohibir_cambio` y `<t>_prohibir_vaciado` habilitados y con `app.prohibir_cambio`; el hallazgo es `Hallazgo("solo_insercion_sin_disparador", "abasto.<t>", "falta <disparador>")`).
  - `infra/rutas.py`: `RUTA_01: Path` (`docs/requerimientos/01-plataforma-y-planes.md`).

- [ ] **Step 1: Escribir las pruebas que fallan**

`apps/api/pruebas/auditoria/test_solo_insercion.py`:

```python
TABLAS = ("auditoria", "plan", "configuracion_plataforma")
COLUMNA = {"auditoria": "accion", "plan": "nombre", "configuracion_plataforma": "motivo"}


def _es_solo_insercion(error: pytest.ExceptionInfo[psycopg.Error]) -> bool:
    return (error.value.sqlstate, error.value.diag.message_primary) == ("P0001", "TABLA_SOLO_INSERCION")


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-020.CA1", "RF-SEG-023.CA3")
@pytest.mark.parametrize("tabla", TABLAS)
@pytest.mark.parametrize("rol", ["abasto_api", "abasto_worker"])
def test_roles_en_ejecucion_sin_update_ni_delete(conexion_migrada, rol: str, tabla: str) -> None:
    fila = conexion_migrada.execute(
        "SELECT has_table_privilege(%(r)s, %(t)s, 'UPDATE'), has_table_privilege(%(r)s, %(t)s, 'DELETE'), "
        "has_table_privilege(%(r)s, %(t)s, 'TRUNCATE')",
        {"r": rol, "t": f"abasto.{tabla}"},
    ).fetchone()
    assert fila == (False, False, False)


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-023.CA3")
@pytest.mark.parametrize("rol", ["abasto_api", "abasto_worker"])
def test_auditoria_solo_lectura_e_insercion(conexion_migrada, rol: str) -> None:
    privilegios = {
        p
        for p in ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER")
        if conexion_migrada.execute("SELECT has_table_privilege(%s, 'abasto.auditoria', %s)", (rol, p)).fetchone()[0]
    }
    assert privilegios == {"SELECT", "INSERT"}


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-020.CA1", "RF-BD-020.CA4", "RF-SEG-023.CA3")
@pytest.mark.parametrize("como", ["abasto_migraciones", "postgres"])
@pytest.mark.parametrize("tabla", TABLAS)
@pytest.mark.parametrize("sentencia", ["UPDATE abasto.{t} SET {c} = {c}", "DELETE FROM abasto.{t}"])
def test_update_y_delete_rechazados_incluso_al_dueno(conexion_como, una_fila_de_auditoria, como, tabla, sentencia) -> None:
    con = conexion_como(como)
    antes = con.execute(f"SELECT count(*) FROM abasto.{tabla}").fetchone()[0]
    with pytest.raises(psycopg.errors.RaiseException) as error:
        con.execute(sentencia.format(t=tabla, c=COLUMNA[tabla]))
    assert _es_solo_insercion(error)
    assert con.execute(f"SELECT count(*) FROM abasto.{tabla}").fetchone()[0] == antes > 0


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-020.CA1")
@pytest.mark.parametrize("tabla", ["auditoria", "configuracion_plataforma"])
def test_truncate_rechazado_al_dueno(conexion_como, una_fila_de_auditoria, tabla: str) -> None:
    con = conexion_como("abasto_migraciones")
    con.execute("SET ROLE abasto_owner")
    with pytest.raises(psycopg.errors.RaiseException) as error:
        con.execute(f"TRUNCATE abasto.{tabla}")
    assert _es_solo_insercion(error)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-020.CA5")
def test_delete_permitido_solo_a_abasto_puerta(conexion_desechable, una_fila_de_auditoria) -> None:
    conexion_desechable.execute("GRANT UPDATE, DELETE ON abasto.auditoria TO abasto_puerta")
    conexion_desechable.execute("SET ROLE abasto_puerta")
    with pytest.raises(psycopg.errors.RaiseException) as error:
        conexion_desechable.execute("UPDATE abasto.auditoria SET accion = accion")
    assert _es_solo_insercion(error)
    assert conexion_desechable.execute("DELETE FROM abasto.auditoria WHERE id = %s", (una_fila_de_auditoria,)).rowcount == 1
    conexion_desechable.execute("RESET ROLE")


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-020.CA1")
def test_tablas_solo_insercion_con_disparador(conexion_migrada) -> None:
    assert tablas_solo_insercion_sin_disparador(conexion_migrada, TABLAS_SOLO_INSERCION) == []


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-BD-020.CA1")
def test_tablas_solo_insercion_sin_disparador_detecta_tabla(conexion_desechable) -> None:
    conexion_desechable.execute("CREATE TABLE abasto.consumo_ia (id uuid PRIMARY KEY)")
    assert tablas_solo_insercion_sin_disparador(conexion_desechable, TABLAS_SOLO_INSERCION) == [
        Hallazgo("solo_insercion_sin_disparador", "abasto.consumo_ia", "falta consumo_ia_prohibir_cambio"),
        Hallazgo("solo_insercion_sin_disparador", "abasto.consumo_ia", "falta consumo_ia_prohibir_vaciado"),
    ]


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-020.CA2", "RF-BD-020.CA3")
def test_version_vigente_por_vigente_desde(conexion_desechable) -> None:
    conexion_desechable.execute(
        "INSERT INTO abasto.configuracion_plataforma (clave, valor, vigente_desde, motivo) VALUES "
        "('api_pagina_max', '400', now() - interval '1 hour', 'Prueba: versión pasada'), "
        "('api_pagina_max', '300', now() + interval '1 day', 'Prueba: versión futura')"
    )
    assert conexion_desechable.execute(
        "SELECT app.configuracion_vigente('api_pagina_max'), app.configuracion_vigente('no_existe')"
    ).fetchone() == (400, None)
    conexion_desechable.execute(
        "INSERT INTO abasto.plan (codigo, nombre, limite_sucursales, limite_usuarios, limite_productos, ia_tope_mensual_usd, "
        "red_multisucursal, abastin_permanente, conectores, canales_mensajeria, cobro_en_linea, onboarding_conversacional, "
        "precio_mensual_clp, vigente_desde, motivo) SELECT codigo, nombre, limite_sucursales, 3, limite_productos, "
        "ia_tope_mensual_usd, red_multisucursal, abastin_permanente, conectores, canales_mensajeria, cobro_en_linea, "
        "onboarding_conversacional, precio_mensual_clp, now() - interval '1 hour', 'Prueba: versión nueva' "
        "FROM app.plan_vigente('gratis')"
    )
    assert conexion_desechable.execute("SELECT codigo, limite_usuarios FROM app.plan_vigente('gratis')").fetchall() == [("gratis", 3)]
    assert conexion_desechable.execute("SELECT count(*) FROM app.plan_vigente('otro')").fetchone() == (0,)
```

`apps/api/pruebas/auditoria/test_tablas.py` (las async no se parametrizan, igual que en B0: el marcador `anyio` choca con `parametrize`):

```python
pytestmark = pytest.mark.bd
TZ, U, T, J = "timestamp with time zone", "uuid", "text", "jsonb"
COLUMNAS = {
    "auditoria": {"id": (U, False), "empresa_id": (U, True), "instante": (TZ, False), "actor_usuario_id": (U, True),
                  "actor_tipo": (T, False), "acceso_soporte_id": (U, True), "accion": (T, False), "entidad": (T, False),
                  "entidad_id": (U, True), "antes": (J, True), "despues": (J, True), "detalle": (J, True),
                  "traza_id": (T, True), "canal": (T, False)},
    "notificacion": {"id": (U, False), "empresa_id": (U, False), "usuario_id": (U, False), "evento": (T, False),
                     "entidad": (T, True), "entidad_id": (U, True), "texto": (T, False), "leida_en": (TZ, True),
                     "requiere_correo": ("boolean", False), "enviada_por_correo_en": (TZ, True),
                     "correo_intentos": ("smallint", False), "cantidad_agrupada": ("integer", False),
                     "agrupacion_clave": (T, True), "creado_en": (TZ, False), "creado_por": (U, True)},
    "clave_idempotencia": {"id": (U, False), "empresa_id": (U, True), "usuario_id": (U, False), "clave": (T, False),
                           "metodo": (T, False), "ruta": (T, False), "hash_cuerpo": (T, False), "estado": (T, False),
                           "codigo_http": ("smallint", True), "respuesta": (J, True), "creado_en": (TZ, False),
                           "vence_en": (TZ, False)},
    "envio_correo": {"id": (U, False), "empresa_id": (U, True), "plantilla": (T, False), "entidad": (T, True),
                     "entidad_id": (U, True), "destinatario": ("abasto.correo", False), "estado": (T, False),
                     "proveedor_mensaje_id": (T, True), "intentos": ("smallint", False), "ultimo_error": (T, True),
                     "creado_en": (TZ, False), "creado_por": (U, True), "actualizado_en": (TZ, False),
                     "actualizado_por": (U, True), "revision": ("integer", False)},
}
INDICES = {
    "auditoria": {"(id)", "(empresa_id, instante DESC)", "(empresa_id, entidad, entidad_id)", "(actor_usuario_id, instante DESC)"},
    "notificacion": {"(id)", "(empresa_id, id)", "(empresa_id, usuario_id, leida_en, creado_en DESC)",
                     "(creado_en) WHERE (requiere_correo AND (enviada_por_correo_en IS NULL))",
                     "(empresa_id, usuario_id, evento, agrupacion_clave) WHERE (agrupacion_clave IS NOT NULL)"},
    "clave_idempotencia": {"(id)", "(usuario_id, clave)", "(vence_en)"},
    "envio_correo": {"(id)", "(empresa_id, entidad, entidad_id)", "(estado, creado_en)", "(proveedor_mensaje_id)"},
}
CRITERIOS = {"auditoria": ("RF-SEG-023.CA1",), "notificacion": ("RF-BD-010.CA1",),
             "clave_idempotencia": ("RF-BD-019.CA1",), "envio_correo": ("RF-BD-031.CA1",)}
CASOS = [pytest.param(t, marks=pytest.mark.criterio(*CRITERIOS[t])) for t in COLUMNAS]
CLAVE = "2b5f0a9e-6c1d-4e7f-9a3b-5c8d7e6f1a20"
HASH_VACIO = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"


@pytest.mark.parametrize("tabla", CASOS)
def test_columnas_exactas(conexion_migrada, tabla: str) -> None:
    assert columnas_de(conexion_migrada, tabla) == COLUMNAS[tabla]


@pytest.mark.parametrize("tabla", CASOS)
def test_indices_exactos(conexion_migrada, tabla: str) -> None:
    assert indices_de(conexion_migrada, tabla) == INDICES[tabla]


async def _empresas_visibles(motor, contexto, sql: str) -> list[object]:
    async with abrir(motor, contexto) as sesion:
        return [fila[0] for fila in (await sesion.execute(text(sql))).all()]


@pytest.mark.criterio("RF-BD-006.CA6")
async def test_politicas_de_auditoria(motores_desechables, empresas_ab, conexion_desechable) -> None:
    a, b, sa = empresas_ab.a, empresas_ab.b, empresas_ab.super_admin_id
    for empresa_id in (a.empresa_id, b.empresa_id, None):
        conexion_desechable.execute(
            "INSERT INTO abasto.auditoria (empresa_id, actor_tipo, accion, entidad, canal) "
            "VALUES (%s, 'sistema', 'sucursal.creada', 'sucursal', 'script')", (empresa_id,))
    leer = "SELECT empresa_id FROM abasto.auditoria"
    assert await _empresas_visibles(motores_desechables.api, contexto_de(a, a.administrador_id), leer) == [a.empresa_id]
    assert await _empresas_visibles(motores_desechables.api, contexto_de_plataforma(sa), leer) == [None]
    insertar = text("INSERT INTO abasto.auditoria (empresa_id, actor_tipo, accion, entidad, canal) "
                    "VALUES (:e, 'usuario', 'sucursal.creada', 'sucursal', 'web')")
    async with abrir(motores_desechables.api, contexto_de_plataforma(sa)) as sesion:
        await sesion.execute(insertar, {"e": None})
    for contexto, empresa_id in ((contexto_de(a, a.administrador_id), b.empresa_id),
                                 (contexto_de(a, a.administrador_id), None),
                                 (contexto_de_plataforma(sa), a.empresa_id)):
        with pytest.raises(sqlalchemy.exc.ProgrammingError) as error:
            async with abrir(motores_desechables.api, contexto) as sesion:
                await sesion.execute(insertar, {"e": empresa_id})
        assert error.value.orig.sqlstate == "42501"


@pytest.mark.criterio("RF-BD-010.CA1")
async def test_notificacion_personal_y_bandeja_de_plataforma(motores_desechables, empresas_ab, conexion_desechable) -> None:
    a, b, sa = empresas_ab.a, empresas_ab.b, empresas_ab.super_admin_id
    for empresa_id, usuario_id, texto in ((a.empresa_id, a.administrador_id, "aviso-1"), (a.empresa_id, a.comprador_id, "aviso-2"),
                                          (b.empresa_id, b.administrador_id, "aviso-3"), (a.empresa_id, sa, "aviso-4")):
        conexion_desechable.execute(
            "INSERT INTO abasto.notificacion (empresa_id, usuario_id, evento, texto, requiere_correo) "
            "VALUES (%s, %s, 'invitacion.aceptada', %s, false)", (empresa_id, usuario_id, texto))
    leer = "SELECT texto FROM abasto.notificacion ORDER BY texto"
    api = motores_desechables.api
    assert await _empresas_visibles(api, contexto_de(a, a.administrador_id), leer) == ["aviso-1"]
    assert await _empresas_visibles(api, contexto_de(a, a.comprador_id, "comprador"), leer) == ["aviso-2"]
    assert await _empresas_visibles(api, contexto_de(a, None, "sistema", actor_tipo="sistema"), leer) == ["aviso-1", "aviso-2", "aviso-4"]
    assert await _empresas_visibles(api, contexto_de_plataforma(sa), leer) == ["aviso-4"]
    async with abrir(api, contexto_de_plataforma(sa)) as sesion:
        cambio = await sesion.execute(text("UPDATE abasto.notificacion SET leida_en = now() WHERE texto IN ('aviso-1', 'aviso-4')"))
    assert cambio.rowcount == 1


@pytest.mark.criterio("RF-BD-010.CA1")
def test_notificacion_agrupacion_unica(conexion_desechable, empresas_ab) -> None:
    a = empresas_ab.a
    insertar = ("INSERT INTO abasto.notificacion (empresa_id, usuario_id, evento, texto, requiere_correo, agrupacion_clave, "
                "cantidad_agrupada) VALUES (%s, %s, 'carga.aceptada', 'Se aceptó la carga', false, %s, %s)")
    conexion_desechable.execute(insertar, (a.empresa_id, a.administrador_id, "carga-1", 1))
    with pytest.raises(psycopg.errors.UniqueViolation):
        conexion_desechable.execute(insertar, (a.empresa_id, a.administrador_id, "carga-1", 1))
    conexion_desechable.execute(insertar, (a.empresa_id, a.administrador_id, None, 1))
    conexion_desechable.execute(insertar, (a.empresa_id, a.administrador_id, None, 1))
    with pytest.raises(psycopg.errors.CheckViolation):
        conexion_desechable.execute(insertar, (a.empresa_id, a.administrador_id, "carga-2", 0))


@pytest.mark.criterio("RF-BD-010.CA1")
def test_notificacion_columnas_que_cambian(conexion_migrada) -> None:
    esperado = {
        "abasto_api": {"leida_en": True, "texto": True, "cantidad_agrupada": True, "enviada_por_correo_en": False,
                       "correo_intentos": False, "evento": False, "usuario_id": False},
        "abasto_worker": {"leida_en": True, "texto": True, "cantidad_agrupada": True, "enviada_por_correo_en": True,
                          "correo_intentos": True, "evento": False, "usuario_id": False},
    }
    for rol, columnas in esperado.items():
        actual = {c: conexion_migrada.execute("SELECT has_column_privilege(%s, 'abasto.notificacion', %s, 'UPDATE')", (rol, c)).fetchone()[0]
                  for c in columnas}
        assert actual == columnas, rol
        assert conexion_migrada.execute("SELECT has_table_privilege(%s, 'abasto.notificacion', 'DELETE')", (rol,)).fetchone() == (False,)


@pytest.mark.criterio("RF-BD-019.CA2")
def test_clave_idempotencia_unica_por_usuario(conexion_desechable, empresas_ab) -> None:
    a = empresas_ab.a
    insertar = ("INSERT INTO abasto.clave_idempotencia (empresa_id, usuario_id, clave, metodo, ruta, hash_cuerpo, estado) "
                "VALUES (%s, %s, %s, 'POST', '/api/v1/sucursales', %s, 'en_curso')")
    conexion_desechable.execute(insertar, (a.empresa_id, a.administrador_id, CLAVE, HASH_VACIO))
    with pytest.raises(psycopg.errors.UniqueViolation) as error:
        conexion_desechable.execute(insertar, (a.empresa_id, a.administrador_id, CLAVE, HASH_VACIO))
    assert error.value.sqlstate == "23505"


@pytest.mark.criterio("RF-BD-019.CA1")
async def test_clave_idempotencia_del_usuario(motores_desechables, empresas_ab) -> None:
    a, b, sa, api = empresas_ab.a, empresas_ab.b, empresas_ab.super_admin_id, motores_desechables.api
    insertar = text("INSERT INTO abasto.clave_idempotencia (empresa_id, usuario_id, clave, metodo, ruta, hash_cuerpo, estado) "
                    "VALUES (:e, :u, :c, 'POST', '/api/v1/sucursales', :h, 'en_curso')")
    async with abrir(api, contexto_de(a, a.administrador_id)) as sesion:
        await sesion.execute(insertar, {"e": a.empresa_id, "u": a.administrador_id, "c": CLAVE, "h": HASH_VACIO})
    contar = "SELECT count(*) FROM abasto.clave_idempotencia"
    assert await _empresas_visibles(api, contexto_de(a, a.administrador_id), contar) == [1]
    assert await _empresas_visibles(api, contexto_de(a, a.comprador_id, "comprador"), contar) == [0]
    for empresa_id, usuario_id in ((b.empresa_id, a.administrador_id), (a.empresa_id, a.comprador_id)):
        with pytest.raises(sqlalchemy.exc.ProgrammingError) as error:
            async with abrir(api, contexto_de(a, a.administrador_id)) as sesion:
                await sesion.execute(insertar, {"e": empresa_id, "u": usuario_id, "c": str(uuid4()), "h": HASH_VACIO})
        assert error.value.orig.sqlstate == "42501"
    async with abrir(api, contexto_de_plataforma(sa)) as sesion:
        await sesion.execute(insertar, {"e": None, "u": sa, "c": CLAVE, "h": HASH_VACIO})


@pytest.mark.criterio("RF-BD-019.CA1")
def test_clave_idempotencia_vence_segun_configuracion(conexion_desechable, empresas_ab) -> None:
    a = empresas_ab.a
    fila = conexion_desechable.execute(
        "INSERT INTO abasto.clave_idempotencia (empresa_id, usuario_id, clave, metodo, ruta, hash_cuerpo, estado) "
        "VALUES (%s, %s, %s, 'POST', '/api/v1/sucursales', %s, 'en_curso') RETURNING vence_en - creado_en",
        (a.empresa_id, a.administrador_id, CLAVE, HASH_VACIO)).fetchone()
    assert fila == (timedelta(hours=24),)


@pytest.mark.criterio("RF-BD-031.CA3")
async def test_envio_correo_por_empresa_y_plataforma(motores_desechables, empresas_ab, conexion_desechable) -> None:
    a, b, sa = empresas_ab.a, empresas_ab.b, empresas_ab.super_admin_id
    for empresa_id in (a.empresa_id, b.empresa_id, None):
        conexion_desechable.execute(
            "INSERT INTO abasto.envio_correo (empresa_id, plantilla, destinatario, estado) "
            "VALUES (%s, 'invitacion', 'bruno@abasto.test', 'en_cola')", (empresa_id,))
    leer = "SELECT empresa_id FROM abasto.envio_correo"
    sistema_a = contexto_de(a, None, "sistema", actor_tipo="sistema")
    assert await _empresas_visibles(motores_desechables.trabajador, sistema_a, leer) == [a.empresa_id]
    assert await _empresas_visibles(motores_desechables.api, contexto_de(a, a.administrador_id), leer) == [a.empresa_id]
    assert await _empresas_visibles(motores_desechables.api, contexto_de_plataforma(sa), leer) == [None]
    with pytest.raises(sqlalchemy.exc.ProgrammingError) as error:
        async with abrir(motores_desechables.api, contexto_de(a, a.administrador_id)) as sesion:
            await sesion.execute(text("INSERT INTO abasto.envio_correo (plantilla, destinatario, estado) "
                                      "VALUES ('aviso', 'ana@abasto.test', 'en_cola')"))
    assert error.value.orig.sqlstate == "42501"


@pytest.mark.criterio("RF-BD-031.CA1")
async def test_envio_correo_sigue_su_maquina(motores_desechables, empresas_ab) -> None:
    a = empresas_ab.a
    sistema_a = contexto_de(a, None, "sistema", actor_tipo="sistema")
    with pytest.raises(sqlalchemy.exc.InternalError, match="TRANSICION_NO_PERMITIDA"):
        async with abrir(motores_desechables.trabajador, sistema_a) as sesion:
            await sesion.execute(text("INSERT INTO abasto.envio_correo (plantilla, destinatario, estado) "
                                      "VALUES ('invitacion', 'bruno@abasto.test', 'enviado')"))
    async with abrir(motores_desechables.trabajador, sistema_a) as sesion:
        id_ = (await sesion.execute(text("INSERT INTO abasto.envio_correo (plantilla, destinatario, estado) "
                                         "VALUES ('invitacion', 'bruno@abasto.test', 'en_cola') RETURNING id"))).scalar_one()
        fila = (await sesion.execute(text(
            "UPDATE abasto.envio_correo SET estado = 'enviado', proveedor_mensaje_id = 'buzon-0001', intentos = 1 "
            "WHERE id = :id RETURNING estado, intentos, revision"), {"id": id_})).one()
    assert tuple(fila) == ("enviado", 1, 2)
```

`apps/api/pruebas/auditoria/test_registro.py`:

```python
pytestmark = pytest.mark.bd
LEER = ("SELECT empresa_id, actor_usuario_id, actor_tipo, acceso_soporte_id, accion, entidad, entidad_id, antes, despues, "
        "detalle, traza_id, canal FROM abasto.auditoria WHERE id = %s")


async def test_contexto_guarda_actor_y_solicitud(motores_desechables, empresas_ab) -> None:
    a = empresas_ab.a
    async with abrir(motores_desechables.api, contexto_de(a, a.administrador_id)) as sesion:
        fila = (await sesion.execute(text(
            "SELECT current_setting('app.actor_tipo', true), current_setting('app.solicitud_id', true)"))).one()
    assert tuple(fila) == ("usuario", SOLICITUD_A)


async def test_soporte_vigente_en_plataforma(motores_desechables, empresas_ab) -> None:
    async with abrir(motores_desechables.api, contexto_de_plataforma(empresas_ab.super_admin_id)) as sesion:
        assert (await sesion.execute(text("SELECT app.soporte_vigente()"))).scalar_one() is True


@pytest.mark.criterio("RF-SEG-023.CA1", "RF-PLAT-100.CA1")
async def test_fila_con_campos_del_contexto(motores_desechables, empresas_ab, conexion_desechable) -> None:
    a = empresas_ab.a
    async with abrir(motores_desechables.api, contexto_de(a, a.administrador_id)) as sesion:
        id_ = await registrar_auditoria(
            sesion, Accion.SUCURSAL_ACTUALIZADA, "sucursal", a.sucursal_id,
            antes={"id": a.sucursal_id, "nombre": "Casa matriz", "codigo": "CM"},
            despues={"id": a.sucursal_id, "nombre": "Local Centro", "codigo": "CM"})
    assert conexion_desechable.execute(LEER, (id_,)).fetchone() == (
        a.empresa_id, a.administrador_id, "usuario", None, "sucursal.actualizada", "sucursal", a.sucursal_id,
        {"id": str(a.sucursal_id), "nombre": "Casa matriz"}, {"id": str(a.sucursal_id), "nombre": "Local Centro"},
        None, SOLICITUD_A, "web")
    assert conexion_desechable.execute("SELECT instante <= now() FROM abasto.auditoria WHERE id = %s", (id_,)).fetchone() == (True,)


@pytest.mark.criterio("RF-SEG-023.CA2", "RF-BD-021.CA1")
async def test_accion_revertida_revierte_la_fila(motores_desechables, empresas_ab, conexion_desechable) -> None:
    a = empresas_ab.a
    with pytest.raises(RuntimeError, match="falla después de auditar"):
        async with abrir(motores_desechables.api, contexto_de(a, a.administrador_id)) as sesion:
            await sesion.execute(text("UPDATE abasto.sucursal SET nombre = 'Local Centro' WHERE id = :id"), {"id": a.sucursal_id})
            await registrar_auditoria(sesion, Accion.SUCURSAL_ACTUALIZADA, "sucursal", a.sucursal_id,
                                      {"nombre": "Casa matriz"}, {"nombre": "Local Centro"})
            raise RuntimeError("falla después de auditar")
    assert conexion_desechable.execute("SELECT nombre FROM abasto.sucursal WHERE id = %s", (a.sucursal_id,)).fetchone() == ("Casa matriz",)
    assert conexion_desechable.execute("SELECT count(*) FROM abasto.auditoria WHERE entidad_id = %s", (a.sucursal_id,)).fetchone() == (0,)


@pytest.mark.criterio("RF-SEG-023.CA2", "RF-BD-021.CA1")
async def test_fila_fallida_revierte_la_accion(motores_desechables, empresas_ab, conexion_desechable) -> None:
    a = empresas_ab.a
    conexion_desechable.execute("REVOKE INSERT ON abasto.auditoria FROM abasto_api")
    with pytest.raises(sqlalchemy.exc.ProgrammingError) as error:
        async with abrir(motores_desechables.api, contexto_de(a, a.administrador_id)) as sesion:
            await sesion.execute(text("UPDATE abasto.sucursal SET nombre = 'Local Centro' WHERE id = :id"), {"id": a.sucursal_id})
            await registrar_auditoria(sesion, Accion.SUCURSAL_ACTUALIZADA, "sucursal", a.sucursal_id,
                                      {"nombre": "Casa matriz"}, {"nombre": "Local Centro"})
    assert error.value.orig.sqlstate == "42501"
    assert conexion_desechable.execute("SELECT nombre FROM abasto.sucursal WHERE id = %s", (a.sucursal_id,)).fetchone() == ("Casa matriz",)


@pytest.mark.criterio("RF-PLAT-100.CA3", "RF-BD-021.CA6")
async def test_actor_sistema_sin_usuario(motores_desechables, empresas_ab, conexion_desechable) -> None:
    a = empresas_ab.a
    for pieza, canal in (("api", "web"), ("trabajador", "trabajador")):
        contexto = contexto_de(a, a.administrador_id, "sistema", actor_tipo="sistema")
        async with abrir(getattr(motores_desechables, pieza), contexto) as sesion:
            id_ = await registrar_auditoria(sesion, Accion.ACCESO_SOPORTE_VENCIDO, "acceso_soporte", None,
                                            detalle={"motivo": "vencimiento"})
        fila = conexion_desechable.execute(LEER, (id_,)).fetchone()
        assert (fila[0], fila[1], fila[2], fila[9], fila[11]) == (a.empresa_id, None, "sistema", {"motivo": "vencimiento"}, canal)


@pytest.mark.criterio("RF-BD-021.CA4")
async def test_super_admin_con_soporte(motores_desechables, empresas_ab) -> None:
    a, sa = empresas_ab.a, empresas_ab.super_admin_id
    acceso_id = await crear_acceso_soporte(motores_desechables.api, a, "lectura_escritura")
    soporte = contexto_de(a, sa, "soporte_escritura", actor_tipo="super_admin", acceso_soporte_id=acceso_id)
    async with abrir(motores_desechables.api, soporte) as sesion:
        id_ = await registrar_auditoria(sesion, Accion.SUCURSAL_ACTUALIZADA, "sucursal", a.sucursal_id,
                                        {"nombre": "Casa matriz"}, {"nombre": "Local Centro"})
    async with abrir(motores_desechables.api, contexto_de(a, a.administrador_id)) as sesion:
        fila = (await sesion.execute(text("SELECT empresa_id, actor_usuario_id, actor_tipo, acceso_soporte_id "
                                          "FROM abasto.auditoria WHERE id = :id"), {"id": id_})).one()
    assert tuple(fila) == (a.empresa_id, sa, "super_admin", acceso_id)


@pytest.mark.criterio("RF-BD-021.CA5", "RF-PLAT-100.CA4")
async def test_super_admin_en_plataforma_sin_empresa(motores_desechables, empresas_ab, conexion_desechable) -> None:
    a = empresas_ab.a
    async with abrir(motores_desechables.api, contexto_de_plataforma(empresas_ab.super_admin_id)) as sesion:
        id_ = await registrar_auditoria(sesion, Accion.EMPRESA_SUSPENDIDA, "empresa", a.empresa_id,
                                        {"estado": "activa"}, {"estado": "suspendida"})
    fila = conexion_desechable.execute(LEER, (id_,)).fetchone()
    assert (fila[0], fila[2], fila[5], fila[6], fila[7], fila[8]) == (
        None, "super_admin", "empresa", a.empresa_id, {"id": str(a.empresa_id), "estado": "activa"},
        {"id": str(a.empresa_id), "estado": "suspendida"})


@pytest.mark.criterio("RF-PLAT-100.CA4", "RF-BD-006.CA6")
async def test_cuenta_sin_empresa(motores_desechables, empresas_ab, conexion_desechable) -> None:
    ana, bruno = empresas_ab.a.administrador_id, empresas_ab.a.comprador_id
    async with abrir(motores_desechables.api, contexto_de_cuenta(ana)) as sesion:
        await registrar_auditoria(sesion, Accion.USUARIO_NOMBRE_CAMBIADO, "usuario", ana, sin_empresa=True)
    with pytest.raises(sqlalchemy.exc.ProgrammingError) as error:
        async with abrir(motores_desechables.api, contexto_de_cuenta(ana)) as sesion:
            await registrar_auditoria(sesion, Accion.USUARIO_NOMBRE_CAMBIADO, "usuario", bruno, sin_empresa=True)
    assert error.value.orig.sqlstate == "42501"
    assert conexion_desechable.execute(
        "SELECT empresa_id, entidad_id, actor_usuario_id FROM abasto.auditoria WHERE accion = 'usuario.nombre_cambiado'"
    ).fetchall() == [(None, ana, ana)]


@pytest.mark.criterio("RF-SEG-023.CA1")
async def test_ip_de_origen_solo_en_seguridad(motores_desechables, empresas_ab, conexion_desechable) -> None:
    a = empresas_ab.a
    async with abrir(motores_desechables.api, contexto_de(a, a.administrador_id)) as sesion:
        id_ = await registrar_auditoria(sesion, Accion.MEMBRESIA_ROL_CAMBIADO, "membresia", None,
                                        {"rol": "comprador"}, {"rol": "administrador"}, ip_origen="192.0.2.10")
        with pytest.raises(ValueError, match="ip_origen solo va en las acciones de seguridad"):
            await registrar_auditoria(sesion, Accion.SUCURSAL_ACTUALIZADA, "sucursal", a.sucursal_id, ip_origen="192.0.2.10")
    assert conexion_desechable.execute("SELECT detalle FROM abasto.auditoria WHERE id = %s", (id_,)).fetchone() == ({"ip_origen": "192.0.2.10"},)


@pytest.mark.criterio("RF-PLAT-100.CA2")
async def test_dato_prohibido_no_deja_fila(motores_desechables, empresas_ab, conexion_desechable) -> None:
    a = empresas_ab.a
    with pytest.raises(DatoProhibidoEnAuditoria, match="token_hash"):
        async with abrir(motores_desechables.api, contexto_de(a, a.administrador_id)) as sesion:
            await registrar_auditoria(sesion, Accion.INVITACION_CREADA, "invitacion", None,
                                      despues={"rol": "comprador", "token_hash": "ab12"})
    assert conexion_desechable.execute("SELECT count(*) FROM abasto.auditoria WHERE accion = 'invitacion.creada'").fetchone() == (0,)


@pytest.mark.criterio("RF-BD-021.CA8")
async def test_soporte_lectura_registra_su_lectura(motores_desechables, empresas_ab, conexion_desechable) -> None:
    # Mecanismo de 07 RF-BD-021.CA8; la fila por petición en modo soporte está diferida a B2 (RF-ADM-041).
    a, sa = empresas_ab.a, empresas_ab.super_admin_id
    acceso_id = await crear_acceso_soporte(motores_desechables.api, a, "lectura")
    lectura = contexto_de(a, sa, "soporte_lectura", actor_tipo="super_admin", acceso_soporte_id=acceso_id)
    async with abrir(motores_desechables.api, lectura) as sesion:
        id_ = await registrar_auditoria(sesion, Accion.SOPORTE_LECTURA, "sucursal", a.sucursal_id,
                                        detalle={"metodo": "GET", "ruta": "/api/v1/sucursales/{id}"})
    fila = conexion_desechable.execute(LEER, (id_,)).fetchone()
    assert (fila[2], fila[3], fila[4]) == ("super_admin", acceso_id, "soporte.lectura")
```

`apps/api/pruebas/unitarias/test_acciones.py`:

```python
@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-BD-021.CA2", "RF-SEG-023.CA6", "RF-PLAT-100.CA1")
def test_catalogo_igual_a_la_especificacion() -> None:
    valores = {a.value for a in Accion}
    assert valores == acciones_de_la_especificacion(RUTA_01, RUTA_06, RUTA_07) - ACCIONES_EXCLUIDAS_C3
    assert {"empresa.creada", "usuario.sesiones_revocadas", "mantencion.migracion_datos", "super_admin.inicio_sesion"} <= valores
    assert "sesiones.revocadas" not in valores and not valores & ACCIONES_EXCLUIDAS_C3


@pytest.mark.criterio("RF-BD-021.CA2")
def test_formato_y_nombre_de_cada_accion() -> None:
    for accion in Accion:
        assert re.fullmatch(r"[a-z][a-z0-9_]*\.[a-z0-9_]+", accion.value), accion.value
        assert accion.name == accion.value.upper().replace(".", "_")


@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-SEG-023.CA6")
def test_acciones_de_seguridad_son_las_de_06() -> None:
    assert {a.value for a in ACCIONES_DE_SEGURIDAD} == acciones_de_seguridad_de_06(RUTA_06) - ACCIONES_EXCLUIDAS_C3
    assert len(ACCIONES_DE_SEGURIDAD) == 17


def test_texto_de_cada_accion() -> None:
    assert set(TEXTOS) == set(Accion)
    assert texto_de("empresa.creada") == "Creó la empresa"
    assert texto_de("accion.desconocida") == "accion.desconocida"
```

`apps/api/pruebas/unitarias/test_campos_cambiados.py`:

```python
ID = UUID("00000000-0000-4000-8000-000000000001")


@pytest.mark.criterio("RF-BD-021.CA3", "RF-SEG-023.CA4", "RF-PLAT-100.CA1")
def test_solo_los_campos_que_cambiaron_mas_el_id() -> None:
    assert campos_cambiados({"id": ID, "nombre": "Casa matriz", "codigo": "CM"}, {"id": ID, "nombre": "Local Centro", "codigo": "CM"}, ID) == (
        {"id": str(ID), "nombre": "Casa matriz"}, {"id": str(ID), "nombre": "Local Centro"})
    assert campos_cambiados(None, {"nombre": "Local Centro", "codigo": "CM"}, ID) == (None, {"id": str(ID), "nombre": "Local Centro", "codigo": "CM"})
    assert campos_cambiados({"nombre": "Casa matriz"}, None, ID) == ({"id": str(ID), "nombre": "Casa matriz"}, None)
    assert campos_cambiados({"rol": "comprador"}, {"rol": "comprador"}, ID) == ({"id": str(ID)}, {"id": str(ID)})
    assert campos_cambiados(None, None, ID) == (None, None)


def test_valores_a_json() -> None:
    valor = {"en": datetime(2026, 7, 1, 12, 0, 30, 500, tzinfo=UTC), "fecha": date(2026, 7, 1), "monto": Decimal("2.50"),
             "n": Decimal("3"), "ids": [ID]}
    assert a_json(valor) == {"en": "2026-07-01T08:00:30-04:00", "fecha": "2026-07-01", "monto": 2.5, "n": 3, "ids": [str(ID)]}


@pytest.mark.criterio("RF-BD-021.CA3", "RF-SEG-023.CA4", "RF-PLAT-100.CA2")
@pytest.mark.parametrize("datos", [{"contrasena": "x"}, {"token": "x"}, {"token_hash": "ab12"}, {"secreto": "x"},
                                   {"cuenta": {"token_reenvio": "x"}}, {"contacto": "ana@abasto.test"}])
def test_rechaza_datos_prohibidos(datos: dict[str, object]) -> None:
    with pytest.raises(DatoProhibidoEnAuditoria):
        validar_sin_datos_prohibidos(datos)
```

`apps/api/pruebas/calidad/test_reglas_de_auditoria_y_vigencia.py`:

```python
@pytest.mark.criterio("RF-BD-020.CA3")
def test_nadie_reimplementa_la_vigencia(tmp_path: Path) -> None:
    assert reimplementaciones_de_vigencia(RAIZ_REPO / "apps/api/src/abasto_api") == []
    assert reimplementaciones_de_vigencia(RAIZ_REPO / "apps/api/pruebas", excluir=("calidad/test_reglas_de_auditoria_y_vigencia.py",)) == []
    (tmp_path / "x.py").write_text('q = "SELECT valor FROM abasto.configuracion_plataforma ORDER BY vigente_desde DESC"\n')
    assert reimplementaciones_de_vigencia(tmp_path) == [("x.py", 1)]


@pytest.mark.criterio("RF-BD-021.CA2")
def test_un_solo_escritor_de_auditoria() -> None:
    assert inserciones_en_auditoria(RAIZ_REPO / "apps/api/src") == ["abasto_api/auditoria/registro.py"]


@pytest.mark.criterio("RF-SEG-023.CA2")
def test_registro_sin_savepoint() -> None:
    fuente = (RAIZ_REPO / "apps/api/src/abasto_api/auditoria/registro.py").read_text(encoding="utf-8")
    assert "begin_nested" not in fuente and "SAVEPOINT" not in fuente.upper()
```

`apps/api/pruebas/migraciones/test_migracion_datos_auditada.py`:

```python
@pytest.mark.bd
@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-BD-028.CA3")
def test_siembra_avisos_refresco(conexion_migrada) -> None:
    assert valores_vigentes(conexion_migrada)["avisos_refresco_segundos"] == 60
    assert valores_configuracion_semilla()["avisos_refresco_segundos"] == 60


@pytest.mark.bd
@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-BD-028.CA3", "RF-BD-021.CA7")
def test_revision_de_datos_escribe_su_auditoria(conexion_migrada) -> None:
    rev = revision_por_slug("datos_avisos_refresco")
    assert conexion_migrada.execute(
        "SELECT empresa_id, actor_usuario_id, actor_tipo, entidad, entidad_id, detalle, traza_id, canal FROM abasto.auditoria "
        "WHERE accion = 'mantencion.migracion_datos' AND detalle->>'revision' = %s", (rev,)
    ).fetchall() == [(None, None, "sistema", "configuracion_plataforma", None, {"revision": rev, "filas": 1}, rev, "script")]


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-028.CA3", "RF-BD-029.CA3")
def test_sembrar_configuracion_dos_veces_no_inserta(base_desechable) -> None:
    with create_engine(url_sqlalchemy(base_desechable.migraciones)).begin() as conexion:
        assert sembrar_configuracion(conexion, CARPETA_B1_AVISOS, VIGENTE_DESDE_B1) == 0


@pytest.mark.criterio("RF-BD-028.CA3")
def test_revisiones_de_datos_auditan(tmp_path: Path) -> None:
    assert revisiones_de_datos_sin_auditoria(RUTA_MIGRACIONES / "versions", REVISIONES_DE_DATOS_ANTERIORES_A_LA_AUDITORIA) == []
    (tmp_path / "20261102_1300_abc123_datos_demo.py").write_text("def upgrade():\n    insertar_si_no_existe(op.get_bind(), 'plan', [])\n")
    assert revisiones_de_datos_sin_auditoria(tmp_path, frozenset()) == ["20261102_1300_abc123_datos_demo.py"]


@pytest.mark.criterio("RF-BD-028.CA3")
def test_lotes() -> None:
    assert [list(lote) for lote in lotes([1, 2, 3, 4, 5], 2)] == [[1, 2], [3, 4], [5]]
```

En `apps/api/pruebas/aislamiento/test_estructura.py`:

```python
@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA3")
def test_empresa_id_mal_definida_admite_nulos_solo_en_auditoria_clave_idempotencia_y_envio_correo(conexion_desechable) -> None:
    # Reemplaza la prueba de B0: `auditoria`, `clave_idempotencia` y `envio_correo` ya existen con `empresa_id` nulo.
    conexion_desechable.execute("CREATE TABLE abasto.otra (empresa_id uuid REFERENCES abasto.empresa (id))")
    assert pares(empresa_id_mal_definida(conexion_desechable)) == [("empresa_id_nulo", "abasto.otra")]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA1")
def test_politicas_de_empresa_faltantes_usa_las_de_la_especificacion_en_las_tablas_esp(conexion_desechable) -> None:
    conexion_desechable.execute("DROP POLICY clave_idempotencia_usuario ON abasto.clave_idempotencia")
    assert politicas_de_empresa_faltantes(conexion_desechable) == [
        Hallazgo("politica_faltante", "abasto.clave_idempotencia.clave_idempotencia_usuario", "la tabla no la tiene")]


@pytest.mark.criterio("RF-PRU-001.CA7")
def test_ids_externos_solo_el_id_del_proveedor_de_correo() -> None:
    # Reemplaza a `test_ids_externos_parte_sin_filas`.
    lineas = [l for l in LISTA_EXTERNOS.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    assert [l.split("\t")[0] for l in lineas] == ["envio_correo.proveedor_mensaje_id"] and all("\t" in l for l in lineas)
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/auditoria apps/api/pruebas/unitarias/test_acciones.py apps/api/pruebas/unitarias/test_campos_cambiados.py apps/api/pruebas/calidad/test_reglas_de_auditoria_y_vigencia.py apps/api/pruebas/migraciones/test_migracion_datos_auditada.py -v`
Expected: errores de colección `ModuleNotFoundError: No module named 'abasto_api.auditoria'`.

Run: `uv run pytest apps/api/pruebas/auditoria/test_registro.py -k "contexto_guarda or soporte_vigente_en_plataforma" -v` después de crear solo `acciones.py` y `registro.py` vacíos con sus nombres.
Expected: `2 passed`. Si `test_contexto_guarda_actor_y_solicitud` falla, la Tarea 2 usó otras variables: se toman las suyas en `registrar_auditoria` y se corrige la decisión de esta tarea. Si `test_soporte_vigente_en_plataforma` falla, el Step 4 aplica la rama (c) de la decisión.

- [ ] **Step 3: Corregir los capítulos**

- 00 §8.6: fila `| \`avisos_refresco_segundos\` | Cada cuánto la web vuelve a pedir el número de avisos no leídos de la campana | 60 [PROPUESTA] | segundos | P | 01 RF-PLAT-110.CA1 |` y, en `purga_lote_filas`, "Filas por lote en las purgas de retención y en las migraciones de datos" con "07 RF-BD-028.CA3" en la última columna.
- 01 RF-PLAT-110.CA1: "(frecuencia fijada por 06)" pasa a "(cada `avisos_refresco_segundos`, 00 §8.6; D26 del plan B1)".
- 06 RF-SEG-023.CA6: `sesiones.revocadas` pasa a `usuario.sesiones_revocadas`. 06 RF-PRU-001.CA3: "(salvo en `auditoria`, `clave_idempotencia` y `envio_correo`, 07 RF-BD-031)".
- 07 RF-BD-006.CA6: agrega "y, en cualquier contexto sin acceso de soporte, insertable con `empresa_id` nulo si `entidad = 'usuario'` y `entidad_id = app.usuario_actual()` (acciones de cuenta, 01 RF-PLAT-100.CA4); esas filas se leen solo en contexto de plataforma".
- 07 §3.3.5: la fila `notificacion` dice "más una permisiva de plataforma con `app.es_plataforma()` y `usuario_id = app.usuario_actual()`". El bloque "Texto de las políticas Esp (normativa)" recibe, en SQL, exactamente las políticas `auditoria_*`, `notificacion_plataforma`, `clave_idempotencia_usuario` y `envio_correo_plataforma` del Step 4 (la Tarea 6 compara `pg_policies` con ese texto).
- 07 RF-BD-020: bloque "Especificación (normativa)" con los cuerpos de `app.prohibir_cambio`, `app.configuracion_vigente` y `app.plan_vigente` del Step 4 y la frase "rechaza también `TRUNCATE` (disparador por sentencia)" en CA1.

- [ ] **Step 4: Escribir la revisión `auditoria_avisos_idempotencia`**

Cada sentencia va escrita a mano y completa en `op.execute` (RF-BD-027.CA7), en este orden:

1. Solo si `test_soporte_vigente_en_plataforma` falló en el Step 2: `RESET ROLE`, `SET ROLE abasto_puerta`, `CREATE OR REPLACE FUNCTION app.soporte_vigente()` con el cuerpo de la Tarea 3 más la rama (c), y `SET ROLE abasto_owner`. El `downgrade` deja el cuerpo anterior.
2. `app.prohibir_cambio()`:

   ```sql
   CREATE FUNCTION app.prohibir_cambio() RETURNS trigger LANGUAGE plpgsql SET search_path = '' AS $$
   BEGIN
     IF TG_OP = 'DELETE' AND current_user = 'abasto_puerta' THEN
       RETURN OLD;
     END IF;
     RAISE EXCEPTION 'TABLA_SOLO_INSERCION' USING ERRCODE = 'P0001', DETAIL = TG_TABLE_NAME || ': ' || TG_OP;
   END $$;
   REVOKE EXECUTE ON FUNCTION app.prohibir_cambio() FROM PUBLIC;
   ```

   y, para `t` en `plan` y `configuracion_plataforma`: `CREATE TRIGGER <t>_prohibir_cambio BEFORE UPDATE OR DELETE ON abasto.<t> FOR EACH ROW EXECUTE FUNCTION app.prohibir_cambio()` y `CREATE TRIGGER <t>_prohibir_vaciado BEFORE TRUNCATE ON abasto.<t> FOR EACH STATEMENT EXECUTE FUNCTION app.prohibir_cambio()`.
3. `app.configuracion_vigente(p_clave text) RETURNS jsonb` (`SELECT c.valor FROM abasto.configuracion_plataforma c WHERE c.clave = p_clave AND c.vigente_desde <= now() ORDER BY c.vigente_desde DESC LIMIT 1`) y `app.plan_vigente(p_codigo text) RETURNS SETOF abasto.plan ROWS 1` (lo mismo sobre `abasto.plan` con `p.codigo = p_codigo`), ambas `LANGUAGE sql STABLE SET search_path = ''`, con `REVOKE EXECUTE ... FROM PUBLIC` y `GRANT EXECUTE ... TO abasto_api, abasto_worker`.
4. `abasto.auditoria`: `id uuid NOT NULL DEFAULT gen_random_uuid()`, `empresa_id uuid DEFAULT app.empresa_actual()`, `instante timestamptz NOT NULL DEFAULT now()`, `actor_usuario_id uuid`, `actor_tipo text NOT NULL`, `acceso_soporte_id uuid`, `accion text NOT NULL`, `entidad text NOT NULL`, `entidad_id uuid`, `antes jsonb`, `despues jsonb`, `detalle jsonb`, `traza_id text`, `canal text NOT NULL`; `pk_auditoria`; FK `empresa_id → abasto.empresa (id)`, `actor_usuario_id → abasto.usuario (id)` y `(empresa_id, acceso_soporte_id) → abasto.acceso_soporte (empresa_id, id) MATCH SIMPLE`; CHECK `actor_tipo IN ('usuario', 'super_admin', 'sistema', 'abastin')`, `canal IN ('web', 'trabajador', 'script')`, `accion ~ '^[a-z][a-z0-9_]*\.[a-z0-9_]+$'` y `actor_tipo <> 'sistema' OR actor_usuario_id IS NULL`; índices `(empresa_id, instante DESC)`, `(empresa_id, entidad, entidad_id)` y `(actor_usuario_id, instante DESC)`; `ENABLE` y `FORCE ROW LEVEL SECURITY`; `GRANT SELECT, INSERT` a `abasto_api` y `abasto_worker`; los dos disparadores de `app.prohibir_cambio`; y estas políticas:

   ```sql
   CREATE POLICY auditoria_empresa ON abasto.auditoria FOR ALL TO abasto_api, abasto_worker
     USING (empresa_id = (SELECT app.empresa_actual())) WITH CHECK (empresa_id = (SELECT app.empresa_actual()));
   CREATE POLICY auditoria_plataforma ON abasto.auditoria FOR ALL TO abasto_api, abasto_worker
     USING (empresa_id IS NULL AND (SELECT app.es_plataforma()))
     WITH CHECK (empresa_id IS NULL AND (SELECT app.es_plataforma()));
   CREATE POLICY auditoria_cuenta ON abasto.auditoria FOR INSERT TO abasto_api, abasto_worker
     WITH CHECK (empresa_id IS NULL AND entidad = 'usuario' AND entidad_id = (SELECT app.usuario_actual())
                 AND (SELECT app.acceso_soporte_actual()) IS NULL);
   CREATE POLICY auditoria_soporte ON abasto.auditoria AS RESTRICTIVE FOR ALL TO abasto_api, abasto_worker
     USING ((SELECT app.soporte_vigente())) WITH CHECK ((SELECT app.soporte_vigente()));
   ```

5. `abasto.notificacion` ([T] [AI]): las columnas de `COLUMNAS["notificacion"]`, con `correo_intentos smallint NOT NULL DEFAULT 0` y `cantidad_agrupada integer NOT NULL DEFAULT 1`; FK `empresa_id → empresa (id)`, `usuario_id → usuario (id)` y `creado_por → usuario (id)`; `UNIQUE (empresa_id, id)`; CHECK `cantidad_agrupada >= 1`; único parcial `(empresa_id, usuario_id, evento, agrupacion_clave) WHERE agrupacion_clave IS NOT NULL`; índices `(empresa_id, usuario_id, leida_en, creado_en DESC)` y parcial `(creado_en) WHERE requiere_correo AND enviada_por_correo_en IS NULL`; RLS activada y forzada; las políticas `notificacion_empresa`, `notificacion_soporte`, `notificacion_soporte_borra` y `notificacion_usuario` con el texto exacto de 07 RF-BD-005 (E, Sp y U), más

   ```sql
   CREATE POLICY notificacion_plataforma ON abasto.notificacion FOR ALL TO abasto_api
     USING ((SELECT app.es_plataforma()) AND usuario_id = (SELECT app.usuario_actual()))
     WITH CHECK ((SELECT app.es_plataforma()) AND usuario_id = (SELECT app.usuario_actual()));
   ```

   y los grants `SELECT, INSERT, UPDATE (leida_en, texto, cantidad_agrupada)` a `abasto_api` y `SELECT, INSERT, UPDATE (leida_en, texto, cantidad_agrupada, enviada_por_correo_en, correo_intentos)` a `abasto_worker`.
6. `abasto.clave_idempotencia`: las columnas de `COLUMNAS["clave_idempotencia"]`, con `empresa_id DEFAULT app.empresa_actual()`, `creado_en DEFAULT now()` y `vence_en DEFAULT (now() + make_interval(hours => (app.configuracion_vigente('idempotencia_vigencia_horas'))::integer))`; FK `empresa_id → empresa (id)` y `usuario_id → usuario (id)`; `UNIQUE (usuario_id, clave)`; CHECK `estado IN ('en_curso', 'completada')`; índice `(vence_en)`; RLS activada y forzada; `GRANT SELECT, INSERT, UPDATE, DELETE` solo a `abasto_api`; y

   ```sql
   CREATE POLICY clave_idempotencia_usuario ON abasto.clave_idempotencia FOR ALL TO abasto_api
     USING (usuario_id = (SELECT app.usuario_actual()))
     WITH CHECK (usuario_id = (SELECT app.usuario_actual())
                 AND empresa_id IS NOT DISTINCT FROM (SELECT app.empresa_actual()));
   ```

7. `abasto.envio_correo` ([AE]): las columnas de `COLUMNAS["envio_correo"]`, con `empresa_id DEFAULT app.empresa_actual()`, `destinatario abasto.correo NOT NULL`, `intentos smallint NOT NULL DEFAULT 0` y el bloque [AE] de 07; FK `empresa_id → empresa (id)`, `creado_por` y `actualizado_por → usuario (id)`; CHECK `estado IN ('en_cola', 'enviado', 'rebotado', 'fallido', 'suprimido_en_pruebas')`; índices `(empresa_id, entidad, entidad_id)`, `(estado, creado_en)` y `(proveedor_mensaje_id)`; RLS activada y forzada; `envio_correo_empresa`, `envio_correo_soporte` y `envio_correo_soporte_borra` con el texto de 07 RF-BD-005, más `CREATE POLICY envio_correo_plataforma ON abasto.envio_correo FOR SELECT TO abasto_api, abasto_worker USING (empresa_id IS NULL AND (SELECT app.es_plataforma()))`; `GRANT SELECT` a `abasto_api` y `SELECT, INSERT, UPDATE` a `abasto_worker`; el disparador `BEFORE UPDATE` de `app.marcar_actualizacion` y el de `app.validar_transicion` con la entidad `envio_correo` (ya sembrada en `transicion_permitida`).

`downgrade` deshace en orden inverso: borra las cuatro tablas, los disparadores de `plan` y `configuracion_plataforma`, y las tres funciones. Los nombres de restricciones e índices salen de la convención de `Base.metadata`, para que `test_deriva` no marque diferencias.

- [ ] **Step 5: Escribir la revisión de datos y sus ayudantes**

En `migraciones/utiles.py`, `lotes`, `sembrar_configuracion` y `registrar_migracion_datos` de Interfaces; el tamaño de lote es `valores_configuracion_semilla()["purga_lote_filas"]`. La revisión `datos_avisos_refresco`:

```python
def upgrade() -> None:
    op.execute("RESET ROLE")  # abasto_migraciones (BYPASSRLS): con abasto_owner la RLS forzada rechazaría el INSERT
    try:
        insertadas = sembrar_configuracion(op.get_bind(), CARPETA_B1_AVISOS, VIGENTE_DESDE_B1)
        registrar_migracion_datos(op.get_bind(), revision, "configuracion_plataforma", insertadas)
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")


def downgrade() -> None:
    op.execute("ALTER TABLE abasto.configuracion_plataforma DISABLE TRIGGER configuracion_plataforma_prohibir_cambio")
    op.execute("RESET ROLE")
    try:
        op.execute(f"DELETE FROM abasto.configuracion_plataforma WHERE clave = 'avisos_refresco_segundos' AND vigente_desde = '{VIGENTE_DESDE_B1}'")
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")
    op.execute("ALTER TABLE abasto.configuracion_plataforma ENABLE TRIGGER configuracion_plataforma_prohibir_cambio")
```

La fila de auditoría de la subida se queda: es de solo inserción y se va con la tabla al bajar la revisión anterior.

- [ ] **Step 6: Escribir los modelos**

`Auditoria` y `Notificacion` con `{"info": {"modulo": "plataforma"}}` (07 §3.4.1), `ClaveIdempotencia` con `"tecnicas"` (§3.4.8) y `EnvioCorreo` con `"operacion"` (§3.4.9), cada uno con las columnas, tipos (`CORREO` de `modelos/tipos.py` en `destinatario`), CHECK, FK, únicos e índices del Step 4. `modelos/__init__.py` los importa.

- [ ] **Step 7: Escribir el catálogo de acciones y el registro**

`acciones.py`: los miembros de Accion salen de 01 §7.1, 06 RF-SEG-023.CA6 (ya corregida) y 07, sin `ACCIONES_EXCLUIDAS_C3`; `ACCIONES_DE_SEGURIDAD` son los 17 de 06; cada miembro tiene su texto en `TEXTOS`. `registro.py`:

- `validar_sin_datos_prohibidos` recorre mapas y secuencias; una clave cuyas palabras (`clave.split("_")`) tocan `PALABRAS_PROHIBIDAS`, o un texto con `contiene_correo`, lanza `DatoProhibidoEnAuditoria(f"La auditoría no guarda «{clave}»")` (nombra la clave, nunca el valor).
- `campos_cambiados` pasa todo por `a_json`, deja solo las claves cuyo valor difiere (todas, si uno de los lados es `None`) y agrega `"id": str(entidad_id)` a cada lado presente.
- `registrar_auditoria` valida que `accion` sea un `Accion`, que `entidad` cumpla `[a-z][a-z0-9_]*` y que `ip_origen` sea `None` o la acción esté en `ACCIONES_DE_SEGURIDAD` (si no, `ValueError("ip_origen solo va en las acciones de seguridad")`); valida `antes`, `despues` y `detalle`; suma `ip_origen` a `detalle`; y ejecuta, con parámetros enlazados, un solo `INSERT INTO abasto.auditoria (...) SELECT ...` que toma `CASE WHEN :sin_empresa THEN NULL ELSE app.empresa_actual() END`, `CASE WHEN c.actor_tipo = 'sistema' THEN NULL ELSE app.usuario_actual() END`, `c.actor_tipo`, `app.acceso_soporte_actual()`, `nullif(current_setting('app.solicitud_id', true), '')` y `CASE current_user WHEN 'abasto_api' THEN 'web' WHEN 'abasto_worker' THEN 'trabajador' ELSE 'script' END` desde `(SELECT nullif(current_setting('app.actor_tipo', true), '') AS actor_tipo) c`, y devuelve el `id` con `RETURNING`. No abre transacción ni `SAVEPOINT`: escribe en la de quien llama (RF-SEG-023.CA2).

`privacidad.contiene_correo` y `leer_claves_plataforma` con `SELECT n, app.configuracion_vigente(n) FROM unnest(CAST(:nombres AS text[])) AS n WHERE app.configuracion_vigente(n) IS NOT NULL`.

- [ ] **Step 8: Catálogo, matriz y listas**

- `matriz_grants.csv`: las filas de los grants del Step 4 (por ejemplo `abasto_api,abasto,auditoria,tabla,INSERT`, `abasto_worker,abasto,notificacion,tabla,UPDATE(correo_intentos)`, `abasto_api,app,plan_vigente(text),funcion,EXECUTE`).
- `campos_requeridos.txt`: `# 00 §5.1 (auditoria)` con `instante`, `actor_usuario_id`, `actor_tipo`, `acceso_soporte_id`, `accion`, `entidad`, `entidad_id`, `antes` y `despues`; `# 00 §5.1 (notificacion)` con `usuario_id`, `evento`, `entidad`, `entidad_id`, `texto`, `leida_en`, `enviada_por_correo_en`, `cantidad_agrupada`, `agrupacion_clave` y `requiere_correo`; `# 00 §5.1 (envio_correo)` con `plantilla`, `entidad`, `entidad_id`, `destinatario`, `estado`, `proveedor_mensaje_id`, `intentos` y `ultimo_error`; `# 07 §3.4.8 (clave_idempotencia)` con `usuario_id`, `clave`, `metodo`, `ruta`, `hash_cuerpo`, `estado`, `respuesta` y `vence_en`.
- `ids_externos.txt`: `envio_correo.proveedor_mensaje_id<TAB>Id del mensaje en el proveedor de correo (buzón local en B1, Resend después); no es la entidad proveedor (07 RF-BD-031)`.
- `docs/privacidad/inventario.md`: `clave_idempotencia.respuesta` (respuesta guardada de una petición; repetirla ante un reintento, 07 RF-API-005; `idempotencia_vigencia_horas`, 24 h, y la purga de B3), `envio_correo.destinatario` (correo de la persona que recibe; registrar el envío y su resultado; `retencion_envio_correo_meses`, 12) y `auditoria.detalle` (puede traer `ip_origen` en las acciones de seguridad; `retencion_auditoria_meses`, 24). Ajusta el párrafo: desde B1 hay datos de personas.
- `catalogo_bd.py`, `utiles_bd.py`, `utiles_especificacion.py`, `infra/ci/importaciones.py`, `infra/rutas.py` y `conftest.py`: lo de Interfaces.

- [ ] **Step 9: Ver que pasan**

Run: `uv run python -m infra.local.levantar && uv run pytest apps/api/pruebas/auditoria apps/api/pruebas/unitarias/test_acciones.py apps/api/pruebas/unitarias/test_campos_cambiados.py apps/api/pruebas/calidad/test_reglas_de_auditoria_y_vigencia.py apps/api/pruebas/migraciones/test_migracion_datos_auditada.py -v`
Expected: `... (base abasto, revisión <rev de datos_avisos_refresco>)` y `75 passed` (26 de solo inserción, 17 de tablas, 12 de registro, 4 de acciones, 8 de campos, 3 de reglas y 5 de la migración de datos).

Run: `uv run pytest && uv run python -m infra.ci.verificar_local`
Expected: la suite completa en verde (incluidas `test_estructura.py`, `test_roles_y_privilegios.py`, `test_deriva.py`, `test_siembra.py`, la ida y vuelta de `test_primera_revision.py` y las pruebas `objetos_rotos`) y `verificar_local` terminando con código 0.

- [ ] **Step 10: Commit**

```bash
git add apps/api/migraciones apps/api/src/abasto_api/auditoria apps/api/src/abasto_api/modelos apps/api/src/abasto_api/bd/adaptador.py apps/api/src/abasto_api/privacidad.py apps/api/pruebas infra/sql/matriz_grants.csv infra/sql/ids_externos.txt infra/ci/importaciones.py infra/rutas.py docs/privacidad/inventario.md docs/requerimientos/00-convenciones-y-glosario.md docs/requerimientos/01-plataforma-y-planes.md docs/requerimientos/06-arquitectura-seguridad-y-rnf.md docs/requerimientos/07-modelo-de-datos-y-api.md
git commit -m "feat(bd): auditoría de solo inserción, avisos, idempotencia y envíos de correo"
```
