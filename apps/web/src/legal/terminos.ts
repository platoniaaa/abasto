import { CLAVES_WEB } from "../lib/claves_web";
import { CORREO_PRIVACIDAD, type DocumentoLegal } from "./modelo";

const parrafo = (id: string, titulo: string, texto: string) => ({ id, titulo, bloques: [{ tipo: "parrafo" as const, texto }] });

export const TERMINOS: DocumentoLegal = {
  titulo: "Términos de servicio",
  introduccion: "Estos términos regulan el uso de Abasto, el servicio que dice a las pymes de Chile qué comprar, cuánto y cuándo.",
  secciones: [
    parrafo(
      "servicio",
      "Qué es Abasto",
      "Abasto usa las ventas y el stock de tu empresa para sugerir qué comprar, cuánto y cuándo. Está en un piloto gratuito y limitado.",
    ),
    parrafo(
      "cuenta",
      "Tu cuenta",
      "Cada persona usa su propia cuenta, con su correo y una contraseña o con Google o Microsoft, si esa opción está disponible. No compartas tu contraseña: eres responsable de lo que se haga con tu cuenta. Puedes eliminar tu cuenta desde Perfil o en la página /eliminar-cuenta, aunque no tengas una empresa o no aceptes estos términos; si eres el único Administrador de una empresa, antes tienes que nombrar a otro o pedir el borrado de la empresa en Configuración.",
    ),
    parrafo(
      "empresas",
      "Empresas y equipo",
      "Quien crea una empresa queda como su Administrador. El Administrador invita a su equipo, elige el rol de cada persona (Administrador, Comprador o Encargado de sucursal) y responde por quién accede a los datos de su empresa. Cada empresa ve solo sus propios datos.",
    ),
    parrafo(
      "planes",
      "Planes y límites",
      "El piloto es gratuito: no pedimos medio de pago ni cobramos. La app muestra los planes Premium y Corporativo con sus precios: hasta la revisión legal son una referencia, «Contratar» solo registra tu solicitud y no se cobra. La prueba tiene fecha de término. La prueba y cada plan tienen límites de sucursales, usuarios y productos; cuando llegas a un límite, Abasto te avisa y no te deja pasar de él. Al terminar la prueba puedes ver tus datos, pero no cambiarlos hasta que tu empresa tenga un plan.",
    ),
    parrafo(
      "datos",
      "Tus datos",
      "Hasta la revisión legal, el piloto no es para datos de clientes reales: úsalo con datos de ejemplo. Los datos que cargas son de tu empresa. Abasto los usa solo para prestarte el servicio, no los vende y no los usa para entrenar modelos. La política de privacidad explica qué datos guardamos, por cuánto tiempo y con qué proveedores.",
    ),
    parrafo(
      "uso",
      "Uso aceptable",
      "No uses Abasto para fines ilícitos, para acceder a datos de otras empresas ni para dañar o sobrecargar el servicio.",
    ),
    parrafo(
      "disponibilidad",
      "Disponibilidad",
      "Esta es una versión de prueba: puede tener fallas, cambios y pausas por mantención, y no garantiza continuidad. Puede no tener copias de respaldo automáticas: conserva tus archivos originales.",
    ),
    parrafo(
      "baja",
      "Baja de una empresa",
      `Un Administrador puede descargar los datos de su empresa y pedir su borrado en Configuración, en «Descargar los datos o eliminar la empresa». Si no puede entrar o no acepta una versión nueva de estos términos, puede pedir el borrado escribiendo a ${CORREO_PRIVACIDAD}. El plazo es de ${CLAVES_WEB.eliminacion_gracia_dias_corridos} días corridos desde el pedido: mientras tanto nadie de la empresa puede usar Abasto y un Administrador puede descargar los datos o cancelar el borrado, aunque no acepte la versión nueva. Vencido el plazo, se borran los datos de la empresa y las cuentas que solo pertenecen a ella, y no se puede deshacer. Los pedidos hechos por correo o para una empresa suspendida los programa o cancela el equipo de Abasto.`,
    ),
    parrafo(
      "cambios",
      "Cambios en estos términos",
      "Publicamos cada cambio en esta página, con la fecha del texto. Cuando hay una versión nueva, te pedimos aceptarla en tu siguiente ingreso, antes de seguir usando Abasto.",
    ),
    parrafo("contacto", "Ley aplicable y contacto", `Estos términos se rigen por las leyes de Chile. Para consultas, escribe a ${CORREO_PRIVACIDAD}.`),
  ],
};
