import "server-only";

// Solo ambiente local: el buzón de archivos descarta lo que no es `@abasto.test`, así que los enlaces de verificación y de
// recuperación de contraseña se guardan en memoria para mostrarlos en pantalla. Fuera de `local` no guarda nada ni entrega nada.
// TODO(definitiva): sale cuando exista el correo real; el enlace en memoria es solo para ambiente local.
export type TipoEnlace = "verificacion" | "recuperacion";

type Almacen = { enlacesLocales?: Map<string, string> };

const almacen = globalThis as typeof globalThis & Almacen;

const esLocal = () => process.env.ABASTO_AMBIENTE === "local";
const clave = (tipo: TipoEnlace, correo: string) => `${tipo}:${correo.trim().toLowerCase()}`;

export function guardarEnlaceLocal(correo: string, enlace: string, tipo: TipoEnlace = "verificacion"): void {
  if (!esLocal()) return;
  almacen.enlacesLocales ??= new Map();
  almacen.enlacesLocales.set(clave(tipo, correo), enlace);
}

export function enlaceLocal(correo: string, tipo: TipoEnlace = "verificacion"): string | null {
  if (!esLocal()) return null;
  return almacen.enlacesLocales?.get(clave(tipo, correo)) ?? null;
}
