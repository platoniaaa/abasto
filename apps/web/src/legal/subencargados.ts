import type { DocumentoLegal } from "./modelo";

/** El país de todos los proveedores de la versión de prueba (06 RF-SEG-026.CA2: cada subencargado con su país). */
export const PAIS_DE_LOS_SUBENCARGADOS = "Estados Unidos";

/** Proveedor, para qué y qué datos procesa. */
export const SUBENCARGADOS: readonly (readonly [string, string, string])[] = [
  ["Supabase", "Base de datos", "Todos los datos de las cuentas y de las empresas"],
  ["Vercel", "Alojamiento de la web", "Las páginas que ves, direcciones IP y registros de solicitudes"],
  ["Render", "Alojamiento de la API y del trabajador", "Los datos de la empresa mientras se procesan, y registros sin contenido de negocio"],
  ["Anthropic", "Modelo de lenguaje de Abastín", "El texto de tus conversaciones con Abastín y los datos de la empresa que se usen para responder"],
  ["Resend", "Envío de correo", "Nombre y correo de quien recibe el correo, y el contenido del correo"],
  ["Sentry", "Monitoreo de errores", "Códigos de error e identificadores, sin datos personales ni de negocio"],
  ["AWS (respaldo)", "Copias de respaldo externas", "Una copia de la base de datos"],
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
          filas: SUBENCARGADOS.map(([proveedor, paraQue, datos]) => [proveedor, paraQue, datos, PAIS_DE_LOS_SUBENCARGADOS]),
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
            "Si agregamos o cambiamos un proveedor, actualizamos esta página y avisamos a los Administradores de cada empresa con anticipación. Pueden oponerse y descargar sus datos.",
        },
      ],
    },
  ],
};
