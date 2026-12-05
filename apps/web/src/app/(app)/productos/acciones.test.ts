import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
const redirect = vi.fn((destino: string) => {
  throw new Error(`redirect:${destino}`);
});
vi.mock("../../../lib/api", () => ({ llamarApi: (...args: unknown[]) => llamarApi(...args) }));
vi.mock("next/navigation", () => ({ redirect: (destino: string) => redirect(destino) }));
const dejarAviso = vi.fn();
vi.mock("../../../lib/aviso_pagina", () => ({ dejarAviso: (...args: unknown[]) => dejarAviso(...args) }));

import { crearProducto, guardarProducto } from "./acciones";

const formulario = (campos: [string, string][]) => {
  const datos = new FormData();
  for (const [k, v] of campos) datos.append(k, v);
  return datos;
};
const INICIAL = { error: null, valores: null, clave: "k0" };
const CAMPOS: [string, string][] = [
  ["clave", "11111111-1111-4111-8111-111111111111"],
  ["codigo", "A1"],
  ["descripcion", "Producto A"],
  ["costo_unitario_clp", "100"],
];

describe("crearProducto", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    redirect.mockClear();
    dejarAviso.mockClear();
  });

  it("crea con la clave del formulario y avisa el límite del plan", async () => {
    llamarApi.mockResolvedValue({ ok: true, datos: { id: "p9", codigo: "A1", aviso_plan: "Tu plan gratis calcula 5.000 productos." } });
    await expect(crearProducto(INICIAL, formulario(CAMPOS))).rejects.toThrow("redirect:/productos/p9");
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/productos", {
      metodo: "POST",
      cuerpo: expect.objectContaining({ codigo: "A1", descripcion: "Producto A", costo_unitario_clp: 100 }),
      idempotencia: "11111111-1111-4111-8111-111111111111",
    });
    // El aviso va en la cookie de la persona, no en la dirección.
    expect(redirect.mock.calls[0]?.[0]).toBe("/productos/p9");
    expect(dejarAviso).toHaveBeenCalledWith("/productos/p9", {
      ok: expect.stringContaining("Creé el producto A1"),
      plan: "Tu plan gratis calcula 5.000 productos.",
    });
  });

  it("si la API dice que algo está mal, vuelve con lo escrito y una clave nueva", async () => {
    llamarApi.mockResolvedValue({ ok: false, error: { mensaje: "Ya tienes un producto con el código A1.", campos: [] } });
    const estado = await crearProducto(INICIAL, formulario(CAMPOS));
    expect(estado.error).toBe("Ya tienes un producto con el código A1.");
    expect(estado.valores?.descripcion).toEqual(["Producto A"]);
    expect(estado.clave).not.toBe(CAMPOS[0]?.[1]);
    expect(redirect).not.toHaveBeenCalled();
  });
});

describe("guardarProducto", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    redirect.mockClear();
  });

  it("manda la revisión que vio la persona y muestra el aviso de cambio ajeno", async () => {
    llamarApi.mockResolvedValue({ ok: false, error: { mensaje: "Alguien cambió este producto mientras tanto. Revisa los datos nuevos." } });
    const estado = await guardarProducto("p1", 4, INICIAL, formulario([["descripcion", "Otra"]]));
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/productos/p1", { metodo: "PATCH", cuerpo: expect.objectContaining({ descripcion: "Otra" }), revision: 4 });
    expect(estado.error).toMatch(/^Alguien cambió este producto/);
  });
});
