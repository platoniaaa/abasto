import { expectTypeOf, test } from "vitest";

import type { components } from "./esquema";

test("RNF-API-001.CA3 · tipos generados conservan snake_case", () => {
  expectTypeOf<components["schemas"]["RespuestaSalud"]>().toEqualTypeOf<{
    estado: "ok";
    version: string;
    esquema: string;
  }>();
});
