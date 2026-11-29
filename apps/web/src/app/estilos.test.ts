import { readdirSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { describe, expect, test } from "vitest";

// El sistema visual (docs/diseno/sistema-visual.md) vive en tres hojas: `globals.css` (tokens, tipografía y componentes base),
// `maqueta.css` (el armazón de la app, el marco de acceso, las vistas y Abastín) y `plataforma.css` (panel y plan).
const leer = (archivo: string) => readFileSync(resolve(__dirname, archivo), "utf-8");
const GLOBALES = leer("globals.css");
const MAQUETA = leer("maqueta.css");
const PLATAFORMA = leer("plataforma.css");
const HOJAS: [string, string][] = [
  ["globals.css", GLOBALES],
  ["maqueta.css", MAQUETA],
  ["plataforma.css", PLATAFORMA],
];

const sinComentarios = (css: string) => css.replace(/\/\*[\s\S]*?\*\//g, "");

/**
 * La hoja sin comentarios y sin espacios de formato: `.a > .b { c: d }` queda `.a>.b{c:d}`, para que una prueba no dependa del
 * sangrado. El espacio de un selector descendiente (`.a :is(.b)`) se conserva.
 */
function compacta(css: string): string {
  return sinComentarios(css)
    .replace(/\s+/g, " ")
    .replace(/\s*([{};,>])\s*/g, "$1")
    .replace(/:\s+/g, ":")
    .replace(/;}/g, "}")
    .trim();
}

/** Dónde termina el bloque que abre la primera llave a partir de `desde`. */
function cierre(texto: string, desde: number): number {
  let hondo = 0;
  for (let i = desde; i < texto.length; i++) {
    if (texto[i] === "{") hondo++;
    if (texto[i] === "}" && --hondo === 0) return i;
  }
  throw new Error("Bloque sin cerrar");
}

/** Lo que una hoja dice dentro de sus `@media (max-width: N px)`, ya compactado. */
function bloque(css: string, ancho: number): string {
  const texto = compacta(css);
  const cabeza = `@media (max-width:${ancho}px){`;
  const partes: string[] = [];
  for (let i = texto.indexOf(cabeza); i !== -1; i = texto.indexOf(cabeza, i + 1)) partes.push(texto.slice(i + cabeza.length, cierre(texto, i)));
  if (partes.length === 0) throw new Error(`Falta @media (max-width: ${ancho}px)`);
  return partes.join("");
}

/** Lo que una hoja dice fuera de todo `@media`: lo que rige en cualquier ancho. */
function fueraDeMedia(css: string): string {
  let texto = compacta(css);
  for (let i = texto.indexOf("@media"); i !== -1; i = texto.indexOf("@media")) texto = texto.slice(0, i) + texto.slice(cierre(texto, i) + 1);
  return texto;
}

type Regla = { selector: string; cuerpo: string };

/** Las reglas de una hoja (también las de dentro de un `@media`), con su selector y sus declaraciones. */
function reglas(css: string): Regla[] {
  return [...compacta(css).matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((m) => ({ selector: (m[1] ?? "").trim(), cuerpo: m[2] ?? "" }));
}

const regla = (css: string, selector: string) => reglas(css).find((r) => r.selector === selector)?.cuerpo ?? "";

/** Cada declaración `propiedad: valor` de una hoja, sin las que definen variables (`--x`). */
function declaraciones(css: string): { selector: string; propiedad: string; valor: string }[] {
  return reglas(css).flatMap((r) =>
    r.cuerpo
      .split(";")
      .map((d) => /^([a-z-]+):([^]+)$/.exec(d.trim()))
      .filter((m): m is RegExpExecArray => m !== null)
      .map((m) => ({ selector: r.selector, propiedad: m[1] ?? "", valor: (m[2] ?? "").trim() })),
  );
}

function variable(nombre: string): string {
  const m = new RegExp(`${nombre}:\\s*(#[0-9a-f]{6})\\s*;`, "i").exec(GLOBALES);
  if (!m) throw new Error(`Falta la variable ${nombre}`);
  return (m[1] ?? "").toLowerCase();
}

function luminancia(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const canal = parseInt(hex.slice(i, i + 2), 16) / 255;
    return canal <= 0.03928 ? canal / 12.92 : ((canal + 0.055) / 1.055) ** 2.4;
  }) as [number, number, number];
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contraste(a: string, b: string): number {
  const [claro, oscuro] = [luminancia(a), luminancia(b)].sort((x, y) => y - x) as [number, number];
  return (claro + 0.05) / (oscuro + 0.05);
}

const c = (nombre: string) => variable(`--${nombre}`);

describe("tokens", () => {
  test("D36 · la paleta es la de la maqueta, con los tokens nuevos de la dirección visual", () => {
    expect(c("petroleo")).toBe("#0e5a74");
    expect(c("petroleo-oscuro")).toBe("#0a465c");
    expect(c("crema")).toBe("#f7f3ea");
    expect(c("azul-suave")).toBe("#e3f0f4");
    expect(c("ambar")).toBe("#f2b134");
    expect(c("texto")).toBe("#12262e");
    expect(c("texto-2")).toBe("#5b6b73");
    expect(c("borde")).toBe("#d5dee2");
    // Nuevos.
    expect(c("petroleo-noche")).toBe("#073848");
    expect(c("ambar-suave")).toBe("#fdf0cf");
    expect(c("crema-2")).toBe("#efe8d8");
    expect(compacta(GLOBALES)).toContain("--radio:12px;--radio-s:8px;");
    expect(compacta(GLOBALES)).toContain("--radio-l:20px;");
    expect(compacta(GLOBALES)).toContain("--sombra-alta:0 8px 28px rgba(7,56,72,0.16);");
  });

  test("los tokens se definen una sola vez: las hojas de la app no declaran `:root` ni vuelven a definir un componente base", () => {
    const base = [".btn", ".tarjeta", ".campo", ".aviso", ".chip", ".contador", ".tabla-cont", ".check", ".form-col", "table", "th,td", "thead th", "body", "h1", "h1,h2,h3", "a", ":focus-visible", "dialog"];
    for (const [nombre, hoja] of HOJAS.slice(1)) {
      const selectores = reglas(hoja).map((r) => r.selector);
      expect(selectores, nombre).not.toContain(":root");
      for (const s of base) expect(selectores, `${nombre} redefine ${s}`).not.toContain(s);
    }
  });

  test("D36 · el ámbar solo se usa como relleno, nunca como texto ni como borde", () => {
    const usa = (css: string, patron: RegExp) => declaraciones(css).filter((d) => !d.propiedad.startsWith("--") && patron.test(d.valor));
    for (const [nombre, hoja] of HOJAS) {
      for (const d of usa(hoja, /var\(--ambar\)|var\(--ambar-suave\)|#f2b134|#fdf0cf/i))
        expect(["background", "background-color"], `${nombre} · ${d.selector} { ${d.propiedad} }`).toContain(d.propiedad);
      // El tono oscuro es el canto y el hover del botón ámbar: relleno o sombra, nunca texto ni borde.
      for (const d of usa(hoja, /var\(--ambar-oscuro\)/))
        expect(["background", "background-color", "box-shadow"], `${nombre} · ${d.selector} { ${d.propiedad} }`).toContain(d.propiedad);
    }
    expect(usa(GLOBALES, /var\(--ambar\)/).length).toBeGreaterThanOrEqual(3);
    // Sobre el ámbar el texto es el oscuro de siempre.
    const destacado = regla(GLOBALES, ".btn.destacado,.boton--destacado");
    expect(destacado).toContain("background:var(--ambar)");
    expect(destacado).toContain("color:var(--texto)");
  });

  test("D36 · el semáforo verde, ámbar y rojo está reservado al stock: solo lo usan las luces del semáforo", () => {
    expect(c("semaforo-verde")).toBe("#1f7a4d");
    expect(c("semaforo-ambar")).toBe("#f2b134");
    expect(c("semaforo-rojo")).toBe("#b3261e");
    expect(sinComentarios(GLOBALES)).not.toMatch(/var\(--semaforo-/);
    expect(sinComentarios(PLATAFORMA)).not.toMatch(/var\(--semaforo-/);
    const conSemaforo = declaraciones(MAQUETA).filter((d) => d.valor.includes("var(--semaforo-"));
    expect(conSemaforo.map((d) => d.selector).sort()).toEqual([".luz.ambar", ".luz.rojo", ".luz.verde"]);
  });

  test("D36 · los pares de colores del texto cumplen el contraste AA (4,5 a 1)", () => {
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
      // Pares del sistema visual: el menú petróleo-noche, el ámbar y su lavado, el papel más oscuro y los estados.
      ["crema", "petroleo-noche"],
      ["blanco", "petroleo-noche"],
      ["texto-2-noche", "petroleo-noche"],
      ["crema", "petroleo-oscuro"],
      ["texto", "ambar-oscuro"],
      ["texto", "ambar-suave"],
      ["texto-2", "ambar-suave"],
      ["petroleo", "ambar-suave"],
      ["texto", "crema-2"],
      ["texto-2", "crema-2"],
      ["petroleo", "crema-2"],
      ["texto-2", "azul-suave"],
      ["texto-2", "inactivo"],
      ["exito", "exito-fondo"],
      ["exito", "blanco"],
      ["advertencia", "advertencia-fondo"],
      ["advertencia", "blanco"],
      ["blanco", "error"],
      ["blanco", "error-oscuro"],
    ];
    for (const [texto, fondo] of pares) expect(contraste(c(texto), c(fondo)), `${texto} sobre ${fondo}`).toBeGreaterThanOrEqual(4.5);
    // El borde de un campo se distingue del papel (3 a 1), sobre blanco y sobre crema.
    for (const fondo of ["blanco", "crema"]) expect(contraste(c("borde-campo"), c(fondo)), `borde de campo sobre ${fondo}`).toBeGreaterThanOrEqual(3);
  });
});

describe("tipografía", () => {
  test("las dos familias llegan por las variables de next/font y nadie más declara familias", () => {
    const g = compacta(GLOBALES);
    expect(g).toMatch(/--fuente:var\(--tipo-texto,"IBM Plex Sans"\),system-ui,/);
    expect(g).toMatch(/--fuente-marca:var\(--tipo-marca,"Bricolage Grotesque"\),ui-rounded,/);
    expect(g).toMatch(/body\{[^}]*font-family:var\(--fuente\)/);
    expect(g).toMatch(/h1,h2,h3\{[^}]*font-family:var\(--fuente-marca\)/);
    for (const [nombre, hoja] of HOJAS)
      for (const d of declaraciones(hoja).filter((x) => x.propiedad === "font-family"))
        expect(["var(--fuente)", "var(--fuente-marca)", "inherit"], `${nombre} · ${d.selector}`).toContain(d.valor);
  });

  test("la escala es 14 / 16 / 18 / 22 / 28 / 36 / 48 (y 64): todo tamaño de letra sale de ella", () => {
    const g = compacta(GLOBALES);
    expect(g).toContain("--tam-14:0.875rem;--tam-16:1rem;--tam-18:1.125rem;--tam-22:1.375rem;--tam-28:1.75rem;--tam-36:2.25rem;--tam-48:3rem;--tam-64:4rem;");
    for (const [nombre, hoja] of HOJAS)
      for (const d of declaraciones(hoja).filter((x) => x.propiedad === "font-size"))
        expect(d.valor, `${nombre} · ${d.selector}`).toMatch(/^(var\(--tam-(14|16|18|22|28|36|48|64)\)|inherit)$/);
  });

  test("el texto corrido no pasa de unas 70 letras por línea: la bajada del título, el texto suelto de la pantalla y el de una tarjeta", () => {
    const g = compacta(GLOBALES);
    // Sin peso (`:where`), y solo para el párrafo sin clase o `.sec`: una fila de acciones o un aviso deciden su ancho.
    expect(g).toContain(":where(.encabezado>:first-child,.tarjeta,.app>.principal>main)>:where(p:not([class]),p.sec){max-width:33em}");
    expect(g).toContain(".legal{max-width:38rem}");
  });

  test("los títulos van apretados y con peso 700 a 800, y los números de las tablas son tabulares", () => {
    const g = compacta(GLOBALES);
    expect(g).toMatch(/h1,h2,h3\{[^}]*font-weight:700[^}]*letter-spacing:-0\.01em/);
    expect(g).toMatch(/h1\{[^}]*font-weight:800[^}]*letter-spacing:-0\.015em/);
    expect(g).toMatch(/table\{[^}]*font-variant-numeric:tabular-nums/);
    // Las cifras grandes de las vistas hablan con la voz de la marca.
    for (const selector of [".cifra", ".luz .n", ".conteos dd"]) {
      expect(regla(MAQUETA, selector), selector).toContain("font-family:var(--fuente-marca)");
      expect(regla(MAQUETA, selector), selector).toContain("font-variant-numeric:tabular-nums");
    }
  });
});

describe("componentes base", () => {
  test("D36 · el foco se ve con un contorno de 3 px y la web es solo clara", () => {
    const g = compacta(GLOBALES);
    expect(g).toMatch(/:focus-visible\{outline:3px solid var\(--petroleo\);outline-offset:2px\}/);
    // Sobre petróleo-noche el contorno petróleo no se vería: ahí es crema.
    expect(g).toMatch(/\.lateral :focus-visible,[^{]*\{outline-color:var\(--crema\)\}/);
    // Los campos conservan los 3 px.
    expect(g).toMatch(/:where\(input,select,textarea\):focus-visible\{[^}]*outline:3px solid var\(--petroleo\)/);
    for (const [nombre, hoja] of HOJAS) {
      expect(hoja, nombre).not.toMatch(/prefers-color-scheme/);
      // Nada quita el contorno del foco con teclado.
      for (const r of reglas(hoja).filter((x) => x.selector.includes(":focus-visible"))) expect(r.cuerpo, `${nombre} · ${r.selector}`).not.toMatch(/outline:(none|0)/);
    }
  });

  test("botones y campos miden 44 px, y un botón compacto también cuando se toca con el dedo", () => {
    const g = compacta(GLOBALES);
    expect(g).toMatch(/\.btn,\.boton,\.raiz>button\{[^}]*min-height:44px/);
    expect(g).toMatch(/select,textarea\{min-height:44px/);
    expect(g).toMatch(/\.check,\.opcion\{[^}]*min-height:44px/);
    expect(g).toMatch(/@media \(pointer:coarse\)\{\.btn\.peq,\.boton--pequeno\{min-height:44px\}\}/);
    // Las clases de siempre siguen ahí, con el modificador nuevo para fondos petróleo.
    const selectores = reglas(GLOBALES).map((r) => r.selector);
    for (const s of [".btn.sec2,.btn.sec,.boton--secundario", ".btn.fantasma,.boton--fantasma", ".btn.destacado,.boton--destacado", ".btn.peligro,.boton--peligro", ".btn.peq,.boton--pequeno"])
      expect(selectores).toContain(s);
  });

  test("los campos apilados en una tarjeta se separan solos, también de un grupo de campos, y no van de lado a lado", () => {
    const g = compacta(GLOBALES);
    const margenGrupo = g.indexOf(":where(fieldset){margin:0 0 1rem}");
    const apilados = g.indexOf(">:where(.campo,fieldset) + :where(.campo,.btn,.acciones-fila){margin-top:1rem}");
    expect(margenGrupo).toBeGreaterThan(-1);
    // Las dos reglas van sin peso y gana la última: la separación tiene que ir después del margen del grupo.
    expect(apilados).toBeGreaterThan(margenGrupo);
    expect(g).toContain(">:where(div.campo){max-width:30rem}");
    expect(g).toContain(":where(.tarjeta.form-col,.tarjeta .form-col)>:where(.campo,.btn){max-width:30rem}");
  });

  test("las tarjetas marcan jerarquía sin sombra: normal, principal con franja petróleo y suave sobre el papel más oscuro", () => {
    expect(regla(GLOBALES, ".tarjeta")).toContain("background:var(--blanco)");
    expect(regla(GLOBALES, ".tarjeta")).not.toContain("box-shadow");
    expect(regla(GLOBALES, ".tarjeta.principal")).toContain("box-shadow:inset 0 5px 0 var(--petroleo)");
    expect(regla(GLOBALES, ".tarjeta.suave")).toContain("background:var(--crema-2)");
    expect(regla(GLOBALES, ".destacada")).toContain("background:var(--azul-suave)");
    // La sombra alta es de UNA pieza elevada: el diálogo, el panel de Abastín, la hoja de acceso y los avisos flotantes.
    const conSombraAlta = HOJAS.flatMap(([, hoja]) => declaraciones(hoja)).filter((d) => !d.propiedad.startsWith("--") && d.valor.includes("var(--sombra-alta)"));
    expect(conSombraAlta.map((d) => d.selector).sort()).toEqual([".acceso-hoja", ".invitacion-instalar", ".panel-aba", ".toast", "dialog"]);
  });

  test("los avisos informativos llevan el borde #c5dde5 también dentro de la app, y cada estado su ícono", () => {
    expect(c("azul-borde")).toBe("#c5dde5");
    const g = compacta(GLOBALES);
    expect(g).toMatch(/\.aviso\{[^}]*border:1px solid var\(--azul-borde\)/);
    for (const [variante, icono] of [
      ["alerta", "atencion"],
      ["exito", "exito"],
      ["error", "error"],
    ])
      expect(g, variante).toMatch(new RegExp(`\\.aviso\\.${variante},\\.aviso--[a-z]+\\{--aviso-icono:var\\(--icono-${icono}\\)`));
    // Ninguna hoja de la app vuelve a pintar el borde de un aviso.
    for (const hoja of [MAQUETA, PLATAFORMA]) for (const r of reglas(hoja).filter((x) => /\.aviso([.,: >-]|$)/.test(x.selector))) expect(r.cuerpo, r.selector).not.toMatch(/border/);
  });

  test("las tablas tienen cabecera clara con regla petróleo, y lo oculto para lectores de pantalla no ensancha la página", () => {
    const g = compacta(GLOBALES);
    expect(g).toMatch(/thead th\{border-bottom:2px solid var\(--petroleo\);background:var\(--crema\)/);
    expect(g).toMatch(/\.tabla-cont\{position:relative;overflow-x:auto/);
  });
});

describe("armazón de la app", () => {
  test("el menú lateral es petróleo-noche y la entrada activa lleva el marcador ámbar", () => {
    const m = compacta(MAQUETA);
    expect(m).toMatch(/\.lateral\{[^}]*background:var\(--petroleo-noche\);color:var\(--crema\)/);
    expect(m).toMatch(/\.menu a\[aria-current="page"\]\{background:var\(--petroleo\);color:var\(--blanco\)/);
    expect(m).toMatch(/\.menu a\[aria-current="page"\]::before\{[^}]*background:var\(--ambar\)/);
    expect(m).toMatch(/\.menu a,\.menu button\{[^}]*min-height:44px/);
  });

  test("D36 · en pantallas de 860 px o menos el menú pasa a un panel que se abre con el botón", () => {
    const movil = bloque(MAQUETA, 860);
    expect(movil).toMatch(/\.lateral\{position:fixed;[^}]*transform:translateX\(-100%\);visibility:hidden/);
    expect(movil).toMatch(/\.btn-menu\{display:inline-flex\}/);
    // Fuera del celular el botón del menú no existe.
    expect(fueraDeMedia(MAQUETA)).toMatch(/\.btn-menu\{display:none\}/);
  });

  test("en el celular el menú abierto se ve: la clase `abierta` deshace el visibility hidden", () => {
    expect(bloque(MAQUETA, 860)).toMatch(/\.lateral\.abierta\{transform:none;visibility:visible\}/);
  });

  test("la columna del contenido se nombra con el armazón delante, para no chocar con `.tarjeta.principal`", () => {
    const selectores = reglas(MAQUETA).map((r) => r.selector);
    expect(selectores).toContain(".app>.principal");
    expect(selectores.filter((s) => /(^|,)\.principal($|[ >,])/.test(s))).toEqual([]);
  });

  test("con bajada, el título de la pantalla deja sus acciones a la derecha; en el celular bajan y parten desde la izquierda", () => {
    expect(fueraDeMedia(MAQUETA)).toContain(".encabezado>:first-child:has(>p){flex:1 1 20rem;min-width:0}");
    expect(fueraDeMedia(MAQUETA)).toMatch(/\.encabezado \.der\{[^}]*margin-left:auto/);
    expect(bloque(MAQUETA, 600)).toContain(".encabezado>:first-child:has(>p) ~ .der{margin-left:0}");
  });

  test("el movimiento es solo CSS y se apaga con «reducir movimiento»", () => {
    expect(compacta(GLOBALES)).toMatch(/@media \(prefers-reduced-motion:reduce\)\{\*\{transition:none !important;animation:none !important\}/);
  });

  test("nada de lo que se ve genérico: sin degradados, sin vidrio esmerilado, sin rótulos en mayúsculas, sin flechas de adorno", () => {
    for (const [nombre, hoja] of HOJAS) expect(sinComentarios(hoja), nombre).not.toMatch(/gradient\(|backdrop-filter|text-transform:\s*uppercase|→/);
  });
});

describe("marco de acceso", () => {
  test("por defecto la página va en la hoja angosta; con `MarcoAlta` el marco suelta la hoja y sube a 1120 px", () => {
    const m = compacta(MAQUETA);
    expect(m).toMatch(/\.acceso-cabeza,\.acceso-hoja,\.acceso-pie\{[^}]*max-width:420px/);
    expect(m).toMatch(/\.acceso-hoja\{[^}]*background:var\(--blanco\)/);
    expect(m).toMatch(/\.acceso:has\(\.marco-alta\) :is\(\.acceso-cabeza,\.acceso-hoja,\.acceso-pie\)\{max-width:1120px\}/);
    expect(m).toMatch(/\.acceso:has\(\.marco-alta\) \.acceso-hoja\{padding:0;border-radius:0;background:none;box-shadow:none\}/);
    // Sin la franja petróleo-noche el logo es el de color petróleo.
    expect(m).toMatch(/\.acceso:has\(\.marco-alta\)::before\{display:none\}/);
    expect(m).toMatch(/\.acceso:has\(\.marco-alta\) \.acceso-logo--oscuro\{display:block\}/);
  });
});

describe("vistas en el celular", () => {
  test("las tablas de las vistas pasan a tarjetas: se esconde la tabla y se muestra la lista", () => {
    const movil = bloque(MAQUETA, 860);
    expect(fueraDeMedia(MAQUETA)).toMatch(/\.tarjetas-movil\{display:none\}/);
    expect(movil).toMatch(/\.tabla-sug,\.tabla-ancha\{display:none\}/);
    expect(movil).toMatch(/\.tarjetas-movil\{display:flex/);
  });

  test("la tabla de sugerencias va más apretada que las demás para caber entera desde 1440 px", () => {
    // Trece columnas: con el aire normal (0.7rem) y el producto a 230 px, «Motivo» quedaba cortada en el borde de la caja.
    const m = fueraDeMedia(MAQUETA);
    expect(m).toMatch(/\.tabla-sug :is\(th,td\)\{padding-inline:0\.5rem\}/);
    expect(m).toMatch(/\.tabla-sug :is\(th,td\):first-child\{padding-left:1rem\}/);
    expect(m).toMatch(/\.tabla-sug :is\(th,td\):last-child\{padding-right:1rem\}/);
    expect(m).toMatch(/\.tabla-sug \.prod\{min-width:190px\}/);
    expect(m).toMatch(/\.tabla-sug td\.pol\{min-width:150px\}/);
  });

  test("los rótulos de las tarjetas no se parten y el título de cada grupo se ve", () => {
    const m = fueraDeMedia(MAQUETA);
    expect(m).toMatch(/\.tarjetas-movil dt\{flex:0 1 auto/);
    expect(m).toMatch(/\.tarjetas-movil dd\{min-width:0/);
    expect(m).toMatch(/\.tarjetas-titulo\{display:none[;}]/);
    expect(bloque(MAQUETA, 860)).toMatch(/\.tarjetas-titulo\{display:block\}/);
  });

  test("en un teléfono de 320 px los montos y rótulos no se parten a mitad de palabra: el dato baja a su propia línea", () => {
    const m = compacta(MAQUETA);
    expect(m).not.toMatch(/\.(tarjetas-movil|conteos) d[dt]\{[^}]*overflow-wrap:anywhere/);
    expect(m).toMatch(/\.tarjetas-movil dl>div\{[^}]*flex-wrap:wrap/);
    expect(m).toMatch(/\.tarjetas-movil dd\{[^}]*margin-left:auto[^}]*overflow-wrap:break-word/);
    expect(m).toMatch(/\.conteos dd\{[^}]*white-space:nowrap/);
    // Un botón tampoco parte una palabra por la mitad.
    expect(compacta(GLOBALES)).toMatch(/\.btn,\.boton,\.raiz>button\{[^}]*overflow-wrap:normal/);
  });
});

test("D36 · ningún componente usa atributos style: la política de seguridad solo admite estilos de archivo", () => {
  const raiz = resolve(__dirname, "..");
  const archivos = (readdirSync(raiz, { recursive: true }) as string[]).filter((a) => a.endsWith(".tsx") && !a.includes(".test."));
  expect(archivos.length).toBeGreaterThan(8); // 15a: 10 archivos; la Tarea 15b lo sube a 20 (hay más de 20 con el armazón)
  for (const archivo of archivos) expect(readFileSync(join(raiz, archivo), "utf-8"), archivo).not.toMatch(/\sstyle=\{/);
});
