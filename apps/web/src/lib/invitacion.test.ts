import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("server-only", () => ({}));
vi.mock("@sentry/nextjs", () => ({ captureException: vi.fn() }));
vi.mock("next/headers", () => ({ headers: async () => new Headers({ "x-forwarded-for": "10.0.0.1, 203.0.113.7" }) }));
vi.mock("./auth/servidor", () => ({ obtenerAuth: () => ({ config: { urlApi: "http://api.test" } }) }));

import { consultarInvitacion } from "./invitacion";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("consultarInvitacion", () => {
  it("pasa a la API la IP del visitante, no la de salida de Vercel (revisión 12-12-2026 #18)", async () => {
    vi.stubEnv("ABASTO_WEB_IP_CABECERA", "x-forwarded-for");
    vi.stubEnv("ABASTO_IP_CLAVE_WEB", "secreta");
    const llamada = vi.fn(async () => new Response(JSON.stringify({ error: { mensaje: "no" } }), { status: 404 }));
    vi.stubGlobal("fetch", llamada);
    await consultarInvitacion("abc");
    const opciones = (llamada.mock.calls[0] as unknown as [string, RequestInit])[1];
    expect(opciones.headers).toMatchObject({ "X-Abasto-Ip-Cliente": "203.0.113.7", "X-Abasto-Clave-Web": "secreta" });
  });
});
