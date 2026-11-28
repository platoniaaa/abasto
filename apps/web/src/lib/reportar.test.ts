import { beforeEach, expect, test, vi } from "vitest";

const capturar = vi.hoisted(() => vi.fn());
const cabeceras = new Headers();
vi.mock("@sentry/nextjs", () => ({ captureException: capturar }));
vi.mock("next/headers", () => ({ headers: async () => cabeceras }));

import { CABECERA_SOLICITUD, nuevaSolicitud } from "./monitoreo";
import { reportarError } from "./reportar";

beforeEach(() => capturar.mockReset());

test("el error atrapado llega al monitoreo con el código de la solicitud", async () => {
  const error = new TypeError("fetch failed");
  const codigo = nuevaSolicitud();
  cabeceras.set(CABECERA_SOLICITUD, codigo);
  await reportarError(error);
  expect(capturar).toHaveBeenCalledWith(error, { tags: { solicitud_id: codigo } });
});

test("sin un código con forma válida va sin etiqueta", async () => {
  cabeceras.set(CABECERA_SOLICITUD, "ana@ejemplo.cl");
  await reportarError(new Error("x"));
  expect(capturar).toHaveBeenCalledWith(expect.anything(), { tags: {} });
});

test("RF-ARQ-001.CA6 · reportar un error nunca causa otro", async () => {
  capturar.mockImplementationOnce(() => {
    throw new Error("SDK caído");
  });
  await expect(reportarError(new Error("x"))).resolves.toBeUndefined();
});
