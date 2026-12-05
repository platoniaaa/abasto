# Inventario de datos personales

Cada columna del esquema `abasto` cuyo nombre contiene, como palabra separada por `_`, `correo`, `email`, `telefono`, `rut`,
`nombre`, `contacto`, `direccion`, `ip`, `valor`, `etiqueta` o `respuesta` figura aquí con su finalidad y su retención. La prueba
`apps/api/pruebas/seguridad/test_inventario_datos_personales.py` (06 RF-SEG-025.CA3, adelantado de B2) falla si una columna así
no está en la tabla. Desde B1 hay datos de personas en `usuario`, en las invitaciones, en el contacto de las solicitudes de plan de pago, en el correo
nuevo de un cambio de correo, en las preferencias de aviso, en el registro de envíos de correo y en la auditoría; las columnas de `plan`, `feriado` y `configuracion_plataforma`
guardan datos de referencia de la plataforma.

## Inventario

| Columna | Dato | Finalidad | Retención |
|---|---|---|---|
| `plan.nombre` | Nombre comercial del plan | Mostrar el plan en la plataforma | Mientras el plan exista; no es dato de una persona |
| `carga_previa.nombre_archivo` | Nombre del archivo que subió la persona (puede traer un nombre propio) | Mostrar qué archivo se está revisando | Hasta confirmar o descartar la carga; TODO(definitiva): purga de cargas previas viejas |
| `feriado.nombre` | Nombre del feriado legal | Calcular días hábiles y mostrar el feriado | Mientras el feriado esté en el calendario; no es dato de una persona |
| `configuracion_plataforma.valor` | Valor de un parámetro de la plataforma | Configurar umbrales y límites sin cambiar el código | Cada cambio queda como una fila nueva con su `vigente_desde`; no es dato de una persona |
| `resultado_motor.clase_valor` | Clase ABC del producto por valor vendido (03 RF-MOT-041) | Priorizar el nivel de servicio en el cálculo | Mientras exista la corrida del motor; no es dato de una persona |
| `proveedor.nombre` | Nombre del proveedor de la pyme | Armar y enviar sus órdenes de compra | Mientras el proveedor exista; se borra con la empresa (06 RF-SEG-028) |
| `proveedor.correo_pedidos` | Correo de pedidos del proveedor (puede ser de una persona) | Único destinatario de las OC que se envían por correo (04 RF-COM-011, 05 RF-ABA-142) | Mientras el proveedor exista; se borra con la empresa (06 RF-SEG-028) |
| `proveedor.contacto_nombre` | Nombre de la persona de contacto en el proveedor, si la pyme lo ingresa | Saber con quién hablar en la ficha del proveedor (confianza T3); no se audita su valor | Mientras el proveedor exista; se borra con la empresa (06 RF-SEG-028) |
| `proveedor.contacto_telefono` | Teléfono de esa persona de contacto, si la pyme lo ingresa | Llamarla desde la ficha del proveedor (confianza T3); no se audita su valor | Mientras el proveedor exista; se borra con la empresa (06 RF-SEG-028) |
| `canal_persona.destino` | Número de WhatsApp (E.164) o conversación de Teams de una persona, verificado por ella (B10) | Mandarle los avisos de Abastín por su canal real | Hasta que la persona lo quite, deje la empresa o elimine su cuenta; se borra con la empresa (06 RF-SEG-028). Solo se guarda el SHA-256 de los códigos |
| `orden_compra.correo_para` | Correo al que salió la OC | Registrar a quién se envió la OC (04 RF-COM-011.CA3) | Lo que la OC; se borra con la empresa (06 RF-SEG-028) |
| `orden_compra.correo_estado` | Estado del envío de la OC por correo | Mostrar si la OC salió, falló o rebotó | Lo que la OC; no es dato de una persona |
| `usuario.correo` | Correo de la persona | Para entrar, avisarle y mostrar quién hizo qué | Se anonimiza al borrar la cuenta o la empresa (01 RF-PLAT-008; 06 RF-SEG-028) |
| `usuario.nombre` | Nombre de la persona | Mostrar quién hizo qué | Se anonimiza al borrar la cuenta o la empresa (01 RF-PLAT-008; 06 RF-SEG-028) |
| `usuario.correo_cambiado_en` | Fecha del último cambio de correo asistido | Para entrar, avisar y mostrar quién hizo qué tras un cambio de correo | Se anonimiza al borrar la cuenta o la empresa (01 RF-PLAT-008; 06 RF-SEG-028) |
| `empresa.razon_social` | Razón social de la pyme | Identificar la empresa y facturar en el plan Pago | Se anula al quedar la empresa `eliminada` (06 RF-SEG-028.CA3) |
| `empresa.nombre_fantasia` | Nombre visible de la pyme | Identificar la empresa y facturar en el plan Pago | Se reemplaza por «Empresa eliminada» al quedar la empresa `eliminada` (06 RF-SEG-028.CA3) |
| `empresa.rut` | RUT de la pyme | Identificar la empresa y facturar en el plan Pago | Se anula al quedar la empresa `eliminada` (06 RF-SEG-028.CA3) |
| `empresa.correo_oc_pausado_en` | Fecha desde la que se pausó el envío de órdenes de compra por correo | Que el envío por correo respete la pausa de la empresa (04 RF-COM-024.CA4) | Se anula al quedar la empresa `eliminada` (06 RF-SEG-028.CA3); no es dato de una persona |
| `sucursal.nombre` | Nombre de un local de la empresa | Identificar la sucursal en pantallas, órdenes y avisos | Mientras la empresa exista; se borran con ella (06 RF-SEG-028) |
| `proveedor.nombre` | Nombre del proveedor (puede ser una persona natural) | Mostrar al proveedor en sugerencias y órdenes de compra | Mientras la empresa exista; se borran con ella (06 RF-SEG-028) |
| `sucursal.direccion` | Dirección de despacho de un local | Ponerla en la orden de compra para que el proveedor despache | Mientras la empresa exista; se borran con ella (06 RF-SEG-028) |
| `invitacion.correo` | Correo de la persona invitada | Enviarle la invitación a la empresa | Mientras la empresa exista; se borran con ella (06 RF-SEG-028) |
| `invitacion.correo_enviado_en` | Instante en que se envió el correo de la invitación | Mostrar si la invitación llegó y permitir reenviarla | Mientras la empresa exista; se borran con ella (06 RF-SEG-028) |
| `invitacion.correo_error` | Código del último error al enviar el correo de la invitación, sin datos personales | Avisar al Administrador que el correo no salió | Mientras la empresa exista; se borran con ella (06 RF-SEG-028) |
| `solicitud_plan_pago.contacto_nombre` | Nombre de la persona de contacto de la solicitud | Llamar a la empresa para activar el plan de pago | Mientras la empresa exista; se borran con ella (06 RF-SEG-028) |
| `solicitud_plan_pago.contacto_correo` | Correo de la persona de contacto de la solicitud | Escribirle para agendar la llamada y activar el plan de pago | Mientras la empresa exista; se borran con ella (06 RF-SEG-028) |
| `solicitud_plan_pago.contacto_telefono` | Teléfono de la persona de contacto de la solicitud | Llamar a la empresa para activar el plan de pago | Mientras la empresa exista; se borran con ella (06 RF-SEG-028) |
| `reunion.persona_nombre` | Nombre de quien asiste a la reunión de puesta en marcha por la empresa | Saludar y confirmar la reunión (01 RF-PLAT-074) | Mientras la empresa exista; se borran con ella (06 RF-SEG-028) |
| `reunion.persona_correo` | Correo de quien asiste a la reunión de puesta en marcha | Enviarle la invitación `.ics`, los cambios y la cancelación de la reunión | Mientras la empresa exista; se borran con ella (06 RF-SEG-028) |
| `preferencia_aviso.por_correo` | Si la persona quiere recibir un aviso por correo | Respetar su elección de avisos por correo | Mientras la cuenta exista |
| `cambio_correo.correo_nuevo` | Correo nuevo que pidió la persona en un cambio asistido | Confirmar la dirección nueva y aplicar el cambio | Mientras la cuenta exista |
| `clave_idempotencia.respuesta` | Respuesta guardada de una petición, que puede traer datos de la persona que la hizo | Repetirla ante un reintento sin hacer la acción dos veces (07 RF-API-005) | `idempotencia_vigencia_horas` (24 h); la purga llega con B3 |
| `envio_correo.destinatario` | Correo de la persona que recibe un mensaje | Registrar el envío y su resultado | `retencion_envio_correo_meses` (12) |
| `auditoria.detalle` | Datos de contexto de una acción; puede traer `ip_origen` en las acciones de seguridad | Saber quién hizo qué y detectar accesos indebidos (06 RF-SEG-023) | `retencion_auditoria_meses` (24) |
| `notificacion.requiere_correo` | Si el aviso debe salir también por correo a la persona | Decidir qué avisos se envían por correo según su preferencia (01 RF-PLAT-111) | Mientras la empresa exista; se borran con ella (06 RF-SEG-028) |
| `notificacion.enviada_por_correo_en` | Instante en que el aviso salió por correo | No enviar dos veces el mismo aviso | Mientras la empresa exista; se borran con ella (06 RF-SEG-028) |
| `notificacion.correo_intentos` | Cuántas veces se intentó enviar el aviso por correo | Reintentar el envío con un tope (`correo_reintentos_max`) | Mientras la empresa exista; se borran con ella (06 RF-SEG-028) |
| `conector.nombre` | Nombre que la empresa le pone a una integración (por ejemplo, "Bsale Casa Matriz") | Identificar la integración en Configuración y en su bitácora de sincronizaciones | Mientras la empresa exista; se borra con ella (06 RF-SEG-028) |
| `aviso_canal.respuesta` | «dale» o «no» que la persona respondió por WhatsApp o Teams a un aviso de aprobación (B10) | Aplicar la respuesta una sola vez y dejar constancia | Mientras la empresa exista; se borran con ella (06 RF-SEG-028). TODO(definitiva): purga de avisos respondidos o vencidos |
| `pregunta_compra.respuesta` | Opción que la persona eligió ante «¿Envío la orden?» (`dale`, `pidio_aprobacion`, `ajustar`, `ahora_no`); no es texto libre | Aplicar la respuesta una sola vez y dejar constancia de quién decidió | Mientras la empresa exista; se borra con ella (06 RF-SEG-028). No es dato personal por sí sola: se liga a la persona por `usuario_id` |
| `orden_compra_pregunta_recepcion.ultima_respuesta` | Última opción ante «¿Llegó el pedido?» (`completo`, `parcial`, `no_llego`); no es texto libre | Seguir la recepción de la OC y dejar de preguntar al responder (04 RF-COM-035) | Lo que la OC; se borra con la empresa (06 RF-SEG-028). No es dato personal por sí sola: se liga a la persona por `respondida_por` |
| `solicitud_sucursal.respuesta` | Texto libre (≤ 300) con que el Comprador explica a la sucursal por qué rechazó su pedido; puede traer un nombre propio | Contarle a la sucursal la decisión (bloque 4) | Lo que la solicitud; se borra con la empresa (06 RF-SEG-028) |
| `proveedor.rut` | RUT del proveedor de la pyme (casi siempre una empresa; si el proveedor es una persona natural, es su RUT personal) | Llevarlo en la OC para el sistema del cliente (bloque 5) | Mientras el proveedor exista; se borra con la empresa (06 RF-SEG-028). Se trata como dato personal por el caso de persona natural |
