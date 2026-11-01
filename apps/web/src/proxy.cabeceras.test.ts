import { NextRequest } from "next/server";
import { afterEach, expect, test, vi } from "vitest";

import { proxy } from "./proxy";

const UUID4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
const nonceDe = (politica: string | null) => /'nonce-([^']+)'/.exec(politica ?? "")?.[1];

afterEach(() => {
  vi.unstubAllEnvs();
});

test("RF-SEG-018.CA1 · cada petición lleva su nonce, en la respuesta y en la petición que ve Next.js", () => {
  const a = proxy(new NextRequest("https://web.test/"));
  const b = proxy(new NextRequest("https://web.test/"));
  const politicaA = a.headers.get("Content-Security-Policy");
  expect(politicaA).toContain("script-src 'self' 'nonce-");
  expect(nonceDe(politicaA)).not.toBe(nonceDe(b.headers.get("Content-Security-Policy")));
  expect(a.headers.get("x-middleware-request-content-security-policy")).toBe(politicaA);
  expect(a.headers.get("Strict-Transport-Security")).toBe("max-age=31536000; includeSubDomains");
});

test("RF-OPS-004.CA2 · el proxy no confía en el código que traiga el navegador", () => {
  const r = proxy(new NextRequest("https://web.test/", { headers: { "X-Abasto-Solicitud": "falso" } }));
  expect(r.headers.get("X-Abasto-Solicitud")).toMatch(UUID4);
  expect(r.headers.get("x-middleware-request-x-abasto-solicitud")).toBe(r.headers.get("X-Abasto-Solicitud"));
});

test("RF-SEG-018.CA1 · connect-src admite el monitoreo del arranque, y un DSN inválido no rompe la respuesta", () => {
  vi.stubEnv("NEXT_PUBLIC_SENTRY_DSN", "https://k@o1.ingest.us.sentry.io/1");
  expect(proxy(new NextRequest("https://web.test/")).headers.get("Content-Security-Policy")).toContain(
    "connect-src 'self' https://o1.ingest.us.sentry.io;",
  );
  vi.stubEnv("NEXT_PUBLIC_SENTRY_DSN", "no-es-url");
  expect(proxy(new NextRequest("https://web.test/")).headers.get("Content-Security-Policy")).toContain("connect-src 'self';");
});
