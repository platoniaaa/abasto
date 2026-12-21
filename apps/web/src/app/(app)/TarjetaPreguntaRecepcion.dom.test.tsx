// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { mananaSantiago, type TarjetaRecepcion } from "../../lib/recepcion";
import { TarjetaPreguntaRecepcion } from "./TarjetaPreguntaRecepcion";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const TARJETA: TarjetaRecepcion = {
  orden_id: "oc-12",
  numero_oc: 12,
  revision: 3,
  texto: "¿Llegó el pedido N.º 12 de Proveedor Uno a Casa matriz?",
  tipo: "pregunta",
  alerta_fija: false,
  dias_sin_confirmar: 0,
  lineas: [{ linea_id: "l1", codigo: "AR-1", descripcion: "Producto Uno", unidad: "unidad", saldo_por_llegar: 48, tipo_linea: "reposicion" }],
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

const fijar = (campo: HTMLInputElement, valor: string) => {
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(campo, valor);
  campo.dispatchEvent(new Event("input", { bubbles: true }));
};
const cuerpo = (fetch: ReturnType<typeof vi.fn>, i = 0) => JSON.parse(String((fetch.mock.calls[i] as unknown as [string, RequestInit])[1].body)) as Record<string, unknown>;
const respuestaOk = (datos: object) => vi.fn(async () => new Response(JSON.stringify(datos), { status: 200 }));

test("muestra la pregunta con sus tres respuestas, sin salir del chat", () => {
  act(() => raiz.render(<TarjetaPreguntaRecepcion p={{ ...TARJETA, alerta_fija: true, dias_sin_confirmar: 7 }} />));
  expect(contenedor.textContent).toContain("¿Llegó el pedido N.º 12 de Proveedor Uno a Casa matriz?");
  expect(contenedor.textContent).toContain("Pedido sin confirmar hace 7 días");
  expect(boton("Llegó completo")).toBeDefined();
  expect(boton("Llegó parcial")).toBeDefined();
  expect(boton("No ha llegado")).toBeDefined();
  expect(contenedor.querySelector<HTMLInputElement>('input[type="date"]')?.value).toMatch(/^\d{4}-\d{2}-\d{2}$/);
});

test("«Llegó completo» manda el día en que llegó, no el de hoy", async () => {
  const fetch = respuestaOk({ estado_texto: "Cerrada", mensaje: "Listo.", seguimiento_disponible: false });
  vi.stubGlobal("fetch", fetch);
  act(() => raiz.render(<TarjetaPreguntaRecepcion p={TARJETA} />));
  act(() => fijar(contenedor.querySelector<HTMLInputElement>("#llego-oc-12")!, "2026-12-01"));
  await act(async () => boton("Llegó completo")?.click());
  expect(cuerpo(fetch)).toMatchObject({ respuesta: "completo", fecha_recepcion: "2026-12-01" });
});

test("«Llegó parcial» manda las cantidades que escribe la persona", async () => {
  const fetch = respuestaOk({ estado_texto: "Recepción parcial", mensaje: "Listo, registramos lo que llegó.", seguimiento_disponible: false });
  vi.stubGlobal("fetch", fetch);
  act(() => raiz.render(<TarjetaPreguntaRecepcion p={TARJETA} />));
  act(() => boton("Llegó parcial")?.click());
  expect(contenedor.textContent).toContain("Faltaban 48 unidad");
  act(() => fijar(contenedor.querySelector<HTMLInputElement>("#parcial-l1-oc-12")!, "10"));
  await act(async () => boton("Guardar lo que llegó")?.click());
  expect(cuerpo(fetch)).toMatchObject({ respuesta: "parcial", revision: 3, lineas: [{ linea_id: "l1", cantidad: "10" }] });
  expect(contenedor.textContent).toContain("Listo, registramos lo que llegó.");
});

test("«Llegó completo» llama /flujo con la revisión y la misma clave en cada intento", async () => {
  const fetch = vi
    .fn()
    .mockRejectedValueOnce(new Error("sin red"))
    .mockResolvedValueOnce(new Response(JSON.stringify({ estado_texto: "Cerrada", mensaje: "Listo, registramos el pedido N.º 12 como recibido completo.", seguimiento_disponible: false }), { status: 200 }));
  vi.stubGlobal("fetch", fetch);
  act(() => raiz.render(<TarjetaPreguntaRecepcion p={TARJETA} />));
  await act(async () => boton("Llegó completo")?.click());
  expect(contenedor.textContent).toContain("No pude conectarme. Prueba de nuevo.");
  await act(async () => boton("Llegó completo")?.click());
  expect(fetch).toHaveBeenCalledTimes(2);
  const cuerpos = fetch.mock.calls.map(([url, opciones]) => {
    expect(url).toBe("/flujo/recepciones/oc-12/responder");
    return JSON.parse(String((opciones as RequestInit).body)) as { revision: number; respuesta: string; clave: string };
  });
  expect(cuerpos[0]).toMatchObject({ revision: 3, respuesta: "completo" });
  expect(cuerpos[1].clave).toBe(cuerpos[0].clave);
  expect(contenedor.textContent).toContain("Listo, registramos el pedido N.º 12 como recibido completo.");
  expect(boton("Llegó completo")).toBeUndefined();
});

test("«No ha llegado» en un pedido atrasado ofrece el correo de seguimiento, sin enviarlo", async () => {
  const datos = { estado_texto: "Enviada", mensaje: "Anotado. Te volveremos a preguntar el próximo día hábil.", seguimiento_disponible: true };
  const fetch = vi.fn(async () => new Response(JSON.stringify(datos), { status: 200 }));
  vi.stubGlobal("fetch", fetch);
  act(() => raiz.render(<TarjetaPreguntaRecepcion p={TARJETA} />));
  act(() => boton("No ha llegado")?.click());
  const manana = mananaSantiago(); // el campo no admite fechas pasadas: una fecha fija vence
  act(() => fijar(contenedor.querySelector<HTMLInputElement>("#fecha-nueva-oc-12")!, manana));
  await act(async () => boton("Guardar")?.click());
  expect(JSON.parse(String((fetch.mock.calls[0] as unknown as [string, RequestInit])[1].body))).toMatchObject({ respuesta: "no_llego", fecha_nueva: manana });
  const enlace = [...contenedor.querySelectorAll("a")].find((a) => a.textContent === "Ver correo de seguimiento");
  expect(enlace?.getAttribute("href")).toBe("/abastin#t-seguimiento");
});
