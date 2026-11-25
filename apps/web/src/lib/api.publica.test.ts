import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("next/headers", () => ({ headers: async () => new Headers(), cookies: async () => ({ get: () => undefined }) }));
vi.mock("./auth/servidor", () => ({ obtenerAuth: () => ({ config: { urlApi: "http://127.0.0.1:8000" } }) }));

import { llamarApiPublica, PLAZO_PUBLICO_MS, REFRESCO_PUBLICO_S } from "./api";

/** Una API dormida: nunca responde y solo se corta con la señal de quien llama. */
const dormida = (_url: string, init?: RequestInit) =>
  new Promise<Response>((_resolver, rechazar) => init?.signal?.addEventListener("abort", () => rechazar(init.signal?.reason)));

describe("01 RF-PLAT-073 · los datos públicos no hacen esperar a la portada", () => {
  beforeEach(() => vi.unstubAllGlobals());

  it("con la API dormida devuelve null dentro del plazo", async () => {
    vi.stubGlobal("fetch", vi.fn(dormida));
    const inicio = Date.now();
    expect(await llamarApiPublica("/api/v1/precios")).toBeNull();
    expect(Date.now() - inicio).toBeLessThan(PLAZO_PUBLICO_MS + 1000);
    expect(PLAZO_PUBLICO_MS).toBeLessThanOrEqual(2000);
  });

  it("corta también un cuerpo que no termina, y una falla o un 5xx son null", async () => {
    vi.stubGlobal("fetch", vi.fn(async (_u: string, init?: RequestInit) => ({ ok: true, json: () => dormida("", init) })));
    expect(await llamarApiPublica("/api/v1/precios")).toBeNull();
    vi.stubGlobal("fetch", vi.fn(async () => new Response("x", { status: 503 })));
    expect(await llamarApiPublica("/api/v1/precios")).toBeNull();
  });

  it("guarda la respuesta y no manda nada de la persona", async () => {
    const llamada = vi.fn(async () => Response.json({ prueba_dias: 30 }));
    vi.stubGlobal("fetch", llamada);
    expect(await llamarApiPublica("/api/v1/precios")).toEqual({ prueba_dias: 30 });
    const init = (llamada.mock.calls as unknown as [string, RequestInit & { next?: { revalidate?: number } }][])[0]![1];
    expect(init.next).toEqual({ revalidate: REFRESCO_PUBLICO_S });
    expect(init.cache).toBeUndefined();
    expect(init.headers).toEqual({ Accept: "application/json" });
  });
});
