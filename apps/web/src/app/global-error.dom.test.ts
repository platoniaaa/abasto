// @vitest-environment jsdom
import { act, createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import ErrorGlobal from "./global-error";

const capturar = vi.hoisted(() => vi.fn());
vi.mock("@sentry/nextjs", () => ({ captureException: capturar }));

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

beforeEach(() => capturar.mockClear());

afterEach(() => {
  document.head.innerHTML = "";
});

test("RF-OPS-003.CA4 · si falla el diseño raíz, la pantalla trae su propio documento y el mensaje de siempre", () => {
  const html = renderToStaticMarkup(createElement(ErrorGlobal, { error: new Error("x"), retry: () => undefined }));
  expect(html).toMatch(/^<html lang="es-CL">/);
  expect(html).toContain("Algo falló de nuestro lado.");
  expect(html).toContain("Intentar de nuevo");
});

test("RF-OPS-003.CA4 · el error del navegador en el diseño raíz se reporta con el código, si el documento lo tiene", async () => {
  document.head.innerHTML = '<meta name="abasto-solicitud" content="3f2a">';
  const error = new Error("falla del diseño");
  const { createRoot } = await import("react-dom/client");
  const contenedor = document.createElement("div");
  await act(async () => {
    createRoot(contenedor).render(createElement(ErrorGlobal, { error, retry: () => undefined }));
  });
  expect(capturar).toHaveBeenCalledWith(error);
  expect(contenedor.textContent).toContain("Código de referencia: 3f2a.");
});

test("RF-OPS-003.CA4 · un error del servidor, que ya reportó onRequestError, no se reporta de nuevo", async () => {
  const { createRoot } = await import("react-dom/client");
  const contenedor = document.createElement("div");
  await act(async () => {
    createRoot(contenedor).render(createElement(ErrorGlobal, { error: Object.assign(new Error("s"), { digest: "1" }), retry: () => undefined }));
  });
  expect(capturar).not.toHaveBeenCalled();
});
