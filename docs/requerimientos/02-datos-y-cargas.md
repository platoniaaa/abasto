# 02 · Datos y cargas

> Versión 1 · 31-10-2026 · Dueño: autor del capítulo 02 · Estado: borrador para revisión del editor jefe y del fundador.
> Prefijo de requisitos: `DAT`. Sigue el contrato de `00-convenciones-y-glosario.md` (en adelante, 00).

## 1. Alcance

### 1.1 En simple

Abasto solo puede sugerir bien si recibe bien los datos. Este capítulo dice qué datos entrega la pyme, cómo los sube, cómo Abasto los entiende y cómo se protege de los errores típicos de Excel.

- **Lo mínimo**: 12 meses de ventas (ideal 24) y el stock actual de cada sucursal. Después, cada día, el stock al cierre y las ventas nuevas.
- **Lo opcional, que mejora la sugerencia**: maestro de productos, proveedores, condiciones de compra por producto y proveedor (unidad de compra, factor, mínimo y múltiplo), órdenes de compra hechas fuera de Abasto con sus recepciones, stock comprometido, y el número de documento y el cliente de cada venta.
- **Cómo se sube**: archivos Excel o CSV, con plantillas descargables o con el archivo que exporta el sistema de la pyme. Abasto reconoce las columnas con reglas fijas, Abastin propone las que faltan y la persona confirma.
- **Cómo se protege**: valida fila por fila y, si hay un solo error, no usa el archivo y explica cada error. Si el archivo está bien fila por fila pero parece cortado, repetido o raro, lo deja en cuarentena hasta que alguien lo revise. Nunca bota datos en silencio.
- **Qué entrega al motor**: solo datos de cargas aceptadas, con su calendario de días hábiles, sus tipos de documento clasificados y las señales de calidad que alimentan el semáforo de confianza.

### 1.2 Qué cubre

Maestros (producto, proveedor, producto × proveedor, códigos equivalentes, calendario, feriados, días especiales, días de pedido del proveedor, rutas de traslado y alias de sucursales), tipos de archivo y campos canónicos, plantillas, subida, reconocimiento y confirmación de columnas, mapeo de valores, validación por fila y catálogo de errores y advertencias, controles de archivo y cuarentena, reglas de vigencia y reemplazo de cargas, carga inicial e historia mínima, rutina diaria y frescura de los datos, mapeo de documentos (notas de crédito, traslados, consignación, consumos internos, empresas relacionadas), comprometido, carga de OC y recepciones hechas fuera de Abasto, señales de calidad de datos, retención de datos y conectores automáticos [E2].

### 1.3 Qué no cubre (y quién lo tiene)

| Tema | Dueño |
|---|---|
| Cálculos sobre los datos: depuración de demanda, censura, plazos, posición de inventario, color del semáforo, detección de ventas especiales, estacionales, reemplazos y recepciones inferidas, disparo y reintento de corridas | 03 |
| Ciclo de vida de la OC, registro de recepciones en pantalla, cierre con faltante, anulación y atraso | 04 |
| Herramienta de Abastin que propone el mapeo, mecanismo de propuestas, consumo y tope de IA | 05 |
| Alta de sucursales y su rol, usuarios, roles, límites del plan y su verificación, avisos (bandeja y correo), panel del fundador | 01 |
| Almacenamiento privado, cola y trabajador, reintentos técnicos, monitoreo, auditoría (mecanismo), seudonimización (técnica), borrado de la empresa, tiempos y volúmenes | 06 |
| Tablas, columnas físicas, rutas de la API y formato único de error | 07 |

---

## 2. Decisiones que aplica

| Decisión del fundador | Cita |
|---|---|
| Todo en español de Chile y en CLP, con costos sin IVA | [ESP Producto] |
| Plan Gratis con 1 sucursal y hasta 5.000 productos, con carga manual diaria de Excel o CSV | [ESP Planes] |
| Plan Pago con multisucursal, bodega central y traslados en la etapa 1, y conectores automáticos en la etapa 2 | [ESP Planes] |
| En el alta del plan Pago, las integraciones se configuran en la llamada con el acceso de soporte autorizado | [ESP Planes] |
| El Encargado de sucursal ve y carga datos solo de sus sucursales | [ESP Roles] |
| Primera carga: mínimo 12 meses de ventas (ideal 24) y stock actual; opcional maestro de productos, proveedores, OC con fecha de recepción y comprometido. Abastin reconoce las columnas y el usuario confirma | [ESP Recorrido 3] |
| Uso diario: stock del día y ventas nuevas; validación con errores por fila; cálculo en segundo plano y aviso al terminar; si falla, se conserva el último cálculo bueno | [ESP Recorrido 4] |
| Calendario por empresa y sucursal con feriados de Chile, todo en días hábiles | [ESP Motor] |
| Posición de inventario con el comprometido y el tránsito de OC enviadas; recepciones marcadas o inferidas | [ESP Motor] |
| Unidades de compra, factor, MOQ, múltiplos y redondeo | [ESP Motor] |
| Calidad de datos: cuarentena, semáforo de confianza, documentos mapeados, ventas especiales confirmadas, estacionales detectados | [ESP Motor] |
| Códigos equivalentes del prototipo se reutilizan | [ESP Motor] |
| Error del prototipo corregido: plazo en días corridos dividido por 22 días hábiles | [ESP Motor] |
| En el plan Gratis la lógica de red está apagada | [ESP Motor] |
| Archivo con errores no se usa y se explica fila por fila | [ESP Arquitectura] |
| Ley 21.719: datos personales mínimos y borrado de la empresa a pedido | [ESP Arquitectura]; [LEY 21.719] |
| Etapa 2: primero un conector genérico (exportación diaria en una carpeta o correo); después Bsale y Defontana | [ESP Etapas] |

---

## 3. Requisitos funcionales

### 3.1 Reglas comunes de los datos

#### RF-DAT-001 · Cantidades en unidad base al cargar

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** toda cantidad que entra a Abasto queda en la unidad base del producto (la de venta y stock). La unidad de compra existe solo en las condiciones de compra y en las líneas de OC, siempre junto a su equivalente en unidades base. Así un error de caja contra unidad no multiplica la sugerencia por 12 o por 24.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe guardar en unidades base toda cantidad de venta, stock, comprometido, consignación, MOQ, múltiplo, línea de OC y recepción.
  2. **CA2 (opcional).** Donde un mapeo de OC o de recepciones tenga marcado `cantidades_en_unidades_compra`, Abasto debe multiplicar cada cantidad del archivo por el factor f del producto × proveedor vigente a la fecha de la OC, y guardar la cantidad en unidades base y la cantidad en unidades de compra. Ejemplo: 3 cajas con f = 12 se guardan como 36 unidades y 3 unidades de compra.
  3. **CA3 (no deseado).** Si en el caso de CA2 no existe un producto × proveedor vigente con factor, entonces Abasto debe registrar en esa fila el error `FACTOR_FALTANTE`.
  4. **CA4 (compuesto).** Donde un producto tenga `es_fraccionable` = no, si una cantidad de venta, stock o comprometido trae decimales, entonces Abasto debe guardarla tal como viene, registrar la advertencia `DECIMAL_EN_UNIDAD` y aplicar la señal de unidad dudosa de RF-DAT-015.
  5. **CA5 (ubicuo).** Abasto debe mostrar toda cantidad en pantalla con su unidad ("36 unidades", "3 cajas de 12").
- **Fuentes:** [ESP Motor]; [EXP §9.5]; [EXP §7.7]; 00 §3.5.
- **Relacionados:** RF-DAT-014, RF-DAT-015, RF-DAT-073; entidades `producto`, `producto_proveedor`.

#### RF-DAT-002 · Fecha de datos y "hoy" de cada carga

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada carga representa un día de negocio. Este requisito fija qué fecha representa cada tipo de archivo y cuál es "hoy", porque un día corrido de diferencia cambia la detección de quiebres. El prototipo calculaba "hoy" en UTC y de noche se equivocaba de día.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe usar como "hoy" la fecha actual en America/Santiago para toda validación de carga.
  2. **CA2 (ubicuo).** Abasto debe fijar `carga_archivo.fecha_datos` así: en stock y comprometido, la fecha de la foto (la mayor si el archivo trae varias); en ventas, `fecha_hasta`; en recepciones, la mayor `fecha_recepcion`; en productos, proveedores, producto × proveedor y OC, el día de la subida.
  3. **CA3 (por evento).** Cuando se sube un archivo de stock o de comprometido sin columna `fecha` (o con celdas de fecha vacías), Abasto debe tomar como fecha de la foto la de hoy en America/Santiago para esas filas, decirlo en el resumen de la carga ("{n} filas sin Fecha: guardamos el stock con la de hoy, dd-mm-aaaa.") y permitir elegir otra fecha antes de confirmar, sin exigirla. La fecha de la foto es el día en que se contó el stock (decisión del fundador del 04-12-2026: la fecha es opcional y no traba la carga; reemplaza la pregunta obligatoria con tres opciones).
  4. **CA4 (no deseado).** Si la fecha elegida o la de una fila es posterior a hoy, entonces Abasto debe rechazarla con el error `FECHA_FUTURA`.
  5. **CA5 (ubicuo).** Abasto debe mostrar en pantalla la fecha de datos de cada carga con el texto "Stock al cierre del dd-mm-aaaa" o "Ventas del dd-mm-aaaa al dd-mm-aaaa".
  6. **CA6 (ubicuo).** Abasto debe llamar D* de una sucursal al último día hábil de esa sucursal anterior a hoy; es la fecha de datos que se espera tener cada mañana (RF-DAT-090, RF-DAT-091, RF-DAT-120).
- **Fuentes:** 00 §3.4; [A:services/calendario.py:8-11, 47-48] (el prototipo corrigió el día en UTC con la hora de Chile); [EXP §3.2] (la foto diaria define los días censurados).
- **Relacionados:** RF-DAT-040, RF-DAT-070, RF-DAT-071.

### 3.2 Maestros

#### RF-DAT-010 · Maestro de productos y alta automática de códigos

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el producto es la base de todo. Se crea con el archivo de productos, en pantalla o automáticamente cuando un código nuevo aparece en una carga, porque en el plan Gratis el maestro es opcional y la pyme puede partir solo con ventas y stock.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe identificar cada producto por su `codigo` dentro de la empresa, comparado en forma exacta después de quitar los espacios del inicio y del final (mayúsculas y minúsculas distinguen [PROPUESTA]), y no debe permitir dos productos con el mismo código en una empresa.
  2. **CA2 (por evento).** Cuando se acepta una carga de cualquier tipo salvo recepciones que trae un código inexistente, Abasto debe crear el producto con ese código, la descripción del archivo si viene (si no, "Producto {código}"), `unidad_base` = "unidad", `es_fraccionable` = no, `estado_ciclo_vida` = `activo`, `estado_unidad` = `sin_alertas` y `origen_alta` = `archivo`, y debe registrar la advertencia `PRODUCTO_CREADO` con la cantidad y la lista de códigos.
  3. **CA3 (por evento).** Cuando un código con `eliminado_en` aparece en una carga aceptada, Abasto debe quitarle la marca de eliminado y registrar la advertencia `PRODUCTO_REACTIVADO`.
  4. **CA4 (no deseado).** Si una carga crearía productos por sobre `limite_productos`, entonces Abasto debe actuar según RF-DAT-065.
  5. **CA5 (ubicuo).** La lista de productos (`/datos/productos`) debe permitir buscar por código o descripción y filtrar por familia, marca, proveedor principal, estado, crítico, unidad dudosa, sin costo, sin proveedor y "creado desde un archivo y sin completar", y debe mostrar por fila código, descripción, unidad, proveedor principal, costo vigente con su fuente, estado y marcas.
  6. **CA6 (ubicuo).** La ficha de un producto debe mostrar sus campos, sus condiciones de compra por proveedor (RF-DAT-014), sus equivalencias (RF-DAT-012), su estado de unidad (RF-DAT-015) y los meses con ventas cargadas por sucursal.
  7. **CA7 (ubicuo).** Abasto debe guardar en cada producto, además, `codigo_normalizado` (el código sin espacios al inicio ni al final y en mayúsculas, para encontrar duplicados que difieren solo en mayúsculas) y, si el archivo o la pantalla lo traen, `codigo_barras` (texto) y `venta_mensual_esperada` [u/mes] (lo que la pyme espera vender de un producto nuevo; lo usa 03 en el Paso 2).
- **Fuentes:** [ESP Recorrido 3]; [EXP §9.1 punto 1]; [PMD §5.2] y [A:services/stock_loader.py:62-66] (el prototipo omitía las filas sin producto); 00 §7.2.
- **Relacionados:** RF-DAT-011, RF-DAT-051, RF-DAT-063, RF-DAT-065; entidad `producto`.

#### RF-DAT-011 · Edición de productos y marcas del dueño

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Administrador y el Comprador completan y corrigen los datos de los productos. Las marcas que solo el dueño conoce (crítico, de temporada, kit que se arma al vender, estado del ciclo de vida) y el corte de historia cambian la política del producto, así que las pone el Administrador ("la marca crítico que pone el dueño"); el Comprador las ve y puede proponer un cambio. Todo cambio que afecta el cálculo queda auditado y pide un nuevo cálculo.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe permitir al Administrador y al Comprador editar `descripcion`, `unidad_base`, `es_fraccionable`, `familia`, `marca`, `es_importado`, `vida_util_dias_corridos`, `costo_unitario_clp`, `precio_venta_clp`, `proveedor_principal_id`, `codigo_barras` y `venta_mensual_esperada` [PROPUESTA: edición del Comprador, §11 pregunta 4], y solo al Administrador editar las marcas del dueño (`estado_ciclo_vida` con los valores `activo`, `descontinuado`, `liquidacion` y `solo_a_pedido`; `es_critico`; `es_estacional_declarado`; `es_kit_virtual`) e `historia_desde`, por pantalla o, donde el campo tenga columna en T3, por archivo de productos.
  2. **CA2 (ubicuo).** Abasto debe asignar el estado `reemplazado` solo mediante una equivalencia (RF-DAT-012) y no debe ofrecerlo como opción de edición directa.
  3. **CA3 (por evento).** Cuando se guarda `historia_desde` = D en un producto, el motor debe ignorar las ventas y fotos de stock de ese producto anteriores a D; Abasto debe mostrar en la ficha "Historia desde dd-mm-aaaa (cortada por {usuario})". Se usa cuando un código antiguo se reutilizó para otro producto [EXP §9.6].
  4. **CA4 (no deseado).** Si en pantalla se ingresa un costo o precio ≤ 0, o `vida_util_dias_corridos` < 1, entonces Abasto debe rechazar el cambio con un mensaje que nombra el campo; en un archivo, un costo o precio ≤ 0 se ignora con `COSTO_NO_VALIDO` (RF-DAT-016.CA2) y una vida útil < 1 registra `VALOR_FUERA_DE_RANGO`.
  5. **CA5 (por evento).** Cuando cambia `estado_ciclo_vida`, `es_critico`, `es_estacional_declarado`, `es_kit_virtual`, `es_fraccionable`, `historia_desde` o `proveedor_principal_id`, Abasto debe registrar el cambio en `auditoria` con valor anterior y nuevo y debe solicitar una corrida (03 RF-MOT-002, fila 4: maestro).
  6. **CA6 (por estado).** Mientras el usuario sea Encargado de sucursal, Abasto debe mostrar los productos sin acciones de edición.
  7. **CA7 (por estado).** Mientras el usuario sea Comprador, Abasto debe mostrar las marcas del dueño, `historia_desde` y las equivalencias (RF-DAT-012) sin edición directa y con la acción "Proponer cambio", que debe crear una propuesta `producto.marcas`, `producto.historia_desde` o `producto_equivalencia.crear` dirigida a los Administradores (contrato C4; RF-ABA-050.CA6), con el motivo que escribe el Comprador, sin cambiar el producto hasta que un Administrador la aplique.
  8. **CA8 (no deseado).** Si un Comprador sube un archivo de productos cuyas columnas de marcas del dueño o de reemplazo (`estado_ciclo_vida`, `es_critico`, `es_estacional_declarado`, `es_kit_virtual`, `reemplazado_por`, `factor_reemplazo`, `es_intercambiable`) traen valores distintos de los guardados (o del valor por defecto en un producto nuevo), entonces Abasto debe aplicar el resto de las columnas, no debe aplicar esos valores y debe registrar la advertencia `MARCAS_SIN_PERMISO` con la lista de productos.
  9. **CA9 (ubicuo).** Abasto debe permitir también al Comprador marcar un producto como «No reponer» (regla `no_comprar` de alcance producto con motivo y fecha; 04 RF-SUG-035), sin cambiar `estado_ciclo_vida`, y deshacerlo (decisión del fundador, bloque 4).
- **Fuentes:** [ESP Motor] (marca crítico que pone el dueño); [ESP Roles] (el Administrador configura; el Comprador ve sugerencias y arma OC); 00 §9 (configurar: Administrador; Comprador ve); [EXP §9.12]; [EXP §9.13] (los kits virtuales no se compran); [EXP §9.15] (en la etapa 1 basta un campo opcional de vida útil); [EXP §11 preguntas 16 a 20].
- **Relacionados:** RF-DAT-012, RF-DAT-140; entidad `producto`; tipos de propuesta de §5.5; 05 (crea `producto.marcas` con la herramienta P07; lo confirma solo el Administrador); 03 (uso de cada marca).

#### RF-DAT-012 · Códigos equivalentes y reemplazos

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cuando un producto cambia de código, o hay un código "unidad" y otro "caja" del mismo producto, se registra una relación antiguo → nuevo con factor. La historia pasa al sucesor (lo calcula 03). Formaliza los grupos de reemplazo del prototipo, que sumaban la venta sin factor.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe permitir al Administrador registrar una equivalencia (deja al antiguo en `reemplazado`, que es un estado del ciclo de vida; el Comprador la propone según RF-DAT-011.CA7) con `producto_antiguo_id`, `producto_nuevo_id`, `factor` > 0 (unidades del nuevo por cada unidad del antiguo; por defecto 1), `es_intercambiable` (por defecto sí) y `fecha_desde` (por defecto hoy), por pantalla o con las columnas `reemplazado_por`, `factor_reemplazo` y `es_intercambiable` del archivo de productos.
  2. **CA2 (por evento).** Cuando se guarda una equivalencia, Abasto debe dejar el producto antiguo en estado `reemplazado`, registrar el cambio en `auditoria` y solicitar una corrida (03 RF-MOT-002, fila 4: maestro).
  3. **CA3 (no deseado).** Si la equivalencia cerraría un ciclo (A → B → A, o más largo), entonces Abasto debe rechazarla con el error `EQUIVALENCIA_CICLO`.
  4. **CA4 (no deseado).** Si el producto antiguo ya tiene un sucesor, entonces Abasto debe rechazarla con el error `EQUIVALENCIA_DOBLE` (en la etapa 1 un antiguo tiene a lo más un sucesor; un sucesor sí puede tener varios antiguos).
  5. **CA5 (no deseado).** Si el antiguo y el nuevo son el mismo producto, entonces Abasto debe rechazarla con `EQUIVALENCIA_MISMO_PRODUCTO`; si el código sucesor no existe en el maestro ni en el mismo archivo, entonces con `SUCESOR_DESCONOCIDO`.
  6. **CA6 (ubicuo).** Abasto debe aceptar cadenas (A → B → C) y mostrar en la ficha de C la cadena completa con sus factores.
  7. **CA7 (por evento).** Cuando un Administrador elimina una equivalencia, Abasto debe devolver el antiguo a `activo`, registrar el cambio en `auditoria` y solicitar una corrida (03 RF-MOT-002, fila 4: maestro).
  8. **CA8 (por evento).** Cuando una persona confirma una propuesta de equivalencia (candidato detectado por 03 y presentado por Abastin), Abasto debe aplicar la misma operación de CA1 con los permisos de esa persona.
- **Fuentes:** [ESP Motor] (códigos equivalentes); [EXP §9.6]; [EXP §3.8]; [PMC §1.2] y [B:motor/clasificacion_abc.py:36-39] (grupo de reemplazos sin factor).
- **Relacionados:** entidad `producto_equivalencia`; 03 (traspaso de historia, "use-up").

#### RF-DAT-013 · Maestro de proveedores

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el proveedor guarda sus condiciones comerciales: monto mínimo, flete, plazo declarado y si es importado. El Administrador lo configura; los demás archivos pueden crear un proveedor solo con su nombre para no perder la referencia.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe identificar un proveedor referido en un archivo en este orden: `codigo` exacto, `rut` normalizado (sin puntos, guion antes del dígito verificador, K mayúscula), `nombre` normalizado (minúsculas, sin tildes, sin signos y con espacios simples).
  2. **CA2 (no deseado).** Si el nombre normalizado coincide con dos o más proveedores, entonces Abasto debe registrar en esa fila el error `PROVEEDOR_AMBIGUO`.
  3. **CA3 (por evento).** Cuando un archivo de productos, producto × proveedor u OC aceptado refiere a un proveedor que no existe, Abasto debe crearlo con ese nombre, `codigo` generado "PRV-" más un correlativo de 4 dígitos por empresa [PROPUESTA] (el mismo formato se usa cuando el archivo de proveedores no trae código), y registrar la advertencia `PROVEEDOR_CREADO`.
  4. **CA4 (no deseado).** Si un `rut` no cumple el dígito verificador (módulo 11), entonces Abasto debe registrar `RUT_INVALIDO`; si `correo_pedidos` no tiene forma de correo, `CORREO_INVALIDO`; si `monto_minimo_clp` o `costo_flete_clp` es < 0, `VALOR_NEGATIVO`; si `plazo_declarado_dias_habiles` no es un entero ≥ 1, `VALOR_FUERA_DE_RANGO`.
  5. **CA5 (por evento).** Cuando el Administrador ingresa el plazo declarado en días corridos, Abasto debe convertirlo a días hábiles como redondear(días corridos × H_año / días del año), con el calendario de la empresa del año en curso, y mostrar ambos ("14 días corridos ≈ 10 días hábiles con tu calendario"); guarda solo el valor en días hábiles.
  6. **CA6 (ubicuo).** La ficha del proveedor (`/datos/proveedores/{id}`) debe mostrar sus condiciones, sus días de pedido por sucursal (RF-DAT-017), sus productos con condiciones de compra y la fuente de su plazo según 03 (medido, declarado o por defecto, con el número de recepciones).
  7. **CA7 (por estado).** Mientras el usuario sea Comprador, Abasto debe mostrar el proveedor sin acciones de edición de sus condiciones.
  8. **CA8 (ubicuo).** Abasto debe guardar en cada proveedor, editables por el Administrador, `entrega_solo_en_central` (el proveedor despacha solo a la bodega central; lo usa 03 en el Paso 12, plan Pago) y `es_pedido_agrupado` (la pyme junta todo lo del proveedor en una sola OC; lo usa 03 en el Paso 8), ambos con valor por defecto "no".
  9. **CA9 (ubicuo).** Abasto debe guardar el `rut` del proveedor (opcional) desde la ficha ("RUT (opcional)", con "Revisa el RUT: no es válido." si no cumple el dígito verificador) o desde el archivo de proveedores (columna "RUT proveedor"; una columna "RUT" sola se guarda también como RUT cuando es válido), sin borrar uno guardado cuando la fila no lo trae; lo usa el archivo para el sistema de la pyme (04 RF-COM-038).
- **Fuentes:** [ESP Recorrido 2]; [EXP §4.8 regla 5]; [EXP §7.5]; [EXP §11 preguntas 22 a 25]; 00 §9 (configurar proveedores: Administrador).
- **Relacionados:** entidad `proveedor`; RF-DAT-017; 03 (plazo vigente).

#### RF-DAT-014 · Condiciones de compra producto × proveedor

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** para cada producto y proveedor se guardan la unidad de compra, el factor, el MOQ, el múltiplo y el costo, con fecha de vigencia. Es lo que permite pedir "3 cajas" y no "36 cajas" por error, y buscar el plazo por el proveedor real y no por uno deducido.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe guardar por producto × proveedor: `codigo_proveedor` (código del producto en el proveedor), `unidad_compra` (por defecto la unidad base), `factor` f > 0 (por defecto 1), `moq` ≥ 0 en unidades base (0 = sin mínimo), `multiplo` > 0 en unidades base (por defecto 1), `costo_compra_clp` > 0 por unidad de compra, `es_principal` y `fecha_desde`.
  2. **CA2 (ubicuo).** Abasto debe permitir a lo más un producto × proveedor con `es_principal` = sí por producto, y mantener `producto.proveedor_principal_id` igual a ese proveedor; marcar otro como principal desmarca el anterior.
  3. **CA3 (por evento).** Cuando cambia el factor, el MOQ, el múltiplo o el costo, Abasto debe crear una versión nueva con `fecha_desde` (la de la fila o, si no viene, hoy) y conservar las anteriores; la versión vigente a una fecha D es la de mayor `fecha_desde` ≤ D.
  4. **CA4 (no deseado).** Si el producto no es fraccionable y el MOQ o el múltiplo no son enteros, entonces Abasto debe registrar `VALOR_NO_ENTERO`; si el factor es ≤ 0, `VALOR_CERO_NO_PERMITIDO`.
  5. **CA5 (ubicuo).** Abasto debe registrar la advertencia `MOQ_NO_MULTIPLO` cuando MOQ > 0, múltiplo > 1 y el MOQ no es múltiplo del múltiplo, y la advertencia `MULTIPLO_NO_CALZA_FACTOR` cuando f > 1 y el múltiplo no es múltiplo de f.
  6. **CA6 (por evento).** Cuando un archivo de productos trae `proveedor_principal` y no existe el producto × proveedor, Abasto debe crearlo con los valores por defecto de CA1 y `es_principal` = sí.
  7. **CA7 (ubicuo).** Abasto debe mostrar en la ficha del producto, por proveedor, "Se compra en {unidad_compra} de {f} {unidad_base}; mínimo {moq}; múltiplo {multiplo}; costo ${costo} por {unidad_compra}".
  8. **CA8 (por evento).** Cuando un archivo de productos trae la columna "Código en el proveedor" (también "SKU del proveedor", "Código producto proveedor" o "Código artículo proveedor"; a lo más 60 caracteres), Abasto debe guardarla como `codigo_proveedor` del producto × proveedor principal, y conservar el código anterior solo si el proveedor no cambió y la fila no lo trae; lo usa el archivo para el sistema de la pyme (04 RF-COM-038).
- **Fuentes:** [ESP Motor]; [EXP §7.7] (factor por producto × proveedor, versionado por fecha); [EXP §9.5]; [EXP §13.2 punto 3] (plazo buscado por el proveedor deducido); [PMC §2.3].
- **Relacionados:** entidad `producto_proveedor`; RF-DAT-001; 03 (redondeo); 04 (líneas de OC).

#### RF-DAT-015 · Detección y confirmación de unidad dudosa

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** un error de unidad multiplica o divide la sugerencia por 12, 24 o 50, y es lo que más rápido destruye la confianza. Abasto revisa cuatro señales al cargar y, si alguna aparece, marca la unidad del producto como dudosa hasta que una persona la corrija o la confirme. El semáforo de 03 pone esos productos en rojo.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe guardar por producto `estado_unidad` con uno de tres valores: `sin_alertas`, `dudosa` (con la lista de señales) o `confirmada` (con quién y cuándo).
  2. **CA2 (por evento).** Cuando un producto tiene costo vigente y precio de venta, y precio / costo < `unidad_margen_min` (0,8) o > `unidad_margen_max` (10), Abasto debe agregar la señal `MARGEN_IMPLICITO` ("¿el costo es por caja y el precio por unidad?").
  3. **CA3 (por evento).** Cuando una carga aceptada trae decimales en un producto no fraccionable (RF-DAT-001.CA4), Abasto debe agregar la señal `DECIMALES`.
  4. **CA4 (por evento).** Cuando una carga de OC aceptada trae una cantidad pedida que no es múltiplo del `multiplo` vigente (> 1) del producto × proveedor, Abasto debe agregar la señal `OC_NO_MULTIPLO`.
  5. **CA5 (por evento).** Cuando la descripción contiene uno de los textos de `unidad_textos_sospechosos` como palabra (sin distinguir mayúsculas) y el producto no tiene ningún producto × proveedor con f > 1, Abasto debe agregar la señal `DESCRIPCION_EMPAQUE`.
  6. **CA6 (por evento).** Cuando un Administrador o Comprador elige "La unidad está bien", Abasto debe pasar el producto a `confirmada`; una señal del mismo tipo no vuelve a marcarlo como `dudosa`, pero una señal de otro tipo sí.
  7. **CA7 (por evento).** Cuando se corrige el factor, el costo, el precio, la unidad base o `es_fraccionable`, Abasto debe volver a evaluar las señales de CA2 a CA5 y dejar el producto en `sin_alertas` si ya no aplica ninguna.
  8. **CA8 (ubicuo).** Abasto debe considerar la unidad "validada" para el semáforo cuando `estado_unidad` es `sin_alertas` o `confirmada` [03, semáforo de confianza].
