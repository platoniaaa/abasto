import type { Breadcrumb } from "@sentry/nextjs";
import { expect, test } from "vitest";

import { opcionesSentryWeb } from "./monitoreo";

const DSN = "https://k@o1.ingest.us.sentry.io/1";

function filtrar(miga: Breadcrumb): Breadcrumb | null {
  const filtro = opcionesSentryWeb("pruebas", DSN, "1a2b3c4d")?.beforeBreadcrumb;
  if (!filtro) throw new Error("falta beforeBreadcrumb");
  return filtro(miga);
}

test("RF-OPS-003.CA2 · las migas de la consola no salen: pueden traer nombres de productos o empresas", () => {
  expect(filtrar({ category: "console", level: "log", message: "Proveedor Frutas del Valle sin precio" })).toBeNull();
});

test("RF-OPS-003.CA2 · las migas de clics y teclas no salen: el selector trae aria-label y title", () => {
  expect(filtrar({ category: "ui.click", message: 'button[aria-label="Borrar Harina Selecta 25 kg"]' })).toBeNull();
  expect(filtrar({ category: "ui.input", message: 'input[name="nombre"]' })).toBeNull();
});

test("RF-OPS-003.CA2 · las migas de navegación y de peticiones se conservan (el filtro del evento las limpia)", () => {
  const navegacion = { category: "navigation", data: { from: "/", to: "/compras" } };
  const peticion = { category: "fetch", data: { url: "/api/v1/compras", method: "GET", status_code: 500 } };
  expect(filtrar(navegacion)).toEqual(navegacion);
  expect(filtrar(peticion)).toEqual(peticion);
});
