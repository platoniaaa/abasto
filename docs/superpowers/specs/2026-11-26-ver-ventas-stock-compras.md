# Ver ventas, stock y compras: especificación técnica

- Fecha: 2026-11-26.
- Rama: `cliente/ver-datos`, desde `cliente/confianza` en `6e5453a` (worktree `C:/dev/abasto-wt/ver-datos`).
- Estado: el fundador aceptó el 26-11-2026 las recomendaciones P1, P2, P3, P6, P8, P9, P10 y P15, y dejar fuera por ahora
  las compras externas, las ventas en pesos, el stock valorizado, los gráficos y exportar (P4, P5, P7, P12). P11, P13,
  P14 y P16 no se preguntaron: no bloquean estas tareas y no se hacen aquí (salvo el rótulo de P13 en los avisos).
- Rutas: `API/` = `apps/api/src/abasto_api/`, `PR/` = `apps/api/pruebas/`, `WEB/` = `apps/web/src/`.
- Revisión adversarial contra el código: 26-11-2026 (solo lectura).

## 0. Comprobado y supuesto

Todo sale de lectura de código. No se ejecutaron pruebas ni consultas.

Comprobado:

| Hecho | Dónde |
|---|---|
| `venta` guarda sucursal, producto, fecha, cantidad con signo, granularidad y `creado_en`. No guarda monto, precio ni documento | `API/modelos/compras.py:164`; INSERT en `API/compras/servicio.py:411-427` |
| Cargar ventas borra todo lo de la sucursal entre la fecha mínima y máxima del lote | `API/compras/servicio.py:397-410` |
| Una fila sin sucursal va a la primera sucursal activa | `API/compras/servicio.py:386` |
| Stock sin fecha queda fechado hoy; la plantilla lo anuncia | `API/compras/servicio.py:439`; `API/compras/planillas.py:625` y siguientes |
| El reemplazo de una foto del mismo día solo actualiza `stock_fisico` | `API/compras/servicio.py:449` |
| La venta mensual se reparte por día con 6 decimales; la columna guarda 4 | `API/compras/lector.py:527-545` |
| Tránsito y saliente vigentes | `API/compras/servicio.py:528` (`_ITEMS`) |
| Frescura actual: máximo global y días corridos | `API/compras/servicio.py:508-523`; `API/compras/indicadores.py:66-76` |
| El historial visible recorta las órdenes cerradas; las abiertas se ven siempre | `API/compras/servicio.py:1068-1077`; `API/planes.py:618` |
| Tolerancia de cierre 5 %: el saldo menor se cancela solo | `API/compras/ordenes.py:24, 365-373` |
| Solo se descarta una OC en borrador o por aprobar (una anulada nunca fue compra) | `API/compras/ordenes.py:418-422` |
| Bsale informa `quantityAvailable` (disponible) fechado hoy; Defontana también se asume disponible | `API/conectores/bsale.py:143`; `API/conectores/defontana.py:149` (TODO sin verificar) |
| `abasto.sucursal` no tiene política por sucursal: la base deja a un Encargado leer las filas de todas. Hay que filtrar con `app.sucursal_permitida(s.id)` | `apps/api/migraciones/versions/20261104_1000_a7c3e91d5b26_tablas_equipo_plan_soporte.py:530-548`; patrón en `API/cuentas/sesion.py:44` |
| El Encargado no tiene `productos.editar`: no carga archivos | `API/permisos.py:237` |
| Cargar productos a mano sin Unidad deja la unidad en `unidad`, pisando la anterior | `API/compras/servicio.py:274, 281` |
| Bsale descarta sin contarlas las ventas de variantes que no estén activas; el reemplazo por rango puede borrar lo ya guardado de ellas | `API/conectores/bsale.py:107, 161-162`; `API/compras/servicio.py:397-410` |
| Una carpeta o URL que repite el mismo stock sin fecha lo vuelve a guardar cada día como foto de ese día | `API/conectores/servicio.py:584-587`; `API/compras/servicio.py:439` |
| Una corrida de carpeta sin archivos nuevos queda `exitosa` (tapa una `parcial` anterior si se mira solo la última) | `API/conectores/servicio.py:590-612` |
| La sincronización vuelve a pedir ventas solo desde el día anterior al cursor | `API/conectores/servicio.py:504-509` |
| El tránsito de `_ITEMS` incluye lo recibido después de la foto; sin foto, todo lo recibido alguna vez | `API/compras/servicio.py:545-562` |
| El motor usa stock menos lo que sale en traslado | `API/compras/motor_entrada.py:229` |
| `ultima_exitosa_en` se actualiza también en sincronizaciones no completas | `API/conectores/servicio.py:717, 816` |
| `app.sucursal_permitida` se evalúa fila por fila en las políticas de sucursal | `docs/operacion/prueba-de-escala.md:115-150` |
| Límite de tiempo de la API: 15 s; página máxima: 500 | `apps/api/migraciones/datos/20261101_referencia/configuracion_plataforma.json:230, 250` |
| No hay GET de ventas, stock ni recepciones (`/recepciones` es solo POST) | `API/rutas/compras.py:556-566` |
| La compra externa está especificada en 02 RF-DAT-073 y no está implementada | `docs/requerimientos/02-datos-y-cargas.md:965` |

Supuesto, a verificar con prueba antes de afirmarlo:

- Que una sincronización con filas omitidas deje un período incompleto (se deduce de `API/conectores/normalizar.py:207-240` y del borrado por rango).
- Que Bsale cuente como venta guías u otros documentos (no se vio filtro por tipo en `bsale.py:146-170`). Bsale y Defontana nunca se probaron contra una cuenta real (según los TODO del código).
- Que Bsale pagine las líneas de un documento de más de 25: el código lee solo la primera tanda (`bsale.py:158`, TODO). Si ocurre, faltan ventas sin aviso.
- Que el reparto mensual guardado sume 99,9998 en vez de 100 (aritmética).
- Todos los tiempos de la sección 8.

## 1. Alcance y reglas de confianza

Tres pantallas de solo lectura: **Stock**, **Ventas** y **Compras**.

No entra: editar ventas o stock, caja, documentos para el SII, ingresos, margen, compras hechas fuera de Abasto, exportar, gráficos, herramientas nuevas de Abastín.

Reglas que valen para todo:

1. Todo número (filas, sumas, totales, atrasos) lo calcula la API o la base. La web solo da formato. Abastín no cambia; si más adelante habla de estas vistas, llama las mismas funciones.
2. Solo rutas GET. Ninguna pantalla tiene botones que cambien ventas, stock u órdenes.
3. Falta de dato nunca es 0. Se muestra `Sin dato` o `Sin datos`.
4. Nunca se suman cantidades de unidades distintas. Los totales van por unidad (`producto.unidad_base`).
5. Una venta informada por mes se muestra solo por mes.
6. Los totales son de **todo el filtro**, no de la página. Filas, totales, huecos y frescura de una respuesta se leen de la misma foto de la base (sección 6).
7. Cantidades con hasta 4 decimales en formato `es-CL`, sin redondeo escondido en la web. Fechas `dd-mm-aaaa`, zona America/Santiago.
8. Cada pantalla muestra la fecha de los datos arriba y los avisos antes de la tabla.
9. Nunca un resultado parcial: si una consulta falla o se pasa del tiempo, no se muestra tabla ni totales.
10. Aislamiento intacto: transacción de empresa (`abrir_transaccion`), RLS sin cambios, sin vistas materializadas ni funciones `SECURITY DEFINER` para agregar.

