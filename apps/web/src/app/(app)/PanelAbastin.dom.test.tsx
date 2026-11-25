// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { abrirAbastin, PanelAbastin } from "./PanelAbastin";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const USO = { usado_usd: 1, tope_usd: 2, fraccion: 0.5, aviso: false, alcanzado: false };
const BASE = { disponible: true, texto: "", herramientas: [], aprobaciones: [], conversacion_id: null, tope_alcanzado: false, sin_cupo: null, uso: USO };

let contenedor: HTMLElement;
let raiz: Root;

beforeEach(() => {
  contenedor = document.body.appendChild(document.createElement("div"));
  raiz = createRoot(contenedor);
  Element.prototype.scrollTo = vi.fn() as never;
});

afterEach(() => {
  act(() => raiz.unmount());
  document.body.innerHTML = "";
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

const campo = () => contenedor.querySelector("textarea") as HTMLTextAreaElement;
const boton = (texto: string) => [...contenedor.querySelectorAll("button")].find((b) => b.textContent === texto);

async function preguntar(respuesta: object, pregunta = "¿Cuánto compro?") {
  const llamado = vi.fn<(ruta: string, opciones: { body: string }) => Promise<unknown>>(async () => ({ ok: true, json: async () => ({ ...BASE, ...respuesta }) }));
  vi.stubGlobal("fetch", llamado);
  act(() => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(campo(), pregunta);
    campo().dispatchEvent(new Event("input", { bubbles: true }));
  });
  await act(async () => boton("Enviar")?.click());
  return JSON.parse(llamado.mock.calls[0]?.[1].body ?? "{}") as { conversacion_id: string | null; mensaje_cliente_id: string };
}

function abrir() {
  act(() => raiz.render(<PanelAbastin avisoInicial={null} usoInicial={USO} />));
  act(() => abrirAbastin());
}

test("otra pregunta en curso: lo dice, deja la pregunta escrita y se puede volver a enviar", async () => {
  abrir();
  await preguntar({ sin_cupo: "en_curso", texto: "Hay otra pregunta en curso." });
  expect(contenedor.textContent).toContain("Hay otra pregunta en curso.");
  expect(contenedor.textContent).not.toContain("no le queda tope");
  expect(campo().disabled).toBe(false);
  expect(campo().value).toBe("¿Cuánto compro?");
  expect(boton("Enviar")?.disabled).toBe(false);
  expect(boton("Empezar una conversación nueva")).toBeUndefined();
  await preguntar({ texto: "Compra 24." });
  expect(contenedor.textContent).toContain("Compra 24.");
  expect(contenedor.textContent).not.toContain("Hay otra pregunta en curso.");
});

test("conversación larga: ofrece una nueva con la misma pregunta, sin bloquear", async () => {
  abrir();
  await preguntar({ texto: "Hola.", conversacion_id: "c1" }, "Hola");
  expect((await preguntar({ sin_cupo: "larga", texto: "Esta conversación ya es larga." })).conversacion_id).toBe("c1");
  expect(campo().disabled).toBe(false);
  act(() => boton("Empezar una conversación nueva")?.click());
  expect(contenedor.textContent).not.toContain("Esta conversación ya es larga.");
  expect(campo().value).toBe("¿Cuánto compro?");
  expect((await preguntar({ texto: "Compra 24." })).conversacion_id).toBeNull();
});

test("reintentar tras «en curso» sigue la misma conversación con el mismo id; una pregunta distinta lleva otro", async () => {
  abrir();
  const primera = await preguntar({ sin_cupo: "en_curso", texto: "Hay otra pregunta en curso.", conversacion_id: "c1" });
  const otra = await preguntar({ sin_cupo: "en_curso", texto: "Hay otra pregunta en curso.", conversacion_id: "c1" });
  expect(otra).toMatchObject({ conversacion_id: "c1", mensaje_cliente_id: primera.mensaje_cliente_id });
  const distinta = await preguntar({ texto: "Compra 24.", conversacion_id: "c1" }, "¿Y mañana?");
  expect(distinta.conversacion_id).toBe("c1");
  expect(distinta.mensaje_cliente_id).not.toBe(primera.mensaje_cliente_id);
  // Respondida, la misma pregunta otra vez es una pregunta nueva.
  expect((await preguntar({ texto: "Compra 12." }, "¿Y mañana?")).mensaje_cliente_id).not.toBe(distinta.mensaje_cliente_id);
});

test("si se corta la conexión, la pregunta queda escrita y se reintenta con el mismo id", async () => {
  abrir();
  const cortada = vi.fn<(ruta: string, opciones: { body: string }) => Promise<unknown>>(async () => Promise.reject(new TypeError("red")));
  vi.stubGlobal("fetch", cortada);
  act(() => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(campo(), "¿Cuánto compro?");
    campo().dispatchEvent(new Event("input", { bubbles: true }));
  });
  await act(async () => boton("Enviar")?.click());
  expect(campo().value).toBe("¿Cuánto compro?");
  const id = (JSON.parse(cortada.mock.calls[0]?.[1].body ?? "{}") as { mensaje_cliente_id: string }).mensaje_cliente_id;
  expect((await preguntar({ texto: "Compra 24." })).mensaje_cliente_id).toBe(id);
  expect(contenedor.querySelectorAll(".msg.yo")).toHaveLength(1);
});

