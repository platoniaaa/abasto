import { Pool } from "pg";
import { describe, expect, it } from "vitest";

import { leerConfiguracionAuth } from "./configuracion_auth";
import { configuracionGenericaSimulada } from "./oauth_simulado";
import { correoMicrosoftVerificado, proveedoresActivos, proveedoresSimulados } from "./proveedores";
import { crearAuth } from "./servidor";
import { configDePrueba } from "./pruebas/utiles";

const BASE = {
  ABASTO_AMBIENTE: "local",
  BETTER_AUTH_URL: "http://localhost:3000",
  BETTER_AUTH_SECRET: "marca-de-posicion-de-prueba-0123456789abcdef", // gitleaks:allow (valor sintético de prueba)
  BD_WEB_URL: "postgresql://abasto_auth:x@127.0.0.1:55432/abasto",
  API_URL: "http://127.0.0.1:8000",
};
const HTTPS = { BETTER_AUTH_URL: "https://abasto.test" };
const sinBase = () => new Pool({ connectionString: "postgresql://nadie@127.0.0.1:1/nada" });
const buzonNulo = { enviar: async () => ({ estado: "suprimido_en_pruebas" as const, id: null }) };

describe("Entrar con Google y Microsoft (decisión del fundador del 20-11-2026)", () => {
  it("sin claves no hay botones ni rutas; cada proveedor con sus dos variables", () => {
    expect(proveedoresActivos(leerConfiguracionAuth(BASE))).toEqual([]);
    const ms = leerConfiguracionAuth({ ...BASE, MICROSOFT_CLIENT_ID: "id", MICROSOFT_CLIENT_SECRET: "s" });
    expect(ms.microsoft).toEqual({ clientId: "id", clientSecret: "s", tenantId: "common" });
    expect(proveedoresActivos(ms)).toEqual(["microsoft"]);
    expect(() => leerConfiguracionAuth({ ...BASE, MICROSOFT_CLIENT_SECRET: "s" })).toThrow(
      "Las variables MICROSOFT_CLIENT_ID y MICROSOFT_CLIENT_SECRET van juntas: falta MICROSOFT_CLIENT_ID",
    );
    expect(leerConfiguracionAuth({ ...BASE, MICROSOFT_CLIENT_ID: "i", MICROSOFT_CLIENT_SECRET: "s", MICROSOFT_TENANT_ID: "organizations" }).microsoft?.tenantId).toBe("organizations");
    expect(() => leerConfiguracionAuth({ ...BASE, MICROSOFT_TENANT_ID: "a/b" })).toThrow("MICROSOFT_TENANT_ID no es válida");
  });

  it("el simulado solo vale en local: pedirlo en ci, pruebas o producción es un error de arranque", () => {
    expect(proveedoresActivos(leerConfiguracionAuth({ ...BASE, ABASTO_OAUTH_SIMULADO: "1" }))).toEqual(["google", "microsoft"]);
    expect(() => leerConfiguracionAuth({ ...BASE, BETTER_AUTH_URL: "http://abasto.ejemplo.test", ABASTO_OAUTH_SIMULADO: "1" })).toThrow(
      "ABASTO_OAUTH_SIMULADO solo vale con BETTER_AUTH_URL en localhost",
    );
    for (const ambiente of ["ci", "pruebas", "produccion"]) {
      expect(() => leerConfiguracionAuth({ ...BASE, ...HTTPS, ABASTO_AMBIENTE: ambiente, ABASTO_OAUTH_SIMULADO: "1" })).toThrow(
        "ABASTO_OAUTH_SIMULADO solo vale en el ambiente local",
      );
      // Aunque alguien arme la configuración a mano, no hay proveedor simulado ni plugin fuera de local.
      const config = configDePrueba({ ambiente: ambiente as "ci", urlWeb: "https://abasto.test", oauthSimulado: true });
      expect(proveedoresSimulados(config)).toEqual([]);
      expect(configuracionGenericaSimulada(config)).toEqual([]);
      expect(() => crearAuth(config, { pool: sinBase(), correo: buzonNulo })).toThrow("solo vale en local");
    }
    expect(leerConfiguracionAuth({ ...BASE, ABASTO_OAUTH_SIMULADO: "si" }).oauthSimulado).toBe(false);
  });

  it("con cliente real, el simulado no lo reemplaza", () => {
    const config = configDePrueba({ oauthSimulado: true, google: { clientId: "id", clientSecret: "s" } });
    expect(proveedoresSimulados(config)).toEqual(["microsoft"]);
    expect(proveedoresActivos(config)).toEqual(["google", "microsoft"]);
  });

  it("Better Auth: alcances openid email profile, sin foto ni refresco, y vínculo solo con correo verificado", () => {
    const auth = crearAuth(configDePrueba({ microsoft: { clientId: "id", clientSecret: "s", tenantId: "common" } }), { pool: sinBase(), correo: buzonNulo });
    const ms = auth.options.socialProviders?.microsoft as { scope: string[]; disableDefaultScope: boolean; disableProfilePhoto: boolean; tenantId: string };
    expect(ms).toMatchObject({ scope: ["openid", "email", "profile"], disableDefaultScope: true, disableProfilePhoto: true, tenantId: "common" });
    expect(auth.options.account?.accountLinking).toMatchObject({ enabled: true, trustedProviders: [], requireLocalEmailVerified: true, allowDifferentEmails: false });
    expect(auth.options.plugins?.map((p) => p.id)).toEqual(["organization", "admin", "jwt", "two-factor", "next-cookies"]);
    const simulado = crearAuth(configDePrueba({ oauthSimulado: true }), { pool: sinBase(), correo: buzonNulo });
    expect(simulado.options.plugins?.map((p) => p.id)).toEqual(["organization", "admin", "jwt", "two-factor", "next-cookies", "generic-oauth"]);
  });

  it("Microsoft: el correo cuenta como verificado solo si Microsoft lo afirma", () => {
    expect(correoMicrosoftVerificado({ email: "a@b.cl" })).toBe(false);
    expect(correoMicrosoftVerificado({ email: "a@b.cl", email_verified: true })).toBe(true);
    expect(correoMicrosoftVerificado({ email: "a@b.cl", xms_edov: true })).toBe(true);
    expect(correoMicrosoftVerificado({ email: "A@b.cl", verified_primary_email: ["a@b.cl"] })).toBe(true);
    expect(correoMicrosoftVerificado({ email: "a@b.cl", verified_secondary_email: ["otro@b.cl"] })).toBe(false);
    expect(correoMicrosoftVerificado({ email_verified: true })).toBe(false);
  });
});
