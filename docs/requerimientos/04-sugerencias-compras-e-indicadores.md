# 04 · Sugerencias, compras, traslados e indicadores

> Versión 1.1 · 31-10-2026 · Dueño: autor del capítulo 04 · Estado: borrador corregido tras la revisión independiente, para revisión del editor jefe y del fundador.
> Prefijos: SUG, COM, TRA, IND. Sigue el contrato de `00-convenciones-y-glosario.md` (versión 2): nombres, entidades, máquinas de estado, matriz plan × función, umbrales y roles se usan tal como están ahí. Lo que este capítulo agrega o pide cambiar está en las secciones 5 y 8.

## 1. Alcance

**Cubre** (etapa 1, salvo la sección 10):

1. **Pantalla de sugerencias**: encabezado con la fecha de los datos y el estado del cálculo, resumen superior (cuánto comprar, riesgo de quiebre, sobrestock), lista filtrable por proveedor, sucursal y clases, la política de cada producto y su porqué, el semáforo de confianza, el detalle con la explicación paso a paso y las marcas de "ya en borrador".
2. **Ajuste manual** con motivo obligatorio (las tres frases) y **reglas recurrentes**.
3. **Priorizar cuando no alcanza la caja** (etapa 4, sección 10) [PROPUESTA: etapa sujeta a la pregunta F-13 de 03]: lista ordenada con total acumulado, junto con el tope de presupuesto de 03 (RF-MOT-203).
4. **Órdenes de compra (OC)**: armado por proveedor × sucursal de destino respetando MOQ, múltiplo y monto mínimo (con el relleno que calcula 03), aprobación del Administrador, envío por PDF, Excel o correo, fecha confirmada, recepción total o parcial (marcada, inferida y confirmada, o cargada), cierre, cierre con faltante, anulación, atraso, y el estado de compras que alimenta el tránsito y el plazo (contrato C5).
5. **Traslados** (plan Pago): reparto desde la bodega central y traslados entre sucursales, con documento propio y estados.
6. **Indicadores**: tablero de 7 indicadores más la insignia de salud de datos, línea base congelada, modo sombra de 4 a 8 semanas, adherencia y la forma honesta de mostrar el ahorro.

**No cubre** (remite al dueño):

| Tema | Dueño |
|---|---|
| Cálculo del sugerido, política efectiva, árbol Pasos 0 a 15, nivel de servicio, redondeo, relleno del monto mínimo, compra por escalón, reparto, traslados sugeridos, semáforo, catálogo de motivos y banderas (incluidas las banderas de línea de OC), plantillas de la explicación, detección de recepciones inferidas, plazo medido, aporte de los ajustes manuales y de las reglas recurrentes (RF-MOT-120, RF-MOT-121), números de la priorización y del tope de presupuesto (RF-MOT-203) | 03 |
| Maestros (proveedor, producto × proveedor, monto mínimo, flete, correo de pedidos, días de pedido, rutas, calendario), carga de OC y recepciones hechas fuera de Abasto, mapeo de documentos | 02 |
| Roles detallados, avisos (bandeja, correo, preferencias), funciones habilitadas y límites (C6), datos de la empresa y de la sucursal | 01 |
| Conversación de Abastin, mecanismo de propuestas (C4), herramientas de lectura y de propuesta | 05 |
| Envío técnico del correo, generación y guardado de archivos, monitoreo, registro de auditoría, tiempos y volúmenes | 06 |
| Tablas, rutas de la API, idempotencia, paginación, contratos de los trabajos | 07 |

## 2. Decisiones que aplica

| Decisión del fundador | Cita | Requisitos que la cumplen |
|---|---|---|
| Comprar mejor y ahorrar (menos quiebres y menos sobrestock), explicando cada número. Todo en CLP sin IVA | [ESP Producto] | 3.1, 3.9, 3.10 |
| Plan Gratis: sugerencias y órdenes de compra con su ciclo completo dentro de Abasto | [ESP Planes] | 3.1 a 3.7 |
| Plan Pago: multisucursal con bodega central y traslados (etapa 1) | [ESP Planes] | 3.8 |
| El Administrador aprueba las OC; el Comprador ve sugerencias y arma órdenes; el Encargado de sucursal ve y carga datos solo de sus sucursales | [ESP Roles] | RF-SUG-009, RF-COM-006, RF-COM-007, RF-COM-014, RF-TRA-003, RF-TRA-004 |
| El super-admin por defecto no ve datos comerciales, solo resúmenes | [ESP Roles] | RF-IND-016 |
| Sugerencias: resumen (cuánto comprar, riesgo de quiebre, sobrestock), lista filtrable por proveedor, sucursal y clases, explicación en palabras de cada número, modelo usado por producto, ajuste manual con motivo | [ESP Recorrido 5] | RF-SUG-001 a RF-SUG-015 |
| OC agrupadas por proveedor respetando mínimos y múltiplos; aprobación del Administrador; PDF, Excel o correo al proveedor; recepción total o parcial que alimenta los plazos | [ESP Recorrido 6] | RF-COM-001 a RF-COM-024 |
| Reparto de la bodega central y traslados entre sucursales, con documento propio (borrador, enviado, recibido) | [ESP Recorrido 7] | RF-TRA-001 a RF-TRA-008 |
| Tránsito de órdenes enviadas por su saldo; órdenes atrasadas avisan; recepciones marcadas o inferidas | [ESP Motor] | RF-COM-014, RF-COM-017, RF-COM-020, RF-COM-023 |
| Cada producto con política explícita; el usuario ve la política y su porqué, no la celda | [ESP Motor] | RF-SUG-005 |
| Unidades de compra, factor, MOQ, múltiplos y redondeo; relleno del monto mínimo solo si conviene frente al flete | [ESP Motor] | RF-COM-003, RF-COM-004 |
| Semáforo de confianza | [ESP Motor] | RF-SUG-006 |
| Ahorro demostrable con línea base congelada, modo sombra de 4 a 8 semanas y 7 indicadores | [ESP Motor] | RF-IND-001 a RF-IND-015 |
| En el plan Gratis (una sucursal) la lógica de red está apagada | [ESP Motor] | RF-SUG-009, RF-TRA-008 |
| Abastin permanente en el plan Pago avisa cambios | [ESP Recorrido 2] | RF-COM-020.CA7 |
| E3: Abastin por WhatsApp y Teams (qué pedir hoy, avisos de quiebre, aprobar órdenes con confirmación). E4: tope de presupuesto (con la priorización cuando no alcanza la caja, RF-MOT-203; etapa sujeta a la pregunta F-13 de 03), descuentos y compra anticipada, pedido conjunto, desempeño de proveedores, exportar mínimos y máximos | [ESP Etapas] | Sección 10 (RF-SUG-016, RF-SUG-017, RF-SUG-031 y los demás) |

## 3. Requisitos funcionales

### 3.0 Definiciones y reglas comunes del capítulo

Estas definiciones valen para todos los requisitos de este archivo. Los símbolos son los de 00 §4 y [EXP Convenciones].

| Término | Definición |
|---|---|
| Par | Producto × sucursal |
| Corrida vigente | La de `empresa.corrida_vigente_id` (último cálculo bueno) |
| Resultado del par | Fila de `resultado_motor` (C2) del par en la corrida vigente |
| Disponible (a) | a = máx(0, F) − C [u]. Es lo que hay para vender hoy |
| Posición (IP) | IP = máx(0, F) − C + T [u], el campo `posicion_inventario` de C2 |
| Cantidad a comprar (Q) | Q = `sugerido` de C2 si el par no tiene ajustes vigentes; si los tiene, la cantidad de RF-SUG-011. Siempre en unidades base y con su equivalente en unidades de compra |
| Tránsito a tiempo (T_L) | Saldo en tránsito del par (líneas de OC y traslados) cuya fecha esperada es ≤ fecha de datos + L días hábiles [u] |
| Cobertura a tiempo (Cob_L) | Cob_L = (a + T_L) / DD [días hábiles]. Con DD = 0 no se calcula y se muestra "—" |
| Costo de compra (v) | `producto_proveedor.costo_compra_clp` / `factor` del proveedor del par (el costo de la unidad de compra llevado a unidad base); si no existe, `producto.costo_unitario_clp` [CLP por unidad base]. No confundir con el v de 03 §3.0, que es el costo vigente |
| Costo del inventario (c) | Costo vigente del producto según 02 RF-DAT-016.CA1 (el mismo v de 03 §3.0: primero el de la foto de stock más reciente que trajo costo, después `producto.costo_unitario_clp`, después el del proveedor principal) [CLP por unidad base]. Es el que usan los indicadores |
| Precio (p) | `producto.precio_venta_clp` [CLP por unidad base, sin IVA] |
| Proveedor del par | El proveedor con que 03 calculó R y L para el par (campo `proveedor_id` que este capítulo pide agregar a C2, §6.3) |
| Sucursales visibles | Las `sucursal_ids` permitidas del contexto C7. Para el Encargado, sus sucursales |

**Catálogo de motivos de cambio** (`motivo_codigo` del ajuste manual y `motivo_cambio` de las líneas de OC y de traslado). Lo pide [EXP §8.9] y [EXP §11 pregunta 51]:

| Código | Texto en pantalla |
|---|---|
| `PROMOCION` | "Promoción o liquidación propia" |
| `CLIENTE_U_OBRA` | "Pedido de un cliente, obra o licitación" |
| `PRECIO` | "Alza de precio anunciada u oferta del proveedor" |
| `TEMPORADA` | "Temporada que el cálculo no ve" |
| `EXHIBICION` | "Mínimo de exhibición" |
| `DESCONFIO_DEL_DATO` | "Desconfío del stock o de la venta cargada" |
| `STOCK_NO_REGISTRADO` | "Tengo stock o mercadería por llegar que Abasto no ve" |
| `MENOS_VENTA` | "Espero vender menos" |
| `CAJA` | "Falta de caja" |
| `OTRO` | "Otro" (exige `motivo_texto` no vacío) |

**Catálogo de motivos de cierre, cancelación y anulación** (`motivo_cierre` de la OC, cancelación del saldo de una línea, anulación de OC y de traslado):

| Código | Texto en pantalla |
|---|---|
| `PROVEEDOR_SIN_STOCK` | "El proveedor no tiene stock" |
| `PROVEEDOR_NO_ENTREGARA` | "El proveedor no lo va a entregar" |
| `PROVEEDOR_NO_LA_TOMARA` | "El proveedor no tomará esta OC" (solo anulación) |
| `PRODUCTO_DESCONTINUADO` | "El producto se descontinuó" |
| `YA_NO_SE_NECESITA` | "Ya no lo necesito" |
| `ERROR_DE_DIGITACION` | "La OC tenía un error" |
| `TOLERANCIA` | "Llegó casi todo; el resto se cierra solo" (solo lo usa el sistema, RF-COM-015) |
| `OTRO` | "Otro" (exige texto no vacío) |

**Reglas comunes:**

1. Todo monto se muestra en CLP sin IVA con el formato de 00 §3.3. Todo número va con su unidad (u, cajas, días hábiles, $) [00 §3.7].
2. Un dato que no existe se muestra "—" y nunca 0; un producto sin costo o sin precio se excluye de los montos y se cuenta aparte ("sin costo: {n} productos") [PIF §3 punto 7] (A:services/inventario_service.py:102-103, el stock sin costo se cuenta aparte, comprobado).
3. Cuando la API rechaza una acción por permisos, Abasto muestra "No tienes permiso para esto. Pídeselo a un administrador." y nunca el código HTTP ni la ruta [PIF §3 punto 11].
4. Toda transición de estado hecha por una persona y toda acción listada en §7.1 queda en `auditoria` [00 §6].
5. Las acciones aprobar, rechazar, enviar, marcar enviada, registrar recepción, confirmar recepción inferida, cerrar, anular, enviar traslado y recibir traslado son idempotentes según 07: un doble clic no repite el efecto.
6. Si dos personas cambian la misma OC o el mismo traslado, la API aplica solo el primer cambio y al segundo le responde "Otra persona cambió esto a las {HH:MM}. Recarga para ver la versión nueva." [PIF §3 punto 12].

### 3.1 Pantalla de sugerencias

Ruta web: `/sugerencias`. Es la pantalla principal del Comprador.

#### RF-SUG-001 · Encabezado con fecha de los datos y estado del cálculo

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** arriba de la pantalla de sugerencias Abasto dice de qué día son los datos, a qué hora terminó el cálculo, si hay uno en curso, si el último falló o si una carga quedó en revisión. Así nadie compra con números viejos sin saberlo.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar en el encabezado de `/sugerencias` el texto "Datos al {fecha_datos} · calculado a las {HH:MM}" con la `fecha_datos` y la hora de `terminada_en` de la corrida vigente, en America/Santiago.
  2. **CA2 (por estado).** Mientras la última carga de stock aceptada de una sucursal visible tenga una `fecha_datos` anterior en más de `aviso_datos_antiguos_dias_habiles` (1) días hábiles al día de negocio actual, Abasto debe mostrar "Tus datos de {sucursal} son del {fecha}. Sube el stock y las ventas de hoy para que la sugerencia esté al día." con un enlace a la carga (02).
  3. **CA3 (por estado).** Mientras exista una corrida de la empresa en `en_cola` o `en_proceso`, Abasto debe mostrar "Calculando con los datos del {fecha_datos}…" y seguir mostrando el resultado de la corrida vigente.
  4. **CA4 (no deseado).** Si la última corrida terminó `fallida` con los reintentos agotados, entonces Abasto debe seguir mostrando el resultado vigente con el aviso "El último cálculo falló. Estás viendo el cálculo del {fecha_datos vigente}. Ya avisamos al equipo de Abasto."
  5. **CA5 (por evento).** Cuando un Administrador o un Comprador pulsa "Recalcular", Abasto debe pedir una corrida `manual` (03 RF-MOT-002, fila 7) y mostrar su estado; si ya hay una en curso, Abasto debe encolarla igual, mostrar "Ya hay un cálculo en curso; el tuyo queda en cola" y dejar que reemplace a la que espera en la cola (03 RF-MOT-002.CA4 y CA5).
  6. **CA6 (por estado).** Mientras la empresa no tenga ninguna corrida exitosa, Abasto debe mostrar en lugar de la lista el texto "Todavía no hay sugerencias: sube tu primera carga de ventas y stock." con un enlace a la carga inicial (02).
  7. **CA7 (por estado).** Mientras haya una carga de la empresa en `en_cuarentena`, Abasto debe mostrar "La carga de {tipo} del {fecha} quedó en revisión y no se usó: {motivo_cuarentena}." con un enlace a esa carga.
  8. **CA8 (ubicuo).** Abasto debe mostrar en el mismo encabezado la insignia de salud de datos de RF-IND-009.
- **Fuentes:** [ESP Recorrido 4] ("si falla se conserva el último cálculo bueno"); [EXP §9.2] ("siempre se muestra la fecha y hora de los últimos datos"); [EXP §10.3 requisito 1]; [PIF §2.8.3] (A:routers/auditoria.py:28-45, aviso de datos atrasados decidido en el servidor, comprobado); 00 §6.4.
- **Relacionados:** `corrida_motor`, `carga_archivo`; clave `aviso_datos_antiguos_dias_habiles`; evento `corrida.fallida`.

#### RF-SUG-002 · Resumen superior: cuánto comprar, riesgo de quiebre y sobrestock

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** tres tarjetas sobre el conjunto filtrado responden lo que el dueño quiere saber antes de mirar la lista: cuánta plata hay que poner, qué se va a quebrar y cuánta plata está parada de más. Cuadran exactamente con la lista de abajo, ajustes incluidos.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar la tarjeta "Cuánto comprar" con: Σ Q × v [CLP] de los pares con Q > 0 que no están marcados por RF-SUG-008, el número de esos pares, el número de proveedores distintos y la línea "de esto, ${X} viene de tus ajustes" (Σ (Q − `sugerido`) × v, con Q de RF-SUG-011).
  2. **CA2 (ubicuo).** Abasto debe mostrar debajo de "Cuánto comprar" la línea "Ya en una OC: ${Y}" con Σ Q × v de los pares marcados por RF-SUG-008.
  3. **CA3 (ubicuo).** Abasto debe mostrar la tarjeta "Riesgo de quiebre" con el número de pares con DD > 0, política distinta de `contra_pedido` y `no_comprar`, y Cob_L < L; cuántos de ellos tienen hoy a ≤ 0 ("en cero hoy"); y el margen en riesgo Σ DD × (L − Cob_L) × (p − c) [CLP] de los que tienen precio y costo.
  4. **CA4 (ubicuo).** Abasto debe mostrar la tarjeta "Sobrestock" con Σ Exceso × c [CLP] y el número de pares con Exceso > 0, donde Exceso = máx(0, IP − (S + máx(MOQ, múltiplo))) [u] (RF-IND-005), y en una segunda línea el stock sin movimiento valorizado Σ máx(0, F) × c de los pares que 03 marca sin movimiento.
  5. **CA5 (ubicuo).** Abasto debe calcular las tres tarjetas sobre todas las filas que cumplen los filtros vigentes (RF-SUG-004) y no solo sobre la página visible, de modo que, con los mismos filtros, el monto de "Cuánto comprar" sea igual a la suma de la columna "Valor" de la exportación de RF-SUG-004.CA6 al peso.
  6. **CA6 (ubicuo).** Abasto debe mostrar junto a cada tarjeta un "¿Qué es esto?" con estos textos: "Lo que te sugiere comprar Abasto hoy, más tus ajustes, a costo y sin IVA. No incluye lo que ya está en una OC."; "Productos que se quedarían sin stock antes de que llegue un pedido hecho hoy, contando lo que ya viene a tiempo. El margen en riesgo es lo que dejarías de ganar esos días."; "Lo que tienes más lo que viene, por sobre lo máximo que necesitas (tu nivel objetivo más una caja o el mínimo del proveedor). Es plata parada."
  7. **CA7 (no deseado).** Si un par de la tarjeta no tiene costo o no tiene precio, entonces Abasto debe dejarlo fuera del monto respectivo y mostrar bajo la tarjeta "sin costo: {n}" o "sin precio: {n}", sin mostrar $0.
  8. **CA8 (por evento).** Cuando el usuario cambia un filtro o guarda un ajuste, Abasto debe recalcular las tres tarjetas con el conjunto nuevo.
- **Fuentes:** [ESP Recorrido 5] ("resumen: cuánto comprar, riesgo de quiebre, sobrestock"); [EXP §10.2 punto 3] (riesgo de quiebre DD · máx(0, L − Cob) · MU y costo de exceso); [EXP §7.11] (cobertura con lo que llega antes de L); [EXP §8.7] (máximo y exceso); [PIF §2.1.3] (A:services/sugerido_service.py:1680-1690: las tarjetas ignoraban las manuales "y los números de arriba no cuadraban con los de abajo", comprobado).
- **Relacionados:** RF-SUG-008, RF-SUG-011, RF-IND-005; `resultado_motor`, `ajuste_manual`.

#### RF-SUG-003 · Lista de sugerencias por producto y sucursal

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una fila por par, con lo necesario para decidir y una ayuda en palabras en cada columna. Cada número trae su unidad y se puede abrir para ver de dónde sale.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar una fila por cada par del resultado vigente cuya sucursal sea visible para el usuario, con las columnas por defecto de la tabla 3.1-A y las opcionales de la tabla 3.1-B.
  2. **CA2 (ubicuo).** Abasto debe mostrar toda cantidad en unidades base y, si el par tiene unidad de compra con factor f > 1, también en unidades de compra, con el formato "24 u (2 cajas de 12)".
  3. **CA3 (ubicuo).** Abasto debe mostrar en cada encabezado de columna la ayuda de la tabla 3.1-A o 3.1-B al pasar el puntero o al tocarlo.
  4. **CA4 (ubicuo).** Abasto debe ordenar la lista por defecto por "Valor" descendente y desempatar por código de producto ascendente.
  5. **CA5 (ubicuo).** Abasto debe mostrar los `motivos[]` y `banderas[]` de C2 con su texto en palabras del catálogo de 03, nunca solo el código.
  6. **CA6 (por evento).** Cuando el usuario elige qué columnas ver, Abasto debe recordar la elección por usuario en el navegador y ofrecer "Restaurar columnas"; si el navegador no permite guardar, Abasto debe usar las columnas por defecto sin mostrar un error.
  7. **CA7 (por evento).** Cuando el usuario abre una fila, Abasto debe mostrar su detalle (RF-SUG-007).
  8. **CA8 (opcional).** Donde la empresa tenga la función `red_multisucursal`, Abasto debe mostrar la columna "Sucursal" por defecto; donde no la tenga, debe ocultarla.
- **Fuentes:** [ESP Recorrido 5]; [PIF §2.1.1] y [PIF §2.1.6] (columnas configurables con ayuda de negocio); [PIF §3 puntos 2, 5, 7 y 9].
- **Relacionados:** C2; RF-SUG-005, RF-SUG-006.

**Tabla 3.1-A. Columnas por defecto**

| Columna | Contenido | Ayuda en pantalla |
|---|---|---|
| Producto | Código y descripción | — |
| Sucursal | Nombre | "Dónde se repone." |
| Proveedor | Nombre del proveedor del par | "A quién se le compra este producto para esta sucursal." |
| Disponible | a [u] | "Lo que tienes para vender hoy: el stock (si es negativo cuenta como 0) menos lo ya vendido que falta entregar." |
| En camino | T [u] | "Lo que falta por llegar de OC enviadas y traslados enviados a esta sucursal. Un borrador no cuenta." |
| Venta diaria | DD [u/día hábil], 2 decimales | "Cuánto vendes en promedio por día hábil, corrigiendo los días en que no tuviste stock." |
| Cobertura | IP / DD [días hábiles] | "Para cuántos días hábiles te alcanza lo que tienes más lo que viene." |
| Nivel objetivo | S [u] | "Hasta dónde conviene llenar cuando pides." |
| Sugerido | `sugerido` [u] | "Lo que calcula Abasto, ya llevado a las cajas y mínimos del proveedor." |
| Ajuste | Q − `sugerido` [u] | "Lo que agregaste o quitaste a mano, con su motivo." |
| A comprar | Q [u y unidades de compra] | "Lo sugerido más tus ajustes." |
| Valor | Q × v [CLP] | "Lo que cuesta, sin IVA." |
| Política | Texto de RF-SUG-005 | "Cómo se repone este producto y de dónde viene esa regla." |
| Confianza | Semáforo de RF-SUG-006 | "Qué tan firme es este número según tus datos." |
| Alertas | Banderas en palabras | — |

**Tabla 3.1-B. Columnas opcionales**

| Columna | Contenido | Ayuda en pantalla |
|---|---|---|
| Stock físico | F [u] tal como llegó (negativo incluido, marcado) | "Lo que dice tu archivo de stock." |
| Comprometido | C [u] | "Vendido o reservado que todavía está en bodega." |
| Punto de pedido | s [u] | "Si lo que tienes más lo que viene baja de aquí, toca pedir." |
| Stock de seguridad | SS [u] | "Colchón para cuando vendes más de lo normal mientras llega el pedido." |
| Plazo | L [días hábiles], fuente y número de recepciones | "Días hábiles desde que envías la OC hasta que llega. Dice si es medido, declarado o por defecto." |
| Revisión | R [días hábiles] | "Cada cuántos días hábiles puedes pedirle a este proveedor." |
| Nivel de servicio | CSL [%] y quiebres esperados al año | "Con este nivel te quedarías sin stock unas {N} veces al año." |
| Frecuencia | F-A a F-D | "Qué tan seguido se vende en esta sucursal." |
| Valor del producto | V-A a V-C | "Cuánta plata mueve este producto en tu empresa." |
| Patrón de demanda | Regular, errático, esporádico, grumoso o insuficiente | "Cómo se reparte la venta en el tiempo." |
| Crítico | Sí o No | "Lo marcaste como un producto que no puede faltar." |
| Familia, Marca | Del maestro | — |
| Costo | v [CLP/u] | — |
| Motivos | Texto de `motivos[]` | — |

#### RF-SUG-004 · Filtros, búsqueda y exportación de la lista

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Comprador filtra por proveedor, sucursal y clases, busca un producto puntual y baja a Excel exactamente lo que está viendo. Los desplegables no se achican al filtrar, para poder volver atrás.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe ofrecer filtros de selección múltiple por sucursal, proveedor, clase de frecuencia (F-A a F-D), clase de valor (V-A a V-C), patrón de demanda, crítico, política (modo), confianza, alerta (bandera), familia y marca, y las casillas "Solo con compra" (Q > 0, activada por defecto), "Solo en riesgo de quiebre" (Cob_L < L) e "Incluir lo que ya está en una OC" (desactivada por defecto).
  2. **CA2 (ubicuo).** Abasto debe llenar las opciones de cada desplegable con todos los valores presentes en el resultado vigente para las sucursales visibles del usuario, sin achicarlas por los otros filtros aplicados.
  3. **CA3 (por evento).** Cuando el usuario escribe en la búsqueda, Abasto debe mostrar los pares cuyo código, código del proveedor o descripción contengan el texto (sin distinguir mayúsculas ni tildes) e ignorar mientras tanto "Solo con compra" y "Solo en riesgo de quiebre".
  4. **CA4 (por evento).** Cuando el usuario pulsa "Limpiar filtros", Abasto debe volver todos los filtros a sus valores por defecto.
  5. **CA5 (por evento).** Cuando el usuario cambia un filtro, Abasto debe recordarlo por usuario en el navegador para su próxima visita; si el navegador no permite guardar, debe usar los valores por defecto sin mostrar un error.
  6. **CA6 (por evento).** Cuando el usuario pulsa "Exportar a Excel", Abasto debe generar con el trabajo `documentos.exportar` (`POST /api/v1/exportaciones`) y las reglas de 06 RF-SEG-016 (texto con `write_string`, sin fórmulas ni URL) un archivo .xlsx con todas las filas que cumplen los filtros (no solo la página visible), con las columnas visibles en el mismo orden, las filas en el orden que dejó el usuario, los códigos como celdas de texto y una primera fila con la fecha de datos y los filtros aplicados.
  7. **CA7 (no deseado).** Si la exportación falla, entonces Abasto debe mostrar "No pude generar el archivo. Intenta de nuevo." y no debe entregar un archivo parcial.
  8. **CA8 (ubicuo).** La API debe aplicar las sucursales visibles del contexto C7 a la lista, a las tarjetas y a la exportación, ignorando cualquier sucursal que venga del cliente.
- **Fuentes:** [ESP Recorrido 5] ("lista filtrable por proveedor, sucursal y clases"); [PIF §2.1.2] (A:services/sugerido_service.py:1762-1771: "un desplegable que se achica según lo que ya se filtró no deja volver atrás"; A:services/sugerido_service.py:228-236: la búsqueda anula "solo pedir", comprobados); [PIF §2.1.7] (A:routers/sugerido.py:184-192: exportar lo filtrado y restricción por sucursal siempre en el servidor, comprobado); [EXP §9.2] (códigos como texto); 00 C7.
- **Relacionados:** RF-SUG-002.CA5.

#### RF-SUG-005 · Política de cada producto y su porqué

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada fila dice en palabras cómo se repone ese producto (uno de los cuatro modos o "no comprar"), con qué números y de dónde viene la regla. El usuario ve la política y su porqué, no la celda de la segmentación.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar la política del par con el texto de la tabla 3.1-C según `modo` y `variante` de C2, con los valores de R, s y S del resultado del par y, para `minimo_fijo`, la fecha `revisar_en` de la política efectiva (03).
  2. **CA2 (ubicuo).** Abasto debe mostrar de dónde viene la política con el texto que entrega 03 para `origen_politica` y `paso_arbol` (por ejemplo "Regla del proveedor {P}" o "Regla general de la empresa"), sin reescribirlo.
  3. **CA3 (ubicuo).** Abasto debe mostrar como porqué el texto del paso de la explicación C3 que decidió la política (`paso_arbol`), con sus números tal como vienen de 03.
  4. **CA4 (ubicuo).** Abasto no debe mostrar como porqué la combinación de clases (por ejemplo "F-A × V-B"); las clases solo aparecen como columnas opcionales, como filtros y en el detalle.
  5. **CA5 (ubicuo).** Abasto debe mostrar el nivel de servicio como "{CSL}%: te quedarías sin stock unas {quiebres_esperados_anio} veces al año" y, si el producto es crítico, agregar "Producto crítico: nunca baja de su piso".
  6. **CA6 (opcional).** Donde el usuario sea Administrador, Abasto debe ofrecer "Cambiar política", que abre la pantalla de políticas de 03 con el par ya elegido; para el Comprador y el Encargado esa acción no debe aparecer.
- **Fuentes:** [ESP Motor] ("cada producto con política explícita"; "el usuario ve la política y su porqué, no la celda"); [EXP §2.9] (Abastin muestra de dónde salió cada política); [EXP §2.10 Paso 10] (quiebres esperados al año) y [EXP §2.10 Paso 15]; 00 §4.8.
- **Relacionados:** C2 (`modo`, `variante`, `origen_politica`, `paso_arbol`, `csl_objetivo`, `quiebres_esperados_anio`), C3.

**Tabla 3.1-C. Textos de la política**

| `modo` / `variante` | Texto en pantalla |
|---|---|
| `periodico` / `rs` | "Pedido periódico: cada {R} días hábiles completas hasta {S} u." |
| `periodico` / `rss` | "Pedido periódico con lote mínimo: revisas cada {R} días hábiles y pides solo si bajas de {s} u; entonces completas hasta {S} u." |
| `minimo_maximo` | "Mínimo y máximo: cuando bajas de {s} u, completas hasta {S} u. Se revisa todos los días." |
| `contra_pedido` | "Contra pedido: no mantienes stock; lo compras cuando un cliente lo pide." |
| `minimo_fijo` | "Mínimo fijo: mantienes {S} u. Se revisa el {revisar_en}." |
| `no_comprar` | "No comprar: {motivo en palabras de 03}." |

#### RF-SUG-006 · Semáforo de confianza y sugerencia referencial

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada par muestra qué tan firme es su número según sus datos. En rojo la sugerencia es "referencial": se puede usar, pero hay que confirmarla línea por línea antes de comprar, y Abasto dice qué corregir para que deje de serlo.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar el `semaforo` de C2 con ícono y texto, nunca solo con color: verde "Confiable", amarillo "Con supuestos", rojo "Referencial".
  2. **CA2 (ubicuo).** Abasto debe mostrar en el detalle del par los motivos del color que entrega 03 y, en amarillo, cuáles valores por defecto se usaron (por ejemplo "plazo por defecto de {plazo_defecto_dias_habiles} días hábiles: todavía no hay 3 recepciones").
  3. **CA3 (por estado).** Mientras un par esté en rojo, Abasto debe mostrar en su detalle el texto "Para {producto} todavía no te puedo dar un número firme: {motivo}." y la acción concreta que propone 03 (contar el producto, confirmar el factor de la caja o registrar una recepción atrasada).
  4. **CA4 (por evento).** Cuando se agrega a una OC un par en rojo, Abasto debe crear la línea con `es_referencial` = verdadero y la etiqueta "Por confirmar", y no debe permitir pedir aprobación de esa OC mientras la línea no tenga `referencial_confirmada_por` (RF-COM-006.CA2).
  5. **CA5 (por evento).** Cuando el usuario pulsa "Revisé este número" en una línea por confirmar, Abasto debe guardar su usuario en `referencial_confirmada_por` y quitar la etiqueta.
  6. **CA6 (ubicuo).** Abasto debe mostrar en el resumen superior la línea "Referenciales: {n} productos" cuando n > 0, con un enlace que aplica el filtro de confianza roja.
