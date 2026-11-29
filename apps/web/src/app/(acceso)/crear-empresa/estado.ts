/** El campo al que corresponde un error, para mostrarlo junto a él; `null` es un error de la pantalla (la API no respondió…). */
export type CampoRegistro = "empresa" | "rubro" | null;

/** Lo que devuelve la acción de registrar cuando no pudo: el error, lo escrito y elegido, y la clave del próximo intento. */
export type EstadoRegistro = { error: string | null; campo: CampoRegistro; empresa: string; rubro: string; sistema: string; clave: string };
