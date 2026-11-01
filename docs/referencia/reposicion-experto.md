# Reposición de inventario: base de conocimiento para Abasto

> Documento de referencia interno. Versión 1, 31-10-2026.
> Junta ocho líneas de investigación (políticas, pronóstico, stock de seguridad, segmentación y red, compras, indicadores, mercado, calidad de datos), el análisis de brechas contra el diseño actual (`motor-calculo.md`) y una verificación adversarial. Todas las correcciones de la verificación ya están aplicadas (lista en la sección 13.3). Lo que no se pudo confirmar en su fuente va marcado **(sin verificar)**. Los números entre corchetes remiten a las fuentes de la sección 14.
>
> Nota de método: el cupo de búsquedas web se agotó durante la investigación, y la verificación solo pudo abrir parte de las fuentes. Por eso las cifras de mercado, los precios y los casos de éxito de proveedores quedan casi todos sin verificar y **no deben usarse como promesa al cliente**.

## Convenciones (valen para todo el documento y para todo el motor)

**Cómo está escrito.** Cada tema parte en lenguaje simple y después da la versión precisa: fórmula, símbolos y unidades.

**Base de tiempo única.**
- Todos los plazos y ciclos se expresan en **días hábiles** según el calendario de la empresa y de cada sucursal (días de atención más feriados de Chile, editable).
- H_m = días hábiles del mes m [días]. H_año = Σ H_m [días/año].
- Por defecto se usa H = 22 por mes y H_año = 22 × 12 = 264, **siempre documentado como aproximación**. De lunes a viernes, Chile tiene unos 245 a 250 días hábiles al año (≈ 20,5 al mes). Una ferretería que abre de lunes a sábado tiene unos 25 al mes.
- Nunca se mezcla 365 o 30,4 con una demanda medida por día hábil.

**Signo del error de pronóstico.** e = F − D (pronóstico menos demanda) en todo el motor. Un error positivo es sobrepronóstico.

**Nivel de servicio.** El motor trabaja con el **CSL** (probabilidad de no quebrar en un ciclo de reposición). El **fill rate** (fracción de las unidades pedidas que se atiende desde stock) se muestra como resultado. Son cosas distintas; ver 4.3.

**Umbrales por defecto.** Son configurables por empresa, pero cada umbral tiene un solo valor, que es el mismo en todos los módulos. La verificación encontró valores distintos para lo mismo entre hallazgos, y estos son los elegidos:

| Umbral | Valor por defecto |
|---|---|
| OC atrasada (gracia sobre la fecha esperada) | máx(3; 0,2 × LT) días hábiles |
| Mes censurado (no confiable) | ≥ 70% de los días hábiles con quiebre |
| Mínimo de días con stock para estimar la tasa | 20 días hábiles |
| LT propio (proveedor × sucursal) | ≥ 3 recepciones válidas |
| σ_L propia (variabilidad del plazo) | ≥ 10 recepciones válidas |
| Producto "esporádico / datos insuficientes" | < 4 meses con venta en los últimos 12 con disponibilidad |
| Corte normal / Poisson | λ = DD × (R + L) < 10 unidades → Poisson |
| Alerta de MOQ o piso excesivo | cobertura > 90 días hábiles |
| Sin movimiento | ≥ 180 días sin venta habiendo tenido stock |
| Histéresis de clases | un cambio se aplica solo si se repite en 2 cálculos mensuales seguidos |
| Producto nuevo | < 3 meses con disponibilidad desde la primera recepción |

**Glosario de símbolos** (las unidades van entre corchetes):

| Símbolo | Significado |
|---|---|
| D | demanda anual [unidades/año] |
| D_m | demanda corregida del mes m [unidades/mes] |
| DD | demanda diaria media [unidades/día hábil] |
| σ_m | desviación estándar de la demanda mensual [unidades/mes] |
| σ_d | desviación estándar de la demanda diaria [unidades/día hábil] |
| L | lead time o plazo de entrega: desde que se envía la OC hasta que el producto queda disponible [días hábiles] |
| σ_L | desviación estándar del plazo [días hábiles] |
| R | período de revisión: días hábiles entre dos oportunidades reales de pedir a ese proveedor o ruta |
| H | días hábiles del mes (22 por defecto) |
| IP | posición de inventario [unidades] (ver 2.1) |
| s | punto de pedido o gatillo [unidades] |
| S | nivel "hasta" (order-up-to) o máximo [unidades] |
| Q | cantidad por pedido o lote [unidades] |
| k o Z | factor de seguridad [adimensional] |
| SS | stock de seguridad [unidades] |
| CSL | nivel de servicio por ciclo [fracción] |
| β o IFR | fill rate objetivo [fracción] |
| λ o μ | demanda esperada en el período de riesgo R + L [unidades] |
| v | costo unitario sin IVA [CLP/unidad] |
| h | tasa anual de costo de mantener [fracción/año, p. ej. 0,25] |
| A | costo fijo por orden [CLP/orden] |
| MOQ | mínimo de compra por producto [unidades base] |
| m | múltiplo o unidades por caja [unidades base] |
| f | factor de conversión: unidades base por unidad de compra |
| Φ, φ | acumulada y densidad de la normal estándar |
| G(k) | función de pérdida normal estándar = φ(k) − k·(1 − Φ(k)) |

---

## 1. Resumen: lo que más importa para Abasto

1. **Decidir con la posición de inventario, no con el stock físico.** IP = máx(0, físico) − comprometido + tránsito − backorders que no estén ya en el comprometido. Como tránsito cuentan solo las OC enviadas, y solo por su saldo pendiente. Un borrador no cuenta como tránsito, pero deja el producto marcado como "ya en borrador" [5][85][100][118]. Si la pyme sube el stock físico y factura antes de despachar, el motor compra de menos justo en sus productos más vendidos.
2. **Una sola base de tiempo.** Si el plazo se obtiene restando fechas (días corridos) y se combina con una demanda por día hábil, la parte del plazo se infla en ≈ 30,4/22 = 1,38. Ejemplo: con un plazo real de 10 días hábiles (14 corridos), R = 5, σ_m = 20 u/mes y Z = 1,645, el SS pasa de 27 a 31 u (+12%) y la cobertura DD × (R + L) de 45 a 57 u (+27%) [61][86][43]. Se necesita un calendario por empresa y sucursal.
3. **El intervalo de protección es R + L, y R depende de cada proveedor.** Un CO = 5 fijo sobra o se queda corto según el proveedor. Que la carga sea diaria dice cada cuánto se revisa, no cada cuánto se puede pedir [1][5][86]. El punto de pedido actual (DD × LT + SS, con un SS calculado para LT + CO) no corresponde a ninguna política.
4. **La venta no es la demanda cuando hubo quiebre.** La foto diaria de stock permite detectar los días censurados, reconstruir la demanda con un factor c según lo que hace el cliente, y evitar que los meses completos sin stock degraden la clase de frecuencia [38][39][36]. Es el error que más plata cuesta y uno de los más baratos de corregir.
5. **El lead time no se recorta por arriba.** La media recortada bajo el P70/P80 descarta justo los atrasos que el SS tiene que cubrir. Lo correcto es usar la mediana ponderada, excluir solo los errores de dato, seguir una jerarquía con ≥ 3 recepciones y guardar σ_L desde ya [62][86].
6. **La cola larga necesita una política, no un "no comprar" por omisión.** En el plan gratis (1 sucursal, sin bodega central), la regla "solo A/B compran" deja sin decisión la mayor parte del catálogo de una ferretería o de una casa de repuestos. Cada producto debe quedar con una política explícita: contra pedido, stock base con Poisson, mínimo fijo o mín-máx [2][7].
7. **Si la venta esperada en R + L es menor que 10 unidades, se calcula con Poisson y en enteros; si no, con la normal** [2][36]. La normal seguida de un techo duplica el stock de los productos lentos: con λ = 0,3, normal más techo da 2 unidades y Poisson al 95% da 1.
8. **"95%" tiene que significar algo concreto.** Los Z por clase son CSL por ciclo: A 95%, B 90%, C 80% y D 50% (no 0%). Hay que traducirlos a quiebres al año y a fill rate, y diferenciar el servicio: más a lo barato y frecuente, menos a lo caro y lento [5][29][64]. Pasar de 95% a 99% sube el SS un 41%.
9. **Unidades de medida y redondeo explícitos.** Se necesita el factor caja/unidad por producto × proveedor, el MOQ y el múltiplo en unidades base, y una regla de redondeo por clase. Un error de unidad multiplica la sugerencia por 12, 24 o 50 [12][89][143].
10. **El monto mínimo se completa con lo que igual se iba a pedir.** Relleno tipo can-order, por cobertura de menor a mayor, solo con A/B, y aceptado solo si cuesta menos que el flete que se ahorra [24][26][28].
11. **En la red, la central compra por escalón y reparte igualando cobertura.** La demanda del CD es la venta final de sus sucursales más su venta propia, nunca sus despachos. La sucursal abastecida protege solo el traslado más el ciclo de despacho. Un traspaso exige exceso real y que el flete se justifique [3][79][80][84].
12. **La calidad del dato manda.** Las cargas parciales o repetidas quedan en cuarentena; cada producto tiene un semáforo de confianza; los documentos se mapean (traslados, consignación, notas de crédito solo de monto); el stock negativo se controla [142][149][140]. En retail, el 65% de los registros de stock estaban errados [115].
13. **Abastin recomienda con reglas deterministas y el número lo calcula el motor.** Así lo hacen Netstock y Sage Copilot (tarjetas sobre cálculos, no chat libre) y así lo propone OptiGuide (el LLM cambia parámetros, el motor recalcula y el LLM explica) [127][128][129][131].
14. **El ahorro se demuestra con una línea base congelada y con ratios normalizados, mostrando siempre inventario y servicio juntos.** Las cifras de los proveedores (−10% a −50% de inventario) son casos autoinformados, sin línea base publicada, y no sirven como promesa [108][109][110] (sin verificar).
15. **El mercado deja sin atender a la pyme de 1 a 15 sucursales.** Las herramientas que calculan bien cuestan cientos o miles de dólares al mes, están en inglés y no integran ERP chilenos; las baratas no calculan parámetros [126][133] (precios sin verificar). Partir con Excel es lo correcto, y los primeros conectores deberían ser Bsale y Defontana, que tienen API pública documentada [118][120].

---

## 2. Modelos de reposición y cuándo usar cada uno, con las reglas de recomendación de Abastin

### 2.1 Posición de inventario: definición única

**En simple.** Toda política decide con lo que tienes, más lo que ya viene en camino, menos lo que ya prometiste. Si se decide con el stock físico, se vuelve a pedir lo que ya viene, o se cree tener lo que ya está vendido [5][100].

**Versión precisa.**
```
IP = máx(0, F) − C + T − B
```
- F: stock físico de la sucursal [u]. Primero se suman las ubicaciones internas de la sucursal y después se trunca en 0. Nunca se compensa con el negativo de otra sucursal [146].
- C: comprometido, es decir, lo vendido por retirar más las reservas de notas de venta [u].
- T: tránsito. Es la suma de los saldos de las líneas de OC en estado Enviada, Confirmada o Recepción parcial (saldo = pedido − recibido − cancelado), más los traslados en camino [u] [85].
- B: backorders (pedidos de clientes aceptados sin stock) que no estén ya incluidos en C [u].

Reglas:
- Si el ERP ya entrega el disponible (en Bsale, `quantityAvailable` = `quantity` − `quantityReserved`), no se resta de nuevo [118].
- Una venta que ya se facturó y entró en la historia de demanda no se vuelve a sumar como demanda futura [142].
- La consignación recibida de un proveedor no entra en la IP de compra [147].
- Las definiciones varían entre textos y sistemas: algunos restan backorders, otros el comprometido y otros ambos [100][142]. Infor SX.e usa una variante: stock − reservado − comprometido − backorder + en pedido + recibido no ingresado [28]. Abasto debe fijar una sola definición y documentarla. La definición del texto de Silver, Pyke y Thomas se citó de memoria (sin verificar) [160].

### 2.2 Catálogo de políticas

| Política | En simple | Regla precisa | Cuándo sirve | Equivalente en ERP |
|---|---|---|---|---|
| (s,Q) "dos cajas" | Cuando bajas del gatillo, pides siempre la misma cantidad | Si IP ≤ s, pedir Q | Lote fijo del proveedor; productos tipo tornillería. Ojo: con una venta grande puede no alcanzar para volver a un nivel seguro | BC "Fixed Reorder Qty." [7] |
| (s,S) = mín-máx | Cuando bajas del mínimo, completas hasta el máximo | Si IP ≤ s, pedir S − IP | Ventas variables; es más robusta que (s,Q) | BC "Maximum Qty."; Odoo regla mín/máx [7][9] |
| (R,S) | Cada R días completas hasta S | Cada R, pedir S − IP | Proveedor con días fijos; permite juntar productos. Necesita más SS porque cubre R + L | Lot-for-Lot agrupa por período en BC [7] |
| (R,s,S) | Revisas cada R, pero pides solo si bajaste de s | Cada R, si IP ≤ s, pedir S − IP | El lote o el MOQ cubre más que R. Es la forma general más eficiente, pero la más difícil de calibrar [6] | — |
| Stock base (S−1,S) | Repones uno por uno lo vendido | S = μ_L + k·σ_L, o en enteros con Poisson | Productos lentos y caros | Odoo regla 0/0/1 [9] |
| Contra pedido (MTO) | No tienes stock; compras con el pedido firme del cliente | — | Esporádico, caro, el cliente espera | BC "Order"; ruta MTO de Odoo, que reserva el producto para ese cliente [7][9] |
| Mínimo fijo | El usuario fija s y S | S_final = máx(S_calc, M) | Exhibición, productos nuevos, acuerdos comerciales. Es un piso transitorio, no una política permanente | Mín/máx manual [9] |

Mín-máx y (s,S) son la misma política, algo que confunde a las pymes [6]. Un detalle de Odoo: redondea al múltiplo hacia abajo para no pasar del máximo. En su ejemplo (máximo 20, pronóstico 7, múltiplo 3) pide 12 y no 15 [9]. Sobre la regla de redondeo de Abasto, ver 7.7.

### 2.3 Catálogo simplificado para la etapa 1: cuatro modos

El catálogo propuesto tiene 5 políticas, pero (s,S) y mín-máx son la misma, y (s,Q) es un mín-máx con lote fijo. Para la etapa 1 bastan cuatro modos [1][2][7][9]:

1. **Periódica (R,S)**, con su variante **(R,s,S)** cuando el lote cubre más que R. El stock base con Poisson es una (R,S) en enteros.
2. **Mín-máx con revisión diaria**: s = DD·(L + 1) + k·σ_m·√((L + 1)/H) y S = s + Q_lote. Cubre (s,S) y (s,Q).
3. **Contra pedido.**
4. **Mínimo fijo** como piso transitorio.

"No comprar" existe solo como decisión explícita (descontinuado, en liquidación, sin movimiento) y siempre lleva su código de motivo. Cada modo calcula su propio s y su propio S con su propio intervalo de protección.

### 2.4 El intervalo de protección es R + L

**En simple.** Con revisión periódica, lo que pides hoy tiene que durarte hasta que llegue el pedido **siguiente**. El MIT lo resume así: todo lo que vale para (s,Q) vale para (R,S) si se reemplaza Q por D·R y L por R + L [1][5].

**Versión precisa.**
```
σ_{R+L} = σ_m · √((R + L) / H)                     [u]
SS      = k · σ_{R+L}                              [u]
S       = DD · (R + L) + SS                        [u]   política (R,S)
s       = DD · (L + 1) + k · σ_m · √((L + 1) / H)  [u]   gatillo con revisión diaria
Stock de ciclo medio ≈ DD · R / 2                  [u]
```
σ_m en u/mes, DD en u/día hábil, R y L en días hábiles, H en días hábiles por mes. Supuestos: demandas diarias independientes y aproximadamente normales (λ ≥ 10) y plazo constante. Si el plazo varía, ver 4.9.

- Al subir R, el stock de ciclo crece de forma lineal y el SS con la raíz. Con L = 10, pasar de R = 5 a R = 10 sube el SS un 15% y duplica el stock de ciclo [5][67].
- R sale del calendario de cada proveedor, no de una constante. Lokad da el ejemplo de un plazo de 4 días con pedidos cada 3 días: el horizonte es 7, no 4. Si el proveedor toma pedidos lunes y jueves, R alterna entre 3 y 4 días, y la hora de corte puede sumar un día al plazo [86]. Oracle Retail procesa cada producto-local solo en sus "días de revisión" [87].
- Con la carga diaria de Excel, la llamada "revisión continua" es en realidad una revisión periódica con R = 1 día, más el día de manejo.
- La frecuencia que importa para el SS es **la de pedido, no la de carga**, salvo que la pyme acepte pedidos de urgencia fuera del día.

### 2.5 Cuánto pedir: EOQ, costo de ordenar y costo de mantener

**En simple.** Pedir seguido cuesta órdenes; pedir mucho cuesta bodega y plata parada. El EOQ busca el equilibrio. La curva es muy plana, así que A y h no necesitan ser exactos: basta con el orden de magnitud [14][15].

**Versión precisa.**
```
EOQ = Q* = √(2 · A · D / (h · v))           [u]
TC(Q) = A · D / Q + h · v · Q / 2           [CLP/año]
TC(Q) / TC(Q*) = ½ · (Q/Q* + Q*/Q)
T* = Q* / DD                                [días hábiles entre pedidos]
N = D / Q*                                  [pedidos/año]
```
- Pedir el doble o la mitad del EOQ sube el costo un 25%. Pedir un 50% más lo sube cerca de 8%. Un error del 100% en D lo sube cerca de 6% [14][15].
- Si los ciclos se restringen a potencias de dos de un período base, el costo extra queda acotado en un 6% [16].
- En la práctica conviene traducir el EOQ a días de cobertura y redondearlo a un menú de ciclos (1, 2 o 4 semanas, o múltiplos del ciclo del proveedor).
- Supuestos: demanda constante y conocida, costo fijo por orden, sin descuentos y sin límites de bodega o capital. Es un punto de partida.

**Costo de ordenar (A).** Incluye el tiempo de armar, enviar y seguir la OC; recibir y contar; ingresar la factura y pagar; y el flete fijo por despacho. No incluye el precio de los productos [17].
```
A = horas por OC × costo hora + flete fijo + recepción y administración   [CLP/orden]
```

**Costo de mantener (h).** Ver 4.15.

**Curva de intercambio (cuando la pyme no sabe A ni h).** Para un grupo de productos con el mismo A/h, el stock de ciclo total por el número de órdenes al año es constante [14][17]:
```
TCS = Σ v_i·Q_i/2 = √(A/(2h)) · Σ √(D_i·v_i)     [CLP]
N   = Σ D_i/Q_i  = √(h/(2A)) · Σ √(D_i·v_i)      [órdenes/año]
TCS · N = (Σ √(D_i·v_i))² / 2                     (constante)
```
La gerencia elige un punto, por ejemplo "puedo manejar 300 OC al año", y eso fija A/h de forma implícita. Si la situación actual queda por encima de la curva, hay ahorro posible sin cambiar nada más, lo que además es un argumento de venta medible.

En la etapa 1, sin A, el lote se fija así: Q_lote = máx(MOQ, DD × 5), redondeado a caja. El EOQ en días y el pedido conjunto quedan para la etapa 2 (ver 7.17).

### 2.6 La regla clásica por clase, y por qué no se puede copiar tal cual

- **Silver-Pyke** (como lo presenta el MIT). Los A van con (s,S) en revisión continua o (R,s,S) en periódica, con parámetros precisos y revisión frecuente. Los B, con (s,Q) o (R,S), gestionados por excepción. Los C, con reglas simples tipo (R,S) fijadas en bloque, buscando reducir los ciclos de pedido y eliminar el stock muerto [2].
- **Business Central** usa otro criterio. Su A es un producto de **alto valor unitario y venta baja e irregular** (su ejemplo son sofás de cuero), y lo manda a "Order" (contra pedido). Su B va a "Lot-for-Lot". Su C (bajo valor, rotación alta y regular) va a "Fixed Reorder Qty." con punto de pedido, o a "Maximum Qty." si el costo de mantener es alto o la bodega es limitada [7].

Son criterios distintos y no se pueden combinar sin cuidado. El "ABC" de Abasto no es ninguno de los dos: es por **frecuencia** (meses con venta), o sea, mide regularidad y no valor. Para decidir cuánta sofisticación merece un producto hacen falta ambas dimensiones (sección 5). Un repuesto caro que se vende 3 meses al año es C por frecuencia, pero puede ser A por valor [2][7].

### 2.7 ¿Mantener stock o comprar contra pedido?

**En simple.** Conviene tener stock si lo que cuesta tenerlo al año es menos de lo que pierdes por no tenerlo. Si el cliente acepta esperar el plazo del proveedor y el producto se vende pocas veces al año, va contra pedido. Silver-Pyke plantea la decisión como un equilibrio entre el costo de mantener el ítem, la diferencia de costo entre comprar para stock y comprar por pedido, y el costo de hacer esperar al cliente [2][7][9].

**Versión precisa** (heurística derivada de esos factores, no es la fórmula textual del libro):
```
Mantener stock si  h · v · Ī  <  n · (p_perd · m_u + c_esp)      [CLP/año]
```
- Ī: stock promedio si se mantiene [u]; en productos muy lentos, Ī ≈ S.
- n: pedidos de clientes al año.
- p_perd: probabilidad de que el cliente no espere [0–1].
- m_u: margen perdido por pedido [CLP].
- c_esp: costo extra de comprar por pedido especial, como flete y administración [CLP/pedido].

### 2.8 Mínimo fijo: un piso con vencimiento

Algunos productos necesitan un piso que no sale de la demanda: la exhibición mínima, los nuevos sin historia, el stock comprometido por contrato. El mín-máx manual tiende a quedar congelado [9][10]. Por eso se implementa como piso y con fecha de revisión:
```
S_final = máx(S_calc, M_fijo)          s_final = máx(s_calc, M_fijo − 1)       [u]
Alerta si M_fijo / DD > 90 días hábiles
```
Para los productos nuevos es una política transitoria: se reemplaza sola por la calculada cuando hay historia suficiente (ver Paso 2).

### 2.9 Mezclar políticas y jerarquía de asignación

Las políticas se combinan dentro de la empresa e incluso dentro de un mismo proveedor. La matriz por defecto (A/B por frecuencia con proveedor de días fijos en (R,S); C baratos con R largo o dos cajas; lentos caros en stock base o contra pedido; nuevos con mínimo fijo; relleno can-order si hay monto mínimo) se desprende de los Pasos 0 a 16 de 2.10 [2][7][6].

**Política efectiva** = la primera que esté definida en este orden:
```
producto × sucursal → producto → proveedor × sucursal → proveedor → segmento → empresa
```
Abastin muestra de dónde salió cada política (heredada o propia). Los segmentos se recalculan una vez al mes con histéresis, y los niveles s y S se recalculan a diario [75].

### 2.10 Reglas de recomendación de Abastin (árbol corregido)

**Cómo se aplica.** Los Pasos 0 a 8 se evalúan en orden, y gana el primero que se cumple. Los Pasos 9 a 14 modifican el resultado. El Paso 15 resuelve la política final. Abastin explica cada decisión con los números de la pyme y no guarda nada sin confirmación.

Correcciones respecto de la versión preliminar:
1. El chequeo de estacionalidad ahora va **antes** de "sin movimiento", "esporádico" y "grumoso".
2. Hay un solo umbral: menos de 4 meses con venta.
3. La fórmula de CSL económico separa venta perdida de backorder.
4. Los productos A y los críticos redondean siempre hacia arriba (u = 0).

**Paso 0. Puerta de datos.**
- *Condición:* el producto × sucursal está en semáforo rojo (ver 9.1). Es decir: menos de 3 meses de historia con disponibilidad sin ser nuevo, factor de unidad dudoso, stock negativo por más de 7 días seguidos, o la carga del día quedó en cuarentena.
- *Recomendación:* no aplicar política calculada. La sugerencia sale como "referencial" y se confirma línea por línea. Abastin pide la corrección concreta: contar el producto, confirmar el factor caja/unidad o registrar la recepción atrasada. Si el único problema es la historia corta de un producto nuevo, se pasa al Paso 2.
- *Explicación:* "Para {producto} todavía no te puedo dar un número firme: {motivo}. Si lo arreglamos ({acción}), el cálculo usa tus datos reales y deja de ser una estimación."
- *Fuentes:* [142][143][146][115].

**Paso 1. Ciclo de vida declarado.**
- *Condición:* la pyme declaró el producto como descontinuado, en liquidación, solo a pedido o reemplazado por otro código.
- *Recomendación:* sugerido 0, con motivo NO_COMPRAR_CICLO_VIDA.
  - Si fue reemplazado, la historia (multiplicada por el factor de conversión) y el tránsito pasan al sucesor. Si no son intercambiables, el sucesor no se compra hasta agotar el antiguo ("use-up").
  - Si está en liquidación, se muestran los días para agotarlo (IP / DD) y, en el plan pagado, la opción de trasladarlo a sucursales que todavía lo venden.
  - La bandera "crítico" no se salta este paso.
- *Explicación:* "Marcaste {producto} como {estado}, así que no te lo vuelvo a sugerir. Te quedan {stock} unidades; al ritmo actual se venden en {días} días. {En la sucursal X se vende más rápido: si lo mandas allá, no tienes que rematarlo.}"
- *Fuentes:* [143][150][151].

**Paso 2. Producto nuevo.**
- *Condición:* lleva menos de 3 meses con disponibilidad, contando desde la **primera recepción o el primer día con stock**, no desde la primera venta.
- *Recomendación:* mínimo fijo provisional.
  ```
  S = máx(mínimo de exhibición, techo(venta mensual esperada × (R + L) / H))      s = S − 1
  ```
  La venta esperada es la que declara la pyme, o el promedio de 3 a 6 productos análogos de la misma familia y rango de precio. Se fija una revisión a 90 días, y al cumplir 3 meses con disponibilidad el producto pasa solo a los Pasos 3 a 8. Hay alerta si el mínimo cubre más de 90 días hábiles.
- *Explicación:* "Este producto es nuevo y todavía no tiene historia propia. Mientras tanto mantengo {S} unidades, según lo que esperas vender ({v} al mes) y lo que venden productos parecidos ({análogos}). El {fecha} lo reviso con su venta real."
- *Fuentes:* [49][9].

**Paso 3. Estacional** (se evalúa antes de los Pasos 4 a 6).
- *Condición:* la pyme lo declaró estacional y los datos lo validan, o IC ≥ 0,6 en cada uno de los últimos 2 años. IC = ventas de los 4 meses consecutivos de mayor venta / ventas de 12 meses. Con un solo año de historia, solo se sugiere y la pyme confirma.
- *Recomendación:*
  1. Fuera de temporada, el producto queda exento de "sin movimiento" (Paso 4) y de "esporádico" (Paso 5). Su frecuencia se mide solo con los meses de temporada.
  2. No se winsoriza la temporada contra el resto del año.
  3. Fuera de temporada, el sugerido es 0 salvo que haya piso.
  4. Antes y durante la temporada se propone, para que la pyme confirme, DD = venta del mismo mes del año anterior × F / H_m. F = venta de los últimos 3 meses / venta de los mismos 3 meses del año anterior, acotado entre 0,7 y 1,3.
  5. Última fecha útil de pedido = fin de temporada − L − días mínimos de venta deseados.
  6. Después se sigue con el Paso 7 u 8 usando la DD de temporada.
- *Explicación:* "{Producto} se vende casi todo entre {mes1} y {mes2} ({IC}% del año). Con el promedio anual te faltaría en temporada y te sobraría en {mes}. Te propongo pedir {q} antes del {fecha}; después de esa fecha ya no conviene recibirlo."
- *Fuentes:* [144][143][56][57]. Los umbrales 0,6 y 0,7–1,3 son heurísticos de diseño.

**Paso 4. Sin movimiento.**
- *Condición:* stock > 0, al menos 180 días sin venta, con stock durante todo ese tiempo (no es un quiebre) y sin ser estacional fuera de temporada.
- *Recomendación:* no comprar. Se marca como stock sin movimiento, valorizado (costo × unidades), en tramos de 180, 270 y 360 o más días. En el plan pagado se propone el traslado a una sucursal donde sí se vende; si no hay ninguna, liquidar o devolver al proveedor. Solo lo mantienen la bandera "crítico" o un mínimo de exhibición (Paso 11).
- *Explicación:* "Tienes {u} unidades de {producto} (${valor}) que no se venden hace {días} días. No te sugiero comprar más. {Opción: trasladar a {sucursal}, liquidar o devolver.}"
- *Fuentes:* [77][127].

**Paso 5. Esporádico o con datos insuficientes.**
- *Condición:* no es crítico y tuvo **menos de 4 meses con venta** en los últimos 12 meses con disponibilidad, o la pyme lo declara "solo por encargo".
- *Recomendación:* se decide por valor y por si el cliente espera.
  - Contra pedido si el cliente acepta esperar o el costo unitario es alto.
  - Stock base S = 1 (mínimo fijo de 1) si tenerlo cuesta menos que no tenerlo: h × v < n × (p_perd × m_u + c_esp). n = ventas al año. p_perd por defecto: 1 si el cliente se va, 0,5 si acepta un sustituto, 0,1 si espera.
- *Explicación:* "Lo vendiste en {m} de los últimos 12 meses. Tener 1 en bodega te cuesta unos ${h·v} al año; no tenerlo te hace perder unos ${n·p·m}. Por eso te conviene {comprarlo solo por encargo / tener siempre 1 unidad}."
- *Fuentes:* [2][7][9].

**Paso 6. Demanda grumosa o de proyecto.**
- *Condición:* 4 o más meses con venta en 12 y patrón grumoso (ADI ≥ 1,32 y CV² ≥ 0,49, calculados sobre los meses con venta), o un solo cliente explica más del 50% de la venta de 12 meses.
- *Recomendación:* nunca se usa la fórmula normal.
  - Si el costo unitario es alto (clase de valor A o sobre el umbral de la empresa) o el cliente acepta esperar: contra pedido, pidiendo al cliente que avise con anticipación.
  - Si no: mínimo fijo igual al tamaño típico de una venta (P80 de las cantidades por documento; sin datos por documento, la mediana de los meses con venta), revisado cada 3 meses.
- *Explicación:* "Este producto se vende pocas veces y en cantidades muy distintas: a veces {min}, a veces {max}. Aquí un promedio engaña: la fórmula normal te daría {S_normal}, que no alcanza para un pedido típico y queda parado el resto del tiempo. Te propongo {política}."
- *Fuentes:* [33][44][68].

**Paso 7. Producto lento** (λ < 10).
- *Condición:* no cayó en los Pasos 1 a 6, y λ = DD × (R + L) < 10 unidades, con DD corregida por quiebres y R y L en días hábiles.
- *Recomendación:* política en unidades enteras con Poisson.
  - S = el menor entero tal que P(X ≤ S) ≥ CSL del segmento (Paso 10).
  - Si la meta es de fill rate: el menor S con L_{R+L}(S) ≤ (1 − IFR) × DD × R (ver 4.11).
  - Sin caja ni MOQ, se repone lo vendido cada vez que IP < S (stock base). Si la caja o el MOQ cubre más que R, se aplica el Paso 9.
  - No se usa el techo de nivel máximo ni un stock de seguridad fraccionario.
- *Explicación:* "Entre que pides y llega el pedido siguiente pasan {R+L} días hábiles, y en ese tiempo vendes en promedio {λ} unidades. Con {S} en bodega te alcanza en el {CSL}% de los ciclos; con una menos, solo en el {CSL_menos}%."
- *Fuentes:* [2][36][44].

**Paso 8. Producto regular** (λ ≥ 10).
- *Recomendación:* normal, con SS = k × σ_m × √((R + L)/H).
  - (a) Si el proveedor tiene días fijos, o la pyme junta todo lo de ese proveedor en una orden: (R,S), con R = días hábiles hasta la siguiente oportunidad de pedido a ese proveedor y S = DD × (R + L) + SS.
  - (b) Si el proveedor acepta pedidos cualquier día y la pyme quiere revisar a diario: mín-máx con s = DD × (L + 1) + k × σ_m × √((L + 1)/H) y S = s + Q_lote, donde Q_lote = máx(MOQ, DD × 5) redondeado a caja.
  - Por defecto se usa (a) con R = 5.
- *Explicación:* "Vendes unas {DD} unidades por día hábil. {P} te toma pedidos {días} y demora {L} días hábiles, así que cada pedido tiene que durarte {R+L} días: {DD×(R+L)} unidades, más {SS} de colchón por si vendes más de lo normal. Hoy tienes {IP} entre bodega y lo que viene; por eso te pido {q}."
- *Fuentes:* [1][5][86][9][7].

