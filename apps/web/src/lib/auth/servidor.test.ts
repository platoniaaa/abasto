import { Pool } from "pg";
import { describe, expect, it } from "vitest";
import { CAMPOS_ADICIONALES } from "./campos";
import { CLAVES_AUTH } from "./claves_auth.generado";
import { auth as esquema } from "./esquema";
import { AUDIENCIA_API, crearAuth, payloadDelToken } from "./servidor";
import { configDePrueba } from "./pruebas/utiles";

const sinBase = () => new Pool({ connectionString: "postgresql://nadie@127.0.0.1:1/nada" }); // nunca se conecta en estas pruebas
const buzonNulo = { enviar: async () => ({ estado: "suprimido_en_pruebas" as const, id: null }) };
const instancia = (cambios = {}) => crearAuth(configDePrueba(cambios), { pool: sinBase(), correo: buzonNulo });

describe("RF-SEG-009.CA1 · opciones de Better Auth en el servidor de la web", () => {
  it("RF-SEG-009.CA1 organization, admin, jwt y next-cookies, sin twoFactor (C3), igual que esquema.ts", () => {
    const ids = instancia().options.plugins?.map((p) => p.id);
    expect(ids).toEqual(["organization", "admin", "jwt", "next-cookies"]);
    expect(esquema.options.plugins?.map((p) => p.id)).toEqual(ids?.slice(0, 3));
    expect(instancia().options.user?.additionalFields).toEqual(CAMPOS_ADICIONALES.user);
    expect(instancia().options.session?.additionalFields).toEqual(CAMPOS_ADICIONALES.session);
  });

  it("RF-SEG-010.CA1 RF-SEG-010.CA3 sesión de 7 días renovada a diario y sin caché en cookie", () => {
    const sesion = instancia().options.session;
    expect(sesion?.expiresIn).toBe(CLAVES_AUTH.sesion_vigencia_dias_corridos * 86400);
    expect(sesion?.expiresIn).toBe(604800);
    expect(sesion?.updateAge).toBe(86400);
    expect(sesion?.cookieCache?.enabled).toBe(false);
  });

  it("RF-SEG-018.CA2 el único origen confiable es el de la web", () => {
    expect(instancia().options.trustedOrigins).toEqual(["http://localhost:3000"]);
  });

  it("RF-ARQ-005.CA1 el token lleva sid, emp, sa, reauth_en y jti, y nada de correo, nombre ni rol", () => {
    const reautenticado = new Date("2026-11-02T13:05:00.000Z");
    const payload = payloadDelToken({ role: "admin" }, { id: "s1", activeOrganizationId: "e1", reautenticado_en: reautenticado });
    expect(Object.keys(payload).sort()).toEqual(["emp", "jti", "reauth_en", "sa", "sid"]);
    expect(payload).toMatchObject({ sid: "s1", emp: "e1", sa: true, reauth_en: 1793624700 });
    expect(payload.jti).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
    expect(payloadDelToken({ role: "user" }, { id: "s2" })).toMatchObject({ emp: null, sa: false, reauth_en: null });
    expect(AUDIENCIA_API).toBe("abasto-api");
  });
});