- **Fuentes:** [EXP §9.5] (señales a, b, c y d); [EXP §9.1] (verde exige unidad validada); [EXP §2.10 Paso 0].
- **Relacionados:** RF-DAT-120, RF-DAT-121; claves nuevas `unidad_margen_min`, `unidad_margen_max`, `unidad_textos_sospechosos` (§5.4); los códigos de señal (`MARGEN_IMPLICITO`, `DECIMALES`, `OC_NO_MULTIPLO`, `DESCRIPCION_EMPAQUE`) se guardan en `producto.senales_unidad` y no son códigos de carga.

#### RF-DAT-016 · Costo vigente del producto

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el costo sin IVA de cada producto sirve para la clase de valor, el stock valorizado y la OC. Abasto sigue el orden del prototipo y muestra siempre de dónde sale. Un producto sin costo se muestra "sin costo", nunca como $0.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe determinar el costo vigente de un producto en este orden: (1) el mayor costo > 0 del producto en la foto de stock aceptada más reciente que trajo costo, entre todas las sucursales; (2) `producto.costo_unitario_clp`; (3) `costo_compra_clp` / f del producto × proveedor principal vigente; (4) "sin costo".
  2. **CA2 (no deseado).** Si una fila trae un costo ≤ 0, entonces Abasto debe ignorar ese costo y registrar la advertencia `COSTO_NO_VALIDO`, sin rechazar la fila.
  3. **CA3 (opcional).** Donde el mapeo de la carga tenga marcado `montos_con_iva`, Abasto debe dividir cada costo, precio y monto del archivo por (1 + `iva_tasa`) antes de guardarlo.
  4. **CA4 (ubicuo).** Abasto debe mostrar junto a cada costo su fuente y fecha ("del stock del dd-mm", "del maestro", "del proveedor principal") y, en la pantalla de edición, el texto "Si tu archivo de stock trae costo, ese costo manda".
  5. **CA5 (ubicuo).** Abasto debe contar y listar en Salud de datos (RF-DAT-121) los productos activos sin costo.
- **Fuentes:** [PMC §2.5] (máximo del costo del stock y respaldo del maestro solo si es > 0); [EXP §9.17]; 00 §3.3; [PIF §3 punto 7] y [A:services/inventario_service.py:103-104] (el prototipo contaba aparte el stock sin costo en vez de valorizarlo en cero).
- **Relacionados:** RF-DAT-044.CA5; 03 (clase de valor), 04 (valor de la OC).

#### RF-DAT-017 · Días de pedido y hora de corte del proveedor

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el período de revisión R sale de los días reales en que se puede pedir a cada proveedor, no de la frecuencia de carga. Este requisito guarda esos días, en general o por sucursal; 03 calcula R con ellos.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe guardar por proveedor, y opcionalmente por proveedor × sucursal, una de dos formas: `dias_semana` (uno o más días de lunes a domingo) o `cada_dias_habiles` (entero ≥ 1), más `hora_corte` opcional (HH:MM) y `dias_reparto` opcional (días de la semana).
  2. **CA2 (ubicuo).** Abasto debe aplicar a una sucursal la regla de esa sucursal si existe; si no, la general del proveedor.
  3. **CA3 (por estado).** Mientras `proveedor.acepta_pedidos` sea `cualquier_dia`, Abasto debe tratar todo día hábil de la sucursal como día de pedido y no exigir días.
  4. **CA4 (no deseado).** Si se guardan a la vez `dias_semana` y `cada_dias_habiles`, o ninguno con `acepta_pedidos` = `dias_fijos`, o una hora fuera de 00:00 a 23:59, entonces Abasto debe rechazar el cambio nombrando el campo.
  5. **CA5 (ubicuo).** Abasto debe aceptar en la columna `dias_pedido` del archivo de proveedores listas de días abreviados o completos ("lun, mié, vie"), "cualquier día" o "cada N", y registrar `VALOR_NO_RECONOCIDO` si no calza.
  6. **CA6 (por estado).** Mientras un proveedor no tenga días de pedido ni `acepta_pedidos` = `cualquier_dia`, Abasto debe mostrar en su ficha "Sin días de pedido: uso {`revision_defecto_dias_habiles`} días hábiles por defecto".
  7. **CA7 (por evento).** Cuando el Administrador guarda un cambio, Abasto debe registrarlo en `auditoria` y solicitar una corrida (03 RF-MOT-002, fila 4: maestro).
- **Fuentes:** [ESP Motor] (días de pedido reales por proveedor); [EXP §7.4]; [EXP §2.4]; [EXP §12 brecha 8]; [EXP §11 pregunta 23].
- **Relacionados:** entidad `dia_pedido_proveedor`; clave `revision_defecto_dias_habiles`; 03 (cálculo de R).

#### RF-DAT-018 · Rutas de traslado de la red

- **Etapa:** 1 · **Plan:** Pago
- **Descripción:** en la red, cada ruta de la bodega central a una sucursal (o entre sucursales) tiene plazo, días de despacho y costo. Abasto las crea con valores por defecto para que la red funcione desde el primer día, y el Administrador las ajusta.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Donde la función `red_multisucursal` esté habilitada, cuando una empresa tiene una sucursal con rol `bodega_central` y se activa una sucursal, Abasto debe crear la ruta bodega central → sucursal con `plazo_dias_habiles` = `plazo_traslado_defecto_dias_habiles` (1), `dias_despacho` vacío y costos vacíos.
  2. **CA2 (ubicuo).** Abasto debe guardar por ruta `sucursal_origen_id`, `sucursal_destino_id`, `plazo_dias_habiles` (entero ≥ 0), `dias_despacho` (días de la semana; vacío = 03 usa `ciclo_despacho_defecto_dias_habiles`), `costo_fijo_clp` ≥ 0 por despacho y `costo_variable_clp` ≥ 0 por unidad base [PROPUESTA].
  3. **CA3 (ubicuo).** Abasto debe permitir al Administrador agregar rutas entre dos sucursales que no son la bodega central, para traslados entre sucursales.
  4. **CA4 (no deseado).** Si el origen y el destino son la misma sucursal, o ya existe la ruta de ese par, entonces Abasto debe rechazarla.
  5. **CA5 (no deseado).** Si la función `red_multisucursal` no está habilitada, entonces la API debe rechazar toda operación sobre rutas con el mensaje "Las rutas de traslado son parte del plan Pago", y Abasto no debe mostrar la pantalla `/datos/rutas-traslado`.
  6. **CA6 (por evento).** Cuando el Administrador guarda un cambio, Abasto debe registrarlo en `auditoria` y solicitar una corrida (03 RF-MOT-002, fila 4: maestro).
- **Fuentes:** [ESP Planes]; [ESP Motor]; [EXP §6.3]; [EXP §6.7]; [PMC §4] (plazo de traslado 1 o 2 días y ciclo de despacho 5 en el prototipo); [EXP §11 preguntas 45 y 48].
- **Relacionados:** entidad `ruta_traslado`; contrato C6; 03 (red), 04 (traslados).

#### RF-DAT-019 · Alias de sucursales en los archivos

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** los sistemas de las pymes escriben la sucursal de varias formas (código, nombre, bodega interna). Abasto la resuelve con reglas fijas y guarda los alias que la persona confirma. Un valor también puede quedar como "ignorar", por ejemplo una bodega que no participa o una sucursal fuera del plan Gratis.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe resolver el valor de la columna `sucursal` en este orden: `sucursal.codigo` exacto, `sucursal.nombre` normalizado, `sucursal_alias.texto_origen` normalizado (minúsculas, sin tildes, sin signos, espacios simples).
  2. **CA2 (por estado).** Mientras la empresa tenga una sola sucursal activa y el archivo no traiga columna `sucursal`, Abasto debe asignar todas las filas a esa sucursal.
  3. **CA3 (por evento).** Cuando un valor no se resuelve, Abasto debe pedir su asignación a una sucursal o a "ignorar" (RF-DAT-045) y guardar la decisión como `sucursal_alias` de la empresa, reutilizable en todas las cargas.
  4. **CA4 (ubicuo).** Abasto debe sumar en una misma sucursal las filas de valores distintos que resuelven a ella (por ejemplo, dos bodegas internas).
  5. **CA5 (por evento).** Cuando una fila resuelve a "ignorar", Abasto debe omitirla y contarla en `SUCURSAL_IGNORADA` (fila omitida, no error).
  6. **CA6 (por estado).** Mientras el usuario sea Encargado, Abasto debe ofrecerle asignar valores solo a sus sucursales o a "ignorar", y debe registrar `SUCURSAL_NO_PERMITIDA` en toda fila que resuelva a otra sucursal.
  7. **CA7 (ubicuo).** La pantalla `/datos/ajustes` debe listar los alias de cada sucursal con quién y cuándo los creó, y permitir al Administrador borrarlos.
- **Fuentes:** [PMD §6.13] y [B:motor/lectores_excel.py:150-160] (códigos y sucursales con grafías distintas y espacios finales); [PMC §2.2 punto 2] (normalización de ubicaciones del prototipo, escrita en el código); [ESP Roles].
- **Relacionados:** entidad nueva `sucursal_alias`; RF-DAT-045.

### 3.3 Calendario y feriados

#### RF-DAT-020 · Calendario de atención de empresa y sucursal

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** todos los plazos y ciclos se cuentan en días hábiles de cada sucursal. La empresa tiene un calendario por defecto y cada sucursal puede tener el suyo. El prototipo contaba solo de lunes a viernes, sin feriados, y dividía por 22.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando se crea una empresa, Abasto debe crear su calendario (`calendario.sucursal_id` nulo) con `dias_semana_atencion` = `calendario_dias_semana_defecto` (lunes a viernes) y `abre_feriados` = no.
  2. **CA2 (ubicuo).** Abasto debe aplicar a cada sucursal su propio calendario si existe y, si no, el de la empresa.
  3. **CA3 (ubicuo).** Abasto debe guardar en cada calendario `dias_semana_atencion` (al menos un día) y `abre_feriados`: si es sí, la sucursal abre los feriados que no son irrenunciables.
  4. **CA4 (ubicuo).** La pantalla `/datos/calendario` debe mostrar, para la empresa y cada sucursal, los días de atención, si abre feriados, la región y comuna de la sucursal, los feriados que le aplican en el año en curso y el siguiente, sus días especiales y una tabla con los días hábiles de cada mes de esos dos años (H_m).
  5. **CA5 (por estado).** Mientras una sucursal no tenga región, Abasto debe mostrar en el calendario "Indica la región de {sucursal} para aplicar sus feriados regionales" y no aplicarle feriados regionales.
  6. **CA6 (por evento).** Cuando el Administrador guarda un cambio, Abasto debe registrarlo en `auditoria` y solicitar una corrida (03 RF-MOT-002, fila 4: maestro).
  7. **CA7 (por estado).** Mientras el usuario sea Comprador, Abasto debe mostrar el calendario sin edición; al Encargado, solo el de sus sucursales y sin edición.
- **Fuentes:** [ESP Motor]; [EXP Convenciones] (base de tiempo única); [EXP §3.4]; [EXP §12 brecha 1]; [EXP §11 pregunta 3]; [A:services/calendario.py:13, 23-39] (el prototipo no consideraba feriados).
- **Relacionados:** entidad `calendario`; RF-DAT-023; clave `calendario_dias_semana_defecto`; campos de sucursal `region_codigo` y `comuna` (01 RF-PLAT-020.CA2).

#### RF-DAT-021 · Feriados de Chile mantenidos por la plataforma

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** los feriados se guardan una vez para toda la plataforma y los mantiene el fundador, porque varios cambian de fecha cada año y algunos se fijan por ley durante el año. Hay feriados nacionales, irrenunciables y regionales.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El panel de plataforma (`/plataforma/feriados`) debe permitir al super-admin crear, editar y borrar feriados con `fecha`, `nombre`, `tipo` (`nacional`, `irrenunciable`, `regional`), `region_codigo` (código ISO 3166-2:CL, por ejemplo `CL-RM`; obligatorio si y solo si es regional) y `comuna` (opcional, solo si es regional), y cargar una lista anual desde un CSV con esas columnas.
  2. **CA2 (ubicuo).** Abasto debe aplicar los feriados `nacional` e `irrenunciable` a todas las sucursales, y un feriado `regional` solo a las sucursales de esa región (y de esa comuna, si el feriado la indica).
  3. **CA3 (ubicuo).** Antes de abrir la plataforma a clientes, la tabla de feriados debe cubrir desde el 1 de enero del año que contiene la fecha de hoy menos `historia_ideal_meses` hasta el 31 de diciembre del año siguiente al actual, cargada desde una fuente oficial que elige el fundador (sin verificar cuál).
  4. **CA4 (por evento).** Cuando faltan menos de `feriados_anticipacion_dias_corridos` (60) días para el 31 de diciembre del último año con feriados cargados, el panel de plataforma debe crear una alerta `feriados_faltantes` con `empresa_id` nulo (es de la plataforma) y no repetirla mientras siga abierta; la alerta se cierra sola al cargar los feriados del año siguiente (01 RF-ADM-030.CA2).
  5. **CA5 (no deseado).** Si una corrida necesita días de un año sin feriados cargados, entonces Abasto debe contar ese año sin feriados y entregar esa condición al motor para que la marque [03, explicación] (no debe detener la corrida).
  6. **CA6 (por evento).** Cuando el super-admin cambia un feriado, Abasto debe registrarlo en `auditoria` (acción de plataforma) y aplicarlo desde la próxima corrida de cada empresa, sin encolar corridas inmediatas.
  7. **CA7 (por estado).** Mientras el usuario no sea super-admin, Abasto debe mostrar los feriados sin edición.
- **Fuentes:** [ESP Motor] (feriados de Chile); [EXP Convenciones]; [EXP §3.4]; 00 §5.2 (`feriado` es tabla de plataforma).
- **Relacionados:** entidad `feriado` (campo nuevo `comuna`); tipo de alerta nuevo `feriados_faltantes`; clave `feriados_anticipacion_dias_corridos`.

#### RF-DAT-022 · Días especiales de cierre o apertura

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** la pyme registra los días en que cerró o abrió fuera de lo normal: inventario, mudanza, un feriado en que sí abrió. Se pueden registrar días pasados, porque cambian los días hábiles de los meses de la historia.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe permitir al Administrador registrar un `dia_especial` con `fecha` (pasada o futura), `sucursal_id` (nulo = toda la empresa), `es_cerrado` (sí = cierre; no = apertura) y `motivo` (texto obligatorio).
  2. **CA2 (no deseado).** Si ya existe un día especial con la misma fecha y el mismo alcance, entonces Abasto debe rechazar el nuevo y ofrecer editar el existente.
  3. **CA3 (por evento).** Cuando se registra una apertura en un feriado irrenunciable, Abasto debe advertir "Es un feriado irrenunciable: confirma que esa sucursal sí abrió" y guardarla solo si el Administrador confirma.
  4. **CA4 (por evento).** Cuando se guarda o borra un día especial, Abasto debe registrarlo en `auditoria` y solicitar una corrida (03 RF-MOT-002, fila 4: maestro).
- **Fuentes:** [ESP Motor]; [EXP §11 pregunta 3] (cierres temporales, inventarios o mudanzas).
- **Relacionados:** entidad `dia_especial`; RF-DAT-023.

#### RF-DAT-023 · Regla única de día hábil

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una sola definición de día hábil, que usan el motor, la frescura de los datos y las OC. 03 la aplica en todos los cálculos.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe decidir si el día d es hábil para la sucursal s con esta precedencia, y gana la primera regla que aplica: (1) día especial de s en d; (2) día especial de la empresa en d; (3) feriado irrenunciable que aplica a s: no hábil; (4) otro feriado que aplica a s: no hábil, salvo que el calendario de s tenga `abre_feriados` = sí; (5) d es hábil si su día de la semana está en `dias_semana_atencion` del calendario de s.
  2. **CA2 (ubicuo).** Abasto debe calcular H_m de s como el número de días hábiles de s en el mes m, y H_año como la suma de los H_m de los 12 meses cerrados que terminan en el último mes cerrado antes de la fecha de datos (ventana móvil, no el año calendario; 03 §3.2, 00 §4.2).
  3. **CA3 (ubicuo).** Abasto debe ofrecer al motor y a los demás módulos tres funciones con el mismo resultado: `es_dia_habil(s, d)`, `dias_habiles_mes(s, m)` y `dias_habiles_entre(s, d1, d2)` (días hábiles en el intervalo d1 < d ≤ d2).
  4. **CA4 (ubicuo).** Una prueba automática debe comprobar, con un calendario de lunes a sábado y un feriado regional, que las tres funciones dan el mismo conteo que una cuenta día por día.
- **Fuentes:** 00 §3.4; [EXP Convenciones]; [EXP §3.4]; [ESP Motor] (error del prototipo: plazo en días corridos dividido por 22).
- **Relacionados:** contrato C1; 03 (plazos, H_m), 04 (fecha esperada).

### 3.4 Tipos de archivo, campos canónicos y plantillas

#### 3.4.1 Campos canónicos por tipo

Cada tipo de archivo tiene una lista cerrada de campos. "Campo" es el nombre canónico (el de la API y del mapeo); "Encabezado" es el título de la columna en la plantilla. "Fija o única" significa que el campo puede faltar si la sucursal se elige al subir o si la empresa tiene una sola sucursal activa. Formatos de lectura en RF-DAT-052.

**T1 · `ventas`** (historia y ventas nuevas)

| Campo | Encabezado | Obligatorio | Formato | Regla |
|---|---|---|---|---|
| `codigo_producto` | Código producto | Sí | Texto | RF-DAT-051 |
| `sucursal` | Sucursal | Sí, salvo fija o única | Texto: código, nombre o alias | RF-DAT-019 |
| `fecha` | Fecha | Sí, salvo que venga `periodo` | Fecha | No posterior a hoy; dentro del período declarado |
| `periodo` | Mes | En lugar de `fecha`, solo para historia | Mes | Solo meses cerrados (RF-DAT-082) |
| `cantidad` | Cantidad | Sí | Número, unidades base | Puede ser negativa |
| `tipo_documento_origen` | Tipo de documento | No (recomendado) | Texto | Se clasifica con RF-DAT-100 |
| `numero_documento` | N° documento | No (recomendado) | Texto | Permite detectar duplicados y ventas especiales |
| `linea` | Línea | No | Entero ≥ 1 | Línea dentro del documento |
| `documento_referencia` | Documento de referencia | No | Texto | N° del documento que corrige una nota de crédito |
| `codigo_referencia_nc` | Código referencia NC | No | 1, 2 o 3 | RF-DAT-101 |
| `cliente_ref` | RUT o código del cliente | No | Texto | Se guarda seudonimizado (RF-DAT-104) |
| `monto_neto_clp` | Monto neto | No | Número, CLP | Sin IVA salvo que se marque `montos_con_iva` |
| `descripcion` | Descripción | No | Texto | Completa la descripción de un producto nuevo |

La granularidad de la carga sale de los campos mapeados: `mes` si viene `periodo`; `documento` si viene `numero_documento`; `dia` en otro caso. Se guarda en cada fila (`venta.granularidad`).

**T2 · `stock`** (foto al cierre del día)

| Campo | Encabezado | Obligatorio | Formato | Regla |
|---|---|---|---|---|
| `codigo_producto` | Código producto | Sí | Texto | RF-DAT-051 |
| `sucursal` | Sucursal | Sí, salvo fija o única | Texto | RF-DAT-019 |
| `ubicacion_interna` | Bodega interna | No | Texto | Las filas se suman por sucursal (RF-DAT-071) |
| `stock_fisico` o `stock_disponible` | Stock | Sí (uno de los dos) | Número, unidades base | Puede ser negativo. Al confirmar se elige si es físico o disponible (RF-DAT-110) |
| `comprometido` | Comprometido | No | Número ≥ 0 | RF-DAT-110 |
| `stock_consignacion` | Stock en consignación | No | Número ≥ 0 | Mercadería de un proveedor en tu bodega, que no es tuya [EXP §9.14] |
| `fecha` | Fecha | No | Fecha | El día en que se contó el stock. Si no viene, vale la de hoy en Chile y se puede elegir otra al subir (RF-DAT-002.CA3) |
| `costo_unitario_clp` | Costo unitario | No | Número > 0, CLP | RF-DAT-016 |
| `descripcion` | Descripción | No | Texto | Completa la descripción de un producto nuevo |

**T3 · `productos`** (maestro)

| Campo | Encabezado | Obligatorio | Formato | Regla |
|---|---|---|---|---|
| `codigo_producto` | Código producto | Sí | Texto | RF-DAT-051 |
| `descripcion` | Descripción | Sí al crear | Texto | |
| `unidad_base` | Unidad | No ("unidad") | Texto | Unidad de venta y stock |
| `es_fraccionable` | Se vende fraccionado | No (No) | Sí/No | Metro, kilo, litro |
| `familia` | Familia | No | Texto | |
| `marca` | Marca | No | Texto | |
| `estado_ciclo_vida` | Estado | No (activo) | Activo, Descontinuado, En liquidación, Solo a pedido | RF-DAT-011 |
| `es_critico` | Crítico | No (No) | Sí/No | "No me puede faltar nunca" |
| `es_estacional_declarado` | De temporada | No (No) | Sí/No | |
| `es_importado` | Importado | No (No) | Sí/No | |
| `es_kit_virtual` | Kit que se arma al vender | No (No) | Sí/No | No se compra [EXP §9.13] |
| `vida_util_dias_corridos` | Vida útil (días) | No | Entero ≥ 1 | Dato para 03; la lógica completa llega en E4 |
| `costo_unitario_clp` | Costo unitario | No | Número > 0 | Sin IVA |
| `precio_venta_clp` | Precio de venta | No | Número > 0 | Sin IVA |
| `proveedor_principal` | Proveedor principal | No | Código, RUT o nombre | RF-DAT-013, RF-DAT-014.CA6 |
| `reemplazado_por` | Reemplazado por | No | Código del sucesor | RF-DAT-012 |
| `factor_reemplazo` | Factor de reemplazo | No (1) | Número > 0 | |
| `es_intercambiable` | Intercambiable | No (Sí) | Sí/No | |

**T4 · `proveedores`**

| Campo | Encabezado | Obligatorio | Formato | Regla |
|---|---|---|---|---|
| `codigo` | Código proveedor | No | Texto | Si falta, Abasto lo genera (RF-DAT-013.CA3) |
| `nombre` | Nombre | Sí | Texto | |
| `rut` | RUT | No | RUT con dígito verificador | |
| `correo_pedidos` | Correo para pedidos | No | Correo | |
| `es_importado` | Importado | No (No) | Sí/No | |
| `monto_minimo_clp` | Monto mínimo de pedido | No | Número ≥ 0 | Sin IVA |
| `costo_flete_clp` | Costo de flete | No | Número ≥ 0 | Sin IVA, por pedido bajo el mínimo |
| `plazo_declarado_dias_habiles` | Plazo (días hábiles) | No | Entero ≥ 1 | |
| `dias_pedido` | Días de pedido | No | "lun, mié", "cualquier día", "cada N" | RF-DAT-017.CA5 |
| `hora_corte` | Hora de corte | No | HH:MM | |

**T5 · `producto_proveedor`** (condiciones de compra)

| Campo | Encabezado | Obligatorio | Formato | Regla |
|---|---|---|---|---|
| `codigo_producto` | Código producto | Sí | Texto | |
| `proveedor` | Proveedor | Sí | Código, RUT o nombre | RF-DAT-013.CA1 |
| `codigo_proveedor` | Código del producto en el proveedor | No | Texto | |
| `unidad_compra` | Unidad de compra | No (unidad base) | Texto | Caja, rollo, saco |
| `factor` | Unidades por unidad de compra | No (1) | Número > 0 | |
| `moq` | Mínimo de compra (unidades) | No (0) | Número ≥ 0 | Unidades base |
| `multiplo` | Múltiplo (unidades) | No (1) | Número > 0 | Unidades base |
| `costo_compra_clp` | Costo por unidad de compra | No | Número > 0 | Sin IVA |
| `es_principal` | Proveedor principal | No (No) | Sí/No | |
| `fecha_desde` | Vigente desde | No (día de la carga) | Fecha | RF-DAT-014.CA3 |

**T6 · `ordenes_compra`** (OC hechas fuera de Abasto, abiertas o con su recepción)

| Campo | Encabezado | Obligatorio | Formato | Regla |
|---|---|---|---|---|
| `numero_oc` | N° OC | Sí | Texto | Una OC = proveedor + número; varias filas = varias líneas |
| `proveedor` | Proveedor | Sí | Código, RUT o nombre | |
| `sucursal` | Sucursal de destino | Sí, salvo fija o única | Texto | |
| `codigo_producto` | Código producto | Sí | Texto | |
| `linea` | Línea | No | Entero ≥ 1 | |
| `fecha_oc` | Fecha de envío de la OC | Sí | Fecha | No posterior a hoy |
| `cantidad_pedida` | Cantidad pedida | Sí | Número > 0 | Unidades base, o de compra si el mapeo lo indica (RF-DAT-001.CA2) |
| `cantidad_recibida` | Cantidad recibida | No (0) | Número ≥ 0 | Acumulada a la fecha |
| `cantidad_pendiente` | Cantidad pendiente | No | Número ≥ 0 | |
| `fecha_esperada` | Fecha comprometida por el proveedor | No | Fecha | |
| `fecha_recepcion` | Fecha de recepción | No | Fecha | Fecha de la última recepción |
| `estado` | Estado | No | Texto | Se clasifica como abierta, cerrada o anulada (RF-DAT-045) |
| `costo_unitario_clp` | Costo unitario | No | Número > 0 | Sin IVA |

**T7 · `recepciones`** (llegadas contra OC ya conocidas por Abasto)

| Campo | Encabezado | Obligatorio | Formato | Regla |
|---|---|---|---|---|
| `numero_oc` | N° OC | Sí | Texto | De una OC externa o de Abasto (RF-DAT-074) |
| `proveedor` | Proveedor | Sí | Código, RUT o nombre | |
| `sucursal` | Sucursal | Sí, salvo fija o única | Texto | |
| `codigo_producto` | Código producto | Sí | Texto | |
| `fecha_recepcion` | Fecha de recepción | Sí | Fecha | No posterior a hoy |
| `cantidad` | Cantidad recibida | Sí | Número > 0 | |
| `numero_documento` | Guía o factura del proveedor | No | Texto | |

**T8 · `comprometido`** (vendido por retirar o reservado)

| Campo | Encabezado | Obligatorio | Formato | Regla |
|---|---|---|---|---|
| `codigo_producto` | Código producto | Sí | Texto | |
| `sucursal` | Sucursal | Sí, salvo fija o única | Texto | |
| `cantidad` | Cantidad comprometida | Sí | Número ≥ 0 | |
| `fecha` | Fecha | No | Fecha | Si no viene, se elige al subir |
| `numero_documento` | N° nota de venta o factura | No | Texto | Las filas se suman por producto |
| `linea` | Línea | No | Entero ≥ 1 | |

#### 3.4.2 Alias iniciales de encabezados

Valores iniciales de la clave de plataforma `alias_columnas` (RF-DAT-042). Se comparan normalizados (minúsculas, sin tildes, solo letras y números). El encabezado de la plantilla siempre es alias de su campo.

| Campo | Alias iniciales | Fuente |
|---|---|---|
| `codigo_producto` | producto, codigo, codigo producto | [A:services/ventas_loader.py:21-37]; [A:services/stock_loader.py:19-30] |
| `sucursal` | sucursal, sucursal id, sucursalid, nombre sucursal | [A:services/ventas_loader.py:21-37] |
| `periodo` | periodo, mes, anio mes | [A:services/ventas_loader.py:21-37] |
| `cantidad` (ventas) | cantidad, cantidad vendida, venta, ventas, unidades | [A:services/ventas_loader.py:21-37] |
| `stock_fisico` | stock, cantidad | [A:services/stock_loader.py:19-30] |
| `tipo_documento_origen` | tipo documento, tipodocto | [B:motor/REFERENCIA_MODELO.md:25-27] |
| `monto_neto_clp` | neto, total neta, monto neto | [B:motor/REFERENCIA_MODELO.md:25-27] |
| `descripcion` | descripcion, glosa | [A:services/inventario_ciclico_service.py:54-75] |
| `costo_unitario_clp` | costo, costo unitario | [A:services/inventario_ciclico_service.py:54-75] |
| `numero_documento` | n documento, no documento, numero documento, folio | [PROPUESTA] |
| `fecha` | fecha, fecha documento, fecha emision | [PROPUESTA] |

Los alias propios de cada sistema de ventas (perfiles por ERP) los agrega el fundador a `alias_columnas` a medida que los conoce, sin tocar código; no se inventan aquí [EXP §10.7].

#### RF-DAT-030 · Catálogo cerrado de tipos y campos

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** Abasto acepta ocho tipos de archivo, cada uno con los campos de §3.4.1. Un archivo es de un solo tipo. Esto da a la validación, a las plantillas y a Abastin una sola lista de verdad.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe aceptar solo los tipos `ventas`, `stock`, `productos`, `proveedores`, `producto_proveedor`, `ordenes_compra`, `recepciones` y `comprometido`, cada uno con los campos de §3.4.1, y debe tratar cada archivo como de un solo tipo.
  2. **CA2 (ubicuo).** Abasto debe exigir que cada campo obligatorio del tipo quede asignado a una columna o, donde §3.4.1 lo permite, a un valor fijo elegido al subir.
  3. **CA3 (ubicuo).** Abasto no debe guardar en la base de datos el contenido de ninguna columna sin asignar; esas columnas se informan con la advertencia `COLUMNA_IGNORADA` y se muestran antes de confirmar.
  4. **CA4 (ubicuo).** Abasto debe exponer el catálogo (tipos, campos, encabezados, obligatoriedad, formatos y alias) por la API, para que lo usen la pantalla de mapeo, las plantillas y la herramienta de Abastin.