## 2. Fecha de los datos y avisos (común)

### 2.1 Cálculo (en la API, por sucursal visible y activa)

- Sucursales: `activa AND eliminado_en IS NULL AND app.sucursal_permitida(id)`. La RLS **no** filtra por sucursal la tabla `sucursal`: sin esa condición un Encargado vería los nombres de las demás y avisos falsos de "sin datos". Vale también para el selector, el 404 y el resumen por mes.
- `stock_fecha`: mayor `foto_stock.fecha_datos` de la sucursal.
- `ventas_hasta`: mayor `venta.fecha` de la sucursal.
- Cobertura del stock: `stock_en_fecha` (productos no eliminados cuya última foto es `stock_fecha`) y `stock_con_foto` (productos con alguna foto). Una carga de un solo producto mueve `stock_fecha`: nunca se muestra la fecha sin este conteo.
- Último día de ventas parcial: entre las filas diarias de `ventas_hasta`, el `creado_en` más reciente (día en Santiago) es igual o anterior a esa fecha, es decir, se cargaron ese mismo día.
- Atraso: `Calendario.dh(fecha, hoy − 1)` con `calendarios()` (`API/compras/motor_entrada.py:50`; `packages/engine/src/abasto_motor/calendario.py:91`).
- Estado: `sin_datos` si no hay fecha; `atrasado` si el atraso es ≥ `aviso_datos_antiguos_dias_habiles` (clave de la configuración de plataforma, valor 1; 02 RF-DAT-091.CA2); `al_dia` en otro caso.
- Sincronizaciones: por cada conector **y tipo** (`stock`, `ventas`), la última ejecución terminada (sin `en_curso` ni disparo `prueba`) cuyo `detalle.tipos` trae ese tipo; el estado sale de esa entrada (`esperando_mapeo`; `omitidas` o `errores` = `parcial`). Una `fallida` posterior (detalle vacío) se muestra como falla. Las ejecuciones sin ese tipo se ignoran: ni una carpeta sin archivos nuevos ni un envío de stock tapan unas ventas incompletas. `ultima_completa_en` es por tipo, con la misma regla. No se usa `ultima_exitosa_en`.
- Las tablas de conectores son de toda la empresa (sin sucursal): al Encargado se le entrega solo nombre, tipo, estado y horas.
- `salud` de Inicio no se cambia en este trabajo (ver P11).
- Consulta: el máximo se busca por producto con `LATERAL … ORDER BY fecha DESC LIMIT 1` sobre el índice `(empresa_id, sucursal_id, producto_id, fecha)` (y el único de `foto_stock`), y luego se toma el mayor. No se hace `max()` sobre toda la tabla.

La frescura no se recorta por el historial del plan: es el estado de hoy.

### 2.2 Textos

Encabezado de cada pantalla, una línea por sucursal elegida:

- Stock: `{sucursal}: stock del {fecha} ({k} de {n} productos con stock de esa fecha).`
- Ventas: `{sucursal}: ventas cargadas hasta el {fecha}.`
- Compras: `Datos de Abasto al {fecha} a las {hora}.`

Avisos:

| Código | Texto |
|---|---|
| `stock_atrasado` | `El stock de {sucursal} es del {fecha} (faltan {n} días hábiles). Lo que ves puede haber cambiado.` |
| `ventas_atrasadas` | `Las ventas de {sucursal} llegan hasta el {fecha} (faltan {n} días hábiles). Si no vendiste en esos días, no habrá nada que cargar.` |
| `stock_incompleto` | `En {sucursal}, {m} productos no tienen stock del {fecha}: ves su último dato con su fecha.` |
| `stock_anterior_a_ventas` | `El stock de {sucursal} es del {fecha_stock} y hay ventas hasta el {fecha_ventas}: el stock no descuenta lo vendido después del {fecha_stock}.` (si `stock_fecha < ventas_hasta`; se muestra en Stock) |
| `ventas_dia_parcial` | `Las ventas del {fecha} se cargaron ese mismo día: pueden estar incompletas.` |
| `sin_stock` | `Todavía no hay stock cargado de {sucursal}.` |
| `sin_ventas` | `Todavía no hay ventas cargadas de {sucursal}.` |
| `sincronizacion_parcial` | `La última sincronización con {conector} ({fecha} {hora}) quedó incompleta: pueden faltar datos. La última completa fue el {fecha_completa}.` Sin ninguna completa: `Todavía no hay ninguna completa.` |
| `sincronizacion_fallida` | `La última sincronización con {conector} ({fecha} {hora}) falló. Ves lo que había antes.` |
| `sincronizacion_mapeo` | `Llegó un archivo de {conector} con columnas que Abasto no reconoce: no se cargó.` |
| `sincronizacion_pausada` | `La sincronización con {conector} está pausada.` |

- Quien puede cargar (`productos.editar`) ve el enlace `Ir a Cargas`. El Encargado ve `Pide a quien carga los datos que los actualice.`
- El enlace al detalle del conector solo aparece con el permiso de esa pantalla. La respuesta de frescura nunca incluye el detalle de filas del conector (podría nombrar otras sucursales).
- `al_dia` no genera aviso; igual se muestra la fecha.
- Los avisos usan el componente `Aviso`; llevan texto e ícono, no solo color. Verde, ámbar y rojo siguen reservados al estado del stock.

## 3. Navegación y permisos

Menú: grupo con título `Ver` y las entradas `Stock`, `Ventas`, `Compras`, después de `Cargas` (`WEB/app/(app)/MarcoFlujo.tsx:16-26`; revisar el orden armado en `:72`). `Órdenes de compra` se mantiene: es donde se trabaja; `Compras` es para mirar (P10).

Permiso único: `Accion.PRODUCTOS_VER` (`API/permisos.py:236`). No hay acciones nuevas ni cambia `permisos.generado.json`.

| Actor | Stock, Ventas, Compras | Sucursales |
|---|---|---|
| Administrador | Sí | Todas |
| Comprador | Sí | Todas |
| Encargado | Sí | Solo las suyas (RLS en los datos; filtro explícito en la lista de sucursales) |
| Soporte lectura y lectura-escritura | Sí, con acceso vigente; la lectura ya queda registrada (`API/autenticacion/contexto.py:475-480`) | Según el acceso |
| Super-admin sin soporte, otra empresa | No | Ninguna |

- Montos: solo aparecen en Compras, y son los que el Encargado ya ve en Órdenes (P6). Stock y Ventas muestran unidades, sin costos.
- `sucursal_id` que no es de la persona (ajena, de otra empresa o inexistente): 404 `NO_ENCONTRADO` en todas las rutas nuevas (01 RF-PLAT-042.CA3). Lo mismo para `producto_id` y `proveedor_id` que la RLS no deja ver.
- Con una sola sucursal visible no hay selector (en Gratis es el caso normal). Con varias, selección múltiple solo con las visibles (RF-PLAT-042.CA5).
- Todos los planes ven las tres pantallas.

## 4. Historial de 3 meses en Gratis

La API aplica `planes.desde_historial` aunque el cliente pida antes. Es solo la vista: no se borra nada y el motor usa toda la historia.

