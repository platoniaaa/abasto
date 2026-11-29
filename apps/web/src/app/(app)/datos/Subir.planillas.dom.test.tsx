// @vitest-environment jsdom
// Las 4 planillas en orden con su avance, y el cálculo que corre solo cuando ya están las cuatro.
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

const calcularAhora = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn() }) }));
vi.mock("next/link", () => ({ default: ({ href, children, className }: { href: string; children: React.ReactNode; className?: string }) => <a href={href} className={className}>{children}</a> }));
vi.mock("../acciones", () => ({ calcular: vi.fn() }));
vi.mock("./acciones", () => ({ calcularAhora: () => calcularAhora() }));

import type { Tipo } from "./carga";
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
  document.body.replaceChildren();
  vi.unstubAllGlobals();
});

const NADA: Record<Tipo, number> = { proveedores: 0, productos: 0, ventas: 0, stock: 0 };
const boton = (texto: string) => [...contenedor.querySelectorAll("button")].find((b) => b.textContent === texto);
const pulsar = async (texto: string) => {
  await act(async () => boton(texto)?.click());
};

/** Una API que acepta todo: cada archivo se revisa y se confirma a la primera, con el tipo que se declaró. */
function apiQueAcepta() {
  const tipos: Record<string, string> = {};
  let creadas = 0;
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: { body?: string }) => {
    if (url === "/flujo/cargas/previas") {
      creadas += 1;
      tipos[`c${creadas}`] = (JSON.parse(init?.body ?? "{}") as { tipo: string }).tipo;
      return Response.json({ id: `c${creadas}`, partes: 1, parte_max_bytes: 1000 }, { status: 201 });
    }
    const id = url.split("/")[4];
    const analisis = { tipo: tipos[id], hojas: [], hoja: "H", fila_encabezado: 1, columnas: [{ posicion: 0, encabezado: "Fecha", campo: "fecha", origen: "plantilla", similitud: null, propuesto: null }], campos: [], faltantes: [], granularidad: null, filas_leidas: 1, total_errores: 0, errores: [], columnas_ignoradas: [], resumen: [], duplicados: [], vista_previa: [], lista_para_confirmar: true };
    if (url.endsWith("/analizar")) return Response.json({ estado: "lista", analisis });
    if (url.endsWith("/confirmar")) return Response.json({ estado: "confirmada", confirmada: true, resultado: { filas_guardadas: 3, resumen: [] } });
    return Response.json({});
  }));
}

async function elegir(nombres: string[]) {
  const entrada = contenedor.querySelector<HTMLInputElement>("#archivo") as HTMLInputElement;
  Object.defineProperty(entrada, "files", { value: nombres.map((n) => new File(["x"], n)), configurable: true });
  await act(async () => { entrada.dispatchEvent(new Event("change", { bubbles: true })); });
}

test("muestra las 4 planillas en el orden en que se cargan, cuál sigue y el avance «n de 4»", () => {
  act(() => raiz.render(<Subir cargados={NADA} />));
  const filas = [...contenedor.querySelectorAll(".datos-lista li")];
  expect(filas.map((li) => li.querySelector("strong")?.textContent)).toEqual(["Proveedores", "Productos", "Ventas", "Stock"]);
  expect(contenedor.querySelector(".datos-cuenta")?.textContent).toBe("0 de 4");
  expect(filas[0].getAttribute("aria-current")).toBe("step");
  expect(filas.map((li) => li.querySelector(".datos-lista__filas")?.textContent)).toEqual(["Sigue esta", "Falta", "Falta", "Falta"]);
  expect(filas[0].querySelector("a")?.getAttribute("href")).toBe("/flujo/archivo/cargas/plantillas/proveedores");
  expect(contenedor.textContent).toContain("Te faltan Proveedores, Productos, Ventas y Stock.");
  // Sin las cuatro no hay nada que calcular.
  expect(boton("Calcular y ver Inicio")).toBeUndefined();

  act(() => raiz.render(<Subir cargados={{ proveedores: 7, productos: 1200, ventas: 0, stock: 0 }} />));
  const despues = [...contenedor.querySelectorAll(".datos-lista li")];
  expect(contenedor.querySelector(".datos-cuenta")?.textContent).toBe("2 de 4");
  expect(contenedor.querySelector<HTMLProgressElement>(".datos-planillas__barra")?.value).toBe(2);
  expect(despues.map((li) => li.querySelector(".datos-lista__filas")?.textContent)).toEqual(["7 filas", "1.200 filas", "Sigue esta", "Falta"]);
  expect(despues.map((li) => li.className)).toEqual(["hecha", "hecha", "sigue", ""]);
  expect(contenedor.textContent).toContain("Te faltan Ventas y Stock.");
});

