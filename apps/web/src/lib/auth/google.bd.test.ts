import { createOTP } from "@better-auth/utils/otp";
import { symmetricEncrypt } from "better-auth/crypto";
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { RUTA_DISPOSITIVO } from "./dispositivo";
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

  it("una sesión abierta sin el código no puede sacar códigos de respaldo (la ruta ya no existe) y sus códigos errados suman al bloqueo", async () => {
    const correo = correoDePrueba("google-2fa-vieja");
    const r = await entrarConGoogle(correo, true, "2000000000002");
    const cookie = cookieDe(r);
    const [{ id }] = await consulta<{ id: string }>(con.pool, 'SELECT id FROM "user" WHERE email = $1', [correo]);
    await consulta(con.pool, 'UPDATE "user" SET "twoFactorEnabled" = true WHERE id = $1', [id]);
    const respaldo = await pedir(con, "/two-factor/generate-backup-codes", { metodo: "POST", cookie, cuerpo: { password: "cualquiera" } });
    expect(respaldo.status).toBe(404); // tercera vuelta (#3): la web no la usa y su contraseña no contaba en el bloqueo 14.8
    const malo = await pedir(con, "/two-factor/verify-totp", { metodo: "POST", cookie, cuerpo: { code: "000000" } });
    expect(malo.ok).toBe(false);
    expect(await consulta(con.pool, "SELECT intentos FROM bloqueo_ingreso WHERE auth_user_id = $1", [id])).toEqual([{ intentos: 1 }]);
  });
});


/** Activa la segunda clave de la persona con un secreto conocido, cifrado como lo guarda el plugin. */
async function conSegundaClave(id: string): Promise<string> {
  const secreto = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP";
  const cifrado = await symmetricEncrypt({ key: con.config.secreto, data: secreto });
  const respaldo = await symmetricEncrypt({ key: con.config.secreto, data: JSON.stringify(["respaldo-01"]) });
  await consulta(con.pool, 'DELETE FROM "twoFactor" WHERE "userId" = $1', [id]);
  await consulta(con.pool, 'INSERT INTO "twoFactor" (id, secret, "backupCodes", "userId", verified) VALUES ($1, $2, $3, $1, true)', [id, cifrado, respaldo]);
  await consulta(con.pool, 'UPDATE "user" SET "twoFactorEnabled" = true WHERE id = $1', [id]);
  return secreto;
}

describe("tercera vuelta · Google con la segunda clave", () => {
  it("el código real de la app completa el ingreso por el desafío (si better-auth cambia su formato, esto falla)", async () => {
    const correo = correoDePrueba("google-2fa-totp");
    await entrarConGoogle(correo, true, "2000000000003");
    const [{ id }] = await consulta<{ id: string }>(con.pool, 'SELECT id FROM "user" WHERE email = $1', [correo]);
    const secreto = await conSegundaClave(id);
    await consulta(con.pool, 'DELETE FROM session WHERE "userId" = $1', [id]);
    const vuelta = await entrarConGoogle(correo, true, "2000000000003");
    expect(new URL(vuelta.headers.get("location") as string).pathname).toBe("/entrar/segunda-clave");
    const codigo = await createOTP(secreto, { period: 30, digits: 6 }).totp();
    const r = await pedir(con, "/two-factor/verify-totp", { metodo: "POST", cookie: cookieDe(vuelta), cuerpo: { code: codigo } });
    expect(r.status).toBe(200);
    const sesiones = await consulta<{ marcada: boolean }>(
      con.pool, 'SELECT segundo_factor_verificado_en IS NOT NULL AS marcada FROM session WHERE "userId" = $1 AND "expiresAt" > now()', [id]);
    expect(sesiones).toEqual([{ marcada: true }]);
  });

  it("anota el dispositivo antes de pedir el código: el dueño recibe el aviso aunque quien entra no lo tenga", async () => {
    const correo = correoDePrueba("google-2fa-dispositivo");
    await entrarConGoogle(correo, true, "2000000000004");
    const [{ id }] = await consulta<{ id: string }>(con.pool, 'SELECT id FROM "user" WHERE email = $1', [correo]);
    await conSegundaClave(id);
    simulado?.restaurar(); // si no, la próxima entrada restaura el fetch de antes y pisa el espía
    simulado = null;
    const anotados: string[] = [];
    const fetchReal = globalThis.fetch;
    vi.stubGlobal("fetch", async (url: string | URL | Request, init?: RequestInit) => {
      const texto = String(url instanceof Request ? url.url : url);
      if (texto.startsWith(con.config.urlApi)) {
        anotados.push(texto);
        return new Response(null, { status: 204 });
      }
      return fetchReal(url, init);
    });
    try {
      const r = await entrarConGoogle(correo, true, "2000000000004");
      expect(new URL(r.headers.get("location") as string).pathname).toBe("/entrar/segunda-clave");
    } finally {
      (simulado as ReturnType<typeof simularGoogle> | null)?.restaurar();
      simulado = null;
      vi.unstubAllGlobals();
    }
    expect(anotados).toEqual([`${con.config.urlApi}${RUTA_DISPOSITIVO}`]);
  });
});

describe("cuarta vuelta · códigos errados con una sesión ya verificada (T34)", () => {
  it("suman al bloqueo de la cuenta, y bloqueada un código correcto no reautentica", async () => {
    const correo = correoDePrueba("google-2fa-reautenticar");
    await entrarConGoogle(correo, true, "2000000000005");
    const [{ id }] = await consulta<{ id: string }>(con.pool, 'SELECT id FROM "user" WHERE email = $1', [correo]);
    const secreto = await conSegundaClave(id);
    await consulta(con.pool, 'DELETE FROM session WHERE "userId" = $1', [id]);
    const vuelta = await entrarConGoogle(correo, true, "2000000000005");
    const entrada = await pedir(con, "/two-factor/verify-totp", {
      metodo: "POST", cookie: cookieDe(vuelta), cuerpo: { code: await createOTP(secreto, { period: 30, digits: 6 }).totp() },
    });
    expect(entrada.status).toBe(200);
    const cookie = cookieDe(entrada); // una sesión que ya escribió el código
    for (const [ruta, codigo] of [["/two-factor/verify-totp", "000000"], ["/two-factor/verify-backup-code", "no-es-un-codigo"]]) {
      const malo = await pedir(con, ruta, { metodo: "POST", cookie, cuerpo: { code: codigo } });
      expect(malo.ok).toBe(false);
    }
    expect(await consulta(con.pool, "SELECT intentos FROM bloqueo_ingreso WHERE auth_user_id = $1", [id])).toEqual([{ intentos: 2 }]);
    await consulta(con.pool, "UPDATE bloqueo_ingreso SET bloqueado_hasta = now() + interval '15 minutes' WHERE auth_user_id = $1", [id]);
    await consulta(con.pool, 'UPDATE session SET reautenticado_en = NULL WHERE "userId" = $1', [id]);
    const bueno = await pedir(con, "/two-factor/verify-totp", {
      metodo: "POST", cookie, cuerpo: { code: await createOTP(secreto, { period: 30, digits: 6 }).totp() },
    });
    expect(bueno.ok).toBe(false);
    const sesiones = await consulta<{ reautenticada: boolean }>(
      con.pool, 'SELECT reautenticado_en IS NOT NULL AS reautenticada FROM session WHERE "userId" = $1 AND "expiresAt" > now()', [id]);
    expect(sesiones).toEqual([{ reautenticada: false }]);
  });
});
