import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "vitest";

import { REGIONES, esCodigoRegion } from "./regiones";

test("las 16 regiones y sus nombres son los mismos que usa la API (01 RF-PLAT-020.CA2)", () => {
  const fuente = readFileSync(join("..", "api", "src", "abasto_api", "regiones.py"), "utf-8");
  const enLaApi = Object.fromEntries([...fuente.matchAll(/"(CL-[A-Z]{2,3})": "([^"]+)"/g)].map((x) => [x[1], x[2]]));
  expect(REGIONES).toEqual(enLaApi);
  expect(Object.keys(REGIONES)).toHaveLength(16);
});

test("solo acepta códigos de la lista, no propiedades heredadas", () => {
  expect(esCodigoRegion("CL-RM")).toBe(true);
  expect(esCodigoRegion("CL-XX")).toBe(false);
  expect(esCodigoRegion("toString")).toBe(false);
  expect(esCodigoRegion("")).toBe(false);
});
