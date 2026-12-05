import { beforeEach, describe, expect, it, vi } from "vitest";

const getSession = vi.fn();
const llamarAuth = vi.fn();
const copiar = vi.hoisted(() => vi.fn());
const capturar = vi.hoisted(() => vi.fn());
vi.mock("@sentry/nextjs", () => ({ captureException: capturar }));
vi.mock("next/headers", () => ({ headers: async () => new Headers(), cookies: async () => new Map() }));
vi.mock("./auth/servidor", () => ({
  obtenerAuth: () => ({ auth: { api: { getSession, getToken: async () => ({ token: "t" }) } }, config: { urlApi: "http://api.test", urlWeb: "http://web.test" } }),
}));
vi.mock("./auth/manejador", () => ({ llamarAuth: (...a: unknown[]) => llamarAuth(...a), copiarCookies: copiar }));

import { destinoTrasEntrar, seguirTrasEntrar } from "./entrada";
import { COOKIE_INVITACION, invitacionDeLaPersona } from "./invitacion";
import { COOKIE_PLAN_INTERES } from "./planes";
import { planDeInteres, valorPlanInteres } from "./plan_interes";
import { COOKIE_VOLVER } from "./volver_a";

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
  copiar.mockReset();
  consultas.mockReset();
  getSession.mockReset().mockResolvedValue({ user: ANA });
  llamarAuth.mockReset().mockResolvedValue({ ok: true, headers: new Headers() });
  onboarding = "completado";
  sesionApi = { usuario: { es_super_admin: false, correo: "ana@ejemplo.cl" }, empresas: [], empresa_sugerida_id: null, terminos_pendientes: false };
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
    ["con empresa", [EMPRESA], "/inicio"],
    ["sin empresa", [], "/crear-empresa"],
  ])("de otra persona, %s: se ignora, se olvida y lo avisa una vez, sin nombrar a nadie", async (_, empresas, ruta) => {
    galletas.set(COOKIE_INVITACION, "tok");
    consulta = async () => Response.json({ correo: "otra@ejemplo.cl", empresa_nombre: "Invitante" });
    sesionApi.empresas = empresas;
    expect(await destino()).toBe(`${ruta}?aviso=invitacion_otro_correo`);
    expect(galletas.has(COOKIE_INVITACION)).toBe(false);
    expect(await destino()).toBe(ruta); // al entrar de nuevo ya no hay nada que avisar
  });

  it.each([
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

  it("si la consulta falla y no tiene empresa, /crear-empresa no la repite: ofrece reintentar", async () => {
    galletas.set(COOKIE_INVITACION, "tok");
    consulta = async () => new Response("", { status: 503 });
    expect(await destino()).toBe("/crear-empresa?invitacion=sin_revisar");
    expect(consultas).toHaveBeenCalledTimes(1);
  });

  it("la consulta espera a lo más 3 s", async () => {
    const plazo = vi.spyOn(AbortSignal, "timeout");
    galletas.set(COOKIE_INVITACION, "tok");
    await destino();
    expect(plazo).toHaveBeenCalledWith(3000);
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
    sesionApi.usuario = { es_super_admin: true, correo: "ana@ejemplo.cl" };
    expect(await destino()).toBe("/plataforma");
    expect(consultas).not.toHaveBeenCalled();
  });

  it("los términos pendientes van antes que la invitación", async () => {
    galletas.set(COOKIE_INVITACION, "tok");
    sesionApi.terminos_pendientes = true;
    expect(await seguirTrasEntrar("c=1", new Headers(), frasco)).toBe("/aceptar-terminos");
    expect(consultas).not.toHaveBeenCalled();
    expect(galletas.get(COOKIE_INVITACION)).toBe("tok"); // se decide después de aceptar
  });

  it.each([
    ["con contraseña", destinoTrasEntrar],
    ["con un proveedor", seguirTrasEntrar],
  ])("recién entrado %s y con términos pendientes, abre la empresa sugerida: puede exportar o cancelar un borrado sin aceptar", async (_, entrar) => {
    Object.assign(sesionApi, { terminos_pendientes: true, empresa_activa: null, empresa_sugerida_id: "e1", empresas: [EMPRESA] });
    expect(await entrar("c=1", new Headers(), frasco)).toBe("/aceptar-terminos");
    expect(llamarAuth).toHaveBeenCalledTimes(1);
    expect(llamarAuth.mock.calls[0]![0]).toBe("/organization/set-active");
    expect(llamarAuth.mock.calls[0]![1].cuerpo).toEqual({ organizationId: "e1" });
    expect(llamarAuth.mock.calls[0]![1].cabeceras.get("cookie")).toBe("c=1");
    expect(copiar).toHaveBeenCalledTimes(1);
  });

  it("con términos pendientes no cambia la empresa ya abierta, ni abre ninguna para el super-admin o quien no tiene", async () => {
    Object.assign(sesionApi, { terminos_pendientes: true, empresa_activa: { id: "e9" }, empresa_sugerida_id: null, empresas: [EMPRESA] });
    expect(await destino()).toBe("/aceptar-terminos");
    Object.assign(sesionApi, { empresa_activa: null, empresas: [] });
    expect(await destino()).toBe("/aceptar-terminos");
    Object.assign(sesionApi, { usuario: { es_super_admin: true, correo: ANA.email }, empresas: [EMPRESA] });
    expect(await destino()).toBe("/aceptar-terminos");
    expect(llamarAuth).not.toHaveBeenCalled();
  });

  it("si no se puede abrir la empresa, igual llega a aceptar los términos", async () => {
    Object.assign(sesionApi, { terminos_pendientes: true, empresas: [EMPRESA] });
    llamarAuth.mockResolvedValueOnce({ ok: false, headers: new Headers() }).mockRejectedValueOnce(new Error("base"));
    expect(await destino()).toBe("/aceptar-terminos");
    expect(await destino()).toBe("/aceptar-terminos");
  });

  it("las esperas encadenadas gastan un solo plazo, menor que los 60 s de la función", async () => {
    vi.useFakeTimers();
    const plazo = vi.spyOn(AbortSignal, "timeout");
    const despierta = Date.now() + 48_000;
    galletas.set(COOKIE_INVITACION, "tok");
    sesionApi.empresas = [EMPRESA];
    vi.stubGlobal("fetch", async (url: string) => {
      if (url.endsWith("/invitaciones/consultar")) return new Response("", { status: 503 });
      if (url.endsWith("/sesion") && Date.now() < despierta) vi.setSystemTime(despierta);
      return Response.json(url.endsWith("/onboarding") ? { estado: onboarding } : sesionApi);
    });
    expect(await seguirTrasEntrar("c=1", new Headers(), frasco)).toBe("/inicio");
    vi.useRealTimers();
    expect(plazo.mock.calls.map(([ms]) => ms)).toEqual([50_000, 2000, 2000]);
    plazo.mockRestore();
  });

  it("con la API sin responder lleva a entrar de nuevo, con el plazo puesto, y sin el onboarding entra igual", async () => {
    const plazos: boolean[] = [];
    vi.stubGlobal("fetch", async (_u: string, init?: RequestInit) => {
      plazos.push(init?.signal instanceof AbortSignal);
      throw new DOMException("plazo", "TimeoutError");
    });
    expect(await destino()).toBe("/entrar?error=sesion");
    expect(plazos).toEqual([true]);
    sesionApi.empresas = [EMPRESA];
    vi.stubGlobal("fetch", async (url: string) => {
      if (url.endsWith("/onboarding")) throw new DOMException("plazo", "TimeoutError");
      return Response.json(sesionApi);
    });
    expect(await destino()).toBe("/inicio");
  });

  it("quien ya tiene una empresa abierta vuelve a ella, no a la primera de su lista", async () => {
    Object.assign(sesionApi, { empresa_activa: { id: "e9" }, empresas: [EMPRESA] });
    expect(await destino()).toBe("/inicio");
    expect(llamarAuth.mock.calls[0]![1].cuerpo).toEqual({ organizationId: "e9" });
  });

  it("sin invitación recordada no se consulta nada", async () => {
    expect(await destino()).toBe("/crear-empresa");
    expect(consultas).not.toHaveBeenCalled();
  });
});

