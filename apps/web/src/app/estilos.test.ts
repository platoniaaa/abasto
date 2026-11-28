import { readdirSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { expect, test } from "vitest";

const CSS = readFileSync(resolve(__dirname, "globals.css"), "utf-8");

/** Cada declaración `propiedad: valor` de una regla, sin las de variables (`--x`). */
function declaraciones(): { propiedad: string; valor: string }[] {
  const salida: { propiedad: string; valor: string }[] = [];
  for (const m of CSS.replace(/\/\*[\s\S]*?\*\//g, "").matchAll(
    /([a-z-]+)\s*:\s*([^;{}]+);/g,
  )) {
    const propiedad = m[1] ?? "";
    if (!propiedad.startsWith("--"))
      salida.push({ propiedad, valor: (m[2] ?? "").trim() });
  }
  return salida;
}

function variable(nombre: string): string {
  const m = new RegExp(`${nombre}:\\s*(#[0-9a-f]{6})\\s*;`, "i").exec(CSS);
  if (!m) throw new Error(`Falta la variable ${nombre}`);
  return (m[1] ?? "").toLowerCase();
}

function luminancia(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  }) as [number, number, number];
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contraste(a: string, b: string): number {
  const [claro, oscuro] = [luminancia(a), luminancia(b)].sort(
    (x, y) => y - x,
  ) as [number, number];
  return (claro + 0.05) / (oscuro + 0.05);
}

test("D36 · la paleta es la de la maqueta", () => {
  expect(variable("--petroleo")).toBe("#0e5a74");
  expect(variable("--crema")).toBe("#f7f3ea");
  expect(variable("--ambar")).toBe("#f2b134");
  expect(variable("--texto")).toBe("#12262e");
});

test("D36 · el ámbar solo se usa como relleno, nunca como texto ni como borde", () => {
  const conAmbar = declaraciones().filter((d) =>
    /var\(--ambar\)|#f2b134/i.test(d.valor),
  );
  expect(conAmbar.length).toBeGreaterThanOrEqual(2);
  for (const d of conAmbar)
    expect(["background", "background-color"]).toContain(d.propiedad);
});

