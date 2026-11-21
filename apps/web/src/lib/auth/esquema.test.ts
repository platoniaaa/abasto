import { describe, expect, it } from "vitest";
import { CAMPOS_ADICIONALES } from "./campos";
import { auth, SECRETO_SOLO_PARA_GENERAR } from "./esquema";

describe("RF-SEG-009.CA2 · esquema de Better Auth, solo para generar el DDL", () => {
  it("RF-SEG-009.CA2 carga organization, admin, jwt y two-factor (B10)", () => {
    expect(auth.options.plugins?.map((plugin) => plugin.id)).toEqual(["organization", "admin", "jwt", "two-factor"]);
  });

  it("RF-BD-026.CA1 declara los campos adicionales de D15, D29 y B10 (RF-SEG-011.CA9) y ninguno más", () => {
    expect(Object.keys(CAMPOS_ADICIONALES.user)).toEqual(["terminos_version", "terminos_aceptados_en"]);
    expect(Object.keys(CAMPOS_ADICIONALES.session)).toEqual(["reautenticado_en", "segundo_factor_verificado_en"]);
    expect(CAMPOS_ADICIONALES.user.terminos_aceptados_en.type).toBe("date");
    expect(CAMPOS_ADICIONALES.session.reautenticado_en.type).toBe("date");
    expect(CAMPOS_ADICIONALES.session.segundo_factor_verificado_en.type).toBe("date");
    expect(CAMPOS_ADICIONALES.user.terminos_version.required).toBe(false);
  });

  it("RF-BD-026.CA1 guarda el límite de tasa en la base, que crea la tabla rateLimit", () => {
    expect(auth.options.rateLimit?.storage).toBe("database");
  });

  it("RF-SEG-009.CA2 usa una marca de posición como secreto: este archivo no firma nada real", () => {
    expect(auth.options.secret).toBe(SECRETO_SOLO_PARA_GENERAR);
    expect(SECRETO_SOLO_PARA_GENERAR).toMatch(/^marca-de-posicion-/);
  });
});
