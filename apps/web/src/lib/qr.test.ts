import { describe, expect, it } from "vitest";

import { invierte, modulosDeDatos, multiplicar, palabrasDeDatos, posicionesDeAlineacion, qr, qrComoSvg } from "./qr";

// Lector independiente para la prueba: lee la información de formato, quita la máscara, recorre las palabras, separa los
// bloques, comprueba Reed-Solomon con los síndromes (no con el mismo cálculo del resto) y decodifica el modo byte.
const ECC = [-1, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26];
const BLOQUES = [-1, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5];

function esFuncion(version: number, tamano: number): boolean[][] {
  const f = Array.from({ length: tamano }, () => new Array<boolean>(tamano).fill(false));
  const marcar = (x: number, y: number) => {
    if (x >= 0 && y >= 0 && x < tamano && y < tamano) f[y][x] = true;
  };
  for (let i = 0; i < tamano; i++) {
    marcar(6, i);
    marcar(i, 6);
  }
  for (const [cx, cy] of [[3, 3], [tamano - 4, 3], [3, tamano - 4]])
    for (let d = -4; d <= 4; d++) for (let e = -4; e <= 4; e++) marcar(cx + d, cy + e);
  const pos = posicionesDeAlineacion(version);
  pos.forEach((a, i) =>
    pos.forEach((b, j) => {
      if ((i === 0 && j === 0) || (i === 0 && j === pos.length - 1) || (i === pos.length - 1 && j === 0)) return;
      for (let d = -2; d <= 2; d++) for (let e = -2; e <= 2; e++) marcar(a + d, b + e);
    }),
  );
  for (let i = 0; i < 9; i++) {
    marcar(8, i);
    marcar(i, 8);
  }
  for (let i = 0; i < 8; i++) {
    marcar(tamano - 1 - i, 8);
    marcar(8, tamano - 1 - i);
  }
  if (version >= 7)
    for (let i = 0; i < 18; i++) {
      marcar(tamano - 11 + (i % 3), Math.floor(i / 3));
      marcar(Math.floor(i / 3), tamano - 11 + (i % 3));
    }
  return f;
}

function leer(texto: string): string {
  const { tamano, version, modulos } = qr(texto);
  // Formato (copia junto al buscador de arriba a la izquierda).
  let formato = 0;
  const lugares: [number, number][] = [[8, 0], [8, 1], [8, 2], [8, 3], [8, 4], [8, 5], [8, 7], [8, 8], [7, 8], [5, 8], [4, 8], [3, 8], [2, 8], [1, 8], [0, 8]];
  lugares.forEach(([x, y], i) => (formato |= (modulos[y][x] ? 1 : 0) << i));
  formato ^= 0x5412;
  const nivel = formato >>> 13;
  const mascara = (formato >>> 10) & 7;
  expect(nivel).toBe(0); // corrección M
  const funcion = esFuncion(version, tamano);
  const bits: number[] = [];
  for (let derecha = tamano - 1; derecha >= 1; derecha -= 2) {
    if (derecha === 6) derecha = 5;
    for (let v = 0; v < tamano; v++)
      for (let j = 0; j < 2; j++) {
        const x = derecha - j;
        const y = ((derecha + 1) & 2) === 0 ? tamano - 1 - v : v;
        if (!funcion[y][x]) bits.push((modulos[y][x] !== invierte(mascara, x, y)) ? 1 : 0);
      }
  }
  const total = Math.floor(modulosDeDatos(version) / 8);
  const palabras: number[] = [];
  for (let i = 0; i < total; i++) palabras.push(bits.slice(i * 8, i * 8 + 8).reduce((a, b) => (a << 1) | b, 0));
  const nBloques = BLOQUES[version];
  const largoEcc = ECC[version];
  const cortos = nBloques - (total % nBloques);
  const largoCorto = Math.floor(total / nBloques);
  const largos = Array.from({ length: nBloques }, (_, i) => largoCorto - largoEcc + (i < cortos ? 0 : 1));
  const bloques: number[][] = largos.map(() => []);
  let k = 0;
  for (let i = 0; i < Math.max(...largos); i++) bloques.forEach((b, j) => i < largos[j] && b.push(palabras[k++]));
  for (let i = 0; i < largoEcc; i++) bloques.forEach((b) => b.push(palabras[k++]));
  // Síndromes: el bloque, como polinomio, se anula en α^0 … α^(ecc-1).
  for (const b of bloques) {
    let alfa = 1;
    for (let i = 0; i < largoEcc; i++) {
      const valor = b.reduce((acc, c) => multiplicar(acc, alfa) ^ c, 0);
      expect(valor).toBe(0);
      alfa = multiplicar(alfa, 2);
    }
  }
  const datos = bloques.flatMap((b, j) => b.slice(0, largos[j]));
  expect(datos.length).toBe(palabrasDeDatos(version));
  const flujo = datos.flatMap((d) => Array.from({ length: 8 }, (_, i) => (d >>> (7 - i)) & 1));
  const tomar = (n: number) => flujo.splice(0, n).reduce((a, b) => (a << 1) | b, 0);
  expect(tomar(4)).toBe(0b0100);
  const largo = tomar(version <= 9 ? 8 : 16);
  return new TextDecoder().decode(new Uint8Array(Array.from({ length: largo }, () => tomar(8))));
}

describe("QR del enlace wa.me", () => {
  it("se lee de vuelta con el texto exacto, en varias versiones", () => {
    const enlace = "https://wa.me/56900000000?text=Conectar%20Abasto%3A%20AB-ABCDE-FGHJK-MNPQR-STUVW";
    for (const texto of ["hola", enlace, `${enlace}&x=${"9".repeat(60)}`, "Conectar Abastín ñandú"]) expect(leer(texto)).toBe(texto);
  });

  it("tiene los tres buscadores y crece con el texto", () => {
    const chico = qr("hola");
    expect(chico.version).toBe(1);
    expect(chico.tamano).toBe(21);
    const grande = qr("x".repeat(150));
    expect(grande.version).toBe(8);
    expect(grande.tamano).toBe(49);
    for (const { modulos, tamano } of [chico, grande])
      for (const [x, y] of [[0, 0], [tamano - 7, 0], [0, tamano - 7]]) {
        expect(modulos[y][x]).toBe(true);
        expect(modulos[y + 1][x + 1]).toBe(false);
        expect(modulos[y + 3][x + 3]).toBe(true);
      }
    expect(() => qr("x".repeat(400))).toThrow("no cabe");
  });

  it("se dibuja como SVG con margen", () => {
    const { vista, trazo } = qrComoSvg("hola");
    expect(vista).toBe("0 0 29 29");
    expect(trazo.startsWith("M4 4h1v1h-1z")).toBe(true);
  });
});
