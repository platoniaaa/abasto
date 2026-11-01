import type { ErrorEvent } from "@sentry/nextjs";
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
