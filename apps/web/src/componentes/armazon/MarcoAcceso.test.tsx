// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";

import { MarcoAcceso } from "./MarcoAcceso";

const html = renderToStaticMarkup(
  <MarcoAcceso>
    <h1>Entrar a Abasto</h1>
  </MarcoAcceso>,
);
const d = new DOMParser().parseFromString(html, "text/html");

test("el marco de acceso es fondo, logo y pie legal alrededor de un único <main> con la página dentro", () => {
  const marco = d.querySelector(".acceso");
  expect(Array.from(marco?.children ?? []).map((e) => `${e.tagName.toLowerCase()}.${e.className.split(" ").at(-1)}`)).toEqual(["header.acceso-cabeza", "main.acceso-hoja", "nav.acceso-pie"]);
  const hoja = d.querySelectorAll("main");
  expect(hoja).toHaveLength(1);
  expect(hoja[0]?.id).toBe("contenido");
  expect(hoja[0]?.getAttribute("tabindex")).toBe("-1");
  expect(hoja[0]?.innerHTML).toBe("<h1>Entrar a Abasto</h1>");
  // La hoja angosta o el ancho del alta lo decide la hoja de estilos con `:has(.marco-alta)`: la página no cambia nada.
  expect(html).not.toContain("marco-alta");
  expect(html).not.toMatch(/\sstyle="/);
});

test("lleva las dos versiones del logo con su nombre (la hoja de estilos muestra una) y los dos documentos legales", () => {
  const logos = Array.from(d.querySelectorAll(".acceso-cabeza img"));
  expect(logos.map((l) => [l.className, l.getAttribute("src"), l.getAttribute("alt")])).toEqual([
    ["acceso-logo acceso-logo--claro", "/marca/abasto-logo-horizontal-crema.png", "abasto"],
    ["acceso-logo acceso-logo--oscuro", "/marca/abasto-logo-horizontal-petroleo.png", "abasto"],
  ]);
  // Con ancho y alto declarados el logo no mueve la página al cargar.
  for (const l of logos) expect([l.getAttribute("width"), l.getAttribute("height")]).toEqual(["720", "152"]);
  const pie = d.querySelector("nav.acceso-pie");
  expect(pie?.getAttribute("aria-label")).toBe("Documentos legales");
  expect(Array.from(pie?.querySelectorAll("a") ?? []).map((a) => [a.textContent, a.getAttribute("href")])).toEqual([
    ["Términos de servicio", "/terminos"],
    ["Política de privacidad", "/privacidad"],
  ]);
  expect(pie?.textContent).not.toContain("·");
});