- **Fuentes:** 00 §5.3 (`carga_archivo.tipo`); [ESP Recorrido 3]; [EXP §9.1]; [PMD §5.1] y [A:models/sugerido.py:30-34] (en el prototipo las columnas ignoradas se informaban con un aviso que nadie leyó y se perdieron columnas útiles).
- **Relacionados:** RF-DAT-031, RF-DAT-042, RF-DAT-044.

#### RF-DAT-031 · Plantillas descargables por tipo

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** para quien no tiene una exportación lista, Abasto ofrece una plantilla por tipo que se reconoce sin preguntas. Las instrucciones van en la misma planilla y no hay fila de ejemplo en los datos, para que nadie cargue un ejemplo por error.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La pantalla `/datos/plantillas`, la carga inicial y la carga del día deben ofrecer para cada tipo una plantilla .xlsx y una .csv (UTF-8 con BOM, separador punto y coma).
  2. **CA2 (ubicuo).** La plantilla .xlsx debe tener una hoja "Datos" solo con los encabezados de §3.4.1, con las columnas de código, número de documento, número de OC y sucursal en formato Texto, y una hoja "Instrucciones" con, por campo: encabezado, si es obligatorio, formato, un ejemplo y qué significa.
  3. **CA3 (ubicuo).** La hoja "Instrucciones" debe incluir estos consejos: "No dejes filas de totales", "Escribe los códigos como texto para no perder los ceros", "Costos y montos sin IVA", "No incluyas nombres ni direcciones de clientes" y, en ventas, "Si puedes, incluye el N° de documento y el tipo de documento: así detectamos duplicados y ventas especiales".
  4. **CA4 (por evento).** Cuando se sube una plantilla de Abasto con sus encabezados sin cambios, Abasto debe asignar todas sus columnas con reglas (RF-DAT-042), sin llamar a Abastin.
  5. **CA5 (opcional).** Donde la empresa tenga una sola sucursal activa, la instrucción de la columna Sucursal debe decir "Opcional: tienes una sola sucursal".
  6. **CA6 (ubicuo).** La plantilla, su hoja "Instrucciones" y la ayuda de columnas de la pantalla de revisión deben marcar cada columna obligatoria con " *" después del encabezado ("Código producto *") y decir "Las columnas con * son obligatorias". Abasto debe reconocer el encabezado con o sin el "*" (04-12-2026).
- **Fuentes:** [ESP Recorrido 3]; [PIF §2.9.4] y [A:routers/inventario_ciclico.py:296-311], [A:services/inventario_ciclico_service.py:49-76] (plantilla descargable con encabezados, alias y obligatorias en el prototipo); [EXP §9.2].
- **Relacionados:** RF-DAT-030.

#### RF-DAT-032 · Formatos de archivo aceptados y lectura

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** Abasto lee los formatos que exportan los sistemas chilenos y las planillas de la pyme, incluidos CSV con punto y coma y en codificación de Windows. Nunca ejecuta macros y rechaza los libros que traen macros o vínculos externos, porque otro usuario de la empresa puede descargar el original (RF-DAT-131) y abrirlo en su Excel.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe aceptar archivos .xlsx, .xlsm, .xls, .csv y .txt delimitado [PROPUESTA: .xls y .txt se suman a los formatos del prototipo] de hasta `carga_tamano_max_mb` (100) MB (el .txt se reconoce igual que el CSV). Como la subida va directo al almacenamiento, el control del tipo real, las macros y los vínculos ocurre en el paso `leer` del trabajo `cargas.procesar` (06 RF-SEG-015.CA4): la carga pasa de `recibida` a `rechazada`, el objeto se borra del almacenamiento y no se guarda ninguna fila. Abasto debe rechazar así: con `TIPO_ARCHIVO_NO_PERMITIDO`, otro formato o un archivo cuyo contenido no corresponde a su extensión; con `ARCHIVO_DEMASIADO_GRANDE`, un tamaño mayor; con `ARCHIVO_CON_MACROS`, un libro que contenga `xl/vbaProject.bin`, `xl/macrosheets/` u hojas de diálogo (`xl/dialogsheets/`) o, en .xls, los flujos `_VBA_PROJECT_CUR` o `Macros` u hojas de macros de Excel 4.0; y con `ARCHIVO_CON_VINCULOS`, un libro con vínculos a otros libros (`xl/externalLinks/` o, en .xls, referencias externas) o con conexiones de datos (`xl/connections.xml`, `xl/queryTables/`). Los mensajes son los de §3.6.1.
  2. **CA2 (ubicuo).** Abasto debe leer un CSV o TXT como UTF-8 (con o sin BOM) y, si no es UTF-8 válido, como Windows-1252.
  3. **CA3 (ubicuo).** Abasto debe detectar el separador entre punto y coma, coma, tabulador y barra vertical como el que más se repite en la fila de encabezados, con empate a favor del punto y coma, y permitir cambiarlo en la confirmación.
  4. **CA4 (ubicuo).** Abasto debe leer de Excel los valores ya calculados de las fórmulas, nunca ejecutar macros, y leer también las filas ocultas, avisando con `FILAS_OCULTAS` cuántas había.
  5. **CA5 (no deseado).** Si el archivo está protegido con clave, dañado o no se puede leer, entonces Abasto debe rechazar la carga con el error de archivo `ARCHIVO_ILEGIBLE` ("No pude abrir el archivo. Ábrelo en Excel, guárdalo como .xlsx sin clave y súbelo de nuevo").
  6. **CA6 (no deseado).** Si el archivo no trae filas de datos, entonces Abasto debe rechazarlo con `ARCHIVO_SIN_FILAS`, salvo en ventas, donde un archivo sin filas es válido (un período sin ventas) y pasa a los controles de archivo (§3.7).
  7. **CA7 (no deseado).** Si al leer el archivo el trabajador supera los límites de lectura segura de RF-SEG-015.CA6 (tamaño descomprimido, entradas, razón de compresión, filas, columnas o celdas), entonces el trabajador debe dejar de leerlo y Abasto debe rechazar la carga con el error de archivo `ARCHIVO_SOSPECHOSO`, sin usar ninguna fila y sin ofrecer la descarga del original (RF-DAT-131.CA4).
- **Fuentes:** [EXP §9.2] (CSV con punto y coma, con mapeo de columnas); [PMD §5.1] y [A:services/excel_loader.py:270-283] (UTF-8 con BOM y separador detectado en la fila de encabezados); [EXP §10.7]; 00 §8.3 (`carga_tamano_max_mb`); RF-SEG-015.CA3, CA4 y CA6 (controles técnicos de la subida y la lectura).
- **Relacionados:** RF-DAT-041, RF-DAT-131; RF-SEG-015 (06 aplica esta lista de formatos y estos códigos); 07 (`carga_archivo.formato`).

### 3.5 Subida y reconocimiento de columnas

#### RF-DAT-040 · Subida de archivos en un envío

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** la persona sube uno o varios archivos juntos (un "envío"), por ejemplo el stock y las ventas del día. Cada archivo es una carga con su estado. Agruparlos permite calcular una sola vez cuando terminan todos.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un usuario sube uno o más archivos en una misma acción, Abasto debe crear por cada archivo un `carga_archivo` en estado `recibida`, con el mismo `envio_id`, el archivo guardado en almacenamiento privado, su hash SHA-256, `nombre_archivo`, `subida_por` y `origen` = `manual`.
  2. **CA2 (por evento).** Cuando los encabezados del archivo calzan con un mapeo confirmado de un solo tipo (RF-DAT-046), Abasto debe asignar el tipo de ese mapeo; si no, debe pedir el tipo al usuario, con una propuesta de Abastin donde la IA esté disponible.
  3. **CA3 (ubicuo).** Abasto debe pedir al subir solo lo que el archivo no trae: la sucursal fija si no hay columna `sucursal` y la empresa tiene más de una; la fecha de la foto en stock y comprometido sin columna `fecha`, que se ofrece pero no se exige (RF-DAT-002.CA3); el período en ventas, propuesto como la menor y la mayor fecha del archivo; las sucursales que incluye, propuestas como las que aparecen en las filas; y, en OC, si el archivo trae todas las OC abiertas (`es_foto_completa`).
  4. **CA4 (no deseado).** Si el período declarado de ventas no contiene todas las fechas del archivo, entonces Abasto debe rechazar la declaración con el mensaje "El período debe incluir del dd-mm-aaaa al dd-mm-aaaa, que son las fechas que trae el archivo".
  5. **CA5 (no deseado).** Si la empresa está `suspendida` o `por_eliminar`, entonces la API debe rechazar la subida con el mensaje de contacto de 01.
  6. **CA6 (no deseado).** Si el rol del usuario no puede subir ese tipo (RF-DAT-140), entonces la API debe rechazar la subida con "Tu rol no puede subir archivos de {tipo}. Pídeselo a un Administrador".
  7. **CA7 (ubicuo).** Abasto debe procesar cada carga en segundo plano en el trabajador y mostrar su estado en palabras ("Recibido", "Esperando que confirmes las columnas", "Revisando fila por fila", "Aceptado", "En cuarentena", "Rechazado", "Descartado", "Reemplazado por una carga más nueva").
  8. **CA8 (por evento).** Cuando una carga sale de `validando`, Abasto debe emitir `carga.aceptada`, `carga.rechazada` o `carga.en_cuarentena` según el caso, para que 01 avise a quien corresponde (00 §10.3).
- **Fuentes:** 00 §6.3; [ESP Recorrido 4] (cálculo en segundo plano y aviso al terminar); [ESP Arquitectura] (almacenamiento privado, cola de trabajos).
- **Relacionados:** RF-DAT-076 (cálculo por envío); campos nuevos `carga_archivo.envio_id`, `fecha_desde`, `fecha_hasta`, `es_foto_completa`.

#### RF-DAT-041 · Detección de hoja y fila de encabezados

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** los reportes de los sistemas suelen traer títulos y filtros antes de la tabla, y varias hojas. Abasto encuentra sola la tabla y deja que la persona lo corrija.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe usar la única hoja con datos de un libro Excel y, si hay más de una, pedir al usuario que elija, proponiendo la que tiene más filas.
  2. **CA2 (ubicuo).** Abasto debe buscar la fila de encabezados entre las primeras `carga_filas_escaneo_encabezado` (40) filas: primero la primera fila que contiene alias de todos los campos obligatorios del tipo; si no hay, la primera fila cuyas celdas no vacías son todas texto y cuyo número de celdas no vacías es el mayor entre las filas revisadas.
  3. **CA3 (ubicuo).** Abasto debe mostrar la hoja y la fila de encabezados elegidas en la confirmación y permitir cambiarlas, recalculando la vista previa.
  4. **CA4 (no deseado).** Si en las filas revisadas no hay ninguna fila que cumpla CA2, entonces Abasto debe dejar la carga en `esperando_mapeo` con el mensaje "No encontré la fila de títulos en las primeras {n} filas: indícala".
- **Fuentes:** [PMD §5.1] y [B:motor/lectores_excel.py:10-20, 33, 95-125] (encabezados detectados entre las primeras 40 filas en el prototipo).
- **Relacionados:** campos nuevos `mapeo_columnas.hoja`, `mapeo_columnas.fila_encabezado`.

#### RF-DAT-042 · Reconocimiento determinista de columnas

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** antes de usar IA, Abasto asigna las columnas que reconoce por su encabezado con un diccionario de alias. Es gratis, repetible y explica el porqué ("el encabezado 'Glosa' es un alias de Descripción").
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe normalizar cada encabezado a minúsculas, sin tildes y con solo letras y números, y compararlo con los alias del tipo en `alias_columnas`, prefiriendo la coincidencia literal antes que la normalizada.
  2. **CA2 (ubicuo).** Abasto debe asignar cada columna a lo más a un campo y cada campo a lo más a una columna.
  3. **CA3 (no deseado).** Si dos columnas calzan con el mismo campo, entonces Abasto no debe asignar ese campo por regla y debe marcarlo como "ambiguo" para que el usuario elija.
  4. **CA4 (ubicuo).** Abasto debe registrar en cada asignación su origen: `regla`, `abastin`, `usuario` o `mapeo_guardado`.
  5. **CA5 (ubicuo).** El super-admin debe poder agregar y quitar alias por tipo y campo en `alias_columnas` desde el panel de plataforma, con efecto en las cargas siguientes de todas las empresas y sin tocar código.
- **Fuentes:** [ESP Recorrido 3]; [PMD §5.1] y [B:motor/lectores_excel.py:41-64] (normalización y preferencia literal del prototipo); [A:services/excel_loader.py:37-46]; [PIF §4 punto 5] (los alias estaban escritos en el código).
- **Relacionados:** §3.4.2; clave nueva `alias_columnas`.

#### RF-DAT-043 · Propuesta de mapeo por Abastin

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** para las columnas que las reglas no reconocen, Abastin propone a qué campo corresponden mirando el encabezado y unos pocos valores de muestra. Nunca asigna nada sin que la persona confirme, y nunca ve el archivo completo.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando después de RF-DAT-042 quedan campos obligatorios sin asignar o columnas sin reconocer, y la IA de la empresa está disponible, Abasto debe pedir una propuesta a la herramienta de mapeo de Abastin [05, herramienta de propuesta de mapeo] con el tipo, los encabezados, el formato detectado de cada columna y hasta `mapeo_muestra_valores` (5) valores por columna.
  2. **CA2 (ubicuo).** Antes de mostrar o enviar los valores de muestra, Abasto debe aplicar la regla única de enmascarado de 05 RF-ABA-020.CA2: ‹RUT› en lugar de todo valor con forma de RUT (de persona o de empresa), ‹CORREO› y ‹TELEFONO› en lugar de correos y teléfonos, y ‹TEXTO› en lugar de cada valor de las columnas de cliente, vendedor, contacto, razón social, dirección o "nombre" (salvo que el encabezado diga producto, artículo, proveedor, sucursal o bodega). La misma muestra de `mapeo_muestra_valores` (5) valores sirve para la pantalla y para el modelo; las reglas de detección de 02 reconocen el RUT de persona y de empresa (módulo 11) y el teléfono chileno (+56, 9 dígitos).
  3. **CA3 (ubicuo).** Abasto debe descartar de la propuesta todo campo que no exista en el tipo, que se repita, o que apunte a una columna ya asignada por regla, y debe mostrar el resto como "Propuesto por Abastin" con una razón corta por columna.
  4. **CA4 (por estado).** Mientras la empresa haya alcanzado su tope de IA o el servicio de IA no responda, Abasto debe seguir ofreciendo la confirmación con reglas y selección manual, con el aviso "Hoy asigna las columnas a mano: Abastin no está disponible".
  5. **CA5 (ubicuo).** Abasto debe registrar el consumo de cada llamada con `consumo_ia.funcion` = `mapeo` (05).
  6. **CA6 (no deseado).** Si la herramienta devuelve un error o tarda más del límite que fija 06, entonces Abasto debe seguir como en CA4 y registrar el error en el monitoreo.
- **Fuentes:** [ESP Recorrido 3] (Abastin reconoce las columnas y el usuario confirma); [ESP Arquitectura] (Abastin llamado solo desde el servidor, consumo medido por empresa); 00 §7.1 (reconocimiento con tope); [LEY 21.719] (datos personales mínimos).
- **Relacionados:** 05 (herramienta y tope); RF-DAT-044.

#### RF-DAT-044 · Confirmación del mapeo con vista previa

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** la persona ve cómo leerá Abasto su archivo antes de que se use: qué columna es qué, cómo quedan los números y las fechas, y si los montos traen IVA. Recién al confirmar se valida fila por fila.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La pantalla `/datos/cargas/{id}/mapeo` debe mostrar por columna: encabezado, hasta `mapeo_muestra_valores` (5) valores de muestra, campo asignado y su origen, y un selector con los campos del tipo y "No usar esta columna".
  2. **CA2 (ubicuo).** La pantalla debe mostrar las primeras `mapeo_vista_previa_filas` (20) filas como las leerá Abasto (fechas dd-mm-aaaa y números con formato es-CL), y actualizarlas con cada cambio.
  3. **CA3 (ubicuo).** Abasto debe proponer el formato de los números escritos como texto así: (a) si un valor trae un punto y una coma, el signo que va último es el decimal; (b) si algún valor trae un solo punto seguido de 1, 2, o 4 o más dígitos (por ejemplo "1.5"), propone `punto_decimal`; (c) en otro caso propone `es_cl` (punto de miles y coma decimal). Si los valores dan señales opuestas, o solo hay valores con un punto seguido de exactamente 3 dígitos, debe pedir confirmar con un ejemplo ("Leí 1.234 como mil doscientos treinta y cuatro"). Guarda la elección en `mapeo_columnas.formato_numero` (`es_cl`, `punto_decimal`).
  4. **CA4 (ubicuo).** Abasto debe proponer el formato de fechas así: si algún valor tiene el primer número > 12, dd-mm-aaaa; si algún valor tiene el segundo número > 12, mm-dd-aaaa; si es aaaa-mm-dd, ese; en otro caso dd-mm-aaaa con aviso "No pude distinguir día y mes: confirma el formato". Guarda la elección en `mapeo_columnas.formato_fecha`.
  5. **CA5 (ubicuo).** La pantalla debe preguntar "¿Los montos de este archivo incluyen IVA?" cuando haya un campo de costo, precio o monto asignado, y "¿Este stock es físico o disponible (ya descontado lo vendido por retirar)?" en stock.
  6. **CA6 (no deseado).** Si falta asignar un campo obligatorio o queda un campo ambiguo, entonces Abasto debe deshabilitar "Confirmar" y nombrar lo que falta.
  7. **CA7 (por evento).** Cuando quien subió, un Administrador o un Comprador confirma, Abasto debe guardar o actualizar el `mapeo_columnas` (RF-DAT-046), registrar la confirmación en `auditoria` y pasar la carga a `validando`; "Descartar" debe pasarla a `descartada`.
  8. **CA8 (por estado).** Mientras el usuario sea Encargado, Abasto debe permitirle confirmar el mapeo solo de las cargas que él subió.
- **Fuentes:** 00 §6.3 (`esperando_mapeo → validando`); [EXP §9.2] ("1.234" puede leerse como 1,234; fechas dd-mm mezcladas con mm/dd); [A:services/excel_loader.py:198-212] (el prototipo leía "1.234" como 1,234 si no había coma); [PMD §5.1] (flujo en dos pasos: previsualizar y confirmar); [EXP §11 preguntas 8 y 10].
- **Relacionados:** campos nuevos `mapeo_columnas.formato_numero`, `formato_fecha`, `montos_con_iva`, `tipo_stock`, `cantidades_en_unidades_compra`.

#### RF-DAT-045 · Mapeo de valores: sucursales, tipos de documento y estados de OC

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** además de las columnas, algunos valores necesitan traducción: cada sucursal del archivo, cada tipo de documento (¿es venta, devolución, traslado?) y cada estado de OC. Abasto los pide una sola vez y los recuerda.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando se confirma el mapeo de columnas, Abasto debe listar, con su cantidad de filas, los valores distintos de `sucursal` que no se resuelven (RF-DAT-019), de `tipo_documento_origen` sin efecto en `mapeo_documento` y de `estado` de OC sin clasificar, y, salvo en el caso de CA5, debe exigir una asignación para cada uno antes de pasar a `validando`.
  2. **CA2 (ubicuo).** Abasto debe proponer un efecto para un tipo de documento nuevo con las palabras de `documento_palabras_efecto` ([PROPUESTA] por defecto: "factura" o "boleta" → `venta`; "nota de credito" o "nc" → `devolucion`; "traslado" → `traslado`; "consignacion" → `consignacion`) y, si no calza ninguna, no proponer nada; Abastin puede proponer los demás con su razón.
  3. **CA3 (ubicuo).** Abasto debe clasificar cada valor de `estado` de OC como `abierta`, `cerrada` o `anulada`, y guardar la clasificación en el `mapeo_columnas`.
  4. **CA4 (por evento).** Cuando una carga con mapeo guardado (que pasa directo a `validando`) trae valores sin asignar, Abasto debe dejarla en cuarentena con el motivo `VALORES_SIN_MAPEO` (RF-DAT-066), sin errores por fila por esa causa.
  5. **CA5 (por estado).** Mientras el usuario sea Encargado, Abasto no debe pedirle clasificar tipos de documento ni estados de OC: al confirmar las columnas, la carga pasa a `validando` y, si quedan valores sin clasificar, a cuarentena por CA4, con el mensaje "Un Administrador o Comprador debe clasificar estos valores" y el aviso `carga.en_cuarentena` a Administradores y Compradores.
  6. **CA6 (por evento).** Cuando se asigna un valor, Abasto debe guardarlo en `sucursal_alias`, `mapeo_documento` o el `mapeo_columnas` según corresponda y registrarlo en `auditoria`.
- **Fuentes:** [EXP §9.7]; [EXP §9.8]; [EXP §11 pregunta 12]; [PMC §2.2] (listas de documentos que restan y de sucursales escritas en el código del prototipo).
- **Relacionados:** RF-DAT-019, RF-DAT-100; clave nueva `documento_palabras_efecto`.

#### RF-DAT-046 · Reutilización de mapeos confirmados

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** la exportación diaria de la pyme tiene siempre las mismas columnas. Una vez confirmado el mapeo, las cargas siguientes pasan solas a la revisión fila por fila.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe guardar en cada `mapeo_columnas` el tipo, la `firma_encabezados` (el conjunto de encabezados normalizados, sin importar el orden), la correspondencia, la hoja, la fila de encabezados, los formatos y las opciones de RF-DAT-044.
  2. **CA2 (por evento).** Cuando llega un archivo cuya firma es igual a la de un mapeo guardado de la empresa, Abasto debe aplicar ese mapeo y pasar la carga de `recibida` a `validando` sin preguntar.
  3. **CA3 (no deseado).** Si la firma calza con mapeos de dos tipos distintos, entonces Abasto debe pedir el tipo al usuario antes de aplicar uno.
  4. **CA4 (por evento).** Cuando los encabezados difieren de todos los mapeos guardados del tipo, Abasto debe dejar la carga en `esperando_mapeo` con las columnas que coinciden ya asignadas desde el mapeo guardado más parecido (el que comparte más encabezados).
  5. **CA5 (ubicuo).** Abasto debe permitir a Administradores y Compradores ver y editar los mapeos guardados en `/datos/cargas`; una edición crea un mapeo nuevo y las cargas anteriores conservan el que usaron.
- **Fuentes:** [PIF §4 punto 5] ("recordar el mapeo por empresa y fuente"); [PMD §3.6] (`plantilla_mapeo`); 00 §6.3 (`recibida → validando` si hay un mapeo que calza).
- **Relacionados:** entidad `mapeo_columnas`.

#### Decisiones del prototipo para §3.5 (carga en dos pasos) [PROPUESTA]

Lo que 02 no dice y el prototipo decidió (19-11-2026); cada punto es `TODO(definitiva)` donde se aparta del texto de arriba:

- **Nada se guarda sin confirmar, siempre.** Aunque el mapeo calce entero con uno recordado (RF-DAT-046.CA2), la persona ve el resumen "Qué limpiamos" y confirma con un clic. Analizar prueba el guardado dentro de un punto de guardado que se deshace, para mostrar antes de confirmar también los errores que dependen de la base (un producto que no existe).
- **Mapeo recordado por encabezado**, no por firma: `mapeo_columna` guarda, por empresa y tipo, cada encabezado normalizado que la persona eligió (también "No usar esta columna"). Así una exportación con una columna nueva conserva lo demás (RF-DAT-046.CA4). Lo que reconoce el alias no se guarda.
- **Propuesta por similitud**: para un encabezado sin alias se propone el campo libre más parecido (difflib o inclusión de un alias de 4+ letras, desde 0,72); nunca se asigna solo. La propuesta de Abastin (RF-DAT-043) queda fuera del prototipo.
- **Hoja propuesta**: la que tiene más encabezados reconocidos (no la de más filas, RF-DAT-041.CA1): una hoja de resumen suele ser más larga que el detalle.
- **Filas omitidas y avisadas**: vacías, y de totales (una celda de texto que empieza con "total" o "subtotal" y el código vacío). Las celdas combinadas se separan copiando el valor a todo el rango (en .xlsx de más de 15 MB, que se leen por partes, no; se avisa).
- **Números**: cada valor se lee por sí solo con la regla de RF-DAT-044.CA3 (a); `(1.234)` es negativo. El formato por columna y la pregunta "Leí 1.234 como…" quedan para la definitiva. **Fechas**: día antes que mes siempre; también `dd.mm.aaaa`, `dd-mm-aa`, `5 nov 2026` y número de serie de Excel.
- **Ventas por mes**: cada fila con `periodo` (mes cerrado) se reparte en partes iguales en los días del mes, porque `venta` del prototipo no tiene granularidad; en la definitiva va `venta.granularidad = 'mes'`.
- **Duplicados casi iguales** (sin mayúsculas, espacios, guiones ni ceros a la izquierda, en el archivo o contra lo ya cargado): se proponen con un destino (el que ya existe; si no, el más repetido; entre números, el más largo) y solo se fusionan los que la persona marca. En maestros queda la primera fila de cada código fusionado.
- **Archivos grandes**: hasta `carga_tamano_max_mb` (100 MB), subidos en partes de 1 MB con avance; sobre 2 MB el análisis y la confirmación corren en segundo plano (en el prototipo, una tarea de fondo de la API, no el trabajador) y la web consulta el estado.
- **Formatos**: .xlsx, .xlsm sin macros, .xls, .csv y .txt (coma, punto y coma, tabulación o barra; UTF-8 con o sin BOM, o Latin-1). .xls (Excel antiguo) también se acepta, con los mismos límites y sin macros ni cifrado.
- **Cargas que no traban la puesta en marcha** (decisiones del fundador del 04-12-2026):
  - **Problemas agrupados**: la revisión y el resultado muestran los problemas por tipo (producto o sucursal que no está en Abasto, proveedor que no está, código repetido, falta una columna obligatoria, valor que no se pudo leer), con cuántas filas, cuántos códigos o nombres distintos y unos ejemplos, en vez de una línea por fila. La lista por fila (las primeras 100) sigue en la respuesta. Nunca hay más de 50 grupos: los que no caben se juntan en «Otros problemas» (con su cuenta, unas filas y unos ejemplos), y los textos que cita cada grupo se cortan; los «No entiendo «…»» de Temporada forman un solo grupo de la columna, no uno por texto.
  - **Orden de las planillas**: si la empresa aún no tiene productos y el archivo de ventas o stock nombra productos, o no tiene proveedores y el de productos nombra proveedores, o la mitad o más de las filas nombran un producto, sucursal o proveedor que Abasto no conoce, la revisión muestra primero un solo aviso, con solo lo que falló: si fallan las sucursales, únicamente el consejo de Configuración › Sucursales (mismo nombre que usa el sistema de la empresa); si fallan los productos, únicamente subir la planilla de productos completa, y solo dice «primero» cuando la empresa aún no tiene productos; si fallan los proveedores en la planilla de productos, subir proveedores «si vas a usarlos» o dejar vacía la columna Proveedor (es opcional). Ventas y stock nunca piden proveedores, y el aviso nunca lista la planilla que se está subiendo. Crear desde un archivo de ventas o stock los productos y sucursales que faltan queda como propuesta (choca con los límites del plan y con los campos obligatorios del producto).
  - **Ventas sin Cantidad**: no son error; la persona elige al revisar entre "Omitir esas filas" (lo propuesto: no se guardan) y "Dejarlas en cero". Cambiar la elección pide revisar de nuevo. El resumen dice cuántas fueron y la elección queda en `carga_previa.resultado.opciones`. Los conectores y el POST directo siguen tratándolas como error de su fila (RF-DAT-055.CA2).
  - **Letras mal guardadas**: un texto UTF-8 que se leyó como Windows-1252 ("BODEGA DAÃ‘ADOS") se corrige, en encabezados y en los textos descriptivos (descripción, nombre, unidad, contacto, región, comuna) de .xlsx, .xls y CSV, solo si la vuelta es exacta y el resultado trae letras del español; el resumen dice cuántos textos se corrigieron, con ejemplos. Las claves no se corrigen, para no separar lo que la empresa ya guardó: los códigos (de producto y de proveedor) se dejan como vienen y el resumen avisa «Estos códigos parecen tener letras mal guardadas: «CAÃ‘O-1». No los cambié para no separarlos de los que ya tienes; si quieres corregirlos, arréglalos en tu sistema y vuelve a subir». La sucursal se busca por nombre o código tal cual; si no calza y su forma corregida coincide con una sucursal de la empresa (sin mayúsculas ni espacios de más), se usa esa y el resumen lo dice; si no, el problema agrupado muestra las dos formas («BODEGA DAÃ‘ADOS (¿será BODEGA DAÑADOS?)»).
  - **Libro demasiado grande**: el tope de lo descomprimido de un .xlsx sigue en 200 MB. Todas las filas del libro quedan en memoria al revisarlo (unos 760 bytes por fila de ventas de 4 columnas, medido el 04-12-2026), así que subirlo pasaría los 512 MB de la API en Render Free; el mensaje explica cómo dividir el archivo según la planilla: ventas, en archivos de fechas que no se repitan (3 meses cada uno; cada archivo de ventas reemplaza las fechas que trae, por sucursal); stock, por ejemplo un archivo por sucursal, sin separar entre archivos las filas de un mismo producto y sucursal (dentro de un archivo se suman; un archivo posterior reemplaza al anterior en el mismo producto, sucursal y fecha); productos y proveedores, por filas, con cada código en un solo archivo. Si no se sabe qué planilla se sube, el mensaje trae un consejo para todas. Subir el tope pide leer y guardar por tandas (`TODO(definitiva)`).
  - **Códigos casi iguales**: el aviso dice en simple por qué se juntan ("«20 BXO5W30AA» y «20 bxo5w30aa» son el mismo producto escrito con mayúsculas y minúsculas distintas; los junto como «20 BXO5W30AA»").

