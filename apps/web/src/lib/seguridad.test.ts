import { expect, test } from "vitest";

import { cabecerasSeguridad } from "./seguridad";

test("RF-SEG-018.CA1 · RF-SEG-018.CA7 · cabeceras de seguridad, sin guiones de terceros", () => {
  const c = cabecerasSeguridad({ nonce: "abc", origenesConexion: ["https://o1.ingest.us.sentry.io"] });
  for (const parte of [
    "default-src 'self'",
    "script-src 'self' 'nonce-abc'",
    "connect-src 'self' https://o1.ingest.us.sentry.io",
    "img-src 'self' data: blob:",
    "frame-ancestors 'none'",
    "form-action 'self'",
  ])
    expect(c["Content-Security-Policy"]).toContain(parte);
  expect(c).toMatchObject({
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
  });
});
