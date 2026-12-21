import { beforeEach, describe, expect, it, vi } from "vitest";

const galletas = vi.hoisted(() => ({ set: vi.fn(), delete: vi.fn() }));
const sesion = vi.hoisted(() => ({ actual: null as null | { esSuperAdmin: boolean } }));
vi.mock("next/headers", () => ({ cookies: async () => galletas }));
vi.mock("../../../lib/auth/sesion", () => ({ sesionActual: async () => sesion.actual }));
vi.mock("../../../lib/api", () => ({ COOKIE_ACCESO_SOPORTE: "abasto_soporte" }));

import { GET } from "./route";

const pedir = (consulta = "") => GET(new Request(`https://abasto.test/plataforma/soporte-terminado${consulta}`));

describe("revisión #49 · la salida del acceso de soporte no muestra textos de la dirección", () => {
  beforeEach(() => {
    galletas.set.mockReset();
    galletas.delete.mockReset();
  });

  it("borra la cookie de soporte y deja un aviso fijo, sin importar lo que traiga la dirección", async () => {
    sesion.actual = { esSuperAdmin: true };
    const r = await pedir("?mensaje=Tu%20cuenta%20fue%20hackeada%2C%20llama%20al%20%2B56");
    expect(r.headers.get("Location")).toBe("https://abasto.test/plataforma");
    expect(galletas.delete).toHaveBeenCalledWith("abasto_soporte");
    const aviso = decodeURIComponent(String(galletas.set.mock.calls[0]?.[1]));
    expect(aviso).toContain("Tu acceso de soporte terminó");
    expect(aviso).not.toContain("hackeada");
  });

  it("si no es el super-admin no toca nada y lo manda a entrar", async () => {
    sesion.actual = { esSuperAdmin: false };
    const r = await pedir();
    expect(r.headers.get("Location")).toBe("https://abasto.test/entrar");
    expect(galletas.delete).not.toHaveBeenCalled();
    expect(galletas.set).not.toHaveBeenCalled();
  });
});
