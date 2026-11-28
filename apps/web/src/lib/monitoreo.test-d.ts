import type { init } from "@sentry/nextjs";
import { expectTypeOf, test } from "vitest";

import { opcionesSentryWeb } from "./monitoreo";

const DSN = "https://k@o1.ingest.us.sentry.io/1";

type Opciones = NonNullable<ReturnType<typeof opcionesSentryWeb>>;

test("RF-OPS-003.CA2 · las opciones de la web son las del SDK y se pasan a Sentry.init sin conversión", () => {
  expectTypeOf<Opciones>().toExtend<Parameters<typeof init>[0]>();
  expectTypeOf<Record<string, unknown>>().not.toExtend<Opciones>();
});

test("RF-OPS-003.CA2 · tsc revisa las claves de las opciones y de dataCollection", () => {
  const opciones = opcionesSentryWeb("pruebas", DSN, "abc");
  if (opciones === null) return;
  // @ts-expect-error `cookie` no es una clave de dataCollection (la del SDK es `cookies`)
  opciones.dataCollection = { cookie: false };
  // @ts-expect-error `tracesSampleRate` es un número
  opciones.tracesSampleRate = "1";
});

test("RF-OPS-003.CA2 · las categorías de dataCollection son las que revisa la web; una nueva del SDK obliga a decidir", () => {
  type Categorias = keyof NonNullable<NonNullable<Parameters<typeof init>[0]>["dataCollection"]>;
  expectTypeOf<Categorias>().toEqualTypeOf<
    | "userInfo"
    | "cookies"
    | "httpHeaders"
    | "httpBodies"
    | "urlQueryParams"
    | "graphQL"
    | "genAI"
    | "mcp"
    | "databaseQueryData"
    | "queues"
    | "stackFrameVariables"
    | "frameContextLines"
  >();
});
