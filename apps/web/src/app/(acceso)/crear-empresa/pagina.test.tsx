import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const sesionActual = vi.fn();
const llamarApi = vi.fn();
const llamarAuth = vi.fn();
const copiarCookies = vi.fn();
const llamarApiConCookie = vi.fn();
const galletas = new Map<string, string>();
const frasco = { get: (n: string) => (galletas.has(n) ? { value: galletas.get(n) } : undefined), delete: (n: string) => galletas.delete(n) };
vi.mock("next/navigation", () => ({
  redirect: (ruta: string) => {
    throw new Error(`REDIRECT:${ruta}`);
  },
  unstable_rethrow: (error: unknown) => {
    if (error instanceof Error && error.message.startsWith("REDIRECT:")) throw error;
  },
}));
vi.mock("next/headers", () => ({
  headers: async () => new Headers(),
  cookies: async () => frasco,
}));
vi.mock("../../../lib/auth/sesion", () => ({ sesionActual: () => sesionActual() }));
vi.mock("../../../lib/auth/servidor", () => ({ obtenerAuth: () => ({ config: { urlApi: "http://api.test" } }) }));
vi.mock("../../../lib/auth/manejador", () => ({ llamarAuth: (...a: unknown[]) => llamarAuth(...a), copiarCookies: (...a: unknown[]) => copiarCookies(...a) }));
vi.mock("../../../lib/api", () => ({ llamarApi: (...a: unknown[]) => llamarApi(...a), PLAZO_PUBLICO_MS: 2000, llamarApiPublica: async () => ({ prueba_dias: 45 }) }));

vi.mock("../../../lib/entrada", async (original) => ({
  ...(await original<typeof import("../../../lib/entrada")>()),
  llamarApiConCookie: (...a: unknown[]) => llamarApiConCookie(...a),
}));

import { valorPlanInteres } from "../../../lib/plan_interes";
import { registrar } from "./acciones";
import CrearEmpresa from "./page";

const CLAVE = "11111111-2222-4333-8444-555555555555";
const ANA = { correo: "ana@ejemplo.cl", nombre: "Ana", correoVerificado: true, empresaActivaId: null, esSuperAdmin: false };
const EMPRESA = { empresa_id: "e1", nombre_fantasia: "Los Aromos" };
const sesionApi = (cambios = {}) => ({ ok: true, datos: { usuario: { nombre: "Ana", correo: ANA.correo }, empresas: [], terminos_pendientes: false, ...cambios } });
const consulta = vi.fn();
const capturar = vi.hoisted(() => vi.fn());
vi.mock("@sentry/nextjs", () => ({ captureException: capturar }));
const pagina = (busqueda: { aviso?: string; invitacion?: string } = {}) => CrearEmpresa({ searchParams: Promise.resolve(busqueda) });
const PREVIO = { error: null, empresa: "", desde: null, clave: CLAVE } as const;

function formulario(empresa: string, clave: string = CLAVE, intento = "0") {
  const datos = new FormData();
  datos.set("empresa", empresa);
  datos.set("clave", clave);
  datos.set("intento", intento);
  datos.set("desde", "chat");
  return datos;
}

beforeEach(() => {
  galletas.clear();
  capturar.mockReset();
  copiarCookies.mockReset();
  llamarApiConCookie.mockReset().mockRejectedValue(new TypeError("fetch failed"));
  sesionActual.mockReset().mockResolvedValue(ANA);
  llamarApi.mockReset().mockResolvedValue(sesionApi());
  llamarAuth.mockReset().mockResolvedValue({ ok: true, headers: new Headers() });
  consulta.mockReset().mockResolvedValue(Response.json({ correo: "Ana@ejemplo.cl", empresa_nombre: "Empresa Ajena" }));
  vi.stubGlobal("fetch", consulta);
});

