// @vitest-environment jsdom
import type { ErrorEvent } from "@sentry/nextjs";
import { afterEach, expect, test } from "vitest";

import { etiquetarSolicitud, leerSolicitud } from "./monitoreo";

afterEach(() => {
  document.head.innerHTML = "";
});

test("RF-OPS-003.CA4 · como beforeSend, Sentry pasa la pista y el evento se etiqueta con el documento del navegador", () => {
  document.head.innerHTML = '<meta name="abasto-solicitud" content="3f2a">';
  const evento = { type: undefined, tags: { ruta: "/" } } as unknown as ErrorEvent;
  expect(etiquetarSolicitud(evento, { event_id: "x" }).tags).toEqual({ ruta: "/", solicitud_id: "3f2a" });
});

test("RF-OPS-003.CA4 · sin código publicado, el evento queda sin etiqueta", () => {
  const evento = { type: undefined } as ErrorEvent;
  expect(etiquetarSolicitud(evento).tags).toBeUndefined();
  expect(leerSolicitud(document)).toBeNull();
});