**Paso 9. Lote mínimo** (modifica los Pasos 7 y 8).
- *Condición:* la cobertura del lote mínimo, C_Q = máx(MOQ, caja) / DD [días hábiles], es mayor que R.
- *Recomendación:* pasar a (R,s,S). En cada revisión se pide solo si IP ≤ s, donde s es el nivel del Paso 7 u 8 calculado sobre R + L, y S = s + Q_lote. Si C_Q supera 90 días hábiles (o la vida útil), se emite la alerta MOQ_EXCESIVO y la pyme decide, con confirmación: negociar el MOQ, comprar centralizado para la red (plan pagado), pasar a contra pedido o asumir el exceso. Se muestra el costo de mantener ≈ h × v × (MOQ/2) × (MOQ/D) [CLP].
- *Explicación:* "Tu proveedor vende {producto} de a {MOQ}, que es lo que vendes en {C_Q} días. No tiene sentido pedirlo cada {R} días: te lo pido solo cuando bajes de {s}. {Si supera 90 días: ese mínimo te deja ${costo} parados al año; conviene {opción}.}"
- *Fuentes:* [18][19][20].

**Paso 10. Nivel de servicio** (modifica los Pasos 7 y 8 y la bodega central). La tabla se aplica por segmento y la pyme la confirma.

| Frecuencia \ Valor | V-A (caro) | V-B | V-C (barato) |
|---|---|---|---|
| F-A | 95% | 97% | 98% |
| F-B | 90% | 95% | 95% |
| C/D que llegan a los Pasos 7–8 | 85% | 90% | 90% |
| Crítico (cualquier celda) | 98% | 98% | 98% |
| Bodega central, A/B | 97% | 97% | 97% |

CSL económico, cuando la pyme declara el margen (versión corregida) [5][63]:
```
Si el cliente se va (venta perdida):  CSL* = b / (b + h · v · T)
Si el cliente espera (backorder):     CSL* = 1 − h · v · T / B2
Acotar entre 80% y 99%.
```
- b: margen perdido más el costo de imagen por unidad faltante [CLP/u].
- B2: costo real de un pedido pendiente por unidad [CLP/u], bastante menor que el margen.
- T = máx(R / H_año, tiempo esperado hasta vender una unidad extra) [años].

La versión preliminar mezclaba la fórmula de backorder con un costo de venta perdida. La diferencia es despreciable en productos baratos de alta rotación, pero grande en los caros y lentos: con h·v·T/b = 0,5 da 50% en vez de 67%.

Siempre se muestran los quiebres esperados al año: (1 − CSL) × H_año / R.
- *Explicación:* "Con {CSL}% te vas a quedar sin {producto} unas {N} veces al año. Subir a 99% te cuesta {+X}% más de colchón (${monto}). A los productos baratos que se venden siempre les doy más servicio, porque asegurarlos cuesta poco; a los caros y lentos, menos."
- *Fuentes:* [29][5][63].

**Paso 11. Pisos** (modifica los Pasos 4 a 8; no aplica al Paso 1).
- *Condición:* el producto tiene un mínimo de exhibición o la bandera "crítico".
- *Recomendación:* S_final = máx(S_calc, mínimo) y s_final = máx(s_calc, mínimo − 1). Un crítico nunca queda en "no comprar" ni en "contra pedido" por su frecuencia: como mínimo lleva stock base de 1 con CSL de 98%. Hay alerta si el piso cubre más de 90 días hábiles, y siempre lleva fecha de revisión.
- *Explicación:* "Lo marcaste como {crítico / de exhibición}, así que nunca bajo de {M} unidades, aunque el cálculo dé {S_calc}. Ojo: {M} unidades son {días} días de venta."
- *Fuentes:* [9][7][29].

**Paso 12. Abastecimiento en red** (plan pagado con bodega central). Se evalúa por sucursal antes de calcular los niveles. La regla única de abastecimiento se aplica en este orden:
- (a) **Vía central** si el proveedor solo entrega en la central o si el producto es importado.
- (b) **Vía central sin stock local** (o solo con el piso del Paso 11) si se cumplen tres condiciones: en la sucursal el producto cae en el Paso 5, 6 o 7 con costo alto, o su frecuencia local es C/D mientras en la red es regular; el cliente acepta esperar el traslado (24 a 48 h); y no es crítico.
- (c) **Compra directa** en el resto de los casos, neteando antes contra el stock de la central y contra el excedente real de otras sucursales.

Una sucursal abastecida vía central usa L = plazo del traslado y R = días entre despachos. La central compra por escalón con DD_red y σ_red = √(Σσ_j²), y si no le alcanza para todas, reparte igualando días de cobertura (sección 6).
- *Explicación:* "En tu sucursal {S} este producto se vende poco ({m} meses al año), pero en la red se vende todos los meses. Si lo tienes en la bodega central y lo mandas en {t} días, liberas ${ahorro} de colchón, porque las ventas de tus sucursales se compensan entre sí."
- *Fuentes:* [83][79][3][80].

**Paso 13. Al armar la OC por proveedor con monto mínimo o flete gratis.**
1. Se propone R_efectivo = máx(R_calendario, H_año × M / C_anual), redondeado al siguiente día de pedido. M es el monto mínimo [CLP/pedido] y C_anual la compra anual a ese proveedor [CLP/año].
2. Van primero las líneas obligadas. Si no se llega al mínimo, se rellena con productos regulares A/B con IP < S, por cobertura de menor a mayor, con tope (IP + q)/DD ≤ L + 2R. Quedan fuera los C/D, los estacionales fuera de temporada y los de vida útil corta. Se respetan MOQ y caja. El relleno se acepta solo si mantener lo adelantado cuesta menos que el flete o el recargo evitado (ver 7.6).
3. Si no se alcanza el mínimo y ninguna línea obligada quiebra antes del próximo día de pedido, se espera. Si alguna quiebra, se muestran las opciones con su costo.
- *Explicación:* "A {P} le compras ${anual} al año y te pide ${M} de mínimo, así que lo natural es pedirle cada {R} días. Hoy te faltan ${G} para el mínimo. Te propongo sumar {lista}, que igual ibas a pedir en {d} días: adelantarlos cuesta ${c} y te ahorras ${flete} de flete."
- *Fuentes:* [24][26][27][28][88].

**Paso 14. Importado o de plazo largo** (L ≥ 60 días hábiles).
- *Recomendación:* (R,s,S), con R = el ciclo de embarque que defina la pyme, y compra en la central si existe. Con 10 o más recepciones válidas del proveedor, se agrega el término DD² × σ_L² dentro de la raíz de σ_{R+L} (ver 4.9). Alerta QUIEBRE_ANTES_DE_ETA si (stock disponible − SS) / DD < días que faltan para la próxima llegada. Nunca se extrapola una tendencia sin amortiguar.
- *Explicación:* "Lo que pidas hoy llega en unos {L} días. Con lo que tienes te alcanza para {cob} días y el próximo embarque llega en {eta}, así que {quedan / no quedan} {gap} días sin stock. Opciones: {flete aéreo, compra local de respaldo, avisar a ventas}."
- *Fuentes:* [96][63][52].

**Paso 15. Resolución final y recálculo** (siempre).
- *Recomendación:* los Pasos 0 a 14 fijan los valores por defecto de segmento, proveedor y empresa. La política efectiva sigue la jerarquía de 2.9. Toda excepción del usuario lleva un motivo. Las clases y segmentos se recalculan una vez al mes con histéresis; s y S, a diario.
- *Explicación:* "La política de {producto} es {política} y viene {de tu regla para el proveedor {P} / de la regla general para productos lentos}. Si la cambias, dime por qué: así después podemos medir si el cambio te ayudó."
- *Fuentes:* [75][113].

**Paso 16. Pedido conjunto** (etapa 2, cuando se conozca el costo de ordenar).
- *Condición:* producto regular, de clase de valor C, con un proveedor de días fijos.
- *Recomendación:* pedirlo cada m = 2 o 4 visitas (R_i = m × R_proveedor) y recalcular su SS sobre m × R + L. Los A y B siguen entrando en todas las visitas. El valor de m sale de la cobertura del EOQ en días.
- *Explicación:* "{Producto} es barato y se vende parejo: en vez de pedirlo cada semana, conviene cada {m} semanas. Tendrás un poco más en bodega (${extra}), pero armas {n} líneas menos al año."
- *Fuentes:* [21][14][2].

---

## 3. Pronóstico de demanda

### 3.1 Primero se depura la demanda, en este orden

1. **Mapear los documentos**: demanda = ventas a clientes finales − devoluciones físicas. Se excluyen traslados, consignación y facturas entre empresas relacionadas, y las notas de crédito se tratan bien (9.7 y 9.8).
2. **Reconstruir los días censurados** por quiebre (3.2).
3. **Separar las ventas especiales** confirmadas: obras, licitaciones, clientes de una sola vez (3.9).
4. **Winsorizar** con la regla corregida (3.3).
5. **Piso 0** para la demanda neta de cada mes.
6. **Pasar a demanda diaria** con los días hábiles reales de cada mes (3.4).

En el prototipo se winsoriza antes de corregir quiebres y ventas especiales, y los meses negativos pasan tal cual (`motor-calculo.md` §3.2).

### 3.2 Demanda censurada por quiebres

**En simple.** Si no había stock, la venta del día es 0 o menos de lo que pidieron los clientes. Si esos días entran al promedio, el pronóstico baja, se compra menos, vuelve el quiebre y el pronóstico baja otra vez. Es una espiral de subcompra que pega justo en los productos que más rotan. Solo se sabe que la demanda fue mayor o igual que la venta [40][104].

**Detección con la foto diaria** (por sucursal y día hábil d):
- S_ini(d) = stock al cierre del día anterior + recepciones del día; S_fin(d) = stock al cierre (negativo = 0 y se marca) [u].
- Día censurado total: S_ini(d) ≤ 0, o S_fin(d) ≤ 0 sin venta (la definición de IFH) [145].
- Día censurado parcial: S_fin(d) = 0 con venta > 0 (se agotó durante el día). Se excluye o se trata como cota inferior.
- Hay que distinguir el cero verdadero (había stock y no se vendió: es un dato válido) del cero censurado. frePPLe advierte que no se deben marcar como faltantes los ceros normales de los productos lentos [36].

**Reconstrucción** (versión corregida, sin doble conteo):
```
DD_obs  = Σ V(d) / N_total
DD_aj   = Σ_{d no censurados} V(d) / N_nc          (exige N_nc ≥ 20 días hábiles)
DD_comp = DD_obs + c · (DD_aj − DD_obs)            c ∈ [0, 1]
```
- V(d) son las unidades vendidas el día d; N_total y N_nc, los días hábiles de la ventana totales y no censurados (por ejemplo, últimos 90 a 180 días).
- **c = 0** si el cliente espera y compra después: esa compra ya aparece como venta en un día con stock, y usar DD_aj contaría doble.
- **c = 1** si el cliente se va a la competencia.
- Netstock sugiere 40–50% si no se sabe, 80–100% si duele más el quiebre o el cliente no tiene alternativa, y 10–30% si duele más el sobrestock, y desaconseja el 0% como valor general [38].
- La versión preliminar aplicaba DD_aj (que equivale a c = 1) y además un factor c. Las dos cosas no se pueden aplicar juntas.

**Reglas de confianza:**
- Un mes con ≥ 70% de días hábiles en quiebre es **no confiable**: no entra en σ ni cuenta como "mes sin venta" en la clase de frecuencia [78].
  ```
  m6_aj = redondear(6 × meses con venta confiables / meses confiables en los últimos 6)
  ```
- Si más del 50% de la ventana está censurada, la corrección clásica falla (Bell 2000) [39]. En ese caso se amplía la ventana o se usa la tasa de la familia o de otras sucursales, y se marca.
- Modelos más sofisticados (Nahmias 1994, Tobit, reconstrucción de demanda latente) quedan para después [40][41]. En FreshRetailNet, la reconstrucción llevó una subestimación sistemática de 7,37% a casi cero [42] (sin verificar).

**Cómo degrada la clase de frecuencia (versión precisa).** m6 cuenta los meses con venta > 0. Solo un **mes completo sin stock** (venta 0) baja m6. Un producto A con 2 de esos meses en los últimos 6 baja a B, que todavía compra. Con 3 baja a C/D y pierde la compra directa. Los quiebres parciales dentro del mes no cambian la clase, pero sesgan la DD hacia abajo y la σ hacia arriba (`motor-calculo.md` §3.1 y §3.6).

**Limitación.** Antes de la primera carga no hay historia de stock, así que el ajuste parte desde la puesta en marcha (Netstock tiene la misma limitación) [38]. Por eso en el onboarding se pide el historial de stock mensual si el ERP lo tiene.

### 3.3 Winsorización: lo que realmente hace la regla del prototipo y cómo arreglarla

**Regla actual:**
```
M = mediana(x_1..x_n)      MAD = mediana(|x_t − M|)      Tope = M + 3 · 1,4826 · MAD
x_w = mín(x, Tope),  salvo si MAD = 0, en cuyo caso x_w = x      (motor-calculo.md §3.2)
```
x_t es la demanda del mes t [u]. El factor 1,4826 hace que el MAD estime σ cuando los datos son normales.

**Comportamiento real** (corrige un hallazgo preliminar que decía que "anula" a los intermitentes):
- **Con más de la mitad de los meses en cero**, la mediana es 0, el MAD es 0 y no se recorta nada: los picos pasan enteros.
- **Si el MAD es 0 en una serie de enteros repetidos**, un pico también pasa entero. Ejemplo: [1,1,1,1,1,12] tiene MAD = 0 y la media queda en 2,83, cuando el nivel real es ~1.
- **El caso dañino es cuando justo la mitad de los meses son cero, o hay muy pocas ventas no nulas.** El tope queda mínimo y recorta ventas legítimas. Ejemplo: [0×6, 1, 1, 2, 2, 3, 10] da tope 2,72 y la media baja de 1,58 a 0,95 (−40%).

**Corrección propuesta:**
1. Seguir el orden de 3.1: censura, luego ventas especiales y recién después winsorizar.
2. Calcular la mediana M+ y el MAD+ solo con los n+ meses con venta, y aplicar el tope solo a esos meses. Exigir n+ ≥ 4; si no se cumple, no se recorta y se marca para revisión. El umbral 4 es una propuesta, no viene de la literatura.
3. Piso de escala (heurístico): Tope+ = M+ + 3 × máx(1,4826 × MAD+; 0,5 × M+; 1 unidad).
4. Piso 0 para la demanda mensual neta.
5. Para A/B, la media puede seguir sobre 6 meses (más reactiva), pero σ se calcula sobre 12. Con 6 puntos, el error relativo de σ es ~32% (≈ 1/√(2·5)) [66].
6. Alternativa de fpp3: marcar como atípico el residuo de una STL robusta fuera de [Q1 − 3·RIC, Q3 + 3·RIC]. fpp3 advierte que reemplazar atípicos sin entender por qué ocurrieron es peligroso [43].

Winsorizar antes de calcular σ también achica σ. Si los picos se repiten (proyectos), el SS queda corto; esos picos se tratan con otra política (Paso 6) [5][61].

### 3.4 Días hábiles reales

Los meses tienen distinto número de días de venta, y fpp3 recomienda trabajar con la venta promedio por día hábil en vez de con totales mensuales [43]. Dividir siempre por 22 hace que un mes de 19 días hábiles (septiembre, por ejemplo) parezca una caída de demanda.
```
DD_m = D_m / H_m                 [u/día hábil]
DD   = promedio (o SES) de los DD_m
```
Si el plazo histórico está en días corridos, L_h se calcula como el número de días hábiles entre la fecha de la OC y la de recepción según el calendario. Si se mezclan unidades, la sobrestimación es ≈ L_c / L_h (≈ 1,36–1,38) [43][86].

### 3.5 Método base para productos regulares: promedio móvil o SES

**En simple.** El promedio móvil da el mismo peso a los últimos N meses. El suavizamiento exponencial (SES) da más peso a lo reciente. Un α cercano a 0 suaviza mucho, y α = 1 equivale a "igual que el mes pasado" [43].

**Versión precisa:**
```
Promedio móvil:  F_{t+1} = (1/N) · Σ_{i=0..N−1} y_{t−i}
SES:             l_t = α · y_t + (1 − α) · l_{t−1};   F_{t+h} = l_t
```
- y_t: demanda corregida del mes t [u/mes]; l_t: nivel [u/mes]; α ∈ [0,1].
- Inicialización: l_0 = promedio de los primeros 3 a 6 meses.
- Con 12 a 24 meses conviene fijar α entre 0,1 y 0,3, o elegirlo entre pocos valores, en vez de optimizarlo libremente.
- Equivalencia de Brown, α ≈ 2/(N + 1): 6 meses ≈ 0,29 y 12 meses ≈ 0,15 (sin verificar en fuentes abiertas).
- Los métodos simples son difíciles de superar. Morlidge encontró que la mitad de los pronósticos de varias empresas no mejoraba al ingenuo (sin verificar). Promediar dos pronósticos simples suele ganarle a cada uno [44].
- Recomendación: dejar explícita la ventana del motor (hoy dice "demanda mensual winsorizada" sin decir de cuántos meses). Por ejemplo, 6 meses para A, 12 para B, o SES con α = 0,2.

### 3.6 Patrón de demanda: ADI y CV² (Syntetos-Boylan-Croston)

**En simple.** Dos números describen cada producto: cada cuántos períodos se vende (ADI) y cuánto varía el tamaño de la venta cuando hay venta (CV²).
```
ADI = T / n+            CV² = (σ_z / μ_z)²
```
- T: períodos observados; n+: períodos con demanda > 0.
- μ_z y σ_z: media y desviación de los tamaños no nulos [u].

| Tipo | ADI | CV² |
|---|---|---|
| Suave | < 1,32 | < 0,49 |
| Errático | < 1,32 | ≥ 0,49 |
| Intermitente | ≥ 1,32 | < 0,49 |
| Grumoso (lumpy) | ≥ 1,32 | ≥ 0,49 |

- Los cortes salen de una comparación teórica del error cuadrático entre SES, Croston y SBA, validada en 3.000 series del rubro automotriz. SBA gana en los cuadrantes errático, intermitente y grumoso; Croston, en el suave [32][33]. Para series suaves casi sin ceros, SES o el promedio móvil dan casi lo mismo.
- La frontera de Kostenko-Hyndman entre Croston y SBA, CV² > 2 − 1,5·ADI, se confirmó solo como versión **aproximada** (KHa) en el código de tsintermittent. La regla exacta depende del parámetro de suavizamiento (sin verificar en el paper original) [34].
- Los cortes son convenciones y dependen del período: un producto puede ser suave por mes e irregular por semana. En la etapa 1 se clasifica por mes, igual que la clase de frecuencia.
- Se necesitan **4 o más ventas no nulas** para clasificar. Con menos, el producto queda como "esporádico / datos insuficientes" (Paso 5).
- **Relación con el prototipo (versión corregida).** En 6 meses, ADI ≈ 6/m6. Así, A (m6 ≥ 5) da ADI ≤ 1,2; B (m6 = 4) da 1,5; C (m6 = 3) da 2. Las clases B y C caen en la zona ADI ≥ 1,32: intermitentes o grumosas según su CV². Con una ventana de 6 meses la etiqueta es solo indicativa, no una clasificación firme [32].

### 3.7 Demanda intermitente y grumosa: decidir la política, no solo el número

Kolassa, Rostami-Tabar y Siemsen lo muestran con un ejemplo: vender 1 unidad cada 10 semanas y vender 10 cada 100 semanas dan el mismo promedio (0,1 por semana), pero exigen inventarios muy distintos [44]. No hay un método aceptado para la demanda grumosa; en la práctica se usa contra pedido, mínimo fijo o un stock alto. La demanda de pocos clientes con pedidos grandes cuesta más pronosticarla, y para productos lentos conviene usar distribuciones de conteo y no la normal [44]. Por eso el árbol de 2.10 lleva lo grumoso al Paso 6 y lo lento al Paso 7.

**Métodos (etapa posterior):**
```
Croston (si y_t > 0):  z_t = z_{t−1} + α·(y_t − z_{t−1});   p_t = p_{t−1} + α·(q_t − p_{t−1})
                       (si y_t = 0, z y p no cambian)       F = z_t / p_t
SBA:                   F = (1 − α/2) · z_t / p_t
TSB:                   π_t = π_{t−1} + β·(I_t − π_{t−1}) en cada período; z_t solo si hay venta; F = π_t · z_t
```
- z: tamaño medio [u]; p: intervalo medio [períodos]; q_t: períodos desde la venta anterior; I_t = 1 si hubo venta; π: probabilidad de venta por período.
- α típico entre 0,05 y 0,2. Croston propuso 0,1, y Nixtla optimiza entre 0,1 y 0,3 e implementa SBA con un factor fijo de 0,95 [51].
- Croston tiene sesgo hacia arriba; SBA lo corrige [43][44].
- Croston y SBA no se actualizan mientras hay ceros: si el producto muere, el pronóstico se queda igual. TSB sí decae, por eso sirve cuando hay riesgo de obsolescencia (repuestos de modelos antiguos) [55].
- Ninguno entrega intervalos, así que el SS debe salir de una distribución de conteo o de una empírica.
- "Ningún método le ha ganado de forma consistente a Croston con SBA en inventario" (Kolassa et al.; sin verificar).

### 3.8 Productos nuevos y reemplazos de código

- **La edad se cuenta desde la primera recepción o el primer día con stock**, no desde la primera venta: un producto con stock y sin venta también entrega información.
- **Análogos.** Promediar varios análogos (3 a 6 de la misma familia, rango de precio y marca) funciona mejor que usar solo el más parecido. El error sigue siendo alto, así que conviene una compra inicial conservadora y una revisión corta [49]. La poca ganancia sobre 5 o 6 análogos está sin verificar.
- **Mezcla con la venta propia** (heurística de credibilidad, no viene de las fuentes citadas):
  ```
  F_nuevo = w · F_propio + (1 − w) · F_análogo,   w = n / (n + k),   k = 3
  ```
  n = meses con disponibilidad desde la primera recepción. Con 3 meses propios, w = 0,5.
- **Reemplazos.** La historia del código antiguo se encadena al nuevo, con factor de conversión si cambia el empaque: y_sucesor,t := y_sucesor,t + r · y_predecesor,t [143][150]. Detalle en 9.6.

### 3.9 Ventas excepcionales: separarlas, no borrarlas a ciegas

En distribuidoras y ferreterías, la venta puntual grande (una obra, una licitación, un cliente de una sola vez) infla el promedio y lleva a sobrecomprar. El error contrario es borrar ventas grandes que sí se repiten, como la constructora que compra cada trimestre. fpp3 recomienda reemplazar solo si es un error o no se repetirá [43]. SAS advierte que la limpieza manual agresiva puede empeorar la precisión, así que las reglas deben ser simples, transparentes y reversibles [60]. JD Edwards sugiere pronosticar aparte a los clientes grandes [59]. Las promociones y liquidaciones también se marcan [44].

**Regla de detección** (heurística, no viene de la literatura). Una línea del documento j (cliente c, producto i) es candidata a venta especial si:
```
q_j > máx(Tope+_i, f · D_i),   f = 0,5
```
también lo es si un solo cliente explica más del 50% del mes. q_j son las unidades del documento y D_i la demanda mensual media corregida. Un artículo del rubro recomienda revisar cada mes los consumos mayores a 3 veces el pronóstico y preguntar al vendedor [153].

Abastin pregunta si la venta se repite. Si no, va a un flujo de "venta especial": queda fuera del pronóstico base pero visible en los reportes, y siempre con confirmación de la pyme. Si el mismo cliente genera 3 o más en 12 meses, se trata como demanda recurrente y se ajusta el nivel. Requiere columnas opcionales de número de documento y RUT del cliente.

### 3.10 Tendencia y estacionalidad

- **Tendencia (posterior).** Holt amortiguado: F_{t+h} = l_t + (φ + φ² + … + φ^h)·b_t, con φ entre 0,8 y 0,98. Recién con 18 meses o más, fuerza de tendencia alta y causa confirmada por la pyme [43][52]. Con 12 a 24 meses es fácil confundir tendencia con un cambio de nivel. En los importados con ventanas de hasta 180 días, una tendencia sin amortiguar es la vía más rápida a la sobrecompra.
  ```
  Fuerza de tendencia F_T = máx(0, 1 − Var(R_t)/Var(T_t + R_t))   (STL; 0 a 1)
  ```
- **Holt-Winters por producto: no en la etapa 1.** El mínimo absoluto citado es 17 meses (Hyndman y Kostenko 2007) y en la práctica 24 o más [56]. Con 24 meses, cada índice mensual sale de solo 2 observaciones, lo que es casi copiar el ruido del año anterior. Con pocos datos es mucho más probable inventar estacionalidad que pasarla por alto [50][43].
- **Índices estacionales de grupo (posterior).** Boylan et al. (2014) los proponen para historias cortas. Withycombe suma las series del grupo y estima índices sobre ese total [57]; Forecast Pro describe el enfoque de arriba hacia abajo [58].
  ```
  I_k = promedio de G en los meses k de los años completos / promedio de G en todos los meses   (Σ I_k = 12)
  F_{i,t} = l_i · I_{k(t)} · H_t
  ```
  G_t es la demanda diaria del grupo. Se aplican solo si el perfil se repite en los 2 años (r ≥ 0,7 y F_S ≥ 0,6, umbrales heurísticos).
- **Etapa 1:** detección con IC y protección (Paso 3 y 9.10).

### 3.11 Granularidad: guardar diario, pronosticar mensual

- El dato diario es indispensable para detectar quiebres, medir plazos y contar días hábiles, pero trae mucho ruido y muchos ceros. El mensual es más estable, pero esconde los quiebres: en FreshRetailNet, un día de quiebre reduce la venta semanal solo en cerca de 10% [42] (sin verificar).
- Agregar en el tiempo reduce los ceros y hace más pronosticables las series intermitentes (ADIDA) [54]. El estudio de 5.000 ítems de la Royal Air Force está sin verificar. Combinar varios niveles de agregación (IMAPA) mejora la precisión [53].
- **Recomendación.** Guardar diario. Calcular censura y días hábiles a nivel diario. Pronosticar mensual en la etapa 1, coherente con la clase y el SS. Pasar a semanal para los A rápidos cuando entre la revisión semanal.
- **Sumas móviles (intermitentes con al menos 12 meses de diario).** W_d = Σ_{i=0..L+R−1} y_{d−i}. El S para un CSL es el percentil CSL de los W_d, usando solo ventanas sin días censurados. Las ventanas traslapadas están correlacionadas, así que el número efectivo de observaciones es mucho menor que el número de días [44].

### 3.12 Pronóstico en red

Los productos C/D centralizados se pronostican a nivel de red, sumando la demanda corregida de las sucursales, y se reparten por participación. Juntar ubicaciones puede convertir una serie intermitente en regular [44].
```
D_red,t = Σ_s D_s,t + D_CD,t          π_s = Σ_t D_s,t / Σ_t Σ_s D_s,t          F_s = π_s · F_red
```
π_s se calcula con los últimos 6 a 12 meses y se recalcula si una sucursal abre o cierra. La central **no** se pronostica con sus despachos a las sucursales, porque son demanda derivada y más irregular que la venta real [3][8]. Si una sucursal quebró mientras la central tenía stock, la venta perdida se corrige en la sucursal.

### 3.13 Métricas de error del pronóstico

**Convención única:** e_t = F_t − D_t [u], positivo = sobrepronóstico.
```
Sesgo %  = Σ e_t / Σ D_t
MAE      = (1/n) · Σ |e_t|
RMSE     = √((1/n) · Σ e_t²)
wMAPE    = Σ |e_t| / Σ D_t                   (ponderable por valor)
MASE     = MAE fuera de muestra / [(1/(T−1)) · Σ_{t=2..T} |D_t − D_{t−1}|]
```
- **MAPE no se usa.** Queda indefinido con D_t = 0 y premia los pronósticos bajos. Con un dado justo, pronosticar 2 da un MAPE esperado de 52% y pronosticar 3,5 (el valor correcto) da 71%. El sMAPE tampoco sirve: un real de 0 aporta siempre 200% [43][45].
- **Cómo leer el MASE (versión corregida).** Es el error relativo al ingenuo de un paso, calculado dentro de la muestra de entrenamiento. MASE > 1 no significa "peor que el ingenuo fuera de muestra en el horizonte de interés". Para afirmar que un método es mejor que el ingenuo, hay que compararlo contra el ingenuo evaluado en el mismo origen móvil y el mismo horizonte [43].
- **Trampa en los intermitentes.** Con MAE, wMAPE o MASE, el pronóstico óptimo suele ser la mediana, que muchas veces es 0, así que esas métricas pueden premiar un pronóstico plano en cero. Hay que mirar siempre el sesgo, y para elegir método en intermitentes usar métricas cuadráticas (MSE) [44].
- Se mide en el horizonte que importa (lo pronosticado el día de la orden contra la demanda real en L + R), excluyendo los períodos censurados.
- A la pyme se le muestran dos números: % de sesgo y error típico en unidades.

**Señal de rastreo** (con la misma convención de signo):
```
TS_t = Σ_{i=1..t} e_i / MAD_t        MAD_t = w·|e_t| + (1 − w)·MAD_{t−1},  w ∈ [0,1; 0,2]
```
- TS positivo = se viene sobrestock; TS negativo = se vienen quiebres.
- La alerta si |TS| > 4 es una convención práctica (sin verificar). SAP usa la misma idea con un límite por ítem [48].
- Variante de Trigg: T_t = |E_t / MAD_t|, con E_t suavizado, entre 0 y 1.
- Con errores normales, MAD ≈ 0,8σ.
- En Abasto es el gatillo para que Abastin pregunte "¿cambió algo con este producto?". Después de confirmar un cambio de nivel, la suma se reinicia.

### 3.14 Elegir el método por producto

- **Origen móvil**: pronosticar mes a mes usando solo el pasado. Es más honesto que medir el ajuste dentro de la muestra [43].
- **Las series cortas favorecen modelos simples** [50]. Que auto.arima eligiera casi siempre modelos de 0 o 1 parámetro con menos de 20 datos en la M-competition está sin verificar. AutoETS de Nixtla elige por AICc [51]. frePPLe activa Croston cuando la proporción de períodos sin demanda supera un umbral [36].
- Gardner reporta que elegir el método caso a caso no ha superado en promedio a la tendencia amortiguada aplicada a todos [52]. Combinar pronósticos simples es robusto, también en intermitentes [53].
- **Árbol para la etapa 1** (coherente con 2.10):
  1. NUEVO: análogos.
  2. SIN MOVIMIENTO con stock: pronóstico 0 y alerta.
  3. Menos de 4 meses con venta: esporádico (contra pedido o mínimo fijo según el valor).
  4. ADI ≥ 1,32: tasa media corregida de 12 meses más Poisson o mín-máx (SBA o TSB más adelante).
  5. ADI < 1,32: SES, o promedio móvil de 6 y 12 combinados.
  6. Un método más complejo se adopta solo si le gana a la referencia simple en origen móvil por al menos 5% durante 2 evaluaciones mensuales seguidas (heurística).
  7. Histéresis: no cambiar de método por una sola evaluación.

### 3.15 El pronóstico se juzga por su efecto en el inventario

Kourentzes (2013) encontró que, en demanda intermitente, métodos con peor precisión lograban mejor servicio sin más stock. En 2014 mostró que precisiones distintas daban diferencias de inventario poco relevantes [47]. Syntetos, Nikolopoulos y Boylan (2010) recuerdan que la eficiencia del inventario no se relaciona directamente con las medidas estándar de precisión [117]. Por eso los indicadores principales son quiebres, días de inventario, exceso y comprado contra sugerido. La precisión es solo un diagnóstico.
```
Fill rate simulado:  FR = Σ mín(D_t, Disponible_t) / Σ D_t
```
D_t es la demanda reconstruida y Disponible_t el stock simulado [u]. La simulación retrospectiva (backtest) queda para el onboarding pagado (sección 8 y brecha 34).

---

## 4. Stock de seguridad y nivel de servicio

### 4.1 Fórmula base y conversión correcta de unidades

**En simple.** El colchón tiene que cubrir lo que la venta puede desviarse del promedio durante el período en que no puedes corregir: R + L.

**Versión precisa:**
```
σ_d = σ_m / √H                                   [u/día hábil]   (se divide la VARIANZA por H, no la σ)
SS  = k · σ_d · √(R + L) = k · σ_m · √((R + L)/H)    [u]
```
Supuestos: los días son independientes (la varianza se suma), la demanda es aproximadamente normal en R + L y L es constante [5][61].

**Ejemplo** con un producto de 66 u/mes (DD = 3 u/día hábil), σ_m = 20 u/mes, L = 10 días hábiles, R = 5 y Z = 1,645:

| Cálculo | SS |
|---|---|
| Correcto: 1,645 × 20 × √(15/22) | ≈ 27 u |
| 14 días corridos usados como si fueran hábiles | ≈ 31 u (+12%); la cobertura sube de 45 a 57 u (+27%) |
| Sin convertir la σ mensual: 1,645 × 20 × √15 | ≈ 127 u (4,7 veces más) |
| Dividiendo σ por 22 en vez de por √22 | ≈ 6 u (4,7 veces menos) |

Conviene un test automático que falle si LT, R o σ no están en días hábiles [61].

### 4.2 Qué está bien en la fórmula del motor y qué no (versión corregida)

La fórmula actual, SS = Z × σ_m × √((LT + CO)/22), **tiene la estructura correcta**: es la (R,S) con intervalo L + R y pasa bien de varianza mensual a diaria [5]. Pero falla en más de un punto, no solo en la unidad del LT:

