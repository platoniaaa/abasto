// Las reglas de estilo de las piezas compartidas del rediseño. Otros paquetes las importan a ciegas y el sistema de diseño se
// arma en paralelo: por eso cada pieza trae su hoja, usa los tokens con valor de respaldo y no declara familias de letra.
import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, test } from "vitest";

const PIEZAS = [
  "Etiqueta",
  "EstadoVacio",
  "AyudaWhatsApp",
  "ListaPasos",
  "abastin/Abastin",
  "abastin/GloboAbastin",
  "abastin/CargandoAbastin",
  "alta/MarcoAlta",
  "alta/PasosAlta",
  "alta/PanelBeneficios",
  "alta/TarjetaEjemplo",
] as const;

const leer = (ruta: string) => readFileSync(resolve(__dirname, ruta), "utf-8");
const sinComentarios = (css: string) => css.replace(/\/\*[\s\S]*?\*\//g, "");
const hoja = (pieza: string) => sinComentarios(leer(`${pieza}.css`));

/** Cada declaración `propiedad: valor` de una hoja, incluidas las variables propias (`--x`). */
function declaraciones(css: string): { propiedad: string; valor: string }[] {
  return Array.from(css.matchAll(/([a-z-]+)\s*:\s*([^;{}]+);/g)).map((m) => ({ propiedad: m[1] ?? "", valor: (m[2] ?? "").trim() }));
}

// Los tokens del sistema con el valor que la dirección del rediseño fija para cada uno: es el respaldo que toda pieza debe usar.
const TOKENS: Record<string, string> = {
  "--petroleo": "#0e5a74",
  "--petroleo-oscuro": "#0a465c",
  "--petroleo-noche": "#073848",
  "--crema": "#f7f3ea",
  "--crema-2": "#efe8d8",
  "--azul-suave": "#e3f0f4",
  "--texto": "#12262e",
  "--texto-2": "#5b6b73",
  "--borde": "#d5dee2",
  "--blanco": "#ffffff",
  "--ambar": "#f2b134",
  "--ambar-suave": "#fdf0cf",
  "--semaforo-verde": "#1f7a4d",
  "--semaforo-rojo": "#b3261e",
  "--radio": "12px",
  "--radio-s": "8px",
  "--radio-l": "20px",
  "--sombra-alta": "0 8px 28px rgba(7, 56, 72, 0.16)",
};

/** Cada uso `var(--nombre…)` con lo que trae después del nombre: `""` si no tiene respaldo, o el respaldo tal cual. */
function usosDeVariables(css: string): { nombre: string; respaldo: string | null }[] {
  const usos: { nombre: string; respaldo: string | null }[] = [];
  const patron = /var\(\s*(--[a-z0-9-]+)\s*(,)?/g;
  for (let m = patron.exec(css); m; m = patron.exec(css)) {
    if (!m[2]) {
      usos.push({ nombre: m[1] ?? "", respaldo: null });
      continue;
    }
    // El respaldo llega hasta el paréntesis que cierra este var(), contando los que se abran dentro.
    let nivel = 1;
    let i = patron.lastIndex;
    for (; i < css.length && nivel > 0; i++) {
      if (css[i] === "(") nivel++;
      else if (css[i] === ")") nivel--;
    }
    usos.push({ nombre: m[1] ?? "", respaldo: css.slice(patron.lastIndex, i - 1).trim() });
  }
  return usos;
}

function luminancia(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  }) as [number, number, number];
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contraste(a: string, b: string): number {
  const [claro, oscuro] = [luminancia(a), luminancia(b)].sort((x, y) => y - x) as [number, number];
  return (claro + 0.05) / (oscuro + 0.05);
}

describe.each(PIEZAS)("%s", (pieza) => {
  test("trae su hoja de estilos al lado y el componente la importa", () => {
    expect(existsSync(resolve(__dirname, `${pieza}.css`))).toBe(true);
    const nombre = pieza.split("/").pop();
    expect(leer(`${pieza}.tsx`)).toContain(`import "./${nombre}.css";`);
  });

  test("no declara familias de letra: solo usa var(--fuente) y var(--fuente-marca)", () => {
    const css = hoja(pieza);
    for (const d of declaraciones(css).filter((d) => d.propiedad === "font-family")) expect(["var(--fuente)", "var(--fuente-marca)"]).toContain(d.valor);
    expect(declaraciones(css).filter((d) => d.propiedad === "font")).toEqual([]);
    expect(css).not.toMatch(/@font-face|@import/);
  });

  test("usa los tokens del sistema siempre con su valor de respaldo, y el respaldo es el de la dirección", () => {
    for (const uso of usosDeVariables(hoja(pieza))) {
      if (uso.nombre === "--fuente" || uso.nombre === "--fuente-marca") {
        expect(uso.respaldo, `${uso.nombre} no lleva respaldo: sería declarar una familia`).toBeNull();
      } else if (uso.nombre in TOKENS) {
        expect(uso.respaldo?.toLowerCase(), `respaldo de ${uso.nombre}`).toBe(TOKENS[uso.nombre]);
      } else {
        // Una variable propia de las piezas (por ejemplo --globo-fondo): también necesita con qué pintarse si nadie la define.
        expect(uso.respaldo, `${uso.nombre} sin respaldo`).not.toBeNull();
      }
    }
  });

  test("no escribe colores sueltos: todo color sale de un token (con su respaldo)", () => {
    const sinRespaldos = hoja(pieza).replace(/var\(\s*--[a-z0-9-]+\s*,[^;{}]*\)/g, "var()");
    // Lo único que no es un token son las máscaras, que se pintan en negro y transparente.
    const sueltos = declaraciones(sinRespaldos).filter((d) => !d.propiedad.includes("mask") && /#[0-9a-f]{3,8}\b|rgba?\(|hsla?\(/i.test(d.valor));
    expect(sueltos).toEqual([]);
  });

  test("el ámbar va solo como relleno, nunca como texto ni como borde", () => {
    const conAmbar = declaraciones(hoja(pieza)).filter((d) => /--ambar\b|--ambar-suave\b|#f2b134|#fdf0cf/i.test(d.valor));
    for (const d of conAmbar) expect(["background", "background-color"], `${d.propiedad}: ${d.valor}`).toContain(d.propiedad);
  });

  test("no usa degradados de adorno, vidrio esmerilado ni transiciones", () => {
    for (const d of declaraciones(hoja(pieza))) {
      if (!d.propiedad.includes("mask")) expect(d.valor, `${d.propiedad}: ${d.valor}`).not.toMatch(/gradient\(/);
      expect(d.propiedad).not.toMatch(/^(backdrop-filter|filter|transition)$/);
    }
  });

  test("si se mueve, se queda quieta con «reducir movimiento»", () => {
    const css = hoja(pieza);
    const seMueve = declaraciones(css).some((d) => d.propiedad === "animation" && d.valor !== "none");
    expect(seMueve).toBe(pieza === "alta/TarjetaEjemplo" || pieza === "abastin/CargandoAbastin");
    if (seMueve) expect(css).toMatch(/@media \(prefers-reduced-motion: reduce\)\s*\{[^@]*animation:\s*none/);
  });

  test("el componente no usa atributos style ni next/image", () => {
    const fuente = leer(`${pieza}.tsx`);
    expect(fuente).not.toMatch(/\sstyle=/);
    expect(fuente).not.toContain('from "next/image"');
  });
});

test("el semáforo queda reservado al estado del stock: solo lo usa la tarjeta de ejemplo", () => {
  for (const pieza of PIEZAS) {
    const usa = /--semaforo-/.test(hoja(pieza));
    expect(usa, pieza).toBe(pieza === "alta/TarjetaEjemplo");
  }
});

test("el único movimiento orquestado es el de la tarjeta de ejemplo: sus filas llegan una a una", () => {
  const css = hoja("alta/TarjetaEjemplo");
  const retrasos = Array.from(css.matchAll(/\.tarjeta-ejemplo__fila:nth-child\((\d)\)\s*\{\s*animation-delay:\s*([\d.]+)s/g)).map((m) => [Number(m[1]), Number(m[2])]);
  expect(retrasos.map(([fila]) => fila)).toEqual([1, 2, 3]);
  expect(retrasos.map(([, retraso]) => retraso)).toEqual([...retrasos.map(([, retraso]) => retraso)].sort((a, b) => (a ?? 0) - (b ?? 0)));
  expect(new Set(retrasos.map(([, retraso]) => retraso)).size).toBe(3);
  // La carga de Abastín solo enciende sus puntos: no desplaza nada.
  expect(hoja("abastin/CargandoAbastin")).not.toMatch(/transform/);
});

test("el marco del alta mide 1120 px como máximo y en 860 px o menos pasa a una columna con el panel arriba y compacto", () => {
  const css = hoja("alta/MarcoAlta");
  expect(css).toMatch(/\.marco-alta\s*\{[^}]*max-width:\s*1120px/);
  const celular = css.slice(css.indexOf("@media (max-width: 860px)"));
  expect(celular).toMatch(/\.marco-alta\s*\{[^}]*grid-template-columns:\s*minmax\(0, 1fr\);/);
  expect(celular).toMatch(/\.marco-alta__panel\s*\{[^}]*order:\s*-1/);
  // Lo extra se esconde sin quitar su caja: con `display: none` la tarjeta de ejemplo repetiría su movimiento cada vez que la
  // pantalla cruza este ancho, y una captura de página entera lo cruza por un instante (las filas saldrían en blanco).
  const extra = /\.marco-alta__panel \.marco-alta__extra\s*\{([^}]*)\}/.exec(celular)?.[1] ?? "";
  expect(extra).toMatch(/visibility:\s*hidden !important/);
  expect(extra).toMatch(/position:\s*absolute !important/);
  expect(extra).toMatch(/overflow:\s*hidden !important/);
  expect(extra).not.toMatch(/display:\s*none/);
});

test("en la tarjeta de ejemplo el estado del stock va bajo el producto a todo el ancho: no se parte en una columna angosta", () => {
  const css = hoja("alta/TarjetaEjemplo");
  const fila = /\.tarjeta-ejemplo__fila\s*\{([^}]*)\}/.exec(css)?.[1] ?? "";
  expect(fila).toMatch(/grid-template-areas:\s*"luz nombre cantidad"\s*"\. estado estado"/);
  for (const parte of ["luz", "nombre", "estado", "cantidad"]) {
    const regla = new RegExp(`\\.tarjeta-ejemplo__${parte}\\s*\\{([^}]*)\\}`).exec(css)?.[1] ?? "";
    expect(regla, parte).toContain(`grid-area: ${parte};`);
  }
});

test("las cifras no se parten entre dos líneas: ni el total de la tarjeta de ejemplo, ni sus cantidades, ni el avance de la lista", () => {
  // El sistema deja partir palabras largas para que nada desborde (`overflow-wrap: anywhere`); un número partido se lee mal.
  const tarjeta = hoja("alta/TarjetaEjemplo");
  expect(/\.tarjeta-ejemplo__cifra\s*\{([^}]*)\}/.exec(tarjeta)?.[1]).toContain("white-space: nowrap;");
  expect(tarjeta).toMatch(/\.tarjeta-ejemplo__cantidad\s*\{[^}]*white-space:\s*nowrap;/);
  expect(/\.lista-pasos__avance\s*\{([^}]*)\}/.exec(hoja("ListaPasos"))?.[1]).toContain("white-space: nowrap;");
});

test("la lista de pasos y los pasos del alta se acomodan a su propio ancho, no al de la pantalla", () => {
  // Van en media pantalla, en una tarjeta o en un celular: por eso miden su contenedor y no la ventana.
  const lista = hoja("ListaPasos");
  expect(lista).toMatch(/\.lista-pasos__lista\s*\{[^}]*container-type:\s*inline-size/);
  const angosta = lista.slice(lista.indexOf("@container (max-width: 28rem)"));
  expect(angosta).toMatch(/\.lista-pasos__accion\s*\{[^}]*grid-column:\s*2/);
  expect(angosta).toMatch(/\.lista-pasos__paso--siguiente \.lista-pasos__accion\s*\{[^}]*justify-self:\s*stretch/);
  const pasos = hoja("alta/PasosAlta");
  expect(pasos).toMatch(/\.pasos-alta\s*\{[^}]*container-type:\s*inline-size/);
  expect(pasos).toMatch(/@container \(max-width: 21\.5rem\)/);
});

test("el panel del alta es petróleo-noche con texto crema, y adapta a Abastín a esa superficie", () => {
  const panel = /\.marco-alta__panel\s*\{([^}]*)\}/.exec(hoja("alta/MarcoAlta"))?.[1] ?? "";
  expect(panel).toMatch(/background:\s*var\(--petroleo-noche, #073848\)/);
  expect(panel).toMatch(/color:\s*var\(--crema, #f7f3ea\)/);
  expect(panel).toMatch(/--abastin-fondo:\s*var\(--crema, #f7f3ea\)/);
  expect(panel).toMatch(/--globo-texto:\s*var\(--crema, #f7f3ea\)/);
});

test("los pares de color de las piezas cumplen el contraste AA (4,5 a 1)", () => {
  const c = (token: string) => TOKENS[`--${token}`] ?? "";
  const pares: [string, string, string][] = [
    ["texto", "ambar", "etiqueta ámbar"],
    ["blanco", "petroleo", "etiqueta petróleo y marcas de paso"],
    ["texto", "crema-2", "etiqueta neutra"],
    ["texto", "azul-suave", "globo de Abastín"],
    ["crema", "petroleo", "globo sobre el panel"],
    ["crema", "petroleo-noche", "texto del panel"],
    ["texto", "ambar-suave", "paso actual"],
    ["texto-2", "ambar-suave", "detalle del paso que sigue"],
    ["texto-2", "blanco", "detalle y pasos hechos"],
    ["texto-2", "crema", "pasos pendientes sobre el papel"],
    ["petroleo", "azul-suave", "visto de los pasos hechos"],
    ["petroleo", "blanco", "enlaces de la lista de pasos"],
    ["petroleo", "crema", "enlace de ayuda sobre el papel"],
    ["texto", "blanco", "tarjeta de ejemplo"],
    ["blanco", "semaforo-rojo", "trazo del semáforo rojo"],
    ["blanco", "semaforo-verde", "trazo del semáforo verde"],
  ];
  for (const [frente, fondo, donde] of pares) expect(contraste(c(frente), c(fondo)), `${frente} sobre ${fondo} (${donde})`).toBeGreaterThanOrEqual(4.5);
});

test("los respaldos de los tokens que ya existen son los valores de globals.css", () => {
  const globales = readFileSync(resolve(__dirname, "../app/globals.css"), "utf-8");
  for (const [token, valor] of Object.entries(TOKENS)) {
    const definido = new RegExp(`${token}:\\s*([^;]+);`).exec(globales)?.[1]?.trim().toLowerCase();
    // Los tokens nuevos del rediseño todavía no están en esta rama: los define el paquete «Sistema».
    if (definido !== undefined) expect(definido, token).toBe(valor);
  }
});
