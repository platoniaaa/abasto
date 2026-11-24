import { beforeEach, describe, expect, it, vi } from "vitest";

const getSession = vi.fn();
const llamarAuth = vi.fn();
const capturar = vi.hoisted(() => vi.fn());
vi.mock("@sentry/nextjs", () => ({ captureException: capturar }));
vi.mock("next/headers", () => ({ headers: async () => new Headers(), cookies: async () => new Map() }));
vi.mock("./auth/servidor", () => ({
  obtenerAuth: () => ({ auth: { api: { getSession, getToken: async () => ({ token: "t" }) } }, config: { urlApi: "http://api.test", urlWeb: "http://web.test" } }),
}));
vi.mock("./auth/manejador", () => ({ llamarAuth: (...a: unknown[]) => llamarAuth(...a), copiarCookies: vi.fn() }));

import { destinoTrasEntrar, seguirTrasEntrar } from "./entrada";
import { COOKIE_INVITACION, invitacionDeLaPersona } from "./invitacion";

const ANA = { email: "ana@ejemplo.cl", emailVerified: true, role: null as string | null };
const EMPRESA = { empresa_id: "e1", nombre_fantasia: "Los Aromos" };
let sesionApi: Record<string, unknown>;
let consulta: () => Promise<Response>;
let onboarding = "completado";
const galletas = new Map<string, string>();
const frasco = {
  get: (n: string) => (galletas.has(n) ? { value: galletas.get(n)! } : undefined),
  set: vi.fn(),
  delete: (n: string) => void galletas.delete(n),
};
const consultas = vi.fn();

beforeEach(() => {
  galletas.clear();
  consultas.mockReset();
  getSession.mockReset().mockResolvedValue({ user: ANA });
  llamarAuth.mockReset().mockResolvedValue({ ok: true, headers: new Headers() });
  onboarding = "completado";
  sesionApi = { usuario: { es_super_admin: false }, empresas: [], empresa_sugerida_id: null, terminos_pendientes: false };
  consulta = async () => Response.json({ correo: "Ana@ejemplo.cl", empresa_nombre: "Invitante" });
  vi.stubGlobal("fetch", async (url: string) => {
    if (url.endsWith("/invitaciones/consultar")) {
      consultas();
      return consulta();
    }
    return Response.json(url.endsWith("/onboarding") ? { estado: onboarding } : sesionApi);
  });
});

const destino = () => destinoTrasEntrar("c=1", new Headers(), frasco);

describe("destino tras entrar, con una invitación recordada en el navegador", () => {
  it("vigente y para el correo verificado de la persona: va directo a ella", async () => {
    galletas.set(COOKIE_INVITACION, "tok");
    expect(await destino()).toBe("/invitacion/tok");
    expect(galletas.has(COOKIE_INVITACION)).toBe(true);
  });

  it.each([
    ["de otra persona", "tok", ANA, async () => Response.json({ correo: "otra@ejemplo.cl" })],
    ["vencida", "tok", ANA, async () => Response.json({ error: { codigo: "INVITACION_NO_VIGENTE", mensaje: "x" } }, { status: 409 })],
    ["con el correo sin verificar", "tok", { ...ANA, emailVerified: false }, async () => Response.json({ correo: ANA.email })],
    ["con forma inválida", "../x", ANA, async () => Response.json({ correo: ANA.email })],
  ])("%s: se ignora, se olvida y quien tiene empresa llega a /inicio", async (_, token, usuario, respuesta) => {
    galletas.set(COOKIE_INVITACION, token);
    getSession.mockResolvedValue({ user: usuario });
    consulta = respuesta;
    sesionApi.empresas = [EMPRESA];
    expect(await destino()).toBe("/inicio");
    expect(galletas.has(COOKIE_INVITACION)).toBe(false);
  });

  it("ajena y sin empresa: registra la suya", async () => {
    galletas.set(COOKIE_INVITACION, "tok");
    consulta = async () => Response.json({ correo: "otra@ejemplo.cl" });
    expect(await destino()).toBe("/crear-empresa");
  });

  it.each([
    ["sin conexión", () => Promise.reject(new TypeError("fetch failed"))],
    ["con un 503", async () => new Response("", { status: 503 })],
    ["con un 429", async () => new Response("", { status: 429 })],
  ])("si la consulta falla %s no desvía a quien tiene empresa, y la invitación se conserva", async (_, respuesta) => {
    galletas.set(COOKIE_INVITACION, "tok");
    consulta = respuesta;
    sesionApi.empresas = [EMPRESA];
    expect(await destino()).toBe("/inicio");
    expect(galletas.has(COOKIE_INVITACION)).toBe(true);
  });

  it("una consulta sin conexión llega al monitoreo", async () => {
    galletas.set(COOKIE_INVITACION, "tok");
    const falla = new TypeError("fetch failed");
    consulta = () => Promise.reject(falla);
    capturar.mockReset();
    await destino();
    expect(capturar).toHaveBeenCalledWith(falla, expect.anything());
  });

  it("el super-admin va al panel sin consultar nada", async () => {
    galletas.set(COOKIE_INVITACION, "tok");
    sesionApi.usuario = { es_super_admin: true };
    expect(await destino()).toBe("/plataforma");
    expect(consultas).not.toHaveBeenCalled();
  });

  it("los términos pendientes van antes que la invitación", async () => {
    galletas.set(COOKIE_INVITACION, "tok");
    sesionApi.terminos_pendientes = true;
    expect(await seguirTrasEntrar("c=1", new Headers(), frasco)).toBe("/aceptar-terminos");
  });

  it("sin invitación recordada no se consulta nada", async () => {
    expect(await destino()).toBe("/crear-empresa");
    expect(consultas).not.toHaveBeenCalled();
  });
});

describe("invitacionDeLaPersona", () => {
  it("una respuesta sin correo no confirma nada: se trata como falla pasajera", async () => {
    consulta = async () => Response.json({});
    expect((await invitacionDeLaPersona("tok", { correo: ANA.email, correoVerificado: true })).tipo).toBe("sin_respuesta");
  });
});
