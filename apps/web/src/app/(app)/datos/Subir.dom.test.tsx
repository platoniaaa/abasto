// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

const calcularAhora = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn() }) }));
vi.mock("next/link", () => ({ default: ({ href, children, className }: { href: string; children: React.ReactNode; className?: string }) => <a href={href} className={className}>{children}</a> }));
// Las acciones de servidor no corren en el navegador de la prueba: `calcular` es el botón de respaldo y `calcularAhora`, el cálculo que corre solo.
vi.mock("../acciones", () => ({ calcular: vi.fn() }));
vi.mock("./acciones", () => ({ calcularAhora: () => calcularAhora() }));

import { Subir } from "./Subir";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let contenedor: HTMLElement;
let raiz: Root;

beforeEach(() => {
  contenedor = document.body.appendChild(document.createElement("div"));
  raiz = createRoot(contenedor);
  calcularAhora.mockReset();
  calcularAhora.mockResolvedValue({ ok: true });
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

// --- Cargas que resisten un reinicio (docs/superpowers/specs/2026-11-27-robustez.md §1.5)

const INTERRUMPIDO = "Se cortó la revisión del archivo antes de terminar (por ejemplo, porque el servidor se reinició). No se guardó nada. Vuelve a revisarlo: no tienes que subirlo de nuevo. Si se corta otra vez, divídelo en archivos más chicos.";

async function subirVentas() {
  act(() => raiz.render(<Subir cargados={{ proveedores: 0, productos: 0, ventas: 0, stock: 0 }} />));
  const entrada = contenedor.querySelector<HTMLInputElement>("#archivo") as HTMLInputElement;
  Object.defineProperty(entrada, "files", { value: [new File(["x"], "ventas.csv")], configurable: true });
  await act(async () => { entrada.dispatchEvent(new Event("change", { bubbles: true })); });
  await pulsar("Subir y revisar");
}

test("si el análisis se interrumpió por un reinicio, ofrece revisarlo de nuevo sin subirlo otra vez", async () => {
  let creadas = 0;
  let analisis = 0;
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    if (url === "/flujo/cargas/previas") {
      creadas += 1;
      return Response.json({ id: "c1", partes: 1, parte_max_bytes: 1000 }, { status: 201 });
    }
    if (url.endsWith("/analizar")) {
      analisis += 1;
      return analisis === 1 ? Response.json({ estado: "analizando" }, { status: 202 }) : Response.json({ estado: "lista", analisis: ANALISIS });
    }
    if (url === "/flujo/cargas/previas/c1") return Response.json({ estado: "rechazada", interrumpida: true, analisis: null, mensaje_error: INTERRUMPIDO });
    return Response.json({});
  }));
  await subirVentas();
  expect(contenedor.querySelector('[role="alert"]')?.textContent).toContain(INTERRUMPIDO);
  expect(contenedor.textContent).not.toContain("Sin guardar");
  await pulsar("Revisar de nuevo");
  expect(analisis).toBe(2);
  expect(creadas).toBe(1); // el archivo quedó guardado en Abasto: no se sube de nuevo
  expect([...contenedor.querySelectorAll("button")].some((b) => b.textContent === "Confirmar y guardar")).toBe(true);
});

test("saltar un archivo interrumpido lo deja sin guardar y sigue", async () => {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    if (url === "/flujo/cargas/previas") return Response.json({ id: "c1", partes: 1, parte_max_bytes: 1000 }, { status: 201 });
    if (url.endsWith("/analizar")) return Response.json({ estado: "analizando" }, { status: 202 });
    if (url === "/flujo/cargas/previas/c1") return Response.json({ estado: "rechazada", interrumpida: true, analisis: null, mensaje_error: INTERRUMPIDO });
    return Response.json({});
  }));
  await subirVentas();
  await pulsar("Saltar este archivo");
  expect(contenedor.textContent).toContain("Sin guardar: «ventas.csv».");
});

test("mientras el servidor se reinicia sigue consultando, y muestra la carga cuando vuelve", async () => {
  vi.useFakeTimers();
  try {
    let consultas = 0;
    vi.stubGlobal("fetch", vi.fn(async (url: string) => {
      if (url === "/flujo/cargas/previas") return Response.json({ id: "c1", partes: 1, parte_max_bytes: 1000 }, { status: 201 });
      if (url.endsWith("/analizar")) return Response.json({ estado: "analizando" }, { status: 202 });
      if (url === "/flujo/cargas/previas/c1") {
        consultas += 1;
        if (consultas === 1) throw new TypeError("Failed to fetch"); // la red se cortó
        if (consultas === 2) return new Response("", { status: 503 }); // Render levantando el servicio
        return Response.json({ estado: "lista", analisis: ANALISIS });
      }
      return Response.json({});
    }));
    await subirVentas();
    for (let i = 0; i < 5 && consultas < 3; i += 1) await act(async () => { await vi.advanceTimersByTimeAsync(10_000); });
    expect(consultas).toBe(3);
    expect(contenedor.querySelector('[role="alert"]')).toBeNull();
    expect([...contenedor.querySelectorAll("button")].some((b) => b.textContent === "Confirmar y guardar")).toBe(true);
  } finally {
    vi.useRealTimers();
  }
});

