// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import type { Analisis, Opciones } from "./carga";
import { Revision } from "./Revision";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let contenedor: HTMLElement;
let raiz: Root;

beforeEach(() => {
  contenedor = document.body.appendChild(document.createElement("div"));
  raiz = createRoot(contenedor);
});

afterEach(() => {
  act(() => raiz.unmount());
  document.body.innerHTML = "";
});

const ANALISIS: Analisis = {
  tipo: "productos",
  hojas: [{ nombre: "Productos", filas: 12, reconoce: true }],
  hoja: "Productos",
  fila_encabezado: 5,
  columnas: [
    { posicion: 0, encabezado: "Cód. Artículo", campo: null, origen: "ninguno", similitud: null, propuesto: null },
    { posicion: 3, encabezado: "Unidad de venta", campo: null, origen: "similitud", similitud: 0.8, propuesto: "unidad" },
  ],
  campos: [
    { nombre: "codigo_producto", encabezado: "Código producto", obligatorio: true, ayuda: "" },
    { nombre: "unidad", encabezado: "Unidad", obligatorio: false, ayuda: "" },
  ],
  faltantes: ["Código producto"],
  granularidad: null,
  filas_leidas: 0,
  total_errores: 1,
  errores: [{ fila: 5, columna: "", mensaje: "Falta asignar: Código producto." }],
  columnas_ignoradas: [],
  resumen: ["Omitimos 1 fila de totales (fila 12)."],
  duplicados: [{ clave: "ab100", variantes: ["AB-100", "ab100"], filas: [2, 3], propuesto: "AB-100", existente: false }],
  vista_previa: [],
  lista_para_confirmar: false,
  opciones: { mapeo: {}, fusiones: [] },
};

function pintar(opciones: Opciones, alCambiar = vi.fn(), alConfirmar = vi.fn()) {
  act(() =>
    raiz.render(
      <Revision archivo="p.xlsx" analisis={ANALISIS} opciones={opciones} error={null} alCambiar={alCambiar} alRevisar={vi.fn()} alConfirmar={alConfirmar} alDescartar={vi.fn()} />,
    ),
  );
}

test("muestra la propuesta, lo que se limpió y los duplicados sin fusionar; no deja confirmar con faltantes", () => {
  const alCambiar = vi.fn();
  pintar({ mapeo: { "0": null, "3": null }, fusiones: [] }, alCambiar);
  expect(contenedor.textContent).toContain("se parece a Unidad (80%)");
  expect(contenedor.textContent).toContain("Omitimos 1 fila de totales");
  expect(contenedor.textContent).toContain("Falta elegir la columna de: Código producto");
  const confirmar = [...contenedor.querySelectorAll("button")].find((b) => b.textContent === "Confirmar y guardar");
  expect(confirmar?.disabled).toBe(true);
  const casilla = contenedor.querySelector<HTMLInputElement>("#dup-ab100");
  expect(casilla?.checked).toBe(false);
  act(() => [...contenedor.querySelectorAll("button")].find((b) => b.textContent === "Usar Unidad")?.click());
  expect(alCambiar).toHaveBeenCalledWith({ mapeo: { "0": null, "3": "unidad" }, fusiones: [] });
  act(() => casilla?.click());
  expect(alCambiar).toHaveBeenLastCalledWith({ mapeo: { "0": null, "3": null }, fusiones: [{ variantes: ["AB-100", "ab100"], destino: "AB-100" }] });
});
