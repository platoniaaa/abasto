// Código QR (ISO/IEC 18004) para el enlace wa.me de «Conectar mi WhatsApp»: modo byte, corrección M, versiones 1 a 10. Se arma
// en el servidor y se dibuja como SVG, sin librerías ni servicios externos (el enlace lleva un código de un solo uso y no debe
// salir a ningún generador de QR de terceros). Sigue el algoritmo de referencia de Project Nayuki (dominio de las matrices,
// Reed-Solomon en GF(256) con 0x11D, intercalado de bloques y las ocho máscaras con su puntaje).

const ECC_POR_BLOQUE = [-1, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26];
const BLOQUES = [-1, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5];
export const VERSION_MAXIMA = 10;
const BITS_FORMATO_M = 0;

export type MatrizQr = { tamano: number; version: number; mascara: number; modulos: boolean[][] };

function bit(x: number, i: number): boolean {
  return ((x >>> i) & 1) !== 0;
}

export function modulosDeDatos(version: number): number {
  let r = (16 * version + 128) * version + 64;
  if (version >= 2) {
    const n = Math.floor(version / 7) + 2;
    r -= (25 * n - 10) * n - 55;
    if (version >= 7) r -= 36;
  }
  return r;
}

export function palabrasDeDatos(version: number): number {
  return Math.floor(modulosDeDatos(version) / 8) - ECC_POR_BLOQUE[version] * BLOQUES[version];
}

export function multiplicar(x: number, y: number): number {
  let z = 0;
  for (let i = 7; i >= 0; i--) {
    z = (z << 1) ^ ((z >>> 7) * 0x11d);
    z ^= ((y >>> i) & 1) * x;
  }
  return z & 0xff;
}

function divisor(grado: number): number[] {
  const r = new Array<number>(grado).fill(0);
  r[grado - 1] = 1;
  let raiz = 1;
  for (let i = 0; i < grado; i++) {
    for (let j = 0; j < r.length; j++) {
      r[j] = multiplicar(r[j], raiz);
      if (j + 1 < r.length) r[j] ^= r[j + 1];
    }
    raiz = multiplicar(raiz, 0x02);
  }
  return r;
}

function resto(datos: number[], div: number[]): number[] {
  const r = new Array<number>(div.length).fill(0);
  for (const b of datos) {
    const factor = b ^ (r.shift() as number);
    r.push(0);
    div.forEach((c, i) => (r[i] ^= multiplicar(c, factor)));
  }
  return r;
}

/** Los bytes del texto en modo byte, con terminador y relleno, para la versión más chica donde caben. */
function codificar(bytes: Uint8Array): { version: number; datos: number[] } {
  for (let version = 1; version <= VERSION_MAXIMA; version++) {
    const capacidad = palabrasDeDatos(version) * 8;
    const bitsConteo = version <= 9 ? 8 : 16;
    if (4 + bitsConteo + bytes.length * 8 > capacidad) continue;
    const bits: number[] = [];
    const poner = (valor: number, largo: number) => {
      for (let i = largo - 1; i >= 0; i--) bits.push((valor >>> i) & 1);
    };
    poner(0b0100, 4);
    poner(bytes.length, bitsConteo);
    bytes.forEach((b) => poner(b, 8));
    poner(0, Math.min(4, capacidad - bits.length));
    poner(0, (8 - (bits.length % 8)) % 8);
    for (let relleno = 0xec; bits.length < capacidad; relleno ^= 0xec ^ 0x11) poner(relleno, 8);
    const datos: number[] = [];
    for (let i = 0; i < bits.length; i += 8) datos.push(bits.slice(i, i + 8).reduce((a, b) => (a << 1) | b, 0));
    return { version, datos };
  }
  throw new Error("El texto no cabe en un QR de versión 10");
}

