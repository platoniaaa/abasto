import { expect, test } from "vitest";

import { cabecerasSeguridad } from "./seguridad";

test("RF-SEG-018.CA1 · el nonce y los orígenes no pueden agregar directivas a la política", () => {
  expect(() => cabecerasSeguridad({ nonce: "abc'; script-src *", origenesConexion: [] })).toThrow("nonce");
  expect(() => cabecerasSeguridad({ nonce: "", origenesConexion: [] })).toThrow("nonce");
  expect(() => cabecerasSeguridad({ nonce: "abc", origenesConexion: ["https://a.test; script-src *"] })).toThrow("origen");
  expect(() => cabecerasSeguridad({ nonce: "abc", origenesConexion: ["javascript:alert(1)"] })).toThrow("origen");
});

test("RF-SEG-018.CA1 · sin orígenes extra, connect-src solo admite la propia web", () => {
  const politica = cabecerasSeguridad({ nonce: "YWJj", origenesConexion: [] })["Content-Security-Policy"];
  expect(politica).toContain("connect-src 'self';");
  expect(politica).toContain("script-src 'self' 'nonce-YWJj'");
  expect(politica).not.toMatch(/unsafe-inline|unsafe-eval|\*/);
});
