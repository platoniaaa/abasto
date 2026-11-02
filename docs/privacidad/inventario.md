# Inventario de datos personales

Cada columna del esquema `abasto` cuyo nombre contiene, como palabra separada por `_`, `correo`, `email`, `telefono`, `rut`,
`nombre`, `contacto`, `direccion`, `ip`, `valor`, `etiqueta` o `respuesta` figura aquí con su finalidad y su retención. La prueba
`apps/api/pruebas/seguridad/test_inventario_datos_personales.py` (06 RF-SEG-025.CA3, adelantado de B2) falla si una columna así
no está en la tabla. En B0 no hay datos de personas: las tres columnas listadas guardan datos de referencia de la plataforma.

## Inventario

| Columna | Dato | Finalidad | Retención |
|---|---|---|---|
| `plan.nombre` | Nombre comercial del plan | Mostrar el plan en la plataforma | Mientras el plan exista; no es dato de una persona |
| `feriado.nombre` | Nombre del feriado legal | Calcular días hábiles y mostrar el feriado | Mientras el feriado esté en el calendario; no es dato de una persona |
| `configuracion_plataforma.valor` | Valor de un parámetro de la plataforma | Configurar umbrales y límites sin cambiar el código | Cada cambio queda como una fila nueva con su `vigente_desde`; no es dato de una persona |
