// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { Subir } from "./Subir";

vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn() }) }));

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
  vi.unstubAllGlobals();
});

const PARES = "Actualizar solo los productos de este archivo (las demás se conservan)";
const ANALISIS = {
  tipo: "ventas", hojas: [], hoja: "Ventas", fila_encabezado: 1, columnas: [{ posicion: 0, encabezado: "Fecha", campo: "fecha", origen: "plantilla", similitud: null, propuesto: null }], campos: [], faltantes: [], granularidad: "dia",
  filas_leidas: 1, total_errores: 0, errores: [], columnas_ignoradas: [], resumen: [], duplicados: [], vista_previa: [],
  lista_para_confirmar: true,
};
const PENDIENTE = {
  ...ANALISIS,
  reemplazo_pendiente: true,
  reemplazo: { sucursales: [{ sucursal_id: "s1", texto: "Hay filas que se perderían." }], opciones: [{ valor: "pares", texto: PARES }] },
};

const pulsar = async (texto: string) => {
  await act(async () => [...contenedor.querySelectorAll("button")].find((b) => b.textContent === texto)?.click());
};

test("declara que sabe preguntar y, si la API pide elegir, muestra la pregunta sin dar errores", async () => {
  const confirmaciones: unknown[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: { method?: string; body?: string }) => {
    if (url === "/flujo/cargas/previas") return Response.json({ id: "c1", partes: 1, parte_max_bytes: 1000 }, { status: 201 });
    if (url.endsWith("/analizar")) return Response.json({ estado: "lista", analisis: ANALISIS });
    if (url.endsWith("/confirmar")) {
      confirmaciones.push(JSON.parse(init?.body ?? "{}"));
      return Response.json(confirmaciones.length === 1 ? { estado: "lista", confirmada: false } : { estado: "confirmada", confirmada: true, resultado: { filas_guardadas: 1, resumen: [] } });
    }
    if (url === "/flujo/cargas/previas/c1") return Response.json({ estado: "lista", analisis: PENDIENTE, resultado: null });
    return Response.json({});
  }));
  act(() => raiz.render(<Subir cargados={{ proveedores: 0, productos: 0, ventas: 0, stock: 0 }} />));
  const entrada = contenedor.querySelector<HTMLInputElement>("#archivo") as HTMLInputElement;
  Object.defineProperty(entrada, "files", { value: [new File(["x"], "ventas.csv")], configurable: true });
  await act(async () => { entrada.dispatchEvent(new Event("change", { bubbles: true })); });
  await pulsar("Subir y revisar");
  await pulsar("Confirmar y guardar");
  expect(contenedor.textContent).toContain("Hay filas que se perderían.");
  expect(contenedor.querySelector('[role="alert"]')).toBeNull();
  const radio = contenedor.querySelector<HTMLInputElement>('input[type="radio"]') as HTMLInputElement;
  expect(radio.checked).toBe(false);
  await act(async () => radio.click());
  await pulsar("Confirmar y guardar");
  expect(confirmaciones).toEqual([
    expect.objectContaining({ elige_reemplazo: true }),
    expect.objectContaining({ elige_reemplazo: true, reemplazar: "pares" }),
  ]);
  expect(contenedor.textContent).toContain("Guardé 1 filas.");
});

test("si la confirmación falla en segundo plano, muestra el motivo de la API", async () => {
  const motivo = "No pudimos terminar de revisar el archivo. Inténtalo de nuevo.";
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    if (url === "/flujo/cargas/previas") return Response.json({ id: "c1", partes: 1, parte_max_bytes: 1000 }, { status: 201 });
    if (url.endsWith("/analizar")) return Response.json({ estado: "lista", analisis: ANALISIS });
    if (url.endsWith("/confirmar")) return Response.json({ estado: "confirmando" }, { status: 202 });
    if (url === "/flujo/cargas/previas/c1") return Response.json({ estado: "lista", analisis: ANALISIS, resultado: null, mensaje_error: motivo });
    return Response.json({});
  }));
  act(() => raiz.render(<Subir cargados={{ proveedores: 0, productos: 0, ventas: 0, stock: 0 }} />));
  const entrada = contenedor.querySelector<HTMLInputElement>("#archivo") as HTMLInputElement;
  Object.defineProperty(entrada, "files", { value: [new File(["x"], "ventas.csv")], configurable: true });
  await act(async () => { entrada.dispatchEvent(new Event("change", { bubbles: true })); });
  await pulsar("Subir y revisar");
  await pulsar("Confirmar y guardar");
  expect(contenedor.querySelector('[role="alert"]')?.textContent).toContain(motivo);
  expect(contenedor.textContent).not.toContain("errores, así que no guardé");
});

