import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
const redirect = vi.fn((destino: string) => {
  throw new Error(`redirect:${destino}`);
});
vi.mock("next/headers", () => ({ cookies: vi.fn(), headers: vi.fn() }));
vi.mock("next/navigation", () => ({ redirect: (destino: string) => redirect(destino) }));
vi.mock("../../lib/api", () => ({ llamarApi: (...args: unknown[]) => llamarApi(...args) }));
vi.mock("../../lib/auth/manejador", () => ({ copiarCookies: vi.fn(), llamarAuth: vi.fn() }));

import { guardarMesesFuertes } from "./acciones";

function formulario(campos: [string, string][]): FormData {
  const datos = new FormData();
  for (const [nombre, valor] of campos) datos.append(nombre, valor);
  return datos;
}

describe("guardarMesesFuertes", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    llamarApi.mockResolvedValue({ ok: true, datos: {} });
    redirect.mockClear();
  });

  it("manda los meses, las fechas especiales y cuánto sube", async () => {
    const datos = formulario([["mes", "12"], ["fecha", "Fiestas Patrias"], ["factor", "2,5"]]);
    await expect(guardarMesesFuertes("p1", 4, "/sugerencias/s1", datos)).rejects.toThrow("redirect:/sugerencias/s1?ok=");
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/productos/p1", {
      metodo: "PATCH",
      cuerpo: { meses_alta: [12], fechas_alta: ["Fiestas Patrias"], factor_alta_declarado: "2,5" },
      revision: 4,
    });
  });

  it("sin nada marcado quita todo, también el factor", async () => {
    await expect(guardarMesesFuertes("p1", 4, "/sugerencias/s1", formulario([["factor", "2"]]))).rejects.toThrow("quit");
    expect(llamarApi.mock.calls[0][1].cuerpo).toEqual({ meses_alta: [], fechas_alta: [], factor_alta_declarado: null });
  });
});
