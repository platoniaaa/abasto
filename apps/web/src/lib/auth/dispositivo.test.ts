import { APIError } from "better-auth/api";
import { describe, expect, it, vi } from "vitest";

import { anotarDispositivo, cuerpoDelDispositivo, ipDeConfianza, RUTA_DISPOSITIVO } from "./dispositivo";
import { esFalla, RUTAS_DE_ENTRADA } from "./servidor";

const EDGE = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/130.0 Safari/537.36 Edg/130.0";

describe("aviso de dispositivo nuevo: lo que la web manda a la API (proto/correos)", () => {
  it("la IP sale solo de un único x-forwarded-for válido (la que fijó el proxy); nunca del primer valor de una lista", () => {
    expect(ipDeConfianza(new Headers({ "x-forwarded-for": "198.51.100.7" }))).toBe("198.51.100.7");
    expect(ipDeConfianza(new Headers({ "x-forwarded-for": " 2001:db8::1 " }))).toBe("2001:db8::1");
    // El cliente antepone una IP inventada: con dos valores no se confía en ninguno.
    expect(ipDeConfianza(new Headers({ "x-forwarded-for": "203.0.113.9, 198.51.100.7" }))).toBe("");
    expect(ipDeConfianza(new Headers({ "x-forwarded-for": "sin-ip" }))).toBe("");
    expect(ipDeConfianza(new Headers({ "x-real-ip": "203.0.113.9" }))).toBe(""); // x-real-ip no la fija el proxy de confianza
    expect(ipDeConfianza(new Headers())).toBe("");
  });

  it("el cuerpo lleva el user agent de la petición, recortado a 512", () => {
    expect(cuerpoDelDispositivo(new Headers({ "user-agent": EDGE, "x-forwarded-for": "198.51.100.7" }))).toEqual({
      agente: EDGE,
      ip: "198.51.100.7",
    });
    expect(cuerpoDelDispositivo(new Headers({ "user-agent": "x".repeat(900) })).agente).toHaveLength(512);
  });

  it("llama a la API con el token de la sesión nueva y no detiene la entrada si la API falla", async () => {
    const llamadas: [string, RequestInit][] = [];
    const ok = vi.fn(async (url: string, init: RequestInit) => {
      llamadas.push([url, init]);
      return new Response(null, { status: 204 });
    }) as unknown as typeof fetch;
    expect(await anotarDispositivo({ urlApi: "http://127.0.0.1:8040", fetch: ok }, "t.o.k", new Headers({ "user-agent": EDGE }))).toBe(true);
    const [url, init] = llamadas[0]!;
    expect(url).toBe(`http://127.0.0.1:8040${RUTA_DISPOSITIVO}`);
    expect(new Headers(init.headers).get("Authorization")).toBe("Bearer t.o.k");
    expect(JSON.parse(init.body as string)).toEqual({ agente: EDGE, ip: "" });
    const error = vi.spyOn(console, "error").mockImplementation(() => {});
    const cae = (async () => {
      throw new TypeError("fetch failed");
    }) as unknown as typeof fetch;
    expect(await anotarDispositivo({ urlApi: "http://127.0.0.1:8040", fetch: cae }, "t.o.k", new Headers())).toBe(false);
    expect(String(error.mock.calls[0]?.[0])).not.toContain("t.o.k"); // el token nunca va al registro
    error.mockRestore();
  });

  it("solo las rutas que abren una sesión anotan, y una redirección (Google, verificar el correo) no es una falla", () => {
    expect([...RUTAS_DE_ENTRADA].sort()).toEqual(["/callback/:id", "/sign-in/email", "/two-factor/verify-backup-code", "/two-factor/verify-totp", "/verify-email"]);
    expect(RUTAS_DE_ENTRADA.has("/get-session") || RUTAS_DE_ENTRADA.has("/organization/set-active")).toBe(false);
    expect(esFalla(new APIError("FOUND"))).toBe(false);
    expect(esFalla(new APIError("UNAUTHORIZED"))).toBe(true);
    expect(esFalla({ user: { id: "u" } })).toBe(false);
  });
});