| Vista | Efecto |
|---|---|
| Stock | Se muestra siempre la última foto de cada producto, aunque sea anterior al corte (es el estado conocido), marcada como atrasada (P9) |
| Ventas | Desde el día 1 del mes de corte, en filas, totales, detalle y huecos |
| Compras: órdenes y líneas | Igual que Órdenes: las abiertas siempre; las cerradas según `coalesce(cerrada_en, actualizado_en)` |
| Compras: recepciones | Todas las de las órdenes visibles, para que cuadren con lo recibido de cada línea |

Cada respuesta trae `historial: {desde, recortado, texto}`. La web muestra `PieHistorial` (`WEB/componentes/app/PieHistorial.tsx`) y, junto a los totales de Ventas: `Totales desde el {desde}. Tu plan muestra los últimos 3 meses.` En Compras el corte es por fecha de cierre, no de envío, así que dice: `Incluye las órdenes abiertas y las cerradas desde el {desde}. No es el total de un período.` Si todo el período pedido queda antes del corte: `Ese período está fuera de los 3 meses que muestra tu plan. Tus datos siguen guardados.`

## 5. Pantallas

En móvil, cada tabla pasa a tarjetas con **los mismos datos**, incluida la fecha. Tablas con `caption`, `scope` y región enfocable (base `WEB/componentes/Tabla.tsx`). Filtros con `<form method="get">`. Las explicaciones de columna van en `<details className="ayuda">`, no solo en `title`. Errores con `role="alert"`. Sin `style={}`.

Errores comunes: `No pudimos traer los datos. Vuelve a intentarlo.` y, por tiempo, `La consulta tardó demasiado. Elige menos meses o una sola sucursal.`

Paginación: 50 filas, `Mostrando {n} de {total}`, enlaces `Página siguiente` y `Volver al inicio`. Cambiar un filtro vuelve al inicio.

### 5.1 Stock (`/stock`)

- Título: `Stock`.
- Subtítulo: `Lo que informó tu sistema. Abasto lo muestra; los cambios se hacen allá.`
- Nota: `Sugerencias usa el cálculo del {fecha_corte}; aquí ves la última carga.` (solo si hay cálculo).
- Fila: un producto en una sucursal que tenga alguna venta o foto de stock (mismos pares que `_ITEMS`); solo productos no eliminados y sucursales activas.

Columnas:

| Columna | Contenido |
|---|---|
| Código, Producto | Código como texto; sin descripción: `Sin descripción` |
| Sucursal | Solo con más de una visible |
| Stock | `stock_fisico` de la última foto. Sin foto: `Sin dato`. Negativos con signo |
| Reservado | Comprometido vigente con la regla del motor (el último con fecha igual o posterior a la foto, `motor_entrada.py:272-285`). Sin dato: `Sin dato`. Si su fecha difiere, la muestra |
| En camino | Lo que aún no llega: saldo de órdenes `enviada` y `recepcion_parcial`, más traslados aprobados o en preparación y saldo de los enviados (P8). No depende de la foto |
| Recibido después del stock | Recepciones de órdenes y de traslados con fecha posterior a la foto: ya llegó y la foto no lo cuenta. Sin foto: `—` (nunca la suma de toda la historia) |
| Sale en traslado | Aprobado o en preparación desde esta sucursal, más lo despachado después de la foto. Sin foto: solo lo aprobado o en preparación |
| Unidad | `unidad_base` |
| Fecha del stock | `fecha_datos` de esa fila |
| Avisos | `Stock negativo: revísalo en tu sistema` · `No vino en la última carga: es del {fecha}` · `Fecha atrasada` · `Hay ventas posteriores a este stock` · `Sin dato de stock` |

Abasto **no** resta ni suma nada a Stock. Ayuda `¿Qué es cada número?`: `Stock es lo que informó tu sistema. Algunos sistemas, como Bsale, pueden informar el stock disponible, ya descontado lo reservado. Reservado son las unidades que tu archivo marcó como comprometidas. En camino es lo pedido o en traslado que todavía no llega. Recibido después del stock ya llegó según Abasto y tu stock aún no lo cuenta; lo recibido el mismo día del stock se considera incluido. Sugerencias descuenta lo reservado y lo que sale en traslado, y junta los productos reemplazados: por eso su número puede ser distinto.`

Definiciones:

- Fila "no vino en la última carga": su fecha es anterior a la `stock_fecha` de su sucursal. Se muestra el último valor conocido; no se inventa 0 (P3).
- Fila "atrasada": su atraso en días hábiles es ≥ `aviso_datos_antiguos_dias_habiles`.
- Reservado: la regla de `_comprometidos` (`motor_entrada.py:272-285`) con fecha de corte hoy, no la de la corrida.
- `Hay ventas posteriores`: existe una venta del par con `fecha > fecha_stock` (por índice).
- En cero: stock igual a 0. `Sin dato` no cuenta como cero.

Filtros: sucursal; búsqueda `Código o nombre` (mínimo 2 letras); `Solo en cero`; `Solo negativos`; `Solo con fecha atrasada`; `Sin dato de stock`. Las casillas se combinan con "o" y el resto con "y". Orden: código (por defecto), nombre, fecha del stock.

Resumen sobre la tabla: productos distintos, filas, en cero, negativos, atrasadas, sin dato; por unidad: suma de Stock, Reservado, En camino, Recibido después del stock y Sale en traslado. La unidad se agrupa por su texto tal cual, sin unir sinónimos. Debajo:

- `Incluye {n} filas con fecha atrasada (del {min} al {max}) y {m} negativas.`
- `{n} filas sin dato de stock no están en la suma.`
- Reservado: `Reservado suma solo {k} de {n} filas que lo informan.`
- `{n} productos eliminados con stock no se muestran.`
- `{n} productos no tienen ninguna venta ni stock cargado y no aparecen aquí.`
- `{n} filas de sucursales inactivas no se muestran.` (si hay)

Estados vacíos:

| Caso | Texto |
|---|---|
| Sin productos ni stock | `Todavía no hay stock cargado.` más `Cargar stock` (si puede) o `Pide a quien carga los datos que suba el stock.` |
| Filtro sin resultados | `Ningún producto cumple estos filtros.` y `Quitar filtros` |
| Encargado sin sucursales | `No tienes sucursales asignadas. Pídeselo a un Administrador.` |

### 5.2 Ventas (`/ventas`)

- Título: `Ventas`.
- Subtítulo: `Unidades vendidas según tus archivos o tu sistema. No incluye montos en pesos.`
- Período por **meses completos** (`Desde mes`, `Hasta mes`). Por defecto, el mes en curso y los 2 anteriores. Máximo 12 meses por consulta (se puede mover la ventana hacia atrás).

Bloques:

1. **Resumen por mes**: filas = mes; columnas = sucursal, unidad, `Unidades netas`, `Devoluciones informadas` (suma de las filas negativas), `Estado`.
2. **Por producto**: Código, Producto, Unidad, una columna por mes, `Total neto`, `Devoluciones`. Una fila por producto, sumando las sucursales elegidas. Los productos eliminados con ventas se incluyen con la marca `Producto eliminado`, y las sucursales inactivas con ventas también (`Sucursal inactiva`), para que el total cuadre con lo cargado.

Celdas:

