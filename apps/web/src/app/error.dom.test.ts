// @vitest-environment jsdom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import ErrorDePantalla from "./error";

const capturar = vi.hoisted(() => vi.fn());
vi.mock("@sentry/nextjs", () => ({ captureException: capturar }));

// React exige este indicador para esperar los efectos con `act`.
(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let contenedor: HTMLElement;

beforeEach(() => {
  capturar.mockClear();
  contenedor = document.body.appendChild(document.createElement("div"));
});

afterEach(() => {
  document.body.innerHTML = "";
  document.head.innerHTML = "";
});

async function mostrar(error: unknown): Promise<void> {
  await act(async () => {
    createRoot(contenedor).render(createElement(ErrorDePantalla, { error, retry: () => undefined }));
  });
}

test("RF-OPS-003.CA4 · la pantalla de error muestra el código de referencia y reporta el error", async () => {
  document.head.innerHTML = '<meta name="abasto-solicitud" content="3f2a">';
  const error = new Error("falla del cliente");
  await mostrar(error);
  expect(contenedor.textContent).toContain("Algo falló de nuestro lado. Código de referencia: 3f2a.");
  expect(capturar).toHaveBeenCalledWith(error);
});

test("RF-OPS-003.CA4 · un error del servidor, que ya reportó onRequestError, no se reporta de nuevo", async () => {
  document.head.innerHTML = '<meta name="abasto-solicitud" content="3f2a">';
  await mostrar(Object.assign(new Error("error del servidor"), { digest: "123" }));
  expect(contenedor.textContent).toContain("Código de referencia: 3f2a.");
  expect(capturar).not.toHaveBeenCalled();
});
