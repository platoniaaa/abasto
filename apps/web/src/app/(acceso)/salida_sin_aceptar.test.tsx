// Las pantallas de quien todavía no acepta una versión nueva: la segunda clave obligatoria y la API que despierta (B10; 07 RF-API-002.CA5).
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const m = vi.hoisted(() => ({ llamarApi: vi.fn(), segundaClave: false }));
vi.mock("next/navigation", () => ({
  redirect: (ruta: string) => {
    throw new Error(`REDIRECT:${ruta}`);
  },
  unstable_rethrow: () => {},
}));
vi.mock("next/headers", () => ({ headers: async () => new Headers() }));
vi.mock("@sentry/nextjs", () => ({ captureException: vi.fn() }));
vi.mock("../../lib/auth/sesion", () => ({
  sesionActual: async () => ({ nombre: "Ana", correo: "ana@abasto.test", esSuperAdmin: false, segundaClave: m.segundaClave, empresaActivaId: "e1" }),
}));
vi.mock("../../lib/api", () => ({ llamarApi: m.llamarApi }));
vi.mock("../../lib/entrada", () => ({}));
vi.mock("../../lib/auth/confirmar", () => ({ confirmarIdentidad: vi.fn() }));
vi.mock("../../componentes/datos/CamposIdentidad", () => ({ CamposIdentidad: () => null }));
vi.mock("../(app)/acciones", () => ({ salir: vi.fn() }));
vi.mock("./aceptar-terminos/acciones", () => ({ aceptar: vi.fn() }));

import AceptarTerminos, { maxDuration as dAceptar } from "./aceptar-terminos/page";
import DescargarDatos, { maxDuration as dDescargar } from "./descargar-datos/page";
import EmpresaPorEliminar, { maxDuration as dEliminar } from "./empresa-por-eliminar/page";

const ELIMINACION = { nombre_fantasia: "Los Aromos", eliminacion_programada_en: "2026-12-08T10:00:00-03:00", puede_cancelar: true, revision: 3, respaldo_dias: 30 };
let empresa: Record<string, unknown>;
const busqueda = { searchParams: Promise.resolve({}) };
const PAGINAS = [
  ["/aceptar-terminos", AceptarTerminos],
  ["/descargar-datos", DescargarDatos],
  ["/empresa-por-eliminar", EmpresaPorEliminar],
] as const;

beforeEach(() => {
  vi.stubEnv("ABASTO_2FA_OBLIGATORIA", "si");
  m.segundaClave = false;
  empresa = { id: "e1", nombre_fantasia: "Los Aromos", rol: "administrador", estado: "activa" };
  m.llamarApi.mockReset().mockImplementation(async (ruta: string) =>
    ruta === "/api/v1/empresa/eliminacion"
      ? { ok: true, datos: ELIMINACION }
      : { ok: true, datos: { empresa_activa: empresa, terminos_pendientes: true, terminos_version_vigente: "2" } },
  );
});
afterEach(() => vi.unstubAllEnvs());

describe("segunda clave obligatoria", () => {
  it("un Administrador sin ella va a activarla desde la descarga y desde el borrado, con términos pendientes", async () => {
    await expect(DescargarDatos(busqueda)).rejects.toThrow("REDIRECT:/segunda-clave?motivo=duenos");
    empresa.estado = "por_eliminar";
    await expect(EmpresaPorEliminar(busqueda)).rejects.toThrow("REDIRECT:/segunda-clave?motivo=duenos");
  });

  it("también llega a ella desde la pantalla de los términos, que se pueden aceptar sin la segunda clave", async () => {
    const html = renderToStaticMarkup(await AceptarTerminos(busqueda));
    expect(html).toContain('href="/segunda-clave?motivo=duenos"');
    expect(html).toContain("Aceptar y seguir");
    m.segundaClave = true;
    expect(renderToStaticMarkup(await AceptarTerminos(busqueda))).not.toContain("/segunda-clave");
  });

  it("quien la tiene, o no administra, sigue en su pantalla", async () => {
    empresa.rol = "comprador";
    expect(renderToStaticMarkup(await DescargarDatos(busqueda))).toContain("Solo un Administrador");
    empresa.rol = "administrador";
    m.segundaClave = true;
    expect(renderToStaticMarkup(await DescargarDatos(busqueda))).toContain("Descargar los datos");
    empresa.estado = "por_eliminar";
    expect(renderToStaticMarkup(await EmpresaPorEliminar(busqueda))).toContain("Cancelar el borrado");
  });

  it("una sesión que no verificó el código vuelve a entrar con él", async () => {
    m.segundaClave = true;
    empresa.estado = "por_eliminar";
    m.llamarApi.mockImplementation(async (ruta: string) =>
      ruta === "/api/v1/empresa/eliminacion"
        ? { ok: false, error: { codigo: "SEGUNDO_FACTOR_REQUERIDO", mensaje: "x" } }
        : { ok: true, datos: { empresa_activa: empresa } },
    );
    await expect(EmpresaPorEliminar(busqueda)).rejects.toThrow("REDIRECT:/entrar?error=sesion");
  });
});

describe("la API tarda en despertar", () => {
  it.each(PAGINAS)("%s ofrece reintentar, con plazo", async (ruta, pagina) => {
    m.llamarApi.mockRejectedValue(new DOMException("plazo", "TimeoutError"));
    const html = renderToStaticMarkup(await pagina(busqueda));
    expect(html).toContain("Abasto está tardando en responder");
    expect(html).toContain(`href="${ruta}"`);
    expect(m.llamarApi.mock.calls[0]![1].plazoMs).toBeLessThanOrEqual(50_000);
  });

  it("el segundo paso de /empresa-por-eliminar usa lo que queda del mismo plazo, y también ofrece reintentar", async () => {
    vi.stubEnv("ABASTO_2FA_OBLIGATORIA", "no");
    empresa.estado = "por_eliminar";
    vi.useFakeTimers();
    m.llamarApi.mockImplementation(async (ruta: string) => {
      if (ruta !== "/api/v1/sesion") throw new DOMException("plazo", "TimeoutError");
      vi.advanceTimersByTime(40_000);
      return { ok: true, datos: { empresa_activa: empresa } };
    });
    const html = renderToStaticMarkup(await EmpresaPorEliminar(busqueda));
    vi.useRealTimers();
    expect(m.llamarApi.mock.calls[1]![1].plazoMs).toBeLessThanOrEqual(10_000);
    expect(html).toContain("Abasto está tardando en responder");
  });

  it("todas caben en el máximo seguro de la función", () => expect([dAceptar, dDescargar, dEliminar]).toEqual([60, 60, 60]));
});
