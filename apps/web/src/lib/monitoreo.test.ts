import { expect, test } from "vitest";

import { mensajeError, nuevaSolicitud, opcionesSentryWeb } from "./monitoreo";

const DSN = "https://k@o1.ingest.us.sentry.io/1";
const UUID4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

test("RF-OPS-003.CA4 · mensaje de error con código de referencia", () => {
  expect(mensajeError("3f2a")).toBe("Algo falló de nuestro lado. Código de referencia: 3f2a.");
  expect(nuevaSolicitud()).toMatch(UUID4);
});

test("RF-OPS-003.CA2 · RF-OPS-003.CA3 · opciones de Sentry en la web", () => {
  expect(opcionesSentryWeb("local", null, "abc")).toBeNull();
  expect(opcionesSentryWeb("pruebas", DSN, "abc")).toMatchObject({
    sendDefaultPii: false,
    replaysSessionSampleRate: 0,
    replaysOnErrorSampleRate: 0,
    tracesSampleRate: 1,
    environment: "pruebas",
  });
  expect(opcionesSentryWeb("produccion", DSN, "abc")).toMatchObject({ tracesSampleRate: 0.1 });
});

test("RF-OPS-003.CA1 · release en la web", () => {
  expect(opcionesSentryWeb("pruebas", DSN, "1a2b3c4d")).toMatchObject({ release: "1a2b3c4d", environment: "pruebas" });
});
