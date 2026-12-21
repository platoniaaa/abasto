"""Catálogo único de acciones auditadas (07 RF-BD-021.CA2; 06 RF-SEG-023.CA6; 01 §7.1 y RF-PLAT-101).

Un miembro por acción: el nombre es el valor en mayúsculas con `.` cambiado por `_`. Salen de 01 §7.1, de 06 RF-SEG-023.CA6 y de
las propias de 07 (§10, sin el patrón `mantencion.<script>`), menos las de la 2FA (`usuario.2fa_activada`,
`usuario.2fa_desactivada`, `usuario.2fa_restablecida`, `usuario.2fa_bloqueo`, `usuario.codigos_respaldo_regenerados`), que llegan
con B10 (C3). Cada bloque que agrega acciones (02 a 05) suma sus miembros y la prueba lee su capítulo. Se importa por módulo:
`from abasto_api.auditoria.acciones import Accion`.
"""

from collections.abc import Mapping
from enum import StrEnum
from typing import Final


class Accion(StrEnum):
    """Lo que se audita, con la forma `<entidad>.<hecho>` en snake_case y el hecho en participio."""

    EMPRESA_CREADA = "empresa.creada"
    EMPRESA_DATOS_ACTUALIZADOS = "empresa.datos_actualizados"
    EMPRESA_SUSPENDIDA = "empresa.suspendida"
    EMPRESA_REACTIVADA = "empresa.reactivada"
    EMPRESA_BORRADO_PROGRAMADO = "empresa.borrado_programado"
    EMPRESA_BORRADO_CANCELADO = "empresa.borrado_cancelado"
    EMPRESA_ELIMINADA = "empresa.eliminada"
    EMPRESA_CORREO_OC_REANUDADO = "empresa.correo_oc_reanudado"
    EMPRESA_CORREO_OC_PAUSADO = "empresa.correo_oc_pausado"
    SUCURSAL_CREADA = "sucursal.creada"
    SUCURSAL_ACTUALIZADA = "sucursal.actualizada"
    SUCURSAL_DESACTIVADA = "sucursal.desactivada"
    SUCURSAL_REACTIVADA = "sucursal.reactivada"
    SUCURSAL_ELIMINADA = "sucursal.eliminada"
    INVITACION_CREADA = "invitacion.creada"
    INVITACION_REENVIADA = "invitacion.reenviada"
    INVITACION_REVOCADA = "invitacion.revocada"
    INVITACION_ACEPTADA = "invitacion.aceptada"
    MEMBRESIA_ROL_CAMBIADO = "membresia.rol_cambiado"
    MEMBRESIA_SUCURSALES_CAMBIADAS = "membresia.sucursales_cambiadas"
    MEMBRESIA_DESACTIVADA = "membresia.desactivada"
    MEMBRESIA_REACTIVADA = "membresia.reactivada"
    USUARIO_CAMBIO_CORREO_PEDIDO = "usuario.cambio_correo_pedido"
    USUARIO_CORREO_CAMBIADO = "usuario.correo_cambiado"
    USUARIO_CAMBIO_CORREO_CANCELADO = "usuario.cambio_correo_cancelado"
    USUARIO_CONTRASENA_CAMBIADA = "usuario.contrasena_cambiada"
    USUARIO_NOMBRE_CAMBIADO = "usuario.nombre_cambiado"
    USUARIO_TERMINOS_ACEPTADOS = "usuario.terminos_aceptados"
    USUARIO_ELIMINADO = "usuario.eliminado"
    USUARIO_BLOQUEADO = "usuario.bloqueado"
    USUARIO_DESBLOQUEADO = "usuario.desbloqueado"
    USUARIO_SESIONES_REVOCADAS = "usuario.sesiones_revocadas"
    USUARIO_SUPER_ADMIN_OTORGADO = "usuario.super_admin_otorgado"
    SUPER_ADMIN_INICIO_SESION = "super_admin.inicio_sesion"
    SESION_BLOQUEO_POR_INTENTOS = "sesion.bloqueo_por_intentos"
    PLAN_VERSION_CREADA = "plan.version_creada"
    PLAN_ASIGNADO_CREADO = "plan_asignado.creado"
    SOLICITUD_PLAN_CREADA = "solicitud_plan.creada"
    SOLICITUD_PLAN_ESTADO_CAMBIADO = "solicitud_plan.estado_cambiado"
    ACCESO_SOPORTE_SOLICITADO = "acceso_soporte.solicitado"
    ACCESO_SOPORTE_AUTORIZADO = "acceso_soporte.autorizado"
    ACCESO_SOPORTE_RECHAZADO = "acceso_soporte.rechazado"
    ACCESO_SOPORTE_REVOCADO = "acceso_soporte.revocado"
    ACCESO_SOPORTE_VENCIDO = "acceso_soporte.vencido"
    SOPORTE_SESION_INICIADA = "soporte.sesion_iniciada"
    SOPORTE_SESION_TERMINADA = "soporte.sesion_terminada"
    SOPORTE_LECTURA = "soporte.lectura"
    SOPORTE_ESCRITURA = "soporte.escritura"
    SOPORTE_DESCARGA = "soporte.descarga"
    CONFIGURACION_PLATAFORMA_CAMBIADA = "configuracion_plataforma.cambiada"
    ALERTA_PLATAFORMA_ATENDIDA = "alerta_plataforma.atendida"
    EXPORTACION_GENERADA = "exportacion.generada"
    RESPALDO_RESTAURADO = "respaldo.restaurado"
    SIMULACRO_EJECUTADO = "simulacro.ejecutado"
    INCIDENTE_REGISTRADO = "incidente.registrado"
    INCIDENTE_NOTIFICADO = "incidente.notificado"
    CONTRATO_ENCARGO_ACEPTADO = "contrato_encargo.aceptado"
    PRIVACIDAD_SOLICITUD_ATENDIDA = "privacidad.solicitud_atendida"
    CONVERSACION_LEIDA_POR_SOPORTE = "conversacion.leida_por_soporte"
    ORDEN_COMPRA_CREADA = "orden_compra.creada"
    ORDEN_COMPRA_LINEA_CAMBIADA = "orden_compra.linea_cambiada"
    ORDEN_COMPRA_LINEA_QUITADA = "orden_compra.linea_quitada"
    ORDEN_COMPRA_APROBACION_PEDIDA = "orden_compra.aprobacion_pedida"
    ORDEN_COMPRA_RETIRADA = "orden_compra.retirada"
    ORDEN_COMPRA_APROBADA = "orden_compra.aprobada"
    ORDEN_COMPRA_RECHAZADA = "orden_compra.rechazada"
    ORDEN_COMPRA_ENVIADA = "orden_compra.enviada"
    ORDEN_COMPRA_CERRADA_CON_FALTANTE = "orden_compra.cerrada_con_faltante"
    RECEPCION_REGISTRADA = "recepcion.registrada"
    ORDEN_COMPRA_RECEPCION_RESPONDIDA = "orden_compra.recepcion_respondida"
    ORDEN_COMPRA_ANULADA = "orden_compra.anulada"
    ORDEN_COMPRA_SEGUIMIENTO_ENVIADO = "orden_compra.seguimiento_enviado"
    ORDEN_COMPRA_CORREO_REBOTADO = "orden_compra.correo_rebotado"
    ORDEN_COMPRA_CORREO_FRENADO = "orden_compra.correo_frenado"
    TRASLADO_CREADO = "traslado.creado"
    TRASLADO_LINEA_CAMBIADA = "traslado.linea_cambiada"
    TRASLADO_APROBADO = "traslado.aprobado"
    TRASLADO_PREPARADO = "traslado.preparado"
    TRASLADO_ENVIADO = "traslado.enviado"
    TRASLADO_RECIBIDO = "traslado.recibido"
    TRASLADO_ANULADO = "traslado.anulado"
    POLITICA_ASIGNADA_CREADA = "politica_asignada.creada"
    POLITICA_ASIGNADA_CAMBIADA = "politica_asignada.cambiada"
    POLITICA_ASIGNADA_BORRADA = "politica_asignada.borrada"
    PRODUCTO_EQUIVALENCIA_CREADA = "producto_equivalencia.creada"
    PRODUCTO_EQUIVALENCIA_BORRADA = "producto_equivalencia.borrada"
    CONFIGURACION_MOTOR_VERSION_CREADA = "configuracion_motor.version_creada"
    PROVEEDOR_CORREO_CAMBIADO = "proveedor.correo_cambiado"
    ABASTIN_REVISION_HECHA = "abastin.revision_hecha"
    ABASTIN_APROBACION_CONFIGURADA = "abastin.aprobacion_configurada"
    ABASTIN_APROBACION_POR_CANAL = "abastin.aprobacion_por_canal"
    EMPRESA_ENCARGADO_COMPRAS_CAMBIADO = "empresa.encargado_compras_cambiado"
    ABASTIN_CANAL_PREFERIDO_CAMBIADO = "abastin.canal_preferido_cambiado"
    ORDEN_COMPRA_POSPUESTA = "orden_compra.pospuesta"
    ABASTIN_PREGUNTA_RESPONDIDA = "abastin.pregunta_respondida"
    PROVEEDOR_CANAL_CAMBIADO = "proveedor.canal_cambiado"
    PROVEEDOR_CAMBIADO = "proveedor.cambiado"
    PROVEEDOR_FRECUENCIA_ACEPTADA = "proveedor.frecuencia_aceptada"
    PRODUCTO_PROVEEDOR_ASOCIADO = "producto_proveedor.asociado"
    PRODUCTO_PROVEEDOR_CAMBIADO = "producto_proveedor.cambiado"
    PRODUCTO_PROVEEDOR_QUITADO = "producto_proveedor.quitado"
    PRODUCTO_TEMPORADA_CAMBIADA = "producto.temporada_cambiada"
    PRODUCTO_CREADO = "producto.creado"
    PRODUCTO_CAMBIADO = "producto.cambiado"
    PROVEEDOR_CREADO = "proveedor.creado"
    CARGA_INTERRUMPIDA = "carga.interrumpida"
    EMPRESA_FECHAS_ESPECIALES_CAMBIADAS = "empresa.fechas_especiales_cambiadas"
    EMPRESA_EJEMPLO_QUITADO = "empresa.ejemplo_quitado"
    ORDEN_COMPRA_CONFIRMADA_POR_PROVEEDOR = "orden_compra.confirmada_por_proveedor"
    ORDEN_COMPRA_DESPACHADA_POR_PROVEEDOR = "orden_compra.despachada_por_proveedor"
    ORDEN_COMPRA_CARGADA_EN_PORTAL = "orden_compra.cargada_en_portal"
    EMPRESA_CONDICIONES_CAMBIADAS = "empresa.condiciones_cambiadas"
    PRECIOS_PLANES_CAMBIADOS = "precios_planes.cambiados"
    PLAN_TOPE_IA_CAMBIADO = "plan.tope_ia_cambiado"
    USUARIO_2FA_RESTABLECIDA = "usuario.2fa_restablecida"
    CANAL_PERSONA_VERIFICADO = "canal_persona.verificado"
    CANAL_PERSONA_QUITADO = "canal_persona.quitado"
    CANAL_PERSONA_INVITACION_WHATSAPP = "canal_persona.invitacion_whatsapp"
    CANAL_PERSONA_PENDIENTE = "canal_persona.pendiente"
    CANAL_PERSONA_RECHAZADO = "canal_persona.rechazado"
    PLANTILLA_WHATSAPP_MARCADA = "plantilla_whatsapp.marcada"
    USUARIO_PROVEEDOR_VINCULADO = "usuario.proveedor_vinculado"
    REUNION_AGENDADA = "reunion.agendada"
    REUNION_REPROGRAMADA = "reunion.reprogramada"
    REUNION_CANCELADA = "reunion.cancelada"
    AGENDA_CONFIGURACION_CAMBIADA = "agenda.configuracion_cambiada"
    COBRO_CONFIGURACION_CAMBIADA = "cobro.configuracion_cambiada"
    COBRO_CREADO = "cobro.creado"
    COBRO_PAGADO = "cobro.pagado"
    COBRO_ANULADO = "cobro.anulado"
    PLAN_CANCELADO = "plan.cancelado"
    PLAN_CANCELACION_DESHECHA = "plan.cancelacion_deshecha"
    ENVIO_CORREO_REBOTADO = "envio_correo.rebotado"
    MANTENCION_MIGRACION_DATOS = "mantencion.migracion_datos"
    NO_REPONER_MARCADO = "no_reponer.marcado"
    NO_REPONER_DESHECHO = "no_reponer.deshecho"
    SUGERENCIA_AJUSTADA = "sugerencia.ajustada"
    COMPRA_CALZADA_CREADA = "compra_calzada.creada"
    COMPRA_CALZADA_CAMBIADA = "compra_calzada.cambiada"
    SOLICITUD_SUCURSAL_CREADA = "solicitud_sucursal.creada"
    SOLICITUD_SUCURSAL_RESUELTA = "solicitud_sucursal.resuelta"


