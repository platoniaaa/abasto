import { type ClaveWeb, CLAVES_WEB, clavesDeRetencion } from "../lib/claves_web";
import { CORREO_PRIVACIDAD, type DocumentoLegal, FECHA_VIGENCIA, fechaLarga } from "./modelo";
import { textoResponsable } from "./responsable";
import { AVISO_CAMBIO_SUBENCARGADOS, COMPROMISO_ACUERDOS } from "./subencargados";

/** Qué dato cubre cada plazo de la tabla única de retención (06 RF-SEG-031). Una prueba exige que estén las 19 claves. */
export const DATO_DE_RETENCION: Record<string, string> = {
  retencion_archivo_original_dias_corridos: "Archivos originales de cargas aceptadas o reemplazadas",
  retencion_archivo_rechazado_dias_corridos: "Archivos de cargas rechazadas o descartadas",
  retencion_hechos_reemplazados_dias_corridos: "Ventas y stock de una carga reemplazada",
  retencion_hechos_meses: "Ventas, stock y comprometido",
  retencion_resultado_dias_corridos: "Números de cada cálculo diario",
  retencion_explicacion_dias_corridos: "Explicación paso a paso de cada cálculo",
  retencion_corrida_auxiliar_dias_corridos: "Resultados de cálculos de prueba, fallidos o que no son los del día",
  retencion_foto_mensual_meses: "Foto mensual de los resultados",
  retencion_clasificacion_meses: "Clasificación de productos",
  retencion_conversacion_dias_corridos: "Contenido de las conversaciones con Abastín",
  retencion_exportacion_dias_corridos: "Exportaciones",
  retencion_auditoria_meses: "Registro de auditoría",
  retencion_invitacion_dias_corridos: "Correo de una invitación terminada",
  retencion_solicitud_plan_pago_meses: "Datos de contacto de una solicitud de plan terminada",
  retencion_envio_correo_meses: "Registro de correos enviados",
  retencion_sesion_vencida_dias_corridos: "Sesiones y verificaciones vencidas",
  retencion_trabajo_cola_dias_corridos: "Trabajos terminados de la cola",
  retencion_incidente_anios: "Registro de incidentes de seguridad",
  retencion_respaldo_dias_corridos: "Copias de respaldo externas, cuando existan",
};

/** `90 días corridos`, `36 meses` o `5 años`, según el sufijo de la clave. */
export function textoDePlazo(clave: ClaveWeb): string {
  const valor = CLAVES_WEB[clave];
  if (clave.endsWith("_dias_corridos")) return `${valor} días corridos`;
  if (clave.endsWith("_meses")) return `${valor} meses`;
  if (clave.endsWith("_anios")) return `${valor} años`;
  throw new Error(`La clave ${clave} no tiene una unidad de plazo conocida`);
}

