/** Comprar más de lo sugerido no se traba (decisión del fundador, bloque 4): sobre el doble solo se avisa. */
export const TEXTO_SOBRE_EL_DOBLE =
  "Estás pidiendo más del doble de lo que sugiere Abasto. Es tu decisión; si nos cuentas por qué, aprendemos de tus compras.";

export function sobreElDoble(cantidad: number, sugerido: number | null | undefined): boolean {
  return sugerido != null && sugerido > 0 && cantidad > 2 * sugerido;
}