- Valor: suma neta.
- `0`: **todas** las sucursales elegidas tienen ventas cargadas ese mes y este producto no tiene filas.
- `Sin datos`: el producto no tiene filas y al menos una sucursal elegida no tiene ventas cargadas ese mes. No se afirma 0.
- Marca `incompleto` (la calcula la API): mes en curso; o, en alguna sucursal elegida, el mes no tiene ventas, tiene algún día hábil sin ninguna fila (también antes de la primera carga o después de `ventas_hasta`) o contiene el último día parcial (2.1).
- Devoluciones de un mes informado por mes: `—` (se informa el neto). Si un mes o un total mezcla ambos, suma solo las diarias y se rotula `solo ventas diarias`.

Avisos propios:

- Mes en curso: `{mes} está en curso: ventas hasta el {fecha}. No lo compares con un mes completo.`
- Huecos: `{sucursal}: {n} días hábiles sin ninguna venta cargada ({fechas}). Puede que no se haya vendido o que falte subirlos.` Se cuentan los días hábiles sin ninguna fila en la sucursal, entre su primera venta cargada (o el inicio del período, lo posterior) y el menor entre ayer, `ventas_hasta` y el fin del período. Lo posterior a `ventas_hasta` lo cubre el aviso de atraso. Se listan hasta 31 fechas y luego `y {k} más`.
- Mensual: `Hay ventas informadas por mes: se muestran solo como total del mes.`
- Siempre: `Ventas cargadas desde el {primera_fecha_visible}.`
- Límite: `Abasto no puede saber si un archivo traía todos los productos. Un 0 significa que no hay ventas de ese producto en lo cargado.`

Filtros: período, sucursal, búsqueda por código o nombre. Orden: total neto descendente (por defecto), código, nombre.

Totales: unidades netas y devoluciones por unidad, sobre todo el filtro.

**Detalle de un producto** (`/ventas/producto?producto_id=…`), con el mismo período y sucursales:

| Columna | Contenido |
|---|---|
| Fecha o mes | `dd-mm-aaaa`, o `septiembre 2026 · informado por mes` |
| Sucursal | |
| Unidades netas, Devoluciones | Suma del día o del mes |
| Cargado el | Fecha del `creado_en` más reciente de esas filas |

Un mes con filas diarias y mensuales muestra ambas, separadas. Los días sin filas no se rellenan. Pie: `Solo aparecen los días con ventas de este producto.`

Redondeo de lo mensual ya guardado: se agrupa por sucursal, producto y mes (`granularidad='mes'`). Solo si el grupo tiene la huella del reparto antiguo (todos los días del mes, con la misma suma y la misma cantidad de filas cada día), la tolerancia `filas × 0,00005` es menor que 0,005 y la suma `S` está dentro de ella respecto de `round(S, 2)`, vale `round(S, 2)` (recupera el 100 de un 99,9998). En otro caso queda `S` con 4 decimales. Así no se altera una cantidad como 12,341 cargada con el reparto nuevo. Se aplica antes de cualquier total.

Estados vacíos:

| Caso | Texto |
|---|---|
| Sin ventas | `Todavía no hay ventas cargadas.` más `Cargar ventas` (si puede) |
| Período sin datos | `No hay ventas cargadas entre {desde} y {hasta}. Tus datos van del {min} al {max}.` (límites visibles según el plan) |
| Filtro sin resultados | `Ningún producto cumple estos filtros.` |
| Producto sin ventas | `Este producto no tiene ventas cargadas en el período.` |

### 5.3 Compras (`/compras`)

- Título: `Compras hechas en Abasto`.
- Aviso fijo: `Aquí ves solo lo que pediste y recibiste en Abasto. Las compras hechas por fuera no aparecen.`
- Pestañas: `Órdenes`, `Productos pedidos`, `Recepciones`.
- Entran las órdenes `enviada`, `recepcion_parcial`, `cerrada` y `cerrada_con_faltante`. Borradores, por aprobar y aprobadas no son compras: `Tienes {n} órdenes sin enviar. Verlas en Órdenes de compra.`
- Fecha de la compra: `fecha_envio`; si faltara, el día de `creado_en`.
- Período por defecto: todo lo visible según el plan.

**Órdenes.** N° (enlace a `/ordenes/{id}`), Enviada el, Proveedor, Sucursal de destino, Estado, Productos (líneas), `Monto pedido estimado (neto)`, Confirmada por el proveedor (fecha de entrega), Cerrada el, Aviso (`Atrasada`; `{n} productos sin costo`).

**Productos pedidos** (una fila por línea). Código, Producto, N° OC, Enviada el, Proveedor, Sucursal, Unidad, Pedido, Recibido, Cancelado, Pendiente, Costo unitario de la orden, Monto estimado. Costo 0: `Sin costo`. Si Recibido supera a Pedido: `Recibido de más: {n}` (en ese caso Pedido no es Recibido + Cancelado + Pendiente; los totales llevan también lo recibido de más). Recibido es el acumulado de la línea, no solo lo del período.

**Recepciones.** Fecha, N° documento (`Sin número`), N° OC, Proveedor, Sucursal, Registrada por, Productos recibidos (conteo). Al buscar un producto, agrega `Cantidad recibida` y `Unidad`, y cuenta solo ese producto. No se suman unidades de productos distintos.

Filtros: período (`Desde`, `Hasta`, por día), proveedor, sucursal, estado (solo Órdenes y Productos pedidos), búsqueda: N° OC o proveedor en Órdenes; código o nombre de producto en las otras dos.

Totales:

- Órdenes: cantidad de órdenes y suma del monto pedido estimado.
- Productos pedidos: por unidad, pedido, recibido, cancelado y pendiente; suma del monto estimado.
- Recepciones: cantidad de recepciones.
- `{n} líneas sin costo no suman en el monto.`

Ayuda: `El monto es una estimación sin IVA con los costos que tenía cada orden al armarse, e incluye lo cancelado. No es lo facturado ni lo pagado.` y `Cancelado incluye saldos que se cerraron solos al recibir al menos el 95 % de la línea.`

Estados vacíos: `Todavía no hay compras enviadas desde Abasto.` (con `Ir a Órdenes de compra`); `Ninguna compra cumple estos filtros.`; `Todavía no hay recepciones registradas.`

## 6. API

Módulo nuevo `API/compras/ver.py` (consultas), `API/compras/frescura.py` y router `API/rutas/ver.py`, registrado en `aplicacion.py:276-311`. Todas: `dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER)`, `abrir_transaccion`, salidas `ModeloSalida`, paginación de `paginacion.py` (cursor firmado). `/ordenes` y `/cargas/resumen` no cambian (contrato compatible).

`leer_parametros` rechaza parámetros desconocidos: cada ruta separa los suyos (período, casillas) antes de llamarlo. `sucursal_id`, `proveedor_id` y `estado` admiten lista separada por comas.

