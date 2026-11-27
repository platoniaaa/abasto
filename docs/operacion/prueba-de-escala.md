# Prueba de escala: ¿aguanta Abasto 300 empresas?

Fecha: 20-11-2026. Rama `proto/escala` (medida desde `proto/flujo-compra` en a3f7e13; después rebasada sobre la punta de
`proto/flujo-compra` con los arreglos de la revisión, al final). Todo con datos sintéticos (`infra/escala/`),
en un PostgreSQL 17 propio de la prueba (puerto 20990) y una API propia (puerto 8090). Nada de esto tocó la app del fundador.

## Resumen en una página

- **Con los arreglos de esta rama, una empresa de cualquier tamaño ya calcula** (antes las medianas y grandes fallaban siempre).
  Pero **la flota de 300 todavía no cabe en una noche ni en un servidor chico**: el motor, la RLS por sucursal y las pantallas
  que devuelven la corrida entera son los tres límites. Abajo están medidos y con el arreglo propuesto.
- Arreglos hechos (todos con prueba; en la pequeña y la mediana el motor dio la misma huella SHA-256 antes y después, ver
  «Pruebas» para lo que cubría esa huella y lo que no se comparó):
  1. El cálculo ya no muere a los 60 s: la conexión quedaba ociosa dentro de la transacción mientras Python armaba la foto de
     entrada y calculaba, y PostgreSQL la cortaba (`idle_in_transaction_session_timeout`). **Toda empresa con más de ~8.000
     pares producto × sucursal fallaba cada noche.**
  2. El motor corre en un hilo: la API ya no se congela mientras calcula (el trabajador vive dentro de la API).
  3. La consulta de pares del cálculo: de **más de 32 min a 37 s** (10 sucursales) y de 41 s a 1,9 s (3 sucursales).
  4. Índices por empresa y fecha: el `min/max` de fechas pasó de **104 s a 0,02 s** (grande) y de 4,5 s a 0,03 s (pequeña).
  5. El detalle de una sugerencia lee una fila (antes leía la corrida entera y buscaba en Python).
  6. La subida de una planilla se lee en un hilo (antes congelaba la API durante minutos).
  7. El resultado del motor se guarda de a 400 filas por sentencia (31 s → 22 s en una mediana).
- Pendientes que mandan (detalle en «Riesgos pendientes»): la RLS por sucursal llama una función por fila (35 veces más lento
  un `count(*)`; el arreglo está probado y medido, falta revisarlo por seguridad); `GET /sugerencias` y Datos/Inicio de una
  empresa grande no responden en los 15 s de la API; el lector de Excel usa 6 GB y 7 min para 90.000 filas; la corrida nocturna
  es un solo bucle (12 h en este equipo para la flota completa); `resultado_motor` crece ~12 GB por noche sin retención.

## Cómo se midió

**Equipo**: portátil Windows 11, Intel i9-8950HK (6 núcleos), 32 GB, compartido con otros agentes durante toda la prueba (CPU
al ~50 % de base). Un `count(*)` de 3 millones de filas toma 1,2 s aquí; en un servidor actual tomaría ~0,25 s (estimado, no
medido en un servidor). **Ese factor no vale para el motor**: el motor y la foto de entrada son Python de un solo hilo, y un
núcleo de servidor actual rinde ~1,3 a 1,8 veces uno de este i9. Así que los tiempos de servidor de este informe son
**estimaciones de orden de magnitud**: para la base, aquí ÷ 2 a 3; para el motor y la corrida nocturna, aquí ÷ 1,3 a 1,8.
PostgreSQL con `shared_buffers = 2GB`, `work_mem = 32MB`, `pg_stat_statements`.

**Flota sintética** (`infra/escala/flota.py`, semilla 20261120, reproducible): 300 empresas, 210 pequeñas (1 sucursal,
~2.000 productos), 75 medianas (3 a 5 sucursales, ~5.000 productos), 15 grandes (10 sucursales, ~15.000 productos), cada una
con 12 a 24 meses de ventas diarias de lunes a sábado. Rotación: 10 % rápida, 25 % media, 40 % lenta y 25 % sin movimiento;
20 % estacional; las sucursales que no son la principal trabajan el 70 % del catálogo.