- **Fuentes:** [ESP Motor] ("semáforo de confianza"); [EXP §9.1]; [EXP §2.10 Paso 0] ("la sugerencia sale como referencial y se confirma línea por línea"); [PIF §3 punto 3] ("nunca solo el color").
- **Relacionados:** claves `semaforo_verde_*` y `semaforo_rojo_*` (03); RF-COM-006.

#### RF-SUG-007 · Detalle de una sugerencia con la explicación paso a paso

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** al abrir un par se ve la cadena de reglas y números que llevó al sugerido, en palabras, más lo que ya viene en camino, la venta de los últimos meses y los ajustes vigentes. Abasto muestra la explicación que guardó el motor y nunca la recalcula.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar los pasos de la explicación C3 del par en su orden, cada uno con su `texto` tal como lo entrega 03, sin recalcular ni reescribir sus números.
  2. **CA2 (ubicuo).** Abasto debe mostrar el desglose de la posición en una línea: "{a} para vender + {T} en camino = {IP} u. Vendes {DD} u por día hábil, así que te alcanza para {IP/DD} días hábiles.", sin mostrar nunca una resta que dé negativo.
  3. **CA3 (ubicuo).** Abasto debe listar las líneas de OC en `enviada` o `recepcion_parcial` y los traslados en `enviado` hacia el par, con número, estado, saldo, fecha esperada y la marca de atraso.
  4. **CA4 (ubicuo).** Abasto debe mostrar la venta neta en unidades de cada uno de los últimos `historia_minima_meses` (12) meses cerrados del par, según el mapeo de documentos de 02, con la marca de mes censurado que entregue 03.
  5. **CA5 (ubicuo).** Abasto debe mostrar los ajustes vigentes del par con frase, valor, aporte, motivo, autor y vencimiento, y las acciones "Ajustar" (RF-SUG-010) y "Agregar a una OC" (RF-COM-001) según el rol (RF-SUG-009).
  6. **CA6 (opcional).** Donde el resultado del par tenga `fuente_abastecimiento` = `bodega_central`, Abasto debe mostrar "Esta sucursal se abastece desde {bodega central}: lo que falta llega por traslado, no por compra."
  7. **CA7 (opcional).** Donde la empresa tenga la función `abastin_permanente`, Abasto debe mostrar "Preguntar a Abastin", que abre una conversación con el par como contexto (05).
  8. **CA8 (no deseado).** Si la explicación del par no existe o viene vacía, entonces Abasto debe mostrar "No hay explicación para este número. Ya avisamos al equipo de Abasto." y registrar el error en el monitoreo (06).
- **Fuentes:** [ESP Recorrido 5] ("explicación en palabras de cada número"); 00 C3; [PMC §8.2] (el texto se genera desde los intermedios guardados, nunca recalculando: A:canal_digital/paso_a_paso.py:3-7); [PIF §2.1.5]; [PIF §3 punto 1] (nunca mostrar la resta cruda que da negativo).
- **Relacionados:** C2, C3, C5.

#### RF-SUG-008 · Marcas "ya en una OC" y "pedido después del cálculo"

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** un producto que ya está en un borrador, o que se pidió después de que corrió el cálculo, no se vuelve a sugerir como si nada. Abasto lo marca con el número de la OC y lo saca del total a comprar, para evitar la doble compra.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe marcar "Ya en la OC N° {numero}" todo par incluido en una OC en `borrador`, `por_aprobar` o `aprobada` con destino en esa sucursal, según el estado de las OC al momento de mostrar la pantalla y aunque la corrida vigente sea anterior.
  2. **CA2 (ubicuo).** Abasto debe marcar "Pedido después del cálculo: OC N° {numero} enviada el {fecha_envio}" todo par incluido en una OC cuyo `enviada_en` sea posterior al `iniciada_en` de la corrida vigente.
  3. **CA3 (ubicuo).** Abasto debe marcar "Recibido después del cálculo" todo par con una recepción creada después del `iniciada_en` de la corrida vigente.
  4. **CA4 (ubicuo).** Abasto debe excluir los pares con las marcas de CA1 y CA2 de "Cuánto comprar" (RF-SUG-002.CA2) y de la creación de borradores (RF-COM-001.CA3).
  5. **CA5 (por evento).** Cuando el usuario agrega a mano a una OC un par marcado, Abasto debe advertir "Este producto ya está en la OC N° {numero}. ¿Lo agregas igual?" y agregarlo solo si el usuario confirma.
  6. **CA6 (ubicuo).** Abasto debe ocultar los pares marcados por CA1 y CA2 salvo que esté activada la casilla "Incluir lo que ya está en una OC".
- **Fuentes:** [EXP §1 punto 1]; [EXP §2.1]; [EXP §7.1] (el borrador marca el producto "ya en borrador"); [EXP §7.3] (sin OC hay doble compra); 00 §4.3 ("Ya en borrador"); [PIF §2.2.4] (A:services/oc_service.py:1-8: sin una señal de compra "se compraba dos veces", comprobado).
- **Relacionados:** C2 (`es_ya_en_borrador`), C5; campo nuevo `orden_compra.enviada_en`.

#### RF-SUG-009 · Permisos y plan en la pantalla de sugerencias

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Administrador y el Comprador ven todo y actúan; el Encargado solo mira sus sucursales; el super-admin solo entra con acceso de soporte. En el plan Gratis no aparece nada de la red.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe permitir a Administradores y Compradores ver todas las sucursales, ajustar, recalcular y crear borradores de OC desde la pantalla de sugerencias, y [E4] priorizar con un tope de compra (RF-SUG-016).
  2. **CA2 (por estado).** Mientras el usuario sea Encargado de sucursal, Abasto debe mostrar solo los pares de sus sucursales, sin las acciones "Ajustar", "Agregar a una OC", "Crear borradores de OC" ni "Recalcular" ([E4] ni "Tengo un tope de compra"), y la API debe rechazar esas acciones con el mensaje de permisos de §3.0. El Encargado no ajusta ni aprueba, pero sí pide productos para su sucursal (RF-COM-036).
  3. **CA3 (por estado).** Mientras el super-admin tenga un acceso de soporte `autorizado` para la empresa, Abasto debe mostrarle la pantalla en solo lectura; sin acceso vigente, la API debe rechazar la consulta.
  4. **CA4 (opcional).** Donde la empresa no tenga la función `red_multisucursal`, Abasto debe ocultar el filtro de sucursal, la vista "Traslados" y todo texto sobre la bodega central.
  5. **CA5 (opcional).** Donde la empresa tenga la función `red_multisucursal`, Abasto debe ofrecer dos vistas: "Compras", con los pares de `fuente_abastecimiento` `directa` o `contra_pedido` (incluida la fila de la bodega central), y "Traslados" (RF-TRA-001).
- **Fuentes:** [ESP Roles]; [ESP Motor] ("en el plan gratis la lógica de red está apagada"); 00 §7.1, §9; 00 C6 y C7; [PIF §2.1.4] (pestañas por proceso solo para empresas con bodega central).
- **Relacionados:** `acceso_soporte`; funciones `red_multisucursal`, `abastin_permanente`.

### 3.2 Ajustes manuales y reglas recurrentes

Ruta web de la lista de ajustes y reglas: `/ajustes`. El ajuste nunca cambia el resultado del motor (00 §4.8): se suma encima, se guarda con su motivo y se mide después (RF-IND-008).

#### RF-SUG-010 · Ajuste manual con una de tres frases y motivo obligatorio

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Comprador o el Administrador cambia lo que se compra de un par completando una frase (no combinando casillas) y eligiendo un motivo con un clic. Antes de guardar ve cuánto se compra hoy con el ajuste y para cuántos días alcanza.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Administrador o un Comprador pulsa "Ajustar" en un par, Abasto debe ofrecer tres frases: (a) "Quiero {N} unidades más, una sola vez" (`modo` = `unidades`, N entero distinto de 0; si N es negativo el texto dice "{|N|} unidades menos"); (b) "Quiero que nunca haya menos de {N} unidades" (`nivel_objetivo`, N > 0); (c) "Quiero que siempre alcance para {N} días hábiles de venta" (`dias_cobertura`, N entero > 0).
  2. **CA2 (ubicuo).** El motivo es opcional (decisión del fundador, bloque 4): comprar más o menos que lo sugerido no pide justificarse. Si la cantidad pasa del doble de lo sugerido, Abasto debe mostrar el aviso suave "Estás pidiendo más del doble de lo que sugiere Abasto. Es tu decisión; si nos cuentas por qué, aprendemos de tus compras." sin impedir guardar. El ajuste se audita con su valor anterior y nuevo (`sugerencia.ajustada`) y cuenta para la adherencia (RF-IND-008).
  3. **CA3 (ubicuo).** Abasto debe mostrar antes de guardar la línea "{a} para vender · {T} en camino · Abasto ya pide {sugerido} · vendes {DD} por día hábil" y el resultado "Con este ajuste compras {Q} u hoy, que te alcanzan para {(IP + Q)/DD} días hábiles.", calculado con la regla de RF-SUG-011.
  4. **CA4 (no deseado).** Si la frase es `dias_cobertura` y el par tiene DD = 0 o sin dato, entonces Abasto debe impedir guardar con "Este producto no tiene venta registrada: no puedo pasar días a unidades. Usa 'que nunca haya menos de N unidades'."
  5. **CA5 (por estado).** Mientras la frase sea `nivel_objetivo` y hoy no agregue nada, Abasto debe permitir guardarla y mostrar "Hoy no agrega nada: ya tienes {IP} u. Queda vigente hasta el {vence_en} y pedirá cuando bajes de {N} u."
  6. **CA6 (por evento).** Cuando ya existe un ajuste individual vigente para el mismo par, Abasto debe mostrarlo y preguntar "Reemplazarlo" (el anterior pasa a `archivado`) o "Sumar los dos", con "Reemplazarlo" marcado por defecto.
  7. **CA7 (ubicuo).** Abasto debe proponer como `vence_en` el fin del día (America/Santiago) de hoy + `ajuste_vigencia_defecto_dias_corridos` (7) días corridos, con las opciones 14 días, 30 días y "sin vencimiento".
  8. **CA8 (no deseado).** Si el producto o la sucursal no existen, están eliminados o no son visibles para el usuario, entonces la API debe rechazar el ajuste sin crear nada.
- **Fuentes:** [ESP Recorrido 5] ("ajuste manual con motivo"); [PIF §2.2.1] (A:services/modelo_negocio.md:143-158: las tres frases, "reemplazar o sumar", vencimiento de 7 días con opciones 14, 30 o nunca, comprobado); [EXP §8.9] (pedir un motivo; los ajustes hacia arriba y hacia abajo se miden por separado); [EXP §11 pregunta 51]; 00 §4.8.
- **Relacionados:** `ajuste_manual`; clave nueva `ajuste_vigencia_defecto_dias_corridos` (§8).

#### RF-SUG-011 · Aporte de cada ajuste y cantidad a comprar

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** lo que agrega cada ajuste vigente lo recalcula el motor con los datos de cada cálculo nuevo, con la fórmula y el redondeo de 03 (RF-MOT-120, dueño del cálculo según 00 §1.2). Este requisito define cómo Abasto toma y muestra ese resultado. Así un "nunca menos de 12" no vuelve a pedir lo que ya viene en camino, y dos ajustes sobre el mismo par no piden dos veces lo mismo.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando una corrida `diaria` o `manual` termina `exitosa`, el motor debe calcular el `aporte` [u] y la `cantidad_resultante` [u] de cada ajuste `vigente` de la empresa con la fórmula de RF-MOT-120 (03 §3.13): dentro de cada par, en orden de creación, cada ajuste parte de la base acumulada (sugerido más los aportes de los ajustes anteriores del par) y su resultado se redondea con u = 0 (RF-MOT-101).
  2. **CA2 (ubicuo).** Abasto debe tomar como cantidad a comprar del par Q = máx(0, `cantidad_resultante` del último ajuste vigente del par en orden de creación) [u], sin volver a calcularla ni a redondearla.
  3. **CA3 (ubicuo).** Abasto debe dar, con DD = 0,8 u/día hábil, a = 5, T = 2 (IP = 7), sugerido = 3 y sin MOQ ni múltiplo: "7 unidades más" → Q = 10; "nunca menos de 12" → aporte 2, Q = 5; "alcance para 30 días hábiles" → aporte techo(24) − 7 − 3 = 14, Q = 17; y con dos ajustes "nunca menos de 12" en el mismo par (RF-SUG-010.CA6, "Sumar los dos"), aportes 2 y 0, Q = 5 (GD-43 y su variante).
  4. **CA4 (por evento).** Cuando se crea, reemplaza o archiva un ajuste, Abasto debe recalcular en el momento el aporte y la Q de ese par con la misma fórmula y la corrida vigente (RF-MOT-120.CA5), sin esperar una corrida nueva.
  5. **CA5 (ubicuo).** Abasto debe mostrar en la fila y en el detalle "Abasto pide {sugerido} · tu ajuste {+/−aporte} ({motivo}) · compras {Q}".
  6. **CA6 (opcional).** Donde el resultado del par tenga `fuente_abastecimiento` = `bodega_central`, Abasto debe aplicar Q a la cantidad a trasladar desde la bodega central (RF-TRA-002) y no debe usarla para crear una OC.
  7. **CA7 (no deseado).** Si el par de un ajuste vigente no tiene fila en la corrida vigente (por ejemplo, el producto se eliminó del maestro), entonces Abasto debe dejar su aporte en 0 y mostrar el ajuste con la marca "Sin efecto: este producto no está en el último cálculo".
  8. **CA8 (no deseado).** Si el cálculo del aporte de un par falla, entonces el motor debe conservar el último `aporte` y la última `cantidad_resultante` buenos del par, Abasto debe mostrarlos con la marca "No pude recalcular este ajuste" y el error debe quedar en el monitoreo.
- **Fuentes:** RF-MOT-120 y 03 §3.13 (fórmula con base acumulada y redondeo con u = 0); 00 §1.2 (el cálculo es de 03); [PMC §3.6] ("Otras reglas que la plataforma aplica encima": las tres frases y sus fórmulas, A:services/modelo_negocio.md:139-149, con el mismo ejemplo de DD 0,8, stock 5, tránsito 2 y sistema 3); [PIF §2.1.1] (las excepciones deben entrar al cálculo, no a la presentación); 00 §4.8.
- **Relacionados:** `ajuste_manual` (campo nuevo `aporte`, `cantidad_resultante`), RF-SUG-002, RF-MOT-120, GD-43 (03).

#### RF-SUG-012 · Vencimiento, cierre por OC y archivo de los ajustes

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** un ajuste de "una sola vez" se cierra solo cuando su compra sale en una OC enviada, o vence; nunca queda pidiéndose para siempre por omisión. Nada se borra: los ajustes terminados quedan en un historial.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando llega el `vence_en` de un ajuste `vigente`, Abasto debe pasarlo a `vencido` y dejar su aporte fuera de Q desde ese momento.
  2. **CA2 (por evento).** Cuando una OC pasa a `enviada` con una línea del mismo producto y con la misma sucursal de destino que un ajuste `vigente` de modo `unidades`, Abasto debe pasar el ajuste a `cerrado_por_oc` y guardar la línea de OC que lo cerró en `orden_compra_linea_id` (00 §5.4).
  3. **CA3 (ubicuo).** Abasto no debe cerrar por OC los ajustes de modo `nivel_objetivo` ni `dias_cobertura`: siguen vigentes hasta su `vence_en`, y su aporte baja solo cuando sube la posición.
  4. **CA4 (por evento).** Cuando un Administrador o un Comprador pulsa "Quitar ajuste", Abasto debe pasarlo a `archivado`, sin borrarlo, y recalcular Q del par (RF-SUG-011.CA4).
  5. **CA5 (ubicuo).** Abasto debe mostrar en la pestaña "Historial" de `/ajustes` los ajustes `vencido`, `archivado` y `cerrado_por_oc`, con filtro por fecha y, para los cerrados por OC, el número de la OC que los cerró.
  6. **CA6 (ubicuo).** Abasto debe tratar `vence_en` como inclusivo en America/Santiago: un ajuste que vence el 10-11-2026 suma durante todo ese día y deja de sumar a las 00:00 del 11-11-2026.
- **Fuentes:** 00 §6.8 (estados de `ajuste_manual`); [PIF §2.2.4] (A:services/oc_service.py:1-8 y A:services/modelo_negocio.md:153-160: cierre por OC, archivar y no borrar, comprobado); [PIF §2.2.1] (fecha límite inclusiva en hora local).
- **Relacionados:** campo nuevo `ajuste_manual.cerrado_por_orden_compra_id`; RF-COM-011.CA3, RF-COM-012.CA1.

#### RF-SUG-013 · Crear una regla recurrente individual o por grupo

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una regla repite un ajuste cada N días corridos hasta una fecha, para un par o para todos los pares que cumplan unos filtros (por ejemplo, "cada 14 días, que alcance para 20 días de venta en los productos del proveedor X en la sucursal Y"). La fecha de término es obligatoria para que ninguna regla quede sumando olvidada.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Administrador o un Comprador crea una regla, Abasto debe pedir el alcance (`individual` con producto y sucursal, o `grupo` con los filtros de RF-SUG-004.CA1 salvo la búsqueda), una de las tres frases de RF-SUG-010.CA1 con su N, el motivo (código y texto si es `OTRO`), `cada_dias_corridos` (entero ≥ 1) y `fecha_fin`.
  2. **CA2 (ubicuo).** Abasto debe proponer como `fecha_fin` hoy + `regla_recurrente_fin_defecto_dias_corridos` (90) días corridos, y la API debe rechazar una regla sin `fecha_fin` o con `fecha_fin` anterior a hoy.
  3. **CA3 (ubicuo).** Abasto debe mostrar antes de guardar una regla de grupo a cuántos pares aplica hoy y cuánto agregaría hoy en unidades y en $ (Σ aporte × v).
  4. **CA4 (no deseado).** Si los filtros de una regla de grupo no calzan con ningún par visible para el usuario, entonces Abasto debe impedir guardarla con "Estos filtros no calzan con ningún producto."
  5. **CA5 (por evento).** Cuando un Administrador o un Comprador pausa una regla, Abasto debe dejarla con `activa` = falso y archivar sus ajustes vigentes; cuando la reactiva, debe fijar `proxima_ejecucion` en la fecha de datos de la siguiente corrida exitosa.
  6. **CA6 (por evento).** Cuando un Administrador o un Comprador elimina una regla, Abasto debe dejarla con `activa` = falso y `eliminado_en`, archivar sus ajustes vigentes y conservarla en el historial.
  7. **CA7 (por evento).** Cuando se edita una regla, Abasto debe aplicar los cambios desde su próxima ejecución y registrar el antes y el después en la auditoría.
- **Fuentes:** 00 §4.8 y §5.4 (`regla_recurrente`); [PIF §2.2.3] (A:services/recurrentes_service.py:1-13: cada ejecución archiva la instancia anterior; una regla con fecha de término seguía sumando meses después, comprobado); [PIF §2.2.2] (A:services/modelo_negocio.md:165: ajustes para varios productos por filtros, comprobado).
- **Relacionados:** `regla_recurrente` (campo nuevo `motivo_codigo`); clave nueva `regla_recurrente_fin_defecto_dias_corridos` (§8).

#### RF-SUG-014 · Ejecutar las reglas recurrentes después de cada cálculo

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** las reglas se ejecutan al terminar un cálculo bueno, con el stock, el tránsito y el sugerido de ese día, así lo que ya viene en camino no se vuelve a pedir. Cada ejecución reemplaza a la anterior y no se duplica si el trabajo se repite.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando una corrida `diaria` o `manual` termina `exitosa` con `fecha_datos` ≥ `proxima_ejecucion` de una regla activa, el trabajador debe archivar los ajustes vigentes creados por esa regla y crear un ajuste nuevo por cada par que hoy cumpla su alcance, con `regla_recurrente_id`, frase, N, motivo y `vence_en` = mín(siguiente ejecución, `fecha_fin`); el aporte de cada ajuste nuevo lo calcula el motor con RF-MOT-121 y RF-SUG-011.CA1.
  2. **CA2 (ubicuo).** El trabajador debe fijar la nueva `proxima_ejecucion` con la regla de 03 §3.13 y RF-MOT-121, que es la única fuente de esa regla. Ejemplo: con `proxima_ejecucion` = 01-11-2026, `cada_dias_corridos` = 7 y una corrida con `fecha_datos` = 20-11-2026, la nueva es el 22-11-2026 (y no el 08-11-2026).
  3. **CA3 (ubicuo).** El trabajador debe crear como máximo una tanda de ajustes por regla y por fecha de ejecución, aunque la misma corrida se procese más de una vez.
  4. **CA4 (no deseado).** Si una regla de frase `dias_cobertura` alcanza pares con DD = 0, entonces el trabajador debe omitirlos y la regla debe mostrar "Omitidos por no tener venta: {n}".
  5. **CA5 (por evento).** Cuando la `fecha_datos` de una corrida exitosa es posterior a la `fecha_fin` de una regla, el trabajador debe dejarla con `activa` = falso.
  6. **CA6 (no deseado).** Si la ejecución de una regla falla, entonces el trabajador debe dejar sus ajustes anteriores vigentes hasta su `vence_en`, reintentarla en la siguiente corrida exitosa y registrar el error en el monitoreo.
- **Fuentes:** [PIF §2.2.3] (A:services/recurrentes_service.py:1-13; el procesamiento lo dispara el final de la corrida, comprobado); [PMC §3.6] ("recalculadas a diario"); 00 §6.4; RF-MOT-121.CA3 (las reglas, sus estados y sus pantallas los define 04; el cálculo, 03).
- **Relacionados:** RF-SUG-011, RF-MOT-121, GD-55 (03).

#### RF-SUG-015 · Pantalla de ajustes y reglas con su aporte

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una sola pantalla lista los ajustes vigentes, las reglas y el historial, y responde la pregunta que importa: ¿esto está sirviendo o es peso muerto?
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar en `/ajustes` tres pestañas: "Vigentes" (ajustes individuales), "Reglas" (activas y pausadas) e "Historial" (RF-SUG-012.CA5), con producto y sucursal o filtros, frase, motivo, autor, fecha de creación, vencimiento y aporte de hoy en unidades y en $.
  2. **CA2 (ubicuo).** Abasto debe mostrar en cada regla de grupo "Aporta en {n} de {m} productos" y, al abrirla, la lista de sus pares con el estado "Aporta" (aporte ≠ 0) o "Sin efecto" (aporte = 0).
  3. **CA3 (por evento).** Cuando el usuario pulsa "Exportar a Excel" en una pestaña, Abasto debe generar con `documentos.exportar` y las reglas de 06 RF-SEG-016 un .xlsx con todas sus filas filtradas.
  4. **CA4 (por estado).** Mientras el usuario sea Encargado de sucursal, Abasto no debe mostrar `/ajustes` en el menú y la API debe rechazar su consulta.
- **Fuentes:** [PIF §2.2.5] (A:services/detalle_sugerencia_service.py:1-27: 97 de 262 líneas de una regla no agregaban nada y se veían igual que las que sí, comprobado); 00 §9 (ajustes: Administrador y Comprador).
- **Relacionados:** RF-SUG-010 a RF-SUG-014.

### 3.3 Priorizar cuando no alcanza la caja (etapa 4)

La lista priorizada para un tope de compra va en la etapa 4 [PROPUESTA], junto con el tope de presupuesto que el fundador puso en esa etapa [ESP Etapas] y que 03 especifica en RF-MOT-203 (priorización por margen en riesgo sobre costo con los críticos primero). Es la recomendación de 03 a su pregunta F-13, aunque la investigación la pone en la etapa 1 [EXP §12 brecha 26], y es la única decisión abierta sobre este tema (§8 punto 17, §11 pregunta 11). Sus pantallas y acciones (RF-SUG-016 y RF-SUG-017) están en la sección 10; los números los calcula el motor con RF-MOT-203 y este capítulo no los repite. Si el fundador la adelanta a la etapa 1, ambos requisitos vuelven a esta sección con etapa 1 y 03 cambia a la vez la etapa de RF-MOT-203.

### 3.4 Armado de órdenes de compra

Ruta web: `/ordenes-compra` (lista) y `/ordenes-compra/{numero}` (detalle). Una OC es siempre para un proveedor y una sucursal de destino (00 §4.9). Su número es correlativo por empresa, se asigna al crearla y nunca se reutiliza.

#### RF-COM-001 · Crear borradores de OC desde las sugerencias

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** con un clic, lo que hay que comprar se agrupa en una OC en borrador por proveedor y sucursal de destino. La OC trae exactamente las mismas cantidades que muestra la lista, ajustes incluidos.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Administrador o un Comprador selecciona filas (o "todas las filtradas") y pulsa "Crear borradores de OC", Abasto debe agrupar los pares con Q > 0 y `fuente_abastecimiento` `directa` o `contra_pedido` por proveedor del par × sucursal, y por cada grupo agregar las líneas a la OC en `borrador` más reciente de ese proveedor y destino o, si no existe, crear una OC nueva en `borrador` con `origen` = `abasto` y `corrida_id` de la corrida vigente.
  2. **CA2 (ubicuo).** Abasto debe crear cada línea con `producto_id`, `factor` de `producto_proveedor`, `cantidad_unidades_compra` = `sugerido_unidades_compra` de C2 (o, si el par tiene ajustes, Q de RF-SUG-011.CA2, que el motor ya entrega redondeada a MOQ y múltiplo, expresada en unidades de compra), `cantidad` = `cantidad_unidades_compra` × `factor` [u], `costo_unitario_clp` = v, `cantidad_sugerida` = `sugerido` de C2, `resultado_motor_id` y, si Q ≠ `sugerido`, `motivo_cambio` = el motivo del ajuste que más aporta.
  3. **CA3 (ubicuo).** Abasto debe saltar los pares con las marcas de RF-SUG-008 y mostrar "{n} productos ya estaban en otra OC y no se agregaron."
  4. **CA4 (no deseado).** Si un par no tiene proveedor, entonces Abasto no debe crear una línea para él y debe mostrar "{n} productos no tienen proveedor: asígnalo en el maestro de productos." con un enlace a ese maestro (02).
  5. **CA5 (opcional).** Donde la empresa tenga la función `red_multisucursal`, Abasto no debe crear OC para pares de `fuente_abastecimiento` = `bodega_central` y debe mostrar "{n} productos se abastecen desde la bodega central: revísalos en Traslados."
  6. **CA6 (ubicuo).** Abasto debe crear las líneas de pares en semáforo rojo según RF-SUG-006.CA4.
  7. **CA7 (no deseado).** Si la creación falla para algún grupo, entonces la API no debe dejar ninguna OC ni línea de esa operación y Abasto debe mostrar "No pude crear los borradores. No se guardó nada; intenta de nuevo."
  8. **CA8 (por estado).** Mientras la empresa esté en modo sombra (RF-IND-011), Abasto debe deshabilitar "Crear borradores de OC" con el texto "En modo sombra compras como siempre. Puedes crear una OC a mano."
- **Fuentes:** [ESP Recorrido 6] ("órdenes de compra agrupadas por proveedor"); [ESP Planes] (OC con su ciclo completo dentro de Abasto); 00 §6.1 ((nueva) → `borrador`); [PIF §2.3.1] (A:services/compras_service.py:1-15: el carro por proveedor usaba otra resolución y "traía menos que la grilla", comprobado); [PIF §2.3.2] (la OC debe nacer en la plataforma).
- **Relacionados:** `orden_compra`, `orden_compra_linea`; RF-SUG-011, RF-COM-003.

#### RF-COM-002 · Crear una OC a mano y editar el borrador

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Comprador también puede armar una OC desde cero (por ejemplo, un pedido especial o lo que compra como siempre durante el modo sombra) y editar cualquier borrador antes de pedir aprobación.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Administrador o un Comprador pulsa "Nueva OC", Abasto debe pedir el proveedor (del maestro), la sucursal de destino (entre las visibles) y líneas que se agregan buscando el producto por código, código del proveedor o descripción, con su cantidad en unidades de compra.
  2. **CA2 (ubicuo).** Abasto debe tomar el factor, el MOQ y el múltiplo de la línea de `producto_proveedor` de ese proveedor, y copiar en la línea `costo_unitario_clp` = `costo_compra_clp` / `factor` [CLP por unidad base] (por ejemplo, 12.000 por una caja de 12 da 1.000 por unidad base, y 2 cajas dan una línea de 24.000); si no existe, debe usar factor 1, sin MOQ ni múltiplo, el costo de `producto.costo_unitario_clp` y la bandera de línea `SIN_CONDICIONES_PROVEEDOR` con su texto del catálogo de 03 (§5.6: "No tengo las condiciones de compra de este producto con {proveedor}: uso 1 unidad por unidad de compra.").
  3. **CA3 (ubicuo).** Abasto debe llenar `cantidad_sugerida` y `resultado_motor_id` de una línea agregada a mano con el resultado del par en la corrida vigente si existe, y dejarlos nulos si no existe.
  4. **CA4 (por estado).** Mientras una OC esté en `borrador`, Abasto debe permitir a un Administrador o a un Comprador agregar y quitar líneas, cambiar cantidades, cambiar el proveedor o el destino (recalculando las condiciones de cada línea) y escribir `notas` para el proveedor, como texto plano de hasta `oc_notas_max_caracteres` (500) caracteres; la API debe rechazar un texto más largo.
  5. **CA5 (no deseado).** Si se agrega un producto que ya está en la misma OC, entonces Abasto debe sumar la cantidad a la línea existente y no crear una segunda línea.
  6. **CA6 (no deseado).** Si el producto no existe o está eliminado del maestro, entonces la API debe rechazar la línea.
  7. **CA7 (ubicuo).** Abasto debe mostrar en el borrador el total neto, el IVA con `iva_tasa` y el total con IVA, recalculados con cada cambio.
- **Fuentes:** 00 §6.1 (OC "a mano"); [EXP §7.3 punto 1] (las OC se crean en Abasto); 00 §3.3 (IVA solo para mostrar).
- **Relacionados:** campo `orden_compra.notas` (00 §5.3); bandera de línea `SIN_CONDICIONES_PROVEEDOR` (§5.6); clave nueva `oc_notas_max_caracteres` (§8).

#### RF-COM-003 · Cantidades en unidades de compra con MOQ y múltiplo

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada línea se ve como la vende el proveedor (cajas, sacos, rollos) y como la cuenta la pyme (unidades), y una cantidad que el proveedor no acepta no pasa a aprobación sin que alguien lo explique. El error de unidad es el que más multiplica una compra.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar cada línea con su cantidad en unidades de compra, su equivalente en unidades base ("2 cajas de 12 = 24 u"), el precio por unidad de compra = `costo_unitario_clp` × `factor` y el subtotal.
  2. **CA2 (ubicuo).** La API debe aceptar en `cantidad_unidades_compra` solo enteros > 0, salvo que 02 marque la unidad de compra del producto como fraccionable, y debe guardar `cantidad` = `cantidad_unidades_compra` × `factor`.
  3. **CA3 (por evento).** Cuando el usuario cambia la cantidad de una línea y `cantidad` queda bajo el MOQ o no es múltiplo del `multiplo`, Abasto debe mostrar "{proveedor} vende este producto con un mínimo de {MOQ} u y de a {múltiplo} u" y ofrecer las cantidades válidas más cercanas hacia arriba y, si existe una ≥ MOQ, hacia abajo.
  4. **CA4 (no deseado).** Si una línea queda bajo el MOQ o fuera del múltiplo, entonces Abasto debe impedir pedir aprobación de la OC, salvo que el usuario marque en esa línea "El proveedor aceptó esta cantidad" con un texto no vacío, que se guarda en `tiene_excepcion_proveedor` y `excepcion_texto`, agrega a la línea la bandera `EXCEPCION_PROVEEDOR` (§5.6) y se muestra al Administrador al aprobar.
  5. **CA5 (ubicuo).** Abasto debe mostrar en la línea la bandera `MOQ_EXCESIVO` de C2 con su texto y sus opciones tal como las entrega 03.
  6. **CA6 (ubicuo).** Abasto debe ofrecer 12 u como única cantidad válida más cercana a una cantidad escrita de 8 u con MOQ = 10 u y múltiplo = 6 u, porque hacia abajo no hay una ≥ 10 u.