```python
class AvisoDato(ModeloSalida):
    codigo: str; sucursal_id: UUID | None; texto: str

class FrescuraSucursal(ModeloSalida):
    sucursal_id: UUID; sucursal: str
    stock_fecha: date | None; stock_atraso_habiles: int | None
    stock_estado: Literal["al_dia", "atrasado", "sin_datos"]
    ventas_hasta: date | None; ventas_atraso_habiles: int | None
    ventas_estado: Literal["al_dia", "atrasado", "sin_datos"]
    stock_en_fecha: int; stock_con_foto: int; ventas_ultimo_dia_parcial: bool

class Sincronizacion(ModeloSalida):
    conector: str; tipo: Literal["stock", "ventas"]; activo: bool
    resultado: Literal["exitosa", "parcial", "fallida", "esperando_mapeo"] | None
    terminada_en: datetime | None; ultima_completa_en: datetime | None

class Frescura(ModeloSalida):
    calculada_en: datetime; sucursales: list[FrescuraSucursal]
    sincronizaciones: list[Sincronizacion]; avisos: list[AvisoDato]

class Historial(ModeloSalida):
    desde: date | None; recortado: bool; texto: str | None

# GET /api/v1/datos/frescura ?sucursal_id
async def ver_frescura(solicitud: Request) -> Frescura
async def frescura(sesion, hoy: date, sucursales: Sequence[UUID] | None) -> Frescura

# GET /api/v1/stock ?sucursal_id&q&situacion=cero,negativo,atrasado,sin_dato&orden&limite&cursor
class FilaStock(ModeloSalida):
    producto_id: UUID; codigo: str; descripcion: str | None; unidad: str
    sucursal_id: UUID; sucursal: str
    stock: float | None; fecha_stock: date | None
    reservado: float | None; reservado_fecha: date | None
    en_camino: float; recibido_despues: float | None; sale_en_traslado: float
    no_vino_en_ultima_carga: bool; atrasado: bool; con_ventas_posteriores: bool
class TotalUnidadStock(ModeloSalida):
    unidad: str; filas: int; stock: float | None; reservado: float | None; filas_con_reservado: int
    en_camino: float; recibido_despues: float; sale_en_traslado: float
class TotalesStock(ModeloSalida):
    filas: int; productos: int; en_cero: int; negativos: int; atrasadas: int; sin_dato: int
    fecha_min: date | None; fecha_max: date | None; por_unidad: list[TotalUnidadStock]
class StockSalida(RespuestaLista[FilaStock]):
    totales: TotalesStock; frescura: Frescura
    eliminados_con_stock: int; productos_sin_datos: int; en_sucursales_inactivas: int; fecha_calculo: date | None

# GET /api/v1/ventas ?mes_desde=AAAA-MM&mes_hasta=AAAA-MM&sucursal_id&q&orden=-netas|codigo|descripcion&limite&cursor
class CeldaMes(ModeloSalida):
    mes: str; netas: float | None; devoluciones: float | None; incompleto: bool
class FilaVentas(ModeloSalida):
    producto_id: UUID; codigo: str; descripcion: str | None; unidad: str; eliminado: bool
    meses: list[CeldaMes]; netas: float; devoluciones: float | None
class TotalUnidadVentas(ModeloSalida):
    unidad: str; netas: float; devoluciones: float | None
class ResumenMes(ModeloSalida):
    mes: str; sucursal_id: UUID; sucursal: str; unidad: str | None
    netas: float | None; devoluciones: float | None; incompleto: bool
class Hueco(ModeloSalida):
    sucursal_id: UUID; sucursal: str; dias: int; fechas: list[date]
class VentasSalida(RespuestaLista[FilaVentas]):
    periodo_desde: date; periodo_hasta: date; datos_desde: date | None; datos_hasta: date | None
    resumen: list[ResumenMes]; totales: list[TotalUnidadVentas]; huecos: list[Hueco]
    hay_mensuales: bool; historial: Historial; frescura: Frescura

# GET /api/v1/ventas/producto ?producto_id&mes_desde&mes_hasta&sucursal_id
class FilaVentaProducto(ModeloSalida):
    granularidad: Literal["dia", "mes"]; fecha: date; sucursal_id: UUID; sucursal: str
    netas: float; devoluciones: float | None; cargado_en: datetime
class VentaProductoSalida(ModeloSalida):
    producto_id: UUID; codigo: str; descripcion: str | None; unidad: str; eliminado: bool
    filas: list[FilaVentaProducto]; netas: float; devoluciones: float | None
    huecos: list[Hueco]; historial: Historial; frescura: Frescura

# GET /api/v1/compras ?fecha_desde&fecha_hasta&proveedor_id&sucursal_id&estado&q&orden=-fecha|numero&limite&cursor
class FilaCompra(ModeloSalida):
    orden_id: UUID; numero: int; fecha: date; proveedor: str; sucursal: str
    estado: str; estado_texto: str; lineas: int; lineas_sin_costo: int
    monto_estimado_clp: float; es_atrasada: bool
    entrega_confirmada: date | None; cerrada_en: datetime | None
class TotalesCompra(ModeloSalida):
    ordenes: int; monto_estimado_clp: float; lineas_sin_costo: int
class ComprasSalida(RespuestaLista[FilaCompra]):
    totales: TotalesCompra; sin_enviar: int; historial: Historial; consultado_en: datetime

# GET /api/v1/compras/lineas ?(los mismos filtros; q = producto)&orden=-fecha|codigo
class FilaCompraLinea(ModeloSalida):
    linea_id: UUID; orden_id: UUID; numero: int; fecha: date; proveedor: str; sucursal: str; estado_texto: str
    producto_id: UUID; codigo: str; descripcion: str | None; unidad: str
    pedido: float; recibido: float; cancelado: float; pendiente: float
    costo_unitario_clp: float | None; monto_estimado_clp: float | None
class TotalUnidadCompra(ModeloSalida):
    unidad: str; pedido: float; recibido: float; cancelado: float; pendiente: float; recibido_de_mas: float
class ComprasLineasSalida(RespuestaLista[FilaCompraLinea]):
    totales: list[TotalUnidadCompra]; monto_estimado_clp: float; lineas_sin_costo: int
    historial: Historial; consultado_en: datetime

# GET /api/v1/recepciones ?fecha_desde&fecha_hasta&proveedor_id&sucursal_id&q&orden=-fecha&limite&cursor
class CantidadProducto(ModeloSalida):
    producto_id: UUID; codigo: str; unidad: str; cantidad: float
class FilaRecepcion(ModeloSalida):
    recepcion_id: UUID; fecha: date; numero_documento: str | None; orden_id: UUID; numero_oc: int
    proveedor: str; sucursal: str; registrada_por: str | None; productos: int
    coincidencias: list[CantidadProducto]   # solo con q
class RecepcionesSalida(RespuestaLista[FilaRecepcion]):
    total_recepciones: int; historial: Historial; consultado_en: datetime
```

Reglas de implementación:

