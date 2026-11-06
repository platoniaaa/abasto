import { CLAVES_WEB } from "../lib/claves_web";

export type BloqueLegal =
  | { tipo: "parrafo"; texto: string }
  | { tipo: "lista"; items: readonly string[] }
  | { tipo: "tabla"; titulo: string; columnas: readonly string[]; filas: readonly (readonly string[])[] };

export interface SeccionLegal {
  id: string;
  titulo: string;
  bloques: readonly BloqueLegal[];
}

export interface DocumentoLegal {
  titulo: string;
  introduccion: string;
  secciones: readonly SeccionLegal[];
}

/** Contacto de privacidad de la versión de prueba: una dirección sintética (C1). Se cambia por la real en B10, con la revisión legal. */
export const CORREO_PRIVACIDAD = "privacidad@abasto.test";

/** Versión de los términos y la política: es `terminos_version_vigente` de la semilla (01 RF-PLAT-007). */
export const VERSION_LEGAL: string = CLAVES_WEB.terminos_version_vigente;

/** Desde cuándo rige el texto de esta versión. Se cambia junto con la versión cuando cambia el texto. */
export const FECHA_VIGENCIA = "2026-11-02";

const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];

/** `2026-11-02` → `2 de noviembre de 2026`. */
export function fechaLarga(fechaIso: string): string {
  const [anio, mes, dia] = fechaIso.split("-").map(Number);
  return `${dia} de ${MESES[(mes ?? 1) - 1]} de ${anio}`;
}

export const AVISO_TEXTO_DE_PRUEBA =
  "Este es el texto de la versión de prueba de Abasto: todavía no tiene revisión legal y no se atiende a clientes reales.";
