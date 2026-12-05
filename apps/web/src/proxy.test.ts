import { NextRequest } from "next/server";
import { expect, test } from "vitest";

import { proxy } from "./proxy";

const UUID4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

test("RF-OPS-004.CA2 · proxy agrega X-Abasto-Solicitud", () => {
  const r = proxy(new NextRequest("https://web.test/"));
  expect(r.headers.get("X-Abasto-Solicitud")).toMatch(UUID4);
  expect(r.headers.get("x-middleware-request-x-abasto-solicitud")).toBe(r.headers.get("X-Abasto-Solicitud"));
});

test("el proxy pone la ruta pedida, sin consulta, para que el marco lleve a la persona al enlace del correo tras entrar", () => {
  const r = proxy(new NextRequest(`https://web.test/aprobar/${"t".repeat(40)}?canal=whatsapp`));
  expect(r.headers.get("x-middleware-request-x-abasto-ruta")).toBe(`/aprobar/${"t".repeat(40)}`);
});
