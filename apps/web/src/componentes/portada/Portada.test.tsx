import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";

import { diasRestantes, planElegido, PLANES } from "../../lib/planes";
import { Portada } from "./Portada";

const html = renderToStaticMarkup(<Portada />);

test("la portada lleva a entrar y a crear cuenta desde la cabecera", () => {
  expect(html).toContain('href="/entrar"');
  expect(html).toContain('href="/registro"');
  expect(html).toContain("Crear cuenta");
});

test("la portada ofrece la prueba de 30 días y los dos planes de pago (decisión del fundador, 17-11-2026)", () => {
  const una = PLANES.find((p) => p.codigo === "una_sucursal");
  const multi = PLANES.find((p) => p.codigo === "pago");
  expect(una?.nombre).toBe("1 sucursal");
  expect(multi?.nombre).toBe("Multisucursal");
  expect(multi?.incluye.join(" ")).toMatch(/16 sucursales.*bodega central.*30 usuarios.*50\.000 productos/);
  expect(PLANES.every((p) => p.precio === "A conversar")).toBe(true);
  expect(html).toContain("Prueba 30 días gratis");
  expect(html).toContain('href="/registro?plan=pago"');
  expect(html).toContain('href="/registro?plan=una_sucursal"');
  expect(html).not.toContain("Gratis</h3>");
});

test("el pie enlaza los términos y la privacidad, y las imágenes tienen texto alternativo", () => {
  expect(html).toContain('href="/terminos"');
  expect(html).toContain('href="/privacidad"');
  for (const img of html.match(/<img [^>]*>/g) ?? []) expect(img).toMatch(/alt="/);
});

test("solo se aceptan planes conocidos desde la dirección", () => {
  expect(planElegido("pago")).toBe("pago");
  expect(planElegido("una_sucursal")).toBe("una_sucursal");
  expect(planElegido("gratis")).toBeNull();
  expect(planElegido("premium")).toBeNull();
  expect(planElegido(undefined)).toBeNull();
});

test("los días restantes de la prueba se redondean hacia arriba y no bajan de cero", () => {
  const ahora = new Date("2026-11-17T12:00:00-03:00");
  expect(diasRestantes("2026-11-18T11:00:00-03:00", ahora)).toBe(1);
  expect(diasRestantes("2026-12-17T12:00:00-03:00", ahora)).toBe(30);
  expect(diasRestantes("2026-11-10T12:00:00-03:00", ahora)).toBe(0);
});
