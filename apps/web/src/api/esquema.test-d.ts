import { expectTypeOf, test } from "vitest";

import type { components } from "./esquema";

test("RNF-API-001.CA3 · tipos generados conservan snake_case", () => {
  expectTypeOf<components["schemas"]["RespuestaSalud"]>().toEqualTypeOf<{
    estado: "ok";
    version: string;
    esquema: string;
  }>();
});

test("RF-API-008.CA3 · la sesión trae funciones, límites y uso de C6", () => {
  type Activa = NonNullable<components["schemas"]["RespuestaSesion"]["empresa_activa"]>;
  expectTypeOf<keyof Activa["limites"]>().toEqualTypeOf<"limite_sucursales" | "limite_usuarios" | "limite_productos">();
  expectTypeOf<NonNullable<Activa["uso"]>>().toEqualTypeOf<Activa["limites"]>();
  expectTypeOf<Activa["funciones"]["onboarding_conversacional"]>().toEqualTypeOf<boolean>();
  expectTypeOf<components["schemas"]["RespuestaSesion"]["terminos_pendientes"]>().toEqualTypeOf<boolean>();
});
