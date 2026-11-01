import { expect, test } from "vitest";

import { textoFranja, textoPie } from "./ambiente";

test("RF-ARQ-011.CA5 · pie y franja", () => {
  expect(textoPie("1a2b3c4d5e6f")).toBe("Versión 1a2b3c4");
  expect([textoFranja("local"), textoFranja("ci"), textoFranja("pruebas"), textoFranja("produccion")]).toEqual([
    "Ambiente local",
    "Ambiente de CI",
    "Ambiente de pruebas",
    null,
  ]);
});
