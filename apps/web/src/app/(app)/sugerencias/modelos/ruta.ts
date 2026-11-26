/** `destino` con los parámetros cambiados (`null` los quita; los demás se conservan). */
export function conParametros(destino: string, cambios: Record<string, string | null>): string {
  const url = new URL(destino, "http://abasto.local");
  for (const [clave, valor] of Object.entries(cambios)) {
    if (valor === null) url.searchParams.delete(clave);
    else url.searchParams.set(clave, valor);
  }
  return `${url.pathname}${url.search}`;
}
