# Modelo de datos canónico para el SaaS multi-empresa

Insumo para el documento de requerimientos funcionales del SaaS de compras para pymes
con varias ubicaciones. Se construye a partir de la lectura del prototipo académico
anterior (dos repositorios) y propone el modelo nuevo.

Convenciones de este documento:

- **[HOY]** describe lo que el prototipo hace. Cada afirmación termina con la cita
  `(A:ruta:línea)` o `(B:ruta:línea)` para que un revisor la compruebe en el código.
  `A:` es la plataforma web (FastAPI + SQLAlchemy + Next.js); `B:` es el motor de
  cálculo en Python/Polars. Las rutas se citan tal cual existen en el prototipo;
  algunas llevan nombres propios en el nombre del archivo, pero el texto de este
  documento se mantiene genérico.
- **[MEJORA]** es una propuesta para el SaaS nuevo. No es un hecho: hay que
  confirmarla en el documento de requerimientos.
- Vocabulario: *empresa* (tenant, el cliente del SaaS), *ubicación* (sucursal,
  tienda, bodega central), *CD* (bodega central / centro de distribución),
  *proveedor*, *ERP* (sistema del cliente de donde salen ventas, stock y órdenes de
  compra), *lista de precios del proveedor*, *marca*, *corrida* (una ejecución del
  motor de sugerido), *sugerido* (la cantidad a comprar que propone el motor para un
  producto en una ubicación).

---

## 1. Diagnóstico [HOY] del esquema del prototipo

El prototipo tiene 44 tablas registradas en la plataforma (A:apps/api/src/models/__init__.py:2-37)
y un motor que produce un archivo plano con ~70 columnas que la plataforma carga
reemplazando la tabla `sugerido` completa (B:apps/api/src/motor/pipeline.py:422-489;
A:apps/api/src/services/excel_loader.py:458-463). Funcionó para una empresa; para un
SaaS multi-empresa presenta los problemas siguientes.

### 1.1 `tenant_id` es texto con valor por defecto, sin clave foránea

- Todas las tablas de negocio llevan `tenant_id: String, nullable=False, default="<empresa>"`
  (A:apps/api/src/models/sugerido.py:17; A:apps/api/src/models/dim_producto.py:12;
  A:apps/api/src/models/auditoria.py:27). No existe una tabla `empresa` o `tenant` a la
  que apunte (A:apps/api/src/models/__init__.py:2-37 no la lista).
- El valor viene de una variable de configuración global `default_tenant_id`
  (A:apps/api/src/config.py:27) y las cargas lo inyectan en cada fila
  (A:apps/api/src/services/excel_loader.py:383,394; A:apps/api/src/services/stock_loader.py:60;
  A:apps/api/src/services/ventas_loader.py:66). Es decir: el aislamiento por empresa
  depende de que el código acuerde de filtrar, no de la base.
- Consecuencia: con un `default` cualquier INSERT que olvide el tenant cae en la
  empresa por defecto; nada impide mezclar datos.

### 1.2 Una sola clave foránea en 44 tablas

- La única `ForeignKey` declarada es `requerimiento_linea.requerimiento_id ->
  requerimiento.id` (A:apps/api/src/models/requerimiento.py:81-83).
- El resto de las relaciones son texto sin FK: `ic_evidencia.item_id`
  (A:apps/api/src/models/inventario_ciclico.py:85), `sugerencia_manual.recurrente_id`
  (A:apps/api/src/models/sugerencia_manual.py:58), `sugerido.sucursal_id` y
  `sugerido.producto` (A:apps/api/src/models/sugerido.py:23,25), `linea_pedida.n_oc`
  (A:apps/api/src/models/linea_pedida.py:40).
- Las ubicaciones se referencian por **nombre** y no por identificador: el motor fija el
  CD como una cadena de texto constante con su nombre (B:apps/api/src/motor/parametros.py:11) y la
  plataforma tiene que traducir nombres a ids con consultas auxiliares
  (A:apps/api/src/services/compras_service.py:52-62) y comparar "normalizando"
  tildes y mayúsculas (A:apps/api/src/services/transito_service.py:151-154).

### 1.3 Claves primarias globales (no por empresa)

- `usuario.email` es la PK (A:apps/api/src/models/usuario.py:17): un correo no puede
  pertenecer a dos empresas.
- `dim_producto.producto` es la PK (A:apps/api/src/models/dim_producto.py:11) y
  `dim_sucursal.sucursal_id` es la PK (A:apps/api/src/models/dim_sucursal.py:11): dos
  empresas con el mismo código de producto o de sucursal chocarían.
- `ic_rol.email` es PK (A:apps/api/src/models/inventario_ciclico.py:103) y
  `post_venta_meta.tenant_id` es PK (B:apps/api/src/models/post_venta.py:34), lo que
  limita a una configuración por empresa sin versiones.
- Donde sí hay unicidad por empresa se hizo con índices únicos compuestos:
  `(tenant_id, clave)` en `bodega_tipo` (A:apps/api/src/models/bodega_tipo.py:68),
  `(producto, tenant_id)` en `producto_catalogo` (A:apps/api/src/models/producto_catalogo.py:56),
  `(tenant_id, version)` en `fuente_config` (A:apps/api/src/models/fuente_dato.py:42).
  Es el patrón correcto, pero aplicado solo a algunas tablas.
- La tabla central `sugerido` **no tiene unicidad** por (producto, sucursal): el
  propio código lo documenta como causa de filas dobles cuando dos cargas se pisan
  (A:apps/api/src/services/excel_loader.py:24-33) y el índice es no único
  (A:apps/api/src/models/sugerido.py:158-160).

### 1.4 Columnas por sucursal y por proveedor dentro de la tabla `sugerido`

- `sugerido` tiene once columnas físicas `stock_<nombre_sucursal>` (A:apps/api/src/models/sugerido.py:118-128),
  agregadas por migraciones manuales (A:apps/api/src/db.py:80-91) y espejadas en el
  motor como un diccionario fijo de nombres de sucursal
  (B:apps/api/src/motor/parametros.py:260-272). El comentario del modelo lo dice:
  "si se agrega una sucursal allá, hay que agregarla acá también"
  (A:apps/api/src/models/sugerido.py:115-117).
- Lo mismo con los precios de proveedor: ocho columnas de precio para un fabricante y
  tres para otro (A:apps/api/src/models/sugerido.py:134-156; A:apps/api/src/db.py:100-111),
  mapeadas desde la hoja de precios de cada lista (B:apps/api/src/motor/lectores_excel.py:531-546).
- La venta mensual también va como doce columnas posicionales `venta_mes_01..12` más
  `periodo_ultimo_mes` para saber a qué mes corresponde la posición 01
  (A:apps/api/src/models/sugerido.py:38-63; B:apps/api/src/motor/pipeline.py:444-448).
- Esto hace que agregar una sucursal, un proveedor o cambiar la ventana de meses
  requiera migración, cambio en el motor, en el loader y en el front.

### 1.5 Listas en JSON o CSV dentro de columnas `Text`

- `usuario.sucursales_permitidas` es una lista JSON en `Text`
  (A:apps/api/src/models/usuario.py:25) que se parsea en cada petición
  (A:apps/api/src/services/auth.py:146) y, si está mal formada, se interpreta como
  "ve todas" (A:apps/api/src/services/auth.py:139,147-148).
- `notificacion.vistas_por` es un CSV de correos "para no agregar otra tabla"
  (A:apps/api/src/models/notificacion.py:48-49).
- `sugerencia_recurrente.filtros` es JSON (A:apps/api/src/models/sugerencia_recurrente.py:33);
  `ic_rol.sucursales` es JSON (A:apps/api/src/models/inventario_ciclico.py:105);
  `canal_digital_bodega.tipos_venta`, `bodegas_stock`, `bodegas_aparte` son CSV
  (A:apps/api/src/models/canal_digital.py:32-45).
- `fuente_config.config`, `motor_corrida.reporte` y `comparacion_motor.detalle` son
  JSON en `Text`, justificado explícitamente para evitar más `ALTER TABLE`
  (A:apps/api/src/models/fuente_dato.py:15-18,49,91; A:apps/api/src/models/comparacion_motor.py:45-47).
- También hay listas en texto libre dentro del propio sugerido: `reemplazos`
  ("A, B") y `sucursales_origen_cd` ("X, Y") (A:apps/api/src/models/sugerido.py:83-85,100;
  B:apps/api/src/motor/pipeline.py:286-292,296-304) y `trasladar_desde`
  ("N unidades desde X; M desde Y") (A:apps/api/src/models/sugerido.py:112-113).
- En el repositorio del motor, una tabla guarda cada fila como un arreglo JSON
  posicional y los nombres de columna en otra tabla (B:apps/api/src/models/post_venta.py:3-7,24,35).

### 1.6 Sin migraciones versionadas (sin Alembic)

- El esquema se crea con `Base.metadata.create_all` y luego se ejecuta una lista de
  sentencias `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` en cada arranque
  (A:apps/api/src/db.py:62-71,219-244). El docstring reconoce que Alembic "llega en
  Fase 1+" (A:apps/api/src/db.py:63).
- Esa lista tiene más de 90 sentencias, incluye una migración de datos
  (`UPDATE bodega_tipo ...`) que corre en cada arranque con una guarda para no
  revertir decisiones de admin (A:apps/api/src/db.py:159-170), y los errores se
  distinguen por el texto del mensaje ("already exists", "duplicate column")
  (A:apps/api/src/db.py:238-244). El repositorio del motor tiene la misma mecánica con
  menos sentencias (B:apps/api/src/db.py:62-106).
- SQLite no soporta `IF NOT EXISTS` en `ADD COLUMN`, por lo que se reescribe la
  sentencia y se ignora el error (A:apps/api/src/db.py:220-226).

### 1.7 Otros hallazgos relevantes para el modelo nuevo

- **Fechas como texto**: `repuesto_instock.creado_en` es `String`
  (A:apps/api/src/models/repuesto_instock.py:59), la fecha de extracción de la tabla de
  reemplazos del fabricante es `String` (A:apps/api/src/models/reemplazo_ford.py:66),
  `canal_digital_linea.fecha` es `String`
  (A:apps/api/src/models/canal_digital.py:90), los períodos son `"YYYYMM"` en texto
  (A:apps/api/src/models/venta_mensual.py:21; A:apps/api/src/models/venta_historica.py:24).
- **Roles como booleanos sueltos**: `es_admin`, `solo_lectura`, `es_vendedor` en
  `usuario` (A:apps/api/src/models/usuario.py:22-33), más permisos adicionales
  definidos como listas de correos en variables de entorno (`emails_calibracion`,
  `emails_precios`, `emails_actualizar`, `emails_ver_accesos`)
  (A:apps/api/src/config.py:54,69,74,82-84) que la API expone como
  `permisos_especiales` informativos (A:apps/api/src/schemas/usuario.py:53-57).
  Un módulo tiene su propia tabla de roles aparte (A:apps/api/src/models/inventario_ciclico.py:94-106).
- **Credenciales de servicio en variables de entorno**: el agente que corre el motor
  se identifica con una cabecera `X-Agente-Secret` cuyo valor vive en configuración
  (A:apps/api/src/config.py:44-49), el cron usa `cron_secret` (A:apps/api/src/config.py:39-42)
  y las cuentas con que el motor publica son correos de usuario con permiso admin
  (A:apps/api/src/config.py:86-91). No hay tabla de API keys.
- **Reemplazo total en cada carga (snapshots sin historia)**: `sugerido`, `dim_producto`,
  `dim_sucursal` (A:apps/api/src/services/excel_loader.py:458-463), `stock_unificado`
  (A:apps/api/src/services/stock_loader.py:78), `venta_mensual`
  (A:apps/api/src/services/ventas_loader.py:84), `stock_transito`
  (A:apps/api/src/services/transito_service.py:70), `proveedor_producto` y la tabla
  de reemplazos del fabricante ("es una FOTO: se reemplaza completa en cada corrida")
  (A:apps/api/src/models/proveedor_producto.py:16-17; A:apps/api/src/models/reemplazo_ford.py:20).
  La historia se conserva en una tabla aparte y "flaca" (A:apps/api/src/models/sugerido_snapshot.py:3-11)
  con retención de 60 días (A:apps/api/src/config.py:96-99; A:apps/api/src/services/snapshot_service.py:201-212).
- **Maestros reconstruidos desde la salida del motor**: `dim_producto` y `dim_sucursal`
  se borran y se rearman con lo que trae el archivo del sugerido
  (A:apps/api/src/services/excel_loader.py:396-416,460-463). El maestro no es fuente;
  es un subproducto.
