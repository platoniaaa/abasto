import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { RUTAS_PERMITIDAS, RUTAS_SOLO_SERVIDOR, rutaPermitida } from "./rutas";

const paquetes = JSON.parse(readFileSync(new URL("../../../../../package-lock.json", import.meta.url), "utf8")).packages as Record<string, { version: string }>;
const version = (paquetes["node_modules/better-auth"] ?? paquetes["apps/web/node_modules/better-auth"]).version;
const listado = readFileSync(new URL(`../../../pruebas/rutas_better_auth_${version}.txt`, import.meta.url), "utf8");
const DEL_LISTADO = listado
  .split("\n")
  .map((linea) => linea.split("\t"))
  .filter((celdas) => celdas.length === 3 && celdas[1].startsWith("/"))
  .map(([metodos, ruta, nombre]) => ({ metodos: metodos.split(","), ruta, nombre }));

describe("RF-SEG-033.CA1 · lista cerrada de rutas de Better Auth (con las cuatro de la 2FA de B10)", () => {
  it("RF-SEG-033.CA1, RF-BD-026.CA5 · son exactamente estas 22 rutas", () => {
    expect(RUTAS_PERMITIDAS.map((r) => `${r.metodo} ${r.ruta}`)).toEqual([
      "POST /sign-up/email", "POST /sign-in/email", "POST /sign-in/social", "GET /callback/google", "POST /sign-out",
      "GET /get-session", "GET /verify-email", "POST /send-verification-email", "POST /request-password-reset",
      "GET /reset-password/:token", "POST /reset-password", "POST /change-password", "POST /organization/set-active",
      "GET /list-sessions", "POST /revoke-session", "POST /revoke-other-sessions", "POST /revoke-sessions", "GET /jwks",
      "POST /two-factor/enable", "POST /two-factor/verify-totp", "POST /two-factor/verify-backup-code",
      "POST /two-factor/generate-backup-codes",
    ]);
    expect(RUTAS_PERMITIDAS.filter((r) => r.soloConGoogle).map((r) => r.ruta)).toEqual(["/sign-in/social", "/callback/google"]);
  });

  it("RF-SEG-033.CA2 · cada ruta permitida existe en la versión fijada con su método y su nombre", () => {
    for (const permitida of RUTAS_PERMITIDAS) {
      const ruta = permitida.ruta === "/callback/google" ? "/callback/:id" : permitida.ruta;
      const fila = DEL_LISTADO.find((f) => f.ruta === ruta);
      expect(fila, permitida.ruta).toBeDefined();
      expect(fila?.metodos).toContain(permitida.metodo);
      expect(fila?.nombre).toBe(permitida.nombre);
    }
    for (const ruta of RUTAS_SOLO_SERVIDOR) expect(DEL_LISTADO.some((f) => f.ruta === ruta), ruta).toBe(true);
  });

  it("RF-SEG-033.CA1 · nada de admin, organizaciones salvo set-active, cuenta ni desactivar la 2FA", () => {
    const prohibidas = /^\/(admin\/|two-factor\/(disable|get-totp-uri|send-otp|verify-otp)|change-email|update-user|delete-user|verify-password|token$|link-social|unlink-account|update-session|get-access-token|refresh-token|account-info|list-accounts)/;
    for (const r of RUTAS_PERMITIDAS) expect(prohibidas.test(r.ruta), r.ruta).toBe(false);
    expect(RUTAS_PERMITIDAS.filter((r) => r.ruta.startsWith("/organization/")).map((r) => r.ruta)).toEqual(["/organization/set-active"]);
  });

  it("RF-SEG-033.CA1 · la comparación es exacta", () => {
    const con = { google: true };
    expect(rutaPermitida("POST", "/sign-in/email", con)?.nombre).toBe("signInEmail");
    expect(rutaPermitida("GET", "/reset-password/abc_DEF-123", con)?.nombre).toBe("requestPasswordResetCallback");
    for (const [metodo, ruta] of [
      ["GET", "/sign-in/email"], ["PUT", "/sign-in/email"], ["POST", "/Sign-In/Email"], ["POST", "/sign-in/email/"],
      ["POST", "//sign-in/email"], ["GET", "/reset-password/"], ["GET", "/reset-password/a/b"], ["GET", "/callback/github"],
      ["GET", "/token"], ["POST", "/verify-password"], ["POST", "/two-factor/disable"], ["POST", "/organization/create"],
    ]) {
      expect(rutaPermitida(metodo, ruta, con), `${metodo} ${ruta}`).toBeNull();
    }
    expect(rutaPermitida("POST", "/sign-in/social", { google: false })).toBeNull();
    expect(rutaPermitida("GET", "/callback/google", { google: false })).toBeNull();
  });
});