#### RF-DAT-047 · Lista y detalle de cargas

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** un solo lugar para ver todo lo que se ha subido, en qué estado está y qué falló.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La pantalla `/datos/cargas` debe listar las cargas con tipo, sucursales, fecha de datos o período, nombre del archivo, quién y cuándo la subió, estado en palabras, filas válidas / total, número de errores y de advertencias, con filtros por tipo, estado, sucursal y rango de fechas, ordenada de la más nueva a la más antigua.
  2. **CA2 (ubicuo).** El detalle `/datos/cargas/{id}` debe mostrar el estado con su explicación, el resumen (filas leídas, válidas, con error y omitidas; productos; sucursales; período), los errores agrupados (RF-DAT-056), las advertencias, los motivos de cuarentena con sus acciones (RF-DAT-066), el mapeo usado y la descarga del archivo original (RF-DAT-131).
  3. **CA3 (por estado).** Mientras el usuario sea Encargado, la lista debe mostrar solo las cargas que él subió y las que cubren únicamente sus sucursales.
  4. **CA4 (ubicuo).** Una carga `reemplazada` debe mostrar cuál carga la reemplazó, con enlace.
- **Fuentes:** [PIF §2.9.1], [A:services/excel_loader.py:494-502] y la web del repositorio A en `apps/web/app/cargar/page.tsx:187-240` (la pantalla del prototipo mostraba filas, productos, sucursales, advertencias y columnas detectadas); [PIF §3 punto 11] (errores en palabras del usuario).
- **Relacionados:** RF-DAT-056, RF-DAT-066.

### 3.6 Validación por fila

#### RF-DAT-050 · Validación por fila y rechazo completo

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada fila se revisa contra las reglas de su tipo. Con un solo error bloqueante el archivo completo no se usa, para que nunca entre a medias, y cada error queda explicado con su fila, columna, valor y código.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando una carga entra a `validando`, el trabajador debe clasificar cada fila de datos como válida, con error u omitida (RF-DAT-055), y guardar `filas_total`, `filas_validas` y `filas_omitidas`, de modo que filas totales = válidas + con error + omitidas.
  2. **CA2 (no deseado).** Si hay al menos un error bloqueante, entonces Abasto debe pasar la carga a `rechazada`, no debe usar ninguna de sus filas y debe emitir `carga.rechazada`.
  3. **CA3 (ubicuo).** Abasto debe registrar cada error en `carga_error` con `fila` (el número de fila que muestra Excel, con la fila de títulos incluida; en CSV, el número de línea), `columna` (el encabezado tal como viene en el archivo), `valor` (tal como se leyó, salvo que la columna esté mapeada a `cliente_ref` o el valor tenga forma de RUT, correo o teléfono: entonces se guarda la máscara ‹RUT›, ‹CORREO› o ‹TELEFONO›, 06 RF-SEG-025.CA5), `codigo` del catálogo de §3.6.1, `es_bloqueante` y `mensaje`. Al purgar el archivo original, `valor` se vacía y la fila se conserva (RF-DAT-130.CA2).
  4. **CA4 (ubicuo).** Abasto debe guardar hasta `carga_errores_max_guardados` (10.000) errores y advertencias por fila por carga y, aun si hay más, debe contar todos por código.
  5. **CA5 (por evento).** Cuando una carga termina sin errores bloqueantes, Abasto debe aplicar los controles de archivo de §3.7 y pasarla a `en_cuarentena` si alguno aplica, o a `aceptada` si no.
  6. **CA6 (ubicuo).** El resultado de la validación debe ser el mismo para el mismo archivo, el mismo mapeo y los mismos maestros (RNF-DAT-001).
  7. **CA7 (no deseado).** Si el procesamiento falla por una causa técnica y se agotan los reintentos de 06, entonces Abasto debe pasar la carga a `rechazada` con el error de archivo `ERROR_PROCESAMIENTO` ("No pudimos revisar tu archivo por un problema nuestro. Ya nos avisaron; súbelo de nuevo en un rato"), y la falla debe quedar en el monitoreo.
- **Fuentes:** [ESP Recorrido 4]; [ESP Arquitectura] (archivo con errores no se usa y se explica fila por fila); 00 §6.3; [PIF §2.9.4] y [A:services/inventario_ciclico_service.py:49-76] ("nada se guarda si hay una sola fila mala" en el prototipo); [A:services/ventas_loader.py:65-93] (el prototipo omitía filas incompletas y reemplazaba toda la tabla).
- **Relacionados:** entidad `carga_error`; RF-DAT-056.

#### RF-DAT-051 · Validación de códigos

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** Excel borra ceros a la izquierda, pasa los números largos a notación científica y guarda solo 15 dígitos. Abasto lee los códigos como texto y rechaza los que llegaron dañados, porque un código dañado parte la historia de un producto en dos.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe tratar como campo de código `codigo_producto`, `codigo`, `codigo_proveedor`, `numero_documento`, `documento_referencia`, `numero_oc`, `reemplazado_por` y `sucursal`, y leerlos siempre como texto.
  2. **CA2 (no deseado).** Si un código calza con la forma de notación científica (dígitos, separador decimal opcional, "E" o "e", signo opcional y dígitos; por ejemplo "7,79E+12"), entonces Abasto debe registrar `CODIGO_NOTACION_CIENTIFICA`.
  3. **CA3 (por evento).** Cuando una celda de código en Excel es un número entero de hasta 15 dígitos significativos, Abasto debe convertirlo a texto sin decimales ("123.0" queda "123") y registrar la advertencia `CODIGO_NUMERICO`; si tiene más de 15 dígitos o decimales, debe registrar el error `CODIGO_NUMERO_IMPRECISO`.
  4. **CA4 (ubicuo).** Abasto debe quitar los espacios del inicio y del final de cada código y registrar la advertencia `CODIGO_CON_ESPACIOS` con la cantidad de filas corregidas.
  5. **CA5 (no deseado).** Si un código tiene más de `codigo_largo_max` (64) caracteres, entonces Abasto debe registrar `CODIGO_DEMASIADO_LARGO`; si contiene un salto de línea o un tabulador, `CODIGO_INVALIDO`.
  6. **CA6 (ubicuo).** Abasto debe registrar la advertencia `CODIGO_SIMILAR` cuando un código nuevo es igual a uno existente si se ignoran mayúsculas, espacios, guiones, puntos y barras.
  7. **CA7 (por evento).** Cuando un código nuevo coincide con uno existente salvo por los ceros a la izquierda, Abasto debe aplicar RF-DAT-063.
- **Fuentes:** [EXP §9.2] (controles 1 y 2); [EXP §12 brecha 11]; [B:motor/lectores_excel.py:150-160] (espacios finales en códigos del prototipo); [PMD §6.5].
- **Relacionados:** RF-DAT-063; clave nueva `codigo_largo_max`.

#### RF-DAT-052 · Lectura de números, fechas y otros formatos

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** reglas fijas para leer números con formato chileno, fechas en sus variantes (incluido el número de serie de Excel), meses, horas y valores sí/no, para que una fecha mal leída no deje meses enteros vacíos en silencio, como le pasó al prototipo.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe leer los números de texto según `formato_numero` del mapeo, ignorando "$" y espacios, y las celdas numéricas de Excel tal como vienen; un valor que no calza debe registrar `NUMERO_INVALIDO`.
  2. **CA2 (ubicuo).** Abasto debe leer una fecha desde una celda de fecha de Excel; desde un número entre 20.000 y 80.000 como número de serie de Excel (origen 30-12-1899); o desde texto según `formato_fecha` con separadores "-", "/" o "."; con año de 2 dígitos como 20aa; y de una fecha con hora, solo la fecha. Un valor que no calza debe registrar `FECHA_INVALIDA`.
  3. **CA3 (ubicuo).** Abasto debe leer `periodo` en las formas aaaa-mm, aaaamm (también el número 202607 o 202607.0 de Excel), mm-aaaa y mm/aaaa, y debe registrar `PERIODO_NO_CERRADO` si el mes es el actual o uno posterior.
  4. **CA4 (ubicuo).** Abasto debe leer como sí: "sí", "si", "s", "x", "1", "verdadero", "true"; como no: "no", "n", "0", "falso", "false"; una celda vacía como "no informado"; y cualquier otro valor debe registrar `VALOR_NO_RECONOCIDO`.
  5. **CA5 (ubicuo).** Abasto debe leer las horas como HH:MM o H:MM entre 00:00 y 23:59 y registrar `HORA_INVALIDA` si no calzan.
  6. **CA6 (no deseado).** Si una fecha es posterior a hoy, entonces Abasto debe registrar `FECHA_FUTURA`; si en ventas cae fuera del período declarado, `FECHA_FUERA_DE_PERIODO`.
  7. **CA7 (por evento).** Cuando una fila de ventas, stock o comprometido tiene una fecha anterior al primer día del mes que está `retencion_hechos_meses` (36) meses antes del mes actual, Abasto debe omitirla y contarla en `FECHA_ANTERIOR_A_RETENCION`.
- **Fuentes:** [EXP §9.2]; [B:motor/lectores_excel.py:167-188] (fechas dd/mm/aaaa, ISO y número de serie entre 20.000 y 80.000; un archivo con serial quedaba "con Fecha nula en silencio"); [A:services/excel_loader.py:191-195, 220-230] (período 202607.0 y valores sí/no del prototipo).
- **Relacionados:** RF-DAT-044.CA3, RF-DAT-044.CA4, RF-DAT-130.

#### RF-DAT-053 · Duplicados por tipo de archivo

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una exportación que se repite a sí misma (por ejemplo, dos páginas iguales) duplica la venta sin que nadie lo note. Abasto busca duplicados con la clave de cada tipo; cuando la clave no alcanza para distinguir un duplicado de dos líneas legítimas, suma y avisa.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe aplicar esta tabla. "Sucursal" es el texto original del archivo, así que filas de dos bodegas internas que van a la misma sucursal no son duplicados (RF-DAT-019.CA4).

     | Tipo | Clave | Si la clave se repite |
     |---|---|---|
     | ventas con `numero_documento` y `linea` | sucursal + tipo de documento + número + línea | Error `DUPLICADO` |
     | ventas con `numero_documento` sin `linea` | sucursal + tipo de documento + número + producto | Se suman; advertencia `LINEAS_SUMADAS` |
     | ventas sin `numero_documento` | sucursal + fecha (o mes) + producto + tipo de documento | Se suman, sin advertencia |
     | stock | sucursal + fecha + producto + bodega interna (si viene) | Error `DUPLICADO` |
     | comprometido con `numero_documento` y `linea` | sucursal + número + línea | Error `DUPLICADO` |
     | comprometido en otro caso | sucursal + fecha + producto | Se suman, sin advertencia |
     | productos | código | Error `DUPLICADO` |
     | proveedores | código; si falta, RUT; si falta, nombre normalizado | Error `DUPLICADO` |
     | producto_proveedor | producto + proveedor + fecha desde | Error `DUPLICADO` |
     | ordenes_compra con `linea` | proveedor + N° OC + línea | Error `DUPLICADO` |
     | ordenes_compra sin `linea` | proveedor + N° OC + producto | Se suman; advertencia `LINEAS_SUMADAS` |
     | recepciones | proveedor + N° OC + producto + fecha + N° documento | Error `DUPLICADO` |

  2. **CA2 (ubicuo).** El mensaje de `DUPLICADO` debe nombrar las dos filas ("Las filas 15 y 892 tienen el mismo documento, tipo y línea").
  3. **CA3 (ubicuo).** Abasto debe explicar en las instrucciones de la plantilla de ventas que, sin N° de documento, no puede detectar filas repetidas.
- **Fuentes:** [EXP §9.2] (control 5: duplicados documento, línea, código); [EXP §2.1] (las ubicaciones internas de la sucursal se suman).
- **Relacionados:** RF-DAT-071.

#### RF-DAT-054 · Valores negativos y fuera de rango

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el stock negativo y la venta negativa existen y se guardan tal como vienen, con aviso; el motor decide cómo usarlos. Una cantidad pedida negativa o un factor en cero, en cambio, son errores.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe aceptar stock negativo, guardarlo tal como viene y registrar la advertencia `STOCK_NEGATIVO` con la cantidad de productos; el motor lo usa como 0 [03, posición de inventario].
  2. **CA2 (ubicuo).** Abasto debe aceptar cantidades de venta negativas y guardarlas con su signo; en tipos de documento con efecto `venta` debe registrar la advertencia `VENTA_NEGATIVA` con la cantidad de filas, sin convertirlas a positivo.
  3. **CA3 (no deseado).** Si `comprometido`, `stock_consignacion`, `moq`, `cantidad_recibida`, `cantidad_pendiente`, `monto_minimo_clp` o `costo_flete_clp` es < 0, entonces Abasto debe registrar `VALOR_NEGATIVO`.
  4. **CA4 (no deseado).** Si `factor`, `multiplo`, `cantidad_pedida`, `factor_reemplazo` o la cantidad de una recepción es ≤ 0, entonces Abasto debe registrar `VALOR_CERO_NO_PERMITIDO`.
  5. **CA5 (ubicuo).** En OC, Abasto debe registrar la advertencia `SOBRE_RECEPCION` cuando lo recibido supera lo pedido; `RECEPCION_NO_POSTERIOR_A_OC` cuando la fecha de recepción es igual o anterior a la fecha de la OC (03 la excluye al medir el plazo); y `FECHA_ESPERADA_INVALIDA` cuando la fecha esperada es igual o anterior a la de la OC, en cuyo caso la ignora.
  6. **CA6 (ubicuo).** Abasto debe registrar la advertencia `COMPROMETIDO_MAYOR_QUE_STOCK` cuando el comprometido de un producto × sucursal × fecha supera su stock físico de la misma foto.
- **Fuentes:** [EXP §9.3]; [EXP §9.8] (error del prototipo: los documentos con cantidad negativa se volvían venta); [EXP §4.8 regla 2]; [EXP §9.9]; [PMC §2.2 punto 4].
- **Relacionados:** RF-DAT-120 (días seguidos en negativo).

#### RF-DAT-055 · Advertencias y filas omitidas, nunca en silencio

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** lo que no bloquea se informa. Una fila solo se puede dejar fuera por una de las causas listadas, y se cuenta y se muestra. Así no se repite lo del prototipo, que botaba filas incompletas y reemplazaba la tabla completa.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe omitir una fila solo por una de estas causas, cada una con su código: `FILA_VACIA` (todas las celdas vacías), `FILA_TOTAL` (código vacío y alguna celda con la palabra "total"), `SUCURSAL_IGNORADA`, `FECHA_ANTERIOR_A_RETENCION`, `OC_ANULADA_EN_ORIGEN`, `RECEPCION_YA_REGISTRADA` y `PRODUCTO_SOBRE_LIMITE`.
  2. **CA2 (no deseado).** Si una fila tiene algunos campos obligatorios con valor y otros vacíos, entonces Abasto debe registrar `CAMPO_OBLIGATORIO_VACIO`, nunca omitirla.
  3. **CA3 (ubicuo).** Abasto debe mostrar las advertencias y las filas omitidas junto a la carga aceptada, agrupadas por código con su cantidad y los números de fila.
  4. **CA4 (ubicuo).** Las advertencias no deben impedir que una carga quede `aceptada`.
- **Fuentes:** [ESP Arquitectura]; [A:services/ventas_loader.py:65-93]; [A:services/stock_loader.py:62-78]; [B:motor/lectores_excel.py:134-138] (filas de relleno o subtotal en el prototipo); 00 §4.10.
- **Relacionados:** §3.6.1.

#### RF-DAT-056 · Informe de errores para el usuario

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** la persona tiene que poder arreglar su archivo sin llamar a nadie: qué falló, dónde y cómo se corrige.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El detalle de una carga rechazada debe mostrar los errores agrupados por código, con la cantidad de filas, una explicación en palabras simples, cómo corregirlo y los primeros `carga_errores_ejemplos_por_codigo` (20) ejemplos con fila, columna y valor.
  2. **CA2 (ubicuo).** Abasto debe ofrecer la descarga en .xlsx de todos los errores y advertencias guardados, con las columnas Fila, Columna, Valor, Código y Mensaje.
  3. **CA3 (por estado).** Mientras una carga tenga más errores que los guardados, el detalle y la descarga deben decir "Mostramos {guardados} de {total} errores. Corrige estos y vuelve a subir el archivo".
  4. **CA4 (ubicuo).** Ningún mensaje debe mostrar trazas técnicas, rutas de la API ni códigos HTTP.
  5. **CA5 (opcional).** Donde la IA de la empresa esté disponible, Abastin debe poder explicar los errores de una carga leyendo su lista guardada [05, herramientas de lectura].
- **Fuentes:** [ESP Recorrido 4] (validación con errores por fila); [PIF §3 punto 11] y [A:routers/actualizacion.py:346-347] (en el prototipo, el mensaje se mostraba tal cual y por eso debía venir "en lenguaje de usuario y no un traceback").
- **Relacionados:** §3.6.1; RF-DAT-047.

#### 3.6.1 Catálogo de códigos de carga

Clase: **S** = rechazo en la subida (no se crea `carga_archivo` ni se guarda el archivo; la API responde el código y Abasto muestra el mensaje), **E** = error bloqueante (fila), **EA** = error de archivo (fila vacía en `carga_error`), **A** = advertencia, **O** = fila omitida, **C** = motivo de cuarentena. Los mensajes van en es-CL y las llaves {…} se reemplazan con datos de la carga.

| Código | Clase | Cuándo | Mensaje al usuario |
|---|---|---|---|
| `TIPO_ARCHIVO_NO_PERMITIDO` | S (extensión) o EA (contenido) | RF-DAT-032.CA1; 06 RF-SEG-015.CA4 | "Formato no aceptado: usa Excel (.xlsx o .xls), CSV o texto delimitado (.txt)." |
| `ARCHIVO_DEMASIADO_GRANDE` | S | RF-DAT-032.CA1; RF-SEG-015.CA3 | "El archivo pesa {n} MB y el máximo es {max} MB: divídelo por mes o por año." |
| `ARCHIVO_CON_MACROS` | EA | RF-DAT-032.CA1; 06 RF-SEG-015.CA4 | "Tu archivo trae macros. Guárdalo como .xlsx y súbelo de nuevo." |
| `ARCHIVO_CON_VINCULOS` | EA | RF-DAT-032.CA1; 06 RF-SEG-015.CA4 | "Tu archivo trae vínculos a otros archivos o conexiones a datos externos. Pega sus datos como valores en un libro nuevo, guárdalo como .xlsx y súbelo de nuevo." |
| `ARCHIVO_SOSPECHOSO` | EA | RF-DAT-032.CA7; RF-SEG-015.CA6 | "No pude revisar tu archivo con seguridad porque es demasiado grande por dentro ({detalle}). Divídelo por mes o por año, deja solo la hoja con los datos y súbelo de nuevo." |
| `ARCHIVO_ILEGIBLE` | EA | RF-DAT-032.CA5 | "No pude abrir el archivo. Ábrelo en Excel, guárdalo como .xlsx sin clave y súbelo de nuevo." |
| `MEMBRESIA_INACTIVA` | EA | 06 RF-SEG-005.CA1: la membresía de quien subió el archivo ya no está activa (o perdió la sucursal) cuando corre `cargas.procesar` | "Tu acceso a esta empresa cambió antes de que procesáramos el archivo. Pide a un Administrador que revise tu acceso y súbelo de nuevo." |
| `ARCHIVO_SIN_FILAS` | EA | RF-DAT-032.CA6 | "El archivo no trae filas de datos." |
| `ERROR_PROCESAMIENTO` | EA | RF-DAT-050.CA7 | "No pudimos revisar tu archivo por un problema nuestro. Ya nos avisaron; súbelo de nuevo en un rato." |
| `CAMPO_OBLIGATORIO_VACIO` | E | RF-DAT-055.CA2 | "Fila {fila}: falta {campo}. Complétalo o borra la fila." |
| `CODIGO_NOTACION_CIENTIFICA` | E | RF-DAT-051.CA2 | "Fila {fila}: el código '{valor}' quedó en notación científica y perdió dígitos. En Excel, formatea la columna como Texto y vuelve a exportar." |
| `CODIGO_NUMERO_IMPRECISO` | E | RF-DAT-051.CA3 | "Fila {fila}: el código {valor} tiene más de 15 dígitos y Excel lo guardó como número, así que perdió dígitos. Formatea la columna como Texto." |
| `CODIGO_DEMASIADO_LARGO` | E | RF-DAT-051.CA5 | "Fila {fila}: el código tiene {n} caracteres y el máximo es {max}. ¿Asignaste la columna correcta?" |
| `CODIGO_INVALIDO` | E | RF-DAT-051.CA5 | "Fila {fila}: el código trae un salto de línea o un tabulador." |
| `NUMERO_INVALIDO` | E | RF-DAT-052.CA1 | "Fila {fila}, columna {columna}: '{valor}' no es un número." |
| `FECHA_INVALIDA` | E | RF-DAT-052.CA2, CA3 | "Fila {fila}: '{valor}' no es una fecha válida en formato {formato}." |
| `FECHA_FUTURA` | E | RF-DAT-002.CA4, RF-DAT-052.CA6 | "Fila {fila}: la fecha {valor} es posterior a hoy." |
| `FECHA_FUERA_DE_PERIODO` | E | RF-DAT-052.CA6 | "Fila {fila}: la fecha {valor} está fuera del período que indicaste ({desde} al {hasta})." |
| `PERIODO_NO_CERRADO` | E | RF-DAT-052.CA3 | "Fila {fila}: el mes {valor} todavía no termina. Por mes solo se aceptan meses cerrados." |
| `PERIODO_CON_DATOS_DIARIOS` | E | RF-DAT-082.CA2 | "Fila {fila}: {sucursal} ya tiene ventas por día o por documento desde {mes}. La historia por mes solo va antes de ese mes." |
| `VALOR_NO_RECONOCIDO` | E | RF-DAT-052.CA4, RF-DAT-017.CA5 | "Fila {fila}, columna {columna}: no entiendo '{valor}'. Valores aceptados: {lista}." |
| `HORA_INVALIDA` | E | RF-DAT-052.CA5 | "Fila {fila}: '{valor}' no es una hora válida (usa HH:MM)." |
| `VALOR_NEGATIVO` | E | RF-DAT-054.CA3, RF-DAT-013.CA4 | "Fila {fila}: {campo} no puede ser negativo." |
| `VALOR_CERO_NO_PERMITIDO` | E | RF-DAT-054.CA4, RF-DAT-014.CA4 | "Fila {fila}: {campo} tiene que ser mayor que 0." |
| `VALOR_NO_ENTERO` | E | RF-DAT-014.CA4 | "Fila {fila}: {campo} tiene que ser un número entero porque el producto no se vende fraccionado." |
| `VALOR_FUERA_DE_RANGO` | E | RF-DAT-013.CA4 | "Fila {fila}: {campo} = {valor} está fuera de lo permitido ({regla})." |
| `RUT_INVALIDO` | E | RF-DAT-013.CA4, RF-DAT-102.CA2 | "Fila {fila}: el RUT {valor} no tiene un dígito verificador válido." |
| `CORREO_INVALIDO` | E | RF-DAT-013.CA4 | "Fila {fila}: '{valor}' no es un correo válido." |
| `DUPLICADO` | E | RF-DAT-053 | "Las filas {fila} y {fila_previa} tienen el mismo {clave}." |
| `SUCURSAL_NO_PERMITIDA` | E | RF-DAT-019.CA6 | "Fila {fila}: la sucursal {valor} no está entre tus sucursales." |
| `PROVEEDOR_AMBIGUO` | E | RF-DAT-013.CA2 | "Fila {fila}: hay varios proveedores llamados '{valor}'. Usa su código o RUT." |
| `FACTOR_FALTANTE` | E | RF-DAT-001.CA3 | "Fila {fila}: la cantidad viene en unidades de compra, pero {producto} no tiene factor con {proveedor}." |
| `EQUIVALENCIA_CICLO` | E | RF-DAT-012.CA3 | "Fila {fila}: {antiguo} → {nuevo} forma un círculo de reemplazos." |
| `EQUIVALENCIA_DOBLE` | E | RF-DAT-012.CA4 | "Fila {fila}: {antiguo} ya está reemplazado por {sucesor_actual}." |
| `EQUIVALENCIA_MISMO_PRODUCTO` | E | RF-DAT-012.CA5 | "Fila {fila}: un producto no puede reemplazarse a sí mismo." |
| `SUCESOR_DESCONOCIDO` | E | RF-DAT-012.CA5 | "Fila {fila}: no existe el producto {valor} que indicas como reemplazo." |
| `OC_NO_ENCONTRADA` | E | RF-DAT-074.CA4 | "Fila {fila}: no encuentro la OC {numero} de {proveedor}. Carga primero la OC o registra la recepción en Abasto." |
| `PRODUCTO_NO_EN_OC` | E | RF-DAT-074.CA4 | "Fila {fila}: la OC {numero} no tiene el producto {producto}." |
| `OC_NO_RECIBIBLE` | E | RF-DAT-074.CA4 | "Fila {fila}: la OC {numero} está {estado} y no puede recibir mercadería." |
| `CODIGO_NUMERICO` | A | RF-DAT-051.CA3 | "{n} códigos venían como número. Revisa que no hayan perdido ceros a la izquierda." |
| `CODIGO_CON_ESPACIOS` | A | RF-DAT-051.CA4 | "Quité espacios sobrantes en {n} códigos." |
| `CODIGO_SIMILAR` | A | RF-DAT-051.CA6 | "{n} códigos nuevos se parecen a códigos que ya tienes (por ejemplo, {nuevo} y {existente})." |
| `COLUMNA_IGNORADA` | A | RF-DAT-030.CA3 | "No usé estas columnas: {lista}." |
| `FILAS_OCULTAS` | A | RF-DAT-032.CA4 | "El archivo tenía {n} filas ocultas y las leí igual." |
| `PRODUCTO_CREADO` | A | RF-DAT-010.CA2 | "Creé {n} productos nuevos. Complétalos en Productos." |
| `PRODUCTO_REACTIVADO` | A | RF-DAT-010.CA3 | "{n} productos que habías eliminado volvieron a aparecer y los reactivé." |
| `MARCAS_SIN_PERMISO` | A | RF-DAT-011.CA8 | "No apliqué {n} cambios de crítico, estado, temporada, kit o reemplazo ({lista}) porque solo un Administrador puede hacerlos. Pídeselos o propónselos desde la ficha del producto." |
| `PROVEEDOR_CREADO` | A | RF-DAT-013.CA3 | "Creé {n} proveedores nuevos: {lista}." |
| `COSTO_NO_VALIDO` | A | RF-DAT-016.CA2 | "Ignoré {n} costos en cero o negativos." |
| `DECIMAL_EN_UNIDAD` | A | RF-DAT-001.CA4 | "{n} productos que se venden por unidad traen decimales. ¿La unidad es correcta?" |
| `STOCK_NEGATIVO` | A | RF-DAT-054.CA1 | "{n} productos tienen stock negativo." |
| `VENTA_NEGATIVA` | A | RF-DAT-054.CA2 | "{n} líneas de venta tienen cantidad negativa y restan." |
| `LINEAS_SUMADAS` | A | RF-DAT-053 | "Sumé {n} líneas repetidas del mismo documento y producto." |
| `MOQ_NO_MULTIPLO` | A | RF-DAT-014.CA5 | "{producto}: el mínimo {moq} no es múltiplo de {multiplo}." |
| `MULTIPLO_NO_CALZA_FACTOR` | A | RF-DAT-014.CA5 | "{producto}: el múltiplo {multiplo} no calza con cajas de {factor}." |
| `SOBRE_RECEPCION` | A | RF-DAT-054.CA5, RF-DAT-074.CA5 | "{n} líneas recibieron más de lo pedido." |
| `RECEPCION_NO_POSTERIOR_A_OC` | A | RF-DAT-054.CA5 | "{n} recepciones tienen fecha igual o anterior a su OC; no las uso para medir el plazo." |
| `FECHA_ESPERADA_INVALIDA` | A | RF-DAT-054.CA5 | "Ignoré {n} fechas esperadas anteriores a su OC." |
| `COMPROMETIDO_MAYOR_QUE_STOCK` | A | RF-DAT-054.CA6 | "{n} productos tienen más comprometido que stock." |
| `COMPROMETIDO_FALTANTE` | A | RF-DAT-110.CA3 | "Esta foto de stock no trae la columna de comprometido que sueles cargar." |
| `ARCHIVO_YA_CARGADO` | A | RF-DAT-061.CA3 | "Este archivo es igual al que subiste el {fecha} a las {hora}; no cambia tus datos." |
| `HUECO_EN_VENTAS` | A | RF-DAT-090.CA5 | "Faltan las ventas de {sucursal} del {desde} al {hasta}." |
| `MES_MENSUAL_REEMPLAZADO` | A | RF-DAT-082.CA4 | "Las ventas por mes de {sucursal} en {mes} se reemplazaron por las ventas por día, que no cubren el mes completo." |
| `REFERENCIA_NO_ENCONTRADA` | A | RF-DAT-101.CA4 | "{n} notas de crédito citan documentos que no están cargados; las cuento en su propia fecha." |
| `REFERENCIA_AMBIGUA` | A | RF-DAT-101.CA4 | "{n} notas de crédito citan un número que tienen varios documentos; las cuento en su propia fecha." |
| `SIN_CLIENTE_PARA_RELACIONADAS` | A | RF-DAT-102.CA4 | "Tienes empresas relacionadas, pero este archivo no trae el cliente: no puedo excluir sus ventas." |
| `OC_YA_EN_ABASTO` | A | RF-DAT-073.CA6 | "La OC {numero} ya existe en Abasto como {numero_abasto}; no la cargué de nuevo." |
| `RECIBIDO_DISMINUYE` | A | RF-DAT-073.CA5 | "En {n} líneas lo recibido bajó respecto de la carga anterior; no borré recepciones." |
| `CANTIDAD_PEDIDA_CAMBIO` | A | RF-DAT-073.CA5 | "Cambió la cantidad pedida en {n} líneas de OC externas." |
| `OC_EXTERNA_AUSENTE` | A | RF-DAT-075.CA1 | "{n} OC abiertas que cargaste antes no vienen en este archivo: {lista}." |
| `OC_EXTERNA_CERRADA_EN_ORIGEN` | A | RF-DAT-075.CA2 | "{n} OC aparecen cerradas o anuladas en tu sistema, pero aún tienen saldo en Abasto." |
| `FILA_VACIA` | O | RF-DAT-055.CA1 | "Omití {n} filas vacías." |
| `FILA_TOTAL` | O | RF-DAT-055.CA1 | "Omití {n} filas de totales." |
| `SUCURSAL_IGNORADA` | O | RF-DAT-019.CA5 | "Omití {n} filas de {valores}, que marcaste como 'ignorar'." |
| `FECHA_ANTERIOR_A_RETENCION` | O | RF-DAT-052.CA7 | "Omití {n} filas anteriores al {fecha}: guardamos {meses} meses." |
| `OC_ANULADA_EN_ORIGEN` | O | RF-DAT-073.CA7 | "Omití {n} OC nuevas que vienen anuladas." |
| `RECEPCION_YA_REGISTRADA` | O | RF-DAT-074.CA3 | "Omití {n} recepciones que ya estaban registradas." |
| `PRODUCTO_SOBRE_LIMITE` | O | RF-DAT-065.CA3 | "Omití {n} filas de productos nuevos que no caben en tu plan." |
| `ARCHIVO_PARCIAL` | C | RF-DAT-060 | "El archivo de {tipo} de {sucursal} trae {n} filas; las últimas cargas traían unas {referencia}. Puede estar cortado o filtrado." |
| `ARCHIVO_REPETIDO` | C | RF-DAT-061.CA1 | "Este archivo es idéntico al del {fecha}, pero lo subiste como {fecha_nueva}. ¿Es el archivo de un día anterior?" |
| `STOCK_SIN_CAMBIOS` | C | RF-DAT-061.CA2 | "El stock de {sucursal} es idéntico al del {fecha_anterior}, aunque entre medio vendiste {u} unidades." |
| `SUCURSAL_FALTANTE` | C | RF-DAT-062 | "No vienen datos de {sucursales}, que sí venían en la carga del {fecha}." |
| `CODIGO_SIN_CEROS` | C | RF-DAT-063 | "{n} códigos nuevos son iguales a códigos que ya tienes salvo los ceros a la izquierda (por ejemplo, {nuevo} y {existente}). Excel suele borrar esos ceros." |
| `VALORES_SIN_MAPEO` | C | RF-DAT-045.CA4 | "Hay valores que todavía no sé interpretar: {lista}. Dime qué es cada uno." |
| `OC_POSIBLE_DUPLICADA` | C | RF-DAT-064 | "La OC {numero} de {proveedor} se parece a la {numero_abasto} que enviaste desde Abasto el {fecha}. Contarla dos veces te haría creer que viene el doble." |
| `LIMITE_PRODUCTOS` | C | RF-DAT-065 | "Esta carga crearía {n} productos nuevos. Tienes {actual} y tu plan permite {limite}." |
| `REMITENTE_NUEVO` [E2] | C | RF-DAT-200.CA5 | "Es el primer archivo que llega desde {correo}, que se agregó a la lista el {fecha}. Revisa que sean tus datos antes de usarlos; solo un Administrador puede liberarlo." |

