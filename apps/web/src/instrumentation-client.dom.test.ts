// @vitest-environment jsdom
import { afterEach, beforeEach, expect, test, vi } from "vitest";

const sentry = vi.hoisted(() => ({ init: vi.fn(), captureRouterTransitionStart: vi.fn() }));
vi.mock("@sentry/nextjs", () => sentry);

const METAS =
  '<meta name="abasto-ambiente" content="pruebas"><meta name="abasto-version" content="1a2b3c4d">' +
  '<meta name="abasto-sentry-dsn" content="https://k@o1.ingest.us.sentry.io/1">';

beforeEach(() => {
  sentry.init.mockClear();
  vi.resetModules();
});

afterEach(() => {
  document.head.innerHTML = "";
});

async function cargarInstrumentacion(): Promise<void> {
  await import("../instrumentation-client");
}

test("RF-OPS-003.CA1 · el navegador inicia el monitoreo con la configuración que publicó el servidor", async () => {
  document.head.innerHTML = METAS;
  await cargarInstrumentacion();
  expect(sentry.init).toHaveBeenCalledTimes(1);
  expect(sentry.init).toHaveBeenCalledWith(
    expect.objectContaining({ dsn: "https://k@o1.ingest.us.sentry.io/1", environment: "pruebas", release: "1a2b3c4d", replaysSessionSampleRate: 0 }),
  );
});

test("RF-OPS-003.CA1 · si la configuración llega después, el navegador inicia el monitoreo una sola vez", async () => {
  await cargarInstrumentacion();
  expect(sentry.init).not.toHaveBeenCalled();
  document.head.innerHTML = METAS;
  await vi.waitFor(() => expect(sentry.init).toHaveBeenCalledTimes(1));
  document.head.insertAdjacentHTML("beforeend", '<meta name="otra" content="x">');
  await new Promise((resolver) => setTimeout(resolver, 20));
  expect(sentry.init).toHaveBeenCalledTimes(1);
});

test("RF-OPS-003.CA1 · sin DSN, el navegador no inicia el monitoreo", async () => {
  document.head.innerHTML = '<meta name="abasto-ambiente" content="local"><meta name="abasto-version" content="local">';
  await cargarInstrumentacion();
  expect(sentry.init).not.toHaveBeenCalled();
});