describe("/crear-empresa", () => {
  it("quien no tiene empresa conversa, con los días de prueba de la configuración y la salida a otra cuenta", async () => {
    const html = renderToStaticMarkup(await pagina());
    expect(html).toContain("¡Hola, Ana!");
    expect(html).toContain("45 días gratis, sin tarjeta");
    expect(html).toContain("Salir o entrar con otra cuenta");
    expect(consulta).not.toHaveBeenCalled();
  });

  it.each([
    ["sin sesión", null, sesionApi(), "/entrar"],
    ["el super-admin", { ...ANA, esSuperAdmin: true }, sesionApi(), "/plataforma"],
    ["con empresa abierta", { ...ANA, empresaActivaId: "e1" }, sesionApi(), "/inicio"],
    ["con empresa sin abrir", ANA, sesionApi({ empresas: [EMPRESA] }), "/entrar/continuar"],
    ["con términos pendientes", ANA, sesionApi({ terminos_pendientes: true }), "/aceptar-terminos"],
  ])("%s va a su pantalla", async (_, sesion, api, destino) => {
    sesionActual.mockResolvedValue(sesion);
    llamarApi.mockResolvedValue(api);
    await expect(pagina()).rejects.toThrow(`REDIRECT:${destino}`);
  });

  it("quien abrió su invitación va directo a ella", async () => {
    galletas.set("abasto_invitacion", "token-sintetico");
    await expect(pagina()).rejects.toThrow("REDIRECT:/invitacion/token-sintetico");
  });

  it.each([
    ["de otro correo", ANA, () => Response.json({ correo: "otra@ejemplo.cl", empresa_nombre: "Empresa Ajena" })],
    ["con el correo sin verificar", { ...ANA, correoVerificado: false }, () => Response.json({ correo: ANA.correo, empresa_nombre: "Empresa Ajena" })],
    ["que ya no sirve", ANA, () => new Response("{}", { status: 404 })],
  ])("una invitación %s no desvía ni muestra la empresa", async (_, sesion, respuesta) => {
    galletas.set("abasto_invitacion", "token-sintetico");
    sesionActual.mockResolvedValue(sesion);
    consulta.mockImplementation(async () => respuesta());
    expect(renderToStaticMarkup(await pagina())).not.toContain("Empresa Ajena");
  });
});

describe("/crear-empresa tras entrar", () => {
  it("con empresa abierta va a Inicio aunque haya una invitación recordada, sin consultarla", async () => {
    galletas.set("abasto_invitacion", "token-sintetico");
    sesionActual.mockResolvedValue({ ...ANA, empresaActivaId: "e1" });
    await expect(pagina()).rejects.toThrow("REDIRECT:/inicio");
    expect(consulta).not.toHaveBeenCalled();
  });

  it("si la API no responde a tiempo ofrece reintentar, sin ofrecer crear una empresa", async () => {
    llamarApi.mockRejectedValue(new DOMException("plazo", "TimeoutError"));
    const html = renderToStaticMarkup(await pagina());
    expect(html).toContain("Abasto está tardando en responder");
    expect(html).toContain('href="/crear-empresa"');
    expect(html).not.toContain("Registrar mi empresa");
  });

  it("avisa que la invitación abierta era para otro correo, sin decir de quién", async () => {
    const html = renderToStaticMarkup(await pagina({ aviso: "invitacion_otro_correo" }));
    expect(html).toContain("La invitación que abriste es para otro correo");
    expect(renderToStaticMarkup(await pagina({ aviso: "<b>otro</b>" }))).not.toContain("otro correo");
  });

  it("si la invitación no se pudo revisar al entrar no repite la espera", async () => {
    galletas.set("abasto_invitacion", "token-sintetico");
    const html = renderToStaticMarkup(await pagina({ invitacion: "sin_revisar" }));
    expect(html).toContain("No pudimos revisar tu invitación");
    expect(consulta).not.toHaveBeenCalled();
  });

  it("sin invitación recordada, ese parámetro no hace nada", async () => {
    expect(renderToStaticMarkup(await pagina({ invitacion: "sin_revisar" }))).toContain("Registrar mi empresa");
  });

  it("el plan que eligió otra persona no se muestra ni se pide", async () => {
    galletas.set("abasto_plan_interes", valorPlanInteres("pago", "otra@ejemplo.cl"));
    expect(renderToStaticMarkup(await pagina())).not.toContain("te dejamos pedido");
    llamarApi.mockImplementation(async (ruta: string) => (ruta === "/api/v1/registro" ? { ok: true, datos: { id: "e1" } } : sesionApi()));
    await expect(registrar(PREVIO, formulario("Los Aromos"))).rejects.toThrow("REDIRECT:/arranque");
    expect(capturar).not.toHaveBeenCalled(); // no llegó a pedir el plan
    galletas.set("abasto_plan_interes", valorPlanInteres("pago", ANA.correo));
    expect(renderToStaticMarkup(await pagina())).toContain("te dejamos pedido el plan Premium");
  });
});

