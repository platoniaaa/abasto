import { describe, expect, it } from "vitest";

import { cuerpoDeFicha, type Frecuencia, textoFaltantes, textoFrecuencia, valorLegible } from "./ficha";

const FR: Frecuencia = {
  estado: "ok",
  revision_optima_dias_habiles: 20,
  revision_libro_dias_habiles: 20.41,
  revision_actual_dias_habiles: 5,
  pedidos_al_anio_optimo: 12.5,
  costo_anual_actual_clp: 530000,
  costo_anual_optimo_clp: 245000,
  ahorro_anual_clp: 285000,
  valor_anual_clp: 12000000,
  costo_pedir_clp: 10000,
  ciclo_minimo_dias_habiles: null,
  formula: "R* = √(2·K / (h·V)) × H",
  formula_con_numeros: "R* = …",
  vida_util_limita: false,
  provisional: false,
  aviso: "Desde tu próximo cálculo, las sugerencias usarán esta frecuencia.",
};
const pesos = (n: number) => "$" + n.toLocaleString("es-CL");

describe("ficha del proveedor", () => {
  it("dice cuántos datos faltan", () => {
    expect([textoFaltantes(0), textoFaltantes(1), textoFaltantes(4)]).toEqual(["Completo", "Falta 1 dato", "Faltan 4 datos"]);
  });

  it("cuenta la frecuencia con los números de la API", () => {
    expect(textoFrecuencia(FR)).toBe(
      `Hoy pides cada 5 días hábiles. Con un costo de pedir de ${pesos(10000)}, conviene cada 20. Ahorrarías unos ${pesos(285000)} al año.`,
    );
    const sinK = { ...FR, estado: "falta_costo_pedir" as const, revision_optima_dias_habiles: null };
    expect(textoFrecuencia(sinK)).toBe("Pon tu costo de pedir y te digo cada cuánto conviene pedir.");
    const sinActual = { ...FR, estado: "sin_actual" as const, revision_actual_dias_habiles: null, ahorro_anual_clp: null };
    expect(textoFrecuencia(sinActual)).toContain("conviene pedir cada 20 días hábiles");
    expect(textoFrecuencia({ ...FR, ahorro_anual_clp: 0 })).toContain("ya estás pidiendo cada cuánto conviene");
    expect(textoFrecuencia({ ...FR, estado: "sin_compras" })).toBeNull();
    expect(textoFrecuencia(null)).toBe("Pon tu costo de pedir y te digo cada cuánto conviene pedir.");
    expect(textoFrecuencia(null, 15000)).toBeNull();
    expect(textoFrecuencia({ ...FR, provisional: true })).toContain("al año (es provisional: sale de pocos meses de ventas).");
    expect(textoFrecuencia({ ...sinActual, provisional: true })).toContain("días hábiles (es provisional");
  });

  it("arma el cuerpo del PATCH: vacío borra, números a la chilena y los días marcados", () => {
    const datos = new FormData();
    datos.set("contacto_nombre", "  Ana Demo ");
    datos.set("contacto_telefono", "");
    datos.set("plazo_declarado_dias_corridos", "7");
    datos.set("monto_minimo_clp", "");
    datos.set("costo_pedir_clp", "$12.500");
    datos.set("cada_dias_habiles", "");
    datos.set("forma_envio", "retiro");
    datos.set("dias_pedido_presente", "1");
    datos.append("dias_pedido", "1");
    datos.append("dias_pedido", "4");
    datos.set("dias_despacho_presente", "1");
    datos.set("es_importado_presente", "1");
    expect(cuerpoDeFicha(datos)).toEqual({
      contacto_nombre: "Ana Demo",
      contacto_telefono: null,
      plazo_declarado_dias_corridos: 7,
      costo_pedir_clp: 12500,
      cada_dias_habiles: null,
      forma_envio: "retiro",
      dias_pedido: [1, 4],
      dias_despacho: null,
      es_importado: false,
    });
  });

  it("muestra los valores de la tarjeta en palabras", () => {
    expect(valorLegible("plazo_declarado_dias_corridos", 7)).toBe("7 días corridos");
    expect(valorLegible("dias_pedido", [1, 4])).toBe("Lun, Jue");
    expect(valorLegible("costo_pedir_clp", 12000)).toBe(pesos(12000));
    expect(valorLegible("monto_minimo_clp", 0)).toBe("Sin monto mínimo");
    expect(valorLegible("forma_envio", "retiro")).toBe("Lo vas a buscar");
    expect(valorLegible("contacto_nombre", null)).toBe("Sin dato");
  });

  it("el RUT (opcional) va en el cuerpo y vacío se borra", () => {
    const con = new FormData();
    con.set("rut", " 76.123.451-K ");
    expect(cuerpoDeFicha(con)).toEqual({ rut: "76.123.451-K" });
    const vacio = new FormData();
    vacio.set("rut", "");
    expect(cuerpoDeFicha(vacio)).toEqual({ rut: null });
    expect(cuerpoDeFicha(new FormData())).toEqual({});
  });
});
