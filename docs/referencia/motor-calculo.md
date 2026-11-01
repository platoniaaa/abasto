# Motor de cálculo del sugerido de compra

Documento de referencia para el documento de requerimientos funcionales del SaaS de compras.
Describe cómo calcula el sugerido el prototipo anterior y qué conviene conservar, cambiar o
agregar. Está pensado para que lo lea un analista de datos y para que luego lo implemente un
agente de código.

## Cómo leer este documento

- **[HOY]** = lo que el prototipo hace, tal como está en el código. Cada afirmación termina con
  una cita `(repo:ruta:líneas)` para que un revisor la compruebe.
- **[MEJORA]** = propuesta para el SaaS nuevo. No es un hecho; es algo a discutir e implementar.
- Repos citados:
  - `A:` = plataforma web completa (FastAPI + Next.js). Las rutas `A:services/...` y
    `A:canal_digital/...` son abreviaturas de `A:apps/api/src/services/...` y
    `A:apps/api/src/canal_digital/...`.
  - `B:` = motor de cálculo en Python/Polars. Las rutas `B:motor/...` y `B:jobs/...` son
    abreviaturas de `B:apps/api/src/motor/...` y `B:apps/api/src/jobs/...`.
- El prototipo se construyó para una sola empresa y su código trae nombres de ubicaciones,
  marcas y proveedores concretos. Aquí todo se traduce a conceptos genéricos (empresa,
  ubicación/sucursal, bodega central o CD, proveedor, ERP, marca). Cuando una regla era
  claramente un caso particular, se marca como ejemplo opcional/configurable.
- Hay **dos motores** en el prototipo:
  1. El **motor principal** (repo B, módulo `motor/`), que calcula el sugerido por producto ×
     ubicación para una red de sucursales con bodega central. Es el que cubre casi todo este
     documento.
  2. Un **motor secundario** más moderno (repo A, módulo `canal_digital/`), una política de
     revisión periódica (R,S) con clusters, hecho para una sola bodega de e-commerce. Se
     describe en la sección 6.

---

## 1. Propósito y vocabulario

### 1.1 Propósito

[HOY] A partir del historial de ventas, el stock actual, las órdenes de compra abiertas y los
tiempos de entrega de cada proveedor, el motor estima cuánto se vende por producto y ubicación,
cuánto stock hace falta para no quebrar, y con eso calcula cuánto **pedir** al proveedor o
cuánto **trasladar** desde la bodega central en cada producto × ubicación
(A:services/modelo_negocio.md:10-13).

[HOY] El cálculo es una cadena de etapas; cada una usa el resultado de la anterior: limpiar
ventas, clasificar (ABC), estimar demanda, asignar proveedor y lead time, decidir si se abastece
por la bodega central, calcular stock de seguridad, calcular el sugerido y repartir el stock de la
bodega central (A:services/modelo_negocio.md:15-24; B:motor/README.md:8-21).

### 1.2 Vocabulario

| Término | Definición operativa en el prototipo |
|---|---|
| **Producto maestro / grupo de reemplazos** | Varios códigos equivalentes (un código reemplaza a otro) se agrupan bajo un único "maestro"; la venta y el stock de todo el grupo se suman al maestro (B:motor/clasificacion_abc.py:36-39; B:motor/sugerido.py:33-43). |
| **Ubicación / sucursal** | Punto de venta con stock propio. Una sucursal solo tiene fila en el sugerido si tuvo venta en los últimos 12 meses (B:motor/clasificacion_abc.py:107-111). |
| **Bodega central (CD)** | Ubicación que compra por las sucursales que abastece y después les reparte; su demanda es la suma de la venta de esas sucursales (B:motor/demanda.py:88-93). |
| **Cantidad ajustada (venta neta)** | Las notas de crédito restan; todo lo demás suma en valor absoluto. Es la cantidad que usa toda la cadena (B:motor/REFERENCIA_MODELO.md:29-39; B:motor/parametros.py:37-40). |
| **Mes cerrado** | Solo se usan meses completos; el mes en curso se ignora (B:jobs/correr_motor_real.py:223-225; B:motor/clasificacion_abc.py:20-25). |
| **Clase ABC (local y agregada)** | Clase por **frecuencia** de venta (meses con venta en 3/6/12 meses), no por Pareto. "Local" = producto en esa ubicación; "agregada" = producto en toda la empresa (B:motor/parametros.py:67-94; B:motor/clasificacion_abc.py:146-149). |
| **Demanda mensual** | Promedio de la serie mensual de venta neta, después de recortar meses atípicos (winsorización) (B:motor/demanda.py:36-52). |
| **Desviación estándar mensual (σ)** | Desviación muestral (n−1) de la misma serie winsorizada (B:motor/demanda.py:51). |
| **Demanda diaria (DD)** | Demanda mensual ÷ días hábiles del mes (22 por defecto) (B:motor/demanda.py:134-136; B:motor/parametros.py:114). |
| **Lead time del proveedor (LT)** | Días entre la fecha de la OC y la fecha de recepción, promediados después de descartar la cola lenta, por proveedor y por proveedor × ubicación (B:motor/lead_time_proveedor.py:8-15). |
| **Día(s) de gestión** | Días que tarda el área de compras en emitir la OC desde que se detecta la necesidad; se suman al LT del proveedor (B:motor/parametros.py:159-165; B:motor/lead_time.py:148-159). |
| **Lead time CD → ubicación** | Días de traslado desde la bodega central a la sucursal (B:motor/lead_time.py:170-182). |
| **Lead time efectivo (LT_ef)** | El LT CD → ubicación si la ubicación se abastece de la bodega central; si no, el LT del proveedor (B:motor/lead_time.py:220-226). |
| **Ciclo de pedido (CO)** | Días de cobertura adicional entre revisiones; equivale al período de revisión R de una política (R,S). Hay uno para compra directa y otro para abastecimiento vía CD (B:motor/parametros.py:133-140). |
| **Abastece CD (centralización)** | Marca "Sí" cuando la ubicación no compra el producto al proveedor sino que lo recibe de la bodega central (B:motor/lead_time.py:184-218). |
| **Stock de seguridad (SS)** | Colchón contra la variabilidad: `Z × σ × √((LT_ef + CO) / 22)` (B:motor/safety_stock.py:3-8, 30-42). |
| **Punto de pedido** | `DD × LT_ef + SS`. Solo informativo: no condiciona el sugerido (B:motor/sugerido.py:6, 176; A:services/modelo_negocio.md:124-125). |
| **Nivel máximo / order-up-to** | `techo(DD × (CO + LT_ef) + SS)`: la cantidad entera que se busca tener (A:services/nivel_maximo.py:104-126). |
| **Stock activo (SA)** | Stock del grupo de reemplazos en la ubicación, sumando todas las fuentes de stock (B:motor/sugerido.py:46-57). |
| **En tránsito (ST)** | OC pendientes y vigentes (dentro de una ventana de días desde la OC) con destino a la ubicación, sumadas por grupo de reemplazos (B:motor/sugerido.py:60-128). |
| **Posición de inventario** (motor secundario) | `disponible + en tránsito − comprometido` (A:canal_digital/reposicion.py:248-250). |
| **Sugerido** | `MAX(0, redondeo(DD × (CO + LT_ef) + SS − SA − ST))`, solo para las clases que compran (B:motor/sugerido.py:170-174). |
| **Necesidad bruta** | Lo mismo que el sugerido pero sin el filtro de clase; la usan los traslados (B:motor/sugerido.py:175). |
| **Sugerido traslado** | Parte de la necesidad de una sucursal que se cubre con stock de la bodega central, repartido por prioridad (B:motor/traslados.py:84-95). |
| **Compra neta** | `sugerido − traslado`: lo que efectivamente hay que comprar al proveedor (B:motor/traslados.py:110-114). |
| **Comprar en el CD** | Señal de que la bodega central debe reponerse porque la necesidad acumulada de las sucursales supera su stock (B:motor/traslados.py:96-107). |
| **Trasladar desde (lateral)** | Texto informativo con otras ubicaciones que tienen stock del producto, por si conviene un traslado en vez de comprar (B:motor/traslados.py:117-145). |

---

## 2. Datos de entrada mínimos

### 2.1 Tablas que el prototipo carga

[HOY] El pipeline recibe un diccionario de tablas: ventas (12 meses o más), mapeo producto →
maestro, dimensión de producto (categoría), dimensión de ubicación, seguimiento de OC, seguimiento
de OC para tránsito, tablas de lead time (o el seguimiento con fecha de recepción para
calcularlas), lista de productos importados, stock por bodega (de una o más fuentes) y,
opcionalmente, catálogo y costo (B:motor/pipeline.py:80-114).

