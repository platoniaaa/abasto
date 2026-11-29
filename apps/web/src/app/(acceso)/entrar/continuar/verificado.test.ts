// El enlace del correo de verificación vuelve a /entrar/continuar?verificado=1. Con la sesión que abrió Better Auth
// (autoSignInAfterVerification) la persona sigue de largo, como tras entrar (sin empresa, a /crear-empresa); sin sesión (otro navegador),
// /entrar le dice que su correo quedó confirmado; con un enlace que no sirve, /entrar explica el error.
import { beforeEach, describe, expect, it, vi } from "vitest";

const getSession = vi.fn();
const seguirTrasEntrar = vi.fn();
vi.mock("next/headers", () => ({ cookies: async () => ({ get: () => undefined, set: vi.fn(), delete: vi.fn() }) }));
vi.mock("../../../../lib/auth/servidor", () => ({
  obtenerAuth: () => ({ config: { urlWeb: "http://web.test" }, auth: { api: { getSession: (...a: unknown[]) => getSession(...a) } } }),
}));
vi.mock("../../../../lib/entrada", () => ({ seguirTrasEntrar: (...a: unknown[]) => seguirTrasEntrar(...a) }));

import { RUTA_TRAS_VERIFICAR } from "../../../../lib/auth/registro";
import { GET } from "./route";

const pedir = (ruta: string, cookie?: string) => GET(new Request(`http://web.test${ruta}`, { headers: cookie ? { cookie } : {} }));

beforeEach(() => {
  getSession.mockReset().mockResolvedValue({ user: { id: "u1" }, session: { id: "s1" } });
  seguirTrasEntrar.mockReset().mockResolvedValue("/crear-empresa");
});

describe("el enlace del correo de verificación", () => {
  it("apunta a /entrar/continuar, no a /entrar", () => {
    expect(RUTA_TRAS_VERIFICAR).toBe("/entrar/continuar?verificado=1");
  });

  it("con la sesión abierta sigue directo a crear la empresa, sin volver a pedir correo y clave", async () => {
    const r = await pedir(RUTA_TRAS_VERIFICAR, "better-auth.session_token=abc");
    expect(r.status).toBe(302);
    expect(r.headers.get("location")).toBe("http://web.test/crear-empresa");
    expect(seguirTrasEntrar).toHaveBeenCalledWith("better-auth.session_token=abc", expect.any(Headers), expect.anything());
  });

  it("enlace ya usado (o sin cookie): sin sesión, dice que el correo quedó confirmado", async () => {
    const r = await pedir(RUTA_TRAS_VERIFICAR);
    expect(r.headers.get("location")).toBe("http://web.test/entrar?verificado=1");
    expect(seguirTrasEntrar).not.toHaveBeenCalled();
  });

  it("con una cookie que no es una sesión, también", async () => {
    getSession.mockResolvedValue(null);
    const r = await pedir(RUTA_TRAS_VERIFICAR, "otra=1");
    expect(r.headers.get("location")).toBe("http://web.test/entrar?verificado=1");
  });

  it("si consultar la sesión falla, no se queda pegado: va a /entrar con el aviso", async () => {
    getSession.mockRejectedValue(new Error("caída"));
    const r = await pedir(RUTA_TRAS_VERIFICAR, "better-auth.session_token=abc");
    expect(r.headers.get("location")).toBe("http://web.test/entrar?verificado=1");
  });

  it("un enlace vencido vuelve a /entrar con su error", async () => {
    const r = await pedir(`${RUTA_TRAS_VERIFICAR}&error=TOKEN_EXPIRED`, "better-auth.session_token=abc");
    expect(r.headers.get("location")).toBe("http://web.test/entrar?error=TOKEN_EXPIRED");
  });

  it("un error con forma rara se cuenta como enlace inválido", async () => {
    const r = await pedir(`${RUTA_TRAS_VERIFICAR}&error=${encodeURIComponent("<script>")}`);
    expect(r.headers.get("location")).toBe("http://web.test/entrar?error=INVALID_TOKEN");
  });
});

it("sin ?verificado (Google o Microsoft) y sin cookie, sigue como antes", async () => {
  const r = await pedir("/entrar/continuar");
  expect(r.headers.get("location")).toBe("http://web.test/entrar?error=sesion");
});