function conCorreccion(version: number, datos: number[]): number[] {
  const nBloques = BLOQUES[version];
  const largoEcc = ECC_POR_BLOQUE[version];
  const totales = Math.floor(modulosDeDatos(version) / 8);
  const cortos = nBloques - (totales % nBloques);
  const largoCorto = Math.floor(totales / nBloques);
  const div = divisor(largoEcc);
  const bloques: number[][] = [];
  for (let i = 0, k = 0; i < nBloques; i++) {
    const dat = datos.slice(k, k + largoCorto - largoEcc + (i < cortos ? 0 : 1));
    k += dat.length;
    const ecc = resto(dat, div);
    if (i < cortos) dat.push(0);
    bloques.push(dat.concat(ecc));
  }
  const salida: number[] = [];
  for (let i = 0; i < bloques[0].length; i++)
    bloques.forEach((b, j) => {
      if (i !== largoCorto - largoEcc || j >= cortos) salida.push(b[i]);
    });
  return salida;
}

export function posicionesDeAlineacion(version: number): number[] {
  if (version === 1) return [];
  const n = Math.floor(version / 7) + 2;
  const paso = Math.ceil((version * 4 + 4) / (n * 2 - 2)) * 2;
  const r = [6];
  for (let pos = version * 4 + 17 - 7; r.length < n; pos -= paso) r.splice(1, 0, pos);
  return r;
}

class Lienzo {
  modulos: boolean[][];
  funcion: boolean[][];
  constructor(
    readonly tamano: number,
    readonly version: number,
  ) {
    this.modulos = Array.from({ length: tamano }, () => new Array<boolean>(tamano).fill(false));
    this.funcion = Array.from({ length: tamano }, () => new Array<boolean>(tamano).fill(false));
  }
  fijar(x: number, y: number, oscuro: boolean) {
    this.modulos[y][x] = oscuro;
    this.funcion[y][x] = true;
  }
  patrones() {
    const t = this.tamano;
    for (let i = 0; i < t; i++) {
      this.fijar(6, i, i % 2 === 0);
      this.fijar(i, 6, i % 2 === 0);
    }
    for (const [cx, cy] of [
      [3, 3],
      [t - 4, 3],
      [3, t - 4],
    ])
      for (let dy = -4; dy <= 4; dy++)
        for (let dx = -4; dx <= 4; dx++) {
          const d = Math.max(Math.abs(dx), Math.abs(dy));
          const x = cx + dx;
          const y = cy + dy;
          if (x >= 0 && x < t && y >= 0 && y < t) this.fijar(x, y, d !== 2 && d !== 4);
        }
    const pos = posicionesDeAlineacion(this.version);
    const n = pos.length;
    for (let i = 0; i < n; i++)
      for (let j = 0; j < n; j++) {
        if ((i === 0 && j === 0) || (i === 0 && j === n - 1) || (i === n - 1 && j === 0)) continue;
        for (let dy = -2; dy <= 2; dy++)
          for (let dx = -2; dx <= 2; dx++) this.fijar(pos[i] + dx, pos[j] + dy, Math.max(Math.abs(dx), Math.abs(dy)) !== 1);
      }
    this.formato(0);
    if (this.version >= 7) {
      let r = this.version;
      for (let i = 0; i < 12; i++) r = (r << 1) ^ ((r >>> 11) * 0x1f25);
      const bits = (this.version << 12) | r;
      for (let i = 0; i < 18; i++) {
        const a = t - 11 + (i % 3);
        const b = Math.floor(i / 3);
        this.fijar(a, b, bit(bits, i));
        this.fijar(b, a, bit(bits, i));
      }
    }
  }
  formato(mascara: number) {
    const dato = (BITS_FORMATO_M << 3) | mascara;
    let r = dato;
    for (let i = 0; i < 10; i++) r = (r << 1) ^ ((r >>> 9) * 0x537);
    const bits = ((dato << 10) | r) ^ 0x5412;
    const t = this.tamano;
    for (let i = 0; i <= 5; i++) this.fijar(8, i, bit(bits, i));
    this.fijar(8, 7, bit(bits, 6));
    this.fijar(8, 8, bit(bits, 7));
    this.fijar(7, 8, bit(bits, 8));
    for (let i = 9; i < 15; i++) this.fijar(14 - i, 8, bit(bits, i));
    for (let i = 0; i < 8; i++) this.fijar(t - 1 - i, 8, bit(bits, i));
    for (let i = 8; i < 15; i++) this.fijar(8, t - 15 + i, bit(bits, i));
    this.fijar(8, t - 8, true);
  }
  palabras(datos: number[]) {
    const t = this.tamano;
    let i = 0;
    for (let derecha = t - 1; derecha >= 1; derecha -= 2) {
      if (derecha === 6) derecha = 5;
      for (let v = 0; v < t; v++)
        for (let j = 0; j < 2; j++) {
          const x = derecha - j;
          const y = ((derecha + 1) & 2) === 0 ? t - 1 - v : v;
          if (!this.funcion[y][x] && i < datos.length * 8) {
            this.modulos[y][x] = bit(datos[i >>> 3], 7 - (i & 7));
            i++;
          }
        }
    }
  }
  enmascarar(m: number) {
    for (let y = 0; y < this.tamano; y++)
      for (let x = 0; x < this.tamano; x++)
        if (!this.funcion[y][x] && invierte(m, x, y)) this.modulos[y][x] = !this.modulos[y][x];
  }
  puntaje(): number {
    const t = this.tamano;
    const m = this.modulos;
    let p = 0;
    for (let a = 0; a < t; a++)
      for (const fila of [true, false]) {
        let largo = 1;
        for (let b = 1; b <= t; b++) {
          const igual = b < t && (fila ? m[a][b] === m[a][b - 1] : m[b][a] === m[b - 1][a]);
          if (igual) largo++;
          else {
            if (largo >= 5) p += largo - 2;
            largo = 1;
          }
        }
      }
    for (let y = 0; y < t - 1; y++)
      for (let x = 0; x < t - 1; x++) if (m[y][x] === m[y][x + 1] && m[y][x] === m[y + 1][x] && m[y][x] === m[y + 1][x + 1]) p += 3;
    const oscuros = m.flat().filter(Boolean).length;
    p += Math.floor(Math.abs(oscuros * 20 - t * t * 10) / (t * t)) * 10;
    return p;
  }
}

