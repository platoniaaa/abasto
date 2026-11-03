# Ideas del estudio de mercado (02-11-2026)

Origen: un estudio de mercado de otra IA, pegado por el fundador. Sus cifras no tienen fuente verificada (por ejemplo 15,7 % de quiebres, 67 % de pymes en Excel, mermas que bajan 75–85 %): no se citan en contenido ni en la app hasta confirmarlas. Este archivo es una lista de ideas; no es un capítulo de requisitos y no tiene IDs. Cuando una idea se acepte, se pasa al capítulo dueño con su ID, su etapa y su plan.

## Ya cubierto por los requerimientos

| Idea del estudio | Dónde está |
|---|---|
| Conector con Bsale (y Defontana) | 00 §7.2: etapa 2, plan Pago, flag `conectores` apagada hasta entonces. El fundador pidió dejarlo para una fase posterior a v1 |
| Tope de presupuesto y priorizar cuando no alcanza la caja | 04 RF-SUG-016, RF-SUG-017, RF-SUG-031; 03 RF-MOT-203. Hoy en etapa 4. Pregunta F-13 de 03 decide si pasa a la etapa 1 |
| Estacionalidad | 03 RF-MOT-045 y RF-MOT-130 (estacional detectado y temporada). La versión avanzada es de la etapa 4 |
| Stock negativo y datos viejos | 02 RF-DAT-054 (`STOCK_NEGATIVO`); 04 insignia de salud de datos |
| Mapeo de columnas al subir Excel, con propuesta de Abastin | 02 RF-DAT-046 y la pantalla de mapeo; 05 herramienta de mapeo |
| Detección de duplicados | 02 `codigo_normalizado`, `numero_documento` |
| Mínimos, múltiplos y monto mínimo del proveedor | 03 y 04 (relleno del monto mínimo, compra por escalón) |
| Auditoría (kardex de cambios) | 06 y 07, tabla `auditoria` |

## Ideas nuevas para evaluar

Cada una es una propuesta. Nada se construye hasta que el fundador la apruebe.

1. **Carga más inteligente de planillas desordenadas (B3).** Además del mapeo actual: detectar y fusionar productos duplicados casi iguales (mayúsculas, espacios, ceros), reconocer filas de totales y encabezados corridos, y mostrar un resumen "qué limpiamos" antes de confirmar. Objetivo: que subir un Excel real tarde minutos y no requiera editarlo a mano. Dueño probable: 02.
2. **Cuadre de stock contra ventas (B3/B5).** Alerta de "inventario fantasma": producto con stock alto y sin ventas por un periodo largo, o con ventas mayores que lo que el stock permitía. Hoy cubrimos stock negativo y días sin carga, pero no esta inconsistencia. Dueño probable: 04 (insignia de salud) con señal de 02.
3. **Tope de presupuesto en la orden de compra (B6).** Antes de la etapa 4, un tope simple en la OC: el Comprador fija un monto y el sistema ordena las líneas por prioridad con el total acumulado. Es la respuesta a la pregunta F-13; si se aprueba, cambian a la vez RF-SUG-016, RF-SUG-017 y RF-MOT-203.
4. **Plazo de pago del proveedor (B6).** Un campo por proveedor (días de pago) que se copia a la OC y se muestra como "pagar antes de". Contexto: Ley 21.131 de pago a 30 días. Es un campo y un aviso, no un módulo de cuentas por pagar. Dueño probable: 02 (proveedor) y 04 (OC).
5. **Precios del plan Pago.** Mercado observado según el estudio: 1,5 a 4 UF al mes, tarifa plana, sin cobros por reportes. Propuesta para la llamada de venta: precio en UF, fijo, con los límites del plan escritos. Pendiente de decisión del fundador; hoy 01 dice "se conversa en la llamada".

## Fuera de alcance (a propósito)

Contabilidad, facturación electrónica, conciliación bancaria, cobranza y CRM. Abasto es la capa de reposición que convive con el sistema de ventas o el ERP de la pyme; no los reemplaza.

## Para el contenido de marketing

- No afirmar porcentajes de ahorro ni de quiebres hasta tener la línea base y el modo sombra de B9 con datos reales.
- El nombre "Abasto" y el logo no están chequeados en INAPI.
- El mensaje que sí se sostiene hoy: la competencia fuerte son los ERP y POS (que registran), no los que dicen qué comprar; el rival real es Excel.
