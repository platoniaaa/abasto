// @vitest-environment jsdom
import type { ErrorEvent } from "@sentry/nextjs";
import { expect, test } from "vitest";

import { etiquetarSolicitud } from "./monitoreo";

test("RF-OPS-003.CA4 · el evento lleva el código", () => {
  const documento = new DOMParser().parseFromString('<meta name="abasto-solicitud" content="3f2a">', "text/html");
  expect(etiquetarSolicitud({ type: undefined } as ErrorEvent, documento).tags).toMatchObject({ solicitud_id: "3f2a" });
});
