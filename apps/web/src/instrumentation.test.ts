import { afterEach, beforeEach, expect, test, vi } from "vitest";

const sentry = vi.hoisted(() => {
  const etiquetas: Record<string, string> = {};
  return {
    etiquetas,
    init: vi.fn(),
    captureRequestError: vi.fn(),
    withScope: vi.fn((funcion: (alcance: { setTag: (nombre: string, valor: string) => void }) => void) =>
      funcion({ setTag: (nombre, valor) => void (etiquetas[nombre] = valor) }),
    ),
  };
});
vi.mock("@sentry/nextjs", () => sentry);

import { onRequestError, register } from "../instrumentation";

const SOLICITUD = "3f2a9c4e-1b7d-4e55-8a60-0d9c2f1b7a34";
const DSN = "https://k@o1.ingest.us.sentry.io/1";

beforeEach(() => {
  sentry.init.mockClear();
  sentry.captureRequestError.mockClear();
  for (const nombre of Object.keys(sentry.etiquetas)) delete sentry.etiquetas[nombre];
});

afterEach(() => {
  vi.unstubAllEnvs();
});

test("RF-SEG-014.CA4 · el servidor de la web no arranca sin su configuración", () => {
  vi.stubEnv("ABASTO_AMBIENTE", "");
  expect(() => register()).toThrow("Falta la variable de entorno ABASTO_AMBIENTE");
  expect(sentry.init).not.toHaveBeenCalled();
});

test("RF-OPS-003.CA1 · el servidor inicia el monitoreo con el ambiente y la versión del arranque", () => {
  vi.stubEnv("ABASTO_AMBIENTE", "pruebas");
  vi.stubEnv("ABASTO_VERSION", "1a2b3c4d");
  vi.stubEnv("NEXT_PUBLIC_SENTRY_DSN", DSN);
  register();
  expect(sentry.init).toHaveBeenCalledWith(expect.objectContaining({ dsn: DSN, environment: "pruebas", release: "1a2b3c4d" }));
});

test("RF-OPS-003.CA1 · sin DSN, el servidor no inicia el monitoreo", () => {
  vi.stubEnv("ABASTO_AMBIENTE", "local");
  vi.stubEnv("ABASTO_VERSION", "local");
  vi.stubEnv("NEXT_PUBLIC_SENTRY_DSN", "");
  register();
  expect(sentry.init).not.toHaveBeenCalled();
});

test("RF-OPS-003.CA4 · el error del servidor sale con el mismo código que ve la persona", () => {
  const error = new Error("falla");
  const peticion = { path: "/", method: "GET", headers: { "x-abasto-solicitud": SOLICITUD } };
  const contexto = { routerKind: "App Router", routePath: "/", routeType: "render", renderSource: "server-rendering", revalidateReason: undefined, renderType: "dynamic" } as const;
  onRequestError(error, peticion, contexto);
  expect(sentry.etiquetas).toEqual({ solicitud_id: SOLICITUD });
  expect(sentry.captureRequestError).toHaveBeenCalledWith(error, peticion, contexto);
});

test("RF-OPS-003.CA2 · el error del servidor sale sin el token de la ruta", () => {
  const peticion = { path: "/invitacion/secreto", method: "GET", headers: { referer: "http://web.test/invitacion/secreto", "x-abasto-solicitud": SOLICITUD } };
  onRequestError(new Error("falla"), peticion, { routerKind: "App Router", routePath: "/invitacion/[token]", routeType: "render", renderSource: "server-rendering", revalidateReason: undefined });
  expect(JSON.stringify(sentry.captureRequestError.mock.calls)).not.toContain("secreto");
  expect(sentry.etiquetas).toEqual({ solicitud_id: SOLICITUD });
});

test("RF-ARQ-001.CA6 · si el monitoreo no inicia, el servidor de la web sigue sin él", () => {
  vi.stubEnv("ABASTO_AMBIENTE", "pruebas");
  vi.stubEnv("ABASTO_VERSION", "1a2b3c4d");
  vi.stubEnv("NEXT_PUBLIC_SENTRY_DSN", DSN);
  const aviso = vi.spyOn(console, "warn").mockImplementation(() => undefined);
  sentry.init.mockImplementationOnce(() => {
    throw new TypeError("ana@ejemplo.cl");
  });
  expect(() => register()).not.toThrow();
  expect(aviso).toHaveBeenCalledTimes(1);
  expect(JSON.stringify(aviso.mock.calls)).not.toContain("ana@ejemplo.cl");
  aviso.mockRestore();
});

test("RF-ARQ-001.CA6 · enviar un error del servidor nunca causa otro", () => {
  sentry.captureRequestError.mockImplementationOnce(() => {
    throw new Error("SDK caído");
  });
  const peticion = { path: "/", method: "GET", headers: {} };
  const contexto = { routerKind: "App Router", routePath: "/", routeType: "render", renderSource: "server-rendering", revalidateReason: undefined } as const;
  expect(() => onRequestError(new Error("falla"), peticion, contexto)).not.toThrow();
});
