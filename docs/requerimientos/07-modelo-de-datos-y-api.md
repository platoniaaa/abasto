# 07 · Modelo de datos y API

> Versión 3 · 01-11-2026 · Dueño: autor del capítulo 07 · Estado: corregido tras la segunda revisión independiente (consistencia con 00 v2 y con los capítulos 01 a 06), para revisión del editor jefe · Prefijos: BD (modelo de datos), API (API y trabajos en cola).

## 1. Alcance

**Qué cubre.** El modelo físico de todas las entidades de 00 §5 para la etapa 1: tablas, columnas, tipos, claves, unicidad, índices y política RLS de cada tabla. También las tablas de solo inserción y versionadas, cómo se guardan y se conservan las corridas del motor y sus resultados, la estructura del almacenamiento de archivos, la correspondencia entre Better Auth y el dominio, la estrategia de migraciones con Alembic, el contrato de la API REST (rutas, métodos, roles, límites del plan, campos principales, formato de error, paginación, idempotencia y control de concurrencia) y el contrato de los trabajos en cola entre la API y el trabajador.

**Qué no cubre**, y quién es dueño:

| Tema | Dueño |
|---|---|
| Reglas de negocio: qué se valida en una carga, cómo se calcula el sugerido, cuándo se aprueba una OC, qué dice Abastin | 01 a 05 |
| Permisos detallados por rol (aquí se aplica la vista de 00 §9 a cada ruta) | 01 |
| Técnica de autenticación, validación de la sesión entre la web y la API, 2FA de quien entra con Google | 06 |
| Tiempos, volúmenes, capacidad, esperas entre reintentos, frecuencia de las tareas periódicas, vigencia de las URL firmadas, límites de solicitudes por minuto | 06 |
| Exigencias legales del borrado y de los respaldos | 06 (la tabla única de plazos de conservación es 06 RF-SEG-031; §3.7.1 de este capítulo solo indica dónde aplica cada clave en el modelo físico, sin valores) |
| Ejecución de las pruebas de aislamiento y puertas de publicación (este capítulo define las comprobaciones de catálogo que esas pruebas usan) | 06 |
| Orden de construcción y bloques | 08 |

**En simple, para el fundador.**

- Todos los datos viven en una sola base Postgres. Cada fila de negocio dice a qué empresa pertenece (`empresa_id`), y la propia base se niega a mostrar o cambiar filas de otra empresa aunque el programa tenga un error. Eso es RLS (seguridad por fila).
- La empresa con la que trabajas la decide el servidor a partir de tu sesión. Ni la pantalla ni Abastin pueden elegirla.
- Nada importante se pisa: cada cambio de configuración del motor crea una versión nueva, la auditoría solo se agrega, cada archivo y cada cálculo quedan con su propio identificador, y lo nuevo reemplaza a lo viejo marcándolo, no borrándolo.
- Cada cálculo del motor se guarda completo y se publica de una sola vez: o ves el cálculo nuevo entero, o sigues viendo el anterior con su fecha.
- Los archivos que subes quedan en un almacenamiento privado, en una carpeta por empresa que solo el servidor puede abrir.
- La API es la puerta única a los datos: cada ruta dice quién puede usarla, qué plan necesita, qué recibe, qué responde y qué error da.
- Las acciones que no se deben repetir (subir un archivo, aprobar, enviar, recibir) llevan una clave para que un doble clic o un corte de red no las hagan dos veces.

## 2. Decisiones que aplica

| Decisión del fundador | Cómo se aplica aquí |
|---|---|
| Multiempresa desde el día 1, repositorio e infraestructura nuevos [ESP Producto] | `empresa_id` en toda tabla de negocio con RLS (RF-BD-005); nada del esquema del prototipo se copia; se toma solo su conocimiento (§2.1) |
| Enfoque A: una sola base Postgres compartida, cada empresa aislada con RLS por `empresa_id`; el servidor usa un usuario de base que no puede saltarse las reglas; pruebas de aislamiento en cada cambio [ESP Arquitectura] | RF-BD-003 a RF-BD-008 y comprobaciones de catálogo RNF-BD-002 |
| API en Python (FastAPI, SQLAlchemy 2, Pydantic v2, Alembic); trabajador con Procrastinate sobre psycopg 3; motor en Python con Polars; Postgres en Supabase Pro; almacenamiento privado; monorepo `apps/web`, `apps/api`, `packages/engine` [ESP Arquitectura] | Contrato de la API (§3.11 a §3.13), trabajos en cola (§3.14), migraciones (§3.9), estructura de archivos (§3.7) |
| Login con Better Auth (organizaciones, admin, 2FA) [ESP Arquitectura] | Correspondencia Better Auth ↔ dominio (RF-BD-026) |
| Abastin llama a la API de Claude solo desde el servidor; la empresa la fija el servidor antes de llamar al modelo; herramientas de solo lectura y de propuesta; nunca SQL libre; consumo medido por empresa [ESP Arquitectura] | Tablas de Abastin (RF-BD-017), rutas de Abastin (RF-API-015), contexto por transacción (RF-BD-004) |
| Auditoría de lo importante, respaldos diarios, Ley 21.719, borrado de la empresa a pedido [ESP Arquitectura] | Auditoría de solo inserción (RF-BD-021), datos personales mínimos (`cliente_ref` seudonimizado, RF-BD-012), soporte de datos al borrado (RF-BD-030, RF-API-023) |
| Archivo con errores no se usa y se explica fila por fila; cálculo fallido se reintenta y conserva el último resultado bueno [ESP Arquitectura]; [ESP Recorrido] | `carga_error` (RF-BD-012), publicación atómica de corridas (RF-BD-022), trabajos (RF-API-019, RF-API-020) |
| Límites y precios guardados como configuración, sin tocar código; quien pasa de Gratis a Pago conserva datos y configuración [ESP Planes] | `plan`, `plan_asignado`, `configuracion_plataforma` (RF-BD-010); el cambio de plan es una fila nueva de `plan_asignado`, no una copia de datos |
| Motor: configuración versionada, explicación paso a paso, ahorro con línea base congelada [ESP Motor] | `configuracion_motor` de solo inserción, `resultado_motor_explicacion`, `linea_base` inmutable al congelar (RF-BD-016, RF-BD-018) |
| Ambientes local, pruebas y producción; se une solo con todas las pruebas en verde [ESP Etapas] | Migraciones lineales y reversibles probadas en CI (RF-BD-027, RF-BD-028) |

### 2.1 Qué se conserva y qué se corrige del prototipo

Los detalles de esta tabla vienen de [PMD], que no fue revisado; cada uno se comprobó en el código del prototipo (ruta citada).

| Hallazgo en el prototipo | Evidencia comprobada | En Abasto |
|---|---|---|
| El identificador de empresa es un texto con un valor por defecto fijo, sin tabla de empresas ni clave foránea | A:models/sugerido.py:17; A:config.py:27 | `empresa_id uuid NOT NULL` con clave foránea a `empresa`; su valor por defecto sale del contexto de la transacción, que si falta deja el valor nulo y la inserción falla (RF-BD-004) |
| El correo es la clave primaria del usuario: un correo no puede estar en dos empresas | A:models/usuario.py:17 | `usuario.id` UUID; la relación con la empresa es `membresia` (RF-BD-010) |
| Las sucursales permitidas se guardan como JSON dentro de un texto, y un valor vacío o mal formado se lee como "ve todas" | A:models/usuario.py:23-25; A:services/auth.py:136-150 | Tabla `membresia_sucursal`; la variable de contexto exige `todas` explícito y lo vacío no muestra nada (RF-BD-004) |
| Once columnas físicas `stock_<sucursal>` en la tabla del sugerido | A:models/sugerido.py:115-128 | Tablas largas producto × sucursal; ninguna columna lleva el nombre de una sucursal, un proveedor o un mes (RF-BD-001.CA8) |
| La tabla del sugerido no tiene unicidad por producto × sucursal y dos cargas simultáneas dejaron filas dobles | A:services/excel_loader.py:24-33; A:models/sugerido.py:158-160 | `resultado_motor` único por (`corrida_id`, `producto_id`, `sucursal_id`) y publicación atómica (RF-BD-022) |
| Cada carga borra y reinserta la tabla completa, y los maestros se rearman desde la salida del motor | A:services/excel_loader.py:455-465 | Hechos versionados por `carga_id`; reemplazo marcado con `reemplazada_por_carga_id`; maestros propios (RF-BD-013) |
| La historia del sugerido vive en una foto aparte con retención de 60 días | A:config.py:94-100 | La historia es la propia tabla por `corrida_id`, con conservación explícita (RF-BD-023) |
| Esquema creado con `create_all` y más de 90 `ALTER TABLE ... IF NOT EXISTS` en cada arranque; los errores se distinguen por el texto del mensaje | A:db.py:60-72; A:db.py:219-245 | Alembic desde la primera versión; nunca migraciones al arrancar (RF-BD-027) |
| La ubicación de la bodega central se reconoce por un nombre fijo en el código | B:motor/parametros.py:9-11 | `sucursal.rol = 'bodega_central'` con a lo más una por empresa (RF-BD-010) |
| Bien resuelto y se conserva: configuración del modelo de solo inserción con historial y reversa | A:models/configuracion_modelo.py:1-12 | `configuracion_motor` de solo inserción con `revierte_a` (RF-BD-016) |
| Bien resuelto y se conserva: configuración versionada con unicidad (empresa, versión) y hash del JSON | A:models/fuente_dato.py:37-59 | Igual en `configuracion_motor` (`hash`, unicidad por versión) |
| Bien resuelto y se conserva: una sola solicitud viva por empresa garantizada por índice parcial | A:models/solicitud_actualizacion.py:55-69 | Índices únicos parciales para corridas en curso, solicitudes de plan, accesos de soporte y planes vigentes (RF-BD-010, RF-BD-016) |
| Bien resuelto y se conserva: auditoría con una foto de los datos para no depender de uniones | A:models/auditoria.py:36-46 | `auditoria.antes` y `auditoria.despues` (RF-BD-021) |

---

## 3. Requisitos funcionales

### 3.1 Convenciones físicas

#### RF-BD-001 · Tipos, nombres y columnas comunes del esquema

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** fija cómo se escriben físicamente las tablas: nombres de 00 §3.1, tipos de dominio para dinero, cantidades, fracciones y días, columnas comunes de autoría y versión de fila, y enumeraciones como texto con lista cerrada. Así todas las tablas se leen igual, y una prueba de catálogo detecta cualquier desvío antes de publicar.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe crear toda tabla de dominio en el esquema `abasto`, con nombre en singular y en snake_case de caracteres `[a-z0-9_]`, y una prueba de catálogo debe fallar si una tabla o columna del esquema `abasto` tiene otro carácter.
  2. **CA2 (ubicuo).** Toda tabla de §3.4 debe tener clave primaria `id uuid`, salvo las seis con clave compuesta o heredada que lista la especificación (`membresia_sucursal`, `linea_base_panel`, `correlativo`, `resumen_empresa`, `onboarding`, `resultado_motor_explicacion`); la API debe generar el UUID (versión 7 recomendada por orden de inserción, sin verificar en la versión de Python fijada) y la base debe tener `gen_random_uuid()` como valor por defecto de respaldo.
  3. **CA3 (ubicuo).** Toda columna cuyo nombre termine en `_clp` debe ser del dominio `monto_clp`; en `_dias_habiles` o `_dias_corridos`, del dominio `dias_habiles` o `integer` según la especificación; toda cantidad en unidades base, del dominio `cantidad`; toda fracción, del dominio `fraccion`. La prueba de catálogo debe fallar ante una columna `_clp` de otro tipo.
  4. **CA4 (si no deseado).** Si se inserta o actualiza una columna de enumeración con un valor fuera de su lista, entonces la base debe rechazar la operación con una violación de CHECK (SQLSTATE 23514).
  5. **CA5 (por evento).** Cuando se actualiza una fila de una tabla con columnas comunes de autoría, el trigger `app.marcar_actualizacion` debe fijar `actualizado_en = now()`, `actualizado_por = app.usuario_actual()` y sumar 1 a `revision`, aunque la sentencia no los mencione.
  6. **CA6 (ubicuo).** Toda unicidad de un código del cliente (`codigo`, `numero_externo`, `tipo_documento_origen`) debe ser un índice único parcial que incluya `empresa_id` y excluya las filas con `eliminado_en` no nulo cuando la tabla tiene borrado lógico.
  7. **CA7 (ubicuo).** Toda fecha de negocio debe ser `date` y todo instante `timestamptz` guardado en UTC; ninguna columna debe guardar una fecha o un período como texto.
  8. **CA8 (si no deseado).** Si una columna guarda una lista en un texto (JSON o separada por comas) o lleva en su nombre el nombre de una sucursal, un proveedor o un mes, entonces la prueba de catálogo debe fallar; las listas van en arreglos tipados (`uuid[]`, `text[]`, `smallint[]`) o en tablas hijas, y `jsonb` solo se permite en las columnas que la especificación marca como `jsonb`, cada una validada por un esquema Pydantic en la API o en el trabajador.
- **Fuentes:** [00 §3.1]; [00 §3.3]; [00 §3.5]; [00 §5] (columnas comunes); [PMD §1.4], [PMD §1.5], [PMD §1.7] comprobados en A:models/sugerido.py:115-128 y A:models/usuario.py:23-25; [PMD §2 puntos 2, 3, 8 y 9].
- **Relacionados:** RNF-BD-001; RNF-BD-002.

**Especificación de tipos (normativa).** Los dominios se crean en el esquema `abasto` en la primera migración:

| Dominio | Definición | Uso |
|---|---|---|
| `cantidad` | `numeric(14,4)` | Cantidades en unidades base, incluidas las fraccionables (metro, kilo). Puede ser negativa solo donde la especificación lo dice (stock físico, venta tal como llega) |
| `monto_clp` | `numeric(16,4)` | Montos y costos en CLP sin IVA. Se guardan con 4 decimales; la pantalla redondea según 00 §3.3 |
| `fraccion` | `numeric(7,6) CHECK (VALUE >= 0 AND VALUE <= 1)` | CSL, tolerancias, cortes acumulados, factores de pérdida |
| `dias_habiles` | `numeric(8,2) CHECK (VALUE >= 0)` | Plazos y ciclos medidos o configurados en días hábiles (la mediana puede tener ,5) |
| `dias_semana` | `smallint[] CHECK (VALUE <@ ARRAY[1,2,3,4,5,6,7]::smallint[])` | Días ISO: 1 = lunes … 7 = domingo |
| `rut` | `text CHECK (VALUE ~ '^[0-9]{7,8}-[0-9K]$')` | RUT sin puntos, con guion y dígito verificador en mayúscula. La API valida además el dígito (módulo 11) |
| `correo` | `text CHECK (VALUE = lower(VALUE) AND VALUE ~ '^[^@\s]+@[^@\s]+$')` | Correos en minúscula |

Las estadísticas internas del motor que no son cantidades a comprar (DD, σ, k, λ, ADI, CV², quiebres al año, cobertura) se guardan como `double precision`, tal como las calcula Polars.

**Bloques de columnas comunes** (la especificación de cada tabla los nombra entre corchetes):

| Bloque | Columnas |
|---|---|
| [T] Empresa | `empresa_id uuid NOT NULL DEFAULT app.empresa_actual()`, con clave foránea a `empresa(id)` y `UNIQUE (empresa_id, id)` para las claves foráneas compuestas (RF-BD-008). Sin contexto, el valor por defecto es nulo y la inserción falla (RF-BD-004.CA3). La tabla lleva además `ENABLE` y `FORCE ROW LEVEL SECURITY` (RF-BD-005) |
| [AE] Autoría editable | `creado_en timestamptz NOT NULL DEFAULT now()`, `creado_por uuid NULL DEFAULT app.usuario_actual()` (FK `usuario`), `actualizado_en timestamptz NOT NULL DEFAULT now()`, `actualizado_por uuid NULL`, `revision integer NOT NULL DEFAULT 1`. `creado_por` nulo significa "sistema" |
| [AI] Autoría de solo inserción | `creado_en timestamptz NOT NULL DEFAULT now()`, `creado_por uuid NULL DEFAULT app.usuario_actual()` |
| [BL] Borrado lógico | `eliminado_en timestamptz NULL`. La API nunca hace `DELETE` sobre estas tablas: fija `eliminado_en` |

**Enumeraciones.** Cada una es `text NOT NULL` (o `NULL` si la especificación lo dice) con `CHECK (col IN (...))`. No se usan tipos `ENUM` de Postgres, para que agregar un valor sea una migración simple de una restricción.

**Cómo leer las tablas de especificación.** Columnas: nombre, tipo (dominio o tipo Postgres), "Nulo" (sí o no) y regla. "FK" significa clave foránea compuesta con `empresa_id` cuando ambas tablas llevan [T] (RF-BD-008). "Índices" lista los índices además de la clave primaria y de las unicidades. "RLS" usa los códigos de §3.3.5.

#### RF-BD-002 · Transiciones de estado validadas por la base

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** las máquinas de estado de 00 §6 se guardan como datos en `transicion_permitida`, y un trigger rechaza cualquier cambio de `estado` que no esté en la lista, venga de la API o del trabajador. Quién puede hacer cada transición lo sigue controlando la API (01 y 04); la base garantiza que nunca exista un estado imposible.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La migración de datos de referencia debe sembrar en `transicion_permitida` todas las transiciones de 00 §6.1 a §6.8 y las de las máquinas que definen sus dueños fuera de 00 (todas están ya en 00 §6.8: `onboarding`, `pregunta_caso`, `episodio_sugerencia`, `envio_correo`, `exportacion`, `cambio_correo`, `linea_base` hacia `descartada` y `alerta_plataforma` atendida por el sistema; y en 00 §6.3, `recibida → rechazada`), incluidas las de creación, con `desde = '_nueva'`.
  2. **CA2 (si no deseado).** Si una sentencia `UPDATE` cambia la columna `estado` de una tabla con máquina de estados a un par (desde, hacia) que no está en `transicion_permitida` para esa entidad, entonces el trigger `app.validar_transicion` debe abortar la sentencia con SQLSTATE `P0001` y mensaje `TRANSICION_NO_PERMITIDA`, y la API debe responder 409 con ese código (RF-API-003).
  3. **CA3 (si no deseado).** Si se inserta una fila con un estado inicial que no figura como `_nueva → estado` para esa entidad, entonces la base debe rechazar la inserción con el mismo error.
  4. **CA4 (ubicuo).** Una prueba automática debe recorrer, para cada entidad con máquina de estados, todos los pares (desde, hacia) posibles de su enumeración, y comprobar que la base acepta exactamente los listados y rechaza el resto.
  5. **CA5 (ubicuo).** Un `UPDATE` que deja `estado` igual no debe pasar por la validación de transición.

  **`app.validar_transicion()` (normativa).** Disparador genérico `BEFORE INSERT OR UPDATE OF estado`, `SECURITY INVOKER`; la entidad es el nombre de la tabla (`TG_TABLE_NAME`); el CHECK de la enumeración se llama `ck_<tabla>_estado_valido` (decisión T2-8 del plan B1). Cada tabla con máquina lleva el disparador `<tabla>_validar_transicion` y ese CHECK, con exactamente los estados de su máquina; una regla de catálogo lo exige.
- **Fuentes:** [00 §6] ("una transición no listada está prohibida, y la API debe rechazarla").
- **Relacionados:** tabla `transicion_permitida` (§3.4.8; aceptada como tabla técnica en 00 §5); tablas con estado: `empresa`, `membresia`, `invitacion`, `solicitud_plan_pago`, `acceso_soporte`, `alerta_plataforma`, `carga_archivo` (incluidas `recibida → rechazada` y el descarte desde `esperando_mapeo` por un Comprador, 00 §6.3), `orden_compra`, `traslado`, `corrida_motor`, `ajuste_manual`, `propuesta`, `conversacion`, `linea_base` (incluida `en_sombra → descartada`), `onboarding` (con `no_aplica → en_curso` solo desde el formulario común: la fila de `transicion_permitida` lleva `canal = 'formulario'`), `pregunta_caso`, `episodio_sugerencia`, `cambio_correo`, y `alerta_plataforma` también por el sistema. `envio_correo` y `exportacion` siguen las máquinas de 00 §6.8 y se siembran igual; `respaldo_ejecucion` y `clave_idempotencia` (`en_curso`, `completada`) tienen estado técnico y no pasan por este trigger (plan B1, Tarea 4).

### 3.2 Esquemas, roles y contexto

#### RF-BD-003 · Esquemas y roles de base sin bypass

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** separa los objetos en esquemas y crea un rol de base por pieza, con el mínimo de permisos. Ningún rol que use un proceso en ejecución es dueño de las tablas ni puede saltarse RLS. Como las tablas tienen RLS forzada, ni el dueño las ve sin políticas: solo las migraciones, el respaldo y las funciones de puerta usan roles con bypass, y ningún proceso en ejecución se conecta con ellos.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La base debe tener los esquemas `abasto` (tablas, vistas y dominios del dominio), `app` (funciones de contexto y de puerta), `better_auth` (tablas de Better Auth) y el esquema de Procrastinate (`procrastinate`, o `public` si la versión fijada no admite otro esquema, sin verificar).
  2. **CA2 (ubicuo).** Los objetos de los esquemas anteriores deben pertenecer a `abasto_owner` (`NOLOGIN`, `NOBYPASSRLS`); las migraciones deben ejecutarse con `abasto_migraciones` (`LOGIN`, `BYPASSRLS`, miembro de `abasto_owner`); el respaldo, con `abasto_respaldo` (`BYPASSRLS`, solo lectura, 06); y las funciones de §3.3.4, que son las únicas que saltan RLS en ejecución, deben pertenecer a `abasto_puerta` (`NOLOGIN`, `BYPASSRLS`, sin ser dueño de tablas, con privilegios solo sobre las tablas que cada función lee o borra). Ningún proceso de la API, el trabajador o la web debe conectarse con `abasto_migraciones`, `abasto_respaldo` ni `abasto_owner`.
  3. **CA3 (ubicuo).** Los roles `abasto_api` (API), `abasto_worker` (trabajador) y `abasto_auth` (Better Auth en la web) deben tener `NOSUPERUSER`, `NOBYPASSRLS`, `NOCREATEROLE`, `NOCREATEDB` y no ser dueños de ningún objeto.
  4. **CA4 (por evento).** Cuando arranca la API o el trabajador, el proceso debe consultar `current_user`, `pg_roles.rolbypassrls` y la propiedad de las tablas de `abasto`, y debe negarse a arrancar (registrando el error en el monitoreo) si el rol no es el esperado, tiene bypass o es dueño de alguna tabla.
  5. **CA5 (ubicuo).** `abasto_api` y `abasto_worker` no deben tener ningún privilegio sobre el esquema `better_auth`; `abasto_auth` no debe tener ningún privilegio sobre `abasto` ni `app`.
  6. **CA6 (ubicuo).** Los roles que Supabase crea para su API de datos (`anon`, `authenticated`) no deben tener privilegios sobre `abasto`, `app`, `better_auth` ni el esquema de Procrastinate, y esos esquemas no deben estar expuestos en la API de datos de Supabase.
  7. **CA7 (ubicuo).** `abasto_worker` debe ser el único rol con `INSERT`, `UPDATE` y `DELETE` sobre `resultado_motor`, `resultado_motor_explicacion`, `resultado_traslado`, `plazo_medido`, `clasificacion`, `indicador`, `episodio_sugerencia`, `resumen_empresa` y sus tablas hijas (`resumen_empresa_carga`, `resumen_empresa_ultima_carga`, `resumen_empresa_corrida`, `resumen_empresa_ia`); `abasto_api` solo debe tener `SELECT` sobre ellas, más `INSERT` en `resumen_empresa` (al crear la empresa) y `UPDATE` de sus columnas `ia_mes` e `ia_costo_usd_mes` (al registrar consumo de IA).
  8. **CA8 (ubicuo).** Una prueba de catálogo debe listar los privilegios de cada rol (`abasto_owner`, `abasto_migraciones`, `abasto_puerta`, `abasto_api`, `abasto_worker`, `abasto_auth` y `abasto_respaldo`) y fallar ante cualquier privilegio que no figure en la matriz de grants de la migración vigente. La RLS de todas las tablas de `abasto` debe estar activada y forzada (`FORCE ROW LEVEL SECURITY`).
- **Fuentes:** [ESP Arquitectura] ("el servidor usa un usuario de base que no puede saltarse esas reglas"); 06 RF-SEG-002 (`abasto_migraciones` y `abasto_respaldo` con bypass, fuera de la aplicación); [PMD §2 punto 4]; [PMD §1.7] (credenciales compartidas del prototipo, comprobado en A:config.py:25-29).
- **Relacionados:** RF-BD-005; RNF-BD-002; 06 (conexión, pooler y secretos). Los nombres de esquemas y roles son los únicos de 00 §3.1 y de 06 RF-SEG-002 (`abasto_owner`, `abasto_migraciones`, `abasto_puerta`, `abasto_api`, `abasto_worker`, `abasto_auth`, `abasto_respaldo`).

#### RF-BD-004 · Contexto de empresa fijado en cada transacción

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada transacción de la API y del trabajador parte fijando el contrato C7 en variables locales de la transacción, con una sola función. Las políticas RLS y los valores por defecto leen esas variables. Si falta el contexto, no se ve ni se escribe ninguna fila de empresa.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La API y el trabajador deben ejecutar `app.fijar_contexto(p_empresa_id, p_usuario_id, p_rol, p_sucursal_ids, p_acceso_soporte_id, p_es_plataforma, p_actor_tipo, p_solicitud_id)` (`p_actor_tipo`: `usuario`, `super_admin`, `sistema` o `abastin`, que usa la auditoría; `p_solicitud_id`: id de la petición o del trabajo, para la traza) como primera sentencia de cada transacción, con valores tomados solo de C7 (sesión) o del trabajo en cola, nunca del cuerpo, la ruta o los parámetros de la solicitud.
  2. **CA2 (ubicuo).** `app.fijar_contexto` debe guardar los valores con `set_config(..., true)` (locales de la transacción), de modo que en la transacción siguiente de la misma conexión `current_setting('app.empresa_id', true)` devuelva vacío.
  3. **CA3 (si no deseado).** Si una transacción consulta una tabla con [T] sin haber fijado el contexto, entonces la consulta debe devolver 0 filas y toda inserción debe fallar por `empresa_id` nulo.
  4. **CA4 (si no deseado).** Si `p_es_plataforma` es verdadero y `p_empresa_id` no es nulo; si `p_rol` es `soporte_lectura` o `soporte_escritura` y `p_acceso_soporte_id` es nulo; si `app.es_super_admin(p_usuario_id)` es verdadero, `p_empresa_id` no es nulo y `p_rol` no es `soporte_lectura`, `soporte_escritura` ni `sistema` (este último solo en las operaciones de CA7 y en los trabajos de CA6); o si `p_rol` no es uno de `administrador`, `comprador`, `encargado_sucursal`, `soporte_lectura`, `soporte_escritura`, `sistema`, `plataforma`, `usuario` (este último solo sin empresa: sesión de un usuario que aún no entra a una empresa), entonces `app.fijar_contexto` debe abortar con SQLSTATE `P0001` y mensaje `CONTEXTO_INVALIDO`.
  5. **CA5 (ubicuo).** `p_sucursal_ids` debe ser el texto `todas` para Administrador, Comprador, soporte, sistema y plataforma, y la lista de las sucursales de `membresia_sucursal` para el Encargado; una lista vacía no debe dar acceso a ninguna sucursal.
  6. **CA6 (por evento).** Cuando el trabajador toma un trabajo de una empresa, debe fijar el contexto con la `empresa_id` del trabajo, rol `sistema`, sucursales `todas`, `p_actor_tipo = 'sistema'`, `p_solicitud_id` = id del trabajo y `usuario_id` igual a quien lo disparó (o nulo). Si el trabajo entrega algo a quien lo pidió o carga datos a su nombre (`documentos.exportar`, `cargas.procesar`), debe usar en cambio el rol y las sucursales vigentes de la membresía de esa persona, releídos al empezar, y si quien lo pidió es el super-admin con acceso de soporte, el rol `soporte_escritura` con su `acceso_soporte_id` (06 RF-SEG-005.CA1).
  7. **CA7 (opcional).** Donde una operación de la API necesite crear la empresa o entrar a una empresa sin membresía previa (registro, alta asistida, aceptar una invitación), la API debe volver a llamar a `app.fijar_contexto` dentro de la misma transacción con rol `sistema` y la `empresa_id` resuelta en el servidor, y esas tres operaciones deben ser las únicas que cambian de contexto a mitad de una transacción.
- **Fuentes:** [ESP Arquitectura]; [00 §10.2 C7]; [PMD §2 punto 4]; [PMD §1.1] comprobado en A:config.py:25-29.
- **Relacionados:** RF-API-002; funciones de §3.3.4.

**`app.fijar_contexto` (normativa).** `app.fijar_contexto(p_empresa_id uuid, p_usuario_id uuid, p_rol text, p_sucursal_ids text, p_acceso_soporte_id uuid, p_es_plataforma boolean, p_actor_tipo text, p_solicitud_id text) RETURNS void`, `plpgsql VOLATILE SECURITY INVOKER`, con `SET search_path = ''`. Guarda las variables locales de la transacción `app.empresa_id`, `app.usuario_id`, `app.rol`, `app.sucursal_ids`, `app.acceso_soporte_id`, `app.es_plataforma` (`si` o vacío), `app.actor_tipo` y `app.solicitud_id`. `p_sucursal_ids` es `todas` o un arreglo `{uuid,…}` (`{}` no da acceso a ninguna sucursal). Aborta con `P0001` y `CONTEXTO_INVALIDO` (el `DETAIL` nombra la regla, nunca un valor) cuando: el rol es nulo o no es uno de los ocho de CA4; `p_es_plataforma` es nulo o es verdadero con empresa (CA4); el rol es `plataforma` sin `p_es_plataforma`, o `p_es_plataforma` va con un rol que no es `plataforma` ni `sistema` (decisión del plan B1, Tarea 2, T2-5); un rol de soporte va sin `p_acceso_soporte_id` (CA4), o ese acceso va con un rol que no es de soporte (T2-5); el rol `usuario` trae empresa (CA4); un rol de empresa no la trae, o `sistema` no trae empresa ni `p_es_plataforma` (T2-5); `p_empresa_id` no es nulo, `app.es_super_admin(p_usuario_id)` es verdadero y el rol no es `soporte_lectura`, `soporte_escritura` ni `sistema` (CA4); `p_actor_tipo` no es `usuario`, `super_admin`, `sistema` ni `abastin`, o `p_solicitud_id` es nulo o vacío (T2-5); y las sucursales (CA5 y T2-5) son nulas, son `todas` para el `encargado_sucursal`, son una lista para otro rol, o la lista no se convierte a `uuid[]`, tiene más de una dimensión o trae un nulo. `CONTEXTO_INVALIDO` es un error de programación del servidor: responde 500 `ERROR_INTERNO` con alerta y no entra al catálogo de errores de la API (T2-12).

**Especificación de las funciones de contexto (normativa).** Todas en el esquema `app`, `LANGUAGE sql STABLE`, `SET search_path = ''`:

| Función | Devuelve |
|---|---|
| `app.empresa_actual()` | `nullif(current_setting('app.empresa_id', true), '')::uuid` |
| `app.usuario_actual()` | `nullif(current_setting('app.usuario_id', true), '')::uuid` |
| `app.rol_actual()` | `coalesce(nullif(current_setting('app.rol', true), ''), 'ninguno')` |
| `app.es_plataforma()` | `coalesce(current_setting('app.es_plataforma', true) = 'si', false)`. Cambio de la Tarea 3 del plan B0 (`docs/plan/2026-11-01-b0-cimientos.md`), aprobado por el controlador del plan: el cuerpo anterior, `current_setting('app.es_plataforma', true) = 'si'`, devuelve nulo en una sesión que nunca fijó la variable (`current_setting(..., true)` da nulo), y la prueba de la Tarea 3 exige `false`. Úsala solo en positivo (`USING (app.es_plataforma())`): con `NOT app.es_plataforma()` o `app.es_plataforma() = false`, una sesión sin contexto pasa de nulo (que niega el acceso) a `true` (que lo permite); hoy ningún capítulo la usa así |
| `app.acceso_soporte_actual()` | `nullif(current_setting('app.acceso_soporte_id', true), '')::uuid` |
| `app.sucursal_permitida(p uuid)` | `true` si `app.sucursal_ids = 'todas'`; `false` si `p` es nulo y no es `todas`; si no, `p = ANY(app.sucursal_ids::uuid[])` |
| `app.puede_escribir()` | `app.rol_actual() <> 'soporte_lectura'` |
| `app.soporte_vigente()` | `true` solo si (c) el contexto es de plataforma (`app.es_plataforma()`, que por RF-BD-004.CA4 ya trae `empresa_id` nulo; plan B1, Tarea 3, decisión 3a); o (a) el contexto no trae acceso de soporte y, además, su usuario no es super-admin o su rol es `sistema` (RF-BD-004.CA4); o (b) el contexto trae `acceso_soporte_id`, su usuario es super-admin y el acceso existe en `abasto.acceso_soporte` con la `empresa_id` del contexto, `estado = 'autorizado'`, `vence_en > clock_timestamp()` (hora de la sentencia, no de inicio de la transacción), un `autorizado_por` que tiene una `membresia` `activa` de rol `administrador` en esa empresa y, si el rol del contexto es `soporte_escritura`, `alcance = 'lectura_escritura'` (plan B1, Tarea 3, decisión 3b: `app.puede_escribir()` solo mira el rol). En cualquier otro caso, `false`. Así, un super-admin con contexto de empresa y rol de empresa (por un error de la API) no ve ninguna fila, y en plataforma las permisivas Pl y Pl-L de RF-BD-006.CA3 no quedan anuladas por la restrictiva Sp (la permisiva E sigue sin dar filas, porque `empresa_id` es nulo: RF-BD-006.CA7). Es `SECURITY DEFINER` y `VOLATILE` (§3.3.4) |

### 3.3 Aislamiento entre empresas

#### RF-BD-005 · Patrón RLS de las tablas de empresa

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** toda tabla con [T] lleva el mismo conjunto de políticas: una permisiva que limita a la empresa del contexto y dos restrictivas que aplican el acceso de soporte (vigencia y solo lectura). Las tablas con sucursal suman una restrictiva por sucursal para el Encargado, y las tablas hijas una que exige ver al padre. Los permisos por rol dentro de la empresa los controla la API (01); la base garantiza el aislamiento entre empresas, el alcance por sucursal y el solo lectura del soporte.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Toda tabla del esquema `abasto` con columna `empresa_id` debe tener RLS activada y forzada (`ENABLE` y `FORCE ROW LEVEL SECURITY`) y, si lleva [T], las políticas `<tabla>_empresa`, `<tabla>_soporte` y `<tabla>_soporte_borra` con el texto de la especificación (las tablas Esp de §3.3.5 llevan las de su especificación); la prueba de catálogo debe fallar si falta alguna, si su expresión difiere o si la tabla no tiene `relforcerowsecurity`.
  2. **CA2 (si no deseado).** Si en el contexto de la empresa A se consulta cualquier tabla con [T], entonces la base debe devolver 0 filas de la empresa B (prueba con datos sembrados de dos empresas en todas las tablas).
  3. **CA3 (si no deseado).** Si en el contexto de A se inserta una fila con `empresa_id` = B, o se actualiza una fila propia a `empresa_id` = B, entonces la base debe rechazarla con el error de política RLS (SQLSTATE 42501).
  4. **CA4 (si no deseado).** Si el contexto es de un Encargado con la sucursal S1, entonces las tablas con política de sucursal deben devolver 0 filas de la sucursal S2 de la misma empresa, y una inserción con `sucursal_id` = S2 debe fallar.
  5. **CA5 (si no deseado).** Si el contexto tiene rol `soporte_lectura`, entonces toda inserción, actualización o borrado sobre una tabla con [T] debe fallar o afectar 0 filas, y las lecturas deben funcionar.
  6. **CA6 (si no deseado).** Si el acceso de soporte del contexto pasó su `vence_en`, o su estado no es `autorizado`, entonces toda sentencia que empiece después de eso sobre tablas con [T] debe devolver 0 filas, aunque la transacción haya empezado antes del vencimiento.
  7. **CA7 (ubicuo).** Las políticas deben envolver las funciones de contexto en `(SELECT …)` para que Postgres las evalúe una vez por sentencia, y cada tabla con [T] debe tener un índice cuya primera columna sea `empresa_id` (o la clave única que la incluye).
  8. **CA8 (ubicuo).** Las vistas del esquema `abasto` deben crearse con `security_invoker = true`, de modo que una consulta a una vista aplica las políticas de las tablas de base con el contexto del que consulta.
- **Fuentes:** [ESP Arquitectura]; [00 §6.6] (soporte); [00 §9] ("Sus sucursales"); [PMD §2 punto 4].
- **Relacionados:** RF-BD-004; RNF-BD-002; 06 (aplicación del acceso de soporte y pruebas de aislamiento).

**Especificación del patrón (normativa).** Para una tabla `t` con [T]:

```sql
ALTER TABLE abasto.t ENABLE ROW LEVEL SECURITY;
ALTER TABLE abasto.t FORCE ROW LEVEL SECURITY;

-- E: solo la empresa del contexto
CREATE POLICY t_empresa ON abasto.t
  FOR ALL TO abasto_api, abasto_worker
  USING (empresa_id = (SELECT app.empresa_actual()))
  WITH CHECK (empresa_id = (SELECT app.empresa_actual()));

-- Sp: acceso de soporte vigente y, si es de lectura, sin escritura
CREATE POLICY t_soporte ON abasto.t AS RESTRICTIVE
  FOR ALL TO abasto_api, abasto_worker
  USING ((SELECT app.soporte_vigente()))
  WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()));

CREATE POLICY t_soporte_borra ON abasto.t AS RESTRICTIVE
  FOR DELETE TO abasto_api, abasto_worker
  USING ((SELECT app.puede_escribir()));
```

Variantes que se agregan según §3.3.5:

```sql
-- S: alcance por sucursal (columna sucursal_id; en traslados, origen o destino). Desde la revisión c8e1a3f5b7d9 (27-11-2026)
-- va con dos funciones sin argumentos en subconsultas escalares, que se evalúan una vez por consulta y no por fila; ve
-- exactamente lo mismo que app.sucursal_permitida(sucursal_id).
CREATE POLICY t_sucursal ON abasto.t AS RESTRICTIVE
  FOR ALL TO abasto_api, abasto_worker
  USING ((SELECT app.todas_las_sucursales()) OR sucursal_id = ANY (coalesce((SELECT app.sucursales_del_contexto()), '{}'::uuid[])))
  WITH CHECK ((SELECT app.todas_las_sucursales()) OR sucursal_id = ANY (coalesce((SELECT app.sucursales_del_contexto()), '{}'::uuid[])));

-- H: la fila hija es visible solo si su padre es visible (el EXISTS respeta la RLS del padre)
CREATE POLICY t_padre ON abasto.t AS RESTRICTIVE
  FOR ALL TO abasto_api, abasto_worker
  USING (EXISTS (SELECT 1 FROM abasto.padre p WHERE p.id = t.padre_id))
  WITH CHECK (EXISTS (SELECT 1 FROM abasto.padre p WHERE p.id = t.padre_id));

-- U: filas personales (notificación)
CREATE POLICY t_usuario ON abasto.t AS RESTRICTIVE
  FOR ALL TO abasto_api, abasto_worker
  USING (usuario_id = (SELECT app.usuario_actual()) OR (SELECT app.rol_actual()) = 'sistema')
  WITH CHECK (usuario_id = (SELECT app.usuario_actual()) OR (SELECT app.rol_actual()) = 'sistema');

-- Uc: conversaciones; el soporte vigente las lee (05 RF-ABA-100.CA4) y nunca las escribe (Ns)
CREATE POLICY conversacion_usuario ON abasto.conversacion AS RESTRICTIVE
  FOR ALL TO abasto_api, abasto_worker
  USING (usuario_id = (SELECT app.usuario_actual())
         OR (SELECT app.rol_actual()) IN ('sistema', 'soporte_lectura', 'soporte_escritura'))
  WITH CHECK (usuario_id = (SELECT app.usuario_actual()) OR (SELECT app.rol_actual()) = 'sistema');

-- Ns: el soporte no escribe (una política por sentencia)
CREATE POLICY t_ns_inserta ON abasto.t AS RESTRICTIVE
  FOR INSERT TO abasto_api, abasto_worker
  WITH CHECK ((SELECT app.rol_actual()) NOT IN ('soporte_lectura', 'soporte_escritura'));
CREATE POLICY t_ns_cambia ON abasto.t AS RESTRICTIVE
  FOR UPDATE TO abasto_api, abasto_worker
  USING ((SELECT app.rol_actual()) NOT IN ('soporte_lectura', 'soporte_escritura'));
CREATE POLICY t_ns_borra ON abasto.t AS RESTRICTIVE
  FOR DELETE TO abasto_api, abasto_worker
  USING ((SELECT app.rol_actual()) NOT IN ('soporte_lectura', 'soporte_escritura'));
```

Toda tabla con [T] debe tener `ENABLE` y `FORCE ROW LEVEL SECURITY`, de modo que tampoco su dueño (`abasto_owner`) la vea sin política. Los roles `abasto_migraciones` y `abasto_respaldo` tienen `BYPASSRLS` y ningún proceso en ejecución los usa; `abasto_puerta` tiene `BYPASSRLS`, no inicia sesión y solo actúa dentro de las funciones de §3.3.4 (RF-BD-003.CA2). Como el valor por defecto de `empresa_id` es `app.empresa_actual()`, una inserción sin contexto queda con `empresa_id` nulo y falla por `NOT NULL` (RF-BD-004.CA3).

#### RF-BD-006 · Políticas de tablas de plataforma, de referencia y de catálogo

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** las tablas sin empresa (catálogos), la raíz `empresa`, las tablas que el fundador sigue en el panel y la auditoría tienen políticas propias. El panel de plataforma lee solo resúmenes y tablas de plataforma: nunca tablas comerciales sin acceso de soporte.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** `plan`, `feriado`, `configuracion_plataforma` y `transicion_permitida` deben ser legibles por `abasto_api` y `abasto_worker` en cualquier contexto, y solo insertables o modificables en contexto de plataforma (`app.es_plataforma()`), salvo `transicion_permitida`, que solo cambian las migraciones, y `plan` y `configuracion_plataforma`, que son de solo inserción (RF-BD-020).
  2. **CA2 (ubicuo).** `empresa` debe ser visible si `id = app.empresa_actual()` o en contexto de plataforma, e insertable o actualizable con la misma condición; ningún rol en ejecución debe tener `DELETE` sobre `empresa`.
  3. **CA3 (ubicuo).** `solicitud_plan_pago` y `plan_asignado` deben tener el patrón E más una política permisiva de plataforma (`USING` y `WITH CHECK` con `app.es_plataforma()`); `resumen_empresa` y `membresia`, el patrón E más una permisiva de plataforma solo de lectura (Pl-L); y `acceso_soporte`, el patrón E más políticas de plataforma que permitan solo leer, insertar filas con `estado = 'solicitado'` y `solicitado_por = app.usuario_actual()`, y actualizar hacia `revocado`. El trigger `app.validar_autorizacion_soporte` debe rechazar insertar una fila en `autorizado` o pasar una fila a `autorizado` salvo en contexto de empresa, con rol `administrador`, `autorizado_por = app.usuario_actual()` y `autorizado_en` no nulo.
  4. **CA4 (ubicuo).** `alerta_plataforma` debe ser legible y actualizable en contexto de plataforma, o con rol `sistema` en el contexto de la empresa a la que se refiere (para sumar una ocurrencia o cerrarla sola, 01 RF-ADM-030.CA3 y CA4), e insertable en contexto de plataforma o en el de la empresa a la que se refiere (`empresa_id = app.empresa_actual()`), para que el trabajador cree alertas sin salir del contexto de la empresa.
  5. **CA5 (ubicuo).** `usuario` debe ser visible si es el usuario del contexto, si tiene una membresía visible en la empresa del contexto o en contexto de plataforma; `abasto_api` solo debe poder actualizar sus columnas `ultimo_acceso_en`, `ultima_empresa_id`, `terminos_version` y `terminos_aceptados_en`, y solo en la fila del usuario del contexto.
  6. **CA6 (ubicuo).** `auditoria` debe ser visible si `empresa_id = app.empresa_actual()` (con la política Sp), o en contexto de plataforma solo si `empresa_id` es nulo; debe ser insertable si `empresa_id = app.empresa_actual()` o si `empresa_id` es nulo y el contexto es de plataforma, y, en cualquier contexto sin acceso de soporte, insertable con `empresa_id` nulo si `entidad = 'usuario'` y `entidad_id = app.usuario_actual()` (acciones de cuenta, 01 RF-PLAT-100.CA4; plan B1, Tarea 4); esas filas se leen solo en contexto de plataforma. Las acciones del super-admin dentro de empresas se leen en el panel solo con la función de puerta `app.auditoria_soporte_resumen` (§3.3.4), que nunca devuelve `antes`, `despues` ni `detalle`; ese detalle se lee solo dentro de un modo soporte vigente, por `GET /api/v1/auditoria`.
  7. **CA7 (si no deseado).** Si en contexto de plataforma se consulta cualquier tabla comercial (§3.3.5, filas con E sin política de plataforma), entonces la base debe devolver 0 filas.
  8. **CA8 (ubicuo).** Las tablas solo de plataforma (`respaldo_ejecucion`, `incidente_seguridad`, `evaluacion_abastin`, `solicitud_privacidad`) deben tener RLS activada y forzada y una única política `<tabla>_plataforma` `FOR ALL` con `USING` y `WITH CHECK` `app.es_plataforma()`; `preferencia_aviso` y `envio_correo` deben tener las políticas de su especificación; y toda tabla del esquema `abasto` sin `empresa_id` debe figurar en `infra/sql/tablas_plataforma.txt` (06 RF-PRU-001.CA2) en la misma revisión que la crea.
- **Fuentes:** [ESP Roles] ("por defecto no ve datos comerciales, solo resúmenes"; "para dar soporte la empresa lo autoriza y queda registrado"); [00 §5.1] (columna empresa_id: No, Ref); [00 §9]; 01 §3.5 (el super-admin sin acceso ve los Administradores de la empresa); 01 RF-ADM-050.CA2 y 06 RF-SEG-024.CA4 (detalle de la auditoría solo con acceso vigente).
- **Relacionados:** RF-BD-005; tabla resumen §3.3.5.

**Políticas Esp de `empresa` y `usuario` (normativa).** `empresa` lleva, además de las dos de CA2, dos restrictivas de solo lectura del soporte (decisión T2-4 del plan B1; sin ellas un acceso `soporte_lectura` podría cambiar los datos de la empresa); la política de vigencia del soporte la agrega la Tarea 3 con `app.soporte_vigente()`, cuidando que no tape el contexto de plataforma. La política de `usuario` «visible si tiene una membresía visible en la empresa del contexto» (RF-BD-006.CA5) la crea la Tarea 3 junto con `membresia` (T2-3) con el nombre `usuario_de_la_empresa` (plan B1, Tarea 3, decisión 3g); su texto está en el bloque normativo de §3.3.5, y su `EXISTS` respeta la RLS de `membresia`, que limita a la empresa del contexto.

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

#### RF-BD-007 · Funciones de puerta entre empresas

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** unas pocas operaciones necesitan leer o escribir fuera del contexto de una empresa: comprobar que la sesión del token sigue viva, listar las empresas de un usuario, encontrar una invitación por su token, validar un acceso de soporte, listar empresas para la mantención, leer las preferencias de correo de los destinatarios de un aviso, entregar al panel resúmenes sin datos comerciales, mantener los espejos de Better Auth, purgar la auditoría y borrar una empresa. Cada una es una función `SECURITY DEFINER` de `abasto_puerta` con lista cerrada de columnas de salida. No existe ninguna otra forma de saltarse RLS en ejecución.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El conjunto de funciones `SECURITY DEFINER` de los esquemas `app` y `abasto` debe ser exactamente el de la especificación §3.3.4, y la prueba de catálogo debe fallar si aparece otra.
  2. **CA2 (ubicuo).** Cada función de puerta debe declararse con `SET search_path = ''`, nombrar todos los objetos con su esquema, y tener `EXECUTE` revocado de `PUBLIC` y otorgado solo a los roles de la especificación.
  3. **CA3 (si no deseado).** Si `app.buscar_invitacion` recibe un hash que no corresponde a una invitación `pendiente` con `vence_en > now()`, entonces debe devolver 0 filas, sin distinguir si el hash existe en otro estado.
  4. **CA4 (si no deseado).** Si `app.resolver_acceso_soporte` recibe un acceso que no está `autorizado`, que venció, cuyo `solicitado_por` no es el usuario indicado (o, en una autorización directa, si el usuario no es super-admin) o cuyo `autorizado_por` no tiene una membresía `activa` de rol `administrador` en la empresa del acceso, entonces debe devolver 0 filas.
  5. **CA5 (ubicuo).** `app.empresas_del_usuario(p_usuario_id)` debe devolver solo `empresa_id`, `nombre_fantasia`, `estado` de la empresa y `rol` de las membresías `activa` del usuario indicado.
  6. **CA6 (si no deseado).** Si `app.eliminar_datos_empresa_lote` se llama para una empresa cuyo estado no es `por_eliminar` o cuya `eliminacion_programada_en` es posterior a `now()`, entonces debe abortar con SQLSTATE `P0001` y mensaje `ELIMINACION_NO_PERMITIDA` sin borrar nada.
- **Fuentes:** [ESP Arquitectura]; [ESP Roles]; [00 §6.6]; [00 §6.7].
- **Relacionados:** RF-BD-026; RF-API-002; RF-API-023.

#### RF-BD-008 · Claves foráneas compuestas con la empresa

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** Postgres comprueba las claves foráneas sin mirar RLS, así que una referencia simple permitiría apuntar a un producto de otra empresa. Toda referencia entre tablas de empresa incluye `empresa_id`, de modo que la base hace imposible mezclar empresas incluso con un id conocido.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Toda clave foránea desde una tabla con [T] hacia otra tabla con [T] debe ser compuesta `(empresa_id, <col>_id) REFERENCES abasto.<padre> (empresa_id, id)`, y la prueba de catálogo debe fallar ante una clave foránea entre tablas con [T] que no incluya `empresa_id`.
  2. **CA2 (si no deseado).** Si en el contexto de A se inserta una línea de OC con un `producto_id` que pertenece a B, entonces la base debe rechazarla por clave foránea (SQLSTATE 23503) y la API debe responder 422 `REFERENCIA_INVALIDA` sin decir que el id existe en otra empresa.
  3. **CA3 (ubicuo).** Las claves foráneas compuestas con una columna anulable deben usar `MATCH SIMPLE`, de modo que un `sucursal_id` nulo no se compruebe.
  4. **CA4 (ubicuo).** Las claves foráneas hacia `usuario` (autoría, aprobación, recepción) y hacia `plan` son simples, porque esas tablas no llevan [T].
- **Fuentes:** [PMD §1.2] comprobado en A:models/sugerido.py:13-30 (relaciones por texto sin clave foránea); [PMD §2 puntos 1 y 3].
- **Relacionados:** RF-BD-005.

#### 3.3.4 Funciones `SECURITY DEFINER` permitidas (normativa)

Dueño: `abasto_puerta` (RF-BD-003.CA2). Todas con `SET search_path = ''`.

| Función | Para qué | Devuelve o hace | EXECUTE |
|---|---|---|---|
| `app.soporte_vigente()` | Política Sp | booleano (§3.2) | `abasto_api`, `abasto_worker` |
| `app.es_super_admin(p_usuario_id uuid)` | Control de `app.fijar_contexto` (RF-BD-004.CA4) | booleano: `usuario.es_super_admin` de ese usuario | `abasto_api`, `abasto_worker` |
| `app.sesion_vigente(p_sid text)` | Comprobar el `sid` del token de 06 RF-ARQ-005 (RF-API-002.CA1) | Solo `auth_user_id`, `organizacion_activa_id`, `expira_en`, `reautenticado_en` y `usuario_id` (el `abasto.usuario.id` de esa cuenta, nulo si está eliminada; D33 del plan B1, decisión 5.11) de la fila vigente de `better_auth.session` con ese id (D15; en B10 se suma el instante del segundo factor, revisión `d5f7b9c1e3a4`, y si la cuenta tiene la segunda clave encendida, `segundo_factor_activo`, revisión `c0e2f4a6b8d1`); 0 filas si no existe o venció | `abasto_api` |
| `app.empresas_del_usuario(p_usuario_id uuid)` | `GET /api/v1/sesion`; búsqueda de usuarios del panel | Ver RF-BD-007.CA5 | `abasto_api` |
| `app.buscar_invitacion(p_token_hash text)` | Aceptar una invitación y mostrar su página (01 RF-PLAT-031.CA1) | `invitacion_id`, `empresa_id`, `correo`, `rol`, `empresa_nombre`, `invitada_por_nombre` y `vence_en`, solo de una invitación `pendiente` y vigente | `abasto_api` |
| `app.resolver_acceso_soporte(p_acceso_id uuid, p_usuario_id uuid)` | Modo soporte del super-admin | `empresa_id`, `alcance`, `vence_en` | `abasto_api` |
| `app.preferencias_correo(p_evento text, p_usuario_ids uuid[])` | Calcular `notificacion.requiere_correo` | `usuario_id`, `por_correo` de `preferencia_aviso`, solo de usuarios con membresía `activa` en `app.empresa_actual()` (o super-admins, en contexto de plataforma) | `abasto_api`, `abasto_worker` |
| `app.agenda_ocupados(p_desde timestamptz, p_hasta timestamptz)` | Horarios libres de la reunión de puesta en marcha (01 RF-PLAT-074.CA2) | Solo los rangos `tstzrange` ocupados entre los dos instantes: el `bloqueo` de las reuniones `agendada` de todas las empresas y los días de `agenda_bloqueo` en hora de Santiago; nunca empresa, persona ni motivo | `abasto_api` |
| `app.registrar_rebote_correo(p_proveedor_mensaje_id text, p_tipo text)` | Webhook firmado del proveedor de correo: rebote o queja (06 RF-ARQ-010.CA5; spec 2026-11-27-cobro) | Pasa a `rebotado` el `envio_correo` `enviado` con ese id del proveedor, con `rebote_tipo` (`rebote`, `queja`) y `rebotado_en`, una sola vez; devuelve su `id` y `empresa_id` para auditar. No lee ni devuelve la dirección | `abasto_api` |
| `app.auditoria_soporte_resumen(p_desde timestamptz, p_hasta timestamptz, p_empresa_id uuid)` | Auditoría de plataforma (01 RF-ADM-050) | Aborta si no es contexto de plataforma. Devuelve solo `instante`, `empresa_id`, `acceso_soporte_id`, `actor_tipo`, `accion`, `entidad` y `entidad_id` de las filas con `empresa_id` no nulo hechas por el super-admin o con una acción de 01 §7.1 (planes, solicitudes, suspensiones, borrados, accesos y sesiones de soporte, 2FA); nunca `antes`, `despues` ni `detalle` | `abasto_api` |
| `app.empresas_para_mantencion()` | Tareas diaria y de reconciliación | `empresa_id`, `estado` de empresas no `eliminada` | `abasto_worker` |
| `app.purgar_idempotencia()` | Tarea periódica | Borra `clave_idempotencia` con `vence_en < now()`; devuelve el número de filas | `abasto_worker` |
| `app.purgar_auditoria(p_empresa_id uuid, p_limite integer)` | Retención de la auditoría (§3.7.1) | Borra hasta `p_limite` filas de `auditoria` de esa empresa (con `p_empresa_id` nulo, las de plataforma) con `instante` anterior a hoy menos `retencion_auditoria_meses` (24), salvo las de `accion = 'empresa.eliminada'` (registro mínimo de las empresas eliminadas); devuelve filas borradas | `abasto_worker` |
| `app.eliminar_datos_empresa_lote(p_empresa_id uuid, p_tabla text, p_limite integer)` | Borrado de una empresa | Borra hasta `p_limite` filas de `p_tabla` de esa empresa en el orden de RF-BD-030 y suma el conteo en `empresa.eliminacion_filas`; exige el contexto `sistema` de esa empresa, `por_eliminar` con el plazo vencido y pedida hace ≥ 7 días, y toma su fila con `FOR UPDATE`; devuelve filas borradas | `abasto_worker` |
| `app.dar_de_baja_miembros_empresa(p_empresa_id uuid, p_simular boolean)` | Cuentas sin otra empresa al borrar una (RF-BD-030.CA4; 06 RF-SEG-028.CA2) | Con las mismas exigencias, da de baja (`app.borrar_cuenta_usuario`) a los miembros sin membresía en otra empresa, y borra sus `dispositivo_conocido`, `cambio_correo` y `clave_idempotencia` sin empresa; devuelve sus ids. Con `p_simular` solo los devuelve | `abasto_worker` |
| `app.finalizar_eliminacion_empresa(p_empresa_id uuid)` | Cierre del borrado (RF-BD-030.CA2 y CA3; RF-API-023.CA3; 06 RF-SEG-028.CA4) | Con las mismas exigencias, recorre el catálogo y aborta con `ELIMINACION_INCOMPLETA` si queda una fila; si no, suelta las sesiones de Better Auth que apuntaban a la empresa, redacta `antes`, `despues` y `detalle` de la auditoría de plataforma que la nombra, deja la `empresa` `eliminada` con el registro mínimo y escribe la fila de plataforma `empresa.eliminada` con el conteo por tabla | `abasto_worker` |
| `app.administradores_de_empresa(p_empresa_id uuid)` | Ficha de empresa del panel (01 RF-ADM-003.CA1) | Aborta si no es contexto de plataforma. Nombre, correo, `tiene_2fa` y `ultimo_acceso_en` de los Administradores activos | `abasto_api` |
| `app.buscar_usuario_por_correo(p_correo text)` | Búsqueda por correo del panel (01 RF-ADM-002.CA2, RF-ADM-043.CA1) | Aborta si no es contexto de plataforma. `usuario_id`, nombre, `tiene_2fa`, `ultimo_acceso_en` y sus empresas con rol | `abasto_api` |
| `app.bloquear_usuario(p_usuario_id uuid, p_bloquear boolean, p_motivo text)` | Bloqueo y desbloqueo de una persona (01 RF-ADM-045) | Fija o quita el bloqueo en `better_auth."user"` y cierra sus sesiones | `abasto_api` |
| `app.revocar_sesiones_usuario(p_usuario_id uuid)` | Cerrar las sesiones de una persona (01 RF-ADM-045.CA3, RF-PLAT-008) | Borra sus filas de `better_auth.session` | `abasto_api` |
| `app.restablecer_segundo_factor(p_usuario_id uuid)` | Restablecer la 2FA (01 RF-ADM-043; 06 RF-SEG-011.CA7) | Borra el secreto y los códigos de respaldo, cierra las sesiones y fija `usuario.segundo_factor_restablecido_en` | `abasto_api` |
| `app.cambiar_nombre_usuario(p_usuario_id uuid, p_nombre text)` | Cambio del propio nombre (01 RF-PLAT-006.CA2) | Actualiza `better_auth."user".name` (el espejo lo copia) | `abasto_api` |
| `app.cambiar_correo_usuario(p_cambio_correo_id uuid)` | Aplicar un cambio de correo asistido (01 RF-ADM-044.CA8) | Cambia el correo en `better_auth."user"`, fija `usuario.correo_cambiado_en`, cierra las sesiones y deja el `cambio_correo` `aplicado` | `abasto_worker` |
| `app.borrar_cuenta_usuario(p_usuario_id uuid)` | Baja de una cuenta (01 RF-PLAT-008; 06 RF-SEG-029.CA3) y usuarios sin otra empresa al borrar una (06 RF-SEG-028) | Borra métodos de entrada y sesiones (la 2FA, desde B10, C3), y anonimiza el nombre y el correo conservando el `id` | `abasto_api`, `abasto_worker` |
| `app.purgar_better_auth(p_limite integer)` | Retención de sesiones y verificaciones vencidas (06 RF-SEG-031) | Borra hasta `p_limite` filas vencidas de `session` y `verification`; devuelve filas borradas | `abasto_worker` |
| `app.canal_avisos_pendientes(p_canal text, p_destino_hash text)` | Webhook entrante de WhatsApp o Teams (B10, revisión `c4e6a8b0d2f3`) | `aviso_id`, `empresa_id`, `usuario_id`, `orden_compra_id` y `referencia_hash` de los `aviso_canal` sin responder y vigentes de ese destino, solo si el `canal_persona` sigue verificado con ese destino y la membresía está `activa` | `abasto_api` |
| `app.canal_por_codigo(p_canal text, p_codigo_hash text)` | Vincular la conversación de Teams con el código que la persona escribe al bot (B10) | `empresa_id` y `usuario_id` del `canal_persona` con ese código vigente, menos de 5 intentos y membresía `activa` | `abasto_api` |
| `app.canal_por_enlace(p_enlace_hash text)` | Vincular WhatsApp con el código del enlace wa.me que la persona manda a Abastín (B10, revisión `d2e4f6a8b0c3`) | `empresa_id` y `usuario_id` del `canal_persona` de WhatsApp con ese código vigente (5 minutos) y membresía `activa` | `abasto_api` |
| `app.canal_vinculos_de_destino(p_canal text, p_destino_hash text)` | No vincular un número que ya es de otra persona y desvincular con «salir» en todas sus empresas (B10, revisión `d2e4f6a8b0c3`) | `empresa_id` y `usuario_id` de los `canal_persona` verificados con ese destino y membresía `activa` | `abasto_api` |
| `app.registrar_respaldo(p_tipo text, p_estado text, p_iniciado_en timestamptz, p_terminado_en timestamptz, p_tamano_bytes bigint, p_sha256 text, p_ubicacion text, p_detalle jsonb)` | Cron de respaldo (06 RF-OPS-007.CA6 y CA7) | Inserta `respaldo_ejecucion`; si falló, abre o suma `respaldo_fallido` (plataforma); un `dump_bd` exitoso la cierra | `abasto_worker` |
| `app.revisar_respaldo_ausente(p_horas integer)` | Trabajador (06 RF-OPS-007.CA7) | Abre `respaldo_fallido` si no hay un `dump_bd` exitoso en `p_horas`; devuelve si la abrió | `abasto_worker` |
| `app.cargas_interrumpidas(p_minutos integer)` | Vigilancia del trabajador (robustez, 27-11-2026) | `empresa_id` e `id` de hasta 200 `carga_previa` en `analizando` o `confirmando` sin cambios en `p_minutos` minutos; no lee contenido ni bloquea | `abasto_worker` |
| `app.podar_corridas_motor(p_conservar integer)` | Al terminar un cálculo (revisión `e5a7c9d1f3b6`, 16-12-2026) | Borra los `resultado_motor` de los cálculos anteriores de la empresa del contexto, salvo los últimos `p_conservar`, el último de cada uno de los tres meses más recientes y las filas que cita una línea de orden, un ajuste o un traslado, y la sugerencia de compra más nueva de cada producto y sucursal en 30 días. Los cálculos de los últimos 7 días siguen en la lista | `abasto_api`, `abasto_worker` |
| `app.espejo_usuario()` | Trigger sobre `better_auth."user"` | Crea o actualiza `abasto.usuario` (RF-BD-026) | (trigger) |
| `app.espejo_organizacion()` | Trigger sobre `abasto.empresa` | Crea o actualiza `better_auth.organization` | (trigger) |
| `app.espejo_miembro()` | Trigger sobre `abasto.membresia` | Crea, actualiza o borra `better_auth.member` | (trigger) |
| `app.registrar_ingreso()` | Trigger sobre `better_auth.session` | Fija `usuario.ultimo_acceso_en` y `empresa.ultima_actividad_en`, y escribe `super_admin.inicio_sesion` (D22 del plan B1) | (trigger) |
| `app.borrar_datos_personales_de_usuario()` | Trigger sobre `usuario`, al fijarse `eliminado_en` (revisión `b7d9f1a3c5e8`) | Borra `canal_persona` y `suscripcion_push` de la persona en todas las empresas, y el contenido de sus mensajes y los títulos de sus conversaciones (01 RF-PLAT-008.CA1; 05 RF-ABA-101.CA6) | (trigger) |
| `app.borrar_canales_de_membresia()` | Trigger sobre `membresia`, al quedar `desactivada` (revisión `b7d9f1a3c5e8`) | Borra `canal_persona` y `suscripcion_push` de esa persona en esa empresa | (trigger) |
| `app.registrar_bloqueo_ingreso()` | Trigger sobre `better_auth.bloqueo_ingreso` | Escribe `sesion.bloqueo_por_intentos` y los intentos fallidos del super-admin (D22 del plan B1) | (trigger) |
| `app.registrar_proveedor_vinculado()` | Trigger sobre `better_auth.account` | Escribe `usuario.proveedor_vinculado` cuando una cuenta de Google o Microsoft se crea o se une a una persona (decisión del fundador del 20-11-2026) | (trigger) |

#### 3.3.5 Políticas por tabla (resumen normativo)

Códigos: **E**, **Sp**, **S**, **H**, **U**, **Uc**, **Ns** según RF-BD-005; **Pl** = permisiva de plataforma (lectura y escritura); **Pl-L** = permisiva de plataforma solo lectura; **Pu** = única política de plataforma (RF-BD-006.CA8); **G** = lectura global, escritura solo en plataforma; **Esp** = política especial descrita en la tabla. Toda tabla de esta lista tiene RLS activada y forzada.

| Tabla | empresa_id | Políticas | Nota |
|---|---|---|---|
| `empresa` | Es la raíz | Esp (RF-BD-006.CA2) y restrictivas de solo lectura del soporte (T2-4) | |
| `sucursal` | Sí | E, Sp | La API filtra la lista para el Encargado |
| `usuario` | No | Esp (RF-BD-006.CA5) | |
| `preferencia_aviso` | No | Esp (Up): `usuario_id = app.usuario_actual()` en `USING` y `WITH CHECK`; los destinatarios de un aviso se leen con `app.preferencias_correo` | |
| `membresia` | Sí | E, Sp, Pl-L | El panel lee solo los Administradores y los conteos (RF-API-016.CA2) |
| `membresia_sucursal` | Sí | E, Sp, S | S por 06 RF-SEG-001.CA4 (columna `sucursal_id`; plan B1, Tarea 3, decisión 3c) |
| `invitacion` | Sí | E, Sp | Búsqueda por token: `app.buscar_invitacion` |
| `plan` | No | G | Solo inserción (versiones) |
| `plan_asignado` | Sí | E, Sp, Pl | |
| `solicitud_plan_pago` | Sí | E, Sp, Pl | La API no devuelve `notas` a la empresa |
| `acceso_soporte` | Sí | E, Sp, Esp (plataforma: leer, solicitar, revocar; RF-BD-006.CA3) | Trigger `app.validar_autorizacion_soporte` |
| `auditoria` | Sí (nulo en plataforma) | Esp (RF-BD-006.CA6) | Solo inserción; purga por `app.purgar_auditoria` |
| `notificacion` | Sí | E, Sp, U, más una permisiva de plataforma con `app.es_plataforma()` y `usuario_id = app.usuario_actual()` (plan B1, Tarea 4: sin `app.es_plataforma()` dentro de una empresa abriría al usuario sus avisos de otras empresas sin pasar por E) | La de plataforma es la bandeja propia del super-admin (01 §3.5) |
| `alerta_plataforma` | Ref | Esp (RF-BD-006.CA4) | |
| `configuracion_plataforma` | No | G | Solo inserción |
| `resumen_empresa` | Ref | E, Sp, Pl-L | Escribe solo `abasto_worker` (salvo RF-BD-003.CA7) |
| `producto`, `producto_equivalencia`, `proveedor`, `producto_proveedor` | Sí | E, Sp | |
| `calendario`, `dia_especial`, `dia_pedido_proveedor`, `ruta_traslado` | Sí | E, Sp | |
| `sucursal_alias`, `cliente_relacionado` | Sí | E, Sp | |
| `feriado` | No | G | |
| `carga_archivo` | Sí | E, Sp, S (`sucursal_permitida(sucursal_id) OR subida_por = app.usuario_actual()`) | |
| `carga_cobertura` | Sí | E, Sp, S | La escribe el trabajador; la API solo borra la de una carga que descarta (RF-BD-013.CA5) |
| `carga_error` | Sí | E, Sp, H (`carga_archivo`) | |
| `mapeo_columnas`, `mapeo_documento` | Sí | E, Sp | |
| `foto_stock`, `venta`, `comprometido` | Sí | E, Sp, S | |
| `orden_compra` | Sí | E, Sp, S (`sucursal_destino_id`) | |
| `orden_compra_linea` | Sí | E, Sp, H (`orden_compra`) | |
| `recepcion` | Sí | E, Sp, S | |
| `recepcion_linea` | Sí | E, Sp, H (`recepcion`) | |
| `traslado`, `resultado_traslado` | Sí | E, Sp, S (`sucursal_permitida(sucursal_origen_id) OR sucursal_permitida(sucursal_destino_id)`) | |
| `traslado_linea`, `traslado_recepcion` | Sí | E, Sp, H (`traslado`) | Qué hace el Encargado en cada traslado (despachar si el origen es suyo, recibir si el destino es suyo) lo decide la API (RF-API-013.CA4) |
| `configuracion_motor`, `politica_asignada`, `plazo_medido`, `corrida_motor` | Sí | E, Sp | |
| `clasificacion`, `resultado_motor`, `resultado_motor_explicacion`, `ajuste_manual`, `regla_recurrente` | Sí | E, Sp, S | En `regla_recurrente` de grupo (`sucursal_id` nulo) solo la ven los roles con `todas` |
| `episodio_sugerencia` | Sí | E, Sp, S | Escribe solo `abasto_worker` |
| `conversacion` | Sí | E, Uc, Ns, más una política de solo lectura para el super-admin con `app.soporte_vigente()` y `compartida_con_acceso_soporte_id = app.acceso_soporte_actual()` | El soporte ve solo las conversaciones que su autor compartió con ese mismo acceso (05 RF-ABA-100.CA8); nunca las escribe |
| `mensaje` | Sí | E, Sp, H (`conversacion`), Ns | |
| `propuesta` | Sí | E, Sp, S | Una propuesta sin sucursal solo la ven los roles con `todas` |
| `consumo_ia` | Sí | E, Sp | Solo inserción; el panel no la lee: usa los agregados de `resumen_empresa_ia`, que calcula el trabajador en el contexto de cada empresa (01 RF-ADM-003.CA7; la función de puerta de consumo de IA quedó retirada) |
| `reserva_ia` | Sí | E, Sp | Reserva del tope de IA por pregunta en curso; se borra al terminar (B10) |
| `canal_persona` | Sí | E, Sp y restrictivas de escritura propia | WhatsApp verificado o conversación de Teams de cada persona (B10) |
| `aviso_canal` | Sí | E, Sp | Aviso de aprobación por WhatsApp o Teams con referencia de un solo uso (B10) |
| `canal_preferido` | Sí | E, Sp y restrictivas de escritura propia | Dónde le habla Abasto a cada persona (05 RF-ABA-151, revisión `a7c3e9f1b5d2`) |
| `pregunta_compra` | Sí | E, Sp y restrictiva «cada persona responde la suya» | Preguntas de Abasto por orden y su respuesta (05 RF-ABA-152, revisión `a7c3e9f1b5d2`) |
| `matutino_persona` | Sí | E, Sp | Un mensaje de la mañana por persona y día (05 RF-ABA-153, revisión `a7c3e9f1b5d2`) |
| `onboarding`, `pregunta_caso` | Sí | E, Sp | |
| `evaluacion_abastin` | No | Pu | |
| `linea_base` | Sí | E, Sp | |
| `linea_base_panel`, `indicador` | Sí | E, Sp, S | Un indicador de empresa (`sucursal_id` nulo) solo lo ven los roles con `todas` |
| `envio_correo` | Sí (nulo en correos de plataforma) | Esp: E y Sp para las filas con empresa; Pl-L solo para las filas con `empresa_id` nulo | |
| `exportacion` | Sí | E, Sp, U (`creado_por` en lugar de `usuario_id`) | Solo la ve quien la pidió |
| `respaldo_ejecucion`, `incidente_seguridad`, `solicitud_privacidad` | No (`solicitud_privacidad`: Ref opcional) | Pu | |
| `clave_idempotencia` | Sí (nulo en plataforma) | Esp: `usuario_id = app.usuario_actual()` en `USING`; en `WITH CHECK`, además `empresa_id IS NOT DISTINCT FROM app.empresa_actual()` | |
| `correlativo` | Sí | E, Sp | |
| `transicion_permitida` | No | G | Solo migraciones |

**Texto de las políticas de plataforma y especiales (normativo)** (plan B1, Tarea 3, decisión 3f). Las comparan `politicas_especiales_07` y las pruebas de la Tarea 3 con lo que crea la revisión `tablas_equipo_plan_soporte`. Las Pl, Pl-L y la escritura de G son solo para `abasto_api` (el trabajador no escribe en plataforma). Los `EXISTS` sobre `abasto.membresia` respetan la RLS de `membresia` (E y Sp), así que solo cuentan las membresías de la empresa del contexto, o todas en plataforma por la Pl-L.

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
CREATE POLICY notificacion_plataforma ON abasto.notificacion FOR ALL TO abasto_api
  USING ((SELECT app.es_plataforma()) AND usuario_id = (SELECT app.usuario_actual()))
  WITH CHECK ((SELECT app.es_plataforma()) AND usuario_id = (SELECT app.usuario_actual()));
CREATE POLICY clave_idempotencia_usuario ON abasto.clave_idempotencia FOR ALL TO abasto_api
  USING (usuario_id = (SELECT app.usuario_actual()))
  WITH CHECK (usuario_id = (SELECT app.usuario_actual())
              AND empresa_id IS NOT DISTINCT FROM (SELECT app.empresa_actual()));
CREATE POLICY envio_correo_plataforma ON abasto.envio_correo FOR SELECT TO abasto_api, abasto_worker
  USING (empresa_id IS NULL AND (SELECT app.es_plataforma()));
```

**Notas de las políticas de la Tarea 4 (plan B1).** `auditoria_soporte` exige `app.soporte_vigente()` sin `app.puede_escribir()`, porque 07 RF-BD-021.CA8 manda escribir `soporte.lectura` justo cuando el rol es `soporte_lectura`; `auditoria` no tiene `UPDATE` ni `DELETE` para nadie en ejecución, así que no se abre ninguna escritura de datos. `auditoria_cuenta` deja insertar, sin acceso de soporte, la fila de una acción de cuenta (cambio de nombre, de términos, baja), que ocurre sin empresa y sin plataforma (01 RF-PLAT-100.CA4). En B1 ningún rol en ejecución inserta filas sin empresa en `envio_correo`: el primer correo de plataforma (B2) trae su política.

### 3.4 Tablas de la etapa 1

```mermaid
erDiagram
    EMPRESA ||--o{ SUCURSAL : opera
    EMPRESA ||--o{ MEMBRESIA : agrupa
    USUARIO ||--o{ MEMBRESIA : participa
    MEMBRESIA ||--o{ MEMBRESIA_SUCURSAL : limita
    EMPRESA ||--o{ PLAN_ASIGNADO : tiene
    PLAN ||--o{ PLAN_ASIGNADO : define
    EMPRESA ||--o{ PRODUCTO : vende
    EMPRESA ||--o{ PROVEEDOR : compra_a
    PRODUCTO ||--o{ PRODUCTO_PROVEEDOR : se_compra
    PROVEEDOR ||--o{ PRODUCTO_PROVEEDOR : suministra
    CARGA_ARCHIVO ||--o{ VENTA : aporta
    CARGA_ARCHIVO ||--o{ FOTO_STOCK : aporta
    CARGA_ARCHIVO ||--o{ CARGA_ERROR : informa
    CONFIGURACION_MOTOR ||--o{ CORRIDA_MOTOR : parametriza
    CORRIDA_MOTOR ||--o{ RESULTADO_MOTOR : produce
    RESULTADO_MOTOR ||--o| RESULTADO_MOTOR_EXPLICACION : explica
    CORRIDA_MOTOR ||--o{ RESULTADO_TRASLADO : propone
    PROVEEDOR ||--o{ ORDEN_COMPRA : recibe
    ORDEN_COMPRA ||--o{ ORDEN_COMPRA_LINEA : contiene
    RESULTADO_MOTOR |o--o{ ORDEN_COMPRA_LINEA : respalda
    ORDEN_COMPRA ||--o{ RECEPCION : recibe
    RECEPCION ||--o{ RECEPCION_LINEA : detalla
    TRASLADO ||--o{ TRASLADO_LINEA : contiene
    CONVERSACION ||--o{ MENSAJE : contiene
    EMPRESA ||--o{ PROPUESTA : confirma
    LINEA_BASE ||--o{ LINEA_BASE_PANEL : fija
    USUARIO ||--o{ PREFERENCIA_AVISO : elige
    EMPRESA ||--|| RESUMEN_EMPRESA : resume
    EMPRESA ||--|| ONBOARDING : configura
    EMPRESA ||--o{ PREGUNTA_CASO : pregunta
    SUCURSAL ||--o{ SUCURSAL_ALIAS : resuelve
    EMPRESA ||--o{ CLIENTE_RELACIONADO : excluye
    CARGA_ARCHIVO ||--o{ CARGA_COBERTURA : cubre
    CORRIDA_MOTOR ||--o{ EPISODIO_SUGERENCIA : abre
    EMPRESA ||--o{ ENVIO_CORREO : envia
    EMPRESA ||--o{ EXPORTACION : exporta
```

Tablas de plataforma sin relación con una empresa: `plan`, `feriado`, `configuracion_plataforma`, `transicion_permitida`, `evaluacion_abastin`, `respaldo_ejecucion`, `incidente_seguridad` y `solicitud_privacidad`.

#### 3.4.1 Empresa, usuarios y plataforma

##### RF-BD-010 · Tablas de empresa, usuarios y plataforma

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** crea las tablas de 00 §5.1 con las restricciones que hacen cumplir en la base las reglas de unicidad de 00 §6 y §7: un plan vigente por empresa, versiones de plan que no se pisan, una solicitud de plan abierta, un acceso de soporte abierto, una bodega central, nunca una empresa sin Administrador.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe crear las tablas de esta sección con exactamente las columnas, tipos, nulos, claves, índices y políticas de la especificación.
  2. **CA2 (si no deseado).** Si una actualización o un borrado de `membresia` deja a una empresa que tenía al menos una membresía sin ninguna membresía `activa` con rol `administrador`, entonces el trigger diferido `app.exigir_administrador` debe abortar la transacción al confirmarla, salvo que la empresa esté en `por_eliminar` (borrado en curso, RF-BD-030).
  3. **CA3 (si no deseado).** Si se inserta un segundo `plan_asignado` con `hasta` nulo para la misma empresa, entonces la base debe rechazarlo (23505); cambiar de plan o de condiciones debe cerrar el vigente (`hasta = now()`) e insertar el nuevo en la misma transacción (01 RF-PLAT-061.CA1).
  4. **CA4 (si no deseado).** Si se inserta una segunda `solicitud_plan_pago` en estado `solicitada`, `llamada_agendada` o `integrando` para la misma empresa, o un segundo `acceso_soporte` en estado `solicitado` o `autorizado`, entonces la base debe rechazarlo (23505).
  5. **CA5 (si no deseado).** Si se inserta una segunda sucursal con rol `bodega_central` no eliminada en la misma empresa, entonces la base debe rechazarla (23505).
  6. **CA6 (si no deseado).** Si se inserta una invitación `pendiente` para un correo que ya tiene otra `pendiente` en la misma empresa, o una invitación de rol `encargado_sucursal` con `sucursal_ids` vacío o con una sucursal que no es de la empresa, entonces la base debe rechazarla.
  7. **CA7 (si no deseado).** Si `plan_asignado.limites_propios` trae una clave distinta de `limite_sucursales`, `limite_usuarios`, `limite_productos` o `ia_tope_mensual_usd`, o un valor negativo, entonces la base debe rechazar la fila con violación de CHECK.
  8. **CA8 (si no deseado).** Si `empresa.estado` es `por_eliminar` y `eliminacion_programada_en` o `estado_antes_de_eliminar` es nulo, si es `suspendida` y `motivo_suspension` es nulo, o si `motivo_suspension = 'otro'` sin `motivo_suspension_texto`, entonces la base debe rechazar la fila con violación de CHECK.
- **Fuentes:** [00 §5.1]; [00 §6.5]; [00 §6.6]; [00 §6.7]; [00 §6.8]; [00 §7.2]; [00 §11 punto 7] (una bodega central); 01 RF-PLAT-010, RF-PLAT-011, RF-PLAT-060, RF-PLAT-081, RF-ADM-020 (campos de empresa y de plan); [PMD §3.1] (plan, suscripción, membresía, invitación).
- **Relacionados:** RF-BD-026 (espejos Better Auth); RF-API-008; RF-API-016.

**`empresa`** · RLS: Esp · Raíz (`id` es el `empresa_id` de todas las tablas)

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `id` | `uuid` | no | PK. También es `better_auth.organization.id` en texto (RF-BD-026) |
| `razon_social` | `text` | sí | CHECK largo 2 a 120 (01 RF-PLAT-011.CA1) |
| `nombre_fantasia` | `text` | no | Nombre visible en Abasto. CHECK largo 2 a 80 |
| `rut` | `rut` | sí | No es único entre empresas (01 RF-PLAT-011.CA7) |
| `rubro` | `text` | sí | Enum 00 §5.1: `distribuidora`, `ferreteria`, `repuestos`, `otro` |
| `estado` | `text` | no | Enum 00 §6.7: `activa`, `suspendida`, `por_eliminar`, `eliminada`. Defecto `activa` |
| `motivo_suspension` | `text` | sí | Enum 00 §5.1: `falta_de_pago`, `pedido_del_cliente`, `uso_indebido`, `otro`. CHECK: no nulo si `estado = 'suspendida'` |
| `motivo_suspension_texto` | `text` | sí | CHECK: no nulo si `motivo_suspension = 'otro'`. Solo lo ve el super-admin |
| `sistema_ventas` | `text` | sí | Enum de 01 (RF-PLAT-011.CA1; 00 §5.1): `bsale`, `defontana`, `nubox`, `laudus`, `softland`, `random`, `manager`, `odoo`, `otro`, `solo_excel` |
| `sistema_ventas_detalle` | `text` | sí | Hasta 80 caracteres. CHECK: nulo si `sistema_ventas` no es `otro` |
| `dolor_principal` | `text` | sí | Enum 00 §5.1: `quiebres`, `sobrestock`, `tiempo_pedidos` (lo llena 05, lo usa 04) |
| `corrida_vigente_id` | `uuid` | sí | FK desde B4 (T2-2): FK compuesta `(id, corrida_vigente_id)` → `corrida_motor(empresa_id, id)`, `DEFERRABLE INITIALLY DEFERRED`; B4 la agrega con `corrida_motor` y debe validar que la columna esté nula |
| `ultima_actividad_en` | `timestamptz` | sí | La actualiza la API con la regla de 01 RF-PLAT-013 (RF-API-002.CA8) |
| `origen_alta` | `text` | no | Enum 00 §5.1: `autoservicio`, `asistida`. Defecto `autoservicio` |
| `suspendida_en` | `timestamptz` | sí | |
| `estado_antes_de_eliminar` | `text` | sí | Enum: `activa`, `suspendida`. CHECK: no nulo si `estado = 'por_eliminar'` (01 RF-PLAT-082.CA3) |
| `eliminacion_pedida_en` | `timestamptz` | sí | |
| `eliminacion_pedida_por` | `uuid` | sí | FK `usuario` (la fila de `usuario` se anonimiza y no se borra, RF-BD-030.CA4) |
| `correo_oc_pausado_en` | `timestamptz` | sí | Pausa del envío de OC por correo (04 RF-COM-024.CA4); nulo = activo. Lo borra `POST /api/v1/plataforma/empresas/{id}/reanudar_correo_oc` |
| `eliminacion_pedida_por_tipo` | `text` | sí | Enum: `administrador`, `super_admin`. Parte del registro mínimo (01 RF-PLAT-083.CA2) |
| `eliminacion_programada_en` | `timestamptz` | sí | CHECK: no nulo si `estado = 'por_eliminar'`; nulo salvo en `por_eliminar` o `eliminada` (06 RF-SEG-028.CA3 conserva el valor en la fila `eliminada`; decisión T2-10 del plan B1). Nombre de 00 §5.1 |
| `eliminada_en` | `timestamptz` | sí | |
| `contrato_encargo_version` | `text` | sí | Versión del contrato de encargo aceptado (06 RF-SEG-027) |
| `contrato_encargo_aceptado_en` | `timestamptz` | sí | |
| `contrato_encargo_aceptado_por` | `uuid` | sí | FK `usuario` |
| `abastin_canal_aprobacion` | `text` | no | `app`, `correo` o `whatsapp` (05 RF-ABA-146); por defecto `app` |
| `abastin_aprobadores` | `uuid[]` | sí | Quiénes aprueban por enlace; nulo = todas las personas con `ordenes_compra.aprobar` |
| `abastin_monto_maximo_clp` | `monto_clp` | sí | Monto máximo de una OC que Abastin puede proponer; nulo = sin tope |
| `abastin_dias_revision` | `smallint[]` | no | Días ISO de la revisión diaria; por defecto los siete |
| `encargado_compras_id` | `uuid` | sí | FK `usuario`. El encargado de compras (05 RF-ABA-150); nulo = quien creó la empresa o el Administrador activo más antiguo. Se filtra al leer (membresía activa, rol Administrador o Comprador). Revisión `a7c3e9f1b5d2` |
| `encargado_reemplazo_id` | `uuid` | sí | FK `usuario`. CHECK distinto de `encargado_compras_id`. Las dos se anulan al quedar la empresa `eliminada` (disparador `app.empresa_eliminada_sin_encargado`) |
| [AE] | | | |

Índices: `(estado)`, `(ultima_actividad_en)`, `(rut) WHERE estado <> 'eliminada'` (marca "RUT repetido" del panel, 01 RF-ADM-002.CA1). Al quedar `eliminada` solo se conservan `id`, `estado`, `creado_en`, `eliminacion_pedida_en`, `eliminacion_programada_en`, `eliminada_en` y `eliminacion_pedida_por_tipo` (06 RF-SEG-028.CA3), más el conteo de filas borradas por tabla en el `detalle` de la auditoría `empresa.eliminada`; el resto se anula (RF-BD-030). El estado del onboarding no va aquí: vive en `onboarding` (§3.4.6).

Nota: cambiar solo `ultima_actividad_en` no sube `revision` ni toca `actualizado_en` ni `actualizado_por` (disparador `app.marcar_actualizacion_empresa`, que reemplaza a `app.marcar_actualizacion()` en esta tabla; decisión de la Tarea 10 del plan B1): cada acción auditada y cada ingreso la fijan (01 RF-PLAT-013.CA1) y no deben provocar un 412 espurio en `PATCH /api/v1/empresa`.

**`sucursal`** · [T] [AE] [BL] · RLS: E, Sp

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `codigo` | `text` | no | Código del cliente. Único sin distinguir mayúsculas `(empresa_id, lower(codigo)) WHERE eliminado_en IS NULL` (`uq_sucursal_codigo`; plan B1, Tarea 3, decisión 3d: 01 RF-PLAT-020.CA3) |
| `nombre` | `text` | no | Único sin distinguir mayúsculas `(empresa_id, lower(nombre)) WHERE eliminado_en IS NULL` (`uq_sucursal_nombre`; decisión 3d) |
| `rol` | `text` | no | Enum: `sucursal`, `bodega_central`. Defecto `sucursal`. Único parcial `(empresa_id) WHERE rol = 'bodega_central' AND eliminado_en IS NULL` |
| `vende_al_publico` | `boolean` | no | Defecto `true` |
| `activa` | `boolean` | no | Defecto `true` |
| `prioridad_reparto` | `smallint` | sí | CHECK ≥ 1. Uso: 03 |
| `region_codigo` | `text` | sí | Código ISO 3166-2:CL (por ejemplo `CL-RM`), nombre canónico de 00 §5.1. CHECK `region_codigo ~ '^CL-[A-Z]{2,3}$'`. Aplica feriados regionales (02 lo llama `region`; rige 00) |
| `comuna` | `text` | sí | Feriados de algunas comunas (02 RF-DAT-021.CA2) |
| `fecha_apertura` | `date` | sí | Historia mínima de una sucursal nueva (02) |
| `direccion` | `text` | sí | Dirección de despacho que va en la OC |
| `dias_semana_atencion` | `smallint[]` | no | Defecto `{1,2,3,4,5}`. CHECK no vacío y dentro de `{1..7}` (ISO, 1 = lunes). Prototipo: el calendario hábil de la sucursal vive aquí mientras no exista `calendario` (03 etapa 1) |
| `abre_feriados` | `boolean` | no | Defecto `false`. Prototipo, igual que la anterior |

Índices: `(empresa_id, activa)`. La unicidad de `codigo` y de `nombre` sin distinguir mayúsculas la comprueba además la API, con `casefold()` (que sí pliega la `Ñ`, a diferencia de `lower()` en una base con ordenación `C`) y bajo el candado de la fila de `empresa` (decisión T11-3); los únicos con `lower()` de esta tabla son su respaldo.

**`usuario`** · RLS: Esp · Sin `empresa_id`

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `id` | `uuid` | no | PK |
| `auth_user_id` | `text` | no | Único. Es `better_auth."user".id` (RF-BD-026) |
| `correo` | `correo` | no | Único. Espejo de `user.email` |
| `nombre` | `text` | sí | Espejo de `user.name` |
| `es_super_admin` | `boolean` | no | Espejo de `user.role = 'admin'`. Defecto `false` |
| `tiene_2fa` | `boolean` | no | Defecto `false`. Hasta B10 siempre `false`; desde B10 espejo de `user."twoFactorEnabled"` (B10, C3; decisión T2-1 del plan B1: la columna no se crea antes) |
| `ultimo_acceso_en` | `timestamptz` | sí | La actualiza la API |
| `terminos_version`, `terminos_aceptados_en` | `text`, `timestamptz` | sí | Aceptación de términos y política (01 RF-PLAT-007; 06 RF-SEG-026) |
| `ultima_empresa_id` | `uuid` | sí | FK simple `empresa`. Última empresa activa usada (01 RF-PLAT-012.CA1) |
| `creado_en`, `actualizado_en` | `timestamptz` | no | |
| `eliminado_en` | `timestamptz` | sí | Se fija en la baja de la cuenta (01 RF-PLAT-008) y al borrar una empresa para los usuarios sin otra membresía (06 RF-SEG-028): la fila queda con nombre "Usuario eliminado" y correo anónimo, y conserva su `id` |
| `correo_cambiado_en`, `segundo_factor_restablecido_en` | `timestamptz` | sí | (`segundo_factor_restablecido_en`: B10, C3; decisión T2-1 del plan B1) Último cambio de correo asistido y último restablecimiento de la 2FA (01 RF-ADM-043, RF-ADM-044); los escriben `app.cambiar_correo_usuario` y `app.restablecer_segundo_factor` |
| `revision` | `integer` | no | Defecto 1. Sube solo si cambia `nombre` o `correo` (disparador `app.subir_revision_usuario`, `BEFORE UPDATE`, no `SECURITY DEFINER`); la lee el `If-Match` de `PATCH /api/v1/usuarios/yo` (01 RF-PLAT-006.CA2; decisión de la Tarea 10 del plan B1) |

Solo escriben el trigger `app.espejo_usuario` y la API en `ultimo_acceso_en`, `ultima_empresa_id`, `terminos_version` y `terminos_aceptados_en` (grant por columna).

**`cambio_correo`** · RLS: Esp (contexto de plataforma, y lectura para los Administradores de las empresas del usuario) · Sin `empresa_id` · Dueño: 01 RF-ADM-044

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `id` | `uuid` | no | PK |
| `usuario_id` | `uuid` | no | FK `usuario` |
| `correo_nuevo` | `correo` | no | Distinto de todo `usuario.correo` |
| `motivo` | `text` | no | Cómo se verificó la identidad |
| `estado` | `text` | no | Enum 00 §6.8: `pendiente`, `aplicado`, `cancelado`. Único parcial `(usuario_id) WHERE estado = 'pendiente'` |
| `token_nuevo_hash`, `token_objecion_hash` | `text` | no | SHA-256 de los tokens de los enlaces; nunca el token |
| `confirmado_nuevo_en` | `timestamptz` | sí | La dirección nueva confirmó |
| `confirmaciones` | `jsonb` | no | Defecto `'[]'`. Por empresa: `empresa_id`, Administrador, decisión e instante |
| `causa_cancelacion` | `text` | sí | Enum: `no_fui_yo`, `rechazado_administrador`, `enlace_vencido`, `cancelado_super_admin` |
| `aplicado_en` | `timestamptz` | sí | |
| `creado_en`, `creado_por` | `timestamptz`, `uuid` | no | Quien lo pidió (super-admin) |

**`preferencia_aviso`** · [AE] · RLS: Esp (Up, §3.3.5) · Sin `empresa_id`: vale para todas las empresas del usuario (01 RF-PLAT-111.CA3)

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `usuario_id` | `uuid` | no | FK `usuario`. Único `(usuario_id, evento)` |
| `evento` | `text` | no | Uno de 00 §10.3 o de 01 §7.2. La API rechaza los marcados "Obligatorio" en 01 §7.2 |
| `por_correo` | `boolean` | no | Sin fila, rige el "Correo por defecto" de 01 §7.2 |

**`canal_persona`** · [T] · RLS: E, Sp y restrictivas «solo la propia persona escribe» · Revisión `c4e6a8b0d2f3` (B10)

El destino real de los avisos de Abastín a una persona en una empresa: su número de WhatsApp verificado o su conversación de Teams.
WhatsApp se verifica con un código que Abasto manda por el canal y la persona escribe en la app; Teams, con un código que la app
muestra y la persona le escribe al bot. Leen todos los roles de la empresa (para mandar los avisos); escribe solo `usuario_id =
app.usuario_actual()`. El webhook la busca entre empresas solo con `app.canal_avisos_pendientes`, `app.canal_por_codigo`, `app.canal_por_enlace` y
`app.canal_vinculos_de_destino`. Desde la revisión `d2e4f6a8b0c3`, WhatsApp también se vincula con un toque: el enlace
`wa.me` (o su QR) lleva un código de un solo uso (`enlace_hash`, 5 minutos) y el número real lo da el webhook firmado de Meta.

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `usuario_id` | `uuid` | no | FK `(empresa_id, usuario_id)` a `membresia`. Único `(empresa_id, usuario_id, canal)` |
| `canal` | `text` | no | Enum: `whatsapp`, `teams` |
| `destino` | `text` | sí | WhatsApp: E.164. Teams: la `serviceUrl` y el id de la conversación, separados por una barra vertical. Dato personal (inventario) |
| `destino_hash` | `text` | sí | SHA-256 de `canal:clave` (número o id de la conversación): lo que busca el webhook |
| `codigo_hash` | `text` | sí | SHA-256 del código vigente; nunca el código. Con `codigo_vence_en` |
| `codigo_vence_en` | `timestamptz` | sí | 10 minutos |
| `intentos` | `smallint` | no | Códigos equivocados; a los 5 hay que pedir otro |
| `enlace_hash` | `text` | sí | Solo WhatsApp: SHA-256 del código de un solo uso del enlace `wa.me` y su QR (unos 99 bits al azar); único entre los vigentes. Con `enlace_vence_en` (revisión `d2e4f6a8b0c3`) |
| `enlace_vence_en` | `timestamptz` | sí | 5 minutos |
| `verificado_en` | `timestamptz` | sí | Nulo: el destino no recibe avisos. CHECK: con destino |

Índices: `(canal, destino_hash)` de las verificadas y `(canal, codigo_hash)` con código.

**`dispositivo_conocido`** · [AE] · RLS: Esp (Up, §3.3.5) · Sin `empresa_id`: los navegadores con que entró la persona (proto/correos; Ley 21.719, minimización)

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `usuario_id` | `uuid` | no | FK `usuario` (borrado en cascada). Único `(usuario_id, huella)` |
| `huella` | `text` | no | HMAC-SHA256 en hex (64) del navegador legible y la red amplia, con clave derivada de `CURSOR_CLAVE_HMAC`. Ni IP ni user agent en claro |
| `visto_en` | `timestamptz` | no | Última entrada. Las de más de 180 días se purgan al entrar y en `correo.diario`, salvo la más reciente de cada persona (marca de que la cuenta tuvo dispositivos: una cuenta dormida que vuelve avisa). Se borran todas al eliminar la cuenta |

Índice: `(visto_en)`. La API con `app.usuario_actual()` (la anota el gancho de entrada de Better Auth); el trabajador, en contexto de plataforma, solo lee `id`, `usuario_id` y `visto_en` y borra (la purga). La usa el correo «entraste desde un dispositivo nuevo», que es de la cuenta (sin `empresa_id`).

**`suscripcion_push`** · [T][AE] · RLS: T, más la restrictiva de la persona para la API (`usuario_id = app.usuario_actual()`) · Las suscripciones Web Push de la app instalable (proto/pwa)

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `usuario_id` | `uuid` | no | FK `usuario` (borrado en cascada). Único `(empresa_id, usuario_id, endpoint)` |
| `endpoint` | `text` | no | `https://`, hasta 1000. Dirección de capacidad: nunca vuelve en una respuesta ni va en una URL |
| `clave_p256dh` | `text` | no | base64url (80 a 100) |
| `clave_auth` | `text` | no | base64url (16 a 32) |
| `navegador` | `text` | sí | Nombre legible, sin versión (hasta 80) |
| `expira_en` | `timestamptz` | sí | La que entrega el navegador; pasada, `push.enviar` la borra |
| `ultimo_envio_en` | `timestamptz` | sí | Lo marca `push.enviar` |

Índice: `(usuario_id)`. La API (`cuenta.propia`) ve y cambia solo las de la persona en la empresa activa; el trabajador lee las de la empresa del contexto, marca `ultimo_envio_en` y borra las vencidas (404/410 del servicio de push).

**`membresia`** · [T] [AE] · RLS: E, Sp, Pl-L

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `usuario_id` | `uuid` | no | FK `usuario`. Único `(empresa_id, usuario_id)` |
| `rol` | `text` | no | Enum: `administrador`, `comprador`, `encargado_sucursal` |
| `estado` | `text` | no | Enum 00 §6.8: `activa`, `desactivada`. Defecto `activa` |
| `invitacion_id` | `uuid` | sí | FK `invitacion` |
| `desactivada_en` | `timestamptz` | sí | |

Índices: `(usuario_id)`, `(empresa_id, rol, estado)`. Trigger diferido `app.exigir_administrador` (CA2). Las preferencias de aviso no van aquí: van en `preferencia_aviso` (00 §5.1).

**`membresia_sucursal`** · [T] [AI] · RLS: E, Sp · PK `(membresia_id, sucursal_id)`

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `membresia_id` | `uuid` | no | FK `membresia`. Trigger: la membresía debe tener rol `encargado_sucursal` |
| `sucursal_id` | `uuid` | no | FK `sucursal` |

Índices: `(empresa_id, sucursal_id)`.

**`invitacion`** · [T] [AE] · RLS: E, Sp

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `correo` | `correo` | no | Único parcial `(empresa_id, correo) WHERE estado = 'pendiente'` |
| `rol` | `text` | no | Enum igual a `membresia.rol` |
| `sucursal_ids` | `uuid[]` | no | Defecto `'{}'`. CHECK: `rol <> 'encargado_sucursal' OR cardinality(sucursal_ids) >= 1`. Trigger: todas de la empresa |
| `estado` | `text` | no | Enum 00 §6.8: `pendiente`, `aceptada`, `vencida`, `revocada`. Defecto `pendiente` |
| `vence_en` | `timestamptz` | no | `creado_en` + `invitacion_vigencia_dias_corridos` |
| `token_hash` | `text` | no | Único. SHA-256 en hexadecimal del token aleatorio; el token solo viaja en el correo |
| `invitada_por` | `uuid` | sí | FK `usuario`; nulo en el alta asistida hecha por el super-admin |
| `aceptada_en`, `revocada_en`, `correo_enviado_en` | `timestamptz` | sí | |
| `aceptada_por`, `revocada_por` | `uuid` | sí | FK `usuario` |
| `correo_error` | `text` | sí | Código del último error de envío, sin datos personales |
| `membresia_id` | `uuid` | sí | FK `membresia`, al aceptarse |

La tabla `better_auth.invitation` no se usa en la etapa 1 (RF-BD-026.CA5).

**`plan`** · RLS: G · Sin `empresa_id` · solo inserción: una fila por versión de un plan (01 RF-PLAT-060.CA1 y CA2, RF-ADM-005.CA3)

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `codigo` | `text` | no | Enum: `gratis`, `pago`. Único `(codigo, vigente_desde)` |
| `nombre` | `text` | no | |
| `limite_sucursales`, `limite_usuarios`, `limite_productos` | `integer` | no | CHECK ≥ 1. Valores de 00 §7.2 |
| `ia_tope_mensual_usd` | `numeric(10,2)` | no | CHECK ≥ 0 |
| `red_multisucursal`, `abastin_permanente`, `conectores`, `canales_mensajeria`, `cobro_en_linea` | `boolean` | no | Funciones de 00 §7.1 |
| `onboarding_conversacional` | `boolean` | no | Función de 05 RF-ABA-003: `prueba` `true`, `una_sucursal` y `pago` (Multisucursal) `false` (00 §7.1: en los planes de pago el alta es la llamada; 01 RF-PLAT-060.CA1 y CA3); `gratis`, solo para las empresas anteriores al 17-11-2026, `true` |
| `portal_b2b` | `boolean` | no | Defecto `false`. Pedido por portal B2B de proveedores (canal `portal` de 04 RF-COM-011: Abasto deja el archivo listo para cargar): `pago` y `corporativo` `true` (decisiones del fundador del 18-11-2026 y del 02-12-2026; Premium desde la revisión `c1e3a5b7d9f2`) |
| `precio_mensual_clp` | `monto_clp` | sí | `prueba` y `gratis` (histórico) 0; `una_sucursal` y `pago` nulo (precio a conversar, se acuerda por empresa) |
| `vigente_desde` | `timestamptz` | no | La versión vigente de un `codigo` es la de mayor `vigente_desde` ≤ ahora, leída solo con `app.plan_vigente(codigo)` (RF-BD-020.CA3) |
| `motivo` | `text` | sí | |
| [AI] | | | |

Un cambio de límites, funciones o precio es siempre una fila nueva con `vigente_desde` = ahora; la anterior no se modifica (auditoría `plan.version_creada`).

**`plan_asignado`** · [T] [AE] · RLS: E, Sp, Pl

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `plan_id` | `uuid` | no | FK `plan`: la versión vigente cuando se creó la fila (historia). C6 no usa esa versión: resuelve siempre la versión vigente del mismo `codigo` con `app.plan_vigente` (01 RF-PLAT-061.CA2 y CA3) |
| `desde` | `timestamptz` | no | Nombre canónico de 00 aunque es un instante |
| `hasta` | `timestamptz` | sí | CHECK `hasta > desde`. Único parcial `(empresa_id) WHERE hasta IS NULL` |
| `limites_propios` | `jsonb` | no | Defecto `'{}'`. CHECK con `app.limites_validos(limites_propios)` (CA7) |
| `precio_acordado_clp` | `monto_clp` | sí | |
| `forma_cobro` | `text` | sí | Enum: `transferencia`, `factura`, `en_linea`. CHECK `forma_cobro IS DISTINCT FROM 'en_linea'` hasta la etapa 4 |
| `activado_por` | `uuid` | sí | FK `usuario` (super-admin) |
| `solicitud_plan_pago_id` | `uuid` | sí | FK `solicitud_plan_pago` |
| `vence_en` | `timestamptz` | sí | Término de la prueba; solo en el plan `prueba` (decisión del fundador, 17-11-2026; 00 §7.2). CHECK `vence_en > desde` |
| `termina_en` | `timestamptz` | sí | El cliente canceló y el plan sigue hasta el fin de lo pagado: desde este instante C6 responde Gratis (decisión del fundador, 16-12-2026). CHECK `termina_en > desde`; nulo si y solo si `termino_pedido_en` es nulo |
| `termino_pedido_en` | `timestamptz` | sí | Cuándo canceló |
| `motivo` | `text` | sí | |

**`solicitud_plan_pago`** · [T] [AE] · RLS: E, Sp, Pl

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `estado` | `text` | no | Enum 00 §6.5: `solicitada`, `llamada_agendada`, `integrando`, `activo`, `descartada`, `cancelada`. Único parcial `(empresa_id) WHERE estado IN ('solicitada','llamada_agendada','integrando')` |
| `origen` | `text` | no | Enum: `desde_abasto`, `contacto_directo` |
| `contacto_nombre` | `text` | no | Dato personal |
| `contacto_correo` | `correo` | no | Dato personal |
| `contacto_telefono` | `text` | sí | Dato personal |
| `sucursales_estimadas` | `smallint` | sí | CHECK ≥ 1 |
| `fecha_llamada` | `date` | sí | La hora va en `notas` |
| `notas_cliente` | `text` | sí | Hasta 1.000 caracteres. Las escribe el Administrador al pedir el plan (01 RF-PLAT-070.CA1); visibles para A y P |
| `plan_codigo` | `text` | no | `una_sucursal`, `pago` (Premium) o `corporativo`, por defecto `pago`. El plan que eligió la empresa (decisiones del fundador del 17-11-2026 y del 18-11-2026; 00 §7.2) |
| `periodicidad` | `text` | no | Enum: `mensual`, `anual`. Defecto `mensual` (01 RF-PLAT-073.CA4) |
| `condiciones` | `jsonb` | sí | El precio en UF que vio la empresa al contratar (copia de `precios_planes` del plan) |
| `transferencia_confirmar_antes_de` | `timestamptz` | sí | En «1 sucursal»: hasta cuándo tiene el fundador para confirmar la transferencia |
| `transferencia_confirmada_en` | `timestamptz` | sí | |
| `transferencia_confirmada_por` | `uuid` | sí | FK `usuario` |
| `cancelada_en` | `timestamptz` | sí | CHECK `(estado = 'cancelada') = (cancelada_en IS NOT NULL)`. El cliente canceló su plan (spec 2026-11-27-cobro, §3) |
| `cancelada_por` | `uuid` | sí | FK `usuario` |
| `motivo_cancelacion` | `text` | sí | Hasta 500 caracteres, el que escribió el cliente |
| `notas` | `text` | sí | Nota interna del super-admin (la API no la devuelve a la empresa) |
| `motivo_descarte` | `text` | sí | Enum 00 §5.1: `no_responde`, `no_califica`, `precio`, `prefiere_gratis`, `retirada_por_cliente`, `otro`. CHECK: no nulo si `estado = 'descartada'` |
| `motivo_descarte_texto` | `text` | sí | CHECK: no nulo si `motivo_descarte = 'otro'` (01 RF-ADM-011.CA5) |
| `estado_cambiado_en` | `timestamptz` | no | Defecto `now()`. Se fija en cada transición (01 RF-ADM-011.CA8) |
| `agendada_en`, `integrando_en`, `activada_en`, `descartada_en` | `timestamptz` | sí | |
| `descartada_por` | `uuid` | sí | FK `usuario` |

Índices: `(estado, creado_en)`. Quien la pidió es `creado_por` (00 §5).

**`acceso_soporte`** · [T] [AE] · RLS: E, Sp, Esp (RF-BD-006.CA3)

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `estado` | `text` | no | Enum 00 §6.6: `solicitado`, `autorizado`, `rechazado`, `vencido`, `revocado`. Único parcial `(empresa_id) WHERE estado IN ('solicitado','autorizado')` |
| `alcance` | `text` | no | Enum: `lectura`, `lectura_escritura` |
| `motivo` | `text` | no | CHECK largo 10 a 500 (01 RF-ADM-040.CA1) |
| `duracion_horas` | `integer` | no | Pedida o fijada al autorizar. CHECK ≥ 1; la API la limita a `soporte_duracion_max_dias_corridos` × 24 |
| `solicitado_por` | `uuid` | sí | FK `usuario` (super-admin); nulo en autorización directa |
| `solicitud_vence_en` | `timestamptz` | sí | `creado_en` + `soporte_solicitud_vigencia_horas` |
| `autorizado_por` | `uuid` | sí | FK `usuario` (Administrador). Trigger `app.validar_autorizacion_soporte` (RF-BD-006.CA3) |
| `autorizado_en` | `timestamptz` | sí | |
| `vence_en` | `timestamptz` | sí | CHECK: no nulo si fue autorizado |
| `terminado_en` | `timestamptz` | sí | Instante del paso a `rechazado`, `revocado` o `vencido` |
| `terminado_por` | `uuid` | sí | FK `usuario`; nulo si lo hizo el sistema |

Índices: `(estado, vence_en)`.

**`auditoria`** · solo inserción · RLS: Esp (RF-BD-006.CA6). Especificación en RF-BD-021.

**`notificacion`** · [T] [AI] · RLS: E, Sp, U

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `usuario_id` | `uuid` | no | FK `usuario` |
| `evento` | `text` | no | Uno de 00 §10.3 |
| `entidad` | `text` | sí | Nombre de la tabla a la que se refiere |
| `entidad_id` | `uuid` | sí | |
| `texto` | `text` | no | Texto final para el usuario (00 §3.7) |
| `leida_en` | `timestamptz` | sí | |
| `requiere_correo` | `boolean` | no | Al crearla: verdadero si el evento es "Obligatorio" en 01 §7.2, o si `preferencia_aviso.por_correo` del usuario (leída con `app.preferencias_correo`) o, sin fila, el "Correo por defecto" de 01 §7.2 es verdadero |
| `enviada_por_correo_en` | `timestamptz` | sí | |
| `correo_intentos` | `smallint` | no | Defecto 0 |
| `cantidad_agrupada` | `integer` | no | Defecto 1. CHECK ≥ 1 (01 RF-PLAT-112.CA1) |
| `agrupacion_clave` | `text` | sí | Identificador del proceso que la originó (`corrida_id`, `carga_id` o el del trabajo). Único parcial `(empresa_id, usuario_id, evento, agrupacion_clave) WHERE agrupacion_clave IS NOT NULL` |

Índices: `(empresa_id, usuario_id, leida_en, creado_en DESC)`; parcial `(creado_en) WHERE requiere_correo AND enviada_por_correo_en IS NULL`.

**`alerta_plataforma`** · Ref · RLS: Esp (RF-BD-006.CA4)

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `empresa_id` | `uuid` | sí | FK `empresa`; nulo en alertas de toda la plataforma. Defecto `app.empresa_actual()`, para que el trabajador cree la alerta de su empresa sin nombrarla (RF-BD-006.CA4; plan B1, Tarea 3, decisión 3e) |
| `tipo` | `text` | no | Enum 00 §5.1: `sin_carga`, `corrida_fallida`, `tope_ia`, `limite_alcanzado`, `borrado_solicitado`, `borrado_fallido` (01); `feriados_faltantes` (02); `precio_ia_faltante` (05); `cola_atrasada`, `respaldo_fallido`, `disco_alto`, `ia_sin_saldo`, `gasto_ia_alto` (06); `correo_oc_pausado` (04 RF-COM-024.CA4; plan B1, Tarea 3, decisión 3e); `tarea_detenida` (06 RF-OPS-003.CA5 y RF-ARQ-007.CA7, sin empresa; robustez, 27-11-2026); `conector_fallido` [E2] y `pago_fallido` [E4] los agrega la migración de su etapa. Único parcial `(empresa_id, tipo) NULLS NOT DISTINCT WHERE estado = 'abierta'`, para que tampoco se dupliquen las alertas de toda la plataforma |
| `detalle` | `jsonb` | no | Solo fechas, conteos, códigos y valores de uso y límite; nunca datos comerciales (01 RF-ADM-030.CA5) |
| `estado` | `text` | no | Enum 00 §6.8: `abierta`, `atendida` |
| `abierta_en` | `timestamptz` | no | Defecto `now()` |
| `ultima_ocurrencia_en` | `timestamptz` | no | Defecto `now()` (01 RF-ADM-030.CA3) |
| `ocurrencias` | `smallint` | no | Defecto 1. CHECK ≥ 1 |
| `atendida_por` | `uuid` | sí | FK `usuario`; nulo si la cerró el sistema (01 RF-ADM-030.CA4) |
| `atendida_en` | `timestamptz` | sí | |
| `nota` | `text` | sí | Nota del super-admin, o "Se resolvió sola" en un cierre del sistema |
| `creado_en` | `timestamptz` | no | |

Índices: `(empresa_id, abierta_en DESC)` (06 RF-SEG-001.CA7; plan B1, Tarea 3, decisión 3e).

**`configuracion_plataforma`** · solo inserción · RLS: G

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `clave` | `text` | no | Claves de 00 §8 con nivel P (por ejemplo `iva_tasa`, `motor_reintentos_max`, `carga_tamano_max_mb`, `alerta_sin_carga_dias_habiles`, `precio_modelo_ia`, `enlace_agenda_externa`) y las nuevas de §10.2 |
| `valor` | `jsonb` | no | Validado contra el esquema de la clave |
| `vigente_desde` | `timestamptz` | no | Único `(clave, vigente_desde)`. Valor vigente: el de mayor `vigente_desde` ≤ `now()` |
| `motivo` | `text` | no | |
| [AI] | | | |

**`integracion_plan_pago`** · [AE] · RLS: solo plataforma (`integracion_plan_pago_plataforma`) · PK `empresa_id` [PROPUESTA, prototipo B2]

La integración a mano del sistema de ventas que hace el fundador mientras la solicitud de plan Pago está en `integrando` (decisión del fundador, 13-11-2026). La empresa no la ve. La reemplaza el conector de la etapa 2 (RF-BD-040).

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `empresa_id` | `uuid` | no | PK y FK `empresa` |
| `avance` | `text` | no | Enum: `pendiente`, `en_curso`, `lista`. Marca de seguimiento, no máquina de 00 §6 |
| `notas` | `text` | sí | Hasta 2.000 caracteres; nunca va a la auditoría |
| `avance_cambiado_en` | `timestamptz` | no | |
| [AE] | | | |

**`agenda_configuracion`** · [AE] · RLS: escribe solo plataforma (`agenda_configuracion_plataforma`); la lee cualquier contexto (`agenda_configuracion_lee`: no es de ninguna empresa y el cliente la necesita para sus horarios) · Sin `empresa_id` · Una fila (`id = 1`) [PROPUESTA, prototipo, 20-11-2026]

La agenda propia del fundador para la reunión de puesta en marcha (01 RF-PLAT-074). TODO(definitiva): sincronizar con su Google Calendar u Outlook.

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `id` | `smallint` | no | PK, siempre 1 |
| `duracion_minutos` | `smallint` | no | 15 a 240; por defecto 45 |
| `margen_minutos` | `smallint` | no | 0 a 120; por defecto 15. Tiempo libre después de cada reunión |
| `anticipacion_minima_horas` | `smallint` | no | 0 a 720; por defecto 24 |
| `anticipacion_maxima_dias_corridos` | `integer` | no | 1 a 90; por defecto 21 |
| `cambio_hasta_horas` | `smallint` | no | 0 a 168; por defecto 12. Hasta cuántas horas antes el cliente reprograma o cancela |
| `enlace_videollamada` | `text` | sí | `https://`, hasta 300 caracteres. Fijo (Meet, Teams o Zoom); se copia a cada reunión |
| `zona_horaria` | `text` | no | Siempre `America/Santiago` |

**`agenda_franja`** · [AI] · RLS: escribe solo plataforma; la lee cualquier contexto (`agenda_franja_lee`) · Sin `empresa_id`

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `dia_semana` | `smallint` | no | ISO, 1 (lunes) a 7 (domingo) |
| `hora_inicio`, `hora_fin` | `time` | no | Hora de Santiago; `hora_fin` > `hora_inicio`. Único `(dia_semana, hora_inicio)`; la API rechaza franjas que se pisan |

**`agenda_bloqueo`** · [AI] · RLS: solo plataforma · Sin `empresa_id`

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `fecha_desde`, `fecha_hasta` | `date` | no | `fecha_hasta` ≥ `fecha_desde`. Días sin reuniones (vacaciones); los feriados nacionales e irrenunciables de `feriado` se saltan solos |
| `motivo` | `text` | sí | Hasta 200 caracteres |

**`plantilla_whatsapp_aprobada`** · [AI] · RLS: solo plataforma · Sin `empresa_id` · Revisión `d2e4f6a8b0c3` (B10)

Las plantillas de `infra/whatsapp/plantillas.json` que el fundador marcó en el panel como aprobadas por Meta. No cambia el envío:
es la lista que él lleva para saber qué falta.

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `plantilla` | `text` | no | Único; `^[a-z0-9_]+$` y hasta 512 caracteres, el nombre de la plantilla en Meta |

**`reunion`** · [T] [AE] · RLS: E, Sp, Pl (y `reunion_plataforma_lee` para el trabajador) · Máquina `agendada → cancelada` (00 §6.8)

La reunión de puesta en marcha de una contratación Premium o Corporativo (01 RF-PLAT-074).

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `solicitud_plan_pago_id` | `uuid` | no | FK `(empresa_id, solicitud_plan_pago_id)`. Único parcial `uq_reunion_vigente (solicitud_plan_pago_id) WHERE estado = 'agendada'` |
| `estado` | `text` | no | `agendada`, `cancelada` |
| `inicia_en`, `termina_en` | `timestamptz` | no | `termina_en` > `inicia_en` |
| `bloqueo` | `tstzrange` | no | `[inicia_en, termina_en + margen)`. `ex_reunion_sin_choque EXCLUDE USING gist (bloqueo WITH &&) WHERE estado = 'agendada'`: dos reuniones agendadas nunca se pisan, también entre empresas y con dos clientes a la vez (23P01 → 409 `HORARIO_NO_DISPONIBLE`). Los horarios libres no leen `reunion` con la RLS del cliente: usan `app.agenda_ocupados` (§3.3.4), que solo devuelve rangos |
| `persona_nombre`, `persona_correo` | `text`, `correo` | no | Quién asiste por la empresa |
| `enlace_videollamada` | `text` | sí | Copia del de la agenda al agendar |
| `secuencia` | `integer` | no | `SEQUENCE` del `.ics`: sube al reprogramar y al cancelar (el `UID` es `reunion-<id>@abasto`) |
| `recordatorio_enviado_en` | `timestamptz` | sí | Lo marca el trabajador `agenda.recordatorios` 24 horas antes; reprogramar lo borra |
| `reprogramada_en`, `cancelada_en` | `timestamptz` | sí | |
| `cancelada_por` | `uuid` | sí | FK `usuario` |
| `motivo_cancelacion` | `text` | sí | Hasta 300 caracteres |

**`cobro`** · [T] [AE] · RLS: la empresa solo lee (E de lectura), Sp, Pl (fundador y trabajador escriben) · Máquina `pendiente → pagado | anulado` (00 §6.8)

El cobro mensual por transferencia de un plan de pago (spec 2026-11-27-cobro; adelanto de RF-BD-042 sin proveedor de pago). Lo
emite el trabajo diario solo si el fundador configuró un monto (`configuracion_plataforma.cobro_mensual`); si no, no hay filas.

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `plan_asignado_id` | `uuid` | no | FK `(empresa_id, plan_asignado_id)` |
| `periodo` | `date` | no | Primer día del mes cobrado. Único parcial `uq_cobro_periodo (empresa_id, periodo) WHERE estado <> 'anulado'` |
| `plan_codigo` | `text` | no | `una_sucursal`, `pago`, `corporativo` |
| `monto_lista_clp` | `monto_clp` | no | ≥ 1, en pesos enteros, antes del descuento |
| `descuento_pct` | `numeric(5,2)` | no | 0 a 100 |
| `monto_clp` | `monto_clp` | no | ≥ 1 y ≤ `monto_lista_clp` (nunca un cobro de $0), en pesos enteros, neto (+ IVA) |
| `vence_el` | `date` | no | ≥ `periodo` |
| `estado` | `text` | no | `pendiente`, `pagado`, `anulado` |
| `pagado_en`, `anulado_en` | `timestamptz` | sí | CHECK coherentes con `estado` |
| `pagado_por`, `anulado_por` | `uuid` | sí | FK `usuario` |
| `motivo_anulacion` | `text` | sí | 3 a 300 caracteres; obligatorio si `anulado` |

#### 3.4.2 Maestros

##### RF-BD-011 · Tablas de maestros y su integridad

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** crea las tablas de 00 §5.2. Los códigos del cliente son atributos únicos por empresa, nunca claves; el MOQ y el múltiplo están en unidades base y el costo de compra, por unidad de compra, como cotiza el proveedor (02 RF-DAT-014.CA1); las reglas que la base puede garantizar sola (un proveedor principal, equivalencias sin ciclos, días de pedido coherentes) se garantizan en la base.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe crear las tablas de esta sección con exactamente las columnas, tipos, nulos, claves, índices y políticas de la especificación.
  2. **CA2 (si no deseado).** Si se inserta un producto, proveedor o sucursal con un `codigo` igual al de otro no eliminado de la misma empresa, entonces la base debe rechazarlo (23505); un código de una fila con `eliminado_en` no nulo no debe impedirlo.
  3. **CA3 (por evento).** Cuando se marca `producto_proveedor.es_principal = true`, el trigger debe desmarcar el principal anterior del mismo producto y fijar `producto.proveedor_principal_id` en la misma transacción; si quedan dos principales activos para el mismo producto, la base debe rechazar la operación (23505).
  4. **CA4 (si no deseado).** Si una `producto_equivalencia` crea un ciclo (A → B → A, o A → B → C → A) o tiene `producto_antiguo_id = producto_nuevo_id`, entonces la base debe rechazarla con SQLSTATE `P0001` y mensaje `EQUIVALENCIA_CICLICA`.
  5. **CA5 (si no deseado).** Si un `dia_pedido_proveedor` trae a la vez `dias_semana` y `cada_dias_habiles`, o ninguno de los dos, entonces la base debe rechazarlo con violación de CHECK.
  6. **CA6 (si no deseado).** Si una `ruta_traslado` tiene el mismo origen y destino, o un `feriado` es `regional` sin `region_codigo`, entonces la base debe rechazarlo con violación de CHECK.
  7. **CA7 (si no deseado).** Si `producto_proveedor.factor` ≤ 0, `multiplo` ≤ 0 o `moq` < 0, o un costo o precio es negativo, entonces la base debe rechazar la fila con violación de CHECK.
- **Fuentes:** [00 §5.2]; [00 §3.5]; [EXP §7.4] (días de pedido, hora de corte, días de reparto); [EXP §7.7] (MOQ, múltiplo y factor en unidades base); [EXP §9.6] (sin ciclos); [PMD §3.2] (producto, proveedor, producto × proveedor).
- **Relacionados:** 02 (significado y carga de cada campo); 03 (uso en el cálculo).

**`producto`** · [T] [AE] [BL] · RLS: E, Sp

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `codigo` | `text` | no | Tal como viene del cliente, como texto (conserva ceros a la izquierda). Único `(empresa_id, codigo) WHERE eliminado_en IS NULL` |
| `codigo_normalizado` | `text` | no | `GENERATED ALWAYS AS (upper(btrim(codigo))) STORED`. Para los cruces y avisos de 02 |
| `descripcion` | `text` | sí | |
| `unidad_base` | `text` | no | Defecto `unidad` |
| `es_fraccionable` | `boolean` | no | Defecto `false` (metro, kilo; redondeo: 03) |
| `familia`, `marca` | `text` | sí | |
| `codigo_barras` | `text` | sí | Texto; ayuda a detectar reemplazos (EXP §9.6) |
| `estado_ciclo_vida` | `text` | no | Enum 00 §5.2: `activo`, `descontinuado`, `liquidacion`, `solo_a_pedido`, `reemplazado`. Defecto `activo` |
| `es_critico`, `es_estacional_declarado`, `es_importado` | `boolean` | no | Defecto `false` |
| `es_kit_virtual` | `boolean` | no | Defecto `false`. Kit que se arma al vender; no se compra (02) |
| `costo_unitario_clp`, `precio_venta_clp` | `monto_clp` | sí | CHECK ≥ 0. Por unidad base, sin IVA |
| `proveedor_principal_id` | `uuid` | sí | FK `proveedor`. Derivado de `producto_proveedor.es_principal` por trigger; la API no lo escribe |
| `estado_unidad` | `text` | no | Enum 02 RF-DAT-015.CA1: `sin_alertas`, `dudosa`, `confirmada`. Defecto `sin_alertas` |
| `senales_unidad` | `text[]` | no | Defecto `'{}'`. Códigos de 02 (`MARGEN_IMPLICITO`, `DECIMALES`, `OC_NO_MULTIPLO`, `DESCRIPCION_EMPAQUE`) |
| `unidad_confirmada_por` | `uuid` | sí | FK `usuario`. Reemplaza a `producto_proveedor.factor_confirmado_*` que pedía 03 (00 §5.2) |
| `unidad_confirmada_en` | `timestamptz` | sí | CHECK: no nulo si `estado_unidad = 'confirmada'` |
| `vida_util_dias_corridos` | `integer` | sí | CHECK > 0. Dato desde la etapa 1; su lógica llega en la etapa 4 |
| `historia_desde` | `date` | sí | Corte de historia por código reutilizado (02) |
| `origen_alta` | `text` | no | Enum 00 §5.2: `maestro`, `archivo`, `pantalla` |
| `venta_mensual_esperada` | `cantidad` | sí | CHECK ≥ 0. [u/mes] para el Paso 2 de un producto nuevo (03) |

Índices: `(empresa_id, codigo_normalizado)`, `(empresa_id, familia)`, `(empresa_id, marca)`, `(empresa_id, proveedor_principal_id)`, parcial `(empresa_id) WHERE estado_unidad = 'dudosa'`.

**`producto_equivalencia`** · [T] [AE] [BL] · RLS: E, Sp

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `producto_antiguo_id` | `uuid` | no | FK `producto`. Único `(empresa_id, producto_antiguo_id) WHERE eliminado_en IS NULL` |
| `producto_nuevo_id` | `uuid` | no | FK `producto`. CHECK distinto del antiguo |
| `factor` | `numeric(14,6)` | no | CHECK > 0. Unidades del nuevo por cada unidad del antiguo |
| `es_intercambiable` | `boolean` | no | |
| `fecha_desde` | `date` | no | |
| `origen` | `text` | no | Enum: `usuario`, `propuesta_confirmada`, `carga` |

Índices: `(empresa_id, producto_nuevo_id)`. Trigger anti-ciclo (CA4).

**`proveedor`** · [T] [AE] [BL] · RLS: E, Sp

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `codigo` | `text` | no | Único `(empresa_id, codigo) WHERE eliminado_en IS NULL`. Si el archivo no lo trae, 02 define cómo se deriva |
| `nombre` | `text` | no | |
| `rut` | `rut` | sí | |
| `correo_pedidos` | `correo` | sí | Destino del correo de la OC |
| `canal_pedido` | `text` | no | Enum: `correo`, `whatsapp`, `portal`; por defecto `correo`. Por dónde sale la OC aprobada (04 RF-COM-025, decisión del fundador del 18-11-2026) |
| `whatsapp_pedidos` | `text` | sí | WhatsApp de pedidos en E.164. CHECK `~ '^\+[1-9][0-9]{7,14}$'` |
| `portal_url` | `text` | sí | Portal B2B del proveedor. CHECK `~ '^https?://'` y hasta 500 caracteres. Abasto no entra al portal (TODO(definitiva): servicio aparte) |
| `telefono` | `text` | sí | |
| `es_importado` | `boolean` | no | Defecto `false` |
| `monto_minimo_clp`, `costo_flete_clp` | `monto_clp` | sí | CHECK ≥ 0. `costo_flete_clp` se muestra como «Costo de pedir»: flete o lo que cuesta ir a buscarlo, por pedido; lo ingresa la persona (confianza T3, 25-11-2026) |
| `contacto_nombre` | `text` | sí | Dato personal. CHECK hasta 120 caracteres (confianza T3) |
| `contacto_telefono` | `text` | sí | Dato personal. CHECK hasta 30 caracteres (confianza T3) |
| `dias_despacho` | `smallint[]` | sí | Días ISO en que despacha. CHECK `<@ {1..7}` (confianza T3) |
| `forma_envio` | `text` | sí | Enum: `despacho`, `retiro` (confianza T3) |
| `plazo_declarado_dias_habiles` | `dias_habiles` | sí | |
| `acepta_pedidos` | `text` | no | Enum: `dias_fijos`, `cualquier_dia`. Defecto `cualquier_dia` |
| `revision_defecto_dias_habiles` | `dias_habiles` | sí | Valor Pv de `revision_defecto_dias_habiles` (00 §8.2); nulo = el de la empresa |
| `oc_tolerancia_cierre_fraccion` | `fraccion` | sí | Valor Pv de 00 §8.4; nulo = el de la empresa |
| `entrega_solo_en_central` | `boolean` | no | Defecto `false`. Paso 12 (03) |
| `es_pedido_agrupado` | `boolean` | no | Defecto `false`. La pyme junta todo lo del proveedor en una OC; Paso 8 (05 OB10, 03) |

**`producto_proveedor`** · [T] [AE] [BL] · RLS: E, Sp

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `producto_id` | `uuid` | no | FK `producto`. Único `(empresa_id, producto_id, proveedor_id) WHERE eliminado_en IS NULL` |
| `proveedor_id` | `uuid` | no | FK `proveedor` |
| `codigo_proveedor` | `text` | sí | Código del producto en el catálogo del proveedor |
| `unidad_compra` | `text` | no | Defecto `unidad` |
| `factor` | `numeric(14,6)` | no | Defecto 1. CHECK > 0. Unidades base por unidad de compra |
| `moq` | `cantidad` | no | Defecto 0. CHECK ≥ 0. En unidades base |
| `multiplo` | `cantidad` | no | Defecto 1. CHECK > 0. En unidades base |
| `costo_compra_clp` | `monto_clp` | sí | CHECK ≥ 0. Por unidad de compra, sin IVA (02 RF-DAT-014.CA1). El costo por unidad base es `costo_compra_clp` / `factor`: con 12.000 por caja de 12, 1.000 por unidad base |
| `es_principal` | `boolean` | no | Defecto `false`. Único parcial `(empresa_id, producto_id) WHERE es_principal AND eliminado_en IS NULL` |
| `fecha_desde` | `date` | sí | |

Índices: `(empresa_id, proveedor_id)`.

**`calendario`** · [T] [AE] · RLS: E, Sp

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `sucursal_id` | `uuid` | sí | FK `sucursal`. Nulo = calendario de la empresa. Único `(empresa_id, coalesce(sucursal_id, '00000000-0000-0000-0000-000000000000'))` |
| `dias_semana_atencion` | `dias_semana` | no | Defecto `calendario_dias_semana_defecto` (lunes a viernes, `{1,2,3,4,5}`) |
| `abre_feriados` | `boolean` | no | Defecto `false`. Abre los feriados no irrenunciables (02) |

El registro crea la fila de la empresa. Una sucursal sin fila usa la de la empresa (regla de 02).

**`feriado`** · RLS: G · Sin `empresa_id`

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `fecha` | `date` | no | Único `(fecha, coalesce(region_codigo, ''), coalesce(comuna, ''))` |
| `nombre` | `text` | no | |
| `tipo` | `text` | no | Enum: `nacional`, `irrenunciable`, `regional` |
| `region_codigo` | `text` | sí | Código ISO 3166-2:CL. CHECK: no nulo si y solo si `tipo = 'regional'` |
| `comuna` | `text` | sí | CHECK: nulo si `tipo` no es `regional` (02 RF-DAT-021.CA1) |
| [AE] | | | |

**`dia_especial`** · [T] [AE] [BL] · RLS: E, Sp

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `sucursal_id` | `uuid` | sí | FK `sucursal`. Nulo = toda la empresa |
| `fecha` | `date` | no | Único `(empresa_id, coalesce(sucursal_id, nil), fecha) WHERE eliminado_en IS NULL` |
| `es_cerrado` | `boolean` | no | `true` = cierre propio; `false` = apertura especial |
| `motivo` | `text` | sí | |

**`dia_pedido_proveedor`** · [T] [AE] [BL] · RLS: E, Sp

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `proveedor_id` | `uuid` | no | FK `proveedor`. Único `(empresa_id, proveedor_id, coalesce(sucursal_id, nil)) WHERE eliminado_en IS NULL` |
| `sucursal_id` | `uuid` | sí | FK `sucursal`. Nulo = vale para todas |
| `dias_semana` | `dias_semana` | sí | CHECK de exclusión con `cada_dias_habiles` (CA5) |
| `cada_dias_habiles` | `smallint` | sí | CHECK > 0 |
| `hora_corte` | `time` | sí | Hora de America/Santiago |
| `dias_reparto` | `dias_semana` | sí | |

**`ruta_traslado`** · [T] [AE] [BL] · RLS: E, Sp · Se usa solo donde la empresa tiene `red_multisucursal`

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `sucursal_origen_id`, `sucursal_destino_id` | `uuid` | no | FK `sucursal`. CHECK distintos. Único `(empresa_id, sucursal_origen_id, sucursal_destino_id) WHERE eliminado_en IS NULL` |
| `plazo_dias_habiles` | `dias_habiles` | no | Defecto `plazo_traslado_defecto_dias_habiles` (1) |
| `dias_despacho` | `dias_semana` | sí | |
| `ciclo_despacho_dias_habiles` | `dias_habiles` | sí | R de la ruta cuando no hay días fijos; nulo = `ciclo_despacho_defecto_dias_habiles` (5). Campo nuevo para 02 y 03 |
| `costo_fijo_clp` | `monto_clp` | sí | CHECK ≥ 0. Por despacho |
| `costo_variable_clp` | `monto_clp` | sí | CHECK ≥ 0. Por unidad base trasladada [PROPUESTA; 03 confirma la base] |

**`sucursal_alias`** · [T] [AE] [BL] · RLS: E, Sp · Dueño del significado: 02 RF-DAT-019

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `texto_origen` | `text` | no | Texto del archivo normalizado (minúsculas, sin tildes ni signos, espacios simples). Único `(empresa_id, texto_origen) WHERE eliminado_en IS NULL` |
| `sucursal_id` | `uuid` | sí | FK `sucursal`. Nulo = ignorar las filas con ese texto (`SUCURSAL_IGNORADA`) |

**`cliente_relacionado`** · [T] [AE] [BL] · RLS: E, Sp · Dueño del significado: 02 RF-DAT-102

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `cliente_ref` | `text` | no | Seudónimo HMAC del RUT, igual que `venta.cliente_ref` (RF-BD-012.CA5). CHECK `^[0-9a-f]{64}$`. Único `(empresa_id, cliente_ref) WHERE eliminado_en IS NULL`. El RUT original no se guarda |
| `etiqueta` | `text` | no | Nombre que le da la pyme |
| `rut_enmascarado` | `text` | no | Por ejemplo `**.***.567-8` |

#### 3.4.3 Cargas y hechos

##### RF-BD-012 · Tablas de cargas, errores, mapeos y hechos

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** crea las tablas de 00 §5.3 para archivos y hechos. Cada hecho guarda la carga que lo trajo y la fila del archivo, tal como llegó (con signo y tipo de documento), para que el motor lo interprete con el mapeo vigente y cada número se pueda rastrear hasta su fila. El identificador del cliente final de una venta se guarda seudonimizado.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe crear las tablas de esta sección con exactamente las columnas, tipos, nulos, claves, índices y políticas de la especificación.
  2. **CA2 (si no deseado).** Si `carga_archivo.ruta_almacenamiento` no empieza con `empresas/<empresa_id>/cargas/<id>/`, o si una carga en un estado distinto de `recibida` tiene `hash` nulo, entonces la base debe rechazar la fila con violación de CHECK.
  3. **CA3 (si no deseado).** Si se inserta en `venta`, `foto_stock` o `comprometido` una segunda fila con la misma `carga_id` y `fila_origen`, entonces la base debe rechazarla (23505).
  4. **CA4 (ubicuo).** `foto_stock.stock_fisico` y `venta.cantidad` deben guardar el valor tal como llega, incluido el negativo, y la columna generada `foto_stock.es_negativo` debe valer `true` cuando `stock_fisico < 0`.
  5. **CA5 (ubicuo).** `venta.cliente_ref` debe guardar solo un seudónimo de 64 caracteres hexadecimales: HMAC-SHA256 del identificador normalizado del cliente con una clave secreta del ambiente y la `empresa_id`; el valor original no debe guardarse en ninguna tabla ni en el monitoreo, y la base debe rechazar con violación de CHECK un valor que no cumpla `^[0-9a-f]{64}$`.
  6. **CA6 (si no deseado).** Si una carga queda con más errores y advertencias que `carga_errores_max_guardados` (10.000 [PROPUESTA], clave de 02 §5.4), entonces el trabajador debe guardar solo los primeros 10.000 en `carga_error` por orden de fila y el total por código en `carga_archivo.errores_por_codigo`, y la carga debe mostrar el total real en `filas_con_error`.
  7. **CA7 (ubicuo).** `carga_error.valor` debe guardarse truncado a 200 caracteres.
  8. **CA8 (si no deseado).** Si se inserta un `mapeo_columnas` activo con el mismo `tipo_archivo` y `firma_encabezados` que otro activo de la empresa, entonces la base debe rechazarlo (23505).
- **Fuentes:** [00 §5.3]; [00 §6.3]; [ESP Arquitectura] ("archivo con errores no se usa y se explica fila por fila"; "datos personales mínimos"); [EXP §9.2] (hash, archivo repetido, duplicados); [EXP §9.3] (negativo se guarda y se marca); [EXP §9.8] (notas de crédito por referencia); [EXP §2.10 Paso 6] (concentración por cliente); [PMD §3.6] (importación y error de importación); [LEY 21.719] (minimización).
- **Relacionados:** RF-BD-013; RF-API-010; RF-API-019; clave `carga_errores_max_guardados` (02 §5.4).

**`carga_archivo`** · [T] [AE] · RLS: E, Sp, S (sucursal o quien subió)

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `tipo` | `text` | no | Enum 00 §5.3: `ventas`, `stock`, `productos`, `proveedores`, `producto_proveedor`, `ordenes_compra`, `recepciones`, `comprometido` |
| `sucursal_id` | `uuid` | sí | FK `sucursal`. Nulo si el archivo trae varias sucursales o es un maestro |
| `fecha_datos` | `date` | sí | Día de negocio que representa (stock y comprometido) |
| `fecha_desde`, `fecha_hasta` | `date` | sí | Rango que cubre (ventas, OC, recepciones). Se fija al validar. 02 deja de usar `periodo_desde` y `periodo_hasta` (00 §5.3) |
| `sucursales_en_archivo` | `uuid[]` | sí | Sucursales presentes en el archivo. Se fija al validar; la cobertura exacta va en `carga_cobertura` |
| `envio_id` | `uuid` | sí | Agrupa los archivos de un mismo envío (02 RF-DAT-040) |
| `es_foto_completa` | `boolean` | sí | La foto de stock trae todos los productos de la sucursal (02) |
| `filas_omitidas` | `integer` | sí | CHECK ≥ 0. Filas omitidas con su código, nunca en silencio (02 RF-DAT-055) |
| `nombre_archivo` | `text` | no | Nombre original. Nunca forma parte de la ruta de almacenamiento |
| `formato` | `text` | no | Enum de 02 RF-DAT-032.CA1: `csv`, `txt`, `xls`, `xlsx`, `xlsm` |
| `tamano_bytes` | `bigint` | no | CHECK > 0 y ≤ `carga_tamano_max_mb` × 1.048.576 (la API lo valida; la base guarda) |
| `ruta_almacenamiento` | `text` | no | CHECK de CA2 |
| `hash` | `text` | sí | SHA-256 hexadecimal del contenido. CHECK de CA2 |
| `hoja`, `fila_encabezado` | `text`, `integer` | sí | Detectados al leer |
| `encabezados` | `text[]` | sí | Encabezados tal como vienen |
| `firma_encabezados` | `text` | sí | SHA-256 de los encabezados normalizados y ordenados (normalización: 02) |
| `mapeo_columnas_id` | `uuid` | sí | FK `mapeo_columnas` |
| `mapeo_propuesto` | `jsonb` | sí | Propuesta de mapeo mientras está `esperando_mapeo` (encabezado → campo canónico, y su origen) |
| `filas_total`, `filas_validas`, `filas_con_error`, `filas_con_advertencia` | `integer` | sí | CHECK ≥ 0 |
| `errores_por_codigo` | `jsonb` | sí | Objeto código → número de filas |
| `estado` | `text` | no | Enum 00 §6.3: `recibida`, `esperando_mapeo`, `validando`, `rechazada`, `en_cuarentena`, `aceptada`, `descartada`, `reemplazada` |
| `motivo_cuarentena` | `text[]` | sí | Códigos de 02 (por ejemplo `ARCHIVO_PARCIAL`, `ARCHIVO_REPETIDO`, `SUCURSAL_FALTANTE`, y `REMITENTE_NUEVO` [E2], que libera solo un Administrador) |
| `origen` | `text` | no | Enum: `manual`, `conector`. CHECK `origen = 'manual'` hasta la etapa 2 |
| `subida_por` | `uuid` | sí | FK `usuario`; nulo solo con `origen = 'conector'` |
| `aceptada_en`, `liberada_en`, `descartada_en`, `reemplazada_en` | `timestamptz` | sí | `reemplazada_en` cuenta el plazo de purga de sus hechos (RF-BD-023.CA6) |
| `liberada_por`, `descartada_por` | `uuid` | sí | FK `usuario` |
| `motivo_liberacion` | `text` | sí | CHECK: no nulo si `liberada_en` no es nulo |
| `reemplazada_por_carga_id` | `uuid` | sí | FK `carga_archivo` |
| `intento` | `smallint` | no | Defecto 0. Intentos técnicos de procesamiento |
| `archivo_purgado_en` | `timestamptz` | sí | Cuándo se borró el archivo original del almacenamiento (RF-BD-025) |

Índices: `(empresa_id, tipo, estado, creado_en DESC)`, `(empresa_id, hash)`, `(empresa_id, sucursal_id, fecha_datos)`, `(empresa_id, envio_id)`.

**`carga_cobertura`** · [T] [AI] · RLS: E, Sp, S · la escribe el trabajador al validar · Dueño del significado: 02 RF-DAT-070 y RF-DAT-071

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `carga_id` | `uuid` | no | FK `carga_archivo` |
| `tipo_hecho` | `text` | no | Enum: `venta`, `foto_stock`, `comprometido`. Una foto de stock con columna de comprometido cubre los dos últimos |
| `sucursal_id` | `uuid` | no | FK `sucursal` |
| `fecha_desde`, `fecha_hasta` | `date` | no | CHECK `fecha_hasta >= fecha_desde`. En stock y comprometido, una fila por fecha (`fecha_desde = fecha_hasta`) |

Único `(carga_id, tipo_hecho, sucursal_id, fecha_desde)`. Índices: `(empresa_id, sucursal_id, tipo_hecho, fecha_desde, fecha_hasta)`. Es la base de la vigencia de C1 (RF-BD-013) y de la distinción entre "sin datos" y 0.

**`carga_error`** · [T] · RLS: E, Sp, H

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `carga_id` | `uuid` | no | FK `carga_archivo` |
| `fila` | `integer` | sí | Fila del archivo (la primera de datos es la siguiente al encabezado). Nulo = error del archivo completo |
| `columna` | `text` | sí | Encabezado del archivo |
| `valor` | `text` | sí | Truncado a 200 caracteres; se vacía al purgar el archivo original (RF-BD-025.CA1) |
| `codigo` | `text` | no | Catálogo de 02 (MAYÚSCULAS_CON_GUION_BAJO). Incluye `ERROR_PROCESAMIENTO` para una falla técnica agotada (RF-API-019.CA7) |
| `es_bloqueante` | `boolean` | no | `true` = error; `false` = advertencia |
| `mensaje` | `text` | no | Texto para el usuario (00 §3.7) |
| `creado_en` | `timestamptz` | no | |

Índices: `(empresa_id, carga_id, es_bloqueante, fila)`, `(empresa_id, carga_id, codigo)`.

**`mapeo_columnas`** · [T] [AE] · RLS: E, Sp

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `tipo_archivo` | `text` | no | Enum igual a `carga_archivo.tipo` |
| `firma_encabezados` | `text` | no | Único parcial `(empresa_id, tipo_archivo, firma_encabezados) WHERE activo` |
| `correspondencia` | `jsonb` | no | Objeto encabezado → campo canónico de 02 (o `null` = ignorar) |
| `origen` | `text` | no | Enum: `reglas`, `abastin`, `usuario` (quién propuso) |
| `confirmado_por` | `uuid` | no | FK `usuario` |
| `confirmado_en` | `timestamptz` | no | |
| `hoja` | `text` | sí | Hoja del libro (02 RF-DAT-041) |
| `fila_encabezado` | `integer` | sí | CHECK ≥ 1 |
| `separador` | `text` | sí | Enum: `;`, `,`, `\t`, `\|` (02 RF-DAT-032.CA3) |
| `formato_numero` | `text` | sí | Enum de 02 (por ejemplo `es_cl`, `en_us`) |
| `formato_fecha` | `text` | sí | Patrón de 02 (por ejemplo `dd-mm-aaaa`) |
| `montos_con_iva` | `boolean` | no | Defecto `false` (02 RF-DAT-016.CA3) |
| `tipo_stock` | `text` | sí | Enum: `fisico`, `disponible` |
| `cantidades_en_unidades_compra` | `boolean` | no | Defecto `false` |
| `valores` | `jsonb` | sí | Mapeo de valores (por ejemplo, estados de OC del sistema de la pyme → estados de Abasto); esquema de 02 RF-DAT-045 |
| `activo` | `boolean` | no | Defecto `true` |
| `ultimo_uso_en` | `timestamptz` | sí | |

**`carga_previa`** · [T] [AE] · RLS: E, Sp · [PROPUESTA, prototipo; TODO(definitiva): pasa a ser `carga_archivo` con el archivo en el almacenamiento]

Carga en dos pasos del prototipo (02 RF-DAT-040 a RF-DAT-046): el archivo espera aquí mientras la persona revisa el mapeo, la limpieza y los duplicados; nada se guarda en los hechos sin confirmar. Máquina: `subiendo → analizando → lista → confirmando → confirmada | rechazada`, `lista | rechazada → analizando`, `confirmando → lista`, y `subiendo | lista | rechazada → descartada`.

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `tipo` | `text` | no | `proveedores`, `productos`, `ventas`, `stock` |
| `nombre_archivo` | `text` | no | ≤ 255 |
| `tamano_bytes` | `bigint` | no | > 0 y ≤ `carga_tamano_max_mb` |
| `partes_esperadas` | `integer` | no | 1 a 1000 |
| `estado` | `text` | no | Máquina de arriba |
| `progreso` | `smallint` | no | 0 a 100 |
| `analisis` | `jsonb` | sí | Último análisis sin las filas: hojas, columnas con origen, limpieza, duplicados, errores, vista previa |
| `resultado` | `jsonb` | sí | Lo que dejó la confirmación |
| `mensaje_error` | `text` | sí | Por qué no se pudo leer |
| `intento` | `integer` | no | ≥ 0, defecto 0; sube al entrar a `analizando` o `confirmando`: la tarea de fondo trabaja solo en su intento (robustez, 27-11-2026) |
| `interrumpida_en` | `timestamptz` | sí | Cuándo se dio por interrumpida porque el proceso murió a mitad del paso; la limpia el paso siguiente |

**`carga_parte`** · [T] · RLS: E, Sp, H (su `carga_previa`) · [PROPUESTA, prototipo]

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `carga_previa_id` | `uuid` | no | FK `carga_previa`, borrado en cascada |
| `numero` | `integer` | no | ≥ 0; único `(carga_previa_id, numero)` |
| `contenido` | `bytea` | no | Hasta 1 MB (el tope de cuerpo de 06 RF-SEG-018.CA4) |
| `creado_en` | `timestamptz` | no | |

**`mapeo_columna`** · [T] [AE] · RLS: E, Sp · [PROPUESTA, prototipo; TODO(definitiva): `mapeo_columnas` con `firma_encabezados`]

Un encabezado confirmado por la empresa, para proponerlo en la próxima carga aunque cambien las demás columnas (02 RF-DAT-046.CA4).

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `tipo` | `text` | no | Igual que `carga_previa.tipo` |
| `encabezado` | `text` | no | Normalizado (02 §3.4.2), `^[a-z0-9]{1,200}$`; único `(empresa_id, tipo, encabezado)` |
| `campo` | `text` | sí | Campo canónico de 02 §3.4.1; nulo = "No usar esta columna" |

**`mapeo_documento`** · [T] [AE] [BL] · RLS: E, Sp

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `tipo_documento_origen` | `text` | no | Como viene en el archivo de ventas. Único `(empresa_id, tipo_documento_origen) WHERE eliminado_en IS NULL` |
| `efecto` | `text` | no | Enum 00 §5.3: `venta`, `devolucion`, `nota_credito_monto`, `traslado`, `consignacion`, `interno`, `excluir` |
| `descripcion` | `text` | sí | |

**`foto_stock`** · [T] · hecho · RLS: E, Sp, S

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `sucursal_id` | `uuid` | no | FK `sucursal` |
| `producto_id` | `uuid` | no | FK `producto` |
| `fecha_datos` | `date` | no | Stock al cierre de ese día (00 §3.4) |
| `stock_fisico` | `cantidad` | no | Tal como llega; puede ser negativo |
| `es_negativo` | `boolean` | no | `GENERATED ALWAYS AS (stock_fisico < 0) STORED` |
| `tipo_stock` | `text` | no | Enum: `fisico`, `disponible` (el del mapeo, 02 RF-DAT-071.CA4) |
| `stock_consignacion` | `cantidad` | sí | CHECK ≥ 0 (02 RF-DAT-071.CA2) |
| `costo_unitario_clp` | `monto_clp` | sí | Si el archivo trae costo (uso: 02 y 03) |
| `carga_id` | `uuid` | no | FK `carga_archivo` |
| `fila_origen` | `integer` | no | Único `(carga_id, fila_origen)` |
| `reemplazada_por_carga_id` | `uuid` | sí | FK `carga_archivo` (RF-BD-013) |
| `creado_en` | `timestamptz` | no | |

Índices: `(empresa_id, sucursal_id, producto_id, fecha_datos) WHERE reemplazada_por_carga_id IS NULL`, `(empresa_id, carga_id)`.

**`venta`** · [T] · hecho · RLS: E, Sp, S

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `sucursal_id` | `uuid` | no | FK `sucursal` |
| `producto_id` | `uuid` | no | FK `producto` |
| `fecha` | `date` | no | Día del documento |
| `cantidad` | `cantidad` | no | Tal como llega, con su signo. El motor aplica `mapeo_documento` |
| `tipo_documento_origen` | `text` | sí | |
| `granularidad` | `text` | no | Enum 00 §5.3: `documento`, `dia`, `mes`. CHECK: `numero_documento` no nulo si `granularidad = 'documento'` |
| `numero_documento` | `text` | sí | Nulo si la venta viene resumida por día o por mes |
| `linea` | `integer` | sí | |
| `documento_referencia` | `text` | sí | Documento original de una nota de crédito |
| `codigo_referencia_nc` | `text` | sí | Código 1, 2 o 3 del sistema de la pyme que dice si la nota de crédito devuelve unidades o solo monto (02 RF-DAT-101) |
| `cliente_ref` | `text` | sí | Seudónimo (CA5). CHECK `cliente_ref ~ '^[0-9a-f]{64}$'` |
| `monto_neto_clp` | `monto_clp` | sí | Sin IVA |
| `es_venta_especial` | `boolean` | no | Defecto `false`. Lo cambia solo una propuesta confirmada o la persona (02, 03) |
| `venta_especial_confirmada_por` | `uuid` | sí | FK `usuario` |
| `venta_especial_confirmada_en` | `timestamptz` | sí | |
| `carga_id` | `uuid` | no | FK `carga_archivo` |
| `fila_origen` | `integer` | no | Único `(carga_id, fila_origen)` |
| `reemplazada_por_carga_id` | `uuid` | sí | FK `carga_archivo` |
| `creado_en` | `timestamptz` | no | |

Índices: `(empresa_id, sucursal_id, producto_id, fecha) WHERE reemplazada_por_carga_id IS NULL`, `(empresa_id, sucursal_id, fecha) WHERE reemplazada_por_carga_id IS NULL`, `(empresa_id, tipo_documento_origen, numero_documento)`, `(empresa_id, carga_id)`.

**`comprometido`** · [T] · hecho · RLS: E, Sp, S

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `sucursal_id`, `producto_id` | `uuid` | no | FK |
| `fecha_datos` | `date` | no | |
| `cantidad` | `cantidad` | no | CHECK ≥ 0 |
| `carga_id` | `uuid` | no | FK `carga_archivo` |
| `fila_origen` | `integer` | no | Único `(carga_id, fila_origen)` |
| `reemplazada_por_carga_id` | `uuid` | sí | FK `carga_archivo` |
| `creado_en` | `timestamptz` | no | |

Índices: `(empresa_id, sucursal_id, producto_id, fecha_datos) WHERE reemplazada_por_carga_id IS NULL`.

**`conector`** · [T] [AE] · RLS: E, Sp, Pl-L · [PROPUESTA, prototipo: 02 RF-DAT-200 a RF-DAT-204]

El sistema de ventas y stock del cliente conectado (uno por empresa y tipo). Lo que trae entra por el mismo camino de la carga de Excel.

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `tipo` | `text` | no | `bsale`, `defontana`, `archivo`, `webhook`; único `(empresa_id, tipo)` |
| `nombre` | `text` | no | 1 a 80 caracteres |
| `activo` | `boolean` | no | Pausado = no se sincroniza ni recibe envíos; también al bajar a un plan sin `conectores` |
| `credenciales_cifradas` | `bytea` | sí | AES-GCM con datos asociados `empresa:conector`; nunca sale de la API |
| `credenciales_pista` | `text` | sí | Últimos 4 caracteres, ≤ 20 |
| `configuracion`, `mapeo_sucursales`, `avance` | `jsonb` | no | Sin secretos; `avance` es el cursor por tipo de dato (`ventas_hasta` no pasa la venta omitida más antigua) |
| `frecuencia_minutos` | `integer` | no | 15 a 1440 |
| `proxima_ejecucion_en`, `ultima_ejecucion_en`, `ultima_exitosa_en`, `conexion_probada_en` | `timestamptz` | sí | |
| `fallas_seguidas` | `smallint` | no | ≥ 0; desde `conector_fallas_seguidas_alerta` abre la alerta `conector_fallando` |
| `ultimo_error` | `text` | sí | ≤ 500, en palabras para la persona |

**`conector_ejecucion`** · [T] [AI] · RLS: E, Sp, H · [PROPUESTA, prototipo: 02 RF-DAT-204.CA1]

La bitácora visible de cada sincronización, prueba o envío del receptor.

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `conector_id` | `uuid` | no | FK `conector` (borrado en cascada) |
| `disparo` | `text` | no | `programada`, `manual`, `webhook`, `prueba` |
| `resultado` | `text` | no | `en_curso`, `exitosa`, `parcial`, `fallida`, `esperando_mapeo`; una `en_curso` de más de 30 minutos se cierra como `fallida` |
| `intentos` | `smallint` | no | ≥ 1 |
| `clave_idempotencia` | `text` | sí | ≤ 200; única `(conector_id, clave_idempotencia)`; un envío fallido la libera |
| `iniciada_en`, `terminada_en` | `timestamptz` | no / sí | |
| `detalle` | `jsonb` | no | Leídas, guardadas, omitidas y avisos por tipo de dato |
| `mensaje_error` | `text` | sí | ≤ 500 |

Índices: `(empresa_id, conector_id, iniciada_en DESC)`.

##### RF-BD-013 · Hechos versionados por carga y vistas del contrato C1

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** los hechos no se borran ni se pisan. La vigencia sigue la regla de 02 (RF-DAT-070 y RF-DAT-071): para cada sucursal, tipo de hecho y día manda la carga aceptada de mayor `creado_en` cuya cobertura (`carga_cobertura`) lo incluye, aunque se haya aceptado antes que otra más antigua. El motor lee los hechos solo a través de vistas que dejan fuera las cargas no aceptadas y las filas reemplazadas: esas vistas son el contrato C1.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe crear las vistas `abasto.v_venta_vigente`, `abasto.v_foto_stock_vigente` y `abasto.v_comprometido_vigente`, que devuelvan solo filas cuya carga está `aceptada` y cuyo `reemplazada_por_carga_id` es nulo, y la vista `abasto.v_cobertura_vigente` (`sucursal_id`, `tipo_hecho`, `fecha`, `carga_id` vigente), para que el motor distinga un día cubierto sin filas (venta 0, stock 0) de un día "sin datos"; todas con `security_invoker = true`.
  2. **CA2 (por evento).** Cuando una carga pasa a `aceptada` (directo o al liberarse de cuarentena), el trabajador debe, en la misma transacción: fijar `reemplazada_por_carga_id` = la nueva carga en las filas de otras cargas aceptadas con `creado_en` menor cuya cobertura se cruza con la de la nueva, y nunca en las de una carga con `creado_en` mayor; y fijar en las filas propias que caen en la cobertura de una carga aceptada con `creado_en` mayor el `reemplazada_por_carga_id` = esa carga más nueva (ejemplo de 02 RF-DAT-070.CA4).
  3. **CA3 (por evento).** Cuando, tras CA2, una carga aceptada queda sin ninguna fila vigente ni día de cobertura vigente, el trabajador debe pasarla a `reemplazada` con `reemplazada_por_carga_id` en la misma transacción (02 RF-DAT-070.CA5 y RF-DAT-071.CA7).
  4. **CA4 (si no deseado).** Si una carga está `en_cuarentena`, `validando`, `rechazada` o `descartada`, entonces ninguna de sus filas debe aparecer en las vistas de CA1.
  5. **CA5 (por evento).** Cuando una carga pasa a `descartada`, la API o el trabajador deben borrar sus filas de `venta`, `foto_stock`, `comprometido` y `carga_cobertura` en la misma transacción, porque nunca fueron hechos aceptados.
  6. **CA6 (si no deseado).** Si una carga con errores bloqueantes pasa a `rechazada`, entonces no debe existir ninguna fila de esa carga en las tablas de hechos (el trabajador inserta hechos solo de cargas sin errores bloqueantes).
  7. **CA7 (ubicuo).** Las vistas deben exponer también `carga_id` y `fila_origen`, para que la explicación de un número pueda citar la carga y la fila de donde salió.
- **Fuentes:** [00 §5] ("las tablas de hechos no se borran: se versionan por `carga_id` o `corrida_id`"); [00 §6.3]; [00 §10.2 C1]; 02 RF-DAT-070 y RF-DAT-071 (vigencia por cobertura y por `creado_en`; "sin datos" nunca es 0); [PMD §1.7] comprobado en A:services/excel_loader.py:455-465 (reemplazo total del prototipo).
- **Relacionados:** tabla `carga_cobertura`; RF-API-019; 02 (reglas de vigencia, que este requisito aplica físicamente).

#### 3.4.4 Compras y traslados

##### RF-BD-014 · Tablas de órdenes de compra, recepciones y traslados

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** crea las tablas de 00 §5.3 para compras y traslados. Las cantidades derivadas (unidades base de la línea, monto, saldo) son columnas calculadas por la base, y lo recibido se suma desde las recepciones con un trigger, de modo que nunca se contradicen. Los números de OC y de traslado son correlativos por empresa, sin huecos ni repetidos.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe crear las tablas de esta sección con exactamente las columnas, tipos, nulos, claves, índices y políticas de la especificación.
  2. **CA2 (ubicuo).** `orden_compra_linea.cantidad` debe ser la columna generada `cantidad_unidades_compra × factor`, `monto_linea_clp` la generada `cantidad_unidades_compra × factor × costo_unitario_clp` y `saldo` la generada `greatest(0, cantidad_unidades_compra × factor − cantidad_recibida − cantidad_cancelada)` (una columna generada no puede usar otra generada, por eso se repite el producto).
  3. **CA3 (por evento).** Cuando se inserta, cambia o borra una `recepcion_linea` (registro o corrección de una recepción, 04 RF-COM-016), el trigger debe recalcular `orden_compra_linea.cantidad_recibida` como la suma de sus `recepcion_linea` en la misma transacción.
  4. **CA4 (si no deseado).** Si `cantidad_cancelada` supera `greatest(0, cantidad − cantidad_recibida)`, o una `recepcion_linea` tiene cantidad ≤ 0, entonces la base debe rechazar la fila con violación de CHECK.
  5. **CA5 (por evento).** Cuando se crea una OC o un traslado, la API debe obtener su `numero` con `UPDATE abasto.correlativo SET ultimo = ultimo + 1 … RETURNING ultimo` en la misma transacción, de modo que una transacción revertida no deje hueco y dos simultáneas no repitan número.
  6. **CA6 (si no deseado).** Si una `recepcion` tiene una `sucursal_id` distinta de la `sucursal_destino_id` de su OC, o un traslado tiene el mismo origen y destino, entonces la base debe rechazarlo.
  7. **CA7 (por evento).** Cuando cambian las líneas de una OC, el trigger debe recalcular `orden_compra.monto_total_clp` como la suma de `monto_linea_clp` en la misma transacción.
  8. **CA8 (si no deseado).** Si una OC con `origen = 'abasto'` pasa a `enviada` sin `fecha_envio`, `medio_envio` ni `aprobada_por`, o una OC con `origen = 'externa'` tiene `medio_envio` distinto de `externo`, entonces la base debe rechazarla con violación de CHECK. En una OC con `origen = 'abasto'`, `medio_envio` puede ser `pdf`, `excel`, `correo` o `externo` (enviada por WhatsApp, un portal u otro medio después de descargarla, 04 RF-COM-012.CA1).
- **Fuentes:** [00 §5.3]; [00 §6.1]; [00 §6.2]; [EXP §7.1] (saldo de línea, tolerancia de cierre); [PMD §3.3] (orden de compra y recepción).
- **Relacionados:** RF-COM-020 (atraso); RF-BD-015; RF-API-012; RF-API-013.

**`orden_compra`** · [T] [AE] · RLS: E, Sp, S (`sucursal_destino_id`)

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `numero` | `integer` | no | Correlativo por empresa (CA5). Único `(empresa_id, numero)` |
| `numero_externo` | `text` | sí | Número del sistema de la pyme en una OC externa. Único parcial `(empresa_id, numero_externo) WHERE numero_externo IS NOT NULL` |
| `proveedor_id` | `uuid` | no | FK `proveedor` |
| `sucursal_destino_id` | `uuid` | no | FK `sucursal` |
| `estado` | `text` | no | Enum 00 §6.1 |
| `es_atrasada` | `boolean` | no | Defecto `false` (RF-COM-020) |
| `origen` | `text` | no | Enum: `abasto`, `externa` |
| `corrida_id` | `uuid` | sí | FK `corrida_motor`: corrida de la que nació |
| `carga_id` | `uuid` | sí | FK `carga_archivo` (OC externa) |
| `monto_total_clp` | `monto_clp` | no | Defecto 0. Trigger (CA7) |
| `fecha_envio`, `fecha_confirmada` | `date` | sí | |
| `medio_envio` | `text` | sí | Enum: `pdf`, `excel`, `correo`, `externo`, `whatsapp`, `portal` (04 RF-COM-025) |
| `enviada_por`, `aprobada_por` | `uuid` | sí | FK `usuario` |
| `enviada_en`, `aprobada_en`, `cerrada_en`, `anulada_en` | `timestamptz` | sí | |
| `motivo_rechazo`, `motivo_anulacion` | `text` | sí | |
| `motivo_cierre` | `text` | sí | Catálogo de motivos de cierre de 04 §3.0 |
| `motivo_cierre_texto` | `text` | sí | CHECK: no nulo si `motivo_cierre = 'OTRO'` |
| `notas` | `text` | sí | Texto plano para el proveedor, hasta `oc_notas_max_caracteres` (500). Nombre canónico de 00 §5.3 (04 deja de usar `observaciones`) |
| `correo_para` | `correo[]` | sí | Destinatarios del envío por correo (04 deja de usar `correo_envio`) |
| `correo_estado` | `text` | sí | Enum 00 §5.3: `pendiente`, `enviado`, `fallido`, `rebotado`. `rebotado` reemplaza a `tiene_rebote_correo` de 04 (RF-COM-011.CA6) |
| `correo_enviado_en` | `timestamptz` | sí | |
| `correo_error` | `text` | sí | Código y texto del proveedor de correo, sin datos personales |
| `aprobacion_token_hash` | `text` | sí | SHA-256 del enlace de aprobación de un solo uso (05 RF-ABA-146); nunca el token. Único si no es nulo |
| `aprobacion_token_vence_en` | `timestamptz` | sí | Vencimiento del enlace; nulo junto con el hash |
| `proveedor_enlace_hash` | `text` | sí | SHA-256 del nonce del último enlace firmado que recibió el proveedor (04 RF-COM-026); nunca el enlace. El enlace solo sirve si su nonce es este |
| `proveedor_confirmada_en` | `timestamptz` | sí | El proveedor confirmó la fecha por su enlace. CHECK: nulo junto con `proveedor_fecha_entrega` |
| `proveedor_fecha_entrega` | `date` | sí | La fecha que confirmó o propuso el proveedor. No cambia cantidades ni saldo |
| `proveedor_despachada_en` | `timestamptz` | sí | El proveedor marcó "despachado". CHECK: solo con `proveedor_confirmada_en` |
| `portal_cargada_en` | `timestamptz` | sí | La persona pulsó "Ya lo cargué" en una OC de un proveedor con portal (04 RF-COM-025.CA3) |

Índices: `(empresa_id, estado)`, `(empresa_id, proveedor_id, estado)`, `(empresa_id, sucursal_destino_id, estado)`, parcial `(empresa_id) WHERE es_atrasada`.

**`orden_compra_linea`** · [T] [AE] · RLS: E, Sp, H

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `orden_compra_id` | `uuid` | no | FK `orden_compra`. Único `(orden_compra_id, producto_id, tipo_linea)` (bloque 4: un producto puede ir como reposición y como calzada en la misma OC) |
| `tipo_linea` | `text` | no | Defecto `reposicion`. Enum: `reposicion` (lo que sugiere 03), `calzada` (compra para el pedido confirmado de un cliente, `compra_calzada`) y `pedido_sucursal` (lo que pidió un Encargado, `solicitud_sucursal`). Rehacer el borrador desde la corrida solo toca las `reposicion` (decisión del fundador del bloque 4) |
| `producto_id` | `uuid` | no | FK `producto` |
| `producto_proveedor_id` | `uuid` | sí | FK `producto_proveedor`: condiciones usadas |
| `codigo_proveedor`, `unidad_compra` | `text` | sí, no | Copia al crear la línea (lo que ve el proveedor no cambia si cambia el maestro) |
| `cantidad_unidades_compra` | `cantidad` | no | CHECK ≥ 0 (en borrador puede ser 0) |
| `factor` | `numeric(14,6)` | no | CHECK > 0 |
| `cantidad` | `cantidad` | no | Generada (CA2) |
| `costo_unitario_clp` | `monto_clp` | no | CHECK ≥ 0. Por unidad base: `producto_proveedor.costo_compra_clp` / `factor` al crear la línea (RF-API-012.CA3) |
| `monto_linea_clp` | `monto_clp` | no | Generada (CA2) |
| `cantidad_confirmada` | `cantidad` | sí | Lo que confirmó el proveedor |
| `cantidad_recibida` | `cantidad` | no | Defecto 0. Trigger (CA3) |
| `cantidad_cancelada` | `cantidad` | no | Defecto 0 |
| `saldo` | `cantidad` | no | Generada (CA2) |
| `fecha_esperada` | `date` | sí | RF-COM-020.CA1 |
| `es_atrasada` | `boolean` | no | Defecto `false` |
| `atraso_notificado_en` | `timestamptz` | sí | Evita emitir `oc.atrasada` dos veces (RF-COM-020.CA4) |
| `cantidad_sugerida` | `cantidad` | sí | Sugerido del motor al crear la línea |
| `resultado_motor_id` | `uuid` | sí | FK `resultado_motor`. Protege la fila del resultado de la purga (RF-BD-023.CA4) |
| `ajuste_manual_id` | `uuid` | sí | FK `ajuste_manual` |
| `motivo_cambio` | `text` | sí | Catálogo de motivos de cambio de 04 §3.0: por qué la cantidad difiere de la sugerida |
| `motivo_cambio_texto` | `text` | sí | CHECK: no nulo si `motivo_cambio = 'OTRO'` |
| `es_relleno` | `boolean` | no | Defecto `false`. Entró por el relleno del monto mínimo (04 RF-COM-004.CA4) |
| `es_referencial` | `boolean` | no | Defecto `false`. El par estaba en rojo (04 RF-SUG-006) |
| `referencial_confirmada_por` | `uuid` | sí | FK `usuario`. Quien confirmó el número referencial (04 RF-SUG-006.CA5) |
| `tiene_excepcion_proveedor` | `boolean` | no | Defecto `false` (04 RF-COM-003.CA4) |
| `excepcion_texto` | `text` | sí | CHECK: no nulo si `tiene_excepcion_proveedor` |
| `banderas` | `text[]` | no | Defecto `'{}'`. Banderas de línea de OC del catálogo de 03 RF-MOT-132 (`SIN_CONDICIONES_PROVEEDOR`, `EXCEPCION_PROVEEDOR`) más `COSTO_SIN_DATO` y `REFERENCIAL`; 04 §5.6 |

Índices: `(empresa_id, producto_id)`, parcial `(empresa_id, orden_compra_id) WHERE saldo > 0`.

**`recepcion`** · [T] [AE] · RLS: E, Sp, S

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `orden_compra_id` | `uuid` | no | FK `orden_compra` |
| `sucursal_id` | `uuid` | no | FK `sucursal`. Igual al destino de la OC (CA6) |
| `fecha_recepcion` | `date` | no | |
| `origen` | `text` | no | Enum 00 §5.3: `marcada`, `inferida_confirmada`, `carga` |
| `registrada_por` | `uuid` | sí | FK `usuario`; nulo con `origen = 'carga'` |
| `numero_documento` | `text` | sí | Guía o factura del proveedor |
| `carga_id` | `uuid` | sí | FK `carga_archivo` |
| `propuesta_id` | `uuid` | sí | FK `propuesta` (recepción inferida confirmada) |
| `es_fecha_de_carga` | `boolean` | no | Defecto `false`. La fecha no es real y no sirve para medir el plazo (02, 03) |
| `motivo_correccion` | `text` | sí | Último motivo de una corrección (04 RF-COM-016.CA1); el antes y el después quedan en `auditoria` |

Índices: `(empresa_id, orden_compra_id)`, `(empresa_id, sucursal_id, fecha_recepcion)`. Una recepción y sus líneas se pueden corregir solo mientras la OC está en `recepcion_parcial` (04 RF-COM-016; RF-API-012).

**`recepcion_linea`** · [T] [AE] · RLS: E, Sp, H

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `recepcion_id` | `uuid` | no | FK `recepcion`. Único `(recepcion_id, orden_compra_linea_id)` |
| `orden_compra_linea_id` | `uuid` | no | FK `orden_compra_linea` |
| `producto_id` | `uuid` | no | FK `producto`. Trigger: igual al de la línea |
| `cantidad` | `cantidad` | no | CHECK > 0 |

**`orden_compra_pregunta_recepcion`** · [T] [AE] · RLS: E, Sp, S (decisión del fundador del 05-12-2026, 04 RF-COM-035)

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `orden_compra_id` | `uuid` | no | FK `orden_compra`, ON DELETE CASCADE. Único `(empresa_id, orden_compra_id)`: una fila por OC |
| `sucursal_id` | `uuid` | no | FK `sucursal`. Copia del destino de la OC (para la RLS por sucursal) |
| `primera_pregunta_dia` | `date` | sí | Primer día hábil con aviso sin respuesta; nulo al responder o al registrar una recepción. Una serie que empezó antes de la fecha esperada vigente no cuenta |
| `ultimo_aviso_dia` | `date` | sí | Día del último aviso: uno por OC y día |
| `avisos_enviados` | `smallint` | no | Defecto 0, CHECK ≥ 0. Vuelve a 0 al responder o al registrar una recepción |
| `preguntar_desde` | `date` | sí | Fecha nueva de «No ha llegado» o el día hábil siguiente a una respuesta o recepción. Solo corre la pregunta hacia adelante: si la fecha esperada (RF-COM-020) es posterior, manda esa |
| `fecha_nueva` | `date` | sí | La fecha que dio la persona con «No ha llegado»; nula con otra respuesta. Pasa a ser la fecha esperada (y del atraso) mientras el proveedor no confirme otra después de `respondida_en` |
| `ultima_respuesta` | `text` | sí | CHECK: `completo`, `parcial`, `no_llego` (no es una máquina de estados) |
| `respondida_por` | `uuid` | sí | FK `usuario` |
| `respondida_en` | `timestamptz` | sí | |

**`traslado`** · [T] [AE] · RLS: E, Sp, S (origen o destino)

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `numero` | `integer` | no | Correlativo por empresa. Único `(empresa_id, numero)` |
| `sucursal_origen_id`, `sucursal_destino_id` | `uuid` | no | FK `sucursal`. CHECK distintos |
| `estado` | `text` | no | Enum 00 §6.2: `borrador`, `aprobado`, `en_preparacion`, `enviado`, `recibido_parcial`, `recibido`, `anulado` (decisión del fundador del 18-11-2026) |
| `tipo` | `text` | no | Enum: `reparto_central`, `entre_sucursales` |
| `corrida_id` | `uuid` | sí | FK `corrida_motor` |
| `fecha_envio`, `fecha_recepcion` | `date` | sí | |
| `tiene_diferencia`, `es_atrasado` | `boolean` | no | Defecto `false` |
| `aprobado_por`, `preparado_por`, `enviado_por`, `recibido_por` | `uuid` | sí | FK `usuario`. Nuevos `aprobado_por` y `preparado_por` (18-11-2026) |
| `aprobado_en`, `preparado_en`, `enviado_en`, `recibido_en` | `timestamptz` | sí | |
| `motivo_anulacion`, `notas` | `text` | sí | |

Índices: `(empresa_id, estado)`, `(empresa_id, sucursal_destino_id, estado)`, `(empresa_id, sucursal_origen_id, estado)`.

**`traslado_linea`** · [T] [AE] · RLS: E, Sp, H

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `traslado_id` | `uuid` | no | FK `traslado`. Único `(traslado_id, producto_id)` |
| `producto_id` | `uuid` | no | FK `producto` |
| `cantidad_sugerida` | `cantidad` | sí | Lo que sugirió 03 (nombre canónico de 00 §5.3; reemplaza a `cantidad_propuesta`) |
| `cantidad_enviada`, `cantidad_recibida` | `cantidad` | sí | CHECK ≥ 0. `cantidad_enviada` es lo que se va a mandar hasta `enviado` y lo que salió desde ahí; `cantidad_recibida` suma las filas de `traslado_recepcion` |
| `costo_unitario_clp` | `monto_clp` | sí | Nuevo (18-11-2026): el costo del producto al crear la línea, para el valor del traslado y la plata liberada de 04 RF-TRA-009 |
| `motivo_cambio` | `text` | sí | Catálogo de motivos de cambio de 04 §3.0 |
| `motivo_cambio_texto` | `text` | sí | CHECK: no nulo si `motivo_cambio = 'OTRO'` |
| `resultado_traslado_id` | `uuid` | sí | FK `resultado_traslado` |

**`traslado_recepcion`** · [T] [AI] · RLS: E, Sp, H · Nueva (decisión del fundador del 18-11-2026)

Cada recepción de una línea con su fecha: un traslado se puede recibir en partes (`recibido_parcial`), y lo recibido después de la última foto de stock del destino sigue contando como tránsito, igual que en la OC (00 §4.3).

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `traslado_id` | `uuid` | no | FK `traslado` |
| `traslado_linea_id` | `uuid` | no | FK `traslado_linea` |
| `producto_id` | `uuid` | no | FK `producto`. Igual al de la línea |
| `fecha_recepcion` | `date` | no | No futura ni anterior a `fecha_envio` |
| `cantidad` | `cantidad` | no | CHECK > 0 |

**`compra_calzada`** · [T] [AE] · RLS: E, Sp, S · Nueva (decisión del fundador del bloque 4)

Una compra contra un pedido confirmado de un cliente (04 RF-COM-030). Va a la OC del proveedor principal como línea `calzada` y, desde que la OC sale y hasta que se entrega, su cantidad suma al comprometido del par (03 RF-MOT-020).

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `sucursal_id`, `producto_id` | `uuid` | no | FK |
| `cantidad` | `cantidad` | no | CHECK > 0 |
| `referencia_cliente` | `text` | no | 1 a 120 caracteres. Texto libre (ej. N° de cotización); no se pide ningún dato personal |
| `necesita_para` | `date` | no | Fecha en que el cliente lo necesita |
| `estado` | `text` | no | Defecto `pendiente`. Enum: `pendiente` (por agregar a la OC), `en_orden`, `entregada`, `anulada`. Máquina: `pendiente` → `en_orden` \| `anulada`; `en_orden` → `pendiente` \| `entregada` \| `anulada` |
| `orden_compra_linea_id` | `uuid` | sí | FK `orden_compra_linea`. CHECK no nulo en `en_orden`. Sin acción al borrar: la API suelta la calzada (vuelve a `pendiente`) antes de quitar la línea |
| `fecha_entrega` | `date` | sí | CHECK no nulo si y solo si `estado = 'entregada'`. La venta de ese día se separa como especial (03 RF-MOT-020) |
| `nota` | `text` | sí | ≤ 300 caracteres |

Índices: `(empresa_id, estado)`, `(empresa_id, orden_compra_linea_id)`.

**`solicitud_sucursal`** · [T] [AE] · RLS: E, Sp, S · Nueva (decisión del fundador del bloque 4)

Lo que un Encargado pide para su sucursal (04 RF-COM-031). El Comprador la ve en el borrador de la OC como línea `pedido_sucursal` y la acepta, la ajusta o la rechaza; el Encargado no aprueba órdenes.

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `sucursal_id` | `uuid` | no | FK |
| `producto_id` | `uuid` | sí | FK. Nulo si el producto no está en el catálogo |
| `texto_producto` | `text` | sí | ≤ 200 caracteres. CHECK: `producto_id` o `texto_producto` |
| `cantidad` | `cantidad` | no | CHECK > 0 |
| `motivo` | `text` | no | 1 a 300 caracteres: para qué lo necesita |
| `estado` | `text` | no | Defecto `pendiente`. Enum: `pendiente`, `aceptada`, `rechazada`. Máquina: `pendiente` → `aceptada` \| `rechazada`; `aceptada` → `pendiente` (si se quita la línea) |
| `respuesta` | `text` | sí | ≤ 300 caracteres. Obligatoria al rechazar: se la contamos a la sucursal |
| `resuelta_por` | `uuid` | sí | FK `usuario` |
| `resuelta_en` | `timestamptz` | sí | |
| `orden_compra_linea_id` | `uuid` | sí | FK `orden_compra_linea`. Sin acción al borrar, como en `compra_calzada` |

Índices: `(empresa_id, estado)`, `(empresa_id, orden_compra_linea_id)`.

##### RF-BD-015 · Vistas del contrato C5 (estado de compras)

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el motor lee el estado de compras y traslados solo por vistas fijas, para que tránsito y "ya en borrador" tengan una sola definición física, igual a la de 00 §4.3.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe crear `abasto.v_oc_linea_en_transito` con las líneas de OC en estado `enviada` o `recepcion_parcial` con `saldo > 0`, con `producto_id`, `sucursal_destino_id`, `proveedor_id`, `saldo`, `fecha_envio`, `fecha_esperada`, `es_atrasada` y `orden_compra_id`.
  2. **CA2 (ubicuo).** Abasto debe crear `abasto.v_traslado_en_transito` con las líneas de traslados `aprobado` y `en_preparacion` (cantidad a enviar, comprometida en el origen) y `enviado` y `recibido_parcial` (cantidad enviada por recibir hacia el destino), con origen, destino, producto y cantidad (decisión del fundador del 18-11-2026).
  3. **CA3 (ubicuo).** Abasto debe crear `abasto.v_producto_ya_en_borrador` con los pares producto × sucursal de destino que tienen una línea con cantidad > 0 en una OC `borrador`, `por_aprobar` o `aprobada`.
  4. **CA4 (si no deseado).** Si una OC está en `borrador`, `por_aprobar`, `aprobada`, `cerrada`, `cerrada_con_faltante` o `anulada`, entonces sus líneas no deben aparecer en `v_oc_linea_en_transito`.
  5. **CA5 (ubicuo).** Las tres vistas deben tener `security_invoker = true`.
- **Fuentes:** [00 §4.3] (tránsito, ya en borrador); [00 §10.2 C5]; [EXP §2.1]; [EXP §7.2].
- **Relacionados:** RF-BD-014; 03 (posición de inventario).

#### 3.4.5 Motor

##### RF-BD-016 · Tablas del motor: configuración, políticas, clasificación, plazos y corridas

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** crea las tablas de 00 §5.4. La configuración del motor es de solo inserción (cada cambio es una versión), las políticas asignadas se versionan cerrando la fila anterior, y las corridas tienen las garantías de 00 §6.4 escritas como índices únicos parciales.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe crear las tablas de esta sección con exactamente las columnas, tipos, nulos, claves, índices y políticas de la especificación.
  2. **CA2 (si no deseado).** Si una sentencia intenta `UPDATE` o `DELETE` sobre `configuracion_motor`, entonces la base debe rechazarla (sin privilegio para los roles en ejecución y, para el dueño, trigger `app.prohibir_cambio` con mensaje `TABLA_SOLO_INSERCION`).
  3. **CA3 (por evento).** Cuando se crea una versión de `configuracion_motor`, la API debe asignar `version` = la mayor de la empresa + 1 y `hash` = SHA-256 del JSON canónico de `parametros` (claves ordenadas, sin espacios); si otra versión con el mismo número entra antes, la base debe rechazar la segunda (23505) y la API debe responder 412 `REVISION_DESACTUALIZADA`.
  4. **CA4 (si no deseado).** Si una sentencia cambia en `politica_asignada` cualquier columna distinta de `vigente_hasta` y `cerrada_por`, o cambia `vigente_hasta` cuando ya no era nulo, entonces el trigger debe rechazarla; editar una política debe cerrar la fila vigente e insertar una nueva con `reemplaza_a_id` en la misma transacción.
  5. **CA5 (si no deseado).** Si se inserta una segunda `politica_asignada` vigente (`vigente_hasta` nulo) para el mismo alcance, segmento, proveedor, producto y sucursal, entonces la base debe rechazarla (23505).
  6. **CA6 (si no deseado).** Si una `politica_asignada` tiene columnas de alcance incoherentes (por ejemplo `alcance = 'producto'` con `producto_id` nulo, o `alcance = 'empresa'` con `sucursal_id` no nulo), no define ninguno de `modo`, `csl_objetivo`, `piso` y `minimo_fijo`, no trae `motivo`, trae `modo = 'minimo_fijo'` sin `minimo_fijo` > 0, o trae un `csl_objetivo` fuera de [0,50; 0,995], entonces la base debe rechazarla con violación de CHECK (03 RF-MOT-075 resuelve cada campo por separado, y RF-MOT-076.CA2 exige motivo).
  7. **CA7 (si no deseado).** Si se inserta o se pasa a `en_proceso` una segunda corrida `diaria` o `manual` de la misma empresa, si existe una segunda en `en_cola` de esos tipos, o una segunda `vista_previa` en `en_proceso`, entonces la base debe rechazarla (23505).
  8. **CA8 (si no deseado).** Si `empresa.corrida_vigente_id` se fija a una corrida que no es `exitosa`, que es `vista_previa` o que es de otra empresa, entonces la base debe rechazarlo (trigger y clave foránea compuesta).
- **Fuentes:** [00 §5.4]; [00 §6.4]; [ESP Motor] (configuración versionada; política explícita por producto; jerarquía empresa, proveedor, segmento, producto); [EXP §2.9] (política efectiva y su origen); [PMD §1.7] comprobado en A:models/configuracion_modelo.py:1-12 y A:models/fuente_dato.py:37-59.
- **Relacionados:** RF-BD-022; RF-BD-023; RF-API-011.

**`configuracion_motor`** · [T] [AI] · solo inserción · RLS: E, Sp

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `version` | `integer` | no | CHECK ≥ 1. Único `(empresa_id, version)` |
| `vigente_desde` | `timestamptz` | no | Defecto `now()`. La vigente es la de mayor `version` con `vigente_desde` ≤ `now()` |
| `parametros` | `jsonb` | no | Todas las claves de 00 §8 con nivel E, con sus valores. Validado contra el esquema del paquete `packages/engine` |
| `esquema_parametros` | `smallint` | no | Versión del esquema de parámetros del motor |
| `motivo` | `text` | no | Por qué se cambió |
| `revierte_a` | `integer` | sí | Versión copiada al revertir |
| `hash` | `text` | no | SHA-256 del JSON canónico (CA3) |

La versión 1 se crea al crear la empresa, con los valores por defecto de 00 §8.

**`politica_asignada`** · [T] [AI] · versionada por cierre · RLS: E, Sp

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `alcance` | `text` | no | Enum 00 §5.4: `empresa`, `segmento`, `proveedor`, `producto` |
| `sucursal_id` | `uuid` | sí | FK `sucursal`. Solo con alcance `proveedor` o `producto` (CHECK) |
| `segmento_codigo` | `text` | sí | No nulo si y solo si `alcance = 'segmento'`. CHECK `segmento_codigo ~ '^(F[A-D]_V[A-C]\|CRITICO)$'` (03 RF-MOT-075) |
| `proveedor_id` | `uuid` | sí | FK. No nulo si y solo si `alcance = 'proveedor'` |
| `producto_id` | `uuid` | sí | FK. No nulo si y solo si `alcance = 'producto'` |
| `modo` | `text` | sí | Enum: `periodico`, `minimo_maximo`, `contra_pedido`, `minimo_fijo`, `no_comprar`. Nulo = la política no fija el modo (por ejemplo, solo el CSL, GD-42 de 03). CHECK: al menos uno de `modo`, `csl_objetivo`, `piso`, `minimo_fijo` no nulo |
| `csl_objetivo` | `fraccion` | sí | CHECK entre 0,50 y 0,995 (03 RF-MOT-076.CA2) |
| `minimo_fijo`, `piso` | `cantidad` | sí | CHECK ≥ 0. `minimo_fijo` > 0 si `modo = 'minimo_fijo'` |
| `revisar_en` | `timestamptz` | sí | Fecha de revisión del mínimo o del piso (00 §8.2: `minimo_fijo_revision_dias_corridos`, `grumoso_revision_meses`) |
| `motivo` | `text` | no | Toda política lleva motivo (03 RF-MOT-076.CA2); con `modo = 'no_comprar'`, un código del catálogo de motivos de 03 |
| `origen` | `text` | no | Enum: `usuario`, `propuesta_confirmada` |
| `motivo_codigo` | `text` | sí | «No reponer» (04 RF-SUG-020): `descontinuado_proveedor`, `sale_de_linea` u `otro` (con `otro`, `motivo` lleva el texto de la persona). Solo en la política `no_comprar` de alcance producto |
| `vigente_desde` | `date` | sí | Desde qué fecha rige: una corrida con fecha de datos anterior la ignora (03 RF-MOT-075) |
| `vigente_hasta` | `timestamptz` | sí | Nulo = vigente |
| `reemplaza_a_id` | `uuid` | sí | FK `politica_asignada` |
| `cerrada_por` | `uuid` | sí | FK `usuario` |

Único parcial `(empresa_id, alcance, coalesce(segmento_codigo, ''), coalesce(proveedor_id, nil), coalesce(producto_id, nil), coalesce(sucursal_id, nil)) WHERE vigente_hasta IS NULL`. Índices: `(empresa_id, producto_id) WHERE vigente_hasta IS NULL`, `(empresa_id, proveedor_id) WHERE vigente_hasta IS NULL`.

**`clasificacion`** · [T] · la escribe el trabajador · RLS: E, Sp, S

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `producto_id`, `sucursal_id` | `uuid` | no | FK. Único `(empresa_id, producto_id, sucursal_id, mes)` |
| `mes` | `date` | no | Primer día del mes. CHECK `extract(day FROM mes) = 1` |
| `clase_frecuencia` | `text` | sí | Enum `A`, `B`, `C`, `D` (por sucursal) |
| `clase_valor` | `text` | sí | Enum `A`, `B`, `C` (a nivel de red; se repite en cada sucursal) |
| `patron_demanda` | `text` | sí | Enum 00 §4.7: `regular`, `erratico`, `esporadico`, `grumoso`, `insuficiente` |
| `es_estacional`, `es_nuevo`, `es_sin_movimiento` | `boolean` | no | |
| `meses_con_venta_3`, `meses_con_venta_6`, `meses_con_venta_12` | `smallint` | sí | Para la explicación |
| `adi`, `cv2` | `double precision` | sí | |
| `clase_candidata`, `meses_repetida` | `text`, `smallint` | sí | Histéresis de la clase de frecuencia (nombres canónicos de 00) |
| `clase_valor_candidata`, `meses_repetida_valor` | `text`, `smallint` | sí | Histéresis de la clase de valor. Campos nuevos para 03 |
| `patron_demanda_candidato`, `meses_repetido_patron` | `text`, `smallint` | sí | Histéresis del patrón. Campos nuevos para 03 |
| `cliente_max_fraccion` | `fraccion` | sí | Parte de la venta de 12 meses del cliente mayor (Paso 6, 03 §5) |
| `clase_frecuencia_red` | `text` | sí | Enum `A`, `B`, `C`, `D`: frecuencia del producto en la red (03 §5) |
| `clase_valor_sucursal` | `text` | sí | Enum `A`, `B`, `C`: valor dentro de la sucursal (03 §5) |
| `ic_ultimo_anio` | `double precision` | sí | Índice de concentración estacional del último año (03 RF-MOT-045) |
| `temporada` | `smallint[]` | sí | Meses de la temporada (1 = enero). CHECK `temporada <@ ARRAY[1,2,3,4,5,6,7,8,9,10,11,12]::smallint[]` (03 RF-MOT-045) |
| `corrida_id` | `uuid` | no | FK `corrida_motor`: última corrida que escribió la fila |
| `creado_en`, `actualizado_en` | `timestamptz` | no | |

**`plazo_medido`** · [T] · por corrida · RLS: E, Sp

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `corrida_id` | `uuid` | no | FK `corrida_motor`. Único `(corrida_id, proveedor_id, coalesce(sucursal_id, nil))` |
| `proveedor_id` | `uuid` | no | FK |
| `sucursal_id` | `uuid` | sí | FK. Nulo = nivel proveedor |
| `mediana_dias_habiles`, `sigma_dias_habiles`, `p90_dias_habiles` | `dias_habiles` | sí | σ se guarda desde la etapa 1 aunque se use en la 4 |
| `cv` | `double precision` | sí | Coeficiente de variación del plazo (03 RF-MOT-053.CA1) |
| `recepciones_validas` | `integer` | no | CHECK ≥ 0 |
| `oc_abiertas_censuradas` | `integer` | no | Defecto 0. CHECK ≥ 0 (03 RF-MOT-051 y RF-MOT-053.CA1) |
| `fuente` | `text` | no | Enum 03 RF-MOT-052.CA1: `medido_sucursal`, `medido_proveedor`, `declarado`, `defecto` |
| `plazo_vigente_dias_habiles` | `dias_habiles` | no | L que usó el motor |
| `creado_en` | `timestamptz` | no | |

**`corrida_motor`** · [T] · RLS: E, Sp

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `tipo` | `text` | no | Enum 00 §5.4: `diaria`, `manual`, `vista_previa` |
| `estado` | `text` | no | Enum 00 §6.4: `en_cola`, `en_proceso`, `exitosa`, `fallida`, `cancelada` |
| `fecha_datos` | `date` | no | "Hoy" del motor |
| `configuracion_version` | `integer` | no | |
| `configuracion_motor_id` | `uuid` | no | FK `configuracion_motor` |
| `parametros_vista_previa` | `jsonb` | sí | CHECK: no nulo si y solo si `tipo = 'vista_previa'`. Objeto `{parametros, politicas}` con los cambios a simular (nombre de 00 §5.4, que 03 usa) |
| `intento` | `smallint` | no | Defecto 1. CHECK ≥ 1 |
| `disparo` | `text` | no | Enum de la tabla de disparos de 03 RF-MOT-002: `envio`, `carga`, `configuracion`, `maestro`, `plan`, `propuesta`, `manual`, `vista_previa`, `reintento` |
| `carga_id` | `uuid` | sí | FK `carga_archivo` que la disparó |
| `disparada_por` | `uuid` | sí | FK `usuario`; nulo = sistema |
| `version_motor` | `text` | sí | Versión del paquete `packages/engine` y commit, fijados al empezar |
| `foto_entrada` | `jsonb` | sí | Foto de entrada de 03 RF-MOT-001.CA2: `carga_id` aceptados por tipo con su `fecha_datos`, estado de compras C5 al instante (hash), `configuracion_version`, versión de maestros y calendario, políticas vigentes y su hash. Una `vista_previa` copia la de la corrida vigente (RF-API-020.CA2) |
| `resumen` | `jsonb` | sí | Totales para el resumen de 04 (montos, productos a comprar, en riesgo, exceso, conteo por semáforo) |
| `filas_resultado` | `integer` | sí | |
| `error_codigo`, `error` | `text` | sí | Sin datos personales ni comerciales; el detalle va al monitoreo |
| `en_cola_en` | `timestamptz` | no | Defecto `now()` |
| `iniciada_en`, `terminada_en`, `publicada_en` | `timestamptz` | sí | |
| `duracion_segundos`, `espera_cola_segundos` | `integer` | sí | CHECK ≥ 0. Medición técnica (06 RF-OPS-002.CA1) |
| `memoria_pico_mb` | `integer` | sí | CHECK ≥ 0 (06 RF-OPS-002.CA1) |
| `resultados_purgados_en`, `explicaciones_purgadas_en` | `timestamptz` | sí | RF-BD-023 |
| `creado_en` | `timestamptz` | no | |

Únicos parciales: `(empresa_id) WHERE estado = 'en_proceso' AND tipo IN ('diaria','manual')`; `(empresa_id) WHERE estado = 'en_cola' AND tipo IN ('diaria','manual')`; `(empresa_id) WHERE estado = 'en_proceso' AND tipo = 'vista_previa'`. Índices: `(empresa_id, fecha_datos DESC, estado)`, `(empresa_id, creado_en DESC)`.

**`resultado_motor`** · [T] · contrato C2 · solo lo escribe el trabajador · RLS: E, Sp, S

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `corrida_id` | `uuid` | no | FK `corrida_motor`. Único `(corrida_id, producto_id, sucursal_id)` |
| `producto_id`, `sucursal_id` | `uuid` | no | FK |
| `proveedor_id` | `uuid` | sí | FK. Proveedor con que 03 calculó R y L (04 §3.0) |
| `politica_asignada_id` | `uuid` | sí | FK. Política asignada que definió el modo, si la hubo. Pedido a 03 para RF-MOT-130 |
| `dd` | `double precision` | sí | u/día hábil |
| `dd_temporada` | `double precision` | sí | DD de la temporada de un estacional (03 RF-MOT-130) |
| `sigma_mensual` | `double precision` | sí | u/mes |
| `historia_meses` | `smallint` | sí | Meses de historia con disponibilidad |
| `estado_producto` | `text` | no | Enum 03 RF-MOT-130: `clasificado`, `nuevo`, `sin_movimiento`, `estacional_en_ventana`, `estacional_fuera_de_ventana` |
| `plazo_dias_habiles`, `revision_dias_habiles` | `dias_habiles` | sí | L y R |
| `espera_dias_habiles` | `dias_habiles` | sí | E (03 RF-MOT-013) |
| `proximo_dia_pedido` | `date` | sí | Próxima oportunidad de pedido al proveedor |
| `intervalo_proteccion_dias_habiles` | `dias_habiles` | sí | PI = E + R + L en el modo periódico (00 §4.4) |
| `fuente_plazo` | `text` | sí | Enum igual a `plazo_medido.fuente` |
| `n_recepciones_plazo` | `integer` | sí | n que se muestra junto a la fuente (00 §4.4; nombre de 03) |
| `stock_fisico`, `comprometido`, `transito`, `posicion_inventario` | `cantidad` | no | Valores que usó el motor |
| `transito_a_tiempo` | `cantidad` | sí | T_L: saldo en tránsito con fecha esperada ≤ fecha de datos + L (04 §3.0). Pedido a 03 para C2 |
| `cantidad_traslado_entrante` | `cantidad` | sí | Traslados enviados hacia la sucursal |
| `es_ya_en_borrador` | `boolean` | no | Valor al calcular. La API devuelve además el valor del momento (RF-API-011.CA4) |
| `cantidad_en_borrador` | `cantidad` | sí | Unidades en OC no enviadas |
| `clase_frecuencia`, `clase_valor`, `patron_demanda` | `text` | sí | Enums de `clasificacion` |
| `clase_frecuencia_red`, `clase_valor_sucursal` | `text` | sí | Enums de `clasificacion` |
| `es_critico` | `boolean` | no | |
| `semaforo` | `text` | no | Enum: `verde`, `amarillo`, `rojo` |
| `semaforo_motivos` | `text[]` | no | Defecto `'{}'`. Por qué el color (03 RF-MOT-125.CA1; 04 §5.3). Pedido a 03 para RF-MOT-130 |
| `es_referencial` | `boolean` | no | Defecto `false`. En rojo o con error de cálculo (03 RF-MOT-001.CA7) |
| `paso_arbol` | `smallint` | sí | CHECK 0 a 15 en la etapa 1 |
| `pasos_modificadores` | `text[]` | no | Defecto `'{}'`. Pasos 9 a 14 que modificaron el resultado |
| `modo` | `text` | no | Enum: los de `politica_asignada.modo` (en el resultado nunca es nulo) |
| `variante` | `text` | sí | Enum: `rs`, `rss` |
| `origen_politica` | `text` | no | Enum: `producto_sucursal`, `producto`, `proveedor_sucursal`, `proveedor`, `segmento`, `empresa`, `arbol` |
| `csl_objetivo` | `fraccion` | sí | |
| `csl_logrado`, `fill_rate_estimado`, `csl_economico` | `fraccion` | sí | 03 RF-MOT-064 y RF-MOT-065 |
| `factor_seguridad` | `double precision` | sí | k |
| `distribucion` | `text` | sí | Enum: `normal`, `poisson` (nombre de 03) |
| `lambda_intervalo` | `double precision` | sí | λ = DD × PI (en mínimo-máximo, DD × (L + 1)) (00 §4.6; nombre de 03) |
| `stock_seguridad`, `punto_pedido`, `nivel_objetivo` | `cantidad` | sí | |
| `quiebres_esperados_anio` | `double precision` | sí | |
| `q_bruta` | `cantidad` | sí | S − IP antes de redondear |
| `lote_minimo` | `cantidad` | sí | Q_lote del Paso 9 |
| `necesidad_red` | `cantidad` | sí | Necesidad que se cubre desde la red (Pago) |
| `cantidad_relleno` | `cantidad` | sí | Adelanto que propone el relleno del monto mínimo (03 RF-MOT-105) |
| `sugerido` | `cantidad` | no | Defecto 0. CHECK ≥ 0. Unidades base |
| `unidad_compra` | `text` | sí | Copia de `producto_proveedor`. Pedido a 03 para RF-MOT-130 |
| `factor_compra` | `numeric(14,6)` | sí | Copia de `producto_proveedor.factor`. Pedido a 03 para RF-MOT-130 |
| `sugerido_unidades_compra` | `cantidad` | sí | |
| `redondeo_aplicado` | `text` | sí | Código de 03 |
| `fuente_abastecimiento` | `text` | no | Enum: `directa`, `bodega_central`, `contra_pedido` |
| `costo_unitario_clp` | `monto_clp` | sí | v por unidad base vigente (04 §3.0): `costo_compra_clp` / `factor` del proveedor del par o, si no hay, `producto.costo_unitario_clp` |
| `monto_sugerido_clp` | `monto_clp` | sí | `sugerido` × `costo_unitario_clp` (03 RF-MOT-130.CA2) |
| `es_riesgo_quiebre` | `boolean` | no | Defecto `false`. Regla de 04 RF-SUG-002.CA3: DD > 0, modo distinto de `contra_pedido` y `no_comprar`, y Cob_L = (a + `transito_a_tiempo`) / DD < L. Pedido a 03 para RF-MOT-130 |
| `exceso`, `monto_exceso_clp` | `cantidad`, `monto_clp` | sí | Exceso de 04 RF-IND-005.CA1, calculado sobre IP (00 §4.3), y su valor a costo c (03 RF-MOT-130) |
| `cobertura_dias_habiles` | `double precision` | sí | IP / DD |
| `dias_para_agotar` | `double precision` | sí | Días hábiles hasta que el disponible llega a 0 al ritmo DD |
| `stock_muerto_clp` | `monto_clp` | sí | Stock sin movimiento valorizado |
| `motivos`, `banderas` | `text[]` | no | Defecto `'{}'`. Códigos de 03 |
| `creado_en` | `timestamptz` | no | |

Índices: `(empresa_id, corrida_id, sucursal_id)`, `(empresa_id, corrida_id, proveedor_id)`, parcial `(empresa_id, corrida_id) WHERE sugerido > 0`, GIN `(banderas)`.

**`resultado_motor_explicacion`** · [T] · contrato C3 · RLS: E, Sp, S · PK `resultado_motor_id`

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `resultado_motor_id` | `uuid` | no | PK y FK compuesta a `resultado_motor` con `ON DELETE CASCADE` |
| `corrida_id` | `uuid` | no | FK. Permite purgar sin unir |
| `sucursal_id` | `uuid` | no | Copia, para la política S |
| `pasos` | `jsonb` | no | Arreglo ordenado de C3 con la forma de 03 RF-MOT-133: `{codigo_paso, titulo, formula, plantilla, valores{}, texto}`. 03 es dueño de las plantillas |
| `creado_en` | `timestamptz` | no | |

Índices: `(empresa_id, corrida_id)`. Va en una tabla aparte porque es la parte más pesada de cada resultado y se conserva menos tiempo (RF-BD-023).

**`resultado_traslado`** · [T] · RLS: E, Sp, S (origen o destino) · Solo con `red_multisucursal`

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `corrida_id` | `uuid` | no | FK. Único `(corrida_id, producto_id, sucursal_origen_id, sucursal_destino_id)` |
| `producto_id`, `sucursal_origen_id`, `sucursal_destino_id` | `uuid` | no | FK. CHECK origen distinto de destino |
| `tipo` | `text` | no | Enum: `reparto_central`, `entre_sucursales` |
| `cantidad` | `cantidad` | no | CHECK > 0 |
| `motivo` | `text` | no | Código de 03 |
| `costo_estimado_clp` | `monto_clp` | sí | |
| `creado_en` | `timestamptz` | no | |

**`ajuste_manual`** · [T] [AE] · RLS: E, Sp, S

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `producto_id`, `sucursal_id` | `uuid` | no | FK. Sin unicidad por par: un par puede tener varios ajustes individuales vigentes ("Sumar los dos", 04 RF-SUG-010.CA6) y ajustes de reglas de grupo (04 RF-SUG-014); 03 RF-MOT-120 los aplica en orden de creación |
| `corrida_id` | `uuid` | no | FK: corrida sobre la que se ajustó |
| `resultado_motor_id` | `uuid` | sí | FK |
| `modo` | `text` | no | Enum: `unidades`, `dias_cobertura`, `nivel_objetivo` |
| `valor` | `cantidad` | no | Lo que escribió la persona |
| `aporte` | `cantidad` | sí | Lo que agrega o quita a la compra del par en la corrida vigente (04 RF-SUG-011.CA1); lo escribe el motor |
| `cantidad_resultante` | `cantidad` | no | CHECK ≥ 0 |
| `motivo_codigo` | `text` | sí | Catálogo de motivos de cambio de 04 §3.0. Opcional desde el bloque 4: subir o bajar lo sugerido no pide motivo (04 RF-SUG-010.CA2) |
| `motivo_texto` | `text` | sí | CHECK: no nulo si `motivo_codigo = 'OTRO'` |
| `vence_en` | `timestamptz` | sí | |
| `estado` | `text` | no | Enum 00 §6.8: `vigente`, `vencido`, `archivado`, `cerrado_por_oc` |
| `regla_recurrente_id` | `uuid` | sí | FK |
| `orden_compra_linea_id` | `uuid` | sí | FK `orden_compra_linea`: línea de OC que lo cerró (04 RF-SUG-012.CA2; nombre de 00 §5.4). CHECK: no nulo si y solo si `estado = 'cerrado_por_oc'` |
| `reemplazado_por_id` | `uuid` | sí | FK `ajuste_manual` |
| `cerrado_en` | `timestamptz` | sí | |

Índices: `(empresa_id, producto_id, sucursal_id, creado_en) WHERE estado = 'vigente'`, `(empresa_id, regla_recurrente_id) WHERE estado = 'vigente'`.

**`regla_recurrente`** · [T] [AE] [BL] · RLS: E, Sp, S

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `alcance` | `text` | no | Enum: `individual`, `grupo` |
| `producto_id`, `sucursal_id` | `uuid` | sí | FK. No nulos si `alcance = 'individual'` |
| `filtros` | `jsonb` | sí | CHECK: no nulo si y solo si `alcance = 'grupo'`. Esquema de 04 |
| `modo` | `text` | no | Enum igual a `ajuste_manual.modo` |
| `valor` | `cantidad` | no | |
| `motivo_codigo` | `text` | no | Catálogo de motivos de cambio de 04 §3.0 |
| `motivo_texto` | `text` | sí | CHECK: no nulo si `motivo_codigo = 'OTRO'` |
| `cada_dias_corridos` | `smallint` | no | CHECK > 0 |
| `proxima_ejecucion` | `date` | no | Nombre canónico de 00 |
| `fecha_fin` | `date` | no | Obligatoria (04 RF-SUG-013.CA2). CHECK `fecha_fin >= creado_en::date` al insertar (trigger) |
| `activa` | `boolean` | no | Defecto `true`. Falso = pausada o eliminada (04 RF-SUG-013.CA5 y CA6) |
| `ultima_ejecucion_en` | `timestamptz` | sí | |

Índices: `(empresa_id, activa, proxima_ejecucion)`.

#### 3.4.6 Abastin

##### RF-BD-017 · Tablas de conversación, propuestas y consumo de IA

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** crea las tablas de 00 §5.5 y las entidades de 05 §5.2 (`onboarding`, `pregunta_caso`, `evaluacion_abastin`). Las conversaciones son personales y el soporte vigente solo las lee; cada mensaje del cliente lleva un id propio para no procesarlo dos veces; cada propuesta guarda el cambio exacto y una clave que evita duplicarla; el consumo de IA es de solo inserción para que el tope sea auditable.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe crear las tablas de esta sección con exactamente las columnas, tipos, nulos, claves, índices y políticas de la especificación.
  2. **CA2 (si no deseado).** Si se inserta un segundo `mensaje` con el mismo `conversacion_id` y `mensaje_cliente_id`, entonces la base debe rechazarlo (23505) y la API debe devolver la respuesta ya guardada (RF-API-015.CA3).
  3. **CA3 (si no deseado).** Si se inserta una segunda `propuesta` `pendiente` con la misma `clave_dedup` en la empresa, entonces la base debe rechazarla (23505).
  4. **CA4 (si no deseado).** Si una sentencia intenta `UPDATE` o `DELETE` sobre `consumo_ia`, entonces la base debe rechazarla como tabla de solo inserción.
  5. **CA5 (ubicuo).** `conversacion.canal` debe aceptar solo `web` en la etapa 1 (CHECK) y la migración de la etapa 3 debe ampliar la lista.
  6. **CA6 (si no deseado).** Si una conversación pertenece a otro usuario de la misma empresa, entonces sus filas y sus mensajes deben ser invisibles para el usuario del contexto (políticas Uc y H); solo el super-admin con acceso de soporte vigente debe poder leerlas, sin escribirlas (Ns; 05 RF-ABA-100.CA4).
- **Fuentes:** [00 §5.5]; [00 §6.8]; [00 §10.2 C4]; 05 §5.2 (campos y entidades nuevas), RF-ABA-012, RF-ABA-016, RF-ABA-100, RF-ABA-120; [ESP Arquitectura] ("consumo medido por empresa con tope por plan"); [ESP Recorrido] ("no guarda nada sin confirmación").
- **Relacionados:** RF-API-015; 05.

**`conversacion`** · [T] [AE] · RLS: E, Sp, Uc, Ns

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `usuario_id` | `uuid` | no | FK `usuario` |
| `canal` | `text` | no | Enum: `web` (etapa 1); `whatsapp`, `teams` [E3] |
| `tipo` | `text` | no | Enum: `onboarding`, `asesor`, `carga` |
| `estado` | `text` | no | Enum: `abierta`, `cerrada` |
| `carga_id` | `uuid` | sí | FK `carga_archivo` (tipo `carga`) |
| `titulo` | `text` | sí | Primeras 60 letras del primer mensaje o el nombre del tipo (05 RF-ABA-100.CA1) |
| `contexto_pagina` | `jsonb` | sí | `{ruta, entidad, entidad_id}` desde donde se abrió |
| `instrucciones_version`, `herramientas_version` | `text` | no | Versiones con que se abrió (05 RF-ABA-100.CA1) |
| `ultima_actividad_en` | `timestamptz` | no | |
| `cerrada_en` | `timestamptz` | sí | |
| `compartida_con_acceso_soporte_id` | `uuid` | sí | FK `acceso_soporte`; nulo si no está compartida. La fija o la borra solo su autor con `POST /api/v1/conversaciones/{id}/compartir_con_soporte` (05 RF-ABA-100.CA8) |

Índices: `(empresa_id, usuario_id, ultima_actividad_en DESC)`.

**`mensaje`** · [T] [AI] · RLS: E, Sp, H, Ns

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `conversacion_id` | `uuid` | no | FK `conversacion` |
| `rol` | `text` | no | Enum 05 §5.2: `usuario`, `abastin`, `herramienta`, `sistema` |
| `contenido` | `text` | sí | Texto visible. Nulo después de borrar el contenido (05 RF-ABA-101) |
| `herramienta` | `text` | sí | Nombre de la herramienta (catálogo de 05). CHECK: no nulo si `rol = 'herramienta'` |
| `datos` | `jsonb` | sí | Entrada (`herramienta_entrada` de 05) y salida de la herramienta, o bloques estructurados de la respuesta; esquema de 05 |
| `es_error` | `boolean` | no | Defecto `false` |
| `contenido_borrado_en` | `timestamptz` | sí | Única columna que se cambia después de insertar: el trabajador o el autor borran `contenido` y `datos` y fijan este instante (05 RF-ABA-101.CA1 y CA2) |
| `consumo_ia_id` | `uuid` | sí | FK `consumo_ia` |
| `mensaje_cliente_id` | `uuid` | sí | Id que manda la web. Único parcial `(conversacion_id, mensaje_cliente_id) WHERE mensaje_cliente_id IS NOT NULL` |

Índices: `(empresa_id, conversacion_id, creado_en)`.

**`propuesta`** · [T] [AE] · contrato C4 · RLS: E, Sp, S

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `tipo` | `text` | no | CHECK contra el catálogo único de 00 §10.2 (C4) (por ejemplo `recepcion.confirmar_inferida`, 03 RF-MOT-150) |
| `origen` | `text` | no | Enum 00 §5.5: `abastin`, `motor`, `usuario` (el "Proponer cambio" del Comprador, 02 RF-DAT-011.CA7) |
| `conversacion_id` | `uuid` | sí | FK |
| `corrida_id` | `uuid` | sí | FK (propuestas del motor) |
| `entidad` | `text` | no | Tabla que cambiaría |
| `entidad_id` | `uuid` | sí | Nulo si crea una fila nueva |
| `cambio` | `jsonb` | no | Cuerpo exacto de la operación de la API que se aplicaría, ya validado con el esquema de esa ruta |
| `resumen` | `text` | no | Texto para el usuario |
| `valores_base` | `jsonb` | sí | Valores actuales de cada campo del `cambio` al crearla (00 §5.5): se muestran y, al aplicar, se comparan con los actuales; si difieren, la propuesta vence (00 §6.8; 05 RF-ABA-053.CA2) |
| `clave_dedup` | `text` | sí | Único parcial `(empresa_id, clave_dedup) WHERE estado = 'pendiente'` |
| `sucursal_id` | `uuid` | sí | FK. Alcance para la política S |
| `dirigida_a_rol` | `text` | sí | Enum igual a `membresia.rol`: rol que puede resolverla |
| `vista_previa_corrida_id` | `uuid` | sí | FK `corrida_motor`: vista previa de un cambio de configuración propuesto (RF-API-011) |
| `monto_referencia_clp` | `monto_clp` | sí | Monto que se muestra con la propuesta (05) |
| `estado` | `text` | no | Enum 00 §6.8: `pendiente`, `aplicada`, `rechazada`, `vencida` |
| `vence_en` | `timestamptz` | no | `creado_en` + `propuesta_vigencia_dias_corridos` |
| `resuelta_por` | `uuid` | sí | FK `usuario` |
| `resuelta_en` | `timestamptz` | sí | |
| `resolucion_motivo` | `text` | sí | Motivo del rechazo, o `editada_en_formulario` (05 §5.2) |
| `resultado` | `jsonb` | sí | Ids creados o cambiados al aplicarla y el `auditoria.id` |

Índices: `(empresa_id, estado, vence_en)`, `(empresa_id, entidad, entidad_id)`. Quien la creó es `creado_por` (nulo si la creó el motor); no lleva `solicitada_por` (00 §5).

**`consumo_ia`** · [T] [AI] · solo inserción · RLS: E, Sp

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `usuario_id` | `uuid` | sí | FK |
| `conversacion_id` | `uuid` | sí | FK |
| `funcion` | `text` | no | Enum 05 §5.2: `onboarding`, `asesor`, `mapeo`, `carga` |
| `modelo` | `text` | no | Id del modelo usado |
| `tokens_entrada`, `tokens_salida`, `tokens_cache_lectura` | `integer` | no | CHECK ≥ 0. `tokens_cache_lectura` = tokens leídos de caché (00 §5.5) |
| `tokens_cache_escritura` | `integer` | no | Defecto 0 |
| `region_inferencia` | `text` | sí | Región en que se procesó la llamada según la respuesta (`us` u otra), para el recargo de 05 RF-ABA-090.CA2 |
| `intento` | `smallint` | no | Defecto 1. CHECK ≥ 1. Intento de la llamada dentro del turno (05 §5.2) |
| `stop_reason` | `text` | sí | Razón de término que devuelve la API del modelo |
| `costo_usd_estimado` | `numeric(12,6)` | no | Con `precio_modelo_ia` vigente |
| `id_solicitud_proveedor` | `text` | sí | Id de la solicitud en la API del modelo, para soporte |
| `instante` | `timestamptz` | no | Defecto `now()`. Nombre canónico de 00 |

Índices: `(empresa_id, instante)`.

**`reserva_ia`** · [T] · RLS: E, Sp · Revisión `a7c9e1b3d5f0` (B10)

Lo que aparta del tope de IA cada pregunta en curso antes de llamar al modelo; se borra al terminar. La comparten todas las copias
de la API (reemplaza la reserva en memoria). Solo `SELECT`, `INSERT` y `DELETE` para `abasto_api`.

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `monto_usd` | `numeric(12,6)` | no | CHECK > 0 |
| `creado_en` | `timestamptz` | no | Defecto `now()` |
| `vence_en` | `timestamptz` | no | CHECK > `creado_en`. Una reserva vencida no cuenta (la copia se cayó a mitad de la llamada) |

Índices: `(empresa_id, vence_en)`.

**`aviso_canal`** · [T] · RLS: E, Sp · Revisión `c4e6a8b0d2f3` (B10)

Cada aviso de aprobación de Abastín que salió por WhatsApp o Teams a un destino verificado, con su referencia de un solo uso (va
en los botones «Dale» y «No»). La respuesta del webhook se aplica con `UPDATE ... WHERE respondido_en IS NULL`: un mensaje
reenviado o un reintento de Meta no aprueba dos veces. `abasto_api` solo actualiza `respondido_en`, `respuesta` y `mensaje_externo`.

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `usuario_id` | `uuid` | no | FK `(empresa_id, usuario_id)` a `membresia` |
| `orden_compra_id` | `uuid` | no | FK `(empresa_id, orden_compra_id)` a `orden_compra` |
| `canal` | `text` | no | Enum: `whatsapp`, `teams` |
| `destino_hash` | `text` | no | El de `canal_persona` al enviar |
| `referencia_hash` | `text` | no | SHA-256 de la referencia del botón. Único |
| `vence_en` | `timestamptz` | no | La vigencia del enlace de aprobación (48 h). CHECK > `creado_en` |
| `respondido_en` | `timestamptz` | sí | Con `respuesta` |
| `respuesta` | `text` | sí | Enum: `dale`, `no` |
| `mensaje_externo` | `text` | sí | Id del mensaje en Meta (`wamid`) o de la actividad de Teams |

Índices: `(canal, destino_hash)` sin responder, `(empresa_id, orden_compra_id)`.

Desde la revisión `a7c3e9f1b5d2` («Abasto como compañero», 05 RF-ABA-146 y 152) la respuesta `no` es «Ahora no»: no anula la OC.

**`canal_preferido`** · [T] [AE] · RLS: E, Sp y restrictivas «solo la propia persona escribe» · Revisión `a7c3e9f1b5d2`

Dónde le habla Abasto a cada persona en una empresa (05 RF-ABA-151). Sin fila rige `empresa.abastin_canal_aprobacion`; siempre
acotado por el plan y por el destino verificado. `abasto_api` solo actualiza `canal`; `abasto_worker` solo lee.

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `usuario_id` | `uuid` | no | FK `(empresa_id, usuario_id)` a `membresia`. Por defecto `app.usuario_actual()`. UNIQUE `(empresa_id, usuario_id)` |
| `canal` | `text` | no | Enum: `app`, `correo`, `whatsapp`, `teams` |
| [AE] | | | |

**`pregunta_compra`** · [T] · RLS: E, Sp y restrictiva «cada persona responde la suya» · Revisión `a7c3e9f1b5d2`

Cada pregunta «¿Envío la orden a X por $Y (n productos)?» a una persona en un día de Santiago (05 RF-ABA-152 y 153). `abasto_api`
solo actualiza `respuesta`, `motivo`, `motivo_texto`, `respondida_en` y `referencia_hash`; `abasto_worker` inserta y lee.

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `orden_compra_id` | `uuid` | no | FK `(empresa_id, orden_compra_id)` a `orden_compra` |
| `usuario_id` | `uuid` | no | FK `(empresa_id, usuario_id)` a `membresia` |
| `dia` | `date` | no | Día de Santiago. UNIQUE `(empresa_id, orden_compra_id, usuario_id, dia)`: revisar dos veces no pregunta dos veces |
| `intento` | `smallint` | no | 1 o 2 (una sola re-pregunta) |
| `monto_clp` | `monto_clp` | no | El de la OC al preguntar (del motor) |
| `productos` | `integer` | no | Líneas de la OC al preguntar. CHECK ≥ 0 |
| `canal` | `text` | no | Enum: `app`, `correo`, `whatsapp`, `teams` |
| `respuesta` | `text` | sí | Enum: `dale`, `pidio_aprobacion`, `ajustar`, `ahora_no`. CHECK: nula si y solo si `respondida_en` es nula |
| `motivo` | `text` | sí | Enum: `sin_plata`, `pedido_por_fuera`, `espero_precio`, `otro`. Solo con `ahora_no` |
| `motivo_texto` | `varchar(140)` | sí | «¿Algo más?», sin correos, RUT ni teléfonos. Solo con `ahora_no` |
| `respondida_en` | `timestamptz` | sí | |
| `referencia_hash` | `text` | sí | SHA-256 del enlace «Ahora no» (un solo uso). Único. CHECK: con `vence_en` |
| `vence_en` | `timestamptz` | sí | 48 h |
| `creado_en` | `timestamptz` | no | |

Índices: `(empresa_id, orden_compra_id, dia)`.

**`matutino_persona`** · [T] · RLS: E, Sp · PK `(empresa_id, usuario_id, dia)` · Revisión `a7c3e9f1b5d2`

A lo más un mensaje de la mañana de Abasto por persona y día (05 RF-ABA-153). `abasto_api` y `abasto_worker` insertan y leen.

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `usuario_id` | `uuid` | no | FK `(empresa_id, usuario_id)` a `membresia` |
| `dia` | `date` | no | Día de Santiago |
| `canal` | `text` | no | Enum: `app`, `correo`, `whatsapp`, `teams` |
| `enviado_en` | `timestamptz` | no | |

Rutas de «Abasto como compañero» (05 RF-ABA-150 a 153): `GET/PUT /api/v1/abastin/encargado` (ver `productos.ver`; cambiar
`empresa.editar`, Rev con `abastin_aprobacion_revision` y reautenticación), `GET/PUT /api/v1/abastin/mi_canal` (cada persona la
suya; Rev con la revisión de su fila, 0 si no tiene), `POST /api/v1/abastin/preguntas/{orden_id}/responder` (`ordenes_compra.editar`,
Idem), `POST /api/v1/abastin/ahora_no/enlace`, `POST /api/v1/abastin/ahora_no/responder` y `POST /api/v1/abastin/ajustar/responder`
(`ordenes_compra.editar`, token en el cuerpo; los dos últimos usan el mismo enlace de un solo uso de la pregunta).
`GET /api/v1/abastin/matutino` suma `preguntas` (con `puede_aprobar` y `envia`) y `esperas`, y su `canal` es el canal efectivo de
la persona; `POST /api/v1/abastin/aprobacion/enlace` suma `aprueba` y `envia`; `POST /api/v1/abastin/aprobacion/responder` acepta
`motivo` y `texto`, devuelve `pospuesta` o `aprobacion_pedida` y quema el enlace con cualquier respuesta (contrato que solo crece).

**`onboarding`** · [T] [AE] · RLS: E, Sp · PK `empresa_id` · Dueño del significado: 05 RF-ABA-012

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `empresa_id` | `uuid` | no | PK y FK `empresa` |
| `estado` | `text` | no | Enum 05: `no_iniciado`, `en_curso`, `completado`, `omitido`, `no_aplica`. Nace en `no_iniciado` (registro autoservicio) o `no_aplica` (alta asistida, 01 RF-ADM-004.CA6) |
| `fase` | `text` | sí | Enum 05: `empresa`, `datos`, `carga_inicial`, `proveedores`, `servicio`, `recomendacion`. CHECK: no nulo si `estado = 'en_curso'` |
| `catalogo_version` | `text` | no | Versión del catálogo de preguntas (05 RF-ABA-010) |
| `respuestas` | `jsonb` | no | Defecto `'{}'`. Por código de pregunta: valor, estado (`pendiente`, `propuesta`, `confirmada`, `omitida`, `pospuesta`), canal (`chat`, `formulario`), autor y fecha; esquema de 05 |
| `recomendacion_confirmada_en` | `timestamptz` | sí | |
| `completado_en` | `timestamptz` | sí | Instante del paso a `completado` u `omitido` |
| `completado_por` | `uuid` | sí | FK `usuario`; nulo si lo completó el sistema |

Las respuestas son datos comerciales de la configuración: no tienen política de plataforma y el panel no las lee (RF-API-016.CA2).

**`pregunta_caso`** · [T] [AE] · RLS: E, Sp · Dueño del significado: 05 RF-ABA-016

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `codigo` | `text` | no | CHECK `codigo ~ '^PC(0[1-9]\|10)$'` |
| `entidad` | `text` | sí | Tabla del objeto (producto, carga, proveedor o sucursal) |
| `entidad_id` | `uuid` | sí | Único `(empresa_id, codigo, coalesce(entidad_id, nil))`: una sola vez por código y objeto |
| `dirigida_a_rol` | `text` | no | Enum igual a `membresia.rol` |
| `estado` | `text` | no | Enum 05: `pendiente`, `respondida`, `descartada`. Defecto `pendiente` |
| `respuesta` | `jsonb` | sí | Valor de los controles; esquema de 05 |
| `respondida_por` | `uuid` | sí | FK `usuario` |
| `respondida_en` | `timestamptz` | sí | |

**`evaluacion_abastin`** · [AI] · RLS: Pu · Sin `empresa_id` · Dueño del significado: 05 RF-ABA-120

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `id` | `uuid` | no | PK |
| `instante` | `timestamptz` | no | |
| `instrucciones_version`, `herramientas_version`, `catalogos_version` | `text` | no | |
| `modelos`, `esfuerzos` | `jsonb` | no | Modelo y esfuerzo por función |
| `resultado_por_categoria`, `resultado_por_caso` | `jsonb` | no | Con la justificación del evaluador; solo datos ficticios |
| `costo_total_usd`, `costo_medio_e1_usd` | `numeric(12,6)` | no | CHECK ≥ 0 |
| `aprobada` | `boolean` | no | Puerta de publicación de 05 RF-ABA-121 |

La escribe el comando de evaluación en contexto de plataforma; solo la lee el super-admin.

#### 3.4.7 Indicadores

##### RF-BD-018 · Tablas de línea base e indicadores

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** crea las tablas de 00 §5.6 y la entidad `episodio_sugerencia` de 04 §5.4. La línea base congelada no cambia nunca, y su panel fijo y su lista de costos van en una tabla hija, porque pueden ser cientos de miles de pares producto × sucursal. Los indicadores se recalculan y se guardan con una clave única por período. Los episodios de sugerencia son hechos que no se borran.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe crear las tablas de esta sección con exactamente las columnas, tipos, nulos, claves, índices y políticas de la especificación.
  2. **CA2 (si no deseado).** Si una sentencia intenta cambiar o borrar una `linea_base` en estado `congelada`, o insertar, cambiar o borrar filas de `linea_base_panel` de una línea base congelada, entonces el trigger debe rechazarla con mensaje `LINEA_BASE_CONGELADA`.
  3. **CA3 (por evento).** Cuando una línea base pasa a `congelada`, la API debe insertar su panel y su lista de costos en `linea_base_panel` y fijar `valores`, `congelada_en` y `confirmada_por` en la misma transacción.
  4. **CA4 (ubicuo).** `indicador` debe ser único por (`empresa_id`, `codigo`, `periodo_tipo`, `periodo`, sucursal, clase), y el trabajador debe escribirlo con inserción o actualización sobre esa clave.
  5. **CA5 (si no deseado).** Si se inserta una segunda línea base en `en_sombra` para la misma empresa, entonces la base debe rechazarla (23505); una línea base nueva no borra las congeladas ni las descartadas anteriores.
  6. **CA6 (si no deseado).** Si se inserta un segundo `episodio_sugerencia` `abierto` para el mismo par, entonces la base debe rechazarlo (23505), de modo que repetir `motor.post_corrida` no abra dos episodios (04 RF-IND-008.CA1).
- **Fuentes:** [00 §5.6]; [00 §6.8]; 04 §5.4 y §5.5 (episodio de sugerencia, estado `descartada`, `origen`); 04 RF-IND-011, RF-IND-013; [ESP Motor] ("línea base congelada, modo sombra de 4 a 8 semanas y 7 indicadores"); [EXP §8.12] (panel fijo, costos constantes, preregistro); [EXP §8.15].
- **Relacionados:** RF-API-014; 04.

**`linea_base`** · [T] [AE] · RLS: E, Sp

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `estado` | `text` | no | Enum 00 §6.8 más 04 §5.5: `en_sombra`, `congelada`, `descartada`. Único parcial `(empresa_id) WHERE estado = 'en_sombra'` |
| `origen` | `text` | no | Enum 04 §5.3: `modo_sombra`, `historia` |
| `sombra_desde` | `date` | no | Nombre canónico de 00. Con `origen = 'historia'` guarda el inicio de la ventana de historia (04 RF-IND-013.CA2) |
| `sombra_hasta` | `date` | sí | Con `origen = 'historia'`, el fin de esa ventana. CHECK `sombra_hasta >= sombra_desde` |
| `congelada_en` | `timestamptz` | sí | |
| `confirmada_por` | `uuid` | sí | FK `usuario` (Administrador) |
| `definiciones` | `jsonb` | no | KPI, definición y fechas preregistradas (esquema de 04) |
| `valores` | `jsonb` | sí | CHECK: no nulo si `estado = 'congelada'`. Valores congelados por indicador |
| `notas` | `text` | sí | |

**`linea_base_panel`** · [T] [AI] · RLS: E, Sp, S · PK `(linea_base_id, producto_id, sucursal_id)`

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `linea_base_id` | `uuid` | no | FK `linea_base` |
| `producto_id`, `sucursal_id` | `uuid` | no | FK |
| `costo_unitario_clp` | `monto_clp` | no | Costo constante de la comparación |

**`indicador`** · [T] · lo escribe el trabajador · RLS: E, Sp, S

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `codigo` | `text` | no | Catálogo de 04 (7 indicadores y la insignia de salud) |
| `periodo_tipo` | `text` | no | Enum: `dia`, `mes` |
| `periodo` | `date` | no | El día, o el primer día del mes |
| `sucursal_id` | `uuid` | sí | FK. Nulo = empresa |
| `clase` | `text` | sí | Nulo = todas |
| `valor`, `valor_bajo`, `valor_alto` | `numeric(20,6)` | sí | Rango para la venta perdida |
| `unidad` | `text` | no | Enum: `clp`, `fraccion`, `dias_habiles`, `unidades`, `conteo` |
| `corrida_id` | `uuid` | sí | FK |
| `linea_base_id` | `uuid` | sí | FK, si se comparó contra una |
| `detalle` | `jsonb` | sí | Pares incluidos, excluidos (sin costo o sin precio) y días medidos (04 §5.3) |
| `calculado_en` | `timestamptz` | no | |

Único `(empresa_id, codigo, periodo_tipo, periodo, coalesce(sucursal_id, nil), coalesce(clase, ''))`.

**`episodio_sugerencia`** · [T] · hecho · lo escribe el trabajador · RLS: E, Sp, S · Dueño del significado: 04 §5.4 y RF-IND-008

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `producto_id`, `sucursal_id` | `uuid` | no | FK. Único parcial `(empresa_id, producto_id, sucursal_id) WHERE estado = 'abierto'` (CA6) |
| `corrida_id` | `uuid` | no | FK `corrida_motor`: corrida en que se abrió |
| `fecha_inicio` | `date` | no | s = `fecha_datos` de esa corrida |
| `cantidad_sugerida` | `cantidad` | no | Q_sug. CHECK > 0 |
| `revision_dias_habiles`, `plazo_dias_habiles` | `dias_habiles` | no | R y L del par en esa corrida |
| `costo_unitario_clp` | `monto_clp` | sí | v al abrir el episodio |
| `fecha_fin` | `date` | no | s + R días hábiles |
| `cantidad_comprada` | `cantidad` | sí | Q_comp al cerrar |
| `estado` | `text` | no | Enum 04 §5.4: `abierto`, `seguido`, `ajustado`, `no_comprado`. Defecto `abierto` |
| `dias_quiebre_fraccion` | `fraccion` | sí | Resultado en la ventana (s, s + R + L] (04 RF-IND-008.CA5) |
| `exceso_final_clp` | `monto_clp` | sí | |
| `creado_en`, `actualizado_en` | `timestamptz` | no | |

Índices: `(empresa_id, estado, fecha_fin)`.

#### 3.4.8 Tablas técnicas

##### RF-BD-019 · Tablas técnicas y resumen del panel: idempotencia, correlativos, resumen, exportaciones y transiciones

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** tablas que la API y el trabajador necesitan: claves de idempotencia, correlativos sin huecos, el resumen por empresa que ve el panel del fundador sin tocar datos comerciales (`resumen_empresa`, entidad de 06 que reemplaza a la antigua tabla de usoa`, 00 §5.1), las exportaciones a Excel que se generan en segundo plano y la lista de transiciones permitidas.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe crear las tablas de esta sección con exactamente las columnas, tipos, nulos, claves, índices y políticas de la especificación.
  2. **CA2 (si no deseado).** Si dos solicitudes del mismo usuario llegan con la misma clave de idempotencia, entonces la base debe aceptar solo una fila en `clave_idempotencia` (23505 para la segunda).
  3. **CA3 (por evento).** Cuando se crea una empresa, la API debe crear sus filas de `correlativo` (`orden_compra`, `traslado`) con `ultimo = 0` y su fila de `resumen_empresa`, en la misma transacción.
  4. **CA4 (ubicuo).** `resumen_empresa` debe contener solo los datos de 06 RF-SEG-006.CA3 (conteos, fechas, estados, consumo de IA del mes y su tope en USD); ninguna columna debe guardar códigos o nombres de productos o proveedores, montos en CLP ni datos personales.
  5. **CA5 (por evento).** Cuando el trabajador acepta una carga o termina una corrida, cuando corre `mantencion.empresa_diaria` y en la actualización periódica de 06 RF-SEG-006.CA4, el trabajador debe recalcular la fila de `resumen_empresa` dentro del contexto de esa empresa; cuando la API registra un consumo de IA, debe sumarlo a `ia_costo_usd_mes` en la misma transacción (reiniciando la suma si cambió `ia_mes`).
- **Fuentes:** [ESP Roles] (panel con plan, estado, alta, última actividad, uso de productos, sucursales, cargas e IA, sin datos comerciales); [00 §5.1] (`resumen_empresa`); 06 RF-SEG-006; 06 RF-SEG-016 y RF-SEG-031 (exportaciones de 7 días); 04 RF-SUG-004.CA6, RF-SUG-015.CA3, RF-COM-021.CA6 (exportar a Excel); [00 §6]; [PMD §3.7] (tabla de uso).
- **Relacionados:** RF-API-005; RF-API-016; RF-API-017.

**`clave_idempotencia`** · RLS: Esp (§3.3.5)

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `id` | `uuid` | no | PK |
| `empresa_id` | `uuid` | sí | FK `empresa`; nulo en rutas de plataforma |
| `usuario_id` | `uuid` | no | FK `usuario`. Único `(usuario_id, clave)` |
| `clave` | `text` | no | Valor del encabezado `Idempotency-Key` (UUID) |
| `metodo`, `ruta` | `text` | no | Método y plantilla de la ruta con sus ids |
| `hash_cuerpo` | `text` | no | SHA-256 del cuerpo canónico y del `If-Match` (decisión T9-3 del plan B1) |
| `estado` | `text` | no | Enum: `en_curso`, `completada` |
| `codigo_http` | `smallint` | sí | |
| `respuesta` | `jsonb` | sí | Cuerpo de la respuesta guardada |
| `creado_en` | `timestamptz` | no | |
| `vence_en` | `timestamptz` | no | `creado_en` + `idempotencia_vigencia_horas` (24 [PROPUESTA]) |

Índices: `(vence_en)`.

**`correlativo`** · [T] · RLS: E, Sp · PK `(empresa_id, tipo)`

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `tipo` | `text` | no | Enum: `orden_compra`, `traslado` |
| `ultimo` | `integer` | no | Defecto 0. CHECK ≥ 0 |

**`resumen_empresa`** · Ref · RLS: E, Sp, Pl-L · PK `empresa_id` · Dueño: 06 (qué guarda y cómo se actualiza); 01 (qué muestra)

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `empresa_id` | `uuid` | no | PK y FK `empresa` |
| `plan_codigo`, `estado` | `text` | no | Plan asignado vigente y estado de la empresa |
| `empresa_creado_en`, `ultima_actividad_en` | `timestamptz` | sí | Fecha de alta y última actividad |
| `productos`, `limite_productos` | `integer` | no | Productos que cuentan para `limite_productos` (01 RF-PLAT-062.CA3) y su límite efectivo |
| `sucursales_activas`, `membresias_activas`, `invitaciones_pendientes` | `integer` | no | |
| `cargas_aceptadas_30_dias_corridos`, `cargas_rechazadas_30_dias_corridos` | `integer` | no | |
| `ultima_carga_aceptada_en` | `timestamptz` | sí | |
| `corridas_exitosas_7_dias_corridos`, `corridas_fallidas_7_dias_corridos` | `integer` | no | |
| `ultima_corrida_exitosa_en` | `timestamptz` | sí | |
| `ia_mes` | `date` | no | Primer día del mes calendario del costo |
| `ia_costo_usd_mes` | `numeric(12,6)` | no | Suma de `consumo_ia.costo_usd_estimado` del mes |
| `ia_tope_usd` | `numeric(10,2)` | no | `limite(empresa, 'ia_tope_mensual_usd')` |
| `solicitud_plan_pago_estado` | `text` | sí | Estado de la solicitud no terminal, si existe |
| `compradores_activos`, `encargados_activos` | `integer` | no | Membresías activas por rol (01 RF-ADM-003.CA1) |
| `whatsapp_conectados` | `integer` | no | Personas con WhatsApp verificado en `canal_persona` (B10, revisión `d2e4f6a8b0c3`); solo el conteo, nunca el número |
| `cargas_cuarentena_30_dias_corridos` | `integer` | no | Cargas en cuarentena de los últimos 30 días corridos |
| `ultima_corrida_estado`, `ultima_corrida_fecha_datos` | `text`, `date` | sí | Estado y fecha de datos de la última corrida diaria o manual |
| `salud_datos_color` | `text` | sí | `verde`, `amarillo` o `rojo`: color de la insignia de salud de datos de la empresa (04 RF-IND-009.CA2, RF-IND-016) [PROPUESTA] |
| `linea_base_estado`, `linea_base_semana`, `linea_base_congelada_en` | `text`, `integer`, `date` | sí | `sin_linea_base`, `midiendo` (con la semana) o `congelada` (con la fecha) (04 RF-IND-016) [PROPUESTA] |
| `actualizado_en` | `timestamptz` | no | |

Tablas hijas de solo lectura en el contexto de plataforma (Ref; RLS: E, Sp, Pl-L; las escribe solo `abasto_worker` con `mantencion.resumen_empresas`), para las métricas de 01 §6.2 y 06 RF-SEG-006.CA3: `resumen_empresa_carga` (`empresa_id`, `mes`, `tipo`, `estado`, `cantidad`: cargas por tipo y estado del mes en curso y del anterior); `resumen_empresa_ultima_carga` (`empresa_id`, `tipo`, `sucursal_codigo`, `sucursal_nombre`, `fecha_datos`, `aceptada_en`: última carga aceptada por tipo y por sucursal); `resumen_empresa_corrida` (`empresa_id`, `corrida_id`, `tipo`, `estado`, `fecha_datos`, `iniciada_en`, `terminada_en`, `intento`, `error_codigo`: las últimas 10 corridas); y `resumen_empresa_ia` (`empresa_id`, `mes`, `funcion`, `modelo`, `costo_usd`, `tokens_entrada`, `tokens_salida`, `tokens_cache_lectura`, `tokens_cache_escritura`, `llamadas`, `conversaciones`, `propuestas_creadas`, `propuestas_aplicadas`: 7 meses, 05 RF-ABA-112). Ninguna lleva códigos o nombres de productos o proveedores, montos en CLP ni datos personales.

**`exportacion`** · [T] [AE] · RLS: E, Sp y la variante de U con `creado_por` en lugar de `usuario_id` (solo la ve quien la pidió, o el trabajador con rol `sistema`) · Retención: `retencion_exportacion_dias_corridos` (§3.7.1)

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `pantalla` | `text` | no | Enum: `sugerencias`, `ajustes`, `reglas`, `ordenes_compra`, `auditoria`, `indicadores` |
| `filtros` | `jsonb` | no | Los filtros de la ruta de lista de esa pantalla, validados con su esquema |
| `estado` | `text` | no | Enum: `en_cola`, `lista`, `fallida`, `vencida` (00 §6.8). Defecto `en_cola` |
| `ruta_almacenamiento` | `text` | sí | `empresas/{empresa_id}/exportaciones/{id}.xlsx` (RF-BD-024) |
| `filas` | `integer` | sí | CHECK ≥ 0 |
| `error_codigo` | `text` | sí | |
| `vence_en` | `timestamptz` | no | `creado_en` + `retencion_exportacion_dias_corridos` |
| `terminada_en` | `timestamptz` | sí | |

**`transicion_permitida`** · RLS: G · solo migraciones · PK `(entidad, desde, hacia)`

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `entidad` | `text` | no | Nombre de la tabla |
| `desde` | `text` | no | Estado de origen, o `_nueva` |
| `hacia` | `text` | no | Estado de destino |

#### 3.4.9 Operación, correo y privacidad

##### RF-BD-031 · Tablas de correo, respaldos, incidentes y solicitudes de privacidad

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** crea las entidades de operación y privacidad que define 06 (00 §5.1): el registro técnico de cada correo transaccional, los respaldos y simulacros, los incidentes de seguridad y las solicitudes de los titulares que atiende el fundador. Las tres últimas son solo de plataforma: ninguna empresa las ve y no guardan datos comerciales.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe crear las tablas de esta sección con exactamente las columnas, tipos, nulos, claves, índices y políticas de la especificación.
  2. **CA2 (por evento).** Cuando el trabajo `correo.enviar` intenta un envío, debe insertar o actualizar la fila de `envio_correo` del envío en la misma transacción en que actualiza la fila de dominio (RF-API-021).
  3. **CA3 (si no deseado).** Si en contexto de empresa se consulta `envio_correo`, entonces la base debe devolver solo las filas de esa empresa; y si en contexto de plataforma se consulta, solo las filas con `empresa_id` nulo.
  4. **CA4 (si no deseado).** Si una consulta en contexto de empresa (cualquier rol, incluido el soporte) toca `respaldo_ejecucion`, `incidente_seguridad` o `solicitud_privacidad`, entonces la base debe devolver 0 filas.
- **Fuentes:** [00 §5.1] (`envio_correo`, `respaldo_ejecucion`, `incidente_seguridad`); 06 §5.2, RF-ARQ-010, RF-OPS-007, RF-OPS-008, RF-SEG-029.CA5, RF-SEG-030; [LEY 21.719].
- **Relacionados:** RF-API-016; RF-API-021; 06.

**`envio_correo`** · [AE] · RLS: Esp (§3.3.5) · `empresa_id` nulo en los correos de plataforma

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `id` | `uuid` | no | PK |
| `empresa_id` | `uuid` | sí | FK `empresa`. Defecto `app.empresa_actual()` |
| `plantilla` | `text` | no | Código de la plantilla (invitación, aviso, OC al proveedor, cuenta) |
| `entidad`, `entidad_id` | `text`, `uuid` | sí | Fila que pidió el correo |
| `destinatario` | `correo` | no | Dato personal (06 RF-SEG-025) |
| `estado` | `text` | no | Enum 06 §5.2: `en_cola`, `enviado`, `rebotado`, `fallido`, `suprimido_en_pruebas` |
| `proveedor_mensaje_id` | `text` | sí | Id del proveedor de correo |
| `intentos` | `smallint` | no | Defecto 0 |
| `ultimo_error` | `text` | sí | Código y texto del proveedor, sin datos personales |
| `rebote_tipo` | `text` | sí | `rebote` o `queja`, del webhook firmado (06 RF-ARQ-010.CA5; spec 2026-11-27-cobro, §4) |
| `rebotado_en` | `timestamptz` | sí | Cuándo llegó el rebote o la queja |

Índices: `(empresa_id, entidad, entidad_id)`, `(estado, creado_en)`, `(proveedor_mensaje_id)`, `(empresa_id, destinatario, rebotado_en) WHERE estado = 'rebotado'`.

**`respaldo_ejecucion`** · RLS: Pu · Sin `empresa_id`

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `id` | `uuid` | no | PK |
| `tipo` | `text` | no | Enum 06: `dump_bd`, `archivos`, `simulacro` |
| `estado` | `text` | no | Enum: `en_curso`, `exitoso`, `fallido` |
| `iniciado_en` | `timestamptz` | no | |
| `terminado_en` | `timestamptz` | sí | |
| `tamano_bytes` | `bigint` | sí | CHECK ≥ 0 |
| `sha256` | `text` | sí | |
| `ubicacion` | `text` | sí | Ruta del respaldo externo, sin credenciales |
| `detalle` | `jsonb` | sí | Sin datos comerciales |

**`incidente_seguridad`** · [AE] · RLS: Pu · Sin `empresa_id`

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `id` | `uuid` | no | PK |
| `detectado_en` | `timestamptz` | no | |
| `descripcion` | `text` | no | |
| `empresas_afectadas` | `uuid[]` | no | Defecto `'{}'` |
| `categorias_datos` | `text[]` | no | Defecto `'{}'` |
| `periodo_desde`, `periodo_hasta` | `timestamptz` | sí | Período del incidente (`periodo` de 06) |
| `medidas` | `text` | sí | |
| `es_vulneracion_confirmada` | `boolean` | no | Defecto `false` (06 RF-SEG-030.CA4) |
| `notificado_agencia_en`, `notificado_empresas_en`, `cerrado_en` | `timestamptz` | sí | |

**`solicitud_privacidad`** · [AE] · RLS: Pu · `empresa_id`: Ref opcional

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `id` | `uuid` | no | PK |
| `empresa_id` | `uuid` | sí | FK `empresa`, si la solicitud trata datos de una pyme |
| `recibida_en` | `timestamptz` | no | Llegada al correo de privacidad |
| `derecho` | `text` | no | Enum: `acceso`, `rectificacion`, `supresion`, `oposicion`, `portabilidad`, `otro` |
| `descripcion` | `text` | no | Sin copiar datos del titular más allá de lo necesario |
| `derivada_a_empresa_en` | `timestamptz` | sí | Derivación a los Administradores de la pyme (06 RF-SEG-029.CA5) |
| `respondida_en` | `timestamptz` | sí | |
| `vence_en` | `timestamptz` | no | `recibida_en` + `derechos_respuesta_dias_corridos` (30) |

Cada cambio de `solicitud_privacidad` escribe `privacidad.solicitud_atendida` en `auditoria` (06 RF-SEG-023.CA6).

### 3.5 Tablas de solo inserción y versionadas

#### RF-BD-020 · Tablas de solo inserción y tablas versionadas

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** lo que sirve de evidencia no se puede cambiar: la auditoría, las versiones de configuración y de los planes, el consumo de IA y el panel congelado. Lo que cambia con el tiempo se versiona sin pisar: políticas por cierre, hechos por carga, resultados por corrida. Las recepciones no son de solo inserción porque 04 permite corregirlas mientras la OC sigue abierta (RF-COM-016); cada corrección queda en la auditoría.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Las tablas de solo inserción deben ser `auditoria`, `configuracion_motor`, `configuracion_plataforma`, `plan`, `consumo_ia` y `linea_base_panel`; los roles en ejecución no deben tener `UPDATE` ni `DELETE` sobre ellas, y cada una debe tener el trigger `app.prohibir_cambio` (mensaje `TABLA_SOLO_INSERCION`), que permite `DELETE` solo cuando `current_user` es `abasto_puerta` (dentro de `app.purgar_auditoria` o de `app.eliminar_datos_empresa_lote`), para que tampoco el dueño las cambie sin desactivarlo en una migración revisada; el trigger rechaza también `TRUNCATE` (disparador por sentencia `<tabla>_prohibir_vaciado`), que no dispara los triggers por fila y que el dueño tiene (plan B1, Tarea 4).
  2. **CA2 (ubicuo).** Las tablas versionadas deben seguir su mecanismo: `configuracion_motor` por `version`; `configuracion_plataforma` y `plan` por `vigente_desde`; `politica_asignada` por `vigente_hasta` y `reemplaza_a_id`; `venta`, `foto_stock` y `comprometido` por `carga_id`, `carga_cobertura` y `reemplazada_por_carga_id`; `resultado_motor`, `resultado_motor_explicacion`, `resultado_traslado` y `plazo_medido` por `corrida_id`; `linea_base` inmutable al congelarse.
  3. **CA3 (ubicuo).** Para leer "lo vigente" la API y el trabajador deben usar una sola función o vista por tabla versionada (`app.configuracion_vigente(clave)`, `app.plan_vigente(codigo)`, la versión mayor vigente de `configuracion_motor`, `vigente_hasta IS NULL`, las vistas de C1, `empresa.corrida_vigente_id`), y ninguna consulta debe reimplementar esa regla.
  4. **CA4 (si no deseado).** Si hay que corregir un dato de una tabla de solo inserción, entonces la corrección debe ser una fila nueva y nunca un cambio de la fila original: una versión nueva en `configuracion_motor`, `configuracion_plataforma` o `plan`, y en `auditoria` o `consumo_ia` una fila de auditoría que explique la corrección (no se insertan consumos negativos).
  5. **CA5 (ubicuo).** Las únicas excepciones son el borrado de una empresa (RF-BD-030), que se hace solo por la función de puerta `app.eliminar_datos_empresa_lote`, y la purga de `auditoria` por retención, que se hace solo por `app.purgar_auditoria`: borra las filas con `instante` anterior a hoy menos `retencion_auditoria_meses` (24) y conserva el registro mínimo de las empresas eliminadas (06 RF-SEG-023.CA3 y CA7).
- **Fuentes:** [00 §5] (tablas de hechos versionadas; configuración inmutable); 01 RF-PLAT-060.CA2 y RF-ADM-005.CA3 (versiones de plan); 04 RF-COM-016 (corrección de recepciones); 06 RF-SEG-023 (purga de la auditoría); [ESP Arquitectura] (auditoría de lo importante); [ESP Motor] (configuración versionada); [PMD §2 puntos 9 a 11].
- **Relacionados:** RF-BD-013; RF-BD-016; RF-BD-021; RF-BD-022.

**Especificación (normativa).** Plan B1, Tarea 4. Las tres funciones son `SECURITY INVOKER` y `SET search_path = ''`. `app.prohibir_cambio` no tiene `EXECUTE` para nadie (solo la usan disparadores); las otras dos, `EXECUTE` solo para `abasto_api` y `abasto_worker`. Cada tabla de solo inserción lleva `<t>_prohibir_cambio` (`BEFORE UPDATE OR DELETE ... FOR EACH ROW`) y `<t>_prohibir_vaciado` (`BEFORE TRUNCATE ... FOR EACH STATEMENT`).

```sql
CREATE FUNCTION app.prohibir_cambio() RETURNS trigger LANGUAGE plpgsql SET search_path = '' AS $$
BEGIN
  IF TG_OP = 'DELETE' AND current_user = 'abasto_puerta' THEN
    RETURN OLD;
  END IF;
  RAISE EXCEPTION 'TABLA_SOLO_INSERCION' USING ERRCODE = 'P0001', DETAIL = TG_TABLE_NAME || ': ' || TG_OP;
END $$;

CREATE FUNCTION app.configuracion_vigente(p_clave text) RETURNS jsonb
  LANGUAGE sql STABLE SET search_path = '' AS $$
  SELECT c.valor FROM abasto.configuracion_plataforma c
  WHERE c.clave = p_clave AND c.vigente_desde <= now() ORDER BY c.vigente_desde DESC LIMIT 1
$$;

CREATE FUNCTION app.plan_vigente(p_codigo text) RETURNS SETOF abasto.plan ROWS 1
  LANGUAGE sql STABLE SET search_path = '' AS $$
  SELECT p.* FROM abasto.plan p
  WHERE p.codigo = p_codigo AND p.vigente_desde <= now() ORDER BY p.vigente_desde DESC LIMIT 1
$$;
```

#### RF-BD-021 · Registro de auditoría

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** guarda quién hizo qué, cuándo, sobre qué fila, cómo estaba antes y cómo quedó, en la misma transacción que el cambio. Las acciones que se auditan las lista cada capítulo y el mecanismo y la retención son de 06; aquí va la forma física y las reglas de contenido.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La API y el trabajador deben insertar la fila de `auditoria` en la misma transacción que el cambio auditado, de modo que si el cambio se revierte la fila tampoco queda, y si la fila no se puede escribir el cambio se revierte.
  2. **CA2 (ubicuo).** `accion` debe tener la forma de los eventos de 00 §3.1, `<entidad>.<hecho>` en snake_case con el hecho en participio, como en 01 §7.1 (por ejemplo `orden_compra.aprobada`, `empresa.suspendida`, `acceso_soporte.autorizado`), y el catálogo único de acciones debe vivir en un solo módulo de `apps/api`, con los nombres que fija cada capítulo dueño.
  3. **CA3 (ubicuo).** `antes` y `despues` deben contener solo las columnas que cambiaron más el `id`, y nunca contraseñas, tokens, `token_hash`, secretos de 2FA, el contenido de archivos ni el valor original de un `cliente_ref`.
  4. **CA4 (opcional).** Donde la acción la haga el super-admin con acceso de soporte, la fila debe llevar `actor_tipo = 'super_admin'`, `acceso_soporte_id` y la `empresa_id` de la empresa atendida, para que el Administrador de esa empresa la vea en su auditoría.
  5. **CA5 (opcional).** Donde la acción la haga el super-admin en el panel de plataforma (suspender, cambiar plan, activar), la fila debe llevar `empresa_id` nulo, `entidad = 'empresa'` y `entidad_id` = la empresa.
  6. **CA6 (opcional).** Donde la acción venga de aplicar una propuesta de Abastin, la fila debe llevar `actor_tipo = 'usuario'` con quien la confirmó y `detalle.propuesta_id`; donde la haga el trabajador por regla (cierre automático de una OC, vencimiento), `actor_tipo = 'sistema'`.
  7. **CA7 (ubicuo).** Todo script de mantención que cambie datos con el rol dueño debe escribir una fila con `actor_tipo = 'sistema'` y `accion = 'mantencion.<nombre_del_script>'`.
  8. **CA8 (por evento).** Cuando el super-admin lee o descarga en modo soporte, la API debe escribir una fila `soporte.lectura` por petición de lectura (método, ruta, entidad e id, sin el contenido) o `soporte.descarga` por descarga o exportación, con `actor_tipo = 'super_admin'` y el `acceso_soporte_id` (01 §7.1, RF-ADM-041.CA5; 06 RF-SEG-007.CA4).
- **Fuentes:** [ESP Arquitectura]; [00 §5.1]; [00 §6] ("toda transición hecha por una persona queda en auditoría"); [PMD §3.6] comprobado en A:models/auditoria.py:36-46 (foto de los datos).
- **Relacionados:** RF-BD-020; 06 (mecanismo y retención); §3.7.1 (`retencion_auditoria_meses`).

**`auditoria`** · solo inserción · RLS: Esp (RF-BD-006.CA6) · RLS activada y forzada

| Columna | Tipo | Nulo | Regla |
|---|---|---|---|
| `id` | `uuid` | no | PK |
| `empresa_id` | `uuid` | sí | FK `empresa`. Nulo en acciones de plataforma |
| `instante` | `timestamptz` | no | Defecto `now()` |
| `actor_usuario_id` | `uuid` | sí | FK `usuario`; nulo si es `sistema` |
| `actor_tipo` | `text` | no | Enum 00 §5.1: `usuario`, `super_admin`, `sistema`, `abastin` |
| `acceso_soporte_id` | `uuid` | sí | FK `acceso_soporte` |
| `accion` | `text` | no | CA2 |
| `entidad` | `text` | no | Nombre de la tabla |
| `entidad_id` | `uuid` | sí | |
| `antes`, `despues` | `jsonb` | sí | CA3 |
| `detalle` | `jsonb` | sí | Motivo, propuesta, archivo, etc. |
| `traza_id` | `text` | sí | Id de la solicitud en el monitoreo |
| `canal` | `text` | no | Enum: `web`, `trabajador`, `script`. `whatsapp` y `teams` [E3] |

Índices: `(empresa_id, instante DESC)`, `(empresa_id, entidad, entidad_id)`, `(actor_usuario_id, instante DESC)`.

### 3.6 Corridas: guardado, publicación y conservación

**En simple.** Cada vez que el motor calcula, guarda una fila por producto × sucursal con todos los números y otra con la explicación paso a paso. Lo guarda todo de una vez y solo entonces lo publica: si algo falla a mitad de camino, sigues viendo el cálculo anterior. Para no llenar la base, el detalle de cálculos viejos se borra después de un tiempo, salvo el que respalda una orden de compra.

#### RF-BD-022 · Publicación atómica de una corrida

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** los resultados de una corrida se insertan y se publican en una sola transacción. Las pantallas leen siempre los resultados de `empresa.corrida_vigente_id`, así que nunca ven un cálculo a medias.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando el motor termina el cálculo, el trabajador debe, en una sola transacción: borrar cualquier fila previa de esa `corrida_id` en `resultado_motor`, `resultado_motor_explicacion`, `resultado_traslado` y `plazo_medido` (restos de un intento fallido); insertar todas las filas nuevas; salvo en una `vista_previa`, insertar las propuestas que genera el motor y escribir `clasificacion` si corresponde; fijar la corrida en `exitosa` con `terminada_en`, `filas_resultado` y `resumen`; y, si `tipo` no es `vista_previa`, fijar `empresa.corrida_vigente_id` y `publicada_en`.
  2. **CA2 (ubicuo).** Las rutas de sugerencias deben leer solo filas de `empresa.corrida_vigente_id`; una corrida en `en_proceso`, `fallida` o `vista_previa` nunca debe aparecer en ellas.
  3. **CA3 (si no deseado).** Si la transacción de CA1 falla después de insertar parte de las filas, entonces la base debe revertirla completa, `empresa.corrida_vigente_id` no debe cambiar y una prueba que fuerza la falla tras la mitad de las filas debe ver los resultados anteriores intactos.
  4. **CA4 (ubicuo).** Para cargar muchas filas, el trabajador debe copiar los datos a una tabla temporal sin RLS (`COPY`) y pasarlos con `INSERT … SELECT` a la tabla con RLS, porque `COPY FROM` no se admite en tablas con RLS (sin verificar en la versión de Postgres de Supabase); nunca debe usar un rol con bypass para hacerlo.
  5. **CA5 (si no deseado).** Si la corrida que termina tiene `fecha_datos` anterior a la de la corrida vigente, entonces el trabajador debe marcarla `exitosa` sin publicarla y dejarlo en `resumen.no_publicada_motivo = 'FECHA_DATOS_ANTERIOR'`.
  6. **CA6 (ubicuo).** Las propuestas del motor deben insertarse con `clave_dedup` (por ejemplo `recepcion_inferida:<orden_compra_id>:<fecha>`: una propuesta `recepcion.confirmar_inferida` por OC y día, 03 RF-MOT-024.CA1), de modo que una corrida nueva no duplique una propuesta pendiente igual.
- **Fuentes:** [00 §6.4] ("si `tipo` ≠ `vista_previa`, pasa a ser `empresa.corrida_vigente_id`"); [ESP Recorrido] ("si falla se conserva el último cálculo bueno"); [PMD §1.3] comprobado en A:services/excel_loader.py:24-33 (filas dobles por cargas que se pisan).
- **Relacionados:** RF-API-020; RF-BD-016.

#### RF-BD-023 · Conservación de corridas, resultados y hechos

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** define cuánto se guarda el detalle de cada cálculo y de los hechos cargados, con los plazos de la tabla única de 06 RF-SEG-031 (correspondencia física en §3.7.1). La fila de la corrida (fecha, estado, resumen) se guarda siempre; el detalle por producto se purga según su uso, salvo la foto mensual que pide 03 para medir el pronóstico. Los plazos se leen de `configuracion_plataforma` y se cambian sin tocar código.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe considerar "corrida del día" de una empresa y una `fecha_datos` a la última corrida `exitosa` de tipo `diaria` o `manual` por `terminada_en`.
  2. **CA2 (por evento).** Cuando corre la mantención diaria de la empresa, el trabajador debe borrar las filas de `resultado_motor`, `resultado_traslado` y `plazo_medido` de las corridas `vista_previa`, `fallida`, `cancelada` o `exitosa` que no son corrida del día, terminadas hace más de `retencion_corrida_auxiliar_dias_corridos` (7 [PROPUESTA]).
  3. **CA3 (por evento).** Cuando corre la mantención diaria, el trabajador debe borrar las filas de `resultado_motor`, `resultado_traslado` y `plazo_medido` de las corridas del día con `fecha_datos` anterior a hoy menos `retencion_resultado_dias_corridos` (90 [PROPUESTA], mayor que `modo_sombra_semanas_max` = 8 semanas), y las de `resultado_motor_explicacion` con `fecha_datos` anterior a hoy menos `retencion_explicacion_dias_corridos` (35 [PROPUESTA]).
  4. **CA4 (si no deseado).** Si una fila de `resultado_motor` está referenciada por una `orden_compra_linea` o un `ajuste_manual`, si una fila de `resultado_traslado` está referenciada por una `traslado_linea`, si la fila pertenece a `empresa.corrida_vigente_id`, o si la fila de `resultado_motor` es de la primera corrida exitosa (`diaria` o `manual`) con `fecha_datos` en el mes siguiente a cada mes cerrado y tiene menos de `retencion_foto_mensual_meses` (25) meses (foto mensual de 03 RF-MOT-003.CA5), entonces la purga no debe borrarla y, salvo en la foto mensual, tampoco debe borrar su explicación.
  5. **CA5 (ubicuo).** La purga debe conservar la fila de `corrida_motor` y fijar `resultados_purgados_en` o `explicaciones_purgadas_en`; si alguien pide después los resultados o la explicación purgados, la API debe responder 410 `RESULTADOS_PURGADOS` con la fecha de la purga.
  6. **CA6 (por evento).** Cuando corre la primera mantención diaria de cada mes, el trabajador debe borrar las filas de `venta`, `foto_stock` y `comprometido` con fecha anterior al primer día del mes que está `retencion_hechos_meses` (36) meses antes del mes actual y recortar `carga_cobertura` a esa fecha; y cuando corre cualquier mantención diaria, debe borrar las filas de hechos de las cargas que llevan `retencion_hechos_reemplazados_dias_corridos` días corridos en `reemplazada` (desde `reemplazada_en`), conservando la fila de `carga_archivo` (02 RF-DAT-130.CA1 y CA3).
  7. **CA7 (por evento).** Cuando corre la mantención diaria, el trabajador debe borrar las filas de `clasificacion` con `mes` anterior a hoy menos `retencion_clasificacion_meses` (24 [PROPUESTA]); `indicador`, `linea_base`, `linea_base_panel` y `episodio_sugerencia` no se purgan.
  8. **CA8 (ubicuo).** La purga debe borrar por lotes cuyo tamaño fija 06, sin bloquear las corridas ni la lectura de sugerencias, y no debe dejar una carga con sus filas borradas a medias (02 RF-DAT-130.CA6).
- **Fuentes:** 02 RF-DAT-130 (hechos 36 meses; filas de cargas reemplazadas a los 90 días); 03 RF-MOT-003.CA5 (foto mensual); 06 RF-SEG-031 (25 meses de la foto mensual); [PMD §2 punto 10]; [PMD §6.4]; [ESP Motor] (modo sombra de 4 a 8 semanas); [EXP §8.12]; A:config.py:94-100 (el prototipo guardaba 60 días de una foto reducida).
- **Relacionados:** tabla única de conservación de 06 RF-SEG-031 (correspondencia física en §3.7.1); 06 §11 pregunta 10; RF-API-022.

### 3.7 Almacenamiento de archivos

#### RF-BD-024 · Estructura y acceso del almacenamiento privado

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada ambiente tiene un bucket privado. Todo objeto vive bajo la carpeta de su empresa, con rutas armadas solo con ids del servidor. Nadie accede directo: la API entrega una URL firmada de vida corta después de comprobar el permiso sobre la entidad dueña del archivo.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Cada ambiente (local, pruebas, producción) debe tener un bucket privado llamado `abasto-privado`, sin acceso público ni listado público, al que solo acceden la API y el trabajador con credenciales de servidor.
  2. **CA2 (ubicuo).** Las rutas deben ser exactamente las de la especificación, armadas solo con `empresa_id`, ids de entidad, número y revisión; nunca deben contener el nombre original del archivo, un RUT, un correo ni un nombre de persona o empresa.
  3. **CA3 (si no deseado).** Si la API va a firmar una URL para una ruta que no empieza con `empresas/<empresa_id del contexto>/`, entonces debe negarse con 404 `NO_ENCONTRADO` y registrar el intento en el monitoreo.
  4. **CA4 (ubicuo).** La API debe entregar una URL firmada solo después de leer, con RLS, la fila dueña del archivo (`carga_archivo` u `orden_compra`); la vigencia de la URL la fija 06.
  5. **CA5 (ubicuo).** Un objeto se escribe una sola vez y no se sobrescribe: la ruta incluye el id de la carga o la revisión de la OC.
  6. **CA6 (ubicuo).** La descarga debe enviar `Content-Disposition: attachment` con el nombre original del archivo (o el nombre del documento de la OC o de la exportación) codificado con `filename*` según RFC 6266 (DOC-RFC6266), y el `Content-Type` del formato. El original de una carga rechazada con `ARCHIVO_SOSPECHOSO` no se entrega (06 RF-ARQ-009.CA3).
  7. **CA7 (si no deseado).** Si un registro (monitoreo, auditoría, mensaje de error) fuera a incluir el contenido de un archivo, entonces el sistema debe omitirlo y registrar solo la ruta y el tamaño.
- **Fuentes:** [ESP Arquitectura] ("almacenamiento privado de archivos"); [LEY 21.719] (minimización).
- **Relacionados:** RF-API-010; RF-API-017; 06 (tecnología del almacenamiento).

**Rutas (normativa):**

| Objeto | Ruta | Lo escribe |
|---|---|---|
| Archivo original de una carga | `empresas/{empresa_id}/cargas/{carga_id}/original.{csv\|txt\|xls\|xlsx\|xlsm}` | El navegador, con la URL firmada de subida (RF-API-010.CA2) |
| Reporte de errores de una carga | `empresas/{empresa_id}/cargas/{carga_id}/errores.csv` | El trabajador, al rechazar o con advertencias |
| Documento enviado de una OC | `empresas/{empresa_id}/ordenes_compra/{orden_compra_id}/oc-{numero}-r{revision}.{pdf\|xlsx}` | El trabajador, al enviar por correo (copia exacta de lo enviado) |
| Exportación a Excel | `empresas/{empresa_id}/exportaciones/{exportacion_id}.xlsx` | El trabajador, en `documentos.exportar` (RF-API-017) |
| Exportación completa de la empresa | `empresas/{empresa_id}/exportaciones/{exportacion_id}.zip` | El trabajador, en `documentos.exportar` con `tipo` = `empresa_completa` (06 RF-SEG-032) |

Las plantillas de carga descargables (02) son archivos del repositorio en `apps/api` y no se guardan en el bucket.

#### RF-BD-025 · Conservación de archivos

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** los archivos originales se guardan un tiempo como evidencia y después se borran; sus errores por fila quedan sin el valor; los hechos ya cargados quedan en la base hasta su propia retención (RF-BD-023.CA6). Los documentos enviados de una OC se guardan mientras exista la OC.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando corre la mantención diaria, el trabajador debe borrar el original y el reporte de errores, vaciar `carga_error.valor` (las filas quedan con fila, columna, código y mensaje) de las cargas `aceptada` o `reemplazada` con `creado_en` (subida) anterior a hoy menos `retencion_archivo_original_dias_corridos` (90 [PROPUESTA], 02 RF-DAT-130.CA2) y fijar `archivo_purgado_en`, conservando `carga_archivo` con sus conteos y `errores_por_codigo`.
  2. **CA2 (por evento).** Cuando corre la mantención diaria, el trabajador debe hacer lo mismo con las cargas `rechazada` o `descartada` que llevan más de `retencion_archivo_rechazado_dias_corridos` (30 [PROPUESTA]) días corridos desde el rechazo o el descarte (06 RF-SEG-031).
  3. **CA3 (si no deseado).** Si alguien pide el archivo o el reporte de una carga purgada, entonces la API debe responder 410 `ARCHIVO_PURGADO` con `detalle.purgado_en` y seguir mostrando la carga, sus conteos, `errores_por_codigo` y sus errores por fila sin el valor.
  4. **CA4 (ubicuo).** Los documentos de OC no se purgan; se borran solo con la empresa (RF-BD-030). Al cumplir `retencion_exportacion_dias_corridos`, se borra el archivo de la exportación y la fila pasa a `vencida`.
  5. **CA5 (si no deseado).** Si el borrado de un objeto falla, entonces el trabajador no debe fijar `archivo_purgado_en` ni vaciar `carga_error.valor`, y debe reintentarlo en la mantención siguiente.
- **Fuentes:** 02 RF-DAT-130.CA2 (archivo original a los 90 días, conservando `carga_error` con `valor` vaciado); [LEY 21.719] (datos mínimos); [EXP §9.2] (detectar un archivo idéntico al de ayer: basta el `hash`, que se conserva).
- **Relacionados:** tabla única de conservación de 06 RF-SEG-031 (correspondencia física en §3.7.1); 06 §11 pregunta 10.

#### 3.7.1 Correspondencia física de la conservación

La única tabla de plazos de conservación es la de 06 RF-SEG-031 (00 §8.7), y aquí no se repiten sus valores: esta tabla dice solo dónde aplica cada clave en el modelo físico. 02 RF-DAT-130 y 05 RF-ABA-101 citan las mismas claves. Todas las claves son de nivel P (`configuracion_plataforma`) y [PROPUESTA] mientras el fundador no las confirme; la purga las lee al correr, sin desplegar código.

| Dato | Clave | Desde | Después | Requisito |
|---|---|---|---|---|
| Archivo original de una carga aceptada o reemplazada, su reporte de errores y el `valor` de sus filas de `carga_error` | `retencion_archivo_original_dias_corridos` | Subida (`creado_en`) | Se borran el archivo y el reporte; `carga_error` queda con `valor` vaciado; quedan `carga_archivo`, sus conteos y `errores_por_codigo` | RF-BD-025.CA1; 02 RF-DAT-130.CA2; 06 RF-SEG-031 |
| Lo mismo, de una carga rechazada o descartada | `retencion_archivo_rechazado_dias_corridos` | Rechazo o descarte | Igual | RF-BD-025.CA2 |
| Filas de hechos de una carga `reemplazada` | `retencion_hechos_reemplazados_dias_corridos` | `reemplazada_en` | Se borran las filas; queda `carga_archivo` | RF-BD-023.CA6; 02 RF-DAT-130.CA3 |
| `venta`, `foto_stock`, `comprometido` y `carga_cobertura` vigentes | `retencion_hechos_meses` | Primer día del mes | Se borran los meses más antiguos | RF-BD-023.CA6; 02 RF-DAT-130.CA1 |
| Campos numéricos de `resultado_motor`, `resultado_traslado` y `plazo_medido` de las corridas del día | `retencion_resultado_dias_corridos` | `fecha_datos` | Se borran, salvo las excepciones de RF-BD-023.CA4 | RF-BD-023.CA3 |
| Foto mensual de `resultado_motor` (primera corrida exitosa del mes siguiente a cada mes cerrado) | `retencion_foto_mensual_meses` | Mes al que corresponde | Se borra | RF-BD-023.CA4; 03 RF-MOT-003.CA5 |
| `resultado_motor_explicacion` | `retencion_explicacion_dias_corridos` | `fecha_datos` | Se borra; quedan los campos de C2 | RF-BD-023.CA3 |
| Vistas previas y corridas que no son del día | `retencion_corrida_auxiliar_dias_corridos` | `terminada_en` | Se borran sus filas de resultado | RF-BD-023.CA2 |
| `clasificacion` | `retencion_clasificacion_meses` | `mes` | Se borra | RF-BD-023.CA7 |
| `auditoria` | `retencion_auditoria_meses` | `instante` | Se borra, salvo el registro mínimo de una empresa eliminada (`empresa.eliminada`) | RF-BD-020.CA5; 06 RF-SEG-023.CA7 |
| Contenido de `mensaje` (Abastin) | `retencion_conversacion_dias_corridos` | Último mensaje de la conversación | Se borra el contenido; quedan la conversación, sus fechas, `consumo_ia` y las propuestas | 05 RF-ABA-101.CA1 |
| `exportacion` y su archivo | `retencion_exportacion_dias_corridos` | `creado_en` | Se borra el archivo; la `exportacion` pasa a `vencida` | RF-BD-025.CA4; 06 RF-SEG-016 |
| `invitacion` (correo de las terminadas) | `retencion_invitacion_dias_corridos` | Paso a `aceptada`, `vencida` o `revocada` | Se reemplaza el correo por un valor anónimo | 06 RF-SEG-031 |
| `solicitud_plan_pago` (datos de contacto de las terminadas) | `retencion_solicitud_plan_pago_meses` | Paso a `activo` o `descartada` | Se borran los datos de contacto; la solicitud queda | 06 RF-SEG-031 |
| `envio_correo` | `retencion_envio_correo_meses` | `creado_en` | Se borra | 06 RF-SEG-031 |
| `clave_idempotencia` | `idempotencia_vigencia_horas` | `creado_en` | Se borra | RF-API-005.CA5 |
| Sesiones vencidas de Better Auth | `retencion_sesion_vencida_dias_corridos` | Vencimiento | Se borran | 06 RF-SEG-010.CA6 |
| Trabajos terminados de la cola | `retencion_trabajo_cola_dias_corridos` | Término | Se borran | 06 RF-SEG-031 |
| `incidente_seguridad` | `retencion_incidente_anios` | `cerrado_en` | Se borra | 06 RF-SEG-030.CA5 |
| Respaldos | `retencion_respaldo_dias_corridos` | Creación | Vencen solos | 06 RF-OPS-007 |
| Documentos de OC, `indicador`, `linea_base`, `linea_base_panel`, `episodio_sugerencia`, maestros (también los eliminados lógicamente), OC, recepciones, mapeos, alias, calendario, días especiales, `carga_archivo` y `corrida_motor` | — | — | Se borran solo con la empresa (RF-BD-030) | 02 RF-DAT-130.CA4 |

Ninguna purga borra filas que referencien una OC no terminal, una línea base o un indicador guardado (06 RF-SEG-031.CA3), y todas corren empresa por empresa con el contexto de cada una (RF-API-022).

### 3.8 Better Auth y el dominio

**En simple.** Better Auth maneja las cuentas, las contraseñas, el ingreso con Google, las sesiones y la segunda clave. Abasto maneja todo lo demás. Cada persona tiene una fila en las dos partes, unidas por un id, y la base las mantiene iguales sola. Las empresas y los miembros los crea siempre Abasto, y Better Auth recibe una copia para saber en qué empresa estás trabajando.

#### RF-BD-026 · Correspondencia Better Auth ↔ dominio

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** fija qué tabla manda en cada dato y cómo se mantienen iguales: el usuario nace en Better Auth y se copia al dominio; la empresa y la membresía nacen en el dominio y se copian a Better Auth. Las copias las hacen triggers de la base en la misma transacción, así que nunca quedan a medias.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Las tablas de Better Auth (`user`, `session`, `account`, `verification`, `organization`, `member`, `invitation`, `jwks` y `rateLimit`, 00 §3.2, más la tabla propia `bloqueo_ingreso` de `better_auth` (D29), y sin la tabla de la 2FA hasta B10, C3) deben vivir en el esquema `better_auth` con el DDL que genera la CLI de Better Auth para la versión fijada, aplicado por una revisión de Alembic; la migración propia de Better Auth no debe ejecutarse en pruebas ni en producción.
  2. **CA2 (por evento).** Cuando se inserta o actualiza una fila de `better_auth."user"`, el trigger `app.espejo_usuario` debe crear o actualizar `abasto.usuario` con `auth_user_id = user.id`, `correo = lower(email)`, `nombre = name`, `es_super_admin = (role = 'admin')` y `tiene_2fa = false` (hasta B10 no existe `"twoFactorEnabled"`, C3, y la columna `usuario.tiene_2fa` tampoco: decisión T2-1, así que el trigger no la escribe y la API la responde `false`); al insertar copia además `terminos_version` y `terminos_aceptados_en`, y al actualizar solo si esas dos columnas de `user` cambiaron (decisión 5.3 del plan B1), escribiendo `usuario.terminos_aceptados` en `auditoria` cuando la aceptación copiada no es nula; cuando se borra, debe fijar `usuario.eliminado_en` y desactivar sus membresías.
  3. **CA3 (por evento).** Cuando se inserta o actualiza una `abasto.empresa`, el trigger `app.espejo_organizacion` debe crear o actualizar `better_auth.organization` con `id = empresa.id::text`, `slug = empresa.id::text` y `name = nombre_fantasia`; cuando la empresa queda `eliminada`, debe borrar la organización y sus miembros.
  4. **CA4 (por evento).** Cuando una `abasto.membresia` queda `activa`, el trigger `app.espejo_miembro` debe crear o actualizar `better_auth.member` con `id = membresia.id::text`, `"organizationId" = empresa_id::text`, `"userId" = usuario.auth_user_id` y `role = rol`; cuando queda `desactivada` o se borra, debe borrar el miembro.
  5. **CA5 (ubicuo).** La web debe exponer de Better Auth solo la lista cerrada de rutas de 06 RF-SEG-033.CA1; toda otra ruta debe responder 404 sin cambiar filas. En particular, debe bloquear las rutas de Better Auth que crean, cambian o borran organizaciones, miembros e invitaciones, y las del plugin admin que suplantan usuarios, los bloquean, cambian su rol o los crean o borran; solo deben quedar habilitadas las de 06 RF-SEG-033.CA1 (registro, ingreso, sesión, contraseña, cambio de organización activa y `jwks`; desde B10, la 2FA, C3). `better_auth.invitation` queda sin uso en la etapa 1, y las invitaciones viven solo en `abasto.invitacion`.
  6. **CA6 (ubicuo).** La marca de super-admin solo debe fijarla el comando `uv run abasto-admin otorgar-super-admin <correo>`, ejecutado por el fundador con el rol `abasto_migraciones`, que exige correo verificado, ninguna membresía `activa` y a lo más `super_admin_max` cuentas, fija `user.role = 'admin'` y escribe una fila de auditoría con `actor_tipo = 'sistema'`, `canal = 'script'` y `accion = 'usuario.super_admin_otorgado'` (nombre de 01 RF-ADM-001.CA1); ninguna ruta de la API debe poder hacerlo, y la base rechaza con `SUPER_ADMIN_SOLO_POR_COMANDO` (P0001) cualquier inserción o cambio de `user.role` hacia o desde `'admin'` que no venga de `abasto_migraciones` (decisiones 5.2 y 5.10 del plan B1).
  7. **CA7 (si no deseado).** Si la organización activa de la sesión no corresponde a una membresía `activa` del usuario en una empresa no `eliminada`, entonces la API debe responder 403 `SIN_EMPRESA_ACTIVA` aunque Better Auth tenga aún el miembro.
  8. **CA8 (ubicuo).** Las pruebas de los triggers deben correr contra el DDL generado para la versión fijada; los nombres de columnas de Better Auth de este requisito (`"organizationId"`, `"userId"`, `"activeOrganizationId"`) son los de su documentación, verificados contra el DDL de la versión fijada (B1 Tarea 1), y se ajustan en la misma revisión si difieren; `reautenticado_en`, `terminos_version` y `terminos_aceptados_en` son columnas adicionales (D15, D29).
- **Fuentes:** [ESP Arquitectura] ("Login con Better Auth (organizaciones, admin, 2FA)"); [00 §3.2] (correspondencia `organization` ↔ `empresa`, `member` ↔ `membresia`, `invitation` ↔ `invitacion`, `user` ↔ `usuario`); [ESP Roles] (2FA obligatoria del super-admin y de los administradores).
- **Relacionados:** RF-BD-007; RF-API-002; 06 (técnica de autenticación, 2FA con Google, cookie y validación de la sesión).

### 3.9 Migraciones con Alembic

#### RF-BD-027 · Una sola historia de migraciones con Alembic

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** todo cambio del esquema es una revisión de Alembic revisada y probada, en una sola línea de historia. Con 3 a 5 agentes trabajando en paralelo, la regla de una sola cabeza evita que dos ramas creen historias que no se pueden unir.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Alembic debe vivir en `apps/api/migraciones/`, con la tabla `alembic_version` en el esquema `abasto`, conexión con el rol `abasto_migraciones` (RF-BD-003.CA2) tomada de un secreto del ambiente de despliegue, `SET ROLE abasto_owner` al crear objetos para que su dueño sea `abasto_owner`, y nombres de archivo `AAAAMMDD_HHMM_<revision>_<slug>.py`.
  2. **CA2 (si no deseado).** Si `alembic heads` devuelve más de una cabeza en una rama, entonces CI debe fallar y la rama debe rehacer su revisión sobre la cabeza de la rama principal antes de unirse; las revisiones de unión (`merge`) están prohibidas.
  3. **CA3 (ubicuo).** La revisión que crea una tabla con `empresa_id` debe incluir, en la misma revisión, la activación de RLS, sus políticas, sus grants, sus índices y sus triggers, escritos explícitamente con `op.execute`.
  4. **CA4 (ubicuo).** Las migraciones deben aplicarse solo en el paso de despliegue que definen 06 y 08, antes de publicar la versión nueva de la API y del trabajador; la API y el trabajador nunca deben migrar al arrancar.
  5. **CA5 (por evento).** Cuando arranca la API o el trabajador, debe comparar `alembic_version` con la cabeza esperada que trae su compilación y, si la base está atrasada, negarse a atender y reportarlo en el chequeo de salud.
  6. **CA6 (si no deseado).** Si el código de `apps/api` o `packages/engine` fuera de las pruebas llama a `create_all`, entonces CI debe fallar.
  7. **CA7 (ubicuo).** El autogenerado de Alembic solo puede usarse como borrador; las funciones, triggers, políticas, vistas y dominios se escriben a mano en la revisión.
  8. **CA8 (ubicuo).** El DDL de Better Auth y el esquema de Procrastinate deben entrar como revisiones de Alembic copiadas de sus versiones fijadas, y subir de versión cualquiera de esas bibliotecas debe traer una revisión con la diferencia.
- **Fuentes:** [ESP Arquitectura] (Alembic); [ESP Etapas] (agentes en paralelo, unión con pruebas en verde); [PMD §1.6] comprobado en A:db.py:60-72 y A:db.py:219-245; [PMD §2 punto 5].
- **Relacionados:** RF-BD-028; RNF-BD-001; 08 (método).

#### RF-BD-028 · Migraciones reversibles y cambios sin corte

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** toda revisión se puede deshacer y se prueba ida y vuelta. Los cambios que rompen (quitar o renombrar columnas, endurecer tipos) se hacen en dos publicaciones, para que la versión anterior del código siga funcionando mientras se despliega la nueva.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Toda revisión debe tener `downgrade`, y CI debe ejecutar sobre una base vacía `upgrade head`, `downgrade base` y otra vez `upgrade head` sin errores.
  2. **CA2 (ubicuo).** Quitar o renombrar una columna o tabla, angostar un tipo o agregar `NOT NULL` a una columna con datos debe hacerse en dos publicaciones: en la primera se agrega lo nuevo, se copian los datos y el código usa ambos; en la segunda, después de comprobarlo en producción, se quita lo antiguo.
  3. **CA3 (ubicuo).** Una migración de datos debe ser una revisión aparte, idempotente, por lotes, y debe escribir una fila de auditoría con `accion = 'mantencion.migracion_datos'`.
  4. **CA4 (ubicuo).** Cada migración debe fijar `lock_timeout` (`migracion_lock_timeout_segundos`, 00 §8.6) y crear los índices de tablas con datos de producción con `CREATE INDEX CONCURRENTLY` dentro de un bloque de autocommit.
  5. **CA5 (si no deseado).** Si una migración falla en producción, entonces su transacción debe revertirse, el despliegue debe detenerse y la API y el trabajador deben seguir en la versión anterior.
  6. **CA6 (ubicuo).** Agregar un valor a una enumeración debe reemplazar el CHECK agregando el nuevo como `NOT VALID` y validándolo después, sin reescribir la tabla.
  7. **CA7 (ubicuo).** Toda revisión debe aplicarse primero en el ambiente de pruebas y solo después en producción.
- **Fuentes:** [ESP Etapas] (ambientes local, pruebas y producción); [PMD §2 punto 5].
- **Relacionados:** RF-BD-027; 06 (ambientes y puertas).

#### RF-BD-029 · Datos de referencia y datos iniciales de cada empresa

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** los datos que la plataforma necesita para funcionar (planes, configuración de plataforma, transiciones, feriados) entran por revisiones de datos; los de cada empresa nueva los crea la API al crear la empresa. Los datos de prueba nunca van en las migraciones.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Una revisión de datos debe insertar por clave natural la primera versión de los planes `gratis` y `pago` con los valores de 00 §7.2 (y la revisión de la prueba de 30 días, la de `prueba`, `una_sucursal` y `pago` Multisucursal, desde `datos/20261117_prueba_30_dias/planes.json`) y de 01 RF-PLAT-060.CA3, las claves P de 00 §8 y de §3.7.1 en `configuracion_plataforma`, todas las transiciones de RF-BD-002.CA1 en `transicion_permitida` y los feriados de Chile desde el 1 de enero del año de (hoy − `historia_ideal_meses`) hasta el 31 de diciembre del año siguiente (02 RF-DAT-021.CA3; contenido y fuente: 02).
  2. **CA2 (por evento).** Cuando se crea una empresa (registro o alta asistida), la API debe crear en la misma transacción: la fila de `empresa`, la versión 1 de `configuracion_motor` con los valores por defecto de 00 §8, el `calendario` de la empresa, los `correlativo`, el `resumen_empresa`, el `onboarding` (`no_iniciado` en el registro, `no_aplica` en el alta asistida), el `plan_asignado` de la prueba con su término y la sucursal inicial y, en el registro, la membresía del Administrador (01 RF-PLAT-010.CA2 y RF-ADM-004.CA1).
  3. **CA3 (si no deseado).** Si una revisión de datos se aplica dos veces, entonces el resultado debe ser el mismo que aplicarla una vez.
  4. **CA4 (ubicuo).** Los datos de prueba (incluidas las dos empresas que usan las pruebas de aislamiento) deben vivir en `apps/api/pruebas/datos/` (decisión 1 del plan de B0: las rutas de 06 RF-ARQ-002 mandan sobre las de 07) y no deben aplicarse en pruebas ni en producción por una migración.
- **Fuentes:** [ESP Planes] ("límites y precios guardados como configuración"); [ESP Recorrido] (registro en la prueba de 30 días, decisión del fundador del 17-11-2026); [00 §7.2]; [00 §8].
- **Relacionados:** RF-API-008; 02 (feriados).

### 3.10 Borrado de una empresa: soporte de datos

#### RF-BD-030 · Orden y alcance del borrado físico de una empresa

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cuando vence el plazo de arrepentimiento, se borran todos los datos comerciales y personales de la empresa, tabla por tabla en un orden que respeta las claves foráneas, y queda solo el registro mínimo de 00 §6.7. Las exigencias legales y lo que pasa con los respaldos son de 06.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El trabajo de borrado debe primero anular las referencias circulares o a la misma tabla (`empresa.corrida_vigente_id`, `orden_compra_linea.ajuste_manual_id`, `ajuste_manual.orden_compra_linea_id`, `ajuste_manual.reemplazado_por_id`, `membresia.invitacion_id`, `carga_archivo.reemplazada_por_carga_id`, `politica_asignada.reemplaza_a_id`, `producto.proveedor_principal_id`, `propuesta.vista_previa_corrida_id`) y después llamar a `app.eliminar_datos_empresa_lote` tabla por tabla en este orden: `resultado_motor_explicacion`, `recepcion_linea`, `recepcion`, `orden_compra_linea`, `ajuste_manual`, `regla_recurrente`, `traslado_linea`, `traslado`, `resultado_traslado`, `episodio_sugerencia`, `resultado_motor`, `plazo_medido`, `clasificacion`, `indicador`, `linea_base_panel`, `linea_base`, `propuesta`, `pregunta_caso`, `mensaje`, `consumo_ia`, `conversacion`, `onboarding`, `orden_compra`, `venta`, `foto_stock`, `comprometido`, `carga_cobertura`, `carga_error`, `corrida_motor`, `carga_archivo`, `mapeo_columnas`, `mapeo_documento`, `configuracion_motor`, `politica_asignada`, `producto_proveedor`, `producto_equivalencia`, `dia_pedido_proveedor`, `ruta_traslado`, `dia_especial`, `calendario`, `sucursal_alias`, `cliente_relacionado`, `producto`, `proveedor`, `notificacion`, `exportacion`, `envio_correo`, `invitacion`, `membresia_sucursal`, `membresia`, `plan_asignado`, `solicitud_plan_pago`, `auditoria`, `acceso_soporte`, `clave_idempotencia`, `correlativo`, `resumen_empresa`, `alerta_plataforma`, `sucursal`. Una tabla con [T] que no esté en la lista hace fallar la prueba de CA3.
  2. **CA2 (por evento).** Cuando termina el borrado de filas, el trabajador debe borrar todos los objetos con prefijo `empresas/<empresa_id>/` del almacenamiento, la organización y los miembros en `better_auth`, y dejar la `empresa` en `eliminada` con solo las columnas de 00 §6.7 (las demás en nulo).
  3. **CA3 (ubicuo).** Después del borrado, una consulta de conteo con `empresa_id` = la empresa borrada debe dar 0 en todas las tablas con [T], y la prueba de esta regla debe recorrer el catálogo para no depender de una lista escrita a mano.
  4. **CA4 (ubicuo).** Los usuarios que se quedan sin ninguna membresía se dan de baja como en 01 RF-PLAT-008.CA1 y RF-PLAT-083.CA3: se borran sus filas de Better Auth (`user`, `session`, `account`, `twoFactor`) y su fila de `usuario` queda anonimizada ("Usuario eliminado", correo anónimo único, `eliminado_en`) con el mismo `id`, para que la auditoría de plataforma y `empresa.eliminacion_pedida_por` sigan siendo válidas; los que siguen en otra empresa se conservan. Las filas de `preferencia_aviso` de un usuario dado de baja se borran.
  5. **CA5 (si no deseado).** Si el borrado se interrumpe, entonces el trabajo debe poder reanudarse y terminar sin error, porque cada lote es idempotente.
- **Fuentes:** [00 §6.7]; [ESP Arquitectura] ("borrado de la empresa a pedido"); [LEY 21.719].
- **Relacionados:** RF-BD-007.CA6; RF-API-023; 06.

### 3.11 API: reglas comunes

**En simple.** La web, el panel del fundador y Abastin hablan con los datos solo a través de la API. Todas las rutas siguen las mismas reglas: se sabe quién eres por tu sesión, la empresa la pone el servidor, los errores tienen siempre la misma forma, las listas se piden por páginas y las acciones importantes no se pueden repetir por accidente.

#### RF-API-001 · Rutas, versión y formato

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** fija la forma de todas las rutas y respuestas para que la web y las pruebas puedan tratarlas igual. Sigue 00 §3.1 y §3.4.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La API debe exponer sus rutas bajo `/api/v1/`, con recursos en plural snake_case, acciones como subrecurso en infinitivo con `POST` (por ejemplo `POST /api/v1/ordenes_compra/{id}/aprobar`) y el panel del fundador bajo `/api/v1/plataforma/`.
  2. **CA2 (si no deseado).** Si una solicitud a una ruta que no es de plataforma trae `empresa_id` en el cuerpo, en los parámetros o en cualquier campo, entonces la API debe responder 422 `VALIDACION` con el campo marcado `CAMPO_NO_PERMITIDO`; todos los modelos de entrada de Pydantic deben rechazar campos desconocidos.
  3. **CA3 (ubicuo).** Los cuerpos deben ser JSON UTF-8 con campos snake_case iguales a las columnas canónicas; las fechas en ISO 8601 (`2026-10-31`) y los instantes en ISO 8601 con el desfase de America/Santiago (`2026-10-31T14:05:00-03:00`); la API debe aceptar instantes con cualquier desfase.
  4. **CA4 (ubicuo).** Las cantidades y los montos deben viajar como números JSON con hasta 4 decimales, nunca como texto, y la configuración del serializador de Pydantic debe garantizarlo para `Decimal`.
  5. **CA5 (ubicuo).** Un recurso se devuelve como objeto; una lista como `{"datos": [...], "pagina": {...}}` (RF-API-004); una creación con 201 y encabezado `Location`; una operación que sigue en segundo plano con 202, `Location` y el recurso en su estado inicial.
  6. **CA6 (ubicuo).** La API debe publicar su contrato OpenAPI en `/api/v1/openapi.json` en los ambientes local y de pruebas, y no publicarlo en producción [PROPUESTA].
- **Fuentes:** [00 §3.1] (ruta de la API, JSON); [00 §3.4] (formatos); [ESP Arquitectura] (FastAPI, Pydantic v2).
- **Relacionados:** RNF-API-001.

#### RF-API-002 · Autenticación y contexto de empresa por solicitud

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** antes de leer cualquier dato, la API comprueba el token firmado que manda el servidor de la web (06 RF-ARQ-005), resuelve quién llama y en qué empresa trabaja, arma C7 y fija el contexto en la base. El super-admin trabaja en una empresa solo con un acceso de soporte vigente que indica en un encabezado; la empresa sale de ese acceso, nunca de lo que mande el cliente. Quien debe tener 2FA no pasa sin haber dado el segundo factor en esa sesión, aunque haya entrado con Google.
- **Criterios de aceptación:**
  1. **CA1 (si no deseado).** Si una solicitud a cualquier ruta distinta de `GET /api/v1/salud`, `/salud/lista`, `/salud/trabajador` y de las rutas Público (token) (entre ellas `POST /api/v1/proveedor/pedido/consultar`, `/confirmar` y `/despachar`, 04 RF-COM-026) no trae el token EdDSA de 06 RF-ARQ-005, entonces la API debe responder 401 `NO_AUTENTICADO`; y si lo trae pero falla su firma, `iss`, `aud` o `exp`, o `app.sesion_vigente(sid)` no devuelve fila o devuelve otra empresa activa que la de `emp`, debe responder 401 `SESION_INVALIDA`. La web nunca debe enviar a la API el token de sesión de Better Auth ni su cookie.
  2. **CA2 (por evento).** Cuando llega una solicitud a una ruta de empresa, la API debe resolver el usuario (`usuario.auth_user_id` = `sub`), la empresa activa (`emp`), la membresía `activa`, el rol y las sucursales permitidas, y llamar a `app.fijar_contexto` (RF-BD-004) antes de la primera consulta; si no hay membresía activa en esa empresa, debe responder 403 `SIN_EMPRESA_ACTIVA` (o `MEMBRESIA_DESACTIVADA` si la membresía existe desactivada).
  3. **CA3 (opcional).** Donde la solicitud de un super-admin con `mfa` verdadero traiga el encabezado `X-Abasto-Acceso-Soporte: <acceso_soporte_id>`, la API debe resolverlo con `app.resolver_acceso_soporte`, tomar de ahí la empresa y el alcance, y fijar el contexto con rol `soporte_lectura` o `soporte_escritura`; si la función no devuelve fila, o el usuario no es super-admin, debe responder 403 `ACCESO_SOPORTE_INVALIDO` (o `ACCESO_SOPORTE_TERMINADO` si el acceso venció o fue revocado, 01 RF-ADM-041.CA6). En contexto de soporte, toda ruta que llama al modelo (`POST /api/v1/conversaciones`, `POST /api/v1/conversaciones/{id}/mensajes`, `POST /api/v1/cargas/{id}/proponer_mapeo_abastin`) y la confirmación de propuestas deben responder 403 `SIN_PERMISO` (00 §9; 05 RF-ABA-003.CA2).
  4. **CA4 (si no deseado).** Si una ruta de `/api/v1/plataforma/` la llama un usuario que no es super-admin, entonces la API debe responder 403 `SIN_PERMISO`; si lo es pero su token trae `mfa` falso, 403 `SEGUNDO_FACTOR_REQUERIDO`; si no, debe fijar el contexto de plataforma (`es_plataforma`, rol `plataforma`, sin empresa).
  5. **CA5 (si no deseado).** Si llama un super-admin, o un usuario con una membresía `activa` de Administrador en alguna empresa, y su sesión no tiene el segundo factor verificado (`mfa` falso del token, 06 RF-SEG-011.CA2) o no tiene 2FA configurada, entonces la API debe responder 403 `SEGUNDO_FACTOR_REQUERIDO` en todas las rutas salvo `GET /api/v1/sesion`, que devuelve `requiere_2fa = true` para que la web pida el código o lleve a configurarla, aunque `usuario.tiene_2fa` sea verdadero; y si `usuario.terminos_version` difiere de `terminos_version_vigente`, debe responder 403 `TERMINOS_PENDIENTES` salvo en `GET /api/v1/sesion`, `POST /api/v1/usuarios/yo/aceptar_terminos`, `POST /api/v1/usuarios/yo/eliminar`, `GET /api/v1/empresa/eliminacion`, `POST /api/v1/empresa/cancelar_eliminacion` y `POST /api/v1/empresa/exportar` (01 RF-PLAT-007; cambio del 25-11-2026: quien no acepta una versión nueva puede llevarse los datos de su empresa y cancelar un borrado).
  6. **CA6 (si no deseado).** Si la empresa del contexto está `suspendida` o `por_eliminar`, entonces la API debe responder 403 `EMPRESA_SUSPENDIDA` o `EMPRESA_POR_ELIMINAR` (con `detalle.estado`) a sus usuarios en todas las rutas de empresa, salvo `GET /api/v1/sesion` y, en `por_eliminar`, `POST /api/v1/empresa/cancelar_eliminacion` para el Administrador; el modo soporte se rechaza con 403 `EMPRESA_SUSPENDIDA` (con `detalle.estado`) y los accesos de soporte se revocan o vencen solos (01 RF-PLAT-080.CA4 y CA5). Como excepciones, el Administrador conserva `GET /api/v1/accesos_soporte`, `POST /api/v1/accesos_soporte/{id}/revocar` y `GET /api/v1/auditoria` filtrada por `acceso_soporte_id` (01 RF-PLAT-080.CA7), y en `por_eliminar` también `POST /api/v1/exportaciones` con `tipo` = `empresa_completa` y su descarga (06 RF-SEG-032; 01 RF-PLAT-081.CA6).
  7. **CA7 (ubicuo).** Las herramientas de Abastin deben ejecutarse dentro de la misma transacción y del mismo contexto de la solicitud que las invoca, y ningún argumento que entregue el modelo debe poder cambiar la empresa, el usuario, el rol ni las sucursales del contexto.
  8. **CA8 (por evento).** Cuando una solicitud autenticada termina bien, la API debe actualizar `usuario.ultimo_acceso_en` si el valor guardado tiene más de `actividad_resolucion_minutos` (15 [PROPUESTA]); y debe fijar `empresa.ultima_actividad_en` solo cuando la solicitud es de un usuario con membresía activa (rol distinto de soporte, plataforma y sistema) y es un inicio de sesión, `POST /api/v1/cargas`, `POST /api/v1/conversaciones/{id}/mensajes` o una acción que escribe `auditoria` con `actor_tipo = 'usuario'` (01 RF-PLAT-013.CA1 y CA2).
- **Fuentes:** [00 §10.2 C7]; 06 RF-ARQ-005 (token EdDSA con `sid`, `emp`, `sa` y `mfa`); 06 RF-SEG-011 (2FA también al entrar con Google); 01 RF-PLAT-007, RF-PLAT-013, RF-PLAT-080.CA4; [ESP Arquitectura] ("la empresa la determina el servidor antes de llamar al modelo"); [ESP Roles] (2FA, soporte autorizado y registrado); [00 §6.7] (suspensión).
- **Relacionados:** RF-BD-004; RF-BD-007; RF-BD-026; 06 (emisión del token y gancho del segundo factor).

#### RF-API-003 · Formato único de error

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** todo error tiene la misma forma y un código estable que la web usa para decidir qué mostrar. El mensaje está escrito para la persona. Los errores por fila de un archivo no son errores de la API: viven en la carga.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Toda respuesta 4xx o 5xx debe tener el cuerpo `{"error": {"codigo": "...", "mensaje": "...", "detalle": {...}, "campos": [...], "traza_id": "..."}}`, con `codigo` del catálogo de esta sección y `traza_id` igual al id de la solicitud en el monitoreo.
  2. **CA2 (ubicuo).** `mensaje` debe estar en español de Chile, con tuteo y sin jerga (00 §3.7), y nunca debe incluir trazas, SQL, nombres de tablas ni ids o datos de otra empresa.
  3. **CA3 (si no deseado).** Si el cuerpo o los parámetros no son válidos, entonces la API debe responder 422 `VALIDACION` con `campos` = lista de `{campo, codigo, mensaje}`, donde `campo` es la ruta JSON (por ejemplo `lineas[2].cantidad_unidades_compra`) y `codigo` uno de `REQUERIDO`, `FORMATO_INVALIDO`, `DEBE_SER_POSITIVO`, `FUERA_DE_RANGO`, `VALOR_NO_PERMITIDO`, `CAMPO_NO_PERMITIDO`.
  4. **CA4 (si no deseado).** Si la base devuelve un error, entonces la API debe traducirlo así: 23505 → 409 `CONFLICTO_UNICIDAD`; 23503 → 422 `REFERENCIA_INVALIDA`; 23514 → 422 `VALIDACION`; `P0001 TRANSICION_NO_PERMITIDA` → 409 `TRANSICION_NO_PERMITIDA`; 42501 (política RLS) → 404 `NO_ENCONTRADO` más una alerta en el monitoreo; cualquier otro → 500 `ERROR_INTERNO` registrado en el monitoreo.
  5. **CA5 (si no deseado).** Si se pide o se referencia un id que no existe, que es de otra empresa o que está fuera de las sucursales del Encargado, entonces la API debe responder 404 `NO_ENCONTRADO` (o 422 `REFERENCIA_INVALIDA` si viene en el cuerpo), nunca 403.
  6. **CA6 (ubicuo).** Una carga con errores por fila debe responder bien al registrarse (202), y sus errores deben leerse en `GET /api/v1/cargas/{id}/errores` con `fila`, `columna`, `valor`, `codigo`, `es_bloqueante` y `mensaje` (RF-BD-012).
  7. **CA7 (si no deseado).** Si la API responde 503, entonces debe incluir `Retry-After` y `detalle.servicio` (`base`, `almacenamiento`, `ia`, `correo`).
  8. **CA8 (ubicuo).** El catálogo debe vivir en un solo módulo de `apps/api`, y una prueba de CI debe fallar si la API emite un código que no está en él, o si un código de error de API que citan las listas de códigos de 01 §6.1 y de 06, o los criterios de 01 a 06 en un "responder …" o "rechazar con …", no está en este catálogo con el mismo nombre.
- **Fuentes:** [00 §3.1] (códigos en MAYÚSCULAS_CON_GUION_BAJO); [00 §3.7]; 01 §6.1 (códigos de error de 01); 06 RF-ARQ-005.CA4 y RF-SEG-011.CA3; [ESP Arquitectura] ("se explica fila por fila"; "errores registrados en el monitoreo").
- **Relacionados:** RF-BD-002.CA2.

**Catálogo de códigos de error de la API (normativo).** Un solo nombre por concepto: `SEGUNDO_FACTOR_REQUERIDO` (01 y 06) reemplaza a `REQUIERE_2FA`; `LIMITE_PLAN_EXCEDIDO` reemplaza a `LIMITE_PLAN` de 01; `CONFLICTO_UNICIDAD` reemplaza a `CODIGO_DUPLICADO` de 01 (con `detalle.restriccion` = la unicidad que se repite); `EMPRESA_POR_ELIMINAR` se separa de `EMPRESA_SUSPENDIDA`.

| Código | HTTP | Cuándo | `detalle` |
|---|---|---|---|
| `NO_AUTENTICADO` | 401 | Sin token de la web | — |
| `SESION_INVALIDA` | 401 | Token con firma, emisor, audiencia o vigencia no válidos, o sesión cerrada o vencida (06 RF-ARQ-005.CA4) | — |
| `CREDENCIALES_INVALIDAS` | 401 | Correo o contraseña incorrectos (01 RF-PLAT-004) | — |
| `CORREO_NO_VERIFICADO` | 403 | Cuenta sin correo verificado (01 RF-PLAT-003) | — |
| `SEGUNDO_FACTOR_REQUERIDO` | 403 | Quien requiere 2FA no tiene el segundo factor verificado en la sesión (`mfa` falso) o no lo configuró. Se crea en B10, cuando existe la 2FA de Abasto (C3) | — |
| `TERMINOS_PENDIENTES` | 403 | El usuario no aceptó la versión vigente de los términos (01 RF-PLAT-007) | `terminos_version_vigente` |
| `REAUTENTICACION_REQUERIDA` | 403 | Acción sensible sin una verificación reciente (06 RF-SEG-012): hasta B10, sin 2FA de Abasto (C3), la de la sesión; desde B10, un código TOTP | — |
| `SIN_EMPRESA_ACTIVA` | 403 | Sin empresa activa o sin membresía en ella | — |
| `MEMBRESIA_DESACTIVADA` | 403 | La membresía del usuario en esa empresa está desactivada | — |
| `ACCESO_SOPORTE_INVALIDO` | 403 | Encabezado de soporte no válido (distinto de `ACCESO_SOPORTE_TERMINADO`, que es un acceso vencido o revocado) | — |
| `ACCESO_SOPORTE_TERMINADO` | 403 | El acceso de soporte venció o fue revocado (01 RF-ADM-041.CA6) | `terminado_en` |
| `EMPRESA_SUSPENDIDA` | 403 | Empresa `suspendida` | `estado` |
| `EMPRESA_POR_ELIMINAR` | 403 | Empresa `por_eliminar` | `estado`, `eliminacion_programada_en` |
| `FUNCION_NO_HABILITADA` | 403 | Función del plan apagada | `funcion` |
| `PRUEBA_VENCIDA` | 403 | La prueba de 30 días terminó y la empresa no tiene plan de pago: queda en solo lectura; solo se puede pedir plan (`/api/v1/solicitudes_plan_pago`) o autorizar soporte (decisión del fundador, 17-11-2026; 00 §7.2) | — |
| `SIN_PERMISO` | 403 | El rol no puede hacer esto | `accion` |
| `SUCURSAL_NO_PERMITIDA` | 403 | Encargado con una sucursal que no es suya en el cuerpo | `sucursal_id` |
| `SOPORTE_SOLO_LECTURA` | 403 | Escritura con acceso de soporte de lectura | — |
| `CORREO_NO_COINCIDE` | 403 | La sesión no es del correo invitado (01 RF-PLAT-031) | — |
| `NO_ENCONTRADO` | 404 | Id inexistente, de otra empresa o fuera de alcance | — |
| `RESULTADOS_PURGADOS`, `ARCHIVO_PURGADO` | 410 | Detalle o archivo ya borrado por conservación | `purgado_en` |
| `FUNCION_RETIRADA` | 410 | La función ya no existe; p. ej. extender la prueba de 30 días, que dejó de existir con el plan Gratis para siempre (decisión del fundador, 25-11-2026) | — |
| `IDEMPOTENCIA_REQUERIDA` | 428 | Falta `Idempotency-Key` | — |
| `REVISION_REQUERIDA` | 428 | Falta `If-Match` | — |
| `REVISION_DESACTUALIZADA` | 412 | La revisión cambió | `revision_actual` |
| `VALIDACION` | 422 | Cuerpo o parámetros no válidos | `campos` |
| `REFERENCIA_INVALIDA` | 422 | Un id del cuerpo no existe para la empresa | `campo` |
| `CURSOR_INVALIDO` | 422 | Cursor alterado o de otros filtros | — |
| `IDEMPOTENCIA_CONFLICTO` | 422 | Misma clave con otro cuerpo u otra ruta | — |
| `RUT_INVALIDO` | 422 | El dígito verificador no corresponde (01 RF-PLAT-011.CA3; 02 RF-DAT-102.CA2) | `campo` |
| `CODIGO_2FA_INVALIDO` | 422 | Código de segundo factor incorrecto. Se crea en B10, con la 2FA de Abasto (C3) | — |
| `DURACION_FUERA_DE_RANGO` | 422 | Duración de acceso de soporte fuera de 1 hora a `soporte_duracion_max_dias_corridos` × 24 | `minimo_horas`, `maximo_horas` |
| `NOMBRE_NO_COINCIDE` | 422 | El nombre escrito no es el nombre de fantasía (01 RF-PLAT-081.CA3) | — |
| `ENCARGADO_SIN_SUCURSAL` | 422 | Encargado sin ninguna sucursal asignada | — |
| `TRANSICION_NO_PERMITIDA` | 409 | El estado actual no permite la acción | `estado_actual`, `accion` |
| `CONFLICTO_UNICIDAD` | 409 | Repite un código o una regla de unicidad | `restriccion` (en las sucursales, `sucursal_codigo` o `sucursal_nombre`; decisión T11-3) |
| `LIMITE_PLAN_EXCEDIDO` | 409 | Se pasaría un límite del plan | `clave`, `limite`, `uso` |
| `TOPE_IA_ALCANZADO` | 409 | Consumo de IA del mes en el tope | `fraccion_usada` (sin USD para la empresa) |
| `IDEMPOTENCIA_EN_CURSO` | 409 | La misma clave se está procesando | — |
| `ARCHIVO_NO_SUBIDO` | 409 | Se registra una carga sin el archivo en el almacenamiento | — |
| `PROPUESTA_VENCIDA` | 409 | La propuesta venció o cambiaron sus datos | — |
| `CONFIRMACION_REQUERIDA` | 409 | La acción necesita una confirmación explícita en el cuerpo (por ejemplo `confirmar_sobrerrecepcion`, `confirmar_sobre_limite`) | `confirmacion` y los valores que se muestran (por ejemplo `saldo`, `cantidad`, `empresas`) |
| `VISTA_PREVIA_REQUERIDA` | 409 | Cambio de configuración del motor sin una vista previa exitosa con los mismos parámetros (03 RF-MOT-141.CA4) | — |
| `YA_TIENE_EMPRESA` | 409 | El usuario ya tiene una membresía activa (01 RF-PLAT-010.CA5) | — |
| `YA_ES_MIEMBRO` | 409 | El correo ya es miembro de la empresa | — |
| `INVITACION_PENDIENTE_EXISTE` | 409 | Ya hay una invitación pendiente a ese correo | — |
| `INVITACION_NO_VIGENTE` | 409 | La invitación venció, se revocó o ya se aceptó | — |
| `ULTIMO_ADMINISTRADOR` | 409 | La acción dejaría a la empresa sin un Administrador activo | — |
| `ACCION_SOBRE_SI_MISMO` | 409 | Un Administrador intenta quitarse el rol o desactivarse a sí mismo | — |
| `SUCURSAL_UNICA` | 409 | Se desactivaría o eliminaría la única sucursal activa | — |
| `SUCURSAL_CON_PENDIENTES` | 409 | La sucursal tiene OC o traslados abiertos | `ordenes_compra`, `traslados` |
| `SUCURSAL_CON_DATOS` | 409 | No se puede eliminar una sucursal con datos | — |
| `EJEMPLO_EN_USO` | 409 | No se puede quitar el ejemplo: una OC o un traslado que ya salió (enviado, con recepción o cerrado) usa un producto o proveedor con código `EJEMPLO-` | `ordenes_compra`, `traslados` (números) |
| `BODEGA_CENTRAL_EXISTE` | 409 | La empresa ya tiene una bodega central | — |
| `SOLICITUD_ABIERTA` | 409 | Ya hay una solicitud de plan de pago no terminal (01 RF-PLAT-070.CA4) | `solicitud_id`, `estado` |
| `HORARIO_NO_DISPONIBLE` | 409 | El horario elegido para la reunión de puesta en marcha ya no está libre: otro cliente lo tomó o dejó de estar en la agenda (01 RF-PLAT-074.CA3) | — |
| `CAMBIO_FUERA_DE_PLAZO` | 409 | El cliente quiere cambiar o cancelar su reunión con menos de `cambio_hasta_horas` de anticipación (01 RF-PLAT-074.CA6) | `horas` |
| `LIMITE_DE_CAMBIOS` | 409 | El cliente llegó al tope de reprogramaciones de su reunión (3) o de reuniones canceladas en la misma solicitud (3): lo ve con el fundador (01 RF-PLAT-074.CA6) | — |
| `OPERACION_DE_RECUPERACION_RECIENTE` | 409 | Se pide un cambio de correo o un restablecimiento de 2FA dentro de `recuperacion_reciente_dias_corridos` del otro (01 RF-ADM-043.CA6, RF-ADM-044.CA6) | — |
| `ACCESO_SOPORTE_VIGENTE` | 409 | Ya hay un acceso de soporte `solicitado` o `autorizado` (01 RF-ADM-040.CA3) | `acceso_soporte_id` |
| `ARCHIVO_DEMASIADO_GRANDE` | 413 | Más de `carga_tamano_max_mb` | `maximo_mb` |
| `FORMATO_NO_SOPORTADO` | 415 | Formato de archivo no aceptado | `formatos` |
| `DEMASIADAS_SOLICITUDES` | 429 | Límite de solicitudes de 06 | — |
| `ERROR_INTERNO` | 500 | Error no previsto | — |
| `SERVICIO_NO_DISPONIBLE` | 503 | Base, almacenamiento, IA o correo no disponibles | `servicio` |
| `EN_MANTENCION` | 503 | Mantención programada en curso (06 RF-OPS-010) | `termina_en` |

Ejemplo de mensaje: `LIMITE_PLAN_EXCEDIDO` con `clave = limite_usuarios` → "Tu plan permite hasta 2 usuarios y ya tienes 2, contando las invitaciones pendientes. Revoca una invitación o pide el plan de pago."

#### RF-API-004 · Paginación, filtros y orden

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** las listas pueden tener cientos de miles de filas (sugerencias de una red, errores de un archivo), así que se piden por páginas con un cursor, que no se salta ni repite filas aunque entren filas nuevas.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Toda ruta de lista debe aceptar `limite` (por defecto `api_pagina_defecto` = 50, máximo `api_pagina_max` = 500 [PROPUESTA]) y `cursor`, y responder `pagina = {limite, siguiente_cursor, total}`, con `siguiente_cursor` nulo en la última página.
  2. **CA2 (ubicuo).** `total` debe ser el conteo con los mismos filtros, salvo en `auditoria`, `notificaciones` y mensajes de una conversación, donde debe ser nulo.
  3. **CA3 (si no deseado).** Si `limite` supera 500 o es menor que 1, o un filtro u orden no está en la lista de la ruta, entonces la API debe responder 422 `VALIDACION`.
  4. **CA4 (si no deseado).** Si el `cursor` fue alterado o se usa con otros filtros u otro orden, entonces la API debe responder 422 `CURSOR_INVALIDO`.
  5. **CA5 (ubicuo).** El orden se pide con `orden=campo` o `orden=-campo` (descendente) entre los campos permitidos de cada ruta, y el desempate debe ser siempre por `id`.
  6. **CA6 (ubicuo).** Los filtros deben ser: igualdad `campo=valor`; varios valores separados por coma (hasta 100); rangos `campo_desde` y `campo_hasta` (inclusive); y `q` para buscar texto (contiene, sin distinguir mayúsculas, mínimo 2 caracteres) en los campos que diga la ruta.
- **Fuentes:** [ESP Recorrido] ("lista filtrable por proveedor, sucursal y clases"); [00 §7.2] (hasta 50.000 productos y 16 sucursales en Pago).
- **Relacionados:** claves `api_pagina_defecto` y `api_pagina_max` (00 §8.6; §8.2).

#### RF-API-005 · Idempotencia de cargas y acciones

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** las rutas que crean algo o cambian un estado llevan una clave que manda la web. Si la misma solicitud llega dos veces (doble clic, corte de red, reintento), la segunda devuelve la misma respuesta que la primera sin repetir el efecto.
- **Criterios de aceptación:**
  1. **CA1 (si no deseado).** Si una ruta marcada "Idem" en los mapas no trae el encabezado `Idempotency-Key` con un UUID, entonces la API debe responder 428 `IDEMPOTENCIA_REQUERIDA`.
  2. **CA2 (por evento).** Cuando llega una clave nueva, la API debe guardar `clave_idempotencia` en estado `en_curso` en una transacción corta propia, ejecutar la acción y, al terminar, guardar `codigo_http` y `respuesta` con estado `completada`; si la acción termina en 5xx, debe borrar la clave para permitir el reintento.
  3. **CA3 (por evento).** Cuando llega una clave ya `completada` del mismo usuario, con la misma ruta y el mismo `hash_cuerpo`, la API debe devolver el mismo código y cuerpo guardados, con el encabezado `Idempotency-Replayed: true`, sin repetir el efecto.
  4. **CA4 (si no deseado).** Si la clave existe con otra ruta u otro cuerpo, entonces la API debe responder 422 `IDEMPOTENCIA_CONFLICTO`; si está `en_curso`, 409 `IDEMPOTENCIA_EN_CURSO` con `Retry-After`.
  5. **CA5 (ubicuo).** Las claves deben vencer a las `idempotencia_vigencia_horas` (24 [PROPUESTA]) y la tarea periódica debe purgarlas (RF-API-022).
  6. **CA6 (si no deseado).** Si una acción llega con una clave nueva pero el estado ya no la permite (por ejemplo aprobar una OC ya `aprobada`), entonces la API debe responder 409 `TRANSICION_NO_PERMITIDA`: la idempotencia no reemplaza el control de estado.
  7. **CA7 (si no deseado).** Si se registra dos veces la misma `carga_id`, entonces la API debe devolver la carga existente con 200 y no debe encolar otro procesamiento.
- **Fuentes:** [00 §10.1] (07 define la idempotencia de aprobar, enviar y recibir); [ESP Recorrido] (carga diaria).
- **Relacionados:** tabla `clave_idempotencia`; clave nueva `idempotencia_vigencia_horas`.

#### RF-API-006 · Control de concurrencia con la revisión de la fila

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** si dos personas editan la misma OC o la misma configuración, la segunda que guarda recibe un aviso en vez de pisar el trabajo de la primera. Un Administrador aprueba exactamente la versión de la OC que vio.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Toda respuesta con un recurso editable debe traer el campo `revision` y el encabezado `ETag: "<revision>"`.
  2. **CA2 (si no deseado).** Si un `PATCH`, `PUT`, `DELETE` o una acción marcada "Rev" en los mapas no trae `If-Match`, entonces la API debe responder 428 `REVISION_REQUERIDA`; se exceptúa `PUT /api/v1/preferencias_aviso`, que reemplaza completas las preferencias del propio usuario y solo él las cambia.
  3. **CA3 (si no deseado).** Si la revisión de `If-Match` no es la actual, entonces la API debe responder 412 `REVISION_DESACTUALIZADA` con `detalle.revision_actual` y no cambiar nada; la API debe hacer la escritura con `WHERE id = :id AND revision = :revision` y tratar 0 filas afectadas como este caso.
  4. **CA4 (por evento).** Cuando cambia una línea de una OC o de un traslado, el trigger debe sumar 1 a la `revision` de la cabecera, de modo que una aprobación con la revisión anterior falle con 412.
  5. **CA5 (ubicuo).** En `configuracion_motor`, la revisión de `If-Match` debe ser la `version` vigente.
- **Fuentes:** [00 §6.1] ("cualquier cambio de líneas … exige aprobar de nuevo"); A:models/fuente_dato.py:37-45 (el prototipo devolvía 409 cuando dos administradores guardaban a la vez).
- **Relacionados:** RF-BD-001.CA5.

#### RF-API-007 · Orden de los controles: sesión, plan, rol, estado y límites

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada ruta aplica los controles siempre en el mismo orden, para que la misma situación dé siempre el mismo error. Las funciones y límites del plan se consultan por C6, nunca preguntando si el plan es Pago.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La API debe aplicar los controles en este orden y responder con el primero que falle: sesión (401) → segundo factor (403) → términos pendientes (403) → empresa activa o acceso de soporte (403) → estado de la empresa (403) → función del plan (403) → rol, sucursal y solo lectura (403) → existencia (404) → encabezados `Idempotency-Key` e `If-Match` (428) → cuerpo (422) → revisión (412) → estado de la entidad (409) → límite del plan (409).
  2. **CA2 (ubicuo).** La API debe consultar funciones y límites solo con `funcion_habilitada(empresa, clave)`, `limite(empresa, clave)` y `uso(empresa, clave)` de C6, con los límites efectivos = `plan_asignado.limites_propios` sobre los de la versión vigente del plan del mismo `codigo` (`app.plan_vigente`); y, si la empresa tiene una `solicitud_plan_pago` en `integrando`, `funcion_habilitada` y `limite` deben usar la versión vigente del plan `pago` (más los límites propios del plan asignado, si los hay), sin cambiar el plan asignado (01 RF-PLAT-061.CA5 y RF-ADM-011.CA4).
  3. **CA3 (por evento).** Cuando una operación puede pasar un límite, la API debe bloquear con `SELECT … FOR UPDATE` la fila vigente de `plan_asignado` de la empresa, contar el uso y crear la fila en la misma transacción, de modo que dos solicitudes simultáneas no pasen juntas el límite.
  4. **CA4 (si no deseado).** Si el Encargado envía en el cuerpo una sucursal que no es suya, entonces la API debe responder 403 `SUCURSAL_NO_PERMITIDA`.
  5. **CA5 (opcional).** Donde el contexto sea de soporte, la API debe permitir las rutas `GET` marcadas S-L, y solo con alcance `lectura_escritura` las de escritura marcadas S-E; cualquier otra escritura debe responder 403 `SOPORTE_SOLO_LECTURA` (alcance de lectura) o `SIN_PERMISO` (ruta no permitida al soporte).
  6. **CA6 (ubicuo).** Los límites se deben comprobar donde dice la tabla siguiente, y en ninguna otra parte.
- **Fuentes:** [00 §7]; [00 §9]; [00 §10.2 C6]; [ESP Planes].
- **Relacionados:** 01 (valores y regla exacta de conteo).

**Dónde se comprueba cada límite o función (normativo):**

| Clave | Rutas o trabajos que la comprueban |
|---|---|
| `limite_sucursales` | `POST /api/v1/sucursales`; `PATCH /api/v1/sucursales/{id}` que reactiva |
| `limite_usuarios` | `POST /api/v1/invitaciones`; `POST /api/v1/membresias/{id}/activar`; `POST /api/v1/invitaciones/{id}/reenviar` de una invitación vencida; `POST /api/v1/invitaciones/aceptar`, solo con las membresías activas (01 RF-PLAT-031.CA6) |
| `limite_productos` | `POST /api/v1/productos`; trabajo `cargas.procesar` al crear productos (conducta al exceder: 02) |
| `ia_tope_mensual_usd` | `POST /api/v1/conversaciones/{id}/mensajes`; `POST /api/v1/cargas/{id}/proponer_mapeo_abastin`; toda llamada al modelo (conducta: 05) |
| `red_multisucursal` | Sucursal con rol `bodega_central` (`POST /api/v1/sucursales`); rutas de `rutas_traslado`, `traslados` y `traslados_sugeridos` (`GET /api/v1/traslados_sugeridos`, `GET /api/v1/traslados` y las demás de RF-API-013); el motor apaga la red si es falsa |
| `abastin_permanente` | No bloquea la creación de conversaciones: `asesor` existe en ambos planes, con tope. Decide, al crear una conversación `asesor`, si se le da el grupo de herramientas Operación (lectura L12 a L16 y propuestas P08 a P10), y los avisos del asesor permanente (05 RF-ABA-003.CA1, RF-ABA-061.CA5, RF-ABA-062.CA6) |
| `onboarding_conversacional` | `POST /api/v1/conversaciones` con `tipo = 'onboarding'` responde 403 `FUNCION_NO_HABILITADA` si es falsa, si el `onboarding` de la empresa está en `no_aplica` o si `empresa.origen_alta` = `asistida` (05 RF-ABA-003.CA4) |
| `conectores` | `GET /api/v1/conectores`, `POST /api/v1/conectores` y las demás rutas de conectores, y el receptor firmado `POST /api/v1/integraciones/entrada/{receptor}/{tipo}` (02 RF-DAT-200 a RF-DAT-204; adelantado en el prototipo el 20-11-2026); trabajo `conectores.sincronizar` |
| `envio_pedidos_proveedor` | `POST /api/v1/ordenes/{id}/enviar_correo`: en Gratis responde 403 `FUNCION_NO_HABILITADA`; la orden se descarga, la manda la persona y se marca como enviada |
| `canales_mensajeria` | `POST /api/v1/abastin/mis_canales/whatsapp` y `POST /api/v1/abastin/mis_canales/teams` (pedir el código del canal de la persona: cada código de WhatsApp es una plantilla pagada; B10, adelantado en el prototipo el 20-11-2026); los canales que ofrece `PUT /api/v1/abastin/aprobacion`; las demás rutas de las etapas 3 y 4 (§8) |
| `cobro_en_linea` | Rutas de las etapas 3 y 4 (§8) |
| Solicitud en `integrando` | Toda la tabla: una prueba debe crear una bodega central y una ruta de traslado en una empresa Gratis con su solicitud en `integrando` y comprobar que pasan, y que fallan con `FUNCION_NO_HABILITADA` al descartar la solicitud (CA2) |

### 3.12 API: mapa de recursos

Leyenda de roles: **A** Administrador; **C** Comprador; **E** Encargado de sucursal (solo sus sucursales); **S-L** super-admin con acceso de soporte (cualquier alcance, solo lectura); **S-E** super-admin con acceso de soporte de lectura y escritura; **P** super-admin en el panel de plataforma; **U** cualquier usuario autenticado, incluido el super-admin salvo que la fila diga otra cosa (las rutas U que no son de una empresa fijan el contexto con rol `usuario` y sin empresa, RF-BD-004.CA4). Columna "Control": **Idem** = exige `Idempotency-Key` (RF-API-005); **Rev** = exige `If-Match` (RF-API-006). Las rutas de lista aceptan `limite`, `cursor` y `orden` (RF-API-004). Quién hace cada transición lo fija 00 §6 y su detalle 01 y 04; estas tablas lo aplican.

#### RF-API-008 · Recursos de sesión, empresa, equipo, plan y soporte

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** rutas para saber quién eres y en qué empresa estás, registrarte, configurar la empresa y sus sucursales, administrar el equipo, ver el plan, pedir el plan de pago, autorizar el soporte, leer avisos y la auditoría.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La API debe exponer las rutas de la tabla con los roles, controles, entradas y salidas indicados, y una prueba por ruta debe comprobar que cada rol no listado recibe 403 `SIN_PERMISO`.
  2. **CA2 (por evento).** Cuando un usuario autenticado llama a `POST /api/v1/registro`, la API debe crear en una transacción todo lo de RF-BD-029.CA2 y devolver 201 con la empresa, para que la web la active como organización en Better Auth.
  3. **CA3 (ubicuo).** `GET /api/v1/sesion` debe devolver `funciones`, `limites` y `uso` de C6 de la empresa activa, para que la web muestre u oculte funciones sin preguntar por el plan.
  4. **CA4 (por evento).** Cuando se acepta una invitación, la API debe resolverla con `app.buscar_invitacion(sha256(token))` (409 `INVITACION_NO_VIGENTE` si no devuelve fila), exigir que el correo de la sesión sea el invitado (si no, 403 `CORREO_NO_COINCIDE`), crear la membresía y sus sucursales y pasar la invitación a `aceptada` en una transacción.
  5. **CA5 (si no deseado).** Si se pide `POST /api/v1/solicitudes_plan_pago` y ya hay una solicitud no terminal, entonces la API debe responder 409 `SOLICITUD_ABIERTA` con la existente; y si el plan vigente ya es `pago` o la empresa está `suspendida` o `por_eliminar`, 409 `TRANSICION_NO_PERMITIDA` (01 RF-PLAT-070.CA4 y CA5).
  6. **CA6 (ubicuo).** Ninguna respuesta de estas rutas debe incluir `token_hash`, el token de una invitación, las `notas` internas de una solicitud de plan de pago ni `empresa.motivo_suspension_texto`.
- **Fuentes:** [ESP Recorrido] (registro); [ESP Planes] (solicitud de plan de pago con enlace de agenda externo); [ESP Roles]; [00 §6.5] a [00 §6.8]; [00 §9].
- **Relacionados:** 01 (dueño de las reglas de estas rutas).

| Método y ruta | Roles | Plan / límite | Entrada principal | Salida principal | Control |
|---|---|---|---|---|---|
| `GET /api/v1/salud` | Público | — | — | `{estado, version, esquema}` (`esquema` = revisión de Alembic) | — |
| `GET /api/v1/salud/lista` | Público | — | — | 200 si la base responde y la revisión de Alembic es la esperada; 503 si no (chequeo de salud de Render, 06 RF-OPS-005.CA2) | — |
| `GET /api/v1/salud/trabajador` | Público | — | — | 200 si el latido del trabajador tiene ≤ 10 min; 503 si no (06 RF-OPS-005.CA3) | — |
| `GET /api/v1/sesion` | U | — | — | `usuario {id, correo, nombre, es_super_admin, revision}` (`tiene_2fa` desde B10, C3); `empresa_activa {id, nombre_fantasia, estado, rol, sucursal_ids, plan_codigo, funciones, limites, uso}` o nulo (es lo único de la empresa que ve el Encargado; `limites` y `uso` traen `limite_sucursales`, `limite_usuarios` y `limite_productos`, sin USD, y `uso` es nulo para el Encargado, que no ve toda la empresa; `sucursal_ids` son las sucursales activas que ve ese rol); `empresa_sugerida_id` (la última empresa usada si sigue activa, si no la primera alfabética, solo si no hay `empresa_activa`); `empresa_no_disponible {empresa_id, motivo}` (`membresia_desactivada` o `sin_membresia`) cuando el `emp` del token ya no se puede abrir; `empresas [{empresa_id, nombre_fantasia, estado, rol}]`; `terminos_pendientes`; `terminos_version_vigente`; `requiere_reautenticacion` (D15 del plan B1). `acceso_soporte` desde B2 y `requiere_2fa` desde B10 (C3) | — |
| `POST /api/v1/sesion/empresa_activa` | U | — | — (sin cuerpo: la web activa la organización con `/organization/set-active` de Better Auth, pide un token con el `emp` nuevo y llama aquí; el `empresa_id` nunca sale del cliente, C7) | La misma salida de `GET /api/v1/sesion`; guarda `usuario.ultima_empresa_id`; 403 `SIN_EMPRESA_ACTIVA` o `MEMBRESIA_DESACTIVADA` si el `emp` no es una membresía activa de la persona; acepta empresas `suspendida` y `por_eliminar` | — |
| `POST /api/v1/usuarios/yo/aceptar_terminos` | U | — | `terminos_version` (igual a `terminos_version_vigente`; si no, 422 `VALIDACION` con `VALOR_NO_PERMITIDO`) | `usuario`; con la versión que ya tiene responde 200 sin escribir ni auditar | Idem |
| `PATCH /api/v1/usuarios/yo` | U | — | `nombre` (2 a 80 caracteres) | `usuario {…, revision}` con `ETag`; lo aplica `app.cambiar_nombre_usuario` (01 RF-PLAT-006.CA2) | Rev |
| `POST /api/v1/cambios_correo/confirmar` | Público (token) | — | `token` en el cuerpo (dirección nueva) | Cambio con `confirmado_nuevo_en` (01 RF-ADM-044) | Idem |
| `POST /api/v1/cambios_correo/objetar` | Público (token) | — | `token` en el cuerpo ("No fui yo" desde la dirección anterior) | Cambio `cancelado` con `causa_cancelacion = 'no_fui_yo'` | Idem |
| `POST /api/v1/cambios_correo/{id}/confirmar`, `POST /api/v1/cambios_correo/{id}/rechazar` | A (de una empresa del usuario, distinto del usuario) | — | — | Confirmación o rechazo del Administrador (01 RF-ADM-044); aplica con funciones de puerta | Idem |
| `GET /api/v1/usuarios/yo/datos` | U | — | — | JSON con perfil, membresías, sesiones activas y aceptaciones de términos (06 RF-SEG-029.CA1) | — |
| `POST /api/v1/usuarios/yo/eliminar` | U (no super-admin) | — | Reautenticación según 06 RF-SEG-012 (D15 del plan B1) | 202 `{usuario_id, eliminado_en}` sin `Location`; aplica 01 RF-PLAT-008 (409 `ULTIMO_ADMINISTRADOR` con `detalle.empresa_id` si es el único Administrador activo de alguna empresa; 403 `SIN_PERMISO` si es super-admin; 503 `SERVICIO_NO_DISPONIBLE` con `detalle.servicio = "correo"` y sin cambios si el aviso «Tu cuenta de Abasto fue eliminada» no sale). Orden: sesión, rol, reautenticación, `Idempotency-Key`, último Administrador, correo, borrado | Idem |
| `POST /api/v1/registro` | U (no super-admin) | Crea la empresa en la prueba de 30 días, con término en `plan_asignado.vence_en` (409 `YA_TIENE_EMPRESA` si ya tiene una membresía activa) | `nombre_fantasia` (2 a 80 caracteres); `razon_social`, `rut`, `rubro` y `sucursal_nombre` se rechazan con 422 `CAMPO_NO_PERMITIDO` (01 RF-PLAT-010.CA2 y CA6) y la sucursal se llama «Sucursal principal» | 201 `empresa` con `Location: /api/v1/empresa` | Idem |
| `GET /api/v1/empresa` | A, C, S-L | — | — | `empresa` (sin columnas de borrado ni `motivo_suspension_texto`; para C sin `contrato_encargo_*`). El Encargado no ve los datos de la empresa (01 RF-PLAT-011.CA5) | — |
| `PATCH /api/v1/empresa` | A, S-E | — | `razon_social`, `nombre_fantasia`, `rut`, `rubro`, `sistema_ventas`, `sistema_ventas_detalle` (`dolor_principal` lo llena 05, B7; decisión T11-8) | `empresa` (422 `RUT_INVALIDO` si el dígito no corresponde) | Rev |
| `GET /api/v1/empresa/eliminacion` | A (también `por_eliminar`) | — | — | Estado del borrado, plazos y `revision` | — |
| `POST /api/v1/empresa/exportar` | A (también `por_eliminar`) | — | Reautenticación; `tasa_exportaciones_por_hora` | ZIP con un CSV por tabla (06 RF-SEG-032). Versión 1, sin almacenamiento de objetos: se arma y se entrega en la misma petición, en lugar de `exportacion` + `documentos.exportar` (TODO(definitiva)) | — |
| `POST /api/v1/empresa/solicitar_eliminacion` | A | — | `confirmacion_nombre` (igual a `nombre_fantasia`) y 2FA reciente según 06 | `empresa` en `por_eliminar` con `eliminacion_programada_en` | Idem, Rev |
| `POST /api/v1/empresa/cancelar_eliminacion` | A | — | — | `empresa` en `activa` | Idem, Rev |
| `GET /api/v1/sucursales` | A, C, E, S-L | — | Filtro `activa`; el filtro `rol` llega con RF-PLAT-021 (B5) (decisión T11-2) | Lista de `sucursal` (el Encargado solo las suyas) con `uso_sucursales` y `limite_sucursales` (`null` para el Encargado; decisión T11-7) | — |
| `POST /api/v1/sucursales` | A, S-E | `limite_sucursales`; `bodega_central` exige `red_multisucursal` | `codigo`, `nombre`, `region_codigo`, `vende_al_publico`; `rol`, `prioridad_reparto`, `comuna`, `fecha_apertura` y `direccion` llegan con RF-PLAT-021 y los bloques 02 a 06 y hasta entonces responden 422 `CAMPO_NO_PERMITIDO` (decisión T11-2) | 201 `sucursal` | Idem |
| `GET /api/v1/sucursales/{id}` | A, C, E, S-L | — | — | `sucursal` | — |
| `PATCH /api/v1/sucursales/{id}` | A, S-E | Reactivar cuenta para `limite_sucursales` | Mismos campos y `activa` y `confirmar_cambio_codigo` (409 `CONFIRMACION_REQUERIDA` con `detalle.confirmacion = 'cambio_codigo'` si cambia `codigo` sin él; decisión T11-5) | `sucursal` | Rev |
| `POST /api/v1/sucursales/{id}/eliminar` | A, S-E | — | — | `{id, eliminada_en}`; 409 `SUCURSAL_CON_DATOS`, `SUCURSAL_UNICA`; 422 `ENCARGADO_SIN_SUCURSAL` (decisión T11-4) | Idem, Rev |
| `GET /api/v1/membresias` | A, S-L | — | Filtros `rol`, `estado` | Lista de `MembresiaSalida`: `{id, usuario {id, nombre, correo, ultimo_acceso_en}, rol, estado, sucursal_ids, desactivada_en, creado_en, revision}` | — |
| `PATCH /api/v1/membresias/{id}` | A | — | `rol`, `sucursal_ids` | Membresía | Rev |
| `POST /api/v1/membresias/{id}/desactivar` | A | — | — | Membresía | Idem, Rev |
| `POST /api/v1/membresias/{id}/activar` | A | `limite_usuarios` | — | Membresía | Idem, Rev |
| `GET /api/v1/invitaciones` | A | — | Filtros `estado` (el efectivo: una `pendiente` con `vence_en` cumplido se lista `vencida`) y `rol` | Lista de invitaciones, sin `token_hash` | — |
| `GET /api/v1/invitaciones/{id}` | A | — | — | Invitación (`InvitacionSalida`), con `ETag` | — |
| `POST /api/v1/invitaciones` | A | `limite_usuarios` | `correo`, `rol`, `sucursal_ids` | 201 invitación; encola `correo.enviar` | Idem |
| `POST /api/v1/invitaciones/{id}/revocar` | A | — | — | Invitación | Idem, Rev |
| `POST /api/v1/invitaciones/{id}/reenviar` | A | `limite_usuarios` si estaba vencida | — | 200 con la misma invitación y `vence_en` nuevo o, si estaba `vencida` en la base, 201 con la invitación nueva y su `Location`; el token nuevo solo viaja en el correo | Idem, Rev |
| `POST /api/v1/invitaciones/aceptar` | U | — | `token` | 201 `{membresia, empresa_id}` con `Location: /api/v1/sesion` | Idem |
| `POST /api/v1/invitaciones/consultar` | Público (token) | — | `token` en el cuerpo, nunca en la URL | `{correo, rol, empresa_nombre, invitada_por_nombre, vence_en}`; 409 `INVITACION_NO_VIGENTE` si el token no sirve | — |
| `GET /api/v1/plan` | A, S-L | — | — | `{plan_codigo, nombre, desde, funciones, limites, uso, precio_acordado_clp, forma_cobro}` con `prueba_vence_en` y `prueba_vencida`, y los dos planes para elegir ("1 sucursal" y "Multisucursal") si está en prueba (01 RF-PLAT-065; C y E reciben 403 `SIN_PERMISO`, RF-PLAT-065.CA6) | — |
| `GET /api/v1/solicitudes_plan_pago` | A | — | — | Lista con `notas_cliente` (sin `notas` internas) | — |
| `POST /api/v1/solicitudes_plan_pago` | A | Solo con plan `gratis` o `prueba` | `contacto_nombre`, `contacto_correo`, `contacto_telefono`, `sucursales_estimadas`, `notas_cliente` (hasta 1.000 caracteres), `plan_codigo` (`una_sucursal` o `pago`, 17-11-2026) | 201 `{solicitud, enlace_agenda}` (de `configuracion_plataforma`) | Idem |
| `POST /api/v1/solicitudes_plan_pago/{id}/retirar` | A | — | — | Solicitud `descartada` | Idem, Rev |
| `GET /api/v1/reunion_puesta_en_marcha` | A | — | — | `{habilitada, solicitud, reunion, pendiente_agendar, puede_cambiar, cambio_hasta_horas}`; `habilitada: false` sin contratación de Premium o Corporativo (01 RF-PLAT-074, 20-11-2026) | — |
| `GET /api/v1/reunion_puesta_en_marcha/horarios` | A | Contratación Premium o Corporativo abierta (si no, 403 `FUNCION_NO_HABILITADA`) | — | `{zona_horaria, duracion_minutos, cambio_hasta_horas, horarios: [{inicia_en, termina_en}]}`: solo instantes libres, nunca de quién son los ocupados | — |
| `POST /api/v1/reunion_puesta_en_marcha` | A | Idem | `inicia_en` (uno de los horarios), `persona_nombre`, `persona_correo` (por defecto el contacto de la solicitud) | 201 reunión `agendada`; la solicitud pasa a `llamada_agendada`; correo con `.ics` al cliente y al fundador. 409 `HORARIO_NO_DISPONIBLE` si otro lo tomó (también a la vez, `ex_reunion_sin_choque`) | Idem |
| `POST /api/v1/reunion_puesta_en_marcha/{id}/reprogramar` | A | Idem | `inicia_en` | Reunión con el horario nuevo y `secuencia` + 1. 409 `CAMBIO_FUERA_DE_PLAZO` con menos de `cambio_hasta_horas` | Idem, Rev |
| `POST /api/v1/reunion_puesta_en_marcha/{id}/cancelar` | A | Idem | `motivo` (opcional) | Reunión `cancelada`; la solicitud vuelve a `solicitada`; `.ics` con `METHOD:CANCEL`. 409 `CAMBIO_FUERA_DE_PLAZO` | Idem, Rev |
| `GET /api/v1/accesos_soporte` | A | — | Filtro `estado` | Lista | — |
| `POST /api/v1/accesos_soporte` | A | — | `alcance`, `duracion_horas`, `motivo` (autorización directa) | 201 acceso `autorizado` | Idem |
| `POST /api/v1/accesos_soporte/{id}/autorizar` | A | — | `alcance`, `duracion_horas` (máximo `soporte_duracion_max_dias_corridos` × 24) | Acceso `autorizado` | Idem, Rev |
| `POST /api/v1/accesos_soporte/{id}/rechazar` | A | — | — | Acceso `rechazado` | Idem, Rev |
| `POST /api/v1/accesos_soporte/{id}/revocar` | A | — | — | Acceso `revocado` | Idem, Rev |
| `GET /api/v1/notificaciones` | A, C, E; P (su bandeja) | — | Filtro `no_leidas` | Lista propia | — |
| `POST /api/v1/notificaciones/{id}/marcar_leida` | A, C, E, P (la suya) | — | — | Notificación | — |
| `POST /api/v1/notificaciones/marcar_todas_leidas` | A, C, E, P | — | — | `{marcadas}` | — |
| `GET /api/v1/preferencias_aviso` | U (incluido P) | — | — | `[{evento, por_correo, es_obligatorio, por_defecto}]` del usuario de la sesión, con los eventos que su rol puede recibir en alguna de sus empresas (01 RF-PLAT-111.CA2) | — |
| `PUT /api/v1/preferencias_aviso` | U (incluido P) | — | `[{evento, por_correo}]` | Igual. Rechaza con 422 `VALIDACION` un evento obligatorio de 01 §7.2 | — (RF-API-006.CA2) |
| `GET /api/v1/auditoria` | A, S-L | — | Filtros `entidad`, `entidad_id`, `accion`, `actor_usuario_id`, `instante_desde`, `instante_hasta` | Lista | — |

#### RF-API-009 · Recursos de maestros

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** rutas de lectura y edición de productos, proveedores, condiciones de compra, equivalencias, calendarios, días especiales, días de pedido, rutas de traslado y mapeo de documentos. Todas siguen el mismo patrón; las diferencias de plan y rol se anotan.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Para cada recurso de la tabla, la API debe exponer `GET` de lista, `GET` por id, `POST`, `PATCH` y `DELETE`, con lectura para A, C, E y S-L y escritura para A y S-E, salvo lo que la tabla anote.
  2. **CA2 (ubicuo).** `DELETE` debe hacer borrado lógico (`eliminado_en`) y responder 204; un recurso borrado no debe aparecer en las listas salvo con `incluir_eliminados=true` (solo A).
  3. **CA3 (si no deseado).** Si se borra un proveedor o un producto referenciado por una OC no terminal, entonces la API debe responder 409 `TRANSICION_NO_PERMITIDA` con `detalle.ordenes_compra`.
  4. **CA4 (por evento).** Cuando cambia un maestro que usa el motor (producto, proveedor, condiciones, equivalencias, calendario, días especiales, días de pedido, rutas, mapeo de documentos), la API debe dejar el cambio en auditoría; el recálculo ocurre en la siguiente corrida (cuándo se dispara: 03).
- **Fuentes:** [00 §5.2]; [00 §9] ("Configurar …: Administrador; Comprador: ver").
- **Relacionados:** 02 (reglas de cada maestro).

| Recurso (ruta base) | Filtros de la lista | Orden por defecto | Notas |
|---|---|---|---|
| `/api/v1/productos` | `q` (código y descripción), `familia`, `marca`, `estado_ciclo_vida`, `es_critico`, `proveedor_id` | `codigo` | `POST` comprueba `limite_productos`; `proveedor_principal_id` es de solo lectura |
| `/api/v1/proveedores` | `q` (código y nombre), `es_importado` | `nombre` | |
| `/api/v1/productos_proveedor` | `producto_id`, `proveedor_id`, `es_principal` | `producto_id` | |
| `/api/v1/producto_equivalencias` | `producto_id` (antiguo o nuevo) | `fecha_desde` | Sin `PATCH`: se borra y se crea otra |
| `/api/v1/calendarios` | `sucursal_id` | `sucursal_id` | Sin `DELETE` del de la empresa |
| `/api/v1/feriados` | `anio`, `region_codigo` | `fecha` | Solo lectura para la empresa; se edita en plataforma |
| `/api/v1/dias_especiales` | `sucursal_id`, `fecha_desde`, `fecha_hasta` | `fecha` | |
| `/api/v1/dias_pedido_proveedor` | `proveedor_id`, `sucursal_id` | `proveedor_id` | |
| `/api/v1/rutas_traslado` | `sucursal_origen_id`, `sucursal_destino_id` | `sucursal_origen_id` | Exige `red_multisucursal` |
| `/api/v1/mapeos_documento` | `efecto` | `tipo_documento_origen` | |
| `/api/v1/mapeos_columnas` | `tipo_archivo`, `activo` | `-ultimo_uso_en` | Solo `GET` y `POST /{id}/desactivar` (A, C, S-E); se crean al confirmar un mapeo |
| `/api/v1/sucursales_alias` | `sucursal_id`, `q` (texto) | `texto_origen` | Lectura A, C, S-L; `DELETE` A, S-E (02 RF-DAT-019.CA7 y RF-DAT-140); se crean al confirmar un mapeo (02 RF-DAT-045), sin `POST` propio |
| `/api/v1/clientes_relacionados` | — | `etiqueta` | Lectura A, C, S-L; `POST` y `DELETE` A, S-E. `POST` recibe `rut` (validado con 422 `RUT_INVALIDO`) y `etiqueta`; la API guarda solo `cliente_ref` y `rut_enmascarado` y nunca devuelve el RUT (02 RF-DAT-102) |

**Acciones sobre maestros y hechos:**

| Método y ruta | Roles | Plan / límite | Entrada principal | Salida principal | Control |
|---|---|---|---|---|---|
| `POST /api/v1/ventas/marcar_especial` | A, C, S-E | — | `sucursal_id`, `tipo_documento_origen`, `numero_documento`, `producto_id` | Filas marcadas; pide una corrida (02 RF-DAT-103.CA1 y CA3) | Idem |
| `POST /api/v1/ventas/quitar_especial` | A, C, S-E | — | Mismos campos | Filas desmarcadas; pide una corrida (02 RF-DAT-103.CA4) | Idem |
| `PATCH /api/v1/proveedores/{id}/canal` | A | — | `canal_pedido` (`correo`, `whatsapp`, `portal`), `whatsapp_pedidos`, `portal_url`; el canal elegido exige su dato (04 RF-COM-025.CA4) | Proveedor con su canal; auditado `proveedor.canal_cambiado` sin el número ni la dirección. Prototipo: `POST /api/v1/proveedores/{id}/canal` (TODO(definitiva): PATCH con If-Match) | Rev |
| `PUT /api/v1/comprometido_fuente` | A, S-E | — | `comprometido_fuente` (02 RF-DAT-110.CA1) | Versión nueva de `configuracion_motor` con solo esa clave cambiada, sin vista previa [PROPUESTA; 03 confirma la excepción a RF-MOT-141.CA4]; pide una corrida (02 RF-DAT-110.CA5) | Idem, Rev (versión vigente) |

#### RF-API-010 · Recursos de cargas y subida de archivos en dos pasos

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el archivo no pasa por la API: la web pide una URL firmada, sube el archivo directo al almacenamiento privado y luego registra la carga. Así un archivo de 24 meses de ventas no choca con el límite de tamaño de una solicitud web, y la API solo valida permisos, tamaño y formato. El procesamiento corre en segundo plano.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando la web pide `POST /api/v1/cargas/subidas`, la API debe validar el `tipo` contra el rol según 02 RF-DAT-140 (tabla de abajo; 403 `SIN_PERMISO` si no corresponde), la sucursal, el formato y que `tamano_bytes` ≤ `carga_tamano_max_mb`, generar el `carga_id` y devolver una URL firmada de subida para `empresas/<empresa_id>/cargas/<carga_id>/original.<formato>` con la vigencia de 06, sin crear todavía la fila de la carga.
  2. **CA2 (si no deseado).** Si el formato no está en la lista de 02 RF-DAT-032.CA1 (`csv`, `txt`, `xls`, `xlsx`, `xlsm`) o el tamaño supera el máximo, entonces la API debe responder 415 `FORMATO_NO_SOPORTADO` o 413 `ARCHIVO_DEMASIADO_GRANDE` sin entregar URL.
  3. **CA3 (por evento).** Cuando la web llama a `POST /api/v1/cargas` con el `carga_id`, la API debe comprobar que el objeto existe en la ruta exacta de esa empresa y que su tamaño real ≤ máximo, crear `carga_archivo` en `recibida`, confirmar la transacción, encolar `cargas.procesar` y responder 202 con la carga.
  4. **CA4 (si no deseado).** Si el objeto no existe, entonces la API debe responder 409 `ARCHIVO_NO_SUBIDO`; si su tamaño real supera el máximo, debe borrarlo y responder 413.
  5. **CA5 (opcional).** Donde quien sube sea Encargado, la API debe exigir `sucursal_id` de una de sus sucursales en los tipos `stock`, `comprometido` y `ventas` de una sola sucursal, y el trabajador debe tratar como error bloqueante toda fila de otra sucursal (código de 02), y en `recepciones` toda fila cuya sucursal de destino no sea suya.
  6. **CA6 (por evento).** Cuando se confirma un mapeo, la API debe guardar `mapeo_columnas` (si se pidió reusarlo), pasar la carga a `validando` y encolar `cargas.procesar`; cuando se libera una carga en cuarentena, debe registrar `liberada_por`, `liberada_en` y `motivo_liberacion`, encolar `cargas.procesar` con el paso `aceptar` y responder 202.
  7. **CA7 (ubicuo).** `GET /api/v1/cargas/{id}` debe devolver estado, conteos, `errores_por_codigo`, `motivo_cuarentena`, fechas y, si está `esperando_mapeo`, `mapeo_propuesto`; la web lo consulta y el aviso al terminar llega como notificación (01).
- **Fuentes:** [ESP Recorrido] (primera carga y uso diario; "validación con errores por fila; cálculo en segundo plano y aviso al terminar"); [00 §6.3]; [00 §8.3] (`carga_tamano_max_mb`).
- **Relacionados:** RF-BD-012; RF-BD-024; RF-API-019; 02; 05 (propuesta de mapeo).

**Tipos de archivo que puede subir cada rol (02 RF-DAT-140.CA1):**

| Tipo | A | C | E | S-E |
|---|---|---|---|---|
| `ventas`, `stock`, `comprometido` | Sí | Sí | Sus sucursales | Sí |
| `recepciones` | Sí | Sí | Sus sucursales de destino | Sí |
| `ordenes_compra`, `productos`, `producto_proveedor` | Sí | Sí | No | Sí |
| `proveedores` | Sí | No [PROPUESTA de 02] | No | Sí |

| Método y ruta | Roles | Plan / límite | Entrada principal | Salida principal | Control |
|---|---|---|---|---|---|
| `POST /api/v1/cargas/subidas` | A, C, E, S-E (según la tabla de tipos) | `carga_tamano_max_mb` | `tipo`, `nombre_archivo`, `tamano_bytes`, `formato`, `sucursal_id`, `envio_id` | 201 `{carga_id, subida {url, metodo: "PUT", encabezados, vence_en}}` | Idem |
| `POST /api/v1/cargas` | A, C, E, S-E | — | `carga_id`, `tipo`, `nombre_archivo`, `formato`, `sucursal_id`, `fecha_datos` | 202 `carga` (`recibida`) | Idem |
| `GET /api/v1/cargas` | A, C, E, S-L | — | Filtros `tipo`, `estado`, `sucursal_id`, `creado_desde`, `creado_hasta`; orden `-creado_en` | Lista | — |
| `GET /api/v1/cargas/{id}` | A, C, E, S-L | — | — | `carga` (CA7) | — |
| `GET /api/v1/cargas/{id}/errores` | A, C, E, S-L | — | Filtros `es_bloqueante`, `codigo`; orden `fila` | Lista de `{fila, columna, valor, codigo, es_bloqueante, mensaje}` (después de la purga, `valor` vacío; quedan `errores_por_codigo` en la carga) | — |
| `GET /api/v1/cargas/{id}/mapeo` | A, C, E (quien subió), S-L | — | — | `{encabezados, campos_canonicos, propuesta, origen_propuesta}` | — |
| `POST /api/v1/cargas/{id}/proponer_mapeo_abastin` | A, C, E (quien subió). Nunca el soporte: llama al modelo (RF-API-002.CA3) | `ia_tope_mensual_usd` | — | `{propuesta, origen_propuesta: "abastin"}` | Idem |
| `POST /api/v1/cargas/{id}/confirmar_mapeo` | A, C, quien subió, S-E | — | `correspondencia`, `guardar_para_reusar` | 202 `carga` (`validando`) | Idem, Rev |
| `POST /api/v1/cargas/{id}/liberar` | A, C | — | `motivo` | 202 `carga` | Idem, Rev |
| `POST /api/v1/cargas/{id}/descartar` | Según 00 §6.3: quien subió, A y C, desde `esperando_mapeo` o `en_cuarentena` | — | — | `carga` (`descartada`) | Idem, Rev |
| `GET /api/v1/cargas/{id}/archivo` | A, C, E (quien subió), S-L | — | — | `{url, vence_en}` (410 si purgado) | — |
| `GET /api/v1/cargas/{id}/reporte_errores` | A, C, E, S-L | — | — | `{url, vence_en}` (410 si purgado) | — |
| `GET /api/v1/plantillas_carga/{tipo}` | A, C, E, S-L | — | `formato` (`xlsx` o `csv`) | Archivo de plantilla (contenido: 02) | — |

#### RF-API-011 · Recursos del motor, sugerencias y ajustes

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** rutas para ver y cambiar la configuración del motor y las políticas, pedir un recálculo o una vista previa, y leer las sugerencias del último cálculo bueno con su explicación, sus filtros y sus ajustes manuales.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** `GET /api/v1/sugerencias` y `GET /api/v1/sugerencias/resumen` deben leer solo `empresa.corrida_vigente_id` y devolver `estado_calculo = {corrida_vigente {id, fecha_datos, terminada_en}, corrida_en_curso {id, estado, en_cola_en}, ultima_fallida {id, terminada_en, error_codigo}}`, con nulo donde no haya.
  2. **CA2 (si no deseado).** Si la empresa todavía no tiene corrida vigente, entonces la API debe responder 200 con `datos` vacío y `estado_calculo.corrida_vigente` nulo, no un error.
  3. **CA3 (ubicuo).** Cada elemento de `GET /api/v1/sugerencias` debe traer `resultado_motor_id`; `producto {id, codigo, descripcion, unidad_base}`; `sucursal {id, nombre}`; `proveedor {id, nombre}`; de C2: `sugerido`, `sugerido_unidades_compra`, `unidad_compra`, `costo_unitario_clp`, `monto_sugerido_clp`, `posicion_inventario`, `stock_fisico`, `transito`, `transito_a_tiempo`, `comprometido`, `punto_pedido`, `nivel_objetivo`, `stock_seguridad`, `dd`, `plazo_dias_habiles`, `fuente_plazo`, `n_recepciones_plazo`, `revision_dias_habiles`, `clase_frecuencia`, `clase_valor`, `patron_demanda`, `es_critico`, `semaforo`, `semaforo_motivos`, `es_referencial`, `modo`, `variante`, `origen_politica`, `csl_objetivo`, `quiebres_esperados_anio`, `es_riesgo_quiebre`, `exceso`, `motivos`, `banderas`; además `ajustes_vigentes [{id, aporte, cantidad_resultante, motivo_codigo}]`, `cantidad_a_comprar` (Q de 04 RF-SUG-011.CA2: `sugerido` sin ajustes, o máx(0, `cantidad_resultante` del último ajuste vigente del par en orden de creación)) y `valor_compra_clp` = Q × v, con v = `costo_unitario_clp` de C2 (04 §3.0).
  4. **CA4 (ubicuo).** Las rutas de sugerencias deben devolver `es_ya_en_borrador` (el valor que usó el motor), `es_ya_en_borrador_ahora` (calculado al leer con `v_producto_ya_en_borrador`) y las marcas de 04 RF-SUG-008 calculadas al leer (`ya_en_oc {orden_compra_id, numero}`, `pedido_despues_del_calculo`, `recibido_despues_del_calculo`); `GET /api/v1/sugerencias/resumen` debe calcular `monto_total_clp` como Σ `valor_compra_clp` de los pares con Q > 0 sin las marcas de RF-SUG-008.CA1 y CA2, `monto_ya_en_oc_clp` como Σ `valor_compra_clp` de los marcados, y los conteos con los mismos filtros que la lista, de modo que cuadre al peso con la lista y con la exportación (04 RF-SUG-002 y RNF-SUG-001).
  5. **CA5 (ubicuo).** `GET /api/v1/sugerencias/{resultado_motor_id}` debe devolver la fila completa de C2 y `explicacion` = los `pasos` de C3 tal como se guardaron, sin recalcular ni reescribir números.
  6. **CA6 (por evento).** Cuando se pide una corrida `manual` o cambia la configuración o una política, la API debe crear la corrida `en_cola` y, en la misma transacción, pasar a `cancelada` toda corrida `diaria` o `manual` de la empresa que siga `en_cola` (00 §6.4); el cambio de configuración o de política crea una corrida `manual` con `disparo = 'configuracion'` (03 RF-MOT-002.CA2 y RF-MOT-076.CA4). `POST /api/v1/configuracion_motor` debe exigir `vista_previa_corrida_id` de una corrida `vista_previa` `exitosa` con los mismos parámetros, salvo en una reversión (`revierte_a`) y en `PUT /api/v1/comprometido_fuente`, y responder 409 `VISTA_PREVIA_REQUERIDA` si falta o no calza (03 RF-MOT-141.CA4).
  7. **CA7 (ubicuo).** Los resultados de una `vista_previa` deben leerse solo en `GET /api/v1/corridas/{id}/resultados` y `GET /api/v1/corridas/{id}/comparacion`, nunca en las rutas de sugerencias.
- **Fuentes:** [ESP Recorrido] (resumen, lista filtrable, explicación, modelo usado por producto, ajuste manual con motivo); [00 §10.2 C2 y C3]; [00 §6.4].
- **Relacionados:** RF-BD-022; 03; 04.

| Método y ruta | Roles | Plan / límite | Entrada principal | Salida principal | Control |
|---|---|---|---|---|---|
| `GET /api/v1/configuracion_motor` | A, C, S-L | — | — | `{version, vigente_desde, parametros, motivo}`; `ETag` = `version` | — |
| `GET /api/v1/configuracion_motor/versiones` | A, C, S-L | — | — | Lista de versiones (sin `parametros`) | — |
| `GET /api/v1/configuracion_motor/versiones/{version}` | A, C, S-L | — | — | Versión completa | — |
| `POST /api/v1/configuracion_motor` | A, S-E | — | `parametros` (solo las claves que cambian), `motivo`, `vista_previa_corrida_id` (obligatorio salvo con `revierte_a`), `revierte_a` | 201 versión nueva; corrida `manual` encolada (CA6) | Idem, Rev |
| `GET /api/v1/politicas_asignadas` | A, C, S-L | — | Filtros `alcance`, `proveedor_id`, `producto_id`, `sucursal_id`, `segmento_codigo`, `modo`, `incluir_historia` | Lista | — |
| `POST /api/v1/politicas_asignadas` | A, S-E | — | Campos de `politica_asignada` | 201; corrida encolada | Idem |
| `PATCH /api/v1/politicas_asignadas/{id}` | A, S-E | — | Campos que cambian | 200 con la fila nueva (la anterior queda cerrada) | Rev |
| `DELETE /api/v1/politicas_asignadas/{id}` | A, S-E | — | — | 204 (cierra la fila) | Rev |
| `GET /api/v1/productos/{id}/no-reponer` | A, C, E, S-L | — | — | Lista de marcas «No reponer» vigentes | — |
| `POST /api/v1/productos/{id}/no-reponer` | A, C, S-E | — | `sucursal_id`, `motivo_codigo`, `motivo_texto`, `vigente_desde` | 201 con la marca (con `aviso` si en alguna sucursal manda otra regla del producto); reutiliza una `no_comprar` de antes; 409 si en ese alcance hay una regla de otro modo | — |
| `POST /api/v1/no-reponer/{politica_id}/deshacer` | A, C, S-E | — | — | 204 | — |
| `GET /api/v1/compras-calzadas` | A, C, E, S-L | — | Filtro `estado` | Lista | — |
| `POST /api/v1/compras-calzadas` | A, C, S-E | — | `producto_id`, `sucursal_id`, `cantidad`, `referencia_cliente`, `necesita_para`, `nota` | 201 con la calzada y su `aviso` | Idem |
| `POST /api/v1/compras-calzadas/{id}/agregar-a-orden`, `/entregada`, `/anular` | A, C, S-E | — | `fecha_entrega` (opcional, en `entregada`) | 200 con la calzada | Rev |
| `GET /api/v1/solicitudes-sucursal` | A, C, E, S-L | — | Filtro `estado` | Lista (el Encargado, sus sucursales) | — |
| `POST /api/v1/solicitudes-sucursal` | A, C, E, S-E | — | `sucursal_id`, `producto_id` o `texto_producto`, `cantidad`, `motivo` | 201; aviso `solicitud.creada` | Idem |
| `POST /api/v1/solicitudes-sucursal/{id}/resolver` | A, C, S-E | — | `decision`, `cantidad`, `respuesta` | 200; aviso `solicitud.resuelta` | Rev |
| `POST /api/v1/modelos/vista_previa` | A, S-E | ≤ 300 productos | `alcance` (`producto`, `proveedor`, `segmento`), `producto_ids` / `proveedor_id` / `segmento` | Por modelo: unidades, monto, cobertura mediana y si es el actual o el del motor; detalle por sucursal si es un producto. No guarda nada (confianza T4, 25-11-2026) | — |
| `POST /api/v1/modelos/elegir` | A, S-E | — | Lo mismo + `modo` (`null` vuelve al del motor y borra el mínimo fijo de ese modelo), `motivo`, `confirmar_cobertura`, `minimo_fijo` (opcional, solo con `minimo_fijo` y alcance `producto`) | 200 `{cambiadas, mensaje}`; regla `politica_asignada` con `origen = 'usuario'` que solo cambia el modo (confianza T4). Sin `minimo_fijo`, guarda el de la vista previa: si lo calculó Abasto, queda bajo los topes de seguridad y con `revisar_en` | Idem |
| `GET /api/v1/simulacion` | A, C, E, S-L | ≤ 300 productos A y B | `meses` (por ahora solo 3) | Prueba con el pasado: días sin stock, plata inmovilizada promedio y pedidos, lo real contra lo simulado con las ventas reales; productos con más diferencia y los que no se pudieron simular; `suficiente = false` con el texto si falta historia. No guarda nada; caché en memoria por corrida vigente (confianza T5, 26-11-2026) | — |
| `GET /api/v1/ahorro` | A, C, E, S-L | — | `en_cache` (verdadero: no corre la prueba con el pasado; si no está calculada, `disponible = false`) | Lo que habrías ahorrado, en cuatro partes por separado: horas al mes en revisar y pedir (`ahorro_minutos_por_producto` / `ahorro_minutos_por_pedido`), días sin stock evitados y plata parada de menos (de la prueba con el pasado) y el ahorro anual pidiendo cada cuánto conviene (de la frecuencia óptima). Cada parte con su fórmula, su origen y el dato que falta; nunca negativo (`sin_ganancia` si Abasto lo habría hecho peor). No guarda nada (confianza T6, 26-11-2026) | — |
| `GET /api/v1/clasificaciones` | A, C, E, S-L | — | Filtros `mes`, `producto_id`, `sucursal_id`, `clase_frecuencia`, `clase_valor`, `patron_demanda` | Lista | — |
| `GET /api/v1/plazos_medidos` | A, C, S-L | — | Filtros `proveedor_id`, `sucursal_id` (de la corrida vigente) | Lista | — |
| `GET /api/v1/corridas` | A, C, E, S-L | — | Filtros `tipo`, `estado`, `fecha_datos_desde`, `fecha_datos_hasta`; orden `-creado_en` | Lista | — |
| `GET /api/v1/corridas/{id}` | A, C, E, S-L | — | — | Corrida (con `error_codigo`, sin `error` técnico salvo para S-L) | — |
| `POST /api/v1/corridas` | `manual`: A, C; `vista_previa`: A, S-E | — | `tipo`, `parametros_vista_previa` | 202 corrida `en_cola` | Idem |
| `GET /api/v1/corridas/{id}/resultados` | A, C, E, S-L | — | Mismos filtros que sugerencias | Lista (410 si purgada) | — |
| `GET /api/v1/corridas/{id}/comparacion` | A, C, S-L | — | `contra` (por defecto la vigente) | Comparación de totales y filas que cambian (contenido: 03) | — |
| `GET /api/v1/sugerencias` | A, C, E, S-L | — | Filtros `proveedor_id`, `sucursal_id`, `clase_frecuencia`, `clase_valor`, `patron_demanda`, `es_critico`, `semaforo`, `modo`, `bandera`, `solo_comprar`, `solo_riesgo_quiebre`, `solo_exceso`, `incluir_ya_en_oc`, `q`; orden por defecto `-valor_compra_clp` | `{estado_calculo, datos, pagina}` (CA1, CA3) | — |
| `GET /api/v1/sugerencias/resumen` | A, C, E, S-L | — | Mismos filtros | `{estado_calculo, monto_total_clp, monto_ajustes_clp, monto_ya_en_oc_clp, productos_a_comprar, proveedores, productos_riesgo_quiebre, productos_en_cero, margen_en_riesgo_clp, productos_exceso, monto_exceso_clp, stock_sin_movimiento_clp, sin_costo, sin_precio, por_proveedor [{proveedor_id, nombre, monto_clp, lineas, monto_minimo_clp}], semaforo {verde, amarillo, rojo}}` con las fórmulas de 04 RF-SUG-002 (CA4) | — |
| `GET /api/v1/sugerencias/{resultado_motor_id}` | A, C, E, S-L | — | — | C2 completo, `explicacion`, `ajustes_vigentes` (también para el Encargado, que no tiene `/ajustes_manuales`), `cantidad_a_comprar`, `valor_compra_clp`, `es_ya_en_borrador_ahora` | — |
| `GET /api/v1/traslados_sugeridos` | A, C, E, S-L | `red_multisucursal` | Filtros `sucursal_origen_id`, `sucursal_destino_id`, `producto_id`, `tipo` | Lista de `resultado_traslado` de la corrida vigente | — |
| `GET /api/v1/ajustes_manuales` | A, C, S-L | — | Filtros `estado`, `producto_id`, `sucursal_id` | Lista (el Encargado recibe 403 `SIN_PERMISO`, 04 RF-SUG-015.CA4) | — |
| `POST /api/v1/ajustes_manuales` | A, C | — | `producto_id`, `sucursal_id`, `modo`, `valor`, `motivo_codigo`, `motivo_texto`, `vence_en`, `accion` (`reemplazar` por defecto, o `sumar`) | 201. Con `reemplazar`, archiva en la misma transacción los ajustes individuales vigentes del par (`regla_recurrente_id` nulo); con `sumar`, no archiva nada (04 RF-SUG-010.CA6) | Idem |
| `POST /api/v1/ajustes_manuales/{id}/archivar` | A, C | — | — | Ajuste `archivado` | Idem, Rev |
| `GET /api/v1/reglas_recurrentes` | A, C, S-L | — | Filtros `activa`, `producto_id` | Lista (el Encargado recibe 403 `SIN_PERMISO`) | — |
| `POST /api/v1/reglas_recurrentes` | A, C | — | Campos de `regla_recurrente` (`fecha_fin` obligatoria, ≥ hoy) | 201 | Idem |
| `PATCH /api/v1/reglas_recurrentes/{id}` | A, C | — | Campos que cambian | Regla (rige desde su próxima ejecución, 04 RF-SUG-013.CA7) | Rev |
| `POST /api/v1/reglas_recurrentes/{id}/pausar` | A, C | — | — | Regla con `activa` falso; archiva sus ajustes vigentes (04 RF-SUG-013.CA5) | Idem, Rev |
| `POST /api/v1/reglas_recurrentes/{id}/reactivar` | A, C | — | — | Regla con `activa` verdadero y `proxima_ejecucion` = `fecha_datos` de la siguiente corrida exitosa | Idem, Rev |
| `DELETE /api/v1/reglas_recurrentes/{id}` | A, C | — | — | 204; deja `activa` falso y `eliminado_en`, archiva sus ajustes vigentes y la conserva en el historial (04 RF-SUG-013.CA6) | Rev |

#### RF-API-012 · Recursos de órdenes de compra y recepciones

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** rutas para armar OC a mano o desde las sugerencias (una por proveedor × sucursal de destino), editarlas, pedir y dar la aprobación, enviarlas por correo o marcarlas enviadas tras descargar el PDF o el Excel, registrar la confirmación del proveedor, recibir total o parcialmente, cerrar con faltante y anular. Cada acción aplica una transición de 00 §6.1.
- **Criterios de aceptación:**
  1. **CA1 (si no deseado).** Si una acción pide una transición que 00 §6.1 no permite desde el estado actual, entonces la API debe responder 409 `TRANSICION_NO_PERMITIDA`; si el rol no puede hacerla, 403 `SIN_PERMISO`.
  2. **CA2 (por evento).** Cuando se cambia una línea, el proveedor o el destino de una OC `aprobada`, la API debe devolverla a `borrador` en la misma transacción, y la respuesta debe mostrarla en `borrador`.
  3. **CA3 (por evento).** Cuando se pide `desde_sugerencias`, la API debe crear una OC `borrador` por cada par proveedor × sucursal de destino de las filas elegidas de la corrida vigente, con líneas de `sugerido_unidades_compra`, `factor`, `costo_unitario_clp` = `producto_proveedor.costo_compra_clp` / `factor` (o `producto.costo_unitario_clp` si no hay condiciones), `cantidad_sugerida` y `resultado_motor_id`, y devolver en `omitidos` cada fila no usada con su motivo (`SIN_PROVEEDOR`, `YA_EN_BORRADOR`, `SUGERIDO_CERO`, `CORRIDA_NO_VIGENTE`). Una prueba debe comprobar que, con `costo_compra_clp` = 12.000 y `factor` = 12, la línea guarda `costo_unitario_clp` = 1.000 y que 2 cajas dan `monto_linea_clp` = 24.000.
  4. **CA4 (por evento).** Cuando se pide `enviar_correo` o `reenviar_correo`, la API debe fijar `correo_estado = 'pendiente'` y `correo_para`, encolar `correo.enviar` y responder 202; en `enviar_correo` la OC sigue `aprobada` y el paso a `enviada` lo hace el trabajo (RF-API-021); en `reenviar_correo` (04 RF-COM-011.CA7) la OC sigue `enviada` y no cambian su estado ni su `fecha_envio`.
  5. **CA5 (por evento).** Cuando se registra o se corrige una recepción, la API debe, en una transacción, guardar `recepcion` y sus líneas (el trigger recalcula lo recibido) y pasar la OC a `recepcion_parcial`, o a `cerrada` si todas las líneas quedaron con lo recibido ≥ (1 − `oc_tolerancia_cierre_fraccion`) × lo pedido, con la tolerancia del proveedor si la tiene (04 RF-COM-015).
  6. **CA6 (si no deseado).** Si una línea de recepción supera su saldo y el cuerpo no trae `confirmar_sobrerrecepcion: true`, entonces la API debe responder 409 `CONFIRMACION_REQUERIDA` con `detalle.confirmacion = 'sobrerrecepcion'`, `detalle.saldo` y `detalle.cantidad`, sin registrar nada; con la confirmación, debe registrarla completa y la línea queda con saldo 0 (04 RF-COM-014.CA4).
  7. **CA7 (ubicuo).** `GET /api/v1/ordenes_compra/{id}` debe devolver la OC con sus líneas, sus recepciones, `monto_total_clp` y `monto_total_con_iva_clp` calculado al leer con `iva_tasa` vigente (00 §3.3), sin guardarlo.
- **Fuentes:** [ESP Recorrido] (OC agrupadas por proveedor; aprobación del Administrador; PDF, Excel o correo; recepción total o parcial); [00 §6.1]; [EXP §7.1].
- **Relacionados:** RF-COM-020; RF-BD-014; 04.

| Método y ruta | Roles | Plan / límite | Entrada principal | Salida principal | Control |
|---|---|---|---|---|---|
| `GET /api/v1/ordenes_compra` | A, C, E (su destino), S-L | — | Filtros `estado`, `proveedor_id`, `sucursal_destino_id`, `es_atrasada`, `origen`, `creado_desde`, `creado_hasta`; orden `-creado_en` | Lista sin líneas | — |
| `GET /api/v1/ordenes_compra/{id}` | A, C, E, S-L | — | — | OC con líneas y recepciones (CA7) | — |
| `POST /api/v1/ordenes_compra` | A, C | — | `proveedor_id`, `sucursal_destino_id`, `notas`, `lineas [{producto_id, cantidad_unidades_compra, costo_unitario_clp, motivo_cambio, motivo_cambio_texto}]` | 201 OC `borrador` | Idem |
| `POST /api/v1/ordenes_compra/desde_sugerencias` | A, C | — | `resultado_motor_ids` o los filtros de sugerencias | 201 `{ordenes_compra, omitidos}` (CA3) | Idem |
| `PATCH /api/v1/ordenes_compra/{id}` | A, C | — | `notas`, `sucursal_destino_id`, `proveedor_id` | OC | Rev |
| `POST /api/v1/ordenes_compra/{id}/lineas` | A, C | — | Línea (`es_relleno` y `cantidad_sugerida` = Δ si viene del relleno) | OC | Idem, Rev |
| `PATCH /api/v1/ordenes_compra/{id}/lineas/{linea_id}` | A, C | — | `cantidad_unidades_compra`, `costo_unitario_clp`, `motivo_cambio`, `motivo_cambio_texto` | OC | Rev (de la OC) |
| `DELETE /api/v1/ordenes_compra/{id}/lineas/{linea_id}` | A, C | — | — | OC | Rev (de la OC) |
| `POST /api/v1/ordenes_compra/{id}/lineas/{linea_id}/confirmar_referencial` | A, C | — | — | Línea con `referencial_confirmada_por` (04 RF-SUG-006.CA5) | Idem, Rev (de la OC) |
| `POST /api/v1/ordenes_compra/{id}/lineas/{linea_id}/marcar_excepcion` | A, C | — | `excepcion_texto` (no vacío) | Línea con `tiene_excepcion_proveedor` y la bandera `EXCEPCION_PROVEEDOR` (04 RF-COM-003.CA4) | Idem, Rev (de la OC) |
| `POST /api/v1/ordenes_compra/{id}/relleno` | A, C | — | — | Decisión de 03 RF-MOT-105 para la OC en `borrador`: `{decision (rellenar, esperar, elegir), candidatos [{producto_id, delta, costo_clp}], texto}`, calculada al momento con la corrida vigente, sin cambiar la OC (04 RF-COM-004.CA2) | — |
| `POST /api/v1/ordenes_compra/{id}/pedir_aprobacion` | A, C | — | — | OC `por_aprobar` | Idem, Rev |
| `POST /api/v1/ordenes_compra/{id}/aprobar` | A | — | — | OC `aprobada` | Idem, Rev |
| `POST /api/v1/ordenes_compra/{id}/rechazar` | A | — | `motivo` | OC `borrador` | Idem, Rev |
| `POST /api/v1/ordenes_compra/{id}/retirar` | C (quien la creó) | — | — | OC `borrador` | Idem, Rev |
| `POST /api/v1/ordenes_compra/{id}/enviar_correo` | A, C | — | Solo `cc_usuario_ids` (usuarios activos de la empresa, hasta `oc_correo_copias_max`); se rechazan `para`, `mensaje` y todo destinatario escrito a mano (422 `VALIDACION`); el único destinatario es `proveedor.correo_pedidos` (04 RF-COM-011.CA1) | 202 OC con `correo_estado = 'pendiente'` | Idem, Rev |
| `POST /api/v1/ordenes_compra/{id}/reenviar_correo` | A, C | — | Solo `cc_usuario_ids` | 202 OC `enviada` con `correo_estado = 'pendiente'` (CA4) | Idem, Rev |
| `POST /api/v1/ordenes_compra/{id}/portal_cargado` | A, C | — | — | OC `enviada` con `medio_envio = 'portal'` (04 RF-COM-025.CA3); 409 si la OC no está `aprobada` o el proveedor no tiene canal `portal`. Prototipo: `/api/v1/ordenes/{id}/portal_cargado` | Idem, Rev |
| `GET /api/v1/ordenes_compra/{id}/csv` | A, C, E | — | — | `código;descripción;unidad;cantidad` para cargar en el portal del proveedor. Prototipo: `/api/v1/ordenes/{id}/csv` | — |
| `POST /api/v1/proveedor/pedido/consultar` | Público (token) | — | `token` en el cuerpo (enlace firmado del proveedor, 04 RF-COM-026) | `{numero, empresa, sucursal, fecha_envio, fecha_esperada, fecha_entrega, estado_proveedor, puede_confirmar, puede_despachar, lineas [{codigo, descripcion, unidad, cantidad}]}`: solo lo que trae la OC; 404 `NO_ENCONTRADO` si la firma no calza, venció, no es el vigente o es de otra empresa | — |
| `POST /api/v1/proveedor/pedido/confirmar` | Público (token) | — | `token`, `fecha_entrega` (desde hoy y dentro de un año) | `{mensaje, pedido}`; 409 `TRANSICION_NO_PERMITIDA` la segunda vez | — |
| `POST /api/v1/proveedor/pedido/despachar` | Público (token) | — | `token` | `{mensaje, pedido}`; 409 antes de confirmar o la segunda vez | — |
| `POST /api/v1/ordenes_compra/{id}/marcar_enviada` | A, C | — | `medio_envio` (`pdf`, `excel` o `externo`), `fecha_envio` (ni futura ni anterior a la aprobación) | OC `enviada` | Idem, Rev |
| `PATCH /api/v1/ordenes_compra/{id}/fecha_envio` | A, C | — | `fecha_envio` | OC `enviada` con fechas esperadas recalculadas; 409 `TRANSICION_NO_PERMITIDA` si ya tiene recepciones (04 RF-COM-012.CA4 y CA5) | Rev |
| `POST /api/v1/ordenes_compra/{id}/registrar_confirmacion` | A, C | — | `fecha_confirmada`, `lineas [{linea_id, cantidad_confirmada}]` | OC | Idem, Rev |
| `POST /api/v1/ordenes_compra/{id}/lineas/{linea_id}/cancelar_saldo` | A, C | — | `cantidad`, `motivo` | OC | Idem, Rev |
| `POST /api/v1/ordenes_compra/{id}/cerrar_con_faltante` | A, C | — | `motivo` | OC `cerrada_con_faltante` | Idem, Rev |
| `POST /api/v1/ordenes_compra/{id}/anular` | A; C (si la creó y no está enviada) | — | `motivo` | OC `anulada` | Idem, Rev |
| `GET /api/v1/ordenes_compra/{id}/documento` | A, C, E, S-L | — | `formato` (`pdf` o `xlsx`) | Archivo generado al momento (RF-API-017) | — |
| `GET /api/v1/ordenes_compra/{id}/documento_enviado` | A, C, E, S-L | — | — | `{url, vence_en}` de la copia guardada | — |
| `POST /api/v1/recepciones` | A, C, E (su destino) | — | `orden_compra_id`, `fecha_recepcion`, `numero_documento`, `lineas [{orden_compra_linea_id, cantidad}]`, `confirmar_sobrerrecepcion`; opcionales `origen` = `inferida_confirmada` y `propuesta_id` (recepción inferida editada antes de confirmar: la propuesta queda `rechazada` con `editada_en_formulario`, 04 §6.2) | 201 recepción y OC actualizada (CA6) | Idem, Rev (de la OC) |
| `PATCH /api/v1/recepciones/{id}` | A | — | `fecha_recepcion`, `lineas [{orden_compra_linea_id, cantidad}]`, `motivo` (no vacío) | Recepción corregida y OC actualizada; solo con la OC en `recepcion_parcial` y al menos una línea > 0 (si no, 409 `TRANSICION_NO_PERMITIDA`, 04 RF-COM-016) | Idem, Rev (de la OC) |
| `GET /api/v1/recepciones` | A, C, E, S-L | — | Filtros `orden_compra_id`, `sucursal_id`, `fecha_recepcion_desde`, `fecha_recepcion_hasta` | Lista | — |
| `GET /api/v1/recepciones/{id}` | A, C, E, S-L | — | — | Recepción con líneas | — |

#### RF-API-013 · Recursos de traslados

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** rutas del documento de traslado entre sucursales, creado a mano o desde los traslados y repartos que sugiere el motor. Decisión del fundador del 18-11-2026: el Administrador aprueba; el Encargado del origen prepara y despacha con el documento de traslado en PDF; el del destino recibe total o parcial.
- **Criterios de aceptación:**
  1. **CA1 (opcional).** Donde la empresa no tenga `red_multisucursal`, la API debe responder 403 `FUNCION_NO_HABILITADA` en todas las rutas de esta tabla.
  2. **CA2 (por evento).** Cuando se pide `desde_sugeridos`, la API debe crear un traslado `borrador` por cada par origen × destino de las filas elegidas de la corrida vigente, con `cantidad_enviada` y `cantidad_sugerida` = la cantidad de `resultado_traslado`, y `resultado_traslado_id` (04 RF-TRA-002.CA1).
  3. **CA3 (por evento).** Cuando se marca `recibir` con alguna cantidad recibida distinta de la enviada, la API debe fijar `tiene_diferencia = true` y crear los avisos de `traslado.con_diferencia` en la misma transacción.
  4. **CA4 (si no deseado).** Si un Encargado marca `preparar` o `enviar` en un traslado cuyo origen no es suyo, o `recibir` en uno cuyo destino no es suyo, entonces la API debe responder 403 `SUCURSAL_NO_PERMITIDA`.
  5. **CA5 (si no deseado).** Si se pide anular un traslado `enviado`, entonces la API debe responder 409 `TRANSICION_NO_PERMITIDA` (00 §6.2: se recibe con cantidad 0 y diferencia).
  6. **CA6 (si no deseado).** Si se pide `preparar` o `enviar` un traslado que no está `aprobado` (o `en_preparacion`, para `enviar`), entonces la API debe responder 409 `TRANSICION_NO_PERMITIDA`: nada se traslada sin aprobación.
- **Fuentes:** [ESP Recorrido] (reparto de la bodega central y traslados, con documento propio: borrador, enviado, recibido); [00 §6.2].
- **Relacionados:** 04.

| Método y ruta | Roles | Plan / límite | Entrada principal | Salida principal | Control |
|---|---|---|---|---|---|
| `GET /api/v1/traslados` | A, C, E (origen o destino suyo), S-L | `red_multisucursal` | Filtros `estado`, `sucursal_origen_id`, `sucursal_destino_id`, `tipo`, `es_atrasado` | Lista | — |
| `GET /api/v1/traslados/{id}` | A, C, E, S-L | `red_multisucursal` | — | Traslado con líneas | — |
| `POST /api/v1/traslados` | A, C | `red_multisucursal` | `sucursal_origen_id`, `sucursal_destino_id`, `tipo`, `notas`, `lineas [{producto_id, cantidad_enviada, motivo_cambio, motivo_cambio_texto}]` | 201 `borrador` | Idem |
| `POST /api/v1/traslados/desde_sugeridos` | A, C | `red_multisucursal` | `resultado_traslado_ids` | 201 `{traslados, omitidos}` | Idem |
| `PATCH /api/v1/traslados/{id}` | A, C | `red_multisucursal` | `notas`, `lineas` (solo en `borrador`) | Traslado | Rev |
| `POST /api/v1/traslados/{id}/aprobar` | A | `red_multisucursal` | — | `aprobado` | Rev |
| `POST /api/v1/traslados/{id}/preparar` | A, E (origen) | `red_multisucursal` | — | `en_preparacion` | Rev |
| `POST /api/v1/traslados/{id}/enviar` | A, E (origen) | `red_multisucursal` | `fecha_envio`, `lineas [{traslado_linea_id, cantidad_enviada}]` | `enviado` | Idem, Rev |
| `POST /api/v1/traslados/{id}/recibir` | A, E (destino) | `red_multisucursal` | `fecha_recepcion`, `lineas [{traslado_linea_id, cantidad_recibida}]`, `terminar` | `recibido_parcial` o `recibido` | Idem, Rev |
| `POST /api/v1/traslados/{id}/anular` | A, C (solo `borrador`) | `red_multisucursal` | `motivo` | `anulado` | Idem, Rev |
| `GET /api/v1/traslados/{id}/pdf` | A, C, E, S-L | `red_multisucursal` | — | Documento de traslado (04 RF-TRA-007.CA3) | — |
| `GET /api/v1/traslados/indicadores` | A, C, E, S-L | `red_multisucursal` | — | Venta perdida estimada y plata liberada de la bodega (04 RF-TRA-009), o `faltan_datos` con motivo | — |

#### RF-API-014 · Recursos de indicadores, salud de datos y línea base

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** rutas del tablero de 7 indicadores con la insignia de salud de datos, de los valores por período y de la línea base (modo sombra y congelamiento).
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** `GET /api/v1/indicadores/tablero` debe devolver los 7 indicadores de 00 §4.11 para el período pedido, cada uno con `valor`, `valor_bajo` y `valor_alto` cuando corresponda, su `unidad` y, si hay línea base congelada, su valor base y la diferencia relativa (%) y en puntos (pp) por separado (00 §3.6).
  2. **CA2 (opcional).** Donde el usuario sea Encargado, la API debe devolver solo indicadores de sus sucursales y ninguno de nivel empresa.
  3. **CA3 (ubicuo).** `GET /api/v1/salud_datos` debe devolver `ultima_carga_aceptada_en`, la `fecha_datos` de los últimos datos aceptados por tipo, `dias_habiles_sin_carga`, `productos_stock_negativo` y `es_antiguo` (más de `aviso_datos_antiguos_dias_habiles`).
  4. **CA4 (por evento).** Cuando el Administrador congela una línea base, la API debe aplicar RF-BD-018.CA3 y desde ese momento responder 409 `TRANSICION_NO_PERMITIDA` a cualquier cambio sobre ella.
- **Fuentes:** [ESP Motor] (línea base congelada, modo sombra, 7 indicadores); [EXP §8.10]; [EXP §8.15]; [00 §3.6].
- **Relacionados:** RF-BD-018; 04.

| Método y ruta | Roles | Plan / límite | Entrada principal | Salida principal | Control |
|---|---|---|---|---|---|
| `GET /api/v1/indicadores` | A, C, E, S-L | — | Filtros `codigo`, `periodo_tipo`, `periodo_desde`, `periodo_hasta`, `sucursal_id`, `clase` | Lista de `indicador` | — |
| `GET /api/v1/indicadores/tablero` | A, C, E, S-L | — | `periodo_tipo`, `periodo`, `sucursal_id` | CA1 | — |
| `GET /api/v1/salud_datos` | A, C, E, S-L | — | `sucursal_id` | CA3 | — |
| `GET /api/v1/lineas_base` | A, C, S-L | — | — | Lista | — |
| `GET /api/v1/lineas_base/{id}` | A, C, S-L | — | — | Línea base (sin el panel completo; el panel se pagina en `/panel`) | — |
| `GET /api/v1/lineas_base/{id}/panel` | A, C, S-L | — | Filtros `sucursal_id`, `producto_id` | Lista de `linea_base_panel` | — |
| `POST /api/v1/lineas_base` | A | — | `origen = 'modo_sombra'`, `definiciones` (`sombra_desde` = fecha de datos de la corrida vigente, 04 RF-IND-011.CA1) | 201 `en_sombra` | Idem |
| `POST /api/v1/lineas_base/desde_historia` | A | — | `definiciones` | 201 `en_sombra` con `origen = 'historia'` y la ventana de 04 RF-IND-013.CA2 y CA3 en `sombra_desde` y `sombra_hasta`; 409 `TRANSICION_NO_PERMITIDA` si la historia no alcanza | Idem |
| `POST /api/v1/lineas_base/{id}/congelar` | A | — | `confirmacion: true` | `congelada` | Idem, Rev |
| `POST /api/v1/lineas_base/{id}/descartar` | A | — | — | `descartada` (04 RF-IND-011.CA7) | Idem, Rev |

#### RF-API-015 · Recursos de Abastin

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** rutas para conversar con Abastin en la web, recibir su respuesta en vivo, revisar y confirmar o rechazar propuestas, usar el formulario común del onboarding y ver el consumo de IA. Abastin solo llama herramientas del servidor; aplicar una propuesta ejecuta la misma operación de la API que haría la persona, con su rol.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** `POST /api/v1/conversaciones/{id}/mensajes` debe responder con `text/event-stream` y los eventos `mensaje_usuario` (el mensaje guardado), `delta` (texto parcial), `herramienta` (nombre y resumen de cada llamada), `propuesta` (propuesta creada), `fin` (mensaje completo y consumo) y `error` (`codigo` y `mensaje` de RF-API-003).
  2. **CA2 (si no deseado).** Si el consumo de IA del mes de la empresa ya llegó a `ia_tope_mensual_usd`, entonces la API debe responder 409 `TOPE_IA_ALCANZADO` antes de llamar al modelo, y las demás rutas (incluido el formulario común) deben seguir funcionando.
  3. **CA3 (si no deseado).** Si llega otra vez un mensaje con un `mensaje_cliente_id` ya guardado en esa conversación, entonces la API no debe llamar otra vez al modelo y debe devolver el mensaje y la respuesta ya guardados.
  4. **CA4 (por evento).** Cuando termina cada llamada al modelo, la API debe insertar `consumo_ia` con tokens, modelo y costo estimado, y el `mensaje` de Abastin que la referencia, en la misma transacción.
  5. **CA5 (por evento).** Cuando una persona aplica una propuesta, la API debe comprobar que sigue `pendiente`, que no venció y que `valores_base` coincide con los valores actuales de la entidad; ejecutar con el rol de esa persona la operación de la ruta que describe `cambio` (mismos controles de RF-API-007); y fijar `aplicada`, `resuelta_por`, `resuelta_en` y `resultado` en la misma transacción.
  6. **CA6 (si no deseado).** Si la propuesta venció o sus datos cambiaron, entonces la API debe marcarla `vencida` y responder 409 `PROPUESTA_VENCIDA`; si el rol de la persona no puede hacer el cambio, 403 `SIN_PERMISO` sin cambiar la propuesta.
  7. **CA7 (si no deseado).** Si la API del modelo no responde o devuelve error, entonces la API debe guardar el mensaje del usuario, emitir el evento `error` con `SERVICIO_NO_DISPONIBLE` (`detalle.servicio = 'ia'`) y no registrar consumo de esa llamada.
- **Fuentes:** [ESP Arquitectura] (Abastin con herramientas, solo desde el servidor, nunca SQL libre, consumo medido con tope); [ESP Recorrido] (formulario común alternativo; no guarda nada sin confirmación); [00 §10.2 C4 y C9].
- **Relacionados:** RF-BD-017; 05 (dueño del catálogo de herramientas, de las preguntas y de la conducta al tope).

| Método y ruta | Roles | Plan / límite | Entrada principal | Salida principal | Control |
|---|---|---|---|---|---|
| `GET /api/v1/conversaciones` | A, C, E (las propias); S-L (todas las de la empresa, sin contenido) | — | Filtros `tipo`, `estado`, `usuario_id` (solo S-L) | Lista | — |
| `POST /api/v1/conversaciones` | A, C, E (nunca el soporte) | `onboarding` exige `onboarding_conversacional`, un `onboarding` distinto de `no_aplica` y `empresa.origen_alta` distinto de `asistida` (si no, 403 `FUNCION_NO_HABILITADA`, 05 RF-ABA-003.CA4); `asesor` y `carga` existen en ambos planes con tope, y `abastin_permanente` solo decide si se agrega el grupo Operación (05 RF-ABA-003; RF-API-007) | `tipo`, `carga_id`, `contexto_pagina` | 201 conversación | Idem |
| `GET /api/v1/conversaciones/{id}` | Dueño; S-L (solo lectura y solo si su autor la compartió con ese acceso, 05 RF-ABA-100.CA8) | — | — | Conversación con mensajes (paginados por `creado_en`). Cada lectura del soporte escribe `conversacion.leida_por_soporte` en `auditoria` con su `acceso_soporte_id` (05 RF-ABA-100.CA4) | — |
| `POST /api/v1/conversaciones/{id}/mensajes` | Dueño | `ia_tope_mensual_usd` | `mensaje_cliente_id`, `contenido` | Flujo de eventos (CA1) | `mensaje_cliente_id` |
| `POST /api/v1/conversaciones/{id}/cerrar` | Dueño | — | — | Conversación `cerrada` | — |
| `POST /api/v1/conversaciones/{id}/compartir_con_soporte` | Dueño | — | `acceso_soporte_id` (uno `autorizado` y vigente de la empresa) o nulo para dejar de compartir | Conversación con `compartida_con_acceso_soporte_id`; registra `conversacion.compartida_con_soporte` (05 §7) | Idem, Rev |
| `POST /api/v1/conversaciones/{id}/borrar_contenido` | Dueño | — | `confirmacion: true` | Borra el contenido de sus mensajes y conserva `consumo_ia` y propuestas; registra la acción en `auditoria` sin el contenido (05 RF-ABA-101.CA2 y CA4) | Idem |
| `GET /api/v1/propuestas` | A, C, E | — | Filtros `estado` (por defecto `pendiente`), `tipo`, `entidad` | Lista visible | — |
| `GET /api/v1/propuestas/{id}` | A, C, E | — | — | Propuesta | — |
| `POST /api/v1/propuestas/{id}/aplicar` | Quien tenga el rol para el cambio | El de la operación que aplica | — | `{propuesta, resultado}` | Idem, Rev |
| `POST /api/v1/propuestas/{id}/rechazar` | Quien tenga el rol para el cambio | — | `motivo` | Propuesta `rechazada` | Idem, Rev |
| `GET /api/v1/onboarding` | A, S-L | — | — | Fila de `onboarding`: `{estado, fase, catalogo_version, respuestas, recomendacion_confirmada_en, completado_en, completado_por}` | — |
| `PUT /api/v1/onboarding/respuestas` | A, S-E | — | `respuestas` (esquema de 05) | Igual (409 `TRANSICION_NO_PERMITIDA` ante una transición fuera de 05 RF-ABA-012) | Rev (del `onboarding`) |
| `POST /api/v1/onboarding/omitir` | A | — | — | `onboarding` en `omitido` (05 RF-ABA-012) | Idem, Rev |
| `POST /api/v1/onboarding/recomendacion` | A, S-E | — | — (usa las respuestas guardadas; no llama al modelo) | Simulación C9 y propuestas creadas | Idem |
| `GET /api/v1/preguntas_caso` | A, C, E (las dirigidas a su rol) | — | Filtro `estado` (por defecto `pendiente`) | Lista. Las crea el sistema (05 RF-ABA-016.CA1), sin ruta de creación | — |
| `POST /api/v1/preguntas_caso/{id}/responder` | El rol de `dirigida_a_rol` | — | `respuesta` (controles de 05) | Pregunta `respondida`; aplica la respuesta con la operación normal del dueño del destino (05 RF-ABA-016.CA3) | Idem, Rev |
| `POST /api/v1/preguntas_caso/{id}/descartar` | El rol de `dirigida_a_rol` | — | — | Pregunta `descartada` (05 RF-ABA-016.CA4) | Idem, Rev |
| `GET /api/v1/consumo_ia` | A, S-L | — | `mes` | `{mes, fraccion_usada, se_renueva_el}`, sin montos en USD ni tokens (01 RF-PLAT-065.CA2; 05 RF-ABA-112.CA5) | — |

#### RF-API-016 · Recursos del panel de plataforma

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** rutas del panel del fundador: lista de empresas con sus resúmenes, ficha con los Administradores, alta asistida, suspensión, bajada a Gratis y cambio de condiciones, seguimiento de solicitudes de plan de pago, accesos de soporte, alertas, versiones de planes, configuración de plataforma, feriados, consumo de IA, usuarios y 2FA, privacidad, incidentes y auditoría de plataforma. Ninguna devuelve datos comerciales.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Todas las rutas de esta tabla deben exigir super-admin con `mfa` verdadero en el token y contexto de plataforma (RF-API-002.CA4), y pueden llevar ids de empresa en la ruta o el cuerpo porque no son rutas de empresa.
  2. **CA2 (ubicuo).** Las respuestas deben construirse solo con `empresa`, `resumen_empresa`, `plan_asignado`, `plan`, `solicitud_plan_pago`, `acceso_soporte`, `alerta_plataforma`, `configuracion_plataforma`, `feriado`, `auditoria` de plataforma, la función `app.auditoria_soporte_resumen`, las funciones `app.administradores_de_empresa` y `app.buscar_usuario_por_correo`, las tablas hijas de `resumen_empresa` (RF-BD-019), las tablas solo de plataforma y, de `usuario` y `membresia`, solo nombre, correo, `tiene_2fa`, `ultimo_acceso_en` y rol de los Administradores, más el conteo de Compradores y Encargados (01 §3.5 y RF-ADM-003.CA1). Una prueba de esquema debe fallar si una respuesta contiene un campo de una tabla comercial, y otra debe sembrar un marcador en las respuestas de `onboarding` y comprobar que no aparece en ninguna respuesta del panel.
  3. **CA3 (por evento).** Cuando el super-admin activa una solicitud, la API debe, en una transacción, cerrar el `plan_asignado` vigente, crear el de Pago con precio, forma de cobro y límites propios, pasar la solicitud a `activo` y escribir la auditoría; ningún dato de la empresa se copia ni se mueve.
  4. **CA4 (por evento).** Cuando el super-admin crea una empresa (alta asistida, 01 RF-ADM-004.CA1), la API debe crear en una transacción todo lo de RF-BD-029.CA2 menos la membresía, con `origen_alta = 'asistida'`, la `invitacion` del primer Administrador (`invitada_por` = el super-admin) y la `solicitud_plan_pago` en `llamada_agendada` con `origen = 'contacto_directo'`, los datos de contacto y `fecha_llamada`, y encolar el correo de la invitación.
  5. **CA5 (por evento).** Cuando el super-admin baja una empresa a Gratis (01 RF-ADM-013), la API debe exigir `motivo`, `sucursal_activa_id` si hay más de una sucursal activa, y `membresia_ids_activas` si las membresías activas superan el límite de Gratis (con al menos un Administrador y sin un Encargado cuyas sucursales queden todas inactivas), responder 422 `VALIDACION` si falta una elección o si excede los límites, y en una sola transacción cerrar el plan asignado, crear el de Gratis y aplicar 01 RF-PLAT-072.CA1 a CA3: desactivar las sucursales y membresías no elegidas, revocar las invitaciones pendientes y cambiar a `sucursal` una bodega central que quede como única sucursal activa.
- **Fuentes:** [ESP Roles] (panel con plan, estado, fecha de alta, última actividad, uso de productos, sucursales, cargas e IA; cambia planes, suspende, ve alertas, sigue solicitudes; no ve datos comerciales); [ESP Planes] (activación manual; conserva datos y configuración); [00 §6.5]; 01 §6.4, RF-ADM-003, RF-ADM-004, RF-ADM-005, RF-ADM-013, RF-ADM-014, RF-ADM-043, RF-PLAT-072; 05 RF-ABA-112; 06 RF-SEG-029, RF-SEG-030.
- **Relacionados:** RF-BD-006; RF-BD-019; RF-BD-031; 01.

| Método y ruta | Roles | Entrada principal | Salida principal | Control |
|---|---|---|---|---|
| `GET /api/v1/plataforma/empresas` | P | Filtros `estado`, `plan_codigo`, `origen_alta`, `con_alerta`, `con_solicitud_abierta`, `sobre_limite`, `sin_actividad_dias_corridos`, `correo_administrador`, `q` (nombre de fantasía, razón social, RUT); `incluir_eliminadas`; orden por defecto alertas abiertas y luego `ultima_actividad_en` | `[{id, nombre_fantasia, razon_social, rut, rut_repetido, estado, plan_codigo, origen_alta, creado_en, ultima_actividad_en, uso {de resumen_empresa}, alertas_abiertas, solicitud_plan_pago_estado, acceso_soporte {alcance, vence_en}}]` (01 RF-ADM-002) | — |
| `GET /api/v1/plataforma/empresas/{id}` | P | — | Identificación (sin datos comerciales), `administradores [{usuario_id, nombre, correo, tiene_2fa, ultimo_acceso_en}]`, `compradores`, `encargados` (conteos), plan vigente e historial de planes, resumen, solicitudes, accesos de soporte y alertas (01 RF-ADM-003) | — |
| `GET /api/v1/plataforma/empresas/{id}/consumo_ia` | P | `meses` (por defecto 6) | Filas de `resumen_empresa_ia` (las calcula el trabajador en el contexto de la empresa): por mes, función y modelo, costo [USD], porcentaje del tope, tokens, llamadas, conversaciones y propuestas creadas y aplicadas (05 RF-ABA-112.CA1 y CA2) | — |
| `GET /api/v1/plataforma/consumo_ia` | P | `mes` | Total del mes de todas las empresas y promedio por empresa activa en cada plan (05 RF-ABA-112.CA3) | — |
| `POST /api/v1/plataforma/empresas` | P | `nombre_fantasia`, `razon_social`, `rut`, `rubro`, `nombre_administrador`, `correo_administrador`, `contacto_nombre`, `contacto_correo`, `contacto_telefono`, `fecha_llamada`, `confirmar_duplicado` | 201 empresa, invitación y solicitud (CA4); 409 `CONFIRMACION_REQUERIDA` si el correo ya es usuario o el RUT ya existe y no viene `confirmar_duplicado` (01 RF-ADM-004.CA2 y CA3) | Idem |
| `POST /api/v1/plataforma/empresas/{id}/reenviar_invitacion` | P | `correo` (opcional: reemplaza el correo, revoca la invitación y crea otra) | Invitación del primer Administrador, mientras esté `pendiente` (01 RF-ADM-004.CA5) | Idem |
| `POST /api/v1/plataforma/empresas/{id}/suspender` | P | `motivo_suspension`, `motivo_suspension_texto` | Empresa `suspendida` | Idem, Rev |
| `POST /api/v1/plataforma/empresas/{id}/reactivar` | P | — | Empresa `activa` | Idem, Rev |
| `POST /api/v1/plataforma/empresas/{id}/cambiar_a_gratis` | P | `motivo`, `sucursal_activa_id`, `membresia_ids_activas` | `plan_asignado` Gratis y efectos de 01 RF-PLAT-072 (CA5) | Idem, Rev |
| `POST /api/v1/plataforma/empresas/{id}/prueba/extender` | P | `dias` (1 a `prueba_extension_max_dias`, si no 422 `DURACION_FUERA_DE_RANGO`), `motivo` | `plan_asignado` nuevo de la prueba con el término alargado (decisión del fundador, 17-11-2026) | Idem |
| `POST /api/v1/plataforma/empresas/{id}/cambiar_condiciones` | P | `limites_propios`, `precio_acordado_clp`, `forma_cobro`, `motivo`, `confirmar_sobre_limite` | `plan_asignado` nuevo del mismo plan (01 RF-ADM-014; en Gratis solo `limites_propios`); 409 `CONFIRMACION_REQUERIDA` si un límite queda bajo el uso y no viene la confirmación, sin desactivar nada | Idem, Rev |
| `POST /api/v1/plataforma/empresas/{id}/solicitar_eliminacion` | P | `motivo`, `referencia_pedido_escrito` (código sin nombres `PED-AAAAMMDD-NN`, lo único que conserva la auditoría tras el borrado), `confirmacion_nombre` | Empresa `por_eliminar` (422 `NOMBRE_NO_COINCIDE` si el nombre no coincide) | Idem, Rev |
| `POST /api/v1/plataforma/empresas/{id}/cancelar_eliminacion` | P | — | Empresa en `estado_antes_de_eliminar` (01 RF-PLAT-082) | Idem, Rev |
| `GET /api/v1/plataforma/solicitudes_plan_pago` | P | Filtro `estado`; orden `creado_en` | Lista con `notas` y `notas_cliente` | — |
| `POST /api/v1/plataforma/solicitudes_plan_pago` | P | `empresa_id`, `contacto_nombre`, `contacto_correo`, `contacto_telefono`, `sucursales_estimadas`, `fecha_llamada`, `notas` (contacto directo de una empresa existente: nace en `llamada_agendada`) | 201 solicitud | Idem |
| `PATCH /api/v1/plataforma/solicitudes_plan_pago/{id}` | P | `notas`, `fecha_llamada`, datos de contacto | Solicitud | Rev |
| `POST /api/v1/plataforma/solicitudes_plan_pago/{id}/agendar` | P | `fecha_llamada` | `llamada_agendada` | Idem, Rev |
| `POST /api/v1/plataforma/solicitudes_plan_pago/{id}/integrar` | P | — | `integrando` | Idem, Rev |
| `POST /api/v1/plataforma/solicitudes_plan_pago/{id}/activar` | P | `precio_acordado_clp`, `forma_cobro`, `limites_propios` | `activo` (CA3) | Idem, Rev |
| `POST /api/v1/plataforma/solicitudes_plan_pago/{id}/corregir_transferencia` | P | `precio_acordado_clp`, `puesta_en_marcha_uf` opcional, `motivo`; reautenticación (06 RF-SEG-012) | `{transferencia_monto, aviso_en_cola}` (01 RF-ADM-012.CA10) | Idem, Rev |
| `POST /api/v1/plataforma/solicitudes_plan_pago/{id}/descartar` | P | `motivo_descarte`, `motivo_descarte_texto`, y si estaba en `integrando` y la empresa queda sobre un límite de Gratis, `sucursal_activa_id` y `membresia_ids_activas` (01 RF-ADM-011.CA6) | `descartada` | Idem, Rev |
| `GET /api/v1/plataforma/agenda` | P | — | Configuración, `franjas`, `bloqueos`, `revision` y los próximos horarios libres (01 RF-PLAT-074.CA1) | — |
| `PUT /api/v1/plataforma/agenda` | P | `duracion_minutos`, `margen_minutos`, `anticipacion_minima_horas`, `anticipacion_maxima_dias_corridos`, `cambio_hasta_horas`, `enlace_videollamada` (`https://`), `franjas` `[{dia_semana, hora_inicio, hora_fin}]`, `bloqueos` `[{fecha_desde, fecha_hasta, motivo}]` | Reemplaza todo; audita `agenda.configuracion_cambiada` (422 si dos franjas del mismo día se pisan) | Rev |
| `GET /api/v1/plataforma/reuniones` | P | Filtro `incluir_canceladas` | «Próximas reuniones»: empresa, plan, persona, hora y estado (01 RF-PLAT-074.CA8) | — |
| `GET /api/v1/plataforma/reuniones/{id}/horarios` | P | — | Horarios libres para mover esa reunión (sin la anticipación mínima del cliente) | — |
| `POST /api/v1/plataforma/reuniones/{id}/reprogramar` | P | `inicia_en`, `motivo` | Reunión con el horario nuevo; correo con `.ics` | Idem, Rev |
| `POST /api/v1/plataforma/reuniones/{id}/cancelar` | P | `motivo` | Reunión `cancelada`; la solicitud vuelve a `solicitada`; `.ics` con `METHOD:CANCEL` | Idem, Rev |
| `GET /api/v1/plataforma/accesos_soporte` | P | Filtros `estado`, `empresa_id` | Lista | — |
| `POST /api/v1/plataforma/accesos_soporte` | P | `empresa_id`, `alcance`, `duracion_horas`, `motivo` | 201 `solicitado`; avisa a los Administradores (409 `ACCESO_SOPORTE_VIGENTE`; 422 `DURACION_FUERA_DE_RANGO`) | Idem |
| `POST /api/v1/plataforma/accesos_soporte/{id}/terminar` | P | — | `revocado` | Idem, Rev |
| `GET /api/v1/plataforma/alertas` | P | Filtros `estado`, `tipo`, `empresa_id` | Lista con `abierta_en`, `ultima_ocurrencia_en`, `ocurrencias` y `nota` | — |
| `POST /api/v1/plataforma/alertas/{id}/atender` | P | `nota` (opcional) | `atendida` con `atendida_por`, `atendida_en` y la nota (01 RF-ADM-032.CA2) | Idem |
| `GET /api/v1/plataforma/planes` | P | — | Versión vigente de cada plan e historial de versiones | — |
| `POST /api/v1/plataforma/planes/{codigo}/versiones/vista_previa` | P | Límites, funciones, `precio_mensual_clp` | `{empresas_sobre_limite [{empresa_id, nombre_fantasia, clave, uso, limite}]}` sin guardar nada (01 RF-ADM-005.CA2) | — |
| `POST /api/v1/plataforma/planes/{codigo}/versiones` | P | Límites, funciones, `precio_mensual_clp`, `motivo`, `confirmar_sobre_limite` | 201 versión nueva con `vigente_desde` = ahora; la anterior no cambia (`plan.version_creada`); 409 `CONFIRMACION_REQUERIDA` si deja empresas sobre un límite y no viene la confirmación | Idem |
| `GET /api/v1/plataforma/configuracion` | P | Filtro `clave` | Valores vigentes e historial | — |
| `POST /api/v1/plataforma/configuracion` | P | `clave`, `valor`, `vigente_desde`, `motivo` | 201 valor nuevo | Idem |
| `GET`, `POST /api/v1/plataforma/alias_columnas` | P | `alias` (por tipo de archivo y campo canónico, 02 §3.4.2), `motivo` | Vigente; el `POST` crea una versión nueva de la clave `alias_columnas` de `configuracion_plataforma` (02 RF-DAT-042.CA5) | Idem (en `POST`) |
| `GET`, `POST /api/v1/plataforma/feriados`; `PATCH`, `DELETE /api/v1/plataforma/feriados/{id}` | P | Campos de `feriado`; también carga de un CSV anual (02 RF-DAT-021.CA1) | Feriado | Idem / Rev |
| `POST /api/v1/plataforma/usuarios/buscar` | P | `correo` exacto, en el cuerpo (nunca en la URL) | `{usuario_id, nombre, correo, tiene_2fa, ultimo_acceso_en, empresas [{empresa_id, nombre_fantasia, rol}]}` sin ningún otro dato (01 RF-ADM-043.CA1) | — |
| `POST /api/v1/plataforma/usuarios/{id}/cambiar_correo` | P | `correo_nuevo`, `motivo`; reautenticación (06 RF-SEG-012) | 201 `cambio_correo` `pendiente` (01 RF-ADM-044); 409 `OPERACION_DE_RECUPERACION_RECIENTE` o `TRANSICION_NO_PERMITIDA` | Idem |
| `POST /api/v1/plataforma/cambios_correo/{id}/cancelar` | P | — | `cambio_correo` `cancelado` con `causa_cancelacion = 'cancelado_super_admin'` | Idem |
| `POST /api/v1/plataforma/usuarios/{id}/bloquear`, `…/{id}/desbloquear` | P | `motivo`; reautenticación | Usuario bloqueado o desbloqueado con `app.bloquear_usuario` (01 RF-ADM-045; 06 RF-SEG-033.CA4) | Idem |
| `POST /api/v1/plataforma/usuarios/{id}/revocar_sesiones` | P | Reautenticación | Sesiones cerradas con `app.revocar_sesiones_usuario` (01 RF-ADM-045.CA3) | Idem |
| `POST /api/v1/plataforma/empresas/{id}/reanudar_correo_oc` | P | `nota` (opcional) | `empresa.correo_oc_pausado_en` nulo, alerta `correo_oc_pausado` atendida y auditoría `empresa.correo_oc_reanudado` (04 RF-COM-024.CA5; 01 RF-ADM-030.CA2) | Idem |
| `POST /api/v1/plataforma/usuarios/{id}/restablecer_2fa` | P | `motivo` (cómo se verificó la identidad) | Borra el secreto y los códigos, cierra las sesiones y registra `usuario.2fa_restablecida` (01 RF-ADM-043.CA2); 403 `SIN_PERMISO` si es el propio super-admin | Idem |
| `GET`, `POST /api/v1/plataforma/solicitudes_privacidad`; `PATCH /api/v1/plataforma/solicitudes_privacidad/{id}` | P | Campos de `solicitud_privacidad` | Solicitud; las vencidas sin respuesta se marcan como tales (06 RF-SEG-029.CA5) | Idem / Rev |
| `GET`, `POST /api/v1/plataforma/incidentes`; `PATCH /api/v1/plataforma/incidentes/{id}` | P | Campos de `incidente_seguridad` | Incidente; al marcar una vulneración confirmada exige registrar el aviso a la Agencia (06 RF-SEG-030.CA4) | Idem / Rev |
| `GET /api/v1/plataforma/auditoria` | P | Filtros `empresa_id`, `accion`, `entidad_id`, `instante_desde`, `instante_hasta` | Filas de plataforma (`empresa_id` nulo) y, de las acciones en empresas, solo lo que devuelve `app.auditoria_soporte_resumen` (sin `antes`, `despues` ni `detalle`) | — |

### 3.13 Descarga de archivos y documentos

#### RF-API-017 · Descarga de archivos y generación de documentos de OC

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** los archivos guardados se descargan con una URL firmada después de comprobar el permiso; los documentos de la OC (PDF y Excel) se generan al momento desde la OC y su revisión, y la copia de lo enviado por correo queda guardada. Las exportaciones a Excel de las listas se generan en segundo plano con los mismos filtros y permisos que la lista.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** `GET /api/v1/cargas/{id}/archivo`, `GET /api/v1/cargas/{id}/reporte_errores`, `GET /api/v1/ordenes_compra/{id}/documento_enviado` y `GET /api/v1/exportaciones/{id}` deben devolver `{url, vence_en}` solo después de leer la fila con RLS (RF-BD-024.CA4).
  2. **CA2 (ubicuo).** `GET /api/v1/ordenes_compra/{id}/documento?formato=pdf|xlsx` debe generar el documento con los datos de la OC en su revisión actual (contenido y formato: 04), con `Content-Disposition` y el `ETag` de la revisión.
  3. **CA3 (si no deseado).** Si la generación de un documento o de una exportación falla, entonces la API o el trabajador deben responder 500 `ERROR_INTERNO` o dejar la exportación `fallida`, registrarlo en el monitoreo y no entregar un archivo parcial (04 RF-SUG-004.CA7).
  4. **CA4 (si no deseado).** Si el archivo fue purgado, entonces la API debe responder 410 `ARCHIVO_PURGADO` (RF-BD-025.CA3).
  5. **CA5 (por evento).** Cuando se pide `POST /api/v1/exportaciones`, la API debe validar `filtros` con el esquema de la ruta de lista de `pantalla`, aplicar los mismos roles y las sucursales del contexto C7 (04 RF-SUG-004.CA8), crear la `exportacion` `en_cola`, encolar `documentos.exportar`, registrar `exportacion.generada` (06 RF-SEG-024.CA2) y responder 202; el trabajo debe escribir el archivo con las mismas filas y valores que la lista completa, de modo que la columna "Valor" cuadre al peso con el resumen (04 RNF-SUG-001).
  6. **CA6 (por evento).** `GET /api/v1/ordenes/{orden_id}/sistema?formato=csv|xlsx|json` y `GET /api/v1/ordenes/sistema?formato=…&desde=…&hasta=…[&sucursal_id=…][&proveedor_id=…]` deben generar al momento el archivo de 04 RF-COM-038 con el formato de la empresa, sin crear `exportacion` ni encolar trabajos (el lote es síncrono con tope de 20.000 líneas y 92 días), con `Cache-Control: no-store` y la auditoría de 06 RF-SEG-016.CA7. `GET` y `PUT /api/v1/empresa/formato-oc` (Administrador; `PUT` con `{formato: … | null}` y la revisión) leen y cambian el formato.
  7. **CA7 (ubicuo).** El formato vive en `empresa.formato_oc_sistema` (jsonb, objeto o nulo) con `empresa.formato_oc_sistema_revision` (entero, parte en 0); el RUT del proveedor en `proveedor.rut` (dominio `abasto.rut`, opcional) y el código del producto en el proveedor en `producto_proveedor.codigo_proveedor` (texto de 1 a 60 caracteres sin espacios en los extremos, opcional). Migración `d5f7a9c1e3b6`.
- **Fuentes:** [ESP Recorrido] ("PDF, Excel o correo al proveedor"); [ESP Arquitectura] (almacenamiento privado); 04 RF-SUG-004.CA6, RF-SUG-015.CA3, RF-COM-021.CA6, RF-COM-038; 06 RF-SEG-016.
- **Relacionados:** RF-BD-019 (`exportacion`); RF-BD-024; 04.

| Método y ruta | Roles | Plan / límite | Entrada principal | Salida principal | Control |
|---|---|---|---|---|---|
| `POST /api/v1/exportaciones` | Los de la ruta de lista de `pantalla` (por ejemplo `sugerencias`: A, C, E, S-L; `ajustes`, `reglas`: A, C, S-L) | — | `pantalla`, `filtros` | 202 `exportacion` `en_cola` | Idem |
| `GET /api/v1/exportaciones/{id}` | Quien la pidió | — | — | `{estado, filas, url, vence_en}` (`url` solo con `estado = 'lista'`; 410 si venció) | — |

### 3.14 Contrato de los trabajos en cola

**En simple.** Lo que toma tiempo (leer un archivo grande, calcular, enviar un correo, la limpieza diaria) no lo hace la API mientras esperas: lo deja anotado y el trabajador lo hace en segundo plano. La base siempre sabe en qué va cada cosa, así que si un trabajo se pierde o falla, una tarea de control lo vuelve a poner en la cola.

#### RF-API-018 · Contrato común de los trabajos en cola

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** reglas que cumplen todos los trabajos entre la API y el trabajador: qué llevan, cuándo se encolan, cómo se evita hacerlos dos veces, cómo fijan el contexto de la empresa y qué pasa si fallan. La fila del dominio (la carga, la corrida, la notificación, la OC) es la fuente de verdad; el trabajo en Procrastinate es solo el aviso para procesarla.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Solo deben existir los trabajos de la tabla de esta sección, con nombre `<cola>.<accion>` y las colas `cargas`, `motor`, `vista_previa`, `documentos`, `correo` y `mantencion`; 06 RF-ARQ-007 cita estos nombres (sus `validar_carga`, `ejecutar_corrida`, `generar_documento`, `enviar_correo` y `borrar_empresa` son `cargas.procesar`, `motor.ejecutar_corrida`, `documentos.exportar`, `correo.enviar` y `empresa.eliminar`).
  2. **CA2 (ubicuo).** Los argumentos de un trabajo deben ser un JSON `{"v": 1, "empresa_id": "...", "<entidad>_id": "...", "disparado_por": "..." o null, "traza_id": "..."}` (más los campos de la tabla) y nunca deben incluir datos personales, contenido de archivos, tokens ni secretos.
  3. **CA3 (ubicuo).** Un trabajo debe encolarse solo después de confirmar la transacción que deja la fila del dominio en el estado que lo pide; si el encolado falla después de confirmar, la tarea de reconciliación debe encolarlo (RF-API-022).
  4. **CA4 (por evento).** Cuando un trabajo empieza, debe fijar el contexto con `app.fijar_contexto` (RF-BD-004.CA6), leer la fila del dominio con `SELECT … FOR UPDATE` y terminar sin efecto si esa fila ya no está en el estado esperado, de modo que ejecutarlo dos veces dé el mismo resultado que una.
  5. **CA5 (ubicuo).** Cada trabajo debe usar el candado de Procrastinate de la tabla (`lock`), para que dos trabajos con el mismo candado no corran a la vez, y el de encolado (`queueing_lock`) donde la tabla lo indica (nombres de las funciones de Procrastinate según su documentación, sin verificar en la versión fijada).
  6. **CA6 (si no deseado).** Si un trabajo falla por una causa técnica, entonces el trabajador debe reintentarlo con la política de 06; si se agotan los reintentos, debe dejar la fila del dominio en su estado de falla de la tabla y registrar el error en el monitoreo.
  7. **CA7 (si no deseado).** Si la empresa del trabajo no está `activa` (salvo `empresa.eliminar` y la mantención diaria), entonces el trabajo debe terminar sin efecto y dejar la fila del dominio como estaba, y la reconciliación no debe volver a encolarlo hasta que la empresa vuelva a `activa`.
- **Fuentes:** [ESP Arquitectura] ("trabajador en segundo plano con cola de trabajos (Procrastinate sobre psycopg 3)"; "calculo fallido se reintenta"); [00 §6.4]; [00 §6.7] (suspendida: no se aceptan cargas ni corren corridas).
- **Relacionados:** RF-API-019 a RF-API-023; 06 (reintentos técnicos, conexión del trabajador y monitoreo).

**Trabajos de la etapa 1 (normativo):**

| Trabajo | Cola | Lo encola | Argumentos extra | Candado (`lock`) | Candado de encolado | Si se agotan los reintentos |
|---|---|---|---|---|---|---|
| `cargas.procesar` | `cargas` | API al registrar, confirmar mapeo o liberar; reconciliación | `carga_id`, `paso` (`leer`, `validar`, `aceptar`) | `cargas:{empresa_id}` | — | Carga `rechazada` con `ERROR_PROCESAMIENTO` (RF-API-019.CA7) |
| `motor.ejecutar_corrida` | `motor` (o `vista_previa`) | API o trabajador al crear la corrida; reintento; reconciliación | `corrida_id` | `motor:{empresa_id}` (o `vista_previa:{empresa_id}`) | — | Reintento de dominio; después `fallida` y `corrida.fallida` (RF-API-020) |
| `motor.post_corrida` | `motor` | Trabajador al publicar una corrida | `corrida_id` | `post_corrida:{empresa_id}` | `post_corrida:{corrida_id}` | Monitoreo; la corrida sigue `exitosa` |
| `correo.enviar` | `correo` | API o trabajador al crear la fila que pide correo; reconciliación | `tipo` (`invitacion`, `notificacion`, `oc_proveedor`), `referencia_id`, `revision` | `correo:{tipo}:{referencia_id}` | `correo:{tipo}:{referencia_id}` | Marca de falla de la fila (RF-API-021.CA5) |
| `documentos.exportar` | `documentos` | API al crear la `exportacion` | `exportacion_id` | `exportar:{exportacion_id}` | — | `exportacion` `fallida` y aviso a quien la pidió |
| `mantencion.despachar_diaria` | `mantencion` | Tarea periódica diaria a las 03:30 America/Santiago (06 RF-ARQ-007) | — (sin empresa: lee la lista con `app.empresas_para_mantencion()` y purga la auditoría de plataforma con `app.purgar_auditoria(NULL, …)`) | `mantencion:despacho` | — | Monitoreo |
| `mantencion.empresa_diaria` | `mantencion` | `mantencion.despachar_diaria` | `fecha` | `mantencion:{empresa_id}` | `mantencion:{empresa_id}:{fecha}` | Monitoreo; se repite al día siguiente |
| `mantencion.reconciliar` | `mantencion` | Cada `reconciliacion_frecuencia_minutos` (5) | — (recorre las empresas: una transacción por empresa con su contexto, RF-API-022.CA4) | `mantencion:reconciliar` | — | Monitoreo |
| `mantencion.resumen_empresas` | `mantencion` | Cada `resumen_frecuencia_minutos` (15) y al aceptar una carga (06 RF-SEG-006.CA4) | — (una transacción por empresa con su contexto; escribe `resumen_empresa` y sus tablas hijas) | `mantencion:resumen` | `resumen:{empresa_id}` | Monitoreo; corre en el ciclo siguiente |
| `empresa.eliminar` | `mantencion` | `mantencion.empresa_diaria` | — | `empresa:{empresa_id}` | `eliminar:{empresa_id}` | Monitoreo y alerta al fundador; se reanuda (RF-BD-030.CA5) |

#### RF-API-019 · Trabajo `cargas.procesar`

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** lee el archivo, reconoce las columnas, valida fila por fila, guarda los hechos y decide si la carga se acepta, queda en cuarentena o se rechaza. Al aceptarla deja encolada la corrida. Las reglas de cada paso son de 02; aquí va el contrato físico.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando el paso es `leer` y la carga está `recibida`, el trabajo debe descargar el objeto, aplicar antes de leer el contenido el control de 06 RF-SEG-015.CA4 (tipo real, macros y vínculos; si falla, pasar a `rechazada` con el código de 02 RF-DAT-032.CA1 y borrar el objeto), calcular `hash` y tamaño, detectar hoja y fila de encabezado, guardar `encabezados` y `firma_encabezados`, y pasar a `validando` si hay un `mapeo_columnas` activo con la misma firma y tipo, o a `esperando_mapeo` con `mapeo_propuesto` (reglas deterministas de 02) y un aviso a quien subió.
  2. **CA2 (por evento).** Cuando el paso es `validar` y la carga está `validando`, el trabajo debe leer el archivo con el mapeo, validar cada fila con el catálogo de 02 y, si hay al menos un error bloqueante, guardar los errores (RF-BD-012.CA6), escribir `errores.csv`, pasar a `rechazada`, no insertar ningún hecho y avisar con `carga.rechazada`.
  3. **CA3 (por evento).** Cuando no hay errores bloqueantes, el trabajo debe insertar los hechos con `carga_id` y `fila_origen` (tabla temporal e `INSERT … SELECT`, RF-BD-022.CA4) y su cobertura en `carga_cobertura` (02 RF-DAT-070.CA1 y RF-DAT-071.CA1), aplicar los controles de archivo de 02 y pasar a `en_cuarentena` con `motivo_cuarentena` y el aviso `carga.en_cuarentena`, o seguir a la aceptación.
  4. **CA4 (por evento).** Cuando la carga se acepta (directo o con el paso `aceptar` tras liberarla), el trabajo debe, en una transacción: aplicar la vigencia de RF-BD-013.CA2 y CA3; aplicar los maestros del archivo (productos, proveedores, condiciones) con la conducta de 02 ante `limite_productos`; crear o actualizar las OC y recepciones externas (una recepción mayor que el saldo se registra completa con la advertencia `SOBRE_RECEPCION`, 02 RF-DAT-074.CA5); pasar a `aceptada`; actualizar `resumen_empresa`; cerrar la alerta `sin_carga` abierta (01 RF-ADM-031.CA5); avisar `carga.aceptada`; y crear la corrida `diaria` `en_cola` solo si corresponde según 03 RF-MOT-002 (no por cada carga aceptada): con `disparo = 'envio'` cuando todas las cargas del mismo `carga_archivo.envio_id` quedan en estado final (`aceptada`, `rechazada`, `en_cuarentena`, `esperando_mapeo` o `descartada`), al menos una quedó `aceptada` y la carga inicial está completa (02 RF-DAT-076, RF-DAT-081); o con `disparo = 'carga'` al liberar una carga en cuarentena (paso `aceptar`), cancelando en ambos casos la que estuviera en cola.
  5. **CA5 (por evento).** Cuando la transacción de CA4 se confirma y creó una corrida, el trabajo debe encolar `motor.ejecutar_corrida` para esa corrida.
  6. **CA6 (si no deseado).** Si el paso pedido no corresponde al estado de la carga (por ejemplo `validar` con la carga `aceptada`), entonces el trabajo debe terminar sin efecto (RF-API-018.CA4).
  7. **CA7 (si no deseado).** Si se agotan los reintentos técnicos, entonces el trabajo debe pasar la carga a `rechazada` con una fila de `carga_error` de código `ERROR_PROCESAMIENTO`, `fila` nula y `es_bloqueante = true`, avisar a quien subió con el texto "No pudimos procesar tu archivo por un problema nuestro. Súbelo de nuevo; si vuelve a pasar, te ayudamos." y registrar el error en el monitoreo.
- **Fuentes:** [ESP Recorrido] ("Abastin reconoce las columnas y el usuario confirma"; "validación con errores por fila"); [ESP Arquitectura] ("archivo con errores no se usa"); [00 §6.3]; [EXP §9.2].
- **Relacionados:** RF-BD-012; RF-BD-013; RF-API-010; 02.

#### RF-API-020 · Trabajos `motor.ejecutar_corrida` y `motor.post_corrida`

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** ejecuta el motor para una empresa y una fecha de datos, publica el resultado de una vez y, después, hace lo que depende del resultado nuevo (atrasos, indicadores, avisos). Si falla, reintenta y mantiene el último cálculo bueno.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando empieza, el trabajo debe tomar la corrida `en_cola` con `FOR UPDATE`, pasarla a `en_proceso` con `iniciada_en` y `version_motor`, y confirmar antes de calcular.
  2. **CA2 (ubicuo).** El trabajo debe leer como insumos solo las vistas de C1 (con `v_cobertura_vigente`) y C5, los maestros, el calendario y los feriados, la versión `configuracion_version` de `configuracion_motor`, las políticas vigentes en `iniciada_en`, las propuestas de origen `motor` pendientes o rechazadas de la empresa (para restar del tránsito las recepciones inferidas pendientes y no reproponer las rechazadas, 03 RF-MOT-024.CA2 y RF-MOT-150.CA2), y los `ajuste_manual` vigentes y las `regla_recurrente` activas (03 RF-MOT-120 y RF-MOT-121); en una `vista_previa`, debe leer las cargas y el estado de compras de la `foto_entrada` de la corrida vigente (03 RF-MOT-142.CA1) y aplicar encima `parametros_vista_previa`; y debe apagar la lógica de red si `red_multisucursal` es falsa.
  3. **CA3 (ubicuo).** El cálculo debe ser una función del paquete `packages/engine` que recibe tablas de Polars y devuelve tablas de Polars, sin acceso a la base ni a la red, para que los casos dorados de 03 la prueben sola.
  4. **CA4 (por evento).** Cuando el cálculo termina, el trabajo debe publicar según RF-BD-022 y, si la corrida no es `vista_previa`, encolar `motor.post_corrida`.
  5. **CA5 (si no deseado).** Si el cálculo o la publicación fallan, entonces el trabajo debe, en otra transacción, pasar la corrida a `fallida` con `error_codigo`, `error` y `terminada_en`, y, si `intento` < `motor_reintentos_max`, volverla a `en_cola` con `intento + 1` y `disparo = 'reintento'` y encolarla con la espera de 06.
  6. **CA6 (si no deseado).** Si se agotan los reintentos, entonces el trabajo debe emitir `corrida.fallida`: avisos a los usuarios de la empresa con el texto "No pudimos actualizar las sugerencias de hoy. Sigues viendo las del {fecha del último cálculo bueno}; ya estamos revisando.", una `alerta_plataforma` `corrida_fallida` y el registro en el monitoreo; `empresa.corrida_vigente_id` no debe cambiar.
  7. **CA7 (por evento).** Cuando corre `motor.post_corrida`, debe marcar los atrasos de RF-COM-020.CA2 (y el de traslados de 00 §6.2), crear los avisos `oc.atrasada` agrupados por la corrida (`agrupacion_clave` = `corrida_id`, 01 RF-PLAT-112) y una vez por línea (`atraso_notificado_en`), ejecutar las reglas recurrentes (04 RF-SUG-014), abrir y cerrar los `episodio_sugerencia` (04 RF-IND-008), calcular los indicadores de la `fecha_datos`, actualizar `resumen_empresa`, cerrar la alerta `corrida_fallida` abierta, crear los avisos `corrida.exitosa` y `propuesta.creada`, y emitir `proveedor.plazo_mayor` donde la empresa tenga `abastin_permanente`; cada paso debe ser idempotente.
  8. **CA8 (si no deseado).** Si una corrida sigue `en_proceso` más tiempo que el máximo de 06 sin un trabajo vivo, entonces la reconciliación debe tratarla como CA5 con `error_codigo = 'CORRIDA_INTERRUMPIDA'`.
- **Fuentes:** [ESP Recorrido] ("cálculo en segundo plano y aviso al terminar; si falla se conserva el último cálculo bueno"); [ESP Arquitectura] ("cálculo fallido se reintenta, conserva el último resultado bueno y alerta al fundador"); [00 §6.4]; [ESP Motor] (en el plan gratis la lógica de red está apagada; pruebas de equivalencia).
- **Relacionados:** RF-BD-022; RF-COM-020; 03; 04.

#### RF-API-021 · Trabajo `correo.enviar`

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** envía los correos de invitación, de aviso y de OC al proveedor. En la OC, el envío exitoso es lo que la pasa a `enviada`. El contenido de los correos lo definen 01 y 04; el envío técnico, 06.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando empieza, el trabajo debe leer la fila de referencia y terminar sin efecto si ya está marcada como enviada (`invitacion.correo_enviado_en` del token vigente, `notificacion.enviada_por_correo_en`, o `orden_compra.correo_estado` distinto de `pendiente`).
  2. **CA2 (por evento).** Cuando el tipo es `oc_proveedor`, el trabajo debe generar el documento de la OC en la `revision` del argumento, guardar la copia (RF-BD-024), enviarlo a `correo_para` y, en una transacción, fijar `correo_estado = 'enviado'` y `correo_enviado_en` y pasar la OC de `aprobada` a `enviada` con `fecha_envio` = el día de negocio en America/Santiago, `medio_envio = 'correo'`, `enviada_en` y `enviada_por` = quien lo pidió.
  3. **CA3 (si no deseado).** Si la OC ya no está `aprobada` o su revisión no es la del argumento, entonces el trabajo no debe enviar nada y debe fijar `correo_estado = 'fallido'` con `correo_error = 'OC_CAMBIO'` y avisar a quien lo pidió.
  4. **CA4 (ubicuo).** El trabajo debe pasar al proveedor de correo la clave `<tipo>:<referencia_id>:<revision>` como clave de idempotencia si ese proveedor la admite (proveedor: 06, sin verificar).
  5. **CA5 (si no deseado).** Si se agotan los reintentos, entonces el trabajo debe fijar `correo_estado = 'fallido'` y `correo_error` (en la OC, que queda `aprobada`), o sumar `correo_intentos` (en la notificación), y avisar en la bandeja a quien pidió el envío.
  6. **CA6 (ubicuo).** El trabajo no debe registrar el cuerpo del correo ni los adjuntos en el monitoreo; solo tipo, ids y resultado; y debe dejar cada intento en `envio_correo` (RF-BD-031.CA2). Cuando 06 informa un rebote de un correo de OC, la API debe fijar `orden_compra.correo_estado = 'rebotado'` sin cambiar el estado de la OC (04 RF-COM-011.CA6).
- **Fuentes:** [ESP Recorrido] ("correo al proveedor"); [00 §6.1] ("sistema al despachar el correo"); [00 §1.2] (correo de la OC: 04 contenido, 06 envío técnico).
- **Relacionados:** RF-API-012.CA4; 04; 06.

#### RF-API-022 · Tareas periódicas: mantención diaria y reconciliación

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una vez al día, cada empresa recibe su mantención: vencimientos, alertas, resumen del panel, purgas y borrados programados. Con mayor frecuencia, la reconciliación revisa, empresa por empresa y con el contexto de cada una, que nada quedó sin trabajo: corridas en cola, cargas a medio procesar, correos pendientes, corridas interrumpidas.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando corre `mantencion.despachar_diaria`, el trabajador debe obtener las empresas con `app.empresas_para_mantencion()` y encolar `mantencion.empresa_diaria` para cada una, con el candado de encolado por empresa y fecha.
  2. **CA2 (por evento).** Cuando corre `mantencion.empresa_diaria`, el trabajador debe pasar a `vencida` las invitaciones, propuestas y solicitudes de acceso vencidas, a `vencido` los accesos de soporte y los ajustes manuales vencidos, y a `cerrada` las conversaciones sin mensajes en `conversacion_inactividad_cierre_dias_corridos` (05 RF-ABA-100.CA5). Las reglas recurrentes no corren aquí: corren al terminar cada corrida exitosa (04 RF-SUG-014; RF-API-020.CA7).
  3. **CA3 (por evento).** Cuando corre `mantencion.empresa_diaria`, el trabajador debe evaluar la alerta `sin_carga` con `alerta_sin_carga_dias_habiles` (regla de 01), recalcular `resumen_empresa`, aplicar las purgas de §3.7.1 (RF-BD-023, RF-BD-025, la auditoría con `app.purgar_auditoria(empresa_id, …)` y el contenido de los mensajes de 05 RF-ABA-101), borrar los objetos de subidas que nunca se registraron con más de `idempotencia_vigencia_horas` y, si la empresa está `por_eliminar` con `eliminacion_programada_en` ≤ ahora, encolar `empresa.eliminar`.
  4. **CA4 (por evento).** Cuando corre `mantencion.reconciliar`, el trabajador debe obtener las empresas con `app.empresas_para_mantencion()` y, para cada empresa `activa`, abrir una transacción con su contexto (rol `sistema`, RF-BD-004.CA6) para buscar y encolar de nuevo: las corridas `en_cola` sin trabajo vivo; las cargas en `recibida` o `validando` sin trabajo vivo (paso según su estado); las notificaciones con `requiere_correo` sin enviar y `correo_intentos` bajo el máximo de 06; y las OC con `correo_estado = 'pendiente'` sin trabajo vivo. Ninguna consulta de reconciliación debe correr sin contexto de empresa ni con un rol con bypass (06 RF-SEG-005.CA3).
  5. **CA5 (por evento).** Cuando corre `mantencion.reconciliar`, el trabajador debe, en esas mismas transacciones por empresa, aplicar RF-API-020.CA8 a las corridas interrumpidas y pasar a `vencido` los accesos de soporte con `vence_en` pasado; y, fuera de ellas, llamar a `app.purgar_idempotencia()`.
  6. **CA6 (ubicuo).** "Hoy" y "ahora" de estas tareas deben calcularse en America/Santiago, la diaria corre a las 03:30 America/Santiago y la reconciliación cada `reconciliacion_frecuencia_minutos` (5) (06 RF-ARQ-007). La mantención diaria también aplica los pasos de 06 RF-ARQ-007: la retención de 06 RF-SEG-031, y la revisión de `disco_alto`, `gasto_ia_alto`, `cola_atrasada` y `respaldo_fallido`, más el latido del trabajador.
- **Fuentes:** [00 §6.6] (vencimientos del soporte); [00 §6.8] (invitación, propuesta, ajuste); [ESP Roles] (alerta de una empresa que dejó de cargar); [00 §3.4] (zona horaria); 06 RF-SEG-005.CA3 (ninguna transacción toca dos empresas) y RF-SEG-031.
- **Relacionados:** RF-BD-023; RF-BD-025; §3.7.1; RF-API-018. Pedido a 06: agregar a RF-PRU-003.CA4 una prueba de que la reconciliación con dos empresas no toca filas de una en el contexto de la otra.

#### RF-API-023 · Trabajo `empresa.eliminar`

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** borra los datos de una empresa cuyo plazo de arrepentimiento venció, por lotes y en el orden de RF-BD-030, y deja el registro mínimo.
- **Criterios de aceptación:**
  1. **CA1 (si no deseado).** Si la empresa no está `por_eliminar` o su `eliminacion_programada_en` es posterior a ahora, entonces el trabajo debe terminar sin efecto.
  2. **CA2 (por evento).** Cuando empieza, el trabajo debe anular las referencias de RF-BD-030.CA1 y llamar a `app.eliminar_datos_empresa_lote` tabla por tabla hasta que cada una devuelva 0, con el tamaño de lote de 06.
  3. **CA3 (por evento).** Cuando terminan los lotes, el trabajo debe aplicar RF-BD-030.CA2 y escribir una fila de auditoría con `empresa_id` nulo, `accion = 'empresa.eliminada'` (01 §7.1), `entidad = 'empresa'`, `entidad_id` = la empresa, `actor_tipo = 'sistema'` y el conteo de filas borradas por tabla en `detalle`; esa fila es el registro mínimo que la purga de la auditoría conserva (RF-BD-020.CA5).
  4. **CA4 (si no deseado).** Si el trabajo se corta, entonces la siguiente ejecución debe continuar desde la tabla en que quedó sin repetir ni saltar filas, porque cada lote borra solo lo que queda.
- **Fuentes:** [00 §6.7]; [ESP Arquitectura]; [LEY 21.719].
- **Relacionados:** RF-BD-030; 06.

## 4. Requisitos no funcionales propios

#### RNF-BD-001 · Esquema reproducible y sin deriva

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el esquema que describen los modelos de SQLAlchemy y el que dejan las migraciones deben ser el mismo, y debe poder rearmarse desde cero en cualquier ambiente.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** En cada cambio, CI debe crear una base vacía, aplicar `alembic upgrade head` y comparar el resultado con los modelos de SQLAlchemy 2 (`alembic check` o equivalente); cualquier diferencia debe bloquear la unión.
  2. **CA2 (ubicuo).** Los modelos de SQLAlchemy deben vivir en `apps/api/src/abasto_api/modelos/` (decisión 1 del plan de B0: la ruta es la de 06 RF-ARQ-002), un módulo por grupo de §3.4, con los mismos nombres de tablas y columnas de este capítulo.
  3. **CA3 (ubicuo).** La misma comprobación debe correr contra el ambiente de pruebas antes de cada publicación a producción.
  4. **CA4 (ubicuo).** Una prueba automática debe leer la lista de campos canónicos de 00 §5 y de la §5 de cada capítulo (01 a 06), compilada en `apps/api/pruebas/catalogo/campos_requeridos.txt` (tabla.columna, actualizada en la misma revisión que cambia un capítulo), y fallar si alguno no existe en el esquema que dejan las migraciones. La lista crece por bloque (decisión 7 del plan de B0): cada revisión que crea una tabla agrega en ella los campos de 00 §5 y de la §5 del capítulo dueño de esa tabla.
- **Fuentes:** [ESP Arquitectura] (SQLAlchemy 2, Alembic); [ESP Etapas] (se une solo con todas las pruebas en verde); [PMD §1.6].
- **Relacionados:** RF-BD-027.

#### RNF-BD-002 · Comprobaciones de catálogo de seguridad en cada cambio

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una batería de consultas al catálogo de Postgres verifica que las reglas físicas de aislamiento se cumplen en todas las tablas, incluidas las que agregue un agente en paralelo. 06 la ejecuta como parte de las pruebas de aislamiento que bloquean la publicación.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** CI debe ejecutar, después de `alembic upgrade head` y en cada cambio, comprobaciones que fallen si: una tabla con `empresa_id` no tiene RLS activada y forzada (`relrowsecurity` y `relforcerowsecurity`) o le falta una política del patrón (RF-BD-005.CA1); una tabla de §3.3.5 con S, H, U, Uc, Ns, Pl, Pl-L o Pu no tiene esa política; una tabla sin `empresa_id` del esquema `abasto` no figura en `infra/sql/tablas_plataforma.txt`; una clave foránea entre tablas con [T] no incluye `empresa_id` (RF-BD-008.CA1).
  2. **CA2 (ubicuo).** Las comprobaciones también deben fallar si: existe una función `SECURITY DEFINER` fuera de §3.3.4, sin `search_path` fijo o con un dueño distinto de `abasto_puerta`; un rol en ejecución tiene `BYPASSRLS`, es dueño de un objeto o tiene un privilegio fuera de la matriz de grants; `abasto_puerta` tiene `LOGIN` o es dueño de una tabla; `anon` o `authenticated` tienen algún privilegio sobre los esquemas de Abasto; una vista de `abasto` no tiene `security_invoker`.
  3. **CA3 (ubicuo).** Las comprobaciones también deben fallar ante las reglas de nombres y tipos de RF-BD-001 (CA1, CA3 y CA8).
  4. **CA4 (si no deseado).** Si alguna comprobación falla, entonces CI debe bloquear la unión y la publicación, igual que una prueba de aislamiento fallida (06).
- **Fuentes:** [ESP Arquitectura] ("pruebas automáticas de aislamiento en cada cambio que bloquean la publicación"); [ESP Etapas] (agentes en paralelo).
- **Relacionados:** RF-BD-003 a RF-BD-008; 06 (pruebas de aislamiento con datos y puertas de publicación).

#### RNF-API-001 · Contrato OpenAPI estable dentro de v1

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el contrato de la API se guarda en el repositorio y se compara en cada cambio, para que la web y las pruebas no se rompan sin aviso, y para que los agentes en paralelo no choquen al cambiar rutas.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El repositorio debe guardar el OpenAPI generado en `apps/api/openapi.json`, y CI debe fallar si el generado en la rama difiere del guardado.
  2. **CA2 (si no deseado).** Si un cambio quita una ruta o un campo de respuesta, cambia un tipo, vuelve obligatorio un campo de entrada o quita un valor de una enumeración de respuesta en `/api/v1/`, entonces CI debe bloquear la unión; esos cambios exigen `/api/v2/`.
  3. **CA3 (ubicuo).** Los tipos TypeScript de `apps/web` para la API deben generarse desde ese OpenAPI conservando snake_case (00 §3.1), y CI debe fallar si están desactualizados.
- **Fuentes:** [00 §3.1] (TypeScript conserva los campos de la API sin capa de conversión); [ESP Etapas] (3 a 5 agentes en paralelo; revisión independiente).
- **Relacionados:** RF-API-001.

## 5. Datos que usa y produce

**Entidades de 00 §5 que este capítulo modela físicamente (todas):** `empresa`, `sucursal`, `usuario`, `preferencia_aviso`, `membresia`, `membresia_sucursal`, `invitacion`, `plan`, `plan_asignado`, `solicitud_plan_pago`, `acceso_soporte`, `auditoria`, `notificacion`, `alerta_plataforma`, `configuracion_plataforma`, `resumen_empresa`, `envio_correo`, `respaldo_ejecucion`, `incidente_seguridad`, `producto`, `producto_equivalencia`, `proveedor`, `producto_proveedor`, `calendario`, `feriado`, `dia_especial`, `dia_pedido_proveedor`, `ruta_traslado`, `sucursal_alias`, `cliente_relacionado`, `carga_archivo`, `carga_cobertura`, `carga_error`, `mapeo_columnas`, `mapeo_documento`, `foto_stock`, `venta`, `comprometido`, `orden_compra`, `orden_compra_linea`, `recepcion`, `recepcion_linea`, `traslado`, `traslado_linea`, `configuracion_motor`, `politica_asignada`, `clasificacion`, `plazo_medido`, `corrida_motor`, `resultado_motor`, `resultado_traslado`, `ajuste_manual`, `regla_recurrente`, `conversacion`, `mensaje`, `propuesta`, `consumo_ia`, `linea_base`, `indicador`. También las entidades nuevas de los capítulos dueños que 00 todavía no lista: `onboarding`, `pregunta_caso` y `evaluacion_abastin` (05 §5.2) y `episodio_sugerencia` (04 §5.4).

**Entidades nuevas de este capítulo** (para que el editor las agregue a 00 §5; las tablas técnicas `clave_idempotencia`, `correlativo` y `transicion_permitida` ya están en 00 §5):

| Entidad | Propósito | empresa_id | Dueño del significado |
|---|---|---|---|
| `resultado_motor_explicacion` | Explicación paso a paso (C3) de cada fila de `resultado_motor`, en tabla aparte por tamaño y conservación | Sí | 03 |
| `linea_base_panel` | Panel fijo y lista de costos constantes de una línea base | Sí | 04 |
| `exportacion` | Exportación a Excel de una lista, generada en segundo plano (7 días) | Sí | 04 (qué se exporta), 06 (retención) |
| `solicitud_privacidad` | Solicitud de un titular de datos que atiende el fundador (06 RF-SEG-029.CA5) | Ref opcional | 06 |

**Campos nuevos o cambiados en entidades canónicas** (además de los "campos clave" de 00 §5 y de los de las §5 de 01 a 06, que este capítulo ya modela):

| Entidad | Campos | Para quién |
|---|---|---|
| `empresa` | `eliminacion_pedida_por_tipo`; `motivo_suspension_texto` solo para el super-admin; el estado del onboarding sale a `onboarding` | 01, 05 |
| `usuario` | `auth_user_id`; la fila se anonimiza y no se borra en la baja (RF-BD-030.CA4) | 01, 06 |
| `membresia` | `invitacion_id`, `desactivada_en`; sin preferencias de aviso | 01 |
| `invitacion` | `membresia_id` | 01 |
| `plan` | `onboarding_conversacional` (función de 05); una fila por versión (único `(codigo, vigente_desde)`) | 01, 05 |
| `solicitud_plan_pago` | `notas_cliente` (las del Administrador, 01 RF-PLAT-070.CA1), separadas de `notas` (internas); `motivo_descarte_texto` | 00, 01 |
| `acceso_soporte` | Trigger `app.validar_autorizacion_soporte` | 01, 06 |
| `notificacion` | `correo_intentos` | 01 |
| `alerta_plataforma` | Unicidad `NULLS NOT DISTINCT` | 01, 06 |
| `producto` | `codigo_normalizado` generado | 02 |
| `carga_archivo` | `sucursales_en_archivo`, `tamano_bytes`, `encabezados`, `firma_encabezados`, `mapeo_propuesto`, `filas_con_error`, `filas_con_advertencia`, `errores_por_codigo`, `reemplazada_por_carga_id`, `reemplazada_en`, `intento`, `archivo_purgado_en` | 02 |
| `carga_cobertura` | `tipo_hecho` (`venta`, `foto_stock`, `comprometido`) | 02 |
| `venta`, `foto_stock`, `comprometido` | `fila_origen`, `reemplazada_por_carga_id`; en `venta`, `venta_especial_confirmada_por` y `_en`; en `foto_stock`, `es_negativo` y `costo_unitario_clp` | 02, 03 |
| `orden_compra` | `carga_id`, `enviada_por`, `correo_enviado_en`, `correo_error`, `cerrada_en`, `anulada_en`; `correo_estado` con `rebotado` | 04 |
| `orden_compra_linea` | `producto_proveedor_id`, `codigo_proveedor`, `unidad_compra`, `monto_linea_clp`, `cantidad_confirmada`, `saldo`, `atraso_notificado_en`, `ajuste_manual_id` | 04 |
| `recepcion` | `numero_documento`, `carga_id`, `motivo_correccion` | 04 |
| `traslado` | `enviado_por`, `enviado_en`, `recibido_por`, `recibido_en`, `notas` | 04 |
| `traslado_linea` | `resultado_traslado_id` | 04 |
| `configuracion_motor` | `esquema_parametros`, `revierte_a`, `hash` | 03 |
| `politica_asignada` | `vigente_hasta`, `reemplaza_a_id`, `cerrada_por`; `modo` anulable y `motivo` obligatorio | 03 |
| `clasificacion` | `meses_con_venta_3/6/12` (`m3`, `m6`, `m12` de 03), `clase_valor_candidata`, `meses_repetida_valor`, `patron_demanda_candidato`, `meses_repetido_patron`, `corrida_id` | 03 |
| `plazo_medido` | `plazo_vigente_dias_habiles` | 03 |
| `corrida_motor` | `configuracion_motor_id`, `parametros_vista_previa`, `disparo`, `carga_id`, `resumen`, `filas_resultado`, `error_codigo`, `en_cola_en`, `publicada_en`, `resultados_purgados_en`, `explicaciones_purgadas_en` | 03 |
| `resultado_motor` (C2) | `politica_asignada_id`, `unidad_compra`, `factor_compra`, `transito_a_tiempo`, `es_riesgo_quiebre`, `exceso`, `monto_exceso_clp`, `semaforo_motivos` (pedidos a 03 para RF-MOT-130) | 03, 04 |
| `resultado_traslado` | `tipo`, `costo_estimado_clp` | 03, 04 |
| `ajuste_manual` | `resultado_motor_id`, `reemplazado_por_id`, `cerrado_en`; sin unicidad por par | 04 |
| `regla_recurrente` | `ultima_ejecucion_en`; `fecha_fin` obligatoria | 04 |
| `conversacion` | `carga_id`, `ultima_actividad_en` | 05 |
| `mensaje` | `datos` (incluye `herramienta_entrada` de 05), `mensaje_cliente_id` | 05 |
| `propuesta` | `corrida_id`, `resumen`, `clave_dedup`, `sucursal_id`, `resultado` | 05 |
| `consumo_ia` | `id_solicitud_proveedor` | 05 |
| `linea_base` | `notas` (el panel y la lista de costos pasan a `linea_base_panel`) | 04 |
| `indicador` | `periodo_tipo`, `unidad`, `linea_base_id`, `calculado_en` | 04 |
| `auditoria` | `detalle`, `traza_id`, `canal` | 06 |

**Claves nuevas de configuración** (nivel P): las de la tabla única de 06 RF-SEG-031 (00 §8.7), que §3.7.1 aplica al modelo físico, más `api_pagina_defecto`, `api_pagina_max`, `idempotencia_vigencia_horas` y `actividad_resolucion_minutos` (alta pedida en 00 §8.6).

## 6. Interfaces

**Define y publica:**

| Para | Qué | ID |
|---|---|---|
| Todos | Modelo físico, patrón RLS (activada y forzada) y funciones de contexto | RF-BD-001 a RF-BD-031 |
| 03 | Vistas del contrato C1 (`v_venta_vigente`, `v_foto_stock_vigente`, `v_comprometido_vigente`, `v_cobertura_vigente`) y C5 (`v_oc_linea_en_transito`, `v_traslado_en_transito`, `v_producto_ya_en_borrador`); tablas de salida de C2 y C3 | RF-BD-013, RF-BD-015, RF-BD-016 |
| 01, 02, 03, 04, 05 | Contrato de la API (rutas, roles, límites, errores, paginación, idempotencia, revisión) | RF-API-001 a RF-API-017 |
| 02, 03, 04, 06 | Contrato de los trabajos en cola, con los nombres que 06 RF-ARQ-007 cita | RF-API-018 a RF-API-023 |
| 06 | Comprobaciones de catálogo para las pruebas de aislamiento; correspondencia física de las claves de la tabla única de RF-SEG-031 | RNF-BD-002; §3.7.1 |
| 08 | Reglas de migración para el trabajo en paralelo (una cabeza, reversible, contrato OpenAPI) | RF-BD-027, RF-BD-028, RNF-API-001 |

**Consume** (y lo que queda por reconciliar con cada dueño):

| De | Qué necesita este capítulo | Estado |
|---|---|---|
| 01 | Detalle de permisos por ruta (§3.5); regla de conteo de los límites; versiones de plan; bajada a Gratis; preferencias de aviso por usuario; códigos de error de §6.1; acciones auditadas de §7.1 | Aplicados en esta versión; los nombres de error que difieren se piden a 01 (§10.2) |
| 02 | Campos canónicos por tipo de archivo; catálogo de errores y advertencias de carga; normalización de encabezados para `firma_encabezados`; formatos de RF-DAT-032; vigencia por cobertura de RF-DAT-070 y RF-DAT-071; retención de RF-DAT-130; permisos de RF-DAT-140; contenido de las plantillas y de los feriados | Aplicados en esta versión |
| 03 | Campos de C2 de RF-MOT-130 y forma de C3 de RF-MOT-133; códigos de motivos, banderas y `redondeo_aplicado`; esquema de `parametros` y de `parametros_vista_previa`; tipos de propuesta del motor y su `clave_dedup`; contenido de la comparación de vista previa; función de relleno (RF-MOT-105) | Campos de 03 modelados; los que agrega 07 se piden a 03 (§10.2) |
| 04 | Catálogos de motivos de §3.0; esquema de `filtros` de reglas recurrentes; contenido de PDF, Excel y correo de la OC; reglas de RF-SUG-002 para el resumen; códigos de indicadores; `episodio_sugerencia` | Aplicados en esta versión |
| 05 | Catálogo de herramientas y de tipos de propuesta de Abastin; valores de `consumo_ia.funcion`; disponibilidad por plan (RF-ABA-003); esquema de `onboarding.respuestas` y de `mensaje.datos`; precios de modelos | Aplicados en esta versión |
| 06 | Token de la web a la API (RF-ARQ-005) y gancho del segundo factor (RF-SEG-011); tiempos (vigencia de URL firmadas, esperas de reintento, hora de la diaria, frecuencia de la reconciliación, tamaño de lotes, `lock_timeout`, máximo de una corrida); conexión del trabajador (Procrastinate necesita una conexión que admita `LISTEN`, sin verificar con el pooler de Supabase); proveedor de correo; tecnología del almacenamiento y de sus URL firmadas; roles con bypass fuera de la aplicación | Referenciados por ID de capítulo; sin número propio aquí. Los nombres de esquemas y roles quedaron conciliados con 06 en 00 §3.1 (`abasto`, `app`, `better_auth`, `procrastinate`; `abasto_api` y `abasto_worker`, sin `abasto_app`) |

## 7. Auditoría y avisos

- **Mecanismo:** la tabla `auditoria` (RF-BD-021) es la forma física del registro que define 06. Cada capítulo lista sus acciones auditadas con la forma `<entidad>.<hecho>` en participio (00 §3.1, 01 §7.1); las rutas de §3.12 que cambian estado escriben su fila en la misma transacción.
- **Acciones auditadas propias de este capítulo:** `usuario.super_admin_otorgado` (RF-BD-026.CA6, nombre de 01), `mantencion.migracion_datos` (RF-BD-028.CA3), `mantencion.<script>` (RF-BD-021.CA7), `empresa.eliminada` (RF-API-023.CA3, nombre de 01), `conversacion.leida_por_soporte` (RF-API-015, regla de 05 RF-ABA-100.CA4) y `exportacion.generada` (RF-API-017.CA5, nombre de 06).
- **Eventos:** este capítulo no define eventos de dominio. Da el soporte físico de los de 00 §10.3: `notificacion` (bandeja y correo, con `preferencia_aviso`), `alerta_plataforma` (super-admin) y los trabajos que los entregan (RF-API-020.CA6 y CA7, RF-API-021, RF-API-022).

## 8. Decisiones abiertas y propuestas

### 8.1 Decisiones para el fundador

Cada requisito ya está escrito con el valor recomendado; si eliges otro, se cambia solo el valor en `configuracion_plataforma` o la regla citada. Los plazos de conservación ya no se preguntan aquí: son la pregunta 10 de 06 §11, sobre la tabla única de 06 RF-SEG-031 (las preguntas 1 y 2 de la versión anterior quedaron retiradas).

| # | Pregunta | Recomendación (valor que usa el capítulo) | Por qué | Dónde |
|---|---|---|---|---|
| 3 | ¿Guardamos quién es el cliente final de cada venta? | No: solo un seudónimo que no se puede leer (permite ver si un cliente concentra la venta, pero no saber quién es) | Ley 21.719: datos personales mínimos. Para reconocer una venta especial basta el número de documento | RF-BD-012.CA5 |
| 4 | Pendiente del fundador (01 §11 pregunta 14) ¿Pueden existir dos empresas con el mismo RUT en Abasto? | Sí, no se bloquea; el panel marca el RUT repetido | Lo recomienda 01 en RF-PLAT-011.CA7 y RF-ADM-002.CA1; lo decide el fundador | `empresa.rut` |

### 8.2 Propuestas técnicas (estado de la conciliación)

Estado al 01-11-2026: el editor jefe concilió estas propuestas en 00 versión 2 y en los capítulos dueños; quedan como registro de por qué el modelo físico es así.

| # | Propuesta | Valor o forma | A quién |
|---|---|---|---|
| 1 | Claves nuevas para 00 §8 (nivel P, en `configuracion_plataforma`) | Las de la tabla única de 06 RF-SEG-031 (`retencion_archivo_original_dias_corridos` 90, que reemplaza a `archivo_retencion_dias_corridos` de 06; `retencion_archivo_rechazado_dias_corridos` 30; `retencion_hechos_meses` 36, que reemplaza a `hechos_retencion_meses` de 06; `retencion_resultado_dias_corridos` 90 y `retencion_explicacion_dias_corridos` 35, que reemplazan a `resultado_retencion_dias_corridos` 60 y `resultado_explicacion_retencion_dias_corridos` 14 de 06; `retencion_foto_mensual_meses` 25; `retencion_corrida_auxiliar_dias_corridos` 7; `retencion_clasificacion_meses` 24; `retencion_auditoria_meses` 24, que reemplaza a `auditoria_retencion_meses` de 06; `retencion_envio_correo_meses` 12; `retencion_trabajo_cola_dias_corridos` 30); `api_pagina_defecto` 50; `api_pagina_max` 500; `idempotencia_vigencia_horas` 24; `actividad_resolucion_minutos` 15 | Editor jefe; 02; 06 |
| 2 | Entidades nuevas de §5 | `resultado_motor_explicacion`, `linea_base_panel`, `exportacion`, `solicitud_privacidad`; y las de los dueños que 00 aún no lista: `onboarding`, `pregunta_caso`, `evaluacion_abastin` (05), `episodio_sugerencia` (04) | Editor jefe |
| 3 | Función de plan `onboarding_conversacional` (Gratis sí, Pago no), definida por 05 RF-ABA-003 | Columna en `plan`; agregarla a 01 RF-PLAT-060.CA1 y a su siembra (CA3) | 01 |
| 4 | Campos que 07 agrega a C2 sobre los de 03 RF-MOT-130 | `politica_asignada_id`, `unidad_compra`, `factor_compra`, `transito_a_tiempo`, `semaforo_motivos[]`, `es_riesgo_quiebre` y `exceso` / `monto_exceso_clp` (reglas de 04 RF-SUG-002.CA3 y RF-IND-005.CA1); nombre `parametros_vista_previa` en lugar de `parametros_propuestos` | 03; 04; editor jefe (00 §10.2 C2 y C3) |
| 5 | `better_auth.invitation` sin uso: las invitaciones las maneja `abasto.invitacion` y las rutas mutantes de organizaciones de Better Auth quedan bloqueadas | RF-BD-026.CA5 | 01, 06 |
| 6 | Comprobación del `sid` del token de 06 RF-ARQ-005 con la función de puerta `app.sesion_vigente`, y columna del instante del segundo factor en `better_auth.session` | RF-API-002.CA1; §3.3.4 | 06 |
| 7 | Modo soporte con el encabezado `X-Abasto-Acceso-Soporte` | RF-API-002.CA3 | 01, 06 |
| 8 | Subida de archivos en dos pasos con URL firmada | RF-API-010 | 02, 06 |
| 9 | Rol `abasto_puerta` (`NOLOGIN`, `BYPASSRLS`) como dueño de las funciones de puerta, necesario porque las tablas tienen RLS forzada | RF-BD-003.CA2 | 06 |
| 10 | Un nombre por código de error: `LIMITE_PLAN_EXCEDIDO` (no `LIMITE_PLAN`), `CONFLICTO_UNICIDAD` (no `CODIGO_DUPLICADO`), `SEGUNDO_FACTOR_REQUERIDO`, `EMPRESA_POR_ELIMINAR` aparte de `EMPRESA_SUSPENDIDA` | RF-API-003 | 01; 06 |
| 11 | Excepción a la vista previa obligatoria para `comprometido_fuente` (02 RF-DAT-110) [PROPUESTA] | `PUT /api/v1/comprometido_fuente` | 02, 03 |
| 12 | Usuarios sin otra membresía se dan de baja como en 01 RF-PLAT-008 (anonimizados, con su `id`) al eliminar la empresa | RF-BD-030.CA4 | 06 |
| 13 | Comandos de servidor con el rol `abasto_migraciones` (otorgar super-admin, migraciones de datos) | RF-BD-026.CA6; RF-BD-028.CA3 | 06 |
| 14 | Nombres canónicos que no siguen la regla de tipos de 00 §3.1: `plan_asignado.desde` y `hasta` son instantes; `regla_recurrente.proxima_ejecucion` es fecha; `consumo_ia.instante` es instante. Se conservan tal cual | §3.4 | Editor jefe |
| 15 | `costo_variable_clp` de `ruta_traslado` por unidad base trasladada | §3.4.2 | 03 |
| 16 | OpenAPI no publicado en producción | RF-API-001.CA6 | 06 |
| 17 | C3 y decisión 14.1, B1 Tarea 14: la lista cerrada de rutas de Better Auth no incluye `twoFactor` (B10) ni `/token` ni `/verify-password` (solo del servidor de la web) | RF-BD-026.CA5 | 06 |

## 9. Trazabilidad

| Decisión del fundador | IDs que la cumplen |
|---|---|
| Multiempresa desde el día 1; repositorio e infraestructura nuevos [ESP Producto] | RF-BD-001, RF-BD-004, RF-BD-005, RF-BD-008 |
| Enfoque A: una base compartida con RLS por `empresa_id`; usuario de base sin bypass; pruebas de aislamiento que bloquean [ESP Arquitectura] | RF-BD-003, RF-BD-005 (RLS forzada), RF-BD-006, RF-BD-007, RNF-BD-002 |
| Login con Better Auth (organizaciones, admin, 2FA); 2FA obligatoria de administradores y del super-admin [ESP Arquitectura]; [ESP Roles] | RF-BD-026, RF-API-002 (token de 06 con `mfa`, CA1, CA4 y CA5) |
| Super-admin: panel con resúmenes, sin datos comerciales; soporte autorizado y registrado [ESP Roles] | RF-BD-004.CA4, RF-BD-006, RF-BD-019, RF-API-002.CA3, RF-API-016, RF-BD-021.CA4, `app.soporte_vigente` (§3.2) |
| Roles por empresa; Encargado solo sus sucursales [ESP Roles] | RF-BD-004.CA5, RF-BD-005.CA4, RF-API-007.CA4 |
| Planes, límites y precios como configuración; conserva datos al pasar a Pago [ESP Planes] | RF-BD-010 (`plan` versionado, `plan_asignado`), RF-BD-020, RF-API-007, RF-API-016.CA3 y CA5 |
| Solicitud de plan de pago con agenda externa y seguimiento [ESP Planes] | RF-BD-010 (`solicitud_plan_pago`), RF-API-008, RF-API-016 |
| Carga diaria de Excel/CSV, reconocimiento de columnas, errores por fila, cálculo en segundo plano [ESP Recorrido] | RF-BD-012, RF-BD-013, RF-API-010, RF-API-019 |
| Sugerencias con explicación y modelo por producto; ajuste manual con motivo [ESP Recorrido] | RF-BD-016, RF-BD-022, RF-API-011 |
| OC por proveedor, aprobación, PDF, Excel o correo, recepción total o parcial [ESP Recorrido] | RF-BD-014, RF-BD-015, RF-API-012, RF-API-017, RF-API-021 |
| Traslados con documento propio (Pago) [ESP Recorrido] | RF-BD-014, RF-API-013 |
| Configuración versionada; política explícita por producto; línea base congelada y 7 indicadores [ESP Motor] | RF-BD-016, RF-BD-018, RF-BD-020, RF-API-014 |
| Cálculo fallido se reintenta y conserva el último resultado bueno [ESP Arquitectura] | RF-BD-022, RF-API-020 |
| Abastin desde el servidor, empresa fijada antes del modelo, sin SQL libre, consumo con tope [ESP Arquitectura] | RF-BD-017, RF-API-002.CA7, RF-API-015 |
| Auditoría, Ley 21.719, borrado a pedido [ESP Arquitectura] | RF-BD-012.CA5, RF-BD-021, RF-BD-023, RF-BD-025, §3.7.1, RF-BD-030, RF-BD-031, RF-API-023 |
| FastAPI, SQLAlchemy 2, Pydantic v2, Alembic, Procrastinate, Polars, almacenamiento privado [ESP Arquitectura] | RF-API-001, RF-API-018, RF-BD-024, RF-BD-027, RNF-BD-001 |
| Agentes en paralelo, unión con pruebas en verde, ambientes [ESP Etapas] | RF-BD-027, RF-BD-028, RNF-API-001 |
| Etapas 2 a 4 [ESP Etapas] | RF-BD-040 a RF-BD-044, RF-API-040 a RF-API-042 |

## 10. Etapas posteriores

#### RF-BD-040 · Tablas de conectores automáticos

- **Etapa:** 2 · **Plan:** Pago
- **Descripción:** guarda la configuración de cada conector (genérico de carpeta o correo; después Bsale y Defontana) y cada ejecución, sin guardar secretos en la base: solo una referencia al gestor de secretos.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe crear `conector` ([T]: `tipo` (`generico_carpeta`, `generico_correo`, `bsale`, `defontana`), `estado`, `configuracion` jsonb sin secretos, `secreto_ref`, `ultima_sincronizacion_en`) y `conector_ejecucion` ([T]: `conector_id`, `estado`, `inicio_en`, `fin_en`, `cargas_creadas`, `error_codigo`) y `conector_remitente` ([T]: `conector_id`, `correo`, `agregado_por`, `agregado_en`, `verificado_en` (instante en que un Administrador liberó su primera carga; nulo mientras no la libere), 02 RF-DAT-200.CA1 y CA5), con el patrón E y Sp.
  2. **CA2 (ubicuo).** La migración debe ampliar `carga_archivo.origen` a `conector` y permitir `subida_por` nulo solo en ese origen.
- **Fuentes:** [ESP Etapas] (etapa 2: conector genérico, después Bsale y Defontana); [00 §7.1].

#### RF-API-040 · Rutas y trabajo de conectores

- **Etapa:** 2 · **Plan:** Pago
- **Descripción:** rutas para configurar y probar un conector y un trabajo `conectores.sincronizar` que crea cargas como si las hubiera subido una persona, con el mismo procesamiento de RF-API-019.
- **Criterios de aceptación:**
  1. **CA1 (opcional).** Donde la empresa tenga `conectores`, la API debe exponer `GET`, `POST`, `PATCH` y `POST /{id}/probar` en `/api/v1/conectores` para A y S-E; si no, 403 `FUNCION_NO_HABILITADA`.
  2. **CA2 (por evento).** Cuando corre `conectores.sincronizar`, el trabajador debe crear cada archivo recibido como `carga_archivo` con `origen = 'conector'` y encolar `cargas.procesar`.
- **Fuentes:** [ESP Etapas]; [ESP Planes].

#### RF-BD-041 · Vínculo de canales de mensajería

- **Etapa:** 3 · **Plan:** Pago
- **Descripción:** une un número de WhatsApp o una cuenta de Teams verificada con un usuario y su empresa, para resolver C7 antes de procesar cualquier mensaje entrante.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe crear `canal_vinculo` ([T]: `usuario_id`, `canal`, `identificador_externo` único por canal, `verificado_en`, `codigo_verificacion_hash`, `vence_en`) y ampliar `conversacion.canal` y `auditoria.canal` a `whatsapp` y `teams`.
  2. **CA2 (si no deseado).** Si llega un mensaje de un identificador no verificado, entonces Abasto no debe ejecutar ninguna herramienta y debe responder solo con las instrucciones de vinculación.
- **Fuentes:** [ESP Etapas] (etapa 3: WhatsApp y después Teams); [PMD §3.1] (canal y vínculo de usuario).

#### RF-API-041 · Webhooks de canales

- **Etapa:** 3 · **Plan:** Pago
- **Descripción:** recibe los mensajes de WhatsApp y Teams, comprueba su firma, evita procesarlos dos veces por su id externo y los entrega a Abastin con el contexto del usuario vinculado; aprobar una OC por esta vía exige la misma confirmación y los mismos controles que en la web.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando llega un webhook, la API debe validar la firma del proveedor, guardar el id externo del mensaje con unicidad y encolar `canales.procesar_mensaje`; un id repetido debe responder 200 sin efecto.
  2. **CA2 (ubicuo).** La aprobación de una OC desde un canal debe llamar a `POST /api/v1/ordenes_compra/{id}/aprobar` con la revisión mostrada, después de que el Administrador presione el botón y escriba un código vigente de su aplicación de segundo factor (TOTP), o confirme en la web (05 RF-ABA-130.CA4). El servidor valida el código sin pasarlo al modelo ni guardarlo en `mensaje`, y la auditoría registra el canal.
- **Fuentes:** [ESP Etapas] (aprobar órdenes con confirmación); [ESP Arquitectura].

#### RF-BD-042 · Tablas de cobro en línea y factura electrónica

- **Etapa:** 4 · **Plan:** Pago
- **Descripción:** registra cada cobro del plan de pago y su factura, con el id del proveedor de pago, sin guardar datos de tarjetas.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe crear `cobro` ([T]: `plan_asignado_id`, `periodo`, `monto_clp`, `monto_con_iva_clp`, `estado`, `proveedor_pago`, `referencia_externa` única) y `factura` ([T]: `cobro_id`, `folio`, `fecha_emision`, `estado_sii`, `ruta_almacenamiento`), y habilitar `plan_asignado.forma_cobro = 'en_linea'`.
  2. **CA2 (ubicuo).** Ninguna tabla debe guardar números de tarjeta ni datos de pago distintos del id del proveedor.
- **Fuentes:** [ESP Planes] (cobro en línea en la etapa 4); [ESP Etapas] (Flow.cl o Mercado Pago y factura electrónica).

#### RF-API-042 · Webhooks de cobro

- **Etapa:** 4 · **Plan:** Pago
- **Descripción:** recibe las confirmaciones del proveedor de pago y actualiza el cobro de forma idempotente.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando llega una confirmación de pago, la API debe validar su firma y aplicar el cambio de estado del `cobro` una sola vez por `referencia_externa`.
- **Fuentes:** [ESP Etapas].

#### RF-BD-043 · Campos para las mejoras del motor

- **Etapa:** 4 · **Plan:** Ambos
- **Descripción:** agrega, con migraciones de expansión (RF-BD-028), los datos que piden las mejoras del motor: kits con lista de materiales, descuentos por volumen, tope de presupuesto, desempeño de proveedores y exportación de mínimos y máximos. La variabilidad del plazo (`plazo_medido.sigma_dias_habiles`), la vida útil (`producto.vida_util_dias_corridos`) y la marca de kit (`producto.es_kit_virtual`) ya se guardan desde la etapa 1.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Cada mejora debe agregar sus columnas y tablas nuevas sin cambiar el significado de las de la etapa 1 (por ejemplo `producto_componente`, `producto_proveedor_tramo_precio`, `presupuesto_compra`), con su política RLS en la misma revisión.
- **Fuentes:** [ESP Etapas] (etapa 4: mejoras del motor); [EXP §4.9]; [EXP §7.9]; [EXP §7.12]; [EXP §9.13]; [EXP §9.15].

#### RF-BD-044 · Partición de las tablas de mayor volumen

- **Etapa:** 4 · **Plan:** Ambos
- **Descripción:** si las mediciones de capacidad de 06 lo piden antes, `venta`, `foto_stock` y `resultado_motor` se parten por mes de fecha, sin cambiar la API.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La partición debe hacerse con una migración de expansión y contracción (RF-BD-028), conservar las políticas RLS en la tabla padre y no cambiar ninguna ruta ni vista.
- **Fuentes:** [EXP §3.11] (guardar diario); [PMD §6.4].
