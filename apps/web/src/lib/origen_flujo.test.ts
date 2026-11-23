import { describe, expect, it, vi } from "vitest";

vi.mock("./auth/servidor", () => ({ obtenerAuth: () => ({ config: { urlWeb: "http://localhost:3010" } }) }));

import { exigirOrigen, rechazoDeOrigen } from "./origen_flujo";

const URL_WEB = "http://localhost:3010";
const pedir = (origen?: string) => new Request(`${URL_WEB}/flujo/abastin`, { method: "POST", headers: origen ? { Origin: origen } : {} });

describe("B4 · las rutas POST de /flujo exigen el Origin de la web", () => {
  it("deja pasar el Origin exacto", () => {
    expect(rechazoDeOrigen(pedir(URL_WEB), URL_WEB)).toBeNull();
    expect(exigirOrigen(pedir(URL_WEB))).toBeNull();
  });
  it("rechaza con 403 otro Origin o ninguno", async () => {
    for (const origen of ["https://malo.example", "http://localhost:3011", undefined]) {
      const r = rechazoDeOrigen(pedir(origen), URL_WEB);
      expect(r?.status).toBe(403);
      expect((await r?.json()).error.codigo).toBe("SIN_PERMISO");
    }
  });
});