| Dato | Campos mínimos | Para qué se usa | Cita |
|---|---|---|---|
| **Ventas por producto × ubicación × fecha** | fecha, producto, ubicación, tipo de venta, tipo de documento, cantidad, fuente | Clase ABC, demanda, serie mensual mostrada, empresa/fuente | B:motor/clasificacion_abc.py:28-75; B:motor/demanda.py:64-68 |
| **Stock por ubicación** | producto, ubicación, stock | Stock activo, stock en CD, traslados laterales, costo (máximo del stock) | B:motor/sugerido.py:46-57; B:motor/pipeline.py:136-142 |
| **Órdenes de compra (seguimiento)** | producto, ubicación destino, proveedor (razón social), fecha OC, número OC, origen (nacional/importado), motivo, estado, cantidad, fecha de documento | Proveedor, tránsito | B:motor/lead_time.py:24-39, 102-114; B:motor/sugerido.py:84-106 |
| **Historial OC → recepción** | lo anterior + fecha de recepción | Lead time por proveedor y por proveedor × ubicación | B:motor/lead_time_proveedor.py:26-51 |
| **Maestro de productos** | producto, descripción, categoría, marca/familia, unidad de medida, costo | Exclusiones por categoría, columnas descriptivas, valorización | B:motor/dimensiones.py:169-236; B:motor/pipeline.py:117-157, 337-348 |
| **Mapeo de reemplazos** | producto, producto maestro | Agrupar códigos equivalentes | B:motor/dimensiones.py:242-311 |
| **Maestro de ubicaciones** | id, nombre, región, tipo (CD / comercial / virtual), es operativa | Rol CD vs sucursal, LT CD → ubicación, qué bodegas participan | B:motor/dimensiones.py:29-33, 91-101 |
| **Lista de importados** | producto | Marca `es_importado` (cambia Z, CO y centralización) | B:motor/dimensiones.py:464-472 |
| **Listas de precios del proveedor** (opcional) | clave de producto normalizada, precios por lista | Precio recomendado de compra y margen | B:motor/pipeline.py:352-408 |

[HOY] La dimensión de ubicaciones del prototipo no sale de ninguna fuente: es una tabla escrita a
mano dentro del código, con región, tipo y si es operativa (B:motor/dimensiones.py:29-33). El rol
"CD" lo define un identificador fijo en los parámetros (B:motor/parametros.py:11).

[MEJORA] En el SaaS el maestro de ubicaciones debe ser una entidad por empresa con: rol
(bodega central / sucursal / bodega virtual no participante), zona o región para el LT de
traslado, prioridad de reparto y atributos libres (p. ej. "tiene taller") que las reglas puedan
usar.

### 2.2 Cómo se limpian las ventas

[HOY] Antes de calcular, se aplican estas transformaciones y exclusiones:

1. Cada producto se reemplaza por su maestro si está en el mapeo de reemplazos
   (B:motor/clasificacion_abc.py:36-39).
2. La ubicación se normaliza en tres pasos: (a) una ubicación con cierto tipo de venta se
   renombra como ubicación aparte; (b) fusiones directas de una ubicación en otra; (c) un
   conjunto de ubicaciones "especiales" (p. ej. canal digital, oficinas centrales) se consolida
   en la fila de la bodega central (B:motor/clasificacion_abc.py:41-59; B:motor/parametros.py:22-24,
   42-65). Estas listas son particulares de la empresa del prototipo.
3. Se excluyen: ubicaciones cerradas o fuera de alcance, productos/conceptos no comprables y
   productos de categorías excluidas del reabastecimiento (B:motor/clasificacion_abc.py:61-73;
   B:motor/parametros.py:15-34).
4. La cantidad ajustada hace que las notas de crédito resten y todo lo demás sume en valor
   absoluto (B:motor/REFERENCIA_MODELO.md:31-39).
5. Solo meses cerrados: la fecha de corte es el primer día del mes en curso
   (B:jobs/correr_motor_real.py:223-225).

[HOY] Para las compras (proveedor y tránsito) se usan solo las OC nacionales con motivo
"reposición"; las OC de otro origen (importado, segunda razón social) no se filtran porque su
motivo no viene informado (B:motor/lead_time.py:29-39; A:services/modelo_negocio.md:45).

[MEJORA] Todas estas listas (ubicaciones excluidas, fusiones, especiales → CD, productos
excluidos, categorías excluidas, tipos de documento que restan, motivos de OC válidos) deben ser
configuración por empresa, con valores por defecto vacíos y un mapeo por ERP para los tipos de
documento.

### 2.3 Cómo se deriva el proveedor cuando no viene en el maestro

[HOY] El prototipo no tiene un campo "proveedor" en el maestro de productos; lo deduce del
historial de OC:

1. **Proveedor mostrado**: razón social de la OC de reposición más reciente del producto en esa
   ubicación (orden: fecha OC descendente, número de OC descendente)
   (B:motor/lead_time.py:102-114).
2. Si la ubicación nunca compró ese producto por reposición, se rellena con el **proveedor
   deducido** (B:motor/lead_time.py:131-135), que es el mínimo alfabético de razón social con esta
   jerarquía: (producto, ubicación) con filtro de motivo → producto global con filtro → (producto,
   ubicación) sin filtro → producto global sin filtro (B:motor/lead_time.py:79-99).
3. Existe una versión "por producto, sin mirar ubicación" para las filas que el motor no evalúa
   (p. ej. sugerencias manuales) (B:motor/lead_time.py:53-76).

[HOY] En el motor secundario el proveedor sale de una tabla producto → proveedor que publica la
plataforma; si el producto no tiene, se usa un plazo de respaldo (A:services/canal_digital_calculo.py:237-243, 265-274).

[MEJORA] El SaaS debe tener un maestro producto × proveedor (con proveedor preferente,
código del proveedor, costo, MOQ, múltiplo) y usar el historial de OC solo como respaldo y como
sugerencia para completar el maestro. La regla "mínimo alfabético" es un parche del modelo
original y no debe sobrevivir.

### 2.4 Cómo se deriva el lead time cuando no viene

[HOY] Se calcula desde el historial OC → recepción, en dos tablas (por proveedor; por proveedor
× ubicación con número de muestras) (B:motor/lead_time_proveedor.py:94-107). Si falta ese
historial, el pipeline acepta las tablas ya calculadas como insumo (B:motor/pipeline.py:225-231).
El detalle del cálculo está en la etapa 3.4.

[HOY] Jerarquía al asignar el LT a una fila: LT del par (proveedor, ubicación) si tiene al menos
una muestra → LT global del proveedor → valor por defecto (fallback). A todos se les suma el día
de gestión (B:motor/lead_time.py:137-168).

[HOY] La plataforma publica el lead time calculado como una "foto" que se reemplaza en cada
corrida, no como histórico (A:services/lead_time_service.py:1-5, 19-24).

### 2.5 Cómo se deriva el costo

[HOY] Costo unitario = máximo del costo que trae el stock por bodega para el producto maestro
(se mueve con cada recepción); si el producto no tiene stock en ninguna parte, respaldo con el
costo del export del ERP, solo si es mayor que 0 (B:motor/pipeline.py:117-157). El costo se parsea
tolerando coma decimal (B:motor/pipeline.py:160-175).

---

## 3. Etapas del cálculo

Cada etapa: entrada → fórmula → parámetros → salida → casos borde. Los ejemplos numéricos son
pequeños y se encadenan de una etapa a la siguiente.

### 3.1 Clasificación ABC por frecuencia

**Entrada.** Ventas limpias de los últimos 12 meses cerrados, con cantidad ajustada > 0
(B:motor/clasificacion_abc.py:97-98).

**Fórmula.** Para cada producto maestro × ubicación (clase **local**) y para cada producto
maestro en toda la empresa (clase **agregada**), se cuentan los meses distintos con venta en las
ventanas de 3, 6 y 12 meses: `m3`, `m6`, `m12` (B:motor/clasificacion_abc.py:78-86, 113-128).
La clase sale de esta decisión en orden (B:motor/parametros.py:84-94):

```
si m6 >= 5                         -> A
si m6 == 4                         -> B
si m6 == 3 y m3 >= 2               -> C
si m12 > 6 y m6 == 3 y m3 < 2      -> C
si no                              -> D
```

[HOY] Además se calcula una **clase agregada "solo D"**: la misma cuenta de meses, pero sumando
únicamente las ubicaciones donde el producto es clase D local. Es la que decide la centralización
desde el cambio de regla más reciente (B:motor/clasificacion_abc.py:151-173;
B:motor/parametros.py:116-131).

[HOY] Si un producto se centraliza (clase local D y agregada-solo-D A/B) y no tiene fila propia en
la bodega central, se crea una **fila sintética del CD** con m3 = m6 = m12 = 0 y clase local D
(B:motor/clasificacion_abc.py:175-208).

**Parámetros.** Umbrales `abc_umbral_a_m6=5`, `abc_umbral_b_m6=4`, `abc_umbral_c_m6=3`,
`abc_umbral_c_m3=2`, `abc_umbral_c_m12=6` (B:motor/parametros.py:77-81); ventanas 3/6/12 meses
(B:motor/parametros.py:70).

**Salida.** `m3, m6, m12, clasificacion_abc (local), clasificacion_abc_agregada,
clasificacion_abc_agregada_d` por producto × ubicación.

**Ejemplo.** Un producto en la sucursal S1 vendió en 4 de los últimos 6 meses (m6 = 4) → **B**.
En la sucursal S2 vendió en 3 de los últimos 6 y en 2 de los últimos 3 (m6 = 3, m3 = 2) → **C**.
En S3 vendió en 2 de los últimos 6 → **D**. A nivel empresa vendió en 6 de 6 → agregada **A**.

