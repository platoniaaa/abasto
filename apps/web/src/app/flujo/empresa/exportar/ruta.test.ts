import { beforeEach, describe, expect, it, vi } from "vitest";

const URL_WEB = "http://localhost:3010";
const dobles = vi.hoisted(() => ({ confirmar: vi.fn(), cruda: vi.fn() }));

vi.mock("../../../../lib/auth/servidor", () => ({ obtenerAuth: () => ({ config: { urlWeb: "http://localhost:3010" } }) }));
vi.mock("../../../../lib/auth/confirmar", () => ({ confirmarIdentidad: dobles.confirmar, TEXTO_SIN_SESION: "Tu sesión terminó." }));
vi.mock("../../../../lib/flujo", () => ({ llamarApiCruda: dobles.cruda }));

import { maxDuration, POST } from "./route";

function pedir(campos: Record<string, string> = {}, origen: string | null = URL_WEB): Request {
  const cuerpo = new FormData();
  for (const [k, v] of Object.entries(campos)) cuerpo.set(k, v);
  return new Request(`${URL_WEB}/flujo/empresa/exportar`, { method: "POST", body: cuerpo, headers: origen ? { Origin: origen } : {} });
}

const error = (r: Response) => new URL(r.headers.get("location") ?? "").searchParams.get("error");

describe("06 RF-SEG-032 · la descarga de los datos de la empresa", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    dobles.confirmar.mockResolvedValue(null);
  });

  it("rechaza otro origen antes de leer la contraseña o llamar a la API", async () => {
    expect((await POST(pedir({}, "https://malo.example"))).status).toBe(403);
    expect((await POST(pedir({}, null))).status).toBe(403);
    expect(dobles.confirmar).not.toHaveBeenCalled();
    expect(dobles.cruda).not.toHaveBeenCalled();
  });

  it("sin confirmar la identidad vuelve con el error y no llama a la API", async () => {
    dobles.confirmar.mockResolvedValue("La contraseña no es correcta.");
    const r = await POST(pedir({ volver: "/empresa-por-eliminar" }));
    expect(r.status).toBe(303);
    expect(new URL(r.headers.get("location") ?? "").pathname).toBe("/empresa-por-eliminar");
    expect(error(r)).toBe("La contraseña no es correcta.");
    expect(dobles.cruda).not.toHaveBeenCalled();
  });

  it("nunca vuelve a un destino ajeno", async () => {
    dobles.confirmar.mockResolvedValue("x");
    for (const volver of ["https://malo.example", "//malo.example", "/otra"]) {
      const destino = new URL((await POST(pedir({ volver }))).headers.get("location") ?? "");
      expect(`${destino.origin}${destino.pathname}`).toBe(`${URL_WEB}/configuracion/datos`);
    }
  });

  it("entrega el ZIP de la API sin caché", async () => {
    dobles.cruda.mockResolvedValue(
      new Response("PK", { headers: { "Content-Disposition": 'attachment; filename="a.zip"', "Content-Length": "2" } }),
    );
    const r = await POST(pedir());
    expect(dobles.cruda).toHaveBeenCalledWith("empresa/exportar", { metodo: "POST", senal: expect.any(AbortSignal) });
    expect(r.status).toBe(200);
    expect(r.headers.get("content-type")).toBe("application/zip");
    expect(r.headers.get("cache-control")).toBe("no-store");
    expect(r.headers.get("content-disposition")).toContain("a.zip");
    expect(await r.text()).toBe("PK");
  });

  it("si la API se demora o se corta, vuelve antes de que se acabe la función con un mensaje para reintentar", async () => {
    vi.useFakeTimers();
    dobles.cruda.mockImplementation((_r: string, o: { senal: AbortSignal }) => new Promise((_s, no) => o.senal.addEventListener("abort", () => no(o.senal.reason))));
    const respuesta = POST(pedir({ volver: "/descargar-datos" }));
    await vi.advanceTimersByTimeAsync(50_000);
    vi.useRealTimers();
    expect(maxDuration).toBe(60);
    expect(error(await respuesta)).toContain("Intenta de nuevo en un minuto");
    dobles.cruda.mockRejectedValue(new TypeError("fetch failed"));
    expect(error(await POST(pedir()))).toContain("Intenta de nuevo");
  });

  it("con los encabezados ya recibidos, ese plazo no corta la descarga", async () => {
    vi.useFakeTimers();
    let senal: AbortSignal | undefined;
    dobles.cruda.mockImplementation(async (_r: string, o: { senal: AbortSignal }) => {
      senal = o.senal;
      return new Response("PK");
    });
    await POST(pedir());
    await vi.advanceTimersByTimeAsync(55_000);
    vi.useRealTimers();
    expect(senal?.aborted).toBe(false);
  });

  it("muestra el error de la API, o el genérico si no lo trae", async () => {
    dobles.cruda.mockResolvedValueOnce(Response.json({ error: { mensaje: "Vuelve a escribir tu contraseña." } }, { status: 403 }));
    expect(error(await POST(pedir()))).toBe("Vuelve a escribir tu contraseña.");
    dobles.cruda.mockResolvedValueOnce(new Response("x", { status: 502 }));
    expect(error(await POST(pedir()))).toContain("No pudimos generar el archivo");
    dobles.cruda.mockResolvedValueOnce(null);
    expect(error(await POST(pedir()))).toBe("Tu sesión terminó.");
  });
});
