import { describe, expect, it } from "vitest";

import { avisoCorreoOc, TEXTO_ANULACION_SIN_AVISO, TEXTO_CORREO_REBOTADO } from "./correo_oc";

describe("El correo de la OC que rebotó (04 RF-COM-011.CA6; spec 2026-11-27-rebotes)", () => {
  it("una enviada con correo rebotado sigue enviada y muestra la etiqueta «Correo rebotado» con qué hacer", () => {
    expect(avisoCorreoOc("enviada", "rebotado")).toEqual({ etiqueta: "Correo rebotado", texto: TEXTO_CORREO_REBOTADO });
    expect(avisoCorreoOc("recepcion_parcial", "rebotado")?.etiqueta).toBe("Correo rebotado");
    expect(TEXTO_CORREO_REBOTADO).toContain("otro medio");
  });

  it("una aprobada cuyo correo no salió porque la dirección rebotó lo dice igual", () => {
    expect(avisoCorreoOc("aprobada", "rebotado")?.etiqueta).toBe("Correo rebotado");
  });

  it("sin rebote no muestra nada", () => {
    for (const correo of ["enviado", "pendiente", "fallido", null]) expect(avisoCorreoOc("enviada", correo)).toBeNull();
  });

  it("una anulada cuyo aviso al proveedor no salió o rebotó lo dice, con qué hacer", () => {
    for (const correo of ["fallido", "rebotado"]) {
      expect(avisoCorreoOc("anulada", correo)).toEqual({ etiqueta: "Aviso al proveedor sin enviar", texto: TEXTO_ANULACION_SIN_AVISO });
    }
    expect(TEXTO_ANULACION_SIN_AVISO).toContain("no la despache");
    for (const correo of ["enviado", "pendiente", null]) expect(avisoCorreoOc("anulada", correo)).toBeNull();
  });
});