**Casos borde.**
- Sin ventas en los últimos 12 meses → no existe fila para ese producto × ubicación, aunque tenga
  stock (B:motor/clasificacion_abc.py:107-111). [HOY] Esto deja invisible el stock de ubicaciones
  que venden poco; el propio código lo documenta como problema pendiente
  (B:motor/parametros.py:49-58).
- Producto nuevo con 2 meses de historia → m6 ≤ 2 → clase D; no compra por la vía normal
  (B:motor/parametros.py:94; B:motor/sugerido.py:163-168).
- Fila sintética del CD → nace clase D local; compra solo si su clase agregada es A/B
  (B:motor/clasificacion_abc.py:200-204; B:motor/sugerido.py:163-168).

[MEJORA] Separar en el SaaS la "clase por frecuencia" (qué tan seguido se vende) de la "clase por
valor" (cuánto pesa en dinero), como hace el motor secundario (sección 6), y hacer los umbrales
configurables por empresa con una vista previa de cuántos productos cambian de clase.

### 3.2 Demanda mensual, desviación y demanda diaria

**Entrada.** Ventas limpias por producto maestro × ubicación × mes, y la clase local de la etapa
anterior (B:motor/demanda.py:64-75).

**Fórmula.**

1. Se arma la serie mensual completa de la ventana: un valor por mes, con 0 en los meses sin
   venta (B:motor/demanda.py:28-33).
2. Ventana según clase local: A/B miran 6 meses; C/D miran 12 (B:motor/demanda.py:79-84;
   B:motor/parametros.py:97-99).
3. **Winsorización** por grupo (B:motor/demanda.py:36-52):
   ```
   mediana = mediana(serie)
   MAD     = mediana(|x - mediana|)
   tope    = mediana + K × 1,4826 × MAD        (K = 3)
   x_w     = x                  si MAD == 0
           = min(x, tope)       si MAD > 0
   ```
   Solo recorta hacia arriba; un mes negativo (más devoluciones que ventas) pasa tal cual.
4. `demanda_mensual = promedio(x_w)`; `desv_std_mensual = desviación muestral(x_w)` con n−1
   (B:motor/demanda.py:49-52).
5. `demanda_diaria = demanda_mensual / dias_habiles_mes` (B:motor/demanda.py:134-136).

[HOY] **Caso bodega central**: para los productos que el CD centraliza (clase agregada-solo-D A/B
en la fila del CD), la serie del CD es la **suma** de su propia venta más la de las sucursales que
abastece (las de clase local D), sobre 12 meses, y se winsoriza igual
(B:motor/demanda.py:88-132).

[HOY] Para mostrar al usuario se publica además la misma serie **sin winsorizar** (12 columnas,
`venta_mes_01` = último mes cerrado) y sus promedios a 3, 6 y 12 meses, para que las doce
columnas sumen lo que dice el promedio de al lado (B:motor/demanda.py:139-191). En la fila del CD
estas columnas muestran solo lo que el CD vendió, no la consolidación
(B:motor/demanda.py:160-163).

**Parámetros.** `winsor_k = 3,0`, `winsor_escala_mad = 1,4826`, `dias_habiles_mes = 22`
(B:motor/parametros.py:110-114).

**Salida.** `demanda_mensual, desv_std_mensual, demanda_diaria` por producto × ubicación, más la
serie mensual mostrada.

**Ejemplo (clase B, ventana 6 meses).** Serie `[2, 3, 0, 4, 2, 15]`.
- mediana = 2,5; desviaciones absolutas `[0,5; 0,5; 2,5; 1,5; 0,5; 12,5]` → MAD = 1,0.
- tope = 2,5 + 3 × 1,4826 × 1,0 = 6,95 → serie winsorizada `[2, 3, 0, 4, 2, 6,95]`.
- demanda_mensual = 17,95 / 6 = **2,99**; σ muestral ≈ **2,35** (sin winsorizar habría sido
  4,33 y σ ≈ 5,4: el pico de 15 inflaba todo).
- demanda_diaria = 2,99 / 22 = **0,136** unidades/día.

**Casos borde.**
- Sin ventas en la ventana pero con fila (p. ej. fila sintética del CD): serie toda en 0 →
  demanda 0, σ 0 → sugerido 0 (B:motor/demanda.py:28-33; B:motor/sugerido.py:170-174).
- **Producto nuevo** (vende hace 2 meses): los meses anteriores a la primera venta se rellenan
  con 0, así que la demanda queda subestimada en proporción (B:motor/demanda.py:28-33). [HOY] No
  hay tratamiento especial. [MEJORA] Usar solo los meses desde la primera venta y marcar
  "historia corta", como hace el motor secundario (A:canal_digital/reposicion.py:221-223).
- **Serie constante** (MAD = 0): no se recorta nada (B:motor/demanda.py:44-45).
- **Ventas atípicas**: un único pico se recorta al tope; si los picos son frecuentes (venta
  "lumpy"), la mediana y el MAD suben y el recorte es menor. El K pasó de 1 a 3 porque con 1 se
  borraban picos legítimos (B:motor/parametros.py:104-109).
- **Demanda negativa** (mes de devoluciones dominante): entra tal cual; el `MAX(0, …)` final
  deja el sugerido en 0.

[MEJORA] Agregar: ventana configurable (y en semanas para productos de alta rotación), detección
de intermitencia, estacionalidad y tendencia. Ver sección 7.

### 3.3 Proveedor y lead time por fila

**Entrada.** Filas de la etapa ABC, seguimiento de OC, tablas de lead time, dimensión de
ubicaciones (región) y lista de importados (B:motor/lead_time.py:117-129).

**Fórmula.**

1. Proveedor = COALESCE(proveedor de la OC más reciente del par, proveedor deducido)
   (B:motor/lead_time.py:131-135; detalle en 2.3).
2. `lead_time_dias`:
   ```
   lt = LT(proveedor deducido, ubicación)  si tiene >= 1 muestra
      = LT(proveedor deducido) global      si no
   lead_time_dias = lt + dias_gestion                 si lt y proveedor existen
                  = lt_fallback_dias + dias_gestion   si no
   ```
   con la etiqueta `lt_origen` ∈ {"Por sucursal", "Global proveedor", "Fallback N dias"}
   (B:motor/lead_time.py:137-168). El LT se busca por el **proveedor deducido** (punto 2 de
   2.3), no por el proveedor mostrado del punto 1 (B:motor/lead_time.py:143-146).
3. `lt_cd_a_sucursal_dias`: 1 día si la ubicación está en la región central, 2 si no, con casos
   especiales fijos por ubicación (B:motor/lead_time.py:170-182; B:motor/parametros.py:179-186).
4. `es_importado` = el producto aparece en la lista de importados (B:motor/lead_time.py:185-186).
5. `abastece_cd` (B:motor/lead_time.py:202-218):
   ```
   fila de una sucursal: "Si" si es_importado
                            o (clase local en CENTRALIZACION_CLASES_LOCALES = {"D"}
                               y clase agregada-solo-D en {A, B})
   fila del CD:          "Si" solo si es_importado
   ```
6. `lt_efectivo = lt_cd_a_sucursal_dias si abastece_cd == "Si", si no lead_time_dias`
   (B:motor/lead_time.py:220-226).

**Parámetros.** `lt_fallback_dias` (3 en el motor; 8 en la plataforma, ver casos borde),
`dias_gestion = 1`, `lt_cd_rm = 1`, `lt_cd_resto = 2`, clases que se centralizan
(B:motor/parametros.py:130-131, 157, 165, 180-181).

**Salida.** `proveedor, lead_time_dias, lt_origen, lt_cd_a_sucursal_dias, es_importado,
abastece_cd, lt_efectivo`.

**Ejemplo.** Producto nacional en S1 (clase B local). El proveedor P tiene LT global 3,0 días y
no tiene muestra en S1 → `lead_time_dias = 3 + 1 = 4`, origen "Global proveedor". No es
importado y su clase local es B → `abastece_cd = No` → `lt_efectivo = 4`.
El mismo producto en S3 (clase D local, agregada-solo-D = A, S3 fuera de la región central) →
`abastece_cd = Sí`, `lt_efectivo = 2` (LT CD → ubicación).

**Casos borde.**
- Sin historial de OC ni proveedor → fallback + gestión. [HOY] El motor documenta el fallback en
  3 días (B:motor/parametros.py:141-157), pero la configuración de la plataforma lo sobreescribe
  en cada corrida (B:jobs/correr_motor_real.py:191-192) y su valor por defecto es 8
  (A:services/config_modelo_service.py:25; A:services/modelo_negocio.md:76). El valor efectivo
  depende de qué diga la pantalla de configuración.
- Proveedor conocido pero sin LT calculado → también fallback (B:motor/lead_time.py:156-157).
- El LT por ubicación exige ≥ 1 muestra; no hay umbral mínimo de muestra (una sola OC define el
  LT) (B:motor/lead_time.py:138; B:motor/parametros.py:188-189). [MEJORA] Exigir N mínimo y
  degradar a global/por categoría con una marca de confianza, como ya hace el motor secundario
  ("5 o más muestras") (A:services/canal_digital_calculo.py:269).
- Importado → siempre `abastece_cd = Sí` en la sucursal (B:motor/lead_time.py:207).
- El día de gestión se suma al LT del proveedor pero no al traslado CD → ubicación
  (B:motor/parametros.py:163-165).