describe("el plan elegido en la portada es de quien se registró con él", () => {
  it.each([
    ["la misma persona lo conserva", valorPlanInteres("pago", " Ana@Ejemplo.cl "), true],
    ["otra persona que entra en el mismo navegador lo borra", valorPlanInteres("pago", "otra@ejemplo.cl"), false],
    ["uno sin dueño se borra", "pago", false],
  ])("%s", async (_, valor, queda) => {
    galletas.set(COOKIE_PLAN_INTERES, valor);
    await destino();
    expect(galletas.has(COOKIE_PLAN_INTERES)).toBe(queda);
  });

  it("la galleta no trae el correo, y un plan desconocido no vale", () => {
    expect(valorPlanInteres("pago", "ana@ejemplo.cl")).not.toContain("ana");
    expect(planDeInteres(valorPlanInteres("pago", "ana@ejemplo.cl"), "ana@ejemplo.cl")).toBe("pago");
    expect(planDeInteres(valorPlanInteres("pago", "ana@ejemplo.cl").replace("pago", "otro"), "ana@ejemplo.cl")).toBeNull();
    expect(planDeInteres(undefined, "ana@ejemplo.cl")).toBeNull();
  });
});

describe("invitacionDeLaPersona", () => {
  it("al entrar espera la consulta 3 segundos y no la repite", async () => {
    const plazo = vi.spyOn(AbortSignal, "timeout");
    let veces = 0;
    consulta = async () => {
      veces += 1;
      return new Response("", { status: 503 });
    };
    expect((await invitacionDeLaPersona("tok", { correo: ANA.email, correoVerificado: true })).tipo).toBe("sin_respuesta");
    expect(plazo).toHaveBeenCalledWith(3000);
    expect(veces).toBe(1);
    plazo.mockRestore();
  });

  it("una respuesta sin correo no confirma nada: se trata como falla pasajera", async () => {
    consulta = async () => Response.json({});
    expect((await invitacionDeLaPersona("tok", { correo: ANA.email, correoVerificado: true })).tipo).toBe("sin_respuesta");
  });
});