### 3.7 Controles de archivo y cuarentena

Los controles corren solo sobre cargas sin errores bloqueantes. Abasto evalúa todos los que aplican y guarda todos los motivos en `carga_archivo.motivo_cuarentena` (lista de códigos), sin parar en el primero.

#### RF-DAT-060 · Archivo parcial o encogido

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una exportación cortada a la mitad o filtrada por error parece normal fila por fila, pero haría creer que no hay stock de miles de productos. Abasto compara el tamaño del archivo con las cargas anteriores de la misma sucursal.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** En stock y comprometido, Abasto debe calcular para cada sucursal n = filas de esa sucursal en el archivo (después de sumar las bodegas internas) y ref = mediana de n en las últimas `cuarentena_ventana_cargas` (7) cargas aceptadas o reemplazadas del mismo tipo que incluyeron esa sucursal.
  2. **CA2 (ubicuo).** En ventas por día o por documento, Abasto debe calcular para cada sucursal n = filas de esa sucursal / días hábiles de la sucursal dentro del período (al menos 1), y ref = mediana del mismo valor en las últimas `cuarentena_ventana_cargas` (7) cargas de ventas aceptadas o reemplazadas que incluyeron esa sucursal.
  3. **CA3 (por evento).** Cuando para alguna sucursal n < `cuarentena_filas_fraccion` (0,8) × ref, Abasto debe dejar la carga en cuarentena con el motivo `ARCHIVO_PARCIAL`, nombrando la sucursal, n y ref.
  4. **CA4 (ubicuo).** Ejemplo que debe cumplir una prueba: con n anteriores 4.800, 4.810, 4.790, 4.805, 4.820, 4.800 y 4.795 (ref = 4.800, umbral 3.840), una foto de 3.700 filas queda en cuarentena y una de 3.900 no.
  5. **CA5 (por estado).** Mientras una sucursal no tenga cargas anteriores del tipo, Abasto no debe aplicarle este control.
  6. **CA6 (ubicuo).** Abasto no debe aplicar este control a productos, proveedores, producto × proveedor, OC ni recepciones.
- **Fuentes:** [EXP §9.2] (archivo parcial si filas < 0,8 × mediana de las últimas 7 cargas); [EXP §12 brecha 11]; [A:services/excel_loader.py:418-432] y [A:config.py:59-62] (el prototipo abortaba bajo el 70% de las filas vigentes); [A:routers/canal_digital.py:208-250] (el prototipo frenaba un envío con menos de la mitad de las líneas).
- **Relacionados:** claves `cuarentena_filas_fraccion`, `cuarentena_ventana_cargas`.

#### RF-DAT-061 · Archivo repetido y stock sin cambios

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** subir el archivo de ayer como si fuera el de hoy deja el stock congelado y esconde los quiebres. Abasto lo detecta por la huella del archivo y por un stock idéntico pese a haber ventas. Volver a subir el mismo archivo para la misma fecha, en cambio, no daña nada y solo se avisa.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando una carga de stock o comprometido tiene el mismo hash y la misma hoja que una carga aceptada o reemplazada de la empresa del mismo tipo, pero otra fecha de datos, Abasto debe dejarla en cuarentena con el motivo `ARCHIVO_REPETIDO`.
  2. **CA2 (por evento).** Cuando la foto de stock de una sucursal tiene, producto por producto, el mismo stock que la foto vigente anterior de esa sucursal (de otra fecha) y la suma de ventas vigentes con efecto `venta` de esa sucursal entre ambas fechas (excluida la anterior, incluida la nueva) es > 0, Abasto debe dejarla en cuarentena con el motivo `STOCK_SIN_CAMBIOS`.
  3. **CA3 (por evento).** Cuando una carga de cualquier otro tipo, o de stock o comprometido con la misma fecha de datos, tiene el mismo hash y hoja que una carga aceptada del mismo tipo, Abasto debe aceptarla con la advertencia `ARCHIVO_YA_CARGADO`, sin cuarentena.
  4. **CA4 (por estado).** Mientras no haya ventas vigentes que cubran el intervalo entre las dos fotos, Abasto no debe aplicar CA2.
- **Fuentes:** [EXP §9.2] (archivo repetido si el hash es igual al de ayer, o si todo el stock es idéntico pese a haber ventas); [PMD §3.6] (hash SHA-256 del contenido).
- **Relacionados:** RF-DAT-070, RF-DAT-071.

#### RF-DAT-062 · Sucursal faltante

- **Etapa:** 1 · **Plan:** Pago
- **Descripción:** en una exportación de varias sucursales, que falte una suele ser un filtro olvidado. Abasto lo compara con la carga anterior que vino de la misma exportación.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando una carga de ventas o stock usa un mapeo cuya carga aceptada anterior incluyó dos o más sucursales, y una de esas sucursales no viene en las filas ni en las sucursales declaradas de la carga nueva, Abasto debe dejarla en cuarentena con el motivo `SUCURSAL_FALTANTE`, nombrando cada sucursal y la fecha de la carga anterior.
  2. **CA2 (ubicuo).** En ventas, Abasto debe permitir declarar al subir una sucursal sin filas (un período sin ventas), y esa sucursal no cuenta como faltante.
  3. **CA3 (ubicuo).** En stock, Abasto debe considerar incluidas solo las sucursales con filas, porque una foto sin filas dejaría todo su stock en 0.
- **Fuentes:** [EXP §9.2] (control 4: sucursales faltantes).
- **Relacionados:** RF-DAT-040.CA3.

#### RF-DAT-063 · Códigos que perdieron sus ceros

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** si Excel convierte "00123" en "123", el producto parece nuevo, parte sin historia y el antiguo parece sin venta. Abasto lo detecta antes de crear el producto y pregunta.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando una carga crearía un producto con código c y existe un producto con código e ≠ c tal que c y e son iguales después de quitarles los ceros a la izquierda, Abasto debe dejar la carga en cuarentena con el motivo `CODIGO_SIN_CEROS` y la lista de pares (c, e).
  2. **CA2 (por evento).** Cuando se libera, Abasto debe pedir por cada par "Es el mismo producto: usar {e}" o "Son productos distintos: crear {c}", y aplicar la elección solo a esa carga.
  3. **CA3 (ubicuo).** El detalle de la cuarentena debe decir "Para que no vuelva a pasar, formatea la columna de código como Texto en tu exportación".
- **Fuentes:** [EXP §9.2] (control 2: avisar si un código nuevo coincide con uno existente sin sus ceros); [EXP §9.6].
- **Relacionados:** RF-DAT-051.

#### RF-DAT-064 · OC externa posiblemente duplicada

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** si la pyme envía la OC desde Abasto y además la registra en su sistema, al cargar sus OC abiertas el tránsito se contaría dos veces y el motor creería que viene el doble. Abasto detecta el parecido y pregunta.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando una carga de OC trae una OC (proveedor + N° OC) que no existe en Abasto, y existe una OC de Abasto en estado `enviada` o `recepcion_parcial` con el mismo proveedor y la misma sucursal de destino, cuya fecha de envío está a no más de `oc_duplicada_ventana_dias_habiles` (3) días hábiles de la fecha de la OC externa, y que contiene todos los productos de la OC externa, Abasto debe dejar la carga en cuarentena con el motivo `OC_POSIBLE_DUPLICADA`.
  2. **CA2 (por evento).** Cuando se libera, Abasto debe pedir por cada OC "Es la misma: vincular" (registra el número externo en `orden_compra.numero_externo` de la OC de Abasto y no carga la externa) o "Es otra OC" (la carga como externa).
  3. **CA3 (ubicuo).** La pantalla de envío de una OC de Abasto (04) debe ofrecer el campo opcional "N° de esta OC en tu sistema" para que la vinculación sea automática (RF-DAT-073.CA6).
- **Fuentes:** [EXP §7.3 punto 3] (plantilla de OC abiertas hechas fuera de Abasto); [EXP §1 punto 1] (tránsito solo por el saldo de OC enviadas).
- **Relacionados:** campo nuevo `orden_compra.numero_externo` (pedido a 04); clave nueva `oc_duplicada_ventana_dias_habiles`.

#### RF-DAT-065 · Límite de productos del plan al cargar

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** si una carga trae más productos nuevos de los que permite el plan, la rutina diaria no se detiene sin aviso: la carga espera y la persona elige qué hacer.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando los productos que contaría la empresa después de la carga (según la regla de conteo de 01, incluidos los reactivados) superarían `limite_productos` de la empresa (C6), Abasto debe dejar la carga en cuarentena con el motivo `LIMITE_PRODUCTOS`.
  2. **CA2 (ubicuo).** El detalle debe mostrar los productos actuales, el límite, los nuevos que trae la carga, y tres acciones: "Eliminar productos que ya no usas" (va a la lista filtrada por sin movimiento y descontinuados), "Pedir el plan Pago" (solo para el Administrador, va a la solicitud de 01) y "Cargar sin los productos nuevos".
  3. **CA3 (por evento).** Cuando se libera con "Cargar sin los productos nuevos", Abasto no debe crear ningún producto nuevo, debe omitir sus filas con `PRODUCTO_SOBRE_LIMITE` y listarlas en el detalle.
  4. **CA4 (ubicuo).** Abasto debe crear todos los productos nuevos de una carga o ninguno; no debe crear una parte hasta llenar el cupo.
  5. **CA5 (ubicuo).** Ejemplo que debe cumplir una prueba: en plan Gratis con 4.990 productos y una carga con 30 códigos nuevos, la carga queda en cuarentena; liberada sin productos nuevos, la empresa sigue con 4.990 y las filas de esos 30 códigos quedan omitidas.
- **Fuentes:** [ESP Planes] (hasta 5.000 productos en Gratis; límites como configuración); 00 §7.2; 00 §10.1 (02 define la conducta al exceder `limite_productos`).
- **Relacionados:** contrato C6; 01 (regla de conteo y solicitud de plan de pago).

#### RF-DAT-066 · Liberación y descarte de cargas en cuarentena

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una carga en cuarentena no se usa hasta que una persona decide. La pantalla explica qué es raro, qué pasa si se libera y pide las decisiones que faltan.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El detalle de una carga en cuarentena debe mostrar cada motivo con su mensaje (§3.6.1) y el efecto de liberarla en palabras ("Si la liberas, el stock de Sucursal Centro del 30-10-2026 queda con 1.020 productos y el resto en 0").
  2. **CA2 (por evento).** Cuando un Administrador o Comprador libera, Abasto debe exigir un motivo ("El archivo está bien: así fueron los datos", "Ya resolví lo que faltaba" u "Otro", con texto obligatorio en "Otro") y las decisiones de cada motivo: asignaciones en `VALORES_SIN_MAPEO`, la elección por par en `CODIGO_SIN_CEROS`, la elección por OC en `OC_POSIBLE_DUPLICADA` y "Cargar sin los productos nuevos" en `LIMITE_PRODUCTOS`. Una carga con el motivo `REMITENTE_NUEVO` [E2] solo la puede liberar un Administrador (RF-DAT-200.CA5).
  3. **CA3 (por evento).** Cuando se completa la liberación, Abasto debe aplicar las decisiones, pasar la carga a `aceptada`, guardar `liberada_por`, `liberada_en` y `motivo_liberacion`, registrar la acción en `auditoria` y emitir `carga.aceptada`.
  4. **CA4 (por evento).** Cuando quien subió, un Administrador o un Comprador descarta la carga, Abasto debe pasarla a `descartada`, no usar ninguna fila y registrarlo en `auditoria`.
  5. **CA5 (por estado).** Mientras una carga esté en cuarentena, el motor no debe usar sus datos (C1) y Abasto debe mostrar el aviso de RF-DAT-091.CA4.
  6. **CA6 (por estado).** Mientras todas las sucursales y días de una carga en cuarentena estén cubiertos por cargas aceptadas más nuevas, el detalle debe decir "Ya la superó la carga del {fecha}: liberarla no cambia tus datos".
  7. **CA7 (ubicuo).** Una carga en cuarentena no debe vencer sola, y el super-admin no debe poder liberarla ni descartarla.
- **Fuentes:** 00 §6.3 (`en_cuarentena → aceptada` con motivo; `→ descartada`); 00 §9; [EXP §9.2] ("no se recalcula con ella, y Abastin explica qué falló"); [EXP §2.10 Paso 0].
- **Relacionados:** campos nuevos `carga_archivo.liberada_por`, `liberada_en`, `motivo_liberacion`; evento `carga.en_cuarentena`.

### 3.8 Aplicación y vigencia de las cargas

#### RF-DAT-070 · Vigencia de las ventas por sucursal y día

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** la pyme puede subir el mismo período varias veces (por ejemplo, el mes en curso cada mañana). Para cada sucursal y día manda la carga aceptada más nueva que lo cubre. Un día cubierto sin filas es un día sin ventas; un día que ninguna carga cubre es un día sin datos, que no es lo mismo.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe registrar en `carga_cobertura` la cobertura de cada carga de ventas: por cada sucursal incluida, el período de `fecha_desde` a `fecha_hasta`.
  2. **CA2 (ubicuo).** Para cada sucursal y día, las ventas vigentes deben ser exactamente las filas de la carga aceptada de mayor `creado_en` cuya cobertura incluye ese par; si esa carga no trae filas para ese par, la venta de ese día es 0.
  3. **CA3 (ubicuo).** Abasto debe entregar al motor como "sin datos" (nunca como 0) todo par sucursal × día que ninguna carga aceptada cubre.
  4. **CA4 (ubicuo).** Ejemplo que debe cumplir una prueba: la carga A (subida primero) cubre Centro del 01-10 al 15-10 y la carga B cubre Centro del 10-10 al 20-10; quedan vigentes A del 01-10 al 09-10 y B del 10-10 al 20-10, y A sigue `aceptada`.
  5. **CA5 (por evento).** Cuando ningún par sucursal × día de una carga aceptada sigue vigente, Abasto debe pasarla a `reemplazada` y registrar qué carga la reemplazó.
  6. **CA6 (no deseado).** Si la carga más nueva queda rechazada, en cuarentena o en espera de mapeo, entonces las ventas vigentes no deben cambiar.
  7. **CA7 (por evento).** Cuando una carga nueva reemplaza ventas marcadas como especiales, Abasto debe pasar la marca a las filas nuevas con la misma sucursal, tipo de documento, número de documento y producto (RF-DAT-103).
- **Fuentes:** 00 §5 (las tablas de hechos no se borran: se versionan por `carga_id`); 00 §6.3 (`aceptada → reemplazada`); [A:routers/canal_digital.py:208-250] (el prototipo reemplazaba solo los períodos que venían); [EXP §3.11] (guardar diario).
- **Relacionados:** entidad nueva `carga_cobertura`; contrato C1.

#### RF-DAT-071 · Vigencia de fotos de stock y comprometido

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una foto de stock es la verdad de una sucursal al cierre de un día. Una foto nueva del mismo día reemplaza a la anterior. Un producto que no viene en la foto tiene stock 0, porque muchos sistemas exportan solo lo que tiene stock; por eso la cuarentena por archivo parcial es importante.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe registrar en `carga_cobertura`, como cobertura de una carga de stock, cada par sucursal × fecha que trae, y tomar como foto vigente de ese par la de la carga aceptada de mayor `creado_en`.
  2. **CA2 (ubicuo).** Abasto debe considerar que un producto sin fila en la foto vigente de un par sucursal × fecha tiene stock físico, comprometido y consignación 0 ese día, y debe guardar solo las filas con algún valor distinto de 0.
  3. **CA3 (ubicuo).** Abasto debe sumar por sucursal las filas de distintas bodegas internas del mismo producto y guardar la suma tal como resulte, aunque sea negativa.
  4. **CA4 (ubicuo).** Abasto debe guardar en cada fila de `foto_stock` el `tipo_stock` (`fisico` o `disponible`) elegido en el mapeo.
  5. **CA5 (ubicuo).** Abasto debe entregar al motor como "sin foto" (stock desconocido, nunca 0) todo par sucursal × fecha sin foto vigente.
  6. **CA6 (ubicuo).** Abasto debe aplicar las reglas CA1, CA2 y CA5 al comprometido, venga como columna del stock o en un archivo propio; si vienen ambos para el mismo par, manda el de mayor `creado_en`.
  7. **CA7 (por evento).** Cuando ningún par de una carga aceptada de stock o comprometido sigue vigente, Abasto debe pasarla a `reemplazada`.
- **Fuentes:** 00 §3.4 (foto con fecha D = stock al cierre de D); 00 §6.3 (ejemplo de reemplazo); [EXP §2.1] (primero se suman las ubicaciones internas y después se trunca en 0); [EXP §9.3]; [EXP §9.14].
- **Relacionados:** campos nuevos `foto_stock.tipo_stock`, `foto_stock.stock_consignacion`; RF-DAT-110.

#### RF-DAT-072 · Aplicación de cargas de maestros

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** un archivo de productos, proveedores o condiciones de compra crea y actualiza registros, pero nunca borra: una celda vacía no quita nada y un producto ausente no se elimina.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe crear o actualizar cada registro según su identidad (código de producto; RF-DAT-013.CA1 para proveedores; producto + proveedor + fecha desde para condiciones de compra) y actualizar solo los campos con valor en la fila.
  2. **CA2 (ubicuo).** Abasto no debe eliminar ni desactivar ningún registro que no venga en el archivo.
  3. **CA3 (ubicuo).** Abasto debe aplicar todas las filas de una carga de maestros en una sola operación: o se aplican todas o ninguna.
  4. **CA4 (ubicuo).** Abasto debe aceptar que `reemplazado_por` apunte a un producto creado en el mismo archivo.
  5. **CA5 (por evento).** Cuando una carga cambia un campo auditado de RF-DAT-011.CA5, Abasto debe registrar en `auditoria` cada cambio con el autor de la carga.
  6. **CA6 (no deseado).** Si la aplicación falla por una causa técnica, entonces Abasto no debe dejar cambios a medias y debe rechazar la carga con `ERROR_PROCESAMIENTO`.
  7. **CA7 (ubicuo).** Una carga de maestros aceptada nunca debe pasar a `reemplazada`.
- **Fuentes:** [PIF §2.9.3] y repositorio A, `docs/precios.md:458, 576` (patrón del prototipo: todo o nada, y en la plantilla corta "una celda vacía nunca quita nada"); [PMD §1.7] y [A:services/excel_loader.py:396-416, 456-463] (el prototipo borraba y rearmaba los maestros de productos y sucursales desde la salida del motor).
- **Relacionados:** RF-DAT-010 a RF-DAT-014.

#### RF-DAT-073 · Carga de OC hechas fuera de Abasto

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** al partir, y después si la pyme sigue emitiendo algunas OC en su sistema, se cargan sus OC abiertas y su historia con recepciones. Así hay tránsito desde el primer día y se puede medir el plazo de cada proveedor. Las OC cargadas son de origen `externa` y siguen el ciclo de 04.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando se acepta una carga de OC, Abasto debe crear cada OC nueva (proveedor + N° OC) con `origen` = `externa`, `fecha_envio` = `fecha_oc`, `medio_envio` = `externo`, `fecha_confirmada` = `fecha_esperada` si viene, y una línea por producto con cantidad pedida, cantidad recibida y costo.
  2. **CA2 (ubicuo).** Abasto debe calcular el saldo de cada línea como `cantidad_pendiente` si viene y, si no, como pedida − recibida; si pedida − recibida − pendiente > 0, esa diferencia debe quedar como `cantidad_cancelada`.
  3. **CA3 (ubicuo).** Abasto debe dejar una OC nueva en `enviada` si ninguna línea tiene recepción y alguna tiene saldo; en `recepcion_parcial` si alguna tiene recepción y alguna tiene saldo; y en `cerrada` si todas las líneas tienen saldo 0 o lo recibido es ≥ (1 − `oc_tolerancia_cierre_fraccion`) × lo pedido.
  4. **CA4 (por evento).** Cuando una línea trae cantidad recibida > 0, Abasto debe crear una `recepcion` con `origen` = `carga` y la fecha de `fecha_recepcion`; si no viene la fecha, debe usar la fecha de datos de la carga y marcar `es_fecha_de_carga` = sí, para que 03 no la use al medir el plazo.
  5. **CA5 (por evento).** Cuando una OC externa ya existente vuelve a venir, Abasto debe crear una recepción por el aumento de lo recibido; si lo recibido bajó, no debe borrar recepciones y debe registrar `RECIBIDO_DISMINUYE`; si cambió lo pedido, debe actualizar la línea y registrar `CANTIDAD_PEDIDA_CAMBIO`.
  6. **CA6 (por evento).** Cuando el N° OC de una fila es el `numero_externo` de una OC de Abasto del mismo proveedor, Abasto no debe crear otra OC y debe registrar `OC_YA_EN_ABASTO`.
  7. **CA7 (por evento).** Cuando una OC nueva viene con estado clasificado `anulada`, Abasto no debe crearla y debe contarla en `OC_ANULADA_EN_ORIGEN`; si viene `cerrada` con saldo, debe crearla en `cerrada` con el saldo como `cantidad_cancelada`.
  8. **CA8 (no deseado).** Si la carga falla al aplicarse, entonces Abasto no debe dejar OC ni recepciones a medias y debe rechazarla con `ERROR_PROCESAMIENTO`.
- **Fuentes:** [ESP Recorrido 3] (OC con fecha de recepción, opcional); 00 §6.1 (alta de OC externas por el sistema); [EXP §7.1]; [EXP §7.2]; [EXP §7.3 punto 3]; [EXP §4.8]; [EXP §10.5] (la plantilla debe incluir N° de OC, proveedor, fecha de OC, fecha de recepción, cantidad pedida y recibida).
- **Relacionados:** entidades `orden_compra`, `orden_compra_linea`, `recepcion`, `recepcion_linea` (04); campo nuevo `recepcion.es_fecha_de_carga`; RF-DAT-064; RF-COM-020.

#### RF-DAT-074 · Carga de recepciones

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** si la pyme registra las llegadas en su sistema, puede subirlas en vez de marcarlas una por una en Abasto. Cada recepción se cruza con una OC conocida (externa o de Abasto) y alimenta el plazo.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe buscar la OC por proveedor y N° OC entre las OC externas (por su número) y las de Abasto (por su número o su `numero_externo`), y la línea por producto; si el producto tiene varias líneas en la OC, la primera con saldo según el número de línea.
  2. **CA2 (por evento).** Cuando se acepta la carga, Abasto debe crear por fila una `recepcion` con `origen` = `carga` y su `recepcion_linea`, y la OC debe cambiar de estado según las reglas de 04 (00 §6.1).
  3. **CA3 (por evento).** Cuando ya existe una recepción con la misma OC, producto, fecha, cantidad y N° documento, Abasto debe omitir la fila y contarla en `RECEPCION_YA_REGISTRADA`.
  4. **CA4 (no deseado).** Si no se encuentra la OC, entonces Abasto debe registrar `OC_NO_ENCONTRADA`; si la OC no tiene el producto, `PRODUCTO_NO_EN_OC`; si la OC no está `enviada` ni en `recepcion_parcial`, `OC_NO_RECIBIBLE`.
  5. **CA5 (ubicuo).** Abasto debe registrar completa una recepción mayor que el saldo y avisar con `SOBRE_RECEPCION`.
  6. **CA6 (por estado).** Mientras el usuario sea Encargado, Abasto debe aceptar solo filas cuya sucursal es una de sus sucursales y es el destino de la OC; las demás deben registrar `SUCURSAL_NO_PERMITIDA`.
- **Fuentes:** 00 §6.1; 00 §9 (el Encargado registra recepciones de su sucursal de destino); [EXP §7.3]; [EXP §10.5] (Bsale expone recepciones).
- **Relacionados:** entidades `recepcion`, `recepcion_linea` (04).

