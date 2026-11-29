import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, expect, test, vi } from "vitest";

// `next/font/google` solo existe de verdad al compilar con Next.js: aquí cada fuente devuelve la clase que deja su variable CSS
// y se anota con qué opciones se pidió.
const fuentes = vi.hoisted(() => ({ pedidas: {} as Record<string, { subsets?: string[]; weight?: string[]; variable?: string; display?: string }> }));
vi.mock("next/font/google", () => {
  const fuente = (nombre: string) => (opciones: { variable?: string }) => {
    fuentes.pedidas[nombre] = opciones;
    return { className: `clase-${nombre}`, variable: `variable-${nombre}`, style: { fontFamily: nombre } };
  };
  return { Bricolage_Grotesque: fuente("bricolage"), IBM_Plex_Sans: fuente("plex") };
});
vi.mock("next/headers", () => ({ headers: async () => new Headers({ "x-abasto-solicitud": "3f2a" }) }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: () => undefined }) }));

import LayoutRaiz, { metadata } from "./layout";

afterEach(() => {
  vi.unstubAllEnvs();
});

const dibujar = async () => renderToStaticMarkup(await LayoutRaiz({ children: null }));

test("RF-ARQ-011.CA5 · el pie lleva la versión y la franja el ambiente", async () => {
  vi.stubEnv("ABASTO_AMBIENTE", "pruebas");
  vi.stubEnv("ABASTO_VERSION", "1a2b3c4d5e6f");
  const html = await dibujar();
  expect(html).toContain("<footer>Versión 1a2b3c4</footer>");
  expect(html).toContain('<div class="franja">Ambiente de pruebas</div>');
});

test("RF-ARQ-011.CA5 · en producción no hay franja", async () => {
  vi.stubEnv("ABASTO_AMBIENTE", "produccion");
  vi.stubEnv("ABASTO_VERSION", "1a2b3c4d5e6f");
  const html = await dibujar();
  expect(html).not.toContain("franja");
  expect(html).toContain("<footer>Versión 1a2b3c4</footer>");
});

test("RF-OPS-003.CA4 · el diseño publica el código de la solicitud y la configuración para el navegador", async () => {
  vi.stubEnv("ABASTO_AMBIENTE", "ci");
  vi.stubEnv("ABASTO_VERSION", "abc");
  vi.stubEnv("NEXT_PUBLIC_SENTRY_DSN", "https://k@o1.ingest.us.sentry.io/1");
  const html = await dibujar();
  expect(html).toContain('<meta name="abasto-solicitud" content="3f2a"/>');
  expect(html).toContain('<meta name="abasto-ambiente" content="ci"/>');
  expect(html).toContain('<meta name="abasto-version" content="abc"/>');
  expect(html).toContain('<meta name="abasto-sentry-dsn" content="https://k@o1.ingest.us.sentry.io/1"/>');
  expect(html).toMatch(/<html lang="es-CL"[ >]/);
});

test("RF-SEG-014.CA4 · sin configuración, el diseño no sirve ninguna pantalla", async () => {
  vi.stubEnv("ABASTO_AMBIENTE", "");
  await expect(dibujar()).rejects.toThrow("Falta la variable de entorno ABASTO_AMBIENTE");
});

test("sistema visual · las dos fuentes se sirven desde la propia web y llegan como variables CSS en <html>, sin style en línea", async () => {
  vi.stubEnv("ABASTO_AMBIENTE", "produccion");
  vi.stubEnv("ABASTO_VERSION", "abc");
  const html = await dibujar();
  expect(html).toContain('<html lang="es-CL" class="variable-bricolage variable-plex">');
  expect(html).not.toMatch(/\sstyle="/);
  expect(fuentes.pedidas.bricolage).toMatchObject({ subsets: ["latin"], variable: "--tipo-marca", display: "swap" });
  expect(fuentes.pedidas.plex).toMatchObject({ subsets: ["latin"], weight: ["400", "500", "600", "700"], variable: "--tipo-texto", display: "swap" });
});

test("sistema visual · el título lleva la plantilla «%s · Abasto» y, sin título propio, el de la portada", () => {
  expect(metadata.title).toEqual({ template: "%s · Abasto", default: "Abasto · Tu comprador digital" });
});
