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

test("revisión #36 · un enlace de afuera no pone texto propio como aviso; los de Abasto y los códigos cerrados sí pasan", () => {
  const falso = "https://web.test/inicio?ok=Tu%20cuenta%20fue%20bloqueada%2C%20llama%20al%20%2B56&vista=semana";
  const deAfuera = proxy(new NextRequest(falso, { headers: { "sec-fetch-site": "cross-site" } }));
  expect(deAfuera.status).toBe(303);
  expect(deAfuera.headers.get("Location")).toBe("https://web.test/inicio?vista=semana");
  expect(deAfuera.headers.get("Content-Security-Policy")).toBeTruthy();
  // Sin la cabecera (navegador antiguo, o escrita a mano en la barra) tampoco se confía.
  expect(proxy(new NextRequest(falso)).status).toBe(303);

  const deAbasto = proxy(new NextRequest(falso, { headers: { "sec-fetch-site": "same-origin" } }));
  expect(deAbasto.headers.get("Location")).toBeNull();
  const codigo = proxy(new NextRequest("https://web.test/restablecer?error=INVALID_TOKEN", { headers: { "sec-fetch-site": "cross-site" } }));
  expect(codigo.headers.get("Location")).toBeNull();
  const dosVeces = proxy(new NextRequest("https://web.test/plan?error=a&error=b", { headers: { "sec-fetch-site": "none" } }));
  expect(dosVeces.headers.get("Location")).toBe("https://web.test/plan");
});

test("cuarta vuelta (T45) · la página lee el aviso de la petición y la respuesta lo borra; un envío o un enlace ajeno no lo borra", () => {
  const conAviso = { cookie: `abasto_aviso=${encodeURIComponent(JSON.stringify({ ruta: "/registro", error: "x" }))}` };
  const r = proxy(new NextRequest("https://web.test/registro", { headers: conAviso }));
  expect(r.headers.get("x-middleware-request-cookie")).toContain("abasto_aviso=");
  expect(r.headers.getSetCookie().some((c) => /^abasto_aviso=;/.test(c) && /Expires=Thu, 01 Jan 1970/i.test(c))).toBe(true);
  // Con esta cabecera Next.js le quita la cookie a la misma página que tiene que mostrar el aviso, y nadie lo ve.
  expect(r.headers.get("x-middleware-set-cookie")).toBeNull();
  expect(proxy(new NextRequest("https://web.test/registro", { method: "POST", headers: conAviso })).headers.getSetCookie()).toEqual([]);
  expect(proxy(new NextRequest("https://web.test/registro")).headers.getSetCookie()).toEqual([]);
});

