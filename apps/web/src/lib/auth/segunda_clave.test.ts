import { expect, test } from "vitest";

import { debeActivarSegundaClave, debeCodigoDeSesion, limpiarCodigo, secretoDeUri, segundaClaveObligatoria } from "./segunda_clave";

test("B10 · la segunda clave es obligatoria en pruebas y producción, y se puede forzar en local", () => {
  // Voluntaria desde el 28-11-2026: vacía vale `no` también en pruebas y producción (como en la API).
  expect(segundaClaveObligatoria({ ABASTO_AMBIENTE: "produccion" })).toBe(false);
  expect(segundaClaveObligatoria({ ABASTO_AMBIENTE: "pruebas" })).toBe(false);
  expect(segundaClaveObligatoria({ ABASTO_AMBIENTE: "produccion", ABASTO_2FA_OBLIGATORIA: "si" })).toBe(true);
  expect(segundaClaveObligatoria({ ABASTO_AMBIENTE: "local" })).toBe(false);
  expect(segundaClaveObligatoria({ ABASTO_AMBIENTE: "local", ABASTO_2FA_OBLIGATORIA: "si" })).toBe(true);
  expect(() => segundaClaveObligatoria({ ABASTO_2FA_OBLIGATORIA: "quizas" })).toThrow("ABASTO_2FA_OBLIGATORIA");
});

test("B10 · la deben activar el super-admin y los Administradores, no el Comprador ni el Encargado", () => {
  const prod = { ABASTO_AMBIENTE: "produccion", ABASTO_2FA_OBLIGATORIA: "si" };
  expect(debeActivarSegundaClave({ esSuperAdmin: true, segundaClave: false }, prod)).toBe(true);
  expect(debeActivarSegundaClave({ esSuperAdmin: false, segundaClave: false, esAdministrador: true }, prod)).toBe(true);
  expect(debeActivarSegundaClave({ esSuperAdmin: false, segundaClave: true, esAdministrador: true }, prod)).toBe(false);
  expect(debeActivarSegundaClave({ esSuperAdmin: false, segundaClave: false, esAdministrador: false }, prod)).toBe(false);
  expect(debeActivarSegundaClave({ esSuperAdmin: true, segundaClave: false }, { ABASTO_AMBIENTE: "local" })).toBe(false);
  expect(debeActivarSegundaClave({ esSuperAdmin: true, segundaClave: false }, { ABASTO_AMBIENTE: "produccion" })).toBe(false);
});

test("B10 · el código se limpia y se distingue del de respaldo", () => {
  expect(limpiarCodigo(" 123 456 ")).toEqual({ tipo: "totp", codigo: "123456" });
  expect(limpiarCodigo("AbCdE-12345")).toEqual({ tipo: "respaldo", codigo: "AbCdE-12345" });
  expect(limpiarCodigo("12")).toBeNull();
  expect(secretoDeUri("otpauth://totp/Abasto:ana?secret=JBSWY3DPEHPK3PXP&issuer=Abasto")).toBe("JBSW Y3DP EHPK 3PXP");
  expect(secretoDeUri("no-es-uri")).toBeNull();
});

test("Revisión #12 · quien tiene segunda clave y abrió sesión sin el código debe escribirlo", () => {
  expect(debeCodigoDeSesion({ segundaClave: true, segundoFactorVerificado: false })).toBe(true);
  expect(debeCodigoDeSesion({ segundaClave: true, segundoFactorVerificado: true })).toBe(false);
  expect(debeCodigoDeSesion({ segundaClave: false, segundoFactorVerificado: false })).toBe(false);
  // Sin el dato (sesión de prueba armada a mano) no se manda a nadie a un ciclo.
  expect(debeCodigoDeSesion({ segundaClave: true })).toBe(false);
});
