import "server-only";

// Solo ambiente local: el buzón de archivos descarta lo que no es `@abasto.test`, así que el enlace de verificación se guarda en memoria
// para mostrarlo en pantalla. Fuera de `local` no guarda nada ni entrega nada.
// TODO(definitiva): sale cuando exista el correo real; el enlace en memoria es solo para ambiente local.
type Almacen = { enlacesVerificacion?: Map<string, string> };

const almacen = globalThis as typeof globalThis & Almacen;

const esLocal = () => process.env.ABASTO_AMBIENTE === "local";

export function guardarEnlaceLocal(correo: string, enlace: string): void {
  if (!esLocal()) return;
  almacen.enlacesVerificacion ??= new Map();
  almacen.enlacesVerificacion.set(correo.trim().toLowerCase(), enlace);
}

export function enlaceLocal(correo: string): string | null {
  if (!esLocal()) return null;
  return almacen.enlacesVerificacion?.get(correo.trim().toLowerCase()) ?? null;
}