describe("destino tras entrar, con un enlace del correo recordado", () => {
  const TOKEN = "t".repeat(40);

  it.each(["aprobar", "ahora-no", "ajustar"])("después de entrar vuelve al enlace /%s/<token> y se olvida", async (ruta) => {
    sesionApi.empresas = [EMPRESA];
    galletas.set(COOKIE_VOLVER, `/${ruta}/${TOKEN}`);
    expect(await destino()).toBe(`/${ruta}/${TOKEN}`);
    expect(galletas.has(COOKIE_VOLVER)).toBe(false);
    expect(await destino()).toBe("/inicio");
  });

  it.each(["//malo.example/aprobar/" + "t".repeat(40), "https://malo.example/aprobar/" + "t".repeat(40), "/inicio", "/aprobar/../x", "/aprobar/corto"])(
    "una ruta que no es de un enlace (%s) no es adonde vuelve: va a /inicio",
    async (ruta) => {
      sesionApi.empresas = [EMPRESA];
      galletas.set(COOKIE_VOLVER, ruta);
      expect(await destino()).toBe("/inicio");
    },
  );

  it("con términos pendientes primero acepta los términos y el enlace espera", async () => {
    sesionApi.empresas = [EMPRESA];
    sesionApi.terminos_pendientes = true;
    galletas.set(COOKIE_VOLVER, `/aprobar/${TOKEN}`);
    expect(await destino()).toBe("/aceptar-terminos");
    expect(galletas.has(COOKIE_VOLVER)).toBe(true);
  });
});
