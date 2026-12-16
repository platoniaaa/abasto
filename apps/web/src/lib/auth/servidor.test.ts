import { readFileSync } from "node:fs";
import { Pool } from "pg";
import { describe, expect, it } from "vitest";
import { CAMPOS_ADICIONALES } from "./campos";
import { CLAVES_AUTH } from "./claves_auth.generado";
import { auth as esquema } from "./esquema";
import { AUDIENCIA_API, crearAuth, esEntradaConProveedor, payloadDelToken } from "./servidor";
import { REGLAS_TASA_BETTER_AUTH } from "./tasa";
import { configDePrueba } from "./pruebas/utiles";

const sinBase = () => new Pool({ connectionString: "postgresql://nadie@127.0.0.1:1/nada" }); // nunca se conecta en estas pruebas
const buzonNulo = { enviar: async () => ({ estado: "suprimido_en_pruebas" as const, id: null }) };
const instancia = (cambios = {}) => crearAuth(configDePrueba(cambios), { pool: sinBase(), correo: buzonNulo });

describe("RF-SEG-009.CA1 · opciones de Better Auth en el servidor de la web", () => {
  it("RF-SEG-009.CA1 organization, admin, jwt, two-factor (B10) y next-cookies, igual que esquema.ts", () => {
    const ids = instancia().options.plugins?.map((p) => p.id);
    expect(ids).toEqual(["organization", "admin", "jwt", "two-factor", "next-cookies"]);
    expect(esquema.options.plugins?.map((p) => p.id)).toEqual(ids?.slice(0, 4));
    expect(instancia().options.user?.additionalFields).toEqual(CAMPOS_ADICIONALES.user);
    expect(instancia().options.session?.additionalFields).toEqual(CAMPOS_ADICIONALES.session);
  });

  it("RF-SEG-009.CA1 · Google solo con sus variables (D17), sin token de refresco", () => {
    expect(instancia().options.socialProviders ?? {}).toEqual({});
    const google = instancia({ google: { clientId: "id", clientSecret: "s" } }).options.socialProviders?.google as { clientId: string; accessType: string; scope: string[] };
    expect(google?.clientId).toBe("id");
    expect(google?.accessType).toBe("online");
    expect(google?.scope).toEqual(["openid", "email", "profile"]);
  });

  it("RF-SEG-010.CA1 RF-SEG-010.CA3 sesión de 7 días renovada a diario y sin caché en cookie", () => {
    const sesion = instancia().options.session;
    expect(sesion?.expiresIn).toBe(CLAVES_AUTH.sesion_vigencia_dias_corridos * 86400);
    expect(sesion?.expiresIn).toBe(604800);
    expect(sesion?.updateAge).toBe(86400);
    expect(sesion?.cookieCache?.enabled).toBe(false);
  });

  it("RF-SEG-010.CA2 · cookie HttpOnly, SameSite=Lax, sin Domain y con __Secure- fuera de local", () => {
    const local = instancia().options.advanced;
    expect(local?.useSecureCookies).toBe(false);
    expect(local?.defaultCookieAttributes).toEqual({ httpOnly: true, sameSite: "lax" });
    expect(local?.crossSubDomainCookies?.enabled).toBe(false);
    expect(instancia({ ambiente: "pruebas", urlWeb: "https://pruebas.abasto.test" }).options.advanced?.useSecureCookies).toBe(true);
  });

  it("RF-SEG-013.CA2, RF-SEG-013.CA5 · verificación obligatoria por 24 h y enlace de restablecimiento de 1 h", () => {
    const o = instancia().options;
    expect(o.emailAndPassword?.requireEmailVerification).toBe(true);
    expect(o.emailAndPassword?.minPasswordLength).toBe(10);
    expect(o.emailAndPassword?.maxPasswordLength).toBe(128);
    expect(o.emailAndPassword?.resetPasswordTokenExpiresIn).toBe(3600);
    expect(o.emailAndPassword?.revokeSessionsOnPasswordReset).toBe(true);
    expect(o.emailVerification?.expiresIn).toBe(86400);
    expect(o.emailVerification?.autoSignInAfterVerification).toBe(true);
  });

  it("RF-SEG-017.CA1 límite de tasa en la base con las reglas de la tabla de 06 (sin 2FA, C3)", () => {
    const tasa = instancia({ ambiente: "produccion" }).options.rateLimit;
    expect(tasa?.enabled).toBe(true);
    // TODO(definitiva): en local no hay tope (76f4bf4), para registrar empresas de prueba seguidas.
    expect(instancia({ ambiente: "local" }).options.rateLimit?.enabled).toBe(false);
    expect(tasa?.storage).toBe("database");
    expect(tasa?.customRules).toEqual(REGLAS_TASA_BETTER_AUTH);
    const tabla = readFileSync(new URL("../../../../../docs/requerimientos/06-arquitectura-seguridad-y-rnf.md", import.meta.url), "utf8");
    expect(tabla).toContain("| Inicio de sesión con correo | 5 por minuto | IP | (regla de Better Auth) |");
    expect(tabla).toContain("| Registro con correo (`/sign-up/email`) | 5 por hora | IP | (regla de Better Auth) |");
    expect(tabla).toContain("| Restablecer contraseña | 3 por hora | Correo e IP | (regla de Better Auth) |");
    expect(REGLAS_TASA_BETTER_AUTH).toEqual({
      "/sign-in/email": { window: 60, max: 5 },
      "/sign-up/email": { window: 3600, max: 5 },
      "/request-password-reset": { window: 3600, max: 3 },
      "/aviso-de-bloqueo": { window: 86_400, max: 3 }, // mantiene viva 24 h la tabla de contadores
    });
  });

  it("RF-SEG-018.CA2 el único origen confiable es el de la web", () => {
    expect(instancia().options.trustedOrigins).toEqual(["http://localhost:3000"]);
    expect(instancia().options.onAPIError?.errorURL).toBe("http://localhost:3000/entrar");
  });

  it("RF-ARQ-005.CA1 el token lleva sid, emp, sa, reauth_en, mfa, mfa_en y jti, y nada de correo, nombre ni rol", () => {
    const reautenticado = new Date("2026-11-02T13:05:00.000Z");
    const payload = payloadDelToken({ role: "admin" }, { id: "s1", activeOrganizationId: "e1", reautenticado_en: reautenticado });
    expect(Object.keys(payload).sort()).toEqual(["emp", "jti", "mfa", "mfa_en", "reauth_en", "sa", "sid"]);
    expect(payload).toMatchObject({ sid: "s1", emp: "e1", sa: true, reauth_en: 1793624700, mfa: false, mfa_en: null });
    expect(payload.jti).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
    expect(payloadDelToken({ role: "user" }, { id: "s2" })).toMatchObject({ emp: null, sa: false, reauth_en: null });
    // B10: con un código verificado en la sesión, `mfa` y su instante.
    const verificado = new Date("2026-11-20T12:00:00.000Z");
    expect(payloadDelToken({ role: "user" }, { id: "s3", segundo_factor_verificado_en: verificado })).toMatchObject({
      mfa: true,
      mfa_en: Math.floor(verificado.getTime() / 1000),
    });
    expect(AUDIENCIA_API).toBe("abasto-api");
  });
});