- **Fuentes:** [ESP Recorrido 6] ("respetando mínimos y múltiplos"); [ESP Motor] ("unidades de compra, factor, MOQ, múltiplos y redondeo"); [EXP §7.7]; [EXP §7.8]; [EXP §9.5]; 00 §3.5; [PMC §6.3] (ejemplo del motor secundario con mínimo 10 y múltiplo 6 → 12).
- **Relacionados:** `producto_proveedor` (02); campos nuevos de línea `tiene_excepcion_proveedor`, `excepcion_texto`.

#### RF-COM-004 · Monto mínimo del proveedor y relleno

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** si una OC no llega al monto mínimo del proveedor (o al umbral de flete gratis), Abasto lo dice y propone completarlo con productos que igual se iban a pedir pronto, solo si adelantarlos cuesta menos que el flete. Nunca saca ni agrega líneas en silencio.
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras el total neto de una OC en `borrador` sea menor que el `monto_minimo_clp` del proveedor, Abasto debe mostrar "Faltan ${G} para el mínimo de ${M} de {proveedor}." con G = M − total neto.
  2. **CA2 (por evento).** Cuando se muestra ese aviso, Abasto debe pedir al motor la propuesta de relleno [03, relleno del monto mínimo] con las líneas de la OC, los pares de ese proveedor y destino en la corrida vigente, M y `costo_flete_clp`, y mostrar la decisión que devuelva: conviene rellenar, conviene esperar o elegir entre opciones con su costo.
  3. **CA3 (por estado).** Mientras la decisión sea "conviene rellenar", Abasto debe mostrar "Te propongo sumar {n} productos que igual ibas a pedir en {d} días: adelantarlos cuesta ${Σc} y te ahorras ${F} de flete." con cada producto y su cantidad adelantada Δ, y los botones "Agregar todos" y "Agregar" por producto.
  4. **CA4 (por evento).** Cuando el usuario agrega un producto del relleno, Abasto debe crear su línea con `es_relleno` = verdadero, `cantidad_sugerida` = Δ y la etiqueta "Relleno del mínimo", respetando MOQ y múltiplo.
  5. **CA5 (por estado).** Mientras la decisión sea "conviene esperar", Abasto debe mostrar "Te conviene esperar al próximo día de pedido de {proveedor} ({fecha}): ninguno de estos productos se queda sin stock antes." y permitir seguir con la OC igual; y mientras sea "elegir", debe mostrar "Si esperas, {n} productos se quedan sin stock antes del {fecha} (margen en riesgo ${X}). Puedes pagar el flete de ${F} o adelantar productos por ${Σc}."
  6. **CA6 (no deseado).** Si el proveedor no tiene `costo_flete_clp`, entonces Abasto debe mostrar los productos candidatos sin recomendar y el texto "No sé cuánto te cobra {proveedor} de flete; agrégalo en el proveedor para saber si conviene rellenar."
  7. **CA7 (no deseado).** Si el cálculo del relleno falla, entonces Abasto debe mostrar "No pude calcular el relleno ahora." y permitir seguir con la OC, sin cambiar sus líneas.
  8. **CA8 (opcional).** Donde 03 entregue para el proveedor el texto del período de revisión efectivo por monto mínimo (Paso 13 punto 1), Abasto debe mostrarlo junto al aviso de CA1.
- **Fuentes:** [ESP Motor] ("relleno del monto mínimo solo si conviene frente al flete"); [EXP §2.10 Paso 13]; [EXP §7.5] ("nunca borrar en silencio, sino mostrar 'faltan $X para el mínimo' y proponer opciones"); [EXP §7.6] (algoritmo y prueba de costo).
- **Relacionados:** `proveedor.monto_minimo_clp`, `proveedor.costo_flete_clp` (02); campo nuevo `orden_compra_linea.es_relleno`; clave `relleno_tope_cobertura` (03).

#### RF-COM-005 · Motivo obligatorio al apartarse de lo sugerido

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** si en la OC alguien cambia lo que sugirió Abasto, elige un motivo con un clic. Eso permite medir después si los cambios humanos ayudaron (RF-IND-008) y muestra al Administrador por qué la OC difiere de la sugerencia.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Si un usuario deja en una línea con `cantidad_sugerida` una `cantidad` distinta, Abasto debe ofrecer el `motivo_cambio` del catálogo de §3.0 como opcional («Motivo (opcional)»; con `OTRO`, `motivo_cambio_texto`) y, sobre el doble de lo sugerido, el mismo aviso suave de RF-SUG-010.CA2, sin impedir guardar (decisión del fundador, bloque 4).
  2. **CA2 (no deseado).** Si un usuario quita de un borrador una línea con `cantidad_sugerida`, entonces Abasto debe pedir un motivo del catálogo y registrarlo en la auditoría con la línea quitada.
  3. **CA3 (ubicuo).** Abasto no debe exigir motivo en las líneas agregadas a mano sin `cantidad_sugerida`, que se cuentan como compra fuera de sugerencia (RF-IND-008.CA3).
  4. **CA4 (ubicuo).** Abasto debe mostrar al Administrador, al aprobar, las líneas cambiadas resaltadas con "Abasto sugería {cantidad_sugerida} · se pide {cantidad} · motivo: {texto}".
- **Fuentes:** [EXP §8.9] (motivo al cambiar la cantidad; atribuir el ahorro solo donde se siguió la sugerencia); [EXP §2.10 Paso 15] ("toda excepción del usuario lleva un motivo"); [ESP Recorrido 5].
- **Relacionados:** campos `orden_compra_linea.motivo_cambio` y nuevo `motivo_cambio_texto`.

### 3.5 Aprobación

#### RF-COM-006 · Pedir aprobación y retirar la solicitud

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Comprador manda el borrador a aprobación cuando está listo; Abasto revisa que no falte nada y avisa a los Administradores. Mientras espera no se edita, y quien la mandó puede retirarla.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Comprador o un Administrador pulsa "Pedir aprobación" en un `borrador`, Abasto debe quitar las líneas con cantidad 0 (diciéndolo), pasar la OC a `por_aprobar` y emitir `oc.por_aprobar` a los Administradores de la empresa.
  2. **CA2 (no deseado).** Si la OC no tiene ninguna línea con cantidad > 0, tiene líneas "Por confirmar" sin `referencial_confirmada_por`, o líneas fuera de MOQ o múltiplo sin la excepción de RF-COM-003.CA4, entonces la API debe rechazar el cambio y Abasto debe listar cada línea pendiente con lo que le falta.
  3. **CA3 (por estado).** Mientras una OC esté en `por_aprobar`, la API debe rechazar todo cambio de sus líneas, cantidades, proveedor, destino o `notas`.
  4. **CA4 (por evento).** Cuando quien la creó (Comprador) o un Administrador pulsa "Retirar", Abasto debe devolver la OC a `borrador` y avisar a los Administradores que la solicitud se retiró.
  5. **CA5 (opcional).** Donde quien arma la OC sea Administrador, Abasto debe ofrecerle "Aprobar" directamente desde `borrador` (transición `borrador` → `aprobada` de 00 §6.1), con las mismas validaciones de CA2.
- **Fuentes:** 00 §6.1 (`borrador` → `por_aprobar`, `por_aprobar` → `borrador` por retiro, `borrador` → `aprobada`); [ESP Roles]; [ESP Recorrido 6] ("aprobación del Administrador"); 00 §11 punto 1.
- **Relacionados:** evento `oc.por_aprobar`.

#### RF-COM-007 · Aprobar o rechazar una OC

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Administrador ve en una bandeja lo que espera su aprobación, revisa la OC con todo lo que se apartó de lo sugerido y la aprueba o la rechaza con un motivo. Puede aprobar las suyas.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar a los Administradores la bandeja "Por aprobar" con número, proveedor, destino, total neto, quién la creó y desde cuándo espera.
  2. **CA2 (ubicuo).** Abasto debe mostrar en la revisión de una OC: total neto, IVA (`iva_tasa`) y total con IVA; las líneas; las cambiadas respecto de lo sugerido con su motivo (RF-COM-005.CA4); las de relleno; las referenciales confirmadas y por quién; las excepciones del proveedor con su texto; las banderas `MOQ_EXCESIVO`, `SIN_CONDICIONES_PROVEEDOR` y `COSTO_SIN_DATO` (§5.6); y el aviso de monto mínimo si aplica.
  3. **CA3 (por evento).** Cuando un Administrador pulsa "Aprobar", Abasto debe pasar la OC a `aprobada`, guardar `aprobada_por` y `aprobada_en` y emitir `oc.aprobada` a quien la creó.
  4. **CA4 (por evento).** Cuando un Administrador pulsa "Rechazar", Abasto debe exigir un motivo no vacío, devolver la OC a `borrador`, guardar el motivo en `motivo_rechazo` y emitir `oc.rechazada` a quien la creó con el texto "Tu OC N° {numero} a {proveedor} volvió a borrador: {motivo}".
  5. **CA5 (no deseado).** Si un Comprador, un Encargado o el super-admin intenta aprobar o rechazar, entonces la API debe rechazar la acción con el mensaje de permisos de §3.0.
  6. **CA6 (no deseado).** Si dos Administradores actúan sobre la misma OC a la vez, entonces la API debe aplicar solo la primera transición y responder a la segunda "Esta OC ya fue {aprobada o rechazada} por {nombre} a las {HH:MM}."
- **Fuentes:** 00 §6.1, §9 y §11 punto 1; [ESP Roles] ("aprueba órdenes de compra").
- **Relacionados:** eventos `oc.aprobada`, `oc.rechazada`; campo nuevo `orden_compra.motivo_rechazo`.

#### RF-COM-008 · Volver a borrador al cambiar una OC aprobada

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** lo que se aprobó es lo que se envía. Si alguien cambia una OC aprobada, vuelve a borrador y necesita una aprobación nueva.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Comprador o un Administrador intenta cambiar líneas, cantidades, proveedor, destino o `notas` de una OC `aprobada`, Abasto debe advertir "Si cambias esta OC, vuelve a borrador y hay que aprobarla de nuevo." y, al confirmar, pasarla a `borrador` con `aprobada_por` y `aprobada_en` vacíos.
  2. **CA2 (ubicuo).** Abasto debe conservar en la auditoría la aprobación anterior (quién y cuándo) aunque la OC vuelva a borrador.
- **Fuentes:** 00 §6.1 (`aprobada` → `borrador`); [EXP §7.1] (si se cambia una OC aprobada vuelve a borrador y requiere reaprobación).
- **Relacionados:** RF-COM-007.

### 3.6 Envío al proveedor

El PDF, el Excel y el correo muestran los mismos datos de la OC en el momento de generarlos (RNF-COM-001). Solo una OC `aprobada` o posterior se puede descargar o enviar al proveedor.

#### RF-COM-009 · Documento PDF de la OC

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** un PDF listo para mandar por correo o por WhatsApp, con todo lo que el proveedor necesita para despachar. No es un documento tributario.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Administrador o un Comprador pulsa "Descargar PDF" en una OC `aprobada`, `enviada`, `recepcion_parcial`, `cerrada` o `cerrada_con_faltante`, Abasto debe generar un PDF con el contenido de la tabla 3.6-A.
  2. **CA2 (no deseado).** Si la OC está en `borrador`, `por_aprobar` o `anulada`, entonces la API debe rechazar la descarga con "Esta OC todavía no está aprobada." o "Esta OC está anulada.", según el caso.
  3. **CA3 (ubicuo).** Abasto debe calcular la "Entrega estimada" del PDF como la fecha de envío (o, si aún no se envía, la fecha de generación) más el plazo L vigente del proveedor para la sucursal de destino [03, plazo vigente], en días hábiles del calendario de esa sucursal, o la `fecha_confirmada` si existe.
  4. **CA4 (no deseado).** Si una línea no tiene costo, entonces el PDF debe mostrar "—" en su precio y subtotal, y el total debe decir "Total sin las líneas sin precio".
  5. **CA5 (no deseado).** Si la generación del PDF falla, entonces Abasto debe mostrar "No pude generar el PDF. Intenta de nuevo." y no debe cambiar el estado de la OC.
  6. **CA6 (ubicuo).** Abasto debe generar el PDF con las reglas de 06 RF-SEG-016: todo texto de la pyme o del proveedor escapado como XML y sin recursos externos (imágenes o enlaces) en el documento.
- **Fuentes:** [ESP Recorrido 6] ("PDF, Excel o correo al proveedor"); 00 §3.3 (IVA solo para mostrar); [PIF §2.3.1] (orden en Excel por proveedor en el prototipo).
- **Relacionados:** campo nuevo `sucursal.direccion` (01); RNF-COM-001.

**Tabla 3.6-A. Contenido del PDF y del Excel de la OC**

| Bloque | Contenido |
|---|---|
| Encabezado | "Orden de compra N° {numero}", fecha de emisión (dd-mm-aaaa), razón social, nombre de fantasía y RUT de la empresa |
| Proveedor | Nombre, RUT y correo de pedidos |
| Despacho | "Despachar a": nombre y dirección de la sucursal de destino; "Entrega estimada: {fecha}" (CA3) |
| Contacto | Nombre y correo del usuario que descarga o envía |
| Líneas | N°, código propio, código del proveedor, descripción, unidad de compra, cantidad en unidades de compra, equivalente en unidades base, precio por unidad de compra [CLP sin IVA], subtotal [CLP sin IVA] |
| Totales | Total neto, IVA (`iva_tasa`), total con IVA |
| Observaciones | `notas` de la OC, si hay, como texto plano |
| Pie | "Documento generado con Abasto. No es un documento tributario." |

#### RF-COM-010 · Planilla Excel de la OC

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** la misma OC en una planilla que el proveedor puede sumar o pegar en su sistema.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Administrador o un Comprador pulsa "Descargar Excel" en una OC de los estados de RF-COM-009.CA1, Abasto debe generar un archivo .xlsx de una hoja con los bloques de la tabla 3.6-A: los datos de encabezado, proveedor, despacho y contacto en las primeras filas, y una fila por línea debajo.
  2. **CA2 (ubicuo).** Abasto debe guardar en la planilla las cantidades, precios y subtotales como celdas numéricas y los códigos (propio y del proveedor) como celdas de texto, para no perder ceros a la izquierda.
  3. **CA3 (no deseado).** Si la OC no está en esos estados, entonces la API debe rechazar la descarga como en RF-COM-009.CA2; y si la generación falla, Abasto debe mostrar "No pude generar el Excel. Intenta de nuevo." sin cambiar el estado.
  4. **CA4 (ubicuo).** Abasto debe generar la planilla con las reglas de 06 RF-SEG-016: todo texto escrito como texto (`write_string`), sin fórmulas ni URL; y en una exportación a CSV, todo texto que empiece con `=`, `+`, `-` o `@` precedido de un apóstrofo.
- **Fuentes:** [ESP Recorrido 6]; [EXP §9.2] (Excel borra los ceros a la izquierda de los códigos); 06 RF-SEG-016.
- **Relacionados:** RNF-COM-001; RF-COM-038 (la misma OC en el formato del sistema de la pyme, no del proveedor).

#### RF-COM-011 · Envío de la OC por correo al proveedor

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** desde Abasto la OC aprobada sale por correo al correo de pedidos del proveedor, con el PDF y el Excel adjuntos; las respuestas del proveedor llegan al correo de quien la envió. Al aceptarse el envío, la OC queda enviada y empieza a contar como "en camino". Como el correo sale desde el dominio de Abasto, nadie escribe un destinatario libre al enviar: así Abasto no sirve para mandar correos a terceros (RF-COM-024).
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Comprador o un Administrador pulsa "Enviar por correo" en una OC `aprobada`, Abasto debe usar como único destinatario `proveedor.correo_pedidos`, permitir copias solo a usuarios activos de la empresa, a lo más `oc_correo_copias_max` (3), con la copia al propio usuario marcada por defecto, y mostrar el destinatario, las copias, el asunto y el cuerpo antes de enviar.
  2. **CA2 (ubicuo).** Abasto debe armar el correo con el asunto "Orden de compra N° {numero} · {nombre_fantasia}", el cuerpo de la tabla 3.6-B con su pie, las `notas` como texto plano de hasta `oc_notas_max_caracteres` (500) caracteres y sin convertir direcciones web en enlaces, el PDF y el Excel adjuntos, y como dirección de respuesta el correo del usuario que envía; el envío técnico es de 06.
  3. **CA3 (por evento).** Cuando el servicio de correo acepta el envío, Abasto debe pasar la OC a `enviada` con `fecha_envio` = día de negocio actual, `enviada_en` = instante, `medio_envio` = `correo`, `correo_para` = destinatarios y `correo_estado` = `enviado`, calcular la fecha esperada de cada línea (RF-COM-020.CA1) y cerrar los ajustes que correspondan (RF-SUG-012.CA2).
  4. **CA4 (no deseado).** Si el proveedor no tiene correo de pedidos, entonces Abasto debe permitir que solo un Administrador lo escriba y debe guardarlo en el proveedor (cambio del maestro de 02, auditado) antes de enviar; al Comprador debe mostrarle "Pídele a un Administrador que registre el correo del proveedor." sin la opción de enviar.
  5. **CA5 (no deseado).** Si el servicio de correo rechaza el envío o no responde, entonces Abasto debe dejar la OC en `aprobada` con `correo_estado` = `fallido`, mostrar "No pude enviar el correo: {motivo en palabras}. La OC sigue aprobada; intenta de nuevo o envíala por otro medio." y registrar el error en el monitoreo.
  6. **CA6 (no deseado).** Si después del envío el servicio de correo informa un rebote (06), entonces Abasto debe mantener la OC en `enviada`, marcarla con `correo_estado` = `rebotado` y la etiqueta "Correo rebotado", emitir `oc.envio_fallido` al usuario que la envió y ofrecer "Reenviar" cuando un Administrador haya corregido el correo de pedidos del proveedor como en CA4.
  7. **CA7 (por evento).** Cuando el usuario reenvía una OC `enviada`, Abasto debe mandar el mismo PDF y Excel al `correo_pedidos` vigente del proveedor, con las reglas de CA1, CA2 y RF-COM-024, sin cambiar su estado ni su `fecha_envio`, y volver `correo_estado` a `enviado` si el servicio acepta el reenvío.
- **Fuentes:** [ESP Recorrido 6] ("PDF, Excel o correo al proveedor"); 00 §1.2 (correo de la OC: contenido y flujo en 04, envío técnico en 06); 00 §6.1 (`aprobada` → `enviada` por el sistema al despachar el correo); 06 RF-ARQ-010.CA1 (el remitente es una dirección del dominio de Abasto).
- **Relacionados:** campos `orden_compra.enviada_en`, `correo_para`, `correo_estado` y `notas` (00 §5.3); evento nuevo `oc.envio_fallido`; claves nuevas `oc_correo_copias_max`, `oc_notas_max_caracteres`, `correo_contacto_plataforma` (§8); RF-COM-024.

**Tabla 3.6-B. Cuerpo del correo al proveedor**

```
Hola, {nombre del proveedor}:

Te enviamos la orden de compra N° {numero} de {nombre_fantasia} ({razon_social}, RUT {rut}),
para despachar a {sucursal}, {dirección de la sucursal}.

Total neto: ${total neto}. Total con IVA: ${total con IVA}.
Adjuntamos el detalle en PDF y en Excel.

Por favor confirma la fecha de entrega respondiendo este correo.

{notas, si hay, como texto plano de hasta oc_notas_max_caracteres caracteres}

{nombre del usuario}
{correo del usuario}

--
Este correo lo envió {razon_social} con Abasto. Si no corresponde, escríbenos a {correo_contacto_plataforma}.
```

El pie es fijo y nadie lo edita. `correo_contacto_plataforma` es la dirección de contacto de la plataforma (clave nueva, §8).

> **Comprador digital (decisión del fundador del 13-11-2026; 05 §3.15).** Las OC que arma Abastin llevan `orden_compra.origen` = `abastin` (valor nuevo junto a `abasto` y `externa`) y siguen este mismo ciclo: las aprueba un Administrador ("Dale, aprobar y enviar", 05 RF-ABA-141) y salen por el envío de RF-COM-011. El prototipo calcula la fecha esperada como `fecha_envio` + plazo declarado en días corridos y marca la atrasada sin gracia; TODO(definitiva): días hábiles y la gracia de RF-COM-020.CA2. El correo de seguimiento de una OC atrasada (05 RF-ABA-143) tiene texto fijo y solo admite una nota corta, como pide RF-COM-024.CA1.

#### RF-COM-025 · Canal de pedido por proveedor: correo, WhatsApp o portal B2B

- **Etapa:** 1 · **Plan:** Ambos · **Decisión del fundador:** 18-11-2026
- **Descripción:** cada proveedor tiene su canal de pedido (`proveedor.canal_pedido`): `correo` (el envío de RF-COM-011, que se mantiene), `whatsapp` (`proveedor.whatsapp_pedidos`, en E.164) o `portal` (`proveedor.portal_url`, el portal B2B donde el proveedor recibe los pedidos). Se edita en Proveedores y en la planilla de proveedores (columnas "Canal de pedido", "WhatsApp de pedidos" y "Portal B2B"). Al aprobar, la OC sale por el canal del proveedor.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando se aprueba una OC de un proveedor con canal `correo`, Abasto debe enviarla como en RF-COM-011, y el correo debe llevar además el enlace del proveedor de RF-COM-026.
  2. **CA2 (por evento).** Cuando se aprueba una OC de un proveedor con canal `whatsapp`, Abasto debe mandarle un mensaje con el detalle y el enlace de RF-COM-026, y pasar la OC a `enviada` con `medio_envio = 'whatsapp'`. En local, CI y pruebas el mensaje es simulado (bandeja `/dev/whatsapp`, igual que 05 RF-ABA-146.CA5). TODO(definitiva): WhatsApp Business Cloud API.
  3. **CA3 (por evento).** Cuando se aprueba una OC de un proveedor con canal `portal`, Abasto debe dejarla `aprobada`, ofrecer el Excel y un CSV (`código;descripción;unidad;cantidad`) para cargar en el portal y avisar al dueño por su canal (05 RF-ABA-146) "Carga este pedido en el portal de X". Cuando la persona pulsa "Ya lo cargué", la OC pasa a `enviada` con `medio_envio = 'portal'` y `portal_cargada_en` (auditado `orden_compra.cargada_en_portal`).
  4. **CA4 (no deseado).** Si el canal elegido no tiene su dato (correo, WhatsApp o dirección del portal), entonces Abasto debe rechazar el cambio con "Para pedir por (canal) falta (dato)." y, al aprobar, dejar la OC `aprobada` pidiendo completarlo.
  6. **CA6 (por estado).** Mientras el plan efectivo de la empresa no sea Premium ni Corporativo, Abasto debe mostrar el canal `portal` como no disponible y rechazarlo en Proveedores y en la planilla (403 `FUNCION_NO_HABILITADA`); una OC de un proveedor que quedó con `portal` no sale y queda `aprobada` con "el pedido por portal es de los planes Premium y Corporativo". TODO(definitiva): función `portal_b2b` de la versión del plan (00 §7).
  5. **CA5 (ubicuo).** Abasto no debe entrar a ningún portal de proveedor ni automatizar su carga. TODO(definitiva): la carga automática en portales B2B es un servicio aparte, que se cobra aparte.
- **Fuentes:** decisión del fundador del 18-11-2026; [EXP §11 pregunta 29] (cómo envía hoy las OC la pyme).
- **Relacionados:** RF-COM-011, RF-COM-012, RF-COM-026; 05 RF-ABA-147; acción auditada `proveedor.canal_cambiado`.

#### RF-COM-026 · Confirmación del proveedor por enlace público

- **Etapa:** 1 · **Plan:** Ambos · **Decisión del fundador:** 18-11-2026
- **Descripción:** el correo o el WhatsApp de la OC lleva un enlace firmado a una página pública mínima (`/proveedor/(token)`) donde el proveedor, sin cuenta, confirma la fecha de entrega o propone otra y después marca "despachado". La OC muestra "confirmada" o "en camino".
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El enlace debe llevar la empresa, la OC, el vencimiento (30 días) y un nonce, firmados con HMAC-SHA256; la OC guarda solo el SHA-256 del nonce vigente (`orden_compra.proveedor_enlace_hash`). Reenviar la OC emite un enlace nuevo y el anterior deja de servir.
  2. **CA2 (por evento).** Cuando el proveedor confirma, Abasto debe guardar `proveedor_confirmada_en` y `proveedor_fecha_entrega` (desde hoy y dentro de un año), auditar `orden_compra.confirmada_por_proveedor` (con si propuso otra fecha) y avisar al dueño. Cuando marca "despachado" (solo después de confirmar), debe guardar `proveedor_despachada_en`, auditar `orden_compra.despachada_por_proveedor` y avisar al dueño.
  3. **CA3 (no deseado).** Si la firma no calza, el enlace venció, no es el vigente, la OC ya no está `enviada` o `recepcion_parcial`, o la empresa del enlace no es la de la OC, entonces la API debe responder 404 sin datos. Cada acción sirve una sola vez: la segunda responde 409.
  4. **CA4 (ubicuo).** La página debe mostrar solo lo que trae la OC que el proveedor recibió: número, empresa, sucursal de destino, fechas y productos con su cantidad y unidad. Nunca ids, correos, montos ni datos de otras OC.
  5. **CA5 (ubicuo).** Confirmar o despachar no cambia cantidades, saldo ni tránsito: las cantidades son las de la OC (del motor y del ajuste de la persona).
- **Fuentes:** decisión del fundador del 18-11-2026; 00 §6.1 (fecha confirmada por el proveedor).
- **Relacionados:** RF-COM-013 (`fecha_confirmada` que anota una persona); 07 RF-API-002.CA1 (rutas Público (token)); 05 RF-ABA-147.

> **Prototipo.** La firma se deriva hoy de `CURSOR_CLAVE_HMAC` con una etiqueta propia; TODO(definitiva): clave `ABASTO_ENLACES_CLAVE` propia, vigencia en `configuracion_plataforma` y límite de tasa por IP en las rutas públicas.

#### RF-COM-012 · Marcar como enviada después de descargar

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** muchas pymes mandan la OC por WhatsApp, por un portal o al vendedor. Después de descargarla, el usuario la marca enviada con la fecha real, y desde ahí cuenta como "en camino" y corre el plazo del proveedor.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Comprador o un Administrador pulsa "Marcar como enviada" en una OC `aprobada`, Abasto debe pedir el medio (`pdf`, `excel` o `externo`) y la fecha de envío (por defecto hoy), pasar la OC a `enviada` con esos datos y `enviada_en`, calcular la fecha esperada de cada línea (RF-COM-020.CA1) y cerrar los ajustes que correspondan (RF-SUG-012.CA2).
  2. **CA2 (no deseado).** Si la fecha de envío es futura o anterior al día de `aprobada_en`, entonces la API debe rechazarla con "La fecha de envío no puede ser futura ni anterior a la aprobación."
  3. **CA3 (ubicuo).** Abasto debe mostrar al marcarla la ayuda "Desde ahora lo pedido cuenta como 'en camino' y empieza a correr el plazo del proveedor."
  4. **CA4 (por estado).** Mientras una OC `enviada` no tenga recepciones, Abasto debe permitir a un Comprador o a un Administrador corregir su `fecha_envio` con las reglas de CA2, recalculando las fechas esperadas, y registrar el cambio en la auditoría.
  5. **CA5 (no deseado).** Si la OC ya tiene recepciones, entonces la API debe rechazar el cambio de `fecha_envio` con "No puedes cambiar la fecha de envío después de recibir: cambiaría el plazo medido del proveedor."
- **Fuentes:** 00 §6.1 (marca manual después de descargar el PDF o Excel; desde aquí el saldo es tránsito y corre el plazo); [EXP §7.3 punto 1]; [EXP §11 pregunta 29] (cómo envía hoy las OC la pyme); [EXP §9.9] (plazos con datos sucios).
- **Relacionados:** `orden_compra.fecha_envio`, `medio_envio`.

#### RF-COM-024 · Protección del correo de OC contra abuso

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el correo de la OC sale desde el dominio de Abasto y cualquiera puede registrarse en el plan Gratis. Para que una cuenta nueva o mal usada no lo convierta en un canal de spam o de engaño (que además haría caer en spam los correos de todas las empresas), Abasto solo envía al correo de pedidos del proveedor, limita cuánto envía una empresa nueva y pausa el envío de una empresa con muchos rebotes o quejas.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La API debe aceptar en el envío y en el reenvío de una OC solo `cc_usuario_ids` de usuarios activos de la empresa (a lo más `oc_correo_copias_max` (3)) y debe rechazar cualquier destinatario o copia escritos a mano y cualquier mensaje libre; el destinatario lo toma del maestro (RF-COM-011.CA1).
  2. **CA2 (opcional).** Donde la empresa tenga menos de `correo_oc_antiguedad_min_dias_corridos` (14) días corridos desde su alta o ninguna carga de ventas aceptada, Abasto debe limitar su envío a `tasa_correos_oc_nueva_por_dia` (10) correos de OC al día, reenvíos incluidos, además del límite general `tasa_correos_oc_por_dia` de 06 (RF-SEG-017).
  3. **CA3 (no deseado).** Si una empresa llega al límite de CA2, entonces Abasto debe rechazar el envío con "Por hoy llegaste al máximo de correos de OC de una cuenta nueva. Descarga el PDF o el Excel, envíalo tú y márcala como enviada." y dejar la OC en `aprobada`.
  4. **CA4 (no deseado).** Si los rebotes y las quejas de los correos de OC de una empresa superan `correo_oc_quejas_max_fraccion` (0,05) de sus envíos de OC en los últimos `correo_oc_quejas_ventana_dias_corridos` (7) días corridos, entonces Abasto debe pausar su envío de OC por correo (`empresa.correo_oc_pausado_en`), emitir `oc.correo_pausado` a sus Administradores y crear una alerta de plataforma para el super-admin (01).
  5. **CA5 (por estado).** Mientras el envío de OC por correo de la empresa esté pausado, Abasto debe ocultar "Enviar por correo" y "Reenviar", mostrar "El envío de OC por correo está pausado para tu empresa. Descarga el PDF o el Excel, envíalo tú y márcala como enviada." y la API debe rechazar esos envíos; el envío vuelve solo cuando el super-admin lo reanuda desde la alerta de plataforma (01).
  6. **CA6 (ubicuo).** Abasto debe, para una empresa con 3 días corridos desde su alta y sin cargas de ventas aceptadas que ya envió 10 correos de OC hoy, rechazar el undécimo con el texto de CA3; y para una empresa con 40 envíos de OC en los últimos 7 días corridos, pausar el envío al registrar el tercer rebote o queja (3 / 40 = 0,075 > 0,05) y no antes (2 / 40 = 0,05).
