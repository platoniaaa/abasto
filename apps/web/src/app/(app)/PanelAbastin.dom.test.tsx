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
  return JSON.parse(llamado.mock.calls[0]?.[1].body ?? "{}") as { conversacion_id: string | null };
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

test("tope del mes: bloquea", async () => {
  abrir();
  await preguntar({ tope_alcanzado: true, texto: "No queda tope.", uso: { ...USO, alcanzado: true } });
  expect(contenedor.textContent).toContain("No queda tope.");
  expect(campo().disabled).toBe(true);
  expect(boton("Enviar")?.disabled).toBe(true);
});
