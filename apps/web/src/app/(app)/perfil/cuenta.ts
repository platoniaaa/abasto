/** El resultado de un formulario de la cuenta. Nunca lleva contraseñas ni códigos; `nombre` es lo escrito, para no perderlo. */
export type EstadoCuenta = { error?: string; exito?: string; nombre?: string };

/** Lo que se escribe para confirmar la baja de la cuenta. */
export const PALABRA_ELIMINAR = "ELIMINAR";