#### RF-DAT-075 · OC externas ausentes o cerradas en el sistema de la pyme

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una OC que ya no aparece en el listado de abiertas, o que el sistema de la pyme dio por cerrada, no se cierra sola en Abasto: se avisa y una persona decide, para que el tránsito nunca venza en silencio.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando se acepta una carga de OC con `es_foto_completa` = sí, Abasto debe listar en la advertencia `OC_EXTERNA_AUSENTE` las OC externas en `enviada` o `recepcion_parcial` que no vienen en el archivo, y seguir contando su saldo como tránsito.
  2. **CA2 (por evento).** Cuando una OC externa existente viene con estado `cerrada` o `anulada` y aún tiene saldo en Abasto, Abasto debe listarla en la advertencia `OC_EXTERNA_CERRADA_EN_ORIGEN` y no cambiar su estado.
  3. **CA3 (ubicuo).** Cada OC de esas advertencias debe tener enlaces a las acciones de 04: registrar la recepción, cerrar con faltante o anular (esta última solo para el Administrador y sin recepciones).
  4. **CA4 (ubicuo).** La marca de atraso de RF-COM-020 sigue aplicando a esas OC mientras nadie actúe.
- **Fuentes:** [EXP §7.2] ("nunca vence en silencio"); 00 §6.1 (el cierre con faltante y la anulación los hace una persona); [EXP §10.5] (exportador de OC de Defontana con pedido, recibido y pendiente).
- **Relacionados:** RF-COM-020; 04.

#### RF-DAT-076 · Pedido de cálculo al terminar un envío

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** la rutina diaria trae dos o más archivos. Abasto pide un solo cálculo cuando terminan todos, para no mezclar el stock de hoy con las ventas de ayer ni gastar dos corridas.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando todas las cargas de un envío están en `aceptada`, `rechazada`, `en_cuarentena`, `esperando_mapeo` o `descartada`, y al menos una quedó `aceptada`, Abasto debe solicitar una sola corrida de la empresa (03 RF-MOT-002, fila 1: envío).
  2. **CA2 (por evento).** Cuando se libera una carga en cuarentena, Abasto debe solicitar una corrida (03 RF-MOT-002, fila 2: carga liberada).
  3. **CA3 (por estado).** Mientras la carga inicial no esté completa (RF-DAT-081), Abasto no debe solicitar corridas por cargas aceptadas.
  4. **CA4 (ubicuo).** Abasto debe emitir igual `carga.aceptada` por cada carga aceptada, aunque la corrida se pida por envío.
- **Fuentes:** [ESP Recorrido 4] (cálculo en segundo plano y aviso al terminar); 00 §6.4 (una sola corrida por empresa en curso).
- **Relacionados:** 03 (corrida); 00 §10.3.

### 3.9 Carga inicial e historia mínima

#### RF-DAT-080 · Asistente de carga inicial

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** un recorrido guiado para la primera carga, con el avance a la vista: qué falta, por sucursal y por mes. Funciona igual con o sin Abastin, y lo puede completar el fundador durante la llamada de alta del plan Pago.
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras la carga inicial no esté completa (RF-DAT-081), Abasto debe mostrar a Administradores y Compradores el asistente `/datos/carga-inicial` como inicio de la sección Datos, con estos pasos: (1) ventas de los últimos `historia_minima_meses` (12) a `historia_ideal_meses` (24) meses cerrados; (2) stock actual de cada sucursal; (3) clasificación de los tipos de documento; (4) fuente del comprometido (RF-DAT-110); (5) opcionales: productos, proveedores, condiciones de compra, OC con recepciones y comprometido.
  2. **CA2 (ubicuo).** El asistente debe mostrar por sucursal activa una franja con los últimos `historia_ideal_meses` (24) meses cerrados, cada mes marcado "completo", "parcial" (algunos días cubiertos), "por mes" (cubierto con historia mensual) o "sin datos", y el estado de su foto de stock.
  3. **CA3 (ubicuo).** Cada paso debe ofrecer su plantilla (RF-DAT-031), aceptar la subida y mostrar el estado de las cargas de ese paso con enlace a su detalle.
  4. **CA4 (por evento).** Cuando se cumplen las condiciones de RF-DAT-081.CA1, Abasto debe mostrar "Carga inicial completa", emitir `carga.inicial_completa` (aviso a los Administradores) y solicitar la primera corrida (03 RF-MOT-002, fila 1: envío).
  5. **CA5 (ubicuo).** Los pasos opcionales no deben impedir completar la carga inicial; el paso 4 queda cumplido aunque la respuesta sea `sin_declarar`.
  6. **CA6 (opcional).** Donde la empresa entre por el alta del plan Pago, el super-admin con un acceso de soporte `lectura_escritura` vigente debe poder completar el asistente, y cada acción debe quedar en `auditoria` con su `acceso_soporte_id`.
  7. **CA7 (por estado).** Mientras el usuario sea Encargado, el asistente debe mostrar solo sus sucursales y los pasos de ventas y stock.
- **Fuentes:** [ESP Recorrido 3]; [ESP Planes] (en el plan Pago las integraciones se configuran en la llamada con acceso de soporte); [PIF §4 punto 2] (faltaba un camino guiado con progreso); [EXP §11 bloques B y C].
- **Relacionados:** RF-DAT-081; evento nuevo `carga.inicial_completa`; 05 (Abastin guía con los mismos pasos).

#### RF-DAT-081 · Historia mínima de ventas

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el fundador decidió que la primera carga trae al menos 12 meses de ventas (ideal 24) y el stock actual. Con menos, la clase de frecuencia y la variabilidad quedan mal estimadas y casi todo cae en la clase más baja. Una sucursal abierta hace menos de 12 meses cumple con su historia desde la apertura.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe considerar completa la carga inicial cuando se cumplen las tres condiciones: (a) cada sucursal activa con `vende_al_publico` = sí tiene ventas vigentes que cubren todos los días de los últimos `historia_minima_meses` (12) meses cerrados, o desde su `fecha_apertura` si es posterior al inicio de esa ventana; (b) cada sucursal activa tiene una foto de stock vigente "al día" según RF-DAT-091; (c) ningún tipo de documento de las ventas vigentes está sin efecto.
  2. **CA2 (por estado).** Mientras falte alguna condición, Abasto debe decir exactamente qué falta ("Faltan las ventas de Sucursal Centro de 03-2026 a 05-2026", "Falta el stock actual de Bodega Norte", "Clasifica 2 tipos de documento").
  3. **CA3 (ubicuo).** Ejemplo que debe cumplir una prueba: con hoy = 31-10-2026, la ventana son los meses 10-2025 a 09-2026; una sucursal con `fecha_apertura` = 15-03-2026 cumple con ventas cubiertas del 15-03-2026 al 30-09-2026.
  4. **CA4 (por estado).** Mientras la cobertura de alguna sucursal sea menor que `historia_ideal_meses` (24) meses cerrados, Abasto debe mostrar, sin bloquear, "Con 24 meses detecto mejor las temporadas. Si los tienes, súbelos".
  5. **CA5 (no deseado).** Si un Administrador intenta fijar `historia_minima_meses` por debajo de 12, entonces Abasto debe rechazarlo; solo el super-admin puede fijar un valor menor para una empresa, con motivo, y queda en `auditoria`.
  6. **CA6 (por estado).** Mientras la carga inicial ya esté completa, activar una sucursal nueva no debe volverla incompleta; Abasto debe mostrar en Salud de datos la historia que le falta a esa sucursal.
- **Fuentes:** [ESP Recorrido 3] (mínimo 12 meses, ideal 24, y stock actual); [EXP §9.16] (historia mínima y degradación); [EXP §12 brecha 24]; 00 §8.2 (`historia_minima_meses`, `historia_ideal_meses`).
- **Relacionados:** campo de sucursal `fecha_apertura` (pedido a 01); RF-DAT-076.CA3; 03 (semáforo por historia del producto).

#### RF-DAT-082 · Historia de ventas por mes

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** muchas pymes pueden exportar fácil la venta "por producto y mes" de años anteriores, pero no cada documento. Abasto la acepta para la historia, siempre antes de la venta por día, y nunca mezcla las dos dentro de un mismo mes.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe aceptar ventas con `periodo` solo de meses cerrados y registrar su cobertura como todos los días del mes para cada sucursal incluida.
  2. **CA2 (no deseado).** Si una fila por mes cae en un mes igual o posterior al primer mes con ventas vigentes por día o por documento de esa sucursal, entonces Abasto debe registrar `PERIODO_CON_DATOS_DIARIOS`.
  3. **CA3 (ubicuo).** Abasto debe usar las filas por mes de un mes solo mientras todos los días de ese mes sigan vigentes desde esa carga; si una carga más nueva por día o por documento cubre algún día del mes, las filas por mes de ese mes dejan de estar vigentes completas.
  4. **CA4 (por evento).** Cuando ocurre CA3 y la carga nueva no cubre el mes completo, Abasto debe registrar `MES_MENSUAL_REEMPLAZADO` y los días no cubiertos quedan "sin datos".
  5. **CA5 (ubicuo).** Abasto debe marcar esos meses "por mes" en la franja de cobertura (RF-DAT-080.CA2) y entregar al motor la granularidad de cada mes (C1), porque en ellos no hay detección de duplicados por documento ni de ventas especiales.
- **Fuentes:** [EXP §9.16] ("12 a 13 meses de ventas, por documento o por producto y mes"); [EXP §11 pregunta 6]; [EXP §3.11]; [PMD §6.1].
- **Relacionados:** RF-DAT-070; campo nuevo `venta.granularidad`.

### 3.10 Rutina diaria y frescura de los datos

#### RF-DAT-090 · Pantalla de carga del día

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada mañana la persona ve qué falta subir, arrastra los archivos del día y Abasto reconoce cada uno. Es la pantalla que se usa todos los días, así que pide lo mínimo.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La pantalla `/datos/carga-del-dia` debe mostrar, por cada sucursal que el usuario puede ver, lo esperado para D* = el último día hábil de la sucursal anterior a hoy: "Stock al cierre del {D*}", "Ventas hasta el {D*}" y, si `comprometido_fuente` = `archivo_separado`, "Comprometido del {D*}"; cada uno con su estado: pendiente, en proceso, aceptado (con la hora), en cuarentena, rechazado o esperando columnas, con enlace al detalle.
  2. **CA2 (ubicuo).** La pantalla debe tener un solo lugar para soltar varios archivos a la vez, que se suben como un envío (RF-DAT-040) y cuyo tipo se reconoce por su mapeo guardado (RF-DAT-046).
  3. **CA3 (por evento).** Cuando cambian los estados de las cargas o de la corrida, la pantalla debe actualizarse sin recargar y, al terminar el envío, mostrar el estado del cálculo que entrega 03 ("Calculando", "Sugerencias al día del {fecha}" o "El cálculo falló; sigues viendo el del {fecha}").
  4. **CA4 (por estado).** Mientras el usuario sea Encargado, la pantalla debe mostrar solo sus sucursales; en plan Gratis, la única sucursal sin selector.
  5. **CA5 (por evento).** Cuando se acepta una carga de ventas cuyo `fecha_desde` es posterior al día siguiente del último día cubierto de una sucursal, Abasto debe registrar la advertencia `HUECO_EN_VENTAS` con las fechas del hueco.
- **Fuentes:** [ESP Recorrido 4] (sube stock del día y ventas nuevas; cálculo en segundo plano y aviso al terminar; si falla, se conserva el último cálculo bueno); [PIF §3 punto 3].
- **Relacionados:** RF-DAT-040, RF-DAT-076, RF-DAT-091.

#### RF-DAT-091 · Frescura de los datos por sucursal

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** Abasto siempre dice de qué fecha son los datos con que sugiere, y avisa en todas las pantallas cuando a una sucursal le faltan días. Lo decide el servidor, no el navegador.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe calcular por sucursal, para stock y para ventas, la última fecha vigente (stock: la última fecha con foto vigente; ventas: el último día cubierto), el instante de la última carga aceptada y la antigüedad = `dias_habiles_entre(s, última fecha, ayer)`.
  2. **CA2 (ubicuo).** Abasto debe marcar el dato "al día" si la antigüedad es < `aviso_datos_antiguos_dias_habiles` (1) y "atrasado" en otro caso.
  3. **CA3 (por estado).** Mientras alguna sucursal visible para el usuario esté atrasada, Abasto debe mostrar en todas las pantallas un aviso como "Tus datos de stock de Sucursal Centro son del {fecha} (faltan {n} días hábiles). Sube la carga del día", con enlace a la carga del día.
  4. **CA4 (por estado).** Mientras una carga que cubre D* de una sucursal esté en cuarentena, el aviso debe decir "La carga de {tipo} del {fecha} de {sucursal} está en cuarentena: revísala".
  5. **CA5 (ubicuo).** Ejemplo que debe cumplir una prueba (sin feriados en esas fechas): sucursal de lunes a sábado; hoy es lunes; con stock del sábado la antigüedad es 0 (al día); con stock del viernes es 1 (atrasado). Con un calendario de lunes a viernes y stock del viernes, el lunes la antigüedad es 0.
  6. **CA6 (ubicuo).** Abasto debe exponer la frescura por la API para que 04 muestre "Datos al {fecha}" en las sugerencias, 05 la use y 01 la muestre en el panel del fundador (última carga aceptada).
- **Fuentes:** [EXP §9.2] (siempre se muestra la fecha y hora de los últimos datos, con aviso); [PIF §2.8.3] y [A:services/calendario.py:23-39] (en el prototipo el aviso lo decidía el servidor y contaba días hábiles); 00 §8.3 (`aviso_datos_antiguos_dias_habiles`).
- **Relacionados:** RF-DAT-023, RF-DAT-092.

#### RF-DAT-092 · Aviso diario de datos antiguos

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** si a media mañana todavía faltan los datos de una sucursal, Abasto avisa una vez a quienes pueden subirlos.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando son las `aviso_datos_antiguos_hora` (11:00, America/Santiago) de un día hábil de la sucursal y su stock o sus ventas están atrasados, Abasto debe emitir `datos.antiguos` una sola vez por sucursal y día, con aviso a los Administradores, Compradores y Encargados de esa sucursal: "Faltan los datos de {sucursal} desde el {fecha}. Sin ellos, las sugerencias de hoy usan datos de hace {n} días hábiles".
  2. **CA2 (por estado).** Mientras la empresa esté `suspendida` o `por_eliminar`, o su carga inicial no esté completa, Abasto no debe emitir `datos.antiguos`.
  3. **CA3 (ubicuo).** Abasto debe entregar a 01 el instante de la última carga aceptada de la empresa para la alerta `empresa.sin_carga` al super-admin, que define 01 con `alerta_sin_carga_dias_habiles`.
- **Fuentes:** [EXP §9.2]; [PIF §2.8.2] y repositorio A, `docs/fuentes-datos.md:174` (el prototipo avisaba como máximo una vez al día por motivo); 00 §10.3.
- **Relacionados:** evento nuevo `datos.antiguos`; clave nueva `aviso_datos_antiguos_hora`.

### 3.11 Documentos y demanda

#### RF-DAT-100 · Mapeo de tipos de documento

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el motor tiene que aprender la venta a clientes finales, no los traslados, las consignaciones ni los consumos internos. Cada tipo de documento de la pyme se clasifica una vez con un efecto, y el motor lo aplica en toda la historia. Corrige la regla del prototipo, que restaba solo una lista fija de notas de crédito y sumaba todo lo demás en valor absoluto.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe ofrecer exactamente estos efectos, con este significado, que 03 aplica al depurar la demanda:

     | Efecto | Qué es | Cómo cuenta en la demanda |
     |---|---|---|
     | `venta` | Factura, boleta o documento de venta a un cliente | Suma la cantidad con su signo |
     | `devolucion` | Nota de crédito con devolución de mercadería, o devolución de cliente | Resta el valor absoluto de la cantidad, en la fecha de la venta original si se encuentra (RF-DAT-101) |
     | `nota_credito_monto` | Nota de crédito que corrige solo montos o texto | No toca unidades |
     | `traslado` | Guía de traslado entre tus sucursales o bodegas | No es demanda |
     | `consignacion` | Guía de despacho de mercadería en consignación a un cliente | No es demanda al despacharla; la factura del consumo es `venta` |
     | `interno` | Consumo interno, garantía, cargo interno, muestra | No es demanda |
     | `excluir` | Otro documento que no es venta (cotización, documento anulado) | Se ignora |

  2. **CA2 (ubicuo).** Abasto debe guardar un `mapeo_documento` por empresa y tipo de documento normalizado (minúsculas, sin tildes, espacios simples), con su efecto, quién lo asignó y cuándo.
  3. **CA3 (por estado).** Mientras un archivo de ventas no traiga `tipo_documento_origen`, Abasto debe asignar a todas sus filas el tipo "(sin tipo)" con efecto `venta`, de modo que las cantidades negativas restan.
  4. **CA4 (ubicuo).** La pantalla `/datos/documentos` debe listar cada tipo visto con sus filas de los últimos 12 meses, la última fecha en que apareció, su efecto, y quién y cuándo lo asignó.
  5. **CA5 (por evento).** Cuando el Administrador cambia el efecto de un tipo ya usado, Abasto debe mostrar antes de guardar cuántas filas de los últimos 12 meses cambian de efecto, y al guardar debe registrar el cambio en `auditoria` y solicitar una corrida; el nuevo efecto rige para toda la historia.
  6. **CA6 (opcional).** Donde la empresa tenga bodega central, el selector debe explicar "Las guías de la bodega central a tus sucursales son traslado, no venta: si las cuentas como venta, la central compraría el doble".
- **Fuentes:** [ESP Motor] (documentos mapeados); [EXP §3.1 punto 1]; [EXP §9.7]; [EXP §9.8]; [EXP §9.14]; [EXP §12 brecha 12]; [PMC §2.2 punto 4], [B:motor/parametros.py:36-40] y [B:motor/REFERENCIA_MODELO.md:29-39] (regla del prototipo).
- **Relacionados:** entidad `mapeo_documento`; RF-DAT-045; 03 (depuración de la demanda).

#### RF-DAT-101 · Notas de crédito según su código de referencia

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** en Chile la nota de crédito electrónica trae un código: 1 anula el documento, 2 corrige texto y 3 corrige montos. Solo la que devuelve mercadería toca unidades, y se imputa al mes de la venta original para no deformar dos meses.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe interpretar `codigo_referencia_nc` en filas de tipos con efecto `devolucion` así: 1 = devolución de la cantidad de la fila (y, si la cantidad es 0 o viene vacía, anula las líneas de ese producto en el documento referido); 2 o 3 = sin efecto en unidades, como `nota_credito_monto`, aunque la fila traiga cantidad.
  2. **CA2 (por estado).** Mientras una fila de devolución no traiga `codigo_referencia_nc`, Abasto debe aplicarle el efecto de su tipo de documento.
  3. **CA3 (ubicuo).** Abasto debe buscar el documento referido por `documento_referencia` entre las ventas vigentes con efecto `venta` de la empresa, y entregar a 03 la fecha de esa venta para imputar la devolución.
  4. **CA4 (por evento).** Cuando no encuentra el documento referido, Abasto debe dejar la devolución en su propia fecha y registrar `REFERENCIA_NO_ENCONTRADA`; si encuentra varios documentos con ese número, debe dejarla en su fecha y registrar `REFERENCIA_AMBIGUA`. La búsqueda se repite en cada corrida, porque la historia puede llegar después.
  5. **CA5 (ubicuo).** Ejemplo que debe cumplir una prueba: factura 1001 del 10-09 con 5 unidades; una NC código 1 del 05-10 con 5 unidades y referencia 1001 deja en 0 la venta neta de septiembre y no cambia octubre; una NC código 3 con 5 unidades no cambia ningún mes.
- **Fuentes:** [EXP §9.8] (DTE 61 con referencia obligatoria y códigos 1, 2 y 3; reglas 1 a 3); [EXP §13.2 punto 11]; [A:routers/canal_digital.py:208-215] (el prototipo recalculaba con todas las líneas guardadas "para que una devolución de un mes encuentre su venta de otro mes").
- **Relacionados:** RF-DAT-100; 03 (piso 0 por mes).

#### RF-DAT-102 · Empresas relacionadas

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** si la pyme factura a sus propias empresas o a empresas relacionadas, esa venta no es demanda de clientes finales. En una red con razones sociales distintas, contarla duplica la demanda y la central compra el doble.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe permitir al Administrador registrar en `/datos/documentos` una lista de RUT de empresas propias o relacionadas, cada uno con una etiqueta, y guardarlos seudonimizados como `cliente_ref` (RF-DAT-104) junto con su etiqueta y el RUT enmascarado (por ejemplo, "**.***.567-8").
  2. **CA2 (no deseado).** Si un RUT no cumple el dígito verificador, entonces Abasto debe rechazarlo con `RUT_INVALIDO`.
  3. **CA3 (ubicuo).** Abasto debe entregar a 03 la lista de seudónimos para que excluya de la demanda las ventas a esos clientes y las muestre aparte [03, depuración de la demanda].
  4. **CA4 (por evento).** Cuando la lista no está vacía y se acepta una carga de ventas sin `cliente_ref`, Abasto debe registrar la advertencia `SIN_CLIENTE_PARA_RELACIONADAS`.
  5. **CA5 (por evento).** Cuando cambia la lista, Abasto debe registrarlo en `auditoria` y solicitar una corrida (03 RF-MOT-002, fila 4: maestro).
- **Fuentes:** [EXP §9.7] (facturas a RUT propios o relacionados, lista configurable); [EXP §11 pregunta 12].
- **Relacionados:** entidad nueva `cliente_relacionado`.

#### RF-DAT-103 · Marca de venta especial

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una venta grande que no se repite (una obra, una licitación) infla el promedio y lleva a sobrecomprar. 03 detecta candidatas; la pyme confirma. La marca se guarda aquí, se puede deshacer y sobrevive a las recargas.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe guardar la marca en `venta.es_venta_especial` y aplicarla a todas las filas vigentes con la misma sucursal, tipo de documento, número de documento y producto.
  2. **CA2 (ubicuo).** Abasto debe permitir marcar solo ventas con `numero_documento` (granularidad `documento`).
  3. **CA3 (por evento).** Cuando un Administrador o Comprador confirma una propuesta de venta especial (candidata detectada por 03 y presentada por Abastin), o marca una candidata en la lista `/datos/ventas-especiales`, Abasto debe aplicar la marca, registrarla en `auditoria` y solicitar una corrida.
  4. **CA4 (ubicuo).** La lista `/datos/ventas-especiales` debe mostrar las candidatas de la última corrida y las marcadas, con sucursal, fecha, tipo y número de documento, producto y cantidad, y la acción "Quitar marca", que deshace la marca con auditoría y pide una corrida.
  5. **CA5 (ubicuo).** La marca debe pasar a las filas nuevas cuando una carga reemplaza esas ventas (RF-DAT-070.CA7).
  6. **CA6 (por estado).** Mientras el usuario sea Encargado, la lista debe mostrar solo sus sucursales y sin acciones.
- **Fuentes:** [ESP Motor] (ventas especiales confirmadas); [EXP §3.9]; [EXP §9.7]; [EXP §12 brecha 22]; [EXP §11 pregunta 36].
- **Relacionados:** 03 (detección y trato como recurrente); 05 (propuesta).

#### RF-DAT-104 · Cliente de la venta seudonimizado

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** para detectar ventas especiales y excluir empresas relacionadas basta saber si dos ventas son del mismo cliente, no quién es. Abasto guarda un seudónimo y nunca el RUT, porque el RUT de una persona natural es un dato personal de un tercero [PROPUESTA].
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe guardar `cliente_ref` solo como el seudónimo HMAC-SHA-256 del valor normalizado (sin espacios, puntos ni guiones, en mayúsculas) con la clave `CLIENTE_REF_CLAVE_HMAC` del ambiente (06 RF-SEG-014): `cliente_ref` = HMAC-SHA-256(clave, `empresa_id` ‖ ':' ‖ valor normalizado). No se guarda una clave por empresa en la base.
  2. **CA2 (ubicuo).** El mismo valor normalizado debe dar el mismo seudónimo dentro de una empresa y uno distinto en otra empresa; "12.345.678-9" y "12345678-9" deben dar el mismo seudónimo.
  3. **CA3 (ubicuo).** Abasto no debe guardar el valor original de `cliente_ref` en la base de datos, ni mostrarlo en pantallas, avisos o respuestas de Abastin, que se refieren a una venta por su documento y fecha.
  4. **CA4 (ubicuo).** Abasto no debe ofrecer campos canónicos para nombre, dirección, teléfono ni correo del cliente; esas columnas quedan como `COLUMNA_IGNORADA`.
- **Fuentes:** [ESP Arquitectura] (Ley 21.719: datos personales mínimos); [LEY 21.719]; [EXP §3.9] (se requieren columnas opcionales de documento y RUT del cliente).
- **Relacionados:** RF-DAT-102, RF-DAT-130; 06 (clave y técnica).

### 3.12 Comprometido

#### RF-DAT-110 · Fuente del comprometido

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** si la pyme factura y el cliente retira después, esa mercadería está en la bodega pero ya no se puede vender. Abasto pregunta una vez cómo viene ese dato, para restarlo una sola vez: ni olvidarlo ni restarlo dos veces.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe guardar por empresa `comprometido_fuente` con uno de estos valores, editable por el Administrador en `/datos/ajustes` y en el paso 4 de la carga inicial:

     | Valor | Qué significa | Qué espera Abasto |
     |---|---|---|
     | `sin_declarar` (por defecto) | La pyme no ha respondido | El motor marca la falta de dato [03, bandera `COMPROMETIDO_SIN_DATO`] |
     | `no_aplica` | No vende para retiro posterior ni reserva | Comprometido 0, sin bandera |
     | `columna_stock` | La foto de stock trae una columna de comprometido | Mapeo de stock con `comprometido` |
     | `archivo_separado` | Sube un archivo de comprometido | La carga del día lo pide (RF-DAT-090) |
     | `stock_disponible` | Su stock ya viene descontado | Mapeo de stock con `stock_disponible`; comprometido 0, sin bandera |

  2. **CA2 (ubicuo).** Abasto debe entregar a 03, por sucursal y fecha, el comprometido vigente, el `tipo_stock` de la foto y si hay o no dato de comprometido.
  3. **CA3 (por evento).** Cuando `comprometido_fuente` = `columna_stock` y se acepta una foto de stock sin `comprometido` asignado, Abasto debe registrar `COMPROMETIDO_FALTANTE` y entregar esa foto como "sin dato de comprometido".
  4. **CA4 (por evento).** Cuando `comprometido_fuente` = `stock_disponible` y un mapeo de stock asigna `stock_fisico`, Abasto debe preguntar en la confirmación "Declaraste que tu stock viene descontado: ¿este archivo trae stock disponible?".
  5. **CA5 (por evento).** Cuando cambia `comprometido_fuente`, Abasto debe registrarlo en `auditoria` como una versión nueva de `configuracion_motor` y solicitar una corrida (03 RF-MOT-002, fila 3: configuración). Por excepción, `PUT /api/v1/comprometido_fuente` crea esa versión sin vista previa (07 RF-API-011; 03 RF-MOT-141.CA4) [PROPUESTA].
  6. **CA6 (ubicuo).** Al comprometido cargado el motor debe sumar lo reservado para compras calzadas en OC enviadas y aún no entregadas (04 RF-COM-037); la pantalla de compras calzadas advierte «Si tu sistema ya descuenta este pedido como comprometido, no lo registres aquí.» para no restarlo dos veces.
- **Fuentes:** [ESP Motor] (posición con el comprometido); [EXP §2.1] (si el ERP ya entrega el disponible, no se resta de nuevo); [EXP §9.4]; [EXP §12 brecha 7]; [EXP §11 pregunta 10]; [EXP §10.5] (Bsale entrega `quantityAvailable`).
- **Relacionados:** clave nueva `comprometido_fuente`; RF-DAT-071.

### 3.13 Calidad de datos

#### RF-DAT-120 · Señales de calidad de datos para el semáforo

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el semáforo de confianza de cada producto × sucursal lo calcula 03. Este requisito fija las señales de datos que 02 le entrega: unidad dudosa, días seguidos con stock negativo y carga del día en cuarentena.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando se acepta una foto de stock, Abasto debe calcular por producto × sucursal `dias_negativo_consecutivos` = número de fotos vigentes seguidas con stock < 0 hasta la fecha de esa foto, contando solo días hábiles de la sucursal con foto; un día hábil sin foto no suma ni corta la racha.
  2. **CA2 (ubicuo).** Abasto debe entregar al motor, junto con C1: por producto, `estado_unidad`; por producto × sucursal, `dias_negativo_consecutivos`; y por sucursal y tipo (stock, ventas), si una carga que cubre D* está en cuarentena.
  3. **CA3 (ubicuo).** El color del semáforo y sus reglas son de 03 [03, semáforo de confianza], con las claves `semaforo_*` de 00 §8.2; Abasto no debe calcular otro semáforo en 02.
  4. **CA4 (ubicuo).** Ejemplo que debe cumplir una prueba: fotos de lunes a sábado con stock −2 en las siete últimas fechas hábiles con foto dan `dias_negativo_consecutivos` = 7; si la última foto trae stock 0, el valor vuelve a 0.
