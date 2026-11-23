import { describe, expect, it } from "vitest";
import { LARGO_MAX_CONTRASENA, problemaDeContrasena } from "./contrasena";

const CORTA = "Tu contraseña debe tener al menos 10 caracteres y no puede ser tu correo.";

describe("RF-SEG-013.CA1 · reglas de la contraseña", () => {
  it("RF-SEG-013.CA1 · entre 10 y 128 caracteres, sin reglas de composición", () => {
    expect(problemaDeContrasena("123456789", "ana@abasto.test")).toBe(CORTA);
    expect(problemaDeContrasena("1234567890", "ana@abasto.test")).toBeNull();
    expect(problemaDeContrasena("solo minusculas sin numeros", "ana@abasto.test")).toBeNull();
    expect(problemaDeContrasena("a".repeat(LARGO_MAX_CONTRASENA), "ana@abasto.test")).toBeNull();
    expect(problemaDeContrasena("a".repeat(LARGO_MAX_CONTRASENA + 1), "ana@abasto.test")).toBe(
      "Tu contraseña puede tener hasta 128 caracteres.",
    );
    expect(LARGO_MAX_CONTRASENA).toBe(128);
  });

  it("RF-SEG-013.CA1 · no puede ser igual al correo, sin importar mayúsculas ni espacios", () => {
    expect(problemaDeContrasena("Ana.Prueba@Abasto.test", "ana.prueba@abasto.test")).toBe(CORTA);
    expect(problemaDeContrasena(" ana.prueba@abasto.test ", "ana.prueba@abasto.test")).toBe(CORTA);
    expect(problemaDeContrasena("ana.prueba@abasto.test1", "ana.prueba@abasto.test")).toBeNull();
  });
});