**Cargadas en la base**: 228 empresas (las 210 pequeñas, 15 medianas y 3 grandes), **72 millones de filas de venta**, 0,9
millones de fotos de stock. La tabla `venta` ocupa 30 GB (10 GB de datos y 18,5 GB de índices). Las 72 empresas que faltan se
extrapolan: la carga con COPY va a ~15.000 filas por segundo por proceso en este equipo y la flota completa (244 millones de
ventas, ~100 GB) no cabía en la jornada. Con índices por empresa la profundidad de un B-tree crece con el logaritmo de las
filas, así que los planes no deberían cambiar; pero el tamaño de tablas e índices crece en forma lineal (30 GB → ~100 GB contra
32 GB de RAM y `shared_buffers` de 2 GB): baja la tasa de aciertos en caché y los tiempos por empresa con la flota completa
pueden ser peores que los medidos aquí. Las 75 medianas se extrapolan de una sola mediana medida (n.º 211): tómalo como un
punto, no como un promedio.

**Herramientas** (todas en `infra/escala/`, con `--help`):

| Script | Qué mide |
|---|---|
| `generar.py` | Carga reanudable de la flota con COPY, en paralelo por empresa |
| `medir_motor.py N` | Un cálculo como el trabajador: rol `abasto_worker`, RLS, tiempos de espera de producción; fases, memoria pico y huella |
| `medir_nocturna.py` | `abastin.revisar_empresas` real (un bucle) o K procesos con un trabajo por empresa |
| `medir_carga.py N` | Escribir, leer (`lector.analizar`) y guardar una planilla de ventas grande |
| `medir_rutas.py` | N usuarios concurrentes (asyncio + httpx) contra una API propia con un JWKS efímero |
| `consultas.py N` | `EXPLAIN ANALYZE` de las consultas del cálculo e Inicio, con RLS y sin ella |

## Resultados

### Cálculo de una empresa (motor y su lectura), después de los arreglos

| Empresa | Pares | Total | Foto de entrada | Motor | Guardar | Memoria pico |
|---|---|---|---|---|---|---|
| Pequeña (n.º 2, 1 sucursal) | 2.033 | 27 s | 3 s | 11 s | 5 s | 0,2 GB |
| Mediana (n.º 211, 3 sucursales) | 12.287 | 146–184 s | 21–27 s | 93–117 s | 22 s | 0,7 GB |
| Grande (n.º 296, 10 sucursales) | 114.341 | 1.507 s (25 min) | 282 s | 818 s | 318 s* | **4,9 GB** |

\* Antes del guardado por lotes; con lotes debería bajar ~30 %. El motor cuesta 5,5 a 9,5 ms por par en este equipo.

Antes de los arreglos la mediana tardaba 352 s y **fallaba** con los tiempos de producción (el motor pasa de 60 s), y la grande
no terminó en 32 min (se quedó en la consulta de pares).

**Dónde se va el motor** (perfil de la pequeña): el 50 % es `Calendario.dias_habiles_mes`, que se llama 38 veces por par y
recorre el mes día a día (75.940 llamadas, 2,6 millones de `es_habil`). Guardar ese resultado por (año, mes) en cada
calendario debería dejar el motor en la mitad. Está en `packages/engine` (de otro agente): no se tocó.

### Corrida nocturna (`abastin.revision_diaria`)

| Prueba | Empresas | Tiempo |
|---|---|---|
| `revisar_empresas` tal cual (un bucle) | 12 pequeñas | 455 s (38 s por empresa) |
| 4 procesos, un trabajo por empresa | 12 pequeñas | 163 s (2,8 veces más rápido; ~250 MB por proceso) |

