import { expect, test } from "vitest";

import { leerConfiguracionWeb } from "./configuracion";

test("RF-SEG-014.CA4 · la web no arranca sin su configuración", () => {
  expect(() => leerConfiguracionWeb({})).toThrow("Falta la variable de entorno ABASTO_AMBIENTE");
  expect(() => leerConfiguracionWeb({ ABASTO_AMBIENTE: "pruebas" })).toThrow("Falta la variable de entorno ABASTO_VERSION");
  expect(leerConfiguracionWeb({ ABASTO_AMBIENTE: "pruebas", VERCEL_GIT_COMMIT_SHA: "abc" })).toEqual({
    ambiente: "pruebas",
    version: "abc",
    sentryDsn: null,
  });
});

test("revisión · el ambiente `local` (entrar sin clave, páginas /dev) no arranca en Vercel", () => {
  expect(() => leerConfiguracionWeb({ ABASTO_AMBIENTE: "local", ABASTO_VERSION: "v", VERCEL: "1" })).toThrow("Vercel");
  expect(leerConfiguracionWeb({ ABASTO_AMBIENTE: "produccion", ABASTO_VERSION: "v", VERCEL: "1" }).ambiente).toBe("produccion");
  expect(leerConfiguracionWeb({ ABASTO_AMBIENTE: "local", ABASTO_VERSION: "v" }).ambiente).toBe("local");
});
