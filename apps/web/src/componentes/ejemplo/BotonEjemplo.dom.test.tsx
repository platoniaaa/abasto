// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

const cargarPlanillaDeEjemplo = vi.fn();
const calcularAhora = vi.fn();
const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push, refresh: vi.fn() }) }));
vi.mock("next/link", () => ({ default: ({ href, children, className }: { href: string; children: React.ReactNode; className?: string }) => <a href={href} className={className}>{children}</a> }));
vi.mock("./acciones", () => ({ cargarPlanillaDeEjemplo: (...a: unknown[]) => cargarPlanillaDeEjemplo(...a) }));
vi.mock("../../app/(app)/datos/acciones", () => ({ calcularAhora: () => calcularAhora() }));

import { BotonEjemplo } from "./BotonEjemplo";
import { ElegirEjemplo } from "./ElegirEjemplo";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let contenedor: HTMLElement;
let raiz: Root;

beforeEach(() => {
  contenedor = document.body.appendChild(document.createElement("div"));
  raiz = createRoot(contenedor);
  cargarPlanillaDeEjemplo.mockReset();
  calcularAhora.mockReset();
  push.mockReset();
});

afterEach(() => {
  act(() => raiz.unmount());
  document.body.innerHTML = "";
});

const boton = (texto: string) => [...contenedor.querySelectorAll("button")].find((b) => b.textContent === texto);
const pulsar = async (texto: string) => {
  await act(async () => boton(texto)?.click());
};

/** Una promesa que se resuelve cuando la prueba lo decide: así se ve cada paso del avance. */
function pendiente<T>() {
  let resolver: (valor: T) => void = () => undefined;
  const promesa = new Promise<T>((r) => (resolver = r));
  return { promesa, resolver };
}

test("carga las cuatro planillas en orden, muestra el avance «n de 4», calcula y lleva a Inicio", async () => {
  const pasos = [pendiente<{ ok: true; filas: number }>(), pendiente<{ ok: true; filas: number }>(), pendiente<{ ok: true; filas: number }>(), pendiente<{ ok: true; filas: number }>()];
  const calculo = pendiente<{ ok: true }>();
  for (const p of pasos) cargarPlanillaDeEjemplo.mockReturnValueOnce(p.promesa);
  calcularAhora.mockReturnValueOnce(calculo.promesa);
  act(() => raiz.render(<BotonEjemplo rubro="repuestos" />));
  await pulsar("Ver el ejemplo de mi rubro");
  const textos = ["Cargando proveedores… 1 de 4", "Cargando productos… 2 de 4", "Cargando ventas… 3 de 4", "Cargando stock… 4 de 4"];
  for (const [i, texto] of textos.entries()) {
    expect(contenedor.querySelector('[role="status"]')?.textContent).toContain(texto);
    expect(contenedor.querySelector("progress")?.value).toBe(i);
    expect(boton("Ver el ejemplo de mi rubro")).toBeUndefined(); // no se puede apretar dos veces
    await act(async () => pasos[i].resolver({ ok: true, filas: 7 }));
  }
  expect(contenedor.textContent).toContain("Calculando qué comprar…");
  await act(async () => calculo.resolver({ ok: true }));
  expect(cargarPlanillaDeEjemplo.mock.calls).toEqual([["repuestos", "proveedores"], ["repuestos", "productos"], ["repuestos", "ventas"], ["repuestos", "stock"]]);
  expect(push).toHaveBeenCalledWith("/inicio");
  expect(contenedor.textContent).toContain("Listo. Te llevo a Inicio.");
});

