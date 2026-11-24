import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const sesionActual = vi.fn();
const llamarApi = vi.fn();
const llamarAuth = vi.fn();
const galletas = new Map<string, string>();
vi.mock("next/navigation", () => ({
  redirect: (ruta: string) => {
    throw new Error(`REDIRECT:${ruta}`);
  },
}));
vi.mock("next/headers", () => ({
  headers: async () => new Headers(),
  cookies: async () => ({ get: (n: string) => (galletas.has(n) ? { value: galletas.get(n) } : undefined), delete: (n: string) => galletas.delete(n) }),
}));
vi.mock("../../../lib/auth/sesion", () => ({ sesionActual: () => sesionActual() }));
vi.mock("../../../lib/auth/servidor", () => ({ obtenerAuth: () => ({ config: { urlApi: "http://api.test" } }) }));
vi.mock("../../../lib/auth/manejador", () => ({ llamarAuth: (...a: unknown[]) => llamarAuth(...a), copiarCookies: vi.fn() }));
vi.mock("../../../lib/api", () => ({ llamarApi: (...a: unknown[]) => llamarApi(...a), llamarApiPublica: async () => ({ prueba_dias: 45 }) }));

import { registrar } from "./acciones";
import CrearEmpresa from "./page";

const CLAVE = "11111111-2222-4333-8444-555555555555";
const ANA = { correo: "ana@ejemplo.cl", nombre: "Ana", correoVerificado: true, empresaActivaId: null, esSuperAdmin: false };
const EMPRESA = { empresa_id: "e1", nombre_fantasia: "Los Aromos" };
const sesionApi = (cambios = {}) => ({ ok: true, datos: { usuario: { nombre: "Ana", correo: ANA.correo }, empresas: [], terminos_pendientes: false, ...cambios } });
const consulta = vi.fn();
const PREVIO = { error: null, empresa: "", desde: null, clave: CLAVE } as const;

function formulario(empresa: string) {
  const datos = new FormData();
  datos.set("empresa", empresa);
  datos.set("clave", CLAVE);
  datos.set("desde", "chat");
  return datos;
}

beforeEach(() => {
  galletas.clear();
  sesionActual.mockReset().mockResolvedValue(ANA);
  llamarApi.mockReset().mockResolvedValue(sesionApi());
  llamarAuth.mockReset().mockResolvedValue({ ok: true });
  consulta.mockReset().mockResolvedValue(Response.json({ correo: "Ana@ejemplo.cl", empresa_nombre: "Empresa Ajena" }));
  vi.stubGlobal("fetch", consulta);
});

describe("/crear-empresa", () => {
  it("quien no tiene empresa conversa, con los días de prueba de la configuración y la salida a otra cuenta", async () => {
    const html = renderToStaticMarkup(await CrearEmpresa());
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
    await expect(CrearEmpresa()).rejects.toThrow(`REDIRECT:${destino}`);
  });

  it("quien abrió su invitación va directo a ella", async () => {
    galletas.set("abasto_invitacion", "token-sintetico");
    await expect(CrearEmpresa()).rejects.toThrow("REDIRECT:/invitacion/token-sintetico");
  });

  it.each([
    ["de otro correo", ANA, () => Response.json({ correo: "otra@ejemplo.cl", empresa_nombre: "Empresa Ajena" })],
    ["con el correo sin verificar", { ...ANA, correoVerificado: false }, () => Response.json({ correo: ANA.correo, empresa_nombre: "Empresa Ajena" })],
    ["que ya no sirve", ANA, () => new Response("{}", { status: 404 })],
  ])("una invitación %s no desvía ni muestra la empresa", async (_, sesion, respuesta) => {
    galletas.set("abasto_invitacion", "token-sintetico");
    sesionActual.mockResolvedValue(sesion);
    consulta.mockImplementation(async () => respuesta());
    expect(renderToStaticMarkup(await CrearEmpresa())).not.toContain("Empresa Ajena");
  });
});

describe("registrar", () => {
  const conRegistro = (registro: unknown) =>
    llamarApi.mockImplementation(async (ruta: string) => (ruta === "/api/v1/registro" ? registro : sesionApi()));

  it("crea con la clave recibida, activa la empresa y sigue al arranque", async () => {
    conRegistro({ ok: true, datos: { id: "e1" } });
    await expect(registrar(PREVIO, formulario("Los Aromos"))).rejects.toThrow("REDIRECT:/arranque");
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/registro", { metodo: "POST", cuerpo: { nombre_fantasia: "Los Aromos" }, idempotencia: CLAVE });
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
    [422, false],
    [503, true],
  ])("un %i vuelve con el error y lo escrito; conserva la clave: %s", async (estado, misma) => {
    conRegistro({ ok: false, estado, error: { codigo: "X", mensaje: "No se pudo." } });
    const r = await registrar(PREVIO, formulario("L"));
    expect(r).toMatchObject({ error: "No se pudo.", empresa: "L", desde: "chat" });
    expect(r.clave === CLAVE).toBe(misma);
  });

  it("con la API sin conexión conserva lo escrito y la clave", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    llamarApi.mockRejectedValue(new TypeError("fetch failed"));
    expect(await registrar(PREVIO, formulario("Los Aromos"))).toMatchObject({ error: expect.stringContaining("Prueba de nuevo"), empresa: "Los Aromos", clave: CLAVE });
  });

  it("si quedó creada pero no se abrió, lo dice y conserva la clave", async () => {
    conRegistro({ ok: true, datos: { id: "e1" } });
    llamarAuth.mockResolvedValue({ ok: false });
    expect(await registrar(PREVIO, formulario("Los Aromos"))).toMatchObject({ error: expect.stringContaining("quedó creada"), clave: CLAVE });
  });
});