- **Fuentes:** 00 §1.2 (correo de la OC: contenido y flujo en 04; envío técnico en 06); 06 RF-ARQ-010 (remitente del dominio de Abasto con SPF, DKIM y DMARC; rebotes y quejas por webhook firmado); 06 RF-SEG-017 (`tasa_correos_oc_por_dia`); [ESP Planes] (el plan Gratis es autoservicio).
- **Relacionados:** RF-COM-011; claves nuevas `oc_correo_copias_max`, `correo_oc_antiguedad_min_dias_corridos`, `tasa_correos_oc_nueva_por_dia`, `correo_oc_quejas_max_fraccion`, `correo_oc_quejas_ventana_dias_corridos` (§8); campo nuevo `empresa.correo_oc_pausado_en` (01); evento nuevo `oc.correo_pausado`; alerta de plataforma (01).

### 3.7 Seguimiento, recepción, atraso, cierre y anulación

#### RF-COM-013 · Fecha confirmada y cancelación del saldo de una línea

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una OC enviada no se edita, pero se puede anotar la fecha que confirmó el proveedor y dejar de esperar lo que no va a llegar de una línea. Lo cancelado deja de contar como "en camino".
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Comprador o un Administrador registra una `fecha_confirmada` en una OC `enviada` o `recepcion_parcial`, Abasto debe guardarla, recalcular la fecha esperada de sus líneas con saldo (RF-COM-020.CA1) y aplicar RF-COM-020.CA5.
  2. **CA2 (no deseado).** Si la `fecha_confirmada` es anterior a la `fecha_envio`, entonces la API debe rechazarla con "La fecha confirmada no puede ser anterior al envío."
  3. **CA3 (por evento).** Cuando un Comprador o un Administrador pulsa "Dejar de esperar el resto" en una línea con saldo > 0, Abasto debe exigir un motivo del catálogo de cierre de §3.0, sumar el saldo a `cantidad_cancelada` y dejar de contarlo como tránsito desde ese momento.
  4. **CA4 (por evento).** Cuando esa cancelación deja todas las líneas de la OC con saldo 0, Abasto debe pasar la OC a `cerrada_con_faltante` con ese motivo en `motivo_cierre`.
  5. **CA5 (ubicuo).** La API debe rechazar en una OC `enviada` o `recepcion_parcial` todo cambio de líneas, cantidades pedidas, proveedor, destino o `notas`, con "Una OC enviada no se edita. Puedes anotar la fecha confirmada, dejar de esperar una línea o cerrarla."
- **Fuentes:** 00 §6.1 ("una OC enviada no se edita"; fecha y cantidad confirmadas; cancelar el saldo de una línea sin cambiar de estado); [EXP §7.1] (la confirmación guarda la fecha comprometida); [EXP §7.15] (las OC de importación con ETA cuentan como tránsito).
- **Relacionados:** `orden_compra.fecha_confirmada`, `orden_compra_linea.cantidad_cancelada`.

#### RF-COM-014 · Registrar una recepción total o parcial

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cuando llega mercadería, quien la recibe anota la fecha y cuánto llegó de cada línea. La recepción baja lo "en camino", deja la OC parcial o cerrada y es el dato con que 03 mide el plazo real del proveedor.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Comprador, un Administrador o un Encargado de la sucursal de destino pulsa "Registrar recepción" en una OC `enviada` o `recepcion_parcial` de origen `abasto`, Abasto debe pedir la fecha de recepción (por defecto hoy) y la cantidad recibida de cada línea (por defecto su saldo), aceptándola en unidades de compra o en unidades base y mostrando el equivalente.
  2. **CA2 (no deseado).** Si la fecha de recepción es futura o anterior a la `fecha_envio`, entonces la API debe rechazarla con "La fecha de recepción no puede ser futura ni anterior al envío."
  3. **CA3 (por evento).** Cuando el usuario guarda, Abasto debe crear una `recepcion` con `origen` = `marcada`, `registrada_por` y una `recepcion_linea` por cada línea con cantidad > 0, sumar esas cantidades a `cantidad_recibida` y emitir `oc.recepcion_registrada` a quien creó la OC.
  4. **CA4 (no deseado).** Si la cantidad de una línea supera su saldo, entonces Abasto debe pedir confirmación con "Recibes {x} u más de lo pedido. ¿Es correcto?" y, si se confirma, registrarla completa y dejar el saldo de la línea en 0.
  5. **CA5 (por evento).** Cuando la recepción deja saldo > 0 en alguna línea y la OC sigue abierta tras RF-COM-015, Abasto debe pasarla a `recepcion_parcial` y preguntar por cada línea con saldo "¿El resto llegará después o dejas de esperarlo?": "Llegará después" la deja en tránsito y "Dejar de esperarlo" aplica RF-COM-013.CA3.
  6. **CA6 (no deseado).** Si la fecha de recepción es igual a la fecha de envío, entonces Abasto debe advertir, sin impedir guardar, "Si llegó el mismo día en que enviaste la OC, esta recepción no sirve para medir el plazo del proveedor. ¿La fecha de envío es correcta?"
  7. **CA7 (por estado).** Mientras el usuario sea Encargado, Abasto debe mostrarle "Registrar recepción" solo en las OC cuya sucursal de destino sea una de las suyas, y la API debe rechazarlo en las demás.
  8. **CA8 (por estado).** Mientras la sucursal de destino de una OC `enviada` o `recepcion_parcial` esté inactiva por una bajada a Gratis (01 RF-PLAT-072.CA5, RF-PLAT-022.CA4), Abasto debe permitir registrar su recepción y cerrarla con faltante (RF-COM-018), y su saldo debe seguir contando como tránsito de esa sucursal.
- **Fuentes:** [ESP Recorrido 6] ("recepción total o parcial que alimenta los plazos"); [ESP Motor] ("recepciones marcadas o inferidas"); 00 §6.1 y §9 (el Encargado registra recepciones de sus sucursales, 00 §11 punto 8); [EXP §7.1] (preguntar si el resto queda pendiente o se cierra); [EXP §9.9] (recepciones el mismo día de la OC dejan plazos en 0).
- **Relacionados:** `recepcion`, `recepcion_linea`; evento nuevo `oc.recepcion_registrada`; RF-COM-023.

> **Nota del 05-12-2026.** TODO: el prototipo aún no emite `oc.recepcion_registrada` (CA3); la recepción solo se audita. Queda pendiente para otro bloque.

#### RF-COM-015 · Cierre automático por recepción completa o dentro de la tolerancia

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** si llegó todo, o casi todo dentro de la tolerancia, la línea se da por completa y la OC se cierra sola, sin dejar saldos mínimos dando vueltas como "en camino".
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando una recepción deja una línea con saldo > 0 y Σ recibida ≥ (1 − tol) × cantidad pedida, donde tol es `oc_tolerancia_cierre_fraccion` del proveedor si existe o, si no, el de la empresa (0,05), Abasto debe sumar ese saldo a `cantidad_cancelada` con el motivo `TOLERANCIA`.
  2. **CA2 (por evento).** Cuando todas las líneas de una OC quedan con saldo 0 por recepciones o por la tolerancia de CA1, Abasto debe pasar la OC a `cerrada`.
  3. **CA3 (ubicuo).** Abasto debe, con 100 u pedidas y tol = 0,05, cerrar la línea al recibir 96 u (4 u canceladas por tolerancia) y dejarla con saldo 6 u al recibir 94 u.
  4. **CA4 (por estado).** Mientras una OC esté `cerrada`, `cerrada_con_faltante` o `anulada`, la API debe rechazar todo cambio en ella, incluidas recepciones nuevas.
- **Fuentes:** 00 §6.1 (`enviada`, `recepcion_parcial` → `cerrada` por el sistema); 00 §8.4 (`oc_tolerancia_cierre_fraccion`); [EXP §7.1] (cierre automático con tolerancia).
- **Relacionados:** RF-COM-014.

#### RF-COM-016 · Corregir una recepción registrada

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** un error al anotar una recepción se puede corregir mientras la OC siga abierta, con motivo y registro, porque esa fecha y esa cantidad son las que miden el plazo y el cumplimiento del proveedor.
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras la OC esté en `recepcion_parcial`, Abasto debe permitir a un Administrador cambiar la fecha o las cantidades de una de sus recepciones, con un motivo no vacío, siempre que la recepción quede con al menos una línea con cantidad > 0.
  2. **CA2 (por evento).** Cuando se guarda la corrección, Abasto debe recalcular `cantidad_recibida` de las líneas, aplicar RF-COM-015 y registrar el antes y el después en la auditoría.
  3. **CA3 (no deseado).** Si la corrección dejaría la recepción sin cantidades o la OC está en un estado terminal, entonces la API debe rechazarla con "No puedo corregir esta recepción aquí. Escríbenos y lo revisamos con un acceso de soporte."
- **Fuentes:** 00 §6.1 (estados terminales); [EXP §4.8] (el plazo se mide con las recepciones); [PIF §3 punto 12] (versionar en vez de sobrescribir).
- **Relacionados:** §8 punto 8 (corrección de recepciones en OC cerradas).

#### RF-COM-017 · Confirmar una recepción inferida

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** si el stock de un producto sube sin una venta que lo explique y hay una OC abierta que calza, 03 lo detecta y Abasto pregunta "¿llegó la OC?". Así la pyme que no registra recepciones igual tiene tránsito correcto y plazo medido.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando 03 crea una `propuesta` de tipo `recepcion.confirmar_inferida` (03 RF-MOT-024, RF-MOT-150) para una línea de una OC `enviada` o `recepcion_parcial` de origen `abasto`, Abasto debe mostrarla en el detalle de la OC y en el del par, y avisar con el evento `propuesta.creada` del mecanismo de 05 a los Compradores, los Administradores y los Encargados de la sucursal de destino, con el texto "El stock de {producto} en {sucursal} subió {R̂} u el {fecha} y no hay una venta que lo explique. ¿Llegó la OC N° {numero} de {proveedor}?"
  2. **CA2 (ubicuo).** Abasto debe ofrecer tres respuestas: "Sí, llegó" (con fecha y cantidad prellenadas con las inferidas y editables), "No llegó" y "Llegó otra cosa".
  3. **CA3 (por evento).** Cuando el usuario responde "Sí, llegó" sin cambiar la fecha ni la cantidad, Abasto debe aplicar la propuesta (`POST /api/v1/propuestas/{id}/aplicar`, 05), que registra la `recepcion` de su `cambio` con `origen` = `inferida_confirmada`, la fecha inferida (no la del día en que se confirma) y `propuesta_id`, con los mismos efectos de RF-COM-014.CA3 a CA5 y RF-COM-015; si cambia la fecha o la cantidad, Abasto debe registrar la recepción con la operación normal de RF-COM-014, con `origen` = `inferida_confirmada`, la fecha y las cantidades confirmadas y `propuesta_id`, y marcar la propuesta `rechazada` con `resolucion_motivo` = `editada_en_formulario` (05 RF-ABA-052.CA2).
  4. **CA4 (por evento).** Cuando el usuario responde "No llegó" o "Llegó otra cosa", Abasto debe pasar la propuesta a `rechazada` sin cambiar la OC.
  5. **CA5 (por estado).** Mientras la propuesta esté `pendiente`, Abasto debe mostrar en la sugerencia del par la marca "Posible recepción sin registrar: OC N° {numero}"; cómo cuenta el saldo en la posición mientras tanto lo define 03.
  6. **CA6 (no deseado).** Si la línea recibió otra recepción, se canceló su saldo o la OC se cerró o anuló después de crearse la propuesta, entonces Abasto debe pasar la propuesta a `vencida` y no aplicarla.
  7. **CA7 (no deseado).** Si la propuesta es sobre una OC de origen `externa`, entonces Abasto debe mostrarla solo como aviso con el texto "Registra esta recepción en tu sistema y vuelve a cargar tus OC." y sin la opción "Sí, llegó".
  8. **CA8 (por estado).** Mientras la propuesta siga `pendiente` al cumplir `propuesta_vigencia_dias_corridos` (7) días corridos, Abasto debe pasarla a `vencida`.
- **Fuentes:** [ESP Motor] ("recepciones marcadas o inferidas"); [EXP §7.3 punto 2] (R̂(d) = máx(0, S_cierre(d) − S_cierre(d−1) + V(d)), cruzado con las OC abiertas); [EXP §9.3 punto 4] ("¿llegó la OC N°…?"); 00 §1.2 (recepción inferida: detección en 03, confirmación y efecto en la OC en 04); 00 §6.8 (`propuesta`).
- **Relacionados:** `propuesta` (tipo `recepcion.confirmar_inferida`, §6.2) y su aplicación o edición en formulario (05 RF-ABA-051, RF-ABA-052.CA2); campo `recepcion.propuesta_id` (00 §5.3).

#### RF-COM-035 · Pregunta diaria de recepción («recepción insistente»)

- **Etapa:** 1 · **Plan:** Todos (Gratis para siempre, Premium y Corporativo)
- **Descripción:** muchas pymes no registran cuándo llega la mercadería, y sin eso lo "en camino" queda inflado y el plazo del proveedor no se mide. Por eso Abasto pregunta, por cada OC en camino cuya fecha esperada ya llegó, "¿Llegó el pedido?", y sigue preguntando cada día hábil hasta que alguien responda. La respuesta usa el registro de recepciones de siempre (RF-COM-014); la IA solo muestra la pregunta.
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras una OC esté `enviada` o `recepcion_parcial`, tenga alguna línea con saldo > 0 y su fecha esperada efectiva sea hoy o anterior, Abasto debe mostrar una sola pregunta por OC: "¿Llegó el pedido N.º {numero} de {proveedor} a {sucursal}?". La fecha esperada es la de RF-COM-020: la fecha confirmada por el proveedor o, si no hay, la fecha esperada más próxima de sus líneas con saldo (RF-COM-020.CA1, días hábiles de la sucursal de destino); si ninguna existe, se calcula con la fecha de envío y el plazo vigente. La fecha guardada por una respuesta o una recepción anterior (`preguntar_desde`, CA2) solo la corre hacia adelante: se pregunta desde la mayor de las dos. Cuando el proveedor confirma una fecha por su enlace después de esa respuesta o recepción, manda la del proveedor aunque sea anterior: la fecha guardada se borra y la serie de avisos (CA6) parte de cero.
  2. **CA2 (por evento).** Cuando la persona responde, Abasto debe: con "Llegó completo", registrar la recepción del saldo de todas las líneas, leído en el servidor, con `origen` = `marcada` (RF-COM-014.CA3 y RF-COM-015); con "Llegó parcial", pedir la cantidad que llegó por línea y registrar esa recepción; si queda saldo, la OC sigue en tránsito y la pregunta vuelve el día hábil siguiente; con "Llegó completo" y "Llegó parcial", la recepción queda con la fecha en que llegó, que la persona indica (por defecto hoy), para no inflar el plazo medido del proveedor; con "No ha llegado", aceptar una fecha nueva opcional posterior a hoy: con fecha, no preguntar de nuevo hasta esa fecha, y la fecha esperada pasa a esa (las líneas con saldo quedan con esa fecha esperada y la OC deja de figurar atrasada hasta que esa fecha más la gracia pase; si después el proveedor confirma otra fecha, manda la del proveedor); sin fecha, preguntar el día hábil siguiente. Registrar una recepción con el formulario de siempre (RF-COM-014) también cuenta como respuesta: la serie de avisos parte de nuevo y, si queda saldo, se pregunta el día hábil siguiente. Una cantidad en una línea que ya no tiene saldo se rechaza con "Uno de los productos ya llegó completo o no es de este pedido. Revisa las cantidades." "Llegó parcial" sin ninguna cantidad se rechaza con "Indica al menos una cantidad recibida o elige "No ha llegado"."; una cantidad mayor que el saldo, con "En {código} llegaron más unidades de las que faltaban ({saldo}). Revisa la cantidad."; una fecha nueva que no es posterior a hoy, con "La fecha nueva debe ser posterior a hoy."
  3. **CA3 (por estado).** Mientras haya una recepción inferida pendiente para la OC (RF-COM-017), la pregunta debe ser "¿Confirmas que llegó el pedido N.º {numero} de {proveedor} a {sucursal}?" con el botón "Sí, llegó", y la respuesta debe confirmar la inferida con el flujo de RF-COM-017.CA3. TODO(RF-COM-017): la recepción inferida no está construida; el tipo `confirmar_inferida` queda listo y hoy nunca se activa.
  4. **CA4 (ubicuo).** Abasto debe mostrar la pregunta en el panel (tarjeta "¿Llegaron tus pedidos?" en Inicio y sección en el detalle de la OC) y en el chat del asistente Abasto, que la consulta con la herramienta `ver_preguntas_recepcion` (todas o la de una OC por su número) y deja la tarjeta, donde la persona responde sin salir del chat: "Llegó completo" con su fecha, "Llegó parcial" escribiendo cuánto llegó de cada producto y "No ha llegado" con fecha nueva opcional. El asistente no registra recepciones ni decide cantidades. En Órdenes, las OC con la pregunta de hoy van en el grupo "Confirma si llegaron". En esta versión no se pregunta por correo ni por WhatsApp: el aviso `oc.recepcion_por_confirmar` es solo de la bandeja.
  5. **CA5 (por evento).** Cuando la pregunta de una OC queda sin respuesta, Abasto debe avisar con `oc.recepcion_por_confirmar` a los Encargados de la sucursal de destino y, desde el 3.er día hábil sin respuesta, también al encargado de compras y a su reemplazo, si hay uno (05 RF-ABA-150; si nadie eligió al encargado de compras, es quien creó la empresa o el Administrador activo más antiguo). Si la sucursal no tiene un Encargado activo, avisa desde el primer día al encargado de compras y a su reemplazo. Cada persona recibe un solo aviso por OC y día, aunque cumpla más de un papel; los demás Compradores y Administradores no reciben el aviso, pero ven la pregunta en Inicio y en Órdenes (decisión del fundador del 05-12-2026).
  6. **CA6 (por estado).** Mientras la pregunta siga sin respuesta, Abasto debe avisar una sola vez por OC y día hábil (desde las 9:00 de Santiago), durante 5 días hábiles desde la primera pregunta. Después deja de avisar y queda en el panel la alerta fija "Pedido sin confirmar hace {N} días" (N en días corridos desde la primera pregunta) hasta que alguien responda. Si la fecha esperada se corre a una posterior al inicio de la serie (por ejemplo, el proveedor confirma otra fecha), esa serie no cuenta: al llegar la fecha nueva la pregunta parte como el día 1. Un aviso nunca sale por una OC que alguien respondió o recibió después de que el trabajo la leyó.
  7. **CA7 (por estado).** Mientras el usuario sea Comprador, Administrador o Encargado de la sucursal de destino, Abasto debe permitirle responder; la API debe respetar la empresa y las sucursales (RLS) y rechazar la OC de otra sucursal como no encontrada, con `If-Match` e idempotencia.
  8. **CA8 (por evento).** Cuando alguien responde, Abasto debe auditar `orden_compra.recepcion_respondida` con quién, cuándo, la respuesta, la fecha nueva, el canal (`panel` o `chat`) y el día de insistencia; la recepción además audita su registro.
  9. **CA9 (no deseado).** Si la OC es de origen `externa`, está `cerrada`, `cerrada_con_faltante` o `anulada`, o ya no tiene saldo, entonces Abasto no debe preguntar ni avisar, y la alerta desaparece sola.
- **Fuentes:** decisión del fundador del 05-12-2026 (bloque 3, "recepción insistente"); [ESP Recorrido 6] ("recepción total o parcial que alimenta los plazos"); [EXP §9.3 punto 4] ("¿llegó la OC N°…?").
- **Relacionados:** RF-COM-014, RF-COM-015, RF-COM-017, RF-COM-020; tabla `orden_compra_pregunta_recepcion` (07); evento `oc.recepcion_por_confirmar` (00 §10.3); acción `orden_compra.recepcion_respondida`; trabajo `compras.recepcion_insistente` (cada 30 minutos); seguimiento al proveedor de 05 RF-ABA-143 (borrador, nunca se envía solo).

> **Decisión del fundador del 05-12-2026 ("recepción insistente").** Funciona en todos los planes porque no envía nada fuera de Abasto. Con "No ha llegado", si la OC ya está atrasada y la persona puede enviar OC, Abasto ofrece el correo de seguimiento al proveedor que ya existe (05 RF-ABA-143), como borrador que la persona revisa y envía; al Encargado le sugiere avisar al Comprador o al Administrador. La tarjeta reemplaza en Inicio el aviso "Hoy debería llegar…".

#### RF-COM-018 · Cerrar una OC con faltante

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cuando ya no se espera nada más de una OC, se cierra con un motivo; lo pendiente deja de contar como "en camino" y Abasto lo volverá a sugerir si hace falta. Nunca vence sola en silencio.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Comprador o un Administrador pulsa "Cerrar con faltante" en una OC `enviada` o `recepcion_parcial`, Abasto debe mostrar "Vas a dejar de esperar {u} u en {n} líneas (${valor}). Abasto lo volverá a sugerir si hace falta." y exigir un motivo del catálogo de cierre de §3.0.
  2. **CA2 (por evento).** Cuando el usuario confirma, Abasto debe sumar el saldo de cada línea a `cantidad_cancelada`, guardar `motivo_cierre` y `motivo_cierre_texto`, pasar la OC a `cerrada_con_faltante` y dejar de contar sus saldos como tránsito.
  3. **CA3 (no deseado).** Si un Encargado intenta cerrar una OC, entonces la API debe rechazarlo con el mensaje de permisos de §3.0.
  4. **CA4 (ubicuo).** Abasto debe permitir cerrar con faltante una OC cuya sucursal de destino quedó inactiva al bajar a Gratis (RF-COM-014.CA8).
- **Fuentes:** 00 §6.1 (`cerrada_con_faltante`: cierra el saldo con motivo y deja de ser tránsito); 00 §9; [EXP §7.2] ("nunca vence en silencio").
- **Relacionados:** campo nuevo `orden_compra.motivo_cierre_texto`.

#### RF-COM-019 · Anular una OC

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una OC que no debió existir se anula con motivo. Antes del envío la anula quien la creó o un Administrador; ya enviada, solo un Administrador y solo si no llegó nada.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando quien la creó (Comprador) o un Administrador pulsa "Anular" en una OC `borrador`, `por_aprobar` o `aprobada`, Abasto debe exigir un motivo del catálogo de §3.0, pasarla a `anulada` y quitar la marca "Ya en la OC" de sus pares.
  2. **CA2 (por evento).** Cuando un Administrador pulsa "Anular" en una OC `enviada` sin recepciones, Abasto debe mostrar "Usa esto solo si el proveedor no tomará esta OC. Si ya llegó algo, registra la recepción.", exigir un motivo, pasarla a `anulada` y dejar de contar sus saldos como tránsito.
  3. **CA3 (no deseado).** Si la OC tiene al menos una recepción, entonces la API debe rechazar la anulación con "Esta OC ya tiene recepciones: ciérrala con faltante."
  4. **CA4 (no deseado).** Si un Comprador intenta anular una OC que no creó, o una OC `enviada`, entonces la API debe rechazarlo con el mensaje de permisos de §3.0.
  5. **CA5 (ubicuo).** Abasto debe conservar el número de una OC anulada y no volver a usarlo.
- **Fuentes:** 00 §6.1 (`anulada` desde los estados previos al envío, o desde `enviada` sin recepciones por un Administrador); 00 §9 ("anular sus OC no enviadas").
- **Relacionados:** `orden_compra.motivo_cierre`.

> **RF-COM-020** es el requisito normativo de 00 §2.5, copiado tal cual. En su campo "Relacionados", las referencias de la forma §n son de 00.

#### RF-COM-020 · Marca de atraso en líneas de orden de compra

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una línea de OC con saldo pendiente que pasó su fecha esperada más la gracia queda marcada como atrasada. La marca no cambia el estado de la OC ni saca el saldo del tránsito: avisa para que el Comprador confirme una fecha nueva con el proveedor o cierre el saldo. Así una OC atrasada nunca deja de contar en silencio (doble compra) ni sigue contando sin que nadie lo sepa (stock fantasma).
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe calcular la fecha esperada de cada línea de una OC en estado `enviada` o `recepcion_parcial` como la fecha confirmada por el proveedor, si existe, o si no como la fecha de envío más el plazo L vigente del proveedor para la sucursal de destino [03, plazo vigente], contando días hábiles del calendario de esa sucursal.
  2. **CA2 (por evento).** Cuando termina con éxito una corrida del motor, Abasto debe marcar como atrasada toda línea con saldo > 0 cuya fecha esperada más máx(`oc_gracia_min_dias_habiles`; `oc_gracia_fraccion_plazo` × L) días hábiles sea anterior a la fecha de datos de la corrida, y debe marcar la OC como atrasada si al menos una de sus líneas lo está.
  3. **CA3 (por estado).** Mientras una línea esté atrasada y su OC no esté `cerrada`, `cerrada_con_faltante` ni `anulada`, el motor debe seguir contando su saldo como tránsito en la posición de inventario.
  4. **CA4 (por evento).** Cuando una línea pasa a atrasada, Abasto debe emitir el evento `oc.atrasada` una sola vez por línea y avisar a los Compradores y Administradores de la empresa y a los Encargados de la sucursal de destino.
  5. **CA5 (no deseado).** Si el Comprador registra una fecha confirmada posterior a la fecha de datos, entonces Abasto debe recalcular la fecha esperada con ella y quitar la marca de atraso de la línea en la misma operación.
  6. **CA6 (no deseado).** Si la línea recibe su saldo completo o se cierra con faltante, entonces Abasto debe quitar la marca y no volver a emitir `oc.atrasada` para esa línea.
  7. **CA7 (opcional).** Donde la empresa tenga Abastin permanente (plan Pago), Abastin debe crear para el Comprador una propuesta pendiente de confirmación (registrar la fecha confirmada o cerrar el saldo), y no debe cambiar la OC sin esa confirmación.
- **Fuentes:** [ESP Motor] ("órdenes atrasadas avisan"); [EXP Convenciones] (umbral "OC atrasada"); [EXP §7.1]; [EXP §7.2]; [EXP §13.2 punto 12]; [PMC §4] (`transito_nacional_dias` y `transito_importado_dias`: ventanas fijas del prototipo).
- **Relacionados:** máquina de estados de la OC (§6.1); claves `oc_gracia_min_dias_habiles` y `oc_gracia_fraccion_plazo` (§8.1); entidades `orden_compra_linea` y `propuesta` (§5); evento `oc.atrasada` (§10.3). El uso de una línea atrasada como observación censurada al medir el plazo lo define 03.

> **Aclaración del 05-12-2026 (RF-COM-035, decisión del fundador punto 2c).** La fecha nueva que la persona da al responder "No ha llegado" (`orden_compra_pregunta_recepcion.fecha_nueva`) pasa a ser la fecha esperada: las líneas con saldo quedan con esa fecha y el atraso se mide desde ella (con la misma gracia de CA2), aunque el proveedor hubiera confirmado antes otra fecha. No es una fecha confirmada por el proveedor: si el proveedor confirma una fecha después de la respuesta, manda la del proveedor.

#### RF-COM-021 · Lista y detalle de las órdenes de compra

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una lista con pestañas para lo que hay que hacer hoy (aprobar, enviar, recibir, resolver atrasos) y un detalle que cuenta la historia completa de cada OC.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar en `/ordenes-compra` las pestañas "Borradores", "Por aprobar", "Aprobadas por enviar", "En camino" (`enviada` y `recepcion_parcial`), "Atrasadas" (`es_atrasada`) y "Terminadas" (`cerrada`, `cerrada_con_faltante` y `anulada`), cada una con su número de OC.
  2. **CA2 (ubicuo).** Abasto debe mostrar por OC: número, proveedor, sucursal de destino, estado, origen ("Hecha en Abasto" o "Hecha fuera de Abasto"), total neto, fecha de envío, la fecha esperada más próxima de sus líneas con saldo, la marca de atraso y quién la creó, con filtros por proveedor, sucursal, estado, atraso, origen y rango de fechas.
  3. **CA3 (ubicuo).** Abasto debe mostrar en el detalle de una OC sus líneas con cantidad pedida, recibida, cancelada y saldo, fecha esperada y atraso; sus recepciones con fecha, cantidades, origen y quién las registró; y la línea de tiempo de sus cambios de estado con actor e instante (desde la auditoría).
  4. **CA4 (ubicuo).** Abasto debe mostrar en el detalle solo las acciones que la máquina de estados (00 §6.1) y el rol del usuario permiten en ese momento.
  5. **CA5 (por estado).** Mientras el usuario sea Encargado, Abasto debe mostrarle solo las OC cuya sucursal de destino sea una de las suyas, en solo lectura salvo "Registrar recepción" y la respuesta a recepciones inferidas.
  6. **CA6 (por evento).** Cuando el usuario pulsa "Exportar a Excel" en la lista, Abasto debe generar con `documentos.exportar` y las reglas de 06 RF-SEG-016 un .xlsx con todas las OC filtradas y una fila por línea.
  7. **CA7 (por evento).** Cuando el usuario pulsa "Descargar varias OC" en la lista, Abasto debe llevarlo al formulario de RF-COM-038.CA3; esa descarga es para el sistema de la pyme y no reemplaza la exportación de CA6.
- **Fuentes:** 00 §6.1 y §9; [EXP §7.2] (cada línea con estado, saldo y fecha esperada).
- **Relacionados:** RF-COM-020, RF-COM-038.

#### RF-COM-038 · OC en formato para tu sistema

