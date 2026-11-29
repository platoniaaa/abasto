// Azar repetible: el mismo texto da siempre el mismo número. Así el ejemplo no cambia entre una carga y otra, y la venta de
// un producto en un día dado es la misma aunque el ejemplo se genere otro día.

/** FNV-1a de 32 bits con una mezcla final (la de MurmurHash3), para que textos parecidos no den números parecidos. */
function mezclar(texto: string): number {
  let h = 0x811c9dc5;
  for (let i = 0; i < texto.length; i++) {
    h ^= texto.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  h ^= h >>> 16;
  h = Math.imul(h, 0x85ebca6b);
  h ^= h >>> 13;
  h = Math.imul(h, 0xc2b2ae35);
  h ^= h >>> 16;
  return h >>> 0;
}

/** Un número en [0, 1) que depende solo de las partes. */
export function azar(...partes: (string | number)[]): number {
  return mezclar(partes.join("|")) / 0x1_0000_0000;
}

/** Un entero de una distribución de Poisson de media `media`, elegido con `u` en [0, 1). */
export function poisson(media: number, u: number): number {
  if (media <= 0) return 0;
  let k = 0;
  let p = Math.exp(-media);
  let acumulado = p;
  // El tope evita un ciclo largo si `u` cae en la cola por redondeo.
  while (u > acumulado && k < media * 4 + 20) {
    k += 1;
    p *= media / k;
    acumulado += p;
  }
  return k;
}
