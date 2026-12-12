import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";
import { simularGoogle, TOKENS_SIMULADOS } from "./pruebas/google_simulado";
import { borrarCuentas, consulta, cookieDe, correoDePrueba, huellaBetterAuth, instanciaDePrueba, pedir, type Instancia } from "./pruebas/utiles";

let con: Instancia;
let sin: Instancia;
let simulado: ReturnType<typeof simularGoogle> | null = null;
beforeAll(async () => {
  con = await instanciaDePrueba({ google: { clientId: "id-simulado", clientSecret: "secreto-simulado" } });
  sin = await instanciaDePrueba();
});
afterEach(() => { simulado?.restaurar(); simulado = null; });
afterAll(async () => { await borrarCuentas(con.pool, "t14-google-"); await con.pool.end(); await sin.pool.end(); });

async function entrarConGoogle(correo: string, verificado = true, sub?: string) {
  simulado?.restaurar();
  simulado = simularGoogle({ email: correo, email_verified: verificado, ...(sub ? { sub } : {}) });
  const inicio = await pedir(con, "/sign-in/social", { metodo: "POST", cuerpo: { provider: "google", callbackURL: "/inicio" } });
  expect(inicio.status).toBe(200);
  const { url } = await inicio.json();
  const estado = new URL(url).searchParams.get("state") as string;
  return pedir(con, `/callback/google?code=codigo-simulado&state=${encodeURIComponent(estado)}`, { cookie: cookieDe(inicio) });
}

describe("RF-SEG-009.CA4 · ingreso con Google simulado (D17)", () => {
  it("RF-SEG-009.CA4, RNF-SEG-001.CA4 · entra y no guarda tokens de Google en account", async () => {
    const correo = correoDePrueba("google-entra");
    const r = await entrarConGoogle(correo);
    expect(r.status).toBe(302);
    expect(r.headers.get("location")).toBe("/inicio");
    const [cuenta] = await consulta<Record<string, unknown>>(con.pool,
      'SELECT a.* FROM account a JOIN "user" u ON u.id = a."userId" WHERE u.email = $1 AND a."providerId" = \'google\'', [correo]);
    expect(cuenta).toMatchObject({ accessToken: null, refreshToken: null, idToken: null, accessTokenExpiresAt: null, refreshTokenExpiresAt: null, password: null });
    const texto = JSON.stringify(cuenta);
    for (const t of [TOKENS_SIMULADOS.access_token, TOKENS_SIMULADOS.refresh_token, simulado?.idToken as string]) expect(texto).not.toContain(t);
    expect(await consulta(con.pool, 'SELECT "emailVerified", terminos_version FROM "user" WHERE email = $1', [correo])).toEqual([{ emailVerified: true, terminos_version: null }]);
  });

  it("RF-SEG-013.CA2 · sin correo verificado por Google no entra ni crea nada", async () => {
    const correo = correoDePrueba("google-sin-verificar");
    const r = await entrarConGoogle(correo, false);
    expect(r.status).toBe(302);
    expect(r.headers.get("location")).toMatch(/^http:\/\/localhost:3000\/entrar\?error=/);
    expect(await consulta(con.pool, 'SELECT 1 FROM "user" WHERE email = $1', [correo])).toHaveLength(0);
  });

  it("RF-SEG-009.CA1 · sin GOOGLE_CLIENT_ID ni GOOGLE_CLIENT_SECRET las rutas de Google responden 404 (D17)", async () => {
    const antes = await huellaBetterAuth(sin.pool);
    expect((await pedir(sin, "/sign-in/social", { metodo: "POST", cuerpo: { provider: "google", callbackURL: "/inicio" } })).status).toBe(404);
    expect((await pedir(sin, "/callback/google?code=x&state=y")).status).toBe(404);
    expect(await huellaBetterAuth(sin.pool)).toEqual(antes);
  });
});

describe("revisión #1 y #3 · con la segunda clave, Google no deja una sesión sin el código", () => {
  it("la vuelta de Google borra la sesión, abre el desafío del código y manda a escribirlo", async () => {
    const correo = correoDePrueba("google-2fa");
    const primera = await entrarConGoogle(correo, true, "2000000000001");
    expect(primera.headers.get("location")).toBe("/inicio");
    const [{ id }] = await consulta<{ id: string }>(con.pool, 'SELECT id FROM "user" WHERE email = $1', [correo]);
    await consulta(con.pool, 'UPDATE "user" SET "twoFactorEnabled" = true WHERE id = $1', [id]);
    await consulta(con.pool, 'DELETE FROM session WHERE "userId" = $1', [id]);
    const r = await entrarConGoogle(correo, true, "2000000000001");
    expect(r.status).toBe(302);
    expect(new URL(r.headers.get("location") as string).pathname).toBe("/entrar/segunda-clave");
    expect(r.headers.getSetCookie().some((c) => /two_factor=/.test(c))).toBe(true);
    expect(await consulta(con.pool, 'SELECT 1 FROM session WHERE "userId" = $1 AND "expiresAt" > now()', [id])).toEqual([]);
    // El desafío del plugin: su valor es la persona y vence en 10 minutos (con él rigen los 5 intentos y el bloqueo de la cuenta).
    const desafios = await consulta(con.pool, `SELECT 1 FROM verification WHERE value = $1 AND "expiresAt" > now() + interval '9 minutes'`, [id]);
    expect(desafios).toHaveLength(1);
  });

  it("una sesión abierta sin el código no puede sacar códigos de respaldo y sus códigos errados suman al bloqueo", async () => {
    const correo = correoDePrueba("google-2fa-vieja");
    const r = await entrarConGoogle(correo, true, "2000000000002");
    const cookie = cookieDe(r);
    const [{ id }] = await consulta<{ id: string }>(con.pool, 'SELECT id FROM "user" WHERE email = $1', [correo]);
    await consulta(con.pool, 'UPDATE "user" SET "twoFactorEnabled" = true WHERE id = $1', [id]);
    const respaldo = await pedir(con, "/two-factor/generate-backup-codes", { metodo: "POST", cookie, cuerpo: { password: "cualquiera" } });
    expect([respaldo.status, await respaldo.text()]).toEqual([403, expect.stringContaining("segundo_factor_requerido")]);
    const malo = await pedir(con, "/two-factor/verify-totp", { metodo: "POST", cookie, cuerpo: { code: "000000" } });
    expect(malo.ok).toBe(false);
    expect(await consulta(con.pool, "SELECT intentos FROM bloqueo_ingreso WHERE auth_user_id = $1", [id])).toEqual([{ intentos: 1 }]);
  });
});

