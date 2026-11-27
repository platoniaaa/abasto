import { describe, expect, it } from "vitest";

import { TEXTO_SIN_DATOS, TEXTO_TARDO, textoDeError } from "./datos_ver";

const validacion = (campo: string, codigo: string) => ({
  codigo: "VALIDACION",
  mensaje: "x",
  campos: [{ campo, codigo, mensaje: "x" }],
});

describe("textoDeError", () => {
  it("explica un período de más de 12 meses o al revés en Ventas", () => {
    expect(textoDeError(validacion("mes_desde", "FUERA_DE_RANGO"))).toBe(
      "Elige de 1 a 12 meses, con «Desde mes» igual o anterior a «Hasta mes».",
    );
  });

  it("explica fechas al revés en Compras", () => {
    expect(textoDeError(validacion("fecha_desde", "FUERA_DE_RANGO"))).toBe(
      "La fecha «Desde» no puede ser posterior a «Hasta».",
    );
  });

  it.each(["mes_desde", "mes_hasta", "fecha_desde", "fecha_hasta"])(
    "explica una fecha mal escrita (%s)",
    (campo) => {
      expect(textoDeError(validacion(campo, "FORMATO_INVALIDO"))).toBe(
        "Revisa el período: una fecha está mal escrita.",
      );
    },
  );

  it("los demás errores siguen con su texto", () => {
    expect(textoDeError({ codigo: "VALIDACION", mensaje: "x" })).toBe(
      TEXTO_SIN_DATOS,
    );
    expect(textoDeError(validacion("estado", "VALOR_NO_PERMITIDO"))).toBe(
      TEXTO_SIN_DATOS,
    );
    expect(
      textoDeError({
        codigo: "SERVICIO_NO_DISPONIBLE",
        mensaje: "x",
        detalle: { motivo: "tiempo" },
      }),
    ).toBe(TEXTO_TARDO);
  });
});
