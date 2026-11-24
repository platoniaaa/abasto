import type { DocumentoLegal } from "./modelo";

/** Proveedor, para qué, qué datos procesa y dónde (06 RF-SEG-026.CA2: cada subencargado con su país). */
export const SUBENCARGADOS: readonly (readonly [string, string, string, string])[] = [
  ["Supabase", "Base de datos", "Todos los datos de las cuentas y de las empresas", "Estados Unidos (costa este)"],
  ["Render", "Alojamiento de la API y del trabajador", "Los datos de la empresa mientras se procesan, y registros del servidor", "Estados Unidos (costa este)"],
  ["Vercel", "Alojamiento de la web", "Las páginas que ves, direcciones IP y registros de solicitudes", "Estados Unidos"],
  ["Resend", "Envío de correo", "Nombre y correo de quien recibe el correo, y el contenido del correo", "Brasil (São Paulo)"],
  ["Cloudflare", "Dominio y correo de contacto", "Las consultas al dominio y los correos que escribes a nuestra dirección de contacto", "Red mundial, en varios países"],
  ["Sentry", "Monitoreo de errores", "Códigos de error e identificadores, sin datos personales ni de negocio", "Estados Unidos"],
  [
    "Anthropic",
    "Modelo de lenguaje de Abastín, solo si está conectado",
    "El texto de tus conversaciones con Abastín y los datos de la empresa que se usen para responder",
    "Estados Unidos",
  ],
];

export const SUBENCARGADOS_DOCUMENTO: DocumentoLegal = {
  titulo: "Subencargados",
  introduccion: "Estos son los proveedores que procesan datos por encargo de Abasto, qué datos procesa cada uno y en qué país.",
  secciones: [
    {
      id: "lista",
      titulo: "Lista de subencargados",
      bloques: [
        {
          tipo: "tabla",
          titulo: "Subencargados de Abasto",
          columnas: ["Proveedor", "Para qué", "Qué datos procesa", "País"],
          filas: SUBENCARGADOS,
        },
      ],
    },
    {
      id: "cambios",
      titulo: "Cómo te avisamos si cambian",
      bloques: [
        {
          tipo: "parrafo",
          texto:
            "Si agregamos o cambiamos un proveedor, actualizamos esta página y avisamos a los Administradores de cada empresa con anticipación. Pueden oponerse y pedir una copia de sus datos.",
        },
      ],
    },
  ],
};