1. **LT probablemente en días corridos** (ver 13, error 1).
2. **Usa la σ de la demanda alrededor de un promedio plano, no la σ del error de pronóstico.** El MIT aclara que, técnicamente, σ es el RMSE del pronóstico, y que usar la desviación de la demanda equivale a suponer que el pronóstico es el promedio [5]. Prak, Teunter y Syntetos (2017) muestran que este procedimiento estándar puede dejar el SS hasta 30% demasiado bajo y el servicio hasta 10 puntos bajo la meta, porque ignora que la media también se estima con error y que los errores dentro del plazo están correlacionados [46].
3. **Supone plazo constante** (ver 4.9).
4. **Calcula σ sobre la serie ya recortada** por la winsorización.
5. **Usa solo 6 meses para A/B** (error relativo ≈ 32%).

**Práctica recomendada.** Desde la etapa 1, guardar una foto mensual de DD y σ por producto × sucursal. Cuando haya al menos 12 errores fuera de muestra, pasar a σ_e [46][44]:
```
σ_e = RMSE de los errores fuera de muestra a un mes,  o bien  σ_e ≈ 1,25 · MAD (1,25 ≈ √(π/2))
SS  = Z · σ_e · √((L + R)/H)
```

### 4.3 CSL (alfa) frente a fill rate (beta)

**En simple.**
- **CSL**: la probabilidad de no quedarse sin stock en un ciclo de reposición. Cualquier faltante, aunque sea de 1 unidad cinco minutos antes de que llegue el camión, cuenta el ciclo entero como fallado.
- **Fill rate**: la fracción de las unidades (o líneas) pedidas que se atendió al tiro desde el stock. Da crédito parcial.
- **Ready rate**: la fracción del tiempo con stock > 0.

Con el mismo SS, el fill rate casi siempre es mayor que el CSL, y la brecha crece cuando el lote o el ciclo es grande respecto de la variabilidad [5][63][101].

**Versión precisa:**
```
CSL = P(D_{R+L} ≤ S) = Φ(k)
E[US] = σ_{R+L} · G(k)                         unidades faltantes esperadas por ciclo [u]
Fill rate en (R,S):  β = 1 − σ_{R+L} · G(k) / (DD · R)
Fill rate en (s,Q):  β = 1 − σ_L · G(k) / Q
G(k) en Excel = DISTR.NORM.ESTAND.N(k;FALSO) − k·(1 − DISTR.NORM.ESTAND.N(k;VERDADERO))
```
Supuestos: demanda normal, faltantes atendidos después y aproximación "tradicional", que ignora el faltante arrastrado entre ciclos y subestima el fill rate cuando el servicio es bajo [65].

**Ejemplos** (recalculados en la verificación):
- Chopra et al.: demanda de 2.500 por semana, σ = 500, L = 2 semanas y lote de 10.000. Con SS = 0, el CSL es 50% y el fill rate 97,2%. Con SS = 400, el CSL es 71% y el fill rate 98,7% [63].
- Caso típico de Abasto (3 u/día, σ_m = 20, L = 10, R = 5): CSL 95% da un fill rate ≈ 97,7% y CSL 80% da ≈ 87,7%. Con R = 22, CSL 95% da ≈ 99,2% y CSL 80% da ≈ 95,9%.
- Con σ_m = 40, L = 10, CO = 5 y DD = 5 (σ_{R+L} = 33 u, demanda por ciclo 25 u): clase A (k = 1,645) da un fill rate de 97,2%, B (1,282) de 93,8% y C (0,842) de 85,3%.
- Lokad cita un caso con 95% de nivel de servicio y solo 50% de fill rate, porque un solo pedido grande se llevó todo el stock (sin verificar) [101].
- Arkieva sugiere el CSL para retail y revisión periódica, y el fill rate para B2B con revisión continua (sin verificar) [61].

**Para Abasto.** Internamente se trabaja con k (CSL). Hacia la pyme se muestran el fill rate estimado y los quiebres al año. Si Abastin dice "95%" sin aclarar, el dueño lo va a entender como "atiendo el 95% de lo que me piden".

### 4.4 Convertir una meta de fill rate en k

Cuando el dueño dice "quiero 98%", casi siempre piensa en fill rate. Usar ese número directo como CSL puede dar el doble de SS, o quedarse corto.
```
(R,S):  G(k) = (1 − β) · DD · R / σ_{R+L}
(s,Q):  G(k) = (1 − β) · Q / σ_L
```
k se despeja numéricamente (bisección o "Buscar objetivo"), porque G no tiene inversa cerrada [5][64].

**Ejemplos:**
- ILOS, con lote Q = 4.500 y σ = 1.000: un fill rate de 98% equivale a k ≈ 0,96 (CSL ≈ 83%), mientras que un CSL de 98% exige k = 2,054, más del doble de SS [64].
- Caso típico de Abasto (ciclo corto, demanda del ciclo chica frente a σ_{R+L}): la conversión da un k **mayor** que el del CSL. Fill rate 95% → k ≈ 1,30 (CSL 90%); 98% → k ≈ 1,70 (CSL 95,6%, SS ≈ 28 u); 99% → k ≈ 1,98.
- Con un lote muy grande, k puede salir negativo: el lote solo ya da el fill rate pedido.

### 4.5 Los Z por clase, en lenguaje de la pyme

**Corrección al spec.** Z = 1,645 / 1,282 / 0,842 / 0 corresponden a CSL de **95% / 90% / 80% / 50%**. Z = 0 no es 0% de servicio: Φ(0) = 0,5, o sea, se cubre la demanda media y se quiebra en la mitad de los ciclos. Así debe aparecer en la documentación y en lo que diga Abastin (`motor-calculo.md` §3.5). Z = 0 para la clase D es coherente solo si esa clase realmente no se compra; si se le calcula una necesidad para traslados, sí tiene un objetivo de 50%.

**Quiebres esperados por año:**
```
N_ciclos = H_año / R        Quiebres por año y por SKU = (1 − CSL) · N_ciclos
Tiempo medio entre quiebres = 1 / [(1 − CSL) · N_ciclos]     [años]
```
Con R = 5:

| Clase | CSL | Quiebres/año con H_año = 264 | Con H_año = 250 |
|---|---|---|---|
| A | 95% | ≈ 2,6 | 2,5 |
| B | 90% | ≈ 5,3 | 5 |
| C | 80% | ≈ 10,6 | 10 |
| D | 50% | ≈ 26 | 25 |

A nivel de cartera, 2.000 SKU A/B al 95% dan del orden de 100 SKU con algún quiebre cada semana. Con el mismo CSL, pedir más seguido da más eventos de quiebre al año, aunque cada uno sea más chico [5].

**Cuánto cuesta subir el servicio** (el SS es proporcional a z):

| CSL | 80% | 90% | 95% | 98% | 99% | 99,9% |
|---|---|---|---|---|---|---|
| z | 0,842 | 1,282 | 1,645 | 2,054 | 2,326 | 3,090 |

De 95% a 98%: +25% de SS. A 99%: +41%. A 99,9%: +88%. El inventario total sube bastante menos, porque además incluye el stock de ciclo: I ≈ SS + DD·R/2 [u] [5].

**Pedidos de varias líneas.** Si cada línea tiene 95% de disponibilidad, un pedido de 10 líneas sale completo solo el 60% de las veces (0,95^10). Con 98%, el 82%; con 99%, el 90%. P(pedido completo) = Π p_i, suponiendo disponibilidades independientes. Conviene subir el servicio solo en los productos que suelen ir en las canastas o que arrastran la venta [5].

### 4.6 Nivel de servicio justificado por costos

En vez de fijar el servicio a ojo, se puede derivar del equilibrio entre lo que cuesta que falte una unidad y lo que cuesta tener una de más (versión corregida, ver Paso 10):
```
Newsvendor:              CSL* = C_u / (C_u + C_o)
Venta perdida:           CSL* = b / (b + h · v · T)
Backorder:               CSL* = 1 − h · v · T / B2      (válido si h·v·T < B2)
T = máx(R / H_año, tiempo esperado hasta vender la unidad extra)   [años]
```
- C_u: costo por unidad faltante [CLP/u]; C_o: costo por unidad sobrante [CLP/u].
- b: margen perdido más el costo de imagen [CLP/u].
- B2: costo por unidad pendiente [CLP/u].

**Ejemplos** [5][64]:
- Producto barato y de alta rotación: costo $10.000, margen perdido $5.400, h = 25% y pedido semanal. Mantener la unidad extra un ciclo cuesta 10.000 × 0,25/52 ≈ $48, así que CSL* ≈ 5.400/(5.400 + 48) ≈ 99,1%.
- Producto caro y lento: costo $200.000 y margen $50.000; la unidad extra tarda unos 6 meses en venderse, así que el costo de exceso es ≈ 200.000 × 0,25 × 0,5 = $25.000, más el riesgo de obsolescencia. CSL* ≈ 50.000/75.000 ≈ 67%.

Si el cliente espera, el costo del quiebre es mucho menor que el margen y el servicio óptimo baja. Hay que acotar el resultado entre 80% y 99%.

**Costo por evento de quiebre B1 en (s,Q)** [5]:
```
k = √(2 · ln(D · B1 / (√(2π) · Q · v · h · σ_L)))      (si el argumento es > 1)
```

### 4.7 Diferenciar el servicio por producto, no solo por clase

- Teunter, Babai y Syntetos (2010) mostraron, con tres bases de datos reales grandes, que asignar un servicio fijo por clase ABC (por valor o por volumen) queda lejos del óptimo de costo. Proponen ordenar con un criterio que combina el costo de quiebre (criticidad), la demanda, el costo de mantener y el tamaño de lote [29].
- La forma b_i·D_i/(h_i·Q_i) viene de una reseña secundaria (sin verificar en el original) [30]. b_i: costo de faltante [CLP/u]; D_i [u/año]; h_i [CLP/u/año]; Q_i [u].
- Lectura práctica: lo barato de mantener, de alta venta y con un quiebre caro merece el servicio **más alto**; lo caro que se pide en lotes grandes puede llevar uno menor. Contradice la intuición de "más servicio a los A por valor".
- Teunter, Syntetos y Babai (2017) confirman con datos reales que diferenciar el fill rate por SKU baja la inversión para un mismo servicio total [31].
- El ABC por frecuencia de Abasto se acerca a este criterio, porque premia la venta regular, pero no considera ni el costo unitario ni la criticidad. Un repuesto caro que se vende todos los meses recibe el mismo 95% que un tornillo. La tabla del Paso 10 lo corrige, y la siembra del motor secundario ya va en esta línea.

### 4.8 Lead time: cómo medirlo con los datos que hay

**En simple.** El plazo se mide con las OC pasadas, no con el que promete el proveedor, que suele cumplirse de más o de menos [86].

**Reglas:**
1. Medir **desde el envío o la confirmación de la OC** hasta la recepción disponible para la venta. Netstock usa la fecha de creación en el ERP porque muchas veces es la única que existe [62].
2. **Excluir solo los errores**: recepción en la misma fecha de la OC o antes (OC creada cuando la mercadería ya llegó), fecha esperada igual o anterior a la OC, cantidades ≤ 0, duplicados. Los extremos se excluyen solo si están por sobre la mediana + 3 × 1,4826 × MAD (o a más de 3σ) [62].
3. **Recepciones parciales:** un plazo por recepción, ponderado por cantidad. El faltante se mide aparte, como fill rate del proveedor (7.14).
   ```
   LT_línea = Σ_k q_k · LT_k / Σ_k q_k        LT típico = mediana de los LT_línea
   ```
4. **OC abiertas más antiguas que el plazo típico** son observaciones censuradas: se sabe que su plazo es mayor que su edad. Si se ignoran, el plazo medido sale más corto que el real. La literatura reciente las trata con modelos de supervivencia [99].
5. **Jerarquía:** proveedor × sucursal con ≥ 3 recepciones válidas → proveedor → plazo declarado por la pyme → valor por defecto. Siempre con la etiqueta *medido / declarado / por defecto* y el número de recepciones n [62]. El LT se busca por el proveedor real del maestro producto × proveedor (ver 13, error 3).
6. **Guardar desde ya** σ_L, el P90 y CV_L = σ_L / LT_medio por proveedor.
7. **Cambio de proveedor:** el nuevo usa su plazo cotizado (o el por defecto) hasta juntar el mínimo de muestras. Las OC abiertas al proveedor antiguo siguen contando como tránsito.

**Por qué no recortar la cola lenta** (ejemplos corregidos):
- Recepciones de 8, 9, 9, 10, 10, 11, 12, 15, 20 y 25 días: media 12,9, mediana 10,5, σ_L ≈ 5,5, P90 ≈ 20,5. La media recortada bajo el P80 da 10,5, y con ese valor **5 de cada 10** entregas llegan después de lo planificado (4 si se redondea a 11).
- El prototipo, con [2, 3, 3, 4, 5, 12], da 3,0 días, cuando la mediana es 3,5 y la media 4,8: 3 de 6 entregas llegan después de lo planificado (`motor-calculo.md` §3.4).

### 4.9 Stock de seguridad cuando el plazo también varía

**En simple.** Si el proveedor a veces tarda 10 días y otras 30, falta un segundo término: la demanda diaria multiplicada por la variabilidad del plazo. Con un CV de demanda alto, conviene acortar el plazo medio; con un CV bajo, conviene reducir la variabilidad del proveedor [61].
```
σ_{R+L} = √((R + E[L]) · σ_d² + DD² · σ_L²)      [u]        SS = k · σ_{R+L}
```
R es fijo y no aporta variabilidad. Con σ_L = 0 se vuelve a la fórmula actual. Supuestos: demanda y plazo independientes, días independientes, demanda total aproximadamente normal, y órdenes que no se adelantan unas a otras.

**Ejemplos:**
- DD = 50 u/día, σ_d = 10, L = 10 y R = 5: con σ_L = 0, σ_{R+L} ≈ 39 u; con σ_L = 3 días sube a ≈ 155 u, cuatro veces más SS [63].
- Producto típico de 3 u/día con CV mensual 0,3: pasar de σ_L = 0 a 4 días sube el SS solo de 27 a 34 u.
- DD = 10, σ_d = 5, L = 20 y σ_L = 6 (revisión continua): sin el término del plazo, σ ≈ 22 u; con él, ≈ 64 u, casi el triple [67].

**Advertencia de Chopra, Reinhardt y Dada.** La aproximación normal se equivoca de dirección con CSL entre 50% y 70%: en ese rango, reducir la variabilidad del plazo puede incluso subir el punto de pedido exacto. Al 95% la dirección es correcta, pero con plazos gamma la normal subestimó el SS exacto en 15–18% [63].

**Etapa.** Este término queda para después (brecha 29), pero se activa en el Paso 14 cuando el proveedor tiene ≥ 10 recepciones válidas. Si no las tiene, se puede usar el CV_L del proveedor multiplicado por el L del SKU.

### 4.10 ¿Cuántas recepciones hacen falta? (versión corregida)

Para el promedio bastan pocas; para la desviación hacen falta más. El error estándar relativo de una σ estimada es ≈ 1/√(2(n − 1)) [66]:

| n recepciones | 3 | 5 | 10 | 20 | 30 |
|---|---|---|---|---|---|
| Error relativo de σ_L | 50% | 35% | 24% | 16% | 13% |

Tamaño mínimo para una precisión relativa δ con confianza z (corregido: esta fórmula vale para la σ; la preliminar era la de la varianza y pedía 4 veces más):
```
n ≥ 1 + z² / (2 · δ²)
```
- ±30% con 80% de confianza (z = 1,2816): unas **11** recepciones.
- ±25% con 90% de confianza (z = 1,645): unas **23**.

Con 10 a 12 recepciones ya hay una precisión de ±30%, lo que calza con el umbral de 10 del Paso 14. El LT medio propio se usa con ≥ 3 recepciones (el umbral de Netstock) [62]. Si no hay suficientes, la variabilidad se toma prestada del proveedor: σ_L,SKU ≈ CV_L,proveedor × E[L]_SKU. Los rangos de confianza "baja < 5, media 5–14, alta ≥ 15" son una propuesta de diseño.

### 4.11 Productos lentos: Poisson o binomial negativa

**En simple.** Cuando se esperan pocas unidades en R + L, la normal deja de servir: admite negativos, es simétrica y da fracciones. El MIT fija el corte en 10 unidades esperadas en el período de riesgo [2]. Distingue dos tipos de A: rápidos y baratos (Q > 1, normal) y lentos y caros (Q = 1, Poisson, stock base).
```
Poisson:            P(X ≤ S) = Σ_{i=0..S} e^(−λ) · λ^i / i!,   λ = DD · (R + L)
S = menor entero con P(X ≤ S) ≥ CSL;   en Excel: POISSON.DIST(S;λ;VERDADERO)
Binomial negativa (si σ² > λ):  p = λ/σ²,  r = λ²/(σ² − λ)
En el motor: scipy.stats.poisson.ppf(CSL, λ) o nbinom.ppf(CSL, r, p)
```
σ² es la varianza de la demanda en L + R [u²]. No conviene usar Excel para la binomial negativa, porque BINOM.NEG.N trunca r a entero [36][160].

**Ejemplos con λ = 1,5:**
- Poisson: S = 3 da 93,4% y S = 4 da 98,1%; la normal daría 3,5.
- Binomial negativa con varianza = 3λ: S = 5 da 94,4% y S = 6 da 96,4%; la normal daría 5,0. La normal subestima la cola.
- Con Z = 0 (clase D), S = 1,5: redondear a 1 da 55,8% y redondear a 2 da 80,9%. En los productos lentos pesa más la regla de redondeo que el z.

frePPLe recomienda Poisson para lo que se vende rara vez y binomial negativa para lo errático [36]. Si se venden varias unidades por transacción, Poisson subestima: hay que usar Poisson compuesta, binomial negativa o la distribución empírica (3.11).

**Fill rate con Poisson (versión corregida).** El denominador es la demanda de **un ciclo** (DD·R), no la del período de riesgo:
```
Pérdida discreta:  L(x_i) = L(x_{i−1}) − (x_i − x_{i−1}) · (1 − F(x_{i−1})),   L(0) = λ_{R+L}
Elegir el menor S con  L_{R+L}(S) ≤ (1 − IFR) · DD · R
Forma exacta:  E[(D_{R+L} − S)+] − E[(D_L − S)+]
```
Si se usa λ_{R+L} como denominador, el faltante permitido se infla en (R + L)/R (×3 con L = 10 y R = 5), el S queda bajo y el fill rate real no llega a la meta. El ejemplo del MIT (0,8 u/semana, R = 1, IFR 90% → E[US] = 0,08 y S = 2, porque L(2) = 0,06) es correcto, pero **solo con L = 0** [2].

### 4.12 Demanda grumosa: pocos pedidos grandes (ejemplo corregido)

Cuando el producto se vende en pocas transacciones grandes, la demanda se describe como "número de pedidos × tamaño de cada pedido": binomial compuesta o Poisson compuesta [68].
```
D_{L+R} = Σ_{j=1..N} X_j      N = número de pedidos en L+R;  X_j = tamaño del pedido j [u]
```
**Ejemplo con la base de tiempo fija** (un pedido de 10 u con probabilidad 20% por mes):
- **Por mes:** P(0 pedidos) = 80%, media 2 u, σ = 4 u. La normal al 90% da S ≈ 7,1 u, que no alcanza para atender completo ningún pedido.
- **Por un intervalo L + R de unos 15 días hábiles con llegadas Poisson:** P(0) ≈ 86% y P(≤ 1) ≈ 99%. La normal habría que recalcularla con μ ≈ 1,36 y σ ≈ 3,3.

Las opciones reales son S = 0 o S = 10. La conclusión se mantiene: la normal da un S que no atiende ningún pedido completo.

Además, con revisión diaria, un pedido grande deja la posición muy por debajo de s antes de que se dispare la compra (undershoot). Por eso conviene pedir "hasta S" y no una Q fija [2]. Regla práctica: si en L + R casi nunca hay más de un pedido, S = el tamaño típico de un pedido (P80–P90 del tamaño de línea), o contra pedido (Paso 6).

### 4.13 Plazos largos y estacionalidad: la regla de la raíz falla

La regla σ·√(L/22) supone días (o meses) independientes. Con un plazo de importación de 120 a 180 días, la estacionalidad y la tendencia hacen que los errores de meses seguidos vayan en la misma dirección, y la raíz subestima el riesgo. Al revés, la σ cruda incluye la estacionalidad predecible y sobreestima el ruido cuando el pronóstico ya la incorpora [5][61].
- **Opción simple:** σ_{L+R} = desviación de las sumas móviles de la demanda en ventanas de L + R días hábiles, calculada directo de la historia.
- **Opción con pronóstico (posterior):** σ_{L+R} = RMSE de (demanda real acumulada en L + R − pronóstico acumulado hecho al inicio de la ventana).

En la etapa 1 al menos hay que marcar estos casos (Paso 14).

### 4.14 Otras distribuciones y bootstrap (posterior)

- **Gamma**, para volumen medio con CV alto. No admite negativos, tiene cola a la derecha y se ajusta con la media y la σ. Una nota de IBM Research advierte que suponer normal con CV alto sesga el SS [69]. Un informe DTIC encontró que los plazos se ajustan bien a lognormal, gamma o Weibull [69]. La regla "usar gamma si el CV de la demanda en el plazo supera 0,5", atribuida a Silver-Pyke-Peterson, está sin verificar.
  ```
  α = μ²/σ²   θ = σ²/μ   S = INV.GAMMA(CSL; α; θ)   SS = S − μ
  ```
- **Bootstrap empírico.** Se arman miles de ventanas de L + R sorteando días (y plazos) de la historia, y se toma el percentil CSL. Necesita historia larga y no genera valores que nunca ocurrieron. La versión de Willemain y coautores fue patentada y recibió críticas metodológicas (Gardner y Koehler 2005). Con demanda muy intermitente y plazos cortos, el enfoque paramétrico le gana (Hasni et al. 2019) [70]. Su mejor uso en Abasto es como **backtest** para mostrarle a la pyme cuántos quiebres y cuánto stock habría tenido.

### 4.15 Costo de mantener inventario (h)

**En simple.** Tener una unidad un año en bodega cuesta un porcentaje de su valor: capital, bodega, seguros y riesgo (obsolescencia, mermas, daños) [72][71].
```
h [%/año] = r_capital + h_almacenaje + h_servicio + h_riesgo
h_marginal = r_capital + h_servicio + h_riesgo  (+ h_almacenaje solo si se libera espacio)
Costo de mantener 1 unidad por un tiempo t = v · h · t     [CLP], t en años
```
- r_capital: la tasa real de financiamiento de la pyme (línea de crédito, factoring) o su costo de oportunidad.
- h_almacenaje = (arriendo + servicios + personal de bodega) / inventario promedio.
- h_servicio = (seguros + impuestos ligados al stock) / inventario promedio.
- h_riesgo = (mermas + castigos + rebajas por obsolescencia del último año) / inventario promedio.

**Valores de referencia:**
- El 20–30% (o 25%) es una convención de libros de texto. Se atribuye a benchmarks de APQC e ISM (sin verificar); otras fuentes comerciales dan 18–35% [71]. Lambert y Mentzer (1979) ya advertían que se citaba sin recalcular, con estimaciones entre ~12% y 55% (sin verificar) [72].
- El Banco Central informó una tasa promedio de créditos comerciales de 8,6% a noviembre de 2025 (citado por Emol; sin verificar) [73]. Ese promedio lo dominan las grandes empresas; las pymes pagan bastante más.
- El almacenaje es casi fijo: bajar el stock un 10% no baja el arriendo si no se libera espacio. Por eso **el ahorro se calcula con h_marginal**.
- El riesgo varía por familia: en repuestos hay cambios de modelo, en ferretería óxido y embalaje. Se sube h para lo que se vuelve obsoleto.
- **Valor por defecto en Abasto:** 25%, marcado como "estimado", con sensibilidad a 15% y 35%.

---

## 5. Segmentación

### 5.1 Tres ejes distintos, no una sola letra

El "ABC" del motor (meses con venta en los últimos 3, 6 y 12) **no es el ABC clásico**. Mide la frecuencia de venta, como un FSN [74][77]. Cada eje responde una pregunta distinta, y si se juntan en una sola letra se pierden decisiones:

| Eje | Pregunta que responde | Cálculo |
|---|---|---|
| Frecuencia (clase actual) | ¿Conviene tener stock aquí, centralizarlo o no comprarlo? | m3, m6, m12 (se mantiene la regla actual) |
| Valor (ABC clásico) | ¿Cuánta atención y cuánto capital merece? | VA_i = D_i × v_i, cortes acumulados |
| Patrón de demanda | ¿Qué método y qué distribución? | ADI y CV² (3.6) |

Por ejemplo, un repuesto caro que se vende todos los meses y una golilla barata que también se vende todos los meses quedan ambos como "A" de frecuencia, pero merecen políticas de capital y de servicio distintas. **Recomendación:** en la interfaz y en Abastin, llamar a la clase actual "clase de frecuencia". Así, cuando un dueño diga "mis productos A", Abastin puede preguntarle a cuál A se refiere [75].

Regla de frecuencia actual (se mantiene):
```
Clase F_A si m6 ≥ 5;  F_B si m6 = 4;  F_C si (m6 = 3 y m3 ≥ 2) o m12 > 6;  F_D en otro caso
```
Aquí m3, m6 y m12 son los meses con venta > 0 en los últimos 3, 6 y 12 meses. Con el ajuste por censura: m6_aj (3.2).

### 5.2 ABC por valor

```
v_i = c_i × Σ_{t=1..12} q_{i,t}                [CLP/año]
P_k = Σ_{i≤k} v_i / Σ_todos v_i                (productos ordenados de mayor a menor v_i)
A si P_k ≤ 0,80 (incluye al que cruza el umbral);  B si P_k ≤ 0,95;  C el resto
```
- c_i: costo unitario de reposición sin IVA [CLP/u]. q_{i,t}: unidades vendidas en el mes t.
- No hay umbrales universales. Lo típico es 70–80 / 90–95, y GMDH Streamline usa 70/20/10 por defecto [78][74]. Como referencia: A ≈ 20% de los ítems y 80% del valor, B ≈ 30% y 15%, C ≈ 50% y 5% [2].
- **El criterio cambia el resultado.** Por costo de venta se mide el capital inmovilizado; por margen, el aporte; por unidades, el volumen físico (bodega y fletes); por número de líneas o boletas (hits), cuántas veces un cliente lo pide, que es lo que más pesa en la percepción de servicio en ferreterías y repuestos [78].
- **Para Abasto:** por costo sin IVA por defecto, con margen y hits como alternativas. Se calcula a nivel de red para la compra y por sucursal para mostrar.
- Supuestos: los últimos 12 meses representan el año que viene, el costo es el vigente y la venta no está censurada por quiebres largos.

### 5.3 XYZ: por qué no se agrega

XYZ clasifica por el coeficiente de variación de la demanda por período. Una referencia académica usa X < 0,5, Y entre 0,5 y 1 y Z > 1 (Sommerer 1998) [76]. Lokad muestra cortes de 10% y 25%, válidos solo para series muy agregadas [75]. Los umbrales dependen mucho del período (semanal da CV mucho más altos que mensual), y la estacionalidad infla el CV: un producto de temporada puede salir Z aunque sea muy predecible [75][76].

En ferretería y repuestos, muchos productos tienen meses en cero, y con ceros el CV pierde sentido. **ADI/CV² ya cubre lo que aporta XYZ**, así que la etapa 1 no agrega XYZ.

### 5.4 FSN y stock sin movimiento

Los cortes de FSN varían según la fuente [77]:
- Por rotación: F > 3 vueltas al año, S entre 1 y 3, N < 1.
- Por salidas en una ventana.
- Por días desde la última venta: F si vendió en los últimos 30 días, S entre 1 y 3 meses, N sin venta en 6 meses o más.
- Por fracción de períodos con movimiento: F ≥ 50%, S entre 10% y 49%, N < 10%.

**Para Abasto:**
```
DUV_{i,j} = hoy − fecha de la última venta    [días]
N (sin movimiento) si DUV ≥ 180 días con stock > 0 todo el período (no es un quiebre)
Stock muerto valorizado = Σ stock_{i,j} × c_i    [CLP]
```
- Tramos de 180, 270 y 360 o más días (sección 8.7).
- Un producto puede estar muerto en una sucursal y vivo en otra. Ese es el candidato ideal para un traspaso antes de comprar [127].
- Supuesto: la falta de venta no se debe a un quiebre. Si el stock estaba en 0, el producto no estaba disponible y no se marca como N.
- Los estacionales fuera de temporada quedan exentos (Paso 3).

### 5.5 La matriz de segmentos: pocas políticas, no muchas celdas

Cruzar ABC con XYZ da 9 celdas, y las fuentes sugieren una política por celda. Es una convención de práctica, no un estándar (confianza baja) [76]. Ejemplos:
- AX y BX: reposición automática con SS bajo.
- AZ: no automatizar a ciegas.
- CX: mín-máx o dos cajas con lotes grandes.
- CZ: centralizar, contra pedido o no tener stock, salvo que sea crítico.

Lokad critica la matriz: los cortes son arbitrarios, los productos cambian de celda y cada celda tiende a generar su propia burocracia [75].

**Para Abasto:** los 27 clusters del motor secundario (Frecuencia × Piezas × Valor) son demasiados para que una pyme los administre. Se mapean a los 4 modos del catálogo (2.3) mediante el árbol de 2.10, y al usuario se le muestra la **política**, no la celda. La prioridad de asignación es la de 2.9.

### 5.6 La bandera "crítico"

Un solo criterio de valor deja pasar productos de poco valor pero críticos: productos gancho, repuestos cuya falta hace que el cliente se vaya a la competencia, insumos que detienen una venta mayor. Streamline permite un segundo criterio, y Teunter et al. incorporan la criticidad mediante el costo de quiebre [78][29]. **Para una pyme, lo práctico** es usar la frecuencia y el valor como ejes automáticos, más una bandera "crítico / debe estar siempre" que marca el dueño. Esa bandera fuerza un piso aunque la frecuencia diga "no comprar" (Paso 11). Más adelante se puede usar un puntaje ponderado opcional:
```
P_i = w1·z(v_i) + w2·z(f_i) + w3·z(LT_i) + w4·crítico_i      (z = percentil 0–1; Σw = 1)
```
Los pesos los fija el negocio; no hay un óptimo universal.

### 5.7 Clasificar al nivel correcto, con estabilidad y sin censura

- **Nivel.** Un producto puede ser A en la empresa y D en una sucursal chica. Dónde tener stock se decide con la frecuencia por sucursal; la compra y la atención de capital, con el valor a nivel de red.
- **Histéresis.** La clasificación es inestable: cambia con solo mover el horizonte [75]. Se recalcula cada mes, pero un cambio de clase se aplica solo si se repite en 2 cálculos seguidos.
- **Censura.** Un mes con ≥ 70% de los días en quiebre se excluye del conteo de meses con venta y del cálculo de σ. Es el umbral único; la investigación de segmentación proponía 80%. Si no se excluye, un producto que estuvo sin stock parece lento y se deja de comprar, lo que confirma la caída: una profecía autocumplida [75][78].
- **Compras únicas grandes** (un proyecto, un cliente puntual): inflan el valor anual y se marcan (3.9).

---

## 6. Multisucursal: bodega central, reparto y traslados

### 6.1 Push o pull: un esquema híbrido

**En simple.** Si cada sucursal pide a la central por su cuenta, la primera que pide se lleva todo, hay acaparamiento y la central ve pedidos grumosos. La clase del MIT (ESD.260) lo dice explícito: con control descentralizado, la lógica de lote y punto de pedido en cada nivel crea y amplifica una demanda grumosa hacia la central, distribuye mal el stock disponible y obliga a usar grandes stocks de seguridad, urgencias y redistribución [3]. La misma clase separa el **control** (centralizado o descentralizado) de la **información** (global o local).

**Para Abasto, un híbrido.** La necesidad de cada sucursal se calcula con su propia demanda y su propio nivel objetivo (lógica pull), pero la decisión y el reparto son centrales, con la vista de toda la red (lógica push).
```
N_j = máx(0, S_j − IP_j)          S_j = DD_j · (LT_tras_j + R_tras_j) + SS_j
```
- N_j: necesidad de la sucursal j [u].
- LT_tras_j: días hábiles de traslado desde la central; R_tras_j: días entre despachos programados a j.
- IP_j: stock + tránsito hacia j [u].

La central suma las N_j como demanda dependiente. **No** usa como demanda propia la historia de sus "salidas por traslado" [3][82].

### 6.2 DRP: la demanda de la central sale de los traspasos planificados

DRP aplica la lógica de MRP a la red de distribución: requerimientos brutos, recepciones programadas, stock proyectado, requerimiento neto y orden planificada desfasada por el plazo. No decide el lote ni el stock de seguridad (ambos son datos de entrada) y no considera costos [3][82]. Business Central lo implementa con SKU de reposición "Transferencia" desde otro local: primero planifica los locales del extremo y después la central, tratando las transferencias como demanda dependiente [8]. Si la central también vende (bodega con mesón, muy común en Chile), su venta propia se suma aparte. Streamline distingue el caso "CD con venta" [78].
```
RB_t  = Σ_j TP_{j,t} + D_CD,t                         requerimiento bruto [u]
PAB_t = PAB_{t−1} + RP_t + ROP_t − RB_t               stock proyectado [u]
RN_t  = máx(0, SS_CD − (PAB_{t−1} + RP_t − RB_t))     requerimiento neto [u]
```
- TP_{j,t}: traspaso planificado que debe salir en t para llegar a tiempo a j.
- RP_t: OC abiertas que llegan en t; ROP_t: recepciones de órdenes planificadas.
- La orden se recibe en t por RN_t, redondeada a MOQ o múltiplo, y se libera en t − LT_prov.