test("si el servidor no vuelve en varios minutos, lo dice sin prometer lo que no sabe", async () => {
  vi.useFakeTimers();
  try {
    vi.stubGlobal("fetch", vi.fn(async (url: string) => {
      if (url === "/flujo/cargas/previas") return Response.json({ id: "c1", partes: 1, parte_max_bytes: 1000 }, { status: 201 });
      if (url.endsWith("/analizar")) return Response.json({ estado: "analizando" }, { status: 202 });
      if (url === "/flujo/cargas/previas/c1") return new Response("", { status: 502 });
      return Response.json({});
    }));
    await subirVentas();
    for (let i = 0; i < 40; i += 1) await act(async () => { await vi.advanceTimersByTimeAsync(10_000); });
    expect(contenedor.textContent).toContain("Perdimos la conexión con Abasto");
  } finally {
    vi.useRealTimers();
  }
});

test("«Revisar de nuevo» del segundo archivo no manda la hoja ni el mapeo del primero", async () => {
  let creadas = 0;
  const analisisDe: Record<string, unknown[]> = {};
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: { body?: string }) => {
    if (url === "/flujo/cargas/previas") {
      creadas += 1;
      return Response.json({ id: `c${creadas}`, partes: 1, parte_max_bytes: 1000 }, { status: 201 });
    }
    const id = url.split("/")[4];
    if (url.endsWith("/analizar")) {
      (analisisDe[id] ??= []).push(JSON.parse(init?.body ?? "{}"));
      if (id === "c1") return Response.json({ estado: "lista", analisis: { ...ANALISIS, hoja: "HojaDeA", fila_encabezado: 7 } });
      return analisisDe[id].length === 1 ? Response.json({ estado: "analizando" }, { status: 202 }) : Response.json({ estado: "lista", analisis: ANALISIS });
    }
    if (url.endsWith("/confirmar")) return Response.json({ estado: "confirmada", confirmada: true, resultado: { filas_guardadas: 1, resumen: [] } });
    if (url === "/flujo/cargas/previas/c2") return Response.json({ estado: "rechazada", interrumpida: true, analisis: null, mensaje_error: INTERRUMPIDO });
    return Response.json({});
  }));
  act(() => raiz.render(<Subir cargados={{ proveedores: 0, productos: 0, ventas: 0, stock: 0 }} />));
  const entrada = contenedor.querySelector<HTMLInputElement>("#archivo") as HTMLInputElement;
  Object.defineProperty(entrada, "files", { value: [new File(["x"], "ventas.csv"), new File(["y"], "ventas-b.csv")], configurable: true });
  await act(async () => { entrada.dispatchEvent(new Event("change", { bubbles: true })); });
  await pulsar("Subir y revisar");
  await pulsar("Confirmar y guardar");
  expect(contenedor.textContent).toContain("Aceptado: «ventas.csv».");
  await pulsar("Subir y revisar");
  expect(contenedor.textContent).toContain("No se terminó de revisar «ventas-b.csv»");
  await pulsar("Revisar de nuevo");
  expect(analisisDe.c2).toHaveLength(2);
  const reintento = analisisDe.c2[1] as Record<string, unknown>;
  expect(reintento.hoja).toBeUndefined();
  expect(reintento.fila_encabezado).toBeUndefined();
  expect(reintento.mapeo).toEqual({});
  expect([...contenedor.querySelectorAll("button")].some((b) => b.textContent === "Confirmar y guardar")).toBe(true);
});

test("la consulta tolera el 503 del proxy y el 500 sin mensaje cuando la API se cae, pero no un error de la API", async () => {
  vi.useFakeTimers();
  try {
    let consultas = 0;
    vi.stubGlobal("fetch", vi.fn(async (url: string) => {
      if (url === "/flujo/cargas/previas") return Response.json({ id: "c1", partes: 1, parte_max_bytes: 1000 }, { status: 201 });
      if (url.endsWith("/analizar")) return Response.json({ estado: "analizando" }, { status: 202 });
      if (url === "/flujo/cargas/previas/c1") {
        consultas += 1;
        if (consultas === 1) return Response.json({ error: { mensaje: "Abasto no responde en este momento." } }, { status: 503 });
        if (consultas === 2) return new Response("Internal Server Error", { status: 500 });
        return Response.json({ error: { mensaje: "Algo falló de nuestro lado." } }, { status: 500 });
      }
      return Response.json({});
    }));
    await subirVentas();
    for (let i = 0; i < 5 && consultas < 3; i += 1) await act(async () => { await vi.advanceTimersByTimeAsync(10_000); });
    expect(consultas).toBe(3);
    expect(contenedor.textContent).toContain("Algo falló de nuestro lado.");
  } finally {
    vi.useRealTimers();
  }
});

test("con las cuatro planillas arriba, «Elegir archivos» queda secundario (la principal es calcular)", () => {
  act(() => raiz.render(<Subir cargados={{ proveedores: 0, productos: 0, ventas: 0, stock: 0 }} />));
  expect(contenedor.querySelector('label[for="archivo"]')?.className).toBe("btn");
  act(() => raiz.render(<Subir cargados={{ proveedores: 3, productos: 12, ventas: 400, stock: 12 }} />));
  expect(contenedor.querySelector('label[for="archivo"]')?.className).toBe("btn sec2");
});
