// @vitest-environment jsdom
import type { ErrorEvent } from "@sentry/nextjs";
import { afterEach, expect, test } from "vitest";

import { antesDeEnviarWeb, etiquetarSolicitud, leerSolicitud } from "./monitoreo";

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

test("RF-OPS-003.CA2 · RF-SEG-025.CA4 · RF-OPS-003.CA4 · beforeSend limpia los datos personales y deja el código de la solicitud", () => {
  document.head.innerHTML = '<meta name="abasto-solicitud" content="3f2a9c4e-1b7d-4e55-8a60-0d9c2f1b7a34">';
  const evento = {
    type: undefined,
    message: "falló para ana@abasto.test",
    exception: { values: [{ type: "Error", value: "RUT 12.345.678-5 no válido" }] },
    user: { email: "ana@abasto.test" },
  } as unknown as ErrorEvent;
  const enviado = antesDeEnviarWeb(evento, { event_id: "x" });
  expect(enviado.tags).toEqual({ solicitud_id: "3f2a9c4e-1b7d-4e55-8a60-0d9c2f1b7a34" });
  expect(enviado.message).toBe("falló para [correo]");
  expect(enviado.exception?.values?.[0]?.value).toBe("Error");
  expect(enviado.user).toBeUndefined();
});
