import { createRequire } from "node:module";
import path from "node:path";
import { pathToFileURL } from "node:url";

import type { ErrorEvent, init } from "@sentry/nextjs";
import { expect, test } from "vitest";

import { antesDeEnviarWeb, etiquetarSolicitud, opcionesSentryWeb, origenDeEnvio, solicitudDeCabeceras } from "./monitoreo";

const DSN = "https://k@o1.ingest.us.sentry.io/1";
const SOLICITUD = "3f2a9c4e-1b7d-4e55-8a60-0d9c2f1b7a34";

test("RF-OPS-003.CA2 · el SDK no recoge cookies, cabeceras, cuerpos, consultas ni variables locales", () => {
  expect(opcionesSentryWeb("pruebas", DSN, "abc")).toMatchObject({
    dsn: DSN,
    dataCollection: {
      userInfo: false,
      cookies: false,
      httpHeaders: false,
      httpBodies: [],
      urlQueryParams: false,
      databaseQueryData: false,
      stackFrameVariables: false,
    },
    beforeSend: antesDeEnviarWeb,
  });
});

type DataCollection = NonNullable<Parameters<typeof init>[0]>["dataCollection"];

/**
 * `resolveDataCollectionOptions` del `@sentry/core` que usa `@sentry/nextjs`: la función con que el SDK completa
 * `dataCollection` con sus valores por defecto. No sale por la entrada pública del paquete, así que se carga por su ruta
 * dentro del paquete; si el SDK la mueve, la prueba falla en vez de pasar sin revisar nada.
 */
async function resolverConElSdk(opciones: DataCollection): Promise<Record<string, unknown>> {
  const desdeNextjs = createRequire(createRequire(import.meta.url).resolve("@sentry/nextjs"));
  const entrada = desdeNextjs.resolve("@sentry/core");
  const archivo = path.join(path.dirname(entrada), "utils", "data-collection", "resolveDataCollectionOptions.js");
  const modulo = (await import(pathToFileURL(archivo).href)) as {
    resolveDataCollectionOptions: (o: { dataCollection?: DataCollection }) => Record<string, unknown>;
  };
  return modulo.resolveDataCollectionOptions({ dataCollection: opciones });
}

/** Categorías que el SDK puede recoger y que no traen datos de la persona: las líneas del código fuente propio de cada marco. */
const CATEGORIAS_SIN_DATOS_PERSONALES: ReadonlySet<string> = new Set(["frameContextLines"]);

function apagada(valor: unknown): boolean {
  if (valor === false) return true;
  if (Array.isArray(valor)) return valor.length === 0;
  if (typeof valor === "object" && valor !== null) return Object.values(valor).every(apagada);
  return false;
}

test("RF-OPS-003.CA2 · ninguna categoría de datos del SDK queda encendida por defecto, tampoco una nueva", async () => {
  const opciones = opcionesSentryWeb("pruebas", DSN, "abc");
  const resueltas = await resolverConElSdk(opciones?.dataCollection);
  // Sin opciones el SDK recoge todo: así se comprueba que la resolución es la del SDK y no un objeto vacío.
  expect((await resolverConElSdk(undefined)).cookies).toBe(true);
  const encendidas = Object.entries(resueltas)
    .filter(([categoria, valor]) => !CATEGORIAS_SIN_DATOS_PERSONALES.has(categoria) && !apagada(valor))
    .map(([categoria]) => categoria);
  expect(encendidas).toEqual([]);
  expect(resueltas.mcp).toEqual({ inputs: false, outputs: false });
});

test("RF-OPS-003.CA4 · en el servidor, que no tiene documento, el evento pasa sin cambios y sin fallar", () => {
  const evento = { type: undefined, tags: { a: "1" } } as unknown as ErrorEvent;
  expect(typeof document).toBe("undefined");
  // Sentry llama a beforeSend(evento, pista): la pista no es un documento.
  expect(etiquetarSolicitud(evento, { event_id: "x" })).toBe(evento);
  expect(evento.tags).toEqual({ a: "1" });
});

test("RF-OPS-003.CA1 · el origen de envío sale del DSN, y un DSN ausente o inválido no da origen", () => {
  expect(origenDeEnvio(DSN)).toBe("https://o1.ingest.us.sentry.io");
  expect(origenDeEnvio("http://k@127.0.0.1:4010/1")).toBe("http://127.0.0.1:4010");
  const sinOrigen = [null, undefined, "", "no-es-url", "ftp://k@x.test/1"].map(origenDeEnvio);
  expect(sinOrigen).toEqual([null, null, null, null, null]);
});

test("RF-OPS-003.CA4 · el servidor toma el código de la solicitud de la cabecera que puso el proxy", () => {
  expect(solicitudDeCabeceras({ "x-abasto-solicitud": SOLICITUD })).toBe(SOLICITUD);
  expect(solicitudDeCabeceras({ "x-abasto-solicitud": [SOLICITUD, "otro"] })).toBe(SOLICITUD);
  expect(solicitudDeCabeceras({ "x-abasto-solicitud": "no-es-uuid" })).toBeNull();
  expect(solicitudDeCabeceras({})).toBeNull();
});