test("si se eligen las planillas juntas y desordenadas, se cargan en el orden correcto", async () => {
  apiQueAcepta();
  act(() => raiz.render(<Subir cargados={NADA} />));
  await elegir(["4_stock.csv", "3_ventas.csv", "otro.csv", "2_productos.csv", "1_proveedores.csv"]);
  const orden: string[] = [];
  for (let i = 0; i < 4; i++) {
    orden.push(contenedor.querySelector("#t-tipo")?.textContent ?? "");
    await pulsar("Subir y revisar");
    await pulsar("Confirmar y guardar");
  }
  expect(orden).toEqual(["¿Qué trae «1_proveedores.csv»?", "¿Qué trae «2_productos.csv»?", "¿Qué trae «3_ventas.csv»?", "¿Qué trae «4_stock.csv»?"]);
  // El que no dice qué es va al final, para que la persona lo indique.
  expect(contenedor.querySelector("#t-tipo")?.textContent).toBe("¿Qué trae «otro.csv»?");
});

test("al confirmar la planilla que faltaba, calcula solo y deja el botón Calcular como respaldo", async () => {
  apiQueAcepta();
  let terminar: (r: { ok: true }) => void = () => undefined;
  calcularAhora.mockReturnValueOnce(new Promise((r) => (terminar = r)));
  act(() => raiz.render(<Subir cargados={{ proveedores: 7, productos: 120, ventas: 5000, stock: 0 }} />));
  await elegir(["stock.csv"]);
  await pulsar("Subir y revisar");
  expect(calcularAhora).not.toHaveBeenCalled();
  await pulsar("Confirmar y guardar");
  expect(calcularAhora).toHaveBeenCalledTimes(1);
  // La página vuelve del servidor con las cuatro cargadas mientras corre el cálculo.
  act(() => raiz.render(<Subir cargados={{ proveedores: 7, productos: 120, ventas: 5000, stock: 120 }} />));
  expect(contenedor.querySelector("#t-calculo")?.textContent).toBe("Calculando qué comprar…");
  expect(boton("Calcular y ver Inicio")?.disabled).toBe(true);
  await act(async () => terminar({ ok: true }));
  expect(contenedor.querySelector("#t-calculo")?.textContent).toBe("Listo: ya calculé con estos datos");
  expect(contenedor.querySelector('a[href="/inicio"]')?.textContent).toBe("Ver qué comprar");
  expect(boton("Calcular y ver Inicio")?.disabled).toBe(false);
});

test("si todavía falta una planilla, o el archivo no se guardó, no calcula", async () => {
  apiQueAcepta();
  act(() => raiz.render(<Subir cargados={{ proveedores: 7, productos: 0, ventas: 0, stock: 0 }} />));
  await elegir(["productos.csv"]);
  await pulsar("Subir y revisar");
  await pulsar("Confirmar y guardar");
  expect(contenedor.textContent).toContain("Aceptado: «productos.csv».");
  expect(calcularAhora).not.toHaveBeenCalled();

  act(() => raiz.render(<Subir cargados={{ proveedores: 7, productos: 120, ventas: 5000, stock: 120 }} />));
  await elegir(["stock.csv"]);
  await pulsar("Saltar este archivo");
  expect(calcularAhora).not.toHaveBeenCalled();
});

test("con las cuatro ya cargadas, subir la carga del día vuelve a calcular; si el cálculo falla, lo dice y queda el botón", async () => {
  apiQueAcepta();
  calcularAhora.mockResolvedValueOnce({ ok: false, mensaje: "Abasto no responde en este momento." });
  act(() => raiz.render(<Subir cargados={{ proveedores: 7, productos: 120, ventas: 5000, stock: 120 }} />));
  expect(contenedor.querySelector("#t-calculo")?.textContent).toBe("Tus 4 planillas están cargadas");
  expect(contenedor.querySelector("#t-subir")?.textContent).toBe("Sube la carga del día");
  await elegir(["stock.csv"]);
  await pulsar("Subir y revisar");
  await pulsar("Confirmar y guardar");
  expect(calcularAhora).toHaveBeenCalledTimes(1);
  const alerta = contenedor.querySelector('.datos-calculo [role="alert"]')?.textContent ?? "";
  expect(alerta).toContain("No pude calcular solo.");
  expect(alerta).toContain("Abasto no responde en este momento.");
  expect(boton("Calcular y ver Inicio")?.disabled).toBe(false);
});
