import { beforeEach, expect, test, vi } from "vitest";

const m = vi.hoisted(() => ({ llamarApi: vi.fn(), seguir: vi.fn() }));
vi.mock("next/headers", () => ({
  headers: async () => new Headers({ cookie: "c=1" }),
  cookies: async () => ({ get: () => undefined }),
}));
vi.mock("next/navigation", () => ({
  redirect: (ruta: string) => {
    throw new Error(`REDIRECT ${ruta}`);
  },
}));
vi.mock("../../../lib/api", () => ({ llamarApi: m.llamarApi }));
vi.mock("../../../lib/entrada", () => ({ seguirTrasEntrar: m.seguir }));

import { aceptar } from "./acciones";

function datos(version: string): FormData {
  const d = new FormData();
  d.set("terminos", "si");
  d.set("version", version);
  return d;
}

const sesion = (empresa_activa: unknown) => ({ ok: true, datos: { usuario: { es_super_admin: false }, empresa_activa, terminos_pendientes: true, terminos_version_vigente: "3" } });

beforeEach(() => {
  vi.clearAllMocks();
  m.seguir.mockResolvedValue("/otra-empresa");
});

test("RF-PLAT-007.CA2 · manda la versión que estaba a la vista, no la vigente de la API", async () => {
  m.llamarApi.mockResolvedValueOnce(sesion({ id: "e" })).mockResolvedValueOnce({ ok: true });
  await expect(aceptar(datos("2"))).rejects.toThrow("REDIRECT /otra-empresa");
  expect(m.llamarApi.mock.calls[1][1].cuerpo).toEqual({ terminos_version: "2" });
});

test("con otra versión vigente (422) pide recargar; otro error, reintentar", async () => {
  m.llamarApi.mockResolvedValueOnce(sesion(null)).mockResolvedValueOnce({ ok: false, error: { codigo: "VALIDACION" } });
  await expect(aceptar(datos("2"))).rejects.toThrow("error=version");
  m.llamarApi.mockResolvedValueOnce(sesion(null)).mockResolvedValueOnce({ ok: false, error: { codigo: "ERROR_INTERNO" } });
  await expect(aceptar(datos("2"))).rejects.toThrow("error=api");
});

test("RF-PLAT-012 · quien perdió la membresía de su empresa activa sigue el camino del ingreso, que elige otra", async () => {
  m.llamarApi.mockResolvedValueOnce(sesion(null)).mockResolvedValueOnce({ ok: true });
  await expect(aceptar(datos("2"))).rejects.toThrow("REDIRECT /otra-empresa");
  expect(m.seguir).toHaveBeenCalledWith("c=1", expect.any(Headers), expect.anything(), expect.any(Function));
});

test("con la API sin responder pide reintentar, y todo el camino comparte un plazo", async () => {
  m.llamarApi.mockRejectedValueOnce(new DOMException("plazo", "TimeoutError"));
  await expect(aceptar(datos("2"))).rejects.toThrow("REDIRECT /aceptar-terminos?error=api");
  m.llamarApi.mockResolvedValueOnce(sesion(null)).mockRejectedValueOnce(new DOMException("plazo", "TimeoutError"));
  await expect(aceptar(datos("2"))).rejects.toThrow("REDIRECT /aceptar-terminos?error=api");
  for (const [, opciones] of m.llamarApi.mock.calls) expect(opciones.plazoMs).toBeLessThanOrEqual(50_000);
});