- Sin IDs en la ruta: no hace falta ampliar `_ids_de_a` en el barrido.
- Una sola foto por respuesta: cada GET corre en una transacción `REPEATABLE READ`, con un ayudante `abrir_lectura` que abre la sesión de empresa sobre `motor.execution_options(isolation_level="REPEATABLE READ")`, para que el nivel quede fijado antes de `set_config`. Mismo contexto y misma RLS. En `READ COMMITTED`, una carga confirmada entre dos sentencias deja totales que no cuadran con las filas. El ayudante es una propuesta: comprobarlo con prueba.
- Los totales se calculan sobre la consulta base, sin cursor; `pagina.total` es el de esa base. `paginacion.py` trabaja con `Select` de SQLAlchemy: las consultas se arman así (con CTE) o se agrega ahí un ayudante; no se copia el cursor. Si dos páginas se piden antes y después de una carga, cada una trae sus totales y su frescura.
- Stock: la columna de id para el cursor es el texto `producto_id:sucursal_id`; los órdenes no admiten NULL (`coalesce`).
- Las piezas de tránsito y de saliente se mueven de `_ITEMS` a fragmentos SQL compartidos; `_ITEMS` debe dar exactamente lo mismo que antes. Con foto, `en_camino + recibido_despues` es igual a `transito` y `sale_en_traslado` es igual a `saliente`.
- Fechas derivadas de `timestamptz` con `AT TIME ZONE 'America/Santiago'`. Única excepción: el recorte de órdenes cerradas reutiliza la condición de `listar_ordenes` (`::date` en la zona de la sesión), para que Compras y Órdenes no discrepen.
- Toda consulta que parta de `sucursal` lleva `app.sucursal_permitida(s.id)` (2.1).
- Sumas en `numeric` en la base; se convierten a `float` solo al serializar.
- `mes_desde > mes_hasta`, más de 12 meses o fecha mal escrita: 422 `VALIDACION`.
- Contrato: `uv run python -m abasto_api.contrato exportar` y `npm run tipos:api -w apps/web` en cada tarea que agregue rutas.
- Solo `SELECT`. Ningún GET llama `leer_entrada` (puede escribir por `cupo_suave`) ni corre el motor.

## 7. Correcciones previas en la carga

Sin esto no se puede prometer exactitud.

### 7.1 Reemplazo de ventas (P1)

```python
@dataclass(frozen=True)
class PoliticaReemplazo:
    modo: Literal["periodo", "pares"]
    protegidos: frozenset[tuple[UUID, UUID]] = frozenset()   # (sucursal, producto) con filas omitidas
```

| Vía | Conducta |
|---|---|
| Excel o CSV a mano | La vista previa calcula, por sucursal, qué se borraría de productos que no vienen en el archivo. Si hay algo, la persona elige: `Reemplazar todo el período` o `Actualizar solo los productos de este archivo`. Sin elegir no se confirma |
| `POST /cargas/ventas` directo | Si habría productos que se pierden y no viene `reemplazar=periodo` o `reemplazar=pares`, no guarda y devuelve el error con el detalle |
| Conector API sin una sincronización de ventas completa justo antes (la primera, o la anterior dejó filas omitidas o errores) | `pares`, con los mismos protegidos: solo se reemplaza lo que llega |
| Conector API cuya sincronización de ventas anterior quedó completa (período completo pedido) | `periodo`, sobre el rango **pedido** en cada sucursal que trajo alguna fila (no solo entre la primera y la última, para que una anulación en un borde no sobreviva), salvo los pares con filas omitidas: de esos no se borra **ni se inserta** nada y la ejecución queda `parcial` |
| Archivo por carpeta o URL y webhook | `pares`: solo se reemplaza, por sucursal y producto, entre su fecha mínima y máxima del envío; mismos protegidos |

Conector API (decidido el 26-11-2026): reemplazar el rango pedido (hasta 90 días) borraría ventas ya subidas por Excel o por el receptor de productos que el sistema no envía. Sin una persona que elija, se aplica lo aceptado en P1: en la primera sincronización, y mientras la anterior no haya quedado completa (lo que se vuelve a pedir por omisiones, o tras una vez sin nada guardado), solo se reemplaza lo que llega. El período se reemplaza recién en la sincronización que sigue a una completa; el avance del conector lo anota en `ventas_completas`. Un conector sin esa marca (anterior a este cambio) parte reemplazando solo lo que llega. Límite: mientras haya omisiones, una anulación puede sobrevivir como en el modo `pares`.

Textos de la vista previa: `Este archivo reemplaza las ventas de {sucursal} del {desde} al {hasta}. Hay {n} filas de {m} productos que no vienen en él.` Opciones: `Reemplazar todo el período (esas {n} filas se borran)` / `Actualizar solo los productos de este archivo (las demás se conservan)`.

Con más de una sucursal y archivo de ventas **o de stock** sin columna Sucursal: `Este archivo no indica sucursal: se guardará en {sucursal}. Confirma antes de seguir.`

Límite que queda y se documenta: en modo `pares`, si en tu sistema se anularon todas las ventas de un producto en un período, no llega ninguna fila y se conserva lo anterior. Se corrige subiendo el período a mano con "Reemplazar todo".

### 7.2 Reparto mensual exacto

`_repartir_meses` usa 4 decimales y el último día lleva `total − suma de los anteriores`. Los datos antiguos no se reescriben (regla de redondeo de 5.2).

### 7.3 Fecha del stock a mano (P2)

En la vista previa, si el archivo no trae Fecha: `¿De qué fecha es este stock?`, sin valor puesto, no futura ni de hace más de 10 años (`La fecha no puede ser anterior al {dd-mm-aaaa}: son más de 10 años.`); obligatoria para confirmar. Va en las opciones de la carga previa (RF-DAT-002). La ayuda de la plantilla pasa a `Si la dejas vacía, te preguntamos la fecha al subir.` El POST directo y el webhook mantienen "hoy" (compatibilidad).

Pendiente: ese mínimo rige solo para la fecha elegida en la pregunta. Una columna Fecha del archivo con un año como `0026` se sigue leyendo tal cual.

### 7.4 La unidad no se borra al subir productos

Subir productos sin columna Unidad, o con la celda vacía, conserva la unidad que tenía; `unidad` queda solo para productos nuevos. Hoy se pisa y las vistas sumarían metros o kilos como unidades. Límites: la venta no guarda unidad, así que cambiarla a propósito rotula la historia con la nueva; las ya pisadas se corrigen subiendo la planilla con la columna.

### 7.5 Bsale: ventas de productos inactivos

Los códigos de las ventas se resuelven con todas las variantes (activas e inactivas), pidiendo las inactivas aparte. Una línea que no se pueda resolver se cuenta como omitida (ejecución `parcial`) y, mientras haya alguna, esa sincronización reemplaza solo por pares (no borra productos que no llegaron).

### 7.6 Stock repetido sin fecha en carpeta o URL (P15)

Si el archivo no trae Fecha y su contenido es idéntico a uno ya tomado, no se vuelve a guardar como foto de hoy: la fecha envejece y aparece el aviso. Con columna Fecha no cambia nada. El webhook mantiene "hoy" y queda como límite en la sección 10.

## 8. Rendimiento

Tamaño de diseño: 5.000 productos y 24 meses. Con una fila por producto y día son hasta 3,65 millones de filas de venta por sucursal, y unas 460.000 en 3 meses. No es un máximo: se guarda una fila por línea recibida, así que las ventas por documento pueden ser varias veces más (T11 mide también ese caso).

Metas propuestas, medidas en la base de escala con RLS activa (tiempo de la API, percentil 95):

| Consulta | Meta |
|---|---|
| Frescura | 0,5 s |
| Stock, 1 sucursal y 5.000 productos | 1,5 s |
| Stock, 10 sucursales | 4 s |
| Ventas, 1 sucursal, 3 meses | 2 s |
| Ventas, 1 sucursal, 12 meses | 5 s |
| Detalle de un producto | 1 s |
| Compras | 1,5 s |

