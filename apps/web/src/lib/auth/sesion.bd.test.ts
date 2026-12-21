import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { reautenticarConCabeceras } from "./reautenticacion";
import { borrarCuentas, consulta, correoDePrueba, entrar, instanciaDePrueba, pedir, registrarYVerificar, superAdmin, type Instancia } from "./pruebas/utiles";

let inst: Instancia;
const CLAVE = "contrasena-de-prueba-01";
const PREFIJO = "t14-sesion-";
beforeAll(async () => { inst = await instanciaDePrueba(); });
afterAll(async () => { await borrarCuentas(inst.pool, PREFIJO); await inst.pool.end(); });

const tokenDe = (cookie: string) => decodeURIComponent(cookie.split("=")[1]).split(".")[0];
const sesionDe = async (cookie: string) =>
  (await consulta<{ id: string; horas: number; reauth: number }>(inst.pool,
    `SELECT s.id, (extract(epoch FROM s."expiresAt" - s."createdAt") / 3600)::float8 AS horas,
            (extract(epoch FROM now() - s.reautenticado_en))::float8 AS reauth
       FROM session s WHERE s.token = $1`, [tokenDe(cookie)]))[0];

describe("RF-SEG-010 · sesiones y cookies", () => {
  it("RF-SEG-010.CA1 · dura 7 días y se renueva una vez al día con el uso", async () => {
    const correo = correoDePrueba("sesion-normal");
    await registrarYVerificar(inst, correo, CLAVE);
    const { cookie } = await entrar(inst, correo, CLAVE);
    const s = await sesionDe(cookie);
    expect(s.horas).toBeCloseTo(168, 2);
    await consulta(inst.pool, "UPDATE session SET \"expiresAt\" = now() + interval '6 days 12 hours' WHERE id = $1", [s.id]);
    await pedir(inst, "/get-session", { cookie });
    const [sin] = await consulta<{ dias: number }>(inst.pool, "SELECT (extract(epoch FROM \"expiresAt\" - now()) / 86400)::float8 AS dias FROM session WHERE id = $1", [s.id]);
    expect(sin.dias).toBeCloseTo(6.5, 2); // menos de un día de uso: no se renueva
    await consulta(inst.pool, "UPDATE session SET \"expiresAt\" = now() + interval '5 days' WHERE id = $1", [s.id]);
    await pedir(inst, "/get-session", { cookie });
    const [con] = await consulta<{ dias: number }>(inst.pool, "SELECT (extract(epoch FROM \"expiresAt\" - now()) / 86400)::float8 AS dias FROM session WHERE id = $1", [s.id]);
    expect(con.dias).toBeCloseTo(7, 2);
  });

  it("RF-SEG-010.CA1 · test_super_admin_dura_12_horas_sin_renovar", async () => {
    const correo = correoDePrueba("sesion-super");
    const id = await registrarYVerificar(inst, correo, CLAVE);
    await superAdmin(id);
    const { cookie } = await entrar(inst, correo, CLAVE);
    const s = await sesionDe(cookie);
    expect(s.horas).toBeCloseTo(12, 2);
    await pedir(inst, "/get-session", { cookie });
    await pedir(inst, "/get-session", { cookie });
    expect((await sesionDe(cookie)).horas).toBeCloseTo(12, 2); // con 12 h de vida la primera lectura ya la renovaría a 7 días
  });

  it("RF-SEG-010.CA2 · la cookie es HttpOnly, SameSite=Lax y sin Domain; en pruebas lleva Secure y __Secure-", async () => {
    const correo = correoDePrueba("sesion-cookie");
    await registrarYVerificar(inst, correo, CLAVE);
    const local = (await entrar(inst, correo, CLAVE)).respuesta.headers.getSetCookie().find((c) => c.includes("session_token")) as string;
    expect(local).toMatch(/^better-auth\.session_token=/);
    expect(local).toMatch(/HttpOnly/i);
    expect(local).toMatch(/SameSite=Lax/i);
    expect(local).not.toMatch(/Domain=/i);
    expect(local).not.toMatch(/session_data/);
    const enPruebas = await instanciaDePrueba({ ambiente: "pruebas", urlWeb: "https://pruebas.abasto.test" });
    const r = await enPruebas.manejar(new Request("https://pruebas.abasto.test/api/auth/sign-in/email", {
      method: "POST", headers: { Origin: "https://pruebas.abasto.test", "Content-Type": "application/json", "x-forwarded-for": "198.51.100.250" },
      body: JSON.stringify({ email: correo, password: CLAVE }),
    }));
    const segura = r.headers.getSetCookie().find((c) => c.includes("session_token")) as string;
    expect(segura).toMatch(/^__Secure-better-auth\.session_token=/);
    expect(segura).toMatch(/; Secure/i);
    await enPruebas.pool.end();
  });

  it("RF-SEG-010.CA3 · una sesión cerrada o borrada deja de valer en la petición siguiente", async () => {
    const correo = correoDePrueba("sesion-revocada");
    await registrarYVerificar(inst, correo, CLAVE);
    const a = (await entrar(inst, correo, CLAVE)).cookie;
    expect(await (await pedir(inst, "/get-session", { cookie: a })).json()).not.toBeNull();
    expect((await pedir(inst, "/sign-out", { metodo: "POST", cookie: a, cuerpo: {} })).status).toBe(200);
    expect(await (await pedir(inst, "/get-session", { cookie: a })).json()).toBeNull();
    await expect(inst.auth.api.getToken({ headers: new Headers({ cookie: a }) })).rejects.toThrow();
    const b = (await entrar(inst, correo, CLAVE)).cookie;
    await consulta(inst.pool, "DELETE FROM session WHERE id = $1", [(await sesionDe(b)).id]); // como app.revocar_sesiones_usuario
    expect(await (await pedir(inst, "/get-session", { cookie: b })).json()).toBeNull();
  });
});