En la etapa 1 basta la versión de un solo período (lo que hay que comprar hoy). La versión con horizonte sirve para los importados (7.15).

### 6.3 Plazo de la sucursal y stock de seguridad en dos niveles

Si una sucursal se abastece desde la central, su plazo real es el del traslado (1 a 3 días) más el intervalo entre despachos, **no** los 30 o 180 días del proveedor. Usar el plazo del proveedor en cada sucursal duplica el colchón: guarda la sucursal y guarda también la central [3][8][78].
```
SS_suc_j = z_j · σ_j · √((LT_tras_j + R_tras_j) / H)
SS_CD    = z_CD · σ_red · √((LT_prov + R_CD) / H),     σ_red = √(Σ_j σ_j² + σ_CD²)
s_j      = DD_j · LT_tras_j + SS_suc_j
```
- σ_j: desviación mensual de la sucursal j [u/mes]; σ_CD: desviación de la venta propia de la central.
- Supuestos: demanda normal e independiente entre sucursales, plazo de traslado constante y una central que casi siempre tiene stock.
- Si la central quiebra seguido, el plazo efectivo de la sucursal se alarga y su colchón queda corto. Por eso la central lleva un servicio alto para A/B (97% por defecto; 95–98% en la investigación).
- La optimización exacta de dónde poner el SS en varios niveles queda para después.

**Posible error en el prototipo (sin verificar).** Según `motor-calculo.md` §3.3, puntos 5 y 6, en la fila del CD de un producto importado abastece_cd = "Sí", y con abastece_cd = "Sí" el lt_efectivo pasa a ser lt_cd_a_sucursal_dias. Tal como está escrito, el nivel y el SS de la central para un importado protegerían solo 1 o 2 días más CO, en vez del plazo de importación. Hay que verificarlo en `B:motor/lead_time.py:203-226`. Si se confirma, es grave. En el SaaS, la regla de "quién abastece a quién" tiene que distinguir la fila que compra al proveedor de la fila que recibe el traslado.

### 6.4 Compra de la central por escalón

El "stock de escalón" de la central es su propio stock más todo lo que está aguas abajo: en tránsito a las sucursales y en las sucursales mismas (Clark y Scarf, 1960) [79]. La compra al proveedor se decide comparando esa posición con un objetivo que cubra el plazo total. Así no se compra cuando las sucursales están llenas y no se cuenta dos veces el tránsito.
```
IP_esc = S_CD + OC_CD + T_CD→suc + Σ_j (S_j + T_otros→j) − B
S*_esc = DD_red · (LT_prov + R_CD + LT_tras + R_tras) + SS_red
SS_red = z · σ_red · √((LT_prov + R_CD + LT_tras + R_tras) / H)
Compra CD = máx(0, S*_esc − IP_esc), redondeada a MOQ o múltiplo
```
- Todos los stocks se suman con los negativos en 0. DD_red = Σ_j DD_j + DD_CD.
- B: pedidos de clientes pendientes [u].
- Supuestos: el producto se abastece vía central (las compras directas a sucursal van aparte), demanda estacionaria y stock razonablemente balanceado.
- El orden de neteo propuesto para cada sucursal está bien, pero **la compra de la central debe salir del escalón y no de la suma de faltantes que quedan después del neteo**. Si no, la central nunca repone su propio colchón.
- **Limitación:** el escalón suma todo, así que puede decir "no compres" mientras una sucursal está quebrada y otra tiene exceso. Ese desbalance se resuelve con reparto y traspasos, no con compra [79][3].

### 6.5 Reparto justo cuando a la central no le alcanza

Si se reparte por orden de llegada (lo que hacen por defecto muchas herramientas, como el modo heurístico de frePPLe), la primera sucursal se lleva todo [37]. Reglas documentadas:

| Regla | Ejemplo |
|---|---|
| (A) Proporcional a la demanda (SAP regla A, frePPLe) | Con 1.500 disponibles y demandas de 1.000 y 2.000, se asignan 500 y 1.000 [80][37] |
| (B) Igualar el porcentaje del stock objetivo (SAP regla B) | Stocks 200/600, objetivos 800/1.500 y 1.200 disponibles: se asignan 496 y 704, y ambas quedan al 87% [80] |
| (C) Cuota fija | 60/40 |
| (D) Prioridad | Se llena primero la prioritaria. Infor M3 combina prioridad con reparto proporcional dentro de cada nivel [81] |

**Por defecto en Abasto: igualar días de cobertura**, que equivale a la regla B y es fácil de explicar ("todas las sucursales quedan con stock para el mismo número de días"). Se agrega prioridad opcional por sucursal o por producto crítico.
```
Si Σ N_j ≤ A_disp:  x_j = N_j
Si no: buscar T (por bisección) tal que Σ_j mín(N_j, máx(0, T·d_j − IP_j)) = A_disp
       x_j = mín(N_j, máx(0, T·d_j − IP_j))
Redondear a unidad de empaque por el método de mayores restos sin superar A_disp
```
- A_disp: lo disponible en la central para repartir, descontada la reserva para su venta propia y su SS si corresponde [u].
- d_j: demanda diaria de la sucursal j; T: días de cobertura común.
- Supuestos: d_j confiable y mismo valor por unidad en todas las sucursales. Si hay diferencias de margen, se usa prioridad.

Es una decisión diaria en las pymes con central, que hoy se resuelve por quién llama primero. Las ERP de pymes no la traen, así que es un diferenciador [11][8].

### 6.6 Centralizar productos lentos: la agrupación de riesgo

**En simple.** Juntar en un solo lugar demandas que no están perfectamente correlacionadas reduce la variabilidad total y, con ella, el SS necesario para el mismo servicio [83].
```
σ_C = √(Σ_j σ_j² + 2 · Σ_{j<k} ρ_jk · σ_j · σ_k)            [u/mes]
SS_desc = Σ_j z · σ_j · √(L_j / H)        SS_C = z · σ_C · √(L_C / H)
Con sucursales idénticas e independientes (ρ = 0):  SS_C = SS_desc / √n
Ahorro = (SS_desc − SS_C) · c_i    [CLP]
```
- ρ_jk: correlación entre sucursales (−1 a 1). L incluye el plazo más el ciclo [días hábiles].
- Con 9 sucursales idénticas, el SS centralizado queda en un tercio (Maister 1976) [83].
- Si las demandas están positivamente correlacionadas (misma ciudad, misma temporada), el beneficio baja, y la ley falla en algunos casos, por ejemplo con reposición en camiones completos [83].
- Los más beneficiados son los productos lentos, intermitentes y caros. La regla "C/D se centralizan" va en la dirección correcta. El costo es que el cliente espera el traslado, por eso se pregunta si acepta esperar 24 a 48 horas y se marcan los críticos (Paso 12).

### 6.7 Traspasos entre sucursales: con regla de exceso y de costo

La revisión de Paterson, Kiesmüller, Teunter y Glazebrook (2011) distingue el traspaso **reactivo** (de emergencia, cuando una sucursal no puede atender) del **proactivo** (rebalanceo en fechas fijas) [84]. Streamline hace el rebalanceo así: el disponible para traspasar es el exceso mínimo esperado durante el plazo más el ciclo; los mayores quiebres se atienden primero; se puede limitar por regiones. **No considera el flete** [78], y eso es justo lo que la pyme necesita: no mover 3 unidades de $2.000 en un flete de $30.000. Netstock no propone traspasos con ubicaciones a las que el usuario no tiene acceso [127].
```
Exceso del origen i:      E_i = máx(0, IP_i − S_i)
Necesidad del destino j:  N_j = máx(0, S_j − IP_j),  solo si IP_j ≤ s_j
q = mín(E_i, N_j), redondeado a empaque
C_tras = C_fijo + c_var · q      [CLP]
(a) Reactivo conviene si:   C_tras < m_j · mín(q, d_j · L_rep) · p_perd
(b) Proactivo conviene si:  C_tras < c_i · q · h · (t_i / H_año) + riesgo de obsolescencia,   t_i = E_i / d_i  [días hábiles]
```
- m_j: margen unitario [CLP/u]. L_rep: días hasta la próxima reposición normal. p_perd: probabilidad de que el cliente no espere.
- En la fórmula (b) se usa H_año porque t_i está en días hábiles (la base unificada).
- Si el traspaso viaja en una ruta programada que ya sale, su costo marginal es casi cero.
- Nunca se deja el origen bajo su punto de pedido ("desvestir un santo para vestir otro").
- Se respetan los permisos por sucursal y las zonas, y se generan **borradores de traslado**, no solo texto.

### 6.8 Orden de neteo y regla única de abastecimiento

Orden de neteo por sucursal: stock propio → en tránsito → central → excedente real de otras sucursales → compra. Es el estándar del mercado, y Netstock propone "mover excedente desde otra ubicación" tanto ante quiebres potenciales como reales [127]. La regla única de abastecimiento (directo, vía central o contra pedido) se aplica con el Paso 12 y define qué plazo usa la fórmula. El tipo de reposición (compra o transferencia) se configura por producto × sucursal, como en Zoho Inventory [126].

### 6.9 Qué hace hoy el prototipo con la red (precisado por la verificación)

- **Clase C local.** No compra directo, no queda marcada como abastecida por el CD y su demanda no entra en la serie de compra del CD (la consolidación suma solo las sucursales de clase local D). **Sí puede recibir** un sugerido de traslado si al CD le sobra stock después de atender a las sucursales de mayor prioridad, porque la elegibilidad usa "clase local C o D + agregada A/B". En la práctica queda subatendida, pero no totalmente fuera de la red (`motor-calculo.md` §3.2, §3.7 y §5.4 punto 1).
- **Stock del CD.** No se netea y la compra neta nunca difiere de la sugerida (§5.4, puntos 2 y 4).
- **Traslado lateral.** Hoy es solo informativo (§3.7 y §5.3).

---

## 7. Compras y proveedores

### 7.1 Ciclo de vida de la orden de compra

**Flujo mínimo** [85][13]:
```
Sugerencia → Borrador → (Aprobada) → Enviada → Confirmada → Recepción parcial → Cerrada | Cerrada con faltante | Anulada
```
| Estado | ¿Cuenta como tránsito? | Efecto |
|---|---|---|
| Borrador | No | Marca el producto "ya en borrador" para que no se sugiera dos veces |
| Aprobada (opcional, por monto o usuario) | No, salvo que se envíe | En D365 la OC genera transacciones al aprobarse, y los controles de presupuesto ocurren al confirmar [85] |
| Enviada / Confirmada | Sí, por el saldo | Arranca el reloj del plazo. La confirmación guarda la cantidad y la fecha comprometidas, base del OTIF |
| Recepción parcial | Sí, por el saldo | Se pregunta si el resto queda como backorder o se cierra (Odoo) [13] |
| Cerrada con faltante / Anulada | No | Solo se cancela el saldo no recibido |

Reglas adicionales:
- Si se cambia una OC ya aprobada o confirmada, vuelve a borrador y puede requerir reaprobación (D365) [85].
- Tolerancias de sobre y subentrega (por ejemplo ±10% en productos que llegan por peso o granel) permiten cerrar sin administrar backorders mínimos [85]:
  ```
  Saldo_línea = q_pedida − Σ q_recibida − q_cancelada
  Cierre automático si Σ q_recibida ≥ (1 − tol_inf) · q_pedida      (tol_inf p. ej. 0,05)
  ```
- **Atrasada** si hoy > fecha esperada + máx(3; 0,2 × LT) y Saldo_línea > 0 (umbral único). Fecha esperada = fecha de envío + LT típico, o la fecha confirmada por el proveedor si existe [13].

### 7.2 Tránsito explícito por línea, no ventanas fijas de 30/180 días

Las ventanas fijas son un parche para datos sucios, y generan dos errores opuestos [62][13]:
- Saldos que nunca llegarán siguen contando hasta que vence la ventana. Es stock fantasma que causa quiebres y es la causa número uno de "el sistema no me sugiere comprar" [62][142].
- OC reales que se atrasan más allá de la ventana dejan de contar y provocan doble compra.

**Cambio:** cada línea tiene estado, saldo y fecha esperada. Cuando pasa la gracia, queda "Atrasada" y Abastin pide confirmar con el proveedor o cerrar el saldo; **nunca vence en silencio**. La ventana fija queda solo como respaldo, con alerta, para las OC importadas del Excel sin estado. Una línea atrasada y abierta cuenta como observación censurada para medir el plazo (4.8).

### 7.3 El plan gratis no trae OC: cómo evitar la doble compra

Sin OC no hay tránsito: al día siguiente de comprar, el motor vuelve a sugerir lo mismo hasta que llega la mercadería, y además no se puede medir el plazo. Soluciones:
1. Las OC se crean como borradores en Abasto y el usuario las marca "enviadas".
2. Las recepciones las marca el usuario o se infieren de los saltos de stock, y Abastin las confirma:
   ```
   R̂(d) = máx(0, S_cierre(d) − S_cierre(d−1) + V(d))
   ```
   El resultado se cruza con las OC abiertas, lo que además permite estimar el plazo [115].
3. Plantilla opcional para cargar las OC abiertas que se hicieron fuera de Abasto.

### 7.4 Calendario de pedidos del proveedor

Ver 2.4. En configuración, por proveedor y por ruta CD → sucursal: días de toma de pedido (o "cada N días hábiles"), días de reparto y hora de corte. R_t = días hábiles hasta la próxima oportunidad de pedido. L_t puede cambiar según el día en que se pide (fines de semana, hora de corte: si se pide después del corte, L_t + 1) [86][87]. Si no se sabe, R = 5 por defecto.

### 7.5 Monto mínimo o flete gratis: cada cuánto conviene pedir

**En simple.** Si el proveedor exige un monto mínimo por pedido, la frecuencia natural sale de dividir lo que le compras al año por ese mínimo. Infor SX.e lo llama "ciclo de revisión" de la línea del proveedor y sugiere recalcularlo cada trimestre [28].
```
R_mín = H_año · M / C_anual        [días hábiles]      (versión corregida: no mezclar 365 con días hábiles)
R_efectivo = máx(R_calendario, R_mín), redondeado al siguiente día de pedido
```
- M: monto mínimo o umbral de flete gratis [CLP/pedido]. C_anual: compras anuales al proveedor, a costo [CLP/año].
- Ejemplo: C_anual = $36.000.000 y M = $1.500.000 dan 24 pedidos al año, o sea R_mín ≈ 264/24 = 11 días hábiles (≈ 15 días corridos).
- Supuesto: demanda del proveedor relativamente estable y todos sus productos pedidos juntos.
- Oracle Retail controla los mínimos a tres niveles (por OC, por local y por producto) y, según el proveedor, deja en borrador o elimina lo que no cumple [87]. En Abasto se hace la versión transparente: **nunca borrar en silencio**, sino mostrar "faltan $X para el mínimo" y proponer opciones.

### 7.6 Completar el monto mínimo sin comprar cualquier cosa

**Política can-order (s, c, S) de Balintfy.** Cada producto tiene tres niveles: s ("debo pedir"), c ("puedo pedir", con s < c < S) y S ("hasta"). Cuando un producto cae a s o menos se dispara la orden, y en esa misma orden entran todos los del proveedor que estén en c o menos, llevados hasta S [22].
- Con demanda irregular, la can-order fue hasta 15% más barata que la periódica (Johansen y Melchiors 2003) [24].
- Cuando el costo fijo por pedido es grande, una política periódica simple suele ganarle (Atkins e Iyogun 1988; sin verificar, la página del editor no abrió) [23].
- Federgruen y otros (1984) reportaron ahorros de hasta cerca de 20% frente a pedir cada producto por separado (sin verificar). Silver (1974) propuso calcularla descomponiéndola en problemas de un producto [25].
- Ninguna política domina siempre.

**Lo que hace el software:**
- **Netstock "top-up"** agrega productos que están bajo su nivel S, pero que aún no llegan a su punto de pedido, hasta S. Advierte que el MOQ y los múltiplos pueden agrandar un top-up chico y que los top-up frecuentes rompen el ritmo de pedidos. Netstock **no** maneja el monto mínimo automáticamente [26].
- **Logio** completa el mínimo adelantando pedidos futuros, ordenados por puntaje y limitados por un horizonte máximo [27].
- **Infor ("line point")** incluye los productos bajo LP_i = OP_i + DD_i · R_proveedor, pidiendo hasta LP_i. Si lo que de verdad gatilla es menos del 50% del monto objetivo, no compra la línea completa [28].
- **Oracle** "escala" la OC hasta cumplir las restricciones, con tolerancia y un máximo de iteraciones [87].
- Zhou, Katehakis y Zhao (2009) mostraron que una heurística (s, t, S) queda muy cerca de la óptima con flete fijo bajo un umbral [88].

**Algoritmo para Abasto:**
1. Armar las líneas obligadas (IP ≤ s, o día de pedido en (R,S)).
2. Si V < M, la brecha es G = M − V. Los candidatos son productos regulares A/B con IP < S (o IP ≤ c_i = s_i + DD_i·H_adel, con H_adel = horizonte de adelanto, por ejemplo un ciclo del proveedor). Se ordenan por cobertura IP_i/DD_i de menor a mayor. Quedan fuera los C/D, los estacionales fuera de temporada y los de vida útil corta. Tope: (IP_i + Δ_i)/DD_i ≤ L + 2R. Se respetan MOQ y múltiplos.
3. Prueba de costo (aproximación propia, con base de tiempo corregida):
   ```
   c_i ≈ v_i · Δ_i · (h / H_año) · máx(R, Δ_i / DD_i)      [CLP]
   Aceptar el relleno solo si Σ c_i < F (flete o recargo ahorrado)
   ```
   Δ_i son las unidades adelantadas. R y Δ_i/DD_i están en días hábiles. Por ejemplo, una línea de crédito al 1,5% mensual ya aporta cerca de 0,18 al año a h. Supuestos: lo adelantado reduce el pedido siguiente y la demanda es estable.
4. Si no se alcanza el mínimo y ninguna obligada quiebra antes del próximo día de pedido, se sugiere esperar. Si no, se muestran las opciones (pagar el flete o asumir el recargo) con su costo y su código de motivo.

### 7.7 MOQ, cajas y múltiplos: la regla de redondeo

**En simple.** Después de calcular la cantidad hay que llevarla a lo que el proveedor vende: un mínimo, un múltiplo (caja, display, pallet) o ambos. Redondear siempre hacia arriba en productos lentos deja en promedio cerca de media caja de stock permanente por SKU [19][90].

**Conversión primero.** El error de datos más común es tener el MOQ o la caja en unidad de compra (caja de 12) y el stock en unidad de venta. Se necesita un factor por producto × proveedor, versionado por fecha [12][143]:
```
Q_bruta = S − IP                    [u base];  si Q_bruta ≤ 0 → Q = 0
Q_compra = techo(Q_bruta / f)       [unidades de compra]
```

**Regla de redondeo** (corregida: la versión preliminar decía "A hacia arriba" y a la vez "u = 0,2 para A"):

| Clase | Regla |
|---|---|
| A y críticos | Siempre hacia arriba (u = 0): q = máx(MOQ, m · ⌈Q_bruta / m⌉) |
| C/D y lentos | Al múltiplo más cercano con umbral u = 0,5: n = ⌊Q_bruta/m⌋, resto = Q_bruta − n·m; se sube a (n+1)·m si resto ≥ u·m, si no se baja a n·m. **Nunca se baja si IP + q < s** |
| B | Umbral u configurable entre ambos extremos, con la misma condición IP + q ≥ s |

En todos los casos: si 0 < S − IP < MOQ, se pide el MOQ, o se espera si IP > s; q_final = máx(q, MOQ).

**Cómo lo hacen otros:**
- **SAP** usa perfiles de redondeo por niveles. Con cajas de 5 y pallets de 40 (umbrales 2 y 32): pedir 31 da 35, pedir 33 da 40 y pedir 41 da 45. Recomienda que el mínimo y el máximo de lote sean múltiplos del valor de redondeo [89].
- **Odoo** redondea hacia abajo para no pasar el máximo: 13 queda en 12 [9].
- **Netstock** redondea hacia arriba a la caja completa (comportamiento exacto sin verificar) [26].
- **Lokad** advierte que redondear siempre hacia arriba sin medir el riesgo de exceso es el error típico [19].

**Efecto:** redondear a cajas de m agrega en promedio unas (m − 1)/2 unidades de stock. En (R, nQ), la posición queda aproximadamente uniforme entre S y S + m − 1 [90].

### 7.8 MOQ grande frente a la demanda

Cuando el MOQ equivale a muchos meses de venta, redondear deja de ser un detalle y pasa a ser una decisión [19]:
```
Cobertura_MOQ = MOQ / DD                                  [días hábiles]
Costo de mantener el MOQ ≈ v · h · (MOQ/2) · (MOQ/D)      [CLP]
Alerta MOQ_EXCESIVO si Cobertura_MOQ > 90 días hábiles o supera la vida útil
```
**Opciones:**
1. Comprar el MOQ, si es A/B estable y no vence.
2. Comprarlo centralizado para toda la red (en el plan pagado, la central suma la demanda y baja la cobertura).
3. Negociar o comprar a un mayorista que venda por unidad.
4. Contra pedido o dejar de trabajarlo.

Lokad distingue MOQ simples, complejos (unidades, monto y total a la vez) y "blandos" (autoimpuestos porque el equipo no da abasto con pedidos chicos), y recomienda equilibrar servicio con costo de stock muerto [19]. La política óptima con MOQ es demasiado compleja (Zhao y Katehakis 2006). Una heurística (s, t) queda cerca del óptimo (Zhou, Zhao y Katehakis 2007) [20], y una periódica (R, S, Qmin) es calculable en planilla (Kiesmüller, de Kok y Dabia 2011) [18].

### 7.9 Descuentos por volumen

Hay dos tipos. En el de **todas las unidades**, al pasar el tramo todo el pedido baja de precio. En el **incremental**, solo las unidades sobre el corte [15][95].

**Algoritmo para descuento a todas las unidades:**
```
G_j(Q) = v_j · D + A · D / Q + h · v_j · Q / 2      [CLP/año]       EOQ_j = √(2·A·D / (h·v_j))
Tramo j con rango [b_j, b_{j+1}):
  Q_j* = EOQ_j si b_j ≤ EOQ_j < b_{j+1};   Q_j* = b_j si EOQ_j < b_j;   se descarta si EOQ_j ≥ b_{j+1}
Elegir el j con menor G_j(Q_j*)
```
v_j es el precio del tramo j [CLP/u]. El ganador no siempre es el descuento más profundo. Con descuento incremental, el óptimo nunca cae justo en un umbral y se usa un EOQ modificado (Snyder y Shen, implementado en stockpyl) [95].

**Regla rápida** para pasar de un lote Q1 a Q2 con descuento d [fracción] [15]:
```
Aceptar si  d · v · D + A · (D/Q1 − D/Q2)  >  h · v · (Q2 − Q1) / 2
```
**Ejemplo para la pyme.** Un 3% de descuento por comprar 6 meses de una vez en lugar de 1 mes, con h = 25%, agrega en promedio 2,5 meses de venta en bodega, lo que cuesta cerca de 5% del valor anual comprado. No conviene, salvo que el ahorro en órdenes sea grande [15]. Si hay riesgo de obsolescencia, se sube h.

### 7.10 Compra anticipada ante un alza anunciada o una oferta puntual

Conviene comprar más de lo normal, pero hasta un límite: cada unidad extra ahorra la diferencia de precio, pero cuesta mantenerla hasta que se venda. Oracle Retail tiene un proceso de "investment buy" que considera ofertas, cambios futuros de costo, pronóstico y costo de mantener [87]. Las fórmulas siguientes se derivaron del modelo EOQ y coinciden con la "oportunidad especial de compra" de los textos (tradición de Naddor y Tersine), pero **no se verificaron textualmente en un libro** [158][95]:
```
Alza anunciada k:   Q_esp = k·D / (p·h) + ((p + k)/p) · EOQ_nuevo − IP,    EOQ_nuevo = √(2·A·D / ((p + k)·h))
Descuento puntual d: Q_esp = d·D / ((v − d)·h) + v · EOQ / (v − d)
```
- p: costo actual [CLP/u]; k: alza [CLP/u]; d: descuento [CLP/u]; v: precio normal [CLP/u].
- La cobertura extra que conviene es **k/(p·h) años**. Con un alza de 5% y h = 25% son 0,2 años: unos 73 días corridos, o ≈ 53 días hábiles con H_año = 264.
- Supuestos: alza permanente, demanda constante, sin vencimiento ni obsolescencia y sin límite de caja o espacio. En la práctica se acota por caja, bodega, vida útil y una cobertura máxima de 3 a 6 meses, y se aplica solo a productos A/B estables.

### 7.11 Priorizar cuando no alcanza la caja

Recortar el mismo porcentaje a todo es el peor camino: se quiebran los productos importantes y se compra igual lo que no urge. Funciona mejor el análisis marginal: ordenar las líneas por el daño que evitan por cada peso y comprar en ese orden. Una tesis de la Naval Postgraduate School (1988) concluye que no es estrictamente óptimo, pero queda muy cerca y es mucho más eficiente que la programación dinámica. Un trabajo de 2023 sobre el newsvendor multiproducto con presupuesto llega a una política del mismo tipo [93].
```
Cob_i      = (OH_i + OO_i que llega antes de L_i) / DD_i        [días hábiles]
DíasRiesgo = máx(0, L_i + R_i − Cob_i)
MR_i       = DD_i · DíasRiesgo_i · margen_unitario_i           [CLP]  (margen en riesgo)
C_i        = v_i · Q_i                                          [CLP]
Ratio_i    = MR_i / C_i  →  primero los críticos; luego de mayor a menor ratio, mientras Σ C_i ≤ B
```
- B es el presupuesto [CLP].
- Las líneas de prioridad baja se pueden comprar parciales (solo L + R, sin SS).
- Se respetan MOQ y mínimos (si un proveedor ya no llega al mínimo, se saca o se consolida).
- Es una heurística, no un óptimo, y la venta perdida se valora al margen.
- Las curvas de intercambio muestran cuánto SS total cuesta cada nivel de quiebres, y permiten bajar primero el z de los C [3].

### 7.12 Tope de capital o de bodega (posterior)

Con un recurso limitado, primero se calculan los EOQ sin restricción. Si caben, listo. Si no, se usa un multiplicador de Lagrange θ, que actúa como el "precio" del recurso [15]:
```
Minimizar Σ (A_i·D_i/Q_i + h_i·Q_i/2)   sujeto a   Σ w_i·Q_i ≤ W
Q_i* = √(2·A_i·D_i / (h_i + 2·θ·w_i)),   θ ≥ 0 por bisección para que Σ w_i·Q_i* = W
Presupuesto (w_i = v_i, h_i = h·v_i):   Q_i* = f · EOQ_i,   f = W / Σ v_i·EOQ_i
```
- W: recurso total (CLP o m³). w_i: uso por unidad.
- Si el recurso es plata, **todas las cantidades bajan por el mismo factor**, lo que equivale a usar un h más alto. Es muy explicable: "como la caja está apretada, este mes pedimos un X% menos de cada producto". Para espacio físico, el factor varía según el volumen de cada producto.

### 7.13 Open-to-buy (posterior)

Cuánto se puede comprar en un período sin desviarse del inventario objetivo. Si da negativo, ya hay sobrecompromiso [94]:
```
OTB_mes = Ventas_plan_costo + Mermas_plan + Inv_final_objetivo − Inv_inicial − OC_que_llegan_en_el_mes     [CLP a costo]
Inv_final_objetivo = (Ventas_plan_costo / días del mes) · Días_inventario_objetivo
```
Error clásico: mezclar valores a costo con valores a precio de venta. En una pyme, todo va a costo.

### 7.14 Desempeño del proveedor (posterior, con datos que se guardan desde la etapa 1)

El OTIF ("a tiempo y completo") no tiene una definición estándar. Según el resumen de McKinsey de una encuesta a 24 minoristas y fabricantes, 67% prefiere medir "a tiempo" contra la fecha solicitada y 79% mide "completo" a nivel de caja (sin verificar) [91]. El nivel de medición cambia mucho el resultado: una OC de 40 líneas con una faltante da 0% a nivel de pedido y 97,5% a nivel de línea.
```
OTIF_línea = 100 · (líneas con Σ q_rec ≥ (1 − tol)·q_ped y fecha_rec ∈ [f_comp − e, f_comp + t]) / (líneas con f_comp en el período)
Fill rate del proveedor = 100 · Σ q_recibida / Σ q_pedida        (excluye lo que cancelaste tú)
Atraso medio = promedio de máx(0, fecha_rec − f_comp)            [días hábiles]
Confiabilidad = % de recepciones con |LT_real − LT_prometido| ≤ k días
CV_L = σ_L / LT_medio
```
- e y t: tolerancias antes y después, típicamente ±1 a 3 días.
- **Recomendación:** medir por línea. Contra la fecha confirmada para evaluar al proveedor; contra la fecha que tú necesitabas para tu planificación.
- Hay que separar el atraso (afecta el plazo y su variabilidad), el faltante (obliga a más SS o a pedir más) y la confiabilidad.
- Netstock sube el SS con atrasos o entregas cortas y lo baja con entregas tempranas o de más [92].
- Uso: ranking mensual, insumo del Paso 14 y de las conversaciones de Abastin ("tu proveedor X atrasa en promedio 6 días").

### 7.15 Importaciones con plazo largo

```
L_total = L_producción + L_origen + L_marítimo + L_puerto_aduana + L_interno
```
- El tránsito marítimo de Asia a Chile se cita en unos 30 a 40 días (iContainers) o 25 a 35 (Chilat), y el LCL es más lento. Son fuentes comerciales: hay que confirmarlo con el agente de carga [97].
- Con plazos de 90 a 120 días, el punto de pedido basado en la demanda reciente falla, porque hay que planificar para los meses en que llegará la mercadería. Schreibfeder propone una proyección mensual a 9 o 12 meses [96]:
  ```
  Saldo_fin_m = Saldo_ini_m − Pronóstico_m + Llegadas_m          Necesidad en m si Saldo_fin_m < SS_m
  Fecha de pedido = fecha de necesidad − L_total
  Alerta QUIEBRE_ANTES_DE_ETA si (OH − SS) / DD < días que faltan para la próxima ETA
  Contenedor: Σ Q_i · vol_i ≤ capacidad [m³] y Σ Q_i · peso_i ≤ peso máximo [kg]
  ```
- Lo que no alcanza a llegar a tiempo se marca para flete aéreo, compra local de respaldo o aviso a ventas. Los meses con exceso se marcan para postergar o cancelar embarques [96].
- Sin proyección por fecha, un contenedor que llega en 90 días "tapa" en la posición de inventario un quiebre que va a ocurrir la próxima semana.
- El capital inmovilizado en tránsito, por la ley de Little, es d̄ × L_tránsito × costo puesto en bodega [CLP] [98].
- **Etapa 1:** las OC de importación con ETA cuentan como tránsito, más la alerta QUIEBRE_ANTES_DE_ETA. Lo demás queda para después.

### 7.16 Costo puesto en bodega (landed cost) de los importados

Según Aduanas de Chile, el arancel general es 6% sobre el valor CIF (mercancía + seguro + flete), y puede bajar a 0% o a una tasa reducida con un TLC y certificado de origen. El IVA es 19% sobre CIF + arancel [157].
```
CIF = FOB + flete + seguro                                                   [USD]
Costo internado unitario = [(CIF + arancel) · TC + gastos locales] / unidades base     [CLP/u]
Factor de internación FI = costo internado / (FOB · TC)
Costo estimado de una OC nueva = FOB · TC_actual · FI_promedio_del_proveedor
```
- Para una empresa contribuyente, el IVA de importación es crédito fiscal recuperable y, según la NIC 2, no es costo del inventario. Sí lo son el arancel, el flete, el seguro, el agente, el puerto y el flete interno [157].
- La jurisprudencia aduanera cita el tipo de cambio vigente a la fecha de aceptación del documento de ingreso. La NIC 2 no incluye en el costo las diferencias de cambio [157].
- Se guarda la moneda, el TC y su fecha en cada OC. El prorrateo entre productos se hace por valor FOB (o por peso o volumen), y los gastos tardíos se ajustan cuando llegan.
- Sin costo internado, el sobrestock de importados parece más barato de lo que es y la comparación entre proveedores sale sesgada a favor de importar [98].
- **Etapa 1:** costo en pesos más un factor opcional. Lo demás queda para después.

### 7.17 Pedido conjunto por proveedor (etapa 2)