- **Etapa:** 1 · **Plan:** Todos (Gratis para siempre, Premium y Corporativo)
- **Descripción:** el encargado de compras aprueba la OC en Abasto y la tiene que registrar también en su sistema de compras o contabilidad. Abasto le entrega la OC, o varias, en un archivo plano con las columnas que su sistema espera, para que no la vuelva a tipear. No supone un sistema en particular: el formato lo elige la pyme.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Administrador, un Comprador o un Encargado (de sus sucursales) pide "Para tu sistema" en una OC `aprobada`, `enviada`, `recepcion_parcial`, `cerrada` o `cerrada_con_faltante`, Abasto debe entregar un archivo CSV, Excel o JSON con una fila por línea de la OC y las columnas del formato de la empresa (CA4). Un producto que va en la OC para reposición y para un cliente o una sucursal (RF-COM-036, RF-COM-037) sale en dos filas; la columna opcional "Tipo de línea" dice "Reposición", "Para cliente" o "Pedido de sucursal" (en el JSON, `tipo_linea`), sin la referencia del cliente ni motivos internos. Las OC hechas fuera de Abasto (RF-COM-022) también se pueden bajar una por una.
  2. **CA2 (no deseado).** Si la OC está en `borrador` o `por_aprobar`, entonces la API debe responder 409 con "Esta OC todavía no está aprobada."; si está `anulada`, con "Esta OC está anulada.".
  3. **CA3 (por evento).** Cuando el usuario pide "Descargar varias OC" con un rango de fechas (a lo más 92 días) y, si quiere, una sucursal y un proveedor, Abasto debe entregar en un solo archivo las OC descargables de CA1 de ese rango que el usuario puede ver, sin las hechas fuera de Abasto (ya están en su sistema), cada línea una sola vez y respetando el historial visible del plan.
  4. **CA4 (ubicuo).** El formato de la empresa debe tener: plantilla (`chile`: punto y coma, `dd-mm-aaaa`, coma decimal; `generica`: coma, `aaaa-mm-dd`, punto decimal), columnas elegidas y ordenadas de entre 18 (número de OC, fecha, sucursal, RUT, código y nombre del proveedor, código propio, código en el proveedor, descripción, unidad, cantidad, precio unitario neto, total neto, fecha esperada, tipo de línea, observación y aviso) con su nombre en el archivo, y si va la fila de encabezado. Número de OC, código del producto, cantidad y aviso siempre van (el aviso es la única forma de que el CSV diga qué le falta a una línea; se puede renombrar y mover). En la plantilla de Chile, el código del proveedor se llama "Código proveedor" y el código del producto en el proveedor, "Código del producto en el proveedor". La pantalla muestra qué dato lleva cada columna y una vista previa del CSV con una línea de ejemplo. Sin formato guardado se usa la plantilla de Chile; un formato guardado sin la columna Aviso la recibe al final.
  5. **CA5 (no deseado).** Si el formato repite una columna, le pone el mismo nombre a dos columnas, quita una obligatoria o separa columnas y decimales con coma, entonces la API debe rechazarlo con un texto que diga qué corregir ("Si separas las columnas con coma, los decimales deben ir con punto."); si otra persona lo cambió entretanto, con "Otra persona cambió este formato recién. Revisa y vuelve a guardar.".
  6. **CA6 (ubicuo).** El CSV debe salir en UTF-8 con BOM y fin de línea CRLF; los códigos y textos deben salir como texto (sin perder ceros a la izquierda) y con las reglas de 06 RF-SEG-016 contra fórmulas; las cantidades y montos, como números con el separador decimal del formato; el Excel debe traer una hoja "Órdenes" y, si hay, una hoja "Avisos".
  7. **CA7 (ubicuo).** Cuando a una línea le falta el RUT del proveedor o el código del producto en el proveedor, Abasto debe entregarla igual, con el aviso en la columna Aviso ("Falta el RUT del proveedor", "Falta el código del proveedor para este producto"), y nunca omitirla. Si al armar el archivo se cambió un texto (apóstrofo de RF-SEG-016 en el CSV, caracteres invisibles quitados), también va un aviso. La hoja "Avisos" del Excel trae un resumen por tipo y el detalle, primero lo que cambió en el archivo y después los datos que faltan.
  8. **CA8 (no deseado).** Si el lote pasa de 20.000 líneas, entonces la API debe responder 422 con "Son demasiadas órdenes para un solo archivo. Elige un rango de fechas más corto." y no entregar un archivo cortado; si no hay órdenes, 404 con "No hay órdenes aprobadas en ese rango." (al Encargado, con "(solo se buscan las de tus sucursales)").
  9. **CA9 (por evento).** Cuando el Administrador cambia el formato en Configuración → "Formato de órdenes para tu sistema", Abasto debe guardarlo con revisión, auditarlo y usarlo desde la descarga siguiente; "Volver a la plantilla de Chile" borra el formato guardado.
- **Fuentes:** decisión del fundador (Abasto como comprador digital que trabaja con el encargado de compras: la OC aprobada tiene que llegar a su sistema sin tipearla de nuevo); [EXP §9.2] (ceros a la izquierda); 06 RF-SEG-016.
- **Relacionados:** RF-COM-010, RF-COM-021.CA7, RNF-COM-001; 02 RF-DAT-013.CA9 y RF-DAT-014.CA8; 07 RF-API-017.CA6.

#### RF-COM-022 · OC hechas fuera de Abasto

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** las OC que la pyme hace en su sistema y carga por archivo (02) cuentan como "en camino" y miden el plazo igual que las propias, pero se mantienen al día desde su sistema y no se editan en Abasto, para que dos fuentes no se pisen.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar las OC con `origen` = `externa` en la lista y el detalle con la etiqueta "Hecha fuera de Abasto · cargada el {fecha de la carga}".
  2. **CA2 (no deseado).** Si un usuario intenta editar, aprobar, enviar, registrar a mano una recepción, cerrar o anular una OC externa, entonces la API debe rechazarlo con "Esta OC viene de tu sistema: actualízala allá y vuelve a cargar tus OC."
  3. **CA3 (ubicuo).** Abasto debe aplicar a las líneas de las OC externas el cálculo de fecha esperada y la marca de atraso de RF-COM-020, y en su aviso de atraso debe agregar "Actualízala en tu sistema y vuelve a cargar tus OC."
  4. **CA4 (ubicuo).** Abasto debe incluir en C5 los saldos y las recepciones de las OC externas tal como los deja la última carga aceptada (02), con `origen` = `carga` en sus recepciones.
- **Fuentes:** 00 §6.1 ((nueva) → `enviada`, `recepcion_parcial` o `cerrada` por el sistema al aceptar una carga de OC externas); [EXP §7.3 punto 3] (plantilla para las OC hechas fuera de Abasto); [EXP §7.2] (la regla para las OC importadas sin estado la define la carga, 02).
- **Relacionados:** `carga_archivo` de tipos `ordenes_compra` y `recepciones` (02).

#### RF-COM-023 · Estado de compras hacia el motor: tránsito y plazo (C5)

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** Abasto entrega al motor, en cada corrida, lo que viene en camino línea por línea, las recepciones con su fecha y lo que ya está en borrador. Con eso 03 arma la posición de inventario y mide el plazo de cada proveedor; sin ventanas fijas que hagan vencer OC en silencio.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe entregar a 03, con el estado vigente en el instante en que la corrida pasa a `en_proceso`: (a) cada línea de OC en `enviada` o `recepcion_parcial` con producto, sucursal de destino, proveedor, origen, saldo, `fecha_envio`, fecha esperada y `es_atrasada`; (b) cada recepción con OC, línea, producto, sucursal, `fecha_recepcion`, cantidad y origen; (c) cada línea de traslado `enviado` con destino, producto, saldo por recibir y fecha esperada (RF-TRA-006.CA1); (d) los pares "ya en borrador" (RF-SUG-008.CA1).
  2. **CA2 (ubicuo).** Abasto no debe entregar como tránsito líneas de OC en `borrador`, `por_aprobar`, `aprobada`, `cerrada`, `cerrada_con_faltante` o `anulada`, ni la parte cancelada de ninguna línea.
  3. **CA3 (ubicuo).** Abasto debe calcular el saldo de cada línea como cantidad pedida − recibida − cancelada, con piso 0 [u base].
  4. **CA4 (ubicuo).** Abasto debe entregar todas las recepciones de OC con `fecha_envio`, sin filtrarlas; las exclusiones para medir el plazo (mismo día, errores de dato) y el uso de las líneas atrasadas como observaciones censuradas los aplica 03 [03, plazo vigente].
  5. **CA5 (no deseado).** Si una OC en `enviada` o `recepcion_parcial` no tiene `fecha_envio`, entonces Abasto debe dejarla fuera de C5, registrar el error en el monitoreo y mostrar la OC con "Falta la fecha de envío: complétala para que cuente como en camino."
- **Fuentes:** [ESP Motor] ("posición de inventario única: … más tránsito de órdenes enviadas por su saldo"; "plazo por mediana con al menos 3 recepciones y variabilidad guardada"); 00 §10.2 C5; [EXP §2.1]; [EXP §7.2] (tránsito explícito por línea, no ventanas fijas); [EXP §4.8]; [PMC §3.6] (ventanas fijas de 30 y 180 días del prototipo: B:motor/sugerido.py:91-104).
- **Relacionados:** C5; RF-COM-020; `plazo_medido` (03).

### 3.8 Traslados (plan Pago)

Ruta web: vista "Traslados" de `/sugerencias` (sugeridos) y `/traslados` (documentos). La máquina de estados es la de 00 §6.2.

**Decisión del fundador del 18-11-2026 (lo que promete el video).** Cuando a una sucursal le sobra y a otra le falta, Abasto sugiere el traslado antes de comprar y lo descuenta de la compra, sin dejar al origen bajo su nivel (03 RF-MOT-115.CA4 a CA7). Nada se traslada sin aprobación: el Comprador o el Administrador arma el borrador, el Administrador lo aprueba (RF-TRA-010), el Encargado de la sucursal de origen lo prepara y lo despacha con el documento de traslado en PDF (RF-TRA-003 y RF-TRA-007), y el de destino lo recibe, total o parcial (RF-TRA-004). Desde la aprobación, lo aprobado está comprometido en el origen y es tránsito para el destino. Cada paso queda en la auditoría (`traslado.creado`, `traslado.linea_cambiada`, `traslado.aprobado`, `traslado.preparado`, `traslado.enviado`, `traslado.recibido`, `traslado.anulado`). Los indicadores "venta perdida estimada" y "plata liberada de la bodega" se muestran en `/traslados` cuando hay datos para calcularlos (RF-TRA-009). El número del traslado es correlativo por empresa, independiente del de las OC, y nunca se reutiliza. Cuánto y entre quiénes trasladar lo calcula 03 (`resultado_traslado`); este capítulo convierte esa sugerencia en un documento y lo sigue.

#### RF-TRA-001 · Vista de traslados sugeridos

- **Etapa:** 1 · **Plan:** Pago
- **Descripción:** el Comprador ve qué conviene mandar desde la bodega central a cada sucursal y qué exceso real conviene mover entre sucursales, con el porqué en palabras, y lo convierte en borradores de traslado con un clic.
- **Criterios de aceptación:**
  1. **CA1 (opcional).** Donde la empresa tenga la función `red_multisucursal`, Abasto debe mostrar en la vista "Traslados" las filas de `resultado_traslado` de la corrida vigente agrupadas por origen → destino, en dos secciones: "Reparto desde la bodega central" (origen con rol `bodega_central`) y "Entre sucursales".
  2. **CA2 (ubicuo).** Abasto debe mostrar por fila: producto, cantidad [u y unidades de empaque si las hay], el motivo de 03 en palabras, la cobertura del destino antes y después del traslado (IP / DD y (IP + q) / DD [días hábiles]) y el disponible que le queda al origen junto a su punto de pedido s.
  3. **CA3 (ubicuo).** Abasto debe mostrar en cada grupo el texto de explicación que entrega 03 para el reparto o el traslado (por ejemplo, los días de cobertura comunes del reparto), sin reescribir sus números.
  4. **CA4 (ubicuo).** Abasto debe marcar "Ya en el traslado TR N° {numero}" las filas cuyo producto, origen y destino estén en un traslado en `borrador`, y excluirlas de la creación de borradores.
  5. **CA5 (ubicuo).** Abasto debe mostrar el total de la vista en número de líneas y en $ (Σ q × c), recalculado con los filtros por origen, destino, producto y sección.
  6. **CA6 (por estado).** Mientras el usuario sea Encargado, Abasto debe mostrarle solo las filas cuyo origen o destino sea una de sus sucursales, en solo lectura.
- **Fuentes:** [ESP Recorrido 7] ("reparto de la bodega central y traslados entre sucursales"); [ESP Planes]; [ESP Motor] ("reparto igualando cobertura y traslados solo con exceso real"); [EXP §6.5]; [EXP §6.7] ("se generan borradores de traslado, no solo texto"); [PMC §3.7] (en el prototipo el traslado lateral era solo informativo, B:motor/traslados.py:117-145).
- **Relacionados:** `resultado_traslado` (03).

#### RF-TRA-002 · Crear y editar un borrador de traslado

- **Etapa:** 1 · **Plan:** Pago
- **Descripción:** de lo sugerido, o a mano, sale un documento de traslado por origen y destino que se puede ajustar antes de despachar. Abasto avisa si el traslado deja al origen corto.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Comprador o un Administrador selecciona filas de la vista "Traslados" y pulsa "Crear borradores de traslado", Abasto debe crear un `traslado` en `borrador` por cada origen × destino × tipo (`reparto_central` si el origen es la bodega central; `entre_sucursales` si no), con `corrida_id` y una `traslado_linea` por producto con `cantidad_enviada` y `cantidad_sugerida` = cantidad de `resultado_traslado`.
  2. **CA2 (por evento).** Cuando un Comprador o un Administrador pulsa "Nuevo traslado", Abasto debe pedir origen, destino (activos y distintos), productos y cantidades, y fijar el tipo según CA1.
  3. **CA3 (no deseado).** Si no existe `ruta_traslado` para ese origen y destino, entonces Abasto debe permitir crear el traslado con el plazo `plazo_traslado_defecto_dias_habiles` (1) y advertir "No hay una ruta configurada de {origen} a {destino}: uso un plazo de {n} día hábil."
  4. **CA4 (por estado).** Mientras un traslado esté en `borrador`, Abasto debe permitir a un Comprador o a un Administrador agregar y quitar líneas y cambiar cantidades, exigiendo un motivo del catálogo de §3.0 cuando la cantidad de una línea con `cantidad_sugerida` quede distinta de ella.
  5. **CA5 (no deseado).** Si con la cantidad de una línea el disponible del origen en la última foto queda bajo su punto de pedido s, entonces Abasto debe advertir, sin impedir guardar, "Con esto {origen} queda bajo su punto de pedido ({s} u)."
  6. **CA6 (no deseado).** Si la cantidad de una línea supera el disponible del origen en la última foto de stock, entonces Abasto debe advertir, sin impedir guardar, "En la última foto, {origen} tenía {a} u disponibles."
  7. **CA7 (no deseado).** Si el origen y el destino son la misma sucursal, entonces la API debe rechazar el traslado.
- **Fuentes:** 00 §6.2 ((nuevo) → `borrador` desde `resultado_traslado` o a mano); [EXP §6.7] ("nunca se deja el origen bajo su punto de pedido"); 00 §8.2 (`plazo_traslado_defecto_dias_habiles`).
- **Relacionados:** `traslado`, `traslado_linea` (campos nuevos `cantidad_sugerida`, `motivo_cambio`, `motivo_cambio_texto`); `ruta_traslado` (02).

#### RF-TRA-003 · Enviar un traslado

- **Etapa:** 1 · **Plan:** Pago
- **Descripción:** cuando la mercadería sale del origen, se marca enviada con lo que realmente salió. Desde ahí cuenta como "en camino" para el destino, que recibe un aviso.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Administrador o un Encargado de la sucursal de origen pulsa "Marcar como despachado" en un traslado `aprobado` o `en_preparacion` (decisión del fundador del 18-11-2026; antes, `borrador`), Abasto debe pedir las cantidades enviadas (prellenadas con las del borrador) y la fecha de envío (por defecto hoy), quitar las líneas con cantidad 0, pasarlo a `enviado`, guardar `fecha_envio` y emitir `traslado.enviado` a los Encargados de la sucursal de destino.
  2. **CA2 (no deseado).** Si ninguna línea queda con cantidad > 0, la fecha es futura o una línea supera lo aprobado, entonces la API debe rechazar el envío; si el traslado no está aprobado, con 409 `TRANSICION_NO_PERMITIDA`, y si el Encargado no es del origen, con 403 `SUCURSAL_NO_PERMITIDA`.
  3. **CA3 (ubicuo).** Abasto debe contar desde `enviado` el saldo de cada línea (`cantidad_enviada` − `cantidad_recibida`) como tránsito hacia el destino en C5 (RF-COM-023.CA1).
  4. **CA4 (ubicuo).** Abasto debe mostrar al marcarlo enviado la ayuda "Registra también este traslado en tu sistema de ventas, para que tu próxima carga de stock ya lo muestre fuera de {origen}."
- **Fuentes:** 00 §6.2 (`borrador` → `enviado`; desde aquí cuenta como tránsito para el destino); 00 §11 punto 8; [ESP Recorrido 7].
- **Relacionados:** evento `traslado.enviado`.

#### RF-TRA-004 · Recibir un traslado

- **Etapa:** 1 · **Plan:** Pago
- **Descripción:** el destino anota lo que llegó. Si no calza con lo enviado, el traslado queda con diferencia y se avisa al Comprador y a los Administradores.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Administrador o un Encargado de la sucursal de destino pulsa "Guardar recepción" en un traslado `enviado` o `recibido_parcial`, Abasto debe pedir la cantidad recibida de cada línea (prellenada con lo que falta), la fecha de recepción (por defecto hoy) y si se da por terminado; guardar cada recepción con su fecha en `traslado_recepcion`; y dejarlo `recibido` si llegó todo o se dio por terminado, o `recibido_parcial` si falta y se sigue esperando (decisión del fundador del 18-11-2026: recepción total o parcial). Si el Encargado no es del destino, la API debe responder 403 `SUCURSAL_NO_PERMITIDA`.
  2. **CA2 (no deseado).** Si la fecha de recepción es futura o anterior a la `fecha_envio`, entonces la API debe rechazarla.
  3. **CA3 (no deseado).** Si alguna cantidad recibida difiere de la enviada, entonces Abasto debe marcar `tiene_diferencia` y emitir `traslado.con_diferencia` al Comprador que lo creó y a los Administradores con el texto "El traslado TR N° {numero} de {origen} a {destino} llegó con diferencias: {producto}: enviadas {x} u, recibidas {y} u; …".
  4. **CA4 (ubicuo).** Abasto debe permitir recibir un traslado que no llegó registrando cantidad 0 en todas sus líneas, lo que lo deja `recibido` con diferencia; un traslado `enviado` no se anula.
  5. **CA5 (por evento).** Cuando el traslado queda `recibido`, Abasto debe dejar de contar sus saldos como tránsito; mientras está `recibido_parcial`, lo que falta sigue en camino. Lo recibido después de la última foto de stock del destino sigue contando como tránsito hasta la foto siguiente.
  6. **CA6 (no deseado).** Si lo recibido de una línea supera lo enviado, entonces la API debe rechazar la recepción.
- **Fuentes:** 00 §6.2 (`enviado` → `recibido`; con diferencia, `tiene_diferencia` y aviso; un traslado enviado no se anula).
- **Relacionados:** evento `traslado.con_diferencia`.

#### RF-TRA-005 · Anular un borrador de traslado

- **Etapa:** 1 · **Plan:** Pago
- **Descripción:** un borrador que no se va a despachar se anula con motivo y deja de marcar sus productos.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Comprador o un Administrador pulsa "Anular" en un traslado `borrador`, o un Administrador en uno `aprobado` o `en_preparacion`, Abasto debe exigir un motivo del catálogo de §3.0, pasarlo a `anulado`, guardar el motivo en `motivo_anulacion` y quitar la marca de RF-TRA-001.CA4 de sus productos.
  2. **CA2 (no deseado).** Si el traslado ya salió (`enviado`, `recibido_parcial` o `recibido`), entonces la API debe rechazar la anulación con "Un traslado enviado no se anula: si no llegó, recíbelo con cantidad 0."; si un Comprador intenta anular uno aprobado, con 403.
- **Fuentes:** 00 §6.2 (`borrador` → `anulado` con motivo obligatorio).
- **Relacionados:** campo nuevo `traslado.motivo_anulacion`.

#### RF-TRA-006 · Fecha esperada y atraso de un traslado

- **Etapa:** 1 · **Plan:** Pago
- **Descripción:** un traslado enviado que no se recibe a tiempo queda marcado como atrasado y avisa, igual que una OC; mientras tanto sigue contando como "en camino".
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe calcular la fecha esperada de un traslado `enviado` como su `fecha_envio` más el `plazo_dias_habiles` de su `ruta_traslado` (o `plazo_traslado_defecto_dias_habiles` si no hay ruta), en días hábiles del calendario de la sucursal de destino.
  2. **CA2 (por evento).** Cuando termina con éxito una corrida, Abasto debe marcar `es_atrasado` todo traslado `enviado` cuya fecha esperada más máx(`oc_gracia_min_dias_habiles`; `oc_gracia_fraccion_plazo` × plazo de la ruta) días hábiles sea anterior a la fecha de datos, y emitir `traslado.atrasado` una sola vez por traslado a los Compradores, los Administradores y los Encargados del origen y del destino.
  3. **CA3 (por estado).** Mientras un traslado esté atrasado y `enviado`, Abasto debe seguir contando su saldo como tránsito hacia el destino.
  4. **CA4 (ubicuo).** Abasto debe marcar atrasado un traslado enviado un lunes por una ruta de plazo 1 día hábil, con un calendario de lunes a viernes sin feriados, en la primera corrida con fecha de datos posterior al viernes de esa semana y no antes (fecha esperada el martes más una gracia de máx(3; 0,2 × 1) = 3 días hábiles).
- **Fuentes:** 00 §6.2 (bandera `es_atrasado`: plazo de la ruta más la misma gracia de la OC); 00 §8.1.
- **Relacionados:** evento nuevo `traslado.atrasado`; RF-COM-020.

#### RF-TRA-007 · Lista, detalle y documento del traslado

- **Etapa:** 1 · **Plan:** Pago
- **Descripción:** los traslados tienen su propia lista y un documento interno imprimible para preparar el despacho y firmar la entrega.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar en `/traslados` las pestañas "Borradores", "Por despachar" (`aprobado`, `en_preparacion`; nuevo, 18-11-2026), "En camino" (`enviado`, `recibido_parcial`), "Atrasados" (`es_atrasado`), "Con diferencia" (`tiene_diferencia`) y "Terminados" (`recibido` y `anulado`), con número, tipo, origen, destino, estado, número de líneas, valor (Σ cantidad × c), fecha de envío y fecha esperada.
  2. **CA2 (ubicuo).** Abasto debe mostrar en el detalle de un traslado sus líneas con cantidad sugerida, enviada y recibida, y la línea de tiempo de sus cambios de estado con actor e instante.
  3. **CA3 (por evento).** Cuando un usuario con acceso al traslado pulsa "Descargar documento de traslado" en un traslado `aprobado`, `en_preparacion`, `enviado`, `recibido_parcial` o `recibido`, Abasto debe generar un PDF "Traslado interno N° {numero}" con: empresa, origen y destino con sus direcciones, fecha de envío (o "por despachar"), una fila por línea con código, descripción, unidad base, cantidad a enviar o enviada y una columna "Recibido" en blanco, espacios para "Entregado por" y "Recibido por", y el pie "Documento interno de Abasto. No es un documento tributario."
  4. **CA4 (ubicuo).** Abasto debe marcar el PDF de un traslado `aprobado` o `en_preparacion` con "APROBADO · para preparar el despacho"; un borrador no tiene documento, porque todavía no se puede despachar (decisión del fundador del 18-11-2026).
  5. **CA5 (por estado).** Mientras el usuario sea Encargado, Abasto debe mostrarle solo los traslados con origen o destino en sus sucursales, con las acciones de RF-TRA-003 (si es del origen) y RF-TRA-004 (si es del destino).
- **Fuentes:** [ESP Recorrido 7] ("con documento propio (borrador, enviado, recibido)"); 00 §6.2 y §9.
- **Relacionados:** campo nuevo `sucursal.direccion` (01).

#### RF-TRA-008 · Traslados solo con la red habilitada

- **Etapa:** 1 · **Plan:** Pago
- **Descripción:** los traslados existen solo para empresas con la función de red. Si la función se apaga, lo que ya salió se puede terminar de recibir, pero no se crea nada nuevo.
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras la empresa no tenga la función `red_multisucursal`, la API debe rechazar crear, editar o enviar traslados con "Los traslados son parte del plan de pago.", y Abasto no debe mostrar `/traslados` ni la vista "Traslados" en el menú.
  2. **CA2 (no deseado).** Si la función se deshabilita mientras la empresa tiene traslados `enviado` o `borrador`, entonces Abasto debe seguir permitiendo recibir los enviados (RF-TRA-004) y anular los borradores (RF-TRA-005), y mostrarlos en `/traslados` hasta que no quede ninguno abierto [PROPUESTA].
- **Fuentes:** 00 §7.1 ("Documento de traslado: Gratis No, Pago Sí"); 00 C6; 00 §11 punto 14 (bajar de Pago a Gratis lo define 01 con el fundador).
- **Relacionados:** función `red_multisucursal`.

#### RF-TRA-009 · Venta perdida estimada y plata liberada de la bodega

- **Etapa:** 1 · **Plan:** Pago
- **Descripción:** dos indicadores muestran lo que ganaste con los traslados, solo cuando hay datos para calcularlos y siempre con su explicación (decisión del fundador del 18-11-2026).
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe calcular la plata liberada de la bodega como Σ cantidad × `costo_unitario_clp` de las líneas de los traslados que ya salieron (`enviado` y `recibido_parcial`: lo enviado; `recibido`: lo recibido) [CLP], y decir cuántos traslados cuenta y cuántos productos sin costo deja fuera.
  2. **CA2 (ubicuo).** Abasto debe estimar la venta perdida que se evitó por línea como mín(q; máx(0; DD_j × L_j − IP_j)) [u], con DD_j, L_j (plazo del proveedor del destino, días corridos) e IP_j del `resultado_motor` del destino en la corrida que sugirió el traslado, y mostrarla en unidades y a costo, marcada "Estimado". Con DD 4, L 9, IP 30 y 33 u recibidas, debe dar mín(33; 36 − 30) = 6 u y $6.000 a costo de $1.000.
  3. **CA3 (no deseado).** Si no salió ningún traslado, ninguna línea tiene costo (plata liberada) o ninguna tiene plazo de proveedor ni la corrida que la sugirió (venta perdida), entonces Abasto debe mostrar el indicador con "Faltan datos" y el motivo en palabras, sin número (RF-IND-010.CA4).
  4. **CA4 (ubicuo).** Abasto debe mostrar en cada indicador "¿Cómo se calcula?" con la fórmula en palabras.
- **Fuentes:** decisión del fundador del 18-11-2026 (lo que promete el video). TODO(definitiva): la venta perdida en $ a precio de venta, con el rango de RF-IND-007, cuando haya precios.
- **Relacionados:** `GET /api/v1/traslados/indicadores` (07 RF-API-013).

#### RF-TRA-010 · Aprobar y preparar un traslado

- **Etapa:** 1 · **Plan:** Pago
- **Descripción:** nada se traslada sin aprobación: el Administrador aprueba el borrador y el origen lo prepara con el documento (decisión del fundador del 18-11-2026).
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Administrador pulsa "Aprobar traslado" en un `borrador` con al menos una línea con cantidad, Abasto debe pasarlo a `aprobado` y guardar `aprobado_por` y `aprobado_en`. Desde aquí lo aprobado está comprometido en el origen y es tránsito para el destino (03 RF-MOT-115.CA6).
  2. **CA2 (no deseado).** Si quien aprueba no es Administrador, entonces la API debe responder 403 `SIN_PERMISO`.
  3. **CA3 (por evento).** Cuando un Administrador o un Encargado de la sucursal de origen pulsa "Empezar a preparar" en un traslado `aprobado`, Abasto debe pasarlo a `en_preparacion` y guardar `preparado_por` y `preparado_en`; un Encargado de otra sucursal recibe 403 `SUCURSAL_NO_PERMITIDA`.
  4. **CA4 (no deseado).** Si se pide preparar o despachar un traslado que no está aprobado, entonces la API debe responder 409 `TRANSICION_NO_PERMITIDA`.
- **Fuentes:** decisión del fundador del 18-11-2026; 00 §6.2.
- **Relacionados:** permisos `traslados.editar` (Administrador, Comprador), `traslados.aprobar` (Administrador), `traslados.despachar` y `traslados.recibir` (Administrador, Encargado de su sucursal).

### 3.9 Indicadores

Ruta web: `/indicadores`. Los indicadores responden tres preguntas: ¿me está faltando lo importante?, ¿tengo plata dormida? y ¿me sirve hacerle caso a Abasto? [EXP §8.1]. Todos se calculan con los datos del plan Gratis.

#### RF-IND-001 · Cálculo de los indicadores

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** después de cada cálculo bueno el trabajador recalcula los indicadores del mes en curso, por sucursal y para la empresa, y los guarda con la corrida que los produjo. Los días sin datos no se inventan: se excluyen y se dice cuántos fueron.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando una corrida `diaria` o `manual` termina `exitosa`, el trabajador debe calcular los indicadores de RF-IND-002 a RF-IND-009 del mes en curso hasta la `fecha_datos`, y los de cada mes cerrado con alguna carga aceptada o reemplazada desde su último cálculo, por sucursal (`sucursal_id`), para la empresa (`sucursal_id` nulo) y por clase donde corresponda, y guardarlos en `indicador` con `periodo` (aaaa-mm), `corrida_id` y `detalle` (pares incluidos, pares excluidos por falta de costo o precio, días medidos).
  2. **CA2 (ubicuo).** El trabajador debe considerar día medido de una sucursal a cada día hábil de su calendario con una foto de stock aceptada, y excluir de los indicadores de quiebre los días sin foto y, por par, los días con F < 0 [EXP §9.3 punto 5].
  3. **CA3 (ubicuo).** Abasto debe mostrar junto a cada período "{n} de {N} días hábiles medidos" y, en el mes en curso, la marca "Mes en curso, al {fecha_datos}".
  4. **CA4 (ubicuo).** El trabajador debe usar, para cada día, la DD, la S, las clases y la política del resultado de la corrida exitosa con esa `fecha_datos` o, si no hay, de la última corrida exitosa anterior.
  5. **CA5 (ubicuo).** El trabajador debe valorizar los indicadores del mes con el costo del inventario c vigente y los de la comparación con la línea base con la `lista_costos` de esa línea base (RF-IND-014).
  6. **CA6 (no deseado).** Si el cálculo de los indicadores falla, entonces el trabajador debe conservar los últimos valores guardados, Abasto debe mostrarlos con la fecha de su corrida y el error debe quedar en el monitoreo, sin marcar como fallida la corrida del motor.
- **Fuentes:** [ESP Motor] ("7 indicadores"); [EXP §8.1]; [EXP §8.2] (contar solo activos; ponderar; límites de la foto de cierre); [EXP §9.3 punto 5]; [EXP §9.17] (métricas en pesos con el costo vigente); [PIF §2.10.3] (A:services/tablero_service.py:18-30: lo que no se puede calcular se muestra igual, con el motivo, comprobado).
- **Relacionados:** `indicador` (campo nuevo `detalle`); RNF-IND-001.

#### RF-IND-002 · Disponibilidad de A/B ponderada por venta

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** de cada $100 que esperabas vender en tus productos importantes, cuántos tenían stock. Se pondera por venta esperada para que la cola larga no tape lo que de verdad importa.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El trabajador debe tomar como conjunto A/B a los pares con `estado_ciclo_vida` = `activo`, DD > 0, política distinta de `contra_pedido` y `no_comprar`, y clase de frecuencia F-A o F-B en esa sucursal o marca de crítico [PROPUESTA].
  2. **CA2 (ubicuo).** El trabajador debe calcular, sobre los días medidos del período, q_{i,d} = 1 si el disponible a al cierre de d es ≤ 0 y 0 si no; Tasa = Σ_i Σ_d q_{i,d} × DD_i × c_i / Σ_i Σ_d DD_i × c_i; Disponibilidad = 1 − Tasa.
  3. **CA3 (ubicuo).** El trabajador debe dar, para un par de DD 2 y c $1.000 con 2 de 20 días en quiebre y otro de DD 1 y c $500 con 10 de 20 días en quiebre, Tasa = (2 × 2 × 1.000 + 10 × 1 × 500) / (20 × 2 × 1.000 + 20 × 1 × 500) = 0,18 y Disponibilidad = 82,0%.
  4. **CA4 (ubicuo).** Abasto debe mostrar junto a la disponibilidad "{n} productos A/B en cero hoy", con un enlace a la lista de sugerencias filtrada por esos pares.
  5. **CA5 (ubicuo).** Abasto debe permitir ver la disponibilidad por clase de valor (V-A, V-B, V-C) dentro del conjunto A/B.
  6. **CA6 (opcional).** Donde la empresa tenga la función `red_multisucursal`, el trabajador debe separar los días en quiebre en "con stock en la red" (ese día la bodega central u otra sucursal tenía disponible > 0 del producto) y "sin stock en la red", y Abasto debe mostrar ambas partes.
  7. **CA7 (no deseado).** Si un par no tiene costo, entonces el trabajador debe excluirlo de la ponderación y contarlo en `detalle` como excluido.
