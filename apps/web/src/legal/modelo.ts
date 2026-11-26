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

/** La versión del texto que muestra esta web: la que acepta quien se registra. Rige para los demás desde que se activa. */
export const VERSION_LEGAL: string = "2";

/**
 * Cómo se versiona la aceptación: cada persona guarda en `usuario.terminos_version` la versión que aceptó y la API la compara con
 * `terminos_version_vigente` de `configuracion_plataforma` (solo inserción). Para publicar un texto nuevo: subir `VERSION_LEGAL`,
 * guardar el texto en `versiones/`, poner aquí su fecha, publicar la API y la web, y recién entonces activarlo con
 * `abasto-admin activar-terminos <versión>`. Nunca con una migración: el código anterior no sabe pedir la aceptación a quien ya
 * tiene cuenta. Una prueba compara el texto vigente con el guardado de su versión: siempre se puede probar qué texto se aceptó.
 *
 * Desde cuándo rige esta versión.
 */
export const FECHA_VIGENCIA = "2026-11-26";

/** Qué cambia respecto de la versión anterior, en una frase: se muestra al pedir la aceptación. */
export const CAMBIOS_DE_LA_VERSION =
  "el contacto, los proveedores que usamos, las condiciones del piloto gratuito, qué se borra al eliminar tu cuenta y cómo descargar los datos de tu empresa o pedir su borrado.";

const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];

/** `2026-11-02` → `2 de noviembre de 2026`. */
export function fechaLarga(fechaIso: string): string {
  const [anio, mes, dia] = fechaIso.split("-").map(Number);
  return `${dia} de ${MESES[(mes ?? 1) - 1]} de ${anio}`;
}

export const AVISO_TEXTO_DE_PRUEBA =
  "Abasto está en un piloto gratuito y limitado, y este texto todavía no tiene revisión legal. Hasta que la tenga, Abasto no se ofrece comercialmente y no es para datos de clientes reales.";
