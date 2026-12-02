// Borradores de los documentos legales para clientes reales (B10). NO están vigentes: son la base para que un abogado los revise.
// Las páginas vigentes de la versión de prueba siguen en `terminos.ts`, `privacidad.ts` y `subencargados.ts`.
// Lo que va entre corchetes ([RAZÓN SOCIAL], [RUT], ...) lo completa el fundador con la SpA constituida.
import { CLAVES_WEB } from "../lib/claves_web";
import { CORREO_PRIVACIDAD, type DocumentoLegal, type SeccionLegal } from "./modelo";
import { responsableDeBorrador } from "./responsable";
import { SUBENCARGADOS } from "./subencargados";
import { TERMINOS } from "./terminos";

export const MARCA_BORRADOR = "BORRADOR — revisar con abogado";
export const AVISO_BORRADOR =
  "Este documento es un BORRADOR preparado para revisión legal. No está vigente, no reemplaza a los términos y la política que aceptaste y no constituye asesoría legal.";

const RESPONSABLE = responsableDeBorrador();
const CORREO = CORREO_PRIVACIDAD;

const p = (texto: string) => ({ tipo: "parrafo" as const, texto });
const l = (...items: string[]) => ({ tipo: "lista" as const, items });
const s = (id: string, titulo: string, ...bloques: SeccionLegal["bloques"][number][]): SeccionLegal => ({ id, titulo, bloques });

export const BORRADOR_TERMINOS: DocumentoLegal = {
  titulo: "Términos de servicio",
  introduccion: `Estos términos regulan el contrato entre ${RESPONSABLE} y la empresa que contrata Abasto (el «Cliente»), y el uso que hacen de Abasto las personas que el Cliente invita.`,
  secciones: [
    s("objeto", "1. El servicio", p("Abasto es un software como servicio que, con las ventas, el stock y los datos de proveedores que carga el Cliente, calcula sugerencias de compra y traslado, prepara órdenes de compra y las envía a los proveedores cuando el Cliente lo aprueba. El servicio incluye un asistente conversacional.")),
    s(
      "sugerencias",
      "2. Las sugerencias no son una garantía",
      p("Las cantidades, fechas y alertas son estimaciones calculadas con los datos que entrega el Cliente. El Cliente decide y aprueba cada compra. Abasto no responde por quiebres de stock, sobrestock ni pérdidas que resulten de datos incompletos o erróneos, de decisiones del Cliente o de incumplimientos de sus proveedores."),
      p("El asistente conversacional usa un modelo de lenguaje de un tercero. Sus respuestas pueden contener errores; los números que muestra salen siempre del motor de cálculo de Abasto, no del modelo."),
    ),
    s(
      "cuentas",
      "3. Cuentas, roles y seguridad",
      l(
        "Cada persona usa su propia cuenta y es responsable de mantener su contraseña y su segunda clave (2FA) en reserva.",
        "Los Administradores (dueños) deben activar la segunda clave para administrar la empresa.",
        "El Cliente responde por las personas que invita y por los permisos que les da; debe quitar el acceso a quien ya no corresponda.",
        "El Cliente avisará de inmediato a Abasto si sospecha un acceso no autorizado.",
      ),
    ),
    s(
      "planes",
      "4. Planes, precios y pago",
      p("Los planes, sus límites y sus precios son los publicados en la página de precios al momento de contratar. Los precios se expresan [en UF / en pesos] más IVA y se facturan [mensualmente / anualmente] por adelantado. [Condiciones de pago, mora y suspensión por no pago: completar con el abogado y el contador.]"),
      p("El plan Gratis no vence. Tiene límites de uso; al llegar a uno, Abasto te avisa, no borra tus datos y lo esencial sigue funcionando. Durante el piloto gratuito y limitado no se cobra."),
    ),
    s(
      "datos",
      "5. Datos del Cliente",
      p("Los datos que el Cliente carga son del Cliente. Abasto los trata solo para prestar el servicio, por encargo del Cliente y según el Acuerdo de tratamiento de datos, que forma parte de estos términos. Abasto no vende los datos ni los usa para entrenar modelos de inteligencia artificial."),
      p("El Cliente declara que tiene derecho a cargar esos datos, incluidos los datos personales de sus trabajadores, contactos de proveedores y clientes, y que informó a sus titulares cuando la ley lo exige."),
    ),
    s(
      "canales",
      "6. Correo, WhatsApp y Teams",
      p("Si el Cliente activa avisos por correo, WhatsApp o Microsoft Teams, autoriza a Abasto a enviar por esos canales los mensajes del servicio a las personas y proveedores que el Cliente indique. Los mensajes por WhatsApp los cursa Meta y los de Teams, Microsoft, con sus propias condiciones. Una orden de compra se envía al proveedor solo con la aprobación expresa de una persona autorizada del Cliente."),
    ),
    s("uso", "7. Uso aceptable", l("No usar Abasto para fines ilícitos ni para tratar datos sin base legal.", "No intentar acceder a datos de otras empresas, probar la seguridad sin autorización escrita ni sobrecargar el servicio.", "No revender el servicio sin un acuerdo escrito.")),
    s(
      "disponibilidad",
      "8. Disponibilidad y soporte",
      p("Abasto hará esfuerzos razonables para mantener el servicio disponible [objetivo de disponibilidad mensual: completar], salvo mantenciones avisadas y causas fuera de su control. El soporte se presta por [correo/WhatsApp] en horario hábil de Chile. [Compensaciones por indisponibilidad, si se ofrecen: completar.]"),
    ),
    s(
      "responsabilidad",
      "9. Límite de responsabilidad",
      p("[Revisar con abogado, considerando la Ley 19.496 cuando aplique.] Salvo dolo o culpa grave, la responsabilidad total de Abasto por cualquier causa se limita al monto pagado por el Cliente en los [doce] meses anteriores al hecho. Abasto no responde por lucro cesante ni daños indirectos."),
    ),
    s(
      "termino",
      "10. Duración, término y devolución de los datos",
      p(`El contrato dura mientras el Cliente tenga un plan vigente. El Administrador puede pedir la baja de la empresa; la empresa queda sin acceso y sus datos se borran definitivamente a los ${CLAVES_WEB.eliminacion_gracia_dias_corridos} días corridos del pedido, plazo en que puede cancelarlo y exportar sus datos. Las copias de respaldo se borran solas en ${CLAVES_WEB.retencion_respaldo_dias_corridos} días corridos.`),
    ),
    s("cambios", "11. Cambios", p("Abasto avisará los cambios de estos términos con al menos 30 días corridos de anticipación, salvo cambios exigidos por ley o de seguridad. Si el Cliente no está de acuerdo, puede terminar el contrato antes de que rijan.")),
    s("ley", "12. Ley aplicable y tribunales", p(`Estos términos se rigen por la ley chilena. [Tribunales competentes / arbitraje: completar.] Contacto: ${CORREO}.`)),
  ],
};