- **Fuentes:** [EXP §8.2] (fórmula, solo activos, ponderar por venta esperada, quiebre en la sucursal y en la red); [EXP §8.15 indicador 1].
- **Relacionados:** `foto_stock`, `comprometido` (02); `clasificacion` (03).

#### RF-IND-003 · Venta y margen perdidos estimados del mes, como rango

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** la venta perdida no se ve, así que se estima con lo que vendías los días con stock y se muestra como un rango, porque depende de cuántos clientes se van cuando no encuentran el producto.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El trabajador debe calcular por par DD^stock = venta de los días medidos sin quiebre / número de esos días, en las últimas `venta_perdida_ventana_semanas` (12) semanas hasta la fecha de datos.
  2. **CA2 (ubicuo).** El trabajador debe calcular las unidades no atendidas del período como Σ DD^stock en los días con quiebre cuyo día anterior también cerró en quiebre, más Σ máx(0, DD^stock − venta del día) en los días con quiebre cuyo día anterior cerró con disponible > 0 (quiebre parcial).
  3. **CA3 (ubicuo).** El trabajador debe calcular la venta perdida como unidades no atendidas × p × f_p y el margen perdido como unidades no atendidas × (p − c) × f_p, con f_p = `factor_perdida_bajo` (0,2) para el valor bajo y `factor_perdida_alto` (0,6) para el alto [PROPUESTA], y guardarlos en `valor_bajo` y `valor_alto`.
  4. **CA4 (ubicuo).** El trabajador debe dar, con DD^stock = 2 u, 3 días de quiebre completo y 1 de quiebre parcial con venta 0,5 u, p = $1.000 y c = $600, 7,5 u no atendidas, venta perdida entre $1.500 y $4.500 y margen perdido entre $600 y $1.800.
  5. **CA5 (ubicuo).** Abasto debe mostrar el indicador como "Entre ${bajo} y ${alto}" con el supuesto "De cada 10 clientes que no encuentran el producto, supongo que entre {10 × f_p bajo} y {10 × f_p alto} no te compran." y el enlace a cambiar esos valores (Administrador, configuración de 03).
  6. **CA6 (no deseado).** Si un par no tiene precio, entonces el trabajador debe excluirlo y Abasto debe mostrar "Calculado sobre {n} de {m} productos: los demás no tienen precio de venta."
- **Fuentes:** [EXP §8.3] (fórmulas, ventana de 8 a 12 semanas, rango con f_p bajo y alto); [EXP §8.15 indicador 2]; [EXP §11 pregunta 33].
- **Relacionados:** claves `factor_perdida_bajo`, `factor_perdida_alto` (valores propuestos en §8) y nueva `venta_perdida_ventana_semanas`.

#### RF-IND-004 · Días de inventario, total y por clase

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** para cuántos días hábiles de venta alcanza el inventario. Es la medida más justa del ahorro porque se normaliza por ventas: si la pyme crece, el inventario en pesos puede subir aunque la gestión haya mejorado.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El trabajador debe calcular I_prom = promedio, sobre los días medidos del período, de Σ_i máx(0, F_{i,d}) × c_i [CLP], usando las fotos diarias y no el promedio entre el stock inicial y el final.
  2. **CA2 (ubicuo).** El trabajador debe calcular CMV = Σ_i unidades vendidas netas_i × c_i [CLP], con la venta neta según el mapeo de documentos de 02 (efecto `venta` menos efecto `devolucion`).
  3. **CA3 (ubicuo).** El trabajador debe calcular DOI = I_prom / (CMV / días hábiles del período) [días hábiles], con los días hábiles del calendario de la sucursal o, para la empresa, del calendario de la empresa.
  4. **CA4 (ubicuo).** El trabajador debe dar DOI = 40 días hábiles con I_prom = $10.000.000 y CMV = $5.000.000 en 20 días hábiles.
  5. **CA5 (ubicuo).** Abasto debe mostrar el DOI total y por clase de frecuencia y de valor.
  6. **CA6 (no deseado).** Si el CMV del período es 0, entonces Abasto debe mostrar "—" con el texto "Sin ventas en el período."
- **Fuentes:** [EXP §8.5] (I_prom con fotos diarias, CMV a costo, DOI; misma base de días); [EXP §8.15 indicador 3]; 00 §3.4.
- **Relacionados:** `venta`, `mapeo_documento` (02).

#### RF-IND-005 · Exceso y exceso drenado

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cuánta plata hay por sobre lo que se necesita, sin culpar al usuario del exceso "técnico" que deja la caja del proveedor, y cuánto de ese exceso se fue vendiendo en el mes.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El trabajador debe calcular por par Máximo = S + máx(MOQ, múltiplo) [u], usando 1 u cuando el par no tiene MOQ ni múltiplo, y Exceso = máx(0, IP − Máximo) [u] a la fecha de datos.
  2. **CA2 (ubicuo).** El trabajador debe dar Máximo = 32 u, Exceso = 18 u y exceso valorizado $18.000 con S = 20 u, MOQ = 12 u, múltiplo = 6 u, IP = 50 u y c = $1.000.
  3. **CA3 (ubicuo).** El trabajador debe calcular el exceso valorizado Σ Exceso × c [CLP] y el % de exceso = exceso valorizado / I_prom del mes.
  4. **CA4 (ubicuo).** El trabajador debe calcular el exceso drenado del mes como el exceso valorizado al inicio del mes menos el exceso valorizado a la fecha de datos, sobre los pares activos en ambas fechas y con el costo vigente a la fecha de datos; Abasto debe mostrarlo como "Drenado: ${X}" si es positivo y "Aumentó: ${X}" si es negativo.
  5. **CA5 (ubicuo).** Abasto debe mostrar los pares con mayor exceso valorizado, con un enlace a la lista de sugerencias filtrada por ellos.
- **Fuentes:** [EXP §8.7] (máximo y exceso; configurable); [EXP §8.13] (exceso drenado en el mes, mismo panel y costo constante); [EXP §8.15 indicador 4]; 00 §4.3 ("Exceso").
- **Relacionados:** RF-SUG-002.CA4; decisión abierta sobre el uso de IP (§8).

#### RF-IND-006 · Stock sin movimiento por tramos

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** la plata congelada en productos que no se venden hace más de 6 meses, separada por antigüedad, con lo que se puede hacer con ella.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El trabajador debe tomar los pares con stock > 0 que 03 marca sin movimiento en la corrida de la fecha de datos, excluyendo los marcados nuevos, y calcular su antigüedad como los días corridos desde su última venta (o, si nunca vendió, desde su primera recepción o primer día con stock) hasta la fecha de datos.
  2. **CA2 (ubicuo).** El trabajador debe sumar Σ máx(0, F) × c [CLP] en los tramos de `sin_movimiento_tramos_dias_corridos`: de 180 a 269, de 270 a 359 y 360 o más días corridos.
  3. **CA3 (ubicuo).** Abasto debe mostrar el indicador con el texto "Plata que no se mueve hace más de 6 meses" y, por par, las opciones que entrega 03 (trasladar a una sucursal donde sí se vende, en el plan Pago; liquidar; devolver al proveedor).
  4. **CA4 (ubicuo).** Abasto debe mostrar la nota "Abasto no decide rebajas contables: eso lo ves con tu contador."
- **Fuentes:** [EXP §8.7] (tramos de 180, 270 y 360 o más días; los nuevos se excluyen; la rebaja contable la decide la pyme); [EXP §2.10 Paso 4]; [EXP §8.15 indicador 5].
- **Relacionados:** clave `sin_movimiento_tramos_dias_corridos`; `clasificacion.es_sin_movimiento` (03).

#### RF-IND-007 · Costo de mantener del mes

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cuánto cuesta al mes tener el inventario (plata parada, bodega, mermas). Si la pyme no dio su número, se usa uno estimado y se dice.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El trabajador debe calcular el costo de mantener del mes = h × I_prom / 12 [CLP/mes], con h = `costo_mantener_anual` vigente de la empresa.
  2. **CA2 (por estado).** Mientras h sea el valor por defecto, Abasto debe marcar el indicador "estimado" y mostrar también el resultado con las sensibilidades de `costo_mantener_anual` (0,15 y 0,35).
  3. **CA3 (ubicuo).** El trabajador debe dar $250.000 al mes con I_prom = $12.000.000 y h = 0,25, y Abasto debe mostrar además el rango $150.000 a $350.000 si h es el valor por defecto.
  4. **CA4 (ubicuo).** Abasto debe mostrar el texto "Tener este inventario te cuesta unos ${X} al mes (plata parada, bodega, mermas), con un costo anual de {h}% de su valor."
- **Fuentes:** [EXP §8.8]; [EXP §4.15]; [EXP §8.15 indicador 6]; 00 §8.2 (`costo_mantener_anual`).
- **Relacionados:** RF-IND-004.

#### RF-IND-008 · Adherencia en valor y su resultado

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cuánto de lo sugerido se compró, cuánto se compró de más o fuera de sugerencia, y qué pasó después cuando se siguió la sugerencia frente a cuando se cambió. La adherencia sola no dice si comprar lo sugerido fue bueno; por eso se cruza con el resultado.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El trabajador debe abrir un `episodio_sugerencia` para un par en la primera corrida exitosa (`diaria` o `manual`) en que el par tenga `sugerido` > 0 sin las marcas de RF-SUG-008 y sin otro episodio abierto, con s = `fecha_datos`, Q_sug = `sugerido`, R y L del resultado del par.
  2. **CA2 (ubicuo).** El trabajador debe cerrar el episodio cuando se cumplen R días hábiles desde s, con Q_comp = Σ `cantidad` de las líneas del par en OC que pasaron a `enviada` con `fecha_envio` entre s y s + R días hábiles, y clasificarlo como "seguido" si |Q_comp − Q_sug| ≤ `adherencia_tolerancia_fraccion` (0,20) × Q_sug, "ajustado" si Q_comp > 0 y no es seguido, y "no comprado" si Q_comp = 0; con Q_sug = 10 u, una compra de 8 a 12 u es "seguido".
  3. **CA3 (ubicuo).** El trabajador debe calcular por mes, con los episodios cerrados en él: adherencia por línea = seguidos / episodios; cobertura en valor = Σ mín(Q_comp, Q_sug) × v / Σ Q_sug × v; sobrecompra = Σ máx(0, Q_comp − Q_sug) × v / Σ Q_sug × v; y compra fuera de sugerencia = valor de las líneas enviadas en el mes que no pertenecen a ningún episodio / valor total de las líneas enviadas en el mes.
  4. **CA4 (ubicuo).** El trabajador debe contar una línea `es_relleno` aceptada como episodio "seguido" con Q_sug = su `cantidad_sugerida`.
  5. **CA5 (ubicuo).** El trabajador debe calcular para cada episodio cerrado cuya ventana (s, s + R + L] ya terminó el % de días medidos en quiebre del par en esa ventana y su exceso valorizado (RF-IND-005.CA1) al final de ella, y Abasto debe mostrar por grupo "Cuando seguiste la sugerencia: {x}% de días sin stock y ${e} de exceso promedio. Cuando la cambiaste: {y}% y ${f}."
  6. **CA6 (por estado).** Mientras alguno de los grupos "seguido" o "ajustado" tenga menos de `adherencia_min_episodios` (30) episodios con ventana terminada, Abasto debe mostrar en lugar de CA5 "Todavía hay pocos casos para comparar ({n})."
  7. **CA7 (ubicuo).** Abasto debe acompañar la comparación con el texto "Esto compara lo que pasó; no prueba que el cambio haya sido la causa."
  8. **CA8 (por estado).** Mientras la empresa esté en modo sombra, el trabajador no debe abrir episodios.
  9. **CA9 (ubicuo).** Mientras no existan los episodios de CA1 a CA3, Abasto debe calcular una versión simple con las líneas de las OC enviadas en el mes: seguida si |cantidad − sugerida| ≤ 0,20 × sugerida; adherencia = seguidas / líneas con sugerida; sobrecompra y fuera de sugerencia en valor como en CA3. Las líneas `calzada` se informan aparte («compra para clientes») y no cuentan. Texto: "De lo que Abasto sugirió, compraste lo sugerido (±20%) en {x}% de las líneas. Compraste de más ${s} y fuera de sugerencia ${f}." (bloque 4).
- **Fuentes:** [EXP §8.9] (emparejar de s a s + R con ±20%; cobertura en valor; sobrecompra; compra fuera de sugerencia; cruzar con el resultado); [EXP §8.12 punto 6] (atribución); [EXP §8.15 indicador 7]; [EXP §12 brecha 23]; [PIF §2.3.2] (A:services/oc_service.py:1-8: sin OC registradas no había adherencia, comprobado).
- **Relacionados:** entidad nueva `episodio_sugerencia`; claves `adherencia_tolerancia_fraccion` y nueva `adherencia_min_episodios`.

#### RF-IND-009 · Insignia de salud de datos

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** todos los indicadores suponen que el stock cargado es real. La insignia dice, junto al tablero y a las sugerencias, si los datos están al día y si hay señales de descuadre, y qué contar si están mal.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar en la insignia, por sucursal visible: fecha y hora de los últimos datos aceptados de stock y de ventas, días hábiles desde la última carga de stock aceptada y % de pares activos con F < 0 en la última foto.
  2. **CA2 (ubicuo).** Abasto debe dar a cada sucursal el color rojo si los días hábiles sin carga superan `salud_dias_sin_carga_rojo_dias_habiles` (3) o el % con stock negativo es ≥ `salud_negativo_rojo_fraccion` (0,05); amarillo si los días sin carga superan `aviso_datos_antiguos_dias_habiles` (1) o el % negativo es ≥ `salud_negativo_amarillo_fraccion` (0,01); y verde en otro caso [PROPUESTA]; y a la empresa el peor color de sus sucursales visibles.
  3. **CA3 (ubicuo).** Abasto debe mostrar el color siempre con su texto: "Datos al día", "Revisa tus datos" o "Datos con problemas".
  4. **CA4 (por estado).** Mientras la insignia de una sucursal esté en rojo, Abasto debe mostrar en el tablero "Tus datos de {sucursal} tienen problemas: estos indicadores pueden no reflejar la realidad." y la lista "Cuenta estos productos", con los pares A/B (RF-IND-002.CA1) con F < 0, ordenados por DD × c descendente.
- **Fuentes:** [EXP §8.10] (stock negativo, días sin carga; insignia junto al tablero; sugerir contar los A); [EXP §8.15] (insignia: stock negativo, días sin carga, fecha y hora de los últimos datos); [EXP §9.2]; [EXP §9.3]; [EXP §10.6] (los descuadres son el dolor n.° 2 de las pymes, sin verificar).
- **Relacionados:** claves nuevas `salud_*` (§8); RF-SUG-001.CA8.

#### RF-IND-010 · Tablero de indicadores

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una pantalla con los 7 indicadores y la insignia, ordenados en pares de servicio e inventario para que bajar el stock a costa de más quiebres nunca parezca un logro. Cada número se puede abrir para ver cómo se calculó con los datos de la pyme.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar en `/indicadores` la insignia de salud arriba y los indicadores agrupados así: "¿Me falta lo importante?" (disponibilidad A/B junto a días de inventario), "¿Cuánto me cuesta?" (venta y margen perdidos junto a exceso), "¿Tengo plata dormida?" (stock sin movimiento junto a costo de mantener) y "¿Me sirve Abasto?" (adherencia).
  2. **CA2 (ubicuo).** Abasto debe mostrar en cada indicador el valor del mes en curso, el del último mes cerrado y la serie de los meses cerrados desde la primera carga, y en los porcentajes el cambio entre meses en puntos (pp).
  3. **CA3 (ubicuo).** Abasto debe permitir filtrar el tablero por sucursal (solo con `red_multisucursal`) y por clase de frecuencia y de valor en los indicadores que la usan.
  4. **CA4 (no deseado).** Si un indicador no se puede calcular, entonces Abasto debe mostrarlo vacío con el motivo en palabras (por ejemplo, "Sin precios de venta cargados: no puedo estimar la venta perdida."), sin ocultarlo.
  5. **CA5 (ubicuo).** Abasto debe ofrecer en cada indicador "¿Cómo se calcula?", con la definición en palabras, la fórmula y los números de la empresa en el período.
  6. **CA6 (opcional).** Donde la empresa haya respondido en el onboarding qué le duele más (05: quiebres, plata parada o tiempo de compra), Abasto debe mostrar primero el grupo de indicadores de ese dolor.
  7. **CA7 (por estado).** Mientras el usuario sea Encargado, Abasto debe mostrarle solo los valores de sus sucursales, sin el total de la empresa.
  8. **CA8 (ubicuo).** Abasto debe mostrar la sección "Desde tu línea base" de RF-IND-014 debajo de los indicadores.
- **Fuentes:** [ESP Motor] ("7 indicadores"); [EXP §8.1] (cada indicador de inventario junto a uno de servicio; tres preguntas); [EXP §8.15]; [EXP §11 pregunta 1] (qué indicador va primero); [PIF §3 punto 8] (mostrar vacíos y con el motivo los que no se pueden calcular); 00 §3.6 (% y pp por separado).
- **Relacionados:** RF-IND-002 a RF-IND-009, RF-IND-014.

### 3.10 Línea base, modo sombra y ahorro

Ruta web: `/indicadores/linea-base`. La línea base es la foto de cómo compraba la pyme antes de usar las sugerencias, medida con las mismas definiciones, el mismo panel de productos y los mismos costos que se usarán después. Sin ella Abasto no muestra ahorro [EXP §8.12].

#### RF-IND-011 · Iniciar y seguir el modo sombra

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** durante 4 a 8 semanas Abasto calcula sugerencias e indicadores, pero la pyme compra como siempre; así se mide su punto de partida sin que las sugerencias lo contaminen. El Administrador lo inicia y lo termina.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Administrador pulsa "Medir cómo compro hoy", Abasto debe crear una `linea_base` en `en_sombra` con `origen` = `modo_sombra` y `sombra_desde` = fecha de datos de la corrida vigente.
  2. **CA2 (no deseado).** Si la empresa no tiene ninguna carga de stock aceptada o ya tiene una línea base en `en_sombra`, entonces la API debe rechazar el inicio con "Para medir necesitas al menos una carga de stock aceptada." o "Ya estás midiendo desde el {sombra_desde}.", según el caso.
  3. **CA3 (por estado).** Mientras la línea base esté `en_sombra`, Abasto debe mostrar en `/sugerencias` el aviso "Modo sombra: Abasto calcula, pero tú compras como siempre. Así medimos tu punto de partida." y deshabilitar la creación de OC desde sugerencias (RF-COM-001.CA8) y, [E4], la priorización (RF-SUG-017.CA5), permitiendo las OC a mano y las cargas de OC externas [PROPUESTA].
  4. **CA4 (ubicuo).** Abasto debe mostrar el avance "Semana {n} de {modo_sombra_semanas_min} a {modo_sombra_semanas_max} · {d} de {D} días hábiles con datos de stock".
  5. **CA5 (por evento).** Cuando se cumplen `modo_sombra_semanas_min` (4) semanas desde `sombra_desde` y la fracción de días hábiles con foto de stock aceptada en todas las sucursales es ≥ `linea_base_dias_con_foto_min_fraccion` (0,8), Abasto debe habilitar "Congelar línea base" (RF-IND-012) y emitir `linea_base.lista_para_congelar` a los Administradores.
  6. **CA6 (por evento).** Cuando se cumplen `modo_sombra_semanas_max` (8) semanas desde `sombra_desde`, Abasto debe fijar `sombra_hasta`, levantar las restricciones de CA3 y avisar a los Administradores; si la fracción de días con foto es menor que `linea_base_dias_con_foto_min_fraccion`, debe mostrar "No hubo suficientes días con datos para una línea base justa." y ofrecer "Empezar de nuevo".
  7. **CA7 (por evento).** Cuando un Administrador pulsa "Terminar sin línea base", Abasto debe pasar la línea base a `descartada` (estado nuevo, §5.5) y levantar las restricciones de CA3.
  8. **CA8 (por estado).** Mientras el usuario sea Comprador o Encargado, Abasto debe mostrarle el estado del modo sombra sin las acciones de iniciarlo, congelarlo o terminarlo.
- **Fuentes:** [ESP Motor] ("modo sombra de 4 a 8 semanas"); [EXP §8.12 punto 1] ("Abasto calcula sugerencias y KPI, pero la pyme compra como siempre"); 00 §6.8 (`linea_base`), §8.5 y §9 (iniciar modo sombra: Administrador).
- **Relacionados:** `linea_base`; claves `modo_sombra_semanas_min`, `modo_sombra_semanas_max` y nueva `linea_base_dias_con_foto_min_fraccion`; evento nuevo `linea_base.lista_para_congelar`.

#### RF-IND-012 · Congelar la línea base con sus definiciones (preregistro)

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** antes de congelar, el Administrador ve y confirma qué se va a comparar, con qué definiciones, qué productos y qué costos. Una vez congelada, la línea base no cambia nunca.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar en la pantalla de congelar: el período (`sombra_desde` a `sombra_hasta` o a la fecha de datos), el panel (número de pares activos por sucursal), la fecha de la lista de costos que se va a fijar, la definición en palabras de cada uno de los 7 indicadores con los valores que usa (`factor_perdida_bajo`, `factor_perdida_alto`, `costo_mantener_anual`, `adherencia_tolerancia_fraccion`) y el valor de cada indicador en el período.
  2. **CA2 (por evento).** Cuando un Administrador confirma, Abasto debe pasar la línea base a `congelada` y guardar `congelada_en`, `confirmada_por`, `sombra_hasta` (si estaba vacío), `panel` (pares activos en el período), `lista_costos` (c vigente de cada producto del panel a esa fecha), `definiciones` y `valores`.
  3. **CA3 (por estado).** Mientras una línea base esté `congelada`, la API debe rechazar todo cambio en ella.
  4. **CA4 (ubicuo).** Abasto debe comparar contra la línea base congelada más reciente y conservar las anteriores en un historial de solo lectura; crear una nueva no borra ni cambia las anteriores.
  5. **CA5 (por evento).** Cuando la línea base queda congelada, Abasto debe mostrar "Listo. En 4 a 6 semanas deberías empezar a ver menos quiebres; la baja de inventario se nota en 3 a 6 meses, y más en los importados. Son referencias, no una promesa."
- **Fuentes:** [ESP Motor] ("línea base congelada"); [EXP §8.12 puntos 2, 3 y 7] (panel fijo, misma lista de costos, preregistro confirmado por la pyme); [EXP §8.13] (cuándo se ve el efecto); 00 §5.6 y §6.8.
- **Relacionados:** RF-IND-014.

#### RF-IND-013 · Línea base desde la historia cargada

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** si la pyme ya cargó varias semanas de fotos diarias de stock de antes de usar las sugerencias, puede usar esa historia como línea base y saltarse el modo sombra.
- **Criterios de aceptación:**
  1. **CA1 (opcional).** Donde la empresa tenga fotos de stock aceptadas (02) que cubran al menos `modo_sombra_semanas_min` (4) semanas con una fracción de días hábiles con foto ≥ `linea_base_dias_con_foto_min_fraccion` (0,8), todas anteriores a su primera OC creada desde sugerencias, Abasto debe ofrecer al Administrador "Usar mi historia como línea base".
  2. **CA2 (por evento).** Cuando el Administrador la elige, Abasto debe crear una `linea_base` con `origen` = `historia` y período igual a las últimas `modo_sombra_semanas_max` (8) semanas, o menos si no hay, de esa historia, y seguir con RF-IND-012.
  3. **CA3 (no deseado).** Si dentro de la ventana hay OC creadas desde sugerencias, entonces Abasto debe acortar la ventana para que termine el día anterior a la primera de ellas y, si así queda bajo `modo_sombra_semanas_min` semanas, no debe ofrecer la opción.
- **Fuentes:** [EXP §8.12 punto 1] ("si no hay historia de stock, se hacen 4 a 8 semanas en modo sombra"); [EXP §12 brecha 23] ("modo sombra de 4-8 semanas o 12 meses de historia"); [EXP §11 pregunta 7].
- **Relacionados:** campo nuevo `linea_base.origen`.

#### RF-IND-014 · Comparación con la línea base

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** "Desde tu línea base" compara la situación actual con la foto congelada usando los mismos productos y los mismos costos, y traduce la diferencia a plata con sus supuestos a la vista. Inventario y servicio van siempre juntos.
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras exista una línea base congelada y hayan pasado al menos `modo_sombra_semanas_min` (4) semanas desde `congelada_en`, Abasto debe mostrar "Desde tu línea base" comparándola con el período que termina en la fecha de datos y dura lo mismo que la línea base o, si aún no pasa ese tiempo, lo transcurrido desde `congelada_en`.
  2. **CA2 (ubicuo).** El trabajador debe calcular los dos períodos sobre el panel de la línea base (sus pares que siguen activos) y con su `lista_costos`, y Abasto debe mostrar aparte el número y el valor de los pares nuevos y de los descontinuados desde entonces.
  3. **CA3 (ubicuo).** Abasto debe mostrar para cada período, y su diferencia: disponibilidad A/B (cambio en pp), días de inventario (cambio en %), % de exceso (cambio en pp), stock sin movimiento valorizado (cambio en $) y venta perdida estimada (rango).
  4. **CA4 (ubicuo).** El trabajador debe calcular: caja liberada (una sola vez) = (DOI_base − DOI_actual) × CMV diario actual [CLP]; ahorro anual de mantener = h × caja liberada [CLP/año]; y margen recuperado anual = (Tasa_base − Tasa_actual) × Σ DD × p × H_año × f_p × margen% [CLP/año], con margen% = Σ (p − c) × DD / Σ p × DD de los pares A/B del panel con precio, y f_p bajo y alto; Abasto debe rotular cada cifra como "una sola vez" o "al año".
  5. **CA5 (no deseado).** Si la caja liberada resulta negativa, entonces Abasto debe mostrar "Comparado con tus ventas, tu inventario subió: hoy tienes ${X} más que en tu línea base." en lugar de un ahorro.
  6. **CA6 (por estado).** Mientras la disponibilidad A/B actual sea menor que la de la línea base, Abasto debe mostrar junto a la caja liberada "Ojo: bajó tu inventario, pero también tu disponibilidad. Parte de esta baja puede estar costándote ventas." y no debe rotularla como ahorro.
  7. **CA7 (por estado).** Mientras los meses del período actual no sean los de la línea base, Abasto debe mostrar "Comparas {meses actuales} con {meses de la línea base}. Si tu venta cambia por temporada, parte de la diferencia puede deberse a eso." y, desde que pase un año (52 semanas) desde `sombra_desde`, ofrecer también la comparación con las mismas semanas del año siguiente.
  8. **CA8 (por estado).** Mientras no exista una línea base congelada, Abasto debe mostrar "Todavía no tienes línea base: sin ella no podemos medir tu ahorro de forma justa." y, al Administrador, los botones de RF-IND-011 y RF-IND-013.
- **Fuentes:** [ESP Motor] ("ahorro demostrable con línea base congelada"); [EXP §8.11] (caja liberada una sola vez, ahorro de mantener, margen recuperado; trampas); [EXP §8.12 puntos 2 a 4] (panel fijo, ratios normalizados con la misma lista de costos, estacionalidad); [EXP §8.13].
- **Relacionados:** RF-IND-015.

#### RF-IND-015 · Reglas para comunicar el ahorro con honestidad

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** Abasto nunca promete un porcentaje ni usa las cifras que publican otros proveedores, que son casos autoinformados sin línea base. Muestra lo medido en la propia pyme, con rangos, supuestos visibles y el servicio al lado del inventario.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto no debe mostrar en ninguna pantalla, PDF, correo ni texto de ayuda cifras de ahorro o de mejora de otros proveedores o de casos publicados como referencia o expectativa para la pyme.
  2. **CA2 (ubicuo).** Abasto no debe prometer ni proyectar un porcentaje de ahorro futuro; solo debe mostrar diferencias medidas contra la línea base de la propia empresa.
  3. **CA3 (ubicuo).** Abasto debe expresar el cambio de una tasa o fracción (disponibilidad, tasa de quiebre, % de exceso, adherencia) en puntos (pp) y el de un monto o del DOI en %, cada uno con su unidad escrita: una disponibilidad que pasa de 90,0% a 94,0% se muestra "+4,0 pp" y nunca "+4%".
  4. **CA4 (ubicuo).** Abasto debe mostrar como rango o con la marca "estimado" toda cifra que dependa de f_p o de un h por defecto.
  5. **CA5 (ubicuo).** Abasto debe ofrecer en cada cifra de ahorro "¿De dónde sale?" con sus supuestos: h, f_p bajo y alto, número de pares del panel, fecha de la lista de costos y fechas de los dos períodos.
  6. **CA6 (ubicuo).** Abasto no debe mostrar una cifra de inventario o de caja liberada sin la disponibilidad A/B del mismo período en el mismo bloque.
- **Fuentes:** [ESP Motor] ("ahorro demostrable"); [EXP §8.14] (las cifras de proveedores son autoinformadas, sin verificar, y no deben usarse como promesa; % y pp por separado); [EXP §8.11] (mostrar siempre como rango con supuestos visibles); [EXP §8.1 punto 2]; 00 §3.6 y §3.7.
- **Relacionados:** RF-IND-014. Lo que dice Abastin en la conversación lo regula 05 con la misma regla de 00 §3.7.

#### RF-IND-016 · Resumen de indicadores para el panel de plataforma

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el fundador ve por empresa si los datos están sanos y si la empresa está midiendo su línea base, sin ver datos comerciales. Las OC enviadas y la adherencia son actividad comercial: se ven solo con un acceso de soporte vigente (§11 pregunta 14).
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La API debe entregar al panel de plataforma (01), por empresa y por medio de `resumen_empresa` (06 RF-SEG-006.CA3; 07 RF-BD-019): el color de la insignia de salud de la empresa (RF-IND-009.CA2), la fecha de los últimos datos aceptados y el estado de la línea base ("sin línea base", "midiendo, semana {n}" o "congelada el {fecha}") [PROPUESTA].
  2. **CA2 (ubicuo).** La API no debe entregar al super-admin, sin un acceso de soporte vigente, ningún monto, cantidad, producto, proveedor ni otro indicador de la empresa.
- **Fuentes:** [ESP Roles] ("por defecto no ve datos comerciales, solo resúmenes"); 00 §9 ("Ver indicadores: super-admin, resúmenes").
- **Relacionados:** panel de plataforma (01).

## 4. Requisitos no funcionales propios

Los tiempos, volúmenes y la disponibilidad los fija solo 06.

#### RNF-SUG-001 · Cuadratura entre tarjetas, lista, exportación y OC

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** los números de arriba cuadran con los de abajo y con lo que sale en la OC, siempre.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe dar, para un mismo usuario, corrida y filtros, el mismo valor al peso en "Cuánto comprar", en Σ "Valor" de la lista completa y en Σ "Valor" de la exportación. Se verifica con una prueba automática sobre los casos dorados de 03.
  2. **CA2 (ubicuo).** Abasto debe crear las líneas de RF-COM-001 con cantidades iguales a la "A comprar" de la lista para los mismos pares en el momento de crearlas. Se verifica con una prueba automática.
