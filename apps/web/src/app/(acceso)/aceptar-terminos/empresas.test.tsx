// Con términos pendientes, quien administra varias empresas se lleva los datos o cancela el borrado de cada una antes de aceptar
// (07 RF-API-002.CA5; 01 RF-PLAT-012; spec 2026-11-27-terminos).
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const m = vi.hoisted(() => ({ llamarApi: vi.fn(), llamarAuth: vi.fn(), copiarCookies: vi.fn(), seguir: vi.fn(), galletas: {} }));
vi.mock("next/navigation", () => ({
  redirect: (ruta: string) => {
    throw new Error(`REDIRECT:${ruta}`);
  },
  unstable_rethrow: () => {},
}));
vi.mock("next/headers", () => ({ headers: async () => new Headers({ cookie: "c=1" }), cookies: async () => m.galletas }));
vi.mock("@sentry/nextjs", () => ({ captureException: vi.fn() }));
vi.mock("../../../lib/auth/sesion", () => ({
  sesionActual: async () => ({ nombre: "Ana", correo: "ana@abasto.test", esSuperAdmin: false, segundaClave: true, empresaActivaId: "e1" }),
}));
vi.mock("../../../lib/api", () => ({ llamarApi: m.llamarApi }));
vi.mock("../../../lib/entrada", () => ({ seguirTrasEntrar: m.seguir }));
vi.mock("../../../lib/auth/manejador", () => ({ llamarAuth: m.llamarAuth, copiarCookies: m.copiarCookies }));
vi.mock("../../(app)/acciones", () => ({ salir: vi.fn() }));

import { abrirEmpresa } from "./acciones";
import AceptarTerminos from "./page";

const ACTIVA = { empresa_id: "e1", nombre_fantasia: "Los Aromos", estado: "activa", rol: "administrador" };
const POR_ELIMINAR = { empresa_id: "e2", nombre_fantasia: "Ferretería Dos", estado: "por_eliminar", rol: "administrador" };
const COMPRA = { empresa_id: "e3", nombre_fantasia: "Comercial Tres", estado: "activa", rol: "comprador" };
const busqueda = { searchParams: Promise.resolve({}) };
let pendientes: boolean;

function sesion() {
  return {
    ok: true,
    datos: {
      usuario: { es_super_admin: false },
      empresa_activa: { id: "e1", nombre_fantasia: "Los Aromos", estado: "activa", rol: "administrador" },
      empresa_sugerida_id: null,
      empresas: [ACTIVA, POR_ELIMINAR, COMPRA],
      terminos_pendientes: pendientes,
      terminos_version_vigente: "2",
    },
  };
}

function datos(empresa: string): FormData {
  const d = new FormData();
  d.set("empresa", empresa);
  return d;
}

beforeEach(() => {
  vi.clearAllMocks();
  pendientes = true;
  m.llamarApi.mockImplementation(async () => sesion());
  m.llamarAuth.mockResolvedValue(new Response(null, { status: 200 }));
  m.seguir.mockResolvedValue("/inicio");
});

describe("la pantalla de los términos", () => {
  it("ofrece cada empresa donde administra, con la acción que corresponde a su estado, y no las otras", async () => {
    const html = renderToStaticMarkup(await AceptarTerminos(busqueda));
    expect(html).toContain("Los Aromos");
    expect(html).toContain("Ferretería Dos");
    expect(html).not.toContain("Comercial Tres");
    expect(html).toContain('value="e1"');
    expect(html).toContain('value="e2"');
    expect(html).not.toContain('value="e3"');
    expect(html).toContain("Descargar sus datos");
    expect(html).toContain("Ver el borrado, cancelarlo o descargar sus datos");
    expect(html).toContain("Aceptar y seguir");
  });

  it("sin empresas que administre no muestra la lista", async () => {
    m.llamarApi.mockImplementation(async () => ({ ...sesion(), datos: { ...sesion().datos, empresas: [COMPRA] } }));
    const html = renderToStaticMarkup(await AceptarTerminos(busqueda));
    expect(html).not.toContain("Descargar sus datos");
    expect(html).toContain('href="/eliminar-cuenta"');
  });
});