describe("RF-ARQ-005.CA1 · reautenticación con la contraseña (D15)", () => {
  it("RF-ARQ-005.CA1 · test_reautenticar_con_contrasena_fija_reauth_en", async () => {
    const correo = correoDePrueba("sesion-reauth");
    const id = await registrarYVerificar(inst, correo, CLAVE);
    const { cookie } = await entrar(inst, correo, CLAVE);
    expect((await sesionDe(cookie)).reauth).toBeLessThan(5); // toda sesión nueva la fija
    await consulta(inst.pool, "UPDATE session SET reautenticado_en = now() - interval '20 minutes' WHERE token = $1", [tokenDe(cookie)]);
    const cabeceras = new Headers({ cookie });
    expect(await reautenticarConCabeceras(inst.auth, inst.pool, cabeceras, "equivocada-000")).toEqual({ ok: false, motivo: "contrasena_incorrecta" });
    expect((await sesionDe(cookie)).reauth).toBeGreaterThan(1199);
    expect(await consulta(inst.pool, "SELECT count FROM \"rateLimit\" WHERE key = 'reautenticacion:' || $1", [id])).toEqual([{ count: 1 }]);
    const ok = await reautenticarConCabeceras(inst.auth, inst.pool, cabeceras, CLAVE);
    expect(ok.ok).toBe(true);
    expect((await sesionDe(cookie)).reauth).toBeLessThan(5);
    expect(await consulta(inst.pool, "SELECT 1 FROM bloqueo_ingreso WHERE auth_user_id = $1", [id])).toHaveLength(0);
    const { token } = await inst.auth.api.getToken({ headers: cabeceras });
    const payload = JSON.parse(Buffer.from(token.split(".")[1], "base64url").toString("utf8"));
    expect(payload.reauth_en).toBe(Math.floor((ok as { reautenticadoEn: Date }).reautenticadoEn.getTime() / 1000));
    expect(await reautenticarConCabeceras(inst.auth, inst.pool, new Headers(), CLAVE)).toEqual({ ok: false, motivo: "sin_sesion" });
  });
});