test("D36 · el semáforo verde, ámbar y rojo no se usa en ninguna regla: está reservado al stock", () => {
  expect(CSS).not.toMatch(/var\(--semaforo-/);
  expect(variable("--semaforo-verde")).toBe("#1f7a4d");
  expect(variable("--semaforo-rojo")).toBe("#b3261e");
});

test("D36 · el foco se ve con un contorno de 3 px y la web es solo clara", () => {
  expect(CSS).toMatch(
    /:focus-visible\s*\{[^}]*outline:\s*3px solid var\(--petroleo\)/,
  );
  expect(CSS).not.toMatch(/prefers-color-scheme/);
});

test("D36 · en pantallas de 860 px o menos el menú pasa a un panel que se abre con el botón", () => {
  expect(CSS).toMatch(
    /@media \(max-width: 860px\)[\s\S]*\.app\[data-menu="abierto"\] \.lateral/,
  );
  expect(CSS).toMatch(/\.boton-menu\s*\{[^}]*display:\s*none/);
});

test("D36 · los pares de colores del texto cumplen el contraste AA (4,5 a 1)", () => {
  const c = (nombre: string) => variable(`--${nombre}`);
  const pares: [string, string][] = [
    ["texto", "crema"],
    ["texto", "blanco"],
    ["crema", "petroleo"],
    ["blanco", "petroleo"],
    ["blanco", "petroleo-oscuro"],
    ["petroleo", "blanco"],
    ["petroleo", "crema"],
    ["petroleo", "azul-suave"],
    ["texto", "ambar"],
    ["texto", "azul-suave"],
    ["texto-2", "blanco"],
    ["texto-2", "crema"],
    ["error", "error-fondo"],
    ["error", "blanco"],
  ];
  for (const [texto, fondo] of pares)
    expect(
      contraste(c(texto), c(fondo)),
      `${texto} sobre ${fondo}`,
    ).toBeGreaterThanOrEqual(4.5);
});

test("D36 · ningún componente usa atributos style: la política de seguridad solo admite estilos de archivo", () => {
  const raiz = resolve(__dirname, "..");
  const archivos = (readdirSync(raiz, { recursive: true }) as string[]).filter(
    (a) => a.endsWith(".tsx") && !a.includes(".test."),
  );
  expect(archivos.length).toBeGreaterThan(8); // 15a: 10 archivos; la Tarea 15b lo sube a 20 (hay más de 20 con el armazón)
  for (const archivo of archivos)
    expect(readFileSync(join(raiz, archivo), "utf-8"), archivo).not.toMatch(
      /\sstyle=\{/,
    );
});

test("en el celular el menú abierto se ve: la clase `abierta` deshace el visibility hidden de globals.css", () => {
  const maqueta = readFileSync(
    resolve(__dirname, "maqueta.css"),
    "utf-8",
  ).replace(/\/\*[\s\S]*?\*\//g, "");
  const movil = maqueta.slice(maqueta.indexOf("@media (max-width:860px){"));
  expect(movil).toMatch(
    /\.lateral\.abierta\{[^}]*transform:none[^}]*visibility:visible/,
  );
});

test("en el celular las tablas de las vistas pasan a tarjetas: se esconde la tabla y se muestra la lista", () => {
  const maqueta = readFileSync(
    resolve(__dirname, "maqueta.css"),
    "utf-8",
  ).replace(/\/\*[\s\S]*?\*\//g, "");
  expect(maqueta).toMatch(/\.tarjetas-movil\{display:none\}/);
  expect(maqueta).toMatch(
    /@media \(max-width:860px\)\{\.tabla-ancha\{display:none\}\}/,
  );
  expect(maqueta.slice(maqueta.indexOf("@media (max-width:860px){"))).toMatch(
    /\.tarjetas-movil\{display:flex/,
  );
});

test("en el celular los rótulos de las tarjetas no se parten y el título de cada grupo se ve", () => {
  const maqueta = readFileSync(
    resolve(__dirname, "maqueta.css"),
    "utf-8",
  ).replace(/\/\*[\s\S]*?\*\//g, "");
  expect(maqueta).toMatch(/\.tarjetas-movil dt\{[^}]*flex:0 1 auto/);
  expect(maqueta).toMatch(/\.tarjetas-movil dd\{[^}]*min-width:0/);
  expect(maqueta).toMatch(/\.tarjetas-titulo\{display:none[;}]/);
  expect(maqueta).toMatch(
    /@media \(max-width:860px\)\{\.tarjetas-titulo\{display:block\}\}/,
  );
});

test("en un teléfono de 320 px los montos y rótulos no se parten a mitad de palabra: el dato baja a su propia línea", () => {
  const maqueta = readFileSync(
    resolve(__dirname, "maqueta.css"),
    "utf-8",
  ).replace(/\/\*[\s\S]*?\*\//g, "");
  expect(maqueta).not.toMatch(
    /.(tarjetas-movil|conteos) d[dt]{[^}]*overflow-wrap:anywhere/,
  );
  expect(maqueta).toMatch(/\.tarjetas-movil dl>div\{[^}]*flex-wrap:wrap/);
  expect(maqueta).toMatch(
    /\.tarjetas-movil dd\{[^}]*margin-left:auto[^}]*overflow-wrap:break-word/,
  );
  expect(maqueta).toMatch(/\.conteos dd\{[^}]*white-space:nowrap/);
});

test("los avisos informativos llevan el borde #c5dde5 también dentro de la app", () => {
  const maqueta = readFileSync(
    resolve(__dirname, "maqueta.css"),
    "utf-8",
  ).replace(/\/\*[\s\S]*?\*\//g, "");
  const base = maqueta.indexOf(".aviso{");
  const info = maqueta.search(/\.aviso--info\{border-color:#c5dde5\}/i);
  expect(base).toBeGreaterThanOrEqual(0);
  expect(info).toBeGreaterThan(base);
});
