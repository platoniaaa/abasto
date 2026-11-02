import { expect, test } from "vitest";

import configuracion from "../next.config";

test("RF-SEG-018.CA1 · los archivos estáticos que el proxy no cubre salen con las cabeceras de seguridad", async () => {
  const reglas = (await configuracion.headers?.()) ?? [];
  const cabeceras = Object.fromEntries(reglas.flatMap((r) => r.headers.map((h) => [h.key, h.value])));
  expect(cabeceras["Strict-Transport-Security"]).toBe("max-age=31536000; includeSubDomains");
  expect(cabeceras["X-Content-Type-Options"]).toBe("nosniff");
  expect(cabeceras["Referrer-Policy"]).toBe("strict-origin-when-cross-origin");
  expect(cabeceras["Permissions-Policy"]).toContain("camera=()");
  // La política con nonce solo la pone el proxy: una estática no sería válida para ninguna petición.
  expect(cabeceras["Content-Security-Policy"]).toBeUndefined();
  const fuentes = reglas.map((r) => r.source);
  expect(fuentes).toContain("/:path*");
});