describe("abrir una empresa sin aceptar", () => {
  it("abre otra empresa que administra y lleva a su borrado si está por eliminarse", async () => {
    await expect(abrirEmpresa(datos("e2"))).rejects.toThrow("REDIRECT:/empresa-por-eliminar");
    expect(m.llamarAuth).toHaveBeenCalledWith("/organization/set-active", expect.objectContaining({ cuerpo: { organizationId: "e2" } }));
    expect(m.copiarCookies).toHaveBeenCalledWith(expect.any(Response), m.galletas);
  });

  it("la empresa ya abierta va directo a la descarga, sin volver a abrirla", async () => {
    await expect(abrirEmpresa(datos("e1"))).rejects.toThrow("REDIRECT:/descargar-datos");
    expect(m.llamarAuth).not.toHaveBeenCalled();
  });

  it.each([
    ["donde no administra", "e3"],
    ["que no es suya", "otra"],
    ["vacía", ""],
  ])("rechaza una empresa %s sin abrir nada", async (_caso, empresa) => {
    await expect(abrirEmpresa(datos(empresa))).rejects.toThrow("REDIRECT:/aceptar-terminos?error=empresa");
    expect(m.llamarAuth).not.toHaveBeenCalled();
  });

  it("si Better Auth no la abre, avisa y no lleva a otra pantalla", async () => {
    m.llamarAuth.mockResolvedValue(new Response(null, { status: 403 }));
    await expect(abrirEmpresa(datos("e2"))).rejects.toThrow("REDIRECT:/aceptar-terminos?error=empresa");
    expect(m.copiarCookies).not.toHaveBeenCalled();
  });

  it("con los términos ya aceptados sigue el ingreso normal", async () => {
    pendientes = false;
    await expect(abrirEmpresa(datos("e2"))).rejects.toThrow("REDIRECT:/inicio");
    expect(m.llamarAuth).not.toHaveBeenCalled();
  });

  it("con la API sin responder pide reintentar", async () => {
    m.llamarApi.mockRejectedValue(new DOMException("plazo", "TimeoutError"));
    await expect(abrirEmpresa(datos("e2"))).rejects.toThrow("REDIRECT:/aceptar-terminos?error=api");
  });
});

describe("volver", () => {
  it("desde la descarga y desde el borrado, con términos pendientes, se vuelve a los términos", async () => {
    vi.doMock("../../../lib/auth/confirmar", () => ({ confirmarIdentidad: vi.fn() }));
    vi.doMock("../../../componentes/datos/CamposIdentidad", () => ({ CamposIdentidad: () => null }));
    const { default: DescargarDatos } = await import("../descargar-datos/page");
    const { default: EmpresaPorEliminar } = await import("../empresa-por-eliminar/page");
    expect(renderToStaticMarkup(await DescargarDatos(busqueda))).toContain('href="/aceptar-terminos"');
    m.llamarApi.mockImplementation(async (ruta: string) =>
      ruta === "/api/v1/empresa/eliminacion"
        ? { ok: true, datos: { eliminacion_programada_en: "2026-12-08T10:00:00-03:00", puede_cancelar: true, revision: 3, respaldo_dias: 30 } }
        : { ...sesion(), datos: { ...sesion().datos, empresa_activa: { ...sesion().datos.empresa_activa, estado: "por_eliminar" } } },
    );
    expect(renderToStaticMarkup(await EmpresaPorEliminar(busqueda))).toContain('href="/aceptar-terminos"');
    pendientes = false;
    expect(renderToStaticMarkup(await EmpresaPorEliminar(busqueda))).not.toContain('href="/aceptar-terminos"');
  });
});
