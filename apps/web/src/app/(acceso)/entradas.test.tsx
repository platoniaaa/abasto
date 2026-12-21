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
  cookies: async () => ({ get: (n: string) => (galletas.has(n) ? { value: galletas.get(n) } : undefined), set: (n: string, v: string) => galletas.set(n, v), delete: (n: string) => galletas.delete(n) }),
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
vi.mock("../../lib/api", () => ({ llamarApi: async () => ({ ok: true, datos: { terminos_pendientes: false, terminos_version_vigente: "2" } }) }));
vi.mock("../../componentes/acceso/BotonesProveedor", () => ({ BotonesProveedor: () => null }));
vi.mock("../../componentes/app/LimpiezaSesion", () => ({ LimpiezaSesion: () => null }));

import { planDeInteres } from "../../lib/plan_interes";
import { salir } from "../(app)/acciones";
import AceptarTerminos from "./aceptar-terminos/page";
import { GET } from "./entrar/continuar/route";
import CrearCuenta from "./registro/page";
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
    expect(seguirTrasEntrar.mock.calls[0]!.slice(3)).toEqual([expect.any(Function)]); // solo el plazo: ninguna invitación
  });

  it("/entrar/continuar", async () => {
    const r = await GET(new Request("http://web.test/entrar/continuar", { headers: { cookie: "c=1" } }));
    expect(r.headers.get("location")).toBe("http://web.test/inicio");
    expect(seguirTrasEntrar.mock.calls[0]).toHaveLength(3);
  });
});

describe("/registro y el plan elegido", () => {
  const registro = async (campos: Record<string, string>) => {
    const accion = accionDe(await CrearCuenta({ searchParams: Promise.resolve({ plan: campos.plan }) }));
    await expect(accion(datos({ nombre: "Ana", correo: "ana@ejemplo.cl", clave: "x", terminos: "si", ...campos }))).rejects.toThrow("REDIRECT:/verificar-correo");
    return galletas.get("abasto_plan_interes");
  };
  it("sin plan olvida el que hubiera", async () => expect(await registro({})).toBeUndefined());
  it("con plan lo guarda a nombre de quien se registra", async () => {
    const valor = await registro({ plan: "pago" });
    expect(planDeInteres(valor, "ana@ejemplo.cl")).toBe("pago");
    expect(planDeInteres(valor, "otra@ejemplo.cl")).toBeNull();
  });
});

it("salir olvida la invitación y el plan elegido de la persona que sale", async () => {
  await expect(salir()).rejects.toThrow("REDIRECT:/entrar");
  expect([...galletas.keys()]).toEqual([]);
});

describe("/registro no pierde lo escrito", () => {
  const html = async (nodo: ReactNode) => (await import("react-dom/server")).renderToStaticMarkup(nodo as ReactElement);
  it("un error vuelve con el nombre y el correo puestos, nunca la contraseña", async () => {
    llamarAuth.mockResolvedValue(Response.json({ error: { mensaje: "La contraseña es muy corta." } }, { status: 400 }));
    const accion = accionDe(await CrearCuenta({ searchParams: Promise.resolve({ plan: "pago" }) }));
    await expect(accion(datos({ nombre: "Ana Pérez", correo: "Ana@Ejemplo.cl", clave: "secreta-123", terminos: "si", plan: "pago" }))).rejects.toThrow(
      /^REDIRECT:\/registro\?plan=pago$/, // el mensaje va en la cookie del aviso (tercera vuelta, #6)
    );
    expect(galletas.get("abasto_registro")).not.toContain("secreta-123");
    const pagina = await html(await CrearCuenta({ searchParams: Promise.resolve({ plan: "pago" }) }));
    expect(pagina).toContain('value="Ana Pérez"');
    expect(pagina).toContain('value="ana@ejemplo.cl"');
    expect(pagina).not.toContain("secreta-123");
    expect(pagina).toContain("La contraseña es muy corta.");
  });

  it("sin error ni «Corregir mi correo», el formulario parte vacío (computador compartido)", async () => {
    galletas.set("abasto_registro", JSON.stringify({ nombre: "Otra", correo: "otra@ejemplo.cl" }));
    const pagina = await html(await CrearCuenta(sinBusqueda));
    expect(pagina).not.toContain("otra@ejemplo.cl");
    // Cuarta vuelta (T50): `?corregir=1` en la dirección ya no lo muestra; solo el aviso que deja «Corregir mi correo».
    expect(await html(await CrearCuenta({ searchParams: Promise.resolve({ corregir: "1" } as never) }))).not.toContain("otra@ejemplo.cl");
    galletas.set("abasto_aviso", encodeURIComponent(JSON.stringify({ ruta: "/registro", corregir: "1" })));
    expect(await html(await CrearCuenta(sinBusqueda))).toContain('value="otra@ejemplo.cl"');
  });

  it("el correo sale con el enlace que deja a la persona dentro", async () => {
    const accion = accionDe(await CrearCuenta(sinBusqueda));
    await expect(accion(datos({ nombre: "Ana", correo: "ana@ejemplo.cl", clave: "x", terminos: "si" }))).rejects.toThrow("REDIRECT:/verificar-correo");
    expect(llamarAuth.mock.calls[0]![1].cuerpo.callbackURL).toBe("/entrar/continuar?verificado=1");
    expect(galletas.get("abasto_correo_pendiente")).toBe("ana@ejemplo.cl");
  });
});

it("/entrar?verificado=1 (enlace abierto en otro navegador) dice que el correo quedó confirmado", async () => {
  const pagina = (await import("react-dom/server")).renderToStaticMarkup((await Entrar({ searchParams: Promise.resolve({ verificado: "1" }) })) as ReactElement);
  expect(pagina).toContain("Tu correo quedó confirmado. Ya puedes entrar.");
});