- **Fuentes:** [PIF §2.1.3] y [PIF §2.3.1] (A:services/compras_service.py:1-15, comprobado).

#### RNF-SUG-002 · Fidelidad de la explicación

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** lo que dice la explicación y lo que dicen las columnas es el mismo número, porque ambos salen de los intermedios guardados por el motor.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe leer todo número de la lista, del detalle y de la explicación del resultado guardado de la corrida (C2 y C3) y no debe recalcular ninguno de ellos en la web ni en la API, salvo el aporte y la Q de un ajuste recién creado, reemplazado o archivado, que se calculan con la fórmula del motor (RF-SUG-011.CA4, RF-MOT-120.CA5), y, [E4], el orden y los acumulados de la lista priorizada (RF-SUG-016), que usa los números de RF-MOT-203.
  2. **CA2 (ubicuo).** Abasto debe mostrar en las columnas de la lista, para cada par, los mismos valores que trae `valores{}` en los pasos de su explicación C3. Se verifica con una prueba automática sobre los casos dorados de 03.
- **Fuentes:** [PMC §8.2] (regla de diseño: el texto se genera desde los intermedios guardados); 00 C3.

#### RNF-COM-001 · Mismos datos en pantalla, PDF, Excel y correo

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una OC dice lo mismo en todas sus salidas.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar, para una misma OC y estado, las mismas líneas, cantidades, precios por unidad de compra, subtotales y totales en el PDF, el Excel, el correo y la pantalla. Se verifica con una prueba automática que los compara campo a campo.
  2. **CA2 (ubicuo).** Abasto debe calcular los totales con los montos sin redondear y redondear solo al mostrar, de modo que total neto + IVA = total con IVA al peso en las cuatro salidas.
  3. **CA3 (ubicuo).** El archivo para el sistema de la pyme (RF-COM-038) debe traer las mismas cantidades y precios netos por unidad de compra que el Excel de la OC; el total neto de cada línea es cantidad × precio sin redondear. El Excel para el proveedor suma por producto las líneas de reposición, calzadas y de pedidos de sucursal (RF-COM-037.CA4); el archivo para el sistema deja una fila por línea, y sus filas de un producto suman lo mismo que la fila del Excel.
- **Fuentes:** 00 §3.3.

#### RNF-IND-001 · Indicadores reproducibles y línea base inmutable

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** con los mismos datos y la misma configuración, un indicador da siempre lo mismo, y lo congelado no se mueve.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El trabajador debe dar los mismos valores de `indicador` al recalcular un período con las mismas cargas aceptadas, las mismas corridas y la misma configuración. Se verifica con una prueba automática en dos ejecuciones seguidas.
  2. **CA2 (ubicuo).** La API debe rechazar toda operación que cambie una `linea_base` en `congelada`. Se verifica con una prueba automática que intenta cada operación de escritura sobre una línea base congelada.
- **Fuentes:** [EXP §8.12 punto 7] ("una foto de línea base que no cambia"); 00 §6.8.

#### RNF-IND-002 · Redondeo de lo que se muestra

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** se calcula con todos los decimales y se redondea solo para mostrar, con una regla única.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar los porcentajes y los puntos con 1 decimal, los días hábiles con 1 decimal, la venta diaria con 2 decimales, las unidades con hasta 2 decimales solo si la unidad base es fraccionable, y los montos según 00 §3.3.
- **Fuentes:** 00 §3.3, §3.6 y §3.7.

## 5. Datos que usa y produce

### 5.1 Entidades que usa (de 00 §5)

| Entidad | Para qué |
|---|---|
| `empresa`, `sucursal`, `usuario`, `membresia`, `membresia_sucursal` | Datos del PDF y del correo, sucursales visibles, roles |
| `plan`, `plan_asignado` | Funciones habilitadas (`red_multisucursal`, `abastin_permanente`) vía C6 |
| `acceso_soporte` | Lectura del super-admin |
| `producto`, `proveedor`, `producto_proveedor`, `ruta_traslado`, `calendario`, `feriado`, `dia_especial`, `dia_pedido_proveedor` | Condiciones de compra, costos, precios, correo de pedidos, monto mínimo, flete, plazos de traslado, días hábiles |
| `carga_archivo`, `foto_stock`, `venta`, `comprometido`, `mapeo_documento` | Frescura, indicadores diarios, venta neta |
| `corrida_motor`, `resultado_motor` (C2 y C3), `resultado_traslado`, `clasificacion`, `plazo_medido`, `configuracion_motor`, `politica_asignada` | Sugerencias, explicación, traslados sugeridos, clases, plazo vigente, h y f_p |
| `propuesta` | Recepciones inferidas y propuestas de Abastin sobre entidades de 04 |
| `notificacion`, `auditoria` | Avisos y registro |

### 5.2 Entidades de las que este capítulo es dueño

`orden_compra`, `orden_compra_linea`, `recepcion`, `recepcion_linea`, `traslado`, `traslado_linea`, `ajuste_manual`, `regla_recurrente`, `linea_base`, `indicador` (00 §5) y la entidad nueva `episodio_sugerencia` (§5.4).

### 5.3 Campos funcionales nuevos

| Entidad | Campo | Significado | Dueño |
|---|---|---|---|
| `orden_compra` | `enviada_en` | Instante en que pasó a `enviada` (RF-SUG-008.CA2) | 04 |
| `orden_compra` | `correo_para` (canónico, 00 §5.3) | Destinatarios del correo de envío: `proveedor.correo_pedidos` y las copias a usuarios de la empresa (RF-COM-011.CA1) | 04 |
| `orden_compra` | `correo_estado` (canónico, 00 §5.3) | `pendiente`, `enviado`, `fallido` o `rebotado` (RF-COM-011.CA3, CA5 y CA6) | 04 |
| `orden_compra` | `notas` (canónico, 00 §5.3) | Texto plano para el proveedor, hasta `oc_notas_max_caracteres` caracteres | 04 |
| `orden_compra` | `motivo_rechazo` | Último motivo de rechazo del Administrador | 04 |
| `orden_compra` | `motivo_cierre_texto` | Texto del motivo cuando el código es `OTRO` | 04 |
| `orden_compra_linea` | `motivo_cambio_texto` | Texto del motivo de cambio cuando es `OTRO` | 04 |
| `orden_compra_linea` | `es_relleno` | La línea entró por el relleno del monto mínimo | 04 |
| `orden_compra_linea` | `es_referencial`, `referencial_confirmada_por` | El par estaba en rojo y quién confirmó el número | 04 |
| `orden_compra_linea` | `tiene_excepcion_proveedor`, `excepcion_texto` | El proveedor aceptó una cantidad fuera de MOQ o múltiplo | 04 |
| `orden_compra_linea` | `banderas` | Banderas de línea de §5.6 | 04 |
| `recepcion` | `propuesta_id` | Propuesta de recepción inferida que la originó | 04 |
| `traslado` | `motivo_anulacion` | Motivo al anular un borrador | 04 |
| `traslado_linea` | `cantidad_sugerida`, `motivo_cambio`, `motivo_cambio_texto` | Lo que sugirió 03 y por qué se cambió | 04 |
| `ajuste_manual` | `aporte` | Lo que el ajuste agrega o quita a la compra del par en la corrida vigente [u] | 04 |
| `ajuste_manual` | `orden_compra_linea_id` (canónico, 00 §5.4) | Línea de OC que cerró el ajuste | 04 |
| `regla_recurrente` | `motivo_codigo` | Código del catálogo de §3.0 | 04 |
| `linea_base` | `origen` (`modo_sombra`, `historia`) | Cómo se armó | 04 |
| `indicador` | `detalle` | Pares incluidos, excluidos (sin costo o sin precio) y días medidos | 04 |
| `sucursal` | `direccion` | Dirección de despacho para el PDF y el correo | 01 |
| `empresa` | `correo_oc_pausado_en` | Instante en que se pausó el envío de OC por correo de la empresa; nulo = activo (RF-COM-024.CA4) | 01 |
| `resultado_motor` (C2) | `proveedor_id`, `semaforo_motivos[]`, `transito_a_tiempo`, `es_riesgo_quiebre`, `exceso`, `monto_exceso_clp` | Proveedor usado para R y L; motivos del color; T_L, riesgo de quiebre y exceso con las reglas de RF-SUG-002.CA3 y RF-IND-005.CA1 (03 RF-MOT-130) | 03 |

`ajuste_manual.cantidad_resultante` (canónico) es la cantidad del par después de aplicar ese ajuste sobre la base acumulada de los anteriores (RF-MOT-120); la del último ajuste vigente del par, con piso 0, es la Q del par (RF-SUG-011.CA2).

### 5.4 Entidad nueva: `episodio_sugerencia`

| Campo | Significado |
|---|---|
| `empresa_id` | Sí (RLS) |
| `producto_id`, `sucursal_id` | Par |
| `corrida_id`, `fecha_inicio` | Corrida y fecha de datos en que se abrió (s) |
| `cantidad_sugerida` | Q_sug [u] |
| `revision_dias_habiles`, `plazo_dias_habiles` | R y L del par en esa corrida |
| `costo_unitario_clp` | v al abrir el episodio |
| `fecha_fin` | s + R días hábiles |
| `cantidad_comprada` | Q_comp [u] |
| `estado` | `abierto`, `seguido`, `ajustado`, `no_comprado` |
| `dias_quiebre_fraccion`, `exceso_final_clp` | Resultado en la ventana (s, s + R + L] (RF-IND-008.CA5) |

Máquina simple: `abierto → seguido | ajustado | no_comprado`, por el sistema (RF-IND-008.CA2). Tabla de hechos: no se borra.

### 5.5 Estado nuevo

`linea_base`: `en_sombra → descartada`, por un Administrador (RF-IND-011.CA7). `descartada` es terminal y no se usa en comparaciones. La máquina completa queda `en_sombra → congelada | descartada`.

### 5.6 Códigos de este capítulo

- Catálogos de motivos de cambio y de cierre: §3.0.
- Banderas de línea de OC: `orden_compra_linea.banderas` usa los códigos del catálogo de 03 (RF-MOT-132), con su texto, porque un código nuevo de bandera solo se agrega allí (RF-MOT-132.CA3). En una línea pueden aparecer las banderas del resultado del par (por ejemplo `MOQ_EXCESIVO`, `COSTO_SIN_DATO` si no hay costo para valorizar, `REFERENCIAL` si el par está en rojo) más dos banderas propias de la línea de OC que 04 pide a 03 agregar a su catálogo como "banderas de línea de OC":

| Código | Cuándo | Texto para el usuario |
|---|---|---|
| `SIN_CONDICIONES_PROVEEDOR` | La línea no tiene `producto_proveedor` con ese proveedor (RF-COM-002.CA2) | "No tengo las condiciones de compra de este producto con {proveedor}: uso 1 unidad por unidad de compra." |
| `EXCEPCION_PROVEEDOR` | Cantidad fuera de MOQ o múltiplo aceptada por el proveedor (RF-COM-003.CA4) | "El proveedor aceptó esta cantidad: {excepcion_texto}." |

Cuando 03 los agregue a RF-MOT-132, rige el texto de su catálogo. Ninguna otra bandera de línea se define en este capítulo.

## 6. Interfaces

### 6.1 Lo que este capítulo define y publica

| Interfaz | Hacia | Contenido | Requisito |
|---|---|---|---|
| C5 Estado de compras | 03 | Líneas de OC con saldo, fecha esperada y atraso; recepciones; traslados enviados; pares "ya en borrador" | RF-COM-023 |
| Tipos de propuesta sobre entidades de 04 (C4) | 05 | Tabla 6.2 | — |
| Datos para las herramientas de lectura de Abastin | 05 | Resumen y filas de sugerencias con su explicación, ajustes y reglas, OC (lista, detalle, atrasos), traslados, indicadores y estado de la línea base, siempre filtrados por el contexto C7 | RF-SUG-002, RF-SUG-003, RF-COM-021, RF-TRA-007, RF-IND-010 |
| Resumen para el panel de plataforma | 01 | Insignia, últimos datos y línea base, por medio de `resumen_empresa` (06 RF-SEG-006.CA3) | RF-IND-016 |
| Eventos de dominio | 01 (avisos), 06 (monitoreo) | §7.2 | — |
| Contenido del correo al proveedor | 06 | Asunto, cuerpo, adjuntos, respuesta-a | RF-COM-011 |

### 6.2 Tipos de propuesta sobre entidades de 04

Aplicar una propuesta llama a la misma operación de la API que usaría la persona, con su rol y sus permisos (00 C4).

| Tipo | Origen | Cambio que propone | Operación que la aplica | Quién puede confirmarla |
|---|---|---|---|---|
| `recepcion.confirmar_inferida` | motor | Recepción de una OC en un día (una o más líneas), con fecha y cantidades inferidas; `clave_dedup` = `recepcion_inferida:<orden_compra_id>:<fecha>` (03 RF-MOT-024.CA1, RF-MOT-150) | `POST /api/v1/recepciones` con `origen` = `inferida_confirmada` (RF-COM-014, RF-COM-017.CA3); si el usuario cambia la fecha o la cantidad en el detalle de la OC, se registra con la operación normal (`POST /api/v1/recepciones` con `origen` = `inferida_confirmada` y `propuesta_id`) y la propuesta queda `rechazada` con `resolucion_motivo` = `editada_en_formulario`; sin cambios se usa `POST /api/v1/propuestas/{id}/aplicar` (05 RF-ABA-052.CA2) | Comprador, Administrador, Encargado del destino |
| `orden_compra.registrar_fecha_confirmada` | abastin | Registrar la fecha confirmada de una OC atrasada | RF-COM-013.CA1 | Comprador, Administrador |
| `orden_compra_linea.cancelar_saldo` | abastin | Dejar de esperar el saldo de una línea atrasada | RF-COM-013.CA3 | Comprador, Administrador |
| `ajuste_manual.crear` | abastin | Crear un ajuste manual con frase, N y motivo | RF-SUG-010 | Comprador, Administrador |

Retirado: `oc_borrador_crear`. Abastin no arma OC: lleva al armado de RF-COM-001, que agrupa por proveedor y respeta mínimos y múltiplos (05 RF-ABA-070.CA3; 00 §10.2 C4).

### 6.3 Lo que consume y lo que pide a otros capítulos

Estado al 01-11-2026: los pedidos de la tercera columna quedaron resueltos en la conciliación del editor jefe (00 versión 2, 01, 03, 05, 06 y 07), salvo el (12) de 03, que es de la etapa 4 (RF-MOT-203). La columna se conserva como registro.

| De | Qué consume | Pedido pendiente (sin ID todavía) |
|---|---|---|
| 03 | C2, C3, `resultado_traslado`, `clasificacion`, plazo vigente, política efectiva, catálogo de motivos y banderas con sus textos, propuestas `recepcion.confirmar_inferida`, función de redondeo, función de relleno del monto mínimo | (1) Agregar a C2 `proveedor_id` y `semaforo_motivos[]`. (2) Confirmar que `sugerido` de C2 ya viene redondeado a MOQ y múltiplo. (3) Exponer el cálculo de RF-MOT-120 (base acumulada y redondeo con u = 0) como función reutilizable, para recalcular en el momento el aporte y la Q de un ajuste recién guardado (RF-SUG-011.CA4). (4) Exponer el relleno como función que recibe las líneas de una OC, M y F y devuelve candidatos, Δ, c_i y una decisión (`rellenar`, `esperar`, `elegir`) con su texto (RF-COM-004). (5) Textos de `origen_politica` y `paso_arbol`. (6) Marca de mes censurado por mes para el detalle (RF-SUG-007.CA4). (7) Definir cómo cuenta el saldo mientras una recepción inferida está pendiente. (8) Contenido de la propuesta `recepcion.confirmar_inferida`: línea de OC, R̂, fecha. (9) Texto del período de revisión efectivo por monto mínimo (Paso 13 punto 1). (10) En §3.13, agregar el piso 0 final (Q = máx(0, `cantidad_resultante` del último ajuste del par)); en RF-MOT-121.CA1, adoptar la regla de avance de RF-SUG-014.CA2 (sumar `cada_dias_corridos` las veces que haga falta hasta pasar D); en GD-43, agregar la variante con dos ajustes "nunca menos de 12" sobre IP 7 y sugerido 3 (aportes 2 y 0, Q = 5). (11) Agregar a RF-MOT-132 las banderas de línea de OC `SIN_CONDICIONES_PROVEEDOR` y `EXCEPCION_PROVEEDOR` con los textos de §5.6. (12) [E4] Al detallar RF-MOT-203, entregar por par los números que muestran RF-SUG-016 y RF-SUG-017: días en riesgo, margen en riesgo MR, costo C, Ratio = MR / C, margen típico de la empresa para los productos sin precio y la cantidad parcial "solo lo justo" (L + R, sin stock de seguridad) llevada a MOQ y múltiplo [EXP §7.11] |
| 02 | Maestros de §5.2, cargas de OC y recepciones externas, mapeo de documentos, fotos de stock | (1) Marca de unidad de compra fraccionable (RF-COM-003.CA2). (2) Reglas de reemplazo de las OC externas cargadas, que no deben tocar OC de origen `abasto` (RF-COM-022). (3) Si se aceptan fotos de stock históricas, para RF-IND-013 |
| 01 | C6, roles, sucursales visibles, mecanismo de avisos, datos de la empresa, alertas de plataforma | (1) Campo `sucursal.direccion`. (2) Mostrar el resumen de RF-IND-016 en el panel. (3) Campo `empresa.correo_oc_pausado_en`, tipo de alerta de plataforma `correo_oc_pausado` y la acción del super-admin "Reanudar el envío de OC por correo" desde esa alerta, auditada (RF-COM-024.CA4 y CA5) |
| 05 | Mecanismo de propuestas (C4) y su edición en formulario (RF-ABA-052.CA2), respuesta del onboarding sobre el dolor principal ([EXP §11 pregunta 1]) y sobre qué hace el cliente cuando falta un producto ([EXP §11 pregunta 33]) | (1) Herramientas de lectura sobre los datos de 6.1. (2) Proponer `factor_perdida_bajo` y `factor_perdida_alto` desde la pregunta 33 |
| 06 | Envío técnico del correo con aviso de rebote y de queja, generación y guardado de PDF y Excel, monitoreo, registro de auditoría | (1) Aviso de rebote del servicio de correo con el identificador del envío (RF-COM-011.CA6). (2) Conteo por empresa de envíos, rebotes y quejas de los correos de OC en una ventana de días corridos (RF-COM-024.CA4) |
| 07 | Modelo físico y API | Acciones de la tabla 6.4, idempotentes, con las rutas de RF-API-012 y las rutas nuevas marcadas en esa tabla |

### 6.4 Acciones de la API (para 07)

Rutas como subrecurso en infinitivo con POST (00 §3.1). Las rutas finales son las de 07 (00 §1.2): esta tabla usa las de 07 RF-API-011 a RF-API-015, todas ya presentes en 07. Todas validan la transición contra 00 §6.1 o §6.2 y el rol contra 00 §9.

| Acción | Transición o efecto | Requisito |
|---|---|---|
| `POST /api/v1/ordenes_compra/desde_sugerencias` | (nueva) → `borrador` por proveedor × destino | RF-COM-001 |
| `POST /api/v1/ordenes_compra` | (nueva) → `borrador`, a mano | RF-COM-002 |
| `POST /api/v1/ordenes_compra/{id}/lineas/{linea_id}/confirmar_referencial` | Sin cambio de estado: guarda `referencial_confirmada_por` | RF-SUG-006.CA5 |
| `POST /api/v1/ordenes_compra/{id}/lineas/{linea_id}/marcar_excepcion` | Sin cambio de estado: guarda `tiene_excepcion_proveedor`, `excepcion_texto` y la bandera `EXCEPCION_PROVEEDOR` | RF-COM-003.CA4 |
| `POST /api/v1/ordenes_compra/{id}/pedir_aprobacion` | `borrador` → `por_aprobar` | RF-COM-006 |
| `POST /api/v1/ordenes_compra/{id}/retirar` | `por_aprobar` → `borrador` | RF-COM-006 |
| `POST /api/v1/ordenes_compra/{id}/aprobar` | `borrador` o `por_aprobar` → `aprobada` | RF-COM-006, RF-COM-007 |
| `POST /api/v1/ordenes_compra/{id}/rechazar` | `por_aprobar` → `borrador` | RF-COM-007 |
| `POST /api/v1/ordenes_compra/{id}/enviar_correo` | `aprobada` → `enviada` (al aceptar el servicio). Entrada: solo `cc_usuario_ids` (usuarios activos de la empresa, hasta `oc_correo_copias_max`), sin `para` ni `mensaje` libres; el destinatario sale de `proveedor.correo_pedidos` | RF-COM-011, RF-COM-024 |
| `POST /api/v1/ordenes_compra/{id}/reenviar_correo` | Sin cambio de estado. Entrada: solo `cc_usuario_ids` | RF-COM-011.CA7, RF-COM-024 |
| `POST /api/v1/ordenes_compra/{id}/marcar_enviada` | `aprobada` → `enviada`, con `medio_envio` `pdf`, `excel` o `externo` | RF-COM-012 |
| `PATCH /api/v1/ordenes_compra/{id}/fecha_envio` | Sin cambio de estado; solo sin recepciones | RF-COM-012.CA4 |
| `POST /api/v1/ordenes_compra/{id}/relleno` | Sin cambio de estado: decisión de relleno del monto mínimo de 03 RF-MOT-105 | RF-COM-004 |
| `POST /api/v1/ordenes_compra/{id}/registrar_confirmacion` | Sin cambio de estado | RF-COM-013 |
| `POST /api/v1/ordenes_compra/{id}/lineas/{linea_id}/cancelar_saldo` | Sin cambio, o → `cerrada_con_faltante` | RF-COM-013 |
| `POST /api/v1/recepciones` | → `recepcion_parcial` o `cerrada`. Acepta `origen` = `inferida_confirmada` con `propuesta_id` (recepción inferida editada antes de confirmar) | RF-COM-014, RF-COM-015, RF-COM-017 |
| `PATCH /api/v1/recepciones/{id}` | Sin cambio, o → `cerrada` por RF-COM-015 | RF-COM-016 |
| `POST /api/v1/propuestas/{id}/aplicar`, `POST /api/v1/propuestas/{id}/rechazar` (de 05) | Recepción inferida confirmada sin cambios, o rechazada | RF-COM-017 |
| `POST /api/v1/ordenes_compra/{id}/cerrar_con_faltante` | → `cerrada_con_faltante` | RF-COM-018 |
| `POST /api/v1/ordenes_compra/{id}/anular` | → `anulada` | RF-COM-019 |
| `POST /api/v1/traslados/desde_sugeridos`, `POST /api/v1/traslados` | (nuevo) → `borrador` | RF-TRA-002 |
| `POST /api/v1/traslados/{id}/aprobar` | `borrador` → `aprobado` | RF-TRA-010 |
| `POST /api/v1/traslados/{id}/preparar` | `aprobado` → `en_preparacion` | RF-TRA-010 |
| `POST /api/v1/traslados/{id}/enviar` | `aprobado`, `en_preparacion` → `enviado` | RF-TRA-003 |
| `POST /api/v1/traslados/{id}/recibir` | `enviado`, `recibido_parcial` → `recibido_parcial`, `recibido` | RF-TRA-004 |
| `POST /api/v1/traslados/{id}/anular` | `borrador`, `aprobado`, `en_preparacion` → `anulado` | RF-TRA-005 |
| `POST /api/v1/lineas_base` | (nueva) → `en_sombra` con `origen` = `modo_sombra` | RF-IND-011 |
| `POST /api/v1/lineas_base/desde_historia` | (nueva) → `en_sombra` con `origen` = `historia` | RF-IND-013 |
| `POST /api/v1/lineas_base/{id}/congelar` | `en_sombra` → `congelada` | RF-IND-012 |
| `POST /api/v1/lineas_base/{id}/descartar` | `en_sombra` → `descartada` | RF-IND-011 |
| `POST /api/v1/reglas_recurrentes/{id}/pausar`, `…/{id}/reactivar`; `DELETE /api/v1/reglas_recurrentes/{id}` | Pausa, reactiva o elimina una regla recurrente | RF-SUG-013 |
| `POST /api/v1/exportaciones` | Exportación de una pantalla (`documentos.exportar`, 06 RF-SEG-016) | RF-SUG-004.CA6, RF-SUG-015.CA3, RF-COM-021.CA6 |

## 7. Auditoría y avisos

### 7.1 Acciones auditadas

Además de toda transición de estado hecha por una persona (00 §6), quedan en `auditoria` con antes y después:

| Entidad | Acciones |
|---|---|
| `ajuste_manual` | Crear, reemplazar, sumar, quitar (archivar) |
| `regla_recurrente` | Crear, editar, pausar, reactivar, eliminar |
| `orden_compra` y `orden_compra_linea` | Crear, agregar o quitar línea (con motivo), cambiar cantidad (con motivo), confirmar línea referencial, marcar excepción del proveedor, cambiar proveedor, destino o `notas`, pedir aprobación, retirar, aprobar, rechazar (con motivo), descargar PDF o Excel para el proveedor, enviar por correo (destinatario y copias), reenviar, envío rechazado por el límite de una empresa nueva (RF-COM-024.CA3), marcar enviada (medio y fecha), corregir fecha de envío, registrar fecha confirmada, cancelar saldo, cerrar con faltante, anular |
| `recepcion` | Registrar, corregir (con motivo), confirmar o rechazar una recepción inferida |
| `orden_compra` (pregunta de recepción) | Responder "¿Llegó el pedido?" (`orden_compra.recepcion_respondida`: respuesta, fecha nueva, canal y día de insistencia; RF-COM-035.CA8) |
| `traslado` y `traslado_linea` | Crear, cambiar cantidad (con motivo), enviar, recibir, anular |
| `linea_base` | Iniciar modo sombra, congelar (con las definiciones confirmadas), descartar, crear desde historia |
| `proveedor` | Guardar el correo de pedidos desde el envío (RF-COM-011.CA4); cambiar el canal de pedido (`proveedor.canal_cambiado`, sin guardar el número ni la dirección; RF-COM-025) |
| `orden_compra` (proveedor y portal) | Confirmación y despacho del proveedor por su enlace (`orden_compra.confirmada_por_proveedor`, `orden_compra.despachada_por_proveedor`; RF-COM-026) y "Ya lo cargué" en el portal (`orden_compra.cargada_en_portal`; RF-COM-025.CA3) |
| `empresa` | Pausar el envío de OC por correo (sistema, RF-COM-024.CA4) y reanudarlo (super-admin, 01); cambiar o borrar el formato de OC para su sistema (`empresa.datos_actualizados`, RF-COM-038.CA9) |
| `orden_compra` (para tu sistema) | Descargar una o varias OC para el sistema de la pyme (`exportacion.generada` con tipo, formato, órdenes, líneas, avisos, filtros e IP; RF-COM-038) |

Las acciones del super-admin con acceso de soporte quedan con su `acceso_soporte_id` (00 §6.6).

### 7.2 Eventos que emite

| Evento | Cuándo | Avisa a | Requisito |
|---|---|---|---|
| `oc.por_aprobar` | OC pasa a `por_aprobar` | Administradores | RF-COM-006 |
| `oc.aprobada`, `oc.rechazada` | Resultado de la aprobación | Quien creó la OC | RF-COM-007 |
| `oc.atrasada` | Línea pasa a atrasada | Compradores, Administradores, Encargados del destino | RF-COM-020 |
| `oc.envio_fallido` (nuevo) | El correo de una OC rebotó | Quien la envió | RF-COM-011 |
| `oc.correo_pausado` (nuevo) | Se pausó el envío de OC por correo de la empresa por rebotes o quejas | Administradores; super-admin (alerta de plataforma) | RF-COM-024 |
| `oc.recepcion_registrada` (nuevo) | Se registra una recepción | Quien creó la OC | RF-COM-014 |
| `oc.recepcion_por_confirmar` (nuevo) | Una OC en camino llegó a su fecha esperada y nadie confirmó si llegó: uno por OC y día hábil, hasta 5; solo en la bandeja | Encargados del destino; desde el 3.er día hábil, también el encargado de compras y su reemplazo (05 RF-ABA-150); sin Encargado en el destino, el encargado de compras desde el primer día | RF-COM-035 |
| `traslado.enviado` | Traslado pasa a `enviado` | Encargados del destino | RF-TRA-003 |
| `traslado.con_diferencia` | Traslado recibido con diferencias | Comprador que lo creó, Administradores | RF-TRA-004 |
| `traslado.atrasado` (nuevo) | Traslado pasa a atrasado | Compradores, Administradores, Encargados del origen y del destino | RF-TRA-006 |
| `linea_base.lista_para_congelar` (nuevo) | El modo sombra cumple las condiciones para congelar | Administradores | RF-IND-011 |
| `propuesta.creada` (de 05) | Recepción inferida creada por 03 | Compradores, Administradores, Encargados del destino | RF-COM-017 |

## 8. Decisiones abiertas y propuestas

Los puntos 1 a 6 quedaron cerrados por el editor jefe el 01-11-2026 en 00 versión 2: claves en §8.4 y §8.5, `episodio_sugerencia` en §5.6, estado `descartada` de `linea_base` en §6.8, campos y eventos en §5 y §10.3, y exceso sobre IP en §4.3. Sus valores siguen [PROPUESTA] hasta que el fundador los confirme (§11). El punto 18 también quedó dado de alta en 00 §8.4.

