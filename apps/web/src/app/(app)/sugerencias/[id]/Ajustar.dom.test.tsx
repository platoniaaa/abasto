// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

vi.mock("../../acciones", () => ({ ajustar: vi.fn() }));

import { Ajustar } from "./Ajustar";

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

const AVISO = "Estás pidiendo más del doble de lo que sugiere Abasto. Es tu decisión; si nos cuentas por qué, aprendemos de tus compras.";

function escribir(input: HTMLInputElement, valor: string) {
  const fijar = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!;
  act(() => {
    fijar.call(input, valor);
    input.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

test("el motivo es opcional y sobre el doble de lo sugerido solo avisa", () => {
  act(() => raiz.render(<Ajustar id="s1" nombre="Producto Uno" cantidad={10} sugerido={10} resumen="10 para vender" />));
  const motivo = contenedor.querySelector<HTMLSelectElement>("#motivo")!;
  expect(contenedor.querySelector('label[for="motivo"]')?.textContent).toBe("Motivo (opcional)");
  expect(motivo.required).toBe(false);
  expect(contenedor.textContent).not.toContain(AVISO);
  escribir(contenedor.querySelector<HTMLInputElement>("#cantidad")!, "21");
  expect(contenedor.textContent).toContain(AVISO);
  escribir(contenedor.querySelector<HTMLInputElement>("#cantidad")!, "20");
  expect(contenedor.textContent).not.toContain(AVISO);
});