### 3.4 Cálculo del lead time por proveedor (desde el historial OC → recepción)

**Entrada.** Seguimiento de OC con fecha OC, fecha de recepción, proveedor, ubicación, origen y
motivo (B:motor/lead_time_proveedor.py:26-51).

**Fórmula** por grupo (proveedor; o proveedor × ubicación) (B:motor/lead_time_proveedor.py:68-91):

```
lt_dias   = días(fecha_recepcion - fecha_OC)
OC válida = ambas fechas presentes y recepción >= OC
            y (origen != nacional  o  motivo == "reposicion")
            y (origen == importado  o  lt_dias < lt_tope_dias)        (tope 30)
pctil     = 0,7 si (OC nacionales de reposición con lt < 30) > (OC no nacionales)
          = 0,8 si no
corte     = percentil(pctil) de lt_dias de las OC válidas (interpolación lineal)
LT        = promedio de los lt_dias <= corte
N muestras = cuántos lt_dias entraron en ese promedio   (solo tabla por ubicación)
```

En la tabla por ubicación se excluyen la ubicación "desconocida" y el proveedor nulo
(B:motor/lead_time_proveedor.py:100-107).

**Ejemplo.** Proveedor P, OC nacionales con `lt_dias = [2, 3, 3, 4, 5, 12]`. Predominan
nacionales → pctil 0,7. Percentil 0,7 por interpolación = 4,5. Entran `[2, 3, 3, 4]` → LT =
**3,0 días** (la OC de 12 días queda fuera del promedio).

**Casos borde.**
- OC importadas: sin tope de 30 días (B:motor/lead_time_proveedor.py:40).
- Un grupo existe solo si tiene ≥ 1 OC válida (B:motor/lead_time_proveedor.py:81-83).
- Una OC con recepción anterior a la OC se descarta (B:motor/lead_time_proveedor.py:31).

[MEJORA] Guardar también la **variabilidad** del lead time (σ_LT o percentil 90) y usarla en el
stock de seguridad; hoy se usa un único promedio recortado. Ver sección 7.

### 3.5 Stock de seguridad

**Entrada.** Filas con `lt_efectivo, abastece_cd, es_importado, clases` y `desv_std_mensual`
(B:motor/safety_stock.py:24-25).

**Fórmula** (B:motor/safety_stock.py:27-46):

```
clase_Z    = clase agregada si la fila es del CD, clase local si no
CO         = ciclo_orden_dias_cd si abastece_cd == "Si", si no ciclo_orden_dias
proteccion = (lt_efectivo + CO) / dias_habiles_mes
Z          = Z_importado_cd[clase]  si abastece_cd y es_importado y clase in {A, B}
           = Z_por_clase[clase]      si no          (A 1,645; B 1,282; C 0,842; D 0)
SS         = redondeo_comercial( Z × σ × √proteccion )      (0,5 sube)
SS         = nulo si σ es nulo
```

**Parámetros.** `z_a=1,645, z_b=1,282, z_c=0,842, z_d=0`, `z_imp_cd_a=1,282, z_imp_cd_b=1,036`,
`ciclo_orden_dias=5`, `ciclo_orden_dias_cd=5` (B:motor/parametros.py:135-140, 205-207). Los Z
corresponden a niveles de servicio 95 % / 90 % / 80 % / 0 % y 90 % / 85 % para importado vía CD
(A:services/modelo_negocio.md:95).

**Salida.** `stock_seguridad` (entero).

**Ejemplo.** Clase B en S1: σ = 2,35, lt_efectivo = 4, CO = 5 → protección = 9/22 = 0,409,
√ = 0,640 → SS = 1,282 × 2,35 × 0,640 = 1,93 → **2 unidades**.

**Casos borde.**
- σ nula (sin serie) → SS nulo; el sugerido lo trata como 0 (B:motor/safety_stock.py:45;
  B:motor/sugerido.py:157).
- Clase D → Z = 0 → SS = 0 siempre (B:motor/parametros.py:205).
- En la fila del CD se usa la clase **agregada** (B:motor/safety_stock.py:28).

[MEJORA] Nivel de servicio objetivo configurable por empresa y por segmento (clase o cluster),
con el Z derivado del nivel de servicio y validado, como hace el motor secundario
(A:canal_digital/politica.py:67-75, 129-138). Incorporar σ del lead time.

### 3.6 Sugerido, necesidad bruta y punto de pedido

**Entrada.** Filas con SS, `demanda_diaria`, stock por bodega, seguimiento de tránsito, mapeo de
reemplazos y la fecha de hoy (B:motor/sugerido.py:131-143).

**Fórmula** (B:motor/sugerido.py:145-179):

```
SA (stock activo)  = suma del stock del grupo de reemplazos en la ubicación (todas las fuentes)
ST (en tránsito)   = suma de cantidades de OC pendientes y vigentes del grupo con destino a la ubicación
                     vigente = estado "pendiente" y
                               (nacional de reposición y días desde OC <= 30)
                               o (importado y días desde OC <= 180)
                               o (segunda razón social, documento pendiente <= 30 días)
CO                 = ciclo_orden_dias_cd si abastece_cd == "Si", si no ciclo_orden_dias
compra             = clase agregada in {A, B} si la fila es del CD; clase local in {A, B} si no

bruto              = DD × (CO + LT_ef) + SS − SA − ST
reposicion         = MAX( redondeo_comercial(bruto), 0 )
sugerido           = reposicion si compra y DD no es nula; si no 0
necesidad_bruta    = reposicion si DD no es nula; si no 0        (sin el filtro de clase)
punto_pedido       = redondeo_comercial( DD × LT_ef + SS )
pedir              = "Si" si sugerido > 0
```

**Parámetros.** `transito_nacional_dias=30`, `transito_importado_dias=180`, clases que compran
{A, B} (B:motor/parametros.py:193-194, 221).

**Salida.** `stock_activo, stock_transito, sugerido, necesidad_bruta, punto_pedido, pedir`.

**Ejemplo (S1, clase B).** DD = 0,136; CO = 5; LT_ef = 4; SS = 2; SA = 1; ST = 0.
- bruto = 0,136 × 9 + 2 − 1 − 0 = 2,22 → redondeo 2 → **sugerido = 2**.
- punto_pedido = 0,136 × 4 + 2 = 2,54 → **3**.
- El nivel que se busca tener es 0,136 × 9 + 2 = 3,22 unidades; hay 1, se piden 2.

**Capa adicional en la plataforma: reposición al nivel máximo.** [HOY] Sobre el resultado del
motor, la plataforma aplica un **piso**: `nivel_maximo = techo(DD × (CO + LT) + SS)` y
`sugerido = MAX(sugerido del motor, nivel_maximo − SA − ST)`; nunca baja un sugerido existente
(A:services/nivel_maximo.py:26-32, 104-126, 220-231). Lo motiva que el redondeo comercial dejaba
en 0 cualquier faltante menor a media unidad: con nivel 1,42 y stock 1 el motor pedía 0 y la
plataforma pide 1 (A:services/nivel_maximo.py:3-17). Aplica a las clases que compran ("AB", mirando
la misma clase que usa el motor: agregada en el CD, local en la sucursal) o a todas ("ABCD")
según configuración, y exige DD > 0 (A:services/nivel_maximo.py:34-45, 82-101). Después vuelve a
calcular la cadena de traslados de los productos tocados (A:services/nivel_maximo.py:135-166,
235-244).

**Casos borde.**
- **Stock negativo** (ajustes pendientes en el ERP): el stock se suma tal cual, sin truncar a
  0, así que un stock negativo **aumenta** el sugerido (B:motor/sugerido.py:46-57, 170;
  A:services/nivel_maximo.py:221). [MEJORA] Tratar stock negativo como 0 y marcar la fila para
  revisión.
- Sin fila de stock ni de tránsito → 0 (B:motor/sugerido.py:149-152).
- OC vieja fuera de la ventana de vigencia → no cuenta como tránsito aunque siga pendiente
  (B:motor/sugerido.py:91-104). [MEJORA] Ventana de vigencia en función del LT del proveedor, y
  mostrar las OC vencidas como alerta.
- Tránsito por grupo de reemplazos: una OC emitida con el código viejo cuenta para el maestro
  (B:motor/sugerido.py:72-77, 115-123).
- Clase C/D local en una sucursal → `sugerido = 0` aunque haya necesidad; esa necesidad vive
  en `necesidad_bruta` y, si la fila es elegible, en el traslado (B:motor/sugerido.py:163-175).
- Abrir la reposición a nivel máximo a todas las clases ("ABCD") equivale a "tener 1 unidad de
  todo": el techo convierte cualquier fracción en 1 (A:services/nivel_maximo.py:40-43).

**Otras reglas que la plataforma aplica encima** (todas [HOY]):

- **Stock cubre el mes + sin venta el mes anterior → Pedir = No.** Si `stock_activo >=
  demanda_mensual` y el par no vendió nada el mes anterior, se apaga la bandera `pedir` (no se
  cambia el número) (A:services/sugerido_service.py:934-946). Solo se aplica si el mes anterior
  está cargado; ante la duda no se aplica (A:services/sugerido_service.py:884-896).