- **Fuentes:** [ESP Motor] (semáforo de confianza); [EXP §9.1]; [EXP §9.3] (marcar y contar los días consecutivos en negativo); [EXP §2.10 Paso 0].
- **Relacionados:** RF-DAT-015, RF-DAT-121; contrato C1.

#### RF-DAT-121 · Pantalla de salud de datos

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** un tablero con todo lo que conviene arreglar en los datos, ordenado por lo que más afecta la sugerencia, con el enlace para arreglar cada cosa.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La pantalla `/datos/salud` debe mostrar: la frescura por sucursal (RF-DAT-091); las cargas en cuarentena y en espera de mapeo; el resumen del semáforo de la corrida vigente (productos en verde, amarillo y rojo por sucursal, con sus motivos principales, desde C2); y estas listas con su cantidad y enlace a la acción: unidad dudosa, stock negativo (con días seguidos), activos sin costo, activos sin proveedor, códigos similares, OC externas ausentes, tipos de documento sin clasificar, sucursales sin región e historia faltante por sucursal.
  2. **CA2 (ubicuo).** Cada lista debe permitir la acción que corresponde sin salir del flujo: confirmar la unidad, editar el producto, clasificar el documento, ir a la carga o ir a la OC.
  3. **CA3 (por estado).** Mientras el usuario sea Encargado, la pantalla debe mostrar solo sus sucursales y las acciones que su rol permite.
  4. **CA4 (ubicuo).** La pantalla no debe mostrar RUT de clientes ni otros datos personales.
- **Fuentes:** [EXP §8.10] (salud de datos como indicador previo); [EXP §9.1]; [PIF §3 puntos 7 y 8] (mostrar lo que no se puede calcular, con el motivo).
- **Relacionados:** 04 (insignia de salud de datos del tablero); 05 (Abastin la usa como contexto).

### 3.14 Retención de datos

#### RF-DAT-130 · Retención de hechos y archivos

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** Abasto guarda los datos que necesita el cálculo y la comparación con el año anterior, y borra lo que ya no sirve: los archivos originales y los hechos más antiguos, con las claves de 06 RF-SEG-031 (00 §8.7) [PROPUESTA]. Menos datos guardados es menos riesgo para la pyme.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando comienza cada mes, el trabajador debe borrar las ventas, fotos de stock y comprometido con fecha anterior al primer día del mes que está `retencion_hechos_meses` meses antes del mes actual, y recortar `carga_cobertura` a esa fecha.
  2. **CA2 (por evento).** Cuando el archivo original de una carga aceptada o reemplazada cumple `retencion_archivo_original_dias_corridos` días corridos desde su subida, o el de una carga rechazada o descartada cumple `retencion_archivo_rechazado_dias_corridos`, el trabajador debe borrarlo del almacenamiento junto con su reporte de errores, conservar las filas de `carga_error` con `valor` vaciado y conservar el registro `carga_archivo` con sus conteos por código.
  3. **CA3 (por evento).** Cuando una carga lleva `retencion_hechos_reemplazados_dias_corridos` días corridos en `reemplazada`, el trabajador debe borrar sus filas de hechos, que ya no están vigentes.
  4. **CA4 (ubicuo).** Abasto debe conservar mientras exista la empresa: maestros (también los eliminados lógicamente), OC, recepciones, mapeos de columnas y de documentos, alias, calendario, días especiales y registros de carga.
  5. **CA5 (ubicuo).** Abasto debe informar la retención en las instrucciones de las plantillas y en la política de privacidad (06 RF-SEG-026), con los valores vigentes de las claves: "Guardamos tus ventas y fotos de stock de los últimos {retencion_hechos_meses} meses, y tus archivos originales por {retencion_archivo_original_dias_corridos} días ({retencion_archivo_rechazado_dias_corridos} días si el archivo se rechazó)".
  6. **CA6 (no deseado).** Si un borrado falla, entonces el trabajador debe reintentarlo según 06, registrarlo en el monitoreo y no dejar una carga con sus filas borradas a medias.
  7. **CA7 (ubicuo).** Un cambio de plan (de Gratis a Pago o al revés) no debe borrar ni alterar ningún dato de este capítulo.
- **Fuentes:** [ESP Arquitectura] (Ley 21.719; respaldos; borrado de la empresa a pedido); [LEY 21.719]; [PMD §6.4] y [A:config.py:96-99] (el prototipo retenía 60 días de historia del sugerido); [EXP §2.10 Paso 3] (estacionalidad con 2 años); [EXP §8.12 punto 4] (comparar con los mismos meses del año anterior).
- **Relacionados:** claves `retencion_hechos_meses`, `retencion_archivo_original_dias_corridos`, `retencion_archivo_rechazado_dias_corridos` y `retencion_hechos_reemplazados_dias_corridos` (06 RF-SEG-031, 00 §8.7); 01 y 06 (borrado de la empresa).

#### RF-DAT-131 · Descarga del archivo original

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** mientras se guarda, quien puede ver una carga puede bajar el archivo tal como lo subió, para revisarlo o corregirlo. Solo se ofrece un archivo que pasó los controles de seguridad, para que un libro dañino subido por un usuario no llegue abierto al equipo de otro.
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras el archivo original esté guardado, el detalle de la carga debe ofrecer su descarga a quien puede ver la carga (RF-DAT-047.CA3), solo si el archivo pasó los controles de RF-DAT-032.CA1 y CA7, y siempre como archivo para guardar, nunca para abrirse en el navegador (`Content-Disposition: attachment`; técnica en 06).
  2. **CA2 (por estado).** Mientras el archivo ya esté borrado, el detalle debe decir "El archivo original se borró el {fecha}: lo guardamos {n} días".
  3. **CA3 (por evento).** Cuando el super-admin descarga un archivo con acceso de soporte, Abasto debe registrarlo en `auditoria` con su `acceso_soporte_id`.
  4. **CA4 (no deseado).** Si la carga se rechazó con `ARCHIVO_SOSPECHOSO`, entonces Abasto no debe ofrecer ni entregar el original, la API debe negar su descarga y el detalle debe decir "No ofrecemos la descarga de este archivo porque no pasó los controles de seguridad". Un archivo rechazado en la subida (clase S de §3.6.1) nunca se guarda, así que no tiene descarga.
- **Fuentes:** [ESP Roles] (acceso de soporte registrado); [ESP Arquitectura] (almacenamiento privado de archivos); RF-SEG-015 (controles de la subida y la lectura).
- **Relacionados:** RF-DAT-032, RF-DAT-130; RF-ARQ-009 y RF-SEG-016 (descarga por URL firmada).

### 3.15 Permisos

#### RF-DAT-140 · Permisos de datos por rol

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** detalle, para este capítulo, de la matriz de 00 §9. El Encargado sube y ve solo lo de sus sucursales; la configuración que cambia el cálculo es del Administrador; el super-admin solo actúa con acceso de soporte.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe aplicar esta tabla ("Soporte" = super-admin con acceso de soporte vigente; "Soporte LE" = con alcance `lectura_escritura`):

     | Acción | Super-admin | Administrador | Comprador | Encargado de sucursal |
     |---|---|---|---|---|
     | Subir ventas, stock y comprometido | Soporte LE | Sí | Sí | Solo filas de sus sucursales |
     | Subir recepciones | Soporte LE | Sí | Sí | Solo de sus sucursales de destino |
     | Subir OC hechas fuera de Abasto | Soporte LE | Sí | Sí | No |
     | Subir productos y condiciones de compra | Soporte LE | Sí | Sí | No |
     | Subir proveedores | Soporte LE | Sí | No [PROPUESTA] | No |
     | Confirmar el mapeo de columnas | Soporte LE | Sí | Sí | Solo de cargas que subió |
     | Asignar alias de sucursal al confirmar | Soporte LE | Sí | Sí | Solo hacia sus sucursales o "ignorar" |
     | Clasificar tipos de documento y estados de OC al confirmar | Soporte LE | Sí | Sí | No |
     | Liberar una carga en cuarentena | No | Sí | Sí, salvo `REMITENTE_NUEVO` [E2] [PROPUESTA: 00 §11 punto 20] | No |
     | Descartar una carga | No | Sí | Sí [PROPUESTA: 00 §11 punto 20] | Solo las que subió |
     | Ver cargas, errores y descargar el original (RF-DAT-131) | Soporte | Todas | Todas | Las que subió y las que cubren solo sus sucursales |
     | Editar datos de productos (descripción, familia, marca, unidad, fraccionable, importado, vida útil, costo, precio, proveedor principal); confirmar unidad | Soporte LE | Sí | Sí [PROPUESTA] | No (ve) |
     | Editar marcas del dueño (crítico, estado del ciclo de vida, temporada, kit), corte de historia y equivalencias | Soporte LE | Sí | Ve y propone (RF-DAT-011.CA7) | No (ve) |
     | Editar condiciones de compra producto × proveedor | Soporte LE | Sí | Sí [PROPUESTA] | No (ve) |
     | Editar proveedores y sus días de pedido | Soporte LE | Sí | Ve | No |
     | Editar calendario y días especiales | Soporte LE | Sí | Ve | Ve sus sucursales |
     | Editar mapeo de documentos y empresas relacionadas | Soporte LE | Sí | Ve | No |
     | Marcar y quitar ventas especiales | Soporte LE | Sí | Sí | Ve sus sucursales |
     | Cambiar la fuente del comprometido | Soporte LE | Sí | Ve | No |
     | Editar rutas de traslado (Pago) | Soporte LE | Sí | Ve | No |
     | Editar mapeos guardados y borrar alias | Soporte LE | Sí | Editar mapeos; no borrar alias | No |
     | Mantener feriados de Chile y alias de columnas | Sí (plataforma) | Ve feriados | Ve feriados | Ve feriados |
     | Ver salud de datos | Resumen en el panel (01) | Sí | Sí | Sus sucursales |

  2. **CA2 (no deseado).** Si un usuario intenta una acción que su rol no permite, entonces la API debe rechazarla y Abasto debe mostrar "No tienes permiso para {acción}. Pídeselo a un Administrador", y la pantalla no debe ofrecer esa acción.
  3. **CA3 (ubicuo).** Toda acción del super-admin con acceso de soporte debe quedar en `auditoria` con su `acceso_soporte_id` (06).
  4. **CA4 (ubicuo).** Abasto debe fijar la empresa, el rol y las sucursales permitidas desde la sesión (C7), nunca desde la ruta, el cuerpo o el archivo.
- **Fuentes:** 00 §9; [ESP Roles]; [ESP Planes] (integraciones en la llamada con acceso de soporte autorizado).
- **Relacionados:** 01 (detalle de roles); contrato C7.

### 3.16 Mapa de pantallas del capítulo

Las rutas son las que ve el usuario [PROPUESTA]; todas viven bajo la sección "Datos", salvo las de plataforma. El diseño visual no se fija aquí.

| Ruta | Contenido | Acciones | Quién la ve | Requisitos |
|---|---|---|---|---|
| `/datos/carga-del-dia` | Por sucursal, lo esperado para el último día hábil y su estado; estado del cálculo | Soltar varios archivos; elegir fecha de la foto; ir al detalle | Administrador, Comprador, Encargado (sus sucursales) | RF-DAT-090 |
| `/datos/carga-inicial` | Pasos, franja de 24 meses por sucursal, stock, documentos, comprometido, opcionales | Subir por paso; bajar plantillas | Administrador, Comprador, Encargado (ventas y stock de sus sucursales) | RF-DAT-080, RF-DAT-081 |
| `/datos/cargas` | Lista de cargas con filtros; mapeos guardados | Ver detalle; editar un mapeo | Según RF-DAT-140 | RF-DAT-047, RF-DAT-046 |
| `/datos/cargas/{id}` | Estado, resumen, errores agrupados, advertencias, cuarentena, mapeo usado | Liberar, descartar, descargar errores y original | Según RF-DAT-140 | RF-DAT-047, RF-DAT-056, RF-DAT-066, RF-DAT-131 |
| `/datos/cargas/{id}/mapeo` | Columnas, muestras, campos, formatos, vista previa, valores por asignar | Asignar, confirmar, descartar | Quien subió, Administrador, Comprador | RF-DAT-044, RF-DAT-045 |
| `/datos/plantillas` | Plantillas por tipo, con su explicación | Descargar .xlsx o .csv | Todos los roles de la empresa | RF-DAT-031 |
| `/datos/productos` y `/datos/productos/{id}` | Lista con filtros; ficha con condiciones de compra, equivalencias, unidad y cobertura | Editar datos y confirmar unidad (Administrador, Comprador); editar marcas del dueño, corte de historia y equivalencias (Administrador); proponer esos cambios (Comprador); eliminar | Administrador, Comprador; Encargado solo ve | RF-DAT-010 a RF-DAT-016 |
| `/datos/proveedores` y `/datos/proveedores/{id}` | Lista; ficha con condiciones, días de pedido por sucursal, productos y fuente del plazo | Editar (Administrador) | Administrador, Comprador | RF-DAT-013, RF-DAT-017 |
| `/datos/calendario` | Días de atención, feriados que aplican, días especiales y días hábiles por mes | Editar (Administrador) | Administrador, Comprador; Encargado sus sucursales | RF-DAT-020 a RF-DAT-022 |
| `/datos/documentos` | Tipos de documento con su efecto; empresas relacionadas | Cambiar efecto, agregar RUT (Administrador) | Administrador, Comprador | RF-DAT-100, RF-DAT-102 |
| `/datos/ventas-especiales` | Candidatas y ventas marcadas | Marcar, quitar marca | Administrador, Comprador; Encargado solo ve | RF-DAT-103 |
| `/datos/ajustes` | Fuente del comprometido; enlaces a calendario, documentos y alias de sucursales | Editar (Administrador) | Administrador, Comprador | RF-DAT-110, RF-DAT-019.CA7 |
| `/datos/salud` | Frescura, cargas pendientes, semáforo, listas por arreglar | Ir a cada acción | Administrador, Comprador; Encargado sus sucursales | RF-DAT-121 |
| `/datos/rutas-traslado` | Rutas con plazo, días de despacho y costos (solo Pago) | Editar (Administrador) | Administrador, Comprador | RF-DAT-018 |
| `/plataforma/feriados` | Feriados por año y tipo | Crear, editar, borrar, importar CSV | Super-admin | RF-DAT-021 |
| `/plataforma/alias-columnas` | Alias por tipo y campo | Agregar, quitar | Super-admin | RF-DAT-042.CA5 |

---

## 4. Requisitos no funcionales propios

#### RNF-DAT-001 · Lectura determinista

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el mismo archivo con el mismo mapeo y los mismos maestros da siempre las mismas filas, los mismos errores y las mismas advertencias, para que una prueba o una revisión de soporte reproduzca lo que vio la pyme.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Una batería de archivos de referencia por tipo (al menos uno válido, uno con cada código de error de §3.6.1 y uno con cada motivo de cuarentena) debe dar, en cada ejecución de pruebas, exactamente la misma lista ordenada de filas guardadas, errores y motivos.
  2. **CA2 (ubicuo).** La lectura no debe depender de la zona horaria ni del idioma del servidor.
- **Fuentes:** [ESP Arquitectura] (pruebas automáticas); [ESP Motor] (cada corrección tiene su prueba).

#### RNF-DAT-002 · Ninguna fila sin contar

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** toda fila leída queda contada como válida, con error u omitida con su causa.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Toda prueba de carga debe comprobar que filas totales = válidas + con error + omitidas, y que cada omitida tiene un código de clase O.
- **Fuentes:** [EXP §1 punto 12]; [A:services/ventas_loader.py:65-93].

#### RNF-DAT-003 · Recarga sin duplicar

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** subir dos veces lo mismo no duplica nada.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Para cada tipo, una prueba debe subir el mismo archivo dos veces con las mismas elecciones y comprobar que los datos vigentes, las OC y las recepciones quedan iguales que tras la primera subida.
- **Fuentes:** [EXP §9.2] (archivo repetido); RF-DAT-061, RF-DAT-070, RF-DAT-071, RF-DAT-073, RF-DAT-074.

#### RNF-DAT-004 · Códigos intactos

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** los códigos se guardan exactamente como la pyme los tiene.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Una prueba debe comprobar, en .xlsx y en .csv, que "00123", un EAN-13 escrito como texto, "AB-12/3" y "  X1  " se guardan como "00123", el mismo EAN, "AB-12/3" y "X1".
- **Fuentes:** [EXP §9.2]; RF-DAT-051.

#### RNF-DAT-005 · Mensajes completos en español de Chile

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** todo código de carga tiene su mensaje para el usuario.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Una prueba debe fallar si algún código que Abasto puede registrar no tiene mensaje en el catálogo de §3.6.1, o si un mensaje usa "usted".
- **Fuentes:** 00 §3.7.

---

## 5. Datos que usa y produce

### 5.1 Entidades canónicas (00 §5)

| Entidad | Rol en este capítulo |
|---|---|
| `producto`, `producto_equivalencia`, `proveedor`, `producto_proveedor`, `calendario`, `feriado`, `dia_especial`, `dia_pedido_proveedor`, `ruta_traslado` | Dueño (maestros) |
| `carga_archivo`, `carga_error`, `mapeo_columnas`, `mapeo_documento`, `foto_stock`, `venta`, `comprometido` | Dueño (datos y cargas) |
| `orden_compra`, `orden_compra_linea`, `recepcion`, `recepcion_linea` | Crea OC externas y recepciones por carga (dueño: 04) |
| `empresa`, `sucursal`, `usuario`, `membresia`, `membresia_sucursal`, `plan`, `plan_asignado`, `acceso_soporte` | Lee (dueño: 01) |
| `notificacion`, `alerta_plataforma`, `configuracion_plataforma` | Emite eventos y alertas; guarda `alias_columnas` y claves de plataforma (dueño: 01) |
| `auditoria` | Registra sus acciones (mecanismo: 06) |
| `configuracion_motor` | Guarda las claves de nivel E de este capítulo (dueño: 03) |
| `corrida_motor`, `resultado_motor` | Lee estado y semáforo para la carga del día y Salud de datos (dueño: 03) |
| `propuesta`, `consumo_ia` | Recibe propuestas sobre sus entidades; registra consumo del mapeo (dueño: 05) |

### 5.2 Entidades nuevas

| Entidad | Propósito | Campos clave | empresa_id | Dueño |
|---|---|---|---|---|
| `carga_cobertura` | Sucursales y días que cubre cada carga de hechos; base de la vigencia | `carga_id`, `sucursal_id`, `fecha_desde`, `fecha_hasta` | Sí | 02 |
| `sucursal_alias` | Texto de los archivos que se resuelve a una sucursal o se ignora | `texto_origen` (normalizado), `sucursal_id` (nulo = ignorar) | Sí | 02 |
| `cliente_relacionado` | Empresa propia o relacionada cuyas ventas no son demanda | `cliente_ref` (seudónimo), `etiqueta`, `rut_enmascarado` | Sí | 02 |

### 5.3 Campos nuevos en entidades canónicas

| Entidad | Campo | Significado | Dueño de la entidad |
|---|---|---|---|
| `producto` | `es_fraccionable` | Se vende en fracciones (metro, kilo) | 02 |
| `producto` | `estado_unidad`, `senales_unidad`, `unidad_confirmada_por`, `unidad_confirmada_en` | RF-DAT-015 | 02 |
| `producto` | `es_kit_virtual` | Kit que se arma al vender; no se compra | 02 |
| `producto` | `vida_util_dias_corridos` | Dato para 03; lógica completa en E4 | 02 |
| `producto` | `historia_desde` | Corte de historia por código reutilizado | 02 |
| `producto` | `origen_alta` (`maestro`, `archivo`, `pantalla`) | Cómo se creó | 02 |
| `producto` | `codigo_normalizado`, `codigo_barras`, `venta_mensual_esperada` [u/mes] | RF-DAT-010.CA7 | 02 |
| `proveedor` | `entrega_solo_en_central`, `es_pedido_agrupado` | RF-DAT-013.CA8 | 02 |
| `calendario` | `abre_feriados` | Abre los feriados no irrenunciables | 02 |
| `feriado` | `comuna` | Feriado regional de algunas comunas | 02 |
| `carga_archivo` | `envio_id`, `fecha_desde`, `fecha_hasta`, `es_foto_completa`, `filas_omitidas`, `liberada_por`, `liberada_en`, `motivo_liberacion`; `motivo_cuarentena` pasa a ser lista de códigos | RF-DAT-040, RF-DAT-066, RF-DAT-075 | 02 |
| `mapeo_columnas` | `hoja`, `fila_encabezado`, `separador`, `formato_numero`, `formato_fecha`, `montos_con_iva`, `tipo_stock`, `cantidades_en_unidades_compra`, `valores` (estados de OC) | RF-DAT-041, RF-DAT-044, RF-DAT-045 | 02 |
| `foto_stock` | `tipo_stock` (`fisico`, `disponible`), `stock_consignacion` | RF-DAT-071, RF-DAT-110 | 02 |
| `venta` | `granularidad` (`documento`, `dia`, `mes`), `codigo_referencia_nc`; `cliente_ref` guarda un seudónimo | RF-DAT-082, RF-DAT-101, RF-DAT-104 | 02 |
| `recepcion` | `es_fecha_de_carga` | La fecha no es real; no sirve para medir el plazo | 04 |
| `orden_compra` | `numero_externo` | N° de la OC en el sistema de la pyme | 04 |
| `sucursal` | `region_codigo` (ISO 3166-2:CL, 00 §5.1), `comuna`, `fecha_apertura` | Feriados regionales e historia mínima | 01 |

### 5.4 Claves de configuración nuevas (alta pedida en 00 §8.3)

| Clave | Qué controla | Valor por defecto | Unidad | Dónde | Fuente |
|---|---|---|---|---|---|
| `alias_columnas` | Alias de encabezados por tipo y campo | §3.4.2 | — | P | [PIF §4 punto 5] |
| `carga_filas_escaneo_encabezado` | Filas revisadas para hallar los títulos | 40 | filas | P | [B:motor/lectores_excel.py:33] |
| `mapeo_muestra_valores` | Valores de muestra por columna (pantalla y Abastin) | 5 [PROPUESTA] | valores | P | — |
| `mapeo_vista_previa_filas` | Filas de la vista previa | 20 [PROPUESTA] | filas | P | — |
| `carga_errores_max_guardados` | Errores y advertencias por fila guardados por carga | 10.000 [PROPUESTA] | registros | P | — |
| `carga_errores_ejemplos_por_codigo` | Ejemplos mostrados por código | 20 [PROPUESTA] | filas | P | — |
| `codigo_largo_max` | Largo máximo de un código | 64 [PROPUESTA] | caracteres | P | — |
| `unidad_margen_min`, `unidad_margen_max` | Margen implícito absurdo (precio / costo) | 0,8 y 10 | — | E | [EXP §9.5] |
| `unidad_textos_sospechosos` | Textos de empaque en la descripción | "x" seguida de un número, CJ, PACK, ROLLO, SACO | — | P | [EXP §9.5] |
| `documento_palabras_efecto` | Palabras que proponen el efecto de un tipo de documento | RF-DAT-045.CA2 [PROPUESTA] | — | P | — |
| `comprometido_fuente` | Cómo llega el comprometido | `sin_declarar` | — | E | [EXP §9.4]; [EXP §11 pregunta 10] |
| `oc_duplicada_ventana_dias_habiles` | Ventana para sospechar una OC externa duplicada | 3 [PROPUESTA] | días hábiles | E | — |
| `retencion_hechos_meses` | Meses de ventas, stock y comprometido que se guardan. El valor es el de 06 RF-SEG-031 y 00 §8.7; este capítulo no lo repite | 06 RF-SEG-031 | meses | P | 06 RF-SEG-031 |
| `retencion_archivo_original_dias_corridos`, `retencion_archivo_rechazado_dias_corridos`, `retencion_hechos_reemplazados_dias_corridos` | Conservación del archivo original (aceptado o rechazado) y de los hechos de una carga reemplazada. Los valores son los de 06 RF-SEG-031 y 00 §8.7; este capítulo no los repite | 06 RF-SEG-031 | días corridos | P | [LEY 21.719] |
| `feriados_anticipacion_dias_corridos` | Anticipación de la alerta de feriados del año siguiente | 60 [PROPUESTA] | días corridos | P | — |
| `aviso_datos_antiguos_hora` | Hora del aviso diario de datos antiguos | 11:00 [PROPUESTA] | hora America/Santiago | P | — |
| `conector_fallas_seguidas_alerta` [E2] | Fallas seguidas de un conector antes de alertar | 2 [PROPUESTA] | ejecuciones | P | — |
| `empaque_saltos_min`, `empaque_ventana_dias_corridos` [E4] | Subidas de stock en múltiplos exactos para proponer un factor (solo si el fundador aprueba RF-DAT-211) | 3 y 90 [PROPUESTA] | subidas; días corridos | E | [EXP §9.5] |

### 5.5 Tipos de propuesta sobre entidades de este capítulo (contrato C4)

Aplicar una propuesta llama a la misma operación que haría la persona, con su rol (00 §6.8).

| Tipo | Cambia | La resuelve | Origen típico |
|---|---|---|---|
| `producto.marcas` | Estado del ciclo de vida, crítico, de temporada, kit virtual | Administrador | Abastin (preguntas 16 a 19 de [EXP §11]); motor (estacional detectado); Comprador ("Proponer cambio", RF-DAT-011.CA7) |
| `producto.unidad` | Confirma la unidad o corrige unidad base, factor o fraccionable | Administrador, Comprador | Abastin, ante una unidad dudosa |
| `producto.historia_desde` | Corte de historia | Administrador | Comprador (RF-DAT-011.CA7) |
| `producto_equivalencia.crear` | Nueva equivalencia | Administrador | Motor (candidato de reemplazo); Comprador (RF-DAT-011.CA7) |
| `producto_proveedor.condiciones` | Unidad de compra, factor, MOQ, múltiplo | Administrador, Comprador | Abastin (pregunta 26) |
| `proveedor.condiciones` | Monto mínimo, flete, plazo declarado, forma de tomar pedidos, `es_pedido_agrupado`, `entrega_solo_en_central` | Administrador | Abastin (preguntas 24 y 25; OB10; aviso `proveedor.plazo_mayor`) |
| `dia_pedido_proveedor.guardar` | Días de pedido, hora de corte, días de reparto | Administrador | Abastin (pregunta 23) |
| `calendario.guardar`, `dia_especial.crear` | Días de atención, feriados, cierres | Administrador | Abastin (pregunta 3) |
| `mapeo_documento.guardar`, `cliente_relacionado.crear` | Efecto de un tipo; empresa relacionada | Administrador | Abastin (pregunta 12) |
| `venta.marcar_especial` | Marca de venta especial | Administrador, Comprador | Motor (candidata) |
| `configuracion_motor.crear_version` (clave `comprometido_fuente`; tipo de 03, antes `empresa.comprometido_fuente`) | Fuente del comprometido | Administrador | Abastin (pregunta 10, OB08) |
| `mapeo_columnas.confirmar` | Mapeo de columnas de una carga en `esperando_mapeo` | Quien subió, Administrador, Comprador | Abastin (herramienta P02, 05 RF-ABA-020) |
| `ruta_traslado.guardar` | Plazo, días de despacho y costos (Pago) | Administrador | Abastin (pregunta 45) |

---

## 6. Interfaces

### 6.1 Lo que este capítulo publica

| Para | Qué | Detalle |
|---|---|---|
| 03 | **C1 Datos aceptados** | Solo de cargas `aceptada` (nunca rechazadas, en cuarentena, en espera de mapeo, descartadas ni las filas no vigentes de una reemplazada): ventas vigentes por sucursal × día con efecto de documento, granularidad, `cliente_ref` seudonimizado, `documento_referencia` con la fecha de la venta referida si se encontró, `codigo_referencia_nc` y `es_venta_especial`; cobertura de ventas por sucursal (días "sin datos" ≠ 0); fotos de stock vigentes por sucursal × fecha con `tipo_stock`, consignación y días "sin foto"; comprometido vigente y si hay dato; OC y recepciones externas (en las entidades de 04, con `es_fecha_de_carga`); maestros vigentes a la fecha de datos; seudónimos de empresas relacionadas; señales de RF-DAT-120 |
| 03, 04 | Calendario | `es_dia_habil`, `dias_habiles_mes`, `dias_habiles_entre` (RF-DAT-023), y si un año no tiene feriados cargados |
| 01, 04, 05 | Frescura | RF-DAT-091 por sucursal y tipo; instante de la última carga aceptada de la empresa |
| 01 | Uso y estado de cargas | Productos no eliminados con su `origen_alta` (01 aplica su regla de conteo); cargas por estado en los últimos 30 días corridos para el panel del fundador (solo conteos, sin datos comerciales) |
| 05, 07 | Catálogo | Tipos, campos, encabezados, alias, formatos (§3.4) y códigos con sus mensajes (§3.6.1); 07 los usa en el formato único del error por fila |
| 05 | Propuestas | Tipos de §5.5 |
| 01, 06 | Eventos | §7.2 |

### 6.2 Lo que este capítulo consume

