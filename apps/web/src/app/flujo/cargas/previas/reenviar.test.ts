import { beforeEach, describe, expect, it, vi } from "vitest";

const dobles = vi.hoisted(() => ({ cruda: vi.fn() }));

vi.mock("../../../../lib/auth/servidor", () => ({ obtenerAuth: () => ({ config: { urlWeb: "http://localhost:3010" } }) }));
vi.mock("../../../../lib/flujo", () => ({ llamarApiCruda: dobles.cruda }));

import { GET, POST } from "./[...ruta]/route";
import { TEXTO_SIN_API, reenviar } from "./reenviar";

const ID = "0f8fad5b-d9cb-469f-a165-70867728950e";
const contexto = (ruta: string) => ({ params: Promise.resolve({ ruta: ruta.split("/") }) });

describe("robustez §1.5 · el proxy de las cargas cuando la API no contesta", () => {
  beforeEach(() => vi.resetAllMocks());

  it("la consulta del estado responde 503 con mensaje si la API rechaza la conexión o la corta", async () => {
    dobles.cruda.mockRejectedValueOnce(new TypeError("fetch failed", { cause: new Error("ECONNREFUSED") }));
    const r = await GET(new Request(`http://localhost:3010/flujo/cargas/previas/${ID}`), contexto(ID));
    expect(r.status).toBe(503);
    expect(await r.json()).toEqual({ error: { mensaje: TEXTO_SIN_API } });
  });

  it("también si la conexión se corta mientras llega el cuerpo", async () => {
    const cortada = new Response(new ReadableStream({ start: (c) => c.error(new TypeError("terminated")) }), { status: 200 });
    const r = await reenviar(Promise.resolve(cortada));
    expect(r.status).toBe(503);
  });

  it("una acción también lo dice en vez de responder 500 sin JSON", async () => {
    dobles.cruda.mockRejectedValueOnce(new TypeError("fetch failed"));
    const peticion = new Request(`http://localhost:3010/flujo/cargas/previas/${ID}/analizar`, { method: "POST", body: "{}", headers: { Origin: "http://localhost:3010" } });
    const r = await POST(peticion, contexto(`${ID}/analizar`));
    expect(r.status).toBe(503);
    expect((await r.json()).error.mensaje).toBe(TEXTO_SIN_API);
  });

  it("lo que responde la API pasa tal cual, y sin sesión es 401", async () => {
    dobles.cruda.mockResolvedValueOnce(Response.json({ estado: "lista" }, { status: 200 }));
    const r = await GET(new Request(`http://localhost:3010/flujo/cargas/previas/${ID}`), contexto(ID));
    expect([r.status, await r.json()]).toEqual([200, { estado: "lista" }]);
    expect((await reenviar(Promise.resolve(null))).status).toBe(401);
  });
});