ACCIONES_DE_SEGURIDAD: Final[frozenset[Accion]] = frozenset(
    {
        Accion.SUPER_ADMIN_INICIO_SESION,
        Accion.SESION_BLOQUEO_POR_INTENTOS,
        Accion.USUARIO_BLOQUEADO,
        Accion.USUARIO_DESBLOQUEADO,
        Accion.USUARIO_SESIONES_REVOCADAS,
        Accion.MEMBRESIA_ROL_CAMBIADO,
        Accion.SOPORTE_LECTURA,
        Accion.SOPORTE_ESCRITURA,
        Accion.EXPORTACION_GENERADA,
        Accion.EMPRESA_ELIMINADA,
        Accion.RESPALDO_RESTAURADO,
        Accion.SIMULACRO_EJECUTADO,
        Accion.INCIDENTE_REGISTRADO,
        Accion.INCIDENTE_NOTIFICADO,
        Accion.USUARIO_TERMINOS_ACEPTADOS,
        Accion.CONTRATO_ENCARGO_ACEPTADO,
        Accion.PRIVACIDAD_SOLICITUD_ATENDIDA,
        Accion.USUARIO_2FA_RESTABLECIDA,
    }
)
"""Las 18 acciones de seguridad de 06 RF-SEG-023.CA6 sin las de la 2FA que registra la web: solo estas llevan `ip_origen`."""