| De | Qué |
|---|---|
| 01 | Sucursales (`codigo`, `nombre`, `rol`, `vende_al_publico`, `activa`, y los campos `region_codigo`, `comuna`, `fecha_apertura`); membresías y sucursales del Encargado; contrato C6 (`limite_productos`, `red_multisucursal`, `conectores` [E2]); estados de la empresa; mecanismo de avisos; regla de conteo de productos; solicitud de plan de pago |
| 03 | Tabla de disparos de corridas (RF-MOT-002); [03, semáforo de confianza]; [03, posición de inventario]; [03, depuración de la demanda] (aplica los efectos de RF-DAT-100 y RF-DAT-101, excluye relacionadas y ventas especiales); [03, explicación] (año sin feriados); bandera `COMPROMETIDO_SIN_DATO`; candidatas de venta especial, reemplazo, estacional y código reutilizado; estado de la corrida para la carga del día |
| 04 | Ciclo de la OC (00 §6.1); acciones registrar recepción, cerrar con faltante y anular; RF-COM-020; campo "N° de esta OC en tu sistema" al enviar una OC (`orden_compra.numero_externo`) |
| 05 | [05, herramienta de propuesta de mapeo]; [05, herramientas de lectura] (explicar errores); mecanismo de propuestas (C4); consumo y tope de IA |
| 06 | Almacenamiento privado; cola y trabajador; reintentos técnicos; límite de tiempo de la llamada a la IA; monitoreo; mecanismo de auditoría; clave `CLIENTE_REF_CLAVE_HMAC` del ambiente para el seudónimo (RF-SEG-014); control de tipo, macros y vínculos en el paso `leer` (RF-SEG-015.CA4); claves de retención (RF-SEG-031); borrado de la empresa y respaldos; capacidad y tiempos (filas por archivo, duración de la validación) |
| 07 | Modelo físico, rutas de la API, formato único de error, paginación |

### 6.3 Pedidos de conciliación a 00 y a otros capítulos

Estado al 01-11-2026: todos estos pedidos quedaron resueltos en la conciliación del editor jefe (00 versión 2 y capítulos 03 a 07). La lista se conserva como registro.

1. Alta en 00 §5 de las entidades de §5.2 y de los campos de §5.3 (los de `sucursal` los decide 01; los de `orden_compra` y `recepcion`, 04).
2. Alta en 00 §8.3 de las claves de §5.4.
3. Alta en 00 §10.3 de los eventos `carga.inicial_completa` y `datos.antiguos`, y del tipo de alerta `feriados_faltantes` en `alerta_plataforma`.
4. 00 §6.3, transición `validando → en_cuarentena`: además de parcial, repetido, sucursal faltante y caída brusca, este capítulo agrega `STOCK_SIN_CAMBIOS`, `CODIGO_SIN_CEROS`, `VALORES_SIN_MAPEO`, `OC_POSIBLE_DUPLICADA` y `LIMITE_PRODUCTOS` (todas son "válida fila por fila, pero hay que decidir antes de usarla").
5. 00 §6.3 y §6.4: `carga.aceptada` se emite por cada carga, pero la corrida se pide una vez por envío y no se pide mientras la carga inicial esté incompleta (RF-DAT-076). Pedido a 03.
6. 00 §8.2, `historia_minima_meses`: nivel E, pero el Administrador no puede bajarla de 12; solo el super-admin (RF-DAT-081.CA5).
7. 00 §8.3, `aviso_datos_antiguos_dias_habiles`: este capítulo la aplica como "atrasado si faltan ≥ 1 día hábil" (RF-DAT-091.CA2).
8. 03 debe usar `es_fecha_de_carga`, `RECEPCION_NO_POSTERIOR_A_OC` y `historia_desde` al medir plazos y depurar la demanda.
9. 00 §9: agregar la fila "Editar productos y marcas del dueño": Super-admin, con acceso de lectura y escritura; Administrador, sí; Comprador, datos del producto y condiciones de compra sí, marcas del dueño (crítico, estado del ciclo de vida, temporada, kit), corte de historia y equivalencias solo ver y proponer; Encargado, ver (RF-DAT-011, RF-DAT-140).
10. 00 §5.5, `propuesta.origen`: agregar `usuario` para el "Proponer cambio" del Comprador (RF-DAT-011.CA7); 05 lo acepta en su mecanismo. 05 debe dirigir al Administrador las propuestas `producto.marcas`, `producto.historia_desde` y `producto_equivalencia.crear`, y 03 sus propuestas `producto_estacional` y `reemplazo_codigo`. Además, 05 §3.6 llama `marca_producto`, `proveedor` y `calendario` a los tipos que §5.5 llama `producto.marcas`, `proveedor.condiciones` y `dia_pedido_proveedor.guardar`, y `calendario.guardar` y `dia_especial.crear`: el editor jefe debe fijar un solo nombre por tipo en 00 (C4 deja los tipos al dueño de la entidad) y el otro capítulo lo cambia. En los dos, `producto.marcas` lo resuelve solo el Administrador.
11. 00 §6.3: agregar la transición `recibida → rechazada` (sistema) para los errores de archivo que se detectan antes del mapeo (`ARCHIVO_ILEGIBLE`, `ARCHIVO_SOSPECHOSO`); y anotar que una carga con `REMITENTE_NUEVO` [E2] solo la libera un Administrador.
12. 06 RF-SEG-015.CA4: usar la lista de formatos de RF-DAT-032.CA1 (.xlsx, .xlsm, .xls, .csv, .txt, con .txt reconocido como el CSV) y sus códigos: `TIPO_ARCHIVO_NO_PERMITIDO` solo para otro formato o un contenido que no calza con la extensión; `ARCHIVO_DEMASIADO_GRANDE`; `ARCHIVO_CON_MACROS` (no `TIPO_ARCHIVO_NO_PERMITIDO`) para `xl/vbaProject.bin`, `xl/macrosheets/`, `xl/dialogsheets/` y, en .xls, los flujos `_VBA_PROJECT_CUR` o `Macros` y las hojas de macros de Excel 4.0; y `ARCHIVO_CON_VINCULOS` para `xl/externalLinks/`, referencias externas en .xls, `xl/connections.xml` y `xl/queryTables/`. RF-SEG-015.CA6: rechazar con `ARCHIVO_SOSPECHOSO` también al superar un límite de celdas, o avisar a 02 para quitar "celdas" de RF-DAT-032.CA7. Servir el original con `Content-Disposition: attachment` y negar la descarga de una carga rechazada con `ARCHIVO_SOSPECHOSO` (RF-DAT-131). 06 RF-ARQ-101.CA2: exigir la prueba DMARC de RF-DAT-200.CA2 y no crear cargas de un correo que no la pasa.
13. 07: `carga_archivo.formato` y la ruta del original de RF-BD-024 deben admitir `xls` y `txt`; el `conector` por correo guarda por remitente `correo`, `agregado_por`, `agregado_en` y `verificado_en` (instante en que un Administrador liberó su primera carga; nulo mientras no la libere) (RF-DAT-200.CA1, CA5).
14. 00 §10.3: alta del evento `conector.correo_rechazado` [E2].
15. 08: RF-DAT-210 y RF-DAT-211 llevan Etapa 4 pero son [PROPUESTA] fuera de la lista del fundador (§11 pregunta 10); 08 no debe ponerlos en el alcance de la etapa 4 mientras el fundador no los pida.

---

## 7. Auditoría y avisos

### 7.1 Acciones auditadas

Todas con actor, instante, valor anterior y nuevo, y `acceso_soporte_id` si la hizo el super-admin con acceso de soporte.

| Acción | Requisito |
|---|---|
| Confirmar un mapeo de columnas; editar un mapeo guardado | RF-DAT-044.CA7, RF-DAT-046.CA5 |
| Crear o borrar un alias de sucursal; clasificar un tipo de documento o un estado de OC | RF-DAT-045.CA6, RF-DAT-019.CA7 |
| Liberar o descartar una carga | RF-DAT-066.CA3, CA4 |
| Cambiar estado, crítico, temporada, kit, fraccionable, historia o proveedor principal de un producto; confirmar unidad; proponer un cambio de marcas (Comprador) | RF-DAT-011.CA5, CA7; RF-DAT-015.CA6 |
| Crear o eliminar una equivalencia | RF-DAT-012.CA2, CA7 |
| Agregar o quitar un remitente autorizado del conector por correo; liberar la primera carga de un remitente nuevo [E2] | RF-DAT-200.CA1, CA5 |
| Cambiar condiciones de compra (cada versión) | RF-DAT-014.CA3 |
| Cambiar condiciones o días de pedido de un proveedor | RF-DAT-013, RF-DAT-017.CA7 |
| Cambiar calendario o días especiales | RF-DAT-020.CA6, RF-DAT-022.CA4 |
| Cambiar feriados o alias de columnas (acción de plataforma) | RF-DAT-021.CA6, RF-DAT-042.CA5 |
| Cambiar rutas de traslado | RF-DAT-018.CA6 |
| Cambiar el efecto de un tipo de documento o la lista de empresas relacionadas | RF-DAT-100.CA5, RF-DAT-102.CA5 |
| Marcar o quitar una venta especial | RF-DAT-103.CA3, CA4 |
| Cambiar la fuente del comprometido | RF-DAT-110.CA5 |
| Fijar `historia_minima_meses` bajo 12 (super-admin) | RF-DAT-081.CA5 |
| Descargar un archivo original con acceso de soporte | RF-DAT-131.CA3 |

La subida misma queda registrada en `carga_archivo` (quién, cuándo, archivo y hash) y no se duplica en `auditoria`.

### 7.2 Eventos que emite

| Evento | Nuevo | Cuándo | Avisa a |
|---|---|---|---|
| `carga.aceptada` | No | Carga aceptada (RF-DAT-040.CA8, RF-DAT-066.CA3) | Quien subió |
| `carga.rechazada` | No | Carga rechazada (RF-DAT-050.CA2) | Quien subió |
| `carga.en_cuarentena` | No | Carga en cuarentena (§3.7) | Quien subió, Administradores, Compradores |
| `carga.inicial_completa` | Sí | Se completa la carga inicial (RF-DAT-080.CA4) | Administradores |
| `datos.antiguos` | Sí | A la hora del aviso, sucursal atrasada (RF-DAT-092.CA1) | Administradores, Compradores, Encargados de la sucursal |
| Alerta `feriados_faltantes` | Sí | Faltan feriados del año siguiente (RF-DAT-021.CA4) | Super-admin |
| `carga.esperando_mapeo` | Sí [E2] | Carga de un conector sin mapeo (RF-DAT-200.CA6) | Administradores, Compradores |
| `conector.correo_rechazado` | Sí [E2] | Llega un correo de un remitente no autorizado o no autenticado, o sin adjuntos aceptados (RF-DAT-200.CA4) | Administradores |

---

## 8. Decisiones abiertas y propuestas

Las preguntas que decide el fundador están en la sección 11. Estas son las propuestas técnicas de este capítulo, ya usadas en los requisitos:

| # | Propuesta | Dónde | Decide |
|---|---|---|---|
| 1 | Códigos comparados en forma exacta (mayúsculas distinguen), con advertencia `CODIGO_SIMILAR` para los parecidos | RF-DAT-010.CA1, RF-DAT-051.CA6 | Editor jefe y 07 |
| 2 | Formatos aceptados: además de .xlsx, .xlsm y .csv del prototipo, también .xls y .txt delimitado; todo libro con macros, hojas de macros o de diálogo, vínculos externos o conexiones de datos se rechaza en el paso `leer` de `cargas.procesar` sin guardar filas | RF-DAT-032.CA1, CA7; RF-DAT-131 | 06 (lectura y controles) y 07 (`carga_archivo.formato`) |
| 3 | Palabras que proponen el efecto de un tipo de documento | RF-DAT-045.CA2 | Fundador al validar con pymes |
| 4 | Ventana de 3 días hábiles para sospechar una OC externa duplicada | RF-DAT-064.CA1 | 04 |
| 5 | Muestras de 5 valores, vista previa de 20 filas, 10.000 errores guardados, 20 ejemplos por código, códigos de hasta 64 caracteres | §5.4 | 06 y 07 |
| 6 | Código de proveedor generado "PRV-" + 4 dígitos cuando falta | RF-DAT-013.CA3 | 07 |
| 7 | Costo variable de una ruta por unidad base | RF-DAT-018.CA2 | 03 |
| 8 | Rutas de pantalla de §3.16 | §3.16 | 07 y diseño |
| 9 | Una carga de OC puede declararse "foto completa de OC abiertas" para avisar las ausentes | RF-DAT-040.CA3, RF-DAT-075 | 04 |
| 10 | El costo vigente sigue el orden del prototipo (stock primero, después maestro, después proveedor) | RF-DAT-016.CA1 | 03 (equivalencia con el prototipo) |
| 11 | En el conector por correo solo cuentan los correos que pasan la prueba DMARC, y el primer archivo de cada remitente nuevo queda en cuarentena hasta que un Administrador lo libera | RF-DAT-200.CA2, CA5 [E2] | 06 |
| 12 | Propuesta del Comprador desde la ficha del producto ("Proponer cambio"), con `propuesta.origen` = `usuario` | RF-DAT-011.CA7 | 00 y 05 (mecanismo C4) |

---

## 9. Trazabilidad

| Decisión del fundador | Requisitos |
|---|---|
| Español de Chile, CLP, costos sin IVA [ESP Producto] | RF-DAT-016, RF-DAT-044.CA5, RNF-DAT-005, §3.6.1 |
| Plan Gratis: 1 sucursal, 5.000 productos, carga manual diaria de Excel o CSV [ESP Planes] | RF-DAT-019.CA2, RF-DAT-032, RF-DAT-040, RF-DAT-065, RF-DAT-090 |
| Plan Pago: multisucursal, bodega central y traslados [ESP Planes] | RF-DAT-018, RF-DAT-062, RF-DAT-100.CA6, RF-DAT-102 |
| Integraciones en la llamada con acceso de soporte [ESP Planes] | RF-DAT-080.CA6, RF-DAT-140 |
| Límites como configuración; quien pasa a Pago conserva todo [ESP Planes] | RF-DAT-065, RF-DAT-130.CA7 |
| Encargado ve y carga solo sus sucursales [ESP Roles] | RF-DAT-019.CA6, RF-DAT-047.CA3, RF-DAT-074.CA6, RF-DAT-090.CA4, RF-DAT-140 |
| Super-admin sin datos comerciales salvo acceso de soporte registrado [ESP Roles] | RF-DAT-131.CA3, RF-DAT-140, §6.1 (panel solo con conteos) |
| Primera carga: 12 meses (ideal 24), stock, opcionales; Abastin reconoce columnas y el usuario confirma [ESP Recorrido 3] | RF-DAT-030, RF-DAT-031, RF-DAT-042 a RF-DAT-046, RF-DAT-073, RF-DAT-080 a RF-DAT-082 |
| Uso diario, validación por fila, cálculo en segundo plano y aviso [ESP Recorrido 4] | RF-DAT-040, RF-DAT-050 a RF-DAT-056, RF-DAT-076, RF-DAT-090 a RF-DAT-092 |
| Calendario con feriados de Chile, todo en días hábiles [ESP Motor] | RF-DAT-020 a RF-DAT-023 |
| Posición con comprometido y tránsito; recepciones marcadas o inferidas [ESP Motor] | RF-DAT-071, RF-DAT-073 a RF-DAT-075, RF-DAT-110 |
| Unidades de compra, factor, MOQ y múltiplos [ESP Motor] | RF-DAT-001, RF-DAT-014, RF-DAT-015 |
| Calidad de datos: cuarentena, semáforo, documentos mapeados, ventas especiales, estacionales [ESP Motor] | RF-DAT-060 a RF-DAT-066, RF-DAT-100 a RF-DAT-103, RF-DAT-011, RF-DAT-120, RF-DAT-121 |
| Códigos equivalentes [ESP Motor] | RF-DAT-012 |
| Marca crítico que pone el dueño [ESP Motor]; el Administrador configura [ESP Roles] | RF-DAT-011.CA1, CA7, CA8; RF-DAT-012.CA1; RF-DAT-140 |
| Error del prototipo: días corridos divididos por 22 [ESP Motor] | RF-DAT-013.CA5, RF-DAT-023 |
| Red apagada en Gratis [ESP Motor] | RF-DAT-018.CA5 |
| Archivo con errores no se usa [ESP Arquitectura] | RF-DAT-050 |
| Ley 21.719: datos mínimos, borrado [ESP Arquitectura] | RF-DAT-043.CA2, RF-DAT-104, RF-DAT-130 |
| Pruebas automáticas; cada corrección con su prueba [ESP Arquitectura]; [ESP Motor] | RNF-DAT-001 a RNF-DAT-004; ejemplos de prueba en RF-DAT-023, RF-DAT-060, RF-DAT-065, RF-DAT-070, RF-DAT-081, RF-DAT-091, RF-DAT-101, RF-DAT-120 |
| Conectores: genérico, luego Bsale y Defontana [ESP Etapas] | RF-DAT-200 a RF-DAT-204 |

---

## 10. Etapas posteriores

#### RF-DAT-200 · Conector genérico por correo [E2]

- **Etapa:** 2 · **Plan:** Pago
- **Descripción:** la pyme programa en su sistema el envío diario de su exportación a una dirección de correo propia de su empresa en Abasto, y los archivos entran solos. Como el remitente de un correo se falsifica con facilidad, Abasto exige que el correo esté autenticado y deja en cuarentena el primer archivo de cada remitente nuevo, para que nadie meta stock o ventas falsas que lleven a comprar mal.
- **Criterios de aceptación:**
  1. **CA1 (opcional).** Donde la función `conectores` esté habilitada, Abasto debe dar a la empresa una dirección de correo única para recibir archivos (RF-ARQ-101.CA1) y una lista de remitentes autorizados que edita el Administrador, guardando por remitente quién y cuándo lo agregó y si ya tiene una carga liberada.
  2. **CA2 (ubicuo).** Abasto debe considerar que un correo viene de un remitente autorizado solo si la dirección del remitente está en la lista y el resultado de autenticación que entrega el servicio de recepción muestra la prueba DMARC aprobada: DKIM o SPF aprobados y alineados con el dominio de esa dirección, aunque el dominio no publique una política DMARC (técnica en 06).
  3. **CA3 (por evento).** Cuando llega un correo de un remitente autorizado, Abasto debe crear una carga con `origen` = `conector` por cada adjunto aceptado (RF-DAT-032), todas en un mismo envío, y procesarlas con los mapeos guardados y las mismas reglas de validación, cuarentena y vigencia.
  4. **CA4 (no deseado).** Si el remitente no está en la lista, el correo no pasa la prueba de CA2 o ningún adjunto se acepta, entonces Abasto no debe crear cargas, debe registrar el intento con su causa en el detalle del conector y debe avisar a los Administradores con el evento `conector.correo_rechazado`, a lo más una vez por remitente y día.
  5. **CA5 (por evento).** Cuando llega el primer correo aceptado de un remitente que todavía no tiene una carga liberada, Abasto debe dejar todas sus cargas en cuarentena con el motivo `REMITENTE_NUEVO`, que solo un Administrador puede liberar (RF-DAT-066), y desde esa liberación las cargas de ese remitente deben seguir las reglas comunes.
  6. **CA6 (por evento).** Cuando una carga del conector queda en `esperando_mapeo`, Abasto debe emitir `carga.esperando_mapeo` a Administradores y Compradores.
- **Fuentes:** [ESP Etapas] (conector genérico: exportación diaria en una carpeta o correo); [ESP Planes]; RF-ARQ-101 (ingreso técnico del conector).

#### RF-DAT-201 · Conector genérico por carpeta [E2]

- **Etapa:** 2 · **Plan:** Pago
- **Descripción:** la pyme deja su exportación diaria en una carpeta en la nube y Abasto la toma. Se parte por Google Drive y OneDrive [PROPUESTA].
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando aparece un archivo nuevo en la carpeta conectada, Abasto debe crear una carga con `origen` = `conector` y procesarla como en RF-DAT-200.CA3, sin borrar ni mover el archivo de la carpeta de la pyme.
  2. **CA2 (ubicuo).** Abasto debe tomar cada archivo una sola vez, identificándolo por su nombre, fecha de modificación y hash.
  3. **CA3 (no deseado).** Si se pierde el permiso a la carpeta, entonces Abasto debe avisar al Administrador y marcar el conector como "desconectado".
- **Fuentes:** [ESP Etapas].

#### RF-DAT-202 · Conector Bsale [E2]

- **Etapa:** 2 · **Plan:** Pago
- **Descripción:** lectura directa de stock, ventas y recepciones desde la API pública de Bsale, con el mapeo de columnas fijo y la clasificación de documentos igual que en la carga manual.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe leer el stock por sucursal usando la cantidad disponible (`quantityAvailable`) como `stock_disponible`, los documentos por fecha con su detalle como ventas con su tipo de documento, y las recepciones como cargas de recepciones o de OC [EXP §10.5].
  2. **CA2 (ubicuo).** Las credenciales las ingresa el Administrador de la empresa y se guardan cifradas (06); Abasto no debe mostrarlas después de guardarlas.
  3. **CA3 (no deseado).** Si una lectura falla, entonces Abasto debe reintentarla según 06 y, si se agotan los reintentos, dejar el conector con error visible y seguir usando los últimos datos aceptados.
- **Fuentes:** [ESP Etapas]; [EXP §10.5] (API REST pública, stock con `quantityAvailable`, documentos con detalle, recepciones; paginación de hasta 50).

#### RF-DAT-203 · Conector Defontana [E2]

- **Etapa:** 2 · **Plan:** Pago
- **Descripción:** lectura directa de stock, ventas, OC y recepciones desde la API de Defontana, el sistema chileno verificado que expone OC y recepciones.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe leer bodegas y stock, ventas por fecha, y OC con sus documentos de recepción, y entregarlos como cargas de stock, ventas, OC y recepciones [EXP §10.5].
  2. **CA2 (ubicuo).** Abasto debe pedir un usuario dedicado de Defontana para el conector, cuyas credenciales ingresa el Administrador de la empresa y se guardan cifradas (06).
  3. **CA3 (no deseado).** Si una lectura falla, entonces Abasto debe actuar como en RF-DAT-202.CA3.
- **Fuentes:** [ESP Etapas]; [EXP §10.5] (endpoints de stock, ventas, OC y recepciones; token con cliente, empresa, usuario y contraseña).

#### RF-DAT-204 · Estado de cada conector [E2]

- **Etapa:** 2 · **Plan:** Pago
- **Descripción:** cada conector muestra cuándo corrió, si le fue bien y qué cargas produjo.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar por conector la última ejecución, la última exitosa, las cargas creadas con su estado y el último error en palabras.
  2. **CA2 (por evento).** Cuando un conector falla en `conector_fallas_seguidas_alerta` (2) [PROPUESTA] ejecuciones seguidas, Abasto debe avisar al Administrador y crear una alerta de plataforma para el super-admin.
- **Fuentes:** [PIF §2.8.2] (semáforo por fuente del prototipo); [EXP §9.2] (las fallas de sincronización son una queja recurrente).

#### RF-DAT-210 · Moneda extranjera y costo internado [E4]

- **Etapa:** 4 · **Plan:** Pago
- **Descripción:** [PROPUESTA: fuera de la lista del fundador. No está entre las mejoras de la etapa 4 que él aprobó, así que no se construye hasta que lo pida (§11 pregunta 10), igual que el costo internado de 03 §9, y 08 no lo incluye en el alcance de la etapa 4 mientras siga como propuesta.] Para importados, guardar moneda, tipo de cambio y su fecha en cada OC, y un factor de internación por proveedor, para valorizar con el costo puesto en bodega sin el IVA recuperable.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe aceptar en OC y condiciones de compra un costo en moneda extranjera con su moneda, tipo de cambio y fecha, y un factor de internación por proveedor, y debe guardar el costo resultante en CLP sin IVA.
- **Fuentes:** [EXP §7.16] (en la etapa 1, costo en pesos; lo demás después); 00 §3.3.

#### RF-DAT-211 · Detección de empaque por saltos de stock [E4]

- **Etapa:** 4 · **Plan:** Ambos
- **Descripción:** [PROPUESTA: fuera de la lista del fundador. No está entre las mejoras de la etapa 4 que él aprobó, así que no se construye hasta que lo pida (§11 pregunta 10), y 08 no lo incluye en el alcance de la etapa 4 mientras siga como propuesta.] Sugerir un factor de caja cuando el stock de un producto con factor 1 sube siempre en múltiplos exactos (12, 24, 50).
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando al menos `empaque_saltos_min` (3) [PROPUESTA] subidas de stock de un producto con f = 1 en los últimos `empaque_ventana_dias_corridos` (90) [PROPUESTA] días corridos son múltiplos exactos de un mismo valor de la lista 12, 24 o 50, Abasto debe crear una propuesta `producto_proveedor.condiciones` con ese factor.
- **Fuentes:** [EXP §9.5] (señal e).

#### RF-DAT-212 · Kits con lista de materiales [E4]

- **Etapa:** 4 · **Plan:** Ambos
- **Descripción:** cargar la lista de componentes de un kit para convertir su venta en demanda de componentes, solo si el sistema de la pyme no los descuenta ya.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe aceptar por kit sus componentes y cantidades, y preguntar al cargarlos si el sistema de la pyme ya descuenta los componentes al vender el kit, para no contar la demanda dos veces.
- **Fuentes:** [EXP §9.13]; [ESP Etapas] (kits en la etapa 4).

---

## 11. Preguntas abiertas para el fundador

Cada requisito ya está escrito con el valor recomendado; si el fundador decide otra cosa, se ajusta el requisito citado.

| # | Pregunta | Recomendación (ya aplicada) | Requisitos |
|---|---|---|---|
| 1 | ¿Qué hacemos con una pyme que tiene menos de 12 meses de historia (empresa nueva)? | Mantener el mínimo de 12 meses, que es tu decisión. Una sucursal abierta hace menos de 12 meses cumple desde su apertura. Para una empresa nueva, solo tú puedes bajar el mínimo para esa empresa, con motivo registrado; con menos historia, el semáforo de 03 marca la baja confianza [EXP §9.16] | RF-DAT-081 |
| 2 | ¿Cuánto tiempo guardamos los datos? | Ventas, stock y comprometido: 36 meses (cubre 24 meses de cálculo más la comparación con el año anterior). Archivos originales: 90 días (30 si el archivo se rechazó). OC, recepciones y maestros: mientras la empresa exista. Es la misma decisión de la pregunta 10 de 06 §11, que reúne todos los plazos de conservación | RF-DAT-130; 06 RF-SEG-031 |
| 3 | ¿Guardamos el RUT de los clientes de la pyme? | No: guardar solo un seudónimo que permite saber si dos ventas son del mismo cliente, sin saber quién es. Menos riesgo con la Ley 21.719 | RF-DAT-104, RF-DAT-102 |
| 4 | ¿Qué puede cambiar el Comprador en proveedores y productos? | Proveedores: nada, solo el Administrador, porque cambia montos mínimos y plazos. Datos de productos (descripción, familia, marca, unidad y si se vende fraccionado, importado, vida útil, costo, precio y proveedor principal) y condiciones de compra (unidad de compra, factor, mínimo, múltiplo y costo): sí, porque el Comprador es quien más los conoce y todo queda auditado. La marca crítico, el estado del ciclo de vida, la temporada, el kit, el corte de historia y los reemplazos: solo el Administrador, como dijiste ("la marca crítico que pone el dueño"); el Comprador los ve y puede proponer un cambio, que el Administrador acepta o rechaza | RF-DAT-140, RF-DAT-011, RF-DAT-012 |
| 5 | ¿Aceptamos archivos .xls antiguos y hasta qué tamaño? | Sí a .xls, .xlsx, .xlsm, .csv y .txt; hasta 100 MB por archivo, con el consejo de dividir la historia por año. Un libro con macros o vínculos a otros archivos se rechaza con instrucciones para guardarlo como .xlsx, porque otro usuario podría descargarlo y abrirlo | RF-DAT-032, RF-DAT-131 |
| 6 | ¿Quién mantiene los feriados y desde qué fuente? | Tú, una vez al año desde la fuente oficial que elijas (sin verificar cuál conviene), con alerta 60 días antes de que se acabe el último año cargado | RF-DAT-021 |
| 7 | ¿A qué hora avisamos que faltan los datos del día? | 11:00, una vez por sucursal y día, solo en días hábiles de esa sucursal | RF-DAT-092 |
| 8 | Si la pyme sigue registrando sus OC también en su sistema, ¿cómo evitamos contarlas dos veces? | Campo opcional "N° de esta OC en tu sistema" al enviar desde Abasto, más la cuarentena por OC parecida dentro de 3 días hábiles | RF-DAT-064, RF-DAT-073.CA6 |
| 9 | En la etapa 2, ¿el conector genérico parte por correo o por carpeta? | Correo primero (no requiere instalar nada); carpeta en Google Drive y OneDrive después | RF-DAT-200, RF-DAT-201 |
| 10 | ¿Quieres en la etapa 4 dos mejoras de datos que no están en tu lista: costo de importados en moneda extranjera con costo internado, y la detección del tamaño de caja por los saltos del stock? | No por ahora: quedan escritas como propuesta y no se construyen hasta que las pidas. En la etapa 1 los importados se cargan con su costo en pesos y la caja se declara en las condiciones de compra | RF-DAT-210, RF-DAT-211 |