Extrapolado a la flota completa con los tiempos de arriba: 210 × 35 s + 75 × 190 s + 15 × ~1.400 s ≈ **42.600 s = 11,8 h en
este equipo; en servidor, ~6,6 a 9 h** (÷ 1,3 a 1,8: es casi todo motor de un solo hilo), porque hoy es un solo bucle. Con
4 procesos, ~2,3 a 3,2 h en servidor. Son estimaciones de orden de magnitud (una sola mediana medida, ver «Cómo se midió»).
Las grandes necesitan ~5 GB cada una mientras calculan.

### Carga de un Excel grande (ventas de 12 meses de una pequeña)

90.249 filas, 1,6 MB: escribir 52 s, **leer 408 s con 6,1 GB de memoria**, guardar 59 s. El 75 % de la lectura es openpyxl
creando celdas: `lector.filas_acotadas` itera con `max_col=256` en modo normal, y openpyxl crea 256 celdas por fila aunque la
hoja tenga 4 columnas (3,77 millones de celdas para 14.718 filas). Usar `max_col=min(MAX_COLUMNAS_HOJA, hoja.max_column)` o
abrir siempre en solo lectura lo bajaría ~60 veces. Está en `compras/lector.py` (de otro agente): no se tocó. La carga en dos
pasos (`cargas_previas`) lee dentro de la transacción, así que además choca con la espera de 60 s.

### Rutas con 50 usuarios concurrentes (una API, pool de 10 conexiones)

35 pequeñas, 12 medianas y 2 grandes, una persona por empresa, un pedido por segundo cada una, 150 s:

| Ruta | p50 | p95 | Errores 503 | Tamaño medio |
|---|---|---|---|---|
| `/sesion` | 7,9 s | 28 s | 5 % | 1 KB |
| `/indicadores/tablero` | 17 s | 33 s | 29 % | 4 KB |
| `/cargas/resumen` | 13 s | 33 s | 26 % | 0,2 KB |
| `/sugerencias` | 11 s | 30 s | 8 % | **3,4 MB** |
| `/abastin/propuestas` | 11 s | 27 s | 1 % | 1,5 MB |
| `/ordenes` | 8 s | 26 s | 1 % | 7 KB |

**3,2 pedidos por segundo en total: no aguanta 50 usuarios.** `pg_stat_statements` lo explica: el 72 % del tiempo de la base
fue `resumen_de_datos` (Inicio y Datos, 4,2 s de media por llamada, por los `count(*)` de ventas y stock con RLS), y la función
`app.sucursal_permitida` se ejecutó **46,6 millones de veces** en 150 s. Una persona sola en la empresa grande recibe 503 en
`/cargas/resumen`, `/indicadores/tablero` y `/sugerencias`: pasan los 15 s de `bd_timeout_api_segundos`.

### Consultas lentas e índices (antes → después, con RLS)

| Consulta | Pequeña | Mediana | Grande |
|---|---|---|---|
| Fechas límite del cálculo (`max/min` de venta y foto) | 4,45 s → 0,03 s | 15,6 s → 0,01 s | 104 s → 0,02 s |
| `resumen_de_datos` (Inicio, Datos) | 7,6 s → 1,0 s | 24 s → 7,1 s | 198 s → 60 s |
| Pares del cálculo (`servicio._ITEMS`) | 1,9 s → 0,7 s | 41 s → 1,9 s | > 32 min → 37 s |

- Índices nuevos (migración `a7d3e5f1b9c2`; en `proto/union-ensayo` cuelga de `b4e6d8f0a2c3`): `venta (empresa_id, fecha)`,
  `foto_stock (empresa_id, fecha_datos)` y `orden_compra_linea (empresa_id, resultado_motor_id)` (llave foránea sin índice que
  Inicio consulta por cada fila de la corrida y que un borrado de corridas viejas recorrería). Crear el de `venta` con 72
  millones de filas tomó 2,5 min.
- La consulta de pares: con la RLS el filtro por empresa es un parámetro (`(SELECT app.empresa_actual())`) y el planificador
  estima pocas filas; con el `UNION` de todas las ventas y el `DISTINCT ON` de todas las fotos elegía un bucle anidado foto × par
  (13.000 millones de comparaciones en la grande). Ahora los pares y la última foto se buscan por índice, par por par.

