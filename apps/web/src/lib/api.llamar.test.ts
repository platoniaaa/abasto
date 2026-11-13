import { APIError } from "better-auth/api";
import { beforeEach, describe, expect, it, vi } from "vitest";

const getToken = vi.fn();
vi.mock("next/headers", () => ({ headers: async () => new Headers({ cookie: "c=1" }), cookies: async () => ({ get: () => undefined }) }));
vi.mock("./auth/servidor", () => ({ obtenerAuth: () => ({ auth: { api: { getToken } }, config: { urlApi: "http://127.0.0.1:8000" } }) }));

import { llamarApi } from "./api";

describe("RF-ARQ-005.CA2 · llamarApi distingue sesión vencida de falla interna", () => {
  beforeEach(() => {
    getToken.mockReset();
    vi.stubGlobal("fetch", vi.fn(async () => new Response("{}", { status: 200 })));
  });

  it("APIError UNAUTHORIZED responde NO_AUTENTICADO sin llamar a la API", async () => {
    getToken.mockRejectedValue(new APIError("UNAUTHORIZED"));
    const r = await llamarApi("/api/v1/sesion");
    expect(r).toMatchObject({ ok: false, estado: 401, error: { codigo: "NO_AUTENTICADO" } });
    expect(fetch).not.toHaveBeenCalled();
  });

  it("una falla que no es de sesión (Postgres caído) se relanza y no se disfraza de 401", async () => {
    getToken.mockRejectedValue(new Error("connection terminated"));
    await expect(llamarApi("/api/v1/sesion")).rejects.toThrow("connection terminated");
    expect(fetch).not.toHaveBeenCalled();
  });

  it("un APIError que no es UNAUTHORIZED también se relanza", async () => {
    getToken.mockRejectedValue(new APIError("INTERNAL_SERVER_ERROR"));
    await expect(llamarApi("/api/v1/sesion")).rejects.toBeInstanceOf(APIError);
  });

  it("con token válido llama a la API con Bearer", async () => {
    getToken.mockResolvedValue({ token: "t.o.k" });
    const r = await llamarApi("/api/v1/sesion");
    expect(r).toMatchObject({ ok: true, estado: 200 });
    const init = (fetch as unknown as ReturnType<typeof vi.fn>).mock.calls[0]![1] as RequestInit;
    expect(new Headers(init.headers).get("Authorization")).toBe("Bearer t.o.k");
  });
});