- Filtrar siempre `sucursal_id = ANY(...)` y fecha explícitos para usar los índices; aun así la política de sucursal se evalúa por fila.
- Stock: última foto con `LATERAL … LIMIT 1` por par; nunca `DISTINCT ON` sobre todas las fotos (`servicio.py:528-531`).
- Ventas: una sola agregación por solicitud, de la que salen filas, resumen, totales y días con datos. Huecos e `incompleto` se calculan sin el filtro de búsqueda de producto.
- Detalle de producto: índice `(empresa_id, sucursal_id, producto_id, fecha)`.
- Sin caché y sin tablas resumen en esta versión.
- Riesgo principal: ventas de 12 meses y varias sucursales. La prueba de escala ya muestra consultas de varios segundos solo por la política de sucursal. Si T11 no cumple, se hace T12.
- No se verificó la capacidad de la base del plan gratis para 24 meses de historia.

## 9. Migraciones

**T1 a T11 no llevan migración.** Usan tablas e índices existentes.

Solo T12, condicionada a la medición: la política de sucursal propuesta en `docs/operacion/prueba-de-escala.md` (afecta las 8 políticas). Es un cambio de seguridad: revisión propia, carpeta `PR/aislamiento` completa, una sola cabeza de Alembic desde la vigente al crear la rama. Cualquier tabla resumen futura necesitaría `empresa_id`, `sucursal_id`, FORCE RLS y las cuatro políticas.

## 10. Lo que depende de datos que hoy no existen

No se construye ni se simula. Cada uno requiere cambiar la carga y guardar datos nuevos.

| Dato | Qué no se puede mostrar hoy | Qué haría falta |
|---|---|---|
| Monto o precio de venta | Ventas en pesos, ingresos, margen | `monto_neto_clp` en `venta` y en cargas y conectores (02 §3.4.1). `producto.precio_venta_clp` no tiene escritor en la app y no sirve |
| Documento, línea, tipo, cliente | Ver una boleta o factura; detectar duplicados | Columnas y carga; datos personales de clientes |
| Compras fuera de Abasto | Total real de compras | 02 RF-DAT-073 y 074; el conector ya las lee y las descarta |
| Precio pagado, factura, IVA, flete | Gasto real | Guardarlo al recibir o cargarlo |
| Cobertura de cada carga | Distinguir "no se vendió" de "no se cargó" por producto y día | `carga_cobertura` y `venta.carga_id` (RF-DAT-070) |
| Producto ausente de la foto = 0 | Aplicar RF-DAT-071.CA2 | La misma cobertura, y saber que la foto vino completa |
| Origen, archivo y hora de llegada por fila | `Cargado por X desde tal archivo`; hora real del stock | Columnas nuevas (`foto_stock` no tiene `actualizado_en`) |
| Si la fecha del stock fue informada o supuesta | Marcarlo en cargas antiguas, directas o por webhook; un webhook puede reenviar stock viejo, que queda con fecha de hoy | Columna nueva |
| Anulaciones antiguas en conectores | La sincronización solo repasa desde el día anterior al cursor: un documento anulado antes sigue sumando | Repasar una ventana (P16) |
| Tipo de stock (físico o disponible) | Rotular cada fila con certeza | `tipo_stock` (RF-DAT-071.CA4) |
| Comprometido desde conectores | Reservado para quien usa conector | Lectura nueva en cada conector |
| Historia de costos | Valorizar al costo de la época | Guardar cambios de costo |

## 11. Preguntas para el fundador

| N° | Pregunta | Recomendación | Bloquea |
|---|---|---|---|
| P1 | Una carga parcial hoy borra ventas de otros productos. ¿Cómo debe reemplazar? | La tabla de 7.1: a mano elige la persona; sin persona, solo se reemplaza lo que llega (y en API, todo menos lo omitido) | T1 |
| P2 | Stock a mano sin fecha: ¿se sigue poniendo hoy? | No: preguntar la fecha antes de confirmar | T3 |
| P3 | Producto que no vino en la última foto: ¿último valor marcado, o 0 como dice RF-DAT-071? | Último valor con su fecha y aviso. Un 0 inventado es peor mientras no se sepa si el archivo vino completo | T5 |
| P4 | ¿Ventas en pesos o por documento? | No en esta versión. Siguiente paso si se pide, guardando el monto que informa tu sistema | No |
| P5 | ¿Cargar compras hechas fuera de Abasto? | No ahora: la vista lo advierte. Después, RF-DAT-073 | No |
| P6 | ¿El Encargado ve montos de compra? | Sí, igual que hoy en Órdenes, solo sus sucursales | T7 |
| P7 | ¿Stock valorizado o costos en Stock y Ventas? | No: no se pidió, y a costo actual puede confundirse con ingresos | No |
| P8 | ¿Mostrar `En camino` en Stock? | Sí, en columna aparte y rotulado como dato de Abasto | T5 |
| P9 | En Gratis, ¿mostrar una foto de stock de hace más de 3 meses? | Sí, marcada como atrasada | T5 |
| P10 | ¿Menú con grupo `Ver` y Compras separada de Órdenes? ¿El Encargado ve las tres? | Sí a ambas | T8 |
| P11 | ¿El aviso de datos atrasados también en Inicio y Sugerencias (RF-DAT-091.CA3 pide todas las pantallas)? | Sí, como paso siguiente con el mismo componente; no en este plan | No |
| P12 | ¿Exportar a Excel, gráficos, días de cobertura o historial de fotos de stock? | Fuera de esta versión: no se pidieron | No |
| P13 | Bsale y Defontana no se han probado con cuentas reales. ¿Cuándo se verifican? | Antes de decir que sus números son confiables: cuadrar un mes y un stock contra el sistema, y revisar qué documentos cuentan como venta. Mientras, rotular `Integración en verificación` en los avisos de esas dos | Anuncio al cliente, no el código |
| P14 | Los conectores traen 90 días de historia inicial. ¿Se amplía? | Mantener y mostrar `Ventas cargadas desde…`; ampliar al medir capacidad | No |
| P15 | Una carpeta o URL que deja el mismo stock sin fecha hoy lo guarda cada día como nuevo. ¿Se cambia? | Sí (7.6): que la fecha envejezca y avise. La alternativa es exigir la columna Fecha | T3 |
| P16 | Los conectores no repasan días anteriores. ¿Cuánto repasar para recoger anulaciones y documentos atrasados? | Los últimos 30 días una vez al día, solo después de T1, midiendo las llamadas. Es una tarea aparte | Anuncio de integraciones |

## 12. Plan de tareas

En orden. Cada una es un cambio revisable por separado. Antes de corregir un defecto, la prueba que lo reproduce. Un proceso pesado a la vez (`sh infra/local/py.sh -m pytest <carpeta>`); mypy, ruff, y en web prueba, lint y tipos. Datos sintéticos solamente. En las pruebas, "dos empresas" incluye un Encargado con una sola de varias sucursales.

### T1. Reemplazo de ventas sin pérdidas silenciosas (P1)

Archivos: `compras/servicio.py`, `compras/cargas_previas.py`, `rutas/compras.py`, `conectores/bsale.py`, `normalizar.py` y `servicio.py`, `WEB/app/(app)/datos/Revision.tsx` y `carga.ts`.