TEXTOS: Final[Mapping[Accion, str]] = {
    Accion.EMPRESA_CREADA: "Creó la empresa",
    Accion.EMPRESA_DATOS_ACTUALIZADOS: "Actualizó los datos de la empresa",
    Accion.EMPRESA_SUSPENDIDA: "Suspendió la empresa",
    Accion.EMPRESA_REACTIVADA: "Reactivó la empresa",
    Accion.EMPRESA_BORRADO_PROGRAMADO: "Programó el borrado de la empresa",
    Accion.EMPRESA_BORRADO_CANCELADO: "Canceló el borrado de la empresa",
    Accion.EMPRESA_ELIMINADA: "Eliminó la empresa",
    Accion.EMPRESA_CORREO_OC_REANUDADO: "Reanudó el envío de órdenes de compra por correo",
    Accion.EMPRESA_CORREO_OC_PAUSADO: "Se pausó el envío de órdenes de compra por correo por rebotes o quejas",
    Accion.SUCURSAL_CREADA: "Creó la sucursal",
    Accion.SUCURSAL_ACTUALIZADA: "Actualizó la sucursal",
    Accion.SUCURSAL_DESACTIVADA: "Desactivó la sucursal",
    Accion.SUCURSAL_REACTIVADA: "Reactivó la sucursal",
    Accion.SUCURSAL_ELIMINADA: "Eliminó la sucursal",
    Accion.INVITACION_CREADA: "Creó una invitación",
    Accion.INVITACION_REENVIADA: "Reenvió una invitación",
    Accion.INVITACION_REVOCADA: "Revocó una invitación",
    Accion.INVITACION_ACEPTADA: "Aceptó una invitación",
    Accion.MEMBRESIA_ROL_CAMBIADO: "Cambió el rol de un miembro del equipo",
    Accion.MEMBRESIA_SUCURSALES_CAMBIADAS: "Cambió las sucursales de un miembro del equipo",
    Accion.MEMBRESIA_DESACTIVADA: "Desactivó a un miembro del equipo",
    Accion.MEMBRESIA_REACTIVADA: "Reactivó a un miembro del equipo",
    Accion.USUARIO_CAMBIO_CORREO_PEDIDO: "Pidió el cambio de correo de una cuenta",
    Accion.USUARIO_CORREO_CAMBIADO: "Cambió el correo de una cuenta",
    Accion.USUARIO_CAMBIO_CORREO_CANCELADO: "Canceló el cambio de correo de una cuenta",
    Accion.USUARIO_CONTRASENA_CAMBIADA: "Cambió su contraseña",
    Accion.USUARIO_NOMBRE_CAMBIADO: "Cambió su nombre",
    Accion.USUARIO_TERMINOS_ACEPTADOS: "Aceptó los términos y condiciones",
    Accion.USUARIO_ELIMINADO: "Eliminó su cuenta",
    Accion.USUARIO_BLOQUEADO: "Bloqueó una cuenta",
    Accion.USUARIO_DESBLOQUEADO: "Desbloqueó una cuenta",
    Accion.USUARIO_SESIONES_REVOCADAS: "Revocó las sesiones de una cuenta",
    Accion.USUARIO_SUPER_ADMIN_OTORGADO: "Otorgó el rol de super-admin",
    Accion.SUPER_ADMIN_INICIO_SESION: "Inició sesión como super-admin",
    Accion.SESION_BLOQUEO_POR_INTENTOS: "Bloqueó el ingreso por intentos fallidos",
    Accion.PLAN_VERSION_CREADA: "Creó una versión de un plan",
    Accion.PLAN_ASIGNADO_CREADO: "Asignó un plan a una empresa",
    Accion.SOLICITUD_PLAN_CREADA: "Creó una solicitud de plan de pago",
    Accion.SOLICITUD_PLAN_ESTADO_CAMBIADO: "Cambió el estado de una solicitud de plan de pago",
    Accion.ACCESO_SOPORTE_SOLICITADO: "Solicitó un acceso de soporte",
    Accion.ACCESO_SOPORTE_AUTORIZADO: "Autorizó un acceso de soporte",
    Accion.ACCESO_SOPORTE_RECHAZADO: "Rechazó un acceso de soporte",
    Accion.ACCESO_SOPORTE_REVOCADO: "Revocó un acceso de soporte",
    Accion.ACCESO_SOPORTE_VENCIDO: "Venció un acceso de soporte",
    Accion.SOPORTE_SESION_INICIADA: "Inició una sesión de soporte",
    Accion.SOPORTE_SESION_TERMINADA: "Terminó una sesión de soporte",
    Accion.SOPORTE_LECTURA: "Leyó datos en modo soporte",
    Accion.SOPORTE_ESCRITURA: "Escribió datos en modo soporte",
    Accion.SOPORTE_DESCARGA: "Descargó datos en modo soporte",
    Accion.CONFIGURACION_PLATAFORMA_CAMBIADA: "Cambió la configuración de la plataforma",
    Accion.ALERTA_PLATAFORMA_ATENDIDA: "Atendió una alerta de la plataforma",
    Accion.EXPORTACION_GENERADA: "Generó una exportación",
    Accion.RESPALDO_RESTAURADO: "Restauró un respaldo",
    Accion.SIMULACRO_EJECUTADO: "Ejecutó un simulacro de restauración",
    Accion.INCIDENTE_REGISTRADO: "Registró un incidente de seguridad",
    Accion.INCIDENTE_NOTIFICADO: "Notificó un incidente de seguridad",
    Accion.CONTRATO_ENCARGO_ACEPTADO: "Aceptó el contrato de encargo de tratamiento",
    Accion.PRIVACIDAD_SOLICITUD_ATENDIDA: "Atendió una solicitud de privacidad",
    Accion.CONVERSACION_LEIDA_POR_SOPORTE: "Leyó una conversación en modo soporte",
    Accion.MANTENCION_MIGRACION_DATOS: "Aplicó una migración de datos",
    Accion.USUARIO_PROVEEDOR_VINCULADO: "Unió su cuenta de Google o Microsoft",
    Accion.ORDEN_COMPRA_CREADA: "Creó una orden de compra",
    Accion.ORDEN_COMPRA_LINEA_CAMBIADA: "Cambió una línea de una orden de compra",
    Accion.ORDEN_COMPRA_LINEA_QUITADA: "Quitó una línea de una orden de compra",
    Accion.ORDEN_COMPRA_APROBACION_PEDIDA: "Pidió la aprobación de una orden de compra",
    Accion.ORDEN_COMPRA_RETIRADA: "Retiró la solicitud de aprobación de una orden de compra",
    Accion.ORDEN_COMPRA_APROBADA: "Aprobó una orden de compra",
    Accion.ORDEN_COMPRA_RECHAZADA: "Rechazó una orden de compra",
    Accion.ORDEN_COMPRA_ENVIADA: "Marcó como enviada una orden de compra",
    Accion.ORDEN_COMPRA_CERRADA_CON_FALTANTE: "Cerró una orden de compra con faltante",
    Accion.RECEPCION_REGISTRADA: "Registró una recepción",
    Accion.ORDEN_COMPRA_RECEPCION_RESPONDIDA: "Respondió si llegó un pedido",
    Accion.ORDEN_COMPRA_ANULADA: "Anuló una orden de compra",
    Accion.ORDEN_COMPRA_SEGUIMIENTO_ENVIADO: "Envió al proveedor el correo de seguimiento de una orden de compra atrasada",
    Accion.ORDEN_COMPRA_CORREO_REBOTADO: "El correo de una orden de compra al proveedor rebotó",
    Accion.ORDEN_COMPRA_CORREO_FRENADO: (
        "No se mandó un correo de orden de compra al proveedor: su dirección rebotó o el envío por correo está pausado"
    ),
    Accion.TRASLADO_CREADO: "Armó un traslado desde lo sugerido",
    Accion.TRASLADO_LINEA_CAMBIADA: "Cambió una línea de un traslado",
    Accion.TRASLADO_APROBADO: "Aprobó un traslado",
    Accion.TRASLADO_PREPARADO: "Empezó a preparar un traslado",
    Accion.TRASLADO_ENVIADO: "Despachó un traslado",
    Accion.TRASLADO_RECIBIDO: "Registró la recepción de un traslado",
    Accion.TRASLADO_ANULADO: "Anuló un traslado",
    Accion.POLITICA_ASIGNADA_CREADA: "Creó una regla de política del motor",
    Accion.POLITICA_ASIGNADA_CAMBIADA: "Cambió una regla de política del motor",
    Accion.POLITICA_ASIGNADA_BORRADA: "Borró una regla de política del motor",
    Accion.PRODUCTO_EQUIVALENCIA_CREADA: "Creó una equivalencia de productos",
    Accion.PRODUCTO_EQUIVALENCIA_BORRADA: "Borró una equivalencia de productos",
    Accion.CONFIGURACION_MOTOR_VERSION_CREADA: "Creó una versión de la configuración del motor",
    Accion.PROVEEDOR_CORREO_CAMBIADO: "Cambió el correo de pedidos de un proveedor",
    Accion.ABASTIN_REVISION_HECHA: "Abasto revisó los datos y armó sus propuestas de órdenes de compra",
    Accion.ABASTIN_APROBACION_CONFIGURADA: "Cambió cómo se aprueban las propuestas de Abasto",
    Accion.ABASTIN_APROBACION_POR_CANAL: "Respondió una propuesta de Abasto por correo, WhatsApp o Teams",
    Accion.EMPRESA_ENCARGADO_COMPRAS_CAMBIADO: "Cambió el encargado de compras",
    Accion.ABASTIN_CANAL_PREFERIDO_CAMBIADO: "Cambió dónde le habla Abasto",
    Accion.ORDEN_COMPRA_POSPUESTA: "Dejó una orden de compra para otro día",
    Accion.ABASTIN_PREGUNTA_RESPONDIDA: "Respondió una pregunta de Abasto sobre una orden",
    Accion.PROVEEDOR_CANAL_CAMBIADO: "Cambió el canal de pedido de un proveedor",
    Accion.PROVEEDOR_CAMBIADO: "Cambió los datos de la ficha de un proveedor",
    Accion.PROVEEDOR_FRECUENCIA_ACEPTADA: "Aceptó cada cuánto conviene pedirle a un proveedor",
    Accion.PRODUCTO_PROVEEDOR_ASOCIADO: "Agregó un producto a los que provee un proveedor",
    Accion.PRODUCTO_PROVEEDOR_CAMBIADO: "Cambió el mínimo, el múltiplo o el proveedor principal de un producto",
    Accion.PRODUCTO_PROVEEDOR_QUITADO: "Quitó un producto de los que provee un proveedor",
    Accion.PRODUCTO_TEMPORADA_CAMBIADA: "Cambió si un producto es de temporada o sus meses fuertes",
    Accion.PRODUCTO_CREADO: "Creó un producto",
    Accion.PRODUCTO_CAMBIADO: "Cambió los datos de un producto",
    Accion.PROVEEDOR_CREADO: "Creó un proveedor",
    Accion.CARGA_INTERRUMPIDA: "Una carga se cortó antes de terminar (reinicio o conexión cortada); no se guardó nada de ella",
    Accion.EMPRESA_FECHAS_ESPECIALES_CAMBIADAS: "Cambió el calendario de fechas especiales de la empresa",
    Accion.EMPRESA_EJEMPLO_QUITADO: "Quitó los datos de ejemplo de la empresa (productos y proveedores con código EJEMPLO-)",
    Accion.ORDEN_COMPRA_CONFIRMADA_POR_PROVEEDOR: "El proveedor confirmó la fecha de entrega de una orden de compra",
    Accion.ORDEN_COMPRA_DESPACHADA_POR_PROVEEDOR: "El proveedor marcó despachada una orden de compra",
    Accion.ORDEN_COMPRA_CARGADA_EN_PORTAL: "Cargó una orden de compra en el portal del proveedor",
    Accion.EMPRESA_CONDICIONES_CAMBIADAS: "Cambió el plan o las condiciones de una empresa",
    Accion.PRECIOS_PLANES_CAMBIADOS: "Cambió los precios de los planes",
    Accion.PLAN_TOPE_IA_CAMBIADO: "Cambió el tope mensual de gasto de IA de un plan",
    Accion.USUARIO_2FA_RESTABLECIDA: "El equipo de Abasto restableció la segunda clave de una persona",
    Accion.CANAL_PERSONA_VERIFICADO: "Verificó su WhatsApp o su conversación de Teams para los avisos de Abasto",
    Accion.CANAL_PERSONA_QUITADO: "Quitó su WhatsApp o su conversación de Teams de los avisos de Abasto",
    Accion.CANAL_PERSONA_INVITACION_WHATSAPP: "Invitó a su equipo a conectar su WhatsApp para los avisos de Abasto",
    Accion.CANAL_PERSONA_PENDIENTE: "Un número mandó su código de WhatsApp; espera que la persona lo confirme en la app",
    Accion.CANAL_PERSONA_RECHAZADO: "Rechazó en la app el número que mandó su código de WhatsApp («No, no fui yo»)",
    Accion.PLANTILLA_WHATSAPP_MARCADA: "Marcó o desmarcó una plantilla de WhatsApp como aprobada por Meta",
    Accion.REUNION_AGENDADA: "Agendó la reunión de puesta en marcha",
    Accion.REUNION_REPROGRAMADA: "Cambió el horario de la reunión de puesta en marcha",
    Accion.REUNION_CANCELADA: "Canceló la reunión de puesta en marcha",
    Accion.AGENDA_CONFIGURACION_CAMBIADA: "Cambió la disponibilidad de la agenda de reuniones",
    Accion.COBRO_CONFIGURACION_CAMBIADA: "Cambió el monto o los plazos del cobro mensual",
    Accion.COBRO_CREADO: "Abasto emitió el cobro del mes",
    Accion.COBRO_PAGADO: "Marcó pagado un cobro mensual",
    Accion.COBRO_ANULADO: "Anuló un cobro mensual",
    Accion.NO_REPONER_MARCADO: "Marcó un producto como No reponer",
    Accion.NO_REPONER_DESHECHO: "Volvió a reponer un producto que estaba marcado como No reponer",
    Accion.SUGERENCIA_AJUSTADA: "Cambió la cantidad sugerida de un producto",
    Accion.COMPRA_CALZADA_CREADA: "Registró una compra para el pedido de un cliente",
    Accion.COMPRA_CALZADA_CAMBIADA: "Agregó a la orden, entregó o anuló una compra para el pedido de un cliente",
    Accion.SOLICITUD_SUCURSAL_CREADA: "Pidió un producto para su sucursal",
    Accion.SOLICITUD_SUCURSAL_RESUELTA: "Aceptó o rechazó el pedido de una sucursal",
    Accion.PLAN_CANCELADO: "Canceló el plan de pago",
    Accion.PLAN_CANCELACION_DESHECHA: "Se arrepintió de cancelar y siguió con su plan de pago",
    Accion.ENVIO_CORREO_REBOTADO: "Un correo de Abasto rebotó o lo marcaron como no deseado",
}
"""La acción en palabras, en pasado y en tercera persona, para la pantalla de auditoría (01 RF-PLAT-101)."""


def texto_de(accion: str) -> str:
    """El texto de `accion`, o el mismo código si no está en el catálogo (01 RF-PLAT-101)."""
    try:
        return TEXTOS[Accion(accion)]
    except ValueError:
        return accion
