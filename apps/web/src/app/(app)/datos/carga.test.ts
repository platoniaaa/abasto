import { describe, expect, test } from "vitest";

import { type Campo, type Columna, enumerar, faltantes, mapeoInicial, ordenarPorTipo, partes, problemaDeArchivo, repetidos, textoDuplicado, tipoDe } from "./carga";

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
    expect(problemaDeArchivo("v.xls", 10)).toBeNull();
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

  test("los archivos elegidos juntos se ordenan como hay que cargarlos; los que no dicen qué son van al final", () => {
    const nombres = (lista: { name: string }[]) => lista.map((a) => a.name);
    const elegidos = ["stock nov.xlsx", "Ventas_2026.csv", "exportacion.xlsx", "maestro productos.xlsx", "ventas_2025.csv", "proveedores.csv"].map((name) => ({ name }));
    expect(nombres(ordenarPorTipo(elegidos))).toEqual(["proveedores.csv", "maestro productos.xlsx", "Ventas_2026.csv", "ventas_2025.csv", "stock nov.xlsx", "exportacion.xlsx"]);
    expect(nombres(elegidos)[0]).toBe("stock nov.xlsx"); // no cambia la lista original
  });

  test("lo que falta se dice de corrido", () => {
    expect(enumerar([])).toBe("");
    expect(enumerar(["Stock"])).toBe("Stock");
    expect(enumerar(["Ventas", "Stock"])).toBe("Ventas y Stock");
    expect(enumerar(["Productos", "Ventas", "Stock"])).toBe("Productos, Ventas y Stock");
  });
});

describe("códigos que parecen el mismo", () => {
  test("solo mayúsculas y minúsculas: lo dice así", () => {
    expect(textoDuplicado({ variantes: ["20 BXO5W30AA", "20 bxo5w30aa"], propuesto: "20 BXO5W30AA", existente: false })).toBe(
      "«20 BXO5W30AA» y «20 bxo5w30aa» son el mismo producto escrito con mayúsculas y minúsculas distintas; los junto como «20 BXO5W30AA».",
    );
  });
  test("espacios, guiones o ceros: lo dice distinto y avisa si ya está en Abasto", () => {
    expect(textoDuplicado({ variantes: ["00A-12", "A12"], propuesto: "A12", existente: true })).toBe(
      "«00A-12» y «A12» parecen el mismo producto escrito distinto (con espacios, guiones o ceros de más); los junto como «A12», que ya está en Abasto.",
    );
  });
});