export const BORRADOR_PRIVACIDAD: DocumentoLegal = {
  titulo: "Política de privacidad",
  introduccion: `Esta política explica cómo ${RESPONSABLE} trata datos personales, conforme a la Ley N° 19.628 sobre protección de la vida privada, con las modificaciones de la Ley N° 21.719, vigentes desde el 1 de diciembre de 2026.`,
  secciones: [
    s(
      "roles",
      "1. Responsable y encargado",
      p(`Abasto es responsable de los datos de las cuentas de usuario (nombre, correo, autenticación) y de los datos de contacto comercial de quienes contratan. Respecto de los datos que cada empresa carga (ventas, stock, proveedores, su equipo), la empresa es la responsable y Abasto actúa como encargado de tratamiento, según el Acuerdo de tratamiento de datos.`),
      p(`Contacto de privacidad: ${CORREO}. [Delegado de protección de datos, si se designa: nombre y contacto.]`),
    ),
    s(
      "datos",
      "2. Qué datos tratamos",
      l(
        "Cuenta: nombre, correo, huella cifrada de la contraseña, vínculo con Google o Microsoft si los usas, y la configuración de tu segunda clave (2FA), guardada cifrada.",
        "Seguridad: dirección IP, navegador y fecha de cada sesión y de las acciones sensibles.",
        "Empresa: datos que carga la empresa (productos, ventas, stock, proveedores con su contacto), y quién hizo cada cambio.",
        "Canales: número de WhatsApp o cuenta de Teams de quien recibe avisos, cuando la empresa los activa.",
        "Asistente conversacional: el texto de tus preguntas y sus respuestas.",
      ),
      p("No tratamos datos sensibles en el sentido de la ley. Si la empresa los carga por error, debe avisarnos para eliminarlos."),
    ),
    s(
      "finalidades",
      "3. Para qué y con qué base legal",
      l(
        "Prestar el servicio contratado y administrar la cuenta (ejecución del contrato).",
        "Proteger el servicio, prevenir fraudes y accesos indebidos (interés legítimo y obligación de seguridad).",
        "Cumplir obligaciones legales, tributarias y requerimientos de autoridad (obligación legal).",
        "Enviarte novedades comerciales, solo si lo aceptas, y puedes retirar ese consentimiento cuando quieras (consentimiento).",
      ),
      p("No tomamos decisiones basadas únicamente en tratamientos automatizados que produzcan efectos jurídicos sobre personas: las sugerencias de compra las revisa y aprueba una persona de la empresa."),
    ),
    s("plazos", "4. Cuánto tiempo los guardamos", p(`Mientras la cuenta o la empresa estén activas, y después según la tabla de retención publicada en la política vigente (por ejemplo, auditoría ${CLAVES_WEB.retencion_auditoria_meses} meses y respaldos ${CLAVES_WEB.retencion_respaldo_dias_corridos} días corridos). Al vencer un plazo, el dato se borra o se anonimiza.`)),
    s(
      "terceros",
      "5. Con quién los compartimos",
      p("Solo con los proveedores que nos ayudan a prestar el servicio (subencargados), bajo contratos que los obligan a la confidencialidad y a la seguridad, y con autoridades cuando la ley lo exige. No vendemos datos."),
      { tipo: "tabla", titulo: "Subencargados", columnas: ["Proveedor", "Para qué", "País"], filas: [...SUBENCARGADOS.map(([prov, para, , pais]) => [prov, para, pais]), ["Meta (WhatsApp)", "Mensajes por WhatsApp, si la empresa lo activa", "Estados Unidos"], ["Microsoft (Teams)", "Mensajes por Teams, si la empresa lo activa", "Estados Unidos"]] },
    ),
    s("transferencia", "6. Transferencia internacional", p("Los datos se almacenan y procesan en Estados Unidos (costa este); el correo sale por São Paulo, Brasil. La transferencia se ampara en [cláusulas contractuales tipo / garantías adecuadas que apruebe la Agencia de Protección de Datos Personales: revisar con abogado] y en las medidas de seguridad descritas abajo.")),
    s(
      "derechos",
      "7. Tus derechos",
      p(`Puedes ejercer los derechos de acceso, rectificación, supresión, oposición, portabilidad y bloqueo, escribiendo a ${CORREO} o desde tu Perfil. Respondemos en un máximo de ${CLAVES_WEB.derechos_respuesta_dias_corridos} días corridos. Si tus datos los cargó una empresa (eres trabajador o proveedor de ella), te orientaremos a ejercerlos ante esa empresa y la apoyaremos para responderte.`),
      p("Si no quedas conforme, puedes reclamar ante la Agencia de Protección de Datos Personales."),
    ),
    s("seguridad", "8. Seguridad", l("Cifrado en tránsito (HTTPS) y en reposo.", "Separación estricta de los datos de cada empresa en la base de datos.", "Contraseñas guardadas solo como huella cifrada y segunda clave obligatoria para los dueños.", "Respaldos cifrados con una clave que ningún servicio tiene.", "Registro de quién hizo qué.")),
    s("vulneraciones", "9. Vulneraciones de seguridad", p(`Si ocurre una vulneración que afecte datos personales, la comunicaremos a la Agencia de Protección de Datos Personales y, cuando corresponda, a los titulares y a las empresas afectadas (estas en un máximo de ${CLAVES_WEB.incidente_aviso_empresas_horas} horas), con lo que se sabe: qué pasó, qué datos, qué hicimos y a quién contactar.`)),
    s("cambios", "10. Cambios a esta política", p("Avisamos los cambios relevantes con al menos 30 días corridos de anticipación en la app y por correo.")),
  ],
};

