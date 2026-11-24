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
 * e `infra.local.claves_auth --escribir`, guardar el texto nuevo en `versiones/` y poner aquí su fecha (la de la siembra). Una prueba compara el texto
 * vigente con el guardado de su versión: ningún cambio pasa sin una versión nueva, y siempre se puede probar qué texto se aceptó.
 *
 * Desde cuándo rige esta versión.
 */
export const FECHA_VIGENCIA = "2026-11-24";

/** Qué cambia respecto de la versión anterior, en una frase: se muestra al pedir la aceptación. */
export const CAMBIOS_DE_LA_VERSION =
  "el contacto, los proveedores que usamos, las condiciones del piloto gratuito y qué se borra al eliminar tu cuenta.";

const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];

/** `2026-11-02` → `2 de noviembre de 2026`. */
export function fechaLarga(fechaIso: string): string {
  const [anio, mes, dia] = fechaIso.split("-").map(Number);
  return `${dia} de ${MESES[(mes ?? 1) - 1]} de ${anio}`;
}

export const AVISO_TEXTO_DE_PRUEBA =
  "Abasto está en un piloto gratuito y limitado, y este texto todavía no tiene revisión legal. Hasta que la tenga, Abasto no se ofrece comercialmente y no es para datos de clientes reales.";
