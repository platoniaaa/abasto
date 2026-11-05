import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import { borrarCuentas, consulta, correoDePrueba, entrar, instanciaDePrueba, registrarYVerificar, type Instancia } from "./pruebas/utiles";

let inst: Instancia;
beforeAll(async () => { inst = await instanciaDePrueba(); });
afterAll(async () => { await borrarCuentas(inst.pool, "t14-conexion-"); await inst.pool.end(); });

describe("RF-ARQ-006.CA2 · la web se conecta con abasto_auth y sin sentencias preparadas con nombre", () => {
  it("RF-ARQ-006.CA2 el pool es de abasto_auth, con search_path better_auth y application_name abasto-web", async () => {
    expect(await consulta(inst.pool, "SELECT current_user AS rol, current_setting('search_path') AS ruta, current_setting('application_name') AS app"))
      .toEqual([{ rol: "abasto_auth", ruta: "better_auth", app: "abasto-web" }]);
  });

  it("RF-ARQ-006.CA2 un registro, una verificación y un ingreso no usan sentencias preparadas con nombre", async () => {
    const espia = vi.spyOn(inst.pool, "query");
    const conexion = vi.spyOn(Object.getPrototypeOf(await inst.pool.connect().then((c) => { c.release(); return c; })), "query");
    const correo = correoDePrueba("conexion");
    await registrarYVerificar(inst, correo, "contrasena-de-prueba-01");
    await entrar(inst, correo, "contrasena-de-prueba-01");
    const configs = [...espia.mock.calls, ...conexion.mock.calls].map((c) => c[0]).filter((c) => typeof c === "object" && c !== null);
    expect(configs.length + espia.mock.calls.length).toBeGreaterThan(0);
    expect(configs.filter((c) => "name" in (c as object) && (c as { name?: string }).name)).toEqual([]);
    espia.mockRestore();
    conexion.mockRestore();
  });
});