Cuando a un proveedor se le compran muchos productos, cada orden tiene un costo "mayor" A (flete, despacho, tiempo de la OC) y un costo "menor" a_i por cada línea. La solución clásica (Silver 1976) fija un ciclo base T y pide cada producto cada m_i ciclos [21][22]:
```
TRC(T, m) = (A + Σ a_i/m_i) / T + (h·T/2) · Σ m_i·D_i·v_i          [CLP/año]
T* = √(2·(A + Σ a_i/m_i) / (h · Σ m_i·D_i·v_i))
```
- El producto con menor a_i/(D_i·v_i) lleva m = 1. Para los demás, m_i ≈ redondeo de √((a_i/(D_i·v_i)) · (D_1·v_1/(A + a_1))). Esta expresión es una derivación del modelo y **está sin verificar** en el texto de Silver-Pyke-Thomas.
- En la práctica, T queda fijado por los días de pedido del proveedor y solo se eligen los m_i. El R individual es m_i × el ciclo del proveedor.
- Versión práctica de Georgia Tech: calcular el ciclo de cada ítem, fijar como base el más corto redondeado a potencia de dos, recalcular los demás solo con su costo menor y redondear a múltiplos potencia de dos [14]. En su ejemplo, compartir camión bajó el costo total cerca de 14% (sin verificar).
- La agrupación indirecta (un múltiplo del ciclo base para cada producto) funciona mejor que la directa cuando el costo mayor pesa mucho [22].
- Supuestos: demanda determinista y constante, sin descuentos ni capacidad.

---

## 8. Indicadores y cómo demostrar el ahorro

### 8.1 Principios del tablero

1. En pesos siempre que se pueda.
2. **Cada indicador de inventario va junto a uno de servicio**, para que bajar el stock a costa de más quiebres no parezca un logro.
3. Que se pueda calcular con los datos del plan gratis.
4. Que haya indicadores tempranos, porque los días de inventario tardan meses en moverse.

Un tablero de 25 métricas no lo mira un dueño de ferretería. Los indicadores tienen que responder tres preguntas: ¿me está faltando lo importante?, ¿tengo plata dormida? y ¿me sirve hacerle caso a Abasto? [116].

### 8.2 Disponibilidad y días en quiebre desde la foto diaria

```
SKU activo i: DD_i > 0 y no descontinuado
q_{i,d} = 1 si el stock disponible al cierre del día d es ≤ 0 (negativo = 0), si no 0
Días en quiebre_i = Σ_d q_{i,d}
Tasa de quiebre ponderada = Σ_i Σ_d q_{i,d} · DD_i · p_i  /  Σ_i Σ_d DD_i · p_i
Disponibilidad ponderada = 1 − tasa de quiebre ponderada
```
p_i es el precio neto sin IVA (o el costo) [CLP/u]. DD_i se calcula con los días con stock.

Tres cuidados:
1. Contar solo los productos **activos**. Si se cuentan productos muertos en cero, la tasa se infla.
2. **Ponderar por venta esperada.** Sin ponderar, la tasa la dominan los C/D de la cola larga.
3. La foto de cierre no ve los quiebres que ocurrieron y se repusieron dentro del día, y cuenta como quiebre un día en que se vendió todo justo al cierre.

Referencia externa, **solo para supermercados y consumo masivo**: el estudio mundial de Gruen, Corsten y Bharadwaj (2002) halló un quiebre promedio de 8,3%, una pérdida de cerca de 4% de las ventas del minorista, y que cerca del 47% de los quiebres venía de malos pedidos y proyecciones de la propia tienda, que es justo lo que ataca un sistema de reposición [102]. No es un benchmark de ferreterías ni de repuestos.

En multisucursal hay que separar "quiebre en la sucursal" de "quiebre en la red" (había stock en la central o en otra sucursal).

### 8.3 Venta y margen perdidos (como rango)

La venta perdida no se observa. La forma práctica es estimar la demanda con los días con stock y aplicarla a los días en quiebre [103][104]:
```
DD_i^stock = Σ ventas en días con q=0 / número de días con q=0      (ventana de 8 a 12 semanas, misma mezcla de días)
Unidades no atendidas_i = Σ_{d: q=1} DD_i^stock + Σ_{d: quiebre parcial} máx(0, DD_i^stock − ventas_{i,d})
Venta perdida_i  = Unidades no atendidas_i · p_i · f_p           [CLP]
Margen perdido_i = Unidades no atendidas_i · (p_i − c_i) · f_p   [CLP]
```
- f_p ∈ [0,1] es el factor de pérdida real: la fracción de la demanda no atendida que el negocio pierde y no recupera por sustitución o espera.
- En el estudio mundial de quiebres, ante un quiebre, 31% de los clientes compró en otra tienda, 26% cambió de marca (muchas veces dentro de la misma tienda) y 9% no compró. La pérdida firme fue de alrededor de 40% de los episodios [102].
- En ferreterías y repuestos puede ser muy distinto: el cliente apurado se va donde la competencia, y el cliente B2B de un distribuidor a veces espera. Por eso se pregunta y se muestra un rango (f_p bajo y alto).
- Saber cuándo ocurrió el quiebre aporta mucha información (Jain, Rudi y Wang 2015), y la foto diaria entrega justamente eso [104].

### 8.4 Fill rate por unidad, línea y pedido (posterior, con pedidos de clientes)

```
Fill rate por unidades = unidades despachadas desde stock en la primera entrega / unidades pedidas
Fill rate por línea    = líneas despachadas completas en la primera entrega / líneas pedidas
Fill rate por pedido   = pedidos despachados completos / pedidos totales
```
La de unidades es la más permisiva. La de pedido completo es la más exigente y la más parecida a lo que vive el cliente [101][61]. Requiere registrar el pedido original del cliente: si solo se registra lo facturado, la demanda queda censurada. Los distribuidores hablan de "cumplimiento de pedidos", así que conviene definir desde ya qué variante se usará.

### 8.5 Rotación, días de inventario (DOI) y cobertura

```
I_prom   = (1/N) · Σ_d Σ_i stock_{i,d} · c_i                 [CLP]   (con las fotos diarias, no (inicial + final)/2)
CMV      = Σ_i unidades vendidas_i · c_i                     [CLP]
Rotación = CMV anualizado / I_prom                            [veces/año]
DOI      = I_prom / (CMV del período / días del período)      [días]   (misma base de días en todo el cálculo)
Cobertura_i = stock disponible_i / (DD_i · días hábiles por semana)   [semanas]
```
- La rotación se calcula con el costo de ventas. Con ventas a precio se infla en la proporción del margen [105].
- El DOI es la medida más justa del ahorro porque se normaliza por ventas: si la pyme crece, el inventario en pesos puede subir aunque la gestión haya mejorado [105].

### 8.6 GMROI

```
GMROI = Margen bruto anualizado / I_prom a costo                      [CLP de margen por CLP invertido al año]
      = (Margen/Ventas netas) · (Ventas netas/I_prom) = (Margen/CMV) · (CMV/I_prom)
```
- Un producto de margen bajo y rotación alta puede ser mejor inversión que uno de margen alto que duerme en bodega.
- Mezclar bases es un error común. El blog de Slimstock calcula el margen sobre el precio pero lo llama "sobre costo" [106].
- Un GMROI < 1 indica que el inventario no rinde (Slimstock). Fathom dice que muchos minoristas consideran bueno entre 2 y 3, pero es una referencia general, no de ferreterías chilenas [106].
- Se usan ventas netas sin IVA. Si faltan precios, no se muestra.

### 8.7 Exceso frente a stock sin movimiento

No hay un estándar único: cada empresa lo define y Abasto lo deja configurable [107].
```
Máximo_i = S_i + máx(MOQ_i, múltiplo_i)                  [u]  (para no culpar al usuario del exceso "técnico" del redondeo)
Exceso_i = máx(0, stock_i + tránsito_i − Máximo_i)       [u]
% exceso = Σ Exceso_i · c_i / I_prom
Stock sin movimiento por tramo: Σ stock_i · c_i con antigüedad en [180, 270), [270, 360) y ≥ 360 días
```
- Un producto A puede tener exceso por una compra grande y seguir vendiendo; un D sin movimiento es plata congelada con riesgo de castigo.
- Los productos nuevos se excluyen de los tramos hasta cumplir un plazo mínimo.
- En lo contable, Chile usa IFRS (NIC 2), que valora el inventario al menor entre el costo y el valor neto realizable. La rebaja la decide la pyme con su contador; Abasto solo muestra el riesgo [107].

### 8.8 Costo de mantener del mes

```
Costo mensual de mantener = h · I_prom / 12     [CLP/mes]
```
h se arma en el onboarding (4.15). Si no hay respuesta, se usa 25% "estimado" con sensibilidad.

### 8.9 Adherencia a las sugerencias y valor de los ajustes humanos (FVA)

La adherencia sola no dice si comprar lo sugerido fue bueno: hay que cruzarla con el resultado. Eso es el Forecast Value Added (FVA) de Gilliland aplicado a las compras [114].

**Evidencia.** Fildes, Goodwin, Lawrence y Nikolopoulos (2009), con más de 60.000 pronósticos de 4 empresas, hallaron que los ajustes grandes tienden a mejorar, los pequeños a menudo empeoran y los ajustes hacia arriba tienen mucha menor probabilidad de mejorar que los hacia abajo (sesgo optimista) [113].
```
Emparejar cada línea sugerida (producto o grupo de reemplazo, sucursal, fecha s) con las OC del mismo producto/grupo y sucursal entre s y s + R
Adherencia por línea  = líneas con Q_comp dentro de ±20% de Q_sug / líneas sugeridas
Cobertura en valor    = Σ mín(Q_comp, Q_sug) · c / Σ Q_sug · c
Sobrecompra           = Σ máx(0, Q_comp − Q_sug) · c / Σ Q_sug · c
Compra fuera de sugerencia = valor de OC sin línea sugerida / valor total de OC
FVA del ajuste = Pérdida(sugerencia) − Pérdida(decisión final)
Pérdida = días en quiebre ponderados + exceso valorizado · h_marginal en la ventana posterior
```
- FVA > 0 significa que el ajuste agregó valor. El contrafactual se simula con la misma demanda (corregida por censura) y el mismo plazo.
- **Para Abasto:** pedir un motivo cuando el usuario sube la cantidad (promoción, licitación, cliente grande, desconfía del dato); mostrar los retoques chicos como ruido; atribuir el ahorro solo donde se siguió la sugerencia.
- Ejemplo de retroalimentación de Abastin: "cuando subes las cantidades de la clase B, terminas con más exceso sin menos quiebres".

### 8.10 Salud de datos como indicador previo

Todos los KPI suponen que el stock cargado es real. DeHoratius y Raman (2008) revisaron unos 370.000 registros en 37 tiendas de un minorista y encontraron que el 65% estaba errado. Las auditorías reducen el error y la complejidad lo aumenta [115].
```
% de productos con stock negativo = productos con stock < 0 / productos activos
Exactitud de registro (en un conteo) = productos con |físico − sistema| ≤ tolerancia / productos contados
Días sin carga = días hábiles sin archivo recibido
```
Se muestra como insignia o semáforo junto al tablero. Si la salud es mala, Abastin advierte que los KPI son poco confiables y sugiere contar los productos A.

### 8.11 ROI sin doble conteo

Los modelos de ROI de los proveedores suman cinco cosas [108][109]:
1. Caja liberada.
2. Ahorro del costo de mantener.
3. Margen recuperado.
4. Menos castigos.
5. Horas de compra ahorradas. Netstock reporta que Tuffy pasó de unos dos días al mes de planificación a 2–3 horas (sin verificar).

```
ΔI = (DOI_base − DOI_actual) · CMV_diario_actual              [CLP]  (mismo panel, costo constante)
Caja liberada (una sola vez) = ΔI
Ahorro anual de mantener = h_marginal · ΔI                    [CLP/año]
Margen recuperado anual = (TQ_base − TQ_actual) · Venta potencial diaria · días del año · f_p · margen%
Beneficio anual = ahorro de mantener + margen recuperado + horas ahorradas · costo hora
Payback [meses] = (implementación + suscripción del primer año) / (beneficio anual / 12)
```
TQ es la tasa de quiebre ponderada. Los días del año van en la misma base que la venta diaria.

**Trampas:**
- Contar la caja liberada como ahorro de todos los años. Es de una sola vez; lo recurrente es su costo de capital.
- Contar dos veces la obsolescencia: como castigo evitado y además dentro de h_riesgo.
- Medir en pesos absolutos, que se confunden con el crecimiento y la inflación.
- Contar el arriendo como ahorro sin liberar espacio.

Se muestra siempre como rango, con los supuestos visibles.

### 8.12 Protocolo de línea base justa

1. **Datos.** 12 meses de ventas como mínimo. Si no hay historia de stock, se hacen **4 a 8 semanas en modo sombra**: Abasto calcula sugerencias y KPI, pero la pyme compra como siempre.
2. **Panel fijo.** Se compara el mismo conjunto de productos activos; los nuevos y los descontinuados se muestran aparte.
3. **Ratios normalizados** (DOI, tasa de quiebre ponderada, % de exceso), valorando ambos períodos con la misma lista de costos para sacar la inflación.
4. **Estacionalidad.** Se comparan los mismos meses del año anterior o se desestacionaliza. Nunca diciembre contra marzo.
5. **Grupo de control.** Se implementa por etapas (por proveedor, familia o sucursal) y se compara con lo que aún no se gestiona con Abasto [112]:
   ```
   Efecto = (Y_trat,después − Y_trat,antes) − (Y_ctrl,después − Y_ctrl,antes)
   ```
   Supuestos: tendencias paralelas sin Abasto (verificables con meses previos) y sin contaminación. Problemas conocidos: el comprador aprende y aplica lo mismo al grupo de control; la selección no es aleatoria; hay regresión a la media (si se parte con los productos que peor estaban, mejoran igual). La literatura de experimentos en tiendas propone controles sintéticos y emparejar controles por su trayectoria previa [112].
6. **Atribución.** Se separan las decisiones que siguieron la sugerencia de las que no (8.9).
7. **Preregistro.** Se deja por escrito, con confirmación de la pyme, qué KPI, con qué definición y en qué fechas. Abastin guarda una foto de línea base que no cambia [108].

### 8.13 Cuándo se ve el efecto

```
Tiempo hasta el primer efecto en quiebres ≈ R + L_i         [días hábiles]
Tiempo de drenaje del exceso_i = Exceso_i / DD_i             (si DD_i = 0 no se drena: es candidato a traspaso o liquidación)
Exceso drenado en el mes = exceso valorizado al inicio − al final (mismo panel y costo constante)
```
Los casos de proveedores reportan resultados a los 6 a 12 meses: Prodalam y Eustralis a los 7, Petroautos a los 9, Seaga a los 12 (sin verificar) [109][110]. Medir en el primer trimestre capta beneficios parciales [108].

**En el onboarding:** "en 4 a 6 semanas deberías ver menos quiebres; la baja de inventario se nota en 3 a 6 meses, más en importados". Desde el primer mes se muestran indicadores rápidos (quiebres en A/B, compras evitadas por exceso, exceso drenado) y el DOI total se deja para el trimestre.

### 8.14 Cifras de mejora que reportan los proveedores (todas sin verificar, autoinformadas)

| Proveedor y caso | Resultado reportado |
|---|---|
| Netstock: Best Vinyl | Inventario de 2,7 a 1,4 MMUSD en menos de 2 años [109] |
| Netstock: Imdex / Eustralis / Sunbeam / Seaga | −35% y +3% de fill rate / −35% en 7 meses / −52% con fill rate > 99% / −200.000 dólares australianos en 12 meses [109] |
| Slimstock: Prodalam (acero y construcción, 40 sucursales y 3 CD; el caso no indica el país, aunque suele identificarse como chileno) | Más de +4% de disponibilidad y más de −10% de inventario en 7 meses [110] |
| Slimstock: Petroautos (Panamá) | −21,5% de inventario en 9 meses, quiebres a la mitad, servicio de 96% [110] |
| Slimstock: Oxiquim / Küpfer Hermanos (Chile) | −19% de stock activo con 93% de disponibilidad / −13% de inventario [110] |
| Slimstock: Schrauwen / Hemmink / Emuca / Jean Heybroek | −25% / −20% con servicio de 95% a más de 99% / −40% / servicio de 86% a 95% y −100.000 euros en 6 meses [110] |
| RELEX (marketing de supermercados) | −30% de inventario, más de 99% de disponibilidad [111] |
| Piloto H2020 NexGenFSCM (reporte a la UE) | −17,1% de inventario, −7,3% de quiebres, 98,18% de disponibilidad [111] |
| Aberdeen 2005 (vía SDCExec) | Optimización multietapa: −20% a −30% de inventario [111] |

**Sesgos de estas cifras:**
1. Solo se publican los éxitos.
2. Casi nunca se informa la línea base ni el método.
3. No se aclara si "+4%" son puntos o un cambio relativo.
4. Quien parte del caos mejora mucho más.
5. A veces el resultado incluye limpiar surtido o liquidar.
6. Las ventanas de 6 a 12 meses coinciden con otros cambios.

La "lectura razonable" de 10% a 25% menos inventario en A/B con igual o mejor servicio, y el 10–20% de Slim4 en Chile, **no tienen evidencia independiente** y no deben usarse como promesa. **Abastin nunca promete un porcentaje.** Dice: "otros reportan X a Y; vamos a medir el tuyo con esta línea base". Al comunicar, el cambio relativo (%) y el cambio en puntos (pp) van siempre por separado.

### 8.15 Tablero de la etapa 1

| # | Indicador | Detalle |
|---|---|---|
| 1 | Disponibilidad de A/B, ponderada por venta | Solo activos, más cuántos A/B están en cero hoy (8.2) |
| 2 | Venta y margen perdidos estimados del mes | Rango con f_p bajo y alto (8.3) |
| 3 | Días de inventario, total y por clase | Contra la línea base, mismo panel y costo constante (8.5) |
| 4 | Exceso | En CLP y % del inventario, más el exceso drenado en el mes (8.7) |
| 5 | Stock sin movimiento | Por tramos de 180, 270 y 360+ días, en CLP (8.7) |
| 6 | Costo de mantener del mes | h × I_prom / 12 (8.8) |
| 7 | Adherencia en valor | Con el resultado de lo seguido frente a lo ajustado (8.9) |
| 8 (opcional) | GMROI por categoría o proveedor | Si hay precios (8.6) |
| — | Insignia de salud de datos | Stock negativo, días sin carga, fecha y hora de los últimos datos (8.10) |

En una segunda pantalla: sesgo y wMAPE del pronóstico, fill rate por línea (cuando haya pedidos) y disponibilidad en la red. Las alertas de Abastin van valorizadas en pesos (sección 10.2). EazyStock usa un set parecido de seis KPI (servicio, cumplimiento de pedidos, rotación, valor de stock y de ventas), lo que respalda un núcleo de servicio más inventario [116].

---

## 9. Calidad de datos y casos borde

### 9.1 Datos mínimos y semáforo de confianza

Ningún modelo corrige datos malos. Lo mínimo que hay que pedir [142][78][143]:
1. **Maestro de productos:** código estable, descripción, unidad base, unidad de compra con su factor, proveedor principal, estado y costo.
2. **Stock por sucursal.**
3. **Ventas por transacción:** fecha, código, sucursal, cantidad y, si se puede, número de documento y cliente. Netstock prefiere transacciones a resúmenes mensuales [143].
4. **OC abiertas:** número, línea, código, cantidad pendiente, fecha de la OC, fecha esperada, proveedor y sucursal de destino.
5. **Historial de recepciones.**

Quiver exige identificadores estables, definir qué estados de OC cuentan, documentar qué significa "disponible", "reservado" y "bloqueado", y usar unidades consistentes [142]. Streamline recomienda 24 meses de ventas para pronosticar y 12 para el ABC, y usa 30 días por defecto si falta el plazo [78].

**Semáforo por producto × sucursal** (umbrales heurísticos de diseño):

| Color | Condición | Efecto |
|---|---|---|
| Verde | ≥ 12 meses de historia, < 30% de días en quiebre en la ventana, LT con ≥ 3 muestras válidas y unidad validada | Sugerencia firme |
| Amarillo | Falta una de las condiciones verdes (se usan valores por defecto) | Sugerencia con aviso |
| Rojo | < 3 meses de historia (sin ser nuevo), unidad dudosa o stock negativo > 7 días seguidos | "Referencial", requiere confirmación (Paso 0) |

### 9.2 Integridad de la carga diaria en Excel o CSV

Problemas conocidos:
- Excel borra los ceros a la izquierda (00123 pasa a 123), convierte los números largos (EAN-13) a notación científica y guarda solo 15 dígitos significativos [149].
- En Chile se suma la coma decimal con el punto de miles: "1.234" puede leerse como 1,234.
- Fechas dd-mm-aaaa mezcladas con mm/dd.

**Controles antes de recalcular:**
1. Leer las columnas de código siempre como texto y rechazar los códigos con "E+".
2. Cruzar contra el maestro y avisar si un código nuevo coincide con uno existente sin sus ceros.
3. Detectar un archivo idéntico al de ayer.
4. Detectar una caída brusca de filas o sucursales faltantes.
5. Detectar duplicados (documento, línea, código).
6. Detectar fechas futuras o fuera de rango.
7. Detectar separadores ambiguos.
```
Archivo parcial si filas_hoy < 0,8 · mediana(filas de las últimas 7 cargas)
Archivo repetido si hash(hoy) = hash(ayer), o si todo el stock es idéntico a ayer pese a haber ventas
```
Una carga sospechosa queda en **cuarentena**: no se recalcula con ella, y Abastin explica qué falló. Siempre se muestra la fecha y hora de los últimos datos, con aviso si tienen más de 1 o 2 días. Las fallas de sincronización son una queja recurrente en Inventory Planner [129][132]. Además, se aceptan CSV con punto y coma, con mapeo de columnas [125].

### 9.3 Stock negativo

Aparece cuando se vende antes de registrar la recepción, por errores de código o de unidad, o por traslados sin registrar.
- **Práctica estándar (D365).** Primero se suman las ubicaciones dentro del nivel de planificación (la sucursal) y, si el total da negativo, se usa 0 para no sobrecomprar [146]. En el ejemplo de Microsoft, 4 y −8 suman −4 y se usa 0 (ejemplo sin verificar).
- **Infor** ofrece la opción contraria (sumar el negativo al pedido), pero advierte que, si el negativo es un error de digitación, genera exceso [147].

**En Abasto:**
1. Usar máx(0, stock) por sucursal, sin compensar con el negativo de otra sucursal.
2. **Conservar en la demanda** las ventas hechas con stock negativo, porque fueron reales.
3. Marcarlo y contar los días consecutivos en negativo.
4. Si hay una OC abierta y atrasada del mismo producto y sucursal, Abastin pregunta "¿llegó la OC N°…?". Si llegó sin registrarse, la OC deja de contar como tránsito, para no contarla dos veces.
5. Esos días no se usan para detectar quiebres, porque el stock es desconocido.
6. Una venta reservada contra stock negativo es un backorder (B) [146][148].

### 9.4 Stock comprometido

Facturar y que el cliente retire después, o despachar por parcialidades contra notas de venta, es común en ferreterías y distribuidoras. Esa mercadería está en la bodega pero ya no se puede vender. Se detecta preguntando si el archivo trae stock físico o disponible, y buscando columnas como "reservado", "por despachar" o "comprometido". Una señal es un producto con stock "alto" que igual tiene reclamos por falta [142][100].

Hay que evitar dos dobles conteos:
- Si el ERP ya entrega el disponible, no se resta de nuevo.
- Si la venta ya está en la historia de demanda, no se suma otra vez como demanda futura.

Si falta el dato, se usa la bandera COMPROMETIDO_SIN_DATO, como ya hace el motor secundario.

### 9.5 Unidades de medida y conversiones

Se compra en cajas, rollos, sacos o pallets y se vende en unidades, metros o kilos. Errores típicos:
- Costo por caja y precio por unidad.
- Stock en una unidad y ventas en otra.
- Un código "unidad" y otro código "caja" del mismo producto.

**Regla:** una unidad base por producto y todo convertido a ella al cargar (ventas, stock, OC y MOQ). La OC se reconvierte a unidad de compra y se redondea al empaque (7.7). Odoo convierte la unidad de compra a la de inventario al recibir [12], y Netstock usa un factor cuando un código reemplaza a otro con distinto empaque [143].

**Detección automática:**
- (a) Margen implícito absurdo: precio por unidad / costo por unidad < 0,8 o > 10. Sugiere costo por caja.
- (b) Decimales en productos que se venden por unidad.
- (c) Cantidades de OC que no son múltiplo del empaque.
- (d) Descripciones con "x12", "CJ", "PACK", "ROLLO" o "SACO".
- (e) Stock que sube en múltiplos exactos (12, 24, 50).

Los productos por medida continua (cable por metro, clavos por kilo, pintura por litro) admiten decimales. Un error de unidad multiplica o divide la sugerencia por 12, 24 o 50, y es lo que más rápido destruye la confianza.

### 9.6 Códigos duplicados, cambiados y reemplazos (supersesión)

Cuando un producto cambia de código, el nuevo parte sin historia y el antiguo parece un producto con stock y sin venta. SAP, Oracle y Netstock usan una relación antiguo → nuevo [143][150][151]:
```
H_nuevo(t) ← H_nuevo(t) + f · H_antiguo(t)          (f = unidades del nuevo por cada 1 del antiguo)
Si son intercambiables:  IP_nuevo ← IP_nuevo + f · IP_antiguo
Si no lo son: sugerido_antiguo = 0, y el pronóstico del nuevo se reduce mientras quede saldo del antiguo ("use-up")
```
- En cadenas A → B → C, la historia se acumula en el último.
- Oracle, en relaciones de uno a muchos, asigna el pronóstico al sucesor de mayor prioridad; en muchos a uno, suma las historias [150].
- Netstock marca el antiguo como "no se compra" [143].
- **Detección de candidatos** (Abastin propone y la pyme confirma):
  - El código X cae a casi cero en el mes m y el Y, con una descripción parecida, parte en m o m+1 con un volumen similar.
  - El mismo EAN o código de proveedor aparece en dos códigos internos.
  - Una clave reutilizada con una descripción muy distinta: ahí se corta la historia.
- No se aceptan ciclos (A → B → A).
- Esto formaliza los grupos de reemplazo del prototipo, que hoy suman la venta sin factor.

### 9.7 Movimientos que no son demanda

La demanda que tiene que aprender el motor es la venta a clientes finales. En Chile, las guías de despacho distinguen el tipo de traslado: venta, ventas por efectuar, consignación, entrega gratuita, traslado interno, devolución, exportación. Se cita la Res. Ex. SII N°154 como la norma que exige indicarlo (sin verificar que sea esa la norma; el indicador existe hace años en el formato DTE) [152][140].

**Reglas:**
```
Demanda(i, b, t) = ventas a clientes finales − devoluciones físicas
Se excluyen: traslados internos; envíos en consignación (cuentan al liquidarse); facturas a RUT propios o relacionados (lista configurable); consumos internos
```
- Si las sucursales son sociedades distintas que se facturan entre sí, la venta de la central a la sucursal y la de la sucursal al cliente se cuentan dos veces. Se detecta con las facturas a RUT propios o relacionados. En multisucursal esto duplica la demanda de la red y la central compra el doble [143].
- Netstock separa las ventas de las salidas de bodega a sucursales ("issues") [143].
- Las ventas puntuales grandes van por 3.9. Alerta heurística: una línea con cantidad > 3 × el pronóstico mensual, o un cliente con más del 50% de la venta del mes [153].

### 9.8 Devoluciones y notas de crédito

En Chile, la nota de crédito electrónica (DTE 61) lleva una referencia obligatoria al documento original y un código: 1 = anula el documento, 2 = corrige texto, 3 = corrige montos [140]. Cada software lo trata distinto: Netstock resta las devoluciones como ventas negativas en la fecha de la devolución, el pronóstico unificado de SAP las ignora por defecto y SYSPRO permite excluirlas a mano [143][154].

**Reglas para Abasto:**
1. Una NC código 3, o una sin línea de producto y cantidad, **no toca unidades**.
2. Una NC código 1 sobre una venta elimina esa venta de la demanda.
3. Una NC con líneas de producto y cantidad > 0 es devolución física, y se imputa al período de la venta original cuando existe la referencia (el motor secundario ya lo hace).
4. Una devolución por falla que va al proveedor no vuelve al stock vendible.
5. Piso 0 por mes:
   ```
   V_neta(i,t) = máx(0, V_bruta(i,t) − Dev(i,t))
   ```
6. Las devoluciones a proveedores se excluyen del cálculo del plazo.

**Error del prototipo:** la regla "las NC restan y todo lo demás suma en valor absoluto" trata como devolución una NC por corrección de precio que trae líneas de cantidad, y convierte en venta cualquier documento con cantidad negativa (`motor-calculo.md` §1.2 y §2.2).

### 9.9 Plazo con datos sucios

Ver 4.8. Resumen de exclusiones (Netstock): recepción el mismo día de la OC o antes, fecha esperada igual o anterior a la OC, cantidad pedida ≤ 0 y cantidad recibida ≤ 0 [62]. Las OC creadas al llegar la mercadería dejan plazos en 0; la media recortada del prototipo no las elimina y, al contrario, recorta la cola alta. Para los importados, si hay fechas de embarque, conviene separar los tramos para saber dónde está la variabilidad.

### 9.10 Productos estacionales

Estufas, parafina, leña y sellos de techo en invierno; piscinas, ventiladores y riego en verano; baterías y plumillas en invierno en el rubro automotriz; útiles en marzo. El motor del prototipo los castiga de tres formas:
1. Un producto que se vende 4 meses al año queda con m6 ≤ 4 y cae en B, C o D.
2. La winsorización puede recortar el pico de temporada.
3. El promedio anual subestima en temporada y sobreestima fuera de ella.

Manejo en la etapa 1: Paso 3.
```
IC = ventas de los 4 meses consecutivos de mayor venta / ventas de 12 meses
Estacional si IC ≥ 0,6 en cada uno de los 2 últimos años (heurístico)
DD_temp(m) = V(m, año anterior) · F / H_m,   F = ventas de los últimos 3 meses / mismos 3 meses del año anterior, acotado entre 0,7 y 1,3
Última fecha útil de pedido = fin de temporada − L − días mínimos de venta deseados
```
Con menos de 12 meses, Inventory Planner usa el perfil de la categoría y Netstock ofrece perfiles estacionales de grupo para productos jóvenes [144][143].

### 9.11 Stock fantasma y conciliación diaria (posterior)

El caso más dañino de registro errado es el stock fantasma: el sistema muestra stock, la estantería está vacía, nunca se gatilla la reposición y el producto "muere" sin que nadie lo note [115].
```
Δ(d) = S_cierre(d) − [S_cierre(d−1) − V(d) + R(d) + TE(d) − TS(d)]        (debería ser 0)
Alerta de fantasma: P(0 ventas en n días) = e^(−λ·n) < 1%  ⇔  n ≥ ln(100)/λ ≈ 4,6/λ días sin venta con stock > 0
```
- R(d) son las recepciones y TE/TS los traslados de entrada y salida. Diferencias negativas repetidas indican merma o venta no registrada.
- λ es la tasa [u/día] medida en los días con stock. Por ejemplo, con λ = 0,5 al día la alerta salta a los 9 o 10 días.
- No aplica a la demanda B2B muy irregular ni a los estacionales fuera de temporada.
- La salida es una lista diaria corta de "cuenta estos productos hoy", priorizando los A. Las recepciones inferidas (7.3) ya entran en la etapa 1.

### 9.12 Ciclo de vida y compra final

Faltan estados que declare la pyme: en liquidación, descontinuado, reemplazado por X y solo a pedido. Todos llevan sugerido 0 con motivo y días para agotar (Paso 1) [143][151].

**Detección para sugerir el cambio de estado:**
- Lo informa el proveedor.
- No hay compras en más de 12 meses y el stock va bajando.
- Las ventas caen de forma sostenida (por ejemplo, 3 meses seguidos bajo el 50% del promedio anterior).
- Se creó un sucesor.

Antes de liquidar, se propone el traslado a las sucursales que todavía lo venden. Cuando el proveedor descontinúa algo que los clientes seguirán necesitando (repuestos), se hace una **compra final** (posterior):
```
Q_LTB = máx(0, D_rest + z · σ_rest − IP),   D_rest = DD · días hábiles del horizonte H_c,   σ_rest ≈ σ_m · √(H_c en meses)
Días para agotar el saldo = IP / DD
```
Supone meses independientes y una demanda estable o con una caída conocida. Pronosticar en el fin de vida es difícil porque los datos son escasos e intermitentes [159].

### 9.13 Kits y packs (posterior; en la etapa 1 solo se detecta)

Si la pyme vende un kit con código propio y el stock real está en los componentes, la demanda del kit se convierte en demanda de componentes [144][150][155]:
```
D_c(t) = V_c(t) + Σ_k q_{c,k} · V_k(t)        (solo si el ERP NO descuenta ya los componentes)
Disponibilidad de un kit virtual: S_k = mín_c ⌊S_c / q_{c,k}⌋
```
q_{c,k} son las unidades de c por kit k. El riesgo es el doble conteo: si el ERP ya descuenta los componentes y además se define una lista de materiales, la demanda se cuenta dos veces. Hay que distinguir el kit **virtual** (se arma al vender) del kit **armado de antemano** (tiene stock propio). En la etapa 1, Abastin pregunta y permite excluir: los kits virtuales no se compran.