| # | Propuesta o pendiente | Dónde | Decide |
|---|---|---|---|
| 1 | Claves nuevas para 00 §8 (valores [PROPUESTA] salvo la primera): `ajuste_vigencia_defecto_dias_corridos` = 7 (E) [PIF §2.2.1]; `regla_recurrente_fin_defecto_dias_corridos` = 90 (E); `venta_perdida_ventana_semanas` = 12 (E, dentro de 8 a 12 de [EXP §8.3]); `adherencia_min_episodios` = 30 (E); `linea_base_dias_con_foto_min_fraccion` = 0,8 (E); `salud_dias_sin_carga_rojo_dias_habiles` = 3 (E); `salud_negativo_amarillo_fraccion` = 0,01 y `salud_negativo_rojo_fraccion` = 0,05 (E) | RF-SUG-010, RF-SUG-013, RF-IND-003, RF-IND-008, RF-IND-009, RF-IND-011 | Editor jefe; fundador (pregunta 9) |
| 2 | Valores de `factor_perdida_bajo` = 0,2 y `factor_perdida_alto` = 0,6 hasta que la pyme responda la pregunta OB14 del onboarding (05 RF-ABA-010; [EXP §11 pregunta 33]) | RF-IND-003 | Fundador (pregunta 3) |
| 3 | Entidad nueva `episodio_sugerencia` para medir la adherencia de forma determinista | §5.4, RF-IND-008 | Editor jefe y 07 |
| 4 | Estado nuevo `descartada` en `linea_base` | §5.5, RF-IND-011 | Editor jefe |
| 5 | Campos nuevos de §5.3 y eventos nuevos de §7.2 | §5.3, §7.2 | Editor jefe, 01, 03 y 07 |
| 6 | El exceso se calcula sobre IP (descuenta el comprometido), no sobre "stock + tránsito" bruto como dice el glosario: lo ya vendido por entregar no es exceso | RF-IND-005, RF-SUG-002 | Editor jefe (ajustar 00 §4.3 si se acepta) |
| 7 | Se supone que `sugerido` de C2 ya viene redondeado; si 03 lo entrega sin redondear, la adherencia y la OC usan la versión redondeada | RF-COM-001, RF-IND-008 | 03 |
| 8 | En la etapa 1 una recepción no se corrige si la OC ya está cerrada; se propone evaluar la transición `cerrada` → `recepcion_parcial` (Administrador, con motivo) para corregir plazos mal medidos | RF-COM-016 | Editor jefe (00 §6.1) |
| 9 | Durante el modo sombra se bloquea crear OC desde las sugerencias y, [E4], priorizar | RF-IND-011.CA3, RF-COM-001.CA8, RF-SUG-017.CA5 | Fundador (pregunta 1) |
| 10 | El conjunto "A/B" de la disponibilidad es F-A y F-B por frecuencia en la sucursal, más los críticos, sin contra pedido ni no comprar | RF-IND-002.CA1 | Fundador (pregunta 6) |
| 11 | Las OC externas son de solo lectura en Abasto | RF-COM-022 | Fundador (pregunta 7) |
| 12 | Al deshabilitar la red, los traslados abiertos se pueden terminar | RF-TRA-008.CA2 | 01 con el fundador (00 §11 punto 14) |
| 13 | Todo cambio de cantidad respecto de lo sugerido pide motivo (no solo los que salen de ±20%) | RF-COM-005 | Fundador (pregunta 4) |
| 14 | El ajuste "N unidades" admite N negativo ("N unidades menos") | RF-SUG-010.CA1 | Fundador (pregunta 5) |
| 15 | Una cantidad fuera de MOQ o múltiplo puede pasar a aprobación solo con la excepción escrita del proveedor | RF-COM-003.CA4 | Fundador (pregunta 8) |
| 16 | La investigación pone en la etapa 1 un grupo de comparación para la línea base [EXP §12 brecha 23], pero el fundador no lo incluyó; queda para la etapa 4 junto al valor agregado de los ajustes con contrafactual y el GMROI | §10 | Fundador (pregunta 10) |
| 17 | La priorización cuando no alcanza la caja (RF-SUG-016 y RF-SUG-017) va en la etapa 4 con el tope de presupuesto (RF-MOT-203), como recomienda 03 en su pregunta F-13, aunque la investigación la pone en la etapa 1 [EXP §12 brecha 26]. Es la única decisión abierta del tema y se decide junto con F-13: si el fundador elige la etapa 1, RF-SUG-016 y RF-SUG-017 vuelven a §3.3 con etapa 1 y 03 cambia a la vez la etapa de RF-MOT-203 | §3.3, RF-SUG-016, RF-SUG-017; 03 F-13 y RF-MOT-203 | Fundador (pregunta 11) |
| 18 | Claves nuevas del correo de la OC para 00 §8.4, todas [PROPUESTA] y de plataforma (P): `oc_correo_copias_max` = 3; `oc_notas_max_caracteres` = 500; `correo_oc_antiguedad_min_dias_corridos` = 14; `tasa_correos_oc_nueva_por_dia` = 10; `correo_oc_quejas_max_fraccion` = 0,05; `correo_oc_quejas_ventana_dias_corridos` = 7; `correo_contacto_plataforma` (dirección de contacto que fija el fundador) | RF-COM-002, RF-COM-011, RF-COM-024 | Editor jefe y 06; fundador (pregunta 12) |

## 9. Trazabilidad

| Decisión del fundador [ESP] | Requisitos |
|---|---|
| Comprar mejor explicando cada número [ESP Producto] | RF-SUG-003, RF-SUG-005, RF-SUG-007, RNF-SUG-002, RF-IND-010 |
| Sugerencias y OC con ciclo completo en Gratis [ESP Planes] | RF-SUG-001 a RF-SUG-015, RF-COM-001 a RF-COM-024 |
| Multisucursal con bodega central y traslados en Pago [ESP Planes] | RF-SUG-009.CA5, RF-TRA-001 a RF-TRA-008, RF-IND-002.CA6 |
| Administrador aprueba; Comprador arma; Encargado solo sus sucursales [ESP Roles] | RF-SUG-009, RF-COM-006, RF-COM-007, RF-COM-014.CA7, RF-COM-021.CA5, RF-TRA-007.CA5, RF-IND-010.CA7 |
| Super-admin solo resúmenes [ESP Roles] | RF-SUG-009.CA3, RF-IND-016 |
| Resumen: cuánto comprar, riesgo de quiebre, sobrestock [ESP Recorrido 5] | RF-SUG-002 |
| Lista filtrable por proveedor, sucursal y clases [ESP Recorrido 5] | RF-SUG-003, RF-SUG-004 |
| Explicación en palabras y modelo usado por producto [ESP Recorrido 5] | RF-SUG-005, RF-SUG-007 |
| Ajuste manual con motivo [ESP Recorrido 5] | RF-SUG-010 a RF-SUG-015, RF-COM-005 |
| OC por proveedor con mínimos y múltiplos [ESP Recorrido 6] | RF-COM-001 a RF-COM-004 |
| Aprobación del Administrador [ESP Recorrido 6] | RF-COM-006 a RF-COM-008 |
| PDF, Excel o correo [ESP Recorrido 6] | RF-COM-009 a RF-COM-012, RF-COM-024, RNF-COM-001 |
| Recepción total o parcial que alimenta los plazos [ESP Recorrido 6] | RF-COM-014 a RF-COM-017, RF-COM-023, RF-COM-035 |
| Recepción insistente: preguntar cada día hábil si llegó el pedido (decisión del fundador del 05-12-2026) | RF-COM-035 |
| Traslados con documento propio [ESP Recorrido 7] | RF-TRA-002 a RF-TRA-007 |
| Tránsito por saldo, atrasadas avisan, recepciones marcadas o inferidas [ESP Motor] | RF-COM-017, RF-COM-020, RF-COM-023, RF-TRA-006 |
| Política explícita y su porqué [ESP Motor] | RF-SUG-005 |
| Semáforo de confianza [ESP Motor] | RF-SUG-006 |
| Relleno del monto mínimo solo si conviene [ESP Motor] | RF-COM-004 |
| Línea base congelada, modo sombra de 4 a 8 semanas y 7 indicadores [ESP Motor] | RF-IND-001 a RF-IND-015, RNF-IND-001 |
| Red apagada en Gratis [ESP Motor] | RF-SUG-009.CA4, RF-TRA-008 |
| Abastin avisa cambios en Pago [ESP Recorrido 2] | RF-COM-020.CA7, §6.2 |
| Etapas 2 a 4 [ESP Etapas] | RF-COM-030, RF-COM-031, RF-SUG-030, RF-SUG-031, RF-COM-032 a RF-COM-034, RF-SUG-032. Tope de presupuesto con la priorización cuando no alcanza la caja (etapa 4): RF-SUG-016, RF-SUG-017 y RF-SUG-031, con su etapa sujeta a la pregunta F-13 de 03 (§8 punto 17). Propuestas sin decisión del fundador: RF-IND-030 a RF-IND-032 (§8 punto 16) |

## 10. Etapas posteriores

Requisitos cortos; se detallan al planificar su etapa.

#### RF-SUG-035 · «No reponer» un producto

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Administrador o el Comprador marca un producto para que Abasto deje de sugerirlo, en toda la empresa o en una sucursal, con un motivo y una fecha. No borra su historia y se deshace cuando quiera (decisión del fundador, bloque 4).
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Administrador o un Comprador marca «No reponer» con «¿Dónde?» (Toda la empresa o una sucursal), «¿Por qué?» (Descontinuado por el proveedor, Sale de la línea u Otro con texto) y «Desde» (hoy por defecto), Abasto debe guardar una `politica_asignada` `no_comprar` de alcance producto con `motivo_codigo` y `vigente_desde`, y auditarla (`no_reponer.marcado`).
  2. **CA2 (no deseado).** Si en ese alcance ya hay otra regla del producto, entonces la API debe responder 409 con "Este producto ya tiene una regla en esa sucursal. Revísala en Configuración > Reglas antes de marcarlo como No reponer."
  3. **CA3 (por evento).** Cuando la persona pulsa «Volver a reponer», Abasto debe borrar lógicamente la regla, auditarla (`no_reponer.deshecho`) y decir "Listo, Abasto lo vuelve a considerar en el próximo cálculo."
  4. **CA4 (ubicuo).** Las listas de sugerencias y de productos deben mostrar la etiqueta neutra «No reponer»; el Encargado la ve pero no la cambia.
- **Relacionados:** 03 RF-MOT-075.CA6 y CA7; `GET|POST /api/v1/productos/{id}/no-reponer`, `POST /api/v1/no-reponer/{politica_id}/deshacer`.

#### RF-COM-037 · Compra calzada para el pedido de un cliente

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Comprador o el Administrador compra algo para un pedido confirmado de un cliente. La compra va a la orden del proveedor como línea «Calzada», queda reservada para el cliente y su venta no ensucia el pronóstico (decisión del fundador, bloque 4).
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando se guarda una compra calzada (producto, sucursal, cantidad, referencia del cliente sin datos personales, fecha en que la necesita y nota), Abasto debe sumarla a la línea `calzada` del borrador `origen = 'abasto'` del proveedor principal × sucursal (o crear el borrador) y dejarla «En orden».
  2. **CA2 (no deseado).** Si el producto no tiene proveedor principal, entonces Abasto debe guardarla «Por agregar» y decir "Guardé el pedido, pero este producto no tiene proveedor principal. Elige uno en la ficha del producto y lo agrego a la orden." Al elegir el proveedor principal (en la ficha del producto o en la del proveedor), Abasto debe agregarla sola al borrador.
  3. **CA3 (ubicuo).** «Armar órdenes» y la revisión de Abasto no deben borrar ni cambiar las líneas calzadas; quitar la línea o anular la OC deja la calzada «Por agregar».
  4. **CA4 (ubicuo).** El PDF, el Excel y el correo para el proveedor deben sumar las líneas por producto y no deben llevar la referencia del cliente ni motivos internos.
  5. **CA5 (por evento).** Cuando se marca entregada o se anula una calzada cuya orden aún se edita, Abasto debe restar su cantidad de la línea (y borrarla si queda en 0).
- **Relacionados:** 03 RF-MOT-075.CA8 y CA9; tabla `compra_calzada`; ruta web `/pedidos`.

#### RF-COM-036 · Pedido de sucursal (Encargado ↔ Comprador)

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Encargado pide un producto que falta en su sucursal; el Comprador decide y la sucursal se entera. Así Abasto trabaja mano a mano con quien compra y con quien atiende el mesón (decisión del fundador, bloque 4).
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando el Encargado pide un producto para una de sus sucursales (del catálogo o «No está en el catálogo: descríbelo»), con cantidad y «¿Para qué lo necesitas?», Abasto debe guardarlo «Esperando al comprador», agregarlo como línea `pedido_sucursal` al borrador del proveedor principal × sucursal si ese borrador ya existe, emitir `solicitud.creada` a Administradores y Compradores y decir "Listo, le avisamos al comprador. Te contaremos qué decide."
  2. **CA2 (no deseado).** Si el Encargado pide para una sucursal que no es suya, entonces la API debe rechazarlo (la RLS también).
  3. **CA3 (por evento).** Cuando el Comprador acepta (puede ajustar la cantidad) o rechaza con respuesta obligatoria, Abasto debe emitir `solicitud.resuelta` a los Encargados de esa sucursal con la decisión.
  4. **CA4 (no deseado).** Si una OC tiene líneas de pedidos de sucursal sin revisar, entonces Abasto no debe mandarla a aprobar, aprobarla ni marcarla enviada, y debe decir "Esta orden tiene pedidos de sucursal sin revisar. Acéptalos o recházalos antes de seguir."
  5. **CA5 (no deseado).** Si no hay borrador para el pedido de un Encargado, entonces Abasto no debe crearlo con la identidad del Encargado (el número de OC es correlativo en la empresa y la RLS solo le deja ver las OC de su sucursal): el pedido espera y entra al borrador cuando el Comprador arma las órdenes, elige el proveedor principal del producto o lo acepta.
  6. **CA6 (por evento).** Cuando un pedido sale de su orden (se quita la línea, queda en 0 o se anula la orden), Abasto debe dejarlo «Esperando al comprador», ponerlo en el próximo borrador al armar las órdenes y, si ya estaba aceptado, avisar a la sucursal "Tu pedido de N de X salió de la orden y vuelve a esperar al comprador…".
  7. **CA7 (por evento).** Cuando el Comprador acepta sin otra cantidad un pedido que es la única fuente de su línea, lo aceptado es la cantidad de la línea (pudo ajustarla en la orden); al rechazarlo, la línea sale entera. Con otra cantidad, Abasto ajusta la línea.
- **Relacionados:** tabla `solicitud_sucursal`; 00 §10.3; ruta web `/pedidos`. La IA no decide nada aquí.

#### RF-COM-030 · OC y recepciones desde los conectores

- **Etapa:** 2 · **Plan:** Pago
- **Descripción:** con los conectores de 02, las OC y recepciones que la pyme registra en su sistema llegan solas a Abasto y alimentan el tránsito y el plazo.
- **Criterios de aceptación:**
  1. **CA1 (opcional).** Donde la empresa tenga la función `conectores` y su conector entregue OC o recepciones (por ejemplo, Defontana expone OC y recepciones y Bsale expone recepciones [EXP §10.5]), Abasto debe tratarlas como OC externas (RF-COM-022) y como recepciones con `origen` = `carga`.
- **Fuentes:** [ESP Etapas] (etapa 2: conector genérico, después Bsale y Defontana); [EXP §10.5].

#### RF-COM-031 · Aprobar una OC desde WhatsApp o Teams

- **Etapa:** 3 · **Plan:** Pago
- **Descripción:** el Administrador recibe la OC por aprobar en su canal y la aprueba o rechaza con una confirmación explícita.
- **Criterios de aceptación:**
  1. **CA1 (opcional).** Donde la empresa tenga la función `canales_mensajeria`, cuando una OC pasa a `por_aprobar`, Abastin debe mandar al Administrador el resumen de RF-COM-007.CA2 y aplicar "Aprobar" o "Rechazar" solo después de que el Administrador confirme en el canal, con la misma operación y permisos de RF-COM-007.
- **Fuentes:** [ESP Etapas] (etapa 3: "aprobar órdenes con confirmación").

#### RF-SUG-030 · "Qué pedir hoy" y avisos de quiebre por WhatsApp o Teams

- **Etapa:** 3 · **Plan:** Pago
- **Descripción:** la consulta "qué pido hoy" y los avisos de quiebre usan las mismas tarjetas y la misma lista de este capítulo.
- **Criterios de aceptación:**
  1. **CA1 (opcional).** Donde la empresa tenga la función `canales_mensajeria`, Abastin debe responder "qué pido hoy" con los números de RF-SUG-002 y la lista de RF-SUG-003, sin calcular números propios.
- **Fuentes:** [ESP Etapas] (etapa 3: "consultas como qué pedir hoy, avisos de quiebre").

La priorización cuando no alcanza la caja (RF-SUG-016 y RF-SUG-017) es una vista sobre la lista de sugerencias: no cambia ningún número del motor ni se guarda. Recortar el mismo porcentaje a todo es el peor camino [EXP §7.11]. Los números de cada par (días en riesgo, margen en riesgo, costo y Ratio) los calcula el motor con RF-MOT-203; estos requisitos definen solo la pantalla y las acciones. Su etapa es [PROPUESTA] y se decide con la pregunta F-13 de 03 (§8 punto 17, §11 pregunta 11).

#### RF-SUG-016 · Lista priorizada con total acumulado para un tope de compra

- **Etapa:** 4 [PROPUESTA: sujeta a la pregunta F-13 de 03] · **Plan:** Ambos
- **Descripción:** si la pyme tiene un tope de plata, Abasto ordena lo que hay que comprar por el daño que evita cada peso, pone primero los críticos y muestra el total acumulado, para que el usuario vea hasta dónde le alcanza y corte desde abajo.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Administrador o un Comprador activa "Tengo un tope de compra" e ingresa un monto B > 0 [CLP sin IVA], Abasto debe ordenar los pares visibles con Q > 0 que cumplen los filtros y no tienen las marcas de RF-SUG-008: primero los críticos y después los demás; dentro de cada grupo, por Ratio descendente; los empates, por Cob_L ascendente y luego por código ascendente.
  2. **CA2 (ubicuo).** Abasto debe mostrar por par los días en riesgo [días hábiles], el margen en riesgo MR [CLP], el costo C [CLP] y el Ratio = MR / C tal como los entrega el motor con las fórmulas de RF-MOT-203 para la Q del par, sin recalcularlos.
  3. **CA3 (no deseado).** Si un par no tiene precio, entonces Abasto debe mostrar la fila con la marca "Sin precio: uso el margen típico de tu empresa ({m_emp}%)", con el margen típico que usó el motor en RF-MOT-203.
  4. **CA4 (ubicuo).** Abasto debe mostrar por fila el total acumulado Σ C desde la primera fila hasta ella, marcar "Entra" las filas con acumulado ≤ B y "No alcanza" todas las siguientes desde la primera que lo supera, y dibujar una línea de corte entre ambas.
  5. **CA5 (ubicuo).** Abasto debe, con B = $100.000 y tres pares no críticos con C = $60.000 y Ratio 0,5; C = $30.000 y Ratio 0,9; C = $20.000 y Ratio 0,2, ordenarlos 0,9 → 0,5 → 0,2 con acumulados $30.000, $90.000 y $110.000, y marcar "Entra" los dos primeros.
  6. **CA6 (ubicuo).** Abasto debe mostrar el resumen "Con ${B} compras {n} de {m} productos. Lo que queda fuera tiene ${Σ MR fuera} de margen en riesgo." y, en cada fila, "Si no lo compras: {días en riesgo} días hábiles sin stock, ${MR}".
  7. **CA7 (ubicuo).** Abasto no debe guardar B ni cambiar ningún `sugerido`, ajuste ni OC por el solo hecho de priorizar.
  8. **CA8 (no deseado).** Si el motor no entregó los números de RF-MOT-203 para la corrida vigente, entonces Abasto debe mostrar "No pude ordenar tus compras ahora. Intenta de nuevo después del próximo cálculo." sin mostrar un orden parcial, y el error debe quedar en el monitoreo.
- **Fuentes:** RF-MOT-203 (números y fórmulas de la priorización; etapa 4 según la pregunta F-13 de 03); [ESP Etapas] (etapa 4: "tope de presupuesto"); [EXP §7.11] (primero los críticos; luego por margen en riesgo sobre costo; total acumulado mientras Σ C ≤ B); [EXP §12 brecha 26] (la investigación la pone en la etapa 1, con total acumulado para que la pyme corte desde abajo); [EXP §11 pregunta 43]; [PMC §7 punto 7] (el prototipo no tenía tope ni priorización).
- **Relacionados:** RF-SUG-017, RF-SUG-031; RF-MOT-203; §8 punto 17.

#### RF-SUG-017 · Avisos y acciones de la lista priorizada

- **Etapa:** 4 [PROPUESTA: sujeta a la pregunta F-13 de 03] · **Plan:** Ambos
- **Descripción:** al cortar por plata, Abasto avisa qué proveedor queda bajo su mínimo, permite comprar solo lo justo de lo que no alcanza y crea los borradores con lo que entra.
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras la suma de las filas "Entra" de un proveedor y destino sea mayor que 0 y menor que su `monto_minimo_clp`, Abasto debe mostrar "A {proveedor} le compras ${X} y su mínimo es ${M}: suma productos de {proveedor}, déjalo para su próximo día de pedido o paga el flete de ${costo_flete_clp}.", sin sacar ni agregar filas por su cuenta.
  2. **CA2 (por evento).** Cuando el usuario pulsa "Comprar solo lo justo" en una fila "No alcanza", Abasto debe cambiar su cantidad, solo en esta vista, a la cantidad parcial que entrega el motor con RF-MOT-203 (solo L + R, sin stock de seguridad, llevada a MOQ y múltiplo), con su costo y su Ratio, y recalcular el orden y los acumulados.
  3. **CA3 (por evento).** Cuando el usuario pulsa "Crear borradores con lo que entra", Abasto debe crear las OC de RF-COM-001 solo con las filas marcadas "Entra", con la cantidad mostrada en la vista, y usar el motivo `CAJA` en las líneas cuya cantidad quedó distinta de Q.
  4. **CA4 (no deseado).** Si ninguna fila entra en B, entonces Abasto debe mostrar "Con ${B} no alcanzas a comprar ni el primer producto de la lista ({producto}, ${C})."
  5. **CA5 (por estado).** Mientras la empresa esté en modo sombra (RF-IND-011), Abasto debe deshabilitar "Tengo un tope de compra" con el texto "Disponible al terminar el modo sombra."
  6. **CA6 (no deseado).** Si la creación de los borradores falla, entonces Abasto debe aplicar RF-COM-001.CA7 y dejar la vista priorizada como estaba.
- **Fuentes:** RF-MOT-203 (cantidad parcial); [EXP §7.11] ("se respetan MOQ y mínimos"; "las líneas de prioridad baja se pueden comprar parciales, solo L + R, sin SS"); [EXP §12 brecha 26]; [EXP §7.5] (nunca borrar en silencio).
- **Relacionados:** RF-SUG-016, RF-COM-001, RF-COM-004; RF-MOT-203.

#### RF-SUG-031 · Tope de presupuesto automático

- **Etapa:** 4 · **Plan:** Ambos [PROPUESTA: §11 pregunta 13]
- **Descripción:** un tope de compra por período que baja todas las cantidades por un mismo factor, explicable como "este mes pedimos un X% menos de cada producto". El factor lo calcula el motor (RF-MOT-203); este requisito define cómo se muestra.
- **Criterios de aceptación:**
  1. **CA1 (opcional).** Donde la empresa defina un tope W [CLP] por período, Abasto debe mostrar en la pantalla de sugerencias el factor común f que aplicó el motor con RF-MOT-203 y el texto "Como tu tope es ${W}, este mes pedimos un {(1 − f) × 100}% menos de cada producto."
- **Fuentes:** [ESP Etapas] (etapa 4: "tope de presupuesto"); RF-MOT-203 (factor común W / Σ v × Q); [EXP §7.12]; [EXP §12 brecha 36].

#### RF-COM-032 · Descuentos por volumen y compra anticipada

- **Etapa:** 4 · **Plan:** Ambos [PROPUESTA: §11 pregunta 13]
- **Descripción:** al armar la OC, Abasto dice si conviene llevar más por un descuento o por un alza anunciada.
- **Criterios de aceptación:**
  1. **CA1 (opcional).** Donde el proveedor tenga tramos de descuento o un alza anunciada cargados, Abasto debe mostrar en la OC la evaluación de 03 con la regla d × v × D + A × (D/Q1 − D/Q2) > h × v × (Q2 − Q1)/2 y la cobertura extra k/(p × h).
- **Fuentes:** [ESP Etapas] (etapa 4: "descuentos y compra anticipada"); [EXP §7.9]; [EXP §7.10].

#### RF-COM-033 · Pedido conjunto por proveedor (Paso 16)

- **Etapa:** 4 · **Plan:** Ambos [PROPUESTA: §11 pregunta 13]
- **Descripción:** los productos baratos y parejos de un proveedor de días fijos se piden cada 2 o 4 visitas, y la OC lo refleja.
- **Criterios de aceptación:**
  1. **CA1 (opcional).** Donde 03 asigne a un par un ciclo de m visitas (Paso 16), Abasto debe incluirlo en las OC de ese proveedor solo en las visitas que le corresponden y mostrar "Se pide cada {m} visitas".
- **Fuentes:** [ESP Etapas] (etapa 4: "lote económico y pedido conjunto"); [EXP §2.10 Paso 16]; [EXP §7.17].

#### RF-COM-034 · Desempeño de proveedores

- **Etapa:** 4 · **Plan:** Ambos [PROPUESTA: §11 pregunta 13]
- **Descripción:** ranking mensual de proveedores con datos que se guardan desde la etapa 1 (fecha confirmada, recepciones, cancelaciones).
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar por proveedor OTIF por línea contra la fecha confirmada, fill rate del proveedor (sin lo que canceló la pyme), atraso medio [días hábiles] y CV_L, con las fórmulas de [EXP §7.14].
- **Fuentes:** [ESP Etapas] (etapa 4: "desempeño de proveedores"); [EXP §7.14]; [EXP §12 brecha 39].

#### RF-SUG-032 · Exportar mínimos y máximos al sistema de la pyme

- **Etapa:** 4 · **Plan:** Ambos [PROPUESTA: §11 pregunta 13]
- **Descripción:** un archivo con mínimo = s y máximo = S por par, en el formato de cada sistema, para que la pyme los cargue en su ERP.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Administrador pide "Exportar mínimos y máximos", Abasto debe generar un archivo con código, sucursal, mínimo = s y máximo = S de la corrida vigente en el formato del sistema de ventas de la empresa.
- **Fuentes:** [ESP Etapas] (etapa 4: "exportar mínimos y máximos al sistema de la pyme"); [EXP §10.5]; [EXP §12 brecha 41].

#### RF-IND-030 · Valor agregado de los ajustes con contrafactual [PROPUESTA]

- **Etapa:** 4 · **Plan:** Ambos
- **Descripción:** medir si cada ajuste humano mejoró o empeoró el resultado frente a lo que habría pasado con la sugerencia, simulado con la misma demanda.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe calcular FVA = Pérdida(sugerencia) − Pérdida(decisión final), con Pérdida = días en quiebre ponderados + exceso valorizado × h en la ventana posterior, simulando la sugerencia con la demanda corregida y el mismo plazo.
- **Fuentes:** [EXP §8.9].

#### RF-IND-031 · Grupo de comparación para el ahorro [PROPUESTA]

- **Etapa:** 4 · **Plan:** Ambos
- **Descripción:** implementar por etapas (por proveedor, familia o sucursal) y comparar con lo que aún no se gestiona con Abasto.
- **Criterios de aceptación:**
  1. **CA1 (opcional).** Donde la empresa marque un grupo de control, Abasto debe mostrar Efecto = (Y_trat,después − Y_trat,antes) − (Y_ctrl,después − Y_ctrl,antes) con sus supuestos.
- **Fuentes:** [EXP §8.12 punto 5]; [EXP §11 pregunta 50].

#### RF-IND-032 · GMROI y segunda pantalla de indicadores [PROPUESTA]

- **Etapa:** 4 · **Plan:** Ambos
- **Descripción:** GMROI por categoría o proveedor cuando haya precios, sesgo y wMAPE del pronóstico, y fill rate por línea cuando se registren pedidos de clientes.
- **Criterios de aceptación:**
  1. **CA1 (opcional).** Donde la empresa tenga precio y costo en sus productos, Abasto debe mostrar GMROI = margen bruto anualizado / I_prom a costo por categoría y por proveedor.
- **Fuentes:** [EXP §8.6]; [EXP §8.15] (indicador 8 opcional y segunda pantalla).

## 11. Preguntas abiertas para el fundador

Cada requisito ya está escrito con el valor recomendado; si el fundador decide otra cosa, se cambia el requisito citado.

| # | Pregunta | Recomendación (ya aplicada) | Requisitos |
|---|---|---|---|
| 1 | Durante el modo sombra, ¿se bloquea crear OC desde las sugerencias? | Sí. Se ven las sugerencias para aprender, pero las compras se hacen como siempre (a mano o cargadas), para no contaminar la línea base | RF-IND-011.CA3, RF-COM-001.CA8, RF-SUG-017.CA5 ([E4]) |
| 2 | ¿El modo sombra es obligatorio para empezar a usar las sugerencias? | No. Es opcional y recomendado; sin línea base Abasto no muestra ahorro (RF-IND-014.CA8) | RF-IND-011, RF-IND-014 |
| 3 | ¿Qué rango de pérdida de venta (f_p) se usa mientras la pyme no responde qué hace su cliente cuando falta un producto? | 0,2 a 0,6: un rango amplio que contiene la pérdida firme de alrededor de 40% del estudio mundial, citado solo como referencia de consumo masivo [EXP §8.3] | RF-IND-003 |
| 4 | ¿Se pide motivo en todo cambio de cantidad en la OC, o solo cuando sale de ±20% de lo sugerido? | En todo cambio: es un clic y permite medir todos los ajustes | RF-COM-005 |
| 5 | ¿El ajuste "N unidades" permite restar? | Sí ("N unidades menos"), para medir también los ajustes hacia abajo | RF-SUG-010.CA1 |
| 6 | ¿Qué es "A/B" en la disponibilidad? | Clases de frecuencia F-A y F-B en la sucursal, más los críticos; se puede abrir por clase de valor | RF-IND-002.CA1 |
| 7 | ¿Se pueden editar en Abasto las OC hechas fuera y cargadas por archivo? | No: se actualizan desde el sistema de la pyme con una carga nueva, para que dos fuentes no se pisen | RF-COM-022 |
| 8 | ¿Se puede pedir aprobación de una línea bajo el MOQ o fuera del múltiplo? | Solo marcando "El proveedor aceptó esta cantidad" con un texto, que ve el Administrador | RF-COM-003.CA4 |
| 9 | Valores propuestos para las claves nuevas (vigencia del ajuste 7 días, término de reglas 90 días, ventana de venta perdida 12 semanas, mínimo de 30 episodios, 80% de días con foto, semáforo de salud con 3 días sin carga y 1% y 5% de stock negativo) | Los indicados, configurables por empresa | §8 punto 1 |
| 10 | ¿Entra en la etapa 1 un grupo de comparación para medir el ahorro? | No: queda para la etapa 4 con el valor agregado de los ajustes y el GMROI | RF-IND-030 a RF-IND-032 |
| 11 | La priorización cuando no alcanza la caja (lista ordenada con total acumulado), ¿va en la etapa 1 o con el tope de presupuesto en la 4? Es la misma pregunta F-13 de 03 y se responde una sola vez para los dos capítulos | Etapa 4, junto con el tope de presupuesto que el fundador puso en esa etapa. Si se elige la etapa 1, cambian a la vez RF-SUG-016, RF-SUG-017 y RF-MOT-203 | RF-SUG-016, RF-SUG-017; 03 F-13 y RF-MOT-203 |
| 12 | Valores para proteger el correo de la OC (3 copias como máximo, 500 caracteres de notas, 10 correos al día para una empresa con menos de 14 días o sin ventas cargadas, pausa con más de 5% de rebotes y quejas en 7 días) | Los indicados, configurables por plataforma | RF-COM-024, §8 punto 18 |
| 13 | Las mejoras del motor de la etapa 4 (tope de presupuesto, descuentos, pedido conjunto, desempeño de proveedores, exportar mínimos y máximos), ¿son para los dos planes o solo para Pago? | Para los dos planes, como ya las calcula 03 (§10, plan Ambos) y como dice la tabla de etapas del spec maestro. Si las quieres solo para Pago, cambian a la vez 03 §10, 02 RF-DAT-212, 00 §7.1 y 05 RF-ABA-133 | RF-SUG-031, RF-COM-032 a RF-COM-034, RF-SUG-032; 03 RF-MOT-203 a 208; 05 RF-ABA-133 |
| 14 | ¿Quieres ver en tu panel, por empresa, el color de salud de sus datos y si está midiendo su línea base? ¿También cuántas OC envió en el mes y cuánto sigue las sugerencias? | Sí a la salud y a la línea base, que son estados; no a las OC enviadas ni a la adherencia, que son actividad comercial y se ven solo con acceso de soporte | RF-IND-016; 06 RF-SEG-006.CA3; 07 RF-BD-019; 01 RF-ADM-003.CA3 |
