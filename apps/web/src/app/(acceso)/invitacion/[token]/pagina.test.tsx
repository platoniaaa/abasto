import { Children, isValidElement, type ReactElement, type ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const sesionActual = vi.fn();
const llamarApi = vi.fn();
vi.mock("@sentry/nextjs", () => ({ captureException: vi.fn() }));
const galletas = new Map<string, string>();
vi.mock("next/navigation", () => ({
  redirect: (ruta: string) => {
    throw new Error(`REDIRECT:${ruta}`);
  },
}));
vi.mock("next/headers", () => ({
  headers: async () => new Headers(),
  cookies: async () => ({
    get: (n: string) => (galletas.has(n) ? { value: galletas.get(n) } : undefined),
    set: (n: string, v: string) => galletas.set(n, v),
    delete: (n: string) => galletas.delete(n),
  }),
}));
vi.mock("../../../../lib/auth/sesion", () => ({ sesionActual: () => sesionActual() }));
vi.mock("../../../../lib/auth/servidor", () => ({ obtenerAuth: () => ({ config: { urlApi: "http://api.test" } }) }));
vi.mock("../../../../lib/auth/manejador", () => ({ llamarAuth: async () => ({ ok: true }), copiarCookies: vi.fn() }));
vi.mock("../../../../lib/api", () => ({ llamarApi: (...a: unknown[]) => llamarApi(...a) }));

import { seguirSinUnirme } from "../acciones";
import { PLAZO_PAGINA_MS } from "../../../../lib/invitacion";
import Cargando from "./loading";
import Invitacion, { maxDuration } from "./page";

const ANA = { correo: "ana@ejemplo.cl", correoVerificado: true };
const INVITACION = { correo: "Ana@ejemplo.cl", rol: "comprador", empresa_nombre: "Empresa Invitante", invitada_por_nombre: "Pedro Dueño", vence_en: "2026-12-30T00:00:00Z" };
const consulta = vi.fn();
const pagina = () => Invitacion({ params: Promise.resolve({ token: "tok" }) });
const html = async () => renderToStaticMarkup(await pagina());
const avisoDe = (ruta: string, error: string) => galletas.set("abasto_aviso", encodeURIComponent(JSON.stringify({ ruta, error })));

afterEach(() => {
  vi.useRealTimers();
});

beforeEach(() => {
  galletas.clear();
  sesionActual.mockReset().mockResolvedValue(ANA);
  llamarApi.mockReset();
  consulta.mockReset().mockImplementation(async () => Response.json(INVITACION));
  vi.stubGlobal("fetch", consulta);
});

/** Nada de la invitación puede verse desde otra cuenta. */
function sinDatosAjenos(texto: string) {
  for (const dato of ["Empresa Invitante", "Pedro Dueño", "ana@ejemplo.cl", "Comprador"]) expect(texto.toLowerCase()).not.toContain(dato.toLowerCase());
}

describe("/invitacion/[token]", () => {
  it("a quien corresponde le ofrece unirse o seguir sin unirse", async () => {
    const t = await html();
    expect(t).toContain("Unirme a Empresa Invitante");
    expect(t).toContain("Ahora no, seguir sin unirme");
  });

  it("desde otra cuenta: mensaje neutro, sin datos de la invitación ni del error, y con las dos salidas", async () => {
    sesionActual.mockResolvedValue({ correo: "otra@ejemplo.cl", correoVerificado: true });
    avisoDe("/invitacion/tok", "La invitación es para ana@ejemplo.cl");
    const t = await html();
    sinDatosAjenos(t);
    expect(t).toContain("Esta invitación no es para esta cuenta");
    expect(t).toContain("Seguir con mi cuenta");
    expect(t).toContain("Salir o entrar con otra cuenta");
    expect(t).not.toContain("Unirme a");
  });

  it("el mismo correo sin verificar tampoco ve la invitación", async () => {
    sesionActual.mockResolvedValue({ ...ANA, correoVerificado: false });
    const t = await html();
    expect(t).toContain("Esta invitación no es para esta cuenta");
    expect(t).not.toContain("Empresa Invitante");
    expect(t).not.toContain("Pedro Dueño");
  });

  it("una invitación que no sirve: con sesión puede seguir; sin sesión, entrar", async () => {
    consulta.mockImplementation(async () => Response.json({ error: { codigo: "INVITACION_NO_VIGENTE", mensaje: "Ya no está vigente." } }, { status: 409 }));
    expect(await html()).toContain("Seguir con mi cuenta");
    sesionActual.mockResolvedValue(null);
    const t = await html();
    expect(t).toContain("Ya no está vigente.");
    expect(t).toContain("Ir a entrar");
    expect(t).not.toContain("Seguir con mi cuenta");
  });

  it("espera a que la API despierte: reintenta sola las fallas pasajeras", async () => {
    vi.useFakeTimers();
    consulta
      .mockRejectedValueOnce(new TypeError("fetch failed"))
      .mockResolvedValueOnce(new Response("despertando", { status: 503 }))
      .mockImplementation(async () => Response.json(INVITACION));
    const espera = html();
    await vi.advanceTimersByTimeAsync(20_000);
    expect(await espera).toContain("Unirme a Empresa Invitante");
    expect(consulta).toHaveBeenCalledTimes(3);
  });

  it("la espera cabe en el plazo de la función, y muestra un mensaje amable mientras tanto", async () => {
    expect(maxDuration).toBe(60);
    expect(PLAZO_PAGINA_MS).toBeGreaterThanOrEqual(45_000);
    expect(PLAZO_PAGINA_MS).toBeLessThan(maxDuration * 1000 - 5_000);
    const t = renderToStaticMarkup(<Cargando />);
    expect(t).toContain("Estamos abriendo tu invitación");
    expect(t).toContain("hasta un minuto");
    expect(t).toContain('role="status"');
  });

  it("lo que no es pasajero responde al tiro, sin esperar", async () => {
    consulta.mockImplementation(async () => Response.json({ error: { mensaje: "Ya no está vigente." } }, { status: 409 }));
    await html();
    expect(consulta).toHaveBeenCalledTimes(1);
  });

  it("si la consulta falla: reintentar, y con sesión también seguir", async () => {
    vi.useFakeTimers();
    consulta.mockRejectedValue(new TypeError("fetch failed"));
    const espera = html();
    await vi.advanceTimersByTimeAsync(PLAZO_PAGINA_MS + 1000);
    const t = await espera;
    expect(t).toContain("No pudimos revisar tu invitación");
    expect(t).toContain("Reintentar");
    expect(t).toContain("Seguir con mi cuenta");
  });

  it("sin sesión muestra la invitación y ofrece crear cuenta o entrar", async () => {
    sesionActual.mockResolvedValue(null);
    const t = await html();
    expect(t).toContain("Crear mi cuenta");
    expect(t).toContain("Ya tengo cuenta: entrar");
  });

  it("unirse con otra cuenta no pone el correo invitado en la dirección", async () => {
    const buscar = (n: ReactNode): ReactElement | undefined => {
      for (const hijo of Children.toArray(n)) {
        if (!isValidElement<{ children?: ReactNode }>(hijo)) continue;
        if (hijo.type === "form") return hijo;
        const dentro = buscar(hijo.props.children);
        if (dentro) return dentro;
      }
      return undefined;
    };
    const accion = (buscar(await pagina())!.props as { action: () => Promise<void> }).action;
    llamarApi.mockResolvedValue({ ok: false, estado: 403, error: { codigo: "CORREO_NO_COINCIDE", mensaje: "La invitación es para ana@ejemplo.cl" } });
    await expect(accion()).rejects.toThrow(/^REDIRECT:\/invitacion\/tok$/);
  });

  it("tercera vuelta (#6): el error de unirse vuelve por la cookie del aviso y un ?error= de un enlace no se muestra", async () => {
    const buscar = (n: ReactNode): ReactElement | undefined => {
      for (const hijo of Children.toArray(n)) {
        if (!isValidElement<{ children?: ReactNode }>(hijo)) continue;
        if (hijo.type === "form") return hijo;
        const dentro = buscar(hijo.props.children);
        if (dentro) return dentro;
      }
      return undefined;
    };
    const accion = (buscar(await pagina())!.props as { action: () => Promise<void> }).action;
    llamarApi.mockResolvedValue({ ok: false, estado: 409, error: { codigo: "INVITACION_NO_VIGENTE", mensaje: "Esta invitación ya no está vigente." } });
    await expect(accion()).rejects.toThrow(/^REDIRECT:\/invitacion\/tok$/);
    expect(await html()).toContain("Esta invitación ya no está vigente.");
    avisoDe("/invitacion/otro", "Tu cuenta fue bloqueada, llama al 600");
    expect(await html()).not.toContain("bloqueada");
  });

  it("seguir sin unirse olvida el enlace y sigue por la pantalla que le toca", async () => {
    galletas.set("abasto_invitacion", "tok");
    await expect(seguirSinUnirme()).rejects.toThrow("REDIRECT:/crear-empresa");
    expect(galletas.size).toBe(0);
  });
});
