import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
const redirect = vi.fn((destino: string) => {
  throw new Error(`redirect:${destino}`);
});
vi.mock("../../../lib/api", () => ({ llamarApi: (...args: unknown[]) => llamarApi(...args) }));
vi.mock("next/navigation", () => ({ redirect: (destino: string) => redirect(destino) }));

import { cambiarProducto } from "./acciones";

const formulario = (campos: [string, string][]) => {
  const datos = new FormData();
  for (const [k, v] of campos) datos.append(k, v);
  return datos;
};

/** Lo que llega a la API al guardar el mínimo y el múltiplo de un producto en la ficha del proveedor. */
async function cuerpoAlGuardar(moq: string, multiplo = ""): Promise<unknown> {
  await expect(cambiarProducto("pv1", "a1", 2, formulario([["moq", moq], ["multiplo", multiplo]]))).rejects.toThrow("redirect:/proveedores/pv1?ok=");
  expect(llamarApi).toHaveBeenCalledWith("/api/v1/proveedores/pv1/productos/a1", { metodo: "PATCH", cuerpo: expect.anything(), revision: 2 });
  return llamarApi.mock.calls[0]?.[1]?.cuerpo;
}

describe("cambiarProducto", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    llamarApi.mockResolvedValue({ ok: true });
    redirect.mockClear();
  });

  it("lee el mínimo a la chilena, como lo muestra la pantalla: «1.000» es mil", async () => {
    expect(await cuerpoAlGuardar("1.000")).toEqual({ moq: 1000, multiplo: null });
  });

  it("«1.000,5» es mil y medio, y «1260,504» lleva sus 3 decimales", async () => {
    expect(await cuerpoAlGuardar("1.000,5", "1260,504")).toEqual({ moq: 1000.5, multiplo: 1260.504 });
  });

  it("con punto decimal, un mínimo fraccionado de 3 decimales no se multiplica por mil: «0.125» es 0,125", async () => {
    expect(await cuerpoAlGuardar("0.125", "0.500")).toEqual({ moq: 0.125, multiplo: 0.5 });
  });

  it("vacío vuelve al del proveedor", async () => {
    expect(await cuerpoAlGuardar("", "12")).toEqual({ moq: null, multiplo: 12 });
  });

  it("un valor que no es número no se manda como vacío: avisa y no guarda", async () => {
    await expect(cambiarProducto("pv1", "a1", 2, formulario([["moq", "abc"], ["multiplo", "12"]]))).rejects.toThrow("redirect:/proveedores/pv1?error=");
    expect(llamarApi).not.toHaveBeenCalled();
    const destino = redirect.mock.calls[0]?.[0] ?? "";
    const error = new URL(destino, "http://x").searchParams.get("error");
    expect(error).toContain("Mínimo de compra");
    expect(error).toContain("«abc»");
  });
});
