import { describe, expect, test } from "vitest";

import { type Campo, type Columna, faltantes, mapeoInicial, partes, problemaDeArchivo, repetidos, tipoDe } from "./carga";

const CAMPOS: Campo[] = [
  { nombre: "codigo_producto", encabezado: "Código producto", obligatorio: true, ayuda: "" },
  { nombre: "fecha", encabezado: "Fecha", obligatorio: false, ayuda: "" },
  { nombre: "periodo", encabezado: "Mes", obligatorio: false, ayuda: "" },
  { nombre: "cantidad", encabezado: "Cantidad", obligatorio: true, ayuda: "" },
];

describe("carga en dos pasos", () => {
  test("el tipo sale del nombre del archivo", () => {
    expect(tipoDe("Ventas_Octubre.CSV")).toBe("ventas");
    expect(tipoDe("maestro productos.xlsx")).toBe("productos");
    expect(tipoDe("exportacion.xlsx")).toBeNull();
  });

  test("formatos y tamaño antes de subir", () => {
    expect(problemaDeArchivo("v.xls", 10)).toContain("Guardar como");
    expect(problemaDeArchivo("v.pdf", 10)).toContain("CSV");
    expect(problemaDeArchivo("v.csv", 0)).toContain("vacío");
    expect(problemaDeArchivo("v.csv", 101 * 1024 * 1024)).toContain("100 MB");
    expect(problemaDeArchivo("v.txt", 10)).toBeNull();
  });

  test("las partes cubren el archivo sin huecos", () => {
    expect(partes(2_500_000, 1_000_000)).toEqual([
      { numero: 0, desde: 0, hasta: 1_000_000 },
      { numero: 1, desde: 1_000_000, hasta: 2_000_000 },
      { numero: 2, desde: 2_000_000, hasta: 2_500_000 },
    ]);
    expect(partes(10, 1_000_000)).toHaveLength(1);
  });

  test("faltantes y repetidos con el mapeo elegido", () => {
    const columnas: Columna[] = [
      { posicion: 0, encabezado: "SKU", campo: "codigo_producto", origen: "plantilla", similitud: null, propuesto: null },
      { posicion: 2, encabezado: "Unidades vendidas", campo: null, origen: "similitud", similitud: 0.8, propuesto: "cantidad" },
    ];
    const mapeo = mapeoInicial(columnas);
    expect(mapeo).toEqual({ "0": "codigo_producto", "2": null });
    expect(faltantes(CAMPOS, mapeo, "ventas")).toEqual(["Cantidad", "Fecha (o Mes)"]);
    expect(faltantes(CAMPOS, { ...mapeo, "2": "cantidad", "3": "periodo" }, "ventas")).toEqual([]);
    expect(repetidos({ "0": "cantidad", "1": "cantidad", "2": null })).toEqual(["cantidad"]);
  });
});
