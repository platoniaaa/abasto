// Tercera vuelta (#6): /registro y /restablecer muestran el error que dejó su propia acción (cookie del aviso), nunca un `?error=`
// de la dirección: un enlace ajeno no puede poner un texto falso con el diseño de Abasto.
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const galletas = new Map<string, string>();
vi.mock("next/headers", () => ({
  headers: async () => new Headers(),
  cookies: async () => ({
    get: (n: string) => (galletas.has(n) ? { value: galletas.get(n) } : undefined),
    set: (n: string, v: string) => galletas.set(n, v),
    delete: (n: string) => galletas.delete(n),
  }),
}));
vi.mock("next/navigation", () => ({
  redirect: (ruta: string) => {
    throw new Error(`REDIRECT:${ruta}`);
  },
}));
vi.mock("../../lib/auth/servidor", () => ({ obtenerAuth: () => ({ config: {} }) }));
vi.mock("../../lib/auth/proveedores", () => ({ proveedoresActivos: () => [] }));
vi.mock("../../lib/auth/manejador", () => ({ llamarAuth: vi.fn() }));
vi.mock("../../componentes/acceso/BotonesProveedor", () => ({ BotonesProveedor: () => null }));

import CrearCuenta from "./registro/page";
import Restablecer from "./restablecer/page";

const FALSO = "Tu cuenta fue bloqueada, llama al 600";
const avisoDe = (ruta: string, error: string) => galletas.set("abasto_aviso", encodeURIComponent(JSON.stringify({ ruta, error })));
const registro = async (busqueda: Record<string, string> = {}) =>
  renderToStaticMarkup(await CrearCuenta({ searchParams: Promise.resolve(busqueda) }));
const restablecer = async (busqueda: Record<string, string>) =>
  renderToStaticMarkup(await Restablecer({ searchParams: Promise.resolve(busqueda) }));

beforeEach(() => galletas.clear());

describe("tercera vuelta (#6) · avisos de acceso sin texto en la dirección", () => {
  it("/registro no muestra un ?error= de un enlace", async () => {
    expect(await registro({ error: FALSO })).not.toContain("bloqueada");
  });

  it("/registro muestra el error que dejó su acción, y no el de otra ruta", async () => {
    avisoDe("/registro", "Ese correo ya tiene cuenta.");
    expect(await registro()).toContain("Ese correo ya tiene cuenta.");
    avisoDe("/restablecer", FALSO);
    expect(await registro()).not.toContain("bloqueada");
  });

  it("/restablecer no muestra un ?error= de un enlace y sí el de su acción", async () => {
    expect(await restablecer({ token: "abc", error: FALSO })).not.toContain("bloqueada");
    avisoDe("/restablecer", "Las dos contraseñas no coinciden.");
    expect(await restablecer({ token: "abc" })).toContain("Las dos contraseñas no coinciden.");
  });
});