- **Reglas de una empresa escritas en el código**: lista de sucursales excluidas,
  fusiones de sucursales, sucursales especiales que consolidan en el CD, prioridad
  de reparto del CD y lead time CD→sucursal por casos especiales están como constantes
  del motor (B:apps/api/src/motor/parametros.py:16-24,60-62,182-186,226-238); las
  sucursales "con taller" que exigen un mínimo están en la plataforma
  (A:apps/api/src/services/instock_service.py:43).
- **Lo que sí está bien resuelto y conviene conservar**: configuración del modelo
  *append-only* con historial y reversa (A:apps/api/src/models/configuracion_modelo.py:9-11);
  configuración de fuentes versionada con `hash` y `revierte_a`
  (A:apps/api/src/models/fuente_dato.py:37-59); una fila por corrida con inicio, fin,
  resultado, versión del motor y reporte (A:apps/api/src/models/fuente_dato.py:62-94);
  separación entre lo que calcula un job y lo que decide una persona
  (A:apps/api/src/models/precio_override.py:8-11; A:apps/api/src/models/repuesto_instock.py:48-54);
  guardas de carga (no pisar un snapshot sano con uno sospechosamente chico)
  (A:apps/api/src/services/excel_loader.py:418-432); auditoría con snapshot de los
  datos para no depender de joins (A:apps/api/src/models/auditoria.py:38-45); una sola
  solicitud viva por empresa garantizada por índice parcial
  (A:apps/api/src/models/solicitud_actualizacion.py:60-69).

---

## 2. Principios del modelo nuevo [MEJORA]

1. **`tenant_id UUID NOT NULL` con FK a `empresa` en TODAS las tablas de negocio.**
   Sin `default`. Las tablas de plataforma (`plan`, `usuario`) no lo llevan; la
   relación usuario–empresa se modela con `membresia`.
2. **Claves primarias UUID** (generadas en servidor) para toda entidad de negocio.
   Los identificadores del cliente (código de producto, código de ubicación, número
   de OC, correo) son atributos con unicidad, nunca PK.
3. **Unicidad siempre compuesta con `tenant_id`**: `(tenant_id, codigo)` en producto,
   ubicación, proveedor, categoría; `(tenant_id, numero_erp)` en orden de compra;
   `(tenant_id, corrida_id, producto_id, ubicacion_id)` en sugerido.
4. **Row Level Security en Postgres** sobre toda tabla con `tenant_id`: la política
   compara `tenant_id` con una variable de sesión (`app.tenant_id`) que la API fija al
   abrir la transacción. El rol de aplicación no puede saltarse la política; sólo el
   rol de mantenimiento (migraciones, soporte) lo hace con `BYPASSRLS`. Las vistas y
   funciones se definen con `security_invoker`.
5. **Migraciones versionadas** (Alembic o equivalente) desde el primer commit: una
   revisión por cambio, con *downgrade*, aplicadas en el despliegue y nunca en el
   arranque de la aplicación. Prohibido `create_all` fuera de tests.
6. **Sin columnas por ubicación, por proveedor ni por mes**: tabla larga
   `producto × ubicación` (stock, sugerido), tabla larga `producto × proveedor ×
   tipo_precio` (listas de precios), tabla larga `producto × ubicación × período`
   (serie mensual). Las vistas pivoteadas se arman en consulta o en el front.
7. **Listas y relaciones en tablas, no en texto**: `membresia_ubicacion` en vez de
   JSON de sucursales, `notificacion_lectura` en vez de CSV de correos,
   `producto_equivalencia` en vez de "A, B", `traslado_sugerido` en vez de
   "N desde X; M desde Y". `JSONB` queda reservado para datos verdaderamente
   semiestructurados (parámetros de una corrida, mapeo de columnas de una
   importación, resultado de una herramienta del agente), siempre con esquema
   validado en la API.
8. **Tipos correctos**: `DATE`/`TIMESTAMPTZ` para fechas, `NUMERIC(18,4)` para
   cantidades y montos (hay granel y notas de crédito negativas; el prototipo ya usa
   `Float` por eso: A:apps/api/src/models/sugerido.py:43), `BOOLEAN` para banderas,
   `ENUM` o tabla de catálogo para estados.
9. **Auditoría y *soft-delete*** donde aplique: `creado_en`, `creado_por`,
   `actualizado_en`, `actualizado_por` en toda tabla editable; `eliminado_en` en
   maestros y entidades de operación (producto, ubicación, proveedor, regla,
   ajuste). Las tablas de hechos (venta, stock, sugerido) no se borran: se
   versionan por `importacion_id` o `corrida_id`.
10. **Historia por diseño, no por snapshot aparte**: el sugerido se guarda por
    corrida; el stock y el tránsito se guardan por fecha de corte o por importación.
    La retención (cuántas corridas o cuántos días conservar) es una política por plan,
    no un borrado implícito.
11. **Separar lo cargado, lo calculado y lo decidido**: toda fila declara su origen
    (`carga del cliente`, `calculado`, `configuración`, `sistema`). Un job nunca
    escribe en una tabla de decisiones humanas (misma regla que
    A:apps/api/src/models/precio_override.py:8-11).
12. **Catálogos configurables por empresa en vez de constantes**: tipo de ubicación,
    prioridad de abastecimiento, ubicaciones que participan del sugerido, categorías
    excluidas, tipos de documento que restan, ventanas de tránsito, todo vive en
    tablas con `tenant_id`.
13. **Zona horaria y moneda por empresa**: toda fecha se guarda en UTC y se presenta
    en la zona de la empresa; los montos llevan moneda explícita (ver decisiones
    abiertas).

---

## 3. Entidades canónicas

Formato de cada entidad: propósito; campos (nombre, tipo, obligatorio, descripción);
claves y unicidad; relaciones; origen del dato. Campos comunes de auditoría
(`creado_en`, `creado_por`, `actualizado_en`, `actualizado_por`, `eliminado_en`) se
omiten de las tablas y se indican como "auditoría estándar" cuando aplican.

Origen del dato: **carga** (archivo o conector del cliente), **calculado** (motor o
servicio), **configuración** (lo edita un usuario con permiso), **sistema** (lo
genera la plataforma).

### 3.1 Plataforma

#### `empresa` (tenant)

Propósito: el cliente del SaaS. Toda tabla de negocio cuelga de aquí.
[HOY] no existe; el tenant es un texto por defecto (A:apps/api/src/config.py:27).

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| nombre | text | sí | Razón social o nombre comercial |
| slug | text | sí | Identificador corto para URLs y canales |
| identificador_fiscal | text | no | RUT/NIT/CUIT según país |
| pais | char(2) | sí | ISO 3166-1 |
| moneda | char(3) | sí | ISO 4217 de la moneda base |
| zona_horaria | text | sí | IANA, p. ej. `America/Santiago` |
| locale | text | sí | Formato de números y fechas (p. ej. `es-CL`) |
| estado | enum | sí | `activa`, `suspendida`, `baja` |
| configuracion | jsonb | no | Preferencias generales validadas por esquema |

Claves: PK `id`; único `slug`. Relaciones: 1:N con todo. Origen: sistema (alta por
*onboarding*). Auditoría estándar + `eliminado_en`.

[MEJORA] Si una empresa agrupa varias razones sociales (el prototipo marca cada fila
del sugerido con la "empresa del grupo" y el tránsito con un `origen` por razón
social: A:apps/api/src/models/sugerido.py:19-20; A:apps/api/src/models/stock_transito.py:34-37),
se modela como `entidad_legal` hija de `empresa`, referenciada por ubicación y por
orden de compra. Ver decisión abierta 6.6.

#### `plan`

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| codigo | text | sí | `starter`, `pro`, ... |
| nombre | text | sí | |
| limites | jsonb | sí | Ver 3.7 (`max_ubicaciones`, `max_productos`, `max_usuarios`, `corridas_mes`, `mensajes_agente_mes`, `retencion_dias`) |
| precio_mensual | numeric | no | |
| moneda | char(3) | no | |
| activo | boolean | sí | |

Único `codigo`. Origen: configuración de plataforma.

#### `suscripcion`

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| tenant_id | uuid | sí | FK empresa |
| plan_id | uuid | sí | FK plan |
| estado | enum | sí | `prueba`, `activa`, `morosa`, `cancelada`, `vencida` |
| inicio | date | sí | |
| fin | date | no | |
| renueva_en | date | no | |
| referencia_pago | text | no | Id en el proveedor de cobro |
| limites_override | jsonb | no | Excepciones negociadas sobre el plan |

Único parcial: una suscripción `activa`/`prueba` por tenant. Origen: sistema.

#### `usuario`

Propósito: identidad de una persona en la plataforma, independiente de la empresa.
[HOY] `usuario` tiene PK `email`, `password_hash`, banderas de rol y lista JSON de
sucursales (A:apps/api/src/models/usuario.py:14-34); la sesión dura `token_horas`
(A:apps/api/src/config.py:37).

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| email | citext | sí | Único global; se usa para login e invitaciones |
| nombre | text | no | |
| password_hash | text | no | Nulo si entra por proveedor de identidad |
| proveedor_identidad | text | no | `password`, `google`, `microsoft`, ... |
| identidad_externa | text | no | Id en el proveedor |
| es_superadmin_plataforma | boolean | sí | Soporte del SaaS; no da acceso a datos sin membresía explícita y queda auditado |
| activo | boolean | sí | |
| ultimo_acceso_en | timestamptz | no | |
| preferencias | jsonb | no | Idioma, zona horaria personal, etc. |

Único `email`. Origen: sistema. [MEJORA] Login con contraseña queda, pero se agrega
MFA opcional y proveedores externos; el registro de accesos deja de vivir en la
auditoría genérica (A:apps/api/src/routers/auth.py:42) y pasa a `sesion`.

#### `sesion` (opcional pero recomendada)

`id`, `usuario_id`, `tenant_id` activo, `creada_en`, `expira_en`, `ip`,
`agente_usuario`, `revocada_en`. Sirve para "quién entró y cuándo" (lo que hoy se
consulta filtrando `accion="login"` en la auditoría: A:apps/api/src/routers/auditoria.py:102)
y para revocar sesiones al cambiar la clave (hoy no se puede: A:apps/api/src/schemas/usuario.py:63-65).

#### `membresia` (empresa–usuario con rol)

Propósito: qué puede hacer un usuario dentro de una empresa.
[HOY] los roles son booleanos en `usuario` (A:apps/api/src/models/usuario.py:22-33)
más listas de correos en variables de entorno (A:apps/api/src/config.py:54,69,74,82-84).

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| tenant_id | uuid | sí | FK empresa |
| usuario_id | uuid | sí | FK usuario |
| rol | enum | sí | `admin_empresa`, `comprador`, `analista`, `vendedor_ubicacion`, `solo_lectura` |
| permisos_extra | text[] | no | Permisos finos: `calibrar_modelo`, `ejecutar_corrida`, `editar_precios`, `ver_accesos`, `gestionar_usuarios` |
| todas_las_ubicaciones | boolean | sí | Si `false`, el alcance lo da `membresia_ubicacion` |
| estado | enum | sí | `activa`, `suspendida` |

Único `(tenant_id, usuario_id)`. Auditoría estándar. Origen: configuración.

Reglas heredadas del prototipo que conviene mantener como requisitos: el vendedor de
ubicación sólo crea y ve sus requerimientos y nunca ve el sugerido ni las compras
(A:apps/api/src/models/usuario.py:29-33; A:apps/api/src/services/auth.py:176-187); el
vendedor no escribe su ubicación, la hereda de su usuario
(A:apps/api/src/services/auth.py:190-195); un vendedor sin ubicaciones no puede
pedir por ninguna (A:apps/api/src/services/auth.py:194-195); el usuario de solo
lectura ve todo pero no crea ajustes (A:apps/api/src/models/usuario.py:26-28).

#### `membresia_ubicacion`

`membresia_id` (FK), `ubicacion_id` (FK), `puede_pedir` boolean. PK compuesta.
Reemplaza `usuario.sucursales_permitidas` (A:apps/api/src/models/usuario.py:23-25).
Si una membresía tiene `todas_las_ubicaciones=false` y ninguna fila aquí, no ve nada
(hoy "vacío = ve todas" para compradores: A:apps/api/src/services/auth.py:139,150;
[MEJORA] se invierte por seguridad).