- **Mínimo fijo por producto × ubicación** ("repuestos de pauta" en el prototipo): para una lista
  de productos y un conjunto de ubicaciones con cierto atributo, el sugerido se completa hasta
  un mínimo: `faltante = MAX(0, techo(minimo − stock − transito − sugerido))`, mínimo 2 por
  defecto y por producto (A:services/instock_service.py:43-48, 126-140). Es un caso particular que
  en el SaaS debe ser una regla genérica de "mínimo por producto × ubicación (o por atributo de
  ubicación)".
- **Sugerencias manuales** aditivas y reglas recurrentes de tres tipos: "N unidades una sola vez",
  "nunca menos de N" (pide `N − stock − transito − sugerido`), "siempre alcance para N días"
  (nivel = `techo(DD × N)`), recalculadas a diario (A:services/modelo_negocio.md:139-149). Una
  manual siempre suma; un mínimo completa hasta un nivel y puede aportar cero
  (A:services/detalle_sugerencia_service.py:19-27).

### 3.7 Reparto del stock de la bodega central y traslados

**Entrada.** Filas de la etapa anterior, mapeo de reemplazos, stock por bodega y dimensión de
ubicaciones (B:motor/traslados.py:39-50).

**Fórmula** (B:motor/traslados.py:52-115):

```
prioridad_cd  = ranking fijo por ubicación (99 si no está en la lista)
stock_cd      = stock del grupo de reemplazos en la bodega central (nulo si no hay)
elegible      = ubicación != CD y clase local in {C, D} y clase agregada in {A, B}

para cada producto, recorriendo las filas por prioridad ascendente:
  previa      = suma de necesidad_bruta de las elegibles con prioridad menor
  disponible  = MAX(stock_cd − previa, 0)
  traslado    = MIN(necesidad_bruta, disponible)
  sugerido_traslado = piso(traslado)  si elegible y necesidad_bruta > 0 y stock_cd > 0 y traslado > 0
                    = nulo            si no
  acumulada   = previa + necesidad_bruta (si elegible)
  comprar_en_cd = "Si" si elegible y (stock_cd nulo o <= 0 o acumulada > stock_cd); "No" si elegible; nulo si no

compra_neta   = piso(sugerido − COALESCE(sugerido_traslado, 0))  si sugerido > 0; nulo si no
```

**Traslado lateral (informativo).** Para las filas con sugerido > 0, se listan las otras
ubicaciones operativas con stock > 0 del grupo, ordenadas por stock descendente, como texto
"N unidades desde NOMBRE; …" con `N = MIN(sugerido, stock de esa ubicación)`
(B:motor/traslados.py:117-145). No modifica ningún número.

**Parámetros.** Ranking de prioridad por ubicación y lista ordenada de ubicaciones operativas,
ambos fijos en código (B:motor/parametros.py:226-254).

**Salida.** `prioridad_cd, stock_cd, sugerido_traslado, comprar_en_cd, compra_neta,
trasladar_desde`.

**Ejemplo.** Producto con `stock_cd = 10`; tres sucursales elegibles con necesidad bruta y
prioridad: S_a (prioridad 1) = 4, S_b (2) = 5, S_c (3) = 6.
- S_a: disponible 10 → traslado **4**; acumulada 4 ≤ 10 → comprar_en_cd = No.
- S_b: disponible 10 − 4 = 6 → traslado **5**; acumulada 9 → No.
- S_c: disponible 10 − 9 = 1 → traslado **1**; acumulada 15 > 10 → comprar_en_cd = **Sí**
  (señal de que el CD debe reponer).

**Casos borde.**
- Sin fila de stock en el CD → `stock_cd` nulo → ningún traslado y `comprar_en_cd = Sí` para las
  elegibles (B:motor/traslados.py:58-63, 96-107).
- Ubicación sin prioridad asignada → va al final (prioridad 99 en el motor; infinito en la
  plataforma) (B:motor/traslados.py:52-56; A:services/nivel_maximo.py:129-132).
- La sección 5 lista las inconsistencias de esta etapa.

### 3.8 Enriquecimiento y valorización

[HOY] Después de las etapas se agregan: nombre de ubicación, empresa/fuente de la venta,
lista de códigos de reemplazo, ubicaciones cuya demanda consolida el CD, stock por bodega en
columnas fijas, `tiene_stock_cd`, tipo de origen, descripción/marca/unidad desde el catálogo,
costo unitario, precios de las listas del proveedor y `valor = sugerido × costo` solo si
sugerido > 0 y hay costo (B:motor/pipeline.py:238-416).

[HOY] **Precio recomendado de compra** = el menor de los precios "de compra" de la lista del
proveedor principal (se excluyen los precios de venta al público y los ≤ 0), con la etiqueta de
qué lista lo alcanzó primero según un orden fijo de desempate (B:motor/pipeline.py:44-68,
382-408). Es un caso particular de un solo proveedor.

[MEJORA] Generalizar a "lista de precios del proveedor" multi-proveedor y multi-lista, con
vigencia, y usar el precio para el panel de ahorro (comparar precio pagado vs. mejor precio
disponible).

### 3.9 Simulador what-if

[HOY] La plataforma tiene un simulador que recalcula SS y sugerido sobre el último resultado
guardado cambiando ciclo de pedido, Z por clase y un factor multiplicador del lead time, y
reporta delta en unidades y dinero por ubicación y los mayores cambios. No vuelve a correr el
motor: usa la demanda, σ y LT ya calculados (A:services/simulador_service.py:1-12, 48-58,
109-141, 178-199).

---

## 4. Tabla de parámetros

Rangos "prototipo" = los que valida la pantalla de configuración (A:services/config_modelo_service.py:42-62);
donde no hay, se propone uno razonable.

