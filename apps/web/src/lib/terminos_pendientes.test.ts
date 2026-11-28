import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { beforeEach, expect, test, vi } from "vitest";

const m = vi.hoisted(() => ({ fetch: vi.fn(), llamarAuth: vi.fn() }));
vi.mock("./auth/manejador", () => ({ llamarAuth: m.llamarAuth, copiarCookies: vi.fn() }));
vi.mock("./auth/servidor", () => ({ obtenerAuth: () => ({ auth: { api: { getToken: async () => ({ token: "t" }) } }, config: { urlApi: "http://api.test" } }) }));
vi.stubGlobal("fetch", m.fetch);

import { destinoTrasEntrar, RUTA_ACEPTAR_TERMINOS } from "./entrada";

const fuente = (ruta: string) => readFileSync(resolve(__dirname, "../app", ruta), "utf8");

beforeEach(() => vi.clearAllMocks());

test.each([false, true])("RF-PLAT-007.CA3 · quien aceptó otra versión va a aceptar los términos al entrar (super-admin: %s)", async (es_super_admin) => {
  m.fetch.mockResolvedValue(
    Response.json({ usuario: { id: "u", nombre: null, correo: "a@abasto.test", es_super_admin }, empresa_activa: null, empresa_sugerida_id: "e", empresas: [], terminos_pendientes: true, terminos_version_vigente: "2" }),
  );
  expect(await destinoTrasEntrar("c=1", new Headers(), { set: vi.fn(), get: () => undefined, delete: vi.fn() })).toBe(RUTA_ACEPTAR_TERMINOS);
  expect(m.llamarAuth).toHaveBeenCalledTimes(es_super_admin ? 0 : 1); // abre su empresa para exportar o cancelar un borrado
});

test("RF-PLAT-007.CA3 · con una sesión ya abierta, la app y el panel también llevan a aceptar", () => {
  for (const ruta of ["(app)/layout.tsx", "plataforma/layout.tsx", "(acceso)/invitacion/[token]/page.tsx"]) expect(fuente(ruta), ruta).toContain("RUTA_ACEPTAR_TERMINOS");
});

test("RF-PLAT-082.CA1 · una empresa por eliminar llega a cancelar y descargar sin aceptar la versión nueva", () => {
  const marco = fuente("(app)/layout.tsx");
  expect(marco.indexOf('redirect("/empresa-por-eliminar")')).toBeGreaterThan(-1);
  expect(marco.indexOf('redirect("/empresa-por-eliminar")')).toBeLessThan(marco.indexOf("redirect(RUTA_ACEPTAR_TERMINOS)"));
  // Con términos pendientes solo cambia el enlace para volver: nunca se redirige por ellos (spec 2026-11-27-terminos).
  for (const ruta of ["empresa-por-eliminar", "descargar-datos", "eliminar-cuenta"]) {
    expect(fuente(`(acceso)/${ruta}/page.tsx`)).not.toMatch(/terminos_pendientes\)\s*redirect|RUTA_ACEPTAR_TERMINOS/);
  }
  // Desde los términos se abre cada empresa que administra (acción `abrirEmpresa`), que lleva a una de las dos pantallas.
  expect(fuente("(acceso)/aceptar-terminos/page.tsx")).toContain("action={abrirEmpresa}");
  for (const destino of ["/empresa-por-eliminar", "/descargar-datos"]) expect(fuente("(acceso)/aceptar-terminos/acciones.ts")).toContain(`"${destino}"`);
});

test("la pantalla de aceptar toma la versión, la fecha y los cambios de los datos de la versión, sin decir «actualizamos» a una cuenta nueva", () => {
  const pagina = fuente("(acceso)/aceptar-terminos/page.tsx");
  for (const dato of ["vigente.version", "vigente.vigente_desde", "vigente.cambios"]) expect(pagina).toContain(dato);
  expect(pagina).not.toMatch(/ctualizamos/);
});

test("RF-PLAT-008 · la baja se alcanza sin empresa y con los términos pendientes", () => {
  for (const ruta of ["(acceso)/aceptar-terminos/page.tsx", "(acceso)/crear-empresa/page.tsx"]) expect(fuente(ruta), ruta).toContain('href="/eliminar-cuenta"');
  // Fuera de (app): su marco exige empresa y términos.
  expect(fuente("(acceso)/eliminar-cuenta/page.tsx")).not.toMatch(/llamarApi|empresaActivaId/);
});
