// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { expect, it, vi } from "vitest";

vi.mock("../acciones", () => ({ marcarNoReponer: vi.fn(), volverAReponer: vi.fn() }));

import { NoReponer, textoMarca } from "./NoReponer";

const dibujar = (props: Parameters<typeof NoReponer>[0]) =>
  new DOMParser().parseFromString(renderToStaticMarkup(<NoReponer {...props} />), "text/html");

it("sin marca dice que Abasto lo sigue reponiendo y ofrece marcarlo con dónde, por qué y desde", () => {
  const doc = dibujar({ producto: "p1", marcas: [], sucursales: [{ id: "s1", nombre: "Centro" }], editar: true });
  expect(doc.querySelector("h2")?.textContent).toBe("No reponer");
  expect(doc.body.textContent).toContain("Abasto lo sigue reponiendo.");
  expect(doc.querySelector("summary")?.textContent).toBe("Marcar como No reponer");
  expect([...doc.querySelectorAll("#nr-donde option")].map((o) => o.textContent)).toEqual(["Toda la empresa", "Centro"]);
  expect([...doc.querySelectorAll("#nr-porque option")].map((o) => o.textContent)).toEqual([
    "Descontinuado por el proveedor",
    "Sale de la línea",
    "Otro",
  ]);
  expect(doc.body.textContent).toContain("Dejo de sugerirlo desde esa fecha. No borro su historia y puedes deshacerlo cuando quieras.");
});

it("con marca muestra desde cuándo, dónde y por qué, y «Volver a reponer»; sin permiso no hay botones", () => {
  const marca = { politica_id: "x1", motivo: "Sale de la línea", desde: "2026-12-01", sucursal_id: null, sucursal: null };
  expect(textoMarca(marca)).toBe("No reponer desde el 01-12-2026 en Toda la empresa: Sale de la línea.");
  const doc = dibujar({ producto: "p1", marcas: [marca], sucursales: [], editar: true });
  expect(doc.querySelector("button")?.textContent).toBe("Volver a reponer");
  const lectura = dibujar({ producto: "p1", marcas: [marca], sucursales: [], editar: false });
  expect(lectura.querySelector("button")).toBeNull();
  expect(lectura.querySelector("summary")).toBeNull();
});
