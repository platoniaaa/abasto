// @vitest-environment jsdom
import { expect, test } from "vitest";

import { leerConfiguracionDocumento } from "./configuracion";

const documentoCon = (metas: string) => new DOMParser().parseFromString(`<head>${metas}</head>`, "text/html");

test("RF-OPS-003.CA1 · el navegador lee la configuración que publicó el servidor", () => {
  const documento = documentoCon(
    '<meta name="abasto-ambiente" content="pruebas"><meta name="abasto-version" content="1a2b3c4d">' +
      '<meta name="abasto-sentry-dsn" content="https://k@o1.ingest.us.sentry.io/1">',
  );
  expect(leerConfiguracionDocumento(documento)).toEqual({
    ambiente: "pruebas",
    version: "1a2b3c4d",
    sentryDsn: "https://k@o1.ingest.us.sentry.io/1",
  });
  const sinDsn = documentoCon('<meta name="abasto-ambiente" content="local"><meta name="abasto-version" content="local">');
  expect(leerConfiguracionDocumento(sinDsn)).toEqual({ ambiente: "local", version: "local", sentryDsn: null });
});

test("RF-OPS-003.CA1 · sin configuración publicada, el navegador no inicia el monitoreo ni falla", () => {
  expect(leerConfiguracionDocumento(documentoCon(""))).toBeNull();
  const invalida = documentoCon('<meta name="abasto-ambiente" content="otro"><meta name="abasto-version" content="x">');
  expect(leerConfiguracionDocumento(invalida)).toBeNull();
});
