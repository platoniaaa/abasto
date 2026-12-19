# 03 · Motor de cálculo

> Versión 2 · 01-11-2026 · Dueño: autor del capítulo 03 (motor) · Estado: borrador corregido tras la revisión independiente, para revisión del editor jefe y del fundador.

**Cómo leer este capítulo.** Cada tema parte con un párrafo "En simple" para el fundador. Después vienen las fórmulas con sus símbolos y unidades, un ejemplo numérico chico y los requisitos con criterios comprobables. La sección 3.20 junta los ejemplos como casos de prueba dorados (GD-nn). Un ingeniero, o un agente de código, debe poder construir el motor y sus pruebas solo con este capítulo, con 00 y con los contratos que se citan.

---

## 1. Alcance

**Cubre** (dueño según 00 §1.2):
- Orden del cálculo y corrida: disparo, cola, reintento y último cálculo bueno.
- Base de tiempo en días hábiles sobre la regla única de día hábil de 02 (RF-DAT-023): H_m, H_año, plazos entre fechas, días de pedido, R y espera E.
- Posición de inventario, tránsito, comprometido, marca "ya en borrador" y detección de recepciones inferidas.
- Depuración de la demanda: documentos mapeados, códigos equivalentes, días censurados con el factor c, meses censurados, ventas especiales, winsorización corregida, piso 0, demanda diaria y desviación.
- Segmentación: clase de frecuencia, clase de valor, patrón de demanda, marca crítico, estados (nuevo, sin movimiento, estacional), histéresis, cortes configurables y su vista previa.
- Plazo de entrega: medición, mediana, atípicos, OC abiertas censuradas, jerarquía, fuente, σ_L, P90 y CV_L.
- Nivel de servicio (CSL), factor k, stock de seguridad, Poisson, quiebres al año, fill rate estimado y CSL económico de referencia.
- Los cuatro modos de la etapa 1, "no comprar", política asignada y política efectiva.
- Árbol de decisión Pasos 0 a 15 con sus motivos.
- Unidades de medida, factor, MOQ, múltiplo y redondeo; productos fraccionables.
- Relleno del monto mínimo y ciclo mínimo por monto.
- Red del plan Pago: regla única de abastecimiento, demanda de red, compra por escalón, reparto igualando cobertura, traslados por exceso real, y su apagado en el plan Gratis.
- Cálculo diario de ajustes manuales y reglas recurrentes (la aritmética; el flujo es de 04).
- Semáforo de confianza.
- Contrato de resultado (C2), catálogo de motivos y banderas, explicación paso a paso (C3).
- Configuración versionada con rangos, pantallas de configuración del motor y de políticas, vista previa.
- Simulación de opciones para el onboarding (C9) y conversión determinista de las respuestas de servicio del onboarding (OB14 y OB15 de 05) en parámetros.
- Propuestas que origina el motor: recepciones inferidas, ventas especiales, estacionales y reemplazos.
- Compatibilidad con el prototipo y casos de prueba dorados.
- Mejoras del motor de la etapa 4 (sección 10), entre ellas el simulador "¿qué pasa si?" [PROPUESTA].

**No cubre** (se remite al dueño):
- Pantallas de sugerencias, armado, aprobación, envío y recepción de la OC, documento de traslado, indicadores, línea base y modo sombra → 04. El modo sombra no cambia el cálculo: el motor corre igual.
- Conversación de Abastin, onboarding y presentación de propuestas → 05. Abastin no calcula: lee lo que entrega este capítulo.
- Cargas, validación por fila, cuarentena, mapeo de columnas y de documentos, maestros y calendario como datos → 02.
- Planes, límites y funciones habilitadas → 01 (contrato C6). El límite de productos lo hace cumplir 02 al cargar; el motor calcula todos los productos que tiene el maestro.
- Tiempos de cómputo, cola técnica, espera entre reintentos y monitoreo → 06. Modelo físico y API → 07.

---

## 2. Decisiones que aplica

| Decisión del fundador | Fuente | Dónde se cumple |
|---|---|---|
| Comprar mejor y ahorrar (menos quiebres y menos sobrestock), explicando cada número | [ESP Producto] | §3.15, RF-MOT-133 |
| Reutilizar del prototipo lo que funciona (clase de frecuencia, winsorización corregida, plazos desde OC y recepciones, stock de seguridad, nivel objetivo, tránsito, códigos equivalentes; del motor secundario: estados nuevo y sin movimiento, nivel de servicio como dato, MOQ y múltiplo, motivos, banderas y explicación paso a paso) | [ESP Motor] | §3.19, RF-MOT-155 |
| Calendario por empresa y sucursal con feriados de Chile; todo en días hábiles | [ESP Motor] | §3.2 |
| Posición de inventario única; negativo como 0; tránsito de OC enviadas por su saldo; OC atrasadas avisan; recepciones marcadas o inferidas | [ESP Motor] | §3.3 |
| Demanda corregida por días censurados | [ESP Motor] | §3.4 |
| Plazo por mediana con al menos 3 recepciones y variabilidad guardada | [ESP Motor] | §3.6 |
| Cada producto con política explícita; se elimina "solo A y B compran" | [ESP Motor] | §3.8, §3.9 |
| Cuatro modos en la etapa 1, asignables a empresa, proveedor, segmento o producto; gana lo más específico | [ESP Motor] | §3.8, RF-MOT-075 |
| Poisson en enteros si la venta esperada en R + L es menor a 10 | [ESP Motor] | RF-MOT-063 |
| Días de pedido reales por proveedor | [ESP Motor] | RF-MOT-013 |
| Nivel de servicio por ciclo explicado con quiebres al año, diferenciado por frecuencia y valor, con marca de producto crítico | [ESP Motor] | §3.7 |
| Unidades de compra, factor, MOQ, múltiplos y redondeo | [ESP Motor] | §3.10 |
| Relleno del monto mínimo solo si conviene frente al flete | [ESP Motor] | §3.11 |
| Red del plan Pago: compra por escalón de la central, reparto igualando cobertura, traslados solo con exceso real; apagada en el plan Gratis | [ESP Motor] | §3.12 |
| Calidad de datos: cuarentena, semáforo de confianza, documentos mapeados, ventas especiales confirmadas, estacionales detectados | [ESP Motor] | §3.4, §3.5, §3.14, §3.18 |
| Ahorro demostrable con línea base congelada, modo sombra y 7 indicadores | [ESP Motor] | 04; el motor entrega los datos (C2) |
| Segmentación en tres ejes calculados solos (frecuencia por sucursal; valor ABC 80/95 a nivel de red con alternativas; patrón ADI/CV²), más la marca crítico; sin XYZ; el usuario ve la política y su porqué; histéresis de dos meses; meses casi sin stock no cuentan; cortes configurables con vista previa | [ESP Motor] | §3.5 |
| Abastin recomienda con el árbol determinista (Pasos 0 a 15; Paso 16 después) | [ESP Motor] | §3.9; §10 |
| Dos errores del prototipo confirmados y corregidos | [ESP Motor] | RF-MOT-156 (CI-01 y CI-02) |
| En el plan Gratis la lógica de red está apagada | [ESP Motor] | RF-MOT-110 |
| Pruebas: donde no hay cambio intencional, el motor nuevo da lo mismo que el prototipo; cada corrección tiene su prueba | [ESP Motor] | §3.19, §3.20 |
| Cálculo en segundo plano, aviso al terminar; si falla se conserva el último cálculo bueno | [ESP Recorrido] | RF-MOT-002 a RF-MOT-004 |
| La IA no inventa números ni guarda nada sin confirmación | [ESP Recorrido] | RF-MOT-080, RF-MOT-143, RF-MOT-146, RF-MOT-150 |
| Motor en Python con Polars, en un trabajador con cola | [ESP Arquitectura] | 06; RNF-MOT-005 |
| Mejoras del motor en la etapa 4 | [ESP Etapas] | §10 |

---

## 3. Requisitos funcionales

### 3.0 Símbolos, unidades y reglas numéricas

Los símbolos siguen [EXP Convenciones]. Toda unidad va entre corchetes. "Días" en una fórmula son siempre **días hábiles** de la sucursal que corresponde; una duración en días corridos lo dice en su nombre (00 §0 regla 4).

| Símbolo | Significado | Unidad |
|---|---|---|
| i, j | Producto, sucursal | — |
| D | Fecha de datos de la corrida ("hoy" para el motor) | fecha |
| d | Un día hábil | fecha |
| F, C, T | Stock físico, comprometido, tránsito | u |
| IP | Posición de inventario | u |
| V(d), V*(d) | Venta base del día; venta del día con la censura reconstruida | u |
| x_m, D_m | Demanda mensual antes y después de winsorizar y del piso 0 | u/mes |
| H_m, H̄, H_año | Días hábiles del mes, promedio mensual y del año | días hábiles |
| DD_m, DD | Demanda diaria del mes y demanda diaria media | u/día hábil |
| D̄ | Demanda mensual media = DD × H̄ | u/mes |
| σ_m | Desviación de la demanda mensual | u/mes |
| L | Plazo de entrega | días hábiles |
| R | Período de revisión | días hábiles |
| E | Espera hasta el próximo día de pedido | días hábiles |
| PI | Intervalo de protección de un modo (en la notación de 00, "R + L") | días hábiles |
| λ | Venta esperada en el intervalo de protección = DD × PI | u |
| CSL, k | Nivel de servicio por ciclo y su factor de seguridad | fracción; — |
| SS, s, S | Stock de seguridad, punto de pedido, nivel objetivo | u |
| Q_bruta, q | Cantidad antes y después del redondeo | u |
| Q_lote | Lote del modo con punto de pedido | u |
| MOQ, m, f | Mínimo de compra, múltiplo (ambos en unidades base) y factor (unidades base por unidad de compra) | u; u; u/unidad de compra |
| u | Umbral de redondeo | fracción de m |
| v | Costo vigente del producto: el que fija 02 RF-DAT-016.CA1 (primero el de la foto de stock más reciente que trajo costo, después `producto.costo_unitario_clp`, después `costo_compra_clp` / f del proveedor principal), sin IVA y por unidad base. Es el costo de la clase de valor, del stock valorizado, del monto sugerido y de los costos de mantener; el costo de compra al proveedor se nombra aparte (§3.11) | CLP/u |
| h | Costo anual de mantener | fracción/año |
| c | Factor de corrección de la demanda censurada | fracción |

**Reglas numéricas comunes** (valen para todo el capítulo):
- **N1. Redondeos con nombre.** `techo(x)` es el menor entero ≥ x; `piso(x)`, el mayor entero ≤ x; `redondeo_comercial(x) = piso(x + 0,5)`. `techo_a_multiplo(x, m) = m × techo(x / m)` y `piso_a_multiplo(x, m) = m × piso(x / m)`, ambos con tolerancia: si |x/m − e| ≤ 10⁻⁹ × máx(1; |x/m|) para un entero e, se usa e [A:canal_digital/reposicion.py:150-160].
- **N2. Mediana y percentiles.** Con n par, la mediana es el promedio de los dos valores centrales. El percentil p usa interpolación lineal sobre los datos ordenados en la posición p × (n − 1), contando desde 0 (igual a PERCENTIL.INC de Excel) [B:motor/lead_time_proveedor.py:55-63].
- **N3. Desviación estándar.** Siempre muestral (n − 1), como el prototipo [B:motor/demanda.py:51; A:canal_digital/reposicion.py:171-188]. Con n < 2 vale 0 y la fila lleva la bandera MUESTRA_INSUFICIENTE.
- **N4. Decisiones de corte con aritmética exacta.** El Pareto de valor, las comparaciones de una fracción con un umbral y el redondeo a múltiplo se calculan con fracciones o decimales exactos, comparando en cruz, como el motor secundario [A:canal_digital/numeros.py:1-9; A:canal_digital/clasificacion.py:26-28].
- **N5. Hoy.** "Hoy" es la `fecha_datos` de la corrida, nunca el reloj (00 §3.4).
- **N6. Precisión guardada.** Cantidades y niveles reales con 4 decimales; fracciones con 4; montos con 2 decimales; k con 3 decimales. Lo que ve el usuario sigue 00 §3.3, §3.6 y §3.7.

---

### 3.1 Orden del cálculo y corrida

**En simple.** Cada vez que llegan datos nuevos, el motor rehace todo el cálculo de la empresa en segundo plano, siempre en el mismo orden. Mientras calcula, la pyme sigue viendo el último resultado bueno. Si algo falla, reintenta y avisa.

**Orden fijo del cálculo.**

| # | Etapa | Dónde se especifica |
|---|---|---|
| 1 | Foto de entrada: cargas aceptadas (C1), estado de compras (C5), maestros, calendario, configuración vigente | RF-MOT-001 |
| 2 | Calendario: días hábiles, H_m, H̄, H_año por sucursal | §3.2 |
| 3 | Códigos equivalentes: la historia, el stock y el tránsito pasan al sucesor | RF-MOT-031 |
| 4 | Documentos → venta diaria y devoluciones | RF-MOT-030 |
| 5 | Estado de cada día (con stock, censurado, desconocido) | RF-MOT-032 |
| 6 | Recepciones inferidas (detección y ajuste provisional del tránsito) | RF-MOT-024 |
| 7 | Posición de inventario | §3.3 |
| 8 | Reconstrucción de los días censurados | RF-MOT-033 |
| 9 | Ventas especiales: separar las confirmadas y detectar candidatas | RF-MOT-035 |
| 10 | Meses censurados | RF-MOT-034 |
| 11 | Winsorización y piso 0 | RF-MOT-036 |
| 12 | Clasificación mensual (frecuencia, valor, patrón, estacional, histéresis) y estados diarios (nuevo, sin movimiento) | §3.5 |
| 13 | Demanda diaria DD y desviación σ_m | RF-MOT-037 |
| 14 | Plazos, R y E | §3.2, §3.6 |
| 15 | Semáforo de confianza | §3.14 |
| 16 | Árbol provisional → regla de abastecimiento en red (Pago) → árbol final → política efectiva | §3.9, §3.12, RF-MOT-075 |
| 17 | Niveles: CSL, k, SS, s, S, λ (normal o Poisson) | §3.7, §3.8 |
| 18 | Cantidad bruta y redondeo | §3.10 |
| 19 | Red: compra por escalón, reparto y traslados (Pago) | §3.12 |
| 20 | Monto mínimo por proveedor × sucursal | §3.11 |
| 21 | Motivos, banderas y explicación | §3.15 |
| 22 | Ajustes manuales y reglas recurrentes | §3.13 |
| 23 | Guardado de una vez, cambio de resultado vigente y eventos | RF-MOT-003 |

La winsorización (etapa 11) trabaja sobre la ventana de 12 meses y no depende de la clase. La clasificación (etapa 12) usa la demanda mensual ya depurada (etapas 8 a 11), y su clase de frecuencia elige la ventana de la media en la etapa 13. Por eso no hay dependencia circular.

#### RF-MOT-001 · Orden fijo y foto de entrada de la corrida

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el motor calcula siempre en el orden de la tabla anterior y sobre una foto fija de los datos aceptados, la configuración y el calendario. Así una corrida se puede repetir y dar lo mismo, y cada número tiene su porqué trazable. Una fila con error no tumba la corrida completa.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe ejecutar las etapas de §3.1 en ese orden, y ninguna etapa debe leer un resultado de una etapa posterior de la misma corrida.
  2. **CA2 (por evento).** Cuando parte una corrida, el motor debe fijar su foto de entrada (los `carga_id` aceptados que usa, el estado de compras C5 a ese instante, la `configuracion_version`, la versión de los maestros y del calendario, y la `version_motor` del código) y debe guardarla en `corrida_motor`.
  3. **CA3 (ubicuo).** El motor debe usar solo datos de cargas en estado `aceptada` (C1), nunca de una carga `rechazada`, `en_cuarentena`, `descartada` ni `reemplazada`.
  4. **CA4 (ubicuo).** El motor debe tomar como `fecha_datos` de la corrida la mayor `fecha_datos` de las fotos de stock aceptadas de la empresa; si la empresa todavía no tiene fotos de stock, la mayor fecha de venta aceptada.
  5. **CA5 (por estado).** Mientras la última foto de stock aceptada de una sucursal sea anterior a la `fecha_datos` de la corrida en más de `aviso_datos_antiguos_dias_habiles` (1) días hábiles, el motor debe calcular esa sucursal con su última foto y marcar sus filas con la bandera DATOS_ANTIGUOS (GD-70).
  6. **CA6 (ubicuo).** El motor debe crear una fila de resultado por producto × sucursal activa cuando el producto tiene en esa sucursal stock distinto de 0, venta en los últimos `historia_ideal_meses` (24) meses, tránsito, una política asignada a nivel de producto, la marca crítico, o un estado de ciclo de vida distinto de `activo` con stock. No debe exigir venta en los últimos 12 meses para crear la fila.
  7. **CA7 (no deseado).** Si una etapa lanza un error en un producto × sucursal, entonces el motor debe aislar esa fila (sugerido 0, `es_referencial` verdadero, motivo ERROR_CALCULO, error registrado en el monitoreo) y seguir con las demás; si las filas con error superan `motor_error_filas_max_fraccion` (0,01) del total (comparación exacta, N4), entonces la corrida debe terminar `fallida` (RF-MOT-003): 2 filas con error de 200 dan una corrida exitosa y 2 de 150, una fallida (GD-65).
- **Fuentes:** [ESP Motor]; [ESP Arquitectura]; [PMC §1.1]; [PMC §5.4 punto 6] (en el prototipo una ubicación sin venta en 12 meses no tiene fila); [B:motor/clasificacion_abc.py:107-111]; [EXP §13.1].
- **Relacionados:** `corrida_motor`, `resultado_motor`; C1, C5; RNF-MOT-001; GD-46, GD-65, GD-70.

#### RF-MOT-002 · Disparo y cola de corridas

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una corrida se encola cuando terminan de llegar los datos del día (un envío completo, no cada archivo), cuando cambia algo que altera el cálculo y cuando una persona pide "Recalcular". Mientras la carga inicial está incompleta no se calcula con datos a medias. Hay una sola corrida diaria o manual por empresa a la vez; la más nueva reemplaza a la que todavía espera.
- **Tabla de disparos.** Es la única lista de lo que encola una corrida; `corrida_motor.disparo` guarda la columna `disparo`.

  | # | Disparo | Lo pide | Tipo | `disparo` |
  |---|---|---|---|---|
  | 1 | Termina un envío con al menos una carga `aceptada` (RF-DAT-076.CA1), o se completa la carga inicial (RF-DAT-080.CA4) | 02 | `diaria` | `envio` |
  | 2 | Se libera una carga en cuarentena (RF-DAT-076.CA2) | 02 | `diaria` | `carga` |
  | 3 | Se confirma una versión nueva de configuración (RF-MOT-142, RF-MOT-143), incluido un cambio de `comprometido_fuente` (02 RF-DAT-110.CA5), o se crea, cambia o borra una política asignada (RF-MOT-076) | 03, 02 | `manual` | `configuracion` |
  | 4 | Cambia un maestro que altera el cálculo: datos y marcas del producto (RF-DAT-011.CA5), equivalencias (RF-DAT-012.CA2 y CA7), días de pedido (RF-DAT-017.CA7), rutas (RF-DAT-018.CA6), calendario (RF-DAT-020.CA6), días especiales (RF-DAT-022.CA4), mapeo de documentos (RF-DAT-100.CA5), empresas relacionadas (RF-DAT-102.CA5), o rol, región o "vende al público" de una sucursal (01 RF-PLAT-020.CA6, RF-PLAT-021.CA5) | 02, 01 | `manual` | `maestro` |
  | 5 | Cambia el plan o una función habilitada de la empresa (01 RF-ADM-011.CA4, `empresa.plan_cambiado`; RF-MOT-110.CA4) | 01 | `manual` | `plan` |
  | 6 | Se aplica una propuesta del motor (RF-MOT-150): recepción inferida, venta especial, estacional o reemplazo | 05 (mecanismo C4) | `manual` | `propuesta` |
  | 7 | Un Administrador o un Comprador pulsa "Recalcular" | Persona | `manual` | `manual` |
  | 8 | Vista previa de un cambio (RF-MOT-142) | Administrador | `vista_previa` | `vista_previa` |
  | 9 | Reintento de una corrida fallida (RF-MOT-003.CA2) | Trabajador | el de la corrida | `reintento` |

  Un cambio de feriados de la plataforma no encola corridas: rige desde la próxima corrida de cada empresa (RF-DAT-021.CA6). El evento `carga.aceptada` se sigue emitiendo por cada carga (RF-DAT-076.CA4), pero por sí solo no encola nada.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando 02 pide una corrida al cerrar un envío, al completar la carga inicial o al liberar una carga (filas 1 y 2), el trabajador debe encolar una corrida `diaria` de toda la empresa, aunque las cargas sean de una sola sucursal.
  2. **CA2 (por estado).** Mientras la carga inicial de la empresa no esté completa (RF-DAT-081), el trabajador no debe encolar corridas por las filas 1 a 7 (los cambios de configuración, maestros o plan quedan guardados y rigen desde la primera corrida); la primera corrida la pide 02 justo al completarse la carga inicial (fila 1, RF-DAT-080.CA4).
  3. **CA3 (por evento).** Cuando ocurre un disparo de las filas 3 a 7, Abasto debe encolar una corrida `manual` con su `disparo` y, si lo hizo una persona, con `disparada_por`.
  4. **CA4 (por estado).** Mientras una corrida `diaria` o `manual` de la empresa esté `en_proceso`, el trabajador no debe iniciar otra de esos tipos para la misma empresa; la nueva queda `en_cola`, y si la pidió una persona, Abasto debe mostrarle "Ya hay un cálculo en curso; el tuyo queda en cola".
  5. **CA5 (por evento).** Cuando entra a la cola una corrida `diaria` o `manual` y ya hay otra de esos tipos `en_cola` de la misma empresa, el trabajador debe pasar la anterior a `cancelada`; la que queda usa los datos aceptados al momento de partir (RF-MOT-001.CA2).
  6. **CA6 (por estado).** Mientras la empresa esté `suspendida` o `por_eliminar`, el trabajador no debe iniciar corridas de ella (00 §6.7).
  7. **CA7 (opcional).** Donde la corrida sea `vista_previa`, el trabajador puede ejecutarla en paralelo con las demás, porque nunca se vuelve vigente.
  8. **CA8 (ubicuo).** Una prueba automática del trabajador debe comprobar que un envío con dos cargas aceptadas (stock y ventas del mismo día) produce una sola corrida `diaria` con `disparo` = `envio`, y que el mismo envío con la carga inicial incompleta no produce ninguna.
- **Fuentes:** 00 §6.4; [ESP Recorrido] (cálculo en segundo plano); RF-DAT-076 (una corrida por envío, ninguna con la carga inicial incompleta); RF-DAT-011.CA5, RF-DAT-012, RF-DAT-017, RF-DAT-018, RF-DAT-020 y RF-DAT-022 (cambios que piden corrida).
- **Relacionados:** evento `carga.aceptada` (no dispara por sí solo); campo `corrida_motor.disparo`; máquina de estados de la corrida (00 §6.4); RF-MOT-004.

#### RF-MOT-003 · Falla, reintento y último cálculo bueno

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el resultado de una corrida se guarda completo o no se guarda. Si una corrida falla, se reintenta; si los reintentos se agotan, se avisa y se sigue mostrando el último cálculo bueno. Además se conserva una foto mensual para medir más adelante el error del pronóstico.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando una corrida termina sin error, el motor debe guardar todas sus filas en una sola operación, pasar la corrida a `exitosa`, dejarla como `empresa.corrida_vigente_id` si no es `vista_previa`, y emitir `corrida.exitosa`.
  2. **CA2 (no deseado).** Si una corrida falla, entonces el trabajador debe registrar el error en el monitoreo, dejarla `fallida` y volver a encolarla mientras `intento` < `motor_reintentos_max` (3); la espera entre intentos la fija 06.
  3. **CA3 (no deseado).** Si se agotan los reintentos, entonces el motor debe emitir `corrida.fallida` una sola vez y no debe cambiar `empresa.corrida_vigente_id`.
  4. **CA4 (ubicuo).** Ningún usuario debe ver filas de una corrida que no esté `exitosa`.
  5. **CA5 (ubicuo).** [PROPUESTA: F-21] El motor debe conservar sin borrar, para cada mes cerrado, los resultados de la primera corrida exitosa con `fecha_datos` en el mes siguiente (DD, σ_m, clases, política y niveles por producto × sucursal), para medir el error del pronóstico en la etapa 4 (RF-MOT-209). Esta foto mensual es la excepción de la purga de resultados de 06 RF-SEG-031 y se conserva `retencion_foto_mensual_meses` (25) meses (07 §3.7.1; 00 §8.7).
- **Fuentes:** 00 §6.4; [ESP Arquitectura] (fallas); [EXP §4.2] (foto mensual de DD y σ desde la etapa 1); [EXP §12 brecha 32].
- **Relacionados:** eventos `corrida.exitosa`, `corrida.fallida`; clave `motor_reintentos_max`; GD-47.

#### RF-MOT-004 · Estado del cálculo para el usuario

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** la pyme siempre sabe de qué fecha son los números que ve y si hay un cálculo en curso o fallido.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar a todo usuario que ve sugerencias la `fecha_datos` del último cálculo bueno, la hora en que terminó y si hay una corrida `en_cola` o `en_proceso`.
  2. **CA2 (por estado).** Mientras la última corrida de la empresa esté `fallida` con los reintentos agotados, Abasto debe mostrar "Estos números son del {fecha}. El cálculo de hoy falló y ya le avisamos al equipo de Abasto."
  3. **CA3 (por estado).** Mientras alguna sucursal tenga la bandera DATOS_ANTIGUOS, Abasto debe mostrar "Sucursal {nombre}: los datos de stock son del {fecha}".
  4. **CA4 (por evento).** Cuando termina con éxito una corrida con `disparo` `envio` o `carga`, Abasto debe avisar a quienes subieron las cargas aceptadas de ese envío (o la carga liberada) "Ya están listas las sugerencias con tus datos del {fecha}", con el mecanismo de avisos de 01.
  5. **CA5 (opcional).** Donde el usuario sea Encargado de sucursal, Abasto debe mostrarle el estado y las banderas solo de sus sucursales.
- **Fuentes:** [ESP Recorrido]; [EXP §9.2] (mostrar fecha y hora de los últimos datos).
- **Relacionados:** RF-MOT-001.CA5; mecanismo de avisos (01).

---

### 3.2 Base de tiempo y calendario

**En simple.** Todo plazo y todo ciclo se cuenta en días en que la sucursal atiende. Así un mes con feriados no parece una caída de ventas, y un plazo de 8 días corridos que en realidad son 5 días de trabajo no infla el colchón.

**Definiciones.** El día hábil es de 02: 03 no lo redefine, lo usa. Todo lo demás de esta sección se deriva de esa regla.
```
es_habil(j, d)  = es_dia_habil(j, d) de 02 RF-DAT-023.CA1. Gana la primera regla que aplica:
                  (1) día especial de la sucursal j en d; (2) día especial de toda la empresa (sucursal_id nulo) en d
                      (en ambos, es_cerrado = verdadero: no hábil; falso: hábil);
                  (3) feriado irrenunciable que aplica a j: no hábil;
                  (4) otro feriado que aplica a j: no hábil, salvo que el calendario de j tenga abre_feriados = sí;
                  (5) hábil si el día de la semana de d está en dias_semana_atencion del calendario de j
                      (el propio de j o, si no tiene, el de la empresa: RF-DAT-020.CA2)
                  Un feriado aplica a j si es nacional o irrenunciable, o si es regional de la región de j
                  (y de su comuna, cuando el feriado la indica) (RF-DAT-021.CA2)
siguiente_habil(j, d) = d si es_habil(j, d); si no, el primer día hábil posterior a d
dh(j, a, b)     = dias_habiles_entre(j, a, b) de RF-DAT-023.CA3: días hábiles d de j con a < d ≤ b   [días hábiles]  (0 si b ≤ a)
sumar_habiles(j, a, n) = el día hábil d con dh(j, a, d) = n  (con n negativo, el día d con dh(j, d, a) = −n)
H_m(j)          = dias_habiles_mes(j, m) de RF-DAT-023.CA3                            [días hábiles/mes]
H_m^disp(j)     = días hábiles de j en el mes m desde la primera disponibilidad del producto (mes parcial)
H_año(j)        = Σ H_m(j) en los 12 meses cerrados que terminan en el último mes cerrado antes de D   [días hábiles/año]
                  (ventana móvil, no el año calendario: la usan todas las fórmulas anuales; se pide a 02 que RF-DAT-023.CA2 diga lo mismo)
H̄(j)            = H_año(j) / 12                                                      [días hábiles/mes]
```

**Ejemplo** (calendario de prueba: lunes a viernes, feriado irrenunciable el viernes 18-09-2026). Septiembre de 2026 tiene 22 días de lunes a viernes; menos el 18, H = 21. Una OC enviada el lunes 14-09 y recibida el martes 22-09 tiene L = dh(14-09, 22-09) = 5 días hábiles (15, 16, 17, 21 y 22). Son 8 días corridos: el prototipo usaba 8 como si fueran hábiles.

#### RF-MOT-010 · Calendario hábil por sucursal

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el motor sabe, para cada sucursal y cada fecha, si es día hábil. Es la base de todos los plazos, ciclos y promedios diarios.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe decidir si un día es hábil solo con `es_dia_habil`, `dias_habiles_mes` y `dias_habiles_entre` de 02 (RF-DAT-023.CA1 y CA3), sin una regla propia.
  2. **CA2 (ubicuo).** El motor debe recibir los feriados ya filtrados por sucursal según RF-DAT-021.CA2 (nacionales e irrenunciables en todas; regionales solo en las de esa región y comuna) y no debe volver a filtrarlos.
  3. **CA3 (ubicuo).** Toda duración que entre a una fórmula del motor (L, R, E, PI, ventanas y coberturas) debe estar en días hábiles de la sucursal que corresponde: la de destino para el plazo de un proveedor y para un traslado.
  4. **CA4 (no deseado).** Si 02 informa que un año que el cálculo necesita no tiene feriados cargados (RF-DAT-021.CA5), entonces el motor debe contar ese año sin feriados, como lo entrega 02, y marcar las filas afectadas con CALENDARIO_INCOMPLETO.
  5. **CA5 (ubicuo).** El motor debe usar `dias_habiles_mes_aprox` (22) solo en las pruebas de equivalencia con el prototipo (§3.19), nunca en la corrida de una empresa.
  6. **CA6 (ubicuo).** El motor nunca debe combinar 365, 30,4 ni una duración en días corridos con una demanda por día hábil.
  7. **CA7 (ubicuo).** Con el calendario de prueba, el motor debe dar: el 18-09-2026 no hábil; con `abre_feriados` = sí, el 18-09-2026 sigue no hábil por ser irrenunciable, y un feriado `nacional` en la misma fecha pasaría a hábil; con un día especial de toda la empresa cerrado el 16-09-2026, ese día no es hábil en ninguna sucursal que no tenga su propio día especial abierto (GD-01).
- **Fuentes:** [ESP Motor]; [EXP Convenciones]; [EXP §3.4]; [EXP §12 brecha 1]; 00 §3.4; 00 §1.2 (calendario: datos de 02, cálculo en 03); RF-DAT-021; RF-DAT-023.
- **Relacionados:** entidades `calendario` (con `abre_feriados`), `feriado`, `dia_especial` (02); clave `calendario_dias_semana_defecto`; GD-01.

#### RF-MOT-011 · Días hábiles del mes y del año

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el motor calcula los días hábiles de cada mes y del año por sucursal, porque dividen la demanda y cuentan los ciclos.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe calcular H_m, H_m^disp, H_año y H̄ por sucursal con las fórmulas de §3.2.
  2. **CA2 (ubicuo).** Con el calendario de prueba de §3.2, el motor debe dar H = 21 para septiembre de 2026 (GD-01).
  3. **CA3 (ubicuo).** Las fórmulas anuales (quiebres al año, ciclos al año, costos de mantener por tiempo, relleno y traslados) deben usar H_año de la sucursal.
- **Fuentes:** [EXP Convenciones]; [EXP §3.4]; [EXP §13.3 punto 16].
- **Relacionados:** RF-MOT-037, RF-MOT-064.

#### RF-MOT-012 · Duración entre dos fechas en días hábiles

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** toda duración entre dos fechas (plazo de una recepción, edad de una OC abierta) se mide en días hábiles del calendario de la sucursal de destino. Corrige el primer error confirmado del prototipo.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe medir la duración entre dos fechas a y b como dh(j, siguiente_habil(j, a), siguiente_habil(j, b)), con j la sucursal de destino.
  2. **CA2 (ubicuo).** Para una OC enviada el 14-09-2026 y recibida el 22-09-2026 con el calendario de prueba, el motor debe dar 5 días hábiles, no 8 (GD-01).
  3. **CA3 (ubicuo).** Una OC enviada el sábado 12-09-2026 (no hábil) y recibida el martes 15-09-2026 debe medir dh(lunes 14, martes 15) = 1 día hábil.
  4. **CA4 (no deseado).** Si después de normalizar la fecha de recepción no es posterior a la de envío, entonces el motor debe tratar la observación como error de dato (RF-MOT-050).
- **Fuentes:** [ESP Motor] (error confirmado del prototipo); [EXP §3.4]; [EXP §13.2 error 1]; [B:motor/lead_time_proveedor.py:30] (`(FechaPE − FechaOC).dt.total_days()`: días corridos).
- **Relacionados:** RF-MOT-156 (CI-01).

#### RF-MOT-013 · Oportunidades de pedido, período de revisión R y espera E

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el período de revisión sale de los días reales en que cada proveedor toma pedidos, no de un ciclo fijo. Si hoy no es día de pedido, el pedido del próximo día de pedido también tiene que cubrir la espera.
- **Definición.**
  ```
  Oportunidad de pedido de P para j: día hábil de j que cumple la regla de dia_pedido_proveedor(P, j),
    o la regla general de P si no hay una por sucursal:
      dias_semana:          el día de la semana está en la lista
      cada_dias_habiles = N: los días sumar_habiles(j, ancla, k × N) con k = 0, 1, 2…;
                             ancla = fecha_envio de la última OC enviada de P a j, o el día hábil siguiente a D si no hay
      sin regla (acepta_pedidos = cualquier_dia): todo día hábil de j
  o1 = primera oportunidad posterior a D;  o2 = primera oportunidad posterior a o1
  E  = dh(j, D, o1) − 1                                                [días hábiles]
  R  = dh(j, o1, o2)                    si P tiene dias_semana o cada_dias_habiles
  R  = revision_defecto_dias_habiles (5) y E = 0, si P acepta pedidos cualquier día y el modo es periódico
  R  = 1 y E = 0                        en el modo minimo_maximo (revisión diaria)
  ```
  El intervalo de protección del modo periódico es PI = E + R + L (RF-MOT-070). Por qué E: el stock es el del cierre de D; lo que se pida en o1 llega en o1 + L, y el pedido siguiente llega en o2 + L, así que hay que cubrir la venta de D + 1 hasta o2 + L − 1, que son E + R + L días hábiles. Con o1 = D + 1, E = 0 y PI = R + L.
- **Ejemplo.** Proveedor que toma pedidos lunes y jueves, calendario de prueba (feriado el viernes 18-09-2026), L = 5. Con D = martes 15-09: o1 = jueves 17-09 y dh(15-09, 17-09) = 2 (el 16 y el 17), así que E = 1; o2 = lunes 21-09 y R = dh(17-09, 21-09) = 1, porque el 18 es feriado y el 19 y el 20 no se atiende; PI = 1 + 1 + 5 = 7. Con D = viernes 11-09: o1 = lunes 14-09, E = 0, o2 = jueves 17-09, R = 3 y PI = 8.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe calcular o1, o2, E y R por proveedor × sucursal con la definición anterior y el calendario de la sucursal.
  2. **CA2 (ubicuo).** El motor debe tomar R de los días de pedido del proveedor, nunca de la frecuencia de carga ni de un ciclo fijo de la empresa.
  3. **CA3 (por estado).** Mientras el proveedor no tenga días de pedido cargados, el motor debe usar E = 0 y R = `revision_defecto_dias_habiles` (5) para el modo periódico, y la explicación debe decir "Uso 5 días hábiles entre pedidos porque no me has dicho qué días te toma pedidos {proveedor}".
  4. **CA4 (ubicuo).** Con pedidos lunes y jueves, el calendario de prueba y D = martes 15-09-2026, el motor debe dar o1 = 17-09-2026, E = 1, o2 = 21-09-2026 y R = 1; con D = viernes 11-09-2026, o1 = 14-09-2026, E = 0, o2 = 17-09-2026 y R = 3 (GD-02).
  5. **CA5 (ubicuo).** Para una sucursal abastecida por la bodega central, el motor debe calcular E_tras y R_tras con los `dias_despacho` de la ruta igual que con los días de pedido (RF-MOT-055).
  6. **CA6 (ubicuo).** El motor debe guardar o1 como `proximo_dia_pedido` y la explicación debe decir "Tu próximo día de pedido a {proveedor} es el {o1}".
  7. **CA7 (ubicuo).** El motor debe suponer que el pedido de o1 se envía antes de la hora de corte; si 04 registra un envío después del corte, la fecha de envío efectiva es el día hábil siguiente y así se mide el plazo (RF-MOT-050).
  8. **CA8 (ubicuo).** Con `cada_dias_habiles` = 10, el calendario de prueba y D = martes 15-09-2026: si la última OC enviada de P a j salió el lunes 07-09-2026, el motor debe dar o1 = 22-09-2026, E = 3, o2 = 06-10-2026 y R = 10; si no hay OC enviadas, ancla = 16-09-2026, o1 = 16-09-2026, E = 0, o2 = 01-10-2026 y R = 10 (GD-64).
- **Fuentes:** [ESP Motor] (días de pedido reales); [EXP §2.4]; [EXP §7.4]; [EXP §12 brecha 8]; [EXP §13.2 error 5]; [B:motor/parametros.py:135-140] (CO = 5 fijo); [PMC §3.5].
- **Relacionados:** entidad `dia_pedido_proveedor` (02); clave `revision_defecto_dias_habiles`; GD-02, GD-64.

---

### 3.3 Posición de inventario

**En simple.** Toda decisión de compra mira lo que tienes, más lo que viene, menos lo que ya prometiste. Si se decide con el stock físico solo, se vuelve a pedir lo que ya viene en camino o se cree tener lo que ya está vendido.

**Fórmula.**
```
F_j   = stock físico de la última foto aceptada de j (suma de sus ubicaciones internas)                 [u]
C_j   = comprometido de la última carga aceptada de j con fecha_datos ≤ D, o 0 (RF-MOT-022)               [u]
saldo = cantidad − cantidad_recibida − cantidad_cancelada de una línea de OC                           [u]
T_j   = Σ saldo de las líneas de OC en estado enviada o recepcion_parcial con destino j
        + Σ cantidad_enviada de los traslados en estado enviado hacia j (solo con red habilitada)
        − Σ cantidades de recepciones inferidas pendientes de confirmar en j (RF-MOT-024)                [u]
IP_j  = máx(0, F_j) − C_j + T_j                                                                        [u]
```
Con códigos equivalentes, F, C y T del código antiguo se suman al sucesor multiplicados por el factor (RF-MOT-031). En la etapa 1 los pedidos de clientes sin stock (backorders) se tratan dentro del comprometido (00 §4.3).

**Ejemplo.** F = −3 (stock negativo), C = 2, una OC en recepción parcial con 24 pedidas y 10 recibidas (saldo 14), otra OC en borrador con 12 (no es tránsito) y un traslado enviado de 5. Con red: IP = 0 − 2 + 14 + 5 = 17. Sin red (plan Gratis, sin traslados): IP = 0 − 2 + 14 = 12.

#### RF-MOT-020 · Posición de inventario única

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una sola definición de posición para todo el motor, con el stock negativo usado como 0. Corrige el prototipo, que sumaba el negativo y no restaba lo comprometido.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe calcular IP_j con la fórmula de §3.3 para cada producto × sucursal.
  2. **CA2 (ubicuo).** El motor debe usar IP en toda decisión de compra, traslado y alerta; nunca el stock físico solo.
  3. **CA3 (por estado).** Mientras F_j < 0, el motor debe usar 0 en la posición, conservar en la demanda las ventas de esos días, marcar la fila con STOCK_NEGATIVO y contar los días hábiles seguidos en negativo (para el semáforo, RF-MOT-125).
  4. **CA4 (ubicuo).** El motor nunca debe compensar el stock negativo de una sucursal con el stock de otra.
  5. **CA5 (ubicuo).** Con los datos del ejemplo de §3.3, el motor debe dar IP = 17 con red habilitada e IP = 12 sin traslados (GD-03).
  6. **CA6 (opcional).** Donde 02 informe la consignación recibida por separado, el motor no debe sumarla a F [EXP §9.14].
- **Fuentes:** [ESP Motor]; [EXP §1 punto 1]; [EXP §2.1]; [EXP §9.3]; [PMC §3.6 casos borde] (stock negativo sumado tal cual); [B:motor/sugerido.py:170].
- **Relacionados:** RF-MOT-021 a RF-MOT-024; GD-03.

#### RF-MOT-021 · Tránsito por saldo de línea y OC atrasadas

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cuenta como tránsito el saldo de cada línea de OC enviada, sin ventanas fijas de 30 o 180 días. Una OC atrasada sigue contando, pero avisa.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe sumar al tránsito el saldo de toda línea de OC en `enviada` o `recepcion_parcial` con destino en la sucursal, incluidas las OC `externa` cargadas, sin límite de antigüedad.
  2. **CA2 (ubicuo).** El motor no debe contar como tránsito las líneas de OC en `borrador`, `por_aprobar` ni `aprobada`, ni el saldo cancelado o cerrado con faltante.
  3. **CA3 (por estado).** Mientras una línea esté atrasada (RF-COM-020) y su OC no esté `cerrada`, `cerrada_con_faltante` ni `anulada`, el motor debe seguir contando su saldo y marcar la fila con OC_ATRASADA.
  4. **CA4 (opcional).** Donde la red esté habilitada, el motor debe contar como tránsito del destino la cantidad enviada de cada traslado `enviado` y no recibido.
  5. **CA5 (ubicuo).** El motor debe publicar el plazo vigente L de cada proveedor × sucursal (RF-MOT-052) para que 04 calcule la fecha esperada y el atraso de RF-COM-020.
- **Fuentes:** [ESP Motor]; [EXP §7.1]; [EXP §7.2]; [EXP §13.2 error 12]; [B:motor/parametros.py:193-194] (ventanas de 30 y 180 días); RF-COM-020.
- **Relacionados:** C5; máquina de estados de la OC (00 §6.1).

#### RF-MOT-022 · Comprometido y tipo de stock informado

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** lo vendido por entregar se resta de la posición, sin restar dos veces cuando la pyme ya entrega el stock disponible.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe usar como C_j la cantidad de la última carga `comprometido` aceptada de la sucursal con `fecha_datos` ≤ D.
  2. **CA2 (por estado).** Mientras la empresa no haya aceptado nunca una carga de comprometido y su stock se informe como físico, el motor debe usar C = 0 y marcar la fila con COMPROMETIDO_SIN_DATO.
  3. **CA3 (opcional).** Donde la foto de stock de la sucursal tenga `foto_stock.tipo_stock` = `disponible` (ya descuenta lo reservado; 02 RF-DAT-071.CA4, el tipo que fija cada mapeo de stock), el motor debe usar C = 0 sin bandera aunque exista una carga de comprometido; con los datos de GD-03 y esa foto, IP = 19 con red (GD-03, variante b).
  4. **CA4 (no deseado).** Si la última carga de comprometido de la sucursal es anterior a su foto de stock en más de `aviso_datos_antiguos_dias_habiles` (1) días hábiles, entonces el motor debe usarla igual y marcar la fila con DATOS_ANTIGUOS.
  5. **CA5 (ubicuo).** El motor no debe sumar otra vez como demanda futura una venta que ya entró en la historia de demanda.
- **Fuentes:** [EXP §2.1]; [EXP §9.4]; [A:canal_digital/reposicion.py:242-246] (comprometido sin dato con bandera).
- **Relacionados:** entidad `comprometido` (02); campo `foto_stock.tipo_stock` (02); GD-03.

#### RF-MOT-023 · Marca "ya en borrador"

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** un producto que ya está en una OC no enviada queda marcado para que no se pida dos veces, sin contarlo como tránsito.
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras un producto × sucursal esté en una línea de OC en `borrador`, `por_aprobar` o `aprobada`, el motor debe poner `es_ya_en_borrador` = verdadero, la suma de esas cantidades en `cantidad_en_borrador`, la bandera YA_EN_BORRADOR y el número de la OC en la explicación.
  2. **CA2 (ubicuo).** El motor no debe restar la cantidad en borrador de la posición ni del sugerido; 04 usa la marca para no armar una segunda OC con el mismo producto.
- **Fuentes:** [EXP §1 punto 1]; [EXP §7.1]; 00 §4.3.
- **Relacionados:** GD-03.

#### RF-MOT-024 · Detección de recepciones inferidas

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cuando el stock sube sin una recepción registrada y hay una OC abierta, el motor propone registrar la recepción. Mientras la propuesta espera, no cuenta dos veces esa mercadería. Así el plan Gratis, que no tiene conectores, mantiene el tránsito al día y puede medir plazos.
- **Fórmula.**
  ```
  Para cada producto i, sucursal j y día hábil d con fotos aceptadas de d y del día hábil anterior d−1, ambas ≥ 0:
  VS(d) = Σ cantidades de todas las líneas de efecto venta del día d, incluidas las ventas especiales y las líneas negativas,
          − Σ unidades de las líneas de efecto devolucion con fecha d                                    [u]
          (salida física del día: no es V(d), que deja fuera las ventas especiales y las devoluciones)
  R̂(d) = máx(0, F(d) − F(d−1) + VS(d) − TE(d) + TS(d) − RR(d))                                   [u]
    TE, TS: traslados recibidos y enviados ese día; RR: recepciones ya registradas ese día
  Calce con las líneas abiertas de i en j (enviada o recepcion_parcial), de la más antigua por fecha_envio a la más nueva:
    si R̂ ≥ (1 − oc_tolerancia_cierre_fraccion) × saldo de la línea: se propone recibir su saldo completo y lo que sobre de R̂ pasa a la línea siguiente
    si 1 ≤ R̂ < (1 − oc_tolerancia_cierre_fraccion) × saldo: se propone una recepción parcial de R̂
  Sin línea abierta: no hay propuesta; la fila lleva la bandera STOCK_SUBIO_SIN_OC
  ```
- **Ejemplo.** F(d−1) = 4, VS(d) = 3, F(d) = 25 y una línea abierta con saldo 24: R̂ = 24, se propone recibir las 24. Con F(d) = 11, R̂ = 10 y se propone una recepción parcial de 10. Con F(d) = 0, venta base 3 y una venta especial de 15 (VS = 18): R̂ = 14 y se propone una recepción parcial de 14; contando solo la venta base, R̂ habría sido 0. Con una devolución física de 10 u, venta 0 y F(d) = 14: VS = −10 y R̂ = 0, así que la devolución no se toma por una recepción.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando una corrida encuentra R̂(d) ≥ 1 en un producto con una línea abierta, el motor debe crear una propuesta de tipo `recepcion.confirmar_inferida` (RF-MOT-150) por OC y por día d, con las líneas y cantidades del calce y `clave_dedup` = `recepcion_inferida:<orden_compra_id>:<d>`.
  2. **CA2 (por estado).** Mientras una propuesta `recepcion.confirmar_inferida` esté `pendiente`, el motor debe restar su cantidad del tránsito de la línea (sin bajar de 0) y marcar la fila con RECEPCION_INFERIDA_PENDIENTE.
  3. **CA3 (por evento).** Cuando la propuesta se aplica, la recepción queda con origen `inferida_confirmada` y el motor debe usarla para medir el plazo; cuando se rechaza o vence, el motor debe devolver la cantidad al tránsito y no volver a proponer el mismo día d para esa OC.
  4. **CA4 (ubicuo).** Con F(d−1) = 4, VS(d) = 3, F(d) = 25 y una línea con saldo 24, el motor debe proponer recibir 24 y dejar el tránsito de esa línea en 0 mientras la propuesta esté pendiente; con las variantes de ventas especiales y devoluciones del ejemplo, debe dar 14 y 0 (GD-44).
  5. **CA5 (no deseado).** Si alguna de las dos fotos falta o es negativa, entonces el motor no debe inferir recepciones para ese día.
  6. **CA6 (ubicuo).** Quién confirma la propuesta y su efecto en la OC los define 04 (00 §1.2: detección en 03, confirmación en 04).
- **Fuentes:** [ESP Motor] ("recepciones marcadas o inferidas"); [EXP §7.3]; [EXP §9.3 punto 4]; 00 §1.2.
- **Relacionados:** entidades `recepcion`, `propuesta`; clave `oc_tolerancia_cierre_fraccion`; GD-44.

---

### 3.4 Depuración de la demanda

**En simple.** La venta no es la demanda. Antes de promediar hay que sacar lo que no es venta a clientes (traslados, consignación, correcciones de precio), sumar lo que no se vendió porque no había stock, separar las ventas excepcionales que la pyme confirmó y recortar los meses atípicos. Recién ahí se calcula cuánto se vende por día hábil.

**Orden fijo** (decisión del fundador y [EXP §3.1]): documentos y códigos equivalentes → días censurados con el factor c → ventas especiales → winsorización corregida → piso 0 → demanda diaria con los días hábiles reales de cada mes.

**Fórmulas** (por producto i y sucursal j):
```
1. Venta base del día      V(d) = Σ cantidades > 0 de líneas de documentos con efecto venta en d, sin líneas con es_venta_especial
   Devoluciones del mes    Dev_m = Σ unidades de efecto devolucion imputadas al mes m (al de la venta original si hay referencia)
2. Estado del día d        DESCONOCIDO si falta la foto de d o de d−1, o F(d) < 0, o F(d−1) < 0
                           CENSURADO   si S_ini(d) = máx(0, F(d−1)) + Rec(d) ≤ 0, o S_fin(d) = máx(0, F(d)) ≤ 0
                           CON_STOCK   en otro caso
   Reconstrucción          W = últimos censura_ventana_dias_habiles (120) días hábiles hasta D
                           tasa = Σ_{d ∈ W, CON_STOCK} V(d) / N_NC                     [u/día hábil]
                           V*(d) = V(d) + c × máx(0, tasa − V(d))  si d ∈ W es CENSURADO y de un mes cerrado;  V*(d) = V(d) si no
3. Ventas especiales       las líneas confirmadas no están en V(d) (paso 1); se detectan candidatas nuevas (RF-MOT-035)
   Demanda neta del mes    x_m = Σ_{d ∈ m} V*(d) − Dev_m                                   [u/mes]
4. Winsorización           P = meses de la ventana de σ con x_m > 0 y no censurados;  n⁺ = |P|
                           M⁺ = mediana(x_m, m ∈ P);  MAD⁺ = mediana(|x_m − M⁺|, m ∈ P)
                           escala = máx(winsor_escala_mad × MAD⁺; 0,5 × M⁺; 1 u)
                           Tope⁺ = M⁺ + winsor_k × escala
                           x_w,m = mín(x_m, Tope⁺) si m ∈ P;  x_w,m = x_m si no      (sin recorte si n⁺ < winsor_min_meses_con_venta)
5. Piso 0                  D_m = máx(0, x_w,m)
6. Demanda diaria          DD_m = D_m / H_m^disp;   DD = promedio de DD_m en la ventana de media
                           σ_m = H̄ × desviación muestral de DD_m en la ventana de σ, sin meses censurados
```
Con c = 1 (el cliente se va) la reconstrucción suma toda la venta que no se vio; con c = 0 (el cliente espera y compra después) no suma nada, porque esa venta ya aparece en un día con stock. Cuando W no tiene días DESCONOCIDO y en los días censurados V(d) ≤ tasa, el promedio de V* en W es exactamente DD_comp = DD_obs + c × (DD_aj − DD_obs) de [EXP §3.2], sin contar dos veces.

**Meses con historia por mes** (`venta.granularidad` = `mes`, RF-DAT-082). En un mes así no hay ventas por día ni por documento:
- x_m = Σ de las filas del mes (las de efecto `venta` menos las de efecto `devolucion`); V(d) no existe y los días del mes quedan DESCONOCIDO, así que el mes nunca es censurado (RF-MOT-034.CA4) ni entra a la tasa de la censura.
- RF-MOT-035 no evalúa esas filas: no se detectan ventas especiales en ellas (no hay líneas ni clientes).
- En el Paso 5, n_lineas cuenta 1 por cada mes con venta de granularidad `mes`; en el Paso 6, esas filas no cuentan para el P80 de cantidades por línea ni para el mínimo de 4 líneas con `numero_documento`.
- El resto (winsorización, piso 0, DD_m, clases) trata el mes igual que uno con detalle (GD-67).

#### RF-MOT-030 · Mapeo de documentos y devoluciones

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** la demanda se arma solo con ventas a clientes finales menos devoluciones físicas, según el efecto que la pyme asignó a cada tipo de documento. Reemplaza la regla del prototipo "las notas de crédito restan y todo lo demás suma en valor absoluto".
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe sumar a la demanda las líneas de tipos de documento con efecto `venta`, restar las de efecto `devolucion`, y no tocar las unidades de los efectos `nota_credito_monto`, `traslado`, `consignacion`, `interno` ni `excluir` (`mapeo_documento`, de 02).
  2. **CA2 (ubicuo).** El motor debe imputar una devolución al mes de la venta original cuando su `documento_referencia` existe en los datos, y a su propio mes cuando no existe.
  3. **CA3 (ubicuo).** Una línea con cantidad negativa dentro de un documento de efecto `venta` debe contar como devolución de ese mes, nunca como venta en valor absoluto.
  4. **CA4 (no deseado).** Si llega una línea de un tipo de documento sin mapeo, entonces el motor debe tratarla como `venta`, marcar la fila con DOCUMENTO_SIN_MAPEO y mostrar la bandera en el estado del cálculo de la empresa.
  5. **CA5 (ubicuo).** La venta diaria V(d) de la censura debe usar solo las líneas positivas de efecto `venta` (sin restar devoluciones), y la serie mensual debe usar solo meses cerrados.
  6. **CA6 (ubicuo).** El motor debe aprender la demanda en unidades base, nunca en pesos.
- **Fuentes:** [EXP §3.1]; [EXP §9.7]; [EXP §9.8]; [EXP §9.17]; [EXP §13.2 error 11]; [PMC §2.2 punto 4]; [B:motor/clasificacion_abc.py:97-98].
- **Relacionados:** entidades `venta`, `mapeo_documento` (02); RF-MOT-156 (CI-10).

#### RF-MOT-031 · Códigos equivalentes

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cuando un código reemplaza a otro, la historia, el stock y el tránsito del antiguo pasan al sucesor con su factor de conversión. El antiguo deja de comprarse.
- **Fórmula.** Para una relación antiguo a → nuevo b con factor r (unidades de b por cada unidad de a): `x_b,t ← x_b,t + r × x_a,t` en toda la historia; `F_b ← F_b + r × F_a`, igual con C y T. En cadenas a → b → c todo se acumula en el último.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe aplicar cada `producto_equivalencia` con la fórmula anterior antes de cualquier otra etapa de demanda o de posición.
  2. **CA2 (ubicuo).** Con un antiguo de 10 u/mes y stock 6, un nuevo de 4 u/mes y stock 2, y r = 2, el motor debe dar al nuevo una serie de 24 u/mes y una posición de 14 (GD-16).
  3. **CA3 (ubicuo).** El motor debe dejar la fila del código antiguo en el Paso 1 (estado `reemplazado`, motivo NO_COMPRAR_CICLO_VIDA).
  4. **CA4 (no deseado).** Si las relaciones forman un ciclo (a → b → a), entonces el motor debe ignorar las relaciones del ciclo y marcar los productos con REEMPLAZO_CICLO hasta que 02 lo corrija.
  5. **CA5 (ubicuo).** Con r = 1, el motor debe sumar igual que el grupo de reemplazos del prototipo (§3.19, P08).
- **Fuentes:** [ESP Motor] (códigos equivalentes reutilizados); [EXP §3.8]; [EXP §9.6]; [PMC §1.2]; [B:motor/sugerido.py:33-43].
- **Relacionados:** entidad `producto_equivalencia` (02); RF-MOT-082; RF-MOT-151.

#### RF-MOT-032 · Estado de cada día: con stock, censurado o desconocido

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** con la foto diaria, el motor distingue un cero verdadero (había stock y no se vendió) de un cero censurado (no había stock). Los días sin foto o con stock negativo quedan como desconocidos y no se usan para detectar quiebres.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe asignar a cada día hábil de la sucursal uno de los estados CON_STOCK, CENSURADO o DESCONOCIDO con las reglas del paso 2 de §3.4, donde Rec(d) son las recepciones registradas y los traslados recibidos en d.
  2. **CA2 (ubicuo).** Un día en que el stock se agotó con venta (S_fin ≤ 0 y V(d) > 0) debe quedar CENSURADO, y su venta debe seguir en la demanda.
  3. **CA3 (ubicuo).** Un día con stock > 0 todo el día y venta 0 debe quedar CON_STOCK (cero verdadero).
  4. **CA4 (ubicuo).** Los días anteriores a la primera foto de stock de la sucursal deben quedar DESCONOCIDO; por eso la reconstrucción parte desde la puesta en marcha.
- **Fuentes:** [EXP §3.2]; [EXP §9.3 punto 5].
- **Relacionados:** RF-MOT-033, RF-MOT-034, RF-MOT-044.

#### RF-MOT-033 · Reconstrucción de los días censurados

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el motor suma la venta que probablemente se perdió en los días sin stock, con el factor c que refleja lo que hace el cliente. Evita la espiral en que un quiebre baja el pronóstico, se compra menos y vuelve el quiebre.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe calcular `tasa` y V*(d) con las fórmulas del paso 2 de §3.4, con c = `censura_factor_c` (0,5).
  2. **CA2 (ubicuo).** La tasa no debe incluir líneas confirmadas como venta especial, para que una venta de obra no infle la reconstrucción.
  3. **CA3 (ubicuo).** Con W de 120 días hábiles, 100 CON_STOCK con 300 u en total y 20 CENSURADO con venta 0, y c = 0,5, el motor debe dar tasa = 3,0, V* = 1,5 en cada día censurado y un promedio de 2,75 u/día hábil en W; con c = 0 el promedio debe ser 2,5 y con c = 1, 3,0 (GD-04).
  4. **CA4 (por estado).** Mientras N_NC < `dias_minimos_con_stock` (20) o N_CEN / (N_NC + N_CEN) > `censura_max_fraccion_ventana` (0,5), el motor debe repetir el cálculo con W de `censura_ventana_max_dias_habiles` (240) días hábiles.
  5. **CA5 (no deseado).** Si con la ventana ampliada sigue sin cumplirse CA4, entonces el motor no debe reconstruir y debe marcar la fila con CENSURA_ALTA (GD-05).
  6. **CA6 (ubicuo).** El motor debe guardar para la explicación los días censurados de W, las unidades sumadas y la tasa.
- **Fuentes:** [ESP Motor] (demanda corregida por días censurados); [EXP §3.2]; [EXP §12 brecha 5]; [EXP §13.3 punto 13].
- **Relacionados:** claves `censura_factor_c`, `censura_ventana_dias_habiles`, `censura_max_fraccion_ventana`, `dias_minimos_con_stock`; GD-04, GD-05.

#### RF-MOT-034 · Meses censurados

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** un mes casi entero sin stock no es confiable: no cuenta como "mes sin venta" en la clase de frecuencia ni entra a la desviación. Así un producto que quebró no parece lento.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe marcar un mes cerrado como censurado cuando sus días CENSURADO son ≥ `mes_censurado_fraccion_quiebre` (0,70) × H_m.
  2. **CA2 (ubicuo).** El motor debe excluir los meses censurados del conteo de meses de la clase de frecuencia (RF-MOT-040), del patrón (RF-MOT-042), de la base de la winsorización (RF-MOT-036) y de σ_m (RF-MOT-037).
  3. **CA3 (ubicuo).** Un mes censurado debe seguir en la media DD con su demanda reconstruida.
  4. **CA4 (ubicuo).** Los meses sin fotos de stock nunca son censurados.
- **Fuentes:** [ESP Motor] ("meses casi sin stock no cuentan"); [EXP §3.2 reglas de confianza]; [EXP §5.7].
- **Relacionados:** GD-06.

#### RF-MOT-035 · Ventas especiales: separación y detección

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una venta excepcional que la pyme confirmó (obra, licitación, cliente de una sola vez) sale de la demanda base y queda visible en los reportes. El motor detecta candidatas y propone marcarlas; nunca las saca sin confirmación.
- **Regla de detección** (para cada línea de venta que el motor no evaluó antes):
  ```
  D̄_i = DD × H̄ de la corrida vigente (en la primera corrida: mediana de los x_m con venta)
  candidata si  q_línea > venta_especial_multiplo_pronostico (3) × D̄_i
             o (un cliente_ref explica más de venta_especial_cliente_fraccion (0,5) de las unidades del mes
                y sus unidades del mes superan D̄_i)
  no se propone si el mismo cliente ya tuvo 3 o más candidatas en los últimos 12 meses (es demanda recurrente)
  ```
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe excluir de la demanda base, de la clasificación y de la clase de valor toda línea con `es_venta_especial` = verdadero, y debe guardar sus unidades por mes para los reportes.
  2. **CA2 (por evento).** Cuando una línea cumple la regla de detección, el motor debe crear una propuesta `venta.marcar_especial` (RF-MOT-150) y marcar la fila con VENTA_ESPECIAL_CANDIDATA.
  3. **CA3 (ubicuo).** Con D̄ = 10 u/mes y una línea de 40 u, el motor debe proponerla; si se confirma, el mes con 48 u debe pasar a 8 u; si se rechaza, debe seguir en 48 u y no volver a proponerse (GD-15).
  4. **CA4 (ubicuo).** El motor debe evaluar cada línea de venta una sola vez, en la primera corrida que la ve; la carga inicial se evalúa completa en su primera corrida.
  5. **CA5 (no deseado).** Si la venta no trae `cliente_ref`, entonces el motor debe aplicar solo la regla por cantidad.
  6. **CA6 (por estado).** Mientras una fila de venta tenga `granularidad` = `mes` (RF-DAT-082), el motor no debe evaluarla con la regla de detección; con 12 meses por mes y un mes de 40 u frente a D̄ = 10, no debe crear propuesta (GD-67).
- **Fuentes:** [ESP Motor] (ventas especiales confirmadas); [EXP §3.9]; [EXP §9.7]; [EXP §12 brecha 22]; RF-DAT-082.CA5 (en los meses por mes no hay detección de ventas especiales).
- **Relacionados:** claves `venta_especial_multiplo_pronostico`, `venta_especial_cliente_fraccion`; campos `venta.es_venta_especial` y `venta.granularidad` (02); GD-15, GD-67.

#### RF-MOT-036 · Winsorización corregida y piso 0

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** se recortan solo los meses atípicos, calculando la mediana y el MAD con los meses que tuvieron venta y con un piso de escala. Corrige los dos defectos del prototipo: con MAD = 0 no recortaba nada, y con justo la mitad de los meses en cero recortaba ventas legítimas.
- **Ejemplo.** Serie de 12 meses [0, 0, 0, 0, 0, 0, 1, 1, 2, 2, 3, 10]. Prototipo (todos los meses): mediana 0,5, MAD 0,5, tope 2,72 y media 0,95. Abasto (solo los 6 meses con venta): M⁺ = 2, MAD⁺ = 1, escala = máx(1,4826; 1; 1) = 1,4826, tope 6,45; el 10 baja a 6,45 y la media queda en 1,29.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe winsorizar con las fórmulas del paso 4 de §3.4, después de la reconstrucción de la censura y de sacar las ventas especiales, sobre los meses cerrados de la ventana de σ (`ventana_sigma_meses`, 12).
  2. **CA2 (ubicuo).** Con la serie del ejemplo el motor debe dar Tope⁺ = 6,4478 y una media de 1,2873 (GD-11); con [1, 1, 1, 1, 1, 12], Tope⁺ = 4,0 y media 1,5 (GD-12).
  3. **CA3 (por estado).** Mientras n⁺ < `winsor_min_meses_con_venta` (4), el motor no debe recortar y debe marcar la fila con WINSOR_SIN_BASE.
  4. **CA4 (ubicuo).** El motor debe aplicar el piso 0 a cada mes después de winsorizar: D_m = máx(0, x_w,m).
  5. **CA5 (opcional).** Donde el producto sea estacional confirmado (RF-MOT-045), el motor no debe winsorizar su serie.
  6. **CA6 (ubicuo).** El motor debe publicar la serie mensual sin winsorizar junto a la recortada, para que la explicación muestre ambas.
- **Fuentes:** [ESP Motor] (winsorización corregida); [EXP §3.3]; [EXP §12 brecha 10]; [EXP §13.2 error 6]; [PMC §3.2]; [B:motor/demanda.py:36-52].
- **Relacionados:** claves `winsor_k`, `winsor_escala_mad`, `winsor_min_meses_con_venta`; GD-11 a GD-13.

#### RF-MOT-037 · Demanda diaria y desviación mensual

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** la demanda diaria divide cada mes por sus días hábiles reales y se promedia en una ventana que depende de la clase de frecuencia; la desviación usa siempre 12 meses. Así un mes con feriados no parece una caída y la desviación de los productos A no salta de un mes a otro.
- **Ejemplo.** Tres meses con 42, 40 y 44 u y H = 21, 20 y 22: DD_m = 2, 2 y 2, DD = 2,000 y σ_m = 0 (con H̄ = 21). El prototipo, que divide todo por 22, da DD = 1,909 y σ = 2,0 u/mes: confunde calendario con variabilidad.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe calcular DD_m = D_m / H_m^disp para cada mes cerrado con disponibilidad, y DD como el promedio de los DD_m de la ventana de media.
  2. **CA2 (ubicuo).** La ventana de media debe ser de `ventana_media_ab_meses` (6) meses para las clases de frecuencia A y B, y de `ventana_cd_meses` (12) para C y D; la de σ, de `ventana_sigma_meses` (12) meses para todas.
  3. **CA3 (ubicuo).** Las ventanas deben empezar, como muy atrás, en el mes de la primera disponibilidad del producto en la sucursal (RF-MOT-044); el motor no debe rellenar con ceros los meses anteriores.
  4. **CA4 (ubicuo).** El motor debe calcular σ_m = H̄ × desviación muestral de los DD_m de la ventana de σ, sin meses censurados; con los datos del ejemplo debe dar DD = 2,000 y σ_m = 0 (GD-14).
  5. **CA5 (por estado).** Mientras el producto tenga al menos `semaforo_rojo_historia_meses` (3) y menos de `semaforo_verde_historia_meses` (12) meses de historia, el motor debe calcular con los meses disponibles y marcar la fila con HISTORIA_CORTA, sin subir el CSL para compensar.
  6. **CA6 (ubicuo).** El motor debe guardar `dd`, `sigma_mensual`, D̄ = DD × H̄ y los meses usados en cada ventana.
- **Fuentes:** [EXP §3.3 punto 5]; [EXP §3.4]; [EXP §9.16]; [PMC §3.2]; [B:motor/demanda.py:79-84, 134-136]; [A:canal_digital/reposicion.py:221-223] (ventana desde la primera venta).
- **Relacionados:** claves `ventana_media_ab_meses`, `ventana_sigma_meses`, `ventana_cd_meses`; GD-14.

---

### 3.5 Segmentación y estados del producto

**En simple.** Cada producto se mira desde tres ángulos que el motor calcula solo: qué tan seguido se vende en cada sucursal (frecuencia), cuánta plata mueve en toda la empresa (valor) y cómo es su venta cuando se vende (patrón). El dueño agrega una marca: "crítico, debe estar siempre". Con eso el árbol elige una política. La pyme ve la política y su porqué, no la combinación de letras.

| Eje | Pregunta | Nivel | Valores |
|---|---|---|---|
| Frecuencia | ¿Conviene tener stock aquí? | Producto × sucursal | F-A, F-B, F-C, F-D |
| Valor | ¿Cuánta plata y atención merece? | Producto, en la red | V-A, V-B, V-C |
| Patrón | ¿Qué método y qué distribución? | Producto × sucursal | `regular`, `erratico`, `esporadico`, `grumoso`, `insuficiente` |
| Crítico | ¿Puede faltar? | Producto (marca del dueño) | sí / no |

No hay eje XYZ: ADI/CV² ya cubre lo que aporta y no pierde sentido con meses en cero [EXP §5.3].

#### RF-MOT-040 · Clase de frecuencia por sucursal

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** la clase de frecuencia es la regla del prototipo (meses con venta en 3, 6 y 12 meses), por sucursal, con dos correcciones: los meses censurados no cuentan y los meses anteriores a la existencia del producto tampoco.
- **Fórmula.**
  ```
  Para k ∈ {3, 6, 12}:
    confiables_k = meses cerrados de los últimos k con disponibilidad del producto en la sucursal y no censurados
    con_venta_k  = meses de confiables_k con al menos una línea de venta base > 0
    m_k = redondeo_comercial(k × con_venta_k / |confiables_k|);   m_k = nulo si |confiables_k| = 0
  Regla por intervalos con frecuencia_umbrales = (a, b, c, c_m3, c_m12) (por defecto 5, 4, 3, 2, 6):
    F-A si m6 ≥ a;  F-B si b ≤ m6 < a;  F-C si c ≤ m6 < b y (m3 ≥ c_m3 o m12 > c_m12);  F-D en el resto
    (un m3 o m12 nulo no cumple su condición)
    Con los valores por defecto es exactamente la regla del prototipo: F-A si m6 ≥ 5; F-B si m6 = 4;
    F-C si m6 = 3 y (m3 ≥ 2 o m12 > 6); F-D en otro caso
  Sin meses confiables (m6 nulo):
    si hay clase aplicada, se conserva;  si no (primera clasificación), la clase aplicada es F-D con la bandera
    CLASE_EN_OBSERVACION hasta la primera clasificación con meses confiables
  ```
- **Ejemplo.** Un producto vendió en los meses t−11 a t−2 y quebró casi todo t−1 y t (meses censurados, venta 0). m3 = redondeo(3 × 1/1) = 3; m6 = redondeo(6 × 4/4) = 6; m12 = redondeo(12 × 10/10) = 12 → F-A. El prototipo contaba m6 = 4 → F-B: el quiebre lo degradaba.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe calcular m3, m6, m12 y la clase de frecuencia de cada producto × sucursal con la fórmula anterior, en cada clasificación mensual (RF-MOT-046).
  2. **CA2 (ubicuo).** Con 12 meses confiables y sin meses censurados, el motor debe dar exactamente la clase de `clasificar_abc` del prototipo para todo trío 0 ≤ m3 ≤ 3, m3 ≤ m6 ≤ 6, m6 ≤ m12 ≤ 12 (GD-07).
  3. **CA3 (ubicuo).** Con los datos del ejemplo el motor debe dar m3 = 3, m6 = 6, m12 = 12 y clase F-A (GD-06).
  4. **CA4 (ubicuo).** El motor debe calcular además la clase de frecuencia de red de cada producto con la misma regla sobre la serie de red (RF-MOT-112), para la fila de la bodega central y para la regla de abastecimiento.
  5. **CA5 (ubicuo).** En pantalla y en la explicación la clase debe mostrarse como "F-A" a "F-D" y llamarse "clase de frecuencia", nunca "ABC".
  6. **CA6 (ubicuo).** Con umbrales (6, 4, 2, 2, 6), el motor debe dar F-B para (m3, m6, m12) = (2, 5, 10) y F-C para (2, 3, 6) (GD-07, variante).
  7. **CA7 (por estado).** Mientras un producto no tenga clase aplicada ni meses confiables (por ejemplo, 12 meses censurados), el motor debe aplicar F-D con CLASE_EN_OBSERVACION, usar la fila "F-C y F-D" de la tabla de CSL y u = 0,5 en el redondeo, y no aplicarle los Pasos 5 ni 6, porque m12 nulo no muestra venta escasa (GD-68).
- **Fuentes:** [ESP Motor] (regla del prototipo, por sucursal); [EXP §3.2]; [EXP §5.1]; [EXP §5.7]; [PMC §3.1]; [B:motor/parametros.py:84-94]; [B:motor/clasificacion_abc.py:78-86].
- **Relacionados:** clave `frecuencia_umbrales`; entidad `clasificacion`; pedido E-01 a 00 (§8); GD-06, GD-07, GD-68.

#### RF-MOT-041 · Clase de valor a nivel de red

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** ABC clásico por dinero anual con cortes 80/95, calculado con la venta de toda la empresa, para decidir cuánta atención y servicio merece cada producto. El criterio puede cambiarse por margen, líneas o piezas.
- **Fórmula.**
  ```
  Base: productos con estado_ciclo_vida = activo y es_kit_virtual = falso (un kit virtual no se compra: RF-MOT-082);
        los productos fuera de la base quedan sin clase de valor (nulo)
  w_i según valor_criterio:  costo (por defecto) w_i = v_i × Σ_{12 meses} D_i,m(red)
                             margen              w_i = máx(0, precio_venta_clp − v_i) × Σ D_i,m(red)
                             lineas              w_i = número de líneas de venta base en 12 meses
                             piezas              w_i = Σ D_i,m(red)
  D_i,m(red) = Σ_j D_i,j,m (todas las sucursales);  v_i = costo vigente (§3.0, 02 RF-DAT-016.CA1)
  Orden: w descendente, empate por código ascendente
  Clase por el acumulado ANTES del producto:  V-A si antes < valor_corte_a × total;  V-B si antes < valor_corte_b × total;  V-C el resto
  Con total = 0, todos V-C
  ```
- **Ejemplo.** w = 500, 300, 100, 60 y 40 (miles de CLP; total 1.000). Acumulados antes: 0; 0,50; 0,80; 0,90; 0,96 → V-A, V-A, V-B, V-B, V-C. El segundo producto llega justo a 0,80 y es V-A; el tercero parte en 0,80 y es V-B.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe calcular la clase de valor de cada producto con la fórmula anterior y aritmética exacta (N4), una vez por clasificación mensual.
  2. **CA2 (ubicuo).** Con los pesos del ejemplo el motor debe dar V-A, V-A, V-B, V-B, V-C, igual que el Pareto del motor secundario con los mismos pesos (GD-08).
  3. **CA3 (no deseado).** Si un producto no tiene costo vigente (RF-DAT-016.CA1, "sin costo"), entonces el motor debe usar w = 0 (queda V-C) y marcarlo con COSTO_SIN_DATO.
  4. **CA4 (ubicuo).** El motor debe usar la demanda depurada (sin ventas especiales y con censura reconstruida) y el costo vigente de RF-DAT-016.CA1, nunca la venta en pesos histórica ni el campo del maestro cuando la foto de stock trae otro costo: con P3 de 100 u en 12 meses, costo del maestro $1.000 y costo en la foto más reciente $2.000, w_P3 = 200 (miles de CLP) (GD-08, variante).
  5. **CA5 (ubicuo).** El motor debe guardar también una clase de valor por sucursal (`clase_valor_sucursal`) solo para mostrar; todo cálculo usa la de red.
- **Fuentes:** [ESP Motor] (ABC por dinero 80/95 a nivel de red; alternativas por margen o frecuencia de pedido; piezas como opción); [EXP §5.2]; [EXP §9.17]; [A:canal_digital/clasificacion.py:164-194].
- **Relacionados:** claves `valor_criterio`, `valor_corte_a`, `valor_corte_b`; GD-08.

#### RF-MOT-042 · Patrón de demanda (ADI y CV²)

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** dos números describen cómo se vende un producto: cada cuántos meses se vende (ADI) y cuánto varía el tamaño de la venta cuando hay venta (CV²). El patrón decide si se puede usar la fórmula normal o hace falta otra política.
- **Fórmula.**
  ```
  T  = meses cerrados confiables de los últimos 12 (con disponibilidad y no censurados)
  z  = D_m de los meses de T con D_m > 0 (después de censura y ventas especiales, antes de winsorizar);  n⁺ = |z|
  si n⁺ < venta_escasa_meses_min (4): insuficiente
  ADI = |T| / n⁺          CV² = (desviación muestral(z) / promedio(z))²
  regular: ADI < adi_corte y CV² < cv2_corte;  erratico: ADI < adi_corte y CV² ≥ cv2_corte
  esporadico: ADI ≥ adi_corte y CV² < cv2_corte;  grumoso: ADI ≥ adi_corte y CV² ≥ cv2_corte
  Concentración por cliente: cliente_max_fraccion = máx_c (unidades del cliente c en 12 meses) / unidades de 12 meses
  ```
- **Ejemplo.** 12 meses confiables con venta en 5, de tamaños 2, 10, 1, 8 y 4: ADI = 2,40; promedio 5, desviación 3,873, CV² = 0,600 → grumoso.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe calcular ADI, CV², el patrón y `cliente_max_fraccion` de cada producto × sucursal con la fórmula anterior, con `adi_corte` (1,32) y `cv2_corte` (0,49).
  2. **CA2 (ubicuo).** El motor debe dar: tamaños 2, 10, 1, 8, 4 en 12 meses → grumoso; 3 y 4 alternados en 12 meses → ADI 1,00, CV² 0,022, regular; 1 y 10 alternados en 12 meses → CV² 0,730, erratico; 5 u en 6 de 12 meses → ADI 2,00, CV² 0, esporadico; venta en 3 meses → insuficiente (GD-09).
  3. **CA3 (no deseado).** Si las ventas no traen `cliente_ref`, entonces el motor debe dejar `cliente_max_fraccion` vacío y no usarlo en el Paso 6.
  4. **CA4 (ubicuo).** En pantalla el patrón debe mostrarse en palabras: "se vende parejo", "se vende seguido pero en cantidades muy distintas", "se vende de vez en cuando, en cantidades parecidas", "se vende pocas veces y en cantidades muy distintas", "todavía no hay ventas suficientes para saberlo".
- **Fuentes:** [ESP Motor] (patrón ADI/CV²: regular, errático, esporádico, grumoso); [EXP §3.6]; [EXP §3.7]; [EXP §12 brecha 19].
- **Relacionados:** claves `adi_corte`, `cv2_corte`, `venta_escasa_meses_min`, `grumoso_cliente_max_fraccion`; GD-09.

#### RF-MOT-043 · Producto crítico

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** la marca "crítico, debe estar siempre" la pone el dueño en el producto (`producto.es_critico`, de 02). Fuerza servicio alto y un piso, aunque la frecuencia diga que no conviene tener stock.
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras un producto tenga `es_critico` = verdadero, el motor debe: usar CSL de la celda Crítico (RF-MOT-060), redondear siempre hacia arriba (RF-MOT-101), mantener al menos máx(piso; 1) unidades (RF-MOT-092), no aplicarle el Paso 5 ni dejarlo en contra pedido o no comprar por su frecuencia (Pasos 4 a 6), y no abastecerlo vía central sin stock local (RF-MOT-111).
  2. **CA2 (ubicuo).** La marca crítico no debe saltarse el Paso 1: un producto crítico descontinuado no se compra.
  3. **CA3 (ubicuo).** El cambio de la marca debe aplicarse en la corrida siguiente, sin histéresis.
- **Fuentes:** [ESP Motor] (marca crítico que pone el dueño); [EXP §5.6]; [EXP §2.10 Pasos 1, 5, 10 y 11].
- **Relacionados:** GD-32, GD-33, GD-42.

#### RF-MOT-044 · Estados: historia, producto nuevo y sin movimiento

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el motor reconoce los productos nuevos (sin historia propia todavía) y los que tienen stock que no se vende, con las reglas del motor secundario corregidas: la edad cuenta desde que hubo stock, no desde la primera venta.
- **Fórmula.**
  ```
  primera_disp(i, j) = la menor fecha entre: primera venta base, primera recepción, primer día con foto de stock > 0
  inicio_historia     = primer mes de ventas cargado por la empresa
  es_nuevo            = (primera_disp es posterior al fin del primer mes de inicio_historia, o tiene una primera recepción registrada en Abasto)
                        y D < primera_disp + producto_nuevo_meses (3) meses
  historia_meses      = meses cerrados entre máx(inicio_historia; primera_disp) y D
  DUV                 = días corridos entre la última venta base y D (sin venta en la historia cargada: desde inicio_historia)
  es_sin_movimiento   = F > 0 y DUV ≥ sin_movimiento_dias_corridos (180) y ningún día CENSURADO en esos DUV días
                        y no es estacional fuera de temporada
  tramo               = 180, 270 o 360 según sin_movimiento_tramos_dias_corridos;  stock_muerto_clp = máx(0, F) × v
  ```
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe calcular `es_nuevo`, `historia_meses`, `es_sin_movimiento`, el tramo y el stock muerto valorizado en cada corrida, sin histéresis.
  2. **CA2 (ubicuo).** Un producto cuya primera disponibilidad coincide con el inicio de la historia cargada no debe quedar como nuevo: tiene historia corta (va al semáforo, RF-MOT-125).
  3. **CA3 (ubicuo).** Con F = 12, última venta hace 200 días corridos y ningún día censurado en ese lapso, el motor debe dar `es_sin_movimiento` verdadero, tramo 180 y, con v = 5.000, stock muerto de $60.000 (GD-32).
  4. **CA4 (ubicuo).** Si en esos 200 días hubo un día CENSURADO, el producto no debe quedar sin movimiento: no se vendió porque no había.
- **Fuentes:** [ESP Motor] (estados nuevo y sin movimiento del motor secundario); [EXP §3.8]; [EXP §5.4]; [EXP §12 brecha 21]; [A:canal_digital/clasificacion.py:10-14].
- **Relacionados:** claves `producto_nuevo_meses`, `sin_movimiento_dias_corridos`, `sin_movimiento_tramos_dias_corridos`; RF-MOT-083, RF-MOT-085.

#### RF-MOT-045 · Productos estacionales: detección y temporada

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el motor detecta los productos que concentran su venta en una temporada y propone marcarlos; solo los trata como estacionales cuando la pyme lo confirma o cuando lo declaró y los datos lo validan.
- **Fórmula.**
  ```
  Para cada año móvil y de 12 meses cerrados (los 2 últimos):
    IC_y = máx sobre los 12 inicios posibles de estacional_meses_temporada (4) meses consecutivos (circular dentro del año) de Σ D / Σ_{12 meses} D
  candidato si IC_y ≥ estacional_ic_min (0,6) en los 2 últimos años; con 12 a 23 meses de historia, en el único año disponible
  temporada = los 4 meses consecutivos del calendario que maximizan la suma de D en los meses disponibles (empate: el que parte antes en el año)
  es_estacional = declarado (producto.es_estacional_declarado, que pone el Administrador o una propuesta aplicada)
                  y validado (IC ≥ 0,6 en el último año); se guarda en clasificacion.es_estacional junto con la temporada
  ```
- **Ejemplo.** Año 1: 1.000 u, mejores 4 meses seguidos 700 u → IC 0,70; año 2: IC 0,65 → candidato; la pyme confirma y queda estacional con temporada de junio a septiembre.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un producto queda candidato y no está declarado estacional, el motor debe crear una propuesta `producto.marcas` (RF-MOT-150) con la temporada y los IC como contexto, y marcar la fila con ESTACIONAL_CANDIDATO.
  2. **CA2 (por estado).** Mientras un producto no esté declarado (por el Administrador o por la propuesta aplicada) y validado, el motor no debe tratarlo como estacional.
  3. **CA3 (no deseado).** Si un producto está declarado estacional y su IC del último año es < 0,6, entonces el motor no debe tratarlo como estacional y debe marcar la fila con ESTACIONAL_NO_VALIDADO.
  4. **CA4 (ubicuo).** El motor debe calcular la detección por producto × sucursal y, para la fila de la bodega central, sobre la serie de red.
- **Fuentes:** [ESP Motor] (estacionales detectados); [EXP §2.10 Paso 3]; [EXP §9.10]; [EXP §12 brecha 27].
- **Relacionados:** claves `estacional_ic_min`, `estacional_meses_temporada`; RF-MOT-084; GD-31.

#### RF-MOT-046 · Recálculo mensual e histéresis

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** las clases se recalculan una vez al mes y un cambio se aplica solo si se repite dos meses seguidos. Así un producto no salta de política por un mes raro. Los niveles s y S se recalculan a diario con la clase aplicada.
- **Regla** (por eje: frecuencia, valor y patrón):
  ```
  candidata = clase calculada este mes
  si no hay clase aplicada (primera clasificación): aplicada = candidata
  si candidata = aplicada: meses_repetida = 0
  si candidata ≠ aplicada: meses_repetida = meses_repetida + 1 si candidata = candidata del mes anterior; si no, 1
                           si meses_repetida ≥ histeresis_meses (2): aplicada = candidata y meses_repetida = 0
  ```
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando parte la primera corrida con `fecha_datos` en un mes posterior al último mes clasificado, el motor debe clasificar el mes cerrado y guardar en `clasificacion` la clase aplicada y la candidata de cada eje con su `meses_repetida`.
  2. **CA2 (ubicuo).** Con aplicada F-B y candidata F-A el mes 1, el motor debe dejar F-B (meses_repetida 1, bandera CLASE_EN_OBSERVACION); con candidata F-A el mes 2, debe aplicar F-A; si el mes 2 la candidata es F-C, debe dejar F-B con candidata F-C y meses_repetida 1 (GD-10).
  3. **CA3 (por evento).** Cuando un Administrador confirma un cambio de cortes o de criterio de clasificación (RF-MOT-047), el motor debe reclasificar en la corrida siguiente sin histéresis, porque es una decisión y no ruido.
  4. **CA4 (ubicuo).** Los estados nuevo, sin movimiento, estacional y la marca crítico no deben usar histéresis.
  5. **CA5 (ubicuo).** El motor debe recalcular DD, σ_m, s y S en cada corrida con la clase aplicada vigente.
- **Fuentes:** [ESP Motor] (cambio de clase solo si se repite dos meses seguidos); [EXP §2.9]; [EXP §5.7]; [EXP §2.10 Paso 15].
- **Relacionados:** clave `histeresis_meses`; entidad `clasificacion`; GD-10.

#### RF-MOT-047 · Cortes configurables con vista previa

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Administrador puede cambiar los cortes de los tres ejes y el criterio de valor, pero solo después de ver qué productos cambian de clase y de política. La pyme ve la política y su porqué; las letras aparecen solo en el detalle y en los filtros.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe permitir al Administrador editar `frecuencia_umbrales`, `valor_criterio`, `valor_corte_a`, `valor_corte_b`, `adi_corte` y `cv2_corte` dentro de sus rangos (RF-MOT-140), y al Comprador solo verlos; el Encargado de sucursal no debe ver esta pantalla.
  2. **CA2 (por evento).** Cuando el Administrador propone un cambio de cortes, Abasto debe correr una vista previa (RF-MOT-142) y mostrar, por eje, la matriz de cambios de clase ("de V-A a V-B: 12 productos"), cuántos productos cambian de política y la diferencia en monto sugerido hoy y en Σ S × v.
  3. **CA3 (no deseado).** Si el cambio deja cortes incoherentes (`valor_corte_a` ≥ `valor_corte_b`, o umbrales de frecuencia que no cumplen a > b > c ≥ 1 en m6), entonces Abasto debe rechazarlo con el mensaje "Los cortes no son coherentes: {regla}". La vista previa debe aplicar la regla por intervalos de RF-MOT-040 (con a = 6, b = 4 y c = 2, un producto con m6 = 5 queda F-B, no F-D).
  4. **CA4 (ubicuo).** Con los pesos de GD-08 y `valor_corte_a` = 0,40, la vista previa debe mostrar que el segundo producto pasa de V-A a V-B, sin cambiar el resultado vigente hasta la confirmación (GD-51).
  5. **CA5 (ubicuo).** Abasto debe mostrar a la pyme, en la lista y en el detalle de sugerencias (04), la política y su motivo en palabras; las clases F-A a F-D, V-A a V-C y el patrón deben verse solo en el detalle del producto y en los filtros.
- **Fuentes:** [ESP Motor] (cortes configurables con vista previa; el usuario ve la política y su porqué, no la celda); [EXP §5.5]; [PMC §3.1 mejora].
- **Relacionados:** RF-MOT-140 a RF-MOT-142; GD-51.

---

### 3.6 Plazo de entrega

**En simple.** El plazo se mide con las OC pasadas, no con lo que promete el proveedor. Se usa la mediana, que no se deja llevar por un atraso aislado pero tampoco esconde los atrasos frecuentes, como hacía el promedio recortado del prototipo. Con menos de 3 recepciones se usa un plazo más general, y siempre se dice de dónde salió.

**Fórmulas** (proveedor P, sucursal de destino j):
```
Recepción r válida: tiene fecha y cantidad recibida > 0; origen marcada, carga o inferida_confirmada; no es duplicada
  (misma OC, fecha y cantidades); no es devolución al proveedor; y LT_r = dh(j, siguiente_habil(fecha_envio), siguiente_habil(fecha_recepcion_r)) ≥ 1
Observación = una OC de P a j con fecha_envio en los últimos plazo_ventana_meses (24) meses y al menos una recepción válida:
  LT_oc = Σ_r q_r × LT_r / Σ_r q_r                                                [días hábiles]   (ponderado por unidades recibidas)
M = mediana de las observaciones válidas (LT_oc ≥ 1, antes de excluir atípicos), definida para todo número de observaciones ≥ 1;
    sin observaciones válidas no hay M ni OC abiertas censuradas
Atípicos (solo si hay 4 o más observaciones válidas; con menos no se excluye ninguna):
  MAD = mediana(|LT_oc − M|);  tope = M + plazo_atipico_k (3) × máx(1,4826 × MAD; 0,5 × M; 1)
  se excluyen las LT_oc > tope
OC abiertas censuradas: OC de P a j en enviada o recepcion_parcial sin ninguna recepción, con edad a = dh(j, siguiente_habil(fecha_envio), D) > M
  entran a la mediana como un valor "al menos a", ubicado sobre todas las observaciones válidas; no cuentan en n
L_medido = mediana(observaciones válidas no atípicas ∪ OC abiertas censuradas)    [días hábiles]
n        = número de observaciones válidas no atípicas
σ_L      = desviación muestral de las observaciones válidas no atípicas (n ≥ 2);  P90 = percentil 0,9;  CV_L = σ_L / promedio
```
La mediana solo depende del orden, así que una OC abierta que ya pasó la mediana empuja la mediana hacia arriba en la medida justa, aunque no se sepa cuánto más va a tardar [EXP §4.8 regla 4].

**Ejemplo.** Diez OC con LT_oc = 8, 9, 9, 10, 10, 11, 12, 15, 20 y 25 días hábiles: mediana 10,5; P90 20,5; σ_L 5,547; CV_L 0,430; tope de atípicos 26,25 (no se excluye ninguna). El prototipo (percentil 70 y promedio bajo el corte) da 9,857, y con ese valor 5 de cada 10 entregas llegan tarde.

#### RF-MOT-050 · Observaciones de plazo y exclusión de errores

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada OC con recepciones es una observación del plazo, medida en días hábiles desde el envío y ponderada por cantidad si llegó en partes. Solo se excluyen los errores de dato y los extremos muy lejanos, no los atrasos.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe calcular LT_r y LT_oc con las fórmulas de §3.6, en el calendario de la sucursal de destino.
  2. **CA2 (ubicuo).** El motor debe excluir como error toda recepción con fecha igual o anterior al envío (LT_r < 1), con cantidad ≤ 0, duplicada, o que es devolución al proveedor.
  3. **CA3 (ubicuo).** Una OC con 60 u recibidas a los 4 días hábiles y 40 u a los 9 debe dar LT_oc = 6,0 (GD-18).
  4. **CA4 (ubicuo).** Con LT_oc = 0, 2, 3, 3, 4, 5 y 12, el motor debe excluir el 0 como error y el 12 como atípico (tope 8,75), y dar L_medido = 3,0 con n = 5 (GD-18).
  5. **CA5 (ubicuo).** El motor no debe aplicar un tope fijo de días a las OC nacionales ni distinguir el percentil según el origen.
  6. **CA6 (ubicuo).** Una recepción `inferida` sin confirmar no debe usarse para medir el plazo.
- **Fuentes:** [ESP Motor] (plazos desde órdenes y recepciones); [EXP §4.8 reglas 1 a 3]; [EXP §9.9]; [EXP §13.2 error 2]; [B:motor/lead_time_proveedor.py:26-91].
- **Relacionados:** clave `plazo_atipico_k`; RF-MOT-156 (CI-04); GD-17, GD-18.

#### RF-MOT-051 · Mediana del plazo con OC abiertas censuradas

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el plazo típico es la mediana de las observaciones, incluyendo como cota inferior las OC abiertas que ya superaron la mediana. Si se ignoraran, el plazo medido saldría más corto que el real.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe calcular L_medido, n, σ_L, P90 y CV_L por proveedor × sucursal y por proveedor (todas sus sucursales juntas, cada observación medida en el calendario de su destino) con las fórmulas de §3.6.
  2. **CA2 (ubicuo).** Con las diez observaciones del ejemplo de §3.6, el motor debe dar mediana 10,5, P90 20,5, σ_L 5,547 y CV_L 0,430 (GD-17).
  3. **CA3 (ubicuo).** Con observaciones válidas 4, 5 y 6 (M = 5, sin revisión de atípicos porque son menos de 4) y una OC abierta sin recepciones de edad 10 > M, el motor debe dar L_medido = 5,5 y n = 3 (GD-19).
  4. **CA4 (ubicuo).** Una OC abierta con edad menor o igual a la mediana no debe entrar al cálculo.
- **Fuentes:** [ESP Motor] (plazo por mediana); [EXP §4.8 reglas 4 y 6]; [EXP §7.2]; RF-COM-020 (la línea atrasada como observación censurada la define 03).
- **Relacionados:** entidad `plazo_medido`; GD-17, GD-19.

#### RF-MOT-052 · Jerarquía y fuente del plazo vigente

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada producto × sucursal usa el plazo más específico que tenga al menos 3 recepciones, siempre del proveedor real del maestro. La fuente se muestra siempre con su número de recepciones.
- **Regla.**
  ```
  P = proveedor principal del producto (producto_proveedor.es_principal, o producto.proveedor_principal_id)
  1. medido_sucursal:  L_medido de P × j con n ≥ plazo_min_recepciones (3)
  2. medido_proveedor: L_medido de P (todas las sucursales) con n ≥ 3
  3. declarado:        proveedor.plazo_declarado_dias_habiles
  4. defecto:          plazo_defecto_dias_habiles (10)
  ```
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe asignar a cada producto × sucursal el primer plazo disponible de la regla, guardar su `fuente_plazo` (`medido_sucursal`, `medido_proveedor`, `declarado` o `defecto`) y el número de recepciones n.
  2. **CA2 (ubicuo).** El motor debe buscar el plazo por el proveedor principal del maestro; nunca debe deducir el proveedor del historial de OC ni por orden alfabético.
  3. **CA3 (ubicuo).** Con P × S2 con 2 observaciones y P con 7 en total, el motor debe usar `medido_proveedor`; sin observaciones y con declarado 15, `declarado` con bandera PLAZO_DECLARADO; sin declarado, 10 días hábiles con `defecto` y bandera PLAZO_POR_DEFECTO (GD-19).
  4. **CA4 (no deseado).** Si el producto no tiene proveedor principal, entonces el motor debe usar el plazo por defecto, calcular igual sus niveles y marcar la fila con SIN_PROVEEDOR (04 no puede armar la OC sin proveedor).
  5. **CA5 (ubicuo).** Cuando cambia el proveedor principal, el nuevo debe usar su propia jerarquía y las OC abiertas al anterior deben seguir contando como tránsito.
  6. **CA6 (ubicuo).** La explicación debe decir la fuente en palabras: "mediana de tus últimas {n} recepciones de {proveedor} en esta sucursal", "mediana de {n} recepciones de {proveedor} en todas tus sucursales", "el plazo que declaraste" o "valor por defecto: todavía no tenemos recepciones de {proveedor}; confírmalo".
  7. **CA7 (ubicuo).** El motor no debe sumar días de gestión al plazo: la espera hasta el día de pedido la cubre E (RF-MOT-013).
- **Fuentes:** [ESP Motor] (al menos 3 recepciones); [EXP §4.8 regla 5]; [EXP §4.10]; [EXP §13.2 error 3]; [PMC §2.3]; [PMC §3.3]; [B:motor/lead_time.py:137-168].
- **Relacionados:** claves `plazo_min_recepciones`, `plazo_defecto_dias_habiles`; RF-MOT-156 (CI-04, CI-05); GD-19.

#### RF-MOT-053 · Variabilidad del plazo guardada

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** desde la etapa 1 se guardan la desviación, el percentil 90 y el coeficiente de variación del plazo, para usarlos en el stock de seguridad en la etapa 4 y para que Abastin hable de la confiabilidad del proveedor.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando termina una corrida, el motor debe guardar en `plazo_medido`, por proveedor × sucursal y por proveedor, la mediana, σ_L, P90, CV_L, n, el número de OC abiertas censuradas y la fuente.
  2. **CA2 (ubicuo).** En la etapa 1 el motor no debe usar σ_L en el stock de seguridad, ni siquiera en el Paso 14 (00 §8.1, `sigma_plazo_min_recepciones`).
  3. **CA3 (ubicuo).** La explicación del plazo debe decir "Este proveedor varía ± {σ_L} días hábiles; 9 de cada 10 entregas llegan en {P90} días hábiles o menos" cuando n ≥ `sigma_plazo_min_recepciones` (10).
- **Fuentes:** [ESP Motor] (variabilidad guardada); [EXP §4.8 regla 6]; [EXP §4.9]; [EXP §4.10].
- **Relacionados:** RF-MOT-200 (etapa 4).

#### RF-MOT-054 · Aviso de plazo mayor al declarado

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cuando el plazo medido de un proveedor supera claramente al que la pyme declaró, el motor lo marca en la sugerencia y, en el plan Pago, dispara el aviso del asesor permanente.
- **Regla.** `plazo_mayor` = fuente medida y L_medido > plazo_declarado + máx(`oc_gracia_min_dias_habiles` (3); `oc_gracia_fraccion_plazo` (0,2) × plazo_declarado).
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras se cumpla `plazo_mayor` para un proveedor × sucursal, el motor debe marcar las filas de sus productos con PROVEEDOR_PLAZO_MAYOR.
  2. **CA2 (opcional).** Donde la función `abastin_permanente` esté habilitada (C6), cuando `plazo_mayor` pasa de falso a verdadero, el motor debe emitir `proveedor.plazo_mayor` una sola vez hasta que la condición deje de cumplirse.
  3. **CA3 (ubicuo).** Con declarado 10 y medido 14, el motor debe marcar la bandera y emitir el evento (umbral 13); con medido 13, no (GD-20).
- **Fuentes:** [ESP Producto] ("avisa cambios, por ejemplo un proveedor que demora más de lo declarado"); 00 §10.3.
- **Relacionados:** evento `proveedor.plazo_mayor`; GD-20.

#### RF-MOT-055 · Plazo de traslado y ciclo de despacho

- **Etapa:** 1 · **Plan:** Pago
- **Descripción:** una sucursal abastecida por la bodega central protege solo el traslado y el ciclo de despacho, no el plazo del proveedor.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe usar como L_tras el `plazo_dias_habiles` de la ruta central → sucursal, o `plazo_traslado_defecto_dias_habiles` (1) con la bandera RUTA_POR_DEFECTO si la ruta no existe.
  2. **CA2 (ubicuo).** El motor debe calcular E_tras y R_tras con los `dias_despacho` de la ruta como oportunidades (RF-MOT-013), o R_tras = `ciclo_despacho_defecto_dias_habiles` (5) y E_tras = 0 si la ruta no los tiene.
  3. **CA3 (ubicuo).** El motor no debe sumar días de gestión al traslado.
- **Fuentes:** [EXP §6.1]; [EXP §6.3]; [PMC §3.3]; [B:motor/parametros.py:179-186] (1 o 2 días por zona, escrito en el código).
- **Relacionados:** entidad `ruta_traslado` (02); claves `plazo_traslado_defecto_dias_habiles`, `ciclo_despacho_defecto_dias_habiles`; GD-56.

---

### 3.7 Nivel de servicio y stock de seguridad

**En simple.** El colchón tiene que cubrir lo que la venta puede desviarse del promedio mientras no puedes corregir. "95%" quiere decir que en 95 de cada 100 ciclos de pedido no te quedas sin stock; Abasto lo traduce a "te quedarías sin stock unas N veces al año". Los productos baratos que se venden siempre reciben más servicio, porque asegurarlos cuesta poco; los caros y lentos, menos. Cuando se espera vender menos de 10 unidades en el intervalo, el cálculo se hace en unidades enteras con Poisson.

**Tabla de CSL por segmento** (00 §8.2; Paso 10; la pyme la confirma):

| Frecuencia \ Valor | V-A | V-B | V-C |
|---|---|---|---|
| F-A | 0,95 | 0,97 | 0,98 |
| F-B | 0,90 | 0,95 | 0,95 |
| F-C y F-D que llegan a los Pasos 7 u 8 | 0,85 | 0,90 | 0,90 |
| Crítico (cualquier celda) | 0,98 | 0,98 | 0,98 |
| Bodega central, clase de frecuencia de red A o B | 0,97 | 0,97 | 0,97 |

**Fórmulas.**
```
k      = Φ⁻¹(CSL) redondeado a 3 decimales                     (0,85 → 1,036; 0,90 → 1,282; 0,95 → 1,645; 0,97 → 1,881; 0,98 → 2,054; 0,99 → 2,326)
λ      = DD × PI                                              [u]
Normal (λ ≥ poisson_lambda_max, o producto fraccionable):
  σ_PI = σ_m × √(PI / H̄)                                       [u]
  SS   = k × σ_PI                                              [u]
  nivel(PI) = DD × PI + SS                                     [u]
Poisson (λ < poisson_lambda_max y producto no fraccionable):
  P(X ≤ x) = Σ_{i=0..x} e^(−λ) × λ^i / i!
  nivel(PI) = menor entero x ≥ 0 con P(X ≤ x) ≥ CSL;  SS = nivel − λ (informativo; puede ser negativo)
CSL_logrado = CSL (normal) o P(X ≤ nivel) (Poisson)
ciclos_anio = H_año / R (periódico (R,S));  DD × H_año / Q_lote (variante (R,s,S) y mínimo-máximo)
quiebres_esperados_anio = (1 − CSL_logrado) × ciclos_anio
G(k) = φ(k) − k × (1 − Φ(k))
fill_rate_estimado (periódico, normal)     = 1 − σ_PI × G(k) / (DD × R)
fill_rate_estimado (periódico, Poisson)    = 1 − (E[(X_PI − S)⁺] − E[(X_{PI−R} − S)⁺]) / (DD × R),  X_t ~ Poisson(DD × t)
fill_rate_estimado ((R,s,S) y mín-máx)     = 1 − σ_PIs × G(k) / Q_lote   (σ_PIs: σ del intervalo del punto de pedido;
                                              con Poisson, σ_PIs = √λ_s y k = (s − λ_s) / √λ_s)
  acotado a [0, 1]
```

**Ejemplo (normal).** DD = 3 u/día hábil, σ_m = 20 u/mes, H̄ = 22, L = 10, R = 5, E = 0, CSL 0,95: PI = 15, λ = 45, σ_PI = 16,514, SS = 1,645 × 16,514 = 27,166, nivel = 45 + 27,166 = 72,166. Con H_año = 264: quiebres al año = 0,05 × 264 / 5 = 2,64; fill rate = 1 − 16,514 × 0,02089 / 15 = 97,7%. Si el plazo se tomara en días corridos (14), el SS subiría a 30,575 (+12,5%) [EXP §1 punto 2].

**Ejemplo (Poisson).** DD = 0,1, PI = 15, λ = 1,5, CSL 0,95: P(X ≤ 3) = 0,9344 y P(X ≤ 4) = 0,9814 → nivel 4, CSL logrado 98,1%, quiebres al año (1 − 0,9814) × 264 / 5 = 0,98. Con λ = 0,3: P(X ≤ 0) = 0,7408 y P(X ≤ 1) = 0,9631 → nivel 1; la normal con techo daba 2 [EXP §1 punto 7].

#### RF-MOT-060 · CSL por segmento

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el nivel de servicio objetivo de cada producto × sucursal sale de la tabla frecuencia × valor, con la celda de crítico y la de bodega central, y puede cambiarse por política asignada.
- **Regla.**
  ```
  CSL = csl_objetivo de la política efectiva, si está definido (RF-MOT-075)
        si no, 0,98 si es crítico
        si no, 0,97 si la fila es de la bodega central y la clase de frecuencia de red es A o B
        si no, tabla[clase de frecuencia][clase de valor], con la fila "F-C y F-D" para C y D
  ```
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe asignar el CSL con la regla anterior y guardar en `csl_objetivo` el valor y su origen (política o tabla).
  2. **CA2 (ubicuo).** La tabla de CSL debe ser parte de la configuración versionada de la empresa (RF-MOT-140), con cada celda entre 0,50 y 0,995.
  3. **CA3 (ubicuo).** El motor debe dar: F-A × V-A → 0,95; F-A × V-C → 0,98; F-B × V-A → 0,90; F-D × V-A en Paso 8 → 0,85; crítico → 0,98; bodega central con red A → 0,97 (GD-21).
  4. **CA4 (ubicuo).** El motor no debe subir el CSL para compensar una historia corta.
- **Fuentes:** [ESP Motor] (diferenciado por frecuencia y valor, con marca crítico); [EXP §2.10 Paso 10]; [EXP §4.7]; [EXP §9.16]; 00 §8.2.
- **Relacionados:** GD-21.

#### RF-MOT-061 · Factor de seguridad k

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** k sale del CSL con la normal inversa, redondeado a 3 decimales. Así los valores coinciden con los Z del prototipo (1,645; 1,282; 0,842; 1,036) y el cálculo es reproducible.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe calcular k = Φ⁻¹(CSL) redondeado a 3 decimales (redondeo comercial) y guardarlo en `factor_seguridad`.
  2. **CA2 (ubicuo).** El motor debe dar k = 0,842; 1,036; 1,282; 1,645; 1,881; 2,054 y 2,326 para CSL 0,80; 0,85; 0,90; 0,95; 0,97; 0,98 y 0,99 (GD-21).
  3. **CA3 (ubicuo).** Toda explicación de k debe decir que corresponde a un nivel de servicio por ciclo y nunca debe presentar k = 0 como "0% de servicio" (es 50%).
- **Fuentes:** [EXP §4.5]; [EXP §13.2 error 13]; [B:motor/parametros.py:205-207].
- **Relacionados:** RF-MOT-062.

#### RF-MOT-062 · Stock de seguridad con la normal

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** para los productos con λ ≥ 10 el colchón es k veces la desviación de la demanda en el intervalo de protección, pasando de varianza mensual a diaria con los días hábiles. Es la estructura del prototipo, corregida en las unidades de tiempo.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe calcular σ_PI, SS y nivel(PI) con las fórmulas de §3.7, con PI en días hábiles y H̄ de la sucursal.
  2. **CA2 (ubicuo).** Con DD = 3, σ_m = 20, H̄ = 22, PI = 15 y CSL 0,95, el motor debe dar SS = 27,166 y nivel = 72,166 (GD-22).
  3. **CA3 (ubicuo).** El motor no debe redondear SS por separado; el redondeo se hace solo al final, sobre la cantidad a pedir (RF-MOT-101).
  4. **CA4 (ubicuo).** Con k = 1,282, σ = 2,35, PI = 9 y H̄ = 22, el motor debe dar SS = 1,927, el mismo valor del prototipo antes de su redondeo (P03 de §3.19).
  5. **CA5 (no deseado).** Si σ_m no se puede estimar (menos de 2 meses en la ventana de σ), entonces el motor debe usar SS = 0 y marcar la fila con MUESTRA_INSUFICIENTE.
- **Fuentes:** [ESP Motor] (stock de seguridad reutilizado); [EXP §2.4]; [EXP §4.1]; [EXP §13.1]; [PMC §3.5]; [B:motor/safety_stock.py:27-46].
- **Relacionados:** GD-22.

#### RF-MOT-063 · Poisson en enteros si λ < 10

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cuando la venta esperada en el intervalo es baja, el nivel se busca en unidades enteras con la distribución de Poisson. La normal con techo duplicaba el stock de los productos lentos.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe usar Poisson cuando λ = DD × PI < `poisson_lambda_max` (10) y el producto no es fraccionable (`producto.es_fraccionable` = falso), y la normal en los demás casos; debe guardar `distribucion` (`normal` o `poisson`) y `lambda_intervalo`.
  2. **CA2 (ubicuo).** Con λ = 1,5 y CSL 0,95 el motor debe dar nivel 4 y CSL logrado 0,9814; con λ = 0,3, nivel 1 (GD-23).
  3. **CA3 (ubicuo).** El motor debe calcular P(X ≤ x) por recurrencia (p₀ = e^(−λ); p_x = p_{x−1} × λ / x) en doble precisión y detenerse en el primer x que alcanza el CSL.
  4. **CA4 (ubicuo).** Con DD = 0 el nivel por Poisson debe ser 0.
  5. **CA5 (opcional).** Donde el producto sea fraccionable (RF-MOT-102), el motor debe usar la normal aunque λ < 10 y marcar la fila con FRACCIONABLE_NORMAL.
  6. **CA6 (ubicuo).** La explicación debe decir "Con {S} en bodega te alcanza en el {CSL logrado}% de los ciclos; con una menos, solo en el {P(X ≤ S − 1)}%".
- **Fuentes:** [ESP Motor] (Poisson en enteros si la venta esperada en R + L es menor a 10); [EXP §4.11]; [EXP §12 brecha 9]; [EXP §13.2 error 10].
- **Relacionados:** clave `poisson_lambda_max`; GD-23.

#### RF-MOT-064 · Quiebres esperados al año y fill rate estimado

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el CSL se explica con lo que la pyme entiende: cuántas veces al año se quedaría sin stock y qué parte de las unidades atendería al tiro. El fill rate es un resultado que se muestra, no la meta del cálculo.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe calcular `quiebres_esperados_anio` y `fill_rate_estimado` con las fórmulas de §3.7 para todo producto × sucursal con modo periódico o mínimo-máximo.
  2. **CA2 (ubicuo).** Con los datos del ejemplo normal de §3.7 el motor debe dar 2,64 quiebres al año y fill rate 0,977; con el ejemplo Poisson (λ = 1,5, nivel 4, R = 5, L = 10), 0,98 quiebres al año y fill rate 0,960; en mínimo-máximo con los datos de GD-24, 1,65 quiebres al año y fill rate 0,988; en la variante (R,s,S) con Poisson de GD-25, 0,11 quiebres al año y fill rate 0,999 (GD-22 a GD-25).
  3. **CA3 (ubicuo).** La explicación debe decir "Con este nivel te quedarías sin {producto} unas {quiebres} veces al año. De cada 100 unidades que te pidan, atiendes unas {fill rate × 100} al tiro."
  4. **CA4 (ubicuo).** Para contra pedido y no comprar, el motor debe dejar vacíos ambos campos.
- **Fuentes:** [ESP Motor] (explicado con quiebres al año); [EXP §4.3]; [EXP §4.5]; [EXP §4.11].
- **Relacionados:** GD-22, GD-23.

#### RF-MOT-065 · CSL económico de referencia

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cuando la pyme tiene precio de venta y costo, el motor calcula un nivel de servicio justificado por costos, para que Abastin lo proponga. Nunca se aplica sin confirmación.
- **Fórmula.** b = precio_venta − v [CLP/u]; T = máx(R; 1 / DD) / H_año [años]; CSL* = b / (b + h × v × T), acotado a [`csl_economico_min` (0,80); `csl_economico_max` (0,99)] (caso de venta perdida, [EXP §2.10 Paso 10]).
- **Criterios de aceptación:**
  1. **CA1 (opcional).** Donde el producto tenga precio de venta y costo, el motor debe calcular `csl_economico` con la fórmula y guardarlo en la fila.
  2. **CA2 (ubicuo).** Con v = 10.000, precio 15.400, h = 0,25, R = 5, DD = 2 y H_año = 264, el motor debe dar CSL* = 0,9913 acotado a 0,99 (GD-48).
  3. **CA3 (ubicuo).** El motor no debe usar `csl_economico` en el cálculo hasta que una persona lo confirme como `csl_objetivo` de una política asignada.
- **Fuentes:** [EXP §2.10 Paso 10]; [EXP §4.6].
- **Relacionados:** claves `costo_mantener_anual`, `csl_economico_min`, `csl_economico_max`; 05 (propuesta).

---

### 3.8 Modos de reposición y política efectiva

**En simple.** Cada producto × sucursal tiene siempre una política explícita: uno de cuatro modos, o "no comprar" con su motivo. Nunca queda en cero "por omisión", como pasaba con la regla del prototipo "solo A y B compran". El árbol recomienda la política y la pyme puede fijar la suya para la empresa, un segmento, un proveedor o un producto; gana la más específica.

**Fórmulas de los modos** (todas en unidades base; "nivel(PI)" es la de §3.7):
```
periodico, variante rs  (R,S):
  PI = E + R + L;   S = nivel(PI);   Q_bruta = máx(0, S − IP)
periodico, variante rss  (R,s,S)  (Paso 9 o Paso 14):
  PI = E + R + L;   s = nivel(PI);   Q_lote = techo_a_multiplo(máx(MOQ; DD × lote_cobertura_dias_habiles (5)), m);   S = s + Q_lote
  Q_bruta = S − IP si IP ≤ s;  0 si no
minimo_maximo  (revisión diaria: R = 1, E = 0):
  PI_s = L + 1;   s = nivel(PI_s);   S = s + Q_lote;   Q_bruta = S − IP si IP ≤ s;  0 si no
contra_pedido:
  Q_bruta = máx(0, −IP)        (solo lo ya prometido a clientes que no está ni en bodega ni en camino)
minimo_fijo (M):
  S = M;   Q_bruta = M − IP si IP < M;  0 si no
no_comprar:
  Q_bruta = 0, con motivo obligatorio
Piso P (Paso 11, sobre cualquier modo salvo no_comprar del Paso 1):
  S_final = máx(S, P);   s_final = máx(s, P − 1) en los modos con s;   en rs, Q_bruta = máx(0, S_final − IP)
```

**Ejemplo (mínimo-máximo).** DD = 3, σ_m = 20, L = 10, H̄ = 22, CSL 0,95, MOQ 12, múltiplo 12: s = 3 × 11 + 1,645 × 20 × √(11/22) = 56,264; Q_lote = techo_a_multiplo(máx(12; 15), 12) = 24; S = 80,264. Con IP = 50 ≤ s, Q_bruta = 30,264; con IP = 60, Q_bruta = 0.

#### RF-MOT-070 · Modo periódico (R,S) y su variante (R,s,S)

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada R días hábiles se completa la posición hasta S. Si el lote mínimo o la caja cubren más que R (Paso 9), o el producto es importado o de plazo largo (Paso 14), se pide solo cuando la posición baja de s, y hasta s más un lote. Es el modo por defecto para los proveedores con días fijos y, con Poisson, el stock base de los productos lentos.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe calcular PI, S (o s y S) y Q_bruta del modo periódico con las fórmulas de §3.8 y guardar `modo` = `periodico` y `variante` = `rs` o `rss`.
  2. **CA2 (ubicuo).** Con DD = 3, σ_m = 20, H̄ = 22, L = 10, R = 5, E = 0, CSL 0,95 e IP = 30, el motor debe dar S = 72,166 y Q_bruta = 42,166 (GD-22).
  3. **CA3 (ubicuo).** Con DD = 0,5, R = 5, L = 10, E = 0, MOQ 50, múltiplo 10 y CSL 0,95, el motor debe usar la variante rss, s = 12 (Poisson, λ = 7,5), Q_lote = 50 y S = 62; con IP = 8, Q_bruta = 54; con IP = 13, Q_bruta = 0 (GD-25).
  4. **CA4 (ubicuo).** El motor debe guardar `punto_pedido` solo en la variante rss; en rs no existe punto de pedido y el campo queda vacío (no se publica el DD × L + SS del prototipo).
- **Fuentes:** [ESP Motor] (periódico (R,S) o con lote mínimo (R,s,S)); [EXP §2.2]; [EXP §2.3]; [EXP §2.4]; [EXP §13.2 error 4].
- **Relacionados:** RF-MOT-088 a RF-MOT-090, RF-MOT-095; GD-22, GD-25.

#### RF-MOT-071 · Modo mínimo-máximo revisado a diario

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** se revisa todos los días con la carga diaria; cuando la posición baja del mínimo s se pide hasta el máximo S. Hace de revisión continua para proveedores que aceptan pedidos cualquier día.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe calcular s, Q_lote, S y Q_bruta del modo `minimo_maximo` con las fórmulas de §3.8 (con Poisson si λ_s = DD × (L + 1) < 10).
  2. **CA2 (ubicuo).** Con los datos del ejemplo de §3.8 el motor debe dar s = 56,264, Q_lote = 24, S = 80,264, Q_bruta = 30,264 con IP = 50, y Q_bruta = 0 con motivo FORMULA_CUBIERTO con IP = 60 (GD-24).
  3. **CA3 (ubicuo).** El árbol no debe asignar este modo por sí solo; se usa cuando la pyme o una propuesta confirmada lo asignan (por ejemplo, a un proveedor que acepta pedidos cualquier día), como indica el Paso 8.
- **Fuentes:** [ESP Motor] (mínimo-máximo revisado a diario, hace de revisión continua); [EXP §2.3]; [EXP §2.10 Paso 8].
- **Relacionados:** GD-24.

#### RF-MOT-072 · Modo contra pedido

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** no se mantiene stock; se compra solo lo que ya se vendió a un cliente y no está en bodega ni en camino.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe calcular Q_bruta = máx(0, −IP) en el modo `contra_pedido`, con motivo CONTRA_PEDIDO.
  2. **CA2 (ubicuo).** Con F = 0, C = 3 y T = 0 el motor debe dar Q_bruta = 3; con F = 5 y C = 3, Q_bruta = 0 (GD-26).
  3. **CA3 (ubicuo).** La explicación debe decir "Este producto se compra solo cuando un cliente lo pide{: hoy tienes {−IP} vendidos sin stock}. Tu cliente espera unos {L} días hábiles."
- **Fuentes:** [ESP Motor] (contra pedido); [EXP §2.2]; [A:canal_digital/reposicion.py:270-272].
- **Relacionados:** GD-26.

#### RF-MOT-073 · Modo mínimo fijo y piso

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** se mantiene un número fijo de unidades, por ejemplo para exhibición o para un producto nuevo; cuando la posición baja de ese número, se completa. Es un piso transitorio con fecha de revisión, no una política permanente.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe calcular Q_bruta = M − IP si IP < M, y 0 si no, en el modo `minimo_fijo`, con motivo MINIMO_FIJO_PIDE o MINIMO_FIJO_CUBIERTO.
  2. **CA2 (ubicuo).** Con M = 4 el motor debe dar Q_bruta = 2 con IP = 2, 0 con IP = 4 y 6 con IP = −2 (GD-27).
  3. **CA3 (ubicuo).** El motor debe aplicar el piso P de la política efectiva o del Paso 11 con las fórmulas de §3.8.
  4. **CA4 (por estado).** Mientras la fecha `revisar_en` de un mínimo fijo o de un piso ya haya pasado, el motor debe seguir aplicándolo y marcar la fila con PISO_POR_REVISAR.
  5. **CA5 (ubicuo).** El motor debe marcar con COBERTURA_EXCESIVA todo mínimo fijo o piso cuya cobertura M / DD supere `alerta_cobertura_max_dias_habiles` (90).
- **Fuentes:** [ESP Motor] (mínimo fijo); [EXP §2.8]; [EXP §2.10 Paso 11]; [A:canal_digital/reposicion.py:273-281].
- **Relacionados:** clave `minimo_fijo_revision_dias_corridos`; GD-27, GD-35.

#### RF-MOT-074 · No comprar, como decisión explícita

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** "no comprar" no es un modo por omisión: existe solo como decisión con motivo (ciclo de vida, sin movimiento o política de la pyme).
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe dejar Q_bruta = 0 con modo `no_comprar` solo con uno de los motivos NO_COMPRAR_CICLO_VIDA, NO_COMPRAR_KIT, NO_COMPRAR_SIN_MOVIMIENTO o NO_COMPRAR_POLITICA.
  2. **CA2 (ubicuo).** El motor no debe dejar ningún producto × sucursal con sugerido 0 sin un motivo del catálogo (RF-MOT-131), ni filtrar por clase qué productos compran.
  3. **CA3 (ubicuo).** En `no_comprar` la explicación debe mostrar los días para agotar el stock, IP / DD, si DD > 0.
  4. **CA4 (ubicuo).** Con una política asignada de producto en `no_comprar` con motivo "liquidar el stock", IP = 10 y DD = 0,5, el motor debe dar sugerido 0, motivo NO_COMPRAR_POLITICA y 20 días hábiles para agotar (GD-62).
- **Fuentes:** [ESP Motor] (se elimina "solo A y B compran"); [EXP §2.3]; [EXP §12 brecha 4]; [EXP §13.2 error 8]; [B:motor/sugerido.py:163-174]; [B:motor/parametros.py:221].
- **Relacionados:** RF-MOT-156 (CI-14); GD-29, GD-62, GD-66.

#### RF-MOT-075 · Política asignada y política efectiva (Paso 15)

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** la recomendación del árbol se puede reemplazar con políticas asignadas a la empresa, un segmento, un proveedor (con o sin sucursal) o un producto (con o sin sucursal). Cada parámetro se resuelve por separado y gana el alcance más específico. Abasto muestra de dónde vino cada cosa.
- **Regla.**
  ```
  Orden de alcances (de más a menos específico):
    producto × sucursal → producto → proveedor × sucursal → proveedor → segmento → empresa → recomendación del árbol
  Para cada campo (modo, csl_objetivo, piso, minimo_fijo, revisar_en) se toma el primer alcance que lo define;
    para csl_objetivo, si ninguno lo define, la tabla de CSL (RF-MOT-060)
  segmento_codigo: "F{A..D}_V{A..C}" (por ejemplo FA_VB) o "CRITICO"
  origen_politica = alcance que definió el modo ("arbol" si ninguno)
  Excepciones:
    - Paso 1 (ciclo de vida declarado o kit virtual) gana sobre toda asignación
    - una asignación de proveedor, segmento o empresa no puede dejar a un crítico en no_comprar ni en contra_pedido:
      queda en minimo_fijo con M = máx(piso; 1); una asignación de producto sí puede, con su motivo
  ```
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe resolver la política efectiva de cada producto × sucursal con la regla anterior y guardar `modo`, `variante`, `csl_objetivo`, `origen_politica` y el origen de cada campo en la explicación.
  2. **CA2 (ubicuo).** Con árbol periódico (Paso 8) y CSL de tabla 0,95, una asignación de proveedor con modo `minimo_maximo` y una de producto × sucursal con CSL 0,99, el motor debe dar modo `minimo_maximo` (origen `proveedor`), CSL 0,99 (origen `producto_sucursal`) y k = 2,326 (GD-42).
  3. **CA3 (ubicuo).** Un producto crítico con una asignación de segmento en `contra_pedido` debe quedar en `minimo_fijo` con M = 1; un producto descontinuado con una asignación de producto en `periodico` debe quedar en `no_comprar` con NO_COMPRAR_CICLO_VIDA (GD-42).
  4. **CA4 (ubicuo).** Los Pasos 9 a 14 (lote, servicio, piso, red, monto mínimo, importados) y la elección normal o Poisson deben aplicarse también sobre un modo asignado.
  5. **CA5 (ubicuo).** La explicación debe decir "La política de {producto} es {política} y viene de {tu regla para el proveedor {P} / tu regla para este producto / la recomendación de Abasto (Paso {n})}."
  6. **CA6 (ubicuo).** Una asignación `no_comprar` de alcance producto (o producto × sucursal) con `motivo_codigo` («No reponer», 04 RF-SUG-035) debe ganar también al piso y al crítico en los Pasos 3 y 4 (sugerido 0, motivo `NO_COMPRAR_POLITICA`), y una de toda la empresa debe sacar al producto de la clase de valor. La explicación debe decir "No reponer desde el {dd-mm-aaaa}: {motivo}. Por eso no lo pido. Tu historia de ventas se mantiene." (decisión del fundador, bloque 4).
  7. **CA7 (ubicuo).** Una asignación con `vigente_desde` posterior al día de la compra (el mayor entre hoy y la fecha de datos de la corrida) no debe aplicarse en esa corrida. Una marca «No reponer» hecha hoy rige en el cálculo de hoy aunque los datos sean de ayer.
  8. **CA8 (ubicuo).** La posición debe usar C = comprometido cargado + `comprometido_calzado` (Σ de compras calzadas `en_orden` cuya OC está enviada, en recepción parcial o cerrada); como la línea calzada enviada ya suma en tránsito, ambos se anulan y la reposición normal no cambia. El calzado solo no levanta `COMPROMETIDO_SIN_DATO`. La explicación debe separar "{C} vendido por entregar ({c1} cargado de tu sistema y {c2} reservado para compras calzadas)".
  9. **CA9 (ubicuo).** Al leer las ventas, el motor debe mover a las ventas especiales del par mín(cantidad entregada, venta base de la ventana) de cada compra calzada `entregada`. La ventana va desde que se registró la calzada (y no más de 60 días antes de `fecha_entrega`) hasta 3 días después de `fecha_entrega`; se mueve primero de los días con más venta base y, a igual venta, del más cercano a la entrega. La pantalla pide el día en que el cliente se la llevó (hoy por defecto).
- **Fuentes:** [ESP Motor] (asignables a empresa, proveedor, segmento o producto; gana lo más específico); [EXP §2.9]; [EXP §2.10 Paso 15]; 00 §4.8.
- **Relacionados:** entidad `politica_asignada`; GD-42.

#### RF-MOT-076 · Pantalla de políticas

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Administrador ve, crea y cambia las políticas propias de la empresa, y ve para cualquier producto × sucursal su política efectiva y de dónde viene. Toda excepción lleva motivo.
- **Contenido y acciones.** Lista de políticas asignadas con alcance, sucursal, modo, CSL, piso, mínimo fijo, revisar en, motivo, quién y cuándo; filtros por alcance, proveedor, segmento y producto; botón "Nueva regla"; editar y borrar por fila. Buscador "¿De dónde sale la política de este producto?" que muestra, para un producto × sucursal, la política efectiva, el origen de cada campo y la recomendación del árbol con su Paso. Sin reglas propias se muestra "Todavía no tienes reglas propias: todas las políticas vienen de la recomendación de Abasto".
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe permitir crear, editar y borrar políticas asignadas solo al Administrador (y al super-admin con acceso de soporte de lectura y escritura); el Comprador debe poder verlas; el Encargado de sucursal no debe ver esta pantalla.
  2. **CA2 (no deseado).** Si una política no trae motivo, o trae `no_comprar` sin código de motivo, o `minimo_fijo` sin M > 0, o un CSL fuera de [0,50; 0,995], o un piso < 0, o sucursal en un alcance que no la admite (empresa o segmento), entonces la API debe rechazarla con el mensaje del campo que falla.
  3. **CA3 (por evento).** Cuando se guarda un piso o un mínimo fijo cuya cobertura supera `alerta_cobertura_max_dias_habiles` (90) con la DD vigente, Abasto debe mostrar "Ojo: {M} unidades son {días} días hábiles de venta" antes de confirmar.
  4. **CA4 (por evento).** Cuando se guarda o borra una política, Abasto debe registrarla en `auditoria` con antes y después, y encolar una corrida `manual` (RF-MOT-002).
  5. **CA5 (ubicuo).** El buscador de origen debe mostrar los mismos textos de RF-MOT-075.CA5.
- **Fuentes:** 00 §1.2 (pantallas de configuración del motor y de políticas: 03); 00 §9; [EXP §2.9]; [EXP §2.10 Paso 15].
- **Relacionados:** `politica_asignada`, `auditoria`; RF-MOT-140.

---

### 3.9 Árbol de decisión (Pasos 0 a 15)

**En simple.** Para cada producto × sucursal, el motor recorre reglas fijas en orden y la primera que calza decide la política: datos dudosos, producto que la pyme dejó de vender, nuevo, de temporada, sin movimiento, de venta escasa, grumoso, lento o regular. Después otras reglas ajustan el resultado: lote mínimo, nivel de servicio, piso, red, monto mínimo e importados. Abastin explica con esto mismo; no inventa otra recomendación.

**Cómo se aplica** [EXP §2.10]:
- El Paso 0 no detiene el árbol: si el semáforo está en rojo, la política se calcula igual y la sugerencia sale "referencial".
- Los Pasos 1 a 8 se evalúan en orden y gana el primero que se cumple: es el `paso_arbol` (1 a 8).
- Los Pasos 9 a 14 modifican el resultado: se guardan en `pasos_modificadores`.
- El Paso 15 combina la recomendación con las políticas asignadas (RF-MOT-075).
- En el plan Pago con bodega central, el árbol se evalúa dos veces: una provisional con los parámetros de compra directa, para el Paso 12, y la final con los parámetros de la fuente elegida (RF-MOT-111). La fila de la bodega central se evalúa con la demanda y las clases de red.

**Resumen del árbol.**

| Paso | Condición | Recomendación | Motivo principal |
|---|---|---|---|
| 0 | Semáforo rojo | Se calcula, pero sale "referencial" | (se agrega la bandera REFERENCIAL) |
| 1 | Ciclo de vida declarado o kit virtual | No comprar; `solo_a_pedido` va a contra pedido | NO_COMPRAR_CICLO_VIDA / NO_COMPRAR_KIT / CONTRA_PEDIDO |
| 2 | Producto nuevo | Mínimo fijo provisional | NUEVO_MINIMO_PROVISIONAL |
| 3 | Estacional confirmado | En la ventana de compra, Paso 7 u 8 con DD de temporada; fuera, 0 salvo piso | (el del Paso 7 u 8) / ESTACIONAL_FUERA_DE_TEMPORADA |
| 4 | Sin movimiento | No comprar (crítico: mínimo fijo) | NO_COMPRAR_SIN_MOVIMIENTO |
| 5 | Venta escasa, no crítico | Contra pedido o stock base de 1 | CONTRA_PEDIDO / MINIMO_FIJO_* |
| 6 | Grumoso o de proyecto | Contra pedido o mínimo fijo del tamaño típico | CONTRA_PEDIDO / MINIMO_FIJO_* |
| 7 | λ < 10 | Periódico con Poisson | FORMULA_* |
| 8 | λ ≥ 10 | Periódico con la normal | FORMULA_* |
| 9 | Lote cubre más que R | Variante (R,s,S); alerta si cubre más de 90 días | (se agrega LOTE_MINIMO) |
| 10 | Siempre | CSL por segmento | — |
| 11 | Piso o crítico | Nunca bajo el piso | (se agrega PISO_APLICADO o CRITICO_PISO) |
| 12 | Red (Pago) | Vía central, vía central sin stock local o directa | VIA_CENTRAL / COMPRA_ESCALON |
| 13 | Proveedor con monto mínimo | Relleno o espera | RELLENO_MONTO_MINIMO / ESPERAR_MONTO_MINIMO |
| 14 | Importado o L ≥ 60 | Variante (R,s,S) con ciclo de embarque; alerta de llegada | (se agrega PLAZO_LARGO) |
| 15 | Siempre | Política efectiva con la jerarquía | (se agrega POLITICA_ASIGNADA si aplica) |

#### RF-MOT-080 · Evaluación del árbol

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el árbol es una función determinista de los datos de la pyme y de su configuración. Su resultado es la recomendación que muestran 04 y Abastin.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe evaluar el árbol para cada producto × sucursal en cada corrida, en el orden y con las reglas de RF-MOT-081 a RF-MOT-096, y guardar `paso_arbol`, `pasos_modificadores`, la política recomendada y su motivo.
  2. **CA2 (ubicuo).** Con los mismos datos y la misma configuración, el árbol debe dar siempre el mismo resultado (RNF-MOT-001).
  3. **CA3 (ubicuo).** Abastin no debe calcular otra recomendación: debe leer `paso_arbol`, la política efectiva y la explicación del resultado vigente, o pedir la simulación de opciones (RF-MOT-146).
  4. **CA4 (ubicuo).** Abasto debe mostrar a la pyme la política en palabras y la explicación del Paso que la decidió (RF-MOT-133), nunca solo la celda del segmento.
- **Fuentes:** [ESP Motor] (Abastin recomienda con el árbol determinista); [ESP Recorrido] (la recomendación sale de reglas deterministas); [EXP §2.10]; [EXP §1 punto 13].
- **Relacionados:** RF-MOT-075, RF-MOT-133.

#### RF-MOT-081 · Paso 0: puerta de datos

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** si los datos de un producto × sucursal no son confiables, la sugerencia sale como referencial y Abastin pide la corrección concreta.
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras el semáforo de la fila esté en rojo (RF-MOT-125), el motor debe calcular la política y la cantidad con los Pasos 1 a 15, poner `es_referencial` = verdadero, agregar la bandera REFERENCIAL y guardar el motivo del rojo; 04 exige confirmarla línea por línea.
  2. **CA2 (ubicuo).** Si el único problema es la historia corta de un producto nuevo, el motor no debe marcarlo rojo: pasa al Paso 2.
  3. **CA3 (ubicuo).** La explicación debe decir "Para {producto} todavía no te puedo dar un número firme: {motivo}. Si lo arreglamos ({acción}), el cálculo usa tus datos reales y deja de ser una estimación.", con la acción según el motivo: "cuenta el producto", "confirma cuántas unidades trae la caja", "registra la recepción atrasada" o "revisa la carga en cuarentena".
- **Fuentes:** [EXP §2.10 Paso 0]; [EXP §9.1].
- **Relacionados:** RF-MOT-125; GD-28.

#### RF-MOT-082 · Paso 1: ciclo de vida declarado

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** lo que la pyme declaró como descontinuado, en liquidación, reemplazado o solo a pedido no se vuelve a sugerir para stock, aunque sea crítico. Tampoco un kit que se arma al vender: se compran sus componentes, no el kit.
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras `estado_ciclo_vida` sea `descontinuado`, `liquidacion` o `reemplazado`, el motor debe dejar el modo `no_comprar` con motivo NO_COMPRAR_CICLO_VIDA, sobre toda política asignada y sobre la marca crítico.
  2. **CA2 (por estado).** Mientras `estado_ciclo_vida` sea `solo_a_pedido`, el motor debe dejar el modo `contra_pedido` con motivo CONTRA_PEDIDO.
  3. **CA3 (ubicuo).** El motor debe calcular `dias_para_agotar` = IP / DD (si DD > 0) y, en el plan Pago, listar en la explicación las sucursales donde el producto se vende más rápido.
  4. **CA4 (ubicuo).** Con estado `descontinuado`, marca crítico, IP = 30 y DD = 0,5, el motor debe dar sugerido 0, NO_COMPRAR_CICLO_VIDA y 60 días hábiles para agotar (GD-29).
  5. **CA5 (ubicuo).** La explicación debe decir "Marcaste {producto} como {estado}, así que no te lo vuelvo a sugerir. Te quedan {IP} unidades; al ritmo actual se venden en {días} días hábiles."
  6. **CA6 (por estado).** Mientras `producto.es_kit_virtual` sea verdadero (RF-DAT-011), el motor debe dejar el modo `no_comprar` con motivo NO_COMPRAR_KIT, sobre toda política asignada y sobre la marca crítico, y sacar el producto de la base de la clase de valor (RF-MOT-041); con un kit crítico que vende 30 u al mes, debe dar sugerido 0 y NO_COMPRAR_KIT, y las clases de valor de los demás productos no deben cambiar (GD-66). La explosión del kit a sus componentes es de la etapa 4 (RF-MOT-207).
- **Fuentes:** [EXP §2.10 Paso 1]; [EXP §9.12]; [EXP §9.13] (los kits virtuales no se compran); [EXP §12 brecha 40] (en la etapa 1, preguntar y permitir excluir).
- **Relacionados:** campos `producto.estado_ciclo_vida` y `producto.es_kit_virtual` (02); GD-29, GD-66.

#### RF-MOT-083 · Paso 2: producto nuevo

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** un producto sin historia propia lleva un mínimo fijo provisional según lo que la pyme espera vender o lo que venden productos parecidos, y pasa solo a la política calculada cuando junta tres meses.
- **Fórmula.**
  ```
  V_ref  = venta mensual esperada declarada (producto.venta_mensual_esperada), o el promedio de D̄ de los análogos
  análogos: productos de la misma familia en la misma sucursal (o en la red si no hay), no nuevos, con D̄ > 0,
            ordenados por |ln(precio_k / precio_i)| ascendente y luego por código; se toman hasta nuevo_analogos_max (6);
            se exigen al menos nuevo_analogos_min (3)
  n      = meses cerrados con disponibilidad del producto;  V_propio = promedio de su demanda mensual en esos meses
  w      = n / (n + nuevo_credibilidad_k (3))
  V_esp  = w × V_propio + (1 − w) × V_ref     (sin V_ref: V_esp = V_propio y bandera NUEVO_SIN_REFERENCIA)
  M      = máx(piso; techo(V_esp × (E + R + L) / H̄));  si M = 0, M = 1
  ```
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras `es_nuevo` sea verdadero, el motor debe recomendar `minimo_fijo` con M de la fórmula y `revisar_en` = primera disponibilidad + `minimo_fijo_revision_dias_corridos` (90) días corridos.
  2. **CA2 (ubicuo).** Con venta esperada 20 u/mes, n = 1 con 14 u, E = 0, R = 5, L = 10, H̄ = 22 y sin piso, el motor debe dar w = 0,25, V_esp = 18,5 y M = 13; con IP = 3, Q_bruta = 10 (GD-30).
  3. **CA3 (por evento).** Cuando el producto cumple `producto_nuevo_meses` (3) meses con disponibilidad, el motor debe dejar de aplicar el Paso 2 en la corrida siguiente y evaluar los Pasos 3 a 8.
  4. **CA4 (ubicuo).** El motor debe marcar COBERTURA_EXCESIVA si M / (V_esp / H̄) > `alerta_cobertura_max_dias_habiles` (90).
  5. **CA5 (ubicuo).** La explicación debe decir "Este producto es nuevo y todavía no tiene historia propia. Mientras tanto mantengo {M} unidades, según lo que esperas vender ({V_ref} al mes){ y lo que venden productos parecidos ({lista})}. El {revisar_en} lo reviso con su venta real."
- **Fuentes:** [EXP §2.10 Paso 2]; [EXP §3.8]; [EXP §12 brecha 21].
- **Relacionados:** claves `nuevo_analogos_min`, `nuevo_analogos_max`, `nuevo_credibilidad_k`; GD-30.

#### RF-MOT-084 · Paso 3: producto estacional

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** un estacional confirmado se compra con la venta de la misma temporada del año anterior, ajustada por cómo va este año, y no se compra fuera de su ventana. Se evalúa antes de "sin movimiento", "venta escasa" y "grumoso", que lo atraparían fuera de temporada.
- **Fórmula.**
  ```
  inicio, fin = primer día hábil del primer mes y último día hábil del último mes de la próxima temporada que termina en D o después
  ventana de compra = [sumar_habiles(j, inicio, −PI); sumar_habiles(j, fin, −(L + estacional_venta_min_dias_habiles (10)))]
  F = Σ D de los 3 últimos meses cerrados / Σ D de los mismos 3 meses del año anterior, acotado a
      [estacional_factor_min (0,7); estacional_factor_max (1,3)];  F = 1 si el denominador es 0
  DD_temp = Σ_m (días hábiles del intervalo [D + 1; D + PI] que caen en el mes m) × D(m, año anterior) × F / H_m(año anterior)  /  PI
  ```
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras D esté dentro de la ventana de compra, el motor debe calcular DD_temp y seguir con el Paso 7 u 8 usando DD_temp en lugar de DD (σ_m no cambia).
  2. **CA2 (por estado).** Mientras D esté fuera de la ventana, el motor debe dejar Q_bruta = 0 salvo piso, con motivo ESTACIONAL_FUERA_DE_TEMPORADA, y no aplicarle los Pasos 4 ni 5.
  3. **CA3 (ubicuo).** Con temporada de junio a septiembre, D = viernes 29-05-2026, E = 0, R = 5, L = 10 (el intervalo cae entero en junio de 2026, calendario de prueba sin feriados en junio), D(junio 2025) = 220, H(junio 2025) = 20 y F = 66 / 60 = 1,1, el motor debe dar DD_temp = 12,1 u/día hábil; con D = 10-11-2026 debe dar Q_bruta = 0 con ESTACIONAL_FUERA_DE_TEMPORADA; con un cociente de 1,5, F = 1,3 (GD-31).
  4. **CA4 (ubicuo).** La clase de frecuencia de un estacional debe calcularse solo con los meses de temporada, escalando como en RF-MOT-040 (m6 = redondeo_comercial(6 × meses de temporada con venta / meses de temporada observados), igual para m3 y m12).
  5. **CA5 (ubicuo).** La explicación debe decir "{producto} se vende casi todo entre {mes1} y {mes2} ({IC}% del año). Para esta temporada calculo con {DD_temp} por día hábil (lo del año pasado × {F}). Pide a más tardar el {última fecha}." o, fuera de la ventana, "Ahora está fuera de temporada: no te sugiero comprar."
- **Fuentes:** [ESP Motor] (estacionales detectados); [EXP §2.10 Paso 3]; [EXP §9.10]; [EXP §13.3 punto 10].
- **Relacionados:** RF-MOT-045; clave `estacional_venta_min_dias_habiles`; GD-31.

#### RF-MOT-085 · Paso 4: sin movimiento

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** un producto con stock que no se vende hace 180 días o más, sin haber estado sin stock, no se vuelve a comprar. Se muestra valorizado para que la pyme decida qué hacer con él.
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras `es_sin_movimiento` sea verdadero (RF-MOT-044) y el producto no sea crítico ni tenga piso, el motor debe dejar `no_comprar` con NO_COMPRAR_SIN_MOVIMIENTO, el tramo y el stock muerto valorizado.
  2. **CA2 (por estado).** Mientras sea sin movimiento y crítico, o tenga piso, el motor debe dejar `minimo_fijo` con M = máx(piso; 1 si es crítico).
  3. **CA3 (opcional).** Donde la red esté habilitada, el exceso de este producto debe ofrecerse como origen de traslado a sucursales que sí lo venden (RF-MOT-115).
  4. **CA4 (ubicuo).** Con los datos de GD-32 el motor debe dar NO_COMPRAR_SIN_MOVIMIENTO y $60.000 de stock muerto; si el producto es crítico, `minimo_fijo` con M = 1.
  5. **CA5 (ubicuo).** La explicación debe decir "Tienes {F} unidades de {producto} (${valor}) que no se venden hace {DUV} días. No te sugiero comprar más.{ Puedes trasladarlas a {sucursal}, donde sí se vende.}"
- **Fuentes:** [EXP §2.10 Paso 4]; [EXP §5.4].
- **Relacionados:** RF-MOT-044; GD-32.

#### RF-MOT-086 · Paso 5: venta escasa o datos insuficientes

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** un producto que se vende en menos de 4 de los últimos 12 meses no se repone con fórmula: se compra por encargo o se tiene una unidad, según qué cuesta menos.
- **Regla.**
  ```
  Condición: no crítico, no estacional, m12 < venta_escasa_meses_min (4)   (m12 escalado como en RF-MOT-040; con m12 nulo no aplica)
  contra_pedido si cliente_ante_quiebre = espera, o clase de valor V-A
  si no: costo_tener = h × v                                                   [CLP/año]   (h = costo_mantener_anual)
         perdida = n_lineas × (p_perd × m_u + contra_pedido_costo_extra_clp)   [CLP/año]
           n_lineas = líneas de venta base de los últimos 12 meses; un mes de granularidad mes, o de granularidad dia
                      sin numero_documento, cuenta 1 si tuvo venta (§3.4)
           p_perd = p_perdida_se_va | p_perdida_sustituto | p_perdida_espera según cliente_ante_quiebre
           m_u = (precio_venta − v) × unidades promedio por línea
         minimo_fijo M = 1 (stock base) si costo_tener < perdida;  contra_pedido si no
         sin precio de venta: minimo_fijo M = 1 y bandera MARGEN_SIN_DATO
  ```
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe aplicar la regla anterior a todo producto × sucursal que cumpla la condición y no haya caído en los Pasos 1 a 4.
  2. **CA2 (ubicuo).** Con 3 meses con venta en 12: cliente que espera → contra pedido; V-B, cliente que se va, v = 8.000, precio 14.000 y 3 líneas de 1 u → costo de tener 2.000 < pérdida 18.000 → mínimo fijo 1; V-A → contra pedido; un crítico no entra al Paso 5 (GD-33).
  3. **CA3 (ubicuo).** La explicación debe decir "Lo vendiste en {m12} de los últimos 12 meses. Tener 1 en bodega te cuesta unos ${costo_tener} al año; no tenerlo te hace perder unos ${perdida}. Por eso te conviene {comprarlo solo por encargo / tener siempre 1 unidad}."
- **Fuentes:** [EXP §2.7]; [EXP §2.10 Paso 5]; [EXP §13.3 punto 11].
- **Relacionados:** claves `cliente_ante_quiebre`, `p_perdida_se_va`, `p_perdida_sustituto`, `p_perdida_espera`, `contra_pedido_costo_extra_clp`; GD-33.

#### RF-MOT-087 · Paso 6: demanda grumosa o de proyecto

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** un producto que se vende pocas veces y en cantidades muy distintas, o que depende de un solo cliente, nunca usa la fórmula normal: el promedio engaña.
- **Regla.**
  ```
  Condición: m12 ≥ 4 y (patrón grumoso, o cliente_max_fraccion > grumoso_cliente_max_fraccion (0,5))   (con m12 nulo no aplica)
  crítico: minimo_fijo (nunca contra_pedido)
  contra_pedido si V-A o cliente_ante_quiebre = espera
  si no: minimo_fijo M = techo(P80 de las cantidades por línea de venta base de 12 meses), si hay 4 o más líneas con numero_documento;
         si no, techo(mediana de D_m de los meses con venta);  revisar_en = D + grumoso_revision_meses (3) meses
  ```
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe aplicar la regla anterior a todo producto × sucursal que cumpla la condición y no haya caído en los Pasos 1 a 5.
  2. **CA2 (ubicuo).** Con líneas de 2, 10, 1, 8 y 4 u, V-B y cliente que acepta un sustituto, el motor debe dar `minimo_fijo` con M = techo(8,4) = 9 y revisión a 3 meses; con V-A, contra pedido (GD-34).
  3. **CA3 (ubicuo).** La explicación debe decir "Este producto se vende pocas veces y en cantidades muy distintas: a veces {mín}, a veces {máx}. Aquí un promedio engaña. Te propongo {mantener {M} unidades, lo de una venta típica / comprarlo cuando el cliente lo pida, avisándote con tiempo}."
- **Fuentes:** [EXP §2.10 Paso 6]; [EXP §3.7]; [EXP §4.12].
- **Relacionados:** clave `grumoso_revision_meses`; GD-34.

#### RF-MOT-088 · Paso 7: producto lento (λ < 10)

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** si en el intervalo de protección se espera vender menos de 10 unidades, la política es periódica en unidades enteras con Poisson (stock base); sin techo de nivel máximo ni colchón fraccionario.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe recomendar `periodico` con Poisson (RF-MOT-063) a todo producto × sucursal no fraccionable que no cayó en los Pasos 1 a 6 y tiene λ = DD × (E + R + L) < `poisson_lambda_max` (10), con DD corregida por quiebres.
  2. **CA2 (ubicuo).** Con DD = 0,1, R = 5, L = 10, E = 0, CSL 0,95 e IP = 1, el motor debe dar S = 4 y Q_bruta = 3 (GD-23).
  3. **CA3 (ubicuo).** La explicación debe decir "Entre que pides y llega el pedido siguiente pasan {PI} días hábiles, y en ese tiempo vendes en promedio {λ} unidades. Con {S} en bodega te alcanza en el {CSL logrado}% de los ciclos; con una menos, solo en el {P(X ≤ S − 1)}%."
- **Fuentes:** [EXP §2.10 Paso 7]; [EXP §4.11].
- **Relacionados:** GD-23.

#### RF-MOT-089 · Paso 8: producto regular (λ ≥ 10)

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el resto de los productos usa la fórmula normal con revisión periódica según los días de pedido del proveedor.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe recomendar `periodico` con la normal (RF-MOT-062) a todo producto × sucursal que no cayó en los Pasos 1 a 7, con R de RF-MOT-013 (5 por defecto).
  2. **CA2 (ubicuo).** El motor no debe recomendar `minimo_maximo` por sí solo; esa opción (b) del Paso 8 queda para una asignación de la pyme o una propuesta confirmada.
  3. **CA3 (ubicuo).** Con los datos de GD-22 el motor debe dar Paso 8, `periodico` rs, S = 72,166.
  4. **CA4 (ubicuo).** La explicación debe decir "Vendes unas {DD} unidades por día hábil. {Proveedor} te toma pedidos {días} y demora {L} días hábiles, así que cada pedido tiene que durarte {PI} días: {DD × PI} unidades, más {SS} de colchón por si vendes más de lo normal. Hoy tienes {IP} entre bodega y lo que viene; por eso te pido {q}."
- **Fuentes:** [EXP §2.10 Paso 8].
- **Relacionados:** GD-22.

#### RF-MOT-090 · Paso 9: lote mínimo

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** si el proveedor vende de a muchas unidades respecto de la venta, no tiene sentido pedir en cada revisión: se pide solo cuando la posición baja de s. Si el lote cubre más de 90 días, se alerta con lo que cuesta mantenerlo.
- **Fórmula.** C_Q = máx(MOQ; m) / DD [días hábiles]. Costo de mantener el MOQ ≈ v × h × (MOQ / 2) × (MOQ / (DD × H_año)) [CLP].
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Cuando el modo es `periodico` y C_Q > R, el motor debe usar la variante `rss` (RF-MOT-070) y agregar LOTE_MINIMO a los motivos.
  2. **CA2 (ubicuo).** Cuando C_Q > `alerta_cobertura_max_dias_habiles` (90), en cualquier modo, el motor debe marcar la fila con MOQ_EXCESIVO y guardar el costo de mantener el MOQ.
  3. **CA3 (ubicuo).** Con DD = 0,5, MOQ = 50, múltiplo 10, R = 5, v = 10.000, h = 0,25 y H_año = 264, el motor debe dar C_Q = 100, variante `rss`, MOQ_EXCESIVO y un costo de mantener de $23.674 al año (GD-25).
  4. **CA4 (ubicuo).** La explicación debe decir "Tu proveedor vende {producto} de a {MOQ}, que es lo que vendes en {C_Q} días hábiles. No tiene sentido pedirlo cada {R} días: te lo pido solo cuando bajes de {s}.{ Ese mínimo te deja ${costo} parados al año; conviene negociarlo, comprarlo para toda la red o pasarlo a contra pedido.}"
- **Fuentes:** [EXP §2.10 Paso 9]; [EXP §7.8].
- **Relacionados:** GD-25.

#### RF-MOT-091 · Paso 10: nivel de servicio

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Paso 10 asigna el CSL con la tabla de §3.7 y su traducción a quiebres al año.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe aplicar RF-MOT-060 y RF-MOT-064 a todo producto × sucursal en modo periódico o mínimo-máximo, y a la fila de la bodega central.
  2. **CA2 (ubicuo).** La explicación debe decir "Con {CSL}% te vas a quedar sin {producto} unas {quiebres} veces al año. A los productos baratos que se venden siempre les doy más servicio, porque asegurarlos cuesta poco; a los caros y lentos, menos."
- **Fuentes:** [EXP §2.10 Paso 10].
- **Relacionados:** GD-21.

#### RF-MOT-092 · Paso 11: pisos y crítico

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** un mínimo de exhibición o la marca crítico ponen un piso que el cálculo nunca baja, salvo el Paso 1.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe aplicar el piso de la política efectiva con las fórmulas de §3.8 en los Pasos 2 a 8, y nunca en el Paso 1.
  2. **CA2 (ubicuo).** Para un crítico, el motor debe usar como piso máx(piso; 1) y agregar CRITICO_PISO; para un piso de exhibición, PISO_APLICADO.
  3. **CA3 (ubicuo).** Con S calculado 2 (Poisson, λ = 0,75), piso 6 y DD = 0,05, el motor debe dar S = 6 y la bandera COBERTURA_EXCESIVA (6 / 0,05 = 120 días hábiles > 90) (GD-35).
  4. **CA4 (ubicuo).** La explicación debe decir "Lo marcaste como {crítico / de exhibición}, así que nunca bajo de {P} unidades, aunque el cálculo dé {S calculado}. Ojo: {P} unidades son {días} días hábiles de venta."
- **Fuentes:** [EXP §2.10 Paso 11]; [EXP §5.6].
- **Relacionados:** GD-35.

#### RF-MOT-093 · Paso 12: abastecimiento en red

- **Etapa:** 1 · **Plan:** Pago
- **Descripción:** en el plan Pago con bodega central, una sola regla decide por producto × sucursal si se compra directo, se abastece desde la central con stock local o se abastece desde la central sin stock local. Se especifica en §3.12.
- **Criterios de aceptación:**
  1. **CA1 (opcional).** Donde la función `red_multisucursal` esté habilitada y la empresa tenga bodega central, el motor debe aplicar RF-MOT-111 antes de calcular los niveles finales.
  2. **CA2 (opcional).** Donde la función no esté habilitada, el motor debe omitir el Paso 12 (RF-MOT-110).
- **Fuentes:** [EXP §2.10 Paso 12].
- **Relacionados:** RF-MOT-110 a RF-MOT-115.

#### RF-MOT-094 · Paso 13: monto mínimo del proveedor

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** al armar el pedido de un proveedor con monto mínimo, se completa con lo que igual se iba a pedir, o se espera. Se especifica en §3.11.
- **Criterios de aceptación:**
  1. **CA1 (opcional).** Donde el proveedor tenga `monto_minimo_clp` > 0, el motor debe aplicar RF-MOT-105 y RF-MOT-106 a sus productos de cada sucursal de destino.
- **Fuentes:** [EXP §2.10 Paso 13].
- **Relacionados:** RF-MOT-105, RF-MOT-106.

#### RF-MOT-095 · Paso 14: importado o de plazo largo

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** los productos importados o con plazo de 60 días hábiles o más se piden por ciclo de embarque y solo cuando la posición baja de s, y el motor avisa si el próximo embarque llega después de que se acabe el stock.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Cuando el producto o su proveedor es importado (`es_importado`) o L ≥ `plazo_largo_min_dias_habiles` (60), el motor debe usar la variante `rss` y agregar PLAZO_LARGO a los motivos.
  2. **CA2 (ubicuo).** El motor debe usar como R el ciclo de embarque del proveedor (`cada_dias_habiles` de sus días de pedido); si no está cargado, el R de RF-MOT-013 y la bandera CICLO_EMBARQUE_SIN_DATO.
  3. **CA3 (ubicuo).** El motor debe marcar QUIEBRE_ANTES_DE_ETA cuando (máx(0, F) − C − SS) / DD < dh(j, D, ETA), con ETA la menor fecha esperada de las líneas abiertas del producto hacia la sucursal (o sumar_habiles(j, D, E + L) si no hay ninguna).
  4. **CA4 (opcional).** Donde la red esté habilitada, el producto importado debe abastecerse vía central (RF-MOT-111, regla a) y la fila de la central debe usar el plazo de importación (RF-MOT-113).
  5. **CA5 (ubicuo).** En la etapa 1 el motor no debe agregar el término de variabilidad del plazo ni extrapolar tendencias (RF-MOT-053.CA2).
  6. **CA6 (ubicuo).** La explicación debe decir "Lo que pidas hoy llega en unos {L} días hábiles. Con lo que tienes te alcanza para {cobertura} días y el próximo embarque llega en {días a la ETA}{, así que te quedarías {brecha} días sin stock}."
  7. **CA7 (ubicuo).** Con un producto nacional de un proveedor sin días de pedido, L = 65, DD = 1, σ_m = 10, CSL 0,95, MOQ y múltiplo 1, F-A, F = IP = 90 y sin líneas abiertas, el motor debe dar variante `rss`, PLAZO_LARGO, CICLO_EMBARQUE_SIN_DATO, R = 5, s = 99,343, S = 104,343, q = 15 y QUIEBRE_ANTES_DE_ETA (60,657 < 65) (GD-63).
- **Fuentes:** [EXP §2.10 Paso 14]; [EXP §7.15]; 00 §8.1 (`sigma_plazo_min_recepciones`: σ_L en el cálculo desde la etapa 4).
- **Relacionados:** clave `plazo_largo_min_dias_habiles`; GD-36, GD-63.

#### RF-MOT-096 · Paso 15: resolución final

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** la recomendación del árbol se combina con las políticas asignadas según la jerarquía, toda excepción lleva motivo y las clases se recalculan una vez al mes con histéresis.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe aplicar RF-MOT-075 al resultado de los Pasos 0 a 14 y RF-MOT-046 a las clases.
  2. **CA2 (ubicuo).** La explicación debe decir "La política de {producto} es {política} y viene de {origen}. Si la cambias, dime por qué: así después podemos medir si el cambio te ayudó."
- **Fuentes:** [EXP §2.10 Paso 15].
- **Relacionados:** RF-MOT-075, RF-MOT-046.

---

### 3.10 Unidades de medida y redondeo

**En simple.** El motor calcula en la unidad en que se vende (unidad base) y al final lleva la cantidad a lo que vende el proveedor: un mínimo, una caja o ambos. A los productos A y a los críticos se les redondea siempre hacia arriba; a los lentos y de baja frecuencia, al múltiplo más cercano, para no dejar media caja parada en cada producto, pero nunca por debajo del punto de pedido.

**Regla de redondeo.**
```
Datos de compra (producto_proveedor del proveedor principal), todo en unidades base:
  f = factor (nulo → 1 y bandera FACTOR_POR_DEFECTO)
  m = multiplo, o f si el múltiplo es nulo (bandera MULTIPLO_POR_DEFECTO), o 1 si ambos son nulos
  MOQ = moq, o m si es nulo (bandera MINIMO_POR_DEFECTO)
s_ref = s en la variante rss, en mínimo-máximo y en mínimo fijo (M − 1);  S − SS en la variante rs
u = 0                    si es crítico, o clase de frecuencia A, o la cantidad la fijó una persona
u = 0,5                  si es lento (Paso 7) o clase de frecuencia C o D
u = redondeo_umbral_b    si es clase de frecuencia B (0,25)
Si Q_bruta ≤ 0:            q = 0
Si 0 < Q_bruta < MOQ:      q = techo_a_multiplo(MOQ, m) si IP ≤ s_ref;  q = 0 con motivo ESPERAR_MOQ si no
Si Q_bruta ≥ MOQ:
  u = 0:  q = techo_a_multiplo(Q_bruta, m)
  u > 0:  n = piso(Q_bruta / m);  resto = Q_bruta − n × m;  q = (n + 1) × m si resto ≥ u × m;  q = n × m si no
          si IP + q < s_ref o q < MOQ: q = techo_a_multiplo(máx(Q_bruta; MOQ), m)
q_compra = q / f     [unidades de compra]
```
La prioridad del umbral es: crítico, después clase A, después lento, después clase B o C/D. Con u = 0 la regla coincide con la del motor secundario, que cumple el mínimo y el múltiplo a la vez [A:canal_digital/reposicion.py:150-168].

**Ejemplo.** Q_bruta = 13, m = 12, MOQ = 12, IP = 5: clase A → 24; clase C con s_ref = 15 → 12 (resto 1 < 6, y 5 + 12 ≥ 15); clase C con s_ref = 20 → 24 (5 + 12 < 20); clase B → 12. Con MOQ 10, múltiplo 6 y Q_bruta 3,85 (IP ≤ s_ref): 12.

#### RF-MOT-100 · Unidad base, factor, MOQ y múltiplo

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** toda cantidad se calcula en unidad base y se convierte a unidad de compra con el factor del producto × proveedor. Si falta un dato de compra se usa un valor por defecto visible.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe tomar f, m y MOQ del `producto_proveedor` del proveedor principal, en unidades base, con los valores por defecto y banderas de §3.10.
  2. **CA2 (no deseado).** Si m no es múltiplo de f, entonces el motor debe usar m = f × techo(m / f) y marcar la fila con MULTIPLO_AJUSTADO (02 ya advierte `MULTIPLO_NO_CALZA_FACTOR` al cargar, RF-DAT-014.CA5).
  3. **CA3 (ubicuo).** El motor debe guardar `sugerido` (u base) y `sugerido_unidades_compra` = q / f, y la explicación debe decir "{Proveedor} vende de a {m} ({unidad de compra} de {f}), mínimo {MOQ}: {Q_bruta} → {q} unidades = {q_compra} {unidad de compra}".
  4. **CA4 (ubicuo).** Con q = 24 y f = 12, el motor debe dar 2 unidades de compra (GD-39).
- **Fuentes:** [ESP Motor] (unidades de compra, factor, MOQ, múltiplos); [EXP §7.7]; [EXP §9.5]; [A:canal_digital/reposicion.py:227-241].
- **Relacionados:** entidad `producto_proveedor` (02); GD-39.

#### RF-MOT-101 · Regla de redondeo por clase

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el motor lleva la cantidad bruta al mínimo y al múltiplo del proveedor con un umbral que depende de la clase. Las cantidades fijadas por una persona se redondean siempre hacia arriba.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe calcular q con la regla de §3.10 y guardar `redondeo_aplicado` (`arriba`, `abajo`, `moq`, `sin_cambio`) y la cantidad antes de redondear (`q_bruta`).
  2. **CA2 (ubicuo).** Con los datos del ejemplo de §3.10 el motor debe dar 24, 12, 24, 12 y 12 respectivamente (GD-39).
  3. **CA3 (ubicuo).** Con Q_bruta = 4, MOQ = 12, m = 12: si IP ≤ s_ref, q = 12; si IP > s_ref, q = 0 con motivo ESPERAR_MOQ (GD-39).
  4. **CA4 (ubicuo).** El motor debe publicar la función de redondeo para que 04 la aplique, con u = 0, a toda cantidad que una persona cambie en una sugerencia o en una línea de OC.
  5. **CA5 (ubicuo).** El motor nunca debe dejar q por debajo de MOQ ni fuera del múltiplo cuando q > 0.
- **Fuentes:** [ESP Motor] (redondeo); [EXP §7.7]; [EXP §12 brecha 3]; [EXP §13.3 punto 12].
- **Relacionados:** clave `redondeo_umbral_b`; GD-39.

#### RF-MOT-102 · Productos fraccionables (se venden con decimales)

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** los productos vendidos por medida continua (cable por metro, clavos por kilo) se calculan con decimales y sin Poisson, porque Poisson depende de la unidad.
- **Criterios de aceptación:**
  1. **CA1 (opcional).** Donde el producto sea fraccionable (`producto.es_fraccionable` = verdadero, de 02), el motor debe usar la normal aunque λ < 10 (RF-MOT-063.CA5) y, si no hay múltiplo, redondear hacia arriba a 0,01 de la unidad base.
  2. **CA2 (opcional).** Donde el producto no sea fraccionable, toda cantidad sugerida y todo nivel por Poisson deben ser enteros.
  3. **CA3 (ubicuo).** Las ventas con decimales en un producto no fraccionable no las marca el motor: 02 agrega la señal `DECIMALES` a `producto.estado_unidad` (RF-DAT-015.CA3) y el semáforo la lee (RF-MOT-125).
- **Fuentes:** 00 §3.5 ("03 define el redondeo en ese caso"); 00 §5.2 (`es_fraccionable`); [EXP §9.5].
- **Relacionados:** RF-MOT-125; RF-DAT-015.

---

### 3.11 Monto mínimo del proveedor (Paso 13)

**En simple.** Si un proveedor exige un monto mínimo o cobra flete bajo cierto monto, Abasto completa el pedido adelantando productos buenos que igual ibas a pedir pronto, solo si adelantarlos cuesta menos que el flete. Si no alcanza y lo que ya tienes dura hasta que llegue el próximo pedido, te sugiere esperar.

**Algoritmo** (por proveedor P y sucursal de destino j, después del redondeo y de los traslados):
```
M = proveedor.monto_minimo_clp;  F_flete = proveedor.costo_flete_clp (nulo = mínimo obligatorio: F_flete = ∞)
v_i = costo de compra por unidad base (costo_compra_clp / f del producto_proveedor de P), o el costo vigente v (§3.0) si no hay
Obligadas: productos de P en j con q_i > 0;  V = Σ q_i × v_i
Si no hay obligadas o V ≥ M: no hay relleno
G = M − V
Candidatos: productos de P en j con clase de frecuencia A o B, patrón regular, IP < S, que no están en los Pasos 1 a 6,
            no estacionales fuera de su ventana, sin MOQ_EXCESIVO, y sin vida_util_dias_corridos o con Δ_vida > 0;
            orden por cobertura IP / DD ascendente y luego por código
Para cada candidato, mientras G > 0:
  Δ_max = piso_a_multiplo(DD × (L + relleno_tope_cobertura (2) × R) − IP − q_i, m)
  si tiene vida_util_dias_corridos:  n_vida = dh(j, D, D + piso(relleno_vida_util_max_fraccion (0,5) × vida_util_dias_corridos) días corridos)
                                      Δ_vida = piso_a_multiplo(DD × n_vida − IP − q_i, m);   Δ_max = mín(Δ_max; Δ_vida)
                                      (lo adelantado debe venderse dentro de la mitad de su vida útil)
  Δ     = mín(Δ_max; techo_a_multiplo(G / v_i, m));  si q_i = 0 y Δ > 0: Δ = techo_a_multiplo(máx(Δ; MOQ), m) siempre que no supere Δ_max
  si Δ > 0: se agrega Δ como relleno y G = G − Δ × v_i
costo_relleno = Σ v_i × Δ_i × (h / H_año) × máx(R; Δ_i / DD_i)                       [CLP]
Resultado:
  G ≤ 0 y costo_relleno < F_flete     → se propone el relleno (motivo RELLENO_MONTO_MINIMO)
  G ≤ 0 y costo_relleno ≥ F_flete     → no se propone; "Te conviene pagar el flete: adelantar cuesta ${costo_relleno}"
  G > 0 (no se alcanza): sin relleno;  si toda obligada cumple IP_i ≥ DD_i × (E + R + L) → ESPERAR_MONTO_MINIMO y q_i = 0
                                       (sin contar q_i, que es justo lo que no se pide al esperar: lo que ya hay dura hasta que llega
                                        el pedido de o2, en o2 + L)
                                       si no → MONTO_MINIMO_NO_ALCANZADO, con las opciones "pagar el flete de ${F_flete}" o "esperar al {o2}",
                                       y q_i se mantiene
```

**Ejemplo.** M = 200.000, flete 15.000, obligadas por $170.000 (G = 30.000). Candidato con IP 20, S 40, DD 4, v 2.000, m 5, MOQ 5, L 5, R 5 y q_i = 0: Δ_max = piso_a_multiplo(4 × 15 − 20, 5) = 40; Δ = mín(40; techo_a_multiplo(15, 5)) = 15; G = 0. Costo del relleno: 2.000 × 15 × (0,25 / 264) × máx(5; 3,75) = $142 < $15.000 → se propone sumar 15 u.

#### RF-MOT-105 · Relleno del monto mínimo

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el motor propone completar el monto mínimo con productos regulares A o B que igual se iban a pedir, por cobertura de menor a mayor y con tope, solo si conviene frente al flete. La pyme decide al armar la OC (04).
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe aplicar el algoritmo de §3.11 en cada corrida a cada proveedor × sucursal con `monto_minimo_clp` > 0 y guardar por línea `cantidad_relleno` y su motivo, sin sumarla a `sugerido`.
  2. **CA2 (ubicuo).** Con los datos del ejemplo el motor debe proponer 15 u del candidato con costo de relleno $142 (GD-40); con los mismos datos y un flete de $100, no debe proponer relleno y la explicación debe decir "Te conviene pagar el flete: adelantar cuesta $142" (GD-60).
  3. **CA3 (ubicuo).** Sin candidatos y con todas las obligadas cubiertas hasta que llega el pedido siguiente con lo que ya tienen (IP_i ≥ DD_i × (E + R + L), sin contar su q_i), el motor debe dar ESPERAR_MONTO_MINIMO (GD-40); si alguna obligada no alcanza, aunque con su q_i sí alcanzaría, MONTO_MINIMO_NO_ALCANZADO con las dos opciones y sus montos, sin dejar su q_i en 0 (GD-59).
  4. **CA4 (ubicuo).** El relleno nunca debe incluir productos C o D, estacionales fuera de su ventana, ni superar la cobertura L + 2R, ni adelantar un producto con `vida_util_dias_corridos` más allá de lo que se vende en `relleno_vida_util_max_fraccion` (0,5) de su vida útil: con el candidato de GD-40, D = lunes 07-09-2026 y vida útil de 20 días corridos, Δ queda en 10 u (GD-69).
  5. **CA5 (ubicuo).** La explicación debe decir "A {proveedor} le pides ${V} y su mínimo es ${M}: te faltan ${G}. Te propongo sumar {lista}, que igual ibas a pedir pronto: adelantarlos cuesta ${costo_relleno} y te ahorras ${F_flete} de flete." o "Te faltan ${G} para el mínimo y nada se te acaba antes del {o2}: puedes esperar a ese pedido."
- **Fuentes:** [ESP Motor] (relleno solo si conviene frente al flete); [EXP §2.10 Paso 13]; [EXP §7.5]; [EXP §7.6]; [EXP §12 brecha 16] (sin productos de vida útil corta); 00 §5.2 (`producto.vida_util_dias_corridos`).
- **Relacionados:** claves `relleno_tope_cobertura`, `relleno_vida_util_max_fraccion`, `costo_mantener_anual`; GD-40, GD-59, GD-60, GD-69.

#### RF-MOT-106 · Ciclo mínimo de pedido por monto

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** si el mínimo del proveedor es grande frente a lo que se le compra, lo natural es pedirle con menos frecuencia. El motor lo calcula y lo muestra; cambiar los días de pedido es decisión de la pyme.
- **Fórmula.** C_anual = Σ_{i de P en j} DD_i × H_año × v_i [CLP/año]; R_mín = H_año × M / C_anual [días hábiles].
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe calcular R_mín por proveedor × sucursal con monto mínimo y guardarlo con el resultado.
  2. **CA2 (por estado).** Mientras R_mín > R, la explicación del proveedor debe decir "Con un mínimo de ${M} y compras de ${C_anual} al año, lo natural es pedirle cada {R_mín} días hábiles", y el motor no debe cambiar R hasta que la pyme cambie los días de pedido (02).
  3. **CA3 (ubicuo).** Con C_anual = $36.000.000, M = $1.500.000 y H_año = 264, el motor debe dar R_mín = 11 (GD-41).
- **Fuentes:** [EXP §2.10 Paso 13 punto 1]; [EXP §7.5].
- **Relacionados:** GD-41.

---

### 3.12 Red del plan Pago: bodega central, reparto y traslados

**En simple.** Con bodega central, una sola regla decide por producto y sucursal quién la abastece. La central compra para toda la red mirando lo que hay en ella y en las sucursales (escalón), con el plazo del proveedor. Si a la central no le alcanza, reparte para que todas las sucursales queden con los mismos días de stock. Un traslado entre sucursales se sugiere solo si al origen de verdad le sobra y el flete se justifica. En el plan Gratis nada de esto se calcula.

**Notación.** CD = la bodega central (a lo más una por empresa, 00 §11 punto 7). J(i) = sucursales abastecidas por la central para el producto i. L_prov→CD = plazo vigente del proveedor para la central (RF-MOT-052). LT_tras_j, R_tras_j, E_tras_j = plazo, ciclo y espera de la ruta central → j (RF-MOT-055).

#### RF-MOT-110 · Red solo con la función habilitada

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** la lógica de red existe solo donde el plan la habilita. En el plan Gratis (una sucursal) se apaga por completo.
- **Criterios de aceptación:**
  1. **CA1 (opcional).** Donde `funcion_habilitada(empresa, 'red_multisucursal')` sea falso (C6), el motor no debe aplicar el Paso 12, la compra por escalón, el reparto ni los traslados; toda fila debe tener `fuente_abastecimiento` `directa` o `contra_pedido`, y la corrida no debe crear filas en `resultado_traslado`.
  2. **CA2 (ubicuo).** Una empresa Gratis con rutas de traslado cargadas debe dar 0 filas de `resultado_traslado` (GD-45).
  3. **CA3 (opcional).** Donde la función esté habilitada y la empresa no tenga bodega central, el motor debe aplicar solo los traslados por exceso real entre sucursales con ruta (RF-MOT-115).
  4. **CA4 (por evento).** Cuando cambia la función habilitada de la empresa, la corrida siguiente debe calcular con el nuevo valor.
- **Fuentes:** [ESP Motor] (en el plan gratis la lógica de red está apagada); [ESP Planes]; 00 §7.1.
- **Relacionados:** C6; GD-45.

#### RF-MOT-111 · Regla única de abastecimiento

- **Etapa:** 1 · **Plan:** Pago
- **Descripción:** una sola función decide quién abastece a quién por producto × sucursal, y de ella salen la demanda de la central, el reparto, el plazo de cada fila y la compra. Reemplaza las tres reglas distintas del prototipo.
- **Regla** (para cada producto i y sucursal j que no es la central, en este orden):
  ```
  (a) vía central con stock local, si el proveedor principal tiene entrega_solo_en_central o el producto es importado
  (b) vía central sin stock local, si se cumplen las tres:
        - no es crítico
        - en el árbol provisional de j cae en el Paso 5, 6 o 7 con clase de valor V-A,
          o su clase de frecuencia local es C o D mientras la clase de frecuencia de red es A o B
        - plazo de la ruta central → j × 24 ≤ traslado_espera_cliente_horas (48)
  (c) directa, en el resto
  ```
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe asignar a cada producto × sucursal una sola fuente con la regla anterior y guardarla en `fuente_abastecimiento`: `bodega_central` para a y b; para c, `contra_pedido` si el modo efectivo es contra pedido y `directa` en los demás casos (la misma regla vale sin red).
  2. **CA2 (ubicuo).** En (a) el motor debe calcular la fila de j con L = LT_tras_j, R = R_tras_j y E = E_tras_j, y su necesidad debe cubrirse con el reparto de la central (RF-MOT-114), nunca con compra. En toda fila con fuente `bodega_central`, `sugerido` debe ser la cantidad a recibir por traslado (x_j), `necesidad_red` su necesidad N_j y `sugerido_unidades_compra` nulo; la compra la hace la fila de la central.
  3. **CA3 (ubicuo).** En (b) el motor debe dejar la fila de j en `contra_pedido` (o en `minimo_fijo` con su piso, si tiene), con motivo VIA_CENTRAL, y sumar su demanda a la de la central.
  4. **CA4 (ubicuo).** En (c) el motor debe calcular la compra de j con el plazo del proveedor, netear antes contra el excedente real de la central y de otras sucursales (RF-MOT-115) y después comprar.
  5. **CA5 (ubicuo).** El orden de neteo de toda sucursal debe ser: stock propio → tránsito → central → excedente real de otras sucursales → compra; cada paso con su cantidad en la explicación.
  6. **CA6 (ubicuo).** La explicación debe decir, según el caso, "Lo recibes desde la bodega central en {LT_tras} días hábiles", "En tu sucursal {j} se vende poco ({m12} meses al año), pero en la red se vende todos los meses: lo tienes en la central y te lo mandan en {LT_tras} días cuando un cliente lo pide" o "Lo compras directo a {proveedor}".
- **Fuentes:** [ESP Motor] (red: compra por escalón, reparto, traslados con exceso real); [EXP §2.10 Paso 12]; [EXP §6.1]; [EXP §6.6]; [EXP §6.8]; [PMC §5.4 puntos 1 a 5]; [B:motor/lead_time.py:202-218].
- **Relacionados:** clave `traslado_espera_cliente_horas`; campo `proveedor.entrega_solo_en_central` (pedido a 02); GD-36, GD-56.

#### RF-MOT-112 · Demanda de red y fila de la bodega central

- **Etapa:** 1 · **Plan:** Pago
- **Descripción:** la demanda de la central es la venta final de las sucursales que abastece más su venta propia, nunca sus despachos. La fila de la central compra al proveedor con el plazo del proveedor: corrige el segundo error confirmado del prototipo.
- **Fórmula.**
  ```
  DD_red  = Σ_{j ∈ J(i)} DD_j + DD_CD,propia                                      [u/día hábil]
  σ_red   = √(Σ_{j ∈ J(i)} σ_j² + σ_CD,propia²)                                    [u/mes]
  D_red,m = Σ_{j ∈ J(i)} D_j,m + D_CD,m      (serie para la clase de frecuencia de red, el patrón de red y la estacionalidad de la central)
  ```
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe calcular DD_red, σ_red y D_red,m con las demandas ya depuradas de cada sucursal (con su censura reconstruida) y la venta propia de la central.
  2. **CA2 (ubicuo).** El motor no debe usar como demanda de la central sus traslados ni sus despachos a sucursales.
  3. **CA3 (ubicuo).** La fila de la central debe usar como L el plazo vigente del proveedor para la central (L_prov→CD), nunca el plazo de un traslado; con un importado de plazo 60 días hábiles debe usar 60, no 1 ni 2 (GD-36).
  4. **CA4 (ubicuo).** La fila de la central debe existir para todo producto con J(i) no vacío o con venta propia, stock o tránsito en la central.
- **Fuentes:** [ESP Motor] (error confirmado en B:motor/lead_time.py:202-226); [EXP §3.12]; [EXP §6.2]; [EXP §6.3]; [EXP §13.2 error 16]; [B:motor/lead_time.py:202-226]; [B:motor/demanda.py:88-132].
- **Relacionados:** RF-MOT-156 (CI-02); GD-36.

#### RF-MOT-113 · Compra de la central por escalón

- **Etapa:** 1 · **Plan:** Pago
- **Descripción:** la central decide su compra comparando el stock de toda la red (el suyo, lo que viene y lo que tienen las sucursales que abastece) con un objetivo que cubre el plazo total hasta la sucursal. Así no compra cuando las sucursales están llenas y repone su propio colchón.
- **Fórmula.**
  ```
  LT_tras_medio, R_tras_medio = promedios de LT_tras_j y R_tras_j ponderados por DD_j en J(i) (promedio simple si Σ DD_j = 0)
  PI_esc  = E_CD + R_CD + L_prov→CD + LT_tras_medio + R_tras_medio                                    [días hábiles]
  IP_esc  = máx(0, F_CD) − C_CD + T_prov→CD + Σ_{j ∈ J(i)} (máx(0, F_j) − C_j + T_j)                   [u]
            (T_j incluye los traslados en camino desde la central)
  S*_esc  = nivel(PI_esc) con DD_red, σ_red y CSL_CD (normal, o Poisson si DD_red × PI_esc < 10)        [u]
  CSL_CD  = 0,98 si es crítico; 0,97 si la clase de frecuencia de red es A o B; si no, la tabla con las clases de red
  Compra  = según el modo de la fila central: rs → máx(0, S*_esc − IP_esc); rss (Paso 9 o 14) → s = S*_esc, S = s + Q_lote
            (Q_lote con DD_red); luego redondeo (RF-MOT-101) con la clase de frecuencia de red
  ```
- **Ejemplo.** Importado; S1 con DD 2 y σ 12, S2 con DD 1 y σ 8, venta propia de la central DD 0,5 y σ 4 → DD_red = 3,5, σ_red = 14,967. L_prov→CD = 60, ciclo de embarque R_CD = 20, E_CD = 0, LT_tras = 1, R_tras = 5 → PI_esc = 86. Red clase A → CSL 0,97, k = 1,881; SS_red = 1,881 × 14,967 × √(86/22) = 55,661; S*_esc = 3,5 × 86 + 55,661 = 356,661. IP_esc: central 100 + OC abierta 150 + S1 (20 + 10 en camino desde la central) + S2 8 = 288. Paso 14 → rss: s = 356,661, Q_lote = 50 (MOQ 50, múltiplo 50), S = 406,661; IP_esc ≤ s → Q_bruta = 118,661 → q = 150. Con stock disponible de la central de 100 y SS 55,661, la cobertura es (100 − 55,661) / 3,5 = 12,67 días hábiles, menor que los 30 que faltan para la llegada de la OC abierta: QUIEBRE_ANTES_DE_ETA.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe calcular PI_esc, IP_esc, S*_esc y la compra de la fila central con las fórmulas anteriores.
  2. **CA2 (ubicuo).** Con los datos del ejemplo el motor debe dar σ_red = 14,967, PI_esc = 86, SS_red = 55,661, S*_esc = 356,661, IP_esc = 288, q = 150 y la bandera QUIEBRE_ANTES_DE_ETA (GD-36).
  3. **CA3 (ubicuo).** La compra de la central debe salir del escalón, no de la suma de faltantes de las sucursales después del neteo.
  4. **CA4 (ubicuo).** La explicación de la central debe decir "La bodega central compra por toda la red: tus sucursales y la central venden {DD_red} por día hábil, y desde que pides hasta que llega a la sucursal pasan {PI_esc} días hábiles. Entre todos tienen {IP_esc}; por eso compras {q}."
- **Fuentes:** [ESP Motor] (compra por escalón de la bodega central); [EXP §6.3]; [EXP §6.4]; [EXP §12 brecha 13].
- **Relacionados:** GD-36.

#### RF-MOT-114 · Reparto igualando cobertura

- **Etapa:** 1 · **Plan:** Pago
- **Descripción:** si el stock de la central no alcanza para todas las sucursales que abastece, se reparte para que todas queden con los mismos días de cobertura, en vez de que la primera se lleve todo. La venta propia de la central participa como una sucursal más.
- **Algoritmo.**
  ```
  A_disp = máx(0, F_CD) − C_CD                                                     [u]
  Participantes:
    cada j ∈ J(i) con N_j > 0:  N_j = Q_bruta de j con su modo (en rs, máx(0, S_j − IP_j); en rss, mín-máx y mínimo fijo, solo si se cumple su gatillo)
    la venta propia de la central: N_CD = techo(DD_CD,propia × (LT_tras_medio + R_tras_medio)), IP_CD = 0, d_CD = DD_CD,propia
  d_j = DD_j
  Si Σ N ≤ A_disp: x_j = N_j
  Si no, por nivel de prioridad (sucursal.prioridad_reparto ascendente; las sin prioridad, al final, en un mismo nivel):
    A_nivel = lo que queda;  buscar T ≥ 0 con Σ_j mín(N_j, máx(0, T × d_j − IP_j)) = A_nivel
      (bisección de 100 iteraciones sobre [0; máx_j (N_j + IP_j) / d_j], solo participantes con d_j > 0)
    x_j = mín(N_j, máx(0, T × d_j − IP_j));  los participantes con d_j = 0 reciben después, por código, mín(N_j, lo que quede)
  Enteros por mayores restos: piso de cada x_j; las unidades que sobran se asignan de a una a los mayores restos
    (empate: menor cobertura (IP_j + piso(x_j)) / d_j, luego código de sucursal), sin superar N_j ni A_disp
    (resolución 0,01 en productos fraccionables)
  ```
- **Ejemplo.** A_disp = 10, sin venta propia en la central; tres sucursales con d = 1; 2; 0,5, IP = 2; 1; 0 y N = 6; 9; 4 (Σ N = 19 > 10). T = 3,714 → x = 1,714; 6,429; 1,857 → pisos 1, 6, 1 (8) → sobran 2: una a la tercera (resto 0,857) y una a la primera (0,714) → 2, 6, 2. Coberturas finales: 4,0; 3,5; 4,0 días hábiles.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe repartir con el algoritmo anterior y guardar cada x_j > 0 en `resultado_traslado` (origen central, destino j, motivo REPARTO_CENTRAL); la parte de la venta propia de la central no genera traslado.
  2. **CA2 (ubicuo).** Con los datos del ejemplo el motor debe dar T = 3,714 y x = 2, 6, 2 (GD-37).
  3. **CA3 (por estado).** Mientras x_j < N_j para alguna sucursal, el motor debe marcar esa fila y la de la central con REPARTO_INSUFICIENTE.
  4. **CA4 (ubicuo).** Cuando el stock alcanza (Σ N ≤ A_disp), cada sucursal debe recibir exactamente su necesidad, igual que el reparto por orden del prototipo en ese caso (P14 de §3.19).
  5. **CA5 (ubicuo).** La explicación de la sucursal debe decir "Desde la central te tocan {x_j} de las {N_j} que necesitas{: no alcanza para todas, así que todas quedan con stock para unos {T} días hábiles}."
- **Fuentes:** [ESP Motor] (reparto igualando cobertura); [EXP §6.5]; [PMC §3.7]; [B:motor/traslados.py:52-115].
- **Relacionados:** campo `sucursal.prioridad_reparto` (01); entidad `resultado_traslado`; GD-37.

#### RF-MOT-115 · Traslados solo con exceso real

- **Etapa:** 1 · **Plan:** Pago
- **Descripción:** antes de comprar, el motor busca otra sucursal (o la central, para productos que no reparte) a la que de verdad le sobre y propone un traslado solo si el flete cuesta menos que lo que se evita. Nunca deja al origen bajo su nivel.
- **Algoritmo.**
  ```
  Origen i (sucursal, o la central para productos que no abastece por reparto):
    E_i = máx(0, IP_i − S_i)  (S_i = nivel objetivo de i: 0 en no_comprar y sin movimiento; M en mínimo fijo)
    despachable_i = mín(E_i; máx(0, F_i) − C_i)
  Destino j: N_j = Q_bruta de j > 0 (en rss, mín-máx y mínimo fijo, solo si se cumple su gatillo)
  Solo pares con ruta_traslado i → j
  q = piso(mín(despachable_i; N_j))                    (resolución 0,01 si es fraccionable)
  C_tras = costo_fijo_clp + costo_variable_clp × q      [CLP]
  en_riesgo_j = IP_j < DD_j × (E_j + L_j)               (se quedaría sin stock antes de que llegue una compra normal)
  reactivo (si en_riesgo_j): conviene si C_tras < m_j × mín(q; DD_j × (E_j + L_j)) × p_perd     (m_j = precio_venta − v)
  proactivo (si no):         conviene si C_tras < v × q × h × (t_i / H_año),  t_i = mín(E_i / DD_i; H_año)  (H_año si DD_i = 0)
  Orden: destinos por cobertura IP_j / DD_j ascendente; orígenes por E_i descendente; empates por código
  ```
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe evaluar los traslados con el algoritmo anterior después del reparto y antes del redondeo de las compras; cada traslado que conviene debe ir a `resultado_traslado` con motivo TRASLADO_EXCESO_REACTIVO o TRASLADO_EXCESO_PROACTIVO.
  2. **CA2 (ubicuo).** Cuando se sugiere un traslado de q unidades, el motor debe bajar en q la Q_bruta del destino antes de redondear su compra, y bajar en q el excedente del origen.
  3. **CA3 (ubicuo).** Con origen IP = F = 30, S = 12, y destino IP = 2, S = 10, DD = 1, E = 0, L = 5, ruta con costo fijo 15.000 y variable 200, y cliente que acepta un sustituto: con margen 3.000 el motor no debe sugerir traslado (7.500 < 16.600); con margen 8.000 debe sugerir 8 u (20.000 > 16.600) y la compra del destino debe quedar en 0 (GD-38).
  4. **CA4 (ubicuo).** El motor nunca debe sugerir un traslado que deje al origen bajo su S_i. Entre sucursales sin `ruta_traslado`, el motor debe sugerirlo igual, con el plazo `plazo_traslado_defecto_dias_habiles` y sin la prueba de costo del flete (todo traslado con exceso real conviene), hasta que la empresa configure la ruta (decisión del fundador del 18-11-2026).
  5. **CA5 (ubicuo).** El motor debe aplicar los traslados entre sucursales aunque la empresa no tenga bodega central, y, si la tiene, después del reparto de la central y sobre lo que a cada destino le sigue faltando (decisión del fundador del 18-11-2026: cuando a una sucursal le sobra y a otra le falta, se sugiere el traslado antes de comprar y se descuenta de la compra).
  6. **CA6 (ubicuo).** El motor debe tomar como C_i lo comprometido en traslados `aprobado` y `en_preparacion` que salen de i, más lo despachado después de la última foto de stock de i; y como tránsito de j, lo aprobado que todavía no sale hacia j, el saldo de lo enviado hacia j y lo recibido en j después de su última foto (00 §6.2).
  7. **CA7 (ubicuo).** Con dos sucursales que venden 4 u/día (s = 41,2019, S = 69,2019; proveedor con plazo 9, MOQ 24 y múltiplo 12), una con IP = F = 120 y otra con IP = F = 30: el motor debe sugerir trasladar piso(mín(120 − 69,2019; 69,2019 − 30)) = 39 u de la primera a la segunda, dejar la compra de la segunda en 24 (le quedan 0,2019 u, que suben al MOQ; sin el traslado compraría 48) y dejar a la primera con 81 u, sobre su S. Con el traslado aprobado, el cálculo siguiente debe contar esas 39 u como tránsito de la segunda (IP 69 ≥ s: no compra) y como comprometidas en la primera, y no sugerir otro traslado.
- **Prototipo (18-11-2026).** Los orígenes se ordenan por despachable descendente en vez de por E_i (un origen con exceso que viene en camino no despacha lo que no tiene). Pruebas: `packages/engine/pruebas/test_red.py` y `apps/api/pruebas/cuentas/test_traslados.py`.
  5. **CA5 (ubicuo).** Un traslado sugerido es solo una sugerencia: el documento de traslado lo crea una persona en 04 (00 §6.2).
  6. **CA6 (ubicuo).** La explicación debe decir "Antes de comprar, trae {q} desde {origen}: le sobran {E_i} y el traslado cuesta ${C_tras}, menos de lo que {pierdes si te falta / te cuesta tenerlas paradas allá}."
  7. **CA7 (ubicuo).** Con origen IP = F = 30, S = 12 y DD = 0,5, destino IP = 6, S = 10, DD = 1, E = 0 y L = 5 (sin riesgo), ruta con costo fijo 0 y variable 10, v = 10.000 y h = 0,25, el motor debe sugerir un traslado proactivo de 4 u (40 < 1.363,6) con TRASLADO_EXCESO_PROACTIVO (GD-61).
- **Fuentes:** [ESP Motor] (traslados solo con exceso real); [EXP §6.7]; [EXP §6.8]; [EXP §12 brecha 25]; [PMC §5.3].
- **Relacionados:** entidad `ruta_traslado` (02); claves `p_perdida_*`, `costo_mantener_anual`; GD-38, GD-61.

---

### 3.13 Ajustes manuales y reglas recurrentes (cálculo)

**En simple.** La pyme puede corregir una sugerencia con tres frases, igual que en el prototipo: "N unidades más, una sola vez", "que nunca haya menos de N" y "que siempre alcance para N días". El motor no cambia su propio número: calcula aparte cuánto agrega cada ajuste, todos los días, con el stock y lo que viene. Las pantallas, los motivos y el ciclo de vida de los ajustes son de 04.

**Fórmula** (al final de cada corrida exitosa, para cada producto × sucursal con ajustes vigentes, en orden de creación). Es la única fuente de esta aritmética: 04 la cita (RF-SUG-011, RF-SUG-014) y no la repite.
```
base_k = sugerido del motor + Σ aportes de los ajustes anteriores del mismo par (aportes sin redondear)      [u]
modo unidades (N):        aporte_k = N                         (N puede ser negativo: "N unidades menos")
modo nivel_objetivo (N):  aporte_k = máx(0, N − IP − base_k)
modo dias_cobertura (N):  aporte_k = máx(0, techo(DD × N) − IP − base_k);   con DD = 0: aporte_k = 0 y bandera AJUSTE_SIN_DEMANDA
cantidad_resultante_k = redondeo con u = 0 (RF-MOT-101) de máx(0, base_k + aporte_k)                         [u]
Q del par = cantidad_resultante del último ajuste vigente
          = redondeo con u = 0 de máx(0, sugerido + Σ_k aporte_k)    (un solo redondeo, sobre el total; piso 0)   [u]
```
**Reglas recurrentes** (RF-MOT-121): una regla activa se ejecuta en la corrida con proxima_ejecucion ≤ D ≤ fecha_fin.
```
proxima_ejecucion_nueva = proxima_ejecucion + n × cada_dias_corridos días corridos, con n el menor entero ≥ 1 que la deja > D
si D > fecha_fin: la regla queda activa = falso y no se ejecuta
```
Ejemplo: `proxima_ejecucion` = 01-11-2026, `cada_dias_corridos` = 7 y D = 20-11-2026 → la nueva es el 22-11-2026, no el 08-11-2026.

#### RF-MOT-120 · Recálculo diario de los ajustes manuales

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada corrida recalcula lo que aporta cada ajuste vigente con los datos del día, para que lo que ya viene en camino no se vuelva a pedir. El resultado del motor no cambia.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando una corrida termina con éxito, el motor debe calcular `cantidad_resultante` de cada `ajuste_manual` vigente con la fórmula de §3.13 y guardarla en el ajuste, sin modificar `resultado_motor.sugerido`.
  2. **CA2 (ubicuo).** Con DD = 0,8, IP = 7 (stock 5, tránsito 2, comprometido 0) y sugerido 3, el motor debe dar 10 para "7 unidades más", 5 para "nunca menos de 12" (aporte 2) y 17 para "alcance para 30 días" (nivel 24, aporte 14), igual que el prototipo; con dos ajustes "nunca menos de 12" en el mismo par, aportes 2 y 0 y Q = 5; con "5 unidades menos", Q = 0 (piso 0) (GD-43).
  3. **CA3 (ubicuo).** El motor debe usar la posición completa IP (con el comprometido), no solo stock más tránsito.
  4. **CA4 (ubicuo).** La explicación del producto debe mostrar cada ajuste con su aporte y su motivo: "Ajuste manual: +{aporte} ({motivo})", o "Ajuste manual activo, hoy no agrega nada: ya está cubierto".
  5. **CA5 (por evento).** Cuando una persona crea o cambia un ajuste (04), Abasto debe calcular en ese momento su `aporte` y su `cantidad_resultante` con la misma fórmula y los datos de la corrida vigente, sin esperar otra corrida. Para eso `packages/engine` expone el cálculo de §3.13 (base acumulada, redondeo con u = 0 y piso 0) como una función reutilizable que usan el motor y la API (04 RF-SUG-011.CA4).
- **Fuentes:** [PMC §3.6] (sugerencias manuales y reglas de tres tipos); [A:services/modelo_negocio.md:143-148]; [A:services/detalle_sugerencia_service.py:19-27]; 00 §4.8.
- **Relacionados:** entidad `ajuste_manual` (04); GD-43.

#### RF-MOT-121 · Aplicación de las reglas recurrentes

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una regla recurrente crea o refresca sus ajustes en cada corrida que le toca, para uno o varios productos, hasta su fecha de término.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando una corrida termina con éxito, el motor debe tomar cada `regla_recurrente` activa con `proxima_ejecucion` ≤ D ≤ `fecha_fin`, evaluar sus filtros (si es de grupo) con los datos de la corrida, entregar a 04 los productos × sucursales que calzan para que cree los ajustes de esa ejecución (RF-SUG-014.CA1), calcular el aporte de cada uno con la fórmula de §3.13 y fijar `proxima_ejecucion` con la regla de §3.13.
  2. **CA2 (ubicuo).** Un producto que hoy no calza con los filtros de una regla de grupo no debe recibir ajuste de esa regla.
  3. **CA3 (ubicuo).** Las reglas, sus estados y sus pantallas los define 04; este requisito define solo el cálculo.
  4. **CA4 (por evento).** Cuando la `fecha_datos` de una corrida exitosa es posterior a la `fecha_fin` de una regla, el motor no debe ejecutarla y la regla debe quedar con `activa` = falso (RF-SUG-014.CA5).
  5. **CA5 (ubicuo).** Con `proxima_ejecucion` = 01-11-2026, `cada_dias_corridos` = 7 y D = 20-11-2026, la nueva `proxima_ejecucion` debe ser el 22-11-2026 (GD-55).
- **Fuentes:** [PMC §3.6]; [A:services/modelo_negocio.md:143-155]; RF-SUG-014 (flujo de 04).
- **Relacionados:** entidades `regla_recurrente`, `ajuste_manual` (04); GD-55.

---

### 3.14 Semáforo de confianza

**En simple.** Cada producto × sucursal lleva un color que dice qué tan firme es su número. Verde: datos suficientes. Amarillo: falta algo y se usaron valores por defecto. Rojo: hay un problema que hay que arreglar y la sugerencia es solo referencial.

#### RF-MOT-125 · Semáforo de confianza por producto × sucursal

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el semáforo resume la historia, los quiebres, el plazo y la unidad de medida. En rojo, la sugerencia sale referencial (Paso 0).
- **Regla.**
  ```
  Verde:    historia_meses ≥ semaforo_verde_historia_meses (12)
            y N_CEN / (N_NC + N_CEN) en W < semaforo_verde_quiebre_max_fraccion (0,30)
            y fuente del plazo medida (n ≥ plazo_min_recepciones)
            y unidad validada
  Rojo:     historia_meses < semaforo_rojo_historia_meses (3) sin ser nuevo
            o unidad dudosa
            o F < 0 por más de semaforo_rojo_negativo_dias_habiles (7) días hábiles seguidos
            o la foto de stock de la sucursal para D quedó en cuarentena
  Amarillo: el resto
  Unidad dudosa   = producto.estado_unidad = dudosa (la detecta 02 con sus señales MARGEN_IMPLICITO, DECIMALES,
                    OC_NO_MULTIPLO y DESCRIPCION_EMPAQUE, RF-DAT-015; el motor no tiene reglas propias de unidad)
  Unidad validada = producto.estado_unidad = sin_alertas o confirmada (RF-DAT-015.CA8)
  ```
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe calcular `semaforo` (`verde`, `amarillo`, `rojo`) con la regla anterior y guardar la lista de condiciones que no se cumplen.
  2. **CA2 (ubicuo).** El motor debe dar: 14 meses, 10% de días en quiebre, plazo medido con n = 5 y unidad sin dudas → verde; lo mismo con plazo por defecto → amarillo; stock negativo 8 días hábiles seguidos → rojo; 2 meses de historia sin ser nuevo → rojo; producto con `estado_unidad` = `dudosa` por la señal `MARGEN_IMPLICITO` (precio 1.200 con costo 14.400 por unidad) → rojo con UNIDAD_DUDOSA (GD-28).
  3. **CA3 (por evento).** Cuando 02 marca la unidad del producto como `confirmada` (RF-DAT-015.CA6), el motor debe dejar de tratarla como dudosa desde la corrida siguiente.
  4. **CA4 (ubicuo).** En amarillo, la explicación debe decir qué falta: "Uso un plazo por defecto", "Tienes pocos meses de historia" o "Hubo muchos días sin stock".
  5. **CA5 (ubicuo).** Un producto nuevo no debe quedar rojo por historia corta (RF-MOT-081.CA2).
- **Fuentes:** [ESP Motor] (semáforo de confianza); [EXP §9.1]; [EXP §9.3]; [EXP §9.5]; [EXP §9.16]; RF-DAT-015 (02 detecta y confirma la unidad).
- **Relacionados:** claves `semaforo_*`; campos `producto.estado_unidad` y `producto.senales_unidad` (02); RF-MOT-081; GD-28.

---

### 3.15 Resultado, motivos, banderas y explicación

**En simple.** Por cada producto y sucursal el motor entrega su número, el porqué en palabras, las alertas y los números intermedios. 04 los muestra en pantalla y Abastin los usa en el chat, sin rehacer ninguna cuenta.

#### RF-MOT-130 · Contrato de resultado por producto × sucursal × corrida (C2)

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada fila de `resultado_motor` trae los campos mínimos de C2 (00 §10.2) más los que agrega este capítulo, para que 04 y 05 nunca tengan que recalcular.
- **Campos.** Los de C2: `dd`, `sigma_mensual`, `plazo_dias_habiles`, `fuente_plazo`, `revision_dias_habiles`, `stock_fisico`, `comprometido`, `transito`, `posicion_inventario`, `es_ya_en_borrador`, `clase_frecuencia`, `clase_valor`, `patron_demanda`, `es_critico`, `semaforo`, `paso_arbol`, `modo`, `variante`, `origen_politica`, `csl_objetivo`, `factor_seguridad`, `stock_seguridad`, `punto_pedido`, `nivel_objetivo`, `quiebres_esperados_anio`, `sugerido`, `sugerido_unidades_compra`, `redondeo_aplicado`, `fuente_abastecimiento`, `motivos[]`, `banderas[]`, `explicacion`. Los que agrega 03: `proveedor_id`, `espera_dias_habiles`, `proximo_dia_pedido`, `intervalo_proteccion_dias_habiles`, `lambda_intervalo`, `distribucion`, `csl_logrado`, `fill_rate_estimado`, `csl_economico`, `q_bruta`, `lote_minimo`, `necesidad_red`, `cantidad_traslado_entrante`, `cantidad_relleno`, `cantidad_en_borrador`, `es_referencial`, `pasos_modificadores[]`, `estado_producto` (`clasificado`, `nuevo`, `sin_movimiento`, `estacional_en_ventana`, `estacional_fuera_de_ventana`), `historia_meses`, `dias_para_agotar`, `cobertura_dias_habiles` (IP / DD), `stock_muerto_clp`, `costo_unitario_clp`, `monto_sugerido_clp`, `n_recepciones_plazo`, `clase_frecuencia_red`, `clase_valor_sucursal`, `dd_temporada`, `politica_asignada_id` (política de donde sale el modo, nula si viene del árbol), `unidad_compra` y `factor_compra` (del `producto_proveedor` del proveedor usado), `transito_a_tiempo` (T_L: tránsito que llega dentro del plazo, base de Cob_L de 04 §3.0), `semaforo_motivos[]` (motivos del color, RF-MOT-125), `es_riesgo_quiebre` (DD > 0, modo distinto de `contra_pedido` y `no_comprar`, y Cob_L < L; regla de 04 RF-SUG-002.CA3), `exceso` [u] (= máx(0, IP − (S + máx(MOQ, múltiplo))), con 1 u si no hay MOQ ni múltiplo; calculado sobre IP, 00 §4.3 y 04 RF-IND-005.CA1) y `monto_exceso_clp` (`exceso` × costo vigente).
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe escribir una fila por producto × sucursal × corrida con todos los campos anteriores; un campo que no aplica debe quedar nulo y la explicación debe decir por qué.
  2. **CA2 (ubicuo).** El campo `costo_unitario_clp` de la fila debe ser el costo vigente v (§3.0, RF-DAT-016.CA1) y `monto_sugerido_clp` debe ser `sugerido` × ese costo, sin IVA; el costo de compra al proveedor de una línea de OC lo fija 04.
  3. **CA3 (ubicuo).** Las filas de una corrida no deben cambiar después de guardadas; un nuevo cálculo es una nueva corrida.
  4. **CA4 (ubicuo).** La API debe entregar a un Encargado de sucursal solo las filas de sus sucursales (C7); la fila de la bodega central solo si la central es una de sus sucursales.
  5. **CA5 (ubicuo).** El motor debe guardar `clasificacion` (por mes), `plazo_medido` (por corrida) y `resultado_traslado` (por corrida) con el mismo `corrida_id`.
- **Fuentes:** 00 §10.2 (C2); [PMC §8.1]; [A:canal_digital/reposicion.py:48-62].
- **Relacionados:** entidades `resultado_motor`, `resultado_traslado`, `clasificacion`, `plazo_medido`.

#### RF-MOT-131 · Catálogo de motivos

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada fila lleva un motivo principal (el primero de `motivos[]`) que explica por qué el sugerido es ese, y motivos de ajuste que dicen qué lo modificó. Se reutilizan los códigos del motor secundario cuando el significado es el mismo.

| Código | Tipo | Cuándo | Texto para el usuario |
|---|---|---|---|
| FORMULA_PIDE | Principal | Modo periódico o mínimo-máximo con q > 0 | "Te falta para llegar a tu nivel objetivo." |
| FORMULA_CUBIERTO | Principal | Modo periódico o mínimo-máximo con q = 0 | "Lo que tienes y lo que viene alcanza hasta el próximo pedido." |
| CONTRA_PEDIDO | Principal | Modo contra pedido | "Se compra solo cuando un cliente lo pide." |
| MINIMO_FIJO_PIDE | Principal | Mínimo fijo con IP < M | "Bajaste de tu mínimo de {M}." |
| MINIMO_FIJO_CUBIERTO | Principal | Mínimo fijo con IP ≥ M | "Tienes tu mínimo de {M}." |
| NUEVO_MINIMO_PROVISIONAL | Principal | Paso 2 | "Producto nuevo: mínimo provisional hasta tener historia." |
| NO_COMPRAR_CICLO_VIDA | Principal | Paso 1 | "Lo marcaste como {estado}." |
| NO_COMPRAR_KIT | Principal | Paso 1, kit virtual | "Es un kit que se arma al vender: compra sus componentes." |
| NO_COMPRAR_SIN_MOVIMIENTO | Principal | Paso 4 | "No se vende hace {DUV} días." |
| NO_COMPRAR_POLITICA | Principal | Política asignada `no_comprar` | "Decidiste no comprarlo: {motivo}." |
| ESTACIONAL_FUERA_DE_TEMPORADA | Principal | Paso 3 fuera de la ventana | "Está fuera de temporada." |
| VIA_CENTRAL | Principal | Sucursal abastecida vía central sin stock local (regla b de RF-MOT-111) | "Lo tienes en la bodega central: te lo mandan cuando un cliente lo pide." |
| ESPERAR_MOQ | Principal | 0 < Q_bruta < MOQ e IP > s_ref | "Te falta menos que el mínimo del proveedor y todavía no lo necesitas: espera." |
| ESPERAR_MONTO_MINIMO | Principal | Paso 13 sin alcanzar el mínimo y sin riesgo | "No llegas al mínimo del proveedor y puedes esperar al {o2}." |
| MONTO_MINIMO_NO_ALCANZADO | Principal | Paso 13 sin alcanzar el mínimo y con riesgo | "No llegas al mínimo: paga el flete o espera, cada opción con su costo." |
| ERROR_CALCULO | Principal | Fila aislada por error (RF-MOT-001.CA7) | "No pudimos calcular este producto hoy; ya le avisamos al equipo." |
| LOTE_MINIMO | Ajuste | Paso 9 | "Pides solo cuando bajas de {s}, porque el mínimo del proveedor cubre {C_Q} días." |
| PLAZO_LARGO | Ajuste | Paso 14 | "Plazo largo: pides por ciclo de embarque." |
| PISO_APLICADO | Ajuste | Paso 11 con piso | "Nunca baja de tu mínimo de exhibición de {P}." |
| CRITICO_PISO | Ajuste | Paso 11 con crítico | "Es crítico: siempre al menos {P}." |
| COMPRA_ESCALON | Ajuste | Fila central con compra por escalón | "La central compra por toda la red." |
| REPARTO_CENTRAL | Ajuste | Reparto desde la central | "Te tocan {x} desde la central." |
| TRASLADO_EXCESO_REACTIVO | Ajuste | Traslado por riesgo de quiebre | "Trae {q} desde {origen} antes de comprar." |
| TRASLADO_EXCESO_PROACTIVO | Ajuste | Traslado para mover exceso | "A {origen} le sobran: trae {q} en vez de comprar." |
| RELLENO_MONTO_MINIMO | Ajuste | Línea propuesta para completar el mínimo | "Puedes adelantar {Δ} para llegar al mínimo." |
| POLITICA_ASIGNADA | Ajuste | El modo viene de una política de la pyme | "Sigue tu regla para {alcance}." |

- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Toda fila debe tener exactamente un motivo principal del catálogo como primer elemento de `motivos[]`, y cero o más motivos de ajuste después.
  2. **CA2 (ubicuo).** Abasto debe mostrar el texto del motivo con sus valores, nunca solo el código.
  3. **CA3 (ubicuo).** `resultado_traslado.motivo` debe ser REPARTO_CENTRAL, TRASLADO_EXCESO_REACTIVO o TRASLADO_EXCESO_PROACTIVO.
- **Fuentes:** [ESP Motor] (motivos del motor secundario); [A:canal_digital/reposicion.py:48-55]; 00 §3.1 (motivos en mayúsculas).

#### RF-MOT-132 · Catálogo de banderas

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** las banderas avisan de un dato faltante, un valor por defecto o un riesgo. No cambian el número por sí solas: dicen cuánto confiar en él o qué revisar.

| Código | Cuándo | Texto para el usuario |
|---|---|---|
| REFERENCIAL | Semáforo rojo (Paso 0) | "Número referencial: confírmalo antes de pedir." |
| STOCK_NEGATIVO | F < 0 | "Tu sistema muestra stock negativo: lo tomo como 0." |
| COMPROMETIDO_SIN_DATO | Sin dato de comprometido | "No sé cuánto tienes vendido por entregar: uso 0." |
| DATOS_ANTIGUOS | Foto o comprometido con más antigüedad que el aviso | "Los datos de esta sucursal son del {fecha}." |
| CARGA_EN_CUARENTENA | Foto de D en cuarentena | "La carga de hoy quedó en revisión." |
| CALENDARIO_INCOMPLETO | Faltan feriados del año | "Faltan los feriados de {año}." |
| DOCUMENTO_SIN_MAPEO | Tipo de documento sin efecto asignado | "Hay documentos {tipo} sin clasificar: los conté como venta." |
| MINIMO_POR_DEFECTO | MOQ nulo | "No sé el mínimo de compra: uso {m}." |
| MULTIPLO_POR_DEFECTO | Múltiplo nulo | "No sé la caja: uso {m}." |
| FACTOR_POR_DEFECTO | Factor nulo | "No sé cuántas unidades trae la unidad de compra: uso 1." |
| UNIDAD_DUDOSA | `producto.estado_unidad` = `dudosa` (02) | "Revisa la unidad: {señales en palabras}." |
| MULTIPLO_AJUSTADO | El múltiplo no calza con el factor (RF-MOT-100.CA2) | "La caja de {m} no calza con la unidad de compra de {f}: uso {m ajustado}." |
| SIN_PROVEEDOR | Sin proveedor principal | "Este producto no tiene proveedor asignado." |
| COSTO_SIN_DATO | Sin costo vigente | "No tengo el costo de este producto." |
| MARGEN_SIN_DATO | Sin precio de venta en el Paso 5 | "No tengo el precio de venta: supuse que conviene tener 1." |
| HISTORIA_CORTA | 3 a 11 meses de historia | "Solo hay {n} meses de historia." |
| MUESTRA_INSUFICIENTE | σ con menos de 2 meses | "Muy pocos meses para medir la variación." |
| CENSURA_ALTA | No se pudo reconstruir la censura | "Hubo demasiados días sin stock para saber cuánto se habría vendido." |
| WINSOR_SIN_BASE | Menos de 4 meses con venta para recortar atípicos | "Pocos meses con venta: no recorté meses atípicos." |
| PLAZO_DECLARADO | Fuente declarado | "Uso el plazo que declaraste." |
| PLAZO_POR_DEFECTO | Fuente defecto | "Uso un plazo por defecto de {L} días hábiles." |
| RUTA_POR_DEFECTO | Ruta central → sucursal sin datos | "Uso un traslado por defecto de {L} días hábiles." |
| CICLO_EMBARQUE_SIN_DATO | Paso 14 sin ciclo de embarque (`cada_dias_habiles`) | "Dime cada cuánto embarcas o cada cuánto le pides a {proveedor}." |
| PROVEEDOR_PLAZO_MAYOR | RF-MOT-054 | "{Proveedor} demora {L} días hábiles; declaraste {Ld}." |
| OC_ATRASADA | Tránsito con línea atrasada | "La OC {número} está atrasada; la sigo contando." |
| YA_EN_BORRADOR | Producto en OC no enviada | "Ya está en la OC {número}, que aún no envías." |
| RECEPCION_INFERIDA_PENDIENTE | Propuesta de recepción pendiente | "Parece que llegó la OC {número}: confírmalo." |
| STOCK_SUBIO_SIN_OC | Salto de stock sin OC abierta | "El stock subió sin una OC registrada." |
| MOQ_EXCESIVO | Paso 9 con C_Q > 90 | "El mínimo del proveedor cubre {C_Q} días: te deja ${costo} parados al año." |
| COBERTURA_EXCESIVA | Piso o mínimo fijo > 90 días | "Este mínimo cubre {días} días hábiles de venta." |
| PISO_POR_REVISAR | `revisar_en` vencido | "Toca revisar este mínimo." |
| QUIEBRE_ANTES_DE_ETA | Paso 14 | "Te quedarías sin stock antes de que llegue el embarque." |
| REPARTO_INSUFICIENTE | Reparto menor a la necesidad | "La central no alcanza para todas las sucursales." |
| VENTA_ESPECIAL_CANDIDATA | Propuesta de venta especial | "Hay una venta que parece excepcional: confírmalo." |
| ESTACIONAL_CANDIDATO | Propuesta de estacional | "Parece un producto de temporada: confírmalo." |
| ESTACIONAL_NO_VALIDADO | Declarado y no validado | "Lo marcaste de temporada, pero las ventas no lo muestran." |
| REEMPLAZO_CANDIDATO | Propuesta de reemplazo | "Parece que reemplazó a otro código: confírmalo." |
| REEMPLAZO_CICLO | Equivalencias en ciclo | "Los reemplazos de este código forman un ciclo." |
| CLASE_EN_OBSERVACION | Candidata distinta de la aplicada, o clase F-D provisional sin meses confiables (RF-MOT-040) | "Su clase podría cambiar a {candidata} si se repite el próximo mes." o "Todavía no hay meses confiables para clasificarlo: lo trato como de venta poco frecuente." |
| NUEVO_SIN_REFERENCIA | Paso 2 sin venta esperada ni análogos | "Dime cuánto esperas vender de este producto." |
| FRACCIONABLE_NORMAL | Producto con decimales y λ < 10 | "Se vende por medida: uso la fórmula normal." |
| AJUSTE_SIN_DEMANDA | Ajuste por días sin DD | "Sin venta no puedo pasar días a unidades." |
| ERROR_CALCULO | Fila aislada por error | (ver motivo) |

**Banderas de línea de OC.** Las escribe 04 en `orden_compra_linea.banderas` (04 §5.6) y se nombran aquí para que el catálogo sea uno solo. 04 usa también `COSTO_SIN_DATO` y `REFERENCIAL` de la tabla anterior.

| Código | Cuándo | Texto para el usuario |
|---|---|---|
| SIN_CONDICIONES_PROVEEDOR | La línea es de un producto sin `producto_proveedor` con ese proveedor | "No tengo las condiciones de compra de este producto con {proveedor}: uso 1 unidad por unidad de compra." |
| EXCEPCION_PROVEEDOR | La cantidad queda fuera de MOQ o múltiplo con la excepción escrita del proveedor (04 RF-COM-003.CA4) | "El proveedor aceptó esta cantidad: {excepcion_texto}." |

- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe marcar cada bandera exactamente cuando se cumple su condición, y `banderas[]` debe quedar ordenada como en esta tabla.
  2. **CA2 (ubicuo).** Abasto debe mostrar el texto de cada bandera con sus valores y permitir filtrar sugerencias por bandera (04).
  3. **CA3 (ubicuo).** Un código nuevo de motivo o bandera solo puede agregarse en este catálogo.
- **Fuentes:** [ESP Motor] (banderas del motor secundario); [A:canal_digital/reposicion.py:57-62]; [EXP §2.10]; 00 §4.8.

#### RF-MOT-133 · Explicación paso a paso (C3)

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada número se explica con los datos de la pyme, en el formato del motor secundario: qué se hizo, con qué fórmula, con qué números y qué dio. El texto se genera desde los intermedios guardados, nunca recalculando: si el texto y la tabla no calzan, el error está en el cálculo.
- **Estructura.** `explicacion` es una lista ordenada de pasos `{codigo_paso, titulo, formula, plantilla, valores{}, texto}`. Pasos y plantillas:

| codigo_paso | Cuándo | Plantilla del texto |
|---|---|---|
| DATOS | Siempre | "Datos: {historia_meses} meses de historia; {pct_quiebre} de días sin stock en los últimos {W} días hábiles. Confianza: {semaforo}{: falta {lista}}." |
| DEMANDA | Si hay demanda | "Venta de los últimos {n} meses cerrados: {serie}. {En {n_cen} días no tuviste stock: sumé {u_rec} unidades ({tasa} por día × {c}).} {Saqué {u_esp} unidades de ventas especiales que confirmaste.} {El mes {mes} ({x}) se recortó a {tope} por ser atípico.} Promedio: {DD} por día hábil ({D̄} al mes)." |
| VARIABILIDAD | Si hay σ | "La venta mensual varía ± {σ_m} unidades (últimos {n} meses sin quiebres largos)." |
| CLASES | Siempre | "Se vendió en {m6} de los últimos 6 meses (frecuencia {F}). Por valor está en {V}. {Patrón en palabras}.{ Lo marcaste como crítico.}" |
| PLAZO | Si hay proveedor | "{Proveedor} demora {L} días hábiles ({fuente en palabras}).{ Varía ± {σ_L}.}" |
| REVISION | Modo periódico | "Tu próximo día de pedido a {proveedor} es el {o1}; el siguiente, el {o2}. Este pedido tiene que durar {PI} días hábiles ({E} de espera + {R} hasta el siguiente pedido + {L} de plazo)." |
| POLITICA | Siempre | La plantilla del Paso que decidió (RF-MOT-081 a RF-MOT-089), más la de origen de RF-MOT-075.CA5 |
| SERVICIO | Modo periódico o mín-máx | Plantilla de RF-MOT-064.CA3 |
| NIVELES | Si hay niveles | Normal: "En {PI} días hábiles vendes en promedio {λ}; el colchón es {k} × {σ_PI} = {SS}. Nivel objetivo: {S}." Poisson: plantilla de RF-MOT-063.CA6. Con punto de pedido: "Pides cuando bajes de {s}, hasta {S}." |
| POSICION | Siempre | "Tienes {F} en bodega{ (tu sistema muestra {F_real}, lo tomo como 0)}, {T} en camino y {C} vendido por entregar: posición {IP}." |
| CANTIDAD | Siempre | "{S} − {IP} = {Q_bruta} unidades." o "No pides: {motivo principal}." |
| REDONDEO | Si q > 0 | Plantilla de RF-MOT-100.CA3 |
| RED | Con red | Plantillas de RF-MOT-111.CA6, RF-MOT-113.CA4, RF-MOT-114.CA5 o RF-MOT-115.CA6 |
| MONTO_MINIMO | Paso 13 | Plantillas de RF-MOT-105.CA5 |
| AJUSTES | Con ajustes | Plantilla de RF-MOT-120.CA4 |
| BANDERAS | Con banderas | "Ojo: {textos de las banderas}." |

- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe generar `explicacion` con los pasos que aplican, en el orden de la tabla, cada uno con `valores` y `texto` armados solo desde campos ya guardados de la fila.
  2. **CA2 (ubicuo).** Todo número del texto debe ir con su unidad (unidades, días hábiles, $) en formato es-CL (miles con punto, decimales con coma), en tuteo y sin jerga; un término técnico se explica la primera vez con palabras simples (00 §3.7).
  3. **CA3 (ubicuo).** 04 y Abastin deben mostrar el `texto` sin reescribir sus números; Abastin puede agregar contexto en sus palabras, pero no números nuevos (00 §10.2, C3).
  4. **CA4 (ubicuo).** Una prueba automática debe recalcular cada valor citado en `valores` desde los campos de la fila y fallar si alguno no coincide (RNF-MOT-004).
  5. **CA5 (ubicuo).** Ningún texto debe prometer un porcentaje de ahorro (00 §3.7).
- **Fuentes:** [ESP Producto] (explicando cada número); [ESP Motor] (explicación paso a paso); [PMC §8.2]; [A:canal_digital/paso_a_paso.py:1-7, 70-87].
- **Relacionados:** C3; RNF-MOT-004.

---

### 3.16 Configuración versionada

**En simple.** Todos los parámetros del motor de una empresa viven en una configuración con versiones. Cada cambio crea una versión nueva con su motivo, se valida contra un rango, se prueba con una vista previa y queda en la auditoría. Se puede volver a una versión anterior copiándola.

**Parámetros de la empresa y sus rangos** (nivel E de 00 §8 salvo que se indique; los valores por defecto son los de 00 §8; los rangos marcados [P] vienen de la pantalla de configuración del prototipo [A:services/config_modelo_service.py:42-54] y el resto son [PROPUESTA]):

| Grupo | Clave | Por defecto | Rango |
|---|---|---|---|
| Tiempo | `calendario_dias_semana_defecto` (E, Su) | lunes a viernes | cualquier conjunto no vacío de días |
| Tiempo | `revision_defecto_dias_habiles` (E, Pv) | 5 | 1 a 60 [P] |
| Tiempo | `plazo_defecto_dias_habiles` | 10 | 1 a 260 |
| Tiempo | `plazo_largo_min_dias_habiles` | 60 | 20 a 260 |
| Tiempo | `plazo_traslado_defecto_dias_habiles` (Su) | 1 | 0 a 30 [P] |
| Tiempo | `ciclo_despacho_defecto_dias_habiles` (Su) | 5 | 1 a 60 [P] |
| Demanda | `ventana_media_ab_meses`, `ventana_sigma_meses`, `ventana_cd_meses` | 6, 12, 12 | 3 a 12; 6 a 24; 6 a 24 |
| Demanda | `winsor_k` | 3 | 0,5 a 6 [P] |
| Demanda | `winsor_escala_mad` | 1,4826 | fija (no editable) |
| Demanda | `winsor_min_meses_con_venta` | 4 | 3 a 12 |
| Demanda | `censura_factor_c` | 0,5 | 0 a 1 |
| Demanda | `censura_ventana_dias_habiles` | 120 | 60 a 240 |
| Demanda | `censura_ventana_max_dias_habiles` (nueva) | 240 | 120 a 480, y ≥ la anterior |
| Demanda | `censura_max_fraccion_ventana` | 0,5 | 0,3 a 0,9 |
| Demanda | `dias_minimos_con_stock` | 20 | 10 a 120 |
| Demanda | `mes_censurado_fraccion_quiebre` | 0,70 | 0,5 a 1 |
| Demanda | `venta_especial_multiplo_pronostico`, `venta_especial_cliente_fraccion` | 3; 0,5 | 2 a 10; 0,3 a 0,9 |
| Demanda | `estacional_ic_min`, `estacional_factor_min`, `estacional_factor_max` | 0,6; 0,7; 1,3 | 0,4 a 0,9; 0,5 a 1; 1 a 2 |
| Demanda | `estacional_meses_temporada` (nueva) | 4 | 2 a 6 |
| Demanda | `estacional_venta_min_dias_habiles` (nueva) | 10 | 0 a 60 |
| Segmentación | `frecuencia_umbrales` (a_m6, b_m6, c_m6, c_m3, c_m12), regla por intervalos de RF-MOT-040 | 5, 4, 3, 2, 6 | a, b y c entre 1 y 6 con a > b > c ≥ 1; c_m3 0 a 3; c_m12 0 a 12 [P] |
| Segmentación | `valor_criterio` | `costo` | `costo`, `margen`, `lineas`, `piezas` |
| Segmentación | `valor_corte_a`, `valor_corte_b` | 0,80; 0,95 | 0,50 a 0,95; mayor que el corte A y ≤ 0,99 |
| Segmentación | `adi_corte`, `cv2_corte` | 1,32; 0,49 | 1 a 2; 0,2 a 1 |
| Segmentación | `venta_escasa_meses_min` | 4 | 2 a 8 |
| Segmentación | `grumoso_cliente_max_fraccion` | 0,5 | 0,3 a 0,9 |
| Segmentación | `histeresis_meses` | 2 | 1 a 6 |
| Segmentación | `producto_nuevo_meses` | 3 | 1 a 12 |
| Segmentación | `sin_movimiento_dias_corridos` | 180 | 60 a 720 |
| Segmentación | `nuevo_analogos_min`, `nuevo_analogos_max`, `nuevo_credibilidad_k` (nuevas) | 3; 6; 3 | 1 a 6; mínimo a 12; 1 a 12 |
| Segmentación | `reemplazo_meses_sin_venta`, `reemplazo_volumen_min_fraccion` (nuevas) | 2; 0,5 | 1 a 6; 0,2 a 1 |
| Plazo | `plazo_min_recepciones` | 3 | 1 a 20 |
| Plazo | `sigma_plazo_min_recepciones` | 10 | 5 a 50 |
| Plazo | `plazo_atipico_k` (nueva) | 3 | 2 a 6 |
| Plazo | `plazo_ventana_meses` (nueva) | 24 | 6 a 36 |
| Servicio | Tabla de CSL por segmento (E, Po) | 00 §8.2 | cada celda 0,50 a 0,995 |
| Servicio | `poisson_lambda_max` | 10 | 5 a 30 |
| Servicio | `costo_mantener_anual` | 0,25 | 0,05 a 0,60 |
| Servicio | `csl_economico_min`, `csl_economico_max` | 0,80; 0,99 | 0,50 a 0,95; mayor que el mínimo y ≤ 0,995 |
| Servicio | `cliente_ante_quiebre` (nueva) | `sustituto` | `espera`, `sustituto`, `se_va` |
| Servicio | `p_perdida_se_va`, `p_perdida_sustituto`, `p_perdida_espera` | 1; 0,5; 0,1 | 0 a 1 |
| Servicio | `contra_pedido_costo_extra_clp` (nueva) | 0 | 0 a 1.000.000 |
| Servicio (uso en 04) | `factor_perdida_bajo`, `factor_perdida_alto` (00 §8.5; dueño 04) | los que fije 04 | 0 a 1, con bajo ≤ alto; RF-MOT-143 los propone desde OB14 |
| Cantidades | `lote_cobertura_dias_habiles` | 5 | 1 a 60 |
| Cantidades | `redondeo_umbral_b` | 0,25 | 0 a 0,5 |
| Cantidades | `alerta_cobertura_max_dias_habiles` | 90 | 20 a 260 |
| Cantidades | `relleno_tope_cobertura` (número de R en L + n × R) | 2 | 1 a 4 |
| Cantidades | `relleno_vida_util_max_fraccion` (nueva) | 0,5 | 0,1 a 1 |
| Cantidades | `minimo_fijo_revision_dias_corridos` (Po), `grumoso_revision_meses` (Po) | 90; 3 | 30 a 365; 1 a 12 |
| Red | `traslado_espera_cliente_horas` | 48 | 0 a 72 |
| Semáforo | `semaforo_verde_historia_meses`, `semaforo_verde_quiebre_max_fraccion` | 12; 0,30 | 6 a 24; 0,1 a 0,6 |
| Semáforo | `semaforo_rojo_historia_meses`, `semaforo_rojo_negativo_dias_habiles` | 3; 7 | 1 a 6; 1 a 30 |
| Compras (uso en 03) | `oc_gracia_min_dias_habiles`, `oc_gracia_fraccion_plazo`, `oc_tolerancia_cierre_fraccion` | 3; 0,2; 0,05 | 0 a 20; 0 a 1; 0 a 0,2 |
| Plataforma (P) | `dias_habiles_mes_aprox` | 22 | 15 a 31 [P] |
| Plataforma (P) | `motor_reintentos_max` | 3 | 0 a 5 |
| Plataforma (P) | `motor_error_filas_max_fraccion` (nueva) | 0,01 | 0 a 0,1 |

#### RF-MOT-140 · Configuración versionada con rangos

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** los parámetros del motor de cada empresa son una lista de versiones inmutables. La corrida usa siempre la versión vigente y registra cuál usó.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando la empresa se crea, Abasto debe crear la versión 1 de su `configuracion_motor` con los valores por defecto de la tabla de §3.16 y motivo "valores iniciales".
  2. **CA2 (ubicuo).** Todo cambio de parámetros debe crear una versión nueva con `version` correlativa, `parametros` completos, `motivo` obligatorio, `creado_por` y `vigente_desde`; ninguna versión se modifica después.
  3. **CA3 (no deseado).** Si un valor está fuera de su rango o rompe una regla de coherencia, entonces la API debe rechazar el cambio completo con "El valor de {parámetro} debe estar entre {mínimo} y {máximo}" o el texto de la regla.
  4. **CA4 (por evento).** Cuando un Administrador pide volver a una versión anterior, Abasto debe crear una versión nueva que copia esa versión, con el motivo "vuelta a la versión {n}: {motivo}".
  5. **CA5 (ubicuo).** Cada corrida debe guardar la `configuracion_version` que usó (RF-MOT-001.CA2).
  6. **CA6 (ubicuo).** Quien pasa del plan Gratis al Pago conserva su configuración; los parámetros de red solo se usan donde la función está habilitada.
  7. **CA7 (ubicuo).** Los parámetros de nivel P los cambia solo el super-admin en `configuracion_plataforma` (01).
- **Fuentes:** [ESP Planes] (límites y valores como configuración, sin tocar código; conserva datos y configuración); [PMC §4]; [A:services/config_modelo_service.py:1-6, 113-166].
- **Relacionados:** entidad `configuracion_motor`; 00 §8.

#### RF-MOT-141 · Pantalla de configuración del motor

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Administrador ve y cambia los parámetros del motor agrupados como en la tabla de §3.16, con su valor, su rango, una explicación en palabras simples y el historial de versiones.
- **Contenido y acciones.** Grupos plegables (Tiempo, Demanda, Segmentación, Plazo, Servicio, Cantidades, Red, Semáforo). Por parámetro: nombre en palabras ("Cuántos meses miro para el promedio de los productos que se venden seguido"), valor actual, valor por defecto, rango y unidad. La tabla de CSL se muestra como grilla frecuencia × valor con la traducción a quiebres al año para R = 5. Botones: "Probar cambios" (abre la vista previa), "Confirmar" (solo después de la vista previa), "Historial" (lista de versiones con fecha, autor, motivo y diferencias) y "Volver a esta versión". Los parámetros de red se muestran solo donde la función está habilitada.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe permitir editar esta pantalla al Administrador y al super-admin con acceso de soporte de lectura y escritura, mostrarla en modo lectura al Comprador y no mostrarla al Encargado de sucursal.
  2. **CA2 (ubicuo).** Cada parámetro debe mostrar su explicación en palabras simples y su unidad (días hábiles, meses, %, $).
  3. **CA3 (ubicuo).** El historial debe mostrar, para cada versión, qué parámetros cambiaron, de qué valor a qué valor, quién y por qué.
  4. **CA4 (por estado).** Mientras la empresa tenga una corrida exitosa, un cambio que altera el cálculo no debe poder confirmarse sin haber visto su vista previa (RF-MOT-142); sin corrida exitosa (por ejemplo, en el onboarding, RF-MOT-143) la versión se crea con la confirmación y rige desde la primera corrida.
- **Fuentes:** 00 §1.2 (pantallas de configuración del motor: 03); 00 §9.
- **Relacionados:** RF-MOT-140, RF-MOT-142.

#### RF-MOT-142 · Vista previa de un cambio de configuración

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** antes de que un cambio rija, el motor corre el cálculo completo con los parámetros propuestos y lo compara con el resultado vigente. La vista previa nunca se vuelve vigente.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando el Administrador pide "Probar cambios", Abasto debe encolar una corrida `vista_previa` con la foto de entrada de la corrida vigente y los parámetros propuestos (`parametros_vista_previa` de la corrida).
  2. **CA2 (por evento).** Cuando la vista previa termina, Abasto debe mostrar: matriz de cambios de clase por eje, cantidad de productos que cambian de modo, monto sugerido hoy antes y después, Σ S × v antes y después, quiebres esperados al año (suma) antes y después, y los 50 productos con mayor cambio de monto.
  3. **CA3 (por evento).** Cuando el Administrador confirma con motivo, Abasto debe crear la versión nueva (RF-MOT-140) con esos parámetros y encolar una corrida `manual`.
  4. **CA4 (no deseado).** Si los datos aceptados cambian entre la vista previa y la confirmación, entonces Abasto debe avisar "Llegaron datos nuevos desde que probaste: los números de la prueba pueden cambiar" y permitir confirmar o volver a probar.
  5. **CA5 (no deseado).** Si la vista previa falla, entonces Abasto debe mostrar el error y no permitir confirmar ese cambio.
  6. **CA6 (ubicuo).** Una vista previa nunca debe cambiar `empresa.corrida_vigente_id` ni la configuración vigente (00 §6.4).
- **Fuentes:** [ESP Motor] (cortes configurables con vista previa); 00 §4.8 (vista previa); 00 §6.4.
- **Relacionados:** `corrida_motor` (tipo `vista_previa`); GD-51.

---

### 3.17 Onboarding: conversión de respuestas y simulación de opciones

**En simple.** En el onboarding la pyme cuenta qué hace su cliente cuando falta un producto y cuántos quiebres al año acepta. El motor convierte esas respuestas en parámetros con reglas fijas, para que Abastin no invente números. La simulación de opciones compara, con los datos de la propia pyme, cuánto inventario, cuántos pedidos y cuántos quiebres daría cada política, para que Abastin enseñe. (El simulador "¿qué pasa si…?" sobre el último cálculo queda para la etapa 4, RF-MOT-145 en §10.)

**Fórmulas comunes de comparación de la simulación de opciones** (RF-MOT-146; para una política candidata de un producto × sucursal):
```
Q_ciclo = DD × R (rs);  máx(Q_lote; DD × R) (rss);  Q_lote (mín-máx);  máx(1; DD × R) (mínimo fijo)              [u]
SS_eq   = SS (normal);  S − λ (Poisson rs);  s − DD × PI_s (rss y mín-máx);  M − DD × PI (mínimo fijo)             [u]
inventario_promedio = máx(0; SS_eq) + Q_ciclo / 2                [u];   × v  [CLP]      (contra pedido: 0)
pedidos_mes = DD × H̄ / Q_ciclo                                    (contra pedido: pedidos de clientes al mes)
quiebres_anio = (1 − CSL_logrado) × pedidos_mes × 12               (contra pedido: no aplica; cada pedido espera L)
  CSL_logrado del mínimo fijo = P(X_PI ≤ M) con Poisson, o Φ((M − DD × PI) / σ_PI) con la normal
```
Para el modo periódico rs, quiebres_anio = (1 − CSL) × H_año / R, igual que RF-MOT-064.

**Ejemplo** (datos de GD-22, v = 2.000): periódico rs: inventario promedio 27,166 + 7,5 = 34,666 u ($69.333), 4,4 pedidos al mes, 2,64 quiebres al año. Mínimo-máximo: 23,264 + 12 = 35,264 u ($70.528), 2,75 pedidos al mes, 1,65 quiebres al año. Contra pedido: $0 de inventario; cada pedido de cliente espera 10 días hábiles.

#### RF-MOT-143 · Conversión de respuestas del onboarding

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** las respuestas OB14 (qué hace el cliente cuando falta un producto) y OB15 (cuántos quiebres al año acepta la pyme) de 05 se convierten en parámetros del motor con reglas fijas, y el motor entrega los quiebres al año de la configuración vigente para que OB15 los muestre. La función no guarda nada: el resultado se propone y una persona lo confirma.
- **Reglas.**
  ```
  OB14: e = fraccion_espera, s = fraccion_sustituto, v = fraccion_se_va (pasos de 0,1; e + s + v = 1)
    censura_factor_c     = v + p_perdida_sustituto (0,5) × s       (quien espera compra después y no suma: c = 0 si todos esperan, 1 si todos se van)
    cliente_ante_quiebre = la conducta con mayor fracción; empate: sustituto, luego se_va, luego espera
    factor_perdida_bajo  = v;   factor_perdida_alto = v + s
    p_perdida_se_va, p_perdida_sustituto, p_perdida_espera: no cambian (son la pérdida de cada conducta en el Paso 5)
  OB15: N_imp, N_sec = quiebres al año que acepta para un producto importante y para uno secundario
    H_año = H_año del calendario de la empresa (§3.2, con el calendario sin sucursal_id);  R = revision_defecto_dias_habiles (5)
    CSL_N = 1 − N × R / H_año, redondeado a 4 decimales            (inverso de quiebres al año = (1 − CSL) × H_año / R, §3.7)
    Grupo importante: celdas F-A y F-B × V-A y V-B;  celda de referencia F-A × V-A
    Grupo secundario: las demás celdas de frecuencia × valor (F-A y F-B × V-C; F-C/F-D × V-A, V-B y V-C);  referencia F-C/F-D × V-C
    En cada grupo con respuesta: Δ = CSL_N − CSL vigente de la referencia; cada celda del grupo pasa a celda + Δ,
      acotada a [csl_economico_min (0,80); csl_economico_max (0,99)] y redondeada a 4 decimales
    No cambian las celdas Crítico ni Bodega central
  Números que muestra OB15, con la tabla vigente:
    quiebres_importante = (1 − CSL de F-A × V-A) × H_año / R;   quiebres_secundario = (1 − CSL de F-C/F-D × V-C) × H_año / R
    (con la tabla por defecto y H_año = 264: 2,64 y 5,28; en pantalla con un decimal: 2,6 y 5,3)
  ```
  Mover todas las celdas de un grupo en el mismo Δ conserva la diferencia entre ellas: los productos baratos que se venden siempre siguen con más servicio que los caros, como pide el Paso 10 [PROPUESTA, §8 F-18].
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe ofrecer a 05 una función que reciba las respuestas de OB14 u OB15 y devuelva los parámetros nuevos con las reglas anteriores y el texto de cada cambio, sin guardar nada.
  2. **CA2 (ubicuo).** Con OB14 = 0,2 espera, 0,5 sustituto y 0,3 se va, la función debe dar `censura_factor_c` = 0,55, `cliente_ante_quiebre` = `sustituto`, `factor_perdida_bajo` = 0,3 y `factor_perdida_alto` = 0,8 (GD-57).
  3. **CA3 (ubicuo).** Con OB15 = 2 quiebres al año para un producto importante, sin respuesta para los secundarios, R = 5, H_año = 264 y la tabla por defecto, la función debe dar F-A × V-A = 0,9621, F-A × V-B = 0,9821, F-B × V-A = 0,9121 y F-B × V-B = 0,9621, y no cambiar las demás celdas (GD-58).
  4. **CA4 (ubicuo).** La función debe entregar `quiebres_importante` y `quiebres_secundario` de la configuración vigente para el texto de OB15 (05 los lee con `leer_configuracion`); con la tabla por defecto y H_año = 264, 2,64 y 5,28 (GD-58).
  5. **CA5 (no deseado).** Si las fracciones de OB14 no suman 1, o algún N de OB15 es negativo, entonces la función debe rechazar la respuesta con "Las proporciones deben sumar 100%" o "El número de quiebres no puede ser negativo".
  6. **CA6 (por evento).** Cuando una persona con permiso confirma la propuesta (05, C4), Abasto debe crear una versión nueva de `configuracion_motor` con esos parámetros y el motivo "respuestas del onboarding" (RF-MOT-140), con vista previa solo si ya hay una corrida exitosa (RF-MOT-141.CA4), y encolar la corrida de la fila 3 de RF-MOT-002 si la carga inicial está completa.
  7. **CA7 (ubicuo).** La explicación de cada cambio debe decir, por ejemplo, "Dijiste que 3 de cada 10 clientes se van y 5 de cada 10 se llevan otro: cuando no hay stock, sumo un 55% de la venta que no viste" o "Para quedarte sin un producto importante unas 2 veces al año, le doy 96,2% de servicio".
- **Fuentes:** [ESP Recorrido] (la recomendación sale de reglas deterministas; la IA no inventa números); [EXP §3.2] (c = 0 si el cliente espera, 1 si se va); [EXP §2.10 Paso 5] (p_perd por conducta); [EXP §8.3] (rango de f_p); [EXP §4.5] (CSL traducido a quiebres al año); [EXP §11 preguntas 33 y 39]; 05 (OB14 y OB15).
- **Relacionados:** claves `censura_factor_c`, `cliente_ante_quiebre`, `factor_perdida_bajo`, `factor_perdida_alto`, `p_perdida_sustituto`, `csl_economico_min`, `csl_economico_max`, `revision_defecto_dias_habiles`; tabla de CSL (RF-MOT-060); GD-57, GD-58.

#### RF-MOT-146 · Simulación de opciones para el onboarding (C9)

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** para un segmento y cada política candidata, el motor calcula con los datos de la pyme el inventario promedio, los pedidos al mes y los quiebres al año, y dice por qué el árbol recomienda una. Abastin lo presenta y enseña con estos números; no los inventa.
- **Definiciones.**
  ```
  Segmento: todos los productos × sucursales con el mismo segmento_codigo (RF-MOT-075: "F{A..D}_V{A..C}" o "CRITICO") en la corrida vigente
  Pares simulables: los del segmento que no cayeron en los Pasos 1 a 4 (ciclo de vida o kit, nuevo, estacional, sin movimiento);
                    los demás se informan aparte, contados por Paso
  Cada candidata se aplica a todos los pares simulables, con sus propios DD, σ_m, L, R, E, v y clases; los resultados se suman
  Política recomendada del segmento: entre las políticas (modo y variante) que el árbol recomienda a los pares simulables,
    la de mayor valor anual Σ v × DD × H_año de sus pares; empate: la del menor Paso
  ```
- **Etiquetas del segmento.** Abasto, 04 y Abastin muestran la etiqueta, nunca el código (00 §4.7: el usuario ve la política y su porqué, no la celda).

  | `segmento_codigo` | Etiqueta |
  |---|---|
  | FA_VA | "Se venden siempre y mueven mucha plata" |
  | FA_VB | "Se venden siempre y mueven una parte media de tu plata" |
  | FA_VC | "Se venden siempre y son de poca plata" |
  | FB_VA | "Se venden casi todos los meses y mueven mucha plata" |
  | FB_VB | "Se venden casi todos los meses y mueven una parte media de tu plata" |
  | FB_VC | "Se venden casi todos los meses y son de poca plata" |
  | FC_VA | "Se venden algunos meses y mueven mucha plata" |
  | FC_VB | "Se venden algunos meses y mueven una parte media de tu plata" |
  | FC_VC | "Se venden algunos meses y son de poca plata" |
  | FD_VA | "Se venden pocas veces y mueven mucha plata" |
  | FD_VB | "Se venden pocas veces y mueven una parte media de tu plata" |
  | FD_VC | "Se venden pocas veces y son de poca plata" |
  | CRITICO | "Tus productos críticos: deben estar siempre" |

- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor debe ofrecer una función que reciba un segmento (o un producto × sucursal) y una lista de políticas candidatas, y devuelva: su etiqueta; por candidata, inventario promedio [u y CLP], pedidos al mes y quiebres al año (fórmulas de §3.17) sumados sobre los pares simulables; la política recomendada del segmento con su motivo; y cuántos pares quedaron fuera y por qué Paso.
  2. **CA2 (ubicuo).** Con los datos de GD-22, v = 2.000 y un segundo par del mismo segmento en el Paso 2, la función debe dar los valores del ejemplo de §3.17, recomendar el periódico (Paso 8) e informar "1 producto fuera de la comparación: es nuevo" (GD-50).
  3. **CA3 (no deseado).** Si la empresa todavía no tiene una corrida exitosa, entonces la función debe responder "sin datos" y no estimar.
  4. **CA4 (ubicuo).** La función no debe guardar nada; si la pyme elige una política, se aplica como política asignada de segmento confirmada (RF-MOT-075, origen `propuesta_confirmada`).
  5. **CA5 (ubicuo).** La etiqueta de cada `segmento_codigo` debe salir de la tabla anterior, y es la que muestran 04 y Abastin (05 RF-ABA-030.CA2).
- **Fuentes:** [ESP Recorrido] (comparación de inventario promedio, pedidos al mes y riesgo de quiebre por opción); [ESP Motor] (el usuario ve la política y su porqué, no la celda); 00 §10.2 (C9).
- **Relacionados:** C9; 05; RF-MOT-075; GD-50.

---

### 3.18 Propuestas que origina el motor

**En simple.** Cuando el motor ve algo que la pyme debería confirmar (llegó una OC sin registrar, una venta parece excepcional, un producto parece de temporada o parece haber reemplazado a otro), crea una propuesta. Nada cambia hasta que una persona la acepta.

#### RF-MOT-150 · Tipos de propuesta del motor

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el motor crea propuestas con el mecanismo de 05 (C4), y este capítulo es dueño de los tipos sobre sus propias entidades (`politica_asignada`, `configuracion_motor`), que crea Abastin. Cada tipo dice qué cambia, quién puede aceptarlo y qué pasa al aceptarlo o rechazarlo. Los nombres son los del catálogo único de 00 §10.2 (C4).

| Tipo | Se crea en | Cambio exacto | Lo resuelve | Al aplicar | Al rechazar o vencer |
|---|---|---|---|---|---|
| `recepcion.confirmar_inferida` | RF-MOT-024 | Una propuesta por OC y día d: `{orden_compra_id, fecha_recepcion: d, lineas: [{orden_compra_linea_id, cantidad}]}`, con `clave_dedup` = `recepcion_inferida:<orden_compra_id>:<d>` | Administrador, Comprador, Encargado de la sucursal de destino | Se registra la recepción con origen `inferida_confirmada` (04, RF-COM-017.CA3) | El tránsito vuelve; no se repropone esa OC ese día |
| `venta.marcar_especial` | RF-MOT-035 | `{venta_ids: [...], es_venta_especial: verdadero}` | Administrador, Comprador | Las líneas salen de la demanda base (operación `venta.marcar_especial` de 02) | No se vuelve a proponer esa línea |
| `producto.marcas` | RF-MOT-045 | `{producto_id, es_estacional_declarado: verdadero}`; la temporada y los IC van como contexto y no se guardan en el producto: la temporada la recalcula el motor en `clasificacion.temporada` | Administrador (02 RF-DAT-140 y §5.5: marcas del dueño) | Se guarda la marca con la operación `producto.marcas` de 02 (RF-DAT-011); el producto pasa al Paso 3 cuando los datos lo validan (RF-MOT-045) | No se repropone hasta el próximo año móvil |
| `producto_equivalencia.crear` | RF-MOT-151 | `{producto_antiguo_id, producto_nuevo_id, factor, es_intercambiable}` | Administrador (02 RF-DAT-140 y §5.5: equivalencias) | Se crea la `producto_equivalencia` con la operación `producto_equivalencia.crear` de 02 (RF-DAT-012.CA8) | No se repropone ese par |
| `politica_asignada.guardar` | Abastin (05 P03, OB y PC) | `{alcance, segmento_codigo o proveedor_id o producto_id, sucursal_id, modo, csl_objetivo, piso, minimo_fijo, motivo}` validado contra RF-MOT-075 | Administrador | Se guarda con la operación de RF-MOT-076, con vista previa (RF-MOT-142), y se pide una corrida (RF-MOT-002, fila 3) | No cambia nada |
| `configuracion_motor.crear_version` | Abastin (05 P04, OB08, OB14, OB15) | Claves de nivel E y sus valores nuevos, dentro de los rangos de §3.16 (incluida `comprometido_fuente`, 02 RF-DAT-110) | Administrador | Se crea la versión con la operación de RF-MOT-142, con vista previa salvo la excepción de `comprometido_fuente` (RF-MOT-141.CA4), y se pide una corrida (RF-MOT-002, fila 3) | No cambia nada |

- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando se cumple la condición de un tipo del motor, el motor debe crear la propuesta con `origen` = `motor`, el cambio exacto y validado, y `vence_en` = creación + `propuesta_vigencia_dias_corridos` (7); 05 emite `propuesta.creada`.
  2. **CA2 (ubicuo).** El motor no debe crear una propuesta igual a otra `pendiente` ni a una `rechazada` con los mismos datos.
  3. **CA3 (por evento).** Cuando cambian los datos en que se basó una propuesta pendiente (por ejemplo, la OC se recibió a mano), el motor debe dejarla `vencida`.
  4. **CA4 (ubicuo).** Aplicar una propuesta debe usar la misma operación y el mismo control de permisos que haría la persona (00 §6.8, C4).
  5. **CA5 (ubicuo).** En el plan Gratis las propuestas deben aparecer en Abasto aunque la empresa haya llegado al tope de uso de Abastin.
- **Fuentes:** [ESP Recorrido] (la IA no guarda nada sin confirmación); 00 §1.2 (detección en 03); 00 §6.8; 00 §10.2 (C4).
- **Relacionados:** entidad `propuesta`; GD-15, GD-44.

#### RF-MOT-151 · Detección de reemplazos de código

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el motor detecta códigos que probablemente reemplazaron a otro, para que la historia no se pierda, con reglas simples y deterministas.
- **Reglas** (cualquiera basta):
  ```
  (1) dos productos internos con el mismo codigo_proveedor del mismo proveedor en producto_proveedor
  (2) en la misma familia y marca: el producto X no vendió en los últimos reemplazo_meses_sin_venta (2) meses cerrados
      después de tener D̄ > 0 en los ventana_media_ab_meses (6) anteriores, el producto Y tuvo su primera disponibilidad
      en el mes en que X dejó de vender o el siguiente, y la demanda mensual media de Y ≥ reemplazo_volumen_min_fraccion (0,5) × D̄_X
  factor propuesto = 1; es_intercambiable propuesto = verdadero (la pyme los corrige al confirmar)
  ```
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un par cumple una regla y no existe ya una equivalencia entre ellos, el motor debe crear una propuesta `producto_equivalencia.crear` y marcar ambas filas con REEMPLAZO_CANDIDATO.
  2. **CA2 (ubicuo).** El motor no debe proponer un par que formaría un ciclo con equivalencias existentes.
- **Fuentes:** [EXP §9.6].
- **Relacionados:** RF-MOT-031; claves `reemplazo_meses_sin_venta`, `reemplazo_volumen_min_fraccion`; GD-54.

---

### 3.19 Compatibilidad con el prototipo

**En simple.** Lo que el prototipo hacía bien se mantiene y se prueba que da exactamente lo mismo. Lo que se corrige o se cambia a propósito queda en una lista, cada cambio con su prueba. Las pruebas no ejecutan el prototipo (nunca se corre su código): usan los valores esperados calculados con sus fórmulas, documentadas en [PMC] y verificadas en su código.

#### RF-MOT-155 · Equivalencia exacta donde no hay cambio intencional

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada función que se reutiliza del prototipo tiene una prueba que exige el mismo resultado con los mismos insumos, en las condiciones en que ningún cambio intencional actúa. Para estas pruebas el motor acepta H̄ = H_m = `dias_habiles_mes_aprox` (22).

| ID | Función | Prototipo | Condición para que el resultado sea idéntico | Prueba |
|---|---|---|---|---|
| P01 | Clase de frecuencia | [B:motor/parametros.py:84-94] | 12 meses confiables, sin meses censurados | GD-07, exhaustiva (todos los tríos válidos) |
| P02 | Clase de valor (Pareto, acumulado antes) | [A:canal_digital/clasificacion.py:164-194] | Mismos pesos y mismo universo; desempate por código | GD-08 |
| P03 | Stock de seguridad normal, antes de redondear | [B:motor/safety_stock.py:27-46] | H̄ = 22; PI = LT efectivo + CO; k = Z de la clase | σ = 2,35, PI = 9, k = 1,282 → SS = 1,927 |
| P04 | Nivel objetivo DD × PI + SS | [B:motor/sugerido.py:170] | Mismos DD, PI y SS | DD = 0,13598, PI = 9, SS = 1,927 → 3,151 |
| P05 | Winsorización | [B:motor/demanda.py:36-52] | Ningún mes en 0; n ≥ 4; 1,4826 × MAD ≥ máx(0,5 × M; 1); no estacional | GD-13 |
| P06 | Media y desviación muestral de la serie recortada | [B:motor/demanda.py:49-51] | Misma serie y misma ventana | GD-13 |
| P07 | Demanda diaria | [B:motor/demanda.py:134-136] | H_m = 22 en todos los meses de la ventana | D = 66 u/mes → DD = 3,0 |
| P08 | Grupo de reemplazos | [B:motor/sugerido.py:33-43] | Factor 1 | GD-16 (variante) |
| P09 | Tránsito como suma de saldos | [B:motor/sugerido.py:60-128] | Todas las OC abiertas dentro de 30 días (nacionales) o 180 (importadas), sin cancelaciones ni traslados | Dos OC abiertas de 10 y 5 → T = 15 |
| P10 | Redondeo a MOQ y múltiplo hacia arriba | [A:canal_digital/reposicion.py:150-168] | u = 0 e IP ≤ s_ref | MOQ 10, múltiplo 6, necesidad 3,85 → 12 (GD-39) |
| P11 | Mínimo fijo | [A:canal_digital/reposicion.py:273-281] | IP = 0 | M = 4, IP = 0 → 4 |
| P12 | Contra pedido | [A:canal_digital/reposicion.py:270-272] | IP ≥ 0 | 0 |
| P13 | Ajustes manuales (tres frases) | [A:services/modelo_negocio.md:143-148] | Comprometido 0 | GD-43 |
| P14 | Reparto de la central cuando alcanza | [B:motor/traslados.py:84-95] | Σ N ≤ stock de la central | Cada sucursal recibe su N (RF-MOT-114.CA4) |
| P15 | k desde el nivel de servicio | [B:motor/parametros.py:205-207] | CSL 0,95; 0,90; 0,80; 0,85 | 1,645; 1,282; 0,842; 1,036 (GD-21) |
| P16 | Estructura de la explicación (título, fórmula, números, resultado) | [A:canal_digital/paso_a_paso.py:70-87] | — | RF-MOT-133.CA1 |
| P17 | Códigos de motivos y banderas reutilizados | [A:canal_digital/reposicion.py:48-62] | Mismo significado | FORMULA_PIDE, FORMULA_CUBIERTO, CONTRA_PEDIDO, MINIMO_FIJO_PIDE, MINIMO_FIJO_CUBIERTO, HISTORIA_CORTA, MUESTRA_INSUFICIENTE, MINIMO_POR_DEFECTO, MULTIPLO_POR_DEFECTO, COMPROMETIDO_SIN_DATO |
| P18 | Configuración versionada, rangos y vuelta por copia | [A:services/config_modelo_service.py:113-166] | — | RF-MOT-140.CA4 |

- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La suite de pruebas debe incluir una prueba por cada fila P01 a P18 con los valores de la columna "Prueba", y fallar si el motor nuevo da otro resultado en esa condición.
  2. **CA2 (ubicuo).** P01 debe recorrer todos los tríos 0 ≤ m3 ≤ 3, m3 ≤ m6 ≤ 6, m6 ≤ m12 ≤ 12 contra la regla de [B:motor/parametros.py:84-94].
  3. **CA3 (ubicuo).** Las pruebas de equivalencia deben correr en cada cambio, junto con los casos dorados, y bloquear la publicación si fallan (puertas de 06).
- **Fuentes:** [ESP Motor] (donde no hay cambio intencional, el motor nuevo da lo mismo que el prototipo); [PMC]; [EXP §13.1].
- **Relacionados:** RF-MOT-160.

#### RF-MOT-156 · Cambios intencionales, cada uno con su prueba

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada diferencia con el prototipo es deliberada, está en esta lista con su fuente y tiene un caso dorado que la prueba. Los dos primeros son los errores confirmados en el código.

| ID | El prototipo hacía | Abasto hace | Prueba |
|---|---|---|---|
| CI-01 | **Error confirmado.** Plazo = fecha de recepción − fecha de OC en días corridos (`.dt.total_days()`), usado después como días hábiles al dividir por 22 [B:motor/lead_time_proveedor.py:30; B:motor/safety_stock.py:30] | Plazo en días hábiles del calendario de la sucursal de destino (RF-MOT-012) | GD-01; GD-22 (SS 27,166 contra 30,575) |
| CI-02 | **Error confirmado.** En la fila de la bodega central, un importado queda con `abastece_cd` = "Si" y por eso con `lt_efectivo` = plazo de traslado de 1 o 2 días, en vez del plazo de importación [B:motor/lead_time.py:202-226] | La fila central compra con el plazo del proveedor (RF-MOT-112.CA3); la regla de abastecimiento separa la fila que compra de la que recibe | GD-36 |
| CI-03 | Divisor fijo de 22 días hábiles por mes [B:motor/parametros.py:114] | H_m real del calendario por sucursal (RF-MOT-011, RF-MOT-037) | GD-14 |
| CI-04 | Plazo = promedio bajo el percentil 70 u 80, tope de 30 días para nacionales, plazo 0 aceptado, 1 muestra basta [B:motor/lead_time_proveedor.py:26-91; B:motor/lead_time.py:138] | Mediana ponderada por cantidad, exclusión de errores y atípicos, OC abiertas censuradas, al menos 3 recepciones (RF-MOT-050 a RF-MOT-052) | GD-17, GD-18, GD-19 |
| CI-05 | Plazo buscado por el proveedor "deducido" (mínimo alfabético) y día de gestión sumado [B:motor/lead_time.py:79-99, 143-159] | Proveedor principal del maestro; sin día de gestión; espera real E hasta el día de pedido (RF-MOT-013, RF-MOT-052) | GD-02, GD-19 |
| CI-06 | Ciclo de orden CO = 5 fijo, también para el traslado [B:motor/parametros.py:135-140] | R desde los días de pedido del proveedor y los días de despacho de la ruta (RF-MOT-013, RF-MOT-055) | GD-02 |
| CI-07 | Stock negativo sumado tal cual [B:motor/sugerido.py:46-57, 170] | máx(0, F) con bandera STOCK_NEGATIVO (RF-MOT-020) | GD-03 |
| CI-08 | Posición sin comprometido; tránsito de OC "pendientes" dentro de ventanas de 30 o 180 días [B:motor/sugerido.py:60-128; B:motor/parametros.py:193-194] | IP = máx(0, F) − C + T con saldo por línea de OC enviadas, sin ventanas; atrasadas siguen contando con bandera (RF-MOT-020, RF-MOT-021) | GD-03 |
| CI-09 | Días sin stock entran como venta 0; meses sin stock bajan la clase [PMC §3.1; PMC §3.2] | Reconstrucción con c; meses censurados fuera de la clase y de σ (RF-MOT-032 a RF-MOT-034, RF-MOT-040) | GD-04, GD-05, GD-06 |
| CI-10 | "Las notas de crédito restan y todo lo demás suma en valor absoluto" [PMC §1.2; PMC §2.2 punto 4] | Efecto por tipo de documento mapeado; devoluciones al mes de la venta original (RF-MOT-030) | GD-52 |
| CI-11 | Sin ventas especiales | Separación de ventas especiales confirmadas (RF-MOT-035) | GD-15 |
| CI-12 | Winsorización con mediana y MAD de todos los meses, sin recorte si MAD = 0, antes de corregir quiebres y sin piso 0 [B:motor/demanda.py:36-52] | Winsorización corregida después de censura y ventas especiales, piso 0 (RF-MOT-036) | GD-11, GD-12 |
| CI-13 | σ de las clases A y B con 6 meses [B:motor/demanda.py:79-84] | σ siempre con 12 meses; la media A/B sigue con 6 (RF-MOT-037) | GD-14 (variante) |
| CI-14 | "Solo A y B compran": las clases C y D quedan en 0 [B:motor/sugerido.py:163-174; B:motor/parametros.py:221] | Política explícita para todo producto; "no comprar" solo con motivo (RF-MOT-074) | GD-23, GD-33, GD-34 |
| CI-15 | Z por clase de frecuencia (D con Z = 0) y Z reducido para importado vía central [B:motor/parametros.py:205-207] | Tabla de CSL frecuencia × valor, crítico y central (RF-MOT-060) | GD-21 |
| CI-16 | Capa de "reposición al nivel máximo" con techo, que lleva a 1 cualquier fracción [A:services/nivel_maximo.py:104-126] | Poisson en enteros si λ < 10; se eliminan la capa y sus parámetros `reponer_a_maximo` y `clases_que_reponen` (RF-MOT-063) | GD-23 |
| CI-17 | SS redondeado por separado y redondeo comercial del bruto [B:motor/safety_stock.py:19-21, 42; B:motor/sugerido.py:171] | SS sin redondear; un solo redondeo final por clase con MOQ, múltiplo y factor (RF-MOT-101) | GD-22, GD-39 |
| CI-18 | Punto de pedido DD × LT + SS informativo, que no corresponde a ninguna política [B:motor/sugerido.py:176] | Punto de pedido solo en los modos que lo usan (RF-MOT-070.CA4) | GD-24, GD-25 |
| CI-19 | Red con tres reglas distintas de centralización, ranking fijo, stock de la central sin netear y traslado lateral solo como texto [PMC §5.4] | Regla única, escalón, igualar cobertura y traslados con exceso real y prueba de costo (RF-MOT-111 a RF-MOT-115) | GD-36, GD-37, GD-38 |
| CI-20 | Fila solo si vendió en los últimos 12 meses [B:motor/clasificacion_abc.py:107-111] | Fila con stock, venta en 24 meses, tránsito, política o marca crítico (RF-MOT-001.CA6) | GD-32 (variante) |
| CI-21 | Producto nuevo: meses anteriores rellenados con 0; en el motor secundario, NUEVO con sugerido 0 por 6 meses desde la primera venta [B:motor/demanda.py:28-33; A:canal_digital/clasificacion.py:10-14] | Edad desde la primera disponibilidad; mínimo provisional; ventanas desde la primera disponibilidad (RF-MOT-044, RF-MOT-083) | GD-30 |
| CI-22 | Plazo por defecto de 3 días (motor) u 8 (plataforma), en días corridos [B:motor/parametros.py:157; A:services/config_modelo_service.py:25] | 10 días hábiles con bandera PLAZO_POR_DEFECTO (RF-MOT-052) | GD-19 |
| CI-23 | Mínimo fijo del motor secundario: pide M solo con posición ≤ 0 [A:canal_digital/reposicion.py:273-281] | Completa hasta M cuando IP < M (RF-MOT-073) | GD-27 |
| CI-24 | Contra pedido del motor secundario: siempre 0 [A:canal_digital/reposicion.py:270-272] | Pide lo vendido que no está ni en bodega ni en camino (RF-MOT-072) | GD-26 |
| CI-25 | Valor y piezas como ejes de 27 celdas por bodega [A:canal_digital/clasificacion.py:15-24] | Valor a nivel de red; piezas como criterio alternativo; 4 modos en vez de celdas (RF-MOT-041, §3.8) | GD-08 |
| CI-26 | Frecuencia contada sin excluir meses censurados ni meses anteriores al producto [B:motor/clasificacion_abc.py:78-86] | m_k escalados sobre meses confiables (RF-MOT-040) | GD-06 |
| CI-27 | Sin histéresis | Cambio de clase solo si se repite 2 meses (RF-MOT-046) | GD-10 |
| CI-28 | "Nunca menos de N" resta stock y tránsito [A:services/modelo_negocio.md:146] | Resta la posición IP con comprometido (RF-MOT-120.CA3) | GD-43 (variante) |
| CI-29 | Grupo de reemplazos sin factor [PMC §1.2] | Factor de conversión por relación (RF-MOT-031) | GD-16 |
| CI-30 | Motor secundario en semanas corridas (plazo / 7) [A:canal_digital/reposicion.py:3-19] | Una sola base de tiempo en días hábiles (RF-MOT-010) | GD-01 |
| CI-31 | "Stock cubre el mes y sin venta el mes anterior → Pedir = No" [A:services/sugerido_service.py:934-946] | Se elimina: lo resuelven la política explícita y la posición (RF-MOT-074) | GD-23 (c) |
| CI-32 | Mínimo fijo "por atributo de ubicación" escrito para un caso particular [A:services/instock_service.py:43-48, 126-140] | Mínimo fijo o piso como política asignada por alcance (RF-MOT-075) | GD-42 |

- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La suite de pruebas debe incluir, para cada fila CI-01 a CI-32, el caso dorado indicado, con el valor que daría el prototipo como comentario y el valor de Abasto como esperado.
  2. **CA2 (ubicuo).** Un cambio de comportamiento del motor que no esté en esta lista debe hacer fallar alguna prueba de §3.19 o §3.20; agregarlo exige agregar su fila y su prueba en este capítulo.
- **Fuentes:** [ESP Motor] (dos errores confirmados; cada corrección tiene su prueba); [EXP §12]; [EXP §13.2]; [PMC §5.4].
- **Relacionados:** RF-MOT-160.

---

### 3.20 Casos de prueba dorados

**En simple.** Son ejemplos chicos con su resultado exacto. Si el motor da otra cosa, hay un error. Juntos cubren cada fórmula, cada Paso del árbol y cada cambio respecto del prototipo.

#### RF-MOT-160 · Suite de casos dorados

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** los casos de esta sección son pruebas automáticas del paquete del motor. Corren en cada cambio y bloquean la publicación si alguno falla.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La suite de la etapa 1 debe tener una prueba por cada caso GD-01 a GD-70 salvo GD-49 (que vuelve con RF-MOT-145 en la etapa 4), con las entradas y los resultados de la tabla.
  2. **CA2 (ubicuo).** Los números reales deben compararse con tolerancia ± 0,0005 cuando la tabla da 3 decimales, ± 0,00005 cuando da 4 y ± 0,005 cuando da 2; los enteros, clases, códigos, fechas y modos, exactos.
  3. **CA3 (ubicuo).** Toda entrada no indicada en un caso debe tomar el valor por defecto de 00 §8 y de §3.16, y el calendario de prueba: lunes a viernes, `abre_feriados` = no, feriados irrenunciables 18-09-2026 y 19-09-2026, sin otros feriados ni días especiales.
  4. **CA4 (ubicuo).** Cada Paso 0 a 15, cada fórmula de §3.2 a §3.17 y cada fila CI de §3.19 debe estar cubierta por al menos un caso. Una prueba de cobertura debe verificar que cada requisito vigente de la etapa 1 entre RF-MOT-010 y RF-MOT-151 aparece en la columna "Cubre" de algún caso; quedan fuera solo las pantallas RF-MOT-076 y RF-MOT-141, que prueban los recorridos completos de 06.
  5. **CA5 (no deseado).** Si un caso dorado falla, entonces la integración del cambio debe bloquearse (puertas de 06).
- **Fuentes:** [ESP Motor] (pruebas); [ESP Arquitectura] (casos dorados del motor).
- **Relacionados:** RF-MOT-155, RF-MOT-156; RNF-MOT-001.

**Casos.** H̄ = 22 y H_año = 264 salvo que se indique otro valor.

| ID | Cubre | Entrada | Resultado esperado |
|---|---|---|---|
| GD-01 | RF-MOT-010 a 012; CI-01, CI-30 | Calendario de prueba. OC enviada 14-09-2026, recibida 22-09-2026. Variantes: (a) `abre_feriados` = sí; (b) igual que (a) con el 18-09-2026 de tipo `nacional`; (c) día especial de toda la empresa cerrado el 16-09-2026; (d) igual que (c) más un día especial abierto de la sucursal ese día | es_habil(18-09) = falso; H(septiembre 2026) = 21; L = 5 días hábiles (el prototipo daba 8). (a) 18-09 sigue no hábil (irrenunciable); H = 21. (b) 18-09 hábil; H = 22; L = 6. (c) 16-09 no hábil; H = 20; L = 4. (d) 16-09 hábil (gana el día especial de la sucursal); H = 21 |
| GD-02 | RF-MOT-013; CI-05, CI-06 | Proveedor con pedidos lunes y jueves; L = 5. (a) D = martes 15-09-2026. (b) D = viernes 11-09-2026 | (a) o1 = 17-09, E = 1, o2 = 21-09, R = 1, PI = 7. (b) o1 = 14-09, E = 0, o2 = 17-09, R = 3, PI = 8 |
| GD-03 | RF-MOT-020 a 023; CI-07, CI-08 | F = −3; C = 2; OC en recepción parcial: 24 pedidas, 10 recibidas; OC en borrador con 12; traslado enviado de 5. Variantes: (a) empresa sin ninguna carga de comprometido y foto `fisico`; (b) foto con `tipo_stock` = `disponible` y carga de comprometido de 2 | Con red: IP = 17. Sin traslado (Gratis): IP = 12. Banderas STOCK_NEGATIVO y YA_EN_BORRADOR; cantidad_en_borrador = 12. (a) C = 0 y COMPROMETIDO_SIN_DATO. (b) C = 0 sin bandera; IP = 19 con red |
| GD-04 | RF-MOT-032, 033; CI-09 | W = 120: 100 días CON_STOCK con 300 u; 20 días CENSURADO con 0 u; c = 0,5 | tasa = 3,0; V* = 1,5 por día censurado; promedio en W = 2,75 (observado 2,5). Con c = 0: 2,5. Con c = 1: 3,0 |
| GD-05 | RF-MOT-033 | W = 120 con 15 días CON_STOCK; ampliada a 240 con 30 CON_STOCK y 210 CENSURADO | Sin reconstrucción; bandera CENSURA_ALTA |
| GD-06 | RF-MOT-034, 040; CI-26 | 12 meses con disponibilidad; venta en t−11 a t−2; t−1 y t con 80% de días censurados y venta 0 | Meses t−1 y t censurados; m3 = 3, m6 = 6, m12 = 12 → F-A (el prototipo: m6 = 4 → F-B) |
| GD-07 | RF-MOT-040, 047; P01 | Tríos (m3, m6, m12): (3,6,12), (2,5,5), (2,4,4), (2,3,3), (1,3,7), (1,3,6), (0,2,12), (0,0,0); y recorrido exhaustivo. Variante: umbrales (6, 4, 2, 2, 6) con (2,5,10) y (2,3,6) | A, A, B, C, C, D, D, D; todo trío igual a [B:motor/parametros.py:84-94]. Variante: F-B y F-C (por intervalos; con igualdades, (2,5,10) habría caído en D) |
| GD-08 | RF-MOT-041; P02; CI-25 | Pesos (miles de CLP) P1 500, P2 300, P3 100, P4 60, P5 40; P6 con 40 igual que P5. Variante: P3 con 100 u en 12 meses, costo del maestro $1.000 y costo en la foto de stock más reciente $2.000 | V-A, V-A, V-B, V-B, V-C, V-C; P5 antes que P6 por código. Variante: v_P3 = 2.000 (gana la foto, RF-DAT-016.CA1); w_P3 = 200; total 1.140; V-A, V-A, V-A, V-B, V-B, V-C |
| GD-09 | RF-MOT-042 | 12 meses confiables. (a) Tamaños 2, 10, 1, 8, 4. (b) 3 y 4 alternados en 12 meses. (c) 1 y 10 alternados. (d) 5 u en 6 meses. (e) Venta en 3 meses | (a) ADI 2,400, CV² 0,600, grumoso. (b) ADI 1,000, CV² 0,022, regular. (c) CV² 0,730, erratico. (d) ADI 2,000, CV² 0, esporadico. (e) insuficiente |
| GD-10 | RF-MOT-046; CI-27 | Aplicada F-B. Mes 1: candidata F-A. Mes 2: (a) candidata F-A; (b) candidata F-C | Mes 1: F-B, meses_repetida 1, CLASE_EN_OBSERVACION. (a) F-A. (b) F-B, candidata F-C, meses_repetida 1 |
| GD-11 | RF-MOT-036; CI-12 | Serie [0, 0, 0, 0, 0, 0, 1, 1, 2, 2, 3, 10] | M⁺ = 2; MAD⁺ = 1; escala 1,4826; Tope⁺ = 6,4478; media 1,2873. Prototipo: tope 2,7239, media 0,9540 |
| GD-12 | RF-MOT-036 | Serie [1, 1, 1, 1, 1, 12] | Tope⁺ = 4,0; media 1,500. Prototipo: sin recorte, media 2,833 |
| GD-13 | RF-MOT-036; P05, P06 | Serie [2, 9, 4, 12, 6, 40] | Tope = 25,2912 en ambos; media 9,7152; σ 8,4182 (iguales al prototipo) |
| GD-14 | RF-MOT-037; CI-03, CI-13 | D = 42, 40, 44 con H = 21, 20, 22; H̄ = 21. Variante: clase F-A con 12 meses de historia | DD_m = 2, 2, 2; DD = 2,000; σ_m = 0 (prototipo: DD 1,909 y σ 2,000). Variante: la media usa los últimos 6 meses y σ los 12 |
| GD-15 | RF-MOT-035, 150; CI-11 | D̄ = 10 u/mes; línea de 40 u del cliente X en un mes con 48 u | Propuesta `venta.marcar_especial`; VENTA_ESPECIAL_CANDIDATA. Si se aplica: el mes queda en 8 u. Si se rechaza: 48 u y no se repropone. Cliente con 3 candidatas en 12 meses: no se propone |
| GD-16 | RF-MOT-031; P08; CI-29 | Antiguo A: 10 u/mes, stock 6. Nuevo B: 4 u/mes, stock 2. Factor 2 | Serie de B = 24 u/mes; IP de B = 14; fila A en Paso 1 con NO_COMPRAR_CICLO_VIDA. Con factor 1: serie de B = 14 u/mes, igual a la suma de grupo del prototipo |
| GD-17 | RF-MOT-050, 051, 053; CI-04 | LT_oc = 8, 9, 9, 10, 10, 11, 12, 15, 20, 25 | Mediana 10,5; P90 20,5; σ_L 5,547; CV_L 0,430; tope atípico 26,25; n = 10 (prototipo con percentil 70: 9,857) |
| GD-18 | RF-MOT-050; CI-04 | (a) LT_oc = 0, 2, 3, 3, 4, 5, 12. (b) OC con 60 u a 4 días y 40 u a 9 días | (a) Se excluyen 0 (error) y 12 (atípico, tope 8,75); L = 3,0; n = 5 (prototipo: 2,4). (b) LT_oc = 6,0 |
| GD-19 | RF-MOT-051, 052; CI-05, CI-22 | (a) P × S1: válidas 4, 5, 6 y una OC abierta sin recepción de 10 días. (b) P × S2 con 2 válidas y P con 7 en total. (c) Sin recepciones, declarado 15. (d) Sin recepciones ni declarado | (a) L = 5,5, n = 3, `medido_sucursal`. (b) `medido_proveedor`. (c) 15, `declarado`, PLAZO_DECLARADO. (d) 10, `defecto`, PLAZO_POR_DEFECTO |
| GD-20 | RF-MOT-054 | Declarado 10. (a) Medido 14. (b) Medido 13. Empresa con `abastin_permanente` | (a) Umbral 13; PROVEEDOR_PLAZO_MAYOR y un evento `proveedor.plazo_mayor`; en la corrida siguiente con la misma condición, sin evento nuevo. (b) Sin bandera ni evento |
| GD-21 | RF-MOT-060, 061, 091; P15; CI-15 | F-A×V-A; F-A×V-C; F-B×V-A; F-D×V-A en Paso 8; crítico; central con red A; CSL 0,80 y 0,99 | CSL 0,95, 0,98, 0,90, 0,85, 0,98, 0,97; k 1,645, 2,054, 1,282, 1,036, 2,054, 1,881; k(0,80) = 0,842; k(0,99) = 2,326 |
| GD-22 | RF-MOT-062, 064, 070, 080, 089, 130, 133; CI-01, CI-17 | DD 3; σ_m 20; L 10; R 5; E 0; CSL 0,95; IP 30; F-A; MOQ 12; múltiplo 12; factor 12 | λ 45 (normal); SS 27,166; S 72,166; Q_bruta 42,166; q 48 (4 cajas); quiebres 2,64; fill rate 0,977; Paso 8 en `paso_arbol`. La fila trae todos los campos de RF-MOT-130 (los que no aplican, nulos) y la explicación los pasos DATOS a REDONDEO en ese orden, con `valores` iguales a los campos de la fila. Con L en días corridos (14): SS 30,575 |
| GD-23 | RF-MOT-063, 064, 088, 102; CI-14, CI-16, CI-31 | (a) DD 0,1; R 5; L 10; E 0; CSL 0,95; IP 1; F-D; múltiplo 1. (b) DD 0,02. (c) Igual que (a) con IP 3 (≥ D̄ = 2,2) y sin venta el mes anterior. (d) Igual que (a) en un producto fraccionable | (a) λ 1,5 (Poisson); S 4 (0,9814; con 3: 0,9344); Q_bruta 3; q 3; quiebres 0,98; fill rate 0,960; Paso 7. (b) λ 0,3; S 1. (c) q 1 (el prototipo apagaba "Pedir" en este caso). (d) Normal y bandera FRACCIONABLE_NORMAL |
| GD-24 | RF-MOT-064, 071; CI-18 | Modo mínimo-máximo asignado; DD 3; σ_m 20; L 10; CSL 0,95; MOQ 12; múltiplo 12; F-A. (a) IP 50. (b) IP 60 | s 56,264; Q_lote 24; S 80,264; quiebres al año 1,65; fill rate 0,988. (a) Q_bruta 30,264, q 36. (b) q 0, FORMULA_CUBIERTO |
| GD-25 | RF-MOT-064, 070, 090; CI-18 | DD 0,5; R 5; L 10; E 0; MOQ 50; múltiplo 10; CSL 0,95; F-B; v 10.000. (a) IP 8. (b) IP 13 | C_Q = 100 > R → rss; MOQ_EXCESIVO; costo de mantener $23.674; s 12 (λ 7,5; CSL logrado 0,9573); Q_lote 50; S 62; quiebres al año 0,11; fill rate 0,999 (k = 1,643). (a) Q_bruta 54 → q 50 (u 0,5; 8 + 50 ≥ 12). (b) q 0 |
| GD-26 | RF-MOT-072; CI-24 | Contra pedido. (a) F 0, C 3, T 0. (b) F 5, C 3 | (a) q 3. (b) q 0 |
| GD-27 | RF-MOT-073; CI-23 | Mínimo fijo M 4. IP 2; 4; −2 | q 2 (MINIMO_FIJO_PIDE); 0 (MINIMO_FIJO_CUBIERTO); 6 (el motor secundario pedía 4) |
| GD-28 | RF-MOT-081, 125, 132 | (a) 14 meses; 10% de días en quiebre; plazo medido n 5; `estado_unidad` = `sin_alertas`. (b) Igual con plazo por defecto. (c) F < 0 por 8 días hábiles seguidos. (d) 2 meses de historia, no nuevo. (e) `estado_unidad` = `dudosa` con la señal `MARGEN_IMPLICITO` de 02 (precio 1.200, costo 14.400). (f) Igual que (a) con `estado_unidad` = `confirmada` | (a) verde. (b) amarillo. (c) rojo, `es_referencial`, banderas REFERENCIAL y STOCK_NEGATIVO en ese orden. (d) rojo. (e) rojo con UNIDAD_DUDOSA. (f) verde |
| GD-29 | RF-MOT-082 | (a) Descontinuado, crítico, IP 30, DD 0,5, con política de producto `periodico`. (b) `solo_a_pedido`, F 0, C 2 | (a) Sugerido 0; NO_COMPRAR_CICLO_VIDA; 60 días hábiles para agotar. (b) Contra pedido, q 2 |
| GD-30 | RF-MOT-083; CI-21 | Primera recepción hace 45 días corridos; venta esperada 20 u/mes; n 1 mes con 14 u; E 0, R 5, L 10; sin piso; IP 3; múltiplo 1 | w 0,25; V_esp 18,5; M 13; modo `minimo_fijo`; Paso 2; q 10; revisar_en = primera disponibilidad + 90 días corridos |
| GD-31 | RF-MOT-045, 084 | Estacional confirmado, temporada junio a septiembre. (a) D 29-05-2026; E 0, R 5, L 10; D(junio 2025) 220; H(junio 2025) 20; últimos 3 meses 66 contra 60. (b) D 10-11-2026. (c) Cociente 90 / 60. (d) Detección: año 1 con 1.000 u y mejores 4 meses seguidos 700 u; año 2 con IC 0,65; no declarado. (e) Declarado estacional con IC del último año 0,5 | (a) F 1,1; DD_temp 12,1; sigue en Paso 8. (b) q 0, ESTACIONAL_FUERA_DE_TEMPORADA. (c) F acotado a 1,3. (d) IC 0,70 y 0,65: propuesta `producto.marcas` y ESTACIONAL_CANDIDATO; no se trata como estacional hasta confirmar. (e) No estacional; ESTACIONAL_NO_VALIDADO |
| GD-32 | RF-MOT-043, 044, 085; CI-20 | F 12; última venta hace 200 días corridos; ningún día censurado; v 5.000. Variantes: (a) crítico; (b) un día censurado en el lapso; (c) última venta hace 400 días | NO_COMPRAR_SIN_MOVIMIENTO; tramo 180; stock muerto $60.000. (a) `minimo_fijo` M 1. (b) No es sin movimiento. (c) Tramo 360 y la fila existe (el prototipo no tenía fila) |
| GD-33 | RF-MOT-043, 086; CI-14 | Venta en 3 de 12 meses. (a) Cliente espera. (b) V-B, cliente se va, v 8.000, precio 14.000, 3 líneas de 1 u. (c) V-A. (d) Crítico | (a) Contra pedido. (b) Costo de tener 2.000 < pérdida 18.000 → `minimo_fijo` M 1. (c) Contra pedido. (d) No entra al Paso 5 |
| GD-34 | RF-MOT-087; CI-14 | Grumoso de GD-09 (a) con líneas 2, 10, 1, 8, 4. (a) V-B, cliente sustituto. (b) V-A | (a) `minimo_fijo` M 9 (P80 8,4); revisión a 3 meses. (b) Contra pedido |
| GD-35 | RF-MOT-073, 092 | S calculado 2 (Poisson, λ 0,75, CSL 0,95); piso 6; DD 0,05 | S 6; PISO_APLICADO; COBERTURA_EXCESIVA (120 días hábiles) |
| GD-36 | RF-MOT-093, 095, 111 a 113; CI-02 | Importado. S1: DD 2, σ 12, F 20, 10 en camino desde la central. S2: DD 1, σ 8, F 8. Central: DD propia 0,5, σ 4, F 100, OC abierta 150 con llegada en 30 días hábiles. L_prov→CD 60; R_CD 20; E_CD 0; rutas LT 1, R 5; MOQ 50; múltiplo 50; red F-A | Fuente de S1 y S2: `bodega_central`. Fila central: L 60 (el prototipo usaba 1 o 2); σ_red 14,967; PI_esc 86; k 1,881; SS_red 55,661; S*_esc 356,661; IP_esc 288; rss (Paso 14): S 406,661; Q_bruta 118,661; q 150; QUIEBRE_ANTES_DE_ETA (12,67 < 30) |
| GD-37 | RF-MOT-114; P14 | A_disp 10; sin venta propia en la central; d 1; 2; 0,5; IP 2; 1; 0; N 6; 9; 4. Variantes: (a) A_disp 20. (b) Igual que el caso base con venta propia de la central DD 0,5 y rutas LT_tras 1 y R_tras 5 en todas las sucursales | T 3,714; x 2; 6; 2; REPARTO_INSUFICIENTE. (a) x 6; 9; 4. (b) N_CD = techo(0,5 × 6) = 3; T 3,25; x 1,25; 5,5; 1,625 y 1,625 para la central → enteros 1; 5; 2 y 2 para la central (sin traslado); coberturas 3; 3; 4 y 4 días hábiles |
| GD-38 | RF-MOT-115 | Origen: IP = F = 30, C 0, S 12. Destino: IP 2, S 10, DD 1, E 0, L 5. Ruta: fijo 15.000, variable 200. Cliente sustituto. (a) Margen 3.000. (b) Margen 8.000 | E 18; N 8; en riesgo; C_tras 16.600. (a) 7.500 < 16.600: sin traslado. (b) 20.000 > 16.600: traslado de 8 (TRASLADO_EXCESO_REACTIVO); compra del destino 0 |
| GD-39 | RF-MOT-100, 101; P10; CI-17 | Q_bruta 13; m 12; MOQ 12; IP 5: (a) F-A; (b) F-C, s_ref 15; (c) F-C, s_ref 20; (d) F-B. (e) Q_bruta 4, MOQ 12, IP ≤ s_ref; (f) igual con IP > s_ref. (g) MOQ 10, m 6, Q_bruta 3,85, u 0. (h) q 24 con f 12 | (a) 24. (b) 12. (c) 24. (d) 12. (e) 12. (f) 0, ESPERAR_MOQ. (g) 12. (h) 2 unidades de compra |
| GD-40 | RF-MOT-094, 105 | M 200.000; flete 15.000; obligadas $170.000; candidato F-A regular: IP 20, S 40, DD 4, v 2.000, m 5, MOQ 5, L 5, R 5, q_i 0. Variante: sin candidatos y obligadas con IP ≥ DD × (E + R + L) | Relleno de 15 u; costo $142; RELLENO_MONTO_MINIMO. Variante: ESPERAR_MONTO_MINIMO |
| GD-41 | RF-MOT-094, 106 | C_anual $36.000.000; M $1.500.000 | R_mín 11 días hábiles |
| GD-42 | RF-MOT-043, 075, 096; CI-32 | Árbol: periódico (Paso 8), CSL de tabla 0,95. (a) Política de proveedor `minimo_maximo` y de producto × sucursal CSL 0,99. (b) Crítico con política de segmento `contra_pedido`. (c) Descontinuado con política de producto `periodico`. (d) Política de proveedor × sucursal `minimo_fijo` M 2 | (a) Modo `minimo_maximo` (origen `proveedor`); CSL 0,99 (origen `producto_sucursal`); k 2,326. (b) `minimo_fijo` M 1. (c) `no_comprar`, NO_COMPRAR_CICLO_VIDA. (d) M 2 en esa sucursal, origen `proveedor_sucursal` |
| GD-43 | RF-MOT-120; P13; CI-28 | DD 0,8; F 5; T 2; C 0; sugerido 3. Ajustes: (a) +7 unidades; (b) nunca menos de 12; (c) alcance 30 días. Variantes: (d) C 2 con (b); (e) dos ajustes "nunca menos de 12" en el mismo par; (f) "5 unidades menos" | (a) 10. (b) Aporte 2, total 5. (c) Nivel 24, aporte 14, total 17. (d) IP 5, aporte 4, total 7. (e) Aportes 2 y 0; Q 5. (f) Aporte −5; Q 0 (piso 0) |
| GD-44 | RF-MOT-024, 150 | Línea abierta con saldo 24 de la OC X. (a) F(d−1) 4, VS(d) 3, F(d) 25. (b) F(d) 11. (c) Sin OC abierta, F(d) 25. (d) F(d−1) 4, venta base 3, venta especial 40, F(d) −15. (e) F(d−1) 4, venta base 3, venta especial 15, F(d) 0. (f) F(d−1) 4, venta 0, devolución física de 10 u, F(d) 14 | (a) R̂ 24; propuesta de recepción total con `clave_dedup` `recepcion_inferida:X:d`; tránsito de la línea 0 mientras está pendiente. (b) Recepción parcial de 10. (c) Sin propuesta; STOCK_SUBIO_SIN_OC. (d) Foto negativa: no se infiere (CA5). (e) VS 18; R̂ 14; recepción parcial de 14. (f) VS −10; R̂ 0; sin propuesta |
| GD-45 | RF-MOT-093, 110 | Empresa Gratis con 1 sucursal y rutas cargadas | 0 filas en `resultado_traslado`; toda fila con fuente `directa` o `contra_pedido`; sin Paso 12 |
| GD-46 | RNF-MOT-001; RF-MOT-001, 080, 133 | Una misma foto de entrada corrida dos veces, la segunda con las filas de entrada en otro orden | Resultados idénticos campo a campo, incluida `explicacion` (mismo hash) |
| GD-47 | RF-MOT-003 | Error forzado en los intentos 1, 2 y 3 | Corrida `fallida` con intento 3; `corrida_vigente_id` sin cambio; un solo `corrida.fallida` |
| GD-48 | RF-MOT-065 | v 10.000; precio 15.400; h 0,25; R 5; DD 2 | T = 5 / 264 años; CSL* 0,9913 → acotado a 0,99; no cambia el CSL usado |
| GD-49 | RF-MOT-145 (etapa 4; fuera de la suite de la etapa 1) | Datos de GD-22 con CSL simulado 0,98 | SS 33,921 (+24,9%); S 78,921; q 60; el resultado vigente no cambia |
| GD-50 | RF-MOT-146 | Segmento FA_VA con dos pares: el de GD-22 (Paso 8) y un producto nuevo (Paso 2). v 2.000; candidatas periódico rs, mínimo-máximo (MOQ 12, múltiplo 12) y contra pedido | Etiqueta "Se venden siempre y mueven mucha plata"; 1 par fuera (Paso 2: nuevo). Periódico: 34,666 u ($69.333), 4,40 pedidos al mes, 2,64 quiebres al año. Mínimo-máximo: 35,264 u ($70.528), 2,75 pedidos al mes, 1,65 quiebres al año. Contra pedido: $0, espera de 10 días hábiles por pedido. Recomendada: periódico (Paso 8) |
| GD-51 | RF-MOT-047, 140, 142 | Pesos de GD-08; configuración en la versión 1; vista previa con `valor_corte_a` 0,40; después, "Volver a la versión 1" | P2 pasa de V-A a V-B en la vista previa; la configuración y el resultado vigentes no cambian hasta confirmar; al confirmar se crea la versión 2 con su motivo y P2 queda V-B en la corrida siguiente sin histéresis; la vuelta crea la versión 3, igual a la 1, con motivo "vuelta a la versión 1: {motivo}" |
| GD-52 | RF-MOT-030; CI-10 | Mes m−1: venta V1 de 10 u. Mes m: venta V2 con líneas +12 y −1; devolución de 3 u con referencia a V1; nota de crédito de monto con línea de 2 u; guía de traslado de 5 u | x_{m−1} = 7; x_m = 11 (el prototipo, con su regla, da 10 y 13) |
| GD-53 | RF-MOT-012, 013 | OC enviada sábado 12-09-2026, recibida martes 15-09-2026. Proveedor sin días de pedido, modo periódico | L = 1. R = 5, E = 0, con el texto de R por defecto |
| GD-54 | RF-MOT-151, 150 | (a) Productos X e Y con el mismo `codigo_proveedor` del proveedor P. (b) X con D̄ 10 en los 6 meses previos y 0 en los 2 últimos meses cerrados; Y de la misma familia y marca con primera disponibilidad en el mes en que X dejó de vender y media mensual 6. (c) Igual que (b) con media de Y 4 | (a) Propuesta `producto_equivalencia.crear` (factor 1, intercambiable) y REEMPLAZO_CANDIDATO en ambas filas. (b) Propuesta (6 ≥ 0,5 × 10). (c) Sin propuesta |
| GD-55 | RF-MOT-121 | Regla recurrente de grupo "nunca menos de 12", cada 1 día corrido, filtro proveedor P, `proxima_ejecucion` = D; productos A (de P, IP 7, sugerido 3) y B (de otro proveedor). Variantes: (a) `proxima_ejecucion` 01-11-2026, cada 7 días corridos, D 20-11-2026; (b) `fecha_fin` anterior a D | Ajuste solo para A con aporte 2 y total 5; ninguno para B; `proxima_ejecucion` = D + 1 día corrido. (a) Se ejecuta y la nueva es el 22-11-2026. (b) No se ejecuta y la regla queda `activa` = falso |
| GD-56 | RF-MOT-055, 093, 111 | Red con central. Producto F-D en S3 y F-A en la red, V-B, no crítico, espera aceptada 48 h. (a) Ruta central → S3 de 1 día hábil. (b) Ruta de 3 días hábiles. (c) Igual que (a) pero crítico. (d) Producto importado en S4, sin ruta definida central → S4 | (a) Fuente `bodega_central` sin stock local: `contra_pedido`, motivo VIA_CENTRAL, demanda sumada a la central. (b) `directa` (72 h > 48 h). (c) `directa` (un crítico no va sin stock local). (d) L_tras 1, R_tras 5 y bandera RUTA_POR_DEFECTO |
| GD-57 | RF-MOT-143 | OB14: espera 0,2; sustituto 0,5; se va 0,3. Variante: espera 0,5; sustituto 0; se va 0,5 | `censura_factor_c` 0,55; `cliente_ante_quiebre` `sustituto`; f_p de 0,3 a 0,8; `p_perdida_*` sin cambio. Variante: c 0,5; empate entre espera y se va → `se_va`; f_p de 0,5 a 0,5 |
| GD-58 | RF-MOT-143 | Tabla de CSL por defecto; H_año 264; R 5. (a) Números para OB15. (b) OB15: importante 2 quiebres al año; secundario sin respuesta. (c) OB15: secundario 4 quiebres al año | (a) `quiebres_importante` 2,64; `quiebres_secundario` 5,28. (b) CSL_N 0,9621; Δ 0,0121; F-A × V-A 0,9621; F-A × V-B 0,9821; F-B × V-A 0,9121; F-B × V-B 0,9621; las demás sin cambio. (c) CSL_N 0,9242; Δ 0,0242; F-A × V-C 0,99 (acotado); F-B × V-C 0,9742; F-C/F-D × V-A 0,8742, × V-B 0,9242 y × V-C 0,9242; crítico y central sin cambio |
| GD-59 | RF-MOT-094, 105 | M 200.000; flete 15.000; obligadas por $100.000, una con IP 2, q 10, DD 2, E 0, R 5, L 5; sin candidatos. Variante: obligadas por $120.000, una crítica F-A con IP 0, q 48, DD 4, E 0, R 5, L 5 | G 100.000 > 0; esa obligada no alcanza (2 < 2 × 10) → MONTO_MINIMO_NO_ALCANZADO con las opciones "pagar el flete de $15.000" y "esperar al {o2}". Variante: G 80.000; IP 0 < 4 × 10 aunque 0 + 48 ≥ 40 (q no cuenta: es lo que no se pide al esperar) → MONTO_MINIMO_NO_ALCANZADO y q 48 se mantiene |
| GD-60 | RF-MOT-105 | Datos de GD-40 con flete 100 | Δ 15 y G ≤ 0, pero costo del relleno $142 ≥ $100 → sin relleno; texto "Te conviene pagar el flete: adelantar cuesta $142" |
| GD-61 | RF-MOT-115 | Origen: IP = F = 30, C 0, S 12, DD 0,5. Destino: IP 6, S 10, DD 1, E 0, L 5. Ruta: fijo 0, variable 10. v 10.000; h 0,25 | E_i 18; N 4; destino sin riesgo (6 ≥ 5) → proactivo; q 4; t_i 36; C_tras 40 < 10.000 × 4 × 0,25 × 36 / 264 = 1.363,6 → traslado de 4 (TRASLADO_EXCESO_PROACTIVO); compra del destino 0 |
| GD-62 | RF-MOT-074, 075, 131 | Política de producto `no_comprar` con motivo "liquidar el stock"; IP 10; DD 0,5 | Modo `no_comprar`; sugerido 0; motivo NO_COMPRAR_POLITICA con su texto; 20 días hábiles para agotar; `origen_politica` `producto` |
| GD-63 | RF-MOT-095 | Producto nacional; proveedor sin días de pedido; L 65; DD 1; σ_m 10; CSL 0,95; MOQ 1; múltiplo 1; F-A; F = IP = 90; sin líneas abiertas | Paso 14 por L ≥ 60: rss; PLAZO_LARGO; CICLO_EMBARQUE_SIN_DATO; R 5; E 0; PI 70; λ 70 (normal); SS 29,343; s 99,343; Q_lote 5; S 104,343; Q_bruta 14,343; q 15; QUIEBRE_ANTES_DE_ETA (60,657 < 65) |
| GD-64 | RF-MOT-013 | Proveedor con `cada_dias_habiles` 10; calendario de prueba; D martes 15-09-2026. (a) Última OC enviada el lunes 07-09-2026. (b) Sin OC enviadas | (a) o1 22-09-2026; E 3; o2 06-10-2026; R 10. (b) Ancla 16-09-2026; o1 16-09-2026; E 0; o2 01-10-2026; R 10 |
| GD-65 | RF-MOT-001 | Error forzado en filas de una corrida. (a) 2 de 200 filas. (b) 2 de 150 filas | (a) Fracción 0,01, que no supera `motor_error_filas_max_fraccion`: corrida `exitosa`; las 2 filas con sugerido 0, `es_referencial` y ERROR_CALCULO. (b) 0,0133 > 0,01: corrida `fallida` (RF-MOT-003) |
| GD-66 | RF-MOT-041, 082 | Kit virtual K, crítico, 30 u al mes, con política de producto `periodico`; productos P1 a P6 de GD-08 | K: `no_comprar`, NO_COMPRAR_KIT, sugerido 0, sin clase de valor; P1 a P6 con las mismas clases de GD-08 |
| GD-67 | RF-MOT-035, 036, 086 (§3.4, meses por mes) | 12 meses cerrados de granularidad `mes`, sin fotos de stock: 10 meses con 10 u, 1 mes con 40 u (una fila) y 1 mes con 0; D̄ 10 | Sin propuesta `venta.marcar_especial`; días DESCONOCIDO, ningún mes censurado; x_m = suma del mes; winsorización con M⁺ 10, MAD⁺ 0, escala 5 y Tope⁺ 25: el mes de 40 queda en 25; n_lineas = 11 (1 por mes con venta) |
| GD-68 | RF-MOT-040 | Producto con 12 meses cerrados, todos censurados, sin clase aplicada; V-B | m3, m6 y m12 nulos; F-D aplicada con CLASE_EN_OBSERVACION; no entra a los Pasos 5 ni 6; CSL 0,90 (fila F-C y F-D × V-B); u 0,5 |
| GD-69 | RF-MOT-105 | Datos de GD-40 con D lunes 07-09-2026 y vida útil del candidato de 20 días corridos; obligadas cubiertas hasta el pedido siguiente. Variante: vida útil 40 | n_vida = dh(07-09, 17-09) = 8; Δ_vida = piso_a_multiplo(4 × 8 − 20, 5) = 10; Δ 10; G 10.000 > 0 → sin relleno y ESPERAR_MONTO_MINIMO. Variante: n_vida 13; Δ_vida 30; Δ 15, como GD-40 |
| GD-70 | RF-MOT-001, 004 | S1 con foto del jueves 17-09-2026; S2 con foto del martes 15-09-2026; calendario de prueba | `fecha_datos` 17-09-2026; filas de S1 sin bandera; filas de S2 calculadas con la foto del 15-09 y con DATOS_ANTIGUOS (2 días hábiles > 1); texto "Sucursal S2: los datos de stock son del 15-09-2026" |

---

## 4. Requisitos no funcionales propios

#### RNF-MOT-001 · Determinismo

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** con la misma foto de entrada, la misma configuración y la misma versión del código, el motor da exactamente el mismo resultado, en cualquier máquina y en cualquier orden de las filas de entrada.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El motor no debe usar números aleatorios, el reloj, el orden de llegada de las filas ni el orden de iteración de estructuras sin orden; todo orden debe tener desempate explícito (por código o por id).
  2. **CA2 (ubicuo).** La bisección del reparto debe usar 100 iteraciones fijas y los redondeos deben seguir las reglas N1 a N6 de §3.0.
  3. **CA3 (ubicuo).** Dos corridas con la misma foto de entrada deben dar filas idénticas campo a campo, incluida la explicación (GD-46).
  4. **CA4 (ubicuo).** Cada corrida debe guardar `version_motor`; un cambio de versión que altere resultados debe ir acompañado de su fila en §3.19 o de un caso dorado nuevo.
- **Fuentes:** [ESP Motor] (pruebas); [PMC §6.5] (aritmética determinista del motor secundario); [A:canal_digital/numeros.py:1-9].

#### RNF-MOT-002 · Aritmética exacta en las decisiones de corte

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** las decisiones que asignan una letra o cruzan un umbral no deben depender del error de redondeo de los números de punto flotante.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El Pareto de valor, las comparaciones de fracciones con sus umbrales (meses censurados, censura de la ventana, semáforo, cliente principal) y el redondeo a múltiplo deben calcularse con fracciones o decimales exactos (N4).
  2. **CA2 (ubicuo).** Un producto cuyo acumulado antes es exactamente igual al corte (0,80 × total) debe quedar en la clase siguiente, sin importar el orden de suma (GD-08).
- **Fuentes:** [A:canal_digital/clasificacion.py:26-28]; [A:canal_digital/numeros.py:1-9].

#### RNF-MOT-003 · Unidades de tiempo verificadas

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** ninguna fórmula debe recibir una duración en días corridos donde espera días hábiles. Es la causa del primer error del prototipo.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Todo parámetro y campo de duración debe llevar en su nombre el sufijo `_dias_habiles` o `_dias_corridos` (00 §3.1), y las funciones del motor deben recibir las duraciones con un tipo que distinga ambas.
  2. **CA2 (ubicuo).** Una prueba automática debe correr los casos de plazo, R, E y H con un calendario de lunes a jueves y fallar si algún resultado coincide con el de contar días corridos.
- **Fuentes:** [EXP §4.1] ("un test automático que falle si LT, R o σ no están en días hábiles"); [EXP §12 brecha 1].

#### RNF-MOT-004 · Explicación generada desde los intermedios

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el texto de la explicación nunca recalcula: se arma con los valores guardados de la fila, para que texto y números no puedan contradecirse.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El generador de explicaciones debe recibir solo la fila guardada y la configuración de la corrida, y no debe tener acceso a los datos de entrada.
  2. **CA2 (ubicuo).** Una prueba debe comparar cada valor de `valores{}` con el campo de la fila que lo originó (RF-MOT-133.CA4).
- **Fuentes:** [PMC §8.2]; [A:canal_digital/paso_a_paso.py:1-7].

#### RNF-MOT-005 · Motor como biblioteca de funciones puras

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el cálculo vive en el paquete del motor como funciones puras sobre tablas en memoria, sin acceso a la base de datos; el trabajador (06) carga la foto de entrada y guarda el resultado. Así los casos dorados corren sin base de datos.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Las funciones del motor no deben leer ni escribir la base de datos, archivos ni la red; deben recibir la foto de entrada y la configuración, y devolver las filas de resultado, clasificación, plazos, traslados y propuestas.
  2. **CA2 (ubicuo).** Las funciones del motor no deben modificar los datos que reciben.
  3. **CA3 (ubicuo).** Toda la suite de §3.19 y §3.20 debe correr sin base de datos.
- **Fuentes:** [ESP Arquitectura] (monorepo con `packages/engine`; motor en Python con Polars); [A:canal_digital/reposicion.py:1-5] (funciones puras); 06.

---

## 5. Datos que usa y produce

**Usa** (entidades de 00 §5; los campos marcados con * son pedidos nuevos a su dueño, ver §6):

| Entidad | Para qué | Campos |
|---|---|---|
| `empresa` | Corrida vigente, estado | `corrida_vigente_id`, `estado` |
| `sucursal` | Calendario, rol, red | `rol`, `activa`, `vende_al_publico`, `prioridad_reparto`, `region_codigo`, `comuna` |
| `producto` | Estados, crítico, costos, unidad | `estado_ciclo_vida`, `es_critico`, `es_estacional_declarado`, `es_kit_virtual`, `es_importado`, `es_fraccionable`, `costo_unitario_clp`, `precio_venta_clp`, `proveedor_principal_id`, `familia`, `marca`, `descripcion`, `venta_mensual_esperada`, `vida_util_dias_corridos`, `historia_desde`, `estado_unidad`, `senales_unidad` |
| `producto_equivalencia` | Reemplazos | `producto_antiguo_id`, `producto_nuevo_id`, `factor`, `es_intercambiable`, `fecha_desde` |
| `proveedor` | Plazo declarado, mínimos, importado | `plazo_declarado_dias_habiles`, `monto_minimo_clp`, `costo_flete_clp`, `es_importado`, `acepta_pedidos`, `entrega_solo_en_central`, `revision_defecto_dias_habiles`, `oc_tolerancia_cierre_fraccion` |
| `producto_proveedor` | Unidades y compra | `es_principal`, `factor`, `moq`, `multiplo`, `costo_compra_clp`, `codigo_proveedor`, `unidad_compra`, `fecha_desde` |
| `calendario`, `feriado`, `dia_especial` | Días hábiles, a través de las funciones de RF-DAT-023 | `dias_semana_atencion`, `abre_feriados`; `tipo`, `region_codigo`, `comuna`; `es_cerrado` |
| `dia_pedido_proveedor` | R y E | `dias_semana`, `cada_dias_habiles`, `hora_corte` |
| `ruta_traslado` | Red | `plazo_dias_habiles`, `dias_despacho`, `ciclo_despacho_dias_habiles`, `costo_fijo_clp`, `costo_variable_clp` |
| `carga_archivo` | Foto de entrada y disparo | `estado`, `fecha_datos`, `sucursal_id`, `tipo`, `envio_id` |
| `venta` | Demanda | `fecha`, `cantidad`, `tipo_documento_origen`, `numero_documento`, `documento_referencia`, `cliente_ref`, `es_venta_especial`, `granularidad` |
| `mapeo_documento` | Efecto en demanda | `tipo_documento_origen`, `efecto` |
| `foto_stock`, `comprometido` | Posición, censura | `fecha_datos`, `stock_fisico`, `tipo_stock`, `stock_consignacion`; `cantidad` |
| `orden_compra`, `orden_compra_linea` | Tránsito, plazo, borrador, monto mínimo | `estado`, `fecha_envio`, `fecha_confirmada`, `cantidad`, `cantidad_recibida`, `cantidad_cancelada`, `fecha_esperada`, `es_atrasada` |
| `recepcion`, `recepcion_linea` | Plazo, censura | `fecha_recepcion`, `origen`, `cantidad` |
| `traslado`, `traslado_linea` | Tránsito de red | `estado`, `cantidad_enviada`, `cantidad_recibida` |
| `politica_asignada` | Política efectiva | todos |
| `ajuste_manual`, `regla_recurrente` | Cálculo de ajustes | `modo`, `valor`, `estado`, `filtros`, `cada_dias_corridos`, `proxima_ejecucion`, `fecha_fin` |
| `plan` (vía C6) | Funciones habilitadas | `red_multisucursal`, `abastin_permanente` |

**Produce:**

| Entidad | Campos (los nuevos respecto de 00 §5.4 van con *) |
|---|---|
| `configuracion_motor` | `version`, `vigente_desde`, `parametros` (tabla de §3.16), `motivo`, `creado_por` |
| `corrida_motor` | `tipo`, `estado`, `fecha_datos`, `configuracion_version`, `intento`, `iniciada_en`, `terminada_en`, `error`, `disparada_por`, `disparo`* (`envio`, `carga`, `configuracion`, `maestro`, `plan`, `propuesta`, `manual`, `vista_previa`, `reintento`; RF-MOT-002), `version_motor`*, `foto_entrada`* (carga_ids y versiones), `parametros_vista_previa`* (solo vista previa) |
| `clasificacion` | `producto_id`, `sucursal_id`, `mes`, `clase_frecuencia`, `clase_valor`, `patron_demanda`, `es_estacional`, `es_nuevo`, `es_sin_movimiento`, `clase_candidata` y `meses_repetida` por eje*, `meses_con_venta_3`*, `meses_con_venta_6`*, `meses_con_venta_12`* (m3, m6 y m12; nulos sin meses confiables), `adi`*, `cv2`*, `cliente_max_fraccion`*, `clase_frecuencia_red`*, `clase_valor_sucursal`*, `ic_ultimo_anio`*, `temporada`* (meses calculados, RF-MOT-045) |
| `plazo_medido` | `proveedor_id`, `sucursal_id` (nulo = proveedor), `mediana_dias_habiles`, `sigma_dias_habiles`, `p90_dias_habiles`, `cv`*, `recepciones_validas`, `oc_abiertas_censuradas`*, `fuente`, `corrida_id` |
| `resultado_motor` | C2 más los campos de RF-MOT-130 |
| `resultado_traslado` | `corrida_id`, `producto_id`, `sucursal_origen_id`, `sucursal_destino_id`, `cantidad`, `motivo` |
| `propuesta` | Tipos `recepcion.confirmar_inferida`*, `venta.marcar_especial`*, `producto.marcas`*, `producto_equivalencia.crear`* con `origen` = `motor` y `clave_dedup` (RF-MOT-150); tipos `politica_asignada.guardar`* y `configuracion_motor.crear_version`* con `origen` = `abastin` |
| `ajuste_manual` | `aporte` y `cantidad_resultante` (los escribe el motor en cada corrida, §3.13) |
| `configuracion_motor` (desde el onboarding) | Versión con `censura_factor_c`, `cliente_ante_quiebre`, `factor_perdida_bajo`, `factor_perdida_alto` y la tabla de CSL que propone RF-MOT-143, una vez confirmada |

---

## 6. Interfaces

**Define y publica:**
- C2 `resultado_motor` hacia 04 y 05 (RF-MOT-130), con los campos agregados.
- C3 explicación hacia 04 y 05 (RF-MOT-133), con su catálogo de pasos y plantillas.
- C9 simulación de opciones hacia 05 (RF-MOT-146), con las etiquetas en palabras de cada segmento.
- Conversión de las respuestas OB14 y OB15 y los quiebres al año que muestra OB15 hacia 05 (RF-MOT-143).
- Tabla única de disparos de corridas (RF-MOT-002) hacia 01, 02, 04, 06 y 07.
- `resultado_traslado` hacia 04 (RF-MOT-114, RF-MOT-115).
- `clasificacion` hacia 04 (filtros) y 05.
- Plazo vigente por proveedor × sucursal hacia 04, para la fecha esperada y el atraso de RF-COM-020 (RF-MOT-052).
- Función de redondeo (RF-MOT-101) y algoritmo de relleno (RF-MOT-105) para que 04 los aplique al armar y editar OC.
- Propuestas del motor hacia el mecanismo C4 de 05 (RF-MOT-150).
- Eventos `corrida.exitosa`, `corrida.fallida` y `proveedor.plazo_mayor` (C8).
- Catálogos de motivos y banderas (RF-MOT-131, RF-MOT-132).

**Consume:**
- C1 datos aceptados (02), con la granularidad de cada mes de ventas; maestros, días de pedido, rutas y mapeo de documentos (02).
- Regla única de día hábil y sus funciones `es_dia_habil`, `dias_habiles_mes` y `dias_habiles_entre` (02 RF-DAT-023), y si un año no tiene feriados (RF-DAT-021.CA5).
- Costo vigente de cada producto (02 RF-DAT-016) y estado de la unidad (02 RF-DAT-015).
- Pedido de corrida por envío y al completar la carga inicial (02 RF-DAT-076, RF-DAT-080.CA4).
- C5 estado de compras (04): líneas de OC con estado y saldo, recepciones, traslados enviados, productos en borrador, ajustes y reglas recurrentes vigentes.
- C6 funciones habilitadas (01): `red_multisucursal`, `abastin_permanente`.
- C7 contexto de empresa (06) para que la API entregue a cada rol solo sus filas.
- Ejecución en el trabajador, espera entre reintentos y monitoreo (06); modelo físico (07).

**Pedidos a otros capítulos** (necesarios para la etapa 1):

| Para | Pedido |
|---|---|
| 02 | RF-DAT-023.CA2: definir H_año como la suma de los H_m de los 12 meses cerrados que terminan en el último mes cerrado antes de la fecha de datos (ventana móvil de §3.2), no el año calendario |
| 02 | RF-DAT-076: pedir la corrida con la fila 1 o 2 de RF-MOT-002 (`disparo` `envio` o `carga`); las demás solicitudes de corrida de 02 (RF-DAT-011.CA5, 012, 017, 018, 020, 022) usan la fila 4 (`maestro`) |
| 04 | Usar la función de redondeo con u = 0 para toda cantidad cambiada por una persona; mostrar `cantidad_relleno` como opción al armar la OC; aplicar la confirmación de `recepcion.confirmar_inferida` por OC y día; no confundir el "exceso" del indicador (00 §4.3) con el "excedente para traslado" de RF-MOT-115; tomar el aporte y la Q de §3.13 sin repetir sus fórmulas; en RF-SUG-001.CA5, encolar el "Recalcular" con una corrida en curso (RF-MOT-002.CA4) |
| 05 | Presentar las propuestas del motor y C9 sin inventar números; convertir OB14 y OB15 con RF-MOT-143 (OB14 no cambia `p_perdida_*`: fija `censura_factor_c`, `cliente_ante_quiebre` y f_p); mostrar las etiquetas de segmento de RF-MOT-146; preguntar la venta esperada de los nuevos y la marca crítico |
| 06 | Correr en cada cambio las pruebas de §3.19 y §3.20 como puerta de publicación; dar al trabajador la espera entre reintentos; encolar corridas solo por la tabla de RF-MOT-002 (no por cada `carga.aceptada`) |
| 07 | Modelar los campos nuevos de §5, la foto de entrada de la corrida y el enum de `corrida_motor.disparo` de RF-MOT-002; crear la corrida al cerrar un envío (todas sus cargas en estado final), no al aceptar cada carga; con un cambio de configuración, corrida `manual` |

---

## 7. Auditoría y avisos

**Acciones auditadas** (mecanismo de 06):
- Creación de una versión de `configuracion_motor`, incluida la vuelta a una versión anterior: antes, después, motivo y autor.
- Creación, cambio y borrado de una `politica_asignada`: antes, después, motivo y autor.
- Confirmación de una vista previa (qué versión creó) y pedido de "Recalcular" (`disparada_por`).
- Toda acción de un super-admin con acceso de soporte sobre estas entidades, con su `acceso_soporte_id`.
- La resolución de las propuestas del motor la audita el mecanismo de 05 y el dueño de la entidad que cambia.

**Eventos emitidos** (00 §10.3):

| Evento | Cuándo | Avisa a |
|---|---|---|
| `corrida.exitosa` | Corrida diaria o manual exitosa (RF-MOT-003.CA1) | Usuarios de la empresa según preferencia; a quienes subieron las cargas del envío o la carga liberada, el texto de RF-MOT-004.CA4 |
| `corrida.fallida` | Reintentos agotados (RF-MOT-003.CA3) | Super-admin (alerta); usuarios con la fecha del último cálculo bueno |
| `proveedor.plazo_mayor` | RF-MOT-054.CA2 (solo con `abastin_permanente`) | Compradores y Administradores |

---

## 8. Decisiones abiertas y propuestas

**Preguntas para el fundador.** Cada requisito ya está escrito con el valor recomendado; si el fundador elige otro, se cambia el valor sin rehacer el diseño.

| # | Pregunta | Valor recomendado (usado en el capítulo) | Dónde |
|---|---|---|---|
| F-01 | Si un proveedor acepta pedidos cualquier día, ¿se repone por defecto cada 5 días hábiles (periódico) o a diario (mínimo-máximo)? | Periódico con R = 5; mínimo-máximo solo si la pyme lo asigna [EXP §2.10 Paso 8] | RF-MOT-013, 071, 089 |
| F-02 | Mientras la pyme no diga qué hace su cliente ante un quiebre (OB14), ¿qué suponemos? | `cliente_ante_quiebre` = `sustituto` y c = 0,5 hasta que responda; después, la conversión de RF-MOT-143 [PROPUESTA] | RF-MOT-033, 086, 087, 115, 143 |
| F-03 | Con semáforo rojo, ¿mostramos un número referencial o ningún número? | Número referencial que se confirma línea por línea | RF-MOT-081 |
| F-04 | Un producto nuevo sin venta esperada ni análogos, ¿cuántas unidades mantiene? | 1 unidad, con aviso para que la pyme diga cuánto espera vender [PROPUESTA] | RF-MOT-083 |
| F-05 | En el Paso 5, sin precio de venta, ¿stock de 1 o contra pedido? | Stock de 1, con bandera MARGEN_SIN_DATO [PROPUESTA] | RF-MOT-086 |
| F-06 | ¿Cuánto guarda la central para su propio mesón cuando no alcanza para todas las sucursales? | Lo mismo que una sucursal para un ciclo de despacho: DD propia × (plazo + ciclo de traslado), sin colchón [PROPUESTA] | RF-MOT-114 |
| F-07 | Cuando una persona cambia una cantidad, ¿se redondea a la caja del proveedor? | Sí, siempre hacia arriba, para no quedar bajo lo pedido [PROPUESTA] | RF-MOT-101, 120 |
| F-08 | En contra pedido, ¿el motor pide lo ya vendido que no está ni en bodega ni en camino? | Sí (el motor secundario siempre daba 0) [PROPUESTA] | RF-MOT-072 |
| F-09 | El mínimo fijo, ¿completa hasta M cuando la posición baja de M? | Sí (el motor secundario pedía M solo con posición ≤ 0) [PROPUESTA] | RF-MOT-073 |
| F-10 | ¿Aceptas los rangos de los parámetros de §3.16 marcados como propuesta? | Los de la tabla | RF-MOT-140 |
| F-11 | ¿Sobre qué porcentaje de filas con error se considera fallida una corrida? | Más del 1% (`motor_error_filas_max_fraccion` = 0,01): 2 errores de 200 filas todavía es una corrida exitosa (GD-65) [PROPUESTA] | RF-MOT-001 |
| F-12 | El plazo, ¿se mide por OC (ponderando sus recepciones parciales) y con OC de los últimos 24 meses? | Sí: una observación por OC y ventana de 24 meses [PROPUESTA] | RF-MOT-050 |
| F-13 | La priorización cuando no alcanza la caja (la investigación la pone en la etapa 1, brecha 26), ¿va en la etapa 1 o con el tope de presupuesto en la 4? | Etapa 4, junto con el tope de presupuesto que el fundador puso en esa etapa; 04 deja sus pantallas (RF-SUG-016, RF-SUG-017) en la misma etapa. Si el fundador la adelanta, la lista priorizada con total acumulado pasa a la etapa 1 como vista de 04, sin cambiar ningún número del motor, y RF-MOT-203 conserva solo el tope automático y el open-to-buy | §10 (RF-MOT-203); 04 RF-SUG-016 y RF-SUG-017 |
| F-14 | ¿Quieres en la etapa 1 una meta de fill rate ("quiero atender el 98% de lo que me piden") convertida a k? | No: en la etapa 1 se muestra el fill rate estimado; la meta queda para después | RF-MOT-064, §10 |
| F-15 | Regla del cliente en ventas especiales: ¿basta con que un cliente explique más de la mitad del mes, o además su compra del mes debe superar un mes normal? | Además debe superar un mes normal, para no marcar productos que vende un solo cliente cada mes [PROPUESTA] | RF-MOT-035 |
| F-16 | Detección de reemplazos: ¿aceptas las dos reglas (mismo código del proveedor; caída de uno y partida del otro en la misma familia y marca)? | Sí, con `reemplazo_meses_sin_venta` = 2 y `reemplazo_volumen_min_fraccion` = 0,5 [PROPUESTA] | RF-MOT-151 |
| F-17 | Estacionales: ¿hasta cuántos días antes del fin de temporada tiene sentido recibir? | 10 días hábiles de venta mínima (`estacional_venta_min_dias_habiles`) [PROPUESTA] | RF-MOT-084 |
| F-18 | Cuando la pyme dice cuántos quiebres al año acepta (OB15), ¿fijamos el mismo servicio a todo el grupo o movemos el grupo conservando sus diferencias? | Mover cada grupo en la misma cantidad desde su celda de referencia (F-A × V-A para los importantes; F-C/F-D × V-C para los secundarios), acotado a [0,80; 0,99], para que los baratos que se venden siempre sigan con más servicio [PROPUESTA] | RF-MOT-143 |
| F-19 | ¿Quieres en la etapa 1 un simulador "¿qué pasa si?" (cambiar servicio, días de pedido o plazo y ver el efecto sin guardar)? | No: queda para la etapa 4 (RF-MOT-145). En la etapa 1 están la vista previa de la configuración (RF-MOT-142) y la simulación de opciones del onboarding (RF-MOT-146). Si lo quieres antes, 04 le da pantalla y 07 su ruta [PROPUESTA] | RF-MOT-145 |
| F-20 | Al completar el monto mínimo con productos que vencen, ¿qué parte de su vida útil puede cubrir lo adelantado? | La mitad (`relleno_vida_util_max_fraccion` = 0,5) [PROPUESTA] | RF-MOT-105 |
| F-21 | ¿Guardamos desde la etapa 1 una foto mensual del cálculo (25 meses), que solo sirve para medir más adelante el error del pronóstico (RF-MOT-209, que no está en la lista del fundador)? | Sí: cuesta poco espacio y no se puede reconstruir después. Si no la quieres, RF-MOT-003.CA5 sale de la etapa 1 y se quitan `retencion_foto_mensual_meses` y su excepción de la purga [PROPUESTA] | RF-MOT-003.CA5, RF-MOT-209; 06 RF-SEG-031 |

**Pedidos al editor de 00** (cambios al contrato que este capítulo necesita). Estado al 01-11-2026: E-01 a E-10 quedaron resueltos en 00 versión 2 (§4.2, §4.4, §5.4, §6.3, §6.4, §8.1, §8.2, §10.2 y §10.3); la tabla se conserva como registro.

| # | Pedido | Motivo |
|---|---|---|
| E-01 | Corregir en 00 §8.2 el texto de `frecuencia_umbrales` (dice "C si (m6 = 3 y m3 ≥ 2) o m12 > 6") por la regla por intervalos de RF-MOT-040: "A si m6 ≥ a; B si b ≤ m6 < a; C si c ≤ m6 < b y (m3 ≥ c_m3 o m12 > c_m12); D el resto; por defecto (5, 4, 3, 2, 6)". 00 §4.7 ya está bien | El fundador decidió la regla del prototipo [ESP Motor]; el código exige m6 = 3 [B:motor/parametros.py:90-93]. Con el texto de §8.2, el trío (0, 2, 12) sería C; con la regla del prototipo es D. Los intervalos dan lo mismo con los valores por defecto y no dejan huecos al editar los umbrales (RF-MOT-040, GD-07) |
| E-02 | Dar de alta en 00 §8.2 las claves nuevas: `censura_ventana_max_dias_habiles`, `estacional_meses_temporada`, `estacional_venta_min_dias_habiles`, `nuevo_analogos_min`, `nuevo_analogos_max`, `nuevo_credibilidad_k`, `reemplazo_meses_sin_venta`, `reemplazo_volumen_min_fraccion`, `plazo_atipico_k`, `plazo_ventana_meses`, `cliente_ante_quiebre`, `contra_pedido_costo_extra_clp`, `relleno_vida_util_max_fraccion` (nivel E) y `motor_error_filas_max_fraccion` (nivel P), con los valores de §3.16. Las claves de unidad dudosa no van: son de 02 (`unidad_margen_min`, `unidad_margen_max`, `unidad_textos_sospechosos`) | Regla de oro 3 de 00: ningún número suelto |
| E-03 | Permitir en `politica_asignada` un `modo` vacío cuando la política fija solo parámetros (CSL, piso), y fijar el formato de `segmento_codigo` ("F{A..D}_V{A..C}" o "CRITICO") | RF-MOT-075 resuelve cada campo por separado |
| E-04 | Agregar a §5.4 los campos nuevos de `clasificacion`, `plazo_medido`, `corrida_motor` (incluido `disparo` con sus valores de RF-MOT-002) y `resultado_motor` listados en §5 | C2 es contenido mínimo; 03 agrega campos |
| E-05 | Resuelto en la versión 2 de 00: los campos que este capítulo pedía a 02 ya están en §5.2 y §5.3 (`region_codigo`, `es_fraccionable`, `venta_mensual_esperada`, `entrega_solo_en_central`, `estado_unidad`, `foto_stock.tipo_stock`, `es_kit_virtual`, `vida_util_dias_corridos`) | — |
| E-06 | Registrar los tipos de propuesta `recepcion.confirmar_inferida` (una por OC y día, con `clave_dedup`), `venta.marcar_especial`, `producto.marcas` y `producto_equivalencia.crear` | RF-MOT-150 |
| E-07 | Anotar en el glosario (§4.4) que el intervalo de protección del modo periódico es PI = E + R + L, con E = 0 cuando el día hábil siguiente es día de pedido | RF-MOT-013 |
| E-08 | Anotar en 00 §8.1 que, según 00 y el fundador, σ_L no entra al cálculo en la etapa 1 aunque [EXP §2.10 Paso 14] la active con 10 recepciones | RF-MOT-053.CA2, RF-MOT-095.CA5 |
| E-09 | 00 §6.3, transición `validando → aceptada`: "Emite `carga.aceptada`; la corrida la pide 02 por envío (RF-DAT-076, RF-MOT-002)". 00 §6.4, alta en `en_cola`: "sistema, según la tabla de disparos de RF-MOT-002". 00 §10.3, `carga.aceptada`: quitar "dispara una corrida" | Una sola corrida por envío y ninguna con la carga inicial incompleta (RF-DAT-076, RF-MOT-002) |
| E-10 | 00 §4.2: anotar que H_año son los 12 meses cerrados móviles que terminan en el último mes cerrado (03 §3.2) | Las fórmulas anuales deben dar lo mismo en todos los capítulos |

---

## 9. Trazabilidad

| Decisión del fundador [ESP] | Requisitos |
|---|---|
| Reutilizar lo que funciona del prototipo | RF-MOT-031, 036, 037, 040, 050, 052, 062, 070, 073, 120, 131 a 133, 140, 155 |
| Calendario por empresa y sucursal; todo en días hábiles | RF-MOT-010 a 013, RNF-MOT-003 |
| Posición de inventario única; atrasadas avisan; recepciones marcadas o inferidas | RF-MOT-020 a 024 |
| Demanda corregida por días censurados | RF-MOT-032 a 034 |
| Plazo por mediana con al menos 3 recepciones y variabilidad guardada | RF-MOT-050 a 053 |
| Política explícita por producto; se elimina "solo A y B compran" | RF-MOT-074, RF-MOT-080 a 096 |
| Cuatro modos asignables; gana lo más específico | RF-MOT-070 a 073, 075, 076 |
| Poisson si λ < 10 | RF-MOT-063, 088 |
| Días de pedido reales | RF-MOT-013, 055 |
| Nivel de servicio explicado con quiebres al año, por frecuencia y valor, crítico | RF-MOT-043, 060, 061, 064, 091, 143 |
| Unidades de compra, factor, MOQ, múltiplos y redondeo | RF-MOT-100 a 102 |
| Relleno del monto mínimo solo si conviene | RF-MOT-094, 105, 106 |
| Red del plan Pago; apagada en Gratis | RF-MOT-093, 110 a 115 |
| Calidad de datos: cuarentena, semáforo, documentos, ventas especiales, estacionales | RF-MOT-001, 030, 035, 045, 081, 125, 150 |
| Segmentación en tres ejes, crítico, sin XYZ, histéresis, meses censurados, cortes con vista previa | RF-MOT-040 a 047, 142, 146 |
| Abastin recomienda con el árbol determinista; la recomendación sale de reglas deterministas y la IA no inventa números | RF-MOT-080, 133, 143, 146 |
| Dos errores confirmados corregidos | RF-MOT-012, 112, 156 (CI-01, CI-02) |
| Mismo resultado que el prototipo donde no hay cambio; cada corrección con su prueba | RF-MOT-155, 156, 160 |
| Cálculo en segundo plano; se conserva el último cálculo bueno | RF-MOT-002 a 004 |
| Mejoras del motor en la etapa 4 | §10 |

---

## 10. Etapas posteriores

En las etapas 2 y 3 el motor no cambia: los conectores (E2) entregan datos por el mismo contrato C1, y los canales de Abastin (E3) leen C2 y C3. Las mejoras del motor son de la etapa 4 [ESP Etapas]:

| ID | Etapa | Plan | Requisito |
|---|---|---|---|
| RF-MOT-145 | 4 | Ambos | [PROPUESTA] **Simulador ¿qué pasa si?** El Administrador o el Comprador cambian el CSL por celda, R por proveedor, un factor del plazo (0,5 a 3), `lote_cobertura_dias_habiles` o el modo por segmento, y ven la diferencia en unidades y pesos del monto sugerido, del inventario promedio y de los quiebres al año sobre la corrida vigente. Recalcula solo los Pasos 7 a 11, los niveles y el redondeo con los DD, σ_m, L, R, E, IP y clases guardados; no guarda nada ni crea versiones; el Encargado de sucursal no lo ve. La salida trae, para el alcance elegido, el stock de seguridad antes y después [u y CLP], además del monto sugerido, el inventario promedio y los quiebres al año. Se expone también como servicio de solo lectura para la herramienta L17 `simular_cambio` de 05, que llega en la misma etapa (sin el Encargado de sucursal). Caso GD-49: con los datos de GD-22 y CSL 0,98, SS 33,921 (+24,9%), S 78,921 y q 60. Necesita pantalla de 04 y ruta de 07 (pregunta F-19) [PMC §3.9; A:services/simulador_service.py:1-12; EXP §12 brecha 34] |
| RF-MOT-200 | 4 | Ambos | **Variabilidad del plazo en el SS.** Con n ≥ `sigma_plazo_min_recepciones` (10), σ_PI = √(PI × σ_d² + DD² × σ_L²) con σ_d = σ_m / √H̄; con menos, σ_L = CV_L del proveedor × L. Se muestra la confianza del dato [EXP §4.9; EXP §4.10] |
| RF-MOT-201 | 4 | Ambos | **Métodos para venta esporádica.** SBA o TSB para patrones esporádico y grumoso con 4 a 6 ventas o más; binomial negativa si la varianza supera a λ; sumas móviles de L + R con al menos 12 meses de datos diarios [EXP §3.7; EXP §3.11; EXP §4.11] |
| RF-MOT-202 | 4 | Ambos | **Tendencia y estacionalidad avanzada.** Holt amortiguado (φ entre 0,8 y 0,98) solo con 18 meses o más y causa confirmada; índices estacionales de familia con r ≥ 0,7; nunca Holt-Winters por producto con menos de 24 meses [EXP §3.10] |
| RF-MOT-203 | 4 | Ambos | **Tope de presupuesto.** Priorización por margen en riesgo sobre costo con los críticos primero, y factor común W / Σ v × Q cuando la caja no alcanza; open-to-buy mensual a costo. Por cada par entrega los números que 04 solo muestra: días en riesgo, margen en riesgo MR, costo C = Q × v, Ratio = MR / C, margen típico de la empresa (m_emp) para los productos sin precio, la cantidad parcial "solo lo justo" (L + R sin stock de seguridad, llevada a MOQ y múltiplo) y el factor común f del tope (04 RF-SUG-031). Las pantallas de la lista priorizada son de 04 (RF-SUG-016, RF-SUG-017), en la misma etapa; si el fundador adelanta la lista a la etapa 1 (pregunta F-13), este requisito conserva solo el tope automático y el open-to-buy [EXP §7.11; EXP §7.12; EXP §7.13; EXP §12 brecha 26] |
| RF-MOT-204 | 4 | Ambos | **Descuentos y compra anticipada.** Evaluación de tramos de descuento a todas las unidades e incrementales, y cobertura extra ante un alza de k / (p × h) años acotada por caja, bodega y vida útil [EXP §7.9; EXP §7.10] |
| RF-MOT-205 | 4 | Ambos | **Lote económico y pedido conjunto (Paso 16).** EOQ traducido a días de cobertura y menú de ciclos; para productos regulares de valor C con proveedor de días fijos, pedir cada m = 2 o 4 visitas y recalcular su SS sobre m × R + L [EXP §2.5; EXP §2.10 Paso 16; EXP §7.17] |
| RF-MOT-206 | 4 | Ambos | **Desempeño de proveedores.** OTIF por línea contra la fecha confirmada, fill rate del proveedor, atraso medio y CV_L, con ranking mensual, sobre los datos guardados desde la etapa 1 [EXP §7.14] |
| RF-MOT-207 | 4 | Ambos | **Kits y perecibles.** Explosión de kits a componentes cuando el sistema de la pyme no los descuenta, y tope Q ≤ DD × (vida útil − días mínimos de venta) − stock remanente, con alerta si el MOQ lo supera [EXP §9.13; EXP §9.15] |
| RF-MOT-208 | 4 | Ambos | **Exportar mínimos y máximos.** Archivo con mínimo = s y máximo = S en el formato del sistema de la pyme [EXP §12 brecha 41] |
| RF-MOT-209 | 4 | Ambos | [PROPUESTA] **Error del pronóstico.** Con la foto mensual de RF-MOT-003.CA5: sesgo, wMAPE y MASE con e = F − D (nunca MAPE), señal de rastreo y σ del error con 12 errores o más [EXP §3.13; EXP §4.2] |

Otras mejoras de la investigación (meta de fill rate convertida a k, simulación retrospectiva de políticas, proyección de importaciones por fecha de llegada y costo internado) no están en la lista del fundador y quedan fuera hasta que él las pida (§8, F-14).