### 9.14 Consignación, en ambos sentidos

- **Recibida** (del proveedor, en tu bodega): sirve para atender, así que cuenta como disponible para el servicio, pero no entra en la compra ni en el valor del inventario propio. La repone el proveedor. Infor no cuenta la consignación como inventario propio, y un usuario de SAP reporta que sumarla distorsionó la reposición [147][151].
- **Enviada** (tuya, en la bodega de un cliente, despachada con guía de consignación): sigue siendo tuya, pero no está disponible en la sucursal. La demanda se cuenta al facturar el consumo, no al despachar la guía [152].
```
IP_compra = máx(0, S_propio_disponible) − C + T − B          (sin la consignación recibida)
Disponible para servicio = S_propio_disponible + S_consignación_recibida
```
Basta con una columna o un listado de productos en consignación.

### 9.15 Perecibles y vida útil (posterior)

Adhesivos, siliconas, pinturas, cemento (humedad), baterías, líquido de frenos y refrigerantes. Microsoft recomienda que la cobertura sea menor que la vida útil y que se consuma primero lo que vence antes (FEFO) [146][156]. Streamline recorta el pedido a un tope por vida útil con un 5% de vencimiento tolerado por defecto, salvo cuando hay pedidos de clientes abiertos [78].
```
Q_max = DD · (VU_rec − DV_min) − S_rem        [u]
Q_final = mín(Q_sugerido, Q_max);  si MOQ > Q_max → alerta de conflicto
```
VU_rec es la vida útil residual al recibir [días hábiles], DV_min el margen mínimo de días antes de vencer en que todavía se vende y S_rem el stock que quedará al momento de recibir. En la etapa 1 basta un campo opcional de vida útil.

### 9.16 Historia mínima y degradación honesta

Muchas pymes suben solo el último mes o el último trimestre. Con menos de 12 meses, la clase C (que usa m12 > 6) y la winsorización quedan mal estimadas, y casi todo cae en D. Cin7 ForesightAI exige al menos 6 meses de historia [139]; Streamline recomienda 24 para pronosticar y 12 para el ABC [78].

| Historia disponible | Tratamiento |
|---|---|
| ≥ 12 meses | Cálculo normal |
| 3 a 11 meses | Clase con lo disponible, σ marcada como "baja confianza", sin subir el CSL |
| < 3 meses (sin ser nuevo) | Semáforo rojo; no se calcula política (Paso 0) |

Abastin pide explícitamente 12 a 13 meses de ventas, por documento o por producto y mes.

### 9.17 Cambios de precio

1. La demanda se aprende **en unidades, nunca en pesos**: con inflación o alzas, la venta en pesos sube sin que suba la demanda.
2. Las métricas en pesos (ABC por valor, sobrestock, inventario valorizado) se recalculan con el costo vigente.
3. Ante un alza anunciada, ver 7.10.
4. Los cambios grandes del precio de venta también mueven la demanda. Si el pronóstico falla después de un cambio de precio, Abastin lo menciona como posible causa [158][143].

---

## 10. Mercado y competidores

> Casi todo lo de esta sección (precios, número de clientes, casos y fechas) está **sin verificar**: cambia con el tiempo y viene de los sitios de los propios proveedores o de prensa. Sirve para posicionar el producto, no para citarlo al cliente.

### 10.1 Herramientas de reposición y lo que cobran

| Herramienta | Qué hace en reposición | Precio (sin verificar) | Lo relevante para Abasto |
|---|---|---|---|
| Netstock | Calcula parámetros. Tiene un "Opportunity Engine" con IA, compensa venta perdida, mide plazos, hace top-up y supersesiones [127][62][38] | No publica precio. Una reseña estima "desde unos US$400/mes" y otra dice que cobra según el valor del inventario [133] | No lista ERP latinoamericanos entre sus integraciones; el sitio está solo en inglés y alemán (sin verificar) [127] |
| Inventory Planner (Sage) | Pronóstico y reposición; Sage Copilot en beta, solo en el plan Premium [129] | Por cotización, según el volumen de inventario gestionado; usuarios ilimitados [129] | Quejas por fallas de sincronización y alzas de precio fuertes [129][132] |
| Slim4 (Slimstock) | Planificación de inventario empresarial [110] | Solo cotización [133] | Tiene casos en Chile en los mismos rubros (10.4) |
| EazyStock | Optimización de inventario [116] | Lista con cotización y cobro anual (el mensual cuesta 10% más). Depende de SKUs, usuarios, versión y ROI esperado [133] | Implementación con demoras y mucha capacitación [132] |
| GMDH Streamline | Pronóstico, dos niveles (CD y tiendas), traspasos [78] | Solo cotización [133] | Sus traspasos no consideran el flete [78] |
| Lokad | Optimización "como servicio" | Tarifa mensual fija por módulo, desde "miles bajos" de USD o EUR. Premier desde US$2.500/mes con 6 meses de compromiso [133] | Fuera del alcance de una pyme |
| Prediko | Reposición para comercio electrónico, con un "AI Inventory Coworker" en el plan base y multibodega con transferencias [130] | Desde US$49/mes con menos de US$100 mil de GMV; cobra por tramo de GMV; SKUs, usuarios y bodegas ilimitados; 14 días de prueba [130] | Enfocado en Shopify |
| Cogsy | Reposición para Shopify | Unos US$199/mes [130] | — |
| Zoho Inventory | Nivel de reorden **manual** por ítem o bodega. "Replenishments" revisa cada N días; tiene máximo, cantidades mín/máx y múltiplo; repone por OC o por orden de transferencia; los lotes exigen mismo proveedor y tipo [126] | US$29 a 249/mes; plan gratis de 50 órdenes/mes [126] | Ejecuta reglas, no las calcula |
| Odoo | Reglas de reorden mín/máx manuales; fecha pronosticada, días de visibilidad y redondeo hacia abajo [9]; reabastecimiento entre almacenes con ubicación de tránsito [11] | — | La versión estándar no recalcula mín/máx con la historia; las alternativas son acciones programadas, OCA o herramientas externas [10] |
| Cin7 | Smart Reorder editable; ForesightAI es un complemento cobrado según GMV y exige ≥ 6 meses de historia [139][133] | Según GMV | — |
| Business Central | Políticas de reorden y transferencias como demanda dependiente [7][8] | — | No documenta el reparto justo [8] |

**Conclusión.** Las herramientas que calculan bien cuestan de cientos a miles de dólares al mes, están en inglés y se venden con demo. Las baratas no calculan parámetros. El plan gratis de Abasto (1 sucursal, 5.000 SKU, sugerencias con explicación) no tiene un equivalente directo [126][133].

### 10.2 Copilotos con IA y la arquitectura que conviene

- **Netstock (AI Opportunities)** muestra nueve tipos de oportunidad en cuatro áreas: quiebre potencial (adelantar una OC, mover excedente desde otra ubicación, pedido de emergencia), quiebre real, pedidos excesivos (cancelar, reducir o postergar) y exceso de stock (redistribuir). El usuario da pulgar arriba o abajo y puede silenciar una ubicación [127]. Su cofundador evita el chat libre con LLM por el riesgo de que "alucine". Clientes como Bargreen Ellingson igual revisan cada decisión con una persona [128]. Según Netstock, el 75% de sus clientes recibió alguna sugerencia valorada en US$50.000 o más (sin verificar) [128].
- **Sage Copilot para Inventory Planner** muestra reposiciones prioritarias de clase A valorizadas en dinero; revisa el valor de una OC por clase ABC, marcando ítems A que faltan y C que sobran; avisa OC vencidas, ítems sin costo y actualizaciones pendientes al ERP. Los insights se actualizan solo con la sincronización, así que pueden ir atrasados, y si no hay nada relevante, lo dice [129].
- **OptiGuide (Microsoft Research, 2023)** recibe preguntas del tipo "¿qué pasa si…?". El LLM modifica los datos de entrada del optimizador, el optimizador se vuelve a ejecutar y el LLM explica el resultado. El diseño no exige mandar al LLM los datos propietarios. Se probó en la cadena de suministro cloud de Microsoft, con un benchmark de precisión cuya cifra no aparece en la página del paper [131].

**Para Abastin:**
1. Un panel diario de 3 a 5 tarjetas priorizadas por plata, cada una con "¿por qué?" y botones de aceptar, editar o descartar, más feedback.
2. Preguntas "qué pasa si" respondidas cambiando un parámetro en una copia y corriendo el motor. **Toda cifra sale del motor**, y al LLM le basta un resumen agregado.
3. Valorizar cada tarjeta. Es una propuesta de cálculo, no una fórmula publicada por esos proveedores [129][128]:
   ```
   Riesgo de quiebre = DD · máx(0, L − Cob) · MU       [CLP],   Cob = stock disponible / DD [días hábiles],  MU = precio − costo [CLP/u]
   Costo de exceso   = máx(0, Stock + Tránsito − S) · v · h        [CLP/año]
   ```
   Supuestos: demanda constante y venta perdida. Requiere costo y precio en el maestro; si faltan, se marca.

Ninguno de esos copilotos opera en español chileno, por WhatsApp ni con ERP chilenos. Esa es la brecha.

### 10.3 Quejas de los usuarios y los requisitos que dejan

Reseñas en G2, Capterra, Software Advice y la Shopify App Store (anecdóticas, de muestras chicas, pero con un patrón consistente) [132][129]:
- **Netstock:** curva de aprendizaje difícil; reportes y dashboards rígidos.
- **EazyStock:** implementación con demoras y mucha capacitación; la configuración inicial abruma.
- **GMDH Streamline:** navegación difícil; las integraciones requieren soporte de TI.
- **Inventory Planner:** datos que dejan de actualizarse; alzas fuertes (un usuario reporta que intentaron subirle unas seis veces el precio y quedó en unas tres tras negociar); pronósticos que no capturan la estacionalidad y sobreestiman.

**Requisitos para Abasto:**
1. Mostrar siempre la fecha y hora de los últimos datos, con aviso si tienen más de 1 o 2 días.
2. Un onboarding guiado por Abastin en vez de capacitación larga.
3. Explicación paso a paso de cada número.
4. Precio predecible, publicado en CLP o UF y sin saltos al crecer.
5. No prometer estacionalidad hasta tenerla, y marcar los ítems donde el método simple puede fallar.

### 10.4 Competencia en Chile

- **Slimstock (Slim4)** tiene casos publicados en Chile justo en los rubros de Abasto: Emasa (repuestos automotrices), Prodalam (acero y construcción), Implementos, Oxiquim, Küpfer Hermanos, Preunic y Farmacias Chávez. Las cifras son del propio proveedor (sin verificar) [110]. Esto valida que esos rubros pagan por reposición cuando tienen escala.
- **Celes** (Colombia) levantó una Serie A de US$5 millones el 28-10-2026 y planea consolidarse en Chile. Atiende cadenas grandes (8.500 tiendas) y dice tomar en forma autónoma más del 90% de las decisiones de reposición (sin verificar) [138].
- No se encontró un actor enfocado en pymes chilenas con plan gratis. La pyme de 1 a 15 sucursales queda sin atender por precio, idioma, integración y tiempo de implementación. Discurso sugerido: "lo que hacen las grandes distribuidoras, a tu escala".

### 10.5 ERP y POS chilenos: qué datos exponen

| Sistema | API | Stock | Ventas | OC y recepciones | Notas |
|---|---|---|---|---|---|
| **Bsale** | REST pública documentada [118] | `GET /v1/stocks.json` por sucursal (officeid), variante, código y código de barras, con `quantity`, `quantityReserved` y `quantityAvailable` | `/v1/documents.json` por fechas, sucursal y tipo; líneas con `expand=details`; los costos no vienen en el detalle, sino en `/v1/documents/costs.json`, y solo para documentos despachados | Recepciones en `/v1/stocks/receptions.json` (con fecha de ingreso y número de documento); no aparece un endpoint de OC en la sección de stock. También hay consumos (salidas que no son venta) | Paginación de 25 por defecto, máximo 50. Webhooks (Documento, Stock, Producto, Variante, Precio, Documento de compra) que se activan escribiendo a ayuda@bsale.app. Comprada por Siigo (Colombia); unos 10 a 11 mil clientes en Chile, Perú y México (sin verificar) [119] |
| **Defontana** | Swagger público [120] | `/api/Sale/GetStorages`, `/api/Sale/GetStorageStock`, `/api/Inventory/GetFutureStockInfo` | `/api/Sale/GetSalebyDate`; costos con `GetReplacementCost` y `GetCurrentCost` | `/api/PurchaseOrder/List`, `/Get`, `/GetReceptionDocuments`, `/GetProviders` e `/InsertPurchaseOrder` (puede crear OC) | El token se obtiene con cliente, empresa, usuario y contraseña, así que conviene un usuario dedicado y credenciales cifradas. Sin API, hay un "Exportador de datos de OC" a Excel con pedido, recibido y pendiente por ítem, filtrable por proveedor, fecha y estado [121]. Dice tener 25 a 36 mil clientes (autodeclarado, sin verificar) |
| **Nubox** | API "Factura y Administración" [122] | No se vieron endpoints de inventario | Ventas con detalle de líneas, compras, productos, proveedores, sucursales | — | Se autentica con Bearer (token del partner) más una `X-Api-Key` por empresa; también se puede obtener credencial propia con "Integración independiente". Nubox no asesora en el uso de la API |
| **Laudus** | REST con JWT, presentada como de "acceso gratuito" [123] | Se mencionan productos y bodegas; stock no confirmado | Cotizaciones, notas de venta, clientes | No confirmado | Hay que habilitarla en la configuración del ERP |
| **Softland** | Módulo "Softland API", con una API Key por integración y un usuario exclusivo [124] | Registra movimientos de stock | Comprobantes de venta | No se mencionan | La información es del sitio argentino; en Chile no está confirmada |
| **Random, Manager** | No se encontró documentación pública [125] | — | — | — | Asumir exportación a Excel/CSV. Un CRM chileno dice integrarse con Random. Los resultados de "Manager" correspondían a Manager.io, otro producto |
| **Obuma, Kame, Relbase** | (sin verificar) | | | | El presupuesto de búsqueda se agotó |

**Implicancias:**
- La carga manual de Excel es la decisión correcta para partir. Los primeros conectores deberían ser Bsale y Defontana.
- **Bsale:** el neteo usa `quantityAvailable`, no `quantity`. No se puede suponer que habrá costo, y sin OC el plazo se pide o se infiere desde las recepciones. Los webhooks evitan consultar a cada rato. Siigo podría construir su propio módulo de reposición, o ser un socio.
  ```
  Llamadas por foto de stock = techo(N_registros / 50),  N_registros ≈ N_variantes · N_sucursales
  Ejemplo: 5.000 SKU × 3 sucursales = 15.000 registros → 300 llamadas
  ```
- **Defontana** es el único sistema chileno verificado que expone OC y recepciones, y permite crear la OC aprobada (previa confirmación del usuario). Su Excel de OC sirve desde el día 1:
  ```
  Cumplimiento del proveedor (%) = Σ cantidad recibida / Σ cantidad pedida × 100      (OC cerradas; sin anuladas; las pendientes vigentes no son incumplimiento)
  ```
- **Nubox, Laudus y Softland** tienen foco contable o de ventas. No hay que prometer un conector automático hasta validar con cada proveedor que existan endpoints de stock por bodega y de OC. Abastin pregunta si el stock se lleva en otro lado.
- **El plazo según los datos que haya:**
  - Con OC y recepciones con fecha (Defontana, Odoo): se mide directo.
  - Solo con recepciones (Bsale): se pide la fecha de la OC en la plantilla, o se usa como proxy la fecha de la factura del proveedor. Ese proxy es un límite inferior, porque no incluye la preparación.
  - Sin nada: plazo declarado o por defecto.

  Cada proveedor lleva la etiqueta "medido", "declarado" o "por defecto", con su n. La plantilla debe incluir: n° de OC, proveedor, fecha de OC, fecha de recepción, cantidad pedida y cantidad recibida [120][121][118].
- **SII como fuente universal (posterior).** Desde agosto de 2017, el Registro de Compras y Ventas lista los DTE emitidos y recibidos. El detalle por producto requiere el XML de cada DTE (respaldo ZIP desde el sistema gratuito del SII o la bandeja de intercambio) [140][121]. Fintoc da API a los documentos de los últimos 12 meses, pero solo con totales, netos e IVA, sin líneas [141]. Sirve para identificar proveedores reales, la frecuencia de compra (para estimar el ciclo) y la historia de precios. No reemplaza la fecha de la OC.
- **Exportar mínimos y máximos al ERP (posterior).** Zoho, Odoo y Bsale tienen campos de mín/máx que la pyme llena a mano y nunca recalcula [126][10]. Un archivo mensual (mínimo = s, máximo = S), en el formato de cada ERP, da valor sin conector:
  ```
  Mínimo_ERP = s      Máximo_ERP = S      (en Odoo, el ERP compara el stock pronosticado contra el mínimo) [9]
  ```

### 10.6 Dolores documentados de las pymes chilenas (sin verificar)

- **Tesis de magíster de la U. de Chile (Toso, 2022).** Los problemas de inventario que declararon las pymes encuestadas: venta perdida por quiebres 23%, descuadres de inventario 17%, proyección de la demanda 13%, procesos de importación 11%. Cita además un quiebre de alrededor de 15,7% en el retail chileno [134].
- **Tesis de la U. de Chile (2023) sobre Hidrocentro**, distribuidor ferretero familiar: el problema principal eran los quiebres, y estimó +15,6% de ventas anuales al rediseñar las compras y la gestión de proveedores [135].
- **Académico de la PUCV (marzo 2026, citado por 24horas):** entre 6% y 10% de la venta retail se pierde por quiebres, y el sobreinventario puede inmovilizar hasta 20% del capital de trabajo [136].
- **ELE-5 (cifra de segunda mano):** solo cerca de 10% de las empresas tenía sistemas de contabilidad o ventas [137]. No hay una encuesta oficial reciente sobre el uso de Excel.

**Lectura para el producto.** El dolor n.° 2 son los descuadres, o sea, datos de stock poco confiables. Si el stock está mal, el mejor motor sugiere mal. Por eso se agregan la detección de saltos de stock que no explican ni la venta ni la recepción, el conteo cíclico de los A con datos raros y un indicador de calidad de datos por sucursal (8.10 y 9.11). Las importaciones (11%) confirman que se necesitan el tránsito largo y el plazo por proveedor.

### 10.7 Implicancias comerciales

- **Precio.** Conviene cobrar por sucursales y SKU, no por valor de inventario ni por GMV, porque la pyme lo vive como un castigo a crecer [133]. Como referencia local, una tesis de la U. de Chile (2022) estimó en 27 UF/mes el precio de equilibrio de un servicio de planificación comercial para pymes de vestuario. Es un **costo de equilibrio, no la disposición a pagar** (sin verificar) [134].
- **Arranque.** Excel con perfiles de importación por ERP (plantilla mapeada a las columnas que exporta cada sistema), mapeo de columnas y CSV con punto y coma [125].
- **Diferenciadores reales del plan pagado:** reparto justo explicable, neteo de red, traspasos con costo y un copiloto en español sobre reglas deterministas [8][78][127].

---

## 11. Preguntas de Abastin en el onboarding (en orden de conversación)

Abastin no hace todas las preguntas de una vez. Los bloques A a C y las preguntas de los proveedores principales (bloque E) son necesarios para dar la primera sugerencia creíble. El resto se pregunta cuando aparece el caso (por ejemplo, la primera vez que surge un producto estacional o una OC que no llega al mínimo). La columna derecha dice qué parámetro alimenta cada respuesta.

**A. Contexto**

| # | Pregunta | Alimenta |
|---|---|---|
| 1 | Para partir, ¿qué te duele más hoy: perder ventas por quiebres, tener plata parada en bodega o el tiempo que te toma armar los pedidos? | Qué indicador va primero (8.15) |
| 2 | ¿Cuántas sucursales y bodegas tienes? ¿Hay una bodega central? ¿Esa bodega también vende directo (mesón, despacho a obra)? | Plan; DRP; D_CD (6.2) |
| 3 | ¿Qué días y en qué horario abre cada sucursal (sábados, domingos, feriados)? ¿Hubo cierres temporales, inventarios o mudanzas? | Calendario H_m; meses anómalos |
| 4 | ¿Cuántos productos activos manejas? | Plan; tamaño de la carga |

**B. Sistema y datos**

| # | Pregunta | Alimenta |
|---|---|---|
| 5 | ¿Con qué sistema vendes y llevas el stock (Bsale, Defontana, Nubox, Laudus, Softland, Random, Manager, Odoo u otro, o solo Excel)? ¿Está en la nube o instalado? ¿El stock lo llevas ahí o en otra planilla? | Perfil de importación; conector (10.5) |
| 6 | ¿Cuántos meses de ventas puedes exportar, por documento o por producto y mes? Lo ideal son 12 a 13. ¿Los primeros meses son confiables? | Semáforo; historia mínima (9.16) |
| 7 | ¿Tienes historial de stock, aunque sea a fin de cada mes? ¿Tu sistema registra los días en que un producto estuvo sin stock? | Corrección de censura hacia atrás; línea base histórica o modo sombra (3.2, 8.12) |
| 8 | ¿Tu archivo trae costo unitario y precio de venta? ¿El costo es promedio o el último? ¿Con o sin IVA? | ABC por valor, GMROI, valorización |
| 9 | ¿Exportas directo desde el sistema o el archivo pasa antes por Excel? ¿Tus códigos tienen ceros a la izquierda o son códigos de barra largos? | Controles de carga (9.2) |

**C. Stock y documentos**

| # | Pregunta | Alimenta |
|---|---|---|
| 10 | El stock que vas a subir, ¿es físico o disponible? ¿Facturas y el cliente retira después, o despachas por parcialidades? ¿Puedes exportar lo pendiente de despacho? | IP, comprometido (2.1, 9.4) |
| 11 | ¿Tu sistema permite vender con stock negativo? ¿Cuántos productos tienen hoy stock negativo? ¿Cuándo fue tu último inventario y cada cuánto cuentas, y qué productos? | Salud de datos; stock negativo (8.10, 9.3) |
| 12 | Tu archivo de ventas, ¿incluye traspasos entre sucursales, facturas entre empresas relacionadas, devoluciones, notas de crédito por descuento o consumos internos? ¿Cómo los distingo? | Mapeo de documentos (9.7, 9.8) |
| 13 | ¿Tienes mercadería en consignación, ya sea de proveedores en tu bodega o tuya en bodegas de clientes? | Exclusiones (9.14) |

**D. Productos**

| # | Pregunta | Alimenta |
|---|---|---|
| 14 | ¿Compras en una unidad y vendes en otra (caja, rollo, saco, metro, kilo)? ¿Tienes el factor de conversión por producto y proveedor? | Factor f (9.5) |
| 15 | ¿Hay productos con dos códigos (unidad y caja, o código antiguo y nuevo) o que reemplazaron a otro? ¿Se venden indistintamente o primero hay que agotar el antiguo? | Supersesión (9.6) |
| 16 | ¿Vendes kits o packs con código propio? Cuando vendes uno, ¿tu sistema descuenta los componentes o el kit tiene stock propio? | Kits (9.13) |
| 17 | ¿Qué productos no te pueden faltar nunca, porque si faltan pierdes al cliente o la venta completa? ¿Cuáles tienen que tener un mínimo en exhibición, y de cuántas unidades? | Bandera crítico; pisos (Paso 11) |
| 18 | ¿Qué productos ya no quieres tener en stock porque los vendes solo por encargo, están descontinuados o en liquidación? ¿Hay repuestos de modelos que ya casi no circulan? | Paso 1; Paso 5; TSB |
| 19 | ¿Qué familias tienen temporada y en qué meses suben? ¿Se repite igual todos los años? ¿Hasta qué fecha tiene sentido recibir mercadería de temporada? | Paso 3 |
| 20 | ¿Tienes productos con vencimiento o que se dañan o quedan obsoletos si duran mucho (adhesivos, pinturas, cemento, baterías, líquidos)? ¿Cuántos días de vida útil traen al llegar? | Vida útil (9.15); h_riesgo |
| 21 | Para los productos nuevos: ¿a qué productos actuales se parecen? ¿Cuánto esperas vender el primer mes? ¿Puedes devolverlos al proveedor si no se venden? | Paso 2 |

**E. Proveedores y compras**

| # | Pregunta | Alimenta |
|---|---|---|
| 22 | ¿Cuáles son los 5 a 10 proveedores que concentran tus compras? Empecemos configurando esos. | Orden de configuración |
| 23 | Para cada uno: ¿qué días te toma pedidos o pasa el vendedor, qué días reparte y hasta qué hora puedes pedir para que cuente ese día? ¿Juntas todo lo de ese proveedor en una sola orden? | R_t, hora de corte; (R,S) o mín-máx (2.4, Paso 8) |
| 24 | Desde que envías la OC, ¿cuántos días hábiles se demora de verdad en llegar y quedar disponible para la venta? ¿Ese plazo es confiable o varía mucho? ¿Cambia según el día en que pidas? ¿Hay épocas con más atrasos? | L declarado; σ_L (4.8) |
| 25 | ¿Algún proveedor te exige un monto mínimo por pedido o te da flete gratis sobre cierto monto? ¿Cuánto es, y cuánto te cobra de flete si no llegas? | M, F (Paso 13, 7.6) |
| 26 | ¿Vende solo por caja, display o pallet, o con un mínimo por producto? ¿Cuántas unidades trae la caja? ¿Te deja mezclar productos para completar el mínimo? | MOQ, m (7.7) |
| 27 | ¿Te ofrecen descuentos por volumen? ¿Se aplican a todo el pedido o solo a las unidades sobre el tramo? ¿Te avisan las alzas de lista con anticipación? | 7.9, 7.10 |
| 28 | ¿Importas directo? ¿Desde dónde, en contenedor completo o consolidado? ¿Cuánto demoran la producción, el tránsito y la aduana, y cuándo pagas? ¿Conoces tu costo puesto en bodega o un factor aproximado? | L_total; factor de internación (7.15, 7.16) |
| 29 | ¿Cómo envías hoy las OC (correo, WhatsApp, portal, vendedor)? ¿Quién las aprueba y desde qué monto? ¿Las registras con la fecha en que las envías, o a veces la creas cuando la mercadería ya llegó? | Estados de la OC; limpieza del plazo (7.1, 4.8) |
| 30 | ¿Registras las recepciones contra la OC, con fecha y cantidad? Cuando un proveedor entrega incompleto, ¿lo que falta llega después o se pierde? ¿Cierras los saldos que ya no van a llegar? | Tránsito; OTIF (7.2, 7.14) |
| 31 | ¿Tienes proveedores alternativos o mayoristas para urgencias, o que vendan por unidad cuando el MOQ es muy alto? ¿Puedes pedir fuera del día normal pagando más? | Opciones de MOQ_EXCESIVO; R efectivo |
| 32 | ¿Cuántas órdenes de compra alcanzas a preparar y recibir por semana sin que se desordene la bodega? ¿Cuánto te cuesta, más o menos, hacer y recibir una (tiempo de la persona, flete fijo)? Si no sabes, lo estimamos. | A; curva de intercambio (2.5) |

**F. Clientes y servicio**

| # | Pregunta | Alimenta |
|---|---|---|
| 33 | Cuando te falta un producto, ¿qué hace normalmente tu cliente: espera y le dejas el pedido pendiente, se lleva otro o se va a la competencia? ¿En qué proporción, más o menos? | c (3.2), f_p (8.3), p_perd (Paso 5) |
| 34 | ¿Tus clientes compran listas de muchos productos (maestros, constructoras, talleres)? ¿Pierdes el pedido completo si falta una línea? | Servicio de canasta (4.5) |
| 35 | ¿Registras de alguna forma las ventas perdidas o las cotizaciones que no se concretaron por falta de stock? | Fill rate medible o solo días en quiebre (8.4) |
| 36 | ¿Tienes ventas grandes puntuales (obras, licitaciones, un cliente que compró una sola vez)? ¿Las puedes reconocer por RUT, documento o vendedor? ¿Alguno compra en grande pero de forma recurrente? | Ventas especiales (3.9) |
| 37 | ¿Hiciste promociones, liquidaciones o cambios de precio importantes en los últimos 24 meses? ¿En qué fechas y en qué productos? | Exclusiones; línea base |
| 38 | ¿Cuál es tu margen bruto aproximado por familia? ¿Qué te duele más: que sobre o que falte? ¿Cambia según el tipo de producto? | b; CSL económico (Paso 10) |
| 39 | ¿Cuántas veces al año aceptas que te falte un producto importante? ¿Y uno secundario? | CSL traducido a quiebres al año (4.5) |

**G. Plata**

| # | Pregunta | Alimenta |
|---|---|---|
| 40 | ¿A qué tasa te financias (línea de crédito, factoring, crédito de proveedores, tarjeta)? Si no te financias, ¿qué rentabilidad le pedirías a esa plata? | r_capital (4.15) |
| 41 | ¿Arriendas bodega? ¿Cuánto pagas al mes en arriendo, seguros y personal de bodega? ¿Te sobra espacio o estás lleno? | h_almacenaje |
| 42 | ¿Cuánto botaste, remataste o rebajaste el último año por productos obsoletos, dañados o vencidos? ¿Cuántas mermas aparecieron en el último inventario? | h_riesgo |
| 43 | ¿Tienes un tope mensual para comprar, o un límite de crédito con proveedores? | Priorización con poca caja (7.11) |

**H. Multisucursal (plan pagado)**

| # | Pregunta | Alimenta |
|---|---|---|
| 44 | ¿Los proveedores despachan todo a la bodega central, o algunos entregan directo en las sucursales? ¿Cuáles? | Regla de abastecimiento (Paso 12) |
| 45 | ¿Quién decide hoy qué se manda a cada sucursal? ¿Cada cuánto sale el despacho desde la central, en días fijos, y cuánto se demora? ¿El transporte es propio o externo, y cuánto cuesta un viaje? | LT_tras, R_tras, C_tras (6.1, 6.7) |
| 46 | Si un producto no está en la sucursal, ¿tus clientes esperan 24 a 48 horas a que llegue desde la central? ¿Qué productos tienen que estar siempre en todas las sucursales aunque vendan poco? | Centralizar lentos; crítico local (6.6) |
| 47 | Cuando a la central no le alcanza para todas, ¿alguna sucursal tiene prioridad, o prefieres que todas queden con los mismos días de stock? | Reparto (6.5) |
| 48 | ¿Haces traspasos entre sucursales? ¿Cómo los registras (guía de traslado interno, planilla)? ¿Hay un mínimo para traspasar? ¿Qué sucursales están en la misma zona? | Traspasos (6.7) |
| 49 | ¿Tienes stock parado en alguna sucursal que no se vende hace más de 6 meses? ¿Qué haces hoy con él? | Sin movimiento; traspaso (5.4) |

**I. Medición y operación**

| # | Pregunta | Alimenta |
|---|---|---|
| 50 | Para medir el ahorro de forma justa, ¿te parece que partamos unas semanas comparando contra cómo compras hoy, o empezando con un grupo de proveedores mientras el resto queda como comparación? | Línea base (8.12) |
| 51 | Cuando cambies una cantidad sugerida, ¿te parece bien elegir el motivo con un clic (promoción, cliente grande, precio, desconfío del dato)? | FVA (8.9) |
| 52 | ¿Quién decide las compras, cuántas horas a la semana le dedica y cuántas OC emiten por semana? | Horas ahorradas en el ROI (8.11) |
| 53 | ¿Cada cuánto quieres revisar la clasificación y las políticas: cada mes o cada trimestre? | Recálculo (Paso 15) |
| 54 | ¿Usaste antes otro software de planificación o reposición? ¿Qué te gustó y por qué lo dejaste? | Posicionamiento (10.3) |

---

## 12. Brechas frente al diseño actual

Impacto: alto, medio o bajo. Etapa: 1 (incluye el plan gratis y la etapa 1 del pagado) o posterior.