| Parámetro | Significado | Valor por defecto del prototipo | Unidad | ¿Configurable por empresa en el SaaS? | Rango razonable |
|---|---|---|---|---|---|
| `dias_habiles_mes` | Divisor de demanda mensual → diaria | 22 (B:motor/parametros.py:114) | días | Sí (hoy ya lo es: A:services/config_modelo_service.py:31) | 15–31 |
| `ventana_abc_m3/m6/m12` | Ventanas para contar meses con venta | 3 / 6 / 12 (B:motor/parametros.py:70) | meses | Sí (hoy fijo) | 1–24 |
| `abc_umbral_a_m6` | Meses con venta en 6m para ser A | 5 (B:motor/parametros.py:77) | meses | Sí | 1–6 |
| `abc_umbral_b_m6` | Meses en 6m para ser B | 4 (B:motor/parametros.py:78) | meses | Sí | 0–6 |
| `abc_umbral_c_m6` | Meses en 6m candidato a C | 3 (B:motor/parametros.py:79) | meses | Sí | 0–6 |
| `abc_umbral_c_m3` | Meses en 3m para confirmar C | 2 (B:motor/parametros.py:80) | meses | Sí | 0–3 |
| `abc_umbral_c_m12` | Meses en 12m para C alternativa | 6 (B:motor/parametros.py:81) | meses | Sí | 0–12 |
| `ventana_demanda_ab` / `ventana_demanda_cd` | Meses de historia según clase | 6 / 12 (B:motor/parametros.py:98-99) | meses | Sí (hoy fijo) | 3–24 |
| `winsor_k` | Qué tan estricto es el recorte de picos | 3,0 (B:motor/parametros.py:110) | adimensional | Sí | 0,5–6 |
| `winsor_escala_mad` | Constante de normalidad del MAD | 1,4826 (B:motor/parametros.py:111) | adimensional | No (constante estadística) | fijo |
| `ciclo_orden_dias` | Cobertura entre revisiones, compra directa | 5 (B:motor/parametros.py:135) | días | Sí, y por proveedor | 1–60 |
| `ciclo_orden_dias_cd` | Ídem, abastecido del CD | 5 (B:motor/parametros.py:140) | días | Sí | 1–60 |
| `lt_fallback_dias` | LT cuando no hay historial ni proveedor | 3 en el motor / 8 en la plataforma (B:motor/parametros.py:157; A:services/config_modelo_service.py:25) | días | Sí, idealmente por categoría/origen | 1–90 |
| `dias_gestion` | Días de gestión interna antes de emitir la OC | 1 (B:motor/parametros.py:165); configurable en el motor secundario (A:services/canal_digital_calculo.py:284) | días | Sí | 0–10 |
| `lt_tope_dias` | Tope de LT para OC nacionales al calcular el promedio | 30 (B:motor/parametros.py:172) | días | Sí, por origen | 1–365 |
| `lt_pctil_nac` / `lt_pctil_otros` | Percentil de corte de la cola lenta | 0,7 / 0,8 (B:motor/parametros.py:173-174) | fracción | Sí (hoy fijo) | 0,5–0,95 |
| `lt_min_muestras` | Muestras mínimas para usar un LT | 1 (B:motor/lead_time.py:138) | OC | Sí | 1–20 |
| `lt_cd_zona_central` / `lt_cd_resto` | LT traslado CD → ubicación por zona | 1 / 2 (B:motor/parametros.py:180-181) | días | Sí, por ubicación o zona | 0–30 |
| `lt_cd_especiales` | Excepciones por ubicación | tabla fija (B:motor/parametros.py:182-186) | días | Sí (atributo de la ubicación) | 0–30 |
| `transito_nacional_dias` | Vigencia de una OC nacional como tránsito | 30 (B:motor/parametros.py:193) | días | Sí, o derivado del LT | 1–365 |
| `transito_importado_dias` | Vigencia de una OC importada | 180 (B:motor/parametros.py:194) | días | Sí | 1–730 |
| `z_a, z_b, z_c, z_d` | Factor de servicio por clase | 1,645 / 1,282 / 0,842 / 0 (B:motor/parametros.py:205) | adimensional | Sí, mejor como nivel de servicio % | 0–3,5 |
| `z_imp_cd_a, z_imp_cd_b` | Z reducido para importado vía CD | 1,282 / 1,036 (B:motor/parametros.py:207) | adimensional | Sí | 0–3,5 |
| `clases_que_compran` | Clases locales (agregada en el CD) que generan compra | {A, B} (B:motor/parametros.py:221) | conjunto | Sí | subconjunto de ABCD |
| `centralizacion_clases_locales` | Clases locales que se centralizan | {D} (B:motor/parametros.py:130) | conjunto | Sí | subconjunto de ABCD |
| `centralizacion_agregada_solo_d` | Contar la agregada solo en ubicaciones D | Verdadero (B:motor/parametros.py:131) | booleano | Sí | — |
| `prioridad_reparto_cd` | Orden en que el CD abastece a las ubicaciones | ranking fijo (B:motor/parametros.py:226-239) | orden | Sí, atributo de la ubicación | — |
| `ubicaciones_operativas` | Ubicaciones candidatas a traslado lateral y orden de desempate | lista fija (B:motor/parametros.py:243-254) | lista | Sí (rol de la ubicación) | — |
| `reponer_a_maximo` | Aplicar el piso "nivel máximo − cubierto" | Verdadero (A:services/config_modelo_service.py:33) | booleano | Sí | — |
| `clases_que_reponen` | A qué clases aplica el piso | "AB" (A:services/config_modelo_service.py:34, 61) | opción | Sí | AB / ABCD |
| `minimo_fijo_por_defecto` | Unidades mínimas en la regla de mínimo por producto × ubicación | 2 (A:services/instock_service.py:48) | unidades | Sí, por producto y ubicación | 0–100 |
| `exclusiones` (ubicaciones, productos, categorías, fusiones, especiales → CD) | Qué no participa o cómo se normaliza | listas fijas de la empresa del prototipo (B:motor/parametros.py:15-65) | listas | Sí, obligatorio por empresa | — |
| `tipos_documento_nc` / `motivos_oc_validos` | Qué documentos restan; qué OC cuentan como reposición | listas fijas (B:motor/parametros.py:37-40, 196-200) | listas | Sí, mapeo por ERP | — |
| **Motor secundario** | | | | | |
| `ventana_meses` | Ventana de clasificación | 12 (A:canal_digital/clasificacion.py:62) | meses | Sí | 6–24 |
| `nuevo_meses` | Antigüedad mínima para clasificar | 6 (A:canal_digital/clasificacion.py:63) | meses | Sí | 0–12 |
| `corte_a_pct` / `corte_b_pct` | Cortes del Pareto de piezas y valor | 80 / 95 (A:canal_digital/clasificacion.py:64-65) | % | Sí | 50–99 |
| `frecuencia_a_min` / `frecuencia_b_min` | Meses con venta para F = A / B | 8 / 5 (A:canal_digital/clasificacion.py:66-67) | meses | Sí (ligado a la ventana) | 1–ventana |
| `r_semanas` | Período de revisión | 1 (A:canal_digital/reposicion.py:74) | semanas | Sí | 0,5–8 |
| `ddof` | σ muestral (1) o poblacional (0) | 1 (A:canal_digital/reposicion.py:75) | — | No | 0 / 1 |
| `semanas_ventana` | Semanas de historia | 52 (A:canal_digital/reposicion.py:76) | semanas | Sí | 8–104 |
| política por cluster (modo, nivel de servicio, z, mínimo fijo) | Cómo se repone cada cluster | tabla de 27 filas por bodega (A:canal_digital/politica.py:272-282) | tabla | Sí, por empresa y ubicación | NS 0–1; z ≥ 0 |
| `plazo_respaldo_dias` | LT sin proveedor | 3 (A:services/canal_digital_calculo.py:32) | días | Sí | 1–90 |

[HOY] La plataforma guarda la configuración como versiones (la vigente es la última), valida
rangos y opciones, audita quién cambió qué y permite revertir creando una copia
(A:services/config_modelo_service.py:1-6, 113-166). El motor lee esa configuración y sobreescribe
sus constantes antes de cada corrida (B:jobs/correr_motor_real.py:174-220).

[MEJORA] Mantener ese diseño (versionado + rangos + auditoría + vista previa de impacto) pero por
empresa y, donde tenga sentido, por ubicación, categoría o proveedor.

---

## 5. Lógica multi-ubicación

### 5.1 Compra centralizada vs. compra directa

[HOY] Una sucursal compra **directo** al proveedor cuando su clase local es A o B
(B:motor/sugerido.py:163-168). Se abastece **vía bodega central** cuando el producto es importado
o cuando su clase local es D y la clase agregada contada solo sobre las ubicaciones D es A o B
(B:motor/lead_time.py:202-218). La bodega central compra por ellas: su demanda es la suma de la
venta de esas sucursales más la propia, y compra si su clase agregada es A/B
(B:motor/demanda.py:88-132; B:motor/sugerido.py:163-168). En su fila, la bodega central solo se
abastece "a sí misma" si el producto es importado (B:motor/lead_time.py:203-204).

[HOY] La regla de centralización cambió durante el prototipo: antes era "clase local C o D +
agregada A/B sobre todas las ubicaciones"; se cambió porque una sola sucursal que vendía bien
arrastraba a todas las demás a centralizarse (B:motor/parametros.py:116-131). Los tests de
regresión conservan la regla vieja (B:motor/parametros.py:128-129).

### 5.2 Reparto del stock del CD por prioridad

Descrito en la etapa 3.7: ranking fijo por ubicación, asignación secuencial de lo que queda,
señal `comprar_en_cd` cuando la necesidad acumulada supera el stock (B:motor/traslados.py:65-107).

### 5.3 Traslados laterales

[HOY] Solo informativos: un texto con otras ubicaciones que tienen stock (B:motor/traslados.py:117-145).
La bodega central no aparece en esa lista porque no está entre las "operativas"
(B:motor/parametros.py:243-254).

### 5.4 Inconsistencias conocidas (todas [HOY], con cita)

1. **Reglas de centralización distintas entre módulos.** `abastece_cd` usa "clase local D +
   agregada-solo-D A/B" (B:motor/lead_time.py:206-215), pero la elegibilidad para traslado usa
   "clase local C o D + agregada (todas las ubicaciones) A/B" (B:motor/traslados.py:66-70), y la
   columna "ubicaciones que consolida el CD" usa esa misma regla vieja (B:motor/pipeline.py:294-313).
   Resultado: hay sucursales que reciben traslado sin estar marcadas como abastecidas por el CD,
   y viceversa.
2. **La compra neta nunca difiere del sugerido en el motor.** Las filas elegibles para traslado
   son de clase local C/D (B:motor/traslados.py:66-70) y las que generan sugerido son de clase
   local A/B (B:motor/sugerido.py:163-168); como son conjuntos disjuntos, `compra_neta = sugerido`
   siempre que hay sugerido y el traslado nunca lo descuenta (B:motor/traslados.py:110-114). El
   traslado solo vive en su propia columna.
3. **La plataforma rehace la cadena con una tercera regla.** Al aplicar la reposición al nivel
   máximo, recalcula traslado/compra neta/comprar en CD usando `abastece_cd == "Si"` y el
   `sugerido` (no la necesidad bruta), y ahí sí resta el traslado de la compra neta
   (A:services/nivel_maximo.py:135-166). Para los mismos datos, motor y plataforma pueden mostrar
   compras netas distintas.
4. **El stock del CD no se netea.** El mismo stock de la bodega central es el `stock_activo` de la
   fila del CD (B:motor/sugerido.py:147) y a la vez el pozo que se reparte a las sucursales
   (B:motor/traslados.py:58-63, 84-85); lo que se promete en traslado no se descuenta en la fila del
   CD ni el `comprar_en_cd` se reconcilia con el sugerido del CD.
5. **Las compras directas ignoran el stock del resto de la red.** Una sucursal A/B compra al
   proveedor aunque el CD u otra sucursal tengan stock; la única señal es el texto de traslado
   lateral, que no incluye al CD (B:motor/traslados.py:117-145; B:motor/parametros.py:243-254).
6. **Una ubicación solo existe si vendió.** Sin venta en 12 meses no hay fila, y su stock queda
   invisible para la red (B:motor/clasificacion_abc.py:107-111; B:motor/parametros.py:49-58).
7. **La serie mostrada del CD no cuadra con su demanda.** Las columnas de venta mensual del CD
   muestran solo su venta propia; su demanda es la consolidación (B:motor/demanda.py:160-163).
8. **Prioridad, LT de traslado y ubicaciones operativas están escritos en el código** por
   nombre de ubicación (B:motor/parametros.py:179-186, 226-254). Nada de eso sirve para otra
   empresa.
