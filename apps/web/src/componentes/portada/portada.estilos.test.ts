import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { expect, test } from "vitest";

// Lo que la hoja de la portada tiene que seguir cumpliendo aunque cambie su diseño. `app/estilos.test.ts` cuida `globals.css`.
const CSS = readFileSync(resolve(__dirname, "../../app/portada.css"), "utf-8").replace(/\/\*[\s\S]*?\*\//g, "");

/** Los selectores de cada regla, sin los cuadros de las animaciones. */
const selectores = [...CSS.replace(/@keyframes [a-z-]+\s*\{(?:[^{}]*\{[^{}]*\})*\s*\}/g, "").matchAll(/([^{}]+)\{/g)]
  .map((m) => (m[1] ?? "").trim())
  .filter((s) => !s.startsWith("@"))
  .flatMap((s) => s.split(/,\s*\n/).map((x) => x.trim()));

test("todo va dentro de la portada: la hoja queda cargada al pasar a /registro y no puede tocar esa pantalla", () => {
  expect(selectores.length).toBeGreaterThan(150);
  for (const s of selectores) expect(s).toMatch(/^(\.pt(?![a-z-])|(html|body):has\(\.pt\)|html\.pt-viendo$)/);
});

test("no declara familias tipográficas propias: la de títulos llega de page.tsx y la de texto es la del sitio", () => {
  const familias = [...CSS.matchAll(/(?:^|[\s;{])font-family:\s*([^;]+);/g)].map((m) => m[1]);
  expect(familias.length).toBeGreaterThan(2);
  for (const valor of familias) expect(["var(--fuente)", "var(--fuente-portada)"]).toContain(valor);
  expect(CSS).not.toMatch(/@font-face|@import/);
});

test("el movimiento se apaga con «reducir movimiento»", () => {
  const permitido = CSS.match(/@media \(prefers-reduced-motion: no-preference\) \{[\s\S]*?\n\}\n/)?.[0] ?? "";
  expect(permitido).toContain("animation: pt-entrar");
  expect(CSS.replace(permitido, "")).not.toMatch(/animation: (?!none)|scroll-behavior/);
  expect(CSS).toMatch(/@media \(prefers-reduced-motion: reduce\) \{\s*\.pt \*[^{]*\{\s*transition: none !important;/);
});

test("lo que se aprieta con el dedo llega a 44 px", () => {
  expect(CSS).toMatch(/\.pt \.pt-menu \{[^}]*height: 2\.75rem;\s*width: 2\.75rem;/);
  expect(CSS).toMatch(/\.pt \.pt-charla__preguntas button \{[^}]*min-height: 2\.75rem/);
  expect(CSS).toMatch(/\.pt \.pt-plan__boton \{[^}]*min-height: 3rem/);
  expect(CSS).toMatch(/\.pt \.pt-pie nav a \{[^}]*min-height: 2\.75rem/);
});

test("sin JavaScript los planes se leen completos", () => {
  expect(CSS.slice(CSS.indexOf("@media (scripting: none)"))).toMatch(/\.pt \.pt-plan__cuerpo \{\s*display: block;/);
});
