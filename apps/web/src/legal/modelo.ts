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

/** El contacto de Abasto, también para privacidad. */
export const CORREO_PRIVACIDAD = "contacto@abastoapp.cl";

/** Versión de los términos y la política: es `terminos_version_vigente` de la semilla (01 RF-PLAT-007). */
export const VERSION_LEGAL: string = CLAVES_WEB.terminos_version_vigente;

/**
 * Cómo se versiona la aceptación: cada persona guarda en `usuario.terminos_version` la versión que aceptó y la API la compara con
 * `terminos_version_vigente` de `configuracion_plataforma` (solo inserción, sembrada por migraciones). Cambiar el texto no pide
 * aceptarlo de nuevo: para eso hay que sembrar una versión nueva con una migración de datos, correr `abasto_api.claves_web exportar`
 * e `infra.local.claves_auth --escribir`, y poner aquí las dos fechas. Una prueba fija la huella del texto de cada versión para que
 * ningún cambio pase sin decidirlo.
 *
 * Desde cuándo rige esta versión.
 */
export const FECHA_VIGENCIA = "2026-11-02";

/** Última edición del texto. Distinta de la vigencia mientras la versión siga siendo de prueba y sin revisión legal. */
export const FECHA_TEXTO = "2026-11-24";

const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];

/** `2026-11-02` → `2 de noviembre de 2026`. */
export function fechaLarga(fechaIso: string): string {
  const [anio, mes, dia] = fechaIso.split("-").map(Number);
  return `${dia} de ${MESES[(mes ?? 1) - 1]} de ${anio}`;
}

export const AVISO_TEXTO_DE_PRUEBA =
  "Este es el texto de la versión de prueba de Abasto, para un piloto gratuito: todavía no tiene revisión legal y va a cambiar cuando la tenga.";