9. **Valor por defecto del lead time distinto** entre motor (3) y plataforma (8); gana la
   plataforma en cada corrida (B:motor/parametros.py:143-157; A:services/config_modelo_service.py:25;
   B:jobs/correr_motor_real.py:191-192).
10. **El simulador usa otra regla de "clase que compra"**: "local **o** agregada en {A, B}"
    (A:services/simulador_service.py:125-127), mientras el motor y la reposición al máximo usan
    "agregada en el CD, local en la sucursal" (B:motor/sugerido.py:163-168;
    A:services/nivel_maximo.py:82-101). La propia plataforma registra que la regla "o" produjo
    compras duplicadas (A:services/nivel_maximo.py:89-96).
11. **El ciclo de pedido se aplica al traslado CD → sucursal** como si fuera una compra, mientras
    el día de gestión no (B:motor/safety_stock.py:29; B:motor/sugerido.py:158-162;
    B:motor/parametros.py:163-165).

[MEJORA] En el SaaS, una sola función debe decidir "quién abastece a quién" por producto ×
ubicación (directo / vía CD / contra pedido), y de ahí deben derivar la demanda consolidada del
CD, la elegibilidad de traslado, el reparto y la compra neta. El stock de toda la red debe
netearse en orden: stock propio → tránsito propio → stock del CD → stock excedente de otras
ubicaciones → compra al proveedor, con cada paso visible en la salida.

---

## 6. Motor secundario: política (R,S) con clusters

Hecho para una sola bodega (e-commerce) sobre productos "padre" (grupo de equivalentes), con
funciones puras y aritmética exacta (A:canal_digital/corrida.py:1-7; A:canal_digital/numeros.py:6-9).

### 6.1 Clasificación en clusters Frecuencia-Piezas-Valor

[HOY] Entra, por producto padre, la venta neta de los últimos 12 meses cerrados (unidades y
valor por mes) y la fecha de su primera venta en toda la empresa (A:canal_digital/clasificacion.py:3-5).

- **Estado**: SIN MOVIMIENTO (ningún mes con neto > 0), NUEVO (primera venta hace menos de 6
  meses; no se clasifica), CLASIFICADO (el resto) (A:canal_digital/clasificacion.py:10-14, 237-243).
- **Frecuencia (F)**: meses con neto > 0: A de 8 a 12, B de 5 a 7, C de 1 a 4
  (A:canal_digital/clasificacion.py:15, 154-161).
- **Piezas (P)** y **Valor (V)**: Pareto de unidades y de valor sobre los productos CLASIFICADOS;
  orden descendente con desempate por valor y luego código; la letra se decide por el acumulado
  **antes** del producto: A si < 80 %, B si < 95 %, C el resto (A:canal_digital/clasificacion.py:16-22, 164-194).
- **Cluster** = F + P + V ("ABC"); siempre existen los 27 en el resumen
  (A:canal_digital/clasificacion.py:23-24; A:canal_digital/politica.py:31-33).
- Validaciones automáticas: acumulados cierran en 100 %, partición de unidades, 27 celdas,
  proporciones cerca de 80/15/5, ningún código hijo suelto (A:canal_digital/clasificacion.py:368-575).

### 6.2 Política por cluster y bodega

[HOY] Para cada cluster, una fila dice el **modo** (A:canal_digital/politica.py:5-10):

- `formula`: `S = D × (L + R) + z × σ × √(L + R)`; se pide `S − posición`.
- `contra_pedido`: sugerido 0 (solo se compra cuando el cliente lo pide).
- `minimo_fijo`: se piden `minimo_fijo` unidades solo cuando la posición es 0 o menos.

El z se valida contra el nivel de servicio declarado con tolerancia 0,01
(A:canal_digital/politica.py:42-45, 129-138). La letra de Piezas no cambia parámetros en la siembra,
y existe una función para editar una fila y copiarla a las tres letras de Piezas
(A:canal_digital/politica.py:13-16, 250-267). Siembra provisoria (A:canal_digital/politica.py:272-282):

| Frecuencia | Valor A | Valor B | Valor C |
|---|---|---|---|
| A | fórmula, NS 95 % (z 1,65) | fórmula, NS 97 % (z 1,88) | fórmula, NS 98 % (z 2,05) |
| B | fórmula, NS 90 % (z 1,28) | fórmula, NS 95 % (z 1,65) | fórmula, NS 95 % (z 1,65) |
| C | contra pedido | contra pedido | mínimo fijo 1 |

### 6.3 Reposición semanal

[HOY] Todo en semanas calendario (A:canal_digital/reposicion.py:3-19, 248-281):

```
D        = promedio de las unidades netas semanales (52 semanas; menos si hay poca historia)
σ        = desviación muestral (n − 1) de esas semanas; 0 si n − 1 <= 0
L        = lead time en semanas (días / 7), ya con el día de gestión
R        = 1 semana
SS       = z × σ × √(L + R)
S        = D × (L + R) + SS
posición = disponible + en tránsito − comprometido     (comprometido 0 si no hay dato)
necesidad = MAX(0, S − posición)
sugerido  = menor múltiplo de `multiplo` >= MAX(necesidad, minimo_compra); 0 si no hay necesidad
```

Mínimo y múltiplo por defecto 1 y 1 con bandera "valor por defecto" porque no hay fuente de
datos todavía (A:canal_digital/reposicion.py:33-34, 227-241). El redondeo cumple mínimo y múltiplo
a la vez y tolera diferencias de punto flotante (A:canal_digital/reposicion.py:27-31, 150-168).
Cada resultado trae un **motivo** (FORMULA_PIDE, FORMULA_CUBIERTO, CONTRA_PEDIDO,
MINIMO_FIJO_PIDE, MINIMO_FIJO_CUBIERTO, NUEVO, SIN_MOVIMIENTO) y **banderas** (HISTORIA_CORTA,
MUESTRA_INSUFICIENTE, MINIMO_POR_DEFECTO, MULTIPLO_POR_DEFECTO, COMPROMETIDO_SIN_DATO)
(A:canal_digital/reposicion.py:48-62).

[HOY] Las ventas semanales se arman netas de devoluciones; la devolución cuenta en la semana de
la venta original cuando se encuentra el documento de referencia
(A:canal_digital/ventas_semanales.py:5-15, 147-157). El lead time es el global del proveedor que
publica el motor principal, más el día de gestión, con respaldo de 3 días
(A:services/canal_digital_calculo.py:9, 229-274).

**Ejemplo.** D = 3 u/semana, σ = 2, L = 4 días = 0,571 semanas, R = 1 → L + R = 1,571; cluster
con NS 95 %, z = 1,65 → SS = 1,65 × 2 × √1,571 = 4,14; S = 3 × 1,571 + 4,14 = 8,85;
posición = 5 → necesidad 3,85. Con mínimo de compra 10 y múltiplo 6 → **12 unidades**.

### 6.4 Explicación paso a paso

[HOY] Un módulo genera, para un producto, la lista de pasos "título / fórmula / con los números /
resultado" a partir de los intermedios ya calculados, sin recalcular nada: frecuencia, producto
nuevo, Pareto de piezas, Pareto de valor, cluster y política, D, σ, plazos, SS, S, posición,
necesidad, redondeo y sugerido (A:canal_digital/paso_a_paso.py:1-7, 70-87, 136-350).

### 6.5 Qué conviene fusionar [MEJORA]

Del **motor secundario** al SaaS:
- Estados explícitos NUEVO / SIN MOVIMIENTO / CLASIFICADO y la ventana que empieza en la primera
  venta (en vez de rellenar ceros).
- Segmentación en tres ejes (frecuencia, piezas, valor) y **política por segmento** con modos
  fórmula / contra pedido / mínimo fijo, configurable por ubicación.
- Nivel de servicio como dato de entrada, z derivado y validado.
- Posición de inventario con comprometido; MOQ y múltiplo en el redondeo; banderas cuando falta
  el dato.
- Motivo + banderas + paso a paso como parte del contrato de salida.
- Aritmética determinista (dos corridas con los mismos datos dan lo mismo).

Del **motor principal** al SaaS:
- Multi-ubicación con bodega central, consolidación de demanda y reparto por prioridad (corregido
  según 5.4).
- Lead time calculado desde OC → recepción con corte de la cola, y la jerarquía
  proveedor × ubicación → proveedor → respaldo.
- Winsorización robusta (mediana + MAD) como opción de limpieza.
- Grupo de reemplazos aplicado a venta, stock y tránsito.
- Tránsito con ventana de vigencia y fecha "pedido desde".
- Configuración versionada con rangos, auditoría y simulador.

Decisión a tomar: un solo motor con **granularidad diaria o semanal configurable** por empresa,
donde "ciclo de pedido" y "R" sean el mismo parámetro.

---

## 7. [MEJORA] Lo que falta para ahorrar costos de verdad (priorizado)

Solo se nombran; otro equipo investiga las mejores prácticas.

1. **MOQ, múltiplos y unidad de empaque por producto × proveedor.** El motor principal no los
   tiene; el secundario los contempla pero sin fuente de datos (A:canal_digital/reposicion.py:33-34).
2. **Mínimo de pedido por proveedor y consolidación de OC.** Hoy la salida es por producto ×
   ubicación; no existe el paso "armar la OC por proveedor" (monto mínimo, flete, completar el
   pedido con lo que más conviene adelantar).
