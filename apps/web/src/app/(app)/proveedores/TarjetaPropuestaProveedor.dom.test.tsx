// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { TarjetaPropuestaProveedor } from "./TarjetaPropuestaProveedor";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const PROPUESTA = {
  proveedor_id: "p1",
  proveedor: "Proveedor Uno",
  revision: 4,
  cambios: { plazo_declarado_dias_corridos: 7, costo_pedir_clp: 12000, dias_pedido: [1, 4] },
  errores: [],
};

let contenedor: HTMLElement;
let raiz: Root;

beforeEach(() => {
  contenedor = document.body.appendChild(document.createElement("div"));
  raiz = createRoot(contenedor);
});

afterEach(() => {
  act(() => raiz.unmount());
  document.body.innerHTML = "";
  vi.unstubAllGlobals();
});

const boton = (texto: string) => [...contenedor.querySelectorAll("button")].find((b) => b.textContent === texto);

test("muestra lo que va a guardar en palabras", () => {
  act(() => raiz.render(<TarjetaPropuestaProveedor p={PROPUESTA} />));
  const texto = contenedor.textContent ?? "";
  expect(texto).toContain("Esto voy a guardar en Proveedor Uno:");
  expect(texto).toContain("Plazo de entrega7 días corridos");
  expect(texto).toContain("Días en que le pidesLun, Jue");
  expect(boton("Guardar")).toBeDefined();
  expect(boton("Corregir")).toBeDefined();
});

test("Guardar llama el PATCH por /flujo con la revisión de la tarjeta", async () => {
  const fetch = vi.fn(async () => new Response(JSON.stringify({ mensaje: "Listo, quedó guardado en la ficha del proveedor." }), { status: 200 }));
  vi.stubGlobal("fetch", fetch);
  act(() => raiz.render(<TarjetaPropuestaProveedor p={PROPUESTA} />));
  await act(async () => boton("Guardar")?.click());
  expect(fetch).toHaveBeenCalledTimes(1);
  const [url, opciones] = fetch.mock.calls[0] as unknown as [string, RequestInit];
  expect(url).toBe("/flujo/proveedores/p1");
  expect(JSON.parse(String(opciones.body))).toEqual({ revision: 4, cambios: PROPUESTA.cambios });
  expect(contenedor.textContent).toContain("Listo, quedó guardado en la ficha del proveedor.");
  expect(boton("Guardar")).toBeUndefined();
});

test("Corregir no llama a nadie ni guarda", async () => {
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  act(() => raiz.render(<TarjetaPropuestaProveedor p={PROPUESTA} />));
  await act(async () => boton("Corregir")?.click());
  expect(fetch).not.toHaveBeenCalled();
  expect(contenedor.textContent).toContain("Dime qué corregir y te armo otra tarjeta. No guardé nada.");
});

test("con errores y sin cambios no ofrece Guardar", () => {
  act(() => raiz.render(<TarjetaPropuestaProveedor p={{ ...PROPUESTA, cambios: {}, errores: ["dias_pedido.0: Los días van de 1 (lunes) a 7 (domingo)."] }} />));
  expect(contenedor.textContent).toContain("Esto no lo puedo guardar así:");
  expect(boton("Guardar")).toBeUndefined();
});
