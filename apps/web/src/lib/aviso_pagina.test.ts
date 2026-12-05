import { beforeEach, describe, expect, it, vi } from "vitest";

const guardadas = new Map<string, string>();
vi.mock("next/headers", () => ({
  cookies: async () => ({
    set: (nombre: string, valor: string) => guardadas.set(nombre, valor),
    get: (nombre: string) => (guardadas.has(nombre) ? { value: guardadas.get(nombre) } : undefined),
  }),
}));

import { dejarAviso, tomarAviso } from "./aviso_pagina";

describe("el aviso de una acción viaja en una cookie y no en la dirección", () => {
  beforeEach(() => guardadas.clear());

  it("lo que deja una acción lo ve la página de esa ruta", async () => {
    await dejarAviso("/productos/p1", { ok: "Guardé los cambios.", plan: "Tu plan incluye 500 productos." });
    expect(await tomarAviso("/productos/p1")).toEqual({ ok: "Guardé los cambios.", error: undefined, plan: "Tu plan incluye 500 productos." });
  });

  it("otra ruta no lo ve", async () => {
    await dejarAviso("/productos/p1", { error: "Algo falló." });
    expect(await tomarAviso("/productos/p2")).toEqual({});
  });

  it("sin cookie, o con una cookie ajena o rota, no hay aviso", async () => {
    expect(await tomarAviso("/productos/p1")).toEqual({});
    guardadas.set("abasto_aviso", "%7Bno-es-json");
    expect(await tomarAviso("/productos/p1")).toEqual({});
    guardadas.set("abasto_aviso", encodeURIComponent(JSON.stringify({ ruta: "/productos/p1", ok: 5 })));
    expect(await tomarAviso("/productos/p1")).toEqual({ ok: undefined, error: undefined, plan: undefined });
  });
});
