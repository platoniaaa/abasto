// Las cuatro puertas de entrada y la salida: todas deciden con `lib/entrada`, ninguna prefiere la cookie de la invitación por su cuenta.
import { Children, isValidElement, type ReactElement, type ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const destinoTrasEntrar = vi.fn();
const seguirTrasEntrar = vi.fn();
const llamarAuth = vi.fn();
const galletas = new Map<string, string>();
vi.mock("next/navigation", () => ({
  redirect: (ruta: string) => {
    throw new Error(`REDIRECT:${ruta}`);
  },
}));
vi.mock("next/headers", () => ({
  headers: async () => new Headers(),
  cookies: async () => ({ get: (n: string) => (galletas.has(n) ? { value: galletas.get(n) } : undefined), set: vi.fn(), delete: (n: string) => galletas.delete(n) }),
}));
vi.mock("../../lib/entrada", () => ({
  RUTA_ACEPTAR_TERMINOS: "/aceptar-terminos",
  cookieDe: () => "c=1",
  destinoTrasEntrar: (...a: unknown[]) => destinoTrasEntrar(...a),
  seguirTrasEntrar: (...a: unknown[]) => seguirTrasEntrar(...a),
}));
vi.mock("../../lib/auth/manejador", () => ({ llamarAuth: (...a: unknown[]) => llamarAuth(...a), copiarCookies: vi.fn() }));
vi.mock("../../lib/auth/servidor", () => ({ obtenerAuth: () => ({ config: { urlWeb: "http://web.test" } }) }));
vi.mock("../../lib/auth/sesion", () => ({ sesionActual: async () => ({ nombre: "Ana", correo: "ana@ejemplo.cl" }) }));
vi.mock("../../lib/api", () => ({ llamarApi: async () => ({ ok: true, datos: { terminos_pendientes: false } }) }));
vi.mock("../../componentes/acceso/BotonesProveedor", () => ({ BotonesProveedor: () => null }));
vi.mock("../../componentes/app/LimpiezaSesion", () => ({ LimpiezaSesion: () => null }));

import { salir } from "../(app)/acciones";
import AceptarTerminos from "./aceptar-terminos/page";
import { GET } from "./entrar/continuar/route";
import Entrar from "./entrar/page";
import CodigoAlEntrar from "./entrar/segunda-clave/page";

/** La acción del primer formulario de una página. */
function accionDe(nodo: ReactNode): (datos: FormData) => Promise<void> {
  const buscar = (n: ReactNode): ReactElement | undefined => {
    for (const hijo of Children.toArray(n)) {
      if (!isValidElement<{ children?: ReactNode }>(hijo)) continue;
      if (hijo.type === "form") return hijo;
      const dentro = buscar(hijo.props.children);
      if (dentro) return dentro;
    }
    return undefined;
  };
  return (buscar(nodo)!.props as { action: (datos: FormData) => Promise<void> }).action;
}
function datos(campos: Record<string, string>) {
  const d = new FormData();
  for (const [k, v] of Object.entries(campos)) d.set(k, v);
  return d;
}

beforeEach(() => {
  galletas.clear();
  galletas.set("abasto_invitacion", "token-ajeno");
  galletas.set("abasto_plan_interes", "pago");
  destinoTrasEntrar.mockReset().mockResolvedValue("/inicio");
  seguirTrasEntrar.mockReset().mockResolvedValue("/inicio");
  llamarAuth.mockReset().mockResolvedValue(Response.json({}));
});
const sinBusqueda = { searchParams: Promise.resolve({}) };

describe("la cookie de una invitación no desvía por sí sola", () => {
  it("/entrar", async () => {
    const accion = accionDe(await Entrar(sinBusqueda));
    await expect(accion(datos({ correo: "ana@ejemplo.cl", clave: "x" }))).rejects.toThrow("REDIRECT:/inicio");
  });

  it("/entrar/segunda-clave", async () => {
    const accion = accionDe(await CodigoAlEntrar(sinBusqueda));
    await expect(accion(datos({ codigo: "123456" }))).rejects.toThrow("REDIRECT:/inicio");
  });

  it("/aceptar-terminos", async () => {
    const accion = accionDe(await AceptarTerminos(sinBusqueda));
    await expect(accion(datos({ terminos: "si" }))).rejects.toThrow("REDIRECT:/inicio");
    expect(seguirTrasEntrar.mock.calls[0]).toHaveLength(3);
  });

  it("/entrar/continuar", async () => {
    const r = await GET(new Request("http://web.test/entrar/continuar", { headers: { cookie: "c=1" } }));
    expect(r.headers.get("location")).toBe("http://web.test/inicio");
    expect(seguirTrasEntrar.mock.calls[0]).toHaveLength(3);
  });
});

it("salir olvida la invitación y el plan elegido de la persona que sale", async () => {
  await expect(salir()).rejects.toThrow("REDIRECT:/entrar");
  expect([...galletas.keys()]).toEqual([]);
});