#### `invitacion`

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| tenant_id | uuid | sí | FK |
| email | citext | sí | |
| rol | enum | sí | Rol que tendrá la membresía |
| ubicaciones | uuid[] | no | Alcance inicial |
| token_hash | text | sí | Nunca el token en claro |
| expira_en | timestamptz | sí | |
| aceptada_en | timestamptz | no | |
| invitado_por | uuid | sí | FK usuario |

Único parcial `(tenant_id, email)` mientras no esté aceptada ni vencida. Origen:
sistema. [HOY] no existe: un admin crea usuarios con clave y hay una bandera
`solo_crear` para no pisar cuentas existentes (A:apps/api/src/schemas/usuario.py:29-34).

#### `credencial_servicio` (api_key)

Propósito: identidad de un proceso (agente de carga en el PC del cliente, conector
del ERP, cron) con alcance por empresa.
[HOY] un secreto compartido en variable de entorno con cabecera `X-Agente-Secret`
(A:apps/api/src/config.py:44-49) y cuentas de usuario "del motor"
(A:apps/api/src/config.py:86-91).

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| tenant_id | uuid | sí | FK |
| nombre | text | sí | "Agente PC bodega", "Conector ERP" |
| prefijo | text | sí | Primeros caracteres visibles de la clave |
| clave_hash | text | sí | Hash de la clave; la clave se muestra una sola vez |
| alcances | text[] | sí | `importar_ventas`, `importar_stock`, `publicar_corrida`, `leer_sugerido`, ... |
| expira_en | timestamptz | no | |
| ultimo_uso_en | timestamptz | no | |
| ultimo_uso_ip | inet | no | |
| revocada_en | timestamptz | no | |
| creado_por | uuid | sí | FK usuario |

Único `prefijo`. Origen: configuración.

#### `canal_conversacional`

Propósito: vínculo entre una empresa y un canal de mensajería (número de WhatsApp,
tenant de Teams, widget web).
[HOY] el agente conversacional sólo existe como endpoint web con un modelo LLM y
herramientas internas (A:apps/api/src/services/chatbot_service.py:1-5,387-398); no hay
código de WhatsApp ni de Teams en ninguno de los dos repositorios (la única mención
es un comentario sobre cómo llegan hoy las listas de los vendedores:
A:apps/api/src/services/requerimiento_service.py:642).

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| tenant_id | uuid | sí | FK |
| tipo | enum | sí | `whatsapp`, `teams`, `web`, `slack` |
| identificador_externo | text | sí | Número E.164, id del tenant de Teams, id de la app |
| nombre | text | no | |
| configuracion | jsonb | no | Credenciales cifradas del proveedor, plantillas aprobadas, horario |
| activo | boolean | sí | |
| verificado_en | timestamptz | no | |

Único `(tipo, identificador_externo)` global (un número no puede estar en dos
empresas). Origen: configuración.

#### `canal_usuario_vinculo`

`id`, `canal_id` FK, `usuario_id` FK, `identificador_externo_usuario` (teléfono del
usuario, id de Teams), `verificado_en`, `codigo_verificacion_hash`, `expira_en`.
Único `(canal_id, identificador_externo_usuario)`. Permite que un mensaje entrante se
resuelva a (empresa, usuario, rol, ubicaciones) antes de ejecutar cualquier
herramienta.

### 3.2 Maestros

#### `ubicacion`

Propósito: cualquier lugar que vende o almacena: sucursal, tienda, bodega central
(CD), bodega virtual o canal.
[HOY] `dim_sucursal` tiene `sucursal_id` (texto, PK), `nombre`, `region`,
`abastece_desde_cd`, `prioridad_cd` (A:apps/api/src/models/dim_sucursal.py:8-16) y se
reconstruye desde la salida del motor (A:apps/api/src/services/excel_loader.py:408-416).
El tipo de ubicación no existe: el CD se reconoce por su nombre
(B:apps/api/src/motor/parametros.py:11), y hay listas fijas de sucursales excluidas,
especiales y fusionadas (B:apps/api/src/motor/parametros.py:16-24,60-62). La prioridad
de reparto del CD es un diccionario en el código (B:apps/api/src/motor/parametros.py:226-239).

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| tenant_id | uuid | sí | FK |
| codigo | text | sí | Código del ERP |
| nombre | text | sí | |
| tipo | enum | sí | `cd`, `sucursal`, `tienda`, `bodega_virtual`, `canal` |
| region | text | no | Zona para reglas de lead time interno |
| abastecida_desde_id | uuid | no | FK ubicacion (el CD que la abastece) |
| prioridad_abastecimiento | int | no | Orden de reparto del stock del CD (1 = primera) |
| lt_interno_dias | int | no | Días CD→ubicación; si nulo, regla por región en configuración |
| participa_en_sugerido | boolean | sí | Reemplaza la lista de excluidas |
| consolida_en_id | uuid | no | FK ubicacion: su venta se suma a otra (ej. venta móvil o canal que consolida en el CD) |
| exige_minimos | boolean | sí | Reemplaza la lista de "sucursales con taller" (A:apps/api/src/services/instock_service.py:43) |
| entidad_legal_id | uuid | no | FK si hay varias razones sociales |
| activa | boolean | sí | |

Único `(tenant_id, codigo)`. Auditoría + `eliminado_en`. Origen: carga (alta
automática al importar) + configuración (tipo, prioridad, banderas).

#### `ubicacion_alias`

`id`, `tenant_id`, `ubicacion_id`, `alias`, `alias_normalizado`, `fuente`
(`ventas`, `stock`, `oc`). Único `(tenant_id, alias_normalizado)`. Resuelve que la
misma ubicación llegue con distintas grafías ("08 NOMBRE" vs "NOMBRE": el motor quita
prefijos con una expresión regular en B:apps/api/src/motor/lectores_excel.py:317-325;
la plataforma compara claves normalizadas en A:apps/api/src/services/transito_service.py:151-154)
y reemplaza las fusiones escritas en código (B:apps/api/src/motor/parametros.py:60-62).

#### `bodega`

Propósito: subdivisión de una ubicación en el ERP (física o de proceso) y si su stock
cuenta como disponible.
[HOY] `bodega_tipo` con `bodega`, `clave` normalizada, `tipo` en {REAL, VIRT, ELIM,
NODISP} y único `(tenant_id, clave)` (A:apps/api/src/models/bodega_tipo.py:40-44,51-69);
el stock llega por (producto, bodega, sucursal, origen) (A:apps/api/src/models/stock_unificado.py:16-31).

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| tenant_id | uuid | sí | FK |
| ubicacion_id | uuid | no | FK; nula hasta que alguien la asigne |
| codigo | text | sí | Nombre tal como viene del ERP |
| clave_normalizada | text | sí | Sin espacios, signos ni tildes, mayúsculas |
| tipo | enum | sí | `disponible`, `proceso`, `no_disponible`, `dada_de_baja` |
| cuenta_para_disponible | boolean | sí | Derivado del tipo, editable |
| cuenta_para_precio | boolean | no | Si hay módulo de precios |

Único `(tenant_id, clave_normalizada)`. Origen: carga (alta) + configuración.

#### `categoria`

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| tenant_id | uuid | sí | FK |
| codigo | text | sí | Código o prefijo del ERP |
| nombre | text | sí | |
| padre_id | uuid | no | FK categoria (familia > subfamilia) |
| nivel | smallint | sí | |
| excluida_del_sugerido | boolean | sí | Reemplaza la lista fija de categorías excluidas (B:apps/api/src/motor/parametros.py:34) |
| comprable | boolean | sí | Servicios, mano de obra y cargos no se compran |

Único `(tenant_id, codigo)`. Origen: carga + configuración. [HOY] el catálogo trae
`familia`, `subfamilia`, `categoria`, `sub_categoria`, `tipo_producto` como texto
suelto (A:apps/api/src/models/producto_catalogo.py:26-34).

#### `producto`

[HOY] hay dos tablas: `dim_producto` (PK `producto`, con descripción, marca,
unidad, costo, proveedor, es_importado: A:apps/api/src/models/dim_producto.py:8-18)
reconstruida desde el sugerido, y `producto_catalogo` (todo el maestro, con stock
total sumado, único `(producto, tenant_id)`: A:apps/api/src/models/producto_catalogo.py:16-58).
El motor lee del maestro sólo Producto, Categoría, Glosa, Unidad y Familia
(B:apps/api/src/motor/lectores_excel.py:417).

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| tenant_id | uuid | sí | FK |
| codigo | text | sí | Código del ERP tal cual (ver nota de espacios) |
| codigo_normalizado | text | sí | Sin espacios finales ni signos, mayúsculas; para cruces |
| descripcion | text | no | |
| categoria_id | uuid | no | FK |
| marca | text | no | [MEJORA] tabla `marca` si se filtra mucho por ella |
| unidad_medida | text | no | |
| procedencia | enum | no | `nacional`, `importado`, `sin_definir` |
| costo_unitario | numeric | no | Último costo conocido (ver `costo_historico`) |
| moneda_costo | char(3) | no | |
| precio_venta | numeric | no | Opcional; para margen |
| comprable | boolean | sí | |
| activo | boolean | sí | |
| atributos | jsonb | no | Sector-específicos (modelo, cilindrada, año, talla, color...) |

Único `(tenant_id, codigo)` y `(tenant_id, codigo_normalizado)`. Auditoría +
`eliminado_en`. Origen: carga (maestro o alta automática desde ventas/stock) +
configuración.

Nota de espacios: el ERP puede tener códigos con espacio final que el cruce interno
debe ignorar pero el archivo de vuelta al ERP debe conservar
(A:apps/api/src/models/precio_producto.py:41-46; B:apps/api/src/motor/lectores_excel.py:152-156).
Por eso `codigo` guarda el original y `codigo_normalizado` el de cruce.

#### `costo_historico` (opcional)

`tenant_id`, `producto_id`, `fecha`, `costo`, `moneda`, `fuente`
(`stock`, `oc`, `lista_erp`). El prototipo toma el costo del Excel de stock
(máximo por producto) y cae al export del ERP cuando el producto no tiene stock,
descartando costos 0 o negativos (B:apps/api/src/motor/pipeline.py:117-157). Con
historia, el costo del sugerido queda trazable.

#### `producto_equivalencia` (reemplazos / grupo master)

Propósito: agrupar códigos que son la misma pieza (código descontinuado y su
sucesor, equivalentes) para sumar stock, tránsito y demanda del grupo.
[HOY] el motor usa un "mapeo master" (Producto → Producto_Master) para expandir el
grupo (B:apps/api/src/motor/sugerido.py:33-43) y leído desde una planilla de
reemplazos con columnas Producto, Reem1..3 (B:apps/api/src/motor/lectores_excel.py:492-502);
la plataforma guarda una tabla de reemplazos del fabricante con `reemplazado_por`,
`cadena`, `sucesor_confirmado`, `agrupado`, `aviso`, `extraido_en`
(A:apps/api/src/models/reemplazo_ford.py:28-70).

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| tenant_id | uuid | sí | FK |
| producto_id | uuid | sí | FK (el código viejo o alternativo) |
| producto_master_id | uuid | sí | FK (el vigente) |
| tipo | enum | sí | `reemplazo`, `equivalente`, `kit` |
| agrupa | boolean | sí | Si el motor suma stock/demanda del par |
| confirmado | boolean | sí | Si la fuente confirmó el sucesor |
| cadena | text | no | Camino completo informativo |
| aviso | text | no | Bifurcaciones, ciclos |
| fuente | enum | sí | `fabricante`, `manual`, `erp` |
| vigente_desde | date | no | |
| extraido_en | timestamptz | no | Cuándo se consultó la fuente |

Único `(tenant_id, producto_id, producto_master_id)`. Origen: carga + configuración.

#### `proveedor`

[HOY] el proveedor es un texto (razón social) deducido de las OC históricas, sin
tabla maestra (A:apps/api/src/models/proveedor_producto.py:2-6,24-37); el lead time
por proveedor se calcula desde las OC (A:apps/api/src/models/lead_time_proveedor.py:29-41).

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| tenant_id | uuid | sí | FK |
| codigo | text | no | Código del ERP si existe |
| razon_social | text | sí | |
| razon_social_normalizada | text | sí | Para cruces con OC |
| identificador_fiscal | text | no | |
| tipo | enum | no | `nacional`, `importado`, `interno` |
| lead_time_default_dias | int | no | Si no hay historial |
| moneda | char(3) | no | |
| contacto_nombre / email / telefono | text | no | Para emitir OC |
| portal_url | text | no | |
| activo | boolean | sí | |

Único `(tenant_id, razon_social_normalizada)`; único parcial `(tenant_id, codigo)`.
Auditoría + `eliminado_en`. Origen: carga (alta desde OC o maestro) + configuración.