3. **Nivel de servicio por segmento que pondere valor y margen**, no solo frecuencia (hoy Z por
   clase de frecuencia: B:motor/parametros.py:205).
4. **Demanda intermitente.** Series con muchos ceros necesitan métodos propios (tipo Croston /
   SBA / TSB) en lugar de promedio + winsorización.
5. **Estacionalidad y tendencia.** Hoy la demanda es un promedio plano de 6 o 12 meses
   (B:motor/parametros.py:97-99).
6. **Variabilidad del lead time** en el stock de seguridad (hoy un único promedio recortado:
   B:motor/lead_time_proveedor.py:88).
7. **Presupuesto y priorización bajo restricción.** No existe un tope de compra por período ni
   un orden de qué comprar primero si no alcanza.
8. **Neteo real de la red** (CD ↔ sucursales ↔ laterales) como decisión, no como texto
   (sección 5.4).
9. **Comprometido / reservas de clientes** en la posición de inventario
   (A:canal_digital/reposicion.py:35).
10. **Métricas de resultado**: nivel de servicio real (quiebres, fill rate), días de inventario,
    exceso y obsoletos, adherencia al sugerido (qué se compró vs. qué se sugirió), ahorro por
    precio y por no sobrecomprar. Hoy solo hay el simulador what-if y el detalle
    "aporta / sin efecto" de las reglas manuales (A:services/simulador_service.py:1-12;
    A:services/detalle_sugerencia_service.py:47-50).
11. **Precio de compra multi-proveedor y multi-lista** con vigencia, para elegir proveedor y
    medir el ahorro (hoy una sola lista de un proveedor: B:motor/pipeline.py:44-68).
12. **Evaluar una ubicación por su stock y no solo por su venta** (B:motor/parametros.py:49-58).
13. **Arranque de producto o ubicación nueva** (perfil de productos o ubicaciones similares) en
    vez de clase D por defecto.
14. **Ventana de tránsito en función del LT del proveedor** y alerta de OC vencidas (hoy 30/180
    fijos: B:motor/parametros.py:193-194).

---

## 8. Contrato de salida propuesto

Una fila por **producto maestro × ubicación × corrida**. Mapea y generaliza las 82 columnas del
CSV del prototipo (71 del contrato más 11 de stock por ubicación) (B:motor/pipeline.py:422-500),
la columna `nivel_maximo` de la plataforma
(A:services/nivel_maximo.py:187, 213) y los motivos/banderas del motor secundario
(A:canal_digital/reposicion.py:48-62).

### 8.1 Columnas

| Grupo | Columna | Tipo | Origen en el prototipo |
|---|---|---|---|
| Identidad | `empresa_id`, `corrida_id`, `fecha_corte`, `periodo_ultimo_mes` | texto / fecha | B:motor/pipeline.py:254, 448 |
| Producto | `producto_id` (maestro), `codigos_equivalentes`, `descripcion`, `marca`, `categoria`, `unidad_medida`, `origen` (nacional / importado) | texto | B:motor/pipeline.py:423-424, 451-459 |
| Proveedor | `proveedor_id`, `proveedor_nombre`, `proveedor_origen` (maestro / OC reciente / deducido) | texto | B:motor/pipeline.py:432 |
| Ubicación | `ubicacion_id`, `ubicacion_nombre`, `rol` (CD / sucursal), `prioridad_reparto` | texto / entero | B:motor/pipeline.py:425-426, 438 |
| Segmentación | `meses_con_venta_3m/6m/12m`, `clase_local`, `clase_agregada`, `estado` (nuevo / sin movimiento / clasificado), `cluster` (F-P-V) | entero / texto | B:motor/pipeline.py:427-431; A:canal_digital/clasificacion.py:44-47 |
| Historia | `venta_mes_01..12` (sin winsorizar), `prom_3m`, `prom_6m`, `prom_12m` | número | B:motor/pipeline.py:444-447 |
| Demanda | `demanda_mensual`, `desv_std_mensual`, `demanda_diaria`, `ventana_meses_usada`, `metodo_demanda` | número / texto | B:motor/pipeline.py:439-441 |
| Plazos | `lead_time_proveedor_dias`, `lt_origen`, `lt_n_muestras`, `lt_cd_a_ubicacion_dias`, `lt_efectivo_dias`, `ciclo_pedido_dias`, `abastece_cd` | número / texto | B:motor/pipeline.py:433-437 |
| Niveles | `stock_seguridad`, `nivel_servicio_objetivo`, `z`, `punto_pedido`, `nivel_maximo` | número | B:motor/pipeline.py:449, 460; A:services/nivel_maximo.py:213 |
| Posición | `stock_disponible`, `stock_transito`, `transito_pedido_desde`, `comprometido`, `posicion_inventario`, `stock_cd`, `stock_otras_ubicaciones` (JSON ubicación → cantidad) | número | B:motor/pipeline.py:465-467, 500; B:motor/sugerido.py:108-113 |
| Decisión | `necesidad_bruta`, `sugerido_modelo`, `sugerido_traslado_cd`, `compra_neta`, `comprar_en_cd`, `traslado_lateral_sugerido` (JSON), `ajuste_minimo_fijo`, `ajuste_manual`, `sugerido_final`, `cantidad_oc` (tras MOQ/múltiplo), `pedir` | número / booleano | B:motor/pipeline.py:460-471 |
| Dinero | `costo_unitario`, `valor_sugerido`, `precio_recomendado_compra`, `lista_precio_recomendada`, `ahorro_estimado` | número / texto | B:motor/pipeline.py:450, 463, 484-485 |
| Explicación | `motivo` (código), `banderas` (lista), `explicacion` (JSON de pasos: título, fórmula, números, resultado) | texto / JSON | A:canal_digital/reposicion.py:48-62; A:canal_digital/paso_a_paso.py:70-87 |

[MEJORA] Reemplazar las columnas fijas "stock por ubicación" del prototipo (una columna por
sucursal, que obliga a tocar código al agregar una: B:motor/parametros.py:256-272) por un JSON o
una tabla hija `stock_red(producto, ubicacion, cantidad)`.

### 8.2 Cómo se explica cada número al usuario

Cada fila debe poder mostrar un "cómo se calcula" en el formato del motor secundario: paso,
fórmula, números puestos en la fórmula y resultado (A:canal_digital/paso_a_paso.py:70-87). Plantilla
genérica, con los valores del ejemplo encadenado de la sección 3:

1. **Clase**: "Vendió en 4 de los últimos 6 meses (y en 2 de los últimos 3; 7 de los últimos 12)
   → clase B. Umbral A: 5 o más de 6." Si aplica: "A nivel empresa vendió en 6 de 6 → agregada A".
2. **Demanda**: "Últimos 6 meses: 2, 3, 0, 4, 2, 15. El 15 se recortó a 6,95 por ser atípico
   (mediana 2,5 + 3 × 1,4826 × MAD 1,0). Promedio = 2,99 por mes = 0,136 por día (÷ 22)."
3. **Variabilidad**: "La venta mensual varía ± 2,35 unidades (desviación estándar muestral de la
   serie recortada)."
4. **Proveedor y plazo**: "Proveedor P (última OC de reposición del 12-05). Lead time 3,0 días
   (promedio de sus OC, descartando el 30 % más lento) + 1 día de gestión = 4 días."
5. **Quién abastece**: "Clase local B → compra directa al proveedor" o "Clase local D y A a nivel
   empresa → lo abastece la bodega central (traslado 2 días)".
6. **Stock de seguridad**: "1,282 (90 % de servicio, clase B) × 2,35 × √((4 + 5) / 22) = 1,93
   → 2 unidades."
7. **Nivel que se busca tener**: "0,136 × (5 + 4) + 2 = 3,22 → nivel máximo 4 (redondeando hacia
   arriba) / punto de pedido 3."
8. **Lo que ya hay**: "Stock 1 + en tránsito 0 (ninguna OC pendiente de los últimos 30 días) −
   comprometido 0 = posición 1."
9. **Sugerido**: "3,22 − 1 = 2,22 → 2 unidades (motor); con reposición al nivel máximo, 4 − 1 =
   3." (La fila dice cuál regla ganó y por qué.)
10. **Traslado / compra neta**: "La bodega central tiene 10; antes en prioridad piden 9; te
    alcanza 1 por traslado; compra neta 1" o "No se abastece del CD: compra neta = sugerido".
11. **Ajustes**: "Mínimo fijo de 2 en esta ubicación ya cubierto" / "Sugerencia manual +3 (motivo:
    promoción)".
12. **Cantidad final de OC**: "Necesidad 3; mínimo de compra del proveedor 10; múltiplo 6 → 12."
13. **Dinero**: "12 × $ costo = valor; mejor precio disponible en lista X (ahorro vs. último
    precio pagado)."
14. **Motivo y banderas**: "FORMULA_PIDE; banderas: HISTORIA_CORTA (solo 8 meses de venta),
    MINIMO_POR_DEFECTO (sin MOQ cargado)".

Regla de diseño: el texto se genera **desde los intermedios guardados**, nunca recalculando, de
modo que si el texto y la grilla discrepan, el error está en el cálculo y no en la explicación
(A:canal_digital/paso_a_paso.py:3-7).
