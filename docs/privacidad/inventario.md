# Inventario de datos personales

Cada columna del esquema `abasto` cuyo nombre contiene, como palabra separada por `_`, `correo`, `email`, `telefono`, `rut`,
`nombre`, `contacto`, `direccion`, `ip`, `valor`, `etiqueta` o `respuesta` figura aquí con su finalidad y su retención. La prueba
`apps/api/pruebas/seguridad/test_inventario_datos_personales.py` (06 RF-SEG-025.CA3, adelantado de B2) falla si una columna así
no está en la tabla. Desde B1 hay datos de personas en `usuario`; las columnas de `plan`, `feriado` y `configuracion_plataforma`
guardan datos de referencia de la plataforma.

## Inventario

| Columna | Dato | Finalidad | Retención |
|---|---|---|---|
| `plan.nombre` | Nombre comercial del plan | Mostrar el plan en la plataforma | Mientras el plan exista; no es dato de una persona |
| `feriado.nombre` | Nombre del feriado legal | Calcular días hábiles y mostrar el feriado | Mientras el feriado esté en el calendario; no es dato de una persona |
| `configuracion_plataforma.valor` | Valor de un parámetro de la plataforma | Configurar umbrales y límites sin cambiar el código | Cada cambio queda como una fila nueva con su `vigente_desde`; no es dato de una persona |
| `usuario.correo` | Correo de la persona | Para entrar, avisarle y mostrar quién hizo qué | Se anonimiza al borrar la cuenta o la empresa (01 RF-PLAT-008; 06 RF-SEG-028) |
| `usuario.nombre` | Nombre de la persona | Mostrar quién hizo qué | Se anonimiza al borrar la cuenta o la empresa (01 RF-PLAT-008; 06 RF-SEG-028) |
| `usuario.correo_cambiado_en` | Fecha del último cambio de correo asistido | Para entrar, avisar y mostrar quién hizo qué tras un cambio de correo | Se anonimiza al borrar la cuenta o la empresa (01 RF-PLAT-008; 06 RF-SEG-028) |
| `empresa.razon_social` | Razón social de la pyme | Identificar la empresa y facturar en el plan Pago | Se anula al quedar la empresa `eliminada` (06 RF-SEG-028.CA3) |
| `empresa.nombre_fantasia` | Nombre visible de la pyme | Identificar la empresa y facturar en el plan Pago | Se anula al quedar la empresa `eliminada` (06 RF-SEG-028.CA3) |
| `empresa.rut` | RUT de la pyme | Identificar la empresa y facturar en el plan Pago | Se anula al quedar la empresa `eliminada` (06 RF-SEG-028.CA3) |
| `empresa.correo_oc_pausado_en` | Fecha desde la que se pausó el envío de órdenes de compra por correo | Que el envío por correo respete la pausa de la empresa (04 RF-COM-024.CA4) | Se anula al quedar la empresa `eliminada` (06 RF-SEG-028.CA3); no es dato de una persona |