#### `producto_proveedor`

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| tenant_id | uuid | sí | FK |
| producto_id | uuid | sí | FK |
| proveedor_id | uuid | sí | FK |
| sku_proveedor | text | no | Código en el formato del proveedor (A:apps/api/src/models/sku_proveedor.py:20-34) |
| es_principal | boolean | sí | A quién se le compra por defecto |
| lead_time_dias | numeric | no | Declarado; el calculado va en `lead_time_calculado` |
| moq | numeric | no | Cantidad mínima de pedido |
| multiplo | numeric | no | Múltiplo de empaque |
| costo | numeric | no | Costo acordado |
| moneda | char(3) | no | |
| vigente_desde / vigente_hasta | date | no | |
| origen | enum | sí | `deducido_oc`, `cargado`, `manual` |
| n_oc_historicas | int | no | Soporte de la deducción |

Único `(tenant_id, producto_id, proveedor_id)`. Origen: calculado (deducción) o
carga/configuración. [MEJORA] MOQ y múltiplo no existen en el prototipo; el sugerido
los necesita para redondear la compra.

#### `lista_precio_proveedor` y `lista_precio_linea` (opcional)

[HOY] las listas de dos fabricantes se leen de una hoja "Precios" con columnas por
tipo de precio y se cruzan por una clave normalizada sin prefijo ni signos
(B:apps/api/src/motor/lectores_excel.py:511-546); el motor publica cada precio como
columna del sugerido y calcula "precio recomendado de compra" como el menor de los
precios de compra, con un orden de desempate (B:apps/api/src/motor/pipeline.py:60-68,382-408).

`lista_precio_proveedor`: `id`, `tenant_id`, `proveedor_id`, `nombre`, `moneda`,
`vigente_desde`, `vigente_hasta`, `importacion_id`. Único `(tenant_id, proveedor_id, vigente_desde)`.

`lista_precio_linea`: `id`, `tenant_id`, `lista_id`, `sku_proveedor`,
`clave_normalizada`, `producto_id` (nulo si no cruza), `tipo_precio` (enum
configurable por proveedor: `dealer`, `publico`, `publico_con_impuesto`,
`reposicion`, `urgente`, `promocion`, `flota`, ...), `es_precio_de_compra`
boolean, `precio`, `moneda`. Único `(lista_id, clave_normalizada, tipo_precio)`.

Con esto el "precio recomendado" es una consulta (mínimo de los `es_precio_de_compra`
> 0 con orden de desempate por `tipo_precio`) y no once columnas.

#### `minimo_obligatorio` (stock de pauta / mínimo por producto)

[HOY] `repuesto_instock`: un producto con `minimo` (default 2), `marca`, `modelos`,
`origen` (pauta/manual), `activo`, único por producto; las ubicaciones donde aplica
están en una constante (A:apps/api/src/models/repuesto_instock.py:23-64;
A:apps/api/src/services/instock_service.py:43). Se aplica como piso al sugerido y
se guarda siempre en la foto diaria (A:apps/api/src/models/sugerido_snapshot.py:13-18).

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| tenant_id | uuid | sí | FK |
| producto_id | uuid | sí | FK |
| ubicacion_id | uuid | no | FK; nulo = todas las que tienen `exige_minimos` |
| minimo | numeric | sí | |
| motivo | text | no | |
| origen | enum | sí | `carga`, `manual` |
| vigente_desde / vigente_hasta | date | no | |
| activo | boolean | sí | |

Único `(tenant_id, producto_id, coalesce(ubicacion_id, uuid_nil))`. Origen: carga o
configuración.

### 3.3 Transaccionales de entrada

#### `venta` (granularidad diaria por producto × ubicación)

[HOY] conviven cuatro formas: `venta_mensual` (producto, sucursal, mes YYYYMM,
cantidad; últimos 12 meses, se reemplaza) (A:apps/api/src/models/venta_mensual.py:13-26);
`venta_historica` (período, producto, sucursal, cantidad, neto, n_lineas; desde 2018)
(A:apps/api/src/models/venta_historica.py:18-37); `canal_digital_venta` semanal
(A:apps/api/src/models/canal_digital.py:51-77) y `canal_digital_linea` por documento
(A:apps/api/src/models/canal_digital.py:80-103). El motor lee la venta línea a línea
con Producto, Sucursal, Tipo-Venta, Fecha, Cantidad, tipoDocto, tipoproducto,
Descripción, Total Neta (B:apps/api/src/motor/lectores_excel.py:283-297), resta las
notas de crédito según el tipo de documento (B:apps/api/src/motor/parametros.py:36-40)
y agrega por mes (B:apps/api/src/motor/demanda.py:64-68).

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| tenant_id | uuid | sí | FK |
| producto_id | uuid | sí | FK |
| ubicacion_id | uuid | sí | FK (ya resuelta por alias) |
| fecha | date | sí | Día de la venta |
| cantidad | numeric | sí | Neta: ventas menos devoluciones/notas de crédito |
| cantidad_bruta | numeric | no | |
| cantidad_devuelta | numeric | no | |
| monto_neto | numeric | no | Sin impuestos, en moneda de la empresa |
| canal | text | no | Tipo de venta (mostrador, taller, e-commerce...) |
| n_documentos | int | no | Cuántas líneas se agregaron |
| importacion_id | uuid | sí | FK; para rehacer o anular una carga |

Único `(tenant_id, producto_id, ubicacion_id, fecha, coalesce(canal,''))`. Origen:
carga. Sin `eliminado_en`: una carga se anula por `importacion_id`.

[MEJORA] `venta_documento` opcional (una fila por línea de documento, con
`tipo_documento`, `numero`, `fecha`, `cantidad` con signo, `costo_unitario`,
`doc_referencia`) para clientes que entregan el detalle; `venta` se deriva de ella.
Ver decisión abierta 6.1.

#### `stock`

[HOY] `stock_unificado` (producto, bodega, sucursal_id, stock, origen) se reemplaza
completo en cada carga (A:apps/api/src/models/stock_unificado.py:16-31;
A:apps/api/src/services/stock_loader.py:78); el catálogo trae además un `stock_total`
sumado (A:apps/api/src/models/producto_catalogo.py:40-43).

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| tenant_id | uuid | sí | FK |
| producto_id | uuid | sí | FK |
| ubicacion_id | uuid | sí | FK |
| bodega_id | uuid | no | FK; nulo si el cliente no informa bodega |
| fecha_corte | date | sí | Día al que corresponde la foto |
| cantidad | numeric | sí | |
| cantidad_reservada | numeric | no | |
| costo_unitario | numeric | no | |
| importacion_id | uuid | sí | FK |

Único `(tenant_id, producto_id, ubicacion_id, coalesce(bodega_id, uuid_nil), fecha_corte)`.
Origen: carga. Vista `stock_actual`: última `fecha_corte` por empresa. Los
"stock por sucursal" del sugerido (A:apps/api/src/models/sugerido.py:118-128) pasan a
ser una consulta sobre esta tabla para el grupo de equivalencias.

#### `orden_compra` y `orden_compra_linea`

[HOY] no hay tabla de OC. El motor lee tres "seguimientos de compra" con columnas
Producto, Sucursal, Razón Social Proveedor, Motivo, Fecha OC, N° OC, Cantidad,
Estado OC, Estado Documento, Fecha Documento, Fecha Recepción/P-E
(B:apps/api/src/motor/lectores_excel.py:200-249); de ahí calcula tránsito
(B:apps/api/src/motor/sugerido.py:84-104), lead time por proveedor
(B:apps/api/src/motor/lead_time_proveedor.py:8-15) y proveedor por producto
(A:apps/api/src/models/proveedor_producto.py:2-6). La plataforma recibe sólo el
resultado agregado (`stock_transito`: producto, sucursal, cantidad, pedido_desde,
origen: A:apps/api/src/models/stock_transito.py:20-42) y una lista de OC de 90 días
para cerrar ajustes manuales (A:apps/api/src/services/oc_service.py:8-9,66-90).

`orden_compra`:

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| tenant_id | uuid | sí | FK |
| numero_erp | text | no | N° de OC en el ERP (nulo si aún no se emite) |
| proveedor_id | uuid | sí | FK |
| ubicacion_destino_id | uuid | no | FK; nulo = desconocida (ver nota) |
| entidad_legal_id | uuid | no | FK |
| fecha_emision | date | sí | |
| fecha_estimada_llegada | date | no | |
| estado | enum | sí | `borrador`, `emitida`, `parcial`, `recibida`, `cancelada`, `vencida` |
| motivo | text | no | Reposición, pedido especial, garantía... |
| origen | enum | sí | `erp_importada`, `plataforma` |
| pedido_id | uuid | no | FK pedido (si nació en la plataforma) |
| moneda | char(3) | sí | |
| total | numeric | no | |
| importacion_id | uuid | no | FK |

Único parcial `(tenant_id, numero_erp)` cuando `numero_erp` no es nulo.

`orden_compra_linea`:

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| tenant_id | uuid | sí | FK |
| orden_compra_id | uuid | sí | FK |
| producto_id | uuid | sí | FK |
| ubicacion_destino_id | uuid | no | FK (si difiere de la cabecera) |
| cantidad_pedida | numeric | sí | |
| cantidad_recibida | numeric | sí | Default 0 |
| costo_unitario | numeric | no | |
| fecha_recepcion | date | no | Última recepción |
| estado | enum | sí | `pendiente`, `parcial`, `recibida`, `cancelada` |
| sugerido_id | uuid | no | FK; trazabilidad con lo que propuso el motor |
| requerimiento_linea_id | uuid | no | FK |

Nota: el prototipo documenta que las OC importadas suelen venir sin ubicación y caen a
"DESCONOCIDO" (B:apps/api/src/motor/lectores_excel.py:221-224;
B:apps/api/src/motor/parametros.py:177); se mantiene la ubicación nula con ese
significado.

#### `recepcion` y `recepcion_linea`

`recepcion`: `id`, `tenant_id`, `orden_compra_id`, `numero_documento`, `fecha`,
`ubicacion_id`, `importacion_id`. `recepcion_linea`: `recepcion_id`,
`orden_compra_linea_id`, `producto_id`, `cantidad`, `costo_unitario`. Con esto el
lead time real (fecha OC → fecha recepción) sale de datos propios
(B:apps/api/src/motor/lead_time_proveedor.py:10-11) y el tránsito es
`cantidad_pedida - cantidad_recibida` de las líneas pendientes dentro de la ventana
de vigencia (B:apps/api/src/motor/parametros.py:192-194).

#### `transito` (vista materializada o tabla de carga simple)

Para clientes que sólo pueden entregar "lo que viene en camino" sin detalle de OC:
`tenant_id`, `producto_id`, `ubicacion_id`, `cantidad`, `pedido_desde`,
`fecha_corte`, `importacion_id` (mismo contrato que A:apps/api/src/services/transito_service.py:37-39,43-61).
Cuando hay OC con líneas, se calcula y no se carga.

### 3.4 Motor

#### `configuracion_modelo` (versionada)

[HOY] tabla append-only con una columna por parámetro: ciclo de orden, Z por clase
ABC, Z reducido para importado vía CD, lead time de respaldo, winsor, lead time
CD→sucursal por región, tope de LT, ventanas de tránsito nacional/importado, días
hábiles por mes, reposición al máximo y clases que reponen, umbrales ABC
(A:apps/api/src/models/configuracion_modelo.py:30-85), con rangos validados en la
API (A:apps/api/src/schemas/config_modelo.py:9-39). El motor sobreescribe sus
constantes con esta configuración en cada corrida (B:apps/api/src/motor/parametros.py:144-147).
Un módulo aparte guarda parámetros por bodega del canal (tipos de venta que cuentan,
semanas de revisión, ventana, cortes del Pareto) (A:apps/api/src/models/canal_digital.py:23-48).

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| tenant_id | uuid | sí | FK |
| version | int | sí | Correlativo por empresa |
| alcance_tipo | enum | sí | `empresa`, `ubicacion`, `categoria`, `proveedor` |
| alcance_id | uuid | no | FK según alcance; nulo = empresa |
| parametros | jsonb | sí | Validado contra el esquema de parámetros del motor (ver lista abajo) |
| hash | text | sí | sha256 del JSON canónico |
| nota | text | no | Por qué se cambió |
| revierte_a | int | no | Versión copiada al revertir |
| vigente_desde | timestamptz | sí | |
| creado_por | uuid | sí | FK usuario |

Único `(tenant_id, alcance_tipo, coalesce(alcance_id, uuid_nil), version)`. Origen:
configuración. La vigente es la de mayor `version` por alcance; el motor resuelve
empresa → categoría → ubicación.

