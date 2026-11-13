import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";

import { planElegido, PLANES } from "../../lib/planes";
import { Portada } from "./Portada";

const html = renderToStaticMarkup(<Portada />);

test("la portada lleva a entrar y a crear cuenta desde la cabecera", () => {
  expect(html).toContain('href="/entrar"');
  expect(html).toContain('href="/registro"');
  expect(html).toContain("Crear cuenta");
});

test("los planes son los de 00 §7.2 y cada uno lleva a su registro", () => {
  const gratis = PLANES.find((p) => p.codigo === "gratis");
  const pago = PLANES.find((p) => p.codigo === "pago");
  expect(gratis?.incluye).toEqual(["1 sucursal", "2 usuarios", "Hasta 5.000 productos", "Abastin con uso acotado al mes"]);
  expect(pago?.incluye.join(" ")).toMatch(/16 sucursales.*bodega central.*30 usuarios.*50\.000 productos/);
  expect(html).toContain('href="/registro?plan=pago"');
  expect(html).toContain("Empieza gratis");
  expect(html).toContain("Hablemos");
});

test("el pie enlaza los términos y la privacidad, y las imágenes tienen texto alternativo", () => {
  expect(html).toContain('href="/terminos"');
  expect(html).toContain('href="/privacidad"');
  for (const img of html.match(/<img [^>]*>/g) ?? []) expect(img).toMatch(/alt="/);
});

test("solo se aceptan planes conocidos desde la dirección", () => {
  expect(planElegido("pago")).toBe("pago");
  expect(planElegido("gratis")).toBe("gratis");
  expect(planElegido("premium")).toBeNull();
  expect(planElegido(undefined)).toBeNull();
});
