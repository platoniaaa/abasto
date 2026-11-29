import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const respuestas = vi.hoisted(() => ({ productos: [] as { codigo: string }[], total: 0, enResumen: 0, resumenFalla: false }));

vi.mock("../../lib/api", () => ({
  llamarApi: async (ruta: string) =>
    ruta.startsWith("/api/v1/cargas/resumen")
      ? respuestas.resumenFalla
        ? { ok: false, error: { codigo: "X", mensaje: "No respondió" } }
        : { ok: true, datos: { proveedores: 1, productos: respuestas.enResumen, ventas: 0, stock: 0 } }
      : { ok: true, datos: { datos: respuestas.productos, pagina: { total: respuestas.total } } },
}));
vi.mock("../../lib/rol", () => ({ puedo: async () => true }));
vi.mock("./QuitarEjemplo", () => ({ QuitarEjemplo: () => null }));

import { FranjaEjemplo } from "./FranjaEjemplo";

const dibujar = async () => {
  const nodo = await FranjaEjemplo();
  return nodo ? renderToStaticMarkup(nodo) : "";
};

beforeEach(() => {
  respuestas.productos = [{ codigo: "EJEMPLO-F001" }];
  respuestas.total = 120;
  respuestas.enResumen = 120;
  respuestas.resumenFalla = false;
});

describe("FranjaEjemplo", () => {
  it("con solo el ejemplo dice que nada es del negocio", async () => {
    const html = await dibujar();
    expect(html).toContain("Estás viendo datos de ejemplo");
    expect(html).toContain("Nada de esto es de tu negocio.");
  });

  it("con planillas propias encima avisa que está mezclado, sin decir que nada es suyo", async () => {
    respuestas.enResumen = 150;
    const html = await dibujar();
    expect(html).toContain("Tienes datos de ejemplo mezclados con los tuyos.");
    expect(html).not.toContain("Nada de esto es de tu negocio.");
  });

  it("si el resumen no responde, avisa el ejemplo sin afirmar que nada es del negocio", async () => {
    respuestas.resumenFalla = true;
    const html = await dibujar();
    expect(html).toContain("Estás viendo datos de ejemplo");
    expect(html).not.toContain("Nada de esto es de tu negocio.");
  });

  it("sin ejemplo no pinta nada", async () => {
    respuestas.productos = [{ codigo: "A1" }];
    expect(await dibujar()).toBe("");
  });
});