Parámetros mínimos del JSON (todos con valor por defecto y rango): `ciclo_orden_dias`,
`ciclo_orden_dias_cd`, `z_por_clase` {A,B,C,D}, `z_importado_cd` {A,B},
`lead_time_fallback_dias`, `lt_gestion_dias` (B:apps/api/src/motor/parametros.py:159-165),
`lt_tope_dias`, `lt_percentil_corte`, `winsor_k`, `dias_habiles_mes`,
`ventana_demanda_meses_por_clase` {AB:6, CD:12} (B:apps/api/src/motor/parametros.py:98-99),
`abc_umbrales` {a_m6, b_m6, c_m6, c_m3, c_m12}, `transito_ventana_dias`
{nacional, importado}, `reponer_a_maximo`, `clases_que_reponen`,
`centralizacion` {clases_locales, agregada_solo_d} (B:apps/api/src/motor/parametros.py:130-131),
`redondeo` (`comercial`), `tipos_documento_que_restan` (lista),
`respetar_moq_multiplo` ([MEJORA]).

#### `corrida`

[HOY] dos tablas: `motor_corrida` (id generado por el motor, pc, tipo
oficial/comparación/probar, titular, publicó, iniciada/terminada, resultado,
motivo, origen y versión de la configuración, versión del motor, reporte JSON,
configuración efectiva) (A:apps/api/src/models/fuente_dato.py:62-94) y
`solicitud_actualizacion` (cola de "actualizar ahora" que atiende un agente en un PC
del cliente, con estados pendiente/en_curso/ok/error/expirada y una sola viva por
empresa) (A:apps/api/src/models/solicitud_actualizacion.py:12-22,58-94).

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| tenant_id | uuid | sí | FK |
| tipo | enum | sí | `oficial`, `simulacion`, `comparacion`, `programada` |
| estado | enum | sí | `pendiente`, `en_curso`, `ok`, `fallo`, `cancelada`, `expirada` |
| solicitada_por | uuid | no | FK usuario; nulo si fue programada |
| ejecutor | text | no | Worker o agente que la tomó |
| fecha_corte | date | sí | "Hoy" del cálculo |
| mes_cerrado | char(6) | sí | Último mes cerrado usado (YYYYMM) |
| configuracion_version | int | sí | Versión de `configuracion_modelo` usada |
| configuracion_hash | text | sí | |
| version_motor | text | sí | Commit o versión del paquete |
| importaciones_usadas | jsonb | sí | {ventas: id, stock: id, oc: id, ...} |
| iniciada_en / terminada_en | timestamptz | no | |
| publicada | boolean | sí | Si es la corrida visible |
| publicada_en | timestamptz | no | |
| resumen | jsonb | no | Filas, totales, unidades, valor, avisos |
| motivo_error | text | no | |

Único parcial `(tenant_id)` donde `estado in ('pendiente','en_curso')` (misma
garantía que A:apps/api/src/models/solicitud_actualizacion.py:60-69). Único parcial
`(tenant_id)` donde `publicada = true`. Origen: sistema.

#### `sugerido` (producto × ubicación × corrida, con desglose explicable)

[HOY] la tabla `sugerido` mezcla identificación, clasificación, lead time, demanda,
medidas calculadas, stock por sucursal y precios por proveedor en ~100 columnas
(A:apps/api/src/models/sugerido.py:13-160), llega como un CSV con ~70 cabeceras más
las de stock por sucursal (B:apps/api/src/motor/pipeline.py:422-501) y se reemplaza
completa (A:apps/api/src/services/excel_loader.py:458-463). La fórmula del motor es
`sugerido = MAX(0, ROUND(DD × (CO + LT_ef) + SS − stock_activo − tránsito))` sólo para
la clase que compra; `punto_pedido = ROUND(DD × LT_ef + SS)`
(B:apps/api/src/motor/sugerido.py:3-6,170-176); `SS = ROUND(Z × σ × √((LT_ef + CO) / días_hábiles))`
(B:apps/api/src/motor/safety_stock.py:3-8,30-42); la demanda es el promedio de la
serie mensual winsorizada (mediana + k·MAD) con ventana 6 o 12 meses según clase
(B:apps/api/src/motor/demanda.py:3-10,36-52); la clase ABC es por frecuencia (meses
con venta en 3/6/12) (B:apps/api/src/motor/parametros.py:77-94); la plataforma además
aplica un piso de "nivel máximo" entero (A:apps/api/src/services/nivel_maximo.py:21-32).

| Campo | Tipo | Oblig. | Descripción | Origen |
|---|---|---|---|---|
| id | uuid | sí | PK | sistema |
| tenant_id | uuid | sí | FK | sistema |
| corrida_id | uuid | sí | FK | sistema |
| producto_id | uuid | sí | FK (el master del grupo) | calculado |
| ubicacion_id | uuid | sí | FK | calculado |
| clase_abc_local | char(1) | sí | | calculado |
| clase_abc_agregada | char(1) | sí | | calculado |
| meses_con_venta_3m / 6m / 12m | smallint | sí | Frecuencia | calculado |
| ventana_demanda_meses | smallint | sí | 6 o 12 | calculado |
| demanda_mensual | numeric | no | Winsorizada | calculado |
| demanda_diaria | numeric | no | | calculado |
| desv_std_mensual | numeric | no | | calculado |
| promedio_simple_3m / 6m / 12m | numeric | no | Sin winsorizar, para que el comprador pueda sumar (A:apps/api/src/models/sugerido.py:56-61) | calculado |
| proveedor_id | uuid | no | FK; a quién se compraría | calculado |
| lead_time_proveedor_dias | numeric | no | | calculado |
| lt_origen | enum | no | `proveedor_ubicacion`, `proveedor_global`, `fallback`, `declarado` | calculado |
| lt_interno_dias | numeric | no | CD→ubicación | calculado |
| lt_gestion_dias | numeric | no | | configuración |
| lt_efectivo_dias | numeric | sí | | calculado |
| ciclo_orden_dias | numeric | sí | | configuración |
| z | numeric | sí | Nivel de servicio aplicado | configuración |
| stock_seguridad | numeric | sí | | calculado |
| punto_pedido | numeric | no | | calculado |
| nivel_maximo | numeric | no | Entero, techo | calculado |
| stock_disponible | numeric | sí | Del grupo de equivalencias en la ubicación | calculado |
| stock_transito | numeric | sí | | calculado |
| stock_en_cd | numeric | no | | calculado |
| abastecida_desde_cd | boolean | sí | | calculado |
| prioridad_cd | int | no | | configuración |
| sugerido_bruto | numeric | sí | Antes de traslados y pisos | calculado |
| sugerido_traslado | numeric | no | Lo que cubre el CD | calculado |
| sugerido_compra_neto | numeric | sí | Bruto − traslado | calculado |
| piso_nivel_maximo | numeric | no | Cuánto agregó la regla | calculado |
| piso_minimo_obligatorio | numeric | no | Cuánto agregó el mínimo | calculado |
| ajuste_manual | numeric | no | Suma de ajustes vigentes | calculado |
| sugerido_total | numeric | sí | Lo que se muestra y se compra | calculado |
| cantidad_redondeada | numeric | no | Tras MOQ/múltiplo [MEJORA] | calculado |
| costo_unitario_usado | numeric | no | | calculado |
| valor_sugerido | numeric | no | total × costo | calculado |
| moneda | char(3) | sí | | sistema |
| pedir | boolean | sí | total > 0 | calculado |
| comprar_en_cd | boolean | no | | calculado |
| explicacion | jsonb | no | Pasos en texto para el agente/pantalla | calculado |

Único `(tenant_id, corrida_id, producto_id, ubicacion_id)`. Índices por
`(tenant_id, corrida_id, pedir)`, `(tenant_id, producto_id)`. Origen: calculado. No
se edita; los cambios humanos van a `ajuste_manual`.

Las columnas que hoy son texto o columnas repetidas pasan a tablas hijas:

- `sugerido_serie_mensual`: `sugerido_id`, `periodo` (YYYYMM como `date` del primer
  día), `cantidad`, `cantidad_winsorizada`. Reemplaza `venta_mes_01..12`
  (A:apps/api/src/models/sugerido.py:44-55).
- `traslado_sugerido`: `tenant_id`, `corrida_id`, `producto_id`,
  `ubicacion_origen_id`, `ubicacion_destino_id`, `cantidad`, `tipo`
  (`desde_cd`, `lateral`), `orden`. Reemplaza `trasladar_desde` y `sugerido_traslado`
  textuales (A:apps/api/src/models/sugerido.py:107,112-113; B:apps/api/src/motor/traslados.py:3-13).
- `sugerido_consolidacion`: `sugerido_id` (fila del CD), `ubicacion_id` consolidada.
  Reemplaza `sucursales_origen_cd` (A:apps/api/src/models/sugerido.py:83-85).
- Stock por ubicación del grupo: consulta sobre `stock` + `producto_equivalencia`.
- Precios de proveedor: consulta sobre `lista_precio_linea`.

#### `lead_time_calculado`

[HOY] `lead_time_proveedor_sucursal` con proveedor, sucursal (nulo = global),
`lead_time_dias`, `n_muestras`, publicado por el motor
(A:apps/api/src/models/lead_time_proveedor.py:29-41); el cálculo descarta la cola con
un percentil de corte 0,7/0,8 y un tope de 30 días para no importados
(B:apps/api/src/motor/lead_time_proveedor.py:8-15).

`id`, `tenant_id`, `corrida_id`, `proveedor_id`, `ubicacion_id` (nulo = global),
`lead_time_dias`, `n_muestras`, `percentil_corte`, `metodo`. Único
`(tenant_id, corrida_id, proveedor_id, coalesce(ubicacion_id, uuid_nil))`. Origen:
calculado.

#### Historia / snapshot

[HOY] `sugerido_snapshot` guarda una fila flaca por (fecha, producto, sucursal) sólo
si hay actividad, con retención de 60 días (A:apps/api/src/models/sugerido_snapshot.py:28-52;
A:apps/api/src/config.py:96-99). [MEJORA] La historia es la propia tabla `sugerido`
por `corrida_id`; la política de retención (`plan.limites.retencion_dias`) decide
cuántas corridas no publicadas se conservan completas y cuáles se compactan a una
tabla `sugerido_resumen_diario` (fecha, producto, ubicación, total, stock, punto
pedido, clase). Así se puede medir precisión del modelo (sugerido vs venta real)
sin depender de un cron externo.

#### `comparacion_corridas` (opcional)