| # | Tema | Qué falta | Impacto | Etapa | Cambio propuesto |
|---|---|---|---|---|---|
| 1 | Base de tiempo | No hay calendario. El 22 es un parámetro global configurable (15-31), pero no varía por mes ni por sucursal. El LT sale de restar fechas (probablemente días corridos) y se combina con DD por día hábil. El motor secundario usa semanas corridas (÷7) | Alto | 1 | Calendario por empresa y sucursal (días de atención y feriados). LT = días hábiles entre el envío y la recepción. DD_m = D_m/H_m. H_año = ΣH_m en toda fórmula anual. Un test que falle si una magnitud no está en días hábiles. Una sola base al fusionar los motores [43][61][86] |
| 2 | Tránsito y estados de la OC en el plan gratis | Sin OC no hay tránsito, y hay doble compra. Las ventanas fijas de 30/180 días hacen vencer OC atrasadas sin aviso y mantienen saldos fantasma | Alto | 1 | Borrador → Enviada → Parcial → Cerrada, Cerrada con faltante o Anulada. El borrador no cuenta pero marca "ya en borrador". La Enviada cuenta por su saldo. Atrasada con gracia máx(3; 0,2·LT). Recepciones marcadas o inferidas del salto de stock. Plantilla de OC abiertas. Ventanas solo como respaldo con alerta [85][13][62] |
| 3 | Unidades, MOQ, múltiplos y redondeo | No hay unidad base ni factor compra/venta, ni una regla de redondeo explícita | Alto | 1 | Maestro producto × proveedor con unidad de compra, factor f versionado, y MOQ y múltiplo en unidades base. Q_compra = techo(Q_base/f). A y críticos siempre hacia arriba (u = 0); C/D y lentos al más cercano (u = 0,5) con IP + q ≥ s. Validación automática de la unidad [12][89][9][19] |
| 4 | Cola larga sin política en el plan gratis | "Solo A/B compran" deja C/D en 0 sin que nadie lo haya decidido | Alto | 1 | Quitar el filtro "clases que compran". Política explícita por producto × sucursal con los Pasos 0 a 11. "No comprar" solo como decisión explícita con motivo [2][7] |
| 5 | Demanda censurada y degradación de clase | Los días sin stock entran como venta 0. Los meses completos sin stock bajan m6 y sacan a los A de la compra directa | Alto | 1 | Marcar días censurados. DD_comp = DD_obs + c·(DD_aj − DD_obs) con N_nc ≥ 20. Mes con ≥ 70% de quiebre: no confiable (fuera de σ y de m6; m6_aj). Si > 50% de la ventana está censurada, tasa de la familia o la red. Pedir historial de stock [38][39][36][78] |
| 6 | Estimación del LT | Media recortada bajo P70/P80, tope de 30 días, LT 0 aceptado, 1 muestra basta, sin variabilidad, búsqueda por "proveedor deducido" | Alto | 1 | Mediana ponderada por cantidad. Excluir solo errores y extremos sobre mediana + 3·1,4826·MAD. Jerarquía con ≥ 3 recepciones. Etiqueta medido/declarado/defecto con n. Guardar σ_L, P90 y CV_L. Buscar por el proveedor del maestro [62][86] |
| 7 | Posición sin comprometido | El motor principal usa stock + tránsito | Alto | 1 | IP única documentada. Columna opcional de comprometido o disponible. No restar dos veces (Bsale ya da el disponible). Bandera COMPROMETIDO_SIN_DATO [118][28][142] |
| 8 | R real por proveedor | CO = 5 fijo, también para el traslado CD → sucursal | Alto | 1 | Días de pedido y hora de corte por proveedor y por ruta. R_t = días hábiles hasta la próxima oportunidad. R = 5 por defecto. R_mín = H_año·M/C_anual [1][86][87][28] |
| 9 | Productos lentos con la normal | La normal más el techo duplica el stock | Alto | 1 | Si λ = DD·(R+L) < 10, Poisson en enteros; si no, normal. Quitar el techo de nivel máximo. Fill rate con denominador DD·R. Binomial negativa y gamma para después [2][36] |
| 10 | Winsorización y σ | Con MAD = 0 no recorta y los picos pasan. Con justo la mitad de ceros recorta ventas legítimas. Los meses negativos pasan. Se winsoriza antes de corregir. σ de A/B con 6 meses | Alto | 1 | Orden: censura → ventas especiales → winsorizar. Mediana y MAD sobre los meses con venta, con n+ ≥ 4. Piso de escala heurístico. Piso 0. σ con 12 meses [43][66] |
| 11 | Integridad de la carga y confianza visible | No hay controles del Excel ni semáforo, y no se avisa de datos atrasados | Alto | 1 | Códigos como texto y rechazo de "E+". Cuarentena (filas < 0,8·mediana, archivo idéntico, duplicados). Semáforo por producto × sucursal. Fecha y hora de los datos. Insignia de salud [149][142][129] |
| 12 | Movimientos que no son demanda y notas de crédito | La regla de las NC resta las correcciones de precio y suma en valor absoluto los documentos negativos. No hay reglas para traslados, consignación, RUT relacionados y consumos internos | Alto | 1 | Mapeo de documentos por empresa y ERP. NC código 3 o sin cantidad: no toca unidades. Código 1: anula. Imputar la devolución al período original. Excluir traslados, consignación y RUT relacionados. Piso 0 [140][152][143] |
| 13 | Red: compra del CD por escalón y reparto justo | La central compraría la suma de faltantes después del neteo y nunca repondría su colchón. El reparto por ranking fijo deja que la primera sucursal se lleve todo | Alto | 1 | Compra CD = máx(0, S*_esc − IP_esc). Demanda del CD = venta final + venta propia. Las sucursales protegen LT_tras + R_tras. Reparto igualando cobertura con prioridad opcional y mayores restos. Servicio del CD 97% para A/B [79][3][80][37][8] |
| 14 | Plazo de la fila del CD en importados | Posible: con abastece_cd = Sí, la fila del CD usaría el plazo de traslado (1-2 días) en vez del de importación (sin verificar) | Alto si se confirma | 1 | Verificar en `B:motor/lead_time.py:203-226`. Separar la fila que compra al proveedor de la que recibe el traslado |
| 15 | Umbrales únicos | Valores distintos para lo mismo (gracia 0,2·LT o 0,5·LT; censura 70% u 80%; 3 o 5 recepciones) | Medio | 1 | Una sola tabla de valores por defecto, configurable por empresa (ver Convenciones) |
| 16 | Completar el monto mínimo | No hay regla de relleno | Medio | 1 | Primero las obligadas; luego A/B con IP < S por cobertura creciente y tope L + 2R; fuera C/D, estacionales y vida útil corta; aceptar solo si Σ v·Δ·(h/H_año)·días < flete evitado; si no, esperar o mostrar el costo [24][26][27][28] |
| 17 | Punto de pedido coherente y catálogo | DD·LT + SS con un SS para LT + CO no corresponde a ninguna política. (s,S) y mín-máx son lo mismo | Medio | 1 | 4 modos: (R,S)/(R,s,S), mín-máx diario con s = DD(L+1) + k·σ_m·√((L+1)/H), contra pedido y mínimo fijo. Cada modo con su propio intervalo de protección [1][2][7][9] |
| 18 | Nivel de servicio: qué significa y a quién se le da | Los Z son CSL, no "porcentaje atendido". El spec rotula Z = 0 como 0% (es 50%). El servicio depende solo de la frecuencia. No hay bandera de crítico | Medio | 1 | Declarar CSL. Mostrar los quiebres al año (1−CSL)·H_año/R y el fill rate. Convertir un fill rate a k con G(k). Tabla frecuencia × valor (Paso 10). CSL económico corregido. Bandera crítico al 98%. Mostrar el +41% de SS de 95% a 99% [5][29][64] |
| 19 | Segmentación | El "ABC" es de frecuencia, no hay patrón de demanda ni histéresis, y los 27 clusters son demasiados | Medio | 1 | Llamarla "clase de frecuencia". ABC por valor (cortes 80/95, a nivel de red). ADI/CV² mensual con ≥ 4 ventas no nulas. Mapear a 4 modos y mostrar la política, no la celda. Histéresis de 2 meses. Solo meses no censurados. Sin XYZ [32][33][35][75][78] |
| 20 | Ciclo de vida y reemplazos | Solo existen NUEVO y SIN MOVIMIENTO. Los reemplazos suman sin factor y sin "use-up". No hay detección de candidatos | Medio | 1 | Estados declarados (descontinuado, liquidación, solo a pedido, reemplazado por X) con sugerido 0, motivo y días para agotar. Tabla antiguo → maestro con factor y fecha. Abastin propone vínculos. Se corta la historia de las claves reutilizadas. Sin ciclos [143][150][151] |
| 21 | Productos nuevos | La edad se cuenta desde la primera venta. No hay valor inicial ni revisión | Medio | 1 | Edad desde la primera recepción o el primer día con stock. Mínimo provisional con la venta esperada o 3-6 análogos. Pasa solo a la política calculada a los 3 meses. Alerta > 90 días hábiles [49][9] |
| 22 | Ventas puntuales de obra o licitación | La winsorización no distingue una obra única de un cliente nuevo que se queda | Medio | 1 | Columnas opcionales de documento y RUT. Candidata si q > máx(tope, 0,5·D) o un cliente > 50% del mes. Abastin confirma. Flujo de "venta especial". Con 3 o más en 12 meses, se trata como recurrente [43][60][59][153] |
| 23 | Tablero y línea base | Las métricas están nombradas pero no definidas. No hay línea base congelada. "Comprado vs sugerido" necesita emparejar líneas | Medio | 1 | 7 indicadores más la insignia (8.15). Disponibilidad ponderada solo de activos. Emparejar s a s + R con ±20%. Modo sombra de 4-8 semanas o 12 meses de historia, congelada y confirmada. Grupo de comparación [102][113][115][116] |
| 24 | Historia mínima | Con menos de 12 meses casi todo cae en D | Medio | 1 | Pedir 12-13 meses. < 3 meses: rojo. 3-11 meses: σ de baja confianza y sin subir el CSL. ≥ 12: normal [139][78] |
| 25 | Traspasos entre sucursales | No se define el excedente ni cuándo conviene traspasar | Medio | 1 | Excedente = máx(0, IP − S_origen). Solo a destinos con IP ≤ s. Pruebas de costo reactiva y proactiva. Ruta programada ≈ costo 0. Permisos y zonas. Borradores de traslado [84][78][127] |
| 26 | Priorizar cuando no alcanza la caja | Sin un orden, la pyme recorta parejo | Medio | 1 | Primero los críticos y luego por margen en riesgo / costo, con total acumulado para que la pyme corte desde abajo. Las de baja prioridad, parciales (L + R sin SS) [93] |
| 27 | Productos estacionales | Caen de clase, la winsorización les recorta el pico y el promedio anual falla. Además, los Pasos "sin movimiento" y "esporádico" los atrapan fuera de temporada | Medio | 1 | Detección con IC ≥ 0,6 en 2 años, o declarada y validada. Se evalúa **antes** de sin movimiento, esporádico y grumoso. Sin winsorizar la temporada. 0 fuera de temporada. DD del mismo mes del año anterior × F (0,7-1,3). Última fecha útil de pedido. Sin Holt-Winters por producto [56][57][144][143] |
| 28 | Costo de mantener (h) | No existe el parámetro | Bajo | 1 | Por empresa (opcional por familia): tasa + bodega (si está llena) + seguros + mermas. 25% "estimado" con sensibilidad a 15% y 35%. h_marginal para los ahorros [72][71] |
| 29 | Variabilidad del plazo en el SS | El SS supone plazo constante | Medio | Posterior | σ_{R+L} = √((R+L)·σ_d² + DD²·σ_L²) con ≥ 10 recepciones, o el CV_L del proveedor. Mostrar la confianza. Guardar los datos desde la etapa 1 [63][61] |
| 30 | Métodos para demanda intermitente | El promedio plano sobredimensiona la orden después de una venta y no reacciona si el producto muere | Medio | Posterior | SBA (α 0,05-0,2) con 4-6 ventas no nulas o más. TSB si hay obsolescencia. Binomial negativa y gamma. En la etapa 1 basta la etiqueta ADI/CV² y el corte Poisson [33][55][51][44] |
| 31 | Tendencia e índices estacionales de familia | La demanda es un promedio plano | Medio | Posterior | Holt amortiguado (φ 0,8-0,98) con ≥ 18 meses y causa confirmada. Índices de grupo (Withycombe) con r ≥ 0,7. Nunca Holt-Winters por ítem con < 24 meses ni tendencia sin amortiguar en importados [52][56][57] |
| 32 | Error del pronóstico | No se guarda lo pronosticado | Medio | Posterior (la foto de DD y σ en etapa 1) | Foto mensual de DD y σ desde la etapa 1. Después: sesgo, wMAPE y MASE bien leído (nunca MAPE), con e = F − D. Señal de rastreo. σ_e con ≥ 12 errores. Un método nuevo solo si le gana a la referencia 2 meses seguidos [45][46][48][47] |
| 33 | Importaciones | La ventana de 180 días "tapa" quiebres cercanos. El costo FOB subvalora el sobrestock | Medio | Posterior (alerta en etapa 1) | ETA por embarque. Proyección mensual a 9-12 meses. Volumen y peso del contenedor. Costo internado sin IVA recuperable, con factor por proveedor. Moneda y TC por OC. En la etapa 1, la alerta QUIEBRE_ANTES_DE_ETA [96][157][97] |
| 34 | Backtest de la política | No se puede mostrar "con esta política habrías tenido…" | Medio | Posterior | Reproducir 6-12 meses con la demanda reconstruida usando el simulador what-if existente. En la etapa 1 cumple esa función el modo sombra [47][70] |
| 35 | Descuentos y compras anticipadas | Abastin no puede evaluar "¿me conviene llevar X?" | Medio | Posterior | Regla rápida d·v·D + A·(D/Q1 − D/Q2) > h·v·(Q2 − Q1)/2. Cobertura extra ante un alza = k/(p·h) años, acotada por caja, bodega, vida útil y 3-6 meses [4][15][95][158] |
| 36 | Tope de presupuesto y OTB | No hay límite por período ni por categoría | Medio | Posterior | OTB mensual a costo. Con tope de caja activo, factor f = W/Σv·Q, equivalente a subir h [15][94] |
| 37 | Stock fantasma y conciliación | La carga diaria no se usa para controlar el registro | Medio | Posterior | Δ diario. Alerta con n ≥ 4,6/λ días sin venta con stock. Lista diaria de conteo priorizando los A [115] |
| 38 | Costo de ordenar, EOQ y pedido conjunto | No hay costo por orden, y todo se pide en cada ciclo | Bajo | Posterior | Curva de intercambio desde "cuántas OC por semana". EOQ en días para pedir cada 1, 2 o 4 ciclos (Paso 16). Los valores por defecto bastan porque la curva es plana [14][21][16] |
| 39 | Desempeño del proveedor | No se mide el cumplimiento | Bajo | Posterior | OTIF por línea contra la fecha confirmada (±1 a 3 días), fill rate del proveedor, atraso y CV_L. Ranking mensual [91][92] |
| 40 | Kits, perecibles y consignación | No hay explosión de kits, tope por vida útil ni separación de la consignación | Bajo | Posterior (detección en etapa 1) | En la etapa 1, preguntar y permitir excluir. Después, la lista de materiales (si el ERP no descuenta) y el tope Q ≤ DD·(VU − DV_min) − S_rem con alerta de MOQ [144][146][147][78] |
| 41 | Exportar mín/máx al ERP | Los ERP de las pymes tienen los campos, pero nadie los recalcula | Bajo | Posterior | Archivo mensual con mínimo = s y máximo = S en el formato de cada ERP [10][126] |

---

## 13. Errores del diseño actual detectados

### 13.1 Lo que el diseño ya hace bien (no tocar)

- La reposición hasta un nivel (order-up-to) sobre la posición (stock + tránsito), sumando venta, stock y tránsito por grupo de reemplazos, es la base correcta.
- La **estructura** del SS, Z × σ_m × √((LT + CO)/22), es la de (R,S) con intervalo L + R, y la conversión de mensual a diaria divide bien la varianza. Ver en 13.2 los puntos 1 y 17 sobre lo que falla.
- La idea de la winsorización con mediana + MAD sirve para las ventas regulares, y K = 3 está calibrado para no borrar picos legítimos.
- La jerarquía del plazo (proveedor × sucursal → proveedor → defecto) es la de Netstock, y exigir muestras y mostrar la confianza va en la dirección correcta [62].
- Centraliza los lentos (agrupación de riesgo), calcula la demanda del CD con la venta final y no con los despachos, y la **sucursal** abastecida usa el plazo de traslado. Ver el punto 16 sobre la fila del CD.
- El orden de neteo y la regla única de abastecimiento propuestos son el estándar.
- El motor secundario ya separa frecuencia, piezas y valor; tiene los modos fórmula, contra pedido y mínimo fijo; su siembra da más servicio a lo barato y frecuente (como Teunter et al. 2010); trata el servicio como dato y valida z; redondea a MOQ y múltiplo; tiene banderas e incluye el comprometido [29].
- Los códigos de motivo y la explicación paso a paso, la aritmética determinista, la configuración versionada con auditoría y el simulador what-if.
- Abastin con reglas deterministas y sin guardar sin confirmación, como Netstock, Sage Copilot y OptiGuide [127][129][131].
- La carga diaria de stock permite detectar censura, stock fantasma y recepciones probables desde el día 1. Partir con Excel calza con el mercado chileno.
- El diseño ya identifica arreglos clave: negativo = 0 con marca, ventana propia para los nuevos, sucursales con stock y sin venta visibles, listas de la empresa como configuración, un solo LT por defecto, solo meses cerrados y la serie sin winsorizar mostrada junto al promedio.

### 13.2 Errores (con la evidencia, en `motor-calculo.md`)

1. **Mezcla de unidades de tiempo.** La fórmula del SS es correcta solo si LT y CO están en días hábiles. El LT viene de restar fechas, "días(fecha_recepcion − fecha_OC)" (§3.4), con alta probabilidad en días corridos (**inferencia; confirmar en `B:motor/lead_time_proveedor.py`**). El motor principal lo trata como días hábiles (÷22) y el secundario como días corridos (÷7, §6.3): los dos motores leen distinto el mismo número. El divisor de días hábiles ya es configurable (`config_modelo_service.py:31`, rango 15-31), pero como una constante global, no como un calendario. Con 14 días corridos (10 hábiles), R = 5 y σ = 20 u/mes, el SS sube de 27 a 31 u (+12%) y la cobertura de 45 a 57 u (+27%).
2. **El plazo es una media recortada bajo el P70/P80** que descarta los atrasos. Con [2, 3, 3, 4, 5, 12] da 3,0 días (mediana 3,5, media 4,8), y 3 de 6 entregas llegan después de lo planificado. Además, el tope de 30 días elimina atrasos nacionales largos, se aceptan recepciones del mismo día de la OC (LT 0) y basta 1 muestra (§3.4).
3. **El plazo de cada fila se busca por el "proveedor deducido"** (el primero en orden alfabético), no por el proveedor que se muestra (§3.3, punto 2). Se puede terminar usando el plazo de otro proveedor.
4. **El punto de pedido DD × LT + SS** usa un SS calculado para LT + CO, así que no corresponde a ninguna política. Como gatillo diario le sobra cerca de 17% de SS (L = 10, R = 5), y como gatillo periódico le falta DD × R. Hoy es solo informativo (§3.6), pero no puede usarse como mínimo ni como s sin corregirlo.
5. **CO = 5 fijo** para todos los proveedores y también para el traslado CD → sucursal (§3.5, §5.4 punto 11).
6. **La winsorización es discontinua** (versión corregida). Con MAD = 0 no recorta nada: [1,1,1,1,1,12] deja la media en 2,83 en vez de ~1, y con más de la mitad de los meses en cero los picos pasan enteros. Con justo la mitad de los meses en cero, el tope queda mínimo: [0×6, 1, 1, 2, 2, 3, 10] da un tope de 2,72 y la media baja de 1,58 a 0,95 (−40%). Los meses negativos pasan sin piso y todo se winsoriza antes de corregir los quiebres (§3.2).
7. **La clase de frecuencia usa la venta como si fuera demanda** (versión precisada). Solo los meses **completos** sin stock bajan m6: un A con 2 de esos meses en los últimos 6 baja a B (que sigue comprando), y con 3 cae a C/D y deja de comprarse directo. Los quiebres parciales no cambian la clase, pero bajan la DD y suben la σ (§3.1 y §3.6).
8. **"Solo A/B compran; C/D se centralizan o no se compran"** deja sin compra a toda la cola larga en el plan gratis, donde no hay central. En el prototipo, la C local no compra, no queda marcada como abastecida por el CD y su demanda no entra en la compra del CD. Solo recibe traslados si al CD le sobra stock después de las sucursales prioritarias: queda subatendida, pero no totalmente fuera de la red (§3.2, §3.7 y §5.4 punto 1).
9. **El stock negativo se suma tal cual** y aumenta lo sugerido (ya identificado). Además, la corrección propuesta para los nuevos cuenta la edad "desde la primera venta", cuando debería contarla desde la primera recepción o el primer día con stock.
10. **El piso de "reposición a nivel máximo" con techo infla los lentos.** Con λ = 0,3 en R + L, la normal da S = 1,2, el techo lo lleva a 2 y Poisson al 95% da 1. El techo actúa sobre un SS que ya viene redondeado a entero, pero el resultado de 2 contra 1 se mantiene (§3.6).
11. **"Las NC restan y todo lo demás suma en valor absoluto"**: se resta como devolución una NC por corrección de precio que trae líneas de cantidad, y cualquier documento con cantidad negativa se convierte en venta (§1.2 y §2.2 punto 4).
12. **El tránsito con ventanas fijas de 30/180 días** hace que una OC atrasada deje de contar sin aviso (doble compra) y que un saldo que no llegará siga contando (quiebres). La posición del motor principal no resta el comprometido (§3.6 frente a §6.3).
13. **Los Z por clase son CSL por ciclo, no un "porcentaje atendido"**, y el spec rotula Z = 0 como "0%" cuando es un CSL de 50% (§3.5). Con R = 5, la clase A tiene unos 2,6 ciclos con quiebre al año por SKU (con H_año = 264). Presentarlo como "atiendo el 95% de lo que piden" engaña sin querer.
14. **La σ de A/B se estima con 6 meses** (error relativo ~32%), así que el SS salta de un mes a otro. Las clases B (ADI 1,5) y C (ADI 2) caen en la zona ADI ≥ 1,32 (intermitente o grumosa según CV²), donde la aproximación normal es débil. Con 6 meses la etiqueta es solo indicativa.
15. **El stock del CD no se netea y la compra neta nunca difiere de lo sugerido** (§5.4 puntos 2 y 4). La regla única de abastecimiento lo corrige, pero la compra del CD tiene que salir de la posición de escalón.
16. **(Posible, sin verificar) La fila del CD de un importado usaría el plazo de traslado.** Según §3.3, puntos 5 y 6, abastece_cd = "Sí" para los importados y, en ese caso, lt_efectivo = lt_cd_a_sucursal_dias. El nivel y el SS de la central protegerían solo 1-2 días + CO en vez del plazo de importación. Hay que revisarlo en `B:motor/lead_time.py:203-226`. Si se confirma, es grave.
17. **Sobreafirmación corregida sobre el SS.** Además de la unidad del plazo, la fórmula usa la σ de la demanda alrededor de un promedio plano en vez de la σ del error de pronóstico (sesgo documentado de hasta 30% de SS faltante y servicio hasta 10 puntos bajo la meta [46]), supone plazo constante y calcula σ sobre la serie ya recortada.

### 13.3 Correcciones aplicadas respecto de la investigación preliminar

1. La winsorización **no** "anula" a los intermitentes: con MAD = 0 no se recorta nada. El caso dañino es el de justo la mitad de los meses en cero o con pocas ventas no nulas.
2. Tamaño de muestra para σ_L: n ≥ 1 + z²/(2δ²), o sea, unas 11 recepciones para ±30% al 80% y unas 23 para ±25% al 90%, no 38 y 88.
3. Fill rate con Poisson: el denominador es DD·R, no DD·(R+L). El ejemplo del MIT vale solo con L = 0.
4. Z = 0 es un CSL de 50%, no de 0%.
5. El divisor 22 es configurable, aunque global. Que el LT esté en días corridos es una inferencia por confirmar.
6. La C local sí puede recibir traslados del CD.
7. Posible error nuevo: la fila del CD de los importados (por verificar).
8. La fórmula del SS falla también por usar la σ de la demanda y no la del error (Prak et al.).
9. CSL económico: venta perdida b/(b + h·v·T) frente a backorder 1 − h·v·T/B2.
10. El estacional se evalúa antes de "sin movimiento", "esporádico" y "grumoso".
11. Un solo umbral para lo esporádico: < 4 meses con venta. Con ≥ 4 se evalúa ADI/CV².
12. Redondeo: A y críticos con u = 0 (siempre hacia arriba, con IP + q ≥ s).
13. Censura: DD_comp = DD_obs + c·(DD_aj − DD_obs), sin aplicar además la tasa reconstruida.
14. Ejemplo de Netstock: 5 de 10 entregas después de lo planificado y P90 ≈ 20,5.
15. Ejemplo grumoso con base de tiempo fija (por mes: 80%, media 2, σ 4, S normal al 90% ≈ 7,1; por 15 días hábiles: P(0) ≈ 86% y P(≤1) ≈ 99%).
16. Base anual: H_año = ΣH_m. El 264 es una aproximación por defecto y nunca se mezcla 365 con una DD por día hábil (corregido en R_mín, el relleno del mínimo y los traspasos).
17. El ABC de Business Central (A = alto valor unitario con venta baja e irregular → Order) no es el de Silver-Pyke.
18. Solo los meses completos sin stock degradan la clase.
19. Las B y C del prototipo caen en la zona intermitente **o grumosa**, y la etiqueta con 6 meses es indicativa.
20. Signo único e = F − D. El MASE se lee como relativo al ingenuo de un paso dentro de la muestra.
21. Umbrales unificados: gracia máx(3; 0,2·LT), censura 70%, LT propio con ≥ 3 recepciones, σ_L propia con ≥ 10.

### 13.4 Pendientes de verificar en el código del prototipo

- `B:motor/lead_time_proveedor.py`: ¿el plazo está en días corridos?
- `B:motor/lead_time.py:203-226`: ¿la fila del CD de un importado usa lt_cd_a_sucursal_dias?

---

## 14. Fuentes