export function invierte(m: number, x: number, y: number): boolean {
  switch (m) {
    case 0:
      return (x + y) % 2 === 0;
    case 1:
      return y % 2 === 0;
    case 2:
      return x % 3 === 0;
    case 3:
      return (x + y) % 3 === 0;
    case 4:
      return (Math.floor(x / 3) + Math.floor(y / 2)) % 2 === 0;
    case 5:
      return ((x * y) % 2) + ((x * y) % 3) === 0;
    case 6:
      return (((x * y) % 2) + ((x * y) % 3)) % 2 === 0;
    default:
      return (((x + y) % 2) + ((x * y) % 3)) % 2 === 0;
  }
}

/** La matriz del QR de `texto` (UTF-8), con la máscara de menor puntaje. */
export function qr(texto: string): MatrizQr {
  const { version, datos } = codificar(new TextEncoder().encode(texto));
  const palabras = conCorreccion(version, datos);
  let mejor: Lienzo | null = null;
  let mejorPuntaje = Infinity;
  let mejorMascara = 0;
  for (let m = 0; m < 8; m++) {
    const l = new Lienzo(version * 4 + 17, version);
    l.patrones();
    l.palabras(palabras);
    l.enmascarar(m);
    l.formato(m);
    const p = l.puntaje();
    if (p < mejorPuntaje) {
      mejor = l;
      mejorPuntaje = p;
      mejorMascara = m;
    }
  }
  const l = mejor as Lienzo;
  return { tamano: l.tamano, version, mascara: mejorMascara, modulos: l.modulos };
}

/** El QR como un solo `path` SVG, con 4 módulos de margen blanco (lo que piden los lectores). */
export function qrComoSvg(texto: string): { vista: string; trazo: string } {
  const { tamano, modulos } = qr(texto);
  const partes: string[] = [];
  modulos.forEach((fila, y) =>
    fila.forEach((oscuro, x) => {
      if (oscuro) partes.push(`M${x + 4} ${y + 4}h1v1h-1z`);
    }),
  );
  return { vista: `0 0 ${tamano + 8} ${tamano + 8}`, trazo: partes.join("") };
}