### Efecto de la RLS

La política por empresa (`empresa_id = (SELECT app.empresa_actual())`) se evalúa una vez por consulta y no cuesta. La de
sucursal (`app.sucursal_permitida(sucursal_id)`, restrictiva) **no se puede expandir en línea** porque la función lleva
`SET search_path = ''` (RF-SEG-004.CA3), así que PostgreSQL la llama fila por fila. Mediana, misma consulta, caché caliente:

| Consulta | Con RLS actual | Sin RLS (`postgres`, filtro explícito) | Con la política propuesta |
|---|---|---|---|
| Leer las ventas del cálculo | 8,6–12 s | 5–9 s | 4,6–5,2 s |
| `count(*)` de ventas | 3,1–10,8 s | 0,1–0,3 s | 0,2 s |

La política propuesta, probada en la base de escala solo sobre `venta` y revertida después: dos funciones sin argumentos
(también `SET search_path = ''`, `STABLE`) en subconsultas escalares, que PostgreSQL evalúa una vez por consulta:
`(SELECT app.todas_las_sucursales()) OR sucursal_id = ANY (coalesce((SELECT app.sucursales_del_contexto()), '{}'::uuid[]))`,
donde `sucursales_del_contexto()` devuelve `NULL` con `todas`. Da lo mismo que hoy en los tres casos (todas, lista, sin
contexto). Toca las 8 políticas de sucursal: no se aplicó porque es un cambio de seguridad que pide su revisión y la carpeta de
pruebas de aislamiento completa.

**Aplicada el 27-11-2026** (T12 de la especificación de ver ventas, stock y compras): revisión `c8e1a3f5b7d9`, en las 10
políticas `<tabla>_sucursal` (las 8 de arriba más `comprometido` y `politica_asignada`). Carpeta `pruebas/aislamiento` completa
(603) y migraciones (212) en verde. Medición con `test_medir_vistas_escala.py` (5.000 productos, 10 sucursales, 12 meses,
2,34 millones de ventas; mediana de 3 vueltas, máximo entre paréntesis):

| Ruta | Antes | Con la política | Más 6 meses con varias sucursales |
|---|---|---|---|
| Stock, Encargado, 10 sucursales | 4,6 s (5,0) | 1,9 s (2,0) | 1,9 s (1,9) |
| Ventas, Administrador, 10 sucursales, 12 meses | 14,9 s (15,4) | 7,3 s (7,7) | 3,6 s (3,7) |
| Ventas, Encargado, 10 sucursales, 12 meses | 503 (17,5 s) | 7,3 s (8,8) | 4,1 s (5,2) |
| Ventas, 1 sucursal, 12 meses | — | 0,5 s (0,6) | 0,5 s (0,6) |

Como Ventas con varias sucursales y 12 meses seguía sobre la meta, la API muestra hasta 6 meses (los últimos del período)
cuando la suma lleva más de una sucursal, y lo avisa en pantalla (`aviso_periodo`). Con una sucursal siguen los 12.

## Qué servidor se necesita

Supuestos: los tiempos de servidor son estimaciones de orden de magnitud (base: aquí ÷ 2 a 3; motor: aquí
÷ 1,3 a 1,8); mezcla de empresas como la de la prueba; cálculo una vez por noche;
el pool de la API en 10 por instancia; retención de `resultado_motor` de 30 días (hoy no existe, ver riesgos).

| | 3 empresas (pilotos) | 50 empresas | 300 empresas |
|---|---|---|---|
| Ventas guardadas | ~3 millones (1–2 GB) | ~45 millones (~20 GB) | ~244 millones (~100 GB) |
| Corrida nocturna (servidor) | minutos | ~1,5 a 2 h en un proceso | ~6,6 a 9 h en un proceso; ~2,3 a 3,2 h con 4 |
| API | 1 instancia, 2 vCPU, 4 GB | 2 instancias, 2 vCPU, 4 GB | 3–4 instancias, 2 vCPU, 4 GB, con PgBouncer |
| Trabajador | dentro de la API sirve | aparte: 4 vCPU, 16 GB | aparte: 2 × (8 vCPU, 32 GB), 4 trabajos cada uno |
| PostgreSQL | 2 vCPU, 4 GB, 20 GB SSD | 4 vCPU, 16 GB, 200 GB SSD | 8–16 vCPU, 64 GB, 1 TB NVMe |