test("si falla en segundo plano al confirmar con la pregunta ya hecha, muestra la falla en vez de repetir solo la pregunta", async () => {
  const motivo = "No pudimos terminar de revisar el archivo. Inténtalo de nuevo.";
  let intentos = 0;
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    if (url === "/flujo/cargas/previas") return Response.json({ id: "c1", partes: 1, parte_max_bytes: 1000 }, { status: 201 });
    if (url.endsWith("/analizar")) return Response.json({ estado: "lista", analisis: ANALISIS });
    if (url.endsWith("/confirmar")) {
      intentos += 1;
      return Response.json({ estado: "confirmando" }, { status: 202 });
    }
    // El análisis conserva la pregunta del primer intento: la falla del segundo manda sobre ella.
    if (url === "/flujo/cargas/previas/c1") return Response.json({ estado: "lista", analisis: PENDIENTE, resultado: null, mensaje_error: intentos > 1 ? motivo : null });
    return Response.json({});
  }));
  act(() => raiz.render(<Subir cargados={{ proveedores: 0, productos: 0, ventas: 0, stock: 0 }} />));
  const entrada = contenedor.querySelector<HTMLInputElement>("#archivo") as HTMLInputElement;
  Object.defineProperty(entrada, "files", { value: [new File(["x"], "ventas.csv")], configurable: true });
  await act(async () => { entrada.dispatchEvent(new Event("change", { bubbles: true })); });
  await pulsar("Subir y revisar");
  await pulsar("Confirmar y guardar");
  expect(contenedor.querySelector('[role="alert"]')).toBeNull();
  await act(async () => contenedor.querySelector<HTMLInputElement>('input[type="radio"]')?.click());
  await pulsar("Confirmar y guardar");
  expect(contenedor.querySelector('[role="alert"]')?.textContent).toContain(motivo);
  // La elección sigue puesta: puede reintentar sin empezar de nuevo.
  expect(contenedor.querySelector<HTMLInputElement>('input[type="radio"]')?.checked).toBe(true);
});

test("declara que sabe preguntar la fecha del stock y la envía al confirmar", async () => {
  const pregunta = "¿De qué fecha es este stock?";
  const stock = { ...ANALISIS, tipo: "stock", fecha_stock: { pregunta, maxima: "2026-11-26" } };
  const confirmaciones: unknown[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: { method?: string; body?: string }) => {
    if (url === "/flujo/cargas/previas") return Response.json({ id: "c1", partes: 1, parte_max_bytes: 1000 }, { status: 201 });
    if (url.endsWith("/analizar")) return Response.json({ estado: "lista", analisis: stock });
    if (url.endsWith("/confirmar")) {
      confirmaciones.push(JSON.parse(init?.body ?? "{}"));
      return Response.json(confirmaciones.length === 1 ? { estado: "lista", confirmada: false } : { estado: "confirmada", confirmada: true, resultado: { filas_guardadas: 1, resumen: [] } });
    }
    if (url === "/flujo/cargas/previas/c1") return Response.json({ estado: "lista", analisis: { ...stock, fecha_stock_pendiente: true }, resultado: null });
    return Response.json({});
  }));
  act(() => raiz.render(<Subir cargados={{ proveedores: 0, productos: 0, ventas: 0, stock: 0 }} />));
  const entrada = contenedor.querySelector<HTMLInputElement>("#archivo") as HTMLInputElement;
  Object.defineProperty(entrada, "files", { value: [new File(["x"], "stock.csv")], configurable: true });
  await act(async () => { entrada.dispatchEvent(new Event("change", { bubbles: true })); });
  await pulsar("Subir y revisar");
  const elegir = async (valor: string) => {
    await act(async () => {
      const campo = contenedor.querySelector<HTMLInputElement>('input[type="date"]') as HTMLInputElement;
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(campo, valor);
      campo.dispatchEvent(new Event("input", { bubbles: true }));
    });
  };
  await elegir("2026-11-20");
  await pulsar("Confirmar y guardar");
  // La API volvió a preguntar: se muestra sin errores y la fecha elegida sigue puesta.
  expect(contenedor.querySelector('[role="alert"]')).toBeNull();
  expect(contenedor.querySelector<HTMLInputElement>('input[type="date"]')?.value).toBe("2026-11-20");
  await pulsar("Confirmar y guardar");
  const esperado = expect.objectContaining({ elige_fecha_stock: true, fecha_stock: "2026-11-20" });
  expect(confirmaciones).toEqual([esperado, esperado]);
  expect(contenedor.textContent).toContain("Guardé 1 filas.");
});