describe("Revisión #12 · entrar con Google o Microsoft no se salta la segunda clave", () => {
  const conUsuario = (twoFactorEnabled: boolean) => {
    const pool = sinBase();
    pool.query = (async () => ({ rows: [{ role: null, twoFactorEnabled }] })) as unknown as Pool["query"];
    return crearAuth(configDePrueba({}), { pool, correo: buzonNulo });
  };
  const crear = async (twoFactorEnabled: boolean, path: string) => {
    const antes = conUsuario(twoFactorEnabled).options.databaseHooks?.session?.create?.before;
    if (!antes) throw new Error("falta el gancho session.create.before");
    const r = await antes({ userId: "u1", token: "t", expiresAt: new Date() } as never, { path } as never);
    return (r as { data: { reautenticado_en: Date | null } }).data;
  };

  it("reconoce la vuelta de un proveedor", () => {
    expect(esEntradaConProveedor("/callback/:id")).toBe(true);
    expect(esEntradaConProveedor("/oauth2/callback/:providerId")).toBe(true);
    expect(esEntradaConProveedor("/sign-in/email")).toBe(false);
    expect(esEntradaConProveedor(undefined)).toBe(false);
  });

  it("con la segunda clave activa, la sesión de Google nace sin reautenticar", async () => {
    expect((await crear(true, "/callback/:id")).reautenticado_en).toBeNull();
  });

  it("sin segunda clave, o entrando con contraseña, la sesión nace reautenticada", async () => {
    expect((await crear(false, "/callback/:id")).reautenticado_en).toBeInstanceOf(Date);
    expect((await crear(true, "/sign-in/email")).reautenticado_en).toBeInstanceOf(Date);
  });
});