- **Render gratis (512 MB) no alcanza ni para los pilotos** si alguno es mediano o sube una planilla de más de ~10.000 filas:
  el cálculo de una mediana pide 0,7 GB y la lectura de 90.000 filas, 6 GB.
- Para 50 empresas hacen falta sí o sí la política de RLS propuesta, la paginación de `/sugerencias` y sacar los `count(*)` de
  Inicio; sin eso, 50 personas a la vez saturan la base aunque el servidor sea más grande.
- Para 300 hace falta además la corrida nocturna repartida (un trabajo por empresa) y la retención de corridas.

## Riesgos pendientes (en orden)

1. **RLS por sucursal fila por fila.** El mayor costo de la base con usuarios. Arreglo propuesto arriba, medido; requiere
   revisión de seguridad y la carpeta `aislamiento` completa. Dueño: seguridad/BD.
2. **`GET /sugerencias` devuelve la corrida entera** (114.000 filas en la grande; 3,4 MB de media con la mezcla) y pasa los
   15 s. Necesita paginación o filtros en la API y en la web a la vez (cambia el contrato, `openapi.json`). Lo mismo, más
   suave, en `/abastin/propuestas` (1,5 MB) y en `abastin/herramientas._filas`, que le pasa la corrida entera a Abastín.
3. **`resumen_de_datos` cuenta todas las ventas en cada Inicio.** Con la política de RLS propuesta baja de segundos a
   décimas; aun así conviene guardarlo al cargar (por ejemplo en `resumen_empresa`) en vez de contarlo en cada visita.
4. **Lector de Excel**: 6 GB y 7 min para 90.000 filas (arreglo de una línea descrito arriba, en `compras/lector.py`). La carga en
   dos pasos lee dentro de la transacción: con archivos grandes la corta la espera de 60 s.
5. **Motor**: ~7 ms por par; la mitad es `dias_habiles_mes` sin memoria (en `packages/engine/calendario.py`). La foto de
   entrada (`compras/motor_entrada.py`) de una grande toma 4,7 min y 4,9 GB: arma diccionarios de Python con millones de filas.
6. **Corrida nocturna en un solo bucle** (`trabajos/abastin.py`): con la flota completa termina de madrugada o de día. Propuesta:
   que `revision_diaria` solo encole un trabajo `abastin.revisar_empresa` por empresa y que varios trabajadores los tomen
   (medido: 2,8 veces más rápido con 4 procesos). Las grandes, en una cola aparte con concurrencia 1–2 por la memoria.
7. **`resultado_motor` crece sin límite**: ~3,8 KB por fila (la explicación y sus pasos van en cada fila); la flota completa
   escribe 3,3 millones de filas (~12 GB) por noche, unos 4 TB al año. Hace falta decidir cuántas corridas se guardan (las
   OC y los ajustes apuntan a sus filas) y borrar o resumir las viejas; el índice nuevo de `orden_compra_linea` ya deja ese
   borrado barato.
8. **Índices en producción**: resuelto en la revisión: la migración los crea con `CREATE INDEX CONCURRENTLY IF NOT EXISTS`
   fuera de la transacción (no bloquea escrituras) y rehace los que quedaron inválidos por un intento anterior. `venta` tiene
   además dos índices únicos sobre `id` (`pk_venta` y `uq_venta_empresa_id_id`) que pesan casi tanto como la tabla: revisar si
   el segundo hace falta.
9. **`POST /calculos` desde la API** tiene `statement_timeout` de 15 s y, desde la revisión, una espera sin actividad de
   5 min (la de 30 min queda solo para la revisión automática del trabajador): el cálculo manual de una grande no cabe aunque
   el nocturno sí. Conviene que el botón encole el cálculo en el trabajador.