/** Envía la pregunta y responde, en orden, cada `fetch`; `null` es el corte del servidor (504 sin JSON). La última se repite. */
async function conEspera(respuestas: (object | null)[]) {
  vi.useFakeTimers();
  let n = 0;
  const llamado = vi.fn<(ruta: string, opciones: { body: string }) => Promise<unknown>>(async (ruta) => {
    if (ruta !== "/flujo/abastin") return { ok: true, json: async () => [] };
    const r = respuestas[Math.min(n++, respuestas.length - 1)];
    if (r === null) return { ok: false, status: 504, json: async () => Promise.reject(new SyntaxError("html")) };
    return { ok: true, status: 200, json: async () => ({ ...BASE, ...r }) };
  });
  vi.stubGlobal("fetch", llamado);
  act(() => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(campo(), "¿Cuánto compro?");
    campo().dispatchEvent(new Event("input", { bubbles: true }));
  });
  await act(async () => boton("Enviar")?.click());
  return { llamado, ids: () => new Set(llamado.mock.calls.map((c) => (JSON.parse(c[1].body) as { mensaje_cliente_id: string }).mensaje_cliente_id)) };
}

const RESPONDIENDO = { respondiendo: true, sin_cupo: "en_curso", texto: "Sigo con tu pregunta.", conversacion_id: "c1" };

test("si el servidor corta o la pregunta sigue en curso, el panel espera con el mismo id hasta la respuesta", async () => {
  abrir();
  const { llamado, ids } = await conEspera([null, RESPONDIENDO, { texto: "Compra 24." }]);
  expect(contenedor.textContent).toContain("Abastín está revisando");
  await act(async () => vi.advanceTimersByTimeAsync(60_000));
  expect(contenedor.textContent).toContain("Compra 24.");
  expect(llamado).toHaveBeenCalledTimes(3);
  expect(ids().size).toBe(1);
  expect(contenedor.querySelectorAll(".msg.yo")).toHaveLength(1);
});

test("si nunca termina, deja de esperar y ofrece volver a enviarla", async () => {
  abrir();
  const { ids } = await conEspera([RESPONDIENDO]);
  await act(async () => vi.advanceTimersByTimeAsync(600_000));
  expect(contenedor.textContent).toContain("Sigo con tu pregunta.");
  expect(campo().value).toBe("¿Cuánto compro?");
  expect(boton("Enviar")?.disabled).toBe(false);
  expect(ids().size).toBe(1);
});

test("al empezar otra conversación deja de esperar la anterior", async () => {
  abrir();
  const { llamado } = await conEspera([RESPONDIENDO, { texto: "Compra 24." }]);
  await act(async () => boton("Conversaciones")?.click());
  act(() => boton("Nueva conversación")?.click());
  llamado.mockClear();
  await act(async () => vi.advanceTimersByTimeAsync(600_000));
  expect(llamado).not.toHaveBeenCalled();
  expect(contenedor.textContent).not.toContain("Compra 24.");
  expect(contenedor.textContent).not.toContain("Abastín está revisando");
});

test("larga en una conversación nueva: no propone otra igual", async () => {
  abrir();
  await preguntar({ sin_cupo: "larga", texto: "Prueba con una pregunta más corta.", conversacion_id: "c1" });
  expect(boton("Empezar una conversación nueva")).toBeUndefined();
  expect(campo().value).toBe("¿Cuánto compro?");
  expect((await preguntar({ sin_cupo: "larga", texto: "Prueba con una pregunta más corta.", conversacion_id: "c1" })).conversacion_id).toBe("c1");
  expect(boton("Empezar una conversación nueva")).toBeUndefined();
});

test("la conversación nueva que se propone lleva otro id", async () => {
  abrir();
  await preguntar({ texto: "Hola.", conversacion_id: "c1" }, "Hola");
  const larga = await preguntar({ sin_cupo: "larga", texto: "Es larga.", conversacion_id: "c1" });
  act(() => boton("Empezar una conversación nueva")?.click());
  const nueva = await preguntar({ texto: "Compra 24.", conversacion_id: "c2" });
  expect(nueva.conversacion_id).toBeNull();
  expect(nueva.mensaje_cliente_id).not.toBe(larga.mensaje_cliente_id);
});

test("tope del mes: bloquea", async () => {
  abrir();
  await preguntar({ tope_alcanzado: true, texto: "No queda tope.", uso: { ...USO, alcanzado: true } });
  expect(contenedor.textContent).toContain("No queda tope.");
  expect(campo().disabled).toBe(true);
  expect(boton("Enviar")?.disabled).toBe(true);
});