[HOY] `comparacion_motor` guarda sólo el reporte de paridad entre dos motores
(filas comunes, solo-A, solo-B, % de paridad, detalle JSON)
(A:apps/api/src/models/comparacion_motor.py:30-48). [MEJORA] generalizar a
`corrida_a_id`, `corrida_b_id`, `resumen jsonb`, útil para simulaciones ("qué pasa si
subo el nivel de servicio").

### 3.5 Operación

#### `ajuste_manual` (sugerencia manual)

[HOY] `sugerencia_manual` con producto, sucursal, unidades (resultado), modo de
petición (`dias_inventario` o `stock_objetivo`), motivo, `expira_en`, `aprobado`,
`usado_en_compra`, `archivada`, `recurrente_id`, `lote_id` y cierre automático por OC
del ERP (A:apps/api/src/models/sugerencia_manual.py:20-70; A:apps/api/src/services/oc_service.py:11-23).
Tres modos de pedir: unidades, días de cobertura o nivel a mantener
(A:apps/api/src/schemas/sugerencia_manual.py:10-34), con prioridad mantener > días >
unidades cuando se pega una lista (A:apps/api/src/services/carga_manual_service.py:15-18).

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| tenant_id | uuid | sí | FK |
| producto_id | uuid | sí | FK |
| ubicacion_id | uuid | sí | FK |
| modo | enum | sí | `unidades`, `dias_cobertura`, `stock_objetivo` |
| valor_pedido | numeric | sí | Lo que la persona escribió |
| unidades_resultantes | numeric | sí | Lo que suma al sugerido (se recalcula si el modo lo exige) |
| motivo | text | no | |
| expira_en | date | no | |
| estado | enum | sí | `vigente`, `archivada`, `cerrada_por_oc`, `vencida` |
| regla_id | uuid | no | FK regla_recurrente |
| lote_id | uuid | no | Agrupa una carga masiva |
| cerrada_por_oc_linea_id | uuid | no | FK orden_compra_linea |
| cerrada_en | timestamptz | no | |

Índices `(tenant_id, estado, producto_id, ubicacion_id)`. Auditoría estándar.
Origen: configuración (persona) o sistema (instancia de regla).

#### `regla_recurrente`

[HOY] `sugerencia_recurrente`: modo individual o grupo (filtros JSON), unidades /
días / objetivo, `cada_dias`, `proxima_ejecucion`, `fecha_fin`, `activa`,
`ultima_ejecucion`; en cada disparo archiva la instancia anterior y crea una nueva
(A:apps/api/src/models/sugerencia_recurrente.py:1-6,24-52).

`id`, `tenant_id`, `modo` (`individual`, `grupo`), `producto_id`, `ubicacion_id`,
`filtros` jsonb (validado: ubicaciones, clases, marcas, proveedores, categorías),
`modo_cantidad`, `valor`, `motivo`, `cada_dias`, `proxima_ejecucion`, `fecha_fin`,
`activa`, `ultima_ejecucion`, auditoría. Origen: configuración.

#### `pedido` (carro por proveedor) y `pedido_linea`

[HOY] el carro por proveedor se arma en memoria desde el sugerido filtrado, una línea
por producto por proveedor, con "compra neta" sumada entre sucursales, y lo que no
tiene proveedor cae a "Sin proveedor asignado" (A:apps/api/src/services/compras_service.py:1-5,33,104-168;
A:apps/api/src/schemas/compras.py:7-28). Lo "ya pedido" se registra aparte en
`linea_pedida` (producto, sucursal, unidades, n_oc, proveedor, recibido)
(A:apps/api/src/models/linea_pedida.py:29-51), que nadie usaba
(A:apps/api/src/services/oc_service.py:3-4).

`pedido`:

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| tenant_id | uuid | sí | FK |
| folio | int | sí | Correlativo por empresa |
| proveedor_id | uuid | no | FK; nulo = "sin proveedor asignado" |
| corrida_id | uuid | sí | FK; de qué sugerido nació |
| estado | enum | sí | `borrador`, `en_revision`, `aprobado`, `emitido`, `cancelado` |
| moneda | char(3) | sí | |
| total | numeric | no | |
| notas | text | no | |
| aprobado_por / aprobado_en | | no | |
| emitido_en | timestamptz | no | |
| orden_compra_id | uuid | no | FK; la OC que generó |

Único `(tenant_id, folio)`.

`pedido_linea`: `id`, `tenant_id`, `pedido_id`, `producto_id`,
`ubicacion_destino_id`, `cantidad_sugerida`, `cantidad_aprobada`,
`cantidad_redondeada` (MOQ/múltiplo), `costo_unitario`, `sugerido_id` (FK),
`requerimiento_linea_id` (FK), `ajuste_manual_id` (FK), `comentario`. Único
`(pedido_id, producto_id, ubicacion_destino_id)`.

La "orden de compra emitida" es una fila en `orden_compra` con `origen = plataforma`
y `pedido_id`; al importar la OC del ERP se enlaza por `numero_erp`.

#### `requerimiento` y `requerimiento_linea`

[HOY] `requerimiento` con folio correlativo, sucursal (sale del usuario), estados
enviado/en_revision/procesado/rechazado, nota del vendedor y del comprador
(obligatoria al rechazar), y líneas con foto de descripción y precio, cantidad pedida
y aprobada (A:apps/api/src/models/requerimiento.py:28-36,39-97).

`requerimiento`: `id`, `tenant_id`, `folio`, `ubicacion_id`, `estado`, `nota`,
`revisado_por`, `revisado_en`, `nota_comprador`, auditoría. Único `(tenant_id, folio)`.

`requerimiento_linea`: `id`, `tenant_id`, `requerimiento_id`, `producto_id`,
`descripcion_snapshot`, `precio_snapshot`, `cantidad_pedida`, `cantidad_aprobada`
(nulo = sin revisar), `comentario`, `pedido_linea_id` (FK; trazabilidad hasta la OC).

#### `incidencia` (opcional)

[HOY] mesa de reportes con título, descripción, contexto (pantalla, producto,
sucursal), estado abierta/en_revision/resuelta/descartada, respuesta
(A:apps/api/src/models/incidencia.py:17,28-53). Se mantiene igual con FKs y
`tenant_id` UUID.

### 3.6 Observabilidad

#### `auditoria`

[HOY] `auditoria_log` con acción, entidad, entidad_id, usuario_email y un snapshot
de producto/sucursal/unidades/motivo/detalle (A:apps/api/src/models/auditoria.py:23-50);
el login también se registra ahí (A:apps/api/src/routers/auth.py:42) y el registro
nunca rompe la acción principal (A:apps/api/src/services/auditoria_service.py:46-58).

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| tenant_id | uuid | no | FK; nulo para eventos de plataforma |
| actor_tipo | enum | sí | `usuario`, `credencial_servicio`, `agente`, `sistema` |
| actor_id | uuid | no | FK según tipo |
| accion | text | sí | `crear`, `modificar`, `eliminar`, `aprobar`, `emitir`, `publicar_corrida`, ... |
| entidad | text | sí | Nombre de tabla |
| entidad_id | uuid | no | |
| antes | jsonb | no | Estado previo (campos relevantes) |
| despues | jsonb | no | Estado nuevo |
| detalle | text | no | Texto legible |
| ip | inet | no | |
| canal | enum | no | `web`, `api`, `whatsapp`, `teams` |
| creado_en | timestamptz | sí | |

Particionada por mes; sólo inserción. Origen: sistema.

#### `notificacion` y `notificacion_lectura`

[HOY] `notificacion` con tipo, título, mensaje, producto/sucursal de contexto,
`para_email` (nulo = todo el equipo) y CSV `vistas_por` (A:apps/api/src/models/notificacion.py:24-50).

`notificacion`: `id`, `tenant_id`, `tipo`, `titulo`, `mensaje`, `entidad`,
`entidad_id`, `para_usuario_id` (nulo = todos los de la empresa con el rol),
`para_rol`, `creado_por`, `creado_en`, `canales_enviados` text[].
`notificacion_lectura`: `notificacion_id`, `usuario_id`, `leida_en`. PK compuesta.

#### `importacion`, `importacion_error`, `plantilla_mapeo`

[HOY] no hay tabla de importaciones. La carga devuelve un diccionario con filas
cargadas, columnas detectadas, columnas ignoradas y advertencias
(A:apps/api/src/services/excel_loader.py:495-502); la configuración de fuentes que lee
el motor (carpetas, modo de elección del archivo, hoja, fila de encabezado,
frecuencia esperada) se guarda versionada en JSON (A:apps/api/src/schemas/fuentes.py:87-107;
A:apps/api/src/models/fuente_dato.py:37-59) y cada corrida reporta por fuente qué
archivo encontró, cuántas filas, qué hoja, edad y si era igual al anterior
(A:apps/api/src/schemas/fuentes.py:146-167).

`importacion`:

| Campo | Tipo | Oblig. | Descripción |
|---|---|---|---|
| id | uuid | sí | PK |
| tenant_id | uuid | sí | FK |
| tipo | enum | sí | `ventas`, `stock`, `productos`, `proveedores`, `ordenes_compra`, `recepciones`, `lista_precios`, `minimos`, `equivalencias` |
| origen | enum | sí | `archivo`, `api`, `conector`, `agente` |
| nombre_archivo | text | no | |
| hash | text | no | sha256 del contenido; detecta re-cargas idénticas |
| tamano_bytes | bigint | no | |
| hoja | text | no | |
| fila_encabezado | int | no | |
| delimitador | text | no | |
| plantilla_mapeo_id | uuid | no | FK |
| mapeo_columnas | jsonb | sí | {columna_archivo: campo_destino} efectivamente usado |
| columnas_ignoradas | text[] | no | |
| periodo_desde / periodo_hasta | date | no | Rango de fechas que cubre |
| fecha_corte | date | no | Para stock/tránsito |
| filas_leidas / filas_validas / filas_rechazadas | int | sí | |
| estado | enum | sí | `recibida`, `validando`, `aplicada`, `rechazada`, `anulada` |
| reemplaza_importacion_id | uuid | no | FK; si sustituye una anterior |
| advertencias | jsonb | no | Lista de avisos (p. ej. % sin proveedor) |
| iniciada_por_tipo / iniciada_por_id | | sí | Usuario o credencial |
| iniciada_en / terminada_en | timestamptz | | |

`importacion_error`: `id`, `importacion_id`, `fila`, `columna`, `valor`,
`codigo` (`campo_obligatorio`, `producto_desconocido`, `ubicacion_desconocida`,
`fecha_invalida`, `numero_invalido`, `duplicado`), `mensaje`, `severidad`
(`error`, `aviso`). Índice `(importacion_id, codigo)`.

`plantilla_mapeo`: `id`, `tenant_id`, `tipo`, `nombre`, `mapeo` jsonb (alias →
campo), `delimitador`, `hoja`, `fila_encabezado`, `formato_fecha`,
`separador_decimal`, `por_defecto` boolean. Único `(tenant_id, tipo, nombre)`.
Guarda lo que hoy son diccionarios en código (A:apps/api/src/services/excel_loader.py:51-166).

#### `conversacion`, `mensaje`, `mensaje_herramienta`

[HOY] la conversación no se persiste: el cliente manda el historial en cada llamada
(A:apps/api/src/services/chatbot_service.py:638-648); el agente sólo puede invocar
herramientas definidas en código que delegan en servicios probados
(A:apps/api/src/services/chatbot_service.py:1-5,387-398).

`conversacion`: `id`, `tenant_id`, `canal_id` (FK), `usuario_id` (FK),
`identificador_externo` (hilo/chat del canal), `estado` (`abierta`, `cerrada`),
`iniciada_en`, `ultima_actividad_en`, `resumen` (texto generado para contexto).
Índice `(tenant_id, usuario_id, ultima_actividad_en)`.

`mensaje`: `id`, `conversacion_id`, `rol` (`usuario`, `asistente`, `sistema`),
`contenido`, `contenido_externo_id` (id del mensaje en el canal), `modelo`,
`tokens_entrada`, `tokens_salida`, `latencia_ms`, `creado_en`.

`mensaje_herramienta`: `id`, `mensaje_id`, `orden`, `nombre` (`obtener_sugerido`,
`stock_producto`, `crear_ajuste_manual`, ...), `argumentos` jsonb, `resultado_resumen`
jsonb, `duracion_ms`, `error`, `entidad_afectada`, `entidad_id`. Toda herramienta que
escribe (crear ajuste, aprobar pedido) también deja fila en `auditoria` con
`canal = whatsapp|teams`.

### 3.7 Facturación y uso

- `plan` y `suscripcion` (3.1).
- `uso`: `id`, `tenant_id`, `periodo` (mes), `metrica` (`ubicaciones_activas`,
  `productos_activos`, `usuarios_activos`, `corridas`, `mensajes_agente`,
  `filas_importadas`, `almacenamiento_mb`), `valor`, `calculado_en`. Único
  `(tenant_id, periodo, metrica)`. Origen: sistema (job diario).
- `limite_evento`: `tenant_id`, `metrica`, `limite`, `valor`, `ocurrido_en`,
  `accion` (`aviso`, `bloqueo`). Para explicar por qué se rechazó una corrida o una
  carga.
- Las métricas de ahorro (panel de ahorro) no son facturación, pero se calculan con
  las mismas tablas: `sugerido` vs `orden_compra_linea` vs `venta` por corrida.

---

## 4. Diagrama entidad-relación (entidades principales)

```mermaid
erDiagram
    EMPRESA ||--o{ SUSCRIPCION : tiene
    PLAN ||--o{ SUSCRIPCION : define
    EMPRESA ||--o{ MEMBRESIA : agrupa
    USUARIO ||--o{ MEMBRESIA : participa
    MEMBRESIA ||--o{ MEMBRESIA_UBICACION : alcanza
    UBICACION ||--o{ MEMBRESIA_UBICACION : limita
    EMPRESA ||--o{ INVITACION : emite
    EMPRESA ||--o{ CREDENCIAL_SERVICIO : autoriza
    EMPRESA ||--o{ CANAL_CONVERSACIONAL : vincula
    CANAL_CONVERSACIONAL ||--o{ CONVERSACION : origina
    USUARIO ||--o{ CONVERSACION : sostiene
    CONVERSACION ||--o{ MENSAJE : contiene
    MENSAJE ||--o{ MENSAJE_HERRAMIENTA : invoca

    EMPRESA ||--o{ UBICACION : opera
    UBICACION |o--o{ UBICACION : abastecida_desde
    UBICACION ||--o{ BODEGA : subdivide
    EMPRESA ||--o{ CATEGORIA : clasifica
    EMPRESA ||--o{ PRODUCTO : vende
    CATEGORIA |o--o{ PRODUCTO : agrupa
    PRODUCTO ||--o{ PRODUCTO_EQUIVALENCIA : reemplaza
    EMPRESA ||--o{ PROVEEDOR : compra_a
    PRODUCTO ||--o{ PRODUCTO_PROVEEDOR : se_compra
    PROVEEDOR ||--o{ PRODUCTO_PROVEEDOR : suministra
    PROVEEDOR ||--o{ LISTA_PRECIO_PROVEEDOR : publica
    LISTA_PRECIO_PROVEEDOR ||--o{ LISTA_PRECIO_LINEA : detalla
    PRODUCTO ||--o{ MINIMO_OBLIGATORIO : exige

    IMPORTACION ||--o{ VENTA : carga
    IMPORTACION ||--o{ STOCK : carga
    IMPORTACION ||--o{ ORDEN_COMPRA : carga
    IMPORTACION ||--o{ IMPORTACION_ERROR : reporta
    PLANTILLA_MAPEO |o--o{ IMPORTACION : guia
    PRODUCTO ||--o{ VENTA : registra
    UBICACION ||--o{ VENTA : registra
    PRODUCTO ||--o{ STOCK : tiene
    UBICACION ||--o{ STOCK : tiene
    BODEGA |o--o{ STOCK : detalla
    PROVEEDOR ||--o{ ORDEN_COMPRA : recibe
    ORDEN_COMPRA ||--o{ ORDEN_COMPRA_LINEA : contiene
    PRODUCTO ||--o{ ORDEN_COMPRA_LINEA : pide
    ORDEN_COMPRA ||--o{ RECEPCION : recibe
    RECEPCION ||--o{ RECEPCION_LINEA : contiene

    EMPRESA ||--o{ CONFIGURACION_MODELO : calibra
    CONFIGURACION_MODELO ||--o{ CORRIDA : parametriza
    CORRIDA ||--o{ SUGERIDO : produce
    PRODUCTO ||--o{ SUGERIDO : evalua
    UBICACION ||--o{ SUGERIDO : evalua
    SUGERIDO ||--o{ SUGERIDO_SERIE_MENSUAL : explica
    CORRIDA ||--o{ TRASLADO_SUGERIDO : propone
    CORRIDA ||--o{ LEAD_TIME_CALCULADO : mide

    PRODUCTO ||--o{ AJUSTE_MANUAL : ajusta
    UBICACION ||--o{ AJUSTE_MANUAL : ajusta
    REGLA_RECURRENTE |o--o{ AJUSTE_MANUAL : genera
    AJUSTE_MANUAL }o--o| ORDEN_COMPRA_LINEA : cerrada_por

    CORRIDA ||--o{ PEDIDO : origina
    PROVEEDOR |o--o{ PEDIDO : destinatario
    PEDIDO ||--o{ PEDIDO_LINEA : contiene
    SUGERIDO |o--o{ PEDIDO_LINEA : respalda
    PEDIDO |o--o| ORDEN_COMPRA : emite
    UBICACION ||--o{ REQUERIMIENTO : solicita
    REQUERIMIENTO ||--o{ REQUERIMIENTO_LINEA : contiene
    REQUERIMIENTO_LINEA |o--o| PEDIDO_LINEA : se_compra_en

    EMPRESA ||--o{ AUDITORIA : registra
    EMPRESA ||--o{ NOTIFICACION : avisa
    NOTIFICACION ||--o{ NOTIFICACION_LECTURA : leida_por
    EMPRESA ||--o{ USO : consume
```

---

## 5. Mapeo de importación

### 5.1 Reglas generales de tolerancia (heredadas del prototipo)

- Cabeceras normalizadas antes de comparar: minúsculas, sin tildes, sin `? ( ) % $`,
  espacios/guiones/barras/puntos a `_` (A:apps/api/src/services/excel_loader.py:37-46).
  El motor usa una variante más agresiva (sólo alfanuméricos) y prefiere la
  coincidencia literal cuando dos columnas normalizan igual
  (B:apps/api/src/motor/lectores_excel.py:41-64).
- Formatos aceptados: `.csv`, `.xlsx`, `.xlsm` (A:apps/api/src/services/excel_loader.py:505-513).
  El delimitador del CSV se detecta mirando la línea de cabeceras (`;` vs `,`)
  (A:apps/api/src/services/excel_loader.py:277-278); se lee en `utf-8-sig`
  (A:apps/api/src/services/excel_loader.py:272).
- La fila de encabezados puede no ser la primera: se escanean hasta 40 filas buscando
  la que contenga las columnas obligatorias (B:apps/api/src/motor/lectores_excel.py:14-20,33,100-124).
- Números con formato local: punto de miles y coma decimal se normalizan
  (A:apps/api/src/services/excel_loader.py:198-212; B:apps/api/src/motor/pipeline.py:160-175).
- Fechas: `dd/mm/aaaa`, ISO, datetime de Excel o serial numérico de Excel
  (B:apps/api/src/motor/lectores_excel.py:167-188).
- Booleanos: `si/sí/true/verdadero/1/x` y `no/false/falso/0`
  (A:apps/api/src/services/excel_loader.py:220-230).
- Períodos `YYYYMM` llegan a veces como número `202607.0` desde Excel y se corrigen
  (A:apps/api/src/services/excel_loader.py:191-195,233-240).
- Códigos con espacio final se recortan para el cruce (B:apps/api/src/motor/lectores_excel.py:152-156).
- Guarda anti-destrucción: si una carga trae menos del 70 % de las filas del snapshot
  vigente se aborta y se conserva el anterior (A:apps/api/src/services/excel_loader.py:418-432;
  A:apps/api/src/config.py:59-62); una carga vacía de stock o tránsito no borra lo que
  hay (A:apps/api/src/services/transito_service.py:64-68).
- Chequeos post-carga que avisan sin bloquear: unidades anómalas (> 10.000, típico
  de unidad de medida corrupta) y % de filas con sugerido sin proveedor
  (A:apps/api/src/services/excel_loader.py:472-493; A:apps/api/src/config.py:63-65).
- Las columnas sin mapeo se informan como ignoradas; el prototipo reconoce que ese
  aviso "nadie lo leyó" y se perdieron columnas útiles durante meses
  (A:apps/api/src/models/sugerido.py:33-34). [MEJORA] las columnas ignoradas van a
  `importacion.columnas_ignoradas` y se muestran en pantalla antes de confirmar.

[MEJORA] Flujo de importación en dos pasos: (1) subir y previsualizar (detección de
cabeceras, mapeo propuesto con la `plantilla_mapeo` de la empresa, conteo de errores
por fila), (2) confirmar y aplicar. Toda fila rechazada queda en `importacion_error`
con fila, columna, valor y código.

### 5.2 Plantilla: Ventas

Granularidad mínima: una fila por producto × ubicación × día (o por línea de
documento si el cliente lo tiene). Ver decisión abierta 6.1.

| Columna | Oblig. | Tipo | Validación por fila | Alias que aceptaba el prototipo |
|---|---|---|---|---|
| producto | sí | texto | Existe en `producto` o se crea como "pendiente de completar" | `producto`, `codigo`, `codigo_producto` (A:apps/api/src/services/ventas_loader.py:22-24) |
| ubicacion | sí | texto | Resuelve por `ubicacion_alias`; si no, error `ubicacion_desconocida` | `sucursal`, `sucursal_id`, `sucursalid`, `nombre_sucursal` (A:apps/api/src/services/ventas_loader.py:25-28) |
| fecha | sí (o `periodo`) | fecha | Formatos de 5.1; no futura | motor: `Fecha` (B:apps/api/src/motor/lectores_excel.py:287) |
| periodo | alternativa | YYYYMM | 6 dígitos | `periodo`, `mes`, `anio_mes` (A:apps/api/src/services/ventas_loader.py:29-31) |
| cantidad | sí | número | Puede ser negativa (devolución) | `cantidad`, `cantidad_vendida`, `venta`, `ventas`, `unidades` (A:apps/api/src/services/ventas_loader.py:32-36) |
| monto_neto | no | número | | motor: `Total Neta` (B:apps/api/src/motor/lectores_excel.py:296) |
| tipo_documento | no | texto | Si está en la lista de "documentos que restan", invierte el signo | motor: `tipoDocto` (B:apps/api/src/motor/lectores_excel.py:289; B:apps/api/src/motor/parametros.py:36-40) |
| canal / tipo_venta | no | texto | | motor: `Tipo-Venta` (B:apps/api/src/motor/lectores_excel.py:286) |
| descripcion | no | texto | Completa `producto.descripcion` si está vacía | motor: `Descripcion Producto` (B:apps/api/src/motor/lectores_excel.py:294) |
| tipo_producto | no | texto | Filtra lo no comprable (servicios, mano de obra) | motor: `tipoproducto` (B:apps/api/src/motor/lectores_excel.py:290,300-314) |
| entidad_legal | no | texto | | motor: `Empresa` (B:apps/api/src/motor/lectores_excel.py:291) |

Obligatorias en el prototipo: producto, sucursal y mes (A:apps/api/src/services/ventas_loader.py:71);
en el motor: Producto, Cantidad, tipoDocto, tipoproducto (B:apps/api/src/motor/lectores_excel.py:328).

### 5.3 Plantilla: Stock

| Columna | Oblig. | Tipo | Validación por fila | Alias del prototipo |
|---|---|---|---|---|
| producto | sí | texto | Existe o se crea pendiente | `producto`, `codigo` (A:apps/api/src/services/stock_loader.py:20-21) |
| ubicacion | sí* | texto | Resuelve por alias; *puede derivarse de `bodega` si la bodega ya está asignada | `sucursal`, `sucursalid`, `sucursal_id` (A:apps/api/src/services/stock_loader.py:23-25) |
| bodega | no | texto | Alta automática en `bodega` con `tipo` sin clasificar | `bodega` (A:apps/api/src/services/stock_loader.py:22) |
| cantidad | sí | número | ≥ 0 salvo que la empresa permita negativos | `stock`, `cantidad` (A:apps/api/src/services/stock_loader.py:26-27) |
| fecha_corte | no | fecha | Default: fecha de la carga | [MEJORA] |
| costo_unitario | no | número | > 0; 0 o negativo se ignora con aviso (B:apps/api/src/motor/pipeline.py:132-134,149) | motor: `Costo` (B:apps/api/src/motor/pipeline.py:137-140) |
| entidad_legal | no | texto | | `origen`, `empresa` (A:apps/api/src/services/stock_loader.py:28-29) |

Obligatoria en el prototipo: sólo `producto` (A:apps/api/src/services/stock_loader.py:64).

### 5.4 Plantilla: Productos (maestro)

| Columna | Oblig. | Tipo | Validación | Alias / origen en el prototipo |
|---|---|---|---|---|
| codigo | sí | texto | Único por empresa; se guarda original y normalizado | `Producto` (B:apps/api/src/motor/lectores_excel.py:417; A:apps/api/src/services/excel_loader.py:52-54) |
| descripcion | sí | texto | | `Glosa`, `Descripción`, `descripcion`, `descripcion_corta` (B:apps/api/src/motor/lectores_excel.py:417,767; A:apps/api/src/services/excel_loader.py:55-56) |
| categoria | no | texto | Alta automática en `categoria` | `Categoria`, `Familia` (B:apps/api/src/motor/lectores_excel.py:417); `familia`, `subfamilia`, `categoria`, `sub_categoria` (A:apps/api/src/models/producto_catalogo.py:27-32) |
| marca | no | texto | | `filtro1_final`, `filtro1`, `marca` (A:apps/api/src/services/excel_loader.py:97-99) |
| unidad_medida | no | texto | | `Unidad`, `unidad_medida`, `unidad_de_medida` (B:apps/api/src/motor/lectores_excel.py:417; A:apps/api/src/services/excel_loader.py:102-103) |
| procedencia | no | enum | `nacional`/`importado` | `Procedencia`, `es_importado`, `tipo_origen` (B:apps/api/src/motor/lectores_excel.py:772; A:apps/api/src/services/excel_loader.py:100-101) |
| costo | no | número | > 0 | `Costo`, `costo_unitario` (B:apps/api/src/motor/lectores_excel.py:769; A:apps/api/src/services/excel_loader.py:118) |
| precio_venta | no | número | | `Precio Venta` (B:apps/api/src/motor/lectores_excel.py:770) |
| proveedor_principal | no | texto | Alta en `proveedor` y `producto_proveedor` | `proveedor` (A:apps/api/src/services/excel_loader.py:96) |
| comprable | no | booleano | Default sí | [MEJORA]; hoy es una lista fija de exclusiones (B:apps/api/src/motor/parametros.py:27-34) |
| reemplaza_a / reemplazado_por | no | texto | Alta en `producto_equivalencia` | `Reem1..Reem3`, `reemplazo` (B:apps/api/src/motor/lectores_excel.py:492-497; A:apps/api/src/models/producto_catalogo.py:53) |
| atributos adicionales | no | | Van a `producto.atributos` | sub_modelo, cilindrada, combustible, año (A:apps/api/src/models/producto_catalogo.py:45-49) |

### 5.5 Plantilla: Proveedores y producto-proveedor

| Columna | Oblig. | Tipo | Validación | Origen en el prototipo |
|---|---|---|---|---|
| razon_social | sí | texto | Única normalizada por empresa | `Razón Social Proveedor` en las OC (B:apps/api/src/motor/lectores_excel.py:208) |
| codigo_proveedor | no | texto | | [MEJORA] |
| identificador_fiscal | no | texto | | [MEJORA] |
| tipo | no | enum | nacional/importado | derivado del tipo de seguimiento (B:apps/api/src/motor/parametros.py:175-176) |
| lead_time_default_dias | no | entero | 0–365 | hoy un único fallback global (A:apps/api/src/models/configuracion_modelo.py:54) |
| producto | no | texto | Para la fila producto-proveedor | deducido de OC (A:apps/api/src/models/proveedor_producto.py:24-37) |
| sku_proveedor | no | texto | | `sku_proveedor.sku` (A:apps/api/src/models/sku_proveedor.py:20-34) |
| moq / multiplo | no | número | ≥ 0 | [MEJORA] |
| costo / moneda | no | | | [MEJORA] |

### 5.6 Plantilla: Órdenes de compra abiertas (y recepciones)

| Columna | Oblig. | Tipo | Validación | Columna que leía el motor |
|---|---|---|---|---|
| numero_oc | sí | texto | Única por empresa; varias filas = varias líneas | `N° Orden de Compra` / `N° Documento Base` (B:apps/api/src/motor/lectores_excel.py:211,247) |
| producto | sí | texto | Existe | `Producto` (B:apps/api/src/motor/lectores_excel.py:201) |
| proveedor | sí | texto | Alta automática | `Razón Social Proveedor` (B:apps/api/src/motor/lectores_excel.py:208) |
| ubicacion_destino | no | texto | Nulo = desconocida | `Sucursal` (no `Código Local`) (B:apps/api/src/motor/lectores_excel.py:202-207) |
| fecha_oc | sí | fecha | No futura | `Fecha Orden de Compra` / `Fecha Documento Base` (B:apps/api/src/motor/lectores_excel.py:210,246) |
| cantidad_pedida | sí | número | > 0 | `Cantidad` (B:apps/api/src/motor/lectores_excel.py:212) |
| cantidad_recibida | no | número | ≤ pedida | [MEJORA] |
| fecha_recepcion | no | fecha | ≥ fecha_oc (B:apps/api/src/motor/lead_time_proveedor.py:31) | `Fecha Documento P/E` / `Fecha Documento Recepción` / `Fecha Recepción` (B:apps/api/src/motor/lectores_excel.py:216,234,248) |
| estado | no | texto | Se mapea a `pendiente`/`recibida`/`cancelada`; "pendiente" es lo que cuenta como tránsito (B:apps/api/src/motor/sugerido.py:92,100) | `Estado Orden de Compra`, `Estado Documento Base` (B:apps/api/src/motor/lectores_excel.py:213-214) |
| motivo | no | texto | Permite excluir pedidos especiales del tránsito (B:apps/api/src/motor/parametros.py:196-200) | `Motivo Compra` (B:apps/api/src/motor/lectores_excel.py:209) |
| costo_unitario | no | número | | [MEJORA] |

Contrato mínimo que ya usaba la plataforma para cerrar ajustes: producto, sucursal,
n_oc, fecha_oc, cantidad (A:apps/api/src/services/oc_service.py:66-90).

### 5.7 Plantilla: Lista pegada de ajustes (del portapapeles)

Columnas `producto`, `sucursal`, `unidades`, `dias`, `mantener`, separadas por
tabulador, `;` o `|`, con encabezado opcional y alias como `sku`, `item`, `local`,
`tienda`, `qty`, `cobertura`, `stock objetivo`, `nivel`
(A:apps/api/src/services/carga_manual_service.py:8-13,29-44). Se conserva como
plantilla de `ajuste_manual` masivo.

### 5.8 Referencia: alias del contrato del sugerido (sólo para migrar clientes del prototipo)

El diccionario `HEADER_ALIASES` del prototipo acepta ~110 cabeceras para la tabla
`sugerido` (A:apps/api/src/services/excel_loader.py:51-166), incluidas variantes de
la herramienta de BI anterior (`total_sugerido`, `stock_activo`, `stock_en_transito`,
`comprar_en_cd`: A:apps/api/src/services/excel_loader.py:161-165) y de los Excel que
exporta la propia plataforma (`tipo_de_precio`: A:apps/api/src/services/excel_loader.py:87-89).
En el SaaS nuevo el sugerido **no se importa**: lo calcula el motor interno. Este
diccionario sólo sirve como `plantilla_mapeo` de migración para un cliente que ya
tenga el prototipo.

---

## 6. Decisiones abiertas para el documento de requerimientos

### 6.1 Granularidad de la venta: diaria vs. mensual vs. documento

[HOY] el motor trabaja con la venta línea a línea y agrega por mes
(B:apps/api/src/motor/demanda.py:64-68); la plataforma guarda mensual
(A:apps/api/src/models/venta_mensual.py:13-26) y un módulo semanal aparte
(A:apps/api/src/models/canal_digital.py:51-77). Propuesta: `venta` diaria como
mínimo exigible (permite semanas, meses y estacionalidad intra-mes) con
`venta_documento` opcional. Decidir: ¿se acepta mensual para clientes que no pueden
exportar más? Si sí, el motor debe degradar (sin desviación semanal) y marcarlo en
`corrida.resumen`.

### 6.2 Multi-moneda

[HOY] todo es una sola moneda implícita (columnas `_clp`:
A:apps/api/src/models/sugerido.py:110). Propuesta: moneda base por empresa; costos y
listas de proveedor con `moneda` explícita y tabla `tipo_cambio`
(`tenant_id`, `moneda`, `fecha`, `valor`) para valorizar. Decidir: ¿se muestra el
valor en moneda base solamente o también en la del proveedor?

### 6.3 Zona horaria y calendario por empresa

[HOY] las fechas se guardan en UTC y una regla puntual convierte a la zona de un
país para comparar "el día" de una OC (A:apps/api/src/services/oc_service.py:37,55-63);
los días hábiles por mes son un parámetro (A:apps/api/src/models/configuracion_modelo.py:65).
Propuesta: `empresa.zona_horaria` obligatoria, `calendario_feriados` por empresa, y
que "día de corte", "mes cerrado" y los disparos de reglas recurrentes se calculen en
esa zona. Decidir: ¿los lead times se miden en días corridos o hábiles?

### 6.4 Retención de historia

[HOY] 60 días de foto diaria y sólo filas con actividad (A:apps/api/src/config.py:96-99;
A:apps/api/src/models/sugerido_snapshot.py:9-11). Propuesta: retención por plan
(`plan.limites.retencion_dias`), corridas publicadas completas durante N meses,
compactación a resumen diario después, y conservación indefinida de `orden_compra`,
`venta` y `auditoria`. Decidir los valores por plan y si el cliente puede exportar
antes de la purga.

### 6.5 Identidad del producto: código del ERP vs. código normalizado

[HOY] el cruce con listas de proveedor y el agrupamiento usan claves normalizadas
(B:apps/api/src/motor/lectores_excel.py:511-527; A:apps/api/src/models/sku_proveedor.py:9-12)
y el ERP tolera espacios finales (A:apps/api/src/models/precio_producto.py:41-46).
Decidir: ¿la unicidad es por `codigo` exacto o por `codigo_normalizado`? Propuesta:
ambas, y una importación que traiga dos códigos distintos con la misma clave
normalizada se marca como aviso, no error.

### 6.6 Empresa con varias razones sociales o varias "unidades de negocio"

[HOY] el prototipo marca filas por "empresa del grupo" (A:apps/api/src/models/sugerido.py:19-20;
A:apps/api/src/models/stock_transito.py:34-37; A:apps/api/src/models/stock_unificado.py:26)
y suma el stock de ambas para el sugerido (B:apps/api/src/motor/sugerido.py:46-57).
Decidir: ¿`entidad_legal` dentro de una empresa (comparten productos y motor) o dos
tenants (aislados)? Propuesta: `entidad_legal` opcional, con regla configurable de si
el stock/tránsito de otra entidad cuenta.

### 6.7 Ubicaciones que consolidan en el CD y ubicaciones excluidas

[HOY] listas fijas en el motor (B:apps/api/src/motor/parametros.py:16-24,60-62).
Propuesta: `ubicacion.participa_en_sugerido` y `ubicacion.consolida_en_id`. Decidir
quién puede cambiar eso (admin de empresa) y si el cambio exige nueva corrida.

### 6.8 Mínimos por ubicación y el concepto de "ubicación con taller"

[HOY] una lista fija de sucursales (A:apps/api/src/services/instock_service.py:43) y
un mínimo por producto sin ubicación (A:apps/api/src/models/repuesto_instock.py:13-15).
Propuesta: `ubicacion.exige_minimos` + `minimo_obligatorio.ubicacion_id` opcional.
Decidir si el mínimo se aplica como piso del sugerido (hoy sí:
A:apps/api/src/services/nivel_maximo.py:26-32 para el nivel máximo y la regla
análoga para el mínimo) o como alerta.

### 6.9 Qué parte del cálculo es por empresa, por categoría o por ubicación

[HOY] una sola configuración por empresa (A:apps/api/src/models/configuracion_modelo.py:30-85)
más parámetros por bodega en un módulo aparte (A:apps/api/src/models/canal_digital.py:23-48).
Propuesta: `configuracion_modelo.alcance_tipo`. Decidir el orden de precedencia y si
el usuario puede simular antes de publicar (tipo de corrida `simulacion`).

### 6.10 Cierre automático de ajustes por OC

[HOY] un ajuste de una sola vez se cierra cuando aparece una OC del mismo producto y
ubicación, de fecha igual o posterior y con al menos esas unidades, sin saber si la
OC tenía relación (A:apps/api/src/services/oc_service.py:11-23). Decidir: ¿se mantiene
como heurística con posibilidad de "reabrir", o el pedido emitido desde la
plataforma enlaza la línea (`pedido_linea.ajuste_manual_id`) y la heurística queda
sólo para OC hechas fuera?

### 6.11 Módulos fuera del núcleo

El prototipo trae módulos que no son del sugerido de compras: lista de precios de
venta al ERP (`precio_producto`, `precio_override`, `precio_cambio`, `precio_envio`,
`precio_baja`, `politica_precio`: A:apps/api/src/models/__init__.py:28-32), inventario
cíclico (A:apps/api/src/models/inventario_ciclico.py:1-9), reposición semanal de un
canal de e-commerce (A:apps/api/src/models/canal_digital.py:1-14) y exportación de una
planilla de post-venta (B:apps/api/src/models/post_venta.py:1-8). Decidir cuáles
entran al alcance del SaaS, en qué plan, y confirmar que el modelo canónico de
arriba los soporta como extensiones (todos cuelgan de producto, ubicación, bodega y
proveedor).

### 6.12 Agente conversacional: alcance de escritura

[HOY] el agente sólo lee (herramientas de consulta: A:apps/api/src/services/chatbot_service.py:387-398).
Decidir qué acciones de escritura se permiten por canal y rol (crear ajuste, aprobar
pedido, pedir corrida), si requieren confirmación explícita en el mismo canal, y cómo
se vincula un número de teléfono a un usuario (`canal_usuario_vinculo`) sin exponer
datos de otra empresa.

### 6.13 Identificador de ubicación en los archivos del cliente

[HOY] la ubicación llega como nombre con grafías distintas por fuente
(B:apps/api/src/motor/lectores_excel.py:202-207,317-325; A:apps/api/src/services/compras_service.py:52-58).
Decidir si se exige un código de ubicación en todas las plantillas o se acepta el
nombre con `ubicacion_alias` y una pantalla de "ubicaciones sin asignar" antes de la
primera corrida.