export const PRIVACIDAD: DocumentoLegal = {
  titulo: "Política de privacidad",
  introduccion: "Esta política explica qué datos personales guarda Abasto, para qué, por cuánto tiempo y con quién los comparte.",
  secciones: [
    {
      id: "responsable",
      titulo: "Quién es el responsable",
      bloques: [
        {
          tipo: "parrafo",
          texto: `${textoResponsable()} Correo de contacto de privacidad: ${CORREO_PRIVACIDAD}.`,
        },
      ],
    },
    {
      id: "finalidades",
      titulo: "Para qué usamos tus datos",
      bloques: [
        {
          tipo: "lista",
          items: [
            "Crear y proteger tu cuenta.",
            "Identificar a las personas de cada empresa y darles el acceso que les corresponde.",
            "Avisarte de lo que pasa en tu empresa.",
            "Registrar quién hizo qué, para que la empresa pueda revisarlo.",
            "Enviarte los correos necesarios del servicio.",
            "Investigar incidentes de seguridad.",
          ],
        },
      ],
    },
    {
      id: "datos",
      titulo: "Qué datos guardamos",
      bloques: [
        {
          tipo: "tabla",
          titulo: "Datos personales que guarda Abasto",
          columnas: ["Dato", "De quién", "Para qué", "Por cuánto tiempo"],
          filas: [
            ["Correo y nombre", "Tú", "Identificarte y avisarte", "Mientras exista tu cuenta"],
            ["Contraseña (solo su huella cifrada) y vínculo con Google o Microsoft", "Tú", "Comprobar que eres tú", "Mientras exista tu cuenta"],
            [
              "Dirección IP y navegador de cada sesión",
              "Tú",
              "Mantener tu sesión y proteger tu cuenta",
              `La vigencia de la sesión más ${textoDePlazo("retencion_sesion_vencida_dias_corridos")}`,
            ],
            ["Secreto y códigos de tu segunda clave, si la activas (cifrados)", "Tú", "Comprobar que eres tú", "Mientras exista tu cuenta"],
            ["Huella del navegador con que entras", "Tú", "Avisarte de un dispositivo nuevo", "Hasta un tiempo sin usarlo o hasta eliminar tu cuenta"],
            ["Suscripción a notificaciones de tu navegador, si la activas", "Tú", "Enviarte avisos", "Hasta que la desactives, dejes la empresa o elimines tu cuenta"],
            ["Número de WhatsApp o cuenta de Teams, si los conectas", "Tú", "Enviarte los avisos de Abastín", "Hasta que los quites, dejes la empresa o elimines tu cuenta"],
            ["Tus conversaciones con Abastín", "Tú", "Responderte", `${textoDePlazo("retencion_conversacion_dias_corridos")} o hasta que elimines tu cuenta`],
            ["Nombre, correo y teléfono de los contactos de tus proveedores", "Proveedores que carga la empresa", "Enviar y seguir órdenes de compra", "Mientras exista la empresa"],
            ["Dirección IP en acciones de seguridad", "Tú", "Investigar incidentes", textoDePlazo("retencion_auditoria_meses")],
            [
              "Correo de la persona invitada",
              "Persona invitada",
              "Enviar y aceptar la invitación",
              `Se reemplaza por un valor anónimo a los ${textoDePlazo("retencion_invitacion_dias_corridos")} de quedar aceptada, vencida o revocada`,
            ],
            [
              "Nombre, correo y teléfono de contacto",
              "Quien pide un plan Premium o Corporativo",
              "Agendar y seguir la solicitud",
              `${textoDePlazo("retencion_solicitud_plan_pago_meses")} desde que la solicitud termina`,
            ],
          ],
        },
        {
          tipo: "parrafo",
          texto:
            "Los datos de tu empresa (ventas, stock, productos y proveedores) los guardamos solo para prestarte el servicio, por los plazos de la sección siguiente.",
        },
      ],
    },
    {
      id: "plazos",
      titulo: "Cuánto tiempo los guardamos",
      bloques: [
        {
          tipo: "tabla",
          titulo: "Plazos de conservación",
          columnas: ["Dato", "Plazo"],
          filas: clavesDeRetencion().map((clave) => [DATO_DE_RETENCION[clave] ?? clave, textoDePlazo(clave)]),
        },
        {
          tipo: "parrafo",
          texto:
            "Lo demás (productos, proveedores, órdenes de compra, recepciones, traslados y registros de carga) se conserva mientras exista la empresa y se borra con ella. Estos son los plazos previstos: en la versión de prueba todavía no hay un borrado automático para todos ellos, y algunos datos se pueden conservar más tiempo hasta que los borremos a mano o lo pidas.",
        },
      ],
    },
    {
      id: "proveedores",
      titulo: "Con quién compartimos los datos",
      bloques: [{ tipo: "parrafo", texto: "Usamos los proveedores de la lista de subencargados, cada uno con su país. Si entras con Google o Microsoft, o conectas WhatsApp o Teams, ese servicio también recibe los datos necesarios según sus propias condiciones. No vendemos tus datos." }],
    },
    {
      id: "transferencia",
      titulo: "Transferencia a otros países",
      bloques: [
        {
          tipo: "parrafo",
          texto:
            "Guardamos y procesamos los datos en Estados Unidos (costa este). El correo sale por São Paulo, Brasil, y el dominio y el correo de contacto pasan por la red mundial de Cloudflare. " + COMPROMISO_ACUERDOS,
        },
      ],
    },
    {
      id: "derechos",
      titulo: "Tus derechos",
      bloques: [
        {
          tipo: "parrafo",
          texto: `Puedes pedir ver, corregir y borrar tus datos. Desde Perfil puedes corregir tu nombre, cambiar tu contraseña y eliminar tu cuenta; esto último también en la página /eliminar-cuenta, aunque no tengas una empresa o no hayas aceptado los términos. Un Administrador puede descargar en Configuración los datos de su empresa, en un archivo ZIP con planillas CSV que no trae contraseñas, credenciales ni las conversaciones de otras personas; también en la página /descargar-datos, aunque no acepte una versión nueva de los términos. Para pedir una copia de tus propios datos o ejercer otro derecho, escribe a ${CORREO_PRIVACIDAD}; respondemos en un máximo de ${CLAVES_WEB.derechos_respuesta_dias_corridos} días corridos. Si tu solicitud trata de datos de clientes o proveedores de una empresa, la derivamos a esa empresa, que es la responsable.`,
        },
      ],
    },
    {
      id: "seguridad",
      titulo: "Cómo protegemos tus datos",
      bloques: [
        {
          tipo: "lista",
          items: [
            "Las contraseñas se guardan solo como una huella cifrada.",
            "Cada empresa ve únicamente sus propios datos, y cada persona solo lo que su rol permite.",
            "Todo viaja cifrado entre tu navegador y Abasto.",
            "Las acciones importantes quedan registradas en la auditoría de la empresa.",
            "Las sesiones vencen y puedes cerrar la tuya; al cambiar tu contraseña se cierran las demás.",
            "En el piloto puede no haber copias de respaldo automáticas.",
          ],
        },
      ],
    },
    {
      id: "vulneraciones",
      titulo: "Si hay una vulneración de seguridad",
      bloques: [
        {
          tipo: "parrafo",
          texto: `Si confirmamos una vulneración que afecte datos personales con riesgo razonable para sus titulares, avisamos a los Administradores de las empresas afectadas, por correo, en un máximo de ${CLAVES_WEB.incidente_aviso_empresas_horas} horas: qué pasó, cuándo, qué datos, qué hicimos y a quién contactar.`,
        },
      ],
    },
    {
      id: "despues_del_borrado",
      titulo: "Qué queda fuera de Abasto después de un borrado",
      bloques: [
        {
          tipo: "parrafo",
          texto: `Al eliminar tu cuenta borramos tus formas de entrar, tus sesiones, tus preferencias, tus canales (WhatsApp y Teams), tus suscripciones a notificaciones y el contenido de tus conversaciones con Abastín, y reemplazamos tu nombre y tu correo por un valor anónimo. El registro de auditoría no se puede modificar: conserva tu identificador, que se muestra como «Usuario eliminado», y los cambios de nombre anteriores al ${fechaLarga(FECHA_VIGENCIA)} pueden conservar el nombre escrito hasta ${textoDePlazo("retencion_auditoria_meses")}. Tu nombre también puede seguir en textos ya escritos, como avisos, correos enviados u observaciones de órdenes.`,
        },
        {
          tipo: "parrafo",
          texto:
            "Al borrar una empresa, cuando vence el plazo para cancelar, borramos sus datos y las cuentas que solo pertenecen a ella. Conservamos un registro mínimo, sin su nombre ni su RUT: su identificador, las fechas del borrado, si lo pidió un Administrador o el equipo de Abasto y cuántas filas se borraron; y, en la auditoría de la plataforma, quién hizo qué y cuándo, sin texto libre.",
        },
        {
          tipo: "parrafo",
          texto: `Al borrar una empresa o una cuenta quedan fuera de Abasto los registros del correo transaccional (por el plazo de ese proveedor), los eventos del monitoreo con identificadores, los registros del servidor y lo que conserve el proveedor del modelo de lenguaje. Si hay copias de respaldo con esos datos, vencen a más tardar a los ${CLAVES_WEB.retencion_respaldo_dias_corridos} días corridos.`,
        },
      ],
    },
    {
      id: "cambios",
      titulo: "Cómo te avisamos de los cambios",
      bloques: [
        {
          tipo: "parrafo",
          texto: `Publicamos cada cambio en esta página, con la fecha del texto. Cuando hay una versión nueva, te pedimos aceptarla en tu siguiente ingreso. ${AVISO_CAMBIO_SUBENCARGADOS}`,
        },
      ],
    },
  ],
};
