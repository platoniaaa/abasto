import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
const redirect = vi.fn((destino: string) => {
  throw new Error(`redirect:${destino}`);
});
vi.mock("next/headers", () => ({ cookies: vi.fn(), headers: vi.fn() }));
vi.mock("next/navigation", () => ({ redirect: (destino: string) => redirect(destino) }));
vi.mock("../../lib/api", () => ({ llamarApi: (...args: unknown[]) => llamarApi(...args) }));
vi.mock("../../lib/auth/manejador", () => ({ copiarCookies: vi.fn(), llamarAuth: vi.fn() }));
const dejarAviso = vi.fn();
vi.mock("../../lib/aviso_pagina", () => ({ dejarAviso: (...args: unknown[]) => dejarAviso(...args) }));

import { armarOrdenes, guardarMesesFuertes } from "./acciones";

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

describe("armarOrdenes · 04 RF-COM-001.CA3", () => {
  const armadas = (ordenes: string[], ya_en_otra_orden: number[], pendientes_provisional: string[] = []) =>
    llamarApi.mockResolvedValue({ ok: true, datos: { ordenes, pendientes_provisional, ya_en_otra_orden } });
  const error = (texto: string) => `redirect:/sugerencias?error=${encodeURIComponent(texto)}`;

  beforeEach(() => {
    llamarApi.mockReset();
    redirect.mockClear();
    dejarAviso.mockClear();
  });

  it("si todo lo sugerido ya estaba en otra OC, vuelve a Sugerencias con el aviso y no a Órdenes sin nada", async () => {
    armadas([], [12, 12, 13]);
    await expect(armarOrdenes()).rejects.toThrow(error("3 productos ya estaban en otra OC (N° 12, N° 13) y no se agregaron."));
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/ordenes", { metodo: "POST", cuerpo: undefined });
  });

  it("si arma otra OC, la abre con el aviso de lo que no se agregó", async () => {
    armadas(["oc-1"], [12]);
    await expect(armarOrdenes()).rejects.toThrow("redirect:/ordenes/oc-1");
    expect(dejarAviso).toHaveBeenCalledWith("/ordenes/oc-1", { ok: "1 producto ya estaba en otra OC (N° 12) y no se agregó." });
  });

  it("con varias OC armadas el aviso va a la lista de órdenes", async () => {
    armadas(["oc-1", "oc-2"], [13, 12]);
    await expect(armarOrdenes()).rejects.toThrow(/^redirect:\/ordenes$/);
    expect(dejarAviso).toHaveBeenCalledWith("/ordenes", { ok: "2 productos ya estaban en otra OC (N° 12, N° 13) y no se agregaron." });
  });

  it("sin nada fuera no deja aviso", async () => {
    armadas(["oc-1"], []);
    await expect(armarOrdenes()).rejects.toThrow("redirect:/ordenes/oc-1");
    expect(dejarAviso).not.toHaveBeenCalled();
  });

  it("lo que ya estaba en otra OC y lo provisional sin marcar se avisan juntos", async () => {
    armadas([], [12], ["s1"]);
    const datos = formulario([["sugerencia", "s1"], ["sugerencia", "s2"]]);
    await expect(armarOrdenes(datos)).rejects.toThrow(
      error(
        "1 producto ya estaba en otra OC (N° 12) y no se agregó. Los productos con números provisionales no entran solos: " +
          "márcalos con «Entiendo que es provisional» y elígelos.",
      ),
    );
    expect(llamarApi.mock.calls[0][1].cuerpo).toEqual({ sugerencia_ids: ["s1", "s2"], provisionales_entendidas: [] });
  });
});