describe("/crear-empresa con la invitación sin revisar", () => {
  it.each([
    ["sin conexión", () => Promise.reject(new TypeError("fetch failed"))],
    ["con un 503", async () => new Response("", { status: 503 })],
  ])("%s no ofrece crear: deja reintentar o seguir sin ella, y salir", async (_, respuesta) => {
    galletas.set("abasto_invitacion", "token-sintetico");
    consulta.mockImplementation(respuesta);
    const html = renderToStaticMarkup(await pagina());
    expect(html).toContain("No pudimos revisar tu invitación");
    expect(html).toContain("Reintentar");
    expect(html).toContain("Seguir sin la invitación");
    expect(html).toContain("Salir o entrar con otra cuenta");
    expect(html).not.toContain("Crear empresa");
    expect(html).not.toContain("Registrar mi empresa");
  });
});

describe("registrar", () => {
  const conRegistro = (registro: unknown) =>
    llamarApi.mockImplementation(async (ruta: string) => (ruta === "/api/v1/registro" ? registro : sesionApi()));

  const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;
  const clavesEnviadas = () => llamarApi.mock.calls.filter((c) => c[0] === "/api/v1/registro").map((c) => (c[1] as { idempotencia: string }).idempotencia);

  it("la clave es una por intento de nombre: igual al reintentar, otra si cambia el nombre o se corrige", async () => {
    conRegistro({ ok: false, estado: 503, error: { codigo: "ERROR_INTERNO", mensaje: "x" } });
    await registrar(PREVIO, formulario("Los Aromos"));
    await registrar(PREVIO, formulario(" Los Aromos "));
    await registrar(PREVIO, formulario("Los Alerces"));
    await registrar(PREVIO, formulario("Los Aromos", CLAVE, "1"));
    const [primera, reintento, otroNombre, corregida] = clavesEnviadas();
    expect(reintento).toBe(primera);
    expect(new Set([primera, otroNombre, corregida]).size).toBe(3);
    for (const c of clavesEnviadas()) expect(c).toMatch(UUID);
  });

  it("una clave inventada en el formulario no llega a la API", async () => {
    conRegistro({ ok: false, estado: 503, error: { codigo: "ERROR_INTERNO", mensaje: "x" } });
    await registrar(PREVIO, formulario("Los Aromos", "no-es-uuid"));
    expect(clavesEnviadas()[0]).toMatch(UUID);
  });

  it("un 409 en curso conserva la clave: el reintento recibe la empresa del primer envío", async () => {
    conRegistro({ ok: false, estado: 409, error: { codigo: "IDEMPOTENCIA_EN_CURSO", mensaje: "Todavía se está procesando." } });
    expect(await registrar(PREVIO, formulario("Los Aromos"))).toMatchObject({ error: "Todavía se está procesando.", clave: CLAVE });
  });

  it("crea, activa la empresa y sigue al arranque", async () => {
    conRegistro({ ok: true, datos: { id: "e1" } });
    await expect(registrar(PREVIO, formulario("Los Aromos"))).rejects.toThrow("REDIRECT:/arranque");
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/registro", { plazoMs: expect.any(Number), metodo: "POST", cuerpo: { nombre_fantasia: "Los Aromos" }, idempotencia: expect.stringMatching(UUID) });
    expect(llamarAuth).toHaveBeenCalledWith("/organization/set-active", expect.objectContaining({ cuerpo: { organizationId: "e1" } }));
  });

  it.each([
    ["sin sesión", { ok: false, estado: 401 }, "/entrar"],
    ["con términos pendientes", sesionApi({ terminos_pendientes: true }), "/aceptar-terminos"],
    ["si ya tiene empresa", sesionApi({ empresas: [EMPRESA] }), "/entrar/continuar"],
  ])("%s no crea nada", async (_, api, destino) => {
    llamarApi.mockResolvedValue(api);
    await expect(registrar(PREVIO, formulario("Los Aromos"))).rejects.toThrow(`REDIRECT:${destino}`);
    expect(llamarApi).toHaveBeenCalledTimes(1);
  });

  it.each([
    [422, false, "No se pudo."],
    [503, true, "No pudimos crear tu empresa. Prueba de nuevo."],
  ])("un %i vuelve con el error y lo escrito; conserva la clave: %s", async (estado, misma, mensaje) => {
    conRegistro({ ok: false, estado, error: { codigo: "X", mensaje: "No se pudo." } });
    const r = await registrar(PREVIO, formulario("L"));
    expect(r).toMatchObject({ error: mensaje, empresa: "L", desde: "chat" });
    expect(r.clave === CLAVE).toBe(misma);
  });

  it("con la API sin conexión conserva lo escrito y la clave", async () => {
    const falla = new TypeError("fetch failed");
    llamarApi.mockRejectedValue(falla);
    expect(await registrar(PREVIO, formulario("Los Aromos"))).toMatchObject({ error: "No pudimos crear tu empresa. Prueba de nuevo.", empresa: "Los Aromos", clave: CLAVE });
    expect(capturar).toHaveBeenCalledWith(falla, expect.anything());
  });

  it("si la API se corta justo al crear también se avisa, y las redirecciones no se toman por errores", async () => {
    const falla = new TypeError("fetch failed");
    llamarApi.mockImplementation(async (ruta: string) => {
      if (ruta === "/api/v1/registro") throw falla;
      return sesionApi();
    });
    expect(await registrar(PREVIO, formulario("Los Aromos"))).toMatchObject({ error: "No pudimos crear tu empresa. Prueba de nuevo.", empresa: "Los Aromos" });
    expect(capturar).toHaveBeenCalledTimes(1);
    capturar.mockReset();
    llamarApi.mockResolvedValue(sesionApi({ empresas: [EMPRESA] }));
    await expect(registrar(PREVIO, formulario("Los Aromos"))).rejects.toThrow("REDIRECT:");
    expect(capturar).not.toHaveBeenCalled();
  });

  it("pasa a la persona las cookies de la empresa recién activada", async () => {
    conRegistro({ ok: true, datos: { id: "e1" } });
    const activa = { ok: true, headers: new Headers({ "set-cookie": "sesion=nueva; Path=/" }) };
    llamarAuth.mockResolvedValue(activa);
    await expect(registrar(PREVIO, formulario("Los Aromos"))).rejects.toThrow("REDIRECT:/arranque");
    expect(copiarCookies).toHaveBeenCalledTimes(1);
    expect(copiarCookies.mock.calls[0]![0]).toBe(activa);
    expect(copiarCookies.mock.calls[0]![1]).toBe(frasco);
  });

  it("pide el plan elegido con el contacto de quien se registra y la sesión ya activada, y lo olvida", async () => {
    conRegistro({ ok: true, datos: { id: "e1" } });
    llamarAuth.mockResolvedValue({ ok: true, headers: new Headers({ "set-cookie": "sesion=nueva; Path=/" }) });
    llamarApiConCookie.mockResolvedValue({ ok: true });
    galletas.set("abasto_plan_interes", valorPlanInteres("corporativo", ANA.correo));
    await expect(registrar(PREVIO, formulario("Los Aromos"))).rejects.toThrow("REDIRECT:/arranque");
    expect(llamarApiConCookie).toHaveBeenCalledTimes(1);
    expect(llamarApiConCookie).toHaveBeenCalledWith("sesion=nueva", "/api/v1/solicitudes_plan_pago", {
      plazoMs: expect.any(Number),
      metodo: "POST",
      idempotencia: expect.stringMatching(UUID),
      cuerpo: { contacto_nombre: "Ana", contacto_correo: "ana@ejemplo.cl", plan_codigo: "corporativo" },
    });
    expect(galletas.has("abasto_plan_interes")).toBe(false);
  });

  it("si falla el pedido del plan, la empresa ya está: sigue al arranque y se avisa al monitoreo", async () => {
    conRegistro({ ok: true, datos: { id: "e1" } });
    galletas.set("abasto_plan_interes", valorPlanInteres("pago", ANA.correo));
    await expect(registrar(PREVIO, formulario("Los Aromos"))).rejects.toThrow("REDIRECT:/arranque");
    expect(capturar).toHaveBeenCalledTimes(1);
  });

  it("al crear la empresa se olvida la invitación que no se usó", async () => {
    conRegistro({ ok: true, datos: { id: "e1" } });
    galletas.set("abasto_invitacion", "tok");
    await expect(registrar(PREVIO, formulario("Los Aromos"))).rejects.toThrow("REDIRECT:/arranque");
    expect(galletas.has("abasto_invitacion")).toBe(false);
  });

  it("si quedó creada pero no se abrió, lo dice y conserva la clave", async () => {
    conRegistro({ ok: true, datos: { id: "e1" } });
    llamarAuth.mockResolvedValue({ ok: false });
    expect(await registrar(PREVIO, formulario("Los Aromos"))).toMatchObject({ error: expect.stringContaining("quedó creada"), clave: CLAVE });
  });
});