10. Choque de migraciones: resuelto en la revisión. La rama se rebasó sobre `proto/flujo-compra` y la migración de índices
    cuelga ahora de `a7c9e1b3d5f8` (una sola cabeza). En `proto/union-ensayo` la cadena es `b4d6f8a0c2e5 → a9d4c2e7f1b3 →
    b4e6d8f0a2c3 → a7d3e5f1b9c2`.

## Pruebas

- Nuevas: `apps/api/pruebas/bd/test_calculo_largo.py` (la espera se amplía para toda la transacción del cálculo, el bucle sigue
  latiendo mientras el motor calcula y, de control, sin ampliarla PostgreSQL corta la transacción),
  `apps/api/pruebas/cuentas/test_escala_rutas.py` (detalle de sugerencia igual a la lista y aislado, la planilla se lee fuera
  del bucle, pares desde ventas o fotos y última foto) e `infra/escala/pruebas/test_flota.py` (mezcla y reproducibilidad).
- Corridas: `migraciones` (146 pasan; se excluyó la que llama a la CLI de Better Auth con `npx`, que necesita descargar
  paquetes), `aislamiento` (476 pasan) y las de cálculo de `cuentas` (`test_flujo_compra`, `test_carga_marcas_motor`,
  `test_comprador_digital`, `test_traslados`).
- `test_flujo_compra.py::test_flujo_completo_con_numeros_a_mano` falla igual en `a3f7e13` sin ningún cambio de esta rama
  (espera riesgo de quiebre y el motor no lo marca): no es de esta rama.
- Motor antes y después: misma huella SHA-256 de la corrida en la pequeña (`dacbd030…`) y la mediana (`64b0cfee…`) con cada
  arreglo; la consulta de pares nueva devuelve las mismas filas que la vieja en ambas. **Alcance**: esa huella cubría 29 de las
  ~50 columnas de `resultado_motor` (dejaba fuera, entre otras, proveedor, plazo, costo, factor y unidad de compra) y no los
  traslados; y en la grande (n.º 296), donde más cambió la consulta de pares, no se comparó. Desde la revisión, `medir_motor`
  hashea todas las columnas del modelo (proveedor por código) y los traslados de la corrida; falta repetir la comparación con
  esa huella en la pequeña, la mediana y la n.º 296 antes de afirmar que el motor da exactamente lo mismo.

## Arreglos de la revisión

- Migración de índices rebasada (cuelga de `a7c9e1b3d5f8`) y con `CONCURRENTLY`.
- La vista previa de la configuración del motor (`filas_de_prueba`) corre el motor en un hilo con la espera de la API: antes
  congelaba el bucle con una mediana o una grande.
- Topes por proceso (`compras/hilos.py`) con `cargas_concurrencia_por_instancia` y `motor_concurrencia_por_instancia`
  alrededor de la lectura de planillas y del motor en hilos: al sacar el trabajo del bucle se perdía la fila implícita y varias
  subidas o cálculos a la vez podían agotar la memoria. `correr_calculo` toma además un candado por empresa
  (`pg_advisory_xact_lock` con llave propia, no la de `armar_ordenes`): dos cálculos de la misma empresa no corren a la vez.
- La espera de 30 min solo en la revisión automática del trabajador; las rutas usan 5 min.
- `_SUGERENCIA` falla al importar si cambia el filtro de corrida de `_SUGERENCIAS` (antes el reemplazo podía no ocurrir en
  silencio y el detalle mostraba otra fila).
- Los medidores (`infra/escala/resguardo.py`) exigen `ABASTO_AMBIENTE=local`, puerto explícito que no sea 20870, 8010 ni 3010
  (leído con `urlsplit` y con el `port=`/`host=` de la consulta) y host local, en todas las `BD_*_URL` del entorno, antes de
  conectarse. `medir_rutas` crea los usuarios de prueba en una transacción.
