import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { expect, test } from "vitest";

// Las reglas del sistema visual que la portada tiene que seguir cumpliendo aunque cambie su diseño (dirección del
// rediseño, §3 y §4). `app/estilos.test.ts` cuida lo mismo en `globals.css`.
const CSS = readFileSync(resolve(__dirname, "../../app/portada.css"), "utf-8").replace(/\/\*[\s\S]*?\*\//g, "");

/** Cada declaración `propiedad: valor`, también las de variables. */
const declaraciones = [...CSS.matchAll(/([a-z-]+)\s*:\s*([^;{}]+);/g)].map((m) => ({ propiedad: m[1] ?? "", valor: (m[2] ?? "").trim() }));

test("el ámbar va solo como relleno, nunca como texto ni como borde", () => {
  const conAmbar = declaraciones.filter((d) => /var\(--ambar\)|#f2b134/i.test(d.valor));
  // El botón principal sobre petróleo; las etiquetas ámbar las pinta la pieza compartida, que tiene su propia prueba.
  expect(conAmbar.length).toBeGreaterThanOrEqual(1);
  for (const d of conAmbar) expect(["background", "background-color"], `${d.propiedad}: ${d.valor}`).toContain(d.propiedad);
});

test("el verde, ámbar y rojo del semáforo solo pintan el estado del stock dentro de la ventana de ejemplo", () => {
  const reglas = [...CSS.matchAll(/([^{}]+)\{([^{}]*var\(--semaforo-[^{}]*)\}/g)].map((m) => (m[1] ?? "").trim());
  expect(reglas.length).toBe(3);
  for (const selector of reglas) expect(selector).toMatch(/^\.pt-luz__(rojo|ambar|verde)$/);
});

test("los tokens nuevos del rediseño se usan siempre con su valor de respaldo", () => {
  const respaldos: Record<string, string> = {
    "--petroleo-noche": "#073848",
    "--ambar-suave": "#fdf0cf",
    "--crema-2": "#efe8d8",
    "--radio-l": "20px",
    "--sombra-alta": "0 8px 28px rgba(7, 56, 72, 0.16)",
  };
  for (const [token, respaldo] of Object.entries(respaldos)) {
    const usos = CSS.split(`var(${token}`).slice(1);
    expect(usos.length, token).toBeGreaterThanOrEqual(1);
    for (const resto of usos) expect(resto.startsWith(`, ${respaldo})`), `${token}: ${resto.slice(0, 40)}`).toBe(true);
  }
});

test("la etiqueta y el globo de Abasto son las piezas compartidas: la portada no trae copias propias", () => {
  expect(CSS).not.toMatch(/\.pt-etiqueta|\.pt-globo|--pt-agujero/);
  // Tampoco pisa el aspecto de las piezas: solo las ubica con sus propios contenedores.
  expect(CSS).not.toMatch(/\.etiqueta\b|\.globo-abastin|\.abastin\b/);
});

test("no declara familias tipográficas propias: solo las dos variables del sistema", () => {
  const familias = declaraciones.filter((d) => d.propiedad === "font-family" || d.propiedad === "font").map((d) => d.valor);
  expect(familias.length).toBeGreaterThan(5);
  for (const valor of familias) expect(["var(--fuente)", "var(--fuente-marca)"]).toContain(valor);
  expect(CSS).not.toMatch(/@font-face|@import/);
});

test("sin degradados, vidrio esmerilado ni brillos", () => {
  expect(CSS).not.toMatch(/gradient\(|backdrop-filter|text-shadow|filter\s*:/);
});

test("el movimiento es el del héroe y el trazo del diente de sierra, y se apaga con movimiento reducido", () => {
  const animadas = [...CSS.matchAll(/([^{}]+)\{[^{}]*animation:\s*pt-[^{}]*\}/g)].map((m) => (m[1] ?? "").trim());
  expect(animadas).toEqual([".pt-sem__barra", ".pt-pedir__fila", ".pt-heroe__voz", ".pt-sierra__stock"]);
  const reducido = CSS.slice(CSS.indexOf("@media (prefers-reduced-motion: reduce)"));
  expect(reducido).toMatch(/\.pt-sem__barra,\s*\.pt-pedir__fila,\s*\.pt-heroe__voz,\s*\.pt-sierra__stock\s*\{\s*animation:\s*none;/);
  // El trazo solo se anima atado al desplazamiento y sin pedido de movimiento reducido; si no, queda dibujado.
  expect(CSS).toMatch(/@supports \(animation-timeline: view\(\)\) \{\s*@media \(prefers-reduced-motion: no-preference\) \{\s*\.pt-sierra__stock \{/);
  // Los cuadros solo definen el punto de partida: sin animación, todo queda en su estado final y visible.
  for (const cuadros of CSS.matchAll(/@keyframes [a-z-]+\s*\{([\s\S]*?\})\s*\}/g)) expect(cuadros[1]).not.toMatch(/\bto\b|100%/);
});

test("el titular del héroe es compacto a todo ancho: sigue el ancho de su columna, con piso de 24 px para 320 px", () => {
  // El titular es largo: a 6,6 cqi queda en dos o tres líneas. Con un piso de 28 px, a 320 px se iba a tres líneas.
  expect(CSS).toMatch(/\.pt-heroe__texto\s*\{[^}]*container-type:\s*inline-size/);
  const tamanos = [...(CSS.match(/\.pt-heroe h1\s*\{[^}]*\}/)?.[0] ?? "").matchAll(/font-size:\s*([^;]+);/g)].map((m) => m[1]);
  expect(tamanos).toEqual(["clamp(1.5rem, 0.85rem + 2.2vw, 2.5rem)", "clamp(1.5rem, 6.6cqi, 2.85rem)"]);
});

test("el foco se ve sobre los fondos petróleo y las zonas de toque llegan a 44 px", () => {
  expect(CSS).toMatch(/\.pt-cabecera :focus-visible,\s*\.pt-heroe :focus-visible,\s*\.pt-resuelve :focus-visible,\s*\.pt-cierre :focus-visible\s*\{\s*outline-color:\s*var\(--crema\)/);
  expect(CSS).toMatch(/\.pt-btn\s*\{[^}]*min-height:\s*44px/);
  expect(CSS).toMatch(/\.pt-nav a\s*\{[^}]*min-height:\s*44px/);
  expect(CSS).toMatch(/\.pt-pie a\s*\{[^}]*min-height:\s*44px/);
  expect(CSS).toMatch(/\.pt-faq summary\s*\{[^}]*min-height:\s*56px/);
});