export const BORRADOR_TRATAMIENTO: DocumentoLegal = {
  titulo: "Acuerdo de tratamiento de datos",
  introduccion: `Este acuerdo forma parte de los Términos de servicio entre el Cliente (responsable) y ${RESPONSABLE} (encargado), y regula el tratamiento de datos personales que Abasto hace por cuenta del Cliente, según la Ley N° 19.628 modificada por la Ley N° 21.719.`,
  secciones: [
    s("objeto", "1. Objeto y duración", p("Abasto trata los datos personales que el Cliente carga en el servicio solo para prestarlo, durante la vigencia del contrato y hasta su borrado según la cláusula 9.")),
    s("instrucciones", "2. Instrucciones del Cliente", p("Abasto trata los datos solo según las instrucciones documentadas del Cliente, que son estos términos y la configuración que el Cliente hace en la app. Si una instrucción le parece contraria a la ley, Abasto lo avisará.")),
    s(
      "datos",
      "3. Categorías de datos y titulares",
      l("Trabajadores del Cliente: nombre, correo, rol, número de WhatsApp o cuenta de Teams si se activan los avisos.", "Contactos de proveedores: nombre, correo, teléfono o WhatsApp.", "Datos comerciales sin datos personales: productos, ventas agregadas, stock y órdenes."),
    ),
    s("confidencialidad", "4. Confidencialidad", p("Las personas de Abasto con acceso a los datos están obligadas a la confidencialidad. El acceso de soporte a los datos de una empresa requiere la autorización del Cliente, por un plazo acotado, y queda registrado.")),
    s("seguridad", "5. Medidas de seguridad", p("Abasto mantiene las medidas descritas en la Política de privacidad: cifrado en tránsito y en reposo, aislamiento por empresa en la base de datos, segunda clave para dueños, mínimo privilegio, respaldos cifrados y registro de auditoría.")),
    s(
      "subencargados",
      "6. Subencargados",
      p("El Cliente autoriza a Abasto a usar los subencargados publicados en la página de subencargados. Abasto avisará con anticipación cualquier cambio; el Cliente podrá oponerse por motivos razonables y, si no hay acuerdo, terminar el contrato. Abasto impone a cada subencargado obligaciones equivalentes a las de este acuerdo."),
    ),
    s("asistencia", "7. Asistencia al Cliente", p("Abasto ayudará al Cliente, con las herramientas del servicio, a responder solicitudes de los titulares (acceso, rectificación, supresión, oposición, portabilidad, bloqueo) y a cumplir sus obligaciones de seguridad y de evaluación de impacto cuando corresponda.")),
    s("vulneraciones", "8. Vulneraciones", p(`Abasto avisará al Cliente sin demora indebida, y a más tardar en ${CLAVES_WEB.incidente_aviso_empresas_horas} horas desde que la conozca, toda vulneración de seguridad que afecte sus datos, con la información disponible para que el Cliente cumpla sus deberes de comunicación.`)),
    s("fin", "9. Devolución y borrado", p(`Al terminar el contrato el Cliente puede exportar sus datos. Luego Abasto los borra en ${CLAVES_WEB.eliminacion_gracia_dias_corridos} días corridos, y de los respaldos en ${CLAVES_WEB.retencion_respaldo_dias_corridos} días corridos, salvo lo que la ley obligue a conservar.`)),
    s("auditoria", "10. Información y auditorías", p("Abasto pondrá a disposición del Cliente la información necesaria para demostrar el cumplimiento de este acuerdo. [Auditorías presenciales: condiciones, aviso previo y costos a convenir: revisar con abogado.]")),
  ],
};