Pruebas (`PR/cuentas/test_reemplazo_de_ventas.py`, vitest en `datos/`):
- Reproduce: archivo de un producto no borra a los demás sin elección.
- `periodo` y `pares` dejan exactamente lo descrito; subir dos veces no duplica.
- API con fila omitida: ese par no cambia ni se duplica; el reintento lo completa.
- Dos lotes webhook del mismo período con productos distintos se conservan ambos.
- El Encargado sigue sin poder cargar (403); la vista previa y el borrado no cuentan ni tocan otra empresa.
- Conector API: anulación en el primer o último día del rango pedido; Bsale con variante inactiva no pierde ventas guardadas (7.5).
- `_meses_de_la_carga` (aviso de meses) respeta el modo elegido.
- Aviso de archivo sin sucursal con varias sucursales, en ventas y stock.

### T2. Reparto mensual exacto y unidad conservada

Archivos: `compras/lector.py` y `compras/servicio.py`. Partes de 4 decimales redondeadas hacia cero (el resto del último día no cambia de signo ni inventa una devolución). Incluye 7.4. Pruebas: 100 en 28, 30 y 31 días suma 100; 0,0016 y negativos pequeños sin filas de signo contrario; tras guardar en base, la suma es exacta; el motor da igual dentro de 0,001; subir productos sin Unidad conserva `metro`.

### T3. Fecha del stock al subir a mano (P2)

Archivos: `cargas_previas.py`, `planillas.py`, `Revision.tsx`, `conectores/servicio.py` (7.6, P15). Pruebas: sin Fecha no confirma sin elegirla; futura rechazada; con columna no pregunta; el mismo archivo de carpeta sin Fecha al día siguiente no crea foto; con Fecha, POST directo y webhook sin cambios.

### T4. API de frescura

Archivos: `compras/frescura.py`, `rutas/ver.py`, `autenticacion/contexto.py` o `bd/adaptador.py` (`abrir_lectura`), `GET /datos/frescura`, contrato.
Pruebas (`PR/cuentas/test_ver_frescura.py`): ejemplo de RF-DAT-091.CA5 (lunes a sábado y lunes a viernes); feriado; sin datos; una sucursal al día no tapa a otra atrasada; sincronización parcial, fallida, esperando mapeo y pausada; `ultima_completa_en` no se mueve con una parcial; Encargado solo ve las suyas (ni el nombre de las otras) y 404 con ajena; cobertura de stock tras cargar un solo producto; stock anterior a ventas; último día parcial; carpeta sin archivos nuevos y envío de stock posterior no tapan ventas parciales; una carga confirmada a mitad de la solicitud no descuadra la lectura.
Aislamiento: crear `PR/aislamiento/test_ver_por_empresa.py` (sin skip ni xfail).

### T5. API de stock (P3, P8, P9)

Archivos: `compras/ver.py`, `rutas/ver.py`, fragmento de tránsito compartido.
Pruebas (`PR/cuentas/test_ver_stock.py`): última foto por par; ausente en la última marcado; sin foto es nulo y no cero; negativo; reservado igual al del motor con corte hoy; `en_camino + recibido_despues` y `sale_en_traslado` iguales a `_ITEMS` con orden, recepción parcial y traslado; sin foto, lo recibido no aparece como en camino; ventas posteriores a la foto marcadas; totales por unidad sobre todo el filtro con varias páginas; cada filtro y combinación; cursor sin repetir ni saltar; eliminados e inactivas excluidos y contados; Gratis muestra la foto antigua.
Aislamiento: filas, totales y conteos de otra empresa o sucursal nunca aparecen; barrido de rutas por rol.

### T6. API de ventas

Pruebas (`PR/cuentas/test_ver_ventas.py`): netas y devoluciones; dos unidades no se suman; mensual solo por mes y redondeo (el reparto antiguo 99,9998 da 100, también con dos filas por día; 12,341 con reparto nuevo se conserva); mes con diario y mensual y sus devoluciones; `0` solo con todas las sucursales cubiertas, `Sin datos` e `incompleto` (mes que parte el día 20, día parcial); huecos solo en días hábiles; mes en curso; producto eliminado y sucursal inactiva suman; Gratis recorta filas, resumen, totales, detalle y huecos aun pidiendo antes; 12 meses sí y 13 no; la suma de las páginas es igual al total y al `SUM` directo de la base.
Aislamiento: ampliar `test_ver_por_empresa.py`, incluido `producto_id` ajeno (404).

### T7. API de compras y recepciones (P6)

Rutas `GET /compras`, `/compras/lineas`, `/recepciones`.
Pruebas (`PR/cuentas/test_ver_compras.py`): estados incluidos y excluidos; pedido = recibido + cancelado + pendiente salvo sobrerrecepción, que se muestra como `Recibido de más`; cancelación por tolerancia; costo 0 contado; monto igual al de las órdenes; recorte de Gratis idéntico a `/ordenes`, abiertas siempre, y todas las recepciones de las órdenes visibles; límite de día en Santiago; filtros; Encargado solo destino propio. Confirmar que `POST /recepciones` sigue igual.
Aislamiento: ampliar el mismo archivo.

### T8. Web común y pantalla Stock (P10)

Archivos: `WEB/lib/formato.ts` (nuevo, sin `server-only`; hoy `fecha` y `hora` están en `app/(app)/tablero.ts`), `componentes/app/AvisoDatos.tsx`, `FechaDatos.tsx`, `Paginacion.tsx`, `Tabla.tsx` ampliada, `app/(app)/stock/page.tsx` y `loading.tsx`, `MarcoFlujo.tsx` (grupo `Ver` con Stock).
Pruebas vitest: menú por rol; fecha visible en tabla y tarjeta; cada aviso y estado vacío; `Sin dato` distinto de `0`; negativos; selector de sucursal con 1 y con varias; filtros en la URL; error sin tabla; ningún botón de edición; `estilos.test.ts`.

### T9. Web de Ventas

`ventas/page.tsx`, `ventas/producto/page.tsx`, entrada de menú.
Pruebas: período por defecto; mes en curso, huecos, mensual, `Sin datos`, `incompleto`, devoluciones, totales por unidad; texto e historial de Gratis; fuera del plan; la web no suma ni redondea; detalle conserva filtros.

### T10. Web de Compras

`compras/page.tsx` con las tres pestañas, entrada de menú.
Pruebas: título y aviso de alcance; textos de monto estimado y cancelado; órdenes sin enviar; filtros y pestañas en la URL; unidades solo con producto en recepciones; estados vacíos; historial.

### T11. Medición y cuadratura final

- Sembrar la base de escala (5.000 productos, 24 meses, 1 y 10 sucursales, diario y mensual) y medir las metas de la sección 8, como Administrador y como Encargado. Guardar planes de consulta y tiempos en `docs/operacion/`.
- Recorrido de punta a punta: subir archivos sintéticos conocidos y comprobar que cada total de las tres pantallas es igual a la suma calculada desde el archivo.
- Carpeta `PR/aislamiento` completa y contrato compatible.
- Revisar en móvil y con teclado.

### T12. Solo si T11 no cumple: política de sucursal optimizada

Migración de la sección 9. Pruebas: `PR/aislamiento` completa, mismos resultados antes y después para cada rol, contexto vacío o mal formado no ve nada, migración y vuelta atrás, mediciones repetidas. Mientras no esté, si alguna consulta supera la meta, se baja el máximo de meses o se exige una sola sucursal, avisándolo en pantalla.
