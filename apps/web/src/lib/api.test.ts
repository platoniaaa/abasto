import { describe, expect, it, vi } from "vitest";
import { crearClienteApi } from "./api";

const TOKEN = "eyJhbGciOiJFZERTQSJ9.e30.firma-de-prueba";  // gitleaks:allow (valor sintético de prueba)
function falsoFetch(estado: number, cuerpo: unknown) {
  return vi.fn(async () => new Response(JSON.stringify(cuerpo), { status: estado, headers: { "Content-Type": "application/json" } }));
}

describe("RF-ARQ-005.CA2 · la web llama a la API desde su servidor con el token", () => {
  it("RF-ARQ-005.CA2 envía el token, la solicitud, la idempotencia y la revisión, y no devuelve el token", async () => {
    const fetch = falsoFetch(200, { id: "x" });
    const llamar = crearClienteApi({ urlApi: "http://127.0.0.1:8000", obtenerToken: async () => TOKEN, fetch });
    const r = await llamar<{ id: string }>("/api/v1/empresa", {
      metodo: "PATCH", cuerpo: { nombre: "Ferretería Prueba Uno SpA" }, idempotencia: "0b0c3a52-6d8e-4c35-9a1f-2f3e4d5c6b7a", revision: 4, solicitudId: "sol-1",
    });
    expect(r).toMatchObject({ ok: true, estado: 200, datos: { id: "x" } });
    expect(JSON.stringify(r)).not.toContain(TOKEN);
    const [url, init] = fetch.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("http://127.0.0.1:8000/api/v1/empresa");
    const cab = new Headers(init.headers);
    expect(cab.get("Authorization")).toBe(`Bearer ${TOKEN}`);
    expect(cab.get("X-Abasto-Solicitud")).toBe("sol-1");
    expect(cab.get("Idempotency-Key")).toBe("0b0c3a52-6d8e-4c35-9a1f-2f3e4d5c6b7a");
    expect(cab.get("If-Match")).toBe('"4"');
    expect(cab.get("Content-Type")).toBe("application/json");
    expect(init.cache).toBe("no-store");
  });

  it("RF-ARQ-005.CA2 sin sesión no llama a la API y responde NO_AUTENTICADO", async () => {
    const fetch = falsoFetch(200, {});
    const r = await crearClienteApi({ urlApi: "http://127.0.0.1:8000", obtenerToken: async () => null, fetch })("/api/v1/sesion");
    expect(r).toMatchObject({ ok: false, estado: 401, error: { codigo: "NO_AUTENTICADO", mensaje: "Tu sesión terminó. Vuelve a entrar." } });
    expect(fetch).not.toHaveBeenCalled();
  });

  it("RF-ARQ-005.CA2 devuelve el error de la API con su formato y solo llama a /api/v1/", async () => {
    const error = { codigo: "SIN_PERMISO", mensaje: "No tienes permiso.", detalle: { accion: "empresa.editar" }, traza_id: "t" };
    const llamar = crearClienteApi({ urlApi: "http://127.0.0.1:8000", obtenerToken: async () => TOKEN, fetch: falsoFetch(403, { error }) });
    expect(await llamar("/api/v1/empresa")).toMatchObject({ ok: false, estado: 403, error });
    await expect(llamar("https://otro.test/api/v1/x")).rejects.toThrow("La ruta de la API debe empezar con /api/v1/");
  });
});
