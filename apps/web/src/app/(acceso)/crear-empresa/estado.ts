/** Lo que devuelve la acción de registrar cuando no pudo: el error, lo escrito, de dónde vino y la clave del próximo intento. */
export type EstadoRegistro = { error: string | null; empresa: string; desde: "chat" | "formulario" | null; clave: string };