/** El texto de la sección «Planes y límites» de la versión 3 de los términos (Gratis para siempre, 25-11-2026). */
export const PLANES_VERSION_3 =
  "El piloto es gratuito: no pedimos medio de pago ni cobramos. La app muestra los planes Premium y Corporativo con sus precios: hasta la revisión legal son una referencia, «Contratar» solo registra tu solicitud y no se cobra. El plan Gratis no vence. Tiene límites de uso; al llegar a uno, Abasto te avisa, no borra tus datos y lo esencial sigue funcionando.";

/**
 * Borrador de la versión 3 de los términos vigentes (Gratis para siempre, 25-11-2026): la versión 2 con «Planes y límites» nuevo,
 * sin la fecha de término de la prueba ni el «no te deja pasar» de los límites, y llamando «versión piloto» a lo que la versión 2
 * llama «versión de prueba». Las versiones 1 y 2 (`versiones/*.json`) no se tocan: son lo que la gente aceptó. Publicarla (con
 * su aviso de cambios y `VERSION_LEGAL = "3"`) lo decide el fundador después de la revisión legal.
 */
export const TERMINOS_VERSION_3: DocumentoLegal = {
  ...TERMINOS,
  secciones: TERMINOS.secciones.map((seccion) => ({
    ...seccion,
    bloques: seccion.bloques.map((bloque) =>
      bloque.tipo !== "parrafo" ? bloque : { ...bloque, texto: seccion.id === "planes" ? PLANES_VERSION_3 : bloque.texto.replaceAll("versión de prueba", "versión piloto") },
    ),
  })),
};

export const BORRADORES = { terminos: BORRADOR_TERMINOS, privacidad: BORRADOR_PRIVACIDAD, "tratamiento-de-datos": BORRADOR_TRATAMIENTO } as const;
