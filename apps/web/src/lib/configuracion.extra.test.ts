import { expect, test } from "vitest";

import { leerConfiguracionWeb } from "./configuracion";

const DSN = "https://k@o1.ingest.us.sentry.io/1";
const BASE = { ABASTO_AMBIENTE: "pruebas", ABASTO_VERSION: "abc" };

test("RF-SEG-014.CA4 · un ambiente desconocido no arranca la web", () => {
  expect(() => leerConfiguracionWeb({ ABASTO_AMBIENTE: "staging", ABASTO_VERSION: "abc" })).toThrow(
    "La variable de entorno ABASTO_AMBIENTE debe ser local, ci, pruebas o produccion",
  );
});

test("RF-SEG-014.CA4 · un valor vacío vale como ausente", () => {
  expect(() => leerConfiguracionWeb({ ABASTO_AMBIENTE: "  " })).toThrow("Falta la variable de entorno ABASTO_AMBIENTE");
  expect(() => leerConfiguracionWeb({ ABASTO_AMBIENTE: "ci", ABASTO_VERSION: " ", VERCEL_GIT_COMMIT_SHA: "" })).toThrow(
    "Falta la variable de entorno ABASTO_VERSION",
  );
});

test("RF-ARQ-011.CA5 · ABASTO_VERSION manda sobre el commit de Vercel", () => {
  const config = leerConfiguracionWeb({ ABASTO_AMBIENTE: "ci", ABASTO_VERSION: "uno", VERCEL_GIT_COMMIT_SHA: "dos" });
  expect(config.version).toBe("uno");
});

test("RF-OPS-003.CA1 · el DSN se lee, y uno inválido no arranca la web ni se cita en el error", () => {
  expect(leerConfiguracionWeb({ ...BASE, NEXT_PUBLIC_SENTRY_DSN: DSN }).sentryDsn).toBe(DSN);
  expect(leerConfiguracionWeb({ ...BASE, NEXT_PUBLIC_SENTRY_DSN: "" }).sentryDsn).toBeNull();
  for (const invalido of ["secreto-que-no-es-url", "ftp://k@o1.test/1"]) {
    const intento = () => leerConfiguracionWeb({ ...BASE, NEXT_PUBLIC_SENTRY_DSN: invalido });
    expect(intento).toThrow("NEXT_PUBLIC_SENTRY_DSN no es una dirección válida");
    expect(intento).not.toThrow(invalido);
  }
});