1. MIT OpenCourseWare, ESD.260J Logistics Systems (2006), clase 12 (revisión periódica). https://ocw.mit.edu/courses/esd-260j-logistics-systems-fall-2006/bc18dd1b2543535a61f826d00a8c6e42_lect12.pdf
2. MIT OCW, ESD.260J, clase 13 (gestión por clase, productos lentos, Silver-Pyke). https://ocw.mit.edu/courses/esd-260j-logistics-systems-fall-2006/0f257fe6c8b83a24840d9b1017491950_lect13.pdf
3. MIT OCW, ESD.260J, clase 17 (sistemas multinivel, DRP, curvas de intercambio). https://mitocw.ups.edu.ec/courses/engineering-systems-division/esd-260j-logistics-systems-fall-2006/lecture-notes/lect17.pdf
4. MIT OCW, ESD.260J, clase 8 (EOQ y descuentos). https://ocw.mit.edu/courses/esd-260j-logistics-systems-fall-2006/4851a27cb396c065d7b7c0fafa50d039_lect8.pdf
5. MITx CTL.SC1x, Key Concepts, semana 7, lecciones 1 y 2. https://courses.edx.org/asset-v1:MITx+CTL.SC1x_1+2T2015+type@asset+block/KeyConcept_Week7Lesson1.pdf ; https://courses.edx.org/asset-v1:MITx+CTL.SC1x_1+2T2015+type@asset+block/KeyConcept_Week7Lesson2.pdf
6. Xiaoxu Chen, "Introduction to inventory policy" (2026). https://xiaoxuchen.github.io/2026-01-03/introduction-inventory-policy
7. Microsoft Learn, Business Central: best practices for reordering policies. https://learn.microsoft.com/en-us/dynamics365/business-central/setup-best-practices-reordering-policies
8. Microsoft Learn, Business Central: design details, transfers in planning. https://learn.microsoft.com/en-us/dynamics365/business-central/design-details-transfers-in-planning
9. Odoo 18, documentación: reglas de reorden y reabastecimiento. https://www.odoo.com/documentation/18.0/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment/reordering_rules.html ; https://www.odoo.com/documentation/18.0/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment.html
10. Foro de Odoo: historia de ventas y mín/máx de reorden. https://www.odoo.com/da_DK/forum/hjælp-1/sales-history-reordering-min-and-max-quantities-249710
11. Odoo 17, documentación: reabastecer almacenes. https://www.odoo.com/documentation/17.0/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment/resupply_warehouses.html
12. Odoo 19, documentación: unidades de medida. https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/product_management/configure/uom.html
13. Odoo 11, recepción y backorder; Hibou, recepción de productos; módulo purchase_order_receipt_status. https://www.odoo.com/documentation/user/11.0/purchase/purchases/rfq/reception.html ; https://hibou.io/docs/purchase-27/receiving-products-965 ; https://apps.odoo.com/apps/modules/19.0/purchase_order_receipt_status
14. Georgia Tech ISyE, IE6201, solución de la tarea 1 (EOQ, pedido conjunto). https://www2.isye.gatech.edu/~spyros/courses/IE6201/Spring-07/Hw1-sol.pdf
15. Bilkent University, IE102, capítulos 4-2 (restricciones, Lagrange) y 4-3 (EOQ, descuentos). https://courses.ie.bilkent.edu.tr/ie102/wp-content/uploads/sites/7/2020/11/Chapter-4-2.pdf ; https://courses.ie.bilkent.edu.tr/ie102/wp-content/uploads/sites/7/2020/11/Chapter-4-3.pdf
16. Roundy (1988), Operations Research 36(4), políticas en potencias de dos. https://pubsonline.informs.org/doi/fpi/10.1287/opre.36.4.570
17. Capítulo de Springer sobre costos de inventario. https://ideas.repec.org/h/spr/sptchp/978-81-322-1970-5_5.html
18. Kiesmüller, de Kok y Dabia (2011), revisión periódica con cantidad mínima de pedido. https://research.tue.nl/en/publications/single-item-inventory-control-under-periodic-review-and-a-minimum/
19. Lokad: MOQ; problema general de MOQ (2016); MOQ multirreferencia (2023). https://www.lokad.com/minimum-order-quantity-moq/ ; https://www.lokad.com/blog/2016/1/18/solving-the-general-moq-problem/ ; https://www.lokad.com/blog/2023/6/26/inventory-management-under-the-constraint-of-multi-reference-minimal-order-quantities/
20. Zhao y Katehakis (2006); Zhou, Zhao y Katehakis (2007), heurística con MOQ. https://www.cambridge.org/core/product/6F2869AF67BF1C8C7A681DDA0D493460 ; https://econpapers.repec.org/RePEc:eee:proeco:v:106:y:2007:i:2:p:523-531
21. Silver (1976), Management Science 22(12), reposición conjunta. https://ideas.repec.org/a/inm/ormnsc/v22y1976i12p1351-1361.html
22. Revisión sobre reposición conjunta y can-order (Redalyc). https://www.redalyc.org/journal/3967/396751070001/396751070001.pdf
23. Atkins e Iyogun (1988), Management Science 34(6). https://pubsonline.informs.org/doi/10.1287/mnsc.34.6.791
24. Johansen y Melchiors (2003), can-order frente a periódica (IAOR). https://www.iaorifors.com/paper/43174
25. Heurística de reposición conjunta (Aarhus, 2017); IJPE 209 (2019) 164-171. https://pure.au.dk/ws/files/135816324/Heuristic_joint_replinishment_policy_AM_2017.pdf ; https://econpapers.repec.org/RePEc:eee:proeco:v:209:y:2019:i:c:p:164-171
26. Netstock: top-up orders; supplier constraints. https://intercom.help/netstock/en/articles/12557360-top-up-orders-explained ; https://intercom.help/netstock/en/articles/12135977-supplier-constraints-explained
27. Logio: extensión de pedido por monto mínimo del proveedor. https://staropramen.logio.cz/wizard/docs/en/050_replenishment/05_suggested_order_extension/moq_supplier/
28. Infor SX.e: disponible neto de compra, ciclo de revisión y line point. https://docs.infor.com/sxe/2021.x/en-us/sxolh/ubm1503926082134.html ; https://docs.infor.com/sxe/2021.x/en-us/sxolh/cre1503926098594.html
29. Teunter, Babai y Syntetos (2010), ABC classification: service levels and inventory costs. https://orca.cardiff.ac.uk/id/eprint/39924/ ; https://research.rug.nl/en/publications/abc-classification-service-levels-and-inventory-costs ; https://onlinelibrary.wiley.com/doi/abs/10.1111/j.1937-5956.2009.01098.x ; https://salford-repository.worktribe.com/output/1440269/abc-classification-service-levels-and-inventory-costs
30. Cardós et al., revisión del problema de inventario multiítem (RiuNet). https://riunet.upv.es/bitstream/10251/176395/1/Cardosde-la-Fuente-AragonRos-McDonnell%20-%20Multi-item%20Inventory%20Problem%20Literature%20Review%20and%20a%20Pro....pdf
31. Teunter, Syntetos y Babai (2017), EJOR 259. https://ideas.repec.org/a/eee/ejores/v259y2017i3p917-925.html ; https://econpapers.repec.org/RePEc:eee:ejores:v:259:y:2017:i:3:p:917-925
32. Paquete R m5: tipos de demanda (cortes SBC). https://search.r-project.org/CRAN/refmans/m5/html/m5_demand_type.html
33. Syntetos, Boylan y Croston (2005), clasificación de la demanda (Lancaster). https://eprints.lancs.ac.uk/id/eprint/73095
34. Kostenko y Hyndman (2006), JORS 57. https://ideas.repec.org/a/pal/jorsoc/v57y2006i10d10.1057_palgrave.jors.2602211.html
35. SAJIE 21(2); Metricgate, demanda intermitente. https://scielo.org.za/pdf/sajie/v21n2/11.pdf ; https://metricgate.com/docs/intermittent-demand-syntetos/
36. frePPLe: pronóstico con datos faltantes; parámetros; distribuciones para demanda lenta. https://frepple.com/docs/current/examples/forecasting/forecast-with-missing-data.html ; https://frepple.com/docs/current/model-reference/parameters.html ; https://frepple.com/?p=13236
37. frePPLe: fair share (reparto justo). https://frepple.com/docs/current/examples/distribution/fair-share.php
38. Netstock: compensación de venta perdida. https://help.netstock.com/en/articles/12505397-forecast-sales-history-lost-sales-compensation
39. Bell (2000), JORS 51. https://ideas.repec.org/a/pal/jorsoc/v51y2000i3d10.1057_palgrave.jors.2600877.html
40. Nahmias (1994), Naval Research Logistics 41. https://ideas.repec.org/a/wly/navres/v41y1994i6p739-757.html
41. arXiv 2407.17920 (modelos de demanda censurada). https://arxiv.org/abs/2407.17920
42. FreshRetailNet, arXiv 2505.16319. https://arxiv.org/abs/2505.16319
43. Hyndman y Athanasopoulos, Forecasting: Principles and Practice (fpp3), secciones missing-outliers, transformations, ses, accuracy, tscv, holt, holt-winters, stlfeatures y counts. https://otexts.com/fpp3/
44. Kolassa, Rostami-Tabar y Siemsen, Demand Forecasting for Executives and Professionals, secciones intermittent, quality, knowts, simple-methods y tsfeatures. https://dfep.netlify.app/sec-intermittent ; https://dfep.netlify.app/sec-quality
45. Hyndman y Koehler (2006), IJF. https://www.doi.org/10.1016/J.IJFORECAST.2006.03.001
46. Prak, Teunter y Syntetos (2017), EJOR 256. https://econpapers.repec.org/RePEc:eee:ejores:v:256:y:2017:i:2:p:454-461 ; https://orca.cardiff.ac.uk/id/eprint/92130/
47. Kourentzes (2013) y (2014), Lancaster. https://eprints.lancs.ac.uk/id/eprint/61613 ; https://eprints.lancs.ac.uk/id/eprint/69640
48. Señal de rastreo: Wikipedia; SAP Help 4.6C. https://en.wikipedia.org/wiki/Tracking_signal ; https://help.sap.com/saphelp_46C/helpdata/EN/7d/c27422454011d182b40000e829fbfe/content.htm
49. Goodwin et al. (2013), analogías (Bath); Forecast Pro, por analogía. https://researchportal.bath.ac.uk/en/publications/the-use-of-analogies-in-forecasting-the-annual-sales-of-new-elect/ ; https://forecastpro.com/Resource-Center/v14/Documentation/pages/by-analogy.html
50. Hyndman, "Short time series" (blog). https://robjhyndman.com/hyndsight/short-time-series/
51. Nixtla statsforecast, modelos. https://nixtlaverse.nixtla.io/statsforecast/src/core/models.html.md
52. Gardner, tendencia amortiguada (Strathprints). https://strathprints.strath.ac.uk/25636/
53. Petropoulos y Kourentzes (2015) / IMAPA (Lancaster). https://eprints.lancs.ac.uk/id/eprint/69427
54. Nikolopoulos et al. (2011), ADIDA (Bath). https://researchportal.bath.ac.uk/en/publications/an-aggregate-disaggregate-intermittent-demand-approach-adida-to-f/
55. Teunter, Syntetos y Babai (2011), TSB, EJOR 214; Cardiff 65452. https://econpapers.repec.org/RePEc:eee:ejores:v:214:y:2011:i:3:p:606-615 ; https://orca.cardiff.ac.uk/id/eprint/65452/
56. Hyndman y Kostenko (2007), Foresight. https://ideas.repec.org/a/for/ijafaa/y2007i6p12-15.html
57. Boylan et al. (2014), índices estacionales de grupo. https://eprints.lancs.ac.uk/id/eprint/72966/ ; https://link.springer.com/article/10.1057/jors.2012.126
58. Forecast Pro, enfoque estacional de arriba hacia abajo. https://www.forecastpro.com/?p=9312
59. Oracle JD Edwards, historia de órdenes de venta. https://docs.oracle.com/cd/E59116_01/doc.94/e58768/ch_ww_sales_ord_hist.htm
60. SAS (Chase), "Stop cleansing your historical shipment data". https://blogs.sas.com/content/sascom/2015/05/26/stop-cleansing-your-historical-shipment-data
61. Arkieva: safety stocks parte 9; CV como guía; CSL frente a fill rate. https://arkieva.com/blog/a-journey-through-safety-stocks-part-9/ ; https://arkieva.com/blog/using-coefficient-of-variation-as-a-guide-for-safety-stocks/ ; https://arkieva.com/?p=9332 ; https://arkieva.com/blog/cycle-service-level-versus-fill-rate-service-level-part-two/
62. Netstock: lead time medido frente a promedio; integridad y exclusiones de datos de OC; límites de riesgo de proveedor. https://intercom.help/netstock/en/articles/12679330-measured-vs-average-lead-time-explained ; https://help.netstock.com/en/articles/12470490-purchase-order-data-integrity-explained ; https://intercom.help/netstock/en/articles/12495832-purchase-order-data-exclusions-explained ; https://intercom.help/netstock/en/articles/12505513-supplier-risk-limits-lead-time-cut-off
63. Chopra, Reinhardt y Dada, variabilidad del lead time (Kellogg). https://www.kellogg.northwestern.edu/faculty/chopra/htm/research/lead-timejuly31-2003.pdf
64. ILOS: CSL e IFR, cómo convertir el nivel de servicio. https://en.ilos.com.br/csl-e-ifr-como-converter-o-nivel-de-servico/
65. CWI, modelo (R,S); RiuNet 35654. https://www.cwi.nl/documents/199631/BIM_RS-model.pdf ; https://riunet.upv.es/handle/10251/35654?show=full
66. Bland (York), error estándar de la desviación estándar. https://www-users.york.ac.uk/~mb55/meas/seofsw.htm
67. Metricgate (revisión periódica, stock base periódico, calculadora de SS, agrupación de riesgo); Cleverence (cálculo de SS); InventoryHero (variabilidad del lead time). https://metricgate.com/docs/periodic-review-policy/ ; https://metricgate.com/docs/base-stock-policy-periodic-review/ ; https://metricgate.com/docs/safety-stock-calculator/ ; https://metricgate.com/docs/eppen-risk-pooling-aggregation/ ; https://www.cleverence.com/articles/for-business/inventory-safety-stock-calculation-5831/ ; https://www.inventoryhero.ai/blog/lead-time-variability
68. Teunter, Syntetos y Babai (2010), EJOR 203 (binomial compuesta); Lengu et al. (2014), EJOR. https://ideas.repec.org/a/eee/ejores/v203y2010i3p619-624.html ; https://orca.cardiff.ac.uk/65447/1/Lengu%20et%20al%20%282014%20-%20EJOR%29.pdf
69. IBM Research RC23038 (gamma); DTIC ADA089184 (distribución de lead times). https://dominoweb.draco.res.ibm.com/reports/rc23038.pdf ; https://apps.dtic.mil/sti/pdfs/ADA089184.pdf
70. Hasni et al. (2019), IJPE 209; Gardner y Koehler (2005); patente US 6.205.431. https://econpapers.repec.org/RePEc:eee:proeco:v:209:y:2019:i:c:p:20-29 ; https://www.bauer.uh.edu/egardner/3301H%20Operations%20Management/ESG%20Publications/2005%20Bootstrapping.pdf ; https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/6205431
71. Costo de mantener: Six Sigma DSI; Cleverence; MRPeasy; Reliamag. https://sixsigmadsi.com/glossary/carrying-costs/ ; https://www.cleverence.com/articles/for-business/carrying-cost-of-inventory-4827/ ; https://www.cleverence.com/articles/for-business/calculate-carrying-cost-of-inventory-4827/ ; https://www.mrpeasy.com/blog/carrying-cost ; https://reliamag.com/guides/spare-parts-inventory-carrying-cost-benchmarks/
72. Lambert y Mentzer (1979), en la línea de La Londe y Lambert (1977). https://www.emerald.com/insight/content/doi/10.1108/eb014398/full/html
73. Emol (07-11-2025), tasa de créditos comerciales del Banco Central. https://www.emol.com/noticias/Economia/2025/11/07/1182587/tasa-interes-creditos-hipotecarios.html
74. Wikipedia, ABC analysis. https://en.wikipedia.org/wiki/ABC_analysis
75. Lokad, ABC-XYZ analysis. https://www.lokad.com/abc-xyz-analysis-inventory
76. Segmentación, fuentes secundarias: SCM Dojo; EazyStock (blog ABC-XYZ); IEOM 2022; Cleverence. https://www.scmdojo.com/blog/abc-xyz-analysis-complete-guide/ ; https://eazystock.com/blog/abc-xyz-inventory-analysis-and-why-it-adds-value ; https://ieomsociety.org/proceedings/2022nigeria/70.pdf ; https://www.cleverence.com/articles/for-business/inventory-classification-methods-4721/
77. FSN: Cleverence; Sage Software India; Kladana. https://www.cleverence.com/articles/for-business/fsn-analysis-in-inventory-management-4827/ ; https://www.sagesoftware.co.in/blogs/fsn-analysis-in-inventory-management ; https://www.kladana.com/blog/templates/fsn-analysis-inventory-management/
78. GMDH Streamline, documentación (ABC, dos niveles, centro de distribución, traspasos, conexión a planillas, quiebres, vida útil). https://gmdhsoftware.com/documentation-sl/abc-analysis ; https://gmdhsoftware.com/documentation-sl/two-echelon-planning ; https://gmdhsoftware.com/documentation-sl/distribution-center ; https://gmdhsoftware.com/documentation-sl/intersite-optimization ; https://gmdhsoftware.com/documentation-sl/inventory-optimization-via-inter-store-transfers ; https://gmdhsoftware.com/documentation-sl/spreadsheet-connection-guide ; https://gmdhsoftware.com/documentation-sl/accounting-for-stockouts ; https://gmdhsoftware.com/documentation-sl/products-with-shelf-life
79. Clark y Scarf (1960), Management Science 6(4). https://econpapers.repec.org/RePEc:inm:ormnsc:v:6:y:1960:i:4:p:475-490
80. SAPinsider: plan de distribución en SAP APO cuando la demanda supera la oferta. https://sapinsider.org/articles/manage-a-distribution-plan-in-a-supply-chain-model-in-sap-apo-when-demand-exceeds-supply/
81. Infor M3, fair share. https://docs.infor.com/m3udi/16.x/en-us/m3beud/scexechs/gdd1567529734675.html
82. Encyclopedia.com, DRP; IAOR 3962. https://encyclopedia.com/management/encyclopedias-almanacs-transcripts-and-maps/distribution-and-distribution-requirements-planning ; https://iaorifors.com/paper/3962
83. Maister (1976), ley de la raíz cuadrada; Wikipedia, risk pooling. https://emerald.com/insight/content/doi/10.1108/eb014428/full/html ; https://en.wikipedia.org/wiki/Risk_pooling
84. Paterson, Kiesmüller, Teunter y Glazebrook (2011), traspasos laterales. https://research.tue.nl/en/publications/inventory-models-with-lateral-transshipments-a-review/ ; https://eprints.lancs.ac.uk/id/eprint/45669
85. Microsoft Learn, D365 SCM: aprobación y confirmación de OC; sobre y subentrega; fecha de entrega de la OC. https://learn.microsoft.com/en-us/dynamics365/supply-chain/procurement/purchase-order-approval-confirmation ; https://learn.microsoft.com/en-us/training/modules/process-purchase-orders-dyn365-supply-chain-mgmt/5-over-under-delivery ; https://learn.microsoft.com/en-us/dynamics365/finance/public-sector/po-delivery-date
86. Lokad docs, cálculo de lead times. https://docs.lokad.com/legacy/calculating-the-lead-times/
87. Oracle Retail Merchandising: reposición; aprobación (rplapprv); escalamiento por restricciones del proveedor; guía de operaciones RMS. https://docs.oracle.com/en/industries/retail/retail-merchandising-foundation-cloud/latest/rmsoa/replenishment.htm ; https://docs.oracle.com/en/industries/retail/retail-merchandising-foundation-cloud/21.0/rmsoa/approve-replenishment-orders-rplapprv.htm ; https://docs.oracle.com/en/industries/retail/retail-merchandising-foundation-cloud/21.0/rmsoa/scale-purchase-orders-based-supplier-constraints-supcnstr.htm ; https://docs.oracle.com/cd/E79623_01/rms/pdf/160024/html/operations_guide1/rms-replenishment.htm
88. Zhou, Katehakis y Zhao (2009), EJOR 196. https://econpapers.repec.org/RePEc:eee:ejores:v:196:y:2009:i:1:p:186-197
89. SAP Help: perfiles de redondeo; SAP Learning, cálculo del tamaño de lote. https://help.sap.com/saphelp_scm700_ehp02/helpdata/en/af/2fc95360267614e10000000a174cb4/content.htm ; https://help.sap.com/saphelp_scm700_ehp02/helpdata/en/be/30c95360267614e10000000a174cb4/content.htm ; https://learning.sap.com/courses/consumption-based-planning-and-forecasting-in-sap-cloud-erp/understanding-the-lot-size-calculation
90. Control óptimo de inventario con prepacks, política (R, nQ). https://typeset.io/pdf/optimal-inventory-control-with-retail-pre-packs-qu6f8ywhpq.pdf
91. OTIF: McKinsey; Manutan; Simfoni; Tacto. https://www.mckinsey.com/capabilities/operations/our-insights/defining-on-time-in-full-in-the-consumer-sector ; https://www.manutan.com/blog/en/optimisation-levers/otif-definition-issues-to-streamlined-procurement ; https://simfoni.com/glossary/on-time-in-full-otif/ ; https://www.tacto.ai/en/procurement-glossary/on-time-in-full-otif
92. Netstock: supply risk offset. https://intercom.help/netstock/en/articles/12135853-supply-risk-offset-explained
93. Naval Postgraduate School (1988), análisis marginal; arXiv 2301.02662; Intuendi. https://calhoun.nps.edu/entities/publication/2b76cfc3-305f-42c1-bae1-7914cfa6f7cc ; https://arxiv.org/abs/2301.02662 ; https://intuendi.com/blog/how-to-increase-the-roi-with-budget-limitations/
94. Open-to-buy: Hyperbots; Eightx; Blastramp; Inventory Planner. https://www.hyperbots.com/glossary/open-to-buy-formula ; https://eightx.co/blog/what-is-open-to-buy ; https://blastramp.com/open-to-buy-planning-for-apparel-brands-formula-and-seasonal-example/ ; https://www.inventory-planner.com/buying-budgets-with-open-to-buy-tools/
95. EOQ y descuentos: stockpyl; Wikipedia, EOQ; Emerald JM2 (2013). https://stockpyl.readthedocs.io/en/stable/api/seio/eoq.html ; https://en.wikipedia.org/wiki/Economic_order_quantity ; https://emerald.com/insight/content/doi/10.1108/JM2-07-2013-0029/full/html
96. Schreibfeder (2010), Contractor Supply Magazine, importaciones de plazo largo. https://contractorsupplymagazine.com/pages/Current-Issue---Jon-Schreibfeder-JuneJuly-2010.php
97. Tránsito marítimo Asia–Chile: iContainers; Chilat; Tonlexing. https://www.icontainers.com/es/transporte-maritimo/chile/ ; https://www.chilat.com/blog/1995331734614183938 ; https://www.tonlexing.com/es/sea-freight-from-china-to-chile/
98. Costo puesto en bodega: Doss; Soluparts; Cofactr. https://www.doss.com/glossary/landed-cost ; https://soluparts.com/?p=405839 ; https://www.cofactr.com/articles/beyond-the-quote-how-cofactr-calculates-true-landed-cost
99. alphaXiv 2607.18530 (lead times censurados, modelos de supervivencia). https://www.alphaxiv.org/abs/2607.18530.md
100. Stanford GSB, stochastic inventory theory; Wikipedia, base stock model. https://www.gsb.stanford.edu/faculty-research/working-papers/stochastic-inventory-theory ; https://en.wikipedia.org/wiki/Base_stock_model
101. Definiciones de fill rate: Lokad; Wikipedia, service level; NC State SCRC. https://www.lokad.com/fill-rate-definition/ ; https://en.wikipedia.org/wiki/Service_level ; https://scm.ncsu.edu/?p=479
102. Gruen, Corsten y Bharadwaj (2002), estudio mundial de quiebres: FMI; HBR (2004); Progressive Grocer; Emerald. https://www.fmi.org/newsroom/news-archive/view/2002/10/14/new-industry-study-explores-root-causes-of-global-out-of-stock-dilemma ; https://hbr.org/2004/05/stock-outs-cause-walkouts ; https://progressivegrocer.com/study-75-percent-global-out-stock-issues-must-be-corrected-retail ; https://www.emeraldinsight.com/doi/abs/10.1108/09590550310507731
103. Venta perdida en la práctica: demand-planning.com; StockIQ. https://demand-planning.com/2020/04/13/how-do-i-calculate-lost-sales-from-a-stockout/ ; https://support.stockiqtech.com/hc/en-us/articles/360022161173
104. Demanda censurada, fuentes académicas: Jain, Rudi y Wang (2015), OR 63; Amjad y Shah (2017); Lancaster STOR-i. https://econpapers.repec.org/RePEc:inm:oropre:v:63:y:2015:i:1:p:134-150 ; https://par.nsf.gov//servlets/purl/10066022 ; https://www.lancaster.ac.uk/stor-i-student-sites/tessa-wilkie/2020/03/23/censored-demand/
105. Rotación y DOI: Wall Street Prep; Cleverence. https://www.wallstreetprep.com/knowledge/inventory-turnover-days-inventory-outstanding/ ; https://www.cleverence.com/articles/for-business/inventory-turnover-in-days-4827/
106. GMROI: Fathom; SPS Commerce; Slimstock. https://www.fathomhq.com/kpi-glossary/gross-margin-return-on-inventory ; https://www.spscommerce.com/community/articles/what-is-gross-margin-return-on-inventory-investment-gmroi ; https://www.slimstock.com/blog/gmroi-gross-margin-return-on-investment/
107. Exceso y obsolescencia: Cleverence; DemandCaster; repositorio U. de Chile (2250/193114). https://www.cleverence.com/articles/for-business/excess-and-obsolete-inventory-6382/ ; https://www.demandcaster.com/?p=520 ; https://repositorio.uchile.cl/handle/2250/193114
108. ROI de inventario: EazyStock; ToolsGroup; MoreOptimal. https://www.eazystock.com/uk/blog-uk/what-is-inventory-roi-and-why-does-it-matter-for-better-stock-decisions/ ; https://www.toolsgroup.com/blog/inventory-optimization-roi-guide/ ; https://moreoptimal.com/?p=3496
109. Casos de Netstock (casestudies.com): Tuffy, Best Vinyl, Imdex, Seaga, Eustralis. https://www.casestudies.com/company/netstock/case-study/tuffy-halves-its-inventory-value-with-netstock ; https://www.casestudies.com/company/netstock/case-study/best-vinyl-reduces-its-inventory-value-by-50 ; https://www.casestudies.com/company/netstock/case-study/imdex-minerals-reduce-inventory-value-by-35-with-netstock ; https://www.casestudies.com/company/netstock/case-study/seaga-reduces-its-inventory-value-by-200-000 ; https://www.casestudies.com/company/netstock/case-study/eustralis-achieves-a-35-reduction-in-inventory-in-7-months
110. Casos de Slimstock: Prodalam, Petroautos, Jean Heybroek, Emasa, Implementos, Preunic. https://www.casestudies.com/company/slimstock/case-study/prodalam-boosts-supply-chain-planning-with-slim4 ; https://www.slimstock.com/customers/petroautos/ ; https://www.casestudies.com/company/slimstock/case-study/jean-heybroek-focuses-on-supplier-reliability ; https://www.casestudies.com/company/slimstock/case-study/emasa-increases-availability-and-reduces-inventory-with-slim4 ; https://www.casestudies.com/company/slimstock/case-study/implementos-sa-ready-to-take-on-new-challenges-with-slim4 ; https://www.casestudies.com/company/slimstock/case-study/preunic-partners-with-slimstock-to-strengthen-supply-chains-in-the-beauty-retail-sector
111. RELEX (supermercados; Suomalainen Kirjakauppa); CORDIS 726825 (NexGenFSCM); SDCExec (Aberdeen 2005). https://relexsolutions.com/industries/retail/grocery ; https://www.relexsolutions.com/suomalainen-kirjakauppa-has-attained-increased-efficiency-and-availability-in-its-stores-using-relexs-solutions/ ; https://www.cordis.europa.eu/project/id/726825/reporting ; https://www.sdcexec.com/sourcing-procurement/news/10357920/aberdeen-strategy-and-research-overly-simplistic-inventory-management-seen-yielding-flabby-supply-chains
112. Controles sintéticos generalizados (Tianyi Peng); patente US 11.526.824. https://tianyipeng.github.io/Resources/GSC.pdf ; https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11526824
113. Fildes, Goodwin, Lawrence y Nikolopoulos (2009), IJF 25. https://econpapers.repec.org/RePEc:eee:intfor:v:25:y:2009:i:1:p:3-23
114. Forecast Value Added: SAS (Gilliland); Foresight 29; arXiv 2012.03854. https://blogs.sas.com/content/forecasting/2013/07/05/forecast-value-added-qa-part-6 ; https://forecasters.org/wp-content/uploads/FVA_A-Reality-Check_Foresight29.pdf ; https://arxiv.org/pdf/2012.03854
115. DeHoratius y Raman (2008), Management Science 54(4); Raman, DeHoratius y Ton (2001), California Management Review. https://pubsonline.informs.org/doi/10.1287/mnsc.1070.0814 ; https://econpapers.repec.org/RePEc:inm:ormnsc:v:54:y:2008:i:4:p:627-641 ; https://cmr.berkeley.edu/2001/05/43-3-execution-the-missing-link-in-retail-operations/
116. EazyStock, KPI de inventario. https://www.eazystock.com/optimize/inventory-kpis/
117. Syntetos, Nikolopoulos y Boylan (2010), IJF 26; EconBiz. https://ideas.repec.org/r/eee/intfor/v26yi1p134-143.html ; https://www.econbiz.de/Record/judging-the-judges-through-accuracy-implication-metrics-the-case-of-inventory-forecasting/10008507402
118. Bsale, documentación de la API: stocks, documentos, webhooks. https://docs.bsale.dev/stocks ; https://docs.bsale.dev/documentos ; https://docs.bsale.dev/webhooks
119. Siigo compra Bsale (Infomercado); La República (04-09-2025). https://infomercado.pe/siigo-compra-la-chilena-bsale-y-alista-us100-millones-para-crecer-en-la-region/ ; https://larepublica.pe/economia/2025/09/04/bsale-busca-digitalizar-a-2000-pymes-en-peru-y-facturar-us15-millones-en-2025-hnews-136872
120. Defontana, API (Swagger) y SDK. https://api.defontana.com/swagger/v1/swagger.json ; https://packagist.org/packages/defontana/sdk
121. Defontana, ayuda: exportador de datos de OC; respaldo de XML desde el SII; Revista Economía (clientes). https://intercom.help/defontanaerp/es/articles/14486628-exportador-de-datos-de-ordenes-de-compra-oc ; https://intercom.help/defontanaerp/es/articles/4959105-respaldo-xml-desde-el-servicio-gratuito-del-sii ; https://www.revistaeconomia.com/ceo-de-defontana-advierte-importancia-de-las-fintech-b2b-para-el-crecimiento-y-competitividad-de-las-pymes-en-chile-y-latam/
122. Nubox: documentación de la API; creación de credenciales. https://developers.nubox.com/api-docs ; https://help.nubox.com/es/articles/7979692-como-crear-tus-credenciales-api-en-contabilidad
123. Laudus, API. https://laudus.cl/api/ ; https://laudus.cl/ayuda/api/
124. Softland: Softland API (Argentina); compras e inventario (Chile). https://softland.com/ar/?p=35464 ; https://softland.com/cl/productos/softland-erp/compras-e-inventario/
125. Random y Manager: ComparaSoftware; PortalERP (IMPULSA); foro Manager.io. https://www.comparasoftware.com/random-erp ; https://portalerp.com/cl/noticia/impulsa-suite-el-exito-de-la-integracion-erp-crm-en-chile ; https://forum.manager.io/t/manager-integration-with-webshop/15992
126. Zoho Inventory: replenishments; nivel de reorden; precios. https://www.zoho.com/us/inventory/help/items/replenishments.html ; https://www.zoho.com/us/inventory/kb/items/item-reorder.html ; https://www.zoho.com/inventory/pricing/
127. Netstock: AI Opportunities; AI pack; integraciones. https://help.netstock.com/en/articles/12457119-ai-opportunities-feature ; https://www.netstock.com/blog/netstock-unveils-new-ai-pack-transforming-supply-chain-visibility-and-decision-making-for-smbs/ ; https://www.netstock.com/integrations/
128. TechCrunch (28-08-2025), Netstock e IA para pequeñas empresas. https://techcrunch.com/2025/08/28/how-a-16-year-old-company-is-easing-small-businesses-into-ai/
129. Inventory Planner (Sage): Sage Copilot; precios; reseñas en Shopify App Store y Software Advice. https://help.inventory-planner.com/en/articles/13843704-sage-copilot-for-inventory-planner ; https://www.inventory-planner.com/pricing/ ; https://apps.shopify.com/inventory-planner ; https://www.softwareadvice.com/scm/inventory-planner-profile/reviews/
130. Prediko, precios; Cogsy (Shopify App Store). https://www.prediko.io/pricing ; https://apps.shopify.com/cogsy
131. OptiGuide, Microsoft Research (2023); arXiv 2307.03875. https://www.microsoft.com/en-us/research/publication/large-language-models-for-supply-chain-optimization/ ; https://arxiv.org/abs/2307.03875v2
132. Reseñas en G2 y Software Advice: Netstock, EazyStock, GMDH Streamline. https://www.g2.com/products/netstock/ ; https://www.softwareadvice.com.au/software/74742/netstock ; https://www.g2.com/products/eazystock/reviews_and_filters ; https://www.g2.com/products/gmdh-inc-streamline/reviews
133. Páginas de precios y modelos de cobro: SelectHub (Netstock), EazyStock, GMDH, Lokad (servicio y contrato), Cin7 ForesightAI. https://www.selecthub.com/p/supply-chain-planning-software/netstock ; https://www.eazystock.com/pricing/ ; https://gmdhsoftware.com/pricing/ ; https://www.lokad.com/inventory-optimization-as-a-service/ ; https://www.lokad.com/contractual-agreement/ ; https://cin7.com/foresightai
134. Tesis de magíster, Universidad de Chile (2022), pymes y planificación (2250/187956). https://repositorio.uchile.cl/handle/2250/187956
135. Tesis, Universidad de Chile (2023), Hidrocentro (2250/194876). https://repositorio.uchile.cl/handle/2250/194876
136. 24horas (marzo 2026), quiebres de stock y sobreinventario en el retail. https://www.24horas.cl/actualidad/economia/quiebres-de-stock-y-sobreinventario-presionan-al-retail-planificacion-datos-empresas
137. ComputerWeekly en Español, panorama del ERP en América Latina (ELE-5). https://www.computerweekly.com/es/cronica/Panorama-del-uso-del-ERP-empresarial-en-America-Latina
138. Ecosistema Startup, Celes levanta US$5M. https://ecosistemastartup.com/celes-retailtech-de-barranquilla-levanta-us5m/
139. Cin7, configurar ForesightAI. https://help.core.cin7.com/hc/en-us/articles/16979300934415-Set-up-ForesightAI
140. SII: preguntas frecuentes del RCV; nota de crédito que corrige montos; Res. Ex. N°154 (2025). https://www.sii.cl/preguntas_frecuentes/factura_electronica/001_003_6232.htm ; https://www.sii.cl/portales/mipyme/emision_documentos/Corrige_Monto.html ; https://www.sii.cl/destacados/factura_electronica/guias_ayuda/nota_credito_corrige_monto_fe.htm ; https://www.sii.cl/normativa_legislacion/resoluciones/2025/reso154.pdf
141. Fintoc, documentos fiscales. https://docs.fintoc.com/guides/movements/fiscal-links/invoices.md
142. Quiver, requisitos de datos de integración. https://integration-v2.quiver.dk/data-requirements.html
143. Netstock: interfaz de historia de ventas; tipos de demanda; supersesiones; pronóstico estacional de grupo. https://intercom.help/netstock/en/articles/12496289-data-interface-requirements-sales-history ; https://intercom.help/netstock/en/articles/12528487-demand-types-sales-forecast-generation-explained ; https://intercom.help/netstock/en/articles/12505520-supersessions-supersession-options-consolidate-sales-information ; https://intercom.help/netstock/en/articles/11991225-group-seasonal-forecasting-advanced-forecasting-feature
144. Inventory Planner, ayuda: quiebres y pronóstico; pronóstico estacional; bundles. https://help.inventory-planner.com/en/articles/2242706-what-are-stockouts-how-do-stockouts-affect-the-forecast ; https://help.inventory-planner.com/en/articles/2234658-setting-a-seasonal-forecast ; https://help.inventory-planner.com/en/articles/8053358-forecasting-and-replenishment-for-bundles
145. Inventory Forecasting Hero (IFH), lógica de quiebre; arXiv 1710.05739. https://intercom.help/storebuilder/en/articles/13016500-understanding-out-of-stock-logic-in-inventory-forecasting-hero-ifh ; https://arxiv.org/pdf/1710.05739
146. Microsoft Learn, D365 Planning Optimization: stock negativo; vida útil. https://learn.microsoft.com/en-us/dynamics365/supply-chain/master-planning/planning-optimization/negative-on-hand ; https://learn.microsoft.com/en-us/dynamics365/supply-chain/master-planning/planning-optimization/shelf-life
147. Infor CSI, stock negativo en APS; Infor IFSM, consignación. https://docs.infor.com/csi/2026.10/en-us/csbiolh/aps_config_cl_sl/ofo1487326902818.html ; https://docs.infor.com/ifsm/2026.x/en-us/ifsminvmgtug/cmo1450797918342.html
148. Racklify, inventario negativo. https://racklify.com/encyclopedia/negative-inventory-the-hidden-crisis-in-modern-supply-chains/
149. Microsoft Support, mantener ceros a la izquierda y números largos en Excel. https://support.microsoft.com/en-us/office/keeping-leading-zeros-and-large-numbers-1bf7b935-36e1-4985-842f-5dfa51f85fe7
150. Oracle SCM Cloud: pronóstico con supersesiones; kits pick-to-order. https://docs.oracle.com/en/cloud/saas/supply-chain-and-manufacturing/26b/faspf/overview-of-forecasting-using-supersession-relationships.html ; https://docs.oracle.com/en/cloud/saas/supply-chain-and-manufacturing/26b/faspf/plan-for-pick-to-order-kits.html
151. SAP: intercambiabilidad de productos y estrategia use-up; consignación (foro). https://help.sap.com/saphelp_scm700_ehp01/helpdata/EN/11/2cc95360267614e10000000a174cb4/content.htm ; https://answers.sap.com/questions/10241907/product-interchangeability---use-up-strategy-issue.html ; https://archive.sap.com/discussions/thread/2152307
152. Nubox, tipos de guías de despacho. https://blog.nubox.com/empresas/tipos-de-guias-de-despacho
153. Electrical Wholesaling, "Garbage in, garbage out". https://www.ewweb.com/archive/article/20917048/garbage-in-garbage-out
154. SYSPRO, ayuda (exclusión de transacciones). https://help.syspro.com/syspro-7-update-1/iopp1b.htm
155. GAINS, mantención de listas de materiales; documentación de bundles virtuales. https://help.gainsystems.com/hc/en-us/articles/5891450505371-Bill-of-Material-Maintenance ; https://my-docusaurus-pi.vercel.app/docs/bundles-and-boms/virtual-bundles
156. Imperia SCM, FEFO y vencimientos planificados. https://imperiascm.com/blog/fefo-planned-expiry-dates-inventory
157. Aduana de Chile: impuestos de importación; valoración (Res. 98); Moore Global, NIC 2. https://www.aduana.cl/cuales-son-los-impuestos-que-debo-pagar-al-importar/aduana/2020-11-16/110804.html ; https://www.aduana.cl/valoracion-resolucion-n-98/aduana/2008-07-28/100306.html ; https://www.moore-global.com/services/ifrs/ias-2-inventories/
158. New Horizon, compra anticipada e inflación. https://www.newhorizon.ai/blogs/forward-buying-and-inflation/
159. Fin de vida: arXiv 2101.09729; Cleverence, inventario descontinuado. https://arxiv.org/pdf/2101.09729 ; https://www.cleverence.com/amp/articles/for-business/discontinued-inventory-4837/
160. Silver, Pyke y Thomas, Inventory and Production Management in Supply Chains, 4.ª ed. (Routledge; extracto en e-bookshelf); Penn State, robustez de la aproximación normal. https://www.routledge.com/Inventory-and-Production-Management-in-Supply-Chains/Silver-Pyke-Thomas/p/book/9781466558618 ; https://content.e-bookshelf.de/media/reading/L-16819965-9fcb543ad2.pdf ; https://pure.psu.edu/en/publications/robustness-of-the-normal-approximation-of-lead-time-demand-in-a-d/