test("si una planilla falla, dice cuál, qué quedó guardado y reintenta desde ahí sin repetir lo cargado", async () => {
  cargarPlanillaDeEjemplo
    .mockResolvedValueOnce({ ok: true, filas: 7 })
    .mockResolvedValueOnce({ ok: true, filas: 120 })
    .mockResolvedValueOnce({ ok: false, mensaje: "Ya usaste tus 4 cargas de este mes." })
    .mockResolvedValue({ ok: true, filas: 1 });
  calcularAhora.mockResolvedValue({ ok: true });
  act(() => raiz.render(<BotonEjemplo rubro="ferreteria" />));
  await pulsar("Ver el ejemplo de mi rubro");
  const alerta = contenedor.querySelector('[role="alert"]')?.textContent ?? "";
  expect(alerta).toContain("No pude cargar ventas del ejemplo.");
  expect(alerta).toContain("Ya usaste tus 4 cargas de este mes.");
  expect(alerta).toContain("Ya quedaron guardados proveedores y productos del ejemplo.");
  expect(alerta).toContain("EJEMPLO-");
  expect(push).not.toHaveBeenCalled();
  await pulsar("Reintentar");
  expect(cargarPlanillaDeEjemplo.mock.calls.map((c) => c[1])).toEqual(["proveedores", "productos", "ventas", "ventas", "stock"]);
  expect(push).toHaveBeenCalledWith("/inicio");
});

test("si falla la primera planilla no dice que quedó algo guardado, y un corte de red se explica", async () => {
  cargarPlanillaDeEjemplo.mockRejectedValueOnce(new TypeError("Failed to fetch"));
  act(() => raiz.render(<BotonEjemplo rubro="ferreteria" />));
  await pulsar("Ver el ejemplo de mi rubro");
  const alerta = contenedor.querySelector('[role="alert"]')?.textContent ?? "";
  expect(alerta).toContain("No pude cargar proveedores del ejemplo.");
  expect(alerta).toContain("Se cortó la conexión con Abasto.");
  expect(alerta).not.toContain("Ya quedaron guardados");
});

test("si el ejemplo quedó cargado pero el cálculo falla, lo dice y ofrece reintentar el cálculo o ir a Inicio", async () => {
  cargarPlanillaDeEjemplo.mockResolvedValue({ ok: true, filas: 1 });
  calcularAhora.mockResolvedValueOnce({ ok: false, mensaje: "Abasto no responde en este momento." }).mockResolvedValueOnce({ ok: true });
  act(() => raiz.render(<BotonEjemplo rubro="ferreteria" />));
  await pulsar("Ver el ejemplo de mi rubro");
  expect(contenedor.querySelector('[role="alert"]')?.textContent).toContain("El ejemplo quedó cargado, pero no pude calcular.");
  expect(contenedor.querySelector('a[href="/inicio"]')?.textContent).toBe("Ir a Inicio");
  await pulsar("Reintentar");
  expect(cargarPlanillaDeEjemplo).toHaveBeenCalledTimes(4); // no vuelve a subir las planillas
  expect(push).toHaveBeenCalledWith("/inicio");
});

test("para retomar un ejemplo a medias el botón dice lo que hace", () => {
  act(() => raiz.render(<BotonEjemplo rubro="ferreteria" retomar />));
  expect(boton("Terminar de cargar el ejemplo")).toBeDefined();
});

test("sin rubro conocido se elige entre ferretería y repuestos, y se carga el elegido", async () => {
  cargarPlanillaDeEjemplo.mockResolvedValue({ ok: true, filas: 1 });
  calcularAhora.mockResolvedValue({ ok: true });
  act(() => raiz.render(<ElegirEjemplo />));
  const opciones = [...contenedor.querySelectorAll<HTMLInputElement>('input[type="radio"]')];
  expect(opciones.map((o) => o.closest("label")?.textContent)).toEqual(["Ferretería", "Repuestos"]);
  expect(opciones[0].checked).toBe(true);
  await act(async () => opciones[1].click());
  await pulsar("Ver el ejemplo de mi rubro");
  expect(cargarPlanillaDeEjemplo.mock.calls[0]).toEqual(["repuestos", "proveedores"]);
});
