import { describe, expect, it } from "vitest";

import { cuerpoDeProducto, type Producto, textoDeError, valoresDe, valoresDeProducto } from "./catalogo";

const formulario = (campos: [string, string][]) => {
  const datos = new FormData();
  for (const [k, v] of campos) datos.append(k, v);
  return datos;
};

const COMPLETO: [string, string][] = [
  ["clave", "c1"],
  ["codigo", " a1 "],
  ["descripcion", " Producto A "],
  ["costo_unitario_clp", "1.200,5"],
  ["unidad_base", ""],
  ["estado_ciclo_vida", "activo"],
  ["vida_util_dias_corridos", ""],
  ["es_critico", "on"],
  ["proveedor_id", "pv1"],
  ["moq", "6"],
  ["multiplo", ""],
  ["unidad_compra", "caja"],
  ["factor", "12"],
];

describe("cuerpoDeProducto", () => {
  it("al crear manda lo de la planilla, en número chileno, y deja la unidad de partida si va vacía", () => {
    expect(cuerpoDeProducto(formulario(COMPLETO), true)).toEqual({
      codigo: "a1",
      descripcion: "Producto A",
      costo_unitario_clp: 1200.5,
      estado_ciclo_vida: "activo",
      es_critico: true,
      es_fraccionable: false,
      es_estacional_declarado: false,
      vida_util_dias_corridos: null,
      proveedor_id: "pv1",
      moq: 6,
      multiplo: null,
      factor: 12,
      unidad_compra: "caja",
    });
  });

  it("sin proveedor no manda los datos de compra al crear", () => {
    const sin = COMPLETO.map(([k, v]): [string, string] => (k === "proveedor_id" ? [k, ""] : [k, v]));
    const cuerpo = cuerpoDeProducto(formulario(sin), true);
    expect(cuerpo).not.toHaveProperty("proveedor_id");
    expect(cuerpo).not.toHaveProperty("moq");
    expect(cuerpo).not.toHaveProperty("unidad_compra");
  });

  it("guardar sin tocar los números los deja igual: un costo con 3 decimales no se multiplica por 1.000", () => {
    // Un costo neto calculado como bruto / 1,19 queda con 3 decimales; un mínimo de 0,125 kg, igual.
    const producto = {
      descripcion: "Producto A",
      costo_unitario_clp: 1260.504,
      unidad_base: "kilo",
      estado_ciclo_vida: "activo",
      vida_util_dias_corridos: 1000,
      es_critico: false,
      es_fraccionable: true,
      es_estacional_declarado: false,
      proveedor_id: "pv1",
      moq: 0.125,
      multiplo: 1000.5,
      factor: 1000,
      unidad_compra: "saco",
    } as Producto;
    const valores = valoresDeProducto(producto);
    expect(valores.costo_unitario_clp).toEqual(["1260,504"]);
    expect(valores.moq).toEqual(["0,125"]);
    const campos = Object.entries(valores).flatMap(([k, vs]) => vs.map((v): [string, string] => [k, v]));
    // La persona solo marca «Es crítico» y aprieta Guardar.
    const cuerpo = cuerpoDeProducto(formulario([...campos, ["es_critico", "on"]]), false);
    expect(cuerpo).toMatchObject({ costo_unitario_clp: 1260.504, vida_util_dias_corridos: 1000, moq: 0.125, multiplo: 1000.5, factor: 1000, es_critico: true });
  });

  it("lee los números a la chilena: coma decimal y punto de miles", () => {
    const cuerpo = (costo: string) => cuerpoDeProducto(formulario([["costo_unitario_clp", costo]]), false).costo_unitario_clp;
    expect(cuerpo("1260,504")).toBe(1260.504);
    expect(cuerpo("1.000")).toBe(1000);
    expect(cuerpo("1.000,5")).toBe(1000.5);
  });

  it("al cambiar no manda el código y un dato obligatorio vacío va para que la API lo explique", () => {
    const cuerpo = cuerpoDeProducto(formulario([...COMPLETO.filter(([k]) => k !== "costo_unitario_clp"), ["costo_unitario_clp", ""]]), false);
    expect(cuerpo).not.toHaveProperty("codigo");
    expect(cuerpo.costo_unitario_clp).toBeNull();
    expect(cuerpo.unidad_base).toBe("");
  });
});

describe("textos y valores", () => {
  it("el error dice qué campo está mal", () => {
    expect(textoDeError({ mensaje: "Revisa los datos.", campos: [{ campo: "costo_unitario_clp", mensaje: "Debe ser mayor o igual a 0." }] })).toBe(
      "Costo unitario: Debe ser mayor o igual a 0.",
    );
    expect(textoDeError({ mensaje: "Ya tienes un producto con el código A1." })).toBe("Ya tienes un producto con el código A1.");
  });

  it("guarda lo escrito, también las casillas repetidas, sin la clave", () => {
    expect(valoresDe(formulario([["clave", "x"], ["dias_pedido", "1"], ["dias_pedido", "4"], ["nombre", "Uno"]]))).toEqual({
      dias_pedido: ["1", "4"],
      nombre: ["Uno"],
    });
  });

  it("un producto nuevo parte como en la planilla", () => {
    expect(valoresDeProducto(null)).toEqual({ unidad_base: ["unidad"], estado_ciclo_vida: ["activo"] });
  });
});
