import { beforeEach, describe, expect, it, vi } from "vitest";

const poner = vi.hoisted(() => vi.fn());
vi.mock("next/headers", () => ({ cookies: async () => ({ set: poner }) }));
vi.mock("../../../../lib/auth/servidor", () => ({ obtenerAuth: () => ({ config: { urlWeb: "https://abasto.test" } }) }));

import { GET } from "./route";

const TOKEN = "t".repeat(40);
const pedir = (a: string) => GET(new Request(`https://abasto.test/entrar/volver?a=${encodeURIComponent(a)}`));

describe("a qué enlace volver después de entrar", () => {
  beforeEach(() => poner.mockReset());

  it("guarda la ruta de un enlace del correo en una cookie corta y manda a entrar", async () => {
    const r = await pedir(`/aprobar/${TOKEN}`);
    expect(r.status).toBe(302);
    expect(r.headers.get("Location")).toBe("https://abasto.test/entrar");
    expect(poner).toHaveBeenCalledWith("abasto_volver", `/aprobar/${TOKEN}`, expect.objectContaining({ httpOnly: true, maxAge: 900, sameSite: "lax" }));
  });

  it.each(["https://malo.example/aprobar/" + "t".repeat(40), "//malo.example/x", "/inicio", "javascript:alert(1)"])(
    "no guarda %s: entra y listo, sin redirección abierta",
    async (a) => {
      const r = await pedir(a);
      expect(r.headers.get("Location")).toBe("https://abasto.test/entrar");
      expect(poner).not.toHaveBeenCalled();
    },
  );
});
